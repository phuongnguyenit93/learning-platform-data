# Testing KV v1, KV v2, and CAS Updates in Spring Vault

> **Chapter:** Testing  
> **Topic:** Testing KV v1, KV v2, and CAS Updates  
> **Context:** The **SPRING_VAULT** module covers accessing HashiCorp Vault from Java applications using `VaultTemplate`, workload authentication, token/lease management, KV secrets, Transit, PKI, and integration testing. This lesson dives into **testing Key/Value secrets engine behavior** and **Compare-and-Set (CAS)** to prevent overwriting changes from another actor.

Examples use an **isolated Vault lab/test instance**, synthetic data, and two illustrative mounts: `kv1/` for KV version 1 and `kv2/` for KV version 2. The paths in this lesson are **not** default mount names on every system.

## 1. Objectives and Outcomes to Prove

After this lesson, you will be able to:

1. Distinguish schemas, HTTP paths, overwrite behavior, and versioning capabilities between KV v1 and KV v2.
2. Test `VaultTemplate` reads/writes via `VaultKeyValueOperations` and `VaultVersionedKeyValueOperations`, rather than accidentally mixing APIs between the two engines.
3. Explain CAS rules: `cas=0` when creating a non-existent secret, `cas=N` when the current version is exactly N, and errors when the version has changed.
4. Build a test where **two writers read the same version and race to write**; confirm only one CAS update can succeed.
5. Test enabling `cas_required`, rejecting writes without CAS, and avoiding treating soft deletion as metadata/version removal.
6. Distinguish KV v2 `put`, `patch`, `delete`, `undelete`, and `destroy` in recovery/update scenarios.
7. Apply path-accurate ACLs, separate workload and test operator identities, and keep tokens/secrets out of logs and CI artifacts.

**PASS definition:** tests must verify state **after** operations with a fresh read, while confirming failed cases do not create unwanted versions. Checking a successful HTTP response alone is not enough to conclude data is correct.

## 2. How Do KV v1 and KV v2 Differ?

| Criterion | KV v1 | KV v2 |
| --- | --- | --- |
| Secret storage | Single current value per path | Multiple versions per secret path |
| Multiple `put` writes | Subsequent write replaces the entire old entry | Each successful write creates a new version, also replacing the **entire payload** of the new version |
| HTTP Read | `GET /v1/kv1/<path>` | `GET /v1/kv2/data/<path>` |
| HTTP Write | `POST /v1/kv1/<path>` | `POST /v1/kv2/data/<path>` |
| Response data | `data` is the secret map directly | `data.data` is the secret map; `data.metadata` contains version and status |
| Versioning/CAS | No native CAS/versioning support | `options.cas` and `metadata.version` |
| Listing | `LIST /v1/kv1/<folder>` | `LIST /v1/kv2/metadata/<folder>` |
| Deletion | `DELETE /v1/kv1/<path>` deletes the v1 value | Soft-deletes current version; separate undelete/destroy APIs |
| Key metadata | No KV v2-style version metadata structure | `kv2/metadata/<path>`, `current_version`, `cas_required`, `max_versions` |
| Best fit | Simple secrets not needing history/optimistic concurrency | Secrets needing version audit, controlled rollback, and CAS |

**Important:** `vault kv get -mount=kv2 app/feature` automatically detects KV v2 and translates to API path `kv2/data/app/feature`. However, `VaultTemplate.read("kv2/app/feature")` takes a **raw HTTP path**: it will fail due to missing `/data/`. When code uses `opsForVersionedKeyValue("kv2")`, Spring Vault handles the API path prefix automatically.

**Overwriting:** For both engines, `put` does not merge individual fields. If v1/v2 currently holds `{username: "reader", password: "old"}` and you put `{password: "new"}`, the new version contains only `password`; `username` is not preserved. In KV v2, to perform a **partial** update, use `PATCH` with JSON merge patch and appropriate CAS conditions.

### 2.1. KV does not mean leased dynamic secrets

KV stores values written by users/pipelines. It does not dynamically provision new database users like `database/creds/<role>` and typically **has no dynamic lease to renew/revoke**. An application-written field named `ttl` in KV v1/v2 does not make Vault issue a per-entry lease. When testing KV refresh timing, use versions/polling/appropriate triggers; do not design `vault lease renew` tests for KV.

## 3. Test Architecture and Data Scope

```mermaid
flowchart LR
    T["JUnit 5 / CLI runner"] --> V["Vault lab"]
    V --> V1["kv1/ (KV v1)"]
    V --> V2["kv2/ (KV v2)"]
    W1["Writer A<br/>Workload token"] --> V2
    W2["Writer B<br/>Workload token"] --> V2
    R["Reader<br/>Read-only token"] --> V1
    R --> V2
    T --> A["Assertions: payload, version, CAS conflict, ACL"]
```

