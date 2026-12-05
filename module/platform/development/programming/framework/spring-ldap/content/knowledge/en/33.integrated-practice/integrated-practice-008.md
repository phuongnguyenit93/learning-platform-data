# Integration Testing with an Isolated LDAP Server

## 1. Problem Statement and Target Outcomes

In a **SPRING_LDAP** application, `LdapTemplate` or `LdapClient` code may pass mocked unit tests yet fail against a real directory: DNs constructed incorrectly, filters failing to escape input, `SearchControls` using the wrong scope, schema rejecting attributes, binds using non-existent DNs, or entry modifications violating permissions. Therefore, before deploying, you need **integration tests running against an isolated LDAP server with deterministic data that is torn down after testing**.

This **Integrated Practice** lesson brings together multiple Spring LDAP skills: configuring `ContextSource`, DNs and schemas, filter searches, binds, entry operations, TLS, pooling, timeouts, error handling, and least-privilege permission checks.

**Task:** build an automated integration test suite for a service that looks up and updates directory information, connecting to **OpenLDAP running in Testcontainers**—never touching production LDAP, never using a server shared across developers, and leaving no test data behind after the run.

After completing this lab, learners must demonstrate that:

1. Spring Boot initializes `ContextSource`/`LdapTemplate` with the URL and credentials supplied by a **test-managed container**.
2. The test seeds LDAP fixtures with valid DNs, `objectClass` values, and attributes; finds a single entry; and distinguishes not-found from network failures.
3. Filters are built with an appropriate encoding API, preventing LDAP filter injection in user input.
4. A valid user bind succeeds, wrong credentials are rejected, and bind errors are not turned into empty search results.
5. Modifications on a **test entry** are verified by reading it back without touching real data.
6. Tests are independent of the developer's local environment, run in Docker-enabled CI, and tear down the server/data on completion.
7. Learners understand the **limitations** of plain LDAP container tests and add separate tests for LDAPS/StartTLS, ACLs, pooling, and fault injection.

### 1.1. Assumed Business Context

A directory management application provides:

- `findCommonName(uid)`: looks up a user's `cn` attribute under `ou=people`.
- `replaceDescription(uid, description)`: updates the `description` attribute on an editable entry.
- `bind(userDn, password)`: verifies a user's credentials against the directory.

All DNs, users/passwords, and endpoints here are **synthetic fixtures**. The test environment uses plain LDAP against an isolated container to keep the initial setup simple; **production must enforce LDAPS or StartTLS with certificate and hostname verification**. This lab has a dedicated TLS extension section—never treat plain LDAP container tests as proof of a secure TLS connection.

## 2. Choosing the Testing Level: Mock, Embedded, or Container?

| Test Type | What Is Tested | Pros | Limitations |
| --- | --- | --- | --- |
| Unit tests mocking `LdapOperations` | Service branching logic and exception handling | Very fast, no server needed | Does not test protocol, schema, bind, or real filters |
| **In-memory** LDAP such as UnboundID | Real LDAP protocol inside the test process, operations, partial schema | Fast startup, no Docker needed | Does not natively represent OpenLDAP/AD ACLs, TLS, or replication |
| **Testcontainers OpenLDAP** | Network communication, real LDAP server, bind, search, modify, schema | Closer to real systems, isolated lifecycle | Consumes Docker resources; image/config differs from production |
| Dedicated staging directory | TLS, ACLs, topology, referrals, vendor-specific policies | Closest to production | Complex; prone to sharing/pollution without strict isolation |

**Primary choice in this lab:** Testcontainers + OpenLDAP for automated integration testing. If production runs Microsoft Active Directory, 389 Directory Server, or another directory product, add compatibility tests against that product; OpenLDAP does not guarantee identical behavior for schemas, paging, controls, password policies, referrals, or ACLs.

An "isolated" server must satisfy **all three factors**:

- **Connection isolation:** tests obtain the address from the container, never reusing `ldap://production-host` or a manually configured `spring.ldap.urls`.
- **Data isolation:** fixtures exist only inside the test container; never use real employee data, groups, or passwords.
- **Lifecycle isolation:** tests start a dedicated server, seed predictable data, and destroy the container afterward; never share mutable data across tests.

## 3. Test Architecture and Data Flow

~~~mermaid
flowchart TD
    A["JUnit 5 + Spring Boot Test"] --> B["Testcontainers manages OpenLDAP"]
    B --> C["Docker container: LDAP port 389 (lab only)"]
    A --> D["DynamicPropertySource: URL, base, bind credential"]
    D --> E["Spring Boot LDAP AutoConfiguration"]
    E --> F["ContextSource + LdapTemplate"]
    A --> G["Fixture: OU, user entries"]
    G --> F
    A --> H["Assertions: search, injection, bind, modify"]
    H --> I["DirectoryService"]
    I --> F
    F --> C
    A --> J["Test finishes → destroy container/fixture"]
