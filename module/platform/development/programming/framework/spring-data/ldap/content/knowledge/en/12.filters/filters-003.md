# Substring, Prefix, and Suffix Conditions in LDAP Filters

In **Spring Data LDAP**, applications can search entries by attributes such as `uid`, `cn`, `sn`, or `mail` using repositories and `LdapTemplate`. Not every requirement is an equality comparison: an autocomplete box may need users whose names **start with** a phrase, a lookup screen may need names **containing** a fragment, or a business rule may need names **ending with** a suffix. LDAP represents these search types using **substring assertions** in search filters.

This lesson focuses on **substring, prefix, and suffix conditions**: LDAP syntax, building filters with Spring LDAP, distinguishing `*` as a wildcard from `*` as literal data, combining with other conditions, and trade-offs around performance, schema, and security.

## 1. Learning Objectives

After this lesson, you will be able to:

- Read and write prefix, suffix, and substring filters using RFC 4515 syntax.
- Distinguish **equality**, **presence**, and **substring** so you do not write the wrong condition.
- Use `LdapQueryBuilder` with `like(...)` when the wildcard pattern is controlled by the application.
- Build filters with fixed wildcards around **escaped input values** to prevent LDAP injection.
- Understand the difference between LDAP substring conditions and SQL `LIKE` or regular expressions.
- Constrain search base/scope, return minimal attributes, test for accurate results, and measure search cost.

## 2. Sample Data and Meaning of Wildcards

Suppose the directory has the following entries under `ou=people,dc=example,dc=com`:

```ldif
dn: uid=alice,ou=people,dc=example,dc=com
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen

dn: uid=alicia,ou=people,dc=example,dc=com
objectClass: inetOrgPerson
uid: alicia
cn: Alicia Tran
sn: Tran

dn: uid=bob,ou=people,dc=example,dc=com
objectClass: inetOrgPerson
uid: bob
cn: Bob Alice
sn: Alice

dn: uid=nguyen,ou=people,dc=example,dc=com
objectClass: inetOrgPerson
uid: nguyen
cn: Nguyen Alice
sn: Alice
```

These are representative attributes for search examples; a valid entry in a real directory must include all required `objectClass` values and mandatory attributes per the configured schema.

LDAP search filters use a string syntax such as:

```ldap
(cn=Alice Nguyen)
```

An **unescaped** asterisk `*` in a substring filter value denotes a position that can match any string, including an empty string. In LDAP, `*` is **not** a quantifier repeating the preceding character as in some regular expressions. Nor does it turn the entire filter into a regex.

| Intent | LDAP Filter | Meaning |
| --- | --- | --- |
| Exact match | `(cn=Alice Nguyen)` | Matches according to `cn`'s equality matching rule. |
| Attribute present | `(cn=*)` | Entry has `cn`; this is a **presence filter**. |
| Starts with | `(cn=Ali*)` | `cn` value starts with `Ali`. |
| Ends with | `(cn=*Alice)` | `cn` value ends with `Alice`. |
| Contains substring | `(cn=*Alice*)` | `cn` value contains `Alice` at any position. |
| Multiple ordered segments | `(cn=Al*Nguyen)` | Starts with `Al`, optionally followed by other content before ending with `Nguyen`. |

These examples assume the directory supports substring matching for the `cn` attribute. Case sensitivity, Vietnamese diacritics, and Unicode equivalence are governed by the **attribute's matching rule in the schema and the directory's implementation**; do not assume LDAP filters apply string comparisons identical to Java's `String.contains()`.

## 3. Prefix Condition: `prefix*`

A **prefix search** finds values starting with a fixed segment. The filter:

```ldap
(cn=Ali*)
```

against the sample data returns `Alice Nguyen` and `Alicia Tran`. The value `Bob Alice` does not match because `Ali` is not at the start.

### When Should You Use It?

- Suggesting users as someone types the first few letters of a name.
- Looking up codes with a conventional prefix, such as `uid=emp*`.
- Narrowing search scope when naming follows group-based conventions.

A prefix query is often easier for users to reason about than matching at any position. Depending on the server and indexes, it **may** be more favorable than a query with a leading wildcard, though you should measure on your actual directory.

### Writing with `LdapQueryBuilder`

Spring LDAP provides `org.springframework.ldap.query.LdapQueryBuilder`. When the pattern `Ali*` is an **application-defined constant**, you can use `like(...)`:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

LdapQuery prefixQuery = query()
        .base("ou=people")
        .searchScope(SearchScope.ONELEVEL)
        .attributes("uid", "cn")
        .where("cn").like("Ali*");

List<String> names = ldapTemplate.search(
        prefixQuery,
        (AttributesMapper<String>) attrs ->
                attrs.get("cn").get().toString()
);
```

In this example, `spring.ldap.base` might be configured as `dc=example,dc=com`. Then `base("ou=people")` is a DN **relative to the context base**. Scope `ONELEVEL` searches only direct children, and `attributes("uid", "cn")` requests only the fields needed by the mapper/UI.

**Note:** `like(...)` is intended for **search patterns with wildcards**. Do not concatenate request data directly such as `where("cn").like(prefixFromRequest + "*")` without proper control/escaping: `*` or other syntax supplied by a user can change the filter's meaning. Section 7 demonstrates how to safely add wildcards around encoded input.

## 4. Suffix Condition: `*suffix`

A **suffix search** selects values ending with a given segment:

```ldap
(cn=*Alice)
```

In the example, `Bob Alice` and `Nguyen Alice` match. `Alice Nguyen` does not match because `Alice` is at the beginning.

With an application-controlled pattern:

```java
LdapQuery suffixQuery = query()
        .base("ou=people")
        .searchScope(SearchScope.ONELEVEL)
        .where("cn").like("*Alice");
```

Do not confuse a value suffix with a **DN suffix**. The filter above compares the **`cn` attribute value**, which is completely different from checking whether an entry sits under the DN branch `ou=people,dc=example,dc=com`. Parent-child entry relationships are determined by search base and scope.

Suffix search is useful when data follows clear ending conventions, though leading wildcards can be harder for some servers/indexes to optimize. Do not assume every directory indexes substring queries with equal efficiency.

## 5. Substring Contains Condition: `*fragment*`

A **contains search** finds a segment located anywhere inside a value:

```ldap
(cn=*Alice*)
```

On the sample data, the filter matches `Alice Nguyen`, `Bob Alice`, and `Nguyen Alice`. This is a **substring** case, not an exact equality match.

Query builder example with a fixed pattern:

```java
LdapQuery containsQuery = query()
        .base("ou=people")
        .searchScope(SearchScope.ONELEVEL)
        .where("cn").like("*Alice*");
```

Some applications expose a "Search anywhere" box without limiting character count or results. On a large directory, filters like `*fragment*` can match many entries and create heavy load. Enforce a **minimum length** on the search string, restrict base/scope, cap result counts, and measure in practice. If the business requirement only needs autocomplete as a user types the beginning of a name, prefer prefix matching instead of defaulting to contains.

### Multiple Ordered Substring Segments

LDAP allows a search value to combine an initial segment, any number of middle segments, and a final segment:

```ldap
(cn=Al*ce*Nguyen)
```

This is a **substring assertion**: starts with `Al`, then contains `ce`, and ends with `Nguyen`, in that exact order. Other characters may appear between segments. This syntax does not mean "contains three words in any order", nor does it imply sorting or numeric comparison.

Consider the complexity of this search type: users may struggle to predict results if the UI does not explain how segments are matched.

## 6. Comparing Equality, Presence, and Substring

The following filters are **not equivalent**:

```ldap
(uid=alice)       # Equality: uid equals alice per the matching rule.
(uid=*)           # Presence: uid exists.
(uid=ali*)        # Prefix: uid starts with ali.
(uid=*ice)        # Suffix: uid ends with ice.
(uid=*lic*)       # Contains: uid contains lic.
(uid=\2a)         # Equality: uid contains the literal asterisk character.
```

The commented lines above are for illustration and are **not a single filter string** to send verbatim to LDAP. When calling the API, each filter must be a valid expression without trailing `# ...` comments.

Key point: `(uid=*)` is a **presence filter**, whereas `(uid=\2a)` represents the literal value `*`. The difference lies in whether the asterisk is escaped.

In Spring LDAP, exact matching should use `is(...)`:

```java
LdapQuery exactUid = query()
        .base("ou=people")
        .where("uid").is(uidFromRequest);
```

The `is(...)` API treats the value as data in an equality filter; do not switch to `like(...)` just to search for a user-provided string when wildcards are not required.

## 7. User Input and Wildcards: Context-Appropriate Encoding

### 7.1. The Problem with Direct Input Concatenation

Suppose a name lookup page uses:

```java
// Unsafe: user input can alter the filter pattern.
String filter = "(cn=*" + searchTextFromRequest + "*)";
```

If a user enters `*`, the resulting filter becomes `(cn=***)`, which can unexpectedly broaden the search and behave differently from "find an asterisk character". Input containing `(`, `)`, `\`, or a NUL byte can also break syntax.

**RFC 4515** specifies how to escape values in search filters:

| Character to match as data | Representation in filter |
| --- | --- |
| `*` | `\2a` |
| `(` | `\28` |
| `)` | `\29` |
| `\` | `\5c` |
| NUL (U+0000) | `\00` |

You must **escape the data portion first, then intentionally add wildcards**. Do not use DN/RDN escaping functions for filters: DNs follow a different syntax (RFC 4514).

### 7.2. Using `LdapEncoder.filterEncode` for the Literal Part

Spring LDAP provides `org.springframework.ldap.support.LdapEncoder.filterEncode(...)` to encode filter values. When an API needs to let users pick a match mode and enter a **literal string**, the application can fix the attribute name and filter structure:

```java
import java.util.List;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapEncoder;

public class PersonNameSearch {
    public enum MatchMode {
        EXACT, STARTS_WITH, ENDS_WITH, CONTAINS
    }

    private final LdapTemplate ldapTemplate;

    public PersonNameSearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public static String cnFilter(String literal, MatchMode mode) {
        if (literal == null || literal.isBlank()) {
            throw new IllegalArgumentException("Keyword must not be blank");
        }
        if (literal.length() > 80) {
            throw new IllegalArgumentException("Keyword is too long");
        }
        if (mode == null) {
            throw new IllegalArgumentException("Missing search mode");
        }

        // Encode only the data. The * characters below are added by the application.
        String encoded = LdapEncoder.filterEncode(literal);
        String assertion = switch (mode) {
            case EXACT -> encoded;
            case STARTS_WITH -> encoded + "*";
            case ENDS_WITH -> "*" + encoded;
            case CONTAINS -> "*" + encoded + "*";
        };

        // objectClass and cn are attribute names fixed by the application.
        return "(&(objectClass=inetOrgPerson)(cn=" + assertion + "))";
    }

    public List<String> searchNames(String keyword, MatchMode mode) {
        String filter = cnFilter(keyword, mode);

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[] {"cn"});
        controls.setCountLimit(100);
        controls.setTimeLimit(2000);

        return ldapTemplate.search(
                "ou=people",
                filter,
                controls,
                (AttributesMapper<String>) attrs ->
                        attrs.get("cn").get().toString()
        );
    }
}
```

For example, input `Al*ce` with mode `CONTAINS` produces `(cn=*Al\2ace*)`: the asterisk entered by the user becomes a **literal character to match**, while the leading and trailing asterisks are wildcards intentionally added by the application. With mode `EXACT`, input `*` produces `(cn=\2a)`, without turning into a presence filter.

The code above fixes `objectClass`, the `cn` attribute, and base `ou=people`, preventing requests from altering the LDAP filter structure. In environments with multiple searchable fields, create an **allowlist** mapping business choices (e.g. `displayName` → `cn`) to known LDAP attribute names; never accept raw attribute names or whole filters from clients.

`filterEncode` encodes the **value**, while the wildcard asterisks added afterward by the code remain syntax. This is a controlled exception for dynamically building substring filters; when you only need equality, `LdapQueryBuilder.where(...).is(...)` or `EqualsFilter` is the simpler choice.

**Example limitations:** checking `literal.isBlank()` and length are purely application rules. Data containing Vietnamese diacritics, Unicode, or punctuation must still be represented and matched per the directory's matching rule. Depending on business requirements, you can enforce a minimum length for `CONTAINS` mode to avoid overly broad queries.

## 8. Combining Substring with Logical Conditions

LDAP filters support AND/OR/NOT:

```ldap
(&(objectClass=inetOrgPerson)(cn=Ali*))
```

The filter above requires the entry to belong to `inetOrgPerson` **and** have `cn` starting with `Ali`. Use the query builder for **trusted application-defined patterns**:

```java
LdapQuery q = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .where("objectClass").is("inetOrgPerson")
        .and("cn").like("Ali*");
```

OR example:

```ldap
(|(cn=Ali*)(sn=Nguyen))
```

This means the entry has `cn` starting with `Ali` **or** `sn` equal to `Nguyen`, not necessarily both. When combining expressions, avoid mixing up grouping order, especially when combining AND and OR together. Use filter builder structures or explicit expressions instead of arbitrary string concatenation.

Not every attribute type has a matching rule supporting substrings. If the directory returns an error or unexpected results for an attribute, check the **schema, matching rules, ACLs, and indexes** rather than assuming any attribute supports `contains` the same way `cn` does.

## 9. Performance and Correctness in Substring Searches

Substring filters can be resource-intensive, especially when:

- The query can match a huge number of entries (for example, a single-character keyword).
- The filter starts with a wildcard (`*frag*`, `*suffix`) and the directory lacks an appropriate index.
- The client searches from an overly broad base using `SUBTREE` scope even when only direct children are needed.
- The API returns all attributes of every entry or sets no result count limit.

Mitigation measures:

1. **Pick the match type from the requirement:** use `is(...)` for exact matches; `prefix*` when users type the start of a name; `*fragment*` only when business logic requires it.
2. **Constrain the search domain:** `base("ou=people")`, `SearchScope.ONELEVEL` if only direct children are needed or `SUBTREE` if nested OUs also contain valid users.
3. **Return only needed fields:** `attributes("uid", "cn")` in `LdapQueryBuilder` or `setReturningAttributes(...)` with `SearchControls`.
4. **Set count and time limits:** suited to the UI; handle truncated results rather than treating the list as exhaustive.
5. **Measure in practice:** compare p50/p95 latency, returned entry counts, response sizes, and server metrics; verify indexes and matching rules with your directory administrator.

Do not claim prefix queries are **always** faster than contains queries. Substring index support, data selectivity, caching, and server execution strategies can produce different outcomes. Switching scope to `ONELEVEL` might look "fast" simply because it skips valid entries in nested OUs; that is a functional bug if the entire subtree must be searched.

## 10. Testing Syntax, Escaping, and Results

Testing should have **two layers**: unit tests verifying the generated filter structure/escaping and integration tests verifying the directory returns the right entries under real schemas and matching rules.

### 10.1. Unit Tests for Literals and Wildcards

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class PersonNameSearchTest {
    @Test
    void addsWildcardsOnlyForSelectedMode() {
        assertEquals(
                "(&(objectClass=inetOrgPerson)(cn=Ali*))",
                PersonNameSearch.cnFilter(
                        "Ali", PersonNameSearch.MatchMode.STARTS_WITH)
        );
        assertEquals(
                "(&(objectClass=inetOrgPerson)(cn=*Alice))",
                PersonNameSearch.cnFilter(
                        "Alice", PersonNameSearch.MatchMode.ENDS_WITH)
        );
        assertEquals(
                "(&(objectClass=inetOrgPerson)(cn=*Alice*))",
                PersonNameSearch.cnFilter(
                        "Alice", PersonNameSearch.MatchMode.CONTAINS)
        );
    }

    @Test
    void treatsUserAsteriskAsLiteralCharacter() {
        assertEquals(
                "(&(objectClass=inetOrgPerson)(cn=*Al\\2ace*))",
                PersonNameSearch.cnFilter(
                        "Al*ce", PersonNameSearch.MatchMode.CONTAINS)
        );
    }
}
```

In a Java string literal, `"\\2a"` represents a single `\` followed by `2a` in the encoded filter. Hex case (uppercase vs. lowercase) may vary depending on the encoder; the example test shows the form commonly used in Spring LDAP.

### 10.2. Integration Tests with a Directory

Prepare entries with `cn` values `Alice Nguyen`, `Alicia Tran`, `Bob Alice`, `Nguyen Alice`, plus an entry whose value contains `*` if permitted by the schema/directory. Using the same base/scope and LDAP account:

| Search mode | Keyword | Expected result on sample data |
| --- | --- | --- |
| `EXACT` | `Alice Nguyen` | Only the entry with `cn` equal to `Alice Nguyen`. |
| `STARTS_WITH` | `Ali` | `Alice Nguyen`, `Alicia Tran`. |
| `ENDS_WITH` | `Alice` | `Bob Alice`, `Nguyen Alice`. |
| `CONTAINS` | `Alice` | `Alice Nguyen`, `Bob Alice`, `Nguyen Alice`. |
| `CONTAINS` | `*` | Only entries with a **literal asterisk** in `cn`, not all entries. |

Verify against entry DNs/IDs to avoid confusion when multiple entries share the same `cn`; LDAP does not guarantee default result ordering. When testing Vietnamese diacritic matching or case sensitivity, document the active schema/matching rule and align expectations with the actual directory.

Additional edge cases to test: empty keywords; leading/trailing whitespace; `(`, `)`, `\` characters; Unicode; very long inputs; no matching entries; searching nested OUs; accounts lacking read permission on certain attributes; server-enforced result limits.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `(cn=*)` to search for `*` | Turns equality into an attribute existence check. | Match literal `*` using `\2a` or a properly encoding builder. |
| Concatenating raw input into `(cn=*...*)` | Users can alter filter syntax or wildcards. | Escape the value first, and only add fixed wildcards controlled by the application. |
| Using `like(...)` for all inputs like equality | Causes overly broad or unintended matches. | Separate `EXACT` mode from substring modes. |
| Confusing a `cn` suffix with a DN suffix | Selects the wrong branch or entity type. | Use base/scope for the LDAP tree, and substring filters for attribute values. |
| Assuming all attributes support substring | Query fails to match or is unsupported by the server as expected. | Check schemas and matching rules. |
| Treating `*` like regex `.*` or using `?` | Writes patterns with invalid LDAP semantics. | Follow RFC 4515 syntax and LDAP substring assertions. |
| Failing to limit base, scope, and result count | Contains queries can become very expensive. | Narrow search scope, use attribute projections, set size/time limits, and measure. |
| Asserting results against default LDAP order | Tests can flake when the server changes order. | Compare by sets of entry DNs or identifiers. |

## 12. Practice Exercises

**Exercise 1.** Write filters to find `cn` starting with `Mai`, ending with `Tran`, and containing `Anh`.

**Answer:** `(cn=Mai*)`, `(cn=*Tran)`, and `(cn=*Anh*)` respectively. These are three independent match types; if you want both the start and end in a single name, you can use `(cn=Mai*Tran)`.

**Exercise 2.** A user enters `*` into a "Find exact uid value" box. Does `(uid=*)` satisfy the requirement?

**Answer:** No. That checks whether `uid` exists. A literal `*` must be escaped as `\2a`, producing `(uid=\2a)`; in Spring LDAP, use `where("uid").is(input)` for equality.

**Exercise 3.** Find `cn` containing `Alice` under `ou=people`, while the directory also has a nested `contractors` OU containing users. Which scope is needed?

**Answer:** Choose `SUBTREE` if entries in nested OUs are needed as well. `ONELEVEL` will not inspect deeper descendants, even if `(cn=*Alice*)` is valid.

**Exercise 4.** Why shouldn't clients be allowed to send `(cn=*Alice*)` verbatim into a filter parameter?

**Answer:** The client would control the entire filter structure and could change attributes, logical conditions, or wildcards. The API should accept a **literal keyword** and a **mode from an allowlist**; the application constructs the filter with intentional escaping and wildcards.

**Exercise 5.** Within the same directory, is the result of `(cn=*Alice*)` guaranteed to match Java's `String.contains("Alice")`?

**Answer:** No. LDAP applies the attribute's matching rule and server normalization/case/Unicode handling. Java's `String.contains` checks strings under Java rules on the client side; to compare them, you must examine the actual matching rule.

## 13. Key Takeaways

- **Prefix:** `(cn=Ali*)`; **suffix:** `(cn=*Alice)`; **contains:** `(cn=*Ali*)`.
- `(cn=*)` is **presence**, whereas `(cn=\2a)` searches for a **literal** asterisk. Equality, substring, and presence must not be treated as equivalent.
- Use `LdapQueryBuilder.where(...).like(...)` for **trusted wildcard patterns**; for request values, escape the literal with a proper filter encoder and add application-controlled wildcards.
- Substring matching follows **LDAP schema/matching rules**, not full regular expressions or SQL `LIKE`.
- Combine filters with **search base, scope, returning attributes, result limits, and ACLs** to ensure correctness, performance, and access control.
- Test both the encoded syntax and directory results against realistic data before shipping substring search features.
