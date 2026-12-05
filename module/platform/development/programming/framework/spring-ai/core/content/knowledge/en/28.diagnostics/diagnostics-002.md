# Diagnosing Invalid API Keys, Service Endpoints, or Model Names

When a Spring Boot application calls a model through Spring AI and the request fails, three common causes are invalid credentials, an endpoint pointing to the wrong service, or a model/deployment name that does not exist in the active account. These failures may look similar in the user interface, yet each requires a different fix. You need to determine whether the request reached the provider, at which step the provider rejected it, and what runtime configuration the application actually loaded.

Spring AI provides abstractions such as ChatModel and ChatClient so applications can invoke models through a unified API. However, the API key, base URL, model ID, deployment name, region, and access permissions remain governed by the provider. This lesson walks through inspecting configuration and connectivity layers in order while avoiding leaking secrets in logs or when sharing errors.

## 1. Identifying the Three Configuration Groups

A model call requires at least three pieces of information:

| Component | Role | Example Errors |
|---|---|---|
| API key / credential | Authenticates the project, organization, or resource | 401, 403, invalid credential |
| Base URL / endpoint | Points to the right API host, deployment, or region | DNS error, TLS error, 404 route, 405 |
| Model ID / deployment name | Selects a model that the credential and endpoint are allowed to use | model not found, deployment not found, model unavailable |

Beyond these three values, a request also depends on the provider, API version, model options, quotas, and network policies. Do not change the key, URL, and model all at once, as it becomes hard to tell which change resolved the issue.

## 2. Starting from the Error Message

Record the status code, provider error code, request ID, and timestamp of the failure. Remove or mask API keys, Authorization headers, sensitive prompts, and account details before sharing logs.

| Symptom | Common Cause | First Check |
|---|---|---|
| 401 Unauthorized | Key missing, wrong, expired, revoked, or not sent | Verify the secret the process is reading |
| 403 Forbidden | Key recognized, but lacks permissions, wrong project/resource, or blocked by policy | Check scope, project, region, and model permissions |
| 404 Not Found | Wrong path/endpoint, model ID, or deployment name | Check the full URL and model name |
| 400 Bad Request | Invalid body, unsupported model/options | Read the provider error code and request parameters |
| 405 Method Not Allowed | Wrong route or HTTP method | Check the endpoint path and method |
| 429 Too Many Requests | Rate limit, quota, or billing limit | Check usage, quota, and Retry-After |
| 5xx | Provider/gateway failure or intermediary endpoint error | Check request ID, status, and service health |
| UnknownHost / DNS | Wrong hostname or DNS/network cannot resolve | Check hostname, DNS, and egress |
| Connect timeout | Firewall, network route, proxy, or unresponsive endpoint | Check outbound connectivity and timeouts |
| SSLHandshakeException | TLS interception, truststore, or certificate issue | Check certificate chain and TLS configuration |

A status code is only an initial clue. Providers may return the same HTTP code for different causes, or different codes for the same class of error. Read the error type/code in the response body alongside the provider documentation.

## 3. Checking What Spring Boot Actually Loaded

A valid value in a YAML file does not guarantee the running process is using it. Spring Boot has multiple configuration sources and precedence rules. Environment variables, command-line arguments, profiles, external config files, or secret injection may override values in application.yaml.

Questions to answer:

1. Which profile is active?
2. Is the application running in an IDE, container, Kubernetes, or host server?
3. Was the API key injected into the exact running process?
4. Is there an older environment variable with the same name?
5. Is an external config file or command-line argument overriding it?
6. Are there multiple ChatModel/ChatClient or provider beans causing the wrong bean to be injected?

Do not inspect only the configuration files in the repository. Inspect the runtime configuration and the secret source of the exact failing environment.

## 4. Provider Configuration in application.yaml

Example with Spring AI's OpenAI starter:

~~~yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      base-url: ${OPENAI_BASE_URL:https://api.openai.com}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
~~~

In this example:

- OPENAI_API_KEY comes from a secret or environment variable.
- OPENAI_BASE_URL is the chosen API host; the default value is the OpenAI service host.
- OPENAI_CHAT_MODEL is the model ID that the account is permitted to use.

Exact property names depend on the provider starter and Spring AI version. With other providers, namespaces, endpoints, and model selection may differ completely. Do not copy OpenAI configuration to Azure OpenAI or an OpenAI-compatible service without checking the corresponding integration documentation.

With some OpenAI-compatible providers, the base URL may point to a custom host or internal gateway. Verify how the starter combines the base URL with the API path. Avoid appending /v1 or /chat/completions twice if the starter property already appends the path.

## 5. Checking Environment Variables and Profiles

Spring Boot supports relaxed binding from property names to environment variables. Example for the OpenAI namespace:

| Property | Corresponding Environment Variable |
|---|---|
| spring.ai.openai.api-key | SPRING_AI_OPENAI_API_KEY |
| spring.ai.openai.base-url | SPRING_AI_OPENAI_BASE_URL |
| spring.ai.openai.chat.options.model | SPRING_AI_OPENAI_CHAT_OPTIONS_MODEL |

If application.yaml uses the OPENAI_API_KEY placeholder, the process needs the OPENAI_API_KEY variable. If configured directly via SPRING_AI_OPENAI_API_KEY, Spring Boot can bind that variable using relaxed binding.

Do not mix these two approaches unintentionally. Standardize on one convention per environment and verify the value source being used. An environment variable set in your current terminal is not automatically present in an IDE, service manager, or previously started container.

Profiles can also change the endpoint or model:

~~~yaml
# application-staging.yaml
spring:
  ai:
    openai:
      base-url: ${STAGING_AI_BASE_URL}
      chat:
        options:
          model: ${STAGING_AI_MODEL}
~~~

When running with the staging profile, verify that STAGING_AI_BASE_URL and STAGING_AI_MODEL are supplied to the right process. Do not commit real API keys to application-local.yaml or other profile files.

## 6. Verifying the API Key

When encountering 401 or 403, check in order:

1. Does the secret exist in the runtime environment?
2. Does the environment variable name match the placeholder/property?
3. Did copying introduce quotes, leading/trailing whitespace, or newline characters?
4. Does the key belong to the right provider, project, organization, or resource?
5. Has the key expired, been revoked, or been rotated?
6. Does the key have permission to call the required API/model?
7. Is there an IP allowlist, private network, or region restriction policy?

An API key is usually a bearer credential secret. Do not log the key, do not print the entire Environment, do not include the key in exception messages, and do not take screenshots of configuration containing the key. When checking environment variables, record only whether the variable exists and is non-empty; never print its value.

If you suspect a key was leaked, revoke/rotate it following the provider's procedure and update the secret store. Do not send keys via chat, public tickets, or commits. After rotation, restart or reload the appropriate process if secrets are read at startup.

### 6.1. Checking Configuration Presence Without Printing Secrets

You can log the boolean presence of properties:

~~~java
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

import jakarta.annotation.PostConstruct;

@Component
public class AiConfigurationCheck {

    private final Environment environment;

    public AiConfigurationCheck(Environment environment) {
        this.environment = environment;
    }

    @PostConstruct
    void reportConfigurationPresence() {
        boolean apiKeyPresent = StringUtils.hasText(
            environment.getProperty("spring.ai.openai.api-key"));
        boolean baseUrlPresent = StringUtils.hasText(
            environment.getProperty("spring.ai.openai.base-url"));
        boolean modelPresent = StringUtils.hasText(
            environment.getProperty("spring.ai.openai.chat.options.model"));

        // Log configuration presence only; never log the secret value.
        System.out.printf(
            "AI config presence: apiKey=%s, baseUrl=%s, model=%s%n",
            apiKeyPresent, baseUrlPresent, modelPresent);
    }
}
~~~

This example only checks for the presence of three properties; it does not verify whether the key is accepted by the provider or whether the model is available. In production applications, use an appropriate logger and health/diagnostic component instead of System.out; never put sensitive values into logs.

## 7. Checking the Base URL and Endpoint

The base URL and full endpoint are not always identical strings. Spring AI or a provider starter may combine the base URL, API path, and API version according to configuration. An OpenAI-compatible gateway may use a different path than the provider's official endpoint.

Verify:

- The scheme is https in production environments.
- The hostname matches the provider, resource, and region.
- The port is correct and allowed by the firewall.
- The base path is correct.
- The API version/path is neither missing nor duplicated.
- Chat completions endpoints are not mixed with embeddings or audio endpoints.
- Any proxy/gateway does not rewrite paths or require custom headers.

For example, if logs show requests hitting a path with duplicate segments like /v1/v1, both the base URL and completions path may be adding the version. If requests go to the default host when an internal gateway was expected, check profile and property precedence.

Do not substitute an IP address for the endpoint "to test quickly." Doing so can break TLS hostname verification, region-based routing, and load balancing. Fix DNS or configure the correct endpoint instead of disabling certificate verification.

## 8. Distinguishing a Wrong Endpoint from a Wrong Model

A 404 can come from either the endpoint path or the model name. How to tell them apart:

1. Check whether the host and path match the API operation the starter calls.
2. Check the HTTP method.
3. Verify the model ID/deployment name in the provider console or documentation.
4. Verify that the model belongs to the project/resource/region used by the API key.
5. Check whether the model supports the request type being sent, such as chat, embedding, image, or audio.
6. Check whether a model alias was deprecated or requires a specific versioned name.

A model name that is valid in another project may still be unavailable to the current credentials. An Azure OpenAI deployment name does not necessarily match the underlying base model name. A model ID in the provider's catalog may also differ from the deployment name configured on your resource.

Do not swap in a similar-looking model name based on guesswork. Verify the exact name, access permissions, and capabilities before changing it.

## 9. Testing HTTP Connectivity Independently of Spring AI

When you need to separate a Spring configuration issue from a provider/network issue, you can send a minimal request directly to the verified endpoint. The following example is only for an OpenAI-compatible API using chat completions. Set the full endpoint per the provider documentation and use test credentials with minimal privileges.

~~~bash
export AI_CHAT_ENDPOINT="https://provider.example/v1/chat/completions"
export AI_API_KEY="load-from-your-secret-store"

curl --silent --show-error --fail-with-body \
  --request POST "$AI_CHAT_ENDPOINT" \
  --header "Authorization: Bearer $AI_API_KEY" \
  --header "Content-Type: application/json" \
  --data '{
    "model": "YOUR_MODEL_ID",
    "messages": [
      {"role": "user", "content": "Reply with OK"}
    ]
  }'
