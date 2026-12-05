# Using Filter Classes for Composite Conditions

In **Spring Data LDAP**, when search criteria involve multiple AND/OR/NOT branches, some conditions are toggled dynamically by business logic, or filters need reuse across multiple queries, manually concatenating LDAP filter strings quickly becomes hard to read and prone to escaping bugs. Spring LDAP provides classes in `org.springframework.ldap.filter` to represent a filter as an **object tree**. Each node is a condition or logical operator; once built, the application calls `encode()` to obtain the LDAP-compliant filter string.

This lesson belongs to the **Filters** chapter and focuses on **"Using Filter Classes for Composite Conditions"**. You will learn the `Filter` interface, how to use `AndFilter`, `OrFilter`, `NotFilter`, comparison and attribute-check filters, nesting condition groups, escaping rules, attaching filters to `LdapQuery`, and executing them via `LdapTemplate`. Examples are framed in **SPRING_DATA_LDAP**: hierarchical directories, DNs, `objectClass`, schemas, Java/Spring services, repository queries, and input security.

**Core takeaway:** Filter objects only describe **entry selection criteria**. Search base, scope, bind permissions, timeouts, paging, and execution remain governed by query/template configuration and the LDAP server.

## 1. Why Do We Need `Filter` Classes?

Suppose an application needs to find employees:

- Entry belongs to `inetOrgPerson`.
- Surname is Nguyen **or** given name is An.
- Has the `mail` attribute.
- Is not a service account.
- Searches only inside the `ou=people` branch.

The LDAP filter can be written as:

```ldap
(&(objectClass=inetOrgPerson)
  (|(sn=Nguyen)(givenName=An))
  (mail=*)
  (!(uid=svc-*)))
```

That string is structurally valid if the criteria match the schema, yet when assembled dynamically via string concatenation, it is easy to:

- Miss or add extra parentheses.
- Place logical groups at the wrong level.
- Forget to escape special characters in values.
- Inject user input into a raw filter.
- Construct a broken OR/AND branch for optional parameters.
- Struggle to unit test individual branches independently.

Using `Filter` objects lets you decompose the expression into parts:

```text
AndFilter
├── EqualsFilter(objectClass, inetOrgPerson)
├── OrFilter
│   ├── EqualsFilter(sn, Nguyen)
│   └── EqualsFilter(givenName, An)
├── PresentFilter(mail)
└── NotFilter
    └── LikeFilter(uid, svc-*)
```

The object tree directly mirrors business logic, making filters easy to reuse and test before sending them to the directory.

## 2. The `Filter` Interface and `encode()` Method

Spring LDAP's filter classes reside in package:

```java
import org.springframework.ldap.filter.Filter;
```

`Filter` is the common interface. Its key method:

```java
String encoded = filter.encode();
```

`encode()` produces the standard-syntax LDAP filter representation. Example:

```java
Filter filter = new EqualsFilter("uid", "u1001");
System.out.println(filter.encode());
```

Output:

```ldap
(uid=u1001)
```

A filter object can be:

1. Created from a single condition.
2. Combined with other filters using AND/OR.
3. Wrapped by NOT.
4. Encoded into a string for inspection or passed to APIs expecting a filter string.
5. Passed directly to `LdapQueryBuilder.filter(Filter)` to create an `LdapQuery`.

**`encode()` does not execute a query.** It only serializes the filter tree into a string. The LDAP server is not called until the query is passed to `LdapTemplate` or an equivalent LDAP API.

## 3. Common `Filter` Implementations

Spring LDAP provides multiple implementations for common use cases:

| Class | Purpose | Typical Generated Filter |
|---|---|---|
| `EqualsFilter` | Equality comparison | `(uid=u1001)` |
| `PresentFilter` | Checks that attribute exists | `(mail=*)` |
| `NotPresentFilter` | Checks that attribute has no value | `(!(mail=*))` |
| `LikeFilter` | Substring match, allowing `*` wildcards | `(cn=An*)` |
| `WhitespaceWildcardsFilter` | Converts whitespace into wildcards | `(cn=*An*Nguyen*)` |
| `GreaterThanOrEqualsFilter` | Greater-than-or-equal comparison | `(createTimestamp>=...)` |
| `LessThanOrEqualsFilter` | Less-than-or-equal comparison | `(createTimestamp<=...)` |
| `AndFilter` | Combines all branches with AND | `(&(A)(B))` |
| `OrFilter` | Combines branches with OR | `(|(A)(B))` |
| `NotFilter` | Negates a single filter | `(!(A))` |
| `HardcodedFilter` | Inserts a pre-written filter snippet | Developer-controlled string |

