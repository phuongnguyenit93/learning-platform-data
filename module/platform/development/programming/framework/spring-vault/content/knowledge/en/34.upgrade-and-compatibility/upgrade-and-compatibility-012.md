# Planning Deployments When Multiple Application Versions Coexist

## 1. The Zero-Downtime Upgrade Problem

In systems built with **Spring Vault**, upgrades rarely move every Java instance to the new version at the exact same instant. During **rolling updates**, **canary**, or **blue/green** deployments, both **v1** and **v2** of the application access **the same HashiCorp Vault** simultaneously for a period of time.

Both versions may use **VaultTemplate/VaultOperations** to read KV secrets, request dynamic credentials, call Transit encryption, obtain PKI certificates, and manage tokens/leases. Changing secret paths, JSON structures, ACL policies, or Transit keys simultaneously without compatibility preparation can break the older version even while the new version runs smoothly.

Example:

- **orders-api v1** reads field **db_url** from KV v2 at **kv-app/orders/service**.
- **orders-api v2** switches to field **jdbc_url**, while also adopting a newer Spring Vault version.
- Kubernetes runs 70% v1 and 30% v2, and additional v1 instances may still spin up via autoscaling.
- If an operator deletes **db_url** before all v1 instances vanish, running or newly autoscaled v1 instances will fail to load configuration.

This lesson explains how to plan deployments **while multiple versions coexist**, covering:

1. Identifying the **shared contract** between the application and Vault.
2. Designing **backward-compatible** changes during the mixed-version window.
3. Building a **compatibility matrix** for runtime, Spring Vault, Vault server, auth, KV, Transit, PKI, and policies.
4. Executing **expand → migrate → contract**, canary rollouts, and verifiable rollbacks.
5. Writing Java code capable of reading both old and new schemas without leaking secrets.
6. Running integration tests and per-version error monitoring before cleaning up legacy contracts.

**Overarching principle:** **“v2 runs cleanly” does not prove “v1 is safe.”** Throughout the mixed-version window, any change in Vault must continue serving **every version that may still run or be rolled back to**.

## 2. Compatibility Layers That Must Be Managed

Many distinct “versions” exist; never use a single version number to assume they are compatible.

| Layer | Example | Upgrade Risk |
| --- | --- | --- |
| **Application** | orders-api v1 and v2 | Different field names, fallbacks, validation, and caches |
| **Spring Vault Core** | Dependency inside each Java image | Method signatures, serialization, exception/HTTP adapters, or framework requirements |
| **Spring Boot / Spring Cloud Vault** | BOM, auto-configuration, auth properties | Release-train mismatch, different bean/session initialization |
| **Java runtime / TLS** | JDK, truststores, and HTTP clients | Trust chains, hostname verification, cipher suites, connectivity |
| **Vault server** | Active Vault cluster | Endpoints, auth plugins, policy behavior, limits, or server-version features |
| **Secrets engine + mount** | KV v1/v2, Transit, PKI | API paths, versioned data, encryption/decryption capabilities |
| **Vault policy / identity** | Kubernetes roles, AppRole, JWT, ACLs | 403 when new paths lack permission; old roles revoked prematurely |
| **Secret contract** | db_url, jdbc_url, credentials, expires_at | Old versions cannot parse new schemas |
| **Token/lease/certificate lifecycle** | TTL, renewal, notAfter | Older workloads still hold unexpired tokens, leases, or certificates |

**Application version differs from KV v2 secret version.** For example, **orders-api v2** may read **version 7** of a KV record; **7** is the data revision inside Vault, not the schema version or application version.

Similarly, the **vault:v3:** prefix on Transit ciphertext identifies the **Transit key version**, not application v3 or Spring Vault v3.

### Minimum Verification Matrix

Before rolling out, compile a matrix from real environment data:

| Component | Running v1 | Candidate v2 | What to Verify |
| --- | --- | --- | --- |
| Java / Spring Boot | Record current version | Record target version | BOM, JDK, and migration notes |
| spring-vault-core | Record resolved dependency | Record resolved dependency | Called APIs, auth/session, HTTP client |
| Vault server | Same cluster | Same cluster | Endpoints used by both clients |
| KV mount | kv-app, KV v2 | kv-app, KV v2 | Paths and read/write schemas |
| Auth role | orders-api-v1 | orders-api-v2 or appropriate role | Token TTL, policies, namespace, service account |
| Transit key | orders | orders | Decryption of older ciphertexts after rotation |
| PKI role/trust | server role, old CA chain | Target role/CA chain | Both old and new certs trusted by clients |
| New features | Unaware of new fields | Uses new fields | Feature flags and rollback capability |

