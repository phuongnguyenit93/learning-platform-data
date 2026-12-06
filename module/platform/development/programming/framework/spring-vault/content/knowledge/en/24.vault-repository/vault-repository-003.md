# Enabling Repositories with @EnableVaultRepositories

## 1. The Problem: Why Use Vault Repository?

In Java applications, `VaultTemplate` can read/write secrets in HashiCorp Vault by explicit path. When multiple parts of an application work with objects that have stable IDs, developers often end up rewriting JSON-to-Java mapping logic, response checks, and CRUD boilerplate.

**Spring Vault Repository** applies the **Spring Data Repository** model onto Vault's **KV secrets engine**: a developer declares an interface such as `CrudRepository<PaymentCredential, String>`, and Spring generates an implementation via a repository proxy. The **`@EnableVaultRepositories`** annotation activates discovery for those repository interfaces.

This lesson belongs to the **Vault Repository** chapter of the **SPRING_VAULT** module. The module covers Java applications accessing Vault via `VaultTemplate`, workload authentication and ACLs, KV secrets, tokens/leases, Transit encryption, PKI, error handling, monitoring, and integration testing. Here, the primary focus is **enabling repositories in the Spring context, wiring the Vault client properly, and verifying that the repository works**.

After completing this lesson, you should be able to:

1. Understand what `@EnableVaultRepositories` enables and what it does not enable.
2. Declare a `@Secret` domain class, an `@Id` field, and an interface extending `CrudRepository`.
3. Choose the right packages to scan via `basePackageClasses` or `basePackages`.
4. Supply `VaultOperations` / `VaultTemplate` and compatible dependencies.
5. Read/write/delete entities on KV v2 under least-privilege policies, distinguishing `read`, `create`, `update`, `delete`, and `list`.
6. Diagnose missing repository beans, wrong KV paths, missing permissions, or soft-deleted secrets.

> **Boundary:** Spring Vault repositories serve **KV secrets**. They do not turn Transit, PKI, AppRole, or dynamic database credentials into SQL-queryable CRUD entities.

## 2. How Does Repository Execution Flow?

~~~mermaid
flowchart TD
    A["Spring @Configuration with @EnableVaultRepositories"] --> B["VaultRepositoriesRegistrar"]
    B --> C["Scan repository interfaces in base packages"]
    C --> D["Create repository proxy"]
    D --> E["Use KeyValueOperations / VaultKeyValueTemplate"]
    E --> F["VaultOperations / VaultTemplate"]
    F --> G["Vault HTTP API and ACL"]
    G --> H["KV secrets engine v1/v2"]
    I["Entity @Secret and @Id"] --> E
    J["Workload authentication and Vault token"] --> F
~~~

Components and responsibilities:

| Component | Role |
| --- | --- |
| `@EnableVaultRepositories` | Enables repository scanning and registers proxy creation infrastructure |
| `VaultRepositoriesRegistrar` | Integrates repository configuration with the Spring bean registry |
| `CrudRepository<Entity, String>` | Application interface for `save`, `findById`, `deleteById`, and CRUD operations |
| `@Secret` | Marks the aggregate root and defines the keyspace + KV mount |
| `@Id` | Marks the identifier field; Vault Repository uses **String IDs** |
| `VaultKeyValueTemplate` | `KeyValueOperations` for repositories, handling mapping and KV operations |
| `VaultTemplate` | Client executing Vault calls using a workload token |
| Vault KV | Stores values and enforces policies on API paths |

**The annotation only registers Spring infrastructure.** It does **not** enable the `secret/` KV engine, configure auth methods, issue Vault tokens, modify ACLs, create entries in Vault, or support arbitrary query methods.

## 3. Prerequisites

You need:

- JDK and Spring Boot compatible with the chosen Spring Vault version.
- `spring-vault-core` and Spring Data KeyValue dependencies, with versions managed by a compatible BOM.
- A `VaultTemplate` built from a Vault endpoint, TLS configuration, and `ClientAuthentication`.
- A KV v1 or v2 secrets engine at the expected mount; Vault Repository has supported KV v2 since Spring Vault 2.4 and detects mount versions at runtime.
- A Vault workload token authorized for the **data path** and, if using `count`, `findAll`, or prefix ID queries, the **metadata/list path** for KV v2.
- The package containing repository interfaces must lie within the scope scanned by `@EnableVaultRepositories`.

Example dependencies **when the project already uses a BOM for version management**:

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

`spring-data-keyvalue` brings in multiple Spring Data Commons components; do not omit it expecting `spring-vault-core` alone to provide the repository abstraction. If no BOM is used, declare **compatible versions** according to the Spring Vault/Spring Data guide for your target release; never combine the newest version of each library arbitrarily.

## 4. Domain Example: A Secret with a Clear ID

To avoid working with real data, use dummy credentials in this lesson. The domain is stored in KV mount `secret/` with keyspace `payment-credentials`:

~~~java
package com.example.payment.vault.domain;

import org.springframework.data.annotation.Id;
import org.springframework.vault.repository.mapping.Secret;

@Secret(value = "payment-credentials", backend = "secret")
public class PaymentCredential {

    @Id
    private String id;

    private String clientId;
    private String apiKey;

    protected PaymentCredential() {
        // Required for mapper.
    }

    public PaymentCredential(String id, String clientId, String apiKey) {
        this.id = id;
        this.clientId = clientId;
        this.apiKey = apiKey;
    }

    public String getId() {
        return id;
    }

    public String getClientId() {
        return clientId;
    }

    public String getApiKey() {
        return apiKey;
    }

    // Do not generate toString containing apiKey.
}
~~~

Notes:

- `@Secret` goes on the **domain class**, not on `@EnableVaultRepositories`. `value` is the **keyspace** and `backend` is the KV mount name.
- `@Id` comes from `org.springframework.data.annotation.Id`. Vault Repository IDs must be `String`; do not use JPA's `@Id` expecting the two systems to behave identically.
- An entity with ID `lab-01` is stored under the logical key **`payment-credentials/lab-01`** on mount **`secret/`**.
- The mapper handles JSON data; for complex domains, verify nested object serialization, `_class` metadata, and Java constructor compatibility.
- The example includes `apiKey` to illustrate a secret, but never log the whole entity or expose secret getters directly via public APIs.

## 5. Repository Interface: Declare Rather Than Writing CRUD Manually

~~~java
package com.example.payment.vault.repository;

import java.util.List;

import org.springframework.data.repository.CrudRepository;
import com.example.payment.vault.domain.PaymentCredential;

public interface PaymentCredentialRepository
        extends CrudRepository<PaymentCredential, String> {

    // Vault supports query predicates on the ID field.
    List<PaymentCredential> findByIdStartsWith(String prefix);
}
~~~

A repository interface **does not need `@Repository`** to be detected by Spring when `@EnableVaultRepositories` scans its package. Spring generates a proxy implementing `CrudRepository`; the application does not need to write `PaymentCredentialRepositoryImpl` for standard CRUD.

Do not infer from `findByIdStartsWith` that Vault provides a relational query engine. Supported query predicates revolve primarily around **ID**; searching by `apiKey` or arbitrary fields has no SQL-style index or query engine. Some queries must list IDs and then read the matching secrets, which incurs I/O and requires `list` permissions.

## 6. Enabling with `@EnableVaultRepositories`: Minimal Configuration

This is the core of the lesson. Place the annotation on a `@Configuration` class loaded into the Spring context:

~~~java
package com.example.payment.config;

import java.net.URI;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.repository.configuration.EnableVaultRepositories;

import com.example.payment.vault.repository.PaymentCredentialRepository;

@Configuration
@EnableVaultRepositories(
        basePackageClasses = PaymentCredentialRepository.class
)
public class VaultRepositoryConfiguration {

    @Bean("vaultTemplate")
    VaultTemplate vaultTemplate() {
        String address = required("VAULT_ADDR");
        String token = required("LAB_VAULT_TOKEN");

        return new VaultTemplate(
                VaultEndpoint.from(URI.create(address)),
                new TokenAuthentication(token)
        );
    }

    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(name + " is required");
        }
        return value;
    }
}
~~~

In this example:

1. `@Configuration` marks this class as a bean and configuration source for Spring.
2. `@EnableVaultRepositories` imports `VaultRepositoriesRegistrar` to register repositories in the scanned packages.
3. `basePackageClasses = PaymentCredentialRepository.class` **identifies the package containing the interface** in a type-safe manner, avoiding hardcoded package strings.
4. `@Bean("vaultTemplate")` supplies the default `VaultOperations` needed by the repository infrastructure. The bean name `vaultTemplate` matches the default `vaultTemplateRef` attribute.
5. Vault Repository infrastructure uses `VaultKeyValueTemplate`/`KeyValueOperations` to map `PaymentCredential` and call Vault through `VaultTemplate`.

**This is a lab-only configuration:** `LAB_VAULT_TOKEN` represents a short-lived operator-issued token, not a root token or real credential. In production, use workload authentication, proper session token renewal, trusted Vault TLS/CA settings, and application-scoped policies. If Spring Cloud Vault or `AbstractVaultConfiguration` already provides a `VaultTemplate` bean, **do not declare a duplicate bean with the same name**; reuse the managed bean instead.

### Why must this configuration be loaded into the context?

`@EnableVaultRepositories` must reside on a `@Configuration` class actually discovered or imported by Spring. A class outside `@SpringBootApplication` component scanning and not imported via `@Import` will have **no effect** even if annotated correctly.

For example, if `PaymentApplication` is in `com.example.payment` and `VaultRepositoryConfiguration` is in `com.example.payment.config`, Spring Boot usually picks it up automatically. If the configuration lives in a package outside component scan scope, import it explicitly:

~~~java
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Import;
import com.example.payment.config.VaultRepositoryConfiguration;

@SpringBootApplication
@Import(VaultRepositoryConfiguration.class)
public class PaymentApplication {
}
~~~

Do not register the configuration twice unnecessarily; having multiple `@EnableVaultRepositories` declarations scanning the same interfaces can cause bean definition conflicts.

## 7. Key Attributes of the Annotation

`@EnableVaultRepositories` is not just a single on/off switch. It also defines how repositories are scanned and which beans they use.

| Attribute | Default / Meaning | When to Use |
| --- | --- | --- |
| No package specified | Scans the package of the annotated class | Small projects where interfaces sit next to configuration |
| `value` | Alias for `basePackages` | Shorthand `@EnableVaultRepositories("com.example.payment.vault.repository")` |
| `basePackages` | String list of packages | Repositories live in a different package |
| `basePackageClasses` | Derives packages from classes/interfaces | Preferred for refactoring safety |
| `vaultTemplateRef` | `"vaultTemplate"` | Using a differently named `VaultOperations` bean |
| `keyValueTemplateRef` | `"vaultKeyValueTemplate"` | Using a custom/differently named `KeyValueOperations` bean |
| `repositoryImplementationPostfix` | `"Impl"` | Changing the suffix for custom fragment implementation classes |
| `considerNestedRepositories` | `false` | Needed only when repository interfaces are nested |
| `includeFilters`, `excludeFilters` | Filters for repository candidates | Narrowing scans when sharing packages with other repositories |
| `repositoryFactoryBeanClass` | `VaultRepositoryFactoryBean` | Advanced customization of repository factory infrastructure |

**Recommended option to prevent mis-scanning**:

~~~java
@EnableVaultRepositories(
    basePackageClasses = PaymentCredentialRepository.class
)
~~~

This scans **the package of the supplied class** and its subpackages, **not** just that single interface alone. If the package contains other repositories, they will be discovered as well.

Comparison:

~~~java
// String-based scan: easy to break if packages are renamed without updating the string.
@EnableVaultRepositories(
    basePackages = "com.example.payment.vault.repository"
)

// Marker/interface-based scan: compiler catches renames.
@EnableVaultRepositories(
    basePackageClasses = PaymentCredentialRepository.class
)

// Unconfigured: relies solely on the configuration class's package.
@EnableVaultRepositories
~~~

If you place configuration in `com.example.payment.config` while the repository sits in `com.example.payment.vault.repository`, the last option **will fail to find the repository**, because the annotation's default scan package is `com.example.payment.config`. Do not confuse this with Spring Boot's default component scan: they are **two separate configuration scopes to verify independently**.

### `vaultTemplateRef` vs. `keyValueTemplateRef`

`vaultTemplateRef` points to the bean implementing `VaultOperations`—the class **executing HTTP Vault calls** and managing authentication. `keyValueTemplateRef` points to the `KeyValueOperations` bean used for repository mapping. Do not pass a `VaultTemplate` bean name into `keyValueTemplateRef`: `VaultTemplate` and `VaultKeyValueTemplate` serve different roles despite similar names.

Example when the application already defines a `VaultOperations` bean named `paymentVaultTemplate`:

~~~java
@Configuration
@EnableVaultRepositories(
    basePackageClasses = PaymentCredentialRepository.class,
    vaultTemplateRef = "paymentVaultTemplate"
)
class PaymentVaultRepositoryConfig {
    // The paymentVaultTemplate bean is declared in another configuration.
}
~~~

If you customize `keyValueTemplateRef`, make sure **a matching `KeyValueOperations` bean actually exists** and is wired with the right Vault client and mapping context. Wrong bean names or types will fail repository initialization at startup.

## 8. How Is the Repository Used Once Enabled?

Once the Spring context starts up, you can **constructor-inject** `PaymentCredentialRepository` like any ordinary dependency:

~~~java
package com.example.payment.service;

import org.springframework.stereotype.Service;
import com.example.payment.vault.domain.PaymentCredential;
import com.example.payment.vault.repository.PaymentCredentialRepository;

@Service
public class PaymentCredentialService {

    private final PaymentCredentialRepository repository;

    public PaymentCredentialService(PaymentCredentialRepository repository) {
        this.repository = repository;
    }

    public boolean exists(String id) {
        return repository.findById(id).isPresent();
    }

    public PaymentCredential createTestOnly() {
        PaymentCredential credential = new PaymentCredential(
                "lab-01",
                "client-for-sandbox",
                "LAB_DUMMY_KEY_ONLY"
        );
        return repository.save(credential);
    }
}
~~~

`exists("lab-01")` returns a boolean to illustrate an ID check; domain data carrying `apiKey` stays in the backend and should **not** expose `PaymentCredential` directly over REST or in logs. `save(...)` performs an **immediate write operation** to Vault when invoked, unlike `ReactiveVaultTemplate`, which returns a cold publisher.

Never instantiate `PaymentCredentialRepository` with `new`: it is an **interface**. If Spring fails to create the proxy, dependency injection will fail fast at startup, catching misconfigured scanning right away.

## 9. Mapping Repository Paths to Vault KV v2

With the domain:

~~~java
@Secret(value = "payment-credentials", backend = "secret")
public class PaymentCredential {
    @Id String id;
}
~~~

and ID `lab-01`, the path mapping is:

| Layer | Example |
| --- | --- |
| Mount | `secret/` |
| Keyspace | `payment-credentials` |
| ID | `lab-01` |
| Logical key | `payment-credentials/lab-01` |
| Vault CLI | `vault kv get -mount=secret payment-credentials/lab-01` |
| KV v2 HTTP read | `GET /v1/secret/data/payment-credentials/lab-01` |
| KV v2 HTTP list keyspace | `LIST /v1/secret/metadata/payment-credentials` |

The Repository layer and KV adapter handle differences between KV v1 and KV v2; do not add `data/` into `@Secret(value=...)`. Accidentally adding `data/` to the keyspace causes reads/writes to target **a different logical path** than intended.

**Important ACL rule:** Spring Vault callers need tokens authorized on the **actual API path**. On KV v2, data read/write policies differ from metadata listing policies. You cannot write a plain `read` policy on `secret/payment-credentials/*` and expect it to authorize KV v2 API paths.

### Corresponding CRUD operations

| Repository Method | Typical KV Behavior | Permissions / Notes |
| --- | --- | --- |
| `save(entity)` | Writes JSON at key `keyspace/id` | `create` for new keys, `update` for existing values |
| `findById(id)` | Reads a single key's contents | `read` on `secret/data/...` |
| `existsById(id)` | Checks whether the key exists | May require read/path check permissions depending on implementation |
| `deleteById(id)` | Deletes secret/key per engine semantics | `delete` on `secret/data/...`; KV v2 defaults to soft delete |
| `count()`, `findAll()` | Lists IDs and may read secrets | `list` on `secret/metadata/keyspace`, plus `read` when contents are needed |
| `findByIdStartsWith(prefix)` | Lists IDs and filters by ID prefix | Not a SQL index; incurs list and fetch cost |

On KV v2, **`delete` does not mean permanently destroying all secret versions**. Spring Vault notes that repository delete operations use KV v2 `DELETE`, not `destroy`. Permanently removing versions or metadata requires a separate privileged workflow rather than treating `CrudRepository.delete(...)` as physical deletion.

### Role of `@Version` on KV v2

If an entity has a numeric field annotated with `@Version` (Spring Data), Spring Vault can use KV v2 **CAS** (compare-and-set) for optimistic locking. When two processes read the same version and both try to write, one receives `OptimisticLockingFailureException` instead of silently overwriting the other's update.

This is specific to KV v2 and should be tested against your library version. Adding `@Version` does not turn Vault Repository into a transactional database; multi-key operations do not become an ACID transaction.

## 10. Least-Privilege Policies for Each Test Mode

In a dev/test Vault using KV v2 mount `secret/`, if a demo needs `save`, `findById`, `deleteById`, and `findAll`, an operator can issue a policy scoped to the lab keyspace:

~~~hcl
# Test policy only; do not reuse directly in production.
path "secret/data/payment-credentials/*" {
  capabilities = ["create", "read", "update", "delete"]
}

path "secret/metadata/payment-credentials" {
  capabilities = ["list"]
}
~~~

For a real application that only reads a single ID, **narrow** the permissions:

~~~hcl
path "secret/data/payment-credentials/lab-01" {
  capabilities = ["read"]
}
~~~

A token with only `read` on a specific key cannot `save`, `delete`, or run `findAll`/count because it lacks `list`. Maintain separate policies for **test writers** and **production readers**, avoiding broad CRUD policies just "to make it work."

Spring Vault Repository uses an internal Vault endpoint to inspect KV mounts, typically involving `sys/internal/ui/mounts/...`. If the repository fails to initialize or every operation reports permission denied despite allowing the data path, inspect **mount discovery** permissions per Vault documentation and your actual policies. Do not hastily add wildcard `path "sys/*"` or use a root token; identify the exact endpoint required and your platform's security standards.

## 11. Lab: Enable the Repository and Test a Real Entity

The command examples use Bash against a **Vault dev server**. You need the Vault CLI, a Spring Boot application matching the Java snippets above, and properly configured packages. Never use real credentials.

### Step 1 — Start Vault dev and inspect KV v2

First terminal:

~~~bash
vault server -dev -dev-root-token-id=root
~~~

Second terminal:

~~~bash
export VAULT_ADDR="http://127.0.0.1:8200"
export VAULT_TOKEN="root"

vault status
vault secrets list -detailed
~~~

Vault dev normally comes with a KV v2 `secret/` mount by default. **Only if the mount does not exist yet**, create it with:

~~~bash
vault secrets enable -path=secret -version=2 kv
~~~

Do not run `vault secrets enable` over an existing mount. If `secret/` is KV v1 in another environment, API paths and ACL behavior change; this lab assumes KV v2.

### Step 2 — Create a test policy and issue a non-root token

~~~bash
vault policy write payment-repository-lab - <<'HCL'
path "secret/data/payment-credentials/*" {
  capabilities = ["create", "read", "update", "delete"]
}
path "secret/metadata/payment-credentials" {
  capabilities = ["list"]
}
HCL

LAB_TOKEN="$(vault token create \
  -policy=payment-repository-lab \
  -ttl=15m \
  -field=token)"
~~~

This token is scoped strictly to keys under the test keyspace. Verify capabilities:

~~~bash
VAULT_TOKEN="$LAB_TOKEN" vault token capabilities \
  secret/data/payment-credentials/lab-01

VAULT_TOKEN="$LAB_TOKEN" vault token capabilities \
  secret/metadata/payment-credentials
~~~

The first command typically returns `create, read, update, delete`; the second includes `list`. If the server enforces custom policies or separate Vault namespaces, outputs may vary; inspect the actual policies and mounts for your environment.

### Step 3 — Supply the token to the Spring Boot process

~~~bash
export VAULT_ADDR="http://127.0.0.1:8200"
export LAB_VAULT_TOKEN="$LAB_TOKEN"

# Start the Spring Boot application from your IDE or project runner.
# Verify that VaultRepositoryConfiguration is loaded into the Spring context.
~~~

**Do not** run the application with `VAULT_TOKEN=root` and treat that as proof that workload policies work. Because `VaultRepositoryConfiguration` reads `LAB_VAULT_TOKEN` separately, even if your CLI shell holds an admin token, the application must authenticate with the scoped lab token.

### Step 4 — Execute CRUD through the Spring bean

In a test or internal sandbox entrypoint:

~~~java
PaymentCredential created = repository.save(
        new PaymentCredential(
                "lab-01",
                "lab-client-id",
                "LAB_DUMMY_API_KEY"
        )
);

boolean found = repository.findById("lab-01").isPresent();
long total = repository.count();
repository.deleteById("lab-01");

// Use assertions rather than printing created or apiKey.
if (!found || total < 1) {
    throw new AssertionError("Vault repository CRUD failed");
}
~~~

Repository calls are **imperative**: `save` and `deleteById` perform I/O immediately when called. Unlike `ReactiveVaultTemplate`, they do not return `Mono`/`Flux` waiting for a subscriber.

**If the lab only verifies that the annotation is enabled without writing secrets**, inject the repository and assert the bean exists; skip `save` when write access is not granted.

### Step 5 — Cross-check with the Vault CLI

Before deleting, inspect the secret with:

~~~bash
VAULT_TOKEN="$LAB_TOKEN" vault kv get \
  -mount=secret payment-credentials/lab-01
~~~

Once the key is deleted on KV v2, `vault kv get` normally reports that the current version is deleted or missing. Older metadata/versions may still remain. Distinguish clearly:

- `findById("lab-01")` no longer returns the entity after deletion.
- `vault kv get` fails or reports no data for the current version.
- `vault kv metadata get` (with an authorized operator token) may still show un-destroyed metadata/versions.

**Never** permanently wipe metadata of a production key to "test cleanup" expecting `CrudRepository` to recover it.

### Step 6 — Clean up the lab environment

~~~bash
# Operator commands on the dev server after stopping the application.
vault token revoke "$LAB_TOKEN"

# Permanently delete all metadata of the test key on dev Vault.
vault kv metadata delete -mount=secret payment-credentials/lab-01

vault policy delete payment-repository-lab
~~~

`vault kv metadata delete` permanently erases every version of **that key**. Only run it in a dev/test Vault after verifying the exact mount and path.

## 12. Testing Activation and Authorization

Separate **tests verifying Spring created the proxy** from **tests verifying the repository reaches Vault**. A test asserting only bean presence catches package-scanning errors without proving tokens, ACLs, and KV paths work. A successful KV read/write test proves both sides are wired cleanly in the test environment.

### 12.1. Asserting the repository bean exists

With JUnit 5 and Spring Boot Test, once the lab Vault config is complete:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;

import com.example.payment.vault.repository.PaymentCredentialRepository;

@SpringBootTest
class VaultRepositoryRegistrationTest {

    @Autowired
    ApplicationContext context;

    @Test
    void createsVaultRepositoryProxy() {
        PaymentCredentialRepository repository =
                context.getBean(PaymentCredentialRepository.class);

        assertThat(repository).isNotNull();
        assertThat(context.getBeansOfType(
                PaymentCredentialRepository.class)).hasSize(1);
    }
}
~~~

This test only runs when **the ApplicationContext starts cleanly**; if the Vault config connects eagerly during bean creation, you need dev/test Vault running or a mocked adapter in unit tests. **Do not** assume `assertThat(repository).isNotNull()` proves data can be read from or written to Vault.

If the bean is missing, first verify that the interface's package is covered by `basePackageClasses`/`basePackages` and that the configuration class is imported into the context. Adding `@Component` to the interface is not a fix for an inactive `@EnableVaultRepositories`.

### 12.2. Testing read-allowed but write-denied policies

Create a read-only policy for a single key:

~~~bash
vault policy write payment-repo-reader - <<'HCL'
path "secret/data/payment-credentials/lab-01" {
  capabilities = ["read"]
}
HCL

READER_TOKEN="$(vault token create \
  -policy=payment-repo-reader \
  -ttl=5m \
  -field=token)"
~~~

If `lab-01` was deleted in the previous lab step, an operator must recreate the **dummy sandbox key** before testing the read-only token:

~~~bash
# Run with an operator token that has write permissions, not READER_TOKEN.
vault kv put -mount=secret payment-credentials/lab-01 \
  clientId="lab-reader-test" apiKey="LAB_ONLY"
~~~

Then execute these commands using `READER_TOKEN`:

~~~bash
# Read is permitted.
VAULT_TOKEN="$READER_TOKEN" vault kv get \
  -mount=secret payment-credentials/lab-01

# Write is denied because the policy lacks write capabilities.
VAULT_TOKEN="$READER_TOKEN" vault kv put \
  -mount=secret payment-credentials/lab-01 \
  clientId="should-not-write" apiKey="DENIED"
~~~

Expected result: `get` succeeds, while `put` is rejected by Vault (typically **HTTP 403**, CLI message `permission denied`). In Java integration tests, passing `READER_TOKEN` via `LAB_VAULT_TOKEN` allows `findById` on the existing key while `save` on the same ID fails due to ACL enforcement. Never collapse every error into "secret not found": 403 differs from 404 and from connectivity failures.

~~~bash
# Clean up read-only token/policy via operator in sandbox.
vault token revoke "$READER_TOKEN"
vault policy delete payment-repo-reader
~~~

### 12.3. Testing list permission separately from read

A token with `read` only on `secret/data/payment-credentials/lab-01` can run `findById("lab-01")` successfully, yet **is not automatically permitted** to run `findAll()` or `count()`: enumerating a keyspace requires listing IDs. On KV v2, `list` is evaluated on `secret/metadata/payment-credentials`, not `secret/data/.../*`.

This enables clean internal API design: workloads that know pre-assigned IDs only need read access to those exact keys, while only administrative components that genuinely need full enumeration receive `list`. Tests should separate both expectations to avoid accidentally over-provisioning permissions when `findAll()` fails.

## 13. Diagnosing Common Configuration Errors

| Symptom | Possible Cause | How to Check / Fix |
| --- | --- | --- |
| `NoSuchBeanDefinitionException` for repository | Missing `@EnableVaultRepositories`, configuration not loaded, or wrong scan package | Check `@Configuration`, `@Import`, `basePackageClasses` |
| `vaultTemplate` not found | Missing `VaultOperations` bean or mismatched bean name | Check `vaultTemplateRef` and actual bean names |
| `KeyValueOperations` / template bean error | Missing Spring Data KeyValue or wrong `keyValueTemplateRef` | Check dependencies, `VaultKeyValueTemplate`, bean name |
| Duplicate repository bean / initialized twice | Multiple configs scanning the same interface, or overlapping Spring Data modules | Scope packages tightly and register once |
| `@Secret` maps to wrong path | Wrong keyspace/mount or `data/` mistakenly placed in keyspace | Compare `@Secret(value, backend)` against logical key and Vault CLI |
| `save` or `findById` receives 403 | Expired token or missing `create`/`update`/`read` | Test workload token capabilities on `secret/data/...` |
| `count()` / `findAll()` receives 403 | Missing `list` on KV v2 metadata | Check `secret/metadata/payment-credentials` |
| KV mount discovery failure | Mount missing or `sys/internal/ui/mounts` inaccessible | Check mount, auth, and permissions per Vault docs |
| `findById` cannot see recently deleted key | KV v2 soft-deleted current version | Inspect metadata/versions with an authorized operator token |
| Query by `apiKey` field unavailable | Vault Repository only supports predicates on ID | Design IDs/keyspaces appropriately; do not treat Vault as a search DB |
| `save` overwrites unexpected fields | Entity does not map all existing data | Ensure model maps all fields; consider `@Version` and CAS |
| Slow connection / expired TTL | Network issue, sealed Vault, expired session token or auth role | Diagnose layer by layer; never fall back to root token |

### Configuring multiple Spring Data modules

If the application also uses JPA, MongoDB, or another repository module, prevent different scanners from claiming the same repository interface. Keep Vault repositories under `com.example.payment.vault.repository` and point other module scanners to separate packages.

Specifically, keep `PaymentCredentialRepository` in a Vault-dedicated package with domain classes annotated with `@Secret` so Vault infrastructure claims them cleanly. Never treat `@EnableVaultRepositories` as a replacement for `@EnableJpaRepositories` or other module scanners.

## 14. Design and Security Boundaries

### Vault Repository is not a relational database

- No joins, multi-key transactions, or SQL queries over arbitrary fields.
- Derived query predicates primarily work on the **identifier**.
- Paging/sorting may require listing and processing or fetching multiple secrets, increasing I/O and requiring `list` access.
- Data stored in Vault KV fits **configurations/secrets with clear IDs**, not large volatile business datasets like orders or transaction logs.
- Entity mapping may store `_class` metadata and all mapped fields. Never write unnecessary sensitive data and never log entities.

### Vault Repository does not manage every lifecycle

Repositories use the **Vault token** supplied by the Spring Vault client/session. Creating a proxy does not perform workload login, renew tokens, or enforce policies automatically. For static KV entries, calling `save` does not create a dynamic secret lease like database credentials. If the application also uses dynamic secrets or PKI, lease management and credential rotation remain **a separate responsibility**, such as via `SecretLeaseContainer` or dedicated components.

Do not use repositories in place of Transit/PKI APIs: Transit requires `transit/encrypt/...` capabilities and PKI uses dedicated certificate issuance/revocation endpoints; `@EnableVaultRepositories` only activates **KV-oriented repositories**.

### Least privilege and monitoring

- Grant each workload only the `read/create/update/delete/list` capabilities it needs per mount/keyspace.
- Protect Vault tokens, AppRole SecretIDs, JWT/Kubernetes credentials, TLS truststores, and the secret values themselves.
- Never let an HTTP controller return `PaymentCredential` containing `apiKey` directly; use secret-free DTOs or boolean status flags where appropriate.
- Never print `repository.findAll()`, `VaultResponse`, object mappers, or raw exceptions carrying secrets into logs.
- Record error metrics by layer (Vault auth, ACL, KV path, mount discovery), request latency, and `list` call counts; keep sensitive values out of metric labels.
- For concurrent writes, consider `@Version`/CAS on KV v2; do not promise multi-key transactions.

## 15. Quick Scenario Checks

**Scenario A — Repository interface exists, yet Spring reports no bean found.** You wrote `com.example.payment.vault.repository.PaymentCredentialRepository` while `@EnableVaultRepositories` sits in `com.example.payment.config` without `basePackages`. Fix: set `basePackageClasses=PaymentCredentialRepository.class` or the explicit package, and ensure Spring loads the `@Configuration` class.

**Scenario B — Bean is created, yet reading a key returns 403.** The annotation already did its job **registering the proxy**. The failure lies in the Vault call: verify the workload token, mount, API path `secret/data/payment-credentials/lab-01`, and `read` capability instead of repeatedly tweaking `@EnableVaultRepositories`.

**Scenario C — `findById` works, `count` fails with 403.** Repository scanning is not "half working": the two operations require different permissions. `findById` reads data, whereas `count` may need `list` on metadata. Only grant `list` if the application genuinely needs to enumerate the keyspace.

**Scenario D — `deleteById` succeeds, yet operators still see old versions.** On KV v2, repository deletion uses KV delete rather than permanent destroy. This is normal versioning behavior and must be accounted for in data-deletion procedures and compliance reviews.

**Scenario E — Need to search by `apiKey` across millions of entities.** Vault Repository has no query engine to index arbitrary fields. Use an appropriate database or search index for querying; Vault can still hold the secrets accessed by ID.

**Scenario F — Application uses Spring Cloud Vault and also defines a new `VaultTemplate`.** This can create two beans/sessions or mismatched Vault endpoints, tokens, namespaces, and lifecycles. Identify the existing bean source and specify `vaultTemplateRef` only if multiple Vault clients are truly intentional.

## 16. Self-Assessment Questions

1. What parts of Spring does `@EnableVaultRepositories` activate? Does it create KV mounts or issue Vault tokens?
2. Why is `basePackageClasses` generally safer than `basePackages` when refactoring Java packages?
3. What logical key does `@Secret(value="payment-credentials", backend="secret")` combined with ID `lab-01` produce?
4. Which two bean types do `vaultTemplateRef` and `keyValueTemplateRef` point to?
5. Why can `findById("lab-01")` succeed while `findAll()` is rejected by Vault?
6. When working with KV v2, why do data ACLs use `secret/data/...` while listing requires `secret/metadata/...`?
7. Does deleting via `CrudRepository.deleteById` on KV v2 guarantee all versions are destroyed?
8. Can you write `findByApiKey(...)` and expect Vault to query like SQL?
9. When an application uses KV v2 with concurrent updates, what issue does `@Version` help prevent?
10. Why should an entity containing `apiKey` never be returned directly from a `@RestController` as JSON?

**Short answer hints:** (1) Scans and creates repository proxies; does not configure the Vault server. (2) Type-safe during refactors. (3) `payment-credentials/lab-01`. (4) `VaultOperations` and `KeyValueOperations`. (5) `read` differs from `list`. (6) KV v2 separates data and metadata API paths. (7) No. (8) No; query predicates center on ID. (9) Optimistic locking/CAS conflicts. (10) Risk of leaking secrets.

## 17. Completion Checklist

An `@EnableVaultRepositories` setup is **technically complete** when:

- [ ] Compatible Spring Vault Core and Spring Data KeyValue dependencies are present.
- [ ] A `VaultTemplate` or `VaultOperations` bean is configured with the environment's endpoint/auth/CA.
- [ ] `@EnableVaultRepositories` is placed on a configuration loaded into the Spring context.
- [ ] Package scanning targets the exact repository interfaces without overlapping other modules.
- [ ] Domain entities declare `@Secret`, a `String` ID, and models that do not expose secrets.
- [ ] You understand how `backend` and `value` define the mount and keyspace separately.
- [ ] The KV v2 mount exists and the workload token is authorized on the exact paths.
- [ ] Repository bean injects cleanly and CRUD/tests run with dummy sandbox data.
- [ ] At least one **permitted** operation and one **denied** operation are tested under a least-privilege policy.
- [ ] You understand `findAll/count` may require `list`, and `delete` is not `destroy`.
- [ ] Passwords/tokens are never logged and secret entities are never returned in public responses.
- [ ] KV repository responsibilities are kept separate from token/lease management, Transit, and PKI.

### References

- [Spring Vault — Vault Repositories](https://docs.spring.io/spring-vault/reference/vault/vault-repositories.html).
- [Spring Vault — EnableVaultRepositories API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/configuration/EnableVaultRepositories.html).
- [Spring Vault — Secret annotation API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/mapping/Secret.html).
- [Spring Vault — VaultKeyValueTemplate API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/core/VaultKeyValueTemplate.html).
- [Spring Vault — VaultRepositoryFactoryBean API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/repository/support/VaultRepositoryFactoryBean.html).
- [Spring Data — Repositories](https://docs.spring.io/spring-data/commons/reference/repositories.html).
- [HashiCorp Vault — KV secrets engine](https://developer.hashicorp.com/vault/docs/secrets/kv).
- [HashiCorp Vault — KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2).

**Conclusion:** `@EnableVaultRepositories` bridges Spring Data repository interfaces and the Vault KV engine. Configuring the right package scan, `VaultTemplate`, `@Secret`/`@Id` mapping, and exact Vault ACLs enables Java applications to perform CRUD through interfaces. This capability **does not replace** workload identity verification, secret protection, or token/lease lifecycle management.
