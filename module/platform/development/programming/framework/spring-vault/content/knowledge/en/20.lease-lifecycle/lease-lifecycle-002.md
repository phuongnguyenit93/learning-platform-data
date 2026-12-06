# Distinguishing a Dynamic Secret Lease from KV's Suggested TTL

## 1. Why Do Two Things Have a TTL Yet Completely Different Lifecycles?

In the **Lease Lifecycle** chapter of **Spring Vault**, a common mistake is seeing `lease_duration` or a lifetime in a **HashiCorp Vault** response and concluding that every secret can be `renew`ed and `revoke`d the same way. In reality, a **dynamic secret with a real lease** differs fundamentally from a **value stored in the KV secrets engine**. With KV, the duration field can merely be a **hint for readers**; it does not prove Vault created a revocable lease that automatically deletes the secret.

This difference directly affects Java applications using `VaultTemplate` / `VaultOperations`, `SecretLeaseContainer`, caching, and rotation workflows. It also determines whether the application has to manage an account Vault created in PostgreSQL or AWS, or simply refresh a static API key stored in KV.

**After this lesson, you will be able to:**

1. Read `lease_id`, `lease_duration`, and `renewable`, and distinguish a valid lease from an advisory TTL hint.
2. Explain the lifecycle of a dynamic secret, including the effects of renewal, revocation, token revocation, and target-system failures.
3. Distinguish KV v1/KV v2, data versions, KV v2 version deletion timing, and Java-side cache TTL.
4. Choose the right Spring Vault approach: lease management for dynamic secrets and a separate refresh policy for KV.
5. Design testing and operations without relying on false assumptions about TTL.

> **Key principle:** A positive `lease_duration` field is not enough to prove a secret has a dynamic lease. Check the engine type, actual `lease_id`, `renewable`, and backend semantics.

## 2. Definitions: Real Lease, TTL, and TTL Hint

### What Is a Dynamic Secret Lease?

A **lease** is a lifecycle relationship managed by Vault for an issued secret. When reading dynamic credentials from `database/creds/<role>`, Vault can create a user/password in the database and return:

- `lease_id`: lease identifier so Vault can track, renew, or revoke it.
- `lease_duration`: lease lifetime, usually in **seconds**.
- `renewable`: whether the backend and policy allow attempting a renewal.
- `data`: secret contents such as `username` and `password`; never include them in logs.

When a lease expires or is revoked, Vault instructs the backend to revoke the corresponding credential. Disabling/deleting it in a database or cloud is an external operation outside Vault, which can take time and can fail. Copies of the credential in RAM, on disk, in pools, or in other clients do not vanish automatically.

### What Is KV's Suggested TTL?

**KV** is a store of static/versioned values written by humans or workloads. Vault does not create accounts from KV, nor does it issue a dynamic lease each time you read a key. For some KV responses—particularly KV v1 depending on version/configuration—the `lease_duration` field can mean *a recommended duration for which a client should cache the data before re-reading*.

For example, a KV secret with a suggested TTL of 3600 seconds means **the application can choose to re-read it after one hour**. It does **not** automatically mean:

- Vault will delete the key after one hour.
- The API key inside KV will expire on the partner system after one hour.
- There is a lease ID to call `sys/leases/renew` or `sys/leases/revoke`.
- A new value will be pushed to the JVM as soon as an operator replaces the secret.

With **KV v2**, read responses typically have an empty `lease_id`, `lease_duration=0`, and `renewable=false`. Metadata about **version** and version deletion time is a separate mechanism and does not turn KV into a leased dynamic secret.

### Comparison Table

