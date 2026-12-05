# Preparing an Embedded LDAP Server or Test Container

## 1. Why Does Spring Data LDAP Need a Real Directory for Testing?

**Spring Data LDAP** accesses LDAP through repositories and `LdapTemplate`, mapping hierarchical entries to Java objects via DNs, `objectClass`, and schema-permitted attributes. However, testing an LDAP repository is not just checking Java methods: the application also depends on how the **LDAP server** processes DNs, filters, scopes, binds, CRUD, schema, and access permissions.

For example, a mock `LdapTemplate` can be configured to return Alice's entry when calling `findByUid("alice")`, but that mock does not prove on its own that:

- The filter was escaped properly when `uid` contains special characters.
- The `inetOrgPerson` entry was created with `cn`, `sn`, and all required `objectClass` values.
- The DN `uid=alice,ou=people,dc=example,dc=org` is resolved properly relative to the `ContextSource` base DN.
- What error the server returns when creating a duplicate DN, deleting a non-existent entry, or binding with insufficient permissions.
- The repository and `LdapTemplate` handle multi-valued attributes such as `uniqueMember` accurately.

Therefore, alongside unit tests for pure Java logic, you should have **integration tests connected to an independent directory**. There are two common approaches:

1. **Embedded/in-memory LDAP server**, commonly UnboundID in Spring Boot: fast startup, no Docker required, suitable for testing mapping, filters, and basic CRUD.
2. **Containerized LDAP server**, commonly managed by Testcontainers: runs a directory implementation closer to the real environment, suitable for testing schema, ACLs, TLS, and server-specific differences.

This lesson walks through both approaches, from preparing LDIF data to running tests with Spring Data LDAP, clarifying what each environment does and does not prove.

## 2. Choosing Embedded LDAP or Container?

| Criterion | Embedded UnboundID | Container LDAP via Testcontainers |
| --- | --- | --- |
| Runs inside the test JVM | Yes, in-memory server | No, runs a server process inside a container |
| Docker/container runtime dependency | No | Yes |
| Startup time | Usually short | Usually longer due to image and server startup |
| Spring Boot configuration | Auto-configuration available for embedded LDAP | Can integrate via `@DynamicPropertySource` |
| Sample data | LDIF, programmatic setup | Bootstrap LDIF, import commands, or `LdapTemplate` |
| Schema/ACL compatibility with production | Limited to UnboundID's emulation capabilities | Better when the container uses the same server product and near-production config |
| TLS, StartTLS, referrals, paging, controls | Verify specific support; do not assume production parity | Can be tested per selected image/server capabilities |
| Isolation between tests | Easy to spin up a fresh context/instance | Needs container lifecycle and fixture reset strategy |
| Best suited for | Frequent repository, DN, search/filter, and CRUD tests | Near-production integration tests and LDAP-server-specific behavior |

Neither option replaces all other environments by itself. A practical setup uses **embedded** for fast, frequent integration tests, adds **containers** for behaviors dependent on your target LDAP server product, and keeps select checks on a staging environment with production-equivalent schema, TLS, and ACLs.

**Never point tests at production LDAP.** CRUD operations or test-data cleanup can directly impact real accounts, groups, and access permissions.

## 3. Preparing Test Data Structure and LDIF Files

### 3.1. Sample Directory Tree

For consistency across examples, use the base DN:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=alice
│   └── uid=bob
└── ou=groups
    └── cn=reviewers
```

Where:

- `uid=alice` and `uid=bob` use `objectClass=inetOrgPerson`.
- `cn=reviewers` uses `objectClass=groupOfUniqueNames`.
- The group's `uniqueMember` attribute stores Alice's **full DN**.
- The application-side `ContextSource` is configured with base `dc=example,dc=org`, so `LdapTemplate` typically receives relative DNs like `uid=alice,ou=people`.

### 3.2. File `src/test/resources/ldap/fixtures.ldif`

LDIF (*LDAP Data Interchange Format*) describes each entry with `dn:`, attributes, and blank lines separating entries. The example below uses standard `objectClass` definitions:

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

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

dn: uid=bob,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: bob
cn: Bob Tran
sn: Tran
mail: bob@example.org

dn: ou=groups,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups

dn: cn=reviewers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfUniqueNames
cn: reviewers
uniqueMember: uid=alice,ou=people,dc=example,dc=org
```

