# Identifying scattering and tangling in a sample program

One of the most important reasons to learn **aspect-oriented programming (AOP)** is to recognize when cross-cutting functionality is scattered across multiple places and mixed with business logic. Two commonly cited phenomena are **scattering** and **tangling**. They are distinct yet often coexist: a requirement such as audit logging may appear across dozens of methods (scattering), while inside each method, auditing is interleaved with input validation, computation, and returning results (tangling).

This lesson is a **capstone exercise**. You will read a runnable Java 17+ program, identify its concerns, mark evidence of scattering/tangling, analyze maintenance risks, propose interception points (*join points*) and selection conditions (*pointcuts*), and compare behavior before and after separating cross-cutting handling using an illustrative proxy. The goal is not to turn every piece of duplicated code into an aspect: only extract something when it is genuinely a *cross-cutting concern* and the new structure preserves all functional requirements.

## 1. Precisely distinguishing the two phenomena

A **concern** is a responsibility or requirement that a program must fulfill, such as calculating invoice prices, checking inventory, recording audit events, tracking processing time, or validating access permissions.

**Scattering** occurs when **the same concern** must be implemented or modified in **many different places** across a codebase. For example, every data-mutating operation manually writes two audit lines; when the audit event structure changes, dozens of classes must be edited.

**Tangling** occurs when **multiple distinct concerns are mixed into the same unit of code**, usually the same method or class, causing the business flow to be interrupted by logging, auditing, permission checks, or infrastructure mechanisms.

To remember:

| Attribute | Scattering | Tangling |
|---|---|---|
| Perspective | One concern spread across many places | Many concerns intertwined in one place |
| Diagnostic question | “How many places must be edited to change this concern?” | “How many responsibilities is this method handling?” |
| Example | `TRACE begin/end` repeated in 20 services | `TRACE`, input validation, pricing, and `AUDIT` inside the same method |
| Common risks | Missed edits, inconsistent behavior, hard to change policy | Hard to understand main flow, hard to test in isolation, easy to break execution order |
| Improvement direction | Consolidate cross-cutting policy into a unified place | Separate cross-cutting handling from business logic |
| What must be protected | Do not miss any business point that must be intercepted | Do not alter the order of side effects, outcomes, or exceptions |

**Not every two identical lines constitute scattering worth extracting with AOP.** Duplicated business formulas or input conditions may belong to a shared domain function, value object, or domain policy, not an aspect. **Not every long method is tangling:** length is a readability signal, whereas tangling concerns responsibility boundaries.

## 2. Sample program: two business operations duplicating tracing and auditing

Scenario: a system has an invoicing service and a stock reservation service. Each method needs to perform three groups of tasks:

1. **Business logic:** validate quantities and calculate total price or remaining stock.
2. **Tracing:** print entry/exit timestamps or markers to observe the call path.
3. **Success auditing:** record an event when the business operation completes normally.

In the initial version, each service manually writes the tracing and auditing operations. The code intentionally avoids any AOP tool so learners can identify the issues from plain Java structure.

Create the file `ScatteringTanglingBefore.java`:

```java
public class ScatteringTanglingBefore {
    static final class InvoiceService {
        int issue(int count) {
            System.out.println("TRACE invoice.enter");  // I1
            try {
                if (count <= 0) {                        // I2
                    throw new IllegalArgumentException(
                        "count must be positive"
                    );
                }

                int total = count * 10;                 // I3
                System.out.println("AUDIT invoice.issued"); // I4
                return total;                           // I5
            } finally {
                System.out.println("TRACE invoice.exit"); // I6
            }
        }
    }

    static final class StockService {
        int reserve(int units) {
            System.out.println("TRACE stock.enter");    // S1
            try {
                if (units <= 0 || units > 20) {          // S2
                    throw new IllegalArgumentException(
                        "units out of range"
                    );
                }

                int remaining = 20 - units;             // S3
                System.out.println("AUDIT stock.reserved"); // S4
                return remaining;                       // S5
            } finally {
                System.out.println("TRACE stock.exit"); // S6
            }
        }
    }

    public static void main(String[] args) {
        var invoice = new InvoiceService();
        var stock = new StockService();

        System.out.println("Invoice result: " + invoice.issue(3));
        System.out.println("Stock result: " + stock.reserve(4));

        try {
            stock.reserve(25);
        } catch (IllegalArgumentException exception) {
            System.out.println("Error: " + exception.getMessage());
        }
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac ScatteringTanglingBefore.java
java ScatteringTanglingBefore
```

