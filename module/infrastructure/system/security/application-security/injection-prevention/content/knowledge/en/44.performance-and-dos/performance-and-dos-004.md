# Regex timeout (supplement 2): Limiting matching time, isolating tasks, and preventing ReDoS

## 1. What is a regex timeout and why does this supplement matter?

A **regex timeout** is a mechanism that caps the time or internal work of a regular expression (*regex*) match to mitigate the risk of blocking CPU, tying up workers, or losing availability when encountering inputs that trigger **Regular Expression Denial of Service (ReDoS)**. Some libraries provide **in-engine timeouts**; others only let the application **stop waiting** for a result without guaranteeing the running match actually stopped.

This is the lesson **“Regex timeout (supplement 2)”** in the **Performance and DoS** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module studies injection vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax—including SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection—alongside parameterization, output encoding, testing, and context-aware defense. Regex relates to this scope in two ways:

- A **user-controlled regex pattern** acts as a program executed by the regex engine over data.
- An **application-owned but poorly structured regex pattern** can run disproportionately slowly on user-controlled strings, causing ReDoS even without code injection or SQL injection.

> **Key message:** A regex timeout is a **resource guardrail**, not proof that a regex is safe, not a way to "sanitize" input, and not a substitute for choosing an algorithm/engine with suitable complexity. Above all, **an HTTP request deadline does not automatically cancel a CPU-bound regex match**.

### 1.1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **catastrophic backtracking**, linear-time regexes, and other CPU consumption sources.
2. Locate regex patterns and untrusted input sources across HTTP, queues, file imports, search, log processing, and LLM tools.
3. Distinguish **engine-native timeouts, resource limits, cooperative cancellation, async deadlines, and process termination**.
4. Understand regex API limitations across **.NET, Java, Python, JavaScript/Node.js, PHP/PCRE2, Go, and RE2-style engines**.
5. Select input/pattern caps, max attempts, concurrency quotas, and timeout budgets suited to each workload.
6. Design **fail-closed timeout handling when regex is a security check**, without triggering unintended side effects.
7. Write safe tests using synthetic strings, small time budgets, deadline oracles, and checks verifying workers do not hang.
8. Interpret metrics on duration, timeout rates, worker saturation, and false positives without logging sensitive payloads.
9. Evaluate how to support customer-supplied dynamic regexes safely, including feature policies and regex sandboxing.
10. Review the difference between **"HTTP returned 408/504"** and **"the CPU-burning regex was actually canceled."**

### 1.2. Exact scope of this lesson

This lesson focuses on **timeout mechanisms and the feasibility of canceling regex evaluation**, input/pattern bounds, testing, and operations. Foundational ReDoS explanations are covered just enough for self-contained understanding; examples explicitly **avoid running large attack strings**.

## 2. The threat: from user data to CPU exhaustion

### 2.1. A single regex can bottleneck the request

~~~mermaid
flowchart TD
    A["Client or file/queue data"] --> B["Server receives input"]
    B --> C["Input size + schema checks"]
    C --> D["Regex engine"]
    D --> E{"Match / no match / timeout?"}
    E -->|"Match"| F["Authorized business workflow"]
    E -->|"No match"| G["Validation failure"]
    E -->|"Timeout"| H["Reject or quarantine; never auto-pass"]
    D -. "Excessive backtracking" .-> I["CPU busy / queue contention"]
    I --> J["Latency, worker saturation, DoS"]
~~~

### 2.2. Three conditions that create ReDoS risk

1. The application uses a **pattern with ambiguous matching branches** or an engine capable of doing massive work on that pattern.
2. An attacker controls the **input string, the pattern, or both**, and can route data into the regex.
3. Matching shares finite resources with other requests and **lacks proper bounds**.

No OS command execution is required. Calling a slow regex frequently enough can cause **CPU saturation, p99 latency spikes, thread/worker pool exhaustion, or queue backlogs**.

### 2.3. Who can control the pattern?

- The application hard-codes a pattern while users control the input.
- Users create search rules, filters, alert rules, or webhook event matchers.
- Admins/partners upload a "validation regex" executed by the app.
- Tools/LLMs generate a pattern saved as a rule or executed immediately.
- Configuration or a dependency returns a pattern trusted by the app.
- The system feeds log/email/file contents into an existing pattern.

Review **which pattern is compiled, which engine runs it, where input originates, call frequency, and worker privileges**, not merely whether a string contains metacharacters.

### 2.4. Impact goes beyond a single timed-out request

One slow match can tie up a CPU core/worker; if the gateway times out the request while the regex keeps running, multiple requests can linger as **orphaned CPU tasks**. In multi-tenant services, one tenant can degrade others. In queue processing, automatic retries can re-trigger the same payload and cause a **retry storm**.

## 3. How do regex engines match?

### 3.1. Backtracking engines

Many engines support features like backreferences and lookarounds using backtracking to try alternative paths. With ambiguous constructs, they may repeatedly re-evaluate the same input slice across different groupings. This does **not make every backtracking regex slow**, but it can create rapidly growing worst cases.

### 3.2. Illustrative example of ambiguity

~~~regex
^(a+)+$
~~~

On backtracking engines, `(a+)+` has many ways to partition a sequence of `a` characters into groups. An input consisting of `a`s followed by a **non-matching** trailing character can force the engine to explore many partitions before concluding no match. This is an **academic pattern for understanding the mechanism**, not instructions for generating large workloads.

### 3.3. Factors that often degrade complexity

| Feature | Illustrative example | Risk to inspect |
| --- | --- | --- |
| Nested ambiguous quantifiers | `(a+)+` | Many ways to partition the same span. |
| Overlapping alternatives | `(a|aa)+` | Branches describe overlapping strings. |
| Repeated optional groups | `(a?)+` | Multiple choice paths, engine-optimization dependent. |
| Wildcard with trailing constraint | `(.*a)*b` | Costly retries when the end fails to match. |
| Backreferences | `(group)\1` | Hard to evaluate with simple linear-time algorithms. |
| Complex lookarounds | Deeply nested assertions | Engine- and structure-dependent cost. |
| User-entered patterns | Arbitrary dynamic regex | No complexity guarantee without grammar/engine bounds. |

These examples are **review red flags**, not a rule that "every nested quantifier is definitely vulnerable." Engine optimizations, anchoring, alphabet, input, and compilation mode all affect actual cost.

### 3.4. Linear-time regexes can still consume heavy resources

An engine using a linear-time algorithm relative to input length avoids **catastrophic exponential backtracking**, yet still cannot prevent **oversized inputs, costly pattern compilation, excessive pattern counts, memory pressure, or thousands of matches per request**. You still need limits on **bytes, pattern count, matches, requests, and concurrency**.

### 3.5. Do not infer complexity from one small benchmark

A fast match on 20 characters does not prove safety on 20,000 characters; conversely, a suboptimal pattern running slowly on a CI machine does not automatically prove catastrophic behavior. Combine **static analysis, engine knowledge, bounded scaling tests, and profiling**.

## 4. Regex timeout does not mean just one thing

### 4.1. Engine-native match timeout

The regex engine checks a time budget internally during matching and raises a timeout when exceeded—for example, **.NET regex timeout**. This is usually better than a thread-wait timeout, though you still must verify **accuracy, overhead, exceptions, and actual library version**.

### 4.2. Match-step or backtracking limits

Some engines allow capping steps, recursion depth, or heap used during matching. For example, PCRE2 exposes **match limit, depth limit, and heap limit**. These are **internal-computation resource ceilings**, **not wall-clock timeouts**. Step counts do not translate directly to fixed durations across all CPUs.

### 4.3. Future/task deadlines

~~~text
Thread A: wait for result with deadline 50ms
Thread B: synchronous regex is still executing
Thread A: timeout returned
Thread B: may remain busy indefinitely
~~~

`Future.get(timeout)`, `Promise.race`, or an HTTP timeout may only make **the caller stop waiting** without stopping execution. If the regex runs on an uninterruptible thread, CPU stays occupied.

### 4.4. Cooperative cancellation

A job may check a `CancellationToken`/context flag between steps. However, if a synchronous regex engine **does not accept or poll cancellation signals** during matching, outer cancellation does not stop it in time.

### 4.5. Worker/thread termination

Some runtimes allow terminating a dedicated worker; verify **whether termination actually halts CPU work**, frees resources, and avoids corrupting shared state. In several languages, forcibly killing a thread is unsupported or unsafe.

### 4.6. Process isolation

Running regexes inside a **separate process** with CPU/memory/time budgets and **killing the process** on overrun generally provides a stronger boundary for untrusted workloads. Cap child process counts, output bytes, I/O, egress, filesystem rights, and cleanup so process creation does not become a new DoS vector.

## 5. Distinguishing four kinds of time

| Type | What it measures | Why it matters |
| --- | --- | --- |
| **Wall-clock elapsed** | Start to result return | User experience; includes waiting time |
| **CPU time** | Actual CPU time consumed | Identifies CPU-burning matches |
| **Queue wait time** | Waiting for a worker/permit before matching | Prevents queue backlogs and latency amplification |
| **End-to-end deadline** | Entire request/job from receipt to completion | Stops regex from eating the whole budget and starving DB/response steps |

### 5.1. Why measuring only wall-clock is insufficient

A regex suspended by CPU scheduling shows high elapsed time with low CPU; conversely, short matches repeated thousands of times can consume massive total CPU while each stays under the per-match timeout. Combine **per-match limits + total regex work budgets + concurrency/request quotas**.

### 5.2. Tying timeouts to the unit of work

Define clearly what constitutes one "match":

- A single `isMatch`/`search`/`fullmatch` call.
- A single pattern compilation.
- A global scan/find-all returning many matches.
- A batch of N input records.
- A request running M patterns.
- A background job/retry.

If a 50 ms per-match timeout allows 2,000 calls, the theoretical upper bound reaches **100 seconds** before overhead. A budget on **invocation count** is equally important.

### 5.3. Deadlines do not replace good performance

A linear, anchored regex with clear character classes and an input cap is far better than **accepting a bad pattern and letting every request burn CPU until timeout**.

## 6. Threat model by where regex is used

| Where regex is used | Controlled data | How timeouts must be handled |
| --- | --- | --- |
| **Input validation** | User controls input | Reject/return error, never auto-allow |
| **Authentication token format** | Token string | Deny authentication attempt; never bypass |
| **Authorization matcher** | Resource/path/actor fields | Deny or defer, never grant access |
| **WAF/security rule** | HTTP fields/payload | Apply fail-closed/fail-safe policy matching threat and availability |
| **Search/filter feature** | Query and possibly pattern | Fail query/isolate worker, never falsely return "no hits" as complete |
| **Log parsing** | Log lines | Quarantine/bounded skip without stalling main pipeline |
| **Email extraction** | Untrusted body | Report incomplete/timeout, never treat data as validated |
| **Bulk import** | File records and regex rules | Stop/quarantine batch, avoid uncontrolled partial writes |
| **LLM-generated tool input** | Model output + retrieved data | Validate pattern, enforce tool permissions, bound execution |

### 6.1. Critical fact: no-match differs from timeout

`false` from a regex means **the input did not match the pattern**. A timeout means **matching could not conclude within budget**. Never merge them into one result for authz, anti-fraud, WAF, or data deletion decisions.

### 6.2. Fail-closed vs causing DoS

A WAF that fails closed on every timeout could let an attacker trigger timeouts to block all traffic. Mitigate with **pattern/engine fixes, rate limits, bounded isolation, and detection**; failure policies must fit the system design, and matcher errors must never turn into "allow all" for authorization.

## 7. Designing predictable regexes before relying on timeouts

### 7.1. Choose the simplest pattern

When validating a UUID, internal email-like identifier, slug, or short code, prefer a **typed parser/allowlist and length cap**. Never use a giant regex to parse nested grammars like HTML, JSON, SQL, or full URIs.

### 7.2. Anchoring and reasonable bounds

~~~regex
^[A-Za-z0-9_-]{1,64}$
~~~

Illustrative regex for an ASCII slug of 1–64 characters. It has **clear input bounds and no nested ambiguous repetition**; still verify actual regex engine/Unicode semantics and business rules. Using search vs full-match (`^`/`$` or `fullmatch` API) changes semantics; pick the exact method needed.

### 7.3. Unambiguous alternatives

Avoid branches describing the same input in overlapping ways where unnecessary. Refactor into **character classes, fixed structures, or deterministic parsers**. Atomic groups or possessive quantifiers can help backtracking engines that support them, though **engines differ and semantics can shift**; never use them as replacements for timeouts/limits without testing.

### 7.4. Choose non-backtracking engines when appropriate

If the product does not need backreferences, lookarounds, or backtracking-specific features, **RE2-family** engines or non-backtracking modes reduce catastrophic backtracking risk. Compare **supported syntax, Unicode behavior, captures, semantics, and worst-case memory** before migrating.

### 7.5. Never silently truncate input and accept

~~~python
# AVOID: validator checks only a valid prefix and ignores the suffix.
if regex.fullmatch(text[:64]):
    accept(text)
~~~

If input exceeds policy, **reject with a clear error**. Truncating input to "prevent ReDoS" can trick business logic or authorization into accepting an originally invalid string.

## 8. Limits needed alongside timeouts

| Control | Purpose | Failure if missing |
| --- | --- | --- |
| **Max input bytes/chars** | Bounds input scanned | Long strings raise CPU/memory even in linear engines |
| **Max pattern length** | Bounds compilation/storage | Users submit overly long/complex regexes |
| **Allowed regex features** | Restricts backreferences/lookarounds when unneeded | Dynamic patterns hard to bound |
| **Max patterns/request** | Bounds match attempts | One request runs thousands of short regexes |
| **Max matches/scan** | Bounds global find-all and output | Response/result amplification |
| **Per-match time/step cap** | Stops abnormal matches | Single match ties up a worker |
| **Total request work budget** | Bounds cumulative regex work | Many sub-threshold matches add up |
| **Concurrent worker quota** | Preserves capacity for other tenants | Concurrent requests exhaust resources |
| **Queue size & wait deadline** | Bounds pending tasks | Unbounded backlog/OOM |
| **Rate limit/actor quota** | Bounds repetition | Slow-timeout spamming |
| **Memory/CPU sandbox** | Isolates untrusted workers | Process OOM or CPU starvation |
| **Telemetry & response cap** | Avoids logging/emitting huge data | Log/output amplification on errors |

### 8.1. Choose limits from valid data

There is no universal `maxRegexInput=1024` for every API. Derive limits from **contract, valid input percentiles, SLOs, engine speed, concurrency, and CPU budget**, then test positive cases near the boundary. Limits for a 64-char slug **do not apply** to a multi-MB email body.

### 8.2. Regexes invoked repeatedly over the same input

A log parser might run 30 patterns per line; a router tries rules sequentially. Total CPU is the **sum of costs**, not the max cost of one regex. Cap **rule counts, matches, and outputs** per batch/request.

## 9. Defining timeout budgets and failure contracts

### 9.1. Budgets by workflow

**Illustrative** examples, not universal defaults:

| Workflow | Input cap | Match budget | Max attempts | Failure contract |
| --- | --- | --- | --- | --- |
| Small form validation | 128 bytes | 20 ms | 1 | 422/400 with error code; never accept |
| Search filter | 2 KiB | 50 ms | 3 | Request failed/timeout; no false results |
| Log enrichment | 4 KiB/line | 10 ms | 5 rules | Quarantine/mark incomplete |
| Bulk import | 1 KiB/field | 25 ms | Bounded per job | Stop/quarantine and roll back per policy |
| User-defined regex rule | Per contract | Worker CPU/wall budget | Rate-limited | Kill isolated worker; disable/review rule |

Numbers help visualize **budget division**. In JavaScript, running a regex on the main event loop means a 20 ms `Promise.race` **does not stop CPU** as the table expects; you must change the **engine or execution architecture**.

### 9.2. Separate error categories

~~~text
MATCH
NO_MATCH
INVALID_PATTERN
INPUT_TOO_LARGE
PATTERN_TOO_COMPLEX
REGEX_TIMEOUT
REGEX_RESOURCE_LIMIT
WORKER_TERMINATED
INFRA_ERROR
~~~

This is an internal outcome model. Public APIs can map outcomes to `400`, `422`, `429`, or `503` per contract without **returning stack traces, raw patterns, or sensitive payloads**. For validation/authorization, timeouts must never map to `MATCH`.

### 9.3. Calculating total budget

Suppose a request deadline is 500 ms: body reading, authentication, parsing, DB, and rendering all need slices. Regex work must not consume **nearly all 500 ms** and starve later steps. You might allocate **50 ms total for regex operations** with capped attempts and concurrency, tuned by profiling and SLOs.

### 9.4. Do not use one threshold system-wide

Regexes over short slugs and analytics regexes over large files differ in scale. Define **per-endpoint/job policy profiles** with owners and reviewed exceptions instead of disabling timeouts globally for one special case.

### 9.5. Retrying does not cure timeouts

If a pattern/input triggers a structural timeout, immediately retrying the same payload repeats the CPU burn. Use **quarantine, circuit breakers, bounded backoff, and remediation** rather than infinite retries with growing limits.

## 10. .NET: built-in timeout in the Regex engine

### 10.1. Explicit `matchTimeout` configuration

`System.Text.RegularExpressions.Regex` in .NET has overloads accepting `TimeSpan matchTimeout`. This is an **engine-native** mechanism to abort matching when an internal budget is exceeded, useful for patterns that can backtrack.

~~~csharp
using System;
using System.Text.RegularExpressions;

public static class UsernameValidator
{
    private static readonly Regex Pattern = new Regex(
        @"^[a-zA-Z0-9_-]{1,64}$",
        RegexOptions.CultureInvariant,
        TimeSpan.FromMilliseconds(50)
    );

    public static bool IsValid(string? input)
    {
        if (input is null || input.Length > 64)
        {
            return false;
        }

        try
        {
            return Pattern.IsMatch(input);
        }
        catch (RegexMatchTimeoutException)
        {
            // Never turn a timeout into validation success.
            RecordTimeoutMetric("username_validation");
            return false;
        }
    }

    private static void RecordTimeoutMetric(string operation)
    {
        // Metrics must use allowlisted labels only, never raw input.
    }
}
~~~

**Note:** This example combines a **simple regex, input cap, and timeout**; it does not imply this specific pattern normally hits timeouts. `RegexMatchTimeoutException` means **matching could not conclude within budget**, not definitively that the string violates the pattern.

### 10.2. Timeout is not a hard real-time SLA

The match timeout is checked by the engine during evaluation according to its implementation; it does not promise throwing **at exactly 50.000 ms**. Scheduling, GC, JIT, regex options, and host environment affect actual wall-clock latency. Measure in practice and maintain **an outer request deadline**.

### 10.3. Never catch the exception and return true

~~~csharp
// AVOID:
try
{
    return regex.IsMatch(input);
}
catch (RegexMatchTimeoutException)
{
    return true; // fail open: validation bypass
}
~~~

If a regex checks path/tenant/resource permissions, a timeout must yield **deny/quarantine/incomplete**, never grant access. If used only to enhance search quality, return **timeout/incomplete** rather than misleadingly reporting no match.

### 10.4. Overloads and default timeouts

Regex APIs offer multiple overloads and static/instance timeout settings; verify the **exact object and call path** receives the timeout. Never assume one configured instance protects every other call in the process. `Regex.InfiniteMatchTimeout` is inappropriate as a safety policy for user-influenced matches.

### 10.5. Testing .NET timeouts at two levels

- **Unit:** Small valid and unmatched inputs run fast and return accurate results. Test exception handling via a seam/adapter simulating `RegexMatchTimeoutException` or returning `TIMEOUT` to verify fail-closed behavior without creating infinite loops.
- **Isolated runner integration:** Test reviewed patterns with bounded synthetic inputs under an outer runtime/CI timeout; log latency, caps, core count, and runtime version without hard-coding strict 50 ms wall-clock assertions.

## 11. .NET NonBacktracking: prevent the problem upfront when syntax allows

### 11.1. NonBacktracking mode

Modern .NET versions support **`RegexOptions.NonBacktracking`** (introduced in .NET 7) for a supported syntax subset. It avoids exponential backtracking and achieves linear scaling in input length for supported patterns.

~~~csharp
using System;
using System.Text.RegularExpressions;

var pattern = new Regex(
    @"^[A-Za-z0-9_-]{1,64}$",
    RegexOptions.NonBacktracking | RegexOptions.CultureInvariant,
    TimeSpan.FromMilliseconds(50)
);

bool valid = pattern.IsMatch("sample_user");
~~~

### 11.2. Unsupported features

`NonBacktracking` does not support every backtracking feature; **backreferences, lookarounds, and certain complex constructs/semantics** may be unsupported. Run **compile tests, positive/negative semantic corpora, and documented feature comparisons** on the target .NET version.

### 11.3. Switching engines can alter capture behavior

Even when both engines accept the same string, capture details or corner cases can differ. Never switch execution modes for security-critical validation without regression-testing **full matches, groups, Unicode, case folding, and invalid inputs**.

### 11.4. NonBacktracking still needs budgets

Linear-time matching **does not** permit unbounded inputs/patterns, compiling thousands of patterns, or millions of calls. Keep **max input bytes, pattern counts, per-request work caps, and rate limits**.

## 12. Java `java.util.regex`: do not confuse Future timeouts with stopping the engine

### 12.1. Standard matcher

~~~java
import java.util.regex.Pattern;

public final class IdentifierValidation {
    private static final Pattern SAFE = Pattern.compile(
        "^[A-Za-z0-9_-]{1,64}$"
    );

    public static boolean isValid(String input) {
        return input != null
            && input.length() <= 64
            && SAFE.matcher(input).matches();
    }
}
~~~

Standard library `java.util.regex.Pattern`/`Matcher` does not provide a **per-match wall-clock timeout option** equivalent to .NET Regex timeout.

### 12.2. Common pitfall with `ExecutorService`

~~~java
// PSEUDOCODE: caller wait deadline, NOT a hard stop.
Future<Boolean> f = pool.submit(
    () -> riskyPattern.matcher(userInput).matches()
);
try {
    return f.get(50, TimeUnit.MILLISECONDS);
} catch (TimeoutException ex) {
    f.cancel(true); // Does NOT guarantee regex stops
    return false;
}
~~~

`cancel(true)` interrupts the running thread, but synchronous regex code does not necessarily poll interruption frequently or stop on demand. A thread pool can accumulate **stuck tasks**, exhausting workers even after callers receive `false`.

### 12.3. Never use `Thread.stop` to "force stop"

Forcibly killing a thread with shared state can leave objects, locks, and resources corrupted and is unsafe. Instead, use **simple regexes/linear engines** or **separate process execution** if untrusted patterns must be accepted.

### 12.4. Process isolation

~~~java
// PROCESS MANAGEMENT PATTERN, NOT a full worker protocol.
Process worker = new ProcessBuilder(
    "/opt/app/bin/regex-sandbox-worker"
).start();

boolean exited = worker.waitFor(
    100, java.util.concurrent.TimeUnit.MILLISECONDS
);
if (!exited) {
    worker.destroyForcibly();
    worker.waitFor(); // cleanup/reap; needs its own deadline in real code
    throw new IllegalStateException("REGEX_TIMEOUT");
}
~~~

**Snippet caveats:** Pattern and input data should pass over **bounded stdin/IPC protocols**, never concatenated into shell commands. A production worker needs startup/IO/cleanup timeouts, bounded stdout/stderr draining (to prevent deadlocks), sandbox permissions, CPU/memory quotas, and **exit-status/result validation**. This code illustrates only the **process kill mechanism** and should not be copied verbatim as a production service.

### 12.5. Alternative engines such as RE2/J

When backtracking features are unnecessary, consider **RE2/J**-style libraries (subject to supported dependencies/versions) to eliminate catastrophic backtracking. Verify **feature compatibility, Unicode, capture semantics, and input constraints**. Never port a Java pattern with backreferences directly to RE2/J assuming identical syntax.

## 13. Python `re`: no built-in per-match timeout in standard APIs

### 13.1. Standard library

~~~python
import re

VALID_SLUG = re.compile(r"^[A-Za-z0-9_-]{1,64}$")

def valid_slug(text: str) -> bool:
    if type(text) is not str or len(text) > 64:
        return False
    return VALID_SLUG.fullmatch(text) is not None
~~~

Common Python standard-library `re` APIs have no `timeout` argument for `re.search`/`Pattern.fullmatch`. `signal.alarm` or `asyncio.wait_for` is not a universal fix, especially when regex execution holds the GIL or cannot be preempted cleanly.

### 13.2. Mistake with async deadlines

~~~python
# AVOID treating this as cancellation of synchronous regex:
async def perform_match(pattern, text):
    return re.fullmatch(pattern, text) is not None
~~~

Marking a function `async def` does not run `re.fullmatch` off the event loop. It remains synchronous; a slow match can **block the event loop**, preventing timers and cancellation handlers from running in time.

### 13.3. Input/pattern caps are the first barrier

Even with code-owned patterns, check input length **before** `re.fullmatch`. For user-supplied patterns, require a **feature allowlist or sandbox**; never feed arbitrary regexes over large data relying solely on `len(text)`.

## 14. Python third-party libraries with timeouts: check version and exceptions

### 14.1. Example with the `regex` package

The third-party Python package **`regex`** (distinct from stdlib `re`) supports a `timeout` parameter in matching APIs, measured in **seconds** per its documentation. Example on supported versions:

~~~python
import regex

class RegexBudgetExceeded(Exception):
    pass

def bounded_match(pattern: str, text: str) -> bool:
    if len(pattern) > 128 or len(text) > 1024:
        raise ValueError("Input/pattern length exceeded")

    try:
        return regex.fullmatch(
            pattern,
            text,
            timeout=0.05  # 50ms, unit: seconds
        ) is not None
    except TimeoutError as exc:
        raise RegexBudgetExceeded("REGEX_TIMEOUT") from exc
~~~

### 14.2. Critical unit distinction

Passing `timeout=50` to an API measured in **seconds** does not mean 50 milliseconds. Never reuse the same numeric literal between .NET's `TimeSpan.FromMilliseconds(50)` and Python `regex`'s `timeout=0.05` without explicitly labeling units.

### 14.3. Not a complete drop-in replacement

`regex` introduces syntax and behavior differences from `re`. Test case folding/Unicode, group captures, lookaround/backreference semantics, version behavior, cancellation responsiveness, and exact exception types for your pinned version. Even with a built-in timeout, it **does not replace input caps and memory/CPU quotas**.

### 14.4. Never treat timeout as "regex matched"

A validator returning `True` when catching `TimeoutError` **fails open**. Return an outcome enum/exception separating timeout from no-match; callers can reject/quarantine and emit metrics.

### 14.5. Testing in constrained environments

Use reviewed synthetic patterns and short inputs inside a **CI job timeout and CPU cap**. Avoid relying solely on wall-clock assertions (which flake on CI runners). Test deterministic handler/exception mapping using mocks where appropriate.

## 15. Python hard stop: dedicated worker process

### 15.1. Why separate processes help more than threads

A Python thread running synchronous regex can continue burning CPU/GIL after the caller stops waiting. With a separate process, the parent can **terminate/kill the process** and reclaim resources after a deadline, provided the OS and sandbox permit it.

### 15.2. Educational example with multiprocessing

~~~python
import multiprocessing as mp
import re

def regex_worker(send_conn, pattern: str, value: str):
    try:
        result = re.fullmatch(pattern, value) is not None
        send_conn.send(("MATCH" if result else "NO_MATCH", None))
    except Exception:
        send_conn.send(("INVALID_PATTERN", None))
    finally:
        send_conn.close()

def bounded_regex_process(pattern: str, value: str) -> str:
    if len(pattern) > 128 or len(value) > 1024:
        return "INPUT_TOO_LARGE"

    # "spawn" creates a fresh process and works cross-platform
    # when code lives in an importable module.
    context = mp.get_context("spawn")
    recv_conn, send_conn = context.Pipe(duplex=False)

    job = context.Process(
        target=regex_worker,
        args=(send_conn, pattern, value)
    )
    job.daemon = True
    job.start()
    send_conn.close()

    try:
        job.join(timeout=0.1)  # Wall-clock deadline ~100 ms.
        if job.is_alive():
            job.terminate()
            job.join(timeout=0.05)
            if job.is_alive():
                job.kill()
                job.join(timeout=0.05)
            return "REGEX_TIMEOUT"

        if recv_conn.poll(0.01):
            status, _ = recv_conn.recv()
            return status
        return "WORKER_FAILED"
    finally:
        recv_conn.close()
        if job.is_alive():
            job.terminate()
            job.join(timeout=0.05)
~~~

### 15.3. Limitations to note clearly

- The sample must live in an **importable module** guarded by `if __name__ == "__main__":` when invoked; do not assume `spawn` works seamlessly inside notebooks/REPLs.
- Spawning a process per match carries **high startup overhead**, unsuitable for high-throughput routes; production uses a bounded worker pool with lifecycle/recycling, isolation, and quotas.
- `multiprocessing.Pipe`/`send` has serialization overhead; send only **minimal status values** as shown, never large raw payloads.
- `job.terminate()`/`kill()` are not hard millisecond-accurate synchronous guarantees; monitor **zombie/leaked processes, child descendants, cancellation, and OS limits**.
- Returning `"WORKER_FAILED"` must never be treated as `NO_MATCH` or `MATCH` in authorization.
- Never run the worker with privileges or secrets unneeded by external regexes.

### 15.4. Process isolation does not replace good regex discipline

If a workflow can use an RE2-like engine or safe non-regex parser, that is usually far better. Process sandboxing is for **cases that genuinely require complex syntax or user-defined patterns**, not a license for DoS-prone patterns everywhere.

## 16. JavaScript and Node.js: `RegExp` has no standard sync-match timeout

### 16.1. Event loop problem

~~~javascript
// DO NOT assume setTimeout will interrupt a running regex.
const result = riskyRegex.test(userInput);
setTimeout(() => console.log("deadline"), 50);
~~~

While `RegExp.test` blocks the **main JavaScript event loop**, timer callbacks wait until the synchronous call returns. `Promise.race` also **cannot preempt** a synchronous match running on the same thread.

### 16.2. Never confuse request timeouts with stopping CPU

A reverse proxy returning 504 or a client disconnecting does not free the Node event loop; the handler can keep blocking the entire server. This is especially severe for Node apps multiplexing many connections onto few event-loop threads.

### 16.3. Design choices

1. **Avoid ambiguous backtracking regexes**; use length caps and deterministic validators/parsers.
2. Consider an **RE2**-style engine/library where syntax and semantics fit.
3. If untrusted patterns must run, consider a **dedicated worker thread** so the main event loop can run timers and `terminate()`.
4. For higher risk, use a **child process/container** with CPU/memory quotas and network/filesystem least privilege.
5. Every approach needs **per-actor rates, max concurrent jobs, and queue budgets**.

## 17. Node.js Worker Threads: wait limits and worker termination

### 17.1. Worker isolated from the main event loop

This illustration spans two logical files for documentation only; do not create extra files in the repository. `regex-worker.mjs` represents an application module in the runtime/test environment.

~~~javascript
// regex-worker.mjs: processes only host-bounded inputs.
import { parentPort, workerData } from "node:worker_threads";

const { source, flags, candidate } = workerData;

try {
  const regex = new RegExp(source, flags);
  const matched = regex.test(candidate);
  parentPort.postMessage({
    status: matched ? "MATCH" : "NO_MATCH"
  });
} catch {
  parentPort.postMessage({ status: "INVALID_PATTERN" });
}
~~~

~~~javascript
// main.mjs: timeout on the parent event loop.
import { Worker } from "node:worker_threads";

export function matchInWorker(source, candidate, limitMs = 50) {
  if (
    typeof source !== "string" || source.length > 128 ||
    typeof candidate !== "string" || candidate.length > 1024
  ) {
    return Promise.resolve({ status: "INPUT_TOO_LARGE" });
  }

  return new Promise((resolve) => {
    let settled = false;
    const worker = new Worker(
      new URL("./regex-worker.mjs", import.meta.url),
      {
        workerData: {
          source,
          candidate,
          flags: ""
        }
      }
    );

    const finish = (status) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      resolve({ status });
    };

    const timer = setTimeout(() => {
      worker.terminate().catch(() => {});
      finish("REGEX_TIMEOUT");
    }, limitMs);

    worker.on("message", (message) => {
      worker.terminate().catch(() => {});
      finish(message?.status ?? "WORKER_FAILED");
    });
    worker.on("error", () => finish("WORKER_FAILED"));
    worker.on("exit", () => finish("WORKER_FAILED"));
  });
}
~~~

### 17.2. Why can the parent timer still run?

Because the regex executes on a **separate worker thread**, the parent event loop remains free to fire the timeout callback and call `worker.terminate()`. This is stronger than `Promise.race` on the main thread. Still, **do not treat it as a hard real-time deadline**, since worker termination, scheduling, and process-level resources remain subject to overhead.

### 17.3. Demo limitations

- This example **is not a sandbox for arbitrary JavaScript code**; it passes only a regex string and candidate into fixed worker code.
- `limitMs` must come from host policy with a valid range, never negative, `NaN`, or client-chosen values.
- Spawning a worker per match is expensive and can cause DoS if concurrency is unbounded. Production needs a **bounded pool, queue, and resource caps**.
- Since worker threads share the same OS process, process-level OOM or native bugs can impact the whole service. For fully untrusted inputs, an **isolated process** provides a stronger boundary.
- `worker.terminate()` does not necessarily release all resources before `finish` resolves; for guaranteed cleanup, **await termination, monitor leaks, and apply shutdown timeouts** in an outer orchestrator.
- If worker messages are not checked against an enum/schema, a faulty worker could emit unexpected statuses. In production, validate `status` against an allowlist and map explicitly.

### 17.4. Browser Web Workers

In browsers, a Web Worker can run regex off the UI thread so the parent can call `terminate()` on timeout. That prevents UI freezes, but **does not protect the server** if the same payload is also evaluated server-side; users can bypass or alter client code. Servers must enforce limits independently.

## 18. PCRE2: match/depth/heap limits are not wall-clock timeouts

### 18.1. PCRE2 limits

PCRE2 (Perl Compatible Regular Expressions 2) provides matching resource caps such as `pcre2_set_match_limit`, `pcre2_set_depth_limit`, and `pcre2_set_heap_limit` on the match context in supported versions/APIs. They bound **internal work/depth/heap**, **not a direct millisecond timer like .NET**.

### 18.2. C-style pseudocode

~~~c
// PSEUDOCODE: requires full compile/JIT/context/cleanup handling
// and version-specific return code checks per PCRE2 in use.
pcre2_match_context *ctx = pcre2_match_context_create(NULL);
pcre2_set_match_limit(ctx, 100000);
pcre2_set_depth_limit(ctx, 1000);
pcre2_set_heap_limit(ctx, 1024);

// rc = pcre2_match(code, subject, length, start, options, md, ctx);
// if rc == PCRE2_ERROR_MATCHLIMIT or other resource errors:
//     treat result as REGEX_RESOURCE_LIMIT, not NO_MATCH.
~~~

### 18.3. Do not treat `match_limit` as 50 ms

The same limit can take different times depending on CPU, JIT mode, pattern, and input. JIT has its own resource management behavior—**check exact APIs/versions and benchmark**. Apply **external worker/request deadlines** to bound wall-clock time at the system layer.

### 18.4. Error codes are critical outcomes

A match returning a resource-limit error must be recorded as `RESOURCE_LIMIT`. Never treat it as `NO_MATCH` in authz or input validation. Never swallow the error and silently retry the same pattern/input with a higher limit without an explicit policy.

## 19. PHP/PREG: backtracking limits are not wall-clock timeouts

### 19.1. Checking return values and errors

~~~php
<?php
// Illustrative only: ini_set depends on runtime/deployment policy.
ini_set('pcre.backtrack_limit', '100000');
ini_set('pcre.recursion_limit', '1000');

function validate_slug(string $text): bool {
    if (strlen($text) > 64) {
        return false;
    }

    $result = preg_match('/\A[A-Za-z0-9_-]{1,64}\z/D', $text);

    if ($result === false) {
        // Never treat parser/resource failure as no-match or match.
        error_log('REGEX_ENGINE_ERROR');
        return false;
    }

    return $result === 1;
}
~~~

### 19.2. Key points

- `pcre.backtrack_limit` and `pcre.recursion_limit` are PCRE cost settings, **not millisecond timeouts**. Actual effects depend on PHP/PCRE versions and JIT mode.
- `preg_*` APIs return distinct types (`1`, `0`, `false`); use **strict type checks** and `preg_last_error()`/`preg_last_error_msg()` to classify engine errors.
- Never suppress warnings with `@preg_match`; normalize errors and enforce policy.
- `strlen` measures bytes in PHP strings, useful for byte-based contracts; if you need Unicode code-point counts, check them separately.

### 19.3. Error classification example

~~~php
<?php
$result = preg_match('/\A[A-Za-z0-9_-]{1,64}\z/D', $input);

if ($result === false) {
    $code = preg_last_error();
    // Errors like backtrack/recursion/JIT stack limits
    // must be classified per runtime/version.
    http_response_code(422);
    exit;
}
if ($result !== 1) {
    http_response_code(422);
    exit;
}
~~~

Notice the example does not print raw `$input` into logs or responses. For complex regexes inside PHP workers, hard wall-clock stops require **verified service/process isolation or runtime watchdogs**, not just `set_time_limit`.

## 20. Go and RE2-like engines: avoiding catastrophic backtracking while still enforcing limits

### 20.1. Go `regexp`

Go's `regexp` implements **RE2-compatible** regular expressions, avoiding exponential backtracking across supported features. There is no common per-match timeout option on `regexp.Regexp.MatchString` like in .NET, as the engine uses a matching strategy with stronger worst-case bounds for ordinary regexes.

~~~go
package validation

import "regexp"

var slugPattern = regexp.MustCompile(
    `^[A-Za-z0-9_-]{1,64}$`
)

func ValidSlug(text string) bool {
    if len(text) > 64 { // len(string) measures bytes in Go.
        return false
    }
    return slugPattern.MatchString(text)
}
~~~

### 20.2. What Go regex does not support

RE2-compatible syntax omits backtracking features that are hard to bound, such as **backreferences and look-around assertions** supported by PCRE/Java/.NET. If migrating from PCRE patterns, run **compile validation and semantic regression tests**.

### 20.3. Do not treat `context.WithTimeout` as synchronous preemption

~~~go
// PSEUDOCODE: context cancellation does not interrupt
// a synchronous MatchString call.
ctx, cancel := context.WithTimeout(
    parentCtx, 50*time.Millisecond,
)
defer cancel()
matched := compiled.MatchString(input)
_ = matched
~~~

Here `ctx` **is not passed into `MatchString`**. Context deadlines help manage request lifecycles, but do not preempt synchronous regex execution. Even when avoiding catastrophic backtracking, enforce **input/pattern length and total work quotas**.

### 20.4. Rust `regex` and other alternatives

Finite-automata-based safe regex libraries (such as Rust's `regex` crate in its standard configuration) omit features like backreferences in exchange for strong worst-case guarantees. When switching engines, verify **syntax, Unicode, anchored matching, captures, and performance** on the exact version.

### 20.5. Linear time still depends on pattern size

"Linear-time matching" applies with respect to input length **for a given pattern/engine**, not O(1) compilation for huge patterns. A service letting users upload thousands of regexes still needs **bounded compile caches, max pattern bytes, and per-actor quotas**.

## 21. Choosing engines or isolation mechanisms by trust level

### 21.1. Decision matrix

| Scenario | Preferred design | Why |
| --- | --- | --- |
| Fixed pattern, short input, simple syntax | Typed validation or linear regex + input cap | Low overhead and easy to review |
| Fixed pattern with backtracking features | Refactor pattern; native timeout if available; tests | Shrinks worst case before relying on timeouts |
| Standard sync regex in Java/Node/Python API | Avoid complex patterns; RE2-like engine if compatible | Caller deadlines do not always stop CPU |
| User-defined patterns needing simple subset | Restrict syntax/compile with RE2-like engine + quotas | Eliminates many catastrophic backtracking sources |
| User-defined PCRE/backrefs mandatory | Separate worker process + CPU/memory/time quotas | Never risk web worker CPU starvation |
| Bulk file scanning | Bounded streaming/chunking + max matches + worker quotas | Files can be huge with many patterns |
| Authorization/WAF matcher | Semantic validation, deterministic paths if possible | Timeouts must never turn into allow |

### 21.2. There is no universal "timeout switch"

Never design a single `regexTimeoutMs=50` config expecting every language to enforce it identically. Create a **per-engine adapter** explicitly declaring:

~~~text
RegexEnginePolicy
  engine_name
  version
  supports_native_timeout
  supports_match_step_limit
  supports_hard_termination
  supported_syntax
  input_length_unit
  max_input
  max_pattern_length
  total_attempt_budget
  failure_mapping
~~~

### 21.3. Inspect actual execution paths

An application may use RE2 in its main validator while using JavaScript `RegExp` in a dependency or PCRE in the web server/WAF. Inventory **every call site**; never claim "the entire system migrated" just because one helper was updated.

## 22. User-supplied regexes: patterns as algorithm-controlling inputs

### 22.1. Do not limit only the input value

In a "create a regex search rule" feature, the user controls `pattern` too. A 20-character pattern can still exhibit severe worst-case behavior on backtracking engines, while a 200-character pattern may be trivial. **Pattern length caps are necessary but insufficient.**

### 22.2. Safer policies for dynamic regexes

- Allow only a **syntax subset** on an engine with predictable worst-case bounds.
- Cap pattern length in explicitly defined **bytes/code units**.
- Cap patterns per user/tenant and compilation/update frequency.
- Cap input bytes/records and match counts.
- Use **bounded compile/match workers**; never compile or match on the request-handling event loop.
- Maintain rule versions, owners, `active/quarantined/disabled` states, frequency metrics, and automatic disabling when over budget.
- Never let users control timeouts, CPU quotas, or worker concurrency.

### 22.3. A "regex linter" is not a complete oracle

Static analyzers can flag nested quantifiers and overlapping alternatives, but suffer **false negatives and false positives**, especially given engine-specific optimizations. A pattern passing lint still needs **engine selection + runtime resource quotas**.

### 22.4. Data access rights are independent of complexity

A user may search tenant A's logs, not tenant B's. The regex worker must receive **ACL-filtered data**; never rely on pattern metadata saying "do not return other tenants." Bound outputs and block side channels through logs or error messages.

### 22.5. Beware LLM-generated regexes

If an LLM generates a pattern for a user-defined alert, the host must **validate syntax, max length, require approval where needed, and run sandboxed**, never treating model output as trusted executable code. This is a trust boundary tied to **prompt injection and tool misuse** in this module.

## 23. Input validation: normalization, encoding, and length budgets

### 23.1. Byte length differs from character length

A string containing emojis can have:

- UTF-8 byte length larger than Unicode code-point count.
- JavaScript `string.length` measuring UTF-16 code units.
- Python `len(string)` measuring code points.
- Go `len(string)` measuring bytes; `utf8.RuneCountInString` measuring runes.

Policies must specify **units**. If HTTP ingress caps at 4 KiB while the regex validator caps at 1,000 characters, enforce both: a byte cap before decoding and a character cap before matching.

### 23.2. When does canonicalization matter?

If the app applies URL decoding or Unicode normalization, define **which representation the regex checks** and **which representation is used downstream**. Checking the raw string while decoding later can introduce newly meaningful characters.

### 23.3. Never decode in a loop

Do not decode URL/HTML entities repeatedly "until no escapes remain"; that can alter meaning and burn resources. Decode at the appropriate protocol layer **once per contract**, validate the canonical representation, and pass typed values downstream.

### 23.4. Regex timeouts do not replace parsers

If user input is JSON, XML, SQL fragments, URIs, or real email addresses, most languages have proper parsers/typed APIs. Never write complex regexes to parse **nested/recursive grammars** and patch them with timeouts. Proper parsers also expose **depth/node/size limits**.

### 23.5. Never raise the cap automatically on error

If input exceeds the cap, reject or route to a separate owned/quotaed ingestion job rather than silently re-running `regex` at double the length without total resource accounting. Dynamically relaxing limits from client inputs is a **resource budget bypass**.

## 24. Search and global matching: execution time multiplies

### 24.1. `test` vs `findAll`

A single `isMatch` may do minimal work, whereas a global search scans many start offsets or produces many matches. If a pattern can match the **empty string**, a custom loop failing to advance the index can loop infinitely.

### 24.2. Zero-progress loops

~~~python
# PSEUDOCODE: ensure offset always advances.
while offset < len(text):
    m = search_pattern(text, offset)
    if m is None:
        break

    handle_match(m)
    next_offset = m.end()

    if next_offset <= offset:
        # Empty match or zero advance:
        next_offset = offset + 1

    offset = next_offset
~~~

This is an illustrative pattern; real APIs may handle zero-length matches themselves. When writing custom loops, also enforce **max iterations, output limits, and per-request total budgets**.

### 24.3. Accounting by total match attempts

If an application tests 50 patterns per log line across 100,000 lines, total match calls reach 5 million even when each match takes under 1 ms. Cap **patterns per tenant, lines per batch, emitted matches, CPU quotas, and queue backlogs**.

### 24.4. Regex as routing/filtering

A router testing patterns sequentially incurs cost proportional to rule count. Enforce **maximum rules per request**, bounded compiled-pattern caches, and per-tenant routing isolation. Never let one user prepend pathological patterns ahead of everyone else's rules.

## 25. Concurrency, queues, and backpressure

### 25.1. One timeout easily multiplies into many

If one request causes a 50 ms CPU match, an actor sending 100 requests/s creates **5 CPU-seconds/s** of demand. This is simple budget arithmetic, not a prediction for every engine; actual CPU depends on scheduling and overhead.

### 25.2. Using semaphores/worker pools

~~~text
maxConcurrentRegexJobs = 4
maxQueueLength = 32
maxQueueWait = 20ms
maxMatchWork = 50ms or equivalent steps
maxTotalRequestRegexWork = 100ms
perActorQuota = configured limit
~~~

Values are illustrative. When the queue is full, **reject/backpressure** rather than spawning unbounded threads/processes. When a job cancels, release permits and clean up workers per contract.

### 25.3. Multi-tenant fairness

A tenant with many rules or heavy inputs must not starve the shared worker pool. Use **per-tenant concurrency, weighted fair queues, or dedicated quotas**. Test starvation when one tenant continuously drives timeouts.

### 25.4. Timeouts may not release slots immediately

If the caller returns a timeout error while the engine keeps running on a background thread, releasing the permit prematurely lets the system admit more work while old CPU burn continues. **Release worker capacity only according to actual task completion**, or kill/quarantine the worker before returning the slot to the pool.

### 25.5. Retry storms and dead-letter queues

If a queued job triggers a regex/input timeout and the queue auto-retries the same payload indefinitely, the service DoSes itself. Use **bounded retries, backoff, dead-letter/quarantine queues, idempotency, and manual review** for offending patterns or records.

## 26. Cancellation semantics and lifecycle

### 26.1. States to distinguish

~~~text
CREATED -> QUEUED -> RUNNING -> SUCCEEDED
                    |         -> NO_MATCH
                    |         -> TIMED_OUT
                    |         -> CANCEL_REQUESTED
                    |         -> TERMINATED
                    |         -> FAILED
~~~

`CANCEL_REQUESTED` does not mean `TERMINATED`. Measuring when the caller sent its response does not prove actual execution stopped.

### 26.2. Cancellation propagation

HTTP client disconnects, API deadlines, worker queue cancellations, and process supervisors must share an observable **lifecycle**. When an engine lacks interruption support, **process isolation** provides a stronger stop boundary.

### 26.3. Cleanup and external resources

Ideally, a regex worker is side-effect-free. If it holds open files, DB connections, or network requests, forced termination can leave inconsistent state. Keep regex tools **pure/stateless**, separate match results from side-effecting services, and commit business changes only after a verified `MATCH`.

### 26.4. Never retry after an action already occurred

Using a regex to gate sending an email or writing to a DB and timing out *after* performing the side effect indicates broken ordering. **Validate/match first**, then authorize and act; wrap writes in transactions or idempotency where applicable. Tests must assert **zero side effects on timeout**.

### 26.5. Deadlines for cleanup

Process cleanup, job reaping, and log flushing also need their own budgets. Never call an unbounded `waitFor()` on error paths and hang the worker request after reporting timeout. A supervisor can finish async cleanup **per runtime mechanisms**, provided the service tracks slots/quotas accurately and never claims stopped until confirmed.

## 27. Regex timeouts and security decisions: truly failing closed

### 27.1. Validation

~~~text
Input passes regex -> continue schema/business authorization.
Input fails regex -> reject.
Regex errors/timeouts -> reject or return dedicated error.
~~~

There is no "timeout => accept" branch in security-critical validation.

### 27.2. Authorization matchers

Suppose an app uses regexes to match resource paths against policy. A timeout means **authorization could not be proven**, so deny or return a temporary error per policy. Avoid user-controlled patterns in access-control engines; prefer **typed resource scopes/prefix/path-segment matching** over arbitrary regexes.

### 27.3. WAF/abuse screening

A WAF risks availability if every timeout blocks traffic broadly. Build defense in depth: **per-rule resource caps, pattern review, rate limiting, per-rule circuit breakers, audited emergency kill switches, and multi-layer protections**. Design traffic fail-safe policies from your threat model rather than copying a blanket rule.

### 27.4. Search and analytics

If a regex times out during log search, never return `"matches":[]` claiming zero hits exist. Return `"status":"incomplete"` or `"REGEX_TIMEOUT"` clearly so users can narrow queries or run an async job.

### 27.5. Authentication

Never let a regex timeout skip an auth check or fall back to a looser check. More fundamentally, **regex should not be the primary authentication mechanism**; use proper parsers and cryptographic verification.

## 28. Test oracles: when is a regex timeout actually effective?

### 28.1. Do not look only at HTTP status

| Oracle | What to verify |
| --- | --- |
| **Correctness** | Valid input accepted; invalid input rejected |
| **Timeout classification** | Timeout separated from no-match, invalid pattern, infra error |
| **CPU release** | Worker stops burning CPU shortly after caller returns error |
| **Memory release** | No leaked buffers, processes, or cache entries |
| **Concurrency** | Worker slots actually freed upon termination |
| **No side effects** | No DB writes or emails sent when match is inconclusive |
| **Input bounds** | Over-cap patterns/inputs rejected before matching |
| **Operation budget** | Many small matches combined still respect request quota |
| **Tenant fairness** | Other tenants retain worker capacity |
| **Privacy** | No raw payloads/secrets logged on timeout |

### 28.2. Do not test with heavy payloads on shared machines

Use **bounded synthetic inputs**, small time budgets, dedicated runners, OS resource quotas, and hard CI timeouts. Generate only enough input to **trigger behavior in a sandbox**; never create multi-million-character payloads or run against shared production workers.

### 28.3. Test two independent layers

1. **Unit determinism:** mock the regex adapter to return `MATCH`, `NO_MATCH`, `TIMEOUT`, and `RESOURCE_LIMIT`; test mapping, zero side effects, and metrics.
2. **Integration reality:** run the real engine/worker in a bounded environment; verify actual timeout/termination behavior and positive cases.

### 28.4. Time measurements are inherently flaky

Wall-clock latency varies with CPU scheduling, GC, JIT, container quotas, and CI noise. Avoid strict assertions like "50 ms ±1 ms" unless your runtime and profiler warrant it. Assert **eventual termination within a bounded outer watchdog**, accurate event classification, and no runaway execution.

### 28.5. Stop the test if the worker ignores limits

The test harness needs an **outer timeout higher than the internal budget**, process/thread quotas, and cleanup. If the engine timeout fails, the parent must **kill the isolated worker** instead of hanging the CI job.

## 29. Illustrative unit tests: separating timeout from verification result

### 29.1. Typed outcome model

~~~python
from enum import Enum

class MatchOutcome(Enum):
    MATCH = "MATCH"
    NO_MATCH = "NO_MATCH"
    TIMEOUT = "TIMEOUT"
    ERROR = "ERROR"

def security_validation(outcome: MatchOutcome) -> bool:
    # Only an actual match can pass the regex step.
    if outcome is MatchOutcome.MATCH:
        return True
    if outcome in (
        MatchOutcome.NO_MATCH,
        MatchOutcome.TIMEOUT,
        MatchOutcome.ERROR,
    ):
        return False
    raise ValueError("Unknown regex outcome")
~~~

This function verifies the **regex step** and does not replace other authorization or typed validation checks.

### 29.2. Unit tests with mocked outcomes

~~~python
def test_timeout_does_not_allow_access():
    assert security_validation(MatchOutcome.TIMEOUT) is False

def test_engine_error_does_not_allow_access():
    assert security_validation(MatchOutcome.ERROR) is False

def test_nonmatch_is_rejected():
    assert security_validation(MatchOutcome.NO_MATCH) is False

def test_only_match_passes_regex_step():
    assert security_validation(MatchOutcome.MATCH) is True
~~~

No real ReDoS is needed in these unit tests. Integration tests verify the adapter maps engine timeouts to `MatchOutcome.TIMEOUT`.

### 29.3. Testing zero side effects

~~~python
class RecordingWriter:
    def __init__(self):
        self.writes = 0

    def save(self, record):
        self.writes += 1

def handle_request(regex_result, writer):
    if not security_validation(regex_result):
        return {"status": "rejected"}
    writer.save({"approved": True})
    return {"status": "accepted"}

def test_timeout_prevents_side_effect():
    writer = RecordingWriter()
    response = handle_request(MatchOutcome.TIMEOUT, writer)
    assert response["status"] == "rejected"
    assert writer.writes == 0
~~~

This stub checks ordering, not full transaction or authorization logic. Real services need DB integration tests and audits where outcomes gate sensitive writes.

### 29.4. Catching exact exception types

Never catch all exceptions and return `True` or `None` for callers to interpret as allow. Classify system failures **distinct from regex timeouts** as `INFRA_ERROR`, with redacted logging and contract-defined client errors.

### 29.5. Testing adapters with an injected clock

For custom step-counting matchers, inject a **clock/step counter** and assert termination on budget exhaustion. Never assume standard Java/Python regex APIs support clock callbacks if they do not expose them.

## 30. Testing pattern scaling safely

### 30.1. Why measure growth across input lengths?

A regex may finish quickly on 16 characters yet spike sharply from 16 to 32; a linear pattern grows steadily. Measuring **scaling trends** flags candidates for review, though **it does not formally prove complexity bounds**.

### 30.2. Bounded procedure

1. Pick authorized test patterns containing no production secrets.
2. Run inside an isolated test worker with an outer watchdog.
3. Set total CPU time, memory, max input bytes, and max iterations.
4. Start with tiny strings and increment in small bounded steps.
5. Stop immediately once a fraction of the resource budget is hit; never chase the "longest possible" input.
6. Record engine/version/JIT mode, CPU class, pattern ID, and input length without logging raw input.
7. Compare against a safe baseline and verify semantics on valid/invalid inputs.
8. If superlinear growth appears, **refactor or use an RE2-like engine** rather than simply raising the timeout.

### 30.3. Do not treat small extrapolations as universal laws

Doubling from 16→32 characters can reflect startup/JIT noise; a single 10x jump does not always prove exponential regex behavior. Combine code review, static tools, and multiple bounded measurements to avoid false confidence.

### 30.4. Test compilation separately

For dynamic patterns, measure `compile` and `match` separately. A service safe at matching can still be DoSed by compiling thousands of patterns; enforce **max length/complexity, compiled pattern caps, bounded LRU caches, and rate limits**.

### 30.5. Positive cases and correctness

When changing engines or patterns to fix ReDoS, test valid strings, Unicode, newlines, multiline mode, global matches, and capture groups. A broken pattern that always returns `false` avoids ReDoS at the cost of **availability and correctness regressions**.

## 31. Regex timeout and ReDoS test matrix

| Category | Fixture/condition | Expected oracle |
| --- | --- | --- |
| Valid input | Contract-compliant slug/identifier | MATCH, no timeout |
| Invalid input | Characters outside allowlist | NO_MATCH, no crash |
| Empty input | Per schema | Handled per semantics |
| Length boundary | N-1, N, N+1 | Over-cap rejected before matching |
| Multi-byte UTF-8 | Characters vs byte count | Measured in exact contracted unit |
| Unicode normalization | Canonical equivalence | Validated on right representation |
| Nested repetition pattern | Small synthetic input | Bounded behavior / complexity reviewed |
| Overlapping alternatives | Small synthetic input | Does not hang test runner |
| Unsupported lookaround | RE2-like engine | Controlled compile rejection |
| Backreference migration | Engine switch | Semantic differences tested |
| Invalid pattern syntax | Unbalanced group | `INVALID_PATTERN`, no infinite retry |
| Large pattern | Exceeds compile cap | Rejected before compile |
| Many patterns/request | Large pattern list | Rejected / quota enforced |
| Many records | Batch import | Total work bounded |
| Empty-string global match | Zero-length captures | Loop advances, max iterations enforced |
| Huge result count | Find-all match | Output/result cap enforced |
| Native timeout | .NET or supporting library | Timeout caught, never accepted |
| PCRE match limit | Hits step/depth/heap limit | `RESOURCE_LIMIT`, not `NO_MATCH` |
| Java Future cancel | Sync regex may not stop | Does not claim hard termination |
| Python `re` + async timeout | Sync regex in event loop | Does not block event loop |
| Node `Promise.race` same thread | Sync regex | Timer not treated as preemption |
| Dedicated Node worker | Controlled synthetic matcher | Timeout + termination observed |
| Worker thread leak | Termination path | No leaked workers/capacity |
| Python isolated process | Bounded match | Terminated/reaped inside outer watchdog |
| Python `regex` timeout | Supported version | Seconds unit and exception type verified |
| PHP preg resource error | Backtrack/recursion limit | `preg_last_error` checked |
| Go RE2-like | Supported pattern | Semantics preserved, input bounded |
| Engine upgrade | Version/JIT config change | Regression corpus PASS |
| Caller deadline only | Future/Promise/HTTP timeout | Caller return not confused with CPU stop |
| Worker crash/OOM | Isolated worker | `ERROR`, no permission bypass |
| Request aborted | Client cancel | No orphaned job left behind |
| Queue full | Many concurrent requests | Backpressure and quotas act |
| Tenant fairness | Tenant A triggers timeouts | Tenant B retains capacity |
| Retry storm | Timed-out job retried | Max retries + quarantine |
| Compile storm | Unique dynamic patterns | Compile rate/cache cap |
| Pattern cache growth | Many distinct patterns | Eviction and memory cap |
| Security-validation timeout | Authz/validation | Deny/incomplete, never allow |
| Search timeout | Unfinished query | Never reports "0 hits" as complete |
| WAF rule timeout | Synthetic traffic | Protection and availability per policy |
| No side effects | Timeout before DB write | DB spy count = 0 |
| Logs privacy | Input has fake PII | Zero raw payload in logs |
| Legitimate near-limit input | Long valid product data | No over-rejection outside contract |

### 31.1. The same pattern can produce different results across engines

Record **engine name/version/options/JIT/culture/Unicode mode, timeout unit, and length representation unit**. Passing on an RE2-like engine does not replace tests on PCRE or Java.

### 31.2. Do not require dangerous stress tests in PRs

Use **mock adapters for timeout/cancellation**, bounded fixtures for parsers/engines, and **dedicated CI runners with outer watchdogs/CPU quotas** when real measurement is required. Never send giant payloads to shared runners or live systems.

### 31.3. Positive tests protect correctness

After refactoring a regex for performance, verify positive/negative inputs, captures, Unicode, and multiline/global flags—not just "it didn't time out." A validator that always returns `false` avoids ReDoS while breaking core functionality.

## 32. Observability: tracking time and status without storing payloads

### 32.1. Structured event

~~~json
{
  "event": "regex_match_budget_exceeded",
  "operation": "profile.validation",
  "patternId": "profile-slug-v2",
  "engine": "example-engine",
  "engineVersion": "example-version",
  "policyVersion": "regex-budget-v3",
  "outcome": "REGEX_TIMEOUT",
  "inputLength": 128,
  "lengthUnit": "bytes",
  "budgetMs": 50,
  "contentIncluded": false
}
~~~

This is **illustrative data**; `budgetMs` is valid only when an actual time budget exists. Never log a PCRE step limit as a wall-clock timeout unless wall-clock time is measured separately.

### 32.2. Metrics

- Regex match attempts/second, compile attempts, and calls/request.
- Match latency p50/p95/p99 by operation/pattern version.
- Rates of `MATCH`, `NO_MATCH`, `TIMEOUT`, `RESOURCE_LIMIT`, and `INVALID_PATTERN`.
- Worker CPU/heap/GC, child process counts, and terminate/kill/reap counts.
- Queue depth, active permits, wait latency, and rejected/quarantined jobs.
- Per-actor quota usage and tenant fairness without high-cardinality labels.
- Pattern migration failures, false positives, and legitimate rejections.
- API latency/error rates and worker saturation.

### 32.3. Never use raw regexes as metric labels

User-defined patterns can contain PII and explode metric cardinality. Use **server-generated stable pattern IDs**, operation enums, policy versions, and bounded input-length buckets. Keep raw payloads out of public errors.

### 32.4. Rising timeout rates have many causes

Increases can come from new legitimate workloads, CPU throttling, GC, version/JIT upgrades, pattern bugs, or abuse. Correlate **deployments, CPU/memory, queues, actor quotas, input-length histograms, and pattern versions** before classifying an incident.

### 32.5. Zero timeouts does not mean zero risk

Metrics may be broken, call sites uninstrumented, or requests timing out at the gateway before regex metrics record. Check instrumentation coverage, collector health, and synthetic probes.

## 33. Alerting, quarantine, and operational response

### 33.1. Multi-signal alerting

A single timeout rarely proves abuse; hundreds of timeouts paired with CPU saturation and worker backlogs are far stronger signals. Alert on combinations of **timeout rate, active jobs, CPU, queue depth, and impact on legitimate requests**.

### 33.2. Example response playbook

| Symptom | Action |
| --- | --- |
| New rule times out repeatedly | Quarantine rule, notify owner for triage, roll back |
| P99 rises after engine upgrade | Compare version/JIT/options, run bounded profiling |
| Client sends repeated timeout inputs | Apply rate limits and per-actor quotas |
| Caller returns timeout while CPU climbs | Inspect cancellation and worker cleanup |
| Queue fails to drain | Shed load, bound pool, route to dead-letter |
| False positives on valid input | Update contract/pattern via review; never silently truncate |
| Frequent worker crashes | Audit isolation resource caps and cancellation |

### 33.3. Never "quick-fix" with huge timeouts

Increasing limits tenfold may let one slow legitimate request pass while handing bad requests ten times the CPU budget. Prefer **simplifying patterns, choosing appropriate engines, input caps, concurrency quotas, and isolating heavy workloads**.

### 33.4. Provide per-rule kill switches

For user/tenant-authored patterns, support `active/quarantined/disabled` states, versioning, ownership, and auditing. Never disable all security scanning merely because one rule is slow without formal policy/approval.

## 34. Triage workflow for suspected ReDoS

### Step 1 — Identify the call site

Does compilation/matching run in a controller, worker, WAF, log parser, or tool? Record input source, pattern owner, engine/version/flags, and business sink.

### Step 2 — Identify control surfaces

Does an attacker control input, pattern, attempt count, log/file size, or worker concurrency? Even a code-owned pattern is vulnerable if input is user-controlled.

### Step 3 — Check pre-regex limits

Bytes/characters, decoding, pattern size, max rules, concurrency/rate, and total work. Does silent truncation allow validation bypass?

### Step 4 — Classify the timeout mechanism

Engine-native timeout, step limit, caller wait, or worker termination? Verify CPU actually stops; never infer it from HTTP 504 or `Promise.race`.

### Step 5 — Inspect failure behavior

Is timeout mapped to `MATCH`/`NO_MATCH` incorrectly? Do DB/notification side effects happen before matching completes? Is there a retry storm?

### Step 6 — Measure resources

CPU time, thread/process counts, queue backlogs, memory, and p99. Combine with request rate to assess DoS amplification.

### Step 7 — Reproduce in a sandbox

Use bounded synthetic inputs, outer watchdogs, OS quotas, and disposable tenants; never run stress payloads against production or shared runners.

### Step 8 — Fix the root cause

Refactor patterns or adopt a linear engine/parser where possible; add native timeouts/isolation, input/attempt budgets, deterministic fail-closed handling, and backpressure.

### Step 9 — Regression tests

Maintain a positive/negative corpus, timeout/worker cleanup tests, tenant fairness, zero side effects, and library compatibility tests.

### Step 10 — Conclude strictly from evidence

Distinguish `POTENTIAL_REDOS` (static red flag), `SLOW_MATCH_OBSERVED`, `RESOURCE_EXHAUSTION_CONFIRMED`, and `INCIDENT_CONFIRMED`. Do not claim confirmed exploitation without matching impact/observation evidence.

## 35. Case study: email validator times out and "passes"

### 35.1. Context

An app uses a complex email regex whose backtracking spikes on malformed input. A developer handles timeout:

~~~csharp
// AVOID:
try
{
    return complexEmailRegex.IsMatch(input);
}
catch (RegexMatchTimeoutException)
{
    return true; // fail open
}
~~~

### 35.2. Two independent flaws

The pattern/engine burns CPU, while the exception handler turns **unknown** into **validation success**. Email syntax regexes also fail to prove mailbox ownership.

### 35.3. Fix

Use a typed parser/validator per contract with an input cap rather than an "all-in-one email regex"; if an engine timeout is needed, map timeouts to rejection or validation-unavailable. Verify ownership via an independent workflow, not regex.

### 35.4. Test

Inject/mock a timeout and assert **never accepted** and zero side effects. Positive tests for valid emails must PASS. Run a separate integration test with the real engine in a sandbox to measure CPU.

## 36. Case study: Node.js `Promise.race` fails to stop synchronous regex

### 36.1. Context

~~~javascript
// AVOID: regex.test runs synchronously before the timer can execute.
function fakeTimeout(regex, input) {
  return Promise.race([
    Promise.resolve(regex.test(input)),
    new Promise((resolve) => {
      setTimeout(() => resolve("TIMEOUT"), 50);
    })
  ]);
}
~~~

### 36.2. Problem

`regex.test(input)` runs on the **main event loop**. If slow, the timer never fires until the synchronous call finishes. A Promise wrapper provides zero preemption.

### 36.3. Fix

Refactor the pattern and cap input length; use an RE2-like engine or worker thread/child process with bounded concurrency, outer deadlines, and cleanup. Keep secrets out of regex workers.

### 36.4. Oracle

The parent event loop stays responsive to health checks; the worker runs off the main thread and is terminated/reaped on timeout. Never assert only that the Promise resolved to `"TIMEOUT"`.

### 36.5. Never spawn unbounded workers

Even if each worker can be terminated, spawning hundreds concurrently causes DoS. Gate behind **pool size, queue caps, process/thread lifetimes, and tenant fairness**.

## 37. Case study: dynamic regex search across multi-tenant logs

### 37.1. Context

Tenants upload patterns to search logs. Complex regexes run across thousands of lines, many rules, and file imports containing externally controlled data.

### 37.2. Dual risk

One slow match spikes CPU, while **match count = rules × records × search attempts** multiplies total work. In a shared worker pool, other tenants suffer starvation.

### 37.3. Fix

Accept only an allowed regex subset on an RE2-like engine where compatible; cap pattern bytes/count/compile rate, per-line bytes, max results, per-tenant worker quotas, and request deadlines. Timeout → `QUERY_INCOMPLETE` or quarantine rule, **never returning zero matches as a complete answer**.

### 37.4. Test

Using two synthetic tenants, run tenant A with many rules inside quota tests while tenant B runs normal queries. Assert B retains capacity, A is bounded/quarantined, and logs do not leak across tenants.

## 38. Case study: screening timeout treated as "clean"

### 38.1. Context

An app screens a sensitive field via regex, catches timeouts, and returns `False`. An outer layer interprets `False` as "nothing blocked" and allows the action.

~~~python
# UNSAFE PSEUDOCODE:
try:
    flagged = regex_engine_match(policy, content)
except RegexTimeout:
    flagged = False
~~~

`RegexTimeout` is only an illustrative name here, **not a standard universal exception**.

### 38.2. Fixed outcome model

~~~text
MATCH           -> policy action
NO_MATCH        -> continue remaining checks
TIMEOUT         -> deny / quarantine / manual review
ENGINE_ERROR    -> configured safe failure
~~~

### 38.3. Test

Unit tests mock timeout and assert **no allow/no write**. Integration tests verify worker CPU is released. Positive tests with normal inputs ensure legitimate traffic is not over-blocked by overly tight thresholds.

### 38.4. Availability note

If every timeout fails closed, attackers might trigger timeouts to deny service; the sustainable fix is **fixing patterns, rate limiting, and isolating workers**, never failing open.

## 39. Roadmap for rolling out regex timeouts in production

### Step 1 — Inventory regex call sites

Locate **regex compile/match/search/find-all/replace** calls across controllers, middleware, validators, routers, logging agents, import jobs, WAFs, feature flags, user-defined rules, and LLM tool runtimes. Do not just grep for `Regex` or `re.`; dependencies may invoke regexes indirectly.

### Step 2 — Classify pattern and input sources

For each call site, record: **code-owned vs user-controlled pattern, input source, matching API, engine version, flags, input length, invocation count, tenant scope, and business decision**. Flag matchers affecting authz, validation, anti-abuse, or side effects.

### Step 3 — Define correct failure behavior

Define `MATCH/NO_MATCH/TIMEOUT/ENGINE_ERROR` outcomes and failure contracts. If regex gates authorization, timeout **must not** map to allow. If used for search, timeout returns incomplete/error, never 0 hits as conclusive.

### Step 4 — Enforce input/pattern caps before regex

Cap body/file bytes, decode once, validate typed schemas, cap input length in explicit units, and cap pattern length. Never truncate input and silently accept when the contract requires full matching.

### Step 5 — Refactor patterns before leaning on timeouts

Audit nested ambiguous quantifiers, overlapping alternatives, repeated optional groups, and unneeded features. Prefer fixed grammars, typed parsers, or RE2-like engines with matching semantics where feasible.

### Step 6 — Select real timeout mechanisms

- .NET: native match timeout, consider `NonBacktracking` per version/syntax.
- Java/Python stdlib/JS sync: never treat `Future`, `async`, or `Promise` as hard stops.
- Python third-party `regex`: verify timeout units/exceptions/version.
- PCRE2/PHP: step limits are not wall-clock deadlines.
- User-defined PCRE/legacy matchers: isolated worker processes with quotas and termination.

### Step 7 — Cap total work and concurrency

Cap matches/request, patterns, batch records, global/per-tenant workers, queue depth, wait deadlines, and retry counts. Never rely on a per-match timeout as a total budget.

### Step 8 — Design cancellation and cleanup

On request abort, worker timeout, or process failure, ensure **kill/reap, timely capacity release, zero leaked child processes**, and metrics. If a synchronous call cannot be interrupted, keep it off critical request threads.

### Step 9 — Test behavior and security oracles

Unit test outcome mapping, fail-closed paths, and zero side effects. Integration test with the real engine in a bounded sandbox: verify CPU stops, worker cleanup, and positive/negative semantics. Test tenant fairness, queue saturation, and tool-job timeouts.

### Step 10 — Canary and observe

Roll out policies per route/pattern, tracking version, p99, timeout rate, worker count, legitimate error changes, and resource usage. Maintain rollback plans and owned/audited pattern kill switches.

### Step 11 — Manage exceptions

A legitimate workflow requiring large inputs should use a **separate batch/async profile** with quotas and approvals rather than loosening global limits. Exceptions must carry scope, owner, and expiration, plus extra input/CPU quotas.

### Step 12 — Re-verify on library/engine upgrades

Engine versions, JIT, and Unicode behavior can alter performance and semantics. Gate CI security checks with **regex policy tests** including positive corpora, bounded complexity tests, and cleanup assertions on the real runtime.

### 39.1. Sample regex operation profile

~~~yaml
# PSEUDOCODE POLICY, not config for a specific regex engine.
id: user-search-v2
owner: search-team
engine: re2-compatible
patternSource: approved-user-rule
inputSource: authorized-tenant-logs
maxInputBytesPerRecord: 4096
maxPatternBytes: 256
maxPatternsPerRequest: 5
maxMatchesPerRequest: 100
maxConcurrentJobsPerTenant: 2
queueWaitBudgetMs: 20
execution:
  mode: bounded-worker-pool
  timeoutBehavior: incomplete-query
onEngineError: reject
metrics:
  includeRawPattern: false
  includeRawInput: false
~~~

This is a **policy example**: fields are not native APIs of Go/RE2/.NET or any CI vendor. Verify that actual code enforces each field and records the policy version.

## 40. Common misconceptions

**"HTTP timeouts interrupt running regexes."** Not guaranteed. The gateway may return 504 while the backend matcher keeps holding CPU.

**"Promise.race gives JavaScript synchronous regexes a timeout."** False. A timer on the same event loop cannot run while `RegExp.test` blocks it.

**"Java `Future.get(timeout)` always kills the matcher."** No. It may only stop waiting; cancel/interrupt does not guarantee the regex engine halts.

**"Python `asyncio.wait_for` makes `re.search` asynchronous."** No. Synchronous regex on the event loop still blocks the loop.

**"Setting a timeout on the caller is enough."** No. Verify whether the worker actually stopped or keeps burning CPU.

**"`RegexMatchTimeoutException` means no match."** No. It means matching did not conclude within budget.

**"Timeouts can treat input as valid to preserve availability."** Never in validation/authz; failing open causes bypasses.

**"PCRE `match_limit` equals 50 ms."** No. Match limit counts internal engine steps, not absolute wall time.

**"`pcre.backtrack_limit` solves all ReDoS in PHP."** No. It is not a wall-clock timer, and other resource-exhaustion paths remain.

**"Go RE2 can never suffer DoS."** No. It avoids common catastrophic backtracking, but large inputs, many rules, compile storms, and concurrency can still overload systems.

**"RE2 supports all PCRE patterns."** No. Backreferences and lookarounds are examples without equivalent support.

**".NET NonBacktracking is always identical to backtracking mode."** No. Syntax, captures, and semantics need compatibility testing.

**"Every nested quantifier is a confirmed vulnerability."** No. Ambiguity, inputs, engine optimizations, and matching semantics determine worst cases; static patterns are review flags.

**"Short regexes are always safe."** No. Short patterns can still backtrack heavily or be invoked excessively often.

**"Short inputs cannot cause ReDoS."** Not unconditionally. Pattern compilation, attempt counts, and concurrency matter; thresholds must be measured.

**"Limiting pattern length alone is enough."** No. You also need engine choice, allowed syntax, input length, and total work caps.

**"Limiting input length alone is enough."** No. User-created patterns, batch counts, or compile costs can still be massive.

**"A 50 ms timeout means exactly 50 ms of CPU used."** No. Scheduling, GC, native timing, cleanup, and clock choices vary actual usage.

**"Raising the timeout to 5 seconds fixes ReDoS."** No. It usually gives malicious requests more CPU, worsening DoS.

**"A regex fast on a developer laptop is safe."** No. Data distributions, platforms, load, engine versions, and input scaling differ.

**"Test only invalid inputs."** No. After refactoring or migrating engines, verify legitimate matches and captures.

**"Truncating input is a harmless defense."** No. It may accept a valid prefix while dropping an invalid suffix or breaking business validation.

**"`fullmatch` is the same as `search`."** No. `search` finds substrings; `fullmatch` requires matching the whole string. Switching APIs changes policy.

**"Patterns from internal config are unconditionally trusted."** No. Config may hold values from admin UIs, partners, or dependencies; require owners, reviews, and limits.

**"LLM-generated regexes can be treated as trusted code."** No. Model output is a proposal/data needing syntax/feature validation and sandboxing.

**"Once a worker times out, its slot can be freed immediately."** Not if the worker is still running; that overcommits CPU.

**"Killing a process has zero cost."** No. Spawning, IPC, cleanup, zombies/descendants, and memory quotas all carry overhead.

**"No rate limit needed because every match has a timeout."** False. Repeated attempts under the timeout can still saturate CPU.

**"A single timeout proves an attacker is targeting us."** No. It could be new legitimate data, CPU contention, or a regression.

**"Zero timeout metrics prove there is no ReDoS."** No. Telemetry may miss call sites or lack adequate tests.

**"Just log the raw string for debugging."** No. That risks PII/secret leaks, log amplification, and stored XSS in log viewers.

**"Catching all exceptions and returning false is always safe."** Not if callers treat `false` as "clean" in screening/authz; keep `TIMEOUT` distinct.

**"Timeouts do not affect correctness."** No. Callers must handle incomplete outcomes and avoid false positives/negatives outside contract.

**"Linting the pattern is enough."** No. Static regex analysis has false negatives; runtime budgets remain essential.

**"A find-all scan needs no limits if the regex is linear."** No. Match counts and output bytes can still explode.

**"Check regexes only in HTTP controllers."** No. Webhooks, queues, logs, parsers, and tool libraries also embed matchers indirectly.

**"Thread cancellation is as safe as killing a process."** No. Shared-state threads are hard to terminate safely; process boundaries are stronger when needed.

**"Regex timeouts replace SQLi/XSS prevention."** No. Regex controls are data/algorithm resource bounds; SQL still needs binding, HTML needs output encoding, and tools need authorization.

## 41. Pre-merge / pre-deployment checklist

1. **Use case:** Is the regex used for validation, search, routing, WAF, logging, or authz?
2. **Call sites:** Are all compile, search, match, replace, and find-all paths inventoried?
3. **Pattern owner:** Does the pattern come from code, user, partner, file, or LLM?
4. **Input source:** Which data is controlled by less-trusted actors?
5. **Reachability:** Can untrusted input actually reach this matcher?
6. **Engine:** Are engine, version, and syntax flags verified?
7. **Regex mode:** Are search vs fullmatch vs find-all semantics right?
8. **Anchoring:** Does the pattern avoid accidentally matching only a prefix?
9. **Complexity:** Are nested repetitions and overlapping alternatives reviewed?
10. **Feature need:** Are backreferences/lookarounds truly needed?
11. **Simple parser:** Could a typed parser/allowlist replace the regex?
12. **NonBacktracking:** Is a linear engine/mode used where compatible?
13. **Compatibility:** Did engine migration pass positive/negative/capture tests?
14. **Input size:** Are max input bytes/chars enforced before matching?
15. **Length unit:** Are bytes, UTF-16 units, or code points explicitly defined?
16. **Encoding:** Are Unicode, canonicalization, and decode stages accurate?
17. **No truncation:** Is silent input truncation before acceptance avoided?
18. **Pattern length:** Are user-defined patterns capped before compile?
19. **Pattern features:** Is an allowed regex syntax subset enforced?
20. **Pattern count:** Are max patterns per request/tenant enforced?
21. **Compile rate:** Is unique pattern compilation quota-limited?
22. **Compiled cache:** Are cache size and eviction bounded?
23. **Match attempts:** Are max calls per request/job defined?
24. **Find-all:** Are max matches/output bytes capped to avoid amplification?
25. **Zero-length matches:** Do custom loops always advance?
26. **Native timeout:** Does the engine natively support real timeouts?
27. **Timeout units:** Are milliseconds, seconds, and steps documented?
28. **Timeout semantics:** Does the matcher actually stop, or does only the caller stop waiting?
29. **Cancellation:** Is it verified whether the engine actually honors cancel/interrupt?
30. **Worker isolation:** Are risky regexes kept off critical event loops?
31. **Process sandbox:** Do workers have memory, CPU, time, network, and filesystem limits?
32. **Worker secrets:** Are unneeded credentials kept out of regex processes?
33. **Startup/IPC:** Are input, output, startup, and cleanup bounded?
34. **Child cleanup:** Are terminate, kill, and reap guaranteed per policy?
35. **Orphan detection:** Are metrics tracking workers still running after caller timeout?
36. **Concurrency:** Is max active regex workers capped service-wide?
37. **Tenant quotas:** Does each tenant have limits preventing starvation?
38. **Queue cap:** Are pending jobs and queue wait time bounded?
39. **Backpressure:** Does a full queue return errors/throttling instead of spawning endlessly?
40. **Retry:** Are timed-out jobs prevented from infinite auto-retries?
41. **Dead-letter:** Are there quarantine and owners for bad patterns?
42. **Total budget:** Is cumulative work across multiple matches bounded?
43. **HTTP deadline:** Is HTTP 504 not confused with stopped CPU?
44. **Timeout outcome:** Is `TIMEOUT` distinct from `NO_MATCH` and `MATCH`?
45. **Engine errors:** Are resource limits, invalid patterns, and infra errors classified?
46. **Security decisions:** Do timeouts fail closed in authz and validation?
47. **Search correctness:** Do timeouts avoid reporting "0 hits" as complete?
48. **WAF policy:** Are timeouts handled per threat model and availability goals?
49. **Side effects:** Are DB writes and network actions blocked until results validate?
50. **Exception mapping:** Do public errors avoid leaking raw patterns, inputs, or stacks?
51. **Metrics:** Are duration, timeout rate, CPU, and worker state recorded?
52. **Pattern ID:** Are raw patterns kept out of metric labels?
53. **Privacy:** Are PII, secrets, and raw request bodies excluded from timeout logs?
54. **Alerting:** Do alerts combine timeout rate with CPU/backlog?
55. **Kill switch:** Can a dynamic rule causing load be disabled promptly?
56. **Positive tests:** Do valid near-threshold inputs pass?
57. **Negative tests:** Are malformed, oversized, and ambiguous inputs tested safely?
58. **Unit tests:** Do mocked timeout/error tests assert fail-closed behavior?
59. **Integration tests:** Is actual engine/worker termination verified?
60. **Outer watchdog:** Do CI performance tests have a kill mechanism?
61. **No production fuzz:** Are tests confined to authorized sandboxes with synthetic data?
62. **CI gate:** Do timeout/worker-leak regressions block merge per policy?
63. **Versioning:** Are engine, policy, and regex versions audited?
64. **Release:** Do new patterns roll out with canary, rollback, and owner?
65. **Exception expiry:** Do loosened limits have scope, owner, and review date?
66. **Conformance:** Are max inputs, regex behavior, and public errors documented?
67. **Resource telemetry:** Are GC, memory, and CPU metrics actively monitored?
68. **Incident process:** Is there a playbook for worker saturation spikes?
69. **Defense in depth:** Are authz, schemas, parameterization, and encoding still intact?
70. **Review evidence:** Does every PASS item have supporting tests, configs, or metrics?

### 41.1. PASS requires real evidence

"Added a `Promise.race` timeout" **is not enough to mark matcher termination PASS**. Verify actual process/thread lifecycles, CPU drops, and worker capacity release. Likewise, "uses RE2" never justifies omitting input-size or total-work quotas.

### 41.2. Example code review comment

~~~text
Finding: REGEX_TIMEOUT_NOT_PREEMPTIVE
Context: synchronous RegExp.test runs on Node main event loop
Risk: Promise.race/setTimeout cannot preempt a blocking match
Impact: event-loop starvation and request timeout amplification

Action:
  bound input and pattern sizes;
  refactor to deterministic validation/RE2-like engine;
  otherwise isolate regex in bounded worker/process;
  enforce hard quotas and fail-closed outcome mapping.

Evidence requested:
  actual engine/callsite, small synthetic fixture,
  worker cleanup observation, no-side-effect test.

Status: NEEDS_FIX_AND_VERIFICATION
~~~

This is a design review observation, not a claim that a specific live system has been compromised.

## 42. Self-assessment questions

**Q1.** How does regex timeout differ from ReDoS?

**A:** ReDoS is a class of resource-exhaustion risks driven by regex, input, and workload. A timeout is a control to limit cost; on its own, a timeout does not prove a pattern is safe.

**Q2.** Why can `(a+)+` be suspicious?

**A:** On some backtracking engines, there are many ways to partition a sequence of characters across nested repetitions; a trailing mismatch can force the engine through many branches. Evaluate against the actual engine and input.

**Q3.** Are all nested quantifiers vulnerable?

**A:** No. Ambiguity, inputs, engine optimizations, and matching semantics determine worst cases; a static pattern is only a review flag.

**Q4.** What timeout mechanism does .NET provide?

**A:** `Regex` supports `matchTimeout`/`RegexMatchTimeoutException`. Configure the right instance/API, catch timeouts explicitly, and never map timeout to allow.

**Q5.** What does .NET `NonBacktracking` solve?

**A:** Within supported syntax, it avoids certain forms of catastrophic backtracking; still verify compatibility with backreferences, lookarounds, and captures, and keep input/work limits.

**Q6.** Does Java `Future.get(timeout)` reliably interrupt `Matcher.matches()`?

**A:** No. The caller stops waiting while the thread keeps running; cancel/interrupt does not guarantee the regex halts. For untrusted patterns, use a safe engine or process isolation.

**Q7.** Does Python `re.search` have a universal timeout parameter?

**A:** The standard `re` API lacks a per-match timeout parameter; third-party packages like `regex` offer one, requiring version and unit checks.

**Q8.** In Python's third-party `regex`, what does `timeout=0.05` represent?

**A:** In APIs measuring timeouts in seconds, it means roughly 50 ms. Never pass `50` thinking it means 50 ms.

**Q9.** Why does `asyncio.wait_for` not auto-cancel synchronous regex?

**A:** When a regex runs synchronously on the event loop without yielding cooperatively, the event loop cannot process timers or cancellations in time. Avoid blocking calls or isolate execution.

**Q10.** Does Node `Promise.race` make synchronous matching run in parallel?

**A:** No. Synchronous `RegExp.test` still blocks the main event loop; use workers/processes or safe engines/patterns.

**Q11.** How do PCRE2 `match_limit` and match timeouts differ?

**A:** `match_limit` budgets internal engine work, not wall-clock time. To bound elapsed time at the system layer, use verified deadlines/isolation.

**Q12.** Which risks does Go `regexp` avoid?

**A:** The RE2 engine family avoids common catastrophic backtracking, but does not prevent large inputs, pattern compilation storms, many rules/requests, or output amplification.

**Q13.** Why must timeout be a distinct state from no-match?

**A:** No-match is a completed match verdict; timeout means inconclusive within budget. Merging them can bypass screening/authz or return misleading search results.

**Q14.** What risk exists if one request runs 100 matches taking 10 ms each?

**A:** Total work can reach roughly 1 CPU-second under sequential CPU-bound assumptions, even though each match stays under timeout. Set total budgets and max attempts.

**Q15.** When should process isolation be chosen?

**A:** When untrusted patterns require backtracking features and the engine cannot guarantee preemption; processes provide stronger kill/quota boundaries than shared threads.

**Q16.** Is process isolation alone sufficient protection?

**A:** No. You also need startup/IPC/cleanup limits, concurrency/queue quotas, network/filesystem least privilege, and no secrets.

**Q17.** Why is input truncation not always safe?

**A:** A regex might accept a valid prefix while the full string is invalid; reject over-limit inputs when the contract requires full matching.

**Q18.** What must be checked when migrating from PCRE to an RE2-like engine?

**A:** Syntax support (backrefs/lookarounds), Unicode/case behavior, captures, full vs search semantics, compilation behavior, and positive/negative corpora.

**Q19.** Which metrics reveal that timeouts are failing to free CPU?

**A:** CPU time, active threads/processes, terminate/reap events, worker capacity, queue backlogs, and request timeouts—not HTTP status codes alone.

**Q20.** Why can dynamic regexes over logs still cause DoS on a linear engine?

**A:** Many patterns × records × calls, compile storms, and output/memory costs remain high. Enforce total work quotas, input bounds, and tenant fairness.

**Q21.** Should a screening timeout return "clean" to preserve availability?

**A:** Not if "clean" means passing a security check. Record an unknown outcome and deny/quarantine/review per policy while fixing the root cause.

**Q22.** Why verify worker cleanup instead of just response timeouts?

**A:** CPU can keep burning in the background after the caller returns an error, turning request floods into resource exhaustion.

**Q23.** What limits should regex fuzzing obey?

**A:** Authorized sandboxes, small synthetic fixtures, max input/pattern lengths, outer watchdogs, CPU/memory/concurrency quotas, and stop conditions.

**Q24.** Can a single regex timeout serve every endpoint?

**A:** Not by default; workloads differ in input size, latency budgets, and semantics. Use route/pattern profiles with owners and reviewed exceptions.

**Q25.** What is the most important takeaway of this lesson?

**A:** **Pick patterns/engines with bounded complexity, cap inputs and total workload, verify timeouts actually halt matching, and never turn a timeout into access or validation success.**

## 43. Quick reference by runtime

| Runtime/engine | Notable mechanism | Do not confuse with | Primary defense direction |
| --- | --- | --- | --- |
| .NET Regex | Engine-native `matchTimeout` and exception | Strict hard real-time deadline | Bounded input + timeout + optional `NonBacktracking` |
| .NET NonBacktracking | Engine mode limiting backtracking | Full PCRE-like feature support | Compatibility tests + quotas |
| Java `java.util.regex` | No standard per-match wall-clock timeout option | `Future.get`/interrupt guaranteeing halt | Simplify / RE2-J / process isolation |
| Python stdlib `re` | Common synchronous matching | `asyncio.wait_for` preempting regex | Input caps, safe patterns, isolated processes |
| Python third-party `regex` | Timeout parameter in supported versions | Milliseconds when passing `50` | Verify seconds/version/exception + quotas |
| JavaScript `RegExp` | Sync match can block event loop | `Promise.race` interrupting sync CPU | RE2-like or Worker/child process |
| Node Worker Threads | Off-main-thread execution + `terminate()` | Hard isolated process security boundary | Bounded worker pool + cleanup |
| PCRE2 | Match/depth/heap limits | Per-match millisecond timer | Step quotas + process deadlines |
| PHP `preg_*` | PCRE backtrack/recursion controls | `set_time_limit` preempting every match | Input limits, error classification, worker isolation |
| Go `regexp` | RE2-style matcher | Never consuming CPU/compile/memory | Cap inputs/patterns/attempts |
| RE2-like | Avoids many exponential backtracking forms | Backrefs/lookarounds and unlimited work | Feature tests, resource quotas, rate controls |

### 43.1. Anchor details to your actual version

This table provides architectural guidance and **does not replace checking APIs, versions, flags, and benchmarks on your actual deployment**. Whenever a library changes engines or adds timeout APIs, update policies and regression tests accordingly.

## 44. Conclusion

**Regex timeout (supplement 2)** is about more than passing a "50 ms" parameter. In **Performance and DoS**, the decisive questions are **what unit the budget measures, whether the engine actually stops matching when the budget expires, and whether workers/resources are reclaimed before admitting new work**. A `Future` or `Promise` that stops waiting is insufficient when synchronous matching keeps burning CPU.

A resilient design under **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** follows: **assess source–pattern–engine–sink → prefer simple regexes or non-backtracking engines where compatible → cap inputs, patterns, compilation, match counts, and concurrency → apply native timeouts or process isolation where needed → separate MATCH/NO_MATCH/TIMEOUT/ERROR → fail closed on security decisions → verify zero side effects and real termination with synthetic tests → monitor CPU/queue/timeout rates and maintain versioned policies**.

Regex is an interpreter for patterns; untrusted data can push the engine into abnormal resource consumption or invert security decisions if errors are mishandled. **Time bounds, cost controls, and proper handling of uncertain states** are indispensable layers of defense in depth—but never replace **typed validation, safe APIs, authorization, parameterization, and context-aware output encoding**.
