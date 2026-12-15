# ReDoS testing: bounded and reproducible testing for Regular Expression Denial of Service

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what **Regular Expression Denial of Service (ReDoS)** is and why a syntactically valid regular expression can still stall application CPU or increase latency.
2. Distinguish **regex backtracking**, **input-size complexity**, **Regex Injection** (client-controlled pattern syntax), and **ReDoS** (unbounded matching cost).
3. Identify risky patterns such as **nested quantifiers, overlapping alternatives, ambiguous repetitions, repeated optional groups, backreferences, and broad matching over long inputs**.
4. Build a **test oracle**: verifying match correctness, input bounds, consumed time/work, allowed limits, and system-wide impact.
5. Design a **small, bounded, isolated benchmark** to observe growth across increasing input sizes without generating disruptive traffic.
6. Understand why **HTTP request timeouts or same-thread `Promise.race`** are insufficient to halt a synchronous `RegExp.test` blocking the event loop.
7. Implement **unit, property-based, integration, load-safety, and regression tests** for Node.js, Python, Java, and engines with different matching semantics.
8. Know when to prefer a **linear-time engine**, parser/finite-state logic, prefix/length guards, whitelist grammars, bounded searches, or changes to business requirements.
9. Test **performance and correctness after modifying regexes**: avoiding regressions in Unicode handling, anchors, case folding, lookarounds, capture groups, or validator semantics.
10. Set up CI, runtime observability, alerts, and runbooks to catch regressions without ever sending hanging inputs to production.

## 1. What is ReDoS?

**Regular Expression Denial of Service (ReDoS)** is a condition in which a user can cause a program to spend **disproportionate resources** evaluating a regular expression, typically because the regex engine explores numerous match possibilities and backtracks (*backtracking*) on certain inputs.

Example of an application validating a string with a regex before processing:

```javascript
function looksLikeIdentifier(value) {
  return /^(a+)+$/.test(value); // Illustrative risky pattern.
}
```

This pattern is easy to misjudge: each `a+` segment can match variable lengths while the outer group also repeats, causing a backtracking engine to retry many partitioning combinations when nearly matching before ultimately **failing**. On backtracking engines, total work can grow rapidly with input length.

**ReDoS testing** is not simply sending a strange string to an API. It is a structured process to determine:

- Which regexes can receive untrusted data?
- Which algorithm does the regex engine use, and what features/configurations are active?
- Which inputs are permitted under the business contract?
- How does matching cost scale as input grows?
- Does the execution path enforce memory, time, concurrency, and size limits?
- If an expensive request arrives, are other requests affected?
- Does the fix preserve exact business semantics?

**Key takeaway:** a regex can process normal strings instantaneously and pass many unit tests, while a class of **near-miss** inputs causes abnormal CPU consumption.

## 2. How does ReDoS relate to Injection Prevention?

In the Application Security — Injection Prevention module, two closely related vulnerabilities are **not identical**:

**Regex injection:** the application lets external data influence the **pattern source or flags**. For example, concatenating `req.query.pattern` into a regex; special metacharacters can alter matching semantics.

**ReDoS:** even when a pattern is hardcoded by developers, external input can still trigger prohibitively expensive matching behavior.

```mermaid
flowchart TD
    A["Untrusted input or saved data"] --> B{"Influences regex source?"}
    B -- "Yes" --> C["Regex injection / uncontrolled pattern grammar"]
    B -- "No" --> D["Approved fixed pattern"]
    C --> E["Regex engine + matching"]
    D --> E
    E --> F{"Cost within budget?"}
    F -- "No" --> G["ReDoS / resource-exhaustion risk"]
    F -- "Yes" --> H["Match result and downstream handling"]
```

Distinguish between **safety of pattern structure** and **safety of match behavior on input**. Escaping user strings for inclusion as a regex literal partially addresses regex injection, yet **does not make an arbitrary fixed pattern linear-time**.

A server can also hit ReDoS via regexes inside **parsing libraries, form validators, routers, Markdown renderers, template sanitizers, log processors, or file importers**, even when the team did not author the patterns directly.

## 3. Regex engines: not all engines behave alike

Some regex engines use **backtracking** to support features like backreferences, lookarounds, and advanced matching constructs. With an ambiguous pattern, there can be many ways to split an input across repetitions, multiplying evaluation attempts.

Engines based on **finite automata/RE2-style matching** are designed to bound complexity relative to input length for supported constructs, typically rejecting features such as backreferences and certain lookarounds.

| Environment/Engine | Characteristics to Keep in Mind When Testing |
| --- | --- |
| **JavaScript `RegExp`** | Behavior/performance depends on engine and runtime; do not assume all patterns match in linear time |
| **Python `re`** | Backtracking can produce ReDoS on ambiguous patterns |
| **Java `Pattern`** | Can suffer heavy backtracking; standard request timeouts do not guarantee matching stops |
| **PCRE/PCRE2** | Rich feature set and limit options; verify exact deployed library/configuration |
| **Go `regexp`** | Built on an RE2-style design guaranteeing linear-time search relative to input for supported patterns, though resources still depend on pattern/input size and policy |
| **RE2 or compatible bindings** | Designed to avoid catastrophic backtracking for supported syntax; trades off features and Unicode semantics |

**Never conclude from the word "regex" that all engines share identical vulnerabilities.** The same pattern may be accepted by one engine, rejected by another, or behave differently across flags and versions.

**Linear-time matching does not prevent every DoS.** Huge inputs, numerous distinct patterns, unbounded outputs, continuous pattern compilation, or high request volumes can still exhaust CPU/RAM.

## 4. Why can "near-miss" inputs be dangerous?

Consider a pattern such as:

```regex
^(a+)+$
```

Strings composed purely of `a` may succeed immediately. Appending a single **disallowed** trailing character can force a backtracking engine to test numerous repetition partitions before concluding there is no match.

```text
Successful match:
  aaaaaa

Failing near-miss:
  aaaaaaX
```

For **bounded** testing, use only short inputs inside an isolated dev/test environment. **Do not keep increasing length until the process hangs**; an unbounded growth test strategy can itself cause DoS in CI or on developer workstations.

The issue stems from **pattern ambiguity shape**; payloads need not contain SQL injection syntax, HTML markup, or shell metacharacters.

## 5. Exponential, polynomial, and linear growth

As input length `n` increases, matching cost can scale in several ways:

- **Near-linear:** roughly `O(n)` work for suitable algorithms and grammars.
- **Polynomial:** `O(n²)`, `O(n³)`, or similar — unacceptable when input grows large enough.
- **Exponential:** `O(2^n)` or similar exponential scaling, exploding rapidly even for relatively short inputs.

Some patterns exhibit **superlinear behavior** without being "catastrophic exponential" in every case. Either can become an **availability** risk if input size or request rate is attacker-controlled.

**Do not measure a single latency figure and assign a Big-O label.** Real benchmarks are affected by JIT warmup, GC, caching, scheduling, input distribution, thermal throttling, engine-specific optimizations, and external DB/network work.

When writing a report, separate:

1. **Pattern/engine analysis:** is there an ambiguous structure causing backtracking?
2. **Bounded experiment:** how does timing/work grow across permitted sizes?
3. **Production reachability:** can inputs reach that size, at what frequency, and how are resources shared?
4. **Mitigation:** fix the pattern, cap inputs, isolate execution, or switch engines.

## 6. Nested quantifiers: patterns to review

Illustrative pattern:

```regex
^(a+)+$
```

It has two nested repetition layers over **characters that can belong to the same run**, making the partitioning non-unique.

Non-destructive exploration:

```text
A: "aaaa"
B: "aaaaX"
C: "aaaaaa"
D: "aaaaaaX"

Compare:
  match result
  elapsed time under limit
  regex engine/version
  CPU utilization in the test process
```

A fix matching the exact business requirement (only `a` allowed) could be:

```regex
^a+$
```

Simply deleting outer parentheses is not always valid: in real expressions, grouping may carry semantic meaning. **After modifying a pattern, test the semantics** across all accepted/rejected inputs, Unicode cases, and anchors.

**Review rule:** look for overlapping repetitions in subpatterns that can **match the same character in multiple ways**, especially ahead of a trailing condition that fails the match.

## 7. Overlapping alternation: another source of ambiguity

A pattern like:

```regex
^(a|aa)+$
```

allows a long repeated run of `a` to be split into `a` or `aa` branches in multiple ways, causing failing matches to explore many branch combinations on backtracking engines.

Similar patterns appear in business regexes:

```text
(group1|group2)+
where group1/group2 match overlapping prefixes
```

