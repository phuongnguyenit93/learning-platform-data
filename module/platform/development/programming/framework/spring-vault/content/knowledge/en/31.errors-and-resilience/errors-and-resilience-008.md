# Risk of Issuing Extra Tokens or Dynamic Secrets When Retrying Write Requests

## Objectives and Context

In **Spring Vault**, a Java application can call HashiCorp Vault via `VaultTemplate` or the `VaultOperations` interface, authenticating by workload and constrained by Vault policies. Beyond reading KV secrets, applications perform operations that **issue new resources**: creating child Vault tokens, acquiring dynamic database credentials, issuing PKI certificates, or requesting credentials from cloud secrets engines. A single call can create a new object with its own **TTL, lease, cost, and access permissions**.

The danger lies in **retrying when the outcome is uncertain**. Suppose Vault successfully creates a token or database account, yet the HTTP response is lost in transit. The client sees only a timeout and resends the same request; Vault may issue a **second** token or credential set. Both remain active until they expire or are revoked under their respective lifecycles, while the application knows only the resource returned on the second attempt.

This lesson belongs to the **Errors and Resilience** chapter and focuses on **the risk of issuing extra tokens or dynamic secrets when retrying write requests**. After completing it, you will be able to:

1. Distinguish **at-most-once**, **at-least-once**, and **idempotency** requirements in Vault resource-issuing calls.
2. Recognize why `auth/token/create`, `database/creds/<role>`, and `pki/issue/<role>` can spawn extra resources when retried.
3. Separate "explicitly rejected" errors from errors where **it is unknown whether Vault processed the request**.
4. Design a Spring Vault application with stateful tracking, retry controls, lease/token tracking, and reconciliation when responses are lost.
5. Write integration tests simulating "Vault created the resource, yet the client never received the response", along with monitoring and least-privilege revocation.

## 1. The Same Request Does Not Guarantee the Same Result

**Idempotent** means sending the same operation multiple times has the same state effect as sending it once. With Vault, this depends on **the endpoint and secrets engine behavior**, and must never be inferred solely from Java method names like `read`/`write` or HTTP methods like `GET`/`POST`.

| Example Call | Typical HTTP Method | Can Create a New Resource Every Time? | Consequence of Retrying |
|---|---|---|---|
| `POST /v1/auth/token/create/<role>` | POST | **Yes**, each call can create a distinct child token | Multiplies privileged tokens, potentially creating untracked tokens |
| `GET /v1/database/creds/<role>` | GET | **Yes**, each call typically creates a new username/password and lease | Multiplies database accounts, leases, and unused active credentials |
| `POST /v1/pki/issue/<role>` | POST | **Yes**, typically issues a new leaf certificate and private key | Generates extra certificates, serials, and audit records; the first cert may be orphaned |
| `GET /v1/secret/data/<path>` (KV v2) | GET | Does not issue a dynamic secret; reads current KV version | Retrying reads normally creates no new credentials/tokens, though data may change between reads |
| `POST /v1/sys/leases/renew` | POST | Typically extends a **known lease**, not issuing new credentials | Requires the exact lease; still examine endpoint semantics and errors |
| `POST /v1/auth/token/renew-self` | POST | Extends the existing token when permitted | Does not create a new child token |

**Common pitfall:** although the title mentions "write requests", `GET database/creds/<role>` also has **an issuance side effect**. The Vault CLI runs `vault read database/creds/orders-ro` to create dynamic database credentials; "read" here is an API verb, **not reading back a static secret**. Classify by **effect**, not just HTTP method.

### Issuance Mechanisms and Lifecycles

Some resources carry a **lease**, including dynamic database credentials and other dynamic secrets; Vault returns `lease_id`, `lease_duration`, and `renewable`. When a lease expires, Vault attempts to revoke the corresponding resource—for example, deleting or disabling the database user depending on the plugin/configuration. If revocation fails, the external resource can outlive its intended lifetime; hence TTL never replaces monitoring.

**Service** tokens typically have a TTL, an accessor, and parent–child relationships. When a parent token is revoked, ordinary child tokens and their attached leases are also revoked; **orphan tokens** do not depend on a parent in that way. **Batch tokens** have different traits (no accessor, not manually renewable/revocable like service tokens), so never mechanically apply a service-token accessor workflow to every token type. In Spring Vault, `SessionManager` manages authentication sessions per configuration; having a service mint child tokens per request is a separate operation requiring careful thought.

**PKI certificates** are another resource-issuance case, yet not every leaf certificate is tied to a renewable lease; X.509 `NotAfter` validity remains independent of Vault token TTLs. Never copy database lease workflows blindly onto certificates.

## 2. The Dangerous Scenario: Success in Vault, Failure at Client

Consider an order service that needs a temporary database account for job `job-781`:

```mermaid
sequenceDiagram
    participant App as Java Application
    participant Vault as Vault Database Engine
    participant DB as Database
    App->>Vault: GET /database/creds/orders-ro (attempt 1)
    Vault->>DB: CREATE USER credentials-A
    DB-->>Vault: User A created
    Vault--xApp: Response lease-A lost / read timeout
    Note over App: Unknown whether user A was created
    App->>Vault: GET /database/creds/orders-ro (retry)
    Vault->>DB: CREATE USER credentials-B
    DB-->>Vault: User B created
    Vault-->>App: username B + lease-B
    Note over DB: Both A and B may now exist
```

In this scenario, the client holds only `credentials-B`. `credentials-A` can continue existing until its lease expires or is revoked, leaving an **untracked resource**. This illustrates an **at-least-once** effect caused by resending an issuance operation.

A similar sequence occurs with:

- `POST /auth/token/create/orders-worker`: two successes create two tokens, potentially two child tokens under the same parent; the first token may sit unused while holding active privileges.
- `POST /pki/issue/orders-server`: Vault may sign two leaf certificates with distinct serials; because the first response carrying the private key was lost, the issued certificate becomes an orphan from the application's perspective.
- `GET /aws/creds/<role>` or other dynamic engines: issues two credential sets in the external provider whenever the engine creates a new resource per call.

You cannot assert that **every timeout created a resource**, nor that **no resource was created**. The right behavior is to preserve uncertainty until evidence arrives.

### Which Stage Did the "Timeout" Occur In?

| Observed State | Likelihood Request Caused Side Effects | Initial Handling |
|---|---|---|
| Client validation fails before HTTP send | No Vault request sent | Fix input; no reason to reissue via network retry |
| Unable to connect before sending any bytes, with clear evidence | No request reached Vault from that attempt | Reconnecting may be considered per policy |
| Read timeout after request was sent | **Unknown**: Vault may have processed it | Mark `UNKNOWN`; do not auto-issue a second time |
| Connection reset / response body lost | **Unknown** | Record correlation ID/timestamp; reconcile |
| HTTP 403 due to missing endpoint permission | Vault normally denied access before executing | Fix auth/ACL; do not retry continuously |
| HTTP 400 due to invalid data, with clear rejection body | Request generally did not execute as asked | Fix payload/config; do not retry unchanged |
| HTTP 429/5xx or proxy timeout, without detailed confirmation | May have been/be processing depending on failure point | Treat conservatively as `UNKNOWN` unless proven not created |
| HTTP 2xx with fully validated body | Result of that issuance attempt received | Persist token/lease/serial and manage per lifecycle |

Do not lump `VaultException`, `RestClientException`, and `SocketTimeoutException` into a single "retry immediately" branch. Conclusions must rest on **where the failure occurred and what is proven**, never on exception names alone.

### Example: Two Identical Calls for a Token

An operator creates token role `orders-worker` and grants the token-issuing service only `update` on that exact path. Illustrative call:

```http
POST /v1/auth/token/create/orders-worker HTTP/1.1
X-Vault-Token: <authorized-issuer-token>
Content-Type: application/json

{"ttl":"20m"}
```

The token creation response has an `auth` section containing `client_token` and, for service tokens, typically `accessor`, `lease_duration`, and `renewable`:

```json
{
  "auth": {
    "client_token": "<REDACTED_TOKEN_A>",
    "accessor": "<REDACTED_ACCESSOR_A>",
    "lease_duration": 1200,
    "renewable": true,
    "token_type": "service"
  }
}
```

If response A is lost and the client calls the endpoint again, response B can contain a different `client_token` and `accessor`. Vault token creation **does not inherently provide a business idempotency key** ensuring the same token is returned on repeat requests. Avoid using privileged options to manually set token `id` via root permissions to simulate idempotency: that requires elevated privileges, increases security exposure, and is not a general workload pattern.

For child tokens in the same namespace, Vault may inherit policies from the parent token if none are specified; operators should constrain token roles/ACLs and **never grant token-issuing permissions to services that do not strictly need them**.

## 3. The Boundary Between Reasonable and Dangerous Retries

Before enabling retries in `RestTemplate`, HTTP clients, service meshes, gateways, or job orchestrators, group operations:

| Group | Examples | Strategy |
|---|---|---|
| Static read, no issuance | `GET secret/data/orders/config` (KV v2) | May retry transient errors after considering version consistency |
| Read that issues resources | `GET database/creds/orders-ro` | **Do not auto-retry when outcome is uncertain** |
| POST creating tokens/certificates | `POST auth/token/create/...`, `POST pki/issue/...` | Apply stateful issuance workflow and reconciliation |
| Renewing known resources | `POST sys/leases/renew`, `POST auth/token/renew-self` | Verify lease/token and actual TTL, classify errors before acting |
| Revoking known resources | `POST sys/leases/revoke`, `POST auth/token/revoke-accessor` | Verify exact ID/target, scope permissions, and log revocation events |

