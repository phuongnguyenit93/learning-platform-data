# UnboundID or an LDAP-Compatible Test Server

When developing with **Spring LDAP**, tests for `AttributesMapper` or a mocked `ContextSource` verify Java logic quickly, but they do not verify whether a real server accepts your DNs, schemas, filters, search operations, and entry updates. To test the path through `LdapTemplate`, `LdapClient`, or ODM, you need a **dedicated LDAP server for testing**. Two common approaches are running the **UnboundID In-Memory Directory Server** directly inside the JVM or running a compatible LDAP server, such as OpenLDAP, in a container or test environment.

This lesson belongs to the **Testing** chapter of the **SPRING_LDAP** module. The focus is on **choosing the right test server**, configuring an integration test with Java 17+, Spring LDAP, and JUnit 5, controlling data/schemas, and accurately understanding the boundaries of test results. Advanced requirements around authentication, TLS, pooling, authorization, and error handling must be tied to the actual server implementation running in production.

## 1. Choosing a Test Server Based on What You Want to Prove

An LDAP integration test typically traverses the following layers:

```text
JUnit 5
   │
   ▼
Application repository / service
   │
   ▼
LdapTemplate / LdapClient / ODM
   │
   ▼
LdapContextSource (JNDI)
   │
   ▼
TCP + LDAP protocol
   │
   ▼
Test server + schema + fixture data
   │
   ▼
Results, LDAP errors, or entry changes
```

What matters most is not the name of the server library, but **how closely test behavior needs to match the target environment**.

| Approach | Strengths | Key Limitations | Best Suited For |
| --- | --- | --- | --- |
| **UnboundID In-Memory Directory Server** | Starts and stops inside the JVM; dynamic port; creates entries via Java or LDIF; runs fast in CI | Does not fully simulate Active Directory specifics, OpenLDAP overlays, or real access control | Integration tests for DNs, filters, search scopes, bind, mapping, basic CRUD |
| **Apache Directory Server (ApacheDS)** | Java-based LDAP server that can run as a test process/server; has its own schema and execution behavior | Test setup and administration are usually more complex than a small in-memory server | Testing against another LDAP implementation; protocol compatibility |
| **OpenLDAP via container** | Uses the real OpenLDAP implementation; can configure schemas, ACLs, and overlays similar to the target environment | Requires a container runtime; image, startup, and data import must be managed | Applications deployed against OpenLDAP |
| **389 Directory Server / OpenDJ / matching LDAP server via container or VM** | Tests server-specific behaviors directly | Higher environment, configuration, and maintenance cost | Applications depending on server-specific mechanisms |
| **Active Directory in an isolated test domain** | Verifies real AD schemas, bind behavior, group membership, and AD-specific features | Not an embedded server; requires dedicated infrastructure and data reset procedures | Applications deployed against Active Directory |
| **Mock `ContextSource` or `LdapOperations`** | Very fast; tests handling branches and errors under full control | Does not execute LDAP protocol or server-side filters | Unit tests; does not replace integration tests |

**Selection rule:** use UnboundID as a fast integration test layer when your application relies only on standard LDAP capabilities; add a server matching production whenever you have constraints around custom schemas, ACLs, matching rules, LDAP controls, referrals, TLS, or specific connection parameters.

Testcontainers is only a **container lifecycle management** tool, not an LDAP server. When using Testcontainers, you must pick an image for a specific server and know how to configure it, load data, and check readiness for that image.

## 2. What Is the UnboundID In-Memory Directory Server?

The `com.unboundid:unboundid-ldapsdk` library provides `InMemoryDirectoryServerConfig`, `InMemoryListenerConfig`, and `InMemoryDirectoryServer`. The server runs in the JVM, accepts LDAP clients over a TCP port like a real server, and executes LDAP operations against in-memory data.

Commonly used APIs:

| API | Role |
| --- | --- |
| `InMemoryDirectoryServerConfig(baseDn)` | Declares one or more naming contexts |
| `config.setListenerConfigs(...)` | Chooses the listen address and TCP port |
| `config.addAdditionalBindCredentials(dn, password)` | Creates credentials for binding in tests |
| `new InMemoryDirectoryServer(config)` | Creates an LDAP server instance |
| `server.startListening()` | Starts the listener |
| `server.getListenPort()` | Gets the actual TCP port when using a dynamic port |
| `server.add(...)` / `server.addEntries(...)` | Loads fixture data |
| `server.importFromLDIF(...)` | Imports data from LDIF |
| `server.shutDown(true)` | Stops the listener and closes active connections |

**Use port 0** so the OS picks a free port, making repeated or parallel test runs more reliable. If code should restrict the listener to the local machine, specify `127.0.0.1` in the configuration instead of relying on defaults that may listen on all network interfaces.

UnboundID is well suited for testing LDAP interactions within a single JVM; however, a passing test only confirms that the application interacts properly with **the current server and fixture**. For example, binding with a test account does not by itself prove that the production account has permission to modify entries in OpenLDAP or Active Directory.

## 3. Setting Up a Minimal Test Project

The example below uses Spring LDAP Core directly, without Spring Boot or `@SpringBootTest`. It requires Java 17+, JUnit Jupiter, and the UnboundID LDAP SDK.

With Gradle and dependency management already configured in the project:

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

If the project does not manage versions automatically, declare compatible versions explicitly and pin them in the build. The `javax.naming.*` packages are **JNDI built into the JDK**; even when an application uses a Jakarta-based version of Spring Framework, the JNDI API in the sample code still belongs to `javax.naming`.

We will build the following data tree:

```text
dc=example,dc=org
└── ou=people
    ├── uid=an
    └── ou=contractors
        └── uid=external
```

The nested entry under `ou=contractors` helps verify the difference between `ONELEVEL_SCOPE` and `SUBTREE_SCOPE`. Each user has `objectClass=inetOrgPerson` and basic attributes such as `uid`, `cn`, and `sn`.

## 4. JUnit 5 Example with an UnboundID Server and Real `LdapTemplate`

Create `src/test/java/com/example/ldap/UnboundIdLdapIntegrationTest.java`. The code below creates the server in `@BeforeAll`, configures a real `LdapContextSource`, loads the fixture, and shuts down the server in `@AfterAll`. Every `LdapTemplate` operation goes over the LDAP protocol.

