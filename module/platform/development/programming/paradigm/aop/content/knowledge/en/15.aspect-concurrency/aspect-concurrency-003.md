# Separating Immutable Configuration Data from Per-Call State in Aspects

## 1. The real problem: one aspect handles many calls

In **Aspect-Oriented Programming (AOP)**, an **aspect** encapsulates **pointcuts** and **advice** for a cross-cutting concern: auditing, logging, tracing, policy checks, timing, retry, or access control. In many models, a **shared aspect instance** handles multiple join points or multiple occurrences of the same join point.

That does not mean all data used by the advice should be placed into a **shared field**.

An advice may need **two categories of data with completely different lifecycles**:

- **Configuration/policy:** baseline values governing behavior, such as retry limits, tracked method identifier patterns, metric labels, duration thresholds, and convertible error groups. These are typically read by many invocations and can be represented as **immutable**.
- **Per-invocation state:** the current call's correlation ID, start timestamp, selected argument, retry attempts tried so far, temporary result, or active `Throwable`. These values **must stay bound to the right invocation** and never be accidentally overwritten by another call.

A good design usually takes this shape:

```text
                       Shared aspect
                    +--------------------+
                    | ConfigStore        |
                    | Policy snapshot    |
                    | Stateless helpers  |
                    +---------+----------+
                              |
             +----------------+----------------+
             |                |                |
        Invocation A     Invocation B     Invocation C
        +------------+   +------------+   +------------+
        | config@v1  |   | config@v2  |   | config@v2  |
        | start_A    |   | start_B    |   | start_C    |
        | args_A     |   | args_B     |   | args_C     |
        | result_A   |   | result_B   |   | error_C    |
        +------------+   +------------+   +------------+
```

**Core principle:** *Use immutable configuration that can be safely shared; pick one consistent snapshot per invocation; keep per-call mutable data in local variables or an invocation context with a clear lifecycle.*

> **Scope:** This lesson presents general basic and advanced AOP concepts without tying into a specific tool. "Around advice", "before/after advice", "join point", "proxy", and "weaving" are general terms; each tool differs in API, instantiation policy, and level of support. The Java 17+ example uses Java Dynamic Proxy to experiment with the **principle of separating config and state**, without assuming all AOP is implemented with proxies.

## 2. Classifying data before deciding where it lives

An aspect may require at least four categories of data:

| Category | Example | Appropriate ownership scope |
| --- | --- | --- |
| **Relatively stable configuration** | `maxAttempts`, log threshold, forbidden prefix set | Shared immutable snapshot |
| **Immutable metadata** | Method name, signature, parsed pointcut rules | Read-only metadata/cache with proper keys |
| **Per-invocation state** | `startNanos`, `currentId`, `attempt`, selected argument | Local variables in around advice or invocation context |
| **Long-lived aggregate state** | Total call count, circuit state, cache counters | Shared component with a concurrency contract |
| **Per-request/task state** | Trace ID, verified actor/context | Context with dedicated propagation and cleanup |
| **Per-target state** | Target-specific cache, per-object counter | Per-target association when appropriate |

Do not lump everything into one large object named `AspectContext` and attach it to a singleton aspect. Doing so turns per-invocation fields into unintended shared data.

### An easy-to-confuse case

```java
// Incorrect state-scoping example, not a standalone program.
final class LoggingAspect {
    private final int maxLength = 120; // Config can be shared.
    private String currentUser;        // Wrong if used per request.
    private long startNanos;           // Wrong if used per invocation.
}
```

`maxLength` is a configuration value; if it does not change over time, sharing it is completely reasonable. However, `currentUser` and `startNanos` have meaning for **one specific operation**. If two calls run concurrently or nested, one invocation can read another's value.

## 3. Immutable config is not "make every field final"

A class with `final` fields is not automatically deeply immutable:

```java
// Illustrates an antipattern.
final class WeakPolicy {
    final java.util.Set<String> forbiddenPrefixes;

    WeakPolicy(java.util.Set<String> source) {
        this.forbiddenPrefixes = source; // Retains caller's mutable alias.
    }
}
```

A caller creates a `HashSet` and passes it to the constructor. If `WeakPolicy` retains **that exact reference**, the caller can later invoke `source.add("X")`, changing the "configuration" **without going through a publish/reload mechanism**.

**`final` prevents reassigning the field reference; it does not prevent the referenced object from being mutated.**

### Typical conditions for an immutable snapshot

1. Fields are not reassigned after construction.
2. Mutable collections are **defensively copied** or backed by appropriate persistent immutable structures.
3. Internal mutable arrays/lists/maps are never exposed through getters.
4. Nested elements are also immutable or copied appropriately.
5. The constructor validates invariants: non-negative limits, valid version names, no disallowed null elements, non-conflicting policy rules.
6. `this` does not "escape" from the constructor before initialization finishes.
7. On reload, create a **new snapshot** instead of mutating a snapshot currently in use by callers.

### Java 17 records are convenient, yet only shallowly immutable

```java
// Standalone data holder example.
record Policy(String version, int maxLength,
              java.util.Set<String> prefixes) {
    Policy {
        if (maxLength <= 0) {
            throw new IllegalArgumentException("maxLength");
        }
        prefixes = java.util.Set.copyOf(prefixes);
    }
}
```

A record's component fields are implicitly `final`, and `Set.copyOf` creates or reuses an unmodifiable set per its contract. With `Set<String>`, both the set structure and `String` elements have appropriate immutable semantics.

However, if a component is `List<MutableRule>`, `List.copyOf` **copies only the outer structure**; a `MutableRule` inside can still be mutated. Therefore you must inspect the **entire object graph**, not just the `record` or `final` keyword.

### Immutability is a design promise

A getter returning an internal `byte[]` array can allow callers to modify its contents directly. If configuration holds nested arrays or maps, apply defensive copies on both **input** and **output** when needed; for mutable nested elements, deep copy or convert them to suitable immutable types.

## 4. Why separate config from per-call state?

Configuration may serve many callers and live for hours, whereas an invocation's state typically lives for microseconds to seconds.

```text
Shared configuration lifetime:
|-------------------v1-------------------|-----v2------|

Invocation A:
           |------- state A -------|

Invocation B:
                |---state B---|

Invocation C:
                                          |---state C---|
```

If these two are mixed:

- Config reload can overwrite an active invocation's data.
- Invocation B can overwrite A's `startNanos` or `currentId`.
- A request object stored in a shared field can outlive the request, causing retention and data leaks.
- It becomes hard to distinguish "the policy version of call A" from "the active policy when A ended."
- A shared aspect turns into a tangle of mutable fields requiring complex `synchronized` blocks.
- Tests cannot tell whether a failure came from visibility/races, a policy update, or a missed join point.

Separating scopes keeps **configuration safely shared** and **each invocation's data isolated** without necessarily creating a new aspect object for every call.

## 5. Classic mistake: `currentRequestId` field on a shared aspect

```java
// UNSAFE if one instance is used by multiple invocations.
final class UnsafeAdvice {
    String currentRequestId;

    void before(String id) {
        currentRequestId = id;
    }

    void after() {
        System.out.println(currentRequestId);
    }
}
```

Two threads can interleave:

```text
Thread A: before("A") -> currentRequestId = "A"
Thread B: before("B") -> currentRequestId = "B"
Thread A: after()     -> reads "B" (wrong)
```

Even on a **single thread**, nested calls can break:

```text
before(outer) -> currentRequestId = "outer"
   target.outer()
      before(inner) -> currentRequestId = "inner"
      after(inner)
after(outer) -> still reads "inner" (wrong)
```

This is **reentrancy**, not just a multi-thread race.

Adding `volatile` or `AtomicReference<String>` only gives certain reads and writes proper synchronization semantics; it **does not turn one shared slot into multiple per-invocation slots**. Likewise, merely synchronizing setters and getters does not create correlation identity.

**The core fix is changing where state lives**, not just adding locks.

## 6. Using local variables in around advice

An around advice can typically wrap the invocation and call `proceed`:

```java
// Around advice pseudocode; proceed() depends on the specific AOP API.
Object around(Operation joinPoint, PolicyStore policies)
        throws Throwable {
    Policy policy = policies.snapshot(); // Pick one version at call entry.
    String invocationId = joinPoint.id(); // Local to this call.
    long startedAt = System.nanoTime();   // Local to this call.

    try {
        validate(joinPoint, policy);
        return joinPoint.proceed();
    } finally {
        record(invocationId, policy.version(),
                System.nanoTime() - startedAt);
    }
}
```

`Operation` and `PolicyStore` in this pseudocode express the concept rather than standard Java SE AOP APIs. The takeaways are:

- `policy` is **fetched once** from the provider at entry.
- `invocationId` and `startedAt` are local variables in the current stack frame.
- Nested invocations create **separate stack frames** and therefore do not overwrite outer locals.
- `finally` runs on both return and throw paths per Java semantics.
- The snapshot is used in both validation and outcome recording for the **same invocation**.

A singleton aspect can be completely **stateless with respect to per-call data** even while its advice method uses many local variables.

### `System.nanoTime` is a duration reference

`System.nanoTime()` is suited for measuring **elapsed time** within the same JVM, not wall-clock/UNIX timestamps. When recording elapsed time in `finally`, make sure you understand that the duration covers the around scope (which may include other advice, retries, or waiting), not necessarily just the business method body.

## 7. Immutable config still needs safe publication

Suppose the program wants to switch policy from `v1` to `v2` while multiple threads invoke the advice. There are two requirements:

1. **The new snapshot must be completely constructed and validated before publication.**
2. **Callers must read the snapshot with proper visibility/atomicity semantics.**

A common Java pattern:

```java
final class PolicyStore {
    private final java.util.concurrent.atomic.AtomicReference<Policy>
            active;

    PolicyStore(Policy initial) {
        active = new java.util.concurrent.atomic.AtomicReference<>(
                java.util.Objects.requireNonNull(initial));
    }

    Policy snapshot() {
        return active.get();
    }

    void reload(Policy next) {
        active.set(java.util.Objects.requireNonNull(next));
    }
}
```

`AtomicReference.set` has volatile-write semantics; `get` has volatile-read semantics. Combined with a **properly constructed immutable snapshot**, an invocation receives a reference to a safely published object. Replacing `active` with `volatile Policy active` and atomically assigning a single reference can also solve the problem of **swapping the whole snapshot** when compare-and-set is not needed.

**Reference atomicity does not make mutable object contents safe.** If code keeps the same `Policy` and mutates a `HashMap` inside it from another thread, races and inconsistencies remain.

### Safe publication differs from atomic updates to individual fields

If separate configuration fields are used:

```java
// Example THAT CAN CREATE SKEWED STATE when reloading field by field.
volatile int maxLength;
volatile String policyVersion;
volatile java.util.Set<String> forbiddenPrefixes;
```

An updater updates the three fields one after another; a caller can observe the new `maxLength` alongside the old `policyVersion`. Marking each field `volatile` **does not form an atomic transaction across multiple fields**.

An immutable snapshot grouping related fields allows **replacing a single reference**, keeping values aligned to the same version.

## 8. Snapshot once per invocation: the most important rule

An anti-pattern:

```java
// Incorrect snippet illustrating cross-time inconsistency.
if (store.snapshot().maxLength() >= text.length()) {
    log("allow@" + store.snapshot().version());
}
```

If config reloads **between the two `snapshot()` calls**, the decision is made under `v1` yet the log is tagged `v2`. That is a **mixed-version decision** bug.

Solution:

```java
Policy policy = store.snapshot();

if (text.length() <= policy.maxLength()) {
    log("allow@" + policy.version());
}
```

Store `policy` in a local variable **once** and use it throughout the call. If the provider only publishes immutable snapshots, the invocation maintains internal consistency even if another thread reloads mid-call.

### Timing consequences

- Invocation A starts under `v1`, selecting snapshot v1.
- Configuration reloads to `v2` while A is still running.
- Invocation B starts after reload, selecting v2.
- A completes based on v1; B uses v2.
- Logs/metrics should record the **policy version actually used by A/B**, rather than always fetching the current version at completion time.

**This is per-invocation snapshot consistency**, not a requirement that every invocation see the same version.

## 9. Runnable Java 17+ example: immutable snapshot and per-call state

The following example uses **Java Dynamic Proxy** to simulate a shared aspect. The goal is to **directly observe**:

1. `Policy` holds immutable configuration with defensive copying.
2. `PolicyStore` uses `AtomicReference` to publish the whole snapshot.
3. The handler uses a local `Policy` and local `String text` **for each `invoke` call**.
4. The target intentionally reloads `v1 → v2` midway through an outer invocation.
5. The target calls through the proxy again to create a nested invocation.
6. **The outer advice continues using v1**, while the inner advice receives v2.
7. Policy v2 blocks invalid inputs without polluting another invocation's state.

This demo **verifies semantics**, not the pointcut syntax of a specific AOP engine. Calling through the proxy wrapper is required for the handler to run; other raw call paths are not intercepted automatically.

### 9.1. File `AspectConfigStateDemo.java`

```java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.atomic.AtomicReference;

public class AspectConfigStateDemo {
    interface Service {
        String execute(String text);
    }

    record Policy(String version, int maxLength,
                  Set<String> forbiddenPrefixes) {
        Policy {
            Objects.requireNonNull(version);
            Objects.requireNonNull(forbiddenPrefixes);
            if (maxLength < 1) {
                throw new IllegalArgumentException("maxLength");
            }
            forbiddenPrefixes = Set.copyOf(forbiddenPrefixes);
        }
    }

    static final class PolicyStore {
        private final AtomicReference<Policy> active;

        PolicyStore(Policy initial) {
            active = new AtomicReference<>(initial);
        }

        Policy snapshot() {
            return active.get();
        }

        void reload(Policy next) {
            active.set(Objects.requireNonNull(next));
        }
    }

    static final class Target implements Service {
        private final PolicyStore store;
        private Service self;

        Target(PolicyStore store) {
            this.store = store;
        }

        void bind(Service proxy) {
            self = proxy;
        }

        @Override
        public String execute(String text) {
            System.out.println("target " + text);

            if ("outer".equals(text)) {
                store.reload(new Policy("v2", 3, Set.of("X")));
                System.out.println("config.reload v2");
                return "O:" + self.execute("in");
            }

            return "ok:" + text;
        }
    }

    static final class Advice implements InvocationHandler {
        private final Service target;
        private final PolicyStore store;

        Advice(Service target, PolicyStore store) {
            this.target = target;
            this.store = store;
        }

        @Override
        public Object invoke(Object proxy, Method method,
                             Object[] args) throws Throwable {
            Policy policy = store.snapshot(); // One snapshot per call.
            String text = (String) args[0];   // Local state per call.

            System.out.println("advice.before " + text
                    + "@" + policy.version());
            try {
                boolean forbidden =
                        policy.forbiddenPrefixes().stream()
                                .anyMatch(text::startsWith);

                if (text.length() > policy.maxLength() || forbidden) {
                    throw new IllegalArgumentException(
                            "blocked " + text);
                }

                Object result;
                try {
                    result = method.invoke(target, args);
                } catch (InvocationTargetException wrapped) {
                    throw wrapped.getCause();
                }

                System.out.println("advice.after " + text
                        + "@" + policy.version());
                return result;
            } finally {
                System.out.println("advice.finally " + text
                        + "@" + policy.version());
            }
        }
    }

    static Service proxy(Service target, PolicyStore store) {
        return (Service) Proxy.newProxyInstance(
                Service.class.getClassLoader(),
                new Class<?>[]{Service.class},
                new Advice(target, store));
    }

    public static void main(String[] args) {
        Set<String> original = new HashSet<>(Set.of("X"));
        PolicyStore store = new PolicyStore(
                new Policy("v1", 8, original));

        original.add("B");
        System.out.println("config.copied "
                + !store.snapshot()
                        .forbiddenPrefixes().contains("B"));

        Target target = new Target(store);
        Service intercepted = proxy(target, store);
        target.bind(intercepted);

        System.out.println("caller "
                + intercepted.execute("outer"));
        System.out.println("caller "
                + intercepted.execute("OK"));

        for (String value : new String[]{"abcd", "X"}) {
            try {
                intercepted.execute(value);
            } catch (IllegalArgumentException error) {
                System.out.println("caller.error "
                        + error.getMessage());
            }
        }
    }
}
```

### 9.2. Compiling and running

Requires **JDK 17 or higher**. Place `AspectConfigStateDemo.java` in the current directory:

```bash
javac --release 17 -encoding UTF-8 AspectConfigStateDemo.java
java AspectConfigStateDemo
```

**Verified standard output from actual compilation and execution:**

```text
config.copied true
advice.before outer@v1
target outer
config.reload v2
advice.before in@v2
target in
advice.after in@v2
advice.finally in@v2
advice.after outer@v1
advice.finally outer@v1
caller O:ok:in
advice.before OK@v2
target OK
advice.after OK@v2
advice.finally OK@v2
caller ok:OK
advice.before abcd@v2
advice.finally abcd@v2
caller.error blocked abcd
advice.before X@v2
advice.finally X@v2
caller.error blocked X
```

The example uses a single thread for **deterministic output order**; it illustrates nested/reentrant invocations and changing snapshots while an outer call is still running. The same model supports concurrent invocations as long as shared components follow concurrency contracts, though the demo does not guarantee stdout ordering across multiple threads.

### 9.3. Explaining `config.copied true`

`original` is a mutable `HashSet`. The `Policy` constructor uses `Set.copyOf` to obtain an unmodifiable structure. When the code executes `original.add("B")`, policy v1 does **not** see prefix `B`. This demonstrates **defensive copying when creating a snapshot**.

This does not mean `Set.copyOf` deep-copies elements in every case. Here the elements are `String` instances, so no mutable fields are exposed through elements.

### 9.4. Why does outer see `v1` while inner sees `v2`?

Outer calls `intercepted.execute("outer")`:

1. Handler captures snapshot **v1** into local `policy`.
2. Handler validates `outer` (5 characters) within v1 limit = 8.
3. Target prints `target outer`.
4. Target calls `store.reload(new Policy("v2", 3, ...))`.
5. Target calls `self.execute("in")`; `self` is bound to the **proxy**.
6. Nested handler invocation fetches new snapshot **v2**, validates `"in"`, and completes.
7. Returning to the outer handler, local `policy` still points to v1; after/finally print `@v1`.

Result:

```text
advice.before outer@v1
...
advice.before in@v2
...
advice.after outer@v1
advice.finally outer@v1
```

**There is no data race in the example**, yet the version still changes while a call is running. The local snapshot preserves per-invocation consistency. If the handler called `store.snapshot()` repeatedly in before/after, the outer log could easily be labeled `v2` even though its initial allow decision used `v1`.

### 9.5. Using snapshot v2 for subsequent calls

After outer finishes, `PolicyStore` holds v2:

- `"OK"` has 2 characters and does not start with `X`, so it is allowed.
- `"abcd"` has 4 characters, exceeding `maxLength` 3, so it is blocked.
- `"X"` is blocked by `forbiddenPrefixes` despite valid length.

Each invocation has its own local `text` and `policy`. The handler logs the right version in `finally` even when `IllegalArgumentException` is thrown.

### 9.6. Does this demo truly use immutable config?

Yes, within the scope of the data modeled:

- `Policy` is a record holding a version, an `int`, and an unmodifiable `Set<String>`.
- `Policy` exposes no setters.
- Mutating `original` by the caller does not alter policy contents.
- Reloading creates a **new `Policy` object** instead of mutating the old object's set/fields.
- `AtomicReference` publishes the new reference.
- The handler reads the reference **once per invocation**.

If real-world policies contain mutable rule objects, nested maps, or byte arrays, defensive copying must be strengthened accordingly. **Do not generalize that every record is deeply immutable.**

### 9.7. Why must target bind back to the proxy?

To intentionally create a **nested intercepted call**, the example sets `self` to point to the proxy and has the target call `self.execute("in")`. If the target called `this.execute("in")` with an external wrapper proxy, the internal call would bypass the handler. This is an **interception coverage** issue, distinct from whether configuration is immutable.

Do not use self-proxies in business code to solve every case; this is a tool to demonstrate reentrancy. An execution bytecode-weaving mechanism can observe other call paths if join points are woven.

### 9.8. Limitations to understand

The example does not implement a full pointcut DSL, standard around advice, file-based config, async completion, or distributed reload. It uses a single `PolicyStore` and swaps the policy **mid-target execution** solely to test snapshot consistency. In real applications, reload is usually driven by an external configuration component.

`IllegalArgumentException` thrown by the handler proves policy enforcement only at the proxy boundary. A caller holding the raw target reference can invoke it directly without passing this check; **a proxy does not automatically create an unbypassable security boundary**.

## 10. Using immutable snapshots does not mean every caller sees updates instantaneously

After `active.set(v2)` completes, **subsequent** invocations reading the snapshot through the proper mechanism can see v2. However, invocations that **already read v1 earlier** can continue using v1.

This is **snapshot-at-entry semantics**. It is very useful for logging, metric policies, and many validations because a method does not switch criteria mid-flight. However, not every policy is allowed to "use stale config until the call ends."

### Cases requiring the latest policy immediately

Examples:

- A token has just been revoked.
- A permission changes during a long-running task.
- A circuit breaker must react immediately to runtime state.
- A global shutdown flag.

If the mandatory requirement is **checking permission right at the time of a sensitive action**, a snapshot taken too early may be insufficient. Revalidation at the exact boundary, deadline/cancellation, or another dedicated mechanism may be required.

**Snapshot consistency and policy freshness are two distinct properties.** Do not choose "every invocation always uses its entry snapshot" for a security policy when the business/security contract demands otherwise.

### Distinguishing config from live state

An immutable `Policy` can state `allowedRoles` or `limit`. However, **active request counts, circuit breaker state, or a dynamic token revocation list** may be live state requiring different concurrency and consistency mechanisms, not necessarily frozen inside one snapshot forever.

## 11. Versioned configuration and verifiable observability

When reload exists, a `version` or `revision` field is valuable data:

```text
policy.version = "2026-10-19T08:00Z#42"
invocation A -> selectedVersion = #42
reload
invocation B -> selectedVersion = #43
```

Versions help answer:

- Which policy version's rule rejected invocation A?
- Do before and after logs reflect the same policy?
- Did errors start appearing after a specific reload?
- Did rollback affect invocations started afterward?
- Were cached metadata/predicates invalidated by policy version?

**The version must accompany the exact snapshot used to make the decision**, not be re-fetched as "current version" only when logging.

### Do not use versions to mask inconsistent config contents

Two snapshots having the same version but different contents indicate a configuration identity management bug. Use a monotonic revision or suitable fingerprint. If a component reads multiple config sources, define when those sources form **one valid policy version** and publish only after full validation.

## 12. Reload: build new, validate, then swap

A proper reload pipeline:

```text
Source config (file/env/remote/CLI)
            |
         Parse
            |
      Validate rules
            |
    Build immutable Policy
            |
   Publish atomic reference
            |
   Subsequent invocations read new snapshot
```

**Do not incrementally mutate the snapshot currently in use**:

```java
// Unsuitable design when mutable state is read by multiple callers.
policy.allowedSet.clear();
policy.allowedSet.addAll(newAllowed);
policy.maxAttempts = newLimit;
```

In between these operations, advice can observe a policy missing rules or mixing half-old and half-new state.

### What if publishing fails?

If parsing/validating new config fails, typically you should **retain the current valid snapshot**, log a safe diagnostic, and report reload failure. Never publish a half-built or null snapshot if the runtime does not permit it.

For fail-closed systems, the policy on reload failure may be stricter. The key is that this decision is defined upfront, not accidentally triggered by a `NullPointerException` or a cleared shared map.

## 13. Multiple updaters need contention rules

`AtomicReference.set` swaps the entire snapshot safely, yet when **two threads reload concurrently**:

```text
Updater A: reads revision 10, builds v11A
Updater B: reads revision 10, builds v11B
Updater B: set(v11B)
Updater A: set(v11A)
```

A can overwrite B even if B's decision is newer by some external criterion. This is an **ordering/version policy** issue, not reference atomicity.

If **optimistic concurrency** is required, you may need `compareAndSet`, an expected revision, a monotonic version, or a single writer/queue. Yet a **CAS loop** must also consider rebuilding the snapshot, re-validating new conditions, and handling failure. Do not call `set` and claim multi-writer transactional consistency.

## 14. Separate before/after state: another problem

If an AOP engine splits **before advice** and **after advice** into two separate methods:

```text
before -> obtain snapshot and timestamp
target -> runs
after  -> needs the exact snapshot/timestamp from before
```

Local variables from `before` do not persist in `after`'s stack frame.

Solutions depending on the API:

- **Around advice** wrapping the target and using local variables.
- An **invocation context object** provided by the engine to link phases.
- A wrapper/interceptor pipeline creating state and passing it across phases.
- A **per-flow state stack** only when before/after share the same thread, have LIFO semantics, and clean up properly.
- Dedicated context correlation if async completion occurs after the method returns.

**Never use `lastStartNanos` or `lastPolicy` fields on a singleton aspect** to connect two advice methods; it breaks under concurrency/reentrancy.

### Correlation key

Two calls to the same method, same target, same thread, or same request can still be **two distinct invocations**. Method name, target ID, and thread ID do not form a unique invocation ID. If an engine does not directly support per-invocation context, a correlation mechanism with clear bounds and cleanup is required.

## 15. `ThreadLocal` is not per-invocation by default

`ThreadLocal` stores values per **thread**, not per call:

```java
// Illustrates per-thread data.
static final ThreadLocal<CallContext> CURRENT =
        new ThreadLocal<>();
```

If outer advice sets context A and inner advice on the same thread sets context B, upon inner returning outer may mistakenly read B if it was not restored.

In a thread pool, a worker may serve request R1 and then R2; if `remove()` or restore is forgotten, R2 risks seeing R1's data.

### Scope restoration pattern

```java
// Pseudocode inside a method receiving work.
CallContext previous = CURRENT.get();
try {
    CURRENT.set(new CallContext(...));
    work.run();
} finally {
    if (previous == null) {
        CURRENT.remove();
    } else {
        CURRENT.set(previous);
    }
}
```

`CallContext` and `work` in the snippet are application-defined components, not a standalone runnable program. This pattern illustrates restoration on the **same thread**; it does not handle context crossing an executor or non-LIFO nested flows.

**For a synchronous around advice, local variables are usually simpler and easier to get right than `ThreadLocal`.**

## 16. Async: local state may need to be captured

A method returning `CompletableFuture<T>` can return before the computation finishes. If around advice measures until **method return**, it does not necessarily measure end-to-end latency until the future completes.

```text
method call
   |
   +-- return CompletableFuture<T> --- synchronous around exits
                    |
                    +-- worker computes
                    |
                    +-- Complete(value) / error / cancel
```

If the goal is observing completion, you can create an immutable per-operation context and capture it in the callback:

```java
// Illustrative: original is an existing CompletableFuture<String>.
long startedAt = System.nanoTime();
Policy policy = store.snapshot();

java.util.concurrent.CompletableFuture<String> observed =
        original.whenComplete((value, error) -> {
            recordCompletion(
                    policy.version(),
                    System.nanoTime() - startedAt,
                    error);
        });
```

`recordCompletion` is an application-defined observation function. Note:

- `whenComplete` creates a dependent stage with its own exception semantics.
- If the callback throws an error, the returned stage may be affected per API rules.
- The captured policy is a per-operation snapshot; it does not automatically transfer all `ThreadLocal` context to the worker.
- If the callback is long-lived, the closure may retain references to data/targets longer than expected.
- You must handle cancellation/retries/timeouts and distinguish *method-return* from *future-completion*.

### Context propagation and security

A request's trace ID may need to be propagated to the worker; that is **request context**, not a single method's timer state. Propagated data can be forged without an authentication boundary. Sharing the same context object does not prove the task is authorized.

## 17. Per-invocation state does not mean creating a new aspect every time

A shared aspect can be completely stateless regarding per-call state:

```text
Shared Advice instance
  |
  +-- call 1 -> local Policy v1, local start 1
  +-- call 2 -> local Policy v2, local start 2
  +-- call 3 -> local Policy v2, local start 3
```

Because Java creates a **separate stack frame for each method invocation**, local variables stay isolated even on the same advice object.

Creating a new aspect instance each time can also work, yet increases allocation cost and does not resolve external shared dependencies or static mutable state.

**The aspect lifecycle axis differs from the invocation state lifecycle axis.**

### Per-target aspects can also race

If two threads call target X concurrently, a per-target aspect attached to X still serves both. Thus a `currentOperation` field on a per-target aspect is also wrong if state must be per-call. Isolating **by target** does not isolate **by invocation**.

## 18. Immutable policy vs. shared mutable state machines

Some AOP concerns require shared state that **genuinely mutates over time**, for example:

- Circuit breaker storing open/half-open/closed.
- Rate limiter tracking quota/token counters.
- Bulkhead tracking active call counts.
- Audit sink with a bounded queue/limit.
- Global metric counters.
- Cache holding added/evicted entries.

These components are not "immutable config"; they need their own **concurrency contracts**: atomic fields, locks, concurrent data structures, or bounded state machines.

A clean structure can be:

```text
Immutable Policy snapshot:
   maxConcurrent = 20
   timeoutMillis = 500

Shared mutable runtime limiter:
   activeCalls = 7
   atomic acquire/release

Per-invocation:
   permitAcquired = true
   startedAtNanos = ...
```

**Do not equate "everything shared must be immutable"** to the point of breaking shared runtime counters. Instead, separate the three categories with clear roles.

## 19. Concurrency: what are `volatile`, `AtomicReference`, and locks used for?

| Java tool | Useful for | Does not solve by itself |
| --- | --- | --- |
| `final` + immutable object | Constructing unchanging snapshots | Deep immutability if holding mutable references |
| `volatile Policy` | Publishing/reading snapshot references | Atomic multi-object transactions, mutable policy internals |
| `AtomicReference<Policy>` | Atomic get/set/CAS on a reference | Ordering across multiple updaters without a revision policy |
| `AtomicLong`, `LongAdder` | Shared counters | Correlating multiple per-invocation fields |
| `synchronized` | Protecting invariants inside a locked region | Choosing the right scope for an invocation |
| `ConcurrentHashMap` | Concurrent map operations | Key correctness, lifecycle, and multi-step invariants |
| Local variables | Stack-frame-isolated state | Extending context across async without a carrier |

A proper solution usually combines **immutable config + `AtomicReference` for publication + local state + dedicated shared counters**. Never force every problem onto one primitive.

### Do not confuse visibility with semantic consistency

A `volatile currentId` can always be read with proper memory visibility, yet it **may still be another request's ID**. Reading the latest value does not mean reading the right value for your own invocation.

## 20. Config metadata cache differs from invocation cache

A shared aspect can cache relatively stable items:

- `Method` metadata.
- Resolved annotation policies.
- Precompiled expressions or regexes.
- Join point signatures.
- Type hierarchy resolutions.
- Config snapshot revisions.

However, `startNanos`, specific inputs, or current results **are not shared metadata caches**.

### Cache keys across reloads

Suppose a method is allowed under policy v1 but denied under v2. If the decision cache keys only by `methodName`, stale results can be reused after reload.

A reasonable key might include:

```text
(method identity, policyRevision, targetType, relevant static metadata)
```

If the decision also depends on runtime args, tenant, or caller identity, do not omit them from the semantics. Not every dynamic predicate result should be cached.

### Class loaders and module scope

In modular/plugin applications, the same class name can be defined by different class loaders, producing distinct type identities. Caching purely by class name string can mix metadata across loaders. Choose appropriate keys and evict/invalidate when loaders/plugins reload.

## 21. Avoiding data leaks through configuration

A policy object sometimes contains:

- Secrets/tokens.
- Endpoint addresses.
- Permission lists.
- Tenant identifiers.
- Log masking rules.
- Retry/backoff settings.

Immutable does not mean **safe to log publicly**. Printing `policy.toString()` directly can leak sensitive data through a record's generated `toString`.

Log only necessary fields such as **revision**, a few safe labels, and non-sensitive policy outcomes. Do not put raw secrets into shared aspect fields or invocation contexts unnecessarily. For key material, lifecycle zeroization has issues that immutable Java `String`/records do not solve on their own.

## 22. Configuration for multiple tenants or requests

A **single global** snapshot may not fit if tenants A and B use different policies. You can build:

```text
Immutable registry snapshot:
    tenant A -> PolicyA@revision 3
    tenant B -> PolicyB@revision 7

Invocation A:
    verified tenantId -> select PolicyA@3

Invocation B:
    verified tenantId -> select PolicyB@7
```

However, obtaining `tenantId` must rely on an authenticated context; never allow callers to pick an "easier" policy by sending an arbitrary key.

If per-tenant policies reload independently, define per-tenant revision semantics and atomic update scope: replacing one policy at a time or replacing the entire registry snapshot. Avoid mutating a map entry by entry where callers might see out-of-contract intermediate states.

### Policy hierarchy

When configuration merges defaults, environment, tenant overrides, and request overrides:

1. Define precedence.
2. Validate the complete result.
3. Build an **effective immutable policy**.
4. Use the effective policy snapshot for the invocation.
5. Keep source/revision metadata if needed for debugging.

Do not write advice that reads individual keys from multiple mutable sources **mid-processing** and assumes they belong to one consistent configuration.

## 23. Snapshot version in logs, metrics, and error policies

A failed invocation should be able to answer:

- Which policy version did it select?
- If retried, did each attempt use the same policy or refresh?
- If rejected by a rule, which rule/code decided?
- If a reload happened mid-flight, was the old or new config used?
- Which exception mapping policy version converted the error?
- Do metric buckets and log lines correlate under the same invocation ID?

**Record the chosen config version inside the per-invocation context.** Never call `store.snapshot().version()` in after/finally just to build a label, because a reload may have happened by then.

### Version and metric cardinality

Attaching a unique revision per micro-update as a metric label can cause cardinality explosion. Use revisions in logs/debug traces and coarser labels in metrics depending on your observability architecture. Avoid high-cardinality keys such as full request IDs on every time-series metric.

## 24. Errors in validation, reload, and advice

Separating config from per-call state clarifies error boundaries:

**Reload error:** failed to parse/validate new policy → do not publish a half-complete snapshot; handle per policy.

**Invocation validation error:** snapshot is valid yet input is invalid → advice can reject per contract without altering global policy.

**Advice infrastructure error:** logger, reflection, or interceptor helper fails → do not mistake this for a policy deny/allow.

**Target error:** target throws an exception → preserve/map per snapshotted rules.

If advice uses `finally` to log duration/outcome, a logger failure can alter the outcome. Establish a priority policy between target errors and auditing based on whether the concern is mandatory.

### Never let a single request alter global config

Invalid request input must never be allowed to call `store.reload(...)` simply because advice can access the provider. In the demo, the target reloaded to expose snapshot semantics; in real architecture, **config ownership** should belong to a dedicated management component.

## 25. Differences between proxy and bytecode weaving

A Java Dynamic Proxy runs its interceptor only when callers invoke the **proxy object** on an interface method exposed by the proxy. If a caller invokes the raw target directly, the interceptor does not run; immutable config and properly separated state will not make a proxy cover every call path.

```text
caller -> proxy -> advice(store.snapshot) -> target
caller -------------------------------> raw target  [bypass]
```

An AOP engine weaving **execution join points** into target bytecode can cover other paths if the class/method is within weaving scope, the pointcut matches, and the engine supports it.

**Good state design does not replace verifying interception coverage.**

### Call vs. execution

- A **call join point** at the caller observes the call site.
- An **execution join point** at the callee observes when the method body executes.
- Per-invocation state must bind to the exact event type the advice handles.
- If multiple call/execution advice wrappers surround the same operation, there may be **multiple invocation contexts**; do not blindly merge them into one.

## 26. A shared aspect instance does not automatically make the target thread-safe

Suppose the aspect separates local state properly, yet the target has a field:

```java
// Business target that is not thread-safe.
class CounterService {
    private int count;

    int next() {
        return ++count;
    }
}
```

Two threads can still lose updates inside the target. **Thread safety of the aspect and thread safety of the target are two separate issues.**

Conversely, an immutable target does not make advice safe if the advice holds a shared `currentId`. Check both sides of the interception boundary.

## 27. Per-call state around exceptions and retry

With retry advice, the `attempt` counter should be local to the **retrying caller invocation**:

```java
// Around pseudocode; failure types and proceed API are application-defined.
int attempt = 0;
Policy policy = store.snapshot();
for (;;) {
    attempt++;
    try {
        return proceed();
    } catch (TransientFailure error) {
        if (attempt >= policy.maxAttempts()) {
            throw error;
        }
        backoff(attempt);
    }
}
```

If `attempt` were a singleton field, invocation B could increment it and stop A at the wrong retry count. If config reloads while A is retrying, "snapshot once" keeps A's retry limit consistent across attempts. **That must be an intentional contract**, not an accidental side effect.

Do not retry blindly if the target has non-idempotent side effects, the operation was canceled, or the error is non-recoverable.

## 28. State can be a dedicated object, not necessarily many local variables

A complex invocation can hold:

```java
// Java 17 illustrative immutable data holder.
record CallContext(
        String operationId,
        String configRevision,
        long startedAtNanos
) { }
```

A context object created **fresh per call** and held in a local/closure remains per-invocation. However, if a singleton aspect creates `new CallContext(...)` and stores it in a shared `currentContext` field, state mixing returns.

**Naming a class `InvocationContext` does not create per-invocation scope.** Ownership, reference distribution, and lifetime decide.

### Mutable per-call object

A mutable state object dedicated to a single invocation can be valid (for instance, holding attempt counts and accumulated errors) if it is not shared improperly. When passed across multiple threads, define thread confinement or synchronization. Immutability is valuable for config, yet not every per-call working state has to be immutable.

## 29. Do not link before and after via a shared field

A split advice pair:

```text
before(call A) -> start_A
before(call B) -> start_B
after(call A)  -> needs start_A
after(call B)  -> needs start_B
```

Using `Aspect.start` lets B overwrite A. Using a single `ThreadLocal<Long>` allows nested calls on the same thread to overwrite it. Use one of:

- Around advice with a local `start`.
- Engine-supported join-point invocation context.
- Per-flow stack with proper LIFO semantics and cleanup.
- Per-invocation map with truly unique keys, bounded memory, and cleanup on all paths.
- Explicit carrier/context across async callbacks.

Never rely solely on method name, target identity, or thread ID as a fake invocation key when recursion or concurrent calls can happen.

## 30. Test deterministically instead of hoping a race shows up

Running random multi-threaded tests might not expose a shared-field bug immediately. Use `CountDownLatch` or `CyclicBarrier` to force interleaving:

```text
A: capture snapshot v1, pause before target
Reload: publish v2
B: capture snapshot v2, execute
A: resume, finish after/finally using v1
```

Tests should assert:

- A logs policy version v1 in both before and after.
- B logs v2.
- A does not read B's per-call ID.
- Reload does not mutate v1 held by A.
- Target returns/exceptions match contract.
- If validation rules change mid-flight, behavior follows the defined snapshot semantics.

A **single-threaded reentrancy test** like the demo catches several bugs, while multi-threaded tests uncover data races and publication bugs.

## 31. Test matrix

| Case | What must be verified |
| --- | --- |
| Snapshot contains immutable scalars | Unchanged after construction |
| Caller mutates `Set` passed to constructor | Policy unchanged due to defensive copy |
| Snapshot has nested mutable element | Converted to immutable or properly copied |
| Getter returns array/list | Does not expose mutable internal state |
| Valid reload | Publishes entire snapshot atomically once |
| Invalid config reload | Previous snapshot remains valid per policy |
| Two concurrent updaters | Clear revision/order rules |
| A takes v1, reload occurs, A completes | A keeps using v1 internally |
| B starts after reload | B selects v2 per policy |
| Nested invocation on same thread | Outer local state not overwritten by inner |
| Two concurrent invocations | Each call keeps its own args/timer/config |
| Shared singleton aspect | Local state isolated despite single aspect instance |
| Per-target aspect | Two calls to same target still have separate state |
| Separate before/after | Context mapped to right invocation with full cleanup |
| Thread pool reuse | Does not retain previous request's context |
| Future completes late | Separates method return from async completion |
| Retry and config reload | Attempt counts/version follow contract |
| Multi-tenant config | Policies never cross tenants; keys authenticated |
| Metadata cache after reload | Keys/invalidation account for revision |
| Logging/metric sink failure | Does not accidentally mask target error |
| Raw target bypasses proxy | Missing interception identified, not blamed on state |
| Class loader/plugin reload | Cache does not mix type identities or leak loaders |
| Emergency permission revocation | Freshness policy meets security requirements |

### Measure independent facts

A good test distinguishes:

1. **Aspect invocation count** (times advice actually ran).
2. **Target execution count** (times business logic ran).
3. **Selected config snapshot** (version/identity at entry).
4. **Per-call state** (arguments, ID, timestamp, attempt).
5. **Final caller outcome** (return/exception/async completion).

Looking at a single log line cannot tell whether a failure came from missing advice, wrong policy, or a disabled log sink.

## 32. Diagnosing corrupted config or state

**Symptom: the same call prints v1 in before and v2 in after.**

- Is `store.snapshot()` called multiple times within the same invocation?
- Is an old policy object being mutated?
- Does `version` belong to the same snapshot object as the rules?

**Symptom: request A has B's trace ID.**

- Is there a shared `currentRequestId` field?
- Is there nested advice/reentrancy?
- Is a `ThreadLocal` missing restore/remove?
- Is a callback capturing/copying the wrong context?

**Symptom: reload occasionally yields mixed policy values.**

- Are multiple mutable fields updated individually?
- Is publishing happening before validation/building completes?
- Are multiple updaters overwriting with stale revisions?
- Are mutable nested lists/maps shared from outside?

**Symptom: policy is right yet some methods are not checked.**

- Do calls go through the proxy/weaving boundary?
- Does the pointcut match the actual method?
- Is there self-invocation or raw target bypass?
- Is another module/class loader/plugin outside scope?

**Symptom: memory grows after many requests.**

- Does a singleton aspect field hold requests/arguments/results?
- Do callbacks capture large object graphs?
- Does a cache lack eviction/bounds?
- Does a per-target registry hold strong references?
- Does `ThreadLocal` remove/restore after tasks?

Classify accurately between **config consistency**, **invocation isolation**, **interception coverage**, and **lifetime management** before fixing.

## 33. Anti-patterns to avoid

1. **`final Map` is immutable enough.** The reference is `final`, yet map contents can still be mutated.
2. **Records guarantee deep immutability.** Records only make component fields `final`; elements may be mutable.
3. **`Collections.unmodifiableMap(source)` already copies.** A read-only wrapper still reflects mutations to the underlying source.
4. **Reloading config by `clear` then `addAll` on the active set.** Callers can observe intermediate states.
5. **Each config field being `volatile` makes the whole config atomic.** It does not create a multi-field transaction.
6. **Fetching config every time needed keeps it fresh.** Can create mixed-version behavior in a single invocation.
7. **Fetching config once is always safe for every security decision.** Freshness/revocation policies may require revalidation.
8. **Storing `currentId` on a singleton aspect.** Concurrency/reentrancy overwrites state.
9. **Using `AtomicReference<CurrentCall>` for all requests.** Still only a single shared slot.
10. **`synchronized` getters/setters ensure correlation.** Scope is still wrong.
11. **One `ThreadLocal` represents an invocation by default.** Nested calls/thread pools can mix state.
12. **A shared aspect cannot use local state.** Java method frames are still per-call.
13. **A per-target aspect is automatically thread-safe.** One target can still serve multiple threads.
14. **A per-call aspect isolates static fields.** Statics belong to class identity.
15. **Reading the policy revision in after via current snapshot.** May report a different revision than the one used for the decision.
16. **Metadata cache keys need only method name.** Overloads/types/loaders/revisions can poison the cache.
17. **Capturing the full request in a callback costs no lifetime.** Can retain data too long.
18. **Having a proxy means every direct/self call runs advice.** You must verify interception paths.
19. **Using immutable snapshots makes the whole system thread-safe.** Shared runtime state and targets can still race.
20. **Every invocation must construct a new policy object.** Immutable snapshots can be shared; only per-call working state needs isolation.
21. **No need to log policy version.** Hard to diagnose reloads occurring between calls.
22. **Using a local request counter and treating it as a total metric.** Locals do not aggregate.
23. **Publishing a half-valid policy when reload fails.** Callers can make wrong decisions.
24. **`Set.copyOf` always deep-copies inner objects.** It only creates an unmodifiable snapshot of the set structure; mutable elements still need handling.
25. **Immutable config inherently holds no secrets.** Generated `toString` or logs can still leak secrets.
26. **Once new config is published, all in-flight operations immediately switch to v2.** Snapshot-at-entry intentionally keeps the selected policy.
27. **Two concurrent reloads using `set` have proper business ordering.** Atomic swap does not prevent stale overwrites.
28. **Request scoping with `ThreadLocal` propagates across executors automatically.** Different threads have separate contexts.
29. **Sharing one `InvocationContext` and mutating its fields.** Naming something a context does not create ownership.
30. **Tests not throwing exceptions is enough.** Must test errors, `finally`, async, cancellation, and reload.

## 34. Checklist for implementing an aspect with reloadable configuration

1. **Classify all fields:** immutable config, shared runtime counter, target state, invocation state, or request context?
2. **Define the policy type:** which fields are required and which invariants need validation?
3. **Eliminate mutable aliases:** copy input collections, nested mutable components, and protect getters.
4. **Use immutable snapshots:** never mutate a shared snapshot.
5. **Publish safely:** use `AtomicReference` or `volatile` reference appropriately.
6. **Define reload concurrency:** single writer, CAS, or monotonic revision?
7. **Select snapshot once per invocation** when entry-consistent policy is required.
8. **Attach policy version to that invocation's context/logs**.
9. **Keep per-call state in locals/appropriate scope:** timers, arguments, retry attempts, `Throwable`.
10. **If before/after are split:** use proper invocation correlation or switch to around advice.
11. **If async:** define completion semantics, carrier, cleanup, and cancellation.
12. **If live security state exists:** specify freshness requirements; do not blindly rely on an old snapshot.
13. **Design advice ordering:** how do mapping, retry, authorization, and logging use the snapshot?
14. **Verify proxy/weaving coverage:** do all mandatory paths pass through advice?
15. **Test races/reentrancy/reload:** use latches, nested calls, and deterministic assertions.
16. **Observe memory/caches:** eviction, loader lifetime, sensitive-data retention.

Do not pick `AtomicReference` or `ThreadLocal` as unconditional rules. Choose them only after identifying **who owns the state and when readers must observe it**.

## 35. Practice exercises

1. Compile and run `AspectConfigStateDemo.java`, verifying each stdout line.
2. Why `config.copied true`? If `Set.copyOf` is removed, how could the value change?
3. Add `"B"` to the new config's `forbiddenPrefixes` and predict the result of calling `execute("B")`.
4. Change the handler to call `store.snapshot().version()` in `finally` instead of `policy.version()`. Predict the outer log line when reload occurs.
5. Add a `String currentText` field on `Advice` and use it in `finally`. Why do nested calls produce wrong output?
6. Change `Target.self.execute("in")` to `this.execute("in")`. Why is there no longer nested proxy advice in the wrapper model?
7. Use two threads with `CountDownLatch`: A reads v1 then waits, updater sets v2, A resumes. Verify A still uses v1.
8. Generate 1000 concurrent invocations through a shared advice; record call count in a `LongAdder` and per-call ID in a local variable, without a shared `currentId`.
9. Add `int attempts` to the immutable policy and a local retry attempt count in advice; reload mid-retry and describe which policy applies.
10. Add two updaters both building versions from an old revision, then propose `compareAndSet` to prevent stale overwrites.
11. Create a record containing `List<MutableRule>`; prove `List.copyOf` does not stop modifying an inner `MutableRule`.
12. Create a defensive-copy getter for `byte[]` in a policy; test that modifying the returned array does not alter the policy.
13. Create a multi-tenant policy mapping tenant → immutable policy; how do you stop tenant A from selecting B's policy?
14. Build split before/after advice using an invocation scope/stack to preserve accurate start times under recursion.
15. Use a single-thread executor serving two sequential requests; let `ThreadLocal` leak between tasks and then fix it using restore/remove.
16. Create a `CompletableFuture` completing after return; compare timing until method return vs. timing until completion.
17. Key a metrics cache by method + revision; reload rules and verify the cache does not serve stale results.
18. Design a token revocation policy: what conditions require revalidation mid-invocation instead of snapshot-at-entry?
19. Add policy version logging to the demo's error path; ensure validation errors still print the invocation's chosen version.
20. Write a QA matrix with at least one case each for defensive copy, multi-field update, nested invocation, concurrent reload, async completion, direct target bypass, and sensitive-data logging.

**Self-check:** Why is `final` insufficient for an immutable object graph? Why can `AtomicReference<Policy>` publish an intact snapshot yet fail to prevent all stale updates? If A starts on v1 and reloads to v2 while A runs, what should A's before/after print? What bug does per-invocation local state solve that a `volatile` field cannot? Does a per-target aspect guarantee separation of state for two calls to the same target? Why must request context across an executor be propagated explicitly? When is snapshot-at-entry insufficient for a security policy?

## Conclusion

**Separating immutable configuration from per-invocation state** lets AOP both **share policies safely** and **isolate each invocation's dynamic data**. Configuration must be fully constructed, defensively copied for mutable components, validated, and **published as a whole snapshot**; each advice invocation should generally **read one snapshot at entry** and attach the version to its own local/context. Timestamps, inputs, attempts, results, and errors should belong to the specific invocation rather than living in shared mutable fields.

In systems with reloads, multiple threads, nested calls, or async callbacks, you must distinguish **snapshot consistency**, **config freshness**, **request/task context**, **true shared state**, and **interception coverage**. No single Java primitive or single aspect scope solves all of them. Sound design always starts from the question: **who owns this data, how long does it live, who updates it, and which version must readers see?**
