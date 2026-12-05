# Inspecting a Built Query to Verify Scope and Conditions

An LDAP query can **compile cleanly, have syntactically valid filters, and still retrieve the wrong data**. The reason often lies not in the `uid` or `mail` comparison itself, but in an **overly broad search base**, **wrong scope**, **attribute projection missing required fields**, or a protective condition having been overwritten while building the query. Before sending a query to the server, we should know clearly **where the final query will search, which entries it selects, and what it asks to return**.

This lesson belongs to the **Query builder** chapter of the **SPRING_LDAP** module, using `LdapQueryBuilder`, `LdapQuery`, and `LdapTemplate` to inspect query structure. The knowledge applies equally to applications using `LdapClient` or ODM because they still deal with base DNs, scopes, filters, LDAP access permissions, and schema data.

**Lesson objectives:**

- Inspect the six components of a built `LdapQuery`: `base()`, `searchScope()`, `attributes()`, `countLimit()`, `timeLimit()`, and `filter()`.
- Correctly interpret a base DN relative to `ContextSource.base` and the three `SearchScope` levels.
- Analyze the encoded filter from `filter().encode()`, especially `&`, `|`, `!`, presence, and escape characters.
- Recognize **default/unset** values; never confuse `null` with a `0` limit or empty data.
- Write tests verifying the final query before execution, while avoiding exposing sensitive data in logs.
- Prevent bugs caused by copying/modifying queries, particularly dropping scope-restricting filters when using `LdapQueryBuilder.fromQuery(...)` in affected Spring LDAP versions.

## 1. Why Inspect a Built Query?

Suppose LDAP has the following DIT:

```text
dc=example,dc=org
├── ou=People
│   ├── uid=an
│   ├── uid=binh
│   ├── ou=Engineering
│   │   ├── uid=chi
│   │   └── uid=dung
│   └── ou=Support
│       └── uid=lan
├── ou=Groups
│   └── cn=Engineering
└── ou=ServiceAccounts
    └── cn=ldap-reader
```

The application wants to find **ENG department employees placed directly under People**, retrieving only ID and name. A developer writes:

```java
LdapQuery q = query()
    .base("ou=People")
    .searchScope(SearchScope.ONELEVEL)
    .attributes("uid", "cn")
    .where("departmentNumber").is("ENG");
```

The result may **exclude Chi and Dung**, even though both belong to the ENG department, because they reside in `ou=Engineering` (grandchild level of People). That is a **scope** bug, not a filter bug.

Conversely, using `SUBTREE` across all of `dc=example,dc=org` with a filter missing an `objectClass` condition may search more broadly than intended, depending on the actual schema and data.

Inspecting a query after construction helps catch discrepancies such as:

| Check | If Wrong, It Can Lead To |
| --- | --- |
| Base DN | Searching the wrong OU, missing entries, or spilling into another region |
| Scope | Missing descendants or searching too deep |
| Final filter | Wrong results, missing partition conditions, risk of data exposure |
| Attributes | Mapper missing needed fields or fetching excess information |
| Count limit | Truncated data, mistaking partial results for complete |
| Time limit | Query timing out or running too long |
| `ContextSource` context | Duplicate DN suffix or connecting to the wrong server |

**Inspecting a query only verifies the request configuration built at the application layer.** It does not prove what results the server will return: results also depend on the actual DIT, schema, ACLs, replication, indexes, and server limits.

## 2. Getters of `LdapQuery`

`org.springframework.ldap.query.LdapQuery` is the interface holding core LDAP search metadata. Spring LDAP exposes these methods:

| Getter | Return Type | Meaning |
| --- | --- | --- |
| `base()` | `javax.naming.Name` | Declared relative base DN |
| `searchScope()` | `SearchScope`, nullable | Search scope |
| `attributes()` | `String[]`, nullable | Names of requested attributes |
| `countLimit()` | `Integer`, nullable | Entry count limit if declared |
| `timeLimit()` | `Integer`, nullable | Time limit if declared |
| `filter()` | `org.springframework.ldap.filter.Filter` | Filter structure |
| `filter().encode()` | `String` | Filter representation in LDAP string syntax |

**Note:** `filter()` returns a `Filter` object rather than a filter string. When you need to view the condition in LDAP syntax, call `filter().encode()`.

### 2.1. Example Inspecting a Complete Query

Suppose `ContextSource.base = dc=example,dc=org`:

```java
import java.util.Arrays;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

LdapQuery q = query()
    .base("ou=People")
    .searchScope(SearchScope.SUBTREE)
    .attributes("uid", "cn", "mail")
    .countLimit(50)
    .timeLimit(3000)
    .where("objectClass").is("inetOrgPerson")
    .and("departmentNumber").is("ENG");

System.out.println("base       = " + q.base());
System.out.println("scope      = " + q.searchScope());
System.out.println("attributes = " + Arrays.toString(q.attributes()));
System.out.println("countLimit = " + q.countLimit());
System.out.println("timeLimit  = " + q.timeLimit());
System.out.println("filter     = " + q.filter().encode());
```

