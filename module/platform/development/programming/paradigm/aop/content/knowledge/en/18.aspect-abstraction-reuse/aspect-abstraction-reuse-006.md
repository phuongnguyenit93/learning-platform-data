# Designing Clear Configuration Interfaces for Aspects in AOP

## 1. The problem to solve

In **Aspect-Oriented Programming (AOP)**, an **aspect** encapsulates cross-cutting logic such as logging, metrics, auditing, authorization, transactions, caching, validation, or retries. A **pointcut** selects **join points** compatible with the AOP tool's model; **advice** executes behavior at the selected points.

When there is only one aspect and one fixed application point, hardcoding values looks quick:

```text
TraceAspect:
  target = "all methods"
  enabled = true
  logFullArgs = true
  failureMode = "ignore"
  maxRetry = 5
```

Yet as soon as multiple business teams share logic, that approach creates problems:

- It is unclear who is allowed to choose the application scope.
- A pointcut change can accidentally advise loggers, audit sinks, or security-sensitive methods.
- String-based `"failmode"` configs invite typos caught only at runtime.
- “Disable logging” gets mistaken for “disable mandatory validation”.
- Callers do not know whether an audit failure blocks business execution.
- Aspects sharing helpers interpret ordering, exceptions, and timeouts inconsistently.
- Updating config across threads can let an invocation observe half-old, half-new settings.
- Defaults can silently alter contracts on upgrades.
- Reading a config file alone does not show which classes were actually woven.

**A clear aspect configuration interface** is a contract defining **valid options**, **meanings**, **defaults**, **constraints**, **effective timing**, and **verification paths** for each option so configuration changes never produce surprising behavior.

In this article, an “interface” may be a typed Java API, a record/configuration object, schema-validated properties/XML/YAML, a builder, a management API, or a tool-supported pointcut expression. **There is no universal configuration format across all AOP engines.** The goal is designing a tool-independent contract and mapping it accurately onto the real interception mechanism.

## 2. Learning objectives

By the end of this article, learners can:

1. Partition aspect configuration into **scope**, **behavior**, **ordering**, **lifecycle**, and **operations**.
2. Design **meaningful types**, enums, immutable value objects, and validation checks.
3. Distinguish configuring a **pointcut** from configuring an **advice policy**.
4. Document default behaviors, disabled states, and failure modes explicitly.
5. Manage configuration of **abstract aspects** and concrete aspects reusing shared behavior.
6. Avoid confusing **proxy interception** features with **compile-time/load-time weaving**.
7. Understand why precedence, retries, timeouts, context, and log masking belong to the contract.
8. Design and test safe configuration updates under concurrent invocations.
9. Know the limits of XML pointcut configuration in a supporting tool.
10. Write a runnable Java 17 example verifying typed config, operation selection, best-effort/fail-closed behavior, exception paths, and bypasses.

## 3. What must a good configuration interface answer?

A configuration specification should cover at least:

| Area | Question |
| --- | --- |
| Identity | Which aspect owns this config? Does it have a version and owner? |
| Applicability | Which operations/join points are selected? What is included/excluded? |
| Binding | Which args, targets, signatures, annotations, or runtime contexts does advice need? |
| Behavior | Does advice only observe, or can it block, edit args, retry, or return fallbacks? |
| Failure | Do auxiliary dependency errors affect target returns/exceptions? |
| Ordering | When multiple aspects match, which sits outer vs. inner? |
| Lifecycle | Is config immutable, per instance, per request, or global? |
| Defaults | If an option is omitted, what is the exact behavior? |
| Validation | Which values are valid, and when are they checked? |
| Security | Who may edit scope or disable the aspect? Is sensitive data involved? |
| Change model | Does config apply immediately, to new invocations only, or require restart/reweave? |
| Evidence | Is there a way to inspect *effective configuration* and verify coverage? |

**Key takeaway:** an interface is clear when *users do not have to read the implementation to understand behavioral consequences*. Names like `enabled` or `timeout=1000` are insufficient without knowing **what is enabled**, **1000 in what units**, and where it applies.

## 4. Separating five configuration groups

### 4.1. Scope configuration

Example:

```text
aspectId = order-tracing
joinPointKind = method-execution
include = OrderService.submit, OrderService.cancel
exclude = TraceSink.write
boundary = woven-method-execution
```

This is an illustrative schema, **not the configuration syntax of any specific AOP tool**.

Defining scope requires knowing **join-point kind** and **interception boundary**. Saying “applies to all services” does not verify runtime coverage.

### 4.2. Behavior configuration

```text
emitStart = true
emitSuccess = true
emitFailure = true
captureArguments = allowlisted-fields-only
onObserverFailure = BEST_EFFORT
```

These choices do not decide whether a method matches the pointcut; they decide **what advice does once triggered**.

### 4.3. Ordering configuration

```text
outermost: Authorization
middle: Transaction
innermost: DiagnosticTrace
```

This is an intended precedence diagram, not a claim that every engine supports the same syntax. Advice position affects whether errors are seen, whether transformed results are seen, or whether short-circuiting happens.

### 4.4. Lifecycle and context configuration

```text
configScope = application-snapshot
invocationState = per-invocation
traceContext = propagate-with-task
guardContext = local-emission-only
```

Do not mix relatively stable **configuration data** with **per-invocation state** such as start time, current depth, or correlation ID.

### 4.5. Operational configuration

```text
observerTimeout = PT250MS
maxAttempts = 1
maxEventBytes = 4096
failurePolicy = BEST_EFFORT
```

These are **illustrative values** demonstrating field semantics, **not default recommendations for every system**. Pick numbers based on business requirements, actual overhead, and failure models.

## 5. Design principle: separate selection from policy

A sound structure might look like:

```text
AspectDefinition
  |
  +-- SelectionSpec
  |     joinPointKind
  |     includeRules
  |     excludeRules
  |     dynamicConditions
  |
  +-- AdvicePolicy
  |     enabled
  |     eventKinds
  |     failureMode
  |     transformOrObserve
  |
  +-- OrderingSpec
  |     relativePrecedence
  |
  +-- RuntimeSpec
        timeouts
        sampling
        contextPropagation
        lifecycle
```

**Selection** answers “where”; **policy** answers “what to do”.

Separating them brings benefits:

- Reuse identical audit behavior for Order and Payment with different selections.
- Keep pointcuts intact while changing how events are recorded.
- Review scope edits as coverage changes.
- Review exception/fallback edits as API contract changes.
- Lock certain options in production profiles while still allowing sampling tweaks.

### 5.1. Options easily placed in the wrong group

```text
enableAudit = false
```

This statement is ambiguous. It could mean:

1. Do not weave the audit aspect.
2. Pointcut selects zero invocations.
3. Advice still runs but emits no events.
4. Events are buffered internally but not sent to the sink.
5. Disable metrics only, keeping mandatory audit on.

A clear interface uses separate names/contracts for these meanings, such as `auditSinkEnabled`, `traceSamplingEnabled`, `aspectScopeEnabled`, and restricts permissions for disabling mandatory safeguards.

## 6. Choose strong types over ambiguous strings

Poor configuration example:

```text
mode = "beSt-effrot"
retry = "-2"
timeout = "100"
scope = "*"
```

When everything is a `String`, errors surface far from where operators enter configuration.

Better alternatives:

- `enum FailureMode { BEST_EFFORT, FAIL_CLOSED }`.
- `Duration` for timeouts, with positivity and upper-bound checks.
- Validated integers for max attempts.
- `Set<OperationId>` instead of a comma-separated string with unclear escaping.
- `boolean` for genuinely binary choices.
- A `SelectionSpec` object explicitly expressing includes/excludes.
- A `ConfigStage` enum when compile/weave/load/runtime stages must be distinguished.

### 6.1. Not every boolean is self-explanatory

```text
strict = true
```

What does “Strict” mean? It could mean strict validation, fail-closed auditing, narrow selection, or forbidding fallbacks.

Better names:

```text
rejectInvalidArguments = true
onAuditSinkFailure = FAIL_CLOSED
allowFallback = false
```

Even then, full comprehension requires **semantic documentation**, not just nice variable names.

### 6.2. Use explicit units

```text
timeoutMillis = 500
```

is better than `timeout=500`; yet in a Java API, `Duration.ofMillis(500)` communicates units unambiguously and simplifies validation.

A typed config should reject `Duration.ZERO` or negative durations if timeouts must be positive, rather than silently turning them into undocumented “no timeout” behavior.

## 7. Immutable configuration and consistent snapshots

Configs are read far more often than written. Mutating fields individually on a shared object:

```text
Thread A: reads enabled=true
Thread B: sets failureMode=FAIL_CLOSED
Thread A: reads failureMode=FAIL_CLOSED
Thread B: sets enabled=false
```

allows an invocation to observe a state combination **never published as a complete config version**.

A safer design:

1. Read raw configuration input.
2. Parse and validate **completely**.
3. Construct an immutable `AspectConfig`.
4. Atomically publish a reference to the new config.
5. Each invocation acquires **one snapshot** at entry and uses it throughout.

In Java, a `record` with immutable or defensively copied components makes config objects clearer. Remember that **records are only shallowly immutable**: if a component receives a mutable `Set` or `List` from the caller, perform defensive copies such as `Set.copyOf`.

### 7.1. Immutable config differs from invocation state

Never put `currentDepth`, `startedAt`, `lastException`, or `retryAttempt` inside `AspectConfig`. Those belong to individual calls and have different lifecycles.

### 7.2. Atomic publication cannot fix everything

Atomically swapping a config reference does not alter **already-woven points** or add/remove method signatures. It only ensures behaviors **reading config at runtime** observe a consistent snapshot. Weaving scope may have been fixed earlier.

## 8. Validating values right at the configuration boundary

A validator should reject:

- `null` in required fields.
- Empty or whitespace-only operation names.
- Duplicate IDs unless explicitly permitted.
- Unsupported enum values.
- Negative timeouts or values exceeding policy limits.
- Zero/negative retry attempts when the contract requires at least one try.
- Enabling fallback without a valid fallback policy.
- Enabling mandatory audit without required sink/credential config.
- Contradictory include/exclude scopes under policy rules.
- Precedence cycles across aspects.
- Configs requesting capture of disallowed data.
- A rule depending on feature A while feature A is disabled.

### 8.1. Parse, validate, activate are three phases

```text
raw input
   -> parse syntax
   -> semantic validation
   -> construct immutable config
   -> verify compatibility with deployed weaver
   -> publish/activate
```

Successful parsing does not prove **pointcuts match join points** or that aspects have runtime authority. Semantic validation and integration verification remain necessary.

### 8.2. Checking cross-option dependencies

For example:

```text
if retryEnabled:
    maxAttempts >= 2
    operation must be safe to retry or protected by idempotency
```

The second condition cannot be proven from a boolean alone. It needs API metadata, business contracts, or an allowlist of eligible operations. A good interface never promises that syntactically valid config implies safe retries.

## 9. Defaults must be published, never accidental

For example, a tracing policy might choose:

| Option | Illustrative default | Must explain |
| --- | --- | --- |
| `enabled` | `false` | Disables emission or disables interception? |
| `selected operations` | empty set | Selects zero operations when unspecified |
| `failure mode` | `BEST_EFFORT` | Observer errors do not fail business within permitted bounds |
| `argument logging` | disabled | Does not log full input data |
| `sampling` | 100% or 0% by goal | Percentage units and decision rule |
| `max attempts` | 1 | No automatic retries, preventing duplicated side effects |
| `output redaction` | mandatory | Cannot be disabled when sensitive info is present |
| `config reload` | restart-required | Guarantees when changes take effect |

These are **suggested choices for contract discussion**, not “universal right defaults for every aspect”. For authorization, “disabled by default” can be extremely dangerous; security policies must be designed around trust boundaries and fail-safe behavior.

### 9.1. Changing a default is a compatibility change

If a new release changes `maxAttempts=1` to `3`, an operation that previously ran once may run up to three times on failure. Even if callers do not change config, public behavior **has changed**.

Therefore config schema versions and defaults belong in release notes.

## 10. Scope: config must specify the true join-point kind

An entry `include="OrderService.*"` fails to specify:

- Select **method call** or **method execution**?
- Include constructors, field accesses, or getters?
- Include private/final/static methods?
- Include self-invocation?
- Are target binaries within weaving scope?
- Are there runtime guards on args/annotations?
- Are inherited/bridge/generic methods selected?

**Do not standardize these answers by guessing.** One AOP model supports call sites, another intercepts only interface proxies, and another uses bytecode weaving.

### 10.1. Two dimensions of coverage

1. **Pointcut match:** is the join-point selection logic accurate?
2. **Execution reachability:** do invocations actually pass through the intercepted boundary?

With interface proxies, targets instantiated via `new` and called directly bypass the checker. With compile-time weaving into execution bodies, coverage differs.

### 10.2. Include/exclude and precedence

If the same operation appears in both `include` and `exclude`, config must define the outcome. An intuitive rule is **exclude wins over include**, though never assume every tool follows that order.

For complex matchers, provide a diagnostic API explaining match results and reasons:

```text
operation=OrderService.cancel
selected=false
reason=excluded-by-audit-internals
```

This illustrates diagnostic design output, not output from any specific engine.

## 11. Configuring advice behavior: observation or transformation?

An **observational** aspect is expected to honor:

```text
Target returns R -> caller receives R
Target throws E -> caller receives E
Target execution count is not changed
```

Yet if an observer throws, careless implementation can break transparency. Hence an `onObserverFailure` option with an explicit contract is needed.

A **transforming** aspect may:

- Reject before invoking the target.
- Modify arguments passed downstream.
- Replace the returned result.
- Translate exceptions into domain exceptions.
- Return a fallback.
- Retry `proceed` multiple times.
- Adjust transaction/security context.

**Do not lump all of these under a single `mode=ENABLED` option.** For transformations, each option needs constraints preserving API contracts and corresponding tests.

### 11.1. Fallbacks are more than a value

If a target updates data and a fallback returns `"OK"` after an audit sink error, callers may mistakenly believe a transaction committed. Fallback config must define outcome types, when fallbacks apply, and verified real state.

### 11.2. Retry is not a logging feature

Setting `retryAttempts=3` multiplies side effects, latency, and event counts. It needs dedicated semantics: retriable error types, backoff, idempotency, transaction boundaries, cancellation, and time budgets. Never put retries inside a tracing aspect simply because around advice allows calling `proceed` multiple times.

## 12. Error modes: `BEST_EFFORT` and `FAIL_CLOSED`

### 12.1. `BEST_EFFORT`

An auxiliary observer such as a metrics exporter may fail while callers still receive the target's outcome. Policy:

```text
On observer error:
  record a safe local diagnostic
  do not alter target return/exception
  do not re-run target
```

Mind the boundaries: if the diagnostic helper itself uses the broken sink, recursion can occur; if the target has not run yet, observer failures still require an explicit policy.

### 12.2. `FAIL_CLOSED`

When a mandatory step before the target fails, a policy can **refuse to execute the target**. For instance, pre-operation audit required by business rules before sensitive actions.

```text
On mandatory pre-operation audit failure:
  do not execute target
  propagate a documented failure
```

**Do not assume `FAIL_CLOSED` always rolls back.** If an auxiliary failure occurs **after the target runs**, the caller may receive an exception while side effects have already happened. Contracts must distinguish **phases**.

### 12.3. Do not catch all `RuntimeException`s and call them observer errors

Flawed example:

```text
try:
    emitStart()
    result = target()
    emitSuccess()
    return result
catch anyError:
    if bestEffort: return fallbackSuccess
```

That catch wraps both **business errors** and observer errors; best-effort behavior could swallow business errors. Scope the `try/catch` tightly to observer calls, propagating business errors per contract.

## 13. Runnable Java 17 example: typed, immutable config and two failure modes

The following example uses no external weaver. It is an **interceptor/decorator written in Java**, illustrating **how to design a configuration interface**, not an abstract aspect or pointcut compiler.

Configuration features:

- `AspectConfig` is a Java record copying the operation set into an immutable set.
- `FailureMode` is an enum, disallowing arbitrary strings.
- `enabled` controls whether wrapper behavior applies.
- `selected` is the set of operations covered by the aspect.
- `traceEnabled` controls whether events are emitted to the observer.
- Observer errors under `BEST_EFFORT` are handled **inside `emit` itself**, never swallowing business exceptions.
- `FAIL_CLOSED` lets pre-target observer errors abort the call.
- Direct target calls bypass the wrapper.
- Invalid configs are rejected upon construction, prior to business execution.

Create file `AspectConfigDemo.java`:

```java
import java.util.Objects;
import java.util.Set;

public class AspectConfigDemo {
    enum FailureMode {
        BEST_EFFORT,
        FAIL_CLOSED
    }

    record AspectConfig(
            boolean enabled,
            Set<String> selected,
            boolean traceEnabled,
            FailureMode failureMode) {

        AspectConfig {
            Objects.requireNonNull(selected, "selected");
            Objects.requireNonNull(failureMode, "failureMode");
            selected = Set.copyOf(selected);

            for (String operation : selected) {
                if (operation.isBlank()) {
                    throw new IllegalArgumentException(
                            "selected contains blank operation");
                }
            }
        }
    }

    @FunctionalInterface
    interface Work {
        String run(String operation);
    }

    @FunctionalInterface
    interface Observer {
        void emit(String event);
    }

    static void emit(AspectConfig config,
                     Observer observer,
                     String event) {
        if (!config.traceEnabled()) {
            return;
        }

        try {
            observer.emit(event);
        } catch (RuntimeException error) {
            if (config.failureMode() == FailureMode.FAIL_CLOSED) {
                throw error;
            }
            System.out.println("aspect:observer-failure:" + event);
        }
    }

    static Work configured(
            Work target, AspectConfig config, Observer observer) {
        Objects.requireNonNull(target, "target");
        Objects.requireNonNull(config, "config");
        Objects.requireNonNull(observer, "observer");

        return operation -> {
            if (!config.enabled()
                    || !config.selected().contains(operation)) {
                return target.run(operation);
            }

            System.out.println("aspect:enter:" + operation);
            try {
                emit(config, observer, "start:" + operation);

                String result;
                try {
                    result = target.run(operation);
                } catch (RuntimeException businessError) {
                    System.out.println("aspect:business-error:"
                            + operation + ":"
                            + businessError.getClass().getSimpleName());
                    emit(config, observer, "error:" + operation);
                    throw businessError;
                }

                emit(config, observer, "success:" + operation);
                System.out.println("aspect:return:" + operation);
                return result;
            } finally {
                System.out.println("aspect:exit:" + operation);
            }
        };
    }

    static void call(String label, Work work, String operation) {
        System.out.println("case:" + label);
        try {
            System.out.println("caller:" + work.run(operation));
        } catch (RuntimeException error) {
            System.out.println("caller:error:"
                    + error.getClass().getSimpleName()
                    + ":" + error.getMessage());
        }
    }

    public static void main(String[] args) {
        Work target = operation -> {
            System.out.println("business:" + operation);
            if ("FAIL".equals(operation)) {
                throw new IllegalStateException("operation failed");
            }
            return "ok:" + operation;
        };

        Observer observer = event -> {
            if ("start:FAULT".equals(event)) {
                throw new IllegalStateException("sink offline");
            }
            System.out.println("observer:" + event);
        };

        Set<String> selected =
                Set.of("SAVE", "FAIL", "FAULT");

        AspectConfig bestEffort = new AspectConfig(
                true, selected, true, FailureMode.BEST_EFFORT);
        AspectConfig failClosed = new AspectConfig(
                true, selected, true, FailureMode.FAIL_CLOSED);
        AspectConfig disabled = new AspectConfig(
                false, selected, true, FailureMode.FAIL_CLOSED);

        Work managed = configured(target, bestEffort, observer);
        Work strict = configured(target, failClosed, observer);
        Work noAdvice = configured(target, disabled, observer);

        call("selected", managed, "SAVE");
        call("unselected", managed, "SKIP");
        call("business-error", managed, "FAIL");
        call("best-effort-sink", managed, "FAULT");
        call("fail-closed-sink", strict, "FAULT");
        call("disabled", noAdvice, "SAVE");
        call("direct-target", target, "SAVE");

        System.out.println("case:invalid-config");
        try {
            new AspectConfig(
                    true, Set.of(" "),
                    true, FailureMode.BEST_EFFORT);
        } catch (IllegalArgumentException error) {
            System.out.println("config:error:" + error.getMessage());
        }
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac AspectConfigDemo.java
java AspectConfigDemo
```