Use a **unique path per test** to avoid ordering dependencies or leftover data from earlier tests. For example, `tests/<test-id>/profile`; for parallel tests, append a unique ID from the test harness without storing real usernames/tokens in paths. Never use production keys to test CAS failures.

Test layers to separate:

- **Unit tests:** simulate application map updates and CAS error handling without calling a real Vault; fast, but do not prove ACL/version enforcement.
- **Integration tests:** real Vault in a container/lab; verify v1/v2 APIs, metadata, and CAS with real requests.
- **Concurrency tests:** two clients with distinct tokens/sessions read the same version and race to write; verify exactly one writer wins.
- **Security tests:** a `read` token cannot write, a write token cannot administer metadata/mounts; never use the root token to validate ACLs.
- **Resilience tests:** intermittent network/Vault failure between version read and write; never blindly retry a failed CAS.

## 4. Preparing Two Mounts in the Lab Environment

Assume a Vault dev/test server and a test operator authorized to create secrets engines. **Do not run engine-enable commands in production** without approval. If `kv1/` or `kv2/` already exist, use dedicated test mounts rather than re-enabling an active mount.

```bash
# For the Vault test instance operator:
vault secrets enable -path=kv1 -version=1 kv
vault secrets enable -path=kv2 -version=2 kv

# Verify both mounts and their options.version:
vault secrets list -detailed
```

Seed synthetic data:

```bash
# KV v1:
vault kv put -mount=kv1 tests/sample state=one owner=test
vault kv get -mount=kv1 tests/sample

# KV v2:
vault kv put -mount=kv2 tests/sample state=one owner=test
vault kv get -mount=kv2 tests/sample

# Retrieve KV v2 version metadata:
vault kv metadata get -mount=kv2 tests/sample
```

Expectation: KV v1 returns `state` and `owner` with no version; KV v2 starts at version `1`, and `kv metadata get` shows `current_version`. The CLI prints tabular output, whereas the KV v2 HTTP API wraps two layers `data.data`/`data.metadata`.

**Note:** The `vault kv put` CLI converts command-line values to strings. When you need exact Boolean/numeric/object values to test schemas, use the JSON API or a JSON file via a process that does not expose secret data.

## 5. Exact ACLs for KV v1 and KV v2

Vault ACLs evaluate the **actual API path**, not the shorthand used in `vault kv` CLI commands.

### 5.1. Read-only reader

```hcl
# KV v1:
path "kv1/tests/*" {
  capabilities = ["read"]
}

# KV v2: the data path is where secrets are read:
path "kv2/data/tests/*" {
  capabilities = ["read"]
}

# Only when folder metadata listing is needed:
path "kv2/metadata/tests/*" {
  capabilities = ["list"]
}
```

A reader with `read` on `kv2/data/tests/...` cannot necessarily run `vault kv metadata get`, because the dedicated metadata API requires `read` capability on `kv2/metadata/...`. Likewise, `list` does not automatically grant permission to read secret values.

### 5.2. Writer scoped strictly to test data

```hcl
path "kv1/tests/*" {
  capabilities = ["create", "update"]
}

path "kv2/data/tests/*" {
  capabilities = ["create", "update", "read"]
}
```

A KV v2 writer needs `read` to fetch the current version when using a **read → CAS write** flow. Do not grant `update`/`delete` on `kv2/metadata/*` to the writer because that can alter key version/`cas` settings.

**Permission distinctions:**
- `create` is for non-existent secrets, `update` is for existing secrets; KV v2 CAS still checks the version condition **independently of** ACLs.
- `cas_required=true` does not replace Vault ACLs: a caller lacking create/write permission cannot bypass ACLs with a valid CAS number.
- In a lab, you can use the root token to **provision** mounts/policies, but authorization tests must run with an isolated workload token from AppRole/Kubernetes Auth or a test token granted equivalent policies.

## 6. CAS Rules: Comparing Versions Before Writing

CAS (*Check-and-Set*) is KV v2's **optimistic concurrency control** mechanism. The writing client includes `options.cas` in **the same write request**. Vault compares CAS against the **current version** at processing time to accept or reject.

```mermaid
sequenceDiagram
    participant A as Writer A
    participant B as Writer B
    participant V as Vault KV v2
    A->>V: GET secret data
    V-->>A: version=5
    B->>V: GET secret data
    V-->>B: version=5
    A->>V: POST data + options.cas=5
    V-->>A: OK, version=6
    B->>V: POST data + options.cas=5
    V-->>B: Error: CAS mismatch
    B->>V: GET current data/version
    V-->>B: version=6
    Note over B,V: B must merge/re-evaluate before retrying
```

