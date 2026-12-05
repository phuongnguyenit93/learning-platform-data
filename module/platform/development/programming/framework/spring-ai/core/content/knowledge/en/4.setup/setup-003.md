# Adding Provider Starters with Maven or Gradle

Spring AI integrates AI models into Spring Boot applications through APIs such as `ChatModel`, `ChatClient`, `Prompt`, and `ChatResponse`. To connect to a specific provider, the project must add the corresponding starter to the build system. The starter brings the required integration libraries and auto-configuration onto the classpath, allowing the application to initialize the model without writing all the HTTP client code manually.

Each provider has its own starter and configuration group. For example, an application might use OpenAI via a remote API or Ollama running in a development environment. Both Maven and Gradle manage Spring AI dependencies via a BOM so components within the same release train use compatible versions.

## 1. Understand the Role of Starters and the BOM

A starter dependency typically handles the following:

- Brings the Spring AI adapter for a provider onto the classpath.
- Pulls in the SDK or libraries required to communicate with the provider.
- Provides Spring Boot auto-configuration to create model beans when configuration conditions match.
- Exposes standard provider configuration properties into Spring's configuration system.

A starter does not automatically grant service access. The application still needs to configure the appropriate endpoint, model or deployment, and credentials if required by the provider.

A **BOM (Bill of Materials)** is a dependency version management set. Spring AI provides the BOM `org.springframework.ai:spring-ai-bom`. By importing the BOM, a project can declare Spring AI starters without repeating the version for each dependency. This reduces the risk of mixing Spring AI modules from different versions.

Choose a Spring AI release compatible with your project's Spring Boot and Java versions. Consult the compatibility matrix and upgrade guide for that exact release before choosing a version; do not assume every Spring Boot version is compatible with every Spring AI release. Keep Spring AI modules in the same release train unless official documentation explicitly instructs how to override them.

## 2. Choose a Starter by Provider

Common artifacts share the group ID `org.springframework.ai`:

| Provider or runtime | Starter artifact | Use case |
|---|---|---|
| OpenAI | `spring-ai-starter-model-openai` | Call chat models via the OpenAI API |
| Azure OpenAI | `spring-ai-starter-model-azure-openai` | Use model deployments hosted on Azure OpenAI |
| Anthropic | `spring-ai-starter-model-anthropic` | Call Claude models via the Anthropic service |
| Ollama | `spring-ai-starter-model-ollama` | Connect to models served by Ollama, commonly used locally or in self-managed infrastructure |
| Google Vertex AI Gemini | `spring-ai-starter-model-vertex-ai-gemini` | Call Gemini through Vertex AI |
| Google GenAI | `spring-ai-starter-model-google-genai` | Integrate with the Google GenAI API |
| Amazon Bedrock Converse | `spring-ai-starter-model-bedrock-converse` | Call models via the Bedrock Converse API |
| Mistral AI | `spring-ai-starter-model-mistral-ai` | Call Mistral AI models |

Artifact lists and names can change between releases. Check the starter documentation for the exact Spring AI version your project uses. In the examples below, OpenAI is used to illustrate a remote service provider and Ollama as an example of a self-managed endpoint.

## 3. Prepare the Project

Before adding a starter, verify that the project has:

1. A JDK meeting the requirements of the selected Spring Boot and Spring AI versions.
2. A consistently configured Spring Boot parent or plugin and dependency management setup.
3. One build system in use: Maven or Gradle.
4. Provider model, endpoint, and credential details (if required).

Do not add both Maven and Gradle configurations simultaneously to the same project. Use the existing build system to avoid two conflicting dependency sources.

## 4. Add a Starter with Maven

### 4.1. Import the Spring AI BOM

In `pom.xml`, declare the Spring AI version as a property and import the BOM under `dependencyManagement`. The example below illustrates the sections to add to a Spring Boot project that already has a parent or dependency management configuration:

```xml
<properties>
    <java.version>17</java.version>
    <spring-ai.version>YOUR_SPRING_AI_VERSION</spring-ai.version>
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
```

Replace `YOUR_SPRING_AI_VERSION` with a Spring AI release compatible with your project's Spring Boot version. The example `java.version` must also meet the release's actual requirements; do not downgrade a project's Java version just to match the snippet.

If the project already imports the Spring AI BOM in a parent POM or an internal BOM, do not arbitrarily declare the BOM a second time. Inspect existing dependency management before adding it.

