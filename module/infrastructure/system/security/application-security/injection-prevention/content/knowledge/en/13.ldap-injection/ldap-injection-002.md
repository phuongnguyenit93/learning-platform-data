# LDAP Filter Encoding: Safely Encoding Values to Prevent LDAP Injection

> **Chapter:** LDAP injection  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Topic:** LDAP filter encoding – representing user-supplied values in LDAP search filters per RFC 4515 so values are not interpreted as delimiters, operators, or filter expressions.

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain what **LDAP injection** is, why it can occur even when an application does not use SQL, and why filter strings must be constructed carefully.
2. Distinguish the **LDAP filter structure** controlled by the application from the **assertion value** supplied by the user.
3. Apply **RFC 4515** escaping rules for `*`, `(`, `)`, backslash (`\`), and the NUL byte; understand UTF-8 handling.
4. Distinguish **LDAP filter escaping (RFC 4515)** from **LDAP distinguished name/RDN escaping (RFC 4514)**; never use the two mechanisms interchangeably.
5. Use safe APIs: **JNDI search with filter arguments** in Java or `escape_filter_chars` from the `ldap3` library in Python.
6. Design equality, presence, substring, and AND/OR filters using **fixed structure and escaped values**.
7. Combine encoding with schema validation, search scope, resource limits, authentication/authorization, TLS, and end-to-end testing.

## 1. What Are LDAP and Search Filters?

**LDAP (Lightweight Directory Access Protocol)** is a protocol for accessing and manipulating directory services. Applications can use LDAP to look up employees, groups, user attributes, organizational structures, or support a step in the login flow.

Each entry in a directory has a **DN (Distinguished Name)** and attributes such as `uid`, `cn`, `mail`, and `memberOf`. An LDAP query typically includes:

- **Base DN**: the starting location for the search, e.g., `ou=people,dc=example,dc=com`.
- **Search scope**: base entry only, one level, or the entire subtree.
- **Search filter**: the condition selecting entries.
- **List of attributes to return** along with time/count limits.

Example filter matching entries with `objectClass` equal to `person` and `uid` exactly equal to `mai`:

```text
(&(objectClass=person)(uid=mai))
```

Reading the structure:

- `(& ... )`: AND across sub-filters.
- `(objectClass=person)`: attribute condition.
- `(uid=mai)`: compares `uid` against the value `mai`.

In an application, `uid` may come from a request. If the backend concatenates the uncontrolled value directly into the filter, LDAP may interpret it as **part of the query syntax** rather than data.

### The Hazard Lies at the Data/Syntax Boundary

```mermaid
flowchart TD
    A["Input from URL / body / SSO / file"] --> P["Parse and validation"]
    P --> F{"How is the LDAP filter built?"}
    F -->|Concatenate input directly| U["Input may become an operator / delimiter"]
    U --> R["Filter changes meaning or fails syntax"]
    F -->|Bind or RFC 4515 escape| S["Server-controlled filter structure"]
    S --> D["LDAP search with restricted scope and privileges"]
    D --> X["Verify results / authorization"]
```

**LDAP filter encoding** is one control that keeps values in the role of data. It does not by itself guarantee that the base DN, attribute names, scope, and permissions on entries are correct.

## 2. How Does LDAP Injection Arise?

Suppose an API accepts a username and looks up an entry:

```java
// UNSAFE: input is concatenated directly into the filter.
String filter =
    "(&(objectClass=person)(uid=" + userInput + "))";

NamingEnumeration<SearchResult> results =
    context.search(BASE_DN, filter, controls);
```

When `userInput = "mai"`, the filter looks right:

```text
(&(objectClass=person)(uid=mai))
```

However, LDAP search filters have their own syntax. A value containing an asterisk `*`, parentheses, or escape characters can alter the meaning if concatenated verbatim into the filter.

A minimal example:

```text
Exact value user wants to find: *
Directly concatenated filter:     (uid=*)
LDAP meaning:                     the uid attribute exists
Filter to match literal *:        (uid=\2a)
LDAP meaning:                     uid value equals the * character
```

In RFC 4515, `(uid=*)` is a **presence filter**—selecting entries that possess a `uid` attribute, not an equality filter for an asterisk. For an application intending to find a user whose `uid` equals `*` (if the system actually permits that value), the asterisk in the **assertion value** must be escaped.

Strings containing `(`, `)`, and `\` can cause parse errors or affect the filter tree if concatenated improperly. Not every unusual string yields a valid filter or leads to exploitation; the outcome depends on the surrounding structure, parser, connection account permissions, and how the application consumes results. **The core vulnerability is that the application let input determine part of the query language.**

### Potential Impacts

- **Expanded result scope:** the filter returns more entries than intended.
- **Wrong login/authorization decisions:** the application treats the first matching entry as an authenticated user instead of validating identity and a valid secret.
- **Directory information disclosure:** the application returns sensitive attributes of entries outside the authorized scope.
- **Errors/DoS:** invalid or overly complex filters trigger errors, high CPU usage, or search timeouts.
- **Abuse of service account privileges:** if the LDAP connection holds broad privileges, a manipulated query can reach data that should never be exposed.

Concrete impact also depends on directory server configuration, ACLs, search limits, data structure, and downstream application logic.

## 3. Basic LDAP Filter Structure

Filter strings in LDAP are specified in **RFC 4515**. Some common patterns:

| Filter Syntax | Meaning |
|---|---|
| `(uid=mai)` | Equality: `uid` equals `mai`. |
| `(uid=*)` | Presence: has the `uid` attribute. |
| `(cn=Mai*)` | Substring: `cn` starts with `Mai`. |
| `(cn=*Mai*)` | Substring: `cn` contains `Mai`. |
| `(age>=18)` | Greater-than-or-equal condition per the attribute's matching rule. |
| `(&(objectClass=person)(uid=mai))` | AND between two filters. |
| `(|(uid=mai)(mail=mai@example.test))` | OR between two filters. |
| `(!(status=disabled))` | NOT of a condition. |

The symbols in these strings are **filter syntax** established by the query author. In particular, `&`, `|`, and `!` act as operators **in the appropriate structural positions**—not every occurrence inside a value string automatically acts as an operator.

A syntactically valid filter also does not mean it is **business-authorized**. For example, a server might fix the user filter with `(objectClass=person)` while forgetting to restrict the organizational unit/tenant; even with proper encoding, unauthorized data can still be returned.

### Structure Must Remain Under Server Control

On an endpoint that only permits lookup by `uid`, the server should keep a fixed filter expression:

```text
(&(objectClass=person)(uid=<ESCAPED_VALUE>))
```

If the product allows searching by `uid` *or* `mail`, the attribute name must come from an **enum/allowlist**, never verbatim from the client. AND/OR expressions must likewise be built using **application-defined structure**, rather than accepting a whole filter string as free-form input.

## 4. RFC 4515 LDAP Filter Encoding Rules

The most important topic in this lesson is how to represent an **assertion value** inside an LDAP search filter string.

RFC 4515 uses a **backslash + two hexadecimal digits** form to escape an **octet** (byte):

```text
\HH
```

Where `HH` is two hex digits. When constructing a filter string, at minimum the following special characters/bytes must be escaped:

| Input Value | Character/Byte Code | Representation in Filter Value |
|---|---|---|
| `*` | 0x2A | `\2a` |
| `(` | 0x28 | `\28` |
| `)` | 0x29 | `\29` |
| `\` | 0x5C | `\5c` |
| NUL | 0x00 | `\00` |

These characters must not be placed verbatim into an **assertion value filter string** in a way that alters syntax. Use proper escaping to represent the **literal character values**, rather than simply stripping them.

### 4.1. Example with Asterisk

Suppose the application needs to search for the literal value `dev*ops`:

```text
Data value:       dev*ops
Escaped value:    dev\2aops
Complete filter:  (uid=dev\2aops)
```

This filter searches for a `uid` value containing a **literal asterisk**. Concatenating raw `dev*ops` into the filter turns it into **substring matching** with a wildcard, altering the search semantics.

### 4.2. Example with Parentheses

```text
Data value:       team(blue)
Escaped value:    team\28blue\29
Complete filter:  (cn=team\28blue\29)
```

The data still preserves `(` and `)` after the directory evaluates the filter string; encoding here protects the query context without losing content.

### 4.3. Example with Backslash

```text
Data value:       corp\dev
Escaped value:    corp\5cdev
Complete filter:  (uid=corp\5cdev)
```

This represents a literal backslash in the value, not an intentional control escape sequence.

### 4.4. NUL and Special Bytes

NUL has byte value `0x00` and must be represented as `\00` inside a filter string. Some languages/runtimes can hold NUL inside strings, whereas downstream systems may handle NUL differently. Therefore, in addition to escaping, the business schema may **reject NUL** if `uid`/`mail` does not permit it.

Do not inject NUL into search strings on real systems just to "test injection resistance"; use unit/integration tests in an authorized environment and ensure parsers do not truncate strings unexpectedly.

## 5. UTF-8 and the Difference Between Character Escaping and Octet Escaping

RFC 4515 defines filter string syntax in **UTF-8**. Two cases must be distinguished:

1. A valid Unicode string containing characters such as `Đ`, `ô`, or `é` can be placed into a filter string as **valid UTF-8** (it is not mandatory to escape all non-ASCII characters).
2. If you need to represent a specific octet with an escape, you must use `\HH` per **byte**. For a multi-byte UTF-8 Unicode character, if you choose to escape all its bytes, you must escape **each byte**, not write a Unicode code point like `\uXXXX` in an LDAP filter.

Example with `é` (U+00E9), whose UTF-8 representation consists of two bytes `C3 A9`:

```text
Unicode value:            é
UTF-8 bytes (hex):        C3 A9
LDAP filter value UTF-8:  é
Or octet-escaped:         \c3\a9
```

This is **not** JavaScript/JSON `\u00e9` syntax. In an LDAP filter string, `\c3\a9` represents two UTF-8 bytes; this distinction matters when code uses byte-oriented APIs or writes a custom encoder.

### Unicode Situations to Watch For

- **Do not automatically convert all strings to ASCII** or strip Vietnamese diacritics if the business requirement needs exact name matching.
- **Unicode normalization** such as NFC can be useful for usernames/emails under a specific policy, but RFC 4515 escaping **does not perform** normalization automatically. If storage and search apply different policies, queries may fail to match.
- **Invalid Unicode:** runtimes may contain lone UTF-16 surrogates or invalid UTF-8 byte sequences. Reject or convert them per an explicit contract before constructing the filter; do not let layers silently substitute characters inconsistently.
- **Double escaping:** if an already-escaped value is escaped a second time, searches may match literal `\2a` instead of `*`. Encode **exactly once at the filter construction point**, on data values that have not yet been turned into syntax.

**Rule:** escape according to **LDAP filter string** rules, on data already parsed into valid values, then send through a properly configured library and connection.

## 6. Important: LDAP Filter Escaping Differs from LDAP DN Escaping

This is one of the most common mistakes in LDAP programming.

**LDAP search filters** (RFC 4515) and **Distinguished Names (DNs)** (RFC 4514) are **two different syntactic contexts** that use different escaping rules.

| Case | Example | Appropriate Rule |
|---|---|---|
| Filter value `(uid=...)` | `(uid=dev\2aops)` | LDAP filter escaping – RFC 4515. |
| RDN component of a DN | `cn=Mai\, An,ou=people,dc=example,dc=com` | DN/RDN escaping – RFC 4514. |
| Value stored in database | `dev*ops` | Store per schema; do not pre-store as filter syntax. |
| String rendered to HTML | `dev*ops` | Output encoding for HTML context, not LDAP encoding. |

In a DN, characters such as commas, plus signs, special leading/trailing characters in an RDN, and several other cases have their own rules. In a filter assertion value, `*` and parentheses are the primary special cases.

### Java Example Building a Separate RDN

If an application genuinely needs to construct a DN from a validated `uid`, use a dedicated API:

```java
import javax.naming.ldap.Rdn;

// new Rdn automatically escapes the RDN value according to DN rules.
String relativeDn = new Rdn("uid", verifiedUid).toString();

String fullDn =
    relativeDn + ",ou=people,dc=example,dc=com";
```

In this example, the base DN is decided by the application; never let the client specify an arbitrary suffix. If the application only needs to **find a user**, the right approach is usually searching via a **filter** with bound/escaped values rather than guessing a DN from an untrusted username.

**Do not use a DN-escaping function to build filter values, and do not use a filter-escaping function to build DNs.** The two functions may look similarly named in a library, but they protect different parsers.

## 7. Java JNDI: Use Filter Arguments Instead of String Concatenation

Java JNDI provides a search API supporting a **filter expression** and an **array of filter arguments**. With this API, the library takes responsibility for substituting `{0}`, `{1}` placeholders with safely represented filter values.

This should be preferred over writing a custom encoder whenever the library/provider properly supports the API.

### 7.1. Example Searching by `uid`

```java
import javax.naming.NamingEnumeration;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

public final class DirectoryLookup {
    private static final String PEOPLE_BASE =
        "ou=people,dc=example,dc=com";

    public static void findPeopleByUid(
        DirContext ctx,
        String uid
    ) throws Exception {
        // Business validation before calling, e.g., length and type.
        if (uid == null || uid.isBlank() || uid.length() > 64) {
            throw new IllegalArgumentException("Invalid uid");
        }

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setCountLimit(20);
        controls.setTimeLimit(3000);
        controls.setReturningAttributes(
            new String[] {"uid", "cn", "mail"}
        );

        String filter =
            "(&(objectClass=person)(uid={0}))";

        // JNDI filterArgs handles value representation per filter syntax.
        NamingEnumeration<SearchResult> results = ctx.search(
            PEOPLE_BASE,
            filter,
            new Object[] {uid},
            controls
        );

        try {
            while (results.hasMore()) {
                SearchResult entry = results.next();
                // Use only allowed fields; enforce authorization.
                // Do not log sensitive information.
            }
        } finally {
            results.close();
        }
    }
}
```

**Why is this example safer than string concatenation?**

- The filter expression has a **fixed structure**: `(&(objectClass=person)(uid={0}))`.
- `uid` is passed via a **parameter array** rather than inserted verbatim into the filter.
- The base DN and returned attributes list are controlled by the application.
- `SearchControls` limits the scope, result count, and execution time.
- The value is validated against a dedicated contract; JNDI escaping does not automatically verify `uid` length or authorization.

**Note:** `DirContext`/provider must be configured with a secure LDAP connection and a least-privilege account; this snippet only illustrates the search portion. Provider behavior, referral policy, TLS, and error handling must be tested against the system's real directory.

### 7.2. Multi-Value OR Filter

If an API allows lookup by `uid` or email:

```java
String filter =
    "(&(objectClass=person)(|(uid={0})(mail={1})))";

NamingEnumeration<SearchResult> results = ctx.search(
    PEOPLE_BASE,
    filter,
    new Object[] {verifiedUid, verifiedEmail},
    controls
);
```

Both values are passed separately; `|` and the field names belong to the **server-controlled structure**. You must define whether both values may be empty, whether exactly one is required, and how results are authorized.

If only one of the two fields may be searched at a time, pick **one of two fixed filter expressions** after validating the `searchBy` enum; never let the client supply the attribute name.

## 8. Python ldap3: `escape_filter_chars` for Assertion Values

With the `ldap3` library in Python, you can use `escape_filter_chars` to escape special characters inside a filter value.

```python
from ldap3 import SUBTREE
from ldap3.utils.conv import escape_filter_chars

PEOPLE_BASE = "ou=people,dc=example,dc=com"

def lookup_by_uid(conn, raw_uid: object) -> list[dict]:
    if not isinstance(raw_uid, str):
        raise ValueError("uid must be a string")
    if not 1 <= len(raw_uid) <= 64:
        raise ValueError("uid is outside allowed length")

    escaped_uid = escape_filter_chars(raw_uid)

    # Only the assertion value varies.
    ldap_filter = (
        "(&(objectClass=person)(uid=" + escaped_uid + "))"
    )

    ok = conn.search(
        search_base=PEOPLE_BASE,
        search_filter=ldap_filter,
        search_scope=SUBTREE,
        attributes=["uid", "cn", "mail"],
        size_limit=20,
        time_limit=3,
    )

    if not ok:
        # Classify errors per actual library result.
        return []

    # Each response must pass dedicated authorization and output policies.
    return [entry.entry_attributes_as_dict for entry in conn.entries]
```

This example assumes `conn` has already connected/bound successfully to the directory over an appropriate transport. Do not treat `conn.search` returning `False` as proof of "not found" in every situation: distinguish timeouts, permission failures, referrals, and returned error codes. Returning `[]` here only illustrates result flow; real applications should handle directory errors per policy and avoid swallowing authentication/connection errors as empty results.

### Searching by Prefix

If a business feature genuinely allows searching for `cn` starting with a string, the **wildcard should be appended by code** after the escaped value:

```python
def build_cn_prefix_filter(raw_prefix: str) -> str:
    if not isinstance(raw_prefix, str):
        raise ValueError("prefix must be a string")
    if not 1 <= len(raw_prefix) <= 40:
        raise ValueError("Invalid prefix")

    safe_prefix = escape_filter_chars(raw_prefix)

    # Trailing * is syntax intentionally added by the server.
    return "(cn=" + safe_prefix + "*)"
```

For example, if the user enters `Ma*`, their asterisk is escaped as data; the trailing asterisk placed by the server is the permitted wildcard. Avoid empty prefixes because `(cn=*)` becomes a presence filter and can trigger an unexpectedly broad query.

Apply rate limiting, result limits, and time limits: substring/prefix searches can be very expensive on large LDAP trees or unindexed attributes.

### Do Not Mix Library Encode Functions

LDAP libraries often expose similar-looking functions:

- `escape_filter_chars(...)`: for **assertion values in LDAP search filters**.
- DN/RDN escape functions: for **Distinguished Name components**.

Never use DN escaping to construct `(uid=...)`; never use filter escaping to assemble a DN string.

## 9. Writing a Custom Filter Encoder When Truly Necessary: TypeScript Illustration

**Prefer a trusted LDAP library** with a bind API or filter-escaping function. However, reading a small algorithm helps clarify exactly which bytes must be protected and how to test inputs.

The snippet below illustrates escaping a **Unicode-valid JavaScript string** for RFC 4515 syntax. It is not meant to parse full LDAP filters and does not replace integration testing against an LDAP server.

```ts
function escapeLdapFilterValue(value: unknown): string {
  if (typeof value !== "string") {
    throw new TypeError("LDAP filter value must be a string");
  }

  // Reject lone UTF-16 surrogates; valid non-BMP characters
  // are iterated via for...of as surrogate pairs.
  for (const scalar of value) {
    if (scalar.length === 1) {
      const code = scalar.charCodeAt(0);
      if (code >= 0xd800 && code <= 0xdfff) {
        throw new TypeError("Invalid Unicode string");
      }
    }
  }

  return value.replace(/[\x00()*\\]/g, (char) => {
    switch (char) {
      case "\x00": return "\\00";
      case "*":    return "\\2a";
      case "(":    return "\\28";
      case ")":    return "\\29";
      case "\\":   return "\\5c";
      default:     throw new Error("Unexpected character");
    }
  });
}

// Field name and filter structure are both fixed by the application.
function uidEqualityFilter(uid: string): string {
  if (uid.length < 1 || uid.length > 64) {
    throw new Error("Invalid uid");
  }
  return "(uid=" + escapeLdapFilterValue(uid) + ")";
}
```

**Limitations of this pattern:**

- It accepts a **valid Unicode string**, escapes the five special characters/bytes, and leaves other Unicode characters to be transmitted as UTF-8. For **raw byte** data or invalid strings, an encoder adhering to RFC 4515 octet rules is needed rather than silently replacing invalid characters.
- Escaping does not check whether `uid` conforms to the alphabet, format, or attributes actually supported by the directory.
- This function must only be called at the **assertion value position**, not to escape an entire filter expression, attribute name, or DN.
- Do not **double escape**. A persistently stored value should remain in its raw/business-canonical form; escape at filter construction time.
- Whenever a library supports binding/escaping, use and test that library rather than maintaining inconsistent custom encoders.

### Unit Test Cases for the Encoder

```ts
import { strict as assert } from "node:assert";

assert.equal(escapeLdapFilterValue("mai"), "mai");
assert.equal(escapeLdapFilterValue("*"), "\\2a");
assert.equal(escapeLdapFilterValue("a(b)"), "a\\28b\\29");
assert.equal(escapeLdapFilterValue("corp\\dev"), "corp\\5cdev");
assert.equal(escapeLdapFilterValue("\x00"), "\\00");
assert.equal(escapeLdapFilterValue("Đặng"), "Đặng");

assert.equal(uidEqualityFilter("*"), "(uid=\\2a)");
assert.throws(() => escapeLdapFilterValue({ $ne: null }));
assert.throws(() => escapeLdapFilterValue("\ud800"));
```

These tests verify **filter value string construction**. You must also test **actual search behavior**: literal asterisks must not turn into presence/substring matches; users must not alter filter structure; and other LDAP objects/attributes must not be read without authorization.

## 10. Equality, Presence, and Substring: Do Not Conflate Them

This is a specific group of bugs involving asterisks.

### 10.1. Equality with User-Entered Data

Goal: find a `uid` equal to the exact string `alice*`.

```text
Input value:               alice*
Escaped assertion value:   alice\2a
Filter:                    (uid=alice\2a)
```

An asterisk from input **must not** act as a wildcard.

### 10.2. Application-Decided Presence Filter

Goal: find all entries having the `mail` attribute:

```text
(mail=*)
```

This is a server-decided query feature; it must not be triggered because a user entered `*` into an email field.

### 10.3. Intentional Prefix Search

Goal: find names starting with `Mai`:

```text
(cn=Mai*)
```

In the application, escape the user-supplied prefix, then append the code-owned wildcard. For a prefix containing a literal asterisk, such as `Ma*`, the result is:

```text
(cn=Ma\2a*)
```

Meaning: starts with literal `Ma*`, followed by any other characters. This differs from concatenating raw input into `(cn=Ma**)` where both asterisks are interpreted as wildcards.

### 10.4. Avoid Falling Back from Equality to "Broad" Search

If an endpoint searches for a user by email to reset a password, **do not** automatically fall back to a substring match when no exact result is found. Doing so can return multiple people and lead to choosing the wrong entry. For sensitive flows like identification and authentication, use equality with a consistently canonicalized key/identifier and verify the expected result count.

## 11. Dynamic Filter Structure: Handling AND, OR, and Multiple Attributes

An employee directory API may accept `department`, `status`, and a `searchBy` option. Values may vary, but the **logical structure** must be determined by the server.

### 11.1. Unsafe Patterns

```java
// Unsafe: client is allowed to send an entire LDAP expression.
String filter = request.getParameter("filter");
context.search(BASE_DN, filter, controls);
```

This pattern turns the endpoint into a generic LDAP query interface. If the product goal is merely to find employees in a department, this behavior exceeds requirements, can leak fields, and increases search cost.

Another dangerous variant:

```java
String attribute = request.getParameter("field");
String value = request.getParameter("value");

// Escaping only the value is insufficient when attribute is still raw input.
String filter =
    "(" + attribute + "=" + escapeFilterValue(value) + ")";
```

Attribute names occupy a **syntactic position**, not an assertion value position. Select them from an allowlist, or construct completely fixed filters for each purpose.

### 11.2. Selecting Fixed-Structure Filters

```java
String filter;
Object[] args;

switch (searchBy) {
    case UID:
        filter = "(&(objectClass=person)(uid={0}))";
        args = new Object[] {value};
        break;

    case EMAIL:
        filter = "(&(objectClass=person)(mail={0}))";
        args = new Object[] {value};
        break;

    default:
        throw new IllegalArgumentException("Unsupported search mode");
}

NamingEnumeration<SearchResult> results =
    context.search(PEOPLE_BASE, filter, args, controls);
```

Here `searchBy` is an enum parsed per contract and does not accept arbitrary attribute names; the filter structure has only two application-defined options.

### 11.3. Bounding Complexity

For a multi-condition filter, avoid accepting an arbitrary JSON tree and converting it unrestrictedly into `(& ... )`/`(| ... )`.

If a product requires an advanced search DSL:

- Define the **searchable fields** and which operators are permitted per field.
- Bound the **condition count, AND/OR/NOT nesting depth, value length, result count, and duration**.
- Escape each **assertion value** per RFC 4515 and generate parentheses/operators from a server-side builder.
- Always attach **mandatory scope conditions** such as organizational unit, objectClass, and visibility policies.
- Never allow an arbitrary OR branch to bypass protective conditions; construct the tree explicitly so mandatory scope wraps every branch.

A syntactically valid filter can still fail authorization if its assembled structure omits scope constraints.

## 12. Validation, Normalization, and Filter Encoding Have Distinct Roles

An application might define `uid` as consisting solely of Latin letters, digits, dots, underscores, and hyphens, 1–64 characters long. Validation can then **reject** `*` because it falls outside the business value domain.

However, do not conclude that "regex validation prevents LDAP injection in all cases." Fields like `cn`, `description`, `mail`, company names, or display names can contain many valid Unicode characters and punctuation. Escaping must still be present at filter construction time.

| Control | Purpose | Does It Replace Filter Escaping? |
|---|---|---|
| Runtime type validation | Ensures field is a string, not object/array/null | No. |
| `uid` format allowlist | Accepts only identifiers in the published domain | A good restriction layer, but escaping remains the sink rule. |
| Unicode normalization | Represents logical identifiers consistently per storage/search policy | No. |
| RFC 4515 escaping | Prevents values from becoming LDAP filter syntax | This is the filter-context protection mechanism. |
| DN/RDN escaping | Prevents values from becoming DN syntax | No, different context. |
| TLS | Protects transport and server identity when certificates are properly verified | No. |
| Authorization | Determines which entries the caller may view/modify | No. |

### Recommended Processing Order

```mermaid
flowchart LR
    A["Raw input"] --> B["Parse once per protocol"]
    B --> C["Type/schema/length validation"]
    C --> N["Business normalization if any"]
    N --> F["Bind/escape at LDAP filter value position"]
    F --> Q["Search with fixed base/scope/attributes"]
    Q --> R["Check permissions and return minimal results"]
```

If the application normalizes Unicode or case-folds usernames itself, it must align with how the directory stores and matches attributes. LDAP matching rules can have specific behaviors (e.g., case-sensitive or case-insensitive depending on the attribute). Escaping **does not determine** that matching rule.

**Never decode or unescape again after constructing the filter**, as doing so can reintroduce special syntax before the string reaches the LDAP parser.

## 13. Safe Search Is Not Enough for Authentication and Authorization

A system can look up the right entry with a safe filter and still be vulnerable if it treats "account found" as "logged in."

### 13.1. Distinguish Lookup from Authentication

- **Lookup:** finding the DN/entry matching an identifier.
- **Authentication:** verifying the user knows a secret or holds valid credentials.
- **Authorization:** deciding which resources/actions the authenticated identity is allowed to access.

If an application uses LDAP for login, the standard model is:

1. Validate the identifier and password (at minimum check types, lengths, and **disallow empty passwords**).
2. Use a least-privilege lookup account with a bound/escaped filter to identify **exactly one** candidate DN within the permitted scope.
3. Attempt an **LDAP bind** with the user's credentials over a secure connection and verify bind success using the library's mechanism.
4. Map the identity to an internal user and apply MFA/authorization and application session policy if applicable.

**Never compare plaintext passwords by concatenating the password into an LDAP filter**; a filter lookup is not proof of a valid password. Some LDAP servers exhibit special behavior for anonymous/unauthenticated binds with empty passwords, so code must handle this strictly and not treat "bind returned no error" as sufficient unless identity was properly established.

### 13.2. Service Account Privileges and Attribute Lists

The account used by the application for searching should have **least privilege**, reading only required OUs/attributes. Do not use a directory administrator account for every lookup API.

Restrict:

- Base DN to the region/tenant being searched.
- Search scope appropriately: `ONELEVEL_SCOPE` when only one level is needed; avoid unnecessarily broad `SUBTREE_SCOPE`.
- Returned attributes list such as `uid`, `cn`, `mail`; do not fetch all attributes when unnecessary.
- Result size, duration, and query frequency; network timeouts and application-level quotas.
- Referral/alias chasing and directory access outside the defined security policy boundary.

Even with a properly escaped filter, a broad search or an LDAP account able to read many OUs can still leak data if the application does not enforce authorization on the results.

### 13.3. TLS and Certificates

Use LDAPS or StartTLS as supported by server/client configuration, verifying certificates and hostnames. Never "temporarily disable TLS verification" to work around connection errors. Passwords, authentication DNs, and sensitive directory data must not travel over unprotected connections.

TLS mitigates certain in-transit risks, but **does not replace** escaping, validation, or authorization.

## 14. LDAP Filter Encoding and Other Injection Types

This lesson sits within the broader injection-prevention module. LDAP injection shares root causes with other injection types, yet **does not share a single escape set**.

| Data Destination | Interpreted Language/Syntax | Primary Control |
|---|---|---|
| LDAP search filter | RFC 4515 filter assertion value and filter tree | RFC 4515 bind/filter escaping; fixed structure and attribute allowlist. |
| LDAP DN | RFC 4514 Distinguished Name | Dedicated DN/RDN builder and DN escaping. |
| SQL | SQL text/parameters | Prepared statements and value binding, identifier allowlist. |
| NoSQL | JSON/BSON query operators/DSL | Strict typed schemas, server-built queries, operator control. |
| OS command | Shell grammar / argument parser | Avoid shell, separate API arguments, control options/paths. |
| XPath | XPath expression | Variable/parameter binding, fixed expressions. |
| Template | Template source/expression | Do not compile input into templates; sandbox when needed. |
| HTML/XSS | HTML/DOM/JS context | Context-appropriate output encoding, text nodes, sanitizer when needed. |
| AI Prompt | Natural language in untrusted content | Maintain instruction/data boundaries and tool permissions. |

For example: a `cn` value read from LDAP may be safe inside a filter **yet unsafe if placed directly into `innerHTML`**. When passing LDAP data to SQL, bind SQL parameters; when rendering to HTML, render as text or encode for the context.

This is the principle of **defense at the sink**: data never becomes "trusted forever" merely because it passed through an encoder elsewhere.

## 15. Common Mistakes

### 15.1. Blacklisting Asterisks or Parentheses Instead of Escaping

Blocking every `*` or `(` can corrupt valid display data. If a field truly only permits ASCII usernames, you can validate via an allowlist; however, to protect the **filter context**, still use binding/escaping.

### 15.2. Escaping the Entire Filter String

Do not apply `escape_filter_chars` to the entire `"(&(objectClass=person)(uid=...))"`, because you will turn the required parentheses and operators into data characters. **Only escape assertion values from external sources**, then combine them with fixed structure.

### 15.3. Using DN Escaping for Filter Values

The two contexts have different special characters. Misusing them can yield broken filters or leave meaningful characters unescaped. Function names should identify the target syntax, not merely say "LDAP escape."

### 15.4. Escaping on the Frontend and Trusting the Client

Clients can bypass the UI, tamper with requests, or call the API directly. The backend must validate and encode/bind at the sink. Do not rely on minified JavaScript, obscure endpoint names, or Base64.

### 15.5. Double Escaping, Then Manually Unescaping

If data is stored in already-escaped form and escaped again during search, the system may erroneously search for a literal string like `\2a`. If code manually unescapes before sending, it may restore an asterisk to operator semantics. Store data in its raw/business-canonical form and escape exactly once when constructing the filter.

### 15.6. Assuming a Valid Filter Means the User Is Authorized

`(uid=mai)` may match the right entry, yet the API might not be permitted to return `memberOf`, phone numbers, or organizational data. Restrict attributes and verify permissions by identity/group/scope.

### 15.7. Accepting Arbitrary Base DN or Attribute from Requests

Even when values are escaped, letting the client pick `search_base`, `search_scope`, or attribute names still lets the query read unintended data. These structural elements must be fixed by the application or mapped from an allowlisted choice with authorization.

### 15.8. Re-injecting Stored Values into Unsafe Filters

A previously stored `displayName` or value received via webhook remains external data from a security perspective. When used in a filter in a later job, re-bind/re-escape it for the current context to prevent **second-order injection**.

### 15.9. Judging Security Only by HTTP 200/400

An API might return an error after already executing an overly broad search, logging numerous entries, or triggering side effects. Testing must observe the **final filter, number of entries read, attributes used, and side effects**, not just the status code.

## 16. Testing LDAP Filter Encoding

The goal is not to hunt for a few "dangerous" strings, but to prove **structural invariance**: changing a client-supplied assertion value must never alter the filter tree, attribute names, or server-selected scope conditions.

### Testing Matrix

| Test Group | Input | Expectation |
|---|---|---|
| Normal value | `mai` | Exact equality filter, accurate result. |
| Literal asterisk | `*` | Produces `\2a` in assertion value; does **not** create an unintended presence filter. |
| Mid-value asterisk | `dev*ops` | `dev\2aops`; does not accidentally create a substring filter. |
| Parentheses | `team(blue)` | `team\28blue\29`; filter tree unchanged. |
| Backslash | `corp\dev` | `corp\5cdev`. |
| NUL | NUL byte in input | Escaped as `\00` or rejected by validation per schema. |
| Valid Unicode | `Đặng`, `é`, emoji | Searched/escaped consistently with UTF-8 and matching rules. |
| Invalid Unicode | Lone surrogate or corrupt bytes | Rejected/normalized per policy; never silently alters data. |
| Empty value | `""` | Rejected if `uid`/prefix is required; never becomes an accidental presence filter. |
| Oversized value | Above endpoint threshold | Rejected before search. |
| Wrong type | Array/object/null instead of string | Rejected by runtime validation. |
| Duplicate keys | Two `uid` values in query | Parsing layer follows consistent rules; never picks arbitrarily. |
| Dynamic field/attribute | Client requests disallowed field | Rejected by allowlist. |
| Prefix search | `Ma*` as prefix | Client's `*` is literal; only server-added wildcard takes effect. |
| Out-of-OU access | Entry in unauthorized area | Excluded by search scope or rejected by authorization. |
| OR filter | Search by `uid` or email | All values bound/escaped; mandatory AND scope preserved. |
| Large directory | Common prefix, many entries | Count limit, time limit, rate limit, and pagination follow policy. |
| Referral/alias | Directory returns out-of-scope referral | Client obeys policy; never accesses untrusted servers automatically. |
| Login | Empty password, ambiguous DN, or multiple matches | Not treated as authenticated; results handled safely. |
| HTML-rendered results | `cn` containing HTML characters | Output-encoded or text-rendered per context. |

### Unit-Testing a Standalone Encoder

For the TypeScript example above, compare output strings **byte-for-byte** or as escaped text:

```text
raw:       *
escaped:   \2a

raw:       a(b)
escaped:   a\28b\29

raw:       corp\dev
escaped:   corp\5cdev
```

These tests are useful, yet **do not prove** the entire query is safe. A developer might encode a value properly while still concatenating raw `attribute`, `baseDN`, or another client-supplied filter fragment.

### Integration Testing on a Test Directory

1. Use a directory **dedicated to testing** or dummy data; avoid running test filters against production systems.
2. Create a few entries whose `uid`/`cn` contain literal asterisks, parentheses, backslashes, and valid Unicode if the directory schema allows.
3. For equality search, verify that input `*` does not match all entries having `uid`.
4. For prefix search, verify that only the code-owned wildcard takes effect.
5. Attempt to search entries outside the authorized OU/permissions; verify scope and read-privilege limits.
6. Check time/count limits, directory/referral errors, TLS/bind behavior, and application error reporting.
7. Observe cases where LDAP returns multiple entries or zero entries when the flow expects exactly one; never silently pick the first entry and treat it as authenticated.
8. Use test instrumentation to assert that the filter expression is fixed, arguments are escaped, and returned attribute counts match the contract.

When logging, never record passwords, credentials, session tokens, or full sensitive directory attributes. Log the operation name, search duration, result count, error code, and permitted metadata.

## 17. Case Study Exercise: Employee Lookup and Login API

A system exposes two endpoints:

- `GET /directory/people?uid=...`: looks up an employee by `uid`.
- `POST /auth/login`: receives `uid`/password and authenticates via LDAP.

Current code:

```java
String uid = request.getParameter("uid");

String filter = "(&(objectClass=person)(uid=" + uid + "))";

NamingEnumeration<SearchResult> matches =
    ctx.search("dc=example,dc=com", filter, controls);

// Design flaw if treating "person found" as "login succeeded".
if (matches.hasMore()) {
    issueSessionToken();
}
```

**Questions:**

1. Semantically, what happens if `uid` is `*` without escaping?
2. State the filter required to search for a `uid` containing a literal asterisk.
3. Which JNDI API should replace the string concatenation?
4. Why does using the broad `dc=example,dc=com` create risk even when the filter is properly escaped?
5. Why does `matches.hasMore()` not prove the sender knows the password?
6. If email search is added, where should the attribute name come from?
7. If the matched entry has a `cn` containing HTML characters, what is needed when displaying it in the UI?
8. Which test cases verify there is no employee list leakage and no false logins?

**Suggested Answers:**

- `(uid=*)` is a presence filter; `(uid=\2a)` searches for a literal `*`.
- Use `ctx.search(base, "(&(objectClass=person)(uid={0}))", new Object[]{uid}, controls)` or an equivalent dedicated filter builder/encoder.
- Restrict base DN, scope, count/time limits, and attributes as needed; use a least-privilege LDAP account.
- To log in, verify credentials via an appropriate LDAP bind/authentication policy over a secure connection; never treat search results as authentication.
- Select attributes solely from a server enum/allowlist; never accept raw filter strings from clients.
- Render LDAP results into HTML using text nodes or context-appropriate output encoding.
- Test with literal `*`, parentheses, backslashes, Unicode, empty passwords, multiple entries, out-of-OU entries, timeouts, and user permissions.

## 18. Code Review Checklist

- [ ] Identified that LDAP search filters are a query language requiring protection, not merely a text string.
- [ ] All inputs from query/body/headers/files/other services/stored databases are treated as untrusted at the point they enter a filter.
- [ ] Filter values are bound via a trusted API or escaped per **RFC 4515**.
- [ ] When escaping directly, `*`, `(`, `)`, `\`, NUL, and UTF-8 bytes are handled accurately per contract.
- [ ] RFC 4515 filter escaping is not confused with RFC 4514 DN/RDN escaping.
- [ ] The entire filter expression is not escaped, and values are not decoded/unescaped again after escaping.
- [ ] AND/OR/NOT structure, attribute names, `objectClass`, operators, and filter fragments are server-defined or allowlisted.
- [ ] For wildcard searches, `*` is intentionally added by the server, while asterisks from input are escaped.
- [ ] Runtime validation checks type, length, empty values, Unicode, and business format.
- [ ] Base DN, search scope, returned attributes, and referral policy are restricted by permissions.
- [ ] Searches enforce count/time limits, quota/rate limits, and distinct error handling; broad queries cannot exhaust resources.
- [ ] LDAP connections use TLS with verified certificates, and accounts hold least privilege.
- [ ] LDAP lookup is not treated as authentication; empty passwords and ambiguous binds are rejected.
- [ ] Authorization is checked independently before disclosing entries or sensitive attributes.
- [ ] LDAP data passed to HTML/SQL/NoSQL/templates/AI is protected for the **new target context**.
- [ ] Tests cover literal asterisks, parentheses, backslashes, NUL, Unicode, duplicate keys, prefix searches, cross-OU access, referrals, login, and data exposure.

## Takeaway

**LDAP filter encoding keeps input data in the role of an assertion value, preventing it from becoming query syntax.** Under RFC 4515, the characters `*`, `(`, `)`, `\`, and NUL are escaped as `\2a`, `\28`, `\29`, `\5c`, and `\00`. Prefer **APIs that bind filter arguments** or encoders maintained by the LDAP library; never use DN escaping for filters, and never concatenate raw input into attribute names, base DNs, or filter fragments. Beyond encoding, you must still validate inputs, restrict scope/resources, authenticate credentials properly, authorize results, and protect data contextually when used in SQL, HTML, or other sinks.
