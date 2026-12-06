# VaultException and Failed Request Context in Spring Vault

## 1. Why Catching Only `VaultException` Is Not Enough

In the **SPRING_VAULT** module, Java applications use `VaultTemplate`/`VaultOperations` to read KV secrets, obtain workload tokens, generate dynamic credentials/leases, call Transit encryption, and work with PKI. A Vault call can fail for many reasons: a missing path, missing ACL permissions, an expired token, invalid request data, a sealed Vault, a lost network connection, invalid TLS, or a temporarily unavailable cloud/database backend.

For example, a payment application calls:

```java
VaultResponse response =
        vaultOperations.read("secret/data/payments/gateway");
```

The following three scenarios may look similar at the business layer, yet require different handling:

- **Secret does not exist:** `read(...)` may return `null`. If configuration allows an optional secret to be absent, this can be a valid state.
- **Token lacks permission:** Vault may return `403 permission denied`; the application must report an authentication/authorization error and fix the configuration. Infinite retries cannot grant extra permissions.
- **Vault temporarily overloaded:** the request may fail with `503` or a timeout; a controlled retry may recover, but only when the operation can be retried safely.

`VaultException` is Spring Vault's base exception class. **The exception class name alone does not provide enough context** to decide whether to retry, report an error to the user, or investigate a security issue. You must combine the exception type, the HTTP status *if present*, the operation being performed, the engine, a normalized logical path, idempotency characteristics, session/token state, and observable traces.

### Lesson Objectives

After this lesson, you will be able to:

1. Identify `VaultException`, login/session error branches, and HTTP errors in Spring Vault.
2. Distinguish a missing read result from a permission error, a configuration error, and an infrastructure error.
3. Design a **failure context** sufficient for investigation without leaking tokens, passwords, plaintext, or private keys.
4. Write an error-handling layer for `VaultTemplate` with an operation-aware retry policy.
5. Integration-test cases for `400`, `403`, `404`, `412`, `429`, `5xx`, timeouts, tokens/leases, and decoding errors.

## 2. Exceptions in Spring Vault: Which Layer Raises the Error?

A call from the application down to Vault typically passes through this chain:

```mermaid
flowchart LR
    A["Business service"] --> B["VaultOperations / VaultTemplate"]
    B --> C["SessionManager / Authentication"]
    B --> D["VaultClient or HTTP transport"]
    D --> E["Vault HTTP API"]
    E --> F["Secrets engine / System API"]
    C -. "Login / token error" .-> B
    D -. "HTTP/TLS/network" .-> B
    F -. "ACL/validation/backend" .-> D
    B -. "VaultException or null result" .-> A
```

| Class / Error Group | Role | Examples to Distinguish |
| --- | --- | --- |
| `org.springframework.vault.VaultException` | Spring Vault's base runtime exception, extending `NestedRuntimeException` | Translated Vault interaction error |
| `org.springframework.vault.authentication.VaultLoginException` | Failure when logging in to obtain a Vault token from an auth method | AppRole wrong SecretID, Kubernetes JWT rejected by the role |
| `VaultSessionManagerException` and subclasses | Failure when managing, renewing, or looking up session/token state | Token expired, failure during renewal or re-authentication |
| `SecretNotFoundException` | Read API requiring existence, e.g., `readRequired(...)` from Spring Vault 4.x | Reading a missing path when business logic requires it |
| `VaultClientResponseException` (**Spring Vault 4.1+**) | Error from `VaultClient`/`ReactiveVaultClient`, with APIs for status and response | HTTP `400`, `403`, `503`; client-layer response read/decode errors |
| `HttpStatusCodeException`, `ResourceAccessException`, and other HTTP client errors | `RestTemplate`/`RestClient` layer errors, appearing as a *cause* or from direct HTTP calls | Server status, timeouts, DNS errors, TLS, connection refused |

**Version compatibility notes:**