### 4.2. Add the OpenAI Starter

Add the following dependency to the `dependencies` section of `pom.xml`:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
```

Because the BOM manages the version, the dependency does not need a `<version>` tag. To switch to Ollama, you can replace the artifact with `spring-ai-starter-model-ollama` and configure the Ollama endpoint and model. Do not add both starters just for quick testing unless the application intentionally configures multiple models.

### 4.3. Inspect Dependencies

Run the following command in the directory containing `pom.xml`:

```bash
./mvnw dependency:tree -Dincludes=org.springframework.ai
```

On Windows, you can use `mvnw.cmd` instead of `./mvnw`. The output confirms the starter and resolved Spring AI modules. If you see multiple versions of Spring AI modules, check the BOM, directly declared dependencies, and transitively pulled dependencies.

## 5. Add a Starter with Gradle

Gradle can also import a BOM via `platform`. The example below uses Groovy DSL in `build.gradle`:

```groovy
ext {
    springAiVersion = 'YOUR_SPRING_AI_VERSION'
}

dependencies {
    implementation platform("org.springframework.ai:spring-ai-bom:${springAiVersion}")
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
}
```

Replace the placeholder with a release compatible with your project's Spring Boot and Java versions. If the project uses the Spring Dependency Management plugin instead of native Gradle platforms, follow the BOM import approach standardized by the project; do not configure two overlapping version management mechanisms without a clear reason.

With Gradle Kotlin DSL in `build.gradle.kts`, the equivalent syntax is:

```kotlin
val springAiVersion = "YOUR_SPRING_AI_VERSION"

dependencies {
    implementation(platform("org.springframework.ai:spring-ai-bom:$springAiVersion"))
    implementation("org.springframework.ai:spring-ai-starter-model-openai")
}
```

Inspect runtime dependencies with:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

On Windows, you can use `gradlew.bat`. If you only want to filter a specific dependency, use `dependencyInsight` with the module name to inspect, such as `spring-ai-starter-model-openai`.

## 6. Configure Provider Connection Details

Adding a starter only provides the integration. The application still requires runtime properties.

### 6.1. OpenAI Example

Place the configuration in `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
```

Set the `OPENAI_API_KEY` and `OPENAI_CHAT_MODEL` environment variables in the application runtime environment or the deployment platform's secret manager. The model value must be one that your current account and endpoint are permitted to use. Never commit real API keys to Git, never bake keys into Docker images, and never print keys to logs.

### 6.2. Ollama Example

If Ollama is installed and running, configure the endpoint along with a pulled model name:

```yaml
spring:
  ai:
    ollama:
      base-url: ${OLLAMA_BASE_URL:http://localhost:11434}
      chat:
        options:
          model: ${OLLAMA_CHAT_MODEL}
```

Ensure the model is pulled and Ollama is reachable from the Spring Boot process. When the application runs inside Docker, `localhost` usually points to the application container itself; use a hostname or service name reachable by the container instead of defaulting to `localhost`.

Property names and options may vary by provider or release. Consult the corresponding starter's configuration page if Spring does not recognize a property or the provider reports missing configuration.

## 7. Using ChatClient After Adding a Starter

With an auto-configured model, Spring AI can provide `ChatClient.Builder` to create a client for business logic:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class AssistantService {
    private final ChatClient chatClient;

    public AssistantService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String ask(String question) {
        return chatClient.prompt()
                .user(question)
                .call()
                .content();
    }
}
```

The example assumes the starter, credentials, and model are configured properly, and that the application has only one appropriate default chat model. `ChatClient` builds the prompt and calls the model via the Spring AI API; the provider starter handles the concrete integration.

If the application needs multiple providers or models simultaneously, do not assume that merely adding multiple starters will let Spring automatically pick the right model. Multiple `ChatModel` beans can cause type-injection conflicts. Configure model beans explicitly, name them or use `@Qualifier`, and build `ChatClient` from the chosen model. Routing rules must also be tested so requests containing sensitive data are not accidentally sent to an unapproved provider.

## 8. Verify Integration Step by Step

After declaring the dependency and configuring the provider, verify in this order:

1. **Build dependencies:** run Maven or Gradle to confirm the artifact exists and versions resolve cleanly.
2. **Start the application:** verify Spring Boot creates the required beans without configuration errors or bean conflicts.
3. **Verify connectivity:** check the endpoint, DNS, TLS certificates, proxy, and network access from the exact environment running the application.
4. **Send a small request:** send a short prompt to the configured model and confirm a response payload is returned.
5. **Check usage and errors:** observe metadata if returned by the provider, and test behavior when keys are missing, the model is wrong, or the provider is unavailable.
6. **Run application tests:** test services and business flows; use mocks or test doubles when you want to avoid network dependencies and provider costs in unit tests.

Do not treat a successful build as proof that the API key, endpoint, or model works. A build only confirms that dependencies can be resolved and compiled under the current configuration.

## 9. Common Issues

| Symptom | Possible cause | How to check and resolve |
|---|---|---|
| Starter artifact not found | Wrong artifact ID, release does not include that artifact, or repository is unreachable | Cross-check the starter name in the exact version's documentation; verify Maven/Gradle repositories and proxy |
| Spring AI modules have multiple versions | BOM is not imported, version is overridden, or another dependency pulls an incompatible version | Inspect dependency tree/insight, remove explicit versions if managed by BOM, and align the release train |
| Cannot create `ChatClient.Builder` or `ChatModel` | Starter is missing from runtime classpath, auto-configuration is excluded, or required config is missing | Check runtime dependencies, auto-configuration conditions, and startup logs |
| `NoUniqueBeanDefinitionException` | Multiple model beans of the same type exist and the injection point cannot disambiguate | Use `@Qualifier`, explicit bean configuration, or explicitly select a model when building `ChatClient` |
| 401 or 403 authentication error | Wrong API key, expired key, insufficient permissions, or account lacks access to the model | Check secrets in the runtime environment and account permissions; never log keys |
| Model or deployment not found | Wrong model/deployment name, model not provisioned, or endpoint belongs to another environment | Verify model ID, deployment name, region, and endpoint per provider |
| Connection refused or timeout | Provider is not running, wrong URL, DNS/proxy/firewall issue, or service unavailable | Test connectivity from the host/container running the app and check service status |
| Ollama unreachable inside a container | `localhost` resolves to the application container instead of the Ollama host or container | Use the proper network hostname/service name and verify the Ollama port |
| `NoSuchMethodError` or class errors | Incompatible Spring Boot, Spring AI, or provider SDK libraries | Check the BOM and dependency tree; remove unintended version overrides |

When handling errors, preserve status codes, provider error codes, and necessary correlation IDs. Mask API keys, access tokens, sensitive prompts, and user data in both logs and incident reports.

## 10. Hands-on: Switching from OpenAI to Ollama

Suppose a service uses `ChatClient` built from `ChatClient.Builder`. To try Ollama in a development environment:

1. Select a compatible Spring AI release and keep the BOM unchanged.
2. Replace the OpenAI starter dependency with `spring-ai-starter-model-ollama` in the build configuration.
3. Set `OLLAMA_BASE_URL` and `OLLAMA_CHAT_MODEL` for the environment.
4. Start Ollama, pull the required model, and verify the endpoint is reachable.
5. Restart the application and send the same suite of test prompts.
6. Compare quality, latency, resource usage, and error behavior on the same inputs.

Because `ChatClient` preserves the application-level call interface, simple services can keep using the same API style. However, outputs, context limits, feature support, configuration, and model performance vary by provider. Re-test structured output, streaming, tool calling, and usage tracking if the application relies on those features.

## 11. Setup Completion Checklist

- [ ] Selected a Spring AI release compatible with the project's Spring Boot and Java versions.
- [ ] Imported `spring-ai-bom` in Maven or Gradle platform.
- [ ] Added the correct starter for the provider in use.
- [ ] Confirmed all Spring AI modules belong to the same release train.
- [ ] Configured endpoint, model/deployment, and credentials via environment variables or a secret manager.
- [ ] Started the application and verified model/client beans are created properly.
- [ ] Sent a test prompt and received a response from the provider.
- [ ] Checked connection failures, authentication errors, missing models, and multi-bean setups if applicable.
- [ ] Protected API keys and sensitive data across configuration, logs, and deployment workflows.

## Conclusion

Adding a starter is the step that connects Spring AI to a model provider. Maven imports `spring-ai-bom` via `dependencyManagement`, while Gradle uses `platform`; then you declare the provider-specific starter and configure the endpoint, model, and credentials at runtime. Once the build and startup succeed, send a test prompt to confirm the integration actually works. When using multiple providers, configure models and routing explicitly so the application selects the right service for each request.
