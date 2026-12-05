# Embedded LDAP Server for Integration Testing

In **Spring LDAP**, unit tests can call `AttributesMapper` directly or mock `ContextSource` to verify how `LdapTemplate` makes JNDI calls. However, those tests do not tell you whether an **LDAP server** actually understands the filter, resolves the DN, applies the search scope, validates the schema, and processes entry operations. To verify the path from Java code to the directory, you need **integration tests** with a working LDAP server.

A suitable solution in development environments is an **embedded LDAP server**: an LDAP server running within the test process or lifecycle, initialized with fixture data, listening on a temporary port, and stopped after the tests finish. This lesson uses the **UnboundID In-Memory Directory Server** with Spring Boot and JUnit 5 to demonstrate how to test `LdapTemplate`, searches, DNs, filters, and entry writes. This is part of safe directory-access testing in the **SPRING_LDAP** module, alongside `ContextSource` configuration, authentication, TLS, pooling, error handling, `LdapClient`, and ODM.

## 1. How Is Embedded LDAP Different from Mocks?

```text
                  Unit test with mocks               Integration test with embedded LDAP

  Real Repository / Service                          Real Repository / Service
             │                                                  │
             ▼                                                  ▼
       Real LdapTemplate                                  Real LdapTemplate
             │                                                  │
             ▼                                                  ▼
Mocked ContextSource / DirContext                     Real LdapContextSource
             │                                                  │
             ▼                                                  ▼
     Fake SearchResult                              TCP loopback: random port
                                                                │
                                                                ▼
                                                    Real in-memory LDAP server
                                                                │
                                                                ▼
                                                   Fixture-based entries and schema
```

Mocks are useful for verifying **the parameters sent** and application branches. Embedded LDAP additionally verifies that components can actually connect, bind, search, read/write data, and convert results from JNDI into Java objects.

| Scope | Mock `ContextSource`/`DirContext` | Embedded LDAP |
| --- | --- | --- |
| `AttributesMapper` mapping | Yes | Yes |
| `LdapTemplate` calls build the right base/filter/scope | Verifies the call | Verifies execution result |
| Server parses filter and executes search | No | Yes |
| Entry access by DN, objectClass, and attributes | Simulated | Yes |
| `bind`, `modify`, `unbind` operations | Simulated calls | Can be tested end-to-end |
| Authentication with test accounts | Does not verify real bind | Can be tested |
| Active Directory compatibility, real ACLs, production TLS/pooling | No | **Not guaranteed** |

The UnboundID in-memory server is a convenient LDAP implementation for integration tests. It is not a complete replica of every production LDAP server; in particular, you must not assume that Active Directory policies, OpenLDAP overlays, ACLs, referrals, custom matching rules, or production TLS behave identically.

## 2. Preparing Dependencies and Test Configuration

The examples use **Java 17+**, Spring LDAP via Spring Boot, JUnit Jupiter, and the UnboundID LDAP SDK. Code is placed in package `com.example.ldap`. In a project using Spring Boot dependency management, Gradle can declare:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-ldap'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'com.unboundid:unboundid-ldapsdk'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

If the project uses Maven, the corresponding dependencies are `spring-boot-starter-data-ldap`, `spring-boot-starter-test` (`test` scope), and `com.unboundid:unboundid-ldapsdk` (`test` scope). Versions must be compatible with the Spring Boot BOM or your project's dependency management.

Some Spring Boot versions support automatically starting an embedded LDAP server when UnboundID is on the classpath and `spring.ldap.embedded.*` properties are configured. The examples below assume you are using a version with this configuration mechanism; if you use plain Spring LDAP or a Boot version that no longer supports it, you can instantiate `InMemoryDirectoryServer` yourself in the JUnit lifecycle (Section 7).

### Configuring a Dedicated Profile for Integration Tests

Create `src/test/resources/application-test.yml`:

```yaml
spring:
  ldap:
    base: dc=example,dc=org
    username: cn=Directory Manager
    password: test-admin-password
    embedded:
      base-dn: dc=example,dc=org
      ldif: classpath:ldap/people.ldif
      port: 0
      credential:
        username: cn=Directory Manager
        password: test-admin-password
```

What each part means:

- `embedded.base-dn` declares the naming context of the test server: `dc=example,dc=org`.
- `embedded.ldif` points to the sample data loaded when the server starts.
- `embedded.port: 0` requests an **ephemeral port**, preventing port collisions across runs and in CI.
- `ldap.base` is the base for DNs passed to `LdapTemplate`. Therefore, `ou=people` in a query is resolved under `dc=example,dc=org`.
- The `credential` fields create a test bind account in the embedded server; `ldap.username/password` configure `LdapContextSource` to use those credentials. These are **dummy test-only credentials**; never reuse them in production.

Do not set `spring.ldap.urls` pointing to a corporate server in this test profile. Production connection settings must not override the embedded configuration. When using `@ActiveProfiles("test")`, resources and connection settings must resolve according to the test profile.

> **Version note:** Embedded configuration keys are a convenience provided by Spring Boot, not an API of `spring-ldap-core` itself. When upgrading Boot versions, check the corresponding configuration documentation and verify that tests actually start the embedded server before trusting the results.

## 3. Defining LDAP Data from LDIF

LDIF (**LDAP Data Interchange Format**) describes entries via DNs and attributes. Create `src/test/resources/ldap/people.ldif`:

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Nguyen
sn: Nguyen
mail: an@example.org
userPassword: test-user-secret

dn: uid=binh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: binh
cn: Binh Tran
sn: Tran
mail: binh@example.org
userPassword: another-test-secret

dn: ou=contractors,ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: contractors

dn: uid=external,ou=contractors,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: external
cn: External User
sn: User
mail: external@example.org
```

The resulting entry tree after loading:

```text
dc=example,dc=org
└── ou=people
    ├── uid=an
    ├── uid=binh
    └── ou=contractors
        └── uid=external
```

To ensure LDIF loads reliably:

1. Parent entries must appear before child entries; DNs must be unique.
2. Required attributes must satisfy `objectClass`: `person` requires `cn` and `sn`.
3. Separate entries with a blank line; avoid extra whitespace in attribute names.
4. In standard LDIF, values containing non-ASCII Unicode characters or certain special characters must be **Base64**-encoded using `cn:: <base64-utf8>`. The example above uses ASCII names so the fixture is encoding-independent on import.
5. Use dummy data only. Never put real accounts, emails, or passwords in test fixtures.

This fixture intentionally places an entry two levels deep under `ou=people` to reveal the difference between `ONELEVEL_SCOPE` and `SUBTREE_SCOPE`. Adding a nested entry is important: if every user lived directly under `ou=people`, a scope test could pass even if the code accidentally switched to the wrong search scope.

## 4. Testing Searches with `LdapTemplate` and a Real Server

In a Spring Boot application with LDAP auto-configuration enabled, `LdapTemplate` can be injected into a test class as a real bean. Use `@SpringBootTest` to start the context and `@ActiveProfiles("test")` to load the LDIF and connect to the embedded server.

Create `src/test/java/com/example/ldap/EmbeddedLdapIntegrationTest.java`:

```java
package com.example.ldap;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import javax.naming.directory.Attributes;
import javax.naming.directory.SearchControls;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("test")
class EmbeddedLdapIntegrationTest {

    @Autowired
    private LdapTemplate ldapTemplate;

    record Person(String uid, String fullName, String email) {}

    private static Person mapPerson(Attributes attributes)
            throws javax.naming.NamingException {
        return new Person(
                (String) attributes.get("uid").get(),
                (String) attributes.get("cn").get(),
                (String) attributes.get("mail").get()
        );
    }

    @Test
    void findsUserByUidAndMapsAttributes() {
        List<Person> found = ldapTemplate.search(
                query()
                        .base("ou=people")
                        .searchScope(SearchControls.SUBTREE_SCOPE)
                        .where("uid").is("an"),
                (AttributesMapper<Person>)
                        EmbeddedLdapIntegrationTest::mapPerson
        );

        assertEquals(
                List.of(new Person("an", "An Nguyen", "an@example.org")),
                found
        );
    }

    @Test
    void returnsEmptyListForUnknownUid() {
        List<String> found = ldapTemplate.search(
                query()
                        .base("ou=people")
                        .where("uid").is("unknown"),
                (AttributesMapper<String>) attributes ->
                        (String) attributes.get("uid").get()
        );

        assertTrue(found.isEmpty());
    }

    @Test
    void distinguishesOneLevelFromSubtreeSearch() {
        List<String> oneLevel = ldapTemplate.search(
                query()
                        .base("ou=people")
                        .searchScope(SearchControls.ONELEVEL_SCOPE)
                        .where("uid").is("external"),
                (AttributesMapper<String>) attributes ->
                        (String) attributes.get("uid").get()
        );

        List<String> subtree = ldapTemplate.search(
                query()
                        .base("ou=people")
                        .searchScope(SearchControls.SUBTREE_SCOPE)
                        .where("uid").is("external"),
                (AttributesMapper<String>) attributes ->
                        (String) attributes.get("uid").get()
        );

        assertTrue(oneLevel.isEmpty());
        assertEquals(List.of("external"), subtree);
    }

    @Test
    void treatsFilterCharactersAsAValueNotAsFilterSyntax() {
        List<String> found = ldapTemplate.search(
                query()
                        .base("ou=people")
                        .where("uid").is("an*)(uid=*"),
                (AttributesMapper<String>) attributes ->
                        (String) attributes.get("uid").get()
        );

        assertTrue(found.isEmpty());
    }
}
```

### What These Four Tests Actually Prove

- **Results and mapping:** Spring LDAP connects to the server, executes a search under the base DN, receives `Attributes`, and builds `Person` objects. If the DN is wrong, the filter is wrong, an attribute is missing, or mapping fails, the test fails.
- **No results:** The server returns an empty result set and `LdapTemplate` returns an empty list for a non-existent `uid`.
- **Scope:** With `ONELEVEL_SCOPE`, the server searches only direct children of `ou=people`; with `SUBTREE_SCOPE`, the server also traverses `ou=contractors` and finds `uid=external`.
- **Filter escaping:** Input containing `*`, `(`, and `)` is treated as the value of `uid` when using `LdapQueryBuilder`. It is not interpreted as a new LDAP filter expression.

The difference from mock tests is that these assertions rely on **results computed by an actual LDAP server**, not a fixed list programmed into Mockito. Even so, the tests still only reflect the **implementation and schema of the embedded server** in use.

## 5. Testing Entry Lifecycle: Create, Read, Delete

Integration tests should also cover at least one write operation. Using a unique DN per run prevents collisions between tests. Tests must clean up data even when an assertion fails.

Add these imports to the same `EmbeddedLdapIntegrationTest` class:

```java
import java.util.UUID;
import javax.naming.ldap.LdapName;
import javax.naming.directory.Attribute;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
```

Then add the following method to the class:

```java
@Test
void createsFindsAndDeletesEntry() throws Exception {
    String uid = "it-" + UUID.randomUUID();
    LdapName dn = new LdapName("uid=" + uid + ",ou=people");

    BasicAttributes attributes = new BasicAttributes(true);
    Attribute objectClasses = new BasicAttribute("objectClass");
    objectClasses.add("top");
    objectClasses.add("person");
    objectClasses.add("organizationalPerson");
    objectClasses.add("inetOrgPerson");

    attributes.put(objectClasses);
    attributes.put("uid", uid);
    attributes.put("cn", "Integration Test");
    attributes.put("sn", "Test");

    ldapTemplate.bind(dn, null, attributes);

    try {
        List<String> found = ldapTemplate.search(
                query()
                        .base("ou=people")
                        .where("uid").is(uid),
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("uid").get()
        );

        assertEquals(List.of(uid), found);
    } finally {
        ldapTemplate.unbind(dn);
    }

    List<String> afterDelete = ldapTemplate.search(
            query()
                    .base("ou=people")
                    .where("uid").is(uid),
            (AttributesMapper<String>) attrs ->
                    (String) attrs.get("uid").get()
    );

    assertTrue(afterDelete.isEmpty());
}
```

In JNDI, `bind(Name, Object, Attributes)` creates an entry with the given DN and attributes. Next, the search finds the new `uid`, `unbind(Name)` deletes the entry, and the final search returns no results. Using a random DN reduces collisions across repeated or parallel runs; `finally` reduces the chance of leaving leftover data behind.

**Limitation:** If `bind(...)` fails due to schema rules or insufficient permissions on the bind account, that is a configuration or input issue to investigate—do not swap in a mocked `DirContext` just to make the test pass. In real systems, many directories restrict write permissions via ACLs; the UnboundID in-memory server is not evidence that production ACLs are configured correctly.

To test updating attributes, you can use `ldapTemplate.modifyAttributes(...)` with JNDI `ModificationItem`s, then read the value back using `search` or `lookup`. Restore the original value in a `finally` block or create a dedicated entry solely for that test case.

## 6. Isolating Fixtures for Deterministic Results

Embedded LDAP is typically started per **Spring ApplicationContext**. Spring Test may cache the context across test methods or classes; data written to the server persists until the context is destroyed, the server is restarted, or the fixture is reset.

| Scenario | How to Handle |
| --- | --- |
| Read-only tests | Use an immutable LDIF; the server can be reused |
| Tests creating entries | Unique DN names, deleted in `finally` |
| Tests modifying existing entries | Save values before modifying and restore afterward, or create a dedicated fixture |
| Tests deleting seed entries | Reload the fixture or use a separate context/server; avoid order dependence |
| Multiple test classes running in parallel | Ephemeral port `port: 0`; avoid sharing mutable entries |
| Need a full state reset | Create a new ApplicationContext/server or re-import LDIF by test design |
| Test fails mid-execution | Cleanup via `finally`; inspect leftover data and server logs |

Do not rely on JUnit execution order so that a later test modifies data created by an earlier test. Nor should one test break the base structure `dc=example,dc=org` or `ou=people`, causing cascading failures across all other tests.

When Spring Test context caching causes write tests to conflict, you can use `@DirtiesContext` at an appropriate level to force a fresh context. However, this is fairly expensive; prefer isolated fixtures and explicit cleanup first.

## 7. Using Plain Spring LDAP Without Spring Boot

Embedded LDAP does not strictly depend on Spring Boot. Projects using only `spring-ldap-core` can control the UnboundID server directly inside JUnit 5. Workflow:

1. Initialize `InMemoryDirectoryServerConfig` with a naming context such as `dc=example,dc=org`.
2. Configure an LDAP listener on port 0, along with a test-only bind account.
3. Create `InMemoryDirectoryServer`, call `startListening()`, then load the LDIF fixture.
4. Create `LdapContextSource` with URL `ldap://127.0.0.1:<actual-port>`, base DN, and test credentials; call `afterPropertiesSet()`.
5. Create `LdapTemplate` from `LdapContextSource` and run the integration tests shown above.
6. Stop the server with `shutDown(true)` and destroy the context source at the end of the test lifecycle.

Example basic setup when the fixture is at `src/test/resources/ldap/people.ldif`:

```java
InMemoryDirectoryServerConfig config =
        new InMemoryDirectoryServerConfig("dc=example,dc=org");

config.addAdditionalBindCredentials(
        "cn=Directory Manager", "test-admin-password");
config.setListenerConfigs(
        InMemoryListenerConfig.createLDAPConfig("test", 0));

InMemoryDirectoryServer server = new InMemoryDirectoryServer(config);
server.startListening();
server.importFromLDIF(true, "src/test/resources/ldap/people.ldif");

LdapContextSource source = new LdapContextSource();
source.setUrl("ldap://127.0.0.1:" + server.getListenPort());
source.setBase("dc=example,dc=org");
source.setUserDn("cn=Directory Manager");
source.setPassword("test-admin-password");
source.afterPropertiesSet();

LdapTemplate ldapTemplate = new LdapTemplate(source);

// ... run tests with ldapTemplate ...

source.destroy();
server.shutDown(true);
```

Related imports:

```java
import com.unboundid.ldap.listener.InMemoryDirectoryServer;
import com.unboundid.ldap.listener.InMemoryDirectoryServerConfig;
import com.unboundid.ldap.listener.InMemoryListenerConfig;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;
```

Here, `InMemoryListenerConfig.createLDAPConfig("test", 0)` tells the listener to use an ephemeral port; after `startListening()`, `getListenPort()` returns the actual assigned port. The snippet above is a lifecycle skeleton; in real tests, move initialization into `@BeforeAll` and stop the server and destroy the context source in `@AfterAll` or a JUnit extension so resources are released even when tests fail. The `src/test/resources/...` path should also be resolved to a readable path in the test execution environment instead of relying on the working directory if your build tool configures it differently.

## 8. Safe Testing: What Embedded LDAP Cannot Conclude

An integration test with embedded LDAP is stronger than mocks at exercising the protocol and search execution, but it **does not fully represent a production environment**.

### Authentication and Access Permissions

You can test an account with `userPassword` in the fixture using Spring LDAP's authentication APIs, but if production uses Active Directory, SASL, an LDAP proxy, or lockout policies, you must test separately against a compatible environment. A successful `bind` against an in-memory server does not prove that the production account has the proper permissions to read or modify entries.

### TLS, Pooling, and Network

This lesson's example uses plain LDAP over `127.0.0.1` to avoid external dependencies and does not configure TLS. Therefore, it does **not** verify certificate trust, hostname verification, StartTLS/LDAPS, timeouts, firewall traversal, or connection pool behavior. For those requirements, use an integration or staging environment configured with TLS and pooling matching production, using dedicated test credentials.

### Schema, Filters, and Server Compatibility

LDAP filter syntax and JNDI operations can be verified with an embedded server, but specialized matching rules, operational attributes, LDAP extensions/controls, and result sorting behavior may vary across servers. Test those specific behaviors against your target server. In particular, never rely on the ordering of an LDAP result set unless the application explicitly requests sorting.

### Error Handling and Recovery

A simple in-memory server cannot thoroughly validate connection-drop branches, session expiration, certificate errors, referrals, or server resource limits. Exception-handling branches at the service layer can still be tested with mocks; resilience against connection failures should be tested in an environment capable of injecting controlled faults.

## 9. Running Tests and Common Troubleshooting

Run the test on its own once dependencies, fixtures, and profile are ready:

```bash
./gradlew test --tests "com.example.ldap.EmbeddedLdapIntegrationTest"
```

Or with Maven:

```bash
./mvnw -Dtest=EmbeddedLdapIntegrationTest test
```

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| ApplicationContext fails to start | Embedded auto-configuration not active, missing UnboundID, or conflicting connection properties | Check dependencies, test profile, and `spring.ldap.embedded.*` properties |
| `NameNotFoundException` | Missing parent entry, wrong base DN, passing a full DN to an API expecting a relative DN | Compare `ldap.base`, DN tree in LDIF, and query |
| `InvalidNameException` | Invalid DN or improperly escaped characters | Build/compare DNs with `LdapName` or `LdapNameBuilder` |
| `AuthenticationException` | Test username/password differs from embedded server credentials | Check `ldap.username/password` and `embedded.credential.*` pairs |
| LDIF import fails | Invalid schema, missing `sn` or `cn`, parent entry not yet created | Read the import error and fix the offending entry |
| Unexpected search results | Wrong scope, base DN, or filter | Use a fixture that distinguishes `ONELEVEL_SCOPE` and `SUBTREE_SCOPE` |
| Repeated runs fail with entry already exists | Write test did not clean up; cached context reuses server | Generate a unique DN and delete it in `finally` |
| Port already in use | Fixed port chosen when multiple suites run | Use port 0 and read the dynamically assigned port |

When diagnosing failures, inspect the **root cause** of the Spring LDAP/JNDI exception first, especially for schema or DN errors. Swapping a failing integration test to a mock just to make it pass defeats the purpose of integration testing, which is to uncover mismatches between the application and the server.

## 10. Practice Exercises

1. Create a fixture for `ou=teams` and an entry with a multi-valued `member` attribute. Write a test verifying that searching the group returns the expected list of member DNs.
2. Change a query from `SUBTREE_SCOPE` to `ONELEVEL_SCOPE` and observe the test for `uid=external` fail.
3. Add a `modifyAttributes(...)` test that updates `mail` on a newly created entry, reads it back, and then deletes the entry in `finally`.
4. Omit a required attribute in a separate fixture to observe the server reporting a schema error (when schema validation is enabled), instead of only checking mapper errors.
5. Run the tests repeatedly and in parallel in CI. Resolve any DN or port collisions if they occur.
6. List every aspect of your application that depends on a real LDAP server—bind, ACLs, custom schema, referrals, TLS, timeouts, and pooling—and identify which tests must run in a production-like environment.

**Completion criteria:** Learners can start an embedded LDAP server with LDIF data, connect using a real `LdapContextSource`/`LdapTemplate`, run search and create/delete tests with proper cleanup, accurately distinguish DNs, base DNs, and scopes, and identify the limitations that require further verification against the operational LDAP server.