Exact stdout:

```text
TRACE invoice.enter
AUDIT invoice.issued
TRACE invoice.exit
Invoice result: 30
TRACE stock.enter
AUDIT stock.reserved
TRACE stock.exit
Stock result: 16
TRACE stock.enter
TRACE stock.exit
Error: units out of range
```

**Read the execution flow before answering.** When `issue(3)` succeeds, the audit is printed after the calculation, while `finally` prints the exit trace before the caller receives the result. When `reserve(25)` throws an exception, the success audit is **not printed**, yet the exit trace is still printed because `finally` runs on the failure path as well. These details form the contract that must be preserved when refactoring.

## 3. Exercise A: marking concerns on the original code

Do not read the solution in the next section before answering on your own:

1. In each method, identify the business concern and the supporting concerns. Are they independent in their reasons to change?
2. Which two groups of lines illustrate **scattering** between `InvoiceService` and `StockService`?
3. Which lines in `issue()` demonstrate **tangling**? If tracing alone were removed, which concerns would still remain inside the method?
4. Why are `I2` and `S2` insufficient to conclude that “validation is scattering so all of it must be moved into advice”?
5. If the audit format changes to JSON, which places in the current version must be inspected? If a third service is added, what is the risk of copy-pasting?
6. Does the error path `reserve(25)` produce a success audit? Does it produce an exit trace? Why is the answer important?
7. Point out a change that looks like a refactoring yet **alters the observable output** of the program.
8. Can AOP consolidate tracing and auditing without removing domain input checks? Propose an appropriate pointcut scope.

Present your answers as a table with **concern — evidence — multiple places or mixed in one place — behavioral requirement**. This approach forces you to cite evidence in the source code rather than merely naming concepts.

## 4. Solution analysis of the sample program

### 4.1. Line-by-line classification

| Line | Concern | Role | Evidence |
|---|---|---|---|
| `I1`, `I6` | Tracing | Cross-cutting handling | Prints entry/exit markers around invoice business logic |
| `S1`, `S6` | Tracing | Cross-cutting handling | Same entry/exit marker policy for stock |
| `I4` | Success auditing | Cross-cutting handling that requires business content | Records the `invoice.issued` event after successful calculation |
| `S4` | Success auditing | Cross-cutting handling that requires business content | Records the `stock.reserved` event after successful calculation |
| `I2` | Business condition check | Protects invoice rule | Count must be positive |
| `S2` | Business condition check | Protects stock reservation rule | Units must be within supported range |
| `I3`, `I5` | Total calculation and return | Business logic | `count * 10` |
| `S3`, `S5` | Stock calculation and return | Business logic | `20 - units` |

**Scattering of tracing:** the pairs `I1/I6` and `S1/S6` represent the same “log entry/exit” requirement distributed across two services. To change the tracing strategy or attach a correlation ID, multiple places must be edited or can easily be missed.

**Scattering of auditing:** `I4` and `S4` both implement the post-success recording policy. Although each event has a different label and business payload, the **audit emission mechanism** can be a cross-cutting concern, while the **event meaning** is business data that must be specified explicitly.

**Tangling in `issue()`:** the method simultaneously writes traces, validates input, calculates the total, emits an audit, and performs end-of-call cleanup. Observability/audit responsibilities are mixed into the invoice calculation path. `reserve()` has the same issue.

**Validation is not automatically AOP scattering:** `count > 0` and `0 < units <= 20` belong to two different domain invariants. Even when a similar condition repeats, a better fix may be strongly typed values, pure helpers, or a shared domain policy. If an access-control check has a cross-cutting rule across all sensitive operations, it may be an aspect candidate; however, protective checks must not be moved away from a trusted boundary without proving that every mandatory call path is intercepted.

### 4.2. “Scattering + tangling” are not mutually exclusive labels

The two labels describe **two independent dimensions**. Viewed from the tracing perspective, statements appear across many classes → scattering. Viewed from `InvoiceService.issue()`, tracing is woven into business computation → tangling. One concern can be scattered across many modules and also tangled into each of those methods.

A small program might exhibit only tangling without showing scattering yet (for example, one very long function mixing several concerns). A concern might be scattered without severe tangling if each class calls a clean helper. Therefore, do not assume the two phenomena always appear to the same degree.

### 4.3. Distinguishing signals from root causes

