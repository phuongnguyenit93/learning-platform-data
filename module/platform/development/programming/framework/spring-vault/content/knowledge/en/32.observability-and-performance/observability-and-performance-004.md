# Masking Data in HTTP Logs, Object Logs, and Error Messages

## 1. The Problem in Spring Vault Applications

In **Spring Vault**, Java applications typically call HashiCorp Vault via `VaultTemplate` / `VaultOperations`, authenticate by workload identity (AppRole, Kubernetes auth, or an equivalent mechanism), and operate under Vault policies. Returned results may contain KV API keys, dynamic database passwords, Vault tokens, AppRole SecretIDs, wrapping tokens, Transit plaintext, or PKI private keys. They must remain strictly within the application's intended scope of use.

However, accidentally logging a single object or exception can copy a secret into the console, container runtime, centralized logging platform, APM, traces, backups, incident tickets, and numerous dashboard viewers. Permission to read logs **is not the same as permission granted by Vault to read a secret**. Once a secret appears in logs, rotating the secret does not automatically erase historical copies.

For example, the `orders-api` service reads `secret/data/orders/payment` from KV v2:

~~~java
VaultResponse response =
        vaultOperations.read("secret/data/orders/payment");

// WRONG: may expose the entire data/metadata map and API key.
log.debug("Vault response={}", response);

// WRONG: exception may contain error body, URI, or sensitive details.
log.error("Vault call failed", exception);
~~~

This lesson **"Masking Data in HTTP Logs, Object Logs, and Error Messages"** in the **Observability and Performance** chapter helps you build Spring Vault observability without recording secrets. The emphasis is on **allowlisting metadata needed for operations**, rather than logging raw data and trying to scrub it with a handful of regexes.

### Desired Outcomes

1. Identify sensitive fields across HTTP requests/responses, objects, exceptions, and traces.
2. Configure safe HTTP logging on the exact client used by `VaultTemplate`.
3. Write a Java interceptor that records status/latency while avoiding bodies, headers, and sensitive paths.
4. Protect `toString()`/serialization of secret-bearing objects and construct safe errors for callers.
5. Design metrics/tracing with bounded labels, reasonable overhead, and zero secret exposure.
6. Test using **fake secrets with canary markers** to catch leaks across multiple layers.

> **Foundational rule:** Never log raw `VaultResponse`, request/response bodies, HTTP headers, exception messages, or any object containing secrets. Log only the operation type, outcome, duration, status code, and classified error code.

## 2. Classifying Data Before Writing Logs

| Data | Where Does It Appear? | Logging Policy |
| --- | --- | --- |
| `X-Vault-Token`, `Authorization` | Request headers | **Never log the value** |
| `auth.client_token`, `client_token`, `secret_id` | Auth, AppRole | **Never log** |
| `wrap_info.token` | Response wrapping | **Never log**; a single-use token is still a bearer secret |
| `data.data.password`, `apiKey` | KV v2, database credentials | **Never log** |
| `private_key`, PEM bundle | PKI issue | **Never log** |
| Transit `plaintext`, `ciphertext`, `context` | Encrypt/decrypt/rewrap | Never log raw payload or Base64 |
| `lease_id`, `accessor`, `role_id` | Metadata/token/AppRole | Metadata can be sensitive; log only when policy permits |
| Certificate subject, serial, CA chain | PKI metadata | Can reveal topology/identity; choose fields carefully |
| Vault path, namespace, tenant ID | URI, exception, metric labels | Never log full path/arbitrary tenant; use fixed operation labels |
| HTTP status, duration, retry count | Operational observability | Usually safe to log without payloads |
| Valid correlation/request ID | Tracing | Log if verified not to carry sensitive data |

**Base64 is not data masking.** For example, the payload `c2VjcmV0` decodes immediately to `secret`. Some tokens look like random strings or UUIDs yet still grant access to Vault; never put them in logs, URIs, HTTP responses, or metric tags.

### 2.1. Identifying Metadata Can Also Leak Information

Even without a password, `secret/data/tenants/acme/payment`, `orders-prod`, or a certificate subject can reveal tenants, environments, service relationships, and storage layout. Observability signals should use approved value sets: `operation=kv_read`, `engine=kv_v2`, `result=error`. If you need the exact Vault path during an incident, prefer a role-gated audit system over putting raw paths on dashboards.

Do not hash a secret to create a default log identifier. Hashes of low-entropy values can be brute-forced; stable hashes also allow tracking the same secret across multiple places. Use the **KV version**, an independent event ID, or an approved deployment identifier instead.

