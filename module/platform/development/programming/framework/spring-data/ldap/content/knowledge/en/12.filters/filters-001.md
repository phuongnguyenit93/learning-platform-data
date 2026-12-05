# LDAP Filter Structure and Attribute Matching Expressions

In **Spring Data LDAP**, Java applications frequently need to find entries that satisfy specific conditions, such as an account with a given `uid`, users belonging to a department, or entries with an email address. LDAP represents these conditions using a **search filter**: an expression with its own syntax that the directory server evaluates against entry attributes and schema.

This lesson focuses on how to read, write, combine, and use LDAP filters correctly and safely. After studying it, you will be able to:

- Distinguish between **DN**, **search base**, **search scope**, and **filter** in an LDAP query.
- Read nested parenthesis structures, the `&`, `|`, and `!` operators, and the various attribute matching types.
- Understand the role of `objectClass`, schema, matching rules, and cases where an attribute does not exist.
- Prevent LDAP filter injection when accepting values from users; apply filters through `LdapTemplate` and Spring Data LDAP repositories.

## 1. Where Does a Filter Fit in an LDAP Search?

Suppose a directory contains the following entries:

```text
dc=example,dc=org
└── ou=people
    ├── uid=lan,ou=people,dc=example,dc=org
    │   objectClass: inetOrgPerson
    │   uid: lan
    │   cn: Nguyen Thi Lan
    │   mail: lan@example.org
    └── uid=minh,ou=people,dc=example,dc=org
        objectClass: inetOrgPerson
        uid: minh
        cn: Tran Van Minh
```

An LDAP search has three components to distinguish:

| Component | Meaning | Example |
| --- | --- | --- |
| **Search base** | The root DN where the search begins | `ou=people,dc=example,dc=org` |
| **Search scope** | Search at the base itself (`OBJECT`), direct children (`ONELEVEL`), or the entire subtree (`SUBTREE`) | `SUBTREE` |
| **Search filter** | Condition an entry must satisfy | `(&(objectClass=inetOrgPerson)(uid=lan))` |

A **DN (Distinguished Name)** identifies an entry's location in the directory tree; `uid=lan,ou=people,dc=example,dc=org` is a DN. Meanwhile, `(uid=lan)` is a **filter** that checks the value of the `uid` attribute. Both may mention `uid`, but they are not interchangeable. A filter only evaluates entries within the selected search base and search scope; it does not decide on its own which branch of the directory the application searches.

## 2. Syntactic Structure of an LDAP Filter

According to the LDAP string filter syntax (RFC 4515), a complete filter always has an **outer pair of parentheses**. Inside is either a single matching expression or a combination of sub-filters:

```text
filter := '(' filter-component ')'

filter-component := item
                  | '&' filter filter ...
                  | '|' filter filter ...
                  | '!' filter

item := attribute-matching-expression
```

This is a readable summary diagram, not the full RFC grammar. Key points to remember:

- Each simple condition has the form `(attribute operator value)`, such as `(uid=lan)`.
- `&` is **AND**: every sub-filter must match. `|` is **OR**: at least one sub-filter must match. Both accept one or more sub-filters.
- `!` is **NOT** and accepts **exactly one** sub-filter; to negate a group of conditions, wrap the entire group in parentheses, for example `(!(|(uid=lan)(uid=minh)))`.
- Parentheses around each sub-filter are mandatory. For example, `(&(uid=lan)(mail=*))` is valid, whereas `(uid=lan AND mail=*)` is not valid LDAP filter syntax.

You can visualize a filter as an expression tree:

```text
(&(objectClass=inetOrgPerson)(|(ou=Engineering)(ou=QA)))

AND
├── objectClass = inetOrgPerson
└── OR
    ├── ou = Engineering
    └── ou = QA
```

The filter above selects entries belonging to `inetOrgPerson` whose `ou` value is either `Engineering` or `QA`, provided these attributes and values are supported by the directory schema.

## 3. Attribute Matching Operations

| Syntax | Match Name | Example | Interpretation |
| --- | --- | --- | --- |
| `(attr=value)` | Equality | `(uid=lan)` | The attribute has a value equal to `lan` according to the schema's matching rule |
| `(attr=*)` | Presence | `(mail=*)` | The entry has the `mail` attribute |
| `(attr=prefix*)` | Substring | `(cn=Nguyen*)` | A `cn` value starts with `Nguyen` |
| `(attr=*part*)` | Substring | `(mail=*@example.org)` | A `mail` value ends with `@example.org` |
| `(attr=pre*mid*end)` | Substring | `(cn=Nguyen*Van*An)` | The segments appear in exact order |
| `(attr>=value)` | Greater or equal | `(employeeNumber>=1000)` | Matches greater than or equal according to the attribute's ordering rule |
| `(attr<=value)` | Less or equal | `(employeeNumber<=2000)` | Matches less than or equal according to the ordering rule |
| `(attr~=value)` | Approximate | `(cn~=Nguyen Van An)` | Approximate match, if supported by the server and schema |
| `(attr:rule:=value)` | Extensible match | `(cn:caseExactMatch:=Nguyen Van An)` | Requests a specific matching rule, if supported by the server |

### 3.1. Equality Matching and Differences from Java String Comparison

`(cn=Nguyen Van An)` is not necessarily equivalent to `javaString.equals("Nguyen Van An")`. LDAP relies on the **equality matching rule** defined for the attribute: depending on the schema, the rule may handle case sensitivity, whitespace, or value representation. For example, `uid` typically has a different matching rule than a numeric or timestamp attribute.

For multi-valued attributes, an equality filter succeeds if **at least one value** satisfies the match. For example, an entry with two `memberOf` values can match `(memberOf=cn=dev,ou=groups,dc=example,dc=org)` when one value matches. How group membership is represented and whether `memberOf` is supported depend on the directory server, so you cannot assume every directory provides this attribute.

### 3.2. Presence and Substring: `*` Is Not Always a Literal Character

```ldap
(mail=*)               # Has the mail attribute
(cn=Lan*)              # Starts with Lan
(cn=*Lan*)             # Contains Lan
(cn=Lan*Anh)           # Starts with Lan and ends with Anh
(cn=Lan\2aAnh)         # Equals a value containing a literal *: Lan*Anh
```

In the example above, an unescaped `*` is the substring wildcard symbol, while `\2a` encodes a **literal asterisk**. Specifically, `(attr=*)` is a presence filter; it does not mean finding an attribute equal to a string consisting solely of an asterisk.

### 3.3. Ordering, Approximate, and Extensible Matching

`>=` and `<=` **do not automatically coerce strings to numbers** like Java might suggest. The result depends on the *ordering matching rule* that the server applies to the attribute type. If an attribute is defined as a string, do not assume `(attr>=10)` performs integer comparison. Some attributes do not support ordering matching at all.

`~=` denotes an approximate match, but support and evaluation vary across directory servers; some systems do not support it for the desired attribute. An extensible match can specify a matching rule by name or OID, such as `(cn:caseExactMatch:=Nguyen Van An)`. An extended form can also include `:dn:` to inspect attribute values in the DN according to LDAP rules. Only use rules actually advertised by the schema and server.

`objectClass` is also a filterable attribute: `(objectClass=inetOrgPerson)` restricts the entry type. When using this filter, ensure entries are created according to the corresponding schema; do not infer that every `person` entry carries `inetOrgPerson`.

## 4. Combining Conditions with AND, OR, and NOT

Some practical scenarios:

```ldap
# Select only users with a specific uid
(&(objectClass=inetOrgPerson)(uid=lan))

# Users in either of two departments (if entries have the ou attribute)
(&(objectClass=inetOrgPerson)(|(ou=Engineering)(ou=QA)))

# Users who have an email and do not have disabled status
(&(objectClass=inetOrgPerson)(mail=*)(!(accountStatus=disabled)))

# Negate an entire OR group
(!(|(uid=lan)(uid=minh)))
```

`accountStatus` in the example is a **hypothetical** attribute: only use it if your deployment schema defines it. Do not rely on this attribute name to infer that all LDAP systems store account status the same way.

LDAP has cases where a match evaluates to **Undefined**, such as when a suitable matching rule is missing. In that case, do not infer that `(!(attr=value))` always selects every entry lacking the `attr` attribute. If you want to filter specifically for entries without an attribute, state it explicitly with `(!(attr=*))` and verify behavior against the actual directory.

## 5. Filter Values Must Be Properly Escaped

**LDAP filter injection** occurs when an application concatenates user input directly into a filter string. Input containing `*`, `(`, or `)` can alter the structure or meaning of the query.

According to RFC 4515, special characters in a filter **value** must be escaped with a backslash `\` followed by the two hex digits of the corresponding byte:

| Character / byte to represent | Escaped form in LDAP filter |
| --- | --- |
| Asterisk `*` | `\2a` |
| Opening parenthesis `(` | `\28` |
| Closing parenthesis `)` | `\29` |
| Backslash `\` | `\5c` |
| NUL byte (`0x00`) | `\00` |

For example, if a user enters the exact string `lan*`, the appropriate equality filter is `(uid=lan\2a)`. Writing `(uid=lan*)` instead means **find all uids starting with `lan`**. Escaping a filter value is different from escaping a **DN** component: the two expression types have separate rules and must not be interchanged arbitrarily.

```java
// UNSAFE: input can alter the filter syntax.
String filter = "(uid=" + userInput + ")";
```

In Spring LDAP, you should use the filter builder API so the library handles value encoding:

```java
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;

AndFilter filter = new AndFilter();
filter.and(new EqualsFilter("objectClass", "inetOrgPerson"));
filter.and(new EqualsFilter("uid", userInput));

String encodedFilter = filter.encode();
// With userInput = "lan*", the * character is escaped as \2a.
```

Do not concatenate strings manually to construct conditions containing untrusted input. Attribute names, search base, and scope should also be selected or controlled on the application side; escaping **values** does not mean letting users arbitrarily choose every component of a query.

## 6. Using Filters with Spring Data LDAP and LdapTemplate

### 6.1. LdapTemplate: Programmatic Queries with LdapQueryBuilder

Spring LDAP provides `LdapQueryBuilder` to separate query components and safely encode search values. For example, finding the display name of entries whose `uid` matches the input exactly:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

public class PersonSearchService {
    private final LdapTemplate ldapTemplate;

    public PersonSearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findNamesByUid(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(query,
                (AttributesMapper<String>) attributes ->
                        (String) attributes.get("cn").get());
    }
}
```

Here `base("ou=people")` is interpreted in the context of the `LdapTemplate` LDAP configuration (which usually has a connection-level base DN). Both `.is(...)` conditions are **equality matches**, not substring patterns. The example assumes `inetOrgPerson` entries have the mandatory `cn` attribute per the schema; for other entry types, handle missing attributes before calling `.get()`.

If you need to restrict to `ONELEVEL` or `SUBTREE`, configure the search scope via the corresponding query API and test against your actual tree structure. Base, scope, and filter together determine the result set, so a valid filter can still return an empty list if the search base is wrong.

### 6.2. Spring Data LDAP Repositories: Querying by Mapped Attributes

With the repository model, an entity class maps LDAP attributes to Java fields; simple query methods can be derived from method names:

```java
import java.util.List;
import javax.naming.Name;
import org.springframework.data.ldap.repository.LdapRepository;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(base = "ou=people", objectClasses = {"inetOrgPerson"})
class Person {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;
    // Getters/setters or corresponding entity accessors.
}

interface PersonRepository extends LdapRepository<Person> {
    List<Person> findByUid(String uid);
}
```

`findByUid("lan")` expresses the intent to **match the `uid` attribute** of the entity within its mapped scope. Building the concrete filter is handled by the Spring Data LDAP layer. When you need complex nested Boolean expressions or fine-grained search base/scope control, consider `LdapTemplate` instead of forcing every query into repository method names. Verify query derivation capabilities against the Spring Data LDAP version you are using.

### 6.3. When to Choose Which Tool?

| Requirement | Appropriate Approach |
| --- | --- |
| Find an entry by `uid` or mapped attributes | Repository with field-based query methods |
| Combine AND/OR, presence, and flexible search base/scope | `LdapQueryBuilder` with `LdapTemplate` |
| Programmatically build a filter tree and obtain the encoded string | `EqualsFilter`, `AndFilter`, `OrFilter` classes in Spring LDAP |
| Queries driven by business configuration | Allowlist attribute names, operators, base, and scope; pass values only through safe APIs |

## 7. Common Pitfalls and How to Verify

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Invalid filter | Missing parentheses or `!` has multiple sub-filters | Check the expression tree and every pair of parentheses |
| Exact `uid` search returns multiple entries | Input contains an unescaped `*` so it becomes a substring match | Use an equality builder or `EqualsFilter` |
| Valid filter returns no results | Wrong search base, scope, or attribute name | Verify the DN, search scope, and schema |
| `>=`, `<=`, `~=` do not behave as expected | Server/schema does not support the corresponding matching rule | Verify the attribute definition and directory capabilities |
| Unexpected case sensitivity | LDAP matching rule differs from `String.equals` | Check the attribute's equality matching rule |
| Filter using `memberOf` returns no results | Attribute or group mechanism depends on the directory server | Check how the server stores group memberships |

When testing, verify both the filter **and** the search base/scope against a development or test directory. Record the input, encoded filter, DNs of expected entries, and actual results. If logging is required, avoid logging passwords or sensitive data in filters and returned attributes.

## 8. Self-Practice

**Exercise 1.** Write a filter that selects `inetOrgPerson` entries that have an email and `uid=lan`.

```ldap
(&(objectClass=inetOrgPerson)(mail=*)(uid=lan))
```

**Exercise 2.** A user enters `mai*anh` and wants to find `cn` **equal to that exact string**. Compare the two filters below:

```ldap
(cn=mai*anh)       # Substring: mai ... anh
(cn=mai\2aanh)    # Equality: the * character is part of the value
```

**Exercise 3.** Find entries with `objectClass=inetOrgPerson` and `ou` equal to `Engineering` or `QA`:

```ldap
(&(objectClass=inetOrgPerson)(|(ou=Engineering)(ou=QA)))
```

For each example, try changing the search base from `ou=people` to another branch and compare the results to clearly see the difference between the **filter condition** and the **searched data region**.

## 9. Key Takeaways

- An LDAP filter is an expression of the form `(...)`; combinations use `&`, `|`, and `!`, and sub-filters have their own parentheses.
- Equality, presence, substring, ordering, approximate, and extensible matches have distinct semantics; effectiveness depends on schema/matching rules.
- An unescaped `*` has special meaning; for values from input, use Spring LDAP builders/filter APIs to prevent injection.
- Spring Data LDAP repositories are convenient for queries on mapped attributes; `LdapTemplate` fits when you need detailed control over filters and search scope.

**Standards & References:** RFC 4515 (*Lightweight Directory Access Protocol (LDAP): String Representation of Search Filters*), RFC 4511 (*LDAP: The Protocol*), and the Spring LDAP / Spring Data LDAP documentation for your project's version.
