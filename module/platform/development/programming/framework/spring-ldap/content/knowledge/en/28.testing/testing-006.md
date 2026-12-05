# Testing Search Scope, Filters, and DNs

In **Spring LDAP**, searching for an entry depends on three factors working together: **search base (starting DN)**, **search scope (tree traversal boundary)**, and **LDAP filter (matching condition)**. Getting even one factor wrong can cause the application to miss valid accounts, return extra users from another branch, or misinterpret user input. Testing these three factors is an essential part of the **Testing** chapter in the **SPRING_LDAP** module.

This lesson builds a fixed LDAP directory tree, executes search requests using a real `LdapTemplate` against the UnboundID In-Memory Directory Server, and verifies results across scopes, filter safety, and DN handling. The same principles apply to `LdapClient` and ODM when accessing a directory via Spring LDAP. Authentication, TLS, pooling, and authorization still require their own dedicated tests; a query that passes on a test server does not prove that the operational configuration is secure.

## 1. Understanding the Three Components of an LDAP Search

A typical search request can be viewed as a triplet:

```text
                   SEARCH REQUEST
    ┌─────────────────────────────────────┐
    │ Base DN  : ou=people,...            │
    │ Scope    : BASE / ONELEVEL / SUBTREE│
    │ Filter   : (uid=an)                 │
    └─────────────────────────────────────┘
                      │
                      ▼
                 LDAP server
                      │
                      ▼
               Matching entries
                      │
                      ▼
          AttributesMapper / DTO
```

| Component | What Does It Control? | Common Mistake |
| --- | --- | --- |
| **Base DN** | Which entry serves as the root of the search area | Missing or duplicated suffix; searching the wrong OU |
| **Search scope** | Search only the base entry, direct children only, or the entire subtree | Accidentally swapping `ONELEVEL_SCOPE` with `SUBTREE_SCOPE` |
| **LDAP filter** | Which entries within the chosen scope satisfy the condition | Concatenating unescaped input strings; confusing `*` with a literal character |
| **Mapping** | Which entry fields are populated into Java objects | Reading the wrong attribute, mishandling multi-valued attributes or DNs |

With Spring LDAP, `LdapQueryBuilder` explicitly declares base, scope, and filter, while `LdapTemplate.search(...)` dispatches the request through `ContextSource`. To conclude that a search works, you must verify **the results actually processed by an LDAP server**, in addition to confirming that the mapper is invoked.

## 2. Designing a DIT That Exposes Scope Bugs

A **DIT** (*Directory Information Tree*) is a hierarchy of LDAP entries. In this example, the naming context is `dc=example,dc=org`:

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

Full DNs:

| Entry | DN |
| --- | --- |
| People branch | `ou=people,dc=example,dc=org` |
| User An | `uid=an,ou=people,dc=example,dc=org` |
| User Binh | `uid=binh,ou=people,dc=example,dc=org` |
| Contractors branch | `ou=contractors,ou=people,dc=example,dc=org` |
| External user | `uid=external,ou=contractors,ou=people,dc=example,dc=org` |
| Developers group | `cn=developers,ou=groups,dc=example,dc=org` |

The `uid=external` entry placed **one level deeper** is the key to distinguishing single-level search from subtree search. If the fixture only contains `an` and `binh` directly under `ou=people`, both scopes easily return identical results, preventing the test from catching scope bugs.

A good test designs data so that **every defect alters the observable output**. Avoid creating a huge unrelated fixture and then merely asserting "the list is not empty."

## 3. Search Scope: BASE, ONELEVEL, and SUBTREE

In JNDI, `SearchControls` defines three constants:

| JNDI / Spring LDAP | Meaning | With base `ou=people` and filter `(objectClass=inetOrgPerson)` |
| --- | --- | --- |
| `SearchControls.OBJECT_SCOPE` | Inspects only the base entry itself (*LDAP base scope*) | No users, because the base is an `organizationalUnit` |
| `SearchControls.ONELEVEL_SCOPE` | Inspects **direct children**, excluding base and grandchildren | `an`, `binh` |
| `SearchControls.SUBTREE_SCOPE` | Inspects base and **all** entries beneath it | `an`, `binh`, `external` |

