# Preventing Circular Dependencies Between Aspects

When **multiple aspects** participate in an **Aspect-Oriented Programming (AOP)** program, they can depend on one another for advice ordering, invoked services, initialized instances, or runtime callbacks. If those relationships form a **dependency cycle**, the system may fail to build configuration, fail to instantiate objects, run advice into infinite recursion, trigger a log storm, or deadlock. Merely reordering declarations does not necessarily address the root cause.

**Lesson objectives:** recognize different kinds of cycles, represent relationships semantically, detect them upfront with **DAG/topological sort** when appropriate, prevent an advice from intercepting its own supporting path, design one-way dependencies, and test success, error, retry, and asynchronous paths. This knowledge applies to **foundational and advanced AOP in general**; specific pointcut syntax, precedence, and instantiation models depend on the implementation mechanism.

## 1. Recap of relevant components

- **Join point:** a point in the program where interception is possible, e.g., method call or method execution when supported by the model.
- **Pointcut:** a condition selecting which join points receive advice.
- **Advice:** before, after, around, or other logic executing at a selected point.
- **Aspect:** a unit grouping pointcuts/advices, possibly owning state or dependencies.
- **Weaving:** integrating advice into the program via compilation, bytecode, load-time, or proxy/wrapper.
- **Precedence:** priority/nesting scope ordering among multiple advices matching the same point.
- **Continuation/proceed:** the ability for an around advice to allow inner processing to proceed.

Aspect A selecting the same join point as Aspect B **is not enough to create a cycle**. A cycle arises only when a dependency path **returns to an already-visited node**, according to the relation kind under analysis.

For example:

~~~text
AUTH -> TRANSACTION -> AUDIT -> AUTH
~~~

If every arrow means "the aspect on the left must wrap outside the aspect on the right", this is an impossible precedence cycle. However, if `A.before`, `B.before`, then `B.after`, `A.after` run, that can be a completely valid nested stack, not a cycle.

## 2. Classification of circular dependency types

| Cycle type | What does an edge mean? | Typical consequence | Remediation approach |
| --- | --- | --- | --- |
| **Precedence** | A must sit outside / precede B | No ordering satisfies all constraints | Analyze invariants, drop invalid constraints, detect cycles |
| **Initialization** | A needs B's instance at creation time | Constructor recursion or failure to construct objects | Dependency inversion, extract independent core/sinks |
| **Runtime call/reentrancy** | Advice A calls a method intercepted by A again | `StackOverflowError`, log storm, timeouts | Narrow pointcuts, separate helpers and sinks |
| **Event/callback** | A emits an event causing a listener to call back into A | Infinite event loops, queue overload | One-way event flow, deduplication, termination |
| **Lock/deadlock** | A holds L1 waiting on L2; B holds L2 waiting on L1 | Multiple threads hang waiting | Enforce lock ordering, avoid callbacks inside critical sections |
| **Retry/fallback** | A retries through B; B falls back to A | Repeated side effects, deadline expiration | Attempt budget, idempotency, eliminate cycle |
| **Weaving/instrumentation** | Helper code gets intercepted by advice | Self-triggering instrumentation | Exclude scope, test bytecode and runtime |

Each type requires **its own evidence and solution**. A precedence cycle detector cannot automatically detect every runtime call cycle; a `ThreadLocal` guard cannot solve a constructor dependency cycle.

## 3. Precedence cycles: no valid linear order exists

Explicit convention:

~~~text
A -> B  means  A must wrap outside B
~~~

Given:

~~~text
AUTH -> TX
TX -> AUDIT
AUDIT -> AUTH
~~~

to satisfy all constraints, AUTH must sit outside TX, TX outside AUDIT, and AUDIT outside AUTH. No valid outermost layer exists.

**Never silently pick class-name or build order** to hide the bug. When relationships are mandatory constraints for security, transactions, and auditing, report a **configuration error** before serving requests.

### 3.1 You may be mismodeling a requirement

A requirement like "Audit must run before business starts and after the outcome is known" **does not mean** having both edge `AUDIT -> BUSINESS` and edge `BUSINESS -> AUDIT`. A single **around advice** can wrap business:

~~~text
AUDIT.before
    BUSINESS
AUDIT.after or AUDIT.error
~~~

Entry and exit are two phases of one wrapper; the nested structure itself **contains no cycle**.

Similarly, if "Transaction must start before business and commit after business", that is usually a **surround** relationship, not two conflicting precedence constraints.

### 3.2 Partial order instead of ordering every aspect

A program may need:

~~~text
AUTH -> CACHE
TRANSACTION -> MUTATION
METRICS may be independent
AUDIT needs to see denied and successful outcomes
~~~

The first two lines express placement, whereas the latter two state an **observation contract**. You do not necessarily need a total order over all aspects. **Partial order** avoids inventing unfounded edges, reducing false cycle risks.

## 4. Directed graphs and cycle detection

A **directed acyclic graph (DAG)** is a directed graph **with no cycles**. With edges "A must precede B", a **topological order** can be constructed whenever the graph is a DAG.

Example:

~~~text
AUTH -> CACHE -> TRACE
   \--------------^
~~~

Valid order: `AUTH, CACHE, TRACE`.

Example with a cycle:

~~~text
A -> B
B -> C
C -> A
~~~

Any linear order violates at least one edge.

### 4.1 Three-state DFS

A cycle-checking algorithm:
- **WHITE / 0:** unvisited.
- **GRAY / 1:** currently visiting node, still on the recursion stack.
- **BLACK / 2:** finished exploring all outgoing edges.

When DFS encounters a **GRAY** node, there is a path back to an active node → **cycle**. Encountering a **BLACK** node may simply be a **shared dependency** (two aspects both requiring a third aspect), not a cycle.

For useful error messages, keep the stack and print the cycle path: `AUTH -> TX -> AUDIT -> AUTH`, rather than just saying "ordering error".

### 4.2 Kahn's algorithm

Alternative:
1. Compute each node's indegree.
2. Enqueue nodes with indegree=0.
3. Pop each node, append to result, decrement indegrees of its neighbors.
4. If not all nodes can be popped, the graph contains a cycle.

Both DFS and Kahn have `O(V + E)` complexity with suitable adjacency lists, where V is the number of nodes and E the number of edges. DFS is convenient for displaying the cycle path; Kahn is convenient for inspecting which nodes remain blocked.

### 4.3 Run topological sort only on the right graph

Do not mix indiscriminately:
- Precedence edges "A must be outside B".
- Dependency edges "A needs B to initialize".
- Runtime edges "A may call B".
- State edges "A writes to B's state".

A runtime call cycle can **have a valid termination condition**, whereas a mandatory precedence cycle cannot be satisfied in a linear chain. **Label and classify edges before analyzing.**

## 5. Java 17: detecting cycles before composing advice

Standalone Java 17 example. Each `Rule` holds an aspect name and a list of aspects **that must sit inside it**. `A -> B` means A wraps outside B. DFS rejects cycles and edges to nonexistent nodes, then produces a topological order and builds the wrappers.

Create the file `AspectCycleDemo.java`:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public class AspectCycleDemo {
    record Rule(String name, List<String> mustWrap) {}

    @FunctionalInterface
    interface Action {
        String run(String id);
    }

    static void visit(
            String name,
            Map<String, List<String>> graph,
            Map<String, Integer> state,
            List<String> path,
            List<String> finished) {
        int current = state.getOrDefault(name, 0);

        if (current == 1) {
            int begin = path.indexOf(name);
            List<String> cycle =
                    new ArrayList<>(path.subList(begin, path.size()));
            cycle.add(name);
            throw new IllegalArgumentException(
                    "cycle " + String.join(" -> ", cycle));
        }
        if (current == 2) {
            return;
        }

        state.put(name, 1);
        path.add(name);
        for (String inner : graph.get(name)) {
            if (!graph.containsKey(inner)) {
                throw new IllegalArgumentException(
                        "unknown aspect " + inner);
            }
            visit(inner, graph, state, path, finished);
        }
        path.remove(path.size() - 1);
        state.put(name, 2);
        finished.add(name);
    }

    static List<String> resolve(List<Rule> rules) {
        Map<String, List<String>> graph = new LinkedHashMap<>();
        for (Rule rule : rules) {
            if (graph.putIfAbsent(
                    rule.name(), List.copyOf(rule.mustWrap())) != null) {
                throw new IllegalArgumentException(
                        "duplicate aspect " + rule.name());
            }
        }

        Map<String, Integer> state = new HashMap<>();
        List<String> finished = new ArrayList<>();
        for (String name : graph.keySet()) {
            visit(name, graph, state, new ArrayList<>(), finished);
        }
        Collections.reverse(finished);
        return List.copyOf(finished);
    }

    static Action wrap(String name, Action next) {
        return id -> {
            System.out.println(name + " before");
            try {
                String result = next.run(id);
                System.out.println(name + " after");
                return result;
            } catch (RuntimeException error) {
                System.out.println(name + " error");
                throw error;
            } finally {
                System.out.println(name + " finally");
            }
        };
    }

    static Action chain(List<String> outerFirst) {
        Action current = id -> {
            System.out.println("BUSINESS " + id);
            if ("fail".equals(id)) {
                throw new IllegalStateException("failure");
            }
            return "done:" + id;
        };
        for (int i = outerFirst.size() - 1; i >= 0; i--) {
            current = wrap(outerFirst.get(i), current);
        }
        return current;
    }

    static void scenario(Action action, String id) {
        System.out.println("CASE " + id);
        try {
            System.out.println("RESULT " + action.run(id));
        } catch (RuntimeException error) {
            System.out.println("CALLER "
                    + error.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) {
        List<Rule> valid = List.of(
                new Rule("AUTH", List.of("CACHE", "TRACE")),
                new Rule("CACHE", List.of("TRACE")),
                new Rule("TRACE", List.of()));

        List<String> order = resolve(valid);
        System.out.println("ORDER " + String.join(">", order));
        Action action = chain(order);
        scenario(action, "ok");
        scenario(action, "fail");

        System.out.println("CASE cycle");
        try {
            resolve(List.of(
                    new Rule("X", List.of("Y")),
                    new Rule("Y", List.of("Z")),
                    new Rule("Z", List.of("X"))));
        } catch (IllegalArgumentException error) {
            System.out.println("REJECT " + error.getMessage());
        }

        System.out.println("CASE unknown");
        try {
            resolve(List.of(
                    new Rule("AUDIT", List.of("MISSING"))));
        } catch (IllegalArgumentException error) {
            System.out.println("REJECT " + error.getMessage());
        }
    }
}
~~~

Run with **JDK 17 or later**:

~~~bash
javac AspectCycleDemo.java
java AspectCycleDemo
~~~

Exact stdout of the example:

~~~text
ORDER AUTH>CACHE>TRACE
CASE ok
AUTH before
CACHE before
TRACE before
BUSINESS ok
TRACE after
TRACE finally
CACHE after
CACHE finally
AUTH after
AUTH finally
RESULT done:ok
CASE fail
AUTH before
CACHE before
TRACE before
BUSINESS fail
TRACE error
TRACE finally
CACHE error
CACHE finally
AUTH error
AUTH finally
CALLER IllegalStateException
CASE cycle
REJECT cycle X -> Y -> Z -> X
CASE unknown
REJECT unknown aspect MISSING
~~~

### 5.1 Why is the result `AUTH>CACHE>TRACE`?

DFS with the edges:

~~~text
AUTH -> CACHE
AUTH -> TRACE
CACHE -> TRACE
~~~

appends TRACE to `finished` before CACHE and AUTH; reversing that list yields the topological order `AUTH, CACHE, TRACE`. The builder constructs wrappers **from inside out**:

~~~text
current = Business
current = TRACE(current)
current = CACHE(current)
current = AUTH(current)
~~~

When calling `action.run("ok")`, `AUTH.before` runs first and `AUTH.finally` runs last. These are the semantics of the **simulated wrapper**, not a universal numeric priority rule across all AOP engines.

### 5.2 Why is `X -> Y -> Z -> X` rejected?

DFS starts at X, visits Y, Z, and sees X **still on the stack** (GRAY). The cycle is reported explicitly; the program refuses to build wrappers from contradictory config.

The `unknown aspect MISSING` error triggers because a constraint references a node absent from the list. Missing edges are not silently ignored, preventing chains that violate intent.

### 5.3 Example limitations

- `Rule` is a demo program construct, **not universal pointcut/precedence syntax**.
- The program uses Java wrappers; it does not weave bytecode with an AOP tool.
- It detects **static precedence cycles**, not constructor/service cycles or runtime recursion.
- Each wrapper calls `next.run` exactly once. A real around advice may short-circuit or retry if the model permits.
- The labels AUTH/CACHE/TRACE only simulate ordering; they contain no real authorization, caching, or tracing propagation.
- If an AOP model has different precedence rules for independent before/after advices, do not infer that ordering from this wrapper program.

## 6. Initialization cycles: aspect A needs B, and B needs A

Example:

~~~text
AuditAspect constructor -> MetricsService
MetricsService constructor -> TracingAspect
TracingAspect constructor -> AuditAspect
~~~

If every dependency is needed **immediately during object construction**, A cannot finish without B, B cannot finish without C, and C cannot finish without A. A system may detect an initialization error, or without checks cause repeated constructor calls.

### 6.1 Fix by separating into one-way dependencies

A better architecture:

~~~text
AuditAspect ------MetricsAspect -----+--> DiagnosticsSink
TracingAspect ----/
~~~

Each aspect depends on a **minimal event-receiving** interface. `DiagnosticsSink` must not call back into methods intercepted by those aspects.

Abstraction example:

~~~java
interface MetricRecorder {
    void count(String eventName);
}
~~~

This is a **declaration snippet**, not a standalone program. An implementation can forward metrics through a buffer or observability system, yet must uphold a contract not to recurse back into the emitting aspect itself.

### 6.2 Lazy injection is not cycle elimination

If B's instantiation is deferred until the first invocation enters A, yet A still calls B and B still calls A, the runtime cycle **still exists**. Laziness may shift **when the error manifests**, without changing the dependency path's meaning.

A proper fix requires **changing the edge structure**: push shared logic down into a lower-level service, switch interactions to one-way events, or split responsibilities.

### 6.3 Avoid business work in constructors

Aspect constructors should not arbitrarily emit audits, call APIs, trigger weaving, or access services in an **unready** state. Bootstrap should focus on wiring dependencies. Request processing can start after required components are constructed and verified.

## 7. Runtime cycles: advice calls itself recursively

A common danger is an overly broad pointcut:

~~~text
Service.handle()
   -> LoggingAdvice
        -> LogService.write()
             -> LoggingAdvice
                  -> LogService.write()
                       -> ...
~~~

If `LogService.write` is also matched by LoggingAdvice's pointcut, logging itself triggers another logging invocation. This is **reentrancy/call cycle**, even when the precedence DAG has no errors.

Impacts can include:
- `StackOverflowError`, CPU spikes, and log storms.
- Multiple events for one invocation skewing metrics.
- Increased latency or timeouts.
- Data leaks if logging continues printing sensitive arguments/context.
- Exceptions from the logger masking the original business error.
- OOM risk when one event spawns many secondary events.

### 7.1 Prevent via pointcut scoping

Prefer selecting only the **business boundaries needing observation**, and exclude:
- Advice helper code.
- Log/metric writers or exporters.
- Event dispatch infrastructure.
- `InvocationHandler`/proxy internals.
- Aspect management and lifecycle operations.

Scope pseudocode example:

~~~text
include: application.publicBusinessOperations
exclude: logging.sinks, tracing.exporters,
         metrics.collectors, aspect.helpers
~~~

There is no universal syntax for the two lines above; use your actual tool's rules. **Excluding infrastructure from logging advice** does not mean letting infrastructure bypass mandatory security requirements at other boundaries.

### 7.2 Never invoke the proxy itself to “proceed”

A handler can make this mistake:

~~~text
handle(proxy.method):
    return proxy.method()
~~~

If `proxy.method` re-enters the same handler, infinite recursion occurs. A delegating proxy must usually call **the target or the next interceptor**. If retry is needed, bound attempt counts and avoid repeating side effects.

### 7.3 Self-invocation differs from circular dependencies

In a proxy delegation model:

~~~text
Client -> Proxy.outer() -> Target.outer()
                                  |
                                  +--> this.inner() on target
~~~

Calling `this.inner()` can **bypass the proxy**, causing advice for `inner` not to run. That is a **coverage gap**, not reentrancy. Conversely, when a handler calls `proxy.outer()` from inside itself, there is a risk of **self-reentrancy**.

A subclass proxy mechanism may dispatch differently; analyze real call paths rather than equating all proxies or all method execution kinds.

## 8. Using guards appropriately without masking security holes

A thread-scoped guard can stop **logging advice** from logging while already inside a logging path:

~~~text
if alreadyLoggingOnCurrentThread:
    proceedWithoutThisOptionalLog()
else:
    markLogging()
    try:
        recordMinimalEvent()
        proceed()
    finally:
        restorePreviousMark()
~~~

This is **pseudocode**. A guard is appropriate **only when skipping auxiliary logs on reentrant invocations is permitted**. It does not replace pointcut scoping, does not check cycles statically, and does not automatically handle async paths switching threads.

**Never use a guard to skip authorization, validation, or mandatory auditing.** A security policy only needs to be reached on a reentrant call for skipping to become a vulnerability. Access control must rely on trusted boundaries and be tested on both direct and proxy calls.

### 8.1 `ThreadLocal` and async

`ThreadLocal` tracks state **of a Java thread**, and does not automatically follow a logical request across executors or remote calls. If an event cycle crosses threads or processes, the guard may no longer see the marker. Use a **logical flow** design, hop limits, or proper event deduplication when truly needed, while ensuring no unnecessary tokens/PII are propagated.

### 8.2 Guards must restore state

For nested calls, simply calling `set(false)` in `finally` can clear an outer scope's marker if the previous value is ignored. **Snapshot and restore**, or use an appropriate scope/stack mechanism. This is critical when thread pools reuse threads.

## 9. Events and callbacks creating indirect cycles

Not every cycle is direct:

~~~text
Aspect A updates Store
Store notifies Listener B
Listener B calls Service C
Service C passes through Aspect A
Aspect A updates Store again
~~~

This cycle can run **synchronously or asynchronously**. With a queue, the stack may not overflow, yet event counts grow without bound.

Countermeasures:
- Define which events may **spawn secondary events**.
- Use event IDs/correlation and contract-based deduplication.
- Prevent listeners from re-emitting the same event type back to the source without a termination condition.
- Enforce deadlines, retry budgets, and TTLs on workflows.
- Avoid uncontrolled callbacks while holding locks.
- Set queue limits/backpressure and alert on event counts per business operation.
- Ensure sink failures do not invoke **the failing sink itself** endlessly to report errors.

### 9.1 Lock cycles

If:
- Thread 1 holds `L1`, advice A calls B and waits for `L2`.
- Thread 2 holds `L2`, advice B calls A and waits for `L1`.

That is a **wait-for cycle**, which can cause deadlock. Enforce a consistent lock acquisition order, avoid arbitrary callbacks while holding locks, shorten critical sections, and run concurrency tests. Precedence order within one request does not guarantee lock ordering across multiple threads.

## 10. Do not confuse cycles with valid interactions

### 10.1 Multiple aspects matching the same point

~~~text
Authorization(Business)
Tracing(Business)
~~~

Two aspects selecting business does not prove a cycle. Only a **back-edge** (e.g., Tracing calling a method re-intercepted by Tracing) or contradictory precedence constraints creates a cycle problem.

### 10.2 Two-way before/after advices

In the chain:

~~~text
A(B(C(Business)))
~~~

entry follows `A.before -> B.before -> C.before`, while normal completion unwinds `C.after -> B.after -> A.after`. That is the natural result of nested calls.

### 10.3 Shared dependency node

Graph:

~~~text
A -> C
B -> C
C -> (none)
~~~

contains no cycle; two nodes depend on C. DFS must distinguish visiting a **completed** node from visiting a **currently active** node.

### 10.4 Valid recursion with a base case

A recursive search algorithm can revisit the same function at decreasing depth and stop at a base case. AOP does not forbid all recursion; define the **termination invariant**, depth bounds, and risk of advice duplicating observations. However, a logging advice calling a logger that re-triggers that same advice usually has no useful business base case.

## 11. Special analysis for retry, fallback, and transactions

Suppose:

~~~text
Retry(Transaction(Business))
Transaction(Retry(Business))
~~~

This is not a cycle merely because Retry and Transaction wrap one another. The two structures differ in **transaction boundary per attempt**. If retry is implemented to re-invoke the continuation multiple times, idempotency must be controlled.

A cycle occurs when:
- Retry A calls fallback B.
- Fallback B calls an endpoint intercepted by Retry A.
- There is no bound on attempts/hops/deadline.

Or an `ErrorTranslator` upon error emits an event to a service it intercepts itself, generating recurring errors and events.

A sound design must:
1. Classify retryable errors.
2. Bound attempt counts and total duration.
3. Prevent duplicating sensitive side effects.
4. Ensure rollback/commit per contract.
5. Emit audits/metrics per defined **request** or **attempt** unit.
6. Verify no reverse dependency exists via logging/error reporting.

## 12. When multiple weaving mechanisms exist

Compile-time/post-compile weaving may add helpers into bytecode. If another weaver has an overly broad pointcut, it might match the generated helpers and create duplicate instrumentation. A load-time agent or runtime proxy can also intercept calls to helpers depending on configuration.

**Do not assume** every weaver recognizes helpers as join points; that depends on the pointcut language and synthetic/generated-method exclusion rules.

Verification steps:
- Confirm the **actual set of selected join points**.
- Distinguish method `call` vs `execution` if the platform supports both.
- Check whether weaver-generated helper code gets re-selected.
- Check classloaders, artifacts, and tool versions.
- Keep unwoven inputs; never reweave casually without understanding the contract.
- Count how many times advices run per business event to catch double instrumentation.
- Compare clean vs incremental builds when changing pointcuts/precedence.

Reordering file reads or build order **cannot make an impossible precedence cycle valid**. If three constraints contradict, fix the constraints rather than tweaking compiler order.

## 13. Designing without cycles

### 13.1 Separate into one-way dependency layers

~~~text
Business operations
         |
         v
Interception / policy boundary
         |
         v
Small recorder / validation interfaces
         |
         v
Independent infrastructure sinks
~~~

Lower-layer components must not call back into upper-layer boundaries through the same instrumented paths, unless reentrant behavior is explicitly designed and verified.

### 13.2 Extract a shared service

If aspect A calls B for formatting while B calls A for auditing, usually extract a separate formatter or event publisher:

~~~text
A ---> SharedFormatter <--- B
A ---> SafeEventSink  <--- B
~~~

A and B depend **downward**, never calling across into each other to get their work done.

### 13.3 Consolidate inseparable invariants

If two aspects both demand "I must wrap outside the other" to manage the same transaction or resource, this may be an orchestration rule too tightly coupled to split into two independent wrappers. Consider a single orchestrator owning the resource, or move invariant logic into the core business layer and leave aspects to observe.

Do not merge every concern into a giant aspect out of habit; consolidate only where **dependencies cannot be resolved through clean boundaries**.

### 13.4 Fail fast and rollback policy

A builder should reject:
- Precedence graphs containing cycles.
- Unresolvable construction dependencies.
- Aspects/rules referencing nonexistent nodes.
- Configurations allowing logging advice to instrument the logger itself along a known dangerous cycle.
- Retries lacking a termination policy.
- Priority ties where order affects security yet remains unresolved.

Errors should display the exact **cycle path**, involved rules, and suggest decoupling dependencies. Retain the last verified configuration so you can roll back if a new change introduces a cycle.

## 14. Test matrix

| Scenario | What must be proven |
| --- | --- |
| Valid precedence DAG | Produces order satisfying all edges |
| A→B→C→A | Rejected and reports cycle path |
| A→C and B→C | Not mistaken for a cycle |
| Edge pointing to missing node | Configuration rejected |
| Duplicate aspect names | Never silently overwritten |
| Construction cycle | Detected before serving requests |
| Logging self-observation | No `StackOverflowError`/log storm |
| Proxy handler calling proxy itself | No unintended reentrancy |
| Self-invocation on target | Do not confuse bypass with recursion |
| Event listener callbacks | No unbounded event emission |
| Retry/fallback | Bounded attempts, safe side effects |
| Cache hit/authorization deny | Security obligations not bypassed |
| Exception/finally | Original error not masked, cleanup runs |
| Concurrency/locks | No deadlock from wait-for cycles |
| Async callbacks | Logical-flow bounds not forgotten |
| Multiple weaving tools | Helpers not instrumented or advices duplicated unintentionally |
| Build/redeploy | Updated precedence version actually active |
| Diagnostic logging | No unnecessary token/PII collection |

**Cycle-prevention tests** should use mock data and finite limits on call/event counts to fail early. You do not need to intentionally crash with `StackOverflowError` to prove recursion exists. For loggers, assert **one business invocation produces a fixed event count**; for precedence, assert advice order and error paths; for locks, use suitable concurrency tests.

## 15. Pre-production checklist

- [ ] Identified exact aspect, pointcut, advice type, and instance lifecycle for each aspect.
- [ ] Separated precedence, constructor, runtime call, callback, state, and lock edges.
- [ ] For precedence, built a DAG and checked cycles with DFS/Kahn.
- [ ] Printed specific cycle paths in error messages; never picked arbitrary order.
- [ ] Distinguished before/after nesting from true cycles.
- [ ] Verified pointcut scope does not select advice's own helpers causing reentrancy.
- [ ] Verified logging/metric sinks are one-way dependencies.
- [ ] Ensured proxy handlers never call the proxy itself when forwarding to target.
- [ ] Never used suppression guards to skip authorization or mandatory auditing.
- [ ] Defined termination for retry, fallback, event dispatch, and async workflows.
- [ ] Avoided uncontrolled callbacks while holding locks.
- [ ] Ensured event IDs, deduplication, TTL, quotas, and backpressure where needed.
- [ ] Tested multiple matching aspects, short-circuiting, error/finally, and direct/proxy paths.
- [ ] Checked classloaders, weaving scope, and generated/bridge methods per real model.
- [ ] Tested clean/incremental builds and artifact/runtime configuration.
- [ ] Measured overhead, log volume, stack depth, and events/attempts per request.
- [ ] Preserved ability to roll back to a verified graph and configuration.

## 16. Review questions

**Question 1.** A must wrap outside B, B outside C, C outside A. Can renaming classes solve this?

**Answer:** no. That is a precedence cycle. Mandatory constraints or architecture must be fixed.

**Question 2.** A and B both depending on C—is that a cycle?

**Answer:** no. Two edges converging on C do not return to A or B.

**Question 3.** A logging advice logs via a method also selected by its own pointcut. Why is that dangerous?

**Answer:** logging re-triggers the advice, emitting events repeatedly until resources are exhausted. Narrow the scope or extract an uninstrumented sink.

**Question 4.** Is a `ThreadLocal` flag skipping reentrant advice sufficient to guard a cycle across an event bus?

**Answer:** no. Events may run on another thread or process. Also, never use guards to skip mandatory security checks.

**Question 5.** Is `A.before -> B.before -> B.after -> A.after` a dependency cycle?

**Answer:** no. That is the normal semantics of two nested around wrappers.

**Question 6.** Why should a builder detect edges pointing to nonexistent aspects?

**Answer:** dropping missing edges can produce a chain violating invariants; report invalid config instead of silently altering intent.

**Question 7.** A runtime cycle where A calls B and B calls A via callbacks outside constructors—will an initialization dependency checker reliably catch it?

**Answer:** no. Check the runtime interaction graph and callback paths.

**Question 8.** Two aspects acquire locks in opposite orders; what can happen?

**Answer:** deadlock as each thread holds one lock waiting for the other. Enforce consistent lock ordering and avoid callbacks in critical sections.

## 17. Conclusion

**Preventing circular dependencies between aspects** does not mean "forbidding all nesting", but **preventing impossible constraints and call paths lacking reliable termination**. Three questions must be answered correctly:

1. **Are mandatory ordering constraints satisfiable?** For precedence, check the DAG and fail fast on cycles.
2. **Do aspects form circular dependencies during object creation?** If so, extract an independent foundational interface/service and orient dependencies one way.
3. **At runtime, does any advice re-invoke the point it intercepts?** If so, fix scope/helpers/sinks, define termination, and protect non-skippable obligations.

After eliminating cycles, verify **join point sets, advice ordering, exceptions, short-circuiting, retries, events, concurrency, and business outcomes**. A clean dependency graph is only a necessary condition; accurate runtime tests preserving security prove a multi-aspect coordination architecture is trustworthy.
