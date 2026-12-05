# Mocking at the Service Boundary Instead of Simulating All of JNDI

## Learning Objectives

After this lesson, learners can:

1. Explain why **unit testing business logic** should mock at a **clear boundary** such as a repository or directory access port, rather than reconstructing full JNDI behavior.
2. Design a service using **Spring Data LDAP** behind an interface that is easy to substitute in tests.
3. Write tests with **JUnit 5 and Mockito** for found, not found, invalid input, duplicate results, and directory error cases.
4. Distinguish what **mock-based unit tests** prove from what must be verified via **integration tests against an LDAP server**: DN, schema, `objectClass`, filters, CRUD, TLS, bind, and access permissions.
5. Recognize brittle testing anti-patterns such as mocking `DirContext`, `NamingEnumeration`, `ContextSource`, or verifying excessive internal calls.

This lesson belongs to the **Testing** chapter of the `SPRING_DATA_LDAP` module. The context is a Java application accessing an LDAP directory service via repositories and hierarchical entry mapping; system reliability depends simultaneously on business logic, LDAP mapping, and real directory behavior.

## 1. Problem: A Single Repository Call Pulls In Many Infrastructure Layers

A user lookup service might call just one method:

```java
personRepository.findByLoginId(loginId);
```

Yet behind that call sit multiple steps:

```mermaid
flowchart LR
    A["HTTP / business logic"] --> B["UserLookupService"]
    B --> C["PersonDirectory or PersonRepository"]
    C --> D["Spring Data LDAP / LdapTemplate"]
    D --> E["ContextSource / JNDI"]
    E --> F["LDAP server"]
    F --> G["Entry + attribute + DN"]
```

These layers have distinct responsibilities:

| Layer | Responsibility of concern | How should it be tested? |
| --- | --- | --- |
| Business service | Validate inputs, handle result counts, define error semantics, build return values | **Unit test** with one mocked dependency |
| Adapter/repository | Convert Java types, use correct property names, map LDAP attributes, build filters | Simple mapping tests; **integration tests** for real LDAP behavior |
| Spring LDAP and JNDI | Create context, bind, search, manage resources, handle protocol details | Rely on the library and corresponding integration tests; little reason to recreate all of it with mocks |
| LDAP server | Enforce schema, `objectClass`, DN/RDN, ACLs, matching rules, search limits | Test on a test directory with appropriate schema and data |
| Connection/security | TLS, certificates, bind account, timeouts, pooling | Integration/E2E with configuration close to the deployment environment |

**The goal is not to mock as much as possible.** The goal is to isolate **service decisions** from details outside their responsibility, while using the right test type to verify the remaining integration layers.

## 2. What Is the “Service Boundary”?

The **service boundary** in this lesson is where business logic communicates with a dependency that the service does not control itself: an LDAP repository or an application interface calling the directory.

There are two common ways to organize it:

- **Service depends directly on `PersonRepository`**: in unit tests you can mock `PersonRepository`. This is the simplest option when the service only uses the repository and does not need to hide LDAP types.
- **Service depends on an application-defined `PersonDirectory` interface**: in unit tests you mock `PersonDirectory`; the real adapter implements the interface and calls `PersonRepository`. This is useful when you want a clean separation between business logic and Spring Data LDAP.

There is no requirement to create an extra interface for every query. Introduce an abstraction only when it clarifies a contract, limits coupling, or serves a real design need.

### 2.1. Difference Between Mock and Fake

- **Mock**: an object created by a framework like Mockito, programmed to return data/errors and optionally verify how the dependency was called.
- **Stub**: an object providing predetermined responses, usually without asserting call counts.
- **Fake**: a simple stateful implementation, such as a fake directory storing users in memory; useful for testing, though it lacks full LDAP semantics.

Mocks, stubs, and fakes are only valid within **the scope of the contract they simulate**. A `List<PersonEntry>` constructed in a test does not prove that the LDAP server accepted the corresponding entry or filter.

## 3. Running Example: Looking Up Users by Login ID

Suppose a helpdesk screen receives `loginId` and needs to return a user info card. Business rules:

1. Input `loginId` must not be `null` or blank.
2. If no entry is found, return `Optional.empty()`.
3. If **exactly one** entry is found, return the login ID and display name.
4. If **more than one** entry matches `loginId` within the search scope, raise an inconsistent-data error; do not arbitrarily pick the first entry.
5. Directory infrastructure failures must be classified per application policy, never treated as "user does not exist".