Signs such as “many `println` calls”, “many `try/finally` blocks”, or “two similar classes” are only **investigation signals**. You must ask responsibility questions: do they share the same reason to change, do they span multiple business boundaries, do they need a centralized policy, and is there a stable interception point?

For example, two methods both calling `validatePositive()` might simply be reusing normal data validation without needing an aspect. Conversely, logging and auditing might not contain identical lines of code yet still share the same reason to change and constitute a cross-cutting concern.

## 5. Exercise B: predicting consequences when modifying the initial version

Consider the new requirements and identify the affected code groups:

| Requirement change | Places to inspect in original | Scattering/tangling risk |
|---|---|---|
| Add correlation ID to all trace markers | `I1/I6`, `S1/S6`, and similar services | Missed edits or forgetting context cleanup on error paths |
| Move audit from console to storage channel | `I4`, `S4`, and other audit sites | Mixing infrastructure I/O errors into business logic |
| Audit failed operations as well | Corresponding `catch/finally` branches, error event definitions | Wrong semantics if marking failed calls as “success” |
| Change invoice unit price | `I3` | Business change, no need to touch tracing |
| Change stock limit from 20 to configuration | `S2/S3` | Stock rule change, should not be forced into logging aspect |
| Measure duration of all critical operations | Wrappers around each selected point | Manual copy-pasting easily scatters timing logic everywhere |

When refactoring, do not merely count lines removed. You must prove that the change **reduced the number of places to edit for the same policy** while preserving the target behavior: success results, order of side effects, exception types, audit recording conditions, and cleanup.

## 6. AOP design for the example: choosing join points, pointcuts, and advice

An AOP-oriented design can separate the tracing/auditing mechanism from the business body:

- **Join point:** the execution time of critical operations such as issuing an invoice or reserving stock.
- **Pointcut:** select exactly the operations defined as needing observability/auditing; do not intercept every getter or helper by default.
- **Around advice:** log entry trace; call `proceed()` to run the target; log success audit only if the target completes normally; log exit trace in `finally`.
- **Context:** operation identifier (for example `invoice`/`stock`), audit event, and only genuinely needed fields; do not automatically copy the entire object graph.
- **Interception machinery:** proxy or weaving depending on the tool, target boundaries, self-invocation interception capability, and supported join point kinds.

The mechanism logic can be described in pseudocode:

```text
around(operation, auditEvent):
    trace(operation, "enter")
    try:
        result = proceed()               // run business logic
        audit(auditEvent, "success")       // only after success
        return result
    finally:
        trace(operation, "exit")          // always runs even on error
```

This is **pseudocode describing advice**, not the syntax of any specific framework or a standalone Java program. The main intent is to define the tracing rule in a single place; auditing uses its own event configuration; business methods do not need to know how traces are emitted.

However, if the desired semantics is “the audit reflects a truly committed task”, emitting the audit after a method returns is **not necessarily sufficient** when the system also involves transactions or asynchronous operations. The policy must define “success” at the right boundary: call completion, data commit, or durable business event. Refactoring must never silently shift this boundary.

## 7. After version: using a proxy to illustrate concern separation

The following program uses a **JDK dynamic proxy** and an `observed()` helper containing the shared tracing/auditing logic. This is **one way to implement AOP**, not a claim that every aspect model requires proxies. Both domain classes retain only input validation and calculation logic.

Create the file `ScatteringTanglingAfter.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;

public class ScatteringTanglingAfter {
    interface Operation {
        int execute(int value);
    }

    static final class InvoiceCore implements Operation {
        @Override
        public int execute(int count) {
            if (count <= 0) {
                throw new IllegalArgumentException(
                    "count must be positive"
                );
            }
            return count * 10;
        }
    }

    static final class StockCore implements Operation {
        @Override
        public int execute(int units) {
            if (units <= 0 || units > 20) {
                throw new IllegalArgumentException(
                    "units out of range"
                );
            }
            return 20 - units;
        }
    }

    static Operation observed(
            Operation target, String name, String auditEvent) {
        return (Operation) Proxy.newProxyInstance(
            Operation.class.getClassLoader(),
            new Class<?>[] { Operation.class },
            (proxy, method, args) -> {
                // Demo only invokes Operation.execute().
                System.out.println("TRACE " + name + ".enter");
                try {
                    Object result = method.invoke(target, args);
                    System.out.println("AUDIT " + auditEvent);
                    return result;
                } catch (InvocationTargetException exception) {
                    throw exception.getCause();
                } finally {
                    System.out.println("TRACE " + name + ".exit");
                }
            }
        );
    }

    public static void main(String[] args) {
        Operation invoice = observed(
            new InvoiceCore(), "invoice", "invoice.issued"
        );
        Operation stock = observed(
            new StockCore(), "stock", "stock.reserved"
        );

        System.out.println("Invoice result: " + invoice.execute(3));
        System.out.println("Stock result: " + stock.execute(4));

        try {
            stock.execute(25);
        } catch (IllegalArgumentException exception) {
            System.out.println("Error: " + exception.getMessage());
        }
    }
}
```