Things to check before importing:

- **Parent DNs before child DNs**: add `dc=example,...`, then `ou=people`, then `uid=alice`. If the tool already initializes the root entry, avoid importing a duplicate root entry.
- **Valid schema**: `person` requires `cn` and `sn`; `inetOrgPerson` inherits the appropriate classes; `groupOfUniqueNames` requires at least one `uniqueMember` in standard schemas.
- **No real data**: never copy employee LDIFs, passwords, or production DNs into test sources. Data must be synthetic.
- **UTF-8**: when Vietnamese characters or special values appear, follow LDIF encoding rules (RFC 2849); the import tool must read the right encoding.
- **Immutable structure**: store fixtures under `src/test/resources` under version control and code review. If you need multiple scenarios, split fixtures with descriptive names rather than continually mutating one shared file.

> The LDIF above is a test sample; a different directory vendor may have its own schema or bootstrap mechanism. Verify that import succeeds and read back created entries before treating a fixture as valid.

## 4. Approach A: Embedded LDAP with UnboundID and Spring Boot

Spring Boot supports auto-configuring an **UnboundID in-memory LDAP server** for testing. This is enabled when the UnboundID dependency is present and embedded LDAP properties are configured. Spring LDAP also provides `spring-ldap-test` to launch an embedded server directly when not using Spring Boot auto-configuration.

### 4.1. Test-Only Dependencies

Gradle Kotlin DSL example; actual versions are managed by the Spring Boot BOM or project dependency management:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("com.unboundid:unboundid-ldapsdk")
}
```

Add `unboundid-ldapsdk` in **test scope** so the test directory is never packaged into production runtime. If the app already includes the LDAP starter and JUnit, only add the missing dependency.

With Maven, the equivalent is adding the UnboundID dependency with `<scope>test</scope>`. Avoid picking arbitrary versions manually when the project already uses dependency management.

### 4.2. Configuring the `ldap-embedded` Profile

Create sample file `src/test/resources/application-ldap-embedded.yml`:

```yaml
spring:
  ldap:
    base: "dc=example,dc=org"
    embedded:
      base-dn: "dc=example,dc=org"
      ldif: "classpath:ldap/fixtures.ldif"
      validation:
        enabled: true
```

Two `base` properties are easy to confuse:

| Property | Meaning |
| --- | --- |
| `spring.ldap.base` | Base DN on the **client** (`LdapContextSource`): Java DNs are normally interpreted relative to it |
| `spring.ldap.embedded.base-dn` | Naming context/base of the **in-memory server** |
| `spring.ldap.embedded.ldif` | Fixture file loaded by the server at startup |
| `spring.ldap.embedded.validation.enabled` | Enables schema validation for LDIF data in the embedded server |

When `spring.ldap.embedded.port` is omitted, Spring Boot can pick a **random port**, reducing collisions when multiple test suites run on the same host. With embedded configuration, Boot sets connection details to the internal server; you do not need to hardcode production `spring.ldap.urls`.

Under current Spring Boot versions, `spring.ldap.embedded.*` properties control the embedded server's endpoint and credentials. Connection info received by the application via auto-configuration comes from the embedded server; **do not assume** production `spring.ldap.urls`, `spring.ldap.username`, or `spring.ldap.password` still apply in the embedded profile. If you explicitly declared your own `LdapContextSource`/`ContextSource`, review auto-configuration behavior before applying this pattern.

### 4.3. Testing Real Searches with `LdapTemplate`

Assume application code already has Spring Boot configuration and `LdapTemplate` is provided by auto-configuration. This is an integration test calling a **real in-JVM LDAP server**, without mocking search methods:

```java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.test.context.ActiveProfiles;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@ActiveProfiles("ldap-embedded")
class EmbeddedLdapSearchIT {

    @Autowired
    LdapTemplate ldapTemplate;

    @Test
    void findsAliceUnderPeopleOu() {
        List<String> uids = ldapTemplate.search(
            "ou=people",
            "(&(objectClass=inetOrgPerson)(uid=alice))",
            attrs -> (String) attrs.get("uid").get()
        );

        assertThat(uids).containsExactly("alice");
    }

    @Test
    void doesNotMatchUnknownUid() {
        List<String> uids = ldapTemplate.search(
            "ou=people",
            "(&(objectClass=inetOrgPerson)(uid=unknown))",
            attrs -> (String) attrs.get("uid").get()
        );

        assertThat(uids).isEmpty();
    }
}
```

In the snippet above, base `ou=people` is a DN relative to `spring.ldap.base=dc=example,dc=org`; results are mapped from the `uid` attribute. When the filter does not match, search returns an empty list assuming the base exists and the server permits access.

These assertions do not verify production ACLs/TLS, because the embedded fixture may use simpler defaults. Still, they **actually execute JNDI/LDAP search and schema** rather than asserting a stubbed value.

### 4.4. Testing Repositories and Entry Mapping

With a Spring LDAP ODM entity:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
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

    public PersonEntry() { }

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
```

Corresponding repository:

```java
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
}
```

Testing lookup by DN:

```java
import javax.naming.Name;
import javax.naming.ldap.LdapName;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@ActiveProfiles("ldap-embedded")
class PersonRepositoryIT {

    @Autowired
    PersonRepository repository;

    @Test
    void readsEntryByDn() throws Exception {
        Name id = new LdapName("uid=alice,ou=people");

        assertThat(repository.findById(id))
            .isPresent()
            .get()
            .extracting(PersonEntry::getUid)
            .isEqualTo("alice");
    }
}
```

`PersonEntry` and `PersonRepository` must be within the application's scan scope, or registered via `@EntityScan` / `@EnableLdapRepositories`. Here `@Id` is `org.springframework.ldap.odm.annotations.Id`, **not `jakarta.persistence.Id`**. This test proves DN and attribute mapping match the sample directory.

To test **Create/Update/Delete**, use a dedicated test DN such as `uid=test-create-123,ou=people` and verify results with an independent lookup. Never modify/delete Alice if other tests rely on that fixture.

## 5. Approach B: Containerized LDAP Server with Testcontainers

Containers are valuable when you want to test against the same directory product as production, such as **OpenLDAP**, with similar schema and ACLs. Testcontainers manages startup, dynamic port mapping, and test resource cleanup; it requires a machine with Docker or a compatible container runtime.

Dedicated container modules exist (e.g., the LLDAP module in the Testcontainers ecosystem), but **LLDAP is not synonymous with OpenLDAP/Active Directory**. To verify OpenLDAP-specific behavior, use a suitable OpenLDAP image, such as via `GenericContainer`.

### 5.1. Testcontainers Dependencies

Gradle example:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")

    testImplementation("org.testcontainers:testcontainers")
    testImplementation("org.testcontainers:junit-jupiter")
}
```

Set Testcontainers versions compatible with your project's BOM. `unboundid-ldapsdk` is not needed for the container approach if embedded LDAP is not used in the same test suite.

### 5.2. An OpenLDAP `GenericContainer` and Dynamic Configuration

Example using a **pinned-tag OpenLDAP image**. `osixia/openldap:1.5.0` illustrates the 1.x image line's configuration (internal LDAP port 389, `LDAP_DOMAIN`, `LDAP_ADMIN_PASSWORD` variables); before using in CI, verify the image is still maintained/distributed and pin an approved digest. When choosing another image/version, environment variables and ports may **differ completely**.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.LdapTemplate;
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
class OpenLdapContainerIT {

    @Container
    static final GenericContainer<?> LDAP =
        new GenericContainer<>(
            DockerImageName.parse("osixia/openldap:1.5.0"))
            .withEnv("LDAP_ORGANISATION", "Example Org")
            .withEnv("LDAP_DOMAIN", "example.org")
            .withEnv("LDAP_ADMIN_PASSWORD", "test-password-only")
            .withEnv("LDAP_TLS", "false")
            .withExposedPorts(389)
            .waitingFor(
                Wait.forListeningPort()
                    .withStartupTimeout(Duration.ofMinutes(2))
            );

    @DynamicPropertySource
    static void ldapProperties(DynamicPropertyRegistry properties) {
        properties.add(
            "spring.ldap.urls",
            () -> "ldap://" + LDAP.getHost()
                + ":" + LDAP.getMappedPort(389)
        );
        properties.add("spring.ldap.base",
            () -> "dc=example,dc=org");
        properties.add("spring.ldap.username",
            () -> "cn=admin,dc=example,dc=org");
        properties.add("spring.ldap.password",
            () -> "test-password-only");
    }

    @Autowired
    LdapTemplate ldapTemplate;

    @Test
    void canReadBaseEntry() {
        String dc = ldapTemplate.lookup(
            "",
            new String[] { "dc" },
            attrs -> String.valueOf(attrs.get("dc").get())
        );

        assertThat(dc).isEqualTo("example");
    }
}
```