- `VaultException` and `VaultLoginException` already existed in Spring Vault versions prior to 4.1.
- `VaultClientResponseException` was introduced in **Spring Vault 4.1**. If your project uses Spring Vault 3.x/4.0, do not import this class; instead inspect the actual exception and the *cause chain* of the corresponding HTTP client.
- `VaultOperations.read(String)` may return `null` when a path is not found. `VaultOperations.readRequired(String)` is available in the 4.x line and turns a missing entry into `SecretNotFoundException`. Do not assume every `404` error maps to the same exception class across all methods and versions.
- Methods such as `write(...)` may return `null` when an endpoint succeeds without a response body. **`null` does not always mean failure**, depending on the specific API contract.

The reliable approach is to **read the contract of the method being called and verify the actual Spring Vault version**. Do not rely solely on exception names or error message strings to infer status.

## 3. HashiCorp Vault HTTP Error Responses

When Vault returns an error HTTP status, the typical response looks like:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/json

{
  "errors": ["permission denied"]
}
```

The `errors` array contains server-side messages. This is **diagnostic data**, not content safe to expose directly in public APIs or log in full. For certain proxy/TLS/timeout failures, **there is no Vault HTTP response at all**, so there will be no `errors` JSON.

| Status / State | Common Meaning | Investigation Direction | Should You Retry? |
| --- | --- | --- | --- |
| `400 Bad Request` | Invalid payload, missing required parameters, invalid key/context/format | Inspect schema and input data | Usually **no**; fix the request |
| `403 Forbidden` | Invalid/expired token, mismatched policy or auth/namespace | Workload auth, token session, Vault ACL | Do not retry infinitely; only perform controlled re-login when the token has genuinely expired |
| `404 Not Found` | Mount/path does not exist, secret absent, **sometimes Vault intentionally masks permissions with 404** | Check path, KV version, ACL, and read semantics | Do not retry by default; distinguish optional/missing/config |
| `405 Method Not Allowed` | Wrong HTTP method for the endpoint | Check the API contract | No |
| `412 Precondition Failed` | Some Enterprise deployments encounter unmet eventual consistency | Check request, namespace, topology | Short retry with backoff is possible |
| `429` | Can be a **standby health status** or quota/rate limiting | Check the endpoint: `sys/health` differs from secret-issuing APIs | Context-dependent: route to active node or apply backoff |
| `472`, `473`, `474` | Replication/standby/HA state in Vault health checks | Analyze `sys/health` and load balancer routing | Do not directly interpret as a secret ACL error |
| `500` | Internal Vault or backend error | Vault audit/metrics, storage/backend health | Bounded retry if the operation is safe |
| `501` | Vault is not initialized | Cluster bootstrap/unseal status | Operational incident; do not spam retries |
| `502` | Vault call to a third-party backend failed | Relevant AWS/Azure/GCP/database/plugin | Retry only when business logic/side effects allow |
| `503` | Vault sealed, under maintenance, overloaded, or temporarily unavailable | Health, HA, latency, storage, network | Bounded retry if appropriate |

**Warning about 404:** `404` is not conclusive proof that the caller has permission and the secret does not exist. Vault can return `404` to avoid disclosing resource existence. You must verify ACLs using an appropriate administrative identity when diagnosing; never probe permissions by attempting to read another tenant's secrets.

**Warning about 429:** the `/sys/health` endpoint returns `429` by default when a node is standby. In secret-reading flows, `429` can also indicate rate/quota limits. Preserve the endpoint name, request type, and response source in the failure context to avoid applying a single rule to all `429` responses.

**There is no HTTP status** in DNS errors, TLS handshakes, connect timeouts, or read timeouts before a response is received. In those cases, record `httpStatus = null` and classify it as a transport error instead of inventing `500` or `503`.

## 4. What Does Failed Request Context Include?

An error like `VaultException: permission denied` does not answer "which service, which operation, which target, when, how many retries, and which layer succeeded or failed?". You should standardize a **failure context** before propagating errors across application layers.

| Field to Record | Safe Example | Why Is It Needed? |
| --- | --- | --- |
| `operation` | `KV_READ`, `TRANSIT_ENCRYPT`, `PKI_ISSUE`, `LEASE_RENEW` | Distinguish retryable operations from ones with side effects |
| `method` | `GET`, `POST` | Identify the HTTP contract; **not sufficient** to determine idempotency |
| `pathTemplate` | `secret/data/{service}/{key}` | Match routes without putting arbitrary IDs/secrets into logs |
| `mount` / `engine` | `secret` + `KV_V2`, `transit`, `pki` | Detect wrong mount or wrong API version |
| `service` and `environment` | `payment-api`, `staging` | Isolate affected workloads |
| `namespace` | Normalized namespace alias | Distinguish Vault Enterprise/HCP namespaces |
| `authMethod` | `kubernetes`, `approle`, `jwt` | Investigate token acquisition/renewal errors; **contains no token** |
| `attempt` / `elapsedMs` | `2`, `870` | Measure retries and latency |
| `httpStatus` | `403`, `503`, or `null` | Separate HTTP errors from transport errors |
| `failureCategory` | `ACCESS_DENIED`, `MISSING`, `TRANSIENT` | Drive application reaction |
| `correlationId` | Application-generated trace ID | Correlate business request logs with gateway and audit logs |
| `vaultRequestId` | Audit/request ID if genuinely provided | Correlate Vault logs without storing payloads |

**Do not record**: `X-Vault-Token`, AppRole `secret_id`, Kubernetes JWT, unprotected token accessors, KV values, access keys/secrets, PKI private keys, raw Transit plaintext/ciphertext, or unfiltered JSON request/response bodies. **Vault paths can contain sensitive data**, so log only a *route template* or a controlled path, never arbitrary raw URLs from input.

Vault audit devices include a Vault-generated request ID. If the client/gateway does not actually receive this ID through a verified mechanism, **do not fabricate `X-Vault-Request-Id` and claim it came from Vault**. Generate a `correlationId` in the application and correlate with audit logs via permitted metadata, timestamps, and workload identity.

### Context Preservation Flow

```mermaid
flowchart LR
    X["HTTP handler / Job"] -->|"correlationId, operation"| S["Java Service"]
    S -->|"path template, auth"| V["Spring Vault"]
    V -->|"request"| H["Vault server"]
    H -->|"status/errors or timeout"| V
    V -->|"exception / null"| C["Failure classifier"]
    C -->|"category + safe metadata"| O["Metrics / sanitized log"]
    C -->|"domain error"| X