If you change the base to `uid=an,ou=people` with filter `(uid=an)`, `OBJECT_SCOPE` returns the `an` entry itself. Therefore, you cannot say a scope always returns empty or always returns results: **base and filter** also participate in determining the result.

To test scope properly, include at least both direct children and grandchild entries, and compare **the exact set of returned DNs or UIDs**. Avoid checking only `assertFalse(results.isEmpty())`.

### Comparing Results Without Relying on LDAP Ordering

Standard LDAP does not guarantee the order of entries returned by a server unless sorting is requested. An assertion like `assertEquals(List.of("an", "binh"), actual)` can fail intermittently even when the result set is right. Check the size and compare as a set instead:

```java
assertEquals(2, actual.size());
assertEquals(Set.of("an", "binh"), Set.copyOf(actual));
```

Checking the size separately also catches duplicate results that converting directly to a `Set` might hide.

## 4. Building an Integration Test with UnboundID and `LdapTemplate`

The example uses **Java 17+**, Spring LDAP Core, the UnboundID LDAP SDK, and JUnit Jupiter. LDAP data resides in memory, while communication runs over **real LDAP protocol and TCP loopback**; `DirContext` is not mocked.

With Gradle, when dependency versions are already managed by the project:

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

If there is no BOM/dependency management, declare compatible versions for these dependencies. The `javax.naming.*` classes belong to the JDK's built-in JNDI; no extra dependency is needed.

Create `src/test/java/com/example/ldap/SearchScopeFilterDnTest.java`. Each test has its own server, so creating a new DN in one test never affects another. The code below is a **complete test class**:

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
import javax.naming.directory.SearchControls;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

class SearchScopeFilterDnTest {

    private static final String BASE = "dc=example,dc=org";
    private static final String PEOPLE = "ou=people," + BASE;
    private static final String ADMIN_DN = "cn=Directory Manager";
    private static final String PASSWORD = "local-test-only";

    private InMemoryDirectoryServer server;
    private LdapTemplate ldap;

    @BeforeEach
    void startServer() throws Exception {
        InMemoryDirectoryServerConfig config =
                new InMemoryDirectoryServerConfig(BASE);

        config.setListenerConfigs(
                InMemoryListenerConfig.createLDAPConfig(
                        "test-ldap",
                        InetAddress.getByName("127.0.0.1"),
                        0,
                        null
                )
        );
        config.addAdditionalBindCredentials(ADMIN_DN, PASSWORD);

        server = new InMemoryDirectoryServer(config);
        try {
            server.startListening();

            // Create parent entries before child entries.
            server.addEntries(
                    new Entry(BASE,
                            new Attribute("objectClass", "top", "domain"),
                            new Attribute("dc", "example")),

                    new Entry(PEOPLE,
                            new Attribute("objectClass", "top",
                                    "organizationalUnit"),
                            new Attribute("ou", "people")),

                    person("uid=an," + PEOPLE, "an", "Nguyễn An", "Nguyễn"),
                    person("uid=binh," + PEOPLE, "binh",
                            "Bình Trần", "Trần"),

                    new Entry("ou=contractors," + PEOPLE,
                            new Attribute("objectClass", "top",
                                    "organizationalUnit"),
                            new Attribute("ou", "contractors")),

                    person("uid=external,ou=contractors," + PEOPLE,
                            "external", "External User", "User"),

                    new Entry("ou=groups," + BASE,
                            new Attribute("objectClass", "top",
                                    "organizationalUnit"),
                            new Attribute("ou", "groups")),

                    new Entry("cn=developers,ou=groups," + BASE,
                            new Attribute("objectClass", "top",
                                    "groupOfNames"),
                            new Attribute("cn", "developers"),
                            new Attribute("member", "uid=an," + PEOPLE))
            );

            LdapContextSource source = new LdapContextSource();
            source.setUrl(
                    "ldap://127.0.0.1:" + server.getListenPort());
            source.setBase(BASE);
            source.setUserDn(ADMIN_DN);
            source.setPassword(PASSWORD);
            source.setPooled(false);
            source.afterPropertiesSet();

            ldap = new LdapTemplate(source);
        } catch (Exception e) {
            server.shutDown(true);
            throw e;
        }
    }

