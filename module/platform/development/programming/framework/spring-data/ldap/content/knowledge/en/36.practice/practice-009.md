# Writing Integration Tests and Simulating Connection Failures

In **SPRING_DATA_LDAP**, Java applications use Spring Data LDAP repositories, Spring LDAP ODM, and `LdapTemplate` to access directories by DN (*Distinguished Name*), `objectClass`, and schema. Unit tests can verify how a mapper or service handles a mocked object, but they cannot prove the application actually binds, sends LDAP Search requests, maps attributes, or handles errors from a directory server.

In this lab, you will spin up an embedded LDAP server inside the test process, load synthetic data, connect with `LdapContextSource`, and write integration tests with `LdapTemplate`. After verifying normal flows, you will deliberately stop the server to simulate a connection loss and confirm Spring LDAP translates the JNDI error into `CommunicationException`. A wrong-password scenario distinguishes network errors from authentication failures.

**Expected outcome:** a self-contained test suite requiring no external LDAP server, covering search, CRUD, safe filters, invalid Bind credentials, and server downtime.

## 1. Context and Lab Requirements

You are building an employee lookup service. The test directory has base DN:

```text
dc=example,dc=org
└── ou=people
    ├── uid=lan
    │   ├── objectClass: inetOrgPerson
    │   ├── cn: Lan Nguyen
    │   ├── sn: Nguyen
    │   └── mail: lan@example.org
    └── uid=binh
        ├── objectClass: inetOrgPerson
        ├── cn: Binh Tran
        ├── sn: Tran
        └── mail: binh@example.org
```

The service must look up employees by `uid`, create new entries, update `mail`, delete entries, and report explicit errors when the directory is unreachable.

Organize the tests into groups:

| Group | What to Prove |
|---|---|
| Search | Filter and base DN return the expected entry |
| Mapping | LDAP attributes map cleanly to Java objects |
| CRUD | Creating, reading, updating, and deleting entries work over LDAP |
| Filter safety | Special input values cannot alter the filter structure |
| Authentication | Binding with a wrong password produces an authentication error |
| Connectivity | Stopping the server raises a communication error, never an empty result |
| Cleanup | Each test uses an isolated fixture and never affects subsequent tests |

## 2. Preparing Test Dependencies

Example using Gradle and JUnit 5:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("com.unboundid:unboundid-ldapsdk:7.0.6")
}
```

If the project does not use Spring Boot, replace `spring-boot-starter-test` with the JUnit Jupiter and AssertJ dependencies managed by your build. Spring LDAP core and Spring Data LDAP are already included in the module's main dependencies; do not add a separate Spring LDAP version just for testing.

UnboundID LDAP SDK provides `InMemoryDirectoryServer`, an embedded LDAP server supporting standard LDAP operations. The server can be created, populated with data, opened on an ephemeral port, and shut down within the test. This tests the LDAP client over real loopback network sockets without installing an external directory server.

Do not hardcode ports such as `389` or `1389`. Let the server pick an available port automatically and read the bound port via `getListenPort()`.

## 3. Starting an LDAP Server per Test

Create `PersonDirectoryIntegrationTest`. Each test receives a fresh server and deterministic fixture. This prevents a server-shutdown test from breaking other tests.

### 3.1. Setting Up the Fixture

```java
import com.unboundid.ldap.listener.InMemoryDirectoryServer;
import com.unboundid.ldap.listener.InMemoryDirectoryServerConfig;

import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import org.springframework.ldap.AuthenticationException;
import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

class PersonDirectoryIntegrationTest {

    private static final String BASE_DN = "dc=example,dc=org";
    private static final String ADMIN_DN = "cn=test-admin,dc=example,dc=org";
    private static final String ADMIN_PASSWORD = "test-only-password";

    private InMemoryDirectoryServer server;
    private LdapContextSource contextSource;
    private LdapTemplate ldapTemplate;

