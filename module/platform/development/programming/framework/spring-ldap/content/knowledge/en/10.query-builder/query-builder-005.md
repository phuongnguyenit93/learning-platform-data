# like, is, gte, and lte

When searching for entries in LDAP using **Spring LDAP**, developers usually do not need to manually concatenate filter strings like `(&(objectClass=inetOrgPerson)(uid=linh))`. Instead, **`LdapQueryBuilder`** provides methods to express search conditions structurally. Four notable operators are **`is`**, **`like`**, **`gte`**, and **`lte`**.

Although they look like familiar comparisons in SQL or Java, their actual semantics are governed by **LDAP filter syntax**, the **schema**, and each attribute's **matching rule**. Using the wrong operator can cause queries not to match, expand too broadly due to wildcards, or return unexpected ordering results.

This lesson belongs to the **Query builder** chapter of the **SPRING_LDAP** module, directly tying into searching with `LdapTemplate`, configuring `ContextSource`, building safe filters, handling DNs, TLS, read permissions, and testing against an LDAP server. After this lesson, you will know when to use `is` for exact matches, `like` for pattern matching, `gte`/`lte` for threshold comparisons, and how to combine them without compromising query safety.

## 1. What Components Make Up an `LdapQuery`?

An LDAP search operation involves more than just a filter condition. It also includes a **base DN** (where to start searching), a **search scope** (how many levels deep to traverse), and **requested attributes** (which fields to return).

Suppose `LdapContextSource` is configured as:

~~~text
URL:        ldaps://directory.example.org:636
Base DN:    dc=example,dc=org
Bind DN:    cn=app-reader,ou=service,dc=example,dc=org
~~~

In an application managing users only under `ou=people`, a Spring LDAP query can be written as:

~~~java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .searchScope(SearchScope.ONELEVEL)
        .attributes("uid", "cn", "mail")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is("linh");
~~~

Four parts to distinguish:

| Component | In the Example | Meaning |
| --- | --- | --- |
| **Base** | `ou=people` | Searches under the users OU, relative to `dc=example,dc=org` |
| **Scope** | `ONELEVEL` | Evaluates only direct child entries of that OU |
| **Filter** | `(&(objectClass=inetOrgPerson)(uid=linh))` | Entry must satisfy both conditions simultaneously |
| **Attributes** | `uid`, `cn`, `mail` | Requests only the attributes needed |

`LdapQueryBuilder` constructs the query object; **`LdapTemplate`** or the appropriate Spring LDAP API executes the query against a `ContextSource`. The query builder does not open connections, authenticate users, or replace LDAP server ACLs.

If `ContextSource`'s base is already `dc=example,dc=org`, passing the full base `ou=people,dc=example,dc=org` where a relative name is expected can duplicate the suffix. When building a base from dynamic input, use `LdapName`/`LdapNameBuilder` instead of concatenating DN strings.

## 2. Quick Map: `is`, `like`, `gte`, and `lte`

| Spring LDAP Method | Equivalent LDAP Filter Form | Purpose | What to Keep in Mind |
| --- | --- | --- | --- |
| `.is("linh")` | `(uid=linh)` | Equality match | Relies on the equality matching rule |
| `.like("Lin*")` | `(cn=Lin*)` | Substring/wildcard pattern match | `*` has syntactic meaning; input must be controlled |
| `.gte("3")` | `(employeeLevel>=3)` | Greater than or equal match | Requires an appropriate ordering matching rule |
| `.lte("7")` | `(employeeLevel<=7)` | Less than or equal match | Not implicitly a numeric comparison |

`employeeLevel` is an **illustrative attribute** from a custom LDAP schema, assumed to have an **integer ordering matching rule**. Do not copy that filter onto an arbitrary LDAP server and conclude `gte`/`lte` are broken if the schema does not define the attribute or does not support ordering.

At the protocol level, LDAP search filters are represented as strings per RFC 4515. A filter acts like a logical expression evaluated by the server against each entry in the search region. The query builder lets developers express this logic without manually managing every parenthesis and escape sequence.

## 3. `is`: Schema-Based Equality Matching

**`is(value)`** requires an attribute to match an **assertion value** through that attribute's equality matching rule.

Example looking up an exact `uid`:

~~~java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

LdapQuery byUid = LdapQueryBuilder.query()
        .base("ou=people")
        .where("uid").is("linh");
~~~

Logical filter expression:

~~~ldap
(uid=linh)
~~~

When scoping by object class as well:

~~~java
LdapQuery personByUid = LdapQueryBuilder.query()
        .base("ou=people")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is("linh");
~~~

Corresponding result:

~~~ldap
(&(objectClass=inetOrgPerson)(uid=linh))
~~~

### 3.1. `is` Is Not a Java String Comparison

LDAP equality is governed by the **schema**:

- An attribute may apply a **case-insensitive** matching rule, such as `caseIgnoreMatch`.
- Another attribute may use a case-sensitive matching rule or one tailored to a specialized data syntax.
- For multi-valued attributes, an entry can match when **at least one value** of the attribute satisfies the condition.
- When the attribute is absent, a standard equality condition does not match.

Therefore `.is("linh")` is not a promise that Java will call `String.equals("linh")` on every value, nor does it guarantee that differently encoded Unicode strings will be treated as identical. Exact behavior is determined by the server and matching rule.

### 3.2. `*` in Equality Must Be Literal Data

Consider an identifier that actually contains an asterisk: `an*b`.

~~~java
LdapQuery literal = LdapQueryBuilder.query()
        .where("uid").is("an*b");
~~~

For the equality builder, the value is encoded as **literal data**, so semantically the filter corresponds to:

~~~ldap
(uid=an\2ab)
~~~

`\2a` represents the `*` character as data, **not a wildcard**. This differs from `.like("an*b")`: in a `like` pattern, `*` acts as a substring wildcard.

Do not pre-escape `an*b` into `an\2ab` and then pass it to `.is(...)`: double encoding can turn the backslash into a literal character. Keep the **original Java string value**, pass it to the builder, and let the builder handle encoding.

### 3.3. When Should `is` Be Used?

`is` is well-suited for:

- Looking up accounts by `uid`, employee ID, or email when business logic needs **equality**.
- Specifying object class: `(objectClass=inetOrgPerson)`.
- Filtering entries by a type or status represented by an attribute value.
- Building a login lookup query to **find an account DN** before a separate authentication step, if the design requires it.

**Finding an entry does not mean the user has authenticated successfully.** Authentication still requires an LDAP bind or an appropriate IdP/Spring Security mechanism, and authorization remains a separate step.

## 4. `like`: Substring Patterns and Wildcards

**`like(pattern)`** expresses a **substring** search in LDAP, where `*` in appropriate positions acts as a wildcard.

Examples:

~~~java
LdapQuery startsWithLin = LdapQueryBuilder.query()
        .base("ou=people")
        .where("cn").like("Lin*");

LdapQuery endsWithNguyen = LdapQueryBuilder.query()
        .base("ou=people")
        .where("cn").like("*Nguyen");

LdapQuery containsAnh = LdapQueryBuilder.query()
        .base("ou=people")
        .where("cn").like("*Anh*");
~~~

Corresponding filter forms:

~~~ldap
(cn=Lin*)
(cn=*Nguyen)
(cn=*Anh*)
~~~

| Pattern | Meaning |
| --- | --- |
| `Lin*` | Value starts with `Lin` |
| `*Nguyen` | Value ends with `Nguyen` |
| `*Anh*` | Value contains `Anh` |
| `Le*Anh` | Value starts with `Le` and ends with `Anh` with anything in between |

This describes **pattern** semantics, not a guarantee that matching follows Java's `String.contains` rules. The LDAP server applies the attribute's **substring matching rule**. Normalization rules, case insensitivity, and level of support vary by schema and LDAP product.

### 4.1. Why `like` Needs Strict Control with Dynamic Input

Suppose an API lets users search for names starting with a prefix:

~~~java
// Do not let clients supply arbitrary patterns.
LdapQuery query = LdapQueryBuilder.query()
        .where("cn").like(prefixFromRequest);
~~~

If `prefixFromRequest` is `*`, the filter effectively becomes a very broad query. Even if the library encodes certain dangerous characters, **an intentional asterisk in a pattern remains a wildcard**. Therefore:

1. Explicitly decide whether business logic allows **equality**, **starts-with**, **ends-with**, or **contains**.
2. Fix the attribute name in code or in an allowlist.
3. Restrict input length and allowed character set.
4. Let only application code add wildcards at permitted positions.
5. Configure base DN, scope, count limit, and timeout to prevent broad scans.

The lesson example uses **ASCII alphabetic prefixes** with clear restriction rules:

~~~java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public final class EmployeeNameQueries {
    private EmployeeNameQueries() {}

    public static LdapQuery startsWithAsciiLetters(String prefix) {
        if (prefix == null || !prefix.matches("[A-Za-z]{2,40}")) {
            throw new IllegalArgumentException("Invalid prefix");
        }

        // At this point prefix cannot contain wildcards or parentheses.
        String controlledPattern = prefix + "*";

        return LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.ONELEVEL)
                .countLimit(30)
                .timeLimit(2000)
                .attributes("uid", "cn")
                .where("objectClass").is("inetOrgPerson")
                .and("cn").like(controlledPattern);
    }
}
~~~

The regex `[A-Za-z]{2,40}` is an **example policy constraint**, not a universal LDAP restriction. A Vietnamese application needing to search Unicode full names should not apply this regex blindly; it must decide how to accept Unicode, escape literal segments, and construct wildcards using the appropriate API of the **Spring LDAP version in use**. The core point is preventing untrusted input from becoming **filter structure**.

A common mistake is manual concatenation:

~~~java
// UNSAFE: unescaped value becomes filter syntax.
String unsafe = "(cn=" + userInput + "*)";
~~~

If input contains `*`, `(`, or `)`, the expression can change meaning or break syntax. Avoid patching this with a few manual `replace` calls; use query/filter builders and adversarial tests.

### 4.2. `like` Is Not the Default Choice for Identifier Lookups

When looking up a `uid` for authentication, use `.is(uid)`. Do not replace it with `.like(uid + "*")` just to make it "easier to find": a prefix can match multiple accounts, breaking unique user identification.

Conversely, when building a directory search autocomplete box, `like` can make sense if base/scope and result counts are bounded and sensitive attributes are excluded.

### 4.3. Substring Queries Have a Cost

Patterns with leading wildcards, such as `*Anh*`, can be difficult to accelerate with standard prefix indexes. Cost depends on indexing strategy, matching rules, and server execution.

**Do not rely on `countLimit(30)` as the sole defense against overly broad searches.** The server may still evaluate many entries before returning 30 results. Narrow the base, pick the right scope, request only needed attributes, and apply query rate policies.

## 5. `gte` and `lte`: Comparisons Using Ordering Matching Rules

`gte` stands for **greater than or equal**; `lte` stands for **less than or equal**.

In LDAP filters:

~~~ldap
(employeeLevel>=3)
(employeeLevel<=7)
~~~

With Spring LDAP query builder:

~~~java
LdapQuery atLeastThree = LdapQueryBuilder.query()
        .base("ou=people")
        .where("employeeLevel").gte("3");

LdapQuery atMostSeven = LdapQueryBuilder.query()
        .base("ou=people")
        .where("employeeLevel").lte("7");
~~~

**Important:** `employeeLevel` here is an **illustrative attribute** that must be defined in the LDAP server's schema with an appropriate syntax and **ordering matching rule** (such as integer ordering). If the server does not recognize the attribute or does not support ordering, the query may not return expected results or may trigger a matching error; do not assume Java-style comparisons are applied.

### 5.1. Comparisons Follow the Schema, Not the Java Parameter Type

Notice the examples pass **strings** like `"3"` and `"7"`. The builder constructs the assertion value and filter. The **LDAP server** performs the comparison based on the attribute's matching rule.

For string attributes compared lexicographically, `"10"` can sort before `"2"`, unlike numeric comparison. Only for attributes with an appropriate integer ordering matching rule are values `10` and `2` compared numerically as expected.

You cannot infer solely from field names like `grade`, `salary`, or `employeeNumber` that the server will perform numeric comparisons. Check the actual **schema**, not just the field name or how values look.

### 5.2. Combining `gte` and `lte` into a Range

Suppose the schema has an integer `employeeLevel` attribute with an ordering matching rule. Business requirement: find only employees whose level is from 3 to 7, inclusive.

~~~java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public final class EmployeeLevelQueries {
    private EmployeeLevelQueries() {}

    public static LdapQuery betweenThreeAndSeven() {
        return LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .countLimit(100)
                .attributes("uid", "cn", "employeeLevel")
                .where("objectClass").is("inetOrgPerson")
                .and("employeeLevel").gte("3")
                .and("employeeLevel").lte("7");
    }
}
~~~

Logical filter:

~~~ldap
(&(objectClass=inetOrgPerson)(employeeLevel>=3)(employeeLevel<=7))
~~~

This is the **intersection of two conditions**: each entry must simultaneously be at least 3 and at most 7. Never turn the two conditions into OR when the business requirement is a range.

`gte`/`lte` do not automatically validate that `min <= max` according to the intended data type. When receiving bounds from an HTTP request, validate ordering and valid limits in the business layer before converting them into schema-compatible assertion values.

### 5.3. Distinguishing Dates, Timestamps, and Numeric Strings

Some directories use timestamp attributes in LDAP `GeneralizedTime` syntax. Others store dates in custom-formatted strings. **You cannot assume** every date-holding attribute supports accurate ordering.

If the application needs to query by account creation date, expiration date, or level, you should:

- Identify the actual attribute on the server.
- Read the schema: syntax, equality matching rule, and ordering matching rule.
- Normalize timestamps/numbers to the exact required syntax before calling the builder.
- Test boundary values, time zones, and data formats.
- Avoid inventing a string attribute and expecting `gte`/`lte` to treat it as a number or timestamp automatically.

Across servers supporting different time/number attributes, the logic may require dedicated adapters rather than a single filter shared across all products.

## 6. Combining Operators in One `LdapQuery`

A practical requirement: find employees in levels 3–7 **and** whose name starts with `Lin`, reading only `uid`, `cn`, and `employeeLevel`:

~~~java
LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .searchScope(SearchScope.ONELEVEL)
        .countLimit(50)
        .timeLimit(2000)
        .attributes("uid", "cn", "employeeLevel")
        .where("objectClass").is("inetOrgPerson")
        .and("cn").like("Lin*")
        .and("employeeLevel").gte("3")
        .and("employeeLevel").lte("7");
~~~

Logically equivalent filter expression:

~~~ldap
(&(objectClass=inetOrgPerson)(cn=Lin*)(employeeLevel>=3)(employeeLevel<=7))
~~~

When you need to match either of two exact accounts, you can use OR:

~~~java
LdapQuery eitherUid = LdapQueryBuilder.query()
        .base("ou=people")
        .where("uid").is("linh")
        .or("uid").is("mai");
~~~

Filter:

~~~ldap
(|(uid=linh)(uid=mai))
~~~

For more complex AND/OR conditions, check the grouping capabilities of your project's query builder version or construct filters using `AndFilter`, `OrFilter`, `EqualsFilter`, and related classes. **Do not add parentheses via string concatenation** if input data has not been encoded.

### 6.1. Choosing the Right Operator for Your Intent

| Business Intent | Usually Appropriate Operator | Avoid |
| --- | --- | --- |
| Exact `uid` lookup | `is` | `like(uid + "*")` just to match more accounts |
| Prefix name suggestions | `like` with application-built wildcard | Letting clients submit arbitrary filter strings |
| Minimum level filter | `gte` on an attribute with ordering | Assuming every string number field compares numerically |
| Maximum level filter | `lte` on an attribute with ordering | Replacing limits with client-side Java comparisons after fetching everything |
| Inclusive range filter | AND of `gte` and `lte` | OR of two bound conditions |
| Attribute existence check | Presence filter `(mail=*)` | Using `is("*")` instead of presence |

In the last row, `is("*")` searches for a **literal asterisk** when properly escaped by the builder; it is not equivalent to presence. To check attribute existence, use the library's presence filter API or a properly structured `(mail=*)` filter.

## 7. Executing Queries with `LdapTemplate`

`LdapQueryBuilder` only constructs the query. To retrieve data, pass the query to `LdapTemplate.search` with a mapper:

~~~java
import java.util.List;
import javax.naming.directory.Attribute;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

public final class EmployeeDirectoryService {
    private final LdapTemplate template;

    public EmployeeDirectoryService(LdapTemplate template) {
        this.template = template;
    }

    public List<EmployeeView> findByQuery(LdapQuery query) {
        return template.search(query,
                (AttributesMapper<EmployeeView>) attributes -> {
                    Attribute uid = attributes.get("uid");
                    Attribute cn = attributes.get("cn");
                    if (uid == null || cn == null) {
                        throw new IllegalStateException(
                                "LDAP entry is missing uid or cn");
                    }
                    return new EmployeeView(
                            String.valueOf(uid.get()),
                            String.valueOf(cn.get()));
                });
    }

    public record EmployeeView(String uid, String fullName) {}
}
~~~

The example intentionally requires both mandatory attributes instead of silently turning data errors into empty strings. Production code should consider:

- How the schema represents multi-valued attributes and how to handle missing values.
- Restricting **which attributes are returned**, especially when sensitive data exists.
- Receiving zero entries does not mean the LDAP server completed successfully in every situation; distinguish timeouts/referrals and incomplete results.
- A query returning multiple entries does not prove `uid` is unique; uniqueness requires server and business policies.
- Read operations should use **LDAPS or StartTLS** with certificate verification and an account granted only necessary read privileges.

### 7.1. Search Limits Do Not Replace Scope or ACLs

For example, `countLimit(50)` requests capping the number of returned entries; `timeLimit(2000)` in Spring LDAP/JNDI APIs typically denotes **milliseconds**. The LDAP server still maintains its own administrative limits. Neither replaces `SearchScope`, filters, or base constraints.

**Do not load the entire directory and then apply Java `stream().limit(50)`** when you only need 50 results: the application may have already received massive data from the server. At the same time, do not treat results hitting a limit as a complete list. If multi-page traversal is needed, check server-supported LDAP paged results mechanisms and set overall caps.

### 7.2. Query Builder Does Not Handle Authentication Itself

An application may locate an account via `.where("uid").is(uid)`, obtain its DN, and then invoke an authentication mechanism. However, **search and authentication bind are two distinct operations**. Never mark login as successful merely because an entry was found. When password authentication is needed, protect the TLS channel, reject empty passwords, and enforce authorization separately after authentication.

## 8. Protecting Filters from LDAP Injection and Overly Broad Results

LDAP filters have special syntax characters: `*`, `(`, `)`, `\`, and NUL. In RFC 4515 string form, if you want to search for these characters as **literal values**, they must be properly escaped, for example:

| Literal Character | Assertion Value Representation |
| --- | --- |
| `*` | `\2a` |
| `(` | `\28` |
| `)` | `\29` |
| `\` | `\5c` |
| NUL | `\00` |

Broken code:

~~~java
// UNSAFE: HTTP input is placed directly into filter syntax.
String rawFilter = "(&(objectClass=inetOrgPerson)(uid=" + uid + "))";
~~~

With `uid` set to `*)(uid=*`, the string can become:

~~~ldap
(&(objectClass=inetOrgPerson)(uid=*)(uid=*))
~~~

Instead of looking up one exact UID, the query becomes a presence condition on `uid` and can match far more accounts.

With `is(uid)`, the builder expresses equality using the input as a **value**, preventing users from injecting filter operators. With `like(pattern)`, also note that **wildcards are part of an intentional pattern**; restrict how users supply patterns and add `*` only where the application allows.

**Validation, escaping, and authorization are three independent layers:**

- **Validation:** does the value conform to allowed length, format, range, and feature rules?
- **Escaping/builder:** is the value converted into a syntactically valid assertion value without altering filter structure?
- **Authorization/ACL:** are the caller and LDAP account authorized to read the matching data?

Adding TLS protects the transport channel, but it **does not fix** concatenating input into filters. Building DNs via string concatenation is another bug: DN escaping (RFC 4514) and filter escaping (RFC 4515) are not the same thing.

## 9. When Should You Inspect the Schema Before Writing `gte`/`lte`?

An easily confusing scenario: a developer has an `employeeCode` attribute containing values like `"1"`, `"2"`, and `"10"`, and writes:

~~~java
LdapQuery query = LdapQueryBuilder.query()
        .where("employeeCode").gte("2");
~~~

The query builder syntax may be valid, yet the results might not match arithmetic expectations:

- If `employeeCode` is a Directory String with character-based ordering, values may sort lexicographically rather than numerically.
- If the schema declares no ordering matching rule, the filter cannot perform the expected ordered comparison.
- If the server uses custom rules, a deployment-specific attribute or matching rule may be required.
- If an entry contains a malformed value, you need to know how the server handles syntax and validation.

**The right design approach:** identify the attribute, syntax, equality/ordering matching rules, and data type in the schema; only then choose `gte`/`lte`. For complex reporting calculations, LDAP may not be the best engine for all comparisons compared to a relational database.

### 9.1. Comparing Two Condition Layers

| Layer | Example | Responsibility |
| --- | --- | --- |
| **Java business logic** | `minLevel <= maxLevel`; level from 1 to 10 | Validating data received by the API |
| **LDAP filter** | `(employeeLevel>=3)` and `(employeeLevel<=7)` | Server evaluates per schema/matching rule |

Do not assume Java validation replaces server-side filtering, and do not expect LDAP filters to inherently know business rules like "levels only range from 1 to 10".

## 10. Hands-On Testing for Each Operator

Use a **test LDAP server** with base `dc=example,dc=org`, branch `ou=people`, and an appropriate schema. Illustrative LDIF data for `is`/`like`:

~~~ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org

dn: uid=mai,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: mai
cn: Mai Tran
sn: Tran
mail: mai@example.org
~~~

Parent entries are assumed to exist already. For `gte`/`lte`, **add the `employeeLevel` attribute to the test schema** with integer syntax and an ordering matching rule, then set `3` for Linh and `8` for Mai. Do not add an undefined custom attribute and expect the server to accept it automatically.

| Test Case | Intended Query/Filter | Expected on Sample Data |
| --- | --- | --- |
| Exact `is` | `(uid=linh)` | Linh |
| Different `is` | `(uid=mai)` | Mai |
| `like` prefix | `(cn=Lin*)` | Linh |
| `like` suffix | `(cn=*Tran)` | Mai |
| `like` contains | `(cn=*inh*)` | Linh |
| `gte` threshold 5 | `(employeeLevel>=5)` | Mai, with numeric ordering |
| `lte` threshold 5 | `(employeeLevel<=5)` | Linh, with numeric ordering |
| `gte AND lte` 3 to 7 | `(&(employeeLevel>=3)(employeeLevel<=7))` | Linh |
| Equality with literal asterisk | `(uid=an\2ab)` | Matches neither sample entry |
| `like` with invalid prefix | Input is only `*` | Application rejects per policy |
| Attribute lacking ordering | Using `gte` on an attribute not permitted by schema | Do not assume valid comparison; inspect server response/error |

### 10.1. Integration Testing Steps

1. Configure `LdapContextSource` pointing to a test LDAP server over TLS with the appropriate base.
2. Verify `LdapTemplate` can read OUs/entries using a service account granted only minimal required permissions.
3. Run each `is` and `like` query with the **same base/scope**, comparing returned DNs and actual attributes.
4. Configure an attribute with an integer ordering matching rule on the test server; run `gte`/`lte` at low, high, and mid boundaries.
5. Test dangerous inputs `*`, `(`, `)`, `\`, and Unicode to confirm input never alters filter structure.
6. Verify behavior for missing attributes, insufficient ACLs, unsupported matching rules, time limits, and server interruptions.
7. Confirm the service layer distinguishes "no results" from "failed to fetch data due to error".

### 10.2. Unit Tests for Validation and Builder

Here is a JUnit 5 example testing only **the application's input policy** and successful query construction:

~~~java
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.query.LdapQuery;

class EmployeeNameQueriesTest {
    @Test
    void acceptedPrefixBuildsQuery() {
        LdapQuery query =
                EmployeeNameQueries.startsWithAsciiLetters("Lin");
        assertNotNull(query);
    }

    @Test
    void wildcardFromClientIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> EmployeeNameQueries.startsWithAsciiLetters("*"));
    }

    @Test
    void tooShortPrefixIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> EmployeeNameQueries.startsWithAsciiLetters("L"));
    }
}
~~~

Unit tests do not prove the LDAP server evaluates ordering or substrings as expected. **Matching rules, schema, permissions, TLS, and server behavior must be integration-tested**. If adding custom attributes, verify against the real schema and fixture rather than merely mocking `LdapTemplate`.

## 11. Common Issues and Fixes

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| `is("Lin*")` does not find names prefixed with `Lin` | `is` expresses equality; `*` is treated as literal | Use `like("Lin*")` when substring matching is actually desired |
| `like("*")` returns too many entries | Allowing arbitrary wildcards from clients | Control patterns and restrict base/scope |
| `gte("2")` gives odd results with `"10"` | Attribute compares as string or lacks proper ordering | Review schema/matching rule, use the right attribute |
| `lte` matches no entries | Attribute missing, invalid syntax, or server lacks ordering support | Check schema and stored data |
| Filter errors or unexpectedly broad results | Manually concatenating input into filters | Use the builder and escape assertion values |
| Valid data yet empty search | Wrong base DN, search scope, ACL, or alias/referral | Check each factor independently |
| Missing entries in child OUs | Currently using `ONELEVEL` | Use `SUBTREE` only when business logic requires it |
| Slow execution with `like("*...*")` | Leading wildcard and overly broad filter | Restrict query, check indexes/server tuning |
| Network/TLS error treated as no data | Catching all exceptions and returning an empty list | Classify exceptions and partial result states |

Never substitute using a higher-privilege bind account for fixing a broken query. If a service account lacks required read permissions, determine exact ACLs and grant **least privilege**.

## 12. Self-Assessment Questions

**Question 1.** Are `.where("uid").is("linh")` and `.where("uid").like("linh")` completely identical?

**Answer:** They should not be treated as semantically equivalent. `is` uses the equality matching rule; `like` targets substring pattern matching. When exact identifiers are needed, choose `is`.

**Question 2.** To find names starting with `Lin`, which operator should be used?

**Answer:** Use `like` with pattern `Lin*`, but if the prefix comes from user input, validate/escape the literal part and let only the application insert the wildcard.

**Question 3.** Does `gte("3")` mean Java will convert every attribute to an integer and compare?

**Answer:** No. The LDAP server evaluates the filter using the attribute's ordering matching rule. Verify that the schema supports it and that the rule matches the data type.

**Question 4.** For an inclusive level range of 3–7, should you use AND or OR between `gte` and `lte`?

**Answer:** Use AND: `(&(employeeLevel>=3)(employeeLevel<=7))`, provided the schema supports an appropriate ordering rule.

**Question 5.** Why cannot `.is(uid)` replace authentication?

**Answer:** It only searches for an entry. Authentication must happen via LDAP bind, IdP, or an equivalent mechanism, and authorization is performed separately.

**Question 6.** When `like("Lin*")` matches more than 30 entries but the application displays only the first 30, can you conclude the entire directory has only 30 matches?

**Answer:** No. A result limit does not prove the dataset is complete. Check search status, server limits, and pagination mechanisms if needed.

**Question 7.** Should you use manual `String.replace` calls to escape parentheses, asterisks, and backslashes when building filters?

**Answer:** No. Use a filter/query builder with clear semantics, control wildcards and attribute names, and test with special characters.

**Key takeaway:** **`is`** is for equality, **`like`** is for controlled substring wildcard patterns, and **`gte`/`lte`** are for comparisons backed by an appropriate **ordering matching rule**. In Spring LDAP, use the builder to keep filter structure safe and combine it with base/scope, TLS, ACLs, search limits, and testing against a real server.
