# Building Filters with LdapQueryBuilder

In **Spring Data LDAP**, an entry search query is more than just a condition string. The application must specify the **search base**, **search scope**, **LDAP filter**, time/count limits, and the set of attributes to return. Spring LDAP provides `LdapQueryBuilder` to describe these components using a strongly typed fluent API, then passes the resulting `LdapQuery` object to `LdapTemplate` or corresponding search APIs.

This lesson belongs to the **Filters** chapter and focuses on **"Building Filters with LdapQueryBuilder"**. You will learn how to construct queries ranging from simple equality to nested AND/OR/NOT groups, choose equality/presence/substring/ordering conditions, control base and scope, bound result sizes, select returned attributes, handle untrusted inputs, and test filters. Examples are framed in the context of **SPRING_DATA_LDAP**: accessing a directory from Java/Spring, mapping entries by DN, `objectClass`, and schema, using repositories/`LdapTemplate`, securing filters, and enforcing access controls.

**Main idea:** `LdapQueryBuilder` creates a **description of an LDAP search**. It does not execute the search itself, does not grant permissions, does not turn LDAP into SQL, and does not guarantee every filter performs well on every directory server.

## 1. Where Does `LdapQueryBuilder` Fit in the Query Flow?

A request to find a user by UID flows through these steps:

```text
Business input
  username = "u1001"
       │
       ▼
LdapQueryBuilder
  base + scope + filter + limits + attributes
       │
       ▼
LdapQuery
       │
       ▼
LdapTemplate.search(query, mapper)
       │
       ▼
ContextSource / JNDI
       │
       ▼
LDAP server
  schema + matching rules + ACL + indexes
       │
       ▼
AttributesMapper / ContextMapper / ODM
       │
       ▼
Java DTO or entity
```

Each component has a distinct responsibility:

| Component | Responsibility |
|---|---|
| `LdapQueryBuilder` | Builds the configuration and criteria for an LDAP search |
| `LdapQuery` | Holds base, scope, filter, limits, and returned attributes |
| `LdapTemplate` | Executes LDAP operations |
| `ContextSource` | Supplies directory contexts/connections |
| LDAP server | Evaluates filters against schemas, matching rules, and ACLs |
| Mapper/ODM | Converts entries/attributes into Java objects |

`LdapQueryBuilder` lives in package `org.springframework.ldap.query`. A common way to start:

```java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;
```

`query()` is statically imported from `LdapQueryBuilder` for brevity. If you prefer not to use static imports, call `LdapQueryBuilder.query()`.

## 2. What Does an LDAP Search Consist Of?

Before building filters, distinguish the parameters of an LDAP search:

```text
Context base: dc=example,dc=org
       │
       └── Search base: ou=people
               │
               ├── Scope: SUBTREE
               │
               ├── Filter:
               │   (&(objectClass=inetOrgPerson)(uid=u1001))
               │
               ├── Requested attributes:
               │   uid, cn, mail
               │
               ├── Count limit: 100
               └── Time limit: 3000 ms
```

| Parameter | Meaning | Example |
|---|---|---|
| Context base | Base configured on `ContextSource` | `dc=example,dc=org` |
| Search base | Starting point relative to context base | `ou=people` |
| Search scope | Search depth | `ONELEVEL` or `SUBTREE` |
| Filter | Condition selecting entries | `(&(objectClass=inetOrgPerson)(uid=u1001))` |
| Attributes | Attributes the server should return | `uid`, `cn`, `mail` |
| Count limit | Maximum number of entries | `100` |
| Time limit | Search time limit | `3000` ms |

**Search base is not a filter.** For example, `ou=people` restricts where to search, while `(uid=u1001)` selects entries by attribute. An accurate filter with an overly broad base can still force the server to scan large amounts of data.

## 3. Creating Simple Queries with `where` and `is`

Suppose the directory contains this entry:

```ldif
dn: uid=u1001,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: u1001
cn: An Nguyen
sn: Nguyen
mail: an@example.org
```

To find entries with `objectClass=inetOrgPerson` and `uid=u1001`:

```java
LdapQuery userQuery = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is("u1001");
```

The corresponding filter looks like:

```ldap
(&(objectClass=inetOrgPerson)(uid=u1001))
```