Rule 4 matters because `uid` is not inherently unique across the entire directory tree when neither the directory nor the search scope enforces a specific uniqueness policy.

### 3.1. Defining the Interface and Boundary Data

Example using **Java 17+** with `record`. Place each `public` declaration in its own `.java` file in a real project.

```java
// DirectoryPerson.java
public record DirectoryPerson(String loginId, String commonName) {}
```

```java
// PersonDirectory.java
import java.util.List;

public interface PersonDirectory {
    List<DirectoryPerson> findByLoginId(String loginId);
}
```

```java
// UserCard.java
public record UserCard(String loginId, String displayName) {}
```

The `PersonDirectory` interface is the **application's data access port**. It keeps the service free from knowing about `javax.naming.directory.DirContext`, LDAP filters, or `NamingEnumeration`.

### 3.2. Writing a Service That Handles Only Business Logic

```java
// UserLookupService.java
import java.util.List;
import java.util.Optional;

public final class UserLookupService {

    private final PersonDirectory directory;

    public UserLookupService(PersonDirectory directory) {
        this.directory = directory;
    }

    public Optional<UserCard> lookup(String loginId) {
        if (loginId == null || loginId.isBlank()) {
            throw new IllegalArgumentException("loginId is required");
        }

        List<DirectoryPerson> matches =
            directory.findByLoginId(loginId);

        if (matches.size() > 1) {
            throw new IllegalStateException(
                "Multiple LDAP entries matched this loginId"
            );
        }

        if (matches.isEmpty()) {
            return Optional.empty();
        }

        DirectoryPerson person = matches.get(0);
        return Optional.of(
            new UserCard(person.loginId(), person.commonName())
        );
    }
}
```

In a real project, you can replace `IllegalStateException` with a domain-specific exception such as `AmbiguousDirectoryIdentityException`. What matters is testing **service behavior**, not which specific exception class you standardize on across projects.

The service does not build LDAP filters, open connections, or try to emulate JNDI DN resolution. The only dependency that needs mocking is `PersonDirectory`.

## 4. Unit Testing with JUnit 5 and Mockito

Assume the test scope includes **JUnit Jupiter**, `mockito-core`, and `mockito-junit-jupiter` at versions compatible with your project build. Using `MockitoExtension` initializes mocks in JUnit 5 **without starting a Spring `ApplicationContext`**.

```java
// UserLookupServiceTest.java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class UserLookupServiceTest {

    @Mock
    private PersonDirectory directory;

    private UserLookupService service;

    @BeforeEach
    void setUp() {
        service = new UserLookupService(directory);
    }

    @Test
    void returnsUserCardWhenExactlyOneEntryMatches() {
        when(directory.findByLoginId("an.nguyen"))
            .thenReturn(List.of(
                new DirectoryPerson("an.nguyen", "An Nguyen")
            ));

        Optional<UserCard> actual = service.lookup("an.nguyen");

        assertEquals(
            Optional.of(new UserCard("an.nguyen", "An Nguyen")),
            actual
        );
        verify(directory).findByLoginId("an.nguyen");
    }

    @Test
    void returnsEmptyWhenNoEntryMatches() {
        when(directory.findByLoginId("unknown"))
            .thenReturn(List.of());

        assertEquals(Optional.empty(), service.lookup("unknown"));
    }

    @Test
    void rejectsBlankInputBeforeCallingDirectory() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.lookup("   ")
        );
        verifyNoInteractions(directory);
    }

    @Test
    void rejectsAmbiguousResult() {
        when(directory.findByLoginId("duplicate"))
            .thenReturn(List.of(
                new DirectoryPerson("duplicate", "Person A"),
                new DirectoryPerson("duplicate", "Person B")
            ));

        assertThrows(
            IllegalStateException.class,
            () -> service.lookup("duplicate")
        );
    }

    @Test
    void propagatesDirectoryFailureInsteadOfPretendingNotFound() {
        when(directory.findByLoginId("an.nguyen"))
            .thenThrow(new IllegalStateException("directory offline"));

        assertThrows(
            IllegalStateException.class,
            () -> service.lookup("an.nguyen")
        );
    }
}
```

In a real application, infrastructure exceptions are usually normalized by the adapter into a semantically clear exception, such as `DirectoryUnavailableException`. In that case, test the **actual error type defined by the contract** and the service's handling rules, rather than relying on library exception messages.

### 4.1. What Does Each Test Prove?

