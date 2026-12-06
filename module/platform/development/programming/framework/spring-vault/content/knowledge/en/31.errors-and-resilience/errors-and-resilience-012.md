# Preserving Error Causes Without Leaking Secrets in Messages

In the **Errors and Resilience** chapter, an error when a Java application accesses HashiCorp Vault traverses multiple layers: HTTP client, Spring Vault, business service, controller, logger, tracing, and monitoring. Handled carelessly, an exception can **lose its root cause**, making it hard to tell why a workload failed to authenticate or why a secret could not be read. Conversely, throwing or logging raw exceptions risks leaking **Vault tokens, SecretIDs, private keys, API keys, request bodies, or response bodies**.

The goal of this lesson is to design a mechanism that **preserves causality for internal diagnostics** while **exposing only safe error details** across boundaries: user messages, HTTP responses, logs, metrics, traces, job reports, and alerts. Examples use **SPRING_VAULT** with `VaultOperations`/`VaultTemplate`, workload authentication, and KV v2; the same rules apply to Transit encryption, PKI, and token/lease lifecycles.

You will learn how to:

1. Separate *error causes* from *information permitted for display*.
2. Wrap an exception while preserving `Throwable cause` without concatenating `cause.getMessage()` into the message.
3. Classify errors to handle retries, permissions, and data failures without guessing from message strings.
4. Emit HTTP Problem Details and logs containing error codes/reference IDs using an **allowlist**.
5. Test cause preservation and prevent secrets from escaping through observability channels.

## 1. What Information Can an Exception Carry?

Suppose the `orders` service reads `secret/data/orders/config` with Spring Vault. An expired token or missing policy permission causes Vault to return an error; in Java, an exception can carry:

| Data | Example | Safe for Standard HTTP / Logs? |
| --- | --- | --- |
| Classified error category | `VAULT_ACCESS_DENIED`, `VAULT_UNAVAILABLE` | Yes, if the code is on an allowlist |
| Predefined internal operation name | `ORDERS_CONFIG_READ` | Yes, if approved for disclosure level |
| Randomly generated reference ID | `7c41...` | Yes, aids incident correlation |
| HTTP status **from Vault** | `403`, `429`, `503` | May be recorded in internal telemetry; not necessarily returned verbatim |
| Exception class | `ResourceAccessException`, `VaultException` | Filtered class name may be recorded for diagnostics |
| `exception.getMessage()` | May contain URLs, error bodies, input values | **No** by default |
| `cause` and `stack trace` | May contain full messages from underlying layers | **No** by default |
| Token, SecretID, private key, plaintext | Sensitive authentication or business data | No |
| `RestClientResponseException.getResponseBodyAsString()` | Full server response | No, except in strictly controlled forensic systems |

A Vault URL can inadvertently include namespaces, resource names, query parameters, or caller-supplied inputs; **do not assume logging full URLs is safe**. Even though Vault normally omits plaintext secrets from error messages, proxies, custom plugins, app-created exceptions, and HTTP layers can still embed sensitive data in `message`.

### Preserving `cause` Is Different from Exposing `cause`

The code below preserves investigative detail:

~~~java
throw new SafeVaultAccessException(
        VaultFailureKind.VAULT_UNAVAILABLE,
        "ORDERS_CONFIG_READ",
        referenceId,
        originalException); // Preserves cause inside the internal object.
~~~

However, if a higher layer later executes:

~~~java
log.error("Failed to read Vault", exception);
~~~

SLF4J and standard logging backends will print **the full stack trace and cause chain**, where sensitive data may appear. Therefore, **merely preserving `cause` on the object is not enough to prevent secret leaks**. You must control every point where exceptions are serialized, logged, or propagated outward.

## 2. Patterns That Cause Security Leaks or Lose Root Causes

### Concatenating the Original Exception Message

~~~java
// DO NOT DO THIS: risks copying Vault/HTTP body data into the new message.
throw new IllegalStateException(
        "Vault read failed: " + originalException.getMessage(),
        originalException);
~~~

This example **preserves `cause`**, yet produces an unsafe public message. `getMessage()` carries no guarantee of secret filtering; string formatting with `e`, `e.toString()`, or `String.format("%s", e)` shares the same risk.

### Dropping the Cause Chain

