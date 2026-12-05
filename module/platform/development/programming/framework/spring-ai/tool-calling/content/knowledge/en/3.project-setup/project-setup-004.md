# Configuring Credentials, Endpoints, and Model Names

A Spring AI application can only send requests to a model when it knows **which provider to use, which credentials to authenticate with, which endpoint to send requests to, and which model to select**. These four details are typically configured using Spring Boot properties, environment variables, and the corresponding starter dependency.

For the Spring AI Tool Calling module, connection configuration also determines whether the model supports tool calling. When the application sends a list of tools, the model only generates a tool call request; Spring AI and the application handle the callback on the server side. Therefore, you must verify both the model connection and tool execution capability after configuring.

This article uses OpenAI as the primary example and introduces Ollama for running local models. The property names below follow the current Spring AI structure; older versions may use different property names.

## 1. Components to configure

When preparing a Spring AI application, identify the following components:

| Component | Role | Example |
|---|---|---|
| Provider | Provider or server hosting the model | OpenAI, Ollama, OpenAI-compatible service |
| Dependency starter | Brings the provider integration into Spring Boot | **spring-ai-starter-model-openai** |
| Credential | Proves the application is authorized to use the service | API key |
| Base URL / endpoint | HTTP address to which the client sends requests | **https://api.openai.com** |
| Model name | Selects a specific model or deployment | **gpt-4o-mini** |
| Model options | Parameters controlling the request | temperature, token limits |
| ChatClient | Application interface for sending prompts and receiving responses | **ChatClient** |
| Tool callbacks | Business operations the application allows the model to request | **InventoryTools** |

A configuration may connect successfully and still fail to perform tool calling. Common causes are that the model/provider does not support tool calling, tools were not passed into the request, or the tool execution loop was disabled.

## 2. Adding the Spring AI dependency

Spring AI provides a separate starter for each provider. For OpenAI, add the **spring-ai-starter-model-openai** dependency and use the Spring AI BOM to manage aligned versions.

Maven example:

~~~xml
<properties>
    <spring-ai.version>2.1.0</spring-ai.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
~~~

Choose a Spring AI version compatible with your project's Spring Boot and Java versions. Do not mix Spring AI modules across different versions. The BOM ensures modules use the same version set.

If using Gradle, you can import the BOM in a similar way:

~~~groovy
dependencies {
    implementation platform("org.springframework.ai:spring-ai-bom:2.1.0")
    implementation "org.springframework.ai:spring-ai-starter-model-openai"
}
~~~

For Ollama, replace the OpenAI starter with:

~~~groovy
implementation "org.springframework.ai:spring-ai-starter-model-ollama"
~~~

Do not add both starters just to try one provider. If the application truly needs multiple providers, explicitly configure model beans and a selection mechanism instead of relying on unintended defaults.

## 3. Configuring credentials

### 3.1. Using environment variables for the API key

An API key is a secret used to authenticate requests. Do not hardcode the real value in **application.yml**, source code, committed configuration files, or prompts.

Create the **OPENAI_API_KEY** environment variable, then reference it in Spring Boot configuration:

~~~yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
~~~

Spring Boot replaces **${OPENAI_API_KEY}** with the value from the environment when starting the application. If the variable is not declared and has no default value, the application usually fails to resolve the placeholder and reports a configuration error. This is a useful signal for detecting missing secrets early.

There are two common ways to supply the value:

**Option 1: use a custom variable name and reference it in YAML**

~~~powershell
$env:OPENAI_API_KEY = "<API_KEY>"
.\mvnw.cmd spring-boot:run
~~~

**Option 2: use the environment variable name directly following Spring Boot's relaxed binding rules**

~~~powershell
$env:SPRING_AI_OPENAI_API_KEY = "<API_KEY>"
.\mvnw.cmd spring-boot:run
~~~

In the second approach, Spring Boot maps the environment variable **SPRING_AI_OPENAI_API_KEY** to the **spring.ai.openai.api-key** property; there is no need to redeclare the key value in YAML.

