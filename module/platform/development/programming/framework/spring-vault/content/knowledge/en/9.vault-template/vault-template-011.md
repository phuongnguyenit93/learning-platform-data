# Mapping HTTP Errors to Library Exceptions in Spring Vault

When a Java application calls `VaultTemplate.read()`, `write()`, `delete()`, or `opsFor...` groups, HashiCorp Vault may reject the request due to invalid data, insufficient permissions, an expired token, a wrong API path, or service unavailability. On the Java side, most of these cases are not returned as a `VaultResponse` with a `success=false` field; instead, **they are translated by the HTTP client layer and Spring Vault into exceptions**.

Knowing **which HTTP errors map to which exceptions, and when no exception is thrown**, helps you write safe services: never turning HTTP 403 into "secret not found", never retrying a malformed request indefinitely, never logging responses containing secret data, and never obscuring root causes during Vault outages.

This lesson belongs to the **VaultTemplate** chapter of the **SPRING_VAULT** module. The overall module covers Java access to HashiCorp Vault via `VaultTemplate`, workload authentication, authorization policies, KV secrets, token/lease lifecycles, Transit encryption, PKI, error handling, monitoring, and integration testing. This lesson focuses on **how HTTP errors map to exceptions**, highlighting notable differences across Spring Vault generations.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the chain **HTTP response → Spring HTTP client → Spring Vault exception → business error**.
2. Identify `VaultException`, `VaultClientResponseException`, and HTTP exceptions that may appear in the cause chain; understand library version factors.
3. Distinguish HTTP 400/401/403/404/409/429/5xx from TLS errors, timeouts, JSON mapping errors, and empty responses.
4. Design an adapter layer that classifies errors while preserving **not found**, **permission denied**, **invalid request**, and **unavailable** semantics.
5. Test realistically against Vault policies without leaking secrets in exceptions or logs.

## 1. Processing Flow from Vault HTTP to Java Exception

When a request is made like:

```java
VaultResponse response = vaultTemplate.read("legacy/app/db");
```

Spring Vault uses the configured HTTP client to call the matching Vault API. If the server returns success, the response is converted to a Java object. If the server returns an error, the client and Vault layer may translate the error into an exception.

```mermaid
sequenceDiagram
    participant App as Java service
    participant VT as VaultTemplate
    participant Client as HTTP client / VaultClient
    participant Vault as Vault API
    App->>VT: read("legacy/app/db")
    VT->>Client: GET /v1/legacy/app/db + auth
    Client->>Vault: HTTP request
    alt HTTP 2xx
        Vault-->>Client: JSON data
        Client-->>VT: Response
        VT-->>App: VaultResponse
    else HTTP 4xx / 5xx
        Vault-->>Client: status + errors
        Client-->>VT: HTTP exception
        VT-->>App: VaultException or subtype
    else Network / TLS / timeout
        Client-->>VT: I/O exception
        VT-->>App: Exception depending on client/version
    end
```

An example Vault error response might be:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/json

{
  "errors": ["permission denied"]
}
```

The `errors` JSON above is **not a normal secret `data` structure**. The application should not expect `response.getData()` to return `{"errors": ...}` to manually detect 403 errors; that belongs to the status/exception handling layer.

Some `read()` operations handle 404 specially (returning `null` instead of throwing an exception). Therefore, **you cannot assert that every non-2xx HTTP status always produces the same exception type**. Check the specific method's contract and your Spring Vault version.

## 2. Distinguishing Exception Classes and Library Versions

### `VaultException`: Spring Vault's General Exception Type

Spring Vault defines `org.springframework.vault.VaultException`, a runtime exception specifically for errors interacting with Vault. It sits one abstraction layer above raw HTTP errors.

Example:

```java
import org.springframework.vault.VaultException;

try {
    vaultTemplate.write("secret/data/app/db", requestBody);
} catch (VaultException ex) {
    // Error related to interacting with Vault.
    // Classify before deciding on retries or business messages.
    throw ex;
}
```

**Do not assume every `VaultException` is an HTTP 403.** Errors can relate to authentication, server responses, client issues, or many other states; exact details depend on the subtype and cause.

### Spring Vault 3.x: `VaultResponses.buildException(...)`

In Spring Vault versions using `RestTemplate`, Spring HTTP can produce exceptions like `HttpClientErrorException` (4xx), `HttpServerErrorException` (5xx), and their parent `HttpStatusCodeException`. Spring Vault provides the utility `org.springframework.vault.client.VaultResponses` with `buildException(HttpStatusCodeException)` and related overloads to convert HTTP errors into `VaultException`.

```text
RestTemplate
   → HttpStatusCodeException
   → VaultResponses.buildException(...)
   → VaultException
   → Java service
```

This is the **processing model of matching library versions/code paths**, not a guarantee that every `VaultTemplate` across all versions builds the exact same cause chain. Applications normally **do not need to call `VaultResponses.buildException()` manually** after `VaultTemplate.read/write()`; the library handles error translation at the client boundary.

### Spring Vault 4.1+: `VaultClientResponseException`

In the Spring Vault 4.1+ API, `VaultClient` and `ReactiveVaultClient` include `org.springframework.vault.client.VaultClientResponseException`, which extends `VaultException`. For HTTP response errors, this class exposes methods such as:

- `getStatusCode()`: retrieves the response `HttpStatusCode`.
- `getResponseHeaders()`: retrieves headers if present.
- `getResponseBodyAsString()` or `getResponseBodyAsByteArray()`: accesses the error body.
- `getResponseBodyAs(Class<T>)`: attempts to decode the body into a concrete Java type.

```java
import org.springframework.vault.client.VaultClientResponseException;

try {
    vaultTemplate.write("secret/data/app/db", requestBody);
} catch (VaultClientResponseException ex) {
    int httpStatus = ex.getStatusCode().value();
    // Use only the status to classify;
    // do not put raw response bodies into logs or APIs.
}
```

Per the reference API, by default when `VaultClient` receives HTTP 4xx/5xx, the exception may wrap `HttpClientErrorException`/`HttpServerErrorException` as its cause. `VaultTemplate` also converts HTTP errors into Spring Vault exceptions; however, an I/O or deserialization error must not be mistaken for an HTTP response with a valid status.

| Group | API/Type to Know | Notes |
|---|---|---|
| General Vault error | `VaultException` | Does not directly guarantee an HTTP status exists |
| Response error in Spring Vault 4.1+ | `VaultClientResponseException` | Exposes status/headers/body APIs; rely on status only when an HTTP response exists |
| Spring HTTP status errors | `HttpStatusCodeException` and subtypes | May appear as a wrapped cause or when calling a lower-level client |
| I/O, connection, timeout errors | `ResourceAccessException` or client/Vault exception wrapping cause | Does not inherently carry an HTTP status |
| Auth/session errors | Exceptions from auth/session mechanisms | Not necessarily the same type as KV path errors |

> **Compatibility note:** Examples using `VaultClientResponseException` require a Spring Vault dependency that includes this class (4.1+). If your application runs 3.x or pre-4.1, use `VaultException` with the cause/status mechanisms supported by your actual version; do not import 4.1+ classes into 3.x codebases.

## 3. Mapping HTTP Statuses to Business Decisions

An HTTP status is an initial signal, **not a complete explanation of every cause**. For instance, 403 can result from missing policy permissions, an expired token, or another authorization rule. 404 can mean a missing key, wrong mount/path, or non-existent endpoint.

| HTTP Status | Common Cause | Suggested App Error Group | Retry Unchanged? |
|---|---|---|---|
| `400 Bad Request` | Missing KV v2 `data`, invalid request JSON, CAS mismatch | `INVALID_REQUEST` or `CONFLICT` once CAS is confirmed | No; fix payload/version |
| `401 Unauthorized` | Identity/token rejected (endpoint-dependent) | `AUTHENTICATION_FAILED` | Do not retry the same token infinitely |
| `403 Forbidden` | ACL policy denies access; possibly token-related | `ACCESS_DENIED` | Do not retry unchanged before fixing auth/policy |
| `404 Not Found` | Key, endpoint, or mount does not exist | `NOT_FOUND` **if matching contract** | Do not retry by default; verify path |
| `405 Method Not Allowed` | Calling `write()` POST on a PATCH/GET-only endpoint | `METHOD_NOT_ALLOWED` | No; fix HTTP method |
| `409 Conflict` | Contention per endpoint contract (if engine uses this code) | `CONFLICT` | Resolve contention condition first |
| `429 Too Many Requests` | Rate-limited or overloaded | `RATE_LIMITED` | May back off per server guidance and bounds |
| `500/502/503/504` | Vault server/gateway transient error | `VAULT_UNAVAILABLE` | Consider bounded backoff per operation type |
| Other statuses | Engine/plugin-specific contract | `UNEXPECTED_HTTP_STATUS` | Must understand endpoint first |

Never write a rule saying "400 is always a syntax error" for all engines. In KV v2, a **CAS mismatch** may appear as HTTP 400 and require the application to re-read the version and handle conflicts. For Transit/PKI endpoints, validation failures can also return 400 with completely different remedies.

### 401 and 403 Are Not Always Enough to Diagnose Tokens

A workload may use Kubernetes Auth or AppRole to obtain a token before making KV calls. When receiving 403, the cause could be:

1. Identity holds a token, yet lacks the `read` capability on the target path.
2. Token is no longer valid and Vault denies access.
3. Request targeted an unexpected namespace or mount.
4. Policy path differs from the actual API path, e.g., declaring `secret/app/db` instead of `secret/data/app/db` for KV v2.

Check the identity type, endpoint, and policies bound to the workload. Never fix this by granting `sudo` or `path "*"` to production tokens.

## 4. Crucial Exception: Reading a Non-Existent Key May Return `null`

Suppose logical key `app/db` does not exist in KV v1 mount `legacy`:

```java
VaultResponse response = vaultTemplate.read("legacy/app/db");