```java
package com.example.ldap;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import com.unboundid.ldap.listener.InMemoryDirectoryServer;
import com.unboundid.ldap.listener.InMemoryDirectoryServerConfig;
import com.unboundid.ldap.listener.InMemoryListenerConfig;
import com.unboundid.ldap.sdk.Attribute;
import com.unboundid.ldap.sdk.Entry;
import java.net.InetAddress;
import java.util.List;
import java.util.Set;
import java.util.HashSet;
import java.util.UUID;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import javax.naming.directory.SearchControls;
import javax.naming.ldap.LdapName;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

class UnboundIdLdapIntegrationTest {

    private static final String BASE_DN = "dc=example,dc=org";
    private static final String ADMIN_DN = "cn=Directory Manager";
    private static final String ADMIN_PASSWORD = "only-for-tests";

    private static InMemoryDirectoryServer server;
    private static LdapTemplate ldap;

    @BeforeAll
    static void startServer() throws Exception {
        InMemoryDirectoryServerConfig config =
                new InMemoryDirectoryServerConfig(BASE_DN);

        config.setListenerConfigs(
                InMemoryListenerConfig.createLDAPConfig(
                        "test-ldap",
                        InetAddress.getByName("127.0.0.1"),
                        0,
                        null
                )
        );
        config.addAdditionalBindCredentials(ADMIN_DN, ADMIN_PASSWORD);

        server = new InMemoryDirectoryServer(config);
        try {
            // Load parent entries first, followed by child entries.
            server.addEntries(
                    new Entry(BASE_DN,
                            new Attribute("objectClass", "top", "domain"),
                            new Attribute("dc", "example")),

                    new Entry("ou=people," + BASE_DN,
                            new Attribute("objectClass", "top",
                                    "organizationalUnit"),
                            new Attribute("ou", "people")),

                    new Entry("uid=an,ou=people," + BASE_DN,
                            new Attribute("objectClass", "top", "person",
                                    "organizationalPerson", "inetOrgPerson"),
                            new Attribute("uid", "an"),
                            new Attribute("cn", "An Nguyen"),
                            new Attribute("sn", "Nguyen"),
                            new Attribute("mail", "an@example.org")),

                    new Entry("ou=contractors,ou=people," + BASE_DN,
                            new Attribute("objectClass", "top",
                                    "organizationalUnit"),
                            new Attribute("ou", "contractors")),

                    new Entry("uid=external,ou=contractors,ou=people,"
                                    + BASE_DN,
                            new Attribute("objectClass", "top", "person",
                                    "organizationalPerson", "inetOrgPerson"),
                            new Attribute("uid", "external"),
                            new Attribute("cn", "External User"),
                            new Attribute("sn", "User"))
            );

            server.startListening();

            LdapContextSource contextSource = new LdapContextSource();
            contextSource.setUrl(
                    "ldap://127.0.0.1:" + server.getListenPort());
            contextSource.setBase(BASE_DN);
            contextSource.setUserDn(ADMIN_DN);
            contextSource.setPassword(ADMIN_PASSWORD);
            contextSource.setPooled(false);
            contextSource.afterPropertiesSet();

            ldap = new LdapTemplate(contextSource);
        } catch (Exception e) {
            server.shutDown(true);
            throw e;
        }
    }

    @AfterAll
    static void stopServer() {
        if (server != null) {
            server.shutDown(true);
        }
    }

    @Test
    void searchesByUidUsingRealLdapProtocol() {
        List<String> names = ldap.search(
                query()
                        .base("ou=people")
                        .searchScope(SearchControls.SUBTREE_SCOPE)
                        .where("uid").is("an"),
                (AttributesMapper<String>) attributes ->
                        (String) attributes.get("cn").get()
        );

        assertEquals(List.of("An Nguyen"), names);
    }

    @Test
    void oneLevelAndSubtreeReturnDifferentResults() {
        List<String> directChildren = ldap.search(
                query()
                        .base("ou=people")
                        .searchScope(SearchControls.ONELEVEL_SCOPE)
                        .where("uid").is("external"),
                (AttributesMapper<String>) attributes ->
                        (String) attributes.get("uid").get()
        );

        List<String> entireSubtree = ldap.search(
                query()
                        .base("ou=people")
                        .searchScope(SearchControls.SUBTREE_SCOPE)
                        .where("uid").is("external"),
                (AttributesMapper<String>) attributes ->
                        (String) attributes.get("uid").get()
        );

        assertTrue(directChildren.isEmpty());
        assertEquals(Set.of("external"), new HashSet<>(entireSubtree));
    }

    @Test
    void filterBuilderEscapesSpecialCharacters() {
        List<String> results = ldap.search(
                query()
                        .base("ou=people")
                        .where("uid").is("an*)(uid=*"),
                (AttributesMapper<String>) attributes ->
                        (String) attributes.get("uid").get()
        );

        assertTrue(results.isEmpty());
    }

    @Test
    void createsModifiesReadsAndDeletesEntry() throws Exception {
        String uid = "it" + UUID.randomUUID().toString()
                .replace("-", "");
        LdapName dn = new LdapName("uid=" + uid + ",ou=people");

        BasicAttributes attributes = new BasicAttributes(true);
        BasicAttribute objectClasses = new BasicAttribute("objectClass");
        objectClasses.add("top");
        objectClasses.add("person");
        objectClasses.add("organizationalPerson");
        objectClasses.add("inetOrgPerson");

        attributes.put(objectClasses);
        attributes.put("uid", uid);
        attributes.put("cn", "Test Person");
        attributes.put("sn", "Person");

        ldap.bind(dn, null, attributes);
        try {
            ldap.modifyAttributes(dn, new ModificationItem[] {
                    new ModificationItem(
                            DirContext.ADD_ATTRIBUTE,
                            new BasicAttribute("mail", "it@example.org"))
            });

            String storedEmail = ldap.lookup(
                    dn,
                    (AttributesMapper<String>) attrs ->
                            (String) attrs.get("mail").get()
            );

            assertEquals("it@example.org", storedEmail);
        } finally {
            ldap.unbind(dn);
        }

        List<String> afterDelete = ldap.search(
                query()
                        .base("ou=people")
                        .where("uid").is(uid),
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("uid").get()
        );
        assertTrue(afterDelete.isEmpty());
    }
}
```

### What the Example Proves

1. `LdapContextSource` connects to a real LDAP listener over TCP loopback using the test bind DN and password.
2. `LdapTemplate.search(...)` sends a search request to the server, receives `Attributes`, and uses the mapper to produce results.
3. Search scope is enforced by the **server**: `ONELEVEL_SCOPE` does not descend into `ou=contractors`, whereas `SUBTREE_SCOPE` does.
4. The query builder treats input containing special characters as a **value** rather than letting it become filter syntax.
5. `bind`, `modifyAttributes`, `lookup`, and `unbind` go through JNDI to the server and operate on the same entry.

The `ldap.lookup(...)` and `ldap.search(...)` calls in the sample code use DNs **relative** to the base `dc=example,dc=org` configured on `LdapContextSource`. Meanwhile, `Entry` fixtures loaded directly into UnboundID must use **full DNs**. This is a common pitfall: appending the suffix twice produces an invalid DN.

Write tests use a `UUID` so they do not contend over DNs with other tests. The `finally` block ensures the entry is removed even if an inner assertion fails. For tests that may delete parent entries as well, use a separate fixture or separate server to avoid cascading failures in the suite.

> **Scope:** These four tests are genuine integration tests at the LDAP protocol level, yet they still do not verify ACLs, TLS, or production-server-specific matching rules. Do not infer from a bind with test credentials that operational account permissions are valid.

## 5. LDIF: How to Manage Maintainable Fixture Data

When a fixture grows beyond a few entries, writing `new Entry(...)` calls becomes hard to read. Store data in **LDIF** format and load it into the test server. For example, `src/test/resources/ldap/people.ldif`:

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
```

You can load the file using the `importFromLDIF` API. With a readable file path, for example:

```java
server.importFromLDIF(true, ldifFilePath);
```

The `true` parameter clears existing data before importing, so use it only when **resetting the entire test server is acceptable**. This operation is unsuitable for shared LDAP environments. In projects with multiple build setups, load the data from the classpath and use the overload taking an `LDIFReader` to avoid depending on the current working directory.

A good fixture satisfies the following:

- Parent entries appear before child entries; DNs are unique and syntactically valid.
- Choose `objectClass` values per schema; for example, `person` typically requires both `cn` and `sn`.
- Distinguish single-valued and multi-valued attributes; do not assume ordering on multi-valued sets.
- Non-ASCII strings or values requiring escaping must be encoded according to LDIF rules, such as `cn:: ...` in Base64 UTF-8.
- Include scenarios for missing optional attributes, deeply nested entries, special characters, and not-found cases.
- All accounts, email addresses, and passwords in the fixture are dummy data.
- Never load a production LDAP dump into a CI environment where data governance policies do not permit it.

UnboundID's **schema rules** may differ from the target server. If you need to test custom schemas, load the matching schema into the test server and verify that tests fail on invalid data, rather than disabling schema validation just to make imports easier.

## 6. When Should You Choose OpenLDAP or Another Server?

If production uses **OpenLDAP**, testing against OpenLDAP is generally more reliable for configuration-dependent features:

- Naming context structure, additional schemas, and custom attributes/objectClasses.
- ACLs, permission groups, and bind policies matching test configuration.
- Overlays or specialized data-processing mechanisms, such as `memberOf`.
- Referrals, LDAP controls, paging, and specific matching rules.
- StartTLS/LDAPS mechanisms, trust configuration, and certificates compatible with the operational environment.

For **Active Directory**, an isolated test domain is more appropriate when verifying `sAMAccountName`, `userPrincipalName`, group membership, system attributes, authentication behavior, or AD-specific LDAP controls. UnboundID cannot be treated as a complete AD emulator.

### Workflow with a Compatible LDAP Container

A test container should be treated as an ephemeral resource managed by the test suite:

```text
Start suite
    │
    ├─ Start container from a version-pinned image
    ├─ Configure test-only domain / schema / credentials
    ├─ Wait for server readiness using an LDAP bind or test search
    ├─ Import LDIF matching the schema
    ├─ Retrieve mapped host + mapped port
    ├─ Create LdapContextSource using that host + port
    │
    ▼
