# Escaping User Values in LDAP Filters

In LDAP, a **filter** is an expression that specifies which entries match a search condition. Characters such as `*`, `(`, `)`, and `\` carry special meaning in filter syntax. When an application takes user input and concatenates it directly into a filter, that input can inadvertently alter the query's meaning or be exploited to perform unintended searches. **Escaping input values according to LDAP filter syntax** is an essential step to preserve the *data* meaning of those values.

This lesson belongs to the **LDAP Filters** chapter in SPRING_LDAP. We will examine escaping syntax per RFC 4515, distinguish filter escaping from DN escaping, and practice building safe queries using `LdapQueryBuilder`, `LdapTemplate`, and Spring LDAP's filter builders. The same principles apply when using `LdapClient`, ODM, or other LDAP access classes.

## 1. Where does the problem begin?

Suppose an application searches for a user whose `uid` matches a string entered on screen:

~~~text
Base DN: ou=people,dc=example,dc=org
Filter:  (&(objectClass=inetOrgPerson)(uid=an))
~~~

The filter above means retrieving entries that both belong to `inetOrgPerson` and have `uid` equal to `an`. A filter's structure consists of **syntactic elements** and **assertion values**:

~~~text
(&(objectClass=inetOrgPerson)(uid=an))
 │ │                              └── assertion value: an
 │ └── condition 1: objectClass = inetOrgPerson
 └── AND operator, combining conditions
~~~

An incorrect coding pattern is concatenating the user's value into a string:

~~~java
// UNSAFE: inputUid comes directly from the client.
String filter = "(&(objectClass=inetOrgPerson)(uid=" + inputUid + "))";
~~~

If `inputUid` equals `*`, the code produces:

~~~text
(&(objectClass=inetOrgPerson)(uid=*))
~~~

In an LDAP filter, `(uid=*)` is an **attribute presence check for `uid`**, not a check that `uid` equals a literal asterisk. A request meant to find one specific UID has been turned into a query that can match many entries.

Input containing parentheses or operators can also break filter structure, cause syntax errors, or create unintended query conditions depending on how strings are assembled. This is a form of **LDAP filter injection**. You should not assume every payload will succeed: the outcome depends on the surrounding filter, parser, ACLs, and application logic. However, allowing input to dictate filter syntax is already a design flaw.

The proper goal is: whether a user sends `an`, `*`, or `an(test)`, the application only searches for **values matching that exact string** when business logic calls for an exact comparison.

## 2. Escaping syntax according to RFC 4515

RFC 4515 defines how LDAP search filters are represented as strings. Inside an **assertion value**, characters with special meaning must be represented using a backslash followed by **two hexadecimal digits per octet**.

| Character in data | UTF-8/ASCII octet | Representation in filter | Why escaping is needed |
| --- | --- | --- | --- |
| Asterisk `*` | `2A` | `\2a` | `*` can act as a wildcard or presence check |
| Opening parenthesis `(` | `28` | `\28` | Opens a filter expression |
| Closing parenthesis `)` | `29` | `\29` | Closes a filter expression |
| Backslash `\` | `5C` | `\5c` | Starts an escape sequence |
| NUL character | `00` | `\00` | NUL must not appear unescaped in a filter string |

The two hex digits may be uppercase or lowercase: both `\2a` and `\2A` represent octet `2A`. Escaping does not change the value the application wants to search for; it only prevents the LDAP parser from interpreting data as syntax.

Examples:

~~~text
User input               Escaped value in filter
an                       an
a*b                      a\2ab
an(qa)                   an\28qa\29
team\ops                 team\5cops
*                        \2a
~~~

Applied to complete filters:

~~~text
Input:    a*b
Filter:   (uid=a\2ab)
Meaning:  uid equals exact string "a*b"

Input:    *
Filter:   (uid=\2a)
Meaning:  uid equals exact "*"

Filter:   (uid=*)
Meaning:  uid attribute exists
~~~

**Distinguish clearly:** an asterisk `*` in *filter syntax intentionally written by the developer* can act as a wildcard; an asterisk `*` inside *a user-supplied comparison value* must be treated as literal data when doing an exact search.

### Not every character needs escaping

Spaces, commas, equals signs, or `|` can be ordinary data in an assertion value position; do not invent arbitrary rules that strip punctuation characters. What is mandatory is escaping the special octets specified by RFC 4515 and ensuring user data sits strictly in the **value position**, never used to construct operators, attribute names, or filter structure.

### Unicode and octet encoding

Modern LDAP filter strings use UTF-8. For example, the value `Hà` can be sent directly over the protocol with proper UTF-8 encoding. When using hex-escaped form for a Unicode character, you must escape **each UTF-8 octet**, rather than taking the Unicode code point and putting it after a backslash `\`.

For example, the letter `é` has the two UTF-8 octets `C3 A9`:

~~~text
Data:              é
UTF-8 bytes:       C3 A9
Escaped form:      \c3\a9
Not equivalent:    \e9  (only one byte, not valid UTF-8 for é)
~~~

Do not encode Unicode characters as `\u00e9` assuming that is LDAP filter escaping: `\uXXXX` is programming-language string syntax, **not** RFC 4515 octet escaping. Using a reputable LDAP library/builder avoids having to manage UTF-8 and escaping manually.

Whether uppercase/lowercase letters or Vietnamese diacritics are treated as equivalent during search is determined by the **attribute type's matching rule on the server**; escaping itself does not perform normalization or diacritic-insensitive matching.

## 3. Filter operators must be decided by the application

An LDAP filter has different structures depending on the goal:

| Filter | Meaning |
| --- | --- |
| `(uid=an)` | UID equals `an` |
| `(uid=*)` | Has the UID attribute |
| `(cn=Nguyen*)` | CN starts with `Nguyen` |
| `(cn=*An*)` | CN contains `An`, if the server supports substring matching |
| `(&(objectClass=inetOrgPerson)(uid=an))` | Both conditions must match |
| `(|(uid=an)(uid=binh))` | Either UID matches |
| `(!(uid=an))` | Negates the UID equality match for `an` |

The `&`, `|`, `!` symbols and parentheses above are **syntax generated by the application**. Users should only provide values to compare, such as `an` or `binh`.

In particular, do not confuse:

- **Equality:** `(uid=\2a)` compares against the literal value `*`.
- **Presence:** `(uid=*)` only requires the attribute to exist.
- **Substring:** `(cn=*An*)` searches for names containing `An`; both asterisks are **intentional** wildcards.
- **Literal asterisk in a substring:** if the searched name contains a real asterisk, the data asterisk must be `\2a`, while wildcards added by the application remain `*`.

If a product offers a "fuzzy/contains search" for names, build an explicit substring structure where user value fragments are escaped and wildcards are added by application logic. Do not use an exact-match path and let users type `*` to widen the scope.

## 4. The preferred approach in Spring LDAP: `LdapQueryBuilder`

Spring LDAP provides `LdapQueryBuilder` so developers declare query criteria through an API instead of concatenating syntax string fragments. When using `.is(...)`, **the value is handled by the filter builder** so it cannot become LDAP syntax.

~~~java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.stereotype.Service;

record DirectoryUser(String uid, String name, String email) {}

@Service
public class DirectorySearchService {
    private final LdapTemplate ldapTemplate;

    public DirectorySearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<DirectoryUser> findByExactUid(String inputUid) {
        if (inputUid == null || inputUid.isBlank() || inputUid.length() > 128) {
            throw new IllegalArgumentException("Invalid uid");
        }

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(inputUid);

        return ldapTemplate.search(
                query,
                (AttributesMapper<DirectoryUser>) attrs ->
                        new DirectoryUser(
                                (String) attrs.get("uid").get(),
                                (String) attrs.get("cn").get(),
                                attrs.get("mail") == null
                                        ? null
                                        : (String) attrs.get("mail").get()));
    }
}
~~~

In this example, assume `ContextSource` already configures the base DN `dc=example,dc=org`. Thus `ou=people` in the query is relative to the `ContextSource` base. The bind account is granted read-only permission to query this branch.

Key points:

1. `"objectClass"`, `"uid"`, and `"ou=people"` are **developer-defined structure/fields**; only `inputUid` comes from the user.
2. `.is(inputUid)` creates an equality condition against the **exact literal value**, without turning a user-entered `*` into a wildcard.
3. `AttributesMapper` converts matching entries into DTOs; `mail` is handled as a potentially absent attribute.
4. Checking `null`, blank, and length is **business validation / resource protection**, not a substitute for escaping.
5. If a valid UID under business rules can have leading/trailing spaces, do not automatically `trim()` before comparing: doing so could alter the searched value.

`uid` values in a directory may not be unique across all OUs unless enforced by rules or constraints. The method above returns a **list**; the business layer must handle zero, one, or multiple results.

The example uses `LdapTemplate`, but the same trust boundary applies when querying with `LdapClient`: choose a filter-building API with proper escaping for your Spring LDAP version. ODM does not make manually concatenated filter strings safe.

### Do not escape input an extra time before the builder

If the application already uses `.is(inputUid)`, **do not manually replace** `*` with `\2a` before passing it in. The builder may escape the `\` you just added, resulting in a query that searches for **a literal backslash followed by digits** instead of an asterisk. This is a *double escaping* bug.

The design rule is that each value is escaped **once, right at the boundary from data to filter syntax**, by the final filter-construction mechanism. If multiple APIs are supported, standardize where escaping happens and test each API's behavior.

## 5. Alternative: structured `Filter` classes

Spring LDAP also provides filter builder classes such as `EqualsFilter` and `AndFilter`. When you want to reuse a filter fragment or write a condition-building helper independent of a query, you can use them:

~~~java
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;

public class SafeFilterFactory {
    public String exactUidFilter(String userSuppliedUid) {
        if (userSuppliedUid == null) {
            throw new IllegalArgumentException("uid is required");
        }

        AndFilter filter = new AndFilter();
        filter.and(new EqualsFilter("objectClass", "inetOrgPerson"));
        filter.and(new EqualsFilter("uid", userSuppliedUid));
        return filter.encode();
    }
}
~~~

If `userSuppliedUid` is `*`, the intended meaning of the second condition is `(uid=\2a)`. The user-supplied asterisk is treated as a **literal character**, not a presence check. Hex case may differ while remaining semantically identical.

The advantage of this approach is separating the AND and equality structure from input. When calling `LdapTemplate.search(...)` with an encoded filter, ensure the entire condition is constructed from filter builders or trusted fixed components. Never append raw `input` onto an already encoded `filter.encode()` string.

In legacy APIs or JNDI callbacks, if you must construct a filter string directly, use the library's encoder **specifically designed for LDAP filter assertion values** and restrict insertion to fixed value slots. Writing your own ad-hoc `String.replace(...)` list is unnecessary when proper builders exist.

## 6. Filter escaping and DN escaping are two different things

LDAP has **two distinct, common syntaxes**:

- **DN / RDN** (per RFC 4514): identifies an entry's name and location. Commas, plus signs, equals signs, backslashes, and certain leading/trailing spaces or `#` characters have dedicated escaping rules.
- **Filter** (per RFC 4515): describes query conditions. Asterisks, parentheses, backslashes, and NUL are the characters requiring escaping in assertion values.

