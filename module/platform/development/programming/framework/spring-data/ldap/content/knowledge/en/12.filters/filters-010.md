# Escaping Filter Values and Distinguishing from DN Escaping

## 1. Why Must We Distinguish Two Types of Escaping?

LDAP applications commonly receive UIDs, emails, group names, or DNs from requests and use that data to search the directory. If input is concatenated directly into a filter or DN, characters in the data can be interpreted as syntax.

Example:

```java
String uid = request.getParameter("uid");
String filter = "(uid=" + uid + ")";
```

If a user sends:

```text
*)(|(objectClass=*))
```

then the concatenated filter can become:

```text
(uid=*)(|(objectClass=*)))
```

The intent to look up a single UID has turned into an expression with an extra OR branch. This is **LDAP filter injection**.

Another bug occurs when building DNs via string concatenation:

```java
String dn = "uid=" + uid + ",ou=people,dc=example,dc=org";
```

If the UID contains a comma, plus sign, or backslash, the string can be parsed into multiple unintended RDNs.

LDAP has two independent contexts:

- **RFC 4515 — Search Filter String Representation:** escapes assertion values inside filters.
- **RFC 4514 — Distinguished Names:** escapes AVA/RDN values when representing DNs.

Never use a single escape function for both. A valid DN string still needs filter escaping when placed inside a filter; filter escaping also does not produce a valid DN.

Within the **SPRING_DATA_LDAP** module, Spring Data LDAP and Spring LDAP provide repositories, ODM, `LdapQueryBuilder`, `LdapTemplate`, and DN builders. This lesson focuses on the boundary between data and syntax when querying a directory.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish assertion values in filters from RDN values in DNs.
2. Identify the special octets requiring escaping per RFC 4515.
3. Build DNs with `LdapNameBuilder` instead of string concatenation.
4. Use `LdapQueryBuilder`, `LdapEncoder.filterEncode`, or JNDI parameterized search.
5. Handle filters searching DN-valued attributes such as `member`.
6. Keep attribute descriptions, operators, and filter structure under application control.
7. Write tests covering asterisks, parentheses, backslashes, NUL, Unicode, and commas in RDNs.

## 2. Structure of an LDAP Search Filter

RFC 4515 defines the string representation of filters. Some examples:

```text
(uid=linh)
(&(objectClass=inetOrgPerson)(uid=linh))
(|(uid=linh)(mail=linh@example.org))
(!(accountStatus=disabled))
(mail=*)
```

A basic assertion has the form:

```text
(attributeDescription=assertionValue)
```

**The part requiring filter escaping is the assertion value.** The attribute description, operator, parentheses, and AND/OR/NOT structure are filter syntax. Never let arbitrary input control these structural parts.

### 2.1. Special Octets per RFC 4515

Inside an assertion value, the following five octets must be represented by a backslash and two hex digits:

| Octet | Character | Escape |
| --- | --- | --- |
| 0x00 | NUL | `\00` |
| 0x28 | `(` | `\28` |
| 0x29 | `)` | `\29` |
| 0x2a | `*` | `\2a` |
| 0x5c | `\` | `\5c` |

Example:

```text
Input:
a*)(uid=*)\admin

Encoded assertion value:
a\2a\29\28uid=\2a\29\5cadmin

Filter:
(uid=a\2a\29\28uid=\2a\29\5cadmin)
```

The filter parser decodes hex escapes back into data. Parentheses, wildcards, and backslashes in the input no longer alter the filter structure.

### 2.2. Unicode and UTF-8

LDAP filter strings use UTF-8. When escaping octets beyond the special characters, follow RFC 4515's octet/UTF-8 rules; never replace a Unicode code point with an arbitrary hex pair.

For instance, the Vietnamese string `Nguyễn Văn An` can be passed as a Java Unicode string to the query builder. If writing a custom encoder, convert the string to UTF-8 bytes before applying octet rules. Never encode/decode Unicode one Java `char` at a time.

## 3. Escaping DNs per RFC 4514

A DN is an entry's hierarchical name. Example:

```text
uid=linh,ou=people,dc=example,dc=org
```

If a UID contains a comma, it cannot be inserted raw:

```text
uid=doe, john,ou=people,dc=example,dc=org
```

The comma inside the RDN value must be escaped:

```text
uid=doe\, john,ou=people,dc=example,dc=org
```

### 3.1. Characters to Watch in RDN Values

RFC 4514 specifies how to represent special characters. Cases commonly requiring escaping:

- Leading or trailing spaces in a value.
- A leading `#` character.
- Commas `,`, plus signs `+`, double quotes `"`.
- Backslashes `\`, less-than `<`, and greater-than `>`.
- Semicolons `;` and equals signs `=`.
- NUL (0x00), typically represented as `\00`.

These characters follow positional rules. Do not write naive string-replace functions that fail to handle Unicode, bytes, and leading/trailing positions accurately.

### 3.2. Using `LdapNameBuilder` to Build DNs

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name userDn = LdapNameBuilder
    .newInstance("ou=people,dc=example,dc=org")
    .add("uid", "doe, john")
    .build();
```

