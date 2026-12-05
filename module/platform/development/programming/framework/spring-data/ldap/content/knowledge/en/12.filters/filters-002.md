# Equality, Negated Equality, Presence, and Absence Conditions

When querying an LDAP directory, choosing the right **search filter** determines which entries are returned. Four very common needs are **equality**, **negated equality**, **presence**, and **absence**. They look similar to comparisons in SQL, but have important differences: LDAP attributes can be multi-valued, filters use their own syntax, and the "not equal" operator has no direct `!=` symbol.

This lesson belongs to the **Filters** chapter of `SPRING_DATA_LDAP`. You will read LDAP syntax according to RFC 4515, understand filter evaluation in the entry/DN/objectClass model, and implement queries using `LdapTemplate` or Spring LDAP's safe filter-building components. The examples also connect to schemas, read permissions, and testing on a real directory.

## 1. Objectives

After this lesson, you will be able to:

1. Correctly write equality `(attr=value)`, negated equality `(!(attr=value))`, presence `(attr=*)`, and absence `(!(attr=*))` filters.
2. Distinguish between **"not equal to X"** and **"has a value and is not equal to X"**.
3. Predict results when an entry lacks an attribute or when an attribute has multiple values.
4. Combine `&`, `|`, and `!` to solve user search scenarios.
5. Write Spring LDAP queries with `LdapQueryBuilder` and the `EqualsFilter`, `PresentFilter`, `NotFilter`, and `AndFilter` classes.
6. Prevent LDAP injection, avoid confusing empty values with missing attributes, and verify results against schemas and ACLs.

## 2. Context: Searching User Entries

Suppose the directory has this branch:

~~~text
dc=example,dc=org
└── ou=people
    ├── uid=lan
    ├── uid=minh
    ├── uid=hoa
    └── uid=an
~~~

All four entries have `objectClass=inetOrgPerson`. Because it inherits from `person`, each entry must have `cn` and `sn`. They differ in their optional attributes:

| Entry (RDN) | `uid` | `mail` | `employeeType` |
| --- | --- | --- | --- |
| `uid=lan` | `lan` | `lan@example.org` | `staff` |
| `uid=minh` | `minh` | *Not present* | `contractor` |
| `uid=hoa` | `hoa` | `hoa@example.org` | `contractor` |
| `uid=an` | `an` | `an@example.org` | *Not present* |

In the table, "not present" means **the entry genuinely contains no value for that attribute**, rather than an empty string. Each entry also has a full DN, for example `uid=lan,ou=people,dc=example,dc=org`.

In an LDAP query, the **base DN** and **search scope** select the range of entries; the **filter** decides which entries match within that range. For example, if the base is `ou=people,dc=example,dc=org` with scope `ONELEVEL`, the filters below evaluate the four direct child entries.

## 3. LDAP Filter Syntax to Remember

RFC 4515 represents LDAP filters as parenthesized strings. Basic patterns:

| Purpose | LDAP Filter | Reading |
| --- | --- | --- |
| Equal to a value | `(uid=lan)` | The `uid` attribute matches `lan` per the matching rule. |
| Not equal to a value | `(!(employeeType=contractor))` | Negates the equality condition for `contractor`. |
| Presence | `(mail=*)` | The `mail` attribute exists and has a value. |
| Absence | `(!(mail=*))` | The `mail` attribute is absent. |
| Has a value and not equal | `(&(employeeType=*)(!(employeeType=contractor)))` | Has `employeeType`, and does not match `contractor`. |
| AND combination | `(&(objectClass=inetOrgPerson)(mail=*))` | Both is a person entry and has `mail`. |
| OR combination | `(|(uid=lan)(uid=hoa))` | Has `uid` equal to `lan` or `hoa`. |

### Logical Operators

~~~text
(&(A)(B))     A AND B
(|(A)(B))     A OR B
(!(A))        NOT A
~~~

In actual syntax, replace `(A)` and `(B)` with complete filters. LDAP **does not have a standard `!=` string operator**; wrap an equality condition with `!`.

Specifically:

- `(mail=*)` is a **presence filter**.
- `(mail=)` is an **equality filter with an empty assertion value**, not "missing mail". Depending on the schema, an empty value may be invalid or not stored.
- `(cn=Lan*)` is a **substring filter** using a wildcard, different from equality `(cn=Lan)`.
- `(cn=\2a)` searches for a value containing a literal `*` (escaped), whereas `(cn=*)` checks whether the attribute exists.

## 4. Equality Condition: `(attr=value)`

Example:

~~~ldap
(uid=lan)
~~~

Against the four sample entries, this condition returns `uid=lan`. For `mail`:

~~~ldap
(mail=lan@example.org)
~~~

The result is also `uid=lan`.

### Does "Equal" Mean Exact Byte-for-Byte String Comparison?

Not necessarily. Each attribute type in an **LDAP schema** can define an **equality matching rule**. That rule determines how comparison works: it may be case-insensitive or normalize whitespace according to the attribute's standard.

For example, `cn` often uses a string matching rule suited for personal names, while `uid` may use a different rule per the schema. Do not assume all comparisons are case-sensitive or automatically strip accents; verify the rule on the directory you are using.

### Multi-Valued Attributes

Suppose an entry contains:

~~~ldif
cn: Nguyen Thi Lan
cn: Lan Nguyen
~~~

The filter `(cn=Lan Nguyen)` **matches if at least one value** of `cn` satisfies the equality matching rule. Conversely, `(!(cn=Lan Nguyen))` matches only when the equality condition negates to TRUE, meaning no `cn` value matches under valid comparison conditions.

This matters when interpreting "not equal": **NOT equality** does not mean "there exists at least one value different from X". If an entry has both values X and Y, `(attr=X)` still matches, so `(!(attr=X))` does not match.

## 5. Negated Equality: Negating an Equality Condition

Requirement: find people who **do not have `employeeType=contractor`**.

~~~ldap
(!(employeeType=contractor))
~~~

On the sample data, the filter returns:

- `uid=lan` because `employeeType=staff`.
- `uid=an` because the `employeeType` attribute is missing, so equality with `contractor` does not match under normal conditions.

It does not return `uid=minh` or `uid=hoa` because both entries have the value `contractor`.

### Pitfall: "Not Equal to X" Can Include Entries Missing the Attribute

If the real requirement is **"employees with a declared employeeType that is not contractor"**, using NOT alone is insufficient. Add a presence condition:

~~~ldap
(&(employeeType=*)(!(employeeType=contractor)))
~~~

Then only `uid=lan` matches. `uid=an` is excluded because the attribute is missing.

Comparison:

| Filter | Result on sample data | Business meaning |
| --- | --- | --- |
| `(employeeType=contractor)` | `minh, hoa` | Is a contractor. |
| `(!(employeeType=contractor))` | `lan, an` | Does not match contractor, including entries missing the attribute in normal cases. |
| `(&(employeeType=*)(!(employeeType=contractor)))` | `lan` | Has a classification and is not a contractor. |
| `(!(employeeType=*))` | `an` | Employee type has not been declared. |

**Exception to understand:** LDAPv3 uses three-valued logic: **TRUE, FALSE, and Undefined**. If the server does not recognize an attribute, does not support a matching rule, or cannot evaluate a valid value, a condition can evaluate to **Undefined**. Negating Undefined remains Undefined, and the entry is not returned. Thus, the table interpretation assumes the attribute is in the schema, the matching rule is valid, and the server has the data/capability to evaluate it properly.

## 6. Presence Condition: `(attr=*)`

To find people who have an email:

~~~ldap
(mail=*)
~~~

The sample result is `lan, hoa, an`; `minh` is excluded because `mail` is absent.

To find only `inetOrgPerson` users who have an email:

~~~ldap
(&(objectClass=inetOrgPerson)(mail=*))
~~~

Scenarios requiring a presence condition:

- Checking whether a profile already has an email or phone number before displaying a contact button.
- Selecting entries that have `employeeNumber` before syncing to an HR system.
- Restricting a list to entries that have an attribute **required by business rules** even though it is `MAY` in the schema.

Note that `objectClass` is not an optional field in a valid LDAP entry. `(objectClass=inetOrgPerson)` filters entry types, while `(objectClass=*)` is usually unhelpful for finding incomplete profiles.

### Presence Differs from Non-Empty String Checks

Standard LDAP does not allow an entry to store attributes that are "present yet have no values at all" the way a JSON object has a key with a `null` value. An entry is only considered to have an attribute when it has a value under the LDAP data model. A presence condition does not check whether the value is business-valid: `(mail=*)` does not mean the email is well-formed, verified, or deliverable.

## 7. Absence Condition: `(!(attr=*))`

Requirement: list people who do not yet have an email recorded.

~~~ldap
(!(mail=*))
~~~

Result on sample data: `uid=minh`.

If you want to scope strictly to user entries:

~~~ldap
(&(objectClass=inetOrgPerson)(!(mail=*)))
~~~

Note that `!` sits **outside the entire presence filter**. Expressions like `(mail!=*)` or `(mail=!)` do not express "absent" in LDAP syntax.

### Absence ≠ Omitted from Search Results

A search might request only the `uid` attribute, causing the response to **omit `mail`** even though the entry actually has an email. Or an ACL might restrict read access to the attribute. Therefore, you cannot conclude an entry lacks `mail` merely because a Java object receives `null` or `ldapsearch` output does not display the email.

Presence filters are evaluated by the server against stored data and subject to server access controls. Visible results depend on schema, ACLs, and the Bind identity's permissions; test with the exact service account used by the application.

## 8. Summary Result Matrix

Using the dataset from section 2, assuming all attributes are supported by the schema and the search account has appropriate permissions.

| Filter | lan | minh | hoa | an |
| --- | :---: | :---: | :---: | :---: |
| `(uid=lan)` | ✓ | – | – | – |
| `(mail=*)` | ✓ | – | ✓ | ✓ |
| `(!(mail=*))` | – | ✓ | – | – |
| `(employeeType=contractor)` | – | ✓ | ✓ | – |
| `(!(employeeType=contractor))` | ✓ | – | – | ✓ |
| `(&(employeeType=*)(!(employeeType=contractor)))` | ✓ | – | – | – |
| `(&(mail=*)(!(mail=lan@example.org)))` | – | – | ✓ | ✓ |
| `(|(!(mail=*))(employeeType=contractor))` | – | ✓ | ✓ | – |

A ✓ means the entry is selected by the filter; a – means it is not. The order of entries returned by a search **is not guaranteed by default** unless an appropriate sorting mechanism is applied by the directory.

## 9. Hands-On Example Setup with LDIF

The entries in the table can be loaded into a test directory. Assume `dc=example,dc=org` already exists and the `inetOrgPerson` schema is loaded:

~~~ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
mail: lan@example.org
employeeType: staff

dn: uid=minh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: minh
cn: Tran Van Minh
sn: Tran
employeeType: contractor

dn: uid=hoa,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: hoa
cn: Le Thi Hoa
sn: Le
mail: hoa@example.org
employeeType: contractor

dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: Nguyen Van An
sn: Nguyen
mail: an@example.org
~~~

The account used to **load the LDIF** must have permission to add entries to the test branch. The **read/filter** account in the application can use fewer privileges. The DNs, domains, and profiles above are strictly for illustration; do not use real passwords or personal data.

Some servers require specific configuration to accept extended attributes; if loading `employeeType` fails, inspect the `inetOrgPerson` schema and attributes on the server before concluding the filter is wrong.

## 10. Testing the Four Filter Types with ldapsearch

Assume TLS and a read-only account `cn=svc-reader,ou=service,dc=example,dc=org` are configured:

### 10.1. Equality

~~~bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s one \
  "(uid=lan)" dn uid cn mail employeeType
~~~

Expected: `uid=lan`.

### 10.2. Not Contractor, with employeeType Present

~~~bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s one \
  "(&(employeeType=*)(!(employeeType=contractor)))" \
  dn uid employeeType
~~~

Expected: `uid=lan`. If you omit `(employeeType=*)`, `uid=an` would also be selected in this fixture.

### 10.3. Mail Present

~~~bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s one \
  "(mail=*)" dn uid mail
~~~

Expected: `lan, hoa, an`.

### 10.4. Mail Absent

~~~bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s one \
  "(!(mail=*))" dn uid
~~~

Expected: `uid=minh`.

The `-W` flag prompts for the password interactively instead of passing the password on the command line. `-s one` selects only direct child entries of the base DN. Before running real commands, configure a valid truststore/certificate for `ldapsearch`.

## 11. Building Conditions in Spring Data LDAP

The filter classes and builders below come from Spring LDAP and are used across the Spring Data LDAP ecosystem. When querying with `LdapTemplate`, the application does not need to manually translate filter syntax into the SearchRequest protocol.

### 11.1. LdapQueryBuilder: Equality, NOT, Presence, and Absence

~~~java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

// 1) uid equals the parameter value: (uid=<safe value>)
LdapQuery equal = LdapQueryBuilder.query()
        .base("ou=people")
        .searchScope(SearchScope.ONELEVEL)
        .where("uid").is(uid);

// 2) not equal to contractor: (!(employeeType=contractor))
LdapQuery notEqual = LdapQueryBuilder.query()
        .base("ou=people")
        .where("employeeType").not().is("contractor");

// 3) has mail: (mail=*)
LdapQuery hasMail = LdapQueryBuilder.query()
        .base("ou=people")
        .where("mail").isPresent();

// 4) does not have mail: (!(mail=*))
LdapQuery missingMail = LdapQueryBuilder.query()
        .base("ou=people")
        .where("mail").not().isPresent();

// 5) has employeeType and is not contractor:
// (&(employeeType=*)(!(employeeType=contractor)))
LdapQuery knownNonContractor = LdapQueryBuilder.query()
        .base("ou=people")
        .where("employeeType").isPresent()
        .and("employeeType").not().is("contractor");
~~~

`.is(...)` creates equality; `.not()` negates the **next condition**; `.isPresent()` creates presence. Combining `.isPresent().and("employeeType").not().is("contractor")` accurately expresses "not equal and declared".

**Do not pass an entire client-supplied filter expression into `.filter(String)`.** The input variable `uid` above is the **value of a single comparison**, which Spring LDAP encodes as a filter value; the application should still validate it against username rules. For complex expressions, use the builder or `Filter` classes.

### 11.2. Composing Filters as Objects

Spring LDAP also provides `EqualsFilter`, `PresentFilter`, `NotPresentFilter`, `NotFilter`, `AndFilter`, and `OrFilter`:

~~~java
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.filter.Filter;
import org.springframework.ldap.filter.NotFilter;
import org.springframework.ldap.filter.NotPresentFilter;
import org.springframework.ldap.filter.PresentFilter;

// Has employeeType and is not contractor
AndFilter knownNonContractor = new AndFilter();
knownNonContractor.and(new PresentFilter("employeeType"));
knownNonContractor.and(
        new NotFilter(new EqualsFilter("employeeType", "contractor"))
);
String ldapFilter = knownNonContractor.encode();

// Does not have mail
Filter noMail = new NotPresentFilter("mail");
String missingMailFilter = noMail.encode();

// Has mail
Filter withMail = new PresentFilter("mail");
String presentMailFilter = withMail.encode();
~~~

The corresponding encoded strings:

~~~text
(&(employeeType=*)(!(employeeType=contractor)))
(!(mail=*))
(mail=*)
~~~

When you also need `objectClass=inetOrgPerson` to restrict the entry type:

~~~java
AndFilter filter = new AndFilter();
filter.and(new EqualsFilter("objectClass", "inetOrgPerson"));
filter.and(new PresentFilter("mail"));

LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .countLimit(100)
        .filter(filter);
~~~

With `LdapQueryBuilder`, `.filter(Filter)` is the way to supply a complete filter object. Do not mix `.filter(...)` with `.where(...)` chains in the same query builder after specifying a filter, as they are mutually exclusive ways to build a filter.

### 11.3. Directory Search Service Example

Suppose `spring.ldap.base=dc=example,dc=org`, and Spring Boot has configured `LdapTemplate` with a read-only service account and a TLS connection:

~~~java
import java.util.List;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

@Service
public class PeopleFilterService {

    private final LdapTemplate ldapTemplate;

    public PeopleFilterService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        LdapQuery query = baseQuery()
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return listUids(query);
    }

    public List<String> findWithEmail() {
        LdapQuery query = baseQuery()
                .where("objectClass").is("inetOrgPerson")
                .and("mail").isPresent();

        return listUids(query);
    }

    public List<String> findWithoutEmail() {
        LdapQuery query = baseQuery()
                .where("objectClass").is("inetOrgPerson")
                .and("mail").not().isPresent();

        return listUids(query);
    }

    public List<String> findKnownNonContractors() {
        LdapQuery query = baseQuery()
                .where("objectClass").is("inetOrgPerson")
                .and("employeeType").isPresent()
                .and("employeeType").not().is("contractor");

        return listUids(query);
    }

    private LdapQueryBuilder baseQuery() {
        return LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.ONELEVEL)
                .countLimit(100)
                .timeLimit(3000);
    }

    private List<String> listUids(LdapQuery query) {
        return ldapTemplate.search(
                query,
                (ContextMapper<String>) context ->
                        ((DirContextOperations) context)
                                .getStringAttribute("uid")
        );
    }
}
~~~

With the LDIF dataset in section 9, you expect:

| Method | Result (order unspecified) |
| --- | --- |
| `findByUid("lan")` | `["lan"]` |
| `findWithEmail()` | `["lan", "hoa", "an"]` |
| `findWithoutEmail()` | `["minh"]` |
| `findKnownNonContractors()` | `["lan"]` |

In the example, `uid` is always present in the fixture and readable by the service account. Against a real directory, handle unreturned attributes, multi-valued data, or entries violating business conventions. Do not treat a `null` read by a mapper as proof that an attribute has been deleted.

### 11.4. When to Use a Repository?

Spring Data LDAP repositories are suitable for operations on mapped entries/attributes (such as finding a person by `uid`). However, for composite filters involving `NOT`, presence, absence, and scope restrictions, `LdapTemplate` with `LdapQueryBuilder` makes the **meaning of the expression** and search scope explicit.

Do not try to use a repository method to fetch all entries and filter them in Java for a large directory: doing so shifts filtering overhead to the application, tends to read excessive attributes, and can bypass server-enforced ACLs or limits.

## 12. Safe Filter Escaping per RFC 4515

A common mistake is concatenating user-supplied values directly into a filter:

~~~java
// DO NOT use with untrusted input:
String unsafe = "(uid=" + userInput + ")";
~~~

If `userInput` contains special characters like `*`, `(`, or `)`, the filter structure can be altered or changed from equality to wildcard/presence. Characters that must be escaped in an **LDAP filter value** include:

| Input character | Escaped representation in LDAP filter |
| --- | --- |
| Asterisk `*` | `\2a` |
| Opening parenthesis `(` | `\28` |
| Closing parenthesis `)` | `\29` |
| Backslash `\` | `\5c` |
| NUL byte | `\00` |

For example, a `uid` containing a literal asterisk must be represented as `(uid=lan\2a)` to match the literal value `lan*`; `(uid=lan*)` is a substring filter instead. When using `EqualsFilter("uid", input)` or `.where("uid").is(input)`, the library provides safe value encoding.

### Be Careful with Attributes, DNs, and Wildcards

- **Filter values**: use builders/filter classes to escape; never concatenate directly.
- **Attribute names**: never accept arbitrary names from clients; map against an allowlist of attributes such as `uid`, `mail`, and `employeeType`.
- **DNs**: have their own escaping rules (RFC 4514), distinct from filter escaping; use `LdapNameBuilder` or DN APIs.
- **Wildcards**: only use them intentionally in substring searches when required by business logic, and control the wildcard placement on the application side.

Note that `LdapQueryBuilder.filter(String)` **does not automatically escape** arbitrary filter strings. If you need to pass parameters into a filter template, consider `.filter(String, Object...)` or build `Filter` objects; avoid letting clients define the full expression.

## 13. Three-Valued Logic and Result Boundaries

A filter can evaluate to **TRUE**, **FALSE**, or **Undefined**, unlike standard Java Boolean operators. LDAP selects an entry only when the filter evaluates to TRUE; FALSE and Undefined entries are omitted from search results.

~~~mermaid
flowchart TD
    A["Evaluate filter on an entry"] --> B{"Result"}
    B -->|"TRUE"| C["Entry eligible to be returned (subject to ACLs)"]
    B -->|"FALSE"| D["Do not select entry"]
    B -->|"Undefined"| D
    E["NOT(TRUE)"] --> F["FALSE"]
    G["NOT(FALSE)"] --> H["TRUE"]
    I["NOT(Undefined)"] --> J["Undefined"]
~~~

Some causes of an Undefined result:

- The server does not recognize the attribute type in the filter.
- The attribute has no suitable matching rule for the requested comparison.
- The assertion value violates the matching rule syntax or the server cannot perform the filter evaluation.

Consequently, `(!(unknownAttribute=x))` is **not guaranteed** to return every entry. In practice, use attributes defined in the schema, test filters against your target LDAP server, and distinguish "no match" from configuration/syntax errors or permission limits.

## 14. Security and Performance in Production Applications

These filters are often used to look up user profiles, groups, service accounts, and potentially sensitive data.

- Connect to the LDAP server over **LDAPS** or **StartTLS established before Bind**; verify certificates and hostnames.
- Bind with an account that only has Search permission and read access to the attributes the application truly needs; never assume API callers are authorized to read all entries.
- Constrain **base DN**, **scope**, **size limit**, and **time limit**. Filters like `(!(attr=value))` or `(!(attr=*))` can match large scopes, especially near the directory root.
- For leading-wildcard or NOT filters, inspect indexes, query plans, and server performance; optimization details depend on the directory server.
- When exposing search via a REST API, enforce separate HTTP authentication/authorization, rate-limit requests, sanitize returned data, and never log passwords or private data.
- For multi-valued attributes, do not rewrite server filter logic as `Objects.equals()` on a single retrieved string.
- Do not infer "no email" from a response with omitted attributes or missing permissions; verify with a search filter and the server's ACL behavior.

## 15. Practice Exercises

**Exercise 1 — Predict the results.** Using the table in section 2, identify the matching entries for these filters:

~~~ldap
(!(mail=*))
(&(mail=*)(!(uid=hoa)))
(|(employeeType=staff)(employeeType=contractor))
(&(objectClass=inetOrgPerson)(!(employeeType=contractor)))
~~~

Answers to self-check (order unspecified):

1. `minh`.
2. `lan, an`.
3. `lan, minh, hoa`.
4. `lan, an`.

**Exercise 2 — Write matching filters.** Create filters for these requirements:

| Requirement | Filter |
| --- | --- |
| Find users with `uid=hoa` | `(&(objectClass=inetOrgPerson)(uid=hoa))` |
| Find users who have an email | `(&(objectClass=inetOrgPerson)(mail=*))` |
| Find users without an email | `(&(objectClass=inetOrgPerson)(!(mail=*)))` |
| Find users who have `employeeType` and are not contractors | `(&(objectClass=inetOrgPerson)(employeeType=*)(!(employeeType=contractor)))` |

**Exercise 3 — Verify on a directory.** Load the entries from section 9 into a test directory, run the four `ldapsearch` commands in section 10, and compare against the matrix in section 8. Try removing `employeeType` from the `lan` entry and re-running the two "not contractor" filters to observe the difference. Do not run experiments on live HR data.

**Exercise 4 — Test Spring LDAP.** Write an integration test calling each method of `PeopleFilterService`, comparing the set of returned `uid`s rather than relying on order. Add a test case `findByUid("a*)(uid=*)")` and verify it does not broaden the search scope; add a case `findByUid("")` that must be rejected at the application layer.

### Suggested Test Matrix

| Case | What to Verify |
| --- | --- |
| Valid and nonexistent equality values | `uid=lan` returns one entry; `uid=nonexistent` returns no results. |
| Not equal when attribute exists | `(!(employeeType=contractor))` may include entries missing `employeeType`. |
| Not equal requiring attribute presence | `(&(employeeType=*)(!(employeeType=contractor)))` excludes entries missing the attribute. |
| Presence / absence | `(mail=*)` and `(!(mail=*))` partition the fixture into the right two groups. |
| Invalid schema attribute name | Do not assume NOT returns everything; handle Unknown/Undefined properly. |
| Value with special filter characters | Query builder escapes the data without broadening the condition. |
| Service account lacks read permission | Results match server policy without leaking restricted data. |
| Unbounded search scope | Configure base/scope to avoid querying beyond the intended business branch. |

## 16. Self-Review Questions

1. Why is `(uid=lan)` an equality filter while `(uid=lan*)` is not?
2. Does LDAP directly support `(employeeType!=contractor)`? What is the correct syntax?
3. When does `(!(employeeType=contractor))` select an entry that lacks `employeeType`?
4. Write a filter requiring "has mail and mail is not lan@example.org".
5. How do `(mail=)` and `(!(mail=*))` differ?
6. How do multi-valued attributes affect equality and NOT conditions?
7. Why does `NOT Undefined` not become TRUE?
8. In `LdapQueryBuilder`, which methods are used for presence and absence?
9. Why does missing `mail` in Java data not automatically prove an entry lacks `mail`?
10. What safeguards should be applied before allowing users to search a directory via a REST API?

**Key Takeaways:** equality uses `(attr=value)`; "not equal" uses `(!(attr=value))`; presence uses `(attr=*)`; absence uses `(!(attr=*))`. In particular, if the requirement is **"has the attribute and its value is not X"**, use `(&(attr=*)(!(attr=X)))`. In Spring Data LDAP, prefer builder/filter classes with proper escaping and always test against your directory's schema and ACLs.

### References

- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511): SearchRequest, filters, and three-valued logic (section 4.5.1).
- [RFC 4515 — String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): filter syntax, presence, NOT, AND/OR, and value escaping.
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): entries, schema, and matching rules.
- [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html): `is`, `not`, `isPresent`, and combining operators.
- [Spring LDAP — Filter API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/filter/package-summary.html): `EqualsFilter`, `PresentFilter`, `NotPresentFilter`, `NotFilter`, `AndFilter`, and `OrFilter`.
