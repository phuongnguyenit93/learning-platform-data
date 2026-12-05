# AND, OR, and NOT Filters in LDAP

LDAP allows searching for entries in a directory branch using a **search filter**. A simple condition like `(uid=lan)` checks a single attribute; in real applications, you often need to combine multiple conditions: selecting only accounts of a certain object class, belonging to one of several department groups, and excluding a set of accounts. LDAP provides three primary logical operators for this purpose: **AND** (`&`), **OR** (`|`), and **NOT** (`!`).

In Spring LDAP, you can send filters via `LdapTemplate`/`LdapClient` or use filter builder classes to handle input values safely. This lesson in the **LDAP Filters** chapter focuses on syntax, semantics, how to nest conditions, and common pitfalls when integrating filters into a Spring application.

After this lesson, you will be able to:

- Read and write valid prefix syntax for AND, OR, and NOT in LDAP filters.
- Determine which entries match a nested filter and avoid confusing LDAP syntax with SQL/Java syntax.
- Understand the difference between `(!(mail=*))` and `(!(mail=foo@example.org))`.
- Use filter builders in Spring LDAP to combine conditions, escape values, and prevent LDAP filter injection.
- Distinguish the responsibilities of **filter**, **search base**, **search scope**, and access permissions.

## 1. Context: searching for entries in an LDAP branch

Suppose the directory has the branch `ou=people,dc=example,dc=org` and these entries:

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
```

To find Lan with an equality condition, you write:

```ldap
(uid=lan)
```

The filter above is an **assertion**: whether an entry has at least one `uid` value satisfying the equality matching rule of that attribute type. If you only need entries that have the `mail` attribute, use a presence filter:

```ldap
(mail=*)
```

Logical operators **combine sub-filters** like these. They do not replace the comparison rules for individual attributes.

## 2. Prefix syntax of AND, OR, and NOT

According to the LDAP filter string representation format (RFC 4515), each filter is enclosed in parentheses. The logical operator appears **right at the start** of the parent filter, followed by its child filters:

| Operator | Symbol | Rule |
| --- | --- | --- |
| **AND** | `&` | Matches when **all** child filters match |
| **OR** | `\|` | Matches when **at least one** child filter matches |
| **NOT** | `!` | Inverts the result of **one** child filter |

AND example:

```ldap
(&(objectClass=inetOrgPerson)(ou=Engineering))
```

OR example:

```ldap
(|(ou=Engineering)(ou=QA))
```

NOT example:

```ldap
(!(uid=guest))
```

In the AND example, `&` does not concatenate text. Both `(objectClass=inetOrgPerson)` and `(ou=Engineering)` are complete child filters. Likewise, OR must contain parenthesized child filters.

**Do not write infix syntax as in Java or SQL:**

```text
(uid=lan AND ou=Engineering)     # Not a valid LDAP filter
(uid=lan)||(uid=minh)            # Not a valid LDAP filter
AND((uid=lan),(ou=Engineering))   # Not LDAP syntax
```

For nested operators, **parentheses explicitly express the tree structure**; there is no need for, and no rule giving, AND precedence over OR as in some programming languages. NOT always applies to exactly **one child filter**; to negate multiple conditions, wrap them in AND or OR.

## 3. AND: every condition must match

The filter below selects entries that have the appropriate object class and belong to the Engineering department:

```ldap
(&(objectClass=inetOrgPerson)(ou=Engineering))
```

On the sample data, Lan and guest match; Minh does not match because `ou=QA`.

If you add a presence condition for email:

```ldap
(&(objectClass=inetOrgPerson)(ou=Engineering)(mail=*))
```

only Lan remains, because guest has no `mail` in the example. An AND filter can have **many child filters**, not limited to the two conditions shown in the illustration.

Read AND in plain English: "Is inetOrgPerson **and** belongs to Engineering **and** has mail."

> Filter syntax does not determine how the server classifies an entry outside real LDAP rules: object classes, schemas, matching rules, ACLs, and stored data still affect the results.

## 4. OR: only one branch needs to match

Suppose you need people belonging to Engineering **or** QA:

```ldap
(|(ou=Engineering)(ou=QA))
```

On the sample data, all three entries match because each has one of the two `ou` values. In LDAP, if `ou` is a multi-valued attribute, an entry with both `Engineering` **and** `QA` also matches OR; there is no need to handle elements individually.

To search for either of two account IDs:

```ldap
(|(uid=lan)(uid=minh))
```

This filter matches only Lan or Minh. OR can also contain three or more conditions:

```ldap
(|(uid=lan)(uid=minh)(uid=guest))
```

**OR does not mean an entry can only match one branch.** If an entry satisfies both conditions, it still appears once as a matching entry in the query result, not twice for matching two branches.

## 5. NOT: negating exactly one child filter

To exclude the account with `uid=guest`:

```ldap
(!(uid=guest))
```

This is the NOT of the equality filter `(uid=guest)`; on the sample data, Lan and Minh match.

To find entries **without** the `mail` attribute, use NOT of a presence filter:

```ldap
(!(mail=*))
```

In the example, guest matches this condition.

### Negating a value differs from requiring an attribute to be absent

These two filters have different meanings:

```ldap
(!(mail=lan@example.org))
```

```ldap
(!(mail=*))
```

The first filter means "does not satisfy the match `mail=lan@example.org`". Under standard evaluation, it can match both entries with a different email **and entries missing `mail`**. The second filter checks only that the `mail` attribute is not present. Therefore, **NOT equality is not equivalent to NOT presence**.

When you want entries that **have mail, and whose mail does not equal** `lan@example.org`, write both conditions explicitly:

```ldap
(&(mail=*)(!(mail=lan@example.org)))
```

**Multi-valued attribute case:** if an entry contains both `lan@example.org` and `other@example.org`, the filter `(!(mail=lan@example.org))` **does not match**, because the inner equality condition matched one value. NOT does not mean "there exists at least one other value"; it negates the result of the child filter across the **entire entry**.

In LDAP, besides TRUE and FALSE, there can also be an **Undefined** state for conditions that cannot be evaluated (for example, an unrecognized matching rule in certain cases). NOT applied to Undefined remains Undefined and does not automatically become TRUE. Therefore, do not treat NOT as a guarantee of retrieving all remaining entries under all circumstances and server configurations.

## 6. Combining multiple levels of logic

Business requirement: "Retrieve accounts of object class `inetOrgPerson`, located in Engineering **or** QA, and **not** guest."

Corresponding filter:

```ldap
(&(objectClass=inetOrgPerson)(|(ou=Engineering)(ou=QA))(!(uid=guest)))
```

For readability, it can be formatted as a tree (for explanation only; when transmitted, it remains a single valid filter string):

```text
AND
├── objectClass = inetOrgPerson
├── OR
│   ├── ou = Engineering
│   └── ou = QA
└── NOT
    └── uid = guest
```

With the three sample entries, Lan and Minh match; guest is excluded by NOT.

Compare two filters with different parenthesization:

```ldap
(&(|(ou=Engineering)(ou=QA))(mail=*))
```

Meaning: "(Engineering or QA) **and** has mail". Lan and Minh match; guest does not.

```ldap
(|(ou=Engineering)(&(ou=QA)(mail=*)))
```

Meaning: "Engineering **or** (QA and has mail)". In the example, guest matches because it belongs to Engineering even though it has no mail.

This is why you must **define condition groupings clearly before writing a filter**, especially when combining access rights or account states.

### De Morgan's laws help read filters with NOT

NOT can negate an **entire** OR or AND group:

```ldap
(!(|(ou=Engineering)(ou=QA)))
```

Logically equivalent to:

```ldap
(&(!(ou=Engineering))(!(ou=QA)))
```

Similarly:

```ldap
(!(&(mail=*)(uid=guest)))
```

Logically equivalent to:

```ldap
(|(!(mail=*))(!(uid=guest)))
```

Under LDAP's three-valued evaluation, these De Morgan transformations still hold according to the corresponding logical rules; however, concrete results depend on whether each condition can be evaluated. **Do not drop parentheses** when rewriting or simplifying.

## 7. Building filters safely with Spring LDAP

When values come from a form or API, strictly avoid concatenating raw input directly into a filter:

```java
// Unsafe: user-supplied userUid may contain special characters.
String filter = "(uid=" + userUid + ")";
```

LDAP filters use characters with syntactic meaning such as `*`, `(`, `)`, and `\`. If input contains special characters, raw string concatenation can break the condition structure or lead to **LDAP filter injection**.

Spring LDAP provides filter builder classes:

| Class | Role |
| --- | --- |
| `EqualsFilter` | Creates an equality match and escapes the value |
| `PresentFilter` | Checks for attribute presence |
| `AndFilter` | Combines child filters with AND |
| `OrFilter` | Combines child filters with OR |
| `NotFilter` | Negates a child filter |

Example using `LdapTemplate` and classes in `org.springframework.ldap.filter`:

```java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.filter.NotFilter;
import org.springframework.ldap.filter.OrFilter;
import org.springframework.ldap.filter.PresentFilter;

public final class PeopleDirectory {
    private final LdapTemplate ldapTemplate;

    public PeopleDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findUsersInEitherDepartment(
            String departmentA, String departmentB) {

        OrFilter departments = new OrFilter();
        departments.or(new EqualsFilter("ou", departmentA));
        departments.or(new EqualsFilter("ou", departmentB));

        AndFilter filter = new AndFilter();
        filter.and(new EqualsFilter("objectClass", "inetOrgPerson"));
        filter.and(departments);
        filter.and(new NotFilter(new EqualsFilter("uid", "guest")));
        filter.and(new PresentFilter("uid"));

        // ContextSource has base = dc=example,dc=org.
        // Search base is simply ou=people, relative to the ContextSource base.
        return ldapTemplate.search(
            "ou=people",
            filter.encode(),
            (AttributesMapper<String>) attrs ->
                (String) attrs.get("uid").get()
        );
    }
}
```

With `departmentA = "Engineering"` and `departmentB = "QA"`, the builder produces logic equivalent to:

```ldap
(&(objectClass=inetOrgPerson)(|(ou=Engineering)(ou=QA))(!(uid=guest))(uid=*))
```

Explanation:

1. `OrFilter` groups the two department matches into an OR branch.
2. `AndFilter` adds the object class requirement, guest exclusion, and `uid` presence.
3. `EqualsFilter` escapes **values** such as `departmentA` and `departmentB` before encoding the filter. This is critical when data comes from external sources.
4. `filter.encode()` generates a standard filter string to pass into `LdapTemplate.search`.
5. The `"ou=people"` parameter is a **relative search base** under the configured base context. It determines where to search, while the filter determines which entries match.

The example assumes the LDAP server allows reading `uid` and `ou` on matching entries. In real code, handle nulls or missing attributes if there is no presence filter, map results to application data structures, and limit search size when appropriate.

### Combining AND via `LdapQueryBuilder`

When only simple chained conditions are needed, Spring LDAP also provides a query builder:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

List<String> lanEntries = ldapTemplate.search(
    query().base("ou=people")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is("lan"),
    (AttributesMapper<String>) attrs ->
        (String) attrs.get("uid").get()
);
```

The query builder is convenient for concise queries and value escaping. For deeply nested filters with multiple levels of AND/OR/NOT, using `AndFilter`, `OrFilter`, and `NotFilter` makes the **grouping structure** clearer. Never join filter substrings using Java's `&&` or `||` operators.

## 8. Value escaping, wildcards, and limits of filter builders

According to RFC 4515, when you want to include characters with syntactic meaning inside a **value matched literally**, represent them in escaped form:

| Character in value | Representation in filter |
| --- | --- |
| `*` | `\2a` |
| `(` | `\28` |
| `)` | `\29` |
| Backslash `\` | `\5c` |
| NUL byte | `\00` |

For example, an account name containing an **actual** asterisk `lan*` must be matched as a literal value:

```ldap
(uid=lan\2a)
```

Meanwhile:

```ldap
(uid=lan*)
```

is a substring condition starting with `lan`, **not** an equality match for the value `lan*`. And `(uid=*)` only checks for attribute presence.

When using `new EqualsFilter("uid", userUid)`, the builder escapes the **value** part. If you need substring matching, use the appropriate substring filter builder API for your use case; do not inject wildcard characters into an equality input expecting it to turn into a fuzzy match.

**Security note:** builders typically handle value escaping, but you must still **validate attribute names and query structure**. Do not accept arbitrary field names, operators, search bases, or search scopes from users unless application policy explicitly allows them. Use an allowlist of valid fields, appropriate query limits, and server-side ACL enforcement. Filter escaping and DN escaping follow **two different rulesets** and must not be used interchangeably.

## 9. Filters do not determine scope or access permissions

An LDAP query has three main components:

| Component | Answers the question | Example |
| --- | --- | --- |
| **Search base** | Where to start searching? | `ou=people,dc=example,dc=org` |
| **Search scope** | Search one entry, one level, or the entire subtree? | `SUBTREE` |
| **Search filter** | Which entries satisfy the condition? | `(&(ou=Engineering)(mail=*))` |

If Spring LDAP's `ContextSource` sets the base `dc=example,dc=org`, then `LdapTemplate.search("ou=people", ...)` searches relatively under that base. Even a very broad OR filter **cannot bypass the search base or search scope**.

On the other hand, filters **do not replace authorization**. When a bind account lacks permission to read an entry or attribute, the results can differ from a query run with an administrative account. When using user-supplied data in filters, connections must be protected with TLS (properly configured LDAPS or StartTLS), bind permissions must be restricted, and the server must enforce appropriate access control policies.

In terms of performance, an OR filter across many conditions can increase search workload, especially when using unindexed attributes. NOT and broad substring filters can also be hard to optimize. When querying large datasets, benchmark on a real directory server, use a sufficiently narrow search base, and consult server indexes; do not infer performance solely from the number of operators in a filter.

## 10. Common mistakes when writing AND/OR/NOT

| Mistake | Fix |
| --- | --- |
| Using literal words `AND`/`OR` or Java `&&`/`\|\|` inside a filter | Use prefix syntax `&`, `\|`, `!` and parenthesize child filters |
| Writing NOT with two direct child filters | Use NOT to negate an AND/OR group: `(!(&(a=x)(b=y)))` |
| Assuming NOT of a value means the attribute is absent | Distinguish `(!(mail=foo@example.org))` from `(!(mail=*))` |
| Wanting every entry with an email different from `foo`, even for multi-valued attributes | Clarify business rules; `(!(mail=foo))` excludes entries with **any** value matching `foo` |
| Dropping parentheses assuming AND has higher precedence than OR | Use explicit grouping such as `(&(...)(\|(...)(...)))` |
| Concatenating filter strings from a search form | Use `EqualsFilter`/query builder and an attribute allowlist |
| Using `(uid=lan*)` to match a literal `*` | Escape as `(uid=lan\2a)` or use an equality builder |
| Filter looks right but returns no results | Check search base, scope, schema, data, ACLs, and matching rules |

## 11. Self-check lab

Use the three entries Lan, Minh, and guest from the start of the lesson. Assume the search base is `ou=people,dc=example,dc=org`, the search scope is subtree, and the account has sufficient read permissions.

**Exercise 1.** Which filter retrieves both Lan and Minh while excluding guest?

```ldap
(&(objectClass=inetOrgPerson)(|(ou=Engineering)(ou=QA))(!(uid=guest)))
```

**Exercise 2.** Which filter retrieves only entries in Engineering **that have mail**?

```ldap
(&(ou=Engineering)(mail=*))
```

**Exercise 3.** Which filter retrieves entries **without mail**?

```ldap
(!(mail=*))
```

**Exercise 4.** Explain the difference between these two filters:

```ldap
(&(|(ou=Engineering)(ou=QA))(mail=*))
```

```ldap
(|(ou=Engineering)(&(ou=QA)(mail=*)))
```

**Exercise 5.** The input `userUid` contains the literal `lan*`. Build a filter matching that exact value including the asterisk using Spring LDAP:

```java
String userUid = "lan*";
String filter = new EqualsFilter("uid", userUid).encode();
// equivalent filter: (uid=lan\2a)
```

**Answers and verification:**

1. Lan and Minh match: both are `inetOrgPerson`, belong to Engineering/QA, and do not have `uid=guest`.
2. Lan matches; guest belongs to Engineering but has no `mail` in the sample data.
3. Guest matches because `mail` is absent.
4. The first filter requires **having mail for both departments**, so it matches Lan/Minh. The second filter lets all of Engineering pass through the first OR branch, including guest without mail; thus it matches all three.
5. `EqualsFilter` escapes the asterisk as a literal character; the filter does not become the substring filter `(uid=lan*)`.

Try replacing the sample data with an entry that has two `mail` values, one of which equals `lan@example.org`. Verify why `(!(mail=lan@example.org))` does not match that entry even though the entry has another email address.

## 12. Key takeaways and references

LDAP filters use **parenthesized prefix syntax**: `&` for AND, `|` for OR, and `!` for NOT. AND requires all child filters to match, OR requires at least one child filter to match, and NOT inverts the result of a single child filter. When nesting conditions, **parenthesis placement defines the meaning**; pay attention to the difference between negating equality and negating presence, especially with multi-valued attributes.

In Spring LDAP, prefer `AndFilter`, `OrFilter`, `NotFilter`, `EqualsFilter`, or query builders to build clear conditions and escape input values. Always evaluate filters together with search base, scope, schema, ACLs, and secure connection settings to understand query results.

References:

- [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): filter syntax and escaping.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): protocol-level filter representation, search scope, and evaluation semantics.
- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, filter builders, and `LdapQueryBuilder`.
