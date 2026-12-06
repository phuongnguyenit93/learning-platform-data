# Comparing Repositories with the KV API Using the Same Input Data

## 1. Context of This Integrated Practice

In **Spring Vault (SPRING_VAULT)**, the same KV secret can be accessed through multiple API layers:

- **Vault Repository**: uses the Spring Data model, an entity annotated with `@Secret`, an `@Id` identifier, a repository extending `CrudRepository`, and a converter mapping Java objects.
- **Vault Key-Value API**: uses `VaultOperations.opsForKeyValue(...)` or `opsForVersionedKeyValue(...)`, where the application works directly with keys and documents.
- **Low-level KV v2 API**: uses `VaultTemplate`/`VaultOperations` with path `secret/data/...`, reading payload `data.data`, metadata `data.metadata`, and explicitly sending `options.cas` for conditional updates.

All three can access **the same Vault data source**, yet **their Java outputs, metadata, paths, versions, and delete behaviors are not identical**. Repositories add entity mapping, ID queries, and optimistic locking; the KV API offers direct control over documents and metadata.

This **Integrated Practice** lesson aims at **"Comparing Repositories with the KV API Using the Same Input Data."** The exercise targets a Java application using Spring Vault, workload authentication, and least-privilege policies. You will write a sample entity, configure both a repository and the KV v2 API, perform bidirectional round-trips, test CAS, soft deletes, permission errors, and build integration tests.

**Scope note:** this lesson covers the **KV secrets engine**, not repositories for dynamic database credentials, Transit ciphertexts, or PKI certificates. Vault auth tokens have their own lifecycle; KV v2 tracks **versions**, not **dynamic leases**. Run examples strictly with **dummy, non-sensitive data** against an isolated test Vault.

## 2. Target Outcomes and Comparison Criteria

When complete, both access paths must align on **business values**, **paths**, **current version**, **update semantics**, and **effective permissions**.

| Criterion | Repository | KV API v2 | PASS condition |
| --- | --- | --- | --- |
| Identity | `@Id id` + `@Secret` keyspace | Relative path inside mount | Same ID maps to the same secret |
| Data | Java entity via `VaultConverter` | JSON document/map | Business fields match identically |
| Java type metadata | Converter may write `_class` | Visible directly in JSON | Never mistake `_class` for business data |
| Version | `@Version` | `metadata.version` | Both read the same current version |
| Concurrent updates | Spring Data optimistic locking | `options.cas` | Stale writes are rejected |
| Deletion | `deleteById` or `delete(entity)` | KV v2 delete API | Never confuse soft delete with destroy |
| Listing | `findAll`, `count` require list | LIST metadata prefix | Equivalent results over a stable snapshot |
| Permissions | Repository requires mount discovery and matching endpoints | Data/metadata permissions per operation | Tests use a workload token, never root |

**Key takeaway:** never compare with `Objects.equals(repoEntity, vaultResponse)`. A repository entity and a raw `VaultResponse` differ in structure, metadata, and Java types. **Normalize to expected business fields** before comparing.

## 3. Lab Architecture and Data Flow

Assume `orders-api` stores test settings in KV v2 under mount `secret`.

~~~mermaid
flowchart LR
    IN[Same input: id, serviceName, enabled, labels] --> R[Spring Data Vault Repository]
    IN --> K[Vault KV v2 API]
    R --> CONV[VaultConverter: entity -> JSON]
    CONV --> E[(Vault KV v2: secret/compare-lab/id)]
    K --> RAW[HTTP KV v2: data + metadata]
    RAW --> E
    E --> M[Compare business fields + version]
    M --> V[Assertions and test report]
~~~

One single **logical path** is used throughout:

~~~text
Vault KV v2 mount:               secret
Repository keyspace:             compare-lab
Entity ID:                       case-001
Logical KV path:                 compare-lab/case-001

HTTP read/write:                 /v1/secret/data/compare-lab/case-001
HTTP metadata:                   /v1/secret/metadata/compare-lab/case-001
Spring Vault low-level path:     secret/data/compare-lab/case-001
Spring Vault versioned KV path:  compare-lab/case-001
Repository lookup key:           case-001
~~~

Common pitfall: `VaultOperations.read("secret/data/compare-lab/case-001")` uses the **full path** with `data/`, whereas `opsForVersionedKeyValue("secret").get("compare-lab/case-001")` takes the **relative path** and injects `data/` over HTTP automatically. Mixing the two causes 404s or writes to unintended keys.

## 4. Preparing the Test Vault and Permissions

### 4.1. Enabling KV v2 in an Isolated Environment

Vault CLI examples run with admin rights **strictly in the lab**:

~~~bash
# Run once when mount "secret" does not yet exist.
vault secrets enable -path=secret -version=2 kv

# Verify mount reports type=kv, options version=2.
vault secrets list -detailed

# Create a sample key to confirm the API works.
vault kv put -mount=secret compare-lab/sanity serviceName=orders
vault kv get -mount=secret compare-lab/sanity
~~~

If mount `secret` already exists, **do not re-enable it or alter its config unconditionally**. Give each test suite its own Vault instance, namespace, or isolated mount; never write to production secrets. CLI commands use harmless dummy data—never place real passwords or tokens into shell history.