## 3. Designing Log Events from an Allowlist

### 3.1. What Does a Safe Log Event Look Like?

~~~json
{
  "event": "vault_client_operation",
  "operation": "kv_read",
  "outcome": "failure",
  "failure_category": "permission_denied",
  "http_status": 403,
  "attempt": 1,
  "duration_ms": 18,
  "trace_id": "d24c1a6f88c94a9aa6a30f8c1d54a231"
}
~~~

Each field comes from a trusted source:

- `operation` is a constant or enum (`kv_read`, `transit_encrypt`, `pki_issue`, `lease_renew`), never taken from a user-supplied URL.
- `outcome` is from the set `success`, `failure`, `timeout`.
- `failure_category` is a short classification like `permission_denied`, `not_found`, `transport`, `tls`, `vault_unavailable`, `unknown`.
- `http_status` appears only when a **real HTTP response** exists; never fabricate 503 for a TCP error.
- `attempt` and `duration_ms` are numbers measured inside the application.
- `trace_id` is generated/format-validated by the tracing system. Never log an arbitrary header string that could contain newlines or log injection.

Avoid fields like `message=exception.getMessage()`, `requestHeaders`, `responseBody`, `arguments`, `params`, or `debugContext` if they could hold secrets.

### 3.2. Why Blacklists/Regexes Are Insufficient

If you only mask the words `password` and `token`, sensitive data can still slip through under other names such as `api_key`, `privateKeyPem`, `X-Vault-Token`, `credentials.value`, `data.data`, or values nested inside a `List`/`Map`. A Spring Vault upgrade can introduce new fields unknown to your masking rules. Exception messages may hold escaped JSON or URL-encoded tokens; Base64, multi-line PEMs, and binary payloads are even harder to catch reliably.

**Not capturing** bodies/headers at all is simpler and far more effective. When structured data must be logged, use a dedicated log DTO containing only allowlisted fields; do not serialize whole objects and filter strings afterward.

## 4. Masking Data in HTTP Request/Response Logs

### 4.1. Places Where Payloads Can Be Logged Unintentionally

~~~mermaid
flowchart LR
    A[Java service] --> B[VaultTemplate / RestOperations]
    B --> C[HTTP interceptor]
    C --> D[HTTP wire logger]
    D --> E[Proxy / Service mesh]
    E --> F[Vault]
    C --> G[Application logs]
    D --> G
    E --> H[Proxy logs / Traces]
    G --> I[Collector / Backup / Dashboard]
    H --> I
~~~

Spring Vault can use Spring HTTP clients backed by different request factories; depending on the project, you might have Apache HttpClient, JDK HTTP client, Reactor Netty (for reactive APIs), an APM agent, an ingress controller, or a service mesh. Each layer has its own logging configuration. Masking inside `ClientHttpRequestInterceptor` **does not guarantee** wire logging in the underlying HTTP client is turned off.

| Surface | Risk | Control |
| --- | --- | --- |
| Headers | `X-Vault-Token`, Authorization, cookies, proxy tokens | Never log the full header map |
| Request body | `secret_id`, Base64 Transit plaintext, CSR, or KV payload | Do not capture request bodies |
| Response body | KV secrets, dynamic passwords, wrapping tokens, `auth.client_token`, PKI private keys | Do not capture response bodies |
| URI/query | Vault paths and tenants; tokens sometimes misplaced in query strings | Log only allowlisted operation names |
| Error body | Proxies may echo input; Vault returns version-dependent messages | Never call `getResponseBodyAsString()` for logging |
| APM/spans | Auto-capture of HTTP headers and request/response details | Block/strip sensitive attributes at the agent/collector |

Patterns to avoid:

~~~java
// WRONG: logging headers may carry the Vault token.
log.debug("headers={}", request.getHeaders());

// WRONG: body may carry an API key or Transit plaintext.
log.debug("request={}", new String(body, StandardCharsets.UTF_8));

// WRONG: error body may contain secrets or internal details.
log.error("Vault error body={}", httpError.getResponseBodyAsString());
~~~

Another downside of body logging is **performance**: reading/buffering responses increases heap allocations and multiplies copies of secrets in memory. If an interceptor consumes the `InputStream` without proper buffering, downstream decoders can no longer read the response. When you only need status and timing, there is no reason to touch the body.

### 4.2. Default Logging Configuration

Example Spring Boot `application.yml` for production:

~~~yaml
logging:
  level:
    root: INFO
    org.springframework.vault: INFO
    org.springframework.web.client: INFO
    # Effective only when the HTTP stack uses the matching library:
    org.apache.hc.client5.http.wire: OFF
    org.apache.http.wire: OFF
    reactor.netty.http.client: INFO