    @BeforeEach
    void startDirectory() throws Exception {
        InMemoryDirectoryServerConfig config =
                new InMemoryDirectoryServerConfig(BASE_DN);
        config.addAdditionalBindCredentials(ADMIN_DN, ADMIN_PASSWORD);

        server = new InMemoryDirectoryServer(config);

        server.add(
                "dn: dc=example,dc=org",
                "objectClass: top",
                "objectClass: domain",
                "dc: example");

        server.add(
                "dn: ou=people,dc=example,dc=org",
                "objectClass: top",
                "objectClass: organizationalUnit",
                "ou: people");

        server.add(
                "dn: uid=lan,ou=people,dc=example,dc=org",
                "objectClass: top",
                "objectClass: person",
                "objectClass: organizationalPerson",
                "objectClass: inetOrgPerson",
                "uid: lan",
                "cn: Lan Nguyen",
                "sn: Nguyen",
                "mail: lan@example.org");

        server.add(
                "dn: uid=binh,ou=people,dc=example,dc=org",
                "objectClass: top",
                "objectClass: person",
                "objectClass: organizationalPerson",
                "objectClass: inetOrgPerson",
                "uid: binh",
                "cn: Binh Tran",
                "sn: Tran",
                "mail: binh@example.org");

        server.startListening();

        contextSource = new LdapContextSource();
        contextSource.setUrl(
                "ldap://127.0.0.1:" + server.getListenPort());
        contextSource.setBase(BASE_DN);
        contextSource.setUserDn(ADMIN_DN);
        contextSource.setPassword(ADMIN_PASSWORD);
        contextSource.setPooled(false);
        contextSource.afterPropertiesSet();

        ldapTemplate = new LdapTemplate(contextSource);
    }