When matching a simple input set, replace this with a less ambiguous matcher, or use a **small state machine/parser** if the grammar is genuinely complex.

**Not every alternation is dangerous.** `(cat|dog)` has clearly disjoint branches and executes efficiently. What matters is **overlap, repetition, anchors, engine semantics, and near-miss behavior**, not merely counting `|` characters.

## 8. Optional groups and quantifiers in real-world regexes

A pattern may still carry risk even without an obvious `(a+)+` shape:

- Multiple repeated or adjacent optional fragments.
- Neighboring `.*` segments capable of consuming overlapping substrings.
- Repetitions over alternations sharing a common prefix.
- Backreferences creating dependencies on previously matched text.
- Anchors or lookarounds causing the engine to retry many start positions.
- Patterns attempting to parse deeply nested structures unsuited to regex.
- Repeated substring searches on long inputs across many positions.

Some patterns are well optimized by a given engine while others are not. **Static heuristics are signals for review**, not absolute proof of ReDoS.

**Do not declare a bug solely because "the regex looks complex".** Test against the real engine, representative sample data, and bounded near-miss inputs.

## 9. Input fields that commonly trigger issues

ReDoS frequently appears in:

- Username, email, URL, or slug validation.
- Header/query/path validation in API gateways.
- User-Agent, Referer, log line, or trace parsing.
- Markdown, HTML, BBCode, or rich-text rendering.
- Template matching, route extraction, and rewrite rules.
- Search/filter text and regex-powered admin reports.
- File imports, filenames, and MIME/format validation.
- Tenant custom rules, spam filters, and configurable regexes.
- Webhooks, queue messages, and scheduled ETL jobs.
- Password policy validation under high request volume.
- GraphQL/REST arguments validated in middleware.
- External data stored long-term in a DB and reprocessed by background jobs.

Watch out for **second-order ReDoS**: strings stored the previous day that trigger CPU-heavy matching only when a worker builds a report the next day. Therefore, coverage cannot stop at the HTTP ingestion endpoint.

## 10. Factors that amplify impact

Severity does not depend on the pattern alone:

| Factor | Impact |
| --- | --- |
| **Input length** | Larger lengths can drive high cost |
| **Maximum request body/field size** | Without limits, attackers can increase `n` |
| **Request rate/concurrency** | Concurrent matches can saturate worker pools |
| **Event-loop blocking** | Synchronous JS regexes can stall all requests on the same event loop |
| **Shared process/tenant isolation** | One tenant can degrade service for another |
| **Regex engine/version** | Algorithms and optimizations differ |
| **Pattern features** | Backreferences/lookarounds/ambiguous repetitions |
| **Match mode** | `test`/`match`/`replace`/global matching generate different workloads |
| **Repeated evaluation** | One request may invoke regexes repeatedly across many fields |
| **Pattern compilation** | Dynamic regexes incur compile/cache/memory costs |
| **Result size** | Global replacements/captures can produce large outputs |
| **Timeout/cancellation design** | Deadlines may fail to interrupt synchronous matching |
| **Backpressure and quotas** | Determine isolation and recovery capability |

An expression becomes critical when **untrusted input allows a request to consume resources disproportionate to the caller's privileges**.

## 11. Triaging risk levels during audits

One way to categorize findings during review:

| Tier | Description | Example Remediation Path |
| --- | --- | --- |
| **High risk** | Unbounded untrusted input reaches ambiguous backtracking regex on public request paths | Prioritize fixing pattern/engine, add hard input caps |
| **Medium risk** | Superlinear regex behavior on fields with relatively low caps | Analyze budget, add regression tests/caps |
| **Conditionally low risk** | Simple fixed pattern, bounded input, matching within resource budget | Maintain tests and monitoring |
| **Insufficient data** | Complex regex inside a dependency, unclear engine/version | Inventory dependencies, isolated benchmark/patch review |
| **Distinct condition** | Admin/tenant input used as regex source | Protect against regex injection and separately govern ReDoS |

Do not assign an **arbitrary CVSS score** from pattern syntax alone. Assess reachability, permissions, quotas, business impact, and runtime mechanics.

## 12. Defining a ReDoS test oracle

A high-quality test suite needs multiple criteria beyond `assert(regex.test(value))`:

1. **Correctness oracle:** valid strings are accepted, invalid strings are rejected.
2. **Syntax-control oracle:** users cannot control patterns or options outside an allowlist.
3. **Input-budget oracle:** inputs exceeding length/byte limits are rejected **before** matching.
4. **Performance oracle:** boundary inputs complete within latency/CPU budgets in a defined environment.
5. **Termination oracle:** when thresholds are exceeded, child processes/workers are genuinely terminated without hanging leftovers.
6. **Isolation oracle:** a CPU-heavy job does not violate SLOs or tenant isolation beyond permitted bounds.
7. **Observability oracle:** telemetry events are safe and exclude raw sensitive input.
8. **Regression oracle:** changing patterns/engines does not break required validation semantics.

**Never test ReDoS directly by trying to hang production.** Test workloads must have bounded sizes/lengths and run inside a sandbox/runner capable of enforcing deadlines and terminating stuck workers/processes.

## 13. Testing inputs before regex: character counts, bytes, and Unicode

A hard cap must run **before any risky regex**, using a low-cost check.

Example:

```javascript
function requireBoundedText(value) {
  if (typeof value !== "string") {
    throw new TypeError("Expected string");
  }
  if (value.length > 128) {
    throw new RangeError("Too many UTF-16 code units");
  }
  if (Buffer.byteLength(value, "utf8") > 512) {
    throw new RangeError("Too many UTF-8 bytes");
  }
  return value;
}
```

**This is only a Node.js illustration** and limits must match the business schema rather than arbitrarily copying `128`/`512`.

Three distinct measurements:

- JavaScript `str.length` counts **UTF-16 code units**.
- `[...str].length` counts code points via the string iterator, not grapheme clusters.
- `Buffer.byteLength(str, "utf8")` counts UTF-8 encoded bytes.
- A single visible character can comprise multiple code points (combining marks, emoji sequences), so **user-perceived characters** differ from all three metrics above.

If the application applies Unicode normalization (NFC/NFKC) or decodes data, define the **exact order**: parse → normalize per contract → check size on the representation passed to the regex → match. Never let a post-validation decode/normalization step **expand the input** right before matching.

**A length cap reduces risk; it does not prove a regex is linear-time.** An exponential pattern can still be prohibitively slow within relatively short bounds; fix ambiguous patterns/engines as well.

## 14. Avoid complex regexes when the grammar can be expressed simply

A validator for profile slugs containing ASCII letters, digits, hyphens, and underscores can use a simple regex:

```javascript
const USER_SLUG = /^[A-Za-z0-9_-]{1,64}$/;

function parseUserSlug(value) {
  if (typeof value !== "string" || value.length > 64) {
    throw new TypeError("Invalid slug");
  }
  if (!USER_SLUG.test(value)) {
    throw new TypeError("Invalid slug");
  }
  return value;
}
```

Strengths:

- Fixed pattern with anchors and a **single quantifier** having an explicit upper bound.
- Input type and length checked before matching.
- No nested ambiguous quantifiers.
- No arbitrary user regex source.
- Boundary cases can be unit-tested independently.

However, `USER_SLUG` assumes ASCII and is an **illustrative grammar**; if business rules allow Unicode usernames, design a different allowlist/normalization rule. Never change user data grammar to "ASCII only" merely to make performance tests pass.

Inputs like email, URL, HTML, JSON, or nested expressions have complex grammars. A **dedicated parser + schema validation** is typically far easier to verify than a "mega regex".

## 15. Why ordinary timeouts are insufficient in Node.js

`RegExp.test` in JavaScript typically executes **synchronously on the current thread**. If it keeps the event loop busy:

```javascript
// NOT a mechanism to stop a regex running on the same event loop.
await Promise.race([
  Promise.resolve().then(() => riskyRegex.test(input)),
  new Promise((_, reject) =>
    setTimeout(() => reject(new Error("Timed out")), 100)
  ),
]);
```

Once the callback actually starts computing `riskyRegex.test(input)`, the JavaScript main thread is occupied, preventing the timer from firing until after matching finishes.

Similarly:

- An HTTP reverse-proxy timeout may return an error to the client, **while the worker keeps running**.
- `AbortController` does not inherently interrupt a synchronous `RegExp.test` call.
- Rate limiting reduces request counts, yet a single request can still stall the event loop.
- `setImmediate`/`setTimeout` only defer start time; they cannot preempt regex execution.

**Runtime design with isolation:** when patterns cannot be guaranteed safe, run matching inside a **worker thread or subprocess** that the parent can **terminate** on deadline expiration, paired with OS/resource budgets. Still, isolation carries overhead and does not replace fixing vulnerable regexes.