Never hardcode a rule like **“Spring Boot X only uses Spring Vault Y”** without checking the official compatibility docs for those exact releases. For Spring Cloud Vault, use a supported BOM/release train; for Spring Vault Core, verify resolved dependencies and Java/Spring Framework requirements in the target release notes.

## 3. Visualizing the Mixed-Version Deployment Window

~~~mermaid
sequenceDiagram
    participant Ops as Release/Secrets job
    participant KV as Vault KV v2
    participant Old as orders-api v1
    participant New as orders-api v2

    Ops->>KV: Expand: keep db_url, add jdbc_url
    Old->>KV: GET orders/service
    KV-->>Old: db_url + jdbc_url
    Old->>Old: Uses db_url only
    New->>KV: GET orders/service
    KV-->>New: db_url + jdbc_url
    New->>New: Prefers jdbc_url, falls back to db_url
    Note over Old,New: Canary/rolling: both run side by side
    Ops->>Ops: Verify traffic, jobs, autoscaling, rollback
    Ops->>KV: Contract: remove db_url after rollback window closes
    New->>KV: GET orders/service
    KV-->>New: Only jdbc_url remains
~~~

What matters most is not the order Kubernetes creates Pods, but the **order of contract changes**:

1. **Expand** in Vault first: add data/paths/permissions needed by v2 while preserving everything v1 relies on.
2. **Roll out v2** equipped with fallbacks supporting both states.
3. **Migrate** state, traffic, jobs, and data per plan.
4. **Contract**: remove old paths, fields, or permissions only after proving no v1 clients remain and rollback to v1 is no longer needed.

If an operator runs step 4 before step 2 or while v1 still runs, the upgrade ceases to be backward compatible.

## 4. KV v2 Contract Example: Add Fields First, Remove Later

Suppose a KV v2 record under mount **kv-app** at logical path **orders/service** starts with schema:

~~~json
{
  "db_url": "jdbc:postgresql://db.example.internal/orders"
}
~~~

**v1** only recognizes **db_url**. **v2** wants to use the new name **jdbc_url**.

### 4.1 Expand Step — Keep Both Fields

Payload during the mixed phase:

~~~json
{
  "db_url": "jdbc:postgresql://db.example.internal/orders",
  "jdbc_url": "jdbc:postgresql://db.example.internal/orders"
}
~~~

Both names must carry the **same business meaning** during transition. For a pure rename, keep values identical; if switching to a different database at the same time, treat that as a separate behavioral change needing DB and data compatibility planning, not a simple rename.

In a Vault lab, operators can add the new field using KV v2 patch:

~~~bash
# Use illustrative data only; never put real passwords/tokens into shell history.
vault kv patch -mount=kv-app orders/service \
  jdbc_url="jdbc:postgresql://db.example.internal/orders"

# Verify key names without printing actual secret values.
vault kv get -mount=kv-app -format=json orders/service \
  | jq '.data.data | keys'
~~~

Note that **vault kv patch** preserves existing fields under KV v2 semantics, whereas **vault kv put** writes **a brand-new record from the submitted body**, potentially dropping omitted fields. If multiple writers update the record concurrently, coordinate with **CAS (compare-and-set)** or controlled write rules to prevent lost updates.