Values reflected from the built query:

```text
base       = ou=People
scope      = SUBTREE
attributes = [uid, cn, mail]
countLimit = 50
timeLimit  = 3000
filter     = (&(objectClass=inetOrgPerson)(departmentNumber=ENG))
```

Here `3000` is **milliseconds** per the Spring LDAP/JNDI API convention. The `(&(...)(...))` construct represents **AND** of two conditions. The `base` line is only the **relative** part declared by the query; it does not include the suffix configured in `ContextSource`.

**Use `System.out.println` only as a learning example**; never print raw filters in production logs by default because filter values can contain employee IDs, emails, usernames, or sensitive data.

### 2.2. Distinguishing Query Inspection from Query Execution

```text
LdapQueryBuilder.query()
       |
       v
   Build LdapQuery
       |
       +--> base(), searchScope(), attributes(), filter().encode()
       |    (inspect configuration, no LDAP request sent yet)
       |
       v
ldapTemplate.search(q, mapper)
       |
       v
 ContextSource + JNDI + LDAP server
       |
       v
  Results or exception
```

You can inspect `LdapQuery` in unit tests **without connecting to an LDAP server**. Afterward, however, you should still run integration tests to verify the server receives the intended query and the bind account has appropriate permissions.

## 3. Reading `base()` and Identifying the Actual Search Base

The base DN decides the **root entry of the search scope**. When `ContextSource` configures:

```java
contextSource.setBase("dc=example,dc=org");
```

bases are usually passed **relatively** in Spring LDAP.

| `q.base().toString()` | Full Search Base Under the Configuration Above |
| --- | --- |
| `""` | `dc=example,dc=org` |
| `"ou=People"` | `ou=People,dc=example,dc=org` |
| `"ou=Engineering,ou=People"` | `ou=Engineering,ou=People,dc=example,dc=org` |
| `"ou=Groups"` | `ou=Groups,dc=example,dc=org` |

**`q.base()` alone does not tell you the `ContextSource.base` value in use.** To assess the **actual scope**, you need both pieces of information:

1. The query's base — `q.base()`.
2. The base configured on the `ContextSource` used by `LdapTemplate`.

If the system uses multiple `LdapTemplate` or `ContextSource` beans, the same `q.base()` can point to different LDAP branches.

### 3.1. Risk of Duplicate Suffixes

Broken example when `ContextSource.base = dc=example,dc=org` is already set:

```java
LdapQuery q = query()
    .base("ou=People,dc=example,dc=org")
    .where("objectClass").is("inetOrgPerson");
```

Inspecting `q.base()` reveals it **already contains the full suffix**. Some operations relying on the configured base will append the suffix a second time and query a non-existent DN.

Fix by passing a **relative DN**:

```java
LdapQuery q = query()
    .base("ou=People")
    .where("objectClass").is("inetOrgPerson");
```

Do not assume every `base()` value is a full DN or the Root DSE DN. By default `base()` returns `LdapUtils.emptyLdapName()` — an **empty `Name`**, not a promise to search from the root of the LDAP server.

### 3.2. Inspecting DNs Built from Input Data

If an OU is chosen by business logic, build `Name` using `LdapNameBuilder`:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name peopleInRegion = LdapNameBuilder.newInstance()
    .add("ou", "People")
    .add("ou", regionOu)
    .build();

LdapQuery q = query()
    .base(peopleInRegion)
    .searchScope(SearchScope.SUBTREE)
    .attributes("uid", "cn")
    .where("objectClass").is("inetOrgPerson");
```

With `regionOu = "North,West"`, `base()` represents the comma inside the **RDN value** using DN escaping syntax. Yet even a properly escaped DN can still point to a **region the user is not authorized to request**.

**Scope policies must be validated at the application layer** (e.g., allowlisting permitted OUs/tenants) and backed by server-side ACLs. Never treat escaping as an authorization mechanism.

## 4. Reading `searchScope()`: Checking Search Depth

Spring LDAP defines three `SearchScope` enum constants:

| Value | Corresponding LDAP Scope | Entries Evaluated |
| --- | --- | --- |
| `SearchScope.OBJECT` | baseObject | **Only the base entry** |
| `SearchScope.ONELEVEL` | singleLevel | **Direct children only**, excluding base |
| `SearchScope.SUBTREE` | wholeSubtree | **Base and all descendants** |

**The exact enum name is `OBJECT`**, not `BASE` (even though `ldapsearch -s base` uses the term "base").

### 4.1. Interpreting the Same Base Across Different Scopes

With `base("ou=People")`:

```text
ou=People                   <-- base
├── uid=an                  <-- direct child level
├── uid=binh                <-- direct child level
└── ou=Engineering          <-- direct child level
    ├── uid=chi             <-- grandchild level
    └── uid=dung            <-- grandchild level