~~~java
// DO NOT DO THIS: loses root cause needed to distinguish timeout vs. 403.
throw new IllegalStateException("Unable to load configuration");
~~~

Although this avoids leaking the original message, it discards the failure type, origin, and stack trace needed for internal investigation.

### Returning Raw Errors or Printing Stack Traces Externally

~~~java
// DO NOT DO THIS: raw exceptions/response bodies are not public API data.
return ResponseEntity.internalServerError()
        .body(originalException.toString());
~~~

Similarly, avoid serializing `Throwable` directly to JSON, enabling `include-stacktrace=always` on public error endpoints, attaching `exception.message` to distributed traces, or sending full stack traces to unprotected alert channels.

**Design principle:** Keep the internal exception so the system retains proof of failure; build **a separate error representation** for end users and routine observability systems.

## 3. Three-Layer Design for Safe Errors

~~~mermaid
flowchart TD
    A[Vault HTTP/TLS/Auth failure] --> B[Spring Vault exception]
    B --> C[Failure-classifying adapter/service]
    C --> D[SafeVaultAccessException with original cause]
    D --> E[HTTP boundary]
    D --> F[Log/metrics/tracing boundary]
    E --> G[Public code, fixed message, reference ID]
    F --> H[Code, operation ID, reference ID, filtered status/class]
    D --> I[Authorized internal investigation]
    I --> J[Access control and redaction before export]
~~~

These three layers have distinct duties:

- **Vault access layer** knows the exact operation, calls Vault, and detects anomalous results. It retains the original exception as `cause` when wrapping.
- **Application error layer** attaches a classification code and safe reference ID. It never builds messages from free-form text returned by Vault/HTTP.
- **Presentation/observability layer** reads only explicitly approved fields. It **never** auto-serializes `cause` or calls `log.error(..., exception)`.

In this lesson, `reference ID` is a randomly generated identifier per failure. If your system already has a compatible trace ID verified to contain no sensitive data, you can reuse that trace ID instead. A reference ID is never a Vault token, lease ID, or secret value.

### Suggested Error Classification Table

| Internal Error Code | Typical Cause | Handling | Message to Caller |
| --- | --- | --- | --- |
| `VAULT_ACCESS_DENIED` | Invalid token, missing policy, wrong workload auth | Inspect auth and ACLs; no blind retry | Generic dependency error |
| `SECRET_NOT_FOUND` | KV path missing or secret deleted | Inspect config/path; never fabricate dummy values | Generic dependency error |
| `VAULT_UNAVAILABLE` | Timeout, TLS/HTTP connection error, Vault temporarily unavailable | Bounded retry, alerts, and circuit breaker | Service temporarily unavailable |
| `VAULT_THROTTLED` | HTTP 429 / rate limit | Backoff per policy and quotas | Service temporarily unavailable |
| `INVALID_VAULT_RESPONSE` | Successful response missing required fields | Report data contract error; never use empty secret | Internal processing error |
| `UNEXPECTED_VAULT_FAILURE` | Unclassified exception | Preserve cause; monitor to improve classifier | Internal processing error |

These are **application-defined codes**, not a default list emitted by Spring Vault. Constrain values with an `enum` rather than copying raw error strings from the server.

## 4. Implementing an Exception That Keeps `cause` with a Safe Message

First, define the failure categories. `enum` names can be logged or mapped to public error codes per policy:

~~~java
public enum VaultFailureKind {
    VAULT_ACCESS_DENIED,
    SECRET_NOT_FOUND,
    VAULT_UNAVAILABLE,
    VAULT_THROTTLED,
    INVALID_VAULT_RESPONSE,
    UNEXPECTED_VAULT_FAILURE
}
~~~

Next, create an exception accepting only a **fixed operation ID** and a **controlled reference ID**. `getCause()` still retains the original error object:

~~~java
import java.util.Objects;

public final class SafeVaultAccessException extends RuntimeException {

    private final VaultFailureKind kind;
    private final String operation;
    private final String referenceId;

