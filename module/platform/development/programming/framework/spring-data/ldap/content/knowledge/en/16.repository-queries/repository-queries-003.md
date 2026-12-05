# Combining Conditions with And, Or, and Negation

In **Spring Data LDAP**, repository queries often filter by more than one attribute. For instance, an account management application may need to find people with **surname Nguyen and given name An**, people with **surname Nguyen or given name An**, or people with **surname Nguyen who do not use a blocked email address**. These conditions correspond to the three logical operators **AND**, **OR**, and **NOT** in LDAP filters.

This lesson in the **Repository Queries** chapter explains how to express logical operators in LDAP filters, how to write **derived query methods** on `LdapRepository`, and when to switch to `LdapTemplate` to control condition grouping. You will also see the roles of DN, `objectClass`, schema, filter escaping, search scope, access control, and directory testing.

## 1. Setting Up an LDAP Model for the Examples

Suppose the directory has base DN `dc=example,dc=org` and entries under `ou=people`:

```text
dc=example,dc=org
└── ou=people
    ├── uid=u1001  → sn=Nguyen, givenName=An,   mail=an@example.org
    ├── uid=u1002  → sn=Nguyen, givenName=Binh, mail=binh@example.org
    ├── uid=u1003  → sn=Tran,   givenName=An,   mail=blocked@example.org
    ├── uid=u1004  → sn=Tran,   givenName=Chi,  mail=chi@example.org
    └── uid=u1005  → sn=Le,     givenName=An,   mail=(none)
```

Example of a valid entry under the `inetOrgPerson` schema:

```ldif
dn: uid=u1001,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: u1001
cn: An Nguyen
sn: Nguyen
givenName: An
mail: an@example.org
```

Here, the **DN (Distinguished Name)** locates the entry in the LDAP tree; `sn`, `givenName`, and `mail` are attributes whose names and matching rules are defined by the **schema**. `objectClass` describes the entry type and which attributes are required or allowed. An attribute may be multi-valued; text matching, case sensitivity, and whitespace handling also depend on the directory's **matching rules**.

To avoid ambiguity when interpreting results, the tables below use this hypothetical dataset with standard equality matching rather than relying on special matching configurations.

## 2. LDAP Filters Have Their Own Logical Syntax

LDAP does not use SQL syntax like `WHERE a = ? AND b = ?`. An LDAP search filter according to RFC 4515 can express:

| Intent | LDAP Filter | Meaning |
|---|---|---|
| Surname is Nguyen | `(sn=Nguyen)` | Equality match on attribute `sn` |
| Surname Nguyen **and** given name An | `(&(sn=Nguyen)(givenName=An))` | Both conditions hold |
| Surname Nguyen **or** given name An | `(\|(sn=Nguyen)(givenName=An))` | At least one condition holds |
| **Not** surname Nguyen | `(!(sn=Nguyen))` | Negates the match result |
| Has `mail` attribute | `(mail=*)` | Presence filter |
| Email is not the blocked value, and must exist | `(&(mail=*)(!(mail=blocked@example.org)))` | Combines presence with NOT |

Special symbols:

- **`&`**: AND, placed inside an enclosing pair of parentheses wrapping the whole condition group.
- **`|`**: OR, likewise wrapping one or more sub-filters.
- **`!`**: NOT, negating **a single sub-filter** (which itself can be an entire AND/OR group).
- **`(...)`**: each sub-filter is always enclosed in parentheses.

Never drop parentheses and write `(sn=Nguyen)&(givenName=An)`: that is not a valid LDAP filter. In particular, the `|` symbol for OR sits **inside the filter**; it is not a shell pipe operator.

## 3. AND: All Conditions Must Match

The requirement "find people with **both surname Nguyen and given name An**" corresponds to:

```ldap
(&(sn=Nguyen)(givenName=An))
```

With the sample dataset, only `u1001` satisfies both conditions:

| Entry | `sn=Nguyen` | `givenName=An` | AND |
|---|---|---|---|
| u1001 | True | True | **Match** |
| u1002 | True | False | No match |
| u1003 | False | True | No match |
| u1004 | False | False | No match |
| u1005 | False | True | No match |

AND can combine multiple conditions, such as:

```ldap
(&(objectClass=inetOrgPerson)(sn=Nguyen)(givenName=An))
```

Here, the `objectClass` condition narrows results to the appropriate entry type. The schema and Spring LDAP's `@Entry` may supply class constraints in certain ODM calls; when analyzing actual queries, inspect the final filter executed by the data access layer.

## 4. OR: Only One Condition Needs to Match

The requirement "find people with **surname Nguyen or given name An**" has the filter:

```ldap
(|(sn=Nguyen)(givenName=An))
```

With the sample data:

| Entry | Surname Nguyen? | Given name An? | OR |
|---|---|---|---|
| u1001 | True | True | **Match** |
| u1002 | True | False | **Match** |
| u1003 | False | True | **Match** |
| u1004 | False | False | No match |
| u1005 | False | True | **Match** |

An entry matching **both OR branches** is still returned as **one result entry in the same LDAP search**, without automatically producing duplicate records. If an application runs **two separate queries** and merges lists manually, then it must actively deduplicate by an appropriate identifier, usually the DN or an agreed directory identifier.

OR with multiple conditions:

```ldap
(|(sn=Nguyen)(sn=Tran)(sn=Le))
```

Limit the number of OR branches and search scope according to real business needs; overly broad OR expressions can return many entries and increase directory load.

## 5. NOT: Negating a Condition and Beware of Missing Attributes

The requirement "does not have surname Nguyen" can be written as:

```ldap
(!(sn=Nguyen))
```

With valid `inetOrgPerson` entries in the example, `sn` is a required attribute inherited from `person`, so the expected results are `u1003`, `u1004`, and `u1005`.

A case requiring more caution is `mail`, because it may be absent:

```ldap
(!(mail=blocked@example.org))
```

This is the **negation of matching `mail=blocked@example.org`**, which is not synonymous with "the entry must have an email and its email differs from the blocked value." Under typical matching behavior, an entry **without `mail`** can also be selected by the negation. If business logic requires an email to be present, explicitly include the presence condition:

```ldap
(&(mail=*)(!(mail=blocked@example.org)))
```

Negation in LDAP operates according to directory filter evaluation rules, including undefined cases when schema/matching rules or access permissions are not met. Therefore, for optional attributes, **test the missing-attribute case** against your actual LDAP server instead of reasoning mechanically from `!=` in Java/SQL.

Do not write `(mail!=blocked@example.org)` instead of NOT: that is not standard LDAP filter equality negation syntax.

## 6. Defining an ODM Entity for Repositories

In Spring Data LDAP, repositories work with Java objects through Spring LDAP's ODM (**Object–Directory Mapping**). Example entity:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class DirectoryPerson {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "givenName")
    private String givenName;

    @Attribute(name = "mail")
    private String email;

    public DirectoryPerson() {}

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }
    public String getSurname() { return surname; }
    public void setSurname(String surname) { this.surname = surname; }
    public String getGivenName() { return givenName; }
    public void setGivenName(String givenName) { this.givenName = givenName; }
    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
```

Key points to remember:

- `@Id` is a DN of type `javax.naming.Name`, different from JPA's `@Id`. The DN can change if the entry's RDN is renamed or it moves to another OU.
- `@Attribute(name = "sn")` maps the Java property `surname` to the LDAP attribute `sn`; the property name in derived methods is **`Surname`**, not `Sn`, unless the entity declares a `sn` property.
- `@Entry` describes expected `objectClass` values and relative base; it does **not** create schemas or grant read/write permissions.
- Repositories use the `LdapContextSource` configuration; the context base and ODM base must align consistently with actual DNs.

Assume the application has configured connections and repository scanning, for instance with `LdapContextSource` base `dc=example,dc=org`. Sample data must be created in a test directory with appropriate schema and ACLs.

## 7. Combining Conditions with And, Or, and Not in Derived Query Methods

With Spring Data LDAP, certain queries can be **derived from method names** without writing manual filters:

```java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    // sn=Nguyen AND givenName=An
    List<DirectoryPerson> findBySurnameAndGivenName(
            String surname, String givenName);

    // sn=Nguyen OR givenName=An
    List<DirectoryPerson> findBySurnameOrGivenName(
            String surname, String givenName);

    // NOT (sn=Nguyen)
    List<DirectoryPerson> findBySurnameNot(String surname);
}
```

The part after `findBy` is parsed against **entity properties**: `Surname` → `surname` → `sn`, and `GivenName` → `givenName`. `And`, `Or`, and `Not` express how conditions are combined or negated; Spring Data LDAP translates them into corresponding LDAP filters using keywords **supported by the version in use**.

Example calls:

```java
List<DirectoryPerson> exact =
        repository.findBySurnameAndGivenName("Nguyen", "An");

List<DirectoryPerson> either =
        repository.findBySurnameOrGivenName("Nguyen", "An");

List<DirectoryPerson> others =
        repository.findBySurnameNot("Nguyen");
```

With the hypothetical data and `ou=people` search scope, expected results are:

| Query Method | Expected UIDs |
|---|---|
| `findBySurnameAndGivenName("Nguyen", "An")` | `u1001` |
| `findBySurnameOrGivenName("Nguyen", "An")` | `u1001`, `u1002`, `u1003`, `u1005` |
| `findBySurnameNot("Nguyen")` | `u1003`, `u1004`, `u1005` |

**Two API notes:**

1. Query derivation only supports operators implemented by **Spring Data LDAP in the version you are using**; the keyword set may not match Spring Data JPA completely. Verify that query methods initialize properly in the repository and execute as expected against a test directory. If a keyword or combination is unsupported, use `LdapTemplate` with a filter builder.
2. Filters shown in the tables are **logical** descriptions. Actual filters may include ODM `objectClass`/base conditions and escaping/normalization; do not assume these exact byte strings are what the repository sends.

## 8. Operator Precedence and Grouping: Avoiding Wrong Derivations

Suppose business requirements ask for:

> People with **(surname Nguyen or given name An)** and **non-blocked email**.

Expected expression:

```text
(A OR B) AND NOT C
A = (sn=Nguyen)
B = (givenName=An)
C = (mail=blocked@example.org)
```

Full LDAP filter:

```ldap
(&(|(sn=Nguyen)(givenName=An))(!(mail=blocked@example.org)))
```

With the sample dataset, OR filtering yields `u1001, u1002, u1003, u1005`; applying NOT on the blocked email removes `u1003` and keeps `u1001, u1002, u1005`. If an email is required to exist, add `(mail=*)`, which also excludes `u1005`.

Do not read `findBySurnameOrGivenNameAndEmailNot(...)` and assume it means `(Surname OR GivenName) AND NOT Email`. Derived query parser rules and AND/OR precedence can produce a different logical filter than intended, such as `A OR (B AND NOT C)`. When an expression has **multiple parenthesized groups or mixes AND and OR**, write explicit groups using `LdapTemplate` or another library-supported query mechanism and test the resulting filter.

### Negating One Condition vs. Negating a Whole Group

These two filters are not equivalent:

```ldap
(&(sn=Nguyen)(!(givenName=An)))
```

This means `sn=Nguyen AND NOT(givenName=An)`: result `u1002`.

```ldap
(!(&(sn=Nguyen)(givenName=An)))
```

This means `NOT(sn=Nguyen AND givenName=An)`: with the sample data, everyone **except `u1001`** can match. The negated group changed the scope of NOT.

De Morgan's two laws help you double-check:

```text
NOT (A AND B)  is equivalent to  (NOT A) OR (NOT B)
NOT (A OR B)   is equivalent to  (NOT A) AND (NOT B)
```

Keep in mind that classical logic rules should be checked against LDAP filter semantics in undefined evaluation cases; with populated attributes and standard equality, they behave intuitively as shown.

## 9. Using LdapTemplate to Group Complex Filters

`LdapTemplate` fits when a query needs **explicit parenthesized grouping**, presence conditions, multiple `objectClass` constraints, or custom search base/scope. Spring LDAP provides filter builders such as `AndFilter`, `OrFilter`, `NotFilter`, `EqualsFilter`, and `PresentFilter`.

Example query for **`(sn=Nguyen OR givenName=An) AND mail exists AND NOT(mail=blocked@example.org)`**:

```java
import java.util.List;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.filter.NotFilter;
import org.springframework.ldap.filter.OrFilter;
import org.springframework.ldap.filter.PresentFilter;
import org.springframework.ldap.query.LdapQuery;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class DirectoryPersonSearch {
    private final LdapTemplate ldapTemplate;

    public DirectoryPersonSearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<DirectoryPerson> findEligible(
            String surname, String givenName, String blockedEmail) {

        OrFilter nameGroup = new OrFilter();
        nameGroup.or(new EqualsFilter("sn", surname));
        nameGroup.or(new EqualsFilter("givenName", givenName));

        AndFilter all = new AndFilter();
        all.and(new EqualsFilter("objectClass", "inetOrgPerson"));
        all.and(nameGroup);
        all.and(new PresentFilter("mail"));
        all.and(new NotFilter(
                new EqualsFilter("mail", blockedEmail)));

        LdapQuery ldapQuery = query()
                .base("ou=people")
                .filter(all);

        return ldapTemplate.find(ldapQuery, DirectoryPerson.class);
    }
}
```

In this example:

1. `nameGroup` uses `OrFilter` to build `(|(sn=...)(givenName=...))`.
2. `all` uses `AndFilter` to wrap the name group, entry type constraint, presence check, and negation.
3. `NotFilter` negates only `(mail=blockedEmail)`, not the whole name group.
4. `query().base("ou=people")` starts searching at the branch relative to the `LdapContextSource` base DN, assumed to be `dc=example,dc=org`.
5. `ldapTemplate.find(ldapQuery, DirectoryPerson.class)` uses ODM to map matching entries to `DirectoryPerson`.

**`EqualsFilter` escapes special characters in values according to LDAP filter syntax.** Never concatenate strings like `"(&(sn=" + surname + ")...)"` from user input. When passing attribute names to builders, use **fixed/whitelisted attribute names** like `sn`, `givenName`, and `mail`; do not let external input pick arbitrary attributes or filter syntax.

This code assumes compatible Spring LDAP/Spring Data LDAP dependencies and a test directory containing the entries/schema shown above. Across library versions, check API signatures, base/scope resolution, and search result handling in your target environment.

## 10. Keeping Filters Safe Against LDAP Injection

LDAP filters have control characters such as asterisk `*`, parentheses `(` `)`, backslash `\`, and NUL. If raw input is concatenated directly into a filter:

```java
// WRONG: external data can alter the LDAP filter syntax.
String rawFilter = "(sn=" + userInput + ")";
```

For example, if a user enters a value containing `*` or `)`, the filter may expand unintentionally or become syntactically invalid. Pass **values** through APIs that know how to escape them:

```java
// Query with LdapQueryBuilder:
LdapQuery safeQuery = query()
        .base("ou=people")
        .where("sn").is(userInput);

// Or build the filter explicitly:
EqualsFilter safeFilter = new EqualsFilter("sn", userInput);
```

Derived query methods also treat parameters as query values; never turn input into part of a method name or build dynamic raw filters. **Business** AND/OR/NOT operators must be decided by your code. If clients send optional filter criteria, parse them into an allowed structure (e.g., only three fields and valid operators) before constructing a filter.

**DN escaping differs from filter escaping.** To look up an entry by DN, construct the DN with `LdapNameBuilder` rather than assembling RDNs with `EqualsFilter`. Conversely, never embed an unescaped DN directly into a raw filter string.

## 11. Correct Results Also Depend on Base, Scope, Schema, and Permissions

Even a logically correct expression can return empty or incomplete results. Before suspecting AND/OR/NOT, check:

| Factor | Impact | How to Verify |
|---|---|---|
| **Base DN** | Searches only within the selected directory subtree | Compare `spring.ldap.base`, `@Entry(base=...)`, and actual DNs |
| **Search scope** | `ONELEVEL` differs from `SUBTREE`; entries in child OUs may be skipped | Run tests per scope on a known tree |
| **objectClass** | Only entries of matching types are selected | Inspect `@Entry` and the entry's actual schema |
| **Attribute name** | Java `surname` maps to LDAP `sn` | Check `@Attribute`/metadata |
| **Matching rule** | Equality and substring semantics depend on syntax/schema | Test uppercase/lowercase, accents, and special characters |
| **Multi-valued/missing attributes** | Equality or negation may match unexpectedly | Test presence/absence of attributes and multi-valued cases |
| **ACLs** | Bind account may lack read access to entries/attributes | Test using the exact service account in use |
| **Server limits** | Size/time limits or paging truncate results | Check error codes, entry counts, paging, and access logs |

Do not assume NOT returns "all remaining users in the system": it applies only within the **current search scope**, matching entry types, and data the directory allows inspecting.

For example, `(!(sn=Nguyen))` with search base `ou=people` cannot find entries in `ou=contractors` if that branch is outside the scope. When moving users between OUs, their DNs change; the application should review base/scope and identity policies rather than arbitrarily changing filters.

## 12. Performance of Combined Conditions

Logically, AND expressions usually narrow down the result set while OR can broaden it. However, actual latency depends on **attribute indexes**, search base, schema, entry count, multi-valued attribute sizes, execution plans, and the LDAP server's optimizer.

| Filter Type | What to Measure or Consider |
|---|---|
| AND with selective attributes | Are `uid`, `sn`, or `mail` properly indexed? |
| Multi-branch OR | How many branches are there; does it scan or return too many entries? |
| NOT or NOT over a broad subtree | Is the result too large? Should positive `objectClass`/OU constraints be added? |
| Presence `(mail=*)` | How many entries contain this attribute? |
| Multi-valued filters | Are there high processing costs, return limits, or server-specific behaviors? |

Do not enforce a rule that "AND is always faster than OR" across all LDAP servers. Measure **p95/p99 latency**, actual LDAP search counts, returned entry counts, error rates, and throughput under realistic data/load. When using repositories, one method call is one logical Java operation; with paging, referrals, or retries, the underlying LDAP protocol operation count may differ.

To read sensitive data and measure performance under realistic operating conditions, use **LDAPS/StartTLS with certificate verification**, a least-privilege bind account, sensible timeouts, and PII-masked logs. Never disable TLS or grant LDAP admin privileges just to make benchmarks "easier to run."

## 13. Testing AND, OR, and NOT Against a Directory

Reading method names and visually inspecting filters is not enough. Run integration tests against an **LDAP directory** whose schema and matching rules resemble the target environment; an embedded/test directory can be used where appropriate. At minimum, include entries matching both conditions, only one condition, neither condition, and missing optional attributes.

| Test Case | Filter / Method | Expected Result on Sample Data |
|---|---|---|
| Basic AND | `(&(sn=Nguyen)(givenName=An))` | `u1001` |
| Basic OR | `(|(sn=Nguyen)(givenName=An))` | `u1001, u1002, u1003, u1005` |
| NOT on required `sn` | `(!(sn=Nguyen))` | `u1003, u1004, u1005` |
| AND NOT | `(&(sn=Nguyen)(!(givenName=An)))` | `u1002` |
| OR then AND NOT | `(&(|(sn=Nguyen)(givenName=An))(!(mail=blocked@example.org)))` | `u1001, u1002, u1005` under typical assumptions |
| Require `mail` present | `(&(|(sn=Nguyen)(givenName=An))(mail=*)(!(mail=blocked@example.org)))` | `u1001, u1002` |
| Negate entire AND | `(!(&(sn=Nguyen)(givenName=An)))` | All sample entries except `u1001` |
| Special-character input | Repository parameter or `EqualsFilter` with `*`, `)`, `\` | Does not alter filter syntax tree; no LDAP injection |
| Different OU/base | Move entry outside `ou=people` | Results change according to configured search scope |
| Restricted permissions | Read-only account with limited ACLs | Handles permission and data differences per policy |

**Testing parser differences:** if you write a derived method combining `And`, `Or`, and `Not`, run a test case that distinguishes `(A OR B) AND NOT C` from `A OR (B AND NOT C)`. If the result does not match your intent, switch to an explicitly grouped filter via `LdapTemplate`. Avoid writing tests whose fixture entries happen to yield the same list for both expressions.

When testing, do not just assert counts; verify exact lists of DNs/UIDs. If possible, inspect the filter/operation at the LDAP server to confirm it queries the right base, entry type, and operators. **Never use real user data** in example test suites.

## 14. Practice Exercise

Suppose an organization needs to find accounts in `ou=people` satisfying:

> (Surname `Nguyen` **or** given name `An`), **does not have** email `blocked@example.org`, and **must have** the `mail` attribute.

Answer the following:

1. What is the full LDAP filter with grouping parentheses?
2. Given the dataset `u1001` through `u1005`, which entries should be returned?
3. Why might `findBySurnameOrGivenNameAndEmailNot(...)` express a different condition than required?
4. When should you choose an `LdapRepository` derived method vs. `LdapTemplate` with `AndFilter`/`OrFilter`/`NotFilter`?
5. What happens if the application searches under `ou=contractors` instead of `ou=people`, even with the correct filter?
6. How do you test that an input containing `*` or `)` does not alter the filter structure?

**Reference Answer:**

```ldap
(&(|(sn=Nguyen)(givenName=An))(mail=*)(!(mail=blocked@example.org)))
```

The expected results are `u1001` and `u1002`. `u1003` is excluded by the blocked email; `u1005` lacks an email; `u1004` does not match the OR group. Filters must run against the right search base and schema. Using a filter builder provides explicit logical grouping and escapes user-supplied values.

## 15. Takeaways

- **AND**: `(&(A)(B))`; **OR**: `(|(A)(B))`; **NOT**: `(!(A))`. Here `A` and `B` represent **sub-filters**, not literal letters sent to LDAP.
- With `LdapRepository`, simple logical queries can be derived from method names like `findBySurnameAndGivenName`, `findBySurnameOrGivenName`, and `findBySurnameNot` when supported by your library version.
- When `(A OR B) AND NOT C` is needed, express **explicit parenthesized grouping** using `AndFilter`, `OrFilter`, and `NotFilter` on `LdapTemplate` instead of guessing operator precedence.
- **Negating optional attributes** requires care for entries missing the attribute; add `(mail=*)` if results must have an email.
- Filters operate within LDAP **DN/base/scope**, schema, `objectClass`, and ACL boundaries. Use filter builders to escape input; never concatenate raw filters from external strings.
- Test against a real or test directory covering cases matching both, matching one, matching neither, missing attributes, special-character inputs, and permission errors.

**Conclusion:** Mastering AND, OR, and negation enables writing **Spring Data LDAP repository queries** aligned with business rules, while knowing when to use `LdapTemplate` to preserve condition grouping, keep inputs safe, and produce verifiable results.
