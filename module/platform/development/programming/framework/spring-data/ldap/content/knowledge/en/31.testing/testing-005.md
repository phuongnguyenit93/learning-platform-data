# Dynamic Connection Configuration for Spring Boot Tests with Spring Data LDAP

## 1. Problem: The LDAP Address Changes After the Test Environment Starts

In a **Spring Data LDAP** application, repositories and `LdapTemplate` access the directory through a `ContextSource` managed by Spring LDAP/JNDI. The directory stores entries by **Distinguished Name (DN)**, `objectClass`, and schema; queries require the proper base DN, LDAP filter, bind permissions, and server address.

When running integration tests, the LDAP server may be spun up dynamically at test time:

- **Embedded LDAP** runs inside the test process with an automatically assigned port.
- **LDAP container** runs via Testcontainers, using port 389/636 *inside the container* while the **external host and port vary** by runner machine or CI job.
- **Job-dedicated directory** provisioned by test infrastructure provides its URL and bind credentials once created.

If you hardcode `spring.ldap.urls=ldap://localhost:389` in `application-test.yml`, tests may pass on a laptop yet fail in CI because the host port is not 389, the Docker daemon runs on another host, or the server is not ready yet. Worse, mixing test config with production profiles can send `save`/`delete` operations to the wrong directory.

**Dynamic connection configuration** is the technique of passing LDAP details *discovered once the test environment starts* into Spring properties **before the `ApplicationContext` initializes connection beans**.

Lesson objectives:

1. Distinguish static and dynamic Spring Boot test configuration.
2. Apply `@DynamicPropertySource` with `DynamicPropertyRegistry` to inject the URL, base DN, bind DN, and password of an LDAP Testcontainer.
3. Verify `ContextSource`/`LdapTemplate` actually points to the test directory with a smoke test.
4. Contrast the container model with Spring Boot embedded LDAP.
5. Handle lifecycle, `ApplicationContext` caching, permissions, TLS, fixture data, and common errors.

> **Safety principle:** Tests must target a dedicated directory that can be wiped or recreated; never test CRUD using production LDAP connection settings.

## 2. Four Properties Defining the Client-Side LDAP Connection

In a Spring Boot project using Spring LDAP auto-configuration:

| Property | Illustrative value | Role |
| --- | --- | --- |
| `spring.ldap.urls` | `ldap://127.0.0.1:49173` | One or more LDAP server endpoints |
| `spring.ldap.base` | `dc=example,dc=org` | Base DN used by the client when resolving relative DNs |
| `spring.ldap.username` | `cn=admin,dc=example,dc=org` | Bind DN / connection account |
| `spring.ldap.password` | Test environment secret | Credential for the bind identity |

Keep these separate:

- **Endpoint** specifies network connectivity: host, port, and `ldap://`/`ldaps://`.
- **Server naming context** (e.g., `dc=example,dc=org`) must **already exist on the server**. `spring.ldap.base` does not create entries or suffixes.
- **Client base DN** determines the meaning of `ldapTemplate.search("ou=people", ...)` and DN `uid=alice,ou=people` when `ContextSource` has base `dc=example,dc=org`.
- **Bind identity** may authenticate successfully yet still lack search/read/modify permissions depending on ACLs.

Example test server data tree:

~~~text
dc=example,dc=org
├── ou=people
│   └── uid=alice
│       ├── objectClass: inetOrgPerson
│       ├── uid: alice
│       ├── cn: Alice Nguyen
│       └── sn: Nguyen
└── ou=groups
    └── cn=reviewers
~~~

Each property must take effect **before `LdapContextSource` or repository beans consume it**. Changing property values after beans are instantiated does not automatically update open connections/pools.

## 3. Why Does `@DynamicPropertySource` Fit Testcontainers?

`@DynamicPropertySource` belongs to the **Spring TestContext Framework**. It marks a **`static`** method taking a `DynamicPropertyRegistry` parameter. This method registers `Supplier` instances supplying properties to the test `ApplicationContext`'s `Environment`.

~~~java
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@DynamicPropertySource
static void registerProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.ldap.urls", () -> "ldap://localhost:1389");
}
~~~

The value here merely illustrates syntax. With Testcontainers, the `Supplier` **reads the host and mapped port from the running container**, never a fixed port number.

Key characteristics to remember:

- `@DynamicPropertySource` is processed by Spring TestContext **before creating beans that depend on the properties**.
- Suppliers are typically evaluated when properties are **resolved**, rather than "run once to statically copy variables" at test compile time.
- Properties registered via `@DynamicPropertySource` have **high precedence** in TestContext, overriding many properties from `@TestPropertySource`, environment variables, and config files. If a value "won't change" despite editing YAML, check for a dynamic override.
- Declare it on the test class or a shared base test class; do not treat it as an arbitrary setter invoked inside each `@Test` method.
- `DynamicPropertyRegistry.add(...)` accepts a supplier; **do not** use it as a way to switch connections on already-initialized beans after tests start.

### Initialization Flow

~~~mermaid
sequenceDiagram
    participant JUnit as JUnit 5 / Testcontainers
    participant Container as LDAP container
    participant Spring as Spring TestContext
    participant Props as DynamicPropertyRegistry
    participant App as LdapContextSource / LdapTemplate
    JUnit->>Container: Start LDAP container
    Container-->>JUnit: Host + mapped port
    Spring->>Props: @DynamicPropertySource register suppliers
    Spring->>Props: Resolve spring.ldap.urls/credentials
    Props-->>Spring: Values from running container
    Spring->>App: Create ContextSource and repository beans
    App->>Container: Bind + Search/Lookup
    Container-->>App: LDAP response
    App-->>JUnit: Test assertions
~~~

This is a logical sequence diagram, not a guarantee of identical callback ordering across every framework version. The invariant is that **the container must be ready by the time the supplier is evaluated**, and properties must be registered before Spring builds connections.

## 4. Dependencies for LDAP Container Integration Tests

Gradle Kotlin DSL example, assuming Spring Boot and Java 17+:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:testcontainers")
    testImplementation("org.testcontainers:junit-jupiter")
}
~~~

These dependencies play distinct roles:

- `spring-boot-starter-data-ldap`: Spring LDAP, Spring Data LDAP, and compatible auto-configuration.
- `spring-boot-starter-test`: Spring TestContext, JUnit Jupiter, AssertJ.
- `testcontainers`: Java API for creating and managing test containers.
- Testcontainers `junit-jupiter`: integrates `@Testcontainers`/`@Container` with the JUnit 5 lifecycle.

To avoid dependency conflicts, manage Spring Boot, Spring Data LDAP, and Testcontainers versions through your project's compatible BOM/dependency management. Verify dependency names and APIs against the **actual versions in use**, rather than copying arbitrary versions from older articles.

Never package Testcontainers or test servers into production application artifacts. If pulling LDAP images from external registries, pin **approved tags/digests** and follow your organization's image vulnerability scanning policy.

## 5. Complete Example: `GenericContainer` + `@DynamicPropertySource`

### 5.1. Starting the LDAP Server with Dynamic Host/Port

This example uses `osixia/openldap:1.5.0` to illustrate the Testcontainers API. That image belongs to an older line, so in real projects verify maintenance status and substitute an **organization-approved OpenLDAP image** with its corresponding bootstrap settings.

Assumptions specific to this illustrative image:

- `LDAP_DOMAIN=example.org` creates base `dc=example,dc=org`.
- Illustrative admin bind: `cn=admin,dc=example,dc=org`.
- Internal LDAP port is `389`.
- `LDAP_TLS=false` is **strictly for an isolated test network** to focus on URL injection mechanics. Never copy this plaintext setup into production.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import java.time.Duration;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@Testcontainers
@ActiveProfiles("ldap-container")
class DynamicLdapConnectionIT {

    private static final int LDAP_PORT = 389;

    // Throwaway container credential only.
    private static final String TEST_PASSWORD = "test-password-only";

    @Container
    static final GenericContainer<?> LDAP =
        new GenericContainer<>(
            DockerImageName.parse("osixia/openldap:1.5.0")
        )
        .withEnv("LDAP_ORGANISATION", "Example Test")
        .withEnv("LDAP_DOMAIN", "example.org")
        .withEnv("LDAP_ADMIN_PASSWORD", TEST_PASSWORD)
        .withEnv("LDAP_TLS", "false")
        .withExposedPorts(LDAP_PORT)
        .waitingFor(
            Wait.forListeningPort()
                .withStartupTimeout(Duration.ofMinutes(2))
        );

    @DynamicPropertySource
    static void ldapProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.ldap.urls",
            () -> "ldap://" + LDAP.getHost()
                + ":" + LDAP.getMappedPort(LDAP_PORT)
        );
        registry.add(
            "spring.ldap.base",
            () -> "dc=example,dc=org"
        );
        registry.add(
            "spring.ldap.username",
            () -> "cn=admin,dc=example,dc=org"
        );
        registry.add(
            "spring.ldap.password",
            () -> TEST_PASSWORD
        );
    }

    @Autowired
    LdapTemplate ldapTemplate;

    @Test
    void readsRootEntryThroughDynamicConnection() {
        String rootDc = ldapTemplate.lookup(
            "",
            new String[] {"dc"},
            attrs -> String.valueOf(attrs.get("dc").get())
        );

        assertThat(rootDc).isEqualTo("example");
    }

    @Test
    void usesMappedPortNotContainerPort() {
        assertThat(LDAP.getMappedPort(LDAP_PORT)).isPositive();
        assertThat(LDAP.getHost()).isNotBlank();
    }
}
~~~

The test reads the `dc` attribute of the **root entry** via `LdapTemplate`; it does not merely check that a port is open. With `spring.ldap.base=dc=example,dc=org`, looking up the empty DN `""` targets the base entry itself under `ContextSource` conventions.

**Dynamic connection details explained:**

1. `withExposedPorts(389)` declares the port **inside** the container; Testcontainers assigns the host port dynamically.
2. `LDAP.getHost()` returns the hostname the test JVM must reach. Never assume CI is always `localhost`.
3. `LDAP.getMappedPort(389)` retrieves the corresponding **host** port. Never hardcode `389` or a fixed host port.
4. `@DynamicPropertySource` supplies dynamic values to Spring Boot when initializing the LDAP connection.
5. `@Container static` typically lives for **one container per test class** under the JUnit extension, rather than a new container per test method.
6. The final lookup proves that URL, base DN, bind DN, password, network path, and a basic LDAP operation work together.

**Readiness note:** `Wait.forListeningPort()` only confirms the listener is accepting connections; schema/entry bootstrap may not be done yet. If an image takes time importing LDIF or setting up accounts, add an image-appropriate wait strategy and a **bounded-retry** bind/lookup check to distinguish unready servers from configuration errors.

### 5.2. Why Not Call `LDAP.start()` Inside `@DynamicPropertySource`?

In the example, `@Container` and `@Testcontainers` let the JUnit extension manage start/stop. Putting `LDAP.start()` arbitrarily inside a supplier triggers side effects during Spring property resolution, making lifecycle and failure reproduction hard to control.

If you manually manage container startup via `static { LDAP.start(); }`, design explicit cleanup, lifecycle, and context caching behavior; **do not mix two lifecycle mechanisms simultaneously** without understanding the consequences.

Likewise, never start a container inside every `registry.add` callback: the URL and port could end up belonging to a different container than the one tests query.

### 5.3. When Testing with a Repository

Suppose the project defines an entity:

~~~java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class PersonEntry {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    public PersonEntry() {}

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }

    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }

    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) {
        this.commonName = commonName;
    }

    public String getSurname() { return surname; }
    public void setSurname(String surname) {
        this.surname = surname;
    }
}
~~~

Repository:

~~~java
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
}
~~~

A test might call:

~~~java
import javax.naming.ldap.LdapName;

var alice = repository.findById(
    new LdapName("uid=alice,ou=people")
);
assertThat(alice).isPresent();
~~~

This is a **snippet used inside a test method** with `repository` injected as a `PersonRepository` bean. It **only passes when** a fixture has already created `ou=people` and Alice in the container, and the class/repository fall within component scanning. An OpenLDAP image bootstrapped solely with `LDAP_DOMAIN` **does not contain Alice by default**. Do not include this assertion in a minimal smoke test before data is seeded.

## 6. Seeding Test Data Once the Connection Works

### 6.1. LDIF Sample for Child Entries

Assuming the OpenLDAP image already created `dc=example,dc=org`, an LDIF file only needs to create the **OU and child entries**:

~~~ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
~~~

Do not re-import root `dc=example,dc=org` if the image already created it, as the server typically returns `entryAlreadyExists`.

You can choose one of these mechanisms:

- Copy LDIF into the **bootstrap path documented by the image** before container startup.
- Invoke `ldapadd` on the container once ready, using test-only DN/password.
- Seed via `LdapTemplate.bind(...)` or an equivalent API in an explicit setup step.

**Never assume every LDAP image uses the same bootstrap directory.** Switching from OpenLDAP to LLDAP or another server changes paths, environment variables, and schemas.

### 6.2. A Small Round-Trip Check with `LdapTemplate`

If you want to verify the app can create/read/delete entries in a **throwaway** test directory, you can use `LdapTemplate` directly. The example below creates a **dedicated test OU** with a random name, then cleans up in `finally`:

~~~java
import java.util.UUID;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

@Test
void createsAndReadsAnEntryInThrowawayDirectory() {
    String suffix = UUID.randomUUID().toString().replace("-", "");
    String rdn = "ou=it-" + suffix;

    BasicAttributes attributes = new BasicAttributes(true);
    BasicAttribute objectClass = new BasicAttribute("objectClass");
    objectClass.add("top");
    objectClass.add("organizationalUnit");
    attributes.put(objectClass);
    attributes.put("ou", "it-" + suffix);

    // Use a test LDAP account with add and delete permissions.
    ldapTemplate.bind(rdn, null, attributes);

    try {
        String ou = ldapTemplate.lookup(
            rdn,
            new String[] {"ou"},
            attrs -> String.valueOf(attrs.get("ou").get())
        );
        assertThat(ou).isEqualTo("it-" + suffix);
    } finally {
        ldapTemplate.unbind(rdn);
    }
}
~~~

This snippet belongs **inside a test class with an injected `ldapTemplate` field**. It verifies that `ContextSource` targets the right directory and write operations work. Only run this in an environment **where deleting test entries is permitted**, never against a shared directory. Inspect server state after cleanup if a test fails midway; even a `finally` block can hit a network error during cleanup.

Do not abuse `@Transactional` to assume all LDAP CRUD rolls back automatically like a relational database. LDAP operations across multiple entries do not share multi-entry transaction guarantees unless the server and transaction mechanism support them.

## 7. Embedded LDAP: When Is `@DynamicPropertySource` Unnecessary?

Spring Boot supports an **embedded UnboundID LDAP server** for testing when the dependency and `spring.ldap.embedded.*` properties are properly configured. With this approach, Spring Boot automatically sets the URL/port for the internal `ContextSource`; **you normally do not inject the mapped port manually** via `@DynamicPropertySource` as you do with Testcontainers.

Example test dependency:

~~~kotlin
dependencies {
    testImplementation("com.unboundid:unboundid-ldapsdk")
}
~~~

Example `application-ldap-embedded.yml`:

~~~yaml
spring:
  ldap:
    base: "dc=example,dc=org"
    embedded:
      base-dn: "dc=example,dc=org"
      ldif: "classpath:ldap/test-users.ldif"
      validation:
        enabled: true
~~~

Keep these distinct:

| Property | Which side uses it? |
| --- | --- |
| `spring.ldap.embedded.base-dn` | Defines the embedded server's base/naming context |
| `spring.ldap.base` | Client base DN connecting to the embedded server |
| `spring.ldap.embedded.ldif` | LDIF used to seed test data |
| `spring.ldap.embedded.port` | Fixes the embedded server port if required; otherwise let the framework choose |
| `spring.ldap.urls` | LDAP URL for external clients; in embedded tests avoid overriding the Boot-configured URL |

If you maintain both an `ldap-embedded` profile and an `ldap-container` profile, **do not enable both simultaneously** in one test without understanding auto-configuration mechanics. For instance, a leftover `spring.ldap.embedded.base-dn` from another config can cause Boot to launch an embedded server and route the app to the wrong endpoint even though `@DynamicPropertySource` registered a URL.

One benefit of embedded LDAP is fast testing of DN mapping, schemas, and filters without Docker. However, an embedded directory **does not verify** all TLS, ACL, or control behaviors of a production LDAP server; those require an equivalent environment.

## 8. Property Precedence and Avoiding Unwanted Overrides

In Spring Boot tests, properties can come from several sources:

- `application.yml` and profile files such as `application-ldap-container.yml`.
- Environment variables, JVM system properties, and command-line arguments.
- `@TestPropertySource`, `@SpringBootTest(properties=...)`.
- `@DynamicPropertySource` / dynamic property registration supported by Spring Test.

For LDAP container tests, you should:

1. Keep **dynamic properties** (`spring.ldap.urls`, and provisioned credentials if any) in **one single place**.
2. Keep **test-static properties** (`base DN`, container-independent timeouts) in a profile or consistently in the dynamic registry.
3. Prevent test profiles from inheriting production LDAP values without guardrails.
4. Watch for dynamic property overrides: `@DynamicPropertySource` has high precedence, so editing YAML afterward may appear to have no effect.
5. If multiple `ContextSource` instances or custom beans exist, verify the beans actually read `spring.ldap.*` rather than custom properties.

Example profile:

~~~yaml
# application-ldap-container.yml:
spring:
  ldap:
    base: "dc=example,dc=org"
# urls/username/password are supplied by @DynamicPropertySource.
~~~

Do not put a dummy `spring.ldap.urls=ldap://localhost:389` in the profile if tests always use the dynamic registry. Dummy config sometimes masks cases where `@DynamicPropertySource` was never discovered.

### Do Not Confuse `@DynamicPropertySource` with `System.setProperty`

~~~java
// Do not use this pattern to configure test containers.
System.setProperty("spring.ldap.urls", dynamicUrl);
~~~

System properties are **JVM-process-global state**. If multiple tests run in parallel or a context was already cached, they can read the wrong value or affect other tests. `@DynamicPropertySource` binds properties to **that test's Spring TestContext**, making isolation far cleaner.

### Can `@ServiceConnection` Replace It?

Spring Boot provides `@ServiceConnection` for **service/container types with built-in `ConnectionDetails` integration**. However, **do not assume** an arbitrary LDAP `GenericContainer` is recognized by Spring Boot to generate LDAP connection details automatically. Verify the actual module, version, and factory support.

With an arbitrary LDAP image, `@DynamicPropertySource` remains the clearest declaration: explicitly stating the **URL, base DN, bind identity, and password** the application expects.

## 9. Test Lifecycle and `ApplicationContext` Caching

### 9.1. `static` Containers and Test Contexts

A `static` `@Container` normally starts before test methods and stops after the test class. Spring TestContext may **cache `ApplicationContext`** to reuse across test classes with matching configurations.

These two lifecycles **are not identical**:

~~~text
Class A
  LDAP container A -> hostPort 49173
  Spring ApplicationContext -> ContextSource connects to port 49173

Class B
  LDAP container B -> hostPort 49184
  If ApplicationContext from A is reused improperly:
  ContextSource may still target port 49173 (container A already stopped).
~~~

Therefore, if multiple test classes declare separate static containers while Spring treats their context configuration as identical, intermittent errors appear: the first class passes, while the next hits `Connection refused` or reads the wrong directory.

How to handle this:

- **Share one container across the lifecycle of a test group with matching config**, provided you have a reliable seed/reset strategy and lifecycle setup.
- **Isolate contexts cleanly** between test groups targeting different endpoints.
- Use `@DirtiesContext` when a test context must be evicted from the cache and rebuilt with fresh properties. Because this incurs restart cost, avoid adding it habitually to every test.
- Do not place per-class container-dependent dynamic values in an inherited base class if Spring can cache the context across subclasses while the underlying container changes.

Spring TestContext documentation specifically warns that `@DynamicPropertySource` inherited from a base class whose **dynamic values vary across subclasses** may require `@DirtiesContext` so each subclass gets the proper configuration.

### 9.2. `@DynamicPropertySource` Is Not a Tool to Switch URLs Between Tests

If you want one test method to hit server A and another to hit server B by mutating a global variable mid-run, active beans may retain old connections. An `LdapContextSource` is normally initialized with resolved properties; re-reading a supplier later does not reconfigure the bean.

The solution is two **independent `ApplicationContext`s** or two explicitly declared/configured `ContextSource` beans when the domain genuinely needs two directories. Never mutate the `urls` field of a bean concurrently used by repositories.

### 9.3. Parallel Execution

When CI runs multiple JVMs or test classes in parallel:

- Host ports must be **dynamic** (managed by Testcontainers).
- Test fixtures/DNs must be **isolated** or reset.
- Containers need a **clear lifecycle**, avoiding uncontrolled reuse.
- Properties must never be written at global JVM level to avoid cross-test interference.
- If classes write to the same directory, enforce namespace/OU partitioning and synchronization, or disable parallelism for that test group.

## 10. Security When Running LDAP Tests

Testcontainers examples use `ldap://` and dummy passwords to highlight dynamic wiring. **That is not a production configuration.**

For LDAPS/StartTLS tests, also configure:

- An LDAP server supporting TLS with a certificate SAN matching the hostname the client connects to.
- A JVM trusting a **verified test CA**; never use a "trust-all" `TrustManager`.
- When using `ldaps://`, the mapped port must point to the image's **actual LDAPS port** (usually 636), not 389.
- When using StartTLS, ensure StartTLS is negotiated before binding; `ldap://` does not upgrade to TLS automatically.
- Load secrets from the test environment's secret store if they are real credentials for a shared test directory. **Never commit production passwords.**

When using self-signed certificates in test environments, create a dedicated test CA and issue server certificates with matching SANs. Never disable hostname verification simply because Testcontainers assigns a dynamic host; design certificates or endpoints appropriately.

An LDAP account used for **read** tests should lack delete rights; if tests need CRUD, grant rights only on an **isolated test branch**. Never run `deleteAll()` from a repository against a shared directory.

## 11. Diagnosing Dynamic Connection Errors

| Symptom | Common cause | How to check/fix |
| --- | --- | --- |
| `Connection refused` on `localhost:389` | Hardcoded URL instead of mapped port | Check `spring.ldap.urls`, dynamic registry, and `getMappedPort(389)` |
| `Connection refused` on old mapped port | Container stopped while cached Spring context kept old connection | Review container lifecycle, `@DirtiesContext`, or shared container setup |
| DNS/host error in CI | Assuming `localhost` instead of the host returned by Testcontainers | Use `container.getHost()` |
| Container port open yet bind fails | Bootstrap unfinished, wrong credentials, server not ready | Add LDAP-level readiness check and inspect startup logs |
| `Invalid credentials` (LDAP code 49) | Wrong admin DN/password or account not yet created | Compare image env vars and `spring.ldap.username/password`; never substitute production admin |
| `noSuchObject` | Wrong `spring.ldap.base`, missing root/OU, or wrong relative DN | Inspect naming context and compare relative DNs |
| Reading data from an unexpected environment | Test profile inactive or custom `ContextSource` ignores dynamic properties | Verify active profile and injected bean |
| Edited YAML yet URL stayed unchanged | `@DynamicPropertySource` takes higher precedence | Inspect registered dynamic properties |
| Root read succeeds yet `findById` is empty | User fixture not seeded or `@Entry`/DN mismatch | Separate connection smoke check from data tests |
| LDAP schema error on entry creation | Missing `objectClass`, `cn`, `sn`, or parent OU | Use valid LDIF/schema and create parents before children |
| TLS/PKIX error | Wrong truststore, CA chain, SAN, or port/protocol | Inspect certificate and JVM truststore |
| Passes on embedded yet fails on container | Different schema/ACL/vendor controls | Test toward the same target and record server differences |

### Ordered Debugging Strategy

1. Confirm the container actually started and `getMappedPort(...)` returns a valid port.
2. Confirm active profiles; ensure no embedded profile is unintentionally enabled.
3. Inspect the `LdapContextSource` bean URL from the dynamic registry (log only test URL and metadata, never passwords).
4. Try a root lookup using `LdapTemplate`, **without** ODM entities/repositories, to rule out mapping bugs.
5. Once root lookup works, verify fixture DN/OU/schema and then test the repository.
6. If only the second test class fails, investigate `ApplicationContext` caching and `static` `@Container` lifecycles.
7. When connection errors occur on CI but not locally, inspect Docker/runtime/networking, readiness, and host/mapped-port resolution.

## 12. Recommended CI Test Matrix

| Scenario | Setup | Expectation |
| --- | --- | --- |
| Random host port | `@Container` + `getMappedPort(389)` | No dependency on `localhost:389` |
| Non-fixed host | `getHost()` | Runs across Testcontainers-compatible runners |
| Valid base DN | Client `dc=example,dc=org`, root present | Root lookup succeeds |
| Invalid base DN | Test non-existent suffix in isolated environment | DN error raised; never reads out-of-scope data |
| Wrong credentials | Incorrect test password | Bind rejected with authentication failure |
| Directory not ready yet | Delayed bootstrap | Readiness uses bounded retries and fails clearly |
| Seeded user fixture | LDIF seeded with Alice | Repository or `LdapTemplate` reads UID |
| Create/update/delete test entry | Account with rights on test OU | State read back, cleaned up properly |
| Two test classes with separate containers | Isolated contexts/caches | No stale mapped port reuse |
| Parallel execution | Each class has its own container and data | No DN/port contention |
| TLS test | Test-only CA/cert | Handshake succeeds with valid cert, fails with wrong CA |
| Production profile mix-up | Tests never receive production secrets/URLs | Guardrails prevent touching production |

Tag container-dependent integration tests with `@Tag("ldap-integration")` so CI clearly tracks which suites ran. If Docker is unavailable, never silently skip the suite and report "all tests passed" without recording **skipped/infrastructure failure**.

## 13. Self-Check Questions

1. Why is `spring.ldap.urls=ldap://localhost:389` unreliable when using Testcontainers in CI?
2. How does `withExposedPorts(389)` differ from `getMappedPort(389)`?
3. What method signature does `@DynamicPropertySource` require? Why use a `Supplier`?
4. When a property appears in both `application.yml` and `@DynamicPropertySource`, which usually has higher precedence?
5. Why is a test that executes a root lookup better proof of connectivity than asserting `container.isRunning()`?
6. Does `spring.ldap.base` automatically create the `dc=example,dc=org` suffix on the LDAP server?
7. If `findById("uid=alice,ou=people")` fails while root lookup succeeds, what should you check?
8. When using Spring Boot embedded UnboundID, do you usually need to inject the mapped port manually with `@DynamicPropertySource`?
9. One test class passes, and the next test class gets `Connection refused` on the old port. Which two lifecycles should you investigate?
10. Why does replacing `System.setProperty` with `@DynamicPropertySource` improve test isolation?
11. Does `@ServiceConnection` auto-configure any LDAP `GenericContainer<?>` out of the box? What should you verify?
12. When testing LDAPS with a dynamically mapped port, how must SAN/truststore be handled?
13. If a test has write permissions, why should it create a dedicated DN/OU and perform controlled cleanup?
14. Propose a smoke test that distinguishes **wrong endpoint connection** from **wrong repository entity mapping**.

## 14. Summary

**Dynamic connection configuration** enables Spring Boot tests to talk to LDAP servers created at runtime, especially when Testcontainers assigns **non-fixed hosts and mapped ports**. With `@DynamicPropertySource`, Spring TestContext registers `spring.ldap.*` properties from the running container **before** initializing `LdapContextSource`, `LdapTemplate`, and repositories. Tests must verify real connectivity via bind/lookup rather than merely checking container startup.

With embedded UnboundID, Spring Boot typically provides the connection address automatically without manual port injection; with containers, separate Testcontainers lifecycles from `ApplicationContext` caching. Keep **endpoint**, **base DN**, **bind credentials**, **fixtures**, and **schema/ACLs** cleanly separated, protect secrets, test TLS when needed, and isolate tests from production.

Following these practices, a Spring Data LDAP test suite runs reproducibly on laptops and CI while accurately catching faults across networking, bind, DNs, filters, repository mapping, and directory behavior.

### References

- [Spring Framework Reference — `@DynamicPropertySource` and dynamic property registration](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/dynamic-property-sources.html).
- [Spring Framework Javadoc — `DynamicPropertySource`](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/test/context/DynamicPropertySource.html).
- [Spring Boot Reference — LDAP and embedded LDAP](https://docs.spring.io/spring-boot/reference/data/nosql.html).
- [Spring Boot Reference — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html).
- [Testcontainers for Java — GenericContainer and host/mapped ports](https://java.testcontainers.org/features/networking/).
- [Testcontainers for Java — JUnit Jupiter integration](https://java.testcontainers.org/test_framework_integration/junit_5/).
- [Spring LDAP Reference — Basic Usage](https://docs.spring.io/spring-ldap/reference/basic-usage.html).
- [RFC 4511 — LDAPv3 Protocol](https://www.rfc-editor.org/rfc/rfc4511).
