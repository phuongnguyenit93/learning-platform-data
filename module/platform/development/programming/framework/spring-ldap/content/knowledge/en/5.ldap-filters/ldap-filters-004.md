# Greater-Than-or-Equal and Less-Than-or-Equal Filters in LDAP

## 1. When do you need range-based filtering?

An application using **Spring LDAP** commonly finds entries with equality conditions, such as `(uid=alice)`. However, many use cases require specifying a **lower bound**, an **upper bound**, or a **value range**:

- Finding accounts created on or after a specific timestamp.
- Listing entries modified before a given cutoff time for operational auditing.
- Filtering a numeric attribute that has an ordering matching rule, if supported by the directory schema.
- Combining a range condition with `objectClass`, account status, or a specific OU branch.

LDAP provides two ordering comparison operators in **search filter** syntax:

```ldap
(attribute>=value)
(attribute<=value)
```

Here `>=` is **greater-than-or-equal**, and `<=` is **less-than-or-equal**. Both are **inclusive** of the boundary value. These are LDAP filter operators, not DN, Java, or SQL syntax.

This lesson belongs to the **LDAP Filters** chapter and focuses on building, executing, and interpreting the results of these two filter types in Spring LDAP. Using them properly requires understanding schemas, matching rules, DNs/base DNs, search scopes, escaping, and how to test queries securely against a directory service.

## 2. Syntax and meaning of `>=` and `<=`

### 2.1. Filtering from a lower bound upward

For example, finding entries created no earlier than 00:00 UTC on January 1, 2026:

```ldap
(createTimestamp>=20260101000000Z)
```

`createTimestamp` is an operational attribute that typically stores an entry's creation time in LDAP **Generalized Time** format. The string `20260101000000Z` represents a UTC timestamp. An entry created **at that exact** timestamp also matches because the operator is inclusive.

### 2.2. Filtering up to an upper bound

For example, finding entries created no later than 23:59:59 UTC on January 31, 2026:

```ldap
(createTimestamp<=20260131235959Z)
```

This condition is also inclusive of the boundary value. Some servers record timestamps with fractional-second precision; a value like `20260131235959.5Z` is **after** `20260131235959Z`, so it falls outside the range in the example above. When exact day boundaries are required, verify the time representation and precision supported by your server.

### 2.3. Creating a closed range with AND

To find entries created between 00:00 UTC on January 1 and 23:59:59 UTC on January 31, 2026 (inclusive):

```ldap
(&(createTimestamp>=20260101000000Z)(createTimestamp<=20260131235959Z))
```

The `&` construct is **AND**, requiring both conditions to be true. This forms a **closed interval** `[lower, upper]` since both endpoints are included. For a single-valued timestamp attribute like `createTimestamp`, this means the value must fall between the two timestamps according to the server's matching rule.

If you only want entries of type `inetOrgPerson`, you can add a condition:

```ldap
(&(objectClass=inetOrgPerson)
  (createTimestamp>=20260101000000Z)
  (createTimestamp<=20260131235959Z))
```

The expression above wraps lines for readability. When passing it to LDAP clients, use a single valid filter string with no unintended whitespace between components, for example:

```ldap
(&(objectClass=inetOrgPerson)(createTimestamp>=20260101000000Z)(createTimestamp<=20260131235959Z))
```

### 2.4. Quick interpretation table

| Filter | Question the filter answers | Boundary inclusivity |
| --- | --- | --- |
| `(attr>=x)` | Is the attribute value greater than or equal to `x`? | Includes `x` |
| `(attr<=x)` | Is the attribute value less than or equal to `x`? | Includes `x` |
| `(&(attr>=a)(attr<=b))` | Are both boundary conditions satisfied? | Includes `a` and `b` if comparison applies |
| `(|(attr<=a)(attr>=b))` | Does the attribute satisfy the lower bound **or** the upper bound? | Includes `a` and `b` |
| `(attr=*)` | Does the entry have at least one value for the attribute? | Presence check, no ordering comparison |

In the table above, `attr`, `x`, `a`, and `b` are illustrative placeholders. In real queries, replace them with valid schema attribute names and values.

## 3. Prerequisite: the attribute must have an ordering matching rule

The most common misconception is assuming LDAP automatically compares every attribute numerically or lexicographically. **Not all attributes support ordering comparisons.**

An LDAP schema can define matching rules such as:

- **Equality matching rule**: handles equality conditions, such as `(uid=alice)`.
- **Ordering matching rule**: handles `>=` and `<=` conditions.
- **Substring matching rule**: handles partial string conditions using `*`, if supported by the attribute.

An attribute type may support equality without declaring an ordering rule. In that case, `(someAttribute>=x)` might not return expected results, or the server may return an inappropriate matching error such as LDAP result code **18 (`inappropriateMatching`)**. Exact behavior depends on the schema and server implementation.

### 3.1. Numeric comparison differs from string comparison

Suppose there is a **custom-defined** attribute named `appScore` with integer syntax and an integer ordering matching rule. Then:

```ldap
(appScore>=10)
```

is evaluated in **numeric order**, provided the server actually supports the declared attribute and matching rule. The value `12` is greater than `10`, while `9` does not match.

Conversely, a string attribute with lexicographical ordering does not follow numeric order. For example, under some string comparisons, `"100"` comes before `"20"`. **Do not cast types mentally or run range filters directly on a string attribute to simulate numeric comparisons**, unless the directory's schema and normalization rules have been verified.

`appScore` in this lesson is a hypothetical attribute for illustration, **not a default attribute** of `inetOrgPerson`. To use it in practice, an administrator must define the attribute type, its ordering matching rule, and an object class allowing it; the application does not create schemas via `LdapTemplate`.

### 3.2. Timestamps require the proper format and time zone

With a Generalized Time attribute and a suitable matching rule, the server can compare timestamps in chronological order. Normalize inputs to UTC when building the filter, such as `20260101000000Z`, rather than comparing display-formatted date strings like `01/01/2026`.

When handling dates in Java:

```java
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;

DateTimeFormatter ldapUtcTime = DateTimeFormatter
        .ofPattern("uuuuMMddHHmmss'Z'")
        .withZone(ZoneOffset.UTC);

String threshold = ldapUtcTime.format(
        Instant.parse("2026-01-01T00:00:00Z"));
// threshold = "20260101000000Z"
```

The formatter above uses **second** precision in UTC. If business logic requires milliseconds, align rounding rules and query boundaries with the format supported by your LDAP server. Never mix a local timezone value into a string ending with `Z`.

## 4. Practicing queries with `ldapsearch`

Suppose a test LDAP server has the branch `ou=people,dc=example,dc=org` and user entries with a queryable `createTimestamp` attribute. One way to test a lower-bound condition:

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=directory-reader,ou=system,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(createTimestamp>=20260101000000Z)" \
  dn cn createTimestamp
```

To query a closed range:

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=directory-reader,ou=system,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(createTimestamp>=20260101000000Z)(createTimestamp<=20260131235959Z))" \
  dn cn createTimestamp
```

Key parameters to note:

| Parameter | Role |
| --- | --- |
| `-H "ldaps://..."` | Connects to LDAP over TLS (requires properly configured certificate trust) |
| `-D ... -W` | Uses an authorized bind DN and prompts interactively for the password |
| `-b ...` | Root DN of the search operation |
| `-s sub` | Searches the subtree under the base DN, including the base and child entries |
| Quoted filter | Condition evaluated by the server against each entry in scope |
| `dn cn createTimestamp` | Requests only specific attributes to return; `createTimestamp` is typically an operational attribute |

If no results appear, check in order: **base DN**, **search scope**, read permissions, attribute presence, schema configuration, and timestamps. Do not conclude that `>=` is broken when the target entry lives in another branch or is hidden from the bind account. LDAP servers may not expose `createTimestamp`, may disallow filtering on it, or may apply different access rules.

## 5. Building filters in Spring LDAP

### 5.1. Configuring `ContextSource` and `LdapTemplate`

Spring LDAP uses `ContextSource` to manage LDAP connections and `LdapTemplate` to perform searches, reads, or modifications. Minimal example using externalized configuration:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
class LdapConfiguration {

    @Bean
    LdapContextSource contextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.bind-dn}") String bindDn,
            @Value("${app.ldap.bind-password}") String password) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        return source;
    }

    @Bean
    LdapTemplate ldapTemplate(LdapContextSource source) {
        return new LdapTemplate(source);
    }
}
```

```yaml
# application.yml
app:
  ldap:
    url: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    bind-dn: ${LDAP_BIND_DN}
    bind-password: ${LDAP_BIND_PASSWORD}
```

This is an example connection setup. With `base = dc=example,dc=org`, a search call with relative base `ou=people` queries under `ou=people,dc=example,dc=org`. Base DN and filter have independent roles: **base defines the root scope**, while filter defines the **selection criteria** within that scope.

### 5.2. Using `GreaterThanOrEqualsFilter` and `LessThanOrEqualsFilter`

Spring LDAP provides filter objects to build syntax safely instead of manual string concatenation. For finding accounts created within a time range, you can combine them with `AndFilter`:

```java
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.List;
import javax.naming.directory.Attribute;
import javax.naming.directory.SearchControls;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.filter.GreaterThanOrEqualsFilter;
import org.springframework.ldap.filter.LessThanOrEqualsFilter;
import org.springframework.stereotype.Repository;

@Repository
class DirectorySearchRepository {
    private static final DateTimeFormatter LDAP_UTC =
            DateTimeFormatter.ofPattern("uuuuMMddHHmmss'Z'")
                    .withZone(ZoneOffset.UTC);

    private final LdapTemplate ldapTemplate;

    DirectorySearchRepository(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    List<String> findNamesCreatedBetween(
            Instant fromInclusive, Instant toInclusive) {
        if (fromInclusive.isAfter(toInclusive)) {
            throw new IllegalArgumentException("Invalid time range");
        }

        String from = LDAP_UTC.format(fromInclusive);
        String to = LDAP_UTC.format(toInclusive);

        AndFilter filter = new AndFilter();
        filter.and(new EqualsFilter("objectClass", "inetOrgPerson"));
        filter.and(new GreaterThanOrEqualsFilter("createTimestamp", from));
        filter.and(new LessThanOrEqualsFilter("createTimestamp", to));

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[] {"cn", "createTimestamp"});

        return ldapTemplate.search(
                "ou=people",
                filter.encode(),
                controls,
                (AttributesMapper<String>) attrs -> {
                    Attribute cn = attrs.get("cn");
                    return cn == null ? "" : String.valueOf(cn.get());
                }
        );
    }
}
```

Flow explanation:

1. `Instant` represents a timezone-independent point in time; the formatter converts it to UTC Generalized Time at second precision.
2. `GreaterThanOrEqualsFilter` and `LessThanOrEqualsFilter` express the two boundaries; `AndFilter` requires both to be satisfied while restricting `objectClass`.
3. `filter.encode()` produces a proper LDAP filter string. Passing values into filter classes avoids concatenating user data directly into LDAP syntax.
4. `SearchControls` constrains the scope and explicitly requests the attributes to return. `createTimestamp` is typically omitted when only standard attributes are requested.
5. `LdapTemplate.search(...)` runs the search and maps each entry to its `cn` name; the application should define explicit handling when an optional attribute is missing.

In this example, timestamps are truncated to seconds during formatting. Therefore, passing an `Instant` with nanoseconds can alter boundary semantics when formatted. In real applications, require second-precision timestamps or normalize explicitly according to business rules before calling the repository.

`Filter` classes make building the **expression** safer, but they do not verify whether the attribute type has an ordering matching rule, whether the user is authorized to search that attribute, or whether the query is optimized with an index.

### 5.3. When only one threshold is needed

You do not have to provide both conditions. To filter entries created from a certain timestamp onward, use it alone:

```java
String filter = new GreaterThanOrEqualsFilter(
        "createTimestamp", "20260101000000Z").encode();
// (createTimestamp>=20260101000000Z)
```

Or to filter up to a specific timestamp:

```java
String filter = new LessThanOrEqualsFilter(
        "createTimestamp", "20260131235959Z").encode();
// (createTimestamp<=20260131235959Z)
```

If you are using `LdapClient` in a Spring LDAP version that supports the fluent API, you can pair it with `Filter`/builders according to that version's API. ODM maps entries to Java classes, but it does not alter the matching rule semantics of search conditions. Whether you choose `LdapTemplate`, `LdapClient`, or ODM, the LDAP server still evaluates the filter.

## 6. Common misconceptions with ordering comparisons

### 6.1. LDAP has no standard `>` and `<` operators in filter syntax

The two standard ordering operators are `>=` and `<=`. Do not use directly:

```text
(appScore>10)   # Not standard greater-than filter syntax
(appScore<20)   # Not standard less-than filter syntax
```

If a requirement strictly needs **greater than** a threshold on a single-valued attribute, you can sometimes express it with `>=` combined with negating equality:

```ldap
(&(appScore>=10)(!(appScore=10)))
```

However, this pattern is only valid when the matching rules and attribute model support that deduction. For **multi-valued** attributes, the outcome can differ from "there exists a value greater than 10". Thus, if the schema allows multi-valued attributes, carefully verify semantics before rewriting strict comparisons.

### 6.2. Conditions on a multi-valued attribute can match **two different values**

Suppose a hypothetical multi-valued attribute `appScore` holds **two values**: `10` and `90`. The filter:

```ldap
(&(appScore>=50)(appScore<=70))
```

can match the entry even though **neither value** lies in `[50, 70]`: `90` satisfies `>=50`, and `10` satisfies `<=70`. Each filter component is evaluated independently under LDAP matching semantics. AND does not force both comparisons to apply to the **same value** of a multi-valued attribute.

When you need a range over a single value, use an attribute constrained to single-valued (`SINGLE-VALUE`) or redesign the query/data model to reflect the requirement accurately. `createTimestamp` belongs to operational attributes that are typically single-valued, making it well suited for illustrating time ranges.

### 6.3. Missing values, read permissions, and non-matching results

An entry lacking the compared attribute normally does not match a filter requiring that attribute. For operational attributes like `createTimestamp`, however, whether the attribute is exposed, filterable, or visible to the bind account depends on the server. When a query returns an empty list, distinguish among:

- No entry truly satisfies the condition.
- The base DN/scope does not cover where the entry exists.
- Insufficient access permissions, or the server restricts searching on that attribute.
- The schema does not support ordering comparison for the attribute.
- The timestamp was converted with the wrong timezone or precision.

When an LDAP server cannot evaluate a matching rule, it may return an error or treat the assertion as not matching depending on semantics and implementation. Looking solely at result count is not enough to identify the root cause.

### 6.4. `>=` and `<=` do not determine ordering by Java data types

For example, Java can compare `BigDecimal`, `Instant`, or `String`, but the LDAP server applies the **attribute type's matching rule**. A query `(appScore>=100)` does not become a numeric comparison merely because the application used `Integer` or `BigDecimal` when building the filter. The server's schema must actually support the appropriate numeric comparison.

## 7. Escaping and protecting LDAP queries

For filters accepting external values, never concatenate strings like this:

```java
// Avoid building an LDAP filter from untrusted data like this:
String unsafe = "(createTimestamp>=" + userInput + ")";
```

According to LDAP filter syntax, characters in the **value** that require special encoding include:

| Original character | Encoding in filter value |
| --- | --- |
| `*` | `\2a` |
| `(` | `\28` |
| `)` | `\29` |
| `\` | `\5c` |
| NUL | `\00` |

This is escaping for **LDAP filters**, not DN/RDN escaping. When using `GreaterThanOrEqualsFilter`, `LessThanOrEqualsFilter`, or a safe filter builder, pass the **raw value** into the builder; do not double-escape it manually. In particular, if the application accepts attribute names from the client, restrict them to an **allowlist**: escaping values does not make an arbitrary attribute name safe to query.

Example building a filter with an unusual value on an attribute that has a suitable ordering rule:

```java
String encoded = new GreaterThanOrEqualsFilter(
        "customOrderedAttr", "a*b").encode();
// The * inside the value will be encoded as a literal data character.
```

Do not build a filter by concatenating `>=` and `userInput`; even queries without intentional wildcards can have their syntax broken if the input contains parentheses or backslashes. Beyond preventing injection, limit input length, query ranges, and searchable attributes to reduce the risk of overly broad or resource-intensive queries.

## 8. Search scope, performance, and error handling

### 8.1. Base DN and scope still define which data is evaluated

A filter cannot find entries outside the selected base DN. Suppose `ContextSource` has base `dc=example,dc=org` and you call `search("ou=people", ...)`; only entries within the search area starting at `ou=people,dc=example,dc=org` are inspected.

| Scope | Coverage relative to `ou=people` | When to use |
| --- | --- | --- |
| `OBJECT_SCOPE` / base | Only the `ou=people` entry itself | Checking attributes of the OU entry itself |
| `ONELEVEL_SCOPE` | Immediate child entries | When users are stored directly under the OU |
| `SUBTREE_SCOPE` | The OU entry and all descendants | When there are nested sub-OUs or multi-level searches are needed |

Choose the narrowest base that still covers the target data. A subtree query with a very wide threshold can return many entries; even a syntactically valid filter can cause heavy load if the attribute lacks an appropriate index.

### 8.2. Set limits instead of unbounded reads

You can use `SearchControls` to limit the entry count and wait time on the client side:

```java
SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setCountLimit(500L);
controls.setTimeLimit(5000); // milliseconds
controls.setReturningAttributes(new String[] {"cn", "createTimestamp"});
```

Client-side limits do not replace server-side rules and limits. For large directories, consider LDAP paging if supported by the server and if attributes are appropriately indexed. Connection pooling can reduce the cost of opening contexts in some environments, but it does not replace optimizing base, filter, and indexes; when enabling pooling, evaluate interactions with user-identity binds and TLS/StartTLS.

### 8.3. Distinguishing filter errors from connection and authorization errors

| Symptom | Possible causes | How to check |
| --- | --- | --- |
| Query returns empty | No matching entry, wrong base/scope, insufficient visibility permissions, or matching rule cannot be evaluated | Try an equality/presence filter on the right branch and check schema/ACLs |
| LDAP result code **18** | `inappropriateMatching`: matching operator is incompatible with the attribute | Verify whether the attribute has an ordering matching rule |
| LDAP result code **87** | `filterError`: invalid or unparseable filter | Check parentheses, operators, and escaping |
| LDAP result code **50** | `insufficientAccessRights`: missing permissions | Confirm bind account/ACLs; avoid escalating privileges |
| Timeout or size limit exceeded | Query too broad, weak index, or server limit | Narrow base/range, use paging and appropriate limits |
| TLS/bind/connection errors | Invalid certificate, wrong password, server unavailable | Check truststore, hostname, connection settings, and secure logs |

Some servers return different diagnostic codes or withhold detailed reasons for security policies. Do not turn every LDAP error into "no records found", because doing so hides operational failures. Also avoid exposing raw diagnostic messages containing internal DNs or sensitive data on public APIs.

## 9. Testing filters at boundary values

Using the **hypothetical** attribute `appScore` defined by an administrator as a single-valued integer with an ordering matching rule, consider this test dataset:

| UID | `appScore` | `(appScore>=50)` | `(appScore<=70)` | Within `[50,70]` |
| --- | ---: | :---: | :---: | :---: |
| `u40` | 40 | No | Yes | No |
| `u50` | 50 | Yes | Yes | Yes |
| `u60` | 60 | Yes | Yes | Yes |
| `u70` | 70 | Yes | Yes | Yes |
| `u80` | 80 | Yes | No | No |

With single-valued data and the proper matching rule, the range filter:

```ldap
(&(appScore>=50)(appScore<=70))
```

must select `u50`, `u60`, and `u70`. Cases **exactly on the two boundaries** (`50`, `70`) are especially important because they catch mix-ups between `>` and `>=` or `<` and `<=`.

### Recommended test cases

1. **Lower bound:** verify values below, equal to, and above the bound produce the expected results.
2. **Upper bound:** verify the same around the upper bound.
3. **Closed range:** confirm both boundaries are included and entries outside the range are excluded.
4. **Inverted bounds:** when `lower > upper`, the application layer must detect it and return a clear error before issuing the query.
5. **Missing/disallowed attribute:** use an entry without `appScore` or an under-privileged account to observe server behavior.
6. **Unsupported ordering:** run a controlled test on an equality-only attribute to see how your LDAP server responds.
7. **Multi-valued:** if the schema allows multiple values, explicitly test a case with values on both sides of the range and none inside it.
8. **Escaping:** test values containing `*`, `(`, `)`, and `\` on a suitable test attribute to confirm the builder does not break the filter.
9. **Timestamps:** test exactly at the boundary, one second before/after, and timestamps with fractional seconds if supported; verify UTC inputs.
10. **Transport:** run over LDAPS with a valid truststore and a read-only account scoped to the test branch.

To keep tests repeatable, use a dedicated development directory, synthetic data, a verified schema, and safe cleanup steps. A test suite that only asserts `filter.encode()` is not enough to prove the server actually has a compatible ordering matching rule; at least one integration test against the target LDAP server or an equivalent environment is needed.

## 10. Guided hands-on lab

Suppose you have a test LDAP directory containing users under `ou=people,dc=example,dc=org` and the server supports filtering on `createTimestamp`:

1. Read several entries and their `createTimestamp` field using `ldapsearch` over LDAPS; note the time format, timezone, and precision.
2. Pick the UTC cutoff `20260101000000Z`. Run `(createTimestamp>=20260101000000Z)` and compare results against each entry's timestamp.
3. Add the upper bound `(createTimestamp<=20260131235959Z)` using AND; verify the exact behavior at both boundaries.
4. Build the equivalent filter with `AndFilter`, `GreaterThanOrEqualsFilter`, and `LessThanOrEqualsFilter` in Spring LDAP. Print the filter's `encode()` string **without sensitive data** to verify syntax, then execute `LdapTemplate.search(...)`.
5. Narrow the search base from `dc=example,dc=org` to `ou=people,dc=example,dc=org`, and compare the difference in evaluated entries.
6. Test a timestamp outside the dataset, a range with equal bounds, and an inverted range. Record when an empty list is returned versus when validation rejects the input.
7. Inspect the schema of an attribute that supports equality without necessarily having ordering; explain why valid `(attr>=value)` syntax alone does not guarantee a meaningful comparison.

**Self-check questions:**

- Does `(modifyTimestamp>=20260101000000Z)` include an entry modified at exactly 00:00 UTC on January 1, 2026?
- Why can `(&(appScore>=50)(appScore<=70))` behave unexpectedly on a multi-valued attribute?
- What happens if `appScore` is defined as a string without an ordering matching rule?
- Why should you use Spring LDAP `Filter` objects instead of string concatenation from user input?
- When a range query returns empty, how do you distinguish "no matching data" from "wrong base DN" or "missing read permissions"?

## 11. Key takeaways

LDAP has two basic ordering comparison operators in search filters: **`>=`** and **`<=`**, both inclusive of the boundary value. Combine them with AND to form a range, while checking **multi-valued attribute** semantics and timestamp formatting. Whether values compare as expected depends on the server's **schema and ordering matching rule**, not on Java data types. In Spring LDAP, `GreaterThanOrEqualsFilter`, `LessThanOrEqualsFilter`, and `AndFilter` help construct readable filters and handle value escaping, while `LdapTemplate` executes queries within the selected base DN and scope. Combine input validation, TLS, least privilege, query limits, and testing against a real LDAP directory to filter data safely and accurately.
