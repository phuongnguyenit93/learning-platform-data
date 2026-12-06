# Comparing API Usage, PropertySource, and Repositories

> **Chapter:** Spring Vault Map  
> **Context:** Spring Vault lets Java applications work with HashiCorp Vault through direct API calls, Spring property sources, or the Spring Data repository model. All three approaches rely on the same Vault server and authorization policies, yet differ in **fetch timing**, **abstraction level**, **operation types**, and **secret lifecycle**.

## Learning Objectives

After this lesson, you can:

1. Explain when to use `VaultOperations`/`VaultTemplate`, `VaultPropertySource`/Spring Cloud Vault, or Vault Repositories.
2. Trace the path of a KV v2 secret from **mount + logical key** to a Java call, `Environment`, or a repository entity.
3. Write examples for reading KV via the API, declaring `@VaultPropertySource`, configuring `vault://`, and mapping entities with `@Secret`/`@Id`.
4. Understand repository boundaries: CRUD over KV, **ID-based** queries, key listing, optimistic locking with KV v2; never treat repositories like a SQL database.
5. Identify the right policies, token/lease lifecycles, caching/refresh behavior, data-leak risks, and errors to handle in each approach.
6. Design an integration test suite verifying all three Vault access patterns with a least-privilege workload identity.

## 1. The Problem: One Vault, Three Java Integration Styles

Suppose `orders-service` runs with Spring Boot on Kubernetes. The service has three requirements:

- **Requirement A:** During checkout, read an API key by known name and optionally invoke **Transit encrypt** for sensitive data. Java code must decide **when to call** and **how to process the result**.
- **Requirement B:** At startup, fetch a few properties such as a client secret or an HTTP client configuration password. Spring beans want to use `@ConfigurationProperties` or `Environment` without writing Vault read calls themselves.
- **Requirement C:** An internal admin tool manages partner credential sets by ID, such as `acme` and `globex`. The tool needs CRUD and conflict handling if two operators edit concurrently.

These three scenarios align with three approaches:

| Approach | Core Idea | Typically Appropriate When |
|---|---|---|
| **Direct API** | Developer calls `VaultOperations`/`VaultTemplate` or engine-specific APIs | Business-driven KV reads, dynamic credentials, Transit, PKI, conditional operations |
| **PropertySource** | Exposes Vault key/value pairs into `Environment` for Spring config binding | Sensitive startup configuration and properties consumed by beans |
| **Vault repository** | Maps Java objects onto KV records via `@Secret`, `@Id`, and `CrudRepository` | Managing a set of secret documents by ID with CRUD and controlled versioning |

**In this lesson, "repository" means Spring Vault's Vault Repositories**—not a Git repository, not a Spring Data JPA repository, and not a repository for searching docs or source code. It uses the **KV secrets engine** as the backend storing documents.

## 2. Where Do They Sit in the Architecture?

~~~mermaid
flowchart TB
    subgraph JVM["JVM: Spring Boot application"]
        B["Business service"]
        C["Config bean<br/>@ConfigurationProperties"]
        A["VaultOperations / VaultTemplate"]
        P["VaultPropertySource<br/>or Spring Cloud Vault Config Data"]
        R["Spring Data Vault Repository<br/>@Secret + @Id"]
        ENV["Spring Environment"]
        B -->|"1. Call API"| A
        P -->|"2. Load key/value"| ENV
        ENV --> C
        B --> C
        B -->|"3. CRUD by ID"| R
    end

    ID["Workload identity<br/>Kubernetes / AppRole / IAM"] --> AUTH["Vault auth method<br/>issues Vault token"]
    A -->|"HTTPS"| AUTH
    P -->|"HTTPS"| AUTH
    R -->|"HTTPS"| AUTH

    subgraph SERVER["HashiCorp Vault server"]
        AUTH --> ACL["Policy: path + capability"]
        ACL --> KV["KV v1 / KV v2"]
        ACL --> OTHER["Database / Transit / PKI"]
    end
    A -->|"Engine operations"| OTHER
    P -->|"Read config contexts"| KV
    R -->|"Read/write/list keyspace"| KV
~~~

The diagram shows three independent paths on the Java side sharing **the same trust boundary**: the Vault server still authenticates the workload and checks the Vault token and policy on **every request**. A `@Secret` annotation does not grant KV write permission; a `@VaultPropertySource` does not create a KV mount; and calling `vault.read(...)` never bypasses a policy.

### How to Read the Responsibility Boundaries

