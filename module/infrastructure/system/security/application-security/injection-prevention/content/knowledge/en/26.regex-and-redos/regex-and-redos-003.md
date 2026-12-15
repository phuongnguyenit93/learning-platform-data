# Regex allowlist: describing allowed values, not just blocking dangerous strings

## 1. What is a regex allowlist and what problem does it solve?

A **regex allowlist** is the practice of using a regular expression to define **the character set, structure, and length that a data field is permitted to accept**. Rather than listing a few "dangerous-looking" patterns to ban, the application specifies in advance **the valid data format according to the business contract** and rejects values outside that set.

For example, an internal reconciliation code only allows 1–32 ASCII characters consisting of letters, digits, underscores, and hyphens:

```text
Grammar:     [A-Za-z0-9_-]{1,32}
Valid:       ORDER_2026-17
Valid:       req_7
Invalid:     "ORDER 2026"
Invalid:     "ORDER/2026"
Invalid:     a value containing an actual newline
```

This allowlist is suitable for an **opaque identifier** designed with a simple grammar. It is **not** a filter to apply to usernames across all countries, passwords, comments, email addresses, or URLs.

Within the *Injection Prevention* module, a regex allowlist provides two primary benefits:

1. **Restricting input per contract**: the length, character type, and structure of an ID, slug, status code, or business key.
2. **Reducing anomalous data cases** reaching dependent systems, especially for inputs with a narrowly defined grammar.

However, **regex validation does not replace sink protection**: accepted data must still remain a **SQL parameter**, **structured argument**, **template context value**, or **output-encoded text** depending on where it is used. A "clean-looking" regex does not automatically turn a string into a valid command, query, HTML, URL, or authorized resource name.

### Learning outcomes

After this lesson, you can:

- Build purposeful grammar allowlists per field instead of blacklisting "dangerous" characters.
- Use **full-string matching** properly in JavaScript, Python, Java, and Go.
- Avoid pitfalls of `^`, `$`, multiline mode, global regex state, and substring matching.
- Distinguish ASCII, Unicode code points, normalization, byte length, and business semantics.
- Recognize **regex injection** when patterns are user-controlled and **ReDoS** when patterns undergo excessive backtracking.
- Write valid/invalid tests, verify client–server consistency, and maintain boundaries between validation, encoding, and authorization.

## 2. Trust boundary: where does input travel from an untrusted source?

A request may carry `username`, `fileKey`, `sortBy`, or `couponCode`. The field itself does not gain the right to alter queries, select resources, write logs, or render HTML merely because a regex returned `true`.

```mermaid
flowchart TD
    U["HTTP / webhook / queue / DB / AI output"] --> P["Parse + limit size/type"]
    P --> N["Intentional canonicalization"]
    N --> V["Regex allowlist for narrow-grammar field"]
    V --> D{"Valid?"}
    D -->|"No"| R["Reject before side effects"]
    D -->|"Yes"| A["Business validation + authorization"]
    A --> S["Safe APIs for SQL/shell/template/DOM"]
    S --> O["Data / returned result"]
    V -.-> W["Do not turn regex into the sole security boundary"]
```

Questions that must be separated:

| Layer | Question to answer |
| --- | --- |
| **Parse/schema** | Does the value have the right type (string/number/object), length, and structure? |
| **Regex allowlist** | If this is a narrow-grammar string, does it **match the entire grammar**? |
| **Business rule** | Does the code exist, is it still active, and is it defined in the system? |
| **Authentication** | Who is making the request? Has identity been verified via a trusted mechanism? |
| **Authorization** | Does this principal have permission to read/modify the specific object/tenant? |
| **Interpreter boundary** | Is the data passed into the API strictly as a **value** rather than code/query/markup? |
| **Output context** | Has the string been appropriately encoded/sanitized for HTML, URL, JSON, CSS, or CSV? |

A slug `report-2026` may match the allowlist yet still reference another tenant's report. Regex cannot know ownership. A comment `Hello` also matches a simple ASCII pattern, yet if concatenated into a shell command, **how the sink is used** remains the critical issue to inspect.

## 3. How does an allowlist differ from a blacklist?

### How blacklists easily fail

Example of application code attempting to ban certain characters:

```js
// Do not use as the primary control for an identifier.
function badIdentifierFilter(input) {
  return !/[;'"<>]/.test(input);
}
```

This snippet does not state **what shape the identifier must have**. It can accept spaces, newlines, slashes, out-of-contract Unicode, overlong strings, or empty strings depending on input. Moreover, listing "injection characters" does not cover every parser: SQL, shell, HTML, regex, and filesystems each have different syntax.

### How an allowlist stems from a contract

```text
Field name:  orderReference
Type:        string
Length:      1–32 ASCII characters
Characters:  A–Z, a–z, 0–9, "_" and "-"
Normalize:   do not auto-lowercase because codes may be case-sensitive
Empty value: disallowed
Source:      request body
Sink:        database query parameter, not constructing SQL syntax
```

A regex describes the **character set and length** of the contract; the remaining items belong to the API's processing policy.

### Quick comparison

| Approach | Meaning | Problem |
| --- | --- | --- |
| "Ban `<` and `>`" | Chasing a few HTML indicators | Does not define a grammar, does not prevent all injection contexts |
| "Ban the word `select`" | Chasing SQL keywords | Can reject valid data and does not replace parameterization |
| `[A-Za-z0-9_-]{1,32}` + full match | Accepts only IDs matching the defined grammar | Suitable when **business logic** genuinely needs this grammar |
| URL parser + scheme/host policy | Parses URL structure and checks destination | Better than hand-written regex for full URLs |
| Enum/mapping from key to identifier | Selects from code-managed literals | Suitable for column names, operators, template IDs, or routes |

**An allowlist does not have to be a regex.** For a small set of values such as `sortBy ∈ {newest, name, price}`, an **enum/Set/mapping** is usually clearer and safer than a long regex. Regex is most useful for defining **short, simple, bounded character patterns**.

## 4. Write the contract before writing the expression

Before authoring a regex, determine:

1. **What** does this field actually represent: identifier, transaction code, slug, display filename, email, URL, free-form text, or structured syntax?
2. Are **empty values** allowed? Do `null`, missing field, and `""` mean the same thing?
3. How many characters or **UTF-8 bytes** are allowed? Does the limit sit at the UI, API gateway, database, or downstream library?
4. Are **case sensitivity**, Vietnamese diacritics, Unicode normalization, or whitespace significant?
5. Must the **original string** be preserved for auditing? Could any normalization alter identity?
6. Are there **reserved values** such as `admin`, `root`, or special system-managed prefixes?
7. Should the user decide this value, or should it be **server-generated**?
8. After validation, which parsers/interpreters will the value pass through?

### Example policy table

| Field | Reasonable grammar/policy | What should regex NOT be used for? |
| --- | --- | --- |
| Server/gateway-generated `correlationId` | UUID/opaque ASCII token, narrow length | Do not treat an ID as proof of identity |
| `couponCode` | Uppercase alphanumeric and hyphens if required by business | Do not decide whether the coupon is still valid |
| `slug` | ASCII lowercase, alphanumeric, `-` in between, length limit | Do not replace permission checks on the article |
| `sortKey` | Enum `newest/name/price` | Do not accept SQL column names from requests |
| `displayName` | Unicode text, length policy; optionally restrict control chars | Do not force users into ASCII-only without requirement |
| `email` | Product-appropriate email parser/verification | Do not write a "universal RFC email regex" and assume the address is verified |
| `websiteUrl` | URL parser and scheme/host policy | Do not let a simple regex check host by prefix |
| `price` | Numeric/decimal schema and business rules | Do not treat a string matching `[0-9]+` as valid for payment |
| `articleHtml` | Rich HTML sanitizer + output policy | Do not use regex to strip `<script>` instead of an HTML parser |
| `password` | Appropriate security policy, secret handling | Do not enforce ASCII alphanumeric just to "prevent injection" |

