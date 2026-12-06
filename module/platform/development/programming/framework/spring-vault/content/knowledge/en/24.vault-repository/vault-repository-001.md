# When to Use a Repository Instead of VaultOperations in Spring Vault

**Spring Vault** provides two common ways to work with secrets in **HashiCorp Vault**: operating directly through the `VaultOperations` interface (typically implemented by `VaultTemplate`), or using a **Vault Repository** based on the Spring Data model. These two approaches do not compete to replace each other's entire feature set: a repository is an abstraction layer **dedicated to saving, reading, listing, and mapping objects on the KV secrets engine**, whereas `VaultOperations` is a broader entry point for KV, Transit encryption, PKI, token, sys, and path-based API operations.

This lesson belongs to the **Vault Repository** chapter and answers a practical question: **when should you use a repository instead of `VaultOperations`, and when must you stick with `VaultOperations`?** The context is a Java application authenticating with workload identity, granted least-privilege Vault policies, reading KV secrets, managing tokens/leases, using Transit or PKI, and needing error handling, monitoring, and integration testing.

> Decision principle: if the business logic genuinely operates on **KV documents with stable IDs**, a repository's CRUD and object mapping can improve clarity. If you need to invoke **a specific Vault operation**, handle TTLs/leases, perform Transit encryption, issue certificates, or manage fine-grained versions/metadata, use the appropriate `VaultOperations` API.

## 1. Two Abstractions Solving Two Levels of Need

### VaultOperations: fine-grained operation control

`VaultOperations` is the primary Spring Vault interface for authenticated or unauthenticated requests, implemented by `VaultTemplate`. Example:

~~~java
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;

class DirectKvAccess {
    private final VaultOperations vault;

    DirectKvAccess(VaultOperations vault) {
        this.vault = vault;
    }

    String mode() {
        var response = vault
                .opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("orders/config");

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Missing Vault secret");
        }
        Object value = response.getData().get("app.mode");
        if (!(value instanceof String result)) {
            throw new IllegalStateException("Invalid app.mode");
        }
        return result;
    }
}
~~~

The application **chooses the mount, KV version, path, response parsing logic, and error conditions itself**. This fits well when you need explicit operations on a fixed secret or fine-grained control over KV v2 versions and metadata.

### Vault Repository: declaring objects and CRUD

A repository uses **Spring Data `CrudRepository`** and the `@Secret` annotation to automatically determine the keyspace, read/write Java objects, and perform CRUD operations:

~~~java
import org.springframework.data.repository.CrudRepository;

interface CredentialRepository
        extends CrudRepository<CredentialDocument, String> {
}
~~~

Spring generates the implementation class when repository support is enabled. Instead of manually parsing `VaultResponse`, business code calls:

~~~java
CredentialDocument document = repository.findById("orders-read")
        .orElseThrow(() -> new IllegalStateException("Secret not found"));
~~~

The distinction is that **a repository models entities and identifiers**, rather than being a SQL database repository; the backend is still the **Vault Key/Value secrets engine**, with no joins, query planner, or relational database transactions.

## 2. Access Flow Diagram and Where Differences Appear

~~~mermaid
flowchart TD
    A["Java business service"] --> B{"Need?"}
    B -- "KV document CRUD by ID" --> C["Spring Data CrudRepository"]
    B -- "Specific Vault/engine operation" --> D["VaultOperations / VaultTemplate"]
    C --> E["VaultConverter + @Secret/@Id mapping"]
    E --> F["Vault key/value support"]
    D --> G["KV v1/v2, Transit, PKI, token, sys..."]
    F --> H["Vault HTTP client + SessionManager"]
    G --> H
    I["Workload identity / ClientAuthentication"] --> H
    H --> J["HashiCorp Vault: auth + ACL + secret engines"]
~~~

Regardless of which approach is called, **Vault still enforces tokens, policies, mounts, and paths**. A repository does not bypass authentication, does not turn a `403` permission denial into a success, and does not replace TLS, CA, or token lifecycle configuration.

## 3. Quick Decision Matrix

