# VaultOperations and the Synchronous Access Contract

In Spring Vault, Java applications often need to read secrets, write sensitive configuration, or invoke services such as Transit and PKI without manually assembling HashiCorp Vault URLs, authentication headers, and JSON payloads. **`VaultOperations` is the central interface for synchronous operations**, while **`VaultTemplate` is a common implementation** of that interface. This separation lets business code depend on an access contract rather than directly on an HTTP client.

This lesson belongs to the **Client Architecture** section of Spring Vault. After completing it, you can:

- Explain the roles of `VaultOperations`, `VaultTemplate`, `SessionManager`, and the Vault API in a single call.
- Choose between low-level operations (`read`, `write`, `list`, `delete`) or specialized APIs for KV, Transit, and PKI.
- Distinguish valid return values, not-found cases, access-denied errors, and infrastructure failures.
- Design a testable secret-access boundary while understanding the cost and limits of **blocking** calls.

## 1. Where does VaultOperations sit in the architecture?

`VaultOperations` resides in the `org.springframework.vault.core` package. It is an **operations contract**, not a token, a network connection, or a secret store. A `VaultOperations` instance provides general-purpose methods and entry points to specialized Vault API groups.

`VaultTemplate` implements that contract. When the application calls a method, the template coordinates the Vault endpoint, the session token provider, and the HTTP client to send the corresponding request to Vault. Execution permissions are still determined by **policies on the Vault server**; having a method in Java does not mean the token is authorized to call it.

```mermaid
flowchart LR
    A["Application Service / Repository"] -->|"calls sync API"| I["VaultOperations (interface)"]
    I -. "implements" .-> T["VaultTemplate"]
    T --> S["SessionManager / ClientAuthentication"]
    T --> H["HTTP client + VaultEndpoint"]
    S -->|"provides token"| T
    H -->|"HTTPS + X-Vault-Token"| V["HashiCorp Vault"]
    V --> P["Auth / Policy / Secrets Engine"]
```

Each component has distinct responsibilities:

| Component | Role | What it does **not** guarantee on its own |
|---|---|---|
| `VaultOperations` | Defines how to call Vault and access operation groups | Does not define TLS configuration, token TTL, or policies |
| `VaultTemplate` | Implements synchronous operations, sends requests, and maps responses/errors | Does not grant additional permissions to the token |
| `VaultEndpoint` | Specifies the Vault scheme, host, and port | Does not prove that Vault is available |
| `ClientAuthentication` | Authenticates to obtain a token (e.g., static token, AppRole, Kubernetes depending on configuration) | Does not automatically renew every token |
| `SessionManager` | Supplies session tokens for requests; token storage/renewal depends on the implementation and configuration | Does not manage every dynamic secret lease by default |
| Vault server | Validates tokens, evaluates policies, and processes secret engines | Does not guarantee that consecutive client operations form a transaction |

**Design rule:** business services should declare a dependency on `VaultOperations` (or a custom domain interface built on top of it). Only the infrastructure configuration layer needs to know about `VaultTemplate`.

## 2. What does the “synchronous access contract” mean?

A synchronous call has three characteristics:

1. **Executes on the calling thread.** The method returns control only after the HTTP request finishes or fails/times out; network wait time blocks that thread.
2. **Returns direct data types.** For example, `VaultResponse`, `List<String>`, or `void`, rather than reactive `Mono`/`Flux` types.
3. **Errors surface at the call site.** HTTP response errors, authentication failures, or connection issues typically propagate through Spring Vault/Spring HTTP client runtime exceptions; calling code must distinguish them from a “secret not found” result.

Typical processing flow:

```mermaid
sequenceDiagram
    autonumber
    participant App as PaymentSecretRepository
    participant Ops as VaultTemplate / KV operations
    participant Auth as SessionManager
    participant Vault as Vault HTTP API
    App->>Ops: get("payments/db")
    Ops->>Auth: getSessionToken()
    Auth-->>Ops: valid token per session config
    Ops->>Vault: GET /v1/secret/data/payments/db
    Note over Ops,Vault: HTTPS + X-Vault-Token header
    Vault-->>Ops: HTTP status + JSON
    Ops-->>App: mapped data, null, or exception
```

“Synchronous” does **not** imply that data is cached, that operations are atomic across multiple requests, or that Vault provides transactions for a `read → modify → write` sequence. Each call has its own success/failure boundary. If the application handles thousands of concurrent requests, you must account for blocked threads, connection limits, and Vault latency. When asynchronous non-blocking I/O is needed, Spring Vault provides a separate API such as `ReactiveVaultOperations`/`ReactiveVaultTemplate`, which follows a different invocation model.

## 3. Contract of the core operations

The low-level methods of `VaultOperations` operate on **Vault API paths** (not filesystem paths). Paths must match the mounted secrets engine and engine version.

| Operation | Meaning | Result to handle |
|---|---|---|
| `read(path)` | Reads data at an API path | Usually returns `VaultResponse`; may return `null` when the resource does not exist |
| `write(path, body)` | Sends a write payload or invokes an endpoint requiring a body | Returns `VaultResponse` if the endpoint returns a body; `null` can represent a successful write with no response body |
| `delete(path)` | Sends a delete request to a path | Returns `void` when the request completes; actual deletion semantics depend on the engine/endpoint |
| `list(path)` | Lists keys under a path if supported by the endpoint and policy | List of key names, or `null` when there is no matching result |
| `opsForKeyValue(mount, backend)` | Obtains KV operations for a mount and KV v1/v2 | Returns a `VaultKeyValueOperations` to handle KV paths and data structures |
| `opsForTransit()`, `opsForPki()`, and other operation groups | Accesses secret-engine-specific APIs | Dedicated contracts for encryption, certificates, or other Vault features |

**Note on `null`:** “no body” after a write command does not mean the write failed; conversely, `null` on a read should be interpreted by the application as missing data if permitted by the API being called. Do not use `null` as a catch-all representation for `403`, timeouts, or an unavailable Vault server. Those errors must follow the error-handling path.

### KV v1 and KV v2 paths are different

Suppose a KV v2 secrets engine is mounted at `secret/` and you want to retrieve the logical key `payments/db`:

| Access approach | Example | What to know |
|---|---|---|
| Low-level API | `read("secret/data/payments/db")` | You must know the KV v2 `data/` prefix and nested response structure yourself |
| High-level KV API | `opsForKeyValue("secret", KV_2).get("payments/db")` | The library handles KV v2 routing and returns secret data according to the KV contract |
| Low-level KV v2 listing | API under `secret/metadata/...` | `list` permissions and metadata paths differ from data `read` permissions |

With KV v1, endpoints do not have the `data/` and `metadata/` prefixes used by KV v2. Therefore, confusing `KV_1`/`KV_2` or manually concatenating paths often causes `404` even when the secret exists in Vault.

A low-level KV v2 response has the following conceptual structure (ancillary fields omitted):

```json
{
  "data": {
    "data": {
      "username": "payments_reader",
      "password": "<secret>"
    },
    "metadata": {
      "version": 3
    }
  }
}
```

The outer `data` object is the Vault HTTP API envelope; the inner `data` object contains the key/value pairs written by the user. Using `VaultKeyValueOperations` avoids manually unwrapping these two JSON layers in common cases.

## 4. Initializing VaultTemplate and programming to the interface

The following Java example demonstrates **Vault running locally** with a token supplied via an environment variable; use unencrypted HTTP only for loopback labs. In real environments, configure an HTTPS endpoint, verify the server certificate, and choose a workload-appropriate authentication method rather than distributing static tokens in source code.

```java
import java.util.Objects;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTemplate;

public final class VaultClientFactory {
    public static VaultOperations localClient() {
        String token = Objects.requireNonNull(
            System.getenv("VAULT_TOKEN"), "VAULT_TOKEN must be set for the lab"
        );
        VaultEndpoint endpoint = VaultEndpoint.create("127.0.0.1", 8200);
        ClientAuthentication auth = new TokenAuthentication(token);
        return new VaultTemplate(endpoint, auth);
    }
}
```

To use it in a Spring application, register that instance as a bean and inject it via the `VaultOperations` type. If the project uses Spring Cloud Vault auto-configuration, use the system-configured client bean rather than creating another client with a separate token.

The next example restricts Vault access to a repository class. It returns only the information needed by business logic and **distinguishes a missing key from a request failure**:

```java
import java.util.Optional;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponseSupport;

public final class PaymentSecretRepository {
    private final VaultKeyValueOperations kv;

    public PaymentSecretRepository(VaultOperations operations) {
        this.kv = operations.opsForKeyValue("secret", KeyValueBackend.KV_2);
    }

    public Optional<DbCredentials> findDbCredentials() {
        VaultResponseSupport<DbCredentials> response =
            kv.get("payments/db", DbCredentials.class);

        return response == null
            ? Optional.empty()
            : Optional.ofNullable(response.getData());
    }

    public static final class DbCredentials {
        private String username;
        private String password;

        public DbCredentials() { }

        public String getUsername() { return username; }
        public void setUsername(String username) { this.username = username; }
        public String getPassword() { return password; }
        public void setPassword(String password) { this.password = password; }
    }
}
```

In this example:

- `secret` is the **mount path**, while `payments/db` is the **logical secret path**, without `data/`.
- `DbCredentials` must have a structure that maps cleanly to the data stored in Vault; for example, a JavaBean with a no-arg constructor and getters/setters.
- `Optional.empty()` represents only the case where the API returns missing data; `403`, TLS errors, and timeouts are not swallowed.
- Never log `password`, the entire `VaultResponse`, or tokens; limit how long credentials remain in memory according to actual needs.

To write KV v2 data, use `kv.put("payments/db", payload)` with an appropriate payload. When updating by version and needing to prevent two clients from overwriting each other, look at `VaultVersionedKeyValueOperations` and KV v2 check-and-set (CAS); a plain read-then-write sequence does not provide concurrency control on its own.

## 5. Permissions, authentication sessions, and secret lifecycles

The security flow should be viewed as three separate lifecycles:

**Workload authentication → session token → request.** The workload proves its identity through a configured mechanism (such as Kubernetes or AppRole); `SessionManager` provides the token for the template to attach to requests. Vault then verifies the token and policies for each API path.

**Expired or revoked tokens.** If the client uses a static `TokenAuthentication`, automatic token renewal cannot be assumed. When a workload needs a long-lived session, choose and configure a session manager that supports the corresponding lifecycle, controlling TTL/renewability and how tokens are re-acquired after authentication expires.

**Dynamic secrets with leases.** A read call may return credentials accompanied by a lease ID and validity duration. A standalone `VaultOperations.read(...)` does not turn those credentials into an auto-renewing resource. To register tracking, renew, or revoke leases, use the appropriate Spring Vault lease-management mechanism (such as `SecretLeaseContainer`) along with a plan to rotate credentials at the consumption site.

Example minimal policy for a workload that only needs to read a single secret on KV v2:

```hcl
path "secret/data/payments/db" {
  capabilities = ["read"]
}
```

This policy does not grant `list`, `create`, `update`, or read access to other secrets. If the application needs to browse keys, `list` permissions must be evaluated separately for the KV v2 **metadata** path. Do not grant broad permissions just to avoid a `403`; first inspect the actual path the client is sending.

## 6. Result and error handling contract

Result handling must distinguish between **business state** and **Vault access failures**. A typical strategy:

| Situation | Interpretation | Recommended behavior |
|---|---|---|
| `get(...)` returns `null` | Secret does not exist or requested version has no data | Return `Optional.empty()` or report that required configuration is missing |
| Read succeeds, required field missing | Secret exists but has the wrong schema | Report a configuration error; do not supply default passwords or values |
| `403 Forbidden` | Token lacks required capability, is invalid, or was denied | Check policies, mount, workload identity, and token lifecycle |
| `404 Not Found` | Path/engine/version does not exist or request targeted the wrong endpoint | Check KV v1/v2, mount path, and logical path; note that high-level APIs may map this to `null` |
| `429`, `5xx`, timeout, or connection loss | Vault is rate-limiting/transiently failing or network issues occurred | Bound wait time, apply bounded retries, and observe the root cause |
| `put` sent but client timed out | Unknown whether the server completed the write | Re-read/trace state; do not blindly retry commands with side effects |

Avoid writing logic like `catch (Exception e) { return Optional.empty(); }` around Vault operations: it turns security or infrastructure failures into “secret not configured”. Instead, preserve the original error for the appropriate handling layer; when logging, record only safe details such as the operation, allowed mount/path, status code, request ID if available, latency, and correlation ID. Secret data, token values, and payloads must be excluded from logs and traces.

### Timeouts, retries, and idempotency

`VaultOperations` is an operations interface, **not a complete resiliency policy**. Configure connect/read timeouts on the HTTP client used by `VaultTemplate`, set concurrency limits based on Vault capacity, and design fallbacks suitable for sensitive data.

- **Reading secrets** can usually be retried briefly with exponential backoff and jitter on transient errors, while bounding the total wait time of the business request.
- **Writing KV** may be retried under certain conditions if idempotent semantics are verified, whereas issuing tokens, generating PKI certificates, issuing dynamic credentials, or calling cryptographic operations with side effects require separate evaluation.
- For **timeouts after sending a request**, the client may not know whether the server executed it. Do not rely on a method throwing an exception to conclude that the operation did not occur.
- If Vault is unavailable, the application must have a clear policy: reject the business flow requiring the secret, or use validly cached secrets under specific TTL and security requirements. Never hardcode default secrets in source code.

## 7. Testing the contract at three layers

**Unit testing:** pass a fake or mock `VaultOperations` into the repository, stubbing `VaultKeyValueOperations.get(...)` to return data, return `null`, and throw exceptions. Verify that the repository preserves the boundary between not-found and access errors. You do not need a running Vault instance to verify DTO mapping.

**Integration testing:** run a dedicated Vault instance for tests, create a KV v2 mount, policies, and short-TTL credentials. Test sequentially: reading an existing secret; reading a missing secret; KV v2 versions; a `read`-only token being rejected on `put`; misconfigured mount path; expired token. Tests must clean up data and never commit real secrets to the repository.

**Operational behavior testing:** induce timeouts, connection errors, or `5xx` responses in the client or a test proxy. Observe retry counts, total latency, and log output. Verify that `password` values and `X-Vault-Token` do not appear in logs, traces, or user-facing error messages.

## 8. Short practice exercise

Assume a dev/test Vault instance already has KV v2 mounted at `secret` with data at `payments/db`. Perform the following steps:

1. Create a `VaultOperations` client from test configuration, pass it into `PaymentSecretRepository`, and call `findDbCredentials()`. Verify the returned data has the expected type and requires no manual handling of the JSON `data.data` wrapper.
2. Read `payments/unknown` and confirm the repository returns `Optional.empty()` (when the API returns `null`).
3. Try calling `put` with a read-only token. Verify Vault rejects the request; the repository must not turn the error into “secret not found”.
4. Temporarily switch `KV_2` to `KV_1` in the test environment, observe the error or missing-data result, and explain why the API paths differ.
5. Record latency and errors when the Vault endpoint is unreachable; inspect timeouts and logs, and confirm the application does not leak secret values.

**Self-check:** Why can a token read `secret/data/payments/db` without necessarily being able to list `secret/metadata/payments`? Why is `null` from `read` different from `403`? Why does a single successful `read` not mean dynamic credentials will renew automatically? If you can answer these three questions, you have mastered the core of the Spring Vault synchronous access contract.