The builder constructs the DN from RDN components and handles value representation. You do not need to concatenate commas or guess when to add backslashes.

### 3.3. Parsing an Existing DN with `LdapName`

```java
import javax.naming.ldap.LdapName;

LdapName parsed = new LdapName(
    "uid=doe\\, john,ou=people,dc=example,dc=org"
);
```

Parsing a DN does not mean trusting that DN. The application still must verify whether the DN belongs to a naming context/OU the caller is authorized to access. Syntactic escaping does not replace authorization.

## 4. When a Filter Contains a DN: Handle Both Contexts

Suppose a group has a DN-valued attribute:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=doe\, john,ou=people,dc=example,dc=org
```

The application wants to find the group by member DN. There are two steps:

1. **Build the user DN:** escape the UID value inside the RDN per RFC 4514, ideally via `LdapNameBuilder`.
2. **Place the DN into the filter:** the constructed DN string becomes an assertion value, so it must be escaped per RFC 4515 if assembling a raw filter.

```text
UID input:
  doe, john
       |
       | LdapNameBuilder / RFC 4514
       v
DN:
  uid=doe\, john,ou=people,dc=example,dc=org
       |
       | LdapEncoder.filterEncode / RFC 4515
       v
Filter assertion value:
  uid=doe\5c, john,ou=people,dc=example,dc=org
```

The backslash from the DN representation is filter-escaped to `\5c` when the DN string becomes an assertion value. The filter parser decodes `\5c` back into a backslash; the server then compares `member` values using DN semantics.

Do not escape the DN string a second time with RFC 4514. The outer step is **filter escaping**, because the DN string is now sitting inside a filter.

## 5. Approach 1: Using Spring `LdapQueryBuilder`

For typical equality queries, prefer the query builder over string concatenation:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

String uid = requestUid;

LdapQuery ldapQuery = query()
    .base("ou=people")
    .where("objectClass").is("inetOrgPerson")
    .and("uid").is(uid);

List<String> names = ldapTemplate.search(
    ldapQuery,
    (AttributesMapper<String>) attrs ->
        (String) attrs.get("cn").get()
);
```

The query builder preserves the application-defined filter structure and encodes assertion values when building the filter. `uid` is data; `objectClass`, attribute names, operators, and search base are structural parts controlled by code.

### 5.1. Avoid Concatenating Input into Filter Strings

Do not write:

```java
String filter = "(&(objectClass=inetOrgPerson)(uid=" + uid + "))";
ldapTemplate.search(filter, mapper);
```

Input may contain characters that alter filter structure.

### 5.2. Attribute Descriptions and Operators Must Also Be Controlled

Assertion values are not the only injection vector. If an API lets callers supply arbitrary attributes or operators, interpolating those parts into a filter can alter syntax as well.

Use an enum/allowlist:

```java
enum SearchField {
    UID("uid"),
    MAIL("mail"),
    COMMON_NAME("cn");

    private final String attribute;

    SearchField(String attribute) {
        this.attribute = attribute;
    }

    String attribute() {
        return attribute;
    }
}
```

If a product supports advanced search, design a query model with field/operator allowlists, depth limits, and condition count bounds, then construct the filter from that model. Never treat a parseable filter string as an authorized filter.

## 6. Approach 2: `LdapEncoder.filterEncode`

Spring LDAP provides `LdapEncoder.filterEncode(String)` to encode values for filters:

```java
import org.springframework.ldap.support.LdapEncoder;

String rawValue = "a*)(uid=*)\\admin";
String safeValue = LdapEncoder.filterEncode(rawValue);

String filter =
    "(&(objectClass=inetOrgPerson)(uid=" + safeValue + "))";
```

Here the filter structure is an application constant. Only `rawValue` comes from input and is filter-encoded prior to insertion.

Illustrative result:

```text
raw:
a*)(uid=*)\admin

encoded:
a\2a\29\28uid=\2a\29\5cadmin
```

### 6.1. Encode Only Once

```java
String once = LdapEncoder.filterEncode(rawValue);
String twice = LdapEncoder.filterEncode(once); // Wrong: double encoding
```

Encoding twice turns the backslash in the first escape sequence into literal backslash data, causing the server to receive a different value than the original input.

Good conventions:

- Keep `rawValue` for the unencoded original data.
- Encode at the boundary where the value enters the filter.
- Never pass already-encoded strings across multiple layers that encode again.
- Never persist filter-encoded strings as business data.

### 6.2. Intentional Wildcards

In substring searches, wildcards must be added by the **application**, not controlled by input:

```java
String safePrefix = LdapEncoder.filterEncode(userPrefix);
String filter =
    "(&(objectClass=inetOrgPerson)(cn=" + safePrefix + "*))";
```

Asterisks entered by the user are encoded as literal `\2a`; only the trailing asterisk appended by code acts as a wildcard. For exact matches, do not add wildcards.

## 7. Approach 3: JNDI Parameterized Search

JNDI `DirContext.search` has an overload accepting a filter expression and an argument array:

```java
import javax.naming.NamingEnumeration;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(new String[] {"uid", "cn", "mail"});

NamingEnumeration<SearchResult> results = context.search(
    "ou=people",
    "(&(objectClass=inetOrgPerson)(uid={0}))",
    new Object[] {uid},
    controls
);

try {
    while (results.hasMore()) {
        SearchResult result = results.next();
        // Process results.
    }
} finally {
    results.close();
}
```

The provider substitutes placeholder `{0}` with an assertion value encoded under LDAP filter rules. Never substitute placeholders manually using `String.replace` or `String.format`; use the parameterized overload.

### 7.1. Placeholders Are Only for Assertion Values

Parameterization does not mean you can pass attribute names or operators:

```java
// Do not use placeholders to bind attribute descriptions:
context.search(base, "({0}={1})",
    new Object[] {attributeName, value}, controls);
```

Filter arguments do not turn attribute descriptions into SQL-like identifier parameters. Attributes, matching rules, operators, and filter structure must remain constants or come from an allowlist.

### 7.2. JNDI with DN-Valued Attributes

First build the DN, then pass the DN string as a filter argument:

```java
Name memberDn = LdapNameBuilder.newInstance("dc=example,dc=org")
    .add("ou", "people")
    .add("uid", "doe, john")
    .build();

NamingEnumeration<SearchResult> groups = context.search(
    "ou=groups",
    "(member={0})",
    new Object[] {memberDn.toString()},
    controls
);
```

JNDI encodes the DN string as a filter assertion value. The DN was constructed via `LdapNameBuilder`; do not filter-encode it before passing it to the parameterized search API, as that would double-encode it.

## 8. Searching DN-Valued Attributes with Spring LDAP

Example using `member` to find groups containing a user:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

Name memberDn = LdapNameBuilder.newInstance("dc=example,dc=org")
    .add("ou", "people")
    .add("uid", "doe, john")
    .build();

LdapQuery groupsContainingUser = query()
    .base("ou=groups")
    .where("objectClass").is("groupOfNames")
    .and("member").is(memberDn.toString());
```

The query builder encodes `memberDn` in the filter context. The inner DN string was already constructed in the DN context; that is why two steps cannot be replaced by one generic escape function.

If using a raw filter:

```java
String filterDn = LdapEncoder.filterEncode(memberDn.toString());
String filter = "(member=" + filterDn + ")";
```

Choose strictly one approach:

- Query builder / JNDI parameterized search: pass the un-filter-encoded DN string as the value; the library encodes it.
- Raw filter string: call `LdapEncoder.filterEncode` once on the DN string.

Never pass an already-encoded `filterDn` into the query builder or parameterized search.

## 9. Comparing Filter Escaping and DN Escaping

| Criterion | Filter escaping — RFC 4515 | DN escaping — RFC 4514 |
| --- | --- | --- |
| Context | Assertion value inside a filter. | AVA/RDN value inside a DN. |
| Goal | Prevent data from becoming filter syntax. | Prevent data from becoming DN delimiters/syntax. |
| Typical characters | NUL, `(`, `)`, `*`, backslash. | Leading/trailing space, leading `#`, `,`, `+`, quote, backslash, `<`, `>`, `;`, `=`, NUL. |
| Tools | `LdapEncoder.filterEncode`, `LdapQueryBuilder`, JNDI filter arguments. | `LdapNameBuilder`, `LdapName`. |
| Not interchangeable | Do not use to construct RDNs. | Do not use to insert raw values into filters. |

**Important example:** The DN `uid=doe\, john,ou=people,dc=example,dc=org` is the value of the filter `(member=...)`. The DN's backslash must be filter-escaped to `\5c` at the outer layer. The filter parser decodes the backslash before the directory processes the DN value.

## 10. Parts of a Filter That Must Never Come from Arbitrary Input

| Component | Appropriate Source | How to Control |
| --- | --- | --- |
| Assertion values like UID/email | Request or business logic | Filter encoder / query builder / JNDI args. |
| DN used as `member` value | Constructed DN or directory lookup | Build/parse DN, then filter-encode at filter layer. |
| Attribute descriptions like `uid`, `mail` | Code / schema | Enum / allowlist. |
| Operators `=`, `>=`, `<=`, `~=` | Code / business logic | Pick from fixed enum / code branches. |
| AND/OR/NOT and parentheses | Code | Use query / filter builders. |
| Search base | Configuration / authorization policy | Restrict to permitted OUs / naming contexts. |
| Search scope | Code / policy | Choose `OBJECT`/`ONELEVEL`/`SUBTREE` per use case. |

Never accept a full filter string from a public API:

```json
{
  "filter": "(&(objectClass=*)(|(uid=*)(mail=*)))"
}
```

If a product needs advanced search, design a query model with field/operator allowlists, depth limits, and condition count limits, then build the filter from that model. Never treat a syntactically valid filter as an authorized filter.

## 11. Unit Tests for Encoders and DN Builders

### 11.1. Testing RFC 4515 Filter Encoding

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.support.LdapEncoder;

class LdapFilterEncodingTests {

    @Test
    void escapesFilterAssertionOctets() {
        String input = "a*)(uid=*)\\admin";

        assertThat(LdapEncoder.filterEncode(input))
            .isEqualTo("a\\2a\\29\\28uid=\\2a\\29\\5cadmin");
    }

    @Test
    void preservesOrdinaryUnicodeText() {
        assertThat(LdapEncoder.filterEncode("Nguyễn Văn An"))
            .isEqualTo("Nguyễn Văn An");
    }
}
```

The Unicode test verifies the encoder does not corrupt normal text. On-the-wire byte encoding is still handled by the provider under LDAP/UTF-8.

### 11.2. Testing DN Builder with Commas

```java
import static org.assertj.core.api.Assertions.assertThat;

import javax.naming.Name;
import javax.naming.ldap.LdapName;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.support.LdapNameBuilder;

class LdapDnEncodingTests {

    @Test
    void buildsOneRdnWhenValueContainsComma() throws Exception {
        Name dn = LdapNameBuilder
            .newInstance("ou=people,dc=example,dc=org")
            .add("uid", "doe, john")
            .build();

        assertThat(dn).isEqualTo(
            new LdapName(
                "uid=doe\\, john,ou=people,dc=example,dc=org"
            )
        );
        assertThat(dn.size()).isEqualTo(4);
    }
}
```

This test proves the comma in the UID stays within a single RDN rather than creating an unintended extra RDN.

### 11.3. Testing Two Layers of Escaping

```java
@Test
void dnValueMustBeFilterEncodedWhenInsertedIntoRawFilter() {
    Name memberDn = LdapNameBuilder
        .newInstance("dc=example,dc=org")
        .add("ou", "people")
        .add("uid", "doe, john")
        .build();

    String filterValue =
        LdapEncoder.filterEncode(memberDn.toString());

    assertThat(filterValue).contains("\\5c");
    assertThat(filterValue).doesNotContain("\\,");
}
```

The DN builder produces an RDN-escaped DN string; the filter encoder escapes the backslash inside that DN string to `\5c`. When verifying DNs, prefer comparing `Name` objects over formatted strings.

## 12. Integration Test: Query Immune to Filter Injection

Suppose the test directory contains normal users under `ou=people`. We want to prove input containing filter syntax is still treated as a single UID value:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.ldap.DataLdapTest;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

@DataLdapTest
class SafeLdapSearchTests {

    @Autowired
    private LdapTemplate ldapTemplate;

    @Test
    void userInputIsTreatedAsOneUidValue() {
        String attackerInput = "*)(|(objectClass=*))";

        LdapQuery safeQuery = query()
            .base("ou=people")
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(attackerInput);

        List<String> results = ldapTemplate.search(
            safeQuery,
            (AttributesMapper<String>) attrs ->
                (String) attrs.get("uid").get()
        );

        // The fixture has no UID matching this payload.
        // Result must be empty, not returning all people.
        assertThat(results).isEmpty();
    }
}
```

This test requires a fixture with normal users. If the code were replaced by raw filter concatenation, the payload could return multiple entries or trigger syntax errors; the query builder preserves the input as a single assertion value.

## 13. Integration Test: Raw Filter with a DN-Valued Attribute

If an application needs a raw filter for complex structure, filter-encode the DN string at the outer layer:

```java
Name memberDn = LdapNameBuilder
    .newInstance("dc=example,dc=org")
    .add("ou", "people")
    .add("uid", "doe, john")
    .build();

String safeMemberValue =
    LdapEncoder.filterEncode(memberDn.toString());

String filter =
    "(&(objectClass=groupOfNames)(member=" +
    safeMemberValue + "))";

List<String> groups = ldapTemplate.search(
    filter,
    (AttributesMapper<String>) attrs ->
        (String) attrs.get("cn").get()
);
```

The fixture should include one group containing that exact member DN and another without it. Verify that the first group is found and the second is not, even when the DN contains a comma in an RDN.

Whenever `LdapQueryBuilder` or JNDI parameterized search suffices, prefer them to minimize manual filter assembly.

## 14. Substring Search and Controlled Wildcards

Prefix searches may require wildcards:

```java
String safePrefix = LdapEncoder.filterEncode(userPrefix);
String filter =
    "(&(objectClass=inetOrgPerson)(cn=" + safePrefix + "*))";
```

In this example, asterisks entered by users are encoded as literal `\2a`; only the trailing wildcard added by code acts as a wildcard. For exact matches, do not append wildcards.

Separate use cases cleanly:

- Exact match: encode the whole input, add no wildcards.
- Prefix match: encode input, then append a fixed trailing wildcard.
- Suffix match: prepend a fixed leading wildcard.
- Contains match: add fixed leading and trailing wildcards.

Broad wildcards can produce expensive queries. Beyond escaping, enforce base DN, scope, time limit, size limit, and rate limits.

## 15. DN Escaping Does Not Replace Authorization Checks

A DN can be validly constructed yet still point to an area the caller is not permitted to access:

```text
cn=admins,ou=groups,dc=example,dc=org
```

If a caller is only permitted to manage groups under `ou=teams`, escaping the DN properly does not grant access to `ou=groups`.

For DN-based operations:

1. Construct the DN with a builder or parse with `LdapName`.
2. Verify the DN resides inside an allowed naming context/subtree.
3. Authenticate the caller and enforce business authorization.
4. Use an LDAP bind identity with appropriate ACLs.
5. Send operations over TLS per policy.

Escaping does not replace ACLs or authorization.

## 16. Common Mistakes

| Mistake | Cause | Fix |
| --- | --- | --- |
| Filter returns too many results | Concatenating raw input turns wildcards/AND/OR into syntax. | Use query builder, JNDI arguments, or `filterEncode`. |
| Filter syntax error | Unescaped parentheses, backslashes, or NUL. | Escape assertion values per RFC 4515. |
| Cannot find DN with comma | DN built via string concatenation or wrong escaping. | Use `LdapNameBuilder`, `LdapName`. |
| Group search by member DN misses match | Valid DN was not filter-escaped when inserted into raw filter. | Filter-encode the DN string per RFC 4515 at the outer layer. |
| Query misses after encoding | Double encoding or using a DN encoder by mistake. | Encode exactly once, in the right context. |
| Dynamic attribute search fails | Input controls attribute description/operator. | Allowlist fields/operators; parameterize only assertion values. |
| Prefix search fails | Wildcard got escaped or encoded. | Have the application append a fixed wildcard after encoding the prefix. |
| Unicode UID search fails | Manual code-point encoding error or unexpected charset. | Use Java Unicode strings and provider UTF-8; check server/schema. |
| Valid DN operation rejected | ACL/authorization forbids it. | Check permissions; escaping does not grant access. |
| Results differ across servers | Different matching rules/schemas. | Test against the target directory and attribute syntax. |

## 17. Filter and DN Security Checklist

- [ ] Distinguished RFC 4515 filter escaping from RFC 4514 DN escaping.
- [ ] Never concatenate raw input into filter strings.
- [ ] Assertion values are encoded exactly once.
- [ ] Attribute descriptions and operators come from code/allowlists.
- [ ] AND/OR/NOT and search scope are controlled by the application.
- [ ] Use `LdapQueryBuilder` or JNDI parameterized search for dynamic queries.
- [ ] When a filter contains a DN, build the DN first and filter-encode the DN string if assembling a raw filter.
- [ ] Never filter-encode a DN before passing it to APIs that auto-encode parameters.
- [ ] Use `LdapNameBuilder`/`LdapName`, never concatenate DNs from input.
- [ ] Never split DNs on commas to parse them.
- [ ] Substring wildcards are added deliberately by the application.
- [ ] Tests cover asterisks, parentheses, backslashes, NUL, Unicode, and commas.
- [ ] Base DN, scope, size/time limits, and rate limits are enforced.
- [ ] Authorization/ACLs are verified independently of escaping.
- [ ] Never log raw filters, passwords, or sensitive data broadly.

## 18. Practice Exercises

1. Escape the value `*)(|(objectClass=*))` for use as an assertion value in `(uid=...)`. Explain why it can no longer alter the filter structure.
2. Build a DN for UID `doe, john` using `LdapNameBuilder`. Write the escaped DN representation.
3. Build a filter searching `(member=<user DN>)`. Why must the DN string be filter-escaped even though the DN was already escaped per RFC 4514?
4. Write the same equality query using `LdapQueryBuilder`, `LdapEncoder.filterEncode`, and JNDI parameterized search.
5. An API receives an attribute, operator, and value. Which part should be parameterized/escaped? Which parts must use an allowlist?
6. Design a prefix search so that an asterisk in the input acts as a literal character while the trailing wildcard is added by the application.
7. Why does double-encoding `\2a` into `\5c2a` change the searched value?
8. Write JUnit tests covering NUL, parentheses, backslashes, and Unicode.
9. Explain why a properly built DN does not imply the caller is authorized to modify that entry.
10. Design an integration test with two groups where only one contains a user DN with a comma in its RDN; verify the filter does not return the wrong group.

## 19. References

- [RFC 4515 — String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): filter syntax, assertion values, and octet escaping.
- [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN syntax and RDN/AVA escaping.
- [RFC 4511 — LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511): SearchRequest, filter representation, search scope, and results.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): `LdapQueryBuilder`, `LdapQuery`, `LdapTemplate`, and search APIs.
- [Spring LDAP API — LdapEncoder](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/support/LdapEncoder.html): `filterEncode` for assertion values.
- [Spring LDAP API — LdapNameBuilder](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/support/LdapNameBuilder.html): building DNs from RDN components.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): repository query methods and ODM.
- [Oracle Java SE — DirContext](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/DirContext.html): JNDI search with filter expressions and arguments.
- [Oracle JNDI Tutorial — LDAP Search](https://docs.oracle.com/javase/jndi/tutorial/ldap/search/search.html): search filters and parameterized search.