~~~

Logger names and categories depend on library versions, the actual HTTP client, and tracing tools. The snippet above is only **one configuration layer**; also check:

1. Loggers for Spring Vault and the real HTTP transport used by `VaultTemplate`.
2. Custom request/response logging interceptors, `DEBUG`/`TRACE` settings, Apache wire logging, and Reactor Netty wiretap.
3. APM agents, OpenTelemetry HTTP instrumentation, and Spring Security debug mode.
4. Reverse proxies, ingress controllers, service meshes, and collectors that may capture payloads after TLS termination.
5. Runtime log-level toggles and framework error snapshots.

Never enable `curl -v`, shell `set -x`, HAR capture, or wiretap with real tokens/secrets without strict controls protecting the resulting artifacts.

## 5. Java Interceptor Pattern That Captures Only Metadata

An interceptor can record HTTP method, status, and elapsed time without inspecting headers, URIs, or bodies:

~~~java
import java.io.IOException;
import java.util.concurrent.TimeUnit;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpRequest;
import org.springframework.http.client.ClientHttpRequestExecution;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.http.client.ClientHttpResponse;

public final class VaultSafeHttpInterceptor
        implements ClientHttpRequestInterceptor {

    private static final Logger log =
            LoggerFactory.getLogger(VaultSafeHttpInterceptor.class);

    @Override
    public ClientHttpResponse intercept(
            HttpRequest request,
            byte[] body,
            ClientHttpRequestExecution execution) throws IOException {

        long started = System.nanoTime();
        try {
            ClientHttpResponse response = execution.execute(request, body);

            // Do not read request.getHeaders()/getURI(), body,
            // response.getHeaders(), or response.getBody().
            if (log.isDebugEnabled()) {
                log.debug(
                        "vault_http method={} status={} duration_ms={}",
                        request.getMethod(),
                        response.getStatusCode().value(),
                        elapsedMillis(started));
            }

            return response;
        } catch (IOException error) {
            // Do not log error or error.getMessage().
            log.warn(
                    "vault_http outcome=transport_failure duration_ms={}",
                    elapsedMillis(started));
            throw error;
        }
    }

    private static long elapsedMillis(long start) {
        return TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - start);
    }
}
~~~

**Wiring into Spring Vault:** The interceptor must be attached to the **HTTP client/`RestTemplate` actually used by `VaultTemplate` and the authentication/session mechanism**. Adding it to an unrelated `RestTemplate` will not cover all Vault calls. How clients, request factories, and interceptors are registered depends on your Spring Vault version and `VaultEndpoint`/`VaultTemplate` configuration. Verify with a test against the exact configured client.

In the example, successes log only at DEBUG to reduce I/O; transport failures log only metadata at WARN. In high-throughput production systems, move timing into a Micrometer histogram. Exceptions are rethrown to preserve HTTP client semantics; **upper layers must not log raw exceptions** unless sanitized.

## 6. Protecting Object Logs and Serialization

### 6.1. `VaultResponse` and Nested Maps

Vault KV v2 returns JSON shaped as `data.data`, so `VaultResponse.getData()` typically holds both secret values and metadata such as version. Never log the whole object:

~~~java
VaultResponse response =
        vaultOperations.read("secret/data/orders/payment");

// WRONG: Spring Vault response may contain the entire secret.
log.info("response={}", response);

// WRONG: nested Map still contains secrets.
log.debug("map={}", response.getData());

// WRONG: JSON serialization does not automatically strip secrets.
log.debug("json={}", objectMapper.writeValueAsString(response));
~~~

Likewise, never log `CertificateBundle`, `VaultToken`, DTOs holding `secret_id` or `private_key`, or Maps of dynamic credentials.

### 6.2. `toString()`, Lombok, and Default Records

Lombok `@Data`/`@ToString` and Java `record`s can include every field in `toString()`. Even when `@JsonIgnore` excludes a field from JSON, it **does not guarantee** the field is hidden from `toString()`, debug loggers, or reflection.

If an internal object must hold a secret, override `toString()` to expose only approved metadata:

~~~java
public final class PaymentCredential {

    private final String apiKey; // Secret, never expose in logs/API.
    private final long kvVersion;

    public PaymentCredential(String apiKey, long kvVersion) {
        if (apiKey == null || apiKey.isBlank()) {
            throw new IllegalArgumentException(
                    "Payment credential is missing");
        }
        this.apiKey = apiKey;
        this.kvVersion = kvVersion;
    }