```

- `OBJECT`: inspects only `ou=People`.
- `ONELEVEL`: inspects `uid=an`, `uid=binh`, and `ou=Engineering`, but **not** Chi/Dung.
- `SUBTREE`: inspects the base and every child/descendant entry.

Scope does not automatically return every entry inspected. The **filter** still determines which entries match.

Example:

```java
LdapQuery q = query()
    .base("ou=People")
    .searchScope(SearchScope.ONELEVEL)
    .attributes("uid", "cn")
    .where("objectClass").is("inetOrgPerson");
```

Even though `ou=Engineering` is a direct child entry, the `inetOrgPerson` filter usually excludes it because it is an `organizationalUnit`, not a user.

### 4.2. What Does `searchScope() == null` Mean?

If the query does not set a scope explicitly:

```java
LdapQuery q = query()
    .where("objectClass").is("inetOrgPerson");

System.out.println(q.searchScope()); // null
```

`null` means **the query leaves it to `LdapTemplate` to apply its default scope**; it does **not** mean search nothing and is **not** equivalent to `OBJECT`.

When analyzing security or performance issues, set scope explicitly in code instead of relying on implicit defaults. If you need to know the effective scope when `null`, check `LdapTemplate` configuration and the library version in use.

## 5. Reading `filter().encode()` to Understand the Final Condition

`filter().encode()` lets you observe the **filter built by the builder** in LDAP syntax. Example:

```java
LdapQuery q = query()
    .base("ou=People")
    .searchScope(SearchScope.SUBTREE)
    .where("objectClass").is("inetOrgPerson")
    .and("departmentNumber").is("ENG");

String encoded = q.filter().encode();
System.out.println(encoded);
```

Output:

```text
(&(objectClass=inetOrgPerson)(departmentNumber=ENG))
```

Interpretation:

- `&`: **all** child conditions must match on the same entry.
- `objectClass=inetOrgPerson`: entry has at least one matching `objectClass` value.
- `departmentNumber=ENG`: entry has a matching department value per the schema's matching rule.
- `base` and `scope` still constrain **search location**, even though they do not appear in the filter string.

**A filter that matches across the whole directory paired with a narrow search base still evaluates only that base/scope.** Conversely, an overly broad filter with base `dc=example,dc=org` can sweep across many unintended entries.

### 5.1. Quick LDAP Filter Reading Table

| Construct | Example | Meaning |
| --- | --- | --- |
| Equality | `(uid=an)` | `uid` value matches `an` per schema |
| Presence | `(mail=*)` | Entry has the `mail` attribute |
| Substring | `(cn=An*)` | `cn` has a value starting with `An` per matching rule |
| AND | `(&(objectClass=person)(uid=an))` | Both conditions match |
| OR | `(\|(uid=an)(uid=binh))` | At least one condition matches |
| NOT | `(!(mail=*))` | Negates presence of `mail` |
| Greater/equal | `(employeeNumber>=1000)` | Uses ordering matching rule if supported by schema |
| Less/equal | `(employeeNumber<=2000)` | Uses ordering matching rule if supported by schema |
| Approximate | `(cn~=An Nguyen)` | Approximate match if supported by server/schema |

In the table, `\|` is escaped for Markdown; the actual filter uses `|`.

### 5.2. Nested AND and OR

Consider the filter:

```text
(&
  (objectClass=inetOrgPerson)
  (departmentNumber=ENG)
  (|(uid=an)(uid=chi))
)
```

Compact encoded form:

```text
(&(objectClass=inetOrgPerson)(departmentNumber=ENG)(|(uid=an)(uid=chi)))
```

Meaning: entry must be `inetOrgPerson`, belong to department `ENG`, **and** have `uid` equal to An **or** Chi. The inner OR must not be misread as allowing the department condition to be skipped.

When filters are complex, **checking parentheses and the condition tree** matters more than skimming a long string. An internal formatter utility can be used provided it does not alter syntax or send sensitive data externally.

### 5.3. The `*` Character: Presence, Substring, or Literal Data?

Three different expressions:

```text
(mail=*)          # Presence: has attribute mail
(cn=An*)          # Substring: starts with An
(cn=An\2a)        # Equality: literally matches the asterisk in "An*"
```

Per **RFC 4515**, an asterisk `*` in an assertion value must be escaped as `\2a` when searching for a **literal asterisk character** rather than a wildcard.

Special characters in filters:

| Literal Data | Escaped Representation in Filter |
| --- | --- |
| `*` | `\2a` |
| `(` | `\28` |
| `)` | `\29` |
| `\` | `\5c` |
| NUL | `\00` |

**Do not confuse with DN escaping (RFC 4514)**: a comma in an RDN value needs escaping when constructing a DN, but does not require the same escaping inside a filter assertion.

### 5.4. Why Inspect the Filter After Value Binding?

A user-entered name:

```text
an*)(uid=*)
```

If the application concatenates strings:

```java
// Dangerous: can turn data into filter syntax.
String filter = "(uid=" + userInput + ")";
```

the filter can take on a completely different meaning from looking up `uid` equal to that exact input.

Using the builder:

```java
LdapQuery safe = query()
    .base("ou=People")
    .searchScope(SearchScope.SUBTREE)
    .attributes("uid", "cn")
    .where("uid").is(userInput);

