# Regular expression injection: keeping data from becoming regex syntax

## 1. What is regular expression injection?

A **regular expression (regex)** is a language for describing text patterns. Applications use regex to validate input formats, search, filter data, split fields, and replace strings. Characters such as `.`, `*`, `+`, `?`, `|`, `(`, `[`, `^`, and `$` carry **regex syntax** meaning, not necessarily ordinary data character meaning.

**Regular expression injection** occurs when a value from an untrusted source is placed into **regex pattern source** without preserving the data/syntax boundary, allowing the sender to alter the meaning of the expression. An application that only needs to match an account name, order code, or search phrase can inadvertently let users control **alternation, quantifiers, grouping, anchors, or character classes**.

For example: the backend wants to check whether a username matches the exact string entered by the caller. The code concatenates that string into `new RegExp("^" + input + "$")`. If `input` contains `|` or `.*`, it is no longer just a name to match—it can become **part of the matching program**.

The **Regex and ReDoS** chapter in the **Injection Prevention** module examines two related but non-identical threats:

- **Regex injection:** the user controls regex syntax outside the contract, broadening/narrowing conditions or changing which data is selected.
- **Regular Expression Denial of Service (ReDoS):** the matching process consumes abnormal CPU/time, often involving patterns capable of excessive backtracking and suitably chosen input.

Regex injection **can lead to ReDoS** if the sender can craft an expensive pattern, yet a **fixed** regex can still suffer from ReDoS when given adversarial input. Therefore, **escaping data to prevent regex injection does not automatically fix all ReDoS vulnerabilities**.

### Learning objectives

After this lesson, readers can:

1. Identify where input is treated as a **literal value** and where it is compiled as a **regex pattern**.
2. Distinguish the effects of alternation, grouping, quantifiers, anchors, flags, and other regex syntax.
3. Replace dynamic regex with **string comparison**, `includes`, `startsWith`, `endsWith`, or fixed patterns when business logic does not require regex.
4. When a literal must be interpolated into a pattern, use the **escaping API specific to the regex engine**, such as JavaScript `RegExp.escape`, Java `Pattern.quote`, Python `re.escape`, and .NET `Regex.Escape`.
5. Understand the difference between pattern escaping, replacement-string escaping, input validation, and authorization.
6. Assess performance risks when using user-authored regexes or fixed regexes with poor backtracking behavior.
7. Design regression tests proving special input cannot alter selection logic while bounding resources.

## 2. Where do data and regex source differ?

For a product name search feature, the data might be:

```text
Phrase the user wants to search:
    C++ (Beginner)

Business meaning:
    Find the exact character string C++ (Beginner)

Meaning if converted directly into regex:
    +  is a quantifier
    ( ) is a group
    consecutive + signs can make the pattern invalid
```

Some common regex characters:

| Character / construct | Typical meaning in many regex engines | Risk when coming from input |
| --- | --- | --- |
| `.` | Represents a single character depending on matching mode | Input becomes a wildcard, not a literal dot. |
| `*`, `+`, `?` | Quantifiers or related syntactic elements | Expands match count; can cause syntax errors or performance issues. |
| `|` | Alternation | Splits into matching branches outside the policy. |
| `( )` | Group/capture and various extended constructs | Alters scope, operator precedence, captures, or conditions. |
| `[ ]` | Character class | Turns a set of characters into its own grammar. |
| `^`, `$` | Anchors, semantics depend on engine/flags | Creates, removes, or changes match positions. |
| `\` | Escape or start of special syntax | Affects syntax, backreferences, classes; can cause parse errors. |
| `{m,n}` | Quantifier with repetition range | Alters pattern width and matching cost. |
| `(?=...)`, `(?!...)` | Lookaround in supporting engines | Adds conditions unintended by the application. |
| `\1`, `\k<name>` | Backreference in supporting engines | Adds constraints or complicates backtracking. |

**Note:** each engine has its own grammar, flags, and behavior. JavaScript, Java `java.util.regex`, Python `re`, .NET `Regex`, and RE2-based systems do not support the exact same feature set. Do not build a one-size-fits-all "escape all regex" helper using a few replace calls and assume it works across every engine and every position.

### Separating three concepts

- **Pattern source:** the string to be compiled, e.g., `"^a.*b$"`; special characters carry regex meaning.
- **Input string:** the string passed to the matcher to search/check, e.g., `"axxxb"`; it does not automatically become regex syntax.
- **Replacement:** the string used to replace matched results; many APIs have their **own placeholder language** such as `$1` or `\1`.

Preventing pattern injection does not automatically solve **replacement-string injection** or the effects of data at downstream sinks.

## 3. Trust boundary and commonly overlooked sources

```mermaid
flowchart TD
    A["HTTP / DB / API / config / LLM"] --> B{"How is the input used?"}
    B -->|"Concatenated into pattern source"| C["Regex compiler / parser"]
    C --> D["Search, filter, or validation logic is altered"]
    D --> E["Bypass, wrong filtering, exceptions, CPU overload"]
    B -->|"Literal value"| F["Validate length/type + direct comparison"]
    B -->|"Literal inside a genuinely needed pattern"| G["Escape per engine and position"]
    G --> H["App-managed pattern"]
    H --> I["Matcher with engine-appropriate quota/timeout"]
    F --> J["Result conforms to contract"]
    I --> J
```

Untrusted sources can include:

- Search queries, path/query parameters, JSON bodies, filenames, emails, usernames.
- Data in the database entered by customers and later used by a worker as a regex (**second-order injection**).
- Rule/filter configuration from a CMS, admin portal, or partner API.
- Log search UIs, SIEM dashboards, and keyword-based event filtering APIs.
- Field names or expressions generated by plugins, AI/LLMs, or external configuration.
- A value that was "HTML-escaped" or "SQL-sanitized": those operations **do not prove it is safe in regex grammar**.

What to look for in code review is not just `RegExp(...)`. There may be **indirect regex construction** in frameworks, database filters, string transformation utilities, route parsers, and search libraries.

## 4. Anti-pattern: concatenating raw input into an expression

### 4.1. JavaScript building regex from username

```js
function unsafeExactMatch(rawUsername, candidate) {
  // UNSAFE: raw data enters the pattern source.
  const pattern = new RegExp("^" + rawUsername + "$");
  return pattern.test(candidate);
}
```

If `rawUsername` is `alice`, the application intends to match only that username. But if the user sends `alice|.*`, the pattern becomes:

```regex
^alice|.*$
```

Because **alternation has lower precedence than concatenation**, the expression above has two branches: `^alice` or `.*$`. The second branch can match other strings, altering the "match only the entered username" policy.

This is a safe example to **illustrate logic bypass on dummy data**, without needing to send payloads to a real service. The root problem is not merely missing parentheses; if fixed to `^(?:` + rawUsername + `)$` while still using raw source, the input `|.*` still carries alternation/wildcard meaning.

### 4.2. Dynamic pattern in permission checks

```js
// UNSAFE: role is stored as text but parsed as regex.
function unsafeRoleAllowed(rawExpectedRole, actualRole) {
  return new RegExp(rawExpectedRole).test(actualRole);
}
```

If the goal is to check role **equality**, regex introduces unnecessary expressive power. The caller could decide whether to use alternation, wildcards, or partial matching. For **authorization**, use enums/IDs from the identity layer and direct comparison, never letting the client dictate the regex.

**The right approach for equality checks:**

```js
function isRoleAllowed(expectedRole, actualRole) {
  if (typeof expectedRole !== "string" ||
      typeof actualRole !== "string") {
    return false;
  }
  return expectedRole === actualRole;
}
```

However, `expectedRole` in a real authorization system must come from **verified server policy**, not arbitrarily from the request. String comparison is safe against regex injection, but **it does not protect authorization if the policy itself is user-controlled**.

### 4.3. Pattern source from a database

```java
// UNSAFE if keyword contains user-modifiable data.
String pattern = ".*" + keywordFromDatabase + ".*";
boolean matches = Pattern.compile(pattern)
                         .matcher(description)
                         .matches();
```

Data from a database does not automatically become a trusted source. If a user can edit `keyword` and the system later applies it in a batch job, the vulnerability can surface **during later processing**. In Java, `String.contains(keywordFromDatabase)` typically fits literal substring search better than regex.

## 5. When is regex completely unnecessary?

The safest option is **not using an expression engine** when the requirement is simply literal comparison.

| Need | Preferred API | Why is it better than dynamic regex? |
| --- | --- | --- |
| Username/role equality | `a === b` (JS), `String.equals` (Java) | No regex grammar for injecting operators. |
| Find a literal phrase | `includes` / `contains` | Does not treat `.`, `+`, `|` as metacharacters. |
| Starts with prefix | `startsWith` | No need to build `^input`. |
| Ends with suffix | `endsWith` | No need to build `input$`. |
| Choose one of several conditions | Enum/allowlist/rule map | Logic is decided by code, easy to authorize. |
| Validate a fixed format | Reviewed **constant** regex | Does not compile source from input. |
| Search over large datasets | Typed parameterized search API | Can be optimized/indexed, prevents raw regex from exceeding scope. |

### TypeScript example: literal search and size limits

```ts
export function containsLiteral(
  rawHaystack: unknown,
  rawNeedle: unknown
): boolean {
  if (typeof rawHaystack !== "string" ||
      typeof rawNeedle !== "string" ||
      rawHaystack.length > 10_000 ||
      rawNeedle.length === 0 ||
      rawNeedle.length > 128) {
    throw new Error("INVALID_SEARCH_INPUT");
  }

  return rawHaystack.includes(rawNeedle);
}
```

`containsLiteral("C++ (Beginner)", "C++")` searches for the exact three characters `C++`, without interpreting `+` as a quantifier. If the business logic requires case-insensitive search, you must decide **locale, Unicode normalization, and case folding** appropriate to the system's data. Using simple `toLowerCase()` has limitations in some languages; do not silently turn an "exact account name match" requirement into case-insensitive matching.

**Note:** `includes("")` returns `true` in JavaScript; therefore, the example rejects an empty needle by contract rather than letting default behavior dictate business logic.

## 6. JavaScript: using RegExp.escape when a literal must be interpolated

Sometimes the UI genuinely needs keyword highlighting with regex or needs to build an expression with multiple fixed parts. If regex **must** be used, the user-supplied value segment must be treated as a **literal**, not a regex fragment.

### 6.1. Dedicated API: RegExp.escape

Modern JavaScript provides `RegExp.escape(string)` to produce a pattern string representing the literal input according to the API's semantics. This API may not exist in older runtimes, so you must verify support or use a **maintained, tested standard polyfill**, rather than substituting a simplified regex replace and assuming equivalence.

Illustrative example with a fail-closed branch:

```js
function makeLiteralSearchRegex(rawQuery) {
  if (typeof rawQuery !== "string" ||
      rawQuery.length < 1 ||
      rawQuery.length > 100) {
    throw new Error("INVALID_QUERY");
  }

  if (typeof RegExp.escape !== "function") {
    throw new Error("REGEXP_ESCAPE_UNAVAILABLE");
  }

  // "C++" is treated as three literal characters, not syntax.
  return new RegExp(RegExp.escape(rawQuery), "gu");
}

function hasLiteralSubstring(text, rawQuery) {
  if (typeof text !== "string" || text.length > 10_000 ||
      typeof rawQuery !== "string" ||
      rawQuery.length < 1 || rawQuery.length > 100) {
    throw new Error("INVALID_SEARCH_INPUT");
  }

  // No regex needed for this use case; includes is sufficient.
  return text.includes(rawQuery);
}
```

In the code above, `makeLiteralSearchRegex` is useful if the feature later needs an iterator to locate match positions via `matchAll` or `exec`. For plain literal matching, `includes` remains the clearer choice.

### 6.2. Caution when using regex with the `g` flag

A regex with `g` or `y` maintains `lastIndex` state. Calling `test` multiple times on **the same instance** without managing `lastIndex` can produce different results across calls, even when the input is unchanged.

```js
const pattern = /a/g;

pattern.test("a"); // true
pattern.test("a"); // subsequent call may be false due to lastIndex
```

When you only need a boolean check on a string, avoid `g` and `y` or use an appropriate API/instance. Do not assign a `g` regex to a singleton validator and assume it is always stateless.

### 6.3. Do not use escaping as a substitute for permission checks

These are two separate questions:

1. **Is the regex safely constructed from a literal?** `RegExp.escape` helps enforce the pattern source boundary.
2. **Is the caller authorized to select that value/field/check type?** Authorization, schemas, and enums must be checked separately.

Even when an input is properly escaped, the application can still disclose unauthorized information if it lets users arbitrarily choose confidential fields to search.

## 7. Java: Pattern.quote to preserve literal characters

Java `java.util.regex.Pattern` provides `Pattern.quote` to turn a string into a literal pattern. This API handles special characters according to Java regex semantics, including cases where the literal contains characters resembling the quoting mechanism's delimiter.

### 7.1. Literal search

```java
import java.util.regex.Pattern;

public final class SafeRegexSearch {
    public static boolean containsLiteral(
            String text,
            String rawTerm
    ) {
        if (text == null || rawTerm == null
                || text.length() > 10_000
                || rawTerm.isEmpty()
                || rawTerm.length() > 128) {
            throw new IllegalArgumentException("Invalid input");
        }

        // Literal substring search; no dynamic pattern needed:
        return text.contains(rawTerm);
    }

    public static boolean matchesLiteralRegex(
            String candidate,
            String rawExpected
    ) {
        if (candidate == null || rawExpected == null
                || candidate.length() > 256
                || rawExpected.length() > 256) {
            throw new IllegalArgumentException("Invalid input");
        }

        Pattern pattern = Pattern.compile(
            "\\A" + Pattern.quote(rawExpected) + "\\z"
        );
        return pattern.matcher(candidate).matches();
    }
}
```

Here `Pattern.quote(rawExpected)` keeps the input as a literal. `\\A` and `\\z` are anchors in **Java string source** representing `\A` and `\z` in **Java regex**, used to illustrate full-string matching.

When the task is genuinely just checking equality of two strings, `candidate.equals(rawExpected)` is simpler, faster, and clearer than regex. The `Pattern.quote` example illustrates how to **compose** a literal into a pattern when the feature requires regex.

### 7.2. Do not confuse Pattern.quote with escaping for HTML or SQL

`Pattern.quote` is only for **regex patterns** in Java. It does not replace parameterized SQL queries, HTML output encoding, URL validation, shell argument separation, or escaping in JavaScript/PCRE. Do not carry the output of `Pattern.quote` over to another regex engine without checking semantics.

### 7.3. Pattern.quote does not make the surrounding regex automatically safe

If the code concatenates quoted input into **a trusted pattern fragment that is itself highly complex**, you still need to review the structure and performance of the outer pattern. Escaping prevents users from altering syntax, but it does not prove the engine runs in linear time.

## 8. Python: re.escape and fullmatch

Python `re.escape` produces a pattern that can match a literal string using the Python regex engine.

```python
import re

def find_literal(text: str, raw_term: str) -> bool:
    if not isinstance(text, str) or not isinstance(raw_term, str):
        raise TypeError("Text and term must be strings")
    if not raw_term or len(raw_term) > 128 or len(text) > 10_000:
        raise ValueError("Invalid search input")

    # Even simpler than regex when only searching for a substring:
    return raw_term in text

def find_literal_with_regex(text: str, raw_term: str) -> bool:
    if not isinstance(text, str) or not isinstance(raw_term, str):
        raise TypeError("Text and term must be strings")
    if not raw_term or len(raw_term) > 128 or len(text) > 10_000:
        raise ValueError("Invalid search input")

    compiled = re.compile(re.escape(raw_term))
    return compiled.search(text) is not None
```

When you want to validate the **entire input** against a fixed regex, use `re.fullmatch` instead of `re.match` if business logic does not accept prefix matches:

```python
import re

# Fixed pattern managed by the application:
USERNAME_PATTERN = re.compile(r"[A-Za-z0-9_]{3,32}")

def is_valid_username(raw: str) -> bool:
    if not isinstance(raw, str):
        return False
    return USERNAME_PATTERN.fullmatch(raw) is not None
```

This example avoids a common mistake: `re.match` only checks from the start of the string and can accept trailing characters; use `fullmatch` when policy requires the entire string to be valid. If Unicode usernames are desired, design explicit grammar, normalization, and canonicalization rules rather than simply changing the regex and overlooking account uniqueness requirements.

**Do not use `re.escape` to escape replacement strings** for `re.sub`. The replacement language has different rules; see the dedicated section on replacement injection.

## 9. .NET: Regex.Escape, timeout, and engine limits

.NET provides `Regex.Escape` to quote a literal string according to the `System.Text.RegularExpressions` grammar. If only literal comparison is needed, `String.Equals` or `String.Contains` is usually more appropriate.

```csharp
using System;
using System.Text.RegularExpressions;

public static class SafeRegexQuery
{
    public static bool ContainsLiteral(
        string text,
        string term
    )
    {
        if (text is null || term is null ||
            term.Length is < 1 or > 128 ||
            text.Length > 10_000)
        {
            throw new ArgumentException("Invalid search input");
        }

        string escaped = Regex.Escape(term);

        // Timeout is additional defense against excessive processing.
        return Regex.IsMatch(
            text,
            escaped,
            RegexOptions.CultureInvariant,
            TimeSpan.FromMilliseconds(100)
        );
    }
}
```

**Timeout** bounds the budget per match in this API, but it does not replace keeping pattern structure safe, limiting length, limiting concurrency, or enforcing business authorization. The 100 ms value is **illustrative** only and should be chosen based on workload/SLI and tested in a real environment.

In compatible .NET versions, `RegexOptions.NonBacktracking` supports a defined set of constructs by avoiding classic backtracking. Do not assume it handles every feature such as backreferences/lookarounds in the same way, and do not treat it as an "always safe when enabled" switch for user-authored regexes. If a pattern requires features unsupported by the engine, change the design/grammar or choose an appropriate engine.

## 10. Pitfalls when building patterns from multiple components

### 10.1. Server-defined prefix/suffix

Suppose business logic needs to match tokens of the form `prefix:ID`, where `prefix` is chosen by the user while `ID` and the separator are fixed.

Instead of:

```js
// UNSAFE: rawPrefix alters regex syntax.
const pattern = new RegExp("^" + rawPrefix + ":[0-9]+$");
```

Choose one of two approaches:

**Approach A — do not use dynamic regex:**

```js
function matchesToken(rawToken, rawPrefix) {
  if (typeof rawToken !== "string" ||
      rawToken.length > 256 ||
      typeof rawPrefix !== "string" ||
      rawPrefix.length < 1 || rawPrefix.length > 20 ||
      !/[A-Za-z]/.test(rawPrefix[0]) ||
      /[^A-Za-z0-9_-]/.test(rawPrefix)) {
    return false;
  }

  const colon = rawToken.indexOf(":");
  if (colon < 0 ||
      rawToken.slice(0, colon) !== rawPrefix) {
    return false;
  }

  const digits = rawToken.slice(colon + 1);
  return digits.length > 0 && !/[^0-9]/.test(digits);
}
```

**Approach B — keep input as a literal during composition:**

```js
function matchesTokenWithRegex(rawToken, rawPrefix) {
  if (typeof rawToken !== "string" ||
      rawToken.length > 256 ||
      typeof rawPrefix !== "string" ||
      rawPrefix.length < 1 || rawPrefix.length > 20) {
    return false;
  }
  if (typeof RegExp.escape !== "function") {
    throw new Error("REGEXP_ESCAPE_UNAVAILABLE");
  }

  const pattern = new RegExp(
    "^(?:" + RegExp.escape(rawPrefix) + "):[0-9]+$"
  );
  const match = pattern.exec(rawToken);
  return match !== null && match[0] === rawToken;
}
```

Both examples bound `rawToken` and check the entire value. **Do not blindly rely on `$` across all flags/engines**: in JavaScript, `$` can also match before a trailing line terminator in certain cases. That is why Approach A avoids anchors when checking the digit string, while Approach B verifies `match[0] === rawToken` after using `exec`. Approach A also restricts the prefix grammar; Approach B only keeps the prefix literal, so an additional character-set policy is needed if business logic requires the same prefix format as Approach A.

### 10.2. Field names and operators are not literals

If the caller can choose `field` or `operator`, **escaping values** does not restrict those structural choices.

```text
Request from client:
    field: "email"
    op: "contains"
    value: "a+b"

Server design:
    allowedFields: ["email", "displayName"]
    allowedOps: ["equals", "contains"]
    value: validated string
    execution: literal comparison or fixed function

Do not accept:
    field: arbitrary property path
    op: raw regex fragment
    value: arbitrary regex source
```

Using enums and handler registries restricts **both field selection and matching behavior**, not just characters inside `value`.

### 10.3. Anchoring and precedence

A pattern like `^a|b$` is not equivalent to `^(a|b)$`. An ungrouped alternation can accidentally turn an "entire string must be a or b" check into "starts with a or ends with b".

With the JavaScript `m` flag, `^` and `$` can operate on line boundaries. When validating formats at a security boundary, avoid enabling the `m` flag on client request; use parser/validation APIs that ensure **the entire value** conforms to the policy grammar.

## 11. Regex injection through implicit APIs and differing engines

Some APIs accept a string but may treat it as regex source or convert it into a regex depending on language behavior.

### JavaScript String.match

```js
const input = "a.b";

// DO NOT use when literal match is intended:
const found = "aXb".match(input);

// More direct and clear for literals:
const literalFound = "aXb".includes(input);
```

`String.prototype.match` accepts a `RegExp`, but a non-regex argument may be converted into a regex according to the API's rules; if the string contains metacharacters, its semantics differ from `includes`. Do not use `match(rawUserString)` as though it always performs a literal character search.

### Java Pattern, Python re, .NET Regex

| Runtime | Pattern API | Literal quote API | Notes |
| --- | --- | --- | --- |
| JavaScript | `new RegExp(pattern)`, `match(pattern)` | `RegExp.escape` on supported runtimes | `g`/`y` hold `lastIndex` state; version support must be checked. |
| Java | `Pattern.compile(pattern)`, `String.matches(regex)` | `Pattern.quote` | `String.matches` takes a regex, not a literal string. |
| Python | `re.compile(pattern)`, `re.search(pattern, s)` | `re.escape` | `re.fullmatch` differs from `match` or `search`. |
| .NET | `new Regex(pattern)`, `Regex.IsMatch` | `Regex.Escape` | Supports match timeout; `NonBacktracking` capability depends on runtime/pattern. |
| Search/database | Regex filter/query operator | API and engine dependent | Parameterized SQL only separates **SQL syntax**; it does not automatically make a regex parameter literal. |

**SQL/database example:** an application using a parameterized query to pass a pattern into a database regex operator may be safe from **SQL injection**, but if the intent is to search for a **literal substring**, the pattern value can still carry regex meaning. You must inspect the operator's grammar and use the appropriate feature for literal search or quote according to the exact database regex engine. Do not bring Java's `Pattern.quote` into PostgreSQL or another engine as a default solution.

## 12. Regex injection differs from ReDoS but can combine with it

### 12.1. A fixed regex can still suffer from ReDoS

Academic example:

```regex
^(a+)+$
```

The pattern contains nested quantifiers. In backtracking engines, a string consisting of many `a`s followed by a **non-matching** character can force the engine to try numerous grouping splits before failing, causing processing time to grow rapidly.

Do not use very long inputs to test directly on a production server. To study this in a lab, use **short inputs, time quotas, isolated workers, and observe growth with length**.

When business logic only checks "one or more `a`s", a simpler expression is:

```regex
^a+$
```

However, review work does not stop at removing one quantifier. You must evaluate the entire pattern, engine/flags, overlapping alternation groups, lookarounds, backreferences, input length, and whether the regex is repeated inside a large processing loop.

### 12.2. Escaping and ReDoS solve two different problems

| Measure | Blocks input from altering regex syntax? | Blocks all ReDoS? |
| --- | --- | --- |
| `RegExp.escape` / `Pattern.quote` | Yes, for literals in appropriate positions in supported engines | No. Surrounding pattern can still be complex. |
| Using `includes`/`equals` | Does not create regex from input | Greatly reduces ReDoS surface for that feature. |
| Input length limit | Restricts data size | Insufficient if pattern backtracks poorly or is called repeatedly. |
| Regex match timeout | Does not prevent users from changing syntax | Bounds time where supported by API/engine; quotas still needed. |
| Engine guaranteeing linearity for a subset | Generally avoids exponential backtracking in supported subset | Does not automatically enforce field permissions, memory, pattern count, or result size. |
| Rule/AST allowlist | Restricts syntax per policy | Still requires resource limits and evaluator verification. |

**Do not treat "input was escaped" as sole proof that the matcher handles load well.** An overly complex trusted pattern combined with a long input can still render the service unresponsive.

## 13. When a product intentionally lets users write regexes

An advanced search system may **intentionally** offer a "regex search" feature. In that case, raw regex from the user is no longer "unintended injection" if the contract explicitly permits it, yet it is **a user-controlled execution language** requiring capability and resource limits.

Design decisions:

1. **Feature authorization:** who is allowed to use regex search, and which data/tenant/field scopes may be queried?
2. **Explicit schema:** accept a `pattern` along with an allowed set of flags; limit bytes, pattern length, target data size, and match count.
3. **Choose an appropriate engine:** for user-authored regex, prefer an engine with suitable performance guarantees for a supported subset, such as RE2 or Rust `regex`, after verifying feature requirements. Certain constructs (backreferences/lookarounds) may be rejected.
4. **Resource limits:** timeout/deadline, CPU/memory, concurrency, total record count, and output cap. Limiting regex length alone does not block every expensive pattern.
5. **Do not run on high-privilege threads if it can hang:** standard JavaScript `RegExp` lacks a universal per-match timeout; use an appropriate worker/process with termination/cleanup capability if the application accepts arbitrary patterns.
6. **Avoid unbounded per-request compilation:** use a size-bounded cache with TTL per tenant/role to prevent cache exhaustion.
7. **Test grammar and flags:** case-insensitive, multiline, dotall, Unicode, global, sticky, etc. affect behavior; do not let users enable flags outside the contract.
8. **Do not treat regex results as authorization:** read permissions for data must be checked independently before/after search, per API design.
9. **Audit and monitoring:** log compile/match duration, timeout rate, scanned record count, pattern ID; do not log raw secrets.
10. **Runtime/library updates:** run fuzz/regression tests when the engine changes.

**"Allow arbitrary regex input" should not be a shortcut for an API that only needs to select a name or identifier.** For fixed filters, typed enums/DSLs are more suitable and easier to review.

## 14. Replacement-string injection: a distinct issue commonly encountered alongside regex

Many replacement APIs use **replacement text** that has its own metasyntax. Even when the pattern is fixed, if the user controls the replacement, unintended substitutions can occur.

### 14.1. JavaScript replacement string

With `String.replace`, the replacement string can interpret sequences such as `$&` (whole match), `$1` (capture group), or `$'` (portion after match), depending on the API and pattern.

```js
const source = "user=alice";
const fixedPattern = /alice/;

// Do not use if rawReplacement must be an arbitrary literal:
const changed = source.replace(fixedPattern, rawReplacement);

// When replacement must be treated strictly as literal data:
const safe = source.replace(
  fixedPattern,
  () => rawReplacement
);
```

The callback function returns the replacement string as data without applying replacement-token grammar to the return value. You must still validate type, size, and downstream sinks.

### 14.2. Java Matcher.quoteReplacement

```java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class SafeReplacement {
    public static String replaceLiteral(
            String source,
            String needle,
            String replacement
    ) {
        if (source == null || needle == null ||
            replacement == null || needle.isEmpty() ||
            needle.length() > 128 ||
            replacement.length() > 256 ||
            source.length() > 10_000) {
            throw new IllegalArgumentException("Invalid input");
        }

        Pattern pattern = Pattern.compile(
            Pattern.quote(needle)
        );

        return pattern.matcher(source).replaceAll(
            Matcher.quoteReplacement(replacement)
        );
    }
}
```

- `Pattern.quote` protects literals **in the pattern**.
- `Matcher.quoteReplacement` protects literals **in the replacement**.
- Do not use these two functions interchangeably.

### 14.3. Python re.sub with a callback

```python
import re

def replace_literal(source: str, needle: str, replacement: str) -> str:
    if not all(isinstance(v, str) for v in
               (source, needle, replacement)):
        raise TypeError("Expected strings")
    if not needle or len(needle) > 128 or len(source) > 10_000:
        raise ValueError("Invalid size")
    if len(replacement) > 256:
        raise ValueError("Replacement too long")

    return re.sub(
        re.escape(needle),
        lambda match: replacement,
        source,
    )
```

The callback returns a literal replacement; it does not interpret user `\1` sequences as backreferences in a replacement template. Check normalization/encoding operations in downstream pipelines such as HTML, CSV, or SQL if output goes to another sink.

In .NET, `Regex.Replace` has overloads using `MatchEvaluator`; if a literal replacement from the user is desired, use a delegate returning the validated string rather than relying on replacement-template semantics.

## 15. Input validation, flags, Unicode, and business logic

### 15.1. Input validation does not replace escaping

If an order code only consists of `[A-Za-z0-9_-]`, validate it with a **fixed regex** and then use the literal value for lookup. However, do not try to build a blacklist of a few characters like `*`, `+`, `?` and pass everything else into a raw regex: the grammar is broad and differs across engines.

An input can be **schema-valid** yet still unauthorized. For example, `userId = "user_42"` is validly formatted but belongs to another tenant; authorization must be checked at the database/service layer.

### 15.2. Flags are part of the program

`i`, `m`, `s`, `u`, `g`, `y` (in JavaScript) can change matching semantics, anchors, Unicode behavior, or iteration state. Do not accept `rawFlags` and pass them directly into `new RegExp(pattern, rawFlags)` when the contract only allows a small set.

```js
function compileTrustedEmailFormat() {
  // Fix both regex source and flags per business requirements.
  return /^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+$/;
}
```

**Note:** the email regex above is only a simple format example, **not a complete email validator per every RFC**, nor does it verify domain deliverability. For business flows requiring accurate email handling, use an appropriate library/verification flow.

### 15.3. Unicode normalization and identity

Two strings can look identical yet differ in code points or normalization forms. Deciding whether to apply NFC/NFKC normalization, case folding, and locale belongs to the **data contract**, not a generic "regex sanitizer". Especially for usernames/identifiers, normalization can affect uniqueness and authorization.

### 15.4. Do not use regex as a parser for every language

URL, HTML, JSON, XML, SQL, and shell each have their own grammatical structures. If the goal is verifying a URL origin, use a `URL` parser and compare scheme/host; if validating JSON, use a JSON parser/schema; if searching text in HTML, use DOM/text APIs. Fixed regexes are sometimes useful, but they do not replace parsers/validators designed for the target language.

## 16. Designing tests for regular expression injection

Test using simulated inputs; never attempt to craft extremely resource-intensive regexes on production. The goal is to verify that **data does not alter pattern structure**, match results conform to the contract, and arbitrary regex paths cannot exceed budgets.

### 16.1. Test matrix

| Test case | Input/scenario | Expected outcome |
| --- | --- | --- |
| Normal literal | `alice` | Matches according to contract. |
| Dot | `a.b` | When searching literally, `aXb` must not be treated as a match. |
| Plus sign | `C++` | Matches literally without causing parse errors or quantifiers. |
| Asterisk | `a*b` | Does not become wildcard/repetition when literal is required. |
| Question mark | `what?` | `?` remains a text character. |
| Pipe character | `alice|admin` | Does not create alternation bypassing conditions. |
| Group | `(admin)` | Does not become a capture/regex group. |
| Character class | `[abc]` | Does not match any single character from the set. |
| Regex anchor | `^admin$` | Treated only as text when input is defined as literal. |
| Slash/backslash | `a/b`, `a\b` | Does not break regex source or trigger escape interpretation. |
| Braces | `a{2,5}` | Does not become repetition. |
| Lookaround-like text | `(?=admin)` | Does not control the matcher. |
| Backreference-like text | `\1` | Does not alter pattern grammar. |
| Unicode characters | `Đà Nẵng`, emoji, combining marks | Clear normalization/Unicode contract. |
| Empty input | `""` | Handled per schema; does not accidentally match all strings. |
| Overlong input | Exceeds length limit | Rejected or bounded before compile/match. |
| Wrong input type | Object/array/null | Rejected by schema; does not implicitly `toString()` into a pattern. |
| Forged role | Caller passes `admin|user` as expected role | Does not widen privileges; server policy decides. |
| Flags parameter | Raw `m`/`g` from client | Rejected outside the app-defined flag set. |
| Stateful `g` regex | Calling `test` repeatedly on same instance | Does not cause false positives/negatives due to `lastIndex`. |
| Full-string match | Input with trailing newline or text after prefix | Not accepted if business logic requires exact match. |
| Pattern compile error | String with unmatched parenthesis | Does not become a 500 error leaking stack traces; literal search still works. |
| Near-miss ReDoS input | Short boundary string against complex trusted regex | Does not exceed test budget. |
| User-authored regex | Pattern with unsupported feature | Rejected by engine/schema instead of running raw. |
| Regex match timeout | Match exceeds configured time | Cancelled/reclaimed per policy without leaving orphan jobs. |
| Replacement `$1` / `$&` | User intends literal string | Not replaced with group/match. |
| Replacement `\1` | Python/Java replacement-like text | Preserved literally per contract. |
| DB-stored value | Entered previously | Still treated strictly as data when used at a new regex sink. |
| Unauthorized search field | Disallowed field name | Rejected by enum/authorization. |
| DB regex query | Input in regex operator with parameterized SQL | Also verify regex semantics; disallow raw pattern when unnecessary. |
| Small fuzzing | Limited set of metacharacters | Literal results unchanged; no exceptions/DoS. |
| Engine upgrade | Changing JDK/JS/.NET/Python version | Re-run regression tests for grammar, flags, perf. |

### 16.2. JavaScript unit test without dynamic regex

```js
import { describe, expect, it } from "vitest";

describe("literal search contract", () => {
  it("does not turn metacharacters into wildcards", () => {
    expect(containsLiteral("aXb", "a.b")).toBe(false);
    expect(containsLiteral("C++", "C++")).toBe(true);
    expect(containsLiteral("admin", "alice|admin")).toBe(false);
  });

  it("rejects empty needle and oversized values", () => {
    expect(() => containsLiteral("alice", ""))
      .toThrow("INVALID_SEARCH_INPUT");
    expect(() => containsLiteral("a", "x".repeat(129)))
      .toThrow("INVALID_SEARCH_INPUT");
  });
});
```

In this test, `containsLiteral` is the TypeScript helper from Section 5; in a real project, import the actual module/export. Tests can be expanded with property-based testing using inputs containing metacharacters, provided length is bounded and workloads are not unbounded.

### 16.3. Java unit test for Pattern.quote

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class SafeRegexSearchTest {
    @Test
    void metacharactersStayLiteral() {
        assertTrue(
            SafeRegexSearch.matchesLiteralRegex(
                "C++ (Beginner)", "C++ (Beginner)"
            )
        );
        assertFalse(
            SafeRegexSearch.matchesLiteralRegex(
                "admin", "alice|admin"
            )
        );
        assertFalse(
            SafeRegexSearch.matchesLiteralRegex(
                "aXb", "a.b"
            )
        );
    }
}
```

### 16.4. Python unit test for re.escape

```python
import re

def test_regex_literal_vs_source():
    raw = "alice|admin"
    safe = re.compile(re.escape(raw))

    assert safe.search("alice|admin") is not None
    assert safe.search("admin") is None

def test_fixed_format_requires_fullmatch():
    fixed = re.compile(r"[A-Za-z0-9_]{3,32}")
    assert fixed.fullmatch("alice") is not None
    assert fixed.fullmatch("alice!") is None
```

These tests focus on **literal syntax**. An integration test still needs to verify that the real search API does not invoke a different engine or turn the search value into query DSL/SQL/HTML source at a later step.

## 17. Performance and operations: defense in depth against ReDoS

If the system uses regex on critical request paths:

- **Limit input size:** before compile/match; also limit the number of records to scan.
- **Reduce match frequency:** avoid compiling a new pattern per record or repeating the same matcher across millions of objects without bounds.
- **Choose appropriate engine/grammar:** prefer simple pattern structures; for user regexes, consider a non-backtracking engine supporting a subset.
- **Real timeout/cancellation:** if the engine lacks timeout support, use an isolated worker/process and terminate it; do not treat an HTTP timeout as sufficient to stop running CPU work.
- **Concurrency quotas:** search request counts, compiled/cached pattern counts, and total CPU budget per tenant.
- **Metrics:** compile/match duration, timeouts, rejected patterns, scanned record count, error count; log without leaking secret patterns/data.
- **Regression:** measure near-match strings, strings up to the length limit, Unicode, multiline, and inputs with many metacharacters.
- **Fallback:** when a pattern is rejected for excessive complexity, return a safe message/appropriate error type rather than automatically switching to a less restricted regex engine.

Do not run unbounded stress tests on production. Use an isolated environment with short inputs, CPU/RAM/time quotas, and controlled length increases to detect cost trends.

## 18. Common misconceptions

- **"Only ReDoS makes regex dangerous."** Regex injection can alter authorization/search logic without causing a timeout.
- **"Data going into `RegExp` is just a string."** At the regex compiler, the string is **pattern source**, which has its own grammar.
- **"Adding `^` and `$` is enough."** Alternation/flags/anchor semantics can still alter match scope.
- **"Wrapping input in parentheses is safe."** Raw `|`, `.*`, lookarounds still act as regex syntax inside a group.
- **"Regex escaping is an authorization check."** Literal encoding does not verify allowed fields, roles, tenants, or IDs.
- **"`RegExp.escape` runs on every JavaScript runtime."** You must check support or use a verified standard polyfill.
- **"`Pattern.quote` works for every regex engine."** That API belongs to Java regex; do not transfer its output directly to another engine.
- **"`re.escape` works for replacements."** Python replacement grammar differs from pattern grammar.
- **"`String.match(rawString)` always searches for a literal substring."** It carries regex semantics.
- **"A SQL parameterized query guarantees regex parameters are also literal."** SQL parameterization separates SQL grammar, not the syntax of a regex operator.
- **"Escaping input prevents all ReDoS."** A surrounding fixed regex can still backtrack excessively.
- **"Limiting pattern length eliminates ReDoS."** A short pattern can still consume heavy CPU with suitable input.
- **"An HTTP timeout always stops the regex."** A CPU-bound matcher may keep running without cancellation/worker termination.
- **"A regex entered by an admin is always trusted."** You must consider admin permissions, review/publish flow, and how the pattern runs across data/tenants.
- **"Syntactically valid regex means safe."** The parser does not enforce authorization or complexity budgets.
- **"Regex can parse every URL/HTML/JSON."** Each language has more suitable parser/validation APIs.
- **"One passing search test proves the whole app is safe."** You must inspect the exact engine/callsite, flags, replacement, downstream sinks, and performance.

## 19. Code review checklist: Regular expression injection

1. Is data from requests, databases, files, APIs, or plugins concatenated into `RegExp`, `Pattern.compile`, `re.compile`, `Regex`, or database regex filters?
2. Does the use case actually require regex, or are `equals`, `contains`, `includes`, `startsWith`, `endsWith` sufficient?
3. If regex composition is necessary, is the input quoted as a **literal for the specific engine and position**?
4. Does the JavaScript runtime support `RegExp.escape` or a tested standard polyfill?
5. Are Java `Pattern.quote`, Python `re.escape`, and .NET `Regex.Escape` used properly in **pattern context**?
6. Are field names, operators, flags, and template patterns selected by the server from an enum/registry rather than accepting raw fragments?
7. Do format-validation regexes guarantee **whole-string** matching without bypass via alternation, multiline flags, or anchor semantics?
8. Have stateful `g`/`y` regexes with `lastIndex` and matcher reuse been reviewed?
9. Are replacement strings handled per their separate replacement grammar (callback, `Matcher.quoteReplacement`, `MatchEvaluator`)?
10. If users are permitted to author regexes, are RBAC, data scoping, syntax/feature restrictions, and an appropriate engine enforced?
11. Are there limits on pattern length, input length, record count, match count, compile/cache size, timeout, and concurrency?
12. For JavaScript or engines without suitable per-match timeouts, are worker/process isolation and real cleanup implemented?
13. Has ReDoS been evaluated for **fixed regexes** with near-miss inputs, not just dynamic input patterns?
14. Do database regex operators/search DSLs have policies independent of SQL parameterization?
15. At what step is data normalized/decoded, and is validation applied to the exact representation used by the matcher?
16. Are user/role/tenant permissions and field/record scopes checked independently of regex results?
17. Do tests cover `.`, `*`, `+`, `?`, `|`, groups, classes, backslashes, Unicode, empty input, flags, and malformed patterns?
18. Do tests verify that escaped literals **do not expand** matching results, and replacements preserve exact user-entered strings?
19. Are there regression benchmarks/match budgets when changing engines, runtime versions, or parser libraries?
20. Is output/diagnostic data from regex treated as data at downstream sinks (HTML, log, SQL, CSV) without leaking secrets?

**Core principle:** **a regex pattern is a matching program, whereas the user's search value must remain data**. Prefer literal comparison or fixed patterns. When pattern composition is required, escape using the exact engine's API; never let input dictate flags, operators, or fields outside the contract. Independently assess **ReDoS**, enforce resource limits, and test against the application's actual engine/callsite, because preventing syntax injection alone does not guarantee the matcher runs fast or that results are properly authorized.