On Linux or macOS, you can set the variable in the terminal session:

~~~bash
export OPENAI_API_KEY="<API_KEY>"
./mvnw spring-boot:run
~~~

The commands above only set the variable for the current terminal process and its child processes. When running in an IDE, Docker, Kubernetes, or CI/CD, configure the variable in the corresponding runtime environment.

### 3.2. Storing secrets by environment

| Environment | Appropriate way to supply credentials |
|---|---|
| Developer machine | Environment variable in terminal or IDE Run/Debug configuration |
| CI/CD | Pipeline platform secret store |
| Docker Compose | Secret or environment variable injected when running the container |
| Kubernetes | Kubernetes Secret, combined with RBAC and access policies |
| Cloud production | Platform secret manager or vault |

Do not include API keys in Git, screenshots, startup logs, or error messages. If a key has been committed or exposed in logs, revoke/rotate the key at the provider and update the new secret in the runtime environment.

A **.env** file is not automatically read by Spring Boot in the default configuration. If your team uses this file, a separate tool or configuration mechanism must load its variables into the process. Do not assume that placing **.env** next to **pom.xml** means the application receives the secret.

### 3.3. Scope and permissions of the API key

A credential should have the minimum permissions required for the application. If the provider supports limits by project, workspace, model, or budget, configure appropriate restrictions.

Do not pass the API key through:

- Prompts or **ToolContext**.
- Parameters sent by users to controllers.
- JSON input schemas of tools.
- Tool results returned to the model.
- Request/response logs in production environments.

The API key for connecting to the provider belongs to the application's infrastructure configuration. **ToolContext** is only for server-side contextual data passed to business callbacks; it is not a place to store model connection credentials.

## 4. Configuring endpoints and base URL

### 4.1. Distinguishing base URL from API path

**base-url** specifies the server address the client connects to. The API path is the route for a specific operation, such as the chat completions endpoint.

For OpenAI, Spring AI defaults to base URL **https://api.openai.com** and chat completions path **/v1/chat/completions**. You can configure the shared base URL:

~~~yaml
spring:
  ai:
    openai:
      base-url: https://api.openai.com
~~~

Or override the chat model's endpoint specifically:

~~~yaml
spring:
  ai:
    openai:
      chat:
        base-url: ${OPENAI_CHAT_BASE_URL:https://api.openai.com}
~~~

**spring.ai.openai.chat.base-url** takes precedence over **spring.ai.openai.base-url** for the chat model. Separate configuration is useful when the chat model and embedding model use different endpoints or accounts.

Do not arbitrarily combine the base URL and API path. For example, if the client already appends **/v1/chat/completions** and the base URL configuration also contains that full path, requests may hit the wrong URL or duplicate the path. Verify the base URL and chat completions path used by the client/provider in the documentation for your exact version.

### 4.2. Connecting to an OpenAI-compatible endpoint

Some self-hosted services or gateways expose an API compatible with the OpenAI protocol. You can use the OpenAI starter if that endpoint supports the exact API sent by the client.

Example configuring an internal endpoint:

~~~yaml
spring:
  ai:
    openai:
      chat:
        base-url: ${AI_GATEWAY_BASE_URL}
        api-key: ${AI_GATEWAY_API_KEY}
        model: ${AI_GATEWAY_MODEL}
~~~

The variables above must be provided in the runtime environment. For an OpenAI-compatible endpoint, verify:

- The chat completions path supported by the gateway.
- The authentication mechanism and required headers.
- The model ID accepted by the gateway.
- Tool call and tool result formats.
- Request parameters supported by the gateway.

Endpoint compatibility does not mean every feature behaves identically. A gateway might support text chat without supporting tool calling, structured output, or certain model options.

### 4.3. Endpoints in Docker and networked environments

The **localhost** address is always resolved from the perspective of the running process. If the Spring application runs inside a container, **localhost** refers to that application container itself.

For example, when Spring Boot and Ollama run in two containers on the same Docker Compose network, the application typically needs to use the service hostname:

~~~yaml
spring:
  ai:
    ollama:
      base-url: http://ollama:11434
~~~

Here, **ollama** is the service name on the Docker network. When the application runs directly on the host machine, **http://localhost:11434** may be the appropriate address.

When connecting through a proxy or internal HTTPS, configure DNS, certificates, and truststores properly. Do not disable TLS verification as a temporary workaround for certificate errors in production.

## 5. Choosing the model name

### 5.1. The model name is an identifier understood by the provider

The model name is the identifier used by the provider to select the model or deployment handling the request. For example:

~~~yaml
spring:
  ai:
    openai:
      chat:
        model: gpt-4o-mini
~~~

This value must match a model ID that the current account and endpoint are permitted to access. With some managed services, the model field may require an operator-created deployment name rather than the public model name.

Do not use a dashboard display name if the API expects a different identifier. When switching providers, re-verify the model name because two providers may assign different names to equivalent models.

### 5.2. Choosing a model based on required capabilities

For the Tool Calling module, the model must support tool calling according to the provider's protocol. Before selecting, check:

- Does it support tool/function calling?
- Does it support multiple tool calls in a single turn?
- Can it return arguments in the exact format required by the provider?
- Are its context and output limits sufficient for prompts and tool results?
- Does it support structured output or JSON Schema if the application needs it?
- Is it available in your active account, project, region, and endpoint?

A model that produces good text responses does not necessarily support tool calling. Even when a provider offers this feature, not every model in its catalog supports it equally.

### 5.3. Model options depend on the provider

Parameters such as **temperature**, **max-tokens**, **max-completion-tokens**, **top-p**, or **response-format** can vary by provider and model.

Do not copy an entire set of options verbatim from one model to another. For example, some reasoning models do not accept **temperature**; some models use a different parameter to limit output tokens than standard conversational models. If the provider returns a 400 error, check the option name, data type, and support status for the selected model.

Only configure the options that are genuinely needed. Start with defaults, then adjust based on test results and product requirements.

## 6. Complete OpenAI configuration example

A basic configuration in **src/main/resources/application.yml**:

~~~yaml
spring:
  ai:
    model:
      chat: openai
    openai:
      api-key: ${OPENAI_API_KEY}
      base-url: ${OPENAI_BASE_URL:https://api.openai.com}
      chat:
        model: ${OPENAI_CHAT_MODEL:gpt-4o-mini}
~~~

In this configuration:

- **spring.ai.model.chat** selects the chat model provider for auto-configuration.
- **spring.ai.openai.api-key** receives the credential from an environment variable.
- **spring.ai.openai.base-url** allows switching endpoints without modifying source code.
- **spring.ai.openai.chat.model** selects the model ID.
- The value after **:** in a placeholder is the default value if the environment variable is unset.

For an OpenAI-compatible gateway, you can use **spring.ai.openai.chat.base-url** and **spring.ai.openai.chat.api-key** to override chat-specific settings. Only use the default base URL when you intend to connect to OpenAI itself.

Example running the application on Windows PowerShell:

~~~powershell
$env:OPENAI_API_KEY = "<API_KEY>"
$env:OPENAI_CHAT_MODEL = "gpt-4o-mini"
$env:SPRING_PROFILES_ACTIVE = "openai"
.\mvnw.cmd spring-boot:run
~~~

If using the **openai** profile, place the provider configuration inside **application-openai.yml**. There is no need to repeat secret values across both files.

## 7. Example using Ollama to run local models

Ollama allows running models on a personal machine or internal server. With native Ollama integration, Spring AI uses a dedicated starter and separate configuration:

~~~groovy
dependencies {
    implementation "org.springframework.ai:spring-ai-starter-model-ollama"
}
~~~

Example **application.yml**:

~~~yaml
spring:
  ai:
    model:
      chat: ollama
    ollama:
      base-url: ${OLLAMA_BASE_URL:http://localhost:11434}
      chat:
        model: ${OLLAMA_CHAT_MODEL:qwen3}
~~~

Before running the application, install and start Ollama, and pull the selected model according to Ollama's instructions:

~~~bash
ollama pull qwen3
ollama serve
~~~

If Ollama runs on another machine, replace **OLLAMA_BASE_URL** with an address reachable from the machine running Spring Boot. In a Docker network, use the corresponding service name or hostname instead of defaulting to **localhost**.

Not every local model supports tool calling. Confirm that the model supports this feature in your Ollama version, then test a simple tool call. You can use the OpenAI starter with Ollama's OpenAI-compatible endpoint, but in that case configure base URL, model, and credentials for compatibility mode; do not mix native Ollama properties with OpenAI client properties.

## 8. Organizing configuration by environment

An application typically has multiple environments: local, test, staging, and production. Keep non-sensitive configuration in configuration files, while injecting secrets from the environment or a secret manager.

Example **application-openai.yml**:

~~~yaml
spring:
  ai:
    model:
      chat: openai
    openai:
      api-key: ${OPENAI_API_KEY}
      base-url: ${OPENAI_BASE_URL:https://api.openai.com}
      chat:
        model: ${OPENAI_CHAT_MODEL:gpt-4o-mini}
~~~

Example **application-ollama.yml**:

~~~yaml
spring:
  ai:
    model:
      chat: ollama
    ollama:
      base-url: ${OLLAMA_BASE_URL:http://localhost:11434}
      chat:
        model: ${OLLAMA_CHAT_MODEL:qwen3}
~~~

Select the profile when starting the application:

~~~powershell
$env:SPRING_PROFILES_ACTIVE = "openai"
.\mvnw.cmd spring-boot:run
~~~

Or:

~~~bash
SPRING_PROFILES_ACTIVE=ollama ./mvnw spring-boot:run
~~~

Profiles help select the configuration set appropriate for each environment. However, profiles are not a security mechanism; secrets must still come from a secure source.

In current Spring AI, **spring.ai.model.chat** selects the auto-configured chat model provider configuration. When upgrading from an older version, verify property names again. For instance, older OpenAI model configurations might use **spring.ai.openai.chat.options.model**, whereas current configurations use **spring.ai.openai.chat.model**. Ollama has a similar difference between **chat.options.model** and **chat.model**. Do not rename properties solely based on an online example without checking your active version.

## 9. Connecting ChatClient with tool calling

Once the starter and connection settings are valid, Spring Boot can auto-configure **ChatModel** and **ChatClient.Builder**. The application can create a shared **ChatClient**:

~~~java
@Configuration
class AiClientConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder
            .defaultSystem("""
                You are an assistant that helps with business lookups.
                Only use the provided tools when business data is needed.
                """)
            .build();
    }
}
~~~

A business tool can be supplied per request:

~~~java
@Service
class InventoryAssistant {

    private final ChatClient chatClient;
    private final InventoryTools inventoryTools;

    InventoryAssistant(
            ChatClient chatClient,
            InventoryTools inventoryTools) {
        this.chatClient = chatClient;
        this.inventoryTools = inventoryTools;
    }

    String answer(String question, String authenticatedTenantId) {
        return chatClient.prompt()
            .user(question)
            .tools(inventoryTools)
            .toolContext(Map.of("tenantId", authenticatedTenantId))
            .call()
            .content();
    }
}
~~~

**authenticatedTenantId** must come from an authenticated principal or security context. Do not extract the tenant ID from the user's question or let the model generate it. The tool method must still check access permissions before calling the service.

Current **ChatClient** automatically registers **ToolCallingAdvisor** to handle tool calls in the advisor chain. You can disable auto-registration using **spring.ai.chat.client.tool-calling.enabled=false**; when disabled, tool definitions can still be sent to the model, but the application must manage execution manually. If calling the low-level **ChatModel** directly, check the API for your version: that call path may only return tool calls for the application to loop over manually.

Do not register data-writing tools or sensitive operations as default tools shared across all requests. Only supply tools that the current user is authorized to use.

## 10. Verifying configuration after startup

Do not rely solely on a successful application startup to conclude that the model connection works. A short verification checklist helps catch issues early:

1. Confirm the right starter and Spring AI version were resolved.
2. Confirm the intended profile is active.
3. Verify the credential environment variable is present in the exact process running the application.
4. Confirm the base URL, API path, DNS, proxy, and TLS.
5. Confirm the model ID or deployment name exists and is authorized.
6. Send a simple prompt to verify request/response flow.
7. Send a prompt requiring a read-only test tool to verify tool calling.
8. Verify logs do not leak API keys, personal data, or sensitive tool arguments.

Common errors can be categorized as follows:

| Symptom | Cause to check |
|---|---|
| 401 Unauthorized | Missing, invalid, or expired API key, or overridden by a chat-specific key |
| 403 Forbidden | Key lacks permissions for the project, model, or deployment |
| 404 Not Found | Wrong base URL, API path, model ID, or deployment name |
| 400 Bad Request | Model does not support a sent option, invalid schema, or incompatible request |
| Connection refused / timeout | Wrong hostname/port, service not running, DNS, firewall, proxy, or container mistakenly using **localhost** |
| 429 Too Many Requests | Request/token quota or provider rate limit exceeded |
| Model answers without calling tools | Model lacks tool calling support, tools were not passed in the request, or the tool execution loop was disabled |

Do not log full requests and responses in production if they could contain secrets, user data, or business arguments. When diagnostics are needed, prefer logging sanitized request IDs, provider, model, processing duration, and error codes.

## 11. Testing without depending on a live API

Ordinary unit tests and integration tests should not call a live API on every run. Live requests incur costs and depend on network, quota, and provider availability.

Testing can be divided into three layers:

| Test layer | Goal | How to implement |
|---|---|---|
| Configuration check | Properties bind, profile is right, beans are created | **@SpringBootTest** with test configuration and dummy credentials |
| Application flow test | Prompt is sent, tool is selected, and callback is invoked properly | Mock **ChatModel** or use a fake model |
| Provider smoke test | Real credentials, endpoint, and model ID actually work | Run separately via a profile or pipeline that supplies secrets |

Smoke tests should be triggered intentionally rather than running in every unit test suite. Use a small request, an appropriate model, and rate limits to control cost.

When testing tool calling, verify both parts: the model returns a tool call with the expected name/arguments, and the callback executes with the application-provided context. Also test missing permissions, invalid arguments, timeouts, and provider errors.

## 12. Pre-production integration checklist

- [ ] Starter dependency matches the provider and Spring AI version.
- [ ] Spring AI BOM is used to align module versions.
- [ ] API key comes from an environment variable or secret manager.
- [ ] No secrets appear in Git, prompts, logs, or tool schemas.
- [ ] Base URL and API path match the real endpoint.
- [ ] Model ID or deployment name has been verified.
- [ ] Model supports tool calling and the features needed by the application.
- [ ] Model options are compatible with the selected model.
- [ ] Environment profile is activated properly.
- [ ] **ChatClient** and the tool execution loop are configured as intended.
- [ ] Tools are only supplied to requests with appropriate permissions.
- [ ] Timeouts, reasonable retries, sanitized logging, and a dedicated smoke test are in place.

## References

- [Spring AI — OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html): dependency starter, API key, base URL, chat model, options, and tool calling.
- [Spring AI — Ollama Chat](https://docs.spring.io/spring-ai/reference/api/chat/ollama-chat.html): Ollama server configuration, local models, and OpenAI API compatibility.
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): auto-configuration of **ChatClient**, **ToolCallingAdvisor**, and passing tools per request.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool definitions, callbacks, **ToolContext**, and tool execution.

Property names, starters, and auto-configuration behavior may change across versions. Always check the documentation for the exact Spring AI version managed by your project's BOM.