~~~

The strings provider.example and YOUR_MODEL_ID are placeholders, not real endpoints or models. Do not run this example with a key written directly into command history. Load secrets via a secret manager or secure environment mechanism. Across operating systems and shells, exporting environment variables may differ.

If the direct request succeeds while Spring AI fails, focus on property binding, base URL/path composition, model options, injected beans, and starter version. If the direct request also fails, focus on credentials, endpoint, permissions, region, quota, and network.

Do not use this sample request for Azure OpenAI or providers with a different API contract without adjusting the URL, headers, API version, and body according to their documentation.

## 10. Checking the Model Name and Model Capabilities

A valid model name does not guarantee a valid request. The model may not support certain capabilities or options:

- Specific chat completion or response APIs.
- Streaming.
- Tool/function calling.
- JSON/structured output.
- Vision/image input.
- Audio input/output.
- Context window or output token limits.

If the provider returns model not found, check the ID. If it returns unsupported parameter/capability, the model may exist but not support the option sent. Try a minimal request with a plain text message and basic options, then add features one at a time.

For Azure OpenAI, configuration typically requires the deployment name and resource endpoint along with the integration's API version. For OpenAI-compatible providers, the model name may be mapped by a gateway. Follow the documentation for your specific starter and account.

## 11. Detailed Diagnostics by Status Code

