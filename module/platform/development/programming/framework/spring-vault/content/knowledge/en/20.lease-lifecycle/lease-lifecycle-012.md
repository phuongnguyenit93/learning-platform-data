# Revoking Leases When No Longer Used in Spring Vault

## 1. Why Proactively Revoke Leases?

A Java application using **Spring Vault** may authenticate via AppRole, Kubernetes Auth, or certificates, and then use `VaultTemplate` to read KV secrets, invoke Transit encryption, retrieve PKI certificates, or obtain **dynamic credentials** from Vault. For many dynamic secrets, Vault issues a time-limited **lease**. The lease represents Vault's ongoing management of the issued credential's validity and revocability.

Real-world scenario: `order-service` receives a dynamic PostgreSQL account from `database/creds/orders-readonly` to run a data import job. Once the job finishes, no connections use this account anymore. If you merely wait for TTL to expire, the dynamic account stays alive unnecessarily. **Revoking the lease immediately when no longer needed** shrinks the credential's lifetime, cleans up resources, and limits exposure if a credential leaks.

This lesson belongs to the **Lease Lifecycle** chapter and focuses on a safe workflow: identify the exact lease → stop using the resource → ask Vault to revoke → verify state. After this lesson, you will be able to:

- Distinguish **dynamic secret** leases, Vault tokens, and static KV data.
- Know when to call `vault lease revoke` instead of `renew` or waiting out the TTL.
- Accurately revoke a single lease using Vault CLI, HTTP API, and Spring Vault `VaultTemplate`.
- Distinguish **queued revocation** from **completed synchronous revocation**.
- Understand how `SecretLeaseContainer` manages renewal, rotation, and secret lifecycle shutdown.
- Design ACLs, cleanup procedures, retries, and integration tests without affecting leases of other workloads.

## 2. What Is a Lease and When Does It Exist?

When a secret engine issues a dynamic credential, the response may contain:

```json
{
  "lease_id": "database/creds/orders-readonly/EXAMPLE_LEASE_ID",
  "lease_duration": 3600,
  "renewable": true,
  "data": {
    "username": "v-orders-EXAMPLE",
    "password": "<SECRET>"
  }
}
```

This is an **illustrative sample**, not output from a live environment. The `lease_id` field is the unique identifier the application must retain to invoke lease management APIs. `lease_duration` is the TTL in seconds at issuance; `renewable` indicates whether lease renewal can be requested. `data` contains the real credential, which must be kept inside protected memory or a secret provider.

| Resource Type | Has a lease for `sys/leases/revoke`? | Behavior to Remember |
|---|---|---|
| Database dynamic credentials | **Yes** | Vault uses the lease to manage and revoke the generated account |
| Dynamic cloud credentials | **Yes**, depending on engine/role | Vault revokes external permissions/keys at the target service |
| Dynamic secret from other engines | Depends on engine mechanics | Verify `lease_id` and revocability in engine documentation |
| Static KV v1/v2 | **No dynamic lease** | Never call `lease revoke` to delete/revert a KV entry |
| Transit encrypt/decrypt | Does not create dynamic secret leases for normal outputs | Transit keys have their own management APIs |
| PKI certificates | Depends on engine/role; many certs **have no lease** | Certificate revocation needs PKI mechanisms (serial/CRL/OCSP); do not assume a lease |
| Service tokens | Have their own token/TTL lifecycle | Token revocation uses `auth/token` APIs; can affect leases issued under the token |

**Do not infer a lease exists solely from `lease_duration`.** For example, KV may return a TTL value without issuing a revocable lease. For dynamic secrets, capture the actual `lease_id` from the response before acting.

### 2.1. How Do Revoke, Renew, and Expiry Differ?

- **Renew (`renew`):** requests extending secret validity while still in use and permitted by the backend.
- **Revoke (`revoke`):** asks Vault to end credential validity ahead of TTL because it is no longer needed or due to an incident.
- **Expiry (`expiry`):** Vault proactively queues expired leases for revocation; the application should stop using the credential.
- **Re-issuance / rotation:** fetches a new credential with a new lease; the application must switch connections to the new credential before cleaning up the old one.

HTTP-level success **does not always mean the credential vanished on the backend** if the operation was only **queued**. Vault supports a synchronous revocation mode to wait for completion, though already open connections still depend on the database or target system.