Explanation:

- `query()` creates a new builder.
- `base("ou=people")` selects the user branch.
- `searchScope(SearchScope.SUBTREE)` searches within the OU and child branches.
- `where("objectClass").is(...)` creates the first condition.
- `and("uid").is(...)` adds an AND condition.

**At least one filter condition must be specified.** A builder with only base/scope and no filter is not a complete query. Add `objectClass` or another sufficiently selective condition to avoid overly broad searches.

## 4. Choosing Base DN and Search Scope

`LdapQueryBuilder` lets you set the search base with a `String` or `javax.naming.Name`:

```java
LdapQuery request = query()
        .base("ou=people")
        .searchScope(SearchScope.ONELEVEL)
        .where("objectClass").is("inetOrgPerson");
```

If `ContextSource` is already configured with base `dc=example,dc=org`, `base("ou=people")` is interpreted relative to the context base. The effective search DN is:

```text
ou=people,dc=example,dc=org
```

Scope values:

| SearchScope | Range | When to Use |
|---|---|---|
| `OBJECT` | The entry at the search base itself | Inspecting a single entry whose DN is known |
| `ONELEVEL` | Direct child entries | An OU whose users live directly beneath it |
| `SUBTREE` | Base and all descendants | Users organized across multiple nested OUs |

Example:

```java
// Only direct child entries of ou=people.
LdapQuery directPeople = query()
        .base("ou=people")
        .searchScope(SearchScope.ONELEVEL)
        .where("objectClass").is("inetOrgPerson");

// Also search inside child OUs.
LdapQuery allPeople = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .where("objectClass").is("inetOrgPerson");
```

`SUBTREE` does not mean searching across every naming context, domain, or entire forest. The directory server only returns data within what the endpoint can serve, subject to referrals, ACLs, and topology. Pick the narrowest scope that satisfies business requirements.

### When to Use `Name` Instead of `String`?

When building a base DN from components, use `LdapNameBuilder` to avoid manual RDN concatenation:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name peopleBase = LdapNameBuilder.newInstance("dc=example,dc=org")
        .add("ou", "people")
        .build();

LdapQuery queryByName = query()
        .base(peopleBase)
        .searchScope(SearchScope.SUBTREE)
        .where("objectClass").is("inetOrgPerson");
```

Understand the DN configured on `ContextSource` versus relative DNs in queries so you do not duplicate the base twice. DN escaping under RDN syntax differs from LDAP filter value escaping.

## 5. Limiting Results, Time, and Returned Attributes

The builder supports search controls:

```java
LdapQuery activeUsers = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .countLimit(100)
        .timeLimit(3000)
        .attributes("uid", "cn", "mail")
        .where("objectClass").is("inetOrgPerson")
        .and("employeeStatus").is("active");
```

| Method | Effect | Points to Remember |
|---|---|---|
| `countLimit(int)` | Limits number of returned entries | `0` means no limit set on this query |
| `timeLimit(int)` | Limits search duration | Measured in milliseconds per JNDI search controls |
| `attributes(String...)` | Specifies attributes to return | Defaults generally to all attributes |
| `base(String/Name)` | Sets search base | Relative to context source base |
| `searchScope(SearchScope)` | Sets search scope | Builder default is `SUBTREE` in current APIs |

Query limits do not override server-side policies. The server can enforce lower size/time limits, return referrals, or throw errors when results are truncated. **Never treat a returned list as complete if the operation terminates with a size-limit/time-limit error or partial result.**

Nor is `countLimit` an offset-based pagination mechanism. To iterate over large datasets, use an appropriate paging control and handle server cookies and limits.

### Return Only Necessary Attributes

If an endpoint only displays UID, name, and email, do not fetch every attribute:

```java
LdapQuery summaryQuery = query()
        .base("ou=people")
        .attributes("uid", "cn", "mail")
        .where("objectClass").is("inetOrgPerson");