| Request | When Accepted? | Test Outcome |
| --- | --- | --- |
| Write `cas=0` to a **never-created** path | No current version exists | Creates version 1 |
| Write `cas=0` a second time | Path already has a version | Rejected; version does not increment |
| Read version `N`, write with `cas=N` | Current version is still `N` | Creates version `N+1` |
| Write with `cas=N-1` when current is `N` | Version has changed | Rejected; latest data preserved |
| Write **without** CAS when `cas_required=false` | If ACL permits | Creates new version and may overwrite others' changes |
| Write **without** CAS when `cas_required=true` | Missing `options.cas` | Rejected |
| Write `cas=0` to a **soft-deleted** path | Metadata/current version still exists | Rejected; must use real version to recover/update |
| `PATCH` with `cas=0` | PATCH requires key to exist | Rejected; CAS for PATCH must be greater than 0 |

For a **soft-deleted** path, metadata and current version still exist, so `cas=0` is not a valid "re-create" command. You must provide `cas` matching the current version to write a new version, or use the undelete API on recoverable versions.

CAS **does not** automatically resolve merge conflicts, validate JSON structure, isolate tenant permissions, or roll back business data. It only prevents an actor working off a stale version from overwriting a newer version.

### 6.1. CAS and metadata options

`cas_required` can be configured at the KV v2 mount level or per path. When enabled, every write within that scope must specify CAS. Other options have distinct semantics:

- `max_versions` limits retained versions; older versions beyond the limit may be permanently destroyed.
- `delete_version_after` sets the automatic soft-delete lifetime for newly written versions.
- `current_version` reflects the active version number, **even if the current version was soft-deleted**.
- `custom_metadata` is descriptive metadata, not a place to store secret data.
- `destroy` permanently removes key material for the **selected versions**, unlike soft delete/undelete.

Set these values through administrative policies/processes. A CAS test should never accidentally alter mount-wide configuration shared across multiple applications.

## 7. CLI Lab: Step-by-Step Verification of KV v1, KV v2, and CAS

### 7.1. KV v1: full overwrite, no versioning

```bash
# Test uses an isolated path:
vault kv put -mount=kv1 tests/v1 state=first owner=worker-a
vault kv get -mount=kv1 tests/v1

# Second write with only one field:
vault kv put -mount=kv1 tests/v1 state=second
vault kv get -mount=kv1 tests/v1
```

**Expectation:** `state=second`, `owner` field is gone; no `current_version`. KV v1 has no `options.cas` and cannot use versions to guard against concurrent writers overwriting data.

### 7.2. KV v2: create-if-absent with CAS=0

```bash
vault kv put -cas=0 -mount=kv2 tests/cas state=v1 owner=worker-a
vault kv get -mount=kv2 tests/cas

# Repeating the create request must fail because the path now has a version:
vault kv put -cas=0 -mount=kv2 tests/cas state=wrong
vault kv get -mount=kv2 tests/cas
```

**Expectation:** the first command creates version 1; the second reports **check-and-set mismatch**, `state` remains `v1`, and current version stays 1. The CLI exits non-zero; test scripts must not ignore exit codes.

### 7.3. Updating with matching and stale CAS

```bash
# After creating tests/cas version 1:
vault kv put -cas=1 -mount=kv2 tests/cas state=v2 owner=worker-a
vault kv get -mount=kv2 tests/cas

# Stale CAS, must not overwrite version 2:
vault kv put -cas=1 -mount=kv2 tests/cas state=stale-write

# Read back to confirm version 2 is unchanged:
vault kv get -mount=kv2 tests/cas

# Valid update after observing current_version=2:
vault kv put -cas=2 -mount=kv2 tests/cas state=v3 owner=worker-b
vault kv metadata get -mount=kv2 tests/cas
```

The final command succeeds and creates version 3. Never hardcode `cas=1` or `cas=2` in production code: the application must obtain the **actual** version via a consistent read before writing with matching CAS.

### 7.4. Requiring CAS on a key

```bash
# Lab operator uses isolated path; require CAS for this key:
vault kv metadata put -mount=kv2 -cas-required tests/cas

# Without -cas => must be rejected:
vault kv put -mount=kv2 tests/cas state=unguarded

# With CAS matching current_version=3 => succeeds:
vault kv put -cas=3 -mount=kv2 tests/cas state=v4
vault kv get -mount=kv2 tests/cas
```

Expect the new secret at version 4; the command without `-cas` creates no new version. `vault kv metadata put` requires metadata-administration privileges, **not** an operation granted to business writers by default.

### 7.5. Reading historical versions

```bash
# Lab dummy data now has versions 1..4:
vault kv get -version=1 -mount=kv2 tests/cas
vault kv get -version=4 -mount=kv2 tests/cas
vault kv metadata get -mount=kv2 tests/cas
```

V1 remains readable if not deleted/destroyed by version retention policies; V4 is the current version. Reading an older version **does not** promote it to the current version. To restore old content as latest, rollback creates a **new version** and must be guarded by CAS when concurrent writers exist.

## 8. Inspecting Low-Level JSON APIs to Understand CAS

When using Spring Vault via `VaultTemplate.write(...)`, the client must send JSON matching the Vault HTTP API. The example below uses `kv2/data/tests/cas`, assuming current version = 4 after the CLI section.

```http
POST /v1/kv2/data/tests/cas HTTP/1.1
Content-Type: application/json
X-Vault-Token: <test-workload-token>

{
  "options": {
    "cas": 4
  },
  "data": {
    "state": "v5",
    "owner": "writer-a"
  }
}
```

If CAS matches, the response typically includes `data.version=5` and creation timestamp. If the current version has already moved past 4, Vault returns a CAS error; the failed write **does not increment** the version or alter `state`.

Reading back:

```http
GET /v1/kv2/data/tests/cas HTTP/1.1
X-Vault-Token: <test-workload-token>
```

Illustrative partial response:

```json
{
  "data": {
    "data": {
      "state": "v5",
      "owner": "writer-a"
    },
    "metadata": {
      "version": 5,
      "deletion_time": "",
      "destroyed": false
    }
  }
}
```

For KV v1, the POST payload is **not** wrapped in `"data"` and `"options"`:

```http
POST /v1/kv1/tests/basic HTTP/1.1
Content-Type: application/json
X-Vault-Token: <test-workload-token>

{
  "state": "present",
  "owner": "reader"
}
```

Comparison:

```text
KV v1 request body:            {"state":"present"}
KV v2 request body:            {"data":{"state":"present"}}
KV v2 CAS request body:        {"options":{"cas":N},"data":{"state":"present"}}

KV v1 response data:           response.data.state
KV v2 response data:           response.data.data.state
KV v2 response version:        response.data.metadata.version
KV v2 successful POST version: response.data.version
```

**Caution with HTTP retries:** if the client sends a valid CAS, Vault commits the new version, and the response is lost, retrying with **the same old CAS** will fail. Never conclude "CAS mismatch => the previous attempt definitely failed". Read back the current version/data, verify the business goal, and then decide whether a retry is needed.

## 9. Spring Vault API: Choosing the Right Abstraction for Each Engine

Spring Vault provides both generic APIs and specialized versioned KV APIs:

```java
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.core.VaultVersionedKeyValueOperations;

// Assume VaultTemplate is configured with an HTTPS endpoint and workload auth.
VaultKeyValueOperations kv1 =
        vaultTemplate.opsForKeyValue("kv1", KeyValueBackend.KV_1);

VaultKeyValueOperations kv2Basic =
        vaultTemplate.opsForKeyValue("kv2", KeyValueBackend.KV_2);

VaultVersionedKeyValueOperations kv2WithCas =
        vaultTemplate.opsForVersionedKeyValue("kv2");
```

- `kv1.get("tests/basic")`/`kv1.put(...)` use paths relative to mount `kv1/`.
- `kv2Basic` understands KV v2 but **does not provide CAS** on writes; suited for operations not requiring optimistic concurrency.
- `kv2WithCas` offers `get`/`put` with `Versioned`; when `put` receives a `Versioned` object, Spring Vault applies CAS using the provided version.
- Use `vaultTemplate.read("kv2/data/tests/basic")` when inspecting raw responses; `opsForVersionedKeyValue` usually reduces schema and path mistakes.

### 9.1. Java: CAS update after reading current version

```java
import java.util.Map;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultVersionedKeyValueOperations;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.Versioned;

@Service
public final class KvCasService {

    private final VaultVersionedKeyValueOperations kv2;

    public KvCasService(VaultTemplate vault) {
        this.kv2 = vault.opsForVersionedKeyValue("kv2");
    }

    public int createIfAbsent(String path, Map<String, Object> payload) {
        // Version 0 denotes create-if-absent, matching CAS=0.
        Versioned.Metadata result = kv2.put(
                path,
                Versioned.create(payload, Versioned.Version.unversioned())
        );
        return result.getVersion().getVersion();
    }

    public int replaceIfVersion(
            String path, int observedVersion, Map<String, Object> payload) {

        if (observedVersion <= 0) {
            throw new IllegalArgumentException(
                    "Updating existing key requires version > 0");
        }

        Versioned.Metadata result = kv2.put(
                path,
                Versioned.create(
                        payload,
                        Versioned.Version.from(observedVersion))
        );

        return result.getVersion().getVersion();
    }

    public Versioned<Map<String, Object>> read(String path) {
        return kv2.get(path);
    }
}
```

The code intentionally accepts `observedVersion` from a **read performed by the caller**. The caller can:

1. Call `read(path)` to retrieve both data **and** `getVersion()` in one response.
2. Compute the **complete** new payload from the read data.
3. Call `replaceIfVersion(path, old.getVersion().getVersion(), fullPayload)`.
4. On CAS conflict, re-read current data and evaluate changes. Never auto-retry with the new version without resolving business conflicts.

Do not use `Versioned.create(payload)` in code requiring CAS: the unversioned convenience constructor can emit a **non-CAS** write. On a key with `cas_required=true`, a non-CAS write fails; on a key without it, it can overwrite another writer's version.

