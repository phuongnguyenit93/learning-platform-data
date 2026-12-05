# Searching Entries by Query or Filter

## Lesson Objectives

In the **SPRING_LDAP** module, `LdapTemplate` is the central API that lets Java/Spring applications work with an LDAP directory service without repeating all the boilerplate of creating contexts, sending JNDI requests, iterating over results, and closing resources. A key task is **searching for entries** by attribute and scope within the directory tree.

This lesson belongs to the **LdapTemplate** chapter. You will learn **two ways to write searches**:

- Using **`LdapQuery`** from `LdapQueryBuilder`: define the base DN, scope, filter, attribute list, and limits via a structured API.
- Using an **LDAP filter string** together with a base DN and `SearchControls`: suitable when integrating pre-built queries or when direct control over JNDI search parameters is needed.

After this lesson, you will be able to:

1. Distinguish **DNs used to locate entries**, **LDAP filters used to select entries**, and **attribute projection used to select returned data**.
2. Write `ldapTemplate.search(query, mapper)` to find one or more entries matching conditions.
3. Write `ldapTemplate.search(base, filter, controls, mapper)` and recognize when `SearchControls` is needed.
4. Use `LdapQueryBuilder` or `EqualsFilter` and `AndFilter` classes to avoid concatenating user input directly into filters.
5. Map `Attributes` results into DTOs, handle missing/multivalued fields, and distinguish empty results from access errors.
6. Combine search with `ContextSource` configuration, TLS, least privilege, query limits, pooling, and safe testing.

## 1. Sample Problem: Finding Users and Displaying a Directory

Suppose the test directory server has the following tree:

```text
dc=example,dc=org
├── ou=People
│   ├── uid=lan
│   ├── uid=mai
│   └── uid=minh
└── ou=Groups
    └── cn=Developers
```

Three user entries have the following attributes:

```ldif
dn: uid=lan,ou=People,dc=example,dc=org
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
departmentNumber: 42

dn: uid=mai,ou=People,dc=example,dc=org
objectClass: inetOrgPerson
uid: mai
cn: Mai Tran
sn: Tran
mail: mai@example.org
departmentNumber: 42

dn: uid=minh,ou=People,dc=example,dc=org
objectClass: inetOrgPerson
uid: minh
cn: Minh Le
sn: Le
mail: minh@example.org
departmentNumber: 17
```

The parent entries `dc=example,dc=org` and `ou=People` are assumed to already exist. The data above is a learning fixture; actual schemas and department attributes may differ depending on the directory server.

Business requirements include:

- Find the user with `uid = "lan"` and display `cn`, `mail`.
- List people belonging to `departmentNumber = "42"`.
- When no entry matches, intentionally return an empty list.
- Do not fetch all attributes if the page only needs a few fields.

A search operation is defined by several parts:

| Component | Example | Role |
| --- | --- | --- |
| **Base DN** | `ou=People,dc=example,dc=org` | Where to start searching |
| **Scope** | `SUBTREE` | Which depth of the base and descendant entries to inspect |
| **Filter** | `(&(objectClass=inetOrgPerson)(uid=lan))` | Which entries to select |
| **Attributes** | `uid`, `cn`, `mail` | Which fields to return |
| **Limits** | 50 entries, 3 seconds | Control size and duration |
| **Mapper** | `Attributes -> UserSummary` | Convert LDAP results into Java data |

**A filter is a condition sent to the LDAP server.** It is not a `Stream.filter()` over an already retrieved list. Filtering on the server usually reduces the entries transferred; Java post-filtering remains useful for conditions that depend on application data.

## 2. Where Does LdapTemplate Sit in the Spring LDAP Architecture?

```mermaid
flowchart LR
    A["Java Service/Repository"] --> B["LdapTemplate"]
    B --> C["ContextSource"]
    C --> D["JNDI LDAP provider"]
    D --> E["LDAP server"]
    E --> F["DIT: entries + attributes"]
    B --> G["AttributesMapper / ContextMapper"]
    G --> H["DTO or Java model"]
```