## 3. When Should a Lease Be Revoked Early?

Common appropriate moments:

1. **Job completion:** a short-lived worker finishes writing results, closes connections, and no longer needs the issued credential.
2. **Switch to new credential:** the new connection pool is ready and no requests remain on the old pool.
3. **Component shutdown:** an instance owning its own lease undergoes controlled shutdown.
4. **Privilege no longer needed:** an operator revokes a credential issued for temporary activity.
5. **Incident response:** suspected credential exposure requiring invalidation before TTL, per runbook.

Conversely, **do not revoke** when:

- Any connection, transaction, or asynchronous request still needs the credential.
- The lease is shared across multiple consumers without an ownership tracking mechanism.
- You only know a path prefix and have not verified which specific leases belong to your cleanup scope.
- You have not replaced the old credential yet while the system needs to maintain availability.

**Ownership principle:** only the lease owner or an authorized cleanup service decides when to revoke. One service must never revoke another application's lease simply because it knows its `lease_id`.

## 4. Safe Revocation Workflow

```mermaid
flowchart TD
  A["Receive dynamic secret + lease_id"] --> B["Use resource within TTL"]
  B --> C{"Any requests/connections still using credential?"}
  C -- "Yes" --> B
  C -- "No" --> D["Stop dispatching new work, cancel renew schedule"]
  D --> E["Close pool/connections and release resources"]
  E --> F["Revoke exact lease_id"]
  F --> G{"Backend outcome?"}
  G -- "Processed" --> H["Verify via lease lookup and permission check"]
  G -- "Error / uncertain" --> I["Record, look up, bounded retry"]
  I --> F
  H --> J["Purge credential from application cache"]
```

The order here matters: **stop using → close resources → revoke**. If the pool still holds live connections, revocation can cause mid-transaction SQL errors. If the application keeps running a lease renewal timer while another thread revokes, a race condition or unexplained renewal failure will occur.

A sound cleanup plan tracks:

- **Lease owner:** which instance/job was issued the credential.
- **Lease ID:** specific identifier; distinct from a role name like `orders-readonly`.
- **Resource handle:** connection pool, database session, cloud SDK client, or object holding the credential.
- **Expiration time:** derived from TTL to detect secrets that expired naturally before cleanup.
- **Cleanup state:** `ACTIVE → DRAINING → REVOKING → REVOKED` or `REQUIRES_RECONCILIATION` on failure.

For resources with multiple users, revoke only when the reference count drops to 0 and all active operations finish. If multiple instances share a lease, use a shared ownership coordinator or switch to one lease per instance.

## 5. Preparing a Test Environment

Examples below assume an **isolated test Vault** configured by an administrator:

| Component | Example Value |
|---|---|
| Vault URL | `https://vault-test.internal:8200` |
| Database secrets engine | `database/` |
| Dynamic role | `orders-readonly` |
| Credential issuance endpoint | `database/creds/orders-readonly` |
| Demo lifetime | E.g., 30–60 minutes depending on role config |
| PostgreSQL | Test database containing no real data |

Creating an appropriately scoped database role requires connecting Vault to PostgreSQL and configuring issuance/revocation statements, which is the responsibility of the **test environment administrator**. This lesson does not connect to production databases or apply broad admin permissions. If the environment lacks a dynamic role, configure an isolated DB fixture before running revocation examples.

Use the Vault CLI with a verified HTTPS endpoint and a token authorized to **read dynamic credentials** to issue a test secret:

```bash
# May print username/password; run only in a protected test terminal.
vault read database/creds/orders-readonly
```

Sample output:

```text
lease_id         database/creds/orders-readonly/EXAMPLE_LEASE_ID
lease_duration   30m
lease_renewable  true
username         v-orders-EXAMPLE
password         <SECRET>
```

Capture the **actual lease ID** from the response securely via the test harness and pass that exact lease to cleanup. Never write passwords, tokens, connection strings, or raw responses into source code, tickets, or CI artifacts.

## 6. Revoking a Single Lease with Vault CLI

For a specific lease just issued by the test, inject `LEASE_ID` via the test harness:

```bash
# Inspect state before cleanup, when token has lookup permission:
vault lease lookup "$LEASE_ID"

# Revoke only that specific lease and wait for backend completion:
vault lease revoke -sync "$LEASE_ID"
```