    private static Entry person(String dn, String uid, String cn, String sn) {
        return new Entry(
                dn,
                new Attribute("objectClass", "top", "person",
                        "organizationalPerson", "inetOrgPerson"),
                new Attribute("uid", uid),
                new Attribute("cn", cn),
                new Attribute("sn", sn)
        );
    }

    @AfterEach
    void stopServer() {
        if (server != null) {
            server.shutDown(true);
        }
    }

    private List<String> searchUserIds(String base, int scope) {
        return ldap.search(
                query()
                        .base(base)
                        .searchScope(scope)
                        .where("objectClass").is("inetOrgPerson"),
                (AttributesMapper<String>) attributes ->
                        (String) attributes.get("uid").get()
        );
    }

    private List<String> searchByUid(String uid) {
        return ldap.search(
                query()
                        .base("ou=people")
                        .searchScope(SearchControls.SUBTREE_SCOPE)
                        .where("uid").is(uid),
                (AttributesMapper<String>) attributes ->
                        (String) attributes.get("uid").get()
        );
    }

    @Test
    void baseScopeSearchesOnlyTheBaseEntry() {
        List<String> ous = ldap.search(
                query()
                        .base("ou=people")
                        .searchScope(SearchControls.OBJECT_SCOPE)
                        .where("objectClass").is("organizationalUnit"),
                (AttributesMapper<String>) attributes ->
                        (String) attributes.get("ou").get()
        );

        assertEquals(List.of("people"), ous);

        // Also use BASE scope, with the user's entry as the base.
        List<String> user = ldap.search(
                query()
                        .base("uid=an,ou=people")
                        .searchScope(SearchControls.OBJECT_SCOPE)
                        .where("uid").is("an"),
                (AttributesMapper<String>) attributes ->
                        (String) attributes.get("uid").get()
        );

        assertEquals(List.of("an"), user);
    }

    @Test
    void oneLevelExcludesGrandchildrenAndOtherBranches() {
        List<String> actual = searchUserIds(
                "ou=people", SearchControls.ONELEVEL_SCOPE);

        assertEquals(2, actual.size());
        assertEquals(Set.of("an", "binh"), Set.copyOf(actual));
    }

    @Test
    void subtreeIncludesGrandchildren() {
        List<String> actual = searchUserIds(
                "ou=people", SearchControls.SUBTREE_SCOPE);

        assertEquals(3, actual.size());
        assertEquals(Set.of("an", "binh", "external"),
                Set.copyOf(actual));
    }

    @Test
    void aNarrowerBaseChangesTheCandidateSet() {
        List<String> actual = searchUserIds(
                "ou=contractors,ou=people",
                SearchControls.ONELEVEL_SCOPE);

        assertEquals(List.of("external"), actual);
    }

    @Test
    void escapedFilterValuesCannotBecomeWildcards() {
        assertEquals(List.of("an"), searchByUid("an"));

        // If concatenated as (uid=*) manually, * becomes a wildcard.
        // Query builder .is("*") must treat it as a literal value.
        assertTrue(searchByUid("*").isEmpty());

        // Input containing filter syntax is still treated solely as a uid value.
        assertTrue(searchByUid("an*)(uid=*").isEmpty());
    }

    @Test
    void dnEscapingAndFilterEscapingAreDifferent() throws Exception {
        String uid = "doe, jane";

        // A comma must be escaped inside an RDN.
        String relativeDnText = "uid="
                + Rdn.escapeValue(uid) + ",ou=people";
        LdapName relativeDn = new LdapName(relativeDnText);

        server.add(person(
                relativeDn + "," + BASE, uid, "Jane Doe", "Doe"));

        String viaDn = ldap.lookup(
                relativeDn,
                (AttributesMapper<String>) attributes ->
                        (String) attributes.get("uid").get()
        );

        assertEquals(uid, viaDn);

        // In a filter, a comma does not act as a DN separator.
        assertEquals(List.of(uid), searchByUid(uid));
    }

    @Test
    void otherOrganizationalUnitIsOutsidePeopleBase() {
        List<String> actual = searchUserIds(
                "ou=people", SearchControls.SUBTREE_SCOPE);

        // The group entry has objectClass=groupOfNames and lives in a different branch.
        assertEquals(3, actual.size());
        assertTrue(!actual.contains("developers"));
    }
}
```

**Reading the fixture boundaries correctly:** `server.addEntries(...)` takes **full** DNs such as `uid=an,ou=people,dc=example,dc=org`. Conversely, `LdapContextSource.setBase(BASE)` already configures the suffix `dc=example,dc=org`, so `query().base("ou=people")` and `ldap.lookup(new LdapName("uid=an,ou=people"), ...)` use **relative DNs**. Passing a full DN as the search base in this setup can duplicate the suffix and cause a `NameNotFoundException`.

**Reading result scopes correctly:** `oneLevelExcludesGrandchildrenAndOtherBranches` returns only `an` and `binh` because `external` is a grandchild, while `developers` belongs to another branch and a different `objectClass`. `subtreeIncludesGrandchildren` must additionally return `external`. A test that only checks the count without verifying the UID set could miss cases where the wrong user is returned.

## 5. Testing Filters: Literal Values, Wildcards, and Compound Conditions

LDAP filters have their own syntax, specified in RFC 4515. Examples:

| Filter | Meaning |
| --- | --- |
| `(uid=an)` | Matches `uid` equal to `an` according to the matching rule |
| `(uid=*)` | Checks that the `uid` attribute is present |
| `(uid=an*)` | Matches values starting with `an` via substring matching |
| `(&(objectClass=inetOrgPerson)(uid=an))` | AND: both conditions hold |
| `(|(uid=an)(uid=binh))` | OR: at least one condition holds |
| `(!(uid=an))` | NOT: negates the condition |
| `(uid=\2a)` | Searches for a **literal asterisk** inside `uid`, not a wildcard |

Because `*` can represent a wildcard, `(uid=*)` and `(uid=\2a)` have completely different meanings. This is why tests must include both ordinary values and strings containing special characters.

### Building Safe Filters with `LdapQueryBuilder`

Input coming from HTTP requests, forms, or message queues **must be treated as a value**, never concatenated directly into LDAP filter syntax.

Avoid doing this:

```java
// User input may contain *, (, ), or backslashes.
String unsafeFilter = "(uid=" + userInput + ")";
```

Use this instead:

```java
ldapTemplate.search(
        query()
                .base("ou=people")
                .searchScope(SearchControls.SUBTREE_SCOPE)
                .where("uid").is(userInput),
        (AttributesMapper<String>) attributes ->
                (String) attributes.get("cn").get()
);
```

`LdapQueryBuilder` escapes filter values before sending them to the LDAP server. In an **LDAP filter string** per RFC 4515, special characters are typically escaped as follows:

| Character in Value | Escaped Form in Filter |
| --- | --- |
| `*` | `\2a` |
| `(` | `\28` |
| `)` | `\29` |
| `\` | `\5c` |
| NUL byte | `\00` |

When the input value is literally `*`, `.is("*")` means matching a string containing an asterisk; it does not mean `(uid=*)`. In the test code, `searchByUid("*")` must return empty because the fixture contains no account whose UID is an asterisk.

If the business requirement genuinely calls for prefix or wildcard search, design a **dedicated substring search operation**, validate/constrain the input, and build the filter with an API that escapes properly. Never turn an "exact UID lookup" method into a wildcard search by letting users supply raw filter syntax.

### Testing Filters via Server Results and Call Inspection

Two complementary verification levels exist:

- **Repository unit tests with Mockito:** use `ArgumentCaptor` to capture the filter passed to `DirContext.search(...)`, asserting the base, scope, and exact filter string. No LDAP server required.
- **Integration tests with embedded LDAP:** craft a fixture whose results clearly separate literals from wildcards, call the real `LdapTemplate`, and compare what the server returns. This is how the test above verifies filter semantics.

A syntactically valid filter is not guaranteed to produce the same results on a production server: value matching rules and attribute types depend on the **LDAP schema/matching rules**. For Active Directory or OpenLDAP-specific attributes, run additional tests against a compatible server.

## 6. Testing DNs and RDNs: Relative Base, Escaping, and Structural Parsing

A **DN** consists of one or more **RDNs**. For example:

```text
uid=an,ou=people,dc=example,dc=org
└─RDN ┘└─RDN─┘└──── base suffix ──┘
```

What needs testing is not just whether a DN string looks right. DNs have escaping rules and component ordering, while `LdapContextSource` may append a base suffix automatically.

### Full DNs and Relative DNs

Suppose:

```java
LdapContextSource source = new LdapContextSource();
source.setBase("dc=example,dc=org");
```

Then:

| Case | Value |
| --- | --- |
| Full DN in LDIF/UnboundID SDK | `uid=an,ou=people,dc=example,dc=org` |
| Relative DN for `LdapTemplate.lookup(...)` | `uid=an,ou=people` |
| Relative search base for all users | `ou=people` |
| Relative search base for contractors | `ou=contractors,ou=people` |

Never guess how suffixes are appended from path strings. Inspect the **`ContextSource` configuration**, use properly structured DNs, and verify against a test server. When changing `ContextSource.setBase(...)`, DN tests should fail if repository code still assumes the old base.

### DN Escaping Differs from Filter Escaping

A comma inside an **RDN value** must be escaped, because an unescaped comma in a DN separates RDNs:

```text
uid=doe\, jane,ou=people,dc=example,dc=org
```

This is the DN of **one** entry whose `uid` is `doe, jane`. If parsed with `String.split(",")`, the application could split the username into multiple bogus RDNs. Java/JNDI provides `LdapName` and `Rdn.escapeValue(...)`, while Spring LDAP offers `LdapNameBuilder` for structured DN construction.

```java
String uid = "doe, jane";
LdapName safeRelativeDn = new LdapName(
        "uid=" + Rdn.escapeValue(uid) + ",ou=people");