### 4.2. Least-Privilege Policy for Tested Operations

Example policy for the **lab workload**:

~~~hcl
# Write, read, and soft-delete keys within the keyspace.
path "secret/data/compare-lab/*" {
  capabilities = ["create", "read", "update", "delete"]
}

# List by prefix and read version/deletion metadata.
path "secret/metadata/compare-lab" {
  capabilities = ["list"]
}

path "secret/metadata/compare-lab/*" {
  capabilities = ["read", "list"]
}

# Some Spring Vault flows require mount discovery.
# Verify actual ACLs and Vault deployment policies.
path "sys/internal/ui/mounts/secret" {
  capabilities = ["read"]
}

path "sys/internal/ui/mounts/secret/*" {
  capabilities = ["read"]
}
~~~

**Explanation:**

- `secret/data/...` handles secret data; `secret/metadata/...` supports metadata inspection and LIST.
- Repositories may look up the engine/mount via `sys/internal/ui/mounts/...`. If mount lookup is blocked by policy or Vault settings, the repository can fail even when direct HTTP KV reads succeed.
- Never grant `sys/mounts/*`, Vault root, or `secret/*` to a workload exercising one prefix.
- In real applications, `read/write` and `list/delete` are normally split by use case; the policy above reflects the **permissions needed for this integrated lab**, not a blanket recommendation for production services.

Even with the illustrative mount discovery policy, `sys/internal/ui/mounts` behavior depends on Vault's preflight enforcement and server version. **Verify via integration tests using a real workload token** rather than assuming copy-pasted ACLs always suffice.

### 4.3. Workload Authentication

Calls from the repository and the KV API must share the **same `VaultTemplate`/`VaultOperations` configuration**, wired with an appropriate `ClientAuthentication` (Kubernetes, JWT, or AppRole). In the lab, a short-lived fixture test token is fine. Never hardcode root tokens in Java.

A common testing mistake is configuring the repository's `VaultTemplate` with a restricted workload policy while giving the raw HTTP client an admin token so all operations succeed. That invalidates any **permission and failure comparison**. If admin credentials are needed for setup/cleanup, keep them separate from both tested clients.

## 5. Shared Input Dataset

Use a simple dataset rich enough to test nested mapping:

~~~json
{
  "id": "case-001",
  "serviceName": "orders-api",
  "enabled": true,
  "labels": {
    "environment": "integration-test",
    "region": "apac"
  }
}
~~~

Here `id` identifies the repository path segment rather than necessarily being stored inside Vault's JSON payload. `serviceName`, `enabled`, and `labels` are the **business fields to compare**. All values are dummy data.

Design **two comparison modes**:

1. **Same key and same data:** repository writes `case-001`, raw KV API reads that exact key. Then the raw API performs a CAS update, and the repository reads it back.
2. **Two independent keys with the same business payload:** repository creates `repo-case-001`, raw API creates `api-case-001`; after normalizing away IDs/paths and technical metadata, both must yield identical business fields.

The first verifies **interoperability**; the second surfaces differences in **mapping and default fields** without falsely assuming two independent writes must share the same version number.

## 6. Setting Up the Spring Data Vault Repository

### 6.1. Dependencies and Versions

Vault repositories build on Spring Data Commons and Spring Data KeyValue. In Maven, align with a compatible BOM for your Spring Boot/Spring Vault version, then add the needed artifacts:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.vault</groupId>
    <artifactId>spring-vault-core</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.data</groupId>
    <artifactId>spring-data-keyvalue</artifactId>
  </dependency>
</dependencies>
~~~

In real projects, `spring-data-commons` is pulled transitively from the Spring Data ecosystem. **Never cherry-pick arbitrary versions while ignoring the Spring Boot BOM / Spring Data BOM**: repository abstractions, `@Version`, and mapping require aligned dependencies. Spring Vault has supported KV v2 repositories since 2.4; features and interfaces evolve across versions, so check docs matching your dependency tree.

### 6.2. Domain Entity Annotated with `@Secret`, `@Id`, and `@Version`

Provide a JavaBean with a no-arg constructor for clean converter mapping:

~~~java
package com.example.vaultlab;

import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.vault.repository.mapping.Secret;

@Secret(value = "compare-lab", backend = "secret")
public class LabSetting {

    @Id
    private String id;

    @Version
    private Long version;

    private String serviceName;
    private boolean enabled;
    private Map<String, String> labels = new LinkedHashMap<>();

    public LabSetting() {}