Key points to understand:

- `@Container` and `@Testcontainers` let the JUnit extension start/stop the container according to the test lifecycle.
- `withExposedPorts(389)` exposes container port **389**, while the host port is dynamically assigned; always read `LDAP.getMappedPort(389)` and never hardcode `localhost:389`.
- `@DynamicPropertySource` supplies URL, bind DN, and **test-only** password to the Spring context before `LdapTemplate` is initialized.
- `spring.ldap.base` is the client-side base; here the root is created by the image via `LDAP_DOMAIN=example.org`.
- The smoke test reads the `dc` attribute at relative root `""`, through the same `LdapTemplate` the application uses.
- This image is shown with **unencrypted LDAP inside an isolated test container**. To test TLS, configure the image with valid certificates and truststore. Never carry `LDAP_TLS=false` into real environments.

Keep `spring.ldap.embedded.base-dn` **disabled** in the container profile, otherwise embedded auto-configuration can compete to configure `ContextSource`. If the suite uses multiple profiles, separate `ldap-embedded` and `ldap-container` cleanly.

`Wait.forListeningPort()` only reports that a port is listening, which can be **earlier** than LDIF/schema bootstrap completion. For slow-initializing images, add an image-appropriate wait strategy plus a bounded-retry LDAP bind/lookup smoke check to verify true readiness.

### 5.3. Loading Fixtures into the Container

There are three approaches:

1. **Image LDIF bootstrap**: copy `fixtures.ldif` into the bootstrap directory documented by the image; note that the root entry is often auto-created by the image, so keep child entries separate from the root.
2. **Import via `ldapadd`** once the container is ready: run under a test account, pass `-f` pointing to the LDIF file, check the exit code, and read back entries.
3. **Seed via `LdapTemplate`/JNDI** during setup: create OUs, users, and groups with `bind`/`create`; ideal when tests need per-test data variations.

Example import command for an OpenLDAP container with `ldapadd` installed, using a file containing **only non-existing entries**:

```bash
ldapadd -x \
  -H ldap://localhost:389 \
  -D "cn=admin,dc=example,dc=org" -W \
  -f test-entries-only.ldif
```

This command assumes execution **in an environment that can reach server port 389** (such as inside the container). If executed from the host, use the **mapped host port** instead of assuming 389. Never pass a real bind password to `-w`; `-W` prompts interactively.

With Testcontainers, you can run `container.execInContainer(...)` to import after bootstrap, or copy fixtures with `MountableFile.forClasspathResource(...)` to the exact path supported by the image. Bootstrap paths and LDIF processing order depend on image/version; there is no universal path across all LDAP servers.

**Important:** Fixtures loaded into an embedded server and into a container may need to differ in the **root entry** or vendor-specific attributes. The goal is to produce the **same logical structure** for running equivalent assertions, not forcing two servers to use an identical file when their bootstrap mechanics differ.

## 6. Distinguishing Configuration, Schema, and Permission Tests

Whether using embedded or containers, fixture data must be rich enough to test LDAP-specific characteristics:

| Characteristic | Example to verify | Note |
| --- | --- | --- |
| **Base DN** | `dc=example,dc=org` | `spring.ldap.base` and relative DNs must not double up or mismatch |
| **DN and RDN** | `uid=alice,ou=people` | Use `LdapName`/`LdapNameBuilder`, test special characters |
| **`objectClass`** | `inetOrgPerson` requires `cn`, `sn` | Test real schema instead of disabling validation |
| **Search scope** | `ONELEVEL` vs `SUBTREE` | Add nested OUs to distinguish them |
| **Filter escaping** | `uid` values with `*`, `(`, `)` | Use `LdapQueryBuilder`, avoid string concatenation |
| **Multi-valued attributes** | `uniqueMember` with multiple DNs | Verify adding/removing one value does not overwrite the whole list |
| **CRUD** | Create, update, duplicate DN, delete | Read back state after operations; verify error cases |
| **ACLs** | Read-only account | Admin bind in fixtures does not prove production ACLs |
| **TLS** | LDAPS/StartTLS and hostname verification | Simple embedded servers may not reproduce real chain/cert configs |
| **Controls** | Paging, server-side sort, assertions | Query `supportedControl` and test on a real server |
| **Referrals/replication** | Entry lives on another partition | A single container does not recreate multi-node topologies |

If production uses **Active Directory**, testing with OpenLDAP helps verify standard LDAP behaviors, but does not automatically prove AD-specific behaviors like account policies, vendor attributes, referrals, or security descriptors. If those matter, use an AD-compatible test environment.

## 7. Data Isolation and Repeatable Test Runs

### 7.1. One Test Must Not Break Another

Flaky failures often occur when multiple tests share an entry and execution order varies:

- Test A deletes `uid=alice`, causing Test B looking up Alice to fail.
- Test C modifies `cn=reviewers` or `uniqueMember` without reverting it.
- Two parallel tests attempt to create the same DN, triggering `entryAlreadyExists`.
- A test fails midway, leaving partial data in the fixture.

Use one of these strategies:

- **Start a fresh server/container per class** when cost is acceptable; each test class gets isolated state.
- **Reset data to the base fixture before each test**; delete entries from leaves up to parents and verify entries belong to the test branch.
- **Create per-test unique DNs**, e.g., `uid=case-01,ou=people`, and delete only entries created by that test.
- For destructive operations, separate suites or disable parallel execution against a shared directory.
- Do not rely on `@Transactional` to implicitly roll back all LDAP changes. Spring LDAP's compensating mechanisms are not equivalent to server-side multi-entry transactions.

Only run cleanup under the **designated test branch**. Never run scripts that wipe `dc=example,dc=org` arbitrarily if the server might be shared across suites.

### 7.2. Recreating Context Differs from Resetting Directory Data

`@DirtiesContext` causes Spring Test to reload the `ApplicationContext` when appropriate, yet **does not guarantee an external LDAP container's data is reset**. With an embedded server owned by the context itself, closing/reopening the context may recreate the server and reload LDIF; verify the bean lifecycle of your version.

With Testcontainers, container lifecycle is managed by JUnit/suite design; recreating a Spring context does not necessarily start a new container. To guarantee clean data, perform an explicit **fixture reset or fresh container**.

### 7.3. One Fixture Source, Multiple Scenarios

You can organize fixtures by tier:

```text
src/test/resources/ldap/
├── fixtures.ldif              # Valid users and groups
├── nested-ou.ldif             # Nested OUs for ONELEVEL/SUBTREE
├── invalid-schema.ldif        # Data for testing import failures
└── tls/                       # Self-signed certificates for testing only
```

These paths are illustrative, not mandatory to create all at once. Each test knows its exact input, initial state, and target state. For schema failures, you do not have to import `invalid-schema.ldif` at suite startup; an individual test can submit an invalid create request to verify the server rejects it.

## 8. Practical Integration Testing: What Should You Assert?

A valuable LDAP test observes **server state after the operation**, not just that a Java method was called.

### 8.1. Search and Filters

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