```

Context is created **before** calling Vault and enriched with results after a failure. Building context by parsing stack traces or messages after an error often misses operation details and risks leaking data from internal messages.

## 5. Classifying Errors by Business Behavior

You can define a vendor-independent taxonomy:

| Category | When to Classify | Default Action |
| --- | --- | --- |
| `NOT_FOUND` | Read endpoint returns an absent state matching its contract (e.g., `VaultOperations.read` returns `null`) | Return missing-secret result or configuration error depending on the case |
| `ACCESS_DENIED` | Vault denies permission (`403`) with no evidence that the session token expired | Stop and alert operators to inspect ACLs |
| `AUTH_FAILURE` | `VaultLoginException`, session manager fails to obtain a login token | Inspect workload auth/role; controlled re-auth may apply |
| `INVALID_REQUEST` | `400/405` caused by invalid path/payload/operation | Fix code, schema, or input |
| `CONFLICT_OR_CONSISTENCY` | `412`, KV v2 CAS conflict, data not yet converged | Conditional retry or re-read version |
| `TRANSIENT_DEPENDENCY` | `5xx`, quota/rate `429`, transport timeout | Bounded retry if the operation is safe and deadline remains |
| `UNAVAILABLE` | Vault sealed/uninitialized/persistent HA routing failure | Circuit breaker, operational alert |
| `INVALID_RESPONSE` | Successful response missing required fields or unparseable | Report integration error; do not fabricate default secrets |
| `UNKNOWN` | Unclassifiable or missing status | Preserve a safe internal error code and investigate further |

Remember that **a status code alone does not determine the entire category**. A `403` when calling `auth/kubernetes/login` is a login failure, whereas a `403` when reading KV after a successful login is usually an ACL or session issue. A `404` on `opsForKeyValue` must be checked against KV v1/v2 mount configuration and the method called. A `502` when issuing cloud credentials may mean the backend partially executed the operation before reporting a failure.

## 6. Java Code: Aggregating Vault Errors with Safe Context

The examples below use Java 17 and **Spring Vault 4.1+**. In this version, `VaultClientResponseException` provides `getStatusCode()`; `VaultLoginException` is dedicated to login failures. Replace routes and session configuration with your system's existing beans.

### 6.1. Context Class Without Secrets

```java
import java.util.UUID;