String encoded = safe.filter().encode();
```

The builder encodes special characters in **filter values** per Spring LDAP's API. In tests, you can inspect the escaped filter instead of concatenating strings and hoping the LDAP server figures it out.

**Note:** `LdapQueryBuilder.filter(String hardcodedFilter)` does **not automatically validate or escape** its input string. When building filters with parameters, choose `where(...).is(...)` or the `filter(String format, Object... params)` overload that encodes parameters. Never write `filter("(uid=" + userInput + ")")`.

## 6. Reading `attributes()`: Requested Return Data

`attributes()` describes the **projection** (which fields the server is asked to return), not entry-filtering criteria.

Example:

```java
LdapQuery q = query()
    .base("ou=People")
    .searchScope(SearchScope.SUBTREE)
    .attributes("uid", "cn", "mail")
    .where("departmentNumber").is("ENG");
```

`q.filter().encode()` will be:

```text
(departmentNumber=ENG)
```

While `Arrays.toString(q.attributes())` is:

```text
[uid, cn, mail]
```

**The filter uses `departmentNumber`, yet the mapper will not necessarily receive `departmentNumber`** because the query did not request returning that field. Likewise, requesting `mail` **does not mean an entry must have mail**; if you need to filter for entries with mail, add a presence condition.

### 6.1. `attributes() == null` Differs from `attributes().length == 0`

When `attributes(...)` has not been called, the getter may return **`null`** to indicate "no attribute list specified; use the template/server default".

Therefore, this code can fail:

```java
// Unsafe: attributes() may be null.
int length = q.attributes().length;
```

Instead:

```java
String[] requested = q.attributes();
if (requested == null) {
    System.out.println("Attributes: using defaults");
} else {
    System.out.println("Attributes: " + Arrays.toString(requested));
}
```

**Do not infer that `null` means return no attributes.** In LDAP, only the `1.1` selector used alone indicates requesting **no attributes**. The protocol default is to request readable user/application attributes.

### 6.2. Special Selectors

| Attribute Selection | Meaning |
| --- | --- |
| Unspecified | Typically requests default user attributes |
| `*` | Requests all user/application attributes |
| `+` | Requests operational attributes, per RFC 3673 if supported by server |
| `cn mail` | Requests only `cn` and `mail` |
| `cn modifyTimestamp` | Explicitly requests a user attribute and an operational attribute |
| `1.1` when used alone | Requests no attributes to be returned |

Values `*`/`+` or explicit attributes are all subject to server ACL policies. Requesting a field does not prove the application is permitted to read that field.

**The DN of a `SearchResultEntry` is not a regular `dn` attribute** in the `Attributes` array. If you need the DN, use an appropriate context/result mapping API; do not assume `attrs.get("dn")` works.

### 6.3. Using Projections to Protect Data and Performance

For a user listing screen, you might need only:

```java
.attributes("uid", "cn", "mail")
```

Do not request all attributes—especially `userPassword`, metadata, personal data, or group `member` lists holding huge numbers of DNs—if business logic does not need them. **Inspecting the query to verify no excess fields are requested** is an important part of code review.

Additionally, if the mapper calls `attrs.get("employeeNumber")` while the query only requests `uid` and `cn`, that is a contract mismatch between **projection and mapper**; the application may hit a `NullPointerException` if unhandled.

## 7. Reading `countLimit()` and `timeLimit()`

Both getters can return `null` when not explicitly declared.

| Value in `LdapQuery` | How to Interpret |
| --- | --- |
| `countLimit() == null` | Not configured on query; `LdapTemplate` decides the default |
| `countLimit() == 0` | Client requests no specific count limit per LDAP/JNDI semantics |
| `countLimit() == 50` | Sets a limit of 50 entries |
| `timeLimit() == null` | Not configured on query; template-layer default applies |
| `timeLimit() == 0` | Requests no specific search time limit |
| `timeLimit() == 3000` | Per JNDI API, 3,000 ms (3 seconds) |

**`null` and `0` are not the same in query configuration.** `null` means the query delegates choice of value to `LdapTemplate`; `0` is explicitly set and, per the `SearchControls` contract, means no specific client-side limit is requested. Neither overrides server quotas.

### 7.1. Do Not Read Count Limit as Page Size

`countLimit = 50` is **an entry limit for a single search**, not a mechanism to "fetch first page, next page". If there are actually 500 matching entries, the server may return `sizeLimitExceeded` or stop searching per policy. Never treat 50 entries as the complete result set if the search did not finish cleanly.

LDAP pagination requires a dedicated mechanism such as Simple Paged Results Control (RFC 2696) and cookie management, if supported by the server.

### 7.2. Do Not Confuse Time Limit with Network Timeout

Spring LDAP/JNDI's `timeLimit(3000)` is measured in **milliseconds**, whereas the LDAP protocol's `SearchRequest` `timeLimit` is in **seconds**. Timeouts for establishing connections or reading sockets (e.g., JNDI LDAP provider properties) are **separate mechanisms** from the search deadline.

Inspecting the query reveals application-requested limits, but it does not reveal all network/TLS/pooling timeouts or HTTP request deadlines.

## 8. Building a Structured Query Summary for Safe Debugging

Use a **structured query summary** for inspection and testing, rather than calling `query.toString()` and assuming it displays everything clearly.

### 8.1. Snapshot DTO for Test Environments

Java 17+ example:

```java
import java.util.Arrays;
import java.util.List;

import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

public final class LdapQueryInspector {

    public record QuerySnapshot(
        String relativeBase,
        SearchScope scope,
        List<String> requestedAttributes,
        Integer countLimit,
        Integer timeLimitMillis,
        String encodedFilter
    ) {}

    public static QuerySnapshot inspectForTest(LdapQuery q) {
        String[] attributes = q.attributes();

        return new QuerySnapshot(
            q.base().toString(),
            q.searchScope(), // null means use template default
            attributes == null ? null : List.copyOf(Arrays.asList(attributes)),
            q.countLimit(),
            q.timeLimit(),
            q.filter().encode()
        );
    }

    private LdapQueryInspector() {}
}
```

Usage:

```java
LdapQuery q = query()
    .base("ou=People")
    .searchScope(SearchScope.ONELEVEL)
    .attributes("uid", "cn")
    .countLimit(30)
    .timeLimit(2000)
    .where("objectClass").is("inetOrgPerson");

LdapQueryInspector.QuerySnapshot snapshot =
    LdapQueryInspector.inspectForTest(q);

System.out.println(snapshot);
```

**This snapshot is suitable for unit tests or controlled debugging. Do not log it directly in production** if the filter contains emails, account names, user DNs, or confidential values. The snapshot stores an encoded string representation, not an "authorized" object.

### 8.2. What Should Production Logs Record?

In production, prefer logging sufficient metadata for diagnostics without exposing query payloads:

| Data | Recommendation |
| --- | --- |
| Search base | Log only if it reveals no sensitive region; or use a region identifier code |
| Scope | Safe to log `OBJECT/ONELEVEL/SUBTREE` |
| Attribute selection | Log only approved field names; avoid sensitive fields |
| Count/time limit | Safe to log numbers |
| Filter | Never log raw user values; log query type name or redacted trace |
| Bind DN/credentials | Never log credentials; principal may also need masking |
| LDAP result code, duration | Appropriate for query monitoring |
| Correlation ID | Useful for linking logs across layers |

Having `filter().encode()` escape characters **does not make filter values non-sensitive**. Escaping is for syntax, not anonymization.

## 9. Writing Unit Tests to Verify Query Intent

A query built from dynamic filters should have tests verifying **three critical axes**:

1. Are base/scope properly constrained to the allowed region?
2. Does the final filter preserve all required conditions?
3. Do projection/limits match requirements?

### 9.1. Testing a Fixed Query

JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Arrays;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

class PeopleQueryTest {

    private static LdapQuery buildQuery() {
        return query()
            .base("ou=People")
            .searchScope(SearchScope.SUBTREE)
            .attributes("uid", "cn")
            .countLimit(50)
            .timeLimit(3000)
            .where("objectClass").is("inetOrgPerson")
            .and("departmentNumber").is("ENG");
    }

    @Test
    void checksQueryShape() {
        LdapQuery q = buildQuery();

        assertEquals("ou=People", q.base().toString());
        assertEquals(SearchScope.SUBTREE, q.searchScope());
        assertArrayEquals(new String[] {"uid", "cn"}, q.attributes());
        assertEquals(50, q.countLimit());
        assertEquals(3000, q.timeLimit());
        assertEquals(
            "(&(objectClass=inetOrgPerson)(departmentNumber=ENG))",
            q.filter().encode()
        );
    }
}
```

This example verifies **query configuration before calling the server**. It does not prove the LDAP server has matching entries, read permissions, or expected matching rules.

### 9.2. Testing Default Values

```java
LdapQuery q = query().where("objectClass").is("inetOrgPerson");

assertTrue(q.base().isEmpty());
assertNull(q.searchScope());
assertNull(q.attributes());
assertNull(q.countLimit());
assertNull(q.timeLimit());
assertEquals("(objectClass=inetOrgPerson)", q.filter().encode());
```

This test is especially helpful if code review catches a query that omits base/scope: **defaults come from `ContextSource` and `LdapTemplate`, not from within the query itself**.

### 9.3. Testing Inputs with Special Characters

```java
String suspiciousUid = "a*b";

LdapQuery q = query()
    .base("ou=People")
    .searchScope(SearchScope.SUBTREE)
    .where("uid").is(suspiciousUid);

assertEquals("(uid=a\\2ab)", q.filter().encode());
```

In a Java string literal, `"\\2a"` represents a filter string containing a single backslash before `2a`. This test confirms `*` is treated as **data inside an equality filter** rather than a wildcard.

Similarly, test parentheses and backslashes in inputs. Also test missing attributes, zero matching entries, and LDAP server errors in integration tests.

## 10. Notable Security Bug: Filter Loss When Copying a Query

When code spans multiple service/repository layers, a common pattern is **building a base query and adding conditions later**. Yet this is where data-scoping conditions are easily lost by mistake.

**Spring published CVE-2026-59368 on November 19, 2026** regarding `LdapQueryBuilder.fromQuery(LdapQuery)`. In affected versions, a builder created from a query that already had a filter and then given a new filter could **silently replace the old filter** instead of preserving or rejecting it. If the old filter restricted tenant or OU, the final query could become far broader than intended.

### 10.1. Why Is This a Problem?

Suppose an original query contains:

```text
(&(objectClass=inetOrgPerson)(departmentNumber=ENG))
```

The calling layer intends to add `uid=an`, but accidentally replaces it with:

```text
(uid=an)
```

If an entry `uid=an` exists outside ENG within the same search base, the final query has **lost its department constraint**. In a multi-tenant system, this can breach access boundaries.

**Never assume calling `fromQuery(...)` automatically ANDs the old and new filters.** Always inspect `query.filter().encode()` and test mandatory conditions.

### 10.2. Affected Versions and Remediation per Spring

Per Spring's advisory, affected ranges include:

| Spring LDAP Branch | Affected Versions | Fixed Version |
| --- | --- | --- |
| 4.1.x | 4.1.0–4.1.2 | **4.1.3** (OSS) |
| 4.0.x | 4.0.0–4.0.6 | **4.0.7** (OSS) |
| 3.3.x | 3.3.0–3.3.9 | **3.3.10** (Enterprise) |
| 3.1.x–3.2.x | From 3.1.0 to 3.2.19 | **3.2.20** (Enterprise) |

The advisory also lists Enterprise fixes for additional branches. In patched versions, attempting to add a filter to a builder created via `fromQuery(existingQuery)` is rejected with `IllegalStateException` instead of silently dropping the previous filter.

`fromQuery(...)` is marked deprecated in patched releases and replaced with **`LdapQueryBuilder.withQuery(...)`**, which intentionally copies query parameters **excluding the filter**. When you want to keep the original filter, you must **re-attach it explicitly**.