if (response == null) {
    // Resource not found according to the read method's semantics.
}
```

Several `VaultTemplate.read()` overloads/methods intentionally **treat HTTP 404 as not-found and return `null`** rather than throwing `VaultException`. With low-level `VaultClient`, HTTP 404 by default may still raise `VaultClientResponseException` unless custom status handling is configured. Both APIs do not necessarily share identical 404 behavior.

This leads to three rules:

- **`null` is not an exception.** Always check the return value before calling `getData()`.
- **404 does not always mean the key does not exist yet.** A wrong mount/endpoint can also produce 404. Interpret as `NOT_FOUND` only after verifying path and contract.
- **Empty data is not "not found".** An existing `VaultResponse` missing `data` or required fields is a business structure/schema error, and must not be silently turned into "no secret".

Specifically, KV v2 uses `secret/data/app/db` to read contents while key metadata lives at `secret/metadata/app/db`. If the latest version is soft-deleted, data may be unreadable even though metadata and older versions still exist. Do not infer "permanently deleted" from a single `read()` returning `null`.

## 5. Java Code: Mapping Errors to Business Exceptions (Spring Vault 4.1+)

The example below uses Java 17+, Spring Vault 4.1+'s `VaultClientResponseException` API, and a **KV v1** mount named `legacy` to keep data handling concise. The `VaultTemplate` bean is configured with HTTPS, TLS, and workload authentication. The code explicitly separates **missing secret**, **invalid secret schema**, **HTTP errors**, and **other Vault errors**.

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.VaultException;
import org.springframework.vault.client.VaultClientResponseException;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class DatabaseSecretGateway {

    private final VaultTemplate vaultTemplate;

    public DatabaseSecretGateway(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public DbCredentials loadRequiredCredentials() {
        try {
            VaultResponse response =
                    vaultTemplate.read("legacy/app/db");

            if (response == null) {
                throw new VaultDomainException(
                        FailureKind.NOT_FOUND,
                        "Database secret does not exist");
            }

            Map<String, Object> data = response.getData();
            if (data == null) {
                throw new VaultDomainException(
                        FailureKind.INVALID_SECRET,
                        "Database secret missing data");
            }

            String username = requiredString(data, "username");
            String password = requiredString(data, "password");
            return new DbCredentials(username, password);

        } catch (VaultClientResponseException ex) {
            // HTTP error when endpoint returns 4xx/5xx status.
            throw fromHttpStatus(ex.getStatusCode().value());

        } catch (VaultException ex) {
            // Do not assume every VaultException carries an HTTP status.
            throw new VaultDomainException(
                    FailureKind.VAULT_CLIENT_FAILURE,
                    "Unable to complete request to Vault");
        }
    }

    private static String requiredString(
            Map<String, Object> data, String field) {

        Object value = data.get(field);
        if (!(value instanceof String text) || text.isBlank()) {
            throw new VaultDomainException(
                    FailureKind.INVALID_SECRET,
                    "Database secret has invalid field: " + field);
        }
        return text;
    }

    private static VaultDomainException fromHttpStatus(int status) {
        FailureKind kind = switch (status) {
            case 400, 422 -> FailureKind.INVALID_REQUEST;
            case 401 -> FailureKind.AUTHENTICATION_FAILED;
            case 403 -> FailureKind.ACCESS_DENIED;
            case 404 -> FailureKind.NOT_FOUND;
            case 405 -> FailureKind.METHOD_NOT_ALLOWED;
            case 409 -> FailureKind.CONFLICT;
            case 429 -> FailureKind.RATE_LIMITED;
            case 500, 502, 503, 504 -> FailureKind.VAULT_UNAVAILABLE;
            default -> FailureKind.UNEXPECTED_HTTP_STATUS;
        };

        // Use status code only; avoid embedding raw body in message.
        return new VaultDomainException(
                kind, "Vault HTTP request failed (status=" + status + ")");
    }

    public enum FailureKind {
        NOT_FOUND,
        INVALID_SECRET,
        INVALID_REQUEST,
        AUTHENTICATION_FAILED,
        ACCESS_DENIED,
        METHOD_NOT_ALLOWED,
        CONFLICT,
        RATE_LIMITED,
        VAULT_UNAVAILABLE,
        UNEXPECTED_HTTP_STATUS,
        VAULT_CLIENT_FAILURE
    }

    public static final class VaultDomainException
            extends RuntimeException {

        private final FailureKind kind;

        public VaultDomainException(
                FailureKind kind, String safeMessage) {
            super(safeMessage);
            this.kind = kind;
        }

        public FailureKind kind() {
            return kind;
        }
    }

    public record DbCredentials(
            String username, String password) {

        @Override
        public String toString() {
            return "DbCredentials[REDACTED]";
        }
    }
}
```

