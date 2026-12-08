# Precedence Declarations, Abstract Aspects, and Aspect Instantiation Models in AspectJ

## 1. Why Must These Three Concepts Be Learned Together?

In Aspect-Oriented Programming (**AOP**), a program can apply multiple **aspects** to the same **join point**. For example, a single operation might simultaneously need authorization checks, logging, timing measurement, and transaction management. Three architectural questions then arise:

1. **Which aspect runs first, and which runs after?** This is the issue of **advice precedence**, controllable via precedence declarations.
2. **How do we reuse a shared mechanism while letting each module define its own pointcuts?** This is the role of **abstract aspects**, aspect inheritance, and abstract pointcuts.
3. **How many aspect objects exist, what are they bound to, and how long do they hold state?** This is the issue of the **aspect instantiation model**.

These three questions are tightly coupled: ordering decides observation/control scope, inheritance decides how policies are shared, and the instantiation model decides who owns advice state. Designed poorly, the same program can emit duplicate logs, bypass authorization checks, store caller data in a singleton, or treat an asynchronous task as finished the moment the method returns.

This lesson illustrates with **standalone AspectJ syntax** alongside broader AOP principles. AspectJ is a weaving language and tool with its own syntax; snippets using keywords like `aspect`, `pointcut`, `before`, `around`, `declare`, and per-clauses must be compiled with **`ajc`** and cannot be compiled directly with plain `javac`.

## 2. Quick Review: Join Point, Pointcut, Advice, Aspect

- **Join point:** a location where program execution can be intercepted, such as a method call, method execution, or constructor execution; join point kinds depend on the AOP mechanism.
- **Pointcut:** an expression selecting join points, e.g., selecting execution of a business method.
- **Advice:** behavior executed before, after, on error, or replacing/wrapping a join point. In around advice, `proceed()` continues to lower-precedence advice or the original computation.
- **Aspect:** a unit encapsulating pointcuts, advice, fields, and methods related to a concern.
- **Weaving:** the process of linking aspect logic into the program. Compilation or class-loading configuration determines which join points are actually affected.
- **Concrete aspect:** an aspect that the AspectJ system can instantiate and execute advice for.
- **Abstract aspect:** an aspect serving as an inheritance base; it can contain abstract pointcuts and shared advice, yet does not directly create a standalone business instance the way a concrete aspect does.
- **Per-clause:** a declaration clause binding aspect instances to singleton, object, dynamic control flow, or type.

A call with multiple advice is not implicitly a sequential list of callbacks. Advice can wrap each other like nested layers; as an inner layer finishes, statements after `proceed()` or `after` advice execute while unwinding outward.

## 3. What Is a Precedence Declaration?

**Precedence** defines the priority hierarchy among advice applying together at **a single join point**. In AspectJ, the general syntax is:

~~~aspectj
declare precedence: FirstAspect, SecondAspect, ThirdAspect;
~~~

The list is ordered **from highest precedence to lowest precedence**. If advice from `FirstAspect` and `SecondAspect` both match a join point, advice in `FirstAspect` has higher precedence.

Declarations can be placed in a dedicated aspect coordinating order:

~~~aspectj
public aspect AdviceOrdering {
    declare precedence: AuthenticationAspect,
                        AuthorizationAspect,
                        TransactionAspect,
                        ObservationAspect;
}
~~~

This is an **illustrative syntax snippet**; the listed aspects are not defined here, so it is not a standalone program. In real designs, ordering must be based on each concern's contract—do not assume this list fits every system.

Key points to remember:

- Precedence matters only when multiple advice **match the same join point**. It does not force unrelated join points to execute in a global sequence.
- Declared order can affect whether one advice observes results, exceptions, or side effects produced by another advice.
- Without a precedence relationship or inheritance relationship defining order between two distinct aspects, **do not rely on an arbitrary order**.
- A declaration does not replace selecting the right pointcut; an unmatching aspect still will not run.
- When ordering requirements conflict, the compiler may report precedence/circularity errors. Do not try to work around them by guessing the order of the current build.

## 4. `before`, `after`, and `around` Under Precedence

Suppose Aspect A has higher precedence than Aspect B, both wrapping one method:

~~~text
A around B around method:
A: before proceed
    B: before proceed
        METHOD runs
    B: after proceed
A: after proceed
~~~

With two around advice each calling `proceed()` once, A is the **outer** ring and B is the **inner** ring. Thus:

- A's pre-`proceed()` part runs before B's.
- B's post-`proceed()` part runs before A's post-`proceed()` part.
- If A does not call `proceed()`, B and the original method may not run.
- If B throws an exception, A can observe the exception if control flows back through A.
- For `before` advice, higher-precedence advice generally runs before lower-precedence `before` advice at the same join point.
- For `after` advice, logic typically runs as control unwinds, so **do not naively assume "higher precedence prints first for every advice kind."**

Consider an example:

~~~aspectj
aspect Outer {
    void around(): execution(void Work.run()) {
        System.out.println("OUTER enter");
        proceed();
        System.out.println("OUTER leave");
    }
}

aspect Inner {
    void around(): execution(void Work.run()) {
        System.out.println("INNER enter");
        proceed();
        System.out.println("INNER leave");
    }
}

aspect Ordering {
    declare precedence: Outer, Inner;
}
~~~

If class `Work` has method `run()` printing `WORK` and one invocation executes, the order is `OUTER enter`, `INNER enter`, `WORK`, `INNER leave`, `OUTER leave`. The snippet illustrates **aspects**, without providing class `Work`, so it is not a standalone project; a complete runnable project appears in the example section below.

**For wrapping advice that may throw**, use `try/finally` if exit/cleanup logic must run even when `proceed()` throws an exception. Placing `System.out.println` right after `proceed()` will not guarantee it runs on the error path.

## 5. `declare precedence` Syntax and Type Patterns

AspectJ permits a list of **type patterns**, not only individual aspect names:

~~~aspectj
aspect PolicyOrder {
    declare precedence: *..*Security*, *..*Audit*, *;
}
~~~

In this syntax context:

- The first pattern selects aspects whose names contain `Security` per type pattern rules.
- The next pattern selects the `Audit` group.
- The trailing `*` represents types not matched by preceding patterns in the list, providing a rule for the rest.
- Within a `declare precedence` list, this catch-all wildcard may appear at most once.
- A `+` after a type name expresses a type pattern covering that type and its subtypes, useful when declaring order for **concrete subaspects** extending an abstract aspect.

Example:

~~~aspectj
aspect FamilyOrdering {
    declare precedence: SecurityPolicy+, AuditTemplate+, *;
}
~~~

This is an illustrative snippet for type patterns; compiling requires the corresponding types. With an abstract parent and concrete children, a declaration pointing only to the **abstract parent aspect** without including concrete children may not produce the intended effect. Read type patterns carefully and verify which concrete aspects are matched.

Do not use overly broad patterns just for configuration convenience. A declaration affecting aspects across many modules can unexpectedly alter the scope of transactions, auditing, and retries.

## 6. Ordering When Not Explicitly Declared

Basic AspectJ rules:

1. **Between two distinct aspects:** if `declare precedence` exists, the declared order applies.
2. **Inheritance relationship:** a concrete subaspect has higher precedence than its superaspect per inheritance rules, unless ordered differently by an appropriate declaration.
3. **Two independent aspects without precedence:** the relative order of their advice is not reliably defined to build business logic upon.
4. **Multiple advice within the same aspect:** internal ordering rules differ from cross-aspect ordering; for `after` advice, conditional ordering depends on declaration position.
5. **Overlapping rules:** avoid circular or contradictory relationships that cause compilation errors.

A system relying on "in this test run LoggingAspect always saw the exception before TransactionAspect" without a corresponding ordering contract is hard to maintain.

## 7. Choosing Precedence by Business Meaning

Consider three concerns:

- **Authorization:** can deny before side effects occur.
- **Transaction:** manages boundaries, commit/rollback.
- **Observability:** needs to measure an operation even when denied.

Two possible orderings:

~~~text
Observation -> Authorization -> Transaction -> Business
~~~

If `Observation` sits outside `Authorization`, it can record `DENY` outcomes and total operation duration. If you only want to measure authorized business work, the observation point can sit inside `Authorization`; then denials may not be recorded by that same timer.

There is no single best order for every application. Write an explicit expectation table:

| Scenario | Ordering to Consider | Question to Answer |
| --- | --- | --- |
| Caller lacks permission | Authorization vs. transaction | Are side effects/transactions initiated? |
| Attempt fails then retries | Retry vs. timer | Does the timer measure the whole operation or each attempt? |
| Method throws error | Audit/log vs. transaction | Does logging record errors before or after rollback? |
| Task returns `CompletionStage` | Advice vs. completion | Is method return or task completion the end marker? |
| Operation ends denied | Observability vs. authorization | Are denials included in counted operations? |

Advice ordering is part of the **observation and control contract**. Never change a precedence line without re-testing behavior.

## 8. Abstract Aspects: Shared Templates and Customizable Pointcuts

When multiple modules need the same logging or auditing mechanism yet have **different join point sets**, an abstract aspect lets you define a template:

~~~aspectj
public abstract aspect OperationTemplate {
    protected abstract pointcut selectedOperation();

    before(): selectedOperation() {
        System.out.println("COMMON before");
    }
}
~~~

Here:

- An **abstract aspect** can contain **abstract pointcuts** without an expression body.
- Advice before the join point uses the abstract pointcut, so the logging policy can be written once.
- A concrete subaspect must implement the pointcut to decide which join points apply.
- An abstract aspect is not used directly as a standalone concrete aspect firing advice by itself.
- Name pointcuts by **meaning** such as `businessOperation`, `protectedOperation`, or `dependencyCall`; avoid vague helper names.

A concrete aspect:

~~~aspectj
public aspect OrderTemplate extends OperationTemplate {
    protected pointcut selectedOperation():
        execution(void OrderService.submit());
}
~~~

The snippets above are **parts of a project having class `OrderService`**, completed in the runnable example. The idea is that the concrete aspect chooses an operation while the parent owns the shared behavior.

## 9. AspectJ Inheritance Constraints to Remember

Aspect inheritance resembles the object-oriented model with specific rules:

- An **aspect can extend an appropriate class** or **implement interfaces**; doing so does not turn the aspect into an object instantiated via `new`.
- An **aspect can extend only an abstract aspect**; do not define a concrete aspect extending another concrete aspect.
- **Regular classes cannot extend an aspect.**
- **Abstract pointcuts can be declared only in abstract aspects**; concrete children can define those pointcuts.
- Pointcuts follow membership and inheritance rules; you cannot overload two pointcuts simply by changing parameter lists under the same name like regular Java methods.
- Concrete subaspects inherit fields, methods, pointcuts, and advice from the abstract parent.
- The instantiation mechanism of a concrete aspect **inherits from the parent aspect** when a parent exists. Check the relationship between the parent's per-clause and the child rather than treating each child as an independent lifecycle configuration.
- Advice applies per the concrete aspect actually instantiated; therefore precedence declarations must account for **concrete aspects**, not merely abstract template names.

Do not instantiate aspects with **`new SomeAspect()`**. For models supporting instance access, AspectJ provides corresponding **`aspectOf(...)`** and **`hasAspect(...)`** forms; usage depends on the per-clause kind.

## 10. Complete Example: Precedence + Abstract Aspect + Nested Advice

This is a small AspectJ project with one Java class and four `.aj` files. The goal is to show clearly:

1. An abstract aspect defines shared advice.
2. A concrete aspect selects a real method.
3. A trace aspect intercepts the same join point.
4. `declare precedence` places Trace on the outer ring.
5. Business code does not need to know the two aspects exist.

**File `Demo.java`**

~~~java
public class Demo {
    public static void main(String[] args) {
        new OrderService().submit();
    }
}

class OrderService {
    void submit() {
        System.out.println("BUSINESS submit");
    }
}
~~~

**File `OperationTemplate.aj`**

~~~aspectj
public abstract aspect OperationTemplate {
    protected abstract pointcut operation();

    before(): operation() {
        System.out.println("AUDIT before");
    }
}
~~~

**File `OrderAudit.aj`**

~~~aspectj
public aspect OrderAudit extends OperationTemplate {
    protected pointcut operation():
        execution(void OrderService.submit());
}
~~~

**File `TraceAspect.aj`**

~~~aspectj
public aspect TraceAspect {
    void around(): execution(void OrderService.submit()) {
        System.out.println("TRACE enter");
        try {
            proceed();
        } finally {
            System.out.println("TRACE leave");
        }
    }
}
~~~

**File `Ordering.aj`**

~~~aspectj
public aspect Ordering {
    declare precedence: TraceAspect, OrderAudit;
}
~~~

### Compile and Run

Requires JDK 17, an AspectJ/`ajc` version supporting Java 17, `ajc` in `PATH`, and a compatible **`aspectjrt.jar`** runtime library. Set environment variable `ASPECTJRT` to the actual `aspectjrt.jar` file on your machine; do not guess that path.

General compile command:

~~~bash
ajc -17 -classpath "$ASPECTJRT" -d out Demo.java OperationTemplate.aj OrderAudit.aj TraceAspect.aj Ordering.aj
~~~

The line above uses Unix-style shell variable interpolation. For PowerShell, use the equivalent commands:

~~~powershell
ajc -17 -classpath "$env:ASPECTJRT" -d out Demo.java OperationTemplate.aj OrderAudit.aj TraceAspect.aj Ordering.aj
java -cp "out;$env:ASPECTJRT" Demo
~~~

With bash or a shell using a colon as classpath separator:

~~~bash
java -cp "out:$ASPECTJRT" Demo
~~~

Do not run `javac` on `.aj` files because they contain AspectJ syntax. `ajc` must receive **both the Java code and the aspect files** to compile and weave the selected join points.

**Stdout of this run**:

~~~text
TRACE enter
AUDIT before
BUSINESS submit
TRACE leave
~~~

### Exact Ordering Explanation

- Execution of `OrderService.submit` matches both `OrderAudit`'s `operation` pointcut and `TraceAspect`'s around advice.
- `TraceAspect` has higher precedence than `OrderAudit`, so `TraceAspect`'s around advice starts first.
- `TraceAspect`'s `proceed()` call lets lower-precedence advice continue; the `before` advice inherited from `OperationTemplate` through `OrderAudit` runs and prints `AUDIT before`.
- The original method runs and prints `BUSINESS submit`.
- Control returns to the around advice; `finally` prints `TRACE leave` even if the original method throws an exception.
- `OperationTemplate` is an abstract template; **there is no second `AUDIT` execution** from the parent existing as a separate concrete aspect.
- `Ordering` contains no advice yet still matters: it declares ordering at the join point.

Changing `declare precedence` to `OrderAudit, TraceAspect` results in **`AUDIT before` running before `TRACE enter`**. If policy requires auditing every attempt before allowing trace/body execution, that position is meaningful. With other `after`/`around` advice, examine the unwinding path as well, not just the first log line.

**Demo limitations:** does not simulate external dependencies, transactions, or multiple threads. Line count is fixed because only one method and two advice match, with no exceptions. When scaling up, prevent pointcuts from matching methods inside aspects themselves, which causes double measurement or recursion.

## 11. Aspect Instances: A Big Difference from Ordinary Objects

An **aspect instance** is the object holding fields and executing advice. AspectJ has its own instantiation rules; programmers do not call `new` as with ordinary services.

The most important design point is:

> State in an aspect is scoped **with its instantiation model**, not automatically scoped to a request, thread, or transaction as we might wish.

For example, a counter in a singleton aspect is shared across calls and threads within the corresponding classloader scope. A counter in a `pertarget` aspect can bind to each target object. A counter in a `percflow` aspect can bind to a single dynamic control flow.

Choosing the wrong scope causes two opposite bug classes:

- **Too broad:** user/request data gets accidentally shared, causing race conditions and state leaks.
- **Too narrow or wrong lifecycle:** needed shared data is lost, too many objects are allocated, metrics become fragmented, or context vanishes when a task switches threads.

## 12. Map of Aspect Instantiation Models and State Scope

**Precedence answers which advice wraps which; instantiation answers which instance owns state.** These are two separate decisions. After deciding ordering and designing an abstract template, pick instance scope based on who owns the data:

| AspectJ Model | Instance Belongs To | Risk to Remember |
| --- | --- | --- |
| `issingleton()` (default) | One aspect instance per loaded aspect definition | Mutable fields can be accessed concurrently by multiple threads |
| `perthis(P)` | Each object acting as `this` at join point triggering `P` | `this` at a method call is not necessarily the receiver |
| `pertarget(P)` | Each object acting as `target` at join point triggering `P` | One target may serve very many requests |
| `percflow(P)` | Each entry into dynamic control flow from `P` | Does not propagate context automatically to other executors/threads |
| `percflowbelow(P)` | Portion of flow below the join point triggering `P` | Does not apply to the opening point itself per `below` semantics |
| `pertypewithin(TypePattern)` | One instance per matching type | Not per object or per request |

These per-clauses are **AspectJ syntax and models**, not default capabilities of every AOP system. `pertypewithin` takes a type pattern, whereas `perthis`/`pertarget`/`percflow` take a pointcut expression. The instance-creation condition can differ from the pointcut of advice running later.

## 13. Singleton: Holding Shared State When Truly Needed

For stateless singleton aspects, advice is usually simple and predictable. However, fields like `currentUser`, `lastRequest`, or `startTime` on a singleton will be shared across invocations, risking races and context leaks. Singleton here **does not mean** a single object across multiple class loaders or processes.

If per-invocation state is needed, use advice-local data or a context with an explicit lifecycle; do not switch to `perthis` merely expecting per-request isolation.

## 14. `perthis` and `pertarget`: Distinguishing the Owning Object

At a **call join point**, `this` usually belongs to the caller side and `target` is the receiver; at an instance method's **execution join point**, both roles usually refer to the same object running the method. Therefore, per-object scope also depends on **which join point kind `P` selects**.

Brief example of the called target:

~~~java
// Illustrative type definition only; a complete runnable program
// for per-object lifecycles is presented in the dedicated lesson.
class Account {
    void charge() {}
}
~~~

~~~aspectj
// Standalone conceptual snippet: selects one Account target per instance.
aspect PerAccountObserver
        pertarget(execution(void Account.charge())) {
    private int hits = 0;
    before(): execution(void Account.charge()) { hits++; }
}
~~~

Two calls on the **same Account** use the same `pertarget` instance once the pointcut activates; another `Account` object gets a different instance. `hits++` does not automatically become thread-safe if multiple threads use the same `Account`. The snippet illustrates the relationship between `P`, `target`, and state, not a plain Java program runnable via `javac`.

## 15. `percflow` and `percflowbelow`: State Per Dynamic Call Stack

`percflow(P)` binds an aspect instance to **each start of a dynamic flow** from a point matching `P`. With `percflowbelow(P)`, scope targets the part below the flow-opening point. Recursion or nested flows can create multiple scopes; test before using it to count attempts or hold task state.

A `submit()` returning a `Future` **does not guarantee** that a worker running on another thread stays inside the caller's flow. Context must be propagated across task boundaries if policy requires it, rather than assuming `percflow` is a context propagation API.

## 16. `pertypewithin`: Per-Type Scope

A pattern `pertypewithin(com.example.domain..*)` binds an aspect instance **per matching type**, not per object. It is useful for per-class statistics/metadata, yet unsuitable for storing `currentUser` or counting per-instance hits. Consider class loaders and which types actually lie inside the weaving region before interpreting instance counts.

## 17. Accessors and When Instances Are Bound

Forms of `aspectOf()`/`hasAspect()` depend on the per-clause: singleton or flow models typically use zero-arg accessors; per-object models take an object; per-type takes a `Class`. Do not assume calling `aspectOf` creates an aspect instance. For per-object, an instance may not yet be bound if no triggering join point has executed; for flow, calling the accessor out of scope may have no active instance.

Verify the exact API against the **AspectJ version** in use; do not use external instance access as a substitute for a clear lifecycle contract.

## 18. Choosing a Model by State Ownership, Not by Name

Answer in order: **(1)** is state actually needed? **(2)** Does state belong to caller, target, type, or a synchronous flow? **(3)** Are there other threads, recursion, or retries? **(4)** When does reset/cleanup happen and how does instance count grow? **(5)** Where does advice run relative to the per-clause activation point?

For example, a stateless observation policy usually uses singleton; a per-target counter can use `pertarget`; a diagnostic scope living only on a synchronous call stack can use `percflow`. A logical request spanning queues/thread pools should use task context with explicit propagation/lifetime, rather than treating an AspectJ per-clause as automatic per-request state.

**Chapter boundary:** the table above suffices to show why precedence and abstract aspects combine with multiple instance models; deep lifecycle verification requires tests with two objects, nested flows, errors, and concurrent calls, rather than guessing from model names.

## 19. Abstract Aspects and Per-Clause Inheritance

An abstract aspect can specify both a policy template and an instantiation model; concrete children inherit instantiation rules via aspect inheritance.

Illustration:

~~~aspectj
abstract aspect PerTargetTemplate
        pertarget(execution(void Account.charge())) {
    protected int visits = 0;

    protected abstract pointcut observedOperation();

    before(): observedOperation() {
        visits++;
    }
}

aspect AccountMonitor extends PerTargetTemplate {
    protected pointcut observedOperation():
        execution(void Account.charge());
}
~~~

This is a separate snippet illustrating inheritance and per-clauses, without requiring integration with the earlier `PerTargetCounter` example. The parent establishes the `pertarget` model and mechanism; the child defines the join point using the advice.

Things to verify:

- Do not extend a concrete aspect to "inherit" advice: the parent aspect must be abstract.
- Instantiation model is defined/inherited through the aspect relationship; do not assume a child can freely choose a conflicting model without checking language rules.
- If multiple concrete children share the same pointcut, they can create multiple independent advice applications despite sharing a template. Code reuse **does not automatically deduplicate instrumentation**.
- When declaring precedence across aspect families, account for concrete children and type patterns.
- The `visits` field belongs to the **concrete child's** instance, scoped by `pertarget`; do not treat it as a global counter of the abstract template.

## 20. Composition: Three Independent Yet Interacting Axes

Remember the three axes:

~~~text
Axis 1: WHERE  = pointcut / selected join points
Axis 2: ORDER  = advice precedence / nesting
Axis 3: SCOPE  = aspect instantiation / state ownership
~~~

An aspect with the right pointcut but wrong precedence can record the wrong outcome. An aspect with the right precedence but wrong scope can leak state. An aspect with the right scope and order but an overly broad pointcut can cause overhead or intercept unintended helpers.

For example, a singleton metric aspect can be thread-safe and run right at an operation boundary. If its pointcut overlaps another metric aspect, counters still get double-counted. Switching to `pertarget` does not fix duplicate semantics; a single signal owner must be established.

Conversely, `pertarget` isolates state per object yet does not isolate per request if one object is reused across thousands of requests. Putting `currentUser` in a `pertarget` field of a singleton service can still leak identity.

## 21. Priority and Error Semantics

A `before` advice can throw an exception to block lower-precedence advice and target execution. An `around` advice can skip calling `proceed()`. This makes sense for designed authorization denials or circuit breakers, provided the contract is documented clearly:

- Which aspects are allowed to block?
- Should audit/logging record denied attempts or only actually executed operations?
- Does a transaction begin before authorization can reject?
- Do timeouts/retries occur outside or inside transactions?
- If higher-precedence advice throws, does lower-precedence advice still get a chance to observe?
- Is there `finally` cleanup in outer advice when inner advice fails?

These decisions must be tested across success, failure, denied, timeout, and retry paths. Never tune type pattern order until stdout "looks right" without a clear contract.

## 22. Priority with Retry, Transaction, and Timing

Two typical orderings:

~~~text
OperationTimer -> RetryAspect -> AttemptTimer -> Business
~~~

When `OperationTimer` wraps retry, it measures the whole operation across all attempts (including backoff wait time if retry uses backoff). The inner `AttemptTimer` triggers per attempt. This is not duplication if metrics are named distinctly as **`operation.duration`** and **`attempt.duration`**.

If order flips, duration can omit queue/backoff time or produce mixed samples no longer representing the same unit. Precedence is part of the metric contract, not merely governing log-line order.

Similarly, a transaction wrapping all retries vs. a per-attempt transaction have different atomicity levels. "Transaction outside retry" may hold locks or context longer; "transaction inside retry" may require idempotency and proper rollback per attempt. Never assume flipping precedence is harmless.

A concrete subclass of an abstract template still participates in composition with its inherited advice as a concrete aspect. When using annotations or type patterns to select classes, verify the actual set of concrete aspects.

## 23. Common State Design Mistakes

### Singleton Holding `currentUser`

Wrong because services can be called concurrently; user A's principal can be read by user B's call. Use authenticated invocation/task-scoped context or pass parameters.

### `pertarget` Mistaken for Per-Request

A target service object typically lives long and serves many requests. `pertarget` binds state to the object, not freshly per request. Re-select the model or use genuine request/workflow-scoped context.

### `percflow` Used Across Async

A method creates a `Future` and returns; the caller-thread flow ends before the worker runs. `percflow` does not propagate state across threads and does not replace explicit correlation/security context propagation.

### `pertypewithin` Mistaken for Per-Object

A class with thousands of instances still shares aspect state per type rather than per instance. If per-object counts are required, consider `pertarget` or a registry with an appropriate contract.

### Unsynchronized Mutable State

Per-object or singleton aspect instances can be accessed by multiple threads. Simply because AspectJ creates instances per a chosen model does not mean `counter++` is thread-safe.

### Aspects Failing to Clean Up Resources

If advice acquires a `ThreadLocal`, lock, permit, or transaction, it must restore/close at the right milestone and on the right thread. Returning before long work finishes does not permit holding short-lived call resources across an out-of-scope task.

## 24. Mistakes with Abstract Aspects

1. **Placing an abstract pointcut inside a concrete aspect.** This violates language rules; abstract pointcuts belong in abstract aspects.
2. **Having a concrete aspect extend a concrete aspect.** AspectJ allows extending only abstract aspects.
3. **Thinking an abstract parent fires advice events independently.** Parent advice takes effect through concrete subtypes; do not expect an extra firing from the parent existing.
4. **Forgetting to implement the abstract pointcut.** Concrete children must supply definitions; otherwise they cannot satisfy the contract.
5. **Declaring precedence only between abstract parent names.** When applying to concrete children, ensure type patterns cover the children (e.g., `+`).
6. **Multiple children sharing overlapping pointcuts and emitting identical business outcomes.** Can cause semantic duplicates even though each child inherits a valid template.
7. **Using abstract aspects to bundle unrelated business rules.** AOP reuse fits best when the shared part is a stable cross-cutting mechanism; business policies should be named and tested separately.

## 25. Testing the Three Behavioral Groups

### Advice Ordering

Test a join point matched by multiple aspects, verifying `before` and unwind order per precedence. Include both success and exception paths. If an advice can deny, verify whether the target method is called.

### Abstract Aspects

Verify concrete children apply the right pointcuts, receive inherited advice, and leave non-target methods untouched. With two concrete children, check for unintended duplicate join points/metrics.

### Instantiation Models

| Case | What Must Be Verified |
| --- | --- |
| Singleton across 10 calls | State shared per created instance and thread-safe where needed |
| Two distinct target objects | `pertarget` states stay isolated |
| `this` differs from `target` at call join point | `perthis`/`pertarget` bind to the right object |
| Nested flow | `percflow` creates scopes per dynamic entry |
| Join points strictly below entry | `percflowbelow` excludes the entry itself |
| Two classes matching type pattern | `pertypewithin` maintains per-type instances |
| Calling `aspectOf` before instance is bound | Proper `hasAspect`/exception handling |
| Two executor tasks running concurrently | No accidental context sharing from misunderstood scope |
| Method returning `CompletionStage` | Invocation return not treated as task completion |
| Adding a new concrete child | Precedence and pointcut coverage verified |

An in-memory event recorder can replace stdout assertions for whole systems; stdout in demos helps learn order, while production tests should assert semantic events and state.

## 26. Self-Assessment Questions

**Question 1.** A has higher precedence than B; both use `around` and call `proceed` once. What is the enter/leave order?

**Answer:** A enter → B enter → target → B leave → A leave.

**Question 2.** A method matches only B, not A. Does declaring A before B force A to run?

**Answer:** No. Precedence does not make a pointcut match.

**Question 3.** An abstract aspect contains `before` advice and an abstract pointcut; a concrete child implements the pointcut. Do two independent abstract and concrete instances both log?

**Answer:** No. The abstract parent supplies the mechanism for the concrete child; no separate event fires merely because the parent exists.

**Question 4.** Two concrete children extend a logging template and their pointcuts select the same operation. Can it be logged twice?

**Answer:** Yes. Shared code inheritance does not automatically deduplicate join points.

**Question 5.** Why is `pertarget` not per-request?

**Answer:** Because state binds to the target object; targets are typically reused across many requests.

**Question 6.** When a method executes inside object A called from object B, do `perthis` and `pertarget` necessarily differ?

**Answer:** Not at a normal execution join point; `this`/`target` refer to the executing object. At a call join point, `this` is normally the caller and `target` is the callee, so they can differ.

**Question 7.** Should `percflow` be used to automatically transfer security context to a thread pool?

**Answer:** No. Dynamic control flow does not automatically propagate across asynchronous execution.

**Question 8.** Does `pertypewithin` take a type pattern or a pointcut?

**Answer:** A type pattern.

## 27. Architectural Adoption Process

1. **List concerns** needing AOP and establish explicit operation boundaries.
2. **Write contracts for each advice:** what it logs/denies/retries/commits, when, and for which join points.
3. **Classify order dependencies:** what must wrap on the outside to observe/control outcomes; what belongs inside.
4. **Declare precedence explicitly** whenever multiple advice share join points and order matters.
5. **Extract abstract templates** when modules share mechanisms yet differ in pointcuts; require concrete children to declare scope.
6. **Choose per-clauses by state ownership**, not by memorable names.
7. **Check `call` vs. `execution` semantics** for `perthis`/`pertarget` and pointcut matching.
8. **Audit async lifecycles, nested flows, and thread safety.**
9. **Write tests covering all three axes WHERE/ORDER/SCOPE** plus exception paths.
10. **Review when adding new aspects:** avoid overlapping pointcuts, precedence conflicts, and double counting.
11. **Keep core business logic explicit**, never hiding pricing, limits, or state transitions inside a generic AOP template.

## 28. References and Version Notes

Syntax rules in this lesson follow official AspectJ documentation:

- [AspectJ Programming Guide – Language Semantics](https://eclipse.dev/aspectj/doc/latest/progguide/semantics.html): advice precedence, abstract aspects, inheritance, and aspect instantiation.
- [AspectJ Quick Reference](https://eclipse.dev/aspectj/doc/latest/progguide/quickreference.html): `declare`, pointcut, advice, and per-clause syntax.
- [AspectJ Developer's Notebook – pertypewithin](https://eclipse.dev/aspectj/doc/released/adk15notebook/pertypewithin.html): one instance per type, accessors, and implicit conditions.
- [AspectJ ajc compiler guide](https://eclipse.dev/aspectj/doc/latest/devguide/ajc.html): compile commands, Java compliance options, and supplying complete sources for compile/weave.

In real environments, verify compatible versions of `ajc`, the `aspectjrt` runtime, and Java. If using incremental builds or weaving at another stage, confirm that classes containing join points were genuinely instrumented; writing a valid aspect file does not prove it will run on every bytecode artifact.

## 29. Summary

- **`declare precedence`** specifies which advice has higher priority at overlapping join points; for around advice, this typically corresponds to nested wrappers and reversed unwinding order.
- **Abstract aspects** allow reusing AOP mechanisms while letting concrete subaspects define specific pointcuts. Only concrete aspects execute advice via their real instances.
- **Aspect instantiation models** define state scope: singleton, per-object via `this`/`target`, per-dynamic-control-flow, or per-type.
- **WHERE / ORDER / SCOPE** are three independent decisions that must be tested together. Right pointcut with wrong order or wrong scope can still cause misobservation, double counting, or state leaks.
- **AOP helps separate common mechanisms**, yet business invariants, identity context, async lifecycles, and resource responsibilities must be kept inside clear contracts.

Mastering ordering, inheritance, and instance lifecycles enables building aspects that are reusable, predictable, and safe when multiple concerns apply to a single program.