| Criterion | Dynamic Secret with Lease | KV Secret and Suggested TTL |
|---|---|---|
| Secret source | Backend generates credentials on demand, e.g., Database/AWS secrets engine | Pre-stored value in KV v1/v2 |
| Example path | `database/creds/reporting-readonly` | `secret/data/payments/prod/gateway` (KV v2 API) |
| `lease_id` | Usually non-empty; identifies a real lease | Usually empty; no dynamic lease to manage |
| `lease_duration` | Lease TTL per backend/policy | May be a hint in KV v1; KV v2 usually returns 0 |
| `renewable` | May be `true` or `false` depending on credential type | Usually `false` |
| When TTL expires | Vault handles lease expiry/revocation and may invalidate the external credential | KV value remains until updated/deleted via KV mechanisms |
| When lease is revoked | Can revoke the credential via the backend | Cannot use lease revoke to "delete a KV key" if no lease exists |
| Value changes | Usually generates a new credential/lease | Writes the KV key again; KV v2 creates a new version |
| Java-side cache | Must tie into lease and rotation plans | Cache TTL chosen by the application; requires refresh/invalidation |

**Note:** `renewable=false` also does **not mean** "no lease": many dynamic secrets have real leases that simply cannot be renewed. Reliable indicators are engine semantics and lease ID, not a single boolean.

## 3. Reading JSON Responses Correctly

### 3.1. Dynamic Database Credentials Response

An illustrative Vault response when reading `database/creds/reporting-readonly`:

```json
{
  "request_id": "example-request",
  "lease_id": "database/creds/reporting-readonly/example-lease",
  "lease_duration": 1800,
  "renewable": true,
  "data": {
    "username": "v-reporting-example",
    "password": "<REDACTED>"
  }
}
```

Here, Vault issued a lease for **30 minutes**. You can use the lease ID to renew/revoke **if policy and backend allow**. Do not infer that renewal is guaranteed to extend by the full requested seconds: Vault may cap it by role, mount, max TTL, or token lifetime.

### 3.2. KV v1 Response with Suggested TTL

An **illustrative semantics example** of KV v1:

```json
{
  "request_id": "example-request",
  "lease_id": "",
  "lease_duration": 3600,
  "renewable": false,
  "data": {
    "partnerApiKey": "<REDACTED>"
  }
}
```

In this case `lease_duration=3600` is a value the application can reference when deciding **when to re-read**, while `lease_id=""` indicates no dynamic lease ID was issued. The value `3600` is illustrative only; actual responses depend on the backend and Vault configuration. Even if the application completely ignores the hint, Vault **does not automatically revoke the partner API key** based on that field.

### 3.3. KV v2 Response

KV v2 returns data and metadata in a nested HTTP API structure, for example:

```json
{
  "lease_id": "",
  "lease_duration": 0,
  "renewable": false,
  "data": {
    "data": {
      "partnerApiKey": "<REDACTED>"
    },
    "metadata": {
      "version": 5,
      "created_time": "2026-11-25T09:00:00Z",
      "deletion_time": "",
      "destroyed": false
    }
  }
}
```

`version=5` is the version of the key in KV v2, **not a lease number**. `deletion_time` and `destroyed` reflect *version* state, not token or lease expiration. When using Spring Vault with `opsForKeyValue("secret", KeyValueBackend.KV_2)`, the library handles the KV v2 JSON layer to return data through a more convenient API; do not unwrap the HTTP structure manually for every use case.

### 3.4. Classification Rule

```mermaid
flowchart TD
    A["Receive response from Vault"] --> B{"Which engine?"}
    B -->|"Database / AWS dynamic"| C["Check lease_id, TTL, and renewable"]
    C --> D{"Valid lease_id?"}
    D -->|"Yes"| E["Manage lease + credential rotation"]
    D -->|"No"| F["Check config/endpoint type<br/>do not auto-renew by default"]
    B -->|"KV v1 / KV v2"| G["Do not treat lease_duration<br/>as a dynamic lease"]
    G --> H["Design cache, refresh,<br/>KV versions, and rotation"]
```

Do not build a generic function `if (lease_duration > 0) renewSecret()`. That function will misinterpret KV v1 and miss non-renewable dynamic credentials.

## 4. Timeline: Two Secrets Both Showing "30 Minutes" Yield Different Outcomes

Suppose a Java service reads two secret types at 10:00:

- The Database engine creates user `v-readonly` with a **30-minute lease TTL**.
- KV v1 holds a partner API key and returns a **30-minute hint**.