**Intentional limitation of the example:** When catching a `VaultException` without an HTTP status, the code returns `VAULT_CLIENT_FAILURE` rather than **guessing that Vault is returning 503**. Production layers can refine classification based on verified causes (I/O, authentication session, JSON conversion), but must never scan `ex.getMessage()` substrings to guess status codes.

**Never log `ex` or `response` verbatim in the example.** Raw exception messages may contain paths, server details, or error bodies. A well-operated system should maintain sanitized internal logs, appropriate correlation IDs, and dedicated retention policies; external business error codes must never include tokens, passwords, or raw Vault error JSON.

### Why Don't Application Exceptions Extend `VaultException` Directly?

Business layers typically want a **stable contract** such as `ACCESS_DENIED`, `NOT_FOUND`, and `VAULT_UNAVAILABLE`, decoupled from exception changes between Spring Vault 3.x and 4.1+. Translating at the adapter boundary ensures:

- REST controllers and other services handle one consistent error enum.
- Library internals and sensitive HTTP bodies never leak into external APIs.
- It is clear which error groups can be retried and which require configuration fixes.
- Behavior remains intact when upgrading the Spring Vault dependency.

However, never turn every exception into `NOT_FOUND` or `null`. Business exceptions must retain real meaning; unknown categories should be recorded separately in monitoring.

## 6. Spring Vault 3.x Compatibility and Extracting Status from Causes

If your dependency does not include `VaultClientResponseException`, **do not copy the 4.1+ snippet verbatim**. In versions using `RestTemplate`, catch `VaultException` and walk the cause chain **if** a Spring HTTP exception is preserved as a cause.

Technical example for **Spring Framework 6+**:

```java
import org.springframework.vault.VaultException;
import org.springframework.web.client.HttpStatusCodeException;

public static Integer findHttpStatus(VaultException error) {
    Throwable current = error;

    // Limit traversal depth to avoid unbounded cause-chain walking.
    for (int depth = 0; current != null && depth < 16; depth++) {
        if (current instanceof HttpStatusCodeException http) {
            return http.getStatusCode().value();
        }
        Throwable next = current.getCause();
        if (next == current) {
            break;
        }
        current = next;
    }
    return null; // HTTP status could not be determined.
}
```

In older Spring Framework lines, the status-reading API differed (for example, `getRawStatusCode()` existed previously). **Always test against your actual version** and classify only when status evidence exists. When causes were replaced or the exception did not originate from an HTTP response, `findHttpStatus(...)` may return `null`; never fabricate a status code.

`VaultResponses.buildException(...)` is a library utility usually already invoked by `VaultTemplate` during the request flow. Do not catch a `VaultException` and **call `buildException()` a second time** without a matching `HttpStatusCodeException`; doing so adds no extra error detail.

### Raw Client APIs Do Not Necessarily Match `VaultTemplate`

If a developer calls `RestClient` or `RestTemplate` directly, 4xx/5xx errors are usually represented as Spring HTTP classes like `HttpClientErrorException` or `HttpServerErrorException`. Calling `VaultClient` normalizes them into Spring Vault exceptions. Calling `VaultTemplate` adds endpoint-specific and 404 handling on top.

Therefore, when writing tests, clarify **which call point is under test**:

- Testing `VaultTemplate.read()` with a missing key should not automatically expect an exception.
- Testing a low-level `VaultClient` GET may expect `VaultClientResponseException` on 404.
- Testing a plain HTTP client may expect `HttpClientErrorException.NotFound`.
- If a custom `onStatus(...)` handler is configured, error mapping may differ from defaults.

## 7. HTTP Errors and Transport Errors Are Two Distinct Groups

An HTTP error means **an HTTP response arrived** whose status can be evaluated. However, when DNS fails, TCP cannot connect, TLS handshake fails, or a timeout occurs before reading a response, **no status code exists**.

```mermaid
flowchart TD
    A["Call Vault endpoint"] --> B{"HTTP response received?"}
    B -->|"Yes"| C{"Status?"}
    C -->|"2xx"| D["Receive data / response per contract"]
    C -->|"404 handled by read"| E["May return null"]
    C -->|"4xx"| F["HTTP client/Vault exception"]
    C -->|"5xx"| G["HTTP client/Vault exception"]
    B -->|"No"| H["I/O, DNS, TLS, timeout exception"]
    F --> I["Classify bad request / auth / ACL / conflict"]
    G --> J["Consider bounded retries"]
    H --> K["Do not assign fake status; inspect connectivity"]
```

In production code:

1. Set connect/read timeouts appropriate for the workload.
2. Distinguish errors with an HTTP response status from errors without a response.
3. Never rely on `message.contains("403")` or `message.contains("timeout")` to classify exceptions.
4. Limit retries and sanitize logs.
5. If an error follows a request with side effects (`write()` KV v2, Transit/PKI, dynamic credential issuance), **a timeout does not prove the operation was not processed**; use CAS, reconciliation, or endpoint-supported idempotency.

A GET reading a static key is generally safer to retry than a POST issuing new credentials or a PKI certificate. Never apply one retry policy to every method.

## 8. Permissions, Workload Authentication, and Status 403

Suppose `legacy` is a KV v1 mount and `secret` is KV v2. HCL policies to read exactly one secret:

```hcl
# KV v1
path "legacy/app/db" {
  capabilities = ["read"]
}

# KV v2
path "secret/data/app/db" {
  capabilities = ["read"]
}
```

A workload token with `read` permission **does not implicitly have** `write`, `delete`, or `list` permissions. When Java code switches from `read()` to `write()`, the policy must reflect the endpoint's required capabilities.

| Java Call | Actual API Path | Corresponding Capability |
|---|---|---|
| `read("legacy/app/db")` | `legacy/app/db` | `read` |
| `read("secret/data/app/db")` | `secret/data/app/db` | `read` |
| `write("secret/data/app/db", body)` | `secret/data/app/db` | `create` or `update` depending on state/engine |
| `list("secret/metadata/app")` | `secret/metadata/app` | `list` |
| `delete("secret/data/app/db")` | `secret/data/app/db` | `delete` |