    public SafeVaultAccessException(
            VaultFailureKind kind,
            String operation,
            String referenceId,
            Throwable originalCause) {

        // This string contains only controlled internal metadata;
        // never include originalCause.getMessage().
        super("Vault operation failed; reference=" + referenceId,
                originalCause);

        this.kind = Objects.requireNonNull(kind, "kind");
        this.operation = Objects.requireNonNull(operation, "operation");
        this.referenceId = Objects.requireNonNull(referenceId, "referenceId");
    }

    public VaultFailureKind kind() {
        return kind;
    }

    public String operation() {
        return operation;
    }

    public String referenceId() {
        return referenceId;
    }
}
~~~

In this example, constructor calls must originate from trusted code with `operation` as a constant and `referenceId` generated from a UUID or verified trace ID. **Never pass user-supplied operations, raw paths, or references into the exception** unless mapped to an allowlist.

When an original error exists:

~~~java
Throwable original = new IllegalStateException("internal-only root cause");
SafeVaultAccessException wrapped = new SafeVaultAccessException(
        VaultFailureKind.UNEXPECTED_VAULT_FAILURE,
        "ORDERS_CONFIG_READ",
        "ref-123",
        original);

assert wrapped.getCause() == original;
assert !wrapped.getMessage().contains("internal-only");
~~~

Those two assertions express two **independent** requirements: internal debugging preserves `cause`, while the wrapper's message contains only approved details.

> **Boundary warning:** Even when `wrapped.getMessage()` is safe, `wrapped.printStackTrace()` still prints nested causes with their original messages. Serializers, loggers, APMs, and error reporters must enforce security boundaries; an exception class alone cannot force external frameworks to redact.

## 5. Reading KV v2 in Spring Vault and Wrapping Errors Properly

The following example uses Java 17+, Spring Vault `VaultOperations`, and KV v2 `secret/`. It assumes Vault endpoint, TLS trust, workload authentication, and `read` policy on `secret/data/orders/config` are already configured. It **returns the secret only when valid**; exceptions never contain the API key value.

~~~java
import java.util.Map;
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClientResponseException;

@Service
public class OrdersSecretReader {

    private static final String OPERATION = "ORDERS_CONFIG_READ";
    private final VaultKeyValueOperations kv;

    public OrdersSecretReader(VaultOperations vault) {
        this.kv = vault.opsForKeyValue("secret", KeyValueBackend.KV_2);
    }

    public String readApiKey() {
        String referenceId = UUID.randomUUID().toString();
        VaultResponse response;

        try {
            response = kv.get("orders/config");
        } catch (RestClientResponseException ex) {
            // When HTTP status is accessible via this exception type,
            // use only the status code; never read response body or message.
            int status = ex.getStatusCode().value();
            VaultFailureKind kind = switch (status) {
                case 401, 403 -> VaultFailureKind.VAULT_ACCESS_DENIED;
                case 404 -> VaultFailureKind.SECRET_NOT_FOUND;
                case 429 -> VaultFailureKind.VAULT_THROTTLED;
                default -> status >= 500
                        ? VaultFailureKind.VAULT_UNAVAILABLE
                        : VaultFailureKind.UNEXPECTED_VAULT_FAILURE;
            };
            throw new SafeVaultAccessException(
                    kind, OPERATION, referenceId, ex);

        } catch (ResourceAccessException ex) {
            // Typically relates to I/O, connectivity, or timeouts.
            throw new SafeVaultAccessException(
                    VaultFailureKind.VAULT_UNAVAILABLE,
                    OPERATION, referenceId, ex);

        } catch (RuntimeException ex) {
            // Spring Vault may also wrap failures in other exception
            // types such as VaultException.
            // Never infer status by parsing ex.getMessage().
            throw new SafeVaultAccessException(
                    VaultFailureKind.UNEXPECTED_VAULT_FAILURE,
                    OPERATION, referenceId, ex);
        }

        // Data errors must also be reported safely without logging the whole response.
        if (response == null) {
            throw new SafeVaultAccessException(
                    VaultFailureKind.SECRET_NOT_FOUND,
                    OPERATION, referenceId, null);
        }
        Map<String, Object> data = response.getData();
        Object raw = data == null ? null : data.get("apiKey");
        if (!(raw instanceof String apiKey) || apiKey.isBlank()) {
            throw new SafeVaultAccessException(
                    VaultFailureKind.INVALID_VAULT_RESPONSE,
                    OPERATION, referenceId, null);
        }
        return apiKey;
    }
}
~~~

