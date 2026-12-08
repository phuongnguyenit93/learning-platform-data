# Breakpoints, Variable Inspection, Stack Traces, and Execution Tracing

## 1. From symptom to cause of a bug

In the **Testing and Debugging** chapter, testing reveals whether a program produces the right output; **debugging** uncovers *why* it produced the wrong output, then verifies the fix. When a program runs, the computer sequentially executes instructions, calls functions, creates and mutates data, accesses memory, and communicates with the operating system or other services. Simply reading source code is often insufficient to know **which branch actually ran**, **what values variables hold**, and **which calls led to the failure point**.

Four core tools and techniques for this process are:

- **Breakpoint:** instructs the debugger to pause execution at a specific location or condition of interest.
- **Variable inspection:** examines values, data types, structures, and scope of data at the moment execution pauses.
- **Stack trace:** shows the chain of function calls and source locations leading to the inspected point or where an exception occurred.
- **Execution tracing:** follows the sequence of operations and state transitions to pinpoint the first step where results diverge from expectations.

This lesson uses Python for illustration because `pdb` comes bundled with its standard library. The same principles apply to Java, JavaScript, C/C++, IDEs, and other debuggers, even when button names or commands differ.

### 1.1. Running example: wrong discount at checkout

Suppose a store defines promo code `SALE10` as **10% off the item subtotal**. With unit price 100,000 VND and quantity 2, the initial total is 200,000 VND and the correct payable amount is **180,000 VND**.

Create `don_hang.py` with:

```python
def tinh_tien_hang(don_gia: int, so_luong: int) -> int:
    return don_gia * so_luong


def ap_dung_ma(tong: int, ma: str) -> int:
    if ma == "SALE10":
        return tong - 10
    return tong


def dat_hang(don_gia: int, so_luong: int, ma: str) -> int:
    tien_hang = tinh_tien_hang(don_gia, so_luong)
    return ap_dung_ma(tien_hang, ma)


if __name__ == "__main__":
    print(dat_hang(100_000, 2, "SALE10"))
```

Running `python don_hang.py` prints **199990** instead of **180000**. We now have three debugging facts: specific inputs, actual output, and expected output. Do not modify code blindly yet; first find the **first step** producing the wrong value.

## 2. Understanding execution state before setting breakpoints

When `dat_hang(...)` is called, the runtime creates a **stack frame** for that call. In a simplified model, the frame holds resume location, parameters, and local variables for that invocation. When `dat_hang` calls `tinh_tien_hang`, a new frame is pushed; when it returns, its frame finishes and execution resumes in `dat_hang`.

```mermaid
sequenceDiagram
    participant M as Main program
    participant D as dat_hang()
    participant T as tinh_tien_hang()
    participant G as ap_dung_ma()
    M->>D: (100000, 2, SALE10)
    D->>T: (100000, 2)
    T-->>D: 200000
    D->>G: (200000, SALE10)
    G-->>D: 199990 (wrong)
    D-->>M: 199990
```

A debugger does not need to wait for an exception to intervene. We can proactively pause right before the suspect calculation and inspect live values.

**Note on memory:** stack frames represent call context; they do not mean every object lives directly on the stack. In Python, variables normally reference objects, and objects can be shared across multiple frames. Thus, when inspecting `items`, `order`, or any mutable object, distinguish **the value currently seen**, **which object the variable points to**, and **when the value was mutated**.

## 3. Breakpoints: pausing at the right spot to inspect

### 3.1. How breakpoints work

A **breakpoint** tells the debugger to pause execution when reaching a line, function, exception, or supported condition. While paused, the debugger typically lets you inspect source code, variables, stack frames, and step control. Breakpoints **do not fix bugs by themselves**; they provide an opportunity to observe the program in a concrete state.

In IDEs like VS Code or PyCharm, clicking the left gutter next to a line usually sets a breakpoint. For example, place one at:

```python
return tong - 10
```

Then start the program in the IDE's **Debug** mode. Pausing before executing that line, inspect `tong` and `ma`. In the example, they hold `200000` and `"SALE10"` respectively.

From a terminal, temporarily insert `breakpoint()` on the suspect branch:

```python
def ap_dung_ma(tong: int, ma: str) -> int:
    if ma == "SALE10":
        breakpoint()  # For debugging only; remove before finishing
        return tong - 10
    return tong
```

With default Python configuration, running `python don_hang.py` enters the `pdb` prompt at `breakpoint()`. Environments can alter `breakpoint()` via `PYTHONBREAKPOINT` or debugger settings, so this example assumes default behavior.

An illustrative interactive session:

```text
(Pdb) p tong
200000
(Pdb) p ma
'SALE10'
(Pdb) p tong - 10
199990
(Pdb) p tong * 90 // 100
180000
(Pdb) w
...  # Displays current frames and pause location
(Pdb) c
199990
```

Lines starting with `(Pdb)` are debugger commands, not Python code written into the file. Command `c` continues execution. Observed values show `tong` and `ma` are right, yet `tong - 10` subtracts **10 VND** instead of **10%**. That is the concrete cause of the symptom in this example.

### 3.2. Useful types of breakpoints

| Type | When useful? | Example |
| --- | --- | --- |
| **Line breakpoint** | Approximate line of deviation is known | Pause at the total-calculation line. |
| **Conditional breakpoint** | Bug occurs only for a specific input or loop iteration | Pause only when `ma == "SALE10"` and `tong > 100000`. |
| **Function breakpoint** | Want to inspect every entry into a function | Pause whenever `ap_dung_ma` is called. |
| **Exception breakpoint** | Program raises or catches a hard-to-track exception | Pause immediately when `KeyError` occurs. |
| **Data breakpoint / watchpoint** | Want to know when a data location changes | Pause when an order status field is written. |
| **Logpoint** | Want to log data without halting execution | Log subtotal whenever reaching the discount line. |

Exact names, usage, and support **depend on language, runtime, and debugger**. For instance, many tools only support data breakpoints for specific types or runtimes; do not assume Python `pdb` supports every feature in the table.

### 3.3. When a breakpoint never triggers

Do not assume the debugger is broken. Check:

1. **Did that line actually run?** An `if` branch, early return, or earlier error may prevent execution from reaching the breakpoint.
2. **Are you debugging the right process and code version?** The app might run from another directory, stale build, or separate worker process.
3. **Is the breakpoint on an executable line?** Blank lines, comments, or certain optimized code may not bind breakpoints as expected.
4. **Did the call happen in another process/thread?** Multi-process/multi-thread servers or async code may require specific debugger settings.
5. **Was the condition ever true?** A conditional breakpoint expression may always evaluate to `False` due to a typo or unexpected data.

In time-sensitive systems, pausing at breakpoints can alter behavior: requests time out, locks stay held, or race conditions stop reproducing. In those cases, logs and less intrusive observation methods fit better.

## 4. Inspecting variables: understanding live data, not just names

### 4.1. What to inspect

At a breakpoint, variable inspection typically answers four questions:

1. **Value:** Is `tong` currently `200000` or `0`?
2. **Data type:** Is `so_luong` the integer `2` or string `"2"`?
3. **Scope:** Does the variable belong to the current frame, an object, or an outer scope?
4. **Change over time:** Where did the value originate, and when did it first diverge from expectations?

In IDEs, **Locals/Variables**, **Watch**, and **Call Stack** panels are usually visible together. Locals displays the selected frame's variables; Watch evaluates expressions entered by the developer; Call Stack switches between the current frame and its callers.

Useful `pdb` commands include:

| Command | Meaning | Use case |
| --- | --- | --- |
| `p var_name` | Print expression value | `p tong` |
| `pp expr` | Pretty-print expression | `pp don_hang` |
| `p type(x)` | Inspect object type | `p type(so_luong)` |
| `p locals()` | Inspect local variable mapping in selected frame | Check current function inputs. |
| `display expr` | Watch expression and report changes at subsequent stops | `display tong` |
| `w` or `where` | Print debugging call stack | Find which function called here. |
| `u` / `d` | Move up/down one stack frame | Inspect variables in caller frame. |

The `display` command is available in Python versions supporting it in `pdb`. Other debuggers call the equivalent feature **Watch expressions**. When printing expressions, beware of function calls with side effects: inspection expressions must not write to databases, mutate state, or trigger network requests.

### 4.2. Inspecting the right frame

When paused inside `ap_dung_ma`, you see local variables `tong` and `ma`; you **cannot necessarily** see `don_gia` or `so_luong` from `dat_hang` directly. Select the `dat_hang` frame in the Call Stack to view `don_gia`, `so_luong`, `tien_hang`, and `ma` in that call's context. In `pdb`, use `u` to move up to the caller frame and `d` to move back down.

This helps trace data provenance:

| Stop location | Data to verify | Conclusion in example |
| --- | --- | --- |
| Before `tinh_tien_hang` | `don_gia = 100000`, `so_luong = 2` | Inputs valid. |
| After `tinh_tien_hang` | `tien_hang = 200000` | Multiplication correct. |
| Inside `ap_dung_ma` | `tong = 200000`, `ma = "SALE10"` | Arguments passed correctly. |
| Right before `return tong - 10` | Expression evaluates to `199990` | Discount formula is wrong. |

**Do not equate inspected local data with the entire system state.** The same object might be mutated by another thread or task; a cached value may differ from the database; in-memory data might not yet be committed. Across multi-component systems, record *when* and *from which source* data was observed.

### 4.3. When a variable appears to "change on its own"

Consider a small example:

```python
gio_hang = {"san_pham": ["A"]}
ban_sao = gio_hang
ban_sao["san_pham"].append("B")

print(gio_hang)  # {'san_pham': ['A', 'B']}
```

Here `ban_sao` and `gio_hang` reference the exact same dictionary; appending via `ban_sao` mutates the value seen through `gio_hang`. When debugging, inspect **shared references** and mutating statements instead of assuming every variable holds an independent copy. When an independent nested copy is needed, options like `copy.deepcopy` may suit depending on requirements.

## 5. Tracing execution with Step Into, Step Over, and Step Out

While paused, the debugger lets you advance execution under control to observe upcoming steps.

| Action | Meaning | When to use? |
| --- | --- | --- |
| **Continue / Resume** | Run until next breakpoint or program exit/error | No need to trace line by line in trusted sections. |
| **Step Over** | Execute current line and pause at next line in same frame when possible; called functions still run | Want the helper's return value without stepping inside. |
| **Step Into** | Enter a function call when the debugger can pause inside its body | Suspect logic inside the called function. |
| **Step Out** | Run until returning from the current function back to the caller frame | Finished inspecting helper and want to return outward. |
| **Run to Cursor** | Continue to a chosen source line where supported | Want to skip over a well-understood stretch of code. |

In Python `pdb`, common corresponding commands are `c` (**continue**), `n` (**next**, akin to Step Over), `s` (**step**, akin to Step Into), and `r` (**return**, akin to Step Out). Use `l` or `list` to view surrounding source lines and `q` to quit debugging.

### 5.1. Stepping through the pricing bug

Suppose you pause at the first statement in `dat_hang`:

```python
tien_hang = tinh_tien_hang(don_gia, so_luong)
```

You can proceed as follows:

1. Inspect `don_gia` and `so_luong`: `100000` and `2` respectively.
2. **Step Into** `tinh_tien_hang` and confirm `don_gia * so_luong` returns `200000`.
3. **Step Out** back to `dat_hang` and inspect `tien_hang`: `200000`.
4. **Step Into** `ap_dung_ma`, observing `ma == "SALE10"` evaluates to true.
5. Pause before `return tong - 10` and evaluate the expression: `199990`. That is the first step producing the wrong result.

Exact stepping behavior varies slightly between IDEs and `pdb`, especially on `return` lines, multi-call expressions on one line, standard libraries, or compiled extensions. Keep the core loop consistent: **form hypothesis → predict value → execute one step → compare prediction against reality**.

### 5.2. Following an execution path, not reading top to bottom

Execution rarely flows strictly from top to bottom in a file. `if` branches, loops, exceptions, callbacks, recursion, `async/await`, and library calls jump across locations. A single run shows only **the path taken for that exact input and environment**.

With `for` and `if`, placing a breakpoint before a loop tells you neither how many iterations ran nor which condition matched. Here, conditional breakpoints like `so_luong == 0` or watching loop counters across iterations help isolate rare conditions.

In concurrent code, multiple threads/tasks interleave. **One thread's Call Stack is not a complete log of all system activity.** Combine timestamps, request IDs, logs, events, or distributed traces to track work across components.

## 6. Stack traces: reading the trail of function calls

### 6.1. How a stack trace differs from a live call stack

A **call stack** is the active chain of frames of an execution thread at the moment of inspection. A **stack trace / traceback** is a recorded snapshot of frame chains or call sites at a point in time, typically printed when an exception occurs or captured by a debugger.

Each frame usually shows **function name**, **file**, **line number**, and sometimes a **code snippet** or offset. Stack traces answer "Which function called which to reach this point?", yet **do not automatically identify the root cause**. The throwing line may merely be where corrupted data manifested; the bad data could have been created many steps earlier.

### 6.2. `KeyError` example from missing data

Save the following in `loi_don.py`:

```python
def doc_gia(sp):
    return sp["gia"]

def thanh_tien(don):
    return doc_gia(don["san_pham"]) * don["so_luong"]

def xu_ly(don):
    return {"tong": thanh_tien(don)}

if __name__ == "__main__":
    print(xu_ly({"san_pham": {}, "so_luong": 2}))
```

An abbreviated traceback looks like:

```text
Traceback (most recent call last):
  File "loi_don.py", line 11, in <module>
    print(xu_ly({"san_pham": {}, "so_luong": 2}))
  File "loi_don.py", line 8, in xu_ly
    return {"tong": thanh_tien(don)}
  File "loi_don.py", line 5, in thanh_tien
    return doc_gia(don["san_pham"]) * don["so_luong"]
  File "loi_don.py", line 2, in doc_gia
    return sp["gia"]
KeyError: 'gia'
```

In this illustrative Python traceback, calls are ordered from **outermost caller** down to **where the exception fired**. The final line states error type `KeyError` and missing key `'gia'`. A productive reading order is:

1. **Read the last line:** the program accessed a missing dictionary key.
2. **Identify the failing frame:** `doc_gia` accessed `sp["gia"]` on line 2.
3. **Trace back to callers:** `thanh_tien` passed `don["san_pham"]` to `doc_gia`.
4. **Inspect original input:** in `xu_ly`, `"san_pham"` is `{}`, so `"gia"` was never supplied.
5. **Check the data contract:** is price required or defaulted? At which layer should missing fields be blocked?

Because the input lacks a required field, the fix must match the data contract: supply valid input or validate and report missing fields clearly. Changing `sp["gia"]` to `sp.get("gia", 0)` could **mask bad input** and produce wrong totals if zero price violates business rules.

### 6.3. Using the Call Stack to dig deeper

Paused inside `doc_gia`, inspect each frame:

| Frame | Function | What to check |
| --- | --- | --- |
| Current frame | `doc_gia` | `sp == {}`; which operation requires key `gia`? |
| Direct caller | `thanh_tien` | What structure does `don["san_pham"]` have? |
| Outer frame | `xu_ly` | Who constructed `don`, and was it validated beforehand? |
| Entry point | `<module>` | Which run or test input supplied the missing field? |

Line numbers in a traceback depend on actual file contents and shift if comments or blank lines are added. In large codebases, prioritize frames **in project code** and data-exchange boundaries; seeing a library frame does not mean the library is at fault.

### 6.4. Limitations of stack traces

- If an exception is caught by `try/except`, no traceback may print; enable exception breakpoints or log appropriately.
- In asynchronous systems, one task's stack trace may omit which task scheduled it or what event triggered it.
- Across network calls, a client stack trace does not include the server's stack. Correlate logs/traces on both sides via shared IDs.
- Optimized builds, minified code, or missing source maps obscure locations; debuggers need appropriate configs and debug symbols.

## 7. Tracing execution when pausing with a debugger is not possible

Pausing a live process is not always feasible. When bugs hit multi-user servers or background jobs, **structured logging** and **tracing** track event sequences without single-stepping instructions.

Example:

```python
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def tinh_don_co_log(ma_don: str, don_gia: int,
                    so_luong: int, ma_giam: str) -> int:
    tong = don_gia * so_luong
    logger.info("order_id=%s stage=before_discount total=%s", ma_don, tong)

    thanh_tien = tong - 10 if ma_giam == "SALE10" else tong
    logger.info("order_id=%s stage=after_discount total=%s",
                ma_don, thanh_tien)
    return thanh_tien


print(tinh_don_co_log("DH-001", 100_000, 2, "SALE10"))
```

Using `order_id`, both log lines link to the same order. `before_discount` records `200000` while `after_discount` records `199990`, isolating the exact step where deviation begins. Logs **are not breakpoints**: execution continues, and only logged fields remain for analysis.

In multi-service systems, a **distributed trace** carries a trace ID, **spans** per operation (e.g., API gateway → order service → payment service), durations, and parent–child relationships. This provides an **inter-service** view complementing single-process call stacks; traces rarely capture full local variables or root logic bugs on their own.

| Tool | Capability | Key limitation |
| --- | --- | --- |
| Breakpoint + debugger | Inspect exact values and single-step | Pauses execution; hard to use in real-time systems. |
| Stack trace | Shows call path to a point or exception | Omits prior values and network interactions. |
| Logs | Record events over time, useful post-hoc | Captures only chosen fields; noisy if overused. |
| Distributed traces | Follow a request across services | Requires context propagation and trace collection setup. |

Never write passwords, tokens, payment card data, or sensitive personal information into logs or debugger screenshots. Log only fields needed to diagnose the issue; enforce access controls and retention limits per policy.

## 8. Systematic debugging workflow

A reliable practical workflow proceeds as:

1. **Reproduce the bug:** record inputs, steps, software version, environment, expected output, and actual output. For intermittent bugs, gather timestamps and logs.
2. **Narrow the scope:** find the last known good data and first incorrect step. Use small tests, logs, or breakpoints near the suspect boundary.
3. **Form a testable hypothesis:** e.g., "`tinh_tien_hang` returns wrong value" or "`ap_dung_ma` uses the wrong percentage formula."
4. **Observe to refute or confirm:** inspect variable values, types, caller frames, and step ordering. Avoid editing multiple places before gathering evidence.
5. **Fix the cause:** in the discount example, change the rule to multiply by 90% per agreed policy.
6. **Re-verify:** rerun the original failing case, add boundary inputs, and run related regression tests.
7. **Clean up temporary tooling:** remove `breakpoint()` and temporary debug logs, keeping valuable operational logs where appropriate.

For integer VND money and a strict 10% discount rule, the example fixes to:

```python
def ap_dung_ma(tong: int, ma: str) -> int:
    if ma == "SALE10":
        return tong * 90 // 100
    return tong


assert ap_dung_ma(200_000, "SALE10") == 180_000
assert ap_dung_ma(200_000, "KHONG_CO") == 200_000
```

The formula uses integer division `//`, implying floor rounding when not evenly divisible. This is an **illustrative choice**, not a universal default for monetary systems. In real products, verify rounding policy, code scope, and validity rules, and test those cases too. Passing one `assert` does not prove all rules right—only the verified cases.

### 8.1. Debugging logbook template

| Item | Sample entry |
| --- | --- |
| Symptom | `dat_hang(100000, 2, "SALE10")` returns `199990`. |
| Expectation | Unit price × quantity = 200000; after 10% discount equals 180000. |
| Breakpoint | Inside `ap_dung_ma`, before `return`. |
| Observed values | `tong=200000`, `ma="SALE10"`. |
| Cause | Subtracted 10 units instead of discounting 10 percent. |
| Change | Compute 90% of subtotal in the example. |
| Verification | Both discounted and non-discounted cases meet expectations. |

Such notes are particularly helpful when collaborating: teammates can follow **the evidence** and verify the fix without guessing from debug screenshots.

## 9. Common pitfalls

**Setting too many breakpoints:** pausing on every line obscures key steps. Start at input/output boundaries and narrow into suspect regions.

**Looking only at current values:** a variable valid early on may be mutated later. Track assignment times, object mutations, and data sources.

**Fixing at the last stack-trace line immediately:** the exception line may simply expose a data-contract violation created earlier. Walk up frames to find where bad data entered.

**Confusing Step Over with skipping execution:** Step Over still executes the called function; it only skips stepping through that function's lines interactively.

**Scattering print statements without context:** logs lacking timestamps, request IDs, or step names are hard to stitch into a coherent story. Include proper correlation fields.

**Assuming a bug is fixed because it disappears while debugging:** breakpoints alter timing in concurrent code. For race or timeout bugs, verify under realistic conditions.

**Editing variables in the debugger and forgetting to retest:** tweaking live values proves a hypothesis, but does not replace editing code and running regression tests.

## 10. Practice exercises

### Exercise 1 — Finding deviation with breakpoints

In `don_hang.py` from Section 1, set a breakpoint inside `ap_dung_ma`, record `tong`, `ma`, `tong - 10`, and the right value for a 10% discount. Update the code, then rerun both `SALE10` and a no-code case.

*Hint:* Inputs entering the function are already right; the bug is in the discount formula. Remember to verify rounding rules if extending the example.

### Exercise 2 — Choosing execution-control commands

You are paused in `dat_hang` on the line calling `tinh_tien_hang`. You want to (a) inspect the multiplication inside the function; (b) run the helper without viewing every line; (c) return to the caller once you understand the helper. Match Step Into, Step Over, and Step Out to each goal.

*Reference answer:* (a) Step Into; (b) Step Over; (c) Step Out.

### Exercise 3 — Reading a traceback

Run `loi_don.py` from Section 6. Identify the exception type, the frame raising it, the frame creating the field-missing input, and propose an appropriate place to validate data structure.

*Hint:* `KeyError: 'gia'` in `doc_gia`; `"san_pham": {}` is passed at the call to `xu_ly`. Confirm the data contract before deciding whether to raise an error or supply a default.

### Exercise 4 — Shared mutable variables

Why does `gio_hang` change after `ban_sao["san_pham"].append("B")` in Section 4? Use a debugger to inspect both variables before and after `append`.

*Hint:* Both names reference the same dictionary object and its inner list.

### Exercise 5 — Choosing the right tool

A bug happens only under hundreds of concurrent order requests on a server, yet vanishes whenever a breakpoint is set. What data would you collect to investigate?

*Hint:* Logs keyed by request/order ID, timestamps, per-step outcomes, transaction states, wait durations, and cross-service traces. Inspect concurrency, retries, and shared state in a safe test environment.

## 11. Key takeaways

**Breakpoints** choose when to pause and observe; **variable inspection** reveals what data the program holds; **stack traces** trace the call chain to a point; and **execution tracing** connects observations into a causal timeline. Applying them in sequence—*reproduce → hypothesize → observe → isolate → fix → retest*—uncovers logic, data-passing, and component-coordination defects faster, with clear evidence that is easy to share during software development.