    public LabSetting(String id, String serviceName,
            boolean enabled, Map<String, String> labels) {
        this.id = id;
        this.serviceName = serviceName;
        this.enabled = enabled;
        this.labels = new LinkedHashMap<>(labels);
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public Long getVersion() {
        return version;
    }

    public void setVersion(Long version) {
        this.version = version;
    }

    public String getServiceName() {
        return serviceName;
    }

    public void setServiceName(String serviceName) {
        this.serviceName = serviceName;
    }

    public boolean isEnabled() {
        return enabled;
    }

    public void setEnabled(boolean enabled) {
        this.enabled = enabled;
    }

    public Map<String, String> getLabels() {
        return labels;
    }

    public void setLabels(Map<String, String> labels) {
        this.labels = new LinkedHashMap<>(labels);
    }
}
~~~

Annotation roles:

- `@Secret(value="compare-lab", backend="secret")`: picks the **keyspace** and mount `secret`. Using `@Secret` without arguments derives a keyspace from the entity name that would not match the path here.
- `@Id`: `String` identifier forming the trailing segment of `compare-lab/<id>`. Never use real usernames or passwords as IDs.
- `@Version`: KV v2 version for optimistic locking; the numeric `Long` maps to CAS on updates. It is not a business field to hand-populate in JSON documents.
- `labels`: nested map used to verify both the converter and raw JSON preserve key/value pairs accurately.

Never print `LabSetting.toString()` containing real secrets to logs when applying this pattern to sensitive data. This study class holds only dummy values.

### 6.3. Repository Interface and Spring Configuration

~~~java
package com.example.vaultlab;

import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface LabSettingRepository
        extends CrudRepository<LabSetting, String> {

    List<LabSetting> findByIdStartingWith(String prefix);
}
~~~

~~~java
package com.example.vaultlab;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.repository.configuration.EnableVaultRepositories;

@Configuration
@EnableVaultRepositories(basePackageClasses = LabSettingRepository.class)
public class VaultRepositoryConfiguration {
    // Shared VaultTemplate/VaultOperations configured via the application's
    // authentication, TLS, and endpoint beans.
}
~~~

With Spring Vault 4.x or a matching release, `@EnableVaultRepositories` enables repositories and wires them to `VaultTemplate`/`VaultOperations`. If multiple `VaultTemplate` or `KeyValueTemplate` beans exist, specify explicit bean refs instead of letting the repository bind to the wrong client.

Repositories **do not use SQL**: `findByIdStartingWith` typically starts with a **LIST keys** call on the KV prefix, filters IDs, and fetches each matching entity. Vault has no backend index on `serviceName` or `enabled`. Paging and sorting can also trigger many HTTP calls. Never treat Vault Repository like a database query engine over millions of records.

## 7. Reading and Writing the Same Key via Repository

### 7.1. Repository Writes First

~~~java
LabSetting input = new LabSetting(
        "case-001",
        "orders-api",
        true,
        Map.of(
                "environment", "integration-test",
                "region", "apac"));

LabSetting saved = repository.save(input);
LabSetting fromRepository =
        repository.findById("case-001").orElseThrow();

assertThat(fromRepository.getServiceName())
        .isEqualTo("orders-api");
assertThat(fromRepository.isEnabled()).isTrue();
assertThat(fromRepository.getLabels())
        .containsEntry("region", "apac");
assertThat(fromRepository.getVersion())
        .isNotNull()
        .isPositive();
~~~

This is a **JUnit + AssertJ sketch** where `repository` is injected by the Spring test context. `repository.save()` may return an entity whose version was updated by the converter; **always re-read from Vault** before comparing metadata rather than assuming the input object was mutated in place.

### 7.2. What Does the Repository Store in Vault?

Documents written by `VaultConverter` typically resemble:

~~~json
{
  "_class": "com.example.vaultlab.LabSetting",
  "serviceName": "orders-api",
  "enabled": true,
  "labels": {
    "environment": "integration-test",
    "region": "apac"
  }
}
~~~

`_class` is a Spring Data mapping **type hint**, not a user-entered business field. Under default mapping rules, `@Id` lives in the path and `@Version` maps to KV v2 metadata. Never assert that raw JSON must include `id` and `version` fields just like the input payload.

Actual stored payloads can differ depending on `VaultCustomConversions`, type aliases, annotations, or converter version. **Integration tests must observe actual stored documents** rather than hardcoding an uncontracted layout.

## 8. Using VaultOperations to Read the Exact Key Written by Repository

### 8.1. Low-Level KV v2 API

~~~http
GET /v1/secret/data/compare-lab/case-001
X-Vault-Token: <WORKLOAD_TOKEN>
~~~

Abbreviated response:

~~~json
{
  "data": {
    "data": {
      "_class": "com.example.vaultlab.LabSetting",
      "serviceName": "orders-api",
      "enabled": true,
      "labels": {
        "environment": "integration-test",
        "region": "apac"
      }
    },
    "metadata": {
      "version": 1,
      "created_time": "2026-11-25T10:00:00Z",
      "deletion_time": "",
      "destroyed": false
    }
  }
}
~~~

`version: 1` applies to a brand-new key; **never assume every test starts at version 1** if fixtures are reused. Each new write on the same key increments the version.

### 8.2. Adapter Reading Raw Data and Version

~~~java
package com.example.vaultlab;

import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;
import java.util.regex.Pattern;

import org.springframework.stereotype.Component;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Component
public final class RawKvV2Adapter {

    private static final String PREFIX =
            "secret/data/compare-lab/";

    // Prevent arbitrary IDs from injecting extra slashes/path segments.
    private static final Pattern ID_PATTERN =
            Pattern.compile("[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}");

    private final VaultOperations vault;

    public RawKvV2Adapter(VaultOperations vault) {
        this.vault = vault;
    }