Meaning:

- `vault lease revoke <lease-id>` asks Vault to process **a single lease**.
- The `-sync` flag requests synchronous execution and returns only when Vault completes or errors; omitting it allows Vault to **queue revocation asynchronously**.
- `vault lease lookup` tells whether the lease still exists, callable only if the token has permission. After revocation, lookup may report not found; combine this signal with backend verification.
- Never display lease ID values on public dashboards if operational rules protect resource identifiers.

For database credentials, after revoking and confirming success, test with a **new connection** that the old test username/password can no longer log in. Depending on the database and how the plugin cleans up accounts, **previously established connections may not close immediately**; hence the workflow must close the pool on the application side.

### 6.1. Avoiding Bulk and Force Operations

Vault also supports:

```text
vault lease revoke -prefix database/creds/orders-readonly
vault lease revoke -force -prefix database/creds/orders-readonly
```

**These illustrate commands to recognize, not recommended practice.** `-prefix` can revoke **many leases across many instances**; `-force` removes leases from Vault even when backend revocation fails, leaving external resources active while Vault stops tracking them. Bulk/force APIs require `sudo` capabilities and belong strictly to approved operational runbooks, never normal application cleanup.

## 7. HTTP API: Revoke and Lookup

Per the Vault HTTP API, revoking a lease by ID uses:

```http
POST /v1/sys/leases/revoke
X-Vault-Token: <AUTHORIZED_TOKEN>
Content-Type: application/json

{
  "lease_id": "database/creds/orders-readonly/EXAMPLE_LEASE_ID",
  "sync": true
}
```

With `sync=true`, Vault processes the request synchronously; if the backend fails to revoke, Vault can return an error and retain the lease for further handling. With the default `sync=false`, the request may only enqueue the work. **Never mark cleanup complete solely based on HTTP 2xx from an asynchronous request.**

Lease lookup uses:

```http
POST /v1/sys/leases/lookup
X-Vault-Token: <AUTHORIZED_TOKEN>
Content-Type: application/json

{"lease_id": "database/creds/orders-readonly/EXAMPLE_LEASE_ID"}
```

Lookup output before revocation may include `issue_time`, `expire_time`, `ttl`, and `renewable`. After revocation, a missing lease may mean it was processed or expired naturally. To be certain the credential is disabled at the destination, verify the **target backend**, such as attempting a new PostgreSQL connection with the old credential in an isolated fixture.

In real applications, do not shell out to `curl` with tokens or passwords for verification; let `VaultTemplate` send requests over configured TLS connections and protect test outputs.

## 8. Java: Revoking Leases with `VaultTemplate`

Assume Spring Vault is configured with the Vault endpoint, workload authentication, TLS, and a valid `VaultTemplate`. The example below separates **fetching the lease ID** from **revoking the lease** to avoid touching app-managed DB connections directly.

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class DynamicLeaseService {

    private static final String CREDENTIALS_PATH =
            "database/creds/orders-readonly";

    private final VaultOperations vault;

    public DynamicLeaseService(VaultOperations vault) {
        this.vault = vault;
    }

    public LeaseHandle issueForJob() {
        VaultResponse response = vault.read(CREDENTIALS_PATH);

        if (response == null
                || response.getLeaseId() == null
                || response.getLeaseId().isBlank()) {
            throw new IllegalStateException(
                    "Vault did not return a dynamic-secret lease");
        }

        // Return metadata only; never put passwords into logs or this record.
        return new LeaseHandle(
                response.getLeaseId(),
                response.getLeaseDuration(),
                response.isRenewable());
    }

    public void revokeWhenUnused(String leaseId) {
        if (leaseId == null || leaseId.isBlank()) {
            throw new IllegalArgumentException("Missing lease ID");
        }

        // Revoke only the exact lease ID verified by the owner.
        vault.write("sys/leases/revoke", Map.of(
                "lease_id", leaseId,
                "sync", true));
    }

    public record LeaseHandle(
            String leaseId, long ttlSeconds, boolean renewable) {}
}
```

**Important limitation of this snippet:** `issueForJob()` illustrates **extracting lease metadata from a response**; it does not pass username/password to a DB connection layer and is not a complete datasource provisioning example. In production, a dedicated component receives the credential securely, creates the connection pool, and ties `leaseId` to the exact pool/job lifecycle.

Coordination example when a job ends:

```java
// Orchestration pseudocode assuming pool/job was created safely.
job.stopAcceptingNewWork();
job.awaitInFlightTasks();
connectionPool.close();  // Close all connections and block new ones.
leaseService.revokeWhenUnused(leaseId);
job.clearCachedCredential();
```

Note: `stopAcceptingNewWork`, `awaitInFlightTasks`, and `clearCachedCredential` are **application pseudocode**, not Spring Vault APIs. Calling `revokeWhenUnused` may throw an exception if Vault denies permission, the backend fails, or connectivity drops; the caller should record `REQUIRES_RECONCILIATION` and avoid prematurely marking cleanup successful.

### 8.1. Avoid Confusing `VaultTemplate` Permissions

A token permitted to read `database/creds/orders-readonly` **does not automatically** hold `update` permission on `sys/leases/revoke`. You can separate two identities:

- **Workload identity**: reads credentials for the job only.
- **Cleanup identity/service**: holds appropriate permission to revoke leases by owner-verified ID.

Do not automatically attach broad admin permissions to every workload. The system revoke API has real effects on active leases; control callers, inputs, and auditing.

## 9. `SecretLeaseContainer` in Spring Vault

For dynamic secrets needing automatic renewal/rotation, Spring Vault provides `SecretLeaseContainer`. This component registers `RequestedSecret`, fetches secrets, manages renew or rotate per TTL, and emits lifecycle events to the application.

Conceptual configuration for a secret refreshed while the application runs:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.lease.SecretLeaseContainer;
import org.springframework.vault.core.lease.domain.RequestedSecret;

@Configuration
public class LeaseManagementConfiguration {

    @Bean
    SecretLeaseContainer databaseSecretLeases(VaultOperations vault) {
        SecretLeaseContainer leases = new SecretLeaseContainer(vault);
        leases.addRequestedSecret(
                RequestedSecret.renewable("database/creds/orders-readonly"));
        return leases;
    }
}
```

When Spring manages the container, it follows its own initialization and shutdown lifecycle; fetching secrets, scheduling renewals, emitting events, and cleanup must align with the actual Spring configuration. **Never let a container own a lease while simultaneously running an independent renew/revoke timer for that exact lease**, as two control loops will collide.

Distinguishing lifecycle APIs per Spring Vault Javadoc:

| Method | Meaning |
|---|---|
| `start()` | Starts fetching secrets, emitting events, and managing leases as configured |
| `stop()` | Stops renew/rotate tasks and event emission; **does not automatically revoke active leases** |
| `destroy()` | Closes container, halts renewals, and **revokes leases managed by the container** |
| `renew(requestedSecret)` | Requests renewal of a registered secret when valid |
| `rotate(requestedSecret)` | Requests secret rotation per the registered container model |

**Operational trap:** calling only `stop()` at shutdown and assuming credentials outside Vault have been invalidated is incorrect. If you want leases cleaned up on application shutdown, establish who owns the container lifecycle and ensure Spring invokes `destroy()` as expected. Inside a Spring context, avoid calling `destroy()` manually from multiple places or instantiating manual containers outside bean management.

If the project uses **Spring Cloud Vault** to manage dynamic secret lifecycles automatically, read the lifecycle configuration provided by your version. Do not install a second `SecretLeaseContainer` on the same secret path when Spring Cloud Vault already manages those leases.

## 10. Permissions, Tokens, and Lease Relationships

Leases do not exist independently of the **tokens and policies** that issued them:

- The workload token must have appropriate permissions to obtain dynamic secrets.
- Tokens have their own TTLs. When a token is revoked or expires, linked leases may be revoked per Vault's token/lease hierarchy.
- Service tokens and batch tokens have different lease-relationship semantics; when using batch tokens, account for remaining TTL caps and parent ties.
- Revoking a specific lease by ID requires the corresponding Vault permission. `sys/leases/revoke` is sensitive because the endpoint accepts arbitrary IDs; guard it behind an authorized identity and ownership checks.
- Revoking a **secret lease** does not revoke the entire **login token**; conversely, revoking a **parent token** can affect many child tokens and leases.

Illustrative policies for two separated roles:

```hcl
# Policy for workload fetching database credentials.
path "database/creds/orders-readonly" {
  capabilities = ["read"]
}

# Policy for independent cleanup service, granted only with ownership controls.
path "sys/leases/revoke" {
  capabilities = ["update"]
}

# Grant only when cleanup service needs lease lookup and is approved.
path "sys/leases/lookup" {
  capabilities = ["update"]
}
```

These are **sample policy snippets**, not a recommendation to bundle all three paths into one role. Access to `sys/leases/revoke` must be gated by identity and cleanup workflows because the path itself does not restrict callers to a specific job's leases. Never grant `sudo` on `revoke-prefix`/`revoke-force` to ordinary applications.

## 11. Error Handling and Cleanup Reconciliation

| Symptom | What to Investigate | Action |
|---|---|---|
| Vault returns `403` on revoke | Token lacks policy or already expired | Verify cleanup identity, token, and capabilities; never grant wildcards carelessly |
| Lease lookup reports non-existent | Already revoked, expired naturally, wrong ID, or wrong namespace | Cross-check lease ID, job owner, audit logs, and backend; separate from permission errors |
| HTTP revoke returns `2xx` yet credential still works | Default revocation may be queued, or backend still has existing connections | Use `sync=true` when completion confirmation is needed; verify new connections and close old pool |
| Synchronous revoke returns backend error | Vault failed to revoke credential on target secret engine | Keep reconciliation-needed status, log sanitized error, handle per runbook |
| Renew occurs concurrently with revoke | Scheduler still drives a stopped lease | Cancel renew when entering `DRAINING`; maintain a single lifecycle owner |
| Credential still in cache/pool | App didn't clear cache or close resources | Drain and close pool; never dispatch new requests with old credential |
| Accidentally revoked multiple leases | Used `-prefix` or wrong ID input | Revoke by single ID only; restrict permissions and verify owner |
| Vault unreachable / timeout | Revocation outcome unknown | Look up again once network recovers; bounded retry, never report false success |
| Revocation failed yet force-deleted lease | Vault may lose tracking of still-active credential | Never use force in routine cleanup; escalate to operations |

### 11.1. Retries and Idempotency

When calling `revoke` results in a timeout, the application **does not know for sure** whether Vault processed the request. Do not retry infinitely or treat every error as "already revoked." A safe mechanism:

1. Set cleanup status to `REVOKING` and persist ID + owner in an appropriately secured metadata store.
2. Attempt revoking the **exact lease ID** with `sync=true`.
3. On success, mark `REVOKED` after performing the appropriate verification step.
4. On timeout/5xx, look up the lease and check backend state when possible; retry the same lease ID with bounded backoff.
5. If the lease is gone yet the backend reports the credential still works, escalate to operations as a possible revocation failure or incomplete plugin cleanup.

Once a lease has expired naturally or already been revoked, a second revoke call may return a not-found error or differ by endpoint/version. **Build idempotency at the cleanup workflow layer**; never assume Vault always returns 2xx for repeated calls.

### 11.2. Observability and Log Security

Track `lease_issued`, `lease_renewed`, `lease_revoke_requested`, `lease_revoke_completed`, `lease_revoke_failed`, synchronous revoke latency, count of leases requiring reconciliation, and elapsed time from usage stop to revocation.

Never write dynamic usernames/passwords, Vault tokens, secret-bearing bodies, or raw `vault read` output into logs/metrics/traces. When incident tracking is needed, log the **internal job ID** or a suitably masked/hashed reference; lease IDs are also operational metadata whose exposure should be limited.

## 12. Integration Testing on Isolated Vault and Database

Reliable testing requires a test Vault with a database secrets engine connected to a test PostgreSQL, a dedicated dynamic role, and appropriate cleanup policies. Never test revocation against production credentials or leases.

### 12.1. Core Scenario

1. **Issue:** use a test role to read `database/creds/orders-readonly`; keep `lease_id`, `lease_duration`, and `renewable` in memory without logging the password.
2. **Access:** open a new connection to test PostgreSQL using the issued credential and verify an appropriate `SELECT` works.
3. **Drain:** stop the job, await transaction completion, close the pool; verify no thread still uses the credential.
4. **Revoke:** use the cleanup identity to send `POST /sys/leases/revoke` with the exact `lease_id` and `sync=true`.
5. **Verify:** lookup shows the lease is gone (or processed), then test a **new connection** with the old credential and verify login fails.
6. **Cleanup:** purge the credential from the runner cache and release fixture tokens and test data per test policy.

### 12.2. Additional Case Matrix

| Case | Scenario | Expected Result |
|---|---|---|
| L1 | Revoke exact lease after job finishes | Synchronous revocation succeeds; credential cannot open new connections |
| L2 | Token can read dynamic secret but lacks revoke permission | Revoke API rejected; no out-of-scope side effects |
| L3 | Revoke with wrong ID or already-expired lease | Verification and reconciliation workflow; never blindly mark success |
| L4 | Queued revoke checked immediately by job | Never conclude backend cleaned up merely because request succeeded |
| L5 | Vault/backend returns 5xx or timeout | Bounded retry; record state for reconciliation |
| L6 | Pool still holds in-flight connections | Cleanup waits/drains before revoking |
| L7 | `SecretLeaseContainer.stop()` | Stops scheduling; active leases remain |
| L8 | `SecretLeaseContainer.destroy()` | Container stops and requests revocation of owned leases |
| L9 | Revoke fixture's parent token | Verify expected impact on child tokens and attached leases |
| L10 | KV v2 read without dynamic `lease_id` | Do not call lease revoke API for KV secret |
| L11 | Multiple running instances, each with its own lease | Only the terminating instance's lease is revoked |
| L12 | Race between renew and revoke | Single lifecycle owner; never reuse lease once draining starts |

Use JUnit/Testcontainers to spin up test PostgreSQL and an appropriately configured test Vault. In Java tests, reserve mocked `VaultOperations` strictly for request-mapping unit checks; **real integration tests are mandatory** to prove credentials are disabled at the database. Never just assert `vault.write(...)` was called, because that does not verify Vault and its plugin actually processed the lease.

## 13. Summary of Operational Decisions

| Question | How to Handle |
|---|---|
| Does this secret have a `lease_id`? | If not, do not use `sys/leases/revoke`; identify the right engine/API |
| Is the job still using the credential? | If yes, do not revoke yet; drain resources first |
| Cut credential immediately or wait for expiry? | Revoke a specific lease once unneeded and authorized |
| Need confirmation the backend finished? | Use `sync=true` and check outcome; consider existing connections |
| Is Spring Vault using `SecretLeaseContainer`? | Let the container own renewal/rotation; distinguish `stop` and `destroy` |
| Lease revocation failed? | Reconcile by lease ID, backend, and audit logs; bounded retry |
| Need bulk revocation or force? | Follow a dedicated admin runbook only, as blast radius exceeds one job |

**Self-check question 1:** An app reads a KV v2 secret that has `lease_duration` but an empty `lease_id`. Should it call `vault lease revoke`?

**Answer:** No. Static KV does not issue dynamic leases to revoke this way.

**Self-check question 2:** After sending `POST /sys/leases/revoke` without `sync=true`, the API returns 2xx. Can you assume the backend already revoked the credential?

**Answer:** Not necessarily. The default request may be queued; use synchronous mode or verify backend state directly.

**Self-check question 3:** Does calling `SecretLeaseContainer.stop()` in Spring Vault proactively revoke all active leases?

**Answer:** No. `stop()` halts renewal/rotation. Only `destroy()` handles revoking leases managed by the container.

## 14. References

- [Vault: Lease, Renew and Revoke](https://developer.hashicorp.com/vault/docs/concepts/lease)
- [Vault HTTP API: /sys/leases](https://developer.hashicorp.com/vault/api-docs/system/leases)
- [Vault CLI: lease revoke](https://developer.hashicorp.com/vault/docs/commands/lease/revoke)
- [Vault: Tokens and lease relationships](https://developer.hashicorp.com/vault/docs/concepts/tokens)
- [Spring Vault: Credentials Rotation and SecretLeaseContainer](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html)
- [Spring Vault: SecretLeaseContainer Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html)

**Takeaway:** in Spring Vault, a lease should be revoked when **its owner has finished using the dynamic credential**. Use the exact `lease_id`, close resources and halt renewals, choose synchronous revocation when backend confirmation is required, and handle failures via clear reconciliation. For leases owned by `SecretLeaseContainer`, respect the container's lifecycle to avoid duplicate revocations or orphaned credentials.