Compile and run:

```bash
javac ScatteringTanglingAfter.java
java ScatteringTanglingAfter
```

Exact stdout:

```text
TRACE invoice.enter
AUDIT invoice.issued
TRACE invoice.exit
Invoice result: 30
TRACE stock.enter
AUDIT stock.reserved
TRACE stock.exit
Stock result: 16
TRACE stock.enter
TRACE stock.exit
Error: units out of range
```

The output above **matches the Before version line by line** for the three chosen test cases. That is necessary evidence for those paths, but it does not prove full production semantics. Real-world code must also examine overloads, how the proxy handles `equals/hashCode/toString`, checked exceptions, internal calls, concurrency, and methods outside the pointcut.

### Why does the After version reduce scattering and tangling?

- `enter/exit` tracing is described only once in `observed()`, instead of being repeated in `issue()` and `reserve()`.
- The success-audit rule is implemented only once; each action still supplies its event name `invoice.issued` or `stock.reserved`.
- `InvoiceCore.execute()` focuses on “valid count → compute total”; `StockCore.execute()` focuses on “valid units → compute remaining stock”. This reduces tangling in business code.
- Policies can be updated centrally in the illustrative interceptor while domain rules stay in domain classes.

**Important limitation:** The demo does not eliminate all possibilities of tangling. The `observed()` method currently handles both tracing and auditing; if the two policies evolve independently, they can be split into two separate interceptors/advice in a chain with an intentional order. Merging two concerns into one wrapper is **a transitional step to illustrate the mechanism**, not the final production design optimal for every scenario.

## 8. Analyzing semantic changes during refactoring

| Attribute | Initial version | After version | What must be preserved |
|---|---|---|---|
| Invoice count validation | Inside `issue()` | Inside `InvoiceCore.execute()` | `count <= 0` still throws an error |
| Stock limit validation | Inside `reserve()` | Inside `StockCore.execute()` | `units <= 0 || units > 20` still throws an error |
| Entry tracing | Start of each method | Start of `observed()` handler | Once before business logic |
| Exit tracing | Each method's own `finally` | Shared `finally` | Runs on both success and failure |
| Success audit | After successful calculation | After `Method.invoke` completes | Do not record success when target fails |
| Target exception | Thrown directly | Reflection wraps it, handler unwraps cause | Caller receives the exact `IllegalArgumentException` |
| Result | `30` and `16` | `30` and `16` | Same output |
| External call path | Calls domain object directly | Goes through proxy | Must have the same interception policy |

Point of caution: with a proxy wrapping an object, if a caller holds a reference to `new InvoiceCore()` and calls it directly, the call **does not go through the interceptor**. Therefore, a mandatory policy such as access control must not rely solely on a bypassable proxy; you need to design trusted boundaries and test every valid call path. With weaving mechanisms, the join point scope and ability to intercept internal calls can differ.

The illustrative `observed()` handles only one interface method `execute()`. If a caller invokes `Object` methods on the proxy, the handler may receive those calls too; production code needs dedicated design for identity, equality, logging the proxy object, and methods outside the pointcut.

## 9. Exercise C: designing two independent advice

Suppose tracing and auditing have different evolution lifecycles:

- The operations team wants tracing to add duration or correlation ID, with a sampling policy.
- The business team wants success or failure auditing in a mandatory compliance format.
- Tracing can be disabled during certain performance benchmarks; mandatory auditing must never be skipped.

Split the design into:

```text
Caller
  → TracingAdvice (before / finally)
     → AuditAdvice (after returning / after throwing if policy requires)
        → TargetOperation
```

Answer:

1. What does the order of the two advice change? If tracing wraps outside auditing, does the measured duration include audit cost?
2. Is auditing allowed to run when business logic throws an error, or must there be a separate failure event?
3. If auditing throws an error right after the target has succeeded, should the caller receive success or failure? Business policy must decide before coding.
4. If tracing only samples 1%, does mandatory auditing still run 100%?
5. If an around advice forgets to call `proceed()`, what happens?
6. If retry calls `proceed()` multiple times, how will each target execution and audit be recorded?

**Guideline answer:** each concern should have its own lifecycle, error policy, and scope. The outer wrapper's tracing measurement may include audit time if auditing sits inside. `finally` handles cleanup despite errors, whereas “after returning” runs only upon normal completion. Tracing sampling must never automatically affect mandatory auditing. Do not merge these decisions into a single interceptor merely to reduce line count when their obligations differ.

## 10. Exercise D: identifying concerns from another program

Read the following pseudocode:

```text
function createPayment(request):
    ensureAuthenticated(request.user)
    log("start createPayment")
    validatePayment(request)
    payment = calculateAndPersistPayment(request)
    audit("payment-created", request.user, payment.id)
    log("end createPayment")
    return payment

function cancelPayment(request):
    ensureAuthenticated(request.user)
    log("start cancelPayment")
    validateCancelRequest(request)
    payment = cancelStoredPayment(request.id)
    audit("payment-cancelled", request.user, payment.id)
    log("end cancelPayment")
    return payment
```

Identify:

- Which concerns share the same reason to change across both methods?
- Which parts belong to payment creation and payment cancellation business logic?
- Which points demonstrate tangling within each method?
- What happens if `validatePayment` or `cancelStoredPayment` throws an error? Is the “end” marker logged?
- If `ensureAuthenticated` is moved into advice, which boundaries must be verified so no unchecked call path is left open?
- To audit only when data has been **durably committed**, where should the policy sit relative to the commit boundary?
- Do both operations need the same audit payload, or should they only share the event-emission mechanism?

**Suggested answer:** authentication, trace logging, and the audit mechanism are cross-cutting candidates; the two operations have distinct domain logic and input validation rules. In the pseudocode, “end” at the bottom runs only on the success path; to preserve cleanup on the error path, the requirement must be redefined and structured like `finally`. Authentication is a mandatory guard, so safe refactoring must prove that **every call path accessing protected data** passes through the enforcement boundary. Commit-level auditing cannot be guaranteed merely by “returned normally” if storage still has an uncommitted transaction.

## 11. Testing evidence of scattering and tangling

A test plan should include:

**A. Before/after contract**

- `issue(3)` or equivalent operation yields total 30.
- `reserve(4)` or equivalent operation returns 16.
- `reserve(25)` throws `IllegalArgumentException` with the expected message.
- On the two successes there are two success audit events; on the error there is no success audit.
- Every pass through a selected point must produce enter and exit markers, even on error.
- If advice ordering changes, re-verify marker/log ordering and side effects.

**B. Scope verification**

- Methods matching the pointcut receive advice.
- Methods outside the pointcut are not erroneously audited.
- Direct target calls, proxy calls, self-invocation, and async paths are tested according to the chosen AOP mechanism.
- Do not equate the number of advice invocations with the number of completed business operations when retries or short-circuits exist.

**C. Coverage and regression**

- Unit tests on the core to protect domain rules.
- Integration tests on the instrumented path to assert advice execution.
- Negative tests for invalid inputs and non-matching pointcuts.
- Compare results, exceptions, event counts, and order as conditions vary.
- Use line/branch coverage tools for code, combined with a join point/advice matrix because 100% line coverage does not automatically guarantee a correct pointcut.

**D. Performance after functional correctness**

- Measure advice execution counts before/after: consolidating two lines of code into one definition site does not mean fewer runtime executions.
- Measure proxy/weaving and context overhead on realistic hot paths.
- Avoid putting synchronous I/O or stack trace construction on every invocation just to “confirm AOP works”.
- If needed, use JMH for microbenchmarks and realistic load tests for throughput, allocation, and p95/p99.

In the given example, both the Before and After versions emit **three enter markers, three exit markers, and two success audit lines** across the three calls. The goal of refactoring here is **centralizing responsibilities and reducing tangling**, not cutting mandatory events. Runtime overhead in the After version may differ due to proxy/reflection; measure before claiming the After version is faster.

## 12. Cases that should not be rushed into an aspect

**Business calculation rules:** computing `count * 10` and `20 - units` differ by domain. Forcing them into one advice merely because both perform arithmetic obscures responsibilities rather than solving genuine scattering.