When using Kubernetes Auth or AppRole, the session manager handles tokens according to configuration. An **authentication failure** can occur before sending the KV request (for example, login endpoint failure) or on the KV request because the token is no longer valid. These two places produce different logs/audits and potentially different exceptions. When classifying 401/403, inspect the login stage, token lifecycle, and policy path.

Never attach real tokens to exceptions, client-facing HTTP responses, or metric labels. Token TTL differs from dynamic secret lease TTL; KV read failures cannot be diagnosed from a secret's `lease_duration`.

## 9. Retries, Fallbacks, and Incident Handling by Error Type

A practical decision table:

| Verified Error Type | Auto-Retry? | Priority Action |
|---|---|---|
| Bad JSON/path, HTTP 400/405 | No | Fix contract/request |
| CAS mismatch | Do not retry same version | Re-read current version and resolve conflict |
| 401/403 | Do not retry identical token indefinitely | Fix login/token/policy |
| 404 on optional key | No immediate retry needed | Return `Optional.empty()` per contract |
| 404 on required key | Do not stay silent | Report missing configuration; block startup if needed |
| 429 | Conditional | Bounded backoff respecting server hints if provided |
| 5xx | Conditional | Bounded retry/circuit breaker; consider idempotency |
| Network/TLS/timeout loss | Conditional | Check connectivity, TLS, and post-operation state |
| Secret exists, required field missing | No | Fix secret/schema; fail closed |
| JSON mapping exception | Do not retry blindly | Check DTO/converter and payload contract |

**Fallbacks are valid only when designed intentionally.** For example, an optional feature may disable itself when an optional secret does not exist, yet you must never fall back to a default username/password because a 403 exception was caught and converted to `null`. For critical database configurations, the safe behavior is usually **failing explicitly or halting startup** when valid credentials cannot be obtained.

A sound operational strategy includes:

- Timeouts on Vault calls, retry caps, and exponential backoff.
- Circuit breakers or concurrency limits during Vault outages.
- Token refresh strictly through the session manager and auth config rather than infinitely re-logging in on 403.
- Monitoring error counts by **category** (`access_denied`, `bad_request`, `unavailable`, `not_found`).
- Separating client-facing errors from internal diagnostics; alerting on sudden spikes in 403/5xx errors.

## 10. Testing Error Mappings

Use an isolated test Vault/container with no real secrets. Prepare a test KV v1 mount `legacy` and two distinct identities: one with `read` permission and one without permission to read the key.

```bash
# Run only on a test Vault; skip if mount already exists.
vault secrets enable -path=legacy -version=1 kv

# Dummy data, not production credentials.
vault kv put -mount=legacy app/db \
  username=demo_user password=demo-only

# Verify with an authorized test token.
vault kv get -mount=legacy app/db
```

Never place tokens in command lines visible in logs or shell history. Configuring identities/policies and testing denied access should use a separate workflow in test Vault; never grant admin privileges to a workload just to simplify tests.

### Recommended Test Matrix

| Scenario | Expectation |
|---|---|
| `read("legacy/app/db")` with proper permission | Returns data; schema passes validation |
| Key missing on valid path | `read()` may return `null`; adapter classifies `NOT_FOUND` |
| Response present, missing `password` | `INVALID_SECRET`, not `NOT_FOUND` |
| Token lacks `read` on path | HTTP 403 or matching permission exception; never converted to `null` |
| Expired token or login failure | Distinguishes auth/session failure from policy path error |
| Wrong KV v2 API path | May produce 400/404; do not assume every 404 is a missing secret |
| KV v2 POST missing `data` body | HTTP 400; invalid-request category |
| KV v2 write with stale CAS | Receives write-condition error; does not retry unchanged |
| Simulated HTTP 5xx error | Adapter assigns `VAULT_UNAVAILABLE` when real status exists |
| Simulated network/timeout loss | Does not assign fake status; does not swallow exception |
| Client version 3.x/4.1+ | Tests matching exception/cause-chain types for the active version |
| Logs and metrics | Contain no tokens, passwords, raw error JSON, or secret bodies |