public record VaultCallContext(
        String operation,
        String pathTemplate,
        String service,
        String correlationId
) {
    public static VaultCallContext forPaymentsKey() {
        return new VaultCallContext(
                "KV_READ",
                "secret/data/payments/{key}",
                "payment-api",
                UUID.randomUUID().toString()
        );
    }
}
```

`pathTemplate` is a **controlled fixed configuration value**, not a raw path accepted from user input. `correlationId` is used to correlate business logs; in systems that already have OpenTelemetry/trace IDs, reuse the current trace ID instead of generating a new ID at every layer.

### 6.2. Domain Exception Safe for Logs/APIs

```java
public final class SafeVaultAccessException extends RuntimeException {

    private final String category;
    private final Integer httpStatus;
    private final String correlationId;

    public SafeVaultAccessException(
            String category, Integer httpStatus, String correlationId) {

        super("Vault dependency failed: " + category
                + ", correlationId=" + correlationId);
        this.category = category;
        this.httpStatus = httpStatus;
        this.correlationId = correlationId;
    }

    public String category() { return category; }
    public Integer httpStatus() { return httpStatus; }
    public String correlationId() { return correlationId; }
}
```

This example **does not attach the raw Vault cause** to the exception exposed in general responses/logs, because messages, URLs, or bodies from different clients may contain sensitive data. A production system may retain the cause in a controlled audit store governed by filtering policies and restricted log access; you do not have to discard root details in every context.

### 6.3. Reading KV v2 with Explicit Error Mapping

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.VaultException;
import org.springframework.vault.authentication.VaultLoginException;
import org.springframework.vault.client.VaultClientResponseException;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class PaymentGatewaySecretService {

    private static final String PATH =
            "secret/data/payments/gateway"; // KV v2 path

    private final VaultOperations vaultOperations;

    public PaymentGatewaySecretService(VaultOperations vaultOperations) {
        this.vaultOperations = vaultOperations;
    }

    public String readApiKey() {
        VaultCallContext context = VaultCallContext.forPaymentsKey();

        try {
            VaultResponse response = vaultOperations.read(PATH);

            // read() may return null when the path is not found.
            if (response == null) {
                throw new SafeVaultAccessException(
                        "NOT_FOUND", null, context.correlationId());
            }
            if (response.getData() == null) {
                throw new SafeVaultAccessException(
                        "INVALID_RESPONSE", null, context.correlationId());
            }

            // Vault KV v2: response.data.data holds the actual key/value pairs.
            Object nested = response.getData().get("data");
            if (!(nested instanceof Map<?, ?> values)) {
                throw new SafeVaultAccessException(
                        "INVALID_RESPONSE", null, context.correlationId());
            }

            Object value = values.get("apiKey");
            if (!(value instanceof String key) || key.isBlank()) {
                throw new SafeVaultAccessException(
                        "MISSING_FIELD", null, context.correlationId());
            }

            return key;
        }
        catch (VaultLoginException e) {
            throw new SafeVaultAccessException(
                    "AUTH_FAILURE", null, context.correlationId());
        }
        catch (VaultClientResponseException e) {
            int status = e.getStatusCode().value();
            throw new SafeVaultAccessException(
                    classifyHttpStatus(status), status,
                    context.correlationId());
        }
        catch (VaultException e) {
            // Covers session, decode, or unspecified Vault client errors...
            throw new SafeVaultAccessException(
                    "VAULT_CLIENT_ERROR", null, context.correlationId());
        }
    }

    private static String classifyHttpStatus(int status) {
        return switch (status) {
            case 400, 405 -> "INVALID_REQUEST";
            case 403 -> "ACCESS_DENIED";
            case 404 -> "NOT_FOUND_OR_HIDDEN";
            case 412 -> "CONSISTENCY";
            case 429, 500, 502, 503 -> "TRANSIENT_OR_UNAVAILABLE";
            case 501 -> "NOT_INITIALIZED";
            default -> "HTTP_ERROR";
        };
    }
}
```

**Limitations of this example to understand:**

- The code uses `VaultClientResponseException`, which belongs to **Spring Vault 4.1+**. On older versions, replace this catch branch with classification based on the exception/cause actually thrown by the underlying client (see the next section). Do not copy this import into a version that does not have the class.
- `read()` returning `null` does not guarantee that the underlying HTTP status was `404` in every implementation path. The example records `httpStatus=null` because no status was directly observed, while using the `NOT_FOUND` category to describe the business outcome. `response.getData() == null` is classified separately as `INVALID_RESPONSE`.
- KV v2 secrets can be **soft deleted**, have destroyed versions, or have no readable version. Consider domain semantics rather than treating every `null` as `404` at all times.
- The code above demonstrates **error classification**, not automatic retries. Do not place a retry loop inside the read method before establishing deadlines, retry budgets, and observability.
- If `VaultClientResponseException` arises from a decode/transport error in a version or configuration without an actual HTTP status, do not infer a status from the message; adjust the mapper to match the verified transport and specific exception classes.

### 6.4. Spring Vault 3.x / 4.0: Inspecting the *Cause Chain* for HTTP Exceptions

In older versions, `VaultResponses` may wrap Spring HTTP client exceptions inside `VaultException`. Here is a helper that **only extracts status when an `HttpStatusCodeException` is actually present**:

```java
import org.springframework.web.client.HttpStatusCodeException;

public final class VaultHttpStatusSupport {

    private VaultHttpStatusSupport() {}

    public static Integer findHttpStatus(Throwable failure) {
        Throwable current = failure;

        while (current != null) {
            if (current instanceof HttpStatusCodeException http) {
                return http.getStatusCode().value();
            }
            current = current.getCause();
        }
        return null; // Could be DNS/TLS/timeout or an error without a status.
    }
}
```

This helper **does not guarantee** it will always find a status: some versions/adapters translate errors into messages without preserving the HTTP exception as a cause. Do not parse numbers like `403`/`500` from `getMessage()` with regex and treat them as reliable status codes.

## 7. Handling Three Common Scenarios Properly

### 7.1. Missing Secret and Wrong KV Path

For KV v2 mounted at `secret`, the direct read API is `secret/data/{path}`. The KV v1 logical path `secret/payments/gateway` is **not equivalent** to the KV v2 path `secret/data/payments/gateway`.

```text
Mount:           secret/
Engine version:  KV v2
Logical key:     payments/gateway
Raw API read:    GET /v1/secret/data/payments/gateway
Payload nested:  response.data.data.apiKey
```

In Spring Vault, you can use `vaultOperations.opsForKeyValue("secret", KV_2)` so the library manages KV v2 path formatting. When reading via raw `read(String)`, the developer is responsible for the route and response structure.

If the secret is **optional**, `null` can be interpreted as `Optional.empty()`. If the secret is **required at startup**, a missing secret must fail startup with a clear configuration error message. Never substitute fake password values or expired caches to keep a security-sensitive flow running.

### 7.2. `403`: Expired Token or Wrong ACL?

Two root causes can both return `403`:

- Workload authentication (AppRole/Kubernetes/JWT) failed to obtain a valid token, or the session token was revoked/expired.
- The token is valid, but the Vault policy does not grant `read` on the route, or the namespace is wrong.