In this example, all access failures are wrapped in the same safe exception type. Crucially, `throw new SafeVaultAccessException(..., ex)` **never loses the original exception's type, stack trace, or cause**. If the server returned an error body containing a secret or sensitive path, that detail remains inside `ex` for authorized investigation, **not concatenated into the wrapper's message**.

Actual exception classes vary by Spring Vault version and HTTP transport. For instance, `VaultTemplate` errors may arrive as `VaultException` instead of `RestClientResponseException`; the final catch branch preserves `cause` without guessing from text. If you need HTTP statuses from wrapped exceptions, extract them only through typed APIs verified against your client/version—never write regex classifiers over `getMessage()`.

**Note on HTTP 404:** a wrong KV v2 mount, wrong namespace, or missing key can all look like "not found". Never return `"secret X does not exist"` directly to public callers because that discloses Vault structure; internal logs likewise record only the fixed `OPERATION`.

### Why Not Catch `Throwable` or Ignore the Cause?

Services do not need to catch `Throwable` for normal error handling: `Throwable` includes fatal JVM errors such as `OutOfMemoryError`. Catch the appropriate client exceptions plus a `RuntimeException` fallback when needed. Never turn errors into `null` or default secret strings, which can let the app keep running without permissions or with bogus secrets.

## 6. HTTP Boundary: Exposing Safe Problem Details

With Spring Framework 6 and Spring Boot, `ProblemDetail` is well suited for `application/problem+json` error responses. The controller advice below separates **temporarily unavailable dependency** from internal errors without exposing original messages or causes:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class VaultFailureAdvice {

    private static final Logger log =
            LoggerFactory.getLogger(VaultFailureAdvice.class);

    @ExceptionHandler(SafeVaultAccessException.class)
    public ResponseEntity<ProblemDetail> handle(SafeVaultAccessException ex) {
        boolean temporarilyUnavailable = switch (ex.kind()) {
            case VAULT_UNAVAILABLE, VAULT_THROTTLED -> true;
            default -> false;
        };
        HttpStatus status = temporarilyUnavailable
                ? HttpStatus.SERVICE_UNAVAILABLE
                : HttpStatus.INTERNAL_SERVER_ERROR;

        ProblemDetail problem = ProblemDetail.forStatus(status);
        problem.setTitle("Unable to complete request");
        problem.setDetail(temporarilyUnavailable
                ? "Service is temporarily unavailable."
                : "Service could not process the request.");
        problem.setProperty("code", temporarilyUnavailable
                ? "DEPENDENCY_UNAVAILABLE"
                : "INTERNAL_DEPENDENCY_ERROR");
        problem.setProperty("referenceId", ex.referenceId());

        // Log only controlled fields; never pass ex as a Throwable argument.
        log.warn("vault_failure operation={} kind={} referenceId={}",
                ex.operation(), ex.kind(), ex.referenceId());

        return ResponseEntity.status(status).body(problem);
    }
}
~~~

Example response:

~~~json
{
  "type": "about:blank",
  "title": "Unable to complete request",
  "status": 503,
  "detail": "Service is temporarily unavailable.",
  "code": "DEPENDENCY_UNAVAILABLE",
  "referenceId": "7f1269b1-92c6-4bc0-a722-071d1cba5fa4"
}
~~~

`referenceId` lets operations locate the matching log record. Callers do not need to know the `secret/` mount, auth method, policy, authorization cause, Vault URL, or SDK exception class.

**Do not forward Vault's HTTP 403 straight as a 403 to end users** just because the dependency lacked read permission. A Vault `403` is a **backend/workload permission error**, not necessarily an end-user business authorization denial. Conflating the two can mislead external clients or leak Vault configuration details. Return 503 only when the dependency is genuinely temporarily unavailable; policy/config mistakes are server-side issues requiring operational fixes, not public client retries.

To reduce the risk of Spring Boot leaking messages/stacktraces on unhandled error paths, lock down default error settings:

~~~yaml
server:
  error:
    include-message: never
    include-stacktrace: never
    include-binding-errors: never
~~~

These options restrict default error endpoints. They do **not** automatically protect custom controllers/advice, loggers, tracing, message brokers, audit sinks, or third-party error reporters; review every channel.

