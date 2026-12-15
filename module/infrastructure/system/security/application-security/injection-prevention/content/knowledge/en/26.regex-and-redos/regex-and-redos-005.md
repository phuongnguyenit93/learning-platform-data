# ReDoS: From regex backtracking to denial of service and context-aware defense

## 1. What is ReDoS?

**ReDoS (Regular Expression Denial of Service)** occurs when evaluating a **regular expression (regex)** consumes excessive CPU, time, or resources on an adverse input or pattern. In certain regex engines, the very same expression can return quickly on typical data yet take dramatically longer when an input **nearly matches but fails at the end**.

For example, an application uses regex to validate names, email formats, product codes, URLs, log contents, or user-configured rules. If a single request can keep the regex matcher busy for an extremely long time, the worker becomes tied up. Multiple such requests can bloat queues, trigger cascading timeouts, and degrade availability across the entire system.

A famous illustrative pattern:

```regex
^(a+)+$
```

This pattern has **nested quantifiers**: an `a+` group repeated by an outer `+`. In certain backtracking engines, a string of many `a`s followed by a different character at the end can force the engine to test vast numbers of group partitions before concluding no match. **Size-safe illustrative example**:

```text
Pattern: ^(a+)+$
Input:   aaaaaaaa!
Result:  no match
```

Do not run very long inputs against this pattern inside production processes or benchmark tools lacking true preemption. The lesson does not require building a large payload; the key point is that **the regex engine's search structure can cause processing time to grow non-linearly**.

A simpler pattern, appropriate when the requirement is merely "one or more `a` characters":

```regex
^a+$
```

It avoids nested quantifier structures and has clearer semantics.

This lesson belongs to the **Regex and ReDoS** chapter in module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. The module examines injection when untrusted data is interpreted as commands, queries, or executable syntax in SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection, with defenses including parameterization, output encoding, testing, and context-specific controls. **ReDoS is not necessarily code injection or regex injection**: even when the regex source is hardcoded, **an untrusted data string** can still exploit the engine's resource-intensive matching behavior. The primary impact is **availability**.

### Learning objectives

After this lesson, learners can:

1. Explain ReDoS, **regex engine** types, **backtracking**, and why matching time can scale poorly with input.
2. Distinguish cases where an attacker controls the **input**, controls the **pattern**, or both.
3. Recognize warning signs such as **nested quantifiers**, **overlapping alternatives**, ambiguous branches, and improper anchors/end conditions.
4. Understand why **length limits** are necessary yet insufficient when a regex inherently has poor complexity.
5. Distinguish optimizing patterns, switching to simpler parsers/validators, **linear-time regex engines**, timeouts, and isolation.
6. Configure, design, and test with JavaScript/Node.js, Python, Java, and RE2-style engines without hanging test environments.
7. Establish resource budgets, concurrency limits, monitoring, and risk controls when letting users create regexes.
8. Understand relationships among ReDoS, validation bypasses, input normalization, logging, and other processing steps.

## 2. Is a regular expression data or syntax?

Regex is a language describing string-matching patterns. An ID-checking example:

```regex
^[A-Za-z0-9_-]{1,64}$
```

An engine parses the pattern into an internal representation and matches it against input strings. Patterns can contain literals, character classes, groups, quantifiers, and advanced features such as lookarounds/backreferences depending on the engine.

In web applications, regex commonly appears in:

- Form validation: usernames, emails, order codes, phone numbers.
- API request validation or JSON Schema pattern constraints.
- HTTP routing and gateway rewrite rules.
- Search/filter/rule engines or alert configurations.
- Log parsers, SIEM rules, and monitoring dashboards.
- Email/body filtering, content moderation, anti-spam.
- Sanitizers, text extraction, or HTML processing.
- ETL/import pipelines with data from webhooks, CSV, DBs, or queues.
- IDEs/plugins and automation workflows where users author patterns.

A **syntactically valid** regex can still consume excessive time or memory. Therefore **"compiles cleanly" is not proof of safety**.

### 2.1. Three control models

| Model | What does the attacker control? | Where to defend |
| --- | --- | --- |
| **Fixed pattern, untrusted input** | Text being matched | Audit pattern, bound input, engine, and budget |
| **Untrusted pattern, trusted/limited input** | Regex source | Syntax/capability allowlist, compile budget, isolation |
| **Untrusted pattern and input** | Both grammar and data | Restricted engine design, quotas, dedicated parser |
| **Stored pattern/input** | Data saved and reused later | Validate at execution point, ownership, lifecycle |

With fixed patterns, ReDoS is an **algorithmic performance bug at the validation sink**. With user-supplied patterns, there is also **regex injection**: data used as regex syntax. The two issues overlap yet are not synonymous.

## 3. What is backtracking?

Some regex engines match by trying a possible choice; when a branch leads nowhere, they **backtrack** and try another choice.

Example pattern:

```regex
^a+b$
```

and input:

```text
aaab
```

The engine can scan `a+`, see `b`, and succeed. If the input is `aaaa!`, it must verify non-matching, yet simple structures usually do not create an explosion of partition combinations.

Difficulty arises when **the same input region can be consumed in multiple equivalent ways**.

Example:

```regex
^(a+)+$
```

The sequence `aaaa` can be split into:
- One group `aaaa`.
- Two groups `a` and `aaa`.
- Two groups `aa` and `aa`.
- Three groups `a`, `a`, `aa`.
- And many other partitions.

If the input ends with a character causing the match to fail, a backtracking engine may explore many group partitions before concluding no match. As character count grows, **the number of options can grow exponentially** in vulnerable engines/execution paths.

### 3.1. Succeeding and failing matches can differ starkly

```text
Pattern: ^(a+)+$

Input A: aaaaaaaa
Input B: aaaaaaaa!
```

Input A can match early; Input B forces the engine to examine numerous group partitions before still failing. This is why benchmarking only **valid data** often misses ReDoS.

### 3.2. Catastrophic backtracking

**Catastrophic backtracking** occurs when the number of trial steps surges rapidly with input length, usually tied to ambiguous regex choices. For `^(a+)+$` on backtracking engines lacking optimizations for this case, the search paths can grow nearly exponentially in the count of `a`s preceding an invalid ending character.

**Engine note:** not every runtime executes patterns identically. Some apply optimizations, auto-detect special cases, or use different algorithms. Never claim a given pattern always runs in `O(2^n)` across every engine and version.

## 4. Complexity: linear, polynomial, and exponential

Regex complexity cannot be inferred from pattern length alone. Depending on grammar and engine, matching can be near-linear or grow non-linearly.

| Characteristic | Illustrative example | Risk |
| --- | --- | --- |
| Simple literal/character class | `^[A-Za-z0-9_-]{1,64}$` | Usually easy to bound and optimize |
| Ambiguous nested repetition | `^(a+)+$` | Can trigger exponential backtracking |
| Alternation with overlapping prefixes | `^(a\|aa)+$` | Multiple branches can consume the same prefix |
| Too many start-position retries | Unanchored search on large input | Can multiply match attempts |
| Complex lookaround | Repeated overlapping conditions | Cost depends on engine/pattern |
| Backreference | Matching based on prior group content | Can require algorithms hard to optimize |
| User-supplied regex | Long or complex source | Compile cost, match cost, and feature abuse |
| Repeated matching per record | Costly pattern × record count | Amplifies total cost |

In the table, `\|` is used to display the `|` character inside the regex without breaking Markdown table formatting; the actual pattern is `^(a|aa)+$`. This is an example of **ambiguous alternation**, not a recommended pattern.

### 4.1. Big-O must be tied to an engine model

For a **fixed** regex pattern and an implementation supporting pure finite-automata regular expressions, matching can have linear complexity in input length under defined conditions.

For **backtracking regexes** supporting backreferences, lookarounds, and extended features, one cannot claim every pattern matches linearly. Some engines optimize common patterns very well, yet worst-case guarantees can differ.

When stating a bound such as `O(n)`, `O(n²)`, or `O(2^n)`, specify:
- The exact pattern.
- The algorithm/engine/version.
- The input class analyzed.
- Whether complexity is measured in input length alone or also pattern length.
- Whether the operation is compile, search, match, or replace.

Never generalize asymptotic complexity from a single input benchmark.

## 5. Pattern signs prone to ReDoS

### 5.1. Nested quantifiers

```regex
^(a+)+$
```

This is the classic indicator. An inner repeated group enclosed inside an outer repetition can create many ways to partition text.

**Not every nested quantifier is vulnerable.** Evaluate semantics, overlap, blocking delimiters, and engine optimizations—yet it is a strong signal for review.

### 5.2. Alternation with overlapping branches

```regex
^(a|aa)+$
```

Both branches start with `a`. On matching prefixes ending in failure, a backtracking engine can test numerous partitions into one- or two-character `a` chunks.

If the language simply accepts strings of `a`s, using:

```regex
^a+$
```

expresses the business requirement more clearly.

### 5.3. Unbounded wildcards

A pattern containing multiple `.*`, `.+`, or repeated wildcard groups can cause the engine to try many boundaries when a later condition fails.

For instance, a sanitizer attempting to locate a marker across text segments with broad wildcards; on large inputs, cost can grow due to numerous backtrack points.

Do not attempt to fix this by "adding lazy `?` as `.*?`" and assuming the problem is gone. **Lazy quantifiers only change the order of trials; they do not eliminate backtracking or guarantee linear time.**

### 5.4. Unanchored patterns applied repeatedly

Using `search` instead of `fullmatch` lets the engine try the pattern at multiple starting positions in the input. Combined with a backtracking pattern, a long payload can incur high cost.

If business logic validates an **entire ID**, use `fullmatch` or appropriate anchors rather than `search` checking for any substring match.

### 5.5. Backreferences and advanced features

Backreferences let one part of a regex reference previously matched content. This is powerful yet complicates worst-case analysis; restricted/linear-time engines typically exclude several of these features.

If a feature is merely validating an ID, simple email, or token, needing backreferences, complex lookbehinds, or nested groups is a sign to **revisit the business requirement**.

## 6. Why "capping input at 64 characters" may not suffice

Input limits are valuable: they cap data size and reduce practical blast radius. Yet for a pattern whose steps grow exponentially, even a few dozen characters can be prohibitively expensive in a specific runtime.

Contrast:
- Simple pattern: 64 characters verified in a single linear pass.
- Pattern with vast grouping choices: 64 characters can generate an enormous search space.

**Do not drop length limits** just because the pattern was fixed: long inputs still consume memory, parsing time, network bandwidth, logs, and downstream checks.

A complete policy must combine:
1. Fixing or replacing patterns with poor worst-case complexity.
2. Limiting input per business requirements.
3. Limiting pattern counts, match attempts, and record counts.
4. Enforcing CPU/wall-time budgets or worker isolation where needed.
5. Limiting concurrency and rate per principal/tenant.
6. Measuring and monitoring real latency.

### 6.1. Do not silently truncate strings

```javascript
// AVOID if truncation alters identifier meaning.
const checked = userId.slice(0, 64);
```

Two distinct identifiers can collide when truncated. If an ID is at most 64 characters, **reject inputs longer than 64** rather than silently altering data.

### 6.2. Byte limits vs. character limits

With Unicode, a string can have different counts of UTF-8 bytes, code units, and grapheme clusters. An API can cap:
- **Request bytes** to protect transport/parsing.
- **Code points or code units** matching how the regex engine processes strings.
- **Business characters** if required for UX.
- **Total evaluations** to protect CPU.

Do not write `length <= 1000` assuming all runtimes measure the same unit. Define and test thresholds per the exact parser/engine used.

## 7. Where does risk arise in the pipeline?

```mermaid
flowchart TD
    A["Client / webhook / logs / DB / queue"] --> B["API parser + body limit"]
    B --> C{"Who determines regex source?"}
    C -->|"Developer"| D["Audit fixed pattern"]
    C -->|"User or tenant"| E["Pattern policy / restricted grammar"]
    D --> F["Input schema + length limit"]
    E --> F
    F --> G["Bounded match engine or isolated worker"]
    G --> H{"Within budget?"}
    H -->|"No"| I["Reject / timeout / metric"]
    H -->|"Yes"| J["Validation result"]
    J --> K["Authorization + business action"]
    L["Rate/concurrency/resource limits"] --> G
```

Ask explicitly:
- Does regex run **before authentication** or after authentication?
- Does input come directly from users or from stored data?
- How many times is the same pattern executed **per request**?
- How many regexes run per record/field?
- Are patterns compiled once or recompiled per request?
- Does the engine run on the event loop, a request thread, a batch worker, or in the database?
- Does an HTTP-layer timeout actually stop the running regex?

If a request times out at the gateway while the backend keeps matching, service availability can still degrade.

## 8. ReDoS vs. regex injection: do not confuse them

**Regex injection** is when data controls regex pattern structure. For example, an application builds a regex by directly concatenating a user's search string:

```javascript
// AVOID: queryText becomes regex source.
const pattern = new RegExp(queryText, "i");
const found = pattern.test(documentText);
```

Users can introduce characters interpreted by the regex parser as groups, repetitions, alternations, or anchors. When intending to search **literal text**, using dynamic `RegExp` instead of string search exposes a more powerful expression language than required.

**ReDoS** is the performance impact that can arise from an ambiguous regex. It can happen even when:

```javascript
// Fixed regex source, untrusted input.
const pattern = /^(a+)+$/;
const ok = pattern.test(untrustedInput);
```

In summary:
- **Regex injection** concerns control over *pattern source*.
- **ReDoS** concerns *regex evaluation cost*.
- Regex injection can lead to ReDoS if the user-supplied pattern is resource-intensive.
- A vulnerable fixed pattern can still suffer ReDoS from input alone.

### 8.1. When searching literals, avoid dynamic regex

```javascript
function containsLiteral(haystack, needle) {
  if (typeof haystack !== "string" ||
      typeof needle !== "string") {
    throw new TypeError("Text required");
  }

  if (haystack.length > 20_000 || needle.length > 100) {
    throw new RangeError("Input outside policy");
  }

  return haystack.includes(needle);
}
```

`String.prototype.includes` searches for a literal string without interpreting `needle` as regex source. When the goal is simply "does it contain this keyword?", this usually offers **less functionality and easier reviewability**.

Sometimes regex is needed to match variants. In those cases, restrict syntax or use a predefined pattern selector.

## 9. Preferred solution: replace regex with explicit validation

Many regexes become convoluted because they try to encode **an entire business rule** inside a pattern-matching language.

For example, a ticket code contract:
- Starts with `T-`.
- Followed by 1–12 ASCII digits.
- No whitespace.
- No other characters.

You can write a simple regex:

```regex
^T-[0-9]{1,12}$
```

Or a small manual validator:

```javascript
function isTicketId(value) {
  if (typeof value !== "string") return false;
  if (value.length < 3 || value.length > 14) return false;
  if (!value.startsWith("T-")) return false;

  for (let i = 2; i < value.length; i++) {
    const code = value.charCodeAt(i);
    if (code < 48 || code > 57) return false;
  }
  return true;
}
```

This code runs in steps proportional to input length and has **no regex backtracking**. For narrow business contracts, it is easier to analyze than a multi-group/multi-alternation regex.

### 9.1. Prefer specialized parsers over giant regexes

- **Email:** use standards-compliant parsing/validation libraries and **email verification flows** when needed; an "RFC-complete" regex can be both complex and semantically flawed.
- **URL:** use a URL parser plus scheme/host/path allowlists; a single regex cannot cover all URL rules.
- **Phone numbers:** use regional/country parsers with explicit schemas and normalization.
- **JSON/XML:** use proper format parsers rather than writing regexes to extract structures.
- **Paths and filenames:** use path parsers and authorization, not regex alone.
- **HTML:** use appropriate DOM parsers/sanitizers rather than filtering markup with generic regexes.

This does not mean regex is always dangerous. The problem is **forcing regex to act as a parser and broad business policy engine**.

## 10. Refactoring a regex with ambiguous backtracking

Starting from the example:

```regex
^(a+)+$
```

Restate the requirement: "String consists solely of one or more `a`s." Suitable expression:

```regex
^a+$
```

Refactoring principles:

1. **Remove redundant nested repetitions** when semantics do not require them.
2. **Make branches disjoint** where possible; avoid alternatives consuming the same prefix in multiple ways.
3. **Use explicit character classes** instead of overly broad wildcards.
4. **Bound repetitions** per business contract, remembering that huge bounds can still be costly.
5. **Anchor the entire string** for whole-string validators; do not use `search` when `fullmatch` is required.
6. **Drop unnecessary lookarounds/backreferences** and consider dedicated parsers.
7. **Test near-match failing values**, not only the happy path.
8. **Verify refactoring preserves the exact accepted language** before deploying.

### 10.1. Possessive quantifiers and atomic groups

Some backtracking engines support **possessive quantifiers** or **atomic grouping** to prevent the engine from revisiting certain choices. These can be helpful **in supporting engines**, yet:
- Syntax and capabilities differ among Java, Python, and JavaScript.
- They can change the set of accepted strings.
- They do not automatically solve every complex regex.
- Syntax, semantics, and performance must be tested per engine version.
- When the task only needs simple characters, **simplifying the pattern** is usually easier to verify.

Do not copy `++` or `(?>...)` into every runtime assuming universal support or identical effectiveness.

### 10.2. Lazy quantifiers are not a "safe mode switch"

```regex
.*?
```

The `?` makes the repetition *lazy* in supporting engines, meaning it tries matching fewer characters first. It **imposes no step limit**, does not block all backtracking, and does not replace structural review.

## 11. Choosing a regex engine with appropriate complexity guarantees

Some engines are built around finite automata and provide **linear-time matching guarantees in input length for fixed patterns within supported syntax**, or clearer worst-case bounds than backtracking engines.

Commonly cited examples:
- **RE2** (C++, respective bindings): avoids exponential backtracking within its supported feature set.
- **RE2/J** (Java): Java engine aiming for linear-time regex, not equivalent to every `java.util.regex` feature.
- **Go `regexp`**: uses an RE2-style implementation targeting linear match time within engine model limits.
- **Rust `regex` crate**: restricted feature set supporting bounded/linear-time searching with default settings and fixed patterns.

### 11.1. Trade-offs

| Criterion | Feature-rich backtracking engine | Linear-time / automata-style engine |
| --- | --- | --- |
| Backreferences/lookaround | May be supported | Typically restricted or unsupported |
| Expressive power | Broad | Intentionally narrow |
| Worst-case backtracking | Can grow sharply non-linearly | Avoids traditional catastrophic backtracking |
| User-supplied patterns | Require careful audit | Still require syntax/size/compile resource limits |
| Porting regexes | Can often reuse existing syntax | May require rewriting patterns |
| Availability | Needs timeouts/quotas/tests | Still requires overall resource budgets |

**Do not equate linear-time matching with infinite resources.** A long pattern can still consume compile time/memory; huge text still takes scan time; invoking matches millions of times still causes DoS. Budgets are required for **pattern length, input length, compilation, and evaluation counts**.

### 11.2. There is no universal "switch engine" flag

JavaScript `RegExp`, Python `re`, and Java `Pattern` do not automatically turn into RE2 by adding a flag. Achieving RE2-model guarantees requires **using the actual library/engine**, handling differences, and testing feature compatibility.

Never let users enter a regex with backreferences and silently rewrite it into something else. If an engine lacks support, **reject explicitly** rather than quietly changing semantics.

## 12. JavaScript/Node.js: synchronous regex can block the event loop

In Node.js, `RegExp.prototype.test` typically runs **synchronously**. If a match takes too long, it can monopolize the event loop, causing:
- Other requests go unprocessed.
- Timers and callbacks fail to fire on time.
- Health checks get delayed.
- p95/p99 response latencies spike.
- Proxies see timeouts while the backend remains CPU-bound.

Risky code example:

```javascript
// AVOID: expensive pattern on request input.
const vulnerable = /^(a+)+$/;
function accepts(value) {
  return vulnerable.test(value);
}
```

**Do not use `Promise.race` with `setTimeout` and claim a synchronous regex has a timeout.** A regex running on the main event loop can prevent the timer callback **from ever getting a turn to run** until the match finishes.

### 12.1. Use simple patterns and input schemas for IDs

```javascript
function parseSafeId(input) {
  if (
    typeof input !== "string" ||
    input.length === 0 ||
    input.length > 64
  ) {
    throw new TypeError("Invalid identifier");
  }

  // A single character class with bounded length.
  if (!/^[A-Za-z0-9_-]{1,64}$/.test(input)) {
    throw new TypeError("Invalid identifier");
  }

  return input;
}
```

This is an example of **strict business validation**, not a universal input sanitizer. Unicode characters, emails, and personal names should not share the same regex merely because its performance is easy to prove.

### 12.2. Isolating in a Worker Thread when risky regex must run

If a product must support user/tenant-configured regexes in Node.js, one defense layer is **running matching in a dedicated Worker Thread**, bounding input/pattern sizes, enforcing a deadline on the coordinator thread, and **terminating the worker** if budget is exceeded.

**Illustrative file `regex-worker.mjs`:**

```javascript
import { parentPort, workerData } from "node:worker_threads";

try {
  const { patternSource, value } = workerData;

  // Worker has no access to app secrets or service objects.
  // Compilation can still consume resources: needs budget/isolation.
  const expression = new RegExp(patternSource, "u");
  const result = expression.test(value);

  parentPort.postMessage({ ok: true, result });
} catch {
  parentPort.postMessage({
    ok: false,
    error: "Regex cannot be evaluated",
  });
}
```

**Illustrative file `bounded-regex.mjs`:**

```javascript
import { Worker } from "node:worker_threads";

export function testRegexWithBudget(
  patternSource,
  value,
  deadlineMs = 100
) {
  if (
    typeof patternSource !== "string" ||
    typeof value !== "string" ||
    patternSource.length === 0 ||
    patternSource.length > 256 ||
    value.length > 4096
  ) {
    return Promise.reject(new Error("Input exceeds policy"));
  }

  return new Promise((resolve, reject) => {
    const worker = new Worker(
      new URL("./regex-worker.mjs", import.meta.url),
      { workerData: { patternSource, value } }
    );

    let settled = false;

    const finish = (error, result) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      if (error) reject(error);
      else resolve(result);
    };

    const timer = setTimeout(() => {
      finish(new Error("Regex deadline exceeded"));
      void worker.terminate();
    }, deadlineMs);

    worker.once("message", (message) => {
      if (!message.ok) {
        finish(new Error(message.error));
      } else {
        finish(null, message.result);
      }
    });

    worker.once("error", (error) => finish(error));
    worker.once("exit", (code) => {
      if (!settled) {
        finish(new Error("Worker ended with code " + code));
      }
    });
  });
}
```

**Example limitations:**

- This illustrates **deadlines and isolation**, not a complete security sandbox for attacker-controlled regexes.
- Worker Threads share the same process and several resources; never pass privileged objects/secrets to the worker.
- `worker.terminate()` stops the worker, yet startup, teardown, and error-handling overhead must be tested in real environments.
- An attacker sending many requests could spawn too many workers. **Require a worker pool/concurrency cap, request rate limits, CPU/RAM budgets, and a job queue**.
- The 100 ms deadline is illustrative; real settings depend on latency SLOs and server capacity.
- Very long patterns or many jobs can still cause compile/memory DoS. Quota both **compilation and matching**.
- Whenever possible, **do not accept free-form regexes** or use an appropriately bounded engine.
- Worker threads are not equivalent to process/VM sandboxes for code execution; do not use them for isolating secrets.
- For testing, create the worker/file on Node versions supporting `new URL(..., import.meta.url)` and matching module settings.

A production solution can use a process/container job runner with CPU limits and externally managed deadlines to further shrink the blast radius.

## 13. Python: `re` has no universal timeout for every `match`

Python's `re` provides common APIs such as `fullmatch`, `search`, and `findall`. On backtracking-prone patterns, a synchronous match can take substantial time.

Simple validator example:

```python
import re

SAFE_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")

def parse_id(value: object) -> str:
    if type(value) is not str or not (1 <= len(value) <= 64):
        raise ValueError("Invalid ID")
    if SAFE_ID.fullmatch(value) is None:
        raise ValueError("Invalid ID")
    return value
```

`fullmatch` requires the entire string to conform; the pattern lacks ambiguous nested groups and bounds size. Do not repeat matches millions of times over a collection without a total budget.

### 13.1. Do not use fake thread timeouts to "kill" regex

A pattern like:

```python
# PSEUDOCODE: NOT to be treated as reliable regex cancellation.
future = executor.submit(regex.fullmatch, user_text)
future.result(timeout=0.05)
```

can stop the calling thread from waiting, yet **does not guarantee the worker thread running regex stopped**. If the thread keeps consuming CPU, service availability remains at risk. Similarly, HTTP request timeouts do not automatically halt background processing.

When risky patterns must be evaluated, use **true terminable process isolation** or an engine/library supporting tested timeouts paired with quotas.

### 13.2. Third-party `regex` library with timeout

Some libraries outside the Python standard library, such as the `regex` package, support a timeout on matching operations. Illustrative example:

```python
import regex

def match_with_timeout(pattern: str, value: str) -> bool:
    if type(pattern) is not str or len(pattern) > 256:
        raise ValueError("Pattern outside policy")
    if type(value) is not str or len(value) > 4096:
        raise ValueError("Value outside policy")

    try:
        return regex.fullmatch(
            pattern,
            value,
            timeout=0.05,  # Seconds, per the regex package API.
        ) is not None
    except TimeoutError as exc:
        raise ValueError("Regex budget exceeded") from exc
```

**This is not a claim that the `regex` package isolates all resources by itself.** Verify the exact package/version, compile vs. match timeout coverage, CPU/memory/quotas, and concurrency. Do not rely on timeout alone to let user regexes touch other system objects.

### 13.3. If input is identifier data, drop dynamic regex

```python
def is_ticket_code(value: object) -> bool:
    if type(value) is not str:
        return False
    if not (3 <= len(value) <= 14):
        return False
    if not value.startswith("T-"):
        return False
    return value[2:].isascii() and value[2:].isdigit()
```

This example validates against a small schema, avoiding complex or user-modifiable patterns. When only ASCII digits are intended, check explicitly because `str.isdigit()` can accept non-ASCII Unicode digits.

## 14. Java: `java.util.regex.Pattern` and runtime management

Java `Pattern`/`Matcher` supports rich regex features and can backtrack. With an ambiguous pattern and adverse input, a request thread can occupy CPU for a long time, especially when the web thread pool is bounded.

Safe identifier example under a narrow contract:

```java
import java.util.regex.Pattern;

public final class TicketIds {
    private TicketIds() {}

    private static final Pattern ID =
        Pattern.compile("[A-Za-z0-9_-]{1,64}");

    public static boolean isValid(String value) {
        return value != null
            && value.length() >= 1
            && value.length() <= 64
            && ID.matcher(value).matches();
    }
}
```

**Note:** `matches()` applies the pattern to the entire input, whereas `find()` locates a partial match. Use semantics appropriate to the requirement.

### 14.1. Thread interruption is not a reliable default regex timeout

`Future.get(timeout, ...)` can time out while `Matcher.matches()` continues executing; cancelling the task or interrupting the thread **does not guarantee** every regex implementation halts immediately on demand.

When strict time control is required, prefer:
- Avoiding ReDoS-prone patterns.
- Using a bounded engine like **RE2/J** if features fit.
- Isolating in a process with real budgets/kill capability where needed.
- Limiting input/pattern/concurrency and monitoring CPU.

### 14.2. Choosing RE2/J when patterns need no complex features

`RE2/J` is a Java library replacing a subset of regex functionality with a model better suited to worst-case matching. Syntax/API do not match `java.util.regex` 1:1; inventory existing patterns, test compatibility, and reject unsupported features.

Do not merely swap imports and assume identical semantics. Features such as backreferences may be absent and certain Unicode/capture behaviors can differ.

## 15. Go `regexp` and Rust `regex`: linear does not mean quota-free

Go `regexp` implements an RE2-oriented regex subset to avoid traditional catastrophic backtracking. However, if an API lets users supply patterns:
- Patterns must be compiled, which carries cost.
- Very long inputs still need scanning.
- Repeated matches/replaces in a single request still consume CPU.
- Memory and job counts must be bounded.
- Supported and unsupported features must be checked.

Go example with a fixed pattern:

```go
package validation

import "regexp"

var idPattern = regexp.MustCompile("^[A-Za-z0-9_-]{1,64}$")

func ValidID(s string) bool {
    if len(s) == 0 || len(s) > 64 {
        return false
    }
    return idPattern.MatchString(s)
}
```

In Go, `len(s)` measures UTF-8 string bytes. For an ASCII ID per the schema above, that works well. For Unicode text, byte length and visible characters are not equivalent.

Rust's `regex` crate is similarly designed to avoid exponential backtracking for its supported regex subset. Yet pattern/input/compile/call-volume limits remain necessary, especially when users configure patterns.

**Never say "with RE2, DoS is impossible"**: even a linear scan can exhaust resources if invoked too many times or fed unbounded data.

## 16. Regex for URL/email/HTML: many cases belong to parsers

Several ReDoS patterns come from validators copied from blogs or legacy libraries, notably regexes trying to describe "complete" emails/URLs with many groups and alternations.

Problems:
- Regex cannot accurately model all canonicalization/normalization rules.
- Large patterns are hard to review for worst-case behavior.
- Adding new features easily introduces ambiguity.
- Input can be decoded/normalized **after validation**, creating discrepancies.
- Validators check syntax only, not permissions or destinations.

**URL example:**

```javascript
function parseApprovedDocsUrl(raw) {
  if (typeof raw !== "string" || raw.length > 2048) {
    throw new TypeError("Invalid URL");
  }

  let url;
  try {
    url = new URL(raw);
  } catch {
    throw new TypeError("Invalid URL");
  }

  if (
    url.protocol !== "https:" ||
    url.origin !== "https://docs.example.com" ||
    url.username !== "" ||
    url.password !== ""
  ) {
    throw new TypeError("Destination denied");
  }

  return url.href;
}
```

A URL parser + origin allowlist addresses **URL semantics** without needing a giant regex. Still, a valid URL does not prove the user is authorized to view the resource or that the backend may fetch it; those sinks require separate authorization/SSRF policies.

**HTML example:** if the goal is processing user-supplied HTML, do not write a regex "stripping script tags" and trust it to stop XSS. Use an appropriate HTML parser/sanitizer or render content as text. ReDoS is just one of many reasons an arbitrary regex is not an HTML sanitizer.

## 17. Testing ReDoS without hanging CI or developer machines

A common mistake is running a suspect pattern immediately against very long inputs inside **the test runner process itself** and waiting to see how long it takes. If the regex executes synchronously without cancellation, the test can hang CI or degrade shared workers.

Safe strategy:
1. Evaluate patterns via static analysis and manual review.
2. Use very short inputs, scaling gradually within clear budgets.
3. Run inside an **isolated process/worker** with real deadlines and quotas.
4. Collect timings, yet **never benchmark long inputs on production**.
5. Cap inputs, patterns, and test counts.
6. Verify semantics on both valid and invalid inputs.
7. Review patterns found in framework configs, JSON Schemas, or third-party packages.
8. Re-run regression tests after every regex engine/library change.

### 17.1. "Near miss" input sequence

For example, testing `^(a+)+$` on:
- `aaaa` (matching input).
- `aaaa!` (near match, fails).
- `aaaaaa!` (slightly longer near miss).
- `aaaaaaaa!` (a few more characters).

**No need to scale up to huge inputs** to teach or observe the concept. If complexity analysis is needed, use a dedicated harness with strict caps rather than letting test case lengths grow unbounded.

### 17.2. Bounded elapsed-time measurement

Illustrative Node.js example using the **fixed regex**, not a dangerous pattern:

```javascript
import { performance } from "node:perf_hooks";

const pattern = /^[A-Za-z0-9_-]{1,64}$/u;
const samples = ["req-42", "abc_123", "a".repeat(64), "x!"];

for (const sample of samples) {
  const start = performance.now();
  const result = pattern.test(sample);
  const elapsedMs = performance.now() - start;

  console.log({
    length: sample.length,
    result,
    elapsedMs,
  });
}
```

This is merely a **smoke/performance observation** on small inputs. It does not prove worst-case linear time. Tiny measurements are easily skewed by warm-up/JIT/garbage collection.

### 17.3. Do not write flaky timeout-based unit tests

A unit test asserting "must run under 1ms on every CI runner" can flake when machines are busy or JIT shifts. Better:
- Test allowed pattern shapes/grammars.
- Use engines with corresponding guarantees.
- Test budgets using explicitly designed workers/processes.
- Run performance benchmarks with justified thresholds on stable environments.
- Separate stress tests from daily unit tests.

**The goal is stable availability, not a context-free benchmark number.**

## 18. Node.js unit test: ensuring IDs reject out-of-schema strings

```javascript
import test from "node:test";
import assert from "node:assert/strict";

function parseSafeId(input) {
  if (
    typeof input !== "string" ||
    input.length === 0 ||
    input.length > 64 ||
    !/^[A-Za-z0-9_-]{1,64}$/.test(input)
  ) {
    throw new TypeError("Invalid identifier");
  }
  return input;
}

test("accepts IDs in schema", () => {
  assert.equal(parseSafeId("req_42"), "req_42");
  assert.equal(parseSafeId("A-01"), "A-01");
});

test("rejects invalid input without complex regex", () => {
  for (const value of [
    "",
    "a".repeat(65),
    "with space",
    "emoji🙂",
    "a\nb",
    null,
    123,
  ]) {
    assert.throws(() => parseSafeId(value), TypeError);
  }
});
```

This test validates the data contract. It is not a unit test proving arbitrary regexes are safe from ReDoS.

## 19. Python unit test: fullmatch and domain semantics

```python
import pytest

@pytest.mark.parametrize("value", [
    "ABC-123",
    "a_b",
    "9",
])
def test_valid_ids(value):
    assert parse_id(value) == value

@pytest.mark.parametrize("value", [
    "",
    "a" * 65,
    "has space",
    "a\nb",
    "a.b",
    None,
    42,
])
def test_invalid_ids(value):
    with pytest.raises(ValueError):
        parse_id(value)
```

This suite runs against `parse_id` from Section 13. If the application needs Unicode names or emails, use separate schemas instead of stretching an ID regex into an unreviewable pattern.

### 19.1. Negative tests for user-supplied patterns

If the product offers custom regexes:
- Send a pattern exceeding the length limit → reject before compile.
- Send an unsupported construct → reject.
- Send an input exceeding byte/code-point limits → reject.
- Send match attempts exceeding budget → reject.
- Pass a **small near-miss** pattern through a worker to exercise the deadline code path.
- Cap concurrent jobs and verify the backend does not exhaust the entire pool.
- Verify timeouts do not leave orphan threads/processes or tasks still burning CPU.
- Use only harmless test data, never production systems.

Do not equate `Future.result(timeout)` or HTTP gateway timeouts with **true execution cancellation**.

## 20. Monitoring: ReDoS is a spreading availability issue

A CPU-intensive regex task can cause:
- Thread pool saturation.
- Rising Node.js event loop delay.
- Rapid spikes in p95/p99 request latency.
- Queued requests and timeouts.
- Worker retries creating extra load.
- Rising CPU utilization alongside falling throughput.
- Autoscaling spinning up more instances without fixing the faulty pattern.
- Stalled CSV/log import batch jobs.
- Cascading timeouts across upstream/downstream services.

Useful metrics:

| Metric | How to read it | Notes |
| --- | --- | --- |
| Regex evaluation duration | Time per match/compile | Tag with pattern ID; avoid logging sensitive raw patterns |
| Match attempts per request | Regex invocations per request | Can amplify cost |
| Input length/shape buckets | Size distribution and rejection rate | Do not log raw PII |
| Event loop delay | Whether Node.js is blocked | Has multiple other causes too |
| Worker CPU/CPU throttling | Matching or other tasks consuming CPU | Do not conclude ReDoS from high CPU alone |
| Queue depth | Backlogged work | Examine retries/concurrency |
| Timeout/reject counts | Budgets triggered | Can stem from misconfiguration or real inputs |
| p95/p99 latency | User experience impact | Break down by endpoint and tenant |
| Rate per principal/IP | Repetition of adverse requests | Avoid false positives on legitimate batches |
| Error rate | Availability impact | Monitor downstream too |

### 20.1. Do not log full risky inputs

If the application detects a potentially ReDoS-inducing string, avoid writing the huge raw input to logs. Doing so can cause **log amplification**, data leakage, and transfer overhead.

Instead, log:
- Server-managed correlation ID.
- Endpoint/operation.
- Pattern ID or version hash from an allowlist.
- Input length bucket.
- Match/timeout duration.
- Tenant/principal ID per policy.
- Violated budget.
- Rejection outcome.

Never log credentials, session tokens, or private contents solely to debug a regex.

## 21. Quotas and isolation: not just timeouts

A system with custom rules may need multiple layers:

1. **Authentication:** who may register/publish patterns.
2. **Authorization:** which patterns apply to which data.
3. **Syntax policy:** allowed constructs.
4. **Pattern size:** characters/code points in the pattern.
5. **Compile limits:** CPU/memory and compilation frequency.
6. **Input limits:** bytes/code units, record counts.
7. **Match budget:** deadlines and attempt caps.
8. **Worker isolation:** thread/process/container per risk level.
9. **Concurrency:** worker pool size and queue length.
10. **Rate limits:** per tenant/user.
11. **Caching:** compile trusted patterns by version rather than recompiling per input.
12. **Observability:** metrics, rejection reasons, alerts.
13. **Rollback:** ability to disable problematic rules or patterns.
14. **Upgrade tests:** when upgrading regex engines, frameworks, or parsers.

### 21.1. Timeouts may not protect the caller as expected

If a regex runs synchronously **on the same thread** as the timer, the timer cannot interrupt a busy match loop.

If a regex runs in a thread pool and the caller times out while the thread keeps running, only **caller wait time** is bounded without freeing the worker. True cancellation or a **bounded engine** is required.

If a regex runs in a separate process, an external deadline can terminate the job, provided workers/processes are cleaned up properly and spawning does not overwhelm resources at high request rates.

### 21.2. Rate limits do not fix patterns either

Rate limiting reduces the volume of adverse requests, yet **a single request** can still cause severe slowdown. When a pattern exhibits catastrophic backtracking, **fix the pattern or switch engines** rather than merely tuning rate limits.

## 22. Stored ReDoS: data persisted in DBs, logs, and workflows

A webhook string can be saved as a ticket description. The next day, a worker runs regex to tag tickets and send notifications. ReDoS can strike **during worker processing**, not when the request originally arrived.

```text
Webhook / user text
  -> SQL parameterized INSERT
  -> Database
  -> Background classifier
  -> Regex match across entire description
  -> Worker becomes CPU-bound
```

Prepared statements protect the SQL sink, yet **do not make inputs safe for the regex sink**.

Similar paths:
- Analyst-entered SIEM patterns applied to millions of log lines.
- CSV importers running regex cleanup rules on free text.
- Search services applying custom regexes over database results.
- Content moderation scanning full posts.
- Email gateways scanning attachment metadata.
- Data export workers running regex per report row.

**Second-order availability risk** requires validating at the regex execution point and bounding total match invocations.

### 22.1. A fast regex × one million records can still be expensive

Even if each per-record match is linear, total cost equals **evaluations multiplied by data volume**. Therefore bound:
- Number of scanned records.
- Number of regexes per record.
- Number of user-created patterns.
- Total job CPU/timeout.
- Cross-tenant concurrency.
- Dataset size and pagination.

Never assume "no catastrophic backtracking" implies **the job cannot suffer DoS**.

## 23. Regex in validation and authorization

Another security bug occurs when an application confuses a regex match with **access permission**.

For example:
- A request has a product code matching `^[A-Z0-9-]+$`.
- The backend uses that code to query and return product data.
- Without owner/tenant checks, a user can still read someone else's product.

That is **BOLA/IDOR**, not ReDoS. A regex can run fast and accurately yet still fail to enforce authorization.

Similarly, a pattern used to classify logs or detect behaviors must not autonomously decide account lockouts, data exports, or payout approvals if pattern authors can edit that rule arbitrarily.

**Regex input validation and business authorization are two separate boundaries.**

## 24. Relationships between ReDoS and other injection types

| Context | What can regex do? | Proper sink defense |
| --- | --- | --- |
| SQL input validation | Check format before querying | Prepared statements for SQL, not regex alone |
| NoSQL JSON filter | Check fields/values | Typed query builders, block operator injection |
| OS command | Check filenames/options | Avoid shells, option allowlists |
| LDAP/XPath | Validate filter data | Escaping/binding per dedicated parser |
| Template/HTML | Search/replace text | Never use regex as a general sanitizer |
| URL/redirect | Check string | URL parser, origin/scheme policy |
| Log processing | Extract fields or classify | Structured logging and bounded matchers |
| CSV export | Clean text | CSV writer + spreadsheet formula policy |
| Prompt injection | Spot certain markers | Do not replace tool permissions and trust boundaries with regex |
| Authentication/authorization | Check IDs/formats | Separate subject/action/resource policy |

An "input-sanitizing" regex does not simultaneously solve SQL injection, HTML injection, shell injection, and ReDoS. **Each sink has its own language**, and regex complexity can introduce a new risk while trying to block an old one.

## 25. Methodology for auditing regex in a codebase

When reviewing for ReDoS, build **an inventory of match points** rather than merely grepping for `)+`.

### 25.1. What to record

- Literal patterns and places creating `RegExp`/`Pattern`.
- Inputs from requests, logs, DBs, or external data.
- Whether `test`, `match`, `search`, `replace`, `split`, or `findall` is called.
- Whole-string match vs. finding all matches.
- Compiled once vs. per request.
- Whether regexes come through configs/plugins/custom rules.
- Actual engine and version.
- Max input/pattern length and attempt caps.
- Whether real timeout/isolation exists.
- Code paths running before authentication.
- Places where workers/queues reuse the same input.

### 25.2. Signs to prioritize in review

1. Long regexes with many nested groups and repetitions.
2. Repetitions or alternatives consuming the same character set.
3. Wildcards adjacent to multiple optional groups.
4. Backreferences/conditional branches/complex lookarounds.
5. User/admin-configured patterns.
6. Regexes running on email bodies, log lines, or large documents.
7. Regexes invoked per record inside a large loop.
8. Regexes in unmaintained libraries/validators.
9. Route middleware running before authentication.
10. Regexes re-invoked after a normalization step alters input meaning.

These are **review heuristics**, not a detector guaranteeing absolute safety or vulnerability. Static analysis and fuzzing help, yet understanding semantics and the engine remains essential.

## 26. ReDoS test matrix

| Scenario | What to prove | Expectation |
| --- | --- | --- |
| Short valid ID | Functionality | Accepted quickly and accurately |
| ID off by one char | Failure path | Rejected quickly |
| Input longer than schema | Boundary | Rejected before matching |
| Array/object/null input | Type validation | Rejected |
| Legacy nested-quantifier pattern | Regression review | Refactored/removed from production |
| Short near-miss | Backtracking hotspot | No abnormal cost spike |
| Literal search with regex chars | Regex injection | Not treated as syntax |
| Overlong user pattern | Compile boundary | Rejected |
| Pattern with unsupported syntax | Engine feature policy | Explicitly rejected |
| User pattern with backreference | Feature allowlist | Rejected if disallowed by engine/DSL |
| Many rules per record | Total CPU budget | Match count bounded |
| One rule across many records | Job budget | Records/time bounded |
| Regex worker exceeds deadline | Isolation | Worker actually stopped and cleaned up |
| Many requests spawning workers | Concurrency | Pool/queue bounded, no saturation |
| Regex in Node event loop | Availability | Do not run untrusted expensive patterns directly |
| Python thread waiting on timeout | Cancellation | Do not assume worker was killed |
| Java Future timeout | Cancellation | Do not assume matcher was halted reliably |
| Switching to RE2/J | Compatibility | Patterns supported, semantics tested |
| Unicode input | Normalization/length | Consistent bounds and policy |
| Input from DB/queue | Stored ReDoS | Apply same budgets when consuming |
| Regex used in logs | Data exposure | Do not log long/secret raw inputs |
| Validation passes, wrong tenant | Authorization | Service still denies |
| Engine/library upgrade | Regression | Re-run tests and benchmarks |
| CPU/latency spike | Operations | Alerts and rule disable mechanism |
| HTTP timeout while backend busy | Resource cleanup | Real limits/cancellation enforced |

## 27. Real-world scenario: custom log search rules

A monitoring platform lets users save regexes to search events in logs. Whenever the dashboard opens, workers apply the patterns across tens of thousands of log lines.

Initial design:

```javascript
// AVOID: pattern and log count have no policy.
const regex = new RegExp(request.query.pattern);
const matches = allLogLines.filter((line) => regex.test(line));
```

Problems:
1. Users dictate pattern source.
2. No limit on compile complexity or unsupported constructs.
3. Each request can scan all logs.
4. Text lines have unbounded length.
5. Synchronous regex can block the Node event loop.
6. No per-tenant CPU budget.
7. Logs can contain private information requiring access control.
8. Every dashboard refresh can repeat expensive work.
9. Regex errors can throw route exceptions and trigger verbose logging.
10. No kill switch for saved rules.

### 27.1. Proposed design

**Step 1 — identify needs:** most searches are literal substring, field equality, or bounded prefix searches. Choose typed APIs for those cases:

```json
{
  "field": "message",
  "operator": "contains_literal",
  "value": "payment accepted"
}
```

**Step 2 — restrict when regex is truly needed:** only authorized users may author regexes; use an engine with a suitable worst-case model (such as RE2) and reject unsupported constructs.

**Step 3 — bound data:** disallow unpaginated full-log scans; query within finite time windows, capping records and bytes.

**Step 4 — budgets and isolation:** compile/match in workers with concurrency caps; enforce real timeouts/cancellation rather than fake event-loop timeouts.

**Step 5 — authorization:** filter logs by tenant/role **before** passing to the matcher, never letting regex decide which records users may see.

**Step 6 — output:** return result counts and authorized fields; do not log long raw regexes/inputs or secrets. When rendering log text in HTML, still apply output encoding and safe DOM APIs.

**Step 7 — audit and rollback:** store owner, version, pattern ID, cost, and timeout counts; allow immediate rule disabling when metrics degrade.

### 27.2. Better-suited architecture diagram

```mermaid
flowchart TD
    A["User searches logs"] --> B["Authentication / tenant authorization"]
    B --> C["Typed query / operator allowlist"]
    C --> D{"Literal or regex?"}
    D -->|"Literal"| E["Bounded substring search"]
    D -->|"Authorized regex"| F["RE2-like engine / pattern policy"]
    E --> G["Scoped data + row/byte limits"]
    F --> G
    G --> H["Bounded matcher job"]
    H --> I{"Exceeded budget?"}
    I -->|"Yes"| J["Reject, metric, disable rule if needed"]
    I -->|"No"| K["Authorized results"]
    K --> L["Safe HTML/JSON serialization"]
```

### 27.3. Design questions

- When searching for a literal keyword, why is unrestricted regex source excessive privilege?
- If RE2 prevents catastrophic backtracking, why are job limits still needed?
- If a route hits an HTTP timeout, does the regex running in a worker stop automatically?
- If a pattern belongs to Tenant A, should it ever run against Tenant B's logs?
- Is a valid pattern running across one million records still a DoS risk?
- Which metrics help detect an abnormally expensive rule?
- If a user modifies a saved rule, how do you ensure the worker executes the reviewed version?
- When rendering matches in HTML, why is output encoding still required?

## 28. Common misconceptions

**"Valid regex means fast regex."** Incorrect. Regex syntax validity says nothing about worst-case cost.

**"Only user-written regexes suffer from ReDoS."** Incorrect. A fixed backtracking-prone regex can still be exploited via input.

**"A 1,000-character limit is enough."** Insufficient for a pattern with poor complexity; moreover, length units vary.

**"Adding `^` and `$` fixes it."** Anchors can reduce tested starting offsets and aid semantics, yet do not fix inner nested ambiguity.

**"Switching greedy to lazy is safe."** Lazy quantifiers can still backtrack.

**"A thread timeout means the regex stopped."** Not necessarily. Verify real cancellation/isolation mechanisms.

**"An HTTP timeout means CPU is freed."** Not necessarily. The backend or worker may still be running.

**"RE2 cannot be DoS'd."** Even linear matching has cost, especially with large inputs, many patterns, and high request volume.

**"Regex validation replaces SQL parameterization."** Wrong sink. Regex does not prevent query injection if data is still concatenated into SQL syntax.

**"An HTML-filtering regex prevents both XSS and ReDoS."** A hand-rolled regex generally fails to replace an HTML sanitizer and can add availability risks.

**"High CPU definitely means ReDoS."** High CPU has many causes; pattern-ID metrics, match duration, input rates, and callsites are needed to conclude.

## 29. Code review checklist: ReDoS

When code runs regex on low-trust data:

1. **Regex pattern source:** code literal, dependency, config, or user?
2. **Input source:** HTTP, webhooks, emails, logs, DB, queues, or files?
3. **Engine/version:** JavaScript, Python `re`, Java `Pattern`, RE2/J, Go/Rust, or another engine?
4. **Are there nested repetitions or overlapping alternatives?**
5. **Are there lookarounds/backreferences or ambiguous wildcards?**
6. **Can regex be replaced with a simpler validator or domain-appropriate parser?**
7. **Is `search` used instead of `fullmatch` when full-string validation is required?**
8. **Is input bounded in bytes/length using the exact right unit?**
9. **Is pattern source bounded in length/syntax/compile budget?**
10. **How many times does a single request invoke regex?**
11. **Does regex run inside a loop over many records?**
12. **Does timeout genuinely interrupt the match/worker rather than just waiting?**
13. **Can synchronous regex block the event loop or web request threads?**
14. **Are worker/process isolation and concurrency quotas in place where needed?**
15. **Are rate limits per principal/tenant and job scheduling configured?**
16. **Are there static reviews and negative tests with small near-misses?**
17. **Is there a separate stress harness with hard deadlines that does not hang CI?**
18. **Are semantics tested after refactoring and after engine changes?**
19. **Are there metrics by pattern ID, latency, timeouts, and queue depth?**
20. **Is there a mechanism to disable/roll back problematic rules?**
21. **Is data from databases/queues treated as untrusted at the match sink?**
22. **Is validation output mistakenly treated as authorization?**
23. **Is regex misused as an SQL/HTML/shell/XPath sanitizer instead of parsers/encoding?**
24. **Do inputs/patterns/logs contain secrets or private data?**
25. **Do runtime/framework upgrades trigger regression tests?**

**A good code review conclusion never just says "this regex doesn't have `(.*)+`".** It must clarify **the pattern, data, engine, semantics, worst-case budget, and how the system recovers if matching consumes excessive resources**.

## 30. Self-assessment questions

1. How does ReDoS differ from regex injection?
2. Why can a fixed regex source still suffer from ReDoS?
3. What structural trait in `^(a+)+$` lets a backtracking engine test many options?
4. Why can a near-match failing at the end cost more time than a successful match?
5. Why can't a single Big-O complexity be assigned to a pattern across every engine?
6. Under what operational conditions can a non-catastrophic regex still cause DoS?
7. Why is `String.includes` better than `new RegExp(userInput)` for literal search?
8. Why does `fullmatch` differ from `search` in whole-string validators?
9. Does `?` in a lazy quantifier make every regex safe?
10. Can `Promise.race` interrupt a synchronous regex blocking the event loop?
11. In Java/Python, does waiting on a Future with a timeout guarantee the worker stopped?
12. What features do linear-time regex engines typically trade off?
13. Why does RE2 still require pattern/input/compile/CPU quotas?
14. In what environment should near-miss input tests be executed?
15. If a user has permission to create log-search regexes, do they gain permission to read all logs?
16. Why can data already stored in a database still trigger stored ReDoS?
17. In CSV/log processing systems, why does total regex invocation count matter?
18. Why do Unicode byte length and JavaScript string length not always match?
19. Is a URL accepted by a regex guaranteed to be an allowed HTTPS origin?
20. Which two metrics help distinguish ReDoS from general latency errors?
21. When refactoring a pattern, what must be tested besides performance?
22. Without a bounded regex engine or isolation, should a product support custom regex sources?

## 31. Summary

**ReDoS** is an availability risk where **regular expression evaluation** consumes excessive time, CPU, or resources. The classic cause in backtracking engines is **too many equivalent matching paths**, especially with nested quantifiers or overlapping alternatives. An input string far smaller than the API's body limit can still trigger a huge gap between the fast path and the failure path in certain engines.

The preferred defense is **choosing business-appropriate validators/parsers, eliminating ambiguous regexes, bounding data, and avoiding unnecessary dynamic regexes**. When user/tenant-supplied patterns must be supported, select an **engine with a suitable worst-case model** or restricted grammar, enforce compile/match budgets, cap concurrency, and use **isolation with real termination capability**. HTTP request timeouts or Future timeouts **do not themselves prove** matching stopped.

Protect the runtime as well: monitor CPU/event-loop delay/queue depth/p95-p99, test near-miss inputs in deadline-enforced harnesses, manage regex engine versions, and maintain a kill switch for faulty rules. And **never confuse regex validation with authorization or output encoding at downstream sinks**.

The most important review question: **"If an external actor controls text or patterns to make regex run abnormally long, can the system prove bounded cost and halt that work before impacting other requests or tenants?"**