    // Use only inside the controlled payment client invocation layer.
    public String valueForPaymentClient() {
        return apiKey;
    }

    public long kvVersion() {
        return kvVersion;
    }

    @Override
    public String toString() {
        return "PaymentCredential[apiKey=REDACTED, kvVersion="
                + kvVersion + "]";
    }
}
~~~

`PaymentCredential` in this example must not be returned directly by controllers or serializers. With Lombok you can use `@ToString.Exclude`, and records holding secrets must override `toString()` if the object could ever be logged. The strongest defense remains **never logging secret-holding objects** and creating a separate log event type instead.

| Object Type | Risk | Mitigation |
| --- | --- | --- |
| Nested `Map<String, Object>` | New fields get added and exposed automatically | Extract only allowlisted metadata |
| Java `record` | `toString()` prints all fields | Do not use for logging secret objects; override if needed |
| Lombok DTO | Password/token fields auto-included in output | `@ToString.Exclude` and unit tests |
| JSON serializer | Getters or reflection may export values | Do not serialize secret objects; `@JsonIgnore` is secondary |
| `byte[]`, `char[]` | Can be Base64/hex-encoded or dumped | Never log raw contents |
| PKI `KeyStore`/PEM | Contains private keys or internal certificates | Log only approved expiry/alias fields |
| `VaultResponse`/`VaultResponseSupport` | Contains `data` or `auth` | Avoid `log.info("{}", response)` |

For Java `String`s, you cannot guarantee old bytes/chars are wiped from the heap due to immutability and runtime copies. Minimize reference lifetimes and avoid duplicating them across messages, logs, or caches.

## 7. Error Messages and Exceptions Are an Independent Leak Path

### 7.1. Never Pass Raw Exceptions to Loggers or HTTP Responses

A Spring Web or Spring Vault exception can contain HTTP response bodies, URLs, headers, request paths, or strings echoed by a proxy. Avoid patterns like:

~~~java
// WRONG unless cause/message contents are guaranteed sanitized.
log.error("Vault read error: {}", exception.getMessage());
log.error("Vault read error", exception);
throw new IllegalStateException(
        "Vault read failed: " + exception.getMessage(), exception);
~~~

Even when `log.error("...", exception)` primarily prints a stack trace, **exception messages and cause chains** can carry response bodies or sensitive metadata. A `@ControllerAdvice` or framework error serializer might later forward that message into a user-facing HTTP response.

Do not classify errors by searching for `"sealed"` or `"permission denied"` in raw messages and then logging those messages. Whenever possible, classify using HTTP status codes, transport exception types, and predefined endpoints.

### 7.2. Error Classifier Returning an Enum, Never Dangerous Text

~~~java
import java.net.ConnectException;
import java.net.SocketTimeoutException;
import javax.net.ssl.SSLException;

import org.springframework.web.client.RestClientResponseException;

public final class VaultFailureClassifier {

    public enum Category {
        PERMISSION_DENIED, BAD_REQUEST, NOT_FOUND,
        RATE_LIMITED, VAULT_UNAVAILABLE,
        TLS_FAILURE, TIMEOUT, CONNECT_FAILURE, UNKNOWN
    }

    private VaultFailureClassifier() {}

    public static Category classify(Throwable failure) {
        for (Throwable cause = failure; cause != null;
             cause = cause.getCause()) {

            if (cause instanceof SSLException) {
                return Category.TLS_FAILURE;
            }
            if (cause instanceof SocketTimeoutException) {
                return Category.TIMEOUT;
            }
            if (cause instanceof ConnectException) {
                return Category.CONNECT_FAILURE;
            }
            if (cause instanceof RestClientResponseException httpError) {
                int status = httpError.getStatusCode().value();
                return switch (status) {
                    case 400 -> Category.BAD_REQUEST;
                    case 401, 403 -> Category.PERMISSION_DENIED;
                    case 404 -> Category.NOT_FOUND;
                    case 429 -> Category.RATE_LIMITED;
                    case 500, 502, 503, 504 ->
                            Category.VAULT_UNAVAILABLE;
                    default -> Category.UNKNOWN;
                };
            }
        }
        return Category.UNKNOWN;
    }
}
~~~

**Limitation:** Spring Vault may wrap HTTP exceptions in other types; when no `RestClientResponseException` appears in the cause chain, returning `UNKNOWN` is safer than guessing from raw messages. In production code, cap cause traversal depth to guard against unusual cause cycles and test against your actual client implementation.

