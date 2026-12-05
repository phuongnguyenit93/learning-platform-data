# Escaping Special Characters in DNs

In LDAP, a **Distinguished Name (DN)** represents the position of an entry in the Directory Information Tree (DIT). A DN has its own syntax: commas separate name components, plus signs can join multiple attribute–value pairs within one RDN, and equals signs separate attribute names from values. Therefore, when **an attribute value contains characters that have syntactic meaning**, you must *escape* them so LDAP interprets them as **data** rather than delimiters.

This lesson belongs to the **DN and Name** chapter of the **SPRING_LDAP** module. This is foundational knowledge for reading and writing entries, specifying a search base, searching, authenticating, and working with `LdapTemplate`, `LdapClient`, or Object-Directory Mapping (ODM) in Spring LDAP. A malformed DN can cause a "No Such Object" error, return the wrong entry, or introduce DN syntax injection risks when an application concatenates input data into strings.

**Objectives:** after this lesson, you will be able to:

- Recognize special characters according to RFC 4514 and escape them in the right positions.
- Distinguish the raw value, RDN, DN, Java string, and LDIF syntax.
- Build DNs safely with `LdapNameBuilder` or `Rdn` instead of concatenating strings manually.
- Distinguish **DN escaping** (RFC 4514) from **LDAP filter escaping** (RFC 4515).
- Diagnose errors when a DN contains commas, plus signs, backslashes, Unicode characters, or leading/trailing spaces.

## 1. DNs Hold Structure, RDNs Hold Values

Consider an entry under the branch `ou=People,dc=example,dc=com`:

```text
cn=Lan Nguyen,ou=People,dc=example,dc=com
└── RDN     └─ RDNs of the parent entries ─┘
```

- `cn=Lan Nguyen` is the **Relative Distinguished Name (RDN)** of the entry.
- The first `=` separates the **attribute type** (`cn`) from the **value** (`Lan Nguyen`).
- Unescaped `,` characters separate the RDNs in a DN.
- An unescaped `+` can separate two attribute–value pairs **within the same RDN**.

If the display name is **`Doe, Jane`**, you cannot write the DN like this:

```text
cn=Doe, Jane,ou=People,dc=example,dc=com
```

LDAP may interpret the comma after `Doe` as the end of the RDN and start parsing ` Jane` as another RDN, making the DN invalid. The correct form is:

```text
cn=Doe\, Jane,ou=People,dc=example,dc=com
```

The `\` immediately before the comma signals that **this comma belongs to the `cn` value**. The commas that separate RDNs remain unchanged.

> **Core rule:** only escape special characters **inside an RDN value** when they need to be represented as data. Do not accidentally escape `=`, `,`, or `+` delimiters that are intentionally used to form the DN structure.

## 2. Characters Requiring Escaping Under RFC 4514

According to [RFC 4514, Section 2.4](https://www.rfc-editor.org/rfc/rfc4514.html#section-2.4), in the standard DN string representation, the following characters must be escaped when they appear in a **value** in their respective positions.

| Value contains | Rule | Raw value example | Escaped RDN part |
| --- | --- | --- | --- |
| Comma `,` | Escape | `Doe, Jane` | `cn=Doe\, Jane` |
| Plus sign `+` | Escape | `Ops+Dev` | `cn=Ops\+Dev` |
| Double quote `"` | Escape | `"Sales"` | `cn=\"Sales\"` |
| Semicolon `;` | Escape | `East;West` | `cn=East\;West` |
| Less-than `<` and greater-than `>` | Escape | `A<B>` | `cn=A\<B\>` |
| Equals sign `=` | Escape when inside a value | `Tier=1` | `cn=Tier\=1` |
| Backslash `\` | Escape itself | `C:\Data` | `cn=C:\\Data` |
| `#` at the **start of a value** | Escape | `#Archive` | `cn=\#Archive` |
| Space at the **start of a value** | Escape | ` Team` | `cn=\ Team` |
| Space at the **end of a value** | Escape | `Team ` | `cn=Team\ ` |
| NUL character (U+0000) | Escape as hex bytes | `A` + NUL + `B` | `cn=A\00B` |

**Not every space or `#` needs escaping.** For example, `cn=Sales Team` is valid because the space is in the **middle** of the value; `cn=Ref#12` is valid because `#` is not at the start of the value. The asterisk `*` is also **not a character required to be escaped in a DN**, even though it has special meaning in an *LDAP search filter*.

### 2.1. Escaping with a Backslash

The common approach is placing `\` before the character to escape:

```text
Raw value:      Smith, John
RDN:            cn=Smith\, John
Full DN:        cn=Smith\, John,ou=People,dc=example,dc=com
```

If the value contains a literal backslash, escape the backslash itself:

```text
Raw value:      C:\Data
RDN:            cn=C:\\Data
```

In the second example, `\\` in the **DN string** represents **one** backslash in the raw value.

### 2.2. Escaping with Hex Byte Pairs

RFC 4514 also allows `\HH`, where `HH` is two hexadecimal digits representing **one byte**. For instance:

```text
cn=Doe\, Jane       # escape comma by character
cn=Doe\2C Jane      # same value, escape byte 0x2C
```

Both forms represent the value `Doe, Jane`. The hex form is especially useful for control bytes; for example, NUL must be written `\00`.

For Unicode, a DN string can represent Unicode characters directly if properly encoded and transmitted. If you use hex form for non-ASCII characters, you must escape **each UTF-8 byte**, not treat a Unicode code point as a single byte:

```text
Value:           Müller
Normal DN:       cn=Müller,ou=People,dc=example,dc=com
UTF-8 hex form:  cn=M\C3\BCller,ou=People,dc=example,dc=com
```

The character `ü` is UTF-8 encoded as two bytes `C3 BC`, so it requires `\C3\BC`. Do not take the Unicode code point `U+00FC` and write `\00FC` in the DN: `\00` represents NUL, not `ü`.

### 2.3. Significant Leading and Trailing Spaces

Compare three values (quotes are only used to make whitespace positions visible):

| Actual value | Corresponding RDN |
| --- | --- |
| `"Team"` | `cn=Team` |
| `" Team"` — leading space | `cn=\20Team` |
| `"Team "` — trailing space | `cn=Team\20` |

Leading/trailing spaces can also be escaped by placing a **`\` directly before the space** (such as `cn=\ Team` or `cn=Team\ `). However, `\20` represents a space byte more clearly in documentation because editors can strip trailing whitespace at the end of a line.

Note: a space *between* two words like `cn=Sales Team` does not need escaping. When exact data preservation is required, do not blindly `trim()` input just to avoid escaping: stripping whitespace can turn the intended value into a different value.

### 2.4. Leading `#` and Multi-Valued RDNs

A `#` at the **start of a value** must be escaped; otherwise, it can be interpreted as the start of a hex representation (`BER-encoded value`) under DN syntax:

```text
cn=\#Finance,ou=Groups,dc=example,dc=com
```

A plus sign can be a **syntactic** character creating a *multi-valued RDN*:

```text
cn=Jane+uid=42,ou=People,dc=example,dc=com
```

Here the RDN has **two attribute–value pairs**, `cn=Jane` and `uid=42`. However, if the entire `Jane+uid=42` is the **value of `cn`**, both the plus sign and equals sign inside the value must be escaped:

```text
cn=Jane\+uid\=42,ou=People,dc=example,dc=com
```

The two DNs above have different meanings; escaping is not merely string formatting.

## 3. Distinguishing Raw Value, DN String, Java String, and LDIF

Confusion is easy because each environment adds **its own syntax layer**.

Suppose an entry has an actual `cn` value of `Doe, Jane`, under `ou=People`.

| Context | Representation | Reason |
| --- | --- | --- |
| Attribute value in LDAP | `Doe, Jane` | The data itself does not contain added escape characters |
| RDN as an LDAP string | `cn=Doe\, Jane` | Escape the comma belonging to the value |
| DN as an LDAP string | `cn=Doe\, Jane,ou=People,dc=example,dc=com` | Commas between RDNs are syntax |
| Java string literal holding the DN | `"cn=Doe\\, Jane,ou=People,dc=example,dc=com"` | Java needs `\\` to represent a single `\` |
| LDIF: `dn:` line | `dn: cn=Doe\, Jane,ou=People,dc=example,dc=com` | DN uses RFC 4514 syntax |
| LDIF: `cn:` value | `cn: Doe, Jane` | The actual attribute value is `Doe, Jane` |

Consistent LDIF example:

```ldif
dn: cn=Doe\, Jane,ou=People,dc=example,dc=com
objectClass: top
objectClass: organizationalRole
cn: Doe, Jane
```

The `\` on the `dn:` line is **not** part of the `cn` value stored in LDAP; it only serves the string DN syntax. In LDIF, values containing characters that are unsafe under LDIF rules (for example, many cases containing non-ASCII characters) must be represented using `::` and Base64 per RFC 2849. LDIF Base64 rules are **a separate layer** from DN escaping.

### 3.1. Java Adds Another Escaping Layer for `\`

To create a `String` in Java source code containing a `\` character, you must write `\\` in the *string literal*:

```java
String ldapDn = "cn=Doe\\, Jane,ou=People,dc=example,dc=com";
System.out.println(ldapDn);
// Prints: cn=Doe\, Jane,ou=People,dc=example,dc=com
```

If you write `"cn=Doe\, Jane"` in Java source code, the program **will not compile** because `\,` is not a valid Java escape sequence.

Conversely, if a DN is received from an API, environment variable, or configuration at runtime, **do not automatically double every `\`**. Whether you need `\\` is a matter of **programming language string literal syntax**, not a rule for modifying DNs at runtime.

## 4. Building DNs Safely in Spring LDAP

When a username, group name, or object identifier comes from a form or API, **do not concatenate that value directly into a DN string**:

```java
// Unsafe: input with commas, plus signs, equals signs, etc. alters DN syntax.
String dn = "cn=" + commonName + ",ou=People,dc=example,dc=com";
```

For example, `commonName = "Doe, Jane"` produces a broken DN because the comma in the name is treated as a delimiter. Instead, construct the DN from **attribute type / value** pairs so the library escapes them properly when serializing to a string.

### 4.1. Using `LdapNameBuilder`

`LdapNameBuilder` is Spring LDAP's utility for assembling DNs and handling escaping for **values**. Example:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

public final class DnFactory {
    public static Name personDn(String commonName) {
        return LdapNameBuilder.newInstance()
            .add("dc", "com")
            .add("dc", "example")
            .add("ou", "People")
            .add("cn", commonName)
            .build();
    }
}
```

With `commonName = "Doe, Jane"`, `personDn(commonName).toString()` returns the corresponding DN:

```text
cn=Doe\, Jane,ou=People,dc=example,dc=com
```

Because the API receives `"cn"` and `commonName` separately, the comma in the **value** is escaped when serializing the name. Contrast this with `.add("cn=Doe, Jane")`: when an API takes *an entire RDN string*, it parses that string according to RDN syntax and cannot guess which comma is unescaped data. Prefer overloads that accept **attribute type and value separately**.

**Important note on order:** The `.add(...)` calls in this example build the path from the root (`dc=com`) down to the child node (`cn=...`). The resulting DN string is displayed in reverse order, from the entry's RDN on the left to parent RDNs on the right.

### 4.2. Using `javax.naming.ldap.Rdn` at the JNDI Layer

Standard Java provides `Rdn` to represent a single RDN. You can pass the attribute name and the **raw value**:

```java
import javax.naming.ldap.Rdn;

String commonName = "Doe, Jane";
Rdn rdn = new Rdn("cn", commonName);
System.out.println(rdn.toString()); // cn=Doe\, Jane
```

If you need to manipulate a DN with multiple RDNs, `javax.naming.ldap.LdapName` provides an object model for LDAP names. Use the API instead of writing manual replacement functions like `value.replace(",", "\\,")`, because there are many other characters and edge cases to handle properly.

### 4.3. Note on Relative DNs When Configuring `ContextSource.base`

A Spring LDAP configuration commonly sets a base DN:

```java
contextSource.setBase("dc=example,dc=com");
```

When configured this way, `LdapTemplate` typically accepts **DNs relative to this base** for entry and search operations. For example, to look up a person with `cn = "Doe, Jane"` under `ou=People`, build only the relative part:

```java
import javax.naming.Name;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class PersonRepository {
    private final LdapTemplate ldapTemplate;

    public PersonRepository(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public String readCommonName(String commonName) {
        Name relativeDn = LdapNameBuilder.newInstance()
            .add("ou", "People")
            .add("cn", commonName)
            .build();

        return ldapTemplate.lookup(
            relativeDn,
            (AttributesMapper<String>) attrs ->
                (String) attrs.get("cn").get()
        );
    }
}
```

`relativeDn` here represents `cn=Doe\, Jane,ou=People`; `ContextSource` handles the `dc=example,dc=com` base in normal operations. If you also pass `dc=example,dc=com` into `relativeDn`, the application can append the base twice, resulting in the wrong DN and entry-not-found errors.

**Do not confuse two different actions:** building a DN used to *locate an entry* (which may be relative to the configured base) and storing a **DN-typed attribute value**, such as a group's `member`. A `member` value usually requires the **member's full DN** per the schema; Spring LDAP's base configuration does not automatically turn attribute values into full DNs.

### 4.4. Input That Looks Like DN Syntax Is Still a Value

Suppose a user enters the name:

```text
Ops,ou=Admins
```

With `.add("cn", input)`, the entire content above is treated as the **`cn` value**, and the comma and equals sign inside it are escaped:

```text
cn=Ops\,ou\=Admins,ou=People
```

User input **does not create an extra `ou=Admins` level**. Escaping preserves the name structure; read and write operations must still obey authentication, access permissions, and the LDAP server's schema.

## 5. DN Escaping Differs from LDAP Filter Escaping

These are two separate syntaxes with **different sets of special characters**. A value that is safe in a DN is **not automatically safe** when embedded in a filter.

| Context | Standard | Characters to watch | Example |
| --- | --- | --- | --- |
| DN/RDN string | RFC 4514 | `,`, `+`, `"`, `\`, `<`, `>`, `;`, `=`; leading `#`/space; trailing space; NUL | `cn=Doe\, Jane` |
| LDAP filter assertion value | RFC 4515 | `*`, `(`, `)`, `\`, NUL (and invalid UTF-8 bytes) | `(cn=A\2aB)` to match the literal value `A*B` |

For example, the comma in `Doe, Jane` **must be escaped in a DN**, yet it is ordinary data when used in a filter:

```text
DN:      cn=Doe\, Jane,ou=People,dc=example,dc=com
Filter:  (cn=Doe, Jane)
```

Conversely, the asterisk `*` in a filter is a wildcard:

```text
(cn=A*B)       # may match names starting with A and ending with B
(cn=A\2aB)     # matches a value containing a literal *: "A*B"
```

Do not use `\*` in place of `\2a` in RFC 4515 filter syntax. And do not use `\2a` as a universal "DN filter": escaping behavior depends on context.

### 5.1. Searching Through Spring LDAP: Use the Filter Builder

When searching for entries by a `cn` value entered by a user, let the query builder perform filter escaping:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

public List<String> findNames(LdapTemplate ldapTemplate, String input) {
    LdapQuery query = LdapQueryBuilder.query()
        .base("ou=People")
        .where("cn").is(input);

    return ldapTemplate.search(
        query,
        (AttributesMapper<String>) attrs ->
            (String) attrs.get("cn").get()
    );
}
```

This example assumes `ContextSource.base = dc=example,dc=com`. `.where("cn").is(input)` handles the **filter value** in the filter context. If `input = "A*B"` and you want to find a `cn` value that actually contains the `*` character, the query builder escapes that character as data.

When you need to access **a single entry whose DN is already known**, build a `Name` with `LdapNameBuilder` and use `lookup`. When you need to **search by condition**, use the filter builder and choose an appropriate base and scope. The two use cases require different escaping rules.

## 6. Error-Prone Edge Cases

### 6.1. Escaping an Entire DN as a Single Value

Wrong mental model:

```text
Value passed to API: cn=Doe, Jane,ou=People,dc=example,dc=com
```

If the goal is the **address of the entry**, parse an already-valid DN (or build each RDN from raw values). Do not pass an entire **complete DN string** into `.add("cn", value)`: that creates a **very long `cn` value** containing equals signs and commas, not a path to the target entry.

### 6.2. Double Escaping

If you already have a valid DN string `cn=Doe\, Jane,ou=People,...` and treat the entire `Doe\, Jane` as a **raw value** passed to a DN builder, the existing `\` gets escaped again. The result represents a different name containing a **literal backslash** in the value.

Recommended convention:

- Data from forms/APIs: keep in **raw value** form and pass to `add(attribute, value)`.
- A DN string received from a trusted source and already syntactically valid: use the appropriate DN/RDN parsing API.
- Never escape commas manually and then let the library escape them a second time.

### 6.3. Stripping Whitespace Automatically

Changing `" Jane"` to `"Jane"` with `trim()` alters the content. If leading/trailing spaces actually belong to the data, preserve them and escape (`cn=\ Jane` or `cn=Jane\ `). If business rules specify dropping whitespace, normalize according to an **intentional business rule** before building the DN.

### 6.4. Comparing DNs as Text Strings

The same value can be represented differently:

```text
cn=Doe\, Jane,ou=People,dc=example,dc=com
cn=Doe\2C Jane,ou=People,dc=example,dc=com
```

Character-by-character comparison reports them as different even though both strings can represent the same name. RFC 4514 does not mandate a single *canonical* DN string form. Prefer the `Name`/`LdapName` model to parse names; when deciding whether two names refer to the same entry, still respect name/schema matching rules and LDAP server behavior.

### 6.5. Confusing Escaping with Connection Security and Authorization

Escaping prevents an input value from being misinterpreted as broken DN/filter syntax. It does **not** authenticate users, grant permissions to modify entries, encrypt the transport, or validate schema. A real Spring LDAP application still requires a least-privilege bind account, TLS connections (LDAPS or StartTLS with certificate verification), input validation, and contextual LDAP error handling.

## 7. Checklist When Handling DNs with Special Characters

| Symptom | Likely cause | Resolution |
| --- | --- | --- |
| DN throws syntax error when a name has a comma | Unescaped `,` inside the value | Use `LdapNameBuilder.add("cn", rawValue)` |
| Name `Ops+Dev` is treated as a multi-valued RDN | Unescaped `+` | Use `\+` inside the value |
| Name starting with `#` fails to parse | Unescaped leading `#` | Use `\#` or a DN builder |
| `\` in data disappears or is misinterpreted | Unescaped `\` in DN or Java literal confusion | Distinguish `\\` in a DN from `\\\\` in Java source code |
| Leading/trailing spaces disappear | Data was `trim()`med or not escaped | Check raw value and `\20` representation |
| Search for `A*B` returns too many results | `*` was interpreted as a filter wildcard | Use the filter builder or escape `\2a` in the filter |
| `No Such Object` even though the DN looks right | Wrong RDN construction, double escaping, or duplicated `ContextSource.base` | Log the constructed DN, inspect each RDN, and verify against base |
| Same entry but two DN strings look different | Different escape forms or representation | Parse with LDAP name APIs; consider server matching rules |

**Debugging tip:** log the **constructed** DN (when permitted by sensitive-data policies), the `ContextSource.base` value, and the search base/scope. Do not log bind passwords or unnecessary personal values.

## 8. Practice and Self-Check

Assume the `ContextSource` base DN is `dc=example,dc=com` and the entry resides under `ou=People`.

**Exercise 1.** Write the full DN for an entry whose raw `cn` is `Nguyen, An`.

**Exercise 2.** Write the corresponding RDN for a raw `cn` value of `#2026`, and then for the raw value ` Sales ` (one leading space and one trailing space).

**Exercise 3.** Do the two strings `cn=Ops+uid=42,...` and `cn=Ops\+uid\=42,...` mean the same thing? Why?

**Exercise 4.** You receive the input `A*B`. Write the corresponding expression to search for the **exact** `cn` value via an LDAP filter. Is escaping `*` required if this input is used as the `cn` RDN?

**Exercise 5.** In Java, choose the right way to build a DN when `commonName` comes from a user:

```java
// A
String dnA = "cn=" + commonName + ",ou=People";

// B
Name dnB = LdapNameBuilder.newInstance()
    .add("ou", "People")
    .add("cn", commonName)
    .build();
```

### Suggested Answers

1. `cn=Nguyen\, An,ou=People,dc=example,dc=com`.
2. `cn=\#2026`; and `cn=\ Sales\ ` (or hex form `cn=\20Sales\20`).
3. **No.** The first string uses `+` to join two attribute–value pairs of one RDN; the second string has the entire `Ops+uid=42` as the value of `cn` alone.
4. The right filter is `(cn=A\2aB)`. In a **DN**, `cn=A*B` is valid under RFC 4514 because `*` does not require escaping.
5. **B**: use an API that accepts the attribute type and value separately so escaping is handled properly. Here the result is a DN **relative** to `dc=example,dc=com` when used through a `ContextSource` configured with that base.

## 9. Takeaways

- **RFC 4514** specifies **DN/RDN** representation: `,`, `+`, `=`, and other syntax characters must be escaped if they appear in a value; leading `#` and leading/trailing spaces are position-dependent cases.
- **RFC 4515** specifies **LDAP filters**: `*`, `(`, `)`, `\`, and NUL require appropriate escaping when used as data characters.
- Use **`LdapNameBuilder` or `Rdn` to build names**, and the **query builder to build filters**; do not concatenate raw input into strings.
- Relative DNs must match **`ContextSource.base`** when accessing the directory via Spring LDAP; proper escaping alone is not enough if the base or permissions are wrong.

### References

- [RFC 4514 — LDAP: String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html): DN/RDN rules and escaping.
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html): entry, DN, and DIT model.
- [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html): special characters in filters.
- [RFC 2849 — LDAP Data Interchange Format (LDIF)](https://www.rfc-editor.org/rfc/rfc2849.html): representing attributes and DNs in LDIF.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): ContextSource configuration, searching, and LDAP operations.
- [Spring LDAP Javadoc — LdapNameBuilder](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/support/LdapNameBuilder.html): building DNs in Java.
