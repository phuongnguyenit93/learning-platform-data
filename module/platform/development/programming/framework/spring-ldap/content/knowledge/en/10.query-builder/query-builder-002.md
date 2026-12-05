# LdapQueryBuilder with base, scope, and attributes

When querying LDAP via Spring LDAP, writing the right filter only solves part of the problem. A query must also know **which entry to start searching from (base)**, **how deep to traverse in the Directory Information Tree (scope)**, and **which attributes to ask the server to return (attributes)**. Getting these three parameters wrong can cause the application to miss entries, search too broadly, return unnecessary data, or slow down the LDAP server.

In the **Query builder** chapter of the **SPRING_LDAP** module, we use `LdapQueryBuilder` to organize search parameters, combine them with `LdapTemplate` or `LdapClient`, and map results. This lesson focuses on `base(...)`, `searchScope(...)`, and `attributes(...)`; filters, result limits, DN escaping, and security are illustrated where needed so that the query works properly.

**After this lesson, you will be able to:**

- Determine the right base DN and express a **relative DN** against `ContextSource.base`.
- Choose the right Spring LDAP `SearchScope` among the three options: `OBJECT`, `ONELEVEL`, and `SUBTREE`.
- Use `attributes(String...)` to request the needed fields, understanding the difference between **filtering entries** and **selecting returned attributes**.
- Write a complete `LdapQuery` using `LdapQueryBuilder.query()` and pass it to `LdapTemplate.search(...)` or `LdapClient`.
- Distinguish between default parameters and explicitly specified parameters; understand why query configuration must be set **before** the filter.
- Verify behavior when the base does not exist, attributes are missing, schema/ACLs impose restrictions, result limits apply, and data spans multiple levels.

## 1. What Parts Make Up an LDAP Query?

Suppose the LDAP server has the following DIT:

```text
dc=example,dc=org
├── ou=People
│   ├── uid=an
│   ├── uid=binh
│   └── ou=Engineering
│       ├── uid=chi
│       └── uid=dung
└── ou=Groups
    └── cn=Engineering
```

Each line in the diagram shows only the **RDN**; Chi's full DN is:

```text
uid=chi,ou=Engineering,ou=People,dc=example,dc=org
```

Business requirement: "Find users under the People branch, including child OUs; retrieve only user ID and display name."

The query can be broken down into:

| Component | Value | Effect |
| --- | --- | --- |
| Base DN | `ou=People,dc=example,dc=org` | Starts at the People branch |
| Search scope | `SUBTREE` | Evaluates the base itself and all descendant entries |
| Filter | `(objectClass=inetOrgPerson)` | Selects only user entries |
| Attributes | `uid`, `cn` | Returns only the fields the application needs |
| Count/time limits | Depends on use case | Caps entry count and search duration |

Compare with Spring LDAP code:

```java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

LdapQuery peopleQuery = query()
    .base("ou=People")
    .searchScope(SearchScope.SUBTREE)
    .attributes("uid", "cn")
    .where("objectClass").is("inetOrgPerson");
```

The snippet assumes `ContextSource` has `base = dc=example,dc=org`, so `.base("ou=People")` is the **relative** DN portion. Notice the order: search parameters (`base`, `scope`, `attributes`) are configured **before** `where(...)`.

`LdapQuery` holds information about where to search, how deep to go, which attributes to fetch, and what filter to apply. That object is passed into an execution API, such as `ldapTemplate.search(peopleQuery, mapper)`. **Creating an `LdapQuery` does not send a query to the server yet.**

## 2. Structure of `LdapQueryBuilder`

Spring LDAP provides:

```java
org.springframework.ldap.query.LdapQueryBuilder
org.springframework.ldap.query.LdapQuery
org.springframework.ldap.query.SearchScope
```

Key configuration methods:

| API | Meaning |
| --- | --- |
| `LdapQueryBuilder.query()` | Starts building a query |
| `base(String dn)` | Sets search base from a DN string |
| `base(Name dn)` | Sets search base from a `javax.naming.Name` object |
| `searchScope(SearchScope scope)` | Sets search depth |
| `attributes(String... names)` | Requests names of attributes to return |
| `countLimit(int count)` | Client-requested limit on entry count |
| `timeLimit(int time)` | Time limit per JNDI/Spring LDAP API |
| `where(String attribute)` | Starts a filter condition |
| `filter(...)` | Supplies a filter from a string, parameterized pattern, or `Filter` object |

A complete query:

```java
LdapQuery query = LdapQueryBuilder.query()
    .base("ou=People")
    .searchScope(SearchScope.ONELEVEL)
    .attributes("uid", "cn", "mail")
    .countLimit(100)
    .timeLimit(3000)
    .where("objectClass").is("inetOrgPerson");
```

Here `countLimit(100)` sets a threshold of 100 **entries**, and `timeLimit(3000)` corresponds to 3,000 **milliseconds** in the JNDI API; final limits are still subject to server policy. This is not a pagination mechanism.

### 2.1. Ordering Rule: Configuration First, Filter Afterward

Per the `LdapQueryBuilder` contract, query construction follows this order:

```text
LdapQueryBuilder.query()
      |
      +--> base / searchScope / attributes / countLimit / timeLimit
      |
      +--> where(...) / filter(...) 
      |
      +--> subsequent filter operators or conditions
      |
      +--> LdapQuery used for search
```

Once `where(...)` has been called to start the filter, the builder **does not allow reconfiguring base parameters** such as `base`. Therefore, decide the scope and attributes to read first before adding the filter.

Two main ways to specify a filter:

```java
// Approach 1: Criteria with escaping for assertion values.
LdapQuery byUid = query()
    .base("ou=People")
    .attributes("uid", "cn")
    .where("uid").is(userInput);

// Approach 2: Fixed filter, use only when content is controlled.
LdapQuery allPeople = query()
    .base("ou=People")
    .attributes("uid", "cn")
    .filter("(objectClass=inetOrgPerson)");
```

Do not mix `.filter(...)` with `.where(...)` on the same query; Spring LDAP treats them as two alternative ways to declare a filter. In particular, the `filter(String hardcodedFilter)` overload **does not automatically escape** input data. When receiving user input, prefer `where(...).is(...)` or a filter overload with parameter binding.

### 2.2. Defaults You Need to Understand

If `base(...)` is not called, the query builder defaults to an **empty relative DN**, corresponding to the base already configured on `ContextSource`. When `searchScope`, `attributes`, `timeLimit`, and `countLimit` are omitted, their values may be left **unspecified** so `LdapTemplate` applies its own defaults.

Practical notes:

- Omitting `base` **does not mean the search starts at the Root DSE**. If `ContextSource.base` is `dc=example,dc=org`, the starting point is usually that suffix.
- Omitting `attributes` usually causes the query to fetch the default list of user attributes; operational attributes normally **do not appear automatically**.
- Omitting `searchScope` may apply the template's default (usually subtree); code requiring deterministic behavior should declare it explicitly.
- Query builder requires **a filter**. If you want to match all entries using presence, you can use `.where("objectClass").isPresent()` in an appropriate data region.

## 3. `base(...)`: Where to Start Searching?

LDAP has a tree structure. `base` specifies the **starting entry** from which the search determines its scope.

Suppose:

```java
contextSource.setBase("dc=example,dc=org");
```

Then:

| `LdapQueryBuilder.base(...)` | Targeted Full Base DN |
| --- | --- |
| `base("")` | `dc=example,dc=org` |
| `base("ou=People")` | `ou=People,dc=example,dc=org` |
| `base("ou=Engineering,ou=People")` | `ou=Engineering,ou=People,dc=example,dc=org` |
| `base("ou=Groups")` | `ou=Groups,dc=example,dc=org` |

### 3.1. Relative DNs and Duplicate Suffix Errors

Typical mistake:

```java
// ContextSource.base is already "dc=example,dc=org".
LdapQuery wrong = query()
    .base("ou=People,dc=example,dc=org")
    .where("objectClass").is("inetOrgPerson");
```

In a ContextSource configuration that already has a base, this usage **can cause the suffix to be appended twice** (forming an invalid path) and fail with a not-found error. Use:

```java
LdapQuery correct = query()
    .base("ou=People")
    .where("objectClass").is("inetOrgPerson");
```

If `ContextSource` does not set a base, the search base will need to include whatever DN portion the server expects, depending on the connection architecture. **Do not mix relative DNs and full DNs without knowing the configuration rules.**

### 3.2. Use `base(Name)` When Values Come from Input

`base(String)` is suitable for fixed, already valid DNs. If part of a DN is constructed from input data, use `LdapNameBuilder` to escape RDN values properly:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name departmentBase = LdapNameBuilder.newInstance()
    .add("ou", "People")
    .add("ou", departmentOu)
    .build();

LdapQuery departmentQuery = query()
    .base(departmentBase)
    .searchScope(SearchScope.SUBTREE)
    .attributes("uid", "cn")
    .where("objectClass").is("inetOrgPerson");
```

With `departmentOu = "Engineering"`, the relative base is `ou=Engineering,ou=People`. If the value contains commas, plus signs, or other special characters, the builder encodes them as **RDN values**.

However, escaping **does not replace business validation**. If users should only be searched within certain OUs, the application must still verify that `departmentOu` is in the allowlist and that the bind account has appropriate permissions. Do not accept an arbitrary DN from a request to broaden searches beyond the intended scope.

### 3.3. Must the Search Base Exist?

In a standard LDAP search, the search base is an **actual entry**. If the base does not exist, the server may return `noSuchObject`; Spring LDAP usually translates the related error into `NameNotFoundException`, unless the template is configured to ignore that error in certain operations.

Do not confuse:

- **Base exists, filter does not match** → a successful search may return an empty list.
- **Base does not exist** → the search may fail with a DN/search base error.
- **Base or entry hidden by ACLs** → results may depend on the bind identity's permissions.

Do not use an empty list to conclude with certainty that "the user does not exist" when search errors or ACLs have not been checked.

## 4. `searchScope(...)`: How Deep to Search?

Spring LDAP defines the enum:

```java
org.springframework.ldap.query.SearchScope
```

The values documented in its JavaDoc are **`OBJECT`, `ONELEVEL`, and `SUBTREE`**.

| Spring LDAP Scope | Corresponding LDAP Scope | Entries Evaluated from Base |
| --- | --- | --- |
| `SearchScope.OBJECT` | baseObject | **Only the base entry itself** |
| `SearchScope.ONELEVEL` | singleLevel | **Only direct children**, excluding the base |
| `SearchScope.SUBTREE` | wholeSubtree | **Base and all descendant levels** |

**Do not use `SearchScope.BASE` in Java examples:** Spring LDAP's enum constant is **`OBJECT`**, even though at the LDAP protocol level and in some tools it is commonly referred to as "base search".

### 4.1. Comparison on a Concrete DIT

Consider again:

```text
ou=People,dc=example,dc=org           <-- base
├── uid=an
├── uid=binh
└── ou=Engineering
    ├── uid=chi
    └── uid=dung
```

Assume all `uid` entries are `inetOrgPerson`, while `ou=People` and `ou=Engineering` are `organizationalUnit`.

With base `ou=People`:

| Scope | Entries **evaluated** | With filter `(objectClass=inetOrgPerson)` |
| --- | --- | --- |
| `OBJECT` | Only `ou=People` | Returns no users because base is an OU |
| `ONELEVEL` | `uid=an`, `uid=binh`, `ou=Engineering` | Returns **An, Binh** |
| `SUBTREE` | `ou=People` and all child/descendant entries | Returns **An, Binh, Chi, Dung** |

Key distinction: **scope determines the set of entries evaluated**, while **filter determines which entries within that scope match**. Do not assume every entry in scope will be returned.

### 4.2. `OBJECT` Example

When you only want to read attributes of the People OU itself (without retrieving users beneath the branch), you can use:

```java
LdapQuery peopleOu = query()
    .base("ou=People")
    .searchScope(SearchScope.OBJECT)
    .attributes("ou", "description")
    .where("objectClass").is("organizationalUnit");
```

When you already know the exact DN of an entry to read, `LdapTemplate.lookup(...)` is usually the simpler option. `OBJECT` is useful if you still want to use search/filter syntax on the base entry itself.

### 4.3. `ONELEVEL` Example

List users placed directly under People, excluding users in the Engineering OU:

```java
LdapQuery directPeople = query()
    .base("ou=People")
    .searchScope(SearchScope.ONELEVEL)
    .attributes("uid", "cn")
    .where("objectClass").is("inetOrgPerson");
```

This is the right choice when an application wants the list of **direct children of an LDAP container**, rather than all descendants.

### 4.4. `SUBTREE` Example

Search including users under child OUs:

```java
LdapQuery allPeople = query()
    .base("ou=People")
    .searchScope(SearchScope.SUBTREE)
    .attributes("uid", "cn")
    .where("objectClass").is("inetOrgPerson");
```

`SUBTREE` fits nested OU structures well, but when the DIT is very large, you must consider indexes, sufficiently selective filters, result count limits, and pagination. Do not use the entire suffix `dc=example,dc=org` for every query if the business logic only needs a smaller branch.

## 5. `attributes(...)`: Selecting Which Attributes Are Returned

`LdapQueryBuilder.attributes(String... attributesToReturn)` declares the **attribute selection list** in an LDAP SearchRequest.

Example:

```java
LdapQuery q = query()
    .base("ou=People")
    .searchScope(SearchScope.SUBTREE)
    .attributes("uid", "cn", "mail")
    .where("departmentNumber").is("ENG");
```

The server uses the filter `(departmentNumber=ENG)` to identify matching entries, while the client only requests `uid`, `cn`, and `mail` values in the returned entries.

**An attribute used for filtering does not have to appear in the list of returned attributes.** In the example above, `departmentNumber` can be used by the server during filtering without appearing in the `Attributes` received by the mapper.

### 5.1. Attribute Selection Does Not Alter the Filter

| Component | Question It Answers |
| --- | --- |
| `.where("departmentNumber").is("ENG")` | Which entries match the condition? |
| `.attributes("uid", "cn", "mail")` | For matching entries, which fields does the client want to read? |
| `.base("ou=People")` | Where to start searching? |
| `.searchScope(SearchScope.SUBTREE)` | How deep to inspect? |

A common misconception is that `.attributes("mail")` filters out entries **without mail**. That is false: it only requests returning `mail` if present and readable. If you want to select entries that have mail, add a presence condition:

```java
LdapQuery withMail = query()
    .base("ou=People")
    .searchScope(SearchScope.SUBTREE)
    .attributes("uid", "mail")
    .where("objectClass").is("inetOrgPerson")
    .and("mail").isPresent();
```

When the server denies read permission for `mail`, the entry may still match the filter per server policy, but the client will not receive the `mail` value. Do not assume an attribute value will always appear in results just because its name was listed.

### 5.2. Defaults and Operational Attributes

LDAP distinguishes **user/application attributes** from system-maintained **operational attributes**, such as `modifyTimestamp` or `creatorsName`.

According to the LDAP protocol and RFC 3673 attribute selection:

| Selection | Meaning |
| --- | --- |
| No `attributes` list set | Typically requests default user attributes |
| `attributes("uid", "cn")` | Requests only these fields |
| `attributes("*")` | Requests all user/application attributes |
| `attributes("+")` | Requests operational attributes if the server supports the `+` selector and ACLs allow it |
| `attributes("*", "+")` | Requests both attribute groups, subject to server/ACL limits |
| `attributes("cn", "modifyTimestamp")` | Explicitly requests one user attribute and one operational attribute |
| `attributes("1.1")` | Standard selector meaning request no attributes (when used alone) |

In practice, **explicitly requesting the exact field names needed** is usually easier to control than asking for all `*` and `+`. Directory data can be sensitive, large, or contain multi-valued attributes.

### 5.3. DN Is Not a Regular Attribute

The DN identifies the entry returned in a `SearchResultEntry`; it does not necessarily appear inside the `Attributes` list like `uid` or `mail`. Therefore:

- Do not expect `attrs.get("dn")` to automatically return the entry's DN.
- If you need the result's DN, use an appropriate context/result mapping API, such as `ContextMapper` or `DirContextAdapter` per the contract of your Spring LDAP version.
- Some servers expose an operational attribute such as `entryDN`, but that is **not** the only portable way to obtain an entry's name.

`AttributesMapper` is mainly useful when you only need attribute values; `ContextMapper` is appropriate when you also need context/DN information.

### 5.4. Multi-Valued Attributes and Mappers

An entry can have multiple `mail` or `member` values. Even though `attributes("mail")` requests only **one attribute type**, the server may return **multiple values** for that type. Do not call `attrs.get("mail").get()` and assume you have retrieved every email. Iterate over the value set using the `Attribute` API.

The returned order of multi-valued attributes should also not be treated as a business ordering unless a specific mechanism is confirmed by system documentation.

## 6. Complete Example with `LdapTemplate`

Suppose the application has `ContextSource.base = dc=example,dc=org` and uses a Spring-configured `LdapTemplate`. Task: retrieve users in department `ENG` across the entire People branch, returning `uid`, `cn`, and any emails; no need to load other attributes.

Java 17+ example using a `record` as a DTO:

```java
import java.util.ArrayList;
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class PeopleRepository {

    public record PersonRow(
        String uid, String commonName, List<String> emails) {}

    private final LdapTemplate ldapTemplate;

    public PeopleRepository(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonRow> findByDepartment(String departmentCode) {
        LdapQuery ldapQuery = query()
            .base("ou=People")
            .searchScope(SearchScope.SUBTREE)
            .attributes("uid", "cn", "mail")
            .countLimit(100)
            .timeLimit(3000)
            .where("objectClass").is("inetOrgPerson")
            .and("departmentNumber").is(departmentCode);

        return ldapTemplate.search(
            ldapQuery,
            (AttributesMapper<PersonRow>) attrs ->
                new PersonRow(
                    first(attrs, "uid"),
                    first(attrs, "cn"),
                    values(attrs, "mail")
                )
        );
    }

    private static String first(Attributes attrs, String name)
            throws NamingException {
        Attribute a = attrs.get(name);
        return a == null || a.size() == 0
            ? null : String.valueOf(a.get(0));
    }

    private static List<String> values(Attributes attrs, String name)
            throws NamingException {
        Attribute a = attrs.get(name);
        List<String> result = new ArrayList<>();
        if (a == null) {
            return result;
        }
        for (int i = 0; i < a.size(); i++) {
            result.add(String.valueOf(a.get(i)));
        }
        return result;
    }
}
```

Line-by-line explanation:

1. `base("ou=People")`: restricts where to search relative to `ContextSource.base`.
2. `SearchScope.SUBTREE`: searches all child OUs under People.
3. `attributes("uid","cn","mail")`: the mapper requests only the fields needed to construct `PersonRow`.
4. `countLimit(100)` and `timeLimit(3000)`: bounds the entry count and search duration (corresponding to milliseconds at the JNDI layer).
5. The two filter conditions select entries with `objectClass=inetOrgPerson` and the matching `departmentNumber`.
6. `first(...)` handles an expected single-valued attribute that **may be absent** due to data/ACL; `values(...)` iterates through all `mail` values.
7. When valid results exist, `ldapTemplate.search(...)` returns a `List<PersonRow>`. A search matching no entries usually returns an empty list; base errors, timeouts, or limits may throw an exception.

**Note:** Some fields that should be required by the schema can still be hidden by ACLs when the client reads. In production code, define a policy for missing `uid` or `cn` (e.g., skip entry, raise data error, or display a fallback field). Do not assume `null` automatically means LDAP lacks the entry.

### 6.1. Why Does the Code Use `AttributesMapper`?

`AttributesMapper<T>` converts the returned `javax.naming.directory.Attributes` into a Java object. It fits well when target data consists of attribute values and does not need the entry's full context/DN.

If you need the DN, specialized mapping control, or operations on `DirContextAdapter`, `ContextMapper` or ODM tools are more suitable. Regardless of the mapper used, `base` and `scope` remain the criteria that **define where to search**, while `attributes` decides the requested data.

## 7. Equivalent Example with `LdapClient`

`LdapClient` also accepts `LdapQuery` to perform searches. With a configured `ldapClient`, you can write:

```java
import java.util.List;
import javax.naming.directory.Attributes;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

// ldapClient is initialized and injected via application configuration.
LdapQuery q = query()
    .base("ou=People")
    .searchScope(SearchScope.ONELEVEL)
    .attributes("uid", "cn")
    .where("objectClass").is("inetOrgPerson");

List<String> directNames = ldapClient.search()
    .query(q)
    .map((Attributes attributes) -> {
        var cn = attributes.get("cn");
        return cn == null ? null : String.valueOf(cn.get());
    })
    .list();
```

The idea is still the **same `LdapQuery`**, though the execution API and mapper signatures may vary by library version. If the code snippet has a mapper taking `Attributes` that can throw `NamingException`, ensure the lambda type matches the `map(...)` overload used in your project. `LdapTemplate` in Section 6 is a complete, self-contained example for hands-on practice.

There is no need to change how `base`/`scope`/`attributes` are constructed just because you switch from `LdapTemplate` to `LdapClient`.

## 8. Limiting Result Count and Search Time

Although the main focus is the three parameters, `LdapQueryBuilder` also provides:

```java
.countLimit(100)
.timeLimit(3000)
```

| Parameter | Unit | Meaning |
| --- | --- | --- |
| `countLimit(100)` | Entries | Maximum number of entries requested in one search |
| `timeLimit(3000)` | Milliseconds via JNDI | Requested search time limit |
| `0` | Parameter-dependent | Applies no specific client limit; the server still enforces its own quota |

**A count limit is not pagination.** If a filter matches 10,000 entries while the limit is 100, you must not assume the 100 received entries represent the entire dataset. When the LDAP server returns `sizeLimitExceeded` or `timeLimitExceeded`, Spring LDAP may throw an exception; partial entries sent before the error do not make the search a complete success.

To iterate through a large dataset across multiple pages, you need a mechanism such as the **Simple Paged Results Control** (RFC 2696) if supported by the server, and you must properly manage pagination cookies/state. Do not raise `SUBTREE`, `countLimit`, and `timeLimit` unchecked as a substitute for optimizing filters or indexes.

## 9. Three Common Mistakes When Using `base`, `scope`, and `attributes`

### 9.1. Passing the Suffix Even Though `ContextSource.base` Is Already Configured

```java
// Wrong when ContextSource.base = dc=example,dc=org.
query().base("ou=People,dc=example,dc=org")
       .where("objectClass").is("inetOrgPerson");

// Correct with relative base design:
query().base("ou=People")
       .where("objectClass").is("inetOrgPerson");
```

Check the DN defined by `ContextSource` before debugging the filter. A valid filter cannot fix a wrong search base.

### 9.2. Choosing `ONELEVEL` and Expecting Users Under Nested OUs

```java
query().base("ou=People")
       .searchScope(SearchScope.ONELEVEL)
       .where("objectClass").is("inetOrgPerson");
```

The query above does not examine `uid=chi,ou=Engineering,ou=People,...` because Chi is at the **grandchild level** of People. Switch to `SearchScope.SUBTREE` if the business logic needs all users beneath child OUs, or use base `ou=Engineering,ou=People` for a narrower search.

### 9.3. Requesting Only `cn` While the Mapper Reads `mail`

```java
LdapQuery q = query()
    .base("ou=People")
    .attributes("cn")
    .where("objectClass").is("inetOrgPerson");
```

If the mapper calls `attrs.get("mail").get()`, `attrs.get("mail")` can return `null` because `mail` **was not requested**. This commonly causes a `NullPointerException` in code, unlike a server error where no entry was found.

Make sure **every field the mapper needs to read is included in `attributes(...)`**, or adjust the mapper to handle missing fields per design policy. If the entry lacks that attribute or ACLs deny reading it, adding it to the projection still might not yield a value.

## 10. Filters and Protection Against LDAP Injection

A filter built from input must use an API that supports assertion value escaping instead of string concatenation:

```java
// Unsafe when uid comes from an external request:
String unsafe = "(uid=" + uid + ")";

// Safer: builder escapes the value for an LDAP filter.
LdapQuery safe = query()
    .base("ou=People")
    .searchScope(SearchScope.SUBTREE)
    .attributes("uid", "cn")
    .where("uid").is(uid);
```

Per RFC 4515, characters such as `*`, `(`, `)`, backslash, and NUL carry special meaning in filters. `.where("uid").is(uid)` expresses equality with a **data value** and escapes in the filter context. If you want a wildcard **substring** match, that is a different query intent (e.g., `.where("cn").like("An*")` when using an intentional pattern).

**DN escaping (RFC 4514) and filter escaping (RFC 4515) are two different operations.** Use `LdapNameBuilder` to construct a base from RDN values; use the query builder to pass data into filters.

Do not accept arbitrary attribute names from users and pass them directly into `where(attribute)` or `attributes(attribute)` if the business logic only permits certain fields. Use an allowlist of attribute names approved by the schema/application to prevent unintended queries.

## 11. Access Control, TLS, and Performance

When querying a real LDAP directory, consider both query scope and operational policies:

- **TLS:** Use LDAPS or StartTLS with certificate verification for binds and sensitive data.
- **Least privilege:** The bind account needs read access only to the relevant branches/attributes.
- **Narrow base:** Prefer `ou=Engineering,ou=People` if only Engineering is needed, instead of searching the entire suffix.
- **Right-sized scope:** `OBJECT` for a single entry, `ONELEVEL` for direct children, `SUBTREE` for an entire subtree.
- **Narrow projection:** Fetch only `uid`, `cn` for lists; load `mail`/`member` only when the use case needs them.
- **Selective filter:** Account for server indexes and schema matching rules.
- **Controlled limits:** Set appropriate count/time limits; paginate if scanning many entries is genuinely required.
- **Handle missing attributes:** Never assume permission to read every requested field.

In particular, an LDAP group can hold thousands of DNs in `member`. Requesting all attributes of a group can return a huge payload even when the scope is `OBJECT` and there is only a single entry. Thus, limiting entry count **does not replace** choosing the right projection.

## 12. Meaningful Testing for Query Builder

You can test **query configuration** without an LDAP server, then use integration tests to verify results against a real DIT.

### 12.1. Verifying `LdapQuery` Configuration

Java example (placed in a test using JUnit or an equivalent assertion tool):

```java
LdapQuery q = query()
    .base("ou=People")
    .searchScope(SearchScope.ONELEVEL)
    .attributes("uid", "cn")
    .where("objectClass").is("inetOrgPerson");

assertEquals("ou=People", q.base().toString());
assertEquals(SearchScope.ONELEVEL, q.searchScope());
assertArrayEquals(new String[] {"uid", "cn"}, q.attributes());
```

These assertions show that the builder preserved **base, scope, and projection** as intended. They do not verify actual LDAP data or access permissions.

### 12.2. Integration Testing Against the Example Tree

Suppose the fixture contains An and Binh under People, and Chi and Dung under Engineering.

| Scenario | Query | Expectation |
| --- | --- | --- |
| Read People OU | `base("ou=People")`, `OBJECT`, OU filter | Only the People OU entry if it matches |
| List direct users | `base("ou=People")`, `ONELEVEL`, person filter | An and Binh |
| List all branch users | `base("ou=People")`, `SUBTREE`, person filter | An, Binh, Chi, and Dung |
| Read only name | `attributes("cn")` | Mapper receives readable `cn`, does not automatically receive `mail` |
| Filter by department | Filter `departmentNumber=ENG` with projection `uid,cn` only | Entry matches without requiring `departmentNumber` to be returned |
| Non-existent base | `base("ou=Unknown")` | Handle `noSuchObject`/`NameNotFoundException` error per server |
| No matching entries | Base exists, filter `(uid=not-exists)` | Search succeeds with an empty list |
| Request only operational attribute | `attributes("modifyTimestamp")` | Returned if server has it and ACL permits |
| Limit exceeded | `countLimit(1)` on multiple matches | Verify error / incomplete-result handling path |

When using an embedded LDAP server for tests, note that it may not accurately reproduce production ACLs, limits, schema, or operational attributes. To validate pagination, performance, TLS, and permissions, test in an environment closely matching real deployment.

### 12.3. Cross-Checking with `ldapsearch`

With the same base and scope configuration:

```bash
ldapsearch -LLL -x -H "ldaps://ldap.example.org:636" \
  -D "cn=app-reader,ou=ServiceAccounts,dc=example,dc=org" -W \
  -b "ou=People,dc=example,dc=org" \
  -s one "(objectClass=inetOrgPerson)" \
  uid cn
```

In this command:

- `-b` is the **full base DN** in the CLI tool.
- `-s one` corresponds to `SearchScope.ONELEVEL`.
- `uid cn` at the end is the returned attribute list corresponding to `.attributes("uid", "cn")`.
- `(objectClass=inetOrgPerson)` is the filter.
- `-W` prompts for the password interactively, avoiding placing the password on the command line.

When comparing CLI with Spring LDAP, remember that the CLI does not automatically apply the application's `ContextSource.base`; therefore, the CLI base in the example needs the **full DN**.

## 13. Practice Exercises

Assume `ContextSource.base = dc=example,dc=org` and the data tree:

```text
dc=example,dc=org
├── ou=People
│   ├── uid=an
│   ├── uid=binh
│   └── ou=Engineering
│       └── uid=chi
└── ou=Groups
    └── cn=Engineering
```

User entries have `objectClass=inetOrgPerson`; OUs have `objectClass=organizationalUnit`. Assume the bind account has read permission for the requested attributes.

**Exercise 1.** To find all users in People, including Chi under Engineering, which `base` and `scope` are appropriate?

**Exercise 2.** To list **only users placed directly** under People, which scope should be used? Does Chi's entry appear?

**Exercise 3.** To read just the `ou` attribute of the `ou=People` entry via search, should you use `OBJECT`, `ONELEVEL`, or `SUBTREE`?

**Exercise 4.** In a query with filter `(departmentNumber=ENG)` and `.attributes("uid","cn")`, can the server use `departmentNumber` for filtering? Is the mapper guaranteed to receive the `departmentNumber` value?

**Exercise 5.** `ContextSource.base` is already `dc=example,dc=org`. Why can `.base("ou=People,dc=example,dc=org")` be wrong?

**Exercise 6.** Does `.attributes("mail")` mean only return users who have an email? How do you instruct the server to **filter for entries that have mail**?

**Exercise 7.** With input `uid = "a*(b)"`, why is `.where("uid").is(uid)` needed instead of concatenating the filter string?

**Exercise 8.** Is `SearchScope.BASE` a Spring LDAP enum constant? If you need to search the base entry itself, what is the correct name?

**Exercise 9.** What needs to be fixed in the following code?

```java
LdapQuery q = query()
    .base("ou=People")
    .searchScope(SearchScope.SUBTREE)
    .attributes("uid")
    .where("objectClass").is("inetOrgPerson");

// Mapper:
String email = attrs.get("mail").get().toString();
```

**Exercise 10.** A query returns 100 entries and throws `SizeLimitExceededException`. Should those 100 observed entries be treated as the complete dataset and terminate the sync workflow?

### Suggested Answers

1. `base("ou=People")` and `SearchScope.SUBTREE`.
2. `SearchScope.ONELEVEL`; Chi does **not** appear because Chi is at the grandchild level.
3. `SearchScope.OBJECT`, combined with an appropriate filter such as `(objectClass=organizationalUnit)` and `attributes("ou")`.
4. **Yes**. Filtering operates independently of projection; the mapper is **not** guaranteed to receive `departmentNumber` because that field was not requested.
5. The `dc=example,dc=org` suffix may get appended twice in operations using the ContextSource base. Pass the relative DN `ou=People`.
6. **No**. It only selects the returned attribute; to filter for entries that have `mail`, add `where("mail").isPresent()` or an equivalent `and` condition.
7. `(`, `)`, and `*` have filter syntax meaning. `where(...).is(...)` performs escaping for data values, helping prevent LDAP injection.
8. **No**. The correct constant in the Spring LDAP enum is `SearchScope.OBJECT`.
9. The mapper reads `mail` even though the query only requested `uid`. Add `mail` to `attributes` if required by business logic and still handle the case where the attribute is absent.
10. **No**. The search did not finish completely; you need to handle limits or use pagination/query splitting and verify completion status.

## 14. Key Takeaways

- `LdapQueryBuilder.query()` builds LDAP queries in a fluent style. **Configure `base`, `searchScope`, and `attributes` before starting the filter**.
- **`base`** is the starting entry for the search; in Spring LDAP it is typically a **DN relative to `ContextSource.base`**.
- **`SearchScope.OBJECT`** checks the base itself, **`ONELEVEL`** checks direct children, and **`SUBTREE`** checks the base and all descendants.
- **`attributes(...)`** only specifies fields requested in the return payload; it is **not a filter**. Attributes used for filtering do not have to be in the projection.
- When accepting names/values from input, use `LdapNameBuilder` for DNs and builder criteria for filters, avoiding string concatenation.
- Request only needed attributes, keep base/scope narrow, enforce count/time limits, paginate when appropriate, and handle ACLs/missing fields explicitly.
- Both `LdapTemplate` and `LdapClient` can execute `LdapQuery`; how `base`, `scope`, and projection are chosen remains the same.

### References

- [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html): parameters, builder ordering, filters, and API usage examples.
- [Spring LDAP — LdapQueryBuilder API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/query/LdapQueryBuilder.html): `base`, `searchScope`, `attributes`, `countLimit`, and `timeLimit`.
- [Spring LDAP — SearchScope API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/query/SearchScope.html): the three values `OBJECT`, `ONELEVEL`, `SUBTREE`.
- [Spring LDAP — LdapQuery API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/query/LdapQuery.html): default properties and query data types.
- [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): `ContextSource`, base DN, and connection configuration.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html): SearchRequest, search scopes, and attribute selection.
- [RFC 3673 — LDAP: All Operational Attributes](https://www.rfc-editor.org/rfc/rfc3673.html): the `+` selector.
- [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html): DN syntax.
- [RFC 4515 — String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html): filter syntax and escaping.