A `429` from **`GET /sys/health`** indicates **standby** by default, whereas a `429` from an operational API may indicate quota/rate limiting. Preserve **request-type context** when classifying and never apply a single retry policy based solely on status 429.

### 7.3. Returning Fixed External Error Messages

~~~java
public final class RequiredSecretUnavailableException
        extends RuntimeException {
    public RequiredSecretUnavailableException() {
        super("Required configuration is temporarily unavailable");
    }
}
~~~

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class VaultSafeErrorHandler {

    @ExceptionHandler(RequiredSecretUnavailableException.class)
    public ProblemDetail onSecretUnavailable(
            RequiredSecretUnavailableException ignored) {

        ProblemDetail response =
                ProblemDetail.forStatus(HttpStatus.SERVICE_UNAVAILABLE);
        response.setTitle("Temporarily unavailable");
        response.setDetail("The requested operation is not available");
        return response;
    }
}
~~~

This example returns only generic operational information; it includes no Vault path, token, raw cause, or body. More specific error codes belong in internal telemetry via enums/statuses and independent correlation IDs. A 403 configuration error must be investigated differently from a timeout; never retry infinitely just because the public response is 503.

When hiding errors from callers, **do not attach the original exception as the cause of the public exception** if a global handler could print the full stack/`getMessage()`. Safe metadata can be sent to a protected telemetry sink for diagnosis without copying payloads.

## 8. Spring Vault Example: KV v2 + Safe Error Logging + Micrometer

The following service reads KV v2 from a fixed path, validates structure before use, and logs only the operation name and classified error code. Duration is measured via Micrometer with bounded tag values. It assumes Java 17+, Spring Vault, Spring Web, and Micrometer are configured; the HTTP client uses TLS and valid workload authentication.

~~~java
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

public final class SafePaymentSecretService {

    private static final Logger log =
            LoggerFactory.getLogger(SafePaymentSecretService.class);

    private static final String PATH =
            "secret/data/orders/payment";
    private static final String OPERATION = "kv_read_payment";

    private final VaultOperations vault;
    private final MeterRegistry metrics;

    public SafePaymentSecretService(
            VaultOperations vault,
            MeterRegistry metrics) {
        this.vault = Objects.requireNonNull(vault);
        this.metrics = Objects.requireNonNull(metrics);
    }

    public PaymentCredential load() {
        long started = System.nanoTime();
        String outcome = "failure";

        try {
            VaultResponse response = vault.read(PATH);

            if (response == null || response.getData() == null) {
                throw new IllegalStateException(
                        "Required KV value not found");
            }

            // In KV v2, response.getData() holds data + metadata;
            // the business values map sits inside "data".
            Object nested = response.getData().get("data");
            if (!(nested instanceof Map<?, ?> values)) {
                throw new IllegalStateException(
                        "Invalid KV v2 response schema");
            }

            Object rawKey = values.get("apiKey");
            if (!(rawKey instanceof String apiKey)
                    || apiKey.isBlank()) {
                throw new IllegalStateException(
                        "Required KV field missing");
            }

            long kvVersion = -1L;
            Object metadata = response.getData().get("metadata");
            if (metadata instanceof Map<?, ?> meta) {
                Object version = meta.get("version");
                if (version instanceof Number number) {
                    kvVersion = number.longValue();
                }
            }

            outcome = "success";
            return new PaymentCredential(apiKey, kvVersion);

        } catch (RuntimeException failure) {
            VaultFailureClassifier.Category category =
                    VaultFailureClassifier.classify(failure);

            // Log only fixed enum and operation values.
            log.warn(
                    "vault_secret_fetch_failed operation={} category={}",
                    OPERATION, category);

            // Do not attach the raw exception to the public message/cause.
            throw new RequiredSecretUnavailableException();

        } finally {
            Timer.builder("vault.client.operation.duration")
                    .tag("operation", OPERATION)
                    .tag("outcome", outcome)
                    .register(metrics)
                    .record(System.nanoTime() - started,
                            TimeUnit.NANOSECONDS);
        }
    }
}
~~~

In this example:

- `PATH` is fixed and Vault policy grants `read` on `secret/data/orders/payment`, never constructed from user input.
- `PaymentCredential` has a masked `toString()`. Neither `apiKey`, raw `VaultResponse`, nor the nested map is logged.
- The exception is used internally only to derive **category**; the logger never receives the exception parameter.
- Metrics use only constant `operation` and `outcome` tags, with no tenant/path/secret.
- `kvVersion` tracks the KV version if approved; never use a hash or prefix of an API key as an ID.
- The example does not manage token renewal, lease renewal, or caching itself. Those lifecycles belong to `SessionManager`/`SecretLeaseContainer` or a dedicated management layer.