Example of a group named `Ops, East`:

~~~text
Illustrative DN:
cn=Ops\, East,ou=groups,dc=example,dc=org

Filter matching cn:
(cn=Ops, East)
~~~

A comma must be escaped when it is **inside an RDN value**, whereas in a regular equality filter value it does not require escaping. Applying DN rules to filters by mistake can break queries, and vice versa.

In Spring LDAP, you can build DNs using the dedicated API:

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

String groupName = "Ops, East"; // Value may come from the client.
Name relativeDn = LdapNameBuilder.newInstance("ou=groups")
        .add("cn", groupName)
        .build();

// Name encoded according to DN rules:
// cn=Ops\, East,ou=groups
~~~

To search for an entry by `cn`, go back to `LdapQueryBuilder.where("cn").is(groupName)`. To filter on a `member` attribute containing a DN, first construct a valid DN, then pass **that DN's string representation as the assertion value** to the filter builder so it gets escaped according to filter rules.

Also distinguish **URL encoding** (such as `%2A` in URLs), **HTML escaping**, **JSON escaping**, and **Java string escaping**. None of those automatically replace LDAP filter escaping. In Java source code, to create a string containing a backslash and `2a`, you write `"\\2a"`, while the actual runtime filter string contains `\2a`. That is a matter of **Java language syntax**, distinct from RFC 4515.

