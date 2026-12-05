# Managing API Keys, Service Endpoints, and Model Names

A Spring Boot application using Spring AI needs to know how to authenticate with the provider, which service address receives requests, and which model will process tasks. These three values typically vary by deployment environment or provider. Hardcoding them in source code makes the application difficult to move across environments, hard to switch models, and prone to leaking credentials.

Spring AI provides abstractions such as `ChatModel`, `ChatClient`, `Prompt`, and `ChatResponse`; Spring Boot provides mechanisms to load configuration from files, profiles, environment variables, and external sources. Combining the two keeps connection configuration at the deployment layer while using a unified API in code. This lesson focuses on three core values: API key, service address (base URL/endpoint), and model name (model ID or deployment name).

## Learning Objectives

After this lesson, you will be able to:

- Distinguish between an API key, base URL, and model ID.
- Configure a Spring AI provider using Spring Boot properties.
- Supply secrets via environment variables or a secret manager without committing them to the repository.
- Separate local, test, staging, and production configurations.
- Choose a default model and control per-request model overrides.
- Configure custom endpoints or API-compatible provider services.
- Recognize and handle authentication, endpoint, model, quota, and connection errors.
- Safely test configuration binding and provider integration.

## 1. Distinguishing the Three Connection Details

### API Key: How Does the Application Authenticate?

An API key is a credential issued by the provider or gateway platform. The application sends the key using the authentication mechanism required by the API so the provider can identify the project, account, permissions, and usage limits.

An API key typically has the following characteristics:

- Tied to a specific account, project, workspace, or permission scope.
- May be restricted by model, endpoint, budget, or access permissions.
- Can be revoked or rotated if suspected of compromise.
- Is not business data and must never be sent to browsers or end users.

Do not confuse an API key with a model name. A valid key does not mean the account is permitted to call every model. A provider may return an authorization or model-unavailable error even when authentication succeeds.

### Service Address: Where Are Requests Sent?

The service address is usually configured as a base URL. It identifies the server or gateway called by the provider adapter's HTTP client. Depending on the provider, the adapter may append API paths to the base URL automatically.

Examples of address types:

- Default endpoint published by the provider.
- Dedicated organizational or cloud-region endpoint.
- Internal gateway used for routing, usage tracking, or policy enforcement.
- Locally running service, such as a model server on a development network.

Do not guess the full API path solely from the host. Use the exact base URL format required by the Spring AI starter and provider; some adapters append paths and versions to the URL themselves.

### Model Name: Which Model Does the Request Target?

The model ID is the identifier used by the provider to select a model. It can be a public model name, a gateway-assigned alias, or an organization-created deployment name. On some platforms, the deployment name passed by the application differs from the underlying base model name.

The model ID must match the provider and account in use. A model name that exists on provider A does not necessarily exist or have the same capabilities on provider B. Models can also differ in context window, output limits, streaming support, tool calling, structured output, and media handling.

| Property | Question Answered | Illustrative Example |
|---|---|---|
| API key | Who is allowed to call? | Secret issued by the provider |
| Base URL | Which server is called? | Provider endpoint or internal gateway |
| Model ID | Which model does the server use? | `gpt-4o-mini`, `llama3.2`, or deployment name |

These three values are related but not interchangeable. When a request fails, determine whether the failure lies in authentication, network addressing, or model identification before changing configuration.

## 2. How Spring Boot Loads Configuration

Spring Boot aggregates configuration values from multiple sources, such as `application.yml`, profile-specific files, environment variables, system properties, and command-line arguments. Higher-precedence sources can override defaults in configuration files. This lets you keep defaults in the repository while supplying environment-specific values at deployment time.