This code demonstrates **safe logging**. In production, distinguish configuration errors (403/invalid schema) from transient errors (timeouts/5xx) in the orchestration layer, and define retry deadlines per operation type. **Never attach global retries to all `VaultOperations`** because `pki/issue`, `database/creds`, or SecretID generation can create a new secret on every retry.

## 9. Tracing, APM, and Metrics: Observing Without Retaining Secrets

### 9.1. Metrics and Cardinality

| Metric | Safe Labels | Never Record |
| --- | --- | --- |
| `vault.client.operation.duration` | `operation`, `outcome` | Arbitrary secret path/tenant ID |
| `vault.client.error.total` | `operation`, `failure_category` | Raw exception message |
| `vault.client.retry.total` | `operation`, classified `retry_reason` | Headers/body |
| `vault.client.cache.hit` | `secret_category`, `result` | Actual cache key containing tenant or secret |
| `vault.token.remaining_seconds` | allowlisted `auth_method` | Session token value |
| `vault.lease.remaining_seconds` | allowlisted `secret_engine` | Lease ID, database password |
| `vault.pki.certificate_expiry` | approved `service_role` | PEM or private key |
| `vault.transit.duration` | `operation=encrypt/decrypt/rewrap` | Plaintext/ciphertext/context |

Tags create distinct time series. Putting tenant IDs, full URLs, or error messages into tags both **leaks information** and causes unbounded series growth, inflating memory/index costs and metric query latency.

### 9.2. Spans/Traces Are Not Safe by Default in Every Setup

Safe span example:

~~~json
{
  "name": "vault.kv.read",
  "attributes": {
    "vault.operation": "kv_read",
    "vault.engine": "kv_v2",
    "vault.outcome": "success",
    "http.response.status_code": 200
  }
}
~~~

Never attach `http.request.body`, `http.response.body`, `http.request.header.x-vault-token`, `vault.secret.value`, `exception.message`, or `X-Vault-Wrap-TTL` alongside unnecessary data. OpenTelemetry/APM HTTP auto-instrumentation can emit extra attributes; inspect the **actual payload exported to a test collector**.

Never place tokens/secrets into `MDC`, W3C baggage, trace state, or correlation IDs: those values propagate to downstream services, get scraped by agents, and end up stored in many places. Servers should generate independent correlation IDs and validate formats before logging.

### 9.3. Observing Tokens and Leases via Metadata

Applications need to know how much token TTL remains, whether renew/re-login succeeded, how much lease time remains on dynamic credentials, whether a PKI certificate is nearing `notAfter`, and what Transit latency and permission errors look like. Metrics can measure **duration, status, secrets engine type, and outcome** without recording tokens, secrets, private keys, or raw lease identifiers.

To correlate an incident with Vault audit logs, use timestamps, operations, validated correlation/request IDs, and the access-controlled audit system rather than copying response bodies into general logs.

## 10. Vault Audit Logs Do Not Replace Application Logs

Vault provides audit devices to record request/response trails. Many sensitive fields in audit records are HMAC-hashed by Vault using the audit device's salt by default, though exact details and exemptions depend on the API, field type, Vault version, and audit configuration.

| Source | Purpose | Policy |
| --- | --- | --- |
| **Vault audit device** | Auditing Vault access | Protect audit sinks, read permissions, retention, and HMAC configuration |
| **Spring application logs** | Business events, latency, app errors | Allowlisted metadata only, no raw bodies/objects |
| **HTTP wire logs** | Byte-level transport debugging | Never enable for secret traffic in production |
| **Proxy/ingress logs** | Routing, status, latency | Disable body capture and credential headers |
| **APM/tracing** | End-to-end observability, failure/latency | Sanitization, sampling, no secrets in attributes |

Vault audit logs **do not protect** against `log.info("{}", vaultResponse)` in Java, do not mask proxy logs, and do not scrub APM dashboards. When deep investigation is needed, consult role-gated audit records instead of turning on body logging in the application.

## 11. Excessive Logging Degrades Performance

Suppose 100 pods each make 50 Vault calls/second: roughly **5,000 calls/second** total. If each call writes a 1 KB log body, body text alone is about **5 MB/second**, before JSON wrapping, indexing, network transfer, and backups. Beyond secret exposure, the overhead includes:

- Converting bytes/JSON to `String`, increasing heap allocation and GC pressure.
- Buffering responses and duplicating plaintext/ciphertext/private keys in memory.
- Synchronous I/O to disk/network, increasing p95/p99 latency.
- Log pipeline congestion, queuing/backpressure, or dropped critical events.
- Metrics with dynamic tenant/path tags causing cardinality explosions.

A better configuration:

1. Measure every call with lightweight Timers/Counters using bounded tags.
2. Sample traces and emit only sanitized metadata.
3. Log WARN for critical errors with **throttling** on repeated failures; rely on categorized counters so no signal is lost.
4. Do not emit an INFO line for every KV/Transit read on the hot path.
5. If using an async logger, configure a bounded queue and overflow policy; never dump raw bodies/exceptions into fallback logs.
6. Restrict read access and retention on logs, dashboards, traces, and artifacts to match sensitivity.

The goal is enough signal for diagnosis without inflating costs or multiplying secret copies.

## 12. Easily Overlooked Leak Channels

`LoggerFactory` is not the only place secrets can escape. Also audit:

- Spring Boot Actuator `/env`, `/configprops`, `/heapdump`, and diagnostic endpoints: restrict exposure/access; do not rely solely on default masking.
- Exception monitoring (Sentry/APM or similar services): request headers/bodies, breadcrumbs, and exception messages may be captured automatically.
- Thread/heap dumps: objects holding `String` tokens/API keys can appear in dump artifacts.
- CI/CD pipelines: shell `set -x`, `curl -v`, commands with tokens in CLI arguments, test output, and dumped environment variables.
- Message brokers/queues: secret objects may be logged verbatim by producers/consumers or dead-letter queues.
- HTTP proxies, ingress controllers, and service meshes: can inspect plaintext after TLS termination and capture headers.
- Unit/integration test failures: assertions printing raw bodies, JSON snapshots, or test reports retaining real sentinels.
- AOP/filters logging method arguments or return values: can inadvertently log `VaultToken`, `VaultResponse`, or DTOs holding `secret_id`.

A `logging.level.root=INFO` setting does not prove all of the layers above are safe. Verify each deployed sink, especially when enabling temporary debug modes during an incident.

## 13. Leak Testing with Canary Sentinels

Use an isolated test/dev Vault and **dummy values with recognizable markers**:

~~~text
TEST_ONLY_VAULT_SECRET_DO_NOT_LOG_2026
TEST_ONLY_PRIVATE_KEY_MARKER
TEST_ONLY_WRAPPING_TOKEN_MARKER
~~~

These strings are placeholders, never production credentials. Place them into test KV v2 entries and mock responses for relevant APIs; collect outputs from log appenders, stdout/stderr, HTTP clients, proxies, trace exporters, and error responses.

| Test Case | Input Triggering the Case | Expectation |
| --- | --- | --- |
| Successful KV v2 read | `data.data.apiKey` contains sentinel | Sentinel never appears in logs/traces/API responses |
| HTTP request with token | Test `X-Vault-Token` | Header value never appears in any sink |
| PKI HTTP response | Test `private_key` | No PEM/private key in logs |
| Transit encrypt/decrypt | Base64-encoded plaintext | Neither plaintext nor its Base64 form appears |
| Wrapping | Test `wrap_info.token` | Token never printed in logs, URLs, or errors |
| Object logging | `PaymentCredential.toString()` | Only `REDACTED` and approved metadata |
| HTTP 403 error | Exception message contains sentinel | Only safe category/status emitted |
| KV parser error | Nested Map contains sentinel and missing field | Malformed Map or JSON never dumped |
| Network/TLS error | Cause contains URL and path | Raw message/cause never logged |
| Spring debug logs | Raise log levels in test environment | No raw bodies/headers emitted |
| New field | Add `credentials.api_token` to response | Allowlist does not log the new field |
| Metrics/tracing | Multiple tenants/requests | No secrets/unbounded tenant IDs in tags |

You can use JUnit with a test appender to verify:

~~~java
// Pseudocode: collectedLogs and exportedTraceJson are provided by test setup.
String marker = "TEST_ONLY_VAULT_SECRET_DO_NOT_LOG_2026";

assertFalse(collectedLogs.contains(marker));
assertFalse(exportedTraceJson.contains(marker));
assertFalse(errorResponseBody.contains(marker));
assertTrue(collectedLogs.contains("kv_read_payment"));
~~~

Check for **the Base64 representation** of the sentinel as well, because some Vault HTTP APIs carry plaintext in Base64. Never use real secrets in tests. Having `PaymentCredential.toString()` redacted is **not enough** to declare the system safe if an HTTP interceptor or error handler still logs payloads.

### 13.1. Code Patterns That Require Review

~~~text
log.*(vaultResponse)
log.*(response.getData())
log.*(request.getHeaders())
log.*(exception.getMessage())
log.error("...", exception)
ObjectMapper.writeValueAsString(secretObject)
@Data / @ToString / record containing password, apiKey, token
HTTP wire logging / body capture / network debug
MDC.put("token", ...) / span.setAttribute("secret", ...)
~~~

This list is a review checklist, **not a complete test regex**; dependencies or APM agents can emit logs without any matching line of code in your repository.

## 14. When a Secret Leak in Logs Is Discovered

1. **Stop further emission**: disable the leaking log path in the app, HTTP client, proxy, or APM.
2. **Identify the secret type** and exposure window; never repeat the secret itself in incident messages.
3. **Assess copy scope**: log platforms, dashboards, backups, traces, CI artifacts, tickets, and who had access.
4. **Revoke/rotate**: Vault tokens/SecretIDs, wrapping tokens, API keys, dynamic credentials, or PKI certificates/private keys according to what was exposed.
5. **Handle retention/copies** per organizational procedure; deleting a log entry in a dashboard might not purge copies in backups or collectors.
6. **Add a sentinel regression test**, review object/exception logging sites, and monitor after remediation.
7. **Write the post-incident report using safe metadata**, never copying bodies or credentials into the incident report.

For a certificate whose private key leaked, you usually must issue a new key pair/certificate and revoke the old certificate per PKI policy; merely renaming a file or updating a secret path does not invalidate an exposed key.

## 15. Implementation Checklist

- [ ] Spring Vault client uses HTTPS, trusted CA, workload authentication, and least-privilege policies.
- [ ] Never logs `X-Vault-Token`, Authorization, SecretID, wrapping tokens, API keys, private keys, or Transit plaintext.
- [ ] HTTP interceptor records only method/status/duration; never reads/serializes headers, sensitive URIs, or bodies.
- [ ] Actual wire logging of the HTTP stack, proxy, service mesh, and APM has been audited.
- [ ] Never logs raw `VaultResponse`, nested Maps, `CertificateBundle`, Token DTOs, or their serialized forms.
- [ ] Secret-holding objects have redacted `toString()` or are never passed to loggers; Lombok/`record` types reviewed.
- [ ] Never passes `exception.getMessage()`, raw causes, or HTTP error bodies into logs/API responses.
- [ ] Errors are classified via enum/status; `UNKNOWN` is preserved when evidence is lacking.
- [ ] Micrometer/traces use only bounded operation and outcome tags; never tag tenant/path/secret.
- [ ] Correlation IDs are safely generated/validated; never store credentials in MDC/baggage.
- [ ] Readiness, token/lease/PKI expiry are observed via metadata, never via secret values.
- [ ] Logging uses appropriate sampling/throttling to avoid hurting p95/p99 and storage costs.
- [ ] Vault audit is managed separately; never confuse audit HMACs with application-side redaction.
- [ ] Actuator, heap dumps, error monitoring, test artifacts, and CI logs have proper access/retention controls.
- [ ] Sentinel tests have run for success, 403, parser errors, timeouts, Transit, PKI, and wrapping.
- [ ] A runbook exists for secrets appearing in logs: stop emission, revoke/rotate, audit sinks, and prevent recurrence.

## References

- Spring Vault, [Reference documentation](https://docs.spring.io/spring-vault/reference/) and [VaultOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html) — Java client and Vault response data.
- Spring Vault, [VaultTemplate API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTemplate.html) — synchronous implementation.
- Spring Framework, [ClientHttpRequestInterceptor](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/client/ClientHttpRequestInterceptor.html) — HTTP client interception.
- Spring Framework, [RestClientResponseException](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestClientResponseException.html) — HTTP status and response bodies in exceptions.
- Spring Boot, [Logging](https://docs.spring.io/spring-boot/reference/features/logging.html) and [Actuator endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — logging configuration and exposure.
- Micrometer, [Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html) — measuring latency and metric tags.
- HashiCorp Vault, [Audit devices](https://developer.hashicorp.com/vault/docs/audit) — audit log protection and HMAC.
- HashiCorp Vault, [Response Wrapping](https://developer.hashicorp.com/vault/docs/concepts/response-wrapping), [Transit](https://developer.hashicorp.com/vault/docs/secrets/transit), and [PKI](https://developer.hashicorp.com/vault/docs/secrets/pki) — sensitive payloads requiring protection.