## 7. Cases where mistakes happen even when you know escaping

### 7.1. Letting users choose the attribute name

Input does not only appear in the value position. A "search by field" screen might also accept a field name:

~~~java
// Dangerous if searchField is not controlled.
String filter = "(" + searchField + "=" + searchValue + ")";
~~~

Escaping `searchValue` is not enough if `searchField` can still contain arbitrary syntax. **Attribute names and operators must come from an application allowlist**.

Example restricting searches to UID, CN, or email:

~~~java
import java.util.Map;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

public class UserFilters {
    private static final Map<String, String> ALLOWED_FIELDS = Map.of(
            "username", "uid",
            "name", "cn",
            "email", "mail");

    public LdapQuery exactMatch(String fieldKey, String userValue) {
        String attribute = ALLOWED_FIELDS.get(fieldKey);
        if (attribute == null || userValue == null) {
            throw new IllegalArgumentException("Unsupported search");
        }

        return LdapQueryBuilder.query()
                .base("ou=people")
                .where("objectClass").is("inetOrgPerson")
                .and(attribute).is(userValue);
    }
}
~~~

This way, the user only picks a supported **business key**, and the application maps it to a trusted LDAP attribute.

### 7.2. Letting users enter an entire filter expression

An API that accepts a string like `"(|(uid=*)(mail=*))"` and passes it straight into a query grants far too much power to the client. If you genuinely need an "advanced" search UI for administrators, design a structured query object consisting of field, operator, and value, then compile it through a builder against an allowlist of permitted operations. Avoid treating a raw filter string as ordinary search data.