For example, a configuration file can reference environment variables:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      base-url: ${OPENAI_BASE_URL:https://api.openai.com}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:gpt-4o-mini}
          temperature: 0.2
          max-tokens: 800
```

In this example:

- `OPENAI_API_KEY` must be supplied by the environment; there is no default secret in YAML.
- `OPENAI_BASE_URL` can override the default endpoint when using a gateway or private endpoint.
- `OPENAI_CHAT_MODEL` can switch models per environment; if omitted, the example uses an illustrative default model.
- `temperature` and `max-tokens` are request parameters; valid ranges and support depend on the model and provider.

The prefix and property names above belong to Spring AI's OpenAI starter configuration. Other providers have their own namespaces and property names. Always consult the documentation for your exact Spring AI and starter version; do not copy OpenAI properties to Ollama, Azure OpenAI, or other providers.

If a value is required, let the application detect its absence early. For example, `${OPENAI_API_KEY}` without a default prevents Spring from resolving the placeholder during binding. That is usually much better than starting successfully and failing only when a user invokes an AI feature.

## 3. Managing API Keys Safely

### Never Place Keys in Source Code

Do not write API keys directly into:

- `application.yml`, `application.properties`, or any committed configuration file.
- Java source code, test fixtures, or internal documentation examples containing real keys.
- Dockerfiles, image layers, deployment scripts, or recorded command lines.
- Logs, exception messages, traces, metric labels, or responses returned to clients.

A key that was once committed must still be treated as potentially compromised, even if a later commit removes it from the file. Revoke or rotate the key with the provider, audit where it was used, and update secrets across affected environments.

### Supplying Keys via Environment Variables

In development, environment variables can be configured in the IDE's Run Configuration or in a terminal session. In production, the deployment platform should inject secrets into the application process or provide them via a secret manager.

Example YAML referencing only the variable name:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
```

The environment variable name is an application convention; the actual value is provided by the environment. Do not store real key values in a committed `.env` file. If using a local `.env` file, add it to `.gitignore`, restrict read permissions, and never share it over chat or tickets.

### Using a Secret Manager in Deployment

In real systems, a secret manager or deployment platform vault controls who can read keys, audits access, and handles rotation and revocation. Deployment pipelines can fetch secrets from the vault and inject them into containers or processes. The application simply reads configuration through interfaces supported by Spring Boot.

Issue separate keys per environment or workload when supported by the provider. If a test environment key leaks, the blast radius will not automatically include production. Grant minimum required permissions, set budget caps, and configure unusual-usage alerts if the provider supports them.

### Never Send API Keys to the Frontend

If the application has a web or mobile frontend, only the Spring Boot backend holds the API key. The browser calls application endpoints; the backend authenticates the user, checks authorization, and calls the provider. Never embed keys in JavaScript, frontend build variables, mobile apps, or URL query strings. Client-side code can be extracted and keys can be abused unexpectedly.

### Rotation and Revocation

When rotating keys, a safe workflow typically includes:

1. Create a new key with the minimum required permissions.
2. Update the secret in the target environment.
3. Deploy or reload the application using the platform's configuration mechanism.
4. Verify requests succeed with a bounded smoke test.
5. Revoke the old key after confirming no workloads still depend on it.
6. Monitor logs and usage to catch lingering calls with the old key or errors with the new key.

Never log the key to confirm rotation. Confirm only that the configuration loaded and the test request succeeded.

## 4. Configuring the Service Address

### Using the Provider's Default Endpoint

If the application calls the public API using the starter's default configuration, you usually do not need to set the base URL manually. Configure an endpoint only when you have a specific requirement such as a gateway, private endpoint, proxy, or API-compatible service.

Example OpenAI configuration with the default endpoint explicitly written:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      base-url: ${OPENAI_BASE_URL:https://api.openai.com}
```

The default value in this example is illustrative. If your starter already supplies its own default, you can omit `base-url` to use the starter default.

### Using a Gateway or Custom Endpoint

An organization may place a gateway between the application and provider for centralized management, quota enforcement, usage tracking, or network control. In that case, the base URL points to the gateway in the format supported by the adapter.

Before changing the endpoint, verify:

- Whether the gateway supports the exact API paths, versions, and HTTP methods sent by the adapter.
- Whether the authentication mechanism is compatible with the provider adapter.
- Whether the gateway forwards streaming, tool calling, and structured output if required by the application.
- Whether TLS certificates, DNS, proxies, and network policies align properly.
- Whether the endpoint is authorized to receive the types of data the application sends.
- Whether gateway timeouts and request limits are compatible with the application.

Do not assume every "OpenAI-compatible" service supports all features or interprets options identically. Test the exact capabilities your application actually uses.

### Locally Running Services

Some providers run a server on a developer workstation or internal network. For example, with Ollama, configuration might look like:

```yaml
spring:
  ai:
    ollama:
      base-url: ${OLLAMA_BASE_URL:http://localhost:11434}
      chat:
        options:
          model: ${OLLAMA_CHAT_MODEL:llama3.2}
```

The model name must already be available in the Ollama environment and supported by the provider. If Spring Boot runs in a container, `localhost` typically points to that container itself; when Ollama runs in another container or host, use a hostname or network address reachable from the application container.

Unencrypted HTTP addresses should only be used locally or on networks controlled per policy. Over untrusted networks, use HTTPS and verify TLS certificates. Never disable TLS verification just as a temporary workaround for certificate errors.

### Never Accept Arbitrary Base URLs from Users

The base URL is infrastructure configuration managed by the deployment team. Never let end users submit an arbitrary URL for the backend to call. Doing so can introduce SSRF vulnerabilities, enabling requests to metadata services, internal networks, or unauthorized services.

If the product genuinely needs endpoint selection, map a controlled selection code to a server-side endpoint allowlist. Validate scheme, hostname, port, and network destination against policy; never build an HTTP client directly from user-supplied URL strings.

## 5. Managing Model IDs and Deployment Names

### Selecting a Default Model

The default model is typically configured under the provider's `chat.options` section. For example:

```yaml
spring:
  ai:
    openai:
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:gpt-4o-mini}
```

The name `gpt-4o-mini` in the example is illustrative. Choose a model available in your project/provider and verify access permissions, pricing, token limits, deployment region, and supported features.

Do not confuse models meant for chat with models meant for embeddings, reranking, or media tasks. Each task type may require a separate starter, model, and options. For example, an embedding model cannot necessarily be used as a `ChatModel`.

### Model IDs and Deployment Names

Some platforms offer organization-created private deployments. The application may need to pass a deployment name instead of the underlying base model name. Exact names and property locations depend on the provider adapter. Therefore, document clearly in deployment notes whether a configuration variable represents a model ID, deployment name, or gateway alias.

Avoid overly generic variable names like `MODEL` when one application uses multiple models for different tasks. Names such as `OPENAI_CHAT_MODEL`, `SUMMARY_CHAT_MODEL`, or `EMBEDDING_MODEL` express intent much better, provided they do not create conflicting configuration sources.

### Controlling Per-Request Model Overrides

Spring AI allows certain options to be set in default configuration and overridden per request via `ChatOptions` or provider-specific options. This is useful when a single application has multiple tasks requiring different models.

If allowing per-task model selection:

- Maintain an approved model list on the backend.
- Map business task codes to configured model IDs.
- Verify the model supports required features and has access permissions.
- Restrict override privileges to the service/adapter; never accept arbitrary model names from public requests.
- Record the actual model used in telemetry without logging secrets.

For example, a use case can request a `summary` or `classification` task; the adapter maps those two tasks to approved configuration. The use case does not need to know provider model names. This makes it easy to change models per environment or cost policy without letting users control AI resources directly.

### Changing Models Can Change Behavior

A new model may differ from the old one in tokenization, context limits, quality, latency, cost, and tool behavior. Before changing the default model, test prompts, structured output, streaming, usage metadata, and quality criteria for your use cases. Never assume changing a configuration string is enough to guarantee compatibility.

## 6. Separating Configuration by Environment

An application can keep shared properties in `application.yml` and environment differences in profile files:

```text
src/main/resources/
  application.yml
  application-local.yml
  application-test.yml
  application-staging.yml
  application-prod.yml
```

Example shared file:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
```

For example, `application-local.yml` can point to a local gateway endpoint or a model server on the development network:

```yaml
spring:
  ai:
    openai:
      base-url: ${OPENAI_BASE_URL:http://localhost:8081}
```

Production should obtain API keys and endpoints from the deployment system or a secret/config manager. Never store real keys in `application-prod.yml`. Using HTTP or a local model in the local profile does not mean that configuration should ever carry over to production.

Activate profiles through the runtime environment configuration, such as `SPRING_PROFILES_ACTIVE=local`. Verify the active profile in startup logs or secured actuator/config diagnostics; never print secret values when displaying configuration details.

## 7. Using Configuration with `ChatClient` and `ChatModel`

When a Spring AI starter auto-configures `ChatModel`, the application can inject `ChatClient.Builder` to construct a client:

```java
@Configuration
public class AiClientConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder.build();
    }
}
```

The integration or adapter layer then uses `ChatClient` to send prompts:

```java
@Service
public class ProductAnswerService {
    private final ChatClient chatClient;

    public ProductAnswerService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String answer(String question) {
        return chatClient.prompt()
            .system("Answer concisely based on the provided data.")
            .user(question)
            .call()
            .content();
    }
}
```

This example illustrates using an already-configured client. In a cleanly layered application, `ProductAnswerService` should serve as an adapter or integration component; business use cases should depend on an application interface so adapters can be swapped and tested independently.

`ChatClient.Builder` typically inherits the `ChatModel` auto-configured by the starter. When configuring multiple providers or multiple models, determine explicitly which builder/model is injected. Use `@Qualifier`, `@Primary`, or conditional bean configuration; never let the application pick the wrong provider because multiple beans of the same type exist.

## 8. Validating Configuration and Failing Early

A valid configuration must satisfy at least three conditions: the key can be loaded and used for authentication, the endpoint is reachable and serves the right API, and the model ID is valid for the provider/account. Successful property binding alone does not prove all three conditions hold.

### Startup Checks

You can use validation for application-managed properties, such as logical profile names, input limits, or allowed alias lists. Avoid copying API keys into a custom properties class if the starter already provides the corresponding property.

Static configuration checks should confirm:

- Required environment variables are supplied.
- The base URL has a valid scheme and host per policy.
- The model ID is non-empty and belongs to the list deployed for the environment.
- Token limits and timeouts are positive numbers within chosen bounds.
- The active profile and provider starter match the configuration.

### Controlled Smoke Tests

A smoke test can send a short prompt to the provider after deployment to confirm authentication, endpoint, and model work. Keep costs bounded, omit real user data from the request, and avoid running it too frequently. Do not make paid model requests every time a load balancer hits a health check endpoint.

### Never Log Sensitive Configuration

You may log the provider, model ID, profile, filtered host, and configuration status. Never log API keys, Authorization headers, or the full environment. When logging endpoints, check whether internal endpoints contain sensitive info in paths or query parameters.

## 9. Diagnosing Common Errors

| Symptom | Possible Cause | Investigation and Fix |
|---|---|---|
| `401 Unauthorized` | Missing, invalid, expired key, or wrong transmission method | Check environment variables, secret binding, and auth mechanism; rotate key if needed |
| `403 Forbidden` | Valid key, but project lacks permissions | Check permissions, project, region, or provider policies |
| `404` or model not found | Wrong base URL/path or wrong model/deployment name | Verify endpoint and model identifier against the provider |
| DNS/connection refused | Wrong host, service not running, or network blocked | Check DNS, port, firewall, container networking, and service status |
| TLS/certificate error | Invalid certificate or trust store missing CA | Fix certificate chain or trust store; never disable TLS verification in production |
| `429 Too Many Requests` | Rate limit or quota exceeded | Check quota, concurrency, retry-after headers, and backoff |
| Quota/billing error | Budget exhausted or billing not enabled | Check project, billing status, and usage limits |
| Request succeeds but uses unexpected model | Profile/property override or request-level option override | Check higher-precedence config sources and final model option |
| Request timeout | Slow endpoint, gateway latency, or timeout too short | Measure per-hop latency and set timeouts suited for the task |

When troubleshooting, never paste API keys or Authorization headers into tickets. You can provide request IDs, timestamps, provider, model, error codes, and sanitized endpoints.

## 10. Testing Configuration and Integration

Divide tests into distinct levels:

1. **Property binding tests**: confirm defaults, environment variable overrides, and detection of missing required properties.
2. **Profile tests**: confirm local/test/prod load their defined endpoints and models.
3. **Bean wiring tests**: when multiple `ChatModel` or `ChatClient` beans exist, verify adapters receive the right bean.
4. **Adapter tests**: use mocks or fakes to confirm prompts, options, and responses map properly.
5. **Integration tests**: call a real provider using a scoped test key, approved model, and non-sensitive data.

Configuration test examples should focus on verifying the application reads the right properties rather than comparing real API keys. Use dummy values for test contexts when adapters make no network calls. If a test boots full Spring AI auto-configuration, guarantee that dummy values cannot accidentally target production.

Integration tests should confirm the provider authenticates, the endpoint accepts requests, and the specified model responds. Because LLM output is non-deterministic, do not assert on a fixed response string. Verify completion status, format, required fields, and appropriate quality criteria instead.

## 11. Mistakes to Avoid

| Mistake | Impact | Better Practice |
|---|---|---|
| Committing API keys to YAML | Secrets leaked in Git history and build artifacts | Use secret injection |
| Sending keys from the frontend | Users can extract and abuse the key | Call providers only from the backend |
| Accepting arbitrary endpoints from user requests | SSRF risk and internal network access | Use a server-managed endpoint allowlist |
| Using another provider's model ID | Model-not-found errors or mismatched capabilities | Verify models per provider and account |
| Reusing one `MODEL` variable for every task | Hard to tell which model serves which feature | Name configuration properties by provider/task |
| Switching models without running integration tests | Can break tools, streaming, or structured output | Run compatibility and quality tests |
| Printing full configuration at startup | Can expose keys or internal endpoints | Log status and sanitized values only |
| Using HTTP or disabling TLS in production | Data and credentials can be intercepted | Use HTTPS and verify certificates |

## 12. Deployment Configuration Checklist

When rolling out a Spring AI feature to a new environment, follow this sequence:

1. Choose the provider and confirm the starter/version in use.
2. Identify the default endpoint, gateway, or private endpoint the application is permitted to call.
3. Select a model ID or deployment name compatible with the provider and required features.
4. Create an environment-specific API key with minimum necessary permissions.
5. Supply the key via a secret manager or environment variable; never place secrets in the repository.
6. Set base URL and model in the appropriate Spring Boot/profile configuration.
7. Verify properties bind properly, `ChatModel`/`ChatClient` beans initialize cleanly, and no provider conflicts exist.
8. Run a bounded smoke test to verify authentication, endpoint, and model.
9. Monitor usage, latency, quotas, and errors; rotate keys according to security policy.
10. When changing providers or models, re-run integration tests and quality evaluations before rollout.

## Conclusion

The API key establishes authentication credentials, the base URL determines the request destination, and the model ID identifies the processing model. Spring Boot supplies these values from environment-specific configuration; Spring AI uses provider starter properties to build and configure `ChatModel`, enabling `ChatClient` to call models through a unified API.

Keep API keys in a secret manager or environment variables, treat endpoints as trusted infrastructure configuration, and select models from a verified list. When these three values are configured clearly, applications deploy smoothly across environments, errors are easier to diagnose, and the risk of leaked secrets or calling the wrong model drops significantly.