| Timestamp | Dynamic Database Credential | KV Secret |
|---|---|---|
| 10:00 | Vault creates user; lease L lives until ~10:30 unless renewed/revoked | Vault returns key value and a 30-minute hint |
| 10:15 | App can renew L if lease is renewable and policy permits | Operator may update KV; app may still be using cached copy |
| 10:30 | If L expires, Vault starts revoking the user via backend | KV key does not vanish due to hint; app **should** validate cache/re-read per policy |
| 10:35 | App needs another credential if user was revoked | App may read new version, or old version if key wasn't changed |
| Any time | Operator revokes token owning L, which may cascade-revoke L even before TTL ends | Revoking token only blocks new requests with that token; data in KV remains |

```mermaid
sequenceDiagram
    participant App as Spring Vault client
    participant Vault as HashiCorp Vault
    participant DB as PostgreSQL
    participant Partner as Partner API
    App->>Vault: GET database/creds/reporting-readonly
    Vault->>DB: Create temporary user
    Vault-->>App: username/password, lease_id=L, ttl=1800
    App->>Vault: GET secret/data/payments/prod/gateway
    Vault-->>App: partner API key, no dynamic lease
    Note over Vault: KV version may be overwritten
    Note over DB: Lease expires or is revoked early
    Vault->>DB: Revoke user (backend-dependent)
    App->>Partner: Call using cached KV key
    Note over App: Cache changes only when app refreshes/invalidates
```

A TTL hint does not guarantee the partner accepts the key for exactly 30 minutes; key validity is decided by the **key issuer**. If the application keeps using an old key after the partner has revoked it, requests will fail even though KV still stores that value.

## 5. Why Can a Dynamic Lease Be Revoked Before Its TTL?

A dynamic lease depends on Vault policies, the owning token's state, the backend, and operational conditions. Common scenarios include:

1. **Owning token is revoked:** For standard service tokens, Vault revokes leases attached to the token; child tokens and their leases may also be cascade-revoked down the token tree.
2. **Lease is directly revoked:** An operator with permission calls `vault lease revoke <lease-id>` or the corresponding API without necessarily revoking the token.
3. **Token expires or hits its lifetime limit:** May trigger revocation of associated leases according to ownership relationships.
4. **Secrets engine/role changes:** Updated configuration and policies can affect the next renewal, issuance of new credentials, or revocation workflows.
5. **Backend-specific limits:** A database user can be disabled in the target system for reasons outside Vault.

There is no guarantee that the actual database credential disappears **at the exact instant** Vault receives a revoke command: the plugin may hit a connection error or the backend may lag. If Vault reports a lease failed to revoke cleanly, operations must inspect the target system's state and follow the runbook. Copies of `username/password` in the JVM are not automatically wiped either.

For **batch** tokens or orphan tokens, lease relationships differ from a normal **service token** tree. Therefore, when determining cascade revocation scope, inspect token type, parent relationships, and actual leases rather than guessing from TTL alone.

## 6. KV Has Versions and Deletion Times, Not Leases

KV v2 adds version history mechanisms and data protection options:

| KV v2 Mechanism | Purpose | Is It Like a Dynamic Lease? |
|---|---|---|
| `version` | Numbers each write of a KV v2 value | No; version identifies stored data revisions |
| `created_time` | Timestamp when the version was written | No; not a dynamic credential issuance time |
| `max_versions` | Limits the number of retained versions for a key | No; manages history, not external accounts |
| `delete_version_after` | Specifies duration after which a version may be **soft-deleted** per KV v2 policy | No; a version deletion policy, does not issue a lease ID |
| `deletion_time` | Timestamp when the version was marked or scheduled for deletion | No; no lease renewal |
| `destroyed` | Whether the version's data has been permanently destroyed | No; separate from token revocation |
| `cas_required` | Enforces check-and-set on writes to avoid overwriting the wrong version | No; relates to write concurrency control |

### `delete_version_after` Is Easily Misunderstood

Suppose KV v2 is configured with `delete_version_after="24h"`: this is a policy governing when a **version is soft-deleted** after being written, subject to mount/key configuration limits. It does not mean:

- The partner-issued API key automatically expires after 24 hours.
- Each read issues a 24-hour lease.
- The application can call `sys/leases/renew` to extend version retention.
- Cached data on the client is cleared from the JVM by Vault after 24 hours.

*Soft delete* also differs from permanent `destroy` under KV v2 semantics; undelete operations have specific conditions. When building a rotation workflow, you must understand new/soft-deleted/destroyed versions, but do not treat those states as the TTL of a credential issued by another engine.

### KV Does Not Manage Credential State on External Systems

If KV holds a partner-issued API key, running `vault kv put` with a new value only replaces the **stored value**. The old key may still work at the partner until the organization actually revokes it; the new key might not yet be activated by the partner. Rotation workflows must coordinate with the target system:

1. Issue the new credential at the partner or owning system.
2. Write the new KV version through an authorized workflow.
3. Refresh Java caches/instances to use the new credential.
4. Verify downstream services succeed using the new credential.
5. Revoke the old credential on the target system after an appropriate overlap window.

KV versioning lets you record changes and roll back per policy, but an older version may contain a credential already revoked elsewhere. "Readable old version" does not mean "still-valid credential."

## 7. Choosing the Spring Vault Mechanism by Secret Type

### 7.1. Reading KV v2 via `VaultOperations`

For a static API key, use `VaultKeyValueOperations` instead of asking `SecretLeaseContainer` to renew a nonexistent lease:

```java
import java.util.Map;

import org.springframework.stereotype.Component;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

@Component
public final class PartnerApiKeyProvider {
    private final VaultOperations vault;

    public PartnerApiKeyProvider(VaultOperations vault) {
        this.vault = vault;
    }

    public String load() {
        VaultResponse response = vault
            .opsForKeyValue("secret", KeyValueBackend.KV_2)
            .get("payments/prod/gateway");

        Map<String, Object> data =
            response == null ? null : response.getData();
        if (data == null || !(data.get("apiKey") instanceof String)
                || ((String) data.get("apiKey")).isBlank()) {
            throw new IllegalStateException(
                "Missing gateway API key in KV");
        }
        return (String) data.get("apiKey");
    }
}
```

Example details:

- `"secret"` is the **KV v2** mount name. `"payments/prod/gateway"` is the logical path, without the `data/` segment.
- The `apiKey` field is the application's internal schema. If the key is missing or has the wrong type, fail closed and report a configuration error; do not substitute a dummy value.
- `load()` performs a fresh read on every call. If business requirements call for caching, wrap it in a provider with explicit TTL/refresh and thread-safe access.
- Do not write responses or plaintext secrets into logs, tracing, or client-facing exceptions.

### 7.2. Managing Dynamic Secrets with `SecretLeaseContainer`

For dynamic database credentials, Spring Vault provides `SecretLeaseContainer` to track leases and handle renew/rotate operations. Example configuration where the application manages lifecycle:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.TaskScheduler;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.lease.SecretLeaseContainer;

@Configuration
class DatabaseLeaseConfiguration {

