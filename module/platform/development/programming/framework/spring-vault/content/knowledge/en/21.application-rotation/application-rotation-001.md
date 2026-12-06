# Renewing Existing Credentials and Obtaining a New Set of Credentials

## 1. The Credential Rotation Problem in Applications

In the **Application Rotation** chapter of **Spring Vault**, consider a Java service using `VaultTemplate` / `VaultOperations` to access **HashiCorp Vault**. The workload authenticates via Kubernetes, cloud IAM, or AppRole, then retrieves a temporary PostgreSQL account from the **Database secrets engine**. This account has a **lease** with a finite time-to-live (TTL).

To stay operational, the application has two primary options:

1. **Renew the existing lease (*renew*):** ask Vault to extend the validity period of the already-issued credential, within the limits allowed by the backend and policy.
2. **Obtain a new set of credentials (*rotate/re-request*):** request Vault to issue a new username/password pair with a new lease, then switch the application's connections over to that set.

These two operations differ in credential identity, impact on the connection pool, operational cost, and disruption level. A program that only handles TTL while neglecting to **deliver the new credentials to its consumers** can still go down even though Vault issued the secret successfully.

After this lesson, you will be able to:

- Accurately explain renew and rotate at both the Vault lease level and the application level.
- Distinguish `RequestedSecret.renewable(...)` from `RequestedSecret.rotating(...)` and understand how `SecretLeaseContainer` handles both.
- Use lease events to design configuration updates or database connection pool replacements at the right time.
- Coordinate secret leases with the Vault token/session, and handle unexpected lease expiration or revocation.
- Choose the appropriate workflow for dynamic database credentials, static database roles, KV secrets, PKI, and Transit.
- Test success cases, asynchronous rotation, infrastructure failures, and multi-replica setups.

## 2. Concepts That Must Be Separated

Vault uses a **lease** to track the lifecycle of many dynamic secrets. When an application calls `database/creds/reporting-readonly`, Vault can create a database user and return `lease_id`, `lease_duration`, `renewable`, along with `username`/`password`.

Illustrative response example (contains no real credentials):

```json
{
  "lease_id": "database/creds/reporting-readonly/example-lease-001",
  "lease_duration": 1800,
  "renewable": true,
  "data": {
    "username": "v-reporting-example-001",
    "password": "<REDACTED>"
  }
}
```

The **Vault token** issued upon login and the **database user lease** are two distinct objects. The token authorizes calling Vault according to policies; the lease controls the lifetime of the credential issued by the engine. Renewing the token **does not automatically renew the lease**. When the token owning a dynamic lease is revoked or expires, Vault may cascade-revoke the lease, even if the lease's own TTL has not elapsed.

| Concept | Meaning | Where Is It Managed? |
|---|---|---|
| `Vault token` | Session identity and permission to call Vault | `ClientAuthentication`, `SessionManager`, Vault |
| `Lease ID` | Identifier of a single dynamic secret issuance | Vault expiration manager and secrets engine |
| `Lease TTL` | Remaining validity duration if not revoked early | Vault/backend; the client must track wall-clock time |
| `Lease renewal` | Extending an existing lease within limits | `sys/leases/renew`, `SecretLeaseContainer` |
| `Secret rotation/re-request` | Issuing a new credential/lease and switching consumers to it | Secrets engine, application, and `SecretLeaseContainer` |
| `Application cache / pool` | Copy of the credential currently in use by the application | JVM, datasource, HTTP/SDK clients |

**Terminology note:** "rotation" in Vault can also refer to changing the password of a **static database role** while keeping the same username. In this lesson, when we say "obtaining a new set of credentials" for a **dynamic role**, we mean requesting a new credential and a new lease; this does not apply identically to static roles.

## 3. Renew vs. Rotate: Core Differences

| Criterion | Renewing Existing Credentials | Requesting New Credentials |
|---|---|---|
| Operation in Vault | Renew an active `lease_id` | Re-read the dynamic secret endpoint to issue a new lease |
| Lease ID | Keeps the **same lease** | Receives a **different lease ID** as the backend creates a new issuance |
| Username/password | Typically remains the credential already managed under that lease | Typically a new credential pair for a dynamic database role |
| Purpose | Continue using a working credential | Replace a credential when the old set cannot/should not continue |
| Prerequisites | Lease still exists, allows renewal, has not hit its limit | Vault token is valid, has read permission on the role, and the backend can issue |
| Response to handle | Actual TTL after renewal, error status | Credential payload, new lease ID/TTL, consumer activation result |
| Impact on DB pool | Usually no need to change username/password | Must update and usually need to **swap or recreate the pool** |
| Main risks | Hitting max TTL, late renewal, token revocation | New credential issued but switchover fails, creating excessive unused credentials |
| Spring Vault | `RequestedSecret.renewable(path)` | `RequestedSecret.rotating(path)` |

Renewal does not always succeed: `renewable=true` only indicates that the lease **can** be renewed at the time it was returned; the backend may still reject renewal upon reaching **max TTL**, a policy change, or forced revocation. Conversely, **rotation does not automatically revoke the old credential immediately**: revocation timing depends on TTL, backend type, and lease management operations. The application must verify/coordinate when the old set actually loses validity.

### Two Decision Questions

- **Can and should the current credential continue to be used?** If yes, renewing reduces account creation overhead and avoids replacing the connection pool.
- **If not, can the system safely switch to a new credential?** When the lease cannot be renewed or policy requires periodic replacement, the system must request a new set, activate consumers on it, and then retire access using the old set.

## 4. Illustrative Timeline

Suppose a PostgreSQL role issues a dynamic lease with an initial TTL of 20 minutes and a maximum limit (max TTL) of 60 minutes from issuance time. The milestones below are illustrative only; actual TTLs and limits depend on Vault configuration.

| Time | Lease L1 and Credential C1 | Application Action |
|---|---|---|
| 10:00 | Vault issues L1/C1, 20-minute TTL remaining | Use C1 to create pool G1; verify connectivity |
| 10:15 | L1 is still valid | Request renewal; Vault grants new TTL per policy |
| 10:30 | Still **L1/C1** | Continue using pool G1 |
| 10:45 | L1 approaches the role's maximum limit | Attempt renewal; the result may be capped to remaining time |
| Near 11:00 | L1 can no longer be kept valid | Request L2/C2 and build pool G2 |
| After G2 passes health check | C2 serves new connections; L1 is expiring/expired | Switch routing to G2, drain G1, handle L1 revocation as appropriate |

```mermaid
sequenceDiagram
    participant Java as Java application
    participant Vault as HashiCorp Vault
    participant DB as PostgreSQL
    participant Pool as Connection pool
    Java->>Vault: Read database/creds/reporting-readonly
    Vault->>DB: Create dynamic account C1
    Vault-->>Java: Lease L1 + C1 + TTL
    Java->>Pool: Initialize G1 with C1
    Java->>Vault: Renew L1 before TTL expires
    Vault-->>Java: L1, new TTL (credential C1 continues)
    Note over Java,Vault: Reached limit, cannot renew further
    Java->>Vault: Re-read role to request a new set
    Vault->>DB: Create C2
    Vault-->>Java: Lease L2 + C2 + TTL
    Java->>Pool: Initialize and test connection G2 with C2
    Pool-->>Java: G2 ready
    Java->>Pool: Switch new connection checkouts to G2
    Java->>Pool: Drain and close G1
    Note over Vault,DB: L1 is revoked on expiration or per workflow
```

In Spring Vault, the "expiration" time determined by `SecretLeaseContainer` can be earlier than the absolute TTL due to a safety threshold, and detection can also be delayed by JVM pauses or network errors. Do not design around the assumption that a precise push signal arrives at every application at the exact millisecond a secret expires.

## 5. Renewing a Lease in Vault: Always Read the Returned TTL

Hands-on example with a **test Vault** that has the Database secrets engine and the `reporting-readonly` role configured. The workload only has appropriate permissions to read credentials; renew/revoke operations must follow the environment's Vault ACLs.

```bash
# Do not enable shell tracing when handling dynamic credentials.
# Extract metadata only; do not print username/password to the terminal.
LEASE_ID="$(vault read -format=json database/creds/reporting-readonly \
  | jq -r '.lease_id')"

# Request roughly 20 minutes of validity from the current renewal time.
vault lease renew -increment=20m "$LEASE_ID"

# Use appropriate permissions to inspect TTL/renewable after renewal.
vault lease lookup "$LEASE_ID"
```

