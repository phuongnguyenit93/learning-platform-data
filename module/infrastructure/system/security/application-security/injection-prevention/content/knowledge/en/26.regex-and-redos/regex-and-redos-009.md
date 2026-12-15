# Safe regex engine: selecting a ReDoS-resistant regex engine in applications

## Learning objectives

After this lesson, learners can:

1. Explain **ReDoS (Regular Expression Denial of Service)** and distinguish regex injection, catastrophic backtracking, compilation time, and matching time.
2. Understand why automata-based regex engines such as **RE2**, Go `regexp`, Rust `regex`, **RE2/J**, and .NET `RegexOptions.NonBacktracking` help prevent certain dangerous timing growth patterns.
3. Identify constructs that may be unsupported in safe engines—notably backreferences, lookarounds, and recursion—and rewrite them in explicit typed code.
4. Distinguish **pattern source**, **input text**, **execution capability**, and **data permissions**, preventing literal inputs from becoming unintended regex syntax.
5. Choose the right `fullmatch`/`matches()`/`MatchString`, anchors, Unicode semantics, and plan migrations across regex engines.
6. Enforce limits on patterns, inputs, compilation, memory, caches, results, concurrency, and worker timeouts.
7. Test worst-case *nonmatching suffixes*, unsupported syntax, Unicode, data authorization, regressions, and sink-specific outputs.
8. Recognize when **literal string operations, enums, or structured parsers** are superior to regex.

## 1. What is a "safe regex engine"?

A **regex (regular expression)** is a language describing character patterns. Beyond checking IDs, phone numbers, or filenames, regexes are used to filter logs, run search queries, spot strings in security events, and extract data fields.

A regex itself carries **executable syntax**: `+`, `*`, `?`, `|`, `( )`, `[ ]`, and engine-specific constructs. Consequently, if a client can put text into **pattern source**, that data can alter matching semantics.

Meanwhile, several regex engines search via **backtracking**. With ambiguous patterns and adverse inputs, trial counts can surge until requests consume massive CPU: **ReDoS**.

In the scope of this lesson, a **safe regex engine** is an engine designed to avoid **catastrophic backtracking** over its supported regex subset, typically via finite-automata techniques (NFA, DFA, or hybrid algorithms). Representative examples include **Google RE2**, **Go `regexp`**, **Rust `regex`**, **RE2/J**, and **.NET `NonBacktracking`** mode.

The word "safe" does **not** mean every regex always runs fast, every pattern fits business logic, or all returned data is authorized. A safe engine mitigates only one **algorithmic risk class**. You must still bound inputs, pattern size, execution counts, output, memory, and data access permissions.

This belongs to the **Regex and ReDoS** chapter in the injection prevention module: maintain strict boundaries across **regex source — checked text — execution resources — data permissions**.

## 2. Three distinct cost sources when using regex

| Cost category | Cause | Required controls |
| --- | --- | --- |
| **Compile** | Long patterns, many branches/groups, Unicode classes, high repetition counts, many unique patterns | Pattern byte limit, syntax policy, automaton/memory budget, bounded cache |
| **Match/search** | Large text, backtracking patterns, scanning many records, repeated loops | Safe engine, input limits, time/CPU/concurrency quotas |
| **Output and downstream** | Too many matches/captures, oversized responses, cross-tenant queries | Match count limit, result bytes, pagination, authorization, redaction |

Never say "regex complexity is O(n)" without specifying **what n is**. For a fixed pattern, automata-based matching typically scales linearly with input length; yet constants still depend on pattern, automaton states, Unicode, and engine implementation.

A service using RE2 can still suffer DoS if it compiles tens of thousands of new patterns per second or scans hundreds of GB of logs per request. A safe engine does not turn a quota-free endpoint into an unlimited-resource service.

## 3. Classic example: catastrophic backtracking

Consider the pattern:

```regex
^(a+)+$
```

`a+` can match many `a` characters; the outer group is repeated again by `+`. For a long string of `a`s ending with a different character, a backtracking engine may try numerous segmentations before concluding **no match**.

```text
Pattern: ^(a+)+$

Matching input:
  aaaaaaaa

Near-match failing input:
  aaaaaaaaX
```

Another example:

```regex
^(a|aa)+$
```

The two branches `a` and `aa` overlap, creating many combinations on `aaaa...`. Such patterns **do not mean every regex engine slows down**: an automata-based engine can track state sets to avoid re-trying all backtracking paths.

What must be tested is the **worst-case nonmatch**: an input whose prefix satisfies many conditions before failing at the end. Tests using only fully matching data routinely miss this case.

**Do not run extremely long inputs to measure dangerous patterns on production.** If benchmarking a backtracking engine, run inside a test process/worker with hard time and RAM caps, stopping upon signs of non-linear growth without scaling size unboundedly.

## 4. How does backtracking differ from finite automata?

A backtracking matcher explores one choice path; when it fails, it steps back to a choice point and tries another path. This mechanism supports rich features yet can re-examine the same input region repeatedly.

An automata-oriented matcher compiles supported regexes into a state representation and updates the **set of currently active matching states** while reading input. It avoids the "try every segmentation" explosion of backtracking engines.

```mermaid
flowchart TD
    A["Fixed pattern / pattern policy"] --> B["Safe regex compiler"]
    B --> C["Finite automaton / state machine"]
    D["Size-bounded input text"] --> E["Match/search across states"]
    C --> E
    E --> F["Match / no match / bounded captures"]
    F --> G["Authorization + output policy"]
```

Theoretically, regular expressions have linear-time matching algorithms in input size when the pattern/automaton is fixed. In real engines, **compile cost, automaton memory, capture handling, and Unicode** still require management.

Certain regex features fall outside pure regular expressions, notably **backreferences**. Many safe engines intentionally reject them to preserve their execution model and performance guarantees. Never "fix incompatibility" by quietly running the pattern in a backtracking engine.

## 5. Three trust boundaries in a regex call

| Component | Example | What must be controlled |
| --- | --- | --- |
| **Pattern source** | `\Aord_[A-Za-z0-9_-]{1,40}\z` | Is it a reviewed constant/registry? If user-authored, what grammar and compile quotas? |
| **Input text** | `ord_A123` or log line | Type, bytes/length, source, tenant, scan count |
| **Execution/resource budget** | Engine type, cache, timeout, match count | CPU, RAM, workers, cache eviction, output |

```mermaid
flowchart TD
    A["Client/API/queue/database"] --> B{"What is the input?"}
    B -- "Value to check" --> C["Type parse + size limit"]
    B -- "Permitted regex pattern" --> D["Pattern policy + syntax + quota"]
    E["App constant pattern"] --> F["Safe engine"]
    D --> F
    C --> G["Bounded matcher"]
    F --> G
    G --> H["Bounded output + dataset/field permissions"]
```

**Regex injection** is allowing data intended as *literal* into **regex syntax**. **ReDoS** is a performance bug: it can occur **even when the pattern is a developer-written constant**. **Broken authorization** is an independent flaw: users running a valid pattern over someone else's data.

Never conflate these three issues.

## 6. Comparing engines and platform choices

| Ecosystem | Engine/option | Notable properties | Limitations |
| --- | --- | --- | --- |
| Go | Standard `regexp` | RE2-style syntax; designed for linear-time matching in input | Lacks many PCRE constructs |
| C/C++ | Google **RE2** | Avoids catastrophic backtracking on supported syntax | Pattern/compile/memory still consume resources |
| Rust | `regex` crate | Automata-based performance design; supports builder size limits | Syntax and Unicode behavior differ from PCRE |
| JVM | **RE2/J** | RE2-model option for Java | Not a full drop-in replacement for `java.util.regex` |
| .NET | `RegexOptions.NonBacktracking` | Non-backtracking algorithmic mode in supporting runtimes | Some constructs/semantics incompatible |
| Java/JVM | `java.util.regex.Pattern` | Broad features, backtracking | No general linear-time guarantee |
| Python | Standard `re` | Convenient, backtracking | Does not inherently bound worst-case on all patterns |
| JavaScript | Standard `RegExp` | Optimizations vary by engine/browser | No built-in portable safe-engine switch |

This is not a "which engine is fastest" chart. An engine tuned for searching millions of records may differ from the best choice for checking a 40-character ID. Evaluate **worst-case guarantees, syntax, memory, Unicode, API, licensing, build/deployment, and integration tests**.

Never infer from names like "regex", "DFA", "fast", or average-case benchmarks that a library provides the same ReDoS guarantees as RE2. When picking another specialized library, read the feature and performance policy of the exact version.

## 7. RE2 and unsupported features

RE2 supports most common constructs: literals, character classes, alternation, quantifiers, groups/captures, and anchors. However, it rejects features requiring different execution models or violating its design, such as:

- **Backreferences**, e.g., `(a)\1`.
- **Lookahead/lookbehind**, e.g., `(?=admin)` or `(?<=x)`.
- Certain PCRE-only constructs such as recursion, conditional subpatterns, and atomic/backtracking control verbs.

Exact syntax across RE2, Go `regexp`, RE2/J, and wrappers **is not guaranteed identical**. Test against the chosen engine instead of relying on a generic cheat sheet.

Example fixed ID expression:

```regex
\Aord_[A-Za-z0-9_-]{1,40}\z
```

The value must be *the entire string* starting with `ord_` followed by 1–40 ASCII characters from the allowed set. If business logic only needs IDs following this rule, there is no reason for users to submit whole regexes.

**Unsupported syntax is a signal to fix the design**: use explicit code, split conditions, or an appropriate parser. Never automatically fall back to PCRE/Java Pattern/JavaScript RegExp just to "make the pattern work".

## 8. Go `regexp`: constant patterns, bounded inputs

Go `regexp` is a solid choice when its supported syntax suffices.

```go
package validation

import (
    "errors"
    "regexp"
)

var orderID = regexp.MustCompile(
    `\Aord_[A-Za-z0-9_-]{1,40}\z`,
)

func ValidateOrderID(value string) error {
    // For ASCII IDs, len(value) counts the exact allowed bytes.
    if len(value) < 5 || len(value) > 44 {
        return errors.New("ID out of range")
    }
    if !orderID.MatchString(value) {
        return errors.New("Invalid ID")
    }
    return nil
}
```

Properties:

1. The pattern is an application **constant source**, never concatenated from requests.
2. `MustCompile` fits developer-controlled literals; syntax bugs surface at startup. Patterns from configs/users should use `Compile` with error handling, not `MustCompile`.
3. Input bytes are bounded prior to matching.
4. `\A`/`\z` explicitly mark whole-text boundaries per engine syntax.
5. `MatchString` avoids generating thousands of results/captures.

**Important:** A validly formatted order ID can still belong to another tenant. After validation, database queries must still enforce **parameter binding and object authorization**.

## 9. Rust `regex`: controlling compile/memory budgets

Rust's `regex` crate fits many use cases needing to avoid catastrophic backtracking on supported syntax. Partial budgets can be set on the builder:

```rust
use regex::{Regex, RegexBuilder};

fn build_order_id_regex() -> Result<Regex, regex::Error> {
    RegexBuilder::new(r"\Aord_[A-Za-z0-9_-]{1,40}\z")
        .size_limit(1 << 20)
        .build()
}

fn valid_order_id(re: &Regex, value: &str) -> bool {
    value.len() <= 44 && re.is_match(value)
}
```

`size_limit` caps the compiled representation size per the crate's mechanism; it is **not a hard cap on total process RAM**. When both patterns and inputs can be huge, add byte limits, concurrency controls, and worker resource budgets.

In Rust, `str::len()` measures **UTF-8 bytes**. That works for ASCII IDs; for Unicode usernames, separate byte count, code points, and grapheme length.

**Do not equate "compiles successfully" with "safe business operation"**: a regex can compile cleanly yet scan overly large data, return too many results, or run on unauthorized tenants.

## 10. Java RE2/J: truly swapping the engine

`java.util.regex.Pattern` is widely used yet uses a backtracking model. When stronger guarantees are needed for untrusted inputs, JVM applications can use **RE2/J**.

```java
import com.google.re2j.Pattern;

public final class OrderIds {
    private static final Pattern ORDER_ID =
        Pattern.compile("ord_[A-Za-z0-9_-]{1,40}");

    public static boolean valid(String value) {
        if (value == null || value.length() < 5 || value.length() > 44) {
            return false;
        }
        // matches() requires the entire input to match.
        return ORDER_ID.matcher(value).matches();
    }
}
```

Defensive aspects:

- Importing `com.google.re2j.Pattern` is an **actual engine swap**, not just a flag on Java regex.
- `matches()` differs from `find()`: one matches the entire string while the other finds substrings.
- The pattern contains no lookarounds/backreferences.
- The constant pattern is compiled once.

Pin and audit the dependency. Legacy Java patterns may use constructs unsupported by RE2/J; never catch errors and **re-evaluate user-authored patterns with `java.util.regex.Pattern`**.

Java `String.length()` counts UTF-16 code units; for an ASCII alphabet like this example, the length check works cleanly. For Unicode, never assume `length()` equals visible character count.

## 11. .NET: `RegexOptions.NonBacktracking` mode

In .NET runtimes supporting this mode, **non-backtracking matching** can be chosen:

```csharp
using System;
using System.Text.RegularExpressions;

public static class OrderIds
{
    private const string Pattern =
        @"\Aord_[A-Za-z0-9_-]{1,40}\z";

    public static bool Valid(string? value)
    {
        if (value is null || value.Length < 5 || value.Length > 44)
            return false;

        return Regex.IsMatch(
            value,
            Pattern,
            RegexOptions.NonBacktracking | RegexOptions.CultureInvariant,
            TimeSpan.FromMilliseconds(100)
        );
    }
}
```

`RegexOptions.NonBacktracking` switches the algorithmic mode for compatible regexes. `CultureInvariant` stabilizes culture-dependent semantics; timeouts add another defense layer rather than **proving a regex is linear**.

**Limitations:** Certain lookarounds, backreferences, and other constructs are unsupported. If a pattern fails to compile, split it into business logic or rewrite the pattern; never fall back to default backtracking merely because the app needs to "run at any cost".

A matcher timeout also does not cap total CPU across **thousands of concurrent requests**. Apply resource quotas at the service and worker layers.

## 12. JavaScript `RegExp`: do not assume linear guarantees

In JavaScript/Node.js, `RegExp` offers rich features and runtime-dependent optimizations, yet `new RegExp(input)` must never be treated as a safe regex sandbox.

```javascript
// UNSAFE if clients can choose arbitrary patterns:
app.get("/search", (req, res) => {
  const pattern = new RegExp(req.query.pattern);
  const results = largeDataset.filter(row => pattern.test(row.message));
  res.json(results);
});
```

Independent flaws:

- Users control **pattern source**.
- Ambiguous patterns can drive heavy backtracking.
- `largeDataset` is unscoped by tenant/authorization.
- Search has no scan budget or result count/size limits.
- Adding `g`/`y` flags introduces mutable `RegExp.lastIndex` state that must be managed.

If business logic only needs literal text search, avoid regex:

```javascript
function containsLiteral(text, needle) {
  if (typeof text !== "string" || typeof needle !== "string") {
    throw new TypeError("Invalid input type");
  }
  if (text.length > 10_000 || needle.length > 64) {
    throw new RangeError("Input exceeds limit");
  }
  return text.includes(needle);
}
```

When user-authored patterns are needed on Node, use a maintained safe-engine binding/service or design isolated workers with quotas. Never assume an experimental engine feature or special flag exists across **every** Node/browser version.

## 13. Python `re`: compile is not a sanitizer

Python's `re` is backtracking-oriented; it offers no general linear-time guarantee for arbitrary patterns.

```python
import re

ORDER_ID = re.compile(r"ord_[A-Za-z0-9_-]{1,40}")

def valid_order_id(value: object) -> bool:
    if not isinstance(value, str):
        return False
    if len(value) < 5 or len(value) > 44:
        return False
    return ORDER_ID.fullmatch(value) is not None
```

This pattern is simple, constant, and takes small inputs, making it straightforward to control. However:

- `re.compile` only checks/compiles syntax; it does not guarantee ReDoS immunity.
- `re.fullmatch` requires the entire string, **without fixing complexity** of an ambiguous pattern.
- `re.escape` is for **literal text**, not a sanitizer for user-written regexes.
- Python RE2 bindings may differ in APIs/flags/Unicode from standard `re`; check versions and test compatibility.
- HTTP timeouts do not reliably halt a synchronous regex call burning CPU.

If a system must run tenant-entered regexes, consider safe-engine bindings or a dedicated execution service. Never treat `re.compile(user_pattern)` as safe merely because `len(user_pattern)` was checked.

## 14. Unsupported constructs: rewrite with explicit logic

Example of a regex using lookaheads:

```regex
^(?=.*[A-Z])(?=.*[0-9]).{8,64}$
```

It describes a string with at least one ASCII uppercase letter, one digit, and a bounded length. Some safe engines reject lookaheads. **Never** try the safe engine, hit an error, and fall back automatically to a backtracking engine.

Instead:

```python
def meets_demo_rule(value: object) -> bool:
    if not isinstance(value, str):
        return False
    if not (8 <= len(value) <= 64):
        return False
    return (
        any("A" <= c <= "Z" for c in value)
        and any("0" <= c <= "9" for c in value)
    )
```

This illustrates splitting **a complex expression into typed conditions**, not a recommendation to build production password policies solely on uppercase letters and digits.

For backreferences requiring two parts to match, parse/split and **compare strings**. For complex nested grammars (JSON, HTML, URL), prefer dedicated parsers. A safe regex engine does not replace a parser for structured languages.

## 15. Regex injection vs. ReDoS

**Regex injection** occurs when data intended as a literal is interpolated into a regex pattern:

```javascript
// UNSAFE if username must be compared literally:
const pattern = new RegExp("^" + request.username + "$");
```

A username containing `.`, `*`, `|`, or parentheses can alter semantics. On backtracking engines, certain inputs can also produce CPU-heavy patterns.

**ReDoS** can occur even when the pattern is **constant** and the attacker only controls **the text being checked**.

| Scenario | Regex injection? | ReDoS? |
| --- | --- | --- |
| Constant `(a+)+$` pattern, client input | Not necessarily | Possible on backtracking engines |
| Client fills literal into pattern via concatenation | Possible | Possible |
| Dedicated API for user-authored regex using safe engine | Not inherently injection if authorized | Explosion risk reduced, yet quotas still needed |
| Constant pattern on RE2, bounded input | No if source stays isolated | Catastrophic backtracking risk greatly reduced |
| Safe pattern run on another tenant's dataset | No injection needed | Authorization/data leakage flaw |

When comparing **literals**, use string comparisons or literal-text APIs. When letting users author **expressions**, design a separate feature with appropriate syntax, quotas, permissions, and logging.

## 16. Escaping literal text in its proper role

Python `re.escape` example:

```python
import re

def contains_literal(haystack: str, literal: str) -> bool:
    if not isinstance(haystack, str) or not isinstance(literal, str):
        return False
    if len(haystack) > 10_000 or len(literal) > 64:
        return False
    return re.search(re.escape(literal), haystack) is not None
```

Here `literal` **is prevented from becoming regex source**; it is escaped and matched as text. In practice, `literal in haystack` is usually simpler.

**Never call regex escaping a sanitizer for user-written regexes.** After `re.escape`, user-authored regex operators lose their meaning—which is right **when input was meant to be literal**. When users are authorized to write patterns, enforce an expression-language policy rather than escaping the entire pattern.

Regex escaping differs from **HTML escaping**, **URL encoding**, and **SQL parameter binding**. Properly regex-escaped input still requires dedicated handling at downstream sinks.

## 17. Full match, search, anchors, and multiline

The same pattern with different APIs can yield different outcomes:

| API | Meaning | Security consequence |
| --- | --- | --- |
| `search`/`find` | Locates a matching substring | Can admit strings with invalid prefixes/suffixes |
| `match` at start | Matches at the beginning of text | Does not verify the entire text |
| `fullmatch`/`matches()` | Entire text must match | Appropriate for ID validators |
| `MatchString` | Checks for a pattern match | Must add anchors when full match is required |
| `^...$` | Engine/flag-dependent anchors | Newline/multiline semantics can vary |
| `\A...\z` | Absolute anchors in supporting engines | Verify syntax/version |

For example, an order-ID API calling `search("ord_123")` on `"prefix ord_123 suffix"` causes **false acceptance**. A linear-time engine does not fix flawed validator logic.

Always test:

- Inputs with trailing newlines.
- Multiline inputs and multiline flags.
- Empty strings, Unicode separators, and NUL.
- Out-of-contract prefixes/suffixes.
- Global/mutable regex state in JavaScript.
- Capture vs. whole-string match cases.

When a true whole-match API exists, prefer it over blindly trusting `^/$` on an unverified engine.

## 18. Unicode, alphabets, and length

"Length" is not a uniform concept:

- Go/Rust `len` on strings typically measures **UTF-8 bytes**.
- JavaScript/Java `String.length` counts **UTF-16 code units**.
- Python `len(str)` typically counts Unicode code points.
- User-perceived characters may consist of multiple code points (grapheme clusters).

Additionally, `\w`, `\d`, `\s`, Unicode categories, case folding, and normalization can vary across engines and flags.

An **ASCII-only** ID should use an explicit alphabet `[A-Za-z0-9_-]`. Multilingual usernames need a dedicated Unicode policy rather than loosening to `\w+` without testing.

For instance, an accented character can be represented as a precomposed code point or a base + combining mark sequence. If **normalization runs after validation**, outcomes may differ from what regex checked.

**A safe regex engine does not decide Unicode policy or uniqueness.** Those decisions belong to the domain schema and must be verified across API, database, and frontend.

## 19. Input and pattern budgets

Even safe engines have resource exhaustion vectors:

- Users send patterns with vast branches or huge counts.
- Every request recompiles patterns instead of reusing them.
- Thousands of tenants populate an unbounded compiled-regex cache.
- Searching across a huge log corpus.
- Returning excessive matches/captures.
- Repeating regex scans inside loops over many records.
- Many concurrent requests exceeding CPU/RAM budgets.
- Unicode character classes inflating compile/memory cost.

Set explicit policies:

| Resource | Limit |
| --- | --- |
| Input bytes | Max body/haystack prior to matcher |
| Pattern bytes | Max pattern source and syntax allowlist |
| Compile size | Engine-specific automaton/program memory budget |
| Compile frequency | Rate limits and evicting caches |
| Match iterations | Max match calls per request/job |
| Dataset scan | Time range, tenant scope, record/byte limits |
| Captures/output | Max match count, output bytes, pagination |
| Concurrency | Per-principal/tenant/service quotas |
| Runtime | Timeout/cancellation/worker CPU budget |
| Storage/cache | TTL/LRU, pattern versions, max entries |

**Numeric thresholds must match the use case.** Validating a 44-byte ID takes a tiny call. Daily log filtering needs scan budgets, pagination, and authorization; the same mechanical limit cannot fit both.

## 20. Compile caches and mutable matching state

Compiling regexes generally costs more than reusing compiled patterns. Still, caching introduces risks:

- Unbounded caches drive RAM growth.
- Cache keys omitting engine flags/versions cause uncontrolled behavior shifts.
- Caching Tenant B's **results** and serving them to Tenant A.
- Reusing mutable matcher state across requests.
- JavaScript `RegExp` with `g`/`y` holds `lastIndex`, causing subsequent tests to return different results.

Recommendation:

```text
pattern registry:
  pattern_id, owner, approved_version, syntax, flags

compiled pattern cache:
  bounded entries + TTL/LRU
  key = pattern ID/version + engine version + flags

match result:
  tenant/principal/document ACL scope
  never reuse if permissions or data changed
```

**Compiled automata and match results are different.** Immutable automata may be shared per the engine's thread-safety contract; never accidentally share results or mutable contexts.

## 21. Timeouts: useful, yet no substitute for a safe engine

Regex matcher timeouts (where supported by runtime) are defense in depth:

1. A timeout may bound only **a single match**.
2. HTTP timeouts do not reliably halt threads running sync regex.
3. Thousands of requests each burning up to the timeout can still exhaust CPU.
4. Overly generous timeouts let attackers tie up workers for long periods.
5. Overly tight timeouts can block legitimate inputs.
6. On timeout, apps must never **fail open** by skipping validation or returning all records.

When user-authored backtracking patterns must be handled, use **isolated worker processes** with real CPU/RAM/time caps, least privilege, and kill capabilities—or adopt a safe engine with restricted grammar.

**Priority order:** redesign if dynamic regex is unnecessary → safe engine → size/quotas → workers/isolation/timeouts. Never use timeouts as an excuse to retain catastrophic backtracking patterns on sensitive APIs.

## 22. Pattern sources and data permissions

A log-search API might receive:

```json
{
  "datasetId": "logs-a-01",
  "pattern": "timeout|retry",
  "limit": 50
}
```

Even when compiled with RE2, User A must **never** view Tenant B's logs. Require:

- Principal authentication and `logs.read` checks on the dataset and fields.
- Bounds on time ranges, log file/record counts, bytes, and query concurrency.
- Policy-driven redaction of secrets/PII before returning snippets.
- Disallowing users from arbitrarily selecting sensitive fields via raw text.
- Per-tenant compile/match rate limiting.
- Limits on output rows, capture bytes, and total response size.
- Avoiding logging full sensitive query texts/log records.
- Structured errors for unsupported patterns without leaking stack traces.

```text
principal
  -> authorize dataset/field/time range
  -> load tenant-scoped bounded corpus
  -> safe regex compile/match
  -> redact + bounded output
  -> response and audit
```

A linear-time regex scanning **every tenant's data** remains a severe security flaw, just distinct from ReDoS.

## 23. When should regex NOT be used?

Many problems are solved better by typed APIs:

| Need | Alternative |
| --- | --- |
| Find a literal string | `strings.Contains`, `String.includes`, `in` |
| Compare IDs or statuses | Exact equality + schema validation |
| Choose one of several roles | Enum/allowlist |
| Parse JSON/XML | Safe JSON/XML parser and schema |
| Parse URLs | URL parser + origin/path policy |
| Build SQL | Query builder/parameter binding |
| Extract/filter HTML content | DOM/text APIs + contextual sanitizer |
| Check permissions | Authentication/authorization service |
| Complex data filtering | Structured DSL/AST allowlist |
| Match SMTP email addresses | Address parser/mail library |

A "mega-complex" regex blacklisting XSS, SQL injection, or command injection both carries ReDoS risk and fails to protect the sink's real grammar. Use **parameterization, output encoding, and language-appropriate parsers** rather than cramming every injection defense into a regex.

## 24. Engine migration: avoiding unintended semantic shifts

Moving from a backtracking engine to RE2/NonBacktracking is a **behavioral change**, not a mere import swap.

Check:

1. Which patterns use lookarounds/backreferences and will be rejected?
2. Are `match`/`find`/`fullmatch` equivalent across the two APIs?
3. Do anchors, multiline, dotall, and case-insensitive flags behave identically?
4. Do Unicode character classes and string lengths differ?
5. Do captures, named groups, and replacement syntax differ?
6. Do greedy/lazy matches pick different results in any scenarios?
7. Should compile errors report explicitly or use a fixed fallback?
8. Is telemetry tagged by engine version/pattern version?

Process:

```text
Inventory regex sinks
  -> classify trusted vs. user-authored patterns
  -> choose safe engine or non-regex API
  -> verify syntax compatibility
  -> build differential tests (valid/invalid/Unicode/edge cases)
  -> resource budgets + caching
  -> monitored shadow/canary deployment
  -> enforcement: reject unsupported patterns, no fallback
```

If a legacy rule used a backreference to verify two identical parts, split those parts and compare strings instead of secretly running them in a backtracking engine.

## 25. Common misconceptions

| Misconception | Reality |
| --- | --- |
| "Developer-written patterns can't have ReDoS" | Client input can still trigger worst-case paths |
| "Pattern compiles, so it's safe" | Compilation only proves syntax within the engine |
| "Linear-time regex means no more DoS" | Inputs/corpora/concurrency/compilation/output still cost resources |
| "RE2 understands all PCRE syntax" | Backreferences/lookarounds and many constructs are unsupported |
| "No backreferences means `re` patterns are linear" | Ambiguous nested repetition can still cause ReDoS |
| "SQL/HTML escaping makes regex safe" | Escaping must match the specific regex literal context |
| "HTTP timeouts stop running regexes" | Some runtimes do not halt synchronous matchers |
| "`search` and `fullmatch` are identical" | Substring matching differs from whole-string validation |
| "`\w` is ASCII letters/digits" | Some engines/flags match broader Unicode characters |
| "Falling back from RE2 to PCRE is harmless" | Loses guarantees against exponential backtracking |
| "Patterns from a DB are trusted" | May have been entered earlier by users — second-order source |
| "Safe engines guarantee users can view logs" | Authorization is an independent control |
| "Regex works well to sanitize HTML/SQL" | Each language needs its own parser/encoding/parameterization |
| "Testing one valid string proves no ReDoS" | Must test nonmatching suffixes and scaling trends |
| "Any library labeled 'fast' is safe" | Must inspect algorithm/version/feature guarantees |

## 26. Code review checklist for safe regex engines

When reviewing regex code, check in order:

1. Does **pattern source** come from code literals, configs, databases, requests, or customer-authored rules?
2. Is the intended input **literal text** or a full regex expression?
3. Is the running engine `re`, `RegExp`, Java `Pattern`, or a verified safe engine?
4. For safe engines, do the dependency name and **version** match documented worst-case guarantees?
5. Does anywhere catch compile errors and **fall back to a backtracking engine**?
6. Do patterns contain nested quantifiers, overlapping alternations, backreferences, lookarounds, recursion, or excessive captures?
7. Are `fullmatch`/`matches()` used when **whole-string** validation is required?
8. Are anchors, global/multiline flags, and Unicode semantics tested on the deployed engine?
9. Is input length bounded before running regex? Is length measured in bytes, code points, or UTF-16 units?
10. Do client-authored patterns have size/compile-cost/memory budgets?
11. Are patterns needlessly recompiled per request or per record?
12. Does compiled-pattern caching have bounded size/TTL and keys with flags/versions?
13. Is mutable matcher state shared across requests or tenants?
14. Is the search corpus **authorized and tenant-scoped** prior to scanning?
15. Are match counts, capture counts, output sizes, and concurrency capped?
16. On syntax errors or quota exhaustion, does the service **fail closed** instead of skipping filters?
17. Are appropriate timeouts/cancellation/resource isolation in place for heavy regex work?
18. Is regex misused as a substitute for SQL, HTML, URL, or other complex language parsers?
19. Are matched results encoded/bound properly at downstream sinks like HTML, logs, CSV, or SQL?
20. Do tests cover nonmatching suffixes, unsupported syntax, long inputs, and Unicode variants?
21. Are regression tests re-run after engine/runtime/flag changes?
22. Are compile errors, timeouts, resource usage, and rejection counts audited and metered without logging sensitive data?
23. Could a CPU-safe regex still grant access to unauthorized documents, logs, or objects?
24. Is there a simpler option using **enums/typed predicates/literal search**?

**Key takeaway:** grepping for `new RegExp` or `Pattern.compile` finds only some sinks. Functions named `validateId`, `searchRecords`, or `matchRule` may wrap regexes, and query/filter libraries may generate regexes indirectly. Trace inputs all the way to the **actual matcher**.

## 27. Performance, syntax, and authorization test matrix

All tests run in authorized environments with non-secret fixtures, especially worst-case input tests on backtracking engines.

| Test case | Input/condition | Expected result |
| --- | --- | --- |
| Valid ASCII ID | `ord_A123` | Accurate whole-string match |
| Missing prefix | `A123` | Rejected |
| Trailing suffix | `ord_A123 extra` | Rejected; substring not accepted |
| Leading prefix | `prefix ord_A123` | Rejected |
| Max length | 40 characters after `ord_` | Accepted per contract |
| One byte over | 41 characters after `ord_` | Rejected before matcher |
| Empty string | `""` | Rejected |
| Trailing newline | `ord_A123\n` | Rejected |
| CR/LF/NUL | Values containing control characters | Rejected if outside alphabet |
| Unicode confusable | Latin-looking non-ASCII character | Rejected per ASCII policy |
| Regex metachar literal | `ord_a|.*` | Data never becomes pattern source |
| Regex source in request | User-supplied pattern on unsupported endpoint | Rejected |
| Unsupported lookahead | `(?=a)a` | Safe engine rejects if unsupported |
| Unsupported backreference | `(a)\1` | Safe engine rejects if unsupported |
| Nested repetition | `^(a+)+$`, small near-match text | No catastrophic backtracking in safe engine |
| Overlapping alternation | `^(a|aa)+$`, small near-match text | Bounded cost per engine design |
| Overlong pattern | Source exceeds limit | Rejected before/at compiler |
| Large repetition count | Huge quantifier | Bounded by compiler/policy, no unbounded RAM |
| Unicode class | `\w`, cross-engine case folding | Matches documented semantics |
| Multiline flag | Multiline input | Does not bypass whole-string validation |
| Global JS regex | Matcher with `lastIndex` state | No inconsistent outcomes |
| Many distinct patterns | Tenant repeatedly generates new sources | Compile/cache quotas enforce limits |
| Many match calls | Same pattern over millions of records | Scan/work budget enforced |
| Many results | Pattern matches most of dataset | Result/match bytes capped |
| Matcher timeout | Workload exceeds limit | Fails closed; worker stopped properly |
| Fail-open regression | Syntax error/timeout | Does not return all records |
| Tenant B | Principal A searches Dataset B | Blocked prior to scanning |
| Sensitive field | User picks disallowed field | Denied read access |
| Cross-tenant cache | Same regex, two datasets | No leaked results/ACL/matcher state |
| HTML output | Match text contains markup chars | Proper output encoding |
| SQL downstream | Match used as search parameter | Parameterization instead of query concatenation |
| Log/CSV export | Match contains control/formula-like text | Structured logging, spreadsheet-safe export |
| Engine upgrade | Version/flags changed | Functional + latency regressions pass |

### 27.1. Testing worst-case properly

For constant patterns carrying backtracking risk, use a small ascending input family:

```text
Pattern: ^(a+)+$

a...aX with increasing counts of a inside a test worker
```

Enforce hard **time/CPU/RAM limits**, start small, and **stop immediately upon signs of non-linear growth**. Never run unbounded loops or test production endpoints to find crash points.

Measure independently:

- Compile latency and allocations.
- Match latency for matching inputs.
- Match latency for **near-matching failing** inputs.
- Max RSS/memory and automaton/cache behavior.
- Throughput under concurrent requests.
- Match and capture correctness.

A "runs in 1 ms on my machine" result does not prove worst-case guarantees. Inspect scaling trends, engine versions, flags, pattern/input sizes, and behavior under load.

### 27.2. Testing differences between old and new engines

For every migrated regex, create fixtures for:

- Matching/non-matching, prefixes/suffixes, empty strings.
- Newlines/multiline/anchors.
- Case-insensitivity, Unicode categories, normalization.
- Capture groups and replace behavior.
- Incompatible lookarounds/backrefs.
- Syntax errors and fail-closed behavior.
- Input length limits and resource budgets.

Compare business-meaningful results, not merely whether both engines compile.

## 28. Go unit test: whole-string validation check

Example using `ValidateOrderID` from Section 8:

```go
package validation

import "testing"

func TestValidateOrderID(t *testing.T) {
    valid := []string{
        "ord_A",
        "ord_ABC123",
        "ord_1-2_3",
    }
    invalid := []string{
        "",
        "ord_",
        "ord_A!",
        "ord_A\n",
        "ord_A/B",
        "prefix ord_A suffix",
        "ord_全角",
    }

    for _, v := range valid {
        if err := ValidateOrderID(v); err != nil {
            t.Errorf("valid %q rejected: %v", v, err)
        }
    }
    for _, v := range invalid {
        if err := ValidateOrderID(v); err == nil {
            t.Errorf("invalid %q accepted", v)
        }
    }
}
```

This test verifies the **format contract** of a small validator; it does not prove every regex resists ReDoS. Additional tests are needed for **engine selection, unsupported syntax, quotas, concurrency, and authorized data access**.

Hypothetical service test:

```text
Given:
  principal tenant=A
  dataset_B belongs to tenant=B

When:
  searchWithApprovedPattern(principal A, dataset_B, "error-or-warning")

Then:
  authorization denied
  regex worker not invoked
  zero snippets/data from B returned
  no background scan of B enqueued
```

Observe side effects as well. An API returning 403 yet still scanning all logs or enqueueing a search job fails the requirement.

## 29. Designing a search API using a pattern registry

Many products do not need users to write regexes at all—only to pick from reviewed search patterns.

Request:

```json
{
  "datasetId": "logs-a-01",
  "patternId": "error-or-warning",
  "limit": 50
}
```

Server registry:

```text
error-or-warning  → (?:error|warning)
http-5xx          → HTTP/[0-9.]+ 5[0-9]{2}
request-id        → req_[A-Za-z0-9_-]{1,40}
```

Flow:

```mermaid
flowchart LR
    A["Request + principal"] --> B["Authenticate/authorize dataset"]
    B --> C["Pattern ID from registry"]
    C --> D["Safe regex compile/cache"]
    D --> E["Bounded tenant-scoped scan"]
    E --> F["Redact + limit matches"]
    F --> G["Response + audit"]
```

**Why is this design strong?**

1. Clients only pick a **pattern ID**, never choosing regex syntax directly.
2. Each pattern is reviewed/tested for its use case.
3. Safe engine and compiled cache can be configured once.
4. Pattern versions, ownership, deprecation, and rollbacks are manageable.
5. Data authorization occurs **before** regex scanning.
6. Input corpora and outputs carry clear quotas.
7. Results are redacted and encoded per output sink.

If the product genuinely requires a pro-level rule builder, support **user-authored patterns via a separate API** with syntax restrictions, pattern limits, ownership, compile quotas, and worker isolation. **Never** add a `rawRegex` field to a simple search API expecting a safe engine to handle every risk.

## 30. Second-order regex injection: pre-stored patterns

Data can be stored as text in a database:

```text
At rule creation:
  INSERT INTO regex_rules(pattern_text) VALUES (?)
  -> SQL uses parameter binding; no SQL injection.

At job execution:
  pattern_text = database.row.pattern_text
  new RegExp(pattern_text)
  -> stored content becomes regex source.
```

This is a **second-order** path: an input that began as data is later interpreted as regex engine source in a more privileged job.

Indirect sources to audit:

- Patterns in databases or distributed caches.
- Rules imported from CSV/JSON/YAML.
- Workflow configs edited by tenant admins.
- Patterns from plugins, dashboards, or partner APIs.
- LLM/automation-generated text treated as "safe regex".
- Queued/retry jobs stored prior to a policy change.
- Legacy regexes built for PCRE later executed in a different engine.

Store **owner, tenant, pattern version, policy/engine version**, and approval status, and revalidate before running. Never treat "came from the database" as proof of trustworthiness.

## 31. Regex output flowing to HTML, SQL, logs, and CSV

A regex matcher only locates text segments matching a pattern. It **does not sanitize** the selected content:

- If output enters **HTML**, use text/DOM APIs or HTML-context-appropriate output encoding.
- If output enters **SQL**, use parameter binding; never concatenate `WHERE` clauses from captured text.
- If output enters **CLI**, pass structured argv with option/path allowlists; never build shell strings.
- If output enters **logs**, use structured logging and guard control characters.
- If exported to **CSV/spreadsheets**, handle formulas per spreadsheet context; CSV quoting does not ensure every cell stays text.
- If passed to a **template engine**, pass data via context, never as template source.
- If output forms filenames, URL queries, or email headers, enforce target-language policies.

A **runtime-safe** regex can still match a string dangerous to the next sink. Injection prevention must therefore span **the entire dataflow**, not stop at `regex.match`.

## 32. Practical scenario: tenant-configured log alert regex

A SaaS platform lets customers define regexes to spot anomalous events. Legacy API:

```json
{
  "tenantId": "tenant-b",
  "pattern": "^(a+)+$",
  "field": "rawMessage",
  "maxMatches": 100000,
  "notifyEmail": "outside@example.test"
}
```

Node.js backend:

```javascript
// UNSAFE: simultaneously has ReDoS, BOLA, and data exfiltration.
async function runRule(request, allEvents) {
  const matcher = new RegExp(request.pattern);
  const matches = allEvents.filter(
    event => matcher.test(event.rawMessage)
  );

  await queueEmail(
    request.notifyEmail,
    JSON.stringify(matches)
  );
  return matches;
}
```

### 32.1. Independent flaws

1. **ReDoS:** JavaScript RegExp can backtrack adversely on client-chosen patterns.
2. **Unbounded pattern source:** users can compile arbitrary regexes with no syntax/size/compile quotas.
3. **Overly broad scan:** `allEvents` may hold millions of records across multiple tenants.
4. **Missing authorization:** self-asserted `tenantId` does not prove dataset access.
5. **Field access:** if `field` later enters queries, users risk reading sensitive fields.
6. **Output amplification:** `maxMatches` is client-controlled with no server hard cap.
7. **Exfiltration:** `notifyEmail` lets logs/PII be sent to unauthorized external destinations.
8. **Mail abuse:** notifications lack sender/recipient policies and quotas.
9. **Concurrency:** multiple tenants can exhaust CPU/RAM concurrently.
10. **Second-order:** DB-stored and re-run patterns do not automatically become trusted.
11. **Mutable matcher state:** if global flags are added later, `lastIndex` produces unstable results.
12. **Fail-open:** pattern/timeout errors must never bypass filters or dump all logs.

### 32.2. Fixed API contract

When predefined alert templates suffice:

```json
{
  "datasetId": "logs-a-01",
  "patternId": "error-or-warning",
  "limit": 50,
  "notificationContactId": "contact-104"
}
```

The service must:

1. Derive principal/tenant from verified authentication context.
2. Check `logs.read` on the dataset and `notifications.send` on the contact.
3. Select patterns from a reviewed **server registry**.
4. Use a **safe regex engine**; never fall back to JS RegExp.
5. Enforce scan, compile, match count, output, and concurrency limits.
6. Redact logs/snippets according to permissions.
7. Send notifications via a mail adapter only to verified contacts.
8. Audit outcomes, handle idempotency, and prevent queue replay.
9. Never let clients dictate raw email recipients or mail-worker privileges.

If user-authored patterns are permitted, expose them as a **separate capability** with dedicated registration/validation/approval/versioning/quotas; never "loosen" this API into running arbitrary regexes.

### 32.3. Mandatory tests

- Pattern `^(a+)+$` causes no catastrophic backtracking in the chosen safe engine on bounded test fixtures.
- Unsupported backreferences/lookarounds are rejected rather than running on a fallback.
- User A cannot read Dataset B.
- Contact B or arbitrary unauthorized emails never receive notifications.
- Overlong patterns, excessive compilations, and over-limit results are blocked.
- Out-of-policy text inputs never become regex source.
- Searches run strictly over tenant-scoped records and bounded date ranges.
- Matcher errors/timeouts never return all data.
- Caches never mix match results or mutable state.
- Log outputs/CSV exports are encoded per sink.
- Workers can cancel/bound resource-excessive jobs without degrading the whole service.

## 33. When is a safe engine still not enough?

A safe engine **greatly reduces** one class of ReDoS bugs, yet still needs layered defenses:

| Problem | Does a safe engine solve it completely? | Additional layer needed |
| --- | --- | --- |
| Catastrophic backtracking | Mitigated per engine/syntax design | Pin versions, test worst-case |
| Giant patterns | No | Compile/automaton memory limits |
| Overlong data | No | Input bytes/scan quotas |
| Excessive matches/captures | No | Output count/size budgets |
| Thousands of concurrent jobs | No | Concurrency/rate/worker limits |
| User patterns altering logic | No | Pattern policies/registries/permissions |
| Backreference incompatibility | Cannot run natively | Rewrite code, reject, no fallback |
| Unicode/canonicalization mismatch | No | Schema/normalization/compatibility tests |
| Regex matching wrong doc scope | No | Tenant/object authorization |
| Matched data containing XSS | No | HTML output encoding/DOM APIs |
| Results flowing to SQL/CLI | No | Parameterization/argv & allowlists |
| Log/CSV injection | No | Structured logging/spreadsheet-aware export |
| Other parser/regex bugs in pipeline | No | Hardening at every sink |

**A secure system must bound both the computation surface and the data surface.** Switching regex engines is an important engineering improvement, not a license for arbitrary requests to write rules and read all data.

## 34. Key takeaways

A **safe regex engine** is a valuable choice when avoiding **catastrophic backtracking/ReDoS**: RE2-family engines, Go `regexp`, Rust `regex`, and .NET `RegexOptions.NonBacktracking` are practical examples within their exact versions and supported syntax subsets.

Yet **a safe engine does not mean the pattern, input, or output is safe**. Prefer **constant/registry patterns**, keep literal text out of regex source, use **whole-string validation** for identifiers, define Unicode semantics, bound **patterns/inputs/compile/memory/match counts/concurrency/output**, and **never fall back** to backtracking engines when regexes are incompatible.

If the product only needs literal comparisons, enums, or structured parsing, drop dynamic regex. If users genuinely get to author regexes, treat it as a separate capability requiring permissions, policies, versioning, quotas, and tests. Finally, still enforce **authorization over scanned data** and encode/bind properly at post-regex sinks such as HTML, SQL, logs, CSV, or email.

Keep four boundaries sharp: **pattern source — input data — execution budget — data authorization**. That is how you stop regex from becoming a CPU amplifier, a path turning inputs into syntax, or an unauthorized data access vector.