`ContextSource` provides LDAP contexts based on connection configuration; `LdapTemplate` coordinates operations and result mapping. Even when using the template, the application must still handle schemas, DNs, access permissions, filters, and server exceptions properly.

Example Spring Boot configuration (requires Spring LDAP library and trusted TLS configuration):

```properties
spring.ldap.urls=ldaps://ldap.example.org:636
spring.ldap.base=dc=example,dc=org
spring.ldap.username=cn=svc-reader,ou=Services,dc=example,dc=org
spring.ldap.password=${LDAP_BIND_PASSWORD}
```

Values are illustrative only. `LDAP_BIND_PASSWORD` is supplied via an environment variable or secret manager in the test environment. The service account should have **read-only** access to the required branch; never write passwords into source code or logs.

If a project declares beans manually instead of relying on the Spring Boot version's auto-configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
class DirectoryConfig {
    @Bean
    LdapContextSource contextSource() {
        String password = System.getenv("LDAP_BIND_PASSWORD");
        if (password == null || password.isEmpty()) {
            throw new IllegalStateException("LDAP bind credential is missing");
        }

        LdapContextSource source = new LdapContextSource();
        source.setUrl("ldaps://ldap.example.org:636");
        source.setBase("dc=example,dc=org");
        source.setUserDn(
            "cn=svc-reader,ou=Services,dc=example,dc=org");
        source.setPassword(password);
        return source;
    }

    @Bean
    LdapTemplate ldapTemplate(ContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }
}
```

Choose only one appropriate configuration approach to avoid unintentionally creating duplicate beans. When Spring manages `LdapContextSource`, bean initialization lifecycle is handled by the container. The application must also configure and test timeouts, TLS certificates, truststores, permissions, and other infrastructure settings.

### 2.1. DNs Relative to the ContextSource Base

For example, if `ContextSource` sets `dc=example,dc=org`, then calling:

```java
query().base("ou=People")
```

makes the search base **relative** to the base set in the context. The effective DN is:

```text
ou=People,dc=example,dc=org
```

If you accidentally pass `ou=People,dc=example,dc=org` as a relative DN, the application may duplicate the base suffix and fail. Be explicit about which parameters are interpreted relatively and which are full DNs.

## 3. Approach 1: Searching Entries with LdapQueryBuilder

`LdapQueryBuilder` helps build an `LdapQuery` containing the parts of a SearchRequest. This is often the most readable choice when conditions are constructed from business inputs.

Example of a repository returning a compact directory view:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

record UserSummary(String uid, String displayName, String email) {}

class UserDirectoryRepository {
    private final LdapTemplate ldapTemplate;

    UserDirectoryRepository(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    List<UserSummary> findByUid(String uid) {
        LdapQuery request = query()
                .base("ou=People")
                .searchScope(SearchScope.SUBTREE)
                .attributes("uid", "cn", "mail")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(request, (Attributes attrs) ->
                new UserSummary(
                        firstString(attrs, "uid"),
                        firstString(attrs, "cn"),
                        firstString(attrs, "mail")
                ));
    }

    static String firstString(Attributes attrs, String id)
            throws NamingException {
        Attribute attr = attrs.get(id);
        if (attr == null || attr.size() == 0) {
            return null;
        }
        Object value = attr.get();
        return value instanceof String ? (String) value : null;
    }
}
```

Step by step:

1. `base("ou=People")` selects the search branch.
2. `searchScope(SearchScope.SUBTREE)` inspects the base and all descendant branches.
3. `attributes("uid", "cn", "mail")` requests only these attributes.
4. `where("objectClass").is("inetOrgPerson").and("uid").is(uid)` builds a structured filter. Values passed to `is(...)` are processed by the filter builder API instead of raw string concatenation.
5. `ldapTemplate.search(request, mapper)` executes the search on the server and returns `List<UserSummary>`.

With the given fixture, `findByUid("lan")` returns one element; `findByUid("unknown")` returns an empty list **if the search completes successfully**. Do not infer "no results" from connection, permission, or TLS errors.

The mapper may encounter an entry without `mail`, or an attribute hidden by ACLs. In the example above, it returns `null` for missing values. In a real application, clearly define required vs. optional fields: return `Optional`, an incomplete state, or raise a data error per the business contract.

### 3.1. Finding Multiple Entries by Department

Example changing only the filter while keeping base/scope/projection:

```java
LdapQuery q = query()
        .base("ou=People")
        .searchScope(SearchScope.ONELEVEL)
        .attributes("uid", "cn", "mail")
        .where("objectClass").is("inetOrgPerson")
        .and("departmentNumber").is("42");

List<UserSummary> people = ldapTemplate.search(
        q,
        (Attributes attrs) -> new UserSummary(
                firstString(attrs, "uid"),
                firstString(attrs, "cn"),
                firstString(attrs, "mail")
        ));
```

With the sample data, `people` contains Lan and Mai. `ONELEVEL` is chosen because the sample entries sit directly under `ou=People`. If users also reside in child OUs such as `ou=Hanoi,ou=People`, `SUBTREE` is needed to search deeper. **Choosing the right scope avoids searching more broadly than necessary.**

### 3.2. Selecting Returned Attributes Independently of Filter Conditions

A filter can require `departmentNumber=42` while the response **does not return** `departmentNumber` if the DTO only uses name and email. Filter attributes and returned attributes are two independent parts of a SearchRequest.

If Java needs `departmentNumber` after the search, it must be requested explicitly. Mentioning an attribute in the filter does not make it appear in the mapper's results.

## 4. Approach 2: Searching Entries with a Filter String and SearchControls

`LdapTemplate` provides overloads taking a **base DN**, a **string LDAP filter**, `SearchControls`, and a mapper. This approach is useful when working with filters built from a trusted source or when setting search parameters via the JNDI API.

```java
import java.util.List;
import javax.naming.directory.Attributes;
import javax.naming.directory.SearchControls;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(new String[] {"uid", "cn", "mail"});
controls.setCountLimit(50);
controls.setTimeLimit(3000); // ms

String filter =
        "(&(objectClass=inetOrgPerson)(departmentNumber=42))";

List<UserSummary> people = ldapTemplate.search(
        "ou=People",
        filter,
        controls,
        (Attributes attrs) -> new UserSummary(
                firstString(attrs, "uid"),
                firstString(attrs, "cn"),
                firstString(attrs, "mail")
        ));
```

In this example:

- `"ou=People"` is the base relative to `ContextSource`.
- `filter` uses LDAP filter syntax (RFC 4515), **not a Java condition**.
- `setSearchScope` determines depth.
- `setReturningAttributes` requests only the attributes needed by the mapper.
- `setCountLimit` limits the entry count; `setTimeLimit` sets the search time limit in milliseconds. They do not replace connect/read timeouts.

The snippet uses a **fixed filter**, so there is no risk of concatenating dynamic input. With HTTP input, do not replace `42` via string concatenation.

### 4.1. Building Dynamic Filters with Spring LDAP Filter Classes

When calling an overload taking a filter string with dynamic data, construct the syntax using `EqualsFilter`, `AndFilter`, or another version-compatible filter builder.

```java
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;

String inputUid = uidFromRequest;

AndFilter filter = new AndFilter();
filter.and(new EqualsFilter("objectClass", "inetOrgPerson"));
filter.and(new EqualsFilter("uid", inputUid));

String encodedFilter = filter.encode();

List<UserSummary> result = ldapTemplate.search(
        "ou=People",
        encodedFilter,
        controls,
        (Attributes attrs) -> new UserSummary(
                firstString(attrs, "uid"),
                firstString(attrs, "cn"),
                firstString(attrs, "mail")
        ));
```

`EqualsFilter` represents the **value to compare** rather than treating that value as part of LDAP syntax. `AndFilter` creates a combined AND expression; `encode()` returns the properly structured filter string.

For example, input `uidFromRequest = "lan*"` must be interpreted as a **literal uid value containing an asterisk**, not turned into a wildcard query `(uid=lan*)`. Using query/filter builders for equality handles special characters in the LDAP filter context.

**Note:** If you intentionally want a **substring filter with a wildcard**, choose an appropriate API and validation for that operation. Do not allow user data to accidentally turn into a broader search expression.

### 4.2. Do Not Build Filters via Manual String Concatenation

```java
// DO NOT DO THIS: uidFromRequest can alter the filter structure.
String filter = "(&(objectClass=inetOrgPerson)(uid="
        + uidFromRequest + "))";
```

LDAP filter syntax uses special characters `*`, `(`, `)`, backslash, and NUL. Without proper RFC 4515 escaping, request data can be interpreted as wildcards or other operators. Using a query builder or `Filter` classes is much easier to maintain safely.

**Do not confuse DN escaping with filter escaping.** `LdapNameBuilder` is used to build DNs/RDNs (RFC 4514); `LdapQueryBuilder` and `Filter` classes build search conditions (RFC 4515). The two syntaxes have different escaping rules.

## 5. Quick Comparison of the Two Search Styles

| Criterion | `search(LdapQuery, mapper)` | `search(base, filter, controls, mapper)` |
| --- | --- | --- |
| Declaring conditions | `LdapQueryBuilder` fluent API | Standard LDAP filter string |
| Base DN | `query().base(...)` | `base` parameter |
| Scope | `searchScope(...)` | `SearchControls.setSearchScope(...)` |
| Returning attributes | `attributes(...)` | `setReturningAttributes(...)` |
| Filters with dynamic input | `where(...).is(value)` separates data from syntax | Must use `Filter`/proper escaping or parameterized filters in a supporting layer |
| Count/time limits | Depends on query API in your version; choose appropriate overload | Explicit `setCountLimit(...)`, `setTimeLimit(...)` |
| Mapping | `AttributesMapper` / `ContextMapper` | Same mapper types compatible with the overload |
| Reusability | Flexible queries with readable conditions | Suitable for static filters or explicit JNDI control |

Both approaches send an LDAP search request to the **same directory server** and are subject to the same schema, matching rules, ACLs, and server limits. There is no reason to assume one overload is inherently faster than the other: filter quality, base DN, scope, indexes, attribute set, connections, and result count generally determine most of the cost.

**Recommendation for most business code:** prefer `LdapQueryBuilder` when conditions are built from application parameters; use `SearchControls` when the API requires explicit options or when working with a pre-built valid filter. Avoid adding a custom DSL layer when existing APIs already express the need clearly.

## 6. Finding One Entry Is Not the Same as DN Lookup

`search` and `lookup` often appear side by side in `LdapTemplate`, but they serve different purposes:

| Operation | What You Already Know | Result |
| --- | --- | --- |
| `lookup(dn, mapper)` | The entry's **exact DN** | Reads the entry at that name |
| `search(query, mapper)` | A **base, scope, and filter condition** | List of matching entries |

For example, if the system guarantees users always live directly under `ou=People` with `uid` as the RDN, you can build the DN:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name userDn = LdapNameBuilder.newInstance()
        .add("ou", "People")
        .add("uid", "lan")
        .build();

// userDn = uid=lan,ou=People (relative to ContextSource base)
```

Then `ldapTemplate.lookup(userDn, mapper)` reads that exact name. However, if you only know an account's `uid` and **do not know which OU contains the entry**, hardcoding a fixed DN can fail. In that case, `search` with a filter in an appropriate scope and retrieve the entry's actual DN if subsequent operations need it.

### 6.1. If You Need the Result's DN, Use ContextMapper

`AttributesMapper` only receives `Attributes`, which is convenient for data fields required by a DTO. **An entry's DN** is its name in the LDAP result, and you should not assume it exists as a universal attribute named `dn`.

Spring LDAP provides `ContextMapper` to access the entry's context, usually as `DirContextOperations`:

```java
import java.util.List;
import javax.naming.Name;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

List<Name> names = ldapTemplate.search(
        query().base("ou=People")
               .where("uid").is("lan"),
        (ContextMapper<Name>) ctx ->
                ((DirContextOperations) ctx).getDn()
);
```

The returned `Name` object must be interpreted relative to the **`ContextSource` base** and your library version's API contract. When combining or storing DNs, stay consistent between relative and full names; do not concatenate base DNs arbitrarily.

If a search can return multiple entries with the same `uid` in different branches, the search method returns a **list**. Do not silently pick the first element as a unique user. Depending on business rules, report duplicates, narrow the search base, or use a more stable identifying attribute.

## 7. Search Scope, Base DN, and Attribute Selection

The three basic scopes:

| Scope | Tree Portion Inspected | Scenario |
| --- | --- | --- |
| **BASE** | Only the entry at the base DN | Checking a single entry / Root DSE per API contract |
| **ONELEVEL** | Immediate child entries, excluding the base | Users live directly under `ou=People` |
| **SUBTREE** | The base and all descendants | Multiple department sub-OUs exist under `ou=People` |

A valid filter with the wrong base/scope still finds no entries. Therefore, when results are empty, inspect the **DIT structure, base, and scope**, not only the filter.

### 7.1. Fetch Only Needed Attributes

For a listing page, requesting:

```text
uid cn mail
```

instead of all attributes reduces network traffic and JVM processing. In LDAP:

- `*` generally requests **all user attributes** the account is permitted to read.
- `+` requests **operational attributes** if the server supports this syntax and permissions allow it.
- `1.1` used alone requests **no attributes to be returned**.

The DN is normally present in the search result's name even when the attribute list is empty. **The attribute list does not alter which entries match the filter**; it only controls what data is returned per entry.

Do not assume `attrs.get("mail")` is non-null. An attribute may be missing from the entry, restricted by ACLs, or omitted from the SearchRequest.

### 7.2. Multivalued Attributes

An LDAP attribute can hold **multiple values**. For instance, a `groupOfNames` group typically uses `member` with multiple DNs:

```ldif
dn: cn=Developers,ou=Groups,dc=example,dc=org
objectClass: groupOfNames
cn: Developers
member: uid=lan,ou=People,dc=example,dc=org
member: uid=mai,ou=People,dc=example,dc=org
```

If you need to list all members, `attrs.get("member").get()` is **not enough**: `get()` returns only one value. Iterate over `NamingEnumeration` or use a suitable mapper/API to retrieve all values per server rules (on large directories, some products also impose range retrieval limits on multivalued attributes).

Example mapper for a multivalued string attribute:

```java
import java.util.ArrayList;
import java.util.List;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

static List<String> allStrings(Attributes attrs, String key)
        throws NamingException {
    Attribute attr = attrs.get(key);
    if (attr == null) {
        return List.of();
    }
    List<String> values = new ArrayList<>();
    NamingEnumeration<?> items = attr.getAll();
    try {
        while (items.hasMore()) {
            Object value = items.next();
            if (value instanceof String) {
                values.add((String) value);
            }
        }
    } finally {
        items.close();
    }
    return values;
}
```

This example handles string attributes. Do not cast every LDAP attribute to `String`: schemas may define binary or other data types. Returned data also depends on permissions and directory-specific limits.

## 8. Search Limits, Pagination, and Performance

Returning a `List` from a search is convenient in application code, but you should avoid pulling a large subtree into the JVM only to filter and discard most results.

### 8.1. Count Limit and Time Limit

In `SearchControls`:

```java
SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(new String[] {"uid", "cn", "mail"});
controls.setCountLimit(100);
controls.setTimeLimit(3000); // search time limit in milliseconds
```

Count limit caps the **number of entries**, not bytes; time limit applies to the search operation and does not replace connect and read timeouts. The LDAP server may enforce stricter limits of its own; when a limit is exceeded, a search has not necessarily returned all matching data.

Do not assume by default that `search()` always returns every entry. Handle `sizeLimitExceeded`, `timeLimitExceeded`, timeouts, or partial results according to your API and version.

### 8.2. Pagination Is Not Just Java subList

If the directory holds thousands of entries, you may need **LDAP paged results** supported by both server and client. LDAP-layer pagination is different from:

```java
// Slices only data already loaded into the JVM.
List<UserSummary> page = allPeople.subList(0, 20);
```

`subList` does not reduce the number of entries transferred. With genuine paged results, the client fetches subsequent pages via a protocol control/cookie; you must terminate properly, avoid invalid cookie loops, and handle server limits.

If the application applies an extra `Stream.filter` after receiving an LDAP page, the first 20 entries might leave only 5 final results. Design pagination around the **final filtered set** or push representable conditions up into the LDAP filter before paging.

### 8.3. Factors That Determine Latency

| Factor | Action Needed |
| --- | --- |
| Overly broad Base DN/scope | Narrow the branch to match the needed data |
| Filter missing conditions | Push appropriate criteria into the LDAP filter |
| Unindexed attributes | Check server index configuration for key filters |
| Too many returned attributes | Select only fields needed for display/processing |
| Too many entries | Apply proper limits and pagination |
| Slow connection/TLS | Measure connection cost separately, configure timeouts |
| Context/connection pooling | Enable only when compatible with TLS, bind identity, and workload |

Neither `LdapQueryBuilder` nor the filter string overload has an inherent performance advantage. Measure with the **same effective filter**, base, scope, projection, permissions, and entry count before concluding which approach is faster.

## 9. Search Errors and Handling Principles

A search can fail when creating the context, while the server processes the request, or while the client iterates/maps results. Spring LDAP provides a Spring exception hierarchy to translate JNDI and LDAP exceptions, though exact behavior depends on the library version and directory server.

| Case | Meaning | Handling Approach |
| --- | --- | --- |
| Search succeeds, no entry matches | Valid empty result set | Return `List.of()` or appropriate business state |
| Base DN/entry does not exist | Specified name does not exist | Check DIT structure, base, and how the API handles `NameNotFound` |
| Insufficient read permissions | Bind account cannot search or read attributes | Check ACLs/identity; do not escalate privileges |
| Invalid credentials | Connection bind failed | Report authentication/configuration error |
| Invalid filter | Malformed syntax or incompatible attribute/matching rule | Fix builder/filter and align with schema |
| Size/time limit exceeded | Incomplete or rejected results | Bound queries, paginate, and respond accurately |
| TLS/timeout/network failure | Search results cannot be trusted | Report infrastructure error, monitor, retry reads with control |

**Avoid:**

```java
// WRONG: turns every directory error into "not found".
try {
    return repository.findByUid(uid);
} catch (Exception ignored) {
    return List.of();
}
```

This equates **entry does not exist** with **server unreachable**, giving false signals to users and monitoring systems. Classify exceptions per application policy and retry only transient errors with proper bounds.

### 9.1. Search Is Not Authentication

Finding `uid=lan` only proves the server holds a matching entry and the current identity is allowed to see the result. It **does not prove** the user logging in knows Lan's password.

To authenticate, use a dedicated authentication flow (such as an LDAP bind with the user's DN and credentials, or SSO integration). When using simple bind, **reject empty passwords** to prevent an unauthenticated simple bind from being mistaken for a successful login. LDAP account permissions and application user permissions are also two distinct decisions.

### 9.2. TLS, Least Privilege, and Pooling

- Use **LDAPS** or **StartTLS** with certificate and hostname verification; with StartTLS, ensure the upgrade succeeds before sending sensitive credentials.
- Grant **least privilege** to search accounts; restrict access to only necessary branches and attributes.
- Do not log passwords or entire `Attributes` objects when they may contain sensitive data.
- Do not assume pooling is always beneficial or always compatible with StartTLS; verify how contexts are reused with respect to bind identity and connection health.
- Add connect/read timeouts and monitor error categories, search latency, and result counts; these settings are separate from filter syntax.

## 10. Testing with Test Data

Unit tests on mappers verify attribute conversion logic; **integration tests** against a directory server prove that filters, schemas, ACLs, and connections actually work.

### 10.1. A Unit Test for a Mapper with Missing Fields

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import javax.naming.directory.BasicAttributes;
import org.junit.jupiter.api.Test;

class DirectoryMappingTest {
    @Test
    void missingMailProducesNullWithoutFailure() throws Exception {
        BasicAttributes attrs = new BasicAttributes(true);
        attrs.put("uid", "lan");
        attrs.put("cn", "Lan Nguyen");

        assertEquals("Lan Nguyen",
                UserDirectoryRepository.firstString(attrs, "cn"));
        assertNull(UserDirectoryRepository.firstString(attrs, "mail"));
    }
}
```

For this test to compile, place it in the **same package** as `UserDirectoryRepository`, because the `firstString` helper in Section 3 has package-private visibility. If your production design prefers tighter encapsulation, test via public methods or extract the mapper into its own testable class. A unit test only checks missing-field handling; it **does not prove** the actual query requests only three attributes.

### 10.2. Integration Test Matrix

| Scenario | Expected Result |
| --- | --- |
| Query `uid=lan` | One matching `UserSummary` from fixture |
| Query `uid=unknown` | Empty list if search succeeds |
| Department 42, `ONELEVEL` | Lan and Mai, when entries sit directly under People |
| Department 42, `SUBTREE` with child OU | Includes matching entries in child branches |
| Filter with input `lan*` using equality | Does not become a wildcard query |
| Input containing `(`, `)`, or backslash | Does not alter filter structure |
| Requesting only `uid`, `cn`, `mail` | Does not receive unrequested attributes if server complies and permissions match |
| Entry missing `mail` | Mapper handles it per contract |
| Multivalued attribute `member` | Does not drop values when all are needed |
| Read-only account tries updating an entry | Directory server rejects per ACL |
| Untrusted TLS certificate | Connection rejected, no silent downgrade |
| Server disconnected or limit exceeded | Clear error raised, no false "user not found" |

Keep the **same fixture, base, scope, and permissions** when comparing both overloads; verify they return the same result set when the effective filter is identical. Use a tool such as `ldapsearch` to cross-check queries independently if needed.

### 10.3. Trying an Equivalent Query with ldapsearch

Assuming the test server has TLS and a readable service account:

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=Services,dc=example,dc=org" -W \
  -b "ou=People,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(uid=lan))" \
  uid cn mail
```

This is a **Java-independent** search verification. The password is entered interactively via `-W` rather than written in the command. Results still depend on the server, schema, ACLs, and actual data.

## 11. Common Mistakes When Using LdapTemplate.search

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| Entry not found despite known UID | Wrong base DN/scope, duplicated base DN, filter mismatch with schema | Inspect DIT, verify effective base, test with `ldapsearch` |
| One UID returns multiple entries | Same `uid` exists in multiple branches; scope too broad | Define uniqueness requirement, narrow scope, or use a stable identifier |
| Filter behavior changes when UID has `*` | Input concatenated into filter string | Use `LdapQueryBuilder` / `EqualsFilter` |
| `attrs.get("mail")` is `null` | Attribute missing, not requested, or hidden by ACL | Check projection, entry data, and permissions |
| Reading a group shows only one member | Using `Attribute.get()` on a multivalued attribute | Iterate all values and check server limits |
| Mapper needs DN but only has `Attributes` | DN is the entry name, not a universal attribute | Use `ContextMapper` / `DirContextOperations` |
| Search returns too much data and is slow | Broad scope, missing filter criteria, or large projection | Narrow base/filter/attributes, check indexes and paging |
| Search succeeds intermittently | Timeouts, stale connections, inconsistent TLS/ACLs | Monitor and classify errors; check connection/pool and TLS config |
| LDAP error treated as not found | Catching `Exception` and returning an empty list | Keep empty results distinct from technical failures |
| Code passes in test but fails on another server | Different schema, matching rules, ACLs, or paging support | Run integration tests against the target directory server |

## 12. Comprehensive Exercise: Employee Lookup API

**Context:** A Spring LDAP application uses base `dc=example,dc=org`, user entries in `ou=People`, and a read-only service account. The screen has two features: search by UID and list employees in a department.

**Practice Requirements:**

1. Configure `ContextSource` to connect over LDAPS with a verified certificate and secret from the environment. State the base DN and relative DNs used in the repository.
2. Write `findByUid(String uid)` using `LdapQueryBuilder`, returning only `uid`, `cn`, `mail` and mapping to `UserSummary`.
3. Write `findByDepartment(String department)` using `LdapTemplate.search(base, filter, SearchControls, mapper)`; use `AndFilter` and `EqualsFilter` for dynamic criteria.
4. Set a 50-entry limit for the test listing; distinguish search limits, network timeouts, and pagination.
5. Run the same query using both approaches and compare the **returned UID sets**, attribute lists, and errors.
6. Add test inputs containing `*`, parentheses, and backslashes; verify user input cannot turn the filter into a wildcard or OR condition.
7. Test non-existent UIDs, entries missing email, insufficient permissions, TLS failures, and server disconnects.
8. Document the results and explain the difference between `search` by filter and `lookup` when the DN is already known.

**Success Criteria:** The repository finds the expected entries in the fixture, never concatenates raw input into filters, handles optional attributes without null errors, enforces sensible query limits, separates access errors from empty results, and verifies both overloads against the same test directory.

### Self-Check Questions

**1. How does `LdapTemplate.search` differ from `LdapTemplate.lookup`?**

`search` selects entries based on base/scope/filter and returns a list of results. `lookup` reads an entry at a specific known DN.

**2. If the filter contains `(uid=lan)`, will the server automatically return the `uid` attribute when only `cn mail` are requested?**

No. Attributes used in filtering are not automatically included in the returned attribute list.

**3. Should you concatenate `uidFromRequest` into `"(&(objectClass=inetOrgPerson)(uid=" + uid + "))"`?**

No. Input can contain special LDAP filter characters. Use `LdapQueryBuilder` or `Filter` classes to separate values from syntax and encode properly.

**4. Why does `findByUid()` return `List<UserSummary>` instead of always returning a single object?**

An LDAP search can find zero, one, or multiple entries depending on scope and data. The application must enforce a uniqueness rule if business logic requires a single account.

**5. Why does `attrs.get("mail") == null` not necessarily mean the entry has no email?**

Because the attribute may not have been requested or may be restricted by read permissions. Check the schema, projection, data, and ACLs.

**6. Does `setCountLimit(50)` guarantee that only 50 bytes of LDAP data are transferred?**

No. It limits the number of entries, not the byte size. A single entry can still contain multivalued attributes or large payloads.

**7. Why run integration tests against an LDAP server instead of only mocking `LdapTemplate`?**

Mocks do not prove the server interprets filters/matching rules as expected, enforces ACLs properly, or handles TLS and query limits appropriately. Integration tests are needed to verify real behavior.

## Summary

**`LdapTemplate.search`** enables Spring applications to find LDAP entries by base DN, scope, and filter while mapping results into Java objects. **`LdapQueryBuilder`** suits dynamic conditions that need safe, clear expression; the **base + filter + `SearchControls`** overload is useful when you want explicit control over scope, returned attributes, and search limits.

Both approaches rely on the same LDAP server, schema, and ACLs. Using the right API is only part of the solution: control **relative DNs**, filter escaping, projection, missing/multivalued data, result limits, pagination, TLS, least privilege, pooling, and error classification.

### References

- **Spring LDAP Reference Documentation** — `LdapTemplate`, `LdapQueryBuilder`, `LdapClient`, `AttributesMapper`, `ContextMapper`, LDAP ODM.
- **Spring LDAP API Documentation** — `org.springframework.ldap.core.LdapTemplate`, `org.springframework.ldap.filter`, and `org.springframework.ldap.query` for your library version.
- **Java SE JNDI API** — `javax.naming.directory.Attributes`, `Attribute`, `SearchControls`.
- **RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol** — SearchRequest, SearchResult, results, and limits.
- **RFC 4512 — LDAP: Directory Information Models** — entries, attributes, object classes, and matching rules.
- **RFC 4514 — String Representation of Distinguished Names** — DNs/RDNs and escaping.
- **RFC 4515 — String Representation of Search Filters** — filters and special-character encoding.
