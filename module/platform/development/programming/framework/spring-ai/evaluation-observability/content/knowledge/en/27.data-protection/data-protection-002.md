# Keeping API Keys and Credentials Out of Logs or Spans

A Spring AI application calls a model provider using an API key, accesses a vector store with separate credentials, and executes tools via internal services. When an error occurs, the development team needs traces to see how a request flows through ChatClient, ChatModel, the HTTP client, and tool callbacks. However, if instrumentation logs full HTTP headers, exception messages, or configuration objects, the API key can end up in logs, spans, baggage, metric labels, crash dumps, or dashboards.

**Credentials must remain in the authentication layer and secret configuration; telemetry should only record safe operational status.** A trace needs to show which provider was called, how long the operation took, whether the result was a timeout or rate limit, and which model family was used. A trace does not need the value of an API key, bearer token, password, or private key to answer those questions.

This lesson belongs to the **Data Protection** chapter of the **SPRING_AI_EVALUATION_OBSERVABILITY** module. The module teaches how to evaluate Spring AI application quality using datasets, relevance, fact checking, and RAG/tool calling testing; while also measuring metrics, traces, cost, and latency to identify causes of regressions across prompt, model, and pipeline versions. This lesson focuses on managing credential lifecycles and preventing them from entering logs, spans, metrics, baggage, or observability systems.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify API keys, passwords, bearer/refresh tokens, cookies, private keys, and other credentials in a Spring AI system.
2. Find leakage paths from configuration, HTTP clients, SDKs, exceptions, logging, Micrometer, OpenTelemetry, and collectors.
3. Manage credentials using a secret manager or an allocation mechanism appropriate for the runtime environment.
4. Distinguish credentials from safe metadata that can be recorded in telemetry.
5. Design logs, metrics, and spans that contain no secrets, even when errors occur.
6. Control auto-instrumentation, header capture, body capture, baggage, and MDC.
7. Execute rotation, revocation, and incident response when credentials are exposed.
8. Write tests confirming that secret markers do not appear in logs, spans, metric labels, or export payloads.
9. Maintain investigation capabilities for provider/model/tool failures without copying credentials into telemetry.

## 2. What Are Credentials and Where Do They Usually Live?

Credentials are data used to authenticate or grant access. In an AI application, credentials are not limited to the model provider's API key.

| Type | Examples | Risk when exposed |
|---|---|---|
| **API key** | Key for calling a model provider, embedding API, or reranker service. | Others consume quota/account and incur costs. |
| **Bearer/access token** | OAuth access token sent in the HTTP Authorization header. | Anyone holding the token can access APIs within the token's scope. |
| **Refresh token** | Token exchanged for a new access token. | Can maintain access longer than an access token. |
| **Password** | Database, vector store, service account, or admin account. | Unauthorized system access. |
| **Private key** | JWT signing key, client certificate, or SSH key. | Identity spoofing or decrypting/signing data depending on key purpose. |
| **Client secret** | OAuth client secret, webhook signing secret. | Client or signature spoofing. |
| **Cookie/session token** | Session cookie, CSRF/session credentials. | Session hijacking if the token is still valid and usable. |
| **Cloud credential** | Static access key, service account key. | Access to cloud resources per granted permissions. |
| **Database credential** | Username/password, connection string containing a password. | Reading, modifying, or deleting data. |
| **Signed URL/token** | URL for accessing an object with a signature and expiration. | Accessing the resource until the token expires or is revoked. |

### 2.1. Not All Metadata Is a Credential

The following values are typically useful for investigation and are not automatically credentials:

- Provider name or model family.
- Prompt template ID and pipeline version.
- HTTP status code and error category.
- Finish reason, token counts, and latency.
- Tool name and standardized business outcome.
- Trace ID and provider request reference, if policy permits.

However, an ID can be sensitive if it allows looking up records or querying a backend. Classify by **usability and linkability**, not merely by field name.

### 2.2. Secrets Can Reside in Many Data Forms

A connection string can contain a password. A URL can have a signed query token. An exception can contain request headers. A configuration object can print credentials in its `toString` method. An SDK debug log can dump the request. Do not just search for strings named `apiKey`; review every object and transmission path that could carry authentication values.

## 3. Data Flow Diagram of Credentials and Telemetry

Credentials are usually read at startup or when creating a client, then attached to HTTP requests at the provider SDK layer. Telemetry may be generated at the model and HTTP client layers, while logs can be written at any layer.

```mermaid
flowchart TD
    SM["Secret manager / workload identity"] --> APP["Spring Boot application"]
    APP --> CFG["Provider client configuration"]
    CFG --> SDK["Provider SDK / HTTP client"]
    SDK --> API["Model provider API"]
    SDK --> AUTO["HTTP instrumentation"]
    APP --> OBS["Spring AI / Micrometer Observation"]
    AUTO --> COL["OTel Collector / exporter"]
    OBS --> COL
    APP --> LOG["Application logs"]
    SDK --> LOG
    AUTO --> COL
    LOG --> LOGSTORE["Log backend"]
    COL --> TRACE["Trace / metrics backend"]
```

The diagram has two distinct flows:

- **Authentication flow:** the secret manager or workload identity provides credentials to the client to call providers/backends.
- **Observability flow:** instrumentation records operation, duration, status, and permitted attributes.

Both flows may pass through the same process, but credentials do not need to be copied into the observability flow. The HTTP client must still send the Authorization header to the provider; instrumentation must be configured not to capture or export that header's value.

### 3.1. Checkpoints to Inspect

1. Where secrets are stored before the application starts.
2. How secrets are injected into the process/container.
3. Configuration binding and object `toString`.
4. Provider SDK, HTTP client, and interceptors.
5. Exception handlers and retry logging.
6. MDC, baggage, Observation key-values, and span attributes.
7. Auto-instrumentation agent and header/body capture.
8. Collector processors, exporters, and backend access.
9. Build logs, CI artifacts, heap dumps, and crash reports.

## 4. Principle: Secrets Are Not Telemetry Attributes

Telemetry needs to describe **operations**, not reveal **authentication proof**.

| Do not record | Can record instead |
|---|---|
| API key | `provider=provider-a`, `credential.source=secret-manager`. |
| Authorization header | `auth.mode=bearer`, `auth.result=accepted` if needed. |
| Password | `dependency=vector-store`, `connection.outcome=success`. |
| Refresh token | `token.exchange.outcome=success`, `token.expires_in_bucket`. |
| Private key | `client.auth.mode=mtls`, `tls.handshake.outcome=success`. |
| Signed URL | `object.operation=download`, `object.store=private-bucket`. |
| Full connection string | `db.system=postgresql`, `db.pool.name=vector-store`. |
| Raw exception with secret | `error.type=authentication_failed`, `error.category=provider_auth`. |

Attribute names in the table are internal examples; if using OpenTelemetry semantic conventions, cross-check keys/semantics with the version in use. Do not create a `credential.value` attribute at high-cardinality thinking high-cardinality is allowed to hold sensitive data.

### 4.1. Both Low-Cardinality and High-Cardinality Must Be Safe

Micrometer distinguishes low/high-cardinality key-values because they are used in different handlers. High-cardinality may be suitable for span attributes, but **it does not mean API keys, passwords, tokens, or raw requests are allowed**. Every value must go through classification and an allowlist before being added to an Observation/span.

### 4.2. Do Not Record Partially Masked Secrets as a Substitute

Recording `sk-****abcd` still reveals the prefix/suffix and can help distinguish or link keys. For credentials, the best default is **to record none of the secret's value**. If you need to know which secret is in use, record a logical secret reference/version managed by the secret manager, provided that reference does not grant access to the secret.

## 5. Managing Credentials Outside Source Code

Do not hardcode API keys in Java, `application.yml`, `Dockerfile`, committed manifests, scripts, or test fixtures. Use a secret manager, workload identity, or an organization-approved secret injection mechanism.

### 5.1. Priority Order by Environment

| Environment | Appropriate approach |
|---|---|
| **Local development** | Personal secret store or uncommitted local environment variables; use dedicated keys with low scope and quota. |
| **CI/CD** | Pipeline secret store with least privilege, output masking, and appropriate expiration. |
| **Kubernetes/container** | Workload identity or secret manager integration; avoid writing secrets into images/layers. |
| **Cloud runtime** | Short-lived managed identity/service account when supported by the provider. |
| **Production** | Secret manager/KMS, workload-scoped IAM, rotation, and auditing. |

Static environment variables can be an improvement over hardcoding, but they are not automatically a secure secret store: they can appear in process inspection, crash dumps, diagnostics, or deployment configurations. Prefer short-lived credential issuance via identity when supported by the system.

### 5.2. Spring Boot Externalized Configuration