## 7. Logging and Tracing While Preserving Investigative Detail

### Safe Allowlist Logging

Log only controlled fields:

~~~java
log.warn("vault_failure operation={} kind={} ref={}",
        ex.operation(), ex.kind(), ex.referenceId());
~~~

When internal logs genuinely need extra cause information, record only the **class name**:

~~~java
Throwable cause = ex.getCause();
String causeClass = cause == null
        ? "none"
        : cause.getClass().getSimpleName();

log.warn("vault_failure kind={} ref={} causeClass={}",
        ex.kind(), ex.referenceId(), causeClass);
~~~

Avoid these logging patterns:

~~~java
// DO NOT DO THIS:
log.error("Vault failed", ex);                      // Prints full stack/cause.
log.error("Vault failed: {}", ex.getMessage());     // May leak data.
log.error("Cause: {}", ex.getCause());              // May invoke toString().
log.error("Payload: {}", requestBody);              // Secret in request.
log.error("Response: {}", vaultResponse.getData()); // Secret in response.
~~~

Many SLF4J backends treat a trailing `Throwable` argument as an exception whose stack trace should be printed, even when placeholders are used. Therefore, **never pass a raw `Throwable` into routine log calls**. The same rule applies to `System.err.println(ex)`, `printStackTrace()`, interceptor logs, `@ControllerAdvice`, dead-letter queues, and exception reporters.

### Metrics and Distributed Tracing

With Micrometer/Prometheus, keep metric labels bounded in cardinality and allowlisted:

~~~text
vault_operation_failures_total{
  operation="ORDERS_CONFIG_READ",
  kind="VAULT_ACCESS_DENIED"
}
~~~

Never attach `token`, `secret value`, `role_id`, `secret_id`, full URLs, request payloads, or `exception.message` to metric labels. A per-incident `referenceId` is also **unsuitable as a Prometheus label** due to unbounded cardinality; keep IDs in logs/traces instead.

With OpenTelemetry/APM, calling `span.recordException(ex)` or letting frameworks auto-record errors can emit attributes like `exception.message` and `exception.stacktrace`. To prevent leaks, configure instrumentation/exporters **not to emit those attributes automatically**, or enforce tested redaction rules, recording only filtered error codes and cause classes. Never assume tracing tools are safe by default.

### Controlled Debugging

**Preserving `cause`** remains valuable: operations can separate network, TLS, Vault auth, role/policy, and API contract errors. When an organization needs full stack traces to investigate severe incidents, use a restricted diagnostic channel with tight access control, short retention, tested redaction, and approval workflows—never turn on "log everything at debug" in production. Because `cause` itself can hold sensitive text, even internal log stores should not persist it raw without controls.

## 8. Retries and Resilience Based on Error Kind, Not Message Strings

Classify Vault errors to avoid infinite retries or worsening outages:

| Error Type | Retry? | Explanation |
| --- | --- | --- |
| Auth error / 403, missing policy permission | Do not keep retrying with same credentials | Fix role/policy or re-authenticate via proper token flow |
| 404 from missing mandatory secret | Do not fast-retry infinitely | Fix path or provision data |
| 429 / rate limit | Bounded retry allowed | Backoff/jitter; honor `Retry-After` if provided and appropriate |
| Timeout or interrupted connection | Bounded retry allowed for reads | Enforce timeouts/deadlines, avoid request storms |
| Vault 5xx | Short-term retry allowed | Combine circuit breaker, alerts, and concurrency caps |
| Valid HTTP response missing required fields | Do not retry arbitrarily | Check version/engine/schema; never use dummy values |
| Unclassified error | Do not auto-retry | Preserve cause and investigate to expand classifier with evidence |

For read-only KV calls, retries are typically low risk compared to issuing PKI certificates, creating SSH certificates, or Transit rewrap/rotate. A state-changing request that **succeeded in Vault before losing the response** can trigger duplicate side effects if retried. Verify idempotency and endpoint contracts before sharing retry policies.

**Circuit breakers do not replace token management.** If a token expired, a policy was revoked, or AppRole/Kubernetes auth broke, a breaker curbs traffic yet cannot fix authorization. Spring Vault's session manager and auth operators must resolve the root cause.