Specific classes may vary across Spring LDAP versions. Check the Javadoc for your resolved dependency version before using new or deprecated APIs.

## 4. Simple Filter: `EqualsFilter`

`EqualsFilter` creates an equality condition:

```java
import org.springframework.ldap.filter.EqualsFilter;

Filter uidFilter = new EqualsFilter("uid", "u1001");
System.out.println(uidFilter.encode());
```

Output:

```ldap
(uid=u1001)
```

Example matching a person by UID and object class:

```java
Filter personFilter =
        new EqualsFilter("objectClass", "inetOrgPerson");

Filter uidFilter =
        new EqualsFilter("uid", "u1001");
```

Do not use Java property names like `commonName` if the LDAP schema stores the attribute as `cn`. Attribute names in filters must be real LDAP names advertised in the server's schema.

### Equality and Multi-Valued Attributes

If an entry has multiple `mail` values, `(mail=an@example.org)` matches when at least one value matches. It does not require every value to equal that string.

Also remember that the LDAP server's matching rule may differ from Java's `String.equals()`. Case sensitivity and Unicode normalization depend on the attribute's syntax and matching rule.

## 5. Checking Attribute Presence and Absence

Use `PresentFilter` when checking whether an attribute has at least one value:

```java
import org.springframework.ldap.filter.PresentFilter;

Filter hasMail = new PresentFilter("mail");
```

Output:

```ldap
(mail=*)
```

Use `NotPresentFilter` when finding entries without any value for an attribute:

```java
import org.springframework.ldap.filter.NotPresentFilter;

Filter missingMail = new NotPresentFilter("mail");
```

Output:

```ldap
(!(mail=*))
```

Do not confuse these two cases:

- `(!(mail=blocked@example.org))`: entry lacks a mail value matching the blocked address, or has no matching value.
- `(!(mail=*))`: entry has no `mail` value.

If business logic requires **has an email and it is not the blocked address**, combine `PresentFilter` with `NotFilter(EqualsFilter)`, as shown in section 8.

## 6. Building AND Groups with `AndFilter`

`AndFilter` requires **every child branch** to match. Usage:

```java
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.filter.PresentFilter;

AndFilter filter = new AndFilter();
filter.and(new EqualsFilter("objectClass", "inetOrgPerson"));
filter.and(new EqualsFilter("employeeStatus", "active"));
filter.and(new PresentFilter("mail"));

System.out.println(filter.encode());
```

Resulting filter:

```ldap
(&(objectClass=inetOrgPerson)(employeeStatus=active)(mail=*))
```

Here:

- `new AndFilter()` creates an AND group.
- `and(Filter)` appends a child condition.
- Multiple branches can be added to the same group.
- Each branch can be a simple filter or a nested logic group.

Business example: find active employees who have an email and an employee number:

```java
AndFilter activeEmployee = new AndFilter();
activeEmployee.and(
        new EqualsFilter("objectClass", "inetOrgPerson"));
activeEmployee.and(
        new EqualsFilter("employeeStatus", "active"));
activeEmployee.and(
        new PresentFilter("employeeNumber"));
activeEmployee.and(
        new PresentFilter("mail"));
```

**AND expresses mandatory conditions.** If any required branch fails to match, the entry does not appear in the results.

## 7. Building OR Groups with `OrFilter`

`OrFilter` matches if **at least one child branch** matches:

```java
import org.springframework.ldap.filter.OrFilter;

OrFilter nameFilter = new OrFilter();
nameFilter.or(new EqualsFilter("sn", "Nguyen"));
nameFilter.or(new EqualsFilter("givenName", "An"));

System.out.println(nameFilter.encode());
```

Output:

```ldap
(|(sn=Nguyen)(givenName=An))
```

This example matches entries with surname Nguyen or given name An. Both conditions do not need to hold simultaneously.

