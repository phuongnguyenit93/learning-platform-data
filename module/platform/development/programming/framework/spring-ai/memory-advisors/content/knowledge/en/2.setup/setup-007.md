# Environment-Specific Configuration and Protecting Model Access Keys

When integrating Spring AI into a Spring Boot application, a single `ChatClient` can use the same Java code across developer machines, testing, staging, and production environments. However, **the model invoked, API keys, cost limits, `ChatMemory` repository, and data access permissions** must not be configured identically across all of them.

This lesson belongs to the **Setup** section of the **SPRING_AI_MEMORY_ADVISORS** module: configuring model connectivity and conversation memory components via `ChatMemory`, `ChatMemoryRepository`, `Advisor`s, and, when needed, semantic memory via `VectorStore`. The focus is on managing environment-specific configuration, keeping access keys secret, scoping data properly, and deploying in a verifiable manner.

## 1. Distinguishing Application Configuration from Access Secrets

**Configuration** defines application behavior. **Secrets** grant access to a service. **Conversation data** is business data that may be sensitive; even though it is not an API key, it still requires protection.

| Category | Examples | How to Manage |
| --- | --- | --- |
| General configuration | Model name, `temperature`, window size `maxMessages`, timeouts, RAG retrieval thresholds | Can reside in `application.yml` and profile-specific files; reviewed like source code. |
| Model secrets | LLM API keys, provider tokens, service credentials | Secret manager or secrets injected at runtime; never store real values in Git. |
| Storage secrets | JDBC passwords, Vector Store credentials, search system tokens | Same principles as model API keys; grant least privilege per environment. |
| Conversation data | `UserMessage` and `AssistantMessage` contents, remembered preferences, embeddings | Enforce access control, retention periods, encryption, and appropriate deletion policies. |

Do not confuse **hiding a string in a UI** with protecting a secret: if a key lives in browser-executed JavaScript, client source code, a mobile app, or user-controlled requests, users can still extract it. The backend application should hold the key and call the AI provider on the client's behalf.

Typical flow:

```mermaid
flowchart LR
    U["Authenticated client"] --> B["Spring Boot API"]
    M["Secret manager / runtime env"] --> C["Spring Configuration"]
    C --> A["ChatModel"]
    B --> H["ChatClient + Advisors"]
    H --> A
    A --> P["Model API"]
    H --> R["ChatMemoryRepository"]
    H --> V["VectorStore (if present)"]
```

**API keys go into server-side configuration and the model client's HTTP authentication**, never into prompts or content saved into `ChatMemory`. Conversation messages and retrieved data have their own protection mechanisms.

## 2. Spring Boot Profiles and Configuration Load Order

Spring Boot supports multiple externalized configuration sources, including YAML/properties, environment variables, command-line arguments, profiles, and integrated secret stores. A common layout is:

```text
src/main/resources/
  application.yml
  application-local.yml
  application-staging.yml
  application-prod.yml
```

- `application.yml` holds shared settings and references to environment variables.
- `application-local.yml` adapts to development needs: fewer messages, test stores, lower-cost models where permitted.
- `application-staging.yml` mirrors production dependencies using dedicated staging accounts, data, and keys.
- `application-prod.yml` emphasizes access control, monitoring, storage durability, and resource limits.

Spring Boot selects profiles via `spring.profiles.active` or the `SPRING_PROFILES_ACTIVE` environment variable provided by the runtime platform. For example:

```powershell
# Example selecting a profile when running on a Windows/PowerShell dev machine.
$env:SPRING_PROFILES_ACTIVE = "local"

# Configure OPENAI_API_KEY and OPENAI_CHAT_MODEL in the secure runtime
# environment of your IDE, process, or secret manager; do not put raw
# key values into commands saved in shell history.
```

Environment variables and higher-precedence configuration sources override YAML values according to Spring Boot's externalized configuration rules. Do not hardcode `spring.profiles.active: prod` in shared source code; let the deployment platform select the proper profile. During operations, verify which profile is active without printing secret values.