Spring Boot supports multiple external configuration sources. You can reference an environment variable instead of placing the key value directly in the repository. Illustrative example for the corresponding starter/provider:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
```

The property name depends on the provider starter and Spring AI version. This is an example reference configuration; the environment variable must be supplied from a controlled secret environment. Do not commit `.env` files, do not enable debug environment dumps, and do not print values when inspecting configuration.

### 5.3. Store Only Secret References in Application Configuration

A better architecture can store the secret name or resource reference in regular configuration:

```yaml
app:
  ai:
    credential-secret-name: production/support-ai/provider-key
```

The application uses workload identity to read the secret from the secret manager at startup or via a refresh mechanism. The actual value does not reside in Git, images, or manifests. Reference names still need classification, but they are generally lower risk than actual credentials and must not be used in place of authorization.

### 5.4. Do Not Pass Secrets via Command-Line Arguments

Avoid running:

```text
java -jar app.jar --provider.api-key=REAL_SECRET
```

Command-line arguments can be visible in process listings, shell history, deployment logs, or diagnostic output. Use an appropriate secret manager/injection mechanism and ensure process diagnostics do not dump secrets.

## 6. Secret Manager and Workload Identity

A secret manager centralizes storage, authorization, auditing, and rotation. Workload identity allows an application to prove its identity to the cloud/platform to obtain necessary permissions without embedding static cloud keys in source code.

### 6.1. Secret Retrieval Flow

```mermaid
sequenceDiagram
    participant APP as Spring Boot workload
    participant ID as Workload identity
    participant SM as Secret manager
    participant SDK as Provider SDK
    participant AI as Model provider
    APP->>ID: Request workload identity
    ID-->>APP: Short-lived identity token
    APP->>SM: Read named secret (authorized)
    SM-->>APP: Provider credential
    APP->>SDK: Configure client in memory
    SDK->>AI: HTTPS request + Authorization
    AI-->>SDK: Response
```

Credentials still need to be kept safe after being read into memory. A secret manager does not automatically prevent application logs or HTTP instrumentation from recording headers. You must control both the source and every consumer.

### 6.2. Least Privilege

- A workload reads only its own secrets.
- Use separate identities per service/environment.
- Restrict read/write/rotate secret permissions by role.
- Separate secret-reading permissions from secret-manager administration permissions.
- Do not share production keys across local, CI, and staging.
- Do not grant broad permissions just to work around permission errors.

### 6.3. Short-Lived Credentials

If a provider or gateway supports short-lived tokens, prefer tokens with expiration and narrow scope. The application must handle refresh/renewal, clock synchronization, and issuance failures. Do not log new/old tokens when debugging rotation; record only refresh status and remaining time in a safe bucket.

### 6.4. Do Not Keep Secrets in Multiple Copies

Avoid copying the same key into repositories, `.env` files, CI variables and pipeline artifacts, container image layers, Kubernetes manifests/ConfigMaps/debug output, local developer notes, and logs/telemetry. Every additional copy expands the scope that must be rotated if the key is exposed.

## 7. Protecting Configuration and Java Objects

A common risk is configuration objects auto-generating `toString` and printing all fields. If a class has `apiKey`, `password`, or `clientSecret`, logging the object for debugging can expose secrets.

### 7.1. Do Not Log Entire Configuration Properties

Avoid:

```java
log.info("AI provider configuration: {}", providerProperties);
```

You do not know which fields the `toString` of the class, nested objects, or libraries will display. Do not dump environment variables, system properties, or bean configurations containing credentials.

### 7.2. Log Standardized Configuration Status

You can log:

```java
log.info(
    "AI provider configured: provider={}, modelFamily={}, credentialSource={}",
    "provider-a",
    "chat-family-x",
    "secret-manager"
);
```

Do not log key values, sensitive secret names, or endpoints with queries containing tokens. If you need to confirm a key was loaded, log only a boolean `credential.present=true` or connectivity check status; do not log the key, its prefix/suffix, or its hash.

### 7.3. Secrets Should Not Live in Records with Default toString

Java records auto-generate a `toString` containing all components. If a record has an `apiKey` field, logging the record can print the secret. For configuration holding credentials:

- Do not log the object.
- Do not generate a `toString` that displays credentials.
- Use a secret wrapper class with a masked or non-displaying representation method.
- Limit the scope and lifetime of objects holding secrets.
- Check serialization/debugger/actuator exposure.

Masking in `toString` is a secondary defense; the better approach is not passing credential objects into logging APIs at all.

## 8. Protecting HTTP Headers and Provider SDKs

API keys are often sent in the HTTP Authorization header or a provider-specific header. HTTP client instrumentation may record method, URL, status, and duration; some agents/integrations have options to capture headers or bodies. Inspect actual configuration instead of assuming all headers are automatically stripped.

### 8.1. Common Sensitive Headers

```text
Authorization
Proxy-Authorization
Cookie
Set-Cookie
x-api-key
api-key
client-secret
```

This list is only a starting point. Providers, gateways, or internal services may use different header names. Establish an allowlist for permitted capture headers and an additional denylist for common secrets.

### 8.2. Disable Sensitive Header Capture

When using an OTel Java agent, HTTP client instrumentation, or APM agent:

1. Identify the exact agent/library and version.
2. Check request/response header capture settings.
3. Allow only necessary headers, such as content type or approved correlation metadata.
4. Do not capture Authorization, Cookie, API key, or custom secret headers.
5. Check both client and server instrumentation.
6. Test actual export payloads to confirm headers do not appear.

Property names for capturing/ignoring headers differ across agents and versions. Do not copy a property name from an old example without checking the documentation for the deployed agent.

### 8.3. Disable Body Capture Without an Approved Purpose

A ChatModel request body can contain prompts, conversation history, retrieved chunks, tool schemas, and personal data. A response body can contain answers or provider data. Do not enable body capture by default just for debugging. If there is a special investigation use case, it must have approval, scope, expiration, redaction, and specific access permissions.

### 8.4. SDK Debug Logging

Some SDKs have a verbose/debug mode that prints requests/responses. This mode can print Authorization headers, URLs and query parameters, request bodies/prompts, response bodies, retry metadata, and exception payloads. Production should not enable verbose HTTP wire logging by default. For diagnostics, prefer error category, request reference, status, latency, and retry count. If debug must be enabled in a controlled environment, use fake keys, synthetic data, a short duration, and verify the output before sharing.

## 9. Protecting Logs, MDC, and Exception Handling

Credentials can be recorded outside spans via application logs. Logging frameworks often serialize arguments, exception causes, and MDC fields; the entire write path must be reviewed.

### 9.1. Do Not Log Request/Response/Configuration Objects

Avoid patterns like:

```java
log.debug("Request: {}", request);
log.debug("Headers: {}", headers);
log.error("Provider call failed: {}", exception.getMessage());
log.info("Environment: {}", System.getenv());
```

Objects can contain tokens or raw payloads; exception messages can contain URLs/headers/bodies; environment dumps can expose many secrets at once.

### 9.2. Log Error Category and Status

```java
try {
    providerClient.generate(prompt);
} catch (ProviderAuthenticationException ex) {
    log.warn(
        "AI provider authentication failed: provider={}, errorType={}",
        "provider-a",
        "authentication"
    );
    throw new AiDependencyException("AI provider authentication failed");
}
```

This is an illustrative example; exception types depend on the SDK. The goal is to log enough information to classify the error without printing exception messages containing request details. If a stack trace is needed, record it only where permitted and verify that the exception/cause chain contains no secrets.

### 9.3. MDC Should Contain Only Safe Metadata

MDC can be automatically included in logs and some tracing integrations. Do not put API keys, bearer tokens, passwords, cookies, raw prompts, responses, tool arguments, Authorization headers, full connection strings, or secret manager responses into MDC. MDC is better suited for service, feature, operation, request outcome, and controlled correlation references.

### 9.4. Do Not Use Exception Messages as Metric Labels

Exception messages can contain secrets, URLs, user data, and an unbounded number of distinct values. Use an allowlisted error type/category such as `provider_timeout`, `provider_rate_limited`, `provider_auth_failed`, `tool_validation_failed`. This both reduces cardinality and avoids recording sensitive data.

## 10. Protecting Spring AI Observations and OpenTelemetry Spans

Spring AI uses observability integrations based on Spring/Micrometer in components supported per version. Applications may also have custom Observations and OTel auto-instrumentation. All of these sources must follow the same secret policy.

### 10.1. Do Not Add Credentials to Observation Key-Values

Avoid:

```java
Observation.createNotStarted("app.ai.model.call", registry)
    .highCardinalityKeyValue("api.key", apiKey)
    .observe(() -> callModel());
```

High-cardinality is not a place to store secrets. Do not add credentials to low-cardinality tags, high-cardinality tags, span attributes, span events, exception events, resource attributes, or instrumentation scope metadata.

### 10.2. Use Safe Metadata

```java
Observation.createNotStarted("app.ai.model.call", registry)
    .lowCardinalityKeyValue("provider", "provider-a")
    .lowCardinalityKeyValue("model.family", "chat-family-x")
    .lowCardinalityKeyValue("credential.source", "secret-manager")
    .lowCardinalityKeyValue("outcome", "success")
    .observe(() -> callModel());
```

This example records the credential source and model type, not a specific secret reference or key value. Add tags only if they have a finite value set and serve dashboards/alerts.

### 10.3. Do Not Put Credentials in Resource Attributes

Resource attributes describe the service/process/deployment. Do not attach API keys, service account tokens, sensitive secret paths, or private key metadata to a Resource. Resource values can be copied onto every span/metric emitted by the process.

### 10.4. Baggage Can Propagate Across Multiple Services

Do not put secrets into W3C baggage or custom trace context. Baggage can be injected into outbound requests and continue propagating to other services. A credential placed in baggage can be replicated far more widely than intended.

### 10.5. Trace IDs Are Not Credentials

A Trace ID correlates spans and does not replace an API key or access permissions. However, if the backend allows looking up traces by ID and traces contain sensitive data, backend access must be protected. Do not use Trace IDs as access tokens or authentication secrets.

## 11. Protecting Metrics and Labels

Metrics are typically scraped or exported with long retention and broad access permissions. There is no valid operational reason to put credentials into labels.

### 11.1. Safe Labels

```text
provider = provider-a
model.family = chat-family-x
operation = generation
credential.source = secret-manager
auth.result = accepted | rejected | unavailable
outcome = success | error | timeout
```

Values must be standardized and controlled. `credential.source` should describe only the source type, not a path/secret name that could reveal internal structure.

### 11.2. Labels That Must Never Be Used

```text
api.key
authorization
access.token
refresh.token
password
private.key
cookie
connection.string
exception.message
raw.url
```

Do not hash a secret and use it as a label. Hashing still creates distinct values, can still aid correlation, and does not reduce cardinality. If rotation tracking is needed, use a non-secret version ID from a finite catalog, not a secret fingerprint unless there is an approved requirement.

## 12. Spring Boot Configuration and Secret Injection

### 12.1. Environment Variable Reference Example

For a starter/provider supporting the corresponding property, a placeholder can be used:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
```

The environment variable must be provided by a secret injection mechanism. Do not commit real values into YAML files, do not add `.env` to the repository, do not print configuration after binding, and do not expose public configuration dump endpoints.

### 12.2. Secret Reference Example from the Application

An internal abstraction can read secrets from a manager:

```java
public interface SecretProvider {
    String getRequiredSecret(String secretName);
}
```

Client configuration bean (the API below is pseudo-code because the builder depends on the provider SDK):

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiProviderConfiguration {

    @Bean
    ProviderClient providerClient(
        SecretProvider secretProvider,
        @Value("${app.ai.credential-secret-name}") String secretName
    ) {
        String credential =
            secretProvider.getRequiredSecret(secretName);

        // ProviderClient is a placeholder for the actual SDK/client.
        // Do not log credentials, builders, or configuration objects.
        return ProviderClient.builder()
            .apiKey(credential)
            .build();
    }
}
```

`ProviderClient` here is an illustrative type, not a standard Spring AI class. In real code, replace it with the builder of the provider adapter in use. The secret is read into memory to construct the client; check whether the SDK retains the credential inside the object long-term and never pass that object to logs/metrics.

### 12.3. Avoid Secrets in Actuator/Configuration Endpoints

Do not expose config/env/beans endpoints to public networks. If Actuator is required for operations, expose only necessary endpoints, apply authentication/authorization, and verify responses mask sensitive values. Do not rely on default masking without testing against the exact Spring Boot version and configuration.

### 12.4. Do Not Let CI Build Logs Print Secrets

In pipelines:

- Do not enable shell tracing when commands handle secrets.
- Do not echo environment variables.
- Do not pass keys in Maven/Gradle command-line arguments.
- Do not store secrets in build artifacts or test reports.
- CI masking is an extra layer; it does not replace avoiding printing secrets.
- Use dedicated, narrow-scoped, rotated credentials for pipelines.

## 13. Rotation, Expiry, and Revocation

Secure secrets require a managed lifecycle. Creating a key once and using it indefinitely increases damage if the key is exposed.

### 13.1. What Is Rotation?

Rotation is replacing a current credential with a new one through a controlled process. A cycle typically consists of:

1. Creating a new credential with minimal scope.
2. Granting the workload permission to use the new credential.
3. Updating the secret manager/version reference.
4. Letting the application refresh/reload or roll out according to plan.
5. Verifying connectivity and authentication errors.
6. Revoking the old credential after confirming no consumers remain.
7. Recording an audit event and updating inventory.

### 13.2. Avoiding Downtime During Rotation

If the provider allows multiple active keys in parallel, a brief overlap can be deployed:

```mermaid
flowchart TD
    OLD["Credential A active"] --> NEW["Create credential B"]
    NEW --> DEPLOY["Deploy workloads using B"]
    DEPLOY --> VERIFY["Verify provider calls"]
    VERIFY --> REVOKE["Revoke credential A"]
    REVOKE --> DONE["Only B remains active"]
```

If the provider does not support overlap or short-lived tokens, a procedure tailored to that API is needed. Do not assume every provider allows two simultaneous keys.

### 13.3. Tracking Rotation with Safe Metadata

```text
credential.source = secret-manager
credential.version = v12
credential.refresh.outcome = success
credential.age_bucket = 0-24h
```

Use only non-secret version IDs provided by the secret manager that grant no permission to read the secret. Do not record key fingerprints/hashes unless necessary. Avoid per-secret-instance labels if counts are unbounded.

### 13.4. Revocation

Revocation withdraws permission to use a credential. When exposure is suspected, revoke or disable the key/token at the provider/identity system; create a replacement credential if the service must remain operational; inspect logs/audits for unusual activity; review copies and verify old workloads are no longer using the revoked credential.

Simply deleting the secret from current files does not revoke the credential at the provider.

## 14. Incident Response When Credentials Appear in Logs or Spans

If a secret has been exported, treat it as a credential/data exposure incident. Do not merely delete the log line and keep using the old key.

### 14.1. Response Sequence

1. **Stop further recording:** disable the leaking header/body capture or logging; apply source filtering.
2. **Identify credential type:** provider key, OAuth token, database password, private key, or signed URL.
3. **Revoke/rotate:** act at the credential-issuing system; prioritize minimizing the time the credential remains valid.
4. **Contain scope:** identify services, environments, time ranges, backends, exporters, vendors, and copies.
5. **Audit access:** check audit logs, trace/log queries, exports/downloads, and user permissions.
6. **Delete/restrict data:** according to backend capabilities, backup lifecycles, and organizational procedures.
7. **Find root cause:** exception logging, SDK debug mode, HTTP header capture, MDC, agent config, or collector.
8. **Retest:** run secret marker tests across the entire pipeline before re-enabling telemetry.

### 14.2. Distinguish Credential Leaks from Metadata Exposure

A provider request ID can be investigative metadata, whereas an API key enables authentication. Both need classification, but responses differ. If unsure whether a field can be used for access, check contract/provider docs and handle cautiously until verified.

### 14.3. Do Not Put Secrets in Tickets/Incident Reports

When describing an incident, state the secret type and leak location, do not paste the value; use secret manager references/IDs if safe; use redacted markers in log snippets; restrict recipients and attachments; verify screenshots/exports contain no credentials.

## 15. Java Example: Safe Telemetry for Model Calls

The following example creates an observation for the operation and records the error category. It does not put the API key or request body into attributes.

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public final class ObservedModelGateway {

    private final ObservationRegistry observations;
    private final MeterRegistry meters;
    private final ProviderClient client;

    public ObservedModelGateway(
        ObservationRegistry observations,
        MeterRegistry meters,
        ProviderClient client
    ) {
        this.observations = observations;
        this.meters = meters;
        this.client = client;
    }

    public String generate(String prompt) {
        try {
            return Observation
                .createNotStarted("app.ai.model.generate", observations)
                .lowCardinalityKeyValue("provider", "provider-a")
                .lowCardinalityKeyValue("operation", "generation")
                .observe(() -> client.generate(prompt));
        } catch (ProviderAuthenticationException ex) {
            meters.counter(
                "app.ai.provider.errors",
                "provider", "provider-a",
                "error.type", "authentication"
            ).increment();

            // Do not record exception messages, headers, or requests.
            throw new AiDependencyException(
                "AI provider authentication failed");
        }
    }
}
```

`ProviderClient`, `ProviderAuthenticationException`, and `AiDependencyException` are application/SDK placeholder types, not standard Spring AI classes. In real code, map exception types per provider. The Observation does not contain the prompt; however, HTTP client instrumentation may still see the body if capture is enabled. Therefore, configure and test the agent/client independently.

## 16. Java Example: Do Not Log Objects Containing Credentials

One way to organize this is separating secret references from operational metadata:

```java
public record ProviderRuntimeInfo(
    String provider,
    String modelFamily,
    String credentialSource,
    String credentialVersion
) {}
```

This record contains no credential values and can be logged per policy:

```java
log.info(
    "Provider ready: provider={}, modelFamily={}, credentialSource={}, credentialVersion={}",
    info.provider(),
    info.modelFamily(),
    info.credentialSource(),
    info.credentialVersion()
);
```

Do not add `apiKey`, `password`, or `token` to the record above. If a configuration class must hold a secret, do not log the full object and do not serialize it to actuator, events, or traces.

## 17. Testing for Zero Credential Leakage

Unit testing a redaction helper is not enough. Credentials can surface from SDKs, HTTP instrumentation agents, exception handlers, MDC, or collector processors. Testing must span multiple layers.

### 17.1. Secret Marker Tests

Use easy-to-search fake values, never real keys:

```text
TEST_API_KEY_DO_NOT_EXPORT_6A91
TEST_BEARER_TOKEN_DO_NOT_EXPORT_7B42
TEST_DB_PASSWORD_DO_NOT_EXPORT_8C53
```

Run a fixture workflow through a mocked model client and test tool service. Collect application logs, captured spans and span events, metric names/label values, HTTP client/server instrumentation output, MDC/baggage if used by the application, and collector/exporter payloads in integration tests.

Assertions confirm the markers do not appear in any telemetry output.

### 17.2. Minimum Test Matrix

| Test | Scenario | Expected outcome |
|---|---|---|
| **SEC01 — Startup config** | Secret loaded from secret provider. | Secret not printed in startup/configuration logs. |
| **SEC02 — HTTP request** | Client sends Authorization header. | Header does not appear in client spans/logs. |
| **SEC03 — Provider error** | SDK exception contains header/request details. | Only safe error category is recorded. |
| **SEC04 — Observation** | Model/tool Observation created. | No secret in low/high-cardinality values. |
| **SEC05 — Baggage/MDC** | Request carries caller-sent metadata. | Does not propagate credentials or PII into context/logs. |
| **SEC06 — Metrics** | Multiple API keys/requests in test. | Does not create labels per key/token. |
| **SEC07 — Auto-agent** | Run with exact production OTel/APM agent. | Does not capture secret headers or bodies. |
| **SEC08 — Collector** | Export telemetry through processor pipeline. | Secret marker stripped before backend. |
| **SEC09 — Rotation** | Switch secret version A to B. | Does not log A/B values; client uses B after rollout. |
| **SEC10 — Revocation** | Credential disabled. | Error classified; token or request header not logged. |
| **SEC11 — Serialization** | Log/config object with credential metadata. | `toString`/JSON does not display secrets. |
| **SEC12 — CI logs** | Build/test runs with secret injection. | Does not echo secrets into job output/artifacts. |

### 17.3. Testing Real HTTP Instrumentation

A test must use the exact HTTP client, agent flags, and exporter configured in production. Send a request to a mock server with an Authorization marker, then inspect exported spans. Only this test confirms header capture is disabled or filtered; Observation unit tests do not cover auto-instrumentation.

### 17.4. Testing Exception Logging

Create a fake exception whose message contains the marker. Invoke the error handler and inspect appender output. Output should include the error category and operation name; the marker must not appear. If stack traces are logged, verify both the cause chain and suppressed exceptions.

## 18. Implementation Checklist in Spring AI

1. **Inventory:** list all credentials used for ChatModel, EmbeddingModel, vector stores, rerankers, tools, and databases.
2. **Source:** remove secrets from source code, images, manifests, and test fixtures.
3. **Delivery:** use a secret manager/workload identity or approved secret injection.
4. **Scope:** grant least privilege, with separate credentials per service/environment.
5. **Configuration:** do not log configuration objects, environment variables, or sensitive secret references.
6. **HTTP:** do not capture Authorization, cookies, API-key headers, or raw request/response bodies.
7. **SDK:** disable verbose wire logging in production; do not dump provider requests.
8. **Logs:** standardize error categories; inspect exception messages, stack traces, and MDC.
9. **Observations:** add only standardized provider/model/operation/outcome; never add secrets.
10. **Metrics:** do not use secrets, tokens, request IDs, or exception messages as labels.
11. **Context:** do not pass credentials through baggage or trace headers.
12. **Collector:** add allowlists/filters as defense in depth; verify every exporter.
13. **Rotation:** establish procedures for issuing new credentials, verifying, and revoking old ones.
14. **Incident:** establish procedures for revoking, auditing, containing, and handling copies if exposed.
15. **Tests:** run secret marker tests with the exact production agent/client/exporter.

## 19. Practical Exercise

A Spring AI application has the following configuration and telemetry:

```yaml
spring:
  ai:
    openai:
      api-key: sk-live-example-secret

logging:
  level:
    org.springframework.web.client: DEBUG
```

An exported span:

```json
{
  "name": "gen_ai.client.operation",
  "attributes": {
    "gen_ai.provider.name": "provider-a",
    "gen_ai.request.model": "chat-family-x",
    "http.request.header.authorization": "Bearer eyJhbGciOi...",
    "app.ai.api_key": "sk-live-example-secret",
    "app.ai.prompt_version": "support-v4"
  },
  "events": [
    {
      "name": "exception",
      "attributes": {
        "exception.message": "401 Unauthorized for key sk-live-example-secret"
      }
    }
  ]
}
```

### Questions

1. Identify all locations where credentials are exposed.
2. Why is deleting `app.ai.api_key` at the collector alone insufficient?
3. How should the secret configuration be changed?
4. Why can HTTP client DEBUG logging expose additional data?
5. Which span attributes can be retained?
6. Which fields should be used to record the 401 error?
7. Design 4 secret marker tests for app logs, HTTP spans, exception events, and metrics.
8. If the key has already been exported, what mandatory steps must be taken?
9. How do you track key rotation without recording keys/fingerprints?
10. Why is a high-cardinality Observation key not a place for API keys?

### Suggested Answers

**1.** Secrets are in application configuration, the Authorization header, a custom span attribute, and the exception message. DEBUG logging may also print request headers/bodies in application logs.

**2.** The secret may already exist in app logs, HTTP agent output, collector queues, or other backends before the collector filter runs. Capture must be prevented at the source, and all copies must be reviewed.

**3.** Remove the literal key from YAML/repository; reference a secret manager or securely injected environment variable; separate secrets by environment and grant least privilege.

**4.** Wire logging/interceptors can print headers, URLs, request bodies, and response bodies; the model request contains prompts, and the Authorization header contains credentials.

**5.** Provider name, model family/request model, prompt version, operation, duration, and status/error category can be retained if policy permits. Do not keep Authorization, API keys, or exception messages containing keys.

**6.** For example: `provider=provider-a`, `error.type=authentication`, `outcome=error`; do not record raw headers, keys, or unredacted SDK messages.

**7.** Send markers in config, Authorization header, exception cause, and test metric tags; inspect appenders, exported spans/events, HTTP instrumentation payloads, and metric labels.

**8.** Stop further recording, revoke/rotate the key at the provider, scope backends/copies/accessors, inspect audits, delete/restrict data as supported, and fix the root cause.

**9.** Record secret source, non-secret version ID, refresh outcome, and age bucket. Do not record keys, prefixes/suffixes, or hashes/fingerprints.

**10.** High-cardinality only describes where an attribute is stored in tracing handlers; it is not a security classification. A secret is still a secret and must never be recorded in any attribute.

## 20. Key Takeaways

API keys, passwords, bearer/refresh tokens, cookies, private keys, and signed credentials belong in a secret manager or controlled allocation mechanism, not in source code, prompts, logs, or telemetry. In Spring AI, review the provider SDK, HTTP client header/body capture, Spring AI/Micrometer Observations, OTel agent, exception handlers, MDC, baggage, collectors, and backends. Record safe metadata such as provider, model family, operation, error category, duration, and credential source; never record secrets even as high-cardinality attributes or in hashed/masked forms. Maintain rotation/revocation, incident procedures, and secret marker tests across the exact production export path. That way, traces still explain authentication failures, latency, and provider behavior without becoming a credential store.

### References

- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): external configuration sources and property resolution.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): metrics, traces, and Observation integration.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): observations of Spring AI components by version.
- [OpenTelemetry — Handling Sensitive Data](https://opentelemetry.io/docs/security/handling-sensitive-data/): controlling sensitive data in telemetry.
- [OpenTelemetry — Security](https://opentelemetry.io/docs/security/): security considerations for instrumentation and export.
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/): configuring receivers, processors, and exporters.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html): Observation lifecycle and handlers.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): storing, provisioning, rotating, and managing secrets.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): data not to log and protecting logs.
- [OWASP — Secrets Management Maturity Model](https://owasp.org/www-project-secrets-management/): lifecycle-based secrets management practices.
