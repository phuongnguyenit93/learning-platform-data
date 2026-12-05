# Testing `LdapTemplate` with a Mocked `ContextSource`

In **Spring LDAP**, `LdapTemplate` takes a `ContextSource` to create a JNDI context (`DirContext`), execute searches or entry operations, and then release resources. When you need to verify Java code that builds queries, invokes `LdapTemplate`, and processes results, it is not always necessary to start an LDAP server. You can **mock `ContextSource` and `DirContext`**, provide `SearchResult` instances in memory, and still run the real `LdapTemplate`.

This lesson belongs to the **Testing** chapter of the **SPRING_LDAP** module. The goal is to write unit tests for the `LdapTemplate` search flow, verifying base DNs, filters, scopes, result mapping, and resource cleanup. Areas involving schemas, authentication, TLS connections, pooling, access permissions, and real LDAP server behavior still require integration testing.

## 1. Test Scope and Architecture

The normal execution flow:

```text
DirectoryService / Repository
        │
        ▼
   LdapTemplate
        │
        ▼
  ContextSource
        │  getReadOnlyContext()
        ▼
    DirContext ─────► LDAP server
        │
        ▼
 NamingEnumeration<SearchResult>
        │
        ▼
  AttributesMapper / ContextMapper
        │
        ▼
   List<DTO>
```

In a unit test, keep the **real `LdapTemplate`** and replace the two JNDI boundary components using Mockito:

```text
Real DirectoryService / Repository
        │
        ▼
  Real LdapTemplate
        │
        ▼
Mocked ContextSource ─────► Mocked DirContext
                                   │
                                   ▼
                      SearchResult created in JVM
                                   │
                                   ▼
                          Real Mapper → DTO
```

This lets you verify which parameters `LdapTemplate` actually passes to `DirContext.search(...)`, what data the mapper returns, and whether resources are closed. You are **not** verifying whether the server accepts the filter, whether the schema returns the expected attributes, or whether bind/TLS succeeds.

| Component | Real or Mocked? | Purpose |
| --- | --- | --- |
| Application repository/service class | Real | Test business behavior |
| `LdapTemplate` | Real | Test JNDI call orchestration and mapping |
| `ContextSource` | Mock | Supply a fake `DirContext` without opening sockets |
| `DirContext` | Mock | Return search results or throw simulated errors |
| `NamingEnumeration<SearchResult>` | In-memory fixture | Reproduce result sets and resource close state |
| `AttributesMapper` | Real | Verify attribute-to-DTO conversion |

**Example prerequisites:** Java 17+, Spring LDAP Core, JUnit Jupiter (JUnit 5), and Mockito. Java classes are placed in package `com.example.ldap`. Declare dependencies `org.springframework.ldap:spring-ldap-core`, `org.junit.jupiter:junit-jupiter`, and `org.mockito:mockito-core`; use the versions managed by your project's BOM or declare compatible versions explicitly. If using Gradle, enable `useJUnitPlatform()` for JUnit 5.

## 2. Building a Repository Using the Real `LdapTemplate`

Suppose an application needs to look up users by `uid` under `ou=people` and return their ID and display name. We place the query in a repository and return results as a `Person` record.

Create `src/main/java/com/example/ldap/PersonDirectory.java`:

```java
package com.example.ldap;

import java.util.List;
import javax.naming.directory.Attributes;
import javax.naming.directory.SearchControls;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class PersonDirectory {

    private final LdapTemplate ldapTemplate;

    public record Person(String uid, String fullName) {}

    public PersonDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<Person> findByUid(String uid) {
        AttributesMapper<Person> mapper = (Attributes attrs) ->
                new Person(
                        (String) attrs.get("uid").get(),
                        (String) attrs.get("cn").get()
                );

        return ldapTemplate.search(
                query()
                        .base("ou=people")
                        .searchScope(SearchControls.SUBTREE_SCOPE)
                        .where("uid").is(uid),
                mapper
        );
    }
}
```

Here:

- `query().base("ou=people")` specifies a base DN relative to the application's `ContextSource` configuration.
- `searchScope(SearchControls.SUBTREE_SCOPE)` searches across the entire subtree.
- `where("uid").is(uid)` builds a filter using Spring LDAP's query builder, which escapes the value.
- `AttributesMapper<Person>` converts the returned attributes into a `Person` record.