### 9.2. Java: inspecting raw CAS requests with `options` and `data`

If you need explicit control over the API payload:

```java
import java.util.Map;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

public final class KvCasRawClient {

    private final VaultTemplate vault;

    public KvCasRawClient(VaultTemplate vault) {
        this.vault = vault;
    }

    public VaultResponse putWithCas(
            String relativePath, int observedVersion,
            Map<String, Object> fullPayload) {

        if (observedVersion < 0) {
            throw new IllegalArgumentException("CAS must be >= 0");
        }
        return vault.write(
                "kv2/data/" + relativePath,
                Map.of(
                        "options", Map.of("cas", observedVersion),
                        "data", fullPayload
                )
        );
    }
}
```

`relativePath` must be selected or validated within an application-permitted path space. Never accept arbitrary paths from HTTP callers to avoid reading/updating another tenant's secrets. In production, prefer tested API abstractions and workload tokens from Kubernetes Auth/AppRole; never embed tokens in source code.

## 10. JUnit 5 + Testcontainers: Integration Tests with a Real Vault

Testcontainers provides `org.testcontainers.vault.VaultContainer`, supporting running a Vault dev instance inside a container and executing `vault` init commands. Docker/a container runtime is required in the test environment. Never use production Vault or a real root token.

### 10.1. Setting up fixtures with two KV mounts

Example test with Java 17+, JUnit 5, Spring Vault, and the Testcontainers Vault module. Pin consistent dependency versions via your project's BOM/build; image tag `1.18` is an illustrative fixed tag for stable tests and does not represent the latest Vault release.

```java
import java.net.URI;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.core.VaultVersionedKeyValueOperations;
import org.springframework.vault.support.Versioned;
import org.testcontainers.vault.VaultContainer;

import static org.junit.jupiter.api.Assertions.*;

class KvV1V2CasIT {

    private static final String LAB_TOKEN = "only-for-ephemeral-vault-dev";

    @Test
    void kv1OverwriteAndKv2CasConflict() {
        try (VaultContainer<?> vault = new VaultContainer<>(
                "hashicorp/vault:1.18")
                .withVaultToken(LAB_TOKEN)
                .withInitCommand(
                        "secrets enable -path=kv1 -version=1 kv",
                        "secrets enable -path=kv2 -version=2 kv")) {

            vault.start();

            VaultTemplate template = new VaultTemplate(
                    VaultEndpoint.from(
                            URI.create(vault.getHttpHostAddress())),
                    new TokenAuthentication(LAB_TOKEN));

            VaultKeyValueOperations kv1 =
                    template.opsForKeyValue("kv1", KeyValueBackend.KV_1);
            VaultVersionedKeyValueOperations kv2 =
                    template.opsForVersionedKeyValue("kv2");

            // KV v1: put replaces the entire payload.
            kv1.put("tests/v1", Map.of(
                    "state", "old", "owner", "writer"));
            kv1.put("tests/v1", Map.of("state", "new"));

            Map<String, Object> v1Data =
                    kv1.get("tests/v1").getData();
            assertEquals("new", v1Data.get("state"));
            assertFalse(v1Data.containsKey("owner"));

            // KV v2: initial write with CAS=0 creates version 1.
            Versioned.Metadata created = kv2.put(
                    "tests/cas",
                    Versioned.create(
                            Map.of("state", "v1"),
                            Versioned.Version.unversioned()));
            assertEquals(1, created.getVersion().getVersion());

            Versioned<Map<String, Object>> snapshot =
                    kv2.get("tests/cas");
            assertNotNull(snapshot);
            assertEquals(1, snapshot.getVersion().getVersion());

            // Writer A uses CAS=1 => version 2.
            Versioned.Metadata updated = kv2.put(
                    "tests/cas",
                    Versioned.create(
                            Map.of("state", "v2"),
                            snapshot.getVersion()));
            assertEquals(2, updated.getVersion().getVersion());

            // Writer B still holds version 1 snapshot => rejected.
            assertThrows(RuntimeException.class, () -> kv2.put(
                    "tests/cas",
                    Versioned.create(
                            Map.of("state", "stale"),
                            snapshot.getVersion())));

            Versioned<Map<String, Object>> current =
                    kv2.get("tests/cas");
            assertNotNull(current);
            assertEquals(2, current.getVersion().getVersion());
            assertEquals("v2", current.getData().get("state"));
        }
    }
}
```

**Meaning of assertions:** after A writes version 2, B sends version 1 and is rejected; current version stays 2 and `state` stays `v2`. This is proof that CAS works against a **real Vault backend**. In real projects, catch a more specific exception (such as an HTTP exception with status 400) per your Spring Vault/HTTP client version, rather than treating every exception as a CAS error.

**Sample limitation:** this test uses the root token **strictly inside a Vault dev container** to isolate API/version behavior; it does not verify real policies. A separate test must issue a workload token with restricted ACLs to verify read/write permissions and 403s. The test also does not prove every method compiles identically across all library versions; choose compatible Spring Vault/Testcontainers versions in your actual build.