```

Limiting attributes reduces payload size, memory usage, and the risk of accidentally reading sensitive data. If operational or binary attributes are needed, configure them explicitly per server capabilities and granted permissions.

## 6. Comparisons Supported by `ConditionCriteria`

After `where("attribute")`, `ConditionCriteria` provides common filter builders:

| Method | LDAP Filter | Meaning |
|---|---|---|
| `is(value)` | `(uid=u1001)` | Equality |
| `isPresent()` | `(mail=*)` | Attribute exists |
| `not().is(value)` | `(!(sn=Nguyen))` | Negated equality |
| `like(pattern)` | `(cn=An*Nguyen)` | Substring with wildcard |
| `whitespaceWildcardsLike(text)` | `(cn=An*Nguyen)` | Replaces whitespace with wildcards |
| `gte(value)` | `(modifyTimestamp>=...)` | Greater-than-or-equal |
| `lte(value)` | `(modifyTimestamp<=...)` | Less-than-or-equal |

Examples:

```java
LdapQuery withMail = query()
        .base("ou=people")
        .where("mail").isPresent();

LdapQuery surnameNotNguyen = query()
        .base("ou=people")
        .where("sn").not().is("Nguyen");

LdapQuery namePrefix = query()
        .base("ou=people")
        .where("cn").like("An*");

LdapQuery updatedAfter = query()
        .base("ou=people")
        .where("modifyTimestamp").gte("20261126000000Z");
```

**Do not assume every Java comparison maps cleanly to LDAP.** `gte`/`lte` require attributes with an appropriate ordering matching rule. `like` requires a substring matching rule. Servers may apply case sensitivity or normalization per schema. Specifically, `modifyTimestamp` is an operational attribute on many directories; verify read/search permissions and timestamp formatting.

### `LIKE` Is Not SQL `LIKE`

In LDAP filters, `*` is the substring wildcard. For example, `(cn=An*)` matches values starting with `An`; `(cn=*Nguyen)` matches values ending with `Nguyen`; `(cn=*Ng*)` matches strings containing `Ng`.

`like("An*")` allows intentional wildcards in the pattern. When users supply free-text input, never assume their `*` characters should become wildcards. Clarify whether business logic wants **exact matching** or **pattern matching**, validate patterns, and test special characters.

## 7. Combining Conditions with AND

To find users of class `inetOrgPerson`, with surname Nguyen and an email:

```java
LdapQuery query = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .where("objectClass").is("inetOrgPerson")
        .and("sn").is("Nguyen")
        .and("mail").isPresent();
```

Corresponding filter:

```ldap
(&(objectClass=inetOrgPerson)(sn=Nguyen)(mail=*))
```

All conditions must match. With multiple AND conditions, each attribute/value pair is appended with `and(...)`.

Common mistakes:

- Writing `and("sn").is("Nguyen")` before calling `where(...)`.
- Using Java property names instead of actual LDAP attribute names.
- Forgetting `objectClass` in schemas containing multiple entry types.
- Calling `isPresent()` and assuming it checks for non-empty or well-formed values. It only checks attribute presence per LDAP filters.

## 8. Combining OR and Nested Condition Groups

When finding people with surname Nguyen **or** given name An, you can use `or(...)`:

```java
LdapQuery query = query()
        .base("ou=people")
        .where("objectClass").is("inetOrgPerson")
        .and(query()
                .where("sn").is("Nguyen")
                .or("givenName").is("An"));
```

Corresponding filter:

```ldap
(&(objectClass=inetOrgPerson)(|(sn=Nguyen)(givenName=An)))
```

`ContainerCriteria` supports AND/OR with nested criteria. This is essential for preserving exact logical grouping.

Business example: **(surname Nguyen or given name An) and has email**:

```java
LdapQuery query = query()
        .base("ou=people")
        .where("objectClass").is("inetOrgPerson")
        .and(query()
                .where("sn").is("Nguyen")
                .or("givenName").is("An"))
        .and("mail").isPresent();
```

Filter:

```ldap
(&(objectClass=inetOrgPerson)(|(sn=Nguyen)(givenName=An))(mail=*))
```

Do not write `(A OR B AND C)` when the requirement is `(A OR B) AND C`. Build test fixtures where both parenthesizations yield different results to catch grouping bugs.

## 9. NOT, Presence, and Absent Attributes

Example:

```java
LdapQuery notBlocked = query()
        .base("ou=people")
        .where("mail").not().is("blocked@example.org");