**Retries with exponential backoff and jitter only reduce load and contention; they do not create idempotency.** Two requests 100 ms or 30 seconds apart can still issue two credentials. Similarly, circuit breakers prevent hammering Vault during outages, yet cannot resolve a single request whose response was lost.

### Layers That Can Retry Unintentionally

1. **Java code:** `try/catch` loops, `@Retryable`, Spring Retry, Resilience4j Retry, or generic `retryOnException` wrappers.
2. **HTTP and proxies:** interceptors, client retries, service mesh/ingress, API gateways, load balancers, or proxies with retry policies.
3. **Messages/Jobs:** scheduler job re-runs, at-least-once queue redeliveries, user double-clicks on HTTP requests, or worker restarts.
4. **Automatic SDK/infrastructure behavior:** some components retry on specific connection conditions; inspect configurations and observe every layer.

Because retries can happen across **multiple layers**, simply removing `@Retryable` on a service is not enough. Operators must verify which layer governs retries toward resource-issuing endpoints and prevent multi-layer request multiplication.

## 4. Stateful Issuance Model: Preserving What Is Known

If a business event `job-781` may hold only **one active credential set**, the service needs a **stable business ID** and durable state storage. An HTTP client or queue may redeliver the same `requestId`; the application must recognize it as **the same business request**, even though Vault cannot natively treat that ID as a Vault "idempotency key".

| State | Meaning | Action When Receiving the Same ID Again |
|---|---|---|
| `NEW` | Not yet registered in the system | May claim issuance rights for this ID |
| `DISPATCHING` | Recorded intent to send an issuing call; may currently be calling Vault | **Do not issue in parallel**; treat as potentially already sent |
| `ACTIVE` | Safely received and persisted credential/token plus metadata | Return existing reference; never issue a second time |
| `UNKNOWN` | Sent or potentially sent, outcome unconfirmed | Reconcile/investigate; **do not auto-retry** |
| `FAILED_FINAL` | Proof that the operation was rejected before creating resources | Fix root cause or open a new workflow per policy |
| `REVOKED` / `EXPIRED` | Resource revoked or expired with proper reconciliation | Issue replacement only via explicit rotation workflow |

### Recommended Workflow

1. **Identify:** Generate or accept a unique `businessRequestId` that stays stable across HTTP retries, queue redeliveries, process restarts, and multiple instances.
2. **Atomic claim:** Persist a `DISPATCHING` record using a unique constraint/CAS in shared storage, **committed before calling Vault**. Only one worker wins issuance rights for that ID; other workers return status or wait for the result.
3. **Send at most one request** to the issuance endpoint for that execution attempt. Disable automatic HTTP retries on this endpoint or apply a dedicated policy that never resends on ambiguous outcomes.
4. **On confirmed response:** Validate required fields; persist secrets to secure storage and metadata (`lease_id`/`accessor`/`serial_number`) safely, then durably mark `ACTIVE` before handing off to consumers.
5. **On timeout / lost response / post-send failure:** Record `UNKNOWN` along with non-sensitive metadata such as business ID, timestamp, engine/role, and error type. Do not let a generic retry loop call Vault a second time.
6. **Reconcile and finalize:** Inspect recorded artifacts, audit evidence, and external systems, or wait/revoke per policy. Open a new issuance request only after accepting legacy-resource risk under explicit state-transition rules.

```mermaid
flowchart TD
    A["Receive businessRequestId"] --> B{"Record exists?"}
    B -->|ACTIVE| C["Reuse confirmed reference"]
    B -->|DISPATCHING / UNKNOWN| D["Return in-progress / needs reconciliation"]
    B -->|Not found| E["Claim ID and commit DISPATCHING"]
    E --> F["Call Vault once"]
    F --> G{"Reliable result received?"}
    G -->|Yes| H["Store secret safely + lease/accessor"]
    H --> I["Commit ACTIVE"]
    G -->|No| J["Record UNKNOWN"]
    J --> K["Audit/reconcile/controlled revocation"]
    K --> L["Reissue only by business decision"]
```

**An irreducible boundary:** The application database and Vault are two separate systems. No atomic transaction spans "Vault creates token/user" and "application saves metadata". If Vault succeeds and the app crashes before committing `ACTIVE`, the local record stays in `DISPATCHING`/`UNKNOWN`. A database unique key **prevents the application from accidentally double-issuing**, yet **cannot guarantee exactly-once on Vault** across network/process crashes.

If the system prioritizes **never double-issuing**, choose at-most-once dispatch with an `UNKNOWN` branch requiring manual reconciliation or waiting out TTL. That trades off **availability**, because a request that never reached Vault may also pause for reconciliation. If you prioritize "keep trying until it succeeds", you must accept duplicate-resource risk and design clear cleanup and caps.

### Why a Client-Side "Idempotency Key" Is Not Enough

Adding an `X-Idempotency-Key` header or `businessRequestId` field to a request does not force Vault to return the same token/secret. For the issuance endpoints considered here, **the API provides no business-ID idempotency contract**. To prevent duplicates, build **stateful orchestration** on the application side, or use endpoints where the provider explicitly guarantees such semantics; never assume Vault deduplicates silently.

Likewise, never infer same-resource identity from matching plaintexts or roles: two `database/creds/orders-ro` calls can yield different usernames; two token creations yield distinct tokens/accessors; two PKI issuances yield distinct serials.

## 5. Spring Vault Integration: Separating Issuance from Retries

### Single-Dispatch Adapter via `VaultOperations`

Assume operations enabled the **database secrets engine**, configured the database connection, and created dynamic role `orders-ro`. The workload holds a Vault policy granting only `read` on `database/creds/orders-ro`. Java 17+ example with Spring-injected `VaultOperations`:

```java
import java.util.Map;

import org.springframework.stereotype.Repository;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Repository
public final class VaultDatabaseCredentialIssuer {

    private static final String PATH = "database/creds/orders-ro";
    private final VaultOperations vault;

    public VaultDatabaseCredentialIssuer(VaultOperations vault) {
        this.vault = vault;
    }

    public IssuedDatabaseCredential issueOnce() {
        // Each GET call here can create a NEW user + lease.
        VaultResponse response = vault.read(PATH);

        if (response == null || response.getData() == null) {
            throw new IllegalStateException(
                "Dynamic credential response is missing");
        }

        Map<String, Object> data = response.getData();
        Object rawUser = data.get("username");
        Object rawPassword = data.get("password");
        String leaseId = response.getLeaseId();

        if (!(rawUser instanceof String user) || user.isBlank()
                || !(rawPassword instanceof String password)
                || password.isBlank()
                || leaseId == null || leaseId.isBlank()
                || response.getLeaseDuration() <= 0) {
            // Vault may have created the resource while response metadata is incomplete.
            // Callers must record UNKNOWN and reconcile; do not retry unchanged.
            throw new IllegalStateException("Dynamic credential metadata is invalid");
        }

        return new IssuedDatabaseCredential(
            user, password, leaseId,
            response.getLeaseDuration(), response.isRenewable());
    }

    public record IssuedDatabaseCredential(
            String username,
            String password,
            String leaseId,
            long leaseDurationSeconds,
            boolean renewable) {

        @Override
        public String toString() {
            return "IssuedDatabaseCredential[REDACTED]";
        }
    }
}
```

This is a **single-issuance adapter**, **with no `@Retryable`**. The `password` sits in a `String` as returned by Vault's Java representation; minimize its memory lifetime, never serialize the record to JSON or log it, and use an appropriate secure store when persistence is needed. Overriding `toString()` only reduces accidental log leaks—it **does not replace** data-export, heap-dump, trace, or serialization controls. In production systems, pass restricted internal DTOs instead of spreading credentials across unnecessary layers.

`VaultOperations.read(PATH)` returns a `VaultResponse` containing credential data and metadata (`getLeaseId()`, `getLeaseDuration()`, `isRenewable()`). That metadata belongs to the **dynamic lease**, not KV v2 fields. On timeout, this method may throw `VaultException`, `RestClientException`, or another exception—none of which **prove** Vault did not create a credential.

### Application Service Managing `businessRequestId`

Because `issueOnce()` alone cannot coordinate repeated requests, the application service needs a durable journal. **Java pseudocode** (`journal.*` and `secureStore.*` represent application contracts, not built-in Spring Vault APIs):

```java
public IssuanceStatus issueFor(String businessRequestId) {
    // reserveAndCommit uses a unique key + short transaction.
    if (!journal.reserveAndCommit(businessRequestId, "DISPATCHING")) {
        // ACTIVE: return existing reference. UNKNOWN/DISPATCHING: await reconciliation.
        return journal.currentStatus(businessRequestId);
    }

    try {
        var issued = databaseCredentialIssuer.issueOnce();

        // Persist secret to secure store, lease metadata, and ACTIVE status
        // in the application's consistent ordering.
        // If persistence fails, retain UNKNOWN / reconcile.
        secureStore.persistRestricted(businessRequestId, issued);
        journal.confirmActive(
            businessRequestId,
            issued.leaseId(),
            issued.leaseDurationSeconds());

        return IssuanceStatus.ACTIVE;
    } catch (RuntimeException failure) {
        // Vault may have already issued credentials while the response was lost.
        journal.markUnknownBestEffort(businessRequestId, "ISSUE_OUTCOME_UNKNOWN");
        throw new DependencyUncertainException(
            "Credential issuance outcome requires reconciliation", failure);
    }
}
```

This is an **architectural sketch**, omitting transaction storage, encryption, fencing tokens, exception classes, and reconciliation logic; those must be implemented concretely. `reserveAndCommit` must persist **before** the network call. If the process crashes before `markUnknownBestEffort`, a supervisor worker must detect stale `DISPATCHING` rows and transition them for reconciliation. Across multiple instances, the journal must use atomic claims and race protection—never an in-JVM `HashMap`.

Avoid wrapping **the Vault request inside a database transaction** and rolling back local state when Vault fails: local rollback does not undo a user/token created externally. If `secureStore.persistRestricted` succeeds while `confirmActive` fails, reconcile both stores rather than issuing a new credential.

### Policies Aligned with Issuance Behavior

Example ACL for a workload needing only dynamic database credentials:

```hcl
path "database/creds/orders-ro" {
  capabilities = ["read"]
}
```

`read` on this endpoint **permits issuing many credentials**, unlike `read` on static KV secrets. Grant it only to workloads that truly need it, constrain roles and lease TTLs in the database engine, and pair with quotas/rate limits where supported. Never grant `auth/token/create/*` to a workload that only needs database credentials.

If a dedicated service must **issue child tokens**, isolate a `TokenIssuer` interface, grant `update` only on a token role whose policies/TTL are operator-restricted, and apply the **same journal pattern**. Never let public APIs pass arbitrary `policies` or `ttl` straight into `auth/token/create`; users must not escalate privileges through application endpoints.

### `SecretLeaseContainer` Manages Lifecycle, Not Network Idempotency

Spring Vault provides `SecretLeaseContainer` to register a dynamic secret path, track leases, **renew** before expiry, and **rotate/request** secrets when needed. Example registration on a configured container:

```java
// container: Spring-configured SecretLeaseContainer managing lifecycles.
container.requestRenewableSecret("database/creds/orders-ro");
// Or, if re-issuance/rotation is needed across lifecycles:
container.requestRotatingSecret("database/creds/orders-ro");
```

The container avoids calling `vault.read(...)` on every HTTP request and emits lease events; **renewing** an existing lease differs from **requesting a new credential**. Still, on initial startup, first secret registration, or post-expiry rotation, it still calls the issuance endpoint. If a response drops at that moment, inspect event handling, error listeners, and backend behavior. Never claim the container guarantees exactly-once issuance over the network.

For authentication sessions, `SessionManager`/`SessionLeaseContainer` (depending on Spring Vault version and configuration) tracks tokens, handles login/renewal, and responds to expiry. **Renewing the current token** does not create a new child token per request. Use workload-appropriate auth methods and let session management handle lifecycle instead of minting tokens on every business API call.

## 6. Reconciling and Revoking Surplus Resources

When the system reports `UNKNOWN`, reconciliation aims to determine **which resources actually exist, who is using them, and whether they can be safely revoked**. Not every resource type has a lookup endpoint that returns the original secret; many credentials and private keys appear only in the initial issuance response. If a response containing a password or token was lost, do not assume the raw value can be read again.

### When a Lease ID or Token Accessor Was Saved

| Resource | Suitable Artifact | Authorized Action |
|---|---|---|
| Dynamic database secret | `lease_id`, role, timestamp, username | Inspect lease, confirm zero active consumers, and revoke that **exact lease** |
| Child service token | `auth.accessor` or protected token ID | Lookup/revoke by **exact accessor** with proper permissions; assess impact on child leases/tokens |
| PKI leaf certificate | Serial number, issuer, subject/SAN | Revoke by **serial** if PKI and policy support it; verify trust/CRL distribution |
| External resource | Provider ID, username/key ID, creation time | Operator reconciles both Vault and provider and deletes/disables the exact object |

Example commands **strictly for authorized operators**, using confirmed identifiers in place of placeholders:

```bash
# Dynamic secret: look up and revoke the exact lease ID
vault lease lookup "<exact_lease_id>"
vault lease revoke "<exact_lease_id>"

# Service token: look up/revoke the exact saved token accessor
vault token lookup -accessor "<exact_service_token_accessor>"
vault token revoke -accessor "<exact_service_token_accessor>"
```

These commands **mutate real state** in the connected Vault environment; run them only after confirming the target resource and blast radius. A token accessor cannot authenticate like a token value, yet can enable revocation, so restrict access to it. Batch tokens do not have service-token accessors and do not follow this workflow.

Revoking a **child service token** invalidates that token along with its attached leases and descendants. Revoking a **parent token** can cascade across an entire tree of child tokens and dynamic leases; never revoke an entire parent to clean up one `UNKNOWN` request without assessing every affected workload. Likewise, avoid broad `revoke-prefix` commands as a "quick cleanup", since that can disrupt healthy services.

### When the Response Was Completely Lost: No Lease ID / Accessor

This is the hardest branch. Follow this procedure:

1. **Use available traces:** `businessRequestId`, time window, engine/role name, calling workload identity, node/namespace, and secret-free app trace ID. If a `request_id` was observed on another response, it helps auditing; when **no response arrived**, never fabricate a Vault `request_id`.
2. **Have an operator inspect authorized audit logs:** Audits can show which requests reached Vault, general outcomes, and endpoint traces. Many sensitive fields are HMAC'd or redacted in Vault audits; audits are **not a recovery vault for lost plaintext tokens/passwords**.
3. **Inspect external systems and authoritative metadata:** For databases, match Vault-created users by role/time window; for cloud credentials, inspect provider IAM resources; for PKI, inspect issued serials/certificates where supported. Never assume matching timestamps or name prefixes alone prove ownership.
4. **Revoke only when the target is positively identified:** Without solid proof, keep `UNKNOWN` and alert rather than guessing lease IDs or usernames to delete. Broad emergency revocation belongs to approved security incident workflows.
5. **Decide when re-issuance is allowed:** You may wait out TTL, yet TTL does not guarantee external cleanup succeeded immediately if the engine/backend failed. Verify cleanup health and business limits before opening a new request.

Even with full auditing, there are cases where **a lost token/password cannot be recovered**. The viable path is letting the credential expire or revoking it safely via operator privileges, then issuing a replacement under controls. This is why **persisting and protecting issuance results immediately upon receipt**—before marking the business step complete—is paramount.

### Lease Renewal vs. Re-Issuance

A known dynamic credential can hold a renewable lease per policy. When the application has a valid `lease_id`, use Spring Vault-managed renewal or the lease-renewal API instead of periodically calling `database/creds/<role>` to "refresh":

| Action | Expected Effect |
|---|---|
| Renew existing lease | Extends validity of **the same resource** within engine and max-TTL limits |
| Rotate or re-issue credentials | May create a new resource requiring consumer cutover |
| Revoke lease | Disables the leased resource depending on backend capabilities |
| Token renew | Extends session/token per policy without creating a new child token |
| Token create | Creates a new token requiring independent permissions and lifecycle tracking |

If a lease is non-renewable, hits max TTL, or its parent token is revoked, renewal cannot continue indefinitely. The application must proactively rotate, switch connection pools to the new credential, and close old connections aligned with revocation—rather than re-running full issuance on every transient network glitch.

## 7. Preventing Surplus Issuance by Design

### Reduce Issuance Frequency

Do not fetch `database/creds/<role>` on **every HTTP request** when credentials back a shared service connection pool. Typically, each instance or task group uses one managed identity/credential lifecycle; isolation granularity depends on system risk and audit requirements.

| Application Pattern | Better Design |
|---|---|
| Spring Boot app querying a database continuously | Issue/renew credentials aligned with datasource/pool lifecycle; rotate on schedule |
| Short-lived job genuinely needing isolated credentials | One `businessRequestId` per job, state journal, short TTL, and cleanup |
| Service calling Vault via workload auth | Let `SessionManager` manage login tokens; avoid per-request child tokens |
| Service issuing tokens for other systems | Isolate into a `TokenIssuer` with role/policy caps, journal, audit, and revocation flow |
| Service obtaining TLS certificates | Issue per TLS identity lifecycle, monitor `NotAfter`, never issue per connection |

For services that **genuinely require** distinct tokens/credentials per task, multiple resources are expected by design—yet every resource needs a clear owner, TTL, purpose, and traceability metadata.

### Vault and Infrastructure Guardrails

- Cap **TTL and max TTL** per token type and secrets engine so an accidental retry never leaves long-lived orphan resources.
- Enforce **least privilege** on Vault identities; for token issuance, use token roles restricting policies/TTLs, avoiding root or orphan token issuance without strong justification.
- Configure **quotas, rate limits, connection pools, and revocation capacity** appropriate to your Vault version and environment so backends do not saturate.
- Scope retry policies by **endpoint** and semantics; never attach a global `retryOn5xx` across all `VaultOperations.write(...)` and `VaultOperations.read(...)` calls.
- Persist business intent before sending issuance requests; enforce unique constraints and atomic claims across instances.
- Never place secrets into dead-letter queues, application audits, or alerts. If a job must replay, replay only **ID references and state**.

### Example HTTP Contract for an Issuance Workflow

An internal application API might accept:

```http
POST /internal/credential-requests HTTP/1.1
Content-Type: application/json
Idempotency-Key: job-781

{"purpose":"orders-readonly"}
```

`Idempotency-Key` **here is an application-level contract**, used as `businessRequestId` in the journal, requiring caller authorization, uniqueness, retention limits, and payload-mismatch protection. It is **not** a header Vault natively interprets. The service can return `202 Accepted` for `DISPATCHING/UNKNOWN`, or return the confirmed `ACTIVE` reference if the caller resends the same ID.

Never return raw new passwords/tokens simply because a caller polls or repeats the endpoint. Define strict rules for **who may view a secret once**, where received secrets are stored, and whether re-retrieval from an application secret store is allowed. If a credential must be returned once, design a secure handoff and cancellation/reconciliation flow in case the response back to the caller drops, as that presents the same failure window.

## 8. Monitoring and Incident Response

Useful metrics:

| Suggested Metric | Monitoring Goal |
|---|---|
| `vault_issuance_attempts_total{engine,role,outcome}` | Issuance attempts split by success / known failure / unknown |
| `vault_issuance_unknown_total{engine,role}` | Unconfirmed requests requiring reconciliation |
| `vault_issuance_unknown_age_seconds` | Age of oldest or distribution of `UNKNOWN` requests |
| `vault_active_lease_count{role}` | Active leases tracked by the application per role |
| `vault_lease_renewal_failures_total{role}` | Renewal failures risking resource expiry |
| `vault_issuance_reconcile_total{result}` | Outcomes of reconciliation/revocation vs. still unresolved |
| `vault_issuance_duration_seconds{engine,role}` | Latency to distinguish slowness from duplicate issuance |

Compare **issued resources** (from Vault/audits/providers within authorized visibility) against **resources tracked in application metadata**. A growing gap after outages or deployments signals surplus issuance. Note that workloads often cannot list all Vault/engine objects directly, so reconciliation frequently requires an operator.

Never put `client_token`, passwords, private keys, full `VaultResponse` objects, or tokenization data into metric labels, logs, or traces. `lease_id`/`accessor` may be stored in access-controlled operational stores; never expose them in high-cardinality metric labels or public HTTP responses. You may log an app-generated correlation ID alongside engine/role, normalized HTTP status, and phase (`before_send/after_send/response_received`) when determinable accurately.

### Playbook for Lost Responses During Issuance

1. **Isolate retries:** Disable or throttle pipelines causing resends; inspect policies in the app, client/proxy, queue, and scheduler.
2. **Flag at-risk requests:** Sweep stale `DISPATCHING` records into `UNKNOWN`, blocking other workers from re-issuing.
3. **Prioritize reconciliation:** Check received artifacts, journals, audits, lease/token metadata, and external systems within authorized scope.
4. **Targeted revocation:** Revoke verified lease IDs/accessors/serials after confirming no legitimate consumer depends on them.
5. **Restore business flow:** Reissue only after duplicate risk is resolved under owner/TTL/quota policies.
6. **Prevent recurrence:** Add "server processed, response lost" fault-injection tests and alerts on `UNKNOWN` rates.

## 9. Integration Testing and Fault Injection

Unit tests mocking `VaultOperations` are helpful to prove the app **does not auto-retry after an exception**, yet cannot prove whether Vault created a user/token before the response dropped. To verify the real risk in this lesson, test against an **isolated dev/test Vault** paired with a test database for dynamic roles or a dedicated test token role.

| Scenario | Setup | What Must Be Verified |
|---|---|---|
| Two identical token creation calls | Use `auth/token/create/<test-role>` in lab Vault | Responses can return distinct token IDs/accessors existing independently per TTL/parent–child rules |
| Two dynamic DB cred reads | Call `GET database/creds/<test-role>` twice | Usernames/`lease_id`s typically differ; each read can issue a new account |
| Two KV v2 reads | `GET secret/data/<test-path>` | No new dynamic lease/token created merely by re-reading KV |
| Validation error before sending | Reject invalid input in adapter | Zero Vault calls and zero resources created |
| HTTP 403 due to missing policy | Workload token lacks path permission | Classified as config/authz error; no retry loop |
| Fault "server completed, client lost response" | Test proxy **forwards request to Vault then drops response** | Only one issuance call from adapter; state `UNKNOWN`; no auto-resend |
| Same `businessRequestId` hits two app instances concurrently | Two workers share journal with unique constraint | Only one worker claims and dispatches; the other reads status |
| Process crashes between sending request and saving `ACTIVE` | Stop worker inside controlled fault window | Stale `DISPATCHING` record detected and moved to reconciliation queue |
| Local DB failure after receiving lease | Simulate `secureStore`/journal failure | No automatic reissue; leak risk recorded and controlled cleanup triggered |
| Revoke exact known lease | Run `vault lease revoke` in lab | Credential disabled per engine capabilities without affecting other resources |
| Parent token revoked | Create child service token in lab, revoke parent | Observe impact on child tokens and leases to verify blast radius |
| Exceeding TTL / backend revoke fails | Isolate downstream or simulate cleanup failure | Backlog alert fires; do not claim TTL guarantees instant external removal |

### Mandatory Test: Response Dropped After Vault Created Resource

A proper test should produce this exact sequence:

```text
T0  App writes DISPATCHING(job-781) to journal and commits.
T1  App sends GET /database/creds/orders-ro to Vault.
T2  Vault creates user-1 and lease-1; HTTP response generated.
T3  Test proxy drops response; app receives read timeout.
T4  App records UNKNOWN(job-781); does not send a second GET.
T5  Client/queue redelivers job-781.
T6  App recognizes existing ID and returns UNKNOWN status without issuing user-2.
T7  Operator reconciles user-1/lease-1 and revokes or lets it expire.
```

If a test merely **shuts down Vault before the request arrives**, it tests connection errors, **not** "server processed while client lost the response". At T2, inspect authorized Vault/test-database observability to confirm the resource was actually created. Never use production databases or production root tokens for fault-injection tests.

### Retry Decision Exercise

Suppose four errors occur within one minute:

1. A KV v2 read API hits a timeout on a non-issuing GET.
2. `auth/token/create` hits a timeout after the client sent the request with no response received.
3. `database/creds/orders-ro` hits a connection error after the proxy received the full request.
4. `auth/token/create` returns HTTP 403 because the policy forbids token creation.

Recommendations:

- **Case 1:** may retry under the read policy and load limits; note that the KV entry may change between attempts.
- **Cases 2 and 3:** mark `UNKNOWN` and reconcile; **never** treat timeout as proof of failure.
- **Case 4:** fix auth/ACL or permission provisioning; retrying immediately under the same policy will not fix it.

If business requirements insist on a fresh credential even while Case 2 or 3 remains unresolved, explicitly document **acceptance of surplus-issuance risk**, attempt caps, TTL limits, and a review/revocation plan.

## 10. Production Readiness Checklist

1. **Inventory resource-issuing endpoints:** token creation, dynamic credentials, PKI issuance, and any GET/POST APIs with allocation side effects.
2. **Audit all retry layers:** HTTP client, Spring Retry/Resilience4j, service mesh, load balancer, queues, job schedulers, and user resubmissions.
3. **Prevent business duplicates:** enforce stable `businessRequestId`, unique constraints, and atomic claims in shared storage; never use an in-memory map as source of truth.
4. **Persist intent before calling:** commit `DISPATCHING` prior to the network call so crashes or timeouts do not erase history.
5. **Separate outcomes cleanly:** mark `ACTIVE` only after securely persisting resource and metadata; mark `UNKNOWN` when unconfirmed; never auto-retry `UNKNOWN`.
6. **Use proper lifecycles:** renew eligible leases and rotate on schedule instead of minting new secrets on every request when unnecessary.
7. **Bound blast radius:** scope roles/policies per workload, set tight TTLs, revoke by exact lease/accessor/serial; never grant broad revocation privileges to ordinary services.
8. **Prevent secret leaks:** keep tokens, passwords, private keys, and dynamic responses out of logs, public HTTP responses, metric labels, and dead-letter queues.
9. **Ensure reconcilability:** maintain operator audit access, non-sensitive metadata, alerts for aging `UNKNOWN` items, and clear reissue rules.
10. **Test the hardest failure:** verify that when Vault creates a resource and the response drops, the system never auto-issues a second one.

**Key takeaway:** a timeout means only **the client did not receive an answer**, never proving the server skipped execution. With Vault, that can leave behind a brand-new token, database user, cloud credential, or certificate. Safe resilience means **persisting intent, curbing resends, durably recording results/leases, and reconciling uncertain outcomes**. Retry utilities and lease renewal improve reliability, yet cannot by themselves make issuance operations exactly-once.

## Official References

1. [HashiCorp Vault — Lease, renew and revoke](https://developer.hashicorp.com/vault/docs/concepts/lease): dynamic secrets, lease IDs, TTLs, renewal, revocation, and limits when backend revocation fails.
2. [HashiCorp Vault — Database secrets engine](https://developer.hashicorp.com/vault/docs/secrets/databases): dynamic credentials, roles, and database user revocation mechanisms.
3. [HashiCorp Vault — Database HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/databases): `GET /database/creds/:name` issuing new credential pairs.
4. [HashiCorp Vault — Token auth HTTP API](https://developer.hashicorp.com/vault/api-docs/auth/token): `auth/token/create`, token accessors, renewal, and revocation.
5. [HashiCorp Vault — Tokens](https://developer.hashicorp.com/vault/docs/concepts/tokens): service/batch tokens, parent–child hierarchies, and orphan tokens.
6. [HashiCorp Vault — PKI HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/pki): `issue`, serials, and certificate revocation.
7. [Spring Vault — VaultOperations Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html): `read`, `write`, and client API behavior.
8. [Spring Vault — VaultResponse Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultResponse.html): `lease_id`, `lease_duration`, `renewable`, and `request_id` metadata.
9. [Spring Vault — Credentials rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html): `SecretLeaseContainer`, renewal, rotation, and session lifecycle integration.
10. [Spring Vault — SecretLeaseContainer Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html): `requestRenewableSecret`, `requestRotatingSecret`, and lease events.
