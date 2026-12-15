# Regex length limit: limiting regular expression length to reduce injection and ReDoS risk

## Learning objectives

After this lesson, learners can:

1. Explain what a **regex length limit** is, and distinguish limiting **regex pattern length** (*pattern/source length*) from **input string length** (*input/haystack length*), pattern count, match count, and execution time.
2. Explain why a very short pattern can still cause **Regular Expression Denial of Service (ReDoS)**, whereas a very long pattern can incur parse/compile cost, memory overhead, and policy complexity.
3. Identify trust boundaries when clients, databases, webhooks, or tenant configurations can supply regex source to a regex engine.
4. Design and enforce limits with explicit measurement units (UTF-8 bytes, Unicode code points, JavaScript UTF-16 code units), checking data **after parsing/decoding**, and rejecting overlong values instead of truncating them.
5. Combine **pattern length**, **input length**, **pattern count**, **compile/match budgets**, result-count caps, quotas, and an engine with appropriate complexity guarantees.
6. Choose lower-risk alternatives when business needs only require literal search, exact match, prefix/suffix, enums, or structured filters.
7. Understand the limits of regex engines in JavaScript, Python, Java, and Go; distinguish backtracking engines from RE2/linear-time engines and unsupported features.
8. Write unit/integration tests for boundary values, Unicode, escaped inputs, nested quantifiers, and timeout/resource isolation **without running resource-exhausting payloads**.

This lesson belongs to the **Regex and ReDoS** chapter in the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module examines injection vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax—covering SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection—alongside parameterization, output encoding, testing, and context-specific defenses. The direct topic is **Regex length limit**: preventing untrusted sources from supplying regex patterns that exceed the scope and resources permitted by the application, while never mistaking **a length limit** for **proof of safe complexity**.

## 1. Is a regex data or a mini programming language?

Regex is a language for describing sets of strings, with syntax such as:

~~~regex
^invoice-[0-9]{1,8}$
~~~

If the application writes this pattern as **a constant in source code**, it is a developer-controlled configuration. If the application builds a regex from input:

~~~javascript
// Dangerous if rawPattern comes from a user without a policy.
const pattern = new RegExp(rawPattern);
const matches = pattern.test(documentText);
~~~

then the user is not merely entering a search string. The user is influencing **the syntax of a language with operators** such as `*`, `+`, `|`, `()`, lookarounds, or backreferences, depending on the engine.

Not every regex injection leads to ReDoS. A pattern can alter **search results**, broaden the returned record set, expose data outside expected conditions, trigger syntax errors, or consume resources. **ReDoS** is a subset of impact focused on regex complexity or processing resources.

### Two types of input to distinguish

| Input | Example | Role |
|---|---|---|
| **Pattern source** | `^invoice-[0-9]{1,8}$` | Language compiled/interpreted by the regex engine |
| **Match input** | `invoice-20261130` | Data matched by the regex engine |

An application may control the pattern while receiving input from users; or conversely, the user chooses the pattern while the server supplies a huge corpus. In both cases, **matching complexity depends on both the pattern and the data**.

## 2. What is a regex length limit?

A **regex length limit** is a rule rejecting a pattern source when its size exceeds a threshold defined by the application.

Illustrative policy example:

~~~text
Feature: search rule for internal administration
maxPatternUtf8Bytes = 256
minPatternLength     = 1
allowedFlags         = ["i"] or no flags
maxInputUtf8Bytes    = 8 KiB / record
maxPatternsPerJob    = 10
maxResultsPerQuery   = 100
~~~

These numbers are **examples for learning**, not universal security standards. A program using literal search should accept no regex source at all; an admin-operated log analyzer might need longer patterns running under a differently designed engine and execution budget.

A limit is meaningful when it is:

1. Measured in **an explicit unit**, not a vague word like "length".
2. Checked **before compilation or matching**.
3. Enforced on the **backend**, not just in HTML forms or the frontend.
4. Re-applied when reading patterns from databases, caches, queues, or imported files.
5. Checked alongside other constraints on the regex language, input, and execution permissions.

### Do not confuse with UI input limits

~~~html
<input name="regex" maxlength="256">
~~~

`maxlength` can improve user experience, yet it does not stop clients from sending HTTP requests directly, uploading files, or calling another API. In multi-service architectures, every service **executing regex** must enforce a clear policy on the inputs it trusts.

## 3. Pattern length, input length, and execution cost are three different quantities

| Quantity | Why limit it? | What it does NOT prove |
|---|---|---|
| Pattern length | Parse/compile cost, cache, memory; shrinks free-form regex surface | Short patterns cannot cause ReDoS |
| Input length | Number of characters the engine scans/attempts to match | A short pattern on a short input is always fast enough |
| Patterns per job | Repeated total compile/match cost | Every pattern has low complexity |
| Application count | A pattern may run across millions of records | Bounding a single match suffices |
| Regex complexity | Potential backtracking/nondeterminism generated | Measurable solely by pattern character count |
| Deadline/CPU budget | Bounds task resources | Any engine can be stopped from the same thread |
| Result count and output size | Materialization/serialization/transfer cost of matches | Match-finding cost is always small |

An intuitive contrast:

~~~text
Pattern:   short (e.g., only 8 characters)
Input:     a few dozen characters
Engine:    backtracking
Result:    may have to try vast numbers of branches before concluding failure
~~~

Hence, the claim "capping patterns at 256 characters prevents ReDoS" is **fundamentally false**. Pattern size limits remain valuable, yet must be paired with **pattern/engine controls** and input/task limits.

## 4. How does ReDoS emerge in a backtracking engine?

A backtracking-style regex engine can test multiple ways of dividing the same input segment across groups and quantifiers. If a pattern has **many nearly equivalent ways to parse**, yet ultimately fails near the end of the string, the number of attempts can grow sharply with input length.

Classic example for analysis (do not run on large inputs):

~~~regex
^(a+)+$
~~~

This pattern is only a few characters long, yet contains `a+` inside a group repeated by `+`. Given an input of many `a` characters ending with a **non-matching** character, a backtracking engine may have to test numerous ways of partitioning the `a`s.

~~~text
Valid input: "aaaa"
Near-match failing input: "aaaa!"
Pattern: ^(a+)+$
~~~

Depending on the engine and optimizations, time growth can exhibit **exponential backtracking** characteristics for a specific input family. Exact runtime should not be inferred from source length alone.

### Reasoning flow

~~~mermaid
flowchart TD
  A["Regex pattern + input"] --> B["Regex engine"]
  B --> C{"Many ways to partition/retry?"}
  C -->|Few/clearly bounded| D["More predictable cost"]
  C -->|Many backtrack paths| E["Try different partitions"]
  E --> F{"Success?"}
  F -->|Yes| G["Result"]
  F -->|No| H["Backtrack, choose another branch"]
  H --> E
~~~

This is a conceptual illustration, not the algorithm of every regex engine. Go's `regexp` with its RE2-style design, for instance, operates differently from traditional backtracking engines. Some engines also include special optimizations that make a theoretically bad pattern run fast in a particular version; do not rely on that as a **general security policy**.

## 5. Two types of risk: long patterns and short bad patterns

### Very long patterns

~~~text
User sends a regex source hundreds of thousands of characters long
  -> API receives and serializes
  -> parser/tokenizer processes
  -> regex engine compiles
  -> stored in cache
  -> worker evaluates across dataset
~~~

Risks include request payload size, compilation time, large AST/program structures, memory pressure, cache churn, and the number of concurrently retained patterns. Limiting source length **directly mitigates** these possibilities.

### Very short patterns with heavy branching

~~~regex
^(a+)+$
~~~

As in the previous section, a short pattern can trigger steep match-time growth on inputs matching a late-failure shape. A 128- or 256-character cap does not eliminate this pattern.

### Technical conclusion

**A length limit is one component of a resource budget**, not a regex safety classifier. If an application permits complex backtracking features, it also needs regex syntax/AST analysis, an engine with suitable time guarantees, input caps, or process isolation/deadlines.

## 6. What does the attacker control?

| Scenario | Who controls the pattern? | Who controls match input? | Where abuse can occur |
|---|---|---|---|
| Public search supporting regex | API user | System data | Query slows down the service |
| Log viewer | Admin/authorized search user | Logs from requests/third parties | Pattern or log input causes slowdown |
| Username validation | Developer hardcoded regex | User controls username | ReDoS on a fixed regex with bad complexity |
| Tenant-defined alert rules | Tenant owner configures regex | Events from webhooks/queues | One rule stalls jobs for multiple tenants |
| WAF/custom filters | Admin configures pattern | Requests sent by attacker | Attacker crafts input to maximize cost |
| Database regex query | Client passes pattern/operands | DB records | Slow queries, excessive scans, or query-logic injection |
| Text editor highlighting | User chooses pattern | File/document | Blocks browser main thread |
| Batch import/CSV | Pattern inside imported file | Many content lines | Repeated compilation/matching and resource exhaustion |

Even when a regex is created by an **authenticated user**, they should not implicitly gain permission to use every regex feature or consume unbounded CPU. **Authentication is not resource authorization.**

### Source-to-sink

~~~text
HTTP/JSON/form/query/file
  -> parse + decode
  -> pattern policy: type, length, flags, engine
  -> compile
  -> execute on bounded inputs
  -> collect bounded results
  -> response/caching/logging
~~~

If a pattern is stored and later run by a background worker, every step from **compilation onward** must enforce consistent policy even though the input arrives from the database.

## 7. Designing policy around business needs

Regex is unnecessary if the feature only needs:

- **Exact match:** `value === key` or index lookup.
- **Contains:** literal substring search such as `text.includes(query)`.
- **Prefix/suffix:** `startsWith`/`endsWith`.
- **Enum:** lookup from an allowlist of valid values.
- **Structured query:** field, operator, and value within a server-permitted AST.

Regex should be **an intentionally granted capability**, not the default option for every search box.

### Public search example: literal instead of new RegExp

~~~javascript
function searchLiteral(records, rawQuery) {
  if (
    typeof rawQuery !== "string" ||
    rawQuery.length === 0 ||
    rawQuery.length > 100
  ) {
    throw new TypeError("Invalid search query");
  }

  const query = rawQuery.toLocaleLowerCase();

  // records must already be scoped by range, permissions, and total record cap.
  return records
    .filter((record) =>
      record.title.toLocaleLowerCase().includes(query)
    )
    .slice(0, 100);
}
~~~

This code prevents `query` from affecting regex grammar. It still requires bounding the dataset and CPU/DB query cost when many records exist. `toLocaleLowerCase` has Unicode/locale nuances; production applications should choose collation/case matching consistent with real search behavior.

### If the UI needs lightweight "wildcards"

For example, if the product only supports `*` in a filter, do not immediately convert user strings into arbitrary regexes. You can define a **small DSL with explicit grammar**, limit the number of wildcards, and compile it into an AST or controlled algorithm; if compiled to regex, escape the literal parts and bound complexity.

## 8. Choosing the exact unit for length measurement

"256 characters" can mean multiple things:

| Unit | Example API | Meaning |
|---|---|---|
| UTF-8 bytes | `Buffer.byteLength(s, "utf8")` | Byte cost when transmitting/storing as UTF-8 |
| UTF-16 code units | `s.length` in JavaScript | Code unit elements; supplementary characters typically take 2 |
| Unicode code points | `Array.from(s).length` in JS, `len(s)` in Python 3 typically represents code point count | Counts scalars/code points, not equivalent to grapheme count |
| Grapheme clusters | Unicode grapheme segmentation | The unit users typically perceive as "one character" |
| Regex tokens/AST nodes | Dedicated regex parser | Closer to syntax, yet needs resource limits during parsing |

Example:

~~~javascript
const pattern = "a🧩";
console.log(pattern.length);             // 3 UTF-16 code units
console.log(Array.from(pattern).length); // 2 code points
console.log(Buffer.byteLength(pattern, "utf8")); // 5 bytes
~~~

For an API transporting JSON over UTF-8 and managing resources, a **UTF-8 byte limit** is straightforward to measure and document. It can be paired with a **code-unit limit** when the regex engine consumes JavaScript strings. Whichever unit is chosen, apply one consistent definition across validation, storage, and execution.

### Do not use "visible character count" to estimate compiler cost

A single grapheme can consist of a base code point plus many combining marks. Emoji sequences can also contain multiple code points. The text length perceived visually as one character **does not represent** the number of bytes or tokens the regex engine must process.

## 9. Parse/decode first, then validate pattern source

Input may travel through:

~~~text
Raw HTTP bytes
  -> JSON parser / URL form parser
  -> string value
  -> optional normalization per contract
  -> regex source length + grammar policy
  -> compile
~~~

For example, the same character has multiple representations:

| On the wire | After the corresponding layer |
|---|---|
| JSON `"a\\u002b"` | String `a+` once JSON parser reads the escape |
| URL `pattern=a%2B` | `a+` once URL-decoded |
| URL `pattern=a%252B` | `a%2B` after one decode pass |
| Literal `a\\+` | May contain backslash and `+`, depending on parsed source |
| Raw text `a+` | Contains regex quantifier if compiled directly |

Do not measure length on **raw URL-encoded text** and then decode unintended extra layers after validation. Nor should you assume `%2B` is a regex operator while it remains three printable characters prior to decoding.

**Rule:** identify the final point where data can still be transformed into regex source, and apply **the exact schema/length checks at that point before compilation**. Never perform a second decode or transformation after validation without re-validating.

## 10. Reject—never truncate—an overlong regex

Suppose policy caps size at 256 UTF-8 bytes:

~~~javascript
// Do not: slice off the end of a regex expression.
const partialPattern = rawPattern.slice(0, 256);
const regex = new RegExp(partialPattern);
~~~

Reasons never to truncate:

1. Can slice mid-`(`, `[`, escape sequence, or quantifier, leaving the regex **invalid**.
2. Can strip `$` anchors or trailing conditions, **widening** the matched dataset.
3. Can alter data-filtering authorization logic or yield wrong business results.
4. Can slice mid-UTF-16 surrogate pair or Unicode grapheme.
5. Creates divergence between the user-signed/confirmed pattern, stored pattern, and executed pattern.
6. Provides no guarantee the truncated prefix lacks a bad-complexity regex construct.

Right approach:

~~~text
patternBytes > configuredLimit
  -> validation error
  -> do not compile
  -> do not store as a valid rule
  -> do not run against real data
~~~

For APIs, the error can be `400 Bad Request` or `422 Unprocessable Content` per contract. Do not echo full patterns containing sensitive data in errors, and do not turn errors into silent coercion/truncation.

## 11. Do not treat a length limit as a "safe regex detector"

A system may set two bounds:

~~~text
patternUtf8Bytes <= 256
inputUtf8Bytes   <= 8192
~~~

These are **two resource limits**; they do not prove a backtracking engine always finishes in predictable time. On certain backtracking patterns, a relatively short input can still incur substantial cost; raising the cap from 8 KiB to several MiB can worsen the issue rapidly.

Complexity cannot be inferred by naive heuristics:

~~~text
Shorter pattern => safer
Shorter input   => always fast
No adjacent quantifiers => safe
~~~

Such heuristics cannot replace **understanding the engine, structural analysis, bounded testing, and isolation**.

## 12. Node.js: pattern length validator before compilation

Example Node.js backend receiving a user-configured pattern source. **This function only enforces type/length and certain flags**; it does not prove the pattern has safe complexity:

~~~javascript
import { Buffer } from "node:buffer";

const MAX_PATTERN_UTF8_BYTES = 256;
const MAX_PATTERN_CODE_UNITS = 256;

function parseRegexDefinition(raw) {
  if (
    raw === null ||
    typeof raw !== "object" ||
    Array.isArray(raw)
  ) {
    throw new TypeError("Expected regex definition object");
  }

  const keys = Object.keys(raw);
  if (
    keys.length !== 2 ||
    !keys.includes("source") ||
    !keys.includes("flags")
  ) {
    throw new TypeError("Unexpected regex definition fields");
  }

  if (typeof raw.source !== "string") {
    throw new TypeError("Regex source must be a string");
  }
  if (typeof raw.flags !== "string") {
    throw new TypeError("Regex flags must be a string");
  }

  // Contract: only empty flags or ignore-case allowed.
  if (raw.flags !== "" && raw.flags !== "i") {
    throw new TypeError("Unsupported regex flags");
  }

  if (
    raw.source.length === 0 ||
    raw.source.length > MAX_PATTERN_CODE_UNITS ||
    Buffer.byteLength(raw.source, "utf8") >
      MAX_PATTERN_UTF8_BYTES
  ) {
    throw new RangeError("Regex source length outside policy");
  }

  return {
    source: raw.source,
    flags: raw.flags
  };
}
~~~

Key points:

1. `source` must be a true string—never silently call `String(raw.source)` on objects or arrays.
2. `flags` is an **exact enum**, disallowing `g`, `y`, or other flags when business logic does not need them.
3. Check both `length` (UTF-16 code units) and UTF-8 bytes to avoid confusion between string size and wire/storage budget.
4. Never `slice` or truncate `source`.
5. No `new RegExp(raw.source)` call inside the validator; compilation happens only **after** passing the other policy steps.
6. For a production API, also add **request body limits**, authentication, rate limits, pattern count limits, and field-specific authorization.

### Why check both units?

Byte limits constrain patterns containing many Unicode characters; code-unit limits directly bound the string elements fed to the JavaScript regex engine. An implementation using just one unit can also be reasonable if standardized, yet **never call both "256 characters" without defining the unit**.

## 13. Node.js: do not run arbitrary backtracking engines on user-controlled regexes

A risky code path:

~~~javascript
// WRONG if source is user-decided without policy.
function applyUntrustedPattern(source, input) {
  const regex = new RegExp(source);
  return regex.test(input);
}
~~~

Even after adding `parseRegexDefinition`, a short pattern like `^(a+)+$` still passes length checks. If the application uses the **JavaScript RegExp engine** with backtracking, pattern/input length caps reduce resources yet **do not eliminate ReDoS**.

If the problem permits a **regex subset with controlled runtime characteristics**, an **RE2**-style engine can be chosen. RE2 avoids explosive-time backtracking and does not support features like backreferences/lookarounds the way other regex engines do.

Node.js example when the project has installed a suitable `re2` library:

~~~javascript
import RE2 from "re2";

function compileRuleWithRe2(rawDefinition) {
  const definition = parseRegexDefinition(rawDefinition);

  try {
    // Library provides a RegExp-like constructor.
    return new RE2(definition.source, definition.flags);
  } catch {
    throw new TypeError("Invalid or unsupported regex");
  }
}

function matchesApprovedRule(rule, rawText) {
  if (typeof rawText !== "string") {
    throw new TypeError("Text must be a string");
  }
  if (Buffer.byteLength(rawText, "utf8") > 8192) {
    throw new RangeError("Match input too long");
  }

  return rule.test(rawText);
}
~~~

Here `re2` is an **installed and version-pinned dependency**, not a built-in Node.js module. Choosing RE2 changes the regex feature set and can alter semantics relative to JavaScript `RegExp`. Inspect the library's documentation/version, supported syntax, and product Unicode data.

**A linear-time style guarantee does not mean "zero cost".** With large enough patterns and inputs, you still need limits on bytes, memory, match counts, total records, concurrency, and request/job deadlines.

### Never silently fall back to RegExp

~~~javascript
// Security BUG when RE2 rejects a pattern.
try {
  return new RE2(source);
} catch {
  return new RegExp(source);
}
~~~

The fallback branch routes **the exact pattern rejected by the safer engine** into the backtracking engine, defeating the goal. When a pattern lies outside the supported subset, **return an explicit error**—do not auto-escalate to a more permissive engine.

## 14. Limiting regex flags and state also matters

In JavaScript, flags affect matching semantics:

| Flag | Primary effect | Considerations |
|---|---|---|
| `i` | Case-insensitive | Case-folding/Unicode behavior, filter results |
| `g` | Global matching | Holds `lastIndex` state when reusing `RegExp` with `test`/`exec` |
| `y` | Sticky matching | Also alters how `lastIndex` is used |
| `m` | Multiline anchors | `^`/`$` can match multiple line positions |
| `s` | Dot matches newline | Expands what `.` can match |
| `u`/`v` | Unicode-aware modes and Unicode sets syntax | Compatibility/syntax varies by engine |
| `d` | Match indices | Increases generated result data |

Supported flags and semantic details depend on runtime/engine. If the UI only needs "case-insensitive", **allowing `i` or empty** is far easier to control than accepting arbitrary flag strings.

### Note on `g` and object reuse

~~~javascript
const regex = /a/g;

console.log(regex.test("a")); // true; lastIndex changes
console.log(regex.test("a")); // false on the same object
~~~

This is **stateful behavior**, not direct ReDoS, yet it can make filters/rules behave inconsistently if regex objects are shared across requests. If global state is unneeded, do not enable `g`. For global matching, manage `lastIndex` or create appropriate instances/iterations and cap match counts.

## 15. Limiting input length at the match boundary

Capping regex source **does not** replace capping the text it runs against. A job can pull inputs from a database, logs, or large documents even when the pattern is only 20 bytes long.

~~~javascript
const MAX_MATCH_INPUT_UTF8_BYTES = 8192;

function validateMatchInput(raw) {
  if (typeof raw !== "string") {
    throw new TypeError("Expected match input string");
  }
  if (
    Buffer.byteLength(raw, "utf8") >
    MAX_MATCH_INPUT_UTF8_BYTES
  ) {
    throw new RangeError("Match input too long");
  }
  return raw;
}
~~~

### Why not simply truncate input?

In several domains, truncating input corrupts match results:

- A pattern anchored with `$` sees **a new endpoint** rather than the original document's end.
- A log alert can miss an important indicator at the end of a message.
- An authorization filter applied to truncated data can return a different decision than on the full record.

For inputs exceeding the limit, make an explicit choice:

1. **Reject** if the contract requires matching over the complete content.
2. **Skip running the rule and report "unable to evaluate"** if the system supports a distinct status, never equating it with "rule did not match".
3. **Streaming/chunking** only if pattern semantics permit and the algorithm is designed for cross-chunk state; never split a regex with anchors/lookarounds across chunks and assume identical results.
4. **Separate offline/quota processing** for large data with an appropriate engine and execution budget.

Especially in rule-based authorization or fraud detection, a budget-exceeded error **must never silently be interpreted as allow**.

## 16. Count limits: a small pattern can run millions of times

An alert rule can be applied to 500,000 events. Even if each match costs little CPU, total cost is:

~~~text
TotalCost ≈ NumPatterns × NumInputs × AverageMatchCost
          + CompilationCost + MaterializationCost
~~~

This formula is an **approximate budget model**, not an exact measurement for every engine.

Limits to consider:

- `maxPatternsPerTenant` or `maxPatternsPerJob`.
- `maxRulesEvaluatedPerEvent`.
- `maxInputBytesPerEvent`.
- `maxTotalInputBytesPerJob`.
- `maxMatchResultsPerRule`.
- `maxRecordsScannedPerRequest`.
- `maxCompilesPerMinute`.
- `maxConcurrentRegexJobs`.
- CPU budget and whole-task deadline.

### A long pattern is not the sole risk

100 patterns of 20 bytes each can generate heavier load than one 200-byte pattern if each runs millions of times. Limits must measure **total work**, not only single-string size.

## 17. Limiting match count and output size

With global-matching regexes, users can request many results across a document:

~~~javascript
// Avoid if rawText is very large or match count is unbounded.
const allMatches = [...rawText.matchAll(regex)];
~~~

Risks:

1. Memory consumption to materialize all matches.
2. Generating too many indices/groups/capture strings.
3. Serializing huge JSON responses.
4. Creating excessive DOM highlights or log lines.

Enforcement approach:

~~~javascript
function collectAtMost(iterator, limit) {
  if (
    !Number.isSafeInteger(limit) ||
    limit < 1 ||
    limit > 100
  ) {
    throw new RangeError("Invalid result limit");
  }

  const collected = [];
  for (const match of iterator) {
    collected.push(match);
    if (collected.length >= limit) break;
  }
  return collected;
}
~~~

This function bounds **the number of saved results**, not the time the engine spends finding **the next match**. If the engine stalls inside a single match, the iterator can still hold CPU. Pair this with **a match execution budget or suitable engine**.

Additionally, patterns matching the empty string can yield many match positions. Standard `matchAll` APIs typically include logic to advance past zero-length matches; if writing a custom `exec` loop, handle zero-length/Unicode positions properly to avoid non-advancing loops.

## 18. Engine choice: backtracking vs. RE2-style

| Engine/environment | General characteristics | Implications for regex length limits |
|---|---|---|
| JavaScript `RegExp` (typical engines) | Capable of backtracking on certain constructs | Pattern limits do not eliminate ReDoS; need input limits and analysis/other engines |
| Python `re` | Backtracking NFA with rich features | Very short patterns can still incur high cost |
| Java `java.util.regex.Pattern` | Backtracking; expressive constructs | No single safe built-in universal match timeout for all patterns |
| Go `regexp` | Based on RE2 design with linear-time properties in input length for fixed regex within algorithmic bounds | Still requires pattern size, memory, compile, and total-work limits |
| Google RE2 or RE2 bindings | Avoids exponential backtracking, restricted syntax set | Must review limits, excluded features, and semantic compatibility |
| Database regex engine | Depends on product/version and query execution | Requires separate query planning, indexes, input/regex policy, and resource quotas |

"Linear in input length" here is a statement **conditioned on engine, pattern, and algorithm**. Cost can depend on pattern size and maintained state; it does not mean an arbitrarily long regex on an arbitrarily long input is always cheap.

### Practical trade-offs

- Choosing an engine with clear complexity bounds reduces worst-case match risk.
- Some backtracking regex expressions like backreferences/lookarounds can be **incompatible** with RE2.
- Do not keep a "compatibility fallback" to a backtracking engine merely because a user wants an unsupported feature.
- If business logic genuinely requires advanced regex, use an **isolated worker/process** region with quotas and deadlines, off the main API event loop.

## 19. Do not mistake Promise.race timeout for CPU protection

In JavaScript:

~~~javascript
// WRONG regarding preemption guarantees for sync regex on the main thread.
await Promise.race([
  Promise.resolve().then(() => regex.test(rawText)),
  timeoutPromise
]);
~~~

`RegExp.prototype.test` is **synchronous** when running on a JavaScript thread. If it hogs CPU, the event loop may get no chance to run timer callbacks on time. `Promise.race` **cannot force-stop** a synchronous regex running on the same thread.

Better solutions:

1. Avoid untrusted regexes; prefer literal search/DSL/RE2.
2. Enforce input length and total-work budgets before invoking the engine.
3. If a backtracking engine must run on user-influenced patterns, **isolate in a worker or process** that can be terminated externally, with memory/CPU constraints and an orchestrator-level deadline.
4. Verify termination works in the actual runtime; JavaScript worker threads share process resources in some respects, so process isolation or containers/cgroups may be needed for stronger guarantees.
5. Fail closed when tasks exceed budgets; never default to `false` or `allow`.

### Python and Java also have same-thread timeout limitations

Standard Python `re` has no universal timeout parameter for `re.search`. Java `java.util.regex` provides no built-in hard timeout mechanism for every match. `Future.get(timeout)` or `Thread.interrupt()` does not guarantee every regex computation stops immediately. When **true preemption** is required, prefer suitable engines or externally killable workers/processes.

## 20. Inspecting pattern structure before compilation

For user-supplied regexes, pattern size caps can be combined with **regex parser/AST analysis** to restrict constructs:

- Nested quantifiers or overlapping repetition paths.
- Alternations sharing overlapping prefixes with repeated paths.
- Complex backreferences or lookarounds if disallowed by engine/policy.
- Very large quantifier bounds, e.g., `{1,1000000}` despite a short source.
- Excessive capture groups increasing allocations/processing cost.
- Unicode character classes/properties if they broaden policy excessively.
- Constructs rejected by the engine subset.

**Do not hand-write a few regexes to "detect dangerous regexes" and treat that as safety proof.** Analyzing regex grammar is complex, varies by engine/version, and a simple-looking pattern can behave unexpectedly when combined with input, flags, or preprocessing.

A **regex safety linter** can be a helpful signal and check layer, yet **does not replace resource limits and an appropriate engine**.

### AST parsers also need limits

Do not parse a multi-megabyte regex source just to analyze whether it is too long. Enforce **byte/code-unit caps first**, then invoke the regex parser/AST analyzer. The analysis step itself also needs time/memory budgets.

## 21. Counterintuitive relationship between quantifier bounds and pattern length

Two regexes:

~~~regex
a{2}
a{2000000}
~~~

differ very little in source length, yet have vastly different semantic repetition bounds. How the engine compiles them into states/operations can vary; depending on implementation, huge bounds can make compilation resource-heavy, fail, or impact match time.

Therefore, if business logic permits only certain repetition counts, enforce:

~~~text
maxQuantifierUpperBound
maxNestingDepth
maxCaptureGroups
maxAlternatives
maxProgramSize
~~~

**Standard policy:** if the UI only wants to filter codes with 1–8 digits, the pattern must be **server-hardcoded** or schema-built, rather than letting users pick `{1,100000000}`.

## 22. Dedicated query limits when regex runs inside a database

An API may use a database supporting regex queries:

~~~javascript
// Risk illustration: raw input controls the regex query.
const docs = await collection
  .find({ title: { $regex: userPattern } })
  .toArray();
~~~

Risks here include:

1. Client-controlled regex source.
2. DB engine/version and regex grammar may differ from JavaScript.
3. Queries may fail to use indexes effectively or scan many records.
4. The API materializes all results via `toArray()` with no limit.
5. One tenant's rule can consume shared database resources.
6. Passing whole request objects into queries can also introduce **NoSQL operator injection** beyond regex complexity.

If only exact title or prefix search is needed, use appropriate queries/indexes instead of raw `$regex`. If business logic supports regex search, enforce:

- Schema/length/regex grammar validation **matching the database engine**.
- Mandatory authorization and tenant scoping before querying.
- Query limits/pagination, `maxTimeMS`, or DB-supported deadline mechanisms.
- Resource planning, index strategy, and query instrumentation.
- Limits on concurrency, rows scanned, response size, and total cost.

A regex "safe" for JavaScript or RE2 does not automatically prove **the database query plan** is safe; semantics and resources must be assessed per system.

## 23. Python: regex source length limits and compilation policy

In Python, `re` offers rich regex syntax and can suffer time-consuming backtracking. A code path calling `re.compile` with a raw user pattern must enforce:

~~~python
import re

MAX_PATTERN_UTF8_BYTES = 256
MAX_INPUT_UTF8_BYTES = 8192


def parse_pattern_source(raw):
    if not isinstance(raw, str):
        raise TypeError("Pattern must be a string")

    if len(raw) == 0:
        raise ValueError("Pattern must not be empty")

    try:
        size = len(raw.encode("utf-8"))
    except UnicodeEncodeError:
        raise ValueError("Pattern contains invalid Unicode data") from None

    if size > MAX_PATTERN_UTF8_BYTES:
        raise ValueError("Pattern exceeds UTF-8 byte budget")

    return raw


def check_match_input(raw):
    if not isinstance(raw, str):
        raise TypeError("Match input must be a string")

    try:
        size = len(raw.encode("utf-8"))
    except UnicodeEncodeError:
        raise ValueError("Invalid Unicode input") from None

    if size > MAX_INPUT_UTF8_BYTES:
        raise ValueError("Match input exceeds byte budget")

    return raw
~~~

In Python 3, `len(str)` typically reflects Unicode code point count, while `len(str.encode("utf-8"))` measures byte length. Data containing **unpaired surrogates** can trigger UTF-8 encoding errors; the example handles that explicitly rather than leaking unexpected exceptions.

**Note:** `parse_pattern_source` is not authorized to compile arbitrary patterns on a public service merely because they are under 256 bytes. It only solves **length policy**. Additional layers needed may include an RE2-compatible engine, a regex grammar subset, and execution isolation/quotas.

### Python `re` for trusted patterns

When patterns are code-decided, `re` can still be used:

~~~python
REPORT_ID_RE = re.compile(r"\A[A-Za-z0-9_-]{1,48}\Z")


def valid_report_id(raw):
    if not isinstance(raw, str):
        return False
    if len(raw) > 48:
        return False

    # Here the regex is an application-controlled constant.
    return REPORT_ID_RE.fullmatch(raw) is not None
~~~

The fixed pattern has narrow scope; input is bounded to 48 characters, and the grammar has no obvious problematic nested quantifiers. Yet even other hardcoded patterns can suffer ReDoS if poorly written and matched against arbitrary data. **Source trustworthiness does not automatically prove low complexity.**

## 24. Python: literal search and re.escape

If users only enter a search phrase, use:

~~~python
def contains_literal(text, query):
    if not isinstance(text, str) or not isinstance(query, str):
        raise TypeError("Both values must be strings")

    if not 1 <= len(query.encode("utf-8")) <= 256:
        raise ValueError("Query length outside policy")

    if len(text.encode("utf-8")) > 8192:
        raise ValueError("Text length outside policy")

    return query in text
~~~

If the system has a specific reason to use regex for literal search, `re.escape(query)` represents special characters as data:

~~~python
def regex_contains_literal(text, query):
    if not isinstance(query, str) or not query:
        raise ValueError("Invalid literal query")

    if len(query.encode("utf-8")) > 256:
        raise ValueError("Literal query exceeds policy")

    if not isinstance(text, str) or len(text.encode("utf-8")) > 8192:
        raise ValueError("Text outside policy")

    pattern = re.compile(re.escape(query))
    return pattern.search(text) is not None
~~~

Example:

~~~text
User enters: a+b
Literal intent: find exact string "a+b"
Without escape: a+b is regex meaning repeated a
With re.escape: regex special characters are treated as literals
~~~

`re.escape` solely aims to **escape literal strings for Python regex grammar**. It does not replace HTML encoding, SQL parameterization, shell quoting, or URL validation. When literal substring search meets business needs, `query in text` exposes less surface area and is easier to understand.

## 25. Java: length limits for Pattern.compile and avoiding reliance on thread timeouts

In Java, `Pattern.compile` accepts a regex string. Example policy checking bytes/UTF-16 length and applying only to **application-authorized patterns**, not implicitly to all public users:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.regex.Pattern;

public final class RegexInputPolicy {
    public static final int MAX_PATTERN_UTF8_BYTES = 256;
    public static final int MAX_PATTERN_UTF16_UNITS = 256;
    public static final int MAX_INPUT_UTF8_BYTES = 8192;

    private RegexInputPolicy() {}

    public static String checkedPatternSource(String raw) {
        if (raw == null || raw.isEmpty()) {
            throw new IllegalArgumentException("Empty pattern");
        }
        if (raw.length() > MAX_PATTERN_UTF16_UNITS) {
            throw new IllegalArgumentException("Pattern too long");
        }
        if (raw.getBytes(StandardCharsets.UTF_8).length >
                MAX_PATTERN_UTF8_BYTES) {
            throw new IllegalArgumentException("Pattern too long");
        }

        // This is only a size guard, NOT a ReDoS detector.
        return raw;
    }

    public static String checkedMatchInput(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Missing input");
        }
        if (raw.getBytes(StandardCharsets.UTF_8).length >
                MAX_INPUT_UTF8_BYTES) {
            throw new IllegalArgumentException("Input too long");
        }
        return raw;
    }

    public static boolean matchesTrustedPattern(
            String input, Pattern approvedPattern) {
        return approvedPattern.matcher(
            checkedMatchInput(input)
        ).find();
    }
}
~~~

In Java, `String.length()` counts UTF-16 code units. `getBytes(StandardCharsets.UTF_8)` can **replace malformed Unicode sequences** depending on encoder configuration; if the application requires strict Unicode integrity, validate or use `CharsetEncoder` with `CodingErrorAction.REPORT` to reject malformed surrogate pairs. That is a separate encoding policy, not proof regarding ReDoS.

`matchesTrustedPattern` accepts a **Pattern already approved/compiled from trusted code or registry**, without calling `Pattern.compile(rawUserPattern)`. Thus, public input affects only the text, not the regex grammar.

### For tenant-configured patterns

Do not solve it with:

~~~java
// WRONG if letting public users supply arbitrary regexes without controls.
Pattern.compile(RegexInputPolicy.checkedPatternSource(rawUserPattern));
~~~

`checkedPatternSource` only enforces a length guard. If tenant-defined regexes are required, evaluate using a **compatible RE2/J binding** or a worker/process with dedicated resource budgets. Syntax differences such as backreferences and lookarounds must be resolved in the product contract, not by silently falling back to `java.util.regex`.

## 26. Go: regexp is an option with different timing characteristics

The Go standard library `regexp` uses a syntax and algorithm designed to avoid traditional exponential backtracking; regex matching exhibits linear-time behavior in input length for a fixed expression within the library's supported model.

That does not make **limiting pattern source** redundant:

~~~go
package regexpolicy

import (
    "errors"
    "regexp"
    "unicode/utf8"
)

const maxPatternBytes = 256
const maxInputBytes = 8192

func CompileUserPattern(raw string) (*regexp.Regexp, error) {
    if raw == "" ||
        !utf8.ValidString(raw) ||
        len([]byte(raw)) > maxPatternBytes {
        return nil, errors.New("invalid regex source size or encoding")
    }

    // regexp.Compile may return an unsupported syntax error.
    // Do not fall back to an engine with broader semantics.
    return regexp.Compile(raw)
}

func MatchBounded(re *regexp.Regexp, input string) (bool, error) {
    if re == nil || !utf8.ValidString(input) ||
        len([]byte(input)) > maxInputBytes {
        return false, errors.New("invalid match input")
    }
    return re.MatchString(input), nil
}
~~~

In Go, `len(raw)` already equals the byte count of the UTF-8 string representation; `len([]byte(raw))` in the example simply makes the unit explicit. Production applications must additionally bound **pattern count, compile frequency, memory/program size, data scan budget, authorization, and result count**. Do not assume linear in input length means every pattern carries identical cost.

### Compatibility must be documented for users

Go `regexp`/RE2-style engines do not support every syntax feature of PCRE/JavaScript/Python backtracking regexes, such as backreferences and certain lookarounds. Users should receive an **unsupported pattern feature** error rather than seeing patterns silently behave differently or get executed by a fallback engine.

## 27. Regex source length does not replace auth, rate limits, and quotas

A public endpoint permitting regex execution:

~~~text
POST /api/search/regex
{
  "pattern": "invoice",
  "flags": "i"
}
~~~

even with patterns under 256 bytes, can still be abused via request volume or dataset size:

- One account submits thousands of new patterns per minute causing compile/cache churn.
- Multiple tenants execute concurrently, exhausting CPU workers.
- A valid pattern scans an unindexed document set.
- A regex search returns millions of matches and the server serializes a huge output.
- An attacker sends many parallel requests to amplify total cost.

Layers that must work together:

~~~text
Authentication/authorization
  -> per-user/tenant quotas
  -> request body limit
  -> pattern source limit
  -> syntax/engine policy
  -> input/record scope limit
  -> execution deadline / resource isolation
  -> output count/bytes limit
  -> monitoring
~~~

Instead of viewing a regex limit as a standalone regex validation helper, treat it as part of a **resource consumption contract**.

## 28. What length threshold is reasonable?

There is no universal number such as "128 is safe, 1,024 is dangerous". Choose thresholds based on:

1. **Use case:** simple code-filtering rule or multi-branch alert DSL?
2. **Engine:** backtracking or RE2-style; compile/match characteristics.
3. **Data size:** a few hundred bytes of text or multi-kilobyte log events?
4. **Frequency:** runs once when saving a rule or millions of times over a stream?
5. **Resources:** API server, worker, and database RAM/CPU.
6. **Isolation capability:** dedicated processes/containers with termination/deadlines or not?
7. **Tenant impact:** can one rule block a shared queue serving many users?
8. **Auditability:** can engineering review a 256-byte pattern whereas 20 KiB is unreviewable?
9. **Business validity:** how long are real patterns, and can they be broken into multiple structured rules?

### Method for choosing thresholds

~~~text
Collect valid patterns in a test environment
  -> measure UTF-8/code-unit sizes
  -> measure compile time/memory and match cost against data fixtures
  -> determine a reasonable product maximum
  -> configure hard cap + soft warning (if needed)
  -> add quotas/timeouts/monitoring
  -> re-review when engine, schema, or data volume changes
~~~

**Do not raise the length limit merely so one blocked payload can run.** If a valid pattern is too long, examine whether it can be expressed as a **typed query**, split into approved rules, or executed offline in a sandbox.

## 29. Fail closed and controlled error messages

When a pattern exceeds the limit:

~~~json
{
  "error": "REGEX_PATTERN_TOO_LONG",
  "maxPatternUtf8Bytes": 256
}
~~~

The response may use status `422` or `400` per API contract. Crucially:

- **Do not compile** the rejected pattern.
- **Do not save** it as an active rule.
- **Do not drop the tail** and continue matching.
- Never allow callers **to raise the limit themselves** via query parameters like `maxLength=...` without authorization.
- Do not expose the full source in error responses or logs, especially patterns that might contain private information.
- Record `userId`, `tenantId`, `correlationId`, policy version, and error category using structured logging.
- When an async job exceeds its budget, its status must be **failed/not evaluated**, never quietly turned into `no match` if the system uses rules for security decisions.

### Consistent response mapping

~~~text
InvalidType                -> 400/422
EmptyPattern               -> 400/422
PatternTooLong             -> 400/422
UnsupportedFlag            -> 400/422
RegexSyntaxError           -> 400/422
UnsupportedRegexConstruct  -> 400/422
ExecutionBudgetExceeded    -> 429/503/504 or job error per contract
UnauthorizedPattern        -> 403/404 per resource policy
~~~

Status codes are **API design suggestions**, not mandatory mappings for every system. What matters is distinguishing input errors, permission errors, syntax errors, and resource errors, without ignoring execution failures.

## 30. Storing patterns: canonical schema and engine version

For long-lived stored regex rules, schemas should have explicit provenance:

~~~json
{
  "ruleId": "rule-2048",
  "source": "^order-[0-9]{1,6}$",
  "flags": "i",
  "engine": "re2",
  "schemaVersion": 1,
  "enabled": true
}
~~~

Storing an ambiguous single string is discouraged:

~~~text
regex = "/^order-[0-9]{1,6}$/i"
~~~

leaving each component to parse slashes/flags according to differing rules.

### Why an explicit schema is needed

- `source` is separated from `flags`, simplifying type/byte-budget checks.
- `engine` records the syntax set for which the rule was approved; never swap engines silently at runtime.
- `schemaVersion` supports policy migrations.
- `enabled` prevents activating unreviewed rules automatically.
- `ruleId`, `tenantId`, and `ownerId` are checked for business permissions.

When reading from the database to execute, **do not assume trustworthiness** merely because the data passed old validation. If a rule belongs to an unsupported engine/version, mark it as needing migration/review rather than compiling it in a more permissive engine.

## 31. Compiler cache: bounding object count and stored size

Regex compilation can sometimes cost more than a single match, so applications may cache compiled patterns. If keys are arbitrarily chosen by clients and the cache is unbounded, users can supply many distinct patterns to cause **memory pressure**.

Principles:

1. Cache only **patterns that passed policy**.
2. Keys must include **engine, source, flags, and policy version**, not source alone.
3. Limit entry count/bytes via LRU or an equivalent mechanism.
4. Enforce auth/tenant isolation on metadata and rule ownership.
5. Rate-limit compilation frequency separately from match frequency.
6. Never cache syntax errors or arbitrary unbounded payloads.
7. Maintain TTL/invalidation when policies change or rules are revoked.

A 20-byte pattern mutated by a user into tens of thousands of variants can still create heavy load. **Pattern length limits** are necessary, yet do not replace cache cardinality limits.

## 32. Failure-handling strategy when regex is used for security controls

For ordinary regex search, exceeding budgets can return an error asking the user for a simpler query. Yet regex is also used in:

- URL/domain allowlist checks.
- Sensitive data filters.
- Fraud/anomaly detection.
- Policy rules or content moderation.
- WAF/request filters.

If a rule cannot be evaluated due to timeout, returning `false` or skipping the rule can **inadvertently grant access** or blind detection.

Define a three-state outcome:

~~~text
MATCH
NO_MATCH
INDETERMINATE (invalid pattern / timeout / resource exceeded)
~~~

In a **security enforcement path**, `INDETERMINATE` must usually **fail closed** according to reviewed policy. In a search UI, you can report "search could not be completed" without producing false results.

Do not apply the exact same default error handling to every domain. Failing closed must be balanced against availability/threat models, yet a "stalled rule" must never become "checked and safe".

## 33. Side channels and sensitive data via regex search

A regex search endpoint can let users configure patterns to probe for strings inside records they are not permitted to read directly.

Example:

~~~text
User lacks permission to view private document contents
  -> API regex endpoint still scans the entire database
  -> API returns match count or response time
  -> Can leak information even when the regex is fast and short
~~~

Pattern size limits **are not authorization**. You must:

- Apply tenant/user/resource scope **before scanning**.
- Return matches/counts only within datasets the caller is permitted to read.
- Disallow searching across unauthorized hidden fields.
- Limit request counts, result granularity, and output.
- Avoid letting timing/error semantics act as an unnecessary oracle.

**Regex injection** and **ReDoS** are related yet distinct: a pattern with linear complexity can still violate **data read permissions** if query scoping is wrong.

## 34. Second-order ReDoS: legacy regexes executed in new jobs

A tenant saves an alert rule while the system uses engine A:

~~~text
2025: API receives pattern and saves to DB
2026: new background worker reads pattern from DB
2026: worker switches to engine B with different syntax/complexity
2026: worker applies rule to a high-volume data stream
~~~

If the worker trusts that "it's in the database so it was approved", it may skip length checks and engine compatibility checks. A once-benign pattern can become a burden when:

- Data volume grows sharply.
- Input text becomes longer or its distribution shifts.
- Engine versions change.
- Default regex flags change.
- Compilation caching changes.
- Workers run more rules concurrently.

### Recommended workflow

1. Record rule provenance and schema/engine versions.
2. Revalidate pattern source length and syntax against **current policy** upon activation/execution.
3. If a rule fails, transition it to **quarantined/needs review**, never silently truncating or falling back.
4. Switch engines only after migrations and regression tests.
5. Enforce execution budgets in the job runtime even for approved rules.
6. Audit all services consuming the same rules from databases/caches/queues.

This is **second-order regex injection/ReDoS risk**: data initially stored as text is later interpreted as a regex language in a new context.

## 35. Testing regex length limits does not mean creating DoS payloads

When security testing, there is no need to build multi-million-character strings or run exploding backtracking regexes on production machines. Split testing into layers:

| Layer | Purpose | Safe testing approach |
|---|---|---|
| Type/length unit tests | Verify rejection before compile | Short strings at boundaries 0, 255, 256, 257 bytes |
| Unicode/encoding tests | Verify measurement units | Emoji/multibyte, JSON/URL decoding |
| Syntax/flag tests | Verify grammar/engine contract | Unsupported patterns, invalid flags |
| Complexity screening | Verify policy blocking risky constructs | AST/linter on source, no long-input matching |
| Engine compatibility | Ensure RE2/Go behavior | Small fixtures with deadlines |
| Execution isolation | Prove worker can be stopped | Simulated slow task, no exploding regex needed |
| Integration | Verify request → saved rule → worker | Test environment with very small dataset |
| Authorization | Verify tenant/user/resource | Valid pattern, unauthorized user |
| Load/resource budget | Verify quotas and concurrency | Bounded test fixtures/traffic, no load on production |

**Never turn a ReDoS test into a real DoS attack on live systems.** When benchmarking worst-case regex behavior is needed, run only inside an **isolated, resource-capped test runner** with bounded measurements and low input limits; abort before CPU/memory budgets are breached.

## 36. Regex length limit test matrix

In the table below, illustrative limits are:

~~~text
maxPatternUtf8Bytes = 256
maxPatternUtf16Units = 256 (Node/Java examples)
maxInputUtf8Bytes = 8192
flags = "" or "i"
~~~

| ID | Case | Expectation |
|---|---|---|
| RL-01 | Empty pattern `""` | Rejected if rule requires a source |
| RL-02 | 1-byte ASCII pattern | Passes length check, continues to grammar policy |
| RL-03 | 255-byte ASCII source | Passes length guard |
| RL-04 | Exact 256-byte ASCII source | Passes length guard |
| RL-05 | 257-byte ASCII source | Rejected before compile |
| RL-06 | 63 emojis, 4 UTF-8 bytes each | 252 bytes, passes byte guard if code units are also valid |
| RL-07 | 65 emojis, 260 UTF-8 bytes | Rejected despite being only 130 UTF-16 units |
| RL-08 | Long combining Unicode data | Count bytes/code units, not merely graphemes |
| RL-09 | Object/array/null/number as `source` | Type-rejected, not coerced to string |
| RL-10 | Whitespace-only source | Per grammar/product contract; not implicitly valid |
| RL-11 | Overlong source with invalid regex syntax | Rejected on length before compile |
| RL-12 | Under-limit source with invalid syntax | Rejected on syntax, not executed |
| RL-13 | Short source with nested quantifiers | **Length guard may allow it through**; engine/complexity policy must handle it |
| RL-14 | Huge quantifier bound in short source | Enforce structural/quantifier policy |
| RL-15 | Backreference unsupported in RE2 | Rejected, no fallback to backtracking engine |
| RL-16 | Flags `""` and `"i"` | Pass exact allowlist |
| RL-17 | Flags `"g"`, `"m"`, `"ii"`, number, or array | Rejected |
| RL-18 | Pattern from JSON Unicode escapes | Check value after JSON parse |
| RL-19 | Pattern from URL `%2B` | Check source after URL parse |
| RL-20 | Double-encoded `%252B` | No second decode after guard |
| RL-21 | Pattern normalized/transformed after validation | Revalidate or remove transform |
| RL-22 | Input text exceeds 8192 UTF-8 bytes | Matcher not invoked |
| RL-23 | Wrong-type input | Rejected |
| RL-24 | Input exceeds limit at worker while rule is valid | Worker returns unable-to-evaluate status |
| RL-25 | Rule exists but belongs to wrong tenant | Rejected before compile/query |
| RL-26 | Exceeds max rules/job | Rejected or split per policy |
| RL-27 | One rule running across too many records | Stopped by total-work budget |
| RL-28 | Global matching returns too many results | Cap **allowed result count** and indicate truncation explicitly; do not truncate regex source |
| RL-29 | New pattern every request churning cache | Compile-rate limit, bounded cache |
| RL-30 | Saved rule violates new policy | Quarantine/review, do not auto-run |
| RL-31 | Worker hits deadline | Real termination, resource release, no fail open |
| RL-32 | User sends continuous syntax errors | Rate limits and error logging without raw secrets |
| RL-33 | Database regex query scans many records | Query time/resource limits + authorization |
| RL-34 | Source only needs literal search | Do not compile to regex unnecessarily |
| RL-35 | Client selects engine or raises limit | Cannot self-escalate privileges |
| RL-36 | Regex engine differs between API and worker | Reject or migrate explicitly; no silent syntax shift |
| RL-37 | Error/timeout on security rule | Do not default to `NO_MATCH` or `ALLOW` |
| RL-38 | Batch import containing 1000 short patterns | Limit count/total bytes, not just per-pattern |
| RL-39 | Query returns many captures | Limit result count/bytes |
| RL-40 | Regex used in frontend browser | Do not block UI main thread on untrusted data/rules |

**Note on case RL-13:** a short pattern not being rejected by the **length guard** is the expected behavior of a length guard. Tests must demonstrate that **overall policy** has another layer addressing that risk, rather than forcing a length-checking function to pretend it understands complexity.

## 37. Node.js unit tests: boundaries and Unicode

Example using `node:test` and `node:assert/strict`; `parseRegexDefinition` and `validateMatchInput` from Sections 12 and 15 should be imported from the implemented module:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

// import {
//   parseRegexDefinition,
//   validateMatchInput
// } from "./regex-policy.js";

function definition(source, flags = "") {
  return { source, flags };
}

test("accepts ASCII length at the configured boundary", () => {
  const source = "a".repeat(256);
  const parsed = parseRegexDefinition(definition(source));
  assert.equal(parsed.source.length, 256);
  assert.equal(parsed.flags, "");
});

test("rejects source one byte beyond the boundary", () => {
  assert.throws(
    () => parseRegexDefinition(definition("a".repeat(257))),
    /length/
  );
});

test("uses UTF-8 bytes, not only UTF-16 code units", () => {
  const within = "🧩".repeat(63); // 252 UTF-8 bytes.
  const beyond = "🧩".repeat(65); // 260 UTF-8 bytes.

  assert.equal(
    parseRegexDefinition(definition(within)).source,
    within
  );
  assert.throws(
    () => parseRegexDefinition(definition(beyond)),
    /length/
  );
});

test("rejects empty, non-strings and unknown object fields", () => {
  for (const source of ["", null, [], {}, 17]) {
    assert.throws(
      () => parseRegexDefinition(definition(source))
    );
  }

  assert.throws(
    () => parseRegexDefinition({
      source: "abc",
      flags: "",
      arbitraryOption: true
    })
  );
});

test("enforces an exact flag policy", () => {
  assert.equal(
    parseRegexDefinition(definition("abc", "i")).flags,
    "i"
  );

  for (const flags of ["g", "m", "ii", "u", "gi", null]) {
    assert.throws(
      () => parseRegexDefinition(definition("abc", flags))
    );
  }
});

test("limits match input independently", () => {
  assert.equal(validateMatchInput("a".repeat(8192)).length, 8192);
  assert.throws(
    () => validateMatchInput("a".repeat(8193)),
    /too long/
  );
});

test("short source is not automatically safe from ReDoS", () => {
  const nestedPattern = "^(a+)+$";
  const parsed = parseRegexDefinition(definition(nestedPattern));

  // Size guard accepts the short source; DO NOT match this pattern
  // against long strings using a backtracking engine in unit tests.
  assert.equal(parsed.source, nestedPattern);
});
~~~

All assertions in this group test only **the length/type/flag contract**. With an RE2-based compiler, add tests for unsupported syntax ensuring **no fallback** to `RegExp`. For a pure length guard, expecting it to reject all nested quantifier structures is inappropriate; that belongs to a separate complexity/engine policy layer.

### Testing against "silent truncation"

~~~javascript
test("never truncates source that is too long", () => {
  const raw = "x".repeat(257);

  assert.throws(
    () => parseRegexDefinition(definition(raw))
  );
  assert.equal(raw.length, 257);
});
~~~

Never test by slicing input and compiling anyway, because **truncation alters regex meaning**.

## 38. Node.js tests for parsing and compilation boundaries

An API accepting `source` in JSON/URL queries can encounter issues if it checks raw bytes at one layer and decodes again later:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("URL decoding precedes regex policy", () => {
  const decoded = new URLSearchParams(
    "source=a%2Bb&flags=i"
  );

  const rule = parseRegexDefinition({
    source: decoded.get("source"),
    flags: decoded.get("flags")
  });

  assert.equal(rule.source, "a+b");
  assert.equal(rule.flags, "i");
});

test("JSON unicode escape yields the actual regex source", () => {
  const payload = JSON.parse(
    '{"source":"a\\u002Bb","flags":""}'
  );

  const rule = parseRegexDefinition(payload);
  assert.equal(rule.source, "a+b");
});

test("do not decode a previously validated value again", () => {
  const firstPass = new URLSearchParams(
    "source=a%252Bb"
  ).get("source");
  assert.equal(firstPass, "a%2Bb");

  const checked = parseRegexDefinition({
    source: firstPass,
    flags: ""
  });
  assert.equal(checked.source, firstPass);

  // Another decode pass would alter regex meaning:
  assert.equal(decodeURIComponent(firstPass), "a+b");
  // Policy: no second decode step after validation.
});
~~~

In the JavaScript code block above, **the JSON string literal** is written with the backslashes needed so `JSON.parse` receives the JSON escape sequence rather than letting the JavaScript parser transform it beforehand. When moving tests into a codebase, verify the actual raw payload through an HTTP test client.

### Testing controlled RE2 compilation

~~~javascript
// With the re2 package installed in the test environment.
test("RE2 compiler does not fall back on unsupported syntax", () => {
  const valid = compileRuleWithRe2({
    source: "^a{1,4}$",
    flags: ""
  });
  assert.equal(valid.test("aaa"), true);

  // Backreference is outside the syntax subset supported by RE2.
  assert.throws(
    () => compileRuleWithRe2({
      source: "(a)\\1",
      flags: ""
    }),
    /Invalid or unsupported regex/
  );
});
~~~

This tests **engine-specific policy**; `compileRuleWithRe2` must be imported and the `re2` package must be available in that environment. Do not extrapolate this test into conclusions about all regex engines or versions.

## 39. Python unit tests: source and input limits

Example with `unittest` for the functions in Section 23:

~~~python
import unittest

# from app.regex_policy import (
#     parse_pattern_source,
#     check_match_input,
# )


class RegexLengthPolicyTests(unittest.TestCase):
    def test_accepts_boundary(self):
        source = "a" * 256
        self.assertEqual(parse_pattern_source(source), source)

    def test_rejects_too_long(self):
        with self.assertRaises(ValueError):
            parse_pattern_source("a" * 257)

    def test_counts_utf8_bytes(self):
        self.assertEqual(
            parse_pattern_source("🧩" * 63),
            "🧩" * 63
        )
        with self.assertRaises(ValueError):
            parse_pattern_source("🧩" * 65)

    def test_rejects_empty_and_wrong_type(self):
        for bad in (None, 1, [], {}):
            with self.assertRaises(TypeError):
                parse_pattern_source(bad)
        with self.assertRaises(ValueError):
            parse_pattern_source("")

    def test_rejects_unpaired_surrogate(self):
        with self.assertRaises(ValueError):
            parse_pattern_source("\ud800")

    def test_input_has_separate_limit(self):
        self.assertEqual(
            check_match_input("a" * 8192),
            "a" * 8192
        )
        with self.assertRaises(ValueError):
            check_match_input("a" * 8193)

    def test_short_pattern_does_not_prove_safety(self):
        source = "^(a+)+$"
        self.assertEqual(
            parse_pattern_source(source),
            source
        )
        # Do not match this source against long input in unit tests.


if __name__ == "__main__":
    unittest.main()
~~~

The tests only check **UTF-8 byte budget** and types. If the system also limits Unicode code points or AST node count, add independent tests for those units. A test with `"🧩" * 63` illustrates multibyte Unicode yet cannot represent all grapheme sequences with combining characters.

## 40. Testing Java and Go per engine contract

### Java JUnit: pattern length guard

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class RegexInputPolicyTest {
    @Test
    void acceptsPatternAtAsciiByteBoundary() {
        String source = "a".repeat(256);
        assertEquals(
            source,
            RegexInputPolicy.checkedPatternSource(source)
        );
    }

    @Test
    void rejectsPatternOverByteBoundary() {
        assertThrows(
            IllegalArgumentException.class,
            () -> RegexInputPolicy.checkedPatternSource(
                "a".repeat(257)
            )
        );
    }

    @Test
    void checksInputLimitIndependently() {
        assertEquals(
            "a".repeat(8192),
            RegexInputPolicy.checkedMatchInput(
                "a".repeat(8192)
            )
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> RegexInputPolicy.checkedMatchInput(
                "a".repeat(8193)
            )
        );
    }
}
~~~

**Note:** in Java, `String.repeat` is available since Java 11. The illustrative test suite runs on Java 17 as in Section 25. Do not treat this JUnit test as a claim that `java.util.regex` prevents exponential backtracking.

### Go: testing size, syntax, and exact errors

~~~go
package regexpolicy

import (
    "strings"
    "testing"
)

func TestCompileSourceBounds(t *testing.T) {
    if _, err := CompileUserPattern(
        strings.Repeat("a", 256),
    ); err != nil {
        t.Fatalf("boundary pattern rejected: %v", err)
    }

    if _, err := CompileUserPattern(
        strings.Repeat("a", 257),
    ); err == nil {
        t.Fatal("overlength pattern was accepted")
    }
}

func TestRejectsUnsupportedRegexSyntax(t *testing.T) {
    // Go regexp does not allow backreferences.
    if _, err := CompileUserPattern("(a)\\1"); err == nil {
        t.Fatal("unsupported backreference was accepted")
    }
}

func TestInputHasIndependentBudget(t *testing.T) {
    re, err := CompileUserPattern("^a+$")
    if err != nil {
        t.Fatal(err)
    }

    if _, err := MatchBounded(
        re, strings.Repeat("a", 8193),
    ); err == nil {
        t.Fatal("oversized input was not rejected")
    }
}
~~~

This Go test validates a **set of engine-supported semantics** and bounds; it is not meant to benchmark CPU at service-saturating levels. For Unicode, add byte-cap and `utf8.ValidString` cases per schema.

## 41. Node.js API example: multi-layered bounded regex search

Suppose the product has an **advanced** feature solely for accounts authorized to search with regex across a set of documents they are allowed to read. Express + RE2 architecture example:

~~~javascript
import express from "express";
import RE2 from "re2";
import { Buffer } from "node:buffer";

const app = express();
app.use(express.json({ limit: "4kb" }));

const MAX_SCANNED_RECORDS = 500;
const MAX_RESULTS = 50;
const MAX_RECORD_UTF8_BYTES = 8192;

app.post("/api/advanced-search/regex", async (req, res) => {
  if (!req.auth?.canUseRegexSearch) {
    return res.status(403).json({ error: "Not allowed" });
  }

  let regex;
  try {
    const definition = parseRegexDefinition(req.body);
    regex = new RE2(definition.source, definition.flags);
  } catch {
    return res.status(422).json({
      error: "Invalid or unsupported regex"
    });
  }

  // Require rate limit, quota, and user/tenant scope at the service layer.
  // Enforce query limit AT the data source; do not load all then slice.
  const records = await listAuthorizedDocumentsBounded({
    user: req.auth,
    maxRows: MAX_SCANNED_RECORDS
  });

  const matches = [];
  let skippedOversized = 0;

  for (const record of records) {
    if (typeof record.title !== "string" ||
        Buffer.byteLength(record.title, "utf8") >
          MAX_RECORD_UTF8_BYTES) {
      skippedOversized++;
      continue;
    }

    if (regex.test(record.title)) {
      matches.push({
        id: record.id,
        title: record.title
      });
      if (matches.length >= MAX_RESULTS) break;
    }
  }

  return res.json({
    results: matches,
    scannedAtMost: MAX_SCANNED_RECORDS,
    truncated: matches.length >= MAX_RESULTS,
    skippedOversized
  });
});
~~~

This is an **illustrative architecture**, not a complete production endpoint. `req.auth`, `listAuthorizedDocumentsBounded`, and quota middleware are assumed components requiring real implementation. Data skipped for being too long must be reported or handled per contract; **never treat "skipped" as a no-match result** in security enforcement.

### What is protected?

1. **Permission to use regex** is checked separately from data read permission.
2. **Body size** is bounded before JSON parsing.
3. **Pattern byte/code-unit length** and flags are checked by policy.
4. **RE2-style engine** curbs catastrophic backtracking risk, with declared compatibility.
5. **Record scope** is constrained by user/tenant and capped directly at the data source.
6. **Per-record input bytes** are checked before matching.
7. **Returned result count** is capped.
8. **Rate limits/concurrency/deadlines** must still be added, especially if requests trigger many compile operations.

### Areas still needing completion

- If `records` exceeds `MAX_SCANNED_RECORDS` and the service returns the first page, the response must indicate **partial results**; avoid letting the UI imply a whole-dataset search.
- If pagination is desired, design cursors and a **total budget** across pages.
- If user-authored patterns are used in authorization, skipping oversized records is **inappropriate**.
- When searching millions of documents, switch to managed indexing/query languages instead of fetching individual records and running regex inside the API worker.
- If `listAuthorizedDocumentsBounded` fails to enforce scope properly, a safe regex engine can still become a **data exposure oracle**.

## 42. Integration tests: preventing overlong pattern compilation on every path

A unit test for `parseRegexDefinition` may pass, yet the API may still have another path compiling raw source. Integration testing should observe the full path:

~~~text
POST /api/rules
  -> JSON parse
  -> auth + pattern policy
  -> do not compile when too long
  -> do not save enabled rule
  -> stable error response

GET /api/rules/{id}/run
  -> auth + read DB
  -> revalidate stored rule + engine version
  -> bounded worker
  -> bounded result output
~~~

### Two types of tests to include

**API contract tests:**

- Send a 257-ASCII-byte pattern when the max is 256.
- Assert the API returns a validation error, creates no new rule, and invokes neither compiler nor worker.
- Send a size-valid 256-ASCII-byte pattern; verify it proceeds to **grammar/engine policy** instead of being silently truncated.
- Send wrong-type fields or disallowed flags.
- Send a valid pattern from a user lacking rule-creation permission; backend rejects before using regex.

**Background worker integration tests:**

- Seed a legacy-version rule violating current limits (test fixture, not production records).
- The worker must detect the policy mismatch, mark it as needing review, and **not run the matcher**.
- A policy-valid rule receiving an over-budget input must return `INDETERMINATE` or a defined status, never silently converting to `NO_MATCH`.
- Multiple jobs from the same tenant exceeding quotas must be concurrency-limited.
- When a worker is asked to terminate, resources are reclaimed and the job ends with a clear final status.

### Verifying deadlines without running malicious regexes

To test termination mechanisms, provide an **intentionally slow test-only worker task** (e.g., an orchestrated wait or bounded computation) and verify the scheduler kills the process at the deadline. There is no need to run catastrophic backtracking patterns until CPU saturates. Timeout tests must verify **the operation actually stops**, not merely that an HTTP-side Promise rejected.

## 43. Observability: measuring cost rather than only counting requests

Useful operational metrics:

| Metric | Meaning |
|---|---|
| `regex_pattern_bytes` | Distribution of accepted pattern sizes |
| `regex_input_bytes` | Distribution of matched text sizes |
| `regex_compile_duration_ms` | Compilation cost by engine/version |
| `regex_match_duration_ms` | Match cost; p50/p95/p99 |
| `regex_matches_per_job` | Result volume |
| `regex_patterns_per_job` | Fan-out level |
| `regex_records_scanned` | Search workload |
| `regex_budget_exceeded_total` | Count of tasks exceeding budget |
| `regex_invalid_pattern_total` | Syntactically/grammatically invalid patterns |
| `regex_rejected_length_total` | Patterns blocked by byte/code-unit limits |
| `regex_worker_terminated_total` | Count of hard deadline/process terminations |
| `regex_active_jobs` | Current concurrency |
| `regex_cache_entries` | Cache cardinality/memory pressure |

Never use raw patterns as **metric labels**, as cardinality becomes nearly infinite and can expose data. Use only low-cardinality labels such as `engine`, `tenantTier`, `errorType`, `policyVersion`; weigh privacy requirements when recording tenant identifiers.

### Safe logging

When rejecting an overlong pattern:

~~~json
{
  "event": "regex_pattern_rejected",
  "reason": "length_limit",
  "patternUtf8Bytes": 257,
  "configuredMaxBytes": 256,
  "policyVersion": 1
}
~~~

Normally, there is no need to log the raw regex source. If investigations require an identifier, use an opaque rule ID or keyed fingerprint per security procedures; never turn arbitrary user input into verbatim log fields.

### Warning signals

- p99 compile/match duration rises after an engine or rule-set change.
- Sudden spike in rejected patterns on an endpoint.
- One tenant generates many new rules, high compile rates, or repeated failures.
- Cache entries climb rapidly without matching traffic growth.
- Worker deadline terminations recur on similar data.
- DB regex query scan volume rises after index/query planner changes.

**Alert thresholds must be grounded in actual baselines**, not assigned a universal constant across all systems.

## 44. Fixing a lingering regex length limit bug

Suppose an endpoint `/search?pattern=...` currently calls:

~~~javascript
const regex = new RegExp(req.query.pattern);
const matched = logs.filter((line) => regex.test(line));
~~~

An ordered remediation plan:

1. **Define the contract:** do users genuinely need regex or just literal search?
2. **Narrow the surface:** if literal, switch to `includes` or indexed search.
3. If regex is required, **define engine policy** and permitted pattern features; consider RE2-style.
4. **Bound request body/query parsing**, type, pattern UTF-8 bytes, and flags before compiling.
5. **Bound input bytes** per log entry and total records/job.
6. **Constrain log read permissions** by user/tenant before matching.
7. **Limit pattern count, compile frequency, and concurrency**.
8. **Limit output count/bytes**, avoiding `toArray()` or materializing all matches.
9. When advanced regex is required, use **isolated execution** with real termination and clear quotas.
10. **Revalidate saved patterns** and specify how incompatible legacy rules are handled.
11. **Add unit/integration tests** and instrumentation.
12. Roll out in stages, monitoring p95/p99 latency, error rates, and resource cost.

### Do not treat a regex linter as a standalone patch

A linter flagging "catastrophic-looking" patterns can have false positives and false negatives, especially across different engines. Adding only a linter while still letting arbitrary regex source execute on unbounded input on the API main thread leaves **the core resource exhaustion intact**.

### Do not treat an input cap as a standalone patch

Reducing input from several MB down to 8 KiB helps, yet backtracking patterns can still take huge amounts of time on much shorter strings. If the system requires latency guarantees, control engine/syntax and execution budgets as well.

## 45. Common misconceptions and anti-patterns

| Misconception | Why it is wrong | Correct approach |
|---|---|---|
| "Capping patterns at 256 characters prevents ReDoS" | Short patterns can still exhibit exponential backtracking | Engine/complexity policy + input/work budgets |
| "Limiting input alone is enough" | Very short patterns and moderate inputs can still exhaust CPU | Add engine/structural controls |
| "Longer regex is slower, shorter regex is faster" | Match complexity does not depend solely on source length | Measure compile and match costs |
| "Truncating overlong patterns is safe" | Can alter anchors/grammar, causing wrong results | Reject, never truncate |
| "UI maxlength protects the API" | Clients can call HTTP directly | Server-side validation |
| "Regex stored in DB is trusted" | Legacy/third-party/tenant data can still be untrusted | Revalidate at execution time |
| "`String.length` is UTF-8 bytes" | JS uses UTF-16 code units | `Buffer.byteLength` and explicit unit definitions |
| "Counting visible graphemes suffices" | One grapheme can span multiple code points/bytes | Measure real resource units |
| "`%2B` is a regex operator at every layer" | Only once URL parser decodes it to `+` | Validate after decoding |
| "Just use regex to find nested quantifiers" | Does not cover all backtracking paths/engines | AST/linter + engine/quotas |
| "`Promise.race` timeout interrupts sync regex" | Blocked main thread cannot run timers | Worker/process isolation/suitable engine |
| "Java Future timeout stops all regexes" | Regex computation can continue running | Real termination capability + process budget |
| "RE2 handles every PCRE regex" | Different syntax subset, omits certain constructs | Declare subset, reject unsupported |
| "If RE2 fails, fall back to RegExp" | Reopens backtracking risk | Fail closed |
| "Syntactically valid pattern is enough" | Still leaves complexity, scope, and authorization flaws | Multi-layered policy |
| "Literal regex search requires new RegExp" | Substring search needs no regex grammar | `includes` or context-appropriate `re.escape` |
| "Only check a single match" | Pattern × record × request drives total cost | Quotas, fan-out, rate, concurrency |
| "`matchAll` returning an array is convenient" | Can materialize huge volumes | Bounded iteration with result limit |
| "DB regex queries already use indexes" | Index usage depends on pattern/query plan | Verify planner, budgets, and limits |
| "Safe regex means no data leakage" | Search scope can exceed permissions | Enforce tenant authorization |
| "Timeout = no match" | Can fail open in security controls | INDETERMINATE/error |
| "Blocking syntax errors is enough" | Valid syntax can still be expensive | Complexity/resource policy |
| "Log raw patterns for debugging" | Can expose data and explode cardinality | Structured bounded logging |

## 46. Code review checklist: Regex length limit

1. Does the feature **genuinely need regex**, or only literal search, prefix, suffix, enum, or typed filters?
2. Is regex source hardcoded, admin-configured, tenant-submitted, imported from a file, or loaded from a database?
3. Does anywhere construct regexes via `new RegExp(raw)`, `re.compile(raw)`, `Pattern.compile(raw)`, or `regexp.Compile(raw)` without passing policy?
4. Does any endpoint reflect raw input into a NoSQL/database regex query?
5. Is the **pattern limit unit** UTF-8 bytes, UTF-16 code units, code points, or AST nodes?
6. Is the limit enforced **before parse/compile** and on the actual backend/worker?
7. Is validation performed on the value after JSON/URL decoding?
8. Are there any decode/normalization steps after validation that alter the source's meaning?
9. Are overlong patterns **rejected** rather than truncated or silently stripped?
10. Are string type, non-empty source, and lower/upper length bounds checked?
11. Is there an exact flags allowlist rejecting unsupported flags?
12. Is **length guard** distinguished from **ReDoS safety/complexity analysis**?
13. Which constructs does the engine support, and can it exhibit exponential backtracking?
14. Are nested quantifiers, overlapping alternations, backreferences, or unnecessarily large quantifier bounds permitted?
15. Is syntax validated by the chosen engine with **no fallback** to a broader engine?
16. Does input/haystack length have a separate budget at the match boundary?
17. Are over-budget inputs handled per **security vs. search semantics** without failing open?
18. Are there limits on max patterns/job, max scans, max compile frequency, and max results?
19. Are there CPU deadlines and real termination mechanisms when using backtracking engines on user-influenced data?
20. If running in a browser, does it avoid blocking the UI main thread on untrusted regex/data?
21. Are regex rules scoped by tenant/user/resource before scanning data?
22. Do DB regex queries have limits/timeouts/query-planner controls?
23. Is there a bounded compiled-regex cache with invalidation and keys containing engine/flags?
24. Are rules loaded from databases/queues revalidated when workers read them?
25. Do rules carry schema version, engine version, owner, and enabled/disabled status?
26. When changing engines, are migrations/regression tests run instead of silent swaps?
27. Do tests cover `max-1/max/max+1` boundaries, multibyte Unicode, and wrong types?
28. Do tests prove short dangerous-looking patterns **are not mistaken as safe due to length**, without running production DoS stress?
29. Are timeouts/worker terminations tested using isolated fixtures without harmful load?
30. Are compile/match latency, memory pressure, and budget-exceeded metrics measured per engine/policy?
31. Does logging avoid raw patterns, uncontrolled metric labels, and sensitive data?
32. Is there a clear contract for invalid patterns, unsupported engine features, and execution timeouts?
33. If a security rule cannot be evaluated, is the **INDETERMINATE** state handled per policy?
34. Does the UI inform users that regex grammar is a supported subset rather than promising full PCRE compatibility?
35. Are quotas/rate limits/concurrency enforced for both anonymous and authenticated users?

This checklist must be applied **both where patterns are created and where stored patterns are executed**. One place might enforce a length guard while another still compiles raw source directly.

## 47. Scenario exercise: multi-tenant log alert rules

A log management platform provides features:

- Each tenant can create regex-based alert rules.
- Each event has a `message` field taken from application/HTTP logs from multiple sources.
- Alert rules are stored in a database and evaluated on the stream by a background worker.
- Users can test a rule against a sample log on the admin page.
- A rule can be reused in batch exports or reports.

Current implementation:

~~~javascript
// WRONG: no limits on pattern, input, flags, or total work.
function evaluateEvent(rule, event) {
  const re = new RegExp(rule.pattern);
  return re.test(event.message);
}
~~~

Someone authorized to create rules can submit a very long pattern to spike compile/memory, or a short pattern triggering heavy backtracking on messages controlled by other clients. Workers running many rules over many events can impact other tenants.

### Business requirements

1. **Rule creation:** only users with `canManageAlertRules` within the tenant may create/edit rules.
2. **Pattern source:** at most 256 UTF-8 bytes, and 256 UTF-16 code units if the worker is Node.js.
3. **Flags:** empty or `i` only.
4. **Engine:** use an RE2-compatible engine; unsupported constructs must return errors, no fallback.
5. **Message length:** at most 8 KiB UTF-8 per event processed by regex.
6. **Rule count:** at most 20 active rules/tenant during the pilot phase.
7. **Fan-out:** each event runs no more than the tenant's approved rules; workers have explicit concurrency/time budgets.
8. **Result:** return `MATCH`, `NO_MATCH`, or `INDETERMINATE` when evaluation fails.
9. **Event authorization:** events belonging to a tenant are evaluated only by that tenant's rules, except explicitly delegated system rules.
10. **Migrations:** legacy rules must pass validation under the new engine version before being enabled.
11. **Preview:** UI must not run untrusted regex on the browser main thread if there is risk of freezing the interface.
12. **Observability:** track compile/match duration, budget-exceeded events, and request rate without recording raw patterns in metric labels.

### Proposed rule creation API

~~~json
{
  "tenantId": "tenant-42",
  "source": "^ERROR:[ ]+",
  "flags": "i",
  "enabled": true
}
~~~

**Note:** `tenantId` in the request **does not prove the caller has permission** for that tenant. The backend must bind authorization to the authenticated principal/session and resource scope. `enabled` also requires policy: rule validation/approval may be required before enabling.

### Suggested processing design

~~~mermaid
flowchart TD
    A["POST rule: source + flags"] --> B["Auth + tenant quota"]
    B --> C["Parse JSON + schema"]
    C --> D{"Pattern UTF-8/code units within limits?"}
    D -->|No| X["Reject 400/422; do not compile"]
    D -->|Yes| E["RE2-compatible compile + syntax policy"]
    E --> F["Save rule with engine/policy version"]
    F --> G["Worker reads rule and revalidates"]
    G --> H["Receive tenant-scoped event"]
    H --> I{"Event input bytes within limits?"}
    I -->|No| Y["INDETERMINATE or workflow policy"]
    I -->|Yes| J["Bounded match execution"]
    J --> K["MATCH / NO_MATCH"]
    K --> L["Notification + rate limit + audit"]
~~~

### Inputs to test

~~~text
source=""                  -> Reject.
source="a" x 256           -> Passes byte limit, check syntax.
source="a" x 257           -> Reject before compile.
source="🧩" x 65           -> Reject because >256 UTF-8 bytes.
source="^(a+)+$"           -> Under length cap yet must still evaluate engine/complexity policy.
source="(a)\\1"            -> RE2-compatible engine may reject unsupported backreference.
flags="g"                  -> Reject as outside allowlist.
flags="i"                  -> Valid flag.
message bytes=8192         -> Passes input cap, if schema valid.
message bytes=8193         -> Do not execute matcher.
active rule count=21       -> Reject or require authorized quota increase.
tenantId != principal      -> Reject authorization.
stored rule violates policy -> Quarantine/needs review when worker reads.
~~~

This is a **test plan**, not instructions to run a CPU-starvation payload. For `^(a+)+$`, simply verify policy/engine contracts and use small fixture inputs to illustrate semantics; never stress a backtracking engine on production logs.

### Practice questions

1. Write a schema validator for the request that rejects unknown fields if the business contract permits only `source`, `flags`, and `enabled`.
2. Design `tenantRuleQuota` and specify update logic when concurrent requests attempt to create the 21st rule.
3. Prove the regex pattern limit measures UTF-8 bytes, not just JavaScript `length`.
4. Explain why `Promise.race` with a timer is insufficient to stop backtracking on the Node main thread.
5. Choose an engine and describe its unsupported features; specify how errors are reported to users.
6. Design the `INDETERMINATE` status and how the application alerts when a rule cannot be evaluated.
7. Write at least 5 tests for pattern bounds, 5 tests for input/work budgets, and 3 tests for tenant authorization.
8. Design a migration strategy for legacy rules and a policy for handling incompatible rules.
9. Select useful metrics that neither leak regex source nor create high cardinality.
10. Specify when the entire feature could be replaced with literal/structured search.

### Evaluation criteria

A satisfactory solution identifies **which sources are data and which become regex grammar**, enforces limits **before compilation**, separates budgets for **pattern/input/total work**, enforces an **approved engine and syntax**, handles **permissions and tenant scoping**, and tests **saved rules and worker execution**. Adding only `if (pattern.length > 256)` is **insufficient**.

## 48. Self-check questions

1. What is the purpose of a regex length limit?
2. Why does a 256-character cap not automatically prevent all ReDoS?
3. How do pattern length and match input length differ?
4. Why can a very short regex like `^(a+)+$` be dangerous in a backtracking engine?
5. What types of resources can a long pattern consume even before matching?
6. How do UTF-8 bytes, UTF-16 code units, and Unicode code points differ?
7. Which unit does JavaScript `length` measure? Which unit does `Buffer.byteLength` measure?
8. For patterns containing emojis, why can 100 "visible" characters exceed a 256-byte limit?
9. Why should length be checked after JSON/URL decoding?
10. How can double decoding after validation alter regex grammar?
11. Why should an overlong pattern be rejected rather than truncated?
12. Is pattern source data or code-like grammar when passed into `new RegExp`?
13. When a product only needs `contains`, why is `includes` usually better than `RegExp`?
14. What does Python's `re.escape` help with, and what does it NOT help with?
15. Do flags need limits? Why can `g`/`y` make tests stateful?
16. Can a regex safety linter replace an appropriate engine and execution budgets?
17. In what major ways does an RE2-style engine differ from a backtracking engine?
18. Why should you not fall back from RE2 to `RegExp` upon encountering unsupported syntax?
19. Does `Promise.race` stop a hanging synchronous `RegExp.test` on the same thread?
20. Does Java's `Future.get(timeout)` guarantee stopping every regex computation?
21. When handling over-budget inputs in a security rule, why should it not be treated as `NO_MATCH`?
22. Why do pattern count and compile frequency require separate limits?
23. What memory issues can `matchAll` or `toArray()` cause?
24. Why does `maxResults` not automatically cap the cost of finding the first match?
25. If a pattern is valid yet the user lacks permission to read documents, what is the risk?
26. Can a database regex query be expensive even if its regex grammar is accepted?
27. Why does SQL/NoSQL parameterization not automatically verify regex complexity?
28. Why must saved rules in a database be revalidated when a worker runs?
29. Which fields belong in a persisted regex rule schema?
30. How can a compiled regex cache be abused when entries are unbounded?
31. Which metrics help detect ReDoS/resource abuse without logging raw patterns?
32. What do `max-1/max/max+1` boundary unit tests prove, and what do they leave unproven?
33. Is it necessary to benchmark catastrophic patterns on production to know whether ReDoS can happen?
34. Why should termination tests use isolated workers/tasks and real deadlines?
35. How might timeout handling differ between public search and security enforcement?
36. When upgrading a regex engine version, how should compatibility and legacy data be checked?
37. Can a 20-byte rule running across one million messages still incur high cost?
38. Are pattern thresholds of 128/256/1024 universal security standards for every product?
39. When a pattern exceeds limits, what must the API do before compiling and saving?
40. What layers are needed in a security design more complete than `pattern.length <= N`?

## Conclusion

A **regex length limit** is an important measure for reducing parse/compile cost, memory usage, and the surface area where users control regex grammar. Yet **pattern length does not equal matching complexity**: an expression of just a few characters can trigger ReDoS in a backtracking engine, and a valid pattern can still create heavy load when executed across large data volumes or high request rates. A solid design begins by **disallowing regex when only literal/structured search is needed**. When regex is genuinely required, **reject overlong patterns before compilation**, explicitly define UTF-8 byte/code-unit metrics, check data after decoding, restrict flags and syntax, choose an engine with suitable cost characteristics, and establish separate budgets for input size, rule count, execution count, CPU deadlines, memory, concurrency, and result count. Never silently truncate, never fall back to a riskier engine, never rely on cosmetic same-thread timeouts, and never treat a stored rule as trusted when re-read by workers. Combine authorization, tenant isolation, boundary/integration testing, and monitoring to keep regex **an authorized, resource-bounded, controllable capability** rather than an unrestricted interpreter for untrusted data.
