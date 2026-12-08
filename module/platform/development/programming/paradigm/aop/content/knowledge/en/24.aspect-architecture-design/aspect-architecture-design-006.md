# Module Boundaries and Source-Level Understandability When Using AOP

## 1. Architectural problem: a method's source code does not reflect all runtime behavior

In Aspect-Oriented Programming (*AOP*), a method can look very simple when reading its source code, yet its actual runtime behavior is also shaped by advice attached at corresponding join points. For example, a payment-processing method may contain only business logic, while calling it through an AOP interception point can cause the system to verify permissions, start traces, measure latency, control retries, or record audits.

This organization has clear benefits: multiple features share instrumentation and control mechanisms without duplicating code. At the same time, it raises two architectural questions:

1. **Where do module boundaries lie?** Which module owns the business contract, which owns the AOP mechanism, and which parts are permitted to know another module's internals?
2. **How understandable is behavior from source code?** When reading a method, how many pointcuts, advice definitions, weaving/interception configurations, ordering rules, and actual call paths must a maintainer inspect to know what will happen?

A well-designed AOP application preserves both: separating cross-cutting responsibilities while letting readers trace the **effective execution path**.

## 2. Foundational concepts and how they relate to modules

- **Architectural module:** a unit encapsulating a responsibility, with a public interface, internal implementation parts, and dependency rules. It may be a package, library, independently deployable component, or Java Platform Module System (JPMS) module depending on architecture.
- **Join point:** a point where AOP can intervene, such as a method call or execution. Different AOP mechanisms support different join point kinds.
- **Pointcut:** an expression or rule selecting the join points governed by a policy.
- **Advice:** behavior executed before, after, or around a join point; in around advice, the logic can decide whether to forward to the original operation.
- **Aspect:** a collection of pointcuts and advice describing a cross-cutting concern.
- **Weaving/interception:** the mechanism connecting advice to matching join points, via proxies, build/load-time bytecode transformation, or other means.

**Modules and aspects do not slice along the same axis.** A business module may own order placement. An observability module owns tracing logic shared across modules; an access-policy module may enforce cross-cutting checks. However, applying an aspect in many places does not make it the owner of every module's business rules.

### Boundaries to protect

| Boundary | Should Contain | Should Not Automatically Pull In |
| --- | --- | --- |
| Business module API/contract | Parameter types, return values, intentional errors, operation meaning | Internal measurement/collector details |
| Internal implementation | Algorithms, business invariants, data access | Public entry hooks added solely for pointcuts to spot |
| AOP policy module | Advice, pointcuts, metric/trace or shared check mechanics | Unverified domain rules and private data from every module |
| Composition root | Aspect registration, scope/order config, wiring gateways | Uncontrolled scattered business logic |
| Tests/observability | Evidence for direct calls and advice-wrapped calls | Assumptions that reading the method body alone suffices |

A module boundary is a contract defining what is exposed, what is hidden, and who is responsible when behavior changes.

## 3. Difference between visible call flow and effective call flow

Suppose you read:

~~~java
public String charge(int amount) {
    return ledger.recordCharge(amount);
}
~~~

This snippet tells you only what happens **inside the method body**, which is insufficient to conclude what happens under AOP. If the composition root wires permission-checking advice inside tracing advice, the execution flow can be:

~~~text
caller
  |
  v
Tracing advice: enter
  |
  v
Authorization advice: check permission
  |                           |
  | allow                     | deny
  v                           v
Charge method                 throw SecurityException
  |                           |
  v                           |
Authorization advice: return  |
  |                           |
  +------------+--------------+
               v
Tracing advice: success/error
               |
               v
caller receives result/exception
~~~

If wired in reverse order, permission denial can happen **before tracing even starts**. Either design can be valid under different contracts, yet a reader cannot deduce it from `charge()`'s body alone.

A practical statement:

> Observable behavior depends on the method body, which advice layers actually apply, their order, the interception mechanism, deployment configuration, and the call path.

This does not mean every system needs lengthy prose detailing every runtime step. Readers need just enough clarity to **locate where behaviors originate** and verify hypotheses through tests.

## 4. Principles so AOP does not break module boundaries

### 4.1. Depend on stable contracts, not internal details

Pointcuts tied to internal class names, package hierarchies, or specific private methods can break during module refactors. If a policy truly applies to all calls across a business gateway, prefer expressing public boundaries and testable selection rules.

For example, "measure every call through the `PaymentOperations` gateway" describes a clearer boundary than "measure every method whose name contains `process` in an arbitrary package." Still, specifics depend on the weaving mechanism: interface-based dynamic proxies intercept only calls passing through the proxy.

### 4.2. Business modules retain business invariants

Checking balances, limits, order states, permissions on concrete resources, emitting domain events, and ensuring transactional consistency belong to the business contract. A generic permission-checking aspect can be reused, yet the aspect must not infer "operation succeeded means payment settled" unless the business contract confirms it.

Similarly, access-audit advice differs from emitting reliable business events: the two record kinds have different lifecycles and triggering conditions.

### 4.3. AOP modules provide bounded mechanisms

A good aspect has a well-defined scope: what data it receives, when it runs, whether it can block or alter results, and how errors inside the aspect are handled. Commonly suitable shared responsibilities include:

- Traces and correlation IDs at selected boundaries.
- Duration/invocation counts and technical status.
- Generic permission checks per explicit policy.
- Timeout/retry mechanisms for operations proven safe to repeat with a clear contract.
- Caching for operations with reusable results keyed safely with context.

If one aspect measures latency, manages transactions, authorizes per-object access, and mutates business payloads, responsibility boundaries have blurred. Whenever a policy carries business impact, identify its owner and dedicated testing approach.

### 4.4. The composition root reveals how modules connect

The composition root is the clearest place to see which modules carry which advice, configured ordering, and activation conditions. This may use declarative configuration, explicit decorators, or weaving registration depending on platform.

A useful rule: decisions at the composition root must be **searchable, cross-checkable, and testable**. Never force maintainers to infer behavior from uncontrolled implicit rules scattered across dozens of modules.

## 5. Java 17 example: separating business logic from two advice layers

This example uses Java dynamic proxies to illustrate interception at an interface boundary. It runs on standard JDK without external AOP libraries. The business component records a simulated charge; one proxy checks permissions while another writes technical traces. The composition root makes application order explicit.

Although placed in one file for ease of execution, the types represent pieces that could live across distinct modules.

Create file **ModularAopDemo.java**:

~~~java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;

public class ModularAopDemo {
    record RequestContext(String subject, Set<String> permissions) {
        RequestContext {
            Objects.requireNonNull(subject);
            permissions = Set.copyOf(permissions);
        }
    }

    interface PaymentOperations {
        String charge(RequestContext context, int amount);
    }

    // Business responsibility: process a valid charge.
    static final class PaymentCore implements PaymentOperations {
        final AtomicInteger charges = new AtomicInteger();

        @Override
        public String charge(RequestContext context, int amount) {
            if (amount <= 0) {
                throw new IllegalArgumentException("amount must be positive");
            }
            charges.incrementAndGet();
            System.out.println("core:charge");
            return "receipt-" + amount;
        }
    }

