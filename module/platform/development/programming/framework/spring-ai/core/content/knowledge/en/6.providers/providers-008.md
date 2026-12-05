# Differences in Authentication, Deployment Regions, Quotas, and Access Permissions

When integrating Spring AI, the same `ChatClient` call can be sent to many different model providers. However, authentication mechanisms, data processing locations, usage quotas, and model access permissions differ across OpenAI, Azure OpenAI, Amazon Bedrock, Google Vertex AI, or self-hosted services like Ollama.

Spring AI provides shared APIs such as `ChatModel`, `ChatClient`, `Prompt`, and `ChatResponse`, keeping business code less coupled to each provider's proprietary protocol. This abstraction layer does not make credentials, regions, quotas, or access policies identical. Development teams must configure each provider properly, verify permissions from the actual deployment environment, and handle limits at both the provider and application layers.

## 1. Four categories of differences to verify

| Category | Questions to answer | Consequences if misconfigured |
|---|---|---|
| Authentication | Does the application use an API key, OAuth token, workload identity, or IAM role? How are credentials provisioned and rotated? | 401/403 errors, exposed secrets, or reliance on personal credentials |
| Deployment region | In which region does the endpoint process requests? Is the model available there? Does data cross region boundaries? | Unable to invoke the model, high latency, or data residency violations |
| Quotas and limits | At what scope does the provider cap requests, tokens, concurrency, or cost? | 429 errors, timeouts, growing queues, or budget overruns |
| Access permissions | Does the account have permission to use the required project, deployment, model, and features? | Requests denied despite valid credentials, or only certain models work |

These categories are related, yet not interchangeable. A valid API key does not mean the account is authorized to call every model. A valid region does not mean the model has been enabled in that region. Remaining quota does not help if an IAM policy blocks the operation.

## 2. Authentication by provider

### 2.1. API keys and bearer tokens

Some services issue API keys tied to a project, organization, or workspace. The application sends the key via an authorization header so the provider can identify the caller and enforce permissions, quotas, and billing. Other integrations use short-lived bearer tokens obtained from an identity provider.

For API keys, verify:

- Which project or workspace the key belongs to and what permissions it holds.
- Whether the key is restricted by IP, endpoint, model, or environment.
- Whether the key has an expiration date, revocation status, and rotation procedure.
- Whether keys are shared across local, CI, and production environments.

Never embed keys directly in Java code, committed configuration files, container images, or command-line arguments that may persist in shell history. Read secrets from protected environment variables or a secret manager. When rotating keys, deploy the new credential, confirm requests succeed, and only then revoke the old key according to organizational procedures.

Example OpenAI configuration in `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
```

Property names must be checked against the starter and Spring AI version in use. `OPENAI_API_KEY` must be supplied to the application process at runtime. Never commit real values to the repository.

### 2.2. Azure OpenAI: endpoint, deployment, and Azure identity

With Azure OpenAI, configuration is typically tied to a specific Azure resource. The application needs the resource endpoint, the created deployment name, and the authentication mechanism enabled on that resource. A deployment name may differ from the underlying model name; passing the model name instead of the deployment name can prevent requests from routing properly.

Depending on organizational setup and integration version, authentication can use a resource key or Microsoft Entra ID via an application identity / managed identity. For workloads running on Azure, managed identity or workload identity avoids storing long-lived credentials in application configuration.

Illustrating values supplied via environment variables:

```yaml
spring:
  ai:
    azure:
      openai:
        endpoint: ${AZURE_OPENAI_ENDPOINT}
        api-key: ${AZURE_OPENAI_API_KEY:}
        chat:
          options:
            deployment-name: ${AZURE_OPENAI_DEPLOYMENT}
```

This is a structural example showing the endpoint, key, and deployment; exact properties depend on your Spring AI starter/release and chosen authentication method. If using Entra ID, configure the credential chain or token provider per the corresponding documentation rather than adding a dummy API key just to make configuration start.

### 2.3. Amazon Bedrock: AWS credential chain and IAM

Amazon Bedrock typically relies on AWS identity rather than standalone API keys in the style of API-key services. The application can obtain credentials through the AWS SDK credential provider chain, such as an IAM role attached to a compute workload, an instance/task role, or federated identity authentication. Workloads running on AWS should prefer least-privilege roles rather than embedding long-lived access keys and secret keys in config files.

Region is a critical part of a Bedrock connection. Models, features, and inference profiles can vary in availability by region. IAM policies must also permit the appropriate actions for the invoked APIs and models. When using cross-region inference, understand that data may be processed across the region scope allowed by the inference profile and verify residency requirements before enabling it.

Example region configuration:

```yaml
spring:
  ai:
    bedrock:
      aws:
        region: ${AWS_REGION}
```

Prefixes and properties vary across Bedrock starters and Spring AI versions. Credentials are normally resolved by the SDK from the runtime environment; there is no need to place secret keys in YAML if the workload already has the right role.

### 2.4. Google Vertex AI: project, region, and Application Default Credentials

Vertex AI typically requires specifying a Google Cloud project, a region, and an identity authorized to invoke the service. The application can use Application Default Credentials (ADC), a service account, or Workload Identity depending on the environment. When running on Google Cloud, use an appropriately scoped workload identity instead of baking long-lived service account key files into containers.

The region determines the endpoint and model availability. Not every model or feature is available in every region. Quotas may also be scoped by project, region, model, or request type. Thus, the same credentials might succeed in one project/region yet be denied or out of quota in another.

Illustrative project and location configuration:

```yaml
spring:
  ai:
    vertex:
      ai:
        gemini:
          project-id: ${GOOGLE_CLOUD_PROJECT}
          location: ${GOOGLE_CLOUD_LOCATION}
```

Check the exact property names for the Vertex AI Gemini starter in your release. Grant least-privilege roles to the service account or workload identity and confirm ADC works from within the application process itself.

### 2.5. Ollama and self-hosted services

Local Ollama usually does not require an API key when using the default endpoint on a developer machine. However, that does not mean the endpoint is safe to expose on public networks. If the service is accessed over an internal network, enforce firewall rules, network policies, a reverse proxy, TLS, and gateway-level authentication where appropriate.

A Spring AI application can configure `base-url` pointing to the Ollama host or service. In Docker/Kubernetes, use a hostname resolvable within the corresponding network; `localhost` usually refers only to the current container. When self-hosting models across regions, the operations team must also manage capacity, access controls, logs, patches, and data stored on its own infrastructure.

## 3. Regions, endpoints, and where data is processed

A region is the geographic location or infrastructure zone where a provider serves an endpoint or model resource. Some providers offer regional endpoints; others offer global endpoints or multi-region routing mechanisms. Do not infer where data is processed merely from a hostname or the application server's location.

Before choosing a region, verify:

1. Whether the model and model version are offered in that region.
2. Whether the required APIs or features (chat, embeddings, streaming, tool calling, multimodal) are available.
3. Where prompt data, outputs, and logs are processed/stored, and whether cross-region transfer or cross-region inference occurs.
4. Whether provider terms, organizational policies, and legal requirements allow processing in that location.
5. Whether the endpoint offers acceptable latency and connectivity from where the application runs.
6. What quotas and pricing apply to the model in that region.

### 3.1. Regions are not just about latency optimization

Choosing a region close to the application can reduce network time, but the nearest region is not necessarily the right region. The model might not yet be supported there, quotas might be low, or the organization may have strict data residency requirements. For sensitive data, verify data flows and processing terms before optimizing for latency.

### 3.2. Endpoints and model deployments

Distinguish these concepts:

- **Provider endpoint:** the API address the application connects to.
- **Region/location:** the zone provisioning resources or processing requests.
- **Model ID:** the model identifier recognized by the API.
- **Deployment name:** a deployment name created by a user or organization on a platform, such as an Azure deployment.
- **Inference profile/route:** a provider-managed routing configuration that can affect regions and quotas.

Do not substitute these values for one another. A valid endpoint with a wrong deployment name will still return a model-not-found error. A valid model ID that has not been enabled in the project or region can still be rejected.

## 4. Provider limits and quotas

Providers enforce limits to protect service capacity, allocate resources, and control usage. Limit names and scopes vary, though the following forms are common:

| Limit type | Meaning | Symptoms when hit |
|---|---|---|
| Requests per minute (RPM) | Maximum number of requests within a time window | New requests are rejected or delayed |
| Tokens per minute (TPM) | Input/output token volume processed within a time window | Long prompts or high concurrency get throttled |
| Requests per day (RPD) | Request count per day or quota cycle | Service may reject requests until the cycle resets or quota is raised |
| Concurrent requests | Number of requests processed simultaneously | New requests are rejected, queued, or time out |
| Context/output limit | Maximum tokens for one request or generation | Overly long requests fail, or outputs exceeding limits get rejected/truncated |
| Spending/budget limit | Configured budget or spend cap | Requests may be blocked once account/project thresholds are reached |

A single request can hit multiple quotas simultaneously. For example, an application may stay under RPM yet hit TPM because prompts include large documents. Quotas can vary by model, account tier, project, organization, region, or endpoint. Always consult the quota page for the exact provider, account, and model.

### 4.1. Distinguishing quotas from context limits

Quotas typically govern usage over a time window or concurrent request count. The context window caps the tokens in a single request. `max output tokens` caps what the model is allowed to generate. These three limits have different causes and remedies:

- If exceeding the context window, reduce prompt content, conversation history, or retrieved documents.
- If exceeding the output limit, adjust requested length or configure the output limit within what the model supports.
- If exceeding RPM/TPM/concurrency, pace request rates, lower concurrency, queue work, or request a quota increase.

Raising quota does not fix a prompt that exceeds the context window; shortening prompts does not fundamentally solve hundreds of concurrent requests exceeding concurrency caps.

## 5. Access permissions: valid credentials are not enough

Access control is determined across multiple layers:

- **Identity:** whether the API key, service account, IAM role, managed identity, or OAuth principal is valid.
- **Project/account:** whether the identity belongs to the right project, subscription, account, or organization.
- **Model access:** whether the model is enabled, terms are accepted, permissions are granted, or a deployment is created.
- **API permissions:** whether the identity is authorized to invoke the specific action or endpoint.
- **Region:** whether policies and the model are permitted in the chosen region.
- **Billing:** whether the account/project has valid billing and is not suspended due to payment status.
- **Network:** whether firewalls, private endpoints, VPCs, proxies, or allowlists permit connectivity.

For example, an IAM role might be allowed to call the Bedrock API yet lack permission to invoke a specific model. An Azure key might authenticate against the resource while the deployment name does not exist. A Google service account might sign in successfully yet lack a role or quota in the project. Therefore, when encountering 403 errors, inspect policies and model permissions rather than merely rotating credentials.

### 5.1. Principle of least privilege

Grant permissions tailored to the workload and required actions. A service that only calls a chat model does not need full cloud account administrator privileges. Separate credentials by environment and service, restrict lifetimes or scopes when supported by the provider, record approvers, and maintain a revocation process.

With IAM, prefer workload-bound roles and policies granting only the required actions and models. With API keys, use dedicated keys per application or appropriate project, scope permissions where possible, and monitor activity. Never share personal credentials across production environments.

## 6. Configuring Spring AI per environment

Spring Boot supports environment variables and Spring Profiles to separate configuration. You can keep API keys, endpoints, regions, and models outside source code.

OpenAI example for production:

```yaml
# application-prod.yml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
```

Ollama example for development:

```yaml
# application-dev.yml
spring:
  ai:
    ollama:
      base-url: ${OLLAMA_BASE_URL:http://localhost:11434}
      chat:
        options:
          model: ${OLLAMA_CHAT_MODEL}
```

Activate a profile using `SPRING_PROFILES_ACTIVE=prod` or `--spring.profiles.active=prod`. Provider-specific configuration must match the Spring AI starter and release; do not copy OpenAI properties verbatim to Azure, Bedrock, or Vertex AI because authentication and endpoints differ.

If multiple providers exist in the same application, configure explicit `ChatModel` beans and use `@Qualifier` when building `ChatClient`. Profiles do not automatically alter dependencies on the classpath, nor do they guarantee auto-configuration creates only one model. Verify the bean list, auto-configuration conditions, and routing paths before deploying.

### 6.1. Do not put secrets in logs or prompts

Never include API keys, OAuth access tokens, AWS secret keys, or service account keys in prompts. Never log HTTP Authorization headers, full environment variables, or configuration objects containing secrets. Log fields useful for troubleshooting such as provider, model, region, request ID, status code, and duration; mask identifying data when needed.

Secrets should be supplied to workloads from a secret manager or the platform's credential management system. When key exposure is detected, revoke/rotate per procedure and audit logs, repositories, container images, and build histories that may have captured the key.

## 7. Handling rate limits and authentication errors

### 7.1. Recognizing status codes

Common HTTP status codes:

| Code | Typical meaning | How to handle |
|---|---|---|
| 400 | Malformed request, unsupported parameters, or exceeded request limits | Check payload, model, parameters, and context/output limits |
| 401 | Missing or invalid credentials | Check API key/token, credential source, and expiration |
| 403 | Identity recognized but unauthorized or blocked by policy | Check IAM, model access, project, region, billing, and network policies |
| 404 | Endpoint, model, deployment, or resource does not exist | Check base URL, model ID, deployment name, and region |
| 408/504 | Request or gateway timeout | Check timeouts, provider load, network, and processing time |
| 429 | Rate limit / quota / throttling | Slow down, cap concurrency, respect `Retry-After`, and apply backoff |
| 5xx | Temporary provider or gateway error | Bounded retries with backoff may apply; monitor service status |

Specific error codes and bodies vary by provider. Some providers return 403 for quota or policy limits, while others return 429; inspect the error code and sanitized response body rather than relying solely on the HTTP status.

### 7.2. Controlled retries

When encountering 429 or potentially transient 5xx errors, the application can retry using exponential backoff with jitter. If the response includes `Retry-After`, respect that value within the overall request timeout budget.

```text
delay = min(maxDelay, baseDelay * 2^attempt) + randomJitter
```

Set a maximum retry count, total wait budget, and concurrency limit. Do not retry indefinitely or immediately, as that can worsen throttling. Do not automatically retry 401/403 errors until credentials or permissions are fixed; repeating the same request with the same invalid credential will not make it valid.

For requests with side effects via tool calling, enforce idempotency before retrying. Re-sending a prompt could cause the model to invoke the tool again or repeat a business action if the system lacks an idempotency key and proper confirmation step.

### 7.3. Application-level load shedding and throttling

Provider quotas are external limits; the application should maintain its own safeguards:

- Per-user, per-tenant, or per-task-type rate limiters.
- Semaphores/bulkheads capping concurrent calls.
- Queues for background work processed at a controlled rate.
- Timeouts and circuit breakers to avoid holding resources when a provider is unavailable.
- Per-request token budgets and prompt size limits.
- Clear overload responses instead of letting requests wait indefinitely.

Configure these safeguards based on actual provider capacity and user demand. Do not assume quota is divided evenly across all applications sharing a project; other workloads may consume the same pool.

## 8. Measuring and monitoring by provider

When calling models via `ChatClient`, the application can collect latency, status codes, and usage metadata if returned by the provider. Example:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatResponse;

public class ProviderCallService {
    private static final Logger log = LoggerFactory.getLogger(ProviderCallService.class);

    private final ChatClient chatClient;

    public ProviderCallService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String ask(String question) {
        long start = System.nanoTime();
        ChatResponse response = chatClient.prompt()
                .user(question)
                .call()
                .chatResponse();

        long elapsedMs = (System.nanoTime() - start) / 1_000_000;
        var usage = response.getMetadata().getUsage();

        if (usage != null) {
            log.info("providerCallMs={}, promptTokens={}, completionTokens={}, totalTokens={}",
                    elapsedMs,
                    usage.getPromptTokens(),
                    usage.getCompletionTokens(),
                    usage.getTotalTokens());
        } else {
            log.info("providerCallMs={}, usage=unavailable", elapsedMs);
        }

        return response.getResult().getOutput().getText();
    }
}
```

This snippet assumes the provider and `ChatClient.Builder` are configured per your Spring AI version. Usage metadata may be absent or vary by provider. In real applications, add the selected provider/model/region and request ID to traces or metrics without exposing secrets. The code above measures call duration on the application side; analyzing TTFT, retries, queue time, and network time requires additional instrumentation.

Metrics worth tracking:

- Request count and success rate by provider, model, and region.
- p50/p95 latency distributions, timeouts, and retry counts.
- Rates of 401, 403, 404, 429, and 5xx responses.
- Prompt/completion tokens, estimated cost, and quota utilization when available.
- Concurrent requests, queue depth, and rejection rates at internal rate limiters.
- Upcoming credential expiration or rotation events if supported by the identity system.

Set alerts before quotas or budgets reach their thresholds. Monitor per model and region because one model may approach exhaustion while another still has capacity.

## 9. Ordered diagnostic workflow

When the application cannot call a provider, check in order:

1. **Active profile and effective configuration:** confirm the active profile, endpoint, model/deployment, and region loaded properly.
2. **Credentials:** confirm the secret or identity is available to the process; verify expiration and credential source without printing secret values to logs.
3. **Permissions:** check project/account/subscription, model access, deployment access, IAM policies, and billing status.
4. **Network:** check DNS, TLS, proxies, firewalls, private endpoints, and allowlists from the exact host or container running the app.
5. **Quotas:** check RPM, TPM, concurrency, context limits, and model/region-specific quotas.
6. **Payload:** confirm the model supports the requested parameters, modalities, tool calling, or output formats.
7. **Provider status:** check request IDs, error codes, and provider service status.

This sequence separates configuration, permission, and capacity failures. Do not keep rotating keys when the real root cause is missing model access or a region that does not support the deployment.

## 10. Real-world scenario example

A Spring Boot application running on AWS calls a Bedrock model. During local development on laptops, the team uses the `dev` profile with a test endpoint. When deployed to production, the application receives an IAM role from its compute environment and invokes the model in an approved region.

After deployment, requests return `AccessDenied`. The team should check:

- Is the application running with the expected production IAM role?
- Does the role policy permit calling the exact API and model/inference profile?
- Is model access enabled in that account and region?
- Does the configured region match the model and inference profile?
- If using cross-region inference, does the region scope satisfy data policies?

If requests later return 429, the team checks quotas and concurrency levels, then throttles requests and adds backoff with jitter. Expanding IAM permissions does not solve rate limits; raising quotas does not fix `AccessDenied`. The two issues must be resolved at their respective layers.

## 11. Pre-production provider checklist

- [ ] Identified the provider's authentication mechanism and how credentials are provisioned to the workload.
- [ ] Used a secret manager or workload identity instead of hardcoded long-lived credentials.
- [ ] Confirmed project/account/subscription and model/deployment access permissions.
- [ ] Verified the required model and features are available in the chosen region.
- [ ] Verified data processing locations, cross-region routing, and residency requirements.
- [ ] Documented RPM, TPM, concurrency, context/output limits, and budget.
- [ ] Configured rate limiters, timeouts, bounded retries, and appropriate backoff.
- [ ] Ensured retries do not duplicate side effects from tool calling.
- [ ] Instrumented error rates, usage, latency, and quotas per provider/model/region.
- [ ] Verified logs contain no API keys, tokens, sensitive prompts, or unnecessary personal data.
- [ ] Tested credential rotation/revocation and provider unavailability handling.

## Conclusion

Spring AI unifies how applications invoke models, yet each provider has distinct authentication, regions, quotas, and access controls. Verify identity and model permissions, pick regions that meet both availability and data requirements, understand quotas across requests/tokens/concurrency, and protect the application with rate limiters and controlled retries. In operations, monitor errors and usage per provider/model/region so you can accurately distinguish credential, policy, network, and throttling failures.