### 7.3. Using wildcards for "contains search"

An endpoint letting users find names containing `an` must not simply concatenate `"*" + term + "*"` into filter text. If `term` contains `)` or `*`, the filter structure or search scope can be altered.

The right approach is to choose an API that creates a **substring filter** suited to your Spring LDAP version, where the `term` data is escaped and only the asterisks intentionally created by the application act as wildcards. Test at least two cases: when a user enters `An`, it performs a substring search; when a user enters `*`, it follows business policy rather than silently turning into "return everything". You can reject overly short terms or cap result counts to protect resources.

### 7.4. Overly broad base DN and search scope

Escaping **does not limit query scope**. A properly escaped filter executed from `dc=example,dc=org` with `SUBTREE_SCOPE` can scan many OUs and return more data than needed. Choose the search base, scope, size/time limits, and least-privilege bind account appropriate for each use case. Especially on large systems, an unselective filter can cause high load even without injection.

### 7.5. Confusing password checks with search filters

Never verify passwords by querying `(userPassword=...)`. LDAP typically authenticates users via **bind** or a server-integrated mechanism; use `LdapTemplate.authenticate(...)` or Spring Security depending on your design. Passwords must not be part of search filters, must never be logged, and connections must use LDAPS/StartTLS with proper certificate verification.

## 8. Testing escaping across meaningful scenarios

To test an **exact** UID lookup API, prepare a few test entries in a readable OU and send the following inputs. The filter column assumes attribute `uid` and equality matching:

| Input value | Escaped filter fragment | What to verify |
| --- | --- | --- |
| `an` | `(uid=an)` | Matches exact UID `an` |
| `*` | `(uid=\2a)` | Does not turn into `(uid=*)` |
| `a*b` | `(uid=a\2ab)` | Middle asterisk is literal |
| `an(test)` | `(uid=an\28test\29)` | Parentheses do not open/close expressions |
| `team\ops` | `(uid=team\5cops)` | Backslash is handled properly |
| `abc` followed by NUL | `(uid=abc\00)` | NUL is not left unescaped in the filter |
| `café` | May retain UTF-8 or escape bytes appropriately | Query does not corrupt Unicode |

Exact results depend on test data and schema. A value with NUL or special punctuation may **be escaped properly in the filter** yet still be rejected by the server under the `uid` attribute's own syntax rules. Two distinct aspects must be tested separately: *is the filter syntactically safe* and *is the value valid for comparison on that attribute*.

### Unit test example with `EqualsFilter`

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.Locale;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.filter.EqualsFilter;

class LdapFilterEscapingTest {

    @Test
    void literalAsteriskDoesNotBecomePresenceFilter() {
        String encoded = new EqualsFilter("uid", "*")
                .encode().toLowerCase(Locale.ROOT);
        assertEquals("(uid=\\2a)", encoded);
    }

    @Test
    void parenthesesStayInsideAssertionValue() {
        String encoded = new EqualsFilter("uid", "an(test)")
                .encode().toLowerCase(Locale.ROOT);
        assertEquals("(uid=an\\28test\\29)", encoded);
    }

    @Test
    void backslashIsEscaped() {
        String encoded = new EqualsFilter("uid", "team\\ops")
                .encode().toLowerCase(Locale.ROOT);
        assertEquals("(uid=team\\5cops)", encoded);
    }
}
~~~

This example uses JUnit 5 and assumes a Spring LDAP version with `EqualsFilter.encode()`. Lowercasing in the test merely normalizes hexadecimal representation. In integration tests, also run the filters against a test LDAP server, verifying that results match only the expected entries and are not broadened by wildcards. Never test malicious payloads against a production directory.

**Note:** unit tests comparing filter strings only verify part of the behavior. Integration tests must also verify base DN, ACLs, matching rules, server filter syntax, and how the application handles zero or multiple results. Never assume one server shares the exact same schema or matching rules as another.

## 9. Workflow for applying this in real applications

For an endpoint that looks up an employee by UID, you can follow this workflow:

1. **Define business requirements:** whether exact equality or substring is needed; which search fields are supported; result count limits.
2. **Keep filter structure in code:** operators, attribute names, and `AND/OR/NOT` branches are fixed by the application or chosen from an allowlist.
3. **Pass input in the value position:** use `LdapQueryBuilder`/`EqualsFilter` so the library escapes assertion values; never concatenate raw input into filter strings.
4. **Constrain scope and permissions:** query within the right OU, pick the appropriate search scope and least-privilege account; set time/size limits where suitable.
5. **Map results carefully:** handle optional (`MAY`) attributes that may be absent, multi-valued attributes, and multiple matching entries.
6. **Test special values:** `*`, `(`, `)`, `\`, NUL, Unicode, and long strings; verify behavior per API/version.
7. **Monitor and handle errors:** distinguish filter syntax, naming, schema, ACL, TLS connection, and timeout errors; never log sensitive data or filters containing passwords.

Escaping only solves **preserving the value's meaning inside filter syntax**. It must be paired with validation, authorization, query limits, and proper result handling to keep directory access secure.

## 10. Hands-on exercise: find the bugs and fix the filter

### Scenario

An API accepts parameters `q` and `field` to search for employees. Legacy code:

~~~java
String filter = "(&(objectClass=inetOrgPerson)("
        + field + "=" + q + "))";
List<String> entries = ldapTemplate.search(
        "ou=people",
        filter,
        (AttributesMapper<String>) attrs ->
                (String) attrs.get("cn").get());
~~~

### Requirements

1. Identify **two untrusted input positions** that can alter the filter structure.
2. Explain why `q="*"` is a special edge case when the requirement is an exact match.
3. Rewrite using `LdapQueryBuilder`: `field` only allows the keys `username` and `name`, mapping respectively to `uid` and `cn`.
4. Test `q="an(test)"` and `q="*"` to verify parentheses and asterisks no longer act as operators.
5. Name two additional safeguards **beyond escaping** to restrict directory access.

### Reference solution

The two dangerous positions are `field` (attribute name) and `q` (assertion value). An unescaped `*` value can turn `(uid=*)` into a presence check.

A revised version:

~~~java
import java.util.Map;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

Map<String, String> allowlist = Map.of(
        "username", "uid",
        "name", "cn");

String attribute = allowlist.get(field);
if (attribute == null || q == null || q.isBlank() || q.length() > 128) {
    throw new IllegalArgumentException("Invalid search criteria");
}

LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .where("objectClass").is("inetOrgPerson")
        .and(attribute).is(q);

// ldapTemplate.search(query, attributesMapper);
~~~

In this version, `q="an(test)"` is treated as a value containing literal parentheses, and `q="*"` is treated as a literal asterisk. Field names and filter structure are never taken directly from input. Two additional safeguards could be: restricting the base/scope to the permitted OU and using a read-only bind account with minimal ACLs; additionally, you can enforce input length limits, result size limits, query timeouts, and safe logging.

### Quick review questions

| Question | Answer |
| --- | --- |
| Can `\2a` be replaced with `%2A` in an assertion value? | No: that is URL encoding, not RFC 4515 escaping |
| Should you manually escape values before calling `.is(...)`? | No, avoid double escaping; let the builder handle it |
| Does `(uid=*)` search for a literal `*`? | No, that is a presence filter |
| Do DN escaping and filter escaping share the same rules? | No; they belong to two different syntaxes |
| Does Unicode input always have to be hex-escaped? | No; valid UTF-8 can be passed directly, or octets escaped individually when needed |
| Does filter escaping prevent overly broad subtree queries? | No; separate base/scope restrictions, ACLs, and resource limits are required |

## 11. Key takeaways

- LDAP filters follow RFC 4515 syntax. In an **assertion value**, escape `*`, `(`, `)`, `\`, and NUL as `\2a`, `\28`, `\29`, `\5c`, and `\00` respectively.
- **Keep filter structure in code; treat user input strictly as values.** With Spring LDAP, prefer `LdapQueryBuilder.where(...).is(value)` or appropriate filter builders.
- Distinguish exact, presence, and substring filters. User-supplied asterisks must remain literal data when exact matching is required; wildcards should only appear when intentionally enabled by the application.
- **Filter escaping, DN escaping, and URL encoding are different.** Apply the right mechanism in the right place and avoid double escaping.
- Pair escaping with search scope limits, least-privilege ACLs, secure LDAP connections, error handling, and tests for special characters. Never use a search filter containing a password instead of LDAP bind authentication.

### References

- [RFC 4515 – Lightweight Directory Access Protocol (LDAP): String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515)
- [RFC 4514 – LDAP: String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514)
- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