**Validation tied to object invariants:** many data checks belong to the domain model or API contract. Separating them from where data can be created or mutated without reliable coverage leaves invariants easy to bypass.

**Stateful multi-step workflows:** not every sequence of initialization, checking, saving, and confirmation is a cross-cutting concern; sometimes it is business orchestration. Moving a core step into advice can hide an essential workflow from readers.

**Concerns that are not genuinely uniform:** auditing across business operations may share an emission mechanism yet differ in payload, mandatory status, commit timing, and error handling. Forcing all of them into one advice with many conditional branches turns the advice itself into a new tangled blob.

**Unenforced interception points:** if a proxy mechanism cannot see self-invocation or direct calls, do not move a critical security check into interception without resolving that boundary. Sometimes an explicit wrapper/decorator or an explicit domain policy is easier to verify.

AOP is one way to organize *cross-cutting concerns*, not an automatic answer for every piece of duplicated code.

## 13. Identification workflow in a large codebase

Seven steps can be applied:

1. **List concerns.** Name them precisely: success audit, error logging, trace duration, permission check, transaction boundary, cache invalidation—rather than lumping everything under “infrastructure”.
2. **Mark locations.** Find call patterns, annotations, or hooks serving the same purpose across multiple classes. Use code search to build a location table, but read the context before concluding.
3. **Draw a concern × module matrix.** Horizontal axis lists classes/methods; vertical axis lists concerns. A row spanning many columns signals scattering risk; multiple concerns in one column signals tangling risk.
4. **Separate shared policy from specific data.** The rule “log enter/exit in `finally`” can be shared; audit event names or payload structures may still need to be declared in business code.
5. **Define join points and expected pointcuts.** Write both positive and negative cases, especially for overloads, internal calls, exceptions, and concurrency.
6. **Design lifecycle and tests.** Specify before/after advice execution, whether short-circuiting or retrying is allowed, interaction with transactions, and cleanup. Capture a baseline before changing anything.
7. **Evaluate impact.** Compare the number of places to edit when changing policy, readability of the core, tests protecting semantics, and runtime cost. If the new structure is hard to debug or adds high overhead for little benefit, consider a simpler alternative.

### Example concern × location matrix

| Concern \ Location | `Invoice.issue` | `Stock.reserve` | `Invoice.calculateTax` | Shared interceptor |
|---|---|---|---|---|
| Pricing/stock calculation | Compute total | Reduce stock | Compute tax | No |
| Tracing | Yes (Before) | Yes (Before) | Not needed unless policy requires | Yes (After) |
| Success auditing | Yes (Before) | Yes (Before) | Not needed | Yes (After) |
| Domain invariant check | Positive count | Within range | Tax rules | No |

The matrix highlights **tracing/audit rows spanning multiple columns** as scattering and **the first two columns combining multiple concern rows** as tangling. The After version still needs accurate event configuration and must not use a pointcut so broad that it intercepts every calculation function.

## 14. Common identification and refactoring mistakes

1. **“Scattering means copy-pasted identical code.”** Insufficient. The same concern can use slightly different statements across classes.
2. **“Tangling means a method has too many lines.”** Misses the point. A short method mixing security, business logic, and logging can still be tangled.
3. **“All validation is an aspect.”** No. Domain validation is tied to specific invariants and usually belongs at the appropriate domain boundary.
4. **“Extracting duplicated code solves scattering.”** Simply creating a shared helper may still require inserting helper calls into hundreds of methods; the policy remains scattered at trigger points.
5. **“Moving code into AOP automatically intercepts every call.”** False. Interception depends on proxies, weaving, class loaders, self-invocation, and join point scope.
6. **“Auditing can run in `finally` without changing meaning.”** Success auditing in `finally` would run even when business logic throws; success and failure must be separated per contract.
7. **“Matching stdout once means Before and After are always equivalent.”** Not enough. Exceptions, concurrency, retries, side effects, and alternative call paths must also be verified.
8. **“One giant advice solves every concern.”** That may simply move tangling from the domain into the advice; policies and ordering should be defined independently.
9. **“AOP always improves performance.”** AOP helps organize code; proxies, reflection, matching, allocations, and I/O can add overhead. Runtime optimization requires measurement.
10. **“Reducing advice calls takes priority over functional requirements.”** If auditing or permission checks are mandatory, they must not be dropped merely because of high call frequency.
11. **“Scattering is only annoying when adding features.”** It also risks missed edits, inconsistent policy behavior across modules, and difficulty proving coverage.
12. **“No negative tests are needed when the pointcut looks obvious.”** A broad pointcut can accidentally intercept getters or helpers and cause redundant audits, latency, or unintended side effects.

## 15. Extended exercises and evaluation rubric

**Extended exercise 1 — changing audit requirements:** change the policy from “record success only” to “record success or failure, with distinct event types”. Propose handling location, payload, exception semantics, and corresponding tests. Never emit a success label on failure.

**Extended exercise 2 — separating two interceptors:** design `TracingInterceptor` and `AuditInterceptor` working in a chain, with an explicitly defined order. Make one interceptor throw in the after phase, explain what the caller sees and whether cleanup still runs.

**Extended exercise 3 — narrow pointcut:** add a pure `preview` method that requires no auditing; verify tracing/auditing do not run when calling `preview` if the policy targets only state-changing actions. If calls still pass through the proxy handler, distinguish dispatch cost from actual advice execution.

**Extended exercise 4 — internal call path:** have `InvoiceCore.execute()` call a helper on the same object. Compare proxy interception of the helper against a compatible weaving setup. Do not assume all mechanisms behave identically.

**Extended exercise 5 — measuring maintenance impact:** suppose 30 services all need a trace format change. Count the policy definition sites requiring edits in the old version versus the centralized-tracing version. Beyond line counts, evaluate coverage, debugging clarity, and the cost of the new abstraction layer.

### Self-grading rubric

| Level | Indicators |
|---|---|
| Not yet passing | Calls any duplicated snippet an aspect; confuses scattering with tangling or fails to cite specific lines |
| Basic pass | Correctly identifies tracing/auditing scattered across two services; points out multiple concerns in one method |
| Fair | Cleanly separates business logic from cross-cutting handling; explains success/error paths and pointcuts |
| Good | Proposes a verifiable refactoring; preserves results, exceptions, audit counts, and `finally` tracing; includes negative tests |
| Excellent | Distinguishes business meaning of audits from shared mechanism; accounts for self-invocation, proxy vs. weaving, concurrency, retries, and performance/maintenance trade-offs |

## 16. Self-check questions

**1. What is the same concern appearing in 15 classes?** It is a sign of scattering if those locations genuinely share the same reason to change. You must prove the concern and scope rather than relying on mere string duplication.

**2. What is a method containing business logic, tracing, and auditing?** It risks tangling because multiple responsibilities are intertwined; whether extraction is worthwhile depends on their independence and system requirements.

**3. In the sample code, where is the clearest evidence of scattering?** The two trace pairs `I1/I6` and `S1/S6` sharing the same policy, and the two audit statements `I4/S4` located in different services.

**4. Should `count <= 0` and `units > 20` be moved into the same advice?** Not merely because both are `if` statements. They protect distinct domain invariants; good structure keeps them enforced at a trusted boundary.

**5. Why does success auditing not belong in `finally`?** Because `finally` executes even when an exception is thrown. Placing a success audit there would record a failed transaction as a success.

**6. Has the refactoring completely eliminated scattering?** It centralizes the tracing/auditing mechanism in the example, yet event data and applicability configuration still exist at appropriate boundaries. Correctness also depends on every call path needing interception passing through the mechanism.

**7. After refactoring, did the business logic change?** For the executed cases, the results, exceptions, and stdout are identical. Claiming full equivalence requires additional testing for other call paths and states.

**8. Why is “less code” insufficient proof of good design?** It can drop mandatory policies, hide behavior, hinder debugging, or add overhead. Quality is judged by separation of responsibilities and preserved invariants.

**9. Does a shared static helper solve every problem?** No. It consolidates implementation, while call sites remain scattered; AOP can centralize trigger rules too if join points and pointcuts fit. In some problems, a helper is clearer and sufficient.

**10. What is the main takeaway from the sample program?** Analyze scattering along the **one concern — many places** axis, and tangling along the **one place — many concerns** axis. Extracting tracing/auditing is valuable only if conditions, ordering, outcomes, and interception scope remain intact.

**Remember:** The first step in AOP design is not writing advice, but *classifying reasons to change in the existing code*. Identify evidence of scattering/tangling, keep business logic where it belongs, choose clear join points, and use tests on outputs, exceptions, and side effects to verify that the separation is genuinely safe.