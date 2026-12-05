# Ordering Comparisons and Matching-Rule-Dependent Conditions

In the **Filters** chapter of **SPRING_DATA_LDAP**, LDAP queries go beyond equality comparisons `(uid=lan)` or presence checks `(mail=*)`. LDAP also provides **ordering comparison filters** such as `(uidNumber>=10000)` and `(uidNumber<=19999)`, along with **extensible match** to request a specific *matching rule* when supported by the server and schema. These syntaxes easily remind learners of SQL or Java's `>=` operator, but LDAP has a fundamental difference:

> **LDAP values are compared according to the attribute type's matching rule in the schema, not by Java string character order by default.**

For example, `uidNumber` is typically an integer-syntax attribute from the POSIX model and can be compared using `integerOrderingMatch`. Meanwhile, a text attribute such as `cn` may only define equality/substrings and have **no ordering matching rule** on the server. In that case, `(cn>=M)` is not a reliable way to find all names starting from M onward, even though the filter looks syntactically valid.

This lesson explains the semantics of `>=`/`<=`, the roles of **EQUALITY**, **ORDERING**, **SUBSTR**, and extensible matching, how to inspect schemas, limits of negated expressions, safe usage with `LdapTemplate` and Spring Data LDAP repositories, and testing against a real directory.

## 1. LDAP Search Filters Are Not SQL Expressions

A typical LDAP search requires:

| Element | Example | Function |
| --- | --- | --- |
| LDAP endpoint | `ldaps://directory.example.org:636` | Selects the directory server, connection, and TLS |
| Base DN | `ou=people,dc=example,dc=org` | Starting point in the entry tree |
| Search scope | `SUBTREE` | Limits depth under the base |
| Filter | `(&(objectClass=posixAccount)(uidNumber>=10000))` | Determines which entries satisfy the condition |
| Projection | `uid`, `uidNumber`, `cn` | Selects attributes to return |
| Bind/ACL | Service account with read access | Determines which entries and attributes the client is actually allowed to see |

Suppose the directory contains:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=an      (uidNumber=9999)
│   ├── uid=lan     (uidNumber=10000)
│   ├── uid=binh    (uidNumber=15000)
│   ├── uid=mai     (uidNumber=19999)
│   └── uid=nam     (uidNumber=20000)
└── ou=groups
    └── cn=engineering (gidNumber=21000)
