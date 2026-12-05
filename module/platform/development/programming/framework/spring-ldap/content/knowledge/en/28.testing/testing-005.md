# Seeding the DIT and Scenario-Specific Test Data

In **Spring LDAP**, an integration test is only reliable if the test directory holds **controlled, properly structured, and reproducible** data. The exact same `LdapTemplate.search(...)` query can return different results if the root DN changes, an entry lives at a different subtree depth, an `objectClass` is missing, or leftover data remains from a previous test. Therefore, **seeding the DIT** (Directory Information Tree) is part of designing test inputs rather than just adding a few entries to fill the directory.

This lesson in the **Testing** chapter of the **SPRING_LDAP** module covers how to design a sample directory tree, partition data by scenario, load it via Java or LDIF, verify it with a real `LdapTemplate`, and keep each test isolated. These principles apply whether the application uses `LdapTemplate`, `LdapClient`, or ODM for searching, authentication, and entry operations. TLS, pooling, access permissions, and production-server specifics still require verification in their respective dedicated environments.

## 1. What Is a DIT and Why Must Seed Data Reflect Directory Structure?

A **DIT** is a tree of LDAP entries. Each entry is identified by a **DN** (Distinguished Name); each component along the path is an **RDN** (Relative Distinguished Name). For example:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=an
│   ├── uid=binh
│   └── ou=contractors
│       └── uid=external
└── ou=groups
    └── cn=developers