## 16. Node.js: worker threads to isolate bounded tests

A test harness can use **worker threads**. These code snippets illustrate **test-project scaffolding**: the worker never accepts arbitrary executable code or regexes from users, using only a **test-owned fixed pattern**.

```javascript
// regex-probe.worker.mjs — test fixture code.
import { parentPort, workerData } from "node:worker_threads";
import { performance } from "node:perf_hooks";

const PATTERN = /^(a+)+$/; // Risky pattern under local test.
const started = performance.now();
const matched = PATTERN.test(workerData.input);

parentPort.postMessage({
  matched,
  elapsedMs: performance.now() - started,
});
```

Parent:

```javascript
// regex-probe.mjs — test harness, not for public endpoints.
import { Worker } from "node:worker_threads";

function probeInWorker(input, timeoutMs = 500) {
  if (typeof input !== "string" || input.length > 24) {
    return Promise.reject(new TypeError("Probe input outside cap"));
  }

  const worker = new Worker(
    new URL("./regex-probe.worker.mjs", import.meta.url),
    { workerData: { input } }
  );

  return new Promise((resolve, reject) => {
    let settled = false;

    function finish(error, result) {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      void worker.terminate().catch(() => {});
      if (error) reject(error);
      else resolve(result);
    }

    const timer = setTimeout(() => {
      finish(new Error("REGEX_TEST_TIMEOUT"));
    }, timeoutMs);

    worker.once("message", result => finish(null, result));
    worker.once("error", error => finish(error));
    worker.once("exit", code => {
      finish(new Error("WORKER_EXIT_" + code));
    });
  });
}

export { probeInWorker };
```

Goals of this structure:

- The parent event loop **does not execute backtracking regexes**.
- The pattern is a constant inside the test worker file.
- Input has a hard cap of `24` to prevent unbounded benchmarks.
- The parent enforces an illustrative `500 ms` deadline and calls `worker.terminate()`.
- Unexpected worker errors or exits are never silently treated as successful matches.
- Outputs contain only `matched` and `elapsedMs`, never raw sensitive input.

**Test harness caveat:** the timer is best-effort on the event loop and does not replace an OS-level watchdog. Worker startup, CPU saturation, and CI host variance can affect deadlines; always keep an **outer CI job timeout**. Running this too often or with excessive parallelism can also create worker overhead.

In production, prioritize **eliminating vulnerable regexes**; do not offload every user validation to separate workers just to retain a bad pattern.

## 17. Node.js: a bounded test to observe trends

Using `probeInWorker` from section 16, try a few **very small** sizes:

```javascript
import test from "node:test";
import assert from "node:assert/strict";
import { probeInWorker } from "./regex-probe.mjs";

test("bounded near-miss probe", async () => {
  const sizes = [4, 6, 8, 10, 12];
  const samples = [];

  for (const n of sizes) {
    // Small N and hard cap enforced in harness.
    const input = "a".repeat(n) + "X";
    const result = await probeInWorker(input, 500);

    assert.equal(result.matched, false);
    assert.ok(Number.isFinite(result.elapsedMs));
    samples.push({ n, elapsedMs: result.elapsedMs });
  }

  assert.equal(samples.length, sizes.length);
  // Observe trends; DO NOT assert rigid growth factors
  // from tiny micro-timings on noisy CI hosts.
});
```

This is a **diagnostic test**, not quantitative proof for Big-O classification. For small `n`, startup/JIT overhead can dominate matching time; combine code analysis and static analyzers to back conclusions.

A higher-value regression test for a **fixed pattern** will:

1. Verify semantic equivalence across valid and near-miss datasets.
2. Verify input-boundary rejection.
3. Ensure zero timeouts at **maximum supported length** within a calibrated budget on a stable test environment.
4. Never raise `n` unboundedly just to force the old pattern to hang.

## 18. Python `re`: no standard parameter timeout for matches

Typical example:

```python
import re

PATTERN = re.compile(r"^(a+)+$")

def validate(input_text: str) -> bool:
    return bool(PATTERN.fullmatch(input_text))
```

This pattern **illustrates risk** and must not serve as an endpoint validator. Standard-library `re` in Python has no `timeout=...` argument on `fullmatch` calls like some external regex packages.

**Common mistake:** running `re.fullmatch` inside a thread and calling `future.result(timeout=...)` assuming the regex stopped. `Future` timeouts typically only stop **waiting for the result**, without halting matching. Likewise, `future.cancel()` does not reliably interrupt an in-progress regex evaluation.

For test isolation, use a **subprocess** with an appropriate deadline and kill semantics. If choosing a third-party regex library with timeouts or another engine, test that exact version and runtime rather than assuming option names behave identically across libraries.

## 19. Python subprocess: bounded probe in an isolated environment

A two-file **test-project** example, not for production execution:

```python
# regex_probe.py
import json
import re
import sys
from time import perf_counter

PATTERN = re.compile(r"^(a+)+$")

payload = json.load(sys.stdin)
value = payload.get("input")

if type(value) is not str or len(value) > 20:
    sys.exit(2)

started = perf_counter()
matched = PATTERN.fullmatch(value) is not None
elapsed_ms = (perf_counter() - started) * 1000

print(json.dumps({"matched": matched, "elapsedMs": elapsed_ms}))
```

Caller test:

```python
# test_regex_probe.py
import json
import subprocess
import sys
from pathlib import Path

PROBE = Path(__file__).with_name("regex_probe.py")


def run_isolated_probe(value: str):
    if len(value) > 20:
        raise ValueError("Probe input too long")

    process = subprocess.run(
        [sys.executable, "-I", str(PROBE)],
        input=json.dumps({"input": value}),
        text=True,
        capture_output=True,
        timeout=2.0,
        check=True,
    )
    return json.loads(process.stdout)


def test_small_near_miss():
    for n in (4, 6, 8, 10, 12):
        outcome = run_isolated_probe("a" * n + "X")
        assert outcome["matched"] is False
```

**Safety conditions:**

- `PROBE` is a fixed script inside the test project, **not a client-supplied path**.
- `input` has a short cap.
- The test accepts no arbitrary regex source.
- `subprocess.run(timeout=2)` terminates the child per the API on timeout, yet you still need an outer runner timeout and descendant/OS-specific checks for more complex probes.
- `capture_output=True` here captures only a small JSON output controlled by the test script. For tools with untrusted/unbounded output, use streaming limiters.
- Never use `shell=True`.
- Never substitute PII or credentials for synthetic test data.

**Never use a small benchmark to declare a pattern safe for arbitrary lengths.** This demonstrates building a bounded harness, not a final performance audit.

## 20. Java `Pattern`: interrupting a thread is not a hard kill

Many Java applications use `java.util.regex.Pattern` in request validation. An example JUnit correctness test:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.regex.Pattern;

class SlugValidationTest {
    private static final Pattern SAFE_SLUG =
        Pattern.compile("^[A-Za-z0-9_-]{1,64}$");

    @Test
    void validAndInvalidValues() {
        assertTrue(SAFE_SLUG.matcher("team-123").matches());
        assertFalse(SAFE_SLUG.matcher("team 123").matches());
        assertFalse(SAFE_SLUG.matcher("x".repeat(65)).matches());
    }
}
```

This is a **correctness** test for a simple pattern. For suspicious backtracking patterns, **`Future.get(timeout)` or `Thread.interrupt()` cannot be relied upon to terminate matching**. Timeout may merely return control to the caller while the regex thread continues burning CPU.

If benchmarking a risky pattern is unavoidable, isolate it in a **separate JVM process** with deadline/memory limits or use a library/engine with verified match limits. Test on the **actual Java version and flags**, since regex compilers and optimizations vary across runtimes.

## 21. Go `regexp` and RE2-style engines: know the scope of guarantees

In Go, `regexp` uses RE2-style syntax and is designed to run in linear time with respect to input size for supported patterns.

```go
package validation

import (
    "regexp"
    "testing"
)

var slugPattern = regexp.MustCompile(
    "^[A-Za-z0-9_-]{1,64}$",
)