**Exact stdout for the program:**

```text
case:selected
aspect:enter:SAVE
observer:start:SAVE
business:SAVE
observer:success:SAVE
aspect:return:SAVE
aspect:exit:SAVE
caller:ok:SAVE
case:unselected
business:SKIP
caller:ok:SKIP
case:business-error
aspect:enter:FAIL
observer:start:FAIL
business:FAIL
aspect:business-error:FAIL:IllegalStateException
observer:error:FAIL
aspect:exit:FAIL
caller:error:IllegalStateException:operation failed
case:best-effort-sink
aspect:enter:FAULT
aspect:observer-failure:start:FAULT
business:FAULT
observer:success:FAULT
aspect:return:FAULT
aspect:exit:FAULT
caller:ok:FAULT
case:fail-closed-sink
aspect:enter:FAULT
aspect:exit:FAULT
caller:error:IllegalStateException:sink offline
case:disabled
business:SAVE
caller:ok:SAVE
case:direct-target
business:SAVE
caller:ok:SAVE
case:invalid-config
config:error:selected contains blank operation
```

### 13.1. Why use a record and `Set.copyOf`?

`AspectConfig` stores its components as final record state. Inside the compact constructor, `Set.copyOf(selected)` creates a set unmodifiable via the returned reference. If the caller originally held a `HashSet` and later mutates it, the created config does not change unexpectedly.

Remember: an immutable container does not mean every element is immutable. For `Set<String>`, `String` is immutable, which fits. If `selected` held mutable objects, deep defensive copying or identity semantics would be needed.

### 13.2. Why does `SKIP` have no advice?

Operation `"SKIP"` is not in `Set.of("SAVE","FAIL","FAULT")`, so the wrapper delegates directly to the target. This simulates a **runtime selection condition**. In an engine with a pointcut DSL, matching can occur at another compile/weave phase.

### 13.3. Why is the business error not swallowed under `BEST_EFFORT`?

`target.run("FAIL")` throws `IllegalStateException`. It is caught by the `try` block **wrapping only the target**, logs `business-error`, and rethrows the original error. `emit` catches only errors arising from `observer.emit`.

A config interface stating `BEST_EFFORT` must clarify **best-effort observer**, rather than meaning “swallow every exception in the AOP chain”.

### 13.4. Why does `FAULT` behave differently between the two modes?

The observer deliberately throws `IllegalStateException("sink offline")` on the `start:FAULT` event.

- Under **BEST_EFFORT**, `emit` catches the error and prints `aspect:observer-failure:start:FAULT`; business still executes and the caller receives `ok:FAULT`.
- Under **FAIL_CLOSED**, the error escapes before the target, so the caller receives the sink error, with **no `business:FAULT` line in this case**.

The printed `aspect:exit:FAULT` line on the fail-closed path comes from `finally` wrapping the wrapper's inner block. It does not prove business execution occurred.

### 13.5. Disabled vs. direct target

The disabled case returns from the wrapper via the non-advised branch. The direct target case never enters the wrapper at all. The outputs match, yet the causes differ:

- Disabled: call passed through the wrapper, and policy skipped instrumentation.
- Direct: call bypassed the wrapper entirely.

In production, especially with mandatory authorization or validation, both paths require explicit protective policies.

### 13.6. Do not treat this Java example as an AOP engine

It **does not** automatically select method execution/call join points from bytecode, support a pointcut DSL, weave classes, or handle self-invocation, proxy infrastructure, or multi-advice precedence. It solely demonstrates **a valid, typed, testable configuration interface design**.

### 13.7. Limitations of the demo's failure modes

If the observer throws on the `success` path under `FAIL_CLOSED`, business work has already completed yet the caller receives an exception. This is an important consequence to document in the contract. Production interfaces may need separate failure policies for **before**, **after normal return**, and **after exceptional completion**, rather than sharing one `FailureMode` across all three phases.

## 14. Configuration as part of the public API contract

A config can alter caller-visible behavior **without changing any method signatures**.

Examples:

- Changing `BEST_EFFORT` to `FAIL_CLOSED`: a sink error can now block the target.
- Changing `maxAttempts=1` to `3`: an operation may run multiple times.
- Changing `traceEnabled=false` to `true`: introduces I/O/latency and sensitive-data risks.
- Changing pointcuts: a previously unadvised method is now rejected by validation.
- Changing precedence: authorization advice may run before transactions instead of after.
- Changing default sampling: event volume, cost, and auditability shift.
- Changing exception translation: callers must handle new error types.
- Changing scope from execution to call: coverage and self-invocation change.

**Never treat config as “internal details” when it changes public guarantees.** Version and review it like API/behavioral changes.

## 15. Configuration interfaces for abstract and concrete aspects

When using an **abstract aspect** to reuse shared behavior:

```text
AbstractAudit:
  abstract selectOperations()
  common audit-before/after/throw logic

OrderAudit extends AbstractAudit:
  selectOperations = Order-related join points

PaymentAudit extends AbstractAudit:
  selectOperations = Payment-related join points
```

The base aspect provides the stable contract; concrete aspects supply specialized scopes/policies.

A clean config model might separate:

```text
SharedAuditConfig:
  event schema
  redaction
  sink behavior
  error mode

OrderAuditSelection:
  order scope include/exclude

PaymentAuditSelection:
  payment scope include/exclude
```

### 15.1. Do not turn a base aspect into a “god aspect”

If the base selects all operations while also deciding authorization, transactions, retries, log formatting, error translation, and sink configuration, every concrete aspect becomes coupled to countless unrelated details.

Let the base express **shared behavioral invariants**, while placing customizable policies in explicit components, hooks, or strategies.

### 15.2. An abstract pointcut is part of the config contract

In supporting languages, concrete aspects implement abstract pointcuts using different selection expressions. Clarify:

- Whether the pointcut has parameters/bindings.
- Whether execution/call/constructor or only a subset of join-point kinds is allowed.
- What dynamic guards mean.
- Which lifecycle activates each concrete aspect.
- How many concrete aspects may select the same method.
- Where precedence among them is published.

A variable pointcut is a **configuration boundary with correctness consequences**, not merely a spot to write arbitrary wildcards.

## 16. Tool-specific configuration example: AspectJ and `aop.xml`

One feature of **AspectJ load-time weaving** is using `META-INF/aop.xml` to declare which aspects are used, which types are woven, and certain weaver options.

This section **illustrates only that specific tool's syntax**. It is not a universal AOP config format and cannot run with `javac` alone.

Example abstract aspect in **code-style AspectJ**:

```java
package demo;

public abstract aspect AbstractTrace {
    public abstract pointcut scope();

    before(): scope() {
        System.out.println("trace:before");
    }
}
```

An illustrative `META-INF/aop.xml` file:

```xml
<aspectj>
  <aspects>
    <concrete-aspect
        name="demo.ConfiguredOrderTrace"
        extends="demo.AbstractTrace">
      <pointcut
          name="scope"
          expression="execution(* demo.OrderService.*(..))"/>
    </concrete-aspect>
  </aspects>
  <weaver>
    <include within="demo..*"/>
  </weaver>
</aspectj>
```

Meaning:

1. `AbstractTrace` declares an abstract pointcut `scope()`.
2. `concrete-aspect` specifies a concrete aspect synthesized from the abstract aspect.
3. `pointcut name="scope"` supplies the concrete expression.
4. `weaver/include` restricts which types are woven, **distinct from** the pointcut expression.
5. `demo.OrderService` must actually exist, and build/deployment must support weaving.

Do not treat this snippet as a “ready-to-run config file” without the target class, compiler/weaver, runtime library, and appropriate VM agent.

### 16.1. Key limitations of this mechanism

Per official documentation on concrete aspects in AspectJ's `aop.xml`:

- The parent aspect must be **abstract**.
- Abstract pointcuts supplied through this mechanism must be simple ones that **do not expose state or bind arguments** such as `args()`, `this()`, `target()`, or `if()`.
- A concrete aspect defined in XML must complete **all abstract pointcuts**.
- This XML mechanism does not implement arbitrary **abstract methods** on the parent aspect; if the base has abstract methods, appropriate code-based inheritance is needed.
- The aspect name generates a concrete type; it must not collide with an existing class name.
- Availability and weaving scope depend on classloaders and configuration.
- For complex inheritance, **regular aspect inheritance** may be required instead of XML.

These are **tool-specific limitations**, not constraints on all ways of organizing abstract aspects.

### 16.2. Three distinct selection layers

In the AspectJ example:

- `<aspect>` or `<concrete-aspect>`: **which aspects** are introduced to the weaver.
- `<weaver><include .../>`: **which types** fall inside weaving scope.
- `<pointcut expression="..."/>`: **which join points** advice selects when weaving and runtime conditions match.

A broad selection at one layer **does not guarantee** coverage at the other layers. “Pointcut matches in theory” does not equal “advice executes in the production binary”.

### 16.3. When to use deployment-level configuration?

When weaving/selection scopes vary per deployment and the tool supports it, external configuration can be convenient. However, changes affecting type binding, argument capture, or advice requirements may still force source/build changes.

Version `aop.xml` alongside the artifact; never edit it ad hoc in production without regression testing.

## 17. Do not mix build-time config with runtime feature flags

Some properties govern **which classes are woven prior to loading**. Others are policies read by advice **when invocations happen**.

Example:

| Property | Typical phase | Consequence |
| --- | --- | --- |
| Join-point kinds supported by compiler | Language/toolchain | Cannot add a new kind with a flag |
| Class include/exclude in load-time weaving | Before class definition | Already-loaded classes may not be re-intervened |
| Pointcut compiled into advice | Compile/weave | Must keep compiler/runtime compatible |
| Logger sampling rate | Runtime | Can change if advice already reads policy dynamically |
| Sink endpoint/timeout | Runtime or startup | Depends on client/sink lifecycle |
| Runtime `FailureMode` | Invocation snapshot | Changes observable error behavior |
| New interface/method introduction | Structural weaving | Not a simple runtime feature flag |

### 17.1. Class loading and update limits

Never promise “editing config immediately instruments every running class”. In many weaving models, only classes **not yet defined to the VM** can be transformed at load time. JVM class redefinition/retransformation has strict limitations, especially for **structural type changes**.

### 17.2. Per-invocation snapshots

For runtime-configurable advice, establish a rule:

```text
Each invocation obtains one effective config version on entry.
That version is used until the invocation reaches its documented completion boundary.
```

If an async continuation completes later, decide whether it uses the initial config snapshot or the latest one when the completion callback runs. Either can be reasonable, yet it must be **explicitly published**.

## 18. Precedence models must be explicit

When multiple aspects exist, ordering changes outcomes.

```text
Authorization(
    Transaction(
        Audit(
            Business
        )
    )
)
```

Under this nesting:

- Authorization can deny before Transaction starts.
- Transaction can catch exceptions from inner layers.
- Audit can observe Business outcomes prior to certain outer transformations.
- Cleanup runs within each advice's specific scope.
- If Authorization stops continuation, Audit does not run unless an outer layer is responsible for logging rejected attempts.

**There is no universal default precedence across all AOP engines.** A configuration interface should express relations like `before/after` or a validated total order.

### 18.1. Checking relation cycles

If an operator configures:

```text
A before B
B before C
C before A
```

that is a constraint cycle. The validator should reject it instead of “picking an arbitrary” order.

### 18.2. Precedence between abstract and concrete aspects

In languages with aspect inheritance, multiple concrete aspects can inherit the same base and match the same join point. Writing the base once **does not mean advice runs once**. Config must identify each concrete aspect and specify overlaps/precedence.

## 19. Scope exclusions to prevent self-triggering aspects

Logging advice calls a logger, and the logger may match the pointcut. Under an overly broad config:

```text
Business.method
  -> TraceAdvice
      -> TraceSink.write
          -> TraceAdvice
              -> TraceSink.write ...
```

Strategies:

1. Choose narrow business scopes from the start.
2. Exclude loggers, audit sinks, and formatting helpers explicitly when advice isn't wanted there.
3. Use lexical exclusions if supported by the engine.
4. Use control-flow exclusions when needing to distinguish the same helper called from advice vs. business code.
5. Use narrow invocation/scope reentrancy guards, cleaned up in `finally`.
6. Test that nested business calls still get instrumented when covered by the contract.

Do not use a simplistic `skipAllNestedCalls=true` config to cure recursion without understanding side effects: it can disable auditing/authorization on legitimate nested business operations.

## 20. Designing thread-safe config changes

A system may want to alter sampling or timeouts at runtime.

A sound rollout sequence:

```text
Read candidate configuration
  -> Parse
  -> Validate syntax
  -> Validate semantic dependencies
  -> Check security authorization of actor changing config
  -> Build immutable snapshot
  -> Record candidate version
  -> Publish atomically
  -> Observe metrics and rollback if necessary
```

If any step fails, **keep the existing active config** per policy. Never publish half a config.

### 20.1. Java pseudo-architecture example

```java
// Illustrative fragment, not a standalone program.
private final java.util.concurrent.atomic.AtomicReference<AspectConfig>
        current = new java.util.concurrent.atomic.AtomicReference<>();

AspectConfig snapshot = current.get();
// Use the same snapshot within an invocation.

AspectConfig validated = parseAndValidate(candidate);
current.set(validated);
// Publish a complete snapshot, never mutating fields on a published object.
```

Note: this assumes `AspectConfig` and `parseAndValidate` are defined elsewhere. Using an `AtomicReference` safely publishes only the **reference**; it does not synchronize sink/retry counters or alter already-woven pointcuts.

### 20.2. Versions and rollback are required

A snapshot should carry a version/identifier for logging and traceability, such as:

```text
policyId = trace-orders
schemaVersion = 2
revision = 2026-10-20.1
activatedAt = known deployment time
```

This is illustrative data, not a real production record. Maintain links across **source config**, **validated snapshot**, and **effective runtime config**.

### 20.3. Do not promise strong atomicity of side effects

If a sink endpoint changes while events are in flight, some events may hit the old endpoint and others the new one. Swapping config atomically does not automatically make event delivery, transactions, or network I/O atomic.

## 21. Security of the configuration interface

Aspect config can alter a **security boundary**. Therefore:

- Never allow unprivileged users to disable authorization aspects.
- Disallow broad wildcard pointcuts over sensitive data without review.
- Disallow enabling `logFullArgs` outside data policies.
- Separate permission to change sampling from permission to toggle fail-open/fail-closed.
- Never log secrets directly in config/diagnostic logs.
- Audit modifications to critical policies.
- Validate URIs, endpoints, and certificates before use.
- Treat external config as untrusted input; never concatenate it directly into expressions capable of arbitrary code execution unless sandboxed.
- If the parser supports regexes, evaluate cost, scope, and protections against catastrophic backtracking.
- When an aspect enforces a core invariant, never rely solely on an easily disabled toggle.

**Configuration is code-like policy** wherever it governs permissions, exceptions, and interception scopes. Reviewing and testing config changes is part of secure development.

## 22. Configuring logging and sensitive data

A sound interface might permit only:

```text
captureArguments = NONE | ALLOWLIST
captureResult = STATUS_ONLY
sensitiveFieldPolicy = REDACT
maxRecordedBytes = 4096
```

Never log `args.toString()` or serialize whole object graphs by default, because:

- It can expose tokens, passwords, and PII.
- `toString()`/getters can trigger I/O or match an aspect, causing self-interception.
- Large or cyclic object graphs cause high memory/CPU usage.
- Input data may contain untrusted payloads causing log injection.
- Changing serializers can unintentionally alter behavior.

### 22.1. Size limits do not replace security rules

Truncating logs to 4096 bytes **does not protect** a token sitting in the first 32 bytes. Proper field masking/redaction must run before size truncation or emission.

### 22.2. State observer delivery guarantees explicitly

```text
emitEvent()
```

could mean buffering, queueing, broker acknowledgement, or durable storage. Contracts must distinguish these milestones. Never promise exactly-once or durable auditing if the sink does not provide it.

## 23. Retries, timeouts, and idempotency

This configuration group carries heavy side-effect risks.

### 23.1. Retry attempts

`maxAttempts` alone is insufficient. You need at least:

- Retry-on exception classification.
- Backoff policy.
- Idempotency condition/key.
- Total time budget.
- Cancellation.
- Interaction with transactions.
- Logging per attempt vs. per logical request.
- Can errors arising **after business completion** be retried?

If after advice throws after commit, an outer retry can repeat mutations. Retry only cases **proven safe**.

### 23.2. Timeouts

Distinguish:

- Timeout for emitting metrics/audits.
- Business timeout.
- Lock-wait timeout.
- Future/task completion timeout.
- Network request timeout.
- Total deadline for a logical operation.

A timeout exception does not guarantee side effects never happened or were rolled back.

### 23.3. Sampling

If `sampling=10%`, specify:

- 10% of requests, attempts, or join-point invocations?
- Decided randomly, by hashing a stable key, or per event?
- Does it apply to failures?
- Are security audits ever sampled?
- How is sampling kept consistent in distributed traces?

Never treat sampling as harmless if consumers or operations rely on audit completeness.

## 24. Configuration contracts with async operations

A method may return `CompletableFuture<Result>`:

```text
method execution returns Future
  -> task continues
  -> Future completes later
```

If after-returning advice runs when the method returns the Future, `emitSuccess=true` might record only **that a Future was returned**, not that the work finished.

Interfaces should specify:

- `completionBoundary = METHOD_RETURN | ASYNC_COMPLETION` (if supported by engine/implementation).
- Are exceptions on method invocation or completion stage?
- How is context propagated across executors?
- Are cancellation/timeout treated as failures?
- Is the old or new config snapshot used when completion occurs?
- Can an observation callback error fail the resulting stage?
- May observers alter completion results?

Never expose this enum in config if the implementation **cannot honor it**: attractive options with no effect create false contracts.

## 25. Distinguishing config schemas from tool pointcut syntax

A tool-independent schema might declare:

```yaml
aspect:
  id: order-trace
  enabled: true
  selection:
    kind: METHOD_EXECUTION
    include:
      - OrderService.submit
      - OrderService.cancel
    exclude:
      - InternalTraceSink.write
  behavior:
    traceEnabled: true
    observerFailureMode: BEST_EFFORT
  version: 1
```

**The YAML above is purely a data-structure example**, not a schema accepted directly by any AOP engine.

An adapter/compiler/translator is needed to:

1. Parse YAML.
2. Validate config semantics.
3. Map `METHOD_EXECUTION` and include/exclude onto an actually supported pointcut.
4. Verify module/class-loading/weaving scope.
5. Apply runtime policies appropriately.
6. Provide diagnostics on **effective selection** and warnings.

**Do not stuff an arbitrary pointcut language into a config string and call it a standard interface.** DSLs have subtle semantics around overloads, package wildcards, annotations, dynamic conditions, callers/targets, and control flow.

## 26. Reusable configuration documentation template

A reference page should include:

```markdown
# Aspect Configuration Contract

## Identity
- Aspect ID:
- Config schema version:
- Owner:
- Purpose:

## Applicability
- Join-point kinds:
- Include patterns:
- Exclude patterns:
- Dynamic guards:
- Weaving/proxy boundary:
- Known bypass paths:

## Behavior
- Observes or transforms:
- Before behavior:
- Normal completion behavior:
- Exceptional completion behavior:
- Continuation/proceed semantics:
- Return/exception transparency:

## Configuration fields
| Key | Type | Default | Required? | Constraints | Meaning |
| --- | --- | --- | --- | --- | --- |

## Ordering
- Precedence rules:
- Known overlaps:

## State and lifecycle
- Config lifetime:
- Invocation state:
- Concurrent reload semantics:
- Async context and completion boundary:

## Failure semantics
- Observer failure mode:
- Business exception handling:
- Retry/idempotency:
- Timeout:
- Cleanup policy:

## Security and operations
- Who may change:
- Redaction policy:
- Logging/diagnostics:
- Effective config visibility:
- Rollback procedure:

## Compatibility
- Breaking changes:
- Migration:
- Verification tests:
```

This is a **template for implementers to fill in**, not a concrete policy. When publishing production artifacts, replace all blanks with verifiable content; never treat blank fields as implicit promises.

### 26.1. Do not cram too many options into one long constructor

A 20-boolean constructor is unreadable and error-prone with positional mistakes. Use:

- **Typed records grouped by function**.
- Builders with final validation.
- Static factories with meaningful names.
- Several small composable configs.
- Enums instead of conflicting boolean clusters.

Still, builders cannot fix a poor semantic contract: clear names, explicit defaults, and valid combinations remain essential.

## 27. Evaluating a poor config API and improving it

### 27.1. Ambiguous approach

```java
configure("*", true, false, 3, 250, "ignore");
```

Problems:

- What does `"*"` match?
- Which policies do `true`/`false` toggle?
- Is `3` attempts or events?
- Is `250` milliseconds or seconds?
- Does `"ignore"` ignore observer errors or business errors?
- Does config apply to all targets or only proxies?
- No constraints.

### 27.2. More explicit

```java
// Illustrative API fragment; not a standalone program.
AspectConfig config = new AspectConfig(
    true,
    Set.of("SAVE", "CANCEL"),
    true,
    FailureMode.BEST_EFFORT
);
```

This improves via `Set<String>` and an enum, yet keeps a weakness: three boolean/string arguments are unclear at the call site without opening the constructor. For larger APIs, builders, static factories, or grouped config records read much better.

### 27.3. Consistency matters more than line count

```text
selectionPolicy = selected business mutations
observerPolicy = best effort
capturePolicy = status only
reloadPolicy = invocation snapshot
```

A config with a few extra lines that eliminates misunderstandings saves far more maintenance cost than a terse unreadable call.

## 28. Common configuration mistakes

**“enabled=false means all protected code stays safe.”** No. If advice provides mandatory validation or authorization, disabling it drops protection.

**“Pointcut matches means advice always runs.”** Not if the class is unwoven, callers bypass proxies, guards fail, or continuations short-circuit.

**“Every option can be hot-reloaded.”** No. Weaving, class loading, and structural type changes have limits.

**“Config records are always deeply immutable.”** No. Components containing mutable collections need defensive copies.

**“BEST_EFFORT means swallow all errors.”** No. It must be restricted strictly to the defined auxiliary dependency.

**“FAIL_CLOSED means all mutations roll back.”** False. If a failure arises after side effects, state may already be changed.

**“A timeout exception means the server did nothing.”** No. Outcomes may be indeterminate.

**“Retry=3 affects only latency.”** False. It can multiply side effects and audit counts.

**“Adding a new option with a safe default is always backward compatible.”** Not if the default alters behavior relied upon by consumers or operations.

**“Logging full args helps debugging, so always enable it.”** No. Risks data leaks, instrumentation loops, and overhead.

**“Precedence can be guessed from class names.”** Never rely on that. Publish or configure explicitly where supported.

**“One policy applies identically to all concrete aspects extending a base.”** No. Each concrete pointcut and lifecycle may differ.

**“YAML is standard AOP configuration.”** No. It works only if an adapter/engine is built to interpret that schema.

**“Testing config parsing suffices.”** No. Also test actual selection, returns/throws, side effects, concurrency, and deployment.

**“A global boolean is the easiest dynamic toggle.”** Dangerous. It causes races, lacks per-invocation snapshots, and can compromise security boundaries.

## 29. Configuration test matrix

| Test | What to verify |
| --- | --- |
| Missing required key | Fails at config boundary before invocations |
| Null or blank field | Fails deterministically, not silently ignored |
| Invalid enum | Parse/validation rejects it |
| Negative timeout | Does not activate config |
| Invalid retry attempts | Rejects or enforces documented constraint |
| Valid included operation | Only in-scope operations receive advice |
| Excluded operation | No unintended advice |
| Pointcut matches logger | Guard/exclusion prevents recursion |
| Config disabled | Behavior matches documented disabled semantics |
| `BEST_EFFORT` observer failure | Business result/error remains unchanged |
| `FAIL_CLOSED` pre-op failure | Target does not run |
| `FAIL_CLOSED` post-op failure | Contract notes possible prior side effects |
| Business failure | Never swallowed by best-effort |
| Two concurrent invocations | Each sees a consistent config snapshot |
| Invalid hot-reload candidate | Keeps old config, never publishes partial |
| Valid hot-reload candidate | New invocations use new version per contract |
| Two concrete aspects match | Event count and precedence are accurate |
| Direct call to proxy target | Detected as bypass |
| Class outside weaving scope | Never assumes advice is present |
| Async completion | Success never misrecorded at Future creation |
| Retry attempts | Does not multiply side effects outside policy |
| Masking | No sensitive information logged |
| Config version regression | Defaults/migrations match release notes |

### 29.1. Test what must NOT happen

Checking only “log appeared for SAVE” is insufficient. Assert:

- No logs on unselected operations.
- Target is not called when a mandatory pre-operation sink fails under `FAIL_CLOSED`.
- Target does not run twice due to an observer error.
- Business `IllegalStateException` is not swallowed.
- Sensitive data is not recorded.
- A global guard flag never drops advice for other invocations.
- State is not lost during config reload.

### 29.2. Config and results must match versions

In integration tests, log the effective config revision alongside aspect/pointcut identities. If a test reads one config while runtime uses another artifact, false passes are hard to spot.

## 30. Exercises with answers

### Exercise 1 — Mixing scope and behavior

A config sets `enabled=false`, yet security policy must stay active. What should be done?

**Answer:** Separate disabling telemetry/observers from disabling security enforcement. Mandatory security policies must be protected at appropriate trust boundaries rather than controlled by a general toggle.

### Exercise 2 — Wrong timeout units

Given `timeout=1000`, team A assumes milliseconds and team B assumes seconds. What kind of bug is this?

**Answer:** A configuration contract missing explicit units. Use `Duration` or explicit field names/formats, validate ranges, and document defaults.

### Exercise 3 — Mid-update configuration

An invocation reads `enabled` before reload and `failureMode` after reload. Consequence?

**Answer:** It may observe an inconsistent combination. Construct immutable snapshots and keep one reference for the entire invocation.

### Exercise 4 — Best effort and business errors

The observer fails while the target throws `IllegalArgumentException`. Should the target error be swallowed under `BEST_EFFORT`?

**Answer:** No, under the “observer best-effort” contract. Scope `catch` strictly to observer calls.

### Exercise 5 — Pointcuts and class loading

A pointcut expression changes in config, yet the target class is already loaded in an LTW model lacking re-weaving. Will advice definitely apply immediately?

**Answer:** No. Check effective phase and weaver/classloader capabilities; a restart/redeploy may be required.

### Exercise 6 — State after fail-closed

Business code wrote data, then post-audit failed. The caller gets an exception. Is it guaranteed no data was written?

**Answer:** No. There is no automatic rollback; exceptional guarantees must state actual state and verification/idempotency steps.

### Exercise 7 — Retries and non-idempotent operations

Config changes `maxAttempts` from 1 to 3 for invoice creation. Is there risk?

**Answer:** Duplicate invoices can be created when errors occur after side effects. Error classification, idempotency, and tests are required before enabling.

### Exercise 8 — Shared concrete aspects

Two concrete aspects inherit base audit and both match one method. Since base code was written once, does the method get only one event?

**Answer:** No. Both concrete aspects can apply advice; define precedence/overlap policies and test counts.

### Exercise 9 — XML aspect configuration

An abstract pointcut needs to bind `args()`, yet the specific XML `concrete-aspect` feature supports only simple abstract pointcuts. Can you put the expression in XML and expect it to work?

**Answer:** No. Follow the tool's concrete-aspect limits, or use code-style inheritance/another solution.

### Exercise 10 — Schema version

A new field is added whose default alters error-handling policy. Is a major version needed?

**Answer:** Depends on versioning conventions, yet this is a potentially breaking behavioral change. It must be published, assessed for compatibility and migration, not judged solely by adding a field.

## 31. Step-by-step aspect config design process

1. **Identify config consumers:** developers, operators, or platform owners.
2. **Lock down public contracts:** does the aspect only observe or alter behavior?
3. **Classify scope:** join-point kind, includes/excludes, guards, and boundaries.
4. **Pick types:** enums, `Duration`, sets of IDs, immutable records, or config objects.
5. **Document all defaults and constraints:** especially optional fields.
6. **Define failure policies by phase:** before, normal return, exceptional return, cleanup.
7. **Review security/transaction/idempotency changes:** disallow enabling risky policies casually.
8. **Finalize ordering/precedence:** specify precedence and overlaps.
9. **Finalize config lifecycle:** startup, deployment, per-invocation snapshot, or dynamic reload.
10. **Separate engine configuration from runtime advice configuration.**
11. **Design atomic validation:** parse → validate → publish, keeping the old config on failure.
12. **Expose effective-config diagnostics** with appropriate redaction.
13. **Write positive/negative tests:** selected and excluded operations.
14. **Write failure tests:** business failures, pre/post-target sink failures, cleanup.
15. **Write concurrency/async tests:** if real scope uses multithreading/`Future`.
16. **Verify final packaging/weaving:** source and classloaders match reality.
17. **Monitor during rollout:** events, latency, and policy revision.
18. **Assess upgrade compatibility:** never change defaults/behavior silently.
19. **Document migrations:** when removing/changing options or introducing new constraints.
20. **Design rollback:** revert to prior config without unexpected semantic shifts.

## 32. Configuration release checklist

- [ ] Aspect name, schema version, owner, and purpose are documented.
- [ ] Clear schema/types without relying heavily on arbitrary strings.
- [ ] Separates selection, advice behavior, ordering, and runtime operations.
- [ ] Documented includes/excludes and join-point kinds.
- [ ] Documented weaving/proxy boundaries and bypass paths.
- [ ] Identifies which options require restart/reweave.
- [ ] Explicit defaults for every field, including omitted ones.
- [ ] Validation at construction/activation boundaries.
- [ ] Checks for conflicting option combinations.
- [ ] Defensive copies for mutable collections.
- [ ] Consistent immutable snapshot per invocation.
- [ ] Dedicated observer failure mode that never swallows business errors.
- [ ] Distinguishes pre-target vs. post-target fail-closed behavior.
- [ ] Never promises rollback solely from an advice exception.
- [ ] Never enables retries for non-idempotent operations unintentionally.
- [ ] Timeouts specify units and completion boundaries.
- [ ] Sensitive data excluded from args/result logs.
- [ ] Masking and retention policies defined appropriately.
- [ ] Explicit precedence/overlap policies when multiple aspects match.
- [ ] Config cannot serve as a way to bypass mandatory security.
- [ ] Tests cover pointcut selection, negative cases, and proxy bypasses.
- [ ] Tests cover business errors, observer errors, and finally cleanup.
- [ ] Tests cover hot reload/concurrent invocations if applicable.
- [ ] Tests cover async completion if scope includes async operations.
- [ ] Effective-config versioning/diagnostics exist.
- [ ] Release notes and migration guidance accompany default/contract changes.
- [ ] Evidence that build/weave/classloaders match production.
- [ ] Safe operational rollback/telemetry-disable procedure exists.
- [ ] Custom XML/YAML schemas are not presented as universal standards.
- [ ] Integration tests cover all concrete aspects reusing a base.

## 33. Reference documentation

The following documents provide semantics for **one specific AOP tool** and Java 17; do not generalize their syntax into a universal standard across all AOP engines:

- [Eclipse AspectJ – Load-Time Weaving and `META-INF/aop.xml` configuration](https://eclipse.dev/aspectj/doc/latest/devguide/ltw.html): configuration sections, `concrete-aspect`, abstract pointcut limitations, weaving/classloader scope.
- [Eclipse AspectJ – Programming Guide](https://eclipse.dev/aspectj/doc/latest/progguide/progguide.html): pointcuts/advice, aspect inheritance, and precedence.
- [Eclipse AspectJ – Pointcuts](https://eclipse.dev/aspectj/doc/released/progguide/semantics-pointcuts.html): type patterns, join-point kinds, and selection conditions.
- [Java SE 17 – `Objects`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Objects.html): null checks and API preconditions.
- [Java SE 17 – `Set`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Set.html): `Set.copyOf`, unmodifiable set interfaces.
- [Java SE 17 – `Record Classes`](https://docs.oracle.com/javase/specs/jls/se17/html/jls-8.html#jls-8.10): record structure and compact constructors.
- [Java SE 17 – `AtomicReference`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): foundation for atomic config publication.

## 34. Conclusion

**Designing clear configuration interfaces for aspects is more than making a file with keys and values.** It means publishing a **selection and behavior contract**: where to intercept, when, in what order, how errors are handled, which state is per invocation, which settings can change, and how changes affect callers.

Three paramount principles:

1. **Separate scope from behavior:** pointcuts/weaving select join points; runtime policies define what advice does once triggered.
2. **Use typed, validated, immutable configs:** clear defaults, constraints, and consistent snapshots prevent hard-to-reproduce operational bugs.
3. **Respect public contracts and engine limits:** options altering failure mode, precedence, retries, or class coverage can be breaking changes. Configuration cannot conjure a join-point kind or weaving mechanism the tool lacks.

Use **Java records/enums/validation** or equivalents to express policies; consult **engine-specific documentation** to configure pointcuts and weaving; and rely on **tests covering selected, excluded, error, and bypass paths** to prove the system upholds everything the configuration interface promises.