1. **Spring application:** decides which business flow each secret serves, who may call internal APIs, when to load/refresh, and must protect plaintext after retrieval.
2. **Spring Vault / Spring Cloud Vault:** translates Java APIs or configuration into HTTPS requests, provides auth/session integration, handles responses, and runs configured lifecycle mechanisms.
3. **Vault server:** manages auth methods, tokens, policies, KV/Database/Transit/PKI engines, auditing, TTLs/leases, and availability.
4. **Target system:** validates credentials at PostgreSQL or the payment provider; Vault returning an API key successfully does not prove the key is still active at the partner.

## 3. Detailed Comparison of the Three Approaches

| Criterion | API (`VaultOperations`) | PropertySource | Repository |
|---|---|---|---|
| Unit of work | A single request/operation chosen by code | Fields exposed as `Environment` properties | An entity identified by `@Id` |
| Timing | Decided by Java code | When config sources initialize; updates depend on separate mechanism | When calling `save`/`findById`/`delete` or query methods |
| Explicitness | High: specifies mount, path, backend, and operation explicitly | Medium: declares context and precedence | High in domain model, lower on HTTP paths generated by abstraction |
| KV v2 | Explicitly selects `KV_2` with the KV API | Auto-detects/reads via framework configuration | Supports KV v2, detecting engine version at runtime |
| Other engines | Can operate Database, Transit, PKI | Can read config/leased secrets as supported | Focused on **KV**, not an interface for Transit/PKI |
| How results are consumed | `VaultResponse`, mapped objects, or engine-specific types | `Environment`, `@Value`, `@ConfigurationProperties` | Java entities and Spring Data methods |
| Reading collections | Write custom list/get logic | Not meant for querying collections of documents | `findAll`/ID queries; may require `list` + multiple requests |
| Writes/deletes | Explicitly call API and control semantics | Primarily for reading configuration | `save`/`delete` following KV semantics |
| Versioning/CAS | Can use matching KV v2 APIs | Typically reads current config value | `@Version` supports optimistic locking with KV v2 |
| Runtime cost | Depends on call frequency, caching, timeouts | Typically concentrated at config load; refresh depends on mechanism | Multiple calls for list/query/sort, loading full documents when needed |
| Primary risks | Logging responses, wrong paths, inappropriate retries | Secrets spreading into `Environment` and beans, property precedence | Broad write/list rights, overwriting fields, assuming a SQL query engine |

No single "most advanced" approach fits every situation. Choose based on **secret type, required permissions, timing of use, and impact when a secret changes**.

## 4. Approach 1 — Direct API via `VaultOperations`

`VaultOperations` is the interface and `VaultTemplate` is the standard implementation. They give Java explicit control to read/write/delete a path, invoke secrets-engine operations, and govern response handling.

### 4.1. Reading a KV v2 Secret

Assume infrastructure has configured:

~~~text
Vault endpoint: https://vault.internal.example:8200
Secrets mount: secret/                     (KV version 2)
Logical key:   apps/orders/payment
Field:         api-key
HTTP read:     GET /v1/secret/data/apps/orders/payment
Policy path:   secret/data/apps/orders/payment
~~~

With a `VaultOperations` bean configured with the right endpoint, workload authentication, and TLS:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public class PaymentKeyGateway {

    private final VaultKeyValueOperations kv;

    public PaymentKeyGateway(VaultOperations vault) {
        this.kv = vault.opsForKeyValue("secret", KeyValueBackend.KV_2);
    }

    public String getApiKey() {
        VaultResponse response = kv.get("apps/orders/payment");
        if (response == null) {
            throw new IllegalStateException("Required payment secret is missing");
        }

        Object value = response.getRequiredData().get("api-key");
        if (!(value instanceof String apiKey) || apiKey.isBlank()) {
            throw new IllegalStateException("Required payment field is missing");
        }
        return apiKey;
    }
}
~~~

Notes:

- `"secret"` is the mount; `"apps/orders/payment"` is the logical key. The high-level KV API handles KV v2's `data/` path segment automatically.
- `GET /v1/...` is the HTTP URL; when writing a Vault policy, omit `/v1/`.
- `getApiKey()` can be called on demand and paired with intentional caching/refresh; this example intentionally omits caching.
- Never print `VaultResponse` to logs, never return the key in API responses, and never use a root token as identity proof.

### 4.2. When the Direct API Is the Clear Choice

Transit encryption is a prime example: Java must send formatted plaintext and receive ciphertext for **each** business operation, not fetch a fixed configuration property. Likewise, issuing leased Database credentials, issuing PKI certificates, reading specific KV versions, or operating across multiple mounts should never be crammed into a `@Value`.

Example calling Transit via the generic API:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Map;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

class CustomerDataCrypto {
    private final VaultOperations vault;

    CustomerDataCrypto(VaultOperations vault) {
        this.vault = vault;
    }