> **Note:** Spring Boot does not automatically read a `.env` file simply because it exists in the project directory. To use a local secrets file, you must configure an explicit loading mechanism and exclude the file from version control. In staging/production, prefer a secret manager or direct injection by the orchestration platform.

## 3. Configuring Model Connectivity with Placeholders

For an application using an OpenAI `ChatModel` and the corresponding Spring AI starter, the shared file can look like this:

```yaml
# src/main/resources/application.yml
spring:
  application:
    name: spring-ai-memory-advisors
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
          temperature: ${OPENAI_CHAT_TEMPERATURE:0.2}

# "app.memory" is a custom namespace, not a default property
# that makes Spring AI auto-configure MessageWindowChatMemory.
app:
  memory:
    max-messages: ${CHAT_MEMORY_MAX_MESSAGES:12}
```

This approach has several important characteristics:

1. The real value of `OPENAI_API_KEY` stays **outside committed YAML**. Spring Boot resolves the placeholder when constructing provider configuration.
2. `OPENAI_CHAT_MODEL` is explicitly required, preventing an unsuitable model from being used implicitly when switching environments. The model name must be one allowed by the provider at runtime.
3. `OPENAI_CHAT_TEMPERATURE` has an illustrative default value and is not a secret. Verify that the chosen model supports this parameter; not every model accepts the same options.
4. `app.memory.max-messages` is an **application-defined property** and only takes effect if your code reads it and passes it to `MessageWindowChatMemory`. Changing YAML alone does not make the Advisor resize its window automatically.

Depending on the Spring AI version, starter dependencies, configuration properties, bean creation, and memory APIs may vary. The example above illustrates the `spring.ai.openai` property group for OpenAI; if you choose another provider (such as Ollama, Anthropic, or Azure), use the corresponding starter and property group. **Do not place keys from other providers into `spring.ai.openai.api-key` expecting Spring AI to switch providers automatically.**

### Environment-Specific Values

Local development can use a smaller window to reduce token usage while coding:

```yaml
# application-local.yml
app:
  memory:
    max-messages: 6
```

Staging tests with the intended deployment storage model, using an isolated database and account:

```yaml
# application-staging.yml
app:
  memory:
    max-messages: 12

spring:
  datasource:
    url: ${CHAT_DB_URL}
    username: ${CHAT_DB_USER}
    password: ${CHAT_DB_PASSWORD}
```

Production also receives its connection string and password from the deployment environment rather than copying staging values:

```yaml
# application-prod.yml
app:
  memory:
    max-messages: 16

spring:
  datasource:
    url: ${CHAT_DB_URL}
    username: ${CHAT_DB_USER}
    password: ${CHAT_DB_PASSWORD}
```

Both files use the **same variable names**, while the deployment platform supplies **different values and access rights**. If using JDBC for history persistence, in addition to `spring.datasource.*`, you must configure a `ChatMemoryRepository` matching your library version, include the JDBC dependency, and ensure the schema is ready. **Having a `DataSource` does not automatically switch `MessageWindowChatMemory` to JDBC persistence.**

Locally, an `InMemoryChatMemoryRepository` may suffice to test conversation flows; data will be lost when the process stops. In staging/production, choose a repository supporting durable persistence, backups, accurate session retrieval, and deletion policies. If using a `VectorStore` for semantic memory or RAG, configure the vector store's connectivity and permissions separately.

### Recommended Environment Variables Table

| Variable | Contents | Secret? | Deployment Guidance |
| --- | --- | --- | --- |
| `SPRING_PROFILES_ACTIVE` | `local`, `staging`, `prod` | No | Provided by IDE, service manager, or deployment manifest. |
| `OPENAI_API_KEY` | Model invocation key | **Yes** | Injected from secret manager; scoped and rate-limited per environment. |
| `OPENAI_CHAT_MODEL` | Model name selected for the environment | No | Review model version/capabilities before changing. |
| `OPENAI_CHAT_TEMPERATURE` | Output sampling behavior | No | Use only when supported by the model. |
| `CHAT_MEMORY_MAX_MESSAGES` | Maximum messages in the window | No | Bounded according to context budget and spend. |
| `CHAT_DB_URL` | JDBC address/connection string | Potentially sensitive | Do not embed username/password directly in the URL; do not log full URLs containing tokens. |
| `CHAT_DB_USER` | DB connection identity | Potentially sensitive | Distinct user per environment. |
| `CHAT_DB_PASSWORD` | DB password | **Yes** | Supplied via secret manager with a rotation process. |

