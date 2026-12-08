# Separating Independent Aspects from Aspects Requiring Coordination in AOP

When a program uses multiple **aspects** in **Aspect-Oriented Programming (AOP)**, the architectural question is not merely “which aspect runs first?”. You must distinguish **aspects that can operate independently** from **aspects that require a coordination contract** to preserve business semantics, security, resource lifecycles, and call outcomes.

An aspect counting call invocations can be **independent in data and purpose** from a tracing aspect. Meanwhile, an auditing aspect designed to record only *authenticated transactions* may need to receive authentication results from another aspect. Without an explicit contract, swapping order, toggling aspects individually, or handling exceptions can lose audit events, emit inaccurate records, or cause the program to return unreliable results.

**Main idea:** “Separating independent aspects” means minimizing **unnecessary** dependencies, not claiming every aspect can be reordered without changing anything. “Requiring coordination” means turning **genuinely mandatory** dependencies into an explicit, tested, lifecycle-controlled contract—not letting aspects secretly read/write the same global variable.

This lesson explains foundational and advanced AOP in general. AOP technologies vary in join points, pointcuts, precedence, `proceed`, bindings, and use of weaving vs proxies; the Java 17 example builds an **interceptor chain via a JDK dynamic proxy** to clarify design principles, without assuming every weaver behaves like that proxy.

## 1. Learning objectives

After this lesson, you can:

1. Identify aspects **independent in policy/data** versus aspects with **ordering, outcome, state, or lifecycle dependencies**.
2. Distinguish **order commutativity** from **module independence** and **absence of business-level coordination**.
3. Write contracts for before–after relations, execution preconditions, authority to alter inputs/results, and errors.
4. Build a **directed dependency graph** to validate precedence instead of relying on accidental order.
5. Design **per-invocation** context or explicit coordination interfaces, avoiding uncleaned global fields / `ThreadLocal`s.
6. Analyze interactions among logging, metrics, authorization, caching, retry, transactions, auditing, and resources.
7. Know when to separate aspects, when to introduce a shared coordinator, or when to merge two policies with tight invariants.
8. Write and run a Java 17 example proving a coordination contract with invocation state, while testing controlled failure on misordering.
9. Test across success, denial, error, short-circuit, retry, bypass, and concurrency paths.

## 2. Foundational concepts

| Term | Role |
| --- | --- |
| **Join point** | Point in the AOP model where interception is possible, such as method execution when supported |
| **Pointcut** | Condition selecting which join points apply |
| **Advice** | Behavior before, after, around, or on error paths of a join point |
| **Aspect** | Encapsulation of a cross-cutting policy and its related advices/pointcuts |
| **Weaving/composition** | Combining aspects with the program via compiler, bytecode, or appropriate call/proxy paths |
| **Precedence/order** | Meaningful ordering when multiple aspects apply to the same point |
| **Invocation context** | Data for a single call: method, arguments, target, metadata, and state if provided by the mechanism |
| **Proceed/next** | Continues to the inner portion of the chain if permitted by advice type/tool |
| **Short circuit** | Advice returns a result or throws without forwarding to the rest |
| **Contract/invariant** | Rule that must remain true even if order or implementation components change |

A **correct pointcut** only proves the point matches the filter; it does not prove ordering or that **the actual call path passes through the interception mechanism**. With proxies, callers holding direct target references can bypass them; with bytecode weaving, coverage depends on point kinds and processed classes.

## 3. Independence has multiple dimensions

Do not treat “independent” as a single Boolean attribute. An aspect can be independent along one dimension yet dependent along another.

| Evaluation dimension | Question | Example |
| --- | --- | --- |
| **Policy** | Does the aspect have its own purpose without knowing other aspects' logic? | Call counter |
| **Data** | Does it need to read facts produced by another aspect? | Audit requiring authentication outcome |
| **Ordering** | Does swapping two aspects preserve required invariants? | Timer measuring total request vs per attempt |
| **Control flow** | Can one aspect prevent another from running? | Cache returning early before authorization |
| **Errors** | Does the aspect replace exceptions or turn errors into fallbacks? | Retry or exception mapper |
| **Lifecycle** | Does the aspect share resources/scopes with another aspect? | Transaction and resource cleanup |
| **Deployment** | Can it be toggled, versioned, configured, and tested separately? | Auxiliary metrics |
| **Safety** | If one aspect is missing, does the system still satisfy critical invariants? | Access control, mandatory auditing |

**An aspect can be source-code independent yet not freely reorderable.** For example, Timing does not call Retry directly and vice versa, yet `Timing(Retry(Target))` can measure **the entire retry sequence**, whereas `Retry(Timing(Target))` can measure **each attempt**. Both can be independent modules; metric meaning depends on position.

Therefore, before classifying, write down the **unit of observation** (*logical request*, *attempt*, *committed effect*) and **business invariants**.

## 4. Independent aspects: typical characteristics

An aspect is easy to separate independently when:

- It owns a clear single goal, e.g., recording a call-count metric, without controlling business logic.
- It uses data **available at the join point** or a stable shared contract, rather than reading private fields of another aspect.
- It does not mutate arguments, call `proceed` multiple times, or arbitrarily alter return values or exceptions.
- If removed, core business logic remains right per requirements; if the policy is mandatory, another mechanism guarantees that requirement.
- It does not retain request/target objects alive beyond actual need.
- It can be tested against its own input/output contract.
- It publishes its exact **measurement scope**: calls entering proxy, calls matching pointcut, attempts, or committed effects.

For example, a **counter** counting calls to a pointcut may not need Trace's contents. However, placed inside Authorization, it does not count requests rejected **before** Authorization; thus placement remains part of the metric's contract.

### 4.1. “Observation-only” can still break a program

A logging advice can throw when an argument's `toString()` fails, block threads on I/O, or accidentally log sensitive data. A timer can retain request objects in a static list and leak memory. If observation logic is designed not to impact business logic, establish policies for **observer mechanism failures** and retained data volume.

“Independent observer” does not equal “automatically harmless”.

### 4.2. Example of an independent relationship

```text
Caller
  |
  v
Trace (establishes correlation ID)
  |
  v
Counter (counts calls)
  |
  v
Target
```

If Trace does not depend on Counter, Counter does not depend on Trace, and both forward once, they can generally evolve separately. Yet if Counter is required to count only **successful target executions**, it must be placed or designed to match that definition of success. *Implementation* independence does not replace documenting **measurement conditions**.

## 5. Aspects requiring coordination: warning signs

A coordination relationship exists whenever at least one of these holds:

1. **Mandatory order dependency:** policy B is valid only after A performs a check or opens a scope.
2. **Data dependency:** B must consume a result from A, e.g., verified identity or transaction identifier.
3. **State dependency:** B needs to know whether an operation is prepared, committed, or rolled back.
4. **Lifecycle dependency:** A opens a resource that B must use/close within the proper scope.
5. **Error-flow dependency:** A decides retry/fallback, and B must observe final outcome or individual attempts.
6. **Coverage dependency:** A must ensure permission checks precede every path to sensitive operations; B must not be placed where it bypasses that policy.
7. **Atomicity dependency:** two actions must stay consistent inside a transaction or explicit protocol, not relying solely on callback order.

An intentional example: **Authorization** places a verified marker into the call's context; **CommittedAudit** records “authorized and produced effect” only if that marker exists and target returns a commit confirmation. Those two aspects must coordinate under an **architecturally designed contract**—not because all audits in AOP must inherently depend on authorization.

### 5.1. Real dependencies vs dependencies caused by poor code

Two aspects may “require coordination” merely because both read/write a static boolean like `lastAuthorized`. That is an **accidental and dangerous dependency**: two concurrent requests race on the same field.

Instead of treating a static field as a contract:

- Put data in a **per-invocation** context object;
- Define who creates it, who reads it, validity conditions, and lifetime;
- Grant update rights only to the designated component;
- If data is mandatory, **fail closed** when context is missing or misconfigured;
- Test concurrency and paths outside aspect coverage.

Better yet, when two policies must always succeed/fail together, consider a single **coordination unit** rather than two implicitly coupled interceptors.

## 6. Precedence: order is a contract, not decoration

In an around-advice chain, a structure:

```text
Outer(Inner(Target))
```

typically runs in this sequence:

```text
Outer before
    Inner before
        Target
    Inner after / catch / finally
Outer after / catch / finally
```

If Outer does not call `proceed`, neither Inner nor Target may run. If Outer retries by calling next multiple times, Inner and Target can execute repeatedly. Some technologies restrict call counts or `proceed` semantics, so do not assume every AOP model supports retry that way.

### 6.1. Directed dependency relations

Suppose a business requirement specifies:

```text
Authorize before running operation
Transaction scope surrounds operation
CommittedAudit logs only after knowing effect committed
```

We can model the constraints:

```text
Authorization -> Operation (must authorize before sensitive effect)
Transaction  -> Operation (must establish transaction scope)
CommitResult -> CommittedAudit (must have confirmed outcome)
```

Arrows describe **semantic dependencies**, not a single universal linear order across all AOP tools. In an around chain, “A wraps outside B” means A runs its `before` prior to B, yet A's `after` runs **after** B's `after`. Examine **exact placement across before/proceed/after**, not merely a list of names.

### 6.2. When is a DAG needed?

With many constraints like `A before B`, `B before C`, and `A before D`, represent them as a **directed acyclic graph (DAG)** and verify a valid ordering. When a cycle like `A must finish before B` and `B must finish before A` appears in the same phase, the design may be contradictory.

Never resolve it by picking arbitrary precedence: you may need to split **prepare** and **finalize**, emit an immutable result, or merge behaviors inside a coordinator.

### 6.3. Example table of dependency levels

| Aspect pair | Relationship to examine | Freely swappable? |
| --- | --- | --- |
| Trace and simple Counter | State-independent, both observe calls | Usually yes for business logic, though log/count/timing details may differ |
| Authorization and Cache | Cache can short-circuit inner permissions | No if every cache hit must be authorized |
| Retry and Metrics | Per request or per attempt | Only if metric contract permits |
| Retry and Transaction | Separate transaction per attempt or shared | Depends on transaction state and retry conditions |
| Transaction and CommitAudit | When commit evidence exists | Must coordinate per commit contract |
| Validation and Normalization | Does normalization change validated data? | Needs rules on canonical input |
| Redaction and Logging | Sensitive raw data must not be logged | Must coordinate data-protection policy |
| Rate-limit and Retry | Does retry consume quota per attempt? | Define the rate-limited unit |
| Cache and Business Operation | Can return early instead of executing effect | Valid only for operations permitting short-circuiting |

Another key point: **coordination does not necessarily mean source-code dependency**. Two aspects need not import each other yet must obey a contract on precedence and data.

## 7. Where should coordination data flow?

Options, from explicit to error-prone:

### 7.1. Result or exception of the inner chain

An around advice can observe `proceed`'s `result`, or `Throwable` if the call throws. This is a **natural coordination channel** when required info lives in the target method's contract.

However, “method returned normally” **does not equal business committed**. A `Result.failure(...)` can still be a normal return; returning `CompletableFuture` does not mean work finished. Audit must understand real business state, not guess from an after-returning branch.

### 7.2. Invocation-scoped context

When two interceptors need intermediate data, use a per-call context:

```text
context {
    requestId
    authorizationDecision
    operationStatus
    attemptNumber
}
```

This is a **data model**, not a standard AOP API. Define **who populates it, who reads it, default values, valid phases, and cleanup timing**. An untyped `String → Object` map invites name collisions and bad casts; for important contracts use explicit types and restrict write access.

A request context must not be treated as a “trusted vault” merely because of an `authorized=true` flag; trust **the authentication source** and every path reaching effects.

### 7.3. Coordination service or interface

If two aspects need a strict protocol, extract an explicit interface, e.g.:

```text
Decision authorize(Command)
Receipt executeAuthorized(Decision, Command)
void recordConfirmed(Receipt)
```

This is **contract pseudocode**, not standalone Java. A coordinator orchestrates order, checks invariants, and passes verified facts between steps.

A coordinator is often easier to test when dependencies are deep, rollbacks numerous, and security/audit obligations strict. Use AOP to organize cross-cutting behavior, yet **never hide core business workflows inside hard-to-see interceptor orderings**.

### 7.4. Events with clear identity and status

A pair of aspects can coordinate via events like `Authorized`, `Committed`, or `Failed` if events truly represent reliable state. However, async publishing can redeliver, lose feedback, or arrive out of order in distributed models.

When guarantees matter, define delivery, idempotency, retention, and reconciliation. Do not assume two advices publishing and consuming an event form an atomic transaction.

## 8. Java 17 example: independent Trace/Metrics, coordinated Authorization/Audit

The program below constructs a manual **interceptor chain** with a JDK dynamic proxy:

- **Trace** records before/after/error and knows nothing of Authorization, Audit, or Metrics internals.
- **Metrics** counts proxy entries to `place`, needing no separate result from other aspects.
- **Authorization** checks a simple token and sets a verified flag in **per-call** state.
- **CommittedAudit** requires the verified state **before** letting the chain continue, then prints the event only with the `Receipt` returned by target.
- A misconfiguration placing **Audit before Authorization** is explicitly rejected rather than running silently.
- Direct calls to target illustrate **proxy bypass**: this is why real access controls must be enforced at trusted boundaries rather than relying solely on a bypassable proxy.

**Limitations:** The example assumes target produces `Receipt` only once a simple in-memory operation completes; it **does not** implement database transactions, durable auditing, or production security. Token `"allow"` is educational data, not real authentication. Never use this sample for financial services without adding business contracts, boundary authentication, and proper state persistence.

Save the entire program to `AspectCoordinationDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

public class AspectCoordinationDemo {
    record Receipt(String id, int commitNumber) {}

    interface OrderPort {
        Receipt place(String token, String id);
        String inspect(String id);
    }

    static final class OrderService implements OrderPort {
        private final AtomicInteger commits = new AtomicInteger();

        @Override
        public Receipt place(String token, String id) {
            int n = commits.incrementAndGet();
            System.out.println("TARGET committed " + id + "#" + n);
            return new Receipt(id, n);
        }

        @Override
        public String inspect(String id) {
            return "VIEW:" + id;
        }

        int commitCount() {
            return commits.get();
        }
    }

    static final class State {
        boolean authorized;
    }

    @FunctionalInterface
    interface Terminal {
        Object call() throws Throwable;
    }

    @FunctionalInterface
    interface Interceptor {
        Object around(Invocation invocation) throws Throwable;
    }

    static final class Invocation {
        final Method method;
        final Object[] args;
        final State state;
        final List<Interceptor> chain;
        final int position;
        final Terminal terminal;

        Invocation(Method method, Object[] args, State state,
                   List<Interceptor> chain, int position,
                   Terminal terminal) {
            this.method = method;
            this.args = args;
            this.state = state;
            this.chain = chain;
            this.position = position;
            this.terminal = terminal;
        }

        Object proceed() throws Throwable {
            if (position == chain.size()) {
                return terminal.call();
            }
            Interceptor next = chain.get(position);
            Invocation remainder = new Invocation(
                    method, args, state, chain, position + 1, terminal);
            return next.around(remainder);
        }
    }

    static final class Trace implements Interceptor {
        @Override
        public Object around(Invocation invocation) throws Throwable {
            System.out.println("TRACE enter place");
            try {
                Object result = invocation.proceed();
                System.out.println("TRACE return");
                return result;
            } catch (Throwable error) {
                System.out.println("TRACE error "
                        + error.getClass().getSimpleName());
                throw error;
            } finally {
                System.out.println("TRACE finally");
            }
        }
    }

    static final class Metrics implements Interceptor {
        private final AtomicInteger attempts = new AtomicInteger();

        @Override
        public Object around(Invocation invocation) throws Throwable {
            System.out.println("METRIC attempt=" + attempts.incrementAndGet());
            return invocation.proceed();
        }

        int count() {
            return attempts.get();
        }
    }

    static final class Authorization implements Interceptor {
        @Override
        public Object around(Invocation invocation) throws Throwable {
            if (!"allow".equals(invocation.args[0])) {
                System.out.println("AUTH denied");
                throw new SecurityException("denied");
            }
            System.out.println("AUTH passed");
            invocation.state.authorized = true;
            return invocation.proceed();
        }
    }

    static final class CommittedAudit implements Interceptor {
        @Override
        public Object around(Invocation invocation) throws Throwable {
            if (!invocation.state.authorized) {
                throw new IllegalStateException(
                        "audit requires authorization");
            }
            Object result = invocation.proceed();
            if (result instanceof Receipt receipt) {
                System.out.println("AUDIT committed " + receipt.id()
                        + "#" + receipt.commitNumber());
            }
            return result;
        }
    }

    static Object invokeTarget(Method method, Object target, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException wrapper) {
            throw wrapper.getCause();
        }
    }

    static OrderPort wrap(OrderPort target, List<Interceptor> chain) {
        return (OrderPort) Proxy.newProxyInstance(
                OrderPort.class.getClassLoader(),
                new Class<?>[] { OrderPort.class },
                (proxy, method, args) -> {
                    if (!method.getName().equals("place")) {
                        return invokeTarget(method, target, args);
                    }
                    Object[] values = args.clone();
                    State state = new State();
                    Terminal terminal = () -> invokeTarget(
                            method, target, values);
                    Invocation start = new Invocation(
                            method, values, state, chain, 0, terminal);
                    return start.proceed();
                });
    }

    public static void main(String[] args) {
        OrderService service = new OrderService();
        Metrics metrics = new Metrics();
        OrderPort protectedPort = wrap(service, List.of(
                new Trace(), metrics, new Authorization(),
                new CommittedAudit()));

        System.out.println("READY");
        Receipt ok = protectedPort.place("allow", "R-1");
        System.out.println("CALLER " + ok.id() + "#" + ok.commitNumber());

        try {
            protectedPort.place("deny", "R-2");
        } catch (SecurityException error) {
            System.out.println("CALLER_ERROR " + error.getMessage());
        }

        System.out.println("INSPECT " + protectedPort.inspect("R-1"));
        System.out.println("COMMITS " + service.commitCount());
        System.out.println("ATTEMPTS " + metrics.count());

        OrderPort wrongOrder = wrap(service, List.of(
                new CommittedAudit(), new Authorization()));
        try {
            wrongOrder.place("allow", "R-3");
        } catch (IllegalStateException error) {
            System.out.println("MISORDER " + error.getMessage());
        }
        System.out.println("COMMITS_AFTER_MISORDER "
                + service.commitCount());

        Receipt direct = service.place("allow", "R-4");
        System.out.println("DIRECT " + direct.id() + "#"
                + direct.commitNumber());
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac -encoding UTF-8 AspectCoordinationDemo.java
java AspectCoordinationDemo
```

Exact expected output:

```text
READY
TRACE enter place
METRIC attempt=1
AUTH passed
TARGET committed R-1#1
AUDIT committed R-1#1
TRACE return
TRACE finally
CALLER R-1#1
TRACE enter place
METRIC attempt=2
AUTH denied
TRACE error SecurityException
TRACE finally
CALLER_ERROR denied
INSPECT VIEW:R-1
COMMITS 1
ATTEMPTS 2
MISORDER audit requires authorization
COMMITS_AFTER_MISORDER 1
TARGET committed R-4#2
DIRECT R-4#2
```

### 8.1. Why are Trace and Metrics considered independent?

Both work solely with `Invocation` and `proceed()`, reading neither authorization flags nor private CommittedAudit data. They have no code dependency on Authorization/Audit. Switching from `Trace(Metrics(...))` to `Metrics(Trace(...))` preserves the basic business result in simple cases.

However, **exact log ordering and metric counts** can change with position—especially if Metrics is placed **after** Authorization, where denied requests never reach Metrics. That is the difference between **not needing each other's state** and **guaranteeing complete interchangeability**.

### 8.2. Why must Authorization and CommittedAudit coordinate?

In the example's intentional design, CommittedAudit must see `state.authorized=true` **before forwarding**. Authorization is the sole component setting this flag after verification. Each `place` call allocates a fresh `State`; info from `R-1` never leaks into `R-2`.

If reversed to `CommittedAudit(Authorization(Target))`, CommittedAudit checks before the flag is set and throws `IllegalStateException` **before target runs**. The line `COMMITS_AFTER_MISORDER 1` shows call `R-3` produced no extra side effect in the sample program.

This is a **concrete architectural contract**. In real systems, a mutable boolean flag passed by an interceptor is not standalone security evidence for access rights; use trusted authentication sources, authorization enforcement at the business boundary, and properly protected data types.

### 8.3. Why does audit not record denied requests?

Authorization does not forward when the token is invalid, so inner CommittedAudit never runs. **This does not mean denials need no auditing**: if policy requires recording denied attempts too, use an appropriate **DenialAudit** at the outer boundary or an audit protocol with two distinct event types.

Do not move CommittedAudit outside Authorization just to “get a log” if doing so breaks the contract **record only verified commits**.

### 8.4. Why does `inspect` have no interceptor log?

The handler intentionally applies the chain only to the method named `place`. `inspect` goes through the proxy yet forwards straight to target. If the system has same-named overloads or multiple sensitive methods, filtering solely by name is **too narrow or too broad depending on the case**; check full signatures and scope.

### 8.5. Why are direct calls a serious issue?

`service.place("allow", "R-4")` bypasses the entire proxy, producing `TARGET committed` with no `AUDIT committed`. This illustrates a **coverage** bug, not just a precedence bug.

For mandatory security or audit invariants, never treat an optional proxy as the sole barrier. Enforce effects at a **trusted boundary**, control reference distribution / call paths, and test corresponding bypass paths. Other weavers have different join point scopes, yet real coverage must still be verified.

### 8.6. Technical limitations of the example

- `Invocation` and `State` are handwritten, not standard AOP APIs across all frameworks.
- `Receipt` confirms completion **in the example's memory**; there is no database transaction, durable audit, or distributed commit.
- Trace/Metrics do not handle logging or metric backend I/O errors; production systems need an observability error policy.
- `State` is per-invocation, avoiding singleton fields for caller data.
- `args.clone()` copies only the array, not deep copies of arguments.
- JDK proxies intercept only interface calls; they do not intercept field access, constructors, private methods, or target self-invocation.
- The example lacks retry; if adding retry, handle attempts, duplicate commits, and idempotency before claiming audit accuracy.

## 9. Separating by “committed” event rather than simple exceptions

Transactions and auditing are a classic pair requiring extra care:

```text
Audit(Transaction(Target))
Transaction(Audit(Target))
```

In the first structure, outer Audit runs after Transaction returns or throws. In the latter, inner Audit can log when target returns while **the outer transaction has not yet committed**. If commit subsequently fails, the “committed” audit record becomes false.

Even outer Audit **is not enough** to guarantee audit durability or cross-system transaction commits. A local transaction returning success may still need to emit network events; the audit sink can fail separately.

If the requirement is “durably log audit **alongside** business effects”, design an appropriate **transaction boundary, outbox, or reliable coordination mechanism**. Aspect order is only part of it, not a substitute for atomicity/reconciliation.

### 9.1. “After-returning” is not “business success”

A method returning `Result(status=REJECTED)` is a normal return branch yet created no transaction. A method returning `Future<Result>` finishes its synchronous call before the future completes. An audit aspect must use a **confirmed outcome** per the specific contract, not merely the absence of exceptions.

### 9.2. Uncertain status after timeout

A request may create an effect at the receiver and lose the response. If a Retry aspect calls `proceed` again, it can create a second effect. Audits counting successful replies may undercount or overcount actual effects.

Safe coordination requires identifying a **logical request**, idempotency keys, retry rules, reconciliation, and commit boundaries. Swapping Logging and Retry cannot solve that.

## 10. Should aspects know directly about each other?

There is a design spectrum:

| Coupling level | Form | When to consider |
| --- | --- | --- |
| **Completely independent** | Uses only join point/`proceed`, unaware of others | Logging and simple metrics |
| **Precedence contract** | Aspects do not import each other yet follow explicit ordering | Authorization and Cache |
| **Shared invocation contract** | Uses typed per-call data with clear ownership | Verified identity for audit |
| **Intermediate service/coordinator** | Both call through an official interface | Transactions + durable auditing, multi-step flows |
| **Direct dependency** | Aspect A calls public API of aspect B | Only with strong justification, avoid hidden coupling |
| **Single unified aspect** | Merges behaviors with inseparable responsibilities | Invariants that must remain atomic in one scope |

Lower coupling is not always better. When an **invariant cannot be guaranteed separately**, merging policies or creating a coordinator improves clarity and testability. Conversely, stuffing all tracing/metrics/cache/security into one “mega aspect” harms reusability, reordering, and fault isolation.

### 10.1. Decision rules

Ask in order:

1. Can the two aspects operate without reading each other's outputs or state?
2. If their order is swapped, do critical invariants change?
3. If one aspect short-circuits, is the other still **required** to run?
4. If one aspect fails, must the other fail-open, fail-closed, or record uncertain status?
5. Must state persist across multiple join points? Who owns it?
6. If both run inside retry, does the effect count change?
7. When each aspect is toggled independently, does the system still obey its contract?
8. Does the coordination belong so deeply to core business semantics that it should be **moved out of AOP**?

If questions 2–8 reveal real dependencies, write them down as a contract and tests rather than merely configuring manual ordering.

## 11. Risk of circular dependencies and unsatisfiable orders

Consider two promises:

- A must finish completely before B starts.
- B must finish completely before A starts.

Applied to the same call without phase splitting, this is an **unsatisfiable dependency cycle**. In around advice, before/after form a nested structure:

```text
A.before -> B.before -> target -> B.after -> A.after
```

You can require `A.before` before `B.before` while also requiring `B.after` before `A.after` without contradiction. Hence graphs should represent **events/phases**, not ambiguous “A”, “B” nodes.

### 11.1. Splitting an aspect into prepare/finalize

One way to resolve complex relations is splitting a policy into:

```text
Authorization.prepare
Operation.execute
Commit.confirm
Audit.finalize
```

Points can carry immutable data contracts and explicit errors. In critical transactions, this workflow is often better expressed as a **business orchestrator**, while aspects act as observers or guards at appropriate boundaries.

### 11.2. Do not rely on file discovery order

Class loading order, file listing order, or aspect registration order should never substitute for a precedence contract unless the technology provides an **official guarantee**. When changing tools/versions or refactoring packages, re-run ordering and coverage tests.

## 12. Short-circuiting and impact on inner aspects

If Cache wraps outside Authorization:

```text
Cache(Authorization(Target))
```

a cache hit can return immediately and **Authorization does not run**. If cached results are user-specific, skipping authorization can create a security flaw.

If Authorization wraps outside Cache:

```text
Authorization(Cache(Target))
```

permission checks run before cache returns data. Yet you must still verify whether cache keys include tenant/user and whether data can become stale. Changing order alone does not ensure a cache configuration is safe.

Similarly, a `Fallback` interceptor returning a value after an error causes outer aspects to see a **normal return** instead of the original exception. If the goal is logging target errors, observation must sit **inside** fallback or receive an explicit outcome signal.

### 12.1. Two kinds of audit usually differ

- **Attempt/denial audit:** records who attempted the operation, including blocked attempts.
- **Committed-effect audit:** records operations confirmed complete.

They can share event-writing infrastructure without being forced into a single advice branch lacking clear definition. An aspect recording **all attempts** can sit outside Authorization; a **confirmed commit** aspect needs reliable results afterward.

## 13. Concurrency, context, and lifecycle

### 13.1. Shared fields mix concurrent calls

A singleton aspect having:

```java
Object currentRequest;
```

must not use that field to coordinate requests A and B. Two threads can overwrite state, and the field retains references to requests after calls finish.

Coordination state should travel via an **invocation context** or clearly defined scope. If using `ThreadLocal`, save/restore parent state for nested scopes and `remove()` upon exit on long-lived threads.

### 13.2. Async does not preserve the call stack

A method returns `CompletableFuture` while real work runs on an executor. Calling-thread context does not automatically cross to worker threads. Holding entire request objects inside callbacks to pass info can leak memory or cause unsafe concurrent access.

Separate **immutable correlation metadata** from mutable resources, define when tasks complete, who cleans up context, and when audit/metrics emit events. A logical request's lifecycle can outlive one synchronous method invocation.

### 13.3. Resource scopes need an owner

If one aspect opens a connection/lock/span while another uses or closes it, establish a contract:

- Who creates it;
- Who is allowed to use it;
- Whether it may be shared across retry/async;
- Who closes it on return, throw, cancel, and timeout;
- If closing fails, how the original exception is handled;
- Whether each attempt requires its own scope.

Never put “whoever finishes closes it” logic into multiple independent advices. Ambiguous ownership causes double-closes, leaks, or use-after-close bugs.

## 14. Observation failures and fail-open/fail-closed

Not every failing aspect should break business logic. Decisions must be justified:

| Policy | When the aspect itself fails | Design guidance |
| --- | --- | --- |
| Auxiliary metrics | May need to keep business running, depending on criticality | Isolate telemetry errors and limit impact |
| Auxiliary trace/logging | Similar, watch sensitive data | Prevent loggers from causing unintended failures |
| Mandatory authorization | Checks must never be skipped | Fail closed at a trusted boundary |
| Compliance-mandated audit | Events cannot be silently dropped | Durable recording/coordinator and explicit error strategy |
| Optimization cache | May fall back to original computation if safe | Never use fallback to bypass permissions |
| Retry | Must not run indefinitely or duplicate effects | Error policy, deadline, idempotency |

“Fail-open” and “fail-closed” only make sense within a **concrete contract**; never assume all logging is optional, or that all audits can run in the background while keeping obligations intact.

## 15. Testing independence and coordination

A test suite should separate **business outcomes** from **aspect traces**.

| Scenario | What to prove |
| --- | --- |
| Only Trace enabled | Original result/exception preserved; no dependency on Metrics |
| Only Metrics enabled | Counter accurate per defined unit |
| Trace and Metrics swapped | Business invariants hold; measurement semantics evaluated per contract |
| Authorization then CommitAudit | Verification signal exists before audit is allowed to run |
| Reversed Audit before Authorization | Misconfiguration caught before side effects |
| Invalid token | Target never runs along protected proxy path |
| Cache hit | Mandatory guards are not bypassed |
| Target throws exception | Log/audit does not falsely log commit |
| Transaction commit fails | Never logs `committed` without confirmation |
| Multiple retries | Distinguish request/attempt/effect; no duplicate audit |
| Direct call to target | Bypass path detected outside proxy |
| Concurrent calls | State does not mix across callers |
| Asynchronous calls | Data and completion events align with proper lifecycle |
| Auxiliary aspect fails | Outcome follows defined fail-open/closed policy |
| Mandatory aspect disabled | System does not silently proceed violating invariants |
| Precedence changed | Ordering contracts remain satisfied |

### 15.1. Properties matter more than one fixed log order

For aspects considered independent, tests should focus on **invariants**:

- Each target call causes side effects the exact number of times;
- Values/exceptions are preserved when observation-only;
- No data leaks from another caller;
- No resource remains open past mandatory boundaries;
- Business outcomes do not depend on swapping observer order when conditions are well-defined.

For aspects requiring coordination, test **preconditions/postconditions**, not merely asserting A printed a log line before B.

### 15.2. Mutation testing for ordering

One way to catch missing contracts is **intentionally swapping** two interceptors or disabling one in a test environment. If the system still executes effects after removing mandatory Authorization, coverage/contracts are insufficient.

In the Java 17 example, placing `CommittedAudit` before `Authorization` produces `MISORDER` before target—a useful signal, yet insufficient to prove other paths cannot bypass the proxy.

## 16. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating all aspects as independent because they are in separate files | Order/state dependencies hidden | Inventory invariants and precedence |
| Having all aspects call each other directly | High coupling, dependency cycles | Use contracts/context/coordinators |
| Assuming reordering observers is always harmless | Metrics/timing can change meaning | Define measurement units and scopes |
| Placing cache outside authorization without checks | Permission bypass on cache hit | Enforce permissions before every result return |
| Treating `after-returning` audit as always committed | Records false business status | Use confirmed outcomes and durable strategies |
| Shared static field `authorized` | State leaks across requests | Per-invocation context, trusted source |
| One aspect swallowing another's exception | Masks mandatory failures | Explicit error-handling contracts |
| Unbounded retry or retrying all exceptions | Load spikes and duplicate effects | Limits, filters, idempotency |
| Not testing proxy bypass paths | Policy missing on direct call paths | Verify coverage and trusted boundaries |
| Separating resources from cleanup owners | Leaks/double-closes | Explicit ownership, `finally`/close |
| Storing requests in singleton aspects | Memory retention and data leaks | Short-lived context or minimal data |
| Measuring `SUCCESS` outside retry and inferring one effect | Misses duplicate commits | Count attempts and actual effects separately |
| Relying on accidental discovery order | Behavior shifts on refactor/deploy | Specified and tested precedence |
| Merging all policies into one huge aspect | Hard to understand and test | Separate independent concerns, unify genuinely inseparable ones |

## 17. Design checklist

Before letting two aspects apply to the same point:

1. Write each aspect's **own purpose** in one sentence.
2. Identify real **join points, pointcuts, and weaving/proxy mechanisms**.
3. List **inputs/outputs**, ownership, and lifecycle scopes.
4. Classify the relationship: independent, precedence-only, shared data, shared resource, or atomic coordination.
5. Specify relative order at **before/proceed/after/throw**, not just aspect names.
6. Check short-circuiting, retries, fallbacks, and results/exceptions.
7. For sensitive effects, identify **trusted boundaries** and prevent bypass paths.
8. Keep state per-invocation or in explicit-lifecycle context; avoid static mutable request state.
9. Define who cleans up resources on return/throw/cancel/async.
10. Consider a coordinator if dependencies form cycles or require atomicity.
11. Test valid permutations and misconfigurations, as well as points outside pointcuts.
12. Measure the appropriate unit: logical request, attempt, successful return, committed effect.

## 18. Practice exercises and answers

### Exercise 1 — Independent or merely not importing each other?

Trace and Retry do not call each other's APIs. Yet Trace must measure **each attempt**, not the total logical request. Can Trace be placed outside Retry freely?

**Answer:** No. They are independent in code, yet the per-attempt requirement puts Trace inside Retry under a model where `proceed` re-runs the tail, or requires receiving attempt events via another contract.

### Exercise 2 — Cache and permissions

A Cache interceptor can return immediately without `proceed`. Authorization sits inside. What is the risk?

**Answer:** Cache hits can bypass Authorization. If permissions must be checked on every access, protect before cache or define an unbypassable permission boundary; cache keys must also carry appropriate permission scope.

### Exercise 3 — Audit and commit

An audit aspect records “payment committed” simply because target returned normally. Why is that insufficient?

**Answer:** Normal return is not proof of commit by itself; the result could represent rejection, an outer uncommitted transaction, or an incomplete async task. Require a **trusted business signal** and suitable durable boundary.

### Exercise 4 — Dependency graph

A must prepare data before B; B must run before operation; C only records independent metrics. Which hard dependencies must be recorded?

**Answer:** `A.prepare → B → operation`. C can remain a separate module, yet its measurement placement must be defined—e.g., outside B to count rejected attempts. No A↔C dependency is needed if they do not share each other's data.

### Exercise 5 — Shared static field

Authorization writes `AspectState.authorized=true`, and Audit reads the static field. Are two concurrent requests safe?

**Answer:** No. Request B can read the flag set by Request A, causing a severe defect. State must have reliable ownership and per-invocation/per-request scope; security requires enforcing real boundaries.

### Exercise 6 — Misordering

In the Java 17 example, why does moving `CommittedAudit` before `Authorization` reject the call?

**Answer:** `CommittedAudit` checks precondition `state.authorized` before forwarding; `Authorization` has not run yet, so state remains false. It throws `IllegalStateException`, blocking target and surfacing misconfiguration instead of failing silently.

### Exercise 7 — Error from an observer

A Metrics aspect only measures duration, yet the metrics backend throws an error. Should that error propagate to the client by default?

**Answer:** Depends on the contract. For auxiliary metrics, usually isolate observation errors so business results do not change; for mandatory policies, fail-closed may be needed. Handling must be intentionally designed and tested.

### Exercise 8 — Retry and transactions

Between `Retry(Transaction(Target))` and `Transaction(Retry(Target))`, what must be determined before swapping?

**Answer:** Whether a transaction opens once or per attempt, whether transaction state after failure is reusable, whether non-transactional effects are safe to retry, and when commit is observed. There is no single universal answer.

### Exercise 9 — Separating with a coordinator

Two aspects A and B must jointly decide on atomic durable writes while each depends on results the other has not produced yet. What should you do?

**Answer:** Revisit the design boundary; usually introduce a service/coordinator with a consistent commit protocol rather than trying to solve it with arbitrary ordering or shared mutable flags in interceptors.

### Exercise 10 — Coverage

An Authorization aspect ran during integration tests through a proxy. Can you assert every path to target checks permissions?

**Answer:** No. Direct target calls, self-invocation, or paths outside the weaver/proxy scope may skip the aspect. Control trusted boundaries and test bypass paths.

## 19. Takeaways

- **Independent aspects** have separate responsibilities and data, needing no results/state from other aspects; that **does not guarantee unconditional reordering**.
- **Aspects requiring coordination** depend on precedence, state, results, errors, resource lifecycles, security coverage, or atomicity.
- Define ordering via **event and phase contracts** covering before/proceed/after, not merely listing names.
- Use **invocation context or explicit coordination interfaces** instead of static request state; avoid retaining short-lived objects beyond their lifecycle.
- **Short-circuiting, retries, fallbacks, and transactions** are where inter-aspect dependencies surface most clearly.
- **After-returning does not equal committed**, and proxies do not prove every call path is protected.
- If two policies need an atomic invariant or create dependency cycles, consider a **coordinator/business boundary** rather than solving everything via aspect order.
- Test **ordering, misconfigurations, results/exceptions, effect counts, concurrency, and bypass paths** before considering separation/coordination safe.