    @Bean
    SecretLeaseContainer databaseLeaseContainer(
            VaultOperations operations, TaskScheduler scheduler) {

        SecretLeaseContainer leases =
                new SecretLeaseContainer(operations, scheduler);

        // Dynamic credentials must be refreshed according to the lease lifecycle.
        leases.requestRotatingSecret(
                "database/creds/reporting-readonly");

        // The application needs listeners to handle new credentials
        // and swap the datasource/pool before serving traffic.
        return leases;
    }
}
```

The code above illustrates configuring the lease management container. In a real application, register listeners before the container starts/initializes, let Spring manage its lifecycle, avoid creating two containers for the same lease, and wire in a mechanism to swap the **database connection pool** on issuance/rotation events.

Key distinctions:

| API / Component | Use For | Do Not Use For |
|---|---|---|
| `VaultOperations.opsForKeyValue(..., KV_2)` | Reading/writing KV v2 with logical paths and data schemas | Renewing a nonexistent dynamic lease |
| `SecretLeaseContainer` | Tracking, renewing, or rotating secrets with appropriate leases | Treating every KV response with `lease_duration` as a dynamic secret |
| `LifecycleAwareSessionManager` | Managing Vault authentication tokens, renewing/re-logging in as allowed | Renewing all leases or replacing DB pools automatically |
| `SessionLeaseContainer` (when supported by integration) | Coordinating session lifecycle and secret lease lifecycle | Replacing the work of switching clients/pools to new credentials |
| Application cache | Reducing KV read frequency and bounding staleness per business needs | Asserting that a credential is still valid on the target system |

**Attention:** Renewing a **Vault token** and renewing a **secret lease** are two distinct actions. Token expiration/revocation can impact dynamic secret leases. Spring Vault's automatic re-login only provides a new token; credentials already revoked by the backend must be newly issued and reapplied to consumers.

### 7.3. When `renewable=false` on a Dynamic Secret

A dynamic secret can still carry a lease ID while not being renewable. For this case:

1. Inspect the remaining lease duration and max TTL policy.
2. Request a new credential **before** the old one expires, with a safety margin.
3. Switch the connection pool/SDK client to the new credential after verification.
4. Close/drain old resources; handle rollback if the new credential fails.

Do not use `renewable=false` as an excuse to cache a credential forever. Once the lease expires, the credential can be revoked even though it was never renewed.

## 8. Caching: Application TTL Is an Independent Decision

A KV provider may choose a 5-minute cache TTL even if a KV v1 response includes a 30-minute hint. That is a **business-chosen maximum staleness policy**. When designing it, factor in:

- Rotation frequency: does the partner key change daily or every 10 minutes?
- Overlap window of old/new keys: does the external system allow two active keys?
- Cost of calling Vault: latency, rate limits, network failures, replica count.
- Security requirements: if a key leaks and must be revoked immediately, is a 30-minute cache acceptable?
- Availability: during brief Vault outages, for how long is using a cached value still safe?

A rough rule of thumb when there is an overlap window `W`, maximum refresh interval `C`, and safety margin `M` is to **choose `C < W - M`**. This is an operational design requirement, not a TTL relationship enforced by Vault.

### Two Common Designs

| Design | How It Works | Cost / Risk |
|---|---|---|
| **Read KV every time** | Each use case queries current Vault state | Per-request latency and Vault dependency; no cache invalidation needed |
| **Cache with TTL and refresh** | Stores value in memory with application-defined expiration | Potential staleness; requires concurrent refresh handling and Vault-failure policy |

Avoid **indefinite caching** simply because a secret came from Vault. Vault KV does not push new values to every Java process, so operations must have a refresh/rollout workflow. Conversely, a dynamic secret cached for "30 minutes" without lease management can still be revoked at minute 5.

### When KV Refresh Fails

There is no single default answer for every domain:

1. For credentials used in financial transactions, you may need to block requests once staleness limits are exceeded or credentials cannot be verified.
2. For non-critical functionality, you can temporarily disable that feature, emit metrics, and alert operations.
3. Only apply **stale-while-revalidate** if the target system still accepts the old credential and the organization has explicitly approved it.
4. Use backoff/jitter and coalesce concurrent refresh requests so hundreds of replicas do not create a thundering herd against Vault.

Do not turn KV's `lease_duration` into a default freshness SLA without business analysis. In KV v2, `lease_duration=0` also **does not force** you to re-read on every request; you can cache according to your designed policy.

## 9. Policies: Which Permissions Serve Which Secret Type?

An application reading KV v2 and an application requesting database credentials need permissions for the **exact corresponding endpoints**.

```hcl
# KV v2: grants read access to one specific key
path "secret/data/payments/prod/gateway" {
  capabilities = ["read"]
}