    @AfterEach
    void stopDirectory() {
        if (server != null) {
            server.shutDown(true);
        }
    }
}
```

The test methods in the following sections belong inside `PersonDirectoryIntegrationTest`; they share this fixture and the static assertion imports at the top of the class.

Important details:

- `InMemoryDirectoryServerConfig` declares the root naming context.
- `addAdditionalBindCredentials` registers a test-only DN/password pair.
- `server.add(...)` loads each entry using LDIF lines.
- `startListening()` opens the LDAP listener; `getListenPort()` returns the chosen port.
- `LdapContextSource` points to loopback and uses the matching base DN.
- `setPooled(false)` ensures the server-shutdown test cannot accidentally reuse a previously opened connection.
- `@AfterEach` shuts down the server to release the listener after each test.

The password in the example is a dummy credential for the embedded directory. Never use production passwords in tests, logs, or fixture files.

### 3.2. Why Use a Real In-Process Server?

Mocking `LdapTemplate` can verify how a service reacts when a method throws an exception. However, mocks cannot verify:

- Whether JNDI can actually connect to the LDAP endpoint.
- Whether the Bind DN/password is accepted by the server.
- Whether the filter has valid LDAP syntax.
- Whether attributes are returned and parsed cleanly by the mapper.
- Which exception the client receives when the server shuts down mid-test.

An embedded server processes real LDAP requests over loopback sockets. It enables fast, deterministic, repeatable integration tests.

## 4. Writing Integration Tests for Search and Mapping

Define a data type holding only the attributes needed by the service:

```java
record PersonView(String uid, String cn, String mail) {}
```

Add a test searching for `uid=lan`:

```java
@Test
void findsPersonByUid() {
    AttributesMapper<PersonView> mapper = attrs ->
            new PersonView(
                    (String) attrs.get("uid").get(),
                    (String) attrs.get("cn").get(),
                    (String) attrs.get("mail").get());

    var people = ldapTemplate.search(
            "ou=people",
            "(&(objectClass=inetOrgPerson)(uid=lan))",
            mapper);

    assertThat(people).containsExactly(
            new PersonView("lan", "Lan Nguyen", "lan@example.org"));
}
```

This test exercises the full path:

1. `LdapTemplate` acquires an LDAP context from `LdapContextSource`.
2. The client sends a `SearchRequest` with base `ou=people` and the specified filter.
3. The server evaluates the filter and returns `SearchResultEntry`.
4. `AttributesMapper` converts the attributes into `PersonView`.
5. AssertJ verifies the resulting object.

Next, test a valid filter that matches no entries:

```java
@Test
void returnsEmptyListWhenNoEntryMatches() {
    var people = ldapTemplate.search(
            "ou=people",
            "(uid=missing)",
            attrs -> (String) attrs.get("uid").get());

    assertThat(people).isEmpty();
}
```

An empty result here is normal behavior: the base DN exists, the filter is valid, and no entry matches. Keep this case strictly separate from an LDAP connectivity failure.

## 5. Testing CRUD via LdapTemplate

Create a new entry under `ou=people`, read it back, update `mail`, and then delete the entry.

```java
@Test
void createsUpdatesAndDeletesPerson() {
    BasicAttributes attributes = new BasicAttributes(true);

    BasicAttribute objectClasses = new BasicAttribute("objectClass");
    objectClasses.add("top");
    objectClasses.add("person");
    objectClasses.add("organizationalPerson");
    objectClasses.add("inetOrgPerson");

    attributes.put(objectClasses);
    attributes.put("uid", "minh");
    attributes.put("cn", "Minh Tran");
    attributes.put("sn", "Tran");

    String relativeDn = "uid=minh,ou=people";

    // Create
    ldapTemplate.bind(relativeDn, null, attributes);

    var created = ldapTemplate.search(
            "ou=people",
            "(uid=minh)",
            attrs -> (String) attrs.get("cn").get());

    assertThat(created).containsExactly("Minh Tran");

    // Update
    ModificationItem replaceMail = new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("mail", "minh@example.org"));

    ldapTemplate.modifyAttributes(
            relativeDn,
            new ModificationItem[]{replaceMail});

    var updated = ldapTemplate.search(
            "ou=people",
            "(uid=minh)",
            attrs -> (String) attrs.get("mail").get());

    assertThat(updated).containsExactly("minh@example.org");

    // Delete
    ldapTemplate.unbind(relativeDn);

    var deleted = ldapTemplate.search(
            "ou=people",
            "(uid=minh)",
            attrs -> (String) attrs.get("uid").get());

    assertThat(deleted).isEmpty();
}
```

The DN passed to `LdapTemplate` in this example is relative to the base configured in `LdapContextSource`. The entry's full DN is `uid=minh,ou=people,dc=example,dc=org`.

`bind` creates a new entry and fails if the DN already exists. `modifyAttributes` updates only the specified attribute. `unbind` deletes the leaf entry. Keep all steps within the same test fixture so results never depend on test execution order.

## 6. Testing Filter Safety with Special Input Values

Never concatenate external input directly into an LDAP filter:

```java
String filter = "(uid=" + userInput + ")";
ldapTemplate.search("ou=people", filter, mapper);
```

If `userInput` contains special filter characters such as `*`, `(`, `)`, backslashes, or NUL bytes, the filter's meaning can change.

Use `LdapQueryBuilder` so assertion values are encoded properly:

```java
@Test
void treatsInputAsAnAssertionValue() {
    var ldapQuery = query()
            .base("ou=people")
            .where("uid").is("*)(uid=*)");

    var results = ldapTemplate.search(
            ldapQuery,
            attrs -> (String) attrs.get("uid").get());

    assertThat(results).isEmpty();
}
```

This test confirms the special string is treated strictly as a literal lookup value. It cannot turn into a new filter matching every employee. If the service supports multiple query types, write a similar test for every input placed into an assertion value.

## 7. Simulating Connection Failures by Stopping the LDAP Server

This is the core of the lab.

A test can receive an empty list when a filter matches nothing. However, when a TCP connection cannot be established, JNDI throws `CommunicationException`; Spring LDAP translates that into the runtime exception `org.springframework.ldap.CommunicationException`.

Add the test:

```java
@Test
void reportsCommunicationFailureWhenServerStops() {
    server.shutDown(true);

    assertThatThrownBy(() -> ldapTemplate.search(
            "ou=people",
            "(uid=lan)",
            attrs -> (String) attrs.get("uid").get()))
            .isInstanceOf(CommunicationException.class);
}
```

`shutDown(true)` stops the listener and closes open connections. The subsequent `search` must establish a new connection; because the server is no longer listening, the operation fails at the communication layer.

The test sets `setPooled(false)` and avoids making a successful request before stopping the server. That prevents the client from reusing an already-open pooled connection and failing to test a fresh connection attempt.

Calling `shutDown(true)` again in `@AfterEach` is safe: a stopped server has no active listener left to stop.

### 7.1. Distinguishing Network Errors from Authentication Errors

With a wrong password, the client can still reach the server. TCP and the LDAP protocol work, but the Bind is rejected. That is a different failure mode from an unreachable server.

Create a separate `LdapContextSource` with an invalid password:

```java
@Test
void reportsAuthenticationFailureForWrongPassword() throws Exception {
    LdapContextSource badContextSource = new LdapContextSource();
    badContextSource.setUrl(
            "ldap://127.0.0.1:" + server.getListenPort());
    badContextSource.setBase(BASE_DN);
    badContextSource.setUserDn(ADMIN_DN);
    badContextSource.setPassword("incorrect-password");
    badContextSource.setPooled(false);
    badContextSource.afterPropertiesSet();

    LdapTemplate badTemplate = new LdapTemplate(badContextSource);

    assertThatThrownBy(() -> badTemplate.search(
            "ou=people",
            "(uid=lan)",
            attrs -> (String) attrs.get("uid").get()))
            .isInstanceOf(AuthenticationException.class);
}
```

This test runs while the server is still up. The server receives the Bind request and rejects the credentials, so Spring LDAP maps the error to `AuthenticationException`.

### 7.2. Result Classification Table

| Scenario | Spring LDAP Layer Outcome | Meaning |
|---|---|---|
| Valid filter, no matching entries | Empty list | Search completed with zero matches |
| LDAP server stopped or endpoint refuses connection | `CommunicationException` | Unable to communicate with the directory |
| Invalid Bind DN/password | `AuthenticationException` | Connected to server, but authentication failed |
| Base DN missing and not ignored | `NameNotFoundException` | Search base does not exist |
| Unhandled referral/continuation | May throw `PartialResultException` | Search may have completed only partially |

Never catch all exceptions and return `Collections.emptyList()`. Doing so disguises network outages, invalid credentials, or partial results as valid business results.

## 8. Applying with Spring Boot and Spring Data LDAP Repositories

If the application uses Spring Boot, `@DataLdapTest` provides a dedicated LDAP test slice. When a compatible embedded LDAP library is on the test classpath, Spring Boot can auto-configure an embedded directory, `LdapTemplate`, `@Entry` entity scanning, and Spring Data LDAP repositories.

Illustrative repository test skeleton:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.ldap.DataLdapTest;

@DataLdapTest
class PersonRepositoryIntegrationTest {

    @Autowired
    private PersonRepository repository;

    @Test
    void savesAndReadsPerson() {
        Person person = new Person();
        person.setUid("lan");
        person.setCn("Lan Nguyen");
        person.setSn("Nguyen");
        person.setMail("lan@example.org");

        Person saved = repository.save(person);

        assertThat(repository.findById(saved.getId()))
                .isPresent()
                .get()
                .extracting(Person::getUid)
                .isEqualTo("lan");
    }
}
```