    String encrypt(String plaintext) {
        String encoded = Base64.getEncoder().encodeToString(
            plaintext.getBytes(StandardCharsets.UTF_8));
        VaultResponse response = vault.write(
            "transit/encrypt/orders-pii", Map.of("plaintext", encoded));
        if (response == null) {
            throw new IllegalStateException("No Transit response");
        }
        Object value = response.getRequiredData().get("ciphertext");
        if (!(value instanceof String cipherText) || cipherText.isBlank()) {
            throw new IllegalStateException("No Transit ciphertext");
        }
        return cipherText;
    }
}
~~~

Here Base64 is solely the **encoding required by the Transit API**, not security encryption. The Vault server itself performs encryption using an authorized key. `orders-service` needs the matching capability on `transit/encrypt/orders-pii`; do not grant decrypt unless required. Secrets and plaintext must never be logged.

### 4.3. Risks When the Application Calls APIs Explicitly

Direct code must manage fetch timing, timeout/retry limits, caching, `403`/`404` handling, and secret replacement. For APIs with side effects such as issuing dynamic DB accounts, a timeout can occur **after Vault already processed the request**; blind retries can issue duplicate credentials. Understand the semantics of each endpoint.

## 5. Approach 2 — PropertySource: Feeding Secrets into Spring Configuration

`PropertySource` is Spring `Environment`'s abstraction supplying configuration values by key. With Vault, there are **two related yet distinct integration paths**:

1. **Spring Vault core:** uses `VaultPropertySource` or `@VaultPropertySource` inside a Spring context that already has a Vault client.
2. **Spring Cloud Vault:** uses Spring Boot Config Data, typically declaring `spring.config.import: vault://` to prepare property sources automatically during startup.

Both share the goal of **reading configuration data** to bind into beans. Spring Cloud Vault brings bootstrap automation and selects config contexts by application name and profile; do not assume Spring Vault core lacks `PropertySource` support altogether.

### 5.1. Spring Vault Core's `@VaultPropertySource`

Assume the same KV v2 logical key `apps/orders/payment` holds field `api-key`. You can expose the value into `Environment`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.vault.annotation.VaultPropertySource;

@Configuration
@VaultPropertySource(
    value = "secret/apps/orders/payment",
    propertyNamePrefix = "payment."
)
class PaymentPropertiesConfiguration {

    @Bean
    PaymentClientSecret paymentClientSecret(Environment env) {
        return new PaymentClientSecret(
            env.getRequiredProperty("payment.api-key"));
    }
}

record PaymentClientSecret(String value) { }
~~~

In this example:

- The annotation uses path `secret/apps/orders/payment` **without adding `data/`** even though the engine is KV v2; Spring Vault resolves the backend path through its corresponding mechanism.
- The `payment.` prefix turns the Spring property key into `payment.api-key`.
- A `VaultTemplate`/`VaultOperations` must already be configured and available when the property source is created. Ensure proper **initialization ordering**; if a secret is required by a bean too early, reading it too late will fail.
- `PaymentClientSecret` receives the value when the bean is created. If the property source refreshes later, a bean already holding the old `String` **does not automatically update its value**.

Spring Vault also provides `org.springframework.vault.core.env.VaultPropertySource` to register programmatically with `ConfigurableEnvironment.getPropertySources()`, letting you specify precedence explicitly. For instance, registering via `addFirst` places Vault properties ahead of other sources defining the same key. Precedence matters when config files, environment variables, and Vault all define `payment.api-key`.

### 5.2. Spring Cloud Vault with Config Data

In a Spring Boot application using a compatible Spring Cloud Vault release, you can write:

~~~yaml
spring:
  application:
    name: orders-service
  config:
    import: "vault://"
  cloud:
    vault:
      uri: "https://vault.internal.example:8200"
      authentication: KUBERNETES
      kubernetes:
        role: orders-role
      kv:
        enabled: true
        backend: secret
~~~

`vault://` imports enabled configuration sources per Spring Cloud Vault rules; with default KV, contexts typically derive from `spring.application.name` and active profiles. You can use a **contextual location** such as `vault:///secret/apps/orders/payment` to target an exact context, depending on version and backend setup. Never mix both declarations without checking which paths are actually read.

For this example to work, you need compatible dependencies, a Kubernetes auth role configured in Vault, a valid ServiceAccount token/trust relationship, Vault CA trust, and policies covering the exact context paths. A YAML property **does not create a Vault server, secret mount, or role by itself**.

### 5.3. Property Precedence, Refresh, and Sensitivity

| Concern | Consequence |
|---|---|
| **PropertySource ordering** | Duplicate keys may be shadowed by higher-precedence sources; declare and verify precedence |
| **Startup dependency** | Unreachable Vault or failed auth can block required config reads and prevent startup |
| **Missing key** | Some mechanisms have options to ignore missing secrets/contexts; do not assume `404` always fails startup |
| **Config bound into beans** | Beans usually hold snapshots; refreshing properties does not mean HTTP clients/datasources/pools rebuild automatically |
| **Secrets present in `Environment`** | Application code and diagnostic tools with sufficient access can read them; restrict Actuator, debug dumps, and logs |
| **Leases/rotation** | `@VaultPropertySource` offers renewal/rotation options; check secret type and configuration; KV versions are not credential leases |

For dynamic secrets like Database credentials, `SecretLeaseContainer` and lease-aware property sources can help request/renew/rotate values as configured. **Changing a value in `PropertySource` does not guarantee HikariCP swapped the connection pool's username/password.** You need application logic listening to events, building a new pool, migrating connections, and handling TTLs cleanly.

## 6. Approach 3 — Vault Repositories: Entity Mapping and CRUD over KV

Vault Repositories build on the **Spring Data repositories** model. Instead of writing `kv.get("...")` and `kv.put("...")` for every ID, the application models an entity and calls `CrudRepository`. Entity fields map to a **JSON document** in KV. This API suits a bounded collection of secret records managed by identifier.

### 6.1. One Entity, One Keyspace, One ID

Example internal tool storing credentials for partners:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.vault.repository.mapping.Secret;

@Secret(value = "partner-credentials", backend = "secret")
public class PartnerCredential {

    @Id
    String id;

    @Version
    long version;           // Used for KV v2 optimistic locking.

    String apiKey;

    protected PartnerCredential() { }

    public PartnerCredential(String id, String apiKey) {
        this.id = id;
        this.apiKey = apiKey;
    }
}
~~~

~~~java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface PartnerCredentialRepository
        extends CrudRepository<PartnerCredential, String> {

    List<PartnerCredential> findByIdStartsWith(String prefix);
}
~~~

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.repository.configuration.EnableVaultRepositories;

@Configuration
@EnableVaultRepositories(
    basePackageClasses = PartnerCredentialRepository.class)
class PartnerVaultRepositoryConfiguration {
    // A suitable VaultTemplate must already be declared/configured.
}
~~~

Here:

- `@Secret` is **Spring Vault's** annotation: `org.springframework.vault.repository.mapping.Secret`. The value `partner-credentials` sets the **keyspace**; `backend = "secret"` specifies the example KV mount.
- `@Id` identifies the document ID; the ID must map to `String` under Vault Repositories' mechanics.
- `@EnableVaultRepositories` enables proxy generation for repository interfaces.
- Requires `spring-vault-core` and matching Spring Data modules, including `spring-data-keyvalue` and `spring-data-commons` per compatible BOM/branch.
- `@Version` enables optimistic locking on **KV v2**; never treat this version as a TTL or API key expiry at the provider.

Usage could look like:

~~~java
import java.util.List;
import org.springframework.stereotype.Service;

@Service
class PartnerCredentialAdmin {
    private final PartnerCredentialRepository repository;

    PartnerCredentialAdmin(PartnerCredentialRepository repository) {
        this.repository = repository;
    }

    void demonstrateWithFakeData() {
        // Use only fake keys in tests/demos.
        repository.save(
            new PartnerCredential("acme", "DEMO-NOT-A-REAL-KEY"));
        PartnerCredential loaded = repository.findById("acme").orElseThrow();
        List<PartnerCredential> matches =
            repository.findByIdStartsWith("ac");
        repository.deleteById("acme");
    }
}
~~~

The snippet shows constructor injection into an internal service; `loaded` and `matches` represent retrieved data during a demo. Do not run this create/delete flow against real secrets when you only intend to test reading. In production tools, grant write permissions strictly to administrative tasks and handle results without exposing credentials.

If mount `secret` is KV v2, a document with keyspace `partner-credentials` and ID `acme` maps to **logical key** `partner-credentials/acme`, with HTTP data path `secret/data/partner-credentials/acme`. The repository resolves the path from metadata/annotations and detects the engine version at runtime; do not put `data/` inside `@Secret`.

### 6.2. Repositories Are Not a SQL Query Engine

Vault KV has no SQL query execution engine. Vault Repositories support query methods based on **ID predicates**, such as `findByIdStartsWith("ac")`. Querying typically requires **listing IDs under the keyspace, filtering, and then reading matching documents**. Sorting and paging may happen in memory, causing multiple requests and rising overhead as the keyspace grows.

Therefore:

- Do not assume `findByApiKey(...)` or arbitrary property queries work as in Spring Data JPA.
- `findAll()`, `count()`, prefix queries, and paging may require the `list` capability on the KV v2 metadata path.
- Lists of IDs and key names can themselves be sensitive; do not grant `list` if the application only reads a single known ID.
- Repositories are not suitable for storing millions of orders or transactions for search, joins, aggregations, or large-scale pagination.

### 6.3. Save, Delete, and Optimistic Locking

**Saving entities:** the repository may write the **entire document** per its mapping. If another process stored extra fields under the same KV key that the entity does not map, calling `save` can drop unmapped fields in the new version. Avoid multiple applications overwriting the same document with different schemas.

**KV v2 version/CAS:** with `@Version`, Spring Vault can pass the expected version into KV v2's compare-and-set mechanism. If two processes read version N and both save, the second may receive `OptimisticLockingFailureException` because the version changed. Handle retries/merges from actual data; never blindly overwrite newer versions.

**Deleting in KV v2:** `CrudRepository.delete(...)` uses KV v2's **DELETE** operation, which is typically a soft-delete of the current version; it does **not** permanently wipe version contents via `destroy`. If business compliance requires unrecoverable deletion, design separate KV v2 permissions and workflows.

**Backend detection:** Vault Repositories and property sources may inspect mount/version via endpoints like `sys/internal/ui/mounts/...`. Ensure Vault server/policies allow appropriate mount discovery; granting access only to `secret/data/...` is sometimes insufficient for an abstraction to initialize cleanly.

### 6.4. Why Repositories Do Not Replace Transit or PKI APIs

`PartnerCredentialRepository.save(...)` stores a document in KV. It does not encrypt plaintext via Transit under separate encrypt/decrypt policies, does not ask Vault PKI to sign a CSR, and does not issue leased Database credentials. When business flows require those operations, use **direct engine APIs** or engine-specific abstractions, even if other business metadata is managed via a repository.

## 7. One Requirement, Three Access Paths: Checking the Exact Paths

Assume an administrator mounted `secret/` as KV v2 and created two logical keys:

~~~text
secret/                              # KV v2 mount
  apps/orders/payment                # Config document: api-key
  partner-credentials/acme           # Admin document: apiKey, ...
~~~

| Approach | Java / Config Input | HTTP / API Path Called by System | Why They Differ |
|---|---|---|---|
| KV v2 API | `opsForKeyValue("secret", KV_2).get("apps/orders/payment")` | `GET /v1/secret/data/apps/orders/payment` | Developer specifies mount and logical key explicitly |
| `@VaultPropertySource` | `"secret/apps/orders/payment"` | Reads config key via corresponding KV v2 API | Framework takes context source and exposes fields as properties |
| Spring Cloud Vault contextual location | `vault:///secret/apps/orders/payment` | Reads declared config context | Config Data determines load timing and precedence |
| Repository `findById("acme")` | `@Secret("partner-credentials")` and ID `acme` | `GET /v1/secret/data/partner-credentials/acme` | Logical key formed from keyspace/ID |
| Repository `findByIdStartsWith("a")` | ID prefix query | May `LIST` metadata then `GET` documents | KV does not query by field like SQL |

For KV v2, the **policy path to read data** uses `secret/data/...` and the **policy path to list** uses `secret/metadata/...`. Each abstraction hides URL assembly, yet **does not alter Vault-side permission rules**.

### Example Policy to Read One Configuration Secret

~~~hcl
path "secret/data/apps/orders/payment" {
  capabilities = ["read"]
}
~~~

### Example Permissions for an Internal Repository Admin Tool

~~~hcl
# Admin tool operates only within the partner-credentials keyspace.
path "secret/data/partner-credentials/*" {
  capabilities = ["create", "read", "update", "delete"]
}

# Grant only when findAll/count/ID-prefix queries are genuinely needed.
path "secret/metadata/partner-credentials" {
  capabilities = ["list"]
}
~~~

These policies illustrate KV v2 **data/metadata paths**. Deployments may also need permissions/paths for mount discovery via `sys/internal/ui/mounts/...` depending on Vault server version and config; verify via integration tests with an actual role. Never grant wildcard permissions on all of `secret/*` or `sys/*` simply because repository initialization failed.

## 8. When Does a Secret Become Configuration? When Does It Become an Entity?

Suppose a partner API key lives in KV:

| Viewpoint | Representation in Java | Who Manages the Lifecycle? |
|---|---|---|
| Direct API | `String apiKey` fetched at the business call site | Business service chooses refresh/cache and handles key rotation |
| PropertySource | `payment.api-key` in `Environment`, bound to beans | Infrastructure loads properties; app must update beans/clients when values change |
| Repository | `PartnerCredential` with ID, version, secret fields | Admin tool calls save/delete; external workflow must still revoke API key at issuer |

Across all three approaches, a **static secret** in KV v2 does not expire just because its version changed, and content entering the heap remains plaintext the application must protect. For **dynamic secrets** such as Database credentials, TTLs/leases and re-issuance mechanics shape the design; here direct APIs or lease-aware PropertySource integrations usually fit better than a CRUD repository.

### Distinguishing Three Lifetimes

1. **Vault token TTL:** how long the workload may use the token to call Vault; renewable/re-loginable if auth method and server allow.
2. **Secret lease TTL:** lifetime of dynamic credentials issued by an engine (e.g., Database); renew/reissue/revoke must be managed separately and coordinated with the connection pool.
3. **KV v2 version:** revision history of a KV document; does **not** govern API key lifetime at the target system.

Spring Vault's `LifecycleAwareSessionManager` handles token lifecycles when eligible; `SecretLeaseContainer` manages **explicitly registered** leased secrets. Neither automatically refreshes every bean bound from `PropertySource`, updates every connection pool, or turns a repository into a credential lease manager.

## 9. Making the Choice: A Practical Decision Tree

~~~mermaid
flowchart TD
    START{"What does the app need<br/>to do with Vault?"}
    START -->|"Encrypt/decrypt, PKI, dynamic creds,<br/>or runtime-input operations"| API["Use VaultOperations / VaultTemplate"]
    START -->|"Load properties at config time"| CONFIG{"Need Spring Boot<br/>config management?"}
    CONFIG -->|"Yes, by context/profile"| CLOUD["Spring Cloud Vault Config Data"]
    CONFIG -->|"Already have VaultTemplate,<br/>need a few source properties"| PS["Spring Vault @VaultPropertySource"]
    START -->|"CRUD a set of JSON documents<br/>by ID"| REP{"Genuinely need list/query<br/>and multiple documents?"}
    REP -->|"Yes, reasonable volume"| REPOS["Vault Repository + Spring Data"]
    REP -->|"No, just a few named keys"| API
    REPOS --> CHECK["Verify KV engine, ID queries,<br/>list policy, versioning, and write semantics"]
~~~

Concrete choices:

| Requirement | Preferred Choice | What to Verify |
|---|---|---|
| Read one secret during a job | Direct API | Caching strategy, runtime errors, exact path permission |
| Load SMTP password at Spring startup | PropertySource | Config precedence, missing-secret behavior, refresh/restart plan |
| Load config by Spring Boot app/profile | Spring Cloud Vault | Context paths, version compatibility, bootstrap auth |
| Internal tool CRUDing partners by ID | Repository | Keyspace, create/update/list rights, CAS versioning, delete impact |
| Need queries by `email`, `status`, `createdAt` | Dedicated database/index, not Vault Repo | Vault query derivation is mainly by ID; no SQL engine |
| Need per-request Transit encrypt | Direct API | Encrypt permission, payload encoding, timeout / no plaintext fallback |
| Obtain dynamic DB credentials and cycle pools | API / lease-aware integration | Token TTL differs from lease TTL; swap pool on time |
| Obtain mTLS certificates from PKI | API / PKI-aware lifecycle | Private key handling, TTL, reloading TLS context/certs |

## 10. Error Handling: Reading Each Abstraction's Signals Properly

| Symptom | Where It Occurs | Common Cause | How to Handle |
|---|---|---|---|
| HTTP 403 from Vault | All three | Token lacks `read`/`list`/`update`; wrong KV v2 path; mount discovery blocked | Inspect Vault audit/policy and actual API path; never retry with a root token |
| HTTP 404 / missing key | API, PropertySource, Repository | Wrong mount, key, context, or deleted version | Distinguish required vs. optional; never treat all as empty success |
| Bean fails to create at startup | PropertySource, Cloud Vault | Config source initializes too late, Vault unavailable, bad auth/TLS | Fix bootstrap/context ordering, dependencies, and fail-fast policy |
| New property loaded, yet HTTP client uses old key | PropertySource | Bean bound snapshot and cached old value | Rebuild/reconfigure client per rotation strategy |
| `findAll`/`count` denied | Repository | Missing `list` on KV v2 metadata path | Grant scoped `list` if truly needed; otherwise use `findById` |
| Save overwrites fields or conflicts | Repository | Full-document mapping, `@Version` CAS conflict | Enforce unified schema, optimistic locking, and controlled conflict handling |
| Repository fails mount detection | Repository, PropertySource | `sys/internal/ui/mounts/...` unavailable or missing permission | Check behavior/ACL for your Vault version |
| Token expired/revoked | All three | TTL/renewability/auth method | Re-auth or fail closed; distinguish token from secret lease |
| DB lease expired | API / dynamic-credential PropertySource | Not renewed/reissued and pool not swapped | Issue fresh credentials, roll over connection pool, test against real DB |
| TLS handshake / timeout / 5xx | All three | CA, DNS, network, Vault HA, overload | Keep TLS verification, timeouts + bounded retries mindful of idempotency |

**Do not collapse every error into "secret missing."** A `403` means Vault policy denied access; a timeout is an infrastructure failure; a `404` may be a missing key/context. For secrets required for authentication/encryption, the application must **fail closed** rather than falling back to a default password or saving plaintext.

### Error Handling in Code

With the direct API, Java can classify errors at the call site via Spring Vault/transport exceptions. With PropertySource, errors can surface **before the REST server even starts**. With Repositories, errors can arise during `save`, `findById`, `findAll`, and mapping/versioning checks. Those distinct timing points dictate where retries, alerts, and fallbacks belong.

## 11. Performance and Security: No Unintended Trade-Offs

### 11.1. Performance

- **Direct API:** each runtime call incurs network, auth/session, and engine latency. Caching lowers KV load, yet extends how long rotated secrets stay in use.
- **PropertySource:** convenient for loading a few config contexts at startup; loading excessive keys/contexts tightly couples startup to Vault. Bound secrets do not automatically update in every bean.
- **Repository:** prefix/sort/page queries may require listing IDs and reading many documents. It is not a business database optimized for search, analytics, or high write throughput.

### 11.2. Security

- **Least privilege:** each workload receives its own role with exact capabilities on exact API paths. Never share one token to both read runtime KV and mutate/delete all repository keys.
- **PropertySource exposure:** `Environment`, `@ConfigurationProperties`, and actuator/config dumps can indirectly expose values. Lock down management endpoints and scrub logs.
- **Repository exposure:** `findAll`/`count` can expose many keys/IDs; `save` can corrupt data across mismatched schemas. Never expose a REST controller letting callers pass arbitrary keyspaces/IDs and returning secret entities.
- **Transport:** Vault runs over HTTPS with CA and hostname verification. Never disable TLS checks.
- **Lifecycle:** writing a new KV v2 version does not revoke the old API key at third parties; code must coordinate rotation and origin revocation.
- **Auditing:** enable and operate Vault audit devices properly; never log Vault tokens, secret values, private keys, or Transit plaintext in logs/traces/metrics.

## 12. Integration Testing All Three Approaches in One Application

Mocking `VaultOperations` is useful for checking field parsing and error handling, yet it does not prove policy paths, KV v2 detection, mount discovery, or repository queries work. Use a real **test-only** Vault (e.g., an isolated container or dev server) with fake secrets.

### 12.1. Test Setup

1. Start a test Vault with TLS/config matching the test suite; enable KV v2 at mount `secret`.
2. Create key `apps/orders/payment` holding a fake `api-key`; create keyspace `partner-credentials/` for the repository.
3. Configure a least-privilege auth role/token plus a role intentionally missing `read`/`list` for negative tests.
4. Register the `VaultOperations` bean and configure `@VaultPropertySource` or Spring Cloud Vault per test case; enable `@EnableVaultRepositories` with compatible dependencies.
5. Ensure logs, test reports, and stack traces never print raw secrets.

### 12.2. Test Matrix

| Test | What It Verifies |
|---|---|
| KV v2 API reads correctly | `kv.get("apps/orders/payment")` retrieves `api-key`; actual path hits `secret/data/...` |
| API wrong path / missing permission | `404`/null and `403` are handled distinctly without infinite retries |
| PropertySource mapping | `payment.api-key` appears in `Environment` with expected precedence and prefix |
| Config Data import | `vault://` or contextual paths pick the right source; bootstrap/missing-secret failures follow configuration |
| PropertySource refresh | After KV rotation, beans/HTTP clients holding old keys actually update per designed strategy |
| Repository CRUD | `save`, `findById`, `deleteById` affect the target keyspace without deleting unrelated keys |
| Repository queries | `findByIdStartsWith` works when `list` is granted, and denies/fails cleanly when unauthorized |
| Repository CAS | Concurrent saves on the same version trigger `@Version` conflict detection on KV v2 |
| Repository delete | Confirms KV v2 soft-delete differs from permanent version `destroy` |
| Mount detection | PropertySource/Repository identifies KV engine version when test auth/policy permits |
| Token expiration | API/config/repository paths react properly to expired or revoked login tokens |
| Vault unavailable | Startup/runtime apply timeouts, bounded retries, and never fall back to leaking data |

### 12.3. Small Target Test Without Real Credentials

~~~java
// Pseudocode for an integration test against a test Vault instance:
String value = paymentKeyGateway.getApiKey();
assertThat(value).isEqualTo("demo-key");

assertThat(environment.getProperty("payment.api-key"))
    .isEqualTo("demo-key");

PartnerCredential saved =
    partnerCredentialRepository.save(
        new PartnerCredential("acme", "fake-key"));

assertThat(partnerCredentialRepository.findById("acme"))
    .isPresent();
~~~

This is an illustrative assertion skeleton; you must wire the full Spring context, test Vault instance, policies, imports/config, and beans. Never run code in a theory lesson or treat these four assertions alone as proof that integration tests pass.

## 13. Scenario Exercises and Self-Check Questions

### Scenario 1 — One API Key: Should We Use a Repository?

A service only needs to read `secret/apps/orders/payment` when calling the payment gateway. You do not need to create, query, or edit a list of keys by ID. **Direct KV API or PropertySource** is simpler, depending on read timing. Adding Vault Repositories only increases abstraction and may introduce unnecessary discovery/`list` requirements.

### Scenario 2 — Many Partners, Yet Queries Needed by Creation Date

An admin tool manages thousands of partner credentials and needs to search by `createdAt`, `status`, multiple filters, and pagination. Vault repositories only support ID-based queries, not SQL/Elasticsearch queries. **An indexed database** can store non-sensitive metadata for lookup while actual secrets remain in Vault under dedicated keys, policies, and lifecycles.

### Scenario 3 — `@VaultPropertySource` Works, Yet the Datasource Still Fails Login

KV has a new version and the property source received the new value, yet the previously initialized datasource still uses the old password. Increasing Vault read permissions will not fix this: design datasource refresh/rebuild and valid connection pool replacement. If dynamic credentials carry leases, track TTL/renew/reissue separately.

### Scenario 4 — Repository `deleteById` Called, Yet Permanent Erasure Is Not Met

With KV v2, repository `deleteById` does not permanently destroy older versions. If compliance mandates physical erasure, use the `destroy` operation or proper retention management, dedicated admin permissions, backup/audit plans, and verification. Never call `deleteById` and assume data is unrecoverable.

### Self-Check Questions

1. What is the difference in **when Vault is called** among `kv.get(...)`, `@VaultPropertySource`, and `repository.findById(...)`?
2. Does Spring Vault core include `@VaultPropertySource`, or is Spring Cloud Vault mandatory?
3. Given KV v2 mount `secret` and logical key `apps/orders/payment`, state the HTTP read path and policy path.
4. Why don't `@Secret`/`@Id` and `CrudRepository` turn Vault into a database capable of querying arbitrary fields?
5. Why can `findByIdStartsWith` require `list`, whereas `findById("acme")` does not necessarily require it?
6. What problem does `@Version` solve? How does it differ from TTL and leases?
7. Why isn't `CrudRepository.deleteById` on KV v2 equivalent to permanent `destroy`?
8. When PropertySource updates a password yet HikariCP still uses the old one, what must be fixed?
9. Why is per-request Transit encryption a better fit for the direct API than `@Value` or a repository?
10. Which tests must run against a real Vault instance to verify mount detection, policies, and optimistic locking?

## 14. Takeaways

The three integration styles solve **three different problems**:

- **API:** explicit operations at the exact moment Java decides; most complete for KV/Database/Transit/PKI.
- **PropertySource:** turns secrets into Spring configuration; reduces read boilerplate, yet requires control over bootstrap, precedence, refresh, and config exposure.
- **Repository:** KV document CRUD by ID; convenient for structured secret-admin tools, yet depends on metadata/`list`/engine versions and does not replace business databases.

These convenience layers **do not replace the Vault server**, **do not grant policies**, **do not turn KV versions into TTLs**, and **do not protect plaintext once loaded into the JVM**. The right choice clarifies who is authorized, what operation occurs, the change lifecycle, and what happens when Vault denies access or becomes unavailable.

## Official Documentation

- [Spring Vault — Reference Documentation](https://docs.spring.io/spring-vault/reference/)
- [Spring Vault — VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html)
- [Spring Vault — Property Sources](https://docs.spring.io/spring-vault/reference/vault/propertysource.html)
- [Spring Vault — Vault Repositories](https://docs.spring.io/spring-vault/reference/vault/vault-repositories.html)
- [Spring Vault — Credentials Rotation](https://docs.spring.io/spring-vault/reference/vault/credential-rotation.html)
- [Spring Cloud Vault — ConfigData API](https://docs.spring.io/spring-cloud-vault/reference/config-data.html)
- [Spring Cloud Vault — Reference Documentation](https://docs.spring.io/spring-cloud-vault/reference/)
- [HashiCorp Vault — KV v2 HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2)
- [HashiCorp Vault — ACL Policies](https://developer.hashicorp.com/vault/docs/concepts/policies)
- [Spring Data Commons — Working with Repositories](https://docs.spring.io/spring-data/commons/reference/repositories.html)

> **Version and Scope Note:** Repository APIs, annotation mapping, mount discovery handling, Config Data, and lifecycles are influenced by your actual Spring Vault, Spring Cloud Vault, and HashiCorp Vault versions. Code in this lesson uses illustrative examples with fake data; for production, configure workload auth, TLS, roles/policies, verify dependency matrices, and run integration tests against the exact backend.
