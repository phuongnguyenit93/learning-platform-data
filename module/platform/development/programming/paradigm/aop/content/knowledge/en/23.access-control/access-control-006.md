# Risk of Call Paths Bypassing Interception Mechanisms in AOP

## 1. The Problem: Having Protective Advice Does Not Mean Every Call Path Is Protected

In Aspect-Oriented Programming (AOP), access-control advice can be placed at **join points** selected by a **pointcut**. For example, before executing a withdrawal, data modification, or resource deletion, the advice can verify identity, permissions, and object scope.

However, **a policy only takes effect when the execution path actually passes through the configured interception mechanism**. If the business object is invoked directly, the method falls outside supported join points, the call passes through another object, or an entry point is not instrumented, the advice may not execute. The call can then still produce side effects even though developers believe a protective permission check wraps it.

The risk is particularly severe if access control exists **solely** inside an advice. A bypass call path can execute the exact same business behavior without running the intended permission check.

Four distinct questions must be answered:

1. **Which behavior needs protection?** For example: changing a balance, reading private profiles, creating payment requests.
2. **What conditions permit execution?** Authenticated identity, roles, object permissions, business state, or tenant boundaries.
3. **Where does the AOP mechanism actually intercept?** Method calls through a proxy, execution of woven methods, or another join point set?
4. **Are there any call paths reaching side effects without passing through those points?** This is the central question of this lesson.

A system is only secure if **every path able to reach sensitive behavior is controlled by a corresponding trust boundary**. Advice is a policy-enforcement mechanism; it does not automatically prove coverage across all call paths.

## 2. Understanding Terminology Before Evaluating Bypasses

| Concept | Meaning Related to Access Safety |
| --- | --- |
| Join point | A point in program execution where the AOP model permits applying advice |
| Pointcut | Rule selecting the set of join points to intercept |
| Advice | Logic run before/after/around selected join points |
| Target | The actual object or behavior performing business logic |
| Proxy | A surrogate object that can intercept calls before forwarding to the target |
| Weaving | Integrating aspect logic into code structure or execution flow per supported mechanism |
| Call site | Location where a call is made; interception here may differ from method execution point |
| Access-control boundary | Where the system mandates permission verification before permitting sensitive side effects |

**Method-call join points** and **method-execution join points** are not necessarily identical. One mechanism may intercept calls at selected call sites; another intercepts method body execution. This choice affects self-invocation, dynamic dispatch, and dynamically compiled or later-loaded paths.

Similarly, proxy-based AOP and bytecode-transformation AOP have different interception scopes. One should not take the limitations of a single mechanism and claim **every** form of AOP shares the same vulnerability. Assessment must be grounded in the **actual mechanism and configuration**.

## 3. Simple Model: Path Through Proxy vs. Direct Path to Target

Suppose an interface provides a sensitive operation:

~~~text
                 +----------------+
Caller --------> | Guarded proxy  | ---check---> Target.sensitive()
                 +----------------+

Caller -------------------------------> Target.sensitive()
                   direct path
~~~

On the first path, the caller holds a reference to the **proxy**; advice attached to the proxy can check permissions. On the second path, the caller holds the **raw target** and calls it directly, so an interceptor sitting only on the proxy is never triggered.

If all protection conditions are implemented at the proxy, the second path bypasses them. This commonly occurs when:

- One part of the code obtains objects from a proxy factory while another instantiates the target directly.
- The raw target is stored or shared alongside the proxy.
- One method of the target calls another method on the same target object.
- A callback, lambda, or method reference captures a reference to the target instead of the proxy.
- An additional entry point exists outside the intended allocation/interception path.

An attacker does not necessarily have permission to invoke arbitrary Java methods directly. To become an exploitable security issue, there must exist an **entry path or controllable component sufficient to reach the unprotected branch**. Nevertheless, even when triggered only by internal programming mistakes, this remains a serious architectural flaw that must be examined.

## 4. Self-Invocation: Child Calls May Skip Advice

Conceptual example:

~~~java
class OrderService {
    void updatePrice() {
        // sensitive operation, expected to have permission-checking advice
    }

    void refreshOrder() {
        updatePrice(); // internal call on this same object
    }
}
~~~

In an external proxy-based interception mechanism, calling `refreshOrder()` passes through the proxy, whereas calling `updatePrice()` inside it may equate to **`this.updatePrice()`** on the target. That internal call does not loop back through the proxy; if advice intercepts `updatePrice()` only at the proxy, the advice will not trigger.

From the caller's perspective:

~~~text
caller -> proxy.refreshOrder()
             -> target.refreshOrder()
                  -> this.updatePrice()
                       (skips proxy.updatePrice())
~~~

If `refreshOrder()` does not share the same permission policy, `updatePrice()` can execute without the intended check.

**Scope of conclusion:** this is a classic hazard of some **proxy interception** models. A weaving mechanism intercepting at method-execution join points can apply advice when the body of `updatePrice()` runs, even when called internally. Call-site weaving must also consider whether that call site lies within the woven scope. One must not claim self-invocation always bypasses advice in all AOP.

The real question is **which interception point protects the behavior** and **whether internal call paths pass through that point**.

## 5. Java 17+ Example: Demonstrating Call Paths Bypassing a Proxy

This example uses the standard library's **Java Dynamic Proxy**. A proxy checks permissions when someone calls `withdraw(...)` **through the proxy**. The target has a `batch(...)` method that calls `withdraw(...)` on the target itself, so the internal call never enters the proxy's `InvocationHandler`.

This illustrative code intentionally leaves the target unchecked to show the difference. It is a local educational program, not a security pattern to deploy.

Create **InterceptionGapDemo.java**:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;

public final class InterceptionGapDemo {
    interface Ledger {
        void withdraw(int amount);
        void batch(int amount);
    }

    static final class UnsafeLedger implements Ledger {
        int balance = 100;

        @Override
        public void withdraw(int amount) {
            balance -= amount;
            System.out.println("TARGET withdraw " + amount);
        }

        @Override
        public void batch(int amount) {
            System.out.println("TARGET batch");
            withdraw(amount); // self-invocation on target
        }
    }

    static final class SafeLedger implements Ledger {
        int balance = 100;

        @Override
        public void withdraw(int amount) {
            // Illustrates a check boundary inside the trusted service.
            // Real systems must check permissions from a trusted identity source.
            throw new SecurityException("denied in service");
        }

        @Override
        public void batch(int amount) {
            withdraw(amount);
        }
    }

    public static void main(String[] args) {
        UnsafeLedger target = new UnsafeLedger();

        Ledger guarded = (Ledger) Proxy.newProxyInstance(
                Ledger.class.getClassLoader(),
                new Class<?>[]{Ledger.class},
                (proxy, method, values) -> {
                    if (method.getName().equals("withdraw")) {
                        System.out.println("PROXY check withdraw");
                        throw new SecurityException("denied at proxy");
                    }
                    try {
                        return method.invoke(target, values);
                    } catch (InvocationTargetException error) {
                        throw error.getCause();
                    }
                });

        try {
            guarded.withdraw(10);
        } catch (SecurityException error) {
            System.out.println("caller: " + error.getMessage());
        }

        guarded.batch(20);
        System.out.println("unsafe balance=" + target.balance);

        SafeLedger safe = new SafeLedger();
        try {
            safe.batch(20);
        } catch (SecurityException error) {
            System.out.println("safe caller: " + error.getMessage());
        }
        System.out.println("safe balance=" + safe.balance);
    }
}
~~~

Compile and run with JDK 17 or higher:

~~~bash
javac InterceptionGapDemo.java
java InterceptionGapDemo
~~~

Stdout:

~~~text
PROXY check withdraw
caller: denied at proxy
TARGET batch
TARGET withdraw 20
unsafe balance=80
safe caller: denied in service
safe balance=100
~~~

**Explanation of output:**

1. `guarded.withdraw(10)` goes through the proxy. `InvocationHandler` intercepts and throws; `target.withdraw()` does not run on this call.
2. `guarded.batch(20)` goes through the proxy, but the proxy checks only the method name `withdraw`. It forwards `batch()` to the target via reflection.
3. Inside `target.batch()`, calling `withdraw(20)` executes directly on the target, without returning to the proxy's `InvocationHandler`. The balance drops from 100 to 80.
4. `SafeLedger` places a minimal check **inside the state-mutating method itself**. Internal calls to `withdraw()` are still denied; the balance remains unchanged.

In a real program, the check condition must obtain authenticated identity, operation permissions, target object, and relevant state from trusted sources. Throwing in `SafeLedger` simply demonstrates how **enforcement placement** can protect both direct calls and internal calls.

**Example scope:** Java Dynamic Proxy represents only one interface-based interception style; it does not prove limitations for every bytecode-weaving mechanism. `InvocationHandler` receives calls through the proxy and delegates to the target; calls inside the target's body do not automatically route back through the proxy.

## 6. Causes of Missing Join Point Coverage

### 6.1. Different Object Instantiation Paths

One group of callers receives a proxy from a factory/registry, while another calls `new Target()` directly. Two places then see the same business type but take different execution paths:

~~~text
caller A -> factory -> proxy -> target -> guard can run
caller B -> new Target() ---------> target -> no proxy guard
~~~

Manage object creation sources and eliminate handing raw targets to unauthorized callers. If code can instantiate new objects outside the container/interception boundary, proxy-based AOP cannot control them automatically.

Do not fix this by "remembering to call the proxy" inside every method; that is fragile discipline. Better to restrict target creation/access and enforce permissions where sensitive effects execute.

### 6.2. Internal Calls, Recursion, and Delegating Methods

Scenarios such as `this.sensitive()`, `helper.sensitive()`, or recursion must all be analyzed:

- If `this.sensitive()` runs on a raw target, an outer proxy does not receive the call.
- If `helper` is a separate proxy, the call may be instrumented.
- If `helper` is a raw target, advice on `helper`'s proxy is skipped.
- If code is woven at the corresponding execution point, internal calls can still trigger advice.
- If advice applies only to a subset of types/methods, a recursive branch or another overload may fail to match.

Saying "internal call" alone is insufficient to conclude. Trace the **actual receiver object**, the **selected join point**, and the **instrumentation scope**.

### 6.3. Methods Not Supported by the Interception Mechanism

Interception capabilities differ by mechanism:

- Standard Java Dynamic Proxy operates over declared proxy interfaces; a method existing only on the implementation class and unexposed on the interface cannot be invoked through that proxy type as a normal interface method.
- Subclass proxy mechanisms rely on overriding, so `final` or non-overridable methods cannot be intercepted by overriding; some `private` methods are also not override points.
- Bytecode weaving/instrumentation can intercept points that subclass proxies cannot, yet still depends on weave scope, supported join point kinds, and runtime limits.
- Calls to `static` methods, constructors, native code, `default` interface methods, or method handles have interception behavior strongly dependent on the specific AOP model; never generalize that all are protected or all are skipped.

When designing pointcuts, inspect each method kind used in the application. Specifically, never make an AOP interceptor the **sole protection point** unless interception capability is verified across all variants needing protection.

### 6.4. Wrong Pointcut Scope or Match Conditions

A pointcut can miss methods due to:

- Type name, package, signature, or modifiers not matching the selection expression.
- Selecting only `public` methods while the real effect resides in another helper.
- Matching only one overload, missing another overload capable of writing data.
- Runtime type differing from expected type due to inheritance, interface implementation, or dynamic dispatch.
- The aspect applying only to a specific module/classloader/namespace.
- The pointcut selecting call sites rather than execution points, leaving another call site outside woven scope.

**Pointcuts are not access policy declarations.** Selection expressions are advice-routing tools. Permission policies should be defined independently in terms of operation, resource, principal, and action so protection requirements remain consistent if instrumentation changes.

### 6.5. Bypassing via an Alternate Entry Path

The same operation can be triggered from:

- Interactive user requests.
- Scheduled jobs.
- Message or event handlers.
- Callbacks and background workers.
- Admin tools, data tasks, or batch imports.
- An internal API, new entry point, or call path added later.

If only the request-handling path is instrumented, paths from jobs or workers may lack equivalent advice. What must be inspected is **every entry point leading to the same sensitive effect**, not only the primary endpoint.

A request checking permissions before calling a service provides no guarantee for a job calling the service directly. Conversely, a job with a privileged system identity must be governed by an explicit principal and scope, rather than assuming "internal means unrestricted."

### 6.6. Callbacks and Asynchronous Execution

An intercepted method may merely schedule work and return:

~~~text
caller -> proxy.submit()
             -> target.submit() creates Runnable
             -> returns
                              Runnable.run() on worker
                                 -> sensitive effect
~~~

If policy intercepts only `submit()`, it does not necessarily intercept `Runnable.run()` or the call that actually mutates the resource. This matters especially when permissions can change between submission and execution.

Two questions must be separated:

1. Is the caller permitted to **register/initiate** the work?
2. Is the subsequent executing task permitted to **perform the effect** on the resource at the required time?

Context propagation can carry identity/correlation to the worker, yet **carrying identity is not equivalent to verifying authorization**. If permissions must be re-evaluated at execution time, the worker must perform the check at that boundary.

### 6.7. Calls via Reflection, Method Handles, and Dynamic Code

A reflective call to a target can enter the method body without passing through a proxy if it holds a raw target reference. Conversely, reflection invoked on a proxy may still go through the proxy's dispatch mechanism. Thus, stating "reflection always bypasses AOP" is false.

Identify the **target receiver of the reflective call** and how interception integrates with reflection/method handles. With runtime bytecode weaving, the answer also depends on where and when code is woven.

Late-loaded, dynamically generated, or differently classloaded classes may also fall outside weave scope if configuration does not cover them. Every change in how code is loaded or extended requires a coverage check.

## 7. Distinguishing Coverage Failures from Policy Failures

Not every access control failure is a bypass. There are two root-cause classes:

**Category A — advice did not run:** the call path did not cross an interception point. Logs show no "guard evaluated" event for the sensitive operation; even if the policy is right on paper, it was not enforced.

**Category B — advice ran, yet decided wrongly:** principal was spoofed, tenant check missing, stale authorization cache, role read from untrusted source, or permission checked only by title while ignoring the specific object.

Both can coexist. A test confirming only "advice ran" does not prove the permission decision is right. A test confirming only "unauthorized user denied at endpoint A" does not prove endpoint B or a background handler is safe.

Observe separately:

~~~text
entrypoint -> sensitive operation
        |
        +-- instrumentation applied?  YES/NO
        |
        +-- authorization evaluated?  YES/NO
        |
        +-- resource/action checked?  YES/NO
        |
        +-- decision                ALLOW/DENY/ERROR
        |
        +-- effect occurred?         YES/NO
~~~

Critical necessity: **there must never be a case where an unauthorized principal causes a sensitive effect**, regardless of which path the call took.

## 8. Which Call Paths Actually Need Protection?

Assessment starts from **sensitive side effects** and **protected data**, then traces backward along all call paths leading to them:

~~~text
External entry points             Internal pathways               Sensitive effect
----------------------            ------------------              ----------------
UI request ---------------------> controller ----------------\
Scheduled job ------------------> scheduler handler ---------+--> accountService.debit()
Message consumer ---------------> event handler -------------/
Admin tool ---------------------> import service -------------/
Internal call ------------------> helper ---------------------/
~~~

If permission checks appear only in the controller, other branches may be unprotected. If a guard sits on `accountService.debit()` via a proxy while a caller obtains the raw target directly, there is still no guarantee. Place a **high-assurance enforcement boundary** close to the sensitive operation, while applying guards at ingress boundaries for early rejection and better observability.

This is not necessarily a mandate for redundant checks everywhere. The goal is **a policy enforcement point that cannot be bypassed by valid architectural paths**, backed by extra checks at appropriate boundaries. For example, a resource-protecting service can refuse state mutations if verified authorization data is missing, regardless of caller.

Be cautious of functions named "trusted," "system," or "internal" based solely on naming. If they reach the same effect while bypassing auth/authz, there must be a clear trust model: who may call them, which principal is used, and how authorization is granted.

## 9. Design Strategies to Reduce Bypass Risk

### 9.1. Place Invariant Checks at the Layer Authorized to Execute Effects

A strong strategy makes access permission a mandatory precondition of the API performing the effect. For instance, the method actually writing a record requires policy approval for that record; a proxy simply helps apply policies consistently and reduce duplication.

Distinguish:

- **Pre-check advice:** fast rejection, access tracing, standardized logging, applying common policies on instrumented paths.
- **Guard at trusted resource/service boundary:** ensures effects cannot be triggered by an unchecked path.

If both layers check, use the same policy source or verified rules to avoid diverging decisions. Data-layer protections like database account permissions or tenant isolation can add a barrier if application bugs occur.

### 9.2. Control Object Lifecycle and References

With proxy models, ensure external callers only ever receive proxy references when interception is required; avoid returning raw targets from registries/factories or public APIs. Restrict direct instantiation and sharing of objects providing sensitive operations.

Do not try to fix this by forcing every method to self-invoke a global proxy if that creates circular dependencies and becomes unmanageable. If consistent interception is needed, refactor sensitive operations into a separate component with a clear API boundary, or use an appropriate weaving mechanism and test coverage.

### 9.3. Use an Interception Mechanism Suited to the Join Points Needing Protection

When method-execution inside the target must be intercepted, a weaving mechanism capable of covering the right join points may fit better than proxy interception. However, weaving does not replace security analysis either:

- Know which classes/methods are woven.
- Verify advice ordering.
- Verify class-loading/bytecode transformation errors are not silently ignored.
- Inspect components loaded in other classloaders or running in different build/deployment environments.

Choosing a mechanism is an engineering decision; **coverage evidence** is the basis for asserting a path is protected.

### 9.4. Prefer Fail Closed at Access Decision Points

If retrieving the principal or authorization service fails, a policy permitting access by default can turn an infrastructure outage into a bypass. For sensitive operations, specify missing-info states as denial or an outcome that does not execute the effect per policy.

Beware of fallback advice:

~~~text
Fallback(Authorization(operation))
~~~

If fallback catches an authorization error and returns or executes an unchecked alternative branch, it can mask denial. A fallback returning controlled public data is different from a fallback proceeding with a privileged effect. Advice ordering must account for which error types permit fallback.

### 9.5. Separate Authentication, Authorization, and Context

**Authentication:** who is the caller? **Authorization:** what can that principal do on which resource? **Context propagation:** how is verified info carried to the execution point?

A `ThreadLocal` storing a principal does not guarantee the principal's trustworthiness. In async tasks, context can be lost or left over from another request if not captured/restored in proper scopes. Conversely, passing full context to a worker does not mean a guard actually ran.

A sound model:

~~~text
trusted ingress:
    verify identity
    construct trusted principal context
    invoke operation

sensitive boundary:
    resolve principal from trusted context
    evaluate permission for action + resource
    deny before side effect if unauthorized

async handoff:
    capture trusted context according to contract
    bind for worker scope
    re-evaluate permission if required at execution time
    restore worker's previous context
~~~

When permissions can change between queuing and processing, explicitly decide whether checks happen at **enqueue** time, **execute** time, or both. This depends on the business contract and is not solved automatically by AOP.

## 10. Advice Ordering Can Create a Logical Bypass

Beyond proxy-mechanism bypasses, the order of multiple aspects can cause a guard to be **skipped on certain branches**.

### 10.1. Cache Outside Authorization

~~~text
Cache(
  Authorization(
    readResource
  )
)
~~~

If `Cache` returns data immediately on a cache hit, it never invokes inner `Authorization`. For per-user or per-tenant resources, this can be a critical vulnerability: an unauthorized user may receive a cached value saved by someone else if cache keys and policies are unsafe.

Place access policies at a boundary seeing **both hits and misses**, or design caches partitioned by principal/resource combined with always-valid permission checks. Changing order alone is insufficient if resource access itself lacks a guard at the trusted layer.

### 10.2. Retry Outside Guard

~~~text
Retry(
  Authorization(
    operation
  )
)
~~~

If every attempt passes through `Authorization`, policy may be re-evaluated each time. But if `Retry` wraps a thunk holding a raw target, or the guard ran only at submission while execution runs in another callback, retries may skip rechecking. Identify **what `proceed()` actually invokes**.

### 10.3. Fallback Altering Access-Error Outcomes

~~~text
Fallback(
  Authorization(
    operation
  )
)
~~~

If fallback catches `SecurityException` and switches to a "success" path producing effects without checking permissions, access control is neutralized on the error branch. Never classify access-denial errors as transient infrastructure errors eligible for retry/fallback.

### 10.4. A Recorder Does Not Prove the Guard Ran

An "operation success" log from an outer advice cannot prove an inner guard ran: caching or fallback may return a result without invoking inner advice. If permission auditing is required, emit events at the **authorization decision point** with proper resource, action, and outcome identifiers, ensuring auditing does not leak sensitive data.

### 10.5. Other Advice Causing Errors or Side Effects Before Guard

~~~text
LoggingWithExternalSideEffect(
  Authorization(
    operation
  )
)
~~~

If logging actually sends sensitive data externally before `Authorization` decides, even if the operation is denied, the logging effect has already occurred. Ordering must reflect **what outer advice actually does**, not merely the label "logging."

## 11. Testing Coverage as a Security Property

A simple test "call `proxy.sensitive()` with an unauthorized user and expect an exception" proves only that **the proxy path** is guarded. Add tests for other paths capable of reaching sensitive effects.

### 11.1. Build an Invocation Path Inventory

Starting from the sensitive operation, build a table:

| Call Path | Actual Object Invoked | Where Is Permission Check Placed? | Expectation |
| --- | --- | --- | --- |
| Primary entry point | Proxy or woven object | Designated guard | Unauthorized user blocked |
| Method calling another method on `this` | Internal target | Check at effect boundary or real weaving | No permission bypass |
| Another component holding raw target | Raw target | Guard independent of proxy | No path executes unauthorized effect |
| Callback on worker | Task/worker object | Guard and context at execution time | No wrong or expired permission used |
| Job/consumer | Separate service or handler | Policy for system principal | Only granted permissions |
| Reflection/method handle | Specific proxy or target | Corresponding instrumentation and guard | No bypass from changing call style |
| Cache hit/fallback | Outer advice | Guard on result-returning paths | No unauthorized data returned |
| Call from another module/classloader | Actually dispatched object | Evidenced weaving/interception | Protection scope remains valid |

This table is a thinking template; populate it with the application's actual call paths rather than guessing from class names.

### 11.2. Effect-Level Negative Testing

For an **unauthorized** principal:

1. Invoke every entry point capable of triggering sensitive behavior.
2. Assert the result is a denial per contract.
3. More importantly: assert **no sensitive effect occurred** — no balance change, no record created, no message sent, no data disclosed.
4. If transactional, verify database state after rollback and any non-transactional effects.
5. If async, wait or trace to the proper completion boundary; do not stop checking when the future is first returned.

A test asserting only an exception without checking side effects can miss cases where the operation executed before being blocked.

### 11.3. Positive Testing

With a valid principal, verify the operation succeeds and advice does not accidentally block authorized paths. This distinguishes "no bypass path" from a system accidentally denying everything.

### 11.4. Evidence That Advice Actually Triggered

In tests, a probe can count advice invocations for sensitive join points and compare them with business effect counts. However:

- Counting advice alone does not prove policy decisions are right.
- A method with advice running multiple times might produce an effect only once.
- An effect might still occur outside the instrumented method.
- Metrics may drop partially due to sampling or telemetry errors.

Therefore, combine **interception traces**, **authorization decisions**, and **actual effect state**.

## 12. Static Review and Build/Deploy Configuration Checks

Dynamic testing cannot traverse all call paths. Supplement with analysis:

- Find places instantiating classes with sensitive behavior directly instead of using managed components.
- Find places allocating, storing, or exposing raw targets from proxy factories/registries.
- Inspect `this.method()` calls, method references, and callbacks built from targets.
- Cross-check pointcuts against actual overloads, modifiers, classloaders, and modules.
- Check non-overridable methods if using subclass proxies.
- For weaving, confirm instrumentation applies to the actually deployed build artifacts and weave errors are not ignored.
- Compare configurations across test runs, local runs, and production, including dynamically loaded components.
- Whenever refactoring or adding new entry points, update the inventory of paths reaching sensitive effects.

A report saying "aspect is declared" is not proof all classes were instrumented. Inspect runtime structure, tests, and actual weaving/proxy configuration.

## 13. Relationship to the Principle of Least Privilege

**Least privilege** requires every caller, service account, or task to hold only the minimum permissions required. If a business layer called via an advice-skipping path retains overly broad database permissions, a bypass bug can modify out-of-scope resources.

Complementary measures:

1. Split responsibilities into APIs with clear actions and resources.
2. Use verified identities and permissions at trusted boundaries.
3. Check authorization near the protected resource, including ownership/tenant relationships if applicable.
4. Restrict service/DB account privileges so a bypassed call path does not have unrestricted access to all records.
5. Never let callers self-assert `"isAdmin=true"` or construct a self-declared context to bypass policies.
6. Limit exposing raw objects capable of sensitive behavior.
7. Separate read-only APIs from mutating APIs when doing so reduces access surface.

AOP helps apply policies consistently and reduce duplication, but it does not replace real permission structures in resource managers, authentication systems, and data boundaries.

## 14. Common Misconceptions to Avoid

**Misconception 1: "The method has an annotation/aspect, so any call to it is checked."** Only true if the runtime mechanism actually intercepts that join point on every required path. Check the proxy/weaving mechanism and entry points.

**Misconception 2: "Self-invocation always bypasses AOP."** False if asserted for all tools. Proxy interception carries self-invocation risks; method-execution weaving may behave differently. Identify the exact model.

**Misconception 3: "Switching to reflection bypasses guards."** No universal rule: reflection on a proxy may still go through the handler; reflection on a raw target may not. What matters is the receiver and interception point.

**Misconception 4: "Intercepting the ingress API is enough; services need no protection."** When jobs, workers, event consumers, or other APIs reach the same effect, a single ingress boundary may not cover all paths.

**Misconception 5: "`ThreadLocal` holds a principal, so the worker is automatically protected."** Context may not propagate; having context also does not mean authorization was evaluated. Authenticate sources and check at the right time.

**Misconception 6: "Cache hits have no side effects, so they pose no risk."** Returning confidential data to the wrong principal is a major security effect, even without a database write.

**Misconception 7: "Simply counting that advice ran is enough."** Effects can still happen on uninstrumented branches; additionally, the guard might decide wrongly even when invoked. Verify data and effects.

**Misconception 8: "Canceling a future or timing out proves no effect occurred."** Tasks can keep running and writing data after the caller sees a timeout. Track completion and design explicit cancellation/idempotency.

**Misconception 9: "Internal policies can always fail open."** When identity or permission verification services are unavailable, sensitive operations must have a fail-safe policy per contract.

**Misconception 10: "Testing one endpoint successfully confirms full protection."** Test every entry-point category that can reach the same operation, combining static review and real runtime checks.

## 15. Review Workflow for Each Sensitive Behavior

To reduce the risk of calls skipping interception, apply this workflow:

**Step 1 — Pick the sensitive effect.** Identify the operation that actually mutates or discloses resources, such as `debitAccount`, `exportPrivateData`, or `deleteDocument`.

**Step 2 — Define required permissions.** State action, resource, principal, tenant, state, and trusted sources for permission data.

**Step 3 — Draw the call graph.** From interactive entry points, jobs, messages, and callbacks, trace all main paths to the effect. Note the actual dispatched receiver.

**Step 4 — Mark join point/pointcut locations.** Note whether advice is expected to run at method-call or method-execution, on a proxy or woven code.

**Step 5 — Inspect gaps.** Self-invocation, raw targets, unmatched pointcuts, uninterceptable methods, different classloaders, async handoffs, cache/fallback, and new entry paths.

**Step 6 — Choose a trusted enforcement boundary.** Ensure every valid path ultimately passes an authorization decision point before the effect, even if auxiliary interception points are skipped.

**Step 7 — Verify advice ordering.** Cache, fallback, retry, logging, and authorization can skip `proceed()` or alter outcomes. Never let an outer advice accidentally return sensitive results before the guard.

**Step 8 — Test every path type.** Use authorized and unauthorized principals; check outcomes, authorization logs, and final effect states.

**Step 9 — Confirm build/deploy.** Verify proxy/weaving configs, classloaders, and pointcuts are active in the deployed artifact, not only in a unit test.

**Step 10 — Maintain as the system evolves.** Every new entry point, new call path, interface change, or cache/async policy change requires re-checking coverage.

## 16. Decision Matrix: Which Mechanism Is Protecting?

| Situation | If Intercepting Only at Outer Proxy | If Weaving Properly Configured at Method Execution | Trust Boundary Still Needed |
| --- | --- | --- | --- |
| Call method via proxy | Handler/advice has a chance to run | Method advice can run | Accurate permission decision |
| Call raw target directly | Can bypass proxy | May still run if target was woven | Do not expose unauthorized effects |
| Target calls `this.sensitive()` | Usually skips proxy | Can be instrumented at execution join point | Enforce before effect |
| `final`/`private` method | Depends on proxy type; subclass override has limits | Depends on tool and weave scope | Do not rely on blanket assumptions |
| Worker runs callback after return | Proxy on submit function does not protect callback | Only protected if callback/effect is also woven | Check permissions at execution when needed |
| Reflection on target | Can skip proxy | Depends on supported weave points | Check effect independently of call path |
| Cache hit before guard | Advice inside cache does not run | Policy order can still skip guard on cache branch | Access rights for cached data |
| Class outside instrumentation scope | Proxy missing or unused | Advice absent on that class | Permissions at service/resource |

Do not read this table as a universal claim for every implementation. It emphasizes that safety depends on **interception mechanism**, **configuration**, and **policy design** together.

## 17. Self-Check Exercises

**Scenario A.** A `sensitive()` method is blocked when callers use the proxy. Yet the same target has a `batch()` method calling `this.sensitive()`. Why is a test calling `proxy.sensitive()` insufficient?

**Answer:** that test checks only the proxy path. `this.sensitive()` may not loop back through the proxy, so you must test `batch()` and verify effects. If using method-execution weaving, confirm advice is genuinely present at the execution join point.

**Scenario B.** A scheduled job calls a sensitive service directly, while permission checks exist only in the request handler. What must be done?

**Answer:** determine the job's principal and permissions, move authorization checks to a boundary both the request handler and job must cross, or build an equivalent provable control path; test the job with valid and invalid permissions.

**Scenario C.** Reflection invokes a method on the proxy object itself. Can we conclude for certain it bypasses advice?

**Answer:** no. If the receiver is the proxy and the method belongs to the proxy mechanism, the call may still pass through the interceptor. Check the real receiver, dispatch, and weave points.

**Scenario D.** Cache wraps outside Authorization; an unauthorized user receives data from a cache hit. What is wrong?

**Answer:** cache returns data before Authorization runs. Ensure the guard covers both cache hits and misses, cache keys and data partitioning match principal/resource, and check at trusted data boundaries.

**Scenario E.** Advice logs "permission checked" when submitting a task; a worker executes minutes later after permissions were revoked. Can the task automatically be considered authorized to run?

**Answer:** not automatically. Contracts must define whether permissions are fixed at submission or re-evaluated at execution; if evaluated at execution, the worker needs a trusted identity and a guard at the right time.

**Scenario F.** A test asserts that an unauthorized call throws an exception, yet the database was updated before the exception was thrown. Is the goal met?

**Answer:** no. Access rules must prevent unauthorized effects; verify post-call state and place permission decisions **before** side effects, not just the exception type.

**Scenario G.** A `final` method cannot be overridden by a subclass proxy. Should we conclude no AOP can intercept `final` methods?

**Answer:** no. That limitation relates to subclass/override mechanisms. Some weaving mechanisms have different capabilities; verify the exact method and join point model.

**Scenario H.** Unit tests show the aspect is registered, yet a path calling `new Target()` still runs. Conclusion?

**Answer:** the aspect's existence does not prove all instances are protected. Control creation and reference distribution, add tests for direct targets, and guard at the effect boundary.

## 18. Technical Conclusion

The risk of call paths bypassing interception arises when the **protected AOP point** does not lie on **every execution path to a sensitive effect**. Causes may include self-invocation via target, raw object references, method-type limits, wrong pointcuts, unwoven classes, alternate entry points, asynchronous callbacks, or outer advice skipping the authorization branch.

To control the risk, clarify **which call paths trigger join points**, **which receivers are used**, **at which boundary authorization is enforced**, and **which effects can occur if advice does not run**. AOP should help apply controls consistently and observably; safety itself must be verified across all valid paths to resources through trusted permission design, effect-level negative testing, and inspection of real execution configurations.
