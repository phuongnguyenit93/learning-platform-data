# Hidden Coupling Between Business Code and Pointcut Configuration in Aspect-Oriented Programming (AOP)

## 1. Architectural problem: code does not call advice, yet still depends on it

**Aspect-Oriented Programming (AOP)** separates cross-cutting concerns such as logging, metrics, tracing, transactions, retries, auditing, and access control out of business method bodies. A **pointcut** specifies the selected set of *join points*; **advice** adds behavior at those points; **weaving**, instrumentation, or proxy mechanisms connect advice to live execution code.

An easily overlooked fact is that **coupling still exists even when there is no direct call in source code**. A method may function properly only when surrounding advice performs an implicit task: opening a transaction, saving an audit event, propagating context, checking permissions, translating errors, measuring duration, or retrying. If the pointcut stops matching after a rename, package move, or signature change, the method may still compile and direct unit tests may still pass, yet the operational or safety contract is broken.

This is **hidden coupling between business code and pointcut configuration**: the join-point selection configuration depends on program structure, while the actual program behavior depends back on that configuration. Compilers generally cannot verify this entire relationship, especially with runtime pointcut expressions, configuration files, or metadata read at startup.

Example:

~~~text
Intent: every operation modifying order state must be audited.

Pointcut: method names starting with "submit".
Initially: submitOrder(...) matches -> audit runs.
Refactor: renamed to placeOrder(...) -> business logic still runs.
Consequence: pointcut no longer matches the method -> audit silently disappears.
~~~

This defect does not necessarily surface as an exception. It is especially dangerous when advice forms part of a security boundary, transaction, or consistency mechanism.

**Goal:** understand precisely how hidden coupling forms; classify refactoring risks; use explicit policy declarations and automated checks to detect missing or duplicated advice; and distinguish what AOP truly guarantees from what the architecture must still protect at business boundaries.

## 2. Concepts to distinguish

| Concept | Meaning | Relevance to Hidden Coupling |
| --- | --- | --- |
| Join point | Point where the AOP mechanism supports intervention, such as method call or method execution | If execution skips the selected join point, advice has no effect |
| Pointcut | Predicate identifying join points: name, type, package, annotation, signature, context, etc. | May depend on naming or code organization rather than business meaning |
| Advice | Behavior before/after/around a join point, on return or throw | Alters observability, safety, or call semantics |
| Weaving / proxy | Mechanism attaching advice to execution | Determines which calls can actually be intercepted |
| Cross-cutting contract | Commitment spanning multiple operations, such as "every write must be audited" | The contract may not be visible in the method signature |
| Pointcut coverage | Intersection between join points that **must** be covered and join points **actually** selected | Missing coverage or over-selection are both architectural bugs |

**A pointcut is not a business policy.** An expression like "all methods starting with `save`" selects code by shape. It does not guarantee every operation with side effects falls into that set. Conversely, a name like `savePreview` may not represent a critical state-mutating action.

More importantly: **"method selected" differs from "advice executed on the right business path"**. A pointcut can match a method on paper while actual calls invoke the target directly, go through another class, execute on a callback thread, or bypass proxies. Both the matched set and actual execution paths must be checked.

## 3. Two directions of coupling and a third dimension across aspects

### 3.1 Aspect depends on business code structure

A pointcut typically expresses conditions such as:

~~~text
execution(package.orders.*.submit*(..))
annotation(Audited)
within(package.services.*)
method_signature = (name, parameter_types, declaring_type)
~~~

These are **conceptual expressions** illustrating selection styles, not universal syntax supported by every AOP engine. Changing `package.orders` to `package.checkout` or `submitOrder` to `placeOrder` can change what matches even though internal logic is unchanged.

This is coupling from aspect configuration to codebase *shape*: configuration must know which packages, modifiers, method declarations, or metadata exist.

### 3.2 Business code depends on advice effects

For example, a method calling a repository assumes a transaction has already been opened by advice. If called directly without the AOP mechanism, results may differ, side effects may not roll back, or access checks may be skipped. This is coupling in the reverse direction: business code never imports the aspect, yet its correct behavior relies on side effects from the aspect.

Distinguish **observational support** from **mandatory invariants**:

- Losing a latency measurement reduces diagnostics without necessarily altering business results.
- Losing mandatory auditing, permission checks, transactions, or consistency constraints can be a severe bug.
- Retry advice can increase execution counts of target code and side effects; if business logic implicitly expects retries, that is an easily missed dependency.
- An exception translator can cause callers to expect a different error type than what the underlying method throws.

**Never make an implicit effect the sole safety condition if the architecture still has unprotected access paths.** For critical boundaries, establish a unified enforcement point and/or supplemental controls at the data/resource-owning layer.

### 3.3 Aspects depend on one another's ordering

Suppose the same join point has:

- Authorization advice.
- Transaction advice.
- Retry advice.
- Audit advice.
- Metrics advice.

Ordering can determine whether permission checks occur before or after side effects, whether each retry gets its own transaction or shares one, whether audit counts one logical request or each attempt, whether metrics measure business work or include retries, and which exception is observed.

Conceptual example:

~~~text
Metrics(Retry(Transaction(Operation)))
  -> metrics measure total time including retries.

Retry(Metrics(Transaction(Operation)))
  -> metrics may record each attempt inside retry.
~~~

There is no single default order right for every problem. However, **ordering is part of the execution contract** and must be declared, verified, and covered by integration tests. If changing only an aspect precedence shifts dashboard counting units, the system changed measurement semantics while business code stayed identical.

## 4. How pointcuts become brittle during refactoring

### 4.1 Renaming methods

Pointcuts using `get*`, `save*`, `delete*`, or `submit*` can lose matches when verbs change, aliases are used, or APIs are consolidated. Names can also diverge from actual behavior. **Do not use method name prefixes as the source of truth for access control or mandatory transactions.**

### 4.2 Changing packages or moving classes

A pointcut scoped to `within(com.company.orders..*)` can miss a method moved to a new module. Conversely, placing a utility class in the selected package can cause advice to intercept unintended code.

### 4.3 Changing signatures, overloads, or generics

Replacing `save(String id)` with `save(OrderId id)`, adding a context parameter, overloading a method, or generating bridge methods from generics can alter how engines match signatures. Java reflection on an interface may see different annotations than reflection on the implementation. Never infer from a method name that all overloads share the same policy.

### 4.4 Changing visibility, static/final methods, and weaving mechanisms

Whether `private`, `final`, `static` methods, constructors, field accesses, self-invocations, or direct calls can be intercepted depends on the engine and attachment mechanism. Interface proxies have different capabilities than bytecode weaving. Never state "AOP always intercepts every call" or "AOP always skips internal methods" without verifying the technology in use.

### 4.5 Converting synchronous to asynchronous

Before refactoring, the method returned a result after completing its work. After refactoring, it returns a `CompletionStage` or publisher almost immediately. Advice around the old call now observes only **returning the task handle**, not task completion.

Consequences include transactions closing before background tasks touch data, metrics reporting success too early, or authorization context missing when callbacks access resources. If a policy must track async lifecycles, explicitly select join points for completion, subscription, terminal signals, and cancellation while managing context propagation.

### 4.6 Changing call paths and bypassing

A class originally called only via a proxy may later be instantiated directly via `new`, or internal code may call `this.operation()`, bypassing the interception point. Tests invoking the implementation directly will not confirm AOP works. Use the actual production entry point and check for possible bypass paths.

## 5. Distinguishing under-coverage from over-selection

Let:

- `R` be the set of join points **required** to have a policy applied.
- `M` be the set of join points **actually selected** by the pointcut at compile time or runtime.

Then:

- **False negative:** elements in `R` but not in `M`. E.g., a write operation missing audit.
- **False positive:** elements in `M` but not in `R`. E.g., a pointcut opening a transaction for a pure data conversion function.
- **On target:** the intersection `R ∩ M`, though advice timing and ordering still require verification.

This can be illustrated as:

~~~text
Required protection R: [submit] [place] [cancel]
Current pointcut M:    [submit] [status] [helper]

Missing:       [place] [cancel]
Over-selected: [status] [helper]
~~~

False positives are harmful too: duplicate measurements, higher CPU usage, logging sensitive data, opening unnecessary transactions, altering exception types, or wrongly rejecting valid features. A very wide pointcut **does not guarantee greater safety** if it alters semantics unexpectedly.

For security policies, never infer sufficient coverage from "no errors in the logs": **advice that never runs will not log that it was skipped**.

## 6. Standalone Java 17+ example: failure from name-based pointcuts

This example uses a **JDK dynamic proxy** to compare a name-based pointcut with an explicit metadata-based pointcut. Both `submit` and `place` are business operations requiring auditing. The name-based pointcut catches only `submit`, so `place` runs without audit; the `@Audited` version selects both via declared metadata.

**File: `PointcutCouplingDemo.java`**

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.function.Predicate;

public class PointcutCouplingDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    public @interface Audited {}

    public interface Orders {
        @Audited
        String submit(String id);

        @Audited
        String place(String id);

        String status(String id);
    }

    public static final class OrdersImpl implements Orders {
        @Override
        public String submit(String id) {
            return "saved " + id;
        }

        @Override
        public String place(String id) {
            return "saved " + id;
        }

        @Override
        public String status(String id) {
            return "status " + id;
        }
    }

    static Orders decorate(Orders target, Predicate<Method> pointcut) {
        InvocationHandler handler = (proxy, method, args) -> {
            if (method.getDeclaringClass() != Object.class
                    && pointcut.test(method)) {
                System.out.println("audit " + method.getName());
            }

            try {
                return method.invoke(target, args);
            } catch (InvocationTargetException ex) {
                // Preserve original business error cause.
                throw ex.getCause();
            }
        };

        return (Orders) Proxy.newProxyInstance(
            Orders.class.getClassLoader(),
            new Class<?>[] { Orders.class },
            handler
        );
    }

    public static void main(String[] args) {
        Orders target = new OrdersImpl();

        Orders byName = decorate(
            target, method -> method.getName().startsWith("submit")
        );
        System.out.println("-- name-based pointcut --");
        System.out.println(byName.submit("A"));
        System.out.println(byName.place("B"));

        Orders byContract = decorate(
            target, method -> method.isAnnotationPresent(Audited.class)
        );
        System.out.println("-- explicit annotation --");
        System.out.println(byContract.submit("C"));
        System.out.println(byContract.place("D"));
        System.out.println(byContract.status("E"));
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac PointcutCouplingDemo.java
java PointcutCouplingDemo
~~~

**Deterministic stdout:**

~~~text
-- name-based pointcut --
audit submit
saved A
saved B
-- explicit annotation --
audit submit
saved C
audit place
saved D
status E
~~~

Reading the output:

1. `byName.submit("A")` prints `audit submit` before `saved A` because the method name matches the prefix.
2. `byName.place("B")` still executes business code and returns `saved B`, yet has no audit; this is **silent loss of implicit behavior** undetectable by inspecting the return value.
3. `byContract.submit("C")` and `byContract.place("D")` both carry `@Audited` on the **interface method**, so the proxy reads the metadata and writes the audit.
4. `status("E")` has no annotation and is not audited under the illustrated policy.

Understand the real value of annotations: **explicit declaration reflects intent**, yet **does not automatically guarantee completeness**. If a new write method is added and `@Audited` is forgotten, the annotation-based version can miss it too. To guarantee every required operation is protected, maintain a canonical policy catalog and coverage verification tests. For access control, "missing annotation" at a protected boundary must lead to **denial or a configuration error**, rather than "allow because no rule was seen."

**Model limitations:** `decorate` builds an interface proxy. It applies advice only to calls routed through that proxy; calling `target.place("B")` directly bypasses advice. Annotations sit on the interface because the `Method` passed by the JDK proxy to the handler describes the interface method. Other AOP mechanisms may read metadata from implementations and follow different inheritance rules. The example prints audits to console for easy verification; production systems need durable audit sinks, failure policies, and data protection.

## 7. Turning hidden coupling into testable contracts

### 7.1 Define a catalog of operations requiring policies

Instead of letting a regex silently decide which tasks are critical, maintain an **operation catalog** or manifest:

~~~yaml
operations:
  orders.submit:
    audit: required
    authorization: order.write
    transaction: required
  orders.place:
    audit: required
    authorization: order.write
    transaction: required
  orders.status:
    audit: optional
    authorization: order.read
    transaction: none
~~~

This is **architectural illustration YAML**, not a configuration file for any specific engine. Each operation has a stable business ID and clear policy requirements. The mapping layer from method signature or annotation to operation ID must be verified, especially across renames/refactors.

The manifest can be checked in startup or build tests to compare:

- Which operations require auditing, authorization, and transactions?
- Which join points does the runtime pointcut currently select?
- Are any operations missed, over-selected, policy-duplicated, or missing mappings?
- Are there newly added methods requiring classification that lack an entry in the manifest?

When any check fails, emit a **verifiable failure** or halt startup for mandatory invariants. Do not merely print a warning and let a security-critical system operate in an ambiguous state.

### 7.2 Semantically rich annotations

Explicit annotations like `@RequiresPermission("order.write")` or `@Audited(category = "order")` are more durable than name prefixes because they bring **intent** closer to business code. Even so:

- Do not treat an annotation as proof the caller is authorized; advice must verify principal, action, resource, and context against trusted data.
- Specify whether annotations go on interfaces, implementations, or both; check inheritance, overloads, generic bridges, and default methods in the actual tool.
- Misplaced annotations or ones unread by the tool can still miss. Coverage tests must exercise real call paths.
- An operation whose semantics shift from "read-only" to "mutating" needs a policy update even if the old annotation remains.
- Multiple annotations interact in order: authorization, retry, transaction, and audit must have an explicit execution contract.

For third-party APIs where annotations cannot be attached, a **typed registry** mapping methods/signatures to policies can work. However, the registry must stay synchronized and pass coverage tests when APIs change.

### 7.3 Explicit policy enforcement boundaries

For operations requiring **safety guarantees**, do not rely solely on an untested dynamic matcher. The architecture can choose:

- A `command boundary` gateway routing every write command through middleware with explicit policies.
- Wrapped resource-access interfaces that never expose raw targets to untrusted callers.
- Permission checks and consistency constraints where data writes, transactions, or resource stores actually execute.
- Build-time weaving paired with pointcut inspection and end-to-end tests; verify the actual join point kinds rather than guessing from technology names.

These options share one goal: **developers modifying code can see the contract to uphold**, and **bypass paths are restricted, detected, or blocked**.

## 8. Governing pointcut changes as behavioral changes

A pointcut configuration change can carry the same impact as modifying business code. Reviews must answer:

| Change Type | Risk | Recommended Verification |
| --- | --- | --- |
| Method rename | Lost match or extra match from prefix | Diff join point set before/after |
| Package move | Lost package-based matcher | Coverage test / operation catalog |
| Adding overload | Matcher includes or skips a signature | Verify exact signature |
| Moving annotation | Metadata unread at runtime | Test annotation resolution on real call path |
| Changing interface/impl | Proxy stops intercepting intended calls | Integration test via production entry point |
| Changing advice order | Metrics, retry, transaction, authorization semantics shift | Test outcome and side-effect ordering contracts |
| Converting to async | Advice exits before work finishes | Test completion, error, cancel, and context propagation |
| Expanding wildcard | Instruments utilities/infra, causes recursion or overhead | Compare selected set and run performance test |
| Changing wiring or direct instantiation | Bypasses advice | Test end-to-end from entry point to resource usage |

If the AOP tool can list matches, export that list in CI and compare against expected sets. Otherwise, write tests running a representative path per operation using a **fake advice/probe** to assert trigger counts, ordering, and join point data. Negative tests are required to prove out-of-scope operations are untouched.

**Unit testing the target directly is insufficient.** It validates core logic, not weaving, proxy wiring, pointcuts, aspect ordering, context, or exception translation. At least one integration test layer must invoke through the real boundary.

## 9. Designing tests specifically for hidden coupling

### 9.1 Coverage invariants

For every operation requiring mandatory auditing:

1. When called via a valid entry point, audit advice must run the exact contracted number of times.
2. When code is renamed or signatures change under the same operation ID, the audit requirement remains intact.
3. Out-of-scope operations do not receive unintended audits.
4. When mandatory bindings are missing, tests or startup must fail rather than silently skip.

For authorization, additionally verify that on denial **the underlying operation does not execute**, denial responses do not leak private data, and every path to sensitive resources is protected.

### 9.2 Ordering and side-effect invariants

For authorization–transaction–retry–audit composition, use probes recording event sequences. For example:

~~~text
auth-check
transaction-begin
business-start
business-end
transaction-commit
audit-record
~~~

This order is **an illustrative contract**, not a universal rule. When aspect order changes, tests must evaluate actual business rules: authorization should run before side effects; audit may need to bind per attempt or per committed outcome depending on requirements; transactions may wrap each attempt or the whole operation. What matters is that tests **assert explicit expectations**.

### 9.3 Bypass invariants

- Instantiate objects via normal wiring and confirm calls are intercepted.
- Attempt direct target references if the architecture makes them possible; tests must detect or restrict access.
- Test self-invocation, callbacks, background jobs, reflection, or alternate APIs if they genuinely exist in the application.
- With multiple classloaders or dynamic proxies, verify the proper interfaces/classes and classloaders apply.
- Test exceptions, cancellations, and early exits: does advice emit missing or duplicate side effects?

### 9.4 During refactoring

Build *refactoring regression* tests: on a test branch, rename a mock method, move a package, add an overload, or convert sync to async, then inspect coverage and control contracts. If the pointcut stops matching, tests must fail explicitly. This helps catch couplings invisible to standard compilers.

## 10. Execution ordering: why coupling easily spawns silent bugs

Suppose the same operation is wrapped by:

~~~text
Authorization -> Retry -> Transaction -> Business
~~~

With retry outside transaction, each attempt can get its own transaction. With transaction outside retry, multiple attempts share a single transaction, altering rollback and locking semantics. With metrics outside retry, it measures overall latency; with metrics inside, it measures each attempt.

Facts that must be stated in architectural documentation:

- Which advice layers may *skip calling* the underlying operation? E.g., authorization denial or cache hit.
- Which advice layers may *re-invoke* the underlying operation? Retries are bounded and valid only when idempotent or side effects are handled.
- Which exceptions are translated? What error types do callers expect?
- Where does a transaction or measurement start and end?
- Do individual attempts and logical requests share the same policy?
- Does changing aspect order require migration analysis and dashboard/test updates?

A system can run "error-free" while reporting wrong numbers after a change: originally metrics counted one logical request, later it counts each retry attempt. This too is a hidden-coupling bug, even without exceptions.

## 11. AOP and asynchronous tasks: where coupling is easily overlooked

When a `process()` method changes from:

~~~java
Result process(Command command);
~~~

to:

~~~java
CompletionStage<Result> process(Command command);
~~~

these signatures are **API illustrations**, not standalone programs. If advice still records success in `after returning`, it only knows the method returned a stage. That stage can fail seconds later.

With an event publisher, the call creating the publisher differs from `subscribe`, each `onNext`, terminal signals, and `cancel`. A method may construct a publisher without running any business logic until a subscriber attaches. Therefore:

- Tracing/metrics must decide whether to measure handle creation, stage completion, or subscription lifecycle.
- Transaction/session/resource contexts must not be assumed to extend automatically across callbacks and different threads.
- Authorization may need re-evaluation when the resource is accessed if permissions can change.
- Advice observing streams must preserve `request(n)`, ordering, errors, and cancellation; never create extra subscriptions or unbounded queues.
- Context held in a `ThreadLocal` on the caller thread does not automatically cross executors; explicit propagation and lifecycle-matched cleanup are required.

No generic advice mechanism automatically guarantees all these semantics. **Switching from sync to async is a contract change** requiring review of pointcuts and lifecycles across related aspects.

## 12. Coupling severity levels and how to respond

| Level | Example | Requirement When Advice Is Missing |
| --- | --- | --- |
| Optional observation | Timing for dashboards | Application may continue; detect missing telemetry via coverage/health |
| Compliance observation | Mandatory write auditing | Must have fail-closed policy or approved compensating control |
| Access control | Subject/action/resource/context checks | Never allow unverified operations |
| Data consistency | Transactions/locks/atomicity | Protect at data boundary or ensure all paths traverse enforcement |
| Load control | Rate limits/concurrency limits | All relevant entry points must share policy, including retries and async |
| Semantics alteration | Caching, retry, exception translation | Test values, side effects, errors, and retry contracts |

Do not apply a single standard like "having logs is good enough" to both mandatory and optional behaviors. Each dependency requires a matching **assurance level**: review, coverage tests, runtime assertions, or supplemental resource-boundary protection.

## 13. Defining metadata and ownership responsibilities precisely

One way to limit coupling is clear division of ownership:

- **Business teams own operation semantics:** whether a command reads, writes, publishes, settles payments, or performs sensitive actions.
- **Platform/AOP teams own execution mechanisms:** pointcuts, wiring, propagation, logging, measurement, and advice composition.
- **Policy/security teams own allow/audit rules:** action, subject/resource, check timing, and exception cases.

Every operation change must be accompanied by a policy-mapping check. Where possible, automate comparison between registered methods and the manifest. Business-stable keys (such as `order.place`) reduce coupling to source structure, though they too must be versioned and never treated as authorization grants.

When changing pointcut configuration, capture **before/after** diffs: matched join point counts, newly added and removed points, advice invocation counts on representative workloads, and performance impact. Even a "one-line regex tweak" warrants serious review if that line selects thousands of execution points.

## 14. How to choose durable pointcuts

No single expression fits every system. Common approaches:

**By name/signature:** fast, minimal annotations, useful for lightweight observation conventions; prone to refactoring drift. Use when tests check match lists and missed matches are non-critical.

**By package/class:** convenient if modules align strictly with policy boundaries; can over-select when modules hold infrastructure or miss matches when classes move.

**By declarative annotation/metadata:** expresses intent near code, reducing name-based confusion; requires checking coverage, annotation placement, inheritance, and semantic shifts.

**By manifest/operation registry:** centralizes policy declarations and enables completeness checks; requires keeping mappings synchronized and resolving conflicts between registry and code.

**By architectural boundary:** middleware or command gateways callers cannot bypass, easy to enforce invariants; may require adjusting module design and raw-target visibility. Combine with data-layer checks when policies demand strong guarantees.

A solid strategy uses **pointcuts to enforce a declared contract**, then uses CI/integration tests to prove every critical path traverses that contract. Genuinely public operations should be permitted via an **explicit** public policy rather than "no match means allowed."

## 15. Common mistakes

**"Code doesn't import the aspect, so the two are independent."** Runtime coupling still exists if missing advice drops auditing, transactions, permissions, or required semantics.

**"Renaming a method compiled fine, so it's safe."** Compilers usually know nothing about dynamic pointcut expressions or join-point selection contracts. Verify coverage after refactoring.

**"Using broad wildcards ensures nothing is missed."** Broad wildcards can capture unintended join points, causing recursion, double counting, overhead, or wrong side effects.

**"Adding an annotation makes it completely safe."** Annotations can be forgotten, placed on the wrong element, decoupled from changing semantics, or missed by the engine. In particular, an annotation demanding permission does not prove the caller is authorized.

**"Unit tests calling the implementation directly already verify AOP."** They usually skip the exact parts needing verification: proxies/weaving, pointcuts, and advice ordering.

**"Around advice ran, so business logic definitely ran once."** Around advice may skip or repeat `proceed` depending on design; verify per-policy semantics.

**"If advice fails, swallowing it so the app keeps running is safe."** Acceptable for optional telemetry per policy; for mandatory authorization or auditing, swallowing opens vulnerabilities.

**"Switching a method to async doesn't affect aspects."** Lifecycle, measured duration, transactions, resources, and context can change drastically when a method merely returns a handle to unfinished work.

**"If two aspects are both correct, any order is fine."** Retry–transaction–audit–metrics can yield completely different results when reordered.

## 16. Workflow for governing coupling

1. **Inventory cross-cutting behaviors:** classify audit, authorization, transactions, retries, metrics, tracing, and which ones are mandatory.
2. **List operations requiring policies:** establish a verifiable source of truth such as explicit annotations/manifests/boundaries.
3. **Measure actually selected join points:** at build/startup or in an integration test; compare against expected sets.
4. **Add negative tests:** prove out-of-scope operations are not erroneously intercepted and operations lacking mandatory bindings are rejected.
5. **Inspect production call paths:** do not call only raw targets; examine self-invocation, factories, callbacks, reflection, and background jobs if present.
6. **Verify ordering and lifecycles:** test retries, exceptions, transactions, cancellations, completions, and async context when relevant.
7. **Review refactors and configuration together:** changing packages/names/signatures, adding overloads, or altering wiring/advice order all require contract updates.
8. **Monitor at runtime:** compare advice invocation counts against actual boundary operations; alert on sudden drops, without treating dashboards as replacements for coverage tests.
9. **Keep protections at critical boundaries:** data, ownership checks, and consistency rules must never rest solely on a bypassable matcher.

## 17. Conclusion

AOP extracts cross-cutting code from business method bodies, yet **does not eliminate coupling** between them. Coupling shifts onto *pointcuts*, attachment mechanisms, execution order, and task lifecycles. When code is renamed, moved, overloaded, invoked differently, or made asynchronous, an aspect can silently lose effect while code still compiles and simple outputs appear valid. Durable design requires **explicit policies, verifiable coverage, tests along real call paths, and supplemental safeguards at high-risk boundaries**.