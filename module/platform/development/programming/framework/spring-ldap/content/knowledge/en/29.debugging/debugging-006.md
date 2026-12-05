# Diagnosing Missing Entries Caused by Base or Scope

When a **Spring LDAP** application returns an empty list even though an administrator can see the entry in the directory, the cause may lie in the **base DN** (the search starting point) or the **search scope** (the search depth). A completely valid query can still miss the target entry. This is a classic debugging scenario when working with `LdapTemplate`, `LdapClient`, or ODM, especially when `ContextSource` already declares a base DN.

This lesson explains how to determine the **entry's full DN**, distinguish the `LdapContextSource` base from the query base, test `OBJECT_SCOPE`, `ONELEVEL_SCOPE`, and `SUBTREE_SCOPE`, and then confirm the diagnosis with an integration test running a real LDAP server. At the same time, we will separate search-location bugs from other causes such as filters, schemas, read permissions, TLS connections, pooling, or mapping errors. The goal is to fix the **exact base/scope causing the issue** rather than arbitrarily widening every query to the entire directory.

## 1. Recognizing: No Results Differs from Non-Existent Base

Consider a scenario: the application needs to find account `uid=external`, yet the following code returns an empty list:

```java
List<String> found = ldapTemplate.search(
        query()
                .base("ou=people")
                .searchScope(SearchControls.ONELEVEL_SCOPE)
                .where("uid").is("external"),
        (AttributesMapper<String>) attributes ->
                (String) attributes.get("uid").get()
);
```

If `external` resides under `ou=contractors,ou=people`, it is **not a direct child** of `ou=people`. The server can return a successful search status with **0 entries**: no connection error occurred, yet the scope excluded the entry from evaluation.

Distinguish three observable behaviors:

| Observed Behavior | Possible Explanation | Next Investigation Step |
| --- | --- | --- |
| Search succeeds, returns `[]` | Base exists, but no matching entry is in scope, filter does not match, or read permission is restricted | Verify full DN, scope, filter, and bind identity |
| Search/lookup throws `NameNotFoundException` or LDAP `noSuchObject (32)` | Base/DN does not exist or is invisible per server behavior | Check suffix, parent OU, DN construction, and permissions |
| Search returns entry, but DTO is empty/wrong | The entry may have been found; error is in the mapper or returned attributes | Check `AttributesMapper`/`ContextMapper` and requested attributes list |

**Note:** How Spring LDAP handles `NameNotFoundException` can be influenced by version/error-ignoring configuration and server behavior. A server with ACLs can also intentionally hide an entry's existence. Do not rely solely on "exception thrown" vs. "no exception thrown" to conclude the cause before inspecting DN, scope, and the bound account.

## 2. Determining the Exact Full DN in the DIT

The **DIT** (*Directory Information Tree*) is the tree of LDAP entries. Each entry has a **DN** (*Distinguished Name*) identifying its location in the tree. Suppose a test directory has the structure:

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

The full DN of the external user is:

```text
uid=external,ou=contractors,ou=people,dc=example,dc=org
```

Each component has a distinct role:

| DN Component | Meaning |
| --- | --- |
| `uid=external` | RDN of the user entry |
| `ou=contractors` | Direct OU containing the entry |
| `ou=people` | Higher parent OU |
| `dc=example,dc=org` | Naming context/suffix of the sample directory |

If you rely solely on `uid=external` without verifying the parent OU, it is very easy to search mistakenly under `ou=people` with a one-level scope.

**How to gather evidence:** use an LDAP admin tool or an appropriately privileged LDAP client to look up the entry, record its full DN, and compare it against the actual DIT. With user data, record only the DN or minimal attributes needed for diagnosis; do not dump passwords, sensitive data, or the entire directory into logs.

## 3. Distinguishing `ContextSource` Base and Search Base

In Spring LDAP, `LdapContextSource` can declare a shared base DN:

```java
LdapContextSource contextSource = new LdapContextSource();
contextSource.setUrl("ldap://127.0.0.1:1389");
contextSource.setBase("dc=example,dc=org");
contextSource.setUserDn("cn=Directory Manager");
contextSource.setPassword("test-only-password");
contextSource.afterPropertiesSet();

LdapTemplate ldapTemplate = new LdapTemplate(contextSource);
```

This snippet illustrates configuration with **synthetic test-environment addresses and credentials**. For `LdapTemplate` APIs using the context above, the DN or search base passed by application code is normally a **DN relative to** `dc=example,dc=org`.

Examples:

| `ContextSource.setBase(...)` Setting | Base passed to `query().base(...)` | Effective Base DN in Directory |
| --- | --- | --- |
| `dc=example,dc=org` | `ou=people` | `ou=people,dc=example,dc=org` |
| `dc=example,dc=org` | `ou=contractors,ou=people` | `ou=contractors,ou=people,dc=example,dc=org` |
| `dc=example,dc=org` | Empty relative DN | `dc=example,dc=org` |
| `dc=example,dc=org` | `ou=people,dc=example,dc=org` | Risk of **duplicate suffix**, leading to a non-existent DN |
| Empty base | `ou=people,dc=example,dc=org` | That full DN itself, if permitted by the server |

A common mistake is copying the full DN straight from an LDAP tool into `query().base(...)` when `ContextSource` already carries the same suffix. The result can be equivalent to:

```text
ou=people,dc=example,dc=org,dc=example,dc=org
```

This DN does not point to the intended OU.

**Debugging rule:** determine the base configured on `ContextSource` first; only then decide whether the base string in the repository is relative or full. Never concatenate or split DNs using `String.split(",")`, because commas can appear in escaped RDN values. Use `LdapName`, `LdapNameBuilder`, or an appropriate DN-building API.

## 4. The Three Search Scopes and Where They Actually Evaluate

JNDI `SearchControls` defines three scope levels:

| Scope | Which entries are evaluated? | Includes the base itself? | Includes grandchildren/descendants? |
| --- | --- | --- | --- |
| `OBJECT_SCOPE` | Only the single entry at the base | Yes | No |
| `ONELEVEL_SCOPE` | Only **direct** children of the base | No | No |
| `SUBTREE_SCOPE` | The base and all descendants of the base | Yes | Yes |

Suppose the base is `ou=people,dc=example,dc=org` and the filter is `(objectClass=inetOrgPerson)`. According to the DIT in section 2:

| Scope | Expected UIDs |
| --- | --- |
| `OBJECT_SCOPE` | None: `ou=people` itself is an `organizationalUnit` |
| `ONELEVEL_SCOPE` | `an`, `binh` |
| `SUBTREE_SCOPE` | `an`, `binh`, `external` |

If you change the **base** to `uid=an,ou=people,dc=example,dc=org` and the filter to `(uid=an)`, `OBJECT_SCOPE` returns the `an` entry itself. Therefore, always view **base + scope + filter** as a unified parameter set.

### Signs That Distinguish Scope Bugs

When searching for `external` with base `ou=people`:

```text
ONELEVEL_SCOPE
ou=people
├── uid=an       ← Evaluated
├── uid=binh     ← Evaluated
└── ou=contractors  ← Evaluated as a child entry,
    └── uid=external  ← NOT evaluated


SUBTREE_SCOPE
ou=people
├── uid=an       ← Evaluated
├── uid=binh     ← Evaluated
└── ou=contractors  ← Evaluated
    └── uid=external  ← Evaluated
```

Searching with `(uid=external)` under `ONELEVEL_SCOPE` returning 0 entries is completely consistent with LDAP. Switching to `SUBTREE_SCOPE` can fix the query **if business requirements genuinely call for deep search**. If the business rule only allows users directly under an OU, widening the scope could accidentally return users who should not appear. Another option is changing the base to the exact `ou=contractors,ou=people` branch and keeping `ONELEVEL_SCOPE`.