An appropriate diagnostic workflow is: verify that the Vault session manager is running and login/renewal succeeds; verify token validity in an authorized environment; use capability/ACL inspection mechanisms and verify mount, namespace, and path. **Do not log the Vault token to inspect it**, do not loop login retries endlessly when the role/policy is misconfigured, and never grant a root token to work around `403`.

When using Spring Vault session management, re-login/renewal must be handled by the token-management component. Business code should simply report the classified `AUTH_FAILURE` or `ACCESS_DENIED` error and reject the operation until valid authentication is available.

### 7.3. Timeout: Unknown Whether Vault Completed Execution

A timeout is an **indeterminate outcome**, not automatic proof that Vault never processed the request. For example:

```text
App --> Vault: POST pki/issue/payment-client
Vault: creates certificate, records lease, sends response
Network: drops the response
App: read timeout
```

The application does not know whether the certificate was issued. Blindly retrying can issue **an additional certificate and private key**. Similarly, retrying token creation, dynamic database credentials, or cloud credential endpoints can create extra secrets/leases. Track requests by job, reconcile created resources if the backend allows, bound retries, and maintain a cleanup process.

For **GET KV**, retrying is usually safe regarding Vault-side side effects, though you still need to bound frequency, wait time, and rate-limit exposure. With `POST transit/encrypt`, encryption can produce different ciphertext bytes across calls due to randomness; check the business contract before treating two calls as equivalent.

## 8. Retry, Backoff, Circuit Breaker, and Idempotency

### 8.1. Retry Matrix by Operation

| Operation | Side Effects to Consider? | Retry Rule on Timeout / `5xx` |
| --- | --- | --- |
| `GET secret/data/...` | Does not mutate Vault data | Usually safe for bounded retries |
| `GET sys/health` | None | Can retry or switch to active endpoint based on topology |
| `POST transit/decrypt/{key}` | Typically does not mutate business data in Vault | Can perform bounded retries when ciphertext/context are unchanged and caller is authenticated |
| `POST transit/encrypt/{key}` | Output bytes may differ; has audit/usage effects | Retry only if business logic accepts a new result without duplicate writes |
| `POST auth/token/create` | **Yes**, creates a new token | Do not blindly retry; may create orphan/extra tokens |
| `GET database/creds/{role}` | **Yes**, may create a new user/password even though it is a GET | Do not assume "GET is always idempotent" |
| `POST pki/issue/{role}` | **Yes**, issues a new certificate | Avoid blind retries; track serial/lease |
| `POST sys/leases/renew` | **Yes**, mutates TTL | Re-read lease and determine state before repeating |
| `POST sys/leases/revoke` | **Yes**, mutates state | Check status/error messages and backend contract before repeating |
| `POST secret/data/... ` with KV v2 CAS | **Yes**, increments version if write succeeds | CAS helps detect duplicate/conflicting writes; re-read metadata before deciding |

Key rule: **HTTP method does not determine idempotency in Vault**. A GET against a dynamic secrets engine can **create a new secret**. Attach a retry policy only after knowing the backend and endpoint semantics.

### 8.2. An Operational Retry Policy

For a safe KV read operation:

1. Classify errors: retry only appropriate transient categories such as temporary network timeouts, `412`, quota `429`, and select `5xx` responses.
2. Bound attempts, e.g., **at most 3 total calls**; do not stack retries across the HTTP client, Spring Retry, and the business service.
3. Use **exponential backoff with jitter** (e.g., base 100 ms, 200 ms, 400 ms plus jitter) and honor `Retry-After` when actually present.
4. Respect the business request deadline and Vault client connect/read timeouts.
5. On repeated failures, open a short **circuit breaker** to avoid overloading Vault, then probe again in half-open state.
6. Increment metrics and record the final safe failure context; never log secrets/tokens.

Each layer has its own timeout: connect, TLS handshake, read, and overall deadline. A batch job can tolerate longer retries than a synchronous HTTP request, but must never hold database connections/transactions open while retrying indefinitely.

### 8.3. A Circuit Breaker Does Not Replace Authentication