This example assumes the project already defines a `Person` entity mapped with `@Entry` and a `PersonRepository` extending `LdapRepository<Person>`. Match the exact constructors, getters/setters, and ID types of the entity in your module.

`@DataLdapTest` works well for testing repositories and ODM mapping. The server-shutdown test in the previous section needs an isolated test context because the slice auto-configures an embedded server and is not suited to tearing down a server shared across the Spring context.

If running `@DataLdapTest` against an external test LDAP server, exclude `EmbeddedLdapAutoConfiguration` and supply dedicated test connection settings. Never let tests accidentally connect to a production directory.

## 9. Extending the Lab

Once the core tests pass, complete the following tasks:

### Task A — Decouple the Service from the Test Fixture

Create `PersonDirectoryService` accepting `LdapTemplate` via its constructor. Move search logic into the service and have tests invoke the service instead of calling `LdapTemplate` directly. Keep `LdapContextSource` and the embedded server inside test configuration.

### Task B — Test Nonexistent Base DN

Search a base DN not present in the fixture. Verify the exception thrown when `ignoreNameNotFoundException` is set to `false`. Then test enabling the ignore flag and document how it differs from a valid filter with zero matches.

### Task C — Test Timeouts

Create a dedicated test profile with a server or network proxy capable of controlling latency. Configure appropriate timeouts and verify the provider exception/root cause. Never use `Thread.sleep()` to create timing races; a timeout test must have deterministic conditions and an overall time bound.

### Task D — Test TLS Failures

If the service uses LDAPS or StartTLS, start a test server with a dedicated certificate. Test both a valid truststore and an untrusted certificate. Never disable certificate verification to make a test pass.

### Task E — Test Bounded Retries

Implement a retry policy strictly for transient communication errors with a maximum attempt count and backoff. Never retry indefinitely, and never retry `AuthenticationException` or filter/schema errors as if they were network glitches.

### Task F — Verify the Service Never Masks Errors

Write tests confirming the service never converts `CommunicationException`, `AuthenticationException`, or `PartialResultException` into an empty list. If the service wraps them into a custom domain exception, preserve the original cause for logging and diagnostics.

## 10. Test Matrix to Complete

| ID | Scenario | Expectation |
|---|---|---|
| INT-01 | Search by existing UID | Returns exactly one `PersonView` |
| INT-02 | Valid filter with no matches | Empty list |
| INT-03 | Search with attribute mapper | Accurate UID/CN/mail values |
| INT-04 | Create new entry | Search finds the newly created entry |
| INT-05 | Update mail | Search returns the updated email |
| INT-06 | Delete entry | Search no longer finds the entry |
| INT-07 | Assertion value with special filter characters | Does not broaden the filter |
| ERR-01 | Server stopped before Search | `CommunicationException` |
| ERR-02 | Wrong Bind password | `AuthenticationException` |
| ERR-03 | Wrong base DN | `NameNotFoundException` or configured ignore behavior |
| ERR-04 | Unhandled referral | Error/partial result is surfaced |
| ERR-05 | Untrusted TLS certificate | Secure connection fails |
| ERR-06 | Transient communication failure | Bounded retry if permitted by policy |

