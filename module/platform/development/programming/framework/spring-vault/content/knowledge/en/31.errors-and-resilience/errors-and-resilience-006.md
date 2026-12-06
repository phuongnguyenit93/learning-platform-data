# Network Errors, Timeouts, and Indeterminate Outcomes

**Chapter:** Errors and Resilience  
**Module:** SPRING_VAULT

## 1. A Timeout Does Not Answer "Did Vault Finish?"

A Java service using **Spring Vault** to access **HashiCorp Vault** commonly performs critical requests: reading KV secrets, acquiring dynamic database passwords, creating tokens, encrypting via Transit, issuing PKI certificates, renewing leases, or unwrapping a response-wrapping token. When the network is healthy, the application sends a request via `VaultTemplate` / `VaultOperations`, receives the response, and updates business state. However, a request with no response **does not mean Vault failed to execute the operation**.

For example, a service calls `VaultOperations.read("database/creds/reporting-readonly")` to acquire dynamic database credentials. Vault generates a username/password and issues a lease. Just as Vault sends the response, a proxy drops the connection or Java hits a **read timeout**. The application sees only an I/O error. If it automatically resends the request, Vault may **generate another credential**; the first credential still exists with its own lease, yet the application never learned its value.

This situation is called an **indeterminate outcome** (*ambiguous/unknown outcome*): the client lacks sufficient evidence to conclude whether the request succeeded or failed on the server.

This lesson explains how to reason about network failures and timeout timing, classify safe retries by **Vault endpoint semantics**, handle errors in Spring Vault, configure timeouts, reconcile outcomes, manage tokens/leases, and write integration tests. It falls within the SPRING_VAULT scope: Java applications connecting to Vault via workload identities and ACLs, using KV, Transit encryption, PKI, and other engines.

**Learning objectives:**

1. Distinguish errors before sending a request, errors mid-flight, and lost responses after server execution.
2. Explain why HTTP `GET` vs. `POST` is **insufficient** to decide retry safety in Vault.
3. Define distinct retry policies for KV v1/v2, database credentials, Transit, PKI, tokens, leases, and response wrapping.
4. Implement `UNKNOWN_RESULT` handling in Spring Vault, avoiding false "write failed" reporting.
5. Configure appropriate timeouts, backoff, deadlines, observability, and fault-injection tests.

## 2. How Far Did the Request Get Before Failing?

A call through Spring Vault can traverse these components:

```mermaid
sequenceDiagram
    participant J as Java/Spring Vault
    participant P as Proxy/LB/Network
    participant V as Vault server
    participant B as Secrets engine/backend

    J->>P: HTTP request + Vault token
    P->>V: Forward request
    V->>B: Execute operation
    B-->>V: Succeeds, creates value / updates state
    V-->>P: HTTP response
    Note over P,J: Connection drops or read timeout
    P--xJ: Response never reaches application
    Note over J: Client sees only an I/O error, no result data
```

There are three failure phases to distinguish:

| Phase | Examples | What the Client Can Conclude |
| --- | --- | --- |
| **Before sending request** | DNS failure, TCP connect failure, TLS handshake rejected before HTTP send | If verified conclusively that **no request was sent**, this specific attempt did not reach Vault |
| **During send or processing** | Socket reset while uploading body, proxy closes connection, network partition, deadline reached | Unknown whether the server received the full body and processed it |
| **After Vault processed, before client received result** | Vault saved new KV version/issued cert, response lost or client read timeout | **May have succeeded in Vault even though the client reports an error** |

Exceptions like `ResourceAccessException`, `SocketTimeoutException`, or "connection reset" usually **carry no reliable proof of where the request broke**. Never infer from an exception class name that the server definitely did not process the request.

Similarly, receiving a `5xx` HTTP response is still insufficient to prove the operation had no side effects: the error may originate from Vault, a load balancer, a proxy, or a backend after partial work occurred. You must know the endpoint contract and where the error originated.

### Three Business Outcome States to Use

- **`CONFIRMED_SUCCESS`:** a valid response or reliable reconciliation evidence proves the outcome was accepted.
- **`CONFIRMED_FAILURE`:** evidence shows the request was not sent/could not execute, or the server returned an error guaranteed by the endpoint contract to have no side effects.
- **`UNKNOWN_RESULT`:** the request may have executed, but evidence is insufficient; must investigate/reconcile before retrying or finalizing business decisions.

Never collapse `UNKNOWN_RESULT` into `FAILURE` and display "Vault wrote nothing". That easily causes duplicate records, leaked credentials, untracked tokens, or issued certificates with lost private keys.

## 3. Different Timeouts Are Not Equivalent

| Timeout | What It Measures | When Exceeded |
| --- | --- | --- |
| **Connection timeout** | Establishing TCP connection to Vault/proxy | Request may not have been sent yet, but check whether lower layers retried |
| **TLS handshake timeout** | TLS negotiation and certificate verification | If HTTP request was not sent yet, endpoint did not process it; distinguish from cert/trust errors |
| **Read/response timeout** | Waiting for data on an established connection | Vault-side execution **may already have occurred** |
| **Pool-acquisition timeout** | Waiting for an available connection from the HTTP pool | If no connection was acquired to send the request, that call caused no side effect |
| **Application deadline** | Total budget of a business operation, including all retries and reconciliation | Exceeding deadline stops the client but does not cancel work already executed in Vault |
| **Token TTL / lease TTL** | Lifetime of Vault-issued credentials or leases | Not a network timeout; can expire even when the initial request succeeded |

**A read timeout is not a transaction rollback.** When Java stops waiting for a response, Vault may already have finished the operation. `Future.cancel()`, closing the HTTP socket, or cancelling a Reactor subscription does not undo a sent token creation, PKI cert issuance, or lease revocation.

A common timeout chain:

```text
Connect timeout:           2 seconds
Read timeout:              8 seconds
Backoff between attempts:  0.15-0.5 seconds
Total business deadline:   12 seconds
```

These numbers are illustrative. If you set **three attempts, each with an 8-second read timeout**, total wait can exceed 24 seconds plus connect and backoff time, breaching the caller API's SLO. Choose retry counts only after budgeting **total time** across every layer (Spring Vault client, reverse proxy, service mesh, load balancer, worker).

## 4. Never Use HTTP Method as the Sole Retry Rule

HTTP specifications classify idempotent methods, yet **specific Vault endpoint semantics** determine what side effects a repeat call produces. A request can use `GET` and still create **a brand-new secret** on every call.

| Endpoint / Operation Group | Behavior When Called | What Retrying After Network Error Can Cause? | Default Strategy |
| --- | --- | --- | --- |
| `GET secret/data/apps/orders` (KV v2) | Reads current version | Usually mutates no data; result can change if another writer updates | Bounded retry with backoff on transient errors |
| `POST secret/data/apps/orders` (KV v2) | Creates a new version | Duplicate versions or overwriting newer state without CAS | Do not blindly retry; use CAS and reconcile version |
| `GET database/creds/reporting-readonly` | **Generates new dynamic credentials** | Spawns multiple usernames/passwords and leases | `UNKNOWN_RESULT` after timeout; control issuance |
| `POST transit/encrypt/payments` | Encrypts plaintext, returns ciphertext | Can produce different ciphertext for the same plaintext; first response lost | Retry only if app accepts fresh ciphertext; do not assume stable ciphertext |
| `POST transit/decrypt/payments` | Decrypts ciphertext | Typically mutates no business data; still depends on token/context | Bounded retry allowed on transient errors with valid permissions |
| `POST pki/issue/web-server` | Generates private key, signs cert/serial | First cert issued while private key/serial lost; issues extra cert | No automatic retry; reconcile issuance/audit |
| `POST pki/sign/web-server` | Signs CSR | Can issue an additional certificate for the same CSR | Check issuance and serial before deciding again |
| `POST auth/token/create` | Creates client token | May leave an untracked new token on the server | No blind retry; investigate and revoke if traceable |
| `POST auth/approle/login` | Logs in / obtains token | May create a new token and consume limited-use SecretIDs | Follow auth/session mechanism; avoid unbounded resends |
| `POST sys/wrapping/unwrap` | **Consumes single-use wrapping token** | First attempt may have succeeded; retry fails as invalid token; secret unrecoverable | No blind retry; restart distribution workflow |
| `POST sys/wrapping/rewrap` | Invalidates old token, creates new wrap token | Old token invalidated while new token lost | Treat outcome as ambiguous; do not auto-repeat |
| `POST sys/leases/renew` / `revoke` | Renews / revokes lease | Lease state may have changed despite lost response | Inspect lease ID and status per authorized permissions |
| `POST pki/revoke` | Revokes cert by serial | Operation may have executed; retry may return "already revoked" | Reconcile serial/CRL per contract and operator |

**Decision rule:** permit automatic retries only when the action is verified **safe to repeat at the business level**, or protected by **genuine conditional/idempotency mechanisms** preventing duplicate effects. Short timeouts or the GET method **do not** create that safety.

## 5. Specific Vault Scenarios

### 5.1. Reading KV v1/v2: Retryable, Yet Still Requires Data Validation

Reading a KV secret is generally a repeatable query within a bounded budget. For KV v2, Spring Vault's `VaultKeyValueOperations` or `VaultVersionedKeyValueOperations` handles path formatting—for instance, logical path `apps/orders` under mount `secret`.

```java
import java.util.Map;

import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

public Map<String, Object> readKv2(VaultOperations vault) {
    VaultKeyValueOperations kv =
        vault.opsForKeyValue("secret", KeyValueBackend.KV_2);

    VaultResponse response = kv.get("apps/orders");
    if (response == null) {
        throw new IllegalStateException(
            "Required KV secret is unavailable");
    }

    return response.getRequiredData();
}
```

`kv.get("apps/orders")` maps to an API path like `GET secret/data/apps/orders`. If one read times out, the retry may receive a **newer version** written concurrently by another process. Thus, "retry succeeded" **does not** guarantee you read the same snapshot as the first attempt. When the application needs a specific version, use `VaultVersionedKeyValueOperations`.

`404`/`null` from a missing secret should be handled according to application logic; do not retry infinitely hoping a value appears. A `403` from policy is an auth/ACL or session issue and must not be masked as "empty secret".

### 5.2. Writing KV v2: CAS Protects Concurrency and Limits Side Effects

KV v2 provides **Check-And-Set**. In the HTTP API, the body can carry `options.cas`:

```http
POST /v1/secret/data/apps/orders
Content-Type: application/json
X-Vault-Token: <WORKLOAD_TOKEN>

{
  "options": { "cas": 7 },
  "data": {
    "db_endpoint": "db-2.internal.example"
  }
}
```

`cas=7` requires the current version to equal 7 before accepting the write. If no record exists yet, `cas=0` creates only when the key does not exist; mount policies can also mandate CAS on all writes.

In Spring Vault, use the versioned abstraction:

```java
import java.util.Map;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultVersionedKeyValueOperations;
import org.springframework.vault.support.Versioned;

public Versioned.Metadata updateWithCas(
        VaultOperations vault, Map<String, Object> next) {

    VaultVersionedKeyValueOperations kv =
        vault.opsForVersionedKeyValue("secret");

    Versioned<Map<String, Object>> before = kv.get("apps/orders");
    if (before == null) {
        throw new IllegalStateException(
            "Cannot update: KV key does not exist");
    }

    return kv.put(
        "apps/orders",
        Versioned.create(next, before.getVersion()));
}
```

**Meaning under network failures:** suppose the first CAS write succeeded, yet the response was lost. Resending the **same old CAS version** will be rejected by Vault because the version incremented. This prevents a simple resend from creating **two versions** absent administrative version edits. However, **a CAS mismatch does not prove this client's first attempt succeeded**: another writer may have updated the key. To confirm, read the current version/data and **reconcile business data or a safe operation marker**.

If processing events with an `operationId`, consider storing that marker alongside the payload under an accepted schema; however, **adding an idempotency key to JSON does not make Vault deduplicate requests automatically**. You still need validation logic, conditional writes (CAS), and race-condition handling across writers.

### 5.3. Database Credentials: GET Can Create a New Lease

`GET /v1/database/creds/reporting-readonly` can issue a brand-new dynamic username/password with `lease_id` and `lease_duration`. Every new request is **another credential issuance**, despite the HTTP method being GET.

Suppose the first call was processed by Vault, yet the client never received `lease_id`. Without the lease ID, the application generally **cannot identify which credential was just created** simply by calling the issuance endpoint again; retrying can create yet another credential. Recovery may require an operator checking audit logs/lease state, cleaning up unused credentials, or re-issuing under limits and monitoring. Never run broad prefix revocations to "clean up just in case" in shared environments.

Once the application does receive a lease ID, renewal/revocation must follow its lifecycle; Spring Vault offers `SecretLeaseContainer` and lease-management components, whereas **a raw `vault.read(...)` call alone does not ensure a DB pool rotates passwords when TTL expires**.

### 5.4. PKI: Risk of Issued Certificate with Lost Private Key

`VaultPkiOperations.issueCertificate("web-server", request)` can cause Vault to generate a private key and issue an X.509 certificate. If the response is lost, the application has no private key for TLS, yet the certificate may already have been issued. Uninvestigated retries can issue extra certificates/serials.

With `signCertificateRequest(...)`, the private key stays on the client so it is not lost if Vault's response drops, though re-signing can still issue a **new certificate** for the same CSR. Inspecting issuer/serial/issuance metadata or audits must respect operator permissions and PKI version. An already-issued certificate is not automatically cancelled just because Java hit a read timeout. Revoke by serial given proper evidence and permissions; never guess serials.

### 5.5. Transit: Retries Do Not Always Mutate State, Yet Output Varies

`VaultTransitOperations.encrypt(...)` can return different ciphertexts for the exact same byte sequence due to nonces/IVs in authenticated encryption. If a response is lost and we re-encrypt, we get a new ciphertext that decrypts to the same plaintext, yet is **not byte-for-byte identical to the lost ciphertext**.

This is usually acceptable **when** the application has not stored the first ciphertext or used it as a correlation ID. If business flows tie ciphertext to event IDs, transaction IDs, or downstream systems, preserve business-layer idempotency to avoid emitting two distinct events. For `decrypt`, retries usually create no new secrets, though you still must bound resources and verify derived-key `context` and `transit/decrypt/...` permissions.

### 5.6. Wrapping and Token Lifecycles: Avoid Double Consumption

Response wrapping uses a short-lived token that can be **unwrapped once**. After Vault processes `sys/wrapping/unwrap`, the wrapping token is no longer valid. If the client hits a read timeout immediately afterward, calling unwrap again will not retrieve the original secret. `lookup` inspects metadata without consuming, yet a post-failure lookup cannot recreate an already-unwrapped payload.

Similarly, `rewrap` creates a new token and invalidates the old one; a lost response means the application may not know the new token. On token login, a lost response can leave an orphaned client token unknown to the application. When such failures happen, restart secret distribution through official channels, check audits, and revoke/rotate the inner credential if exposure is suspected.

## 6. Reading Errors in Spring Vault: HTTP Responses vs. Transport Errors

`VaultOperations` exposes methods like `read`, `write`, `delete`, and `doWithSession`; `VaultTemplate` is its primary implementation. Per Spring Vault APIs, `doWithSession` callbacks can throw `VaultException` on error HTTP statuses and `RestClientException` from the REST layer. Exact exceptions also depend on Spring Vault, Spring Framework, and HTTP client versions.

| Error Group | Observed Examples | Interpretation |
| --- | --- | --- |
| **Authentication/authorization** | 403, expired token, missing ACL | Verify identity, policy, `SessionManager`, namespace, and mount; never retry with a root token |
| **Invalid request** | 400, bad role/TTL/format, CAS mismatch | Fix request or reconcile state; repeating unchanged usually fails |
| **Resource not found** | 404 or `VaultResponse == null` depending on method | Do not confuse with timeout; verify engine path/version |
| **Server/proxy HTTP error** | 429, 5xx, standby/transient upstream | Check endpoint type and response meaning before retrying |
| **I/O / transport** | `ResourceAccessException`, socket reset, SSL error, read timeout | May not know whether operation executed; do not assume failure |
| **Invalid response schema** | JSON deserialization failure, missing `data`, `wrap_info` | Response arrived but unusable; operation may have caused side effects |
| **Local cancellation/deadline** | Thread interrupted, caller timeout | Client stopped waiting; does not prove Vault aborted execution |

**Inspect the full exception cause chain**, not just the outermost class name. For instance, `VaultException` can represent an auth failure response from Vault; `ResourceAccessException` usually indicates I/O, though libraries/HTTP proxies can wrap other errors. Never treat every `VaultException` as "retryable", and never assume every `RestClientException` is a network error.

### 6.1. Preserve Error Semantics When an HTTP Status Is Present

Suppose a credential provider receives 403 because its policy only grants `read` on KV while it calls `database/creds/...`. Retrying three times will not conjure new permissions; it increases load and hides misconfiguration. For a 400 from a CAS mismatch, the application must read the new state and resolve conflicts rather than overwriting without CAS.

For transient statuses like 429/503, consider retries on **safe requests**. For requests issuing tokens or certificates, the HTTP status alone may not guarantee zero side effects; reconcile per contract and audit capabilities.

### 6.2. Never Expose Raw Exceptions or Requests on Public APIs

External errors should carry only safe codes and business statuses, for example:

```json
{
  "code": "VAULT_RESULT_UNKNOWN",
  "message": "Credential issuance outcome could not be determined",
  "correlationId": "op-9d5a"
}
```

`correlationId` is an application-generated ID—**not a Vault token, lease ID, wrapping token, or secret**. Never return `X-Vault-Token`, response bodies, passwords, `private_key`, Transit plaintext, or full exception messages if they contain sensitive URLs, paths, or credentials.

## 7. Safe Retry Policy: Grouping by Business Semantics

A retry policy should declare at least:

- **Endpoint group:** `READ_ONLY`, `CONDITIONAL_WRITE`, `ISSUE_CREDENTIAL`, `ONE_TIME_CONSUMPTION`, `ADMIN_MUTATION`, etc.
- **Retryable error types:** identified transport errors, HTTP 429/503, transient Vault errors; no default retries on 400/403.
- **Attempt cap and total budget:** e.g., at most 3 attempts, hard ceiling 5–12 seconds depending on SLO.
- **Backoff + jitter:** space out attempts so all instances do not retry in unison.
- **Reconciliation hook:** after a write timeout, require a verification path (KV version/CAS, lease ID, serial, request metadata).
- **Terminal behavior:** return `UNKNOWN_RESULT` if unverified, emit an operational event, and hand off to recovery workflows.

```mermaid
flowchart TD
    A["Vault call failed"] --> B{"Evidence operation<br/>completed?"}
    B -->|"Yes"| C["Confirm outcome<br/>do not resend"]
    B -->|"No"| D{"Endpoint safe<br/>to retry?"}
    D -->|"Yes"| E{"Budget left and<br/>error is transient?"}
    E -->|"Yes"| F["Bounded retry<br/>backoff + jitter"]
    F --> A
    E -->|"No"| G["Return availability/timeout error<br/>in business terms"]
    D -->|"No"| H{"Accurate state<br/>reconciliation available?"}
    H -->|"Yes"| I["Lookup, compare version/<br/>serial/lease/audit"]
    I --> J{"Confirmed success<br/>or failure?"}
    J -->|"Yes"| C
    J -->|"No"| K["UNKNOWN_RESULT<br/>coordinate recovery"]
    H -->|"No"| K
```

**Do not wrap every `VaultOperations.write` indiscriminately with Spring Retry/Resilience4j.** Retry libraries are great for time limits, backoff, jitter, and metrics, yet **they do not know which Vault endpoints have side effects**. Classify at the business adapter before applying retries.

### 7.1. Java Example: Bounded Retry for KV v2 Reads

The snippet uses Java 17 and the Spring Vault synchronous API; it retries only one I/O error category on a **KV read** request. It is an illustrative example, not a general-purpose retry framework.

```java
import java.util.Map;
import java.util.concurrent.ThreadLocalRandom;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;
import org.springframework.web.client.ResourceAccessException;

@Service
public class ResilientKvReader {

    private final VaultKeyValueOperations kv;

    public ResilientKvReader(VaultOperations vault) {
        this.kv = vault.opsForKeyValue("secret", KeyValueBackend.KV_2);
    }

    public Map<String, Object> getOrdersConfig() {
        final int maxAttempts = 3;

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try {
                VaultResponse response = kv.get("apps/orders");

                // Do not treat a missing secret as a network error to retry.
                if (response == null) {
                    throw new IllegalStateException(
                        "Required KV config does not exist");
                }

                return response.getRequiredData();
            } catch (ResourceAccessException transportError) {
                if (attempt == maxAttempts) {
                    throw new IllegalStateException(
                        "KV read temporarily unavailable",
                        transportError);
                }

                long pauseMillis = 120L * attempt
                    + ThreadLocalRandom.current().nextLong(80);

                try {
                    Thread.sleep(pauseMillis);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(
                        "KV read interrupted", interrupted);
                }
            }
        }

        throw new IllegalStateException("No result from KV reader");
    }
}
```

Key points:

- The code retries **only** KV v2 reads, never `database/creds`, PKI, token creation, or wrapping unwrap.
- `ResourceAccessException` is one common I/O error type. If another HTTP client/library wraps exceptions differently, inspect the cause chain and add classifiers tested against your project's versions.
- `response == null` is the "missing secret" branch—do not retry until something magically appears.
- 120–440 ms is an **illustrative backoff**; real systems must enforce an overall deadline, observe total latency, and bound concurrency. `Thread.sleep` fits only simple synchronous adapters; in reactive APIs, use non-blocking retries.
- Never automatically retry every `VaultException` or 403/400 in this block.

### 7.2. Java Example: KV Write with Indeterminate Outcome State

A write request may succeed in Vault even when Java sees a network error. Example adapter that intentionally **does not repeat the write call**:

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultVersionedKeyValueOperations;
import org.springframework.vault.support.Versioned;
import org.springframework.web.client.ResourceAccessException;

@Service
public class GuardedKvWriter {

    private final VaultVersionedKeyValueOperations kv;

    public GuardedKvWriter(VaultOperations vault) {
        this.kv = vault.opsForVersionedKeyValue("secret");
    }

    public Versioned.Metadata updateOnce(
            String logicalPath,
            Map<String, Object> newData,
            Versioned.Version expectedVersion) {

        // logicalPath must come from an allowlist/trusted configuration.
        // Never let HTTP callers specify arbitrary Vault API paths.
        try {
            return kv.put(
                logicalPath,
                Versioned.create(newData, expectedVersion));
        } catch (ResourceAccessException transportError) {
            // Must not assume Vault rolled back the request.
            throw new VaultResultUnknownException(
                "KV update outcome is unknown; reconcile by version",
                transportError);
        }
    }

    public static class VaultResultUnknownException
            extends RuntimeException {
        public VaultResultUnknownException(
                String message, Throwable cause) {
            super(message, cause);
        }
    }
}
```

In real systems, transport exceptions may be wrapped at another layer, so error mapping must reflect actual request/response behavior. Avoid mapping every `kv.put` failure to `UNKNOWN_RESULT`: a confirmed CAS error is not the same as a dropped connection. When a response is lost after a write, **re-read using credentials with appropriate read-only scope**, inspect the current version, and check data/operation markers. CAS guards write concurrency, yet does not prove who wrote the latest version.

For operations lacking an exact readback endpoint, enter a "reconciling" business state, an investigation queue, or a controlled compensation workflow. Never add "force delete" or bulk resource revocation just to resolve timeouts.

## 8. Timeout Configuration in Spring Cloud Vault and Plain Spring Vault

For applications using **Spring Cloud Vault**, the documentation supports `spring.cloud.vault.connection-timeout` and `spring.cloud.vault.read-timeout` (in **milliseconds**). Example:

```yaml
spring:
  cloud:
    vault:
      uri: https://vault.internal.example:8200
      connection-timeout: 3000
      read-timeout: 8000
      fail-fast: true
  config:
    import: vault://
```

This is an **illustrative Spring Cloud Vault configuration**, not an optimal timeout set for every system. `fail-fast` helps when an app must not start without critical secrets; it does not turn a timeout into a failure guaranteed to have zero side effects. `spring.config.import: vault://` relates to loading config into Spring; if you are not using Spring Cloud Vault Config Data, do not copy that key mechanically.

With **plain Spring Vault** (manually instantiating `VaultTemplate`/`RestTemplate`), configure timeouts on the HTTP client/request factory backing `RestOperations`, alongside TLS trust, connection pooling, and the session manager. Exact builder APIs and injection depend on Spring Vault/Spring Framework versions. Do not set a Spring Cloud Vault property and assume it configures custom `VaultTemplate` beans built manually by the application.

### Designing an Overall Time Budget

Example synchronous API with a 10-second budget:

```text
Caller SLO:                 10,000 ms
Service time budget:         8,000 ms
HTTP connect timeout:        1,000 ms
HTTP read timeout:           3,000 ms / attempt
Retry:                       at most 2 attempts for static KV read
Backoff + jitter:            at most 300 ms
Reserve margin:              processing, safe logging, response serialization
```

This is solely a calculation exercise. Since connect, TLS handshake, queueing, and server/proxy overhead add up, enforce deadlines at the orchestration layer rather than relying solely on individual socket timeouts. Raising read timeouts can reduce false timeouts, yet if Vault is genuinely slow or a backend hangs, excessive timeouts tie up threads/connections too long.

**Never disable TLS validation to "fix timeouts"**. TLS trust/hostname errors are security/configuration failures that must be fixed via root CA, server certificates, DNS, and network paths. Treat errors as retryable network issues only after confirming they are not certificate failures.

## 9. When Can Outcomes Be Reconciled?

Depending on the endpoint, either the system can reconcile automatically or an operator is needed:

| Timed-Out Operation | Reconcilable Artifacts | Limitations to Remember |
| --- | --- | --- |
| KV v2 write | Read current version and value/operation marker | Another writer may have updated further; matching values do not prove same request |
| KV v2 CAS write | Inspect expected CAS version, current version, and audit | CAS mismatch does not confirm which writer succeeded |
| Database dynamic creds | Lease ID if response was ever recorded; audit log/lease inventory controlled by operator | Without lease ID and password, you cannot "re-read the newly issued credential" via GET |
| PKI issue/sign | Serial/issuer/issuance record, audit, stored cert if any | A lost private key from an `issue` response may be unrecoverable |
| AppRole SecretID | Accessor/metadata if received by the app; audit/role state | Cannot list/recover a lost plaintext SecretID |
| Token create/login | Token accessor/audit if available, auth timestamps | A lost token value may be unrecoverable; revoke if accurately identified |
| Wrapping unwrap | Lookup wrapping token state, audit log | Expired/consumed tokens cannot recover unwrapped content |
| Lease renew/revoke | `sys/leases/lookup` with lease ID and proper permissions | Command may have run; remaining TTL shifts over time |
| Transit encrypt | Ciphertext stored in app/downstream, correlation event | Vault does not store app ciphertexts to "re-fetch a lost encryption" |

### 9.1. Reconciling Without Leaking Secrets

Never place plaintext, passwords, private keys, Vault tokens, or wrapping tokens into logs to "match" requests. Use an **application-generated** request correlation ID, workload identity, operation type, allowlisted mount/path, timestamp, HTTP status/error category, and version/serial/lease ID **only when security policy permits**. Vault audit logs aid investigation, yet clients are not guaranteed to receive a Vault request ID when responses drop. Many audit fields are HMAC'd or protected; finding the exact record requires operator collaboration.

An application log correlation ID **does not act as a Vault idempotency key**. To truly prevent duplicate operations, you need an endpoint contract supporting preconditions (like CAS) or a stateful business orchestrator.

### 9.2. Do Not Treat "Readback Matches Data" as Absolute Proof

Suppose two writers both write `{"mode":"active"}` to KV v2. After a timeout, the client reads back `mode=active`. That **does not prove** this client's request wrote it; the other writer could have written the same payload. If business logic must verify a specific mutation, design markers, versions, and write permissions from the start, accounting for races and subsequent updates.

## 10. Circuit Breakers, Fallbacks, and Degraded Modes

When Vault is unavailable, systems must decide whether to **keep serving**, **reject**, or **degrade**. That decision depends on the secret type.

| Data / Action | Fallback Possible? | Conditions |
| --- | --- | --- |
| Cached static KV secret | Possibly, per policy, while still valid and caching is allowed | Must have TTL/cache policy, memory protection, and rotation/revocation detection |
| Dynamic database credentials | Only while lease is genuinely valid and accepted by backend | After lease expiry/revocation, stale credentials must not be treated as usable |
| Online Transit encrypt/decrypt | Never fabricate keys or fall back to static local keys | May queue work if security allows and plaintext exposure is controlled |
| PKI issue | Cannot self-issue certs "for Vault" without an authorized CA | Reject/wait or fail over to an explicitly authorized backup PKI |
| Response wrapping unwrap | No safe default substitute source | Never bypass wrapping validation or pull raw secrets from logs |
| Token refresh/login | Depends on auth/session mechanism and current token TTL | Never attach a root token as a "fallback" |

**Circuit breakers** prevent request floods to Vault during outages, but should be scoped by operation/tenant/workload. An open circuit breaker must never turn into "expired cached credentials are fine". For apps requiring secrets at startup, use fail-fast/conditional readiness; for apps needing a secret only for a secondary feature, degrade only that feature.

**Bulkheads / concurrency limits** prevent thousands of threads from piling up on Vault. When re-establishing connections, apply jitter to prevent synchronized retries. Enforce retry bounds across service, proxy, HTTP client, and job scheduler; if three layers each retry 3 times, a single logical call can multiply into many unintended requests.

## 11. Tokens and Leases: Network Errors Can Cascade

Suppose a 30-second network partition occurs:

1. Spring Vault's `SessionManager` fails to renew the login token before expiry.
2. The service still holds issued database credentials, yet leases may expire during the disconnect.
3. `VaultOperations.read` starts receiving 403 once the token expires, while the DB connection pool may keep using old credentials briefly.
4. Many instances try to re-login and request new credentials simultaneously as Vault recovers.
5. If every instance retries aggressively, Vault and the database backend suffer overload, prolonging the outage.

Mitigation approach:

- Separate **authentication failures** (invalid token) from **authorization failures** (missing ACL) and **network failures**. Do not use the same retry policy for all three.
- Let `ClientAuthentication`/`SessionManager` or Vault Agent/Proxy manage login tokens per your chosen architecture. Avoid adding a redundant independent renewal loop.
- Monitor **remaining TTL** and dynamic renewal of secrets/leases. Once a lease genuinely expires, rotate/reconnect or reject the dependent feature; never mask it with unbounded caching.
- On Vault recovery, stagger refreshes to avoid a "thundering herd", keeping total request rate within Vault/backend capacity.
- Never assume Vault rolled back a renew/revoke command just because the client timed out. Given a trusted lease ID, perform a lookup when authorized and supported by the contract.

For PKI certificates, `NotAfter` is independent of Vault tokens and network timeouts. When issuing a replacement certificate fails ambiguously, the application must never overwrite its active serving keypair/cert with unverified material. Keep the existing certificate **only while unexpired and allowed by policy**, alerting proactively before expiry.

## 12. Observability and Alerting: What to Measure for Timeout Analysis

Useful metrics by endpoint or operation group:

| Metric / Event | Meaning | Suggested Alert |
| --- | --- | --- |
| `vault_requests_total{operation,outcome}` | Counts of successes, confirmed failures, and unknown outcomes | Rising `UNKNOWN_RESULT` ratio |
| `vault_request_duration_seconds` | Latency distribution per operation group | P95/P99 approaching read timeout |
| `vault_retry_attempts_total` | Actual retry counts | Sudden spike or budget exhaustion |
| `vault_timeouts_total{phase}` | Connect/read/caller-deadline timeouts where classifiable | Systematic rise across instances |
| `vault_auth_refresh_failures_total` | Login/token renewal failures | Token nearing expiry without re-login |
| `vault_lease_seconds_remaining` | Remaining TTL of active dynamic credentials | Below rotation threshold |
| `vault_pki_certificate_seconds_until_expiry` | Remaining lifetime of active serving certs | Renewal threshold reached |
| `vault_unknown_operations_pending` | Operations awaiting reconciliation | Growing backlog or long-lived pending items |

These metric names are **illustrative schema proposals**, not default Vault or Spring Vault metric names.

When collecting traces:

- Record **operation name and outcome**, short correlation ID, safe exception class, latency, attempt count, and token/lease expiry buckets.
- Never allow `VaultResponse`, request bodies, tokens, private keys, DB passwords, or Transit plaintext in logs or trace attributes.
- Log mount/path only if allowlisted and free of sensitive tenant identifiers.
- Distinguish clearly between "Vault returned 403" and "network read timeout" so operational issues are not confused with permission errors.
- Correlate application logs, proxy/service-mesh logs, Vault audit logs, and backend metrics over time windows; clock skew affects correlation.

**SLO tip:** measure latency and availability separately for **KV reads** and **PKI issuance**. Mixing all operations together allows slower certificate issuance to mask issues on fast endpoints. Beyond HTTP success, measure "successfully applied in the application" (config updated, certificate loaded, DB connected).

## 13. Testing Network Failures and Indeterminate Outcomes

You cannot prove a retry policy is safe with a unit test whose mock always returns 500 before processing. You need **fault injection** at each stage of a request:

```mermaid
flowchart LR
    A["Java test client"] --> P["Fault-injection proxy"]
    P --> V["Vault dev/test"]
    V --> B["Test secrets engine"]
    P -.->|"Block request"| X["Before Vault receives"]
    P -.->|"Cut response"| Y["After Vault executes"]
    P -.->|"Latency"| Z["Read timeout"]
```

You can use a fault-injecting network proxy in test environments, a network emulator, or a controllable test server. With real Vault, run against a dedicated dev/test cluster with test-specific mounts, roles, and credentials—never against production Vault.

### 13.1. Suggested Test Matrix

| Scenario | What to Verify |
| --- | --- |
| DNS/connect fails before sending | Zero Vault side effects; read retry policy stays bounded |
| KV v2 GET loses first response | Bounded retry succeeds or fails by deadline; secrets never logged |
| KV v2 changes version between two attempts | Application uses appropriate version without assuming identical snapshot |
| KV v2 CAS write commits then response drops | No blind duplicate version; reads/reconciles instead of non-CAS write |
| CAS write overtaken by another writer | Handles conflict; does not declare success merely from a higher version |
| Database creds GET creates lease then response drops | Does not keep issuing credentials; reports `UNKNOWN_RESULT` with cleanup process |
| PKI issue creates cert then response drops | No auto-reissue; reconciles serial/issuer and private key delivery |
| Two Transit encrypt calls on same plaintext | Ciphertexts may differ yet decrypt to identical bytes |
| Response wrapping unwrap succeeds then response truncates | Token cannot be reused; restarts secret delivery workflow |
| Login token TTL expires mid-retry | Distinguishes auth/session renewal from network retry |
| TLS trust/hostname error | Classified as security config error; never disables TLS verification |
| 2s, 5s, 20s delays from Vault/backend | Overall deadline, backoff, circuit breaker, and readiness behave properly |
| Client loses response with HTTP 5xx from proxy | Does not conclude server rolled back |
| 50 instances retry concurrently after outage | Jitter/bulkhead limits traffic so backend does not overload |

### 13.2. Unit Test Sample for Never Blindly Retrying Writes

Rather than trivially verifying how many times a mock was called, tests should prove critical behavior: **a network error after a write translates into an unknown outcome with no second write request**.

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import java.net.SocketTimeoutException;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultVersionedKeyValueOperations;
import org.springframework.vault.support.Versioned;
import org.springframework.web.client.ResourceAccessException;

class GuardedKvWriterTest {

    @Test
    void transportFailureDoesNotBlindlyRepeatWrite() {
        VaultOperations vault = mock(VaultOperations.class);
        VaultVersionedKeyValueOperations kv =
            mock(VaultVersionedKeyValueOperations.class);

        when(vault.opsForVersionedKeyValue("secret")).thenReturn(kv);

        when(kv.put(eq("apps/orders"), any()))
            .thenThrow(new ResourceAccessException(
                "Read timed out", new SocketTimeoutException()));

        GuardedKvWriter writer = new GuardedKvWriter(vault);

        assertThrows(
            GuardedKvWriter.VaultResultUnknownException.class,
            () -> writer.updateOnce(
                "apps/orders",
                Map.of("mode", "active"),
                Versioned.Version.from(7)));

        verify(kv, times(1)).put(eq("apps/orders"), any());
        verifyNoMoreInteractions(kv);
    }
}
```

This snippet requires **JUnit 5** and **Mockito** in test dependencies. It verifies only the adapter's decision, **not** Vault's actual state after a dropped response. For real verification, integration tests must let Vault accept and execute the request, **cut the response channel**, and then read back the KV version or inspect generated leases/serials.

### 13.3. Test Data Setup and Cleanup

- Use a managed dev/test Vault with dedicated mounts for KV v2, test databases, test PKI, and test AppRole.
- Never use real customer data, production private keys, or root tokens to validate workload access; use tokens with scoped ACLs.
- When tests create dynamic credentials, leases, or certificates, record IDs/serials if returned; clean up cleanly by identity and **test** resources.
- For lost-response cases where no lease ID was returned, rely on dedicated test fixtures/audits; never run broad `revoke-prefix` on shared environments.
- Vault HTTP API differences across versions must be tested on the exact version the application runs in production. Fault-inject at the HTTP client, proxy/service mesh, and Vault backend since timeout points can differ.

## 14. Production Incident Response Workflow

When a network error occurs on a sensitive operation, applications and operators can follow this sequence:

1. **Identify operation and timestamp:** KV read, KV CAS write, database issue, Transit, PKI issue, unwrap, or token create.
2. **Record accurate failure state:** was there a confirmed HTTP response or only a transport error? If outcome is unknown, record `UNKNOWN_RESULT`.
3. **Halt unsafe retries:** block automatic resends of credential issuance, certificate issuance, or unwrap calls.
4. **Collect safe evidence:** correlation ID, permitted request path, workload identity, timestamp, retry count, Vault audit, and backend signals; never emit secrets.
5. **Reconcile where supported:** read KV version/CAS, lookup lease, inspect issuer/serial or wrapping state per permissions and API contract.
6. **Recover by secret type:** reissue new wrapped SecretID, issue controlled replacement credentials, rotate/revoke identified tokens/certs, or escalate to engineers when state remains unproven.
7. **Restore readiness and monitor:** confirm the application loaded valid values/certs/credentials rather than stopping at HTTP success.
8. **Post-incident refinement:** tune timeouts, retry policies, observability, and fault-injection tests to match the observed scenario.

When reconciliation cannot prove the outcome, **an indeterminate state is a valid outcome** in a distributed system. Provide a recovery orchestration flow with clear ownership instead of fabricating success or failure to close a ticket.

## 15. Common Misconceptions

| Statement | Accurate Understanding |
| --- | --- |
| "Read timeout means Vault never executed." | False; the operation may have committed, with only the response lost. |
| "GET is always safe to retry." | False; GET on database credentials can create new credentials and leases. |
| "Only POST has side effects." | False; read the secrets engine and endpoint contract. |
| "HTTP 5xx proves Vault rolled back." | False; the error may originate in a proxy/backend after partial execution. |
| "CAS mismatch means my previous write succeeded." | False; another writer may have created the newer version. |
| "Sending an arbitrary idempotency-key header is enough." | False; the server/API must explicitly support and enforce that idempotency key. |
| "Re-encrypting data produces the same ciphertext." | Usually false; Transit encryption can produce distinct ciphertexts for the same plaintext. |
| "A response-wrapping token can be unwrapped again after a network drop." | False; a successful unwrap consumes the token. |
| "Renewing the token means database passwords stay valid forever." | False; token TTL and dynamic secret lease TTL are separate lifecycles. |
| "Without logging secrets, errors cannot be debugged." | False; use correlation IDs, timestamps, operation metadata, and controlled Vault audits. |
| "When the circuit breaker opens, just use old cached credentials." | False if credentials expired, were revoked, or policy forbids stale caching. |
| "Retries in RestTemplate/Proxy don't count because the service already retries." | False; retries across layers add up or multiply request volume. |

## 16. Knowledge Self-Check

1. A client receives `SocketTimeoutException` after calling `pki/issue/web-server`. Can it conclude no certificate was issued? Why?
2. Why can retrying `GET database/creds/reporting-readonly` spawn extra resources?
3. Distinguish connection timeout, read timeout, and Vault lease TTL.
4. In KV v2, what does CAS prevent? Why is a CAS mismatch insufficient to confirm your own request succeeded?
5. Why can two `transit/encrypt` calls with the same plaintext yield different ciphertexts, and when is retrying still acceptable?
6. When `sys/wrapping/unwrap` hits a read timeout, why may calling it again fail to retrieve the secret?
7. Why should you not retry every `VaultException` with backoff?
8. Does `ResourceAccessException` prove the HTTP request never reached Vault?
9. Why can a "thundering herd" from multiple Spring Boot instances occur right after Vault recovers?
10. Which evidence and steps are needed to confirm a KV v2 write committed after a lost response?
11. Why is `spring.cloud.vault.read-timeout` not an overall deadline for a multi-attempt workflow?
12. If an application discovers a DB lease expired during a Vault outage, may it keep using the old credentials indefinitely?
13. Propose a retry matrix for KV read, PKI issue, token create, and unwrap, with rationale.

**Hints:** (1) No; response may drop after issuance; (2) each GET can issue new credentials/leases; (3) network phases vs. secret lifecycle; (4) guards against stale-version writes, though another writer may win; (5) nonces/IVs and business state; (6) single-use token already consumed; (7) includes 403/400 and non-transient errors; (8) no; (9) synchronized retries/re-logins across pods; (10) inspect version/data/markers and audit; (11) it only bounds waiting for a single request response; (12) no if credentials are no longer valid; (13) bounded retry for reads, reconcile for issuing and one-time-consumption operations.

## References

- [Spring Vault — VaultOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html): `read`, `write`, callbacks, nullable responses, and Spring Vault exceptions.
- [Spring Vault — VaultKeyValueOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultKeyValueOperations.html): reading/writing KV and distinguishing v1/v2 abstractions.
- [Spring Vault — VaultVersionedKeyValueOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultVersionedKeyValueOperations.html): versions, conditional puts, and CAS.
- [Spring Vault — Versioned API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/Versioned.html): `Versioned.create(...)`, `Versioned.Version`.
- [Spring Cloud Vault — Quick Start](https://docs.spring.io/spring-cloud-vault/reference/quickstart.html): `connection-timeout`, `read-timeout`, and Config Data integration.
- [HashiCorp Vault — KV v2 HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2): data structure and CAS.
- [HashiCorp Vault — Database secrets engine API](https://developer.hashicorp.com/vault/api-docs/secret/databases): issuing dynamic credentials and leases.
- [HashiCorp Vault — Lease, Renew, and Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease): TTLs and secret lifecycles.
- [HashiCorp Vault — System Leases API](https://developer.hashicorp.com/vault/api-docs/system/leases): lookup, renew, and revoke leases given an ID.
- [HashiCorp Vault — Transit HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/transit): encrypt/decrypt and ciphertexts.
- [HashiCorp Vault — PKI HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/pki): issuing/signing/revoking certificates and serials.
- [HashiCorp Vault — Response Wrapping](https://developer.hashicorp.com/vault/docs/concepts/response-wrapping): wrapping tokens, TTL, and single-use semantics.