System.out.println(safeRelativeDn);
// uid=doe\, jane,ou=people
```

Conversely, when searching by **filter** `(uid=doe, jane)`, the comma is just an ordinary character in the attribute value and does not separate RDNs. Therefore:

- Build **DNs/RDNs** with `LdapName`, `Rdn.escapeValue(...)`, or `LdapNameBuilder`.
- Build **LDAP filters** with `LdapQueryBuilder` or escaping-aware filter classes.
- Never apply filter escaping to a DN, or DN escaping to a filter; the two syntaxes serve different purposes.

When accepting DNs from external inputs, besides escaping RDNs you must also **restrict allowed parent branches**. Checking DN syntax alone does not mean a user should be allowed to read or write in every OU.

### Additional DN Test Cases

| Test Case | Input | Expectation |
| --- | --- | --- |
| Relative DN lookup | `uid=an,ou=people` | Finds entry `an` when `ContextSource` has the base suffix |
| Lookup by RDN containing a comma | `uid=doe\, jane,ou=people` | Returns UID `doe, jane` |
| Search wrong OU | Base `ou=groups`, user filter | Does not return users under `ou=people` |
| Search specific sub-branch | Base `ou=contractors,ou=people` | Returns only members of the contractors branch |
| Invalid DN | Malformed DN string | Rejected by parser or server; never fixed via string splitting |
| Entry with special characters | RDN with `,`, `+`, backslash, or leading/trailing spaces | Built/parsed per DN syntax; looks up the right entry |

For invalid DN cases, you can unit-test `new LdapName(input)` and assert `InvalidNameException`. In integration tests, clarify whether an error is caught during **DN parsing** or returned by the server, rather than expecting every malformed string to reach the LDAP server.

## 7. Testing Search Boundaries and Common Failures

Search failures can stem from different root causes while showing the exact same symptom: "user not found."

| Symptom | Cause to Check | Evidence to Gather |
| --- | --- | --- |
| Entry in child OU not found | Using `ONELEVEL_SCOPE` instead of `SUBTREE_SCOPE` | DIT includes a grandchild entry; scope test yields different results |
| Too many entries returned | Base too broad, filter became a wildcard, or condition omitted | Compare exact UIDs/DNs; test `*` input |
| `NameNotFoundException` | Search base or suffix does not exist | Compare full DN against `ContextSource` configuration |
| `InvalidNameException` | Malformed DN/RDN syntax or unescaped characters | Parse with `LdapName` before sending |
| Invalid filter | Manual filter concatenation or broken escaping | Use query builder; run special-character tests |
| Valid filter returns different results than target server | Different matching rules/schemas | Re-test on a server matching the operational environment |
| Test fails intermittently due to result order | Assumed deterministic entry order from LDAP server | Compare as sets or request explicit sorting |
| Attribute reading error | Mapper assumes attribute always exists or is a `String` | Seed missing/multi-valued cases and write mapper unit tests |
| Search returns empty even though entry exists | Account lacks permission to read attribute/entry on real server | Test authorization with an ACL-configured account |

**Distinguish empty results from errors:** a valid LDAP search matching no entries returns an empty list. A missing base, failed bind, or invalid filter usually raises an exception; never silently convert all connection errors into empty lists, as that masks operational failures.

### Coverage Across Test Types

| Goal | Server-Free Unit Test | UnboundID Integration Test | Production-Matched Test Server |
| --- | --- | --- | --- |
| Mapper reads attributes accurately | Well suited | Yes | Yes |
| Repository builds right base/scope/filter | Mock can capture arguments | Verifies real results | Verifies real results |
| Search scope over DIT and standard filters | Does not test server | Well suited | Can verify further |
| Escaping special characters in filter values | Can capture filter | Well suited | Well suited |
| Custom matching rules/schemas | No | May differ | Necessary |
| Auth/ACL/specialized group behavior | No | Limited | Necessary |
| TLS, referrals, pooling, and network faults | Mock errors at service layer | Partial | Dedicated environment |

When using Spring LDAP, `LdapClient` and ODM operations must still be tested against **a real base DN and server-supplied data** if you want confidence in framework integration. A passing mapper unit test does not guarantee the server returns the expected attributes under a different filter or search scope.

## 8. Hands-On Exercises

1. Add an account `uid=anna` under `ou=people`. Write a test distinguishing exact UID matching from prefix search for `an`, ensuring wildcards are only enabled when business logic explicitly permits them.
2. Move `uid=external` from `ou=contractors` up into `ou=people`. Re-run the `ONELEVEL_SCOPE` test and explain why the result set changes.
3. Add `ou=partners,ou=people` and a user underneath it. Verify that `SUBTREE_SCOPE` includes all branches while `ONELEVEL_SCOPE` includes only direct children.
4. Add an entry whose RDN contains a comma or plus sign. Use `Rdn.escapeValue` to construct the DN and `LdapName` to parse it, then `lookup` that entry.
5. Write a test confirming that searching under base `ou=groups` does not return entries under `ou=people`, even when the UID filter matches.
6. Test inputs `*`, `(`, `)`, backslashes, and Unicode characters via `LdapQueryBuilder`. Verify they are treated as **values** to match.
7. Re-run the tests against an LDAP server matching your deployment environment; note any differences in schemas, matching rules, authorization outcomes, and TLS.

**Completion criteria:** Learners can design a DIT that exposes scope bugs, accurately distinguish `OBJECT_SCOPE`, `ONELEVEL_SCOPE`, and `SUBTREE_SCOPE`, write safe filters for user-supplied values, handle relative/full DNs and RDN escaping properly, use JUnit 5 with a real `LdapTemplate` to verify results on a test LDAP server, and identify behaviors that still require verification in a production-compatible environment.