## 5. A Repeatable Diagnostic Workflow

When receiving a report that "the entry exists in LDAP, yet the application cannot find it", execute the steps below in order. Each step requires concrete evidence rather than changing multiple settings at once.

1. **Record the actual request:** which feature invoked the query, what UID/group is being searched, the timestamp, and which environment is running. Do not log passwords or tokens.
2. **Measure the target entry's full DN:** use an LDAP admin client with connection details for the target environment. Check parent OUs, RDN, and suffix.
3. **Inspect `ContextSource`:** confirm LDAP URL, `setBase(...)`, bind identity, and any profile/environment overrides.
4. **Compute the effective base:** compare `query().base(...)` or the base in `LdapTemplate.search(...)` with `ContextSource`'s base. Spot doubled suffixes or wrong OUs.
5. **Inspect the scope:** is the entry at the base itself, a direct child, or a deeper descendant? Compare against `OBJECT_SCOPE`, `ONELEVEL_SCOPE`, and `SUBTREE_SCOPE`.
6. **Temporarily check with a broader yet bounded filter:** in a test environment, use `(objectClass=inetOrgPerson)` or a reliable filter to determine whether any entries exist in the search area. Always keep base/scope small, and avoid scanning an entire production directory.
7. **Inspect the business filter:** use `LdapQueryBuilder` and check attribute names, value types, escaping, schema, and matching rules. If only a single UID yields no results, the issue may not be base/scope.
8. **Verify permissions and mapping:** bind using the exact application account; an ACL can hide entries/attributes. If the search found entries yet the DTO is empty, inspect the mapper.
9. **Change only one variable and re-run tests:** fix the base or scope to match the DN structure and business requirements; add a regression test to prevent recurrence.

This decision tree can be expressed as:

```mermaid
flowchart TD
    A["Search does not find entry"] --> B{"Know the entry's full DN?"}
    B -- "No" --> C["Look up DN with a properly privileged LDAP client"]
    C --> D["Compare ContextSource base + query base"]
    B -- "Yes" --> D
    D --> E{"Does effective base contain entry?"}
    E -- "No" --> F["Fix relative base or OU / suffix"]
    E -- "Yes" --> G{"Does scope cover entry location?"}
    G -- "No" --> H["Choose scope or base matching business requirements"]
    G -- "Yes" --> I["Check filter, read permissions, and mapper"]
    F --> J["Integration test + regression test"]
    H --> J
    I --> J
```

In environments with replication, referrals, or search limits, an entry can also fail to appear due to the **target connection endpoint** or server policy. The tree above isolates base/scope first; it does not claim every missing-entry case is caused solely by those two factors.

## 6. JUnit 5 Example: Reproducing and Fixing Base/Scope Bugs Against a Real LDAP Server

Integration tests should use an **LDAP server that actually executes searches**. This example uses UnboundID In-Memory Directory Server, a real `LdapContextSource`, and a real `LdapTemplate`; it does not mock `DirContext`. Each test gets its own server so it does not depend on other test data.

Requirements: Java 17+, Spring LDAP Core, JUnit Jupiter, and UnboundID LDAP SDK. For a project with a BOM or dependency management:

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

If the project does not manage versions centrally, declare compatible versions for each dependency. Create `src/test/java/com/example/ldap/LdapBaseScopeDebugTest.java`:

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
import java.net.InetAddress;
import java.util.List;
import java.util.Set;
import javax.naming.directory.SearchControls;
import javax.naming.ldap.LdapName;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

class LdapBaseScopeDebugTest {

    private static final String SUFFIX = "dc=example,dc=org";
    private static final String PEOPLE = "ou=people," + SUFFIX;
    private static final String ADMIN_DN = "cn=Directory Manager";
    private static final String PASSWORD = "test-only-password";

    private InMemoryDirectoryServer server;
    private LdapTemplate ldap;