```

Filter:

```ldap
(!(mail=blocked@example.org))
```

Important nuance: negated equality does not necessarily mean "the attribute exists and has a different value". An entry **without `mail`** can still satisfy the negated filter under LDAP semantics. If business logic requires having an email that is not blocked, state it explicitly:

```java
LdapQuery hasAllowedMail = query()
        .base("ou=people")
        .where("mail").isPresent()
        .and("mail").not().is("blocked@example.org");
```

Filter:

```ldap
(&(mail=*)(!(mail=blocked@example.org)))
```

For multi-valued attributes, equality checks whether any value in the set matches; NOT must be tested with multi-valued entries, entries missing the attribute, and ACL-hidden attributes. Never apply SQL `NULL` intuition directly to LDAP.

## 10. Using `Filter` Objects When Expressions Are Complex

For deeply nested or conditionally assembled criteria, you can construct a filter tree using package `org.springframework.ldap.filter` and pass it to `LdapQueryBuilder.filter(Filter)`.

Example: **(objectClass=inetOrgPerson) AND (sn=Nguyen OR givenName=An) AND mail present**:

```java
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.filter.OrFilter;
import org.springframework.ldap.filter.PresentFilter;
import org.springframework.ldap.query.LdapQuery;

AndFilter root = new AndFilter();
root.and(new EqualsFilter("objectClass", "inetOrgPerson"));

OrFilter nameCondition = new OrFilter();
nameCondition.or(new EqualsFilter("sn", "Nguyen"));
nameCondition.or(new EqualsFilter("givenName", "An"));

root.and(nameCondition);
root.and(new PresentFilter("mail"));

LdapQuery query = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .filter(root);
```

Advantages of this approach:

- Separates each filter branch into variables for readability and testing.
- Allows adding branches dynamically based on business conditions.
- Avoids building filter strings via string concatenation.
- Makes small sub-filters easy to reuse across multiple queries.

Do not mix both filter declaration styles on the same builder: once `filter(...)` is called, do not chain `where(...)`. Pick one style per query. Filter classes still require controlled attribute names and values passed through proper constructors/APIs.

## 11. Hardcoded Filters vs. Parameterized Filters

`LdapQueryBuilder` provides several `filter(...)` overloads. Understand their security differences clearly.

### 11.1 Hardcoded String Filter

```java
LdapQuery query = query()
        .base("ou=people")
        .filter("(&(objectClass=inetOrgPerson)(employeeStatus=active))");
```

`filter(String hardcodedFilter)` uses the filter string **verbatim**, without escaping or validating it. Only use it for static filters controlled by developers. Never concatenate HTTP input into it.

### 11.2 Parameterized Format Filter

When you need a fixed filter structure with dynamic values, use the `filter(String, Object...)` overload:

```java
LdapQuery parameterizedQuery = query()
        .base("ou=people")
        .filter(
                "(&(objectClass={0})(uid={1}))",
                "inetOrgPerson",
                username);
```

Spring LDAP formats parameters and **encodes values** so input cannot alter filter syntax. The format string itself must remain application-controlled; never accept a format string from a client.

### 11.3 `Filter` Objects

```java
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;

AndFilter filter = new AndFilter();
filter.and(new EqualsFilter("objectClass", "inetOrgPerson"));
filter.and(new EqualsFilter("uid", username));

LdapQuery objectQuery = query()
        .base("ou=people")
        .filter(filter);