The HTTP read path is **GET /v1/kv-app/data/orders/service**; do not confuse it with KV v1's **GET /v1/kv-app/orders/service**. When using Spring Vault's KV v2 API, pass the logical path **orders/service** relative to mount **kv-app** without prepending **data/** again.

### 4.2 Migrate Step — v2 Reads Both States

During the rollback window, v2 must handle:

- **v1 schema** records containing only **db_url**.
- **expand schema** records containing both **db_url** and **jdbc_url**.
- **contract schema** records containing only **jdbc_url** (once cleanup is authorized).

v1 only needs to read the first two states; v1 **does not need** to read the contract schema because contraction runs only after v1 is retired and outside the rollback window.

### 4.3 Contract Step — Drop the Old Field

Only once zero v1 instances remain:

~~~json
{
  "jdbc_url": "jdbc:postgresql://db.example.internal/orders"
}
~~~

**Never do this during canary.** Removing a field can require rewriting the KV record (with CAS if multiple writers exist). Treat it as a separate secret-management release with preview/diff, audit, and rollback plans—never as a side effect of v2 startup.

**KV v2 version history is not an infinite backup.** Retained versions are bounded by **max_versions** and can be soft-deleted or destroyed. Never rely on reading back older revisions if data was destroyed or evicted past retention limits.

## 5. Java: A Single Reader Compatible with Both Schemas

Use **VaultOperations.opsForKeyValue("kv-app", KeyValueBackend.KV_2)** to avoid KV v1/v2 confusion. The snippet contains no real credentials; URL values are treated as internal configuration and should not be printed to production logs.

~~~java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

@Service
public final class OrdersSettingsReader {

    private final VaultKeyValueOperations kv;

    public OrdersSettingsReader(VaultOperations operations) {
        this.kv = operations.opsForKeyValue(
                "kv-app", KeyValueBackend.KV_2);
    }

    public String readJdbcUrl() {
        VaultResponse response = kv.get("orders/service");

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Missing orders/service config");
        }

        return resolveJdbcUrl(response.getData());
    }

    static String resolveJdbcUrl(Map<String, Object> data) {
        String legacy = optionalString(data, "db_url");
        String modern = optionalString(data, "jdbc_url");

        if (legacy != null && modern != null && !legacy.equals(modern)) {
            // Never include URL values or secret contents in exceptions.
            throw new IllegalStateException(
                    "Conflicting DB configuration fields");
        }

        String result = modern != null ? modern : legacy;
        if (result == null) {
            throw new IllegalStateException(
                    "Neither db_url nor jdbc_url is valid");
        }
        return result;
    }

    private static String optionalString(Map<String, Object> data, String key) {
        Object value = data.get(key);

        if (value == null) {
            return null;
        }
        if (!(value instanceof String text) || text.isBlank()) {
            throw new IllegalArgumentException(
                    "Field " + key + " must be a non-blank string");
        }
        return text;
    }
}
~~~

**Design points:**

- **v2** prefers the new field while still supporting the old field if data rolls back.
- If both fields exist with conflicting values, the reader **fails fast** instead of silently picking a different database endpoint.
- **v1** keeps reading **db_url** throughout the mixed-version window without requiring instant upgrades across all instances.
- The reader introduces no new Vault privileges; the workload must hold **read** on that path.
- If the secret is absent, the reader fails per business rules rather than falling back to an unsafe default URL.
- For truly sensitive values such as passwords or tokens, never log the Map, `VaultResponse`, or decrypted strings.

**Do not apply the “two identical fields” pattern blindly to every secret type.** For encryption keys, passwords, tokens, and certificates, “two valid versions” usually means **two valid credentials coexisting during transition**, not duplicating the same secret value under two field names.

## 6. What If Both Versions Write to KV?

Backward-compatible reads are easier than **compatible writes**. If a **v1 writer** calls **put** with a payload containing only **db_url**, it can overwrite the entire record and wipe out **jdbc_url** added by provisioning. If a **v2 writer** calls put with only **jdbc_url**, it can erase **db_url** and break v1.

Options:

| Approach | When Appropriate | Requirements |
| --- | --- | --- |
| **Single writer** | Few changes; minimize risk | Only one job/service writes; both v1 and v2 are read-only |
| **KV v2 patch** | Updating specific fields on a record | Understand semantics, capabilities, and version checks |
| **CAS/versioned operations** | Multiple writers or concurrent updates | Use **VaultVersionedKeyValueOperations** and enforce versions |
| **Split paths by schema** | Incompatible changes that cannot share one record | v2 uses a new path; requires dual-read/dual-write or coordinated cutover |
| **Write-freeze window** | Short migrations with limited writers | Agreed write downtime and post-migration verification |

Spring Vault provides **VaultVersionedKeyValueOperations** for version-aware KV v2 CAS operations. **VaultKeyValueOperations** suits basic reads/writes, whereas updates needing CAS should use the versioned API and be tested on your deployed library version.

**Never treat KV v2 history as an automatic cure for race conditions.** Two writers can sequentially produce “valid” revisions while overwriting fields the other version needs. Validate the integrity of the **active schema** after each mutation.

## 7. Permissions and Identities During the Mixed-Version Window

Two app versions may run under separate Kubernetes ServiceAccounts/roles or share one controlled role. Either way, ACLs must cover **all endpoints still required** during the window.

For example, if v1 and v2 share one KV v2 path:

~~~hcl
path "kv-app/data/orders/service" {
  capabilities = ["read"]
}
~~~

If v2 moves to **kv-app/data/orders/service-v2**, keep the old path authorized for v1 while granting the new path for v2 during overlap (both permissions need not sit on the same role if identities are separate).

**Prefer splitting policies by application and version** when capabilities differ:

| Identity | Read Scope | Additional Permissions |
| --- | --- | --- |
| orders-api-v1 | Legacy path | Only business endpoints needed by v1 |
| orders-api-v2 | Legacy path (fallback), new path as needed | Only business endpoints needed by v2 |
| vault-provisioner | Target config paths and assigned policies | Mutation rights confined to dedicated job |

Never grant **sys/** or root tokens to v2 “just to be safe”. A **403 occurring only on v2** usually points to an ungranted new path, wrong role binding, different namespace, or changed client endpoint; diagnose the exact cause instead of over-granting permissions.

Verification commands:

~~~bash
# Run with each workload's real token in a test environment.
vault token capabilities kv-app/data/orders/service
vault token capabilities kv-app/data/orders/service-v2
vault token lookup
~~~

Never print/commit tokens or paste sensitive **vault token lookup** metadata into public reports. With Kubernetes/JWT/AppRole auth, verify role mappings, token TTLs, and attached policies; auth role/policy updates must land **before** deploying clients that depend on them.

### Token and Lease Windows

A v1 instance may hold previously issued valid tokens or dynamic leases. Removing a Pod from a load balancer **does not prove** all v1 work has finished: background jobs, queue consumers, cron tasks, and long-lived connections may still rely on older credentials.

Procedures must account for:

- Draining requests and stopping background consumers cleanly.
- Maximum token/lease lifetimes, renewals, and revocations.
- Each Spring Vault version's `SessionManager`/`ClientAuthentication` behavior.
- Autoscaling or rollbacks spinning up **v1 images** again after they appeared gone.
- Revoking old permissions/credentials **only after** all dependent consumers leave the support window.

**Revoking v1 tokens too early can break running v1 workloads; leaving old tokens alive too long increases exposure.** Balance both against your drain plan and security policy.

## 8. Transit: Rotating Keys While Still Decrypting Older Ciphertext

Transit commonly encrypts values before persisting them to a database. Ciphertexts prefixed with **vault:v1:** or **vault:v2:** encode the encryption key version, not the application version.

When rotating the Transit key **orders**:

~~~bash
# Operate only in a Vault lab or under approved procedures.
vault write -f transit/keys/orders/rotate
~~~

Vault creates a new key version; subsequent encrypt calls use the latest configured version. Vault can still decrypt ciphertexts produced by older versions as long as the key ring and **min_decryption_version** permit them. Therefore, **rotating a key does not immediately break older ciphertexts**.

Rollout implications:

- **v1** and **v2** can both encrypt/decrypt using key name **orders**, provided APIs, policies, contexts, and key settings remain compatible.
- Before raising **min_decryption_version**, verify whether databases, queues, or backups still hold ciphertexts from older key versions.
- While older ciphertexts are still read, never block decryption of older versions just because every Pod runs the newer library.
- Use **transit/rewrap/orders** to re-encrypt older ciphertexts under the latest key version without exposing plaintext to callers; the app must handle record updates and idempotency.
- Keys using **derived context**, convergent encryption, or distinct key types need full testing; never arbitrarily alter cryptographic parameters between versions.

Example matrix:

| Data | v1 Must Read | v2 Must Read | Action Before Raising `min_decryption_version` |
| --- | --- | --- | --- |
| v1-key ciphertext in DB | Possibly still | Yes | Rewrap/migrate and verify |
| New v2-key ciphertext | Client-dependent | Yes | Test v1 decrypt if v1 still runs |
| Unprocessed ciphertext in queues | Possibly still | Possibly still | Drain queues or retain key version |
| Backups/archives | May be needed on restore | May be needed | Test restore decryption; align with key retention policy |

**Never raise `min_decryption_version` and test only newly encrypted data.** Blocking an old key version can render historical data or rollback snapshots unreadable.

## 9. PKI/TLS: CA Transitions Require Trust Overlap

Java apps can use Spring Vault to issue PKI certificates and also use TLS to talk to the Vault server. When replacing a CA or issuer, coexisting application versions may hold **different truststores**.

A CA rotation plan typically includes:

1. Issuing the **new CA chain** and preparing the updated trust bundle.
2. Updating **every client truststore** so that during transition both old and new CAs are trusted per organizational policy.
3. Rotating server/issuer certificates only after existing clients trust the new chain.
4. Testing **DNS SANs, IP SANs, hostname verification**, `notBefore`/`notAfter`, mTLS, and cipher suites.
5. Letting the old CA age out before removing it in a controlled step—never deleting it prematurely during the rollback window.

~~~mermaid
flowchart LR
    Old["v1: trusts old CA"] --> Overlap["Update trust: old CA + new CA"]
    New["v2: trusts old CA + new CA"] --> Overlap
    Overlap --> Switch["Swap certificate/issuer"]
    Switch --> Verify["Both v1 and v2 complete TLS handshakes"]
    Verify --> Remove["Remove old CA after rollback window ends"]
~~~

Never downgrade **HTTPS → HTTP**, enable trust-all, or disable hostname verification to work around upgrade errors. TLS handshake failures must be resolved before checking ACLs, since requests may not even reach Vault.

### PKI Certificates Issued to Workloads

When modifying PKI roles or certificate TTLs, check **issued certificate `notAfter`**, related leases/tokens, and how TLS listeners reload certificates. An expired Vault token does not immediately expire an X.509 certificate, and deploying a new app version does not automatically refresh certificates already loaded in memory.

If a service mesh/sidecar, Java app, and proxy manage certificates differently, test all active installation paths during rollout rather than checking only that the issue API returned success.

## 10. Spring Vault Libraries and Configuration: Never Mix Releases Arbitrarily

Upgrading Java libraries differs from changing secret schemas. A v1 image may run an older Spring Vault while v2 runs newer dependencies against the same Vault cluster.

Items to verify per artifact:

| Category | Question to Answer |
| --- | --- |
| **Dependency management** | Do Spring Boot BOM, Spring Cloud release train, and Spring Vault Core belong to a supported set? |
| **Java/JDK** | Does the target runtime meet new library requirements, truststores, and cipher suites? |
| **APIs** | Did any **VaultOperations**, **VaultKeyValueOperations**, Transit/PKI/Token method signatures or semantics change? |
| **KV backend** | Does code target KV v1 or KV v2 accurately—auto-detected or explicit **KeyValueBackend.KV_2**? |
| **Authentication** | Did Kubernetes/JWT/AppRole change role config, login mount, or JWT audience? |
| **Session lifecycle** | How does the client handle token renewal, re-login, and revocation? |
| **HTTP stack** | Did TLS trust, timeouts, proxies, exception mapping, or retries shift on library upgrade? |
| **Serialization** | Did null vs. missing fields, JSON type conversion, Unicode, or date/TTL handling change? |
| **Spring Cloud Vault** | Do ConfigData imports, property sources, bootstrap, and auto-config preserve the expected contract? |

API pitfall to avoid:

~~~java
// When the mount is known to be KV v2:
VaultKeyValueOperations kv = vaultOperations.opsForKeyValue(
        "kv-app",
        VaultKeyValueOperationsSupport.KeyValueBackend.KV_2);

VaultResponse response = kv.get("orders/service");

// When reading a specific version or using CAS:
VaultVersionedKeyValueOperations versioned =
        vaultOperations.opsForVersionedKeyValue("kv-app");
~~~

**Never copy an example from another Spring Vault release into both images without checking matching Javadocs.** Certain methods and overloads appear only in specific releases; manage dependencies via BOMs and compile/test each image version separately.

When upgrading Spring Cloud Vault, also inspect startup config loading; if one version reads secrets only at boot while another refreshes on a lifecycle schedule, the two versions will observe schema changes at different times. Never assume a KV edit propagates instantaneously to every JVM.

## 11. Phased Rollout and Stop Conditions

Here is an operational plan for upgrading **orders-api v1 → v2** while renaming KV field **db_url → jdbc_url**. Advance phases only when verification gates pass.

### Phase 0 — Inventory and Preparation

- Finalize the list of running image versions, replica counts, cronjobs, consumers, long-lived tasks, and rollback paths.
- Record active Java, Spring Vault, Vault server, and plugin versions.
- List relevant KV paths, policies, auth roles, Transit keys, PKI issuers, and token/lease TTLs.
- Check whether **v1 instances can still autoscale or restart**.
- Snapshot configs via secure backups; never export plaintext secrets into reports or Git.
- Define **go/no-go** criteria and authorized rollback owners.

### Phase 1 — Expand the Contract

- Add **jdbc_url** to the secret while keeping **db_url**; verify both have equivalent values.
- Create v2 policies/auth bindings first without deleting v1 policies.
- If rotating CAs, update truststores before swapping issuer/server certificates.
- If rotating Transit keys, verify both old and new ciphertexts decrypt.
- Run both v1 and v2 against compatible data in a Vault lab/staging environment.

### Phase 2 — Canary v2

- Route **1–5%** of traffic or an appropriate number of v2 replicas for your risk profile.
- Let v1 and v2 read the shared secret long enough to exercise startup, cache refresh, token renewal, and core business flows.
- Run smoke tests: KV read, Transit encrypt/decrypt, PKI/TLS, and token/lease renewal if applicable.
- Watch guardrails: **403** rates, missing-field errors, TLS handshakes, p95/p99 latency, startup failures, 5xx rates, and token re-auth.
- If errors exceed thresholds, halt rollout and investigate before shifting more traffic.

The **1–5%** figure is a procedural example, not a universal rule; tailor percentages to your traffic and safety requirements.

### Phase 3 — Rolling Rollout and Drain

- Ramp v2 gradually with observation windows between steps.
- Ensure both v1 and v2 stay healthy on the **expanded** contract.
- Check web requests, background jobs, queue consumers, timers, and migration tasks alike.
- Drain and shut down v1 cleanly, preventing autoscale or automated rollbacks from unexpectedly spawning more v1 instances.
- Retain legacy data/permissions throughout a **rollback window** covering operational needs and token/lease/certificate lifetimes.

### Phase 4 — Conditional Contract

Only after proving zero v1 instances remain and rollback to v1 is off the table:

- Remove **db_url** via a separate approved configuration change.
- Narrow legacy policies and unused paths.
- Disable legacy auth roles once no valid clients, leases, or tokens need them and revocation is approved.
- Adjust Transit **min_decryption_version** only after evaluating stored ciphertexts and backups.
- Remove legacy CAs only after zero clients or certificates still rely on them.
- Keep forward-recovery runbooks ready rather than assuming you can still revert to v1.

**Contraction can break rollback.** Finishing a rolling update does not automatically make it safe to delete every legacy artifact.

## 12. Test Matrix for Coexisting Versions

Testing v2 in isolation is **insufficient**. Build a **version × schema** matrix in a test Vault.

### 12.1 KV Contract Matrix

| Application | Secret Has Only `db_url` | Secret Has Both Fields | Secret Has Only `jdbc_url` |
| --- | --- | --- | --- |
| **v1** | Pass | Pass | **Fail — expected** |
| **v2 compatible reader** | Pass via fallback | Pass; verifies equality | Pass |
| **v2 strict post-contract** | May fail | Pass | Pass |

**During the mixed-version window, only the first two columns are permissible**, unless v1 was patched to understand the new schema.

Unit tests for the mapper from Section 5:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.Map;

import org.junit.jupiter.api.Test;

class OrdersSettingsCompatibilityTest {

    private static final String URL =
            "jdbc:postgresql://db.example.internal/orders";

    @Test
    void readsLegacySchema() {
        assertThat(OrdersSettingsReader.resolveJdbcUrl(
                Map.of("db_url", URL))).isEqualTo(URL);
    }

    @Test
    void readsExpandedSchema() {
        assertThat(OrdersSettingsReader.resolveJdbcUrl(
                Map.of("db_url", URL, "jdbc_url", URL))).isEqualTo(URL);
    }

    @Test
    void readsContractSchemaAfterOldVersionIsGone() {
        assertThat(OrdersSettingsReader.resolveJdbcUrl(
                Map.of("jdbc_url", URL))).isEqualTo(URL);
    }

    @Test
    void rejectsConflictingFields() {
        assertThatThrownBy(() -> OrdersSettingsReader.resolveJdbcUrl(
                Map.of(
                    "db_url", "jdbc:postgresql://db-a/orders",
                    "jdbc_url", "jdbc:postgresql://db-b/orders")))
                .isInstanceOf(IllegalStateException.class);
    }

    @Test
    void rejectsMissingFields() {
        assertThatThrownBy(() -> OrdersSettingsReader.resolveJdbcUrl(
                Map.of("feature_enabled", true)))
                .isInstanceOf(IllegalStateException.class);
    }
}
~~~

### 12.2 Integration Test Against a Test Vault

The test Vault needs a KV v2 mount **kv-app**, record **orders/service** with both fields populated, and a workload holding **read**. The test only reads without mutating shared secrets:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

@SpringBootTest
class MixedVersionKvContractIT {

    @Autowired
    VaultOperations vaultOperations;

    @Test
    void expandedSecretSupportsBothFieldNames() {
        VaultKeyValueOperations kv = vaultOperations.opsForKeyValue(
                "kv-app", KeyValueBackend.KV_2);

        VaultResponse response = kv.get("orders/service");
        assertThat(response).isNotNull();
        assertThat(response.getData()).isNotNull();
        assertThat(response.getData()).containsKeys(
                "db_url", "jdbc_url");

        // Never print URL/config/credential values into assertion messages.
        assertThat(OrdersSettingsReader.resolveJdbcUrl(response.getData()))
                .isNotBlank();
    }
}
~~~

In CI, run **image v1** and **image v2** separately against the same isolated test Vault; verify v1 still reads the expanded schema while v2 reads both legacy and expanded schemas. A v2 class's unit tests never prove v1 bytecode remains compatible with active secrets.

### 12.3 Additional Scenarios to Test

| Scenario | Expected Outcome |
| --- | --- |
| v1 and v2 concurrently read one KV path | No schema failures; both resolve the same valid config |
| Concurrent updates from multiple writers | CAS/patch prevents lost updates or coordination handles conflicts |
| v2 needs a new path | Policy/auth role covers it while v1's legacy path still works |
| v1 decrypts new ciphertext after Transit rotate | Passes if key, context, and policies align |
| v2 reads older DB ciphertexts | Passes prior to raising `min_decryption_version` |
| v1 receives new certificate | TLS handshake succeeds via trust overlap |
| v1 token renews during v2 canary | Zero 403s from prematurely deleted roles/policies |
| Workload caches config | Reload/restart continues reading compatible schema |
| Queue holds v1 messages | v2 reads/writes or handles messages per schema contract |
| Rollback v2 → v1 | Secrets, policies, CAs, and keys still serve v1 |
| One version runs newer Spring Vault | Endpoints and exception mapping behave as expected |
| Partial v2 failure | Traffic reverts to v1 without breaking the expanded contract |

**Never use production Vault for destructive tests** such as destroying KV versions, trimming Transit keys, or revoking CAs. Use a Vault lab or authorized replica with synthetic secrets.

## 13. Per-Version Observability and Rollback Triggers

When two versions run together, aggregate error rates hide failures: 5% v2 completely failing alongside 95% healthy v1 makes overall error rates look deceptively acceptable.

Break metrics down by **app_version, operation, outcome**, and **environment** using bounded label values:

| Suggested Metric | What It Detects |
| --- | --- |
| **vault_operation_errors_total{app_version,reason}** | 403, 404, TLS, timeouts, and 5xx per version |
| **vault_secret_contract_failure_total{app_version}** | Missing fields, wrong types, conflicting fields |
| **vault_kv_read_duration_seconds{app_version}** | p95/p99 latency differences between v1 and v2 |
| **vault_auth_login_failures_total{app_version}** | Abnormal role/JWT/token login failures |
| **vault_token_renew_failures_total{app_version}** | Behavioral shifts in token/`SessionManager` |
| **vault_transit_decrypt_errors_total{app_version}** | Old/new ciphertext or key/context mismatches |
| **vault_tls_handshake_failures_total{app_version}** | Truststore, SAN, or CA rotation failures |
| **app_ready_replicas{app_version}** | Which version's instances are not ready |
| **queue_consumer_lag{app_version}** | Stalled old or new background consumers |
| **rollback_readiness_check** | Whether legacy contracts still support rollback |

Metric names are suggestions for Micrometer/Prometheus, not metrics emitted automatically by Spring Vault.

**Never attach** tokens, sensitive full secret paths, KV plaintext, database URLs, ciphertexts, or unbounded tenant IDs to metric labels or logs.

### Go/No-Go and Rollback Gates

A release plan should define operator-agreed thresholds, for example:

- If **schema_contract** errors in v2 exceed 0 on a required path, **halt canary expansion**.
- If 403/TLS/token renewal errors spike only in v2, **block rollout** and investigate identity/compatibility.
- If p95/p99 breaches SLO or v2 fails on v1 queue messages, **roll back v2** while the legacy contract remains intact.
- Once contracted and **db_url** is removed, rolling back to v1 may **no longer be safe**. Restore the KV contract first or follow forward-recovery runbooks.

Tune thresholds per environment; never treat low canary request counts as proof of safety across all traffic patterns.

## 14. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Deleting old KV fields as soon as v2 deploys | v1 fails on reads or restarts | Expand first, contract later |
| Testing v2 only against the new schema | Unknown whether v1 still works | Test v1 × expanded schema |
| Upgrading KV v1 to KV v2 without updating paths | 404/403 due to different endpoints and ACLs | Separate engine/path and policy migration plan |
| Multiple writers using KV v2 `put` without CAS | Fields wiped out between concurrent writes | Single writer, patch/CAS, concurrency tests |
| Revoking v1 auth/policies too early | v1 instances or old jobs hit 403 | Drain, check tokens/leases and rollback window |
| Rotating Transit and immediately blocking old keys | Historical ciphertexts become undecryptable | Rewrap/migrate first; test backup restores |
| Changing CAs without trust overlap | Older Pods fail TLS handshakes | Update truststores before swapping certificates |
| Assuming Spring Boot and Spring Vault share versions | Dependency conflicts or API mismatches | Check BOM, release notes, and resolved dependency graph |
| Comparing only aggregate error rates | Canary failures masked by v1 traffic | Tag metrics by `app_version` |
| Contracting in the same release as canary | Rollback breaks old secrets or paths | Separate data-cleanup releases |
| Testing with a root token | Masks broken ACLs | Use real workload tokens with least-privilege policies |
| Logging `VaultResponse` while debugging | Leaks secrets and credentials | Log sanitized operation/status/correlation IDs |
| Assuming v1 Pod count = 0 means v1 is gone | Cron, queues, autoscaling, or rollback may respawn v1 | Audit every possible v1 execution source |

## 15. Final Deployment Planning Checklist

1. **Inventory:** know every version still running or eligible for rollback, including jobs and consumers.
2. **Compatibility matrix:** align Spring Boot/Cloud/Vault dependencies, Java, Vault server, plugins, and active APIs.
3. **Secret contract:** define old/new fields and paths plus overlap duration; test every supported combination.
4. **ACL/auth:** grant new endpoint permissions before rollout; revoke old permissions only after drain and rollback windows close.
5. **KV writes:** control `put`/`patch`, CAS, and multiple writers so fields are never dropped.
6. **Transit:** preserve decryption for older ciphertexts; delay raising `min_decryption_version` until data is migrated.
7. **PKI/TLS:** establish trust overlap; verify SANs, `notAfter`, re-issuance, and TLS listener reloads.
8. **Tokens/leases:** account for TTLs, renewals/revocations, and long-running background tasks without prematurely revoking v1 permissions.
9. **Canary/rolling:** ramp versions in stages with clear stop gates and tested rollbacks.
10. **Observability:** track errors, latency, auth, and TLS per **`app_version`**; never log secrets.
11. **Contract:** remove old paths, fields, roles, CAs, and keys in a separate release once zero v1 usage is confirmed.
12. **Recovery:** know how to restore both artifacts and Vault contracts on rollback, not just redeploying an old image.

**Conclusion:** upgrading **SPRING_VAULT** while multiple application versions coexist is a **contract-compatibility and secret-lifecycle problem**, not just bumping dependencies or running a rolling restart. During the mixed-version phase, follow **expand → migrate → contract**, test both v1 and v2 combinations, preserve ACL and cryptographic boundaries, and clean up legacy state only once the rollback window has truly closed.

## Official References

- [Spring Vault — VaultOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html).
- [Spring Vault — VaultKeyValueOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultKeyValueOperations.html).
- [Spring Vault — VaultVersionedKeyValueOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultVersionedKeyValueOperations.html).
- [Spring Vault — Authentication](https://docs.spring.io/spring-vault/reference/vault/authentication.html).
- [Spring Cloud Release Train Reference](https://docs.spring.io/spring-cloud-release/reference/index.html).
- [Spring Boot — Upgrading](https://docs.spring.io/spring-boot/upgrading.html).
- [HashiCorp Vault — KV v1/v2 Version Comparison](https://developer.hashicorp.com/vault/docs/secrets/kv).
- [HashiCorp Vault — KV v2 HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2).
- [HashiCorp Vault — Transit Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/transit).
- [HashiCorp Vault — Transit HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/transit).