    private static Entry person(String dn, String uid) {
        return new Entry(
                dn,
                new Attribute("objectClass", "top", "person",
                        "organizationalPerson", "inetOrgPerson"),
                new Attribute("uid", uid),
                new Attribute("cn", "Person " + uid),
                new Attribute("sn", uid)
        );
    }

    @BeforeEach
    void setUp() throws Exception {
        InMemoryDirectoryServerConfig config =
                new InMemoryDirectoryServerConfig(SUFFIX);

        config.setListenerConfigs(
                InMemoryListenerConfig.createLDAPConfig(
                        "ldap-test",
                        InetAddress.getByName("127.0.0.1"),
                        0,
                        null
                )
        );
        config.addAdditionalBindCredentials(ADMIN_DN, PASSWORD);

        server = new InMemoryDirectoryServer(config);
        try {
            server.startListening();

            // DIT fixture with direct children and one user in a deeper branch.
            server.addEntries(
                    new Entry(SUFFIX,
                            new Attribute("objectClass", "top", "domain"),
                            new Attribute("dc", "example")),

                    new Entry(PEOPLE,
                            new Attribute("objectClass", "top",
                                    "organizationalUnit"),
                            new Attribute("ou", "people")),

                    person("uid=an," + PEOPLE, "an"),
                    person("uid=binh," + PEOPLE, "binh"),

                    new Entry("ou=contractors," + PEOPLE,
                            new Attribute("objectClass", "top",
                                    "organizationalUnit"),
                            new Attribute("ou", "contractors")),

                    person("uid=external,ou=contractors," + PEOPLE,
                            "external"),

                    new Entry("ou=groups," + SUFFIX,
                            new Attribute("objectClass", "top",
                                    "organizationalUnit"),
                            new Attribute("ou", "groups"))
            );

            LdapContextSource source = new LdapContextSource();
            source.setUrl(
                    "ldap://127.0.0.1:" + server.getListenPort());
            source.setBase(SUFFIX);
            source.setUserDn(ADMIN_DN);
            source.setPassword(PASSWORD);
            source.setPooled(false);
            source.afterPropertiesSet();

            ldap = new LdapTemplate(source);
        } catch (Exception ex) {
            server.shutDown(true);
            throw ex;
        }
    }

    @AfterEach
    void tearDown() {
        if (server != null) {
            server.shutDown(true);
        }
    }

    private List<String> searchUids(String relativeBase, int scope) {
        return ldap.search(
                query()
                        .base(relativeBase)
                        .searchScope(scope)
                        .where("objectClass").is("inetOrgPerson"),
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("uid").get()
        );
    }

    @Test
    void oneLevelFromPeopleDoesNotReachNestedUser() {
        List<String> found =
                searchUids("ou=people", SearchControls.ONELEVEL_SCOPE);

        assertEquals(2, found.size());
        assertEquals(Set.of("an", "binh"), Set.copyOf(found));
    }

    @Test
    void subtreeFromPeopleIncludesNestedUser() {
        List<String> found =
                searchUids("ou=people", SearchControls.SUBTREE_SCOPE);

        assertEquals(3, found.size());
        assertEquals(
                Set.of("an", "binh", "external"), Set.copyOf(found));
    }

    @Test
    void oneLevelFromCorrectNestedBaseFindsExternalUser() {
        List<String> found = searchUids(
                "ou=contractors,ou=people",
                SearchControls.ONELEVEL_SCOPE);

        assertEquals(List.of("external"), found);
    }

    @Test
    void anExistingButWrongBaseReturnsNoUserEntries() {
        List<String> found =
                searchUids("ou=groups", SearchControls.SUBTREE_SCOPE);

        assertTrue(found.isEmpty());
    }

    @Test
    void objectScopeCanLocateAnExactUserDn() {
        List<String> found = searchUids(
                "uid=an,ou=people", SearchControls.OBJECT_SCOPE);

        assertEquals(List.of("an"), found);
    }