LdapQuery ldapQuery = query()
    .base("ou=people")
    .searchScope(SearchScope.SUBTREE)
    .attributes("uid", "cn")
    .where("objectClass").is("inetOrgPerson")
    .and("uid").is("alice");

List<String> found = ldapTemplate.search(
    ldapQuery,
    attrs -> (String) attrs.get("uid").get()
);
```

Assert that Alice appears and Bob does not appear in the filter results. When testing **LDAP injection**, pass values containing `*`, `(`, and `)` through the query builder and prove the filter does not unexpectedly broaden. The library escapes values; never build filters via string concatenation on untrusted input.

### 8.2. CRUD, Schema, and Real State

Tests should cover:

1. Create a valid entry with the right `uid`, `cn`, `sn`, and `objectClass`; read it back by DN.
2. Submit a **duplicate DN** create request; verify the server rejects it and the original entry is not overwritten.
3. Submit data **missing a required attribute**; verify schema validation rejects it when enabled.
4. Modify `mail` on the newly created entry and read back to confirm the updated value.
5. Add a `uniqueMember` to a group; verify existing members remain intact.
6. Delete the test entry; verify it no longer exists and references are handled per business rules.
7. Attempt operations with a **read-only** account when the container has matching ACLs; verify permission errors.

Do not assume `saveAll` or a sequence of `LdapTemplate.modifyAttributes(...)` calls across two distinct DNs is atomic. If a test checks failure recovery, simulate a failure on the second operation and verify partial state/reconciliation.

### 8.3. With `@SpringBootTest`, Only Test Code That Needs Real LDAP

Unit tests for UI string formatting, parameter checks, or DTO conversions do not need real LDAP. Integration tests against a directory should target real boundaries: schema, DNs, filters, mapping, CRUD, ACLs, and TLS. This keeps the suite fast while still catching bugs mocks cannot reproduce.

## 9. Running in CI/CD

Before adding tests to a pipeline:

- **Check runtime:** embedded needs a compatible JDK; Testcontainers needs container runtime access and permission to pull approved images.
- **Pin versions/digests:** if using LDAP images, manage digests/tags so pipelines do not produce different results from day to day.
- **Never use production accounts:** bind DN/password and CA certificates for the suite are test data. Do not print credentials to logs.
- **Use dynamic ports:** both embedded and Testcontainers should avoid fixed ports whenever possible, especially when builds run in parallel.
- **Wait for true readiness:** an open port does not guarantee LDIF import has finished; run an LDAP bind and lookup smoke check before tests execute.
- **Bound resources:** set timeouts for setup, search, and overall tests; collect server logs on failure while filtering sensitive information.
- **Clean up resources:** let Testcontainers/JUnit stop containers cleanly with the lifecycle; avoid sharing a long-lived container without a data reset strategy.
- **Separate fast and slow tests:** use JUnit tags (`@Tag("ldap-integration")`) to run embedded frequently and containers in an appropriate integration stage.
- **Report clear failure causes:** distinguish missing Docker, image pull errors, bind failures, LDIF/schema errors, and business assertion failures.

Example JUnit tag:

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("ldap-integration")
class DirectoryIntegrationSuite {

    @Test
    void sample() {
        // Replace with real LDAP checks.
    }
}
```

Do not silently skip tests by default when Docker is missing and report a green pipeline without realizing the container suite never ran. If your organization allows optional stages, display **skipped** status and a clear reason.

## 10. Common Errors and Troubleshooting

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| `NameNotFoundException`/`noSuchObject` | Wrong base DN, parent OU, or relative DN | Compare fixture tree, `spring.ldap.base`, and full DN |
| `objectClassViolation` | Missing `cn`/`sn`, invalid `objectClass` combination | Check schema; enable validation and fix LDIF |
| `entryAlreadyExists` | Root fixture already bootstrapped or test reused DN | Avoid duplicate import; reset dataset or use unique test DN |
| `InvalidCredentialsException`/result code `49` | Wrong bind DN/password | Verify embedded/container credential settings |
| `CommunicationException` | Server not ready, wrong host/port mapping, network error | Add readiness check and use `getMappedPort(...)` |
| Spring Test connects to production by mistake | Wrong profile, embedded disabled, or dynamic config not applied | Inspect active profile, `ContextSource` bean, and resolved URL |
| Searches work but CRUD fails | Write permissions, schema, or missing mapping | Check bind identity permissions and `@Id`/`@Entry` fields |
| Flaky test data | Shared entries across tests, missing teardown, parallel runs | Reset fixtures, use unique DNs, isolate container lifecycle |
| Container results differ from embedded | Different schema, ACLs, matching rules, server controls | Align fixtures and tests with your compatibility target |
| TLS failure in near-production environment | Truststore, certificate SAN, expiration, or CA chain | Test handshake with matching hostname and truststore |
| Test relies on `@DirtiesContext` yet data persists | Container lifecycle lives outside `ApplicationContext` | Reset data explicitly or start a new container |

Avoid "fixing" schema errors by **disabling validation permanently**. You may disable it temporarily in an isolated experiment to narrow down a cause, but the main suite should keep validation close to the target directory.

## 11. Practice Exercises and Self-Check Questions

1. Create an `ldap-embedded` profile, load `fixtures.ldif`, and write a test finding `uid=alice` with `LdapTemplate`. What result confirms the fixture was loaded?
2. Why do `spring.ldap.base` and `spring.ldap.embedded.base-dn` both hold a DN yet serve two different layers?
3. Why should you use a random port instead of hardcoding `8389` when CI runs multiple jobs?
4. Try importing an `inetOrgPerson` missing `sn`. How should the server respond when schema validation is enabled?
5. Write a repository test `findById(new LdapName("uid=bob,ou=people"))` and explain why passing `"bob"` is insufficient.
6. A test deleting Alice makes a test searching for group `reviewers` flaky. How would you isolate the data?
7. When using `GenericContainer`, why shouldn't you hardcode `ldap://localhost:389` in application configuration?
8. Why does an OpenLDAP container generally test ACLs, schema, and production behavior better than embedded UnboundID, yet still not prove Active Directory compatibility?
9. If Testcontainers reports the port is open but LDAP bind still fails, what readiness mechanism should you add?
10. If a pipeline has no Docker, how should container suite status be reported so it does not create false confidence in full coverage?
11. To test LDAPS, what must you add beyond changing the URL from `ldap://` to `ldaps://`?
12. Propose a test proving an LDAP filter is escaped properly when input contains parentheses and `*`.

## 12. Conclusion

Preparing a test LDAP server is essential to verifying **Spring Data LDAP repositories, `LdapTemplate`, DNs, schema, filters, and CRUD** under realistic conditions. **Embedded UnboundID** fits fast suites without Docker; **LDAP containers** fit when you need a specific directory server, ACLs/TLS, or vendor behavior. Both require reproducible LDIF data, consistent base DNs, dedicated test credentials, and clear isolation/cleanup mechanisms.

When interpreting results, draw conclusions only within the scope of the environment tested: passing tests on embedded do not prove production LDAP shares the same schema, ACLs, or TLS. The value of integration testing lies in **catching directory behavior mismatches before deployment**.

### References

- [Spring Boot Reference — Working with NoSQL Technologies: LDAP and Embedded In-memory LDAP Server](https://docs.spring.io/spring-boot/reference/data/nosql.html).
- [Spring LDAP Reference — Testing: Embedded Server, ApacheDS, and UnboundID](https://docs.spring.io/spring-ldap/reference/testing.html).
- [Spring Boot Guide — Authenticating a User with LDAP (embedded LDAP and LDIF)](https://spring.io/guides/gs/authenticating-ldap).
- [Testcontainers for Java — Getting Started and GenericContainer](https://java.testcontainers.org/).
- [Testcontainers for Java — LDAP module (LLDAP)](https://java.testcontainers.org/modules/ldap/).
- [Testcontainers — Container lifecycle and wait strategies](https://testcontainers.com/getting-started/).
- [RFC 2849 — The LDAP Data Interchange Format (LDIF)](https://www.rfc-editor.org/rfc/rfc2849).
- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511).