# Database secrets engine: grants access to obtain dynamic credentials for one role
path "database/creds/reporting-readonly" {
  capabilities = ["read"]
}
```

This is an example policy for a workload that needs both. In production design, if two services do not need to share both KV and Database access, separate policies/roles to reduce blast radius.

The KV **HTTP API/policy** path contains the `data` segment, whereas when calling `VaultOperations.opsForKeyValue("secret", KV_2).get("payments/prod/gateway")`, you pass the logical path without `data`. The dynamic database endpoint `database/creds/reporting-readonly` does not have KV v2's `data` layer.

Lease renew/revoke actions are governed by corresponding Vault API policies and permissions. Do not grant global `sys/leases/*` management permissions to every workload just to "refresh KV." Refreshing KV is a new **read** request; there is no nonexistent lease to renew or revoke.

## 10. Hands-On in a Test Vault

Perform the following steps only in an authorized **sandbox** environment with preconfigured secrets engines and a test database. Use dummy data and never print passwords/API keys to terminals or CI logs.

### 10.1. Observing a Dynamic Lease

With `jq` in the CLI and permission to read role `reporting-readonly`:

```bash
vault read -format=json database/creds/reporting-readonly \
  | jq '{lease_id, lease_duration, renewable}'
```

Expected: `lease_id` is populated, `lease_duration` is non-zero, and `renewable` reflects configuration. To verify the lifecycle, store the lease ID in a variable in a dedicated test terminal, look up the lease, attempt renewal if permitted, and perform controlled revocation. Do not enable shell tracing in shells handling credentials. Any revoke operation can affect real users in the test database.

### 10.2. Observing KV v2

```bash
vault kv get -mount=secret -format=json payments/prod/gateway \
  | jq '{lease_id, lease_duration, renewable, version: .data.metadata.version}'
```

Expected: KV v2 shows `lease_id=""`, `lease_duration=0`, and `renewable=false`; version is read from metadata. CLI output formatting may vary by version; if needed, inspect test output that has **sensitive data filtered out**, and never print the raw response containing `apiKey`.

Reading KV repeatedly does not generate new dynamic leases. Try updating a dummy `apiKey` at the test key (with a write-authorized workload), then read again to observe `version` incrementing. The key gets a new version, yet **no lease ID appears**.

### 10.3. Testing "Does a TTL Hint Make Data Disappear?"

If your test environment has KV v1 returning `lease_duration > 0`:

1. Read the test key and record **only** `lease_id`/`lease_duration`/`renewable`.
2. Wait past the TTL hint threshold (or configure a short test duration if permitted).
3. Read again using a valid, authorized Vault token.
4. Verify the key still exists if no independent update/delete occurred.

This tests the meaning of the TTL hint—it is **not** a lease revocation test, as there is no lease ID from KV to revoke. If the reading token has expired, log in again before drawing conclusions about KV storage state.

## 11. Java Testing: Distinguishing the Two Contracts

### 11.1. Unit Tests for a KV Provider

Mock `VaultOperations` and `VaultKeyValueOperations` in Java to verify:

- `get(logicalPath)` returns values matching the schema; the provider maps the right field.
- `null` responses, missing keys, empty keys, or mismatched field types throw configuration errors.
- Code does not call `sys/leases/renew`/`revoke` APIs just because it read a KV secret.
- When wrapped with a cache, cache TTL expiry triggers a new read; concurrent refreshes are bounded.
- Access/cache metrics never record plaintext keys.

### 11.2. Integration Tests for Dynamic Leases

Use a Vault sandbox and a test PostgreSQL instance to verify:

1. Reading `database/creds/reporting-readonly` generates a real lease ID; initial credentials connect successfully.
2. Renewing the lease when renewable, verifying the actual TTL returned by Vault rather than assuming the requested duration.
3. Revoking the specific lease, verifying the PostgreSQL account is processed by the backend; the connection pool does not keep using old credentials for new connections.
4. Revoking the Vault token owning the lease before TTL expires, verifying the lease undergoes revocation (noting possible delay or plugin error).
5. Re-logging in and requesting new credentials, switching the pool to the new credentials; never "reusing" the old lease.
6. Making the database temporarily unreachable during revoke to observe errors/irrevocable leases; verifying alerting and remediation handling.

**Do not** write tests for Vault KV like "wait `lease_duration` seconds and assert the data was deleted," because that assumption is wrong. For KV v2, testing `version` and `delete_version_after` is a separate concern about metadata and soft-delete.

## 12. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming `lease_duration > 0` means a real lease | Wrongly calling renew/revoke for KV v1 | Check engine + `lease_id`; use refresh for KV |
| Assuming `renewable=false` means "static" | Ignoring non-renewable leases on dynamic credentials | Check secret type/lease ID; schedule new credential issuance |
| Treating KV v2's `lease_duration=0` as "never cache" | Overloading Vault with excessive requests | Choose cache TTL based on SLA and rotation |
| Using cache TTL to manage DB dynamic credentials | Credentials revoked before cache TTL expires remain in use | Use lease-aware rotation and pool replacement |
| Using KV versioning to "revoke an API key" at a partner | Old key may still remain valid outside Vault | Revoke at issuer/partner and update KV |
| Treating `delete_version_after` as a lease TTL | Misunderstanding soft-delete timing and version recovery | Manage KV version lifecycle separately |
| Manually adding `/data/` to `opsForKeyValue(KV_2)` logical path | 404 or reading the wrong path | Separate mount, logical path, and Vault HTTP policy path |
| Assuming token renewal also renews secret leases | Credentials can expire/revoke earlier than expected | Track tokens and leases independently |
| Logging the full `VaultResponse` to inspect TTL | Exposing plaintext secrets in logs | Log filtered metadata and bounded metrics |
| Revoking Vault token and assuming all DB sessions stopped immediately | Stale connections or backend revoke failures may persist | Verify backend and replace/close pools per runbook |

## 13. Scenario Exercises

**Scenario A — KV v1 returns a positive TTL.** A Java service reads an API key from KV v1 and sees `lease_duration=7200`, `renewable=false`, and `lease_id=""`. A developer writes a cron job calling `sys/leases/renew` every 90 minutes. Point out what is wrong and propose a cache/refresh strategy when the partner allows old and new keys to overlap for 15 minutes.

**Scenario B — Dynamic DB credential revoked mid-TTL.** An app obtains a PostgreSQL lease with a 45-minute TTL; after 8 minutes the owning token is revoked. The Java cache still allows using the username/password for 45 minutes. Describe the workflow for error detection, re-login, fetching new credentials, replacing the connection pool, handling transactions, and emitting metrics.

**Scenario C — KV v2 version deletion.** KV v2 is configured with `delete_version_after=24h` and an application caches the value for 1 hour. After 24 hours the old version is soft-deleted, yet one replica still holds the plaintext in RAM. Distinguish: version state in Vault, credential state at the issuing system, cache validity in the replica, and undelete/destroy permissions per policy.

**Scenario D — Non-renewable lease.** A secrets engine issues dynamic credentials with a valid `lease_id`, `lease_duration=1200`, and `renewable=false`. Explain why lease management is still required, how to determine the threshold to request a new credential before expiration, and why you should not repeatedly attempt renewal.

To evaluate solutions, check four questions: **Did Vault create a real lease ID? Which resource does the TTL govern? Who can renew/revoke it? What must the application do when data in RAM no longer matches the source system?**

## 14. References

- [HashiCorp Vault — Lease concepts](https://developer.hashicorp.com/vault/docs/concepts/lease): lease ID, TTL, renewal, revocation, and KV characteristics.
- [HashiCorp Vault — Tokens](https://developer.hashicorp.com/vault/docs/concepts/tokens): token lifecycle, cascade revocation, service/batch tokens.
- [HashiCorp Vault — KV v1](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v1): KV static secrets and API.
- [HashiCorp Vault — KV v2](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2): versioning, metadata, soft-delete, destroy.
- [HashiCorp Vault — Database secrets engine](https://developer.hashicorp.com/vault/docs/secrets/databases): dynamic credentials and revocation mechanisms.
- [HashiCorp Vault — Lease CLI](https://developer.hashicorp.com/vault/docs/commands/lease): lookup/renew/revoke leases.
- [Spring Vault — Credentials Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html): `SecretLeaseContainer`, renewable/rotating secret lifecycles.
- [Spring Vault — SecretLeaseContainer Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html): API for tracking leases and events.
- [Spring Vault — Authentication and Token Lifecycle](https://docs.spring.io/spring-vault/reference/vault/authentication.html): `ClientAuthentication` and `LifecycleAwareSessionManager`.