    @Test
    void lookupOfMissingExactDnFails() throws Exception {
        LdapName missing =
                new LdapName("uid=unknown,ou=people");

        assertThrows(
                org.springframework.ldap.NameNotFoundException.class,
                () -> ldap.lookup(missing)
        );
    }
}
```

### Interpreting the Test Results

| Test | Simulated Cause | Conclusion |
| --- | --- | --- |
| `oneLevelFromPeopleDoesNotReachNestedUser` | Base points to the right parent branch, but scope is too narrow | Sees only the two direct child users |
| `subtreeFromPeopleIncludesNestedUser` | Keep base, change scope to subtree | Sees nested users as well |
| `oneLevelFromCorrectNestedBaseFindsExternalUser` | Keep one-level scope, change to the target entry's base | Sees only `external` |
| `anExistingButWrongBaseReturnsNoUserEntries` | Base points to a real OU that contains no users | Valid search still returns empty |
| `objectScopeCanLocateAnExactUserDn` | Use the entry's DN as the base | Evaluates only that entry |
| `lookupOfMissingExactDnFails` | Lookup of a non-existent exact DN | Detects an address error distinct from an empty result set |

Most importantly, **there is no single "right scope" for all business cases**. If only users directly inside an OU should be found, `ONELEVEL_SCOPE` is intentionally right; to find contractors in a child OU, changing the base to `ou=contractors,ou=people` may be more appropriate than opening up the entire subtree.

In addition, this test verifies the behavior of **UnboundID with the current fixture**. ACLs, referrals, schemas, matching rules, and search behavior on a production server can differ; to be confident with Active Directory or a custom-configured OpenLDAP instance, re-verify in a compatible environment.

## 7. Separating Base/Scope from Filter, Read Permissions, and Mapping

Even after proving an entry lies within scope, other causes can keep results from matching expectations.

### 7.1 Syntactically Valid Filter That Does Not Match Data

For example:

```java
ldapTemplate.search(
        query()
                .base("ou=people")
                .searchScope(SearchControls.SUBTREE_SCOPE)
                .where("uid").is("external"),
        (AttributesMapper<String>) attrs ->
                (String) attrs.get("uid").get()
);
```

If testing with `(objectClass=inetOrgPerson)` finds the user yet `(uid=external)` does not, check attribute names, values, and matching rules. Use `LdapQueryBuilder` to escape special characters in input; do not build filters directly from user-entered strings.

A useful filter check is comparison: with the exact same base and scope, try a filter guaranteed to match the test entry (such as `(objectClass=inetOrgPerson)`) and then try the business filter. Run this broad check only in a **bounded test dataset**, avoiding wide scans against production LDAP.

### 7.2 Entry Invisible Due to ACLs

The server can enforce search/read permissions based on the **bind account's DN**. An admin account may find an entry while a service account sees nothing or can read only certain attributes. Never switch to admin credentials in production to "fix the bug". Run tests using **the same identity the application uses**, inspect test-environment ACLs, or ask an administrator to verify minimum required permissions.

An empty result can be the effect of an ACL; depending on the server and policy, permission errors may also surface as exceptions. Testing base/scope solely under an admin account does not prove the app account has sufficient permissions.

### 7.3 Issues in Mapper or Returned Attributes List

Sometimes the server returns the entry, yet Java code reads the wrong field. For instance, the mapper assumes every entry has `uid`, while the search scope also includes the `ou=people` entry (which lacks `uid`) when the filter is too broad.

Separate test layers:

- Unit test `AttributesMapper` with `BasicAttributes` for missing/multi-valued cases.
- Integration test filter/scope returning the exact **set of DNs/UIDs** on the LDAP server.
- Service test confirming the final DTO is built properly from mapper results.

If using `ContextMapper` or ODM, also inspect relative DNs and `@Id`, `@Entry`, `@Attribute` annotations. Correct ODM mapping does not guarantee a different search base will still find the entry.

## 8. Logging and Observability When Debugging

Enabling an appropriate log level in a **test environment** can help inspect `ContextSource` configuration, queries, and errors:

```yaml
logging:
  level:
    org.springframework.ldap: DEBUG
```

This is a **Spring Boot** configuration, applicable when the application actually uses Spring Boot logging. Different Spring LDAP versions and logger backends can record varying levels of detail; do not assume `DEBUG` always prints full filters or search bases. If information is still insufficient, add **application-controlled** logging in the repository layer, logging only allowlisted fields.

A diagnostic log entry might include:

```text
requestId=ldap-debug-42
contextBase=dc=example,dc=org
queryBase=ou=people
scope=ONELEVEL
filterTemplate=(uid={value})
resultCount=0
bindIdentity=service-reader
```

**Do not log** passwords, tokens, secret bind credentials, sensitive attributes, or filters containing unprocessed personal data. If UIDs need to be compared, use test identifiers or masked/redacted values per system policy. Also do not assume JNDI/Spring LDAP automatically logs the exact fields above; this example illustrates the **desired log shape** when the application adds appropriate instrumentation.

### Quick Symptom Lookup Table

| Symptom | First Investigation Direction |
| --- | --- |
| Search under `ou=groups` returns 0 users, yet `ou=people` has them | Wrong base |
| `ONELEVEL` does not find user in `ou=contractors` | One-level scope too narrow for nested entry |
| `OBJECT_SCOPE` on `ou=people` returns no users | Scope evaluates only the OU itself |
| `noSuchObject (32)` after copying DN from admin tool into code | `ContextSource` may have appended suffix, or missing parent OU |
| Search by `objectClass` yields results, yet UID filter yields none | Filter, attribute, schema/matching rule |
| Admin finds entry, service account does not | ACL / search permission |
| Search returns entry, yet mapper throws error | Attribute data or mapping |
| Fails only in production, embedded LDAP passes | Differing suffix, data, ACLs, referrals, schema, or environment config |

When diagnosing a system with multiple LDAP servers or replication, record the **actual endpoint** accessed by the application. A newly created entry may not have replicated yet to the node receiving the search; that is a different issue from scope. For referrals or search limits, understand the server's query execution policy rather than attributing every empty result to a wrong base.

## 9. Hands-On Exercises

1. Create a DIT containing `ou=people`, `ou=contractors,ou=people`, and `ou=groups`. Seed at least two direct child users and one user inside the nested OU.
2. Write a test comparing the exact set of UIDs returned from `ONELEVEL_SCOPE` and `SUBTREE_SCOPE` when the base is `ou=people`.
3. Change the base to `ou=contractors,ou=people` while keeping `ONELEVEL_SCOPE`. Explain why the `external` entry appears.
4. Set `ContextSource.setBase("dc=example,dc=org")`. Try passing the full DN into `query().base(...)` against a **test server** to observe the suffix-duplication issue, then fix it with a relative DN.
5. Use `OBJECT_SCOPE` with the base set to a user's DN and with the base set to an OU, comparing results under the `(uid=an)` filter.
6. Keeping base/scope fixed, run `(objectClass=inetOrgPerson)` and then a UID filter; explain when to investigate the filter instead of the search scope.
7. Run the same search using test accounts with different privileges on an ACL-enabled server; compare results and distinguish missing read permissions from a wrong base.
8. Write a diagnostic log containing only context base, query base, scope, a value-redacted filter shape, and result count. Do not log passwords or sensitive data.

**Completion criteria:** learners can reconstruct a full DN from the DIT, compute the effective base correctly when `LdapContextSource.setBase(...)` is set, distinguish `OBJECT_SCOPE`/`ONELEVEL_SCOPE`/`SUBTREE_SCOPE`, reproduce the "entry exists but is not found" case using JUnit 5 and an LDAP test server, demonstrate a base/scope fix aligned with business requirements, and know when to pivot investigation to filters, ACLs, or mapping.