```

Comparing options:

| Approach | Automatically Encodes Dynamic Values? | When to Use |
|---|---|---|
| `filter(String)` | **No** | Developer-authored hardcoded filters |
| `filter(String, Object...)` | **Yes**, encodes parameters | Fixed filter template with varying values |
| `filter(Filter)` | Per the filter object implementation | Building filter trees with dedicated classes |
| `where(...).is(...)` | Yes, per query criteria | Standard fluent queries |

Never use `filter(String)` with concatenated raw usernames or external data. That is a classic LDAP injection flaw.

## 12. Building Dynamic Queries While Constraining Attribute Names

Many search screens allow filtering by one of several fields. An attribute name **is not an attribute value**: LDAP filter builders encode values, but attribute names must be valid identifiers controlled by the application.

Example allowing searches by UID, email, or common name:

```java
import java.util.Set;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class DirectorySearchQueries {

    private static final Set<String> ALLOWED_ATTRIBUTES =
            Set.of("uid", "mail", "cn");

    public LdapQuery exactMatch(
            String attribute, String value) {

        if (!ALLOWED_ATTRIBUTES.contains(attribute)) {
            throw new IllegalArgumentException(
                    "Unsupported search attribute");
        }
        if (value == null || value.isBlank() || value.length() > 128) {
            throw new IllegalArgumentException(
                    "Invalid search value");
        }

        return query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .countLimit(100)
                .timeLimit(3000)
                .where(attribute).is(value);
    }
}
```

The allowlist protects **attribute names**; the builder encodes **values**. Never let requests supply `objectClass`, `userPassword`, or arbitrary attributes to alter search scope or leak data.

In multi-tenant or multi-OU setups, base DNs must also come from configuration or validated mappings—never accept raw DNs from clients.

## 13. Executing `LdapQuery` with `LdapTemplate`

The builder only constructs the query; `LdapTemplate` executes the search. Example using `AttributesMapper` to return DTOs:

```java
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class DirectoryPersonSearch {

    public record PersonSummary(
            String uid, String commonName, String email) {}

    private final LdapTemplate ldapTemplate;

    public DirectoryPersonSearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonSummary> findByUid(String username) {
        if (username == null || username.isBlank()
                || username.length() > 128) {
            throw new IllegalArgumentException("Invalid username");
        }

        LdapQuery request = query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .countLimit(100)
                .timeLimit(3000)
                .attributes("uid", "cn", "mail")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(username);

        AttributesMapper<PersonSummary> mapper = attrs ->
                new PersonSummary(
                        read(attrs, "uid"),
                        read(attrs, "cn"),
                        read(attrs, "mail"));

        return ldapTemplate.search(request, mapper);
    }

    private static String read(Attributes attrs, String name)
            throws NamingException {
        Attribute attribute = attrs.get(name);
        return attribute == null
                ? null
                : (String) attribute.get();
    }
}
```

This is a complete example of a focused search class. Key highlights:

- `username` is validated for blankness and length before searching.
- The filter uses `where("uid").is(username)`, avoiding string concatenation.
- Base and scope are fixed inside the service.
- Only three attributes are requested.
- The mapper handles missing `mail` gracefully.
- The result is a DTO, avoiding accidental return of entire entries or sensitive attributes.

If you need the DN and context metadata, use `ContextMapper<T>` with `DirContextOperations`. In that case, distinguish DNs relative to the context base from full namespace DNs. Choose the mapper based on needed data; do not load all attributes just to obtain a DN if the API supports minimal retrieval.

## 14. `LdapQueryBuilder` and ODM / Repositories

An ODM entity:

```java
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
public class DirectoryPerson {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    public DirectoryPerson() {}
    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }
    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) {
        this.commonName = commonName;
    }
}
```

You can combine the query builder with Spring LDAP's ODM entity search API:

```java
LdapQuery request = query()
        .base("ou=people")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is("u1001");

List<DirectoryPerson> people =
        ldapTemplate.find(request, DirectoryPerson.class);
```

Here two distinct responsibilities are at work:

- `LdapQueryBuilder` constructs the filter, base, and scope.
- `ldapTemplate.find(request, DirectoryPerson.class)` instructs ODM to map matching entries to entities.

If an API only needs a few fields, `AttributesMapper` and a DTO can be lighter. If you need domain objects with consistent mappings across multiple operations, ODM entities fit better.

`LdapRepository` also provides derived query methods based on entity properties, such as `findByUid(...)`. Both query methods and `LdapQueryBuilder` can issue searches, though the builder shines when you need explicit base, scope, limits, attribute projections, or dynamic filter trees. Do not assume the query builder replaces all repository features.

## 15. Limits: Paging, Matching Rules, Referrals, and ACLs

A valid filter does not guarantee a search returns complete results or runs fast.

### Paging and Count Limits

`countLimit(100)` caps the number of returned entries; it does not provide offset/page numbers. For large result sets, use an appropriate paged results control. Paged searches rely on server-side cookies; never combine pages if a cookie errors or a search fails to complete.

### Matching Rules and Schemas

`gte`/`lte` require ordering matching rules. `like` requires substring matching rules. Attribute types, normalization, case sensitivity, and server schemas all affect results. Especially for binary or DN-valued attributes, never compare them as plain strings unless supported by the schema.

### Referrals and Partial Results

Servers may return referrals/continuation references or partial result errors. JNDI/Spring LDAP configuration governs how the client handles them. Do not blindly enable ignoring partial results and treat the list as complete when business rules require completeness.

### ACLs and Bind Permissions

Filters only ask which conditions match; **ACLs decide whether the service account may search/read those attributes**. A missing attribute in results may indicate either an absent value or missing read permission. Always test with the application's actual bind account.

### Performance

- Narrow the base DN and search scope.
- Include an appropriate `objectClass` condition.
- Query indexed attributes confirmed with the directory owner.
- Return only required attributes.
- Apply time/count limits and paging.
- Avoid overly broad filters or ORs with thousands of branches.
- Measure latency and real entry counts against the target directory.

## 16. Common Mistakes When Building Queries

| Mistake | Consequence | Fix |
|---|---|---|
| Omitting `base(...)` | Searches from default context base, potentially wider than intended | Set an explicit base |
| Confusing base with filter | Searches the wrong branch or condition | Separate base DN from filter criteria |
| Forgetting `searchScope(...)` | Uses a default that may be broader than intended | Explicitly pick `OBJECT`/`ONELEVEL`/`SUBTREE` |
| No filter | Query builder lacks valid search criteria | Add at least one filter condition |
| Calling `base` after `where` | Violates builder configuration order | Declare base/scope before filter |
| Concatenating raw username into filter | LDAP injection | Use `where(...).is(value)` or parameterized filters |
| Using `filter(String)` with user input | Bypasses escaping and validation | Use parameterized overload or `Filter` objects |
| Taking attribute names from clients | Allows querying attributes outside allowlist | Allowlist attribute names |
| Using `like` for exact match | Wildcards broaden results unintentionally | Use `is` |
| Using `not().is(...)` assuming attribute exists | Entries lacking the attribute can match | Combine with `isPresent()` if required |
| Calling `gte` on attributes lacking ordering rule | Search fails or yields unexpected results | Verify schema and matching rules |
| Treating `countLimit` as paging | Only caps entry count, provides no offset | Use paged results controls |
| Fetching all attributes | Large payloads and potential data exposure | Specify `attributes(...)` |
| Ignoring size/time/partial exceptions | Truncated lists treated as complete | Classify errors and report status |

## 17. Testing Filters and Queries

A solid test suite verifies **filter logic, base/scope, and directory outcomes**, not merely whether code compiles.

### 17.1 Unit Testing Escaping

Verify filter value handling of special characters using filter objects:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.filter.EqualsFilter;

class LdapFilterEncodingTest {

    @Test
    void encodesSpecialCharactersAsLiteralValue() {
        String supplied = "u1001*)(uid=*)";
        String encoded =
                new EqualsFilter("uid", supplied).encode();

        assertTrue(encoded.contains("\\2a"));
        assertTrue(encoded.contains("\\29"));
        assertTrue(encoded.contains("\\28"));
        assertFalse(encoded.contains(")(uid=*)"));
    }
}
```

This test verifies **filter value encoding**. It does not test base/scope or LDAP permissions.

### 17.2 Integration Testing with an LDAP Test Server

Test data should include distinct entries:

| DN | uid | sn | mail |
|---|---|---|---|
| `uid=u1001,ou=people,...` | u1001 | Nguyen | an@example.org |
| `uid=u1002,ou=people,...` | u1002 | Nguyen | *not present* |
| `uid=u1003,ou=people,...` | u1003 | Tran | tran@example.org |
| `uid=u1004,ou=contractors,ou=people,...` | u1004 | Le | le@example.org |

Test cases:

1. Equality by UID returns only the expected entry.
2. AND between `objectClass` and UID enforces both conditions.
3. Nested OR returns the exact expected set of entries.
4. `isPresent()` excludes entries lacking `mail`.
5. `not().is(...)` is tested with both absent and multi-valued attributes.
6. `ONELEVEL` omits entries in child OUs; `SUBTREE` includes them if schema/scope match.
7. Inputs containing asterisks or parentheses do not broaden filters.
8. Attribute allowlist rejects unsupported fields.
9. Size/time limits and referrals are handled as errors/partials per policy.
10. Mapper does not return sensitive attributes outside the projection.