### 10.2. Separating tests to avoid ordering dependencies

If an entire suite shares one `VaultContainer` to reduce startup time, each test should use a fresh path; never rely on `current_version=1` at a path written by other tests. You can use `UUID.randomUUID()` to generate a **non-sensitive** suffix in fixtures. Still clean up test secrets when needed, and avoid accidentally deleting keys belonging to other running tests.

### 10.3. Verifying the failure reason, not just catching any exception

A passing CAS conflict test requires all three:

1. Writing with the stale version fails specifically due to **CAS mismatch**, not TLS/403/wrong mount errors.
2. Current version **does not increment** after the failed request.
3. The latest payload **is not overwritten**.

If `assertThrows(RuntimeException.class, ...)` catches a random network error, the test can pass falsely. Therefore, in production test suites, also check the error details or HTTP status/backend log (with secrets redacted), then read back from Vault to prove no side effects occurred.

## 11. Concurrency Testing: Two Writers Reading the Same Version

CAS becomes critical when two application instances or two jobs edit the same key concurrently. In practice, both A and B can read `version=8` before either writes. With `cas=8`, **at most one** write succeeds and creates version 9; the other receives a CAS mismatch. Which writer wins depends on scheduling and networking.

### 11.1. Barrier-synchronized concurrency scenario

```mermaid
sequenceDiagram
    participant A as Java instance A
    participant B as Java instance B
    participant V as Vault KV v2
    A->>V: GET tests/compete
    V-->>A: value=base, version=8
    B->>V: GET tests/compete
    V-->>B: value=base, version=8
    Note over A,B: Test harness opens barrier
    par Both writers submit simultaneously
        A->>V: PUT cas=8, value=from-A
    and
        B->>V: PUT cas=8, value=from-B
    end
    V-->>A: One result: success or CAS mismatch
    V-->>B: Other result: CAS mismatch or success
    Note over V: current_version=9, exactly one value wins
```

Pseudocode for JUnit (assuming `kv2` and a fixture at the current version):

```java
// 1. Setup before launching both tasks.
Versioned<Map<String, Object>> a = kv2.get(path);
Versioned<Map<String, Object>> b = kv2.get(path);

assertNotNull(a);
assertNotNull(b);
assertEquals(a.getVersion(), b.getVersion());

// 2. Both tasks await the same CountDownLatch; each calls
//    kv2.put(path, Versioned.create(payload, oldVersion)).
// 3. Release the latch. Collect both Futures (each with a timeout).
// 4. Assert successCount == 1, casConflictCount == 1.
// 5. Read latest: version == oldVersion + 1,
//    payload is intact from the winning writer.
```

Why not simply run `Thread.sleep(10)` and let two threads write? Scheduling is non-deterministic: B might read the new version after A finishes, causing **both writes to succeed sequentially** instead of contesting the same snapshot. **Reading beforehand for both and using a barrier** reliably reproduces the target race.

### 11.2. CAS retries must resolve business conflicts

Suppose A wants to change `smtp-host` and B wants to change `smtp-port`. If both read version 3 and perform a **full PUT** with their respective edited maps, B gets a mismatch after A wins. A safe handling flow:

1. B re-reads version 4 and the **complete latest payload**.
2. B checks whether A's changes are compatible with B's intended change.
3. B builds a merged payload retaining all required fields.
4. B writes with `cas=4`; if another conflict occurs, repeat with a **retry cap**, backoff, and deadline.
5. On a business conflict or retry exhaustion, report a clear error to the caller to decide.

**Never** automatically bump `cas` from 3 to 4 and resubmit the stale full payload: that defeats CAS and silently drops A's changes. CAS prevents *lost updates* at the storage layer; business-level conflict resolution remains the application's responsibility.

### 11.3. Properties to verify under concurrency

| Property | Right Assertion | Bug Indicator |
| --- | --- | --- |
| Version atomicity | One update wins cleanly in full | Partial fields from A and B get mixed under full put |
| No lost updates | Writer with stale version is rejected | Stale writer succeeds despite CAS |
| Monotonic versions | Successful write increments version by one | Failed write creates an unintended version |
| Safe retries | Retry after re-read uses new version and reconciled payload | Blind retry overwrites another writer's data |
| No secret leaks | CAS errors log non-sensitive path/test ID, versions, status | Logs contain `password`, tokens, full payloads, or real data |

## 12. Distinguishing PUT, PATCH, and Version Lifecycle

### 12.1. PUT replaces the entire payload

Suppose KV v2 version 2 contains:

```json
{
  "host": "smtp-a.internal",
  "port": 587,
  "tls": true
}
```

A `PUT`/`POST` sending only `{"data":{"port":465}}` creates a new version containing **only the `port` field**. The other fields are not automatically preserved, even with a matching CAS. To change one field while preserving the rest, construct a **merged full payload** from the current snapshot or use **KV v2 PATCH**.