Common misconception: `-increment=20m` does **not** add 20 minutes on top of the remaining TTL. It is the **desired TTL calculated from the moment the request is sent**. This is a hint value; Vault/the backend may grant a shorter duration, reject the renewal, or enforce a maximum cap. Always check the **actual TTL in the response** after the operation.

If L1 has already been revoked, a renew command cannot resurrect it. If L1 still exists but `renewable=false`, repeatedly calling renew will not make it renewable. For this kind of dynamic credential, the design must request a new L2 before the actual deadline and switch consumers in a planned manner.

### Renewing Is Not Rotating the Password in PostgreSQL

For dynamic database credentials, renewing L1 usually only extends the period during which Vault manages **the same database user**. It does not cause PostgreSQL to change the password, nor does it tell Java to create a new pool. If a backend has custom semantics, you must check that plugin's contract rather than making blanket assumptions.

## 6. Renewable and Rotating Modes in Spring Vault

Spring Vault provides `SecretLeaseContainer` to register secrets to track, schedule renewals, and emit events. Two key modes:

```java
// Two distinct choices; normally pick ONE mode for a secret path.
RequestedSecret renewable =
    RequestedSecret.renewable("database/creds/reporting-readonly");

RequestedSecret rotating =
    RequestedSecret.rotating("database/creds/reporting-readonly");
```

Correspondingly, when registering with the container:

```java
RequestedSecret renewable =
    container.requestRenewableSecret("database/creds/reporting-readonly");

// Or the option for applications that always need new credentials when the lease expires:
RequestedSecret rotating =
    container.requestRotatingSecret("database/creds/reporting-readonly");
```

Do not register both modes simultaneously on the same path expecting the container to coordinate them automatically. Choose a single strategy that makes clear sense for the consumer. According to the Spring Vault documentation:

| Mode | While the Lease Is Still Renewable | When the Lease Expires or Is Considered Expired |
|---|---|---|
| `renewable` | The container attempts to renew the existing lease | The lease is no longer valid; **it does not automatically request a new set in this mode** |
| `rotating` | **Also renews** the lease while possible | The container retrieves a **new secret/new lease** by re-reading the endpoint |

**Note:** `rotating` does not mean "every time the scheduler runs, it swaps the username/password." The container **prefers renewing** until the lease is considered expired, and only then requests another secret. This is an easy distinction to miss when just reading the API name.

`SecretLeaseContainer` uses an expiry threshold (default around **1 minute**) and a minimum renewal interval (default around **10 seconds**). These values can be tuned according to the API of the Spring Vault version in use, such as `setExpiryThreshold(Duration)` and `setMinRenewal(Duration)`. Choose them based on actual TTL, Vault latency, and the pool-switching budget; do not lower the threshold arbitrarily and cause continuous renew calls.

### Events to Observe

| Event | Meaning for the Application |
|---|---|
| `SecretLeaseCreatedEvent` | First time retrieving the secret; can initialize consumers with the new credential |
| `AfterSecretLeaseRenewedEvent` | Lease renewal succeeded; update safe deadline tracking, but usually **no credential change** |
| `SecretLeaseRotatedEvent` | Obtained a different secret set after rotation; update consumers |
| `SecretLeaseExpiredEvent` | Container observed lease expiration; stop handing out the old credential to new consumers |
| `BeforeSecretLeaseRevocationEvent` / `AfterSecretLeaseRevocationEvent` | Coordinate before/after revocation depending on lifecycle |
| `SecretLeaseErrorEvent` or `LeaseErrorListener` | Error retrieving, renewing, rotating a secret, or connecting to Vault; apply bounded retries and alerting |
| `SecretNotFoundEvent` | Failed to retrieve secret at path; distinguish misconfiguration from transient failure |

`SecretLeaseRotatedEvent` **extends** `SecretLeaseCreatedEvent`: if you write `if (event instanceof SecretLeaseCreatedEvent)`, that callback will also receive rotation events. This is convenient for credential-application logic, but be careful when classifying metrics into initial issuances vs. rotations.

Listeners must be registered **before starting the container** so the initial secret-issuance event is not missed. Events may be emitted on the startup thread or a scheduler/worker thread; handlers should not block for long periods, log sensitive data, or create unbounded re-request loops.

## 7. Java Pattern: Receiving New Credentials and Delegating Connection Pool Swaps