### 17.3 Testing Semantics Against a Real Server

LDAP servers can differ in schemas, matching rules, indexes, referrals, paging, ACLs, and limits. Mocks help test service logic, but **do not replace integration tests** against your target directory product and version. For Active Directory, switch `objectClass` and login attributes accordingly; do not assume `inetOrgPerson`/`uid` exist if your schema differs.

## 18. Practice Exercise

A test directory has base `dc=example,dc=org`, OU `ou=people`, and `inetOrgPerson` entries. A search API takes three inputs: surname, given name, and whether email is required.

Filter requirement:

**(sn = entered surname OR givenName = entered given name) AND (mail exists) AND (objectClass = inetOrgPerson)**.

Tasks:

1. Write an `LdapQueryBuilder` with base `ou=people` and scope `SUBTREE`.
2. Use a nested `query()` to group the two OR conditions.
3. Use `isPresent()` for `mail`.
4. Use `attributes("uid", "cn", "mail")` to return only necessary data.
5. Set appropriate `countLimit` and `timeLimit`.
6. Run against entries matching both branches, surname-only, given-name-only, and missing `mail`.
7. Test input `*)(uid=*)` to verify escaping.
8. Change base/scope and demonstrate different results when an entry lives in a child OU.
9. Write a mapper to a DTO and verify sensitive attributes are not returned.
10. Record the filter, resulting DN set, timing, and errors if the server truncates results.

**Code hint:**

```java
LdapQuery request = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .countLimit(100)
        .timeLimit(3000)
        .attributes("uid", "cn", "mail")
        .where("objectClass").is("inetOrgPerson")
        .and(query()
                .where("sn").is(surname)
                .or("givenName").is(givenName))
        .and("mail").isPresent();
```

Validate `surname` and `givenName` before calling, and ensure the mapper handles optional attributes safely. Never turn user inputs into raw filter strings.

## 19. Checklist and Summary

Before shipping a query built with `LdapQueryBuilder`:

- [ ] Configured the right **base DN**, understanding its relation to `ContextSource`'s context base.
- [ ] Selected `OBJECT`, `ONELEVEL`, or `SUBTREE` scope as needed.
- [ ] Included required filter criteria and schema-appropriate `objectClass`.
- [ ] Grouped `where`/`and`/`or`/`not` with accurate logical precedence.
- [ ] Used `is`, `isPresent`, `like`, `gte`, and `lte` consistently with attribute matching rules.
- [ ] Distinguished hardcoded `filter(String)` from parameter-encoded `filter(String, Object...)`.
- [ ] Avoided raw user input concatenation and arbitrary attribute names/base DNs from clients.
- [ ] Configured count/time limits and a paging strategy for large results.
- [ ] Projected only necessary attributes via `attributes(...)`.
- [ ] Handled missing, multi-valued, and binary attributes properly in mappers/ODM.
- [ ] Distinguished no-match from ACLs, referrals, partial results, and size/time limits.
- [ ] Added unit tests for escaping and integration tests against an appropriate LDAP directory.

### Official Documentation

- [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html).
- [Spring LDAP API — LdapQueryBuilder](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/query/LdapQueryBuilder.html).
- [Spring LDAP API — ConditionCriteria](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/query/ConditionCriteria.html).
- [Spring LDAP API — ContainerCriteria](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/query/ContainerCriteria.html).
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511).
- [RFC 4515 — LDAP Search Filter String Representation](https://www.rfc-editor.org/rfc/rfc4515).

Spring LDAP documentation may vary by version. Check the Javadoc matching the exact dependency version resolved in your project; API examples in this lesson focus on `LdapQueryBuilder` and `LdapTemplate`.

**Conclusion:** `LdapQueryBuilder` describes LDAP searches clearly by specifying base, scope, filter, limits, and returned attributes. Use criteria builders or filter objects for conditions with dynamic values, constrain attributes/bases/scopes via allowlists, and verify matching rules and schemas on the server. When combined cleanly with `LdapTemplate`, ODM, and integration tests, filters become readable, safer, and verifiable in Spring Data LDAP applications.