```

The full DN of user `an` is:

```text
uid=an,ou=people,dc=example,dc=org
```

Meanwhile, `uid=an,ou=people` is the DN **relative to** `dc=example,dc=org`. With `LdapContextSource.setBase("dc=example,dc=org")`, many `LdapTemplate` APIs accept this relative DN; when seeding entries via the UnboundID SDK, you must provide the full DN.

A fixture must guarantee:

- Parent entries exist before child entries. For example, add `uid=an,ou=people,...` only after creating `ou=people,...`.
- DNs are unique and syntactically valid; special characters in RDN values must be escaped per DN syntax rules.
- Attributes match the schema: `person` requires `cn` and `sn`; `inetOrgPerson` typically adds `uid` and `mail`.
- Set only the values the test actually needs, while still including all required `objectClass` values and mandatory attributes.
- Include branches at **different depths** so tests catch mix-ups between `ONELEVEL_SCOPE` and `SUBTREE_SCOPE`.
- Synthetic data contains no real personal identifiers, real passwords, or copies of production directories.

**Why include branching?** If every entry sits directly under `ou=people`, a query using `ONELEVEL_SCOPE` can accidentally produce the same result as `SUBTREE_SCOPE`. Placing `uid=external` one level deeper makes that distinction testable.

## 2. Design Seeds per Scenario, Not One Giant "Sample Database"

Start from the test's **expected outcome**, then build the minimal DIT needed to prove that outcome. There are two layers of data:

1. **Immutable base fixture:** the naming context, foundational OUs, objectClasses, and mandatory structure.
2. **Scenario fixture:** users, groups, and attribute values tailored to a single test case.

| Scenario | Additional Entries to Seed | Meaningful Assertion |
| --- | --- | --- |
| Lookup by valid `uid` | One user with `uid`, `cn`, `sn` | Finds one DTO with the expected values |
| Not found | Do not add an entry with the queried `uid` | Returns an empty list |
| Optional attribute absent | Entry without `mail` | Mapper returns `null` or the contracted default value |
| Scoped search | One person placed under `ou=contractors,ou=people` | `ONELEVEL_SCOPE` misses it; `SUBTREE_SCOPE` finds it |
| User groups | A `groupOfNames` with `member` pointing to the user's DN | Reads exact member values; does not assume automatic group inference |
| Duplicate DN | Add an entry, then try adding the same DN again | Server rejects the duplicate entry |
| Update/delete | Entry with a test-owned DN | Reads back updated value; entry is gone after deletion |
| Schema violation | Entry missing a mandatory attribute or with invalid `objectClass` | Server returns an error when schema validation is enabled |
| Filter with special characters | `uid` contains or is queried with `*`, `(`, `)` | Builder escapes the value; does not broaden results unintentionally |
| Permissions/authentication | Test account with specific rights on a server with matching ACLs | Allows or denies according to the actual configured policy |

The fewer unrelated entries a test contains, the easier it is to diagnose failures. Do not pre-seed hundreds of users across every test and then assert results by relying on arbitrary LDAP search ordering.

## 3. Preparing UnboundID and Spring LDAP for Independent Tests

The examples use **Java 17+**, JUnit Jupiter (JUnit 5), `org.springframework.ldap:spring-ldap-core`, and `com.unboundid:unboundid-ldapsdk`. Use versions compatible with your project's dependency management. With Gradle:

```groovy
dependencies {
    implementation 'org.springframework.ldap:spring-ldap-core'
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testImplementation 'com.unboundid:unboundid-ldapsdk'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

The UnboundID In-Memory Directory Server speaks the real LDAP protocol over TCP, while storing data inside the JVM. In this example, each test creates a fresh server in `@BeforeEach` and shuts it down in `@AfterEach`. That incurs more startup overhead than sharing one server across the class, but in return test fixtures cannot interfere with each other.

```text
@BeforeEach
   │
   ├── Start server on 127.0.0.1:ephemeral-port
   ├── Seed dc=example,dc=org
   ├── Seed ou=people and ou=groups
   └── Create LdapContextSource + LdapTemplate
   │
   ▼
@Test
   │
   ├── Seed scenario-specific entries
   ├── Call real LdapTemplate
   └── Assert data returned by the server
   │
   ▼
@AfterEach
   └── Stop server and release resources
```

Distinguish between **direct seeding via the UnboundID SDK** and **business operations via Spring LDAP**. `server.add(...)` is a test fixture administration tool; it bypasses application credentials and the `LdapTemplate` execution path. When you want to verify the application's write or bind permissions, perform those operations through an LDAP client using the corresponding test credentials.

## 4. Complete Example: Seeding a Base DIT and Extending per Scenario

Create `src/test/java/com/example/ldap/ScenarioSeedIntegrationTest.java`. The code below starts a completely fresh directory for each test, seeds two base OUs, and then adds users or groups right inside each test method. DNs passed to the UnboundID SDK are full DNs; Spring LDAP's base is configured as `dc=example,dc=org`.

```java
package com.example.ldap;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import com.unboundid.ldap.listener.InMemoryDirectoryServer;
import com.unboundid.ldap.listener.InMemoryDirectoryServerConfig;
import com.unboundid.ldap.listener.InMemoryListenerConfig;
import com.unboundid.ldap.sdk.Attribute;
import com.unboundid.ldap.sdk.Entry;
import com.unboundid.ldap.sdk.LDAPException;
import com.unboundid.ldap.sdk.ResultCode;
import java.net.InetAddress;
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attributes;
import javax.naming.directory.SearchControls;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

class ScenarioSeedIntegrationTest {

    private static final String BASE = "dc=example,dc=org";
    private static final String PEOPLE = "ou=people," + BASE;
    private static final String GROUPS = "ou=groups," + BASE;

    private InMemoryDirectoryServer server;
    private LdapTemplate ldap;

    record User(String uid, String cn, String mail) {}

    @BeforeEach
    void setUp() throws Exception {
        InMemoryDirectoryServerConfig config =
                new InMemoryDirectoryServerConfig(BASE);

        // Do not expose the listener on external network interfaces.
        config.setListenerConfigs(
                InMemoryListenerConfig.createLDAPConfig(
                        "test-ldap",
                        InetAddress.getByName("127.0.0.1"),
                        0,
                        null
                )
        );
        config.addAdditionalBindCredentials(
                "cn=Directory Manager", "test-password");

        server = new InMemoryDirectoryServer(config);

        try {
            server.startListening();

            // Base fixture: create parent entries before child OUs.
            server.addEntries(
                    new Entry(BASE,
                            new Attribute("objectClass", "top", "domain"),
                            new Attribute("dc", "example")),

                    new Entry(PEOPLE,
                            new Attribute("objectClass", "top",
                                    "organizationalUnit"),
                            new Attribute("ou", "people")),

                    new Entry(GROUPS,
                            new Attribute("objectClass", "top",
                                    "organizationalUnit"),
                            new Attribute("ou", "groups"))
            );

            LdapContextSource source = new LdapContextSource();
            source.setUrl(
                    "ldap://127.0.0.1:" + server.getListenPort());
            source.setBase(BASE);
            source.setUserDn("cn=Directory Manager");
            source.setPassword("test-password");
            source.setPooled(false);
            source.afterPropertiesSet();

            ldap = new LdapTemplate(source);
        } catch (Exception e) {
            server.shutDown(true);
            throw e;
        }
    }

    @AfterEach
    void tearDown() {
        if (server != null) {
            server.shutDown(true);
        }
    }

    // Controlled test input, not a user-supplied DN.
    private static Entry person(
            String uid, String cn, String sn, String mail,
            String parentDn) {

        Entry entry = new Entry(
                "uid=" + uid + "," + parentDn,
                new Attribute("objectClass", "top", "person",
                        "organizationalPerson", "inetOrgPerson"),
                new Attribute("uid", uid),
                new Attribute("cn", cn),
                new Attribute("sn", sn)
        );

        if (mail != null) {
            entry.addAttribute("mail", mail);
        }
        return entry;
    }

    private static User mapUser(Attributes attributes)
            throws NamingException {
        javax.naming.directory.Attribute mail =
                attributes.get("mail");

        return new User(
                (String) attributes.get("uid").get(),
                (String) attributes.get("cn").get(),
                mail == null ? null : (String) mail.get()
        );
    }

    private List<User> findUsers(String uid, int scope) {
        return ldap.search(
                query()
                        .base("ou=people")
                        .searchScope(scope)
                        .where("uid").is(uid),
                (AttributesMapper<User>)
                        ScenarioSeedIntegrationTest::mapUser
        );
    }

    @Test
    void findsSeededUser() throws Exception {
        server.add(person(
                "an", "Nguyễn An", "Nguyễn",
                "an@example.org", PEOPLE));

        assertEquals(
                List.of(new User(
                        "an", "Nguyễn An", "an@example.org")),
                findUsers("an", SearchControls.SUBTREE_SCOPE)
        );
    }

    @Test
    void mapsMissingOptionalMailToNull() throws Exception {
        server.add(person(
                "binh", "Bình Trần", "Trần", null, PEOPLE));

        assertEquals(
                List.of(new User("binh", "Bình Trần", null)),
                findUsers("binh", SearchControls.SUBTREE_SCOPE)
        );
    }

    @Test
    void startsWithNoPersonEntriesInEveryTest() {
        List<User> users = ldap.search(
                query()
                        .base("ou=people")
                        .where("objectClass").is("inetOrgPerson"),
                (AttributesMapper<User>)
                        ScenarioSeedIntegrationTest::mapUser
        );

        assertTrue(users.isEmpty());
    }

    @Test
    void distinguishesOneLevelAndSubtree() throws Exception {
        String contractors = "ou=contractors," + PEOPLE;

        server.add(new Entry(contractors,
                new Attribute("objectClass", "top",
                        "organizationalUnit"),
                new Attribute("ou", "contractors")));

        server.add(person(
                "external", "External User", "User",
                null, contractors));

        assertTrue(findUsers(
                "external", SearchControls.ONELEVEL_SCOPE).isEmpty());

        assertEquals(
                List.of(new User("external", "External User", null)),
                findUsers("external", SearchControls.SUBTREE_SCOPE)
        );
    }

    @Test
    void groupFixtureReferencesAnExistingUserDn()
            throws Exception {

        server.add(person(
                "an", "Nguyễn An", "Nguyễn", null, PEOPLE));

        String memberDn = "uid=an," + PEOPLE;
        server.add(new Entry(
                "cn=developers," + GROUPS,
                new Attribute("objectClass", "top", "groupOfNames"),
                new Attribute("cn", "developers"),
                new Attribute("member", memberDn)
        ));

        List<String> members = ldap.search(
                query()
                        .base("ou=groups")
                        .where("cn").is("developers"),
                (AttributesMapper<String>) attributes ->
                        (String) attributes.get("member").get()
        );

        assertEquals(List.of(memberDn), members);
    }

    @Test
    void duplicateDnIsRejectedByServer() throws Exception {
        Entry original = person(
                "an", "Nguyễn An", "Nguyễn", null, PEOPLE);

        server.add(original);

        LDAPException error = assertThrows(
                LDAPException.class,
                () -> server.add(original)
        );

        assertEquals(
                ResultCode.ENTRY_ALREADY_EXISTS,
                error.getResultCode()
        );
    }

    @Test
    void filterValueDoesNotChangeFilterStructure()
            throws Exception {

        server.add(person(
                "an", "Nguyễn An", "Nguyễn", null, PEOPLE));

        // This string is a uid value, not LDAP filter syntax.
        assertTrue(findUsers(
                "an*)(uid=*", SearchControls.SUBTREE_SCOPE).isEmpty());
    }
}
```

### Reading Test Results According to the Seed Goal

- **`findsSeededUser`** proves that an entry with a valid DN and attributes is returned by the server and that the mapper correctly reads Unicode and email.
- **`mapsMissingOptionalMailToNull`** confirms that an absent `mail` attribute differs from a `mail` attribute holding an empty string. The mapper's rule here is to return `null` when absent.
- **`startsWithNoPersonEntriesInEveryTest`** proves that each test starts with only the base fixture, free of users added by other tests.
- **`distinguishesOneLevelAndSubtree`** verifies that the DIT structure is rich enough to differentiate search scopes.
- **`groupFixtureReferencesAnExistingUserDn`** confirms that a group entry has a `member` value pointing to a seeded user DN; this test does **not** prove automatic maintenance of a `memberOf` attribute.
- **`duplicateDnIsRejectedByServer`** verifies that adding an entry with a duplicate DN fails on the server.
- **`filterValueDoesNotChangeFilterStructure`** proves that input containing filter characters does not cause the query to match unintended entries when using the query builder.

Each of these tests gets its own server and stops it after the method finishes, so they do not depend on JUnit execution order. If you want to share a single server for speed, you need a **fixture reset mechanism between tests** that provides equivalent data isolation.

## 5. Using LDIF for Larger Fixtures and Grouping by Scenario

When there are many entries, using **LDIF** is easier to read and review than repeating dozens of `new Entry(...)` calls. Organize data sources by purpose:

```text
src/test/resources/ldap/
├── base.ldif
└── scenarios/
    ├── search-users.ldif
    ├── nested-users.ldif
    ├── group-membership.ldif
    └── invalid-schema.ldif
```

This is a **project file-organization convention**, not an LDIF `include` syntax. The server must be loaded by code in the right order, or given a pre-assembled valid LDIF snapshot; LDIF files themselves do not import other files.

Example `base.ldif`:

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: ou=groups,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups
```

Example `scenarios/search-users.ldif`:

```ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Nguyen
sn: Nguyen
mail: an@example.org

dn: uid=binh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: binh
cn: Binh Tran
sn: Tran
```

Example `scenarios/group-membership.ldif`:

```ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Nguyen
sn: Nguyen

dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=an,ou=people,dc=example,dc=org
```

**Important note:** Both scenario files above define the DN `uid=an,ou=people,...`. They are **mutually independent alternative fixtures** and must not be imported simultaneously into the same server unless redesigned to remove the duplicate DN. An `ENTRY_ALREADY_EXISTS` error during seeding indicates conflicting fixtures and should not be ignored.

With UnboundID, you can load a complete LDIF snapshot via:

```java
server.importFromLDIF(true, absoluteLdIfFilePath);
```

`true` means **clear all entries before importing**. If you first import `base.ldif` with `true`, and then import a scenario file also with `true`, the base is wiped and the scenario data may fail to load due to missing parent entries. Two safe approaches are:

1. Build a valid snapshot containing **base + a single scenario**, then import that snapshot once.
2. Import the base, then add scenario entries via the UnboundID SDK (for example `server.add(...)`/`server.addEntries(...)`) in parent-to-child order without resetting in between.

Never call `importFromLDIF(true, ...)` against a shared or production LDAP server. Clearing every entry is only appropriate on a **test server owned exclusively by the test suite**.

### Unicode Values and LDIF Syntax

In LDIF, values containing non-ASCII Unicode characters should be Base64-encoded using double-colon syntax. For example, a valid entry with `cn` equal to `Café` (`Q2Fmw6k=` is Base64 for UTF-8 `Café`):

```ldif
dn: uid=cafe,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: cafe
cn:: Q2Fmw6k=
sn: Cafe
```

This entry can be loaded once `ou=people` exists. In the Java code in Section 4, Unicode is passed directly through `new Attribute("cn", "Nguyễn An")` so manual LDIF encoding is unnecessary. When authoring LDIF files, make sure the value after `cn::` is the exact Base64 of the UTF-8 string.

## 6. Crafting Negative Data While Verifying the Right Failure

**Negative test** cases are the strongest reason to split fixtures by scenario. However, do not confuse a seeding error with a business-logic failure.

| Scenario | Appropriate Seeding Strategy | Expectation |
| --- | --- | --- |
| User not found | Do not create an entry with the queried `uid` | Query returns an empty list |
| Missing optional attribute | Create `inetOrgPerson` without `mail` | Mapper handles it per contract |
| Missing required `sn` attribute | Create a `person` entry without `sn` in a dedicated fixture | Server rejects it if schema checking is enabled |
| Invalid `objectClass` | Attempt to add an entry missing a required `objectClass` | Server reports the appropriate schema error |
| Invalid DN | Construct a DN from malformed input through the parser | Rejected before or upon sending the LDAP request |
| Duplicate DN entry | Re-add an existing DN | `ENTRY_ALREADY_EXISTS` |
| User in another branch | Place user under `ou=contractors` | Narrow base/scope search does not find it |
| No write permission | Use an unprivileged account on a server with ACLs | LDAP returns an authorization error |
| Query with special characters | Input contains `*`, `(`, `)`, or backslashes | Properly escaped; filter logic remains unchanged |

Some errors should be verified at **two layers**:

- In **mapper unit tests**, you can build `BasicAttributes` missing `cn` or containing an unexpected `byte[]` without an LDAP server. That tests the Java mapper's error policy.
- In **schema integration tests**, use a server with schema validation active and try inserting an invalid entry. If the server rejects it during seeding, assert that rejection as the expected outcome of the schema test; never place a broken fixture in a shared `@BeforeEach` where it causes every test to fail.

Every test should make clear **at which stage an error is expected**: fixture initialization, sending the LDAP request, result mapping, or business processing. Knowing the failure boundary makes diagnosis far more accurate.

### Do Not Simulate ACLs Using Simple Group Data

A `groupOfNames` entry containing `member` only proves that the group attribute data exists. It does **not automatically grant permissions** or guarantee that the server generates `memberOf` on the user. Membership overlays, ACLs, and authentication policies depend on server implementation and configuration. To test read/write permissions, use an environment with real ACLs and a low-privilege account rather than relying on the administrative seed account.

## 7. Reproducibility and State Isolation Between Tests

A common mistake is starting one server in `@BeforeAll` and letting every test mutate the same entries. When the suite runs in a different order or in parallel, one test can observe data left by another test and report false results.

Strategies:

| Strategy | Trade-off | When to Use |
| --- | --- | --- |
| Fresh server in `@BeforeEach`, re-seed base | Slower, but complete isolation | Small/medium suites, tests with frequent writes/deletes |
| Shared server, unique DNs per test + cleanup | Faster, but requires managing shared state | Tests that only add independent entries |
| Snapshot/restore or LDIF re-import between tests | Reset overhead and requires ensuring clean server state | Large fixtures needing deterministic state |
| Dedicated container/server per test class | Reflects specific server implementation; slower startup | Integration tests with OpenLDAP or other servers |
| Shared CI/staging test server | Risk of collisions under parallel runs | Only with clear DN namespaces, permissions, and cleanup procedures |

If multiple tests share one server, apply these practices:

1. Define a **dedicated namespace** per test, such as a separate OU or suffix if the server supports it.
2. Use unique DNs for created/deleted entries, generated from a stable test ID or `UUID`.
3. Use `try/finally` to remove entries even when assertions fail.
4. Do not depend on the entry order returned by the LDAP server; compare as sets unless explicit sorting is requested.
5. Do not let parallel tests modify the same group or the same user account.
6. Verify that the server is ready, the base DN exists, and the expected baseline entries are present **before running scenario assertions**.

**Caution with `UUID`:** Random IDs avoid DN collisions, but make exact test failures harder to reproduce verbatim. Log non-sensitive generated IDs in test output, or use fixed IDs when running against a fresh server per test. For read-only tests, fixed fixtures are usually easier to debug.

## 8. Connection to `LdapTemplate`, `LdapClient`, and ODM

For **`LdapTemplate`** or **`LdapClient`**, seeded data is what lets you verify that queries return the right entries for a given filter, base, and scope. Different APIs can reuse the same DIT model as long as their mappings and search scopes align.

For **ODM** (Object Directory Mapping), seed entries to match the annotations and schema defined by the entity:

- `@Entry`/objectClasses must match the `objectClass` values on the entry.
- `@Id` and the DN must align on base and RDN structure.
- `@Attribute` must match the LDAP attribute names and value representation (single vs. multi-valued).
- When testing update/delete operations, use dedicated entries so you do not corrupt data for other scenarios.

For authentication, TLS, and pooling, seeding the DIT only addresses **directory data**. Authentication tests require dummy accounts and passwords compatible with the server; TLS tests require a TLS listener, test certificates, and a client truststore; pooling tests must exercise context borrowing/closing under load and real connection faults. You cannot conclude those mechanisms work merely because a seeded entry was found.

## 9. Troubleshooting Common Fixture Issues

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| `NO_SUCH_OBJECT` or `NameNotFoundException` | Parent entry not seeded yet; wrong base DN | Create parents first and distinguish full DNs from relative DNs |
| `OBJECT_CLASS_VIOLATION` | Missing `sn`/`cn`, invalid `objectClass` | Align the fixture with the schema |
| `ENTRY_ALREADY_EXISTS` | Two scenarios define the same DN | Pick one scenario or change the DN |
| User not found even though entry exists | Wrong search base, scope, filter, or `uid` | Compare the actual DIT against the query |
| Tests pass individually but fail as a suite | Shared state, missing cleanup, parallel execution | Isolate servers/namespaces or reset between tests |
| Second LDIF import wipes earlier data | Calling `importFromLDIF(true, ...)` multiple times | Import one complete snapshot or add entries via API |
| Group search succeeds but permissions remain wrong | Membership is not linked to ACLs; test server differs from production | Test on a server with real ACL configuration |
| Unicode corrupted on LDIF import | Invalid file encoding or Base64 | Generate valid UTF-8 LDIF and inspect stored values after import |
| CI cannot connect to server | Hardcoded port in use, wrong listener interface, server not ready | Use port 0, loopback, and a proper readiness check |

When troubleshooting, inspect the **full DN path of loaded entries**, OU hierarchy, attribute list, `ContextSource` base configuration, and the filter sent to the server. Never adjust assertions to match leftover state: fix the root cause making the fixture non-deterministic.

## 10. Exercises and Completion Criteria

1. Extend the DIT with `ou=service-accounts`. Write a test that searches only under `ou=people` and asserts that service accounts do not appear.
2. Create a scenario with `uid=an` under `ou=people` and another user under `ou=contractors`. Test `ONELEVEL_SCOPE` and `SUBTREE_SCOPE` with the same filter.
3. Create one scenario missing `mail` and another with `mail` set to an empty string (if allowed by the schema), and distinguish them in the mapper.
4. Seed two groups with multi-valued `member` attributes; write a test asserting the set of member DNs without relying on order.
5. Put the base fixture and each scenario into LDIF files. Verify that importing them multiple times neither wipes the base accidentally nor adds duplicate DNs.
6. Write a test that updates and deletes an entry created by the test itself, using `finally` for cleanup. Run the test class repeatedly in different orders.
7. If your target environment is OpenLDAP or Active Directory, compare the schemas, attributes, and authorization rules that the UnboundID fixture cannot accurately emulate.

**Completion criteria:** Learners can explain DIT, DN, and RDN; distinguish base fixtures from scenario fixtures; seed valid entries with parent–child relationships using Java or LDIF; test searches, scopes, optional attributes, groups, and DN/schema errors; and keep every Spring LDAP integration test's data reproducible, isolated, and safely cleaned up.