You can add multiple options to OR:

```java
OrFilter loginFilter = new OrFilter();
loginFilter.or(new EqualsFilter("uid", "u1001"));
loginFilter.or(new EqualsFilter("mail", "an@example.org"));
loginFilter.or(new EqualsFilter(
        "userPrincipalName", "an@example.org"));
```

This is useful when several valid identifier types map to the same principal. However, if multiple entries match different branches, the application must verify result cardinality; **never grab the first entry and assume uniqueness**.

## 8. Negating with `NotFilter`

`NotFilter` takes a single `Filter` and negates its evaluation:

```java
import org.springframework.ldap.filter.NotFilter;

Filter notDisabled = new NotFilter(
        new EqualsFilter("employeeStatus", "disabled"));

System.out.println(notDisabled.encode());
```

Output:

```ldap
(!(employeeStatus=disabled))
```

Another example: find people who have mail and are not using a blocked address:

```java
AndFilter allowedMail = new AndFilter();
allowedMail.and(new PresentFilter("mail"));
allowedMail.and(new NotFilter(
        new EqualsFilter("mail", "blocked@example.org")));
```

Filter:

```ldap
(&(mail=*)(!(mail=blocked@example.org)))
```

The presence condition is crucial. Writing only NOT equality can still match entries lacking the attribute. For multi-valued attributes, equality matches if any value equals the given string; negation excludes the entry if that equality branch matches.

## 9. Nesting AND, OR, and NOT into a Filter Tree

A realistic requirement often takes this form:

**(objectClass is inetOrgPerson) AND (sn is Nguyen OR givenName is An) AND (mail exists) AND NOT (employeeStatus is disabled).**

We can construct the tree as follows:

```java
AndFilter root = new AndFilter();

root.and(new EqualsFilter(
        "objectClass", "inetOrgPerson"));

OrFilter name = new OrFilter();
name.or(new EqualsFilter("sn", "Nguyen"));
name.or(new EqualsFilter("givenName", "An"));

root.and(name);
root.and(new PresentFilter("mail"));
root.and(new NotFilter(
        new EqualsFilter("employeeStatus", "disabled")));

System.out.println(root.encode());
```

Output:

```ldap
(&(objectClass=inetOrgPerson)
  (|(sn=Nguyen)(givenName=An))
  (mail=*)
  (!(employeeStatus=disabled)))
```

Reading from the outside in:

1. Root is AND, so every top-level branch must match.
2. The name branch is OR, so only surname or given name needs to match.
3. The mail branch requires the attribute to exist.
4. The NOT branch excludes entries with disabled status.

### Comparing Two Parenthesizations

Suppose you want `(A OR B) AND C`:

```ldap
(&(|(A)(B))(C))
```

If written as `A OR (B AND C)`:

```ldap
(|(A)(&(B)(C)))
```

The two expressions produce different results. When building a Filter tree, group nodes accurately per business rules rather than appending every branch to one root without checking parentheses.

## 10. Substring Searches with `LikeFilter`

`LikeFilter` lets `*` act as a wildcard inside a filter value:

```java
import org.springframework.ldap.filter.LikeFilter;

Filter nameStartsWithAn =
        new LikeFilter("cn", "An*");

Filter nameContainsNguyen =
        new LikeFilter("cn", "*Nguyen*");
```

Example filters:

```ldap
(cn=An*)
(cn=*Nguyen*)
```

Unlike `EqualsFilter`, `LikeFilter` intentionally preserves `*` wildcards. Therefore:

- Use `EqualsFilter` for exact matches.
- Use `LikeFilter` when the application explicitly wants prefix/suffix/substring matching.
- If patterns come from users, validate or restrict wildcards per business rules.
- Never pass untrusted raw strings into a wildcard pattern without defining clear semantics.

For example, if an API only allows prefix searches, the application can verify the input contains no user-supplied wildcards and append `*` itself.

## 11. Fuzzy Name Matching with `WhitespaceWildcardsFilter`

`WhitespaceWildcardsFilter` automatically converts whitespace into wildcards. Example:

```java
import org.springframework.ldap.filter.WhitespaceWildcardsFilter;

Filter nameSearch =
        new WhitespaceWildcardsFilter("cn", "An Nguyen");
```

Output looks like:

```ldap
(cn=*An*Nguyen*)
```

This filter helps in full-name search boxes where users type multiple words without knowing the exact server formatting. It can produce broader queries than equality, so constrain base/scope, count limit, and time limit.

Never use fuzzy name filters as unique login identifiers. Name searches can match multiple entries; authentication must locate a single DN via a designated login attribute.

## 12. Greater-Than / Less-Than Comparisons

Spring LDAP provides:

- `GreaterThanOrEqualsFilter`: creates a `>=` condition.
- `LessThanOrEqualsFilter`: creates a `<=` condition.

Example:

```java
import org.springframework.ldap.filter.GreaterThanOrEqualsFilter;
import org.springframework.ldap.filter.LessThanOrEqualsFilter;

Filter createdSince = new GreaterThanOrEqualsFilter(
        "createTimestamp", "20260101000000Z");

Filter createdBefore = new LessThanOrEqualsFilter(
        "createTimestamp", "20261231235959Z");
```

Combine them to find entries within a time range:

```java
AndFilter createdInYear = new AndFilter();
createdInYear.and(new GreaterThanOrEqualsFilter(
        "createTimestamp", "20260101000000Z"));
createdInYear.and(new LessThanOrEqualsFilter(
        "createTimestamp", "20261231235959Z"));
```

Ordering comparisons depend on the attribute's **ordering matching rule**. Do not use them on attributes whose syntax/matching rules lack ordering support. The timestamp format above is illustrative; match the attribute syntax of your target server. Across AD, OpenLDAP, and custom schemas, timestamp attributes and formats can differ.

## 13. Using `HardcodedFilter` Safely

`HardcodedFilter` lets you embed a pre-written filter fragment:

```java
import org.springframework.ldap.filter.HardcodedFilter;

Filter objectClassFilter =
        new HardcodedFilter("(objectClass=inetOrgPerson)");
```

It is useful when preserving a developer-controlled LDAP syntax snippet or integrating statically defined filters. However, **`HardcodedFilter` is not an input value escaper**.

Never do this:

```java
// Unsafe: raw user input is concatenated into filter syntax.
Filter unsafe = new HardcodedFilter(
        "(uid=" + username + ")");
```

For dynamic values, use `EqualsFilter` or appropriate Filter classes so Spring LDAP handles encoding. Never pass raw filters, attribute names, or patterns from HTTP requests into `HardcodedFilter`.

## 14. Assembling Filters with Optional Conditions

A search screen may let users enter surname, email, or status. Add branches only when parameters are supplied:

```java
public Filter buildPeopleFilter(
        String surname,
        String email,
        String status) {

    AndFilter root = new AndFilter();
    root.and(new EqualsFilter(
            "objectClass", "inetOrgPerson"));

    if (surname != null && !surname.isBlank()) {
        root.and(new EqualsFilter("sn", surname));
    }

    if (email != null && !email.isBlank()) {
        root.and(new EqualsFilter("mail", email));
    }

    if (status != null && !status.isBlank()) {
        root.and(new EqualsFilter("employeeStatus", status));
    }

    return root;
}
```

Key notes:

- The `objectClass` condition is always included to restrict the entry type.
- Optional branches are added only after checking inputs.
- Values are passed via concrete filter constructors.
- No empty branches or unintentionally broad filters are generated.
- Bound the number of conditions and input lengths.
- If no business criteria are provided beyond `objectClass`, confirm whether an unfiltered listing is valid before running the search.

In production code, separate validation/allowlists into a dedicated layer and test each parameter combination.

## 15. Attaching a `Filter` to `LdapQuery` and Executing with `LdapTemplate`

Filter objects can be passed to `LdapQueryBuilder.filter(Filter)`. This keeps criteria separate from search configuration:

```java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class DirectoryPeopleSearch {

    public record PersonSummary(
            String uid, String commonName, String email) {}

    private final LdapTemplate ldapTemplate;

    public DirectoryPeopleSearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonSummary> findPeople(
            String surname, String givenName) {

        AndFilter root = new AndFilter();
        root.and(new EqualsFilter(
                "objectClass", "inetOrgPerson"));

        OrFilter name = new OrFilter();
        name.or(new EqualsFilter("sn", surname));
        name.or(new EqualsFilter("givenName", givenName));

        root.and(name);
        root.and(new PresentFilter("mail"));

        LdapQuery request = query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .countLimit(100)
                .timeLimit(3000)
                .attributes("uid", "cn", "mail")
                .filter(root);

        AttributesMapper<PersonSummary> mapper = attrs ->
                new PersonSummary(
                        value(attrs, "uid"),
                        value(attrs, "cn"),
                        value(attrs, "mail"));

        return ldapTemplate.search(request, mapper);
    }

    private static String value(
            javax.naming.directory.Attributes attrs,
            String name) throws javax.naming.NamingException {
        javax.naming.directory.Attribute attribute = attrs.get(name);
        return attribute == null ? null
                : String.valueOf(attribute.get());
    }
}
```

This example demonstrates integration; a production service must verify `surname` and `givenName` are non-blank before building the OR. Highlights:

1. `root` describes the logical criteria.
2. `base("ou=people")` restricts the search branch.
3. `searchScope(SUBTREE)` searches child OUs under that branch.
4. `countLimit` and `timeLimit` bound the search on the client request side.
5. `attributes(...)` requests only needed fields.
6. `filter(root)` attaches the Filter tree to the query.
7. `LdapTemplate` executes the query and the mapper builds DTOs.

Never confuse base DN with filter. A filter cannot enforce read permissions outside ACLs, nor does it handle referrals or paging on its own.

## 16. Escaping and LDAP Injection

LDAP filters have special characters that must be encoded in assertion values, typically:

| Input character | Escaped form in filter |
|---|---|
| `*` | `\2a` |
| `(` | `\28` |
| `)` | `\29` |
| `\` | `\5c` |
| NUL | `\00` |

Classes such as `EqualsFilter` are designed to construct filters from attribute/value pairs and encode values according to LDAP rules. That is why you should use filter objects instead of string concatenation.

Example:

```java
String userInput = "u1001*)(uid=*)";

Filter safe = new EqualsFilter("uid", userInput);
System.out.println(safe.encode());
```

The input is treated as **a single UID value**, unable to close parentheses or append extra filter branches.

### Attribute Names Still Need an Allowlist

Value encoding does not protect attribute names. If clients can choose searchable fields, map an enum or API key to a fixed list:

```java
public enum PersonSearchField {
    UID("uid"),
    EMAIL("mail"),
    COMMON_NAME("cn");

    private final String ldapAttribute;

    PersonSearchField(String ldapAttribute) {
        this.ldapAttribute = ldapAttribute;
    }

    public String ldapAttribute() {
        return ldapAttribute;
    }
}
```

Never accept raw attribute descriptions from clients. Likewise, base DN and scope must be controlled by the application.

### Intentional Wildcards

`LikeFilter` and `WhitespaceWildcardsFilter` carry wildcard semantics. If business logic needs literal `*` characters, never use a wildcard filter without handling encoding explicitly. For exact matches, prefer `EqualsFilter`.

## 17. Filters, Schemas, and Directory Server Differences

A syntactically valid filter can still behave unexpectedly if the schema does not align.

- `objectClass` and attribute names must exist on the server.
- Attributes can have single-valued or multi-valued syntax.
- Equality, substring, ordering, and approximate matching depend on matching rules.
- A server may lack an index on an attribute, making a valid filter very slow.
- ACLs can hide attributes or entries from the bind identity.
- Operational attributes may need to be requested explicitly.
- AD commonly uses attributes like `sAMAccountName`/`userPrincipalName`, whereas OpenLDAP often uses `uid`/`inetOrgPerson`. Never assume one server's schema applies everywhere.

For OR filters across multiple attributes, verify that all attributes are searchable with compatible matching rules. If one branch references an unknown attribute, behavior can depend on the server and schema.

**A syntactically valid filter does not guarantee complete results.** Empty results can stem from wrong base/scope, ACLs, referrals, size/time limits, or missing attributes.

## 18. Testing `Filter` Classes

Test the **encoded string**, **logical structure**, and **real directory outcomes**.

### 18.1 Unit Testing Encoding

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.filter.OrFilter;
import org.springframework.ldap.filter.PresentFilter;

class DirectoryFilterTest {

    @Test
    void buildsNestedAndOrFilter() {
        AndFilter root = new AndFilter();
        root.and(new EqualsFilter(
                "objectClass", "inetOrgPerson"));

        OrFilter names = new OrFilter();
        names.or(new EqualsFilter("sn", "Nguyen"));
        names.or(new EqualsFilter("givenName", "An"));

        root.and(names);
        root.and(new PresentFilter("mail"));

        assertEquals(
                "(&(objectClass=inetOrgPerson)"
                + "(|(sn=Nguyen)(givenName=An))(mail=*))",
                root.encode());
    }
}
```

This test verifies the filter expression is built correctly. It does not prove the LDAP server returns the expected entries.

### 18.2 Testing Special Character Encoding

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.filter.EqualsFilter;

class DirectoryFilterEncodingTest {

    @Test
    void treatsUserInputAsOneEqualityValue() {
        String input = "u1001*)(uid=*)";
        String encoded =
                new EqualsFilter("uid", input).encode();

        assertTrue(encoded.contains("\\2a"));
        assertTrue(encoded.contains("\\28"));
        assertTrue(encoded.contains("\\29"));
        assertFalse(encoded.contains(")(uid=*)"));
    }
}
```

Verify encoding against the API/version you use. Avoid overly loose substring checks; assert the full encoded filter or follow your dependency's exact contract.

### 18.3 Integration Testing with an LDAP Test Server

Prepare entries:

| UID | Surname | Given Name | Mail | Status |
|---|---|---|---|---|
| u1001 | Nguyen | An | an@example.org | active |
| u1002 | Nguyen | Binh | Not present | active |
| u1003 | Tran | An | tran@example.org | active |
| u1004 | Le | Minh | minh@example.org | disabled |

Tests:

1. AND returns only entries satisfying every branch.
2. OR returns entries matching at least one branch.
3. NOT excludes entries matching the negated condition.
4. Present/NotPresent distinguish present vs. absent attributes.
5. Multi-valued attributes are tested with real semantics.
6. `LikeFilter` and `WhitespaceWildcardsFilter` return accurate wildcard matches.
7. Inputs with asterisks, parentheses, backslashes, and NUL do not inject new filter branches.
8. Base/scope stays within permitted OUs.
9. Attribute allowlist rejects unsupported field names.
10. ACLs, size/time limits, and referrals are handled per policy.

### 18.4 Testing Against the Target Server Type

Mocks are useful for service logic, but cannot replace integration tests. OpenLDAP, Active Directory, and commercial directories can differ in schemas, matching rules, ACLs, referrals, indexes, and search limits. Run your test suite against the target directory product and version before releasing.

## 19. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Manual filter string concatenation | Mismatched parentheses, LDAP injection | Use `Filter` objects |
| Adding every condition to `AndFilter` | Loses OR semantics | Build a separate `OrFilter` before adding to parent |
| Missing `NotFilter` wrapper | Negates the wrong branch | Wrap the exact filter to negate |
| Using `NotFilter` instead of `NotPresentFilter` | Fails to express attribute absence accurately | Use `NotPresentFilter` or `NotFilter(PresentFilter)` |
| Using `EqualsFilter` for wildcards | Wildcards get escaped as literal data | Use `LikeFilter` when wildcards are intentional |
| Using `LikeFilter` for exact login lookup | Matches multiple accounts | Use `EqualsFilter` |
| Failing to validate attribute names | Queries fields outside schema/allowlist | Map API fields to fixed attributes |
| Passing user input to `HardcodedFilter` | Skips value encoding | Use `EqualsFilter` or appropriate filter classes |
| Forgetting base/scope | Searches too broadly or in the wrong branch | Set search base/scope on `LdapQuery` |
| Using `gte`/`lte` without ordering rule | Search fails or behaves unexpectedly | Verify schema and matching rules |
| Testing only `encode()` | Server behavior remains unverified | Add integration tests |
| Logging filters verbatim | Can expose PII or sensitive values | Mask/redact before logging |

## 20. Practice Exercise

An application needs to find employees in `ou=people` satisfying:

- `objectClass=inetOrgPerson`.
- Surname is Nguyen or given name is An.
- Has `mail`.
- `employeeStatus` is not disabled.
- Return only `uid`, `cn`, and `mail`.

Follow these steps:

1. Create an `AndFilter` as the root.
2. Add an `EqualsFilter` for `objectClass`.
3. Create a separate `OrFilter` for `surname` and `givenName`.
4. Add `PresentFilter("mail")`.
5. Add `NotFilter(new EqualsFilter("employeeStatus", "disabled"))`.
6. Encode the filter and compare against the expected LDAP expression.
7. Attach the filter to `LdapQueryBuilder` with base `ou=people` and scope `SUBTREE`.
8. Configure count/time limits and request only the three attributes.
9. Execute the search via `LdapTemplate` and map to a DTO.
10. Test entries missing mail, having multiple emails, marked disabled, and living in child OUs.
11. Test inputs containing special characters and verify the filter structure cannot be altered.
12. Write unit tests for the filter tree and integration tests for server results.

**Code hint:**

```java
AndFilter root = new AndFilter();
root.and(new EqualsFilter("objectClass", "inetOrgPerson"));

OrFilter name = new OrFilter();
name.or(new EqualsFilter("sn", surname));
name.or(new EqualsFilter("givenName", givenName));
root.and(name);

root.and(new PresentFilter("mail"));
root.and(new NotFilter(
        new EqualsFilter("employeeStatus", "disabled")));

LdapQuery request = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .countLimit(100)
        .timeLimit(3000)
        .attributes("uid", "cn", "mail")
        .filter(root);
```

Validate `surname` and `givenName` before building the query. Never accept raw filters or base DNs from HTTP requests.

## 21. Checklist and Summary

Before shipping a `Filter` object to a service:

- [ ] Choose the right class for equality, presence, absence, substring, and ordering.
- [ ] Use `AndFilter`/`OrFilter` to express logical groups clearly.
- [ ] Use `NotFilter` to negate a single branch; distinguish from `NotPresentFilter`.
- [ ] Build child groups before attaching to parent groups to preserve parentheses.
- [ ] Use `encode()` to inspect expressions, remembering `encode()` does not run queries.
- [ ] Never pass raw input into `HardcodedFilter` or manual filter strings.
- [ ] Use `LikeFilter`/`WhitespaceWildcardsFilter` only when wildcards are intentional.
- [ ] Allowlist attribute names and control base DN/scope.
- [ ] Verify schema, matching rules, multi-valued attributes, and ACLs.
- [ ] Set count/time limits, paging, and referral/partial-result handling as required.
- [ ] Never log filters containing personal data or sensitive values.
- [ ] Include encoding unit tests and integration tests against the right LDAP server.

### References

- [Spring LDAP — Filter API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/filter/Filter.html).
- [Spring LDAP — Filter package summary](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/filter/package-summary.html).
- [Spring LDAP — AndFilter](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/filter/AndFilter.html).
- [Spring LDAP — OrFilter](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/filter/OrFilter.html).
- [Spring LDAP — NotFilter](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/filter/NotFilter.html).
- [Spring LDAP — EqualsFilter](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/filter/EqualsFilter.html).
- [Spring LDAP — CompareFilter](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/filter/CompareFilter.html).
- [Spring LDAP — LikeFilter](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/filter/LikeFilter.html).
- [RFC 4515 — LDAP Search Filter String Representation](https://www.rfc-editor.org/rfc/rfc4515).

Spring LDAP has updated several filter APIs in recent versions. Specifically, `CompareFilter` constructors/methods were marked deprecated in Spring LDAP 3.3; when implementing custom filter classes, use the newer constructors accepting encoded operators and values per your exact version's Javadoc. For built-in filters, prefer the public constructors of each class and avoid deprecated methods.

**Conclusion:** `Filter` classes turn LDAP filters into composable, testable, and reusable object trees. `AndFilter`, `OrFilter`, and `NotFilter` preserve logical grouping; comparison and presence filters express attribute conditions; and `encode()` serializes the tree into an LDAP expression. Combined with explicit base/scope, context-appropriate escaping, attribute allowlists, verified schemas/matching rules, and integration tests, Spring Data LDAP applications can build complex queries more readably and safely.