### 401 Unauthorized

Check for a missing, wrong, revoked key, or an incorrectly formatted header. With bearer authentication, requests generally require an Authorization header formatted as specified by the provider. Do not assume all providers use the same header mechanism; some services use a dedicated API key header.

### 403 Forbidden

The credential may be valid but lack permission to access the model, project, or resource. Check roles, project association, organization, subscription, region restrictions, and network policies. Do not attempt to fix this by repeatedly generating new keys if the root cause is permissions.

### 404 Not Found

Check the URL path, API version, resource name, model ID, or deployment name. If the host is right but the route is wrong, the request may reach the gateway without reaching the intended operation.

### 400 Bad Request

Read the provider error code and indicated field. Check model options, role/message format, context limits, content type, multimodal payload, and tool schemas. Try a minimal request and add configuration step by step.

### 429 Too Many Requests

Distinguish rate limits (requests/tokens per time window) from quota/billing limits. Check Retry-After, token/request quotas, concurrency, and project usage. Retries require backoff and a maximum attempt limit; retrying continuously will not fix an exhausted quota.

### 5xx and Network Errors

Record the request ID, timestamp, region, status, and latency. Check the provider status page and internal gateways. If errors occur only from one subnet or environment, investigate proxies, DNS, firewalls, TLS, and outbound routes before changing models.

## 12. Checking DNS, Proxy, and TLS

If the application receives no HTTP response, the failure may occur before the request reaches the provider:

1. Resolve the hostname from the exact environment running the application.
2. Check outbound ports and firewall rules.
3. Check proxy environment/configuration and proxy authentication.
4. Check the TLS truststore and certificate chain.
5. Check the system clock if TLS certificates are reported as not yet valid or expired.
6. Check container/Kubernetes network policies.

Do not disable TLS certificate validation in production to bypass handshake errors. Do not hard-code provider IP addresses, because IPs can change and certificates still require hostname verification. If your organization uses TLS inspection, configure the truststore according to internal security procedures.

## 13. Checking Beans and Provider Starters

In applications with multiple providers, verify that ChatClient is using the right ChatModel:

- Are there multiple ChatModel beans?
- Is any bean marked Primary causing injection to pick the wrong one?
- Does the constructor use Qualifier with the exact bean name?
- Which provider auto-configured ChatClient.Builder?
- Is a custom ChatModel or wrapper altering the endpoint/model?
- Is a test/mock configuration accidentally active in the staging/production profile?

Example creating a ChatClient from a specific ChatModel:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiClientConfiguration {

    @Bean
    ChatClient supportChatClient(
            @Qualifier("supportChatModel") ChatModel chatModel) {
        return ChatClient.builder(chatModel).build();
    }
}
~~~

The bean name supportChatModel is an application-defined example. Verify that the bean is created from the right provider starter, endpoint, and credentials. When multiple models exist, do not rely on component scan order to choose a provider.

## 14. Testing a Minimal Request via ChatClient

After verifying configuration, run a simple request with a non-sensitive prompt:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class AiConnectivityProbe {

    private final ChatClient chatClient;

    public AiConnectivityProbe(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String verify() {
        return chatClient.prompt()
            .user("Reply with the single word OK.")
            .call()
            .content();
    }
}
~~~

This is an active probe that can consume quota and incur cost. Run it only for on-demand diagnostics or in integration tests—not repeatedly inside every health check. If the application has multiple ChatClients, inject the explicitly qualified client instead of the default builder.

A successful probe confirms a basic path works at the time of testing. It does not prove that all model options, streaming, tool calling, embeddings, or multimodal requests work.

## 15. Building Health Checks Without Increasing Cost

Distinguish between:

- **Liveness:** Is the process still alive?
- **Readiness:** Is the application ready to receive traffic?
- **Provider connectivity diagnostic:** Can the provider be reached at the moment of inspection?

Do not call real models inside every liveness probe. Orchestrators may invoke probes frequently across many replicas simultaneously, incurring cost or triggering rate limits. Readiness can rely on mandatory configuration verified at startup, or a controlled probe with cached results, short timeouts, and bounded frequency.

If the provider is temporarily unavailable, readiness decisions depend on the use case. An application might continue serving non-AI features or queue AI requests. Never allow health checks to create unbounded retry loops.

## 16. Logging and Sharing Errors Safely

A useful diagnostic log should include:

- Timestamp and correlation ID.
- Selected provider/starter and model ID (if non-sensitive).
- Normalized host/route without credentials or sensitive query parameters.
- HTTP status and provider error code.
- Filtered exception class and root cause.
- Active profile and config source name when needed.
- Provider-returned request ID.

Do not log:

- API keys, Authorization headers, or secret manager responses.
- The entire Environment or configuration objects containing secrets.
- Prompts/responses containing personal data without approval.
- URLs with signatures or tokens in query parameters.
- Full stack traces in responses sent to end users.

When sending logs to support teams, redact keys, emails, account IDs, prompts, and customer data. A provider request ID is usually far more helpful than sharing credentials or full request bodies.

## 17. Ordered Diagnostic Workflow

Follow each step and record the outcome to avoid changing multiple variables at once:

1. Record the status code, provider error code, request ID, and timestamp.
2. Identify the exact provider starter and ChatModel in use.
3. Check the active profile and runtime configuration sources.
4. Confirm the API key is present without printing its value.
5. Verify the key belongs to the right project/resource, is still valid, and has required permissions.
6. Verify the hostname, base URL, API path, version, and region.
7. Verify the model ID or deployment name and its capabilities.
8. Send a minimal HTTP request to the exact endpoint if permitted.
9. Run a minimal request through ChatClient.
10. Reintroduce model options, streaming, tools, or multimodal inputs one by one.
11. Document the change that resolved the issue and update the configuration/secret store.
12. Revoke any exposed key, purge sensitive logs per policy, and retest after rotation.

## 18. Quick Decision Table

| Check Result | Next Action |
|---|---|
| API key property is empty | Fix secret injection, placeholder, or environment variable name |
| Key is present but returns 401 | Check key value in secret store, expiry, revocation, and header |
| 403 with a valid key | Check scope, project, role, resource, and region policy |
| DNS/TLS failure | Check hostname, proxy, firewall, truststore, and network route |
| HTTP 404 from the right host | Check API path/version, model ID, and deployment name |
| HTTP 400 with a valid model | Check request body, options, and capabilities |
| Direct HTTP succeeds, Spring AI fails | Check binding, path composition, starter version, and bean injection |
| ChatClient probe succeeds but use case fails | Check prompt, context size, tools, RAG, and use-case model options |
| Only one profile fails | Compare config sources and secret injection across profiles |

## 19. Pre-Closure Checklist

- [ ] Identified the actual provider and starter.
- [ ] Confirmed runtime configuration, active profile, and property sources.
- [ ] API key is loaded and does not appear in logs.
- [ ] Key belongs to the right project/resource and has appropriate permissions.
- [ ] Base URL, path, API version, and region match provider documentation.
- [ ] Model ID or deployment name is exact and permitted.
- [ ] A minimal request works via both the endpoint and ChatClient.
- [ ] Advanced options were re-added step by step.
- [ ] TLS validation was not disabled and secrets were not written into source files.
- [ ] Logs/shared error details were redacted.
- [ ] Any suspected exposed key was rotated and the process picked up the new secret.

Diagnosing API key, endpoint, and model name errors is most effective when checking layer by layer: runtime configuration, credentials, network/endpoint, model capabilities, and Spring AI beans. Status codes narrow down the area, but you should also read provider error codes and request IDs. Once a minimal request succeeds, gradually add application features back to pinpoint the exact failing configuration while keeping secrets and user data out of logs.
