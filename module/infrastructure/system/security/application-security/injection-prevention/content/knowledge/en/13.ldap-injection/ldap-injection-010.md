# Testing LDAP Special Characters

## Learning Objectives

After this lesson, you will be able to:

- Identify **special characters in LDAP search filters** per RFC 4515 and distinguish them from special characters in **Distinguished Names (DN/RDN)** per RFC 4514.
- Explain why `*`, `(`, `)`, backslash `\`, and NUL can alter how LDAP interprets data when an application concatenates strings to build filters.
- Write **test suites with explicit inputs and expectations** proving filter escaping preserves a literal value, even when the value resembles an operator, wildcard, or escape sequence.
- Use appropriate LDAP library APIs, such as `ldap3.utils.conv.escape_filter_chars`, instead of inventing a blacklist or using escaping for another language.
- Design integration tests for exact match, substring search, DN, Unicode/UTF-8, canonicalization, query scope, and resource limits.
- Distinguish **LDAP injection**, **authorization failure**, login flaws, and overly broad queries, while knowing what cannot be concluded merely from an error-free search.

This lesson belongs to the **LDAP injection** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. Within the module's injection-prevention picture, an LDAP filter is a **query language** akin to SQL/NoSQL in that data can be misinterpreted as syntax. However, SQL parameters, HTML encoding, LDAP DN escaping, and prompt-injection defenses **do not substitute** for context-accurate LDAP filter escaping. The focus of this lesson is **testing special characters** to detect and prevent that vulnerability.

## 1. Why Must Special Characters in LDAP Be Tested?

LDAP (Lightweight Directory Access Protocol) is commonly used to look up accounts, groups, HR attributes, or identities in directories such as Active Directory and other LDAP servers.

A search operation typically uses:

- **Search base DN:** where in the directory tree to start searching.
- **Search scope:** search the entry itself, one level below, or the entire subtree.
- **Search filter:** the condition expression, e.g., `(uid=alice)`.
- **Attributes:** which attributes to return.
- **Size/time limits:** bounds on operations, results, and cost.

Example:

~~~text
Base DN:     ou=people,dc=example,dc=org
Scope:       SUBTREE
Filter:      (&(objectClass=person)(uid=alice))
Attributes:  uid,cn
~~~

In LDAP filters, characters carry syntactic roles. If an application concatenates user-submitted strings directly into `(uid=...)` without grammar-aware handling, an input string can turn into an **operator, parenthesis, wildcard, or escape**.

Typical scenario:

~~~text
Application goal: find the exact user whose uid equals the user's input

Input:       *
Bad concat:  (uid=*)
Meaning:     check whether uid is present (presence match)

Good escape: (uid=\2a)
Meaning:     uid has the literal character "*"
~~~

This is a very useful test case because **both filters can be syntactically valid**, yet their meanings differ. Checking only "did the server return a parser error?" will miss this flaw.

## 2. Understanding Two Different Languages: LDAP Filters and LDAP DNs

Before writing tests, identify the actual **sink** receiving the data. In LDAP, two positions are frequently confused:

| Position | Example | Representation Standard | Protection |
| --- | --- | --- | --- |
| **Search filter assertion value** | `(uid=alice)` | RFC 4515 | Escape value per LDAP filter; prefer library API |
| **DN/RDN attribute value** | `uid=alice,ou=people,dc=example,dc=org` | RFC 4514 | Escape RDN/DN per distinguished name grammar |
| **Attribute name in filter** | `uid`, `mail` | Schema and attribute description grammar | **Allowlist** attribute names; do not treat them as values to escape |
| **Operators/filter structure** | `&`, `|`, `!`, `=`, substring, presence | Search filter grammar | Built by the application from permitted branches |
| **Search base/scope** | `ou=people,...`, `SUBTREE` | LDAP search interface | Determined by server and permission policies |
| **Bind DN and credentials** | Account DN and password | Bind API | Verify identity, protect credentials, avoid binding wrong identity |

**There is no single `ldapEscape` function that works across every field.** A comma `,` is ordinarily regular data inside a filter assertion value yet separates RDNs in a DN. An asterisk `*` is a critical wildcard in filters yet is not treated as a wildcard of LDAP DN syntax.

Core engineering rule: **escape for the final usage context**. If the same display name is used both in a lookup filter and when building a DN, it must pass through two separate grammar-appropriate mechanisms.

## 3. Characters Requiring Attention in Filters per RFC 4515

For an **assertion value** inside an RFC 4515 search filter string, five character classes require escaping when appearing literally:

| Original Character | Unicode / Description | Escaped Sequence in Filter | Effect if Unescaped |
| --- | --- | --- | --- |
| `*` | U+002A ASTERISK | `\2a` | Can become wildcard or presence |
| `(` | U+0028 LEFT PARENTHESIS | `\28` | Alters group structure or causes malformed filter |
| `)` | U+0029 RIGHT PARENTHESIS | `\29` | Closes expression prematurely; can alter structure |
| `\` | U+005C REVERSE SOLIDUS | `\5c` | Starts an escape representation; can lead to unexpected parsing |
| NUL | U+0000 NULL | `\00` | Control byte/character needing escaped representation |

In a filter string, `\hh` represents an **octet** with hexadecimal code `hh`. For the five ASCII characters above, the corresponding octets are as shown. Hex letters `a–f` may appear uppercase or lowercase; test comparisons must specify whether casing is normalized.

**Not every SQL-looking character needs escaping.** Single quotes `'`, semicolons `;`, or commas `,` are not among the five **mandatory-escape** characters in an LDAP filter assertion value per the table above. They may still be invalid under a specific field's **data contract**, yet blacklists should never be built around characters that merely "sound dangerous."

### Example of a Value with Multiple Special Characters

Suppose a literal text value:

~~~text
a*(b)\c
~~~

When placed into a filter as an **equality comparison value**, the proper representation is:

~~~text
(uid=a\2a\28b\29\5cc)
~~~

The escaped form must make the LDAP parser treat the value as the exact original string `a*(b)\c`, rather than creating wildcards, new filter branches, or altering the searched attribute.

## 4. The Most Important Test: Literal Asterisk vs. Presence Filter

Compare two queries:

~~~text
(uid=*)
(uid=\2a)
~~~

They mean different things:

- `(uid=*)`: presence filter, finds entries possessing the `uid` attribute.
- `(uid=\2a)`: equality filter, finds entries whose `uid` value is literally the asterisk character.

If an account-lookup API by `uid` receives input `*`, the expected test outcome is **not** "the filter runs without error," but **it must not turn into a query matching all entries having `uid`**.

Given a test directory containing:

~~~text
uid=alice    uid=alice
uid=bob      uid=bob
uid=star     uid=*
~~~

expectations:

| User Input | Generated Filter | Expected Result on Exact `uid` Match |
| --- | --- | --- |
| `alice` | `(uid=alice)` | Only entry with `uid` `alice` |
| `*` | `(uid=\2a)` | Only entry with literal `uid` `*`, if it exists |
| `a*b` | `(uid=a\2ab)` | Only entry with literal `uid` `a*b`, if it exists |
| `(` | `(uid=\28)` | Only entry with literal `uid` `(`, if it exists |
| `\` | `(uid=\5c)` | Only entry with literal `uid` `\`, if it exists |

If directory policy **disallows creating `uid`s containing these characters**, the lookup may return **0 entries**, yet must never expand to match lots of other entries. Do not assert "must match the asterisk entry" if your test schema/data disallows creating that entry.

## 5. An Anti-Pattern to Put in Regression Tests

Node.js example building a filter via string concatenation:

~~~js
function unsafeUserFilter(uid) {
  // UNSAFE: data is concatenated directly into filter syntax.
  return "(&(objectClass=inetOrgPerson)(uid=" + uid + "))";
}
~~~

With `uid = "*"`, the function produces:

~~~text
(&(objectClass=inetOrgPerson)(uid=*))
~~~

The `uid=*` condition becomes a **presence test**, no longer an exact `uid` match. This is a semantic bug that can widen the result set even while the overall filter remains accepted by the LDAP parser.

A principled way to write it:

~~~js
function userFilter(uid) {
  return "(&(objectClass=inetOrgPerson)(uid=" +
    escapeFilterAssertionValue(uid) + "))";
}
~~~

Here the `AND` structure, `objectClass`, and attribute name `uid` are application-controlled constants. Only the `uid` value is encoded for the **LDAP filter assertion value** context.

**Never conclude safety merely by spotting the word "escape" in code.** Verify whether the escape function targets the right syntactic position, avoids double invocation, and prevents clients from also picking attribute names, operators, or base DNs.

## 6. Escaping Example to Understand the Mechanism and Build Tests

The JavaScript snippet below illustrates replacing the five mandatory RFC 4515 characters on a **valid Unicode string already decoded by the application parser**:

~~~js
// Illustrative for learning and testing;
// production apps should use a vetted encoder from their LDAP library.
function escapeFilterAssertionValue(value) {
  if (typeof value !== "string") {
    throw new TypeError("LDAP assertion value must be a string");
  }

  const replacements = {
    "\u0000": "\\00",
    "*": "\\2a",
    "(": "\\28",
    ")": "\\29",
    "\\": "\\5c"
  };

  return value.replace(/[\u0000()*\\]/g, ch => replacements[ch]);
}

function buildExactUidFilter(uid) {
  return "(&(objectClass=inetOrgPerson)(uid=" +
    escapeFilterAssertionValue(uid) + "))";
}
~~~

This snippet is for testing and explanation, **not a general-purpose encoder covering every byte/Unicode case**. In real systems, prefer your LDAP library's filter-escape function, check that inputs are valid Unicode, apply consistent encoding, and verify cases against a real directory.

Expected outputs:

~~~js
console.log(escapeFilterAssertionValue("*"));      // \2a
console.log(escapeFilterAssertionValue("("));      // \28
console.log(escapeFilterAssertionValue(")"));      // \29
console.log(escapeFilterAssertionValue("\\"));     // \5c
console.log(escapeFilterAssertionValue("\u0000")); // \00
console.log(escapeFilterAssertionValue("\\2a"));   // \5c2a
~~~

The `\2a` case is crucial: it is **three input characters** consisting of a backslash followed by `2` and `a`. Failing to escape the backslash lets the parser interpret them as octet `2a`, i.e., an asterisk. When the backslash is properly escaped, the literal value searched remains `\2a`.

## 7. Core Test Vector Table

The table below targets **assertion values** and does not apply verbatim to DNs or attribute names:

| # | Original Input | Value After Filter Escaping | Test Rationale |
| --- | --- | --- | --- |
| 1 | `alice` | `alice` | Does not corrupt normal data |
| 2 | `*` | `\2a` | Prevents unintended wildcard/presence |
| 3 | `a*b` | `a\2ab` | Mid-string asterisk must stay literal |
| 4 | `(` | `\28` | Prevents opening a group |
| 5 | `)` | `\29` | Prevents unintended group closure |
| 6 | `\` | `\5c` | Literal backslash |
| 7 | U+0000 (NUL) | `\00` | Control character escaping |
| 8 | `a*(b)\c` | `a\2a\28b\29\5cc` | Multiple special character types in one input |
| 9 | `\2a` (literal text) | `\5c2a` | Prevents re-interpreting escape strings from input |
| 10 | `'` | `'` | Avoids confusing SQL escaping rules with LDAP filters |
| 11 | `,` | `,` | Distinguishes filter rules from DNs |
| 12 | `a b` | `a b` | Internal space remains data |
| 13 | `Nguyễn` | `Nguyễn` or equivalent valid UTF-8 form | Does not corrupt Unicode |
| 14 | Empty string | Per application contract | Never implicitly treated as "match all" |

For Unicode in row 13, RFC 4515 requires valid UTF-8 filter representations; non-ASCII characters may appear verbatim when encoding is valid, or as UTF-8 octet escapes when needed. **Do not apply character-for-character string equality tables to every encoder** if a library chooses to escape additional valid bytes.

## 8. Writing Unit Tests in JavaScript

Assuming `node:test`. Tests verify that the encode function preserves special contents and the builder never embeds input directly in syntactic positions.

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("escape five filter special character classes", () => {
  const vectors = [
    ["*", "\\2a"],
    ["(", "\\28"],
    [")", "\\29"],
    ["\\", "\\5c"],
    ["\u0000", "\\00"],
    ["a*b", "a\\2ab"],
    ["a*(b)\\c", "a\\2a\\28b\\29\\5cc"],
    ["\\2a", "\\5c2a"]
  ];

  for (const [input, expected] of vectors) {
    assert.equal(escapeFilterAssertionValue(input), expected);
  }
});

test("exact filter does not turn asterisk into presence", () => {
  const filter = buildExactUidFilter("*");

  assert.equal(
    filter,
    "(&(objectClass=inetOrgPerson)(uid=\\2a))"
  );
  assert.notEqual(
    filter,
    "(&(objectClass=inetOrgPerson)(uid=*))"
  );
});

test("does not alter normal data", () => {
  assert.equal(escapeFilterAssertionValue("Nguyễn"), "Nguyễn");
  assert.equal(escapeFilterAssertionValue("alice@example.org"), "alice@example.org");
});

test("rejects non-string types", () => {
  assert.throws(
    () => escapeFilterAssertionValue({ $or: ["x"] }),
    TypeError
  );
  assert.throws(
    () => escapeFilterAssertionValue(["alice", "bob"]),
    TypeError
  );
});
~~~

**Limitation of unit tests:** Checking the output string of an illustrative encoder **does not by itself prove** the full library/LDAP server interprets it properly or that the account holds valid permissions. Integration tests against the real API and a test directory are also needed.

When using a library encoder, hex casing sometimes differs or certain UTF-8 characters are additionally escaped. It is best to assert **filter semantics** and structural invariance alongside standard vectors for the five key characters.

## 9. Using a Library Encoder: Example with Python `ldap3`

In Python, the `ldap3` library provides `escape_filter_chars` to create **safe values inside filters**, and `escape_rdn` for the **RDN** context. Example:

~~~python
from ldap3 import SUBTREE
from ldap3.utils.conv import escape_filter_chars

BASE_DN = "ou=people,dc=example,dc=org"

def search_user_by_uid(conn, uid):
    if not isinstance(uid, str) or not (1 <= len(uid) <= 128):
        raise ValueError("invalid uid")

    # '*' and parentheses are inserted as values,
    # never interpreted as a new filter expression.
    safe_uid = escape_filter_chars(uid)
    ldap_filter = (
        "(&(objectClass=inetOrgPerson)(uid=" +
        safe_uid +
        "))"
    )

    # conn must be bound with a service account having appropriate privileges.
    ok = conn.search(
        search_base=BASE_DN,
        search_filter=ldap_filter,
        search_scope=SUBTREE,
        attributes=["uid", "cn"],
        size_limit=2,
        time_limit=5
    )

    if not ok:
        raise RuntimeError("LDAP search failed")

    if len(conn.entries) != 1:
        # 0 or more than 1 entry: never pick the first entry arbitrarily.
        return None

    return conn.entries[0]
~~~

**Safety conditions in this example:**

- `BASE_DN` and `SUBTREE` are chosen by the server.
- Attribute name `uid` is a constant, never taken from the client.
- `uid` passes through filter escaping before insertion at the assertion value position.
- `size_limit`/`time_limit` assist query bounding, yet do not replace API- and server-level quota policies.
- Looking up one user requires **unique** semantics; never use "the first entry" as representative if a filter broadens scope.
- Service account privileges, bind state, TLS, directory errors, and user authentication must be managed separately.

If an application uses a different library, use **that library's context-appropriate encoding API**. Never copy an SQL, URL, or HTML escaping function for LDAP.

## 10. Unit Tests for `ldap3`: Focusing on Standard Characters

A Python test suite can compare special characters against their RFC 4515 escaped forms:

~~~python
import pytest
from ldap3.utils.conv import escape_filter_chars

@pytest.mark.parametrize(
    "raw, expected",
    [
        ("*", r"\2a"),
        ("(", r"\28"),
        (")", r"\29"),
        ("\\", r"\5c"),
        ("\x00", r"\00"),
        ("a*b", r"a\2ab"),
        (r"\2a", r"\5c2a"),
    ]
)
def test_filter_escape_vectors(raw, expected):
    # Case-insensitive comparison for hex uppercase/lowercase.
    assert escape_filter_chars(raw).lower() == expected.lower()

def test_plain_text_is_not_broken():
    assert escape_filter_chars("alice") == "alice"
    assert escape_filter_chars("Nguyễn") == "Nguyễn"
~~~

This test suite is an **illustrative example** and must be run with the exact library version your project uses. Library functions may choose different UTF-8 byte representations for some non-ASCII characters; in that case, check Unicode via semantic equality or supported encode/decode rather than forcing the encoded string to match a single text form.

For real tests, track library versions, encoding settings, and how the request parser produces strings before calling `escape_filter_chars`, avoiding testing one code path while production takes another.

## 11. Integration Testing: Do Not Test Filter Strings Alone

Integration tests need a mock directory or an authorized test directory with a set of entries **capable of distinguishing expected outcomes**.

### 11.1. Preparing Fixtures

You can create test entries:

~~~text
dn: uid=alice,ou=people,dc=example,dc=org
uid: alice
cn: Alice Example
objectClass: inetOrgPerson

dn: uid=bob,ou=people,dc=example,dc=org
uid: bob
cn: Bob Example
objectClass: inetOrgPerson
~~~

This is an **LDIF data illustration**, not a complete LDIF file for every server (some servers require `sn` or additional mandatory objectClasses/attributes). Create valid fixtures matching your test server's schema.

One test case does not even need a user with `uid` `*`: input `*` must **not return both Alice and Bob**. If the directory allows storing a literal-asterisk `uid`, create a dedicated entry and verify the escaped filter matches only that entry.

### 11.2. Behavior Matrix

| API Input | What to Check at LDAP Sink | Expectation with Alice/Bob Fixture |
| --- | --- | --- |
| `alice` | Equality filter on `uid` | Only Alice |
| `bob` | Equality filter on `uid` | Only Bob |
| `*` | Not presence `(uid=*)` | Does not return both Alice and Bob |
| `a*b` | Not substring wildcard | Does not accidentally match `alice` or other users |
| `(`, `)` | Parser does not split new groups | 0 results or literal match if present |
| `\`, `\2a` | Not interpreted as client-controlled escapes | 0 results or literal match |
| NUL | Rejected per contract or escaped `\00` | Does not truncate string or alter filter |
| Multi-special-char string | Does not alter scope/filter tree | Matches strictly literally |
| Out-of-contract type | Object, array, number | API returns input error; executes no LDAP search |
| Multiple accounts sharing searched attribute | Never picks first entry automatically | Fails closed or handles multi-match per contract |

### 11.3. Observe Behavior, Not Just Status Codes

A valuable test verifies:

1. The **actual filter** the application passes to the LDAP client.
2. Whether **search base, scope, attributes, and size/time limits** can be altered by the client.
3. The **returned entry set**, especially ensuring no expansion beyond literal values.
4. Whether **user identity** after lookup matches exact login/lookup intent.
5. **Error codes and logs** when a filter is rejected, times out, or returns no results.
6. Whether caller **authorization** and service account permissions are properly bounded.

A filter rejected by the LDAP parser might prove *there is an input-handling bug*, yet does not prove strong injection defense. The goal is **preserving query semantics and permission boundaries**.

## 12. Testing Substring Search: App-Added Wildcards Must Differ from User-Entered Wildcards

A "find people whose `uid` contains text" feature differs from "find `uid` equal to exact text." With substring searches, the application **intentionally** adds asterisks outside the escaped value:

~~~python
from ldap3.utils.conv import escape_filter_chars

def build_uid_contains_filter(keyword: str) -> str:
    if not isinstance(keyword, str) or not (1 <= len(keyword) <= 64):
        raise ValueError("invalid keyword")

    encoded = escape_filter_chars(keyword)

    # Outer * characters are intentionally added by the app.
    # Any * inside keyword is escaped to \2a.
    return "(uid=*" + encoded + "*)"
~~~

If input is `a*b`:

~~~text
Input:    a*b
Filter:   (uid=*a\2ab*)
Meaning:  uid contains the literal substring "a*b"
~~~

If input is `*`:

~~~text
Input:    *
Filter:   (uid=*\2a*)
Meaning:  uid contains a literal asterisk somewhere
~~~

Security distinction:

- The outer `*` characters are **code-defined** wildcards.
- Any `*` from the client is encoded so it cannot arbitrarily widen the wildcard expression.

Tests should cover values at start/middle/end, user-entered asterisks, parentheses, backslashes, and Unicode strings. For overly broad searches, add length limits, result caps, quotas, and proper indexing/scope plans; even properly escaped filters can trigger resource-intensive queries.

## 13. Testing DN/RDN: Never Use Filter Escaping for Distinguished Names

A DN such as:

~~~text
uid=alice,ou=people,dc=example,dc=org
~~~

has a **different** grammar from search filters. Key characters in DNs/RDNs include commas, plus signs, double quotes, backslashes, less-than/greater-than signs, semicolons, NUL, leading/trailing spaces in values, and leading `#` per RFC 4514.

Example when an RDN name contains a comma:

~~~text
Literal uid value:        alice,bob
Escaped RDN:              uid=alice\,bob
~~~

If concatenated raw as `uid=alice,bob`, the comma can be interpreted as an RDN delimiter. This is not the same class of bug as `(uid=*)`, because the two inputs enter **two different parsers**.

In Python `ldap3`:

~~~python
from ldap3.utils.dn import escape_rdn

def build_user_dn(uid: str) -> str:
    if not isinstance(uid, str) or not (1 <= len(uid) <= 128):
        raise ValueError("invalid uid")

    return (
        "uid=" + escape_rdn(uid) +
        ",ou=people,dc=example,dc=org"
    )
~~~

When real applications need to bind users, libraries typically offer DN-handling APIs or resolve entries from search results; use contract-verified APIs. This example illustrates only **escaping an RDN value**, not proving a user is permitted to bind as any arbitrary DN.

### DN/RDN Test Matrix

| RDN Input | What to Test | Must Never Happen |
| --- | --- | --- |
| `alice,bob` | Comma is escaped | Split into a new RDN |
| `alice+bob` | Plus sign handled per DN rules | Misinterpreted as unintended multi-valued RDN |
| ` alice` | Leading space handled | Identity altered by arbitrary trimming |
| `alice ` | Trailing space handled | Merged with another identity |
| `#alice` | Leading `#` handled | Misinterpreted as hexstring |
| `alice\bob` | Backslash is escaped | Produces unintended escapes |
| Unicode chars | Valid DN value preserved | Corrupted encoding or shifted identity |
| NUL char | Rejected or handled by standard encoder | String truncated or parser desynced |

DN tests should include **round-trip** checks if supported by the library: encode RDN → parse DN → confirm original attribute value and RDN/AVA counts are unchanged. Never use `escape_filter_chars` to handle DNs.

## 14. Unicode, UTF-8, and Invalid Characters

RFC 4515 LDAP filter strings are filter representations typically using **UTF-8**. Vietnamese data, combining characters, emojis, or international names can be stored validly in a directory under matching schemas.

Three aspects to separate:

1. **Encoding:** can the string be represented as valid UTF-8?
2. **Normalization:** are visually identical strings treated as equal per application/directory policy?
3. **Matching rule:** by what rule does the directory compare attributes—case-sensitive or Unicode-form sensitive?

Do not assume `Nguyễn` in two different Unicode forms will automatically be treated as the same value by an LDAP server. That depends on matching rules, configuration, and application normalization. When writing tests, specify exact inputs/bytes and expected behaviors.

### Unicode Cases to Include

- Vietnamese strings with diacritics and common Unicode characters.
- Characters representable in both composed and decomposed forms.
- Emojis or non-BMP characters if permitted by the attribute schema.
- Leading/trailing whitespace and Unicode whitespace per contract.
- Strings containing business-prohibited control characters.
- Strings with unpaired UTF-16 surrogates in JavaScript environments, if input can exist before UTF-8 encoding.
- Invalid UTF-8 byte sequences from import systems.

**How to handle:** clearly define where parsing and decoding occur, reject invalid strings or normalize intentionally **before constructing the filter**. Never let one layer validate string A while the LDAP library executes string B after another decode/normalization step.

### Note on NUL

NUL must appear as `\00` in a filter assertion value if represented in RFC 4515 syntax. However, for `uid` or username fields, most products choose to **reject NUL at validation**, since it does not belong in username contracts. Encoder unit tests should still verify accurate NUL handling for other data types that must preserve it.

## 15. Double Decoding, Escape Sequences, and Canonicalization

A string can pass through several layers:

~~~text
HTTP bytes
  → URL decoding or JSON parsing
  → Validation
  → Business normalization
  → LDAP filter escaping
  → LDAP client
  → LDAP server/parser
~~~

If one layer validates input **before** URL decoding while a later layer decodes again, the data actually reaching LDAP can differ from what was validated.

Illustrative example:

~~~text
Raw HTTP representation:   %2A
After URL decoding:        *
After filter escaping:     \2a
Inserted in LDAP filter:   (uid=\2a)
~~~

If the application escapes before decoding a second time, an asterisk can appear **after** the escaping step. Therefore test the **entire request path**, not just the encoder function.

Cases to include:

- Literal `*` sent directly.
- URL-encoded asterisk in a query parameter passing through the standard parser.
- String containing a backslash and hex digits, e.g., literal text `\2a`.
- String resembling an escape sequence but missing hex digits or containing strange characters.
- Data sent via JSON vs. URL query/form, if the API accepts both.
- Composed/decomposed Unicode after contract-defined normalization.

**Never apply "loop decoding until no encodings remain."** The application must define each decoding layer explicitly and escape **once at the sink** on the final value.

## 16. Testing Filter Structure: Attribute Names and Operators Must Not Come from Clients

Properly escaping **values** does not stop clients from changing attribute names or operators.

Anti-pattern:

~~~js
function unsafeAdvancedSearch(filter) {
  return "(" + filter.attribute + "=" +
    escapeFilterAssertionValue(filter.value) + ")";
}
~~~

Even though `value` is escaped, `attribute` can be an out-of-scope attribute or contain unwanted syntax. Never hand clients an arbitrary filter language simply because the application protected the value portion.

### Allowlist Design

~~~js
const ATTRIBUTES = Object.freeze({
  username: "uid",
  email: "mail",
  displayName: "cn"
});

function buildAttributeEqualsFilter(field, value) {
  if (typeof field !== "string" ||
      !Object.hasOwn(ATTRIBUTES, field)) {
    throw new Error("Unsupported LDAP field");
  }

  if (typeof value !== "string" ||
      value.length < 1 || value.length > 254) {
    throw new Error("Invalid LDAP value");
  }

  return "(" + ATTRIBUTES[field] + "=" +
    escapeFilterAssertionValue(value) + ")";
}
~~~

Here:

- The client only selects a **business key** from the allowlist.
- The real LDAP attribute name is determined by the server.
- The **equality** operator is fixed; supporting `contains` or `startsWith` requires a separate explicit branch.
- Data is escaped properly for the filter assertion context.
- Base DN, scope, returned attributes, and lookup permissions must still be checked separately.

Specifically, **never allowlist fields like `userPassword` or secret attributes** merely because the LDAP schema defines them. Allowed search fields, returned attributes, and read permissions must be evaluated independently.

## 17. Testing Base DN, Scope, and Returned Attributes

A properly escaped filter can still query out of bounds if other parameters accept untrusted input.

| Parameter | Anti-Pattern | Needed Test |
| --- | --- | --- |
| Search base | Client sends arbitrary DN as base | Cannot escape defined subtree |
| Search scope | Client arbitrarily changes `BASE` to `SUBTREE` | Scope matches each feature |
| Returned attributes | Client requests `*`, `+`, or internal attributes | Returned list obeys allowlist/permissions |
| Filter name/operator | Client sends raw filter expression | Only defined fields/operators supported |
| Size/time limit | Client sets very high or unlimited values | Server enforces finite thresholds |
| Service bind account | LDAP account has overly broad read rights | Least privilege and environment checks |
| Referral behavior | Follows referrals outside trust boundary | Defined referral/TLS/host policy |

These tests do not replace special-character tests; they ensure the same inputs cannot **broaden query scope** through channels outside `search_filter`.

A useful integration test: keep `uid = "alice"` while attempting to alter the base DN or attribute list in the request. The API must ignore/reject out-of-contract fields rather than forwarding them straight to the LDAP library.

## 18. Relevance to Login and Authorization

LDAP injection is especially critical when an application uses LDAP to **find an identity** before checking a password or verifying permissions.

Common flawed flow:

~~~text
username from form
  → concatenated into search filter
  → filter too broad, returns multiple entries
  → app takes the first entry
  → uses found DN as identity
  → creates session or grants wrong privileges
~~~

**What to test:** does a filter containing an asterisk or special characters turn **1 intended person** into **multiple people**, and is the application picking the first entry without checking uniqueness?

Defensive requirements:

1. Escape `username` as a filter value, or use a safe library filter-building API.
2. Restrict base/scope and returned entry count; if results are not strictly one entry per policy, **fail closed**.
3. Never treat finding an entry as proof the requester authenticated. An appropriate **credential-checking** mechanism is required.
4. Never bind with a user DN and an empty password if server configuration could interpret it as an anonymous/unauthenticated bind; the application should proactively reject empty credential inputs and check authentication status.
5. After authentication, application permissions must still be computed from verified principal/groups and trusted policy—not form inputs.
6. Never issue privileged sessions when directory search returns multiple matches, hits parser errors, encounters unexpected referrals, or hits server errors.

An **IDOR/authorization failure** can still happen when filters are properly escaped yet the API lets a user look up another account's private attributes. That is a **different vulnerability class** from injection and requires dedicated tests.

## 19. Second-Order LDAP Injection: Stored Data Interpreted Later

An attack path can span databases, caches, queues, or imports:

~~~text
User enters attribute name / username
  → app saves string to database via SQL parameters
  → background job reads stored value
  → job concatenates value into LDAP search filter
  → LDAP parser interprets characters as syntax
~~~

Even when **SQL storage** was safe, **LDAP filter construction** can still suffer injection. This is a **second-order injection** risk caused by a value being re-interpreted in a new context.

Tests should cover at least two paths:

- **Direct input:** call the API with special characters and inspect the filter.
- **Stored input:** save values via a valid flow, run the worker/scheduler/sync job, and inspect the actual filter generated.

Never treat data from admin panels, config tables, partner services, or import files as "safe LDAP syntax" solely because it came from an internal source.

## 20. Resource Limits and LDAP Server Errors

Even when properly escaped, queries can still be abused:

- Broad substring searches can consume heavy resources.
- Broad search bases and `SUBTREE` can return many entries.
- Complex multi-branch `OR` filters permitted by business logic can hurt performance.
- Many concurrent search requests can overload the directory.
- Results can be server-truncated, return partial responses, or return referrals; the application must handle them properly.

Defensive guidance:

- Cap input lengths, filter counts, result counts, and query durations.
- Prefer exact match for identity/login flows; never use contains searches for authentication.
- Narrow base DN, scope, and returned attributes.
- Apply rate limits and per-user/per-application quotas.
- Never retry infinitely when the directory returns errors.
- Protect LDAP communication with appropriate transport security, e.g., TLS per environment policy.
- Never log credentials, sensitive full DNs, or PII-laden payloads unnecessarily.

These limits **complement** filter escaping. No length cap can make a filter built via string concatenation safe.

## 21. Code Review and Testing Pitfalls

### 21.1. Patterns to Watch For in Code

| Code Pattern | Why Review It? |
| --- | --- |
| `"(" + attr + "=" + input + ")"` | Direct concatenation of field and value into filter |
| `"(&(uid=" + username + ")...)"` | Username may contain wildcards/parentheses |
| `searchFilter = request.filter` | Client controls entire filter language |
| `baseDn = req.query.base` | Client picks arbitrary search subtree |
| `userDn = "uid=" + input + ",..."` | Builds DN without RDN escaping |
| `escapeHtml(input)` before `ldap.search` | Wrong-context encoding |
| `sanitizeSql(input)` for LDAP | SQL escaping is not LDAP escaping |
| Checking input only with regex blacklists | Does not prove filter structure stays invariant |
| `conn.entries[0]` in login flow | May pick wrong identity when filter broadens |
| Filter built from DB/queue data | Requires second-order injection defense |

### 21.2. When Is a Test Suite Insufficient?

- **Testing only the encoder:** does not show whether real endpoints actually call it properly.
- **Checking only 200/404/500:** does not reveal broadened results or wrong-account selection.
- **Testing only single quotes:** misses `*`, `(`, `)`, backslash, and NUL.
- **Testing only non-existent users:** lacks fixtures distinguishing presence/substring search.
- **Testing only with an admin LDAP account:** misses overly broad privilege risks.
- **Testing only search:** skips credential bind or post-search role mapping.
- **Testing only ASCII:** misses Unicode/UTF-8, canonicalization, and type conversion bugs.
- **Testing only direct inputs:** misses jobs reusing previously stored data.

## 22. Layered Test Plan

An effective testing workflow can include:

~~~mermaid
flowchart LR
    U["Unit tests\nRFC 4515 vectors"] --> B["Builder tests\nFixed filter structure"]
    B --> I["Integration tests\nLDAP fixture + search semantics"]
    I --> A["Auth tests\nIdentity, scope, permissions"]
    A --> E["End-to-end\nHTTP decode → LDAP"]
    E --> R["Regression\nStored sources + background jobs"]
~~~

**Layer 1 — Unit tests:** verify `*`, `(`, `)`, `\`, NUL, and combined strings are escaped properly without corrupting normal data.

**Layer 2 — Filter-builder tests:** verify attribute names, operators, structural parentheses, base, and scope come from server config. Inputs must reside solely in assertion values.

**Layer 3 — Integration tests:** use fixtures with at least two users to catch cases where wildcards broaden results; test exact match, substring search, Unicode, and entry-count handling.

**Layer 4 — Authentication/authorization tests:** verify no wrong-user login, no unintended anonymous binds, and no reading another user's sensitive attributes.

**Layer 5 — End-to-end tests:** send real HTTP/JSON/query requests to confirm decoding, validation, and escaping happen in order before the LDAP client.

**Layer 6 — Regression tests:** store data and reuse it through jobs/queues/workers; every filter construction must escape at the new sink.

Each layer proves a distinct property. A passing unit test never replaces authorization and returned-result tests.

## 23. Practice Scenarios

**Scenario A — User enters an asterisk.** A login endpoint builds filter `(uid=*)`, receives multiple entries, and picks the first entry. What is wrong?

**Analysis:** `*` from input became a **presence filter** rather than a literal `uid`. Escape it to `\2a`, validate result count per policy, and never treat finding an entry as authentication.

**Scenario B — Parentheses are escaped, yet backslash is not.** A sanitizer handles only `(`, `)`, and `*`. Input contains literal text `\2a`. Is risk still present?

**Analysis:** Yes. `\` starts an escape sequence. Failing to handle backslashes lets the parser reinterpret data; RFC 4515 requires `\5c` to represent a literal backslash.

**Scenario C — Filter escaping used to construct a DN.** An app wants to create `uid=alice,bob,ou=people,...` from username `alice,bob`, yet calls only a filter-escaping function. Is that enough?

**Analysis:** No. Commas act as DN/RDN delimiters per RFC 4514. Escape the **RDN** per DN grammar and verify identity/authorization models separately.

**Scenario D — Substring search.** An API constructs `(cn=* + escapedKeyword + *)`; a user enters `*`, producing `(cn=*\2a*)`. Is this behaving as intended?

**Analysis:** If the requirement is "`cn` contains a literal asterisk character," yes. The outer wildcards are intentionally added by the application, while the asterisk from input stays literal.

**Scenario E — Unicode with two representations.** User A's name is stored in one Unicode form, and the app receives another form and queries without normalization rules. Is this injection?

**Analysis:** Not necessarily. It may be an identity matching/canonicalization bug. Test against matching rules and contracts; do not label it injection when filter structure remains intact.

**Scenario F — Search is escaped, yet base DN comes from client.** Filter `(uid=\2a)` is syntactically safe, yet the user can change the base DN to the admin branch. Conclusion?

**Analysis:** Filter escaping is right, yet **search scope** is uncontrolled. Base DN/scope and service account privileges must come from server policy.

**Scenario G — NUL in username.** Unit tests confirm the encoder turns NUL into `\00`, yet the API rejects control characters in usernames. Must the API accept NUL inputs?

**Analysis:** No. Encoder tests and business validation are two independent layers. The API may reject NUL before searching, while the encoder must still handle it properly if another feature permits appropriate binary/control data.

**Scenario H — Username saved via SQL parameters.** The next night a worker reads the username and concatenates it into an LDAP filter. Is risk still present?

**Analysis:** Yes. Safety during SQL storage does not ensure safety when reused in LDAP. The worker must escape the assertion value at the LDAP sink itself.

## 24. Checklist for Testing LDAP Special Characters

- [ ] Identified whether **LDAP filter** or **DN/RDN** is the processing context; never used the wrong encoder.
- [ ] Tested all five mandatory filter characters/octets: **`*`, `(`, `)`, `\`, NUL** per RFC 4515.
- [ ] Input `*` **never turns** exact matching into unintended presence or substring wildcards.
- [ ] Multi-special-char inputs like `a*(b)\c` are preserved as a single literal value.
- [ ] Literal input `\2a` is handled as backslash + two characters, never decoded back into an active asterisk.
- [ ] Normal characters, Vietnamese diacritics, and Unicode are preserved per encoding/matching rules.
- [ ] Empty strings, control characters, wrong types, and oversized inputs have explicit contract behavior.
- [ ] Encoding/decoding/normalization occur in a consistent order; never decoded again after escaping.
- [ ] For substring searches, **app-added** wildcards remain distinct from user-entered wildcards.
- [ ] RDNs have dedicated tests for commas, plus signs, quotes, backslashes, leading/trailing spaces, and leading `#`.
- [ ] Attribute names and operators come from a **server allowlist**, never raw client filters.
- [ ] Base DN, scope, returned attributes, referral policy, and result limits cannot be altered by arbitrary input.
- [ ] LDAP lookup in login flows never arbitrarily grabs the first entry on multiple matches; credentials and bind outcomes are verified properly.
- [ ] Service account/role has least privilege; the system never elevates a found entry into access rights automatically.
- [ ] Integration tests include at least two users to catch broadened queries.
- [ ] End-to-end tests send payloads through HTTP URL decoding and JSON parsing; background jobs reusing stored data are tested.
- [ ] Errors and logs are handled safely without leaking credentials or unnecessary personal data.
- [ ] Tests execute inside an **authorized** directory/environment, never probing real accounts or external systems arbitrarily.

## 25. Takeaway

- **Testing LDAP special characters** must verify **query semantics**, not merely whether a filter parses without error.
- For **LDAP search filter assertion values** per RFC 4515, characters requiring special handling include `*`, `(`, `)`, `\`, and NUL; e.g., `* → \2a`, `\ → \5c`.
- **LDAP DNs/RDNs** per RFC 4514 have a different escaping grammar. Never use filter escaping to build DNs.
- Prefer **vetted library APIs** for escaping; if hand-written, cover full test vectors and verify Unicode/encoding at the sink.
- Escaping protects **values**; allowlists protect **attribute names, operators, and filter structure**; authorization protects **caller privileges**.
- A safe lookup must verify entry counts, exact identity, scope, permissions, and resource limits; **finding an entry does not prove user authentication**.
- Data from databases, queues, files, or AI must still be treated as untrusted when constructing an LDAP filter on subsequent use.