```

The filter:

```text
(&(objectClass=posixAccount)(uidNumber>=10000)(uidNumber<=19999))
```

can select Lan, Binh, and Mai **when** `uidNumber` supports an ordering rule per the schema/server, all entries match, and the Bind account has read permission. It **does not sort** Lan, Binh, and Mai by UID; return order is not guaranteed merely by the filter condition.

## 2. Syntax of Commonly Confused Filter Types

LDAP filters are represented as syntax strings per RFC 4515; the server interprets assertions according to LDAP semantics (RFC 4511) and schemas/matching rules (e.g., RFC 4517, RFC 4519).

| Filter | Check Name | Meaning |
| --- | --- | --- |
| `(uid=lan)` | Equality | The `uid` attribute value matches `lan` per the equality rule |
| `(mail=*)` | Presence | The `mail` attribute has at least one value |
| `(cn=Lan*)` | Substring | The `cn` attribute matches a pattern with wildcards |
| `(uidNumber>=10000)` | Greater-or-equal | The attribute value is greater than **or equal to** the assertion per the ordering rule |
| `(uidNumber<=19999)` | Less-or-equal | The attribute value is less than **or equal to** the assertion per the ordering rule |
| `(cn~=Lan)` | Approximate | Approximate match; capability/semantics depend on the server |
| `(cn:2.5.13.2:=LAN)` | Extensible match | Uses the specified matching rule, e.g., `caseIgnoreMatch` |
| `(&(a=1)(b=2))` | AND | Both conditions hold |
| `(\|(a=1)(b=2))` | OR | At least one condition holds |
| `(!(a=1))` | NOT | Negates the evaluation result of the condition |

In documentation, `\|` on the OR row is only for displaying the `|` character in a Markdown table; the actual expression is `(|(a=1)(b=2))`. LDAP **does not** have general `>` and `<` filter operators directly in its syntax like SQL; the standard has `>=` and `<=`. To express a range, combine schema-supported assertions and account for inclusive vs. exclusive bounds.

### 2.1. Ordering Comparison Does Not Mean Sorting

`(uidNumber>=10000)` asks **does this entry satisfy the condition?**; it does not tell the server to return results in ascending `uidNumber` order. If server-side sorting is required, you typically need the LDAP Server Side Sorting control and must verify server support, permissions, indexes, and errors; or sort in the application after retrieving the full matching result set.

Do not pair `countLimit(100)` with the assumption that the 100 returned entries are the "100 people with the smallest `uidNumber`". Without guaranteed sorting, that subset can change whenever data or query execution plans change.

## 3. Matching Rules Live in the Schema, Not in Java's `String` Type

Each LDAP attribute type can declare:

| Schema Component | Purpose | Impact on Filters |
| --- | --- | --- |
| **SYNTAX** | Accepted value type: Directory String, Integer, Generalized Time, DN, etc. | Determines how values are represented and validated |
| **EQUALITY** | Equality comparison rule | Affects `(attr=value)` |
| **ORDERING** | Ordering comparison rule | Required for `(attr>=value)` and `(attr<=value)` |
| **SUBSTR** | Substring matching rule | Affects `(attr=abc*)` |
| **SINGLE-VALUE** | Allows at most one value | Affects data/Modify, does not make an attribute sortable |
| **USAGE/operational** | Distinguishes user vs. operational attributes | Affects how the attribute is requested/displayed |

An attribute type can also **inherit** definitions from a parent type via `SUP`. Therefore, when checking ordering capability, inspect inherited definitions as well—do not just look for `ORDERING` on a child schema line.

Illustrative example of a numeric attribute type per RFC 2307:

```text
NAME 'uidNumber'
EQUALITY integerMatch
ORDERING integerOrderingMatch
SYNTAX Integer
```

This is a **simplified summary for learning**, not a verbatim schema declaration ready to load into a directory. If a directory declares `uidNumber` under this model, the assertion `uidNumber>=10000` uses **integer** semantics, not string comparison.

### 3.1. Same Displayed Value, Different Comparison Outcome

Consider two strings:

```text
"9" and "10"
```

In simple lexicographical character comparison, `"9"` comes after `"10"`. In integer comparison, `9 < 10`. LDAP `integerOrderingMatch` must compare **Integer values** parsed according to valid syntax, rather than using `String.compareTo`.

Likewise, name comparison is not as simple as:

```java
"Lan".compareTo("lan")
```

One equality/matching rule may ignore case and normalize characters; another may be case-sensitive. **Using Java's collation or normalization order to predict LDAP results without checking the matching rule is the wrong approach.**

### 3.2. Common Matching Rules

| Matching rule | Usually associated with | What to know |
| --- | --- | --- |
| `integerMatch` | Integer values | Numeric equality comparison |
| `integerOrderingMatch` | Integer values | Numeric ordering comparison |
| `generalizedTimeMatch` | Generalized Time timestamps | Equality comparison per time rules |
| `generalizedTimeOrderingMatch` | Generalized Time values | Before/after comparison on normalized timestamps |
| `caseIgnoreMatch` | Certain Directory String attributes | Case-insensitive equality comparison |
| `caseExactMatch` | Certain Directory String attributes | Case-sensitive equality comparison |
| `caseIgnoreOrderingMatch` | Certain Directory String attributes **that declare an appropriate ORDERING rule** | Ordering comparison per the rule's normalization/collation, not arbitrary `String.compareTo` |
| `distinguishedNameMatch` | Attributes holding DNs | Compares DNs under LDAP naming semantics |

The existence of a matching rule on a server **does not prove** every attribute with the same syntax uses that rule. For example, `cn` typically allows equality and substring matching, but does not necessarily declare ORDERING. To use `(cn>=M)`, verify **`cn`'s schema on the actual directory**, or an extended matching mechanism supported by the server.

## 4. Greater-or-Equal and Less-or-Equal: Inclusive Range Bounds

LDAP uses **`>=`** and **`<=`** for ordering comparisons:

```text
(uidNumber>=10000)
(uidNumber<=19999)

