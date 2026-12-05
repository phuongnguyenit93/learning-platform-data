# Distinguishing RDN-Separating Commas from Commas Inside Values

In LDAP, a comma (",") can carry **two completely different meanings**: separating two components of a Distinguished Name (DN), or being an actual character inside a naming attribute's value. Distinguishing these two cases accurately is essential for Spring LDAP to locate the right entry, build DNs safely, and avoid errors when data contains personal, group, or organization names with commas.

This lesson belongs to the **DN and Name** chapter of **SPRING_LDAP**. The examples use a hypothetical directory rooted at `dc=example,dc=org`, illustrated with standard DN syntax, LDIF, Java JNDI, and Spring LDAP's `LdapNameBuilder`/`LdapTemplate`.

After studying this lesson, you will be able to:

- Recognize which commas are **RDN delimiters** and which commas belong to an **RDN value**.
- Read DNs containing special characters accurately, including RDNs with multiple attribute–value pairs.
- Parse and build DNs using library APIs rather than manual string splitting or concatenation.
- Distinguish **DN** escaping syntax from **LDAP search filter** escaping syntax.

## 1. Why Can One Comma Break an Entire DN?

Consider a user entry's DN:

```text
cn=Nguyen\, Lan,ou=people,dc=example,dc=org
```

There are **four RDNs**, ordered as displayed from the entry toward the root:

```text
cn=Nguyen\, Lan   ,   ou=people   ,   dc=example   ,   dc=org
└──── RDN 1 ────┘     └─ RDN 2 ─┘     └─ RDN 3 ─┘     └ RDN 4 ┘
```

- The comma in `Nguyen\, Lan` is **escaped** with a backslash (`\`), so it is **part of the `cn` value**: `Nguyen, Lan`.
- The remaining three commas are **unescaped**, so they **separate the four RDNs** of the DN.

If you omit the `\`:

```text
cn=Nguyen, Lan,ou=people,dc=example,dc=org
```

the comma after `Nguyen` becomes a delimiter. The `Lan` part is then treated as an independent RDN lacking `attributeType=...`, making the DN syntactically invalid under the standard rules. It is no longer the DN of an entry with `cn` equal to `Nguyen, Lan`.

**Core principle:** a comma acts as an RDN separator when it stands in a separator position **under DN syntax**; a comma belonging to a value must be **escaped**. You cannot determine this accurately simply by counting comma characters in a string.

## 2. How Do DN, RDN, and Attribute Values Relate?

A **DN (Distinguished Name)** identifies the position of an entry in the LDAP tree. In the DN string representation defined by [RFC 4514](https://www.rfc-editor.org/rfc/rfc4514), RDNs are written in order from **the entry toward the root**.

An **RDN (Relative Distinguished Name)** names an entry among entries sharing the same parent. For a single-valued RDN, the usual syntax is `attributeType=value`; for example, `cn=Nguyen\, Lan`.

An **Attribute value** is the actual data, such as the name `Nguyen, Lan`. Escaping belongs only to **the string representation of the name**; when LDAP returns the `cn` value, the value is still `Nguyen, Lan`, with no `\`.

| Item | Example | Interpretation |
| --- | --- | --- |
| `cn` value | `Nguyen, Lan` | Data containing a comma. |
| RDN | `cn=Nguyen\, Lan` | The comma is inside the `cn` value. |
| Full DN | `cn=Nguyen\, Lan,ou=people,dc=example,dc=org` | The first RDN is `cn=Nguyen\, Lan`; subsequent RDNs identify ancestor branches. |
| Parent DN | `ou=people,dc=example,dc=org` | Drop the entire first RDN. |

Corresponding tree structure:

```text
dc=example,dc=org
└── ou=people
    └── cn=Nguyen, Lan   ← Value displayed to readers
```

In the tree, the display name has a normal comma. Only when converting that name into a **DN string** must the comma inside the value be escaped.

## 3. Comma Escaping Rules in DNs

RFC 4514 allows two ways to represent a comma inside an RDN value:

| DN string | Decoded `cn` value | Meaning |
| --- | --- | --- |
| `cn=Nguyen\, Lan,ou=people` | `Nguyen, Lan` | `\,` represents a comma belonging to the value. |
| `cn=Nguyen\2C Lan,ou=people` | `Nguyen, Lan` | `\2C` represents the octet with hex code `2C`, corresponding to an ASCII comma. |
| `cn=Nguyen,ou=people` | `Nguyen` | The comma separates two RDNs. |
| `cn=Nguyen, Lan,ou=people` | Invalid per RFC 4514 parsing | `Lan` is interpreted as a separate RDN without an `=` sign. |

Both `\,` and `\2C` represent a comma in the **value**, even though the input character sequences differ. In practice, `\,` is usually easier to read when typed manually. The `\HH` syntax uses two hex digits to describe **one octet**, so multi-byte Unicode characters can require multiple `\HH` pairs if encoded entirely in hex.

### Backslashes Can Also Be Data

Seeing a `\` before a comma is not enough to conclude that the comma is escaped. The `\` itself can be escaped as `\\`.

```text
cn=Lab\,Ops,ou=teams,dc=example,dc=org
cn=Lab\\,ou=teams,dc=example,dc=org
```

On the first line, the `cn` value is `Lab,Ops`, containing an internal comma. On the second line, the `cn` value is `Lab\` (ending with a single backslash), and the comma after `\\` **separates the RDNs**. Therefore, naive expressions like `split(",")` or a rule saying "a comma right after a backslash always belongs to the value" are error-prone.

### Other Special Characters to Watch

A comma is not the only character that requires escaping when building a DN string. Under RFC 4514, characters such as the plus sign (`+`), double quote (`"`), backslash (`\`), semicolon (`;`), less-than/greater-than (`<`/`>`), equals sign (`=`), and NUL have escaping rules. Whitespace **at the start or end** of a value, and a `#` **at the start** of a value, must also be represented properly.

Examples:

```text
cn=Team\+Platform,ou=groups,dc=example,dc=org
cn=\ Lan,ou=people,dc=example,dc=org
cn=Lan\ ,ou=people,dc=example,dc=org
cn=\#support,ou=groups,dc=example,dc=org
```

Respectively, `cn` receives the values `Team+Platform`, ` Lan` (with a leading space), `Lan ` (with a trailing space), and `#support`. Rather than memorizing and manually replacing every case, the application should rely on a DN builder to perform escaping.

## 4. Do Not Confuse Commas with Plus Signs in Multi-Valued RDNs

An RDN can consist of **multiple** attribute–value pairs (Attribute Value Assertion, AVA). In a DN string, `+` joins AVAs belonging to **the same RDN**; an unescaped comma separates **two different RDNs**.

```text
cn=Nguyen\, Lan+uid=nlan,ou=people,dc=example,dc=org
└───────── one RDN ─────────┘└─ RDN ─┘└─ RDN ───┘└ RDN ┘
```

The first RDN consists of two AVAs:

- `cn=Nguyen\, Lan` → `cn` has value `Nguyen, Lan`.
- `uid=nlan` → `uid` has value `nlan`.

The `+` between the two AVAs is a **syntax operator**; the comma after `Lan` is **data**; the comma after `nlan` is an **RDN delimiter**. If a `cn` value genuinely contains a plus sign, it must be represented as `cn=Team\+Platform`.

Multi-valued RDNs are less common than single-AVA RDNs, yet they illustrate why you should use a standard DN parser: the parser distinguishes the DN, RDN, and AVA levels.

## 5. Comparing LDIF Representation with Attribute Values

Given a user entry whose name contains a comma:

```ldif
dn: cn=Nguyen\, Lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
cn: Nguyen, Lan
sn: Nguyen
```

The two lines intentionally look different:

- `dn: cn=Nguyen\, Lan,...` holds a **DN string**; the comma in `cn` must be escaped so it is not treated as an RDN delimiter.
- `cn: Nguyen, Lan` is an **attribute value in LDIF**; the comma is not an RDN delimiter here, so `\,` is not needed.

If you mistakenly write `cn: Nguyen\, Lan`, an LDIF importer may interpret that as a **value containing the backslash character itself** rather than `Nguyen, Lan`. Do not apply DN string escaping rules directly to all attribute lines.

The example assumes `ou=people,dc=example,dc=org` and ancestor entries already exist. The LDAP server will still enforce schema, access permissions, and naming rules when adding entries.

## 6. Parsing DNs Properly with Java JNDI

Java provides `javax.naming.ldap.LdapName` and `javax.naming.ldap.Rdn` to handle DNs. They identify syntactic delimiters rather than splitting strings manually.

```java
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

public class DnCommaExample {
    public static void main(String[] args) throws Exception {
        String dnText =
            "cn=Nguyen\\, Lan,ou=people,dc=example,dc=org";

        LdapName dn = new LdapName(dnText);

        // JNDI indexes RDNs from the root toward the entry.
        Rdn entryRdn = dn.getRdn(dn.size() - 1);

        System.out.println(dn.size());          // 4
        System.out.println(entryRdn.getType()); // cn
        System.out.println(entryRdn.getValue());// Nguyen, Lan
    }
}
```

Distinguish **three representation layers**:

| Layer | Content |
| --- | --- |
| Data value | `Nguyen, Lan` |
| DN string per RFC 4514 | `cn=Nguyen\, Lan,ou=people,dc=example,dc=org` |
| Java string literal holding the DN string | `"cn=Nguyen\\, Lan,ou=people,dc=example,dc=org"` |

In **Java source code**, `\` is also the start of a Java escape sequence, so you must write `\\` to produce **a single actual `\`** in the DN string at runtime. The Java snippet above therefore has two consecutive backslashes before the comma in source code.

Trying to parse a malformed input string:

```java
// DN string without escaping the comma inside the value.
String broken = "cn=Nguyen, Lan,ou=people,dc=example,dc=org";

// The "Lan" part is not in attribute=value form.
// Under standard syntax, it cannot be parsed into the intended DN.
LdapName parsed = new LdapName(broken);
```

When receiving data from other systems, handle `InvalidNameException` to detect invalid DNs. Do not try to fix it by replacing every comma with `\,`, because doing so also escapes the commas that **actually separate RDNs**.

## 7. Building DNs Safely with Spring LDAP

When a person or group name comes from a form or API, pass the **raw value** to a DN builder. Spring LDAP provides `LdapNameBuilder` to construct a syntactically valid `Name` object.

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

String commonName = "Nguyen, Lan";  // Actual, unescaped value

// Name relative to ContextSource base dc=example,dc=org.
Name relativeDn = LdapNameBuilder.newInstance()
    .add("ou", "people")
    .add("cn", commonName)
    .build();

System.out.println(relativeDn);
// cn=Nguyen\, Lan,ou=people
```

When `ContextSource` is configured with base `dc=example,dc=org`, the relative name `cn=Nguyen\, Lan,ou=people` corresponds to the full DN `cn=Nguyen\, Lan,ou=people,dc=example,dc=org`.

Example accessing an entry with `LdapTemplate` (assuming `ldapTemplate` is injected and validly connected):

```java
import javax.naming.Name;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

String commonName = "Nguyen, Lan";

Name relativeDn = LdapNameBuilder.newInstance()
    .add("ou", "people")
    .add("cn", commonName)
    .build();

String cn = ldapTemplate.lookup(
    relativeDn,
    (AttributesMapper<String>) attributes ->
        (String) attributes.get("cn").get()
);

System.out.println(cn); // Nguyen, Lan
```

Here `lookup` accepts a **DN**, not the `cn` value by itself. Spring LDAP resolves relative DNs against `ContextSource`. If a base is already configured, passing the base suffix again inside the relative name can produce the wrong address.

If the input is `"Lan,ou=admins"`, naive string concatenation like `"cn=" + input + ",ou=people"` can alter the number of RDNs and the meaning of the DN. With a DN builder, all of the data remains **one `cn` value**:

```text
Input value:    Lan,ou=admins
Built RDN:      cn=Lan\,ou\=admins
Relative DN:    cn=Lan\,ou\=admins,ou=people
```

Characters carrying syntactic meaning inside the value are escaped, so they do not become extra directory levels or AVAs. This is one layer of protection when constructing names; the application still needs to enforce access permissions and the LDAP branch scope the account is allowed to operate on.

## 8. Commas in DNs Are Not Like Commas in Search Filters

When the **DN is already known**, `LdapTemplate.lookup` locates a specific entry. When you only know the name `Nguyen, Lan` and do not yet know the DN, you usually need to **search by attribute**.

Example with `LdapQueryBuilder`:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

String commonName = "Nguyen, Lan";

LdapQuery query = LdapQueryBuilder.query()
    .base("ou=people")
    .where("cn").is(commonName);

List<String> matchingNames = ldapTemplate.search(
    query,
    (AttributesMapper<String>) attrs ->
        (String) attrs.get("cn").get()
);
```

LDAP filter strings use a different syntax from DNs. In a **filter**, the comma in the `cn` value is not an RDN delimiter, so a simple filter can look like:

```text
(cn=Nguyen, Lan)
```

This does **not** mean every character goes unescaped into a filter: under RFC 4515, characters like `*`, `(`, `)`, `\`, and NUL have their own escaping rules. Use `LdapQueryBuilder` to build **filters** and `LdapNameBuilder` to build **DNs**; do not reuse a single escaping function for both syntaxes.

| Situation | Appropriate representation |
| --- | --- |
| Name `Nguyen, Lan` placed in a DN | `cn=Nguyen\, Lan,ou=people,...` |
| Name `Nguyen, Lan` as an LDIF value | `cn: Nguyen, Lan` |
| Searching by attribute `cn` | Filter `(cn=Nguyen, Lan)` or the equivalent query builder. |
| User-supplied input | Pass value `Nguyen, Lan` to the builder API and let the API escape it properly. |

## 9. How to Read and Debug DNs Containing Commas

When encountering `InvalidNameException`, `NameNotFoundException`, or `lookup` returning an unexpected entry, inspect each layer:

1. **Raw value:** did the user or data source supply `Nguyen, Lan` or intentionally pass an already-escaped string `Nguyen\, Lan`? If the API expects a **raw value**, do not pre-escape it again.
2. **Constructed DN:** print or log the DN **after building it**, in an environment permitted to log it; confirm that commas inside values are escaped and commas between RDNs are unescaped.
3. **RDN count and contents:** use `LdapName`/`Rdn` to check whether the parser recognizes each component properly. Do not use `String.split(",")`.
4. **Spring's Base DN:** verify whether the API uses relative or full names; avoid appending `dc=example,dc=org` twice.
5. **Check existence and permissions:** a syntactically valid DN can still not exist or not be accessible.

Some specific pitfalls:

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `"cn=" + name + ",ou=people"` when `name` contains a comma | Data can break or alter the DN structure. | Use `LdapNameBuilder.add("cn", name)`. |
| `dn.split(",")` | Splits on commas inside values too. | Parse with `LdapName`. |
| Replacing all `,` with `\,` | Destroys delimiters between RDNs. | Escape each **value** before building the name. |
| Passing `"Nguyen\, Lan"` as a raw value into a builder | Risks escaping `\` again, producing a different value. | Pass `"Nguyen, Lan"`. |
| Using DN escaping for an LDAP filter | The two syntaxes differ, so results can be wrong. | Use `LdapQueryBuilder` for filters. |

## 10. Practice Exercises

**Exercise 1.** Consider the DN:

```text
cn=Sales\, APAC,ou=teams,dc=example,dc=org
```

Question: How many RDNs does the DN have? What is the actual value of `cn`?

**Answer:** There are **4 RDNs**. The first RDN is `cn=Sales\, APAC`, and the `cn` value is `Sales, APAC`. The comma after `APAC` is what separates the next RDN.

**Exercise 2.** An application wants to set `cn` to `Platform, Security`, under `ou=groups,dc=example,dc=org`. Write the correct DN and explain why the unescaped string is wrong.

**Answer:**

```text
cn=Platform\, Security,ou=groups,dc=example,dc=org
```

You must escape the comma between `Platform` and `Security` because it is inside **a single `cn` value**. If you write `cn=Platform, Security,ou=groups,...`, `Security` is parsed as an invalid standalone RDN.

**Exercise 3.** Determine the `cn` value in these two RDNs:

```text
A. cn=Lab\,Ops
B. cn=Lab\\
```

**Answer:** A has `cn` equal to `Lab,Ops`; B has `cn` equal to `Lab\`. Two consecutive backslashes in a **DN string** represent one backslash character in the data, whereas `\,` represents one comma in the data.

**Exercise 4.** With Spring LDAP's base set to `dc=example,dc=org`, a user enters the name `Ha, Noi`. State the value to pass to `LdapNameBuilder.add("cn", ...)` and the resulting relative DN when placing the entry under `ou=people`.

**Answer:** Pass the **raw value** `"Ha, Noi"`. The resulting relative name is `cn=Ha\, Noi,ou=people`; do not manually insert `\` into the value before calling the builder.

## 11. Takeaways

In DN syntax, **unescaped commas separate two RDNs**; **escaped commas (`\,` or `\2C`) belong to an RDN's value**. The `+` sign also has its own role of separating AVAs within the same multi-valued RDN. Always distinguish attribute values, DN strings, and Java string literals: they follow different representation rules even when referring to the same name. When working with Spring LDAP, use `LdapNameBuilder` to construct DNs, `LdapName` to parse DNs, and `LdapQueryBuilder` to construct filters; that way names containing commas are handled accurately and safely.