| Practical Need | Repository | VaultOperations | Recommended Choice |
| --- | --- | --- | --- |
| Read a single fixed KV config by path | Possible, but requires entity/ID. | Concise via `opsForKeyValue(...).get(...)`. | **VaultOperations** if there is no domain CRUD. |
| Store many KV objects with the same schema, keyed by ID | Supports `save/findById/deleteById`, automatic mapping. | Must construct paths and mapping manually. | **Repository** when the aggregate makes sense. |
| Find IDs starting with a prefix | Supports query derivation on ID. | Can call `list` and filter manually. | **Repository** with a small keyspace and controlled LIST permissions. |
| Find documents by password/status/tenant field | No general-purpose field query engine. | No SQL-like server-side querying. | **Do not treat Vault as a searchable database.** |
| Read/write KV v2 with version, optimistic locking | `@Version` and `RevisionRepository` support common cases. | `opsForVersionedKeyValue(...)` for explicit version/CAS operations. | Depends on desired control level. |
| Soft delete, undelete, destroy KV v2 versions | Repository `delete` does not destroy. | Provides explicit versioned KV APIs. | **VaultOperations** for version lifecycle. |
| Obtain dynamic database credentials and track leases | Not a KV repository capability. | Vault API / `SecretLeaseContainer`. | **VaultOperations + lease management**. |
| Transit encrypt/decrypt/rotate key | No. | `opsForTransit(...)`. | **VaultOperations**. |
| Issue/sign/revoke PKI certificates | No. | `opsForPki(...)` or corresponding APIs. | **VaultOperations**. |
| Token lookup/renew, policy, sys, or auth | No. | `opsForToken`, `opsForSys`, session/auth. | **VaultOperations** and dedicated components. |
| WebFlux reactive pipeline | Repositories here follow imperative Spring Data style. | Use `ReactiveVaultOperations`. | **Reactive API** when end-to-end reactivity is needed. |

**In summary:** base the choice on **the work to be done**, not on whether the name "repository" sounds like a more modern architecture.

## 4. Minimal Setup for a Vault Repository

### 4.1. Dependencies

Vault repositories use Spring Data Commons and Spring Data KeyValue alongside Spring Vault Core. With Maven, use a **compatible BOM**:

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

The Spring Vault documentation also lists the `spring-data-commons` dependency; `spring-data-keyvalue` typically pulls in Commons transitively, though you should check your project's dependency graph. Select Spring Vault, Spring Data, and Spring Framework versions via a compatible BOM rather than mixing major versions arbitrarily.

### 4.2. Entity with @Secret and @Id

Example of a secret representing a **static credential document dedicated to a test environment**; do not use real data:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.vault.repository.mapping.Secret;

@Secret(value = "orders-credentials", backend = "secret")
public class CredentialDocument {

    @Id
    private String id;

    @Version
    private Long version;

    private String username;
    private String password;

    public CredentialDocument() {}

    public CredentialDocument(String id, String username, String password) {
        this.id = id;
        this.username = username;
        this.password = password;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public Long getVersion() { return version; }
    public void setVersion(Long version) { this.version = version; }

    public String getUsername() { return username; }
    public void setUsername(String username) { this.username = username; }

    public String getPassword() { return password; }
    public void setPassword(String password) { this.password = password; }
}
~~~

- `@Secret(value="orders-credentials")` specifies the **keyspace**. `backend="secret"` selects the KV mount; Spring Vault 4.1 adds the alias attribute `engine`. For code that needs compatibility with older versions, `backend` is usually easier to use.
- `@Id` must map to a **`String`**; `id="orders-read"` uses a logical key of the form `orders-credentials/orders-read` on mount `secret/`.
- `@Version` is a numeric field for KV v2 optimistic locking; it is optional if the application does not need concurrency control, and does not carry equivalent versioning semantics on KV v1.
- Providing a default constructor and accessors helps the mapper instantiate and populate the object. Do not generate a `toString()` that includes `password`.
- The secret is serialized into a single JSON document at one KV path; the repository does not turn each field into a separate secret.

**Do not use a Vault repository to copy dynamic database passwords into KV** if they already have leases managed by the Database engine. Copying breaks the link to the account/lease lifecycle and creates an extra secret copy that must be revoked.

### 4.3. Repository interface

~~~java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface CredentialRepository
        extends CrudRepository<CredentialDocument, String> {

    List<CredentialDocument> findByIdStartsWith(String prefix);
}
~~~

Extending `CrudRepository` provides `save`, `findById`, `findAll`, `existsById`, `count`, and `deleteById`; the `findByIdStartsWith` method can be derived using Spring Data rules for **IDs**.

### 4.4. Enabling repositories in the Spring context

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.repository.configuration.EnableVaultRepositories;

@Configuration(proxyBeanMethods = false)
@EnableVaultRepositories(basePackageClasses = CredentialRepository.class)
class VaultRepositoryConfiguration {
    // The application must provide an authenticated VaultTemplate/VaultOperations bean.
    // Typically created by the system's Spring Vault configuration.
}
~~~

`@EnableVaultRepositories` scans repository interfaces in the specified package. If no package is configured, it uses the package of the annotated class. The annotation also lets you customize `vaultTemplateRef` or `keyValueTemplateRef` when multiple templates exist.

**Bootstrap note:** the example assumes a `vaultTemplate` bean is already present, connected over HTTPS with a valid CA, and backed by an appropriate `SessionManager` and `ClientAuthentication`. Repository support does not turn a root token into workload identity. If the application uses `spring-vault-core` directly, configure those beans according to the libraries and runtime in use.

## 5. Using CRUD from a Java Service

~~~java
import org.springframework.stereotype.Service;

@Service
public class OrdersCredentialService {