(&(uidNumber>=10000)(uidNumber<=19999))
```

Suppose `uidNumber` has `integerOrderingMatch`:

| uidNumber value | `>=10000` | `<=19999` | AND of both |
| ---: | :---: | :---: | :---: |
| 9999 | False | True | False |
| 10000 | True | True | True |
| 15000 | True | True | True |
| 19999 | True | True | True |
| 20000 | True | False | False |

Both endpoints `10000` and `19999` are **inclusive**. If you need an open bound (such as greater than 10000 excluding 10000), you cannot simply substitute `>10000`, because that is not valid standard LDAP filter syntax.

### 4.1. Open Bounds: Why Not Apply Negation Blindly?

For discrete integers with a clear value domain, "greater than 10000" can be written `(uidNumber>=10001)` **assuming no overflow, representation, domain, or data issues**.

For timestamps with varying precision, string names, or continuous values, there is no obvious "next value". You might see the reasoning:

```text
X < 10000  ≈  X <= 10000 AND NOT(X >= 10000)
```

However, in LDAP you must remember **three-valued logic** (`TRUE`, `FALSE`, `Undefined`). If an attribute is missing or a match cannot be evaluated, negating an `Undefined` condition still does not produce `TRUE`, contrary to what SQL/Java developers might expect. If you need to simulate an open bound, verify attribute presence, ordering rule, value types, and the consequences of negation; for critical datasets, verify in the service and against the real directory.

**Do not use `(!(uidNumber>=10000))` as a general `uidNumber<10000` filter without verifying attribute presence and the ordering rule.**

### 4.2. Multi-Valued Attributes

An LDAP attribute can have **multiple values**. An assertion `(attr>=x)` matches if **at least one value satisfies** the comparison under the matching rule. If you combine:

```text
(&(attr>=10)(attr<=20))
```

on a **multi-valued** attribute, each condition can be satisfied by **two different values**; thus you cannot conclude that a **single** value lies in the interval [10, 20].

For instance, if `attr` has values `5` and `30`: `>=10` is satisfied by `30`, and `<=20` is satisfied by `5`. The AND condition still evaluates to TRUE. Therefore, if your use case requires **the same single value** to be in range, choose an appropriate `SINGLE-VALUE` attribute or another representation/verification approach. This is a notable logical hazard when building complex LDAP filters.

## 5. Three Evaluation States: TRUE, FALSE, and Undefined

Under LDAP filter evaluation semantics, an assertion is not strictly true/false. It can evaluate to **Undefined** when it cannot be evaluated—for instance, when no appropriate matching rule exists or the assertion value is invalid.

| Case | What to Understand |
| --- | --- |
| `(uidNumber>=10000)` with valid `uidNumber` and ordering rule | Can evaluate TRUE/FALSE numerically |
| Entry missing `uidNumber` | Assertion does not match; do not assume the entry falls in the range |
| Attribute does not support ORDERING in the active schema | Comparison may be unevaluable, or the server may return a corresponding error |
| Assertion contains invalid Integer syntax | May be rejected or unevaluable, depending on operation/server |
| `(!(filter))` when `filter` is Undefined | Result remains Undefined, does **not** become TRUE |

During Search processing, only entries where the filter evaluates to **TRUE** belong to the result set (after considering base/scope/ACLs). Servers may apply additional policies, return errors such as **`inappropriateMatching (18)`** or **`invalidAttributeSyntax (21)`**, or simply not match; observed behavior depends on the specific server and case.

**Receiving zero results does not prove the filter is correct and no matching entries exist.** When using a new operator, inspect the schema and run a control test against an entry known to exist.

### 5.1. AND/OR/NOT Do Not Coerce Data into Types

`(&(objectClass=posixAccount)(uidNumber>=10000))` adds `objectClass` to narrow the entry set, but **does not automatically turn `uidNumber` into an Integer** if the schema/server does not declare it properly. Similarly, `(|(uidNumber>=10000)(cn=Lan))` can return Lan via the equality branch even when ordering comparison is meaningless on some entries.

Filter logic is **not** a data-casting or type-coercion language like SQL. Most semantics are dictated by the attribute type and matching rule.

## 6. Time Comparisons: `generalizedTimeOrderingMatch`

Some server-maintained timestamp attributes, such as `createTimestamp` or `modifyTimestamp`, use Generalized Time and may support `generalizedTimeOrderingMatch`. Date-time values must follow valid LDAP syntax with proper timezone handling.

Example finding entries modified **since 2026-01-01 UTC**:

```text
(&(objectClass=inetOrgPerson)(modifyTimestamp>=20260101000000Z))
```

If you need all of 2026 (inclusive bounds):

```text
(&(objectClass=inetOrgPerson)
  (modifyTimestamp>=20260101000000Z)
  (modifyTimestamp<=20261231235959Z))
```

The snippet above breaks lines for readability; when sending a filter string from an application, obey RFC 4515 syntax and do not insert arbitrary whitespace in significant positions. For time-based APIs, design boundaries around **UTC, precision, and half-open intervals** at the business layer; if LDAP only supports `>=`/`<=`, determine how to represent the upper bound consistently with server precision, or filter precisely after a slightly broader query.

Points to remember:

- `20260101000000Z` represents a UTC timestamp, not an arbitrary numeric string.
- Do not use `String.compareTo` to infer ordering when LDAP values have offsets, fractional seconds, or varying normalizations.
- `modifyTimestamp` may be an **operational attribute** not returned by default when reading entries; retrieving it may require requesting it explicitly and holding sufficient permissions.
- Directories may enforce specific limits or indexing on timestamp attributes. Filtering by time does not automatically guarantee high performance.
- If a server does not support ORDERING on your chosen timestamp attribute, syntactically clean `>=` expressions still will not guarantee the expected results.

### 6.1. Caution with Incremental Sync Events

A job that "fetches entries modified since the last sync" typically faces:

1. Timestamp granularity: multiple entries can share the exact same `modifyTimestamp`.
2. Concurrent changes during paging: new or updated entries can appear between pages.
3. Replication lag across different LDAP servers.
4. Size/time limits and continuation references/referrals: partial results are unsafe as a checkpoint.
5. Cursors/checkpoints: do not rely solely on the final timestamp of a read page if other entries share that timestamp.

Thus, even when a time filter uses the right matching rule, **sync completeness** still requires proper checkpointing, paging, and reconciliation strategies.

## 7. Extensible Matching: Explicitly Requesting a Matching Rule

LDAP provides **extensible match** syntax to specify a matching rule (by name or OID) in a filter when supported by the server:

```text
(attribute:matchingRule:=value)
(attribute:dn:matchingRule:=value)
(attribute:=value)
(:matchingRule:=value)
```

The specification defines component ordering, optional parts, the minimum requirement of at least an attribute or a matching rule, and value escaping. You cannot invent a new "LDAP operator" merely by changing strings inside a filter.

Example using the **OID of `caseIgnoreMatch`**:

```text
(cn:2.5.13.2:=Lan Nguyen)
```

This filter requests matching `cn` using rule `caseIgnoreMatch` (OID `2.5.13.2`), provided the server supports applying that rule to the attribute type and value. It **does not request sorting** results by `cn`.

### 7.1. Role of `:dn`

The `:dn` option in an extensible match allows matching against attribute-value components of the **DN** per LDAP semantics, instead of only regular attribute values. Illustrative example:

```text
(ou:dn:=people)
```

Interpretation and support depend on the matching rule and server. In particular, **`:dn` does not mean "find all descendants of the people OU"**. To restrict search location, use **search base** and **search scope**:

```text
base = ou=people,dc=example,dc=org
scope = SUBTREE
```

This is a much clearer way to select a data branch; use `:dn` only when business logic genuinely needs to inspect attributes embedded in the DN and the directory has been tested.

### 7.2. Extensible Matching Does Not Invent Rules Unknown to the Server

Suppose `cn` has no ORDERING rule in the schema. Writing:

```text
(cn:caseIgnoreOrderingMatch:=M)
```

**does not** turn it into a standard `cn>=M` condition, nor does it guarantee the server allows using an ordering rule this way. Extensible match requires applying a matching rule recognized and supported by the server; the rule type, attribute type, assertion syntax, and use case must all be compatible.

If an attribute truly requires ordering conditions for business logic, prefer:

1. Using an attribute type whose schema already declares a proper ORDERING rule.
2. Verifying the rule and index with the directory administrator.
3. If unsupported and the dataset is small, fetching a sufficiently narrow candidate set using supported equality/substring/filters, then **evaluating and comparing in the application** per business semantics; never assume search results arrive sorted.
4. If schema extensions are required, evaluating compatibility with other applications and data governance; never alter a production schema just to fix a single filter.

## 8. Verifying Actual Matching Rules on a Directory

Do not draw conclusions solely from attribute names. Directories may support different schemas, inherit attribute types, or refuse to expose subschema to the current Bind account.

A verification checklist:

1. **Identify a real entry** with its DN, `objectClass`, and target filter attribute.
2. **Read `subschemaSubentry`** (if permitted by the server) to locate the subschema DN.
3. **Inspect `attributeTypes`** in subschema, looking up the attribute type by name/OID and any related `SUP`.
4. **Check `SYNTAX`, `EQUALITY`, `ORDERING`, and `SUBSTR`** of the attribute type (and parent attributes if inherited).
5. **Inspect `matchingRules`/`matchingRuleUse`** if provided by the server; verify the server supports the rule and allows applying it to the attribute.
6. **Run control searches** with the same base/scope and Bind account using boundary values.
7. **Check result codes and entry counts**, rather than seeing "no error" and assuming the filter is right.

### 8.1. `ldapsearch` Examples

Find an entry's subschema DN:

```bash
ldapsearch -x -H ldaps://directory.example.org:636 \
  -D "uid=app-reader,ou=services,dc=example,dc=org" -W \
  -b "dc=example,dc=org" -s base \
  "(objectClass=*)" subschemaSubentry
```

If the directory returns a subschema DN, you can query that entry with base scope. **The DN below is only an example**, not a default subschema path for all servers:

```bash
ldapsearch -x -H ldaps://directory.example.org:636 \
  -D "uid=app-reader,ou=services,dc=example,dc=org" -W \
  -b "cn=subschema" -s base \
  "(objectClass=*)" attributeTypes matchingRules matchingRuleUse
```

`attributeTypes` is a multi-valued attribute containing schema description strings; parse the syntax carefully to locate definitions for `uidNumber` or `cn`. If `subschemaSubentry` is not returned or the server places subschema at another DN, consult your directory administrator or deployed schema documentation.

### 8.2. Testing `>=` and `<=` Directly

```bash
# Find POSIX accounts with uidNumber in [10000, 19999].
ldapsearch -x -H ldaps://directory.example.org:636 \
  -D "uid=app-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(&(objectClass=posixAccount)(uidNumber>=10000)(uidNumber<=19999))" \
  dn uid uidNumber
```

Compare against test fixtures `9999`, `10000`, `15000`, `19999`, and `20000`; if results differ from expectations, inspect schema/matching rules, DN/scope, ACLs, and actual data rather than blindly increasing pool sizes or switching servers.

## 9. Spring LDAP: Representing Filters and Controlled Queries

Spring LDAP provides `LdapTemplate` and `LdapQueryBuilder` to build Searches on a preconfigured `ContextSource`. The engineering task here is **constructing valid filters without concatenating raw input**, not converting a Java String into a different LDAP data type.

### 9.1. Configuring Endpoint, Bind, and Base

```yaml
spring:
  ldap:
    urls: ldaps://directory.example.org:636
    base: dc=example,dc=org
    username: uid=app-reader,ou=services,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

`spring.ldap.urls` is the endpoint; `spring.ldap.base` is the shared root DN; `username` is the Bind DN. With `ContextSource.base = dc=example,dc=org`, relative search base `ou=people` resolves to `ou=people,dc=example,dc=org`. Require LDAPS or StartTLS with verified certificates and hostnames; never disable TLS validation just to "make a filter work".

### 9.2. Fixed-Range Queries with `LdapTemplate`

Example where the filter is **defined entirely in code**, without interpolating request values:

```java
import java.util.List;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public class PosixUidNumberSearch {
    private static final String UID_RANGE_FILTER =
        "(&(objectClass=posixAccount)"
      + "(uidNumber>=10000)(uidNumber<=19999))";

    private final LdapTemplate ldapTemplate;

    public PosixUidNumberSearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public record UserNumber(String uid, String number) {}

    public List<UserNumber> searchFixedRange() {
        return ldapTemplate.search(
            "ou=people",
            UID_RANGE_FILTER,
            (AttributesMapper<UserNumber>) attrs ->
                new UserNumber(
                    first(attrs, "uid"),
                    first(attrs, "uidNumber"))
        );
    }

    private static String first(Attributes attrs, String name)
            throws javax.naming.NamingException {
        var attr = attrs.get(name);
        return attr == null || attr.size() == 0
            ? null : String.valueOf(attr.get());
    }
}
```

This code assumes `uidNumber` has an ordering rule under the deployed schema and read permissions exist for `uid`/`uidNumber`. `AttributesMapper` reads only one value per attribute; entries missing an attribute produce `null` in the DTO, requiring validation if mandated by business rules. In production applications, set explicit search scope and count/time limits via `LdapQuery` or `SearchControls` to avoid overly broad scans.

### 9.3. Dynamic Values: Never Concatenate Input into Filters

**Unsafe** example:

```java
String filter = "(uidNumber>=" + rawMinFromRequest + ")";
```

Input placed directly into a filter string can alter logical syntax or cause LDAP injection. Apply two layers of protection:

1. **Domain validation**: `minUid` and `maxUid` must be integers within the organization's permitted UID/GID allocation range, with `minUid <= maxUid` and bounded result sizes. Never take attribute names or operators directly from requests.
2. **Use filter/query APIs or placeholders** to escape assertion values per RFC 4515, even when input "looks numeric". Validation and escaping are two **distinct** requirements.

A direct JNDI approach uses the `DirContext.search` overload that supports filter arguments:

```java
import javax.naming.NamingEnumeration;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

public void findUsersInRange(DirContext ctx, long minUid, long maxUid)
        throws javax.naming.NamingException {
    if (minUid < 0 || maxUid < minUid) {
        throw new IllegalArgumentException("Invalid UID range");
    }

    SearchControls controls = new SearchControls();
    controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
    controls.setCountLimit(100);
    controls.setTimeLimit(3_000);
    controls.setReturningAttributes(new String[]{"uid", "uidNumber"});

    String filter =
        "(&(objectClass=posixAccount)"
      + "(uidNumber>={0})(uidNumber<={1}))";

    NamingEnumeration<SearchResult> entries = ctx.search(
        "ou=people,dc=example,dc=org",
        filter,
        new Object[]{Long.toString(minUid), Long.toString(maxUid)},
        controls);

    try {
        while (entries.hasMore()) {
            SearchResult entry = entries.next();
            // Process entry attributes according to the business contract.
        }
    } finally {
        entries.close();
    }
}
```

`DirContext` is already bound over a secure connection managed by the caller; when not pooled, close the context properly per its lifecycle. The JNDI provider substitutes placeholder values in the filter using filter-argument escaping rules. This example illustrates the **low-level interface**; in Spring, prefer filter/query builders and `LdapTemplate` for managed context handling.

### 9.4. `LdapQueryBuilder` for Equality and Other Conditions

When a use case searches users by UID or attributes with equality rules, `LdapQueryBuilder` expresses the logic cleanly:

```java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

LdapQuery query = LdapQueryBuilder.query()
    .base("ou=people")
    .searchScope(SearchScope.SUBTREE)
    .countLimit(50)
    .where("objectClass").is("posixAccount")
    .and("uid").is(inputUid);
```

`inputUid` is a dynamic value handled by the builder as an assertion value; **never** embed `inputUid` into a pre-concatenated filter string. For complex ordering conditions, check whether the query/filter API in your **Spring LDAP version** supports the needed operator before coding; you can use constant filters or a parameterized lower-level adapter to control semantics. Do not assume every derived method in `LdapRepository` supports all comparison operators like Spring Data JPA does.

## 10. Repositories and `@Entry` Do Not Replace Schema Matching Rules

Spring Data LDAP maps entries to Java objects:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.data.ldap.repository.LdapRepository;
import java.util.List;

@Entry(base = "ou=people",
       objectClasses = {"inetOrgPerson", "posixAccount"})
public class PosixPersonEntry {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "uidNumber")
    private String uidNumber;

    public PosixPersonEntry() {}
    public Name getDn() { return dn; }
    public String getUid() { return uid; }
    public String getUidNumber() { return uidNumber; }
}

interface PosixPersonRepository extends LdapRepository<PosixPersonEntry> {
    List<PosixPersonEntry> findByUid(String uid);
}
```

Even though `uidNumber` is mapped as a `String` in Java, the server still evaluates `uidNumber>=10000` according to the **LDAP schema**, not Java lexicographical comparison. Conversely, mapping `uidNumber` as `long` in the entity does not automatically add `integerOrderingMatch` to the directory schema.

`@Entry(base = "ou=people")` specifies where to look for entities relative to `ContextSource.base`; `@Id` holds the DN; `@Attribute` describes attribute names. These annotations **do not** declare matching rules, indexes, ORDER BY, or ACLs. If you need ordering filters and specialized paging/limits, create a **custom repository fragment or `LdapTemplate` adapter** according to your library version's capabilities.

### 10.1. Why Empty Results Might Not Be a Repository Bug

Suppose `findByUid("lan")` returns an entry, yet `(uidNumber>=10000)` returns nothing even though `uidNumber=11001`. Possible causes:

- The `uidNumber` attribute type in the directory lacks the expected ORDERING rule, or the matching rule is unsupported by the server.
- The entry is searched under a different base/scope, or the LDAP client uses an account with different ACLs.
- Stored values in the directory have syntax, mapping, or replication issues.
- The search hit a size/time limit, referral/partial result, or the client swallowed an exception.
- Java code compares a different attribute than the one in the actual LDAP filter.

Never assume changing a Java field type is enough. Diagnose against the **actual schema and LDAP request**.

## 11. Safe Filters, Missing Data, and Performance

### 11.1. Filter Escaping Differs from DN Escaping

Characters such as `*`, `(`, `)`, `\`, and NUL carry special meaning in LDAP filters. When they appear as **data in an assertion value**, escape them per RFC 4515. Common representations:

| Data character | Escape in LDAP filter |
| --- | --- |
| `*` | `\2a` |
| `(` | `\28` |
| `)` | `\29` |
| `\` | `\5c` |
| NUL | `\00` |

Let filter builders/parameterization handle escaping rather than doing manual string replacement, since Unicode/UTF-8 and syntax boundaries must still obey the standard. **DNs** have separate escaping rules (RFC 4514); use `LdapNameBuilder` to construct DNs rather than reusing filter escaping functions. LDAP URLs also have their own percent-encoding rules.

If an API accepts both an attribute name and a comparison operator, **never** allow arbitrary strings: define an allowlist such as `uidNumber` or `modifyTimestamp`, verify schema/ACLs, and select the corresponding expression in server-side code.

### 11.2. Avoid Whole-Directory Scans from Broken Filters

A poorly constructed filter can collapse into `(objectClass=*)`, forcing the server to scan most of a naming context. For ordering conditions, queries on unindexed attributes can also be very expensive.

Mitigations:

1. Pick the narrowest base DN that satisfies the use case.
2. Choose `ONELEVEL` or `SUBTREE` based on the actual directory structure.
3. Verify the attribute has ORDERING and an **appropriate index** on the server; having a matching rule does not mean the filter is indexed.
4. Set count/time limits, but never treat truncated results as complete.
5. When all data is needed, use server-supported paging controls and verify completion; never swallow `PartialResultException`.
6. Limit concurrent requests and measure p95/p99 query latency before increasing connection pool size.

### 11.3. Presence and Missing Data

To avoid wrong inferences when using NOT on potentially absent attributes, combine with a presence condition where appropriate:

```text
(&(uidNumber=*)(!(uidNumber>=10000)))
```

This filter **should not be treated as "all UIDs under 10000" across every directory** if `ORDERING` is unsupported or the assertion evaluates to Undefined. However, presence makes explicit that the application only cares about entries that **actually have `uidNumber`**.

For mandatory integer attributes in `posixAccount`, also filtering `(objectClass=posixAccount)` helps keep the schema model consistent; in practice, still guard against non-conforming entries or ACL restrictions.

## 12. Diagnosing Errors by Result Code and Symptom

| Symptom | Where to Investigate |
| --- | --- |
| `(uidNumber=10000)` returns results but `(uidNumber>=10000)` does not | Check **ORDERING** (distinct from EQUALITY) on the attribute type/schema and test directly |
| `(cn>=M)` is empty or varies across servers | `cn` may lack an ordering rule; do not rely on Java String lexical order |
| Date-time range search mismatches | Generalized Time syntax, UTC/offset, precision, operational attributes |
| Server returns LDAP `18 inappropriateMatching` | Matching rule incompatible with attribute/assertion type per server |
| Server returns LDAP `17 undefinedAttributeType` | Attribute name unrecognized by directory |
| Server returns LDAP `21 invalidAttributeSyntax` | Assertion or value violates directory syntax |
| Server returns LDAP `32 noSuchObject` | Search base or target DN does not exist or is hidden; not an ordering error yet |
| Server returns LDAP `50 insufficientAccessRights` | Bind account lacks permission to view or perform the operation |
| Search returns code `0` with 0 entries | Filter did not match within scope; still verify matching rule/schema |
| Search returns LDAP `3`/`4` | Time/size limit exceeded; do not treat partial results as complete |
| Search throws `PartialResultException` | Unhandled referral/continuation reference; do not turn partial data into a full result |
| Network timeout with no LDAP response | Connect/read timeout, TLS, pool, or server issue; do not assign an arbitrary LDAP code |
| Complex filters drive up p99 latency | Indexes, base/scope, large scans, concurrency, directory tuning |

These codes correspond to **actual LDAP server responses**. Do not arbitrarily parse `exception.getMessage()` to emit exact metric result codes if Spring LDAP/JNDI does not expose reliable metadata. Track `operation=search`, `outcome`, error categories, latency, and bounded filter category names; never put UIDs, DNs, filters containing personal data, or passwords into metric labels.

## 13. Testing Against a Directory to Prove Matching Rules

Prepare test data containing valid entries, entries missing optional attributes, and boundary values. For example:

```text
ou=people,dc=example,dc=org
  uid=an    posixAccount  uidNumber=9999
  uid=lan   posixAccount  uidNumber=10000
  uid=binh  posixAccount  uidNumber=15000
  uid=mai   posixAccount  uidNumber=19999
  uid=nam   posixAccount  uidNumber=20000
  uid=khach inetOrgPerson (no uidNumber)
```

| Test Case | Filter / Action | What to Verify |
| --- | --- | --- |
| Lower bound | `(uidNumber>=10000)` | Includes Lan/Binh/Mai/Nam; excludes An |
| Upper bound | `(uidNumber<=19999)` | Includes An/Lan/Binh/Mai; excludes Nam |
| Two-sided range | `(&(uidNumber>=10000)(uidNumber<=19999))` | Includes Lan/Binh/Mai; both bounds inclusive |
| Missing attribute entry | Same filter, adding `uid=khach` | Do not assume Khach falls within range |
| Numeric vs. lexical order | Add UIDs `9` and `10` in a test namespace | `integerOrderingMatch` compares numerically |
| Missing ORDERING | Pick a test attribute without an ordering rule | Document server behavior; do not expect lexical comparison |
| Extensible equality | `(cn:2.5.13.2:=LAN NGUYEN)` | Verify `caseIgnoreMatch` is permitted by server for `cn` |
| Special filter input | UID containing `*`, `(` if allowed by schema | Builder/placeholder does not unexpectedly broaden condition |
| Syntax error | Malformed integer assertion | Do not mark as false success; classify response accurately |
| Negation + missing attribute | `(!(uidNumber>=10000))` | Verify three-valued logic and avoid wrong inferences on missing entries |
| Multi-OU search | Users in nested OUs | Verify `SUBTREE` vs. `ONELEVEL` and exact base |
| ACL-restricted reads | Limited Bind account | Do not mistake ACL-hidden results for genuinely missing data |
| Server result limits | Size/time limits and paging | Do not accept truncated result sets as complete |
| Entry modification time | Query by `modifyTimestamp` | Compare UTC timestamps, precision, indexes, and read permissions |

**Unit tests** verify min/max validation, filter selection logic, and DTO mappers, but cannot prove the server executes `integerOrderingMatch`/`generalizedTimeOrderingMatch`. **Integration tests** require an LDAP directory with a realistic schema, running Searches through the real `ContextSource`/Bind/ACL/TLS configuration and checking boundary data.

### 13.1. A Special Edge Case: Multi-Valued Range

If an organization creates a custom `score` attribute allowing multiple integer values, seed an entry with `score: 5` and `score: 30`. The query:

```text
(&(score>=10)(score<=20))
```

can match because **two different values** each satisfy one assertion. This test distinguishes "the entry satisfies both conditions" from "a single value lies in the interval". If business rules require the latter, your model, syntax, and constraints must explicitly enforce it rather than relying on two independent assertions.

## 14. Self-Check Questions

1. **Does `(uidNumber>=10000)` compare by Java String or LDAP matching rule?** By the **ORDERING matching rule** of the attribute type applied by the directory.
2. **Does LDAP support direct `>` and `<` filters like SQL?** No. Standard filter syntax has `>=` and `<=`; open bounds must be designed considering data types and three-valued logic.
3. **Why might `(cn>=M)` fail to behave as expected?** `cn` may not declare an appropriate ordering rule; equality/substring rules do not imply ordering capability.
4. **Does `(uidNumber>=10000)` sort results in ascending order?** No. Filters select matching entries; they are not ORDER BY.
5. **Does a range filter on a multi-valued attribute always require one value to lie in the range?** No. The `>=` and `<=` conditions can be satisfied by two different values.
6. **Why isn't `(!(uidNumber>=10000))` simply equivalent to every entry with UID below 10000?** Because the attribute may be missing or the assertion may evaluate to Undefined; NOT does not turn Undefined into TRUE.
7. **What is needed for LDAP time comparisons?** Use valid Generalized Time syntax and verify `generalizedTimeOrderingMatch`/schema, timezones, precision, and server indexes.
8. **Does extensible match make an attribute without ORDERING sortable?** No. Both rule and attribute must be compatible and server-supported; `:=` is also not ORDER BY.
9. **Does `@Attribute(name="uidNumber") String` make LDAP compare it as a string?** No. Java mapping types do not dictate the server schema's matching rules.
10. **How should filters taking HTTP values be constructed?** Validate domain rules and use builders/placeholders with RFC 4515 escaping; keep attribute names/operators in an allowlist, and never concatenate raw strings.
11. **Why doesn't a Search returning 0 entries prove an ordering filter is correct?** The schema might not support the rule, base/scope/ACLs may differ, or results might be incomplete; verify against boundary fixtures.
12. **Where should you check which matching rules apply?** The attribute type definition in subschema (`SYNTAX`, `EQUALITY`, `ORDERING`, `SUBSTR`, and inherited types), combined with real testing.

**Key Takeaways:** LDAP `>=`/`<=` filters perform **comparisons per the schema's ORDERING matching rule**, not Java string comparisons and not result sorting. When using Spring Data LDAP/Spring LDAP, verify the attribute type supports ordering, account for three-valued logic and multi-valued attributes, build dynamic filters safely, control base/scope/ACLs, and test with boundary data. Only when matching rules, query scope, and result completeness are verified should applications rely on ordering conditions for business decisions.
