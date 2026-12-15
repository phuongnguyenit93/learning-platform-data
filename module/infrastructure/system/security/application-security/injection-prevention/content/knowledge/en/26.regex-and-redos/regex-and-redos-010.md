# Testing pathological inputs — testing adversarial inputs to detect Regex DoS (ReDoS)

> **Chapter:** Regex and ReDoS  
> **Lesson:** Test pathological input  
> **Scope:** Application Security — Injection Prevention  
> **Practical goal:** Test regexes on untrusted data **with bounds and isolation**, without generating uncontrolled load.

## Learning objectives

After completing this lesson, you can:

1. Explain why a regex can process valid data quickly yet slow down dramatically on **near-miss inputs**.
2. Identify **nested quantifiers, overlapping alternatives, ambiguous repetitions, unanchored searches**, and structures carrying **catastrophic or polynomial backtracking** risk.
3. Design a suite of **small, explicitly capped pathological inputs**, alongside valid, invalid, boundary, Unicode, and long-data cases.
4. Measure time using monotonic clocks, compare trends across input lengths, and avoid false conclusions from single measurements.
5. Use **process isolation/real timeouts**, rather than measuring time after the regex has already finished running.
6. Distinguish **backtracking** engines from engines offering linear-time guarantees within defined feature sets; know the limits of JavaScript, Python, Java, .NET, Go, and Rust.
7. Test at the **exact API and real usage site**: full match, prefix/search, validation, extraction, parser chains, gateways, batch processing, and log pipelines.
8. Design CI, fuzzing/property-based tests, regression corpora, resource budgets, and production monitoring without turning tests into the DoS source itself.

## 1. What is a pathological input?

In regex testing, a **pathological input** is an input that forces a pattern or engine to perform **abnormally large work** relative to the data's length and purpose. It can consist simply of a repeated character and a single wrong character at the end.

Example expression with nested quantifiers:

```regex
^(a+)+$
```

Strings:

```text
aaaa
aaaaa
aaaaaa
```

can match quickly. Yet nearly identical strings with a disallowed trailing character:

```text
aaaa!
aaaaa!
aaaaaa!
```

force certain **backtracking** engines to try many ways of partitioning the `a` characters across repetitions before concluding failure.

**Strange characters or long inputs alone do not make an input pathological.** Pathology arises from **the interaction among pattern, input, engine, matching API, and resource limits**.

### Most important learning outcome

Do not test only **valid strings**. Test **nearly valid strings failing precisely where the engine must consider many choices**, inside a **sandbox with deadlines and input caps**.

## 2. Where does ReDoS fit in the Injection Prevention module?

**Regular Expression Denial of Service (ReDoS)** occurs when applying a regex to data controlled by a low-trust party consumes excessive CPU/time, causing slowdowns, worker exhaustion, or denial of service.

ReDoS relates to injection at the **data → interpreter** boundary: the regex engine interprets a pattern and processes input under its matching rules. However, **ReDoS is not synonymous with regex injection**:

- **Regex injection:** Users can influence **pattern source** or options/flags, changing search semantics.
- **ReDoS with a fixed pattern:** Users only need to control the **input string**; an ambiguous pattern structure suffices to cause slowdown.
- **Regex injection leading to ReDoS:** Users are concatenated into the pattern and can introduce an abnormally costly pattern.
- **Indirect paths:** A parser/validator/route-matching library may use regex under the hood; the application never calls `RegExp` directly yet still exposes a ReDoS path.

Other flaws like SQL injection, XSS, and command injection also require context-specific defenses; **output encoding does not fix a poorly structured regex**.

## 3. Why test pathological inputs specifically?

Typical tests verify functional correctness:

```text
"abc" -> valid
"abc-123" -> valid
"abc!" -> invalid
"" -> invalid
```

Yet they do not check complexity as length grows. A pattern can pass hundreds of unit tests and hang only when:

- A user enters a long repeated string with a non-matching suffix.
- A JSON request contains a field "nearly looking like" an identifier/email/URL.
- A long log line appears at the end of a file missing an expected delimiter.
- An API submits thousands of values for validation.
- A search regex runs on long text without anchors/limits.
- A message-queue worker repeatedly encounters inputs of that shape.
- An admin-configured rule contains overlapping alternatives.

**Security testing must evaluate both correctness and cost growth with size**, not just `true/false` outcomes.

## 4. ReDoS flow and where to place tests

```mermaid
flowchart TD
    A[Query / form / JSON / log / document / message] --> B[Untrusted input]
    B --> C[Decode / normalize / build field]
    C --> D[Regex API]
    E[Pattern + flags + engine] --> D
    D --> F{Processing cost in n}
    F -->|Within budget| G[Accept / reject / extract]
    F -->|Too large| H[CPU spike / worker stall / timeout]
    I[Input caps + safer grammar] --> D
    J[Engine selection + isolated timeout] --> D
    K[CI corpus + metrics] --> F
```

Capture **input source, how the regex is built, engine, and the exact API called**. Measuring an isolated regex may misrepresent behavior if production:

- Uses `search` instead of `fullmatch`.
- Normalizes/decodes before matching.
- Runs multiple patterns sequentially.
- Uses global scanning or replace across entire files.
- Fails to bound the number of processed fields/records.
- Uses a different engine/version than the benchmark environment.

## 5. Linear, polynomial, and exponential complexity

Let `n` be input length, with pattern and engine fixed.

| Behavior | Illustrative time form | Meaning as n grows |
| --- | --- | --- |
| Near-linear | `O(n)` | Doubling input typically scales cost proportionally |
| Polynomial | `O(n²)`, `O(n³)` | Doubling input can multiply cost severalfold |
| Exponential | `O(2^n)` or similar | Adding a few characters can spike cost dramatically |
| High fixed overhead | `setup + match` | Must separate compile/startup from matching |

**Regex complexity is not just pattern notation.** Engines can optimize, prune branches, use DFA/NFA, or use different algorithms; constructs like backreferences/backtracking can break linear expectations.

Therefore, when calling a regex "potentially exponential", state the **engine/API and input family**. A single measurement cannot prove an asymptotic complexity bound.

## 6. Backtracking and branch explosion

A **backtracking** regex engine tries alternative paths when the current path fails. For patterns offering many ways to divide an input segment into repeated groups, trial paths can surge rapidly.

Example:

```regex
^(a+)+$
```

For strings of only `a`s, the engine finishes as soon as it finds one valid split. For repeated `a`s ending with `!`, the engine may retry many splits before failing.

**Pathological samples do not need exotic payloads**: sometimes just a trailing exclamation mark suffices. The key lies at the **intersection of pattern and input**, not the `!` character itself.

### Small-capped trials

Small values suffice:

```text
a x 4 + !
a x 6 + !
a x 8 + !
a x 10 + !
a x 12 + !
```

to observe scaling trends in an isolated environment. **Do not grow n unboundedly**, never test against production endpoints, and never use this benchmark as a load-generation tool. An engine may optimize small lengths so slowdowns do not appear yet; in that case, use static analysis and choose safer patterns rather than scaling up to dangerous sizes.

## 7. Near-miss inputs: valid prefix, invalid suffix

A hallmark of many ReDoS cases is an input that:

1. Satisfies repeated/branched parts of the pattern.
2. Admits **many ways to parse**.
3. **Fails late** at a suffix, anchor, or mandatory condition.

Example of an unsuitable email-like pattern:

```regex
^([a-z]+)+@example[.]test$
```

`abc@example.test` matches fast. A pathological input family can have many letters before `@` without the right trailing suffix, making certain backtracking engines try numerous splits of `([a-z]+)+`.

**Never use this pattern to validate emails in real apps.** General email regexes rarely capture full standards accurately; business logic should use proper parsers, length limits, and email verification when needed. The example merely shows how *near-misses* arise.

### Three input categories to keep in a corpus

| Group | Conceptual example | Purpose |
| --- | --- | --- |
| Successful match | Both prefix and suffix valid | Measure fast-path and correctness |
| Fail early | First character already invalid | Measure simple failure path |
| Fail late / near-miss | Repeated prefix valid, trailing suffix invalid | Surface pathological backtracking |

Random-only fuzzers rarely stumble upon the exact "nearly matching" shape needed to expose the bug.

## 8. Nested quantifiers: a sign requiring review

Patterns with nested quantifiers merit scrutiny:

```regex
(a+)+
(.*)+
([A-Za-z]*)*
```

Yet one cannot conclude **every nested quantifier automatically causes ReDoS**: anchors, alphabets, suffixes, ambiguity, engine optimizations, and inputs all matter.

**Review questions:**

- Can an input segment be split across iterations in multiple ways?
- Can nested iterations consume the same characters?
- Does the pattern have a mandatory suffix causing late failure?
- Are `^`/`$` anchors or `fullmatch` used properly to prevent multiple start positions?
- Can user inputs be long and actively drive the repeated structure?
- Does the engine backtrack, and are effective timeouts/budgets enforced?

**Prefer** rewriting grammars to a single quantifier or dedicated parser/tokenizer instead of trying to "escape inputs" to fix a poorly structured pattern.

## 9. Overlapping alternatives: branches accepting the same characters

Textbook example:

```regex
^(a|aa)+$
```

`aaaa!` can trigger many ways to split between `a` and `aa` before failing at the end.

**Do not look only for nested `+` signs.** Repetition over overlapping alternatives can also multiply choice counts.

Other warning signs:

```regex
^(x|xx)+y$
^([A-Za-z]+|[A-Za-z0-9]+)+$
```

In the second pattern, branches share overlapping character sets; exact complexity depends on engine, anchors, and input.

### Improvement approaches

- Make branches **mutually exclusive** if grammar permits.
- Split validation into clear typed steps instead of one ambiguous multi-branch regex.
- Use character classes or linear-state parsers.
- Atomic groups/possessive quantifiers may be used in supporting engines, provided **semantics** are verified because pruning backtracking can alter accepted strings.
- Use engines with linear-time guarantees when patterns fit the supported subset.

## 10. Super-linear does not mean exponential only

A pattern need not explode at `2^n` to still bog down on large inputs.

Example structure capable of many start positions and repeated scans:

```regex
a.*b
```

When calling `search` on a long string with many `a`s and no `b`, some backtracking implementations retry from many offsets and scan the remainder repeatedly. Exact cost depends on engine optimizations.

Another construct worth reviewing:

```regex
^.*a.*b.*$
```

When input has many characters matching `.*` yet lacks a required element, shifting boundaries across wildcards can trigger repeated retries.

**Do not infer runtime purely by spotting `.*`**. Testing must target the actual engine and match scenario, though static analysis helps prioritize patterns for evaluation.

## 11. Full match, prefix match, and unanchored search

A pattern can behave differently across:

```python
re.match(pattern, value)
re.search(pattern, value)
re.fullmatch(pattern, value)
```

In Python:

- `match` checks at the start of the string, **not necessarily reaching the end**.
- `search` finds a match anywhere in the string.
- `fullmatch` requires the entire string to match.
- Anchors `^`/`$` have semantics requiring checks, especially around newlines and flags; `$` in many engines can match before a trailing newline.

When validating an identifier, typically use **fullmatch** or engine-appropriate absolute anchors. Not just for ReDoS: prefix acceptance can cause validation bypasses.

Example:

```python
import re

SAFE_ID = re.compile(r"[a-z0-9_-]{1,64}", re.ASCII)

def valid_id(value: object) -> bool:
    return (
        isinstance(value, str)
        and SAFE_ID.fullmatch(value) is not None
    )
```

The function must still run after enforcing **input size limits** in the request schema; length limits inside a regex do not automatically bound decoding/normalization layers or other fields.

## 12. Flags can change both correctness and cost

Common flags:

- Case-insensitive matching.
- Multiline mode for `^`/`$`.
- Dot-all mode letting `.` match newlines.
- Unicode/casefold normalization.
- Global searching or replace-all.
- Engine-specific modes/optimizations.

Example:

```javascript
const pattern = /^[a-z0-9_-]{1,64}$/i;
```

This pattern can have different **Unicode case-folding semantics** than unflagged `[A-Za-z0-9_-]` across engines/modes. If business logic only wants ASCII identifiers, use an explicit character class rather than relying on `i` or locale-agnostic assumptions.

**Tests must record** pattern source, flags, engine version, and match method. Identical pattern text with different flags/methods can yield different outcomes or costs.

## 13. Input decoding, normalization, and actual length

Input from URLs, JSON, HTML forms, or message queues may undergo:

1. URL percent-decoding.
2. JSON string decoding.
3. Unicode normalization.
4. Trimming or casefolding.
5. Concatenation across fields.
6. Passing to regex.

An HTTP-layer byte cap **does not replace** a character/code-point cap at the regex if decompression or mapping expands strings. Conversely, `len`/`length` in different languages can count code points, code units, or bytes differently.

### Illustrative pipeline

```text
HTTP body bytes
    ↓
JSON parser
    ↓
String value
    ↓
Unicode normalization if contract requires
    ↓
Length + type validation
    ↓
Regex match
```

**Validate the exact representation fed into the engine.** Never benchmark a "raw" string if production matches data after decoding/normalizing differently from your test set.

For Unicode, test:

- Plain ASCII.
- Combining characters (combining marks).
- Multiple code-point sequences producing identical visuals.
- Emojis/surrogate pairs per environment.
- Line separators and control chars.
- Long strings of out-of-alphabet characters.

**Never cram normalization, authorization, and parsing into a single complex regex**.

## 14. User-supplied patterns vs. user-supplied inputs

With `new RegExp(rawPattern)` or `re.compile(rawPattern)`, users control **regex grammar**, not just data. This is a distinct authorization concern.

Anti-pattern:

```javascript
// AVOID letting clients send arbitrary regexes when only literal search is needed.
const regex = new RegExp(req.query.pattern);
return regex.test(documentText);
```

If users only need to search for a literal string, **keep it out of regex**:

```javascript
const term = String(req.query.term ?? "");
if (term.length > 100) throw new Error("Search term too long");

const found = documentText.includes(term);
```

If the product genuinely permits authoring regexes:

- Use an appropriate engine/restricted syntax or a dedicated sandboxed service.
- Cap pattern length, input length, match count, and execution time.
- Enforce policies on lookarounds, backreferences, nested repetitions, or unsupported constructs.
- Disallow unreviewed arbitrary user-chosen flags.
- Authorize the feature, limiting rule counts and compilation complexity.
- Never merely HTML/SQL-escape input before passing it into regex source.

### Literal escaping does not fix all ReDoS

If you must insert a literal into an app-owned pattern, use the runtime's official regex escaping helper rather than hand-writing a partial character replacement. Yet **escaping input only prevents altering pattern syntax**; an ambiguous fixed pattern can still suffer ReDoS on untrusted inputs.

## 15. Building a controlled pathological corpus

An initial corpus should cover:

| Input group | How to generate | Purpose |
| --- | --- | --- |
| Empty | Empty string | Check boundary |
| Small valid | Grammar-valid, short | Positive test |
| Small invalid | Fails at first character | Negative baseline |
| Long valid | Grammar-valid, near cap | Normal performance |
| Near-miss suffix | Valid repeated prefix, wrong ending | Expose backtracking |
| Near-miss prefix | Wrong start, valid remainder | Test anchors and search |
| Repeated ambiguous tokens | Many identical chunks | Test alternative overlap |
| Delimiter missing | Missing separator/terminator | Test scanning to the end |
| Multiple possible start positions | Repeated starter, missing suffix | Test search superlinearity |
| Unicode mix | Combining marks, non-ASCII | Check normalization/flags |
| Control/line breaks | `\r`, `\n`, tabs | Validate semantics |
| Overlong input | Explicitly exceeds limit | Must reject before regex |
| Many items | Many short elements | Bound total cost |
| Stored/second-order | Values from DB/queue | Validate at point of use |
| Regex pattern input | Long patterns/exotic features | Control compilation and permissions |

**The corpus should store both expected outcomes and performance policies.** A raw list of "bad strings" alone is insufficient because a pattern edit can make a string valid or non-pathological.

## 16. Generating input families with small n rather than one giant payload

To check scaling trends, generate inputs sharing the **same structure** with gradually increasing size.

```python
def near_miss(n: int) -> str:
    if not isinstance(n, int) or not 1 <= n <= 14:
        raise ValueError("Use only small n in this fixture")
    return "a" * n + "!"

samples = [near_miss(n) for n in (4, 6, 8, 10, 12, 14)]
```

Each sample ends with the same invalid character. If cost climbs rapidly as `n` increases, that is a **signal** to investigate in that exact engine. There is no need to push n into the thousands or millions.

### Why enforce the cap inside the generator itself?

- Prevents accidentally changing a test range into a dangerous size.
- Keeps tests reviewable: bounds are visible right in code.
- Prevents stalling CI workers or developer laptops when patterns change.
- Enables regression tracking on a stable corpus.
- Makes clear the test is for **evaluating behavior**, not generating attack load.

**Stop immediately** if a small sample already shows abnormal duration or hits a timeout. Never increase n just to "see when it truly hangs".

## 17. Separating correctness tests from performance tests

A functional unit test answers:

```text
Is this value valid or not?
```

A performance/security test answers:

```text
Does the checker respond within the resource budget
when given difficult-to-process string shapes?
```

Separate into:

- **Correctness suite:** broad functional cases, run frequently, mostly small.
- **Pathological regression suite:** controlled cases with deadlines/isolation.
- **Engine compatibility suite:** run when upgrading runtimes/libraries.
- **Fuzz/property suite:** explores diverse input shapes with a total time cap.

Do not embed heavy benchmarks inside every pull request's unit suite if they slow CI or risk stalling build agents. Keep PR tests small and capped, reserving deeper runs for isolated/monitored test environments.

## 18. Measuring time: monotonic clocks and multiple runs

When timing a match, use a **monotonic** clock, such as:

- Python: `time.perf_counter_ns()`.
- JavaScript/Node: `performance.now()`.
- Java: `System.nanoTime()`.
- .NET: `Stopwatch`.
- Go: `time.Now()` / `time.Since()` using its monotonic component where applicable.

Never rely on pure wall-clock timestamps to compute duration, as clock adjustments can skew readings.

### Sources of noise

- JIT warmup or JIT optimization.
- Regex compilation/caching.
- CPU frequency scaling and shared CI hosts.
- Scheduling, GC, memory pressure.
- Worker/process startup.
- File, network, or log I/O.
- Differences between Unicode and ASCII inputs.
- Engine/version/flags and match method.

Therefore, measure across multiple runs, record median/p95 appropriately, log the build/runtime, and never deduce Big-O from a single run.

**Warning:** Measuring `end - start` after `regex.match` returns **is not a timeout**. A pathological match can prevent execution from ever reaching the `end` measurement line. Watchdogs must sit at an **isolation boundary**.

## 19. Execution budgets: soft signals vs. hard deadlines

A system should distinguish:

| Limit | Example | What does it protect? |
| --- | --- | --- |
| **Input cap** | Max 256 characters for username | Blocks oversized/out-of-contract inputs |
| **Pattern cap** | Admin rules within max length | Reduces compile cost/rule abuse |
| **Match timeout** | Regex API enforces real deadline | Stops long matches if engine supports it |
| **Process timeout** | Parent monitors child, kills on expiry | Isolates and bounds whole process duration |
| **Request timeout** | Gateway/app aborts request | Does not always stop regex-occupied CPU |
| **Memory/CPU quota** | Container/cgroup/job sandbox | Shrinks blast radius |
| **Concurrency cap** | Max concurrent workers/matches | Prevents floods from exhausting system |
| **Total work budget** | Fields × regexes × input length | Curbs cumulative multi-call abuse |

**Never equate request timeouts with cancelling a running regex.** If the engine blocks synchronously on the same thread, the HTTP client leaving or the server returning 504 does not guarantee CPU work stopped.

### Cumulative effect example

A linear-time regex can still be expensive if:

```text
10,000 fields × 100 rules × 1,000 characters
```

Total cost is large even if each single match is `O(n)`. Hence **item count and match invocation count** are part of the input contract.

## 20. Python `re`: no built-in match timeout

Python's standard `re` library provides APIs like `compile`, `search`, `match`, `fullmatch`, `findall`, and `sub`. It provides no **universal per-match timeout** parameter for those calls.

Example **small-capped measurement**, suitable only in an isolated sandbox:

```python
import re
from time import perf_counter_ns

PATTERN = re.compile(r"^(a+)+$")

def probe_once(n: int) -> tuple[bool, int]:
    if not 1 <= n <= 14:
        raise ValueError("Fixture exceeds limit")
    value = "a" * n + "!"

    started = perf_counter_ns()
    matched = PATTERN.fullmatch(value) is not None
    elapsed_ns = perf_counter_ns() - started
    return matched, elapsed_ns
```

**This is a measurement, not hang protection.** When a regex is slower than expected, execution may never reach the trailing timer line. Never run on production request threads.

**Recommendation when Python `re` handles untrusted input:** Prefer unambiguous patterns, cap inputs, and for risky tests use **process isolation** with real timeouts. Do not rely on `asyncio.wait_for` or thread timeouts to reliably stop a non-cooperative synchronous regex call.

## 21. Python: testing via child process with deadline

An educational **two-file** pattern. The test harness spawns a worker via `subprocess.run`, never passing raw user patterns or OS commands through a shell.

**Hypothetical file: `regex_probe_worker.py`**

```python
import json
import re
import sys
from time import perf_counter_ns

PATTERN = re.compile(r"^(a+)+$")

def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(2)

    try:
        n = int(sys.argv[1])
    except ValueError:
        raise SystemExit(2) from None

    if not 1 <= n <= 14:
        raise SystemExit(2)

    value = "a" * n + "!"
    start = perf_counter_ns()
    result = PATTERN.fullmatch(value) is not None
    elapsed_ns = perf_counter_ns() - start

    print(json.dumps({
        "n": n,
        "matched": result,
        "elapsed_ns": elapsed_ns
    }))

if __name__ == "__main__":
    main()
```

**Hypothetical file: `test_regex_probe.py`**

```python
import json
import subprocess
import sys

import pytest

@pytest.mark.parametrize("n", [4, 6, 8, 10, 12, 14])
def test_pathological_family_is_bounded(n):
    completed = subprocess.run(
        [sys.executable, "-m", "regex_probe_worker", str(n)],
        capture_output=True,
        text=True,
        timeout=1.0,
        check=True,
    )

    result = json.loads(completed.stdout)
    assert result["n"] == n
    assert result["matched"] is False
    assert result["elapsed_ns"] >= 0
```

Run from a project/test environment where `regex_probe_worker` is importable. `subprocess.run(..., timeout=...)` handles terminating the child process upon timeout per API; the parent is never blocked indefinitely by an `re.fullmatch` inside the child.

**Technical notes:**

- `subprocess` timeouts include child startup and scheduling delay; process creation provides no hard real-time deadline on every OS.
- The example intentionally sets `n ≤ 14`; do not raise input sizes until the machine slows down.
- Use sandboxes with CPU/memory limits and grant no file/network credentials when testing untrusted patterns.
- Do not spawn a subprocess per production request as in this educational demo; real architectures use dedicated worker pools/services with quotas and lifecycles.
- Never use `shell=True` to execute user strings.
- `capture_output=True` needs output caps or fixed worker output so untrusted producers cannot emit huge streams.
- Mark this in CI as a **bounded regression test**, not a large-payload attack resilience test.

## 22. Third-party Python `regex` and timeouts

The Python `regex` library (distinct from standard library `re`) supports **timeouts on matching operations** per version/API. Illustrative example:

```python
import regex

PATTERN = regex.compile(r"^(a+)+$")

def guarded_check(value: str) -> bool:
    if not isinstance(value, str) or len(value) > 128:
        raise ValueError("Input too long")

    try:
        return PATTERN.fullmatch(value, timeout=0.02) is not None
    except TimeoutError as exc:
        raise ValueError("Regex exceeded allowed time") from exc
```

**Verify documentation for the exact version in use** to confirm timeout units, exception types, GIL interaction, and execution paths. This example only illustrates an API supporting timeouts, not a guarantee across all `regex` releases.

Even with timeouts:

- Individual matches may stop at the threshold while concurrent requests still create load.
- Size limits and rate/concurrency controls remain required.
- Complex patterns still need review; timeout is **defense-in-depth**.
- Never swallow timeout exceptions and infinitely retry the same input.
- Process isolation may still be needed for arbitrary rules or critical sandboxes.

## 23. JavaScript `RegExp`: `test` can block the event loop

JavaScript `RegExp.prototype.test` typically runs synchronously. In browsers, a slow regex on the **main thread** freezes the UI; in Node.js, it prevents the **event loop** from serving other requests.

```javascript
// AVOID running ambiguous patterns on long raw inputs on the event loop.
const ambiguous = /^(a+)+$/;
const accepted = ambiguous.test(untrustedText);
```

### No standard per-match deadline on ordinary `RegExp`

Code such as:

```javascript
// This is NOT a way to force regex to stop after 20 ms.
const started = performance.now();
const matched = ambiguous.test(untrustedText);
if (performance.now() - started > 20) {
  throw new Error("Too slow");
}
```

only detects slowness **after `test` returns**. While it blocks the event loop, `setTimeout` callbacks cannot run until the thread frees up.

### Defenses

1. Safe patterns or linear-time parsers for simple fields.
2. Input length caps **before** calling `test`/`exec`/`replace`.
3. Never compile raw user patterns unnecessarily.
4. If arbitrary regex features exist, use isolated **Workers/worker threads** with parent watchdogs and resource limits.
5. Limit concurrency and matching loops.
6. Run controlled benchmarks on the actual V8/browser version.
7. Never treat client disconnects or Promise timeouts as proof worker CPU stopped.

## 24. Browser Worker: isolating synchronous regex from the main UI

A two-part example solely illustrating **watchdog architecture**.

**`regex-worker.js`:**

```javascript
self.onmessage = (event) => {
  const n = event.data?.n;
  if (!Number.isInteger(n) || n < 1 || n > 14) {
    self.postMessage({ ok: false, error: "INVALID_SIZE" });
    return;
  }

  const pattern = /^(a+)+$/;
  const value = "a".repeat(n) + "!";
  const started = performance.now();
  const matched = pattern.test(value);

  self.postMessage({
    ok: true,
    matched,
    elapsedMs: performance.now() - started
  });
};
```

**Main thread test controller:**

```javascript
function runBoundedRegexProbe(n, deadlineMs = 200) {
  if (!Number.isInteger(n) || n < 1 || n > 14) {
    return Promise.reject(new TypeError("Invalid fixture size"));
  }

  return new Promise((resolve, reject) => {
    const worker = new Worker(
      new URL("./regex-worker.js", import.meta.url),
      { type: "module" }
    );

    let settled = false;
    const timer = setTimeout(() => {
      if (settled) return;
      settled = true;
      worker.terminate();
      reject(new Error("PROBE_TIMEOUT"));
    }, deadlineMs);

    function finish(error, result) {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      worker.terminate();
      if (error) reject(error);
      else resolve(result);
    }

    worker.onmessage = (event) => {
      if (!event.data?.ok) {
        finish(new Error("WORKER_REJECTED"));
      } else {
        finish(null, event.data);
      }
    };
    worker.onerror = () => finish(new Error("WORKER_ERROR"));
    worker.postMessage({ n });
  });
}
```

**Important:** The parent watchdog lives on the main thread separate from the worker. `worker.terminate()` can stop the worker so the UI stays unblocked, yet CPU/memory bounds and termination behavior depend on platform. Never spawn hundreds of concurrent workers; use pools and quotas when products genuinely evaluate user regexes.

This example uses very small `n`. It does not intend heavy load testing and never runs raw user-supplied regexes on the UI thread.

## 25. Node.js `worker_threads`: note worker CPU shares the same machine

In Node.js, `worker_threads` runs JavaScript on separate threads, lowering the risk of synchronous matching blocking the **main event loop**. Parents can set watchdogs and call `worker.terminate()`.

However:

- Workers still consume CPU/memory on the same process/machine.
- Spawning too many workers can still cause overall DoS.
- Worker `resourceLimits` do not replace all OS quotas.
- Certain native/library behaviors may differ from expectations.
- For customer-entered patterns, **process/container isolation** can be stronger than worker threads in the same process.

Hence production requires:

```text
Incoming request
    |
    v
Schema + input cap
    |
    v
Bounded worker queue
    |
    v
Worker isolation + deadline
    |
    v
Result / timeout / cleanup
```

Enforce permissions and quotas per principal/tenant. Prevent any single tenant from flooding jobs to occupy the entire worker pool.

## 26. Java: `Pattern` and `Matcher` lack a universal deadline

Java `java.util.regex.Pattern` and `Matcher` offer powerful features including backreferences and lookarounds; review cost when processing untrusted inputs.

```java
import java.util.regex.Pattern;

public final class SafeIdentifier {
    private static final Pattern ID =
        Pattern.compile("[a-z0-9_-]{1,64}");

    public static boolean isValid(String value) {
        if (value == null || value.length() > 64) {
            return false;
        }
        return ID.matcher(value).matches();
    }
}
```

This function uses a simple grammar, pre-compiled pattern, and input length cap. `Matcher.matches()` requires matching the full string.

### Warning about Future timeouts

Running `matcher.matches()` inside an `ExecutorService` and calling `future.get(50, MILLISECONDS)` **does not guarantee** the underlying regex task actually stops upon `future.cancel(true)`. Java regex matching does not necessarily poll interrupts as expected.

Therefore, when testing high-risk patterns:

- Run in a **separate process** with a parent deadline and kill capability.
- Or use an engine/design with appropriate guarantees.
- Never let a shared thread pool accumulate hung matches.
- Cap input/pattern/count and bound process resources.

Do not promote `Thread.stop` or thread interruption as a safe ReDoS fix.

## 27. Java: JUnit for near-miss strings and limits

A **safe functional** test should cover strings failing only at the end:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

final class SafeIdentifierTest {
    @Test
    void acceptsValidId() {
        assertTrue(SafeIdentifier.isValid("report-481"));
    }

    @Test
    void rejectsNearMissSuffix() {
        assertFalse(SafeIdentifier.isValid("report-481!"));
    }

    @Test
    void rejectsOverlongValueBeforeMatching() {
        assertFalse(SafeIdentifier.isValid("a".repeat(65)));
    }

    @Test
    void rejectsNonAsciiAndNewlines() {
        assertFalse(SafeIdentifier.isValid("đơn-hàng"));
        assertFalse(SafeIdentifier.isValid("report\n481"));
    }
}
```

These tests verify the grammar/boundaries of `SafeIdentifier`; they do not automatically prove every `Pattern` in the app is free of ReDoS.

To test pathological patterns on `java.util.regex`, use a **child-process harness** with capped data, similar to the Python isolation in Section 21. Never rely on `assertTimeoutPreemptively` alone as proof the underlying thread/matcher reliably stops burning CPU in every case.

## 28. .NET: Regex timeouts and NonBacktracking

.NET provides a **match timeout** parameter when creating `Regex` or calling timeout-enabled APIs.

Example:

```csharp
using System;
using System.Text.RegularExpressions;

public static class SafeId
{
    private static readonly Regex IdPattern = new(
        @"\A[a-z0-9_-]{1,64}\z",
        RegexOptions.CultureInvariant,
        TimeSpan.FromMilliseconds(50));

    public static bool IsValid(string? value)
    {
        if (value is null || value.Length > 64)
            return false;

        try
        {
            return IdPattern.IsMatch(value);
        }
        catch (RegexMatchTimeoutException)
        {
            return false;
        }
    }
}
```

**Note:** Timeout here is **defense-in-depth**, not a replacement for input caps. Tight timeouts can cause false negatives on overloaded machines; choose per SLA, verify in target environments, and emit telemetry. Never silently discard timeouts when they may indicate a problem needing investigation.

### `RegexOptions.NonBacktracking`

In supporting modern .NET versions (e.g., .NET 7+), `RegexOptions.NonBacktracking` uses a non-backtracking engine for patterns in its supported subset. It avoids many forms of catastrophic backtracking, yet **does not support every construct** of the default engine—for instance, backreferences and lookarounds are incompatible.

```csharp
var safeRegex = new Regex(
    @"\A[a-z0-9_-]{1,64}\z",
    RegexOptions.NonBacktracking | RegexOptions.CultureInvariant,
    TimeSpan.FromMilliseconds(50));
```

Do not blindly add `NonBacktracking` to complex regexes without testing compilation, match semantics, and behavior on the target .NET version. Keeping patterns business-simple remains best.

## 29. Go `regexp`: engine with linear-time guarantees in input size

Go's standard `regexp` package builds on the RE2 algorithm family and is designed to avoid ambiguous backtracking leading to PCRE-style exponential runtime, for fixed patterns within its supported regex language.

Example:

```go
package validation

import (
    "regexp"
)

var idPattern = regexp.MustCompile("^[a-z0-9_-]{1,64}$")

func IsValidID(value string) bool {
    if len(value) == 0 || len(value) > 64 {
        return false
    }
    return idPattern.MatchString(value)
}
```

**Important limitations:**

- Linear in input for a fixed regex **does not mean zero cost**.
- Many patterns, very long patterns, many captures, large rule counts, or massive match counts still consume resources.
- `len(value)` in Go counts **UTF-8 bytes**, not code points. For ASCII IDs above, this works; other Unicode contracts need appropriate counting.
- RE2-style syntax excludes constructs like backreferences/lookarounds; do not try to emulate them using uncontrolled backtracking regexes.
- When patterns are user-supplied, still limit length, complexity, compile counts, and permissions.

Input-size policies, rate limits, and total-work caps remain necessary.

## 30. Rust `regex` and linear-time engines

Rust's popular `regex` library prioritizes algorithms with guaranteed search time in input size within its supported technical/feature limits, omitting constructs needing unbounded backtracking such as backreferences and lookarounds.

Illustrative example:

```rust
use regex::Regex;

fn valid_id(input: &str) -> bool {
    if input.len() > 64 {
        return false;
    }

    let pattern = Regex::new(r"\A[a-z0-9_-]{1,64}\z")
        .expect("trusted constant regex");
    pattern.is_match(input)
}
```

In production, compile the regex **once** and reuse it rather than calling `Regex::new` per request. The example above focuses on syntax rather than object lifecycle optimization.

With linear-time engines, concerns still remain around:

- Compilation cost.
- Pattern and automaton size.
- Memory allocations.
- Match counts and regex rule counts.
- Very long inputs and process resources.
- Unicode semantics and options.

**Conclusion:** Linear-time engines eliminate a major class of ReDoS, yet **do not exempt you from resource budgets**.

## 31. PCRE/PCRE2: internal limits and caller responsibilities

Engines in the PCRE/PCRE2 family offer rich features like lookarounds, backreferences, and backtracking. They provide configurable **resource limits** per version/binding, such as match limits, depth limits, or heap limits.

Distinguish carefully:

- **Match limits** bound engine-counted steps or work units, **not real wall-clock deadlines**.
- **Depth limits** tune a specific form of internal processing depth, not input size caps.
- API names, values, and units differ across PCRE, PCRE2, and language bindings.
- JIT compilation and optimizations can alter observed behavior.
- Failure codes must be handled as **controlled rejections**, never infinite retries.

If a system uses PHP `preg_match`, a libpcre wrapper, or a PCRE-backed runtime, verify **the exact version, options, limits, and error handling**. Never assume "PHP already has a backtracking limit" means no pattern/input can cause slowdowns.

### Defense ordering

1. Rewrite patterns or use appropriate parsers.
2. Bound input/pattern sizes and total matches.
3. Configure engine match/depth/heap limits.
4. Isolate broad-privilege rules; enforce external deadlines.
5. Test with small pathological corpora and monitor.
6. Safely stop/deny on quota exceedance.

## 32. Fuzzing: generating near-matches, not just random bytes

**Fuzzing** generates diverse inputs to uncover bugs or under-tested paths. For ReDoS, a fuzzer emitting purely random bytes will mostly **fail early**, missing near-misses.

Guide generators toward the **pattern's grammar**:

- Generate valid prefixes accepted by the pattern.
- Repeat tokens or segments with overlapping alternatives.
- Alter trailing delimiters or suffixes so full match fails.
- Generate bounded ascending lengths.
- Insert one invalid character at the start, middle, or end.
- Exercise relevant Unicode/whitespace/normalization groups.
- Vary flags and match APIs if the product supports multiple modes.
- For parser chains, test inputs after URL decoding/normalization.

Illustrative guided generator:

```python
def generate_near_misses():
    for n in (2, 4, 6, 8, 10, 12):
        yield "a" * n + "!"   # Fails at suffix.
        yield "!" + "a" * n   # Fails at prefix.
        yield "a" * n         # Matching case.
```

**Not every one of these inputs will cause slowdown**, nor should you force them to. They serve as a **corpus** to catch algorithmic shifts when patterns or engines change.

A safe fuzzer enforces max examples, max size, max wall time, process/container quotas, and immediate halt upon hitting a timeout.

## 33. Property-based testing with Hypothesis

In Python, `Hypothesis` can generate inputs within a small range. Example testing **a simple ID validator** rather than running an unisolated ambiguous pattern:

```python
import re

from hypothesis import given, settings
from hypothesis import strategies as st

SAFE_ID = re.compile(r"[a-z0-9_-]{1,64}", re.ASCII)

def is_valid_id(value: object) -> bool:
    return (
        isinstance(value, str)
        and len(value) <= 64
        and SAFE_ID.fullmatch(value) is not None
    )

@given(st.text(min_size=0, max_size=80))
@settings(max_examples=100)
def test_validator_agrees_with_contract(value: str) -> None:
    actual = is_valid_id(value)

    expected = (
        1 <= len(value) <= 64
        and all(
            ch in "abcdefghijklmnopqrstuvwxyz0123456789_-"
            for ch in value
        )
    )
    assert actual == expected
```

This test compares the validator against **a simple non-regex oracle**. It checks correctness and catches Unicode/whitespace discrepancies rather than proving linear runtime.

### Property tests for pathological inputs

To fuzz a suspect pattern, invoke an **isolated probe** with a deadline as in Section 21. Never feed unboundedly sized inputs directly into a raw backtracking regex in the test runner process: test frameworks measuring time after the call finishes cannot guarantee halting native/synchronous matching.

Record seeds/corpora of timing-out inputs, without auto-scaling payloads or replaying heavy payloads on every PR.

## 34. Differential testing: comparing against parsers or other engines

**Differential testing** can compare:

- Old regex vs. rewritten regex.
- Regex validator vs. parser/type-based implementation.
- Backtracking engine vs. linear-time engine **when patterns belong to a shared subset**.
- Old vs. new runtime versions.
- Input normalization before vs. after a change.

Example where business permits only 1–64-character lowercase ASCII IDs:

```python
def is_valid_id_without_regex(value: object) -> bool:
    allowed = set("abcdefghijklmnopqrstuvwxyz0123456789_-")
    return (
        isinstance(value, str)
        and 1 <= len(value) <= 64
        and all(ch in allowed for ch in value)
    )
```

Compare outputs across a multi-group corpus. When discrepancies arise, never blindly pick the "faster" engine; investigate what **the true input acceptance contract** is.

**Never treat another engine's output as an absolute oracle** when lookarounds, captures, Unicode casefolding, or anchors differ in semantics. Compare only when a shared grammar is clearly defined.

## 35. Safe benchmarking: measuring trends without hanging CI

A result table can report:

| n | Pattern/engine | Median match time | Result | Status |
| --- | --- | --- | --- | --- |
| 4 | `pattern-A` / runtime X | Per measurement | reject | pass |
| 6 | `pattern-A` / runtime X | Per measurement | reject | pass |
| 8 | `pattern-A` / runtime X | Per measurement | reject | pass |
| 10 | `pattern-A` / runtime X | Per measurement | reject | pass |
| 12 | `pattern-A` / runtime X | Per measurement | reject | pass |
| 14 | `pattern-A` / runtime X | Per measurement | reject/timeout | investigate |

**This table is only a reporting template; no synthetic timings are assumed.** When populating real numbers, record engine/version, CPU, sample inputs, timeout policies, warmup, and trial counts.

### Look at the slope, not just a single data point

If input grows linearly while runtime accelerates faster and faster, that is a warning sign. However:

- At very small n, JIT/clock overhead can dominate.
- For ultra-short tests, timer resolution and CPU noise easily produce spurious ratios.
- At overly large n, self-DoS risk rises.
- A handful of points cannot distinguish exact `O(n²)` from `O(2^n)`.

Combine **static reasoning, bounded measurements, and behavioral tests**. Upon spotting catastrophic patterns, **fix the pattern first** instead of trying to prove just how slowly it can run.

## 36. Choosing CI thresholds: absolute, relative, and deadlines

No single timing threshold suits every project.

Options include:

- **Hard deadline:** child test is killed if total duration exceeds cap.
- **Absolute budget:** for a fixed input size, match time stays under a benchmarked threshold on a dedicated runner.
- **Relative trend:** compare ascending lengths in low-noise environments.
- **Work budget:** input count × regex count × max size.
- **SLA:** overall request/job latency stays within budget.

**Avoid brittle tests** such as "every regex always finishes under 1ms on every CI machine" because shared builds, JIT, and clock jitter cause random failures.

### Suggested regression policy

1. Keep the PR CI pathological corpus **small and fixed**.
2. Test on a pinned engine/version.
3. Use isolation/deadlines so tests never hang indefinitely.
4. Archive metrics as CI artifacts rather than gating solely on narrow timing ratios.
5. Maintain separate benchmark profiles on stable runners for major regex changes.
6. Re-run the corpus on runtime/library upgrades since engine optimizations change.
7. Treat timeouts or abnormal slopes as **security regressions needing review**.
8. Never run heavy load trials on shared environments.

## 37. Static analysis helps prioritize, not deliver final proof

Code analysis tools can flag:

- Nested quantifiers.
- Overlapping alternatives/repetitions.
- Regexes compiled from external data.
- Regexes operating on unboundedly long strings.
- Code paths using `search` or global replace with complex patterns.
- User-configured regexes.
- Library call paths using regexes implicitly.

SAST, CodeQL, Semgrep, or regex complexity analyzers can help depending on language and rulesets.

**Limitations:**

- Static analysis has false positives.
- Simple-looking patterns can still misbehave on specific engines/inputs.
- Nested patterns may be optimized by an engine or tightly bounded by narrow schemas.
- Tools may miss user input caps, business validation, or request rates without full data-flow tracking.
- Regexes inside dependencies may escape source-level rules.

Combined workflow: **inventory → static triage → bounded testing → rewrite/engine choice → CI regression**.

## 38. Testing the "reject before match" property

A useful safety invariant is **over-limit inputs are rejected before executing the regex**.

Python example:

```python
import re

MAX_NAME_CHARS = 64
NAME_PATTERN = re.compile(r"[a-z0-9_-]{1,64}", re.ASCII)

def validate_name(raw: object) -> bool:
    if not isinstance(raw, str):
        return False
    if not 1 <= len(raw) <= MAX_NAME_CHARS:
        return False
    return NAME_PATTERN.fullmatch(raw) is not None
```

Unit tests:

```python
def test_long_input_rejected():
    assert not validate_name("a" * 65)

def test_near_miss_suffix_rejected():
    assert not validate_name("a" * 63 + "!")

def test_unicode_and_newline_rejected():
    assert not validate_name("à")
    assert not validate_name("a\nb")

def test_valid_boundary_accepted():
    assert validate_name("a" * 64)
```

Here the regex itself is simple and internally length-bounded, yet **upfront type/size checks** make the policy explicit and skip costlier downstream work.

**Never treat input caps as an excuse for catastrophic patterns**: on highly ambiguous patterns, even strings inside moderate limits can burn excessive resources. Choosing safe patterns/engines remains primary.

## 39. Testing the real API, not only the regex helper

An application may have a safe helper yet invoke patterns downstream of transformations:

```text
POST /import
  ↓
Decompress
  ↓
Parse JSON/XML
  ↓
Normalize fields
  ↓
Validate each field with regex
  ↓
Persist and emit audit
```

Bugs that can surface:

- Size cap enforced on compressed bytes while decompressed fields grow huge.
- Single field bounded yet arrays contain tens of thousands of fields.
- Regex executed repeatedly across multiple middlewares.
- One service uses `fullmatch` while another uses `search`.
- One library version still runs an old pattern.
- Payloads get cached and re-processed by workers after validation policies changed.

**Integration tests** must traverse actual decoding, schema, and validation steps; verify response times/quotas and rollback/cancellation on rejection.

Use safe fixtures, isolated test servers, and rate limits. Never send heavy pathological tests to production or third-party services.

## 40. Multi-tenant fairness and total matching cost

An API might allow each user up to 100 search rules and 1,000 text items. Even if every individual match runs fast, total work can be large:

```text
rules × items × average input length
```

**Principles:**

- Limit rule counts and item counts per request.
- Cap each field's length post-normalization.
- Limit regex compilations/pattern updates.
- Enforce per-tenant/principal concurrency quotas.
- Rate-limit APIs and batch jobs.
- Use queues/cancellation for expensive work.
- Prevent one tenant from starving the worker pool.
- Track total CPU/latency by pattern ID and endpoint, never by raw user payload.

This applies even with linear-time Go/Rust regexes. **Linear algorithms can still cause DoS under unbounded input volume.**

## 41. Hidden regex paths in frameworks and libraries

Not all ReDoS stems from explicit `re.compile` or `new RegExp` lines. Libraries can invoke regexes in:

- URL routing, slug validation, input masks.
- Markdown/HTML processing and syntax highlighting.
- Email/phone/date validation.
- Header/log parsing.
- CSV/text splitting.
- Template filters and text transforms.
- Search/highlighting.
- Data imports and background jobs.
- Filename parsing and command-output matching.
- Open-source dependencies or user-defined rules.

### Practical inventory approach

1. Search for regex APIs in application code and critical dependencies.
2. Inspect sites receiving untrusted text or untrusted patterns.
3. Identify the library's exact engine/flags/version.
4. Look for boundary caps and repeated matching loops.
5. Check security advisories when upgrading dependencies.
6. Write integration tests against the library's public API, not isolated regex snippets.
7. Monitor latency on long inputs or missing-delimiter strings.
8. When internal dependency regexes cannot be patched directly, apply size/time/concurrency caps and prioritize upgrading the library.

**Do not guess blindly that every dependency has ReDoS.** Trace concrete data paths and test systematically.

## 42. Case study: slugs and labels in a learning platform

Suppose a system lets users create documents with user-supplied `slug`, `displayLabel`, and `searchQuery`.

### Initial design

A validator used:

```regex
^([a-z0-9_-]+)+$
```

on `slug`. It contains ambiguous nested repetition. The API did not bound field size beforehand. A request ending with one invalid character could keep a backtracking engine busy for a long time.

### New design

1. **Schema:** `slug` is lowercase ASCII letters, digits, underscores, hyphens; length 1–64.
2. **Pattern:** use simple grammar `[a-z0-9_-]{1,64}` with `fullmatch`.
3. **Input cap:** verify type and length after parsing, prior to regex.
4. **Label:** if display-only, skip complex regex; cap length and apply HTML-sink output encoding.
5. **Search query:** treat as literal text; disallow raw `RegExp` except in a separately authorized/guarded feature.
6. **Batch import:** cap record counts, total bytes, and concurrency.
7. **Worker:** revalidate stored data before processing rather than trusting DB contents.
8. **Telemetry:** record `pattern_id`, bucketed input length, duration, and outcome without logging sensitive raw inputs.
9. **Tests:** valid boundaries, near-misses, Unicode, newlines, overlong inputs, many items, and CI regressions.
10. **Rollout:** compare old/new grammars on business corpora and check for false negatives before releasing.

Python example:

```python
import re

SLUG = re.compile(r"[a-z0-9_-]{1,64}", re.ASCII)

def validate_slug(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("Slug must be a string")
    if not 1 <= len(value) <= 64:
        raise ValueError("Invalid slug length")
    if SLUG.fullmatch(value) is None:
        raise ValueError("Slug outside grammar")
    return value
```

**Never merely swap in another regex and declare victory**: also account for total cost, request rates, permissions, and runtime-specific tests.

## 43. Strategy decision diagram for regex on untrusted input

```mermaid
flowchart TD
    A[Need to validate input string] --> B{Is regex needed?}
    B -->|No| C[Parser / enum / token checker]
    B -->|Yes| D{Who defines the pattern?}
    D -->|Application| E[Rewrite simple grammar]
    D -->|User| F[Restricted engine / sandbox + quotas]
    E --> G[Input cap + fullmatch]
    F --> G
    G --> H[Static review + pathological corpus]
    H --> I[Isolation + deadline tests]
    I --> J[CI + production metrics]
    J --> K{Budget exceeded?}
    K -->|Yes| L[Reject/fix pattern; do not scale test input]
    K -->|No| M[Release with monitoring]
```

A sound sequence: **remove unnecessary regex → reduce ambiguity → bound input/work → test on the real engine → monitor**. Timeouts and sandboxes are supplemental defenses, never excuses to keep catastrophic backtracking patterns.

## 44. Telemetry when a regex runs abnormally slow

At runtime, collect:

- Constant `pattern_id` or rule hash/version; avoid logging raw user patterns containing secrets.
- Endpoint/job type executing.
- `input_length_bucket`, without needing raw input.
- `match_duration_ms`.
- `outcome`: matched, not_matched, timed_out, rejected_by_limit.
- Match counts and total request work budget.
- Worker queue depth, CPU utilization, timeout counts.
- Tenant/principal ID from auth context for fairness tracking.
- Deployed engine/runtime/library version.

### Avoid creating new weaknesses via logging

Do not log entire pathological payloads, as they can carry PII, secrets, newlines, or log-injection payloads. Use **structured logging** with typed fields and length buckets; log contents only when strictly needed, authorized, and redacted.

**Never let users supply `pattern_id`/`duration_ms` to forge monitoring signals.** Fields must be populated by the application/monitoring layer.

## 45. Code review questions for a suspect regex

For every regex applied to low-trust data, ask:

1. **What business problem does the pattern solve?** Is regex actually needed?
2. **Who controls the pattern and flags?** User, admin, config, or developer?
3. **Who controls the input?** Request, webhook, stored data, document, log, or AI tool?
4. **Which API?** Full match, partial search, find-all, replace, split, or global regex?
5. **Which engine and version?** Backtracking or automata with guarantees?
6. **Are there nested repeats, overlapping alternatives, or ambiguous wildcards?**
7. **Is there a prefix/near-miss causing late match failure?**
8. **Are there many starting offsets in unanchored searches?**
9. **Does the input size cap run before the actual regex?**
10. **Are field counts, match counts, rule counts, and output sizes bounded?**
11. **Are real timeouts and isolation enforced on risky paths?**
12. **Are small-n pathological corpora tested with expected outcomes?**
13. **Are warmups/benchmarks reliable, avoiding flawed wall-clock timing?**
14. **Are regressions checked on engine/library upgrades?**
15. **Are auth contexts/tenant quotas enforced on custom regex features?**
16. **Do timeouts/invalid inputs fail closed without retry loops?**
17. **Are durations/outcomes logged safely without raw payloads?**
18. **Do inputs pass through multiple chained parsers/normalizers/regex calls?**

If you cannot answer the engine, input cap, and actual matching API, you lack sufficient basis to declare the regex safe against ReDoS.

## 46. Pathological input test matrix

| Case | Test type | Expected outcome |
| --- | --- | --- |
| Empty string | Correctness | Accepted/rejected per grammar |
| Short valid string | Correctness | Passes accurately |
| Fails at first character | Correctness | Rejected |
| Fails only at last character | Near-miss | Rejected within budget |
| Token repeated 4–14 times | Bounded complexity | Does not hang runner |
| Dangerous nested repetition | Isolated regression | Times out/reviewed if over budget |
| Overlapping alternatives | Isolated regression | Stays within budget or rewritten |
| Unanchored search missing suffix | Bounded search | No abnormal cost |
| Input at exact max length | Boundary | Accurate result |
| Input over max length | Early rejection | Rejected before regex |
| Many short fields in array | Total work | Item count capped |
| Unicode combining marks | Unicode semantics | Matches contract |
| Emojis / surrogate pairs | Length handling | Code-unit/code-point bounds enforced |
| `\r`, `\n`, tab | Field semantics | Rejected or handled per data type |
| Mixed-case + casefold flag | Engine behavior | Accurate result |
| Client-supplied pattern source | Pattern policy | No raw compile if unauthorized |
| Runtime version change | Compatibility | Results/cost do not regress |
| AbortSignal/Promise timeout | JS behavior | Never assumed to interrupt sync regex |
| Worker/process timeout | Isolation | Child stopped, resources cleaned up |
| .NET Regex timeout | Engine-specific | Catches exception, fails closed |
| `RegexOptions.NonBacktracking` unsupported construct | Compilation | Fails explicitly; no silent fallback |
| Go/Rust regex on long input | Resource limits | Size/work quotas still enforced |
| DB-stored value | Second-order | Revalidated at sink |
| Multi-tenant worker pool | Fairness | Queues/concurrency do not starve |
| Error log with raw input | Logging | No PII leaks or log forging |
| CI on slower runners | Test robustness | Hard deadlines enforced, no hangs |
| SIEM dashboard consuming results | Downstream | Never interprets data as code |

**Note:** A "timeout" row **flags an issue to fix**; it never means "the app is safe" merely because the test eventually halted. Release gates should require valid patterns to stay within budget with no signs of catastrophic growth.

## 47. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Regex takes no user code, so it can't be attacked." | User-controlled input can still trigger ReDoS on fixed patterns. |
| "Testing valid inputs and short invalid ones is enough." | Bounded long near-misses and benchmarks are needed. |
| "Only nested quantifiers cause problems." | Overlapping alternatives, unanchored searches, and other shapes also merit review. |
| "Having `.*` guarantees exponential behavior." | Must evaluate grammar, engine, API, and inputs. |
| "All regexes run identically everywhere." | Engines/flags/versions differ in algorithms and semantics. |
| "Measuring elapsed time post-match acts as a timeout." | If matching hangs, trailing measurement code never executes. |
| "`Promise.race` or HTTP timeouts stop synchronous RegExp." | Does not guarantee halting CPU work on the event loop. |
| "`Future.cancel(true)` reliably stops Java regex." | Regex threads do not necessarily honor interruption. |
| "Length-capped patterns cannot cause DoS." | With high ambiguity, even within-cap lengths can be costly; also total work matters. |
| "Linear Go/Rust regexes need no limits." | Input, compilation, memory, and repeated matching still apply. |
| "Escaped inputs eliminate ReDoS." | Escaping literals does not fix ambiguous fixed patterns. |
| "One fast test proves linear Big-O." | Static reasoning, corpora, and engine-specific evidence are needed. |
| "Scaling n until timeout is the only reliable check." | Risks self-DoS; use small n, deadlines, and stop early. |
| "Property-based testing automatically finds near-misses." | Fuzzers need grammar-aware generators. |
| "Swapping engines needs no functional regressions." | Features/Unicode/anchors can differ. |
| "Timeouts are enough—no need to fix the regex." | Timeouts only contain blast radius, not root causes. |
| "Only defend HTTP endpoints against ReDoS." | Stored data, jobs, imports, and third-party libraries also call regexes. |
| "Logging slow inputs for debugging is harmless." | Can leak data and enable log injection; use structured telemetry. |

## 48. Pre-release safety testing checklist

- [ ] Identified every regex on untrusted data paths?
- [ ] Identified actual pattern source, flags, engine/version, and match API?
- [ ] Confirmed regex is genuinely required instead of parsers/enums/token checkers?
- [ ] Reviewed nested repetitions, overlaps, wildcards, and unanchored searches?
- [ ] Built a near-miss corpus with late-failing samples?
- [ ] Included valid/invalid/boundary/Unicode/control-char tests?
- [ ] Bounded input length post-parse/normalize and prior to regex?
- [ ] Bounded input field counts, regex rule counts, and match counts?
- [ ] Blocked raw user patterns or applied restricted engines/sandboxes if needed?
- [ ] Evaluated the **exact** production engine, flags, and match mode?
- [ ] Used monotonic clocks for timing and recorded environment details?
- [ ] Enforced process/worker isolation with watchdogs for high-risk tests?
- [ ] Avoided relying on Promise/asyncio/Future cancellation to stop sync regexes?
- [ ] Set deadlines, memory/CPU quotas, and max n for harnesses?
- [ ] Halted tests immediately upon timeout rather than scaling payloads?
- [ ] Separated match time from compile/startup overhead?
- [ ] Tested engine behavior on invalid patterns or unsupported features?
- [ ] Tested total work budgets, concurrency, and per-tenant fairness?
- [ ] Handled timeouts safely: fail closed, clean up, no infinite retries?
- [ ] Maintained regression corpora across runtime/dependency updates?
- [ ] Combined SAST/static review with behavioral tests rather than trusting one alone?
- [ ] Added integration tests on real APIs/jobs post-decoding and normalization?
- [ ] Monitored latency, timeout rates, worker occupancy, and dropped jobs?
- [ ] Used structured logging without storing sensitive raw payloads?
- [ ] Defined release criteria not reliant on raw millisecond numbers from dev laptops?
- [ ] Re-tested accepted and rejected input sets whenever regexes were edited?

## 49. Key takeaways

**Testing pathological inputs** means exercising string shapes that force regexes to weigh vast numbers of matching paths, especially **nearly matching yet failing late**. These cases uncover **catastrophic and super-linear backtracking** missed by ordinary functional unit tests.

A reliable workflow:

1. **Locate exact boundaries:** user inputs, patterns, flags, engines, and match call sites.
2. **Build controlled corpora:** valid, fail-early, near-miss, boundary, and Unicode inputs; small lengths with explicit ceilings.
3. **Measure without gambling:** monotonic timing, multiple runs, paired with static analysis; use process/worker isolation and hard deadlines.
4. **Fix the root cause:** simplify grammars, eliminate ambiguous repetitions, and use typed validators/parsers or suitable linear-time engines.
5. **Cap total cost:** input lengths, rule counts, matches, concurrency, and tenant fairness quotas.
6. **Sustain defenses:** unit/integration/CI regressions and structured latency/timeout telemetry without leaking data.

**Core invariant:** **External data strings must never force a regex interpreter to perform disproportionate work or exceed approved system resource budgets.** Discovering that must happen in isolated tests, never by generating unbounded load against live user-facing environments.
