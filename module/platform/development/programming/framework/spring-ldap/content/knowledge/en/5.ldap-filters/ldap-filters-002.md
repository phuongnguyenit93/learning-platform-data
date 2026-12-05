# Equality, Presence, and Substring Filters

In **Spring LDAP**, an application does not always know an entry's Distinguished Name (DN) in advance to read it directly. Many scenarios only have a user ID `uid`, need to filter people who have an email address, or search for names containing a text fragment. **LDAP search filters** let you describe those conditions. The three foundational types are **equality**, **presence**, and **substring** filters.

This lesson belongs to the **LDAP Filters** chapter of the **SPRING_LDAP** module, using the hypothetical directory tree `dc=example,dc=org`. You will see how to interpret RFC 4515 syntax, the impact of schemas and matching rules, Java examples using `LdapTemplate` and `LdapQueryBuilder`, as well as techniques for handling special characters in user-supplied values. These principles also apply when using `LdapClient` or LDAP ODM.

After this lesson, you will be able to:

- Write and explain the filters `(uid=lan)`, `(mail=*)`, and `(cn=Lan*)`.
- Distinguish between a syntactical wildcard `*` and a literal `*` character in data.
- Understand the difference between value equality, attribute presence, and substrings.
- Build filters using Spring LDAP APIs to avoid syntax errors and LDAP injection.
- Combine search base, scope, access permissions, and search conditions for a business-accurate query.

## 1. A search filter is one part of an LDAP search operation

An LDAP search operation typically consists of the following components:

1. **Search base (base DN):** the branch in the Directory Information Tree (DIT) where the search begins.
2. **Search scope:** only the base entry (`base object`), immediate children (`one-level`), or the entire subtree (`subtree`).
3. **Search filter:** the condition an entry must satisfy to match.
4. **Attributes to return:** the attributes to retrieve, such as `uid`, `cn`, `mail`.
5. **Server policies:** access permissions, time/size limits, schema, and matching rules.

Example:

```text
Base DN:  ou=people,dc=example,dc=org
Scope:    subtree
Filter:   (uid=lan)
Return:   uid, cn, mail
```

The condition `(uid=lan)` checks the attribute of entries **within the search scope**. It does not move the search base to another branch, nor does it guarantee permission to read the entry. **A filter is not a DN**: a DN is a name that locates an entry, whereas a filter is an expression that decides which entries to find.

Filter strings are defined in [RFC 4515](https://www.rfc-editor.org/rfc/rfc4515). Basic conditions are enclosed in parentheses:

```text
(attribute=assertion)
```

Here `attribute` is an attribute description such as `uid`, `mail`, or `cn`, and the syntax and content after the equals sign determine the type of check.

## 2. Equality filter: attribute equals a value

An **equality filter** has the form:

```ldap
(attribute=value)
```

Examples:

| Filter | Meaning |
| --- | --- |
| `(uid=lan)` | Entry has at least one `uid` value matching `lan`. |
| `(mail=lan@example.org)` | Entry has an email matching the given value. |
| `(cn=Lan Nguyen)` | Entry has a `cn` name matching `Lan Nguyen`. |
| `(objectClass=inetOrgPerson)` | Entry has an `objectClass` value matching `inetOrgPerson`. |

### "Equality" is determined by the LDAP schema

**Equality** is not simply equivalent to `String.equals` in Java. The LDAP schema defines the `EQUALITY` matching rule for each attribute type:

- `caseIgnoreMatch` may ignore case differences within the scope of the corresponding comparison rules.
- `caseExactMatch` requires case-sensitive matching.
- Matching rules for numbers, DNs, or other syntaxes may apply their own normalization rules.
- Some attributes do not support an equality matching rule in the way you might assume; the server may return no match or respond according to the schema.

For example, `(cn=lan nguyen)` can match an entry with `cn: Lan Nguyen` if `cn` uses a case-insensitive matching rule. You should not simulate server comparisons with `String.equalsIgnoreCase` and assume the results will always be identical.

### Multi-valued attributes: only one value needs to match

An entry may contain:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
mail: l.nguyen@example.org
```

The equality filter `(mail=l.nguyen@example.org)` can match even though the entry also has `mail: lan@example.org`. For multi-valued attributes, having one value satisfy the condition is sufficient under filter semantics; it does not mean the entire set of values equals a single string.

### Equality with an empty value is a separate case

```text
(mail=)   ← Equality assertion with an empty value.
(mail=*)  ← Presence filter: the mail attribute is present.
```

These two filters are **not equivalent**. Many attributes prohibit empty values in the schema; `(mail=)` may fail to match or may not be supported by the server as expected. If you want to find people **without `mail`**, consider negating a presence filter: `(!(mail=*))`.

## 3. Presence filter: is the attribute present or not?

A **presence filter** has the exact form:

```ldap
(attribute=*)
```

The `*` in this expression means **checking for the presence** of the attribute:

| Filter | Meaning |
| --- | --- |
| `(mail=*)` | Entry has the `mail` attribute. |
| `(telephoneNumber=*)` | Entry has a telephone number. |
| `(jpegPhoto=*)` | Entry has a photo attribute, if visible under the schema and access permissions. |
| `(objectClass=*)` | Entry has `objectClass`; commonly used to find entries in a branch, though too broad without limits. |

To find entries missing an email:

```ldap
(!(mail=*))
```

To restrict to the appropriate user type:

```ldap
(&(objectClass=inetOrgPerson)(!(mail=*)))
```

`&` means **AND**, and `!` means **NOT**. Here the expression inside `!` is still a presence filter. In combined queries, you can pair presence with equality to avoid matching groups or organizational units as well.

One point to verify on a real system: **ACLs** can affect the visibility of entries/attributes and how the server evaluates filters. "The application does not see `mail`" is not enough to conclude "the directory truly does not store `mail`" if the bind account has restricted permissions.

## 4. Substring filter: matching the start, end, or middle of a value

A **substring filter** uses `*` as a wildcard to represent arbitrary segments between given text fragments:

```ldap
(attribute=prefix*)
(attribute=*suffix)
(attribute=*middle*)
(attribute=pre*middle*post)
```

Each `*` in a substring filter can match a segment of any length, including an empty string. The order of the fixed fragments is preserved.

| Filter | Intended meaning |
| --- | --- |
| `(cn=Lan*)` | `cn` starts with `Lan`. |
| `(cn=*Nguyen)` | `cn` ends with `Nguyen`. |
| `(cn=*Nguy*)` | `cn` contains `Nguy`. |
| `(cn=La*n)` | `cn` starts with `La` and ends with `n`. |
| `(cn=*Lan*Nguyen*)` | In `cn`, `Lan` appears before `Nguyen`. |

Comparison:

```text
(cn=Lan)   equality: matches the value Lan
(cn=Lan*)  substring: starts with Lan
(cn=*)     presence: the cn attribute exists
```

**`(cn=*)` is a presence filter, not a substring filter.** Although both use an asterisk, they belong to two different filter forms in LDAP grammar.

### Substring matching depends on schema rules

An attribute type typically needs an appropriate **`SUBSTR` matching rule** to be searchable by substring. Not every attribute supports substrings; binary byte fields, certificates, or identifier fields should not be assumed to support `*text*` pattern searches.

Like equality, whether substring matching is case-sensitive or normalizes whitespace depends on the `SUBSTR` matching rule. If a syntactically valid filter returns no results, check the schema and scope before concluding that the data does not exist.

## 5. Predicting results with a sample entry table

Suppose under `ou=people,dc=example,dc=org` we have these entries:

| Entry | `cn` | `uid` | `mail` |
| --- | --- | --- | --- |
| `uid=lan` | `Lan Nguyen` | `lan` | `lan@example.org` |
| `uid=lananh` | `Lan Anh` | `lananh` | Not set |
| `uid=an` | `An Tran` | `an` | `an@example.org` |
| `uid=thanh` | `Thanh Lan` | `thanh` | `thanh@example.org` |

Assuming `cn` has a case-insensitive substring matching rule and the search account has sufficient permissions:

| Filter | Expected matching entries | Reason |
| --- | --- | --- |
| `(uid=lan)` | `uid=lan` | Equality on `uid`. |
| `(mail=*)` | `uid=lan`, `uid=an`, `uid=thanh` | Has `mail`. |
| `(!(mail=*))` | `uid=lananh` | `mail` is absent. |
| `(cn=Lan*)` | `uid=lan`, `uid=lananh` | Name starts with `Lan`. |
| `(cn=*Lan)` | `uid=thanh` | Name ends with `Lan`. |
| `(cn=*Lan*)` | `uid=lan`, `uid=lananh`, `uid=thanh` | Name contains `Lan`. |
| `(cn=Lan)` | None | No entry has `cn` equal to just `Lan`. |

These are results on **hypothetical data**. Results in a real directory also depend on the schema, search scope, ACLs, and whether other entries exist in the same branch.

## 6. When `*` is user-entered text, it must be escaped

An asterisk can be part of **filter syntax** or an **actual literal text character**. Suppose a group name is `Dev*Ops`, where the asterisk is literal data:

```text
(cn=Dev*Ops)      Substring: * is a wildcard.
(cn=Dev\2aOps)    Equality: \2a represents the literal * character.
(cn=*Dev\2aOps*)  Substring containing the literal Dev*Ops.
```

According to [RFC 4515](https://www.rfc-editor.org/rfc/rfc4515), characters that must be escaped in an assertion value include:

| Data character | Escape in filter |
| --- | --- |
| `*` | `\2a` |
| `(` | `\28` |
| `)` | `\29` |
| `\` | `\5c` |
| NUL byte (0x00) | `\00` |

`\HH` uses **two hexadecimal digits to represent one octet**. The asterisk `*` is byte `0x2A` in ASCII/UTF-8; `\2a` represents a literal asterisk after decoding and is no longer a wildcard operator.

For valid Unicode characters, a filter string may contain UTF-8. When hex encoding is needed, you must encode the **UTF-8 octets**, not assume one Unicode code point always corresponds to one byte.

### DN escaping and filter escaping are different

```text
DN:     cn=Nguyen\, Lan,ou=people,dc=example,dc=org
Filter: (cn=Nguyen, Lan)
```

A comma in a **DN** value must be escaped so it is not mistaken for an RDN separator. A comma **in a filter** is not among the characters that require escaping under RFC 4515.

Do not share the same escape function for both DNs and filters. Spring LDAP provides `LdapNameBuilder` for constructing DNs, while filters should be built with `LdapQueryBuilder` or a context-appropriate filter escaping utility.

## 7. Equality and presence with `LdapQueryBuilder`

Suppose the application configures the LDAP base `dc=example,dc=org`:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=svc-reader,ou=service,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

This is an illustrative configuration. In real environments, the bind account should have least-privilege permissions, the password must be managed through an appropriate secrets mechanism, and TLS connections must verify server certificates.

### Equality from a dynamic value

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

// Inside a service where ldapTemplate is injected:
String requestedUid = "lan";

LdapQuery byUid = LdapQueryBuilder.query()
    .base("ou=people")
    .where("uid").is(requestedUid);

List<String> names = ldapTemplate.search(
    byUid,
    (AttributesMapper<String>) attrs ->
        (String) attrs.get("cn").get()
);
```

`.where("uid").is(requestedUid)` expresses **equality**. The query builder encodes the value in context, helping avoid assembling filters via string concatenation from untrusted input.

### Presence: users who have an email

```java
LdapQuery withEmail = LdapQueryBuilder.query()
    .base("ou=people")
    .where("mail").isPresent();

List<String> usersWithEmail = ldapTemplate.search(
    withEmail,
    (AttributesMapper<String>) attrs ->
        (String) attrs.get("uid").get()
);
```

`.isPresent()` generates the **presence** filter `(mail=*)`. For entries that are not guaranteed to have `uid`, the mapper should check the returned attribute before reading its value; this example assumes user entries have `uid`.

Both examples use `ou=people` **relative** to the base configured in `ContextSource`. Passing the full `dc=example,dc=org` again into an API that expects a relative name can cause the query to target the wrong branch.

## 8. Substring with `LdapQueryBuilder` and dynamic values

### Intentional pattern defined by the application

```java
LdapQuery startsWithLan = LdapQueryBuilder.query()
    .base("ou=people")
    .where("cn").like("Lan*");

List<String> matchingNames = ldapTemplate.search(
    startsWithLan,
    (AttributesMapper<String>) attrs ->
        (String) attrs.get("cn").get()
);
```

`.like("Lan*")` uses a substring pattern with a wildcard intentionally supplied by the **application**. This is an example with a fixed pattern, without directly concatenating user input.

### Searching for a literal string entered by the user

Suppose a user enters `Lan*(QA)` where the entire string is **literal text**, including the asterisk and parentheses. To search for names containing that exact phrase, you must escape the **value part** first, and then add the intentional wildcards.

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.support.LdapEncoder;

// Inside a service where ldapTemplate is injected:
String rawKeyword = "Lan*(QA)";
String escapedLiteral = LdapEncoder.filterEncode(rawKeyword);

String filter = "(cn=*" + escapedLiteral + "*)";
// (cn=*Lan\2a\28QA\29*)

List<String> results = ldapTemplate.search(
    "ou=people",
    filter,
    (AttributesMapper<String>) attrs ->
        (String) attrs.get("cn").get()
);
```

`LdapEncoder.filterEncode` applies **assertion value** escaping. The two `*` characters added by code outside `escapedLiteral` remain wildcards for a **contains** search. The `*`, `(`, and `)` characters inside the user data can no longer alter the filter structure.

Even when using a dedicated filter builder API from your Spring LDAP version, preserve the same principle: user input is **literal**; only wildcards explicitly permitted by the application become filter syntax.

## 9. Why direct filter string concatenation is dangerous

This is the pattern to avoid:

```java
String filter = "(uid=" + userInput + ")";
```

If `userInput` contains `*`, parentheses, backslashes, or other control sequences, the resulting filter may be interpreted differently from your intent or become syntactically invalid. For instance, an input of `*` turns a lookup for a specific `uid` into `(uid=*)`, a **presence filter**.

To look up a specific user ID safely, write:

```java
LdapQuery safeQuery = LdapQueryBuilder.query()
    .base("ou=people")
    .where("uid").is(userInput);
```

In addition to escaping values, the application must validate **attribute names** if they are chosen by the user. For example, only accept searches on an allowlisted attribute such as `uid`, `cn`, or `mail`; do not let users pass arbitrary attribute names, base DNs, or scopes.

You should also enforce limits on keyword length, maximum returned entries, and bind account permissions. Escaping preserves the **meaning of a value** inside a filter; it does not replace ACLs or resource policies.

## 10. Combining the three filter types with AND, OR, and NOT

LDAP uses prefix operators:

- `&`: AND — all sub-filters must match.
- `|`: OR — at least one sub-filter must match.
- `!`: NOT — negates a single sub-filter.

Examples:

```ldap
(&(objectClass=inetOrgPerson)(mail=*))
```

Finds entries belonging to the specified person object class **and** having an email.

```ldap
(&(objectClass=inetOrgPerson)(cn=Lan*))
```

Finds person entries whose `cn` starts with `Lan`.

```ldap
(|(uid=lan)(mail=lan@example.org))
```

Finds entries with `uid=lan` **or** `mail=lan@example.org`.

```ldap
(&(objectClass=inetOrgPerson)(!(mail=*)))
```

Finds person entries that do not have `mail` within the search scope and under the server's permission evaluation.

Thus, equality, presence, and substring are the **primitive conditions**; compound expressions simply combine them to match business logic. Do not use `&&` or `||` as in Java.

## 11. Common errors in practice

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `(uid=lan)` returns no results | Wrong search base/scope, entry does not exist, ACL, or matching rule. | Verify branch DN, schema, and bind account permissions. |
| `(mail=*)` also returns groups | Presence does not restrict the entry type. | Combine with `objectClass` and an appropriate search base. |
| `(cn=*)` is mistaken for a substring filter | Confusing filter types. | This is presence; use `(cn=Lan*)` for a prefix search. |
| Searching for literal `*` returns too many results | Asterisk was not escaped as `\2a`. | Escape the data, and only add wildcards intentionally. |
| `(mail=)` does not find users missing email | Empty equality does not mean absence. | Use `(!(mail=*))`. |
| `(cn=Lan*)` does not match while equality matches | Missing or different `SUBSTR` matching rule. | Check the schema and server response. |
| Filter breaks when keyword contains `(` or `)` | Direct string concatenation of input. | Use a filter builder or encoder. |
| Slow search or too many results | Large search base, leading wildcard, missing indexes. | Narrow base, add conditions, optimize indexes/limits on server. |
| Comma in name causes escaping error | Confusing DN syntax with filter syntax. | DNs use RFC 4514 escaping; filters use RFC 4515. |

### Performance and uniqueness

Equality on an indexed attribute is usually more efficient than a broad substring search, though performance still depends on the LDAP server and index configuration. A pattern like `(cn=*Lan*)` has a leading wildcard and can be more resource-intensive than `(cn=Lan*)`. Avoid running `(objectClass=*)` over a very large directory tree without limits and a clear business reason.

The filter `(uid=lan)` **does not guarantee a unique result across the entire directory**: `uid=lan` could exist under two different parent branches. The application must control the search base, enforce data policies, and handle 0, 1, or multiple results.

The server also does not guarantee result ordering by default. When an API requires pagination or sorting, use the corresponding server/client capabilities and test against a real directory.

## 12. Testing on a small dataset

To test filters in Spring LDAP, set up a controlled set of entries under a test branch using a schema-compatible LDAP server. Test scenarios should include:

1. **Equality true/false:** `(uid=lan)` finds the expected entry; `(uid=unknown)` returns no results.
2. **Presence:** an entry with `mail` matches `(mail=*)`; an entry without `mail` does not match.
3. **Absence:** `(!(mail=*))` behaves as expected within the test permissions and dataset.
4. **Substring:** test prefix `Lan*`, suffix `*Nguyen`, contains `*Nguy*`, and multiple fixed segments `La*n`.
5. **Matching rule:** verify case-sensitivity behavior and Vietnamese characters under the target server's schema.
6. **Special characters:** an entry with `cn: Dev*Ops` must match literal `(cn=Dev\2aOps)`.
7. **Untrusted input:** `*` or `()` entered by users cannot change the filter structure when passed through the proper API.
8. **Scope/ACL:** the same filter on a different branch or with a different account yields results consistent with configuration.
9. **Limits:** querying `(cn=*)` across many entries does not cause the API to return unbounded results or overload the server.

Illustrative test matrix:

| Filter | Sample entry | Expected result |
| --- | --- | --- |
| `(uid=lan)` | `uid: lan` | Match. |
| `(mail=*)` | Entry with only `uid` and `cn` | No match. |
| `(cn=Lan*)` | `cn: Lan Nguyen` | Match when substring rule is compatible. |
| `(cn=Dev\2aOps)` | `cn: Dev*Ops` | Matches literal asterisk under equality rule. |
| `(cn=Dev*Ops)` | `cn: DevTeamOps` | May match under substring rule. |

Test against a real server rather than only comparing generated filter strings, because schema, matching rules, and access permissions determine the actual results.

## 13. Self-check exercises

**Exercise 1.** Write a filter to find all entries that have `telephoneNumber`.

**Solution:** `(telephoneNumber=*)`, which is a **presence filter**.

**Exercise 2.** Write a filter to find a person whose `uid` equals `minh`.

**Solution:** `(uid=minh)`, which is an **equality filter** (how "equals" is evaluated is defined by the schema).

**Exercise 3.** Write a filter to find entries whose `cn` contains `Dev` anywhere in the value.

**Solution:** `(cn=*Dev*)`, which is a **substring filter**.

**Exercise 4.** Search for `cn` equal to exact `Team*Ops`, where `*` is literal data. Then write a filter to find `cn` containing the substring `Team*Ops`.

**Solution:**

```ldap
(cn=Team\2aOps)
(cn=*Team\2aOps*)
```

`\2a` is a literal asterisk. The two outer asterisks on the second line are wildcards.

**Exercise 5.** Why is `(mail=)` not the right way to find entries missing `mail`?

**Solution:** That is an equality assertion with an empty value, not "does not exist". Use `(!(mail=*))` and restrict by the required entry type and scope.

**Exercise 6.** Spring LDAP has configured the base `dc=example,dc=org`; to find `uid=lan` under `ou=people`, how should the search base and filter be set?

**Solution:** Relative search base `ou=people`, filter `(uid=lan)`. You can use `LdapQueryBuilder.query().base("ou=people").where("uid").is("lan")`.

## 14. Key takeaways

**Equality** `(attribute=value)` matches values according to the schema; **presence** `(attribute=*)` checks whether an attribute exists; **substring** `(attribute=pre*mid*post)` matches text fragments in order. An asterisk `*` can be either a wildcard or a literal character `\2a`, depending on how the filter is written.

When using Spring LDAP, prefer `LdapQueryBuilder` for equality, presence, and application-controlled substring patterns. For dynamic data, escape the assertion value according to RFC 4515 before adding permitted wildcards. Always verify base, scope, schema, and permissions; a valid filter alone does not guarantee correctly scoped or safe results.

References: [RFC 4515 – LDAP Search Filters](https://www.rfc-editor.org/rfc/rfc4515), [RFC 4511 – LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511), [RFC 4512 – LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512), [RFC 4517 – LDAP Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517).