Circuit breakers are appropriate when Vault is **temporarily unavailable**, but should **not** open on `403` policy misconfigurations or `400` invalid payloads expecting them to heal on their own. For secrets used to sign tokens, encrypt, decrypt, or authenticate, "falling back to old credentials" can violate TTL limits, rotation, or revocation. Clearly define when a valid cache may be used and when to **fail closed**.

For example: an application may cache non-sensitive KV configuration with an explicit TTL and version; it must not reuse an expired-lease database password to process payments. Vault tokens and leases have their own lifecycles; monitor expiration times, renewals, revocations, and workload re-authentication.

## 9. Logs and Metrics: Informative Without Leaking

### 9.1. Example Standardized JSON Log Record

```json
{
  "event": "vault_request_failed",
  "service": "payment-api",
  "environment": "staging",
  "operation": "KV_READ",
  "pathTemplate": "secret/data/payments/{key}",
  "engine": "KV_V2",
  "authMethod": "kubernetes",
  "httpStatus": 403,
  "failureCategory": "ACCESS_DENIED",
  "attempt": 1,
  "elapsedMs": 87,
  "correlationId": "a99b2a4c-9f0e-4b23-9667-b77af77a09b4"
}
```

This record **contains no** `Authorization`, `X-Vault-Token`, `secret_id`, raw URI containing tenant IDs, JSON payloads, or unfiltered error bodies. All values in the example are illustrative.

Some logging frameworks automatically append the entire exception chain to the message. Review appender configurations, HTTP wire logging, tracing interceptors, and middleware to avoid accidentally logging credentials on failure. You may retain stack traces for investigation in restricted log storage, while still filtering/blocking sensitive content.

### 9.2. Recommended Metrics

- `vault_requests_total{operation,engine,outcome}`: success/failure traffic.
- `vault_request_duration_seconds{operation,engine}`: latency by endpoint group.
- `vault_failures_total{category,status_class}`: failure counts and status classes.
- `vault_retry_total{operation,reason}`: retry pressure, detecting retry storms.
- `vault_auth_renew_failure_total{auth_method}`: session lifecycle failures.
- `vault_lease_renew_failure_total{engine}`: lease renewal failures.
- `vault_circuit_breaker_state{dependency}`: call-blocking state.
- `vault_available_secret_age_seconds{category}`: age of cached data when an explicit caching policy exists.

Limit label cardinality: **do not use** `requestId`, `correlationId`, token accessors, dynamic paths containing IDs, ciphertext, or arbitrary usernames/tenants. Specific identifiers belong in logs/traces under data protection policies; metrics should use templates or low-cardinality groups.

## 10. Integration Testing: Do Failures Behave as Expected?

Combine:

- **Unit tests** for the failure classifier, `null`/missing-field contracts, and retry/idempotency rules.
- **HTTP adapter tests** with a stub server (e.g., MockWebServer/WireMock) returning statuses and `errors` JSON, timeouts, and malformed responses; configure the exact HTTP client used by `VaultTemplate` to observe real exceptions.
- **Integration tests** against dev/test Vault with KV v2, restrictive policies, workload auth roles, short-lived tokens, Transit, and a lease-backed engine when end-to-end verification is needed.
- **Chaos/HA tests** in an isolated environment simulating sealed/standby/proxy/timeout conditions and verifying retry budgets/circuit breakers.