### 12.2. PATCH is JSON merge patch, also supporting CAS

KV v2 provides the endpoint:

```http
PATCH /v1/kv2/data/tests/config HTTP/1.1
X-Vault-Token: <test-workload-token>
Content-Type: application/merge-patch+json

{
  "options": {
    "cas": 2
  },
  "data": {
    "port": 465
  }
}
```

PATCH follows *JSON Merge Patch*: omitted fields are preserved; provided fields overwrite with new values; `null` removes the field per merge-patch rules rather than storing literal null. PATCH only applies to existing keys, and `cas` for PATCH must be greater than 0 if provided. Before using it, verify your Vault edition/version supports the endpoint and the required ACL capability for PATCH (typically `patch`—do not assume `update` alone suffices).

**Do not confuse:**
- CAS is a **version** precondition on the operation.
- PUT vs. PATCH is **full replacement vs. partial update** data semantics.

If a workload requires JSON merge patch semantics plus optimistic concurrency, write dedicated tests verifying both properties; never switch full PUTs to PATCH without testing nested fields and `null` values.

### 12.3. Soft delete, undelete, destroy, and CAS

In KV v2:

- `DELETE /kv2/data/<path>` soft-deletes the current version (or use `/kv2/delete/<path>` to target specific versions); versions can be recovered via `undelete` unless destroyed.
- `POST /kv2/undelete/<path>` restores readability of soft-deleted versions; do not create a new secret with `cas=0`.
- `PUT/POST /kv2/destroy/<path>` permanently erases key material of selected versions; `undelete` cannot restore destroyed versions.
- `DELETE /kv2/metadata/<path>` removes all metadata and versions of the key, which is far more destructive than soft delete; tests must use isolated lab keys only.

Lab CLI example using an **isolated** path, separate from `tests/cas` with CAS enabled to avoid interference:

```bash
vault kv put -mount=kv2 tests/lifecycle state=version1
vault kv put -mount=kv2 tests/lifecycle state=version2
vault kv delete -mount=kv2 tests/lifecycle

# After soft delete, reading latest may return no data:
vault kv get -mount=kv2 tests/lifecycle

# Restore version 2 if not destroyed:
vault kv undelete -versions=2 -mount=kv2 tests/lifecycle
vault kv get -version=2 -mount=kv2 tests/lifecycle

# Run only in isolated tests: permanently destroy version 1.
vault kv destroy -versions=1 -mount=kv2 tests/lifecycle
```

Tests must inspect `deletion_time`/`destroyed` in metadata rather than inferring deletion solely from a failed latest read. In particular, **soft delete does not reset CAS to 0** because the path retains metadata and its current version.

## 13. Testing Authorization, API Errors, and Reliability

| Test | Fault Injection | PASS Condition |
| --- | --- | --- |
| Reading KV v2 with v1 API | Call `GET kv2/tests/item` instead of `kv2/data/...` | Clear path error; fix to exact path |
| Reader attempts update | Read-only token sends `POST kv2/data/...` | HTTP 403; data and version unchanged |
| Writer lacks metadata permission | Call `POST kv2/metadata/...` | Rejected; configuration unchanged |
| Write missing CAS when required | `cas_required=true`, body lacks `options.cas` | Fails; version does not increment |
| CAS=0 on existing path | Repeat create-if-absent | Conflict; data remains intact |
| Stale CAS | Read version N, another writer writes N+1, attempt N | Conflict; latest stays winning version |
| Valid CAS with incomplete payload | Full PUT missing fields | Write succeeds with wrong schema → schema test must catch it |
| PATCH without matching ACL | Token has `update` but lacks `patch` when endpoint requires it | 403; policy grants exact capability |
| Token expires between read and CAS | Read N succeeds; token revoked before POST | 403; not treated as CAS conflict |
| Timeout after CAS write | Request may have committed while response was lost | Re-read version/payload before retrying |
| Vault sealed/503 | Lab seals or blocks API in test | App fails closed; no plaintext write, no infinite retries |
| Two competing writers | Both read N, send CAS=N | Exactly one succeeds; latest is N+1 |
| Soft delete + CAS=0 | DELETE latest, attempt create with CAS=0 | Fails because metadata remains |
| Destroy old version | Destroy version 1, attempt read/undelete | Destroyed version content cannot be recovered |

### 13.1. Handling CAS errors in Java

Regardless of whether you choose the raw API or Spring Vault's typed API, distinguish:

- **CAS conflict:** Vault data already moved to a newer version; return a business conflict error (e.g., HTTP 409 from the *application API*) or perform bounded read/merge/retry.
- **ACL/Token error:** 403 from credentials/policy; fix only via proper workload auth, never by broadening permissions.
- **Payload/schema error:** 400 from malformed input; fix the request, do not retry endlessly.
- **Vault/network error:** timeout/5xx; may require reconciliation because the write might have committed while the response was lost.

The HTTP status code returned by Vault for a CAS mismatch is not necessarily 409; **do not** hardcode `409` as the Vault backend status. At the application API layer, mapping a CAS conflict to HTTP 409 is an application design choice.

Never log plaintext, tokens, passwords, or full bodies. Log only a safely generated request correlation ID, non-sensitive test path, current version, expected version, error category, and timestamp. Never retry endlessly when networking recovers.

## 14. Lab Matrix and Acceptance Criteria

| ID | Objective | Primary Action | PASS When |
| --- | --- | --- | --- |
| **T01** | KV v1 read/write | Put twice on same path | Second write replaces entire old payload, no version |
| **T02** | KV v2 versioning | Put 1st, 2nd then read latest | Version increments 1 to 2; data accurate |
| **T03** | Read old version | `kv get -version=1` | Reads v1 if retained, latest remains v2 |
| **T04** | CAS create | `put -cas=0` on new key | Version 1 |
| **T05** | Duplicate CAS create | Repeat `put -cas=0` | Fails; data/version unchanged |
| **T06** | CAS update | Read version N, put CAS=N | Version N+1 |
| **T07** | Stale CAS | Resubmit CAS=N after T06 | Fails; version stays N+1 |
| **T08** | CAS required | Enable `-cas-required`, attempt write without CAS | Rejected |
| **T09** | Competing writers | Two clients read same N and write concurrently | One success, one conflict |
| **T10** | KV v2 full replace PUT | Put omitting a field | Old field gone from new version |
| **T11** | KV v2 PATCH | PATCH one field with matching CAS | Other fields preserved, version increments |
| **T12** | Soft delete | Delete latest | Reading latest fails; metadata still present |
| **T13** | Undelete | Restore surviving version | Data of that version readable again |
| **T14** | Destroy | Destroy selected version | Destroyed version cannot be recovered |
| **T15** | ACL | Reader token tries write; writer edits metadata | 403, zero side effects |
| **T16** | Java Spring Vault | Use `opsForKeyValue` and `opsForVersionedKeyValue` | Matches each engine's semantics and schema |
| **T17** | Lost response | Simulate timeout after CAS write | Readback verifies result before retrying |
| **T18** | Secret freshness | Updater writes new version, reader reloads | Reader observes new version; never uses half-payload |

**Output report of each test** should contain test ID, test engine/mount, test path, expected version, observed version, error category, readback result, and PASS/FAIL. Never store secret values, tokens, or credential-bearing response bodies.

## 15. Pre-Production Checklist for Java Applications

- [ ] Verified whether the mount is KV v1 or v2; `VaultTemplate`/Spring Vault uses the matching API version.
- [ ] HCL policy paths use **real API paths**, especially `kv2/data/...` and `kv2/metadata/...`.
- [ ] Workload auth follows least-privilege policies; permissions are never tested with root tokens.
- [ ] KV v1 is understood as unversioned overwrite without CAS; never build concurrency control assuming non-existent versions.
- [ ] KV v2 uses `Versioned`/`options.cas` whenever lost-update protection is required.
- [ ] Create-if-absent uses CAS=0; updating existing keys uses CAS=current_version.
- [ ] `cas_required` is enabled where needed and writes omitting CAS are tested to be rejected.
- [ ] On every CAS conflict, re-read, compare, and resolve conflicts before retrying; enforce deadlines and attempt caps.
- [ ] Clear understanding of full PUT vs. PATCH; omitted fields and `null` in merge patches have different semantics.
- [ ] Soft delete does not erase metadata; destroyed versions cannot be recovered.
- [ ] Integration tests exist using a real Vault, two concurrent writers, negative ACL tests, and post-error readbacks.
- [ ] Logging redacts secrets; tests use synthetic data, isolated paths, and safe cleanup.
- [ ] In production, never use CAS as a substitute for tenant authorization, schema validation, or business rollback.

## 16. Official Documentation

- [HashiCorp Vault — KV secrets engine: comparing KV v1/v2 and API paths](https://developer.hashicorp.com/vault/docs/secrets/kv)
- [HashiCorp Vault — KV v1 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v1)
- [HashiCorp Vault — KV v2 API: CAS, PATCH, metadata, deletion](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2)
- [HashiCorp Vault — `vault kv put` and `-cas` flag](https://developer.hashicorp.com/vault/docs/commands/kv/put)
- [HashiCorp Vault — `vault kv metadata`](https://developer.hashicorp.com/vault/docs/commands/kv/metadata)
- [Spring Vault — `VaultOperations` and KV operations](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html)
- [Spring Vault — `VaultVersionedKeyValueOperations`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultVersionedKeyValueOperations.html)
- [Spring Vault — `Versioned` and `Versioned.Version`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/Versioned.html)
- [Testcontainers Java — HashiCorp Vault module](https://java.testcontainers.org/modules/vault/)