| Test | Can conclude | Cannot yet conclude |
| --- | --- | --- |
| One entry | Service maps a single directory result into `UserCard` | LDAP will find the right entry and map `cn` to `commonName` |
| No entry | Service returns empty per policy | Real LDAP filter will return 0 entries |
| Blank input | Service rejects it and **does not call dependency** | LDAP filter properly escapes complex inputs |
| Two duplicate entries | Service detects ambiguous results | How the real directory permits or prevents duplicate `uid` values |
| Dependency throws exception | Service does not turn errors into "user not found" | Which exception types network loss, timeout, bind, or TLS errors actually translate into |

The strength of these tests is that they are **fast, deterministic, and independent of the network**. When one fails, the investigation scope is the service logic or the contract with its dependency.

### 4.2. Only Verify Calls That Matter to Requirements

`verifyNoInteractions(directory)` in the blank-input test is meaningful: **the contract requires not calling the external service when input is invalid**.

Conversely, do not verify sequences of calls like "called mapper exactly twice", "acquired context before mapping", or "closed enumeration in exact order" in service unit tests when they are not part of business requirements. Over-strict checks cause internal refactoring to break tests even when user-facing behavior stays correct.

## 5. Real Adapter Connecting to Spring Data LDAP

The service above works with mocks. Next, we need a real `PersonDirectory` implementation to connect to LDAP.

### 5.1. Mapped LDAP Entity

In the directory, a user's data might look like this:

```ldif
dn: uid=an.nguyen,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an.nguyen
cn: An Nguyen
sn: Nguyen
mail: an.nguyen@example.org
```

A minimal ODM entity for **reading data**:

```java
// PersonEntry.java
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
    private String loginId;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    public PersonEntry() {}

    public Name getDn() { return dn; }
    public String getLoginId() { return loginId; }
    public String getCommonName() { return commonName; }
    public String getSurname() { return surname; }
}
```

Key notes:

- `@Entry` describes the entry type and search base; `ou=people` is normally relative to the base DN configured on `ContextSource`.
- `@Id` maps the DN, not a JPA-style numeric ID.
- `@Attribute(name = "uid")` binds Java property `loginId` to LDAP attribute `uid`.
- `@Attribute(name = "cn")` binds property `commonName` to `cn`.
- `inetOrgPerson` inherits requirements for `cn` and `sn` from `person`; fixtures must satisfy the schema when imported.
- The class above illustrates read queries; when used to create/update entries, you also need RDN configuration, constructors/field mapping, and handling of required attributes per application needs.

### 5.2. Repository and Adapter

```java
// PersonRepository.java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository
        extends LdapRepository<PersonEntry> {

    // Uses Java property "loginId"; actual LDAP attribute is "uid".
    List<PersonEntry> findByLoginId(String loginId);
}
```

```java
// LdapPersonDirectory.java
import java.util.List;
import org.springframework.stereotype.Component;

@Component
public class LdapPersonDirectory implements PersonDirectory {

    private final PersonRepository repository;

    public LdapPersonDirectory(PersonRepository repository) {
        this.repository = repository;
    }

    @Override
    public List<DirectoryPerson> findByLoginId(String loginId) {
        return repository.findByLoginId(loginId)
            .stream()
            .map(entry -> new DirectoryPerson(
                entry.getLoginId(),
                entry.getCommonName()
            ))
            .toList();
    }
}
```

This is where **conversion from the LDAP entity to data the service understands** belongs. Directory communication and connection error handling can also sit in the adapter if the application wants to hide Spring LDAP dependencies from the business layer.

### 5.3. Do You Need to Mock JNDI to Test the Adapter?

You do not need to mock JNDI to test the **pure Java mapping** between `PersonEntry` and `DirectoryPerson`. You can mock `PersonRepository` to return a pre-built entity and verify the adapter returns a record with the right fields.

However, such a test **does not prove** that:

- Spring LDAP can read `uid`, `cn`, and `sn` from the server.
- `findByLoginId` builds the right filter for the schema and scope.
- Base DN is composed properly.
- Bind/TLS, schema, or ACLs permit reading the entry.
- Results can contain multiple entries or multi-valued attributes as expected.

These require integration tests with a real directory or suitable embedded directory, because that is **integration-layer behavior**, not simple Java mapper behavior.

## 6. Why Shouldn't You Simulate All of JNDI with Mockito?

JNDI exposes APIs like `DirContext`, `NamingEnumeration<SearchResult>`, and `SearchControls`. To mock too deeply, tests often have to script a long chain of internal steps:

```text
ContextSource.getReadOnlyContext()
  -> DirContext.search(base, filter, controls)
  -> NamingEnumeration.hasMore()
  -> NamingEnumeration.next()
  -> SearchResult.getAttributes()
  -> Attributes.get("uid")
  -> Attribute.get()
  -> NamingEnumeration.close()
  -> DirContext.close()
```

This is just **one hypothetical execution path**. In practice, Spring LDAP may use callbacks, manage contexts through templates, use another provider, or change how results are iterated across versions.

Deep mocking runs into several problems:

| Problem | Consequence |
| --- | --- |
| Constructing too many `DirContext`/`NamingEnumeration` objects | Long tests full of setup unrelated to business requirements |
| Tests asserting JNDI call ordering | Changing Spring LDAP implementation breaks tests even when behavior is right |
| Mocks returning arbitrary attributes | Fails to catch wrong schema or missing `objectClass` |
| Building filter strings in tests and returning fake results | Tests can stay "green" even when the real filter has syntax or escaping bugs |
| Mocking connection/TLS/bind success | Fails to test truststores, certificates, bind DN, and actual permissions |
| Omitting enumeration/context close behavior in mocks | Hides resource leaks or provider lifecycle bugs |

**Counter-intuitive example:** mock `DirContext.search(...)` to return a `SearchResult` with `uid=an.nguyen` even though the code generated the filter `(userid=an.nguyen)`. The test still passes because Mockito does not verify whether a real server understands the `userid` attribute.

Therefore, for verifying filters and mappings, a **test LDAP server** is a far more trustworthy oracle than a mock constructed from your assumptions about LDAP.

### When Might Mocking `LdapTemplate` Be Reasonable?

If legacy code calls `LdapTemplate` directly without a repository/port, you can mock **one high-level call** on `LdapTemplate` to unit test the calling class's behavior—for instance, how a service handles an empty result or error from a `find(...)` call.

But when a test aims to verify how a filter is built or whether `objectClass` is right, mocking `LdapTemplate` results is not enough. Extracting an adapter with a clear API keeps service tests readable, while integration tests cover the contract between adapter and server.

## 7. Splitting Tests into Layers with Clear Responsibilities

A testing strategy for a Spring Data LDAP application can be organized as follows:

| Layer | Dependency | What to verify | Example of a meaningful failure |
| --- | --- | --- | --- |
| **Service unit test** | Mock `PersonDirectory` or `PersonRepository` | Validation, business branches, result and error handling | Service picks the first entry when multiple results exist |
| **Adapter/mapper unit test** | Mock repository, or pure Java mapper | Mapping between `PersonEntry` and DTO | Adapter accidentally maps `surname` to the display name field |
| **Repository/LDAP integration test** | Embedded/container LDAP or test server | Schema, DN, `@Entry`, `@Attribute`, derived queries, filter escaping, create/update/delete | `findByLoginId` fails to find an entry with matching `uid` |
| **Security integration test** | Server with matching TLS/bind/ACLs | Authentication, read/write permissions, certificates, wrong password | Read-only account is able to update a group |
| **End-to-end test** | Application + test directory | API returns expected status codes and payloads; cross-layer integration | API returns 200 when LDAP is unavailable |

Not every branch of business logic needs to be re-tested at every layer. Each layer should own a specific class of risks and a specific contract.

### 7.1. Minimal Integration Testing Must Provide a Real LDAP Environment

Common options:

- **LDAP server running in a container**: e.g., OpenLDAP with seeded LDIF, schema, and bind accounts for testing.
- **In-process embedded LDAP server**: convenient for small test suites, but be aware of differences in schema, matching rules, and server features.
- **Dedicated staging directory**: closer to production in permissions, TLS, and topology, though it requires isolated data and cleanup procedures.

Whichever option you pick, configure the base DN (e.g., `dc=example,dc=org`), create the `ou=people` branch, import schema-compliant entries, and ensure every test knows the exact initial state.

Never run tests that mutate users/groups against a production directory. For seeded data, clean up explicitly or recreate the instance so tests do not depend on previous runs.

### 7.2. Integration Test Scenario Matrix for Repositories

| Scenario | Expectation |
| --- | --- |
| Entry has `uid=an.nguyen`, `cn=An Nguyen` | `findByLoginId("an.nguyen")` reads exactly one entry and maps all fields accurately |
| No matching `uid` | Returns an empty list |
| Two entries in matching branches share `uid` | Query returns all matches within scope; service handles ambiguity |
| Input contains `*`, `(`, `)`, `\` | Values are properly escaped/bound without turning into another LDAP filter |
| Entry missing `cn`/`sn` when required by schema | Server rejects invalid data |
| Bind account lacks permission to read `mail` | Verify actual result per ACL, rather than inferring from mocks |
| Search base is `ou=people` only | Does not unintentionally find entries outside scope |
| LDAPS/StartTLS connection misconfigured certificate | Test verifies connection is rejected per trust policy |
| Write and delete entries in test directory | CRUD operations follow DN/RDN rules and appropriate permissions |

**Note on safe filters:** for queries taking input, use derived queries or `LdapQueryBuilder` and Spring's binding/escaping mechanisms. Mock-based unit tests **do not verify escaping**; include integration tests with special characters or dedicated tests verifying filter output at the query-building layer.

### 7.3. Reading LDAP Results Differs from Reading Mocks

LDAP entries do not have the exact semantics of SQL rows: they have **DNs**, **RDNs**, `objectClass`, multi-valued attributes, and matching rules. Therefore also verify:

- The actual DN returned and the search branch scope.
- Attribute names and types mapping accurately into Java fields.
- Multi-valued attributes can be read completely; do not assume stable ordering.
- Empty results due to non-matching data versus ACL or connection failures.
- Entries follow real server schemas, not just POJOs constructed with `new`.

## 8. Designing the Error Contract at the Boundary

When the directory encounters issues, Spring LDAP or Spring Data may throw exceptions related to networking, bind, schema, or queries. The service needs a clear policy, for example:

| Result at adapter | Business meaning | Handling approach |
| --- | --- | --- |
| `List.of()` | No matching entry within readable scope | Return "not found" as required |
| One entry | Exactly one matching object found | Return mapped data |
| Multiple entries | Ambiguous data relative to application rules | Report consistency error or require stricter criteria |
| Timeout/connection failure | No reliable query result obtained | Report transient error; do not convert into "user missing" |
| Invalid bind credentials | Could not authenticate with provided account | Classify separately per auth flow, without logging passwords |
| Insufficient read permission | Bind/ACL setup does not meet requirements | Follow security policy, log appropriate error type, and audit permissions |

For example, if the adapter contract specifies translating infrastructure failures into `DirectoryUnavailableException`, service unit tests can mock `PersonDirectory` to throw **this contract exception**. Adapter integration tests are responsible for proving real Spring LDAP exceptions get classified properly.

Never catch all `RuntimeException` instances and return `Optional.empty()`: doing so disguises a directory outage as a non-existent user state. This is a logic bug that can cause incorrect behavior in login, authorization, or user synchronization.

### Observable Tests Without Logging Sensitive Data

When you need to know why a test failed, log the operation name and error category at an acceptable level. Never log:

- Bind passwords or user credentials.
- Full LDAP filters containing personal data, unless appropriate log protection/masking policies are in place.
- Sensitive DNs, emails, or login tokens in widely shared test logs.
- Real endpoints or secrets in test source code.

Test accounts should have least-privilege permissions and access only approved synthetic data. When testing TLS, verify that certificates are genuinely validated instead of disabling verification just to make tests pass.

## 9. Choosing the Right Boundary for an Existing System

### Case A: Service Depends on Only One Repository

```java
public final class SimpleUserService {
    private final PersonRepository repository;

    public SimpleUserService(PersonRepository repository) {
        this.repository = repository;
    }

    public boolean exists(String loginId) {
        if (loginId == null || loginId.isBlank()) {
            return false;
        }
        return !repository.findByLoginId(loginId).isEmpty();
    }
}
```

In unit tests, **mocking `PersonRepository` directly** is sensible. The test only needs to specify the returned list and assert the `exists` outcome. There is no automatic benefit to adding a new port interface just to forward one method if the codebase does not need it.

### Case B: Service Communicates with Multiple Directories or Hides the Library

```java
public interface PersonDirectory {
    List<DirectoryPerson> findByLoginId(String loginId);
}
```

An application port helps to:

- Keep `PersonEntry`, `Name`, and Spring LDAP exceptions outside business logic.
- Support different implementations for testing, real LDAP, or other approved data sources.
- Standardize the contracts for "not found", "unavailable", and "ambiguous result".
- Place filter protection, query limits, and mapping responsibilities inside the adapter.

Both approaches work; the choice depends on complexity, project conventions, and the boundaries you want to maintain.

## 10. Common Testing Mistakes

| Symptom | Why it is problematic | Fix |
| --- | --- | --- |
| Having to mock 5–10 JNDI classes to test one input check | Test is tightly coupled to library internals | Mock the service's dependency, such as `PersonDirectory` |
| Test mocks repository and concludes the `uid` filter is right | Mocked repository does not generate a real LDAP filter | Write integration tests querying a seeded directory |
| `when(...).thenReturn(...)` duplicates implementation logic | Test fails to catch wrong rules | Write assertions based on business requirements and edge cases |
| `verify(...)` on every getter or mapper call | Test over-specifies implementation details | Only verify interactions that are part of the contract |
| Tests cover only the "found" case | Misses empty, duplicate, invalid input, and infrastructure failures | Add all business-meaningful branches |
| Using `Optional.empty()` to simulate all LDAP errors | Hides the distinction between missing user and unreachable directory | Use semantically clear exceptions per contract |
| Creating LDAP fixtures missing `objectClass` or `sn` | Server rejects entries | Seed compliant schema and validate LDIF before querying |
| Tests depend on real people's usernames/emails | Unstable and creates personal data risk | Use synthetic accounts in an isolated test environment |
| Parallel test runs sharing the same fixed DN | Competing entry creates/deletes, flaky tests | Partition namespaces, use independent fixtures, or reset state |
| Skipping cleanup of connections and temporary entries | Resource exhaustion, side effects on later tests | Clean up fixtures and close resources per library/framework |

## 11. Practice Exercise

Given a service with the requirement "look up group by name":

```java
public record DirectoryGroup(String groupName, int memberCount) {}

public interface GroupDirectory {
    List<DirectoryGroup> findByName(String groupName);
}
```

`GroupLookupService` returns `Optional<DirectoryGroup>`, rejects blank names, and rejects cases where multiple groups share the same name within scope.

**Task A.** Identify the right object to mock for unit testing the service. Do you need to mock `DirContext.search(...)`?

**Task B.** List at least four scenarios that should be tested for the rules above.

**Task C.** When moving to the Spring Data LDAP adapter, which points require integration testing against `groupOfNames` data or a real group schema?

**Task D.** If a Mockito test returns a valid group, can you conclude that the bind user has permission to read the `member` attribute on the LDAP server?

### Suggested Answers

- **A:** Mock `GroupDirectory` (or the repository if the service depends directly on the repository). You do not need to mock `DirContext` to test the service's business branches.
- **B:** Blank name → reject without calling directory; 0 groups → `Optional.empty()`; 1 group → return accurate data; multiple groups → report ambiguous result. Infrastructure errors can also be added.
- **C:** Verify group object class/schema, naming attribute (such as `cn`), DN/base DN, member attribute (`member` or server convention), mapping multiple member DNs, proper filter escaping, and ACLs.
- **D:** No. A mock returning pre-programmed data does not verify real server ACLs; you need integration tests with the corresponding bind account and permissions.

## 12. Key Takeaways

In Spring Data LDAP testing, **mock at the boundary the service actually depends on**: `PersonDirectory` or `PersonRepository`. Use unit tests to verify **validation, business rules, empty/duplicate results, and error handling**. There is no need to recreate `ContextSource`, `DirContext`, `NamingEnumeration`, or the entire LDAP search pipeline with mocks.

The other half of the strategy is **integration testing against a directory with controlled schema and data**. Only that layer can verify query behavior through `LdapTemplate`/repositories, entry/DN/attribute mapping, filter escaping, CRUD, ACLs, TLS, and server configuration. Both test groups complement each other and pinpoint bugs in the right place.

## References

1. [Spring Data LDAP — Usage](https://docs.spring.io/spring-data/ldap/reference/ldap/usage.html): repositories and entry mapping.
2. [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html): `@Entry`, `@Id`, `@Attribute`, and DNs.
3. [Spring LDAP — Testing](https://docs.spring.io/spring-ldap/reference/testing.html): LDAP testing tools.
4. [JUnit 5 User Guide](https://docs.junit.org/current/user-guide/): `@Test`, `@BeforeEach`, and JUnit Jupiter.
5. [Mockito — Official Site](https://site.mockito.org/): mocking, stubbing, and verifying interactions.
6. [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html); [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html).