**Unit tests** can verify `fromHttpStatus(403)` returns `ACCESS_DENIED`, `fromHttpStatus(503)` returns `VAULT_UNAVAILABLE`, and schema validation handles `null`/empty data. However, unit tests cannot prove the HTTP client actually translates 403 into `VaultClientResponseException`. **Integration tests** need a real test Vault and the exact Spring Vault dependency version to verify mapping, auth/session, ACLs, 404, and transport errors.

For HTTP error bodies containing `errors`, inspect details only in controlled test environments; never dump raw error bodies into production logs for debugging. If you customized `onStatus` or an error handler, add tests for the custom mapping to avoid relying on default behavior.

## 11. Common Pitfalls

**"403 errors return a `VaultResponse` with `data.errors`."** Normally Spring HTTP/Vault clients convert 4xx/5xx into exceptions. Do not inspect `VaultResponse` data to handle permission errors.

**"Every 404 throws an exception."** Some `VaultTemplate.read()` methods map 404 to `null`. Other `VaultClient`/HTTP client methods may behave differently; check the exact method.

**"Every `VaultException` has status 503 or 403."** No. Besides HTTP errors, there are session, mapping, I/O, and no-HTTP-response failures.

**"You can catch `VaultClientResponseException` in any Spring Vault version."** This class was introduced in 4.1; older versions require a compatible adapter instead of importing a non-existent class.

**"On the same endpoint, 400 always has the same cause."** KV v2 CAS mismatches, malformed JSON, and other validation conditions can all surface as 400. To handle specifically, check the contract rather than guessing from status alone.

**"Retrying any exception is safe."** If the server already processed a POST/DELETE before timing out, retrying can cause new side effects. Account for CAS, leases, certificate issuance, and idempotency.

**"Logging `ex.getMessage()` gives everything you need safely."** Messages or response bodies may contain internal details. Separate safe operational error codes from sensitive diagnostic details.

**"HTTP 403 means you should grant `sudo`."** No. Fix the policy path, capability, workload identity, and namespace. Follow least privilege.

## Self-Check Questions

1. How do `VaultException` and `VaultClientResponseException` differ, and why does Spring Vault version matter?
2. When can a `VaultTemplate.read()` call return `null` instead of throwing an exception for 404?
3. Why must 403 never be treated as "key does not exist" or trigger default credentials?
4. Can you assign an HTTP status to a timeout or TLS handshake failure? Why or why not?
5. If a KV v2 `write()` receives HTTP 400 due to a CAS mismatch, will retrying with the same version solve it?
6. What is the difference between `VaultTemplate`, `VaultClient`, and `RestClient` when translating HTTP errors?
7. Which error groups should the adapter layer classify before deciding on retries, fallbacks, or external errors?
8. Which tests prove ACLs and exception mapping truly work, rather than merely proving a mock was wired?

**Reference Hints:** HTTP 4xx/5xx are typically converted into exceptions by the HTTP client and Spring Vault, with `VaultException` as the general base; Spring Vault 4.1+ adds `VaultClientResponseException` for inspecting HTTP status. Some `read()` calls convert 404 to `null`. Network/TLS errors do not necessarily have a status. Classify by endpoint method and contract, protect logs, manage tokens/policies separately, and test against a real Vault to build resilient Java applications.

## References

- [Spring Vault Reference — Vault Client Access](https://docs.spring.io/spring-vault/reference/vault/vault-client.html): `RestClient`, `VaultClient`, `VaultTemplate`, and error-handling mechanisms.
- [Spring Vault API — VaultClientResponseException](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/VaultClientResponseException.html): exception hierarchy and HTTP status APIs (4.1+).
- [Spring Vault API — VaultResponses](https://docs.spring.io/spring-vault/docs/current/api/org/springframework/vault/client/VaultResponses.html): utility building `VaultException` from `HttpStatusCodeException` in versions using that mechanism.

When implementing, consult API docs matching **the exact versions of Spring Vault, Spring Framework, and Vault server you run**; do not apply 4.1 signatures or behaviors verbatim to a 3.x project.