| Scenario | Expectation |
| --- | --- |
| `read("secret/data/...")` with missing key | `null` or domain `NOT_FOUND` depending on API/method; not confused with `403` |
| Valid token missing `read` policy | Vault denies; `ACCESS_DENIED`, no infinite retries |
| Kubernetes/AppRole login rejected | `VaultLoginException` or corresponding session error; `AUTH_FAILURE` |
| Sending invalid Transit context/key version | `400`/`INVALID_REQUEST`, no automatic retry with the same payload |
| KV v2 using wrong mount/version path | Corresponding error or `null`; path template log sufficient for diagnosis |
| Vault HTTP `503` on KV read | Bounded retry with backoff; returns clear dependency error once budget is exhausted |
| Vault HTTP `412` | Controlled retry when eventual consistency applies |
| `429` at standby `sys/health` | Recognized as HA status, not reported as "KV quota full" |
| DNS failure/read timeout | `httpStatus=null`; transport classification; does not fabricate `500` |
| API returning `204` | Empty body not treated as an error when endpoint contract permits |
| Dynamic secret creation endpoint times out after processing | No unbounded duplicates; lease reconciliation/cleanup mechanism exists |
| KV v2 response missing `data.data` | `INVALID_RESPONSE`, does not return a fake default secret |
| Error response contains sensitive strings | Application API/logs/metrics do not leak tokens or secrets |
| Consecutive failures exceed retry budget | Circuit breaker/alert activates, preventing a retry storm |

A practical test should read the same key twice using two Vault tokens with different policies: token A permitted to read, token B denied. Verify that the application records different values for `httpStatus`, `category`, `authMethod`, and `correlationId` without logging the tokens. Next, block connectivity to Vault briefly to compare a transport error **without a status** against a Vault error **with a status**.

### Testing Against Duplicate Writes

For endpoints with side effects (token creation, PKI issuance, dynamic database credentials), simulate **server completes processing while client loses the response**. Expect the application **not** to issue unbounded additional resources just because of a timeout; there must be bounds, outcome checks, and owned cleanup. This matters more than a unit test merely proving that a `retry(...)` method executes three times.

## 11. Incident Diagnosis Checklist

1. Identify the **operation and path template**, engine/mount, KV v1/v2, namespace, and workload/auth method.
2. Check whether there was an **actual HTTP response** or a DNS/TLS/timeout error; record only observed statuses.
3. Distinguish `read() == null`, bodyless `204` success, masked `404`, and ACL/auth `403`.
4. Record exception type and **sanitized cause**; distinguish `VaultException`, `VaultLoginException`, and client version.
5. Assess whether the operation may have **side effects**: `GET database/creds` or `POST pki/issue` can create data/leases.
6. Retry only appropriate transient errors within budget; apply backoff, timeouts, and circuit breakers.
7. Correlate session tokens and leases if failures involve renewal/revocation; do not broadcast token IDs.
8. Inspect Vault health/HA, plugins/backends, audit logs, and metrics by correlationId/time window.
9. Return a safe domain error code to callers with correlationId; keep investigative details in controlled logging systems.
10. Re-test in an appropriate environment, especially for permission, auth, and side-effecting operations.

## 12. References

- [Spring Vault — VaultException API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/VaultException.html): root exception class and cause structure.
- [Spring Vault — VaultClientResponseException (4.1+)](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/VaultClientResponseException.html): HTTP status, response headers, and body.
- [Spring Vault — VaultLoginException](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/VaultLoginException.html): Vault login failures.
- [Spring Vault — VaultOperations](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html): `read`, `readRequired`, `write`, and domain operations.
- [Spring Vault — Vault Client Access](https://docs.spring.io/spring-vault/reference/vault/vault-client.html): `RestClient`, `VaultClient`, `VaultTemplate`, and error-handling strategies.
- [HashiCorp Vault — HTTP API](https://developer.hashicorp.com/vault/api-docs): `errors` structure, HTTP status codes, `200`/`204`.
- [HashiCorp Vault — System Health API](https://developer.hashicorp.com/vault/api-docs/system/health): active, standby, sealed, and DR statuses.
- [HashiCorp Vault — Tokens](https://developer.hashicorp.com/vault/docs/concepts/tokens): TTL, token permissions, and revocation hierarchy.
- [HashiCorp Vault — Leases](https://developer.hashicorp.com/vault/docs/concepts/lease): renew/revoke and dynamic secret lifecycles.

**Remember:** `VaultException` tells you that a Vault operation encountered an error, but deciding whether to **retry, fail closed, report a configuration issue, or handle a missing result** must depend on **request context, HTTP status if present, API contract, and the secrets engine's side effects**. That context must be sufficient for investigation while always staying safe against secret leakage.
