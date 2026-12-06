# CrudRepository with Save, Read, and Delete Operations in Spring Vault

## 1. Lesson Goal and Real-World Problem

In the **Vault Repository** chapter of the **SPRING_VAULT** module, Java applications typically use `VaultTemplate` to access HashiCorp Vault, store KV secrets, read sensitive configs, or interact with Transit/PKI. However, if an application has many Java objects to store in the KV secrets engine, manually assembling paths, converting `Map<String, Object>` to POJOs, and handling read/write calls gets repeated across multiple layers.

**Spring Vault Repositories** apply the **Spring Data Repository** model to Vault's KV secrets engine: an interface extending `CrudRepository<T, String>` exposes core operations such as `save`, `findById`, `existsById`, `findAll`, `count`, `deleteById`, and `delete`. Behind the scenes, Spring Vault uses `VaultTemplate`, mapping metadata, and Vault policies to fulfill requests.

Running example: a payment service stores **dummy** partner API keys in a KV v2 mount named `kv-app` under the `partner-credentials` keyspace. Each partner has a string `id`, a URL, and an API key. The application needs to **save**, **read back**, **update**, and **delete** records in Java, while properly understanding that KV v2 deletion is a soft delete that does not destroy data in older versions.

After this lesson, you will be able to:

- Configure entities with `@Secret` and `@Id`, and repositories with `CrudRepository` and `@EnableVaultRepositories`.
- Use `save` to create/update, `findById`/`existsById` to read, and `deleteById`/`delete` to delete.
- Distinguish logical paths `keyspace/id` from actual KV v1/KV v2 HTTP paths.
- Separate repository-based KV v2 deletion from version destruction and metadata/full-history deletion.
- Use `@Version` for optimistic locking to avoid overwriting concurrent versions.
- Write unit tests for business services and integration tests against a test Vault server while respecting ACLs, token lifecycles, and safe logging.

> **Assumptions:** Vault already has a KV v2 mount at `kv-app`, Spring Vault has an HTTPS connection and valid workload authentication, and Vault policies permit operations within the lesson's scope. Mount/role names, URLs, and API keys in the code are illustrative dummy values; never use production credentials.

## 2. What Is a Vault Repository Really?

A repository is an abstraction for operating on **key/value secrets**—not a relational database, not a JPA repository, and not a tool for operating across all Vault secrets engines.

~~~mermaid
flowchart LR
    A[Payment Service] --> B[PartnerCredentialRepository<br/>CrudRepository]
    B --> C[Spring Data Vault Repository<br/>Mapping + Converter]
    C --> D[VaultTemplate<br/>SessionManager]
    D --> E[Vault KV v2<br/>kv-app]
    E --> F[Secret key<br/>partner-credentials/partner-a]
~~~

| Component | Role | Key Takeaways |
|---|---|---|
| `@Secret` | Specifies the entity's **backend/mount** and **keyspace** | `backend="kv-app"`, `value="partner-credentials"`; not a full HTTP endpoint. |
| `@Id` | Marks the object identifier | Vault Repository IDs must be `String`. |
| `CrudRepository<Entity, String>` | Defines standard Spring Data CRUD methods | Executes **synchronously** against Vault KV. |
| `@EnableVaultRepositories` | Enables repository interface scanning | Requires compatible Spring Data components and a `VaultTemplate` bean. |
| `VaultConverter` | Converts POJOs to `SecretDocument`/JSON and back | Saving an object writes the entire document, not a field-level patch. |
| `VaultTemplate` | Sends authenticated Vault requests | Uses `SessionManager` to obtain Vault client tokens. |
| Vault KV v1/v2 | Data storage engine | KV v2 tracks versions; repositories support KV v2 since Spring Vault 2.4. |

Spring Vault determines the **KV engine version at runtime**. When running a repository against KV v2, the library knows how to use `/data/...` data paths and Vault metadata/version APIs. Mount detection inspects `sys/internal/ui/mounts/...`; the application's Vault token must have appropriate lookup access, or the repository may fail before executing any CRUD operation.

### When is a Repository suitable?

**Use a repository** when storing small groups of objects with clear IDs, performing repeated CRUD on a keyspace, and wanting consistent POJO mapping.

**Consider using `VaultTemplate` directly** when you need fine-grained control over KV metadata, CAS, destroy/versions, Transit, PKI, leases, or specialized HTTP APIs. Repositories do not replace engine-specific operations for those workloads.

## 3. Dependencies and Enabling Repositories

Vault Repository relies on Spring Data Commons/KeyValue and Spring Vault Core. For a Spring Boot project with a compatible BOM, an example Gradle setup is:

~~~groovy
dependencies {
    implementation("org.springframework.vault:spring-vault-core")
    implementation("org.springframework.data:spring-data-keyvalue")
    // When Vault auto-configuration via Spring Cloud Vault is needed:
    // implementation("org.springframework.cloud:spring-cloud-starter-vault-config")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
~~~

`spring-data-commons` is normally pulled in transitively by `spring-data-keyvalue`, though it must exist in the dependency graph. **Do not mix Spring Vault/Spring Data/Spring Framework versions arbitrarily**: rely on a compatible Spring Boot/Spring Cloud BOM, or the Spring Data BOM if managing dependencies manually.

The following Java configuration enables repository scanning in `PartnerCredentialRepository`'s package:

~~~java
package com.example.payments.vault;

import org.springframework.context.annotation.Configuration;
import org.springframework.vault.repository.configuration.EnableVaultRepositories;

@Configuration(proxyBeanMethods = false)
@EnableVaultRepositories(
        basePackageClasses = PartnerCredentialRepository.class)
public class VaultRepositoryConfiguration {
    // A VaultTemplate bean must exist in the ApplicationContext.
    // It can be provided by Spring Cloud Vault or declared explicitly by the project.
}
~~~

If the application has multiple `VaultTemplate` beans, you can select one via `vaultTemplateRef` on `@EnableVaultRepositories` (defaulting to `vaultTemplate`). Ensure the repository uses **the exact same Vault endpoint/namespace and session manager** as the rest of the application.

In tests or production, never use a Vault root token just to make repositories work. Workload authentication (Kubernetes, AppRole, cloud identity, etc.) must be configured first, with Vault policies scoped strictly to the target keyspace.

## 4. Creating an Entity with @Secret and @Id

Example entity stored on KV v2:

~~~java
package com.example.payments.vault;

import org.springframework.data.annotation.Id;
import org.springframework.vault.repository.mapping.Secret;

@Secret(backend = "kv-app", value = "partner-credentials")
public class PartnerCredential {

    @Id
    private String id;

    private String endpoint;
    private String apiKey;

    public PartnerCredential() {
        // Required for Spring Data mapping.
    }

    public PartnerCredential(String id, String endpoint, String apiKey) {
        this.id = id;
        this.endpoint = endpoint;
        this.apiKey = apiKey;
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getEndpoint() {
        return endpoint;
    }

    public void setEndpoint(String endpoint) {
        this.endpoint = endpoint;
    }

    public String getApiKey() {
        return apiKey;
    }

    public void setApiKey(String apiKey) {
        this.apiKey = apiKey;
    }
}
~~~

`@Secret` from `org.springframework.vault.repository.mapping.Secret` marks the aggregate root stored in Vault. In this example:

- `backend = "kv-app"` is the KV secrets engine **mount name** in Vault; if omitted, the annotation defaults to `secret`.
- `value = "partner-credentials"` is the **keyspace/prefix** grouping entities inside the mount.
- `@Id String id` supplies the key suffix, e.g., `partner-a`. A `String` ID is required by Vault repositories.
- Do not use JPA `@Entity` or `@Table`: this is not SQL database mapping.

### Logical paths vs. KV v2 paths

When the entity has `id = "partner-a"`, the logical path inside the mount is:

~~~text
KV v2 Mount:      kv-app
Keyspace:         partner-credentials
ID:               partner-a
Logical key:      partner-credentials/partner-a
Vault KV v2 data: /v1/kv-app/data/partner-credentials/partner-a
Vault KV v2 meta: /v1/kv-app/metadata/partner-credentials/partner-a
~~~

Never enter `kv-app/data/partner-credentials/...` as `@Secret.value`: the library resolves API paths according to the KV engine version. If the mount is KV v1, the HTTP path has no `data/` segment. To avoid reading or writing the wrong secret, always verify the actual mount and its permissions.

### JSON documents and sensitive data

Spring Vault repositories serialize entities to JSON and commonly include a `_class` type hint for the converter. Example inner payload on KV v2:

~~~json
{
  "_class": "com.example.payments.vault.PartnerCredential",
  "endpoint": "https://partner.example.invalid",
  "apiKey": "fake-api-key-for-tests"
}
~~~

This represents **the body inside the secret document**, not the full KV v2 HTTP response (which also wraps `data.data` and `data.metadata`). Because the ID is part of the key path, it does not necessarily appear as an `id` field in the JSON mapping.

Never implement a `toString()` that exposes `apiKey`; avoid debug logging of entities/maps or raw Vault responses. For sensitive Java fields, exclude them from serializer logs, exception messages, broad audits, and metric labels.

## 5. Defining the CrudRepository Interface

The repository is an interface—you do not write a CRUD implementation manually:

~~~java
package com.example.payments.vault;

import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface PartnerCredentialRepository
        extends CrudRepository<PartnerCredential, String> {

    // Vault query derivation only supports predicates on @Id.
    List<PartnerCredential> findByIdStartsWith(String prefix);
}
~~~

Key operations from `CrudRepository`:

| Method | Result / Behavior | Notes |
|---|---|---|
| `save(entity)` | Creates or updates document at entity ID | Use `@Version` to prevent overwrites on KV v2. |
| `saveAll(entities)` | Saves a collection of entities | **No atomic transaction across all keys**. |
| `findById(id)` | `Optional<PartnerCredential>` | Returns empty if current key is missing/deleted; 403 must surface as an error. |
| `existsById(id)` | `boolean` | Do not use as a race-condition guard before `save`. |
| `findAll()` | Collection of entities | May require LIST on metadata/keyspace and multiple key reads. |
| `findAllById(ids)` | Reads a set of IDs | Pass only pre-authorized IDs. |
| `count()` | Counts entities in the keyspace | Requires list; not an optimized SQL `COUNT(*)`. |
| `deleteById(id)` | Deletes key by ID | On KV v2 **does not destroy full version history**. |
| `delete(entity)` | Deletes entity | With `@Version`, delete semantics can target that specific version. |
| `deleteAll()` | Deletes every entity in the keyspace | Very dangerous operation; never run in production just to clean up tests. |

In modern Spring Data, `findById` returns `Optional`; do not follow legacy `findOne(id)` examples on recent versions. Repository methods are **blocking** and require Vault connectivity. In WebFlux, never invoke them directly on the event loop; use reactive APIs or offload blocking calls to a bounded scheduler.

## 6. Practicing Save, Read, Update, and Delete via a Java Service

Wrap the repository in a service to validate IDs, handle missing secrets cleanly, and control mutations:

~~~java
package com.example.payments.vault;

import java.util.NoSuchElementException;
import java.util.Optional;
import java.util.regex.Pattern;
import org.springframework.stereotype.Service;

@Service
public class PartnerCredentialService {

    private static final Pattern SAFE_ID =
            Pattern.compile("[a-z0-9][a-z0-9_-]{0,63}");

    private final PartnerCredentialRepository repository;

    public PartnerCredentialService(PartnerCredentialRepository repository) {
        this.repository = repository;
    }

    // Creates or replaces the entire document at the same ID.
    public PartnerCredential put(
            String id, String endpoint, String apiKey) {

        validateId(id);
        if (endpoint == null || endpoint.isBlank()
                || apiKey == null || apiKey.isBlank()) {
            throw new IllegalArgumentException(
                    "Endpoint and API key must be present");
        }

        PartnerCredential credential =
                new PartnerCredential(id, endpoint, apiKey);
        return repository.save(credential);
    }

    public Optional<PartnerCredential> find(String id) {
        validateId(id);
        return repository.findById(id);
    }

    public boolean exists(String id) {
        validateId(id);
        return repository.existsById(id);
    }

    public PartnerCredential rotateApiKey(String id, String newApiKey) {
        validateId(id);
        if (newApiKey == null || newApiKey.isBlank()) {
            throw new IllegalArgumentException("API key must be present");
        }

        PartnerCredential current = repository.findById(id)
                .orElseThrow(() -> new NoSuchElementException(
                        "Partner credential not found: " + id));
        current.setApiKey(newApiKey);
        return repository.save(current);
    }

    public void delete(String id) {
        validateId(id);
        repository.deleteById(id);
    }

    private static void validateId(String id) {
        if (id == null || !SAFE_ID.matcher(id).matches()) {
            throw new IllegalArgumentException("Invalid partner ID");
        }
    }
}
~~~

**Why validate IDs?** Because IDs construct Vault key paths, never accept arbitrary `/`, `..`, or unvalidated strings from HTTP requests. The sample regex permits lowercase letters, digits, underscores, and hyphens up to 64 characters. Production validation rules should match domain constraints rather than being a one-size-fits-all policy for every Vault key.

**Why update with `findById` followed by `save`?** The repository serializes **the whole entity** into a new document. Never assume `save(new PartnerCredential(id, null, newApiKey))` patches only `apiKey` while keeping `endpoint`; unmapped fields can be lost. When multiple requests update the same ID concurrently, read-modify-write requires `@Version`/CAS on KV v2, covered in Section 9.

### 6.1. Creating with save

~~~java
PartnerCredential created = service.put(
        "partner-a",
        "https://partner.example.invalid",
        "fake-api-key-A");

// The ID forms the final segment under the keyspace in Vault.
assert "partner-a".equals(created.getId());
~~~

`save` means **persist entity by ID**, not "insert only." If the ID already exists and the entity lacks optimistic locking, `save` overwrites the existing document and creates a **new version** on KV v2. Never rely on `existsById` followed by `save` to guarantee insert-once semantics: two threads can both observe "not found" and then both write. Use CAS or another concurrency-control design instead.

### 6.2. Reading with findById

~~~java
Optional<PartnerCredential> found = service.find("partner-a");

found.ifPresent(entity -> {
    String endpoint = entity.getEndpoint();
    // Use endpoint for business logic; NEVER print entity.getApiKey().
});
~~~

`Optional.empty()` indicates no active entity was found. When Vault returns `403 permission denied` or a connection timeout, **treat it as an error** rather than silently turning it into "not found" and falling back to default/hardcoded credentials.

### 6.3. Rotating an API key

~~~java
PartnerCredential updated =
        service.rotateApiKey("partner-a", "fake-api-key-B");
~~~

On KV v2, older versions remain in history unless destroyed/deleted or pruned by `max_versions`. Therefore, **rotating an API key in KV v2** does not automatically revoke API key A at the partner's system. Coordinate with the issuer/partner to revoke A, switch HTTP clients to B, and verify B is actively in use.

### 6.4. Deleting with deleteById

~~~java
service.delete("partner-a");

boolean present = service.find("partner-a").isPresent();
assert !present;
~~~

This code demonstrates that "the current version is no longer found" after repository deletion. **It does not prove that the entire version history has vanished**. Exact deletion behavior depends on the KV engine and has critical distinctions explained next.

## 7. Understanding Delete Behavior on KV v1 and KV v2 Exactly

This is the most common source of confusion with `CrudRepository.delete(...)`: Spring Data calls it "delete," yet Vault KV v2 distinguishes **soft delete**, **version destroy**, and **metadata/full-history deletion**.

| Operation | KV v1 | KV v2 | Result |
|---|---|---|---|
| `repository.deleteById(id)` | Deletes key per KV v1 semantics | Soft-deletes the current version via `DELETE` | Does not guarantee destruction of older KV v2 versions. |
| `repository.delete(entity)` | Deletes key per KV v1 semantics | With `@Version`, may target that specific entity version | Does not destroy metadata/history. |
| Vault CLI `kv delete` | Deletes secret key | Soft-deletes latest or specified versions depending on flags | Versions can still be undeleted if not destroyed. |
| Vault CLI `kv destroy -versions=...` | Not applicable (unversioned) | Destroys data of **specified versions** | Those versions cannot be undeleted. |
| Vault CLI `kv metadata delete` | Not applicable (unversioned) | Deletes metadata and **entire history** of the key | Cannot be restored with KV undelete. |

On KV v2, after `deleteById`, the key becomes unreadable via normal reads while metadata remains. A subsequent `save` for the same ID continues the existing version history; do not assume the key is brand new simply because `findById` returned empty.

### Equivalent CLI commands for clarity

Run the following commands **only in a Vault lab** with dummy data and dedicated roles:

~~~bash
# Inspect versions/metadata before deletion:
vault kv metadata get -mount=kv-app partner-credentials/partner-a

# Soft-delete the latest version; matches the typical effect
# of deleteById on KV v2:
vault kv delete -mount=kv-app partner-credentials/partner-a

# Inspect metadata again: version history can still remain:
vault kv metadata get -mount=kv-app partner-credentials/partner-a

# Dangerous: commands below are NOT meant for routine CRUD.
# Permanently destroy a specific version so it cannot be undeleted:
# vault kv destroy -mount=kv-app -versions=1 partner-credentials/partner-a

# Delete all metadata/history of the key; cannot be undeleted:
# vault kv metadata delete -mount=kv-app partner-credentials/partner-a
~~~

Do not grant `destroy` or `delete` on `kv-app/metadata/*` to workloads that only perform routine CRUD. If **permanent deletion** is mandated for security or compliance, design an independent administrative workflow authorized by designated approvers, complete with audit logs and aligned backup/snapshot policies. Destroying a Vault KV version prevents KV undelete, though external backups, logs, or caches may still hold copies and must be evaluated separately.

### Distinguishing deleteById from delete(entity) when using @Version

Spring Vault documentation explicitly distinguishes on KV v2:

- **Delete by ID:** deletes the latest version.
- **Delete by versioned entity:** targets the version recorded on the entity.

This matters if an entity was read at version 3 while the key advanced to version 4 before deletion runs. Never assume `delete(entity)` is always identical to `deleteById(entity.getId())`. Pick the right semantics and test thoroughly before using with sensitive records.

## 8. Vault ACLs Required for CRUD and LIST

A repository never elevates `VaultTemplate`'s permissions. Vault checks the policies attached to the application's **Vault client token**. For KV v2 mount `kv-app` and keyspace `partner-credentials`:

| Repository Operation | Primary KV v2 API Path | Capabilities Typically Needed |
|---|---|---|
| `save` create key | `kv-app/data/partner-credentials/<id>` | `create` (or `update` depending on state/Vault ACL rules) |
| `save` update key | `kv-app/data/partner-credentials/<id>` | `update` |
| `findById` | `kv-app/data/partner-credentials/<id>` | `read` |
| `deleteById` | `kv-app/data/partner-credentials/<id>` | `delete` |
| `findAll`, `count`, ID queries | `kv-app/metadata/partner-credentials` | `list` on keyspace (plus `read` on data paths when fetching entities) |
| Mount/engine version lookup | `sys/internal/ui/mounts/...` | Access to mount lookup endpoint per Spring Vault docs |

Sample test policy for CRUD within a keyspace (must be verified against your actual Vault version, mount path, and environment):

~~~hcl
# Create/read/update/soft-delete KV v2 documents.
path "kv-app/data/partner-credentials/*" {
  capabilities = ["create", "read", "update", "delete"]
}

# LIST IDs in the keyspace for findAll/count and
# certain ID-derived queries.
path "kv-app/metadata/partner-credentials" {
  capabilities = ["list"]
}

path "kv-app/metadata/partner-credentials/*" {
  capabilities = ["read", "list"]
}

# Spring Vault Repositories inspect mounts via internal UI mounts.
# Scope may vary with actual requests; check audit logs.
path "sys/internal/ui/mounts/kv-app" {
  capabilities = ["read"]
}

path "sys/internal/ui/mounts/kv-app/*" {
  capabilities = ["read"]
}
~~~

In HashiCorp Vault, `sys/internal/ui/mounts` is an internal endpoint for mount inspection; exact ACL enforcement can vary across Vault versions and endpoint mechanics. **Never widen permissions to `sys/*` just to make errors disappear**. Inspect Vault audit logs and your version's documentation to pinpoint the exact denied path and grant least privilege.

For **read-only** KV applications that do not need `findAll/count`, configure repositories/services with policies granting `read` only on specific keys—omitting `create/update/delete/list`—while verifying whether mount lookup is required during initialization. Separate read-only workloads from writer workloads to reduce risk.

**Note on `list`:** `list` permission exposes ID/path names even without read access to secret values; metadata key names can themselves carry sensitive context. Keep IDs free of PII and grant `list` only when strictly required.

## 9. Optimistic Locking with KV v2 and @Version

When two processes update the same ID, a "read then `save`" pattern can cause a **lost update**:

~~~mermaid
sequenceDiagram
    participant A as Pod A
    participant B as Pod B
    participant V as Vault KV v2
    A->>V: Read partner-a, version 5
    B->>V: Read partner-a, version 5
    A->>V: Save new data with CAS=5
    V-->>A: Success, version 6
    B->>V: Save stale modified data with CAS=5
    V-->>B: Rejected because current version is 6
~~~

KV v2 supports **Check-And-Set (CAS)**. Spring Vault repositories manage CAS automatically when the entity declares a `@Version` field. Separate illustrative entity:

~~~java
package com.example.payments.vault;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.vault.repository.mapping.Secret;

@Secret(backend = "kv-app", value = "versioned-partner-credentials")
public class VersionedPartnerCredential {

    @Id
    private String id;

    @Version
    private int version;

    private String endpoint;
    private String apiKey;

    public VersionedPartnerCredential() {
    }

    public VersionedPartnerCredential(
            String id, String endpoint, String apiKey) {
        this.id = id;
        this.endpoint = endpoint;
        this.apiKey = apiKey;
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public int getVersion() {
        return version;
    }

    public void setVersion(int version) {
        this.version = version;
    }

    public String getEndpoint() {
        return endpoint;
    }

    public void setEndpoint(String endpoint) {
        this.endpoint = endpoint;
    }

    public String getApiKey() {
        return apiKey;
    }

    public void setApiKey(String apiKey) {
        this.apiKey = apiKey;
    }
}
~~~

Corresponding repository interface:

~~~java
import org.springframework.data.repository.CrudRepository;

public interface VersionedPartnerCredentialRepository
        extends CrudRepository<VersionedPartnerCredential, String> {
}
~~~

Concurrent test scenario using two snapshots:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.springframework.dao.OptimisticLockingFailureException;

// Run inside an integration test where "partner-a" exists.
VersionedPartnerCredential first =
        versionedRepository.findById("partner-a").orElseThrow();
VersionedPartnerCredential stale =
        versionedRepository.findById("partner-a").orElseThrow();

first.setApiKey("fake-api-key-from-first");
versionedRepository.save(first);

stale.setApiKey("fake-api-key-from-stale");
assertThrows(OptimisticLockingFailureException.class,
        () -> versionedRepository.save(stale));
~~~

`@Version` must be a numeric property such as `int` or `long`. On KV v2 writes, Spring Vault sends the current version as `cas`; if another writer modified the key, Vault rejects the update and Spring translates it into `OptimisticLockingFailureException`. **Never** catch this exception and retry `save(stale)` blindly in a loop: re-read the newest version, verify whether merging is valid, and perform a bounded retry.

From a business perspective, a CAS error is not a Vault infrastructure failure: it signals a **valid concurrent update conflict**. Returning a conflict error or serializing updates through a queue may be better than immediate retries.

### CAS does not replace secret rotation management

If you just saved `apiKey` B to Vault, HTTP clients in other Pods may still hold A in memory. `@Version` only prevents **KV overwrite races**; it does not push secrets to applications or revoke A at the API provider. Safe rotation requires confirming consumers picked up B before revoking A externally at the right time.

## 10. ID Queries, findAll, count, and Performance Limits

Vault KV **has no SQL query engine**. Spring Data query derivation in Vault Repository operates primarily on **`@Id`**: listing IDs under the keyspace, filtering IDs by predicate, and fetching matching secrets. Example:

~~~java
List<PartnerCredential> partners =
        repository.findByIdStartsWith("partner-");

Iterable<PartnerCredential> all = repository.findAll();
long count = repository.count();
~~~

Be careful:

- `findByIdStartsWith("partner-")` is not an optimized server-side database index lookup; the repository may have to **LIST all IDs before filtering**.
- Do not declare `findByApiKey(...)` expecting Vault to query inside secret payloads. Spring Vault Repository only supports predicates on ID; if you need lookups by other attributes, maintain a separate domain-appropriate index or use another datastore.
- `findAll` and `count` require metadata/keyspace list access and can issue many requests when key counts grow. On KV v2 where soft-deleted keys still retain metadata, **verify actual counts** before treating `count()` as an exact business metric.
- Repository sorting/paging fetches IDs and filters/pages on the client side; it is not equivalent to SQL `ORDER BY`/`LIMIT` pushed down to the datastore. Avoid large listings.
- `deleteAll()` can iterate the keyspace and delete many keys; never use it as an unscoped cleanup shortcut. Enforce audits, restricted roles, and environment checks.

When record counts grow large, throughput and latency matter, or filtering across many fields is needed, **Vault KV should not replace an application database**. Vault focuses on storing and controlling secrets. A separate business datastore can hold metadata or indexes while Vault holds only the secrets keyed by ID.

## 11. Unit Testing the Service with a Mock Repository

Unit tests verify validation logic and how the service invokes the repository without connecting to Vault. Use Mockito and JUnit Jupiter:

~~~java
package com.example.payments.vault;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class PartnerCredentialServiceTest {

    @Mock
    PartnerCredentialRepository repository;

    @InjectMocks
    PartnerCredentialService service;

    @Test
    void savesCompleteDocument() {
        when(repository.save(any(PartnerCredential.class)))
                .thenAnswer(invocation -> invocation.getArgument(0));

        PartnerCredential saved = service.put(
                "partner-a",
                "https://partner.example.invalid",
                "fake-api-key-A");

        ArgumentCaptor<PartnerCredential> captor =
                ArgumentCaptor.forClass(PartnerCredential.class);
        verify(repository).save(captor.capture());

        assertEquals("partner-a", saved.getId());
        assertEquals("https://partner.example.invalid",
                captor.getValue().getEndpoint());
        assertEquals("fake-api-key-A",
                captor.getValue().getApiKey());
    }

    @Test
    void returnsEmptyWhenIdNotFound() {
        when(repository.findById("partner-missing"))
                .thenReturn(Optional.empty());

        assertTrue(service.find("partner-missing").isEmpty());
        verify(repository).findById("partner-missing");
    }

    @Test
    void deletesById() {
        service.delete("partner-a");
        verify(repository).deleteById("partner-a");
    }

    @Test
    void rejectsPathLikeIdentifier() {
        assertThrows(IllegalArgumentException.class,
                () -> service.delete("../other-tenant"));
        verifyNoInteractions(repository);
    }
}
~~~

Values like `fake-api-key-A` are **dummy test literals**, not real credentials. Passing `verify(repository).deleteById(...)` in a unit test **does not mean Vault deleted a key**: the repository is mocked so no HTTP request occurred. Nor do unit tests validate keyspace mapping, ACL permissions, CAS, or KV v2 soft deletion.

### Testing updates on an existing entity

A dedicated test should stub `repository.findById("partner-a")` to return entity A and then call `service.rotateApiKey("partner-a", "fake-api-key-B")`. Use `ArgumentCaptor` to verify the original `endpoint` is preserved while `apiKey` updates to B. This catches bugs that accidentally overwrite the whole document with missing fields.

## 12. Integration Testing CRUD Against a Real Vault KV v2 Server

An integration test requires a real Vault server (Vault dev, Testcontainers, or a test cluster), a KV v2 mount at `kv-app`, a dedicated test workload auth method, and CRUD Vault policies on the test keyspace. Never use production mounts or credentials, and never give the application a root token.

### 12.1. Preparing the test environment

Illustrative admin commands **inside a Vault lab**:

~~~bash
# Create the KV v2 mount if not already present in the test environment.
vault secrets enable -path=kv-app -version=2 kv

# Inspect engine type/version; do not run commands writing real secrets.
vault secrets list -detailed

# CRUD policy must allow kv-app/data/partner-credentials/*
# and list on kv-app/metadata/partner-credentials.
# Also verify lookup permission on sys/internal/ui/mounts/...
~~~

Never run `vault secrets enable` in production if the mount already exists: it will fail on duplicate mount and is strictly outside workload privileges. In CI, spin up an isolated Vault environment, bootstrap it with test-admin credentials, and then have **the test application authenticate with a least-privilege role**.

### 12.2. JUnit test verifying save → findById → update → deleteById

~~~java
package com.example.payments.vault;

import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class PartnerCredentialRepositoryIT {

    @Autowired
    PartnerCredentialRepository repository;

    @Test
    void createsReadsUpdatesAndSoftDeletesKvV2() {
        // Use a unique ID per test run to avoid colliding with other data.
        String id = "it-" + UUID.randomUUID().toString().substring(0, 8);

        try {
            PartnerCredential created = repository.save(
                    new PartnerCredential(
                            id,
                            "https://partner.example.invalid",
                            "fake-test-key-1"));

            assertEquals(id, created.getId());

            PartnerCredential read =
                    repository.findById(id).orElseThrow();
            assertEquals("fake-test-key-1", read.getApiKey());

            read.setApiKey("fake-test-key-2");
            repository.save(read);

            PartnerCredential reread =
                    repository.findById(id).orElseThrow();
            assertEquals("fake-test-key-2", reread.getApiKey());
        } finally {
            // Only soft-deletes the current KV v2 version; does not purge history.
            repository.deleteById(id);
        }

        assertTrue(repository.findById(id).isEmpty());
    }
}
~~~

**What this test proves:** the entity saves to the right keyspace, the converter reads it back into an object, `save` updates the document, and `deleteById` makes the latest state unreadable. The test **does not** prove metadata/version history was permanently removed. Because KV v2 retains metadata after soft deletes, repeated test runs can leave tombstone keys behind: build a separate metadata cleanup step on the test Vault using restricted admin credentials once you are certain no other test data is affected.

Do not place metadata deletion inside the test's `finally` block if the test role lacks permission or lacks an isolated cleanup workflow. Test data must stay in dedicated namespaces/mounts/IDs; higher-privilege environment cleanup belongs to a separate administrative step.

### 12.3. Other essential test cases

| Test Case | How to Reproduce | Expected Outcome |
|---|---|---|
| Missing key | `findById("it-missing")` in test keyspace | `Optional.empty()`; no fabricated entity |
| Invalid ID | Call service with `../other-tenant` | Validation rejects before sending Vault request |
| Proper create/update policy | Role granted rights on `kv-app/data/partner-credentials/*` | Save and read succeed |
| Missing `read` permission | Token has write capability only | `findById` fails with ACL error, not converted to empty Optional |
| Missing `list` permission | Read on specific key, no metadata list | `findAll`/`count` or derived queries fail due to LIST denial |
| Mount discovery denied | Restrict `sys/internal/ui/mounts/...` in test | Verify failure is caught at mount lookup stage |
| KV v1 vs. KV v2 | Run tests against two separate mounts | Correct HTTP paths and delete semantics for each engine |
| Concurrent version overwrite | Two snapshots at same version with `@Version` | Second save throws `OptimisticLockingFailureException` |
| Delete specific version | Versioned entity with concurrent update | `delete(entity)` and `deleteById` differ by version behavior |
| Token expiration / re-login | Short-TTL auth role + session manager | Repository keeps reading via refreshed token while auth stays valid |
| Vault timeout / 5xx | Block connectivity in Vault lab | Service layer surfaces error and retries per policy without leaking secrets |
| LIST with many keys | Seed controlled number of test keys | Measure latency, request counts, and scale limits |

For multi-request or expiration tests, synchronize with bounded timeouts or event counters; never use unbounded `while(true)` loops or arbitrary `Thread.sleep`. A mocked `CrudRepository` test cannot substitute for verifying real Vault KV engine behavior.

## 13. Common Errors When Using CrudRepository

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Cannot inject `PartnerCredentialRepository` | Missing `@EnableVaultRepositories`, wrong scan package, missing `spring-data-keyvalue` | Check annotations, packages, and dependency tree |
| Repository bean starts but cannot connect to Vault | No matching `VaultTemplate` name, wrong endpoint/TLS, expired auth token | Check beans, `vaultTemplateRef`, Vault URI, and SessionManager |
| `403` despite KV data path permissions | Mount discovery at `sys/internal/ui/mounts/...` or metadata/list path lacks access | Inspect granted Vault audit logs and grant exact minimal paths |
| `save` reports permission denied | Missing `create` or `update` on `kv-app/data/...` | Check role policy and current key state |
| `findById` returns empty after delete | Latest KV v2 version was soft-deleted | May be expected; verify metadata with admin credentials if needed |
| `findAll` fails or runs slowly | Missing `list` or keyspace holds many IDs/secrets | Check metadata ACLs; do not treat Vault as a large query store |
| `save` accidentally drops a field | Full-document rewrite from object missing fields | Use read-modify-save with complete mapping and CAS for concurrent updates |
| `OptimisticLockingFailureException` | Entity `@Version` is stale relative to current KV version | Re-read entity, resolve conflicts, and perform bounded retry if appropriate |
| `delete(entity)` did not delete latest | Versioned entity targeted an older version | Check entity version and Spring Vault delete semantics |
| "Deleted" key still has metadata | KV v2 soft delete differs from destroy/metadata delete | Run dedicated admin workflow if history truly must be purged |
| `findByApiKey(...)` does not work | Vault query derivation does not support arbitrary secret-field predicates | Use ID queries or a separate index; never scan all of Vault |
| Deserialization or type mismatch error | POJO missing constructor/setter, custom type lacks converter, changed class schema | Check mapping, `VaultCustomConversions`, and migration strategy |
| Application token invalidated | Workload auth/session lifecycle issue, not ID mapping | Check Vault login/renew, role, policy, network, and token expiry |

### Categorized error logging

Applications should distinguish **authentication** (no valid Vault token), **authorization** (valid token lacking permissions), **missing secret**, **optimistic locking conflict**, **serialization**, and **network** errors. A `403` on `kv-app/data/...` should not trigger an infinite re-login loop: the issue is usually the token's Vault policy.

For observability, measure:

- `save/find/delete` success and failure counts by **operation** and **error category**, without recording raw secret values.
- Repository operation latency, Vault request counts, timeout rates, and mount/ACL status.
- CAS conflict counts and update frequency per ID; keep sensitive IDs out of metric labels.
- Keyspace listing volume and key counts; alert when `findAll/count` load spikes unexpectedly.
- Token login/renew/re-login events from the session manager, without putting Vault tokens, JWTs, SecretIDs, or `apiKey` values into logs.

## 14. Security and Design Notes

1. **Least privilege:** read-only apps do not need `create/update/delete`; CRUD apps do not need `destroy` or full metadata deletion.
2. **Vault is not a business database:** repositories fit small, managed secret sets—not arbitrary queries over millions of records.
3. **Path control:** restrict `id`, `keyspace`, and mounts per domain; never let users arbitrarily control backends or namespaces.
4. **Never log secret objects:** watch out for `toString`, Lombok `@Data` generating sensitive `toString` output, automatic JSON logging, HTTP payload debugging, and exceptions containing credentials.
5. **Whole-document writes:** check for unmapped fields; `save` can overwrite and erase fields unknown to the converter.
6. **KV v2 keeps history:** soft-delete does not erase old secrets; revoke old tokens/API keys at the consuming system.
7. **Separate lifecycles:** `SessionManager` manages Vault tokens; repository secrets are KV data. Updating a KV version does not automatically refresh consumers.
8. **Concurrency control:** use `@Version`/CAS on records with multiple writers; never guard races with `existsById` followed by `save`.
9. **No root tokens in production:** admin tasks like mount setup, metadata deletion, and version destruction belong in audited workflows.
10. **Plan migrations:** if Java package/class names change, converters may encounter legacy `_class` hints in JSON; prepare converters, aliases, or migrations prior to rollout.

## 15. Acceptance Checklist

- [ ] Entity declares `@Secret(backend=..., value=...)` targeting the right KV mount/keyspace and a valid `@Id String`.
- [ ] Repository `extends CrudRepository<Entity, String>`, is scanned by `@EnableVaultRepositories`, and uses the right `VaultTemplate` bean.
- [ ] Spring Data KeyValue/Commons dependencies align with the active Spring Vault and Spring Framework versions.
- [ ] `save` creates/updates, `findById` returns `Optional`, and `deleteById` is not mistaken for permanent deletion.
- [ ] KV v1 HTTP paths are distinguished from KV v2 `data/metadata` paths.
- [ ] ACLs match `create/read/update/delete/list`; mount-discovery permissions are verified.
- [ ] Tests cover missing keys, denied permissions, concurrency/CAS, Vault timeouts, and JSON mapping.
- [ ] Permanent version/history deletion is a separate admin workflow; routine repositories do not receive destroy privileges.
- [ ] Key IDs are validated and omit unnecessary sensitive PII.
- [ ] Tokens, SecretIDs, passwords, and API keys are never logged; only operation outcomes and categorized causes are logged.
- [ ] An isolated Vault test server/mount/role and post-test metadata/tombstone cleanup plan are in place.

## 16. Summary

In **SPRING_VAULT**, `CrudRepository` turns KV secret **save, read, and delete** operations into familiar Spring Data Java APIs. Combining `@Secret`, `@Id`, `@EnableVaultRepositories`, and `VaultTemplate`, applications persist POJOs at `keyspace/id` paths with minimal manual JSON mapping.

Crucially, do not carry SQL/JPA assumptions over to Vault: **`save` rewrites the whole document**, queries operate mainly on IDs, `findAll/count` can require LIST and extra requests, and **`delete` on KV v2 only soft-deletes rather than destroying history**. Use `@Version`/CAS for multiple writers and a separate admin workflow for permanent removal. Least-privilege Vault policies, token lifecycle management, and isolated integration tests keep repositories safe in operation.

## References

- Spring Vault Reference — [Vault Repositories](https://docs.spring.io/spring-vault/reference/vault/vault-repositories.html), guide to CRUD, mapping, ID queries, versioning, and KV v2 delete behavior.
- Spring Vault API — [`@EnableVaultRepositories`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/configuration/EnableVaultRepositories.html).
- Spring Vault API — [`@Secret`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/mapping/Secret.html), declaring entity mount and keyspace.
- Spring Vault API — [`VaultRepositoryFactoryBean`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/support/VaultRepositoryFactoryBean.html).
- Spring Vault Reference — [Vault Secrets Engines / Key-Value](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html).
- Spring Data Commons — [Repository Interfaces and CrudRepository](https://docs.spring.io/spring-data/commons/reference/repositories/core-concepts.html).
- HashiCorp Vault — [KV v2 HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2), `delete`, `destroy`, and `metadata/delete`.
- HashiCorp Vault — [Policy Concepts](https://developer.hashicorp.com/vault/docs/concepts/policies), capabilities on data and metadata paths.


