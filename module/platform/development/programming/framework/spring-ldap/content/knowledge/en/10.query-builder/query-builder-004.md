# Criteria for Equality and Matching in Spring LDAP Query Builder

When querying an LDAP directory from Java, what matters is not only **targeting the right attribute**, but also choosing the right **matching type**. The expression `(uid=an)` represents an equality comparison; `(cn=Nguyen*)` searches by prefix; while `(mail=*)` checks whether the attribute exists. These expressions look similar, yet they carry different semantics and query costs.

In Spring LDAP, `LdapQueryBuilder` helps describe search criteria structurally instead of manually concatenating filter strings. This lesson belongs to the **Query builder** chapter of SPRING_LDAP, focusing on how to write **criteria for equality and matching**, distinguish schema-driven matching from substring patterns, combine multiple conditions, prevent LDAP filter injection, and apply them with `LdapTemplate`. These principles are equally useful when using `LdapClient` or ODM, because the LDAP server remains where the actual matching is evaluated.

## 1. What Components Make Up an LDAP Query?

Suppose an LDAP server provides a Directory Information Tree (*DIT*):

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=an
│   ├── uid=binh
│   └── ou=contractors
│       └── uid=chi
├── ou=groups
│   └── cn=developers
└── ou=services
    └── cn=app-reader
~~~

An entry in the users branch might look like:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: Nguyen Van An
sn: Nguyen
mail: an@example.org
departmentNumber: DEV
~~~

To find entries, an LDAP request typically consists of three factors:

| Component | Example | Responsibility |
| --- | --- | --- |
| **Search base** | `ou=people,dc=example,dc=org` | Determines the starting point of the search in the DIT |
| **Search scope** | `SUBTREE_SCOPE` | Decides whether to search the base, one child level, or the entire subtree |
| **Filter/criteria** | `(&(objectClass=inetOrgPerson)(uid=an))` | Selects entries satisfying the conditions |

When Spring LDAP's `LdapContextSource` is already configured with base `dc=example,dc=org`, a service typically sets a **relative search base** of `ou=people`. Together, those two parts correspond to the full DN `ou=people,dc=example,dc=org` on the server.

**Criteria do not replace base and scope.** A completely valid equality condition will still return an empty list if the query starts in a different OU or only searches with `ONELEVEL_SCOPE` while the entry sits deeper.

## 2. Equality: `attribute=value`

An **equality filter** asks the LDAP server whether an entry has an attribute value matching the supplied value according to the **attribute type's equality matching rule**.

~~~text
(uid=an)
(cn=Nguyen Van An)
(mail=an@example.org)
(objectClass=inetOrgPerson)
~~~

The general syntax is `(attribute=value)`. In Spring LDAP, the most direct way to express this is typically:

~~~java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

String requestedUid = "an";

LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .where("uid").is(requestedUid);
~~~

`.where("uid").is(requestedUid)` creates an **equality assertion** against the `uid` attribute. The value `requestedUid` is handled in the **filter data** position, not as a fragment of LDAP filter syntax controlled by the user.

### Equality Is Not Necessarily Byte-for-Byte Comparison

This is the most important point to grasp about the word *matching*.

Each attribute type in an LDAP schema can define an **equality matching rule**. Depending on the attribute and server, this rule may compare strings case-insensitively, match DNs according to DN-specific rules, or apply another specialized comparison.

Examples of how to reason about it:

| Case | What Can Happen | Why |
| --- | --- | --- |
| Searching `(cn=Nguyen Van An)` | May match name values with differing letter case | `cn` typically uses a `caseIgnoreMatch`-style rule |
| Searching `(uid=AN)` | May match UID `an` on common schemas | Depends on `uid`'s equality matching rule |
| Searching `(member=uid=an,ou=people,dc=example,dc=org)` | Matches DN values per the `member` attribute's rules | Not an arbitrary plain-text comparison |
| Searching a numeric-style attribute | Must follow the attribute's syntax and matching rule | Do not infer from how Java compares `String`s |

**`.is("An")` does not mean Spring performs `equalsIgnoreCase(...)` itself.** Spring constructs the filter expression; the LDAP server decides the match based on its schema. Thus, you cannot assume all cases are case-sensitive or case-insensitive, or behave identically for Vietnamese diacritics, whitespace, or Unicode characters.

If the system requires identifiers to be **strictly case-sensitive**, inspect the actual schema and matching rules rather than using standard equality and assuming the outcome. Likewise, do not arbitrarily call `toLowerCase()` on user input before searching unless normalization is part of the business contract.

## 3. `LdapQueryBuilder`: Building Equality Criteria Safely

In an application, we often want to restrict results to a given object class and look up an exact UID:

~~~java
import java.util.List;
import javax.naming.directory.SearchControls;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

record PersonSummary(String uid, String commonName, String mail) {}

public class PersonSearchService {

    private final LdapTemplate ldapTemplate;

    public PersonSearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonSummary> findByUid(String userInput) {
        if (userInput == null
                || userInput.isBlank()
                || userInput.length() > 128) {
            throw new IllegalArgumentException("Invalid uid");
        }

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchControls.SUBTREE_SCOPE)
                .attributes("uid", "cn", "mail")
                .countLimit(50)
                .timeLimit(2000)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(userInput);

        return ldapTemplate.search(
                query,
                (AttributesMapper<PersonSummary>) attrs ->
                        new PersonSummary(
                                (String) attrs.get("uid").get(),
                                (String) attrs.get("cn").get(),
                                attrs.get("mail") == null
                                        ? null
                                        : (String) attrs.get("mail").get()));
    }
}
~~~

Assuming `ContextSource.base=dc=example,dc=org`, the query starts at `ou=people,dc=example,dc=org`. Using `SUBTREE_SCOPE` allows finding entry `uid=chi` under the child OU `ou=contractors`.

Each part in the example has a clearly separated responsibility:

1. `.base("ou=people")`: defines the **search branch**, relative to the configured base.
2. `.searchScope(...)`: defines the **depth**.
3. `.attributes(...)`: requests only the attributes needed for mapping, rather than loading all data.
4. `.countLimit(...)`, `.timeLimit(...)`: sets resource limits on the request side; the server may still enforce stricter limits.
5. `.where("objectClass").is(...)`: begins the equality condition.
6. `.and("uid").is(userInput)`: requires both the object class and UID conditions to match.
7. `AttributesMapper`: converts attributes into a Java object; in the example, `mail` may be absent.

The corresponding logical filter, when `userInput=an`:

~~~text
(&(objectClass=inetOrgPerson)(uid=an))
~~~

Note: `uid` and `cn` can be multi-valued per schema; the simple DTO example takes only the first value to stay focused on criteria. With real-world data, verify multi-value semantics and ACLs before mapping.

**Important:** `countLimit` does not automatically create a pagination mechanism to fetch all results. If an application needs to iterate through a large list, consider pagination capabilities compatible with both server and client. Do not broaden searches to the entire naming context unnecessarily.

## 4. Equality Differs from Substring Matching

In an LDAP filter, the `*` symbol has different meanings depending on how it appears:

| Filter | Matching Type | Meaning |
| --- | --- | --- |
| `(uid=an)` | Equality | UID equals `an` per the equality matching rule |
| `(uid=*)` | Presence | Entry has the `uid` attribute |
| `(cn=Nguyen*)` | Substring – prefix | CN starts with `Nguyen` |
| `(cn=*An)` | Substring – suffix | CN ends with `An` |
| `(cn=*Van*)` | Substring – contains | CN contains `Van` |
| `(cn=Nguyen*An)` | Substring – combined | CN starts with `Nguyen` and ends with `An` |

The syntax `(cn=Nguyen*)` is not an equality comparison against a value containing an asterisk. It is a **substring filter** expression using a wildcard symbol intentionally chosen by the application.

### Use `.like(...)` for Controlled Substring Patterns

Spring LDAP Query Builder provides `.like(...)` to express pattern-based queries. An application-defined fixed example:

~~~java
LdapQuery prefixQuery = LdapQueryBuilder.query()
        .base("ou=people")
        .searchScope(SearchControls.SUBTREE_SCOPE)
        .where("objectClass").is("inetOrgPerson")
        .and("cn").like("Nguyen*");
~~~

In the example above, `Nguyen*` is a **trusted pattern written in code**. The trailing asterisk expresses prefix search intent, unlike searching for the exact literal string `"Nguyen*"`.

If a user wants to search for a name **containing a literal asterisk**, that asterisk must be treated as data, not a wildcard. To match an exact string like `A*B`, prefer:

~~~java
String inputName = "A*B";

LdapQuery exactQuery = LdapQueryBuilder.query()
        .base("ou=people")
        .where("cn").is(inputName);
~~~

Semantically, the asterisk in an equality assertion must be escaped so it does not become a wildcard, corresponding to `(cn=A\2aB)`.

**Do not turn every "search by name" into `.like(userInput)`.** If the input contains user-supplied wildcards, you may inadvertently grant control over query scope. For prefix or contains searches, use a mechanism that builds the substring filter where **the data segments are escaped individually**, while wildcards are symbols generated solely by the application. Concatenating `"*" + input + "*"` and passing it straight into a pattern must be checked very carefully against the specific API and library version.

### If the Application Wants to Allow Certain Fixed Patterns

A safe and easily testable approach is letting the client choose a **business key**, while the application decides the LDAP pattern:

~~~java
import java.util.Map;

Map<String, String> allowedPrefixes = Map.of(
        "nguyen", "Nguyen*",
        "tran", "Tran*");

String pattern = allowedPrefixes.get(prefixKey);
if (pattern == null) {
    throw new IllegalArgumentException("Unsupported prefix");
}

LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .where("objectClass").is("inetOrgPerson")
        .and("cn").like(pattern);
~~~

The pattern comes from an application-controlled allowlist; users do not send arbitrary filter strings. This solution fits filtering by predefined pattern groups, rather than free-form substring search tools.

## 5. Presence: Checking Whether an Attribute Exists

A **presence filter** has the form `(attribute=*)`. It requires no specific value and simply checks whether the entry has at least one value for that attribute as evaluated by the LDAP server.

Examples:

~~~text
(mail=*)
(telephoneNumber=*)
(uid=*)
~~~

In the Query Builder API, you can express a presence check:

~~~java
LdapQuery havingMail = LdapQueryBuilder.query()
        .base("ou=people")
        .where("objectClass").is("inetOrgPerson")
        .and("mail").isPresent();
~~~

Notes:

- `(mail=*)` does not imply the email address is properly formatted or verified.
- `mail` is an optional attribute in many user schemas, so you cannot assume every entry has it.
- Not seeing `mail` in a search response is insufficient to conclude `mail` is absent on the server: ACLs and the requested attributes list can restrict returned data.
- Presence on `uid` **differs** from equality `(uid=\2a)`. The second expression looks for a UID whose value is a literal asterisk, if permitted by the schema.

Presence filters are useful for features like "list accounts with email" or data-quality analysis; they do **not** prove the email can be used to send mail or sign in.

## 6. AND, OR, and NOT in Criteria

When business logic has multiple conditions, you need to understand LDAP logical operators:

| Construct | Filter Example | Meaning |
| --- | --- | --- |
| AND – `&` | `(&(objectClass=inetOrgPerson)(uid=an))` | Both conditions are true |
| OR – `|` | `(|(uid=an)(mail=an@example.org))` | At least one condition is true |
| NOT – `!` | `(!(uid=an))` | Child condition does not match |
| Nested combination | `(&(objectClass=inetOrgPerson)(\|(uid=an)(mail=an@example.org)))` | Is a user and matches UID or email |

### AND with Query Builder

This is the most common and readable case:

~~~java
LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(requestedUid);
~~~

### OR Nested Inside AND Using Filter Objects

When nested structures are needed, Spring LDAP also provides filter classes such as `AndFilter`, `OrFilter`, and `EqualsFilter`. For example, finding users whose UID **or** email matches:

~~~java
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.filter.OrFilter;

if (uid == null || email == null) {
    throw new IllegalArgumentException("Both search values are required");
}

OrFilter alternatives = new OrFilter();
alternatives.or(new EqualsFilter("uid", uid));
alternatives.or(new EqualsFilter("mail", email));

AndFilter filter = new AndFilter();
filter.and(new EqualsFilter("objectClass", "inetOrgPerson"));
filter.and(alternatives);

String encoded = filter.encode();

// Use encoded as the filter in a search under ou=people,
// with clearly defined search scope and mapping.
~~~

Filter classes construct the structure and encode values, avoiding string concatenation like `"(|(uid=" + uid + ")(mail=" + email + "))"`. To use `encoded`, supply it to an `LdapTemplate.search(...)` overload accepting an encoded filter along with the appropriate base/scope.

**Note on operator precedence:** LDAP filters nest explicitly via parentheses. A query combining `AND` and `OR` must be grouped according to business rules, not guessed based on operator precedence in Java or SQL.

### NOT Must Be Understood per LDAP Logic

`(!(mail=an@example.org))` does not mean "every entry has an email different from that value" in typical application thinking. An entry **without `mail`** can also satisfy the negated condition.

If the business rule is "has an email, but not equal to `an@example.org`", both conditions must be expressed:

~~~text
(&(mail=*)(!(mail=an@example.org)))
~~~

Therefore, clearly define what missing fields, multi-valued fields, and negation mean in the business domain before writing criteria.

## 7. Schema Matching Rules Decide the Final Result

In LDAP, **matching** is not just `=` syntax or an asterisk. An attribute type can declare matching rules:

| Rule Type | Related Matching | Usage Example |
| --- | --- | --- |
| **EQUALITY** | Equality assertion | `(uid=an)` |
| **SUBSTR** | Substring assertion | `(cn=Nguyen*)` |
| **ORDERING** | Ordered comparison when supported | `(someAttribute>=value)` |
| **Approximate matching** | `~=` syntax if supported by server | `(cn~=Nguyen An)` |
| **Extensible match** | Explicit rule or DN attributes | `attribute:matchingRule:=value` syntax |

It is the LDAP server that performs the matching. Not every attribute supports equality, substring, ordering, and approximate matching simultaneously.

### Equality and Substring Cannot Substitute for One Another

If an attribute has an equality rule but no matching substring rule, substring searches may not work as expected. Conversely, if an application needs to find one exact identifier, using substring for typing convenience may match multiple entries.

### Approximate Matching Does Not Mean `.like(...)`

The LDAP expression `(cn~=Nguyen An)` denotes approximate matching per server capabilities. How a server defines "approximate" varies and may not even be supported for that attribute.

`.like("Nguyen*")` is a **substring** pattern; it does not automatically perform fuzzy search, Levenshtein distance calculation, or smart Vietnamese diacritic normalization.

### Extensible Match Is an Advanced Feature

A filter such as:

~~~text
(cn:caseExactMatch:=Nguyen Van An)
~~~

has the intended meaning only when the LDAP server accepts the specified matching rule and the rule applies to that attribute. Do not assume every server supports every rule by this name. When exact case-sensitive or specialized matching is required, inspect the actual schema and test before exposing it in an API.

If an extensible filter must be built from input, the assertion value still requires RFC 4515 escaping; attribute/matching rule names must come from an application allowlist, never accepting raw expressions from users.

## 8. Escaping So Input Cannot Become Filter Syntax

When users enter a name or UID, they are providing **data values**, not LDAP expressions.

The following code is unsafe:

~~~java
String filter = "(&(objectClass=inetOrgPerson)(uid="
        + userInput + "))"; // UNSAFE
~~~

If `userInput` is `*`, the expression becomes `(uid=*)`, i.e., **presence**, instead of looking up a UID whose value is an asterisk. If a user enters parentheses, the expression can become syntactically invalid or alter its structure.

Per RFC 4515, the following characters must be escaped when they appear as **data inside an assertion value**:

| Data | Escaped Representation in LDAP Filter | Syntax Role to Avoid |
| --- | --- | --- |
| `*` | `\2a` | Wildcard/presence |
| `(` | `\28` | Open filter |
| `)` | `\29` | Close filter |
| `\` | `\5c` | Start of escape sequence |
| NUL | `\00` | NUL octet |

For example, `input="a*b"` in equality should produce the equivalent condition `(uid=a\2ab)`: the asterisk is treated as a **literal character**. Hex digits may be uppercase or lowercase.

Using `LdapQueryBuilder.where("uid").is(userInput)` or `EqualsFilter` lets the filter-building API handle values in context. **Do not pre-escape manually and then pass the result into the builder** if the builder will encode it again: *double escaping* bugs can cause the query to search for the wrong value.

### Unicode Encoding

LDAP filter string representation uses UTF-8. When escaping a Unicode character in hex form, you must escape **each UTF-8 octet**. For example, the character `é` is two UTF-8 bytes `C3 A9`, so if written entirely with escaped octets it is `\c3\a9`, not `\e9`.

Avoid writing custom string-replacement helpers without encoding checks, and do not confuse LDAP filter escaping with URL encoding or Java source string escaping. In a Java string literal, representing an LDAP filter string containing `\2a` requires writing `"\\2a"`; that is **Java's** escaping rule, not LDAP's.

### DN Escaping Is a Separate Mechanism

If the application builds a DN from `uid` or `cn`, use `LdapNameBuilder`. If it builds an equality filter, use `LdapQueryBuilder` or a filter builder. DNs/RDNs are represented under different rules—never use a filter encoder in place of a DN encoder.

## 9. Allowing Search Field Selection Without Accepting Arbitrary Attributes

An API may support searching by username, name, or email. Do not splice an HTTP request's `field` directly into a filter or allow users to supply entire filter expressions.

Instead, map **business keys** to an allowlist of attributes:

~~~java
import java.util.Map;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

public class SearchCriteriaFactory {

    private static final Map<String, String> FIELDS = Map.of(
            "username", "uid",
            "name", "cn",
            "email", "mail");

    public LdapQuery exactMatch(String fieldKey, String value) {
        String attribute = FIELDS.get(fieldKey);
        if (attribute == null
                || value == null
                || value.isBlank()
                || value.length() > 128) {
            throw new IllegalArgumentException("Invalid search criteria");
        }

        return LdapQueryBuilder.query()
                .base("ou=people")
                .where("objectClass").is("inetOrgPerson")
                .and(attribute).is(value);
    }
}
~~~

Attributes are **decided by the application**; only the value is user input. Even syntactically valid LDAP attribute names should not be searchable by default: there may be internal or sensitive attributes that users should not query against.

If the API supports operators such as "equals", "has attribute", or "starts with", apply an **allowlist to operators as well** and choose the appropriate encoding strategy. Never accept filter strings like `"(|(uid=*)(mail=*))"` from a client and insert them directly into a query.

## 10. Common Mistakes When Writing Criteria

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Equality does not return a known entry | Wrong base/scope, attribute has no matching value, or ACL restrictions | Verify full DN, search base, scope, and actual stored value |
| `uid=*` returns too many entries | User's asterisk was put into a raw filter | Use the equality builder so the asterisk is escaped |
| `like(...)` returns a huge list | Broad wildcard pattern or uncontrolled input | Revisit business intent, restrict pattern and scope |
| Mismatch due to letter case | Attribute's matching rule differs from expectations | Read `attributeTypes` and rules on the server |
| `isPresent()` gives unexpected results | Attribute hidden or query targets wrong region | Check ACLs, filter, and DIT |
| Invalid filter syntax | Manual parentheses/operators/escaping errors | Use builder, test with special characters |
| OR combined with AND gives unintended results | Wrong condition grouping | Write nested AND/OR structure explicitly |
| Slow query | Subtree too broad, unselective filter, or unindexed attribute | Narrow base/scope; coordinate with server admin on indexes/limits |
| Truncated results | Client/server result count or time limits | Handle size/time limits and paging if needed |
| Same filter behaves differently on two LDAP servers | Different schemas, matching rules, or ACL configurations | Inspect real server and run integration tests |

**Search errors are not always filter errors.** Error `noSuchObject (32)` usually relates to a missing base DN; `insufficientAccessRights (50)` relates to permissions; `filterError (87)` relates to an invalid filter expression. Many cases simply return 0 entries because no matching data exists.

Some servers may mask data or return different results to enforce security policies. Do not fix an empty query by elevating a service account to admin without first identifying the root cause.

## 11. Testing Equality and Matching in the Lab

Prepare a test LDAP server with base `dc=example,dc=org` and sample entries:

| Relative DN | `cn` | `uid` | `mail` |
| --- | --- | --- | --- |
| `uid=an,ou=people` | Nguyen Van An | an | an@example.org |
| `uid=binh,ou=people` | Tran Van Binh | binh | *(none)* |
| `uid=chi,ou=contractors,ou=people` | Nguyen Thi Chi | chi | chi@example.org |

The test account is permitted to read `uid`, `cn`, and `mail`. This dataset is illustrative only; actual matching rules and results depend on schema/server.

### Query Scenarios

| Test Case | Criteria | Expected Result in Sample DIT |
| --- | --- | --- |
| A | Equality `(uid=an)`, subtree from `ou=people` | An |
| B | Equality `(uid=chi)`, one-level from `ou=people` | No Chi, because the entry resides deeper |
| C | Equality `(uid=chi)`, subtree from `ou=people` | Chi |
| D | Substring `(cn=Nguyen*)`, subtree | An and Chi, if substring rule is supported |
| E | Presence `(mail=*)`, subtree | An and Chi |
| F | `(&(objectClass=inetOrgPerson)(uid=an))` | An |
| G | `(|(uid=an)(uid=binh))` | An and Binh |
| H | `(uid=\2a)` | Only an entry whose actual UID is an asterisk, if allowed and present |
| I | `(uid=*)` | Entries having a UID, distinct from test H |

To test builder safety, supply values: `*`, `a*b`, `an(test)`, `team\ops`, long strings, NUL, and Unicode. The goal is **not altering filter structure via input**; servers do not necessarily allow every value in a given attribute type.

### Unit Testing Equality Escaping

Example using JUnit 5 and Spring LDAP's `EqualsFilter`:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Locale;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.filter.EqualsFilter;

class CriteriaEscapingTest {

    @Test
    void literalStarIsNotPresence() {
        String actual = new EqualsFilter("uid", "*")
                .encode()
                .toLowerCase(Locale.ROOT);

        assertEquals("(uid=\\2a)", actual);
    }

    @Test
    void parenthesesAreDataInEquality() {
        String actual = new EqualsFilter("uid", "an(test)")
                .encode()
                .toLowerCase(Locale.ROOT);

        assertEquals("(uid=an\\28test\\29)", actual);
    }

    @Test
    void backslashIsEscaped() {
        String actual = new EqualsFilter("uid", "team\\ops")
                .encode()
                .toLowerCase(Locale.ROOT);

        assertEquals("(uid=team\\5cops)", actual);
    }
}
~~~

String tests only verify the encoding layer. Integration tests must also verify DNs, scopes, ACLs, matching rules, and actual entry counts on the server. Never send test payloads to a production directory or run tests with an administrative account.

## 12. Hands-On Exercise: From Business Requirements to Criteria

An employee management application needs to support three features:

1. **Exact username lookup:** a user enters a UID and the system searches only for the matching equality value.
2. **Filter by surname:** a user chooses a predefined surname group, such as `nguyen` or `tran`, and the application searches by prefix.
3. **Find profiles with email:** a data administrator wants to list entries that currently have the `mail` attribute.

Task: determine how to write these with Query Builder and explain the reasoning; ensure searches only run under `ou=people`. For UID, verify the behavior of the `*` character.

### Reference Solutions

**Feature 1 — equality:**

~~~java
LdapQuery byUsername = LdapQueryBuilder.query()
        .base("ou=people")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(userInput);
~~~

Validate `userInput` for null, blank, length, and UID rules before calling the builder. A `*` entered by a user must remain **data**, not become presence/wildcard.

**Feature 2 — prefix from allowlist:**

~~~java
String pattern = switch (familyKey) {
    case "nguyen" -> "Nguyen*";
    case "tran" -> "Tran*";
    default -> throw new IllegalArgumentException("Unsupported family");
};

LdapQuery byPrefix = LdapQueryBuilder.query()
        .base("ou=people")
        .where("objectClass").is("inetOrgPerson")
        .and("cn").like(pattern);
~~~

This pattern is **constructed by the application**, not an arbitrary wildcard string from the client. Results depend on `cn` and the server's substring matching rule.

**Feature 3 — presence:**

~~~java
LdapQuery havingEmail = LdapQueryBuilder.query()
        .base("ou=people")
        .where("objectClass").is("inetOrgPerson")
        .and("mail").isPresent();
~~~

If `mail` is present but empty or invalid per business rules, presence does not automatically confirm the email is usable; separate data-quality validation rules are required.

### Self-Assessment Questions

| Question | Short Answer |
| --- | --- |
| Does `.is("Nguyen*")` mean find all names starting with Nguyen? | **No.** Equality treats the asterisk as literal data; use an intentional substring pattern |
| Does `.like("Nguyen*")` automatically perform fuzzy search? | **No.** It is a substring/prefix pattern |
| Does `(mail=*)` search for emails containing an asterisk? | **No.** That is presence |
| Does equality always perform case-sensitive String matching? | **No.** It depends on the attribute's equality matching rule |
| Is using `.is(...)` alone enough to restrict what data is read? | **Not yet.** It also depends on base, scope, ACLs, and server limits |
| What should be done when users choose the search field? | Use an **allowlist** for attributes and operators |
| When an entry lacks `mail`, can `(!(mail=x))` match? | Yes; NOT on equality does not mean the attribute must be present |
| Should you escape input yourself before passing it to `.is(...)`? | No; avoid double escaping and let the builder encode the assertion value |

## 13. Key Takeaways

- **Equality** in Spring LDAP is expressed naturally with `.where("attribute").is(value)`. The LDAP server applies the **schema's equality matching rule**, not Java's `String.equals(...)`.
- **Substring matching** uses wildcard patterns, such as `.like("Nguyen*")` when the pattern is controlled. Never pass user-supplied wildcards into patterns without proper semantic handling and escaping.
- **Presence** such as `(mail=*)` checks only that an attribute has a value; it is neither equivalent to `(mail=\2a)` nor a guarantee of data quality.
- **AND/OR/NOT** must be grouped per business logic. For complex combinations, filter objects such as `AndFilter`, `OrFilter`, and `EqualsFilter` can keep the structure clear.
- **RFC 4515 escaping** preserves input meaning in assertion-value positions. DN escaping is a separate mechanism. Use the right builder for each and never double-escape.
- **Base, scope, resource limits, and ACLs** still need to be configured alongside criteria. Use a TLS-connected `ContextSource`, a least-privilege bind account, and integration tests against a lab LDAP server to verify real matching rules.
- ODM or `LdapClient` may provide different access APIs, but they do not change matching semantics defined by the schema/LDAP server.

### References

- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
- [RFC 4515 – LDAP String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515)
- [RFC 4517 – LDAP Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517)
- [RFC 4512 – LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512)