The mapper in this example focuses on valid data, assuming `uid` and `cn` exist and are strings. In a real project, you need clear rules for missing, empty, multi-valued, and `byte[]` attributes; those cases should have dedicated mapper unit tests. Using `LdapQueryBuilder` avoids concatenating an LDAP filter from unescaped input.

## 3. Mocking `ContextSource` and `DirContext` with Mockito

`ContextSource` provides the context for `LdapTemplate`. For read operations, `LdapTemplate` obtains a context via `getReadOnlyContext()`. Configure this method to return a mocked `DirContext`:

```java
ContextSource contextSource = mock(ContextSource.class);
DirContext context = mock(DirContext.class);

when(contextSource.getReadOnlyContext()).thenReturn(context);

LdapTemplate ldapTemplate = new LdapTemplate(contextSource);
PersonDirectory directory = new PersonDirectory(ldapTemplate);
```

There is no need for a real `LdapContextSource`, host, port, password, or actual bind call. However, mocking only `ContextSource` is not enough: if `DirContext.search(...)` is not stubbed, Mockito typically returns `null`, not an iterable JNDI result set. You need to construct the corresponding `SearchResult` data and `NamingEnumeration`.

### Reusable `NamingEnumeration` Fixture

JNDI returns a `NamingEnumeration<SearchResult>` instead of a `List`. To avoid depending on Mockito to simulate sequential `hasMore()` and `next()` calls, write a small fixture that behaves like a real enumeration.

Place the following class **inside** the `PersonDirectoryTest` test class (shown in full in the next section):

```java
private static final class InMemoryResults
        implements NamingEnumeration<SearchResult> {

    private final Iterator<SearchResult> iterator;
    boolean closed;

    InMemoryResults(SearchResult... entries) {
        iterator = List.of(entries).iterator();
    }

    @Override
    public boolean hasMore() {
        return iterator.hasNext();
    }

    @Override
    public SearchResult next() {
        return iterator.next();
    }

    @Override
    public boolean hasMoreElements() {
        return hasMore();
    }

    @Override
    public SearchResult nextElement() {
        return next();
    }

    @Override
    public void close() {
        closed = true;
    }
}
```

This fixture is enough to return entries one by one, signal when results are exhausted, and record `close()`. This is simulation at the **JNDI API** level, not a mock LDAP server with schemas, indexes, or matching rules.

## 4. Writing the JUnit 5 Test Suite

Create `src/test/java/com/example/ldap/PersonDirectoryTest.java`. The snippet below is the **complete test file**, including the `InMemoryResults` fixture shown above.

```java
package com.example.ldap;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.Iterator;
import java.util.List;
import java.util.Locale;
import javax.naming.Name;
import javax.naming.NamingEnumeration;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;
import javax.naming.ldap.LdapName;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;

class PersonDirectoryTest {

    private ContextSource contextSource;
    private DirContext context;
    private PersonDirectory directory;

    @BeforeEach
    void setUp() {
        contextSource = mock(ContextSource.class);
        context = mock(DirContext.class);

        when(contextSource.getReadOnlyContext()).thenReturn(context);
        directory = new PersonDirectory(new LdapTemplate(contextSource));
    }

    @Test
    void returnsMappedPersonAndUsesExpectedSearchParameters()
            throws Exception {

        Attributes attributes = new BasicAttributes(true);
        attributes.put("uid", "u01");
        attributes.put("cn", "Nguyễn An");

        InMemoryResults results = new InMemoryResults(
                new SearchResult("uid=u01", null, attributes));

        when(context.search(
                any(Name.class),
                eq("(uid=u01)"),
                any(SearchControls.class)
        )).thenReturn(results);

        List<PersonDirectory.Person> actual = directory.findByUid("u01");

        assertEquals(
                List.of(new PersonDirectory.Person("u01", "Nguyễn An")),
                actual
        );

        ArgumentCaptor<Name> baseCaptor =
                ArgumentCaptor.forClass(Name.class);
        ArgumentCaptor<SearchControls> controlsCaptor =
                ArgumentCaptor.forClass(SearchControls.class);

        verify(context).search(
                baseCaptor.capture(),
                eq("(uid=u01)"),
                controlsCaptor.capture()
        );

        assertEquals(new LdapName("ou=people"), baseCaptor.getValue());
        assertEquals(
                SearchControls.SUBTREE_SCOPE,
                controlsCaptor.getValue().getSearchScope()
        );
        assertTrue(results.closed);
        verify(context).close();
    }

    @Test
    void returnsEmptyListWhenSearchHasNoMatches() throws Exception {
        InMemoryResults results = new InMemoryResults();

        when(context.search(
                any(Name.class),
                eq("(uid=missing)"),
                any(SearchControls.class)
        )).thenReturn(results);

        assertTrue(directory.findByUid("missing").isEmpty());
        assertTrue(results.closed);
        verify(context).close();
    }

    @Test
    void escapesUserSuppliedFilterValue() throws Exception {
        InMemoryResults results = new InMemoryResults();

        when(context.search(
                any(Name.class),
                anyString(),
                any(SearchControls.class)
        )).thenReturn(results);

        directory.findByUid("a*)(uid=*");

        ArgumentCaptor<String> filterCaptor =
                ArgumentCaptor.forClass(String.class);

        verify(context).search(
                any(Name.class),
                filterCaptor.capture(),
                any(SearchControls.class)
        );

        // The input string is a uid value, not filter syntax.
        // Normalize hex letter casing so the assertion depends less on representation.
        assertEquals(
                "(uid=a\\2a\\29\\28uid=\\2a)",
                filterCaptor.getValue().toLowerCase(Locale.ROOT)
        );
        assertTrue(results.closed);
        verify(context).close();
    }

    @Test
    void translatesJndiCommunicationFailureAndClosesContext()
            throws Exception {

        when(context.search(
                any(Name.class),
                anyString(),
                any(SearchControls.class)
        )).thenThrow(
                new javax.naming.CommunicationException("LDAP unavailable")
        );

        assertThrows(
                org.springframework.ldap.CommunicationException.class,
                () -> directory.findByUid("u01")
        );
        verify(context).close();
    }

    private static final class InMemoryResults
            implements NamingEnumeration<SearchResult> {

        private final Iterator<SearchResult> iterator;
        boolean closed;

        InMemoryResults(SearchResult... entries) {
            iterator = List.of(entries).iterator();
        }

        @Override
        public boolean hasMore() {
            return iterator.hasNext();
        }

        @Override
        public SearchResult next() {
            return iterator.next();
        }

        @Override
        public boolean hasMoreElements() {
            return hasMore();
        }

        @Override
        public SearchResult nextElement() {
            return next();
        }

        @Override
        public void close() {
            closed = true;
        }
    }
}
```

### Explaining the Four Test Cases

| Test Case | What Is Verified | If It Fails, Check |
| --- | --- | --- |
| Valid result | Filter `(uid=u01)`, base `ou=people`, scope `SUBTREE_SCOPE`, mapper returns the right DTO | Query builder, attribute names, how `SearchControls` is created |
| No results | Returns an empty list, still closes enumeration/context | How `NamingEnumeration` is iterated and list handling |
| Value with filter characters | Special characters in `uid` are escaped before passing to JNDI | Manual filter concatenation or bypassing `LdapQueryBuilder` |
| JNDI communication failure | `LdapTemplate` translates checked JNDI exceptions into Spring LDAP exceptions and closes the context | `DirContext` stubbing, exception translation, or resource cleanup |

All four cases use the real `LdapTemplate`, so they verify more than a mock of `LdapOperations` that only returns a pre-built DTO. On the other hand, because `DirContext` is mocked, the search results are completely determined by the test, regardless of whether the filter would actually match LDAP data on a server.

### Why Capture Parameters Instead of Only Comparing DTOs?

A test that only asserts `List<Person>` has one person can still pass when the repository constructs the **wrong** base DN or scope, because the mock returns test-prepared data. `ArgumentCaptor<Name>` and `ArgumentCaptor<SearchControls>` let you inspect the search query actually constructed. Use `new LdapName("ou=people")` for structural DN comparison; avoid splitting DNs manually by commas.

The filter test uses input containing `*`, `(`, and `)` to highlight the difference between a search **value** and filter **syntax**. Cases with backslashes or NUL bytes are also worth adding, especially for code that takes filter values from users. Checking escaping with mocks helps catch filter-building bugs, though it does not replace testing against a real schema and server.

## 5. Common Pitfalls When Mocking `ContextSource`

### Distinguish Read and Write Methods

For read operations such as `search`, `LdapTemplate` uses a read-only context from `getReadOnlyContext()`. For operations that modify entries, you may need to mock `getReadWriteContext()` and the corresponding JNDI methods such as `bind`, `modifyAttributes`, or `unbind`. Do not reuse a search-only stub as-is for write operations and mistakenly conclude that production code failed to call the context.

