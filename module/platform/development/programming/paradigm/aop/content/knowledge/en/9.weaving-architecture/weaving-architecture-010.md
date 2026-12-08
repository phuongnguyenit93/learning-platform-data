# Repeated Weaving and Detecting Multiply Injected Behavior

## 1. Problem and Scope

In **Aspect-Oriented Programming (AOP)**, a **pointcut** selects interceptable *join points*, while **advice** executes additional behavior at those points. **Weaving** is the process of combining aspects with a target program so advice can run at selected join points. Besides weaving during or after build, or at class load time, an application may also use **proxies/interceptors** routing calls through an intermediary layer at runtime.

**Repeated weaving** is the situation where a weaving process is applied again onto code/artifacts already within scope of prior processing. If the pipeline is uncontrolled, the exact same cross-cutting behavior can appear **twice or more along one execution path**. However, there is no universal rule that running a weaver twice always injects advice twice: some tools detect, reject, ignore, or apply specific rules to already-woven classes.

Likewise, **duplicate advice execution** **does not automatically prove double bytecode weaving**. Two proxies both logging traces, two overlapping pointcuts, one method call plus one method execution, or an event sent twice through a sink can all produce the symptom "two log lines."

The goals of this article are:

1. Distinguish **true repeated weaving**, **double proxy wrapping**, **multiple valid advices**, **retries/recursion**, and **duplicate event delivery**.
2. Identify at which layer more behavior than expected originates.
3. Track **advice execution count** separately from **actual business execution count**.
4. Design controllable weaving pipelines, registration, and pointcuts.
5. Build tests preventing regressions without mistakenly removing valid advices.

A dangerous example: auditing is designed to record **one event per order placement**, yet because the same audit set is applied twice, one purchase creates two event rows. With **retry** logic, the issue is even worse: if retry layers are also installed twice, business logic can execute multiple times. These are two distinct failure kinds requiring separate analysis.

## 2. Key Terminology

| Concept | Meaning |
| --- | --- |
| **Join point** | A location/event an AOP model can intercept, such as call or execution |
| **Pointcut** | Rule selecting a set of join points |
| **Advice** | Behavior executed at selected points |
| **Weaver** | Component combining aspects into the program, typically via code/bytecode transformation |
| **Woven artifact** | Class/JAR/binary that went through weaving |
| **Repeated weaving** | Re-weaving an already-processed artifact or scope |
| **Duplicate advice** | Same cross-cutting behavior executing multiple times outside contract |
| **Proxy/interceptor** | Object/handler standing on the call path and forwarding to the target |
| **Instrumentation** | Mechanism inserting or activating observation/interception capabilities |
| **Idempotence** | Applying multiple times yields an effect equivalent to applying once per defined criteria |
| **Deduplication** | Eliminating entries deemed duplicates per specific identifiers and contracts |

Always specify **"duplicate per what unit?"** An API call can contain many method calls, many join points, many attempts, and many events. Without defining the observation unit, conclusions of "running twice" are easily wrong.

## 3. Repeated Weaving in a Build Pipeline

An error-prone pipeline:

~~~text
Source + aspect definitions
          |
          v
     Weaver pass #1
          |
          v
     Woven classes
          |
          v
    Package / plugin
          |
          v
     Weaver pass #2
          |
          v
      Deploy / run
~~~

If pass #2 receives **already-woven artifacts** as though they were raw artifacts, consequences depend on weaver capability and configuration. The tool might detect markers and skip; it might report an error; or the pipeline might accidentally produce multiply installed behavior.

Signs to check:

- Build weaves during compilation, then packaging applies binary weaving to the same output.
- Submodule publishes woven classes, then an aggregator module processes those exact classes again.
- Build cache stores **woven output** in a path a subsequent job treats as **raw output**.
- Classes are woven before JAR packaging, then the deployment pipeline weaves again.
- Two independent plugins/agents install the same policy on the same boundary.

**Prevention:** cleanly separate unwoven source/artifact directories from woven outputs; assign a single owner for the weaving step; use reproducible builds; record tool versions, inputs, and outputs; test released artifacts rather than source alone.

**Note on hashes:** a changed checksum does not prove double weaving, since metadata, timestamps, or compiler changes also modify files. Combine pipeline provenance, class analysis, and runtime counting.

## 4. Compile-Time, Binary, Load-Time, and Runtime Do Not Share the Same Risk

| Application style | Timing | Typical overlap source | How to check |
| --- | --- | --- | --- |
| **Compile-time weaving** | During build/compile | Weaving again during packaging | Compare post-build output against inputs |
| **Binary/post-compile weaving** | Post-compile, pre-run | Re-weaving already-woven JARs | Control class sources and pipeline steps |
| **Load-time weaving** | When JVM defines class | Woven artifact passing through transformer again | Check load/classloader/transformer config |
| **Retransformation/redefinition** | Already-loaded classes, when tool/JVM supports | Multiple transformers/similar instrumentation tools | Track class definitions, transformer chains |
| **Runtime proxy/interceptor** | When calls go through wrapper | Proxy wrapping proxy or handler registered twice | Inspect object graph and interceptor chains |

**Load-time weaving is not synonymous with runtime proxies.** LTW typically transforms bytecode when classes are defined, whereas proxies can intercept without editing target bytecode. Both mechanisms can coexist and create two behavior layers on the same operation.

A build-time woven class loads normally. If an agent also instruments classes at load time, clarify whether that agent defines interception points overlapping with already-woven code.

Never assert that **"every retransformation call automatically stacks another advice onto the prior bytecode."** Transformer rules, bytecode supplied by the JVM during retransformation, and permitted edits follow Java Instrumentation contracts and tool implementations. To know whether duplicate injection happened, **inspect actual bytecode or handler counts**, rather than guessing from retransform request counts.

## 5. Double Instrumentation Without Double Weaving

Another scenario:

~~~text
Caller
  |
  v
Proxy AUDIT
  |
  v
Woven target AUDIT
  |
  v
Business execution
~~~

If both layers log **the exact same logical audit event**, one caller invocation produces two events. Yet a system might intentionally have:

- Auditing at the **API call boundary**.
- Auditing at inner **method execution**.
- Metrics on each attempt due to retries.
- Trace spans at both top-level request and child operations.

They are bugs only when **violating count and semantic contracts**. Do not turn off a layer solely because two messages look similar; first identify **aspect ID, advice ID, join point kind, operation ID, phase**, and **business execution count**.

## 6. Proxy Wrapped Twice: An Easily Verifiable Case

When a factory wraps the same behavior twice:

~~~text
raw = Business()
p1  = trace(raw)
p2  = trace(p1)

caller -> p2 -> p1 -> raw
~~~

If each proxy forwards once:

~~~text
TRACE before (outer)
TRACE before (inner)
BUSINESS execute
TRACE after  (inner)
TRACE after  (outer)
~~~

One **business execution** yet **two advice entries**. This can corrupt audits and metrics without increasing transaction counts.

A sensible safeguard is **idempotent registration**: knowing whether an object already carries **the exact same instrumentation policy**. However, do not forbid all nested proxies—layers for security, tracing, and caching with distinct responsibilities are completely valid.

A common mistake is building a `proxy factory` layer called twice at two system tiers where neither tier knows who already applied the policy. Better to have **one place responsible for assembling the interceptor chain**, with contracts and counting checks.

## 7. Overlapping Pointcuts and Multiple Matching Advices

Descriptive example:

~~~text
P1 = publicApiOperations
P2 = annotatedAuditedOperations

operationX is both public and annotated
=> P1 matches and P2 matches
~~~

If both advices emit an `ORDER_SUCCESS` event under the same policy, duplicate logical events can occur even though each advice was woven **only once**.

If you want disjoint sets, describe it as (pseudocode, not universal syntax across all engines):

~~~text
regularAudit = P1 AND NOT P2
criticalAudit = P2
~~~

This works only if the filter is meaningful and the engine supports set operations. Another solution is **a shared named pointcut and a single audit handler**, while other advices like metrics and tracing can still use similar point sets for distinct purposes.

Keep in mind: a named pointcut referenced by multiple advices **does not automatically merge those advices**. When two distinct advices match together, both can run as designed.

## 8. Why Two Log Lines Do Not Prove Repeated Weaving?

| Symptom | Why are multiple events seen? | Distinguishing clue |
| --- | --- | --- |
| Before and after | One call has two phases | Different phases |
| Method call and execution | Two valid join points | Different kinds |
| Nested call | Parent calls child, both match | Parent/child invocation |
| Recursion | Method runs at multiple levels | Different depth/call IDs |
| Retry | Business runs multiple attempts | Attempt number increments |
| Two aspects with different goals | Audit, metrics, trace all log | Different advice identities |
| Bridge/synthetic method | JVM has multiple method bodies in call chain | Signature/bridge flag |
| Two classloaders | Two runtime classes share binary name | Different loader identities |
| Resent event | One event passes through queue/exporter twice | Duplicate event ID, advice entry unchanged |
| Duplicate log appender | One log record emitted to two sinks | One log source, two outputs |
| Double-wrapped proxy advice | One target, multiple layers with same handler | Advice count increases, target count stays unchanged |

**Diagnostic principle:** you need multiple independent counters, not just record volumes appearing on dashboards.

## 9. Four Layers to Count and Correlate

To distinguish accurately, define at minimum:

1. **Logical operation:** one end-to-end business request.
2. **Invocation/attempt:** one execution of a specific call or retry attempt.
3. **Advice entry:** one actual activation of advice.
4. **Event delivery:** one event created, sent, stored, or displayed on dashboards.

A single logical order can have one invocation, two advice entries, and one business execution. Or two invocations due to retry, two business executions, and advice entry counts depending on advice placement in the wrapper chain.

A controlled diagnostic log set can include:

| Field | Purpose |
| --- | --- |
| `logicalOperationId` | Identify the business request |
| `invocationId` / `attempt` | Identify the call or attempt |
| `aspectId` / `adviceId` | Identify installed behavior |
| `joinPointKind` | Call, execution, constructor, etc. |
| `methodSignature` | Distinguish overloads |
| `phase` | BEFORE, RETURNING, THROWING, FINALLY |
| `parentSpanId` | Know which parent call an event sits inside |
| `instrumentationLayer` | Proxy, woven artifact, agent |
| `classloaderIdentity` | Know which class instance ran |
| `artifactVersion` | Cross-check exact build |
| `eventId` | Distinguish event duplication from transport |

Not every engine supplies all metadata. Observational IDs should be **non-sensitive technical IDs**; never place passwords, tokens, personal data, or full payloads into metric labels.

## 10. Java 17 Example: Proving Advice Runs Twice While Business Runs Once

This standalone example uses **JDK dynamic proxies** and `AtomicInteger`. It simulates **double interception**, **not a bytecode weaver**.

- `wrap(wrap(raw, stats), stats)` wraps the target twice with the same `TraceHandler`.
- `wrapOnce` prevents duplication when the **outermost proxy** already carries this example's `TraceHandler`.
- Comparing `adviceEntries` and `Core.calls` reveals the two phenomena precisely.
- Exceptions from the target are unwrapped from `InvocationTargetException` and rethrown.

Create file `DuplicateAdviceDemo.java`:

~~~java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.concurrent.atomic.AtomicInteger;

public final class DuplicateAdviceDemo {
    interface Work {
        String execute(String id);
    }

    static final class Core implements Work {
        final AtomicInteger calls = new AtomicInteger();

        @Override
        public String execute(String id) {
            calls.incrementAndGet();
            System.out.println("BUSINESS execute " + id);
            if ("bad".equals(id)) {
                throw new IllegalArgumentException("invalid id");
            }
            return "ok:" + id;
        }
    }

    static final class Stats {
        final AtomicInteger adviceEntries = new AtomicInteger();
    }

    static final class TraceHandler implements InvocationHandler {
        final Work target;
        final Stats stats;

        TraceHandler(Work target, Stats stats) {
            this.target = target;
            this.stats = stats;
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws Throwable {
            stats.adviceEntries.incrementAndGet();
            System.out.println("TRACE before " + method.getName());
            try {
                Object result = method.invoke(target, args);
                System.out.println("TRACE returning " + method.getName());
                return result;
            } catch (InvocationTargetException wrapped) {
                Throwable original = wrapped.getCause();
                System.out.println("TRACE throwing "
                        + original.getClass().getSimpleName());
                throw original;
            }
        }
    }

    static Work wrap(Work target, Stats stats) {
        return (Work) Proxy.newProxyInstance(
                Work.class.getClassLoader(),
                new Class<?>[]{Work.class},
                new TraceHandler(target, stats));
    }

    static Work wrapOnce(Work target, Stats stats) {
        if (Proxy.isProxyClass(target.getClass())
                && Proxy.getInvocationHandler(target) instanceof TraceHandler) {
            return target;
        }
        return wrap(target, stats);
    }

    public static void main(String[] args) {
        Core raw = new Core();
        Stats duplicateStats = new Stats();
        Work duplicated = wrap(wrap(raw, duplicateStats), duplicateStats);

        System.out.println("DOUBLE_RESULT " + duplicated.execute("A"));
        System.out.println("DOUBLE_COUNTS advice="
                + duplicateStats.adviceEntries.get()
                + " business=" + raw.calls.get());

        Core protectedCore = new Core();
        Stats protectedStats = new Stats();
        Work first = wrapOnce(protectedCore, protectedStats);
        Work second = wrapOnce(first, protectedStats);
        System.out.println("SAME_PROXY " + (first == second));
        System.out.println("ONCE_RESULT " + second.execute("B"));
        try {
            second.execute("bad");
        } catch (IllegalArgumentException error) {
            System.out.println("CALLER " + error.getMessage());
        }
        System.out.println("ONCE_COUNTS advice="
                + protectedStats.adviceEntries.get()
                + " business=" + protectedCore.calls.get());
    }
}
~~~

Compile and run (JDK 17 or later):

~~~bash
javac --release 17 -encoding UTF-8 DuplicateAdviceDemo.java
java DuplicateAdviceDemo
~~~

Stdout verified by actual execution:

~~~text
TRACE before execute
TRACE before execute
BUSINESS execute A
TRACE returning execute
TRACE returning execute
DOUBLE_RESULT ok:A
DOUBLE_COUNTS advice=2 business=1
SAME_PROXY true
TRACE before execute
BUSINESS execute B
TRACE returning execute
ONCE_RESULT ok:B
TRACE before execute
BUSINESS execute bad
TRACE throwing IllegalArgumentException
CALLER invalid id
ONCE_COUNTS advice=2 business=2
~~~

### 10.1. Why `DOUBLE_COUNTS advice=2 business=1`?

Calling `duplicated.execute("A")` passes through the outer proxy, the inner proxy, and then reaches `Core`. Both `TraceHandler` instances increment the counter, whereas `Core.execute()` runs only once because each handler calls its target exactly once.

In auditing problems, two `TRACE before` entries can be wrong because the same logical event fired twice; yet **business call count** did not double. If another `around` intentionally retries, you would also need to check `proceed` counts, since the target can run repeatedly.

### 10.2. Meaning of `SAME_PROXY true`

`wrapOnce` recognizes the **outermost** proxy created by this example's `TraceHandler` and avoids adding another wrapper. Two separate invocations—`execute("B")` and `execute("bad")`—yield **two advice entries and two business invocations**, accurately one entry per call.

However, `wrapOnce` **is not a universal weaving detection solution**:

- It does not detect already-woven bytecode.
- It cannot see through a different kind of proxy handler to know a `TraceHandler` sits inside.
- Two handlers of the same class may hold **different business configurations**, hence not necessarily duplicates.
- Another proxy library may not use JDK `Proxy`.
- Classes instrumented at load time are also unrecognized from the outermost proxy type.

The lesson is **controlling registration and policy identity layers**, rather than relying solely on `instanceof` for every case.

### 10.3. Errors and Caller Contract

`execute("bad")` throws `IllegalArgumentException`. Reflection's `Method.invoke()` wraps the cause inside `InvocationTargetException`; the handler unwraps `getCause()` and rethrows the original exception. Preventing duplicate instrumentation **must not alter error types, return values, or business execution counts**.

## 11. Mechanisms to Prevent Repeated Weaving

Strategies should be chosen per architecture:

| Strategy | Where applied | Notes |
| --- | --- | --- |
| **Single ownership point** | Build/registration | Only one step owns each scope |
| **Separate raw and woven artifacts** | Build pipeline | Never feed woven output as raw input |
| **Clean, reproducible builds** | CI | Control caches and artifact provenance |
| **Weaver markers if supported** | Bytecode/build | Markers must have clear version/policy semantics |
| **Idempotent registration** | Proxy factory | Do not add the same handler/policy twice |
| **Mutually exclusive pointcuts** | Aspect definition | Avoid two policies emitting the same event |
| **Behavioral contract tests** | Integration tests | Count advice and target independently |
| **Event-level idempotency keys** | Event sink | Protects at-least-once transport, does not alter bytecode |
| **Instrumentation inventory** | Production observability | Know which classes/agents/proxies are active |

### Where Can Markers Go Wrong?

A weaver may embed "processed" metadata. Yet a marker is useful only when the tool clearly defines:

- Which **weaver version** does it represent?
- Does it cover the entire class or only a subset of join points?
- When pointcuts change, will the class receive additional weaving?
- If the first pass failed midway, does the marker reflect partial state?
- If another agent injects instrumentation, can the marker detect it?
- When a class loads from another classloader, does identity still match?

**Idempotent weaving is a testable contract**, not an innate property of every class file. Do not manually insert bytecode markers without knowing how the engine and verifier accept them.

## 12. Load-Time Weaving, Retransformation, and Transformer Registration

A system using a Java agent can register one or more `ClassFileTransformer` instances. During class loading or certain retransformation/redefinition operations, transformers apply according to Java Instrumentation rules.

Risks to check:

1. The same transformer accidentally registered multiple times.
2. Two different agents instrumenting the same bytecode with **overlapping policies**.
3. Classes already woven at build time still getting instrumented by a runtime transformer.
4. A multi-step transformer pipeline inserting the same measurement/audit snippet twice.
5. State caches keyed by **class name** without distinguishing classloaders.
6. Reload/retransform mechanisms failing to update policies as operations teams assume.

In particular, avoid stating: "calling retransform N times means advice is stacked N layers deep." That is **not true by default** because source bytecode and transformer application order in retransformation follow their own contracts. To draw conclusions, inspect transformer counts, actual class bytes, and real advice entry counts in a controlled environment.

## 13. Bridge, Synthetic Methods, and Nested Calls

The Java compiler can emit **bridge methods** to support generic erasure and covariant returns. Example:

~~~java
class Parent<T> {
    T value() { return null; }
}

class Child extends Parent<String> {
    @Override
    String value() { return "x"; }
}
~~~

This is an illustrative Java snippet, not a standalone program with `main`. A compiler may emit a bridge method alongside the implementation. If both the bridge and the implementation are execution join points matched by a pointcut, a single call path can trigger advice on **two distinct methods** even though **no class was woven twice**.

When in doubt, inspect:

- `Method.isBridge()`, `Method.isSynthetic()`.
- Method descriptors and declaring types, not only method names.
- Join point model: method call, execution, or both?
- Call path from bridge to implementation.
- Tool rules for skipping/merging synthetic methods.
- Expected event count per **JVM method execution** vs. **logical Java API call**.

Similarly, recursion and self-invocation can create multiple valid executions. With external proxies, self-invocation can bypass the proxy; with classes bytecode-woven at execution join points, internal calls can be observed. That is a **coverage difference**, not automatically a repeated-weaving bug.

## 14. Retries, Proceed, and Target Execution Counts

In AOP, an **around advice** controls `proceed` per policy. With valid retries:

~~~text
Caller
  |
RetryAdvice
  +--> proceed attempt #1 -> error
  +--> proceed attempt #2 -> success
  |
result
~~~

If timer/audit sit **inside** retry, they can run on each attempt; if **outside**, they may run once per overall request. This is a consequence of advice placement, not necessarily duplicate weaving.

Another serious bug is an around advice **accidentally calling `proceed` twice** without a retry policy. Then business execution count doubles too. Diagnostics must separate:

- **Double advice wrapping:** advice=2, target=1.
- **Duplicate `proceed` call:** target can be 2.
- **Contracted retry:** target=2 or more, distinct attempt IDs.
- **Queue redelivery:** logical operation/event ID repeats outside method boundaries.

Never fix the issue by merely deduplicating logs downstream if business side effects already ran multiple times.

## 15. Multiple Classloaders and Multiple Versions

In the JVM, class identity is not just the fully qualified name; it also depends on the **defining classloader**. Two classes with identical binary names loaded by two loaders can be two distinct runtime classes.

An instrumentation cache using only `"com.example.Service"` as its key can:

- Skip the second classloader because the same name in the first loader was marked.
- Falsely report "double woven" despite two distinct classes.
- Read the wrong bytecode version or agent policy.
- Hold strong references to old loaders, leaking memory after reloads.

A diagnostic tool should observe **classloader identity, module, code source, and artifact version** where needed. However, do not turn all of these into unbounded-cardinality metric labels; store them in controlled traces/debug logs.

## 16. Distinguishing Duplicate Advice from Duplicate Delivery

Suppose there is only one advice entry:

~~~text
Advice -> Event E-42 -> Queue -> Consumer #1
                             -> redelivery -> Consumer #1 again
~~~

Dashboards or DBs may contain two records for `E-42` even though advice ran once. The bug lies in **delivery/consumer**, not weaving. An at-least-once system may need an **idempotency key** at the consumer/sink, yet that fix **does not solve** double-wrapped advice occurring before the event is created.

Conversely, if two advice entries generate two different event IDs carrying the same logical audit meaning, a simple event-ID key will not catch semantic duplication. You may need a policy key such as `(logicalOperationId, eventType, phase)` per business contract.

Still, never deduplicate blindly by `methodName` or timestamp: two valid concurrent calls can share names or occur within the same millisecond.

## 17. Practical Diagnostic Workflow

**Step 1 — State an explicit contract:** e.g., "one `AuditOrderCompleted` per successful logical order," "one timer per attempt," or "one trace span per method execution."

**Step 2 — Build a minimal case:** one method, deterministic input, no retry/async while hunting duplicate instrumentation, clear result and exception.

**Step 3 — Count independently:** each aspect/advice entry, each target execution, emitted events, events reaching the sink. Do not infer from logs.

**Step 4 — Verify join points:** call or execution? Any bridge/synthetic? Overloads? Nested methods? Overlapping pointcuts?

**Step 5 — List all instrumentation layers:** compile-time/binary weaving, LTW agents, retransformation, proxy factories, and interceptors.

**Step 6 — Inspect artifacts and loaded classes:** did the same class file pass through two build steps, are weaver markers present, which classloader is used, which version is deployed?

**Step 7 — Isolate in test environments:** proxy only, bytecode weaving only, agent only, then combine to pinpoint the duplicating layer. Never disable mandatory protections or audits in production just to test.

**Step 8 — Fix at the source:** build error → fix pipeline; double-wrapped proxy → fix registration; overlapping pointcuts → fix ownership; duplicate delivery → fix consumer/idempotency.

**Step 9 — Regression test:** after fixing, confirm exactly one policy application per contract and that returns/exceptions/target call counts remain accurate.

## 18. Minimal Test Matrix

| Case | Expectation |
| --- | --- |
| Clean build and single weave | One policy application at expected join point |
| Attempt re-weaving same artifact | Tool handles explicitly, never silently duplicates behavior |
| Proxy wrapped only once | One advice entry per call |
| Proxy accidentally wrapped twice | Test detects `advice=2, business=1` |
| Idempotent registration in example | Returns same proxy and wraps no further |
| Two overlapping pointcuts | Test both policies accurately if intentional |
| Call + execution join points | Distinguish kind and scope |
| Bridge/synthetic method | Check semantics when methods forward |
| Retry | Count per attempt, do not mistake for double weaving |
| Target throws exception | Original error preserved |
| Direct target call bypassing proxy | Do not expect proxy advice unless another layer exists |
| Load-time agent + woven artifact | Test real overlap |
| Two classloaders | Do not confuse same name as same class |
| Queue redelivery | Identify via event ID/sink, do not blame advice |
| Concurrent calls | Thread-safe counts and IDs distinguishing invocations |

Independent assertion example:

~~~text
given: one selected invocation, no retry
when:  instrumented.execute("A")
then:
    auditEntries == 1
    businessExecutions == 1
    callerResult == "ok:A"
~~~

This is pseudocode describing a contract. When two valid advices match together, keep two counters keyed by **policy identity**, rather than merging them into one number and assuming one is a bug.

## 19. Bad Fixes That Cause Serious Consequences

- **`static boolean alreadyRan` flag:** after the first call, all subsequent calls may be skipped; also races across threads.
- **`ThreadLocal` guard without cleanup:** state leaks into subsequent requests in thread pools. If guarded, restore in `finally` and distinguish nested calls.
- **Rejecting every second proxy:** can strip valid security/caching/tracing layers.
- **Deduplicating by method name:** overloads have different signatures, and independent calls share names too.
- **Deduplicating by timestamp:** identical timestamps do not prove duplicate invocations.
- **Deduplicating only at log sink:** advice side effects still run twice upstream of the sink.
- **Keeping versionless markers:** pointcut changes may be wrongly skipped or classes only partially instrumented.
- **Assuming agent startup means all classes are woven:** classloaders, load order, scope, and transformer capabilities can restrict it.
- **Disabling an advice without checking precedence:** can drop denial audits or exception-path metrics.
- **Fixing retries by banning all repeated calls:** can break designed and tested recovery policies.
- **Logging full args/returns to find duplicates:** data leaks, overhead, and excessive label cardinality.

## 20. Advanced: Idempotence at the Right Layer

Distinguish three idempotence contracts:

1. **Build idempotence:** rerunning build/weaving pipelines with proper inputs yields behaviorally equivalent artifacts without unintended duplicate injection.
2. **Instrumentation registration idempotence:** registering the same handler/policy repeatedly does not stack equivalent layers.
3. **Event processing idempotence:** processing the same event repeatedly causes no extra storage side effects outside contract.

These three layers **do not substitute for one another**. Perfect sink deduplication does not remove upstream overhead of two advices. A `wrapOnce` factory does not catch duplicate woven classes in bytecode. A weaver with markers does not stop queue redelivery.

When identifying policies, you can design a key like `(instrumentationId, policyVersion, joinPointIdentity)` for static scope, plus `invocationId` or `logicalOperationId` for runtime counts. Exact keys depend on the contract: `before` and `after` events have different phases and must not be dropped as duplicates; two retry attempts may need to stay separate.

## 21. Self-Check Questions

**Question 1.** A method prints two TRACE lines; does that prove its bytecode was woven twice?  
**Answer:** No. It could be two proxies, two advices, multiple join points, or sink duplication. Measure advice entries and target invocations separately while checking instrumentation mechanisms.

**Question 2.** Two audit-logging proxies wrap a target, each forwarding exactly once. Does the target run twice?  
**Answer:** Not necessarily; the Java example shows advice running twice while the target runs once.

**Question 3.** Why can you not assert that retransforming twice always injects advice twice?  
**Answer:** Because supplied bytecode and transformer operation follow JVM and tool contracts; verify empirically.

**Question 4.** Why can bridge methods give the impression of duplicate advice?  
**Answer:** The same call path can traverse both bridge and implementation as two execution join points, even though each method was instrumented once.

**Question 5.** When advice runs twice yet target runs once, where should you investigate first?  
**Answer:** Check proxy nesting, policy registration, weaving scope, or overlapping pointcuts—do not modify business logic to avoid duplicate runs.

**Question 6.** If one event ID appears twice in the DB yet advice count is one, what do you infer?  
**Answer:** Likely a bug in event delivery, consumer, or exporter; no evidence of double weaving.

**Question 7.** Does a global `alreadyExecuted` flag safely fix double advice?  
**Answer:** No. It drops independent calls, is thread-unsafe, and ignores policy/invocation identity.

**Question 8.** Should two advices matching the same join point always be treated as a bug?  
**Answer:** Only if they violate their contract. Auditing and metrics running together can be right; emitting the same audit event twice unintentionally is a bug.

## 22. Summary

**Repeated weaving** can produce multiply injected cross-cutting behavior, yet **duplicate advice** can also stem from nested proxies, overlapping pointcuts, multiple instrumentation layers, bridge methods, or valid join point sequences. **Two identical logs are insufficient to prove the bug source.** Define what one operation/invocation/attempt means, count advice entries and business executions independently, and trace through the entire build, class-loading, proxy-registration, and event-delivery pipeline.

Robust design includes **clear ownership per policy**, separation of raw/woven artifacts, controlled weavers/transformers, properly scoped idempotent registration, meaningful pointcuts, non-sensitive diagnostic metadata, and integration tests on real call paths. The goal is not forbidding calls from having multiple advices, but ensuring **each cross-cutting behavior applies the exact contracted number of times**, preserving business results and exceptions while keeping audit/metric counts truthful.