    public KvSnapshot read(String id) {
        String path = path(id);
        VaultResponse response = vault.read(path);
        Map<String, Object> outer = requireData(response);

        Map<String, Object> document = objectMap(
                outer.get("data"), "data");
        Map<String, Object> metadata = objectMap(
                outer.get("metadata"), "metadata");

        int version = positiveVersion(
                metadata.get("version"));

        return new KvSnapshot(
                Collections.unmodifiableMap(
                        new LinkedHashMap<>(document)),
                version);
    }

    public int replaceAtVersion(
            String id, int expectedVersion,
            Map<String, Object> completeDocument) {

        if (expectedVersion <= 0) {
            throw new IllegalArgumentException(
                    "Expected existing positive version");
        }
        Objects.requireNonNull(completeDocument, "completeDocument");

        Map<String, Object> request = Map.of(
                "options", Map.of("cas", expectedVersion),
                "data", new LinkedHashMap<>(completeDocument));

        VaultResponse response = vault.write(path(id), request);

        return positiveVersion(
                requireData(response).get("version"));
    }

    private static String path(String id) {
        if (id == null || !ID_PATTERN.matcher(id).matches()) {
            throw new IllegalArgumentException("Invalid secret id");
        }
        return PREFIX + id;
    }

    private static Map<String, Object> requireData(
            VaultResponse response) {
        if (response == null || response.getData() == null) {
            throw new IllegalStateException(
                    "Missing KV v2 response data");
        }
        return response.getData();
    }

    private static int positiveVersion(Object raw) {
        if (!(raw instanceof Number version)
                || version.intValue() <= 0) {
            throw new IllegalStateException("Invalid KV version");
        }
        return version.intValue();
    }

    private static Map<String, Object> objectMap(
            Object raw, String field) {
        if (!(raw instanceof Map<?, ?> map)) {
            throw new IllegalStateException(
                    "Missing KV field: " + field);
        }

        Map<String, Object> result = new LinkedHashMap<>();
        for (Map.Entry<?, ?> entry : map.entrySet()) {
            if (!(entry.getKey() instanceof String key)) {
                throw new IllegalStateException(
                        "Non-string KV map key");
            }
            result.put(key, entry.getValue());
        }
        return result;
    }