Run integration tests
    │
    ├─ Search / filter / scope
    ├─ Bind / authentication
    ├─ Modify / delete / mapper / ODM
    └─ Error cases and permission checks
    │
    ▼
Clean up test entries → Stop container → Release resources
```

When using **Testcontainers Java**, `GenericContainer` lets you start an LDAP image, expose port 389 inside the container, and retrieve the random host port via `getMappedPort(389)`. However, **environment variables, admin bind DN, LDIF import commands, and readiness checks depend on the specific image**. Never copy configuration from an OpenLDAP image to ApacheDS or 389 Directory Server and expect them to behave identically.

Prefer an actual LDAP-level readiness check (such as a bind/search on the root DSE or a known entry) rather than merely checking whether the TCP port is open. An open port does not guarantee that the schema has finished loading or that accounts are ready. Pin image tags/digests explicitly so CI results do not shift unexpectedly when a newer image is pulled.

If infrastructure does not allow Docker, you can run an LDAP server as a standalone process in the test environment, use a VM, or use a centralized test directory. Be sure to isolate namespaces/DNs, reset fixtures, and prevent test suites from overwriting each other.

## 7. Which Test Cases Should Run Against Which Server?

| Scenario | UnboundID In-Memory | Production-Matched Server |
| --- | --- | --- |
| Search by DN, filter, base, and scope | Run primarily here | Can run smoke tests |
| Result mapping via `AttributesMapper` / `ContextMapper` | Run primarily here | Also check real attributes |
| Basic `LdapClient`, `LdapTemplate` bind/modify/unbind | Run primarily here | Re-verify schema and ACLs |
| ODM reading/writing entries from annotations | Suitable if schema is sufficient | Needed when custom attributes/schemas exist |
| Custom schema, matching rules, operational attributes | May require extra setup; limited fidelity | Preferred |
| Application account permissions, specialized group membership | Cannot replace target server | Mandatory if the application depends on it |
| LDAPS/StartTLS and certificate validation | Can test TLS setup, but only reflects test env | Must test with production-compatible config |
| Pooling, retries, timeouts, disconnects, referrals | Partially testable; can combine with fault injection | Requires dedicated testing against real topology |
| Fast CI after every commit | Very well suited | Run a small subset when needed |
| Pre-release testing for server-specific dependencies | Insufficient | Preferred; may be mandatory |

A common progression is: unit tests for mappers and services → fast integration tests with UnboundID → targeted integration tests with an OpenLDAP/AD test environment → deployment smoke tests. The final stage uses only accounts and directories provisioned for testing.

## 8. Authentication, TLS, and Access Control in Test Servers

### Bind and Test Accounts

`config.addAdditionalBindCredentials(...)` allows UnboundID to accept a declared DN/password. This is a convenient way to run `LdapTemplate` with an authenticated context. However, it **does not automatically create an authorization model equivalent to production**.

If you need to test "user A can read but cannot modify group B," use an LDAP server whose ACLs are configured to match the scenario being verified. Write both directions: one positive case with valid permissions and one negative case rejected due to insufficient permissions.

### Plain LDAP vs. LDAPS/StartTLS

The example in Section 4 uses only `ldap://127.0.0.1:<port>` inside a local test process. That test does not prove your TLS configuration is correct. If security requirements include TLS, you need a TLS-enabled server listener, test certificates, a client truststore, and connection tests verifying server identity.

Do not disable certificate verification or use a trust-all manager just to turn a TLS test green when the primary goal is to verify TLS security. Testing invalid certificates is just as important as testing valid certificates.

### Avoiding Data or Credential Leaks

Test data must be synthetic. Test credentials must never be copied into production configs. Do not print passwords, tokens, or sensitive entries in pipeline logs. For tests connecting to a server outside the JVM, isolate credentials via CI environment secrets and ensure tests cannot delete DNs outside their assigned namespace.

## 9. Keeping Integration Tests Stable and Repeatable

Common causes of flakiness in LDAP tests are leftover data, hardcoded ports, execution-order dependencies, incorrect assumptions about multi-valued attributes, and premature tests before the server is ready.

| Risk | Mitigation |
| --- | --- |
| Port already in use | Use port `0`; read the actual port after the listener starts |
| Server listens on all interfaces | Bind to loopback during local tests |
| Fixture mutated by an earlier test | Use an isolated server/fixture or restore state |
| Two tests create the same DN | Use random IDs and clean up entries in `finally` |
| Test depends on LDAP result order | Compare as a `Set` or explicitly request sorting |
| Container has not finished importing | Health check performing a real bind/search |
| Base suffix duplicated in DN | Distinguish full DNs in LDIF from relative DNs when using `LdapTemplate` |
| Schema differs from production | Run additional tests on the matching server or configure equivalent schema |
| Test uses production credentials | Replace with test secrets and an isolated test directory |
| Test config accidentally connects to corporate LDAP | Use an explicit test profile with controlled URLs and DNs |

`LdapContextSource` itself does not need a separate "shut down server" command: contexts are created and released by `LdapTemplate` per operation. The UnboundID server has an independent lifecycle and must be stopped via `server.shutDown(true)`. When pooling or custom-managed resources are configured, add the corresponding cleanup step required by that library.

Only report that tests passed when you actually have build execution results. Reading a JUnit snippet or viewing this article does not substitute for running tests with your real dependencies and versions.

## 10. Hands-On Exercises

1. Building on `UnboundIdLdapIntegrationTest`, add two entries with different `mail` attributes and verify that a filter matches the right person.
2. Add one entry as a direct child and one entry at the grandchild level. Write a test demonstrating the difference between `ONELEVEL_SCOPE` and `SUBTREE_SCOPE`.
3. Try importing an LDIF missing `sn` for a `person`, observe the test server's response when schema validation is enabled, and then fix the fixture.
4. Add a test searching for a `uid` value containing `*`, `(`, `)`, and backslash characters to verify safe filter builder usage.
5. If your application deploys on OpenLDAP, run the same search inside an OpenLDAP container with matching schema and fixtures; record any differences.
6. List the scenarios that must be verified against the target server: ACLs, bind, paging, referrals, group membership, TLS/LDAPS, and pooling. Decide which tests run on every commit and which run before release.

**Completion criteria:** Learners can choose UnboundID or an appropriate test server, create an LDAP test server with a clear base DN and fixture, connect Spring LDAP through a real `LdapContextSource`, test search/scope/CRUD with JUnit 5, keep test data isolated, and correctly identify behaviors that can only be verified against a production-compatible server.

## References

- [UnboundID — InMemoryDirectoryServer API](https://docs.ldap.com/ldap-sdk/docs/javadoc/com/unboundid/ldap/listener/InMemoryDirectoryServer.html)
- [UnboundID — InMemoryListenerConfig API](https://docs.ldap.com/ldap-sdk/docs/javadoc/com/unboundid/ldap/listener/InMemoryListenerConfig.html)
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [Spring LDAP — AbstractContextSource API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/AbstractContextSource.html)