    private final CredentialRepository repository;

    public OrdersCredentialService(CredentialRepository repository) {
        this.repository = repository;
    }

    public void writeExampleForTest() {
        repository.save(
                new CredentialDocument("orders-read", "orders_demo", "demo-only"));
    }

    public CredentialDocument readRequired(String id) {
        return repository.findById(id)
                .orElseThrow(() -> new IllegalArgumentException(
                        "Credential document not found"));
    }

    public void removeForTest(String id) {
        repository.deleteById(id);
    }
}
~~~

The example writes **dummy values** to a test Vault. In a real application, do not hardcode passwords in source code or CI, do not return `CredentialDocument` intact through a controller, and restrict who can call write/delete methods.

The repository generates proxies and mappings automatically, so service code looks similar to familiar Spring Data repositories. However, operations on Vault **do not run inside a SQL transaction**, and there is no atomicity guarantee across a sequence like `save(A)` → `save(B)` → `delete(C)`. If conditional updates are needed, use CAS or an appropriate KV v2 change-control mechanism.

### Difference from direct KV access

Reading the same secret directly with `VaultOperations`:

~~~java
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;

class DirectCredentialReader {
    private final VaultOperations vault;

    DirectCredentialReader(VaultOperations vault) {
        this.vault = vault;
    }

    String readUsername() {
        var response = vault
                .opsForKeyValue("secret", KeyValueBackend.KV_2)
                .get("orders-credentials/orders-read");

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Missing credential document");
        }
        return String.valueOf(response.getData().get("username"));
    }
}
~~~

The direct API can be shorter when only reading **a single field** from a fixed path, though it does not automatically provide aggregate mapping, ID query derivation, or the Spring Data repository lifecycle. Conversely, when the same schema undergoes repeated CRUD across hundreds of documents, a repository can reduce boilerplate significantly.

## 6. Object Mapping: Convenient but Risky

Repositories use `VaultConverter` to transform Java objects into `SecretDocument` and JSON. Common data types include String, number, list, map, and nested objects. The mapper may insert a `_class` field into the JSON for type metadata.

Example JSON shape at logical path `orders-credentials/orders-read`:

~~~json
{
  "_class": "com.example.vault.CredentialDocument",
  "username": "orders_demo",
  "password": "demo-only"
}
~~~

`_class` illustrates how the converter can store type information. The actual schema also depends on the entity type, converter configuration, and Spring Data version. `@Id` is used to determine the key in Vault and does not necessarily have to appear inside the JSON body.

### When the mapper helps

- Many documents with a stable structure, nested objects, or lists.
- Services performing frequent create/read/update/delete operations of the same type.
- Teams wanting custom converters for `LocalDate` or value objects.
- A need to isolate the storage API behind a repository interface for testing/mocking.

### When the mapper causes harm if uncontrolled

- **Whole-object save:** a single `save` call can overwrite the entire document. Pre-existing fields not preserved by the mapper will be lost.
- **Schema drift:** service A writes a new set of fields, while service B uses an older model and its `save` drops the new fields.
- **Metadata:** `_class` can expose class/package names inside Vault data; evaluate usage policies, migration compatibility, and converter settings.
- **Secret copies:** once mapped into a `String`, a password can linger in the heap, exceptions, caches, and logs.
- **Unvalidated IDs:** allowing users to supply arbitrary IDs can lead to unintended paths or logic attacks at the access layer.

**Mitigations:** define DTOs/domains containing only genuinely owned fields; guard modifications with version/CAS; keep schemas consistent; validate IDs with explicit rules and never accept raw Vault paths or URIs from HTTP requests.

## 7. KV v1, KV v2, and Actual Vault Paths

Vault Repository supports both KV v1 and KV v2. Starting in Spring Vault 2.4, repositories can work with KV v2 and detect the mount version at runtime.

Suppose `@Secret(value="orders-credentials", backend="secret")` and `id="orders-read"`.

| Concept | KV v1 | KV v2 |
| --- | --- | --- |
| Mount | `secret/` | `secret/` |
| Logical document key | `orders-credentials/orders-read` | `orders-credentials/orders-read` |
| HTTP read/write API | `secret/orders-credentials/orders-read` | `secret/data/orders-credentials/orders-read` |
| HTTP list API | LIST mechanism on v1 mount keyspace | `secret/metadata/orders-credentials` |
| Versioning/CAS | No KV v2 versioning | Supports versions, metadata, CAS, soft delete, and destroy |
| Repository save/get | CRUD via mapper | CRUD via mapper, can use `@Version` |
| Repository delete | Deletes according to KV v1 semantics | Does not permanently destroy all versions |

When writing policies, the **API path** is what matters, not just the entity's logical key. Sample policy for repository CRUD on **KV v2** in a test environment:

~~~hcl
path "secret/data/orders-credentials/*" {
  capabilities = ["create", "read", "update", "delete"]
}

path "secret/metadata/orders-credentials" {
  capabilities = ["list"]
}

path "secret/metadata/orders-credentials/*" {
  capabilities = ["list"]
}
~~~

These capabilities represent **minimal scoped permissions for a CRUD + list test** on a keyspace. If a service only reads by ID, remove `create/update/delete/list` and grant `read` on the exact path. Vault checks `list` against metadata/keyspace; listing can expose key names even without reading values. For keyspaces holding highly classified secrets, do not grant `list` unless necessary.

### Mount discovery and permissions

Repositories perform a mount/version discovery step via endpoints such as `sys/internal/ui/mounts/...`. If Vault returns 403 at this step, repository requests may fail before ever reaching `secret/data/...`. Inspect audit logs and token policies on the **actual endpoint invoked**, based on your Vault version and path permissions. Do not grant broad `sys/*` access to bypass errors, and do not assume every role already has permission to discover mounts.

With the direct API, you can specify `KeyValueBackend.KV_2` explicitly in `opsForKeyValue`, reducing client-side version ambiguity in environments where mounts are well known. Even so, TLS, tokens/policies, and API paths must still be accurate.

## 8. Query Derivation: ID Only, Not Arbitrary Properties

Traditional Spring Data repositories make developers accustomed to writing:

~~~java
// Not a Vault-supported SQL-style query:
List<CredentialDocument> findByUsername(String username);
~~~

**Do not expect a repository to search by the `username` field.** Spring Vault does not have a server-side field query engine like MongoDB or SQL. Query derivation is supported for limited predicates on **`@Id`**, for example:

~~~java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

interface CredentialRepository extends CrudRepository<CredentialDocument, String> {
    List<CredentialDocument> findByIdStartsWith(String prefix);
    List<CredentialDocument> findByIdIn(List<String> ids);
}
~~~

Spring Vault executes queries using Vault's LIST/path capabilities, filters ID names on the client side, and then reads the corresponding documents as needed. This is **not equivalent to an index** or a server-side search operation.

### Be careful with count, findAll, and paging

- `findById(id)` uses a specific identifier and avoids scanning the entire keyspace.
- `count()` and `findAll()` may have to LIST the keyspace and, depending on the operation, fetch the associated secrets.
- Prefix ID queries require LIST; running them against a wide keyspace can generate more requests than expected.
- Sorting/paging operates client-side on the listed/read IDs and documents by library design; it is **not** Vault providing an indexed `ORDER BY` or `LIMIT`.
- `PagingAndSortingRepository` can reduce Java boilerplate, **not produce bandwidth-saving database queries**.

If you need to search by tenant, processing status, issuance time, or multiple complex criteria, it is usually better to place searchable metadata in an appropriate database or index and store only sensitive secrets in Vault. When doing so, protect the ID mapping and prevent metadata from exposing out-of-bounds secret paths.

## 9. Optimistic Locking and Revisions with KV v2

KV v2 provides versions and a **Compare-and-Set (CAS)** mechanism. Spring Vault repositories support `@Version` on entities to send the expected version on writes; if the document was modified by a concurrent operation, `save` can throw `OptimisticLockingFailureException`.

~~~java
// In two separate execution contexts, both read the same version:
CredentialDocument a = repository.findById("orders-read").orElseThrow();
CredentialDocument b = repository.findById("orders-read").orElseThrow();

a.setUsername("orders-reader-v2");
repository.save(a);

// b still holds the old version; write may fail due to CAS:
b.setUsername("orders-reader-v3");
repository.save(b); // expects OptimisticLockingFailureException with KV v2/CAS
~~~

This snippet is an **illustrative scenario**, not advice to write production credentials for testing. Test conditions must ensure both objects are independent snapshots and the version field is updated by the mapper per its contract. `@Version` requires a numeric type such as `int` or `long` (or corresponding numeric wrappers where supported) depending on the Spring Vault/Spring Data version. When catching a conflict, re-read the new value and reconcile business state before retrying; do not overwrite unconditionally.

### Reading historical revisions

If you need to read multiple versions of **a KV v2 secret**, you can extend the repository using Spring Data's revision abstraction:

~~~java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.history.RevisionRepository;

interface CredentialRevisionRepository
        extends CrudRepository<CredentialDocument, String>,
                RevisionRepository<CredentialDocument, String, Integer> {
}
~~~

Spring Vault uses a **String ID** and an **Integer revision number** for KV v2. `RevisionRepository` lets you retrieve revisions by ID. However, security teams must still review policies for versioned read APIs and secret history retention:

- A secret rotated on the target system does not mean its Vault history has been purged.
- The KV v2 **DELETE** API only marks a version as deleted; it does not permanently destroy the data.
- If destroy/undelete is required, use dedicated versioned KV APIs with appropriate policies and approval workflows.
- Enabling revision history can expand the retention footprint of old secrets; manage retention and max versions per security requirements.

### When a more explicit versioned API is needed

~~~java
import java.util.Map;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultVersionedKeyValueOperations;
import org.springframework.vault.support.Versioned;

VaultVersionedKeyValueOperations kv2 =
        vaultOperations.opsForVersionedKeyValue("secret");

Versioned<Map<String, Object>> snapshot =
        kv2.get("orders-credentials/orders-read");
~~~

Here `vaultOperations` is an injected `VaultOperations` variable. With `VaultVersionedKeyValueOperations`, you can read specific versions, perform CAS via `Versioned`, `delete` versions, `undelete`, and `destroy` as authorized. When these operations are needed, the direct API expresses intent and control paths much more clearly than repository CRUD.

## 10. Deletion in Repositories: Do Not Confuse delete with destroy

When calling:

~~~java
repository.deleteById("orders-read");
~~~

On KV v2, the repository operation maps to **DELETE**, which does not permanently destroy all versions like `destroy`. Data or metadata may still exist under Vault's versioning mechanism. Consequently, applications must distinguish:

| Operation | Meaning |
| --- | --- |
| Repository `deleteById(...)` | Deletes per Vault KV semantics; on KV v2 this is not destroy. |
| KV v2 `delete(...)` | Marks the version so it no longer appears on standard reads. |
| KV v2 `undelete(...)` | Restores a soft-deleted version if data is still retained. |
| KV v2 `destroy(...)` | Permanently destroys data at specified versions with irreversible effect. |
| Revoke dynamic DB credential | Revokes credentials managed by the Database engine via lease. |

**Repository deletion does not replace revoking passwords/API tokens on the target system.** If a static password has been exposed, beyond editing/deleting it in KV, you must rotate or disable the password in the database/upstream system. For dynamic secrets, use the engine's lease/revoke lifecycle rather than treating them as KV records.

## 11. Cases Where VaultOperations Is Mandatory

### 11.1. Dynamic database credentials and leases

~~~java
var response = vaultOperations.read("database/creds/orders-reader");
~~~

This call can issue **a fresh username/password**, along with `lease_id`/`lease_duration` depending on the engine. These are dynamic secrets, not documents stored by the application with `@Secret`. If you need renewal, rotation, revocation, or JDBC pool updates, use `SecretLeaseContainer`/`ManagedSecret` or an appropriate management mechanism. **Do not** wrap a `database/creds/...` endpoint as a fake `CrudRepository`.

### 11.2. Transit encryption

~~~java
byte[] plaintext = "example-only".getBytes(java.nio.charset.StandardCharsets.UTF_8);

String ciphertext = vaultOperations
        .opsForTransit()
        .encrypt("orders-encryption", plaintext,
                 org.springframework.vault.support.VaultTransitContext.empty());
~~~

Transit encrypts inside Vault so encryption keys never need to leave Vault. `CrudRepository.save` does not replace encrypt/decrypt/sign/verify or key rotation commands. Policies also target capabilities on endpoints such as `transit/encrypt/<key>` or `transit/decrypt/<key>`, entirely different from KV.

### 11.3. PKI, token, and sys

`VaultOperations.opsForPki(...)` provides the proper API for issuing/signing certificates and managing the PKI lifecycle. `opsForToken()` and `opsForSys()` serve their respective specialized functions. Workload authentication and session token management belong to `ClientAuthentication`/`SessionManager`. None of these are KV document CRUD.