Reference: [Spring Security Advisory — CVE-2026-59368](https://spring.io/security/cve-2026-59368/).

### 10.3. Explicit Filter Composition Pattern

On versions with `withQuery(...)`, you can preserve the original filter using `AndFilter`:

```java
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.filter.Filter;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

// sourceQuery already contains base, scope, attributes, and scoping conditions.
Filter combined = new AndFilter()
    .and(sourceQuery.filter())
    .and(new EqualsFilter("uid", requestedUid));

// withQuery copies non-filter parameters.
LdapQuery narrowed = LdapQueryBuilder.withQuery(sourceQuery)
    .filter(combined);

String resultFilter = narrowed.filter().encode();
```

Expected form:

```text
(&(&(objectClass=inetOrgPerson)(departmentNumber=ENG))(uid=an))
```

This is a valid nested AND filter: the original conditions are **preserved**, with `uid=an` added. `EqualsFilter` encodes the attribute value via Spring LDAP's filter API; `requestedUid` is never concatenated directly into a filter string.

**Compatibility note:** `withQuery(...)` is an API in patched versions; if a project uses an older version, **upgrade** or build a fresh query with all controlled conditions. Do not assume this code compiles on earlier Spring LDAP versions before upgrading.

### 10.4. Checks Needed After Changing

- Verify `filter().encode()` contains **every mandatory condition**, especially tenant, OU, group, and permission predicates.
- Verify base/scope is no broader than policy allows.
- Test that a user in tenant A cannot look up entries belonging solely to tenant B.
- Test that when adding a new condition, the old filter remains intact or the code clearly rejects the attempt.
- Check the exact Spring LDAP version in your dependency tree and plan upgrades per the advisory.
- **Do not treat filters as the sole security boundary**: the bind account and LDAP ACLs must enforce actual access restrictions.

## 11. Debugging with `ldapsearch` to Cross-Check Behavior

Inspecting the query in Java is step one. When you need to verify actual search behavior, translate the parameters into an equivalent `ldapsearch` command.

Suppose:

```text
ContextSource.base = dc=example,dc=org
Query base         = ou=People
Scope              = ONELEVEL
Filter             = (&(objectClass=inetOrgPerson)(departmentNumber=ENG))
Attributes         = uid,cn
Count limit        = 30
Time limit         = 2000 ms
```

OpenLDAP command-line client example:

```bash
ldapsearch -LLL -x -H "ldaps://ldap.example.org:636" \
  -D "cn=ldap-reader,ou=ServiceAccounts,dc=example,dc=org" -W \
  -b "ou=People,dc=example,dc=org" \
  -s one -z 30 -l 2 \
  "(&(objectClass=inetOrgPerson)(departmentNumber=ENG))" \
  uid cn
```

Mapping explanation:

| `LdapQuery` | `ldapsearch` |
| --- | --- |
| `base("ou=People")` + `ContextSource.base` | `-b "ou=People,dc=example,dc=org"` |
| `SearchScope.ONELEVEL` | `-s one` |
| `filter().encode()` | Quoted filter string |
| `attributes("uid","cn")` | `uid cn` at end of command |
| `countLimit(30)` | `-z 30` |
| `timeLimit(2000)` | `-l 2` (seconds in CLI) |

**Never place credentials on the command line**; use `-W` to prompt for the password. Always use TLS with certificate verification. The CLI tool also does not automatically know Spring's base, so pass the **full DN**.

If `ldapsearch` returns different data from the application, check server URL, principal, ACLs, referrals, search scope, timeout, filter, pool settings, and provider version. **A query with the same filter string on two servers is not guaranteed to return identical results** if replication or permissions differ.

## 12. Commonly Misread Scenarios

| Misinterpretation | Correct Reading |
| --- | --- |
| "An empty `base()` means search the entire directory." | Query uses an empty relative base; `ContextSource.base` still sets the actual root. |
| "`searchScope() == null` means OBJECT." | `null` delegates to the template's default; do not assume a specific scope. |
| "`ONELEVEL` includes all descendants." | Only direct children. |
| "`SUBTREE` searches only child entries, excluding base." | Evaluates both base and descendants. |
| "`attributes("mail")` requires entries to have mail." | Requests the field in output; the filter decides which entries match. |
| "`filter().encode()` tells you for sure which entries the server returns." | It only describes the condition; results depend on schema, data, ACLs, and scope. |
| "`countLimit(50)` equals the first page of 50 entries." | Size limit differs from pagination. |
| "`timeLimit(3000)` means 3,000 seconds." | JNDI/Spring LDAP APIs use milliseconds. |
| "`filter(String)` automatically escapes external data." | Hardcoded filter strings do not auto-escape. |
| "`fromQuery` always preserves the original filter when adding conditions." | Advisory and version differences exist; inspect and remediate. |
| "Escaped filter strings are safe to log publicly." | Escaping does not redact sensitive data. |
| "Passing query unit tests means server ACLs are safe." | Server permissions must be verified in integration tests. |

## 13. Practical Query Review Workflow

When code-reviewing a repository, follow this ordered checklist.

**Step 1 — Confirm what data may be searched.** Identify which users/tenants/OUs are accessible. Verify boundaries are enforced in LDAP ACLs, the application layer, and query design.

**Step 2 — Inspect relative base and `ContextSource.base`.** Resolve the full DN. Check for duplicate suffixes, wrong OUs, or overly broad branches.

**Step 3 — Inspect scope.** `OBJECT`, `ONELEVEL`, or `SUBTREE`? If `null`, verify `LdapTemplate`'s default. Set explicit scope for critical use cases.

**Step 4 — Inspect the final filter.** Check `filter().encode()` in tests. Evaluate AND/OR/NOT, escaped values, and restrictive conditions. Scrutinize any code that copies or modifies filters.

**Step 5 — Check projection.** Does `attributes()` include the fields the mapper needs? Does it needlessly request sensitive or huge multi-valued fields?

**Step 6 — Check count/time limits.** Distinguish `null` from `0`; verify whether the server imposes tighter quotas; consider pagination when a query must return all data.

**Step 7 — Test against a suitable directory.** Unit tests verify query shape; integration tests verify ACLs, schemas, data, server errors, timeouts, and post-replication results.

## 14. Practice and Self-Check Questions

Suppose:

```text
ContextSource.base = dc=example,dc=org
ou=People
├── uid=an
├── uid=binh
└── ou=Engineering
    └── uid=chi
```

An/Binh/Chi are `inetOrgPerson`. `departmentNumber` for An and Chi is `ENG`, and for Binh is `SUP`.

**Exercise 1.** Query:

```java
LdapQuery q = query()
    .base("ou=People")
    .searchScope(SearchScope.ONELEVEL)
    .attributes("uid", "cn")
    .where("departmentNumber").is("ENG");
```

Which entries does the query inspect? Is Chi found? Does `attributes("uid", "cn")` alter the filter?

**Exercise 2.** With `ContextSource.base = dc=example,dc=org` and `q.base().toString()` equal to `ou=People`, what is the full search base?

**Exercise 3.** Why does `q.searchScope() == null` not allow concluding the scope is `OBJECT`?

**Exercise 4.** Read the filter:

```text
(&(objectClass=inetOrgPerson)(|(uid=an)(uid=chi)))
```

Which entries in the sample data can match when scope is `SUBTREE` and base is People?

**Exercise 5.** A query filters by `departmentNumber`, yet requests only `attributes("uid", "cn")`. Is the mapper guaranteed to receive `departmentNumber`?

**Exercise 6.** If `attributes() == null`, should the program interpret that as "return no attributes" or "use default selection"?

**Exercise 7.** With input `uid = "a*b"`, what filter value should `where("uid").is(input)` generate so `*` is treated as data?

**Exercise 8.** A query has `countLimit() == null` and `timeLimit() == null`. Can you conclude the server enforces no limits?

**Exercise 9.** A query, after merging conditions from another source, loses `(departmentNumber=ENG)` while keeping `(uid=an)`. Why is this dangerous? What should be tested?

**Exercise 10.** In production logging, why should `q.filter().encode()` not be printed unchecked even when the filter is properly escaped?

### Suggested Answers

1. `ONELEVEL` inspects direct children: An, Binh, and child containers; the `ENG` filter selects **An** in the sample data. Chi is at the grandchild level so Chi is not inspected. `attributes` determines only returned fields.
2. `ou=People,dc=example,dc=org`.
3. `null` means the query delegates default selection to `LdapTemplate`. To know the actual scope, inspect the template and version.
4. **An and Chi**, because both have `objectClass=inetOrgPerson` and `uid` matching one of the two values.
5. **No.** Filter and projection are independent; you must request that attribute if the mapper needs to read it.
6. **Default selection**; not equivalent to selector `1.1`.
7. `(uid=a\2ab)`, because `\2a` represents a literal asterisk character in a filter value.
8. **No.** The query sets no limit, yet `LdapTemplate` and the server can still enforce defaults/quotas.
9. The final filter may be broader than intended and cross business/tenant boundaries. Test **the entire `filter().encode()`**, especially mandatory conditions, and check the Spring LDAP version and CVE patch.
10. Escaping only protects filter syntax, not hiding emails/usernames/employee IDs; raw logs can leak sensitive data.

## 15. Key Takeaways

- **Inspect `LdapQuery` using getters** rather than guessing from partial builder code: `base()`, `searchScope()`, `attributes()`, `countLimit()`, `timeLimit()`, and `filter().encode()`.
- **A query's base is usually relative to `ContextSource.base`**; to know the actual search area, inspect both.
- **Scope** decides depth; **filter** decides matching conditions; **attributes** decides returned fields. These three are independent yet together determine behavior.
- `searchScope()`, `attributes()`, `countLimit()`, and `timeLimit()` can be **`null`**, meaning unspecified on the query. Never equate `null` with `0`.
- **Inspecting the final filter** catches missing conditions, escaping bugs, or overwritten conditions when copying queries. For `fromQuery`, watch out for advisory **CVE-2026-59368** and use a patched Spring LDAP release.
- Unit tests verify query shape; integration tests verify the LDAP server, schema, ACLs, data, and limits. Never use query filters as the sole authorization layer.

### References

- [Spring LDAP — Interface LdapQuery](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/query/LdapQuery.html): getters for base, scope, filter, attributes, and limits.
- [Spring LDAP — LdapQueryBuilder](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/query/LdapQueryBuilder.html): query building and `fromQuery`, `filter` methods.
- [Spring LDAP — Filter interface](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/filter/Filter.html): the `encode()` method.
- [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html): filter types, parameters, and builder ordering.
- [Spring LDAP — SearchScope](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/query/SearchScope.html): `OBJECT`, `ONELEVEL`, `SUBTREE`.
- [Spring — Security Advisory CVE-2026-59368](https://spring.io/security/cve-2026-59368/): risk of condition loss when using `fromQuery`, affected versions, and fixed versions.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html): SearchRequest, base/scope/filter/attribute selection, and result codes.
- [RFC 4515 — String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html): filter representation and escaping.
- [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html): DN/RDN and escaping.
- [RFC 3673 — All Operational Attributes](https://www.rfc-editor.org/rfc/rfc3673.html): the `+` selector.
- [RFC 2696 — Simple Paged Results](https://www.rfc-editor.org/rfc/rfc2696.html): cookie-based LDAP paging.