The following example uses `SecretLeaseContainer`, Spring Boot/Spring Context, and Java 17+. The application assumes configured `VaultOperations` and `TaskScheduler` beans. The `PoolRotationCoordinator` interface represents application-implemented code for switching connections.

```java
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.TaskScheduler;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.lease.SecretLeaseContainer;
import org.springframework.vault.core.lease.domain.Lease;
import org.springframework.vault.core.lease.domain.RequestedSecret;
import org.springframework.vault.core.lease.event.LeaseListenerAdapter;
import org.springframework.vault.core.lease.event.SecretLeaseCreatedEvent;
import org.springframework.vault.core.lease.event.SecretLeaseEvent;
import org.springframework.vault.core.lease.event.SecretLeaseExpiredEvent;

interface PoolRotationCoordinator {
    // Validate new credential; build new pool, verify, then switch traffic.
    void activate(String leaseId, String username, String password);

    // Mark unavailable only if leaseId still belongs to the current generation.
    void invalidateIfActive(String leaseId);

    // Record error type/status; do not put secret data in logs.
    void reportFailure(String stage, Exception error);
}

@Configuration
class ReportingDatabaseLeaseConfiguration {

    @Bean
    SecretLeaseContainer reportingLeases(
            VaultOperations vault,
            TaskScheduler scheduler,
            PoolRotationCoordinator pools) {

        SecretLeaseContainer container =
                new SecretLeaseContainer(vault, scheduler);
        RequestedSecret requested = container.requestRotatingSecret(
                "database/creds/reporting-readonly");

        container.addLeaseListener(new LeaseListenerAdapter() {
            @Override
            public void onLeaseEvent(SecretLeaseEvent event) {
                if (!requested.equals(event.getSource())) {
                    return;
                }

                if (event instanceof SecretLeaseCreatedEvent created) {
                    Lease lease = created.getLease();
                    if (lease == null || !lease.hasLeaseId()) {
                        throw new IllegalStateException(
                                "Dynamic credential has no lease ID");
                    }
                    Map<String, Object> values = created.getSecrets();
                    String username = required(values, "username");
                    String password = required(values, "password");

                    // Also runs when the event is SecretLeaseRotatedEvent.
                    pools.activate(lease.getRequiredLeaseId(),
                            username, password);
                } else if (event instanceof SecretLeaseExpiredEvent) {
                    Lease expired = event.getLease();
                    if (expired != null && expired.hasLeaseId()) {
                        pools.invalidateIfActive(
                                expired.getRequiredLeaseId());
                    }
                }
            }

            @Override
            public void onLeaseError(
                    SecretLeaseEvent event, Exception error) {
                if (requested.equals(event.getSource())) {
                    pools.reportFailure("reporting-db", error);
                }
            }
        });

        // Container is a Spring bean: the framework manages init/start/stop.
        // Listener is registered before the container starts.
        return container;
    }

    private static String required(
            Map<String, Object> data, String key) {
        Object value = data.get(key);
        if (!(value instanceof String)
                || ((String) value).isBlank()) {
            throw new IllegalStateException(
                    "Missing or invalid type for secret field: " + key);
        }
        return (String) value;
    }
}
```

The example above is architecturally illustrative: the application still must implement `PoolRotationCoordinator`, error policies, and readiness. With a real connection pool, `activate` can take time; you should **offload long-running work to a bounded executor**, preserve credential generation ordering, and avoid blocking scheduler callbacks. If the handler throws an exception, configure an appropriate error-reporting and recovery path so the system does not mark a pool active when it is not ready.

In Spring Vault 4.x, `ManagedSecret.rotating(...)` can be used to register secrets via declarative callbacks. This is more convenient for simple consumers, but you still must design proper pool/client switching; changing username/password fields on a bean does not make existing open connections re-authenticate.

## 8. Updating a Datasource/Connection Pool Properly

With HikariCP or other connection pools, username/password are used when **creating physical connections**. Changing datasource properties does not guarantee that already-open connections switch to the new credentials. A safe rotation should use **pool generations** (*pool generation*).

```mermaid
flowchart LR
    S["Receive lease L2<br/>credential C2"] --> V["Validate schema and TTL"]
    V --> B["Create pool G2<br/>with C2"]
    B --> H{"Test connection<br/>succeeded?"}
    H -->|"No"| F["Keep error state<br/>alert, bounded retry"]
    H -->|"Yes"| W["Atomic swap<br/>G1 → G2"]
    W --> D["Drain G1 within<br/>bounded timeout"]
    D --> X["Close G1<br/>and verify L1 revocation"]
```

Recommended workflow:

1. **Receive issuance event:** read `lease_id`, `username`, and `password` from the event, and validate the schema and remaining lifetime. Do not store secrets in logs or metrics.
2. **Create new pool:** initialize pool G2 with C2; test acquiring a connection and running a minimal validation query, avoiding business operations with side effects.
3. **Swap atomically:** use a thread-safe reference so new requests acquire connections from G2. Record the internal generation/lease ID so a late event for L1 cannot invalidate G2.
4. **Drain the old pool:** allow already-started transactions to finish within a chosen timeout; simultaneously prevent new connections from being checked out from G1.
5. **Revoke/close resources:** close G1, and verify lease L1 is handled per policy and backend. If the credential was already revoked before the swap, in-flight transactions may fail; do not promise absolute zero downtime.
6. **Handle failures:** if G2 fails its health check, do not route traffic to the broken pool. Decide to temporarily fall back to G1 only when C1 is **still accepted by the backend** and security policy permits it; otherwise, reflect an unready status.

**Race condition to guard against:** `SecretLeaseExpiredEvent` for L1 can arrive after G2 is already active. `invalidateIfActive("L1")` must check the active lease ID so it does not accidentally shut down G2's pool. You also need to prevent a delayed L2 callback from overwriting a newer L3 generation.

In multi-replica applications, each instance should have a clear credential/lease scope. If replicas accidentally share a single token or lease, revocation when one instance stops can disrupt the remaining instances.

## 9. Coordinating with Vault Token, SessionManager, and Workload Auth

Spring Vault applications typically use `ClientAuthentication` to authenticate with a workload identity, combined with `LifecycleAwareSessionManager` to renew tokens or re-login as possible. Two timelines must be managed independently:

```text
Workload identity --> Vault token T --> request dynamic secret --> Lease L1
       |                 |                                   |
       |                 +-- token renew / re-login          +-- lease renew
       |                                                     +-- rotate -> L2
       +-- Kubernetes / IAM / AppRole                         +-- revoke/expire
```

If **Vault token T is revoked**, dynamic leases tied to that service token are typically revoked via the ownership relationship. Having `SessionManager` re-login and receive T2 allows the application to keep calling Vault, **but it does not restore the database account from L1**. You must request a new L2 and switch the pool.

Per Spring Vault's mechanism, `SessionLeaseContainer` provides session- and authentication-related listeners to restart the secret lifecycle after re-login. When using it, wire the proper `AuthenticationListener` / `AuthenticationErrorListener` with a compatible session manager according to the version's documentation. **Successful login is not proof that credentials have been switched on the datasource**.

When choosing TTLs:

- A Vault token that is too short and repeatedly hits its *max TTL* can cause dynamic leases to be revoked early, creating account and pool churn.
- A lease TTL that is too short relative to slow refresh/rotation increases the risk of expiration before a new pool can be built.
- Tokens and leases have separate max TTL limits; you must test forced token revocation **before** the lease expires.
- Backoff/jitter and re-login rate limits may be needed to avoid many replicas creating a burst of credentials simultaneously when Vault is flaky.

## 10. When Does the Dynamic Lease Mechanism Above Not Apply?

The word "rotation" appears across many Vault engines, but the semantics are not the same.

| Secret / Service Type | Renew the In-Use Value? | How to Obtain a New Set / Rotate? |
|---|---|---|
| **Database dynamic role** | Renew the **dynamic lease** if allowed | Re-read `database/creds/<role>` to receive a new user/password and lease |
| **AWS dynamic credentials** | Renew the lease depending on credential type/backend if supported | Request new credentials; update the AWS SDK client and verify old credentials are revoked |
| **Database static role** | Not treated as a dynamic user issuance with its own lease | Vault automatically rotates the password of a **fixed username** per `rotation_period`/`rotation_schedule` or admin action |
| **KV v1/KV v2** | No dynamic-secret lease to renew per read | Write a new version/value; the application refreshes its cache and coordinates with the issuer to revoke the old value |
| **PKI certificate** | Cannot extend `notAfter` of an already-signed X.509 certificate | Issue a new certificate, replace cert/key and TLS context; `CertificateContainer` can be used |
| **Transit encryption/signing** | Does not issue a lease per encrypt/sign call | Key version rotation is key administration; the application handles key versions/ciphertexts by design |

Specifically for **static database roles**, you can read `database/static-creds/<role>` to retrieve the current password of the fixed account. This is not the same as requesting a new database user. If the backend has rotated the password, the Java pool may need to replace connections even though the username did not change. Do not blindly attach `requestRotatingSecret("database/static-creds/...")` and assume it will have dynamic leases and events identical to `database/creds/...`.

For **KV**, if `lease_duration` appears, it has a different meaning from a dynamic lease and does not mean you can call `sys/leases/renew` to keep the key alive. For **PKI**, issuing a new certificate does not automatically replace certificates on open TLS connections; you must reload the SSL context and manage expiration/revocation in the consumer.

## 11. Policies and Permission Boundaries

Example policy for a service that should only receive dynamic credentials for a single role:

```hcl
path "database/creds/reporting-readonly" {
  capabilities = ["read"]
}
```

The application may need permissions on lease renew/revoke endpoints depending on Vault's ACL model and token configuration; verify required permissions with integration tests in a real environment rather than granting broad `sys/leases/*` or `sudo` access by default. Prefix-based or bulk lease revocation is a sensitive operational privilege and should not be granted to normal workloads.

To create a Database secrets engine role, the Vault backend itself must have permissions to create/revoke users in the database. Those are **Vault backend** credentials/permissions, distinct from the Java application's Vault token which only reads the allowed endpoint.

With Kubernetes/cloud IAM/AppRole, bind auth roles tightly to each workload/environment so each Vault session receives minimal policies. Never use a Vault root token or hardcode a static token in source code to work around renewal errors.

## 12. Error Handling and Resilience

| Scenario | Consequence | Application Action |
|---|---|---|
| L1 renewal succeeds | L1 remains valid | Update post-renewal TTL; keep consumer C1 |
| Renewal capped by TTL / non-renewable | Credential replacement needed soon | Schedule requesting L2 and prepare new pool |
| Vault temporarily unreachable during renewal | Latest state may be unknown | Bounded retry; keep old TTL safety deadline, raise alert |
| L1 revoked from Vault side | C1 may become invalid even while old TTL remains | Block new checkouts from old pool, re-login if needed, request new credential |
| Reading L2 succeeds but DB rejects C2 | New secret exists but cannot be used | Do not swap; inspect DB role/permissions/plugin, report error clearly |
| DB pool G2 initializes slowly | Potential service gap when G1 expires | Increase lead time, warm up pool, bound requests |
| Error event arrives after L3 already exists | Could wrongly invalidate current consumer | Check lease ID/generation before updating |
| Backend revocation of L1 fails | Old user may persist outside Vault | Alert security/operations, inspect irrevocable leases |
| Application shutdown | Container stops managing leases; token/lease may persist or be revoked per lifecycle | Choose an explicit cleanup policy; do not assume `stop()` immediately revokes all leases |

Do not retry infinitely every time a DB connection fails. A DB error could be caused by networking, overload, or schema issues; the application must distinguish credential authentication errors from connection errors before generating a flood of new users. Retrying business operations must preserve idempotency and transaction boundaries.

### Observability Without Leaking Secrets

Track renewal/rotation success and failure counts; remaining lease time; pool generation age; credential issuance latency; pool switch duration; authentication-related connection failures; last successful refresh timestamp; token re-login events; and Vault/backend health.

Use only bounded metric labels by application/role/event type. Never write `password`, raw `VaultResponse`, Vault tokens, IAM-signed JWTs, or full event objects into logs. `lease_id` is also sensitive internal metadata: keep it in memory for correlation and avoid exposing it in public logs or traces.

## 13. Integration Testing for Both Strategies

Unit tests can mock `VaultOperations` and listener events to verify the `PoolRotationCoordinator` contract. However, verifying real renew/revoke behavior requires a test Vault instance and a test PostgreSQL database managed by the Database secrets engine.

| Scenario | Expected Outcome |
|---|---|
| **Renew while lease is valid** | Same lease ID; actual TTL changes per Vault; no new pool created solely for renewal |
| **Hit max TTL limit** | Renewal cannot sustain L1 forever; rotating mode fetches L2 and initializes a new pool generation |
| **Renewable mode when lease expires** | Does not automatically turn into a re-request as rotating mode would |
| **Rotating mode receives L2** | Created/rotated event carries new payload; pool G2 passes health check and becomes active |
| **Invalid new credential or database temporarily down** | Does not swap to broken pool; readiness status reflects serviceability |
| **L1 revoked before TTL** | App detects the error, stops reusing C1 indefinitely; acquires new token/credential if permitted |
| **Late L1 callback arrives after L2** | Does not invalidate G2 thanks to lease ID/generation checks |
| **Multiple replicas** | Each instance manages its own scoped leases/pools; no accidental credential sharing |
| **KV/PKI** | Do not apply dynamic lease renewal to KV/certificates; test refresh/re-issuance separately |

In tests, shorten TTLs in the test environment to observe events without waiting too long. Also test **forced revocation before TTL**, not only natural lease expiration. Test accounts/leases/tokens must be cleaned up according to sandbox permissions and procedures; never run revocation operations against production.

### A State-Driven Test

```text
Given: L1 is valid, G1 is active, test DB reads/writes succeed.
When : L1 renewal is accepted by Vault.
Then : Lease ID is unchanged, G1 stays active, returned TTL is recorded.

Given: L1 can no longer be renewed soon, mode=rotating.
When : Vault returns L2/C2 and G2 health check succeeds.
Then : New checkouts use G2; G1 is drained and closed on schedule.

Given: G2 initialization fails or a newer L3 already exists.
When : An error/expiration callback for L2 is received.
Then : Broken pool is not used, G3 is not overwritten, metrics/alerts are emitted.
```

## 14. Hands-On Exercises

**Exercise A — Renewal Only:** Service `analytics-api` receives a dynamic DB lease with a 30-minute TTL that can be renewed up to a maximum of 2 hours. Lay out a timeline of three renewals and explain why after 2 hours the app cannot keep L1 forever. Choose `renewable` or `rotating` if the application must stay continuously available, and explain why.

**Exercise B — Non-Renewable Lease:** A role returns a valid `lease_id`, `lease_duration=900`, `renewable=false`. Design a schedule for requesting new credentials, pool warm-up, TTL safety margin, and error handling if Vault is unavailable before L1 expires.

**Exercise C — Transaction Failure During Pool Switch:** An application has 50 requests currently using G1 and receives event L2. Some transactions run for several minutes; L1 only has 45 seconds left. Explain the limits of draining G1, how to set transaction timeouts, and a safe error-handling strategy when the old credential expires before a transaction finishes.

**Exercise D — Choosing the Right Rotation Mechanism:** Four teams in an organization use (1) a dynamic DB role, (2) a static DB role, (3) a KV v2 API key, and (4) a PKI certificate. Describe the method for replacing existing credentials/obtaining new ones for each team, and identify which teams do not have a dynamic lease for `SecretLeaseContainer` to renew.

A satisfactory solution must clearly state **who owns the lease**, **renewal conditions**, **re-issuance conditions**, **the consumer switching mechanism**, **failure behavior**, and **testing evidence**.

## 15. Official References

- [Spring Vault — Credentials Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html): `SecretLeaseContainer`, `ManagedSecret`, events, tuning, session leases, and PKI.
- [Spring Vault — SecretLeaseContainer Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html): `requestRenewableSecret`, `requestRotatingSecret`, `renew`, and `rotate`.
- [Spring Vault — RequestedSecret Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/domain/RequestedSecret.html): the `renewable` / `rotating` modes.
- [Spring Vault — Lease Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/domain/Lease.html): lease ID, duration, and renewability.
- [HashiCorp Vault — Lease, Renew, and Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease): increment from current time, actual TTL, and lease revocation.
- [HashiCorp Vault — Tokens](https://developer.hashicorp.com/vault/docs/concepts/tokens): token TTL, renewal, revocation, and relationship to dynamic secret leases.
- [HashiCorp Vault — Database Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/databases): dynamic/static roles, credential issuance, and rotation.
- [HashiCorp Vault — Manage Dynamic Credential Leases](https://developer.hashicorp.com/vault/tutorials/db-credentials/manage-dynamic-leases): hands-on issuing, renewing, and revoking leases.