### Watch Out for `DirContext.search` Overloads

JNDI provides multiple overloads, for example:

```java
NamingEnumeration<SearchResult> search(
        Name name, String filter, SearchControls controls);

NamingEnumeration<SearchResult> search(
        String name, String filter, SearchControls controls);

NamingEnumeration<SearchResult> search(
        Name name, String filterExpr, Object[] filterArgs,
        SearchControls controls);
```

These are distinct methods to Mockito. The example in this lesson stubs `search(Name, String, SearchControls)`, which matches how `LdapTemplate` calls through `Name`. If you change how the API is called or the version of code in use, re-check which overload the application actually invokes. Stubbing the wrong overload usually manifests as a `null` result or an error while iterating the enumeration, not an LDAP server error.

### Construct `SearchResult` with the Data the Mapper Uses

`new SearchResult("uid=u01", null, attributes)` supplies the relative name and `Attributes`. For the `AttributesMapper` in this example, attributes are what matter. If you switch to `ContextMapper` and read the DN from `DirContextOperations`, you must also account for the base DN, the `SearchResult` name, whether the name is relative (`isRelative`), and the context details reconstructed by Spring LDAP. A mock that only supplies enough data for `AttributesMapper` may not suffice for testing DNs in `ContextMapper`.

### Resource Cleanup Is Also Behavior to Test

After a successful search or exhausting results, `LdapTemplate` is responsible for closing the `NamingEnumeration` and returning/closing the `DirContext`. When an error occurs, the context must also be released. The assertions `assertTrue(results.closed)` and `verify(context).close()` show that code execution passes through the cleanup branch. With pooling, calling `close()` on a proxy may correspond to **returning the context to the pool**, so mock tests only verify the close call, not actual pool operation.

### Do Not Let Mocks Hide Configuration Errors

A mocked `ContextSource` has no host, credentials, TLS configuration, or base suffix. If real code uses `LdapContextSource` with base `dc=example,dc=org`, understand that the base `ou=people` in the unit test may be a relative base; the full query target is determined by environment configuration and the context class. Unit tests verify what the repository builds; integration tests verify the complete path to the directory.

## 6. Choosing the Right Test Type for Your Goal

| Goal | Testing Approach | Needs an LDAP Server? |
| --- | --- | --- |
| Rules for converting an `Attributes` to a DTO | Call `AttributesMapper` directly with `BasicAttributes` | No |
| Repository building queries and mapping results via `LdapTemplate` | Real `LdapTemplate` + mocked `ContextSource`/`DirContext` | No |
| Service handling results from a repository | Mock the repository or `LdapOperations` at the service boundary | No |
| Whether filter, schema, and scope return the right directory entry | Integration test with a test LDAP server | Yes |
| Authentication, read/write permissions, LDAPS/StartTLS, pooling, referrals | Integration test with the appropriate LDAP configuration | Yes |
| ODM actually mapping annotations and reading/writing entries | Integration test of the ODM path (or dedicated ODM infrastructure) | Usually yes |

Do not call a test with a mocked `ContextSource` an *LDAP integration test*: it does not open any network connection. At the same time, there is no need to boot a Spring ApplicationContext for this example because constructor injection of `LdapTemplate` and the repository is sufficient to wire components in the test. If the application has complex bean configuration, test that configuration in a separate layer.

## 7. Hands-On Exercises

1. Add an `mail` field to the `Person` record; decide its value when the attribute is absent and add a unit test.
2. Add two `SearchResult` entries to `InMemoryResults` and verify `findByUid` returns two DTOs in the order provided by the enumeration (while noting that the server does not guarantee order without an explicit sort control).
3. Temporarily change the repository from `SUBTREE_SCOPE` to `ONELEVEL_SCOPE`; observe the `SearchControls` assertion catch the change.
4. Create a `SearchResult` missing `cn` to observe the mapping error and define an appropriate error contract for the application.
5. Write an integration test with an LDAP test server, using the same fixture data, to verify the real filter, base DN, schema, and access permissions.

**Completion criteria:** Learners can explain the boundary between a mocked `ContextSource` and a real LDAP server, build `SearchResult` and `NamingEnumeration` in memory, test the `LdapTemplate` call path with Mockito/JUnit 5, assert filters and search scopes, verify resource cleanup, and identify which behaviors still need verification via integration tests.