## 11. Common Mistakes When Writing Integration Tests

| Practice | Problem | Fix |
|---|---|---|
| Using a fixed LDAP port | Port conflicts across processes or CI | Use an ephemeral port and read `getListenPort()` |
| Sharing one directory across tests | Tests pollute each other's state | Spin up a server/fixture per test or reset cleanly |
| Not stopping the server after tests | Listener and port leaks | Shut down in `@AfterEach`/`@AfterAll` |
| Using mocks to claim TCP works | Mocks do not open network sockets | Use an embedded LDAP server for integration tests |
| Setting `setPooled(true)` then stopping server | Client may hit a pre-opened connection | Disable pooling in server-unavailable tests |
| Catching all exceptions and returning empty list | Masks infrastructure outages and incomplete data | Classify exceptions and preserve causes |
| Using production passwords in fixtures | Credential leakage | Use synthetic credentials only |
| Concatenating filter strings from input | Risk of filter injection | Use `LdapQueryBuilder` or encode assertion values |
| Using `Thread.sleep()` to force timeouts | Flaky tests | Use a delay-capable server or proxy |
| Skipping referral target tests | Misses DNS/TLS/Bind bugs | Use multi-server topologies when referrals are in scope |
| Testing only `repository.save` | Doesn't prove the entry can be read back | Save, then find/search and assert attributes |

## 12. Completion Criteria

This lab is complete when:

- [ ] The embedded test server picks an ephemeral port and loads the base DN, OU, and entries.
- [ ] Searching by UID returns the properly mapped object.
- [ ] Non-matching searches return an empty list.
- [ ] CRUD tests create, update, and delete entries successfully.
- [ ] Filter builder handles assertion values containing special characters.
- [ ] Stopping the server raises `CommunicationException`.
- [ ] Binding with a wrong password raises `AuthenticationException`.
- [ ] Cleanup stops the server after every test.
- [ ] The service never converts connection errors or partial results into empty lists.
- [ ] No production endpoints, credentials, or data are used.

## 13. Self-Assessment Questions

1. Why are unit tests mocking `LdapTemplate` insufficient to prove a client can connect to LDAP?
2. How does `InMemoryDirectoryServer` help build integration tests?
3. Why should the server choose a dynamic port?
4. What is the purpose of `LdapContextSource.setPooled(false)` in a server-shutdown test?
5. How does `CommunicationException` differ from `AuthenticationException`?
6. Why should a valid non-matching filter return an empty list?
7. Why should you avoid converting all exceptions into an empty list?
8. Which CRUD operations correspond to `bind`, `modifyAttributes`, and `unbind`?
9. Why must you test filter assertion values containing special characters?
10. How does `@DataLdapTest` help test repositories and ODM?
11. Why should network outage simulation tests use an isolated context/server?
12. Which errors are candidates for retry, and which require fixing configuration or data?

**Key takeaway:** LDAP integration tests require a controllable directory server and deterministic data. Test both happy paths and Bind/connection failures. A stopped server must produce a communication error; a wrong password must produce an authentication error; only a non-matching filter returns an empty list. Keep these outcomes distinct so services never mask directory incidents.

### References

- Spring LDAP Reference — [Testing](https://docs.spring.io/spring-ldap/reference/testing.html): embedded LDAP server and UnboundID test support.
- Spring Boot Reference — [Auto-configured Data LDAP Tests](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html#testing.spring-boot-applications.autoconfigured-data-ldap-tests): `@DataLdapTest`, `LdapTemplate`, `@Entry`, repositories, and embedded LDAP.
- UnboundID LDAP SDK — [In-Memory Directory Server](https://docs.ldap.com/ldap-sdk/docs/in-memory-directory-server.html): creating, loading data, listening, getting ports, and stopping servers in Java tests.
- UnboundID LDAP SDK — [InMemoryDirectoryServer API](https://docs.ldap.com/ldap-sdk/docs/javadoc/com/unboundid/ldap/listener/InMemoryDirectoryServer.html): `add`, `getListenPort`, `startListening`, and `shutDown`.
- Spring LDAP API — [CommunicationException](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/CommunicationException.html): runtime exception corresponding to JNDI `CommunicationException`.
- Spring LDAP API — [AbstractContextSource](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/AbstractContextSource.html): URL, Bind identity, base DN, and pooling configuration.
- Spring LDAP API — [LdapTemplate](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): search, bind, modifyAttributes, unbind, and exception translation.
- Spring LDAP API — [LdapQueryBuilder](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/query/LdapQueryBuilder.html): building LDAP filters and safely encoding assertion values.
