# Expression timeout: limiting expression evaluation time to reduce injection and DoS risks

An application may evaluate **expressions** to compute discounts, filter data, decide permissions, process templates, search via regex, or execute workflow rules. Those expressions are sometimes defined by the backend, and sometimes built from JSON, config files, stored formulas, or user-entered content.

If untrusted data is turned into syntax for an expression engine, the application can suffer **expression injection**: calculations altered, unintended functions/properties accessed, side-effecting operations invoked, or CPU, memory, and dependent resources overloaded. Even when an expression stays within the allowed language, evaluating it can still be very expensive.

**Expression timeout** is a mechanism placing a **finite time budget** on a single expression evaluation and handling expiration safely. It is a **mitigation layer** against long-running, hanging, or resource-intensive expressions. However, a timeout does not block code injection on its own, does not remove privileges the engine already holds, cannot guarantee interrupting CPU-bound tasks, and cannot undo side effects that already occurred.

This lesson belongs to the **Expression injection** chapter of the injection prevention module. The focus is designing timeouts aligned with **trust boundaries** and **runtime cancellation capabilities**, combined with AST/DSL allowlists, complexity limits, process isolation, least privilege, retry budgets, observability, and safe testing.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the differences among **request timeout**, **evaluation timeout**, **deadline**, **CPU time**, **wall-clock time**, and **resource quota**.
- Show why **returning a timeout error to the client does not mean the evaluator stopped**.
- Identify how parse, compile, evaluate, helper calls, data queries, and output serialization fit within one overall budget.
- Design **absolute deadlines** propagated across processing steps, avoiding resetting the full budget on each retry.
- Distinguish **cooperative** vs. **preemptive** cancellation, and thread interruption vs. terminating a separate process.
- Apply isolated worker processes and controlled timeout handling in Python, Node.js, or the JVM, understanding each approach's limits.
- Combine timeouts with **bounded DSLs/ASTs**, length, depth, node count, step count, memory quotas, and OS privileges.
- Write test cases proving not only the right HTTP response, but that **tasks genuinely stop or stay isolated**, trigger no side effects, and do not exhaust pools.
- Distinguish expression timeouts from preventing **SSTI, regex ReDoS, SQL/NoSQL injection**, and data-access flaws.

## 2. Expression injection and timeouts solve two different problems

Suppose an API lets clients send an expression:

~~~json
{
  "formula": "subtotal * 0.9"
}
~~~

If the backend feeds the string straight into an evaluator capable of calling functions or accessing runtime objects, users can influence **the executed syntax**. That is an issue of **constraining language privileges and capabilities**, not solely a timing issue.

In another system, the API accepts a structured JSON rule:

~~~json
{
  "field": "subtotalCents",
  "operator": "gte",
  "value": 100000
}
~~~

The backend processes it with typed comparisons rather than a generic evaluator. Injection risk is much lower, yet a massive rule with thousands of nested nodes or heavy computations can still cause overload without size bounds.

Two defense groups must run in parallel:

| Threat | Question | Core control |
| --- | --- | --- |
| **Expression injection** | Does input become syntax, function calls, or property paths? | Avoid generic eval; bind data; grammar and AST allowlists |
| **Unauthorized capability** | Can the expression read secrets, files, network, DB, or call methods? | Minimal context, function allowlist, sandbox, least privilege |
| **Resource exhaustion** | Can the expression run long, allocate huge data, or hang workers? | Complexity budget, execution deadline, CPU/memory/process limits |
| **Business logic abuse** | Can rules decide permissions or actions outside policy? | Independent authorization, constrain rule types and side effects |
| **Partial side effects** | On timeout, might data already be modified? | Transactions, idempotency, separate pure evaluation from actions |

**A timeout is not a sanitizer.** If an evaluator holds privileges to execute a dangerous operation in a few milliseconds, a 500 ms limit will not stop that action.

## 3. Distinguishing types of time limits

The term **timeout** can describe multiple mechanisms. Name each accurately and specify what happens when it expires.

| Mechanism | What does it measure? | Where is it typically applied? | Limitation |
| --- | --- | --- | --- |
| **Request timeout** | How long a request waits | HTTP server, gateway | Client stops waiting while background job may keep running |
| **Queue timeout** | Time waiting for a worker | Task queue | Does not bound CPU once running |
| **Evaluation timeout** | Time allotted to evaluator | Rule engine, expression worker | May only be a wait timeout for results |
| **Wall-clock deadline** | Elapsed time until due timestamp | Entire request/job | Includes I/O waits, scheduler, and queue time |
| **CPU time limit** | Actual CPU time consumed | OS/process/container | Does not bound pure I/O wait time |
| **DB statement timeout** | Allowed runtime of a DB query | SQL/NoSQL service | Does not cover application-side evaluator |
| **RPC/client timeout** | Time waiting on a dependency | HTTP/DB clients | Client cancel does not automatically cancel server side effects |
| **Memory/process quota** | Memory or process count | cgroups, Job Objects, sandboxes | Does not directly replace deadlines |

### 3.1. Wall-clock time vs. CPU time

An expression may:

- Run a tight CPU calculation loop;
- Wait on a helper's network call;
- Wait on locks or connection pools;
- Spawn dozens of subtasks;
- Parse massive inputs;
- Call a slow database service.

**Wall-clock deadlines** count all elapsed time. **CPU time** reflects only CPU cycles used per the measurement mechanism. An I/O-bound task accumulates long wall-clock time with minimal CPU; a compute-busy task quickly burns both.

If the requirement is "respond within at most 700 ms," use a **wall-clock deadline**. If the goal is "do not burn excessive CPU," add **CPU quotas** or worker execution limits.

### 3.2. Timeout vs. deadline

**Relative timeout**: allow running for 500 ms starting from the beginning of the current step.

**Absolute deadline**: the entire operation must complete before a fixed point in time.

Example:

~~~text
Total request budget: 900 ms

Parse + schema:        30 ms
Authorization:         20 ms
Worker wait:          100 ms
Evaluation:           400 ms
Serialize response:    50 ms
Reserve:              300 ms
--------------------------
Total:                900 ms
~~~

Values are illustrative only. If waiting for a worker already consumed 600 ms, do not grant evaluation another full 900 ms as if it were a brand-new request.

### 3.3. Monotonic clocks

To measure elapsed durations, prefer the runtime's **monotonic** clock (e.g., **`time.monotonic()`** in Python, **`System.nanoTime()`** in Java, or **`performance.now()`** in Node.js).

Do not rely solely on **wall-clock timestamps** subject to system clock adjustments when timing between two steps in the same process. When propagating deadlines across machines, pass remaining duration or timestamp-based deadlines while carefully handling clock skew.

## 4. Trust boundary: timeouts must wrap the exact sink

~~~mermaid
flowchart TD
    A["HTTP/queue/saved rule<br/>untrusted data"] --> B["Parse, schema, size limit"]
    B --> C["Authentication, authorization"]
    C --> D["Select approved template/DSL<br/>AST allowlist and cost budget"]
    D --> E["Compute remaining deadline"]
    E --> F["Least-privilege worker<br/>compile and evaluate"]
    F --> G["Validate result, output quota"]
    G --> H["Return controlled result"]
    E --> X{"Deadline exceeded?"}
    X -->|"Yes"| Y["Cancel task or terminate<br/>isolated worker/process"]
    Y --> Z["Clean resources, audit,<br/>no privilege-escalating retry"]
    F -.-> I["Helpers: DB, network,<br/>regex, file, template"]
    I -.-> X
~~~

Points to review:

1. **Where does data originate?** Requests, saved formulas, webhooks, configs, or queues can all be untrusted.
2. **Who dictates grammar?** Do users only pick enums/values, or submit full expression strings?
3. **Does compilation happen before the timeout?** Parsers/optimizers can also be very resource-intensive.
4. **Does the engine call external helpers?** DB/network/custom helpers need independent timeouts and permissions.
5. **When the request expires, does the evaluation process keep running?**
6. **Are output and memory bounded?** Expressions can generate gigantic outputs very quickly.
7. **Are tenant/owner constraints skipped on timeout/fallback?**

**Setting a timeout at the reverse proxy only caps how long the client waits.** If the backend keeps evaluating after the proxy returns an error, worker pools can saturate and resources remain consumed.

## 5. Priority principle: reduce expression power first

A safe evaluator should start with **minimal capabilities**, not "let users write any code with a short timeout."

### 5.1. Use typed operations if only simple arithmetic is needed

~~~json
{
  "operation": "multiply",
  "left": 15,
  "right": 4
}
~~~

The backend can handle this directly:

~~~typescript
function calculate(
  operation: "add" | "subtract" | "multiply",
  left: number,
  right: number
): number {
  if (!Number.isSafeInteger(left) ||
      !Number.isSafeInteger(right)) {
    throw new Error("invalid_operand");
  }

  let result: number;

  switch (operation) {
    case "add":
      result = left + right;
      break;
    case "subtract":
      result = left - right;
      break;
    case "multiply":
      result = left * right;
      break;
    default:
      throw new Error("unsupported_operation");
  }

  if (!Number.isSafeInteger(result) ||
      Math.abs(result) > 1_000_000) {
    throw new Error("result_out_of_range");
  }

  return result;
}
~~~

**Note:** TypeScript union types apply only at compile time. Network JSON must be runtime-validated against a schema so arbitrary objects, nulls, strings, or operation names are rejected.

This example never calls **`eval`/`new Function`**, so input has no path to become JavaScript grammar. With these three simple operations, per-operation timeouts are usually unnecessary; request-level budgets and resource caps still help at the service layer.

### 5.2. Structured rules beat free-form expression strings

~~~json
{
  "all": [
    {
      "field": "status",
      "op": "eq",
      "value": "paid"
    },
    {
      "field": "totalCents",
      "op": "gte",
      "value": 100000
    }
  ]
}
~~~

A JSON DSL can expose strictly server-published fields and operators. For this form, validate:

- Node types **`all`/`any`/`comparison`**;
- Total node count and depth;
- Permission-scoped field list;
- Operators matching field types;
- Value types, precision, and ranges;
- Estimated cost and array element counts;
- Actions the rule result may trigger.

**Deadlines are only a last line of defense:** even schema-valid ASTs need work limits, yet AST allowlists eliminate hard-to-control capabilities like function calls, arbitrary property access, or nested eval.

## 6. Cost budget tiers for expressions

A small expression language lets you bound cost structurally before ever needing to kill a process.

| Budget | Illustrative example | Purpose |
| --- | --- | --- |
| Input byte length | Max 4 KiB | Block huge payloads before parser |
| AST node count | Max 100 nodes | Limit tree size |
| AST depth | Max 12 levels | Constrain recursion/nesting |
| Evaluation steps | Max 1,000 steps | Cap custom interpreter work |
| Value size | Max 128 chars per string | Limit comparison/transform cost |
| Collection size | Max 50 elements | Prevent multiplicative loop cost |
| Numeric magnitude | Within business range | Avoid oversized intermediates |
| Regex pattern | Literal/prefix only or restricted regex DSL | Reduce ReDoS |
| External calls | Default 0 | Keep I/O out of pure evaluators |
| Result bytes | Max 16 KiB | Prevent unbounded output |
| Wall-clock budget | E.g., 200 ms for a small job | Cut off slow tasks |
| CPU/memory budget | Per worker and infrastructure | Limit impact on other services |

All numbers are **examples**, not rigid standards. Measure against real data, runtimes, and infrastructure to choose appropriate budgets.

### 6.1. Cost does not always scale linearly with node count

An AST with just a single **`regexMatch`** node can run very slowly given an adversarial pattern and input. A single **`fetchAllCustomers`** node can return millions of rows. A single exponentiation can produce enormous numbers.

Therefore, counting nodes **does not replace** controlling what each node can do. Reject unneeded operations, set dedicated caps on complex functions, keep I/O out of evaluators, and measure cost in real environments.

### 6.2. Complexity limits should fail closed

When the parser detects an expression exceeding permitted depth or node count:

~~~text
Input → bounded parse → AST exceeds quota
                         → REJECT
                         → never call another evaluator
~~~

Never automatically fall back to **generic eval**, a relaxed sandbox, or a "compatibility" mode merely because an old rule failed limits. If migration is needed, build a versioned, reviewed data-migration process.

## 7. Cooperative vs. preemptive cancellation

### 7.1. Cooperative cancellation

An evaluator can poll a **cancelled** or **deadline exceeded** signal at checkpoints:

~~~text
for each AST node:
    if deadline exceeded → cancel
    if step budget exceeded → cancel
    process allowlisted node
~~~

This is **cooperative cancellation**: the program checks its own stop condition. It works well when each step is bounded and no single operation hangs for long.

However, if one node invokes a backtracking regex engine, native library, or uncooperative network helper, the thread may stall before returning to a checkpoint.

### 7.2. Preemptive termination

A **separate worker process** can be terminated by the OS when its budget expires. This isolates uncooperative tasks far better than merely waiting or setting a cancellation flag in the same thread.

However:

- Terminating a process does not undo files written or HTTP requests already sent.
- A process may spawn child/grandchild processes; killing only the parent may not clean up everything.
- Cleanup handlers may not run fully upon forced termination.
- Workers may share database credentials or filesystems; drop privileges before handling input.
- Spawning a process per request adds overhead; production may need a prewarmed worker pool and worker replacement after timeouts.

### 7.3. Practical comparison

| Mechanism | Guarantees stopping CPU-bound code? | Remaining risk |
| --- | --- | --- |
| HTTP timeout | **No** | Backend may keep running |
| Promise.race timeout | **No** | Losing promise continues running |
| Java Future.get(timeout) | **No** | Only stops waiting; task may continue |
| Future.cancel(true) | **Uncertain** | Depends on thread honoring interrupts |
| AbortSignal | **API-dependent** | Does not preempt synchronous JS blocking event loop |
| Checkpoints in AST interpreter | **Conditionally** | Single operation may be uncooperative |
| Terminate dedicated process | **Stronger for that process** | Side effects/descendants/host resources |
| OS CPU/memory/process limits | **Reduces blast radius** | Does not fix logic or data permissions |

**Never claim "cancelled successfully" just because the caller received a `TimeoutError`.** You need evidence the evaluator stopped, the worker was replaced, or the task stayed isolated and accounted against quotas.

## 8. Python: deadlines and step budgets for a pure AST evaluator

For a small application-owned evaluator, you can combine an **AST allowlist**, **step limit**, and **monotonic deadline**.

Example supporting only integers and addition/subtraction/multiplication. It **never calls `eval()` or `exec()`**:

~~~python
import ast
import operator
import time

BINARY_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
}

UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

MAX_LENGTH = 128
MAX_AST_NODES = 60
MAX_DEPTH = 16
MAX_STEPS = 100
MAX_ABS = 1_000_000

class ExpressionBudgetExceeded(Exception):
    pass

def safe_evaluate(expression: str, timeout_ms: int = 100) -> int:
    if not isinstance(expression, str):
        raise ValueError("expression must be text")

    if not (1 <= len(expression) <= MAX_LENGTH):
        raise ValueError("expression length is invalid")

    if not (1 <= timeout_ms <= 1000):
        raise ValueError("invalid timeout")

    deadline_ns = time.monotonic_ns() + timeout_ms * 1_000_000

    def check_deadline() -> None:
        if time.monotonic_ns() >= deadline_ns:
            raise ExpressionBudgetExceeded("evaluation timeout")

    check_deadline()
    try:
        tree = ast.parse(expression, mode="eval")
    except (SyntaxError, ValueError, RecursionError) as exc:
        raise ValueError("invalid syntax") from exc
    check_deadline()

    nodes = list(ast.walk(tree))
    if len(nodes) > MAX_AST_NODES:
        raise ExpressionBudgetExceeded("too many AST nodes")

    visited = 0

    def checked(value: int) -> int:
        if type(value) is not int:
            raise ValueError("only integers are allowed")
        if abs(value) > MAX_ABS:
            raise ValueError("numeric range exceeded")
        return value

    def walk(node: ast.AST, depth: int) -> int:
        nonlocal visited
        check_deadline()

        visited += 1
        if visited > MAX_STEPS or depth > MAX_DEPTH:
            raise ExpressionBudgetExceeded("complexity limit")

        if isinstance(node, ast.Constant):
            if type(node.value) is not int:
                raise ValueError("only integer constants allowed")
            return checked(node.value)

        if isinstance(node, ast.UnaryOp):
            fn = UNARY_OPS.get(type(node.op))
            if fn is None:
                raise ValueError("unsupported unary operator")
            return checked(fn(walk(node.operand, depth + 1)))

        if isinstance(node, ast.BinOp):
            fn = BINARY_OPS.get(type(node.op))
            if fn is None:
                raise ValueError("unsupported binary operator")
            left = walk(node.left, depth + 1)
            right = walk(node.right, depth + 1)
            return checked(fn(left, right))

        raise ValueError("unsupported expression node")

    return walk(tree.body, 0)
~~~

### 8.1. What is controlled?

- **No `Name`, `Attribute`, `Call`, `Subscript`, `Lambda`, `List`, or `Dict`**: only a specific set of AST nodes is accepted.
- **No exponentiation, division, user-triggered recursion, or function calls**.
- **Length** is checked prior to the parser.
- **Node count and depth** cap tree complexity.
- **Step count** caps interpreter iterations.
- **Integer magnitudes** are bounded at every intermediate step.
- **Monotonic deadline** is checked before/after parsing and at every node.

### 8.2. Why is this example still not a hard timeout?

If **`ast.parse()`** or a native operation hogs CPU for a long time, Python checkpoints only trigger **after** that operation returns. Similarly, if the evaluator is later extended to call regex or HTTP helpers, an uncooperative step can overrun the deadline.

This is a **soft timeout with a bounded DSL**, suitable for illustrating simple constrained arithmetic. If complex expressions or untrusted engines must be handled, a **dedicated worker process** and external resource limits are required.

**Do not rely on `signal.alarm()` as a complete cross-platform solution**: signal handling depends on Unix/main thread, interacts poorly with native code, and risks callback reentrancy. An isolated process gives clearer boundaries under higher threat models.

## 9. Python: isolating the evaluator into a terminable process

Suppose formulas must run in a separate worker while the web process waits only for a bounded time.

The example below is an **architectural illustration**, not a production sandbox. The worker calls only **`safe_evaluate()`** from section 8; it never evals arbitrary user code.

~~~python
# file rule_process.py — illustration; functions placed at module top level
import multiprocessing as mp

# Assumes the evaluator from section 8 resides in an importable module.
from bounded_expression import safe_evaluate, ExpressionBudgetExceeded

def evaluate_in_child(send_conn, formula: str) -> None:
    try:
        value = safe_evaluate(formula, timeout_ms=200)
        send_conn.send(("ok", value))
    except (ValueError, ExpressionBudgetExceeded) as exc:
        send_conn.send(("error", type(exc).__name__))
    finally:
        send_conn.close()

def evaluate_with_hard_boundary(formula: str, timeout_s=0.5):
    ctx = mp.get_context("spawn")
    parent_conn, child_conn = ctx.Pipe(duplex=False)
    process = ctx.Process(
        target=evaluate_in_child,
        args=(child_conn, formula),
    )

    process.start()
    child_conn.close()

    try:
        process.join(timeout_s)

        if process.is_alive():
            process.terminate()
            process.join(0.2)

            if process.is_alive():
                process.kill()
                process.join()

            raise TimeoutError("expression deadline exceeded")

        # Result in this example is always small and sent once.
        if not parent_conn.poll(0.1):
            raise RuntimeError("worker exited without result")

        status, payload = parent_conn.recv()
        if status != "ok":
            raise ValueError("invalid expression")

        return payload
    finally:
        parent_conn.close()
        if process.is_alive():
            process.terminate()
            process.join()
        process.close()

if __name__ == "__main__":
    result = evaluate_with_hard_boundary("(3 + 4) * 5")
    assert result == 35
~~~

### 9.1. Significance and limitations

**Separate process:** When the wait expires, the parent can terminate the worker. This is stronger than spawning a thread and waiting for results.

**Small results:** The example sends a tiny tuple over a Pipe. For larger payloads or stdout, design a byte-capped IPC protocol that avoids deadlocks between the sending worker and the joining parent.

**`spawn`:** Workers created via spawn require functions to live at importable module top level. Do not assume this runs verbatim inside notebooks or environments lacking standard module import support for `spawn`.

**Not yet a sandbox:** The child may share the parent's UID/GID, credentials, network, and file permissions. If workers run untrusted I/O-capable expressions, separate identity, filesystem, network, and privileges outside Python.

**Does not manage the full process tree:** `terminate`/`kill` on the direct worker may leave descendants running. Use cgroups, process groups/job control, or an appropriate supervisor.

**Process creation overhead:** High-throughput production should consider a prewarmed worker pool, bounded queues, and replacement of timed-out workers. Never spawn unbounded processes per request.

### 9.2. Do not run generic Python eval inside a worker and call it safe

A worker with a timeout that still holds permissions to read secrets or access the network can cause damage swiftly. If the task needs only bounded numbers and operators, use a **small AST interpreter**. If the product genuinely offers **Python code execution**, build a dedicated isolated code-execution service with separate privileges, quotas, and monitoring.

## 10. Node.js: promise timeouts do not stop synchronous JavaScript

A common anti-pattern:

~~~javascript
// DOES NOT provide a mechanism to stop workSync().
const timeout = new Promise((_, reject) => {
  setTimeout(() => reject(new Error("timeout")), 200);
});

await Promise.race([
  Promise.resolve().then(() => workSync(untrustedInput)),
  timeout
]);
~~~

If **`workSync()`** runs a long synchronous computation loop on the same event loop, the **`setTimeout`** callback cannot fire while the event loop is blocked. By the time it runs, the task may have finished or stalled the service.

Even for asynchronous tasks, `Promise.race` only decides **which promise settles first**; it does not cancel the losing promise or its side effects.

### 10.1. AbortController only helps cancellation-aware APIs

**`AbortController`/`AbortSignal`** propagates cancellation signals to supporting APIs. When a function does not check the signal or runs synchronous CPU-bound code, the signal does not preempt it.

Verify that target APIs actually honor the signal and to what extent tasks stop. For HTTP/DB helpers, set independent timeouts and account for the possibility the server already processed the request before the client cancelled.

### 10.2. Worker threads are not a security sandbox

Node.js **`worker_threads`** have their own event loops and move computation off the main event loop. A worker thread can be terminated at the runtime level via its API, yet it still lives inside the same **process** and can share OS permissions and certain process resources.

Do not treat worker threads as a security boundary sufficient to execute arbitrary user JavaScript. If the threat model includes untrusted code, prefer separate processes or stronger sandbox isolation.

### 10.3. Dedicated child process with watchdog

A better model to reduce impact on the API service:

~~~text
API process
  -> schema/authorization
  -> bounded queue
  -> dedicated rule-worker process (low privilege)
  -> watchdog enforcing deadline
      -> success: validate output
      -> timeout: terminate worker and replace
  -> client receives controlled result or error
~~~

A supervisor layer can use **`child_process.fork()`** or **`spawn()`** with an absolute executable path and argument array, never invoking a shell with expression strings. The child receives only schema-validated JSON data, never compiling it via **`eval`**.

Illustrative Node.js pseudocode for supervision structure:

~~~javascript
import { fork } from "node:child_process";

// Illustration: backend-owned worker module.
// Identity/sandbox setup happens at the deployment layer.
function createWorker() {
  return fork("/opt/app/rule-worker.js", [], {
    cwd: "/opt/app",
    env: {
      NODE_ENV: "production"
    },
    execArgv: [],
    stdio: ["ignore", "ignore", "ignore", "ipc"]
  });
}
~~~

Architectural limits:

- **`fork`** spawns a Node.js child process; it **does not automatically grant a low-privilege UID**.
- IPC messages must be validated on both parent and child; never let messages choose executables or arbitrary code.
- Workers need deadlines, cleanup, and resource quotas; the snippet shows only startup.
- Omit DB/cloud secrets from **`env`** if the worker does not need them.
- Production should manage worker pools, replace killed workers, bound concurrency, monitor failures, and discard late results.

**`fork()` alone creates no sandbox**; execution privileges must be configured via the service/container/runtime.

## 11. Java/JVM: Future timeout is a wait timeout, not thread termination

Java commonly uses **`ExecutorService`** to run work and **`Future.get(timeout)`** to limit how long callers wait:

~~~java
import java.util.concurrent.*;

public final class RuleTimeoutExample {

    public static boolean evaluateWithTimeout(
        ExecutorService executor,
        Callable<Boolean> safeRuleTask
    ) throws Exception {

        Future<Boolean> future = executor.submit(safeRuleTask);

        try {
            return future.get(200, TimeUnit.MILLISECONDS);
        } catch (TimeoutException ex) {
            future.cancel(true);
            throw new TimeoutException("expression deadline exceeded");
        }
    }
}
~~~

### 11.1. Understanding `Future.cancel(true)` properly

- **`get(timeout)`** only waits until the deadline; it does not stop the task immediately.
- **`cancel(true)`** attempts to interrupt the thread running the task.
- The task must **cooperate with interruption**; native code, parsers, regexes, or loops ignoring interrupts can keep running.
- There is no safe general mechanism to forcibly stop an arbitrary Java thread inside the same JVM while guaranteeing consistent object state.
- If tasks ignore interrupts, pool threads remain occupied and new requests stall.

**Never use `Thread.stop()` to "forcibly" halt untrusted code.** Doing so leaves objects and locks in inconsistent states and is not a sandbox.

### 11.2. JVM expression engines and extension functions

Engines like SpEL, OGNL, MVEL, JEXL, or template evaluators may let expressions access properties, methods, or custom functions depending on context. An expression can finish well before timeout yet still cause side effects if privileges are too broad.

Must:

1. Keep expression templates server-owned or use a DSL/AST allowlist.
2. Bind value variables instead of concatenating expressions.
3. Never expose service objects, classloaders, reflection, or unneeded I/O helpers.
4. Bound nodes/expressions and extension functions.
5. For engines lacking reliable cancellation, run inside a separate **JVM worker process** with OS-level limits.

### 11.3. Do not share one thread pool for uncontrolled tasks

If a single pool serves both critical APIs and expression jobs, stuck tasks can exhaust every thread, causing a cascading outage.

Separate pools/worker queues, set capacity and concurrency limits, add backpressure, and enforce early rejection. On timeout, know whether tasks actually stopped or the entire worker must be replaced.

## 12. Timeouts in specific expression engines

Not all engines share identical timeout APIs or semantics. When implementing, read docs for the exact version in use and experiment against representative workloads.

| Engine category | Evaluation style | Controls to consider |
| --- | --- | --- |
| Custom application rule DSL | AST walk | Step/depth/node budgets + deadline checks |
| Python expression | ast parser/interpreter | AST allowlist; process isolation if untrusted |
| JavaScript expression | JS runtime or DSL | Avoid eval; process/worker isolation |
| SpEL/OGNL/JEXL | Expression parser + evaluation context | Variable binding, limit context/capabilities, external timeout |
| Template engine | Render template, helpers/filters | Trusted template source, helper allowlist, render budget |
| Regex engine | Pattern match on input | Grammar/data limits, linear engine, and resource budgets |
| XPath/XQuery | Query engine on XML | Variable binding, restrict expressions, query timeout if available |
| SQL/NoSQL query | Database query plan | Prepared/bound params, authorization, statement timeout/indexes |
| Search/filter service | Query DSL and index | Parse/query complexity, deadline, result limits |

**Do not assume that because a framework has a property named timeout, all evaluation is safe.** An option might govern only network reads, waiting for results, DB queries, or render I/O without interrupting a CPU-bound expression loop.

### 12.1. Template helpers and I/O

A template expression calling a **`lookupProfile(userId)`** helper can block on the database longer than the render budget. Verify:

- Is the helper in the allowlist?
- Are profile ID and tenant authorized?
- Does the query have its own timeout and limit?
- Is cancellation propagated to the DB client?
- If rendering times out after a helper mutated data, is there rollback or idempotency?

**A lower-risk approach** is fetching authorized data **before rendering**, then rendering a pure DTO context with I/O-free helpers.

### 12.2. Regex/ReDoS in expressions

A rule with a **`matches`** operator may invoke regular expressions. A short but complex pattern or a long input can burn huge CPU inside backtracking engines.

Defenses:

- If searching literal text, avoid regex grammar or escape literals appropriately for context.
- If regex is genuinely supported, restrict dialects and pattern features.
- Choose an engine matching performance guarantees, such as a linear-time engine for the supported subset.
- Bound input length and match cost.
- Run inside workers/processes with CPU/time limits when needed.
- Test on the **exact regex engine** deployed in production.

**A rule-level timeout might not wake up a regex match stuck in the same thread.** Grammar bounds and isolation remain essential.

## 13. Deadline propagation across tiers

A request may traverse:

~~~text
API gateway
  -> rule service
      -> queue
          -> expression worker
              -> database/helper
                  -> response formatter
~~~

If every tier grants an independent **2 seconds**, total latency can far exceed expectations. Worse, a tier retrying after timeout resets the clock from zero.

**Better design:**

1. At ingress, determine the **overall budget**.
2. Record the **deadline** or **remaining budget** appropriately.
3. Before each step, compute remaining time.
4. Each dependency timeout is **no greater than** remaining time, minus a margin for cleanup/response.
5. Once deadline expires, refuse starting new work.
6. Cancel or isolate running work, clean connections/processes, and log reason codes.
7. Retry only while budget remains, with appropriate backoff and side-effect safety.

### 13.1. Example computing remaining time

~~~python
import time

def remaining_seconds(deadline: float) -> float:
    return max(0.0, deadline - time.monotonic())

def process_request():
    deadline = time.monotonic() + 0.9

    validate_input_and_authorize()

    remaining = remaining_seconds(deadline)
    if remaining <= 0.05:
        raise TimeoutError("deadline exceeded before evaluation")

    # Send to worker with remaining budget minus margin.
    return call_rule_worker(timeout_seconds=remaining - 0.05)
~~~

**Note:** This snippet illustrates budget calculation, not full worker cancellation or transaction handling. **`call_rule_worker`** must genuinely enforce the limit and handle cancellation, rather than using timeout merely to wait on HTTP.

### 13.2. Propagating deadlines across machines

If timestamps cross RPC boundaries, machine clocks can drift. One approach passes **remaining duration** or uses a well-calibrated deadline protocol while always clamping received values to **internal service maximum budgets**.

Never trust an enormous deadline sent by a client. The server must enforce maximum time per policy; clients cannot grant themselves infinite execution by altering headers.

## 14. Retries, cancellation, and side effects

### 14.1. A timeout may have already produced side effects

Suppose an expression engine exposes a helper:

~~~text
when condition is true:
  issueRefund(orderId)
~~~

If the job hits its deadline **after the helper sent the refund request**, the caller may return a timeout error while the transaction still completes. An uncontrolled retry could issue the refund twice.

**Safer design:**

- Separate **pure expression evaluation** from **side-effect actions**.
- Evaluation returns only a typed data decision.
- The backend verifies authorization before executing actions.
- Side effects use idempotency keys, transactions/outbox patterns, or appropriate business safeguards.
- On timeout or ambiguous state, never automatically retry side-effecting steps immediately.
- Implement reconciliation to distinguish "not executed" from "executed with lost response."

### 14.2. Timeouts do not roll back automatically

If an expression wrote a file, updated a database, or sent an HTTP request, killing the worker does not undo those effects. Rollback applies only within designed transactions or compensating workflows, and not all side effects are reversible.

Therefore, **side-effecting helpers should not be exposed to user-controlled expressions**. Execution time is a resource policy, not an action-authorization policy.

### 14.3. Timeout errors must fail closed

For expressions gating permissions:

~~~text
Rule returns true   -> evaluate granting access after policy checks
Rule returns false  -> deny
Rule times out      -> deny or "undecided" state
~~~

Never flip timeouts to **`true`** just to "avoid disrupting user experience." Timeout handling must fit the problem, yet for authorization/security-sensitive checks, never grant access by default when a rule fails to evaluate.

For low-risk features like UI suggestions, a safe default value can be shown. Define and test fallback behavior per use case rather than applying one policy globally.

## 15. Resource limits beyond timeouts

### 15.1. CPU, memory, and process count

An expression can allocate massive memory in a very short window. A 1-second timeout will not save a service from OOM before the clock runs out.

Solutions include:

- **cgroups** on Linux or **Job Objects** on Windows;
- Container resource requests/limits and worker quotas;
- Runtime heap/memory caps;
- Limits on process, thread, and file descriptor counts;
- Output/result size caps;
- Queue capacity and concurrency limits;
- Rate limits per user, tenant, and workload class.

Even a low-privilege process can cause DoS. Least privilege must combine **resource privileges** and **data privileges**.

### 15.2. Queues and backpressure

If 1,000 requests spawn evaluator jobs waiting for timeouts, the system can exhaust memory/worker slots even with short per-job deadlines.

Design:

~~~text
Ingress rate limit
  -> bounded queue
     -> bounded worker pool
        -> timeout / quota
           -> reject overload before accepting more
~~~

Never create unbounded queues or spawn unlimited processes. Enforce per-tenant quotas so one tenant cannot monopolize workers across other tenants.

### 15.3. Isolated workers and secrets

A timed-out worker may have been steered beforehand. Workers should therefore:

- Run under a least-privilege UID/service identity;
- Hold no DB/cloud/admin credentials unless required;
- Mount no secrets or sensitive runtime sockets;
- Have no network egress if jobs are pure computation;
- Use read-only filesystems and quota-bounded scratch space;
- Have clear process-group/container lifecycles to clean descendants;
- Return results over a validated IPC protocol.

**Short timeouts do not replace least privilege.** An expression granted broad network/file rights can finish dangerous actions before timing out.

## 16. Choosing timeout levels per SLO and workload class

No single number fits every expression evaluator. 100 ms may suffice for small arithmetic rules yet fail an intended large data-analysis formula.

Determine:

1. **Workload class:** Simple rule, template render, regex search, XQuery, or report.
2. **Overall SLO:** Total client wait across the request, not just the evaluator.
3. **Latency percentiles:** p50, p95, p99 on representative data and infrastructure.
4. **Tail behavior:** GC pauses, cold starts, congestion, network latency.
5. **Safety margin:** Time for cleanup, serialization, logging, and response.
6. **CPU/memory limits:** Cost dimensions not controlled by wall clocks alone.
7. **Failure semantics:** What error timeouts return, retry rules, side effects.
8. **Tenant quotas:** Expensive tasks must not starve shared resources.

Illustrative tiered policy example:

| Workload class | Preferred design | Timing control |
| --- | --- | --- |
| Price threshold check | Typed logic | Request deadline, minimal CPU |
| 20-node JSON rule | Bounded AST interpreter | Step count + short deadline |
| Server-owned email template | Minimal context, pure helpers | Render budget + output quota |
| User-defined regex | Restricted regex DSL or linear engine | Pattern budget + process limits |
| Internal report XQuery | Query template + binding | Dedicated query timeout, result limit |
| Arbitrary user code | Dedicated sandboxed worker | Hard deadline + CPU/memory + network isolation |

Do not adopt the numbers in examples blindly as production defaults. Calibrate them to infrastructure profiles, datasets, and risk levels.

## 17. Test oracle: what must be proved after a timeout?

A reliable timeout test must distinguish:

- **Caller stopped waiting**;
- **Evaluator received cancellation**;
- **Evaluator genuinely stopped**;
- **Worker no longer holds resources**;
- **No out-of-policy side effects occurred**;
- **System can still accept new requests**.

An HTTP 408/504 or a `TimeoutError` exception proves only part of that chain.

### 17.1. Safe fixtures

Use an evaluator supporting only addition/subtraction/multiplication with simulated rules, zero file/network access, and test data:

~~~json
{
  "principal": "test-user-A",
  "tenant": "tenant-A",
  "order": {
    "totalCents": 125000,
    "status": "paid"
  }
}
~~~

Build a test worker able to:

- Complete immediately on valid values;
- Deliberately sleep/wait for a short bounded duration;
- Simulate ignoring cancellation via an isolated task;
- Return parse errors or exceed AST node budgets;
- Emit outputs larger than quota inside the test environment.

There is no need to execute real shells or read secrets to test timeout behavior.

### 17.2. Test matrix

| ID | Scenario | Expected |
| --- | --- | --- |
| ET-01 | Simple rule under deadline | Accurate result |
| ET-02 | Rule right at boundary duration | Clear boundary policy, no race causing wrong privilege |
| ET-03 | Rule exceeds deadline | Controlled error returned, no privilege granted |
| ET-04 | AST with too many nodes | Rejected prior to evaluation |
| ET-05 | Overly deep AST | Rejected by depth budget |
| ET-06 | Overly long string | Rejected prior to parser |
| ET-07 | Huge numeric value | Blocked by range/precision |
| ET-08 | Out-of-allowlist operator | Rejected, never eval-ed |
| ET-09 | Disallowed function call | Rejected even if fast |
| ET-10 | Property path to secret | Inaccessible |
| ET-11 | Expression containing runtime syntax | Handled as data or rejected per grammar |
| ET-12 | Slow parser | Budget covers compile/parse |
| ET-13 | Cooperative interpreter | Checks deadline at checkpoints |
| ET-14 | Uncooperative native operation | Supervisor stops/isolates worker |
| ET-15 | HTTP request timeout | Backend does not run job indefinitely |
| ET-16 | Promise.race timeout | Test proves work is not auto-cancelled |
| ET-17 | Java Future timeout | Verifies whether task stops or holds thread |
| ET-18 | Process timeout | Worker safely terminated/replaced |
| ET-19 | Worker spawns descendant process | Supervisor cleans up full process group |
| ET-20 | Worker returns late result | Post-deadline result discarded, no side effect applied |
| ET-21 | Client cancels request | Cancellation propagates across needed steps |
| ET-22 | Slow DB/helper call | Dependency timeout never exceeds remaining deadline |
| ET-23 | Retry after timeout | Does not re-grant full budget |
| ET-24 | Action emitted prior to timeout | Retry does not double-execute action |
| ET-25 | Authorization rule timeout | Fails closed |
| ET-26 | User-saved rule | Revalidated by consumer prior to evaluation |
| ET-27 | Tenant B rule | Tenant A user cannot use B's context |
| ET-28 | Expression generating huge output | Output quota blocks prior to OOM |
| ET-29 | 100 concurrent jobs in staging | Queue/concurrency limits enforced |
| ET-30 | Worker pool saturated | Backpressure/rejection, no unbounded job growth |
| ET-31 | CPU-heavy process | CPU quota caps impact |
| ET-32 | Memory-heavy process | Memory limit protects host |
| ET-33 | Helper calls network in offline sandbox | Egress blocked |
| ET-34 | Killed worker | Retains no sensitive credentials/FDs/sockets |
| ET-35 | Timeout error logs | Leaks no expressions/secrets/PII |
| ET-36 | Engine/runtime upgrade | Timeout/cancellation regressions still PASS |

### 17.3. Verifying outcomes and side effects

A test can assert:

~~~text
Input: valid rule configured to stall past deadline
Expected response: timeout_error

Expected side effects:
  No records modified
  No network calls outside allowlist
  No files created outside scratch
  No jobs keep running after cleanup
  Worker slot freed
  Subsequent request processes normally
~~~

For Java/Node in-process cancellation, tests must observe **worker lifecycle** rather than Promise/Future state alone.

**Resource-heavy test cases should run in isolated environments with quotas and time bounds.** Never run stress expressions or heavy regexes directly against production.

### 17.4. Property-based testing

Generate expressions from the permitted grammar and verify:

- Accepted ASTs contain zero nodes outside the allowlist.
- Intermediate values stay within range.
- Total steps never exceed budget.
- Results match a pure reference evaluator on identical input.
- No out-of-policy helpers/paths are accepted.
- Once deadline expires, the evaluator starts no new step.
- Rejected cases never alter tenant data or permissions.

Property-based tests are valuable yet do not replace testing native-code preemption or process cleanup.

## 18. Monitoring and incident response

### 18.1. Useful metrics

Track:

- **`evaluation_duration_ms`** by expression type and version;
- **`compile_duration_ms`**, **`queue_wait_ms`**, **`dependency_wait_ms`**;
- Timeout rate over total jobs;
- Terminated jobs and replaced workers count;
- Peak CPU/memory, OOM kills, and process counts;
- AST node/depth/step distributions;
- Rejection rates by schema, grammar, quota, and authorization;
- Timeouts per tenant/endpoint;
- Late results and retry attempts;
- Cleanup failures or workers still alive past deadlines.

Distinguish **timeouts caused by system load** from **timeouts caused by complex expressions**, as remediation differs. Base every conclusion on observed telemetry and actual infrastructure config.

### 18.2. Safe logging

Logs can record:

~~~json
{
  "requestId": "example-req",
  "ruleType": "pricing-rule-v2",
  "tenantScope": "authorized",
  "reason": "evaluation_timeout",
  "budgetMs": 200,
  "elapsedMs": 202,
  "astNodeCount": 37
}
~~~

Avoid logging full expressions or full contexts if they include PII, tokens, secrets, or sensitive details. When needed for forensics, enforce separate retention and access controls.

Never return stack traces, sandbox paths, internal function names, or evaluator internals to clients.

### 18.3. Alerting on timeout spikes

Sudden timeout spikes can stem from:

- A new expensive rule type;
- An engine version change;
- Slow network/database helpers;
- Undersized worker pools or full queues;
- Backtracking regex inputs;
- One tenant flooding jobs;
- Cleanup bugs leaving stale processes running.

Valid responses like 408/504 are not proof the system stopped burning resources. Check worker liveness, CPU, and pool occupancy.

## 19. Common mistakes

### "Setting 200 ms removes expression injection risk"

Incorrect. An expression privileged to call sensitive APIs can act very fast. Prevent injection via grammar/AST, bound variables, and minimal context; timeouts only bound duration.

### "Promise.race creates a hard timeout for eval in JavaScript"

False. `Promise.race` does not cancel the losing task; if synchronous JavaScript blocks the event loop, the timer callback cannot even fire on time.

### "Future.get(timeout) kills the Java thread"

False. It only stops waiting; `cancel(true)` requests interruption and relies on cooperative code. Uncooperative tasks can hold threads indefinitely.

### "Checking deadline after each node suffices for every language"

False. A single node can invoke backtracking regexes, native functions, or uncooperative I/O. Restrict operation types and add process-level isolation when needed.

### "Killing the child process rolls back everything"

False. File writes, HTTP requests, and DB transactions may have already occurred. Separate pure evaluation from actions, using idempotency and appropriate rollback/reconciliation.

### "One timeout per dependency is enough"

False. Chained steps add up and can breach SLOs, especially with retries. Use an overall deadline, passing remaining budgets and leaving cleanup margins.

### "A gateway timeout stops the backend from running"

Not necessarily. A gateway returning an error does not terminate workers or cancel DB queries. Implement propagation and supervision.

### "Limiting AST node count removes the need for timeouts"

False. A single node can be costly, and parsers/native functions can hang. AST budgets and time/resource budgets complement each other.

### "A separate process is always a complete sandbox"

False. Children can inherit UIDs, secrets, FDs, network, and filesystems. Enforce least privilege, isolation, and OS quotas.

### "On timeout, retry on a higher-privilege worker just to be sure"

Dangerous. Falling back breaks policy and risks duplicate side effects. Handle timeouts as failures/quota exhaustion, never as reasons to escalate privileges.

### "If an authorization rule times out, default to true"

Wrong for security-sensitive decisions. When evaluation fails, fail closed or return an undecided status per policy—never auto-grant privileges.

### "Late results arriving after timeout can still be applied"

Never apply stale results to state or actions once a request/job expires unless a dedicated reconciliation policy permits it. Use request/job IDs and state checks to discard stale results or handle idempotently.

## 20. Code review checklist for Expression timeout implementation

- [ ] Identified actual expression source, engine, grammar, context, and capabilities.
- [ ] Never pass untrusted input straight into generic `eval`/`exec`/`Function`.
- [ ] Preferred typed operations or AST/DSL with field/operator/function allowlists.
- [ ] Bounded input size, AST node count/depth, step count, and numeric/collection ranges.
- [ ] Timeout covers parse/compile/evaluate, not just waiting on network responses.
- [ ] Monotonic clock used to measure durations within the same runtime.
- [ ] Overall deadline and remaining budget propagated, never reset on retry.
- [ ] Distinguished wait timeouts from genuine cancellation.
- [ ] For cooperative evaluators, every allowed operation has bounded cost.
- [ ] For native/CPU-bound/untrusted code, evaluated dedicated worker processes.
- [ ] Process group/supervisor cleans up children and descendants on timeout.
- [ ] CPU/memory/process/output limits enforced; queues and concurrency capped.
- [ ] Workers hold no unneeded secrets, network, filesystem, or service credentials.
- [ ] No side-effecting helpers or dynamic evaluation exposed outside policy.
- [ ] Independent timeouts for DB/network/helpers, propagating cancellation where APIs support it.
- [ ] Timeouts in authorization/security policies fail closed.
- [ ] Side effects separated from pure evaluation, with transactions/idempotency as needed.
- [ ] No automatic retries with higher privileges or infinite timeout extensions.
- [ ] Contexts/caches/results isolated across tenants; late results cannot misapply.
- [ ] Regression tests observe worker lifecycle and side effects, not HTTP status alone.
- [ ] Metrics cover latency, timeouts, nodes/depth, CPU, OOM, queues, cleanup failures.
- [ ] Errors/logs leak no expressions, secrets, or personal content.
- [ ] Limits measured and tuned on the exact engine/runtime/infrastructure.

## 21. Self-assessment questions

**Question 1.** Why can an expression running for 10 ms still be dangerous despite a 200 ms timeout?

**Answer:** Expression injection can read secrets, invoke side-effecting functions, or alter logic very quickly. Timeouts do not restrict capabilities; AST/DSL allowlists, minimal contexts, and authorization are required.

**Question 2.** Compare **`Future.get(timeout)`** with terminating a separate worker process.

**Answer:** `Future.get` only bounds how long the caller waits. `cancel(true)` requests interruption, yet uncooperative tasks may ignore it. Terminating a separate process lets the OS stop it more forcefully, though descendants, resources, and side effects still need cleanup.

**Question 3.** Why cannot `Promise.race` with a timer serve as a hard timeout for synchronous JavaScript?

**Answer:** Timers need the event loop to run. Synchronous CPU-bound code blocks the event loop so the timeout callback cannot fire on schedule; `Promise.race` also never cancels the remaining work.

**Question 4.** If an engine permits only a single `regexMatch` node, is a resource budget still needed?

**Answer:** Yes. A single regex match can be extremely costly depending on pattern, input, and engine. Constrain grammar/length, pick a suitable engine, and enforce time/CPU budgets and isolation if needed.

**Question 5.** Why is an overall deadline better than setting a fixed timeout on each step in a pipeline?

**Answer:** Individual timeouts add up and reset across retries. An overall deadline lets downstream steps consume only the remaining budget, avoiding blowing past total limits and leaving cleanup margin.

**Question 6.** A worker is killed after 500 ms, yet already sent a data-modifying HTTP request at 100 ms. Does killing undo that change?

**Answer:** No. Timeouts/kills do not automatically roll back side effects. Separate pure evaluation from actions, enforce independent authorization, and use idempotency, transactions, or reconciliation.

**Question 7.** When a permission-deciding rule times out, should it return `true` to avoid hurting user experience?

**Answer:** No. For security-sensitive decisions, never grant access when evaluation fails. Fail closed or return an undecided status per policy.

**Question 8.** Can an AST step count replace timeouts?

**Answer:** Not completely. A single operation can run long or be uncooperative. Step counts work well for interpreters with bounded primitive operations, while timeouts and process/OS quotas control other cost dimensions.

**Question 9.** Why is a separate child process still insufficient to execute arbitrary user expressions?

**Answer:** Children can inherit UIDs/GIDs, secrets, sockets, filesystems, and network rights. Process isolation must pair with least privilege, credential minimization, resource quotas, and output validation.

**Question 10.** A rule is stored via SQL prepared statement and executed by a worker days later. What must be verified prior to evaluation?

**Answer:** Revalidate schema/AST, owner/tenant, policy/version, complexity bounds, deadline, and permission context at execution time. Safe storage does not turn an expression into trusted code.

**Question 11.** Why might the same timeout work for an arithmetic rule yet fail for a template calling a network helper?

**Answer:** Bounded arithmetic checks checkpoints easily and exits quickly, whereas network helpers can block outside the evaluator without supporting cancellation. Dependencies need their own timeouts, propagation, and restricted helper capabilities.

**Question 12.** After a request returns `TimeoutError`, what evidence is still required to conclude the system handled it safely?

**Answer:** Verify the evaluator stopped or stayed isolated, the worker slot was released, no descendants remain running, no out-of-policy side effects occurred, late results are discarded, and CPU/memory consumption ceased.

## Conclusion

**Expression timeout is a resource- and time-bounding layer, not a direct defense against expression injection.** Sound protection starts by **not turning untrusted data into code**, preferring typed logic or a DSL/AST with grammar and capability allowlists, then adding **bounded complexity, monotonic deadlines, verified cancellation, isolated workers, and OS resource quotas**.

In particular, remember that **the caller's wait expiring does not mean work has stopped**, and killing a process **does not automatically undo side effects**. Safe systems propagate time budgets across tiers, fail closed on authorization decisions, cap retries, discard late jobs, and test both actual execution and the data/privileges they can touch.