Document the required variable **names** and configuration ownership; never put real values or live-looking examples into documentation, logs, or public error messages.

## 4. Wiring Memory Configuration into ChatClient

In the Spring AI line using the `ChatMemory` API, the following example demonstrates turning environment configuration into an actual conversation window. It assumes the application has already configured the right `ChatMemoryRepository` bean for the current environment.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemoryChatConfiguration {

    @Bean
    ChatClient memoryChatClient(
            ChatClient.Builder builder,
            ChatMemoryRepository repository,
            @Value("${app.memory.max-messages:12}") int maxMessages) {

        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(maxMessages)
                .build();

        return builder
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

Consequences:

- `maxMessages` controls the **number of messages** in the context window, not token count or question count.
- `ChatMemoryRepository` determines how history is saved/retrieved; window size and storage durability are two independent decisions.
- `MessageChatMemoryAdvisor` injects relevant messages into `ChatClient` calls; no API key or password should ever be put into the `Advisor`.
- These APIs apply to Spring AI branches using `ChatMemory`; on branches migrating to Session Memory, consult the migration guide and update configuration to match your project version.

In the request-handling layer, retrieve a conversation that has been **authenticated and checked for ownership**:

```java
String conversationId = conversationAccessService
        .requireOwnedConversationId(authenticatedUserId, requestedConversationId);

String answer = chatClient.prompt()
        .user(userMessage)
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Here, `conversationAccessService` is a **hypothetical application service**, not a built-in Spring AI API. It represents enforcing authorization before using the ID. An ID like `conversation-1` must not be trusted simply because the client sent it; never let two users accidentally share an ID and read each other's history.

## 5. Supplying Secrets in Local, CI, Containers, and Production

There are several ways to pass secrets into a process. Your choice should balance operability and security:

| Context | Recommended Approach | What to Avoid |
| --- | --- | --- |
| Developer machine | IDE-specific secret configuration or developer secret store; environment variables scoped only to the needed process | Committing keys to `application-local.yml`, typing them into terminal history, or sharing files containing secrets. |
| Automated tests | Fake/stub `ChatModel` for unit tests; low-quota test key for authorized integration tests | Automatically calling paid models on every unit test run. |
| CI/CD | Inject secrets per job/environment with least privilege, restricted to authorized branches and environments | Printing environment variables in logs, passing secrets via artifacts/caches, or baking build arguments into image layers. |
| Container/Kubernetes | Secret manager, Kubernetes Secret, or CSI driver with RBAC; mounted/injected at runtime | Writing keys in Dockerfiles, images, public ConfigMaps, or committed manifests. |
| Production | Secret manager with auditing, access control, rotation, and revocation | Sharing keys with local/staging or failing to control who can read secrets. |

Example of a **secret reference**, containing no literal secret values, in a Kubernetes container configuration snippet:

```yaml
env:
  - name: OPENAI_API_KEY
    valueFrom:
      secretKeyRef:
        name: ai-provider-credentials
        key: openai-api-key
  - name: OPENAI_CHAT_MODEL
    value: "model-approved-for-this-environment"
```

This snippet is **part** of a container spec in a Pod/Deployment, not a complete manifest. The `ai-provider-credentials` Secret must exist in the target namespace. A Kubernetes Secret alone does not imply strong encryption: configure RBAC, encryption at rest where supported, read-access restrictions, and lifecycle management. If your provider supports workload identity instead of long-lived keys, consider that mechanism.

Environment variables avoid placing keys directly in the repository, yet they are **not an absolute vault**: a sufficiently privileged process on the host or anyone permitted to inspect container configuration can read them. Restrict OS privileges, diagnostic tools, and pipeline permissions.

## 6. Protecting Both Conversation Memory Data and Vector Store

Protecting the model key alone is insufficient in an application with memory. `ChatMemoryRepository` stores messages; `VectorStore` can store embeddings, metadata, and indexed text content. These may be private, internal, or subject to deletion requests.

Rules to apply together:

1. **Identity-based data isolation:** each tenant and user may read only conversations they are authorized to access. Enforce this in services/repositories rather than merely prompting the model “not to look at other people's data.”
2. **Filter retrieval before prompt injection:** when querying `VectorStore`, apply appropriate metadata/ACL filters; if the backend cannot guarantee secure filtering, separate collections/indexes or stores by permission boundary.
3. **Minimize stored content:** persist only necessary messages/facts; never store API keys, passwords, session tokens, or authorization headers in transcripts, vector metadata, or tool outputs.
4. **Retention and deletion:** define retention periods for transcripts, long-term memory, embeddings, backups, and caches; ensure deletion or invalidation propagates across all relevant systems.
5. **Encryption and auditing:** use TLS to providers and data stores; encrypt at rest where appropriate; audit access and administrative actions without logging secrets.
6. **Defend against prompt injection:** RAG documents, old messages, and tool outputs are **data** and must never override system policies or instruct the model to leak keys.

A common design pitfall is using the same `conversationId` or the same search filter for all users. The model cannot guarantee leak prevention if the application already injected another user's data into the prompt.

## 7. Preventing Key Leaks via Logging, Tracing, and Admin Endpoints

Secrets can still leak even when absent from Git. Common leak vectors:

- Logging the full Spring `Environment`, bean configurations, `Authorization` headers, or exceptions containing URLs with tokens.
- Enabling HTTP wire/debug logging for an SDK or HTTP client that logs full requests with headers.
- Tracing/observability recording prompts, responses, tool arguments, or metadata containing sensitive information.
- Exposing Spring Boot Actuator `/env`, `/configprops`, `/heapdump`, or admin pages to unauthorized users.
- Returning raw stack traces or provider error messages containing authentication details to the frontend.

Set appropriate log levels, mask/strip sensitive values, and inspect instrumentation settings for the exact library versions in use. Do not rely blindly on default masking. Restrict Actuator access over the network, enforce authentication/authorization, and expose only necessary endpoints.

Useful observability signals are typically **provider, model, status code, latency, token usage, retry count, and truncated/redacted request IDs**, rather than raw payloads or keys. Cost and rate-limit alerts should be configured separately for local, staging, and production.

## 8. Rotating, Replacing, and Revoking Keys

API keys must have a clear operational lifecycle; they cannot simply be created once and used forever. Sample process:

```mermaid
flowchart TD
    A["Create new key with right environment and scope"] --> B["Update secret store"]
    B --> C["Rollout/restart workloads to load key"]
    C --> D["Verify health and a safe test call"]
    D --> E{"Operating stably?"}
    E -- "Yes" --> F["Revoke old key"]
    E -- "No" --> G["Remediate or perform controlled rollback"]
    G --> D
```

- Use **separate keys** per application/environment when the provider supports it for scoped revocation.
- A restart or valid refresh mechanism may be required for processes to read the new secret; updating a value in a secret manager does not guarantee beans or HTTP clients reload automatically.
- Verify all instances are using the new key before revoking the old one, except during emergency revocation for a compromised key.
- If key exposure is suspected: revoke or disable immediately, investigate blast radius, replace, and review logs/billing and any systems sharing the key.
- Never paste old or new keys into tickets, commits, screenshots, stack traces, or chat messages.

Providers may return `401 Unauthorized`/`403 Forbidden` for authentication or authorization failures, while `429 Too Many Requests` usually points to quotas or rate limits. Do not respond to every `429` by rotating keys; check quota status, retry/backoff policies, and cost alerts.

## 9. Verifying Configuration Before Going to Production

An operational verification check can be divided into three layers:

**Layer 1 — Configuration checks:** confirm the active profile, required placeholders are populated, the model matches the environment, and no real keys appear in tracked files. Check variable presence without printing values.

**Layer 2 — Behavioral checks:** send an authorized test request, verify the application uses the expected provider/model; run a two-turn interaction with the same `conversationId` to verify `MessageChatMemoryAdvisor`; restart the service to confirm whether the repository persists durably. Staging tests must hit staging data sources.

**Layer 3 — Authorization/observability checks:** create two independent users, attempt cross-accessing `conversationId` and metadata filters; verify no cross-reads occur; audit logs/tracing/Actuator; verify costs, timeouts, retry behavior, secret rotation, and memory deletion.

### Common Setup Pitfalls

| Symptom | Likely Cause | How to Check and Fix |
| --- | --- | --- |
| Application fails to start due to missing placeholder | Missing `OPENAI_API_KEY`, `OPENAI_CHAT_MODEL`, or required DB variable | Check variable names and profile; inject secrets into the process; never print real keys to debug logs. |
| `401` or `403` from model provider | Wrong, expired, revoked, or under-privileged key | Verify secret store, key scope, and account permissions. |
| `429`/unexpected cost spike | Quota, request rate, oversized prompts, or uncontrolled retries | Monitor usage, backoff, window size, quotas, and concurrency. |
| Fails to “remember” on the next turn | Different `conversationId`, Advisor not attached, or repository/window misconfigured | Check IDs and Advisor wiring; do not dump full conversation contents to logs. |
| History lost after restart | Using an in-memory repository | Switch to a persistent repository for your version; run required migrations/schema setup. |
| JDBC present but DB does not persist properly | `ChatMemoryRepository` not configured properly | Check JDBC beans and dependencies, connection settings, and migrations. |
| RAG returns another tenant's documents | Missing authorization/filter during retrieval | Add ACL filters on queries or isolate stores per tenant. |
| Key rotated but instances still use old key | Process has not reloaded secret/client | Perform a controlled rollout/restart; verify status on every instance. |

## 10. Hands-on Exercise: Verifiable Three-Environment Configuration

**Objective:** run the same Spring Boot codebase with local, staging, and production configurations without copying API keys or passwords into source code.

1. Create `application.yml` and the three profiles as shown. Use an in-memory repository locally; define persistent store connections for staging/prod. Register `MessageWindowChatMemory` and `MessageChatMemoryAdvisor` or the session API matching the Spring AI version you are studying.
2. Supply `OPENAI_API_KEY` and `OPENAI_CHAT_MODEL` via your runtime's secret/environment-variable mechanism. Use test keys scoped specifically to each environment. Never put real keys into Markdown files, unit tests, Git, or command history.
3. Send two consecutive requests with the same ID for an authenticated conversation; demonstrate that the follow-up question understands the context. Send a request as a second user and verify they cannot read the first user's history.
4. Vary `CHAT_MEMORY_MAX_MESSAGES` between local and staging to observe how many messages are supplied; record token usage and latency. Restart the app with the local repository to observe the difference between windowed memory and durable storage.
5. If the application has a `VectorStore`, create test data for two tenants; ensure metadata filters prevent tenant A from retrieving tenant B's data. Audit all logging configurations and management endpoints.
6. Simulate key rotation in a test environment: update the secret, redeploy if needed, confirm connectivity, and then revoke the old key. Record transition time and behavior when a key is invalid.

**Completion criteria:** the application selects the right profile/model, operates when given valid secrets, fails safely when secrets are missing, keeps real keys out of repositories/logs, retrieves only memory owned by the user, tracks costs, and supports rotating keys without modifying source code.

## References

- [Spring Boot Reference — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): configuration sources, placeholders, environment variables, and precedence order.
- [Spring Boot Reference — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html): `application-{profile}.yml` and profile selection.
- [Spring AI Reference — OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html): property groups and model provider configuration.
- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): message window, repositories, and memory advisors.
- [Spring AI Reference — Retrieval-Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): knowledge retrieval integration and Vector Store.