For certificates/private keys, prefer CSR signing when the private key should stay where it is used; if a PKI API returns a private key, that response is a secret that must be protected. A Java repository does not automatically manage keystores, TLS reloads, or certificate `notAfter` expiration.

## 12. Permissions, Mount Discovery, and Security Standards

Both approaches are governed by Vault ACL policies. Production systems require:

1. **Workload identity**: Kubernetes, AppRole, GCP/AWS, or an infrastructure-supported mechanism; avoid statically stored root tokens.
2. **Accurate API path policies**: for KV v2, `secret/data/...` for data and `secret/metadata/...` for listing.
3. **Principle of least privilege**: a service that only reads one ID should not have `findAll`/LIST, write, delete, or destroy permissions.
4. **Controlled mount discovery**: verify that repository `sys/internal/ui/mounts/...` calls work under the active token.
5. **End-to-end TLS**: trust the Vault CA and hostname; do not disable TLS validation to bypass environment errors.
6. **Never store/log secrets**: keep them out of Spring Actuator `/env`, exceptions, request/response bodies, `toString`, JSON controllers, CI artifacts, and heap dumps.
7. **Constrain user-supplied IDs**: use regex/allowlists or business ID mappings; avoid passing raw Vault paths from HTTP requests.
8. **Separate ownership**: repositories manage static KV documents; database secret leases, PKI, and Transit must have dedicated lifecycle owners.

In particular, a repository method returning an entity with a password can be serialized into JSON by a controller if returned directly. Do not do this:

~~~java
// Anti-pattern: DTO may contain passwords and sensitive information.
@GetMapping("/credentials/{id}")
public CredentialDocument read(@PathVariable String id) {
    return repository.findById(id).orElseThrow();
}
~~~

Instead, use a service that enforces caller authorization, uses secrets only within a privileged backend, and **never returns sensitive documents** from public APIs. Vault has audit devices, but they cannot erase a password accidentally leaked into Java application logs.

## 13. Performance and Consistency Characteristics

| Behavior | Actual Mechanism | Operational Consequence |
| --- | --- | --- |
| `findById` | Reads a single key by path. | Efficient for a known ID; still incurs network latency. |
| `findAll` / `count` | LISTs the keyspace, potentially issuing many requests. | Cost grows with key count; requires LIST permission. |
| Prefix ID query | LISTs then filters by ID. | No server-side index; keep keyspaces moderate. |
| Paging/sorting | Executed client-side over the listed/fetched data. | Do not treat as indexed database pagination. |
| `save` | Writes a KV document under a key, typically replacing the whole body. | Watch out for schema drift and races. |
| `@Version` | KV v2 CAS to prevent lost updates. | Can conflict; requires re-read and retry handling. |
| `deleteById` | Follows KV version semantics. | Does not destroy history or revoke target-system credentials. |

Vault is not designed to replace a transactional database or a high-cardinality search engine. Use repositories for a relatively small set of secret documents with stable IDs and operation counts matching your SLA. In multi-replica deployments, caches or retries can produce stale versions and lost updates; use CAS when concurrent writes occur.

### Required monitoring

- Counts and latencies of `findById/save/delete` by operation and logical mount.
- Rates of `403`, `404`, schema mapping errors, and `OptimisticLockingFailureException`.
- Number of LIST requests and latency/pages for repository queries.
- Token login/renew failures (separated from KV data errors).
- Vault TLS/connectivity errors and failover behavior.
- Downstream secret refresh/rotation; a successful repository save does not prove consumers reloaded the password.

Never put password values, tokens, full secret paths containing sensitive IDs, or JSON payloads into metric labels or logs. When errors occur, distinguish `auth denied` from `policy denied` and from query/mapping failures.

## 14. Combining Repository and VaultOperations

You do not need to pick **one or the other for the entire application**. A service can inject both while keeping responsibilities clearly separated:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;

@Service
class OrdersVaultFacade {

    private final CredentialRepository documents;
    private final VaultOperations vault;

    OrdersVaultFacade(CredentialRepository documents, VaultOperations vault) {
        this.documents = documents;
        this.vault = vault;
    }

    CredentialDocument loadStaticConfig(String id) {
        return documents.findById(id).orElseThrow();
    }

    String encryptOneValue(byte[] data) {
        return vault.opsForTransit().encrypt(
                "orders-encryption", data,
                org.springframework.vault.support.VaultTransitContext.empty());
    }
}
~~~

