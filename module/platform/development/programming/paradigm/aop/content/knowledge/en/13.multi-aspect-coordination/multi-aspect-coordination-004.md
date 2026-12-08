# Ordering Relationships Between Before, After, and Error Advices in Multi-Aspect Coordination

## 1. Lesson objectives

In **Aspect-Oriented Programming (AOP)**, an **aspect** encapsulates cross-cutting behavior such as auditing, authorization checking, logging, timing, retry, and transaction coordination. A **pointcut** selects **join points** within the execution model supported by the AOP tool; **advice** defines what to do at the selected point.

When **multiple aspects apply at the same join point**, simply knowing “advice A and advice B both match” is not enough. Effective order can determine:

- Who gets to check permissions first?
- Which advice observes the original business result and which sees only a transformed result?
- Does logging happen before or after another advice converts an exception?
- Does a throwing `before` advice prevent another advice from running?
- On which branches do `after returning`, `after throwing`, and `after/finally` execute?
- If an `after` advice itself throws an error, what might the caller receive?
- Does an outer advice see errors originating from an inner advice?
- Does an `around` advice that does not call next cause expected advices to be skipped?

This lesson provides a **nested-execution reasoning model**, success/failure path tables, a standalone Java 17 example, and a testing strategy. **There is no fixed ordering that applies across all AOP tools**; whenever a specific precedence rule is discussed, the lesson explicitly states the tool context.

## 2. Terms to distinguish

| Term | Meaning | Impact on ordering |
| --- | --- | --- |
| **Join point** | Point/event where the AOP mechanism can intervene | Defines the shared advised boundary |
| **Pointcut** | Rule selecting join points | Multiple pointcuts can match together |
| **Before advice** | Behavior prior to continuation | Can block inner layers if it throws |
| **After returning advice** | Behavior on normal completion path | Only runs when the observed part returns normally per its semantics |
| **After throwing advice** | Behavior on a matching error exit path | May see business errors or errors from inner advice layers |
| **After/finally advice** | Behavior at exit | Typically acts like `finally` at the enclosed boundary |
| **Around advice** | Surrounds and controls the continuation | Can call, skip, re-call, or transform the result if supported by the tool |
| **Precedence/priority** | Priority relationship among advices/aspects | Determines who wraps whom and who runs first at each phase |
| **Proceed/continuation** | Transfers control to lower-precedence parts or the original operation | Determines whether the business body is reached |
| **Caller** | External code observing return or exception | Sees only the outcome after all advice layers |

**Higher priority** does not mean “every code block of that aspect always runs earlier than every code block of a lower-priority aspect”. In a surrounding model, **entry parts** can run outer-to-inner, whereas **exit parts** unwind inner-to-outer.

## 3. The layered model: the key to understanding order

Suppose two aspects apply to the operation `placeOrder()`:

- **Aspect A** on the outer layer.
- **Aspect B** on the inner layer.
- `BusinessOperation` as the final target processing.

Diagram:

```text
Caller
  |
  v
Aspect A: enter / before
  |
  v
Aspect B: enter / before
  |
  v
BusinessOperation
  |
  v
Aspect B: after / exit
  |
  v
Aspect A: after / exit
  |
  v
Caller
```

Mental expression:

```text
A(B(BusinessOperation))
```

When every layer **forwards normally**, a typical sequence is:

```text
A.before
B.before
business
B.afterReturning
B.afterFinally
A.afterReturning
A.afterFinally
```

However, do not read the lines above as a universal specification for every DSL. That is **one illustrative sequence ordered with A outer, B inner**, where each layer has specific hooks. A tool may attach an advice at a different boundary or apply its own precedence rules.

### 3.1. Distinguishing “entry” order and “exit” order

Picture `A` and `B` as two pairs of parentheses:

```text
A.before (
    B.before (
        business()
    ) B.after
) A.after
```

The before parts appear in **outer → inner** order. The after parts appear in **inner → outer** order. This is a property of **deterministically ordered nesting**, not merely a flat list of functions running sequentially.

### 3.2. With three aspects

With `Security(Audit(Metrics(Business)))`:

```text
Security.before
Audit.before
Metrics.before
Business
Metrics.after
Audit.after
Security.after
```

If `Security.before` rejects before continuing, `Audit`, `Metrics`, and `Business` may never be entered. However, cleanup or after logic of **an outer layer that has already begun wrapping the path** may still run depending on its scope.

## 4. Before advice: ordering and authority to block continuation

**Before advice** runs prior to the part it observes. With multiple before advices, the tool may use precedence to determine order.

In a prioritized model:

```text
A.before -> B.before -> business
```

If `A.before` throws `AccessDenied`:

```text
A.before -> throw AccessDenied
            B.before: not yet run
            business: not yet run
```

If `B.before` throws:

```text
A.before
B.before -> throw ValidationFailure
            business: not yet run
            A.outerCatch/outerFinally: may observe during unwinding
```

**Two notes:**

1. Whether a throwing `before` advice prevents another advice depends on **actual position in the chain**.
2. You cannot claim “every after advice runs even when the first before fails”. If the scope wrapped by an after advice has not started yet, that hook may never get a chance to run.

### 4.1. Before used for intentional rejection

A security advice may need to block an operation before business code executes. In that case, **the absence of business logs** is correct. Tests must verify the target ran **0 times**, not merely assert the exception type.

### 4.2. Before used only for telemetry must handle its own errors

If a `before` advice only records metrics yet the metric client itself throws, it can unintentionally disrupt business execution. Policy may require:

- Optional metrics: keep the business path running, report auxiliary errors safely.
- Mandatory audit: may fail-closed if required evidence cannot be recorded.
- Access control: check failures must not default to “allow”.

This is a design decision, not something automatically inferred from the advice type.

## 5. After returning: runs after the observed part returns normally

An **after returning advice** is tied to the **normal** completion path. If the continuation throws a matching error, this advice typically **does not run** for that failure path.

In a successful `A(B(Business))` model:

```text
A.before
B.before
Business -> return "OK"
B.afterReturning
A.afterReturning
Caller -> "OK"
```

If business throws and no inner layer recovers, neither after returning in the model above will run.

### 5.1. “Normal return” is relative to each layer

Example:

```text
A(
    B(
        Business -> throw KnownFailure
    )
)
```

If `B.around` catches `KnownFailure` and returns a valid fallback value, then from `A`'s perspective, `proceed` **returned normally**. At that point, after returning on the outer layer **can run**, even though the original business body threw an exception.

Therefore, never assert “if after returning runs, business definitely succeeded at the root layer”. It only indicates that **the path observed by that advice** returned normally under engine semantics.

### 5.2. After returning can itself fail

Suppose business already created an order and returned an ID, and then a metric-recording advice throws `MetricFailure`. The caller may receive an exception instead of the order ID, even though the side effect already occurred.

This is a major risk for retries: **the caller receiving an error does not mean the business operation did not complete**. When coordinating multiple aspects, a post-processing error in an inner layer can reach after throwing on an outer layer.

## 6. After throwing: observing the error branch at the right boundary

**After throwing advice** is triggered when the execution it observes exits via an exception **matching the error type filter**, per tool semantics.

Model example:

```text
A.before
B.before
Business -> throw BusinessFailure
B.afterThrowing(BusinessFailure)
A.afterThrowing(BusinessFailure)
Caller catches BusinessFailure
```

Many tools allow binding the exception to log its type/message or context.

In multi-aspect coordination, however, three variants must be distinguished.

### 6.1. Inner advice throws a new error instead of the original

```text
Business -> throw BusinessFailure
B.afterThrowing -> throw AuditFailure
A.afterThrowing -> sees AuditFailure
Caller -> AuditFailure
```

Depending on the design, `BusinessFailure` can be lost if `B` does not preserve it in `cause` or `suppressed`.

### 6.2. Inner advice returns a fallback

```text
Business -> throw BusinessFailure
B.around catches -> return FALLBACK
A.afterReturning(FALLBACK)
Caller -> FALLBACK
```

At the outer layer, there is no thrown branch exiting the continuation, so outer after throwing may not run; instead, after returning matches the recovered result.

### 6.3. Errors can come from advice, not business

```text
Business -> return "OK"
B.afterReturning -> throw MetricFailure
A.afterThrowing -> sees MetricFailure
```

Do not name an event “business-error” simply because outer after throwing saw an error; know the error's source in the chain.

### 6.4. Filtering by error type

If an after throwing accepts only `IOException` while the error is `IllegalArgumentException`, that advice may not match. When multiple after throwing advices match different types, which advices actually run depends on exception type relationships, not only precedence.

## 7. After/finally: the concept of “always runs” has boundaries

An **after/finally advice** typically describes work performed when the join point or surrounded scope terminates **normally or via exception**.

For a layer already entered:

```text
try:
    proceed()
finally:
    finalizeForThisLayer()
```

This is **pseudocode**; the `try` scope and placement of `before` in each engine must be examined specifically.

Example when business fails:

```text
A.before
B.before
Business -> throw
B.afterThrowing
B.afterFinally
A.afterThrowing
A.afterFinally
Caller -> exception
```

If `B.before` throws **before entering B's try/finally region**, `B.afterFinally` in a manual implementation **will not run**. Conversely, `A.afterFinally` can still run because layer A already established a `finally` wrapping the call to B.

**“Finally always runs” holds only within the control scope actually established**, subject to language/runtime limits; there is no promise that every after advice across the whole system runs after every error.

### 7.1. A failing cleanup can mask an earlier error

In Java:

```java
static void example() {
    try {
        throw new IllegalArgumentException("original");
    } finally {
        throw new IllegalStateException("cleanup");
    }
}
```

This is an **illustrative Java snippet**. The caller receives `IllegalStateException("cleanup")`; `IllegalArgumentException("original")` is not automatically attached to `cause` or `suppressed`.

When multiple aspects perform cleanup, an error in an outer layer can mask an inner layer's error. Design clear **primary/secondary error priority** and cause-preservation policies.

## 8. Precedence is priority order, not the order of all log lines

Suppose `A` has higher precedence than `B` at the same join point.

In a typical **nested advice model**:

- On the **entry** path, `A.before` may run before `B.before`.
- On the **exit** path, `B`'s after may run before `A`'s after.
- `A.around` may have authority to decide whether to continue down to `B`.
- `A` may observe the result or error already transformed by `B`.

Think in terms of **authority to wrap the execution beneath** rather than a flat table “A always comes before B”.

Example:

```text
A [entry]
    B [entry]
        business
    B [exit]
A [exit]
```

To know the real order in a tool, read:

1. Precedence rules across **different aspects**.
2. Rules among advices **within the same aspect**.
3. Rules for before / after returning / after throwing / finally / around.
4. Ordering when multiple pointcuts match together.
5. Cases with no explicit order declaration: does the tool guarantee one or not?

### 8.1. Precedence is not a total order in every model

A system may only declare:

```text
Security before Metrics
Audit before Metrics
```

Yet **say nothing** about whether Security or Audit comes first. That is a **partial order**, insufficient to assert a unique sequence.

If two advices have no defined precedence relation, the result may depend on the tool or be unspecified. Never write applications relying on accidental build order, component list order, or reflection order.

## 9. One AOP tool for contrasting precedence semantics

To illustrate that **ordering is tool-specified semantics**, we can look at **AspectJ** as **one concrete example** (not a universal rule for all AOP systems).

In this tool's advice semantics:

- Precedence relations between aspects can be declared using `declare precedence`.
- A higher-precedence advice wraps the execution of lower-precedence advices at the same join point according to the tool's rules.
- A high-precedence `before` can prevent lower-precedence advices if it throws an exception.
- `after returning` / `after throwing` / `after` normally act after lower-precedence parts complete under the corresponding exit condition.
- For advices **within the same aspect**, declaration order and advice kind follow specific rules; do not infer from “same aspect” that it is always textual top-to-bottom order.
- When two aspects have no defined precedence relation, their relative order may be **undefined** under the tool's own semantics.

Example of **AspectJ-specific syntax**, not plain Java 17 code and does not compile with standalone `javac`:

```java
declare precedence: SecurityAspect, AuditAspect, MetricsAspect;
```

The snippet above illustrates a precedence declaration, not a standalone program. When using another DSL, use that tool's corresponding ordering mechanism rather than copying the syntax above.

**Important:** never take one tool's rules and impose them onto every proxy engine, compiler-based weaver, or interception middleware.

Reference semantics for comparison:
- [Eclipse AspectJ — Advice and advice precedence](https://eclipse.dev/aspectj/doc/released/progguide/semantics-advice.html)
- [Eclipse AspectJ — Precedence declarations](https://eclipse.dev/aspectj/doc/released/progguide/semantics-declare.html)

## 10. Around advice is the boundary with the strongest influence

An around advice can enclose everything beneath it:

```text
around A:
    A.enter
    result = proceed()
    A.exit
    return result
```

`proceed` is the symbol meaning **continue down to the parts with appropriate precedence**, not by default calling the business body directly.

Special scenarios:

### 10.1. Not calling `proceed`

```text
A.around:
    if forbidden:
        return REJECTED
    else:
        return proceed()
```

This is pseudocode. If `A` does not call `proceed`, advices ordered **inside** it and the business logic may not run.

### 10.2. Calling `proceed` and transforming the result

```text
B.business returns 10
A.around proceed() returns 10
A.around returns 20
Caller sees 20
```

After returning **outside A** may see 20; after returning **inside A** may have seen 10. Never say all advices observe the same value.

### 10.3. Catching an exception and returning a fallback

```text
B/business throws TemporaryFailure
A.around catches -> return CACHED
Outside afterReturning -> sees CACHED
```

An outer advice can treat this branch as completing normally even though the original business failed.

### 10.4. Retrying `proceed`

If the model allows it, calling `proceed` multiple times can execute multiple inner advice layers and the original body multiple times. Each iteration can also trigger corresponding `before`/`after` hooks **inside**.

For non-idempotent transactions, retrying due to a metrics error after business succeeded can duplicate side effects. Identify which points are safe to retry.

## 11. Summary table of branch ordering in the A-outer / B-inner model

| Situation | Illustrative path | Notes |
| --- | --- | --- |
| Success | A.before → B.before → Business → B.afterReturning → A.afterReturning | Appropriate after/finally hooks also run per scope |
| Business throws | A.before → B.before → Business throws → B.afterThrowing → A.afterThrowing | After returning on that error branch does not run |
| A.before throws | A.before throws | B and business may not have started |
| B.before throws | A.before → B.before throws → A handles error | Whether B.after runs depends on B's setup boundary |
| B afterReturning throws | Business success → B afterReturning throws → A afterThrowing | Caller may see B's error |
| B afterThrowing throws new error | Business throws E → B throws F → A sees F | E may be masked |
| B.around returns fallback | Business throws → B returns fallback → A afterReturning | Outer sees normal return |
| A.around skips proceed | A short-circuit → caller | Inner advices and body may not run |
| Outer cleanup throws | B/Business ends → A finally throws G | Caller may see G instead of prior outcome |
| Dynamic guard mismatches one advice | That advice does not run | Do not assume all advices run solely from precedence |

The table assumes advices are ordered with A outer, B inner, and matching advice kinds. It does not replace verifying the order published by the real engine.

## 12. Standalone Java 17 example: simulating a multi-aspect chain

Plain Java does not include a built-in pointcut language and advice weaver. To observe **deterministic event ordering**, the following example uses **manual wrapper functions** acting as advice layers.

Design points:

- `A` is the outer layer; `B` is the inner layer.
- Each layer prints `before`, `afterReturning`, `afterThrowing`, and `afterFinally`.
- `B.before` can reject before entering B's `try/finally` region.
- Business can succeed or throw an error.
- `B.afterReturning` can itself throw an error, which propagates out to A's catch block.
- Each layer's catch wraps only **continuation**, so an `afterReturning` error of that layer is not mislabeled as an error from the continuation.

Create the file `AdviceOrderDemo.java`:

```java
public class AdviceOrderDemo {
    interface Operation {
        String call(String mode);
    }

    static Operation layer(String name, Operation next) {
        return mode -> {
            System.out.println(name + ":before");

            if ("block".equals(mode) && "B".equals(name)) {
                throw new SecurityException("denied");
            }

            try {
                String result;
                try {
                    result = next.call(mode);
                } catch (RuntimeException error) {
                    System.out.println(name + ":afterThrowing:"
                            + error.getClass().getSimpleName());
                    throw error;
                }

                System.out.println(name + ":afterReturning");

                if ("postfail".equals(mode) && "B".equals(name)) {
                    throw new IllegalArgumentException("after failed");
                }

                return result;
            } finally {
                System.out.println(name + ":afterFinally");
            }
        };
    }

    public static void main(String[] args) {
        Operation business = mode -> {
            System.out.println("business:" + mode);
            if ("fail".equals(mode)) {
                throw new IllegalStateException("business failed");
            }
            return "OK:" + mode;
        };

        Operation chain = layer("A", layer("B", business));

        for (String mode : new String[] {
                "ok", "fail", "block", "postfail"
        }) {
            System.out.println("case:" + mode);
            try {
                System.out.println("caller:result:" + chain.call(mode));
            } catch (RuntimeException error) {
                System.out.println("caller:error:"
                        + error.getClass().getSimpleName()
                        + ":" + error.getMessage());
            }
        }
    }
}
```

Compile/run with JDK 17+:

```bash
javac AdviceOrderDemo.java
java AdviceOrderDemo
```

**Exact stdout of the program:**

```text
case:ok
A:before
B:before
business:ok
B:afterReturning
B:afterFinally
A:afterReturning
A:afterFinally
caller:result:OK:ok
case:fail
A:before
B:before
business:fail
B:afterThrowing:IllegalStateException
B:afterFinally
A:afterThrowing:IllegalStateException
A:afterFinally
caller:error:IllegalStateException:business failed
case:block
A:before
B:before
A:afterThrowing:SecurityException
A:afterFinally
caller:error:SecurityException:denied
case:postfail
A:before
B:before
business:postfail
B:afterReturning
B:afterFinally
A:afterThrowing:IllegalArgumentException
A:afterFinally
caller:error:IllegalArgumentException:after failed
```

### 12.1. Why does case `ok` have this order?

`A` prints `before` and calls `B`. `B` prints `before` and calls business. Business returns normally, so `B` prints `afterReturning` and `afterFinally` before returning to `A`. Afterward, `A` prints `afterReturning` and `afterFinally`.

This is the **outer before first, inner after first** model when layers wrap in the proper order.

### 12.2. Why does case `fail` not print `afterReturning`?

Business throws `IllegalStateException`. `B` catches the exception exiting `next.call`, prints `afterThrowing`, and rethrows. B's `finally` prints before the error propagates up to `A`. Then `A` catches it, prints `afterThrowing`, runs `finally`, and lets the caller catch the original error.

### 12.3. Why does case `block` not print `B.afterFinally`?

`B` throws `SecurityException` **before entering B's try/finally block**. Therefore B's `finally` **has not been established**. `A` already entered its `try` block wrapping the call to B, so A's `catch`/`finally` still run.

This illustrates the rule: **you cannot say every advice's after/finally always runs if a prior advice blocked progress**. Check which advice was reached and its actual setup boundary.

### 12.4. Why does case `postfail` only have `A.afterThrowing`?

Inside B, the error-handling block wraps only `next.call(mode)`; it **does not wrap** `B.afterReturning` itself. So when `B.afterReturning` prints and throws `IllegalArgumentException`, B's `catch` does not mistakenly handle its own error. However, A's continuation **encloses all of B**, so A's `catch` receives that error and prints `afterThrowing`.

Key takeaway: **the error path at each layer reflects the outcome of what that layer observes**; do not assume all layers see errors from the same source.

### 12.5. What the program does not prove

- It **does not** parse pointcuts or create join point shadows.
- It **does not** prove AspectJ or any AOP compiler emits identical code.
- It **does not** prescribe ordering among advices within a real aspect when the tool has its own rules.
- It only illustrates **a nested order explicitly declared in Java**.

## 13. Distinguishing “registration”, “precedence”, and “execution” order

Three kinds of order are often confused:

### 13.1. Registration/instantiation order

An aspect or interceptor may be registered earlier or later. That is a matter of component creation, not an automatic guarantee of who wraps whom at runtime.

### 13.2. Effective precedence order

A tool may resolve precedence from annotations, configuration, DSL, inheritance hierarchy, declaration order, or other rules. Some pairs have a clear relation; others may be unspecified.

### 13.3. Actual runtime event order

At runtime, order also depends on return branches, exceptions, guards, whether around advices call `proceed`, and runtime data.

For example, `A` has higher precedence than `B`, yet in an error case:

```text
A.before
B.before
Business throws
B.afterThrowing
A.afterThrowing
```

Looking at the logs, `B` appears after business yet **before** `A` on the exit side. That **does not contradict** `A` being the higher-precedence outer layer.

## 14. Multiple advices inside the same aspect

One aspect can have **multiple advices matching the same join point**, even multiple `before`, `after`, or `around` advices.

Do not assume:

- They always run in method-name order.
- Source-file order automatically decides in every tool.
- Before/after groups share the exact same sorting rule.
- Advices declared in the same aspect run concurrently.
- One advice method bound to multiple pointcuts runs exactly once regardless of how matches are modeled.

In **AspectJ**, for example, there are specific rules when **two advices belong to the same aspect**: some cases involving `after` are treated differently from cases without `after`. Its specification also describes situations of undefined precedence between aspects.

With tools using reflection to discover advice methods, the order returned for reflection methods **should not be treated as a guarantee of declaration order** unless the tool documentation guarantees it.

**Recommendation:** if order within the same aspect affects correctness, combine order-dependent steps into **one explicit coordination unit**, or declare precedence through the official mechanism and test it.

## 15. Before and after advices may not be “symmetric”

A system may have:

- `Security.before` with **no** `Security.after`.
- `Audit.afterReturning` and `Audit.afterThrowing` with no `before`.
- `Metrics.around` with `finally` measuring duration.
- `Transaction.around` opening and closing a unit of work.
- `Recovery.around` catching a specific error and returning a fallback.

Therefore, not every `before` has an exact “paired” `after`.

Even when paired, the `after` advice may apply only on normal paths, only on error paths, or on both. Observed ordering must be tied to **advice type**, rather than inventing an oversimplified “reverse all before/after log lines” rule.

## 16. After returning, after throwing, after finally: exit path matrix

| Continuation outcome | After returning | After throwing | After/finally |
| --- | --- | --- | --- |
| Returns normal value | Can run if conditions match | No, for nonexistent error | Can run if advice/range was established |
| Throws matching exception type | No on that branch | Can run | Can run |
| Throws non-matching type filter | No on that branch | Advice with mismatched filter will not run | Can run |
| Inner around catches error, returns fallback | Normal return for outer layer | No at outer layer if no error escapes | Can run |
| Inner before throws before body | Depends on which advices were entered | Outer layer can observe error | Depends on actual finally scope |
| Inner after returning itself throws | Outer does not receive normal return | Outer may receive the advice error | Established layer finally can run |
| Inner cleanup itself throws | Earlier result may be masked | Outer may catch cleanup error | Outer finally blocks may still run |

**Note on “can/may”:** the table expresses logical conditions and model boundaries. Having the right event kind is insufficient if the pointcut does not match, a runtime guard fails, or the advice was not on the executed path.

## 17. Advice errors alter the order of remaining advices

Scenario:

```text
A.before
B.before
Business returns OK
B.afterReturning throws MetricFailure
A.afterThrowing receives MetricFailure
A.afterFinally
Caller receives MetricFailure
```

Consequences:

1. Business **succeeded**, yet caller receives an error.
2. `A.afterReturning` does not run in this model, even though business returned.
3. `A.afterThrowing` runs due to **an error raised by B**, not from business.
4. If the caller retries, business side effects may be duplicated.
5. If `A` translates errors further, the final exception may even differ from `MetricFailure`.

Therefore, when logging exceptions, include **phase/source** (business, before advice, after advice, cleanup) when evidence exists; do not label every exception escaping a continuation as “business failed”.

## 18. Preserving error causes across multiple layers: cause and suppressed

Three common options exist:

**Forwarding as-is:**

```java
throw original;
```

Preserves the original exception object. This is a **Java snippet**, assuming `original` is caught and the contract permits rethrowing it.

**Converting with cause:**

```java
throw new IllegalStateException("audit failure", original);
```

The caller receives a new error, yet `getCause()` lets them trace the earlier error.

**Preserving secondary error via suppressed:**

```java
primary.addSuppressed(secondary);
throw primary;
```

This is a Java snippet assuming both are distinct `Throwable` instances and the throw type is valid. `addSuppressed` does not rethrow on its own; a subsequent `throw` is required.

### 18.1. When two layers both throw errors

Suppose business throws `E1`, advice B throws `E2`, and advice A throws `E3`. If each layer replaces the previous error with a new one **without a cause**, the caller may see only `E3`.

That leads to misdiagnosis: the most important error `E1` can vanish.

An error-model policy should distinguish:

- Primary business error.
- Observation/cleanup work error.
- Interception mechanism error.
- Error translated for public API publication.
- Diagnostic details safe to record without leaking secrets.

### 18.2. Not every auxiliary error can be ignored

Optional metrics differ from mandatory auditing and access control. If business fails and auditing also fails to save, a composite error state or dedicated recovery mechanism may be needed.

Never arbitrarily swallow `Throwable` or turn every error into a successful result.

## 19. Transactions and advice order

An application may have multiple concerns applying to the same operation:

```text
Authorization
   -> Transaction
       -> Audit
           -> Business
```

On the success path, an example desired effective order is:

```text
authorize
open transaction
record audit intent
business
record audit outcome
commit/finish transaction
return caller
```

However, another design might intentionally record audit **after commit**. The two designs carry different meanings regarding durability and consistency.

Decide:

- Does audit belong to the same transaction or a separate data store?
- When business throws, under which policy does the transaction roll back?
- Does the audit advice see the original error before or after error translation?
- When commit fails **after business returns**, which error does the caller see?
- Does logging `afterReturning` sit before or after an outer wrapper's commit?
- Is there a requirement to avoid repeated side effects when the caller retries?

There is no guarantee that “whenever an advice throws `RuntimeException`, all side effects roll back”. An email, HTTP request, or non-transactional external system may already have processed the request.

## 20. Security and precedence relations

Permission checking is typically behavior that **needs to occur before** untrusted operations, yet its exact position still depends on policy goals.

Example:

```text
Security.before
Tracing.before
Business
Tracing.after
Security.after
```

In this model, if Security rejects, Tracing may **have no event for that rejection** because it was never entered. If security auditing must record **every attempt including rejections**, a layer outside Security may be needed:

```text
SecurityAudit(
    Security(
        Business
    )
)
```

Then SecurityAudit can record the rejection on the error path, provided the audit wrapper already entered and handles the exception properly.

This shows “the most important aspect must have the highest priority” **is not enough to decide every ordering**: start from **observation requirements**, data flow, and trust boundaries.

### 20.1. Do not rely solely on an easily bypassed proxy to protect invariants

If AOP operates via a proxy, direct calls to the target can bypass the advice chain. A mandatory security policy must be enforced at an appropriate boundary and tested for bypass paths, not only ordering once inside the chain.

## 21. Retry and layer ordering

Suppose:

```text
RetryAround(
    MetricsAround(
        BusinessOperation
    )
)
```

If Metrics throws an error **after business succeeded**, RetryAround can catch that error and re-run `proceed`, causing business to execute another time.

Reversing the order to:

```text
MetricsAround(
    RetryAround(
        BusinessOperation
    )
)
```

can alter the metric scope, log counts, and error types observed by retry. For instance, outer Metrics measures total duration across all attempts, while inner Metrics can measure each attempt individually, depending on how code is implemented.

Design questions:

- Which error types is retry allowed to handle?
- Are errors after commit/side effects allowed to be retried?
- Does retry re-run the entire advice chain or only the business part?
- Do metrics count logical requests or attempts?
- Is a transaction opened per attempt or wrapping the whole operation?
- Is there an idempotency key or way to verify already-completed state?

**Aspect order is part of business design**, not merely cosmetic configuration.

## 22. Specific considerations for asynchronous operations

In Java, a method can return `CompletableFuture<Result>`:

```text
Caller
 -> Before advice
 -> Method returns Future
 -> After method-return advice
 -> Task completes later (success/failure)
```

An `after returning` at **method execution** may run when the Future **is returned**, not when the work inside the Future finishes.

If the task later throws an error, it may be represented as **exceptional completion** on the corresponding stage. An `after throwing` around the Future-creating call does not automatically see that error.

To observe completion:

- Attach handlers at the right stage and understand that handlers create new stages.
- Context/correlation IDs must propagate across tasks/threads.
- Observation callbacks can themselves throw errors, creating another error branch.
- Do not record “operation succeeded” simply because the method returned a Future normally.
- Completion order between two independent tasks is not automatically guaranteed by advice precedence at method entry.

With multiple async aspects, distinguish **callback registration order** from **actual callback execution order** determined by the completion API and thread scheduler.

## 23. Advice ordering across different join points

Precedence of advices **at the same join point** does not imply a total order across **every event in the program**.

For example, a `checkout` method calls `reserve` and then `charge`. Advices of the same kind on `reserve` and `charge` can interleave following the call stack, rather than every `before` in the entire program running before every `after`.

```text
checkout before
  reserve before
  reserve business
  reserve after
  charge before
  charge business
  charge after
checkout after
```

If recursion or async is present, logs across multiple join points interleave even more readily.

Preserve **join-point identity** and **invocation ID** when analyzing order; do not draw conclusions from a context-free log stream.

## 24. Testing order: do not just check that logs exist

Proper tests should collect events into a deterministic ordered list for **one synchronous invocation**.

Recommended matrix:

| Case | Test expectation |
| --- | --- |
| Success | Outer before → inner before → business → inner after → outer after |
| Business throws | No after returning on the failure branch; matching after throwing runs |
| Outer before denies | Inner/business have not run |
| Inner before denies | Outer can receive error; do not assume inner finally was established |
| Inner after returning errors | Outer sees advice error, not misattributed to business |
| Inner after throwing errors | Outer sees new exception / proper cause |
| Inner around returns fallback | Outer sees normal result |
| Outer around skips proceed | Inner/business do not run |
| Cleanup fails after business failure | Cause/suppressed/primary per policy |
| Two aspects with unclear precedence | Test catches forbidden reliance on accidental order |
| Outer retry | Business and advice counts match; no unintended repeated side effects |
| Transaction + audit | Correct observation before/after commit, rollback, and exceptions |
| Async | Do not confuse returning a Future with task completion |
| Concurrent | Events grouped per invocation, no request mixing |

### 24.1. Event collector in tests

Collect events such as:

```text
A.before
B.before
business
B.afterReturning
B.afterFinally
A.afterReturning
A.afterFinally
```

and compare against an expected list. Avoid relying on wall-clock timestamps to prove order when events can share the same time resolution.

### 24.2. Testing a non-advised method

Alongside positive cases, include negative cases: points not matching the pointcut are not advised, even if the aspect has high precedence. Precedence **only matters when advices actually apply together**.

### 24.3. Testing exception identity paths

If policy is forwarding the original exception, compare identity `caught == original` where appropriate. If policy wraps, check `getCause()`. If cleanup attaches suppressed errors, check `getSuppressed()`.

## 25. How to find the actual order when runtime differs from expectations?

Diagnostic procedure:

1. **Identify the join point**: call, execution, or whichever kind the tool supports?
2. **List aspects that actually match**: do not guess from class names.
3. **Check dynamic pointcuts/guards**: missing advice may be due to non-match.
4. **Determine effective precedence**: across aspects, within one aspect, undefined cases.
5. **Draw outer/inner layers**: who calls `proceed` into whom?
6. **Mark all throw/return paths**: before failure, business failure, after failure, cleanup failure.
7. **Look for short-circuiting advices**: is any around advice not calling next?
8. **Identify after types**: returning, throwing, or finally; do binding types match?
9. **Distinguish exception source**: from body, inner advice, or current advice.
10. **Check proxy/weaving reachability**: does the call truly pass through the interception layer?
11. **Check async/concurrency**: are logs from multiple invocations interleaved?
12. **Reproduce with a small event collector** and verify the actual sequence.

Until the root cause is clear, do not tweak priority config just to “make logs look prettier”. It can alter transaction boundaries, access control, and exception handling.

## 26. Common misconceptions

**“A high-priority aspect always runs all its advices before a low-priority aspect.”** No. With nesting, `after` can run in the reverse direction of `before`.

**“After business finishes, all after advices run.”** No. After returning/throwing depend on exit paths; pointcuts and scopes also decide.

**“After throwing definitely sees errors from business.”** No. The error may be thrown by an inner advice.

**“Business returning success means outer after returning definitely runs.”** No if an inner advice throws after business returns.

**“If before throws, every finally of every aspect still runs.”** No. Only boundaries already established with suitable semantics can run cleanup.

**“Flipping priority only changes log order.”** No. It can alter retries, transactions, security, and final error types.

**“Declaration order is always runtime order.”** Never assume this; check tool rules and advice kinds.

**“Within one aspect, advice order is definitely stable.”** Do not assume; some tools have special rules or undefined cases.

**“After finally always preserves the original exception.”** No. Failing cleanup can mask the original cause.

**“An after-returning on a Future means the task succeeded.”** No. That may only be method return, not completion.

**“All advices matching the same pointcut always run.”** No if outer around short-circuits, before blocks, guards mismatch, or calls bypass the proxy.

**“Measuring order via global log timestamps is enough.”** No in concurrent/async code; use invocation IDs and per-call tests.

## 27. Practice exercises

### Exercise 1 — Success with two layers

`A(B(Business))`, both A and B have before/after returning/after finally; body returns normally. Write the order.

**Hint:** A.before → B.before → Business → B.afterReturning → B.afterFinally → A.afterReturning → A.afterFinally.

### Exercise 2 — Error from business

Body throws `DomainFailure` and there is no fallback. Which after advices run?

**Hint:** after throwing of layers already entered with matching type filters, plus appropriate finally blocks; after returning on that branch does not run.

### Exercise 3 — Inner before rejects

A already entered its try block, yet B.before throws before B establishes finally. Who sees the error, and is B.finally guaranteed to run?

**Hint:** A can catch and run finally; B.finally for a region never entered does not run in the stated structure.

### Exercise 4 — B's after returning throws

Body returns `OK`, B.afterReturning throws `MetricFailure`. Which advice can A run?

**Hint:** A can observe the thrown branch from B; do not assume A.afterReturning runs merely because body succeeded.

### Exercise 5 — B catches and converts error to fallback

Business throws `ReadFailure`, B.around returns `CACHED`. What does A see?

**Hint:** A's continuation returns normally; A.afterReturning can receive `CACHED`.

### Exercise 6 — Tracing around security

If audit must record requests rejected by Security as well, should audit be placed outside or inside the Security layer?

**Hint:** an audit layer outside security can observe attempts/rejections, provided it actually started and was not bypassed by another mechanism.

### Exercise 7 — Cleanup error

Business throws `E1` and finally throws `E2`. What does the caller receive in manual Java finally if `E1` is not preserved?

**Hint:** cleanup error `E2` can replace `E1`. A cause/suppressed policy is needed when preserving both.

### Exercise 8 — Retry and metrics

`RetryOutside(MetricsInside(Business))`, business already created an order, yet metrics throws an error. Risk?

**Hint:** retry wrapping metrics can invoke business again, duplicating orders. Error classification and idempotency are needed.

### Exercise 9 — Undefined order

Two aspects lack tool-guaranteed precedence, yet the application requires Audit always to wrap Security. What should you do?

**Hint:** declare an explicit ordering relationship or redesign into clear orchestration and test it; do not rely on accidental order.

## 28. Checklist when coordinating multiple aspects

- [ ] Listed exact matching join points and advices.
- [ ] Distinguished before, after returning, after throwing, after/finally, and around.
- [ ] Defined precedence between dependent aspects.
- [ ] Checked tool ordering rules **within the same aspect**.
- [ ] Avoided relying on orderings not guaranteed by the tool.
- [ ] Diagrammed who is outer, who is inner, and who calls `proceed`.
- [ ] Tested both return and throw paths.
- [ ] Tested before advice blocking before body runs.
- [ ] Tested after advice throwing after business succeeds.
- [ ] Tested exception filtering for after throwing.
- [ ] Preserved cause/suppressed per policy when multiple layers fail.
- [ ] Established clear policies for audit, authorization, and transactions.
- [ ] Restricted retry to valid errors with idempotency control.
- [ ] Distinguished method return from async task completion.
- [ ] Included invocation IDs in traces to separate multi-threaded logs.
- [ ] Added negative cases for non-matching points or proxy bypass paths.
- [ ] Added mechanisms verifying per-invocation event sequences.
- [ ] Prevented logging/metrics logic from unintentionally losing primary errors.
- [ ] Measured multi-layer interception overhead where needed.
- [ ] Documented orderings that affect correctness, not only performance.

## 29. Summary

**Ordering relationships among before, after, and error advices must be understood as a nested execution chain, not merely a numbered list of functions.** With A wrapping B, entry typically goes A → B → business, while exit typically goes business → B → A. However, **return**, **throw**, **fallback**, **short-circuit**, and **errors thrown by advice itself** branches can change which advices actually execute.

A reliable AOP design defines **formal precedence**, **proceed boundaries**, **after-advice types**, **exception sources**, **side effects**, and **actual execution paths**. Testing should verify both event order and the result/exception observed by the caller, especially when coordinating security, transactions, retry, metrics, and auditing.