~~~

### 3.1. Lab DIT Conventions

Use base DN `dc=example,dc=org` and a dedicated OU for users:

~~~text
dc=example,dc=org
└── ou=people
    ├── uid=alice
    │   ├── cn: Alice Example
    │   ├── sn: Example
    │   ├── uid: alice
    │   └── userPassword: <test-only secret>
    └── uid=bob
        ├── cn: Bob Example
        ├── sn: Example
        ├── uid: bob
        └── description: initial
~~~

Alice's full DN is `uid=alice,ou=people,dc=example,dc=org`. In Spring LDAP, when `ContextSource.setBase("dc=example,dc=org")` is configured, DNs passed to `LdapTemplate` can be **relative DNs**, such as `uid=alice,ou=people`. Passing a full DN to bind another user via `ContextSource.getContext(userDn, password)` must follow the exact contract of the `ContextSource` in use.

### 3.2. Criteria for a Valid Fixture

- Root entry has `objectClass: domain` and `dc: example`.
- OU has `objectClass: organizationalUnit` and `ou: people`.
- User entries have `objectClass: inetOrgPerson` along with required ancestor classes, `cn`, `sn`, and `uid`.
- `userPassword` is a dummy test-only value; never reuse it in production.
- Tests use **one entry for lookup** and **a separate entry for modify** to avoid execution-order coupling.
- Running the same suite repeatedly must yield identical results; fixtures must not accumulate across runs.

## 4. Dependencies and Test Configuration

### 4.1. Maven with Spring Boot 3.x

In a Spring Boot project managed by an appropriate BOM, add the required dependencies:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-ldap</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

The examples assume compatible Java 17+, Spring Boot 3.x, Spring LDAP, JUnit Jupiter, and Testcontainers versions. Docker Engine or a compatible container runtime must be configured in CI. Never let tests **silently skip** when CI lacks Docker if integration testing is a required pipeline gate.

**About the image:** the example uses `osixia/openldap:1.5.0` to illustrate lab LDAP server setup. That is an older illustrative image, **not a security recommendation for live environments**. Before adopting in organizational CI, replace it with an approved LDAP image, verify provenance, and pin the version by digest to prevent unexpected changes. Initialization environment variables and seeding mechanisms vary across images; adjust the test setup accordingly.

### 4.2. Why Not Hard-Code Test URLs and Credentials in application.yml?

If a project has `spring.ldap.urls` pointing to a staging or production directory, accidentally running an integration test could alter live data. Instead of putting URLs in shared YAML, tests **register properties dynamically from the running container** via `@DynamicPropertySource`.

Properties used in this example:

| Spring Boot Property | Value Source | Purpose |
| --- | --- | --- |
| `spring.ldap.urls` | Host + port mapped by Testcontainers | Forces connection to the container |
| `spring.ldap.base` | `dc=example,dc=org` | Lab base DN |
| `spring.ldap.username` | `cn=admin,dc=example,dc=org` | Account to seed fixtures; **never use as a production service account** |
| `spring.ldap.password` | Dummy secret configured at container startup | Lab use only |
| `spring.ldap.base-environment.*` (version/config dependent) | JNDI timeouts if supported | Prevents tests from hanging indefinitely |

In the sample code, we define an isolated test application context. When adapting to an existing project, you can use `@SpringBootTest` with the real app configuration, **provided** test properties override every non-lab LDAP endpoint and no custom `ContextSource` bean ignores `spring.ldap.urls`.

## 5. Practice Code: Service Using LdapTemplate

The service below contains no LDAP addresses. It accepts a Spring-managed `LdapTemplate`, uses `EqualsFilter` to encode inputs, and uses `LdapNameBuilder` to build safe DNs.

~~~java
import java.util.List;
import java.util.Optional;
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.support.LdapNameBuilder;

public class DirectoryService {
    private final LdapTemplate ldapTemplate;

    public DirectoryService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public Optional<String> findCommonName(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid is required");
        }

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
        controls.setReturningAttributes(new String[] {"cn"});
        controls.setCountLimit(2);
        controls.setTimeLimit(1200);  // ms, search limit only

        String filter = new EqualsFilter("uid", uid).encode();

        List<String> names = ldapTemplate.search(
                "ou=people",
                filter,
                controls,
                (AttributesMapper<String>) attrs -> {
                    Attribute cn = attrs.get("cn");
                    if (cn == null) {
                        throw new IllegalStateException(
                                "cn attribute unavailable");
                    }
                    return String.valueOf(cn.get());
                });

        if (names.size() > 1) {
            throw new IllegalStateException("uid not unique");
        }
        return names.stream().findFirst();
    }

    public void replaceDescription(String uid, String description) {
        // Policy for the identifier in this example use case;
        // do not allow callers to supply arbitrary DNs or attribute names.
        if (uid == null || !uid.matches("[a-z0-9_-]{1,32}")) {
            throw new IllegalArgumentException("invalid uid");
        }
        if (description == null || description.length() > 128) {
            throw new IllegalArgumentException("invalid description");
        }

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        ModificationItem item = new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("description", description));

        ldapTemplate.modifyAttributes(dn, new ModificationItem[] {item});
    }
}
~~~

**Technical details to understand:**

- `SearchControls.ONELEVEL_SCOPE` inspects only direct children of `ou=people`. It does not descend into nested OUs; if your actual DIT differs, adjust the query intentionally.
- `EqualsFilter` escapes input according to LDAP filter syntax instead of concatenating `"(uid=" + uid + ")"` directly.
- `setCountLimit(2)` detects invalid duplicate `uid` entries per business rules rather than silently picking the first element on inconsistent data.
- `setTimeLimit(1200)` is a JNDI/server search time limit, **not an overall deadline** covering DNS, TCP, bind, and mapping.
- `LdapNameBuilder` builds DNs from RDNs, avoiding concatenating user-supplied strings into DN segments.
- `replaceDescription` allows modifying only the hard-coded attribute. Actual permissions still come from directory ACLs; input validation does not replace authorization.
- LDAP errors are not converted into `Optional.empty()`. An empty result from a valid search and an exception due to LDAP unavailability are two distinct situations.

## 6. Integration Test Suite Using Testcontainers and JUnit 5

The following example presents **a self-contained test class**. It starts the LDAP container, registers Spring Boot properties, seeds fixtures once the Spring context is ready, runs assertions, and lets Testcontainers destroy the container.

Declare a test class at `src/test/java/.../DirectoryIntegrationTest.java`; adjust package and imports for your project.

~~~java
import java.util.List;
import java.util.Optional;

import javax.naming.Name;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.DirContext;

import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.ldap.AuthenticationException;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.ldap.support.LdapUtils;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
@SpringBootTest(classes = DirectoryIntegrationTest.TestApplication.class)
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class DirectoryIntegrationTest {

    // Used only for the mock container; never reuse in other environments.
    private static final String LAB_ADMIN_PASSWORD =
            "lab-only-admin-password";
    private static final String LAB_USER_PASSWORD =
            "lab-only-user-password";

    private static final String USER_DN =
            "uid=alice,ou=people,dc=example,dc=org";

    @Container
    static final GenericContainer<?> LDAP =
            new GenericContainer<>("osixia/openldap:1.5.0")
                    .withEnv("LDAP_ORGANISATION", "Example Lab")
                    .withEnv("LDAP_DOMAIN", "example.org")
                    .withEnv("LDAP_ADMIN_PASSWORD", LAB_ADMIN_PASSWORD)
                    .withEnv("LDAP_TLS", "false") // Isolated lab only!
                    .withExposedPorts(389)
                    .waitingFor(Wait.forListeningPort());

    @DynamicPropertySource
    static void ldapProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.ldap.urls",
                () -> "ldap://" + LDAP.getHost() +
                        ":" + LDAP.getMappedPort(389));
        registry.add("spring.ldap.base",
                () -> "dc=example,dc=org");
        registry.add("spring.ldap.username",
                () -> "cn=admin,dc=example,dc=org");
        registry.add("spring.ldap.password",
                () -> LAB_ADMIN_PASSWORD);
    }

    @Autowired LdapTemplate ldapTemplate;
    @Autowired ContextSource contextSource;
    @Autowired DirectoryService directoryService;

    @BeforeAll
    void seedDirectory() {
        // The test image pre-creates dc=example,dc=org from LDAP_DOMAIN.
        ldapTemplate.bind(
                LdapNameBuilder.newInstance("ou=people").build(),
                null,
                organizationalUnit("people"));

        ldapTemplate.bind(
                LdapNameBuilder.newInstance("uid=alice,ou=people").build(),
                null,
                person("alice", "Alice Example", LAB_USER_PASSWORD));

        ldapTemplate.bind(
                LdapNameBuilder.newInstance("uid=bob,ou=people").build(),
                null,
                person("bob", "Bob Example", LAB_USER_PASSWORD));
    }

    @Test
    void findsUserByUid() {
        assertEquals(
                Optional.of("Alice Example"),
                directoryService.findCommonName("alice"));
    }

    @Test
    void returnsEmptyWhenSearchHasNoMatches() {
        assertEquals(
                Optional.empty(),
                directoryService.findCommonName("unknown"));
    }

    @Test
    void escapesFilterInjectionPayload() {
        // Value is treated as a literal uid, not turned into an OR/AND filter.
        assertEquals(
                Optional.empty(),
                directoryService.findCommonName("alice)(uid=*)"));
        assertEquals(
                Optional.of("Alice Example"),
                directoryService.findCommonName("alice"));
    }

    @Test
    void rejectsWrongBindPassword() {
        assertThrows(AuthenticationException.class, () -> {
            DirContext context = contextSource.getContext(
                    USER_DN, "wrong-lab-password");
            try {
                fail("A wrong password must not bind successfully");
            } finally {
                LdapUtils.closeContext(context);
            }
        });
    }

    @Test
    void allowsCorrectUserBind() {
        DirContext context = contextSource.getContext(
                USER_DN, LAB_USER_PASSWORD);
        try {
            assertNotNull(context);
        } finally {
            LdapUtils.closeContext(context);
        }
    }

    @Test
    void modifiesOnlyTheTestEntryAndReadsItBack() {
        directoryService.replaceDescription("bob", "updated by test");

        Name dn = LdapNameBuilder
                .newInstance("uid=bob,ou=people").build();
        String description = ldapTemplate.lookup(
                dn,
                (org.springframework.ldap.core.AttributesMapper<String>)
                        attrs -> (String) attrs.get("description").get());

        assertEquals("updated by test", description);
    }

    private static Attributes organizationalUnit(String ou) {
        BasicAttributes attributes = new BasicAttributes(true);
        BasicAttribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("organizationalUnit");
        attributes.put(classes);
        attributes.put("ou", ou);
        return attributes;
    }

    private static Attributes person(
            String uid, String cn, String password) {
        BasicAttributes attributes = new BasicAttributes(true);
        BasicAttribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("person");
        classes.add("organizationalPerson");
        classes.add("inetOrgPerson");
        attributes.put(classes);
        attributes.put("uid", uid);
        attributes.put("cn", cn);
        attributes.put("sn", "Example");
        attributes.put("userPassword", password);
        return attributes;
    }

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @Import(DirectoryService.class)
    static class TestApplication {}
}
~~~

**Application notes:** `DirectoryService` from the previous section must reside on the source path accessible to tests; `@Import(DirectoryService.class)` registers it in the test application context. `@SpringBootTest` loads LDAP auto-configuration via the dependencies and `spring.ldap.*`. If your application defines custom `LdapContextSource` or `LdapTemplate` beans, verify which beans actually get injected: **custom beans might ignore dynamic test properties**.

### 6.1. Valid Conditions and Limitations of the Sample Code

- Docker must be running before tests start. `@Container` manages the LDAP container lifecycle per test class.
- `@DynamicPropertySource` pulls the host and port assigned by Testcontainers, avoiding port 389 conflicts on the test machine.
- `@BeforeAll` with `@TestInstance(PER_CLASS)` allows seeding fixtures using the Spring-injected `LdapTemplate`.
- The sample OpenLDAP image creates the base suffix from `LDAP_DOMAIN`. If you use a different image, verify the actual suffix and admin account configuration.
- The modify test edits only `bob`; the remaining tests do not depend on Bob's `description` attribute. When adding more tests, avoid shared mutable fixtures that introduce order sensitivity.
- `Wait.forListeningPort()` only checks the TCP listener, not whether the LDAP server is **ready to bind**. In strict CI, prefer a readiness check performing a **bounded-timeout LDAP bind/search** or an image-appropriate wait strategy to avoid startup flakiness.
- The sample test uses the admin DN to seed and run operations. That is appropriate **only for the lab**; ACL tests must use separate read-only/least-privilege accounts rather than treating admin success as proof of proper authorization.
- Do not run this class in parallel with another class sharing state if you switch to a reusable-container strategy; the sample creates a dedicated server per class by default.

### 6.2. Expected Test Results

| Case | Input / Scenario | Expected Assertion |
| --- | --- | --- |
| I1 | `uid=alice` | Finds exact `cn=Alice Example` |
| I2 | `uid=unknown` | Returns `Optional.empty()`, throws no error |
| I3 | `uid=alice)(uid=*)` | Finds nothing; does not alter filter semantics |
| I4 | Bind Alice with wrong password | LDAP rejects; test catches authentication exception |
| I5 | Bind Alice with valid dummy password | Context created successfully and closed |
| I6 | Modify Bob's `description` | Re-read value matches new data |
| I7 | Call method with blank `uid` | Validation rejects early without sending LDAP request |
| I8 | Pass `uid` containing DN separator for modify | Validation rejects; no other entry altered |
| I9 | Re-run tests from scratch | Fresh fixture and identical results |
| I10 | Test completes | Container and test data are destroyed |

At the integration level, add meaningful business and error-code assertions instead of merely checking "no exception thrown". When catching exceptions, avoid asserting exact message strings, as messages vary across JNDI providers/LDAP servers and may contain data you should avoid logging.

## 7. Distinguishing Positive Tests, Negative Tests, and Security Tests

### 7.1. Search and LDAP Filter Injection

At minimum, search tests must include two cases:

1. **Positive:** a valid `uid` returns the single matching entry.
2. **Negative:** a value containing filter control characters like `*`, `(`, `)`, or `\` is encoded as **literal data**, never turned into a new filter structure.

Do not verify safety merely by checking logs for escaped characters; execute the query against the server and **assert no unintended entries are returned**. Seeding an entry other than `alice` helps catch malicious filters that accidentally turn into wildcards or OR queries.

Dangerous example to avoid:

~~~java
// Wrong: concatenating user-supplied value directly into filter syntax.
String unsafe = "(uid=" + untrustedUid + ")";

// Right: builder encodes special characters in the value.
String safe = new org.springframework.ldap.filter.EqualsFilter(
        "uid", untrustedUid).encode();
~~~

**Distinguishing filters from DNs:** `EqualsFilter` handles **filter value** escaping; never use it to build DNs. If code receives an RDN from input, use `LdapNameBuilder`/`LdapName` and validate business scope; never concatenate raw DNs with commas.

### 7.2. Bind and Authentication

A bind verifies credentials against a directory identity. For wrong credentials, Spring LDAP may translate `javax.naming.AuthenticationException` into `org.springframework.ldap.AuthenticationException`; tests should assert the exact exception class of your stack or the normalized error category at your adapter boundary.

Never retry wrong credentials in tests or production: retries can trigger account lockouts, add load, and mask user typos. During bind tests, **never log passwords or real DNs** in metric labels, traces, or logs. The constants in the sample code are dummy container-only secrets.

### 7.3. Modify and Indeterminate State

A successful modify test must:

1. Touch only the dummy entry seeded inside the container.
2. Target the exact expected DN.
3. Re-read the attribute via a separate query and compare.
4. Never auto-retry if a timeout occurs after sending modify: the server may have committed while the client lost the response.

To test idempotency or optimistic concurrency, add mechanisms/versioning supported by your server and schema. Passing as admin **does not** prove a least-privilege service account can perform the modify.

## 8. Testing Least-Privilege Permissions: Separate ACL Configuration Required

An OpenLDAP container running as admin DN makes fixture seeding easy, but **admin cannot validate application ACLs**. A least-privilege test suite must set up at least:

- **Service reader:** can search/lookup only required attributes under `ou=people`.
- **Service writer:** can modify only one attribute on approved test subtrees/entries.
- **Unauthorized identity:** cannot read sensitive attributes or modify out-of-scope entries.

You can pass LDIF/ACL config to the **test LDAP server** at container startup. ACL syntax varies by image and server, so never assume a default image includes these policies.

| ACL Test | Bind Identity | Operation | Expectation |
| --- | --- | --- | --- |
| A1 | Reader | Search `uid` under `ou=people` | Succeeds |
| A2 | Reader | Modify `description` | Permission denied |
| A3 | Restricted writer | Modify `description` on allowed test entry | Succeeds |
| A4 | Restricted writer | Modify `userPassword` or out-of-scope entry | Permission denied |
| A5 | Anonymous | Search sensitive attributes | Blocked per test ACL |
| A6 | Wrong password | Bind | Authentication failure |

**LDAP ACL note:** some directories hide forbidden entries/attributes by returning "not found" or omitting attributes instead of throwing `insufficientAccessRights`. Therefore, base assertions on the **configured policy and observed data state**, not just expecting result code 50 in every situation.

### 8.1. Upgrading Your Suite with ACL Tests

1. Create test LDIF with reader/writer accounts under a dedicated service OU.
2. Configure test server ACLs for specific targets and attributes.
3. Create separate `ContextSource`/`LdapTemplate` instances for reader or writer using their bind DNs/passwords.
4. Exercise allowed and forbidden reads/writes; re-read data with an authorized verification identity.
5. If a test alters ACLs, run it against a fresh container or reset configuration so other tests are unaffected.

Never grant reader/writer test accounts admin privileges just to make tests "green". If production ACLs run on Active Directory or another directory product, add a matching test environment to verify real semantics.

## 9. Testing LDAPS/StartTLS: Isolated Environments Still Must Verify TLS

The sample uses `ldap://...:389` in the lab container, **without verifying TLS**. To test connection security, build a **separate test suite** against a directory configured with valid TLS.

### 9.1. Components to Prepare

| Component | Role |
| --- | --- |
| Test CA / root certificate | Signs the lab LDAP server certificate |
| Server certificate | Includes SAN/hostname matching the endpoint used by the client |
| Server private key | Stays inside the test server/container, never inside the application |
| JVM truststore or test SSL context | Trusts only the prepared lab CA |
| LDAPS endpoint or StartTLS listener | Enforces TLS channel creation before binding |
| Client config | Disallows falling back to unencrypted binds |

Testcontainers often maps ports and hostnames differently from production DNS. If a certificate only lists SAN `ldap.example.org` while the JVM connects to `localhost` or another host name, hostname verification will fail. **Do not fix this by disabling hostname verification.** Instead, configure the test hostname/SAN and connection endpoint to match, or use a lab DNS network/alias with a valid certificate.

### 9.2. TLS Test Matrix

| Case | Condition | Expectation |
| --- | --- | --- |
| T1 | Test CA trusted by JVM, SAN matches | LDAPS handshake + bind/search succeeds |
| T2 | Untrusted CA | TLS handshake rejected |
| T3 | Expired / not-yet-valid certificate | New connection rejected by validation |
| T4 | SAN mismatches hostname | Hostname verification rejects |
| T5 | StartTLS succeeds | TLS upgrade completes **before** sending credentials |
| T6 | StartTLS unsupported or handshake fails | Fails closed; never performs unencrypted simple bind |
| T7 | Old TLS connection remains in pool after cert rotation | Probe opening a **new connection** detects new trust/certificate accurately |

**An important distinction:** changing `spring.ldap.urls` to `ldaps://...` does not automatically supply the right CA or truststore. For StartTLS, Spring LDAP setup depends on the authentication/context strategy and server; never assume an `ldap://` URL enables StartTLS automatically. Tests must confirm the handshake actually occurs and no credentials are sent before TLS.

## 10. Timeouts, Pooling, and Network Faults: Extending Integration Tests

An isolated server lets you simulate failures safely without affecting a real directory. However, routine test runs should focus on core business paths; fault injection and performance tests can live in a separate suite with overall timeouts and reliable cleanup.

### 10.1. Layered Timeouts

| Layer | Common Mechanism | Caveat |
| --- | --- | --- |
| TCP connect | JNDI `com.sun.jndi.ldap.connect.timeout`, milliseconds | Not a full-request deadline |
| LDAP response/read | JNDI `com.sun.jndi.ldap.read.timeout`, milliseconds | A multi-response search can exceed a single read timeout |
| Search | `SearchControls.setTimeLimit(ms)` | Search limit excludes full setup/conversion |
| Pool borrow | Configured pool borrow timeout | Not bounded by JNDI read timeout alone |
| Test method | JUnit `@Timeout` or build/CI timeout | May not interrupt blocking underlying I/O immediately |

Example JNDI configuration on `LdapContextSource` for a custom test setup:

~~~java
LdapContextSource source = new LdapContextSource();
source.setUrl(containerLdapUrl);
source.setBase("dc=example,dc=org");
source.setUserDn("cn=admin,dc=example,dc=org");
source.setPassword(testOnlyPassword);
source.setPooled(false);
source.setBaseEnvironmentProperties(java.util.Map.of(
        "com.sun.jndi.ldap.connect.timeout", "700",
        "com.sun.jndi.ldap.read.timeout", "1200"));
source.afterPropertiesSet();

LdapTemplate ldapTemplate = new LdapTemplate(source);
~~~

`containerLdapUrl` and `testOnlyPassword` come from the test container/fixture environment; **never place production endpoints here**. This snippet instantiates `LdapContextSource` directly outside Spring lifecycle management; inside `@SpringBootTest`, configure the test beans instead of creating duplicate context sources with unclear injection precedence.

### 10.2. Conditional Network Fault Tests

- **Container stopped before connect:** verify the failure is classified as a network error and tests do not hang indefinitely.
- **Proxy holds socket open and delays responses:** verify the read timeout triggers according to the provider in use.
- **Pool returns stale connection after idle:** exercise validation, eviction, and reconnect on your exact pool.
- **Unindexed filter search on dummy data:** observe latency and search limits, without extrapolating production capacity from lab timings.
- **Read-only retries:** use backoff, jitter, max attempts, and a deadline; every attempt must respect load limits.
- **Modify with lost response:** **never auto-retry**; inspect entry state explicitly.

You can place a fault-injecting proxy like Toxiproxy in front of the container in an advanced suite without crowding the smoke tests in Section 6. **Never use live ports or production firewalls** to induce errors.

### 10.3. Testing Pooling

Testing JNDI `setPooled(true)` and `PoolingContextSource` are two distinct scenarios. With an observable pool API, assert active/idle limits, borrow timeouts, and stale-connection eviction. Never infer from repeated successful searches that the pool actually reused contexts.

A solid pool test should include:

1. Bounded capacity and borrow wait time;
2. Concurrent client tasks borrowing connections;
3. Failures from dead or server-closed connections;
4. Assertions that connections are returned/evicted properly and never exceed configured bounds;
5. Finite test timeouts and executor/container cleanup afterward.

Do not spawn unbounded threads for "load testing". For StartTLS, separately verify compatibility between pooling and TLS lifecycle.

## 11. Layering Tests to Prevent Flakiness

A high-quality test suite usually spans multiple tiers:

| Tier | Purpose | When It Runs |
| --- | --- | --- |
| **Fast unit** | Validation, filter builders, error mapping, retry policies | Every commit |
| **Container smoke** | `ContextSource`, schema, bind, search, modify with OpenLDAP | PR/merge, Docker-enabled CI |
| **Security/TLS/ACL** | LDAPS/StartTLS, certificates, least privilege, negative tests | Sensitive PRs, security CI, pre-release |
| **Failure/pool** | Timeouts, retries, idle reconnect, connection churn | Scheduled pipeline or pre-release |
| **Staging compatibility** | Vendor/server and topology parity with production | Before upgrades, rotation, schema changes |
| **Performance/soak** | Saturation, p95/p99, pool utilization | Controlled test plans |

**Do not confuse stability with removing assertions.** Tests flake due to unready servers, closed ports, shared fixtures, overly tight timeouts, or starved containers. Fix the issue at the right boundary rather than sprinkling arbitrary `Thread.sleep(10000)` calls across tests.

### 11.1. Fixture Strategy

- Seed fixtures per test class/container and never share mutable data across classes.
- If multiple tests mutate the same entry, use **dedicated entries per case** or reset state before each case.
- Use fixed synthetic IDs inside a fresh container, never real user `uid` values.
- Rely on Testcontainers lifecycle cleanup; if CI loses Docker connectivity or kills processes, configure runner container cleanup and resource policies.
- When debugging failures, keep logs and dumps scrubbed of sensitive details; **never output raw LDAP entries, passwords, or JNDI BER traces**.

### 11.2. Anti-Patterns to Avoid

| Anti-Pattern | Consequence | Replacement |
| --- | --- | --- |
| Testing against staging or production LDAP | Writes corrupt live data | Testcontainers and dynamic endpoints |
| Mocking `LdapTemplate` and calling it integration | Fails to verify schema/bind/network | Add at least one real LDAP server test |
| Hard-coding URLs in shared `application.yml` | Risks connecting to wrong environment | `@DynamicPropertySource` or isolated test profile |
| Using admin to verify least-privilege ACLs | Misleading "green" result | Separate test accounts with explicit ACL policies |
| Disabling TLS verification for self-signed test certs | Masks certificate misconfigurations | Test CA/SAN/truststore properly |
| Catching all `Exception`s and returning empty lists | Hides network and auth failures | Classify errors; return empty only on valid searches |
| Retrying all LDAP writes after timeouts | Can apply changes twice | Inspect state / design idempotency |
| Running Testcontainers with `latest` Docker tag | Unpredictable CI drift | Pin image digest and update deliberately |
| Enabling `com.sun.jndi.ldap.trace.ber` in default CI logs | Can leak credentials and entry data | Log safe operation categories and error classes |
| Fixed `Thread.sleep` waiting for LDAP | Flaky and slows pipelines | Real readiness probes and finite timeouts |

## 12. Running in CI and Collecting Evidence

### 12.1. Commands to Run Tests

In a Maven project with Docker Engine ready and dependencies configured:

~~~bash
# Run only this test class; never run against a real directory.
mvn -Dtest=DirectoryIntegrationTest test

# Run the entire configured test suite.
mvn test
~~~

These commands are instructions for the learner's project environment; **this guide does not execute them on the assigned workspace**. If using Gradle, configure JUnit Platform and equivalent dependencies, then run the project's test task.

In CI, runners need Docker access or an organization-approved Testcontainers environment. Do not enable privileged containers if CI policy forbids it. Check CPU/RAM limits, image pull times, trusted registries, cleanup policies, and network egress rules.

### 12.2. Security Boundaries for Test Containers

- Never mount production credentials or host directories into an LDAP test container.
- Never expose lab LDAP ports to public networks; bind mapped ports only for authorized runners.
- Never allow anonymous writes or insecure TLS outside isolated labs.
- Never print dummy secrets or sensitive fixtures to console logs retained long-term.
- In multi-tenant CI environments, use properly isolated Docker daemons/runners and image scanning policies.
- A managed Docker container does not guarantee a secure directory configuration by itself; lifecycle, ACLs, and synthetic data must still be governed.

### 12.3. Evidence to Submit

Learners can present a brief report containing:

| Item | Evidence |
| --- | --- |
| Isolated server | Ephemeral Testcontainers container ID or redacted startup log |
| Dynamic config | Test URL obtained from mapped port; no production hosts |
| Fixtures | DIT diagram and required `objectClass`/attributes |
| Search | Alice result and zero-result case |
| Filter injection | Test cases with parentheses and wildcards returning no unintended entries |
| Bind | Positive/negative tests without logging passwords |
| Modify | Bob entry updated and verified on re-read |
| Security extensions | TLS/ACL matrix showing which cases ran vs. pending |
| Pipeline | Pass/fail results, duration, and cleanup behavior |
| Failure investigation | Root cause, fix, and regression test (if applicable) |

**Do not mark TLS/ACL as PASS merely because Section 6 tests succeeded**: that class intentionally used plain LDAP and admin to focus on core integration mechanics. The report must clearly separate **verified items** from **recommended extension tests**.

## 13. Advanced Exercises

### 13.1. Switching to LdapClient or ODM

Keep the same LDAP container and fixtures, and swap the access adapter:

- Use `LdapClient` to build queries with its safe fluent builder API.
- Use ODM to map `inetOrgPerson` entries to objects and verify attribute, DN, and `objectClass` mappings.
- Keep the exact same business-level assertions: find by uid, not-found, injection resistance, targeted updates, and error classification.

**Do not rewrite the entire fixture just to switch APIs** when expected directory behavior is unchanged. Keeping the scenarios constant across adapters lets you compare the new API objectively against `LdapTemplate`.

### 13.2. Adding Schema and objectClass Violation Tests

Add a case that attempts to create an entry missing a required attribute such as `sn` for `person/inetOrgPerson`, then assert OpenLDAP rejects it per schema. Use negative assertions against the real test server and verify no partial entry was added.

Another case can attempt to modify an attribute restricted by schema or ACL. Clearly distinguish **schema violation** from **access denied**; the two failures require different remediation.

### 13.3. Building a Time-Budget Test

Suppose a directory API has a 3-second budget. Design a fault-proxy test that injects latency into an LDAP search:

- `connect.timeout` e.g. 700 ms;
- `read.timeout` e.g. 1200 ms;
- `SearchControls.setTimeLimit` e.g. 900 ms;
- at most 2 retries for read-only calls, using backoff with jitter;
- verify the method does not start a new attempt when remaining budget is insufficient.

**Do not treat these timeouts as a strict guarantee of total elapsed time**: a single attempt can span multiple phases or responses. Measure end-to-end duration using a monotonic clock and distinguish LDAP provider timeouts from request/test deadlines.

### 13.4. Comparing Containers Against a Real Directory

Once the OpenLDAP suite is stable, an organization can maintain a **dedicated staging directory running the same product as production**, with matching certificates, ACLs, indexes, replication, and referrals. Run the standardized scenarios there **without touching production data**. This surfaces vendor/server differences that a basic OpenLDAP container cannot emulate.

## 14. Completion Checklist

- [ ] **Isolated** LDAP server whose lifecycle is managed by Testcontainers.
- [ ] `spring.ldap.urls` and credentials come from the container/test fixture; never point to a live server.
- [ ] Base DN, OU, `objectClass`, `cn`, `sn`, `uid`, and test credentials are valid.
- [ ] `LdapTemplate` is backed by a real `ContextSource` and executes searches over the network.
- [ ] Search by `uid` includes positive, zero-result, and filter-injection negative tests.
- [ ] Bind tests cover both valid and invalid credentials, and contexts are closed after use.
- [ ] Modify touches only the permitted lab entry and **re-reads** it to verify.
- [ ] Tests are order-independent, with no improperly shared mutable data.
- [ ] Readiness verified with a bounded LDAP operation if port-listening alone is unstable.
- [ ] Admin is never used to claim least-privilege ACLs work; dedicated ACL suite exists where needed.
- [ ] Plain LDAP in a container is never treated as proof of secure LDAPS/StartTLS; dedicated TLS tests exist.
- [ ] Pooling, timeouts, and retries have dedicated suites testing network faults and resource management.
- [ ] CI uses approved images and pinned versions, and cleans up containers afterward.
- [ ] Logs, metrics, and traces contain no user DNs, real LDAP filters, passwords, or sensitive entry attributes.
- [ ] PASS/FAIL report states executed cases, unimplemented cases, and mock-environment limitations.

**Conclusion:** an integration test proves real value when it traverses **Spring LDAP → network → isolated LDAP server → fixture data → assertions**. Testcontainers provides a reproducible environment for searches, binds, and modifications; extending it with TLS, ACL, pooling, and network-fault suites completes the safety evidence. By isolating both data and lifecycle, learners can exercise both success and failure scenarios without risking organizational directories.