This example cleanly separates KV document CRUD from Transit operations; for production, add ID validation, caller authorization, input filtering, and never leak `CredentialDocument` outside the business boundary. Sharing a `VaultOperations` bean authenticated via `SessionManager` prevents policies and tokens from scattering across custom repositories or adapters.

### Migration strategy from direct code to repository

1. Isolate `VaultOperations` calls that strictly perform CRUD on **the same set of KV documents**.
2. Identify the mount/keyspace, ID conventions, JSON schema, and existing versions.
3. Create a `@Secret` entity mapping compatible with legacy data; watch `_class`, nested fields, and fields not preserved by the mapper.
4. Add the repository interface and enable scanning on the targeted package scope.
5. Perform **read-only** repository reads in staging; compare against legacy responses and inspect only non-sensitive attributes.
6. Add `@Version` and verify CAS before allowing multiple writers, or keep the direct API if partial updates or special operations are needed.
7. Migrate a group of call sites from read-only to CRUD; monitor LIST calls, converter errors, and authorization.
8. Do not move Transit, PKI, dynamic secret leases, or token renewal into repositories just to "unify the API".
9. Once stable, remove legacy mapping code and expand integration/negative test coverage.

**Migration risk:** a repository `save` can replace the entire JSON document. Before migrating writers, test existing data containing fields from older versions and ensure nothing is dropped on round-trip.

## 15. Layered Troubleshooting

| Symptom | Possible Cause | Diagnostic Step |
| --- | --- | --- |
| Application fails to create repository bean | Missing `@EnableVaultRepositories`, wrong scan package, incompatible dependencies. | Check configuration and dependency management. |
| Repository errors during mount discovery | Token denied on `sys/internal/ui/mounts/...` or mount does not exist. | Inspect filtered audit HTTP status/path and verify exact role/policy. |
| `findById` returns empty on KV v2 | Wrong keyspace/ID, KV version/mount mismatch, or version was soft-deleted. | Check logical key, HTTP data/metadata paths, and test data. |
| `findAll` or prefix query returns `403` while `findById` works | Missing LIST permission on `secret/metadata/...`. | Grant LIST only if the business case truly requires it. |
| `save` fails with 403 | Missing create/update on data path, expired token, or wrong policy. | Verify token validity, actual API path, and capabilities. |
| `save` throws optimistic locking exception | Stale version/CAS updated concurrently. | Re-read, merge per business rules, and perform bounded retry. |
| Fields disappear after `save` | Entity mapping does not model every field; whole-body save overwrote them. | Add schema/version tests; use direct API when patching is needed. |
| Latency spikes on paging/sorting | Repository performs client-side LIST/fetch. | Shrink the keyspace or use a dedicated database/index. |
| Deleted secret still has metadata/history | KV v2 soft delete is not destroy. | Use versioned KV lifecycle APIs with proper permissions and approvals. |
| Token is alive but Database credentials fail | Dynamic secret lease expired independently. | Inspect lease and consumer connections; do not modify the repository. |
| TLS handshake failure | CA, SAN, mTLS, or network issue. | Fix client TLS configuration; never disable verification. |

If an error happens **before any HTTP response** (DNS, TCP, TLS), changing Vault permissions will not help. If it is a 403, identify the exact endpoint invoked by the repository (data, metadata/list, or mount discovery) before modifying policies.

## 16. Testing: Proving the Decision Is Sound

### Unit testing the service layer with JUnit 5 and Mockito

Unit tests for business logic should mock the repository interface, for example:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.util.Optional;
import org.junit.jupiter.api.Test;

class RepositoryConsumerTest {

    @Test
    void loadsKnownIdWithoutListingWholeKeyspace() {
        CredentialRepository repository = mock(CredentialRepository.class);
        CredentialDocument testValue =
                new CredentialDocument("orders-read", "demo-user", "demo-pass");

        when(repository.findById("orders-read"))
                .thenReturn(Optional.of(testValue));

        CredentialDocument loaded =
                repository.findById("orders-read").orElseThrow();

        assertEquals("orders-read", loaded.getId());
    }
}
~~~

This only verifies the mock contract and how the caller invokes `findById`; it **does not** test Vault mapping, mount discovery, LIST permissions, KV version/CAS, or JSON round-tripping. Do not treat a mock test as an integration test.

### Integration testing against a real Vault KV instance

Prepare an isolated test Vault instance with a KV v2 mount at `secret/` and a role scoped to a single keyspace policy. Scenarios to include:

| Case | Data / Condition | Assertion |
| --- | --- | --- |
| Repository save/find | Valid ID, dummy payload. | Reads back exact fields and keyspace. |
| String ID requirement | Entity with `@Id String`. | Repository generates the expected logical key. |
| Nested JSON + legacy schema | Contains nested map, unknown field. | Read/write does not accidentally corrupt unowned data. |
| No LIST permission | Only read granted on data path. | `findById` succeeds while prefix queries/findAll are denied on the actual endpoint. |
| Prefix ID query | Multiple test IDs. | Results filtered by ID, not searched by other fields. |
| Concurrent CAS | Two snapshots with the same version. | One update succeeds; stale-version update is rejected. |
| KV v2 revisions | Write multiple versions. | `RevisionRepository` retrieves authorized history accurately. |
| KV v2 delete | Delete a test ID. | Current version is no longer read as before, without confusing delete with destroy. |
| Wrong policy | Token missing read or mount discovery permission. | Fails at the right layer with no automatic privilege escalation. |
| Schema mismatch | Unconvertible field or changed class. | Controlled mapping error reported without logging secret payloads. |
| Network/TLS outage | Blocked connection or untrusted CA. | Error classified cleanly with bounded timeout. |
| Dynamic secrets are not KV | Call Database engine via dedicated API. | Confirms repositories do not replace lease issuance. |

**Never run write, delete, or CAS tests against production Vault**. Use dummy values only, dedicated test tokens, and clean up/roll back according to ownership rules. When features rely on mount discovery, ensure tests also cover `sys/internal/ui/mounts/...` and its corresponding permissions.

## 17. Project Decision Checklist

Before choosing a repository over `VaultOperations`, answer:

1. Is the target a **KV document with a stable String ID**, or a dynamic credential, certificate, or cryptographic operation?
2. Does the domain have repeated CRUD operations needing Java object mapping, or does it just read a few fixed secret paths?
3. Do you need to look up by **ID** or query by fields? If by fields, a Vault repository is not the query engine you want.
4. Will you use `findAll/count/paging`? How many records are in the keyspace, and does the policy permit LIST?
5. Which KV version is used? Do you require `@Version`/CAS, revisions, undelete, or destroy?
6. When saving a whole document, is there a risk of dropping fields written by other services or due to schema drift?
7. Do policies accurately cover `secret/data/*` and `secret/metadata/*`; does mount discovery work under the real Vault role?
8. Does the application have workload auth, valid TLS CA verification, token renewal, and logging that never leaks secrets?
9. If secrets feed a JDBC pool or TLS keystore, do consumers handle rotation rather than merely storing passwords in an entity?
10. Do you have real Vault integration tests for mapping, ACLs, concurrency, delete semantics, and network failures?

### Three sample decision scenarios

**Scenario A — Use a repository.** An internal service manages a few dozen KV documents of the same type, looked up by known IDs, occasionally updated with CAS, and storing nested JSON. `@Secret` + `CrudRepository` standardizes mapping and testing without complex queries.

**Scenario B — Use VaultOperations.** A microservice only reads `secret/orders/config` at startup, uses Transit to encrypt selected values, and requests PKI certificates via a role. A repository adds unnecessary abstraction and does not support most of these operations.

**Scenario C — Combine both.** A system manages static secrets with dedicated document CRUD while runtime services fetch dynamic database credentials, renew tokens, rotate passwords, and refresh JDBC pools. Use a repository for static KV aggregates; use `VaultOperations` with session/lease management for everything else.

**Conclusion:** **Vault Repository is Spring Data CRUD/mapping layered over the KV secrets engine**, not a "next-generation VaultOperations" or a database query engine. Choose a repository when **aggregates have IDs, share a schema, and need consistent CRUD**. Choose `VaultOperations` for **specific Vault APIs**, deep version lifecycles, Database leases, Transit, PKI, and tokens. Separating responsibilities keeps Java code clean, policies tight, avoids unnecessary secret scans, and preserves Vault security.

## Official References

- [Spring Vault – Vault Repositories](https://docs.spring.io/spring-vault/reference/vault/vault-repositories.html).
- [Spring Vault – Vault Secret Engines and KV Operations](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html).
- [Spring Vault – VaultOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html).
- [Spring Vault – @EnableVaultRepositories API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/configuration/EnableVaultRepositories.html).
- [Spring Vault – @Secret API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/mapping/Secret.html).
- [Spring Vault – VaultVersionedKeyValueOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultVersionedKeyValueOperations.html).
- [Spring Data Commons – Repository Interfaces](https://docs.spring.io/spring-data/commons/reference/repositories/core-concepts.html).