func TestSlugPattern(t *testing.T) {
    cases := []struct {
        value string
        want  bool
    }{
        {"team-123", true},
        {"wrong value", false},
        {"", false},
        {"x", true},
    }

    for _, c := range cases {
        got := slugPattern.MatchString(c.value)
        if got != c.want {
            t.Fatalf("value=%q got=%v want=%v",
                c.value, got, c.want)
        }
    }
}
```

Still required:

- Input byte/length caps.
- Limits on match counts, pattern compilations, and request concurrency.
- Output caps when using `FindAll` or replacements.
- Regex source allowlists if clients can choose patterns.
- Semantic testing when porting from PCRE/JavaScript/Python; RE2-style engines may reject backreferences and lookarounds.

**"Linear-time" does not mean "any request size is acceptable"**: if an attacker can submit gigabyte payloads, CPU/RAM/I/O can still be exhausted.

## 22. Testing semantics before and after fixing a regex

Suppose an old email/slug regex is replaced by a parser or simpler regex. Do not look only at execution time.

A **semantic regression suite** should verify:

- Accepted values per the formal grammar.
- Rejected values: invalid characters, missing prefixes/suffixes, out-of-bounds lengths.
- Unicode/case-folding/collation semantics.
- Anchors: `^`/`$`, multiline mode, trailing newlines.
- Global/sticky regex state in JavaScript when instances are reused.
- Capturing groups and extracted data remaining unchanged unless intended.
- Regex flags (case-insensitive, dot-all, multiline, Unicode).
- Pre-matching normalization and decoding.
- Lookaround/backreference semantics if migrating engines.
- Error messages and business API behavior.

**A faster replacement regex that accepts invalid data or rejects valid data still causes security or business defects.** Tests must protect both performance and correctness.

## 23. `^`, `$`, `\A`, `\z`, and multiline anchors

Regex engines implement **differing anchor semantics**, especially around trailing newlines and multiline flags. For instance:

- `^` normally marks input start, yet under multiline mode can match line starts.
- `$` can match before a trailing newline in many engines.
- Some engines support `\A` and `\z` for absolute anchors, whereas JavaScript does not share the same syntax.
- `fullmatch` (Python), `matches` (Java), and paired anchors can differ subtly across APIs and flags.

ReDoS remediation must not inadvertently turn **full-string matching** into **partial-string matching**. When editing patterns:

```text
"abc"
"abc\n"
"\nabc"
"abc\nxyz"
```

verify exact results per grammar and engine. This is a **correctness issue** that can impact authorization if the regex guards IDs, paths, or action selectors.

## 24. Unicode, normalization, and input length

Unicode regex matching involves several nuances:

- JavaScript `u`/`v` flags alter Unicode class semantics depending on runtime support.
- Python `re` and Java `Pattern` offer different flags, classes, and case-folding rules.
- An emoji or grapheme cluster may span multiple code points.
- Canonical equivalents (NFC/NFD) may match differently unless normalized first.
- Unicode character classes are broader than ASCII classes depending on engine/flags.
- Case-insensitive patterns can introduce non-obvious matching equivalences.

Tests should cover:

```text
ASCII:         team_123
Vietnamese:    Nguyễn
Combining:     e + U+0301
Precomposed:   U+00E9
Emoji:         🧪
Whitespace:    tab, LF, CRLF, NBSP
Case-folding:  locale-required cases
```

Never **normalize and then forget to recheck length** when the normalized representation feeds into the regex. Never check only `str.length` assuming it equals bytes or grapheme counts.

## 25. Testing correctness for `global`/`sticky` JavaScript regexes

In JavaScript, regexes with `g` or `y` flags use `lastIndex` and mutate internal state across calls:

```javascript
const re = /[a-z]+/g;

const first = re.test("abc");  // true
const second = re.test("abc"); // may be false due to lastIndex.
```

This is not directly ReDoS, yet a **single-call performance suite can miss bugs in request loops**.

Test:

- Is the regex instance reused across requests?
- Is `lastIndex` reset per contract?
- Do match loops break cleanly on zero-length matches to make progress?
- Can `matchAll`, `replace`, or replacement callbacks trigger excessive iterations?
- Is `RegExp` recompiled per row instead of reusing a constant?
- Do global searches scale workloads with match/capture count?

An asymptotically safe regex can still cause DoS via **non-advancing application loops, output amplification, or millions of matches**. Audit the entire algorithm, not just one `test` call.

## 26. User-selected regex sources: the dual Regex Injection and ReDoS problem

A "filter reports by regex" feature might let users supply a pattern:

```json
{
  "field": "displayName",
  "pattern": "a.*b",
  "flags": "i"
}
```

This grants **two powers**:

1. **Controlling search semantics:** choosing regex grammar, classes, anchors, backreferences, and lookarounds.
2. **Controlling execution cost:** choosing patterns that burn CPU across large datasets.

**Escaping regex metacharacters** works when business logic only needs a **literal string** match; if the product truly provides advanced regex search, escaping all metacharacters breaks the feature.

Design dedicated capabilities:

- Who is permitted to use regex search? Which tenants, datasets, and fields?
- Which regex engine is supported and what syntax subset is allowed?
- Are backreferences/lookarounds rejected, or is a linear-time engine enforced?
- Are regex source length and AST complexity hard-capped?
- Are input data, row counts, and total work bounded?
- Are per-search and per-tenant deadlines/quotas enforced?
- Can stuck jobs/workers actually be cancelled?
- Are saved regex rules revalidated when engines or policies upgrade?

**A pattern stored in the DB is not inherently trusted.** When a scheduled report executes a tenant's saved pattern, ReDoS can strike **long after the original request**, inside workers holding elevated privileges and resources.

## 27. Escaping literal input does not replace analyzing fixed patterns

When searching for exact literal text inside a regex engine, use an escaping API suitable for literal positions:

```javascript
// On runtimes supporting RegExp.escape:
const literalPattern = new RegExp(RegExp.escape(userText), "u");
```

This example targets JavaScript runtimes **that support `RegExp.escape`**; on older runtimes, use a version-tested maintained helper rather than assuming a handful of handwritten `replace` calls cover every context.

Specifically:

- Escaping **literal text** does not prove the surrounding regex lacks catastrophic backtracking.
- Escaping a regex literal differs from escaping inside a **character class** or source string.
- Regex escaping does not replace input length caps, tenant authorization, or query work budgets.
- If a fixed pattern shaped like `(.*)+` interpolates an escaped literal, that fixed structure still requires review.
- Never feed regex-escaped values into **SQL, HTML, or shells** assuming safety; every sink has its own grammar.

**ReDoS testing must inspect the final compiled pattern on the real engine**, not just check that an escape utility outputs valid strings.

## 28. Static analysis: helpful for prioritization, not absolute proof

Static regex analyzers can flag heuristic risks:

- Nested quantifiers matching overlapping characters.
- Alternations with overlapping prefixes.
- Repeated optional constructs.
- Potential exponential/polynomial paths.
- Unanchored patterns applied to long strings.
- User-controlled regex patterns.
- Deprecated or known-vulnerable regexes in dependencies.

Strengths:

- Does not require running stalling inputs.
- Scans repositories or dependency manifests in CI.
- Catches risky changes early before runtime.
- Highlights patterns needing engine-specific tests.

Limitations:

- Warnings can be false positives when unreachable or tightly length-bounded.
- Unflagged patterns may still perform poorly on another engine/version.
- Dynamically assembled runtime regexes may evade static reconstruction.
- Cost sometimes lies in a **loop invoking the regex**, not the single regex itself.
- Feature flags, dataflows through template engines, and third-party wrappers may sit outside scanner scope.

**Proper workflow:** static finding → identify trust boundary/engine → check hard caps → run bounded tests in a test environment → fix and add regressions. Never dismiss a warning merely because the pattern "runs fast on hello".

## 29. Dynamic analysis: grow inputs only within approved limits

Dynamic benchmarks need **hard budgets before starting**:

```text
Approved test environment:
  - PII-free fixtures
  - test-owned fixed regex pattern
  - maximum input length
  - maximum number of probes
  - per-probe timeout
  - overall suite deadline
  - CPU/memory/process quota
  - no outbound network calls outside test environment
  - worker/process cleanup on deadline expiry
```

Probe progression might be `n = 4, 6, 8, 10, 12` — tiny sizes illustrating the method. For production regexes, pick test sizes based on **capacity and risk assessment**, not blind copying.

Test cases to include:

- A **matching** input.
- A **near-miss** differing by a single suffix/prefix.
- Empty input and minimum/maximum allowed lengths.
- Inputs creating multiple branch splits.
- Inputs with Unicode and newlines per grammar.
- Many short inputs to measure per-request overhead.

**Stop immediately when deadlines hit or anomalies appear.** Never automatically double lengths to keep probing "just to be sure" on an already saturated worker.

## 30. Benchmark timing: how to measure usefully

Execution timings carry substantial noise:

- **Wall-clock time:** measured before/after the call; affected by scheduling, JIT, and GC.
- **CPU time:** closer to actual CPU work, though still carrying runtime/OS overhead.
- **Worker startup:** spawning processes/workers has fixed overhead that can mask small regex deltas.
- **Garbage collection:** memory pressure and allocations can cause spikes.
- **CI shared hosts:** contention from neighboring jobs.
- **Warmup/caches:** cold first runs differ from steady-state runs.
- **Input distribution:** near-misses and full matches vary dramatically.

Example benchmark for a **reviewed pattern** in a test environment:

```javascript
import { performance } from "node:perf_hooks";

function measureSmallBatch(regex, samples) {
  const measurements = [];
  for (const sample of samples) {
    const started = performance.now();
    const matched = regex.test(sample);
    const elapsedMs = performance.now() - started;

    measurements.push({
      length: sample.length,
      matched,
      elapsedMs,
    });
  }
  return measurements;
}

// Use only with verified-safe regexes / bounded inputs.
// For ReDoS-suspect regexes, use a separately bounded worker/subprocess.
```

**Never run `measureSmallBatch` directly on the main thread with a suspected catastrophic pattern.** It provides no preemption. The code only shows separating `matched` from measurement; risky probes belong in isolated harnesses.

**Do not assert a 1 ms latency cap across all CI runners.** Use calibrated test thresholds, performance baselines, and deterministic timeout/limit events; overly tight timing assertions become flaky and end up disabled.

## 31. Growth with input size: interpret numbers carefully

Suppose two patterns are measured in an isolated environment and show trends like:

```text
n      4     6     8     10    12
Pattern A (ms)    minor variance within measurable noise
Pattern B (ms)    grows rapidly on certain near-miss cases
```

Never put **fabricated numbers** in reports as if actually measured. Every reported result should record:

- Pattern ID/hash or source from an approved fixture.
- Engine and version (Node/V8/Python/Java/PCRE/RE2).
- Flags and matcher API (`test`/`fullmatch`/`replace`...).
- Input generation rule and maximum length, avoiding PII.
- Number of repetitions/warmups if any.
- Wall/CPU time and measurement method.
- Timeouts and termination events.
- Hardware/CI environment class and concurrency.
- Accepted/rejected results and semantic assertions.
- Analyst conclusions with confidence and limitations.

**Do not infer an `O(2^n)` formula from 5 tiny timing points.** Combine ambiguity analysis, engine behavior, and controlled measurements for cautious conclusions.

## 32. False positives and false negatives in ReDoS testing

**False positives** occur when:

- The CI host is overloaded rather than the regex.
- Worker startup dominates measurement time.
- Inputs fall outside the grammar accepted by the runtime.
- Production runtime optimizes the pattern while the lab uses another version.
- An operation legitimately parses large data and the timeout budget is set too low.
- Benchmarks accidentally measure network, DB, or JSON overhead.

**False negatives** occur when:

- Only **matching** strings are tested.
- Near-miss suffixes/prefixes are omitted.
- Test length caps are too small to expose superlinear trends allowed in production.
- Real-world Unicode, flags, or case folding are ignored.
- Only one branch is checked while the regex also runs in a global replace elsewhere.
- Repeated regex calls per request/batch are overlooked.
- Testing uses a different engine than production.
- Patterns are assembled dynamically at runtime beyond scanner visibility.
- Slow paths reside in third-party dependency regexes.

**Lesson:** inputs and environments must be representative while respecting **safe bounds**. Never compromise test infrastructure availability just for "stronger proof".

## 33. Property-based testing: prioritize bounded invariants

Generators can produce random strings within safe size bounds and assert:

- Accepted/rejected semantics per grammar.
- Length guards run before regex evaluation.
- No exceptions outside the expected contract.
- Regex flags do not unexpectedly mutate matcher state.
- Old and new implementations match on valid inputs when migrations require equivalence.
- Performance metadata stays within approved budgets.

Example with `fast-check` for a **fixed, simply structured pattern**:

```javascript
import test from "node:test";
import assert from "node:assert/strict";
import fc from "fast-check";

const SLUG = /^[A-Za-z0-9_-]{1,64}$/;

function isValidSlug(value) {
  if (typeof value !== "string" || value.length > 64) {
    return false;
  }
  return SLUG.test(value);
}

test("slug validator accepts only its grammar", () => {
  fc.assert(
    fc.property(
      fc.string({ maxLength: 100 }),
      (value) => {
        const expected =
          value.length >= 1 &&
          value.length <= 64 &&
          /^[A-Za-z0-9_-]+$/.test(value);

        assert.equal(isValidSlug(value), expected);
      }
    ),
    { numRuns: 300 }
  );
});
```

Note: `expected` in this example still uses a simple regex, making it a **smoke test** for length/grammar invariants rather than **independent proof** against regex complexity bugs. A better oracle checks each character explicitly without regex:

```javascript
function expectedSlug(value) {
  if (typeof value !== "string" ||
      value.length < 1 || value.length > 64) {
    return false;
  }
  for (const char of value) {
    const valid =
      (char >= "A" && char <= "Z") ||
      (char >= "a" && char <= "z") ||
      (char >= "0" && char <= "9") ||
      char === "_" || char === "-";
    if (!valid) return false;
  }
  return true;
}
```

Combining a second non-regex oracle reduces the risk of a logic flaw in the regex being **masked by an identical regex** in the assertion.

**Never fuzz regexes suspected of catastrophic backtracking on the same process/CI event loop.** Use isolated harnesses with strict caps on total iterations and timeouts.

## 34. Differential testing between two implementations

When replacing a legacy regex with a parser or linear-time engine, write **differential correctness tests**:

```text
Input fixture X
  -> old validator (in isolated worker/process, length capped)
  -> new validator (reviewed)
  -> compare matched/captured values per business contract
```

Key considerations:

- If the old validator had behavior **violating the business spec**, do not force the new validator to preserve bugs. Establish **approved expected semantics** as the baseline.
- Engines differ in anchor, backreference, lookaround, and Unicode class support.
- Capture group numbering and zero-width match behavior can differ.
- Global replacements may alter replacement counts.
- Pattern compilation failures must map to controlled errors.
- Differences may reflect **dialect semantics** rather than flawed ReDoS fixes.

**Never invoke an old vulnerable validator on large inputs in the main thread** just for comparison. Keep the legacy pattern inside an isolated fixture with very tight caps.

## 35. Mutation testing for ReDoS safeguards

Mutation tests evaluate whether the suite catches removal of defensive layers.

Mutations applied on a **test-only branch**:

- Remove `value.length <= MAX` checks.
- Swap a simple pattern for an ambiguous nested-repetition pattern.
- Run the regex on the main thread instead of a worker.
- Remove the outer timeout or worker termination.
- Allow users to supply raw pattern strings.
- Remove per-tenant concurrency limits.
- Replace a parser with an overly broad regex rule.
- Remove input type/null checks before matching.
- Remove transaction/job deadlines in background workers.
- Disable security budget-exceeded logs/metrics.

**Never introduce mutations that hang indefinitely.** For hazardous mutations, use tiny bounded probes or static assertions/dedicated sandboxes with outer time budgets. A strong suite should FAIL when input caps or worker isolation are removed, **before executing heavy workloads**.

## 36. Load tests: never run a "ReDoS attack simulation" on production

Load testing differs from microbenchmarking:

- Microbenchmarks isolate a single matching operation.
- Integration tests verify the API path reaching the validator.
- Load tests evaluate throughput/latency under many valid or near-limit requests in an **authorized staging/simulation environment**.
- Chaos/resilience tests verify aborts, cancellations, and recovery when workers terminate.

A safe plan:

1. Provision an isolated staging environment with synthetic fixtures and bounded resources.
2. Define budgets: QPS, concurrency, duration, max input size, CPU.
3. Use only reviewed patterns, or **risky patterns strictly inside isolated timeout-guarded workers**.
4. Set hard stops and rollback criteria.
5. Monitor event loop delay, worker pool saturation, CPU, memory, and error rates.
6. Never send requests to live tenants or unauthorized production endpoints.
7. Do not ramp concurrency high just to "see when it crashes".
8. Verify impact on unrelated requests in the same service.
9. Collect cleanup/observability evidence post-test.
10. Document environment limitations relative to production.

**An unsafe ReDoS test can become a DoS outage itself.** Every execution scenario requires hard pre-run guards.

## 37. API integration tests: assertions beyond HTTP status codes

A validation API may return `400 Bad Request` on invalid input. Yet a 400 status does not prove matching completed quickly or terminated cleanly.

Verify:

- Type and length checks **execute before** the regex.
- A valid boundary request does not stall the event loop.
- Invalid input is rejected with a public error code leaking no internals.
- On worker timeout, the API leaves no uncleaned jobs, coroutines, or processes.
- Tenant B's requests are not unduly degraded by Tenant A under the target isolation model.
- Rate limiting and queue admission work properly.
- Sensitive raw input is not written to logs or traces.
- Inputs arriving via queues, caches, or imports adhere to the same contract.
- Error paths do not silently fall back to legacy regexes.

Tests should observe **CPU/latency, worker lifecycle, and side effects** alongside the HTTP status.

## 38. Multi-tenant SaaS and shared worker pools

In a SaaS system where Tenant A and Tenant B share Node.js workers or a Java service thread pool, if Tenant A uploads a long filename triggering expensive regex validation, Tenant B can suffer service outage despite sending completely normal inputs.

A blast-radius-reducing architecture:

```text
API ingress
  -> authenticate tenant + validate content-size cap
  -> per-tenant rate/concurrency budget
  -> safe parser/regex policy
  -> isolated bounded worker pool for expensive parsing
  -> timeout/termination + result schema
  -> audit without raw sensitive input
```

**Safe regexes still need tenant isolation and quotas** when a single request can process thousands of files or reports. Conversely, tight tenant quotas alone cannot stop a catastrophic pattern from hogging CPU on a single request.

For job queues, attach **requester identity, tenant scope, expiry, operation type, and budget** to the job contract; workers must never execute client-supplied regexes with unrestricted privileges.

## 39. ReDoS monitoring: measure signals instead of logging raw input

An event might look like:

```json
{
  "event": "regex.match.completed",
  "operationId": "profile.slug.validate",
  "patternId": "slug-v2",
  "regexEngine": "javascript-regexp",
  "inputLengthCodeUnits": 43,
  "inputBytes": 43,
  "elapsedMs": 0.4,
  "outcome": "rejected",
  "workerTimedOut": false,
  "requestId": "req-29f1"
}
```

Avoid collecting:

```json
{
  "rawInput": "private customer data",
  "requestBody": "potential secrets",
  "regexSourceFromUser": "arbitrary unreviewed pattern"
}
```

**Never attach raw input or user emails to metric labels**: high PII risk and cardinality explosion. Use server-side pattern/operation registry IDs, latency histograms, bucketed input lengths, denied/timeout counters, and anonymized/pseudonymous tenant tiers.

Do not track average latency alone; ReDoS shows up in **p99/max latency, event-loop delay, worker timeouts, and CPU saturation**. One long-stalled request can cause severe impact while averages stay low.

## 40. Triaging alerts by evidence

Signals:

| Signal | May Indicate | Does Not Prove by Itself |
| --- | --- | --- |
| Sharp p99 match latency spike | Backtracking or system overload | Certain attacker presence |
| Worker timeout count spike | Regex or downstream work over budget | Exact regex if telemetry lacks IDs |
| Frequent near-max input lengths | Boundary probing or legitimate traffic | Active ReDoS outage |
| Event-loop delay spike | Synchronous CPU-bound work | Regex as sole cause |
| 100% CPU in worker pool | Parsing/backtracking or other jobs | User-controlled regex source |
| Regex compilation failures | Dynamic pattern or validation bugs | Matching-based DoS |
| Retry storm | Upstream retries or abuse | Any single broken regex |
| Tenant A spike hurts Tenant B | Shared resource contention | Cross-tenant data leak |
| New pattern ID after deployment | Code change or hotfix | Whether new pattern is safer |

Correlate signals: operation/pattern ID + input size bucket + duration + retry/concurrency + recent deployments. Do not auto-block users merely because inputs contain Unicode or `*` characters.

**Hard limits must be enforced on the request path.** Post-hoc SIEM alerts cannot stop an already-running backtracking regex.

## 41. Remediation strategies: reduce ambiguity instead of "waiting for timeouts"

When a risky regex is found, prefer remediation options in order of controllability:

1. **Redefine the accepted grammar**, avoiding vague patterns that try to "match everything".
2. **Simplify the pattern**, eliminating unnecessary nested or overlapping repetitions.
3. **Anchor explicitly** when full-string validation is required.
4. **Split checks into steps** instead of one monolithic pattern.
5. **Use structured parsers** for URLs, emails, HTML, JSON, Markdown, or nested grammars.
6. **Adopt a linear-time regex engine** if syntax and semantics fit.
7. **Bound input sizes** prior to matching: cap bytes, code units, and resource cost.
8. **Isolate matching** inside workers/processes when handling partially controlled patterns.
9. **Enforce per-tenant concurrency and job budgets**, since many valid inputs can still accumulate load.
10. **Write regression tests** covering correctness, timeouts, resource handling, and output semantics.

Some engines support **atomic groups or possessive quantifiers** to curb backtracking in specific spots, though syntax/support differs and applying them can **change the accepted language**. Do not assume JavaScript `RegExp` shares syntax with Java or PCRE.

**Never simply increase timeouts** when client-influenced inputs hit exponential paths. Higher timeouts do not fix complexity; they only delay failure if interruption even works.

## 42. Regex is not the right tool for all complex structures

Many apps reach for huge regexes to validate:

- Full RFC-edge-case email syntax.
- URLs and percent-encoding.
- Nested HTML/XML markup.
- JSON or source code.
- SQL fragments.
- IP addresses and CIDR blocks.
- Multilingual identifiers requiring normalization.
- Template syntax with nested expressions.

Large patterns are hard to review not only for ReDoS, but also for **correctness and bypass semantics**.

Example URL validation using a **URL parser** and explicit policy:

```javascript
function parseSafeDestination(raw) {
  if (typeof raw !== "string" || raw.length > 2048) {
    throw new TypeError("Invalid URL");
  }

  const url = new URL(raw, "https://app.example.test");
  if (url.protocol !== "https:") {
    throw new TypeError("Unsupported protocol");
  }

  if (url.origin !== "https://app.example.test") {
    throw new TypeError("Origin not allowed");
  }
  return url;
}
```

This is only an **example same-origin URL policy** and does not replace SSRF controls if the backend issues HTTP requests. The key lesson is **never using a giant regex** to parse URLs, enforce security policy, and somehow prove complexity bounds simultaneously.

For emails, use a maintained validation/parsing library appropriate to business needs, then verify that library is covered for ReDoS, type/length/normalization handling, and compatibility.

## 43. ReDoS test matrix

| ID | Case | Expected |
| --- | --- | --- |
| R01 | Valid short grammar input | Matches properly and completes |
| R02 | Invalid short grammar input | Rejected properly and completes |
| R03 | Near-miss suffix | Completes within budget when isolated |
| R04 | Near-miss prefix | Completes within budget |
| R05 | Nested quantifier flagged by scanner | Tracked review/fix |
| R06 | Overlapping alternatives | Reviewed cost/engine semantics |
| R07 | Repeated optional groups | No slow path outside budget |
| R08 | Global replacement with many matches | Bounded output/work |
| R09 | Zero-length match | Loop advances/terminates properly |
| R10 | NUL/control characters | Controlled validation behavior |
| R11 | Trailing newline | Anchors respect contract |
| R12 | Multiline flag | Semantics cannot be bypassed |
| R13 | Dot-all flag | Match results fit grammar |
| R14 | Case-insensitive flag | Correct Unicode/case behavior |
| R15 | Unicode combining marks | Correct schema/normalization handling |
| R16 | Emoji/multi-code-point sequences | Clear length semantics |
| R17 | Max accepted length | Within budget on real engine |
| R18 | Max length + 1 | Rejected before regex |
| R19 | Object instead of string | Type rejected before matching |
| R20 | Array instead of string | Not accidentally stringified |
| R21 | Null/undefined | Controlled error |
| R22 | Very large body | Rejected at ingress before parse/match |
| R23 | Compression/decompression | Size limits on actual decoded representation |
| R24 | Repeated calls per request | Aggregate work budget enforced |
| R25 | Concurrent requests | Worker pool/tenant quota enforced |
| R26 | Worker match timeout | Worker genuinely terminated |
| R27 | Worker error/exit | Not treated as success |
| R28 | Parent request cancelled | Job cancelled per policy |
| R29 | Outer CI timeout | Suite never hangs indefinitely |
| R30 | Engine version change | Performance/correctness regression run |
| R31 | Unsupported pattern compilation | Controlled rejection |
| R32 | Backreference pattern ported to RE2 | Unsupported syntax detected |
| R33 | Lookaround-dependent semantics | Proper migration tests |
| R34 | Client-supplied dynamic regex string | Allowlist/capability guard |
| R35 | Literal text search | Context-appropriate regex escaping |
| R36 | Saved tenant regex | Revalidated prior to job execution |
| R37 | Saved DB text | Bounded second-order matching |
| R38 | Queue replay | Retry budget, no amplification |
| R39 | CSV/import batch | Per-row + total batch budgets |
| R40 | Markdown/log renderer | Dependency code-path tested |
| R41 | Static analyzer warning | Triaged with regression record |
| R42 | Static analyzer false positive | Documented justification |
| R43 | Mutation removing length cap | Unit test FAILS |
| R44 | Mutation moving worker to main thread | Isolation test FAILS |
| R45 | Old vs new validator | Semantic equivalence per spec |
| R46 | Input length near cap | Length bucket telemetry recorded |
| R47 | Timeout event | Safe error, no raw input logged |
| R48 | Multiple tenants | No cross-tenant resource starvation beyond budget |
| R49 | Public API input | Auth, authz, and resource limits enforced |
| R50 | Admin regex feature | Authorized syntax/work policy |
| R51 | HTTP 400 on invalid input | Not treated as performance proof |
| R52 | JIT warmup/GC | Benchmark methodology documented |
| R53 | CPU saturation | Triage avoids jumping to injection conclusions |
| R54 | Query result pagination | Bounded result size |
| R55 | Redis/cache patterns | No accidentally broad regex key scans |
| R56 | Dependency upgrade | CI regression run on target runtime |
| R57 | Temporary worker files | Cleaned up with proper scope |
| R58 | Error middleware | Leaks no sensitive regex source/input |
| R59 | Metrics cardinality | Labels independent of raw input |
| R60 | Incident drill | Triage, isolation, and rollback practiced |

Rows saying "within budget" require a **measured/approved budget** tailored to your architecture, not millisecond numbers copied from documentation. Use isolated environments to inspect risky patterns.

## 44. Case study: filename validation API in multi-tenant SaaS

A SaaS service lets Tenants A and B upload documents. Before creating a preview job, the backend validates filenames with a regex.

### 44.1. Legacy design

```javascript
// ANTI-PATTERN: DO NOT USE in production.
const NAME_REGEX = /^([A-Za-z0-9 _-]+)+\.txt$/;

app.post("/api/documents", async (req, res) => {
  if (!NAME_REGEX.test(req.body.filename)) {
    return res.status(400).json({ error: "Invalid filename" });
  }
  // continue upload...
});
```

Issues:

1. Repeated inner group plus outer `+` creates multiple ways to partition matching inputs.
2. No type check; objects or null may trigger coercion or exceptions depending on code paths.
3. No input length cap.
4. Synchronous matching inside the HTTP event loop.
5. Near-miss inputs can trigger excessive backtracking attempts.
6. One Tenant A request can slow down Tenant B requests sharing the process.
7. Never benchmarked at maximum accepted length.
8. Upload body size/quotas unaddressed.
9. Passing validation does not prove path/ownership safety.
10. If error logging captures raw inputs, privacy/log-injection risks emerge.

**A filename containing zero SQL or shell commands can still trigger DoS** through this regex.

### 44.2. Defining the grammar to protect

Suppose business rules strictly permit only:

- ASCII filenames consisting of letters, digits, spaces, underscores, and hyphens.
- `.txt` extension.
- Name portion between 1 and 64 characters.
- No directories or path separators.
- Total byte length within contract.

From this grammar we can derive a less ambiguous pattern:

```javascript
const FILE_NAME = /^[A-Za-z0-9 _-]{1,64}\.txt$/;

function validateFileName(value) {
  if (typeof value !== "string") return false;
  if (value.length < 5 || value.length > 68) return false;
  if (Buffer.byteLength(value, "utf8") > 68) return false;
  return FILE_NAME.test(value);
}
```

**Exact constraints:** In the illustrative pattern and caps, `.txt` is 4 characters, giving a max total of 68. The minimum length `5` requires at least 1 name character plus extension. This is a **hypothetical product grammar**, not a universal filename rule.

For products supporting real Unicode filenames, adjust the grammar and tests per the business schema instead of treating this ASCII example as a drop-in default.

### 44.3. Independent security properties

Even with a safer validator, the server still must:

- Reject client-supplied raw filesystem paths.
- Store uploads exclusively inside the tenant's authorized namespace.
- Prevent file overwrites or path traversal via other fields.
- Validate content types and file formats separately.
- Enforce authentication and upload action authorization.
- Apply body-size and total-byte quotas prior to processing.
- Rate-limit per-tenant jobs and previews.
- Never reflect filenames unescaped into HTML/CSV/logs.
- Use static tools/argv arrays if background converters run OS commands.

**ReDoS mitigation does not replace other injection or authorization defenses.** It focuses specifically on bounding CPU cost and correctness of regex matching.

### 44.4. Post-fix tests

```javascript
import test from "node:test";
import assert from "node:assert/strict";

test("filename validation semantics and boundaries", () => {
  assert.equal(validateFileName("report.txt"), true);
  assert.equal(validateFileName("A_1-2.txt"), true);
  assert.equal(validateFileName("bad/path.txt"), false);
  assert.equal(validateFileName("report.pdf"), false);
  assert.equal(validateFileName("x".repeat(64) + ".txt"), true);
  assert.equal(validateFileName("x".repeat(65) + ".txt"), false);
  assert.equal(validateFileName("x".repeat(30) + "!.txt"), false);
  assert.equal(validateFileName(null), false);
  assert.equal(validateFileName({ filename: "report.txt" }), false);
});
```

Additional tests:

- Bounded property-based tests for characters inside and outside the grammar.
- Worst-case accepted-length tests on a production-compatible engine/runtime.
- Near-miss tests with invalid suffixes inside worker tests when comparing old vs. new patterns.
- Ingestion-limit tests before reaching the validator.
- Tests verifying Tenant A traffic within quota does not breach Tenant B SLOs.
- Tests confirming backend validation cannot be bypassed via queues, imports, or alternate routes.

### 44.5. Post-release observability

Monitor:

```text
operationId: documents.filename.validate
patternId: filename-v2
inputLength bucket: 0-16 / 17-32 / 33-64 / >64
result: accepted / rejected_by_schema / rejected_by_regex
durationMs: histogram
eventLoopDelayMs: service metric
workerTimeoutCount: near zero
```

Never log raw private filenames into metrics. Especially when filenames may leak project secrets or proprietary document titles, **length buckets and outcome status suffice for initial trend investigation**.

## 45. Extended case study: allowing custom tenant regex searches

Another feature request: a tenant admin wants to define a `pattern` rule to filter document names.

Simply calling `new RegExp(req.body.pattern)` against every tenant record on the request thread exposes the system to:

- Control over query structure.
- Selection of costly backtracking patterns.
- Unbounded record scans.
- Unbounded regex compilation caches/memory.
- No cancellation when the HTTP client disconnects.
- Shared worker pools across tenants.
- Re-execution of saved patterns inside scheduled jobs.
- Unclear rule updates, disabling, and audit trails.

A better design:

```text
Tenant admin action
  -> authorize rule.create
  -> validate allowed regex syntax/flags and pattern bytes
  -> compile with supported bounded engine / reject unsupported constructs
  -> persist rule with owner/tenant/version/expiry
  -> execute only in scoped worker/job on authorized dataset
  -> bound row count, input bytes, CPU, execution time and concurrency
  -> safe result DTO and cancellation/cleanup
```

If migrating to an RE2-style engine, test rejected constructs; **never silently fall back to JavaScript/Python backtracking engines** upon encountering unsupported features. Such fallbacks reintroduce the exact risk the migration set out to eliminate.

## 46. Runbook when ReDoS is suspected

**Step 1 — Verify signals.** Check event-loop delay, CPU, p99 latency, timeouts, and operation/pattern IDs; distinguish an isolated spike from an ongoing incident.

**Step 2 — Scope the source.** Endpoint, middleware, import worker, parser dependency, custom regex rule, or scheduled job?

**Step 3 — Identify the engine.** Node/V8, Python, Java, PCRE, RE2 version or wrapper; matching mode and flags.

**Step 4 — Check input policy.** Permitted inputs, cap sizes, pre- vs. post-regex validation, and whether decode/normalization expands size.

**Step 5 — Confirm reachability.** Can callers influence the data and trigger the regex via API, queue, DB, or third-party integrations?

**Step 6 — Separately check output/data leakage.** ReDoS is an availability issue, yet error stacks or logs might leak inputs or internals.

**Step 7 — Mitigate safely.** Temporarily disable the risky feature/rule, block oversized inputs, tighten concurrency, isolate workers; do not merely bump timeouts.

**Step 8 — Analyze the pattern.** Use static analyzers and code review first. If dynamic evidence is needed, run only tiny probes inside an isolated test process.

**Step 9 — Fix root cause.** Rewrite the pattern, replace with a parser or linear-time engine, enforce hard caps and runtime budgets.

**Step 10 — Regression testing.** Positive/negative semantics, Unicode, near-misses, worker cleanup, API job state, and multi-tenant budgets.

**Step 11 — Monitor release.** Confirm latency metrics drop, error rates normalize, and zero silent fallbacks occur to vulnerable patterns.

**Step 12 — Document.** Record risk, engine/version, test bounds, design decisions, and owner. Exclude PII-bearing inputs from tickets and APM.

**Never use production as a ReDoS lab.** When an active exploit impacts live services, prioritize **containment and recovery** per incident processes instead of escalating probe sizes to reproduce it.

## 47. Release gate checklist for ReDoS tests

Any change touching regexes or validators should verify:

1. Pattern is versioned with a clear owner.
2. Untrusted inputs and paths reaching the regex are mapped.
3. Engine, version, flags, and match API are documented.
4. Nested quantifiers, overlapping branches, optional repetitions, and backreferences are reviewed.
5. Input type/byte/code-unit caps execute **before matching**.
6. Dynamic patterns/flags are forbidden or governed by a dedicated capability policy.
7. An allowed pattern DSL/grammar replaces raw arbitrary regex sources where appropriate.
8. Replacement with a parser, literal comparison, or state machine has been evaluated.
9. Unit tests for positive/negative inputs, max length, and invalid types PASS.
10. Near-miss tests run with hard caps and isolated timeouts without hanging.
11. Semantics remain intact across anchor, Unicode, and global-flag edits.
12. `Promise.race` is never relied upon to kill synchronous JS regexes.
13. Python/Java worker tests never rely on thread interrupts as hard kills.
14. Worker/subprocess termination and cleanup are tested.
15. Outer CI timeouts and resource quotas are active.
16. Zero production credentials or live data are used in benchmarks.
17. Regexes in key dependencies have static analysis or regression coverage.
18. Aggregate workload is bounded when a request matches multiple rows/files.
19. Per-tenant rate, concurrency, and job budgets are enforced.
20. Dynamic `RegExp` compilation is not repeated unboundedly per input.
21. Request cancellation/timeouts are tested not to orphan workers.
22. API errors are tested not to expose pattern sources or PII.
23. Telemetry tracks safe pattern IDs, size buckets, latency, and outcomes.
24. Logs/metrics contain no raw inputs or unbounded user labels.
25. Triage guides distinguish load/GC/dependency regressions from ReDoS.
26. Acceptance budgets and test-engine environments are explicitly stated.
27. Performance assertions are calibrated to avoid flaky thresholds.
28. Any fallback engine receives security review.
29. Regressions cover saved patterns and queued/second-order inputs.
30. Remediation owner and rollout/rollback plan are defined.

## 48. Common misconceptions

| Misconception | Reality |
| --- | --- |
| "A syntactically valid regex must run fast" | Syntactic validity is orthogonal to complexity |
| "Only user-provided regexes cause ReDoS" | Fixed developer-written patterns can be catastrophic too |
| "Escaping input is sufficient" | Literal escaping does not fix a vulnerable fixed pattern |
| "Stripping special characters from input fixes all ReDoS" | Near-misses only require ordinary characters |
| "Every regex with `+` or `*` is dangerous" | Must inspect ambiguity, engine, and match mode |
| "All backtracking regexes are exponential" | Behaviors span linear, polynomial, and exponential |
| "One input didn't hang, so the pattern is safe" | Near-misses and boundary coverage are required |
| "A static tool alert proves exploitability" | Heuristics do not prove exploitability or reachability |
| "No static warning means guaranteed safety" | Scanners have blind spots and miss dynamic paths |
| "`Promise.race` interrupts `RegExp.test`" | Synchronous matching can block both event loop and timer |
| "HTTP timeout guarantees child/worker stops" | Genuine cancellation/termination is required |
| "Thread timeout always interrupts Java/Python regex" | Waiting timeout does not necessarily stop execution |
| "An RE2-style engine solves all DoS" | Input size, compilation, concurrency, and output volume still matter |
| "A few milliseconds on CI reveals Big-O" | Timings depend on warmup, GC, and host variance |
| "Validating input after the regex is fine" | Guards must run before expensive matching |
| "Rate limits make a single slow regex harmless" | One request can stall an entire event loop |
| "Changing a regex only needs performance tests" | Semantic correctness, Unicode, and anchors matter too |
| "Regex runs in the browser so the server is unaffected" | Can freeze UI or run identically on backend paths |
| "Tenant admins can set any regex because they're admins" | Admins still require resource and capability budgets |
| "Patterns saved in DB are trusted" | Second-order inputs can still trigger ReDoS |
| "Moving to a worker eliminates needing a pattern fix" | Isolation limits blast radius; it doesn't cure matching cost |
| "HTTP 400 proves no ReDoS happened" | Validator may have burned CPU before returning the error |
| "Measuring average latency is enough" | Spikes, p99, and event-loop delay matter far more |
| "Fuzz as heavily as possible everywhere" | Unbounded fuzzing can DoS CI itself |
| "A faster regex with altered behavior is acceptable" | Can violate business or security grammars |

## 49. Self-assessment exercise

A development team wrote the following code:

```javascript
const IDENTIFIER = /^([A-Za-z0-9_-]+)+$/;

function verifyIdentifier(input) {
  return IDENTIFIER.test(input);
}
```

The team sees the API returning HTTP 200 on normal IDs and concludes it is safe.

### Tasks

1. Explain why **nested repetition** creates ambiguity here.
2. Distinguish a full-match input from a near-miss input.
3. List checks required **before** running the regex.
4. Propose a simpler pattern if business rules allow only letters, digits, `_`, and `-`.
5. Design a bounded, isolated test harness with an outer deadline.
6. Explain why `Promise.race` fails to halt `RegExp.test` on the main thread.
7. List three positive/negative semantic tests after the fix.
8. Propose privacy-preserving metrics and alerts.
9. Explain why tenant authorization and file/path safety are separate concerns.
10. Describe how to assess a third-party dependency using a similar regex.

### Sample Answer Hints

- `([class]+)+` nests repetition over the same character class, creating numerous ways to partition runs.
- A near-miss can be a run of permitted characters ending with one disallowed character; test **very short** strings inside a worker.
- Check `typeof`, input length, byte size, and business schema prior to matching.
- If the grammar is a 1-to-64-character string from that class, a simpler pattern is `^[A-Za-z0-9_-]{1,64}$`.
- The harness uses a worker/subprocess with a maximum input size, per-probe deadline, outer CI timeout, and zero production calls.
- Synchronous matching blocks the JS main event loop, preventing `Promise.race` timers from running.
- Assert accepted values, rejected values, and length/Unicode boundaries per contract.
- Metrics: pattern ID, latency histogram, size buckets, worker timeouts, zero raw inputs.
- Authorization governs **who can access objects/jobs**; regexes only validate syntax/cost of a string.
- Dependency audits require checking engine, version, reachable inputs, and running bounded fixtures.

## 50. Takeaways

**ReDoS testing** verifies both **regex correctness** and **resource bounds** when matching untrusted input. Distinguish **Regex Injection** (client-influenced pattern syntax) from **ReDoS** (prohibitively expensive matching or regex-driven workflows). Fixed developer-written patterns can still be vulnerable.

A resilient pipeline:

```text
Untrusted input / saved data
  -> authenticate + authorize action/tenant
  -> parse/normalize per schema
  -> hard size/type/work limits before regex
  -> approved pattern/engine/flags
  -> bounded isolated execution when needed
  -> correct match result or controlled timeout
  -> no orphan workers / no cross-tenant resource starvation
  -> safe telemetry + regression tests
```

**Never send huge strings against suspected catastrophic regexes on the main thread or in production.** Use static/code analysis to locate risky structures, run tiny isolated benchmarks with kill/timeouts, and prioritize **fixing the grammar/pattern or adopting structured parsers or linear-time engines** where appropriate.

An `HTTP 400` does not prove fast matching, `Promise.race` cannot halt synchronous regexes, and `regex escaping` does not fix ambiguous patterns. Solid testing must prove **inputs are capped before matching**, **results remain accurate**, **cost stays bounded**, **workers are genuinely cleaned up**, and **no tenant can exploit regexes to starve shared resources beyond policy**.

The goal of injection and ReDoS prevention is not merely rejecting strings that "look dangerous", but ensuring **data never becomes unauthorized control syntax and cannot force a service to spend unbounded resources just trying to interpret that data**.