    public record KvSnapshot(
            Map<String, Object> document,
            int version) {}
}
~~~

The adapter performs three explicit duties:

1. Uses `secret/data/compare-lab/<id>` for KV v2 reads/writes without prepending `/v1/` in `VaultOperations`.
2. Separates the business document from `version` metadata.
3. On update, submits `options.cas` along with the **complete document** to prevent unconditional overwrites.

`replaceAtVersion` does not support creating new paths. For **create-only if absent**, provide a dedicated operation sending `cas=0`. Never pass `0` to an update method intended only for existing secrets.

**Data safety:** the adapter's map copy is a **shallow copy** and does not make nested maps or lists immutable. For complex sensitive structures, control mutation, validate schemas, and never log full `VaultResponse` objects.

## 9. Scenario 1 — Repository Writes, Raw KV API Reads

Using the **exact input dataset from section 5**:

~~~java
@Test
void repositoryWriteMustBeVisibleThroughRawKvApi() {
    String id = uniqueTestId("repo-to-api");

    LabSetting input = new LabSetting(
            id, "orders-api", true,
            Map.of("environment", "integration-test",
                   "region", "apac"));

    repository.save(input);

    LabSetting byRepository =
            repository.findById(id).orElseThrow();

    RawKvV2Adapter.KvSnapshot byApi = rawKv.read(id);

    assertThat(byApi.document().get("serviceName"))
            .isEqualTo(byRepository.getServiceName());
    assertThat(byApi.document().get("enabled"))
            .isEqualTo(byRepository.isEnabled());

    assertThat(byApi.document().get("labels"))
            .isEqualTo(byRepository.getLabels());

    assertThat(byApi.version())
            .isEqualTo(byRepository.getVersion().intValue());
}
~~~

`uniqueTestId()` is a fixture generating valid IDs like `repo-to-api-7a1b`. It must isolate keys per test run so concurrent tests never alter versions or data. Check `_class` presence when using the default converter, while excluding `_class` from business-field equality checks.

**Scenario conclusion:** the repository genuinely persists data in KV v2 at the expected path; the raw API reads the **exact same document** and version metadata.

## 10. Scenario 2 — Raw API Updates, Repository Reads Back

Next, reuse the repository-created key to change only `enabled`:

~~~java
@Test
void rawApiUpdateMustBeVisibleThroughRepository() {
    String id = uniqueTestId("api-to-repo");
    repository.save(new LabSetting(
            id, "orders-api", true,
            Map.of("environment", "integration-test",
                   "region", "apac")));

    RawKvV2Adapter.KvSnapshot before = rawKv.read(id);

    Map<String, Object> updated =
            new LinkedHashMap<>(before.document());
    updated.put("enabled", false);

    int newVersion = rawKv.replaceAtVersion(
            id, before.version(), updated);

    LabSetting byRepository =
            repository.findById(id).orElseThrow();

    assertThat(byRepository.isEnabled()).isFalse();
    assertThat(byRepository.getServiceName())
            .isEqualTo("orders-api");
    assertThat(byRepository.getLabels())
            .containsEntry("region", "apac");
    assertThat(byRepository.getVersion().intValue())
            .isEqualTo(newVersion);
}
~~~

Why **copy the raw document and change only one field**? Per KV v2 semantics, `POST /data/<path>` **replaces the entire data map** in the new version. Sending only `{"enabled":false}` would wipe `serviceName`, `labels`, and converter-written `_class`, causing subsequent repository reads to misbehave or lose data.

**Never update by bumping CAS to the current version while keeping a stale snapshot.** If another writer modified the document, re-read, reapply your intended edit, and submit the new CAS.

## 11. Scenario 3 — Same Business Payload, Two Separate Keys

This scenario compares the **write paths of both abstractions**, not just read compatibility.

### 11.1. Repository Creates Key A

~~~java
String repoId = uniqueTestId("repo");
repository.save(new LabSetting(
        repoId, "orders-api", true,
        Map.of("environment", "integration-test",
               "region", "apac")));
~~~

### 11.2. Raw API Creates Key B with CAS 0

The raw writer can submit a document matching the entity schema. Because a repository may rely on `_class` for type mapping, the test can write the corresponding class hint; in production, constrain allowed class names and never accept untrusted `_class` values from callers.

~~~java
String apiId = uniqueTestId("api");
String path = "secret/data/compare-lab/" + apiId;

Map<String, Object> apiDocument = Map.of(
        "_class", LabSetting.class.getName(),
        "serviceName", "orders-api",
        "enabled", true,
        "labels", Map.of(
                "environment", "integration-test",
                "region", "apac"));

vaultOperations.write(
        path,
        Map.of(
                "options", Map.of("cas", 0),
                "data", apiDocument));
~~~

This is a **create-only request**: it succeeds only if key B has no prior version history. If re-running with the same key, generate a fresh ID or clean up **in the test Vault** with proper permissions; never use CAS 0 to "recreate" a soft-deleted secret.

### 11.3. Comparing After Reading Back

~~~java
LabSetting fromRepoA =
        repository.findById(repoId).orElseThrow();
LabSetting fromRepoB =
        repository.findById(apiId).orElseThrow();

assertThat(fromRepoB.getServiceName())
        .isEqualTo(fromRepoA.getServiceName());
assertThat(fromRepoB.isEnabled())
        .isEqualTo(fromRepoA.isEnabled());
assertThat(fromRepoB.getLabels())
        .isEqualTo(fromRepoA.getLabels());
~~~

IDs A and B are **deliberately distinct**, as they are two independent keys. Versions may also differ if a key had prior history; never require `versionA == versionB` when comparing payloads. On clean fixtures both usually start at version 1, though tests need not assume that.

### 11.4. Why Not Treat the Raw Document as the Absolute Baseline?

Repositories may store `_class`, custom conversions, aliases, or type representations differing from raw input. When asserting business equivalence, project onto specific fields:

~~~java
record BusinessView(
        String serviceName,
        boolean enabled,
        Map<String, String> labels) {}

static BusinessView normalize(LabSetting entity) {
    return new BusinessView(
            entity.getServiceName(),
            entity.isEnabled(),
            Map.copyOf(entity.getLabels()));
}
~~~

Compare `normalize(fromRepoA)` with `normalize(fromRepoB)`, not raw JSON carrying technical metadata. Also include dedicated tests for the **mapping contract** to catch converter upgrades altering type hints or field names.

## 12. Scenario 4 — Repository `@Version` vs. KV API CAS

KV v2 protects concurrent updates with `options.cas`. Spring Vault Repositories use `@Version` to detect stale writes, typically throwing `OptimisticLockingFailureException` when another writer modified the secret.

### 12.1. Two Repository Readers on the Same Version

~~~java
@Test
void repositoryMustRejectStaleVersion() {
    String id = uniqueTestId("repo-cas");

    repository.save(new LabSetting(
            id, "orders-api", true,
            Map.of("environment", "integration-test")));

    LabSetting first =
            repository.findById(id).orElseThrow();
    LabSetting stale =
            repository.findById(id).orElseThrow();

    first.setServiceName("orders-api-v2");
    repository.save(first); // Version increments in Vault.

    stale.setEnabled(false);

    assertThatThrownBy(() -> repository.save(stale))
            .isInstanceOf(
                    org.springframework.dao
                            .OptimisticLockingFailureException.class);

    LabSetting latest =
            repository.findById(id).orElseThrow();

    assertThat(latest.getServiceName())
            .isEqualTo("orders-api-v2");
    assertThat(latest.isEnabled()).isTrue();
}
~~~

This test verifies more than an error message: it proves **a stale write never overwrites an already-committed update**. In environments with concurrent writers, isolate IDs and prevent other tests from touching the same path.

### 12.2. Repository Update Invalidates Stale Raw CAS

~~~java
@Test
void repositoryUpdateMustInvalidateOldRawCas() {
    String id = uniqueTestId("cross-cas");
    repository.save(new LabSetting(
            id, "orders-api", true, Map.of("region", "apac")));

    RawKvV2Adapter.KvSnapshot staleRaw = rawKv.read(id);

    LabSetting current =
            repository.findById(id).orElseThrow();
    current.setServiceName("orders-api-v2");
    repository.save(current);

    // Uses old version. Vault must reject this write.
    Map<String, Object> staleDocument =
            new LinkedHashMap<>(staleRaw.document());
    staleDocument.put("enabled", false);

    assertThatThrownBy(() ->
            rawKv.replaceAtVersion(
                    id, staleRaw.version(), staleDocument))
            .isInstanceOf(RuntimeException.class);

    LabSetting latest = repository.findById(id).orElseThrow();
    assertThat(latest.getServiceName())
            .isEqualTo("orders-api-v2");
    assertThat(latest.isEnabled()).isTrue();
}
~~~

**Note:** `RuntimeException` is only a minimal placeholder assertion in the raw API example. A rigorous integration test classifies the **CAS mismatch** response from Vault (typically HTTP 400 with check-and-set details) and **never** accepts network, 403, or 404 failures as proof that CAS worked.

For matching Spring Vault versions, `@Version` on the repository maps to CAS, while the raw API must send `options.cas` explicitly. If any writer omits CAS, it can overwrite another writer and break optimistic locking assumptions. Enable `cas_required` on the test mount/key to enforce CAS across all writers.

### 12.3. How to Retry Properly?

Upon a confirmed CAS mismatch:

1. Re-read the current key via repository or raw KV.
2. Check whether the **update intent** still makes sense against the new data.
3. Recompute the document from the new snapshot, preserving untouched fields.
4. Write with the new version and cap retry attempts.
5. If two writers modified the same field differently, return a **business conflict** rather than blindly merging.

Never treat 403 (token/policy error), 404 (wrong path/mount), or timeouts as CAS mismatches. After a POST timeout, you do not know whether Vault committed; reconcile version and contents before retrying.

## 13. Scenario 5 — Deleting via Repository and Reading via KV API

In **KV v2**, deleting a secret via repository normally performs a **DELETE of the latest version** per KV v2 semantics rather than permanently **destroying** all versions. Spring Vault also distinguishes deleting by ID from deleting an entity carrying `@Version`.

A test can verify:

~~~java
@Test
void repositoryDeleteMustHideLatestDataButKeepMetadata() {
    String id = uniqueTestId("delete");
    repository.save(new LabSetting(
            id, "orders-api", true,
            Map.of("environment", "integration-test")));

    repository.deleteById(id);

    assertThat(repository.findById(id)).isEmpty();

    VaultResponse metadata = vaultOperations.read(
            "secret/metadata/compare-lab/" + id);

    assertThat(metadata).isNotNull();
    assertThat(metadata.getData()).isNotNull();
}
~~~

Because history still exists, key metadata retains `current_version`, deletion state, and version history. **Never use `cas=0` to recreate a key that already has history**, even when `repo.findById(id)` returns empty.

Testing `undelete` or `destroy` requires **separate KV v2 APIs and permissions**; never grant such destructive privileges to workloads needing ordinary CRUD. Deleting an entity with `@Version` may target a specific version, differing from `deleteById`, which deletes the latest version.

## 14. Scenario 6 — findAll/list and Repository Query Limits

A repository can expose:

~~~java
Iterable<LabSetting> settings = repository.findAll();
long count = repository.count();

List<LabSetting> byPrefix =
        repository.findByIdStartingWith("case-");
~~~

Yet Vault KV **has no SQL query engine**:

- Repositories typically **LIST IDs under the prefix**, filter IDs, and fetch each matching secret individually.
- Derived queries primarily support predicates on **`@Id`**; never assume `findByEnabledTrue()` maps to an indexed query inside Vault.
- Paging and sorting may require listing IDs and loading many entities into memory before filtering/sorting in Java. Cost scales with secret count and HTTP calls.
- LIST requires separate permission on the KV v2 **metadata path**; `read` on data alone is insufficient.
- When concurrent writers create or delete keys during LIST + GET, `findAll()` is not guaranteed to reflect an atomic snapshot.

Example KV v2 HTTP LIST:

~~~http
LIST /v1/secret/metadata/compare-lab
X-Vault-Token: <WORKLOAD_TOKEN>
~~~

Vault returns key names under the prefix. Distinguish folder-like names ending with `/` from leaf keys; if a keyspace nests multiple levels, test repository mapping and LIST paths carefully. Avoid slashes in secret IDs when the lab assumes single-segment IDs.

**Performance check:** seed 10, 100, and 1,000 test keys, and measure HTTP request counts and latency of `findAll()` vs. `repo.findById(id)`. Never benchmark Vault repository throughput as if it were PostgreSQL or a search engine.

## 15. Matrix of Common Subtle Differences

| Aspect | Repository | Low-level KV API | How to compare properly |
| --- | --- | --- | --- |
| Path | `@Secret` backend/keyspace + `@Id` | Explicit `secret/data/keyspace/id` | Verify identical mount and key |
| `id` field | Usually the key's trailing segment | May not appear in payload | Compare ID from path; do not require JSON `id` |
| `version` field | From `@Version` | Inside `data.metadata.version` | Compare version; do not look for it inside document |
| `_class` field | Added by mapper as type hint | Visible/writable in raw API | Exclude from business comparisons |
| Nested maps | Converter maps to Java types | JSON objects | Compare map contents, not raw JSON strings |
| Write | `save` can use optimistic locking | POST with `data` and `options.cas` | Enforce CAS properly; avoid stale writes |
| Delete | Typically KV v2 soft delete | DELETE data or versioned API | Verify metadata still exists |
| List | Repository lists and filters | LIST metadata prefix | Verify list permission and snapshot consistency |
| Query | Primarily by ID; no secondary indexes | No SQL-like queries | Never equate repositories with databases |
| Errors | May translate to Spring Data exceptions | Vault/HTTP exceptions | Classify semantically, not by exception class equality |
| Permissions | Mount discovery + data/metadata | May need only specific data `read` | Test ACLs with the exact same token |
| Version compatibility | Requires aligned Spring Data/BOM | KV v2 API supported directly by Spring Vault | Check dependency tree and runtime mount |

**Core rule:** extra fields added by the mapper become part of the **storage contract** when multiple apps share a key. If a CLI tool or raw API overwrites and drops `_class` or nested fields, subsequent repository deserialization can break or change behavior. Document the shared schema whenever multiple writers exist.

## 16. Testing Errors and Observability in Integration Environments

Do not test only the happy path. Failures reveal where repositories and raw APIs diverge due to setup, policies, or conversion.

### 16.1. Mandatory Failure Scenarios

1. **Wrong mount version:** `secret` is not KV v2, or raw path has wrong `/data/`; the repository may fail during engine discovery.
2. **Missing mount discovery:** workload reads via raw API fine, yet repository fails querying `sys/internal/ui/mounts`.
3. **Missing LIST permission:** `findById` works, while `findAll/count` fails.
4. **Missing write permission:** repo `save` and raw POST are rejected by Vault; never fall back to a root token.
5. **Schema drift:** raw API writes `enabled="true"` as a string instead of boolean; converter may coerce or fail depending on config. Tests must enforce valid schemas rather than relying on accidental coercion.
6. **Missing type hint:** test a raw document lacking `_class` to see if the repository deserializes the concrete entity cleanly; never assume polymorphism works untested.
7. **CAS mismatch:** raw write with stale version is rejected; repository with `@Version` prevents stale overwrites.
8. **Timeout after write:** Vault may have created a new version even though the client timed out; never retry guessing CAS.
9. **Soft delete:** repository cannot read latest, yet metadata still holds historical versions.
10. **Expired/revoked auth token:** both paths must reflect the active token's permissions; with auto-reauthenticating SessionManagers, verify which token actually sent each request.
11. **Concurrent mutation between reads:** versions and fields no longer share a snapshot; use barriers or test locks during verification.
12. **Nested conversion errors:** lists, maps, nulls, or enums follow specific serialization rules and require round-trip testing.

### 16.2. Appropriate Metrics

| Suggested metric | Purpose |
| --- | --- |
| `vault_lab_repo_requests_total` | Count repository calls by operation/outcome |
| `vault_lab_raw_kv_requests_total` | Count raw KV calls by operation/outcome |
| `vault_lab_comparison_mismatch_total` | Count business or metadata discrepancies |
| `vault_lab_cas_conflicts_total` | Count writes rejected due to CAS mismatch |
| `vault_lab_missing_metadata_total` | Responses lacking valid version/metadata |
| `vault_lab_operation_seconds` | Measure latency per access path |
| `vault_lab_auth_forbidden_total` | Permission errors on paths or mount discovery |

These are **lab-proposed metric names**, not default Spring Vault metrics. Never put tokens, plaintext secrets, `VaultResponse`, sensitive label values, or high-cardinality IDs in metric labels. In production, Vault audit logs help trace accessed HTTP endpoints, with strict access controls on audit data.

## 17. Designing a Complete Integration Test Suite

### 17.1. Environment

Use a test Vault instance running KV v2, a workload-scoped policy, and a Spring test context. Use containers if supported by your build; never mint root tokens outside fixture bootstrapping. This guide does not require running Gradle/Maven or Docker while authoring docs.

**Recommended setup order:**

1. Start an isolated test Vault and enable KV v2 at mount `secret`.
2. Provision the workload policy and test auth method.
3. Share one `VaultTemplate`/`VaultOperations` across both the repository and raw adapter.
4. Enable `@EnableVaultRepositories` and confirm repository bean creation.
5. Give each test its own unique ID and dummy data; never share keys across parallel tests.
6. Tear down only within your test namespace/prefix, leaving other users' secrets untouched.

### 17.2. Test Matrix and Expected Outcomes

| Test | Key input | PASS outcome |
| --- | --- | --- |
| T1: Repo → API | A `LabSetting` with nested labels | Raw data matches business fields; valid metadata version |
| T2: API → Repo | Repository seeds, raw performs CAS update | Repo reads updated values and incremented version |
| T3: Two writers | Two entities read at same version | Stale writer rejected; new data preserved |
| T4: Raw stale CAS | Intervening repository update | Stale raw CAS rejected by Vault |
| T5: Create-only | Two raw `cas=0` writes on same path | Only one creates the key |
| T6: Delete | Repo `deleteById` | Latest unreadable, metadata still exists |
| T7: List | Multiple IDs in same keyspace | `findAll/count` work when LIST is permitted |
| T8: Missing LIST | Read-only token | `findById` works; `findAll` is blocked |
| T9: Wrong mount | Repo backend and API path diverge | Misconfiguration detected; no false equivalence |
| T10: Mapping drift | Raw omits `labels` or alters type | Test flags mismatch or conversion error |
| T11: Auth failure | Workload token lacks ACL | No unauthorized reads/writes out of scope |
| T12: Timeout | Dropped response after POST | Outcome marked unknown, requiring reconciliation |

### 17.3. Avoiding Flaky Tests

- Never assert an absolute version of `1` unless the fixture guarantees the key **never existed** and was never soft-deleted.
- Never compare `created_time` down to millisecond precision across two requests.
- When comparing repository vs. raw API, read the **same version** or serialize concurrent writers during comparison.
- Never "clean up" by calling `deleteById` and then reusing the same ID with CAS 0; soft delete preserves history.
- Never infer from HTTP 403 that the token expired; it may simply be missing policy capabilities.
- If a test loses connectivity, never conclude a raw write failed solely from the exception.
- With multi-replica systems, attach correlation IDs and non-sensitive test data, never logging secret values.

## 18. Guided Hands-On Practice

**Scenario:** the `orders-api` team already uses a repository to store test settings, while a CLI/migration tool accesses the KV API directly. Both code paths must interpret the same secret consistently.

**Steps:**

1. Set up KV v2 test Vault at mount `secret` with keyspace `compare-lab`.
2. Create a policy granting data read/write, metadata list, and required mount discovery; share one workload token across both clients.
3. Add Spring Vault and Spring Data KeyValue via a compatible BOM; create `LabSetting` with `@Secret`, `@Id`, and `@Version`.
4. Create `LabSettingRepository` and configure `@EnableVaultRepositories`.
5. Build `RawKvV2Adapter` using `VaultOperations`, separating document from metadata on read and enforcing CAS on write.
6. Save an entity via the repository; read the raw key and compare `serviceName`, `enabled`, `labels`, and `version`.
7. Perform a raw CAS update on the same key; read back via repository and confirm updated values.
8. Create two separate keys via both methods from **the same input**, normalize business fields, and compare.
9. Simulate one repository writer and one raw writer both updating from an old version; verify the stale writer fails.
10. Run delete-by-ID, read metadata, and explain why this is not destroy.
11. Benchmark `findAll/count`, isolate LIST permissions, and observe performance.
12. Test 403s, mount discovery, schema drift, timeouts, and fixture cleanup.

**Deliverables should include:**

- A diagram showing both code paths targeting the same KV v2 key.
- Shared JSON input sample and a PASS/FAIL table for T1–T12.
- A **redacted** screenshot or report showing version and mapping behavior.
- Concrete explanations of `_class`, `@Id`, `@Version`, `options.cas`, delete, and list.
- Recommendation on repository vs. raw API for a production use case, including permission and performance constraints.

### 18.1. Self-Assessment Questions

1. Given identical entity and raw JSON input, why do the returned Java objects differ structurally?
2. How do `@Secret(value, backend)` and `@Id` combine to form the Vault path?
3. Why does the raw KV v2 API use `secret/data/...` while `opsForVersionedKeyValue` omits `data/`?
4. Why can a repository store `_class` even though the original raw input lacked it?
5. How do repository `@Version` and KV v2 `metadata.version` relate?
6. When the raw API writes only `enabled=false` without preserving other fields, what is the risk?
7. When does `repo.findById()` succeed while `repo.findAll()` is denied?
8. Why does `repo.deleteById()` not prove a secret was destroyed?
9. If a raw CAS update fails, when is retrying safe and when must you return a conflict?
10. Why should derived repository queries never replace database indexes?
11. If two clients use Vault tokens with different policies, can you fairly compare the permissions of the two APIs?
12. After a POST timeout, what evidence proves whether the version changed due to your own request?

## 19. Conclusion and Choosing an Integration Approach

**Vault Repository** fits when a Java application wants an **entity model, CRUD, converters, and optimistic locking** over a relatively small, well-structured KV keyspace. The **Vault KV API** fits when you need **direct control over documents, metadata, versions, CAS, delete/undelete/destroy**, or interoperability outside Spring Data.

**Two layers are not two data stores:** when mount, keyspace, ID, and policies align, the repository and KV v2 API view **the exact same secret**. To prove it, use **identical input**, **compare normalized business fields instead of raw objects**, **check versions**, **enforce CAS**, **understand soft deletes**, and **test both directions**. Workload authentication, least-privilege policies, log redaction, timeout recovery, and real integration tests remain non-negotiable.

### References

- [Spring Vault — Vault Repositories](https://docs.spring.io/spring-vault/reference/vault/vault-repositories.html): `@Secret`, Spring Data repositories, mapping, optimistic locking, and revision history.
- [Spring Vault — Vault Secrets Engines / KV](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html): KV v1/v2 APIs and `VaultVersionedKeyValueOperations`.
- [Spring Vault — @Secret JavaDoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/mapping/Secret.html): backend/mount and keyspace.
- [HashiCorp Vault — KV v2 HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2): data, metadata, CAS, list, delete, undelete, and destroy.
- [Spring Data Commons — Repositories](https://docs.spring.io/spring-data/commons/reference/repositories.html): `CrudRepository`, repository methods, and query abstraction principles.

Code snippets and policies in this guide are for lab use; verify dependency compatibility, Vault server version, mount discovery, TLS, and actual bean wiring before production deployment.