**Principle:** A regex allowlist is right when **the permitted data set** is genuinely small and has a controllable grammar. If the data is a complex language or has nested syntax, use a **dedicated parser**.

## 5. Full match: validate the whole string, not a substring

The most common mistake is writing a regex with the right character set but calling a **substring** search API:

```text
Pattern: [A-Za-z0-9_-]{1,32}
Input:   "  abc  "
```

A search API can spot `abc` and report that the regex **matched**, even though the entire string has out-of-contract whitespace. If the backend uses the original string afterward, validation was not enforced as intended.

### Differences across APIs

| Platform | API | Meaning |
| --- | --- | --- |
| Python | `re.search(pattern, text)` | Finds a position where a substring matches |
| Python | `re.match(pattern, text)` | Matches at the start of the string, not necessarily to the end |
| Python | `re.fullmatch(pattern, text)` | Requires **the entire string** to match |
| Java | `matcher.find()` | Searches for a substring |
| Java | `matcher.lookingAt()` | Matches from the start; trailing characters may remain |
| Java | `matcher.matches()` | Requires the entire input to match |
| JavaScript | `regex.test(text)` | Attempts a match per the regex's semantics; not inherently a full match |
| Go | `regexp.MatchString(pattern, text)` | Searches for a match, **not full-string by default** |

Regexes used for validation usually require a **full match**. Pick an API with those semantics or combine anchors with checking the actual matched span.

### Pitfalls of `^` and `$`

In many regex engines, `^` denotes start of line/string and `$` denotes end of line/string, yet the meaning of `$` is **not always equivalent to the absolute end**. For example, in JavaScript, `$` can match **right before a trailing line terminator at the end of input**. In multiline mode, `^` and `$` can match **individual line** boundaries, allowing an anchored expression to accept a segment inside a multiline input.

Therefore, for security-sensitive data:

- Python: prefer `re.fullmatch`; not just `re.match` or `re.search`.
- Java: prefer `Matcher.matches()` on the entire input.
- JavaScript: do not use the `m` flag; after matching, verify **the matched span length equals the entire input length**, or use equivalent full-match parser/logic.
- Go: use absolute anchors `\A` and `\z` in RE2 regexp, or check that match indexes cover the entire byte string.

Do not memorize one anchor pair and assume every language handles it identically. **Always test a trailing LF character**, CRLF, and multiline input, as many validation bugs surface there.

## 6. Character classes and quantifiers: less, but stricter

### Use explicit character classes

```regex
[A-Za-z0-9_-]{1,32}
```

This expression means: a string of length 1 to 32 where each character is an ASCII letter, digit, underscore, or hyphen. It **does not yet carry full-match semantics** if called with a substring search API. Nor does it specify case-folding, uniqueness, or permissions.

For codes consisting solely of ASCII digits:

```regex
[0-9]{6}
```

Do not assume `\d` always means `[0-9]` in every engine/Unicode mode. Some languages or flags treat various Unicode decimal digits as `\d`. If the contract is **six ASCII digit bytes**, write `[0-9]{6}` with full match, alongside server-side type/limit checks.

### Avoid overly broad character classes

```regex
.*
```

This notation can allow any string within whatever `.` matches, and `*` also allows an empty string. "Accept everything and look for bad characters" is not a meaningful allowlist when a field needs a narrow grammar.

### Be careful with `\w` and `\s`

`\w` and `\s` have semantics dependent on engine and Unicode mode; `\s` in particular can match newlines, tabs, and other whitespace characters. If a business key allows only an ASCII set, enumerate it explicitly. If **Unicode letters** are needed, use Unicode property classes or a Unicode-aware library as required, while testing normalization, locale, and cross-language consistency.

### Avoid unintended empty values

```regex
[A-Za-z0-9_-]*
```

The `*` allows **0 occurrences**. If an ID cannot be empty, use `+` or an explicit length quantifier like `{1,32}`. Still, do not rely on regex to distinguish a missing field (`undefined`/`null`) from an empty string: validation/schema should handle **type and presence** first.

## 7. Length: bytes, code points, and user-perceived characters are not the same

In Unicode-enabled systems, "length" is easily misunderstood:

| Unit | Meaning | Example where it matters |
| --- | --- | --- |
| UTF-8 bytes | Byte count when encoded as UTF-8 | HTTP bodies, storage, network quotas |
| UTF-16 code units | JavaScript `string.length` | Frontends/backends written in JS |
| Unicode code points | Scalar values; countable via `Array.from(text)` in JS | Unicode character policies |
| Grapheme clusters | User-perceived characters, which may consist of multiple code points | UX display-name length limits |

For instance, an emoji can take multiple UTF-16 code units and UTF-8 bytes; a character looking like a single accented letter can also be **multiple code points**. Do not claim JavaScript's `.length` equals the number of "visible characters".

If an ID is ASCII-only, these units coincide on valid values, keeping the contract simple. For Unicode display names, pick the right counting method (possibly grapheme segmentation), while still enforcing **byte limits at gateway/storage** to prevent oversized inputs.

### Check size before running complex regexes

An attacker can send a very long string to spike CPU/memory consumption. Enforce request-size limits, field-length limits, and type checks before executing potentially backtracking regexes. **A well-designed regex does not automatically replace quotas** for the overall request or downstream operations.

## 8. JavaScript/TypeScript: full match and avoiding `g`/`y` state

### Example checking an ASCII code in JavaScript

```js
const ID_PATTERN = /^[A-Za-z0-9_-]{1,32}$/u;

function isValidOpaqueId(value) {
  if (typeof value !== "string" || value.length > 32) {
    return false;
  }

  const match = ID_PATTERN.exec(value);
  // Guard against the "$" trap matching before a final line terminator.
  return match !== null && match[0].length === value.length;
}

console.assert(isValidOpaqueId("ORDER_2026-17"));
console.assert(!isValidOpaqueId("ORDER 2026"));
console.assert(!isValidOpaqueId("ok\n"));
console.assert(!isValidOpaqueId("\nok"));
console.assert(!isValidOpaqueId(""));
console.assert(!isValidOpaqueId(null));
```

In this expression:

- `^` and `$` express full-match intent.
- No `m` (multiline) flag is present; the `u` flag places the regex in Unicode-aware mode.
- After `exec`, the code **compares the matched segment length against the full input length**, so cases where `$` accepts before a trailing newline are still rejected.
- Input contains only ASCII per policy; `value.length` and the ASCII character count coincide on valid inputs.

**Never call `.test(value)` alone and claim full-match coverage** when the engine/flags have edge cases. Testing specifically with trailing newlines is a crucial regression test.

### Beware `g` and `y` flags on reused RegExps

A JavaScript RegExp with the `g` (*global*) or `y` (*sticky*) flag has a `lastIndex` property that mutates during `test`/`exec`. If the same regex object is reused, check results can depend on the previous call.

```js
const stateful = /[A-Za-z0-9_-]+/g;

console.log(stateful.test("alpha")); // true; lastIndex changes.
console.log(stateful.test("alpha")); // may be false on the next call.
```

**Do not use `g` or `y` flags** on shared validation regexes unless you deliberately manage match position. For ordinary allowlists, regex literals without stateful flags are simpler and easier to test.

### TypeScript types are not runtime validators

```ts
type UserProfile = { userId: string };

// Type assertions do not inspect actual JSON data.
const raw: unknown = JSON.parse('{"userId":"abc\\n"}');
const profile = raw as UserProfile;

if (!isValidOpaqueId(profile.userId)) {
  throw new Error("INVALID_USER_ID");
}
```

`as UserProfile` exists only at compile time. When receiving JSON from HTTP, queues, or files, run **runtime schema validation**. If using Zod, Valibot, Joi, or an equivalent library, check its regex API, length constraints, and how the schema handles unknown fields, null, and coercion.

### Use enums for configuration values instead of overly broad regexes

```ts
const SORT_COLUMNS = {
  newest: "created_at",
  name: "display_name",
  price: "unit_price",
} as const;

function selectSortColumn(key: unknown): string {
  if (typeof key !== "string" ||
      !Object.prototype.hasOwnProperty.call(SORT_COLUMNS, key)) {
    throw new Error("INVALID_SORT_KEY");
  }
  return SORT_COLUMNS[key as keyof typeof SORT_COLUMNS];
}
```

A regex `[a-z]+` would accept `internal` or `password` when the field actually requires **one of three business keys**. Mapping from a key to a code-managed literal is better: users cannot fabricate dynamic SQL identifiers merely because column names are lowercase letters.

## 9. Python: using `re.fullmatch` and explicit type checks

Python provides `re.fullmatch`, avoiding separate reasoning about `^`, `$`, and trailing newlines:

```python
import re

ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,32}")

def is_valid_id(value: object) -> bool:
    if not isinstance(value, str):
        return False
    return ID_PATTERN.fullmatch(value) is not None

assert is_valid_id("ORDER_2026-17")
assert not is_valid_id(" ORDER_2026-17")
assert not is_valid_id("abc\n")
assert not is_valid_id("abc\nDEF")
assert not is_valid_id("")
assert not is_valid_id(None)
```

`re.fullmatch` requires the regex to consume **the entire string**, and `re.compile` compiles the pattern once for reuse. For an ASCII ID capped at 32 characters, matching is rarely a major performance concern; still, that is no reason to omit HTTP body limits or quotas.

### Do not use `re.match` as a full-match check

```python
import re

pattern = r"[A-Za-z0-9_-]{1,32}"

assert re.match(pattern, "alice\nforged") is not None
assert re.fullmatch(pattern, "alice\nforged") is None
```

This is a difference in **API semantics**, not a complex bypass. When reviewing Python code, look for `re.search`, `re.match`, or expressions with `^`/`$` written under the assumption they guard the whole string.

### Use ASCII classes when the contract requires it

In Python's default Unicode mode, `\w` can match many Unicode letter/digit characters. By contrast, `[A-Za-z0-9_]` is an explicitly enumerated ASCII set. If the business wants international usernames, do not arbitrarily downgrade to ASCII to be "safe"; design an intentional Unicode policy as covered below.

### Check canonicalization separately

```python
import unicodedata

raw = "e\u0301"
normalized = unicodedata.normalize("NFC", raw)

assert raw != normalized
assert len(raw) != len(normalized)
```

Two strings can look identical to users while being different code-point sequences. Decide **where to normalize** and whether the normalized value is what gets stored/compared/authorized; **do not normalize once for validation while using the raw string for identity lookup**.

## 10. Java: using `Matcher.matches()` for the entire input

```java
import java.util.regex.Pattern;

public final class IdentifierPolicy {
    private static final Pattern OPAQUE_ID =
        Pattern.compile("[A-Za-z0-9_-]{1,32}");

    public static boolean isValid(String input) {
        return input != null && OPAQUE_ID.matcher(input).matches();
    }

    public static void main(String[] args) {
        assert isValid("order_123");
        assert !isValid("order 123");
        assert !isValid("order\n123");
        assert !isValid("order\n");
        assert !isValid("");
    }
}
```

`Matcher.matches()` requires the entire input region to match, unlike `find()` (finds a substring) and `lookingAt()` (matches from the start). Reusing a compiled `Pattern` is generally preferable to recompiling the regex on every request.

### Unicode and length in Java

`String.length()` counts **UTF-16 code units**, not Unicode grapheme clusters. For ASCII fields, this is less complicated; for Unicode names, choose a specific counting method and normalization policy. `Pattern.UNICODE_CHARACTER_CLASS` and certain shorthand classes can affect semantics; do not change flags without updating tests.

### Do not put authorization logic inside regex

```java
// A resource with a validly formatted ID may still belong to another tenant.
if (!IdentifierPolicy.isValid(requestId)) {
    throw new IllegalArgumentException("INVALID_ID");
}
// After this step, authorization on the actual object is still required.
```

Validation here only confirms **ID format**. It must never be inferred from this that the user has permission to read, delete, or modify the resource.

## 11. Go: RE2 and substring matching

Go's standard `regexp` library uses an **RE2**-family engine, designed with linear-time guarantees relative to input size within its supported regex model. However, `MatchString` by default **looks for a match anywhere in the string**, not a full match.

```go
package main

import (
    "fmt"
    "regexp"
)

var opaqueID = regexp.MustCompile(`[A-Za-z0-9_-]{1,32}`)

func isValidID(value string) bool {
    match := opaqueID.FindStringIndex(value)
    return match != nil && match[0] == 0 && match[1] == len(value)
}

func main() {
    fmt.Println(isValidID("ORDER_2026-17")) // true
    fmt.Println(isValidID("a b"))           // false
    fmt.Println(isValidID("a\nb"))          // false
    fmt.Println(isValidID("ok\n"))          // false
}
```

`FindStringIndex` returns **byte offsets**. Because the valid set is ASCII-only, byte length equals the permitted character count. For Unicode, define the length condition explicitly and consider `\A...\z` with an appropriate RE2 regex or verify that the match range spans the entire byte string.

### Mind engine differences

Go `regexp` **does not support all features** common in backtracking regex engines, such as backreferences/lookarounds. Do not copy a regex used in Java/PCRE/JavaScript into Go and assume identical syntax, matching capability, or execution cost.

### RE2 does not replace input policy

Algorithmic matching guarantees do not mean:

- Unbounded untrusted input can be fed to the server.
- Regex determines business authorization.
- Any URL/SQL identifier/HTML template field can be validated by an arbitrary regex.
- The post-match pipeline cannot suffer injection.

A fast pattern that is **too permissive or semantically wrong** is still a validation bug; a high-performing parser/regex does not stop unauthorized access.

## 12. Unicode, normalization, case folding, and display names

### ASCII is a valid choice for machine codes, not all human data

Technical codes such as `correlationId` or `couponCode` can often use simple ASCII grammars. Conversely, usernames, personal names, cities, and Vietnamese educational content can legitimately contain **diacritics and diverse scripts**.

Forcing all text values through `[A-Za-z]+` to "prevent injection" will **corrupt valid data** without fixing root XSS/SQL/shell injection. Separate **data policy** from **interpreter context**.

### NFC, NFKC, and identity

- **NFC** generally combines canonically equivalent Unicode forms (*canonical equivalence*) where possible.
- **NFKC** additionally performs compatibility equivalence (*compatibility*), which can alter appearance or merge characters that users perceive as distinct.
- **Case folding** is not always identical to locale-based `toLowerCase`.

If the business requires canonicalized usernames, decide explicitly:

1. Normalize before validation or not?
2. Which normalization form, and how does it affect display/identity?
3. Is validation performed on **the final value that will be stored and queried**?
4. Do database unique indexes and case-insensitive searches share the app's semantics?
5. Does migration from legacy usernames need collision handling?

**Do not blindly apply NFKC to all data types.** A display name may be preserved verbatim to reflect the user's actual name, whereas a technical code may choose its own canonicalization policy. After normalizing, re-check grammar/length and use the **same canonical representation** for comparison/authorization.

### Confusables: a matching regex can still mislead

A Unicode username can contain characters resembling Latin letters from other scripts (*homoglyphs/confusables*). A regex permitting Unicode letters does not by itself solve **name spoofing**. Products requiring unique identities may need additional policies on scripts, confusables, reserved names, and distinct display, tailored to real standards and needs.

**Do not treat all Unicode as dangerous.** The goal is building an explainable identity policy that minimizes ambiguity, rather than using ASCII-only as a blanket security measure.

## 13. Regex injection: when data is concatenated into the expression itself

So far, regex has been used to **validate data**. Another risk arises when an application lets untrusted data become **regex pattern source**. If input is concatenated into the pattern, users can alter **the syntax and meaning of the match**.

Example checking whether a code starts with a prefix:

```js
// UNSAFE if prefix is user-controlled:
function makeFilterUnsafe(prefix) {
  return new RegExp("^" + prefix + "[A-Za-z0-9_-]*$");
}
```

If `prefix` contains regex symbols like `.`, `*`, `|`, `(`, `)`, or `[`, the application no longer checks a **literal prefix** as intended. Regex injection, parse errors, or ReDoS can occur if the dynamic pattern becomes overly complex.

### Preferred solution: do not construct patterns from input

If the feature only checks **a valid code belonging to a fixed grammar**, use a fixed regex and then operate on the data with string APIs:

```js
function hasApprovedPrefix(id, prefix) {
  if (!isValidOpaqueId(id) || !isValidOpaqueId(prefix)) {
    return false;
  }
  return id.startsWith(prefix);
}
```

This avoids creating regexes at runtime. If business logic genuinely requires a user-facing pattern search tool, design the corresponding **DSL/engine, quotas, and permissions**; never hand out unrestricted arbitrary backtracking pattern compilation.

### When building a regex from literal input is unavoidable

You must **escape regex metacharacters** using an engine-appropriate API. Example of searching for **a literal segment** in text:

```js
function escapeRegexLiteral(value) {
  // Escape characters that hold syntactic roles inside a JS pattern.
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function makeLiteralContainsPattern(literal) {
  if (typeof literal !== "string" || literal.length > 100) {
    throw new Error("INVALID_LITERAL");
  }
  return new RegExp(escapeRegexLiteral(literal), "u");
}

const pattern = makeLiteralContainsPattern("a.b");
console.assert(pattern.test("find a.b here"));
console.assert(!pattern.test("find axb here"));
```

This is an example of **escaping literal pattern input in JavaScript**; escaping is not a universal solution across every regex dialect, character-class context, or other flags. Modern JS runtimes also provide `RegExp.escape` in supporting environments; if using that API, check runtime/version support and fallbacks. **Do not use a regex literal escaping function as HTML/SQL/shell escaping.**

### Distinguishing three cases

| Case | Policy to apply |
| --- | --- |
| Client sends **a value to validate** | Code-owned regex allowlist + full match |
| Client sends **a literal to search** | String operation or regex-escaped literal plus length limits |
| Client is allowed to send **a regex pattern** | Explicit permissions/feature, suitable engine, resource quotas, complexity controls |

A field named `pattern` or `filter` does not prove it is code; inspect the API contract and calls to `new RegExp(...)`, `Pattern.compile(...)`, `re.compile(...)`, `regexp.Compile(...)`, rule engines, or framework validation DSLs.

## 14. ReDoS: regex validation can become a CPU bottleneck

**Regular Expression Denial of Service (ReDoS)** occurs when a regex engine must try far too many matching possibilities for a given input, causing processing time to spike. It is commonly linked to **backtracking regex engines** and patterns with multiple ways to partition the same data segment, especially when the end of the string causes the match to fail.

Academic example pattern:

```regex
^(a+)+$
```

The expression has **nested quantifiers**: one or more `a`s, then repeating that group one or more times. In certain backtracking engines, a string of many `a`s followed by a non-matching character can trigger numerous partitioning attempts before failing.

**Do not use long strings to "test whether the server hangs"**. Simply analyze the pattern, run short tests in an isolated environment, and verify the algorithm/engine. Do not run offensive benchmarks on production or shared CI without resource budgets.

### Comparing an ambiguous pattern with a narrow grammar

```regex
# Illustrating risk on certain backtracking engines:
^(a+)+$

# Code containing only letter a, max length 32:
^a{1,32}$
```

The second pattern has a tight bound and lacks equivalent nested quantifiers. Still, `^...$` requires understanding engine/full-match semantics. **Do not confuse "less backtracking" with "properly validated the whole string"**.

### Warning signs prone to ReDoS

- Nested quantifiers: `(x+)+`, `(x*)*`, or similar variants.
- Multiple overlapping choices, e.g., branches matching the same prefix and then repeated.
- Wildcards and complex lookarounds/backreferences, especially with long inputs.
- **User-controlled** regex patterns compiled on the server.
- Applying regex to very large raw request bodies or unbounded data.
- Running hundreds of regex patterns per request, even when each individual pattern is modest.

Not every regex with `+`, `*`, or alternation causes ReDoS; risk depends on **pattern structure, engine, input, and length**. Do not apply a mechanical rule of "every quantifier is bad".

## 15. Designing allowlists that reduce both syntax bugs and ReDoS risk

An allowlist for an opaque ID typically has these traits:

1. **Simple character class**, such as `[A-Za-z0-9_-]`.
2. **Bounded quantifier**, such as `{1,32}`.
3. **Full match**, not substring.
4. **No unnecessary backreferences, nested quantifiers, or overlapping alternatives**.
5. **Input type/length limits** prior to regex.
6. **Never compile patterns from raw user data**.
7. **Regression tests** for newlines, Unicode, length, and invalid inputs.

### Example of a better-structured slug

A lowercase ASCII slug with hyphens **only between alphanumeric groups**:

```regex
[a-z0-9]+(?:-[a-z0-9]+)*
```

This pattern expresses the grammar:

```text
slug := group ("-" group)*
group := one-or-more lowercase ASCII letters or digits
```

It accepts `report-2026` while rejecting `-report`, `report-`, or `report--2026`. However, without capping total length, very long values can still consume resources. Do not merely add `{1,64}` to a subgroup and assume the total string is bounded.

In code, **check total length separately** and use full match:

```python
import re

SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")

def valid_slug(value: object) -> bool:
    return (
        isinstance(value, str)
        and 1 <= len(value) <= 64
        and SLUG.fullmatch(value) is not None
    )

assert valid_slug("report-2026")
assert not valid_slug("--report")
assert not valid_slug("report--2026")
assert not valid_slug("report-")
assert not valid_slug("r" * 65)
```

In JavaScript, `$` has the trailing-newline pitfall noted earlier; in Python, `fullmatch` above avoids that issue.

### Distinguishing algorithmic limits from timeouts

An RE2-style engine bounds complexity within its supported model; a backtracking regex may need **pattern review and input limits**. Timeouts can act as a defense-in-depth layer, yet a request-handler timeout **does not necessarily stop a synchronous regex engine**, especially in event-loop runtimes. For untrusted patterns, consider linear-time engines, process isolation, input/pattern limits, CPU quotas, and verified cancellation.

**Do not solve ReDoS merely by "lowering timeout from 10 seconds to 1 second"** if a synchronous regex still holds the CPU in the same process. Fix the grammar/pattern and control the engine first.

## 16. Allowlists per sink: regex never replaces code/data separation

| Sink | How regex can help | Mandatory context-specific defense |
| --- | --- | --- |
| SQL value | Type/length of search term or ID | Prepared statement/bind parameter |
| SQL identifier | Select a grammar-conforming key | Map **enum to literal identifier**; do not bind identifiers as values |
| NoSQL filter | Data type of search field | Query builder and operator/field controls; never pass raw filter objects |
| Shell/process | Restrict an opaque filename/key | Avoid shell strings; fixed executable + argv; check option injection |
| HTML text | Length/type of display name | Contextual output encoding/text nodes |
| Rich HTML | Size/contract validation | Parser-backed HTML sanitizer + tag/attribute/URL allowlist |
| URL | Can restrict route keys | URL parser + scheme/host/port/path policy |
| Template/expression | Restrict business keys | Trusted source + context values, or approved DSL sandbox |
| Regex pattern | Restrict literal or pattern size | Disallow arbitrary patterns when unnecessary; escape literals/limit engine |
| CSV spreadsheet | Restrict field type | CSV writer and dedicated text-cell/formula policy |
| Log | Opaque ID schema | Structured logger/escaping and event metadata protection |

For example: a comment `hello` passes `[a-z]+`. That **does not prove** safety if the server concatenates it into a shell command. Similarly, an HTML snippet containing `<` may be **valid by business requirements**; trying to use a regex to ban angle brackets does not replace an HTML sanitizer/output encoding.

### Preferred order when fixing a vulnerability

If input is found concatenated into interpreter source, prioritize **changing how source is built**:

```js
// UNSAFE: even an allowlist-validated value should not
// be interpolated into a SQL literal via string concatenation.
const sqlUnsafe = "SELECT * FROM orders WHERE reference='" + ref + "'";

// Safer: data is passed as a parameter, not becoming SQL syntax.
const rows = await db.query(
  "SELECT id, status FROM orders WHERE reference = $1",
  [ref]
);
```

The regex allowlist for `ref` can be retained **if the contract requires it**. Yet the fix preventing SQL injection is **parameterization**, not a regex treated as the sole barrier.

## 17. Structured data fields: use dedicated parsers and schemas

A regular expression can be a good tool for a short field, but it is not an appropriate parser for every syntax:

### URL

URLs have schemes, authorities, username/password, hostnames, ports, paths, queries, fragments, percent-encoding, Unicode, and redirect behavior. Instead of `url.startsWith("https://docs.example.org")` or a hand-rolled URL-splitting regex:

```js
function approvedDocsUrl(raw) {
  if (typeof raw !== "string" || raw.length > 2048) {
    throw new Error("INVALID_URL");
  }
  const url = new URL(raw);
  if (url.protocol !== "https:" ||
      url.hostname !== "docs.example.org" ||
      url.port !== "" ||
      url.username !== "" ||
      url.password !== "") {
    throw new Error("URL_NOT_ALLOWED");
  }
  return url.href;
}
```

A URL parser clarifies the **actual hostname**; simple character regexes do not solve open redirects, DNS/IP policies when the server fetches URLs, or object authorization at the target endpoint.

### Email

Email addresses have complex syntax, Unicode/IDN, and delivery semantics. Hand-written email regexes are usually **too narrow or too broad**. Use a maintained validator/parser suited to the contract, enforce length limits, and verify ownership via a confirmation flow when required by business logic. "Matches an email regex" does not mean the mailbox exists or the caller owns the address.

### Date/time

A regex `[0-9]{4}-[0-9]{2}-[0-9]{2}` can match `2026-99-99`. Only after parsing the date and checking calendar/timezone logic do you know whether the date is valid. If an API expects an ISO date, regex may restrict the shape before parsing, yet **the parser and business policy** determine validity.

### IP addresses, hosts, and file paths

IPs involve IPv4/IPv6, special ranges, canonical forms, and subnet policies. File paths involve separators, symlinks, case rules, traversal, and filesystem semantics. Use appropriate **parser/resolver libraries + authorization**; a regex for "only alphanumeric and slashes" does not replace checking whether the path stays within the root and whether the caller is authorized.

### Free-form text data

Personal names, support details, Vietnamese text, and comments rarely fit ASCII-only regexes. If you only need to prevent control characters or protect output, use **data-contract validation and sink output encoding** rather than stripping valid characters.

## 18. Canonicalization: validate and use the exact same representation

An input can pass through multiple steps:

```text
Raw bytes → HTTP parsing → decoding → normalization → validation
    → storage/lookup → authorization → output serialization
```

If an application validates **before decoding** and then uses the decoded string, characters unchecked by the allowlist can emerge. Yet "loop-decoding until no `%` remains" is also dangerous: a downstream layer can reinterpret data outside the contract.

**Proper policy**:

1. Specify whether the input source is query, path, JSON string, form field, or file metadata.
2. Determine which parser is responsible for percent-decoding, Unicode normalization, or case folding.
3. Apply schemas/regexes to **the canonical value selected for use**.
4. If another service receives transformed data, do not assume prior validation replaces validation at the new sink.
5. Ensure lookup, unique constraints, and authorization use the same decided representation.

### Do not "repair" input by unconditionally stripping characters

```js
// Anti-pattern if used as a general security fix:
const cleaned = untrusted.replace(/[^a-z0-9]/gi, "");
```

This is **data transformation**, not verifying that input conforms to the contract. It can collapse two distinct values into the same code, mask indicators of anomalous input, or create identity collisions. For IDs/slugs, it is usually better to **reject** grammar violations; for text data, normalize only per explicit business requirements while still protecting sinks.

### Items to test

- Strings with URL percent-encoding and their form after API framework decoding.
- Composed/decomposed Unicode; case folding and database comparison behavior.
- Trailing newlines, CRLF, tabs, NUL, and invisible spaces.
- Values that look valid after normalization yet were initially invalid: does policy permit them?
- Canonicalized data sent to a queue/worker and parsed a second time.

## 19. Client-side allowlists do not replace server-side validation

An HTML form with `pattern` or JavaScript sharing the backend's regex provides **early feedback**:

```html
<label for="reference">Order reference</label>
<input
  id="reference"
  name="reference"
  required
  maxlength="32"
  pattern="[A-Za-z0-9_-]{1,32}"
/>
```

That is **UX validation**. Other HTTP clients, automation, mobile apps, webhooks, or modified requests can still submit data bypassing the form. The server must **independently enforce schema + regex/full-match**.

At the same time, HTML `pattern` and some backend regexes can differ in syntax, Unicode, or anchoring. Sharing a schema can improve consistency, yet one must never assume **two regex engines share identical semantics**. Regression tests should run shared cases across both frontend and server, especially for newlines, Unicode, and empty values.

### Do not use a disabled button as a control

A "Submit" button enabled only when a regex matches does not replace API authorization. The server also needs authentication, rate limiting, field size limits, and object authorization if the operation affects resources.

### A validator returning `true` confirms only one condition

`true` from a regex allowlist means: **the string belongs to a character set/shape** under the running engine/config. It **does not mean** the name is unique, the object exists, the user is authorized, the code is unexpired, or the data will be safe inside an interpreter.

## 20. Fail closed, validation errors, and "valid-looking" yet dangerous values

For a field like an opaque ID, explicitly reject wrong types, overlong inputs, or values failing to match the entire grammar:

```ts
type ParseResult =
  | { ok: true; value: string }
  | { ok: false; error: "INVALID_ID" };

function parseOrderRef(input: unknown): ParseResult {
  if (typeof input !== "string" || input.length > 32) {
    return { ok: false, error: "INVALID_ID" };
  }

  const match = /^[A-Za-z0-9_-]{1,32}$/u.exec(input);
  if (!match || match[0].length !== input.length) {
    return { ok: false, error: "INVALID_ID" };
  }
  return { ok: true, value: input };
}
```

### Never assume data is "already safe" after validation

| Value passing regex | Why are further checks still needed? |
| --- | --- |
| `admin` | May be a reserved name or system-managed role |
| `another-tenant-id` | Valid grammar, yet unauthorized for the principal |
| `-version` | Valid in `[A-Za-z0-9_-]+`, yet can be interpreted as a command-line **option** |
| `report_2026` | In SQL `LIKE`, `_` carries wildcard semantics if used as a pattern |
| `docs-example-org` | Not a valid URL; never substitute an identifier regex for a URL parser |
| `safe` | Can still be concatenated into template/expression source instead of context |
| `01` | May pass shape checks yet differ from canonical ID `1` when parsed as a number |
| `20269999` | Looks like a digit string, yet is not a valid date |

**A special case:** when using SQL `LIKE`, even a prepared statement does not "neutralize" the meaning of `%` and `_` wildcards in **the pattern value**. That is not SQL syntax injection when parameter binding is used properly, yet it can broaden the query beyond intent. When a feature needs *literal substring search*, escape wildcards per the SQL dialect/API or use appropriate structured search rather than relying on a regex allowlist as a default fix.

### Error rules

- **Wrong type/length/grammar**: return `400`/`422` per API contract; perform no side effects.
- **Valid grammar, unauthorized**: return `403`/`404` per resource protection policy; do not treat as a regex error.
- **Valid grammar, nonexistent/expired value**: return appropriate business error.
- **Regex engine error or timeout**: never convert to `ALLOW`; for security actions, handle under fail-closed policy.
- **Oversized input**: block at gateway/streaming parser if needed, before allocating and running regex across the entire payload.

Do not **log sensitive raw input** in error messages merely because a regex failed to match. An attacker can send newlines/secrets in a grammar-invalid field. Public errors should use stable codes; logs should use bounded, properly encoded structured fields.

## 21. Regex allowlist test matrix

A regex must be tested **against every input variant a client could send**, not just a few short samples typed by the developer.

### Matrix for opaque ID `[A-Za-z0-9_-]{1,32}`

| Test case | Input | Expectation |
| --- | --- | --- |
| Lowercase string | `order_17` | Accept |
| Uppercase and digits | `ORDER-2026` | Accept |
| Minimum length | `A` | Accept |
| Maximum length | 32 allowlist characters | Accept |
| Empty | `""` | Reject |
| Missing field | `undefined`/absent key | Reject if required |
| Null | `null` | Reject |
| Object/array | `{}` / `[]` | Reject, do not implicitly coerce to string |
| Number instead of string | `123` | Reject if contract allows only JSON strings |
| Too long | 33 valid characters | Reject |
| Leading/trailing spaces | `" a"`, `"a "` | Reject, do not auto-trim unless contract specifies |
| Slash/backslash | `a/b` or `a\b` | Reject |
| Quotes | `a"b` or `a'b` | Reject for this ID contract |
| Trailing LF | `"abc\n"` | Reject; verifies `$` trap |
| Mid-string CRLF | `"abc\r\nDEF"` | Reject |
| Tab/NUL | `"a\tb"`, `"a\0b"` | Reject |
| Emoji | `"a🙂b"` | Reject for ASCII ID |
| Accented Unicode letters | `"đơn_hàng"` | Reject for ASCII ID; **do not apply to all display names** |
| Fullwidth characters | Unicode chars resembling ASCII | Per normalization policy; must not bypass grammar |
| Multiline flag | Pattern accidentally enables `m` | Must not accept a single valid sub-line |
| JavaScript global flag | Regex using `g` repeatedly | Test for stability; avoid `lastIndex` state |
| Pattern injection | User literal `a.b` | Must not turn into wildcard when literal search is intended |
| Valid yet unauthorized value | Another tenant's ID | Authorization deny |
| Valid value reaching SQL/shell | ID within allowlist | SQL parameters / fixed argv remain mandatory |

### Matrix for hyphen-separated slug

| Input | Expectation | Reason |
| --- | --- | --- |
| `report` | Accept | One valid alphanumeric group |
| `report-2026` | Accept | Two groups separated by one `-` |
| `a1-b2-c3` | Accept | Multiple valid groups |
| `-report` | Reject | Leading `-` |
| `report-` | Reject | Trailing `-` |
| `report--2026` | Reject | Empty group between two `-`s |
| `Report` | Reject if policy is lowercase | Uppercase outside contract |
| `report_2026` | Reject if slug policy disallows `_` | Do not mix ID grammar with slug grammar |
| `r` repeated over limit | Reject | Total length exceeds quota |

### Matrix for regex pattern/engine

| Test type | Expectation |
| --- | --- |
| Input without metacharacters | Result matches business contract |
| Literal containing `.`/`*`/`[` | Does not unintentionally alter pattern meaning |
| Pattern with nested quantifiers | Not deployed to runtime critical path unreviewed |
| Pattern with optional/overlapping branches | Review ambiguity and cost on failing inputs |
| Very long input | Blocked by size check before regex |
| Engine/version change | Re-test syntax, Unicode, anchors, and performance |
| User-supplied pattern | Runs only through authorized feature, suitable engine, and quotas |

**Do not measure only speed:** a regex with wrong semantics that runs fast can still admit out-of-contract values. The test suite should prioritize **exact accepted value sets** and **preventing input from becoming source**, then evaluate complexity.

## 22. Node.js unit tests: catching full-match and stateful regex bugs

Example using `node:test` and `node:assert/strict`, no network required:

```js
import assert from "node:assert/strict";
import test from "node:test";

const OPAQUE_ID = /^[A-Za-z0-9_-]{1,32}$/u;

function validId(value) {
  if (typeof value !== "string" || value.length > 32) return false;
  const match = OPAQUE_ID.exec(value);
  return match !== null && match[0].length === value.length;
}

test("accepts valid boundary values", () => {
  assert.equal(validId("A"), true);
  assert.equal(validId("A".repeat(32)), true);
  assert.equal(validId("Order_2026-17"), true);
});

test("rejects empty, overlong, and wrong-type inputs", () => {
  assert.equal(validId(""), false);
  assert.equal(validId("A".repeat(33)), false);
  assert.equal(validId(null), false);
  assert.equal(validId(123), false);
  assert.equal(validId({ id: "A" }), false);
});

test("rejects whitespace, CR/LF, and out-of-contract Unicode", () => {
  for (const value of [
    " A", "A ", "A\n", "A\r\n", "A\tB",
    "A/B", "đơn", "A🙂", "A\u0000B",
  ]) {
    assert.equal(validId(value), false, value);
  }
});

test("same input yields identical validation result every time", () => {
  for (let i = 0; i < 20; i++) {
    assert.equal(validId("A_B-9"), true);
    assert.equal(validId("bad value"), false);
  }
});
```

The `"A\n"` test is especially useful for catching cases where `$` matches "right before a final line terminator". Repeated tests help catch cases where someone adds a `g`/`y` flag to a shared regex without managing `lastIndex`.

### Testing literal search without syntax injection

```js
function escapeRegexLiteral(value) {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function literalContains(haystack, needle) {
  if (typeof needle !== "string" || needle.length > 100) {
    throw new Error("INVALID_NEEDLE");
  }
  // When only literal matching is needed, String.includes is simpler than regex.
  return haystack.includes(needle);
}

test("dot in literal is not a wildcard", () => {
  assert.equal(literalContains("a.b", "a.b"), true);
  assert.equal(literalContains("axb", "a.b"), false);
  const re = new RegExp(escapeRegexLiteral("a.b"), "u");
  assert.equal(re.test("axb"), false);
});
```

**Prefer `String.includes` for literal search**. Keeping `escapeRegexLiteral` in the test merely proves that if regex must be used, metacharacters must not retain syntactic roles. Tests should also cover object/null inputs if the public function accepts untrusted data directly.

## 23. Python unit tests: distinguishing search, match, and fullmatch

```python
import re

ID = re.compile(r"[A-Za-z0-9_-]{1,32}")
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")

def valid_id(value: object) -> bool:
    return isinstance(value, str) and ID.fullmatch(value) is not None

def valid_slug(value: object) -> bool:
    return (
        isinstance(value, str)
        and 1 <= len(value) <= 64
        and SLUG.fullmatch(value) is not None
    )

def test_id_boundaries() -> None:
    assert valid_id("A")
    assert valid_id("A" * 32)
    assert not valid_id("")
    assert not valid_id("A" * 33)
    assert not valid_id("a\n")
    assert not valid_id("a\r\nb")
    assert not valid_id("a b")
    assert not valid_id("đơn")
    assert not valid_id(None)

def test_slug_grammar() -> None:
    assert valid_slug("report-2026")
    assert valid_slug("a")
    for value in ["-a", "a-", "a--b", "A", "a_b", "a" * 65]:
        assert not valid_slug(value)

def test_substring_matching_is_not_validation() -> None:
    assert ID.search(" a ") is not None
    assert ID.match("a\nforged") is not None
    assert ID.fullmatch(" a ") is None
    assert ID.fullmatch("a\nforged") is None

def test_normalization_policy_is_explicit() -> None:
    import unicodedata

    raw = "e\u0301"   # e + combining accent.
    normalized = unicodedata.normalize("NFC", raw)
    assert raw != normalized
    assert not valid_id(raw)
    assert not valid_id(normalized)  # This ASCII-only field rejects é.
```

The `test_*` functions can be run with pytest in a pytest-enabled project. The example intentionally illustrates an **ASCII-only ID**: do not conclude that `é` should be barred from personal names, international slugs, or place names. For other contracts, tests must adapt.

### Why are boundary tests more important than attack payload lists?

If regex validation has a **full-match** bug, simply testing `"a\n"` or `" a "` suffices to prove the bug—no SQL/shell/XSS exploit payload is needed. If data after matching is concatenated into interpreter source, fix **the parser boundary** and add integration tests at the sink; do not offload that responsibility onto regex.

## 24. Integration tests and property-based testing: proving invariants

A regex allowlist often sits between **the HTTP parser**, schema validator, business service, database, and output formatter. Unit tests verifying the pattern are necessary, yet insufficient to prove the entire endpoint protects properly.

### Integration test steps for an API accepting an order reference

1. Send requests directly from an HTTP client, **bypassing frontend validation**.
2. Send wrong-type inputs like `null`, numbers, objects/arrays; verify the API rejects without silent coercion.
3. Send empty string, 33 characters, whitespace, trailing newline, CRLF, and out-of-contract Unicode.
4. Verify the server **does not write to the database, publish to a queue, or invoke shell/renderers** when rejected.
5. Send a syntactically valid ID belonging to another user/tenant; verify authorization denial.
6. Send a syntactically valid but nonexistent ID; verify a business error rather than assuming "regex guaranteed the ID exists".
7. If the field is used in SQL, verify prepared statement/query API receives the ID as a **value**, not SQL source.
8. If the field is passed to another worker, verify the worker still respects **the field contract** and uses the ID with proper permissions and context.
9. Verify responses/logs do not reflect raw invalid input as HTML or cause log forging.

### End-to-end test diagram

```mermaid
flowchart LR
    A["Test HTTP client"] --> B["API parse and schema"]
    B --> C["Regex fullmatch / enum"]
    C --> D["Authorization"]
    D --> E["DB/service with safe APIs"]
    E --> F["Encoded response/log"]
    A -.-> N["Cases: null, CRLF, Unicode, overlong"]
    N --> B
    E -.-> S["Spy side effects / tenant fixtures"]
```

### Property-based testing

Instead of hand-picking only a few inputs, generate **many short, bounded strings**:

- Every string formed from allowlist characters of length 1–32 must be accepted.
- Every string containing at least one character **outside the allowlist** must be rejected when no normalization policy alters meaning.
- Empty/over-limit strings must be rejected.
- Results must remain stable across repeated runs on the same input.
- If JSON input is not a string, the validator must not throw unhandled errors or implicitly coerce types outside the contract.

Illustrative **invariant test** in JavaScript (not a full fuzzing library):

```js
import assert from "node:assert/strict";

const allowed = "ABCxyz019_-";
const rejectedChars = " /!<>\n\r\t";

for (let length = 1; length <= 32; length++) {
  const validValue = allowed
    .repeat(Math.ceil(length / allowed.length))
    .slice(0, length);
  assert.equal(isValidOpaqueId(validValue), true);

  for (const rejected of rejectedChars) {
    assert.equal(isValidOpaqueId(validValue + rejected), false);
  }
}

assert.equal(isValidOpaqueId("A".repeat(33)), false);
```

This example uses a finite character table and small trial count; production tests can use a maintained property-based testing library and add Unicode, normalization, byte limits, and boundary cases. Do not generate unbounded large inputs to "performance-fuzz" a shared service.

### Reviewing two distinct invariants

**Regex invariant:** accepted data matches the exact defined set of values/grammar.

**Injection prevention invariant:** that data cannot alter interpreter syntax, bypass permissions, trigger out-of-contract side effects, or become arbitrary HTML/regex/template source. These two conditions must have **separate** tests.

## 25. Safe regex performance testing and ReDoS prevention in CI

When a regex is modified, ReDoS risk must be evaluated without hanging the pipeline:

1. **Static review:** look for nested quantifiers, overlapping alternatives, backreferences, unbounded wildcards, and complex lookarounds.
2. **Input/pattern limits:** block oversized fields before regex, and enforce quotas for user-definable patterns.
3. **Identify the engine:** Python `re`/Java/JavaScript exhibit backtracking traits; Go `regexp` (RE2-based) differs in features and complexity.
4. **Test with bounded inputs:** start with very short strings, testing both matching and near-miss failing inputs; do not run long "worst-case" tests to find hang thresholds on shared runners.
5. **Real isolation/timeout:** if users can write regexes, consider separate processes and CPU/memory caps, not just `Promise.race` on the same event loop.
6. **Track production metrics:** timeouts, tail latency, field sizes, and evaluation counts, without logging sensitive raw payloads as metric labels.
7. **Regression on dependency upgrades:** regex semantics and performance can change across engine/version updates.

### Why `Promise.race` cannot stop a synchronous regex

In Node.js, `RegExp.test` can execute **synchronously on the JavaScript thread**. If matching occupies CPU and does not yield control back to the event loop, a timeout promise scheduled on the same thread **cannot intervene immediately**. This is why a design supporting **arbitrary user patterns** should consider complexity-bounded engines or isolating work in a process/worker with real cancellation.

### Do not benchmark with long attack inputs on real products

A risky expression like `^(a+)+$` only needs to be **structurally identified** and evaluated in an isolated research environment using short, quota-limited strings. Do not use scripts generating hundreds of thousands of characters or infinite loops to prove ReDoS on production. The goal of Step 4 is **understanding and defending**, not saturating systems.

## 26. Real-world scenarios and how to analyze them

### Scenario A — Regex with `^` and `$` still accepts trailing LF

A JavaScript backend uses `/^[A-Za-z0-9_-]{1,32}$/u.test(input)` and assumes it validated the whole string.

**Analysis:** `$` can match right before a trailing line terminator. Add a regression test for `"abc\n"` and perform semantically accurate **full-match** (checking span/length or equivalent API), without multiline mode. This defense is independent of downstream SQL/HTML contexts.

### Scenario B — Regex permits any column name as long as it is letters only

An API takes `sortBy` from the request, checks `^[a-z]+$`, and interpolates it into `ORDER BY`.

**Analysis:** The regex excludes semicolons yet still allows users to choose **an internal column** or an out-of-scope key. Use an **enum key → SQL identifier literal** mapping, and if columns are role-restricted, enforce authorization. Character regexes do not replace a business allowlist.

### Scenario C — Order code passed as a shell argument

A code `-help` matches the allowlist `[A-Za-z0-9_-]+` and is passed as the first argument to a CLI tool accepting options.

**Analysis:** Even without shell metacharacters, a leading `-` can be interpreted by the program as an option flag. Use fixed executable/argv, validate argument semantics, pass `--` where the tool supports it in context, or map codes to server-generated files/IDs; prevent data from choosing flags.

### Scenario D — Hand-written email regex rejects valid addresses

A system restricts emails to `[a-z]+@[a-z]+.com` and considers it a "security regex".

**Analysis:** The policy rejects many valid addresses and neither proves the mailbox exists nor proves user ownership. Use a product-appropriate parser/validator, domain/length rules, and email verification when needed. SQL/mail-header injection defenses must be handled at their respective sinks.

### Scenario E — Users can select a regex to filter logs

A dashboard accepts a raw `pattern` from the browser and runs a backtracking regex over millions of log messages.

**Analysis:** This is a **regex-source-accepting** feature carrying ReDoS risk. It cannot be solved by a regex allowlist on message data. Consider literal search, a small DSL, a linear-time engine, pattern size/complexity limits, quotas, and isolation. The dashboard also needs authorization and data scoping before searching.

### Scenario F — Vietnamese names rejected by an ASCII allowlist

A username/name form requires `[A-Za-z ]+`, rejecting `Nguyễn` and many other valid names.

**Analysis:** This can be a **contract design flaw**, not an injection defense success. Use an appropriate Unicode policy, size limits, and control-character constraints as needed; when rendering, use HTML escaping/text nodes, and when querying DB, use parameters. Do not sacrifice valid data to avoid fixing interpreter boundaries.

### Scenario G — Validation runs before a second URL decode

A service checks that a raw string contains only allowed characters; a downstream helper decodes another layer and uses a different result.

**Analysis:** Validation no longer applies to the value actually used. Define a parse/normalization contract, **validate the canonical value**, and avoid unintended double decoding. For URLs or file paths, use dedicated parsers/resolvers instead of identifier regexes.

### Scenario H — Fast regex, yet another resource is leaked

User A submits a document ID belonging to Tenant B; the ID is validly formatted and the regex takes minimal CPU.

**Analysis:** The issue is **object-level authorization**, not ReDoS or allowlisting. Verify principal/action/resource/tenant before returning data. Regex cannot verify ownership.

### Scenario I — A dot in a search term is treated as a wildcard

An API supports searching for the literal string `a.b` but constructs `new RegExp(userQuery)`.

**Analysis:** User input has become **regex syntax**; the dot is interpreted with regex semantics rather than as a literal character. Use `String.includes` or escape metacharacters with an appropriate API. If search intentionally supports regex, enforce dedicated policies/quotas.

### Scenario J — Regex on the client, backend trusts the request

A React form blocks usernames with spaces, yet the backend endpoint inserts the username straight into the DB relying solely on frontend code.

**Analysis:** The client is not a security boundary. The backend must execute runtime schema/full-match validation, uniqueness/authorization checks, and parameterization. Test HTTP requests directly without going through the UI to verify.

## 27. Regex allowlist review checklist

### Contract correctness

1. Does the field have a **genuinely clear grammar**, or is a parser/enum better than regex?
2. Does the regex derive from type/length/character requirements rather than a blacklist of specific payloads?
3. Are empty/missing/null values and type coercion clearly defined?
4. Is **full-string match** checked via the proper API/engine, including trailing newlines?
5. Is an inappropriate `m` flag omitted, and are stateful `g`/`y` flags avoided in validation?
6. Is total **length** checked in the required unit (bytes, code points, graphemes)?
7. Does it avoid `*` accidentally accepting empty strings or `\w`/`\d`/`\s` expanding beyond policy?
8. Is the pattern simple, bounded, and explainable to reviewers?
9. Are Unicode normalization, case folding, confusables, and uniqueness policies clear if required by business logic?
10. After normalization, is data validated/stored/compared/authorized under the **exact same representation**?

### Injection and ReDoS prevention

11. Is the regex pattern **code-owned**, never concatenating raw data into regex source?
12. When users submit literal searches, are string operations or engine-specific literal escaping used?
13. If users may author arbitrary regexes, are identity/authorization, engine choice, pattern/input quotas, and isolation enforced?
14. Does the pattern avoid nested quantifiers, ambiguous alternatives, and suspicious backtracking constructs when unneeded?
15. Are request/field sizes bounded before running regexes or resource-intensive processing?
16. Do timeouts/cancellations **genuinely stop** the regex engine in the active runtime?
17. Are regex-validated values still treated strictly as **data** in SQL, NoSQL, shell argv, templates, and output DOM?
18. Do `sortBy`/`operator`/`templateKey` fields use enums/mappings to code-owned literals instead of letting raw strings choose structure?
19. Does authorization check principal, action, object, and tenant **after format verification**?

### Testing and operations

20. Do unit tests cover valid/invalid/boundary/type/newline/Unicode cases?
21. Do regression tests catch differences among `search`, `match`, and `fullmatch` in the language used?
22. Are inputs with regex metacharacters tested when the feature only needs literal search?
23. Are repeated calls tested to uncover stateful regexes and concurrency bugs?
24. Do integration tests send requests **bypassing the frontend**, verifying zero side effects on rejection?
25. Are authorization tests present for validly formatted IDs belonging to wrong tenants or unauthorized resources?
26. Is frontend/backend consistency tested when different regex engines are involved?
27. Are logs/error responses protected against raw secrets, newline injection, and oversized payloads?
28. When updating runtimes/regex engines/schemas, are regression tests re-run and performance re-reviewed?
29. Do QA reports record the engine, version, regex flags, input bounds, and test scope rather than merely saying "regex passed"?

## 28. Summary

A **regex allowlist is a tool for describing grammar-valid data**, most effective when fields are short, simple, and well-defined like opaque IDs, slugs, or business codes. It is not a universal filter for "all dangerous characters" across every language and interpreter.

A sound design combines:

- **Clear contracts:** types, character sets, lengths, Unicode/normalization, and empty-value rules.
- **Engine-accurate full matching:** Python `re.fullmatch`, Java `Matcher.matches()`, JavaScript full-span checks or equivalent APIs, Go regexp with full-span/anchors.
- **Performance-safe regex:** simple patterns, bounded inputs, avoiding ambiguous backtracking, and refusing arbitrary regex patterns unless necessary.
- **Distinguishing literals from pattern source:** when users only provide search keywords, prevent them from controlling regex syntax.
- **Dedicated parsers when appropriate:** URLs, emails, file paths, dates, HTML, and structured formats must not be crammed into a simple regex.
- **Defense at every sink:** SQL parameterization, fixed executable + argv, trusted template sources, contextual output encoding, and authorization.
- **Multi-layered testing:** valid/invalid edge cases, multiline/newlines, Unicode, client bypasses, ReDoS review, and side-effect checks.

**Remember:** *A regex allowlist answers "does this string have the permitted shape?"—it does not answer "what permissions does this string carry, and will the next parser treat it as data or as a command?"* A good regex must live inside a data design with explicit contracts, safe parser boundaries, and context-aware regression testing.
