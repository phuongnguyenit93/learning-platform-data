# Pitfall: Adding Too Much Hidden Behavior Makes Programs Hard to Understand

Aspect-Oriented Programming (AOP) helps centralize cross-cutting behaviors into aspects, select application sites via pointcuts, and insert advice into the execution flow through weaving or interception. This mechanism is useful when the same technical responsibility appears in many places. However, if a seemingly simple call is affected by many advices without an explicit contract, **visible code and actual behavior can diverge significantly**. That is the design pitfall of "adding too much hidden behavior."

For example, a `charge(amount)` call in source code might be wrapped by advice for auditing, timing, context switching, precondition checks, transaction management, retries, exception translation, and logging. Someone reading the method cannot immediately tell the execution order or how many times the business logic runs. If one advice automatically retries charging after an uncertain failure, side effects can happen twice. If another swallows exceptions, the caller can misread the transaction outcome. Even though each advice was written "for reuse," the overall system becomes unpredictable.

This article focuses on **AOP in general**, at both foundational and advanced levels: how to spot hidden behavior, control pointcut scope, manage advice ordering, avoid unintended semantic changes, trace execution flows, test thoroughly, and choose maintainable designs. Exact syntax and applicability depend on the AOP tool and weaving mode, so never assume all tools support the same join point kinds.

## 1. What actually constitutes "hidden behavior" in AOP?

In AOP, a **join point** is an execution point where additional logic can apply; a **pointcut** describes a set of join points; **advice** runs before, after, or around selected points; an **aspect** packages the concern and its application rules. **Weaving** combines aspect logic with the program, whereas some implementations use proxies/interceptors to route calls at runtime.

"Hidden behavior" is not inherently bad: it is simply the property that a reader of a method body does not see all the AOP-added logic inline. The risk level depends on **what the advice alters**, **how discoverable its scope is**, and **whether developers can verify actual runtime behavior**.

Behaviors can be grouped by level of intervention:

| Level | Examples | Risks to control |
| --- | --- | --- |
| Relatively passive observation | Counting calls, recording duration, emitting traces | Performance overhead, logger failures, sensitive data, double counting |
| Context modification | Setting correlation IDs, opening/closing scopes, thread context | Context leaks, wrong cleanup order, lost context in async flows |
| Call-path control | Blocking on missing preconditions, rate limiting, caching | May skip the original method or return a different result |
| Transaction/retry control | Retries, timeouts, transaction boundaries, fallbacks | May re-run non-idempotent tasks or mask errors |
| Data/semantic modification | Modifying arguments, return values, exceptions, or side effects | Business contract altered outside the method code |

Even observational advice has side effects if synchronous logging slows execution, failed logging throws exceptions, or metrics use unbounded cardinality. Therefore, the label "observational" is never a license to skip testing.

"Hiddenness" arises because the call in code and its extensions live in separate places. **Hard-to-understand complexity** arises when readers cannot answer: *which advice is running, why is it running, does it run before or after other advice, and can it alter outcomes or original invocation counts?*

## 2. Typical scenario: one call, many behavioral layers

Suppose a caller invokes `processor.execute(request)`, while the same join point is wrapped by advice for input guarding, auditing, timing, and retries.

The actual runtime flow may look like:

```text
Caller
  |
  v
Advice A: precondition check
  |
  v
Advice B: start audit record
  |
  v
Advice C: start timer
  |
  v
Advice D: retry/fallback
  |
  +--> Target: execute(request)
  |       |
  |       +--> side effects / exception / return
  |       |
  |       +--> may be invoked again if D retries
  |
  v
Advice C: stop timer
  |
  v
Advice B: finish audit record
  |
  v
Caller receives result or exception
```

This is **one hypothetical configuration** for illustration. Real ordering must be determined by the definitions and application mechanics of the tool in use; never assume every AOP engine orders advice like this diagram.

Now ask the questions the original method code cannot answer:

- Does an audit record describe **one logical request** or **each retry attempt**?
- Does the timer measure **the whole retry sequence** or **a single attempt**?
- If the target already wrote data yet threw a timeout before returning confirmation, will retrying duplicate side effects?
- When precondition advice rejects a call, does auditing record the rejection?
- If the log exporter fails, does observational advice fail the business request?
- If two advices both translate exceptions, which exception reaches the caller?
- If the target calls another internal method on itself, does that call actually pass through interception?

Each question requires an answer backed by **behavioral contracts and tests**, not by feeling "AOP takes care of everything."

## 3. Signs that AOP has introduced too much implicit behavior

### 3.1. Inability to deduce impact while reading or debugging a call path

You see a tiny method, yet a bug or unexpected return value appears only under real weaving configuration. Unit tests calling the object directly via another path pass normally. This can happen because direct calls bypass a proxy, class loaders differ, pointcuts fail to match in test setup, or advice ordering changed.

A particularly telling sign is when debugging forces you to open dozens of config files, aspects, and agent lists just to find out why a method ran twice, threw a different exception, or altered data.

### 3.2. Every aspect turns into a dumping ground for new features

An aspect that started out only timing calls later gains authorization checks, auditing, caching, and fallbacks just to "reuse the existing pointcut." Now one aspect has multiple **independent reasons to change**, making it hard to verify and hard to roll back. Lines of business code may drop, while coupling and reasoning cost rise.

Separate concerns by distinct contract: timing concern, audit concern, retry-control concern. Yet splitting into multiple aspects is still insufficient if their dependency order is ambiguous or pointcuts are overly broad. Constrain application sites and document interactions.

### 3.3. Speculative pointcuts

A pointcut selecting every method starting with `save`, `validate`, or every method in a large package can accidentally pick up new join points whenever someone renames a class or adds a function. Method names and source locations are **structural traits**, never guarantees of shared semantics.

To apply a technical policy to a specific set of operations, describe the **target operation set** via meaningful criteria and write tests asserting both included and excluded cases.

### 3.4. Advice silently alters the return/exception contract

Around advice may call the target zero times, twice, modify arguments, or catch exceptions and return default values. That may be valid designed behavior for a specific concern, yet when hidden and undocumented it is dangerous.

Callers need to know if an operation may be retried, short-circuited before reaching the target, served from cache, or have exceptions translated. **Semantic changes must be treated as API/contract changes**, even when implemented via advice.

### 3.5. Bugs appear only when multiple advices interact

Advice A works alone, Advice B works alone, yet A + B causes:

- Duplicate traces or extra spans on nested execution.
- Timers measured outside the intended boundary.
- Transactions closing before advice reads the returned data.
- Retries repeating a non-idempotent side effect.
- Context cleanup in the wrong order, leaking data to another request.
- Deadlocks when logging advice acquires the same lock or depends on an intercepted operation.

The root issue lies in **interaction and ordering**, not necessarily inside any single advice in isolation.

## 4. AOP mechanisms affect observability and traceability

Hidden behavior cannot be judged solely by the word "AOP"; inspect how it is applied.

| Application mechanism | What helps traceability | Common risks |
| --- | --- | --- |
| Compile-time weaving | Woven classes can be saved/inspected; reproducible builds | Running code differs from visible source; hard to deduce without weave maps |
| Post-compile weaving | Input and output artifacts available to diff | May weave unintended code; affects metadata/signatures or binary compatibility |
| Load-time weaving | Agent/config can be toggled or swapped per environment | Two environments with the same JAR but different agents/configs behave differently |
| Runtime proxy/interception | Clear wrapping point when wiring is explicit | Some calls bypass the proxy; multiple proxy layers can nest |

**Remember:** some mechanisms intercept only method executions; others handle calls, constructors, field accesses, or additional join point kinds. Never describe all advice as if it applies on every call path.

In particular, with proxies intercepting only calls through a wrapper object, direct calls to the target or self-invocations may bypass the wrapper. With bytecode weaving, behavior depends on join point kinds, weaving timing, and class loaders. Tests must use **the real production call path** to prove where advice applies.

Understandability also depends on whether tooling outputs woven class/join point lists, advice match stats, ordering configs, and execution traces. When supported, keep those reports alongside release artifacts or test reports.

## 5. Permit hidden advice only within a "behavioral budget"

To prevent designs from becoming increasingly unpredictable, a team can require a **contract per concern** with minimal fields:

| Field | What to specify |
| --- | --- |
| Purpose | What does the aspect add and who owns this responsibility? |
| Scope | Which join points must receive it and which must be excluded? |
| Mechanism | Compile-time, load-time, post-compile, or proxy/interception? |
| Timing and order | Before/after/around, and in what order relative to other advice? |
| Target invocation | Called once, skippable, or retried? Under what exact conditions? |
| Return and exceptions | Preserved, translated, or suppressed? How do callers know? |
| Side effects | Logging, network, I/O, transactions, cache—what data is mutated? |
| Failure policy | Does a failure in the advice itself fail the original operation? |
| Concurrency/async | How are shared state and context propagated and cleaned up? |
| Evidence | Pointcut, order, semantics, log/trace, and resource-cost tests |

If an important field cannot be explained clearly, the application scope may be too broad or you may be hiding a responsibility that belongs as an explicit call.

Example contract for timing advice:

> "Observes only calls in operation group X without altering arguments, results, or exceptions; starts timer before the original call, records result in `finally`, never retries; metric export errors follow the defined failure policy; timer measures one full call; records bounded data without sensitive fields."

Even this contract must answer: when another retry around advice wraps outside/inside the timer, is "one full call" one logical request or one attempt? **Advice order must be verified together with unit-of-measure definitions.**

## 6. Java 17 example: seeing the exact order of two advice layers

The Java snippet below uses a **JDK dynamic proxy** to illustrate interception and wrapper ordering. It is a standalone runnable example exposing the call chain; it is not a general-purpose code weaver and does not represent every join point kind across AOP systems.

The program uses a task that can succeed or throw. Two layers labeled `audit` and `metrics` merely append markers to an in-memory list to observe order, rather than implementing real auditing or metrics collection.

Save as `HiddenAdviceDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.List;

public class HiddenAdviceDemo {
    @FunctionalInterface
    public interface Task {
        String run(String input);
    }

    static Task surround(Task target, String name, List<String> events) {
        return (Task) Proxy.newProxyInstance(
                Task.class.getClassLoader(),
                new Class<?>[] { Task.class },
                (proxy, method, args) -> {
                    if (!method.getName().equals("run")) {
                        return method.invoke(target, args);
                    }

                    events.add(name + ":before");
                    try {
                        Object result = method.invoke(target, args);
                        events.add(name + ":after");
                        return result;
                    } catch (InvocationTargetException ex) {
                        events.add(name + ":error");
                        throw ex.getCause();
                    }
                });
    }

    static void execute(Task task, String input) {
        try {
            System.out.println("Result: " + task.run(input));
        } catch (IllegalArgumentException ex) {
            System.out.println("Error: " + ex.getMessage());
        }
    }

    public static void main(String[] args) {
        List<String> events = new ArrayList<>();

        Task core = input -> {
            events.add("core");
            if (input.isBlank()) {
                throw new IllegalArgumentException("blank input");
            }
            return "accepted:" + input;
        };

        Task observed = surround(
                surround(core, "audit", events),
                "metrics",
                events
        );

        execute(observed, "A");
        execute(observed, "");
        System.out.println("Trace: " + String.join(" | ", events));
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac --release 17 HiddenAdviceDemo.java
java HiddenAdviceDemo
```

Deterministic stdout:

```text
Result: accepted:A
Error: blank input
Trace: metrics:before | audit:before | core | audit:after | metrics:after | metrics:before | audit:before | core | audit:error | metrics:error
```

**Explanation:**

1. In `observed`, the `metrics` wrapper sits **outside** the `audit` wrapper, so `metrics:before` runs before `audit:before`; on success, `audit:after` happens before `metrics:after`.
2. When input is empty, the core method throws `IllegalArgumentException`. Reflection wraps the exception in `InvocationTargetException`; the wrapper unwraps it via `ex.getCause()`, so the caller receives the original error, with no `:after` record on the error path.
3. Each call invokes the core method exactly once in this example. If retry advice were added, invocation counts and side-effect idempotency would have to be re-verified.
4. Wrapping in `main` is an **explicit assembly point** exposing the two behavior layers. In systems using pointcuts/weaving, assembly is done by the AOP mechanism; provide equivalent documentation or tracing tools.
5. `ArrayList` serves only this sequential demo. With multiple threads, pick thread-safe data structures and context propagation strategies. Never use an unsynchronized list as a shared production log.

If the order is swapped to `surround(surround(core, "metrics", events), "audit", events)`, `audit` becomes the outer layer. Business return values may stay identical, yet **event ordering, measured durations, and failure semantics can change**. That is why advice ordering must never be treated as a minor detail.

## 7. Comparing before and after controlling hidden behavior

Consider the same business operation `saveDocument`.

**Hard-to-understand design:** a simple method gets matched by pointcuts across many aspects: auto-caching, retries, auditing, timing, exception translation, and notifications. Aspect listings are scattered; ordering is undocumented and no tests check how many times the target runs. Anyone editing the method cannot tell the consequences of adding a file-write step.

**Easier-to-understand design:** the business method directly expresses domain-meaningful steps; technical concerns carry explicit contracts; join point lists and ordering are recorded at configuration/weaving points; tests verify cross-advice interactions. Behaviors strongly affecting semantics (like retrying an operation with side effects) are exposed in the API or organized as explicit calls when needed.

| Property | Uncontrolled hidden behaviors | Contracted AOP behaviors |
| --- | --- | --- |
| Readability | Must guess and hunt across many aspects | Pointcuts, order, and policies known from docs/config |
| Changeability | Editing one aspect causes unexpected ripple effects | Clear owner, bounded scope, positive/negative tests |
| Debugging | Easy to miss advice when reading source and stack traces | Trace or map of applied advice available |
| Exceptions | Altered or swallowed without caller awareness | Tested propagation/translation contract |
| Performance | Overhead accumulates across many join points | Defined overhead budget and representative benchmarks |
| Deployment | Environments may differ in agents/weaving | Version, mode, and startup config explicitly tracked |

To emphasize: "having a contract" does not mean removing all AOP capabilities. It makes cross-cutting effects **discoverable, understandable, measurable, and testable**.

## 8. Advanced issues when multiple aspects interact

### 8.1. Advice order is not commutative

Two advices A and B may look independent, yet in general `A(B(target))` is not equivalent to `B(A(target))`.

For instance, placing a timer **outside** retry advice measures total time across all attempts and backoffs; placing a timer **inside** retry measures each attempt individually. Placing audit inside retry can log a record per attempt; placing it outside can log one request-level record. Either choice can be useful depending on goals, but it must be chosen deliberately.

If your AOP toolkit provides precedence/order declarations, manage them as part of the contract. If ordering cannot be expressed clearly enough, consider encapsulating related interactions in an explicit component or avoiding designs sensitive to implicit order.

### 8.2. Retries, timeouts, and non-idempotent side effects

Advice can cause an original method to execute multiple times. Pure reads carry lower risk; sending emails, debiting funds, writing files, or calling side-effecting APIs can cause duplicates on retry. **AOP does not automatically guarantee idempotency or exactly-once semantics.**

If retries are required, define retryable errors, attempt caps, wait intervals, idempotency keys, deduplication mechanisms, and transaction states. When rules are tightly bound to a specific use case, an explicitly invoked retry API often makes logic clearer than a broad aspect.

Timeouts must also distinguish **stopping waiting** from **stopping execution**. An advice reporting timeout does not guarantee the underlying task stopped or side effects rolled back; that depends on lower-level cancellation mechanics.

### 8.3. Exception translation and failure policies

Observational advice typically logs an error and rethrows the original error. If logging fails during exception handling, the secondary error can mask the business exception. Establish priority: which error is primary, which is supplemental, and whether metric-channel failures should abort the task.

For around advice, a conceptual pattern used when cleanup is required:

```text
before
try:
    result = proceed to the original invocation
    return result
finally:
    release context or record completion
```

This is **pseudocode**, not universal syntax across all AOP tools. It merely illustrates the cleanup principle for both success and exceptions; error handling inside `finally` must still be designed so it never accidentally masks the original exception.

### 8.4. Thread-scoped context and asynchrony

`ThreadLocal` can carry context across synchronous calls, yet async tasks or thread hops lose context unless propagated explicitly. Conversely, failing to clean up `ThreadLocal` leaks data into subsequent requests when threads are pooled.

When using aspects to open/close trace or security contexts, distinguish **returning from the method call** from **completing async work**. If a method returns an object representing an unfinished task, advice running right after method return does not necessarily mean "the work is done." The contract must state which completion point is observed.

### 8.5. Reentrancy and accidentally intercepting infrastructure

If a pointcut matches methods called by the logger or metric exporter itself, advice can recursively trigger itself. Outcomes include infinite loops, duplicate logs, stack overflows, or load amplification. Exclude infrastructure from pointcuts or use verified guard/reentrancy controls.

Never inspect only method names; verify actual join point lists and nested invocation scenarios to ensure guards do not suppress legitimate calls.

### 8.6. Shared state and concurrency

An aspect holding shared state across calls can introduce race conditions when updating counters, caches, maps, or correlation state. For metrics, use primitives or collectors designed for concurrency, and never store per-request data in unsynchronized shared fields.

You cannot infer from "advice runs around each method" that each advice gets its own instance. Lifecycle/instance semantics depend on the AOP language and framework; absent explicit isolation, audit concurrency and state scope carefully.

## 9. Designing verifiable pointcuts

A safe pointcut states **why** a join point is in scope, not just what it looks like. For example, "every method prefixed with `get`" is too broad for default sensitive-data logging; a defined group of operations with an explicit observation contract and data-exclusion policy is far clearer.

A test suite should cover:

- **Positive cases:** invoke exact join points that must receive advice and assert exact invocation counts.
- **Negative cases:** utilities, internal methods, sensitive-data handlers, or out-of-scope classes must not be matched.
- **Boundary cases:** overloaded methods, same name in different packages, subclasses, generic bridge methods, self-invocation, and cross-classloader callers if used.
- **Failure cases:** target throws checked/unchecked exceptions, advice throws errors, method never starts due to a guard, or calls are retried.
- **Evolution cases:** adding a new method whose name matches a wildcard pattern does not silently expand aspect reach beyond the contract.

Not every tool supports every join point in that list. Test the cases actually applicable to your AOP mechanism; what matters is testing **both must-match and must-not-match sets** on the real woven artifact or real proxy/runtime path.

An effective management practice is keeping a **registry mapping concern → pointcut → advice → application sites → owner**. When releasing artifacts, record toolchain version and weaving config so anyone can reproduce exact observed behavior.

## 10. Testing integrated behavior, not just isolated advice unit tests

Unit testing a single advice in isolation does not prove `A + B + C` behaves properly when stacked together. Include execution-level tests:

| Test group | What to assert |
| --- | --- |
| Semantics | Toggling observational advice produces identical returns and exceptions; original task is unaltered |
| Invocation count | Target runs the exact expected number of times; if retries are allowed, counts match policy |
| Ordering | Before/after/error/cleanup occur in specified sequence |
| Pointcut coverage | Only declared join points are intercepted; negative cases trigger no advice |
| Error handling | Original exceptions are preserved or translated per contract; advice errors do not unexpectedly mask primary errors |
| Concurrent execution | No races, lost context, or cross-request state leaks |
| Async completion | If returning a future result, advice observes the contracted completion milestone |
| Resource usage | CPU, allocations, GC, I/O, and p95/p99 latency stay within thresholds under representative load |
| Deployment parity | Build/test and production runtime actually use the same mode, weaver/agent version, and required config |

For aspects designed purely for observation, **before–after behavioral equivalence testing** is a very valuable standard. For aspects intentionally changing semantics, test that exact change as part of the API; you cannot demand strict equivalence while ignoring the design goal.

Provide fixtures that collect event ordering deterministically, like the Java example above. Trace assertions can pinpoint which exact advice layer shifted. In production, attach correlation IDs and structured logging, while avoiding logging parameters or return values containing sensitive info.

## 11. Tracing when runtime behavior diverges from source

A practical debugging workflow:

1. **Reproduce from the real entry point.** Ensure callers go through the proxy or woven bytecode, with the right config and runtime variant.
2. **Identify the AOP mechanism.** Ask whether it is build-time, post-compile, load-time, or runtime interception; note tool versions, agents, class loaders, and settings.
3. **List applied aspects.** Rely on weaving reports, instrumentation logs, pointcut matches, or real system traces where available. Never guess from source alone.
4. **Reconstruct before/around/after order.** Draw the call chain from outside in; identify which advice can skip, retry, alter arguments, or change returns/exceptions.
5. **Compare paths with and without advice.** Use a controlled baseline with identical inputs and data to check semantics and side effects. Never disable mandatory security aspects outside controlled test environments.
6. **Check invocation counts.** Distinguish one logical request, one attempt, and one join point; count target invocations and external calls to spot duplicates.
7. **Check secondary errors.** Did a logger, telemetry sink, context cleanup, or exporter fail before the original error propagated?
8. **Check performance and concurrency.** Inspect latency, allocations, GC, queues, or profiles when suspecting advice causes slowdowns or races.
9. **Document findings.** Update pointcut/advice contracts and regression tests rather than merely patching one run path.

Stack traces help, yet do not always reveal full pointcut structure. Some weaving tools transform bytecode or generate wrappers that obscure traces; combine stack traces with configuration and runtime evidence.

## 12. How to reduce hidden behavior while keeping AOP's benefits

**Restrict one aspect to one cohesive concern.** If an aspect handles caching, retries, auditing, and altering business rules all at once, split responsibilities. After splitting, re-establish ordering and interactions—do not merely split files.

**Narrow pointcuts.** Select join points based on meaningful technical boundaries or approved contracts. Define exclusions and write negative tests to stop new methods from being caught accidentally.

**Expose application boundaries.** Even when AOP applies automatically, architecture needs documentation or a map of "method group X → advices Y, Z" for reviewer traceability. If tooling cannot list it automatically, maintain a concise table reviewed alongside code.

**Keep domain rules visible.** Decisions like pricing, transaction approval, or refund conditions usually belong in explicit domain policies/services or direct calls. Put them in an aspect only when truly cross-cutting with an appropriate contract and well-understood limits.

**Limit around advice that can alter control flow.** Observational advice should preserve results/exceptions and avoid re-calling targets. Advice empowered to retry, short-circuit, cache, or fall back must undergo semantic-level review because it directly affects execution count and side effects.

**Allow controlled disabling for diagnosis.** In test environments, toggling individual concerns independently helps isolate root causes. Never disable mandatory protective aspects in production by default to debug; prefer test fixtures and approved diagnostic modes.

**Consider decorators or explicit calls.** When application sites are few or behavioral ordering is core business logic, a decorator chain wired at a composition root can be easier to read than broad pointcuts. AOP remains valuable when behavior spans many join points and the application mechanism is well governed.

**Produce operational evidence.** Advice counts, error rates, CPU, allocations, p95/p99 latency, dropped telemetry, queue depth, and retry counts reveal anomalies invisible in source code. Choose metrics fitting the concern without letting instrumentation itself become a bottleneck.

## 13. Mistakes when trying to "fix" hard-to-understand behavior

| Quick-looking fix | Why it falls short | Better improvement |
| --- | --- | --- |
| Only adding comments on target methods | Comments go stale when pointcuts change | Document contracts at config source and enforce via tests |
| Only giving the aspect a clearer name | Does not solve ordering or side effects | Specify scope, semantics, failure policy, and precedence |
| Merging multiple aspects into one file | Still mixes multiple reasons to change in one unit | Split by concern and govern interactions |
| Intercepting all methods then branching with `if` inside advice | Interception scope is too wide and overhead hard to gauge | Narrow the pointcut up front |
| Testing only success paths | Misses retries, exceptions, and cleanup | Test errors, negative cases, concurrency, and async |
| Disabling one advice and declaring root cause found | May merely change ordering and hide symptoms | Trace full call chain, compare paired baselines, count target calls |
| Printing all inputs/outputs for debugging | Risks data leaks and high overhead | Structured logging, data minimization, policy-based sampling |
| Assuming all advice is "transparent" | Retries/caching/short-circuiting intentionally alter semantics | Clearly classify observational vs. control advice |

Certain design additions should be treated like API changes: if adding an aspect makes a method callable twice, return cached values, or change exception types, review and test for caller impact rather than judging by the aspect's line count.

## 14. Pre-deployment aspect review checklist

- [ ] The aspect has **one clear concern** and one accountable owner.
- [ ] Pointcuts rest on an explicit application contract, listing in-scope and out-of-scope cases.
- [ ] Exact interception/weaving mechanism and join point limits are understood.
- [ ] Ordering with other advice is documented and key ordering constraints are tested.
- [ ] Target invocation count is defined: once, multiple times, or skippable.
- [ ] Return values and exceptions are preserved or transformed per public contract.
- [ ] Side effects introduced by advice are disclosed: logs, network, cache, transactions, retries, tracing.
- [ ] Advice failure policy is explicit, especially for logging/telemetry/cleanup errors.
- [ ] Pointcuts cannot self-intercept advice infrastructure and cause recursion or duplication.
- [ ] State/concurrency and async contexts are tested on real execution paths.
- [ ] There is a way to inspect which advice applies at a given site and trace during debugging.
- [ ] Overhead is measured under representative load if advice sits on a hot path.
- [ ] Integration tests verify semantics when multiple advices stack together.
- [ ] Runtime environment uses the exact versions, artifacts, and configs tested.

**Practical principle:** AOP delivers value when it makes cross-cutting responsibilities easier to maintain **without turning critical behavior into a mystery**. Whenever adding an advice, always know where it runs, when it runs, in what order, what it may change, and how to prove it. If those questions have no answers, hiding more behavior behind pointcuts will only make the program harder to understand even if method bodies have fewer lines.
