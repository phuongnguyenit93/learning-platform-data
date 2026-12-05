# where, and, or, and Condition Grouping in Spring LDAP Query Builder

When searching LDAP, applications often need to combine multiple criteria: "is a user account **and** belongs to Engineering **or** QA, **and** must have an email". Building a filter string by concatenating user-supplied parts makes it very easy to misplace parentheses, change AND/OR semantics, or introduce an **LDAP filter injection** vulnerability.

In Spring LDAP, `LdapQueryBuilder` (`org.springframework.ldap.query` package) provides a fluent API to construct an `LdapQuery` containing **search base, scope, returned attributes, limits, and filter**. Methods such as `where(...)`, `and(...)`, `or(...)`, and **nested criteria** help express logic accurately without manually assembling filter strings. This lesson belongs to the **Query builder** chapter of the **Spring LDAP** module, focusing on how to combine conditions and avoid practical API pitfalls.

After this lesson, you will be able to:

- Write a single LDAP filter using `where("attribute").is(value)`.
- Combine sibling conditions at the same level using `and("attribute")` or `or("attribute")`.
- Build `A AND (B OR C)` and `A OR (B AND C)` groups using `and(ContainerCriteria)` / `or(ContainerCriteria)`.
- Understand why **chaining AND and OR at the same level is not allowed** in the fluent API.
- Build `not()` and `isPresent()` conditions and know when to use dedicated `Filter` classes.
- Prevent injection, configure search base/scope, read results via `LdapTemplate` or `LdapClient`, and test filters.

## 1. Sample Data and LDAP Filter Semantics

Suppose an LDAP directory has base `dc=example,dc=org` and contains the following entries, all directly under `ou=people`:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
ou: Engineering
mail: lan@example.org

dn: uid=minh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: minh
cn: Minh Tran
sn: Tran
ou: QA
mail: minh@example.org

dn: uid=guest,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: guest
cn: Guest Account
sn: Account
ou: Engineering

dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Le
sn: Le
ou: QA

dn: uid=bao,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: bao
cn: Bao Pham
sn: Pham
ou: Sales
mail: bao@example.org
```

LDAP filters use **prefix** syntax, with each group wrapped in parentheses:

```ldap
(uid=lan)
```

```ldap
(&(objectClass=inetOrgPerson)(mail=*))
```

```ldap
(|(ou=Engineering)(ou=QA))
```

| Expression | Meaning |
| --- | --- |
| `(uid=lan)` | Attribute `uid` matches value `lan` per the schema's matching rule |
| `(mail=*)` | Has at least one `mail` value (presence filter) |
| **AND**: `&` | All child conditions must match |
| **OR** | At least one child condition must match |
| **NOT**: `!` | Negates the result of a child filter |

LDAP syntax does **not** use `uid=lan && mail!=null` or `uid=lan OR uid=minh`. Parenthesis ordering determines logic, so the builder must represent the **exact condition tree** required by the business rules.

## 2. Initializing a Query and Using `where(...)`

Common imports:

```java
import org.springframework.ldap.query.LdapQuery;
import static org.springframework.ldap.query.LdapQueryBuilder.query;
```

An equality condition:

```java
LdapQuery byUid = query()
    .base("ou=people")
    .where("uid").is("lan");
```

The resulting filter logic is:

```ldap
(uid=lan)
```

`where("uid")` selects the **attribute name**; `is("lan")` selects the **value** to match for equality. `is(value)` creates an equality filter per LDAP rules, not Java's `String.equals` comparison. The attribute's matching rule on the LDAP server decides how matching behaves (for example, whether it is case-sensitive).

Notes:

- `query()` creates an `LdapQueryBuilder`.
- `base("ou=people")` specifies the **search base**, not the DN of a single entry to look up.
- If `ContextSource.base = "dc=example,dc=org"`, the relative search base `ou=people` corresponds to `ou=people,dc=example,dc=org` on the server.
- `where(...)` begins filter declaration; settings like `base(...)`, `searchScope(...)`, and `attributes(...)` should be placed **before** `where(...)`.

Do not pass user-supplied values into the **attribute name** without validation. The builder escapes the matching **value**, but the application must still decide which fields are allowed to be queried.

## 3. AND: Using `and("attribute")`

Requirement: "Entry is an `inetOrgPerson` **and** has UID equal to `lan`".

```java
LdapQuery lanPerson = query()
    .base("ou=people")
    .where("objectClass").is("inetOrgPerson")
    .and("uid").is("lan");
```

Equivalent filter:

```ldap
(&(objectClass=inetOrgPerson)(uid=lan))
```

When adding multiple AND conditions at the same level:

```java
LdapQuery withEmail = query()
    .base("ou=people")
    .where("objectClass").is("inetOrgPerson")
    .and("ou").is("Engineering")
    .and("mail").isPresent();
```

Filter:

```ldap
(&(objectClass=inetOrgPerson)(ou=Engineering)(mail=*))
```

On the sample data, the second query matches Lan; `guest` is in Engineering but **lacks `mail`**, so it does not match. `isPresent()` checks for attribute presence; it differs from checking for a specific email value.

An AND group can contain many conditions, all of which must follow valid LDAP structure. `and("mail")` returns `ConditionCriteria` to continue with `is(...)`, `isPresent()`, `like(...)`, or other API-supported comparisons.

## 4. OR: Using `or("attribute")`

Requirement: "UID is Lan **or** Minh":

```java
LdapQuery eitherUser = query()
    .base("ou=people")
    .where("uid").is("lan")
    .or("uid").is("minh");
```

Equivalent filter:

```ldap
(|(uid=lan)(uid=minh))
```

If you want to find people belonging to either of two departments:

```java
LdapQuery eitherDepartment = query()
    .base("ou=people")
    .where("ou").is("Engineering")
    .or("ou").is("QA");
```

Equivalent filter:

```ldap
(|(ou=Engineering)(ou=QA))
```

With the sample data, Lan, Minh, guest, and An match; Bao in Sales does not match. OR means **at least one condition is true**, not "exclusively one of the two". If an attribute has multiple values and an entry matches multiple branches, the entry still appears as **one** entry in the search results, not duplicated just because it matched multiple conditions.

## 5. Important: Do Not Mix `and("...")` and `or("...")` at the Same Level

The following example looks like plausible fluent Java, but it is **not a supported way to write it**:

```java
// Wrong: called and(String) on the same container, then called or(String).
LdapQuery invalid = query()
    .where("objectClass").is("inetOrgPerson")
    .and("ou").is("Engineering")
    .or("ou").is("QA");
```

In the Spring LDAP API, `ContainerCriteria.or(String)` can throw `IllegalStateException` if `and(String)` has already been used on the same container; the reverse is also true. The reason is that an expression like `A AND B OR C` is **ambiguous in grouping** without parentheses. Spring LDAP forces the author to express the condition tree explicitly.

The two different interpretations of the initial expression are:

```text
A AND (B OR C)
```

and:

```text
(A AND B) OR C
```

They are **not equivalent**. Therefore, when a query needs both AND and OR, create a **subgroup using `query().where(...)`**, then attach that group to the parent group via `and(nested)` or `or(nested)`.

## 6. Condition Grouping: `A AND (B OR C)`

Requirement: "Fetch entries with `objectClass=inetOrgPerson` and `ou` equal to Engineering **or** QA".

Logical expression:

```text
AND
├── objectClass = inetOrgPerson
└── OR
    ├── ou = Engineering
    └── ou = QA
```

LDAP filter:

```ldap
(&(objectClass=inetOrgPerson)(|(ou=Engineering)(ou=QA)))
```

Query Builder code:

```java
LdapQuery peopleInTwoDepartments = query()
    .base("ou=people")
    .where("objectClass").is("inetOrgPerson")
    .and(
        query().where("ou").is("Engineering")
               .or("ou").is("QA")
    );
```

Explanation:

1. `where("objectClass").is("inetOrgPerson")` creates condition A of the parent group.
2. `query().where("ou")...or("ou")...` creates a **nested `ContainerCriteria`** containing the OR of B and C.
3. `and(nested)` attaches the entire OR group as **one branch** into the parent AND.
4. `base("ou=people")` is set only on the parent query. Base/scope settings specified on a nested criterion are **not how overall query configuration works** and are not carried over to the parent query.

On the sample dataset, Lan, Minh, guest, and An match; Bao does not. Adding requirements "must have email" and "must not be guest", the code becomes:

```java
LdapQuery activeContactPeople = query()
    .base("ou=people")
    .where("objectClass").is("inetOrgPerson")
    .and(query().where("ou").is("Engineering")
                .or("ou").is("QA"))
    .and("mail").isPresent()
    .and("uid").not().is("guest");
```

Equivalent filter:

```ldap
(&(objectClass=inetOrgPerson)(|(ou=Engineering)(ou=QA))(mail=*)(!(uid=guest)))
```

Lan and Minh match; `guest` is excluded by `mail=*` and `uid != guest`; An lacks email; Bao is not in Engineering/QA.

### Do Not Confuse This with a Flat OR Group

The code below only uses OR, so `objectClass` is treated as one of the alternatives rather than a **mandatory condition**:

```java
LdapQuery notTheSame = query()
    .base("ou=people")
    .where("objectClass").is("inetOrgPerson")
    .or("ou").is("Engineering")
    .or("ou").is("QA");
```

This is `A OR B OR C` logic, not equivalent to `A AND (B OR C)`. In the sample data, every entry is `inetOrgPerson`, so every entry matches; this filter is far too broad compared to the original requirement.

## 7. Condition Grouping: `A OR (B AND C)`

Another requirement: "Fetch everyone in Engineering, **or** people in QA **who have an email**".

Filter:

```ldap
(|(ou=Engineering)(&(ou=QA)(mail=*)))
```

Code:

```java
LdapQuery engineeringOrQaWithMail = query()
    .base("ou=people")
    .where("ou").is("Engineering")
    .or(
        query().where("ou").is("QA")
               .and("mail").isPresent()
    );
```

On the sample data, Lan and guest match because they belong to Engineering (even though guest has no email); Minh matches because Minh is in QA and has an email. An is in QA but lacks email, so An does not match. Bao is in Sales and does not match.

Compare with:

```ldap
(&(|(ou=Engineering)(ou=QA))(mail=*))
```

The second expression requires **having an email for both Engineering and QA branches**, so it returns only Lan and Minh. When writing queries to grant permissions or select targets for updates, this difference in parentheses is especially critical.

### Multiple Groups Can Be Nested at Different Levels

To express `A AND (B OR C) AND (D OR E)`, attach **two separate OR groups** to the same parent AND group, instead of writing a flat condition chain and appending `.and(String)` after `.or(String)`:

```java
LdapQuery grouped = query()
    .base("ou=people")
    .where("objectClass").is("inetOrgPerson")
    .and(query().where("ou").is("Engineering")
                .or("ou").is("QA"))
    .and(query().where("mail").isPresent()
                .or("uid").is("guest"));
```

This expresses `objectClass=inetOrgPerson AND (ou=Engineering OR ou=QA) AND (mail present OR uid=guest)`. Each child OR group stays intact when attached to the parent AND. If the `objectClass` condition is not needed, the parent group can be replaced with an appropriate filter composition; see Section 9.

## 8. `not()`, `isPresent()`, and Value-Checking Conditions

Besides equality, `ConditionCriteria` supports commonly used forms:

| API | Example | Equivalent Filter |
| --- | --- | --- |
| `is(value)` | `where("uid").is("lan")` | `(uid=lan)` |
| `isPresent()` | `where("mail").isPresent()` | `(mail=*)` |
| `not().is(value)` | `where("uid").not().is("guest")` | `(!(uid=guest))` |
| `not().isPresent()` | `where("mail").not().isPresent()` | `(!(mail=*))` |
| `gte(value)` | `where("employeeNumber").gte("100")` | `(employeeNumber>=100)` |
| `lte(value)` | `where("employeeNumber").lte("900")` | `(employeeNumber<=900)` |

**Comparison warning:** `gte`/`lte` depend on the attribute's ordering matching rule on the server. Do not assume that string values `"100"` or `"900"` are always compared numerically like Java's `int` type. Use them only when the actual schema and matching rule fit.

**NOT on a condition** differs from "lacks the attribute":

```ldap
(!(mail=lan@example.org))
```

can match both entries with a different email **and** entries missing `mail`. Meanwhile:

```ldap
(!(mail=*))
```

matches only entries where the `mail` attribute is absent. If you want "has an email, but not equal to this address", require both:

```java
LdapQuery emailOtherThanLan = query()
    .base("ou=people")
    .where("mail").isPresent()
    .and("mail").not().is("lan@example.org");
```

Equivalent filter:

```ldap
(&(mail=*)(!(mail=lan@example.org)))
```

If `mail` has multiple values and one of them matches `lan@example.org`, negating equality does not match **the entire entry**; it does not mean "there exists another value". Some LDAP comparisons also have an Undefined state (when they cannot be evaluated); NOT does not turn Undefined into TRUE. Business decisions based on query results must account for the actual schema and read permissions.

## 9. When Groups/NOT Are Complex: Use `Filter` and `filter(...)`

For standard conditions, nesting `query().where(...)` is easy to read. When a group needs to negate **an entire OR or AND**, or when you want to reuse a standalone condition tree, you can use classes from `org.springframework.ldap.filter`:

| Class | Purpose |
| --- | --- |
| `EqualsFilter` | Equality and value escaping |
| `PresentFilter` | Attribute presence |
| `AndFilter` | Holds multiple child filters combined with AND |
| `OrFilter` | Holds multiple child filters combined with OR |
| `NotFilter` | Negates one child filter (which may be a whole group) |

Example: "**neither** in Engineering **nor** in QA" can be written as negating the entire OR group:

```ldap
(!(|(ou=Engineering)(ou=QA)))
```

Code:

```java
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.filter.NotFilter;
import org.springframework.ldap.filter.OrFilter;
import org.springframework.ldap.query.LdapQuery;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

OrFilter inDepartments = new OrFilter();
inDepartments.or(new EqualsFilter("ou", "Engineering"));
inDepartments.or(new EqualsFilter("ou", "QA"));

LdapQuery outsideDepartments = query()
    .base("ou=people")
    .filter(new NotFilter(inDepartments));
```

Key point: **choose one of the two ways to declare a filter**:

- `query().where(...).and(...)...` to construct the filter via fluent criteria;
- `query().filter(filterObject)` or `query().filter(hardcodedFilter)` to supply a complete prebuilt filter.

**Do not mix `filter(...)` with `where(...)` in the same `LdapQueryBuilder`.** Spring LDAP may throw `IllegalStateException` if you try to add `where` after a filter has already been specified. Base/scope/attributes parameters must be set before the filter is finalized.

The `filter(String hardcodedFilter)` overload **does not validate or escape input**. If you must use a string filter, use only controlled, fixed strings; for dynamic values, prefer `where(...).is(...)`, `EqualsFilter`, or `filter(String format, Object... params)` following proper `MessageFormat` syntax and your library version's API.

## 10. Using a Complete Query with `LdapTemplate.search`

Suppose a Spring Boot application has configured `ContextSource.base = "dc=example,dc=org"` and an `LdapTemplate` using that context source. The following Java 17+ snippet illustrates building a composite query, limiting scope, and mapping results:

```java
import java.util.List;
import javax.naming.directory.Attribute;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

record PersonSummary(String uid, String commonName) {}

public final class PeopleDirectory {
    private final LdapTemplate ldapTemplate;

    public PeopleDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonSummary> findInDepartments(
            String departmentA, String departmentB) {

        LdapQuery ldapQuery = query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .attributes("uid", "cn")
            .countLimit(200)
            .timeLimit(3_000)
            .where("objectClass").is("inetOrgPerson")
            .and(query().where("ou").is(departmentA)
                        .or("ou").is(departmentB))
            .and("mail").isPresent()
            .and("uid").not().is("guest");

        return ldapTemplate.search(
            ldapQuery,
            (AttributesMapper<PersonSummary>) attrs -> {
                Attribute uid = attrs.get("uid");
                Attribute cn = attrs.get("cn");
                return new PersonSummary(
                    uid == null ? null : (String) uid.get(),
                    cn == null ? null : (String) cn.get()
                );
            }
        );
    }
}
```

Configuration notes:

1. `base("ou=people")` is a search base **relative** to the `ContextSource` base. Do not pass `dc=example,dc=org` again if that base is already configured.
2. `searchScope(SearchScope.SUBTREE)` allows finding entries at any depth beneath people. If you only want direct children, use `SearchScope.ONELEVEL`, and verify the OU structure.
3. `attributes("uid", "cn")` requests only two attributes for mapping; `mail` can still be used in the filter even though it is not in the returned projection.
4. `countLimit(200)` and `timeLimit(3_000)` set result/time limits; they do **not** guarantee the server has only 200 entries or that the query always finishes completely.
5. `departmentA` and `departmentB` come from input and should be passed to `is(...)` to escape filter values rather than concatenating strings.
6. Because `cn` can be multi-valued, calling `attrs.get("cn").get()` retrieves only **one value**; the example above intentionally simplifies this. When all values or a preferred name are needed, use appropriate mapping/business rules.

With `departmentA = "Engineering"` and `departmentB = "QA"`, Lan and Minh are selected on the sample data. In a real directory, bind permissions, schema/matching rules, and entry placement can affect results.

### Using the Same LdapQuery with LdapClient

In Spring LDAP versions that include `LdapClient`, the same `LdapQuery` object can be passed to a fluent search:

```java
import org.springframework.ldap.core.LdapClient;

List<PersonSummary> people = ldapClient.search()
    .query(ldapQuery)
    .map((AttributesMapper<PersonSummary>) attrs -> {
        Attribute uid = attrs.get("uid");
        Attribute cn = attrs.get("cn");
        return new PersonSummary(
            uid == null ? null : (String) uid.get(),
            cn == null ? null : (String) cn.get()
        );
    })
    .list();
```

This snippet assumes a method/class where `ldapClient`, `ldapQuery`, and the DTO are already available. Choosing `LdapTemplate` or `LdapClient` does not alter filter grouping semantics; both rely on the same `LdapQuery` built by the builder. Check your actual Spring LDAP version to use the matching API.

## 11. Security, Limits, and Performance

**The builder handles value escaping; it does not solve all security issues.**

Example avoiding filter concatenation:

```java
// Unsafe:
String filter = "(uid=" + inputUid + ")";

// Safer for equality filter:
LdapQuery safe = query()
    .base("ou=people")
    .where("uid").is(inputUid);
```

If `inputUid = "lan*"`, the raw concatenated string `(uid=lan*)` acts as a substring match; the equality builder escapes `*` per RFC 4515 so it remains a **literal part of the value** (for example, `(uid=lan\2a)`). For intentional substring matching, use `like(...)` and control the search pattern; never turn an equality requirement into a wildcard from untrusted input.

Beyond escaping:

- Allow only attribute names, search bases, and condition types from an **approved allowlist**; users must not freely choose arbitrary LDAP branches.
- Use **LDAPS or StartTLS** connections with certificate verification, a **least-privilege** bind account, and server-side ACLs.
- Narrow base/scope to actual needs before running queries on a large DIT. A broad OR can return many entries, and NOT/substrings can make index optimization harder.
- Return only the attributes you need; pay attention to binary and multi-valued attributes during mapping.
- If a size/time limit is hit or pagination is incomplete, **do not treat partial results as the full dataset**.
- When logging, do not write secrets or raw sensitive personal data from filters/results.

`LdapQueryBuilder` is a tool for building **correct queries** and reducing syntax errors. Query performance still depends on filters, matching rules, indexes, the DIT, network, and the LDAP server; you cannot conclude a query is "lightweight" merely because it was written with a fluent API.

## 12. Testing Expressions and Real Queries

Two testing layers are recommended:

### 12.1. Unit Testing Filter Expressions

You do not need to start an LDAP server to verify the builder constructs the right grouping:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.query.LdapQuery;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

class LdapQueryGroupingTest {
    @Test
    void groupsOrInsideAnd() {
        LdapQuery ldapQuery = query()
            .where("objectClass").is("inetOrgPerson")
            .and(query().where("ou").is("Engineering")
                        .or("ou").is("QA"));

        assertEquals(
            "(&(objectClass=inetOrgPerson)(|(ou=Engineering)(ou=QA)))",
            ldapQuery.filter().encode()
        );
    }
}
```

This test verifies **logic and filter encoding** for the library version in use; it does not prove the server has indexes or that entries actually exist. If a library version changes formatting while keeping semantics, string assertions may need adjustment; adding integration tests confirms real behavior.

### 12.2. Integration Testing Against a Sample Directory

With the LDIF at the start of the lesson, verify at a minimum:

1. **Simple AND:** `(objectClass=inetOrgPerson) AND (mail=*)` matches Lan, Minh, and Bao.
2. **Simple OR:** `ou=Engineering OR ou=QA` matches Lan, Minh, guest, and An.
3. **AND containing OR:** `inetOrgPerson AND (Engineering OR QA) AND mail present AND NOT guest` matches Lan and Minh.
4. **OR containing AND:** `Engineering OR (QA AND mail present)` matches Lan, guest, and Minh.
5. **Escaping:** values containing `*`, `(`, `)`, or backslash are treated as literal data in equality filters.
6. **Configuration:** relative search base points to the right data region; scope and filter do not miss required OUs.
7. **Permissions:** results when binding with a read-only account align with ACLs, and connection/TLS failures are not turned into "not found".

Entries with multi-valued attributes should be tested separately: an equality condition matches if any matching value exists, whereas negating equality does not mean a different value exists. For large result sets, verify size limits and incomplete-result handling.

## 13. Common Pitfalls

| Error or Symptom | Cause | Resolution |
| --- | --- | --- |
| `IllegalStateException` after chaining `and("a")...or("b")` | Mixing AND/OR at the same level in fluent criteria | Move OR into nested `query().where(...).or(...)` and attach with `and(nested)` |
| Calling `base(...)` after `where(...)` | Search parameters must be set before filter declaration | Order `base/searchScope/attributes/countLimit/timeLimit` before `where` |
| Calling `where(...)` after `filter(...)` | Two filter-building strategies cannot be mixed | Choose fluent criteria **or** filter object/string |
| Query returns too many entries | Flat OR turns a required condition into an optional branch | Add the proper `A AND (B OR C)` grouping |
| Query returns too few entries | Misplaced AND group, overly narrow scope/base, or mismatched filter | Draw the logic tree, check DN, scope, and schema |
| Query is right but misses users in child OUs | Search scope does not cover those OUs | Check `ONELEVEL` vs `SUBTREE` and base |
| Using `like("lan*")` when intending a literal asterisk | `*` is interpreted as a wildcard in a substring pattern | Use `is("lan*")` for equality and escaping |
| Concatenating input directly into filter | Risk of LDAP injection | Use `is(value)`, filter builder, or parameterized formatting with escaping |
| NOT on a specific email also returns entries missing email | Negating equality differs from presence | Combine `mail=*` and NOT equality |
| Results hit a limit but are treated as complete | Size/time limit or pagination | Check return status and paginate when needed |

## 14. Practice Exercises

Assume the same data as Section 1, `ContextSource.base = "dc=example,dc=org"`, and the application needs to read entries from `ou=people`.

**Question 1.** Write the builder for `(uid=lan)`.

```java
LdapQuery q1 = query()
    .base("ou=people")
    .where("uid").is("lan");
```

**Question 2.** Write the builder for `(&(objectClass=inetOrgPerson)(mail=*))`.

```java
LdapQuery q2 = query()
    .base("ou=people")
    .where("objectClass").is("inetOrgPerson")
    .and("mail").isPresent();
```

**Question 3.** Select entries in Engineering or QA that do not have an email. Who are the results in the sample data?

```java
LdapQuery q3 = query()
    .base("ou=people")
    .where("ou").is("Engineering")
    .or("ou").is("QA");
```

The snippet above **only** creates the OR group, without applying the no-email condition. You need the full grouping:

```java
LdapQuery q3Fixed = query()
    .base("ou=people")
    .where("mail").not().isPresent()
    .and(query().where("ou").is("Engineering")
                .or("ou").is("QA"));
```

Answer: guest and An. Lan/Minh have email; Bao is in Sales.

**Question 4.** Compare `A AND (B OR C)` with `(A AND B) OR C`, where A = `mail=*`, B = `ou=Engineering`, and C = `ou=QA`. Can they yield the same results?

Answer: not necessarily. `A AND (B OR C)` requires email for both departments, so Lan/Minh match. `(A AND B) OR C` lets all of QA pass even without email, so An is included as well. You must group according to business rules.

**Question 5.** Why is `where("uid").is(userUid)` better than concatenating `"(uid=" + userUid + ")"`? When `userUid` contains an asterisk, do the results differ?

Answer: `is(userUid)` escapes special characters in the value using filter encoding, preventing an asterisk from becoming a wildcard or injecting LDAP filter structure. Raw string concatenation can alter semantics and create security vulnerabilities.

**Question 6.** To negate the **entire group** `(ou=Engineering OR ou=QA)`, which API expresses it most easily?

Answer: use `OrFilter` containing two `EqualsFilter`s, then wrap the whole group in `NotFilter` and pass it via `query().filter(filter)`. Calling `not()` on a `ConditionCriteria` negates only one specific condition, not an entire nested tree automatically.

**Question 7.** Can you write `query().filter(new OrFilter(...)).where("uid")...`?

Answer: no; these are two different ways of specifying a filter in the same builder. Pick one approach, and configure base/scope/projection before the filter section.

## 15. Summary and References

In Spring LDAP, `where(...)` starts a filter condition; `and("attribute")` and `or("attribute")` join conditions at the **same level**. When business logic requires combining both AND and OR, create an **explicit group** with `query().where(...)` and pass it to `and(nested)` or `or(nested)`. The API intentionally prevents mixing the two at the same level to avoid ambiguous expressions.

`LdapQueryBuilder` also holds the search base, search scope, returned attributes, and search limits. Place these parameters before `where` or `filter`, prefer the builder to escape input values, do not mix the two filter-building mechanisms, and avoid assuming `NOT` or `OR` changes the search scope automatically. Always test parenthesis semantics and behavior against a directory with representative data.

Official references:

- [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html): `where`, `and`, `or`, nested criteria, and the filter API.
- [Spring LDAP — LdapQueryBuilder Javadoc](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/query/LdapQueryBuilder.html): base/scope/attributes/limits and configuration order.
- [Spring LDAP — ContainerCriteria Javadoc](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/query/ContainerCriteria.html): `and(String)`, `or(String)`, `and(ContainerCriteria)`, `or(ContainerCriteria)`, and mixing constraints.
- [Spring LDAP — ConditionCriteria Javadoc](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/query/ConditionCriteria.html): `is`, `isPresent`, `not`, `like`, `gte`, and `lte`.
- [RFC 4515 — LDAP String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): AND/OR/NOT syntax, filter grouping, and escaping.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): SearchRequest, search scope, and condition evaluation.