    static Object invokeTarget(
            Object target, Method method, Object[] args) throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException ex) {
            throw ex.getCause();
        }
    }

    static PaymentOperations proxy(InvocationHandler handler) {
        return (PaymentOperations) Proxy.newProxyInstance(
                PaymentOperations.class.getClassLoader(),
                new Class<?>[] { PaymentOperations.class },
                handler
        );
    }

    // Generic permission-enforcement advice.
    static PaymentOperations authorize(PaymentOperations target) {
        return proxy((instance, method, args) -> {
            RequestContext context = (RequestContext) args[0];
            if (context == null
                    || !context.permissions().contains("CHARGE")) {
                throw new SecurityException("forbidden");
            }
            return invokeTarget(target, method, args);
        });
    }

    // Technical observation advice, makes no business decisions.
    static PaymentOperations trace(PaymentOperations target) {
        return proxy((instance, method, args) -> {
            System.out.println("trace:start");
            try {
                Object result = invokeTarget(target, method, args);
                System.out.println("trace:success");
                return result;
            } catch (Throwable failure) {
                System.out.println(
                        "trace:error=" + failure.getClass().getSimpleName());
                throw failure;
            }
        });
    }

    public static void main(String[] args) {
        PaymentCore core = new PaymentCore();

        // Composition root: tracing wraps authorization.
        PaymentOperations secured = authorize(core);
        PaymentOperations exposed = trace(secured);

        RequestContext allowed = new RequestContext(
                "alice", Set.of("CHARGE"));
        RequestContext denied = new RequestContext(
                "bob", Set.of());

        System.out.println(
                "allowed=" + exposed.charge(allowed, 100));

        try {
            exposed.charge(denied, 200);
        } catch (SecurityException ex) {
            System.out.println("denied=" + ex.getMessage());
        }

        System.out.println("coreCalls=" + core.charges.get());
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 ModularAopDemo.java
java ModularAopDemo
~~~

**Stdout in exact order:**

~~~text
trace:start
core:charge
trace:success
allowed=receipt-100
trace:start
trace:error=SecurityException
denied=forbidden
coreCalls=1
~~~

Explanation:

1. The valid call passes through `trace`, then `authorize`, and finally reaches `PaymentCore`. The core method executes once and returns `receipt-100`.
2. The unauthorized call still traverses outer `trace`, then is rejected by `authorize`. `PaymentCore` never runs for this request.
3. Because tracing wraps authorization, the system records the denied attempt too. Swapping to `authorize(trace(core))` means denied attempts bypass `trace`. This is a **behavioral difference caused solely by advice ordering**, with zero changes inside `PaymentCore`.
4. If another component holds a direct reference to `core` and calls `core.charge(...)`, both proxies are bypassed. The composition root must expose only the protected gateway outside trust boundaries.

**Illustration limits:** `RequestContext` is passed as a parameter to reproduce scenarios cleanly. In real systems, subject and permissions must originate from authenticated identities and trusted authorization sources, never caller-asserted values. `PaymentCore` omits real payments, transactions, idempotency, or resource protection. The mechanism shown is an interface dynamic proxy; join point scope in other weaving engines can be broader or entirely different.

### What the source shows and does not show

Reading `PaymentCore` alone shows pure business logic, the `amount > 0` check, and incrementing the charge counter. To know whether unauthorized calls are rejected or traced, you must read **`authorize()`**, **`trace()`**, and **`main()`**. To verify whether a specific call path actually hits advice, inspect which instance is handed to the caller and test that call path.

This illustrates the understandability goal: developers can trace from the public gateway to the composition root, through the advice chain, and into the core implementation without guessing at hidden hooks.

## 6. How can AOP create hidden architectural coupling?

### 6.1. Overly broad pointcuts

Suppose a rule matches every method prefixed with `save` across the whole application. When another module adds `saveDraft()` with new semantics, advice can silently apply to it without the author's knowledge. If advice merely records lightweight metrics, the impact may be noise and overhead. If advice retries, writes mandatory audits, or blocks permissions, consequences are far worse.

Package changes, method renames, or visibility changes can likewise break pointcut matches silently. Define the **intended scope** and test the matched join point set.

### 6.2. Aspects inspecting internals of multiple modules

Advice using reflection to read private fields, guessing user IDs from argument positions, or calling internal repositories directly couples itself to implementation details. Valid module refactors can break the aspect.

Expose public contracts instead: operation names, context metadata, policy interfaces, or adapters agreed upon by module owners. When declaring pointcuts via annotations, define annotation semantics clearly and avoid creating dependency cycles between domain modules and mechanism libraries unnecessarily.

### 6.3. Business modules depending back on aspects

Business code that always requires recording "transaction committed" yet relies solely on an optional or bypassable advice layer is fragile. Mandatory invariants and effects belong in business/transaction contracts; aspects should implement cross-cutting policies per verified design.

Likewise, never let tracing determine business success when logs fail; a failing observability collector should not break business return values by default.

### 6.4. Too many interception mechanisms at one point

When authorization, caching, retries, transactions, tracing, and exception mapping all wrap one join point, valid permutations grow rapidly. No order is "always right" for every system. Identify semantic dependencies such as:

- Access permissions must be checked before cached data can be disclosed.
- Retries are safe only for idempotent calls or calls with deduplication design.
- Tracing outside vs. inside retry determines whether a logical operation or each attempt is counted.
- Transaction start/commit timing determines which advice layers observe true success.
- Exception translation can change the error types seen by outer advice layers.

Document the ordering and rationale whenever interactions carry business or security consequences.

## 7. When does source become easier vs. harder to understand?

### Understandability improves when

- Public gateways clearly describe inputs, outcomes, and expected errors.
- Core modules focus on domain logic instead of mixing logging and metrics into every class.
- Each aspect has one nameable responsibility, bounded pointcut scope, and tests.
- Activation rules and ordering are explicit at the composition root or equivalent registry.
- Traces/logs provide consistent operation identity across modules without leaking sensitive data.
- Flow diagrams and documentation note paths that are unwoven or bypass proxies.
- Integration tests run against actual wired compositions rather than invoking core classes directly.

### Understandability degrades when

- Readers must open dozens of aspects to know whether a method even executes.
- Pointcuts match vague name/package patterns so adding new code accidentally shifts behavior.
- Advice silently alters results, swallows errors, or retries operations with side effects.
- Aspect order is determined by hard-to-find or untested configuration.
- Method signatures/return values are altered by proxies outside contract.
- Context mechanisms rely on hidden global state without propagating properly across async.
- Two modules abuse each other's internals to drive advice decisions.

A practical principle is **keep core code clear while keeping interception paths discoverable**. Never trade saving a few lines of boilerplate for a policy web where nobody can trace execution flow.

## 8. Traceability: from source code to runtime behavior

When investigating "why did method A fail before executing?", maintainers need a consistent lookup path:

1. **Locate the public gateway:** the interface or API describing the operation, inputs, and errors.
2. **Locate the composition site:** which implementation and proxies/advice construct the exposed gateway?
3. **Locate the pointcut:** does the join point under inspection match? Are there configuration conditions or annotations?
4. **Determine advice order:** which layer wraps outside, which wraps inside, and how do errors propagate on failure?
5. **Check permission/data sources:** what metadata, `ThreadLocal`, parameters, or state does advice read; is that data trustworthy?
6. **Trace proceed/invoke:** when is core execution skipped, repeated, or its result transformed?
7. **Verify with tests/traces:** run the real call path to confirm outcomes, errors, and behavior with aspects toggled.

An **interception map** table by module can help:

| Gateway or Operation Group | Applied Aspects | Meaningful Order | Conditions to Verify |
| --- | --- | --- | --- |
| Charge operations | Trace, authorization | Trace wraps outside authorization | DENY skips core; DENY is traced |
| Read-only queries | Authorization, cache, metrics | Permissions enforced before disclosing data | No data leaks on cache hit |
| Outbound call with retry | Trace, retry, timeout | Per-request scope vs. per-attempt scope | Idempotency and time bounds |
| Event publishing | Metrics, exception handling | Observe send attempt vs. delivery status | Do not confuse attempt with domain event |

This table is illustrative architectural documentation, **not a default specification** for every project. Keep it near composition configuration and update it whenever pointcuts or order change; better yet, verify invariants automatically in tests.

## 9. Modules in Java: packages, interfaces, and JPMS

In Java, "module" can mean an architectural component or a JPMS module declared via `module-info.java`. They relate closely yet are not identical:

- Packages organize code and enforce visibility-based access control.
- Interfaces and public types define dependency contracts.
- JPMS declares `requires`, `exports`, and `opens`, controlling module readability, API accessibility, and runtime reflection permissions.
- One architectural module may span multiple packages/JPMS modules; conversely, a single JPMS module can hold multiple responsibilities if poorly designed.

If AOP uses reflection or proxies, `exports`/`opens` scope and type accessibility affect interceptability. **Never open entire internal packages merely for a pointcut's convenience.** Design explicit integration APIs and grant minimal access required by the chosen mechanism.

Not every private method, constructor, or internal call can be intercepted simply because AOP is enabled. Those limits depend on the weaving technology; verify against tool docs and test real call paths.

## 10. Self-invocation and paths bypassing the AOP mechanism

With proxy-based interception, external calls through the proxy hit advice. However, a method inside the implementation calling another method on the same object (self-invocation) may skip the proxy.

Model illustration:

~~~text
caller -> proxy -> Service.publicMethod()
                       |
                       v
                  this.internalMethod()
                       |
                 (bypasses proxy)
~~~

If a security or transaction policy sits only on `internalMethod()`'s interceptor, internal calls inside the same instance can skip it. Bytecode weaving at execution join points can have different coverage; never generalize proxy self-invocation limits to every AOP mechanism.

Solutions depend on responsibility: place enforcement at trusted gateways that every protected path traverses, extract collaborators behind properly wrapped interfaces, or use verified weaving strategies. For mandatory business invariants, never place full safety inside advice bypassable by another valid call path.

## 11. Distinguishing cross-cutting concerns from core business logic

Not all logic appearing in multiple places belongs in an aspect.

**Suitable mechanisms** are usually uniform: timing groups of calls, creating spans, attaching correlation IDs, generic permission checks per explicit policy, recording cache statistics.

**Rules belonging to the domain** usually involve meaning: whether a payment is valid, whether an order transitioned state, whether inventory allows booking, in what states a user may edit a resource, which domain events must be emitted.

A design test: if the aspect is disabled, does the domain algorithm still compute the right contracted result? For telemetry-only advice, the answer is usually yes. For mandatory security or transaction aspects, disabling breaks invariants; treat those as **mandatory execution-boundary components** with tests and fail-closed config rather than hidden toggles.

Never use "putting it in an aspect" to dodge assigning rule ownership. Implementation mechanism is only part of the architectural decision; policy correctness and ownership still require accountable owners.

## 12. Advice ordering, exceptions, and return behavior

Advice can alter much more than logs:

- **Before advice** can reject calls before core logic executes.
- **Around advice** can skip, repeat, or mutate results from the core operation.
- **After-returning** sees only normal returns at the selected join point; it does not prove a transaction committed elsewhere.
- **After-throwing** sees exceptions crossing the boundary; not all asynchronous errors occurring after method return appear here.
- **After/finally** runs on both success and failure paths, yet new errors from observation code can mask the original error if poorly handled.

If a method returns `CompletionStage`/`Future`, returning from the task-submitting method only proves a handle was returned, not that async work finished. An aspect measuring purely around `proceed` may report latencies far smaller than final completion latency. When completion observation is required, attach callbacks or instrument completion sites while clarifying error/cancellation states.

This is a prime example of source understandability: a method appearing to "return a result" may actually only have finished **dispatching work**. Contract docs and metric names must make the measured boundary explicit.

## 13. Testing module boundaries and behavioral understandability

Maintain separate test layers serving distinct goals:

### Testing core logic

Call implementations directly to verify domain invariants without advice interference—e.g., invalid amounts are rejected and create no charges. This **does not** prove the gateway is protected by AOP.

### Testing the real advice chain

Initialize the real composition root or weaving config and assert:

1. Authorized calls traverse advice in intended order and hit core logic the exact expected number of times.
2. Denied calls never enter core logic and throw contracted errors.
3. Telemetry advice preserves original return values and exceptions.
4. Toggling optional observation does not change business outcomes.
5. Points outside the pointcut remain untouched.
6. Self-invocation, direct calls, and async paths behave within mechanism bounds.

### Architectural tests

Verify dependency directions and ownership: e.g., domain modules do not import observability collectors, AOP modules do not invoke internal repository classes directly, exposed APIs remain minimal, and pointcut lists apply to intended gateways.

For security and transaction policies, run integration tests over real paths. Mocking or calling core classes directly bypasses proxies and yields misleading green tests.

## 14. Common mistakes and fixes

| Mistake | Why It Hurts Understandability or Architecture | Fix |
| --- | --- | --- |
| Reading method body and assuming it is complete runtime behavior | Hides advice and composition | Trace gateway, pointcut, order, real call paths |
| Pointcut spanning an overly broad namespace | New modules inherit legacy policies accidentally | Select meaningful boundaries; test match sets |
| Advice using reflection to read many private fields | Couples tightly to internal details | Expose minimal metadata/contracts |
| Multiple aspects mutating the same return value | Outcome depends on fragile ordering | Clarify owners and ordering; minimize mutations |
| Retrying every method in advice | Can repeat non-idempotent actions | Retry only with explicit contracts and policies |
| Tracing or caching hiding permission checks | Can leak data or miss audits | Verify order and security boundaries |
| Treating normal return as commit/domain event | Wrong signals on rollback or ongoing async work | Observe exact business milestones |
| Protecting only via proxy while callers hold core reference | Direct path bypasses advice | Composition root exposes only protected gateways |
| Testing core code without testing aspect wiring | Tests pass despite missing runtime policies | Test composition and real execution paths |
| Enabling aspects via obscure config | Hard to reproduce behavior across environments | Centralize configuration and surface active status |

## 15. Checklist for keeping AOP useful and maintainable

1. Identify public contracts and owners for each module.
2. Document why cross-cutting concerns must apply across multiple gateways.
3. Keep domain logic, invariants, and business events under proper ownership.
4. Define pointcuts using stable criteria and verify matched join point sets.
5. Restrict internal data aspects may read or write.
6. Centralize advice registration and ordering; document rationale for critical orders.
7. Protect all call paths needing enforcement, including direct calls, self-invocation, and async.
8. State clearly when advice may block, retry, cache, or alter returns/exceptions.
9. Give readers a clear trail from public APIs to core code and active aspects.
10. Test pure domain logic, AOP-wired compositions, and architectural boundaries together.
11. Measure advice overhead and avoid heavy logging/metrics on hot paths.
12. Re-evaluate pointcuts and AOP policies when refactoring APIs, moving packages, changing transactions, or adding modules.

**Conclusion:** AOP keeps business code concise and increases reuse of cross-cutting mechanisms, yet introduces a layer of behavior not immediately obvious when reading method bodies. Sound architecture places aspects at clear boundaries, preserves domain ownership, surfaces composition and ordering, and backs runtime behavior with tests. Done right, modularity and source understandability reinforce one another instead of colliding.