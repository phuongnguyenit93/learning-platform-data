# Advice Ordering When Multiple Interception Layers Exist

When there is only one advice at a join point, it is easy to picture: **before** code runs prior to business logic, and **after** code runs after business logic. However, in Aspect-Oriented Programming (**AOP**), a single join point can be selected by multiple aspects or multiple advices simultaneously. Then the critical question is no longer merely "which advice runs?" but also **"in what order do they run, which one wraps which, and what happens if one layer blocks, throws an error, or changes the result?"**.

This is not just an issue of log line ordering. Ordering can decide whether access checks occur before or after opening a transaction, whether timing measurements include authorization checks, whether exceptions reach the rollback layer, and what data gets recorded when business logic fails.

This article presents general reasoning principles using a nested-advice model and a standalone runnable Java 17 example. **There is no universal default order across all AOP systems.** Precedence declaration syntax, how advices combine, tie-breaking rules, and certain semantics depend on the specific tool's join point and weaving model.

## 1. From one advice to multiple interception layers

In AOP:

- **Join point** is an execution point where the model supports interception, such as a method call or method execution.
- **Pointcut** selects the set of join points an advice/aspect cares about.
- **Advice** is additional processing before, after, or around that point.
- **Aspect** groups pointcuts, advice, and state related to a cross-cutting concern.
- **Weaving/combination** determines how additional behavior is combined with the business flow.

Suppose operation `pay()` is simultaneously subject to three concerns:

1. **Access control:** reject requests lacking payment permission.
2. **Transaction:** prepare resources, commit on success, roll back on failure.
3. **Observability:** write logs and measure latency.

If all three apply at one point, simply "having all three" is insufficient to guarantee correctness. One order checks authorization **before** opening transaction resources; another order opens the transaction and then checks authorization. Both can be produced by a composition mechanism, yet their costs and semantics differ.

The first thing to identify is **the set of advices that actually apply**. Two advices can only contend for ordering at an execution if both of their pointcuts match the join point under consideration and the mechanism actually intercepts at that point. Point selection rules and ordering rules are **two separate responsibilities**.

## 2. Core mental model: nested layers

For **around**-style handlers authorized to proceed to the next behavior, an intuitive way to think is creating wrapping layers:

~~~text
Caller
  |
  v
[OUTER: access check]
  |
  v
[MIDDLE: transaction]
  |
  v
[INNER: logging]
  |
  v
[BUSINESS]
  |
  v
[INNER: finish logging]
  |
  v
[MIDDLE: finish transaction]
  |
  v
[OUTER: finish]
  |
  v
Caller receives result/exception
~~~

This is **one nesting order we chose for illustration**, not a mandatory order on any platform.

An outer layer generally **enters before** an inner layer; when layers allow proceeding and execute normally, completion unfolds in the **reverse** direction:

- **Entry:** Outer → Middle → Inner → business.
- **Exit:** business → Inner → Middle → Outer.

This pattern mirrors nested function calls and stack mechanics, often called "first in, last out" in wrapper organization.

However, do not overgeneralize that **every before/after advice is implemented as a wrapper**. An AOP system may weave advice at specific pre/post points or apply dedicated precedence rules. The nesting model here helps analyze behavior; on a real platform, verify ordering against its contract.

## 3. Advice kinds and order in each branch

Common conceptual forms:

| Advice | Timing | When multiple layers nest |
| --- | --- | --- |
| **Before** | Before the intercepted part begins | In wrapper model: outer before inner |
| **After returning / success** | After the intercepted part ends normally | Inner handles success, then outer |
| **After throwing / error** | After the intercepted part ends with an exception | Inner observes error, then outer, if error propagates |
| **After / finally** | When exiting scope whether success or failure | Inner finishes/cleans up before outer |
| **Around** | Surrounds next execution | Can perform pre/post work, proceed, block, or handle results and errors |

Exact names and capabilities vary by AOP mechanism. In particular, **after returning is not synonymous with finally**; the success branch does not run when the enclosed part ends with an exception. **After throwing** should also not be treated as a mandatory block running after every call; it is tied to the error path per contract.

### 3.1 Success branch

~~~text
OUTER before
  MIDDLE before
    INNER before
      BUSINESS success
    INNER after-success
    INNER finally
  MIDDLE after-success
  MIDDLE finally
OUTER after-success
OUTER finally
~~~

