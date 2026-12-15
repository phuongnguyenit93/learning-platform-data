# Regex timeout: bounding match execution time to reduce ReDoS risk

## 1. What is a regex timeout and what problem does it solve?

A **regex timeout** is a time limit placed on compiling or matching a regular expression to stop a regex operation from running beyond its permitted resource budget. In systems accepting untrusted inputs, a timeout can serve as a defense layer against **Regular Expression Denial of Service (ReDoS)**: a pattern or input string causing the regex engine to consume CPU for far too long.

However, the critical security question is not merely **"after how many seconds does the request return?"**, but **"once the deadline expires, does the regex actually stop consuming CPU and resources?"**.

Example:

~~~text
HTTP request
  -> Backend reads pattern and text
  -> Regex engine begins matching
  -> HTTP gateway returns timeout to client
  -> Regex engine keeps running inside the process
~~~

In this situation, **an HTTP timeout does not protect against ReDoS**: the user sees an error, yet CPU-heavy work can continue running, occupying workers or the event loop and impacting other requests.

A sound design distinguishes:

1. **Bounding algorithmic cost**: avoid patterns with catastrophic backtracking; consider engines with suitable complexity guarantees.
2. **Bounding data and scope**: pattern length, text length, records scanned, output size, concurrency.
3. **Real deadlines/cancellation**: upon expiration, have a mechanism that **halts the matcher** or **terminates the isolated process running the matcher**.
4. **Monitoring and authorization**: process only data within tenant/ACL scope and measure metrics for duration, timeouts, and queues.

The **"Regex timeout"** lesson belongs to the **"Regex and ReDoS"** chapter of module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. The module examines injection when untrusted data is interpreted as queries, commands, or executable syntax, including SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection. With regex, data can influence **pattern syntax** or **matching complexity**; a trustworthy time limit must be enforced properly inside the regex engine and execution environment.

### Learning objectives

After this lesson, you can:

- Explain ReDoS and the difference between an **HTTP-layer timeout** and a **matcher timeout**.
- Distinguish deadlines, timeouts, cancellation, termination, and CPU limits.
- Know when **Python `re`, JavaScript `RegExp`, or Java `Pattern`** fail to provide reliable timeouts via default APIs.
- Apply timeouts properly in supporting runtimes, such as .NET Regex or Python's `regex` library, with awareness of their limits.
- Design an **isolated worker process** and termination mechanism when an engine lacks cancellation support.
- Understand the role of RE2, Rust regex, and engines that avoid catastrophic backtracking.
- Bound the entire operation, not just a single `match()` call.
- Write safe timeout tests **without trying to hang CI or production**.

## 2. How does ReDoS happen?

Some regex engines use a **backtracking** algorithm to try possible matching paths. If a pattern has many overlapping choices, the engine may try vast numbers of ways to partition the same input segment before concluding **no match**.

Classic example:

~~~text
(a+)+$
~~~

With certain backtracking engines, this pattern can generate huge numbers of options on a string of many `a` characters followed by a trailing character that forces matching to fail.

**Short, harmless** sample input for visual inspection:

~~~text
aaaa!
~~~

There is no need to run long inputs to grasp the mechanism. The key point is that **the number of branches tried can surge rapidly with length**, even when the pattern is only a few characters long.

### 2.1. Who controls the regex?

Three distinct scenarios exist:

| Pattern | Text/haystack | Risk |
| --- | --- | --- |
| Developer-fixed | User-submitted | Bad pattern can have ReDoS triggered by long/near-match text |
| User-written | System-held | Users can supply high-complexity patterns |
| User-written | User-chosen or large data | Compounded risk across pattern, input, and match count |

Therefore, **banning user-written patterns is not enough to prevent all ReDoS**. Literal regexes in source code still require complexity reviews.

### 2.2. Impact is typically denial of service

- A thread or process consumes CPU for a long duration.
- The Node.js event loop gets blocked by a synchronous regex call.
- Thread pools or worker pools become saturated.
- Request/job queues grow, triggering cascading timeouts across layers.
- CPU/memory contention occurs across tenants.
- A scheduled job using a DB-stored regex can cause recurring incidents.

ReDoS **does not necessarily execute arbitrary code**, yet it can degrade system availability and waste resources.

## 3. Four timeout levels that must not be equated

A system can have several distinct timers:

| Level | What ends? | Does the regex definitely stop? |
| --- | --- | --- |
| HTTP client timeout | Client stops waiting | **No** |
| API gateway/reverse proxy timeout | Gateway returns an error or closes connection | **No** |
| Request handler deadline | Request logic stops waiting if signal-compliant | **Not by default** |
| Engine-supported matcher timeout | Engine proactively aborts match via its own mechanism | Usually effective; verify contract/version |
| Worker/process termination | Isolated process running matcher is stopped | Stronger enforcement, yet requires verifying cleanup |
| OS/container CPU/memory quota | Limits resources in the runtime environment | Shrinks blast radius; **not synonymous with a deadline** |

**"Wait time expired" does not equal "work stopped".** For ReDoS, you must know whether a timeout genuinely **cuts off CPU work** or merely stops the caller from waiting for a result.

### 3.1. Matcher-level timeout

Some libraries allow:

~~~text
match(pattern, text, timeout = 100 ms)
~~~

When the engine checks a time budget during matching, it can abort or throw an exception. This is generally a better layer than HTTP request timeouts alone, yet guarantees on **wall-clock precision**, cancellation, and compilation **depend on the engine**.

### 3.2. Whole-operation deadline

A search request across 10,000 records may invoke the regex matcher 10,000 times. If each call is allowed 100 ms, worst-case total budget can become enormous.

Therefore, enforce a **deadline for the entire operation**, covering queue wait, compilation, record enumeration, matching, capture collection, and output serialization.

### 3.3. CPU quotas do not replace wall-clock deadlines

A CPU-throttled worker may use **less CPU per second**, yet still run indefinitely. Conversely, a wall-clock timeout without concurrency caps lets many workers burn CPU simultaneously during the allowed window.

Defense requires **controlling time, CPU/memory, and concurrent task counts together**.

## 4. Timing model of a regex operation

A processing flow breaks down into:

~~~text
request parse
  -> authenticate + authorize
  -> validate regex request schema
  -> queue wait
  -> compile pattern
  -> fetch eligible records
  -> match on each record
  -> collect bounded results
  -> serialize + send response
~~~

Total cost can be modeled as:

\[
T_{\text{total}}
= T_{\text{parse}}
+ T_{\text{queue}}
+ T_{\text{compile}}
+ \sum_{i=1}^{N} T_{\text{match},i}
+ T_{\text{output}}.
\]

Here `N` is the number of scanned records. A timeout applied only to **a single `T_match,i`** will not protect the entire operation chain.

### 4.1. Example total budget

Suppose an internal API chooses:

- Total operation deadline: **2 seconds**.
- Max pattern: **512 bytes**.
- Input per record: **4 KiB**.
- Max records scanned: **1,000**.
- Max results: **50**.
- Finite number of concurrent regex jobs per tenant.

These are **illustrative values**, not universal standards for every application. Appropriate thresholds depend on SLOs, dataset size, engine type, and controlled benchmarks. These limits **complement each other** and do not replace complexity reviews.

### 4.2. Propagating deadlines across steps

An operation with 150 ms of remaining budget must not grant **a fresh 500 ms timeout** to each subsequent record. Compute **remaining budget** against a monotonic baseline, or pass deadline tokens/contexts to supporting steps.

Do not rely solely on wall-clock timestamps vulnerable to clock adjustments/NTP to measure elapsed intervals; use your runtime's **monotonic clock** for local duration/deadline calculations.

## 5. First principle: avoid regex when unnecessary

If users only want to find a literal string, there is no need to compile input into a regex:

~~~python
def title_contains(title: str, needle: str) -> bool:
    if type(title) is not str or len(title) > 2000:
        raise ValueError("Invalid title")
    if type(needle) is not str or not (1 <= len(needle) <= 80):
        raise ValueError("Invalid search term")

    return needle in title
~~~

Similarly, use `==`, `startswith`, `endswith`, enums, or typed filters when appropriate. String operations still have cost and require data/scan limits, yet avoid **user-controlled regex grammar** and many catastrophic backtracking pitfalls.

### 5.1. Regex injection and ReDoS are two distinct boundaries

- **Regex injection:** user text is interpreted as regex operators even though the API only needs a literal.
- **ReDoS:** a pattern/input triggers excessive complexity.
- **Regex timeout:** a task bound; it **does not fix semantic injection** and does not decide who may read data.

For instance, if a user enters `.*` into a "find exact filename" API, a timeout may complete right on schedule while results still **match every filename**. Fix the **input-to-pattern boundary**, not just timeouts.

### 5.2. Escaping when literals must go into a regex pattern

Python `re.escape`, Java `Pattern.quote`, or JavaScript `RegExp.escape` (on supporting runtimes) serve to **escape literal text inside pattern source**. Yet escaping does not prove **the surrounding fixed pattern lacks ReDoS**, nor does it replace output limits.

When only literal search is needed, **omitting regex** is usually simplest and easiest to audit.

## 6. Why do short patterns still need timeouts or complexity policies?

Constructs worth reviewing:

~~~text
(a+)+$
(a|aa)+$
([a-z]+)*$
~~~

These are examples of **nested repetitions or overlapping alternatives** that can incur high cost in certain backtracking engines and input classes.

However:

- Not every regex with `+` or `*` is dangerous.
- Not every engine uses backtracking.
- Some engines apply optimizations and fallbacks altering performance.
- Safety cannot be concluded from pattern length alone.
- Substring denylists like "ban `(a+)+`" do not cover all ambiguous patterns.

**Sustainable defense:** use an engine with suitable complexity traits, restrict syntax/cost, and enforce deadlines with real cancellation.

### 6.1. Anchors aid semantics, not every pattern

Adding `^` and `$` can reduce tried positions or clarify full matching. Yet if backtracking happens **inside** the pattern, anchors do not necessarily prevent exponential search.

### 6.2. A simpler pattern

If the requirement is "consists solely of one or more `a` characters", the pattern:

~~~text
^a+$
~~~

is simpler than nested repeats. For real validators, use a **full-match API**, input length caps, and Unicode semantics matching the business contract.

## 7. Regex engines have vastly different characteristics

| Runtime/engine | Backtracking / complexity | Timeouts and notes |
| --- | --- | --- |
| Python stdlib `re` | Backtracking on many constructs | No standard universal timeout parameter per `search`/`fullmatch` |
| Python third-party `regex` | Rich extended features, backtracking | Offers `timeout` API on matching ops; check version/semantics |
| JavaScript `RegExp` | Engine and pattern depend on runtime | No standard synchronous timeout API on `test`/`exec` |
| Java `Pattern` | Backtracking on many patterns | No standard matcher timeout; thread interrupts not guaranteed |
| .NET `System.Text.RegularExpressions` | Backtracking in normal mode | Offers API match timeouts; offers `NonBacktracking` for syntax subset |
| PCRE2 | Backtracking for many constructs | Offers match/depth/heap limits; not a wall-clock deadline by default |
| RE2 | Designed to avoid catastrophic backtracking on supported syntax | Still requires memory/compile/input/output quotas |
| Go `regexp` | RE2-style engine avoiding exponential backtracking | No built-in per-match timeout; ops still burn CPU proportional to input size |
| Rust `regex` crate | Designed for bounded complexity on supported syntax | Still needs pattern size, memory, scan budget controls |
| Regex in database/search services | Determined by product/version | May require statement timeouts, query budgets, and separate engine policies |

This table guides technical evaluation rather than promising behavior across all versions. When deploying, inspect **the API/version docs of the running engine** and test the exact pattern features supported by the product.

## 8. Python stdlib `re`: request timeouts do not stop the matcher

Example:

~~~python
import re

def match_user_pattern(pattern: str, text: str) -> bool:
    return re.search(pattern, text) is not None
~~~

In Python's standard `re`, ordinary `re.search` calls accept no `timeout=0.1` option to abort matching. If a pattern triggers prolonged backtracking, the caller blocks.

### 8.1. Do not assume web framework timeouts suffice

A web server may set a 5-second request timeout. Yet the application has no automatic proof that **an active `re.search` was cancelled** when the client disconnects or the gateway closes the connection. Depending on the process/thread model, CPU work can keep running.

Likewise, do not treat `asyncio.wait_for` around synchronous CPU-bound work as preemption. If regex runs directly on the event loop, the timeout callback may **not even execute until the regex returns**.

### 8.2. Third-party `regex` library with timeout

Python has a third-party package named `regex` offering a timeout API for matching operations (`timeout` parameter in **seconds**, per the library's API).

~~~python
# Must install/verify version of third-party package "regex".
import regex

def search_with_library_timeout(pattern: str, text: str) -> bool:
    if type(pattern) is not str or len(pattern) > 512:
        raise ValueError("Invalid pattern")
    if type(text) is not str or len(text) > 4096:
        raise ValueError("Invalid text")

    try:
        compiled = regex.compile(pattern)
        return compiled.search(text, timeout=0.05) is not None
    except regex.error as exc:
        raise ValueError("Unsupported regex syntax") from exc
    except TimeoutError as exc:
        raise RuntimeError("Regex evaluation deadline exceeded") from exc
~~~

**Important limitations:**

- `0.05` (50 ms) is **illustrative**; it may be too tight under runtime load.
- The timeout on `search` **does not automatically bound all compilation** inside `regex.compile`.
- Exact contracts, exception types, and deadline polling frequency depend on **library version**; test the pinned release.
- A per-search deadline does not replace a **whole-operation deadline** across multiple calls.
- Callbacks/replacements or post-match processing still need separate budgets.
- Never use `regex` as an excuse to skip limits, permissions, or resource isolation on untrusted data.

### 8.3. Prefer suitable engines if a syntax subset is acceptable

If the product only needs a regex subset and predictable cost, consider engines avoiding catastrophic backtracking with appropriate bindings rather than relying solely on backtracking timeouts.

## 9. Python: process isolation when matchers lack reliable cancellation

When potentially CPU-heavy regexes must run, a **process boundary** lets a supervisor **terminate or kill the child process**. This is stronger than merely stopping waiting on a thread running the matcher.

Illustrative example using Python standard library `multiprocessing` and `Pipe`. Each call spawns a fresh process here to demonstrate the mechanics; production typically uses a **supervised isolated pool** rather than spawning per request.

~~~python
import multiprocessing as mp
import re
import time


def _regex_worker(pattern: str, text: str, sender) -> None:
    try:
        result = re.search(pattern, text) is not None
        sender.send(("ok", result))
    except re.error:
        sender.send(("invalid_pattern", False))
    finally:
        sender.close()


def isolated_regex_match(
    pattern: str,
    text: str,
    timeout_seconds: float = 1.0,
) -> bool:
    if type(pattern) is not str or not (1 <= len(pattern) <= 256):
        raise ValueError("Invalid pattern")
    if type(text) is not str or len(text) > 4096:
        raise ValueError("Invalid text")
    if not 0 < timeout_seconds <= 5.0:
        raise ValueError("Invalid timeout")

    ctx = mp.get_context("spawn")
    receiver, sender = ctx.Pipe(duplex=False)
    proc = ctx.Process(
        target=_regex_worker,
        args=(pattern, text, sender),
        daemon=True,
    )

    deadline = time.monotonic() + timeout_seconds

    try:
        proc.start()
        sender.close()  # Parent only uses the receiving end.

        remaining = max(0.0, deadline - time.monotonic())
        if not receiver.poll(remaining):
            raise TimeoutError("Regex worker exceeded deadline")

        kind, matched = receiver.recv()
        if kind != "ok":
            raise ValueError("Invalid regex pattern")
        return bool(matched)
    finally:
        receiver.close()
        if proc.pid is not None:
            proc.join(timeout=0.1)
            if proc.is_alive():
                proc.terminate()
                proc.join(timeout=0.2)
            if proc.is_alive():
                proc.kill()
                proc.join()


if __name__ == "__main__":
    # Test only short patterns and small inputs in a lab environment.
    print(isolated_regex_match(r"^[a-z]+$", "abc"))
~~~

### 9.1. Why is this more reliable than caller-side timeouts?

- Regex runs **in a separate process**, never blocking the main event loop/thread during backtracking.
- The parent holds an independent deadline and can **terminate/kill** a still-running process.
- Pattern/text sizes are bounded before sending to the worker.
- The process starts via `spawn` so the example applies across supporting platforms; execution sits under a `__main__` guard.

### 9.2. Limitations of the sample code

This is a **technical pattern**, not a complete production implementation:

1. `proc.start()`/serialization/process startup carries overhead; the deadline here starts before startup, yet startup itself has no separate preemption.
2. If the worker crashes abruptly, the pipe can raise an error or EOF; production should translate that to an explicit worker error.
3. No OS/container-level **CPU/memory quotas** are applied; a process can still burn resources within the deadline window.
4. No pool size limit, rate limit, queue wait cap, or request cancellation propagation is included.
5. If a process spawns child processes, the entire **process tree** may need termination, not just one PID.
6. Inside web servers with worker processes, design explicit pool/supervisor lifecycles to avoid spawn storms.
7. With Python `spawn`, the worker function must be importable at module top-level, and Windows requires proper guards.
8. Logging/metrics/authorization are omitted; this is not a complete regex service.

**Real guarantees come from a supervisor empowered to kill work and enforce resource controls**, not from a bare `poll(timeout)` call alone.

## 10. JavaScript: Promise.race does not preempt RegExp.test

A misleading timeout wrapper:

~~~javascript
// ANTI-PATTERN: a timeout Promise does not stop synchronous regex.
async function unsafeTimedRegex(pattern, input) {
  const operation = Promise.resolve().then(() =>
    new RegExp(pattern).test(input)
  );

  const timeout = new Promise((_, reject) => {
    setTimeout(() => reject(new Error("Timeout")), 100);
  });

  return Promise.race([operation, timeout]);
}
~~~

When synchronous `RegExp.test` runs long on the **main event loop**, the timeout callback cannot run while the JavaScript thread is busy. `Promise.race` simply picks the first settled promise; it **is not a mechanism to cancel in-flight computation**.

### 10.1. Why is this an architectural bug?

- The request may not return at the intended deadline.
- The event loop stops serving other requests.
- Timer callbacks are delayed until the regex returns.
- Even if the caller discards the result, regex evaluation may have already burned heavy CPU.

**Never advertise an HTTP/Promise timeout as "regex cancelled" when the engine lacks preemption.**

### 10.2. AbortController does not automatically cancel regex

`AbortController` and `AbortSignal` only work with APIs or tasks that **cooperatively observe the signal**. `new RegExp(...).test(...)` accepts no signal to abort mid-run. Wrapping a synchronous call in an `AbortController` changes nothing.

## 11. Node.js: offloading regex to a Worker and terminating it

Untrusted patterns can run off the main event loop via **Worker Threads**. The parent sets a watchdog and calls `worker.terminate()` on deadline expiry. This isolates the main event loop from matching work, yet Worker Threads **still share the process**; for OS/process-level restrictions, process isolation is stronger.

Illustrative file `regex-worker.mjs`:

~~~javascript
import { parentPort, workerData } from "node:worker_threads";

try {
  const re = new RegExp(workerData.pattern, "u");
  const matched = re.test(workerData.text);

  parentPort.postMessage({ ok: true, matched });
} catch {
  parentPort.postMessage({ ok: false, code: "INVALID_REGEX" });
}
~~~

Coordinator file `regex-service.mjs`:

~~~javascript
import { Worker } from "node:worker_threads";

function validateInput(pattern, text) {
  if (typeof pattern !== "string" || pattern.length < 1 ||
      pattern.length > 256 ||
      typeof text !== "string" || text.length > 4096) {
    throw new Error("Invalid regex request");
  }
}

export function regexWithWorkerDeadline(
  pattern,
  text,
  timeoutMs = 500
) {
  validateInput(pattern, text);

  if (!Number.isInteger(timeoutMs) ||
      timeoutMs < 10 || timeoutMs > 5000) {
    throw new Error("Invalid deadline");
  }

  return new Promise((resolve, reject) => {
    const worker = new Worker(
      new URL("./regex-worker.mjs", import.meta.url),
      { workerData: { pattern, text } }
    );

    let finished = false;

    function settle(error, matched) {
      if (finished) return;
      finished = true;
      clearTimeout(timer);

      if (error) reject(error);
      else resolve(matched);
    }

    const timer = setTimeout(() => {
      if (finished) return;
      // Lock terminal state immediately when deadline expires.
      // Late worker messages must not override timeout.
      finished = true;
      clearTimeout(timer);
      // Important: stop computation, do not just reject Promise.
      // terminate() returns a Promise; handle failures in real apps.
      worker.terminate().then(
        () => reject(new Error("REGEX_TIMEOUT")),
        () => reject(new Error("REGEX_WORKER_TERMINATION_FAILED"))
      );
    }, timeoutMs);

    worker.once("message", (result) => {
      if (finished) return;
      if (result?.ok === true) {
        settle(null, result.matched === true);
      } else {
        settle(new Error("INVALID_REGEX"));
      }
    });

    worker.once("error", () => {
      settle(new Error("REGEX_WORKER_FAILED"));
    });

    worker.once("exit", (code) => {
      if (!finished && code !== 0) {
        settle(new Error("REGEX_WORKER_EXITED"));
      }
    });
  });
}
~~~

### 11.1. What to add before real deployment

This illustrative sample is **not a production-ready worker pool**. Address race conditions among timeout, message, exit, termination, and client cancellation—especially when a worker posts a result right as the deadline expires. Production should use a **tested state machine/supervisor** treating timeout as a terminal state immune to late messages.

Missing items:

- Bounded worker pool—never spawn unlimited workers per request.
- Queue wait deadline and maximum queue length.
- Cleanup paths on both success and error; never leak workers or message listeners.
- On timeout, **ensure late success results are never used**.
- CPU/memory limits; use **child processes** or containers where appropriate.
- Never accept raw code/paths from requests as worker script URLs.
- Monitor worker restarts, termination errors, saturation, and shutdown.
- Test on the exact Node.js version and platform.

### 11.2. Why a thread is not the strongest security boundary

Worker threads have separate event loops yet belong to the same process. Certain resource exhaustion or native modules can affect the entire process. Worker `resourceLimits` constrain portions of V8 heap/stack, **not hard limits across all native/external memory**. For heavily untrusted sources or strong fault isolation, run matchers inside **isolated processes/containers with OS quotas**.

### 11.3. Never treat workerData as an arbitrary code path

The worker file must be a deployment-managed literal asset. `pattern` and `text` are passed strictly as **data**, never turned into `eval`/dynamic module source inside the worker.

## 12. Java: Future timeouts do not necessarily interrupt Pattern

Java code such as:

~~~java
// ILLUSTRATES THE ISSUE ONLY, not safe cancellation yet.
Future<Boolean> future = executor.submit(
    () -> Pattern.compile(pattern).matcher(text).find()
);

try {
    return future.get(100, TimeUnit.MILLISECONDS);
} catch (TimeoutException ex) {
    future.cancel(true);
    throw ex;
}
~~~

`future.get(timeout)` bounds how long **the caller waits**. `cancel(true)` attempts interruption, yet an active `java.util.regex.Pattern` evaluation does not necessarily observe interruption promptly enough to halt. The thread may keep burning CPU even after the caller receives `TimeoutException`.

### 12.1. Why is this a problem?

If every new request spawns a `Future` with a CPU-heavy regex that times out, the thread pool can accumulate tasks that never truly stop. Eventually, **every thread is occupied** and the service stops handling new requests.

### 12.2. Defensive approaches

- Where features fit, consider **RE2/J** or another engine avoiding catastrophic backtracking.
- Enforce pattern-feature allowlists and text size limits.
- If external backtracking patterns must run, use a **killable separate process/job** with a watchdog and OS quotas.
- Configure **fixed-size pools, bounded queues, and rate limits**.
- Never use `Thread.stop` or unsafe thread-killing mechanisms to "fix" ReDoS.
- Test shutdown behavior when callers time out or cancel requests.

### 12.3. Compiling/caching regex does not fix complexity

Precompiling or caching `Pattern` reduces repeated compile cost yet does not fix a pattern with terrible complexity. For user-controlled patterns, unbounded caches also cause **memory pressure** and data retention; enforce cache sizes, TTLs, and access policies.

## 13. .NET: Regex match timeout as an explicit API

In .NET, `System.Text.RegularExpressions.Regex` supports passing a timeout directly to matching. C# example:

~~~csharp
using System;
using System.Text.RegularExpressions;

public static class SafeMatcher
{
    public static bool IsMatch(string pattern, string input)
    {
        if (pattern is null || pattern.Length is < 1 or > 256)
            throw new ArgumentException("Invalid regex pattern");

        if (input is null || input.Length > 4096)
            throw new ArgumentException("Invalid text");

        var timeout = TimeSpan.FromMilliseconds(100);
        var regex = new Regex(
            pattern,
            RegexOptions.CultureInvariant,
            timeout
        );

        try
        {
            return regex.IsMatch(input);
        }
        catch (RegexMatchTimeoutException)
        {
            throw new InvalidOperationException(
                "Regex evaluation timed out"
            );
        }
    }
}
~~~

**Key point:** use **the matcher's** timeout API, not merely an HTTP request timeout. Internal deadline checks help prevent excessive backtracking, yet **detection timing is not a hard real-time guarantee**; account for runtime scheduling, compilation time, input size, and the overall operation.

### 13.1. Do not ignore syntax errors

User-entered patterns may be syntactically invalid and throw `ArgumentException` at Regex compilation/construction. Handle as validation error codes without leaking stack traces to clients.

### 13.2. `RegexOptions.Compiled` does not make regex safe from ReDoS

`RegexOptions.Compiled` changes how the engine executes/compiles, potentially improving speed in some cases, yet **does not eliminate complexity** in an ambiguous backtracking pattern.

### 13.3. `RegexOptions.NonBacktracking`

On modern .NET, `RegexOptions.NonBacktracking` offers an execution mode with favorable complexity guarantees for its supported feature set. However:

- Does not support all backtracking constructs (such as certain backreferences/lookarounds).
- Semantics of some groups/matches may differ.
- Caps for input, pattern, result counts, and workload remain necessary.
- Version and application contracts must be verified.

For user-authored patterns, when the feature can accept the syntax subset, **choosing NonBacktracking or a similar engine** is generally better than relying entirely on timeouts to "rescue" arbitrary patterns.

## 14. PCRE2: match limits are not automatically wall-clock timeouts

PCRE2 provides work-limiting controls such as **match limit**, **depth limit**, and **heap limit** (depending on API, version, and execution mode). These constrain backtracking or resources, yet should not be called **absolute wall-clock timeouts** if the API makes no such promise.

### 14.1. Differences among limits

- **Match limit:** caps engine-counted operations/work units per its internal model.
- **Depth limit:** caps certain internal processing depths.
- **Heap limit:** caps memory regions as supported by the engine/API.
- **Deadline:** elapsed time limit tracked by a supervisor/matcher.

Exact interpretation depends on PCRE2 version and interpreter vs. JIT mode. Never assume "match limit 10,000 = 10 ms" because **no fixed time conversion exists**.

### 14.2. Appropriate defensive layers

- Apply engine-provided limits matching the threat model.
- Bound pattern/text/output before compilation.
- Inspect handler/JIT options and limit-exceeded error codes.
- If users can author arbitrary regexes, consider an **isolated process** with deadlines and OS quotas.
- Test on the exact deployed PCRE2 build.

## 15. Go `regexp` and Rust `regex`: reducing the need to interrupt backtracking

Go `regexp` and Rust's `regex` crate are examples of engines designed to avoid **catastrophic exponential backtracking** for their supported regex syntax.

Go example:

~~~go
package example

import (
    "errors"
    "regexp"
)

func MatchApprovedPattern(pattern, text string) (bool, error) {
    if len(pattern) == 0 || len(pattern) > 256 {
        return false, errors.New("invalid pattern")
    }
    if len(text) > 4096 {
        return false, errors.New("text too long")
    }

    re, err := regexp.Compile(pattern)
    if err != nil {
        return false, errors.New("invalid regex syntax")
    }
    return re.MatchString(text), nil
}
~~~

Go's `regexp` uses an RE2-style syntax set and lacks some PCRE/JavaScript/Java features. This model lowers exponential backtracking risk, yet does not eliminate:

- Large-pattern compilation cost.
- High-volume data scanning cost.
- Many concurrent regex patterns running at once.
- Memory/capture/output cost.
- Permission risks when users filter outside ACLs.

### 15.1. Does a Go context timeout stop MatchString?

Wrapping a synchronous `re.MatchString` call in `context.WithTimeout` **does not provide preemption** if the matcher neither accepts nor checks contexts. Multi-step loops can check deadlines between records, yet aborting **mid-match** depends on engine/runtime support or task isolation.

### 15.2. Linear-time does not mean zero-cost

Even when matching grows linearly in input for a pattern/engine, unbounded input sizes and record counts let users overload the system. Hence, **time/resource quotas remain valuable** even after adopting a safer regex engine.

## 16. Timeouts for regex in databases or search services

Many applications pass patterns to SQL/NoSQL/search APIs; here **the database/search engine** executes matching.

Conceptual example:

~~~text
HTTP request
  -> SQL query with bound regex parameter
  -> Database regex matcher scans vast rows
  -> Database CPU or query workers saturate
~~~

**SQL parameter binding protects SQL syntax, not regex engine/cost.** A bound parameter can still be treated by the database as regex source under the chosen operator.

### 16.1. Statement/query timeouts

In PostgreSQL, `statement_timeout` can limit how long a statement runs on the server. Safe design requires:

- Determining how timeouts count planning/compile/execution in the running version.
- Ensuring cancellation/rollback and connection pool cleanup.
- Preventing regex queries from scanning cross-tenant data.
- Bounding row count, text length, output, and concurrency.
- Disallowing clients from altering `statement_timeout` or query plans freely.
- Relying on regex features actually supported by the DB.

In other databases, query timeout names and semantics differ. **Never copy PostgreSQL settings and assume every NoSQL/regex operator offers identical guarantees.**

### 16.2. API-level timeouts may not stop DB queries

If a gateway returns 504 while the database keeps running the statement, database CPU remains tied up. The application layer should **propagate query cancellation** via appropriate driver APIs and verify the server actually halts the statement.

### 16.3. Apply authorization before regex

A regex must match only over records the actor **is permitted to access**. Never load an entire table, filter by regex, and check tenant at the end—that wastes resources and risks data leaks.

## 17. Deadline propagation: one operation, one budget

A well-designed API can maintain an **overall deadline** and **sub-budgets**:

~~~mermaid
flowchart TD
    A["Request accepted"] --> B["Authenticate + ACL"]
    B --> C["Validate pattern, flags, and limits"]
    C --> D["Enqueue bounded job"]
    D --> E["Compute remaining deadline"]
    E --> F["Compile inside worker"]
    F --> G["Match on authorized records only"]
    G --> H{"Deadline and quota left?"}
    H -->|Yes| I["Collect bounded results"]
    H -->|No| J["Cancel/terminate execution"]
    I --> K["Return bounded response"]
    J --> L["Cleanup + timeout metric"]
    M["External HTTP timeout"] -. "Insufficient to kill worker" .-> J
~~~

**Deadlines should be computed on monotonic time** to measure elapsed duration within a process. When propagating deadlines across services, convert to a **remaining-time budget** or use a deadline standard accounting for clock skew; never treat machine A's timestamp as an absolute reference on machine B without synchronization/bounds.

### 17.1. When the client cancels the request

Client disconnect is a helpful signal to halt unneeded work. Yet **never assume backend workers or database queries stop automatically**. The system must wire cancellation propagation from request handlers to job runners, drivers, or process supervisors.

### 17.2. Never grant a fresh budget on every loop iteration

Anti-pattern:

~~~python
for record in records:
    # If each item gets a fresh 100ms timeout,
    # 10,000 items can drag on far too long.
    match_one(record, timeout=0.1)
~~~

Instead, set an **overall deadline**, check remaining budget before each item, and if the matcher API supports timeouts, pass **the minimum of the per-match cap and remaining budget**.

## 18. Worker pools: timeouts must pair with concurrency caps

Even a worker process terminated on deadline is insufficient protection if an attacker spawns **thousands of concurrent jobs**.

A minimal model:

~~~text
API -> Admission control -> Bounded queue -> N regex workers
               |                  |                |
          rate/tenant quota     queue timeout    execution timeout
               |                                   |
               +-----------------------------------+
                               |
                         metrics/audit
~~~

Specify:

- Maximum workers per service/tenant.
- Queue length and queue wait deadline.
- Max jobs per user/tenant per interval.
- Pattern compile budgets and memory/CPU quotas.
- Max records and output per job.
- Fairness policy: Tenant A cannot starve the worker pool.
- Shutdown cleanup: killed workers are replaced cleanly without zombies.
- Circuit breakers or backpressure when timeout rates spike.

### 18.1. Timeout storms

A service with a 500 ms deadline receiving 1,000 concurrent requests can have huge numbers of workers burning CPU for 500 ms. The outcome is still saturation. **Admission control** prevents work from exceeding capacity before it starts.

### 18.2. Never load worker scripts from arbitrary pattern text

Worker executable/module paths must be **deployment-approved code**, never read from URLs or client fields. Only `pattern` and `text` cross the **data interface** under validated schemas.

## 19. Cancellation and cleanup are part of correctness

An operation can conclude with a status:

| Status | Cause | Handling |
| --- | --- | --- |
| `ok` | Match finished within budget | Return bounded results |
| `invalid_pattern` | Pattern syntax error/outside flavor | Controlled validation error |
| `unsupported_feature` | Engine lacks construct | Clear contract error |
| `deadline_exceeded` | Execution budget exhausted | Cancel/terminate; discard late results |
| `quota_exceeded` | Rate/scan/output budget exceeded | Reject/defer per policy |
| `cancelled` | Caller/user cancelled task | Halt work and clean up |
| `worker_failed` | Crash or internal error | Record metric; do not leak stack traces |
| `permission_denied` | Lacks data/regex permission | Reject before compile/scan |

### 19.1. Results arriving after timeout must be discarded

Suppose the watchdog marks `deadline_exceeded`, and the worker sends `matched=true` milliseconds later. The controller must never return success as if the operation succeeded. **A state machine must guarantee a single terminal outcome**, even under races.

### 19.2. Ensure no resources remain held

After timeout/cancellation, verify:

- Has the worker/thread/process actually stopped burning CPU?
- Is the database statement still running?
- Was the queue slot released?
- Were file descriptors, pipes, sockets, and temp files cleaned up?
- Do zombie/child processes linger?
- Are request IDs, metrics, and audit states consistent?
- Are automatic retries re-triggering the CPU-heavy pattern?

**Returning `TimeoutError` on time is insufficient if resource cleanup is incomplete.**

## 20. How to choose timeout thresholds

There is no universal "100 ms" or "1 second" default right for every regex workload. Selection depends on:

- Worker CPU and memory budgets.
- Volume of text/records to scan.
- Regex engine and syntax subset.
- Degree to which users can author patterns.
- Endpoint and system-wide latency SLOs.
- Tolerance for false timeouts on legitimate queries.
- Invocation frequency and concurrency.
- Synchronous request path vs. background jobs.
- Worker termination/recovery speed.

### 20.1. Practical method

1. Define the **use case**: validating one 200-char field vs. searching 1,000 log events?
2. Select **engine and pattern contract**.
3. Apply **limits on data, patterns, and operation counts**.
4. Benchmark with **representative valid patterns**, common inputs, and safe near-boundary inputs.
5. Set deadlines per latency/cost budget with scheduling headroom.
6. Measure timeout rates, resource consumption, and false positives.
7. Test termination/cancellation independently of regex speed.
8. Tune budgets via trusted configuration; never let clients pick unbounded timeouts.

### 20.2. Never make timeout an unbounded client option

~~~json
{"regex": "...", "timeout_ms": 999999999}
~~~

If tiers are needed, use enums like `interactive`/`batch` tied to permissions and quotas. The backend may choose **a smaller** deadline per policy; clients cannot escalate resource entitlements.

## 21. Authorize regex before granting a CPU budget

A user may be permitted to search literals without being allowed to run self-authored regex patterns.

~~~json
{
  "mode": "advanced_regex",
  "field": "message",
  "pattern": "ERROR[0-9]{2}",
  "limit": 50
}
~~~

For this API:

1. Authenticate actor.
2. Check role/permission to use `advanced_regex`.
3. Scope dataset by tenant/ACL **before matching**.
4. Allowlist searchable fields.
5. Validate pattern syntax/length/flags per engine.
6. Enforce operation/tenant quotas and deadlines.
7. Execute in an appropriate worker/engine.
8. Bound result size; encode output per sink.

### 21.1. Timeouts are not authorization

A regex completing in 1 ms can still return filenames or log events the user is unauthorized to view. Preventing ReDoS does not fix **broken object-level authorization**.

### 21.2. Scheduled regex rules are riskier than single requests

A saved DB rule can be run hourly by a scheduler long after the creator lost privileges. Require:

- Valid owner/tenant and active permissions.
- Versioning/review and disable switches.
- Scheduler frequency and concurrency quotas.
- Revalidation when code/engines/permissions change.
- Operation deadlines and worker termination.
- Alerting on timeouts or repeated failures.
- Clear separation between user-owned rules and admin-controlled security policies.

## 22. Managing stored patterns and caches

Compiling regexes can be costly; applications sometimes cache compiled patterns. Check:

- Cache keys include pattern, flags, and engine flavor/version as needed.
- Max cache size and eviction policy.
- Tenant isolation: never leak metadata or results across users.
- Patterns enter the cache only after passing schema/syntax policies.
- Compilation time is bounded/monitored.
- Avoid retaining full patterns and matched text with secrets in logs/metrics.
- Recompile/revalidate after engine upgrades if semantics change.

### 22.1. Compiled regexes do not prevent catastrophic backtracking

Caching reduces `T_compile`, yet does not eliminate the exponential search of an ambiguous pattern in `T_match`. Never rely on caching as a ReDoS fix.

### 22.2. User-controlled cache keys can cause high cardinality

If an attacker sends hundreds of thousands of distinct patterns, an unbounded cache grows memory rapidly. Apply rate limits, bounded caches, and avoid caching untrusted patterns unnecessarily.

## 23. Observability: what to measure to detect ReDoS

Useful metrics with controlled cardinality:

| Metric | Meaning |
| --- | --- |
| `regex_jobs_started` | Rate of jobs entering the system |
| `regex_jobs_rejected` | Validation/permission/quota failures |
| `regex_jobs_timed_out` | Deadline exceedance rate |
| `regex_worker_terminations` | Count of terminated workers |
| `regex_queue_depth` | Queue length and backpressure |
| `regex_job_duration_ms` | Operation latency distribution |
| `regex_compile_duration_ms` | Compilation cost |
| `regex_records_scanned` | Matching scope |
| `regex_matches_returned` | Result size |
| `regex_cpu_seconds` | Actual CPU usage per worker/job where available |
| `regex_worker_restart_failures` | Supervisor health |

### 23.1. Do not log raw patterns and texts indiscriminately

Regex sources, log messages, or input texts can hold PII, secrets, or control characters. Prefer logging:

~~~json
{
  "event": "regex_job_timeout",
  "operation": "log_search",
  "engine": "restricted_regex",
  "pattern_bytes": 84,
  "input_records_scanned": 312,
  "deadline_ms": 500,
  "outcome": "deadline_exceeded"
}
~~~

This is an illustrative event, not an actual observation. Do not put raw user patterns into structured logs unless justified, authorized, and redacted; when logged, still apply **log field encoding** to prevent log injection.

### 23.2. Correlation and tenant labels

Request IDs should come from verified sources and follow a schema; never let clients overwrite `event`, `outcome`, or `service` with free-form values. Avoid metric labels containing arbitrary pattern text or users, which create high cardinality.

## 24. Testing timeouts without hanging CI

A good timeout test proves **control flow and cleanup**, without crafting ReDoS inputs that burn CPU for minutes.

### 24.1. Test categories

1. **Schema unit tests:** pattern/input sizes, allowed flags, operators, roles.
2. **Engine compatibility tests:** supported/unsupported syntax, capture/Unicode semantics.
3. **Deadline logic tests:** using fake clocks/fake matchers or mock workers.
4. **Cancellation tests:** worker is terminated; late results are ignored.
5. **Queue/admission tests:** exceeding concurrency/quotas rejects properly.
6. **Integration tests:** real worker handles benign patterns and cleans up cleanly.
7. **Isolated performance tests:** representative pattern classes, OS caps, and external watchdogs.

### 24.2. Avoid directly benchmarking exponential patterns in CI

Never write CI tests like:

~~~text
# DO NOT run in shared CI:
# match catastrophic pattern on unboundedly growing input
# and hope an HTTP timeout saves the process.
~~~

Such tests can hang runners, slow builds, or complicate shutdown. Verify dangerous patterns via **policy rejection** or **isolated environments** with supervisors that reliably kill processes.

### 24.3. What to assert

- On deadline expiry, the API reports `deadline_exceeded`.
- Worker CPU work actually halted, not merely Promise rejection.
- Timers/listeners/pipes/processes are cleaned up.
- Active jobs and queue slots return to normal.
- Late match results arriving post-deadline are discarded.
- Invalid syntax is classified distinctly from timeouts.
- Unauthorized tenants are rejected **before** occupying the matcher pool.
- Multi-record scans do not grant fresh unbounded deadlines.

## 25. Testing deadline logic with a fake executor

An easily testable layer is an **operation supervisor** with an interface like:

~~~text
start(pattern, text) -> jobHandle
jobHandle.result() -> result future / signal
jobHandle.terminate() -> termination acknowledgment
clock.now() -> monotonic time
~~~

Replace the real worker with a fake job:

~~~python
class FakeJob:
    def __init__(self):
        self.terminated = False

    def result_with_timeout(self, seconds):
        # Simulate work failing to return within deadline,
        # without running CPU-intensive regex.
        raise TimeoutError("fake deadline")

    def terminate(self):
        self.terminated = True


def evaluate_with_supervisor(job, timeout_seconds):
    try:
        return job.result_with_timeout(timeout_seconds)
    except TimeoutError:
        job.terminate()
        raise


def test_timeout_terminates_worker():
    job = FakeJob()

    try:
        evaluate_with_supervisor(job, 0.05)
        assert False, "expected timeout"
    except TimeoutError:
        pass

    assert job.terminated is True
~~~

This example is intentionally simple to test **"timeout → terminate"**. In real systems, `terminate()` may be asynchronous and require waiting for confirmation or kill fallbacks, including error/race tests. Do not mistake a boolean flag in a fake for proof that an OS process died; integration tests must verify real process termination.

### 25.1. Testing without depending on exact wall-clock timing

When testing control flow, use fake clocks/jobs to avoid scheduling flakiness. For real integration deadlines, pick sensible margins and assert **cancellation/resource cleanup**, rather than asserting exact millisecond precision on variable CI hosts.

### 25.2. Testing distinct return codes

- Invalid pattern → syntax/validation error.
- Unsupported pattern feature → unsupported error.
- Timeout → deadline exceeded.
- Quota → too many requests/jobs.
- Worker crash → internal/worker error.

HTTP status codes should match the API contract; for instance, **do not automatically use 408 Request Timeout** for every regex timeout, as HTTP 408 normally means the server did not receive the complete request in time. Avoid collapsing all errors indiscriminately into status 500.

## 26. Regression test matrix by runtime and scope

| Scenario | Expectation |
| --- | --- |
| Valid short pattern | Returns accurate results within budget |
| Invalid syntax | Controlled rejection before matching |
| Pattern length over cap | Rejected before compile |
| Input length over cap | Rejected before matcher |
| Nested ambiguous pattern | Does not run in unrestricted matching path |
| Literal mode with `.*` | Kept as text, does not become wildcard |
| Python stdlib `re` | Do not assume native timeout |
| Python `regex` | Timeout API works per pinned version |
| Node `RegExp.test` sync | Do not trust `Promise.race` on the same event loop |
| Node worker deadline | Terminates and cleans up when deadline expires |
| Java Future timeout | Do not treat `cancel(true)` as sufficient to halt matcher |
| .NET Regex timeout | Catch proper exception and maintain quotas |
| RE2/linear engine | Rejects unsupported syntax; scan/output bounded |
| Slow compile stage | Has separate budget or isolation |
| Multi-record batch | Single overall operation deadline |
| Full queue | Admission control triggers |
| Tenant A floods jobs | Fairness/quotas protect Tenant B |
| Client disconnect | Propagates cancel/cleanup |
| Late worker result | Does not override terminal timeout state |
| Worker crash | Reclaims slot, leaks no stack traces |
| Process termination | Leaves no zombie/child processes |
| DB query timeout | DB statement is actually cancelled |
| Cross-tenant filter | Never scans/returns out-of-ACL records |
| Saved rule loses permissions | Stops executing |
| Log/dashboard output | No log injection/XSS when displaying errors |
| Engine/runtime upgrade | Revalidate syntax and performance |
| Resource exhaustion | Stays within configured OS/container caps |

## 27. Case study: advanced log search in a multi-tenant system

An educational/monitoring platform lets analysts search logs by pattern.

### 27.1. Initial design

API:

~~~json
{
  "pattern": "(a+)+$",
  "scope": "all",
  "limit": 100000
}
~~~

Backend:

~~~python
# ANTI-PATTERN:
pattern = re.compile(request_data["pattern"])

for event in all_logs:
    if pattern.search(event["message"]):
        matches.append(event)
~~~

A gateway enforces a 3-second HTTP timeout.

Flaws:

1. Pattern is compiled directly from client with no policy.
2. No limit on bytes/text per record.
3. Scans all logs before checking tenant/ACL.
4. A backtracking matcher can continue running **after the HTTP timeout**.
5. No real max results or output byte cap.
6. Concurrent requests can saturate CPU.
7. If the pattern is saved as a scheduled rule, incidents recur.
8. Exporting results to HTML/CSV without proper sink encoding creates further injection risks.

### 27.2. New design

Client sends contract:

~~~json
{
  "mode": "advanced_regex",
  "field": "message",
  "pattern": "ERROR[0-9]{2}",
  "case_insensitive": false,
  "limit": 50
}
~~~

Server performs:

1. Authenticate actor, identify tenant/roles.
2. Check permission `LOG_REGEX_SEARCH`.
3. Scope logs by tenant/ACL prior to matching.
4. Validate field/flags/limit against allowlist.
5. Validate pattern length/syntax for **restricted engine**.
6. Limit text length/records scanned and query budget.
7. Admission control with bounded queue and per-tenant concurrency.
8. Use an engine avoiding catastrophic backtracking if supported by flavor.
9. If using a backtracking engine, match inside an isolated process with deadline + kill fallback.
10. Bound matches, captures, and response bytes.
11. Record metrics; reject invalid/timeouts with clear errors.
12. Render logs in UI via text binding; CSV exports require quoting + formula policies.

### 27.3. Timing and permissions live at separate layers

~~~text
0 ms: Authenticate + ACL + query planning
  |
  +-- Bounded queue wait (deadline already ticking)
  |
  +-- Worker compiles approved pattern
  |
  +-- Worker matches only tenant-authorized records
  |
  +-- Results bounded (max 50)
  |
2 s: Overall operation deadline
      -> terminate worker if still running
      -> release job slot + record timeout
~~~

Timings are illustrative; every system should measure real SLOs and pick appropriate limits.

### 27.4. Acceptance criteria

- Unauthorized users cannot submit advanced regexes to the matcher.
- Invalid patterns are rejected prior to worker allocation where possible.
- Tenant A cannot scan Tenant B's contents.
- A pattern capable of catastrophic backtracking cannot hang the main API process.
- Upon deadline expiry, the worker genuinely terminates.
- No unbounded queues or jobs piling up post-timeout.
- Late results are never displayed.
- Saved rules maintain owners, budgets, and revalidation.
- Raw patterns containing secrets are never written to logs or metrics.
- HTML/CSV sinks continue encoding properly per context.

## 28. Common misconceptions

**"HTTP 504 already returned, so the regex definitely stopped."** No. The backend or database may still be running the matcher.

**"`Promise.race` with `setTimeout` is a regex timeout."** No. A synchronous `RegExp.test` call can block the event loop so the timer never fires.

**"Java `Future.get(timeout)` automatically cancels regex."** No. It bounds caller wait time; `cancel(true)` does not guarantee the running matcher gets interrupted.

**"With `AbortController`, all CPU work is cancelled."** No. The API/matcher must actively observe the signal or have a terminating supervisor.

**"Short patterns cannot cause ReDoS."** False. A pattern of a few characters can still produce exponential backtracking.

**"Disallowing user-written regexes eliminates ReDoS."** No. Developer-written fixed patterns can still be triggered by attacker-controlled input.

**"A 100 ms timeout per record protects the query."** Not across tens of thousands of records; overall deadlines and scan limits are needed.

**"A regex library with timeouts needs no quotas."** No. Compilation, input size, output, and concurrency can still cause overload.

**"With a CPU quota, the job stops itself after 1 second."** No. CPU throttling and wall-clock termination are different.

**"RE2 never backtracks, so it can scan unbounded data."** No. Linear matching on huge datasets still consumes resources; compilation and output also need limits.

**".NET `RegexOptions.Compiled` cures ReDoS."** No. Compilation mode does not remove ambiguous backtracking.

**"PCRE2 match limit equals milliseconds."** No. It is an engine work limit, not equivalent to absolute wall time.

**"Killing threads with `Thread.stop` is a fast fix."** No. Forced thread termination corrupts state and is unsuitable as a safety control.

**"Worker `terminate()` Promise rejecting/resolving means the matcher definitely died."** No. Supervisors must check exit/cleanup and handle termination failures.

**"Smaller timeouts are always more secure."** No. Excessively tight deadlines cause false timeouts on valid queries and trigger retry storms; choose per workload/SLO.

**"SQL parameter binding protects regex queries."** It protects SQL syntax, not the complexity of the DB's regex engine.

**"A regex saved via prepared SQL is already trusted."** No. Stored/scheduled patterns must be revalidated before entering the matcher.

**"Testing bad patterns only on giant inputs proves protection."** Unnecessary and risky for shared CI; test supervisors with mocks and isolated benchmarks.

**"Timeouts replace data access permissions."** No. A very fast regex can still return cross-tenant data if ACLs fail.

## 29. Code review checklist for Regex timeout

1. Is the regex pattern fixed by developers or created by users/DB/webhooks/AI?
2. Can the product use literal string methods/typed DSLs instead of regex?
3. If user regex is needed, are permissions, flavor/syntax subsets, and flag allowlists enforced?
4. Which engine actually compiles/matches in production?
5. Does the engine exhibit catastrophic backtracking on supported syntax?
6. Have fixed patterns and nested ambiguous quantifiers been reviewed?
7. Are **pattern bytes, input bytes, groups, matches, and output size** bounded?
8. Are **records scanned** and tenant/ACL scopes bounded before matching?
9. Is there an overall deadline covering **queue + compile + match + serialize**?
10. Are per-match timeouts capped by remaining operation deadline?
11. Is the timeout a **native matcher timeout** or merely a request/Promise/Future timeout?
12. Does the matcher API genuinely support cooperative cancellation/interruption?
13. If not, is there worker/process isolation with a watchdog and kill fallback?
14. Does the timeout handler wait for/verify work cessation and cleanup?
15. Are bounded worker pools, queues, rate/concurrency quotas, and per-tenant fairness enforced?
16. Are OS/container CPU/memory limits applied to workers handling untrusted regexes?
17. Does client disconnect propagate cancellation?
18. Are late results discarded, with a race-free state machine?
19. Do worker crashes/kills release pipes/sockets/temp files/job slots?
20. Are invalid syntax, unsupported features, timeouts, quotas, and worker errors classified distinctly?
21. Are duration, CPU, queue depth, timeout rates, and termination failures measured?
22. Does logging limit data and avoid raw patterns/secrets and log injection?
23. If regex runs in a DB, are statement timeouts/query cancellations verified?
24. Do saved rules have owners, approvals, schedules/budgets, and revalidation when permissions change?
25. Are there tests with fake clocks/fake workers rather than stressing dangerous patterns on CI?
26. Are there integration tests verifying processes/workers actually terminate?
27. Are tests run on the exact runtime, engine version, flags, and Unicode semantics?
28. After version upgrades, are performance/regression tests and rollback policies in place?
29. Is post-regex output protected at downstream HTML/CSV/log/template/AI sinks?

## 30. Practice exercises

### Exercise 1 — Which timeout actually stops regex?

A Node.js backend runs synchronous `RegExp.test` on the main thread while the API gateway sets a 2-second timeout.

**Task:** distinguish gateway timeout from matcher cancellation, explain how the event loop remains blocked, and propose a worker/process architecture.

### Exercise 2 — Python `re` and a process supervisor

A Flask service calls `re.search(user_pattern, long_text)`, then tries wrapping it in `asyncio.wait_for` to "prevent ReDoS".

**Task:** explain why the wrapper does not necessarily interrupt CPU-bound work; sketch a flow using an isolated subprocess, watchdog, terminate/kill, and quotas.

### Exercise 3 — Per-match vs. overall deadline

A query scans 5,000 log records with a 100 ms limit per match.

**Task:** explain why per-match limits can still yield huge total runtime. Design an overall deadline and remaining-time propagation.

### Exercise 4 — Java `Future.cancel`

A Java app calls `Future.get(100, MILLISECONDS)` and `cancel(true)` on timeout.

**Task:** analyze why the matcher may continue CPU work; propose an engine avoiding catastrophic backtracking or a resource-limited process boundary.

### Exercise 5 — .NET Regex timeout

A .NET app allows analysts to input advanced regexes.

**Task:** use `Regex`'s timeout overload, catch `RegexMatchTimeoutException`, and distinguish it from invalid syntax. Identify remaining concerns: compile cost, quotas, permissions, data scope, and output.

### Exercise 6 — Worker termination regression

Build a fake worker that always times out while potentially sending a late result.

**Task:** test that the supervisor calls terminate, rejects late success after deadline, and frees slots—without using real catastrophic payloads.

### Exercise 7 — Multi-tenant saved regex jobs

A scheduler reads stored regexes from a database to scan logs every minute.

**Task:** design owner/tenant permissions, revalidation, worker pools, queue quotas, deadlines, resource metrics, and an auto-disable mechanism for repeatedly timing-out rules.

### Exercise 8 — RE2 and the need for timeouts

A team migrates from a backtracking engine to an RE2-like engine and plans to drop all resource limits.

**Task:** explain which costs remain—notably compilation, input size, record count, memory, output, and concurrency. Propose a multi-layered policy.

## 31. Summary

**Regex timeouts** have value against ReDoS **only when the mechanism actually stops or bounds the resource-consuming work**. Timeouts at clients, gateways, request handlers, `Promise.race`, or `Future.get` may end only **the waiting**, without interrupting a synchronous backtracking matcher. Hence, verify the cancellation capabilities of **the engine in use**, never inferring them from a timeout API's name.

Resilient defense starts with **avoiding regex when only literal search is needed**, reviewing patterns, and choosing engines that avoid catastrophic backtracking when features allow. When potentially CPU-intensive regexes must be supported, enforce **pattern/text limits, overall deadlines, per-match budgets, bounded queues and concurrency, OS quotas**, plus **worker/process isolation with real terminate/kill** if the matcher lacks reliable cancellation. Verify cleanup, late-result rejection, database cancellation, and timeout rates.

A regex terminated on time must still obey **tenant/role authorization**, and output must remain properly encoded for downstream SQL, HTML, CSV, log, template, shell, or AI tools. This follows the injection-prevention module's core rule: **separate data from syntax, authorize at the right boundaries, and constrain the cost of every interpreter processing untrusted data**.
