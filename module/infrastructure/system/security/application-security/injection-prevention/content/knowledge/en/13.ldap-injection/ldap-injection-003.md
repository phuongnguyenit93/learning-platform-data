# LDAP DN Encoding — Protecting Distinguished Names from Untrusted Data

> **Chapter:** LDAP injection  
> **Lesson:** LDAP DN encoding  
> **Scope:** Application Security — Injection Prevention

## Learning Objectives

After this lesson, you will be able to:

1. Explain **Distinguished Names (DNs)**, **Relative Distinguished Names (RDNs)**, and why a DN is a structured syntactic form rather than just an identifier string.
2. Distinguish **LDAP DN encoding/escaping** under RFC 4514 from **LDAP search filter escaping** under RFC 4515; understand why they must never be swapped.
3. Identify special characters and cases in RDN values: commas, plus signs, quotes, backslashes, leading/trailing spaces, leading `#`, and control characters.
4. Prefer structured DN construction APIs such as Java's `LdapName` / `Rdn` over string concatenation and hand-rolled escape functions.
5. Design tests verifying that **a single value cannot become a new RDN**, as well as search base boundaries, access permissions, entry renames/moves, and Unicode.
6. Understand that DN encoding mitigates **LDAP DN injection**, but does not replace validation, authorization, least-privilege bind accounts, or search result controls.

## 1. What Is a DN and Why Encode It?

LDAP (Lightweight Directory Access Protocol) manages objects as **entries** in a directory tree. Each entry is identified by a **Distinguished Name (DN)** representing its position in the tree.

Example DN represented as a string:

```text
uid=lan,ou=employees,dc=example,dc=org
```

We read this structure as follows:

| Component | Illustrative Meaning |
| --- | --- |
| `uid=lan` | Leaf-most RDN: identifies by the `uid` attribute |
| `ou=employees` | Organizational branch containing the entry |
| `dc=example,dc=org` | Domain components in the tree |
| Commas between RDNs | Separate levels of the hierarchical name |

This is a **DN string representation**, not an arbitrary text string. If the `lan` portion is taken from a request and inserted directly into the DN string, characters meaningful to the DN parser can alter the **hierarchical structure**.

For example, suppose a business flow intends to look up a user whose `uid` equals the literal text `lan,ou=admins`. If concatenated unsafely:

```text
uid=lan,ou=admins,ou=employees,dc=example,dc=org
```

The DN parser may interpret `ou=admins` as a separate RDN rather than part of the `uid` value. The resulting DN no longer refers to the entry the application intended.

With proper DN encoding, a comma inside a **value** must be represented so that it acts as a data character rather than a structural delimiter.

**Core point:** DN encoding does not produce an "authorized" DN. It only preserves the **name structure** intended by the application; permission to use that name is a separate concern.

## 2. DN, RDN, Attribute Type, and Attribute Value

A DN consists of multiple RDNs separated by commas in the standard RFC 4514 string representation.

- **DN:** full name, e.g., `uid=lan,ou=employees,dc=example,dc=org`.
- **RDN:** relative component at a single level, e.g., `uid=lan`.
- **Attribute type:** attribute name to the left of `=`, e.g., `uid`, `cn`, `ou`.
- **Attribute value:** attribute value to the right of `=`, e.g., `lan`.
- **Base DN:** root branch selected by the application as the working scope, e.g., `ou=employees,dc=example,dc=org`.

An RDN may contain **multiple attribute-value assertions (AVAs)**. For example:

```text
cn=Lan+uid=employee42,ou=employees,dc=example,dc=org
```

In this example, `+` separates the AVAs within the same RDN, **not necessarily acting as an ordinary character in a name**. Thus, if someone's `cn` is `Lan+uid=employee42`, the plus sign must be handled as data inside the `cn` value without creating an extra AVA.

### One DN Has Multiple String Representations

LDAP DNs carry **name semantics**, rather than corresponding to a single fixed byte string. The same special character can have multiple valid escaped representations, and DN parsers may apply schema-specific name comparison rules.

This leads to two rules:

1. **Use library parsers and builders**; do not split DNs manually on commas.
2. **Do not use simple string comparisons** (`startsWith`, `endsWith`, regex) to determine whether a DN belongs to the right branch when making security decisions. Use structured LDAP name APIs and server-side access policies.

## 3. Two Easily Confused Grammars: DN Strings and Search Filters

This is the most important distinction in the lesson.

| Context | Purpose | Standard / Typical Mechanism | Example |
| --- | --- | --- | --- |
| **DN string representation** | Represents an entry name or search base | **RFC 4514** | `uid=lan,ou=employees,dc=example,dc=org` |
| **LDAP search filter** | Represents entry search criteria | **RFC 4515** | `(&(objectClass=person)(uid=lan))` |
| **LDAP protocol encoding** | Encodes LDAP wire messages | BER per LDAP protocol | Handled by the LDAP library |
| **LDIF representation** | Stores entries and attributes in text files | LDIF with its own rules | `dn: ...` or `dn:: ...` lines |

**Escaping RDN values per RFC 4514 is not escaping search filter values per RFC 4515.** The two syntaxes differ, especially regarding `*`, parentheses, and backslashes.

For example:

- In a **search filter**, `*` can be a wildcard; to match a literal asterisk in an assertion value, use appropriate filter escaping, typically `\2a`.
- In a **DN value**, `,` separates RDNs, so commas are critical characters that must be escaped when used as data.
- `(` and `)` carry structural meaning for search filters, but do not have the same role in DN strings.
- A DN-specific escaping routine must never be reused to "protect all LDAP queries."

In real applications, **a single `uid` value may enter both sinks**: first in a search filter, and later in a DN to bind, modify, or delete. Use the right API **at each sink**; do not store one "LDAP-escaped" string and pass it everywhere.

## 4. Where Does DN Injection Occur?

DN injection arises when an untrusted value is **placed into a DN syntactic position** without preserving the boundary between values and RDNs.

Common sources:

- `username`, `uid`, `cn` from login or registration forms.
- HR data, group names, or departments from CSV/JSON or integration APIs.
- A DN/RDN stored in a database and reused to create a new entry or rename one.
- URL parameters used to pick a directory branch, group name, or search base.
- Webhook/queue events requesting entry creation, moves, or edits.
- Search results or AI-model-generated content passed as parameters to an LDAP tool.

Places where DNs are used include:

- **Binding** with a user's name.
- Creating a new entry under a branch.
- **Modifying/renaming** an RDN or **moving** an entry to another branch.
- **Deleting** an entry by DN.
- Selecting a search base for a search operation.
- Identifying a target group/object in an authorization workflow.

```mermaid
flowchart TD
    A[Untrusted input: uid / cn / group] --> B[Validation per contract]
    B --> C{How is the DN built?}
    C -->|Raw string concatenation| D[DN parser may interpret data as RDN syntax]
    D --> E[Risk of selecting wrong entry / branch]
    C -->|Rdn + LdapName / DN builder| F[Strictly one RDN value]
    F --> G[LDAP operation]
    G --> H[Check permissions, base, scope, and object]
```

**Do not equate LDAP DN injection with LDAP filter injection.** Both share the same core principle: untrusted data can be interpreted as syntax. However, their parsers, escaping rules, and defensive APIs are different.

## 5. Anti-Pattern: Concatenating Strings to Build a DN

Suppose an application receives `uid` and concatenates it under the employees branch:

```java
// UNSAFE: raw uid is concatenated into Distinguished Name syntax.
String uid = request.getParameter("uid");
String userDn =
    "uid=" + uid + ",ou=employees,dc=example,dc=org";
```

Normal input:

```text
uid = lan
=> uid=lan,ou=employees,dc=example,dc=org
```

Input containing a delimiter:

```text
uid = lan,ou=admins
=> uid=lan,ou=admins,ou=employees,dc=example,dc=org
```

In the second example, if the parser interprets the string as multiple RDNs, the result has **changed structure**. Real impact depends on existing entries, LDAP connection permissions, directory schema, and subsequent operations. You cannot claim that merely appending `,ou=admins` automatically grants admin privileges; this illustrates **crossing a syntax boundary**, not a privilege-granting mechanism.

### Why Length Validation Alone Is Not Enough

`lan,ou=admins` is not long. It still contains DN delimiters. Length checks protect resources and contracts, yet **do not replace encoding**.

### Why Blocking Only Commas Is Not Enough

DNs also use other characters for multi-valued RDNs, escape sequences, and value representations. A string containing a plus sign, special spaces, a leading `#`, or backslashes can still be misinterpreted without containing a comma. Use a builder instead of maintaining a list of forbidden characters yourself.

## 6. DN String Encoding Rules (RFC 4514)

When an attribute value is placed into an **RDN string**, certain characters carry syntactic meaning and must be escaped per RFC 4514.

| Character / Case | Reason for Handling | Illustrative Representation |
| --- | --- | --- |
| Comma `,` in value | Separates RDNs | `cn=Lan\,Nguyen` |
| Plus `+` in value | Can separate AVAs in multi-valued RDNs | `cn=Lan\+Admin` |
| Double quote `"` | Special character in DN string form | `cn=Lan\"A` |
| Backslash `\` | Itself is the escape introducer | `cn=path\\folder` |
| Less/greater than `<`, `>` | Characters required to be escaped in DN representation | `cn=Lan\<A\>` |
| Semicolon `;` | Character required to be escaped in DN representation | `cn=Team\;A` |
| **Leading** space in value | May be interpreted/normalized differently | `cn=\ Lan` or `cn=\20Lan` |
| **Trailing** space in value | May be interpreted/normalized differently | `cn=Lan\ ` or `cn=Lan\20` |
| **Leading** `#` in value | Can mark hexstring form of an attribute value | `cn=\#A1B2` |
| NUL character | Must not appear raw in a DN string | Hex escape `\00` if the library supports that value |

In a DN, some characters **may be escaped even when not strictly required** in minimal form; libraries can emit different yet equivalent representations. `=` separates attribute type and value; libraries may escape it inside values, though **do not assume every equals sign inside a value must be escaped identically to a comma**.

### Two Common Escape Forms

- **Backslash immediately before the character** when that character allows this form: `\,`, `\+`, `\\`.
- **Two hex digits representing a byte**, e.g., `\2C` for comma (hex `2C`), `\20` for space, and `\00` for NUL.

For non-ASCII Unicode characters, libraries may output the appropriate characters directly or use hex-escaped **UTF-8 octets** per the standard. Do not write an algorithm that "converts each Unicode code point to `\XX`," because a single code point can encode into multiple UTF-8 bytes.

**This table is a tool to understand why DNs are syntax-sensitive**, not a requirement to write a `replace` function yourself for these characters. The preferred path is letting a DN builder library produce the proper representation.

## 7. DN Encoding Is Not "Username Sanitization"

An application may enforce business rules for `uid` such as:

- Only ASCII letters/digits, dots, and underscores.
- Length between 3 and 64 characters.
- No control characters.
- Uniqueness within a specific OU.

Those rules are **input validation and namespace definition**. DN encoding is the mechanism that keeps **exactly one value** inside a single RDN component.

For example, a display name `Nguyễn, Lan` containing a comma and Unicode may still be a valid `cn` value under the schema. Rejecting every comma in `cn` can break business requirements; DN encoding preserves valid data without losing structure.

Conversely, if a system defines `uid` strictly as ASCII alphanumeric characters, rejecting a comma-containing string under business policy makes sense. Still, **never use validation as an excuse to concatenate raw input into a DN**: structure can break due to parser differentials, contract changes, Unicode, or other fields not sharing the same regex.

### Encoding Does Not Replace Access Checks

Even a properly constructed DN can point to an entry the user is **not allowed to read/modify/delete**. The application must verify the principal, permitted action, branch scope, and object permissions.

## 8. Java JNDI: Building DNs with `LdapName` and `Rdn`

Java provides two structured APIs in `javax.naming.ldap`:

- `Rdn`: a single Relative Distinguished Name component.
- `LdapName`: a DN represented as a name composed of RDN components.

Instead of concatenating `"uid=" + rawUid + "," + base`, construct an **`Rdn` from a fixed type and an untrusted value**.

### 8.1. Illustrative Builder

```java
import javax.naming.InvalidNameException;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

public final class UserDnBuilder {
    private static final String BASE_DN =
        "ou=employees,dc=example,dc=org";

    private UserDnBuilder() {
    }

    public static LdapName forUid(String rawUid)
            throws InvalidNameException {
        // Illustrative business policy:
        // null/blank, oversized, and NUL are rejected.
        if (rawUid == null
                || rawUid.isBlank()
                || rawUid.codePointCount(0, rawUid.length()) > 128
                || rawUid.indexOf('\0') >= 0) {
            throw new IllegalArgumentException("Invalid uid");
        }

        // Base DN managed by the application; never from the client.
        LdapName dn = new LdapName(BASE_DN);

        // Rdn built from fixed type + value.
        // Do not parse "uid=" + rawUid as a syntactic string.
        dn.add(new Rdn("uid", rawUid));
        return dn;
    }
}
```

With this approach, the library handles representing commas, plus signs, backslashes, quotes, and special DN cases inside `rawUid`. Even if the raw value contains `,ou=admins`, it is still handled as the **`uid` value**, not appended to the hierarchical name chain.

In `LdapName`, component APIs follow internal RDN ordering; adding a leaf RDN as above causes `dn.toString()` to place the leaf in front of the base DN per standard syntax.

**Note:** `LdapName`/`Rdn` handle name syntax; they **do not automatically check the LDAP schema**, whether the `uid` value is permitted by the directory server, or whether the caller has permission on the entry. The base DN is an application constant, yet accessing the right branch still requires directory policies.

### 8.2. Using `Rdn.escapeValue` When an API Only Accepts Strings

If a legacy integration only accepts a DN as a string, Java provides `Rdn.escapeValue(Object)` for the **value** portion of an RDN:

```java
String escapedUid = Rdn.escapeValue(rawUid);

String dnString =
    "uid=" + escapedUid + ",ou=employees,dc=example,dc=org";
```

**This API's scope is the value**, not an entire DN string or filter. Keep the `uid` attribute type and base DN in trusted code.

However, **prefer `new Rdn("uid", rawUid)` and `LdapName`** whenever possible. Using the builder reduces the risk of callers double-escaping or accidentally concatenating another unescaped syntax fragment.

### 8.3. Mistake: Parsing an Unsafely Concatenated String

```java
// UNSAFE: parsing after concatenation cannot repair the boundary.
LdapName dn = new LdapName(
    "uid=" + rawUid + ",ou=employees,dc=example,dc=org"
);
```

`new LdapName(String)` parses an existing string. If it contains an unescaped comma in the value, the parser treats that comma as syntax. **The parser has no way to know which part was originally user data** to fix it automatically.

## 9. Testing DN Round-Trip Properties

An important property of a builder is:

> If the application receives `rawUid` as a value, after constructing the DN and parsing it under the same rules, **the leaf RDN has type `uid` and value equal to the input string**.

In Java/JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;
import org.junit.jupiter.api.Test;

class UserDnBuilderTest {
    @Test
    void specialValuesRemainSingleRdnValues() throws Exception {
        List<String> values = List.of(
            "lan",
            "lan,ou=admins",
            "lan+uid=another",
            "name\"quoted",
            "path\\part",
            " leading",
            "trailing ",
            "#begin",
            "a=b",
            "a;b",
            "a<b>c",
            "Nguyễn Lan",
            "literal*asterisk"
        );

        LdapName base = new LdapName(
            "ou=employees,dc=example,dc=org"
        );

        for (String raw : values) {
            LdapName dn = UserDnBuilder.forUid(raw);

            // RDN count must not increase just because raw contains commas/plus signs.
            assertEquals(base.size() + 1, dn.size());

            // Base remains intact in the name structure.
            assertTrue(dn.startsWith(base));

            // In JNDI, the most specific leaf is the last component
            // in the internal RDN list.
            Rdn leaf = dn.getRdn(dn.size() - 1);
            assertEquals("uid", leaf.getType());
            assertEquals(raw, leaf.getValue());
        }
    }
}
```

This test focuses on **semantics** rather than assuming an output string must contain an exact count of backslashes. Two libraries/versions can emit different valid escape forms while preserving both value and structure.

Do not rely on a hardcoded expected string like `"uid=lan\\,ou=admins,..."` as the **sole proof**. Round-trip testing catches ordering bugs, escape-count issues, and unintended RDN alterations.

### Testing Contract-Rejected Inputs

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class UserDnValidationTest {
    @Test
    void blankOrNulUidIsRejected() {
        assertThrows(
            IllegalArgumentException.class,
            () -> UserDnBuilder.forUid("   ")
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> UserDnBuilder.forUid("a\0b")
        );
    }
}
```

If a real system allows control characters in an attribute value, policy may differ. This example intentionally rejects NUL in `uid` to prevent ambiguous data ingestion across systems.

## 10. Python: Use a Dedicated RDN Helper, Not a Filter Helper

With LDAP libraries that provide DN helpers, the approach is similar:

```python
# Example using ldap3; check your project's library API/version
# before using.
from ldap3.utils.dn import escape_rdn

BASE_DN = "ou=employees,dc=example,dc=org"

def build_user_dn(uid: object) -> str:
    if not isinstance(uid, str):
        raise ValueError("uid must be a string")
    if not uid or not uid.strip() or len(uid) > 128 or "\x00" in uid:
        raise ValueError("Invalid uid")

    # escape_rdn handles RDN values, not LDAP filters.
    return f"uid={escape_rdn(uid)},{BASE_DN}"
```

This example applies when the application's LDAP interface requires a **DN string**. If the library/framework offers a structured DN/RDN builder, prefer the structured builder so you do not manually recombine encoded components.

Never use `escape_filter_chars` in place of `escape_rdn`: the filter helper is designed for **RFC 4515 assertion values**, whereas DN values require **RFC 4514** rules.

**Integration warning:** helper names, behavior, and Unicode support can vary across versions. Test with the exact parser and LDAP server/SDK your system uses, especially for Unicode, spaces, `#`, and control characters.

## 11. LDAP Filters: An Example Highlighting the Difference

Although this lesson focuses on DN encoding, this section helps prevent a very common mistake: taking a DN-escaped string and inserting it into `(&(objectClass=person)(uid=...))`.

### Anti-Pattern

```java
// UNSAFE: uid becomes part of the filter syntax.
String filter = "(&(objectClass=person)(uid=" + rawUid + "))";
```

### JNDI Filter Arguments

JNDI provides substitution in `DirContext.search`:

```java
import javax.naming.NamingEnumeration;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

public final class UserDirectorySearch {
    private static final String BASE_DN =
        "ou=employees,dc=example,dc=org";

    public static NamingEnumeration<SearchResult> findByUid(
            DirContext context, String rawUid) throws Exception {

        if (rawUid == null || rawUid.isBlank()
                || rawUid.length() > 128) {
            throw new IllegalArgumentException("Invalid uid");
        }

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
        controls.setCountLimit(10);
        controls.setTimeLimit(2000);
        controls.setReturningAttributes(new String[] {"uid", "cn"});

        return context.search(
            BASE_DN,
            "(&(objectClass=person)(uid={0}))",
            new Object[] {rawUid},
            controls
        );
    }
}
```

In this overload, JNDI performs **substitution and appropriate escaping for filter arguments**. `BASE_DN` is defined in code; `rawUid` is a value inside the **filter**, not a DN value.

A `NamingEnumeration` returned from search must be closed/released according to the application and connection lifecycle. This example illustrates API selection and syntax boundaries, not complete resource management.

If your LDAP library does not support binding filter arguments, select that library's dedicated **LDAP filter escaping** helper and apply it solely to the **assertion value**.

### Special Character Comparison Table

| Character | In DN Value | In Filter Assertion Value |
| --- | --- | --- |
| Comma `,` | Can separate RDNs; must be handled when data | Not a primary filter delimiter |
| Plus `+` | Can separate AVAs of a multi-valued RDN | Not a standard filter structural operator |
| Asterisk `*` | Usually ordinary DN data | Can be a wildcard; must be escaped if literal is desired |
| `(` and `)` | Do not share the filter parser role | Delimiters of filter expressions |
| Backslash `\` | Marks escape in DN | Marks escape in filter, but representation rules differ |
| Leading/trailing spaces | Have special rules in DN values | Not identical to DN value rules |
| NUL | Must be handled per DN rules | Filter escaping uses the appropriate hex form |

**Do not convert a filter-escaped string into a DN** by swapping a few characters. Keep raw values under a clear schema and **apply the dedicated API at each sink**.

## 12. Base DN and Access Scope: Do Not Let Clients Choose Branches

Even when RDN values are properly encoded, an application can still be vulnerable if it lets clients supply the **base DN** for searching or modifying entries.

Problematic example:

```java
// Privilege risk: client chooses which branch to query.
String baseDn = request.getParameter("baseDn");
String filter = "(objectClass=person)";

context.search(baseDn, filter, controls);
```

If the directory bind account has overly broad read privileges, a client can select a branch outside the intended scope. A syntactically valid base DN **does not mean the caller is permitted to search there**.

Prefer:

- A fixed base DN or one **mapped from a business key** to an approved set of branches.
- Setting search scope: `OBJECT_SCOPE`, `ONELEVEL_SCOPE`, or `SUBTREE_SCOPE` strictly per feature.
- Limiting returned attributes, result count, duration, and quotas.
- Checking principal/role and permissions for the selected group or OU.
- Binding the LDAP account with **least privilege**; do not use an admin account for all read operations.

### Mapping a Selection to a Fixed DN

```java
private static final Map<String, String> SEARCH_BASES = Map.of(
    "employees", "ou=employees,dc=example,dc=org",
    "contractors", "ou=contractors,dc=example,dc=org"
);

String base = SEARCH_BASES.get(requestedGroup);
if (base == null) {
    throw new IllegalArgumentException("Invalid search group");
}

// Still verify the principal's permission on requestedGroup before searching.
```

The map is a structural control. **Authorization** decides whether a specific user is allowed to use that branch.

## 13. Comparing DNs and Checking Branch Membership: Use a Parser, Not String Suffixes

A developer might check:

```java
// Not trustworthy enough for authorization decisions.
if (candidateDn.toLowerCase().endsWith(
        ",ou=employees,dc=example,dc=org")) {
    // ...
}
```

String-based checks easily break because:

- Escape forms and casing can differ for the same LDAP value.
- A comma inside a value may be escaped rather than a separator.
- An RDN can contain multiple AVAs.
- Unicode, normalization, and attribute names have varying representations.
- String suffixes do not reflect the directory server's name comparison rules.

When checking **name structure**:

```java
import javax.naming.ldap.LdapName;

LdapName candidate = new LdapName(candidateDnFromTrustedSource);
LdapName allowedBase = new LdapName(
    "ou=employees,dc=example,dc=org"
);

// JNDI LdapName orders RDNs internally from
// least specific to most specific.
if (!candidate.startsWith(allowedBase)) {
    throw new SecurityException("DN outside structural scope");
}
```

**Prerequisite:** `candidateDnFromTrustedSource` here is a DN string from an appropriate source/validation; this example only illustrates checking **structural relationships between DNs**, not accepting arbitrary client-sent DNs to execute operations.

A DN under the base can still point to an entry **outside the caller's permissions**. Enforce permissions at the directory/application level, and consider aliases/referrals and how the directory server executes search/modify. Never build authorization solely on name `startsWith`.

## 14. Renaming and Moving Entries: Not Just Bind/Search

Rename or move operations may use a **new RDN** and a **new parent DN**. These two parameters must be controlled separately:

- **New RDN:** built from a fixed attribute type and validated/encoded value.
- **New parent:** an allowed branch chosen by the server or mapped by role.
- **Target DN:** caller must have permission to modify/move the current object.
- **Side effects:** check for conflicts, rollback, and auditing.

API design thinking example:

```text
Client requests:
  employeeId = "e1042"
  displayName = "Lan, Nguyen"
  newGroup = "employees"

Server:
  verify permission to edit e1042
  select base/new parent via allowlist
  build new RDN from "cn" + displayName value
  call LDAP SDK rename/move with structured DN objects
  check conflicts and record safe audit log
```

Do not accept raw `newRdn` or `newSuperior` from clients unless it is an explicitly designed and authorized administrative feature. A properly escaped DN **does not prove the user is permitted to move an entry into a sensitive OU**.

For deletions, use a server-resolved identifier and verify permissions before invoking the LDAP delete API; never trust a raw DN taken from a query parameter.

## 15. Authentication: DN Encoding Preserves Names, Does Not Replace Authentication

In some systems, an application constructs a DN from a username to perform an LDAP bind:

```text
username → build DN → attempt bind with password
```

If the username is concatenated raw into the DN, a value containing delimiters can cause the app to attempt binding to a different DN than intended. Constructing an `Rdn` in the proper context keeps the username inside a single leaf RDN.

However, secure authentication also requires:

1. Connecting to a trusted LDAP endpoint using TLS/StartTLS with secure configuration and certificate validation.
2. Never logging passwords, bind credentials, or raw sensitive requests.
3. Handling bind failures consistently without excessively disclosing account existence.
4. Enforcing login attempt rate limits and appropriate account lockout policies.
5. Recognizing identity **only after the LDAP server authenticates successfully**, never based on syntactic validity of the DN.
6. After binding, using verified entry identifiers/attributes to determine roles/authorization; never infer privileges from the DN string alone.
7. Never using an arbitrary client-supplied user DN in place of controlled lookup/verification steps.

Some directories use DN structures that cannot be predicted from a username. In that case, search using a **bound filter and fixed base**, retrieve the DN from a trusted result, and then authenticate per the SDK/identity provider flow. Do not force every DN into a template if the directory schema does not guarantee that pattern.

## 16. Unicode, Normalization, and Equivalent Representations

DN encoding also involves non-ASCII character representation:

- The name `Nguyễn, Lan` has Vietnamese diacritics and a comma; the comma is DN syntax to protect, while Vietnamese characters are valid data depending on schema.
- Visually identical characters can have different **Unicode normalizations**. Data may pass through forms, JSON, databases, CSV, and LDAP SDKs with differing handling.
- RFC 4514 supports byte-level escape representation; when hex-escaping non-ASCII characters is needed, it must rely on **UTF-8 octets** per the standard, not guesses based on 16-bit Unicode code units.
- Directory schema and matching rules govern how attributes are compared. `LdapName.toString()` is not a "canonical hash" for deciding whether two principals represent the same identity.

### Do Not Normalize Arbitrarily "For Safety"

A function that automatically lowercases, trims all whitespace, and strips diacritics can **alter identity**. For instance, `" Lan"` differs from `"Lan"` at input level, even if the directory server applies specific matching rules to the attribute.

Pragmatic rules:

1. Clearly define **input identifiers** (`uid`, `email`, `cn`) and their normalization policies.
2. Apply approved normalization at the proper business layer; verify uniqueness against actual directory rules.
3. Use a DN builder to protect syntax after obtaining an accepted value.
4. Test with Unicode, spaces, commas, plus signs, leading `#`, and Vietnamese diacritics.

## 17. DN Encoding Is Not LDIF Encoding

LDIF (LDAP Data Interchange Format) is a **text format for exchanging directory data**. An LDIF line can contain a DN:

```ldif
dn: uid=lan,ou=employees,dc=example,dc=org
changetype: add
objectClass: inetOrgPerson
cn: Lan
sn: Nguyen
uid: lan
```

There are two distinct syntactic layers:

- The **DN string** itself must follow DN representation rules.
- **LDIF serialization** has its own rules for lines, base64 value encoding where appropriate, line folding, and handling control/leading-line characters.

Therefore, do not take `Rdn.escapeValue`, concatenate it directly into an arbitrary LDIF file, and assume it is always valid/safe. In particular, if a user controls newlines or LDIF text, a hand-concatenated exporter can alter **entry or attribute counts** even if the embedded DN is properly encoded.

Prefer an LDAP SDK or LDIF writer supporting **structured serialization**, with values and entries built from schema-validated objects. Never implement an LDIF generator by concatenating multi-line strings from raw data.

## 18. Testing DN Injection Layer by Layer

### 18.1. Input Matrix

Suppose an application accepts only a **`uid` value**, constructing leaf `uid=...` and base `ou=employees,dc=example,dc=org`.

| Input Data | Test Objective | Expected Result |
| --- | --- | --- |
| `lan` | Normal case | Creates a single leaf RDN `uid=lan` |
| `lan,ou=admins` | Comma easily parsed as a new RDN | Remains **a single `uid` value**; does not create a new branch |
| `lan+cn=admin` | Plus sign can create multi-AVA RDN | Remains **a single `uid` value**; does not add an AVA |
| `Lan"Test` | Double quote | Preserves literal value after parsing |
| `path\folder` | Backslash | Does not alter structure or drop characters |
| ` leading` | Leading space | Preserves value or rejects per policy |
| `trailing ` | Trailing space | Preserves value or rejects per policy |
| `#A1B2` | Leading `#` in value | Not misinterpreted as an internal hexstring |
| `a=b` | Equals sign inside value | Remains a single attribute value |
| `a;b` | Semicolon | Adds no DN structure |
| `a<b>c` | Angle brackets | Properly encoded by DN builder |
| `Nguyễn Lan` | Vietnamese Unicode | Round-trip preserves exact value |
| `a*` | Asterisk | Remains a value in DN; requires separate policy in filters |
| `""`, `null` | Missing/empty value | Rejected or handled explicitly per contract |
| NUL or control char | Integration-risk data | Per policy: rejected or accurately encoded by library |
| Extremely long string | Resource budget | Rejected before LDAP operation |
| Client-supplied full DN | Client tries to control parent/base | Raw DN never used as an authorized object name |
| Out-of-allowlist Base DN | Target outside branch | Rejected before search/modify |

### 18.2. Unit Tests

Key invariants:

- The builder always returns **base DN + exactly one leaf RDN**.
- Leaf RDN type is always `uid` (or the fixed attribute type for the feature).
- Leaf value after parsing equals the accepted input data.
- Inputs with commas/plus signs add no RDNs or AVAs.
- Values violating schema are rejected **before calling the LDAP server**.
- The same escaped string is never reused between DN values and filter values.

### 18.3. Integration Tests Against an Authorized LDAP Server

Use a test directory or staging environment with dummy data. Create at minimum:

```text
ou=employees,dc=example,dc=org
  uid=lan
  uid=lan\,ou=admins          (if schema/SDK and test data allow)
ou=admins,dc=example,dc=org
  uid=admin-user
```

Entries with special characters should only be created if supported by the server/schema; creating them is unnecessary if the goal is to test **builder and branch-selection behavior** using mock APIs.

Verify:

1. Search/bind/modify via the DN builder never crosses into `ou=admins` or another parent.
2. A DN whose value contains a comma still points to the right object when that object exists.
3. Use **separate filter binding** when searching `uid`; never transfer a DN-escaped value into a filter.
4. Objects in other OUs cannot be read/modified/deleted without permission even with a valid DN.
5. LDAP errors never expose raw DNs/attributes or sensitive credentials to the client.
6. Alias/referral and search scope behavior comply with LDAP server policy.

**Never run delete/move operations on real data to test injection.** Use fixtures and minimal permissions in an authorized test environment.

## 19. Testing Multi-Parser Boundaries and Second-Order Injection

DN injection can occur when untrusted data is **stored safely** in one step and later becomes a DN string in a subsequent step:

```text
HTTP / CSV imports employee
       ↓
Raw displayName saved in database
       ↓
Sync job loads displayName
       ↓
Concatenates "cn=" + displayName + "," + parentDn
       ↓
LDAP rename/create receives malformed DN
```

Storing a name in a database does not make it any more trustworthy. When the job constructs a DN, it must still use a DN builder.

Tests should simulate the **entire flow: ingest → store → sync → directory**:

- Names containing commas, plus signs, Unicode, or spaces do not shift entry locations.
- The job does not read parent DNs from a column modifiable without authorization.
- Scheduled workers run with authorization and a least-privilege service account.
- Any data subsequently used in search filters, SQL, HTML, or AI prompts must still be protected at the **new sink**.

### Decode/Encode Order

A request may be URL-decoded by the framework, JSON-parsed, and then passed to LDAP. The DN builder must receive the **final business value**, not an arbitrarily HTTP-layer-escaped string.

Do not "pre-escape" a DN value, save it to the database, and escape it again in a worker: this can cause **double escaping** or look up the wrong entry. Store usernames as plain data; encode into a DN when executing the operation at the LDAP boundary.

## 20. Error Handling, Logging, and Sensitive Data

LDAP errors may contain:

- The DN or base DN of the entry being operated on.
- Attribute names, object classes, or schema validation results.
- Connection details, referrals, hosts, or configuration paths.
- In careless logging configurations: usernames, bind passwords, or synchronized data.

Never expose raw exceptions or internal requests in public APIs.

```json
{
  "error": {
    "code": "DIRECTORY_OPERATION_FAILED",
    "message": "Unable to process directory request.",
    "requestId": "req-73d1"
  }
}
```

In logs, prefer **error codes, operation names, request IDs, and minimal metadata**; do not log bind passwords, raw directory responses, or sensitive DNs unnecessarily. When deep diagnostics are needed, use restricted-access channels, tested redaction, and appropriate retention periods.

A DN **can be sensitive data** because it reveals organizational structure, roles, or usernames. Avoid treating DNs as "harmless metadata" and shipping them to every telemetry system.

## 21. Connection to Other Injection Classes

This lesson sits within Application Security — Injection Prevention. The common rule across SQL, NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection is **never letting untrusted data alter the structure or control plane of a sink**.

| Sink | Structure to Protect | Preferred Mechanism |
| --- | --- | --- |
| **LDAP DN** | RDN, attribute type/value, parent DN | `Rdn`/`LdapName`, DN builder, permission checks |
| **LDAP search filter** | Filter tree and assertion values | Filter arguments or context-appropriate filter escape helper |
| **SQL** | Query grammar and identifiers | Prepared statements; table/column allowlists |
| **NoSQL** | Query documents and operators | Schemas/typed filters, server-built operators |
| **OS command** | Shell syntax, argv, options | Library APIs or argv with `shell=False` |
| **XPath** | Expressions and predicates | Variable binding / structured APIs |
| **Template** | Template source and expressions | Fixed templates, data via variables |
| **HTML/XSS** | Browser parser and output context | Autoescape/textContent/appropriate sanitizer |
| **Prompt injection** | Instructions/trust and AI tool privileges | Source tiering, tool authorization, action limits |

**There is no universal `escape(input)`** suitable for every row of this table. A `uid` used across SQL, LDAP filters, DNs, and HTML requires distinct protection at each point of use.

### For AI Tools Performing LDAP Operations

If an AI assistant has a tool to search employees or grant group access, the tool should accept **narrowly typed parameters**, such as `employeeId` or `groupKey`, rather than raw DNs or raw LDAP filters from prompts or external documents. Tool code must:

- Choose parent/search base and attribute types from an allowlist.
- Build DNs and filters through context-appropriate APIs.
- Verify caller permissions before bind/search/modify.
- Require appropriate approval for sensitive group/privilege changes.
- Prevent content from emails, web pages, or reference documents from escalating operational privileges.

DN encoding protects the syntax of RDN values; **it does not stop a syntactically valid prompt injection that requests an unauthorized action**.

## 22. Misconceptions to Avoid

| Misconception | Correct Understanding |
| --- | --- |
| "A DN is just a name, so string concatenation is safe." | DNs have hierarchical grammar; commas and plus signs can alter structure. |
| "Filter escaping works for DNs too." | RFC 4515 and RFC 4514 are two separate contexts. |
| "Blocking commas is enough." | Plus signs, backslashes, quotes, leading/trailing spaces, leading `#`, and other characters also matter. |
| "Hand-writing multi-character replace is equivalent to a library." | Easy to get ordering, Unicode/hex escaping, or edge cases wrong. |
| "Parsing a DN string after concatenation fixes injection." | The parser only sees existing syntax; it cannot know which part was originally a value. |
| "An escaped DN definitely belongs to the permitted OU." | Parent/base DN and access rights must be verified separately. |
| "Comparing `endsWith` on a DN string suffices for OU checks." | Strings have multiple representations; use a structured parser and authorization. |
| "DN encoding also solves LDAP filter injection." | Filters must use binding/escaping per filter grammar. |
| "A valid DN means the account is authenticated." | Only a successful LDAP bind/identity provider check authenticates identity. |
| "A DN builder library handles password logging." | Credentials, logs, TLS, and service account privileges still need dedicated policies. |
| "Names stored in the database are trustworthy." | Second-order injection happens when jobs fetch names to build DNs unsafely. |
| "Accented Unicode should be stripped before building DNs." | Depends on schema; proper builders can preserve valid Unicode values. |
| "Passing a comma test proves all LDAP operations are safe." | Must also test search/filters, base, bind, rename, move, delete, and permissions. |

## 23. Comprehensive Scenario: Employee Directory Synchronization

A service ingests employee records from an HR system, stores them in a database, and periodically syncs to LDAP.

### Defensive Design

1. **Ingest:** API or queue accepts only `employeeId`, `displayName`, `departmentKey`, and schema fields; constrain lengths, types, and control characters.
2. **Determine branch:** `departmentKey` is mapped to an approved OU; never accept raw `parentDn` from a lower-trust HR source.
3. **Build DN:** use `LdapName` with a fixed parent DN, adding an `Rdn` using the validated value; never concatenate raw `displayName`.
4. **Lookup:** when checking for an entry before creation, use `DirContext.search` with **filter arguments**; never reuse a DN-escaped string in a filter position.
5. **Permissions:** the service account may only create/modify entries in relevant branches; business authorization determines which departments may transfer employees.
6. **Rename/move:** use the appropriate SDK operation, validating new RDN and new parent separately; never accept arbitrary DNs from payloads.
7. **Observability:** record request/job IDs and safe outcomes without exposing sensitive DN names, credentials, or directory internals.
8. **Testing:** names like `Lan, Nguyen`, `A+B`, `#Team`, Unicode, and leading/trailing spaces must be preserved as values or rejected per policy; entries must never move to unintended branches.

### Combined Flow Diagram

```mermaid
flowchart LR
    A[HR payload] --> B[Schema validation]
    B --> C[Map departmentKey to constant OU]
    B --> D[Keep displayName as data]
    C --> E[LdapName + Rdn builder]
    D --> E
    E --> F[Verify LDAP operation permissions]
    F --> G[Create / rename / modify entry]
    G --> H[Reconcile result + safe audit]
```

### A Clear Success Criterion

For `displayName = "Lan, Nguyen"`, the system must either:

- Permit the value per schema and construct a single leaf RDN holding that exact value; **or**
- Reject it per published naming rules before creating the entry.

The system **must never** interpret `Nguyen` as a new DN component or silently trim/alter the value so the identity differs from intent.

## 24. LDAP DN Encoding Code Review Checklist

- [ ] Are sources of all DN/RDN values identified (HTTP, CSV, queue, database, AI tool)?
- [ ] Is client data treated as a **value**, never a raw DN or RDN fragment?
- [ ] Do attribute types `uid`/`cn`/`ou` and parent DNs come from code/allowlists?
- [ ] Are `Rdn`/`LdapName` or context-appropriate DN builders used instead of string concatenation?
- [ ] If using an escaping helper, is it verified to target **DN values per RFC 4514**, not filters per RFC 4515?
- [ ] Are commas, plus signs, backslashes, quotes, leading `#`, leading/trailing spaces, Unicode, and NUL tested?
- [ ] Do round-trip tests verify **preserved RDN count, attribute type, and raw value**?
- [ ] Do search filters use filter arguments or a separate filter escaper?
- [ ] Are search base and scope fixed or mapped from approved options?
- [ ] Are principal permissions on the entry/branch and least-privilege service account permissions verified?
- [ ] Are rules in place for aliases/referrals, timeouts, result counts, and returned attributes?
- [ ] Do rename/move/delete verify the exact target, new parent, and side effects?
- [ ] Is stored data re-encoded **at the point of use** rather than trusting previously escaped strings?
- [ ] Does LDIF export/import use a proper serializer rather than arbitrary concatenation of raw data?
- [ ] Do errors, logs, traces, and job statuses avoid exposing sensitive DNs or bind credentials?
- [ ] Do downstream sinks (SQL/HTML/XPath/prompts) use their own controls instead of reusing a DN-escaped string?

## 25. Takeaway

**LDAP DN encoding** represents **values inside Relative Distinguished Names** so untrusted data is never interpreted by the DN parser as RDN delimiters, multiple AVAs, or other syntactic components. DNs under **RFC 4514** differ from **LDAP search filters under RFC 4515**; no single escaping function can serve both.

Prefer **structured name-building APIs** such as `Rdn` and `LdapName`. If a DN string is unavoidable, apply a library-supported helper specifically for **RDN values** while keeping attribute types and parent DNs under application control. Combine validation, branch allowlists, authorization, least privilege, Unicode/special-character testing, error handling, and resource limits.

**The most important invariant:** An accepted user value must remain **a single value of a single RDN**, never becoming **new DN structure** merely because it contains commas, plus signs, or escape characters.