### Never Use Stale Secrets Beyond Permitted Bounds

Some apps cache secrets to keep running during Vault disconnects. That is safe only if each data type has an **explicit freshness and expiration policy**. Never silently keep using revoked credentials, expired leases, or X.509 certificates past `Not After`. During failures, you may keep **still-valid** cached config for a pre-approved window; once expired, fail closed and alert.

## 9. Real-World Scenarios Across KV, Transit, PKI, and Tokens

### KV v2: Missing Secret vs. Permission Failure

An app calls `GET /v1/secret/data/orders/config`. If absent, high-level APIs may return `null`; if policy lacks `read`, an exception is thrown. Neither should expose raw error strings to the frontend; equally, do not collapse both into a single "missing secret" error internally because their remediations differ completely.

### Transit: Plaintext and Ciphertext Can Leak via Exceptions/Logs

Calling `transit/encrypt/orders-key` sends Base64-encoded `plaintext`. **Base64 does not hide plaintext.** Avoid logging request bodies, inputs, response ciphertexts if classified as sensitive, or exception messages when servers/plugins reflect request parameters. Public codes should stay `DEPENDENCY_UNAVAILABLE` or `INTERNAL_DEPENDENCY_ERROR`, while internal logs record `TRANSIT_ENCRYPT` and failure kind.

### PKI: Private Keys Inside Issuance Responses

`pki/issue/<role>` can return `private_key` alongside the certificate and chain. Failures while saving/updating TLS state must never cause a logger to dump the entire `CertificateBundle` or response map. For CSR-based PKI requests, CSRs and DN/SANs can reveal internal identifiers; log only approved role aliases and reference IDs.

### Workload Authentication: Separating Credentials from Config Errors

AppRole uses `role_id`/`secret_id`, and Kubernetes auth uses service-account JWTs. When login fails, never log those credentials or raw request bodies. Keep `cause` to separate TLS timeouts, nonexistent roles, rejected JWTs, or policy mismatches. Even successful login events must never log the issued Vault token.

### Leases: Token Renewal and Secret Leases Are Separate Lifecycles

A token renewal error does not automatically mean DB credential leases failed, and vice versa. Assign distinct `operation` labels such as `VAULT_TOKEN_RENEW` and `DATABASE_LEASE_RENEW` to pinpoint the broken mechanism. Never embed raw tokens or lease IDs in public messages; lease IDs can contain internal paths/identities.

## 10. Testing Cause Preservation and Secret Leak Prevention

For testing, use an easily recognizable **fake sentinel string**, such as `SENSITIVE_TEST_VALUE_NEVER_LOG`. Never use real tokens when testing logging, HTTP responses, or tracing. Use a dev/test Vault instance or a Vault-compatible mock HTTP server returning error bodies containing the sentinel.

| Case | Setup | Pass Condition |
| --- | --- | --- |
| Cause preserved | Throw mock original `RuntimeException`, call adapter | Wrapper has `getCause() == original` |
| Message not concatenated | Cause contains sentinel | `SafeVaultAccessException.getMessage()` omits sentinel |
| HTTP safe | Vault cause/body contains sentinel | `ProblemDetail` body contains only public code, fixed text, and reference ID |
| Logs safe | Capture logs when call fails | Logs contain no sentinel, request body, token, or raw exception message |
| Traces safe | Enable test instrumentation and exporter | No `exception.message`/`stacktrace` contains sentinel |
| Permission denied | Vault HTTP 403 or matching `VaultException` | Dependency 403 is not mechanically returned as caller authorization 403 |
| Vault temporarily down | Timeout, connection error, 429, 5xx | Accurate internal code, bounded retry/breaker, no raw cause printed |
| KV missing | `null` or 404 per client | No default secret used; safe error with reference ID |
| Malformed data | Success body missing `apiKey` | Reports `INVALID_VAULT_RESPONSE`, never logs response |
| Transit/PKI error | Simulate request/response with dummy plaintext or private key | Zero secrets in HTTP/logs/traces on error path |
| Unhandled error | Another exception escapes adapter | Global handler still hides stack traces and raw messages |

Illustrative principle assertion:

~~~java
String sentinel = "SENSITIVE_TEST_VALUE_NEVER_LOG";
RuntimeException original = new RuntimeException(sentinel);
SafeVaultAccessException wrapped = new SafeVaultAccessException(
        VaultFailureKind.UNEXPECTED_VAULT_FAILURE,
        "ORDERS_CONFIG_READ",
        "test-ref-001",
        original);

if (wrapped.getCause() != original) {
    throw new AssertionError("Original root cause was lost");
}
if (wrapped.getMessage().contains(sentinel)) {
    throw new AssertionError("Wrapper message leaked secret");
}
// In integration tests, also assert that HTTP body, captured logs, and
// trace exports do NOT contain the sentinel. Never test getMessage() alone.
~~~

Security tests must run through **the exact serializer, logger, and instrumentation used in production**. Simply mocking `SafeVaultAccessException` and checking its message cannot prove a framework won't print cause stack traces. Whenever you change logging libraries, APM agents, or Spring Boot settings, re-verify the boundary.

## 11. Code Review and Operations Checklist

- [ ] Error messages are built from fixed strings, `enum`s, and controlled IDs; never include `getMessage()` from untrusted sources.
- [ ] When wrapping errors, use constructors accepting `Throwable cause`; never discard root causes of I/O, auth, or Vault operations.
- [ ] `@RestControllerAdvice` returns only error codes, public messages, and reference IDs; never serializes `Throwable` directly.
- [ ] Loggers never receive `Throwable`, raw requests/responses, tokens, private keys, or secret values on routine paths.
- [ ] Trace/metric/audit sinks never emit `exception.message`, stack traces, or raw URLs containing secret parameters.
- [ ] `operation` codes belong to an allowlist distinguishing KV, auth, leases, Transit, and PKI.
- [ ] Bounded retries apply only to eligible errors, accounting for each Vault endpoint's idempotency.
- [ ] Missing secret / permission errors never fall back to default secrets or expired credentials.
- [ ] Sentinel tests verify cause preservation, HTTP responses, logs, traces, and failure fallbacks together.
- [ ] Operators have a safe way to correlate reference IDs with audits/traces without exposing secrets to end users.

## 12. Key Takeaways

Two requirements are simultaneously true: **preserve the error cause** for classification and investigation; **never expose sensitive data from the original error on public channels**. In Spring Vault, the practical approach is wrapping exceptions with the original `cause` intact, attaching a controlled error category and reference ID, and blocking full cause serialization/logging/tracing at external boundaries.

There is no rule saying "just avoid calling `getMessage()` and you are safe": default loggers, APMs, and serializers can still inspect `cause`. Guarantee safety via **an allowlist of exportable fields, access-controlled diagnostics, sentinel tests, and end-to-end monitoring of all error paths**.

### Self-Check Questions

1. Why can `throw new IllegalStateException("Vault error: " + ex.getMessage(), ex)` still leak secrets even though it preserves `cause`?
2. How can you retain the original `Throwable` without leaking Vault response bodies over HTTP?
3. Why can `log.error("Vault failed", wrapped)` be dangerous even if `wrapped.getMessage()` contains only a reference ID?
4. When Spring Vault fails due to a 403 policy error, should the external HTTP API necessarily return 403 to users? Why or why not?
5. Should `pki/issue/<role>` be retried after a timeout the same way as a KV `GET`? Which conditions must be checked?
6. Is a test asserting only that `wrapped.getMessage()` omits a sentinel sufficient to prove the system leaks no secrets?
7. In Spring Vault, what information should you record in metrics, logs, and traces to preserve debuggability without increasing leak risk?

### References

- [Spring Vault — VaultTemplate and Accessing Vault](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
- [Spring Vault — Vault Client and Authentication](https://docs.spring.io/spring-vault/reference/vault/vault-client.html)
- [Spring Vault — Secrets Engines and KV](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html)
- [Spring Framework — Exception Handling in Spring MVC](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-exceptionhandler.html)
- [Spring Framework — Problem Details](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html)
- [HashiCorp Vault — Policies](https://developer.hashicorp.com/vault/docs/concepts/policies)
- [HashiCorp Vault — Audit Devices](https://developer.hashicorp.com/vault/docs/audit)
- [HashiCorp Vault — Lease, Revoke, and Renew](https://developer.hashicorp.com/vault/docs/concepts/lease)