If layers have both success and finally handling, the specific order **success before finally** in the description above comes from the illustrative `try/catch/finally` structure in the example section. Do not treat this diagram as a claim about precedence among independently declared advice kinds across all tools.

### 3.2 Failure branch

~~~text
OUTER before
  MIDDLE before
    INNER before
      BUSINESS throws error
    INNER after-error
    INNER finally
  MIDDLE after-error
  MIDDLE finally
OUTER after-error
OUTER finally
CALLER receives error
~~~

If an inner layer **swallows the exception and returns a normal result**, an outer layer may see **success**, no longer seeing the error. If an inner layer throws a **new exception**, the outer layer sees the new exception. Thus, **advice ordering and ability to alter control flow directly affect which branches run**.

### 3.3 Why is `finally` valuable?

Tasks such as stopping timers, clearing temporary context, releasing resources, or recording completion should be placed in a mechanism **guaranteed to execute when exiting the corresponding scope**. In Java, `finally` is a construct expressing this behavior. Still, a new error thrown inside `finally` can mask the original exception or alter the outcome; cleanup code must be designed carefully.

## 4. Before order does not necessarily match after order

A common misconception is:

> "If A runs before B, then A must also run before B in the after part."

This is false in **nested structures**. If A wraps B, A may run before B on entry, yet upon completion B runs its after/finally part before A.

~~~text
A.before
  B.before
    business
  B.after
A.after
~~~

If someone reads logs looking only at the `before` lines and concludes the `after` order must match, they may think the tool is malfunctioning. In fact, reversing on exit is the natural consequence of **A wrapping B**.

Distinguish two definitions of precedence:

- **Entry order (entry/outer precedence):** A is outside B, so pre-logic in A runs earlier than B.
- **Exit order (exit/unwind order):** A receives control after B has completed its post-processing.

Some AOP models define precedence as **higher-precedence layers wrap outside lower-precedence ones**; other models define specific rules per advice type. Only when you know the exact platform model can you conclude the order of each part.

## 5. Standalone runnable Java 17 example: three advice layers

The following program **manually composes Java wrapper layers** to simulate *multiple-around-advice semantics* without needing a specific AOP library. It demonstrates:

- Entry order `SEC → TX → LOG`.
- Exit order `LOG → TX → SEC`.
- Differences between the success path and the exception path.
- Each layer's `finally` still running when what lies inside it throws an error.

Save as file `AdviceOrderDemo.java`:

~~~java
public class AdviceOrderDemo {
    @FunctionalInterface
    interface Action {
        String call() throws Exception;
    }

    static Action layer(String name, Action next) {
        return () -> {
            System.out.println(name + " BEFORE");
            try {
                String result = next.call();
                System.out.println(name + " SUCCESS " + result);
                return result;
            } catch (Exception error) {
                System.out.println(name + " ERROR "
                        + error.getClass().getSimpleName());
                throw error;
            } finally {
                System.out.println(name + " FINALLY");
            }
        };
    }

    static String perform(String value) {
        System.out.println("BUSINESS " + value);
        if ("bad".equals(value)) {
            throw new IllegalArgumentException("bad request");
        }
        return "ok:" + value;
    }

    static void run(String value) {
        System.out.println("CASE " + value);

        Action business = () -> perform(value);
        Action withLog = layer("LOG", business);
        Action withTransaction = layer("TX", withLog);
        Action withSecurity = layer("SEC", withTransaction);

        try {
            System.out.println("RESULT " + withSecurity.call());
        } catch (Exception ex) {
            System.out.println("CALLER " + ex.getMessage());
        }
    }

    public static void main(String[] args) {
        run("good");
        run("bad");
    }
}
~~~

Compile and run with Java 17+:

~~~bash
javac AdviceOrderDemo.java
java AdviceOrderDemo
~~~

Exact stdout from this code:

~~~text
CASE good
SEC BEFORE
TX BEFORE
LOG BEFORE
BUSINESS good
LOG SUCCESS ok:good
LOG FINALLY
TX SUCCESS ok:good
TX FINALLY
SEC SUCCESS ok:good
SEC FINALLY
RESULT ok:good
CASE bad
SEC BEFORE
TX BEFORE
LOG BEFORE
BUSINESS bad
LOG ERROR IllegalArgumentException
LOG FINALLY
TX ERROR IllegalArgumentException
TX FINALLY
SEC ERROR IllegalArgumentException
SEC FINALLY
CALLER bad request
~~~

### 5.1 Why is the exit order reversed?

In `run`, `layer("LOG", business)` is the innermost layer; `layer("TX", withLog)` wraps outside it; and `layer("SEC", withTransaction)` is the outermost layer. Calling `withSecurity.call()` executes:

1. Prints `SEC BEFORE`.
2. Calls into `TX`, printing `TX BEFORE`.
3. Calls into `LOG`, printing `LOG BEFORE`.
4. Calls `business`.
5. `LOG` receives the result or error and runs `finally`.
6. `TX` receives the result or error from `LOG` and runs `finally`.
7. `SEC` receives the result or error from `TX` and runs `finally`.

This is the **call stack**. When an exception occurs, the corresponding `catch` and `finally` blocks run from the inner scope outward, unless a layer catches and transforms the error.

### 5.2 The example has no real permission check or transaction mechanism

The names `SEC` and `TX` are merely labels on wrapper layers so readers can see the order. The program **does not authenticate permissions** and **does not open/commit/roll back transactions**. Building real aspects for those functions requires policies, resources, and concrete execution boundaries.

Nor does the program register pointcuts, automatically weave bytecode, or prove the default order of any AOP platform. This wrapper model clearly illustrates an **order intentionally composed by the designer**, to analyze behavior before moving to real tool syntax.

## 6. What changes if layer order is changed?

Suppose we keep the same three handlers, but change from:

~~~text
SEC → TX → LOG → BUSINESS
~~~

to:

~~~text
LOG → TX → SEC → BUSINESS
~~~

The difference is not merely print order:

- If **SEC is outermost** and can reject before forwarding, invalid requests can stop **before TX opens a transaction**.
- If **TX is outside SEC**, transaction resources may be opened and then rejected, incurring cost and triggering rollback/cleanup earlier.
- If **LOG is outside SEC**, rejections can be logged by the outer layer (if the log layer handles the returned error).
- If **LOG is inside SEC**, when SEC rejects and **does not proceed**, the inner LOG may **not run**, so counters inside LOG may miss rejections.
- If timing advice sits **outside TX**, measurements may include transaction open/close time; **inside TX**, the measured scope is narrower.

A design must state **which activities should be included in measurements/logs** and **which layer has authority to reject before which other layer**. Ordering can only be judged correct relative to business and operational goals.

## 7. Separate before/after and around cannot be merged mechanically

In the wrapper model, `before`, `after-success`, `after-error`, and `finally` are simply code spots before/after the forward call. In a real AOP system, however, they can be **independent advices** with different precedence rules.

Example expressing desired intent:

~~~text
Before(Security)
Before(Audit)
Execution(Business)
AfterReturning(Audit)
AfterFinally(Security)
~~~

This is **a desired sequence**, not default syntax/output. We cannot know whether it holds for the tool in use until we confirm:

1. Do Security and Audit match the same point under consideration?
2. Does the mechanism support before, after returning, and finally at that join point kind?
3. What precedence or advice ordering declarations does the tool support?
4. Are ordering rules between **different aspects** and **multiple advices within the same aspect** defined separately?
5. If priorities tie or no precedence relation exists, is behavior deterministic?

**Never infer execution order solely from source line order, aspect definition order, file name order, or Reflection listing order.** Only when the tool's contract explicitly specifies them can they serve as rules.

## 8. How to specify order when supported by the platform

AOP models may offer **priority**, **precedence**, **ordering**, or **before–after** relations between aspects/advices. Syntax names and interpretations vary, so the example below uses intent pseudocode:

~~~text
outermost: Security
next:      Transaction
innermost: Observability

effective nesting:
Security( Transaction( Observability( Business ) ) )
~~~

This sequence expresses **nesting** order. If a platform uses numeric order values, read carefully whether **larger or smaller numbers have higher priority**. If it uses lists or ordering relations, verify whether it governs **entry order**, **precedence**, **before execution order**, or a tool-specific meaning.

### 8.1 Partial orders and ties

Not every concern needs a total global order. For instance, you might only require `Security` to wrap `Transaction`, while an independent metrics aspect could sit outside both or inside depending on the goal. When relevant relations are under-specified, the platform may apply its own tie-breaking or leave order unspecified.

Therefore, specify **ordering relations that genuinely matter**, and test where order could still vary.

### 8.2 Avoid conflicting circular requirements

Rules like `A before B`, `B before C`, yet `C before A` form a cycle. A linear order cannot satisfy all three. The system may detect an error, reject configuration, or apply another rule; do not guess the outcome. As aspect ordering grows, draw a dependency graph to avoid contradictions.

### 8.3 Stable ordering as code evolves

Adding a new aspect can alter the effective order at a join point even when business code is unchanged. Tests should assert **important functional relationships** rather than merely comparing a static list of advice names. For example, "permissions are checked before side effects occur" matters more than "Security has priority number 10."

## 9. Multiple advices in the same aspect

A single aspect can contain multiple advices, even multiple advices of the same kind (e.g., two before advices). Do not assume their source declaration order equals execution order.

Possible cases:

- The model specifies ordering within the same aspect separately from ordering across aspects.
- The model permits explicitly ordering multiple advices.
- Tie order is unspecified, or depends on how weaving occurs.
- One advice matches at a call join point while another matches at an execution join point: looking like the same business operation, yet actually acting at **two distinct join points**.

If two sequential advices have tight data dependencies—for instance, step B must read state just initialized by A—sometimes **combining them into one advice with explicit internal ordering** is easier to maintain than relying on incidental ordering between two independent advices.

Where handling logic depends specifically on result states, consider consolidating it into a clear `try/catch/finally` structure if the current model offers no ordering guarantees.

## 10. Scenarios where ordering changes execution flow

### 10.1 Before advice throws or blocks continuation

A before advice may detect invalid data or insufficient permissions and throw an exception. In that case:

- Business logic might never run.
- Advices sitting **after the rejection point on the entry path** might not run.
- Outer layers with error/finally handling can still observe the rejection.
- Do not assume a business-related `after returning` runs when the business logic never actually ran.

Access-control goals typically require rejection to occur **before protected side effects**, and every valid entry point to be checked. Advice ordering does not substitute for defining the right join point scope.

### 10.2 Around advice skips `proceed`

An around advice can decide not to call proceed (if allowed by the mechanism). Then inner layers and business logic do not run. This can be used for caching, circuit breaking, or an intentional skip policy, yet must respect the method contract and not accidentally bypass mandatory checks.

If a caching layer sits **outside** authorization and returns a cache hit without proceeding, the inner authorization layer will not run. Such a design can open a security hole if cached data must be protected per user. Clearly analyze **which layer can short-circuit which layer**.

### 10.3 Around advice proceeds multiple times

When the mechanism allows calling `proceed` multiple times, inner advices and business logic can execute multiple times. This can be valid for retries, yet can produce duplicate side effects: charging twice, incrementing counters twice, or sending duplicate notifications.

A metrics layer outside retry may count **one logical request**, whereas a layer inside may count **multiple attempts**. Both measurements can be valid, yet their units differ. Name metrics clearly: `requests` differs from `attempts`.

### 10.4 Advice transforms exceptions

Suppose business logic throws `IOException`, and an inner advice catches it and returns a failure result object instead of rethrowing. Then:

- Inner advice travels through the error branch and converts it into a normal value.
- Outer advice may observe a **normally returning call**, running its success handler.
- An outer transaction wrapper may treat this as success if it only rolls back on exceptions.

Therefore, when pairing advice with transactions, **do not rely solely on the name after-error**. Know whether any layer can swallow errors, change error types, or return failure data as a normal value.

### 10.5 Advice itself throws in after/finally

An error raised **after business succeeds** inside an inner advice can cause outer advice to see an error. Conversely, an error in `finally` can mask the original exception. Logging/metrics and cleanup systems should minimize error-prone side effects and establish clear policies for preserving and reporting secondary errors to avoid breaking business contracts.

## 11. Log and trace observation must not be conflated with business order

A system with multiple threads, async tasks, and asynchronous loggers can display log lines in a different order from the **happens-before relationship** of a concrete processing chain. Even when wrappers execute in the right order, shipping/storing logs to external systems can be scheduled independently.

Therefore:

- Use a **correlation ID** or trace ID to group events belonging to the same run.
- When proving advice order, record events directly into a sequential list in a synchronous test rather than inferring from multithreaded logs.
- Distinguish the order of **processing start**, **callback completion**, and **data appearing in the log system**.
- Do not assume after-returning on a method returning `Future`/`CompletionStage` means the async work finished. After-return advice may run when the method **returns the result handle**, before the task finishes. To act on completion, hook the completion signal via an appropriate mechanism.
- Do not assume thread-bound context automatically propagates across every thread or background task.

### 11.1 Where to place duration timing?

~~~text
METRICS(
    SECURITY(
        TRANSACTION(
            BUSINESS
        )
    )
)
~~~

If metrics wraps everything on the outside, measured time may include authorization checks and transaction handling. If metrics wraps right around business logic, it may **exclude** those parts. When a request is rejected before business logic, metrics inside business will not run, whereas outer metrics can record rejection latency. The measured scope must be **named accurately**; do not call every measurement "business time."

## 12. Consequences of pointcuts and multiple join points

A method call usually leads to a method execution, yet you cannot always treat them as **one join point**. If one aspect selects **call** and another aspect selects **execution**, both can act on the same operation at two different locations.

~~~text
Caller
  |
  +--> call advice
          |
          +--> execution advice
                  |
                  +--> method body
~~~

The diagram is only a simple conceptual case. Actual presence and order depend on weaving, dispatch, call kind, and the points supported by the model.

Examples that often surprise developers:

- Calling nested methods generates additional execution join points.
- A logging advice calls a helper; the helper also matches the pointcut, causing **self-interception/advice recursion**.
- Proxies only intercept calls going through the proxy; self-invocation on the target object can bypass proxy advice.
- Bridge/synthetic methods or generated code may appear in class files, yet an AOP engine may skip them or apply different rules. Do not assume every method visible via Reflection produces execution advice.
- Constructors, field access, exception handlers, and other special points exist only when supported by the AOP model.

A conclusion valid for ordering at **one point with one set of advices** does not automatically transfer to different join point chains.

## 13. Handling multiple aspects: design by invariants rather than names

### 13.1 Security and transaction resources

Invariant to uphold: *a rejected request must not execute protected side effects*. This implies checking permissions early enough and ensuring it cannot be bypassed by caching, retries, or proxy bypass.

Whether transactions open before or after permission checks depends on goals and contracts, though normally you avoid allocating unnecessary resources before knowing whether the request is permitted. However, if permission checking itself requires a consistent transactional context, design boundaries specifically; do not impose a single universal order on every system.

### 13.2 Transactions and retries

If retry sits **outside the transaction**, each attempt can run in its own transaction, provided the mechanism and configuration actually create a new transaction per attempt. If retry sits **inside the same transaction**, multiple attempts may share already-faulted state, leading to different behavior.

What matters is **defining transaction boundaries and attempt boundaries**, not merely writing "Retry has higher priority than Transaction." Rollback-triggering errors, marking transactions rollback-only, and business idempotency must be handled per real contract.

### 13.3 Logging and data security

Placing logging outside authorization helps observe rejections, yet can also accidentally log unauthorized/unvalidated data. Placing logging inside authorization protects data better, yet misses rejection events. Consider designing a **rejection audit** with minimal data on the outside and **business logging** after authentication, rather than forcing one advice to satisfy every need.

## 14. Testing advice ordering

Do not only test "every advice ran." Test **order, counts, branches, and observable effects**.

| Scenario | What to verify |
| --- | --- |
| Business succeeds | Layers enter and exit in expected order; result is not altered unintentionally |
| Business throws | Error/finally branches match expectations; exception propagates or transforms per contract |
| Before blocks | Inner layers do not run; outer cleanup runs as needed |
| Around does not proceed | Do not assume inner business/advice ran |
| Retry proceeds multiple times | Accurately counts attempts and logical requests |
| Inner swallows error | Outer sees proper success signal or transformed error state |
| After/finally throws | Does not accidentally mask original error outside policy |
| Two equal-priority advices | If platform does not guarantee order, do not rely on invariants depending on it |
| Multiple join points | Know whether it is call or execution and whether weaving covers all call paths |
| Asynchrony | Distinguish returning handle from actual completion |
| Changing order | Observe intended differences in transaction, security, logging, or timing |

A useful technique is testing with a **sequential event list**:

~~~text
expected = [
  "SEC.before",
  "TX.before",
  "LOG.before",
  "BUSINESS",
  "LOG.success",
  "LOG.finally",
  "TX.success",
  "TX.finally",
  "SEC.success",
  "SEC.finally"
]
~~~

This is pseudocode data for assertions, not syntax of a specific AOP framework. This list corresponds to the **chosen nesting model** and success branch; on another system, build `expected` per its actual contract.

To avoid brittle tests, separate **mandatory ordering constraints** (such as Security before side effects) from non-essential order (such as two independent metrics). If ordering between two equal-priority advices is undefined, separate them or configure explicit precedence instead of relying on incidental run output.

## 15. Common misconceptions

1. **"The advice declared first always runs first."** There is no general rule like that; read the platform's ordering/precedence contract.
2. **"Whichever before runs first, its after also runs first."** False for nested wrappers, because the exit path normally reverses.
3. **"After runs even on errors."** Distinguish after-success, after-error, and finally.
4. **"Since multiple advices exist, all of them are guaranteed to run."** Before can throw, around can skip proceeding, or the point may not be woven.
5. **"Ordering alone guarantees access control."** If pointcuts fail to cover an entry path or an outer advice short-circuits, ordering alone is insufficient protection.
6. **"Outer advice always sees the original exception."** Inner advice may transform, swallow, or replace the exception.
7. **"Running a method once means each advice runs once."** Retries, multiple join points, bridges/proxies, or specific weaving mechanisms can produce different counts.
8. **"Logs appearing in this order prove every thread runs that way."** Logging itself and async execution can affect display order.
9. **"Smaller order numbers always mean higher priority."** Number conventions and priority meaning depend on the model; never guess.
10. **"There is only one right order for Security–Transaction–Logging."** Ordering must be designed from specific invariants and desired observation scope/cost.

## 16. Self-check exercises

### Exercise 1: Wrapping order

Given three layers `A(B(C(Business)))`, each printing `before`, then calling the inner layer, printing `success` on return, and `finally` on all branches.

If business succeeds, what is the right order?

**Answer:** `A.before → B.before → C.before → Business → C.success → C.finally → B.success → B.finally → A.success → A.finally`.

### Exercise 2: Blocking from an outer layer

In the same structure, `A` detects insufficient permissions and throws an exception **before calling B**. Can we assert that `B.before`, `C.before`, and `Business` run?

**Answer:** No. They are not invoked along this execution path. Catch/finally handlers of scopes *already entered* may run as structured. Design rejection logging in a scope that actually sees that error.

### Exercise 3: Error converted to success

`C` catches an exception from business logic and returns a fallback value. Must `B` and `A` run their after-error branches?

**Answer:** No. If they receive a normal value from `C`, they can run their success branches. Therefore, never rely solely on exceptions to roll back when an inner layer might transform errors.

### Exercise 4: Latency measurement

You want to measure total time from when a request enters the permission-check layer until a result is returned. Should the timing layer sit outside or inside the permission-check layer?

**Answer:** Place it outside the scope to be measured so the measurement includes that part; then verify the rejection branch too. If you only want to measure business processing, place it inside the post-check scope. There is no "best position" without first defining the quantity being measured.

### Exercise 5: Two join point kinds

One advice selects method call, another selects method execution of the same method. Can you take the same precedence rule between two advices at *one join point* to guarantee the whole program has identical ordering?

**Answer:** You cannot infer that. Those are two different join point kinds and may occur at two distinct locations. You must understand the weaving mechanism and actual call paths.

## 17. Practical application checklist

When a team plans to add a new aspect to a system with multiple advices, document:

- **The join points actually involved**, and which pointcuts match at each point.
- **Advice kinds** (before, after-success, after-error, finally, around) and abilities to proceed/block/alter errors.
- **Desired outer–inner nesting relationships**; entry order and exit order.
- **Mandatory invariants:** authentication before side effects, rollback as needed, leak-free cleanup, no double counting.
- **Platform ordering configuration:** precedence rules, tie-breakers, conflicts, differences between multiple aspects and advices within one aspect.
- **Edge branches:** exceptions, retries, cache hits, short-circuits, asynchrony, self-invocation, and methods outside weaving scope.
- **Ordering tests:** several clear expected traces covering success, rejection, and error cases, plus business correctness tests.

**Conclusion:** In a multi-layer interception model, advice ordering must be understood as **an outer–inner nesting relationship capable of altering control flow**, not merely declaration order. With nested wrappers, pre-processing typically runs **outer → inner**, while post-processing/stack unwinding typically runs **inner → outer**. However, how ordering, advice groups, and join points are determined depends on the AOP platform; sound design must rest on explicit contracts, success/error branches, and tested business invariants.
