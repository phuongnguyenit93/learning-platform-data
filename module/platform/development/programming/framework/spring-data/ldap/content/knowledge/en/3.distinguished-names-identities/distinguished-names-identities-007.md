# Special Characters, Unicode, and DN Escaping Rules

## Learning Objectives

After this lesson, you will be able to:

1. Explain why a **Distinguished Name (DN)** has its own syntax, and why a character inside an **RDN value** can be misinterpreted as a structural delimiter.
2. Identify characters that must be escaped under **RFC 4514**: commas, plus signs, backslashes, other special characters, leading/trailing spaces, leading `#`, and the NUL byte.
3. Distinguish direct Unicode representation via **UTF-8** from octet-by-octet `\HH` escaping; understand why Unicode characters must not be arbitrarily escaped by code point.
4. Use `javax.naming.ldap.LdapName`, `Rdn`, and Spring LDAP `LdapNameBuilder` to construct DNs from user data instead of string concatenation.
5. Understand component ordering in JNDI, single-valued/multi-valued RDNs, full/relative DNs, and the limitations of plain string comparison.
6. Distinguish **DN escaping** (RFC 4514), **LDAP filter escaping** (RFC 4515), **Java string escaping**, **YAML quoting**, and **LDIF encoding** (RFC 2849).
7. Write JUnit tests for usernames containing commas, plus signs, spaces, backslashes, and Unicode; verify lookups against a test directory.

This lesson belongs to the **Distinguished Names and Identities** chapter of the `SPRING_DATA_LDAP` module. When Spring Data LDAP maps hierarchical LDAP entries to Java objects via repositories and `LdapTemplate`, building DNs accurately prevents targeting the wrong entry during CRUD, rename/move, or bind operations; at the same time, you must respect `objectClass`, schemas, safe query filters, TLS, access permissions, and directory testing.

## 1. A DN Is a Structure, Not an Arbitrary String

LDAP organizes entries in a **Directory Information Tree (DIT)**. Each entry's name is a **DN**, consisting of multiple **Relative Distinguished Names (RDNs)** joined by commas in the standard text representation.

Example:

```text
uid=an.nguyen,ou=people,dc=example,dc=org
```

Breakdown:

| Component | Role |
| --- | --- |
| `uid=an.nguyen` | Most specific RDN, naming the user entry |
| `ou=people` | RDN of the parent branch |
| `dc=example` | RDN of a domain component |
| `dc=org` | RDN closest to the root in the example |
| Entire string | DN identifying the entry's current location |

Between RDNs, the comma `,` carries **structural meaning**. Within an RDN, the equals sign `=` separates the **attribute type** from the **attribute value**.

Therefore, these are two different concepts:

```text
DN with 4 RDNs:
uid=an.nguyen,ou=people,dc=example,dc=org

RDN value containing a comma:
cn=Nguyễn\, An,ou=people,dc=example,dc=org
          ^^
          Comma inside the value, not splitting into another RDN
```

In the second line, the `\` before `,` indicates that the comma is **data within `cn`**, not a boundary between two RDNs.

> **Rule:** Distinguish the **DN representation syntax** from the **actual attribute value**. Once a DN is parsed into structure, the library can return the value `Nguyễn, An` without backslash escapes.

### 1.1. An RDN Can Contain Multiple Type/Value Pairs

A typical RDN has one pair:

```text
uid=an.nguyen
```

However, an RDN can be multi-valued (*multi-valued RDN*):

```text
cn=Nguyễn\, An+uid=an.nguyen
```

The unescaped `+` in the example separates **two attribute-value assertions of the same RDN**. It does **not** create a new RDN.

Conversely, if the plus sign is data inside `cn`:

```text
cn=R\+D,ou=teams,dc=example,dc=org
```

then the value is `R+D`, not a multi-valued RDN. This is why you must use a parser/builder instead of manually counting or splitting DN strings on commas or plus signs.

## 2. RFC 4514 Escaping Rules

**RFC 4514 — LDAP: String Representation of Distinguished Names** specifies how to convert between structured DNs and text string form.

Under RFC 4514 DN syntax, certain characters inside an **RDN value** must be escaped so they are not interpreted as structural delimiters or special tokens.

### 2.1. Special Characters That Must Be Escaped in RDN Values

| Character in Value | Illustrative Representation | Why Escaping Is Needed |
| --- | --- | --- |
| Comma `,` | `cn=Nguyễn\, An` | `,` is the RDN separator |
| Plus sign `+` | `cn=R\+D` | `+` separates assertions within the same RDN |
| Double quote `"` | `cn=An\"QA` | Plays a special role in DN syntax |
| Backslash `\` | `cn=C:\\Logs` | `\` introduces an escape sequence |
| Semicolon `;` | `cn=Sales\;APAC` | In the set of characters requiring escaping |
| Less-than `<` | `cn=A\<B` | In the set of characters requiring escaping |
| Greater-than `>` | `cn=A\>B` | In the set of characters requiring escaping |
| Equals `=` inside value | `cn=key\=value` | `=` separates type and value |
| **Leading** space in value | `cn=\ An` | Must be represented as data, not syntactic whitespace |
| **Trailing** space in value | `cn=An\ ` | Must be preserved as part of the value |
| **Leading** `#` in value | `cn=\#team` | A leading `#` has special meaning |
| NUL byte | `cn=A\00B` | Octet `00` must be hex-escaped |

The table above applies to the **value** of an RDN. The `=` between type and value and the `,` between RDNs are **valid syntax** and must not be escaped when you intend them to act as separators.

### 2.2. Position-Dependent Rules: Spaces and `#`

Not every space or `#` in every position must be escaped.

```text
cn=An Nguyen,ou=people,dc=example,dc=org
   ^^
   Space in the middle of the value: can be written directly

cn=\ An,ou=people,dc=example,dc=org
   ^^
   Leading space in the value: must be escaped

cn=An\ ,ou=people,dc=example,dc=org
     ^^
     Trailing space in the value: must be escaped

cn=\#ops,ou=teams,dc=example,dc=org
   ^^
   Leading # in the value: must be escaped

cn=team#1,ou=teams,dc=example,dc=org
       ^
       # not at start of value: escaping not required for position
```

Be especially careful with UI input: **`" An"` and `"An"` are two different input strings**. Calling `trim()` automatically can alter data before DN creation. If business rules require stripping leading/trailing whitespace, define and run that normalization step **before building the RDN**, rather than treating it as an effect of escaping.

### 2.3. Two Escaping Forms Supported by RFC 4514

A special character can be escaped with a backslash immediately preceding the character, for example:

```text
cn=Nguyễn\, An
```

Alternatively, a **UTF-8 octet** can be represented using a backslash followed by **two hex digits**:

```text
cn=An\2CQA
```

Here `2C` is the hex byte of comma `,` in UTF-8/ASCII. Both `cn=An\,QA` and `cn=An\2CQA` represent the value **`An,QA`** under DN rules.

**Do not interpret `\2C` as an RDN-separating comma.** It is an escaped byte inside the attribute value.

The hex digits in an escape represent an **octet**, not a Unicode code point in general.

### 2.4. Backslashes Have an Extra Layer of Meaning in Java Source Code

Distinguish the **actual DN text** from a **string literal in Java source**:

```text
DN text sent to the LDAP parser:
cn=Nguyễn\, An,ou=people,dc=example,dc=org
```

```java
// Java source: use \\ to produce one actual backslash character.
String dnText =
    "cn=Nguyễn\\, An,ou=people,dc=example,dc=org";
```

If you write `"\,"` directly in Java source, the compiler throws an **illegal escape character** error because Java does not support `\,` as a Java language escape.

These are **two separate encoding layers**:

1. `\\` in a Java string literal creates **one backslash character** in the `String` object.
2. `\,` in the DN text uses that **single backslash character** to escape the comma per RFC 4514.

The number of backslashes you see in *source code*, *debuggers*, *JSON responses*, and *LDIF* may differ because each layer has its own escaping syntax.

## 3. Unicode and DNs: UTF-8, Vietnamese Characters, and Combining Characters

LDAP DNs are not restricted to ASCII. RDN values can contain accented letters and many other Unicode characters, for example:

```text
cn=Nguyễn Ánh,ou=people,dc=example,dc=org
cn=Đặng Minh,ou=people,dc=example,dc=org
cn=Chloé Martin,ou=people,dc=example,dc=org
```

In Unicode DN representation, valid characters outside the special set **do not have to be escaped** merely because they are non-ASCII. When transmitted over the LDAP protocol, characters are encoded in **UTF-8** according to protocol syntax and rules.

**Two different things:**

- Writing the character `é` directly in DN text.
- Writing the **UTF-8 bytes** that make up `é` as hex escapes.

### 3.1. Direct Unicode Character vs. Hex Octet Example

The letter `é` has Unicode code point `U+00E9` and a **two-byte** UTF-8 encoding:

```text
Character:  é
Code point: U+00E9
UTF-8:      C3 A9 (hex)

Unicode DN text:
cn=José,ou=people,dc=example,dc=org

DN text with UTF-8 octet escapes:
cn=Jos\C3\A9,ou=people,dc=example,dc=org
```

Under RFC 4514, the octets `\C3\A9` decode to the UTF-8 byte sequence for `é`. **Never use `\E9` by guessing directly from code point U+00E9**, because `E9` alone is **not a valid UTF-8 sequence for this character**.

For many other Unicode characters, each character can occupy 2, 3, or 4 UTF-8 bytes. When escaping at the octet level, escape **each byte of UTF-8**, rather than converting the numeric code point directly to `\HH`.

### 3.2. Example of a Vietnamese User with a Comma

Suppose the `cn` attribute value is:

```text
Nguyễn, An
```

The DN text can be written:

```text
cn=Nguyễn\, An,ou=people,dc=example,dc=org
```

Here:

- **`Nguyễn`** stays in Unicode.
- The comma **inside `cn`** is escaped with `\,`.
- The commas **between RDNs** remain normal delimiters.

Do not escape spaces or every Unicode byte just because accented characters appear. Simply follow the rules, or let a DN builder API handle everything.

### 3.3. Combining Unicode Characters and Normalization

Visually identical characters can have multiple Unicode representations. For example, the letter `é`:

```text
NFC (composed):
é = U+00E9

Decomposed:
e + combining acute accent = U+0065 U+0301
```

In Java:

```java
import java.text.Normalizer;

String composed = "José";
String decomposed = "Jose\u0301";

System.out.println(composed.equals(decomposed));  // false

String nfc =
    Normalizer.normalize(decomposed, Normalizer.Form.NFC);

System.out.println(composed.equals(nfc));         // true
```

**Do not equate Java `String.equals(...)` with LDAP DN equality.** Value matching in a directory depends on LDAP attribute syntax, matching rules, normalization, and server implementation. Certain Unicode forms may be treated as equivalent by matching rules, yet there is **no universal application rule** saying "any visually similar strings refer to the same entry."

Design guidelines:

1. For **DNs returned by the LDAP server**, preserve and use their exact values; do not alter Unicode by guesswork.
2. For **new names created by the application**, if a Unicode normalization policy (such as NFC) exists, apply it consistently **before** constructing the RDN and before checking uniqueness.
3. For **login IDs**, do not automatically apply NFC/NFKC, case folding, or diacritic stripping unless the directory and application agree on that authentication rule.
4. Avoid relying on display-string comparisons to conclude two DNs refer to the same entry; when durable identity is needed, use an ID genuinely guaranteed by the directory.

### 3.4. Unicode Can Be Syntactically Valid Yet Business-Invalid

A parseable DN may contain:

- Special spaces or **non-breaking spaces**.
- Control characters or invisible characters.
- Visually similar Latin-like characters (*confusable characters*).
- Combining Unicode marks producing unreadable strings.
- Emojis or characters outside the organization's permitted naming set.

These are **not automatically LDAP injection**. However, they can cause confusion, display-name spoofing, policy collisions, or integration failures. **Escaping only protects DN structure**; permitted character sets, length limits, Unicode normalization, and entry creation permissions are separate responsibilities.

## 4. Parsing DNs with javax.naming.ldap.LdapName

The JDK provides the `javax.naming.Name` interface, the `javax.naming.ldap.LdapName` implementation, and the `javax.naming.ldap.Rdn` class.

Example reading a DN containing an escaped comma:

```java
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

public final class LdapNameReader {

    public static void main(String[] args) throws Exception {
        LdapName dn = new LdapName(
            "cn=Nguyễn\\, An,ou=people,dc=example,dc=org"
        );

        System.out.println(dn.size()); // 4

        Rdn leaf = dn.getRdn(dn.size() - 1);

        System.out.println(leaf.getType());  // cn
        System.out.println(leaf.getValue()); // Nguyễn, An
    }
}
```

The parser interprets `\,` as **a comma inside the value**, so the most specific RDN has value `Nguyễn, An`.

### 4.1. JNDI Order Is Opposite to Text Display Order

DNs are normally written from the **most specific entry on the left** to the root side on the right:

```text
cn=Nguyễn\, An,ou=people,dc=example,dc=org
^ leaf                                 ^ root-side
```

However, `LdapName.get(0)` returns the **component closest to the root**:

```java
LdapName dn = new LdapName(
    "cn=Nguyễn\\, An,ou=people,dc=example,dc=org"
);

System.out.println(dn.get(0)); // dc=org
System.out.println(dn.get(1)); // dc=example
System.out.println(dn.get(2)); // ou=people

// Most specific component is at index n - 1.
System.out.println(dn.get(3)); // cn=Nguyễn\, An
```

**Do not use `dn.get(0)` to retrieve the user's RDN.** Use `dn.getRdn(dn.size() - 1)` or `dn.get(dn.size() - 1)` when you need the leaf RDN.

### 4.2. Valid Syntax Parsing in LdapName Does Not Prove the Entry Exists

`new LdapName(text)` only verifies that the name can be interpreted according to JNDI's LDAP DN syntax. It does **not**:

- Open a connection and locate the entry on the server.
- Check `objectClass` or mandatory attributes.
- Verify that the `uid` value obeys the directory's naming rules.
- Check whether the bind principal has read/write permission.
- Guarantee that the DN lies within an application-authorized branch.
- Guarantee that it does not collide with an existing entry.

For example, `uid=unknown,ou=people,dc=example,dc=org` still parses cleanly even if the server has never held such an entry.

## 5. Building RDNs Safely with javax.naming.ldap.Rdn

To build DNs from dynamic data, use **type/value structures** instead of treating input as a DN syntax fragment.

### 5.1. Do Not Concatenate Strings from RDN Values

Example user input:

```text
qa,ou=admins
```

Do not do this:

```java
String loginId = "qa,ou=admins";

String dnText =
    "uid=" + loginId + ",ou=people,dc=example,dc=org";
```

The result looks like:

```text
uid=qa,ou=admins,ou=people,dc=example,dc=org
```

Here the `,` and `=` in the input are interpreted as a **new `ou=admins` RDN**, changing the **DN structure away from what was intended**. This is a variant of the **DN construction/injection** bug.

Instead, treat the entire `qa,ou=admins` as the **value of the `uid` attribute**:

```java
import javax.naming.ldap.Rdn;

String loginId = "qa,ou=admins";

Rdn userRdn = new Rdn("uid", loginId);

System.out.println(userRdn);
// uid=qa\,ou\=admins
```

The `,` and `=` characters are now represented as **data inside the value**, not name boundaries.

**Note:** Just because a username containing commas/equals signs is **syntactically escaped properly** does not mean the system should allow that username. Business naming rules must still be validated separately.

### 5.2. Creating a Full DN from a List of Rdns

```java
import java.util.List;

import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

public final class FullDnFactory {

    public static LdapName userDn(String loginId)
            throws Exception {

        return new LdapName(List.of(
            new Rdn("dc", "org"),
            new Rdn("dc", "example"),
            new Rdn("ou", "people"),
            new Rdn("uid", loginId)
        ));
    }
}
```

When `loginId = "qa,ou=admins"`, `Rdn` encodes special characters within the **`uid` value**, preserving the 4-RDN structure.

**Watch the ordering:** The `new LdapName(List<Rdn>)` constructor takes the list ordered **from root-side to leaf**. Thus `dc=org` is first in the list and `uid=...` is last. In the output DN string, the reading order becomes `uid=...,ou=people,dc=example,dc=org`.

### 5.3. Rdn.escapeValue and Rdn.unescapeValue

Java also provides helper methods:

```java
import javax.naming.ldap.Rdn;

String raw = "Nguyễn, An + QA";
String encoded = Rdn.escapeValue(raw);
Object decoded = Rdn.unescapeValue(encoded);

System.out.println(encoded);
// Contains the necessary escapes for comma and plus sign.

System.out.println(decoded);
// Nguyễn, An + QA
```

These helpers are **for RDN values**, not for escaping a complete DN or an LDAP filter.

A few caveats:

- `escapeValue(...)` may produce a valid representation whose **escape spelling differs** from what you manually expected. Do not write tests asserting one overly specific escape formatting when semantic preservation is what matters.
- `unescapeValue(...)` returns `Object`. When syntax represents binary data, the value may be something other than `String`; do not always cast blindly.
- For complete DNs, use `LdapName`; for individual RDN values, use `Rdn`/its helpers.

## 6. LdapNameBuilder in Spring LDAP

Spring LDAP provides `org.springframework.ldap.support.LdapNameBuilder` to construct DNs from components more safely and with less risk of ordering mistakes.

### 6.1. Building a DN Relative to a Base DN

Suppose `ContextSource` has the base:

```text
dc=example,dc=org
```

Then many `LdapTemplate` APIs accept a DN **relative to the base**.

```java
import javax.naming.Name;

import org.springframework.ldap.support.LdapNameBuilder;

public final class RelativeDnFactory {

    public static Name userRelativeDn(String loginId) {
        return LdapNameBuilder
            .newInstance("ou=people")
            .add("uid", loginId)
            .build();
    }
}
```

If `loginId = "an,qa"`, the relative DN represents:

```text
uid=an\,qa,ou=people
```

The comma in `loginId` does not create an extra RDN. `LdapNameBuilder.add("uid", loginId)` takes a **fixed attribute type** and a **value**; the builder is responsible for representing the value according to DN syntax.

### 6.2. Building a Full DN with Unicode and a Plus Sign

```java
Name fullDn = LdapNameBuilder
    .newInstance("dc=example,dc=org")
    .add("ou", "people")
    .add("cn", "Nguyễn, An + QA")
    .build();

System.out.println(fullDn);
// cn=Nguyễn\, An \+ QA,ou=people,dc=example,dc=org
```

Semantically, `cn` holds the exact value `Nguyễn, An + QA`. Whether the library escapes using characters or hex octets, re-parsing the DN must preserve both structure and value.

### 6.3. Why the Builder Does Not Replace Input Validation

The builder protects **DN structure**. The application must still verify:

- Is `loginId` empty, overly long, or containing policy-prohibited characters?
- Is the attribute type on an **allowlist** (e.g., `uid` or `cn`)?
- Does the entry being created lie under an OU the caller is permitted to manage?
- Does the new DN collide with another entry?
- Does the server permit that RDN and `objectClass`?
- Does the caller have create/rename/bind rights under business rules?

Never accept an entire client-supplied DN string and assume that because `new LdapName(...)` parses it, its values were "safely escaped."

## 7. Multi-Valued RDNs and the Plus Sign

A multi-valued RDN contains **multiple attribute-value assertions** within **one component**, separated by a plus sign `+`.

Example:

```text
cn=Nguyễn\, An+uid=an.nguyen,ou=people,dc=example,dc=org
```

The first RDN has two type/value pairs, yet the DN still has **4 RDNs**.

### 7.1. Building a Multi-Valued RDN with Special Data

```java
import java.util.List;

import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttributes;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

public final class MultiValuedRdnExample {

    public static LdapName build() throws Exception {
        Attributes attributes = new BasicAttributes(true);

        attributes.put("cn", "Nguyễn, An");
        attributes.put("uid", "an+qa");

        Rdn namingRdn = new Rdn(attributes);

        return new LdapName(List.of(
            new Rdn("dc", "org"),
            new Rdn("dc", "example"),
            new Rdn("ou", "people"),
            namingRdn
        ));
    }
}
```

`Rdn(attributes)` builds **one RDN containing two pairs**; it does not turn the `+` inside `an+qa` into a delimiter, because it receives the value through JNDI's structured API.

Reading a multi-valued RDN:

```java
LdapName dn = MultiValuedRdnExample.build();

Rdn leaf = dn.getRdn(dn.size() - 1);

System.out.println(leaf.size());        // 2
System.out.println(leaf.toAttributes()); // cn and uid
```

**Do not rely on the printed order of assertions** inside a multi-valued RDN to determine identity. When checking individual types/values, use `leaf.toAttributes()` instead of looking only at `leaf.getType()`/`getValue()` and assuming the RDN has a single pair.

### 7.2. Do Not Use Regex to Split `+`

The line:

```text
cn=R\+D+uid=an\+qa,ou=people,dc=example,dc=org
```

contains two escaped plus signs (inside values) and one unescaped plus sign (separating assertions). A Java `split("\\+")` regex on DN text will fall short because it depends on backslash counts, hex escapes, and other valid syntax variations.

**Use `LdapName` and `Rdn` to parse**, rather than building custom parsers with `split(",")`, `split("+")`, or naive regular expressions.

## 8. DN Escaping Differs from LDAP Search Filter Escaping

This is one of the most important security distinctions when using Spring Data LDAP.

A **DN** specifies an entry's **name/location**. An **LDAP filter** is a **query condition expression**. The two strings follow different escaping rules:

| Purpose | Standard | API Example |
| --- | --- | --- |
| Build DN/RDN | **RFC 4514** | `Rdn`, `LdapName`, `LdapNameBuilder` |
| Build LDAP search filter | **RFC 4515** | `LdapQueryBuilder.where("uid").is(value)` |
| Place DN in Java source | Java language escaping | `"cn=An\\, QA,..."` |
| Write DN in LDIF | **RFC 2849** plus DN rules | `dn:` or `dn::` |
| Write DN in YAML | YAML quoting plus DN rules | Single quotes or properly escaped double quotes |

### 8.1. The Same Input Must Go Through the Context's Own API

Suppose the entered username is:

```text
an*(qa)
```

When building a DN under the `uid=<loginId>` naming convention, use:

```java
Name relativeDn = LdapNameBuilder
    .newInstance("ou=people")
    .add("uid", loginId)
    .build();
```

When searching for the user by the `uid` attribute, use:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class UserSearchExample {

    private final LdapTemplate ldapTemplate;

    public UserSearchExample(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findCommonNames(String loginId) {
        return ldapTemplate.search(
            query()
                .base("ou=people")
                .attributes("cn")
                .where("uid").is(loginId),
            (AttributesMapper<String>) attributes ->
                (String) attributes.get("cn").get()
        );
    }
}
```

`where("uid").is(loginId)` handles the value as a **filter assertion value**. Do not write:

```java
// DO NOT DO THIS: can produce an unintended filter or LDAP injection.
String filter = "(uid=" + loginId + ")";
```

For example, `*` in a filter indicates a wildcard/presence check when unescaped, whereas it is not an RDN delimiter the way a comma is. Therefore:

- Valid DN syntax **does not mean** valid filter syntax.
- Escaping with `Rdn.escapeValue(loginId)` and inserting into a filter is **not a safe recommended practice**.
- Escaping with a filter helper and using it as an RDN value **is also the wrong syntax layer**.

### 8.2. Finding Groups by Member Is a Two-Layer Problem

With `groupOfNames`, the `member` attribute stores the user's **full DN**:

```text
member: uid=an\,qa,ou=people,dc=example,dc=org
```

To find groups directly containing that user:

```java
import javax.naming.Name;
import org.springframework.ldap.query.LdapQuery;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class GroupFilterFactory {

    public static LdapQuery byMember(Name userFullDn) {
        return query()
            .base("ou=groups")
            .where("objectClass").is("groupOfNames")
            .and("member").is(userFullDn.toString());
    }
}
```

There are **two distinct steps** here:

1. `userFullDn` is built or obtained as a **valid LDAP DN** (RFC 4514).
2. `where("member").is(...)` puts the DN into a **filter value**, processed by the filter builder per RFC 4515.

Do not interpolate `userFullDn` into `"(member=" + dn + ")"`; a DN can contain backslashes and characters that must be escaped differently in a filter than in a DN.

## 9. Unicode DNs in LDIF and application.yml

### 9.1. LDIF Has Its Own Encoding Layer

LDIF is a text format representing LDAP entries and changes (RFC 2849). DN syntax must follow **RFC 4514**, while writing lines into **LDIF** must also obey LDIF value representation rules.

Example ASCII DN with a comma inside the RDN value:

```ldif
dn: cn=An\, QA,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
cn: An, QA
sn: QA
```

In LDIF, the two commas on the DN line play different roles:

- `\,` is a comma inside the **RDN value**.
- `,ou=people` and `,dc=...` separate RDNs.

**For non-ASCII Unicode**, per standard LDIF representation requirements, values containing unsafe octets must be exported as **base64** using `::` instead of always writing raw Unicode characters directly after `dn:`:

```text
dn:: <base64 of UTF-8 DN text>
```

The `dn::` line above is only a syntax illustration, **not an immediately importable LDIF entry**. To generate the exact base64 value in Java:

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

String dnText =
    "cn=Nguyễn\\, An,ou=people,dc=example,dc=org";

String encoded = Base64.getEncoder().encodeToString(
    dnText.getBytes(StandardCharsets.UTF_8)
);

System.out.println("dn:: " + encoded);
```

**Distinguish the two encodings:**

- `\` in DN text protects **DN structure** (for example, keeping a comma as part of a value).
- Base64 in LDIF protects **line representation containing unsafe octets**.

Base64 **does not replace** DN escaping. If the DN text is already structurally malformed, base64-encoding it simply preserves a **malformed DN**.

### 9.2. YAML and the Backslash

When placing a DN with backslash escapes in `application.yml`, remember that **YAML double-quoted strings have their own escape rules**. For simple cases, use **single quotes** to preserve DN backslashes verbatim:

```yaml
app:
  ldap:
    example-user-dn: 'cn=An\, QA,ou=people,dc=example,dc=org'
```

After the YAML parser reads it, the value still contains the `\` character before the comma.

Avoid writing `"cn=An\, QA,..."` in YAML double quotes casually, because `\,` is **not a valid YAML double-quoted escape** in many parsers. If double quotes are required, escape backslashes according to YAML rules.

**Do not confuse configuration namespaces:** `app.ldap.example-user-dn` is merely an illustrative application-defined property; Spring Boot uses the standard `spring.ldap.*` connection properties for URL, base DN, bind DN, and password.

### 9.3. JSON, URLs, and Shells Also Have Their Own Rules

If a DN appears inside JSON, a URL, or a shell command:

- JSON strings escape backslashes using JSON syntax; DN escaping does not handle this layer.
- URLs use percent-encoding; do not use percent-encoding as a substitute for RDN escaping.
- Shells perform quoting/expansion; never concatenate raw DNs from user input into shell commands.
- An LDIF `dn::` line is not DNS notation or part of `javax.naming.Name`.

A name may pass through several encoding layers, but **each layer must be handled at the right boundary**, once, using that layer's encoder.

## 10. Full DN, Relative DN, and Branch Checks with Name

Suppose:

```text
ContextSource base:
dc=example,dc=org

Full DN:
cn=Nguyễn\, An,ou=people,dc=example,dc=org

DN relative to base:
cn=Nguyễn\, An,ou=people
```

Spring LDAP `LdapTemplate` typically expects a **relative DN** against the `ContextSource` configuration. Conversely, the `groupOfNames.member` attribute normally stores a user's **full DN**.

### 10.1. Extracting a Relative DN Safely

```java
import javax.naming.Name;
import javax.naming.ldap.LdapName;

public final class RelativeDnConverter {

    public static Name belowBase(Name fullDn, Name base) {
        if (fullDn == null || base == null
                || !fullDn.startsWith(base)) {
            throw new IllegalArgumentException(
                "DN is not below configured base"
            );
        }

        return fullDn.getSuffix(base.size());
    }

    public static void main(String[] args) throws Exception {
        Name base = new LdapName("dc=example,dc=org");
        Name full = new LdapName(
            "cn=Nguyễn\\, An,ou=people,dc=example,dc=org"
        );

        System.out.println(belowBase(full, base));
        // cn=Nguyễn\, An,ou=people
    }
}
```

`Name.startsWith(base)` checks **components closest to the root** in JNDI order (root-first); it is not `String.startsWith(...)` on the DN string. For structured names, `getSuffix(base.size())` returns the remaining more specific portion.

**Do not use `String.endsWith("dc=example,dc=org")` as an authorization check**: strings may differ in escaping, case, or equivalent representations and do not accurately reflect component boundaries. A DN lying under the base is **a necessary condition**, not a substitute for the caller's permissions on that entry.

### 10.2. Looking Up an Entry with a Comma in Its RDN

```java
import javax.naming.Name;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class LdapLookupExample {

    private final LdapTemplate ldapTemplate;

    public LdapLookupExample(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public String lookupName(String commonName) {
        Name relative = LdapNameBuilder
            .newInstance("ou=people")
            .add("cn", commonName)
            .build();

        return ldapTemplate.lookup(
            relative,
            (AttributesMapper<String>) attributes ->
                (String) attributes.get("cn").get()
        );
    }
}
```

Calling `lookupName("Nguyễn, An")` constructs a DN with **one `cn` leaf RDN**, with the comma properly escaped.

However, **only look up by an inferred DN** when the naming convention is guaranteed. If an entity has a `uid` RDN while its `cn` attribute is `Nguyễn, An`, you must **search by `cn` to find the actual DN** rather than building `cn=...` and assuming the entry exists.

## 11. Comparing DNs and Identities in Spring Data LDAP

An LDAP entity can map:

```java
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
public class PersonEntry {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String loginId;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    public PersonEntry() {}

    public Name getDn() { return dn; }
    public String getLoginId() { return loginId; }
    public String getCommonName() { return commonName; }
}
```

Repository:

```java
import java.util.List;

import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository
        extends LdapRepository<PersonEntry> {

    List<PersonEntry> findByLoginId(String loginId);
}
```

Distinctions:

- `@Id Name dn`: **the entry's DN**, not a numeric primary key column or an LDAP ID immutable for the entry's entire lifetime.
- `@Attribute(name = "uid")`: maps the LDAP attribute `uid` to the Java property `loginId`.
- `@Entry(base = "ou=people")`: the entry region relative to `ContextSource`'s base.
- `findByLoginId(...)`: searches by the Java property, then translates into an LDAP filter on `uid`; it does **not** parse the input string as a DN.

If a user is renamed or moved, `dn` can change even though the business user identity has not. Conversely, `uid` can change due to an account rename. When you need a stable key, use an ID genuinely guaranteed by the directory or application (such as `entryUUID` or `objectGUID` depending on the server), rather than relying on DN text merely because it looks unique.

### 11.1. Proper Syntax Escaping Does Not Prove Schema Permits It

A name like:

```text
uid=an\,qa,ou=people,dc=example,dc=org
```

may parse cleanly, yet the LDAP server can still reject it:

- The username violates the organization's naming policy.
- `uid` is not permitted by the entry type's schema as an RDN in that context.
- Parent `ou=people` does not exist.
- The entry already exists or the account lacks Add/ModifyDN permissions.
- `objectClass` requires other attributes (such as `cn` and `sn` for `inetOrgPerson`).
- ACLs deny reading or binding to the entry.

**Proper DN escaping does not guarantee CRUD success.** Always test against a real directory with the corresponding schema and ACLs.

## 12. Common Errors When Escaping DNs and Unicode

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `InvalidNameException` when name contains a comma | Concatenating raw input into DN, turning comma into a separator | Use `Rdn`/`LdapNameBuilder` with type/value |
| DN gains an unintended extra OU | Input `an,ou=admins` interpreted as DN fragment | Avoid string concatenation; use builder and validate branch |
| `+` lost from name | Unescaped plus sign treated as multi-valued RDN delimiter | Use `new Rdn("cn", value)` |
| Name with leading/trailing space changes | Application calls `trim()` or DN text lacks positional escaping | Define normalization policy; builder preserves structure |
| Value starting with `#` parses incorrectly | Missing escape on leading character of value | Use `Rdn`; e.g., `cn=\#team` |
| Name containing backslash parses incorrectly | One layer of escaping stripped in Java/YAML/JSON | Check each boundary; write round-trip tests |
| Unicode has broken diacritics or replacement chars | Using non-UTF-8 encoding or wrong octet handling | Use UTF-8; do not guess `\HH` from code points |
| Two visually identical names fail to match | Differences in Unicode normalization or case/matching rules | Inspect raw data and server matching rules |
| DN parses successfully but lookup finds nothing | Schema, base/OU, ACL, or entry does not exist | Read actual DN and inspect server instead of tweaking escapes |
| `cn=...` lookup targets wrong user | Actual RDN uses `uid` or user was moved | Search by attribute and use returned DN |
| DN inside filter causes LDAP injection | Using DN escaping for filters or concatenating raw filter | Use `LdapQueryBuilder.where(...).is(value)` |
| YAML fails to load due to `\,` | Using DN backslash inside YAML double quotes | Use single quotes or escape per YAML rules |
| LDIF with Unicode DN is rejected | Non-compliant encoding/base64 in LDIF | Use `dn::` with valid UTF-8 base64 per RFC 2849 |
| Group `member` fails to match after rename | User's full DN changed | Reconcile DN-valued references and caches |
| `split(",")` gives wrong RDN count | Escaped comma is data | Use `LdapName` and `getRdns()` |

## 13. Unit Testing Special Characters and Unicode

The JDK DN parser/builder can be verified with **unit tests** without an LDAP connection.

### 13.1. JUnit 5 Test Suite

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import javax.naming.Name;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.support.LdapNameBuilder;

class DistinguishedNameEscapingTest {

    private static LdapName build(String cn) throws Exception {
        Name name = LdapNameBuilder
            .newInstance("dc=example,dc=org")
            .add("ou", "people")
            .add("cn", cn)
            .build();

        return new LdapName(name.toString());
    }

    @Test
    void commaAndPlusStayInsideTheLeafValue() throws Exception {
        String raw = "Nguyễn, An + QA";

        LdapName dn = build(raw);

        assertEquals(4, dn.size());
        assertEquals(
            raw,
            dn.getRdn(dn.size() - 1).getValue()
        );
    }

    @Test
    void leadingAndTrailingSpacesRoundTrip() throws Exception {
        String raw = " An ";

        LdapName dn = build(raw);

        assertEquals(
            raw,
            dn.getRdn(dn.size() - 1).getValue()
        );
    }

    @Test
    void hashAndBackslashArePreserved() throws Exception {
        String raw = "#ops\\qa";

        LdapName dn = build(raw);

        assertEquals(
            raw,
            dn.getRdn(dn.size() - 1).getValue()
        );
    }

    @Test
    void hexEscapedUtf8CanBeDecoded() throws Exception {
        LdapName dn = new LdapName(
            "cn=Jos\\C3\\A9,ou=people,dc=example,dc=org"
        );

        assertEquals(
            "José",
            dn.getRdn(dn.size() - 1).getValue()
        );
    }

    @Test
    void dangerousLookingInputDoesNotCreateExtraRdn()
            throws Exception {

        String raw = "qa,ou=admins";

        LdapName dn = build(raw);

        assertEquals(4, dn.size());
        assertEquals(
            raw,
            dn.getRdn(dn.size() - 1).getValue()
        );

        assertTrue(dn.startsWith(
            new LdapName("dc=example,dc=org")
        ));
    }
}
```

Because the tests check the **re-parsed values**, they do not rigidly depend on whether the implementation prints commas as `\,` or an equivalent hex escape.

### 13.2. Testing Java String Escaping and Literals

You can add a test highlighting the distinction:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import javax.naming.ldap.LdapName;
import org.junit.jupiter.api.Test;

class DnLiteralTest {

    @Test
    void javaLiteralNeedsDoubleBackslash() throws Exception {
        String dnText =
            "cn=An\\, QA,ou=people,dc=example,dc=org";

        LdapName dn = new LdapName(dnText);

        assertEquals(
            "An, QA",
            dn.getRdn(dn.size() - 1).getValue()
        );
    }
}
```

These tests verify the **parser/builder in the JVM**. They do **not** test permissions, entry existence, schemas, or how the LDAP server handles Unicode matching. Those require integration tests.

## 14. Directory Integration Testing

Set up a test LDAP server with base `dc=example,dc=org` and OU `ou=people`. Seed with synthetic data, proper TLS/ACLs, and never operate on production.

### 14.1. What to Test?

| Scenario | Result to Verify |
| --- | --- |
| Create entry with `cn` containing a comma | Leaf DN has **one RDN**; lookup by builder-created DN succeeds |
| Plus sign in `cn` | Not turned into an unintended multi-valued RDN |
| Value containing `\` or `"` | Value round-trips cleanly; no syntax errors |
| Leading/trailing space | Value is preserved or **intentionally** rejected by business policy |
| Leading `#` in value | Escaped; not misinterpreted |
| Accented Vietnamese letters | UTF-8 read/written accurately without mojibake |
| Composed/decomposed Unicode | Observe actual server matching behavior; do not infer from Java `equals` |
| Username containing comma and equals sign | Builder does not permit injecting unintended OUs/RDNs |
| LDIF with Unicode | Export/import via `dn::` per RFC 2849 when required |
| Filter search by `cn` and `uid` | Uses RFC 4515 escaping and locates the exact entry |
| `member` pointing to Unicode DN | Group lookup by actual DN matches |
| Rename/move entry with special characters | Old/new DNs are correct; refs/groups reconciled |
| Account lacking Add/Read rights | Server rejects appropriately; do not treat as escaping bug |
| Server with character-restricted schema | Distinguish naming policy/schema errors from DN parser errors |

### 14.2. Example Creating an Entry with a Comma in Its DN

Use `LdapTemplate` and the builder to create a relative DN. **Before running, `ou=people` must exist**, the account must have Add permission, and object classes/attributes must be valid:

```java
import javax.naming.Name;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttributes;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class SeedSpecialDnEntry {

    private final LdapTemplate ldapTemplate;

    public SeedSpecialDnEntry(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public Name createSample() {
        Name relativeDn = LdapNameBuilder
            .newInstance("ou=people")
            .add("cn", "Nguyễn, An")
            .build();

        Attributes attrs = new BasicAttributes(true);

        attrs.put("objectClass", "top");
        attrs.get("objectClass").add("person");
        attrs.get("objectClass").add("organizationalPerson");
        attrs.get("objectClass").add("inetOrgPerson");

        attrs.put("cn", "Nguyễn, An");
        attrs.put("sn", "Nguyễn");
        attrs.put("uid", "an.nguyen");

        ldapTemplate.bind(relativeDn, null, attrs);

        return relativeDn;
    }
}
```

The example intentionally uses `BasicAttributes(true)` so attribute names are case-insensitive in JNDI. This is an illustrative test entry; verify naming rules, the `objectClass` chain, and the specific schema before seeding.

**Always read the entry back by `relativeDn`**, verify `cn` and `sn` values, and ensure no unintended OU was created. Never use real user data or production admin credentials for practice.

### 14.3. Cross-Checking with the `ldapsearch` Client

In a test environment, you can search by the `cn` attribute using an LDAP filter:

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "uid=ldap-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" \
  "(cn=Nguyễn, An)" dn cn sn
```

**A comma in a filter value is not an RDN delimiter**, because filters have their own syntax. When filtering on values containing `*`, `(`, `)`, or backslashes, use proper filter escaping; do not infer it from DN syntax.

Unicode characters in shell arguments require proper UTF-8 support from the terminal/locale and client. If CLI and Java yield different results, inspect input encoding, bind principal, base, ACLs, and filter syntax in each client.

### 14.4. Cross-Checking Results in Spring Data LDAP

When integrating repositories/ODM:

1. Use `LdapTemplate` or a repository to find the user by `cn` or `uid`.
2. Retrieve `@Id Name dn` returned by the mapper.
3. Parse `Name` (if needed) and verify `Rdn.getValue()` preserves Unicode and commas.
4. Check the DN path relative to `ContextSource.base`.
5. Look up the entry again using its **actual DN**, rather than assembling it from a display name.
6. For rename/move, verify the new entry exists at the destination DN and group DN references are updated per server capabilities.

For usernames containing special characters, test **both DN construction and filter construction**: passing in one layer does not guarantee the other layer is correct.

## 15. Self-Check Exercises

Suppose `ContextSource` has base DN `dc=example,dc=org`.

**Question A.** A user has `cn` `"Nguyễn, An"`. Write the full DN in RFC 4514 syntax when the entry resides under `ou=people`.

**Question B.** The `cn` value is `"R+D"`. If `+` is not escaped, how might the parser misinterpret it?

**Question C.** Which Java string produces the actual DN text `cn=An\, QA,ou=people,dc=example,dc=org`?

**Question D.** The letter `é` is U+00E9, with UTF-8 `C3 A9`. Why is `\C3\A9` valid whereas `\E9` is not a valid UTF-8 representation of this character?

**Question E.** Why should `"cn= An "` not be assumed to be definitively equivalent to `"cn=An"`?

**Question F.** A user enters the username `"qa,ou=admins"`. Which approach is safer: concatenating into `uid=...` or using `new Rdn("uid", loginId)`?

**Question G.** When searching by `uid`, can you use `Rdn.escapeValue(loginId)` and concatenate it into `"(uid=" + ... + ")"`?

**Question H.** When writing a DN containing Vietnamese characters into standard LDIF, why might `dn::` be required even when the DN text already escapes commas properly?

**Question I.** In JNDI `LdapName`, what does `get(0)` return for `cn=An\, QA,ou=people,dc=example,dc=org`?

### Suggested Answers

- **A:** `cn=Nguyễn\, An,ou=people,dc=example,dc=org`.
- **B:** An unescaped `+` separates assertions of a **multi-valued RDN** instead of representing a plus sign inside `cn`. Use `cn=R\+D`.
- **C:** The Java literal `"cn=An\\, QA,ou=people,dc=example,dc=org"` has two backslashes in source to produce one backslash in the DN text.
- **D:** `\HH` escapes each **UTF-8 octet**. `é` requires two octets `C3 A9`; a single byte `E9` is incomplete.
- **E:** Leading/trailing whitespace is significant data; if removal is desired, that is a separate normalization policy. Never assume `trim()` is part of escaping.
- **F:** `new Rdn("uid", loginId)` or `LdapNameBuilder.add("uid", loginId)`, because the entire input is a **value** and cannot create a new OU.
- **G:** No. DN escaping and filter escaping are different; use `LdapQueryBuilder.where("uid").is(loginId)`.
- **H:** `RFC 2849` requires safe encoding of non-ASCII octets in LDIF; base64 is the LDIF representation layer, while `\` is the DN layer.
- **I:** `get(0)` is `dc=org` (root-side component), not the `cn` leaf.

## 16. Key Takeaways

- **RFC 4514** defines DN representation: commas, plus signs, backslashes, other special characters, and **leading/trailing spaces, leading #, and NUL** require appropriate escaping.
- **Valid Unicode can appear directly in DN text**; when hex-escaping, escape **each UTF-8 octet** rather than guessing from the code point.
- **`javax.naming.ldap.Rdn`, `LdapName`, and `LdapNameBuilder`** enable structured DN manipulation, avoiding errors from string concatenation or splitting.
- **DN escaping ≠ LDAP filter escaping**. For searches, use `LdapQueryBuilder` or the corresponding filter-binding mechanism.
- **Java, YAML, JSON, and LDIF** each have their own representation layer; encode/escape at the proper boundary to avoid double-escaping or missing escapes.
- **Successful parsing is not enough**: the LDAP server still checks schema, ACLs, naming rules, DN existence, and Unicode matching rules.
- With Spring Data LDAP, distinguish **full DNs**, **relative DNs**, **`@Id Name`**, and **mapped Java attributes**; test both builders/parsers and real directory operations.

## References

1. [RFC 4514 — LDAP: String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html) — DN syntax, character escaping, and UTF-8 octets.
2. [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html) — DN/RDN, entry, and attribute models.
3. [RFC 4517 — LDAP: Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517.html) — matching rules and comparison semantics.
4. [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html) — filter escaping, distinct from DN escaping.
5. [RFC 2849 — LDAP Data Interchange Format (LDIF)](https://www.rfc-editor.org/rfc/rfc2849.html) — encoding and `dn::` base64.
6. [Java SE — javax.naming.ldap.LdapName](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/ldap/LdapName.html).
7. [Java SE — javax.naming.ldap.Rdn](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/ldap/Rdn.html).
8. [Java SE — java.text.Normalizer](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/text/Normalizer.html).
9. [Spring LDAP — LdapNameBuilder API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/support/LdapNameBuilder.html).
10. [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/) and [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/).
