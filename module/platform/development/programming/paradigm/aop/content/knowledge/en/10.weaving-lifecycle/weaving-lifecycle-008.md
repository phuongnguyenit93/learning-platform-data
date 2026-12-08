# Comparing Coverage, Cost, and Operational Complexity Across AOP Weaving Times

## 1. Why Does Weaving Timing Affect Design?

In **Aspect-Oriented Programming (AOP)**, using **pointcuts** to select **join points** and **advice** to add new behavior describes only the logic. Equally important is **how and when** the system attaches that behavior to the program: at compile time, post-compile, when classes load, or when calls pass through a proxy/interceptor at runtime.

These strategies can produce the same simple trace:

~~~text
before
core: execute
after
~~~

Yet they are **not equivalent** on critical properties:

- **Coverage:** which calls, method bodies, library code, and class loaders can be intercepted; are internal calls, constructors, and field accesses covered?
- **Cost:** how much is paid for build-time weaving, class transformation on load, proxy creation, dynamic condition checks, call dispatch, storing new bytecode, and logging?
- **Operational complexity:** what build/deploy steps are needed, how easy is debugging missing advice, can class loaders or agents be controlled, and are updates/rollbacks safe?
- **Correctness:** are return values, exceptions, locking, advice ordering, and target execution counts preserved?

**The goal here is not finding an absolute "fastest" or "most powerful" technique.** The goal is knowing how to measure and weigh trade-offs against concrete requirements. Coverage depends on the **join point model** and instrumentation scope of the **chosen AOP tool**, not merely the label "compile-time" or "runtime."

## 2. Classify Properly Before Comparing

There are two distinct classification axes:

**Axis A — Timing of Behavior Binding**

1. **Compile-time weaving (CTW):** embeds AOP logic during or before program compilation.
2. **Post-compile/binary weaving (PCW):** takes an already-compiled artifact and transforms it into an artifact with AOP behavior before running.
3. **Load-time weaving (LTW):** transforms bytecode when classes are defined at runtime, based on a registered weaver or transformer.
4. **Runtime interception/wiring:** creates proxies/decorators or dispatchers/interceptor chains so calls flow through them at runtime.

**Axis B — Representation Layer Affected**

- Source code or abstract syntax tree (AST).
- Compiler intermediate representation (IR).
- Bytecode/class files or equivalent compiled artifacts.
- Object graph, proxy references, call routes, or invocation chains.

**Important:** load-time weaving typically still transforms **bytecode**, whereas runtime proxies may **leave target bytecode untouched**. Therefore, the two terms should not be treated as equivalent code-injection points.

A concrete AOP language may support multiple timings. Moreover, one project might combine binary weaving for one concern and proxies for another. That combination is valid yet risks overlapping advice applications.

## 3. One Requirement, Four Implementation Paths

Suppose we need to record before/after every execution of a business operation.

~~~text
                        ASPECT
              pointcut + before/after advice
                          |
             +------------+-------------+-------------+
             v            v             v             v
        COMPILE TIME   POST COMPILE   LOAD TIME    RUNTIME ROUTE
             |            |             |             |
        Compiler emits Weaver edits  Transformer   Proxy / decorator
        woven code     class/JAR     edits class   intercepts calls
             |            |          at define        |
             +------------+-------------+-------------+
                          |
                          v
                   Run real program
                          |
                     Join point matches?
                          |
                  +-------+-------+
                 No              Yes
                  |               |
                  v               v
              Advice does     Advice runs
              not run         on that turn
~~~

**Finishing weaving does not mean advice has run.** Compilation can finish today, classes load tomorrow, and join points execute only when requests arrive. Similarly, a proxy can exist without a single call ever traversing it.

When comparing weaving times, evaluate separately **when interception capability is established** and **when per-invocation costs are paid**.

## 4. Defining "Coverage" in a Testable Way

AOP coverage is not merely the percentage of methods that log. Separate at least five dimensions:

| Dimension | Question |
|---|---|
| **Join point kind** | Are method call, method execution, constructor, field get/set, and static initialization supported? |
| **Code scope** | Only modules we build, or binary libraries, multi-loader code, dynamically generated code? |
| **Call path** | Do callers go via proxy or directly to target? Is self-invocation recognized? |
| **Type/polymorphism** | Are interfaces, superclasses, subclass overrides, inherited methods, and bridge methods matched properly? |
| **Runtime conditions** | Do target subtypes, arguments, annotations, or control flow match one call and skip another? |

A useful measure:

~~~text
Required coverage =
    number of mandatory advice scenarios verified
    -------------------------------------------
    total mandatory scenarios per specification
~~~

This is a **project-defined testing metric**, not a built-in ratio reported by an AOP engine. The denominator must list **cases requiring protection/observation**. Do not collapse test cases into a raw method count and claim every call path is covered.

### 4.1. "Must Run" and "Must Not Run" Coverage

An overly broad pointcut is also a bug. Two checks apply:

- **Business-meaningful recall:** all mandatory paths have advice applied.
- **Business-meaningful precision:** out-of-scope paths do not have advice applied.

For instance, a policy intended only for public APIs that accidentally logs every internal helper increases cost, leaks data, or triggers advice recursion. Hence write both **positive tests** and **negative tests**.

### 4.2. Only a Coverage Map Has Value

A list saying "100% methods woven" is insufficient if callers run classes loaded by another loader or if a proxy is used on only one branch. Map out **actual join points** and **code paths reaching them**.

## 5. High-Level Comparison Table of Four Strategies

The table below expresses **common conditional tendencies**, not absolute rankings of specific products.

| Criterion | Compile-Time | Post-Compile Binary | Load-Time | Runtime Proxy/Interceptor |
|---|---|---|---|---|
| **Primary input** | Source/AST/IR + aspect | Class/JAR + aspect | Class bytes + transformer | Target/interface + handler |
| **Primary output** | Binary emitted from woven code | Woven binary | Transformed class definition | Proxy/reference/route |
| **Setup cost** | At build time | At build/release time | At class-loading time | When creating proxy/chain |
| **Runtime cost** | Advice code + dynamic predicates if any | Similar to woven binary | Advice code after transformation | Handler/delegation + advice code |
| **Can alter target body?** | Depends on compiler/weaver | Yes if engine supports | Yes if transformation is valid | Usually no need to alter body |
| **Self-invocation** | Visible if relevant execution woven | Visible if execution woven | Visible if execution woven | Can bypass proxy |
| **Binary-only libraries** | No source automatically; depends on pipeline | Can weave binaries | Can transform on load | Can wrap public boundary |
| **Constructor/field/static** | Depends on join point model | Depends on engine | Depends on engine | Interface proxy does not auto-support |
| **Inspectable artifact pre-deploy** | Often yes | Specific woven binary exists | Not necessarily a woven file on disk | Must inspect object wiring |
| **Notable operational complexity** | Compiler integration, rebuilds | Artifact provenance/re-weaving | Agent, loader, startup, modules | Reference routing, bypasses, chain order |
| **Typical rollback** | Redeploy prior build | Redeploy prior woven artifact | Update config/agent then restart or valid mechanism | Reissue references/chains per lifecycle |

Which option is "better" depends on required join point kinds, deployment constraints, and acceptable risk. Do not choose by counting "Yes" columns.

## 6. Compile-Time Weaving: Coverage, Cost, and Operations

### 6.1. Coverage

A compiler-integrated weaver can use source/AST/IR and type information to identify join points within **code passing through that compiler pipeline**. If the compiler and AOP language support method execution or call-site instrumentation, points in the compiled set can be woven before deployment.

Strengths:

- Clear **build inputs** and output artifacts; fits source-managed projects.
- Can leverage semantic information provided by the compiler.
- Produces behavior-bearing artifacts with less reliance on runtime agents.

Limits:

- Code in **binary-only** libraries does not automatically participate in source transforms; a compiler must explicitly support binary weaving to handle them.
- Classes generated or loaded outside the pipeline may miss coverage.
- Signature changes, package moves, or added overrides can alter pointcut matches after rebuilds.
- Interception of `private`/`final`/`static`/constructors depends on the compiler-weaver; **cannot be inferred from compile timing**.

### 6.2. Cost

Part of the cost shifts to the build:

- Analyzing type hierarchies and matching pointcuts.
- Transforming source/IR and generating helper code.
- Running compilation, artifact emission, and verification.
- Build caching/rebuilding when code or aspects change.

At runtime, **advice and dynamic condition costs still exist**. If advice performs I/O or a pointcut has dynamic predicates, woven code does not make those operations free.

### 6.3. Operational Complexity

- Requires compatible compiler/weaver toolchains.
- Workflows to inspect generated sources, warnings, build caches, and source maps.
- Artifacts must be rebuilt when aspect rules change.
- Deploy/rollback can be clean via immutable build artifacts.
- Specialized compiler extensions can break builds when upgrading compiler versions.

**Fits well when:** source and pipeline are controlled, reproducible artifacts are desired, and rebuilding/redeploying on aspect edits is acceptable.

## 7. Post-Compile Weaving: Coverage, Cost, and Operations

Post-compile weaving takes an **already-compiled artifact** and emits a **woven artifact**:

~~~text
Source -> compiler -> Original.class/JAR
                               |
                               v
                   Binary weaver + aspect
                               |
                               v
                     Woven.class/JAR
                               |
                               v
                            Runtime
~~~

### 7.1. Coverage

Useful when **library source is unavailable**, yet valid binaries exist that the weaver is permitted to instrument. Can select method executions or call sites inside classes/JARs fed to the weave step, depending on the AOP language.

However:

- Not every binary may or can be transformed depending on digital signatures, licenses, deployment policies, and engine support.
- If only the target is woven while a pointcut targets **call sites in callers outside the binary set**, those sites may remain untouched.
- If a new binary subclass is omitted from the pipeline, its overridden execution may be missed.
- Incompatible class file versions or unsupported instructions can trigger failures.

### 7.2. Cost

Adds a build/release step:

- Reading/decoding classes/JARs.
- Matching points and emitting instructions or helpers.
- Updating class metadata, stack map frames, and exception handlers as needed.
- Checking class-file correctness and testing the post-weave artifact.
- Storing both pre- and post-weaving artifacts when comparisons are needed.

Runtime receives an artifact already carrying AOP code, yet still executes advice, object allocations, and runtime checks if required by pointcuts.

### 7.3. Operational Complexity

The hardest issue is **provenance**:

- Which binary was woven, at what version and checksum?
- Does the pipeline package the **woven version** or accidentally ship the unwoven one?
- Does the weaver run once or accidentally re-run on previous output?
- Can identical output be reproduced from identical inputs/config?
- On rollback, are compatible artifacts and aspect versions both restored?

A build reporting weave success while deploy classpath still points to the old binary is an operational failure, not an advice bug.

**Fits well when:** binaries must be altered, concrete woven artifacts are desired for release, and build/deploy controls are tight.

## 8. Load-Time Weaving: Coverage, Cost, and Operations

A runtime can register a **class-file transformer** to process bytecode before the JVM **defines the class**.

~~~text
Original JAR on disk
        |
        v
Class loader prepares to define
        |
        v
Transformer receives class bytes
        |
        v
Woven class definition in JVM
        |
        v
Woven methods/points execute later
~~~

### 8.1. Coverage

Potential strength: can instrument classes **loaded after weaving config takes effect**, including binary-only libraries if permitted by the engine/agent/class loader.

Yet coverage must be checked path by path:

- Does the transformer run for that **class loader**?
- Were any classes defined **before the agent/transformer registered**?
- Do modules and access permissions allow helper code to work?
- Does a class loaded again through another loader receive the same aspect?
- Was the class excluded by package/loader filters or missed by pointcuts?

An engine supporting **retransform/redefine** cannot automatically alter every structural part of loaded classes; JVM/API limits must be verified.

### 8.2. Cost

Cost shifts from build time to **startup/class loading**:

- Registering and initializing the agent and transformer.
- Analyzing/transforming each selected class.
- Verifying, linking, and loading related helpers.
- Time and temporary memory for byte arrays and class metadata.
- Possible cold-start impact and latency when a module is first used.

**Note:** class loading happens prior to calls, rather than the transformer re-running on every invocation. Once a class is defined with woven code, normal method calls run that code without paying "bytecode transformation cost" per call.

### 8.3. Operational Complexity

- Agent/transformer configuration must be installed before needed class loads.
- Lower observability because bytes on disk **may differ from bytes used by the JVM**.
- Multiple class loaders and transformers can have ordering effects on results.
- Logging inside class loading itself can cause reentrancy if helpers trigger more class loads.
- Config updates may require restarts or valid retransformation mechanisms; live classes are not guaranteed to update immediately.

**Fits well when:** classes must be instrumented at runtime load without publishing separate woven JARs, and the team can observe and operate class loading/agents reliably.

## 9. Runtime Proxy/Interception: Coverage, Cost, and Operations

Proxies, decorators, and interceptor chains create an **outer wrapped call path**:

~~~text
Caller -> Proxy/interceptor -> Target
            |                    |
            +- before            |
            +- invoke ---------> |
            +- after <---------- +
~~~

### 9.1. Coverage

Coverage depends on **callers using the exact proxy reference** and **methods being exposed/intercepted by the proxy**.

Strengths:

- Easy to confine policies to well-defined boundaries/APIs.
- Can wrap implementations without modifying original classes.
- Can select differing interceptor chains per object or request by design.

Limits:

- **Bypass:** callers holding the raw target can invoke directly.
- **Self-invocation:** the target calling another method on itself usually does not re-enter the proxy.
- **Interface proxies:** only methods belonging to implemented interfaces get handler dispatch.
- **Static/private/final/constructor/field:** check the concrete proxy type or engine; do not assume all are supported.
- **Call-site context:** a proxy receives method calls without automatically knowing exact source locations of callers like a call-site weaver might.

### 9.2. Cost

Costs distribute across:

- Creating proxies/decorators and assembling interceptor chains.
- Dispatching each invocation through wrapper layers.
- Reflection or method-handle calls if used by the engine; boxing/array allocation in some APIs.
- Runtime pointcut checks if present.
- Cost of the advice body actually running.

A single-interceptor proxy does not have the same overhead as a deep chain with dynamic predicates and network logging. The JIT can optimize many paths; without measuring, there is no basis for exact performance gaps.

### 9.3. Operational Complexity

- **Object creation/wiring** must be controlled so callers receive proxies.
- Proxy lifecycle relative to target lifecycle must be understood.
- For critical policies, hunt down unintended raw-target references or self-calls.
- Ordering across multiple interceptors must be specified and tested.
- Config updates may require rebuilding chains/proxies or engine-supported dynamic refresh.
- Easy to debug at clear boundaries, yet coverage gaps can hide silently because target code runs normally, only **missing advice**.

**Fits well when:** concerns sit at clean public/service boundaries, object graphs are managed, and deep internal interception is not required.

## 10. Comparing Each Coverage Dimension Individually

### 10.1. Intercepting Method Execution Across All Callers

An execution weaver instrumenting the method body directly can capture calls to that body from varied callers, even callers unaware of the aspect, **provided** execution hits the woven body.

Proxies offer no matching guarantee if a caller holds the raw target. Thus, for "every path into the implementation must pass checks," evaluate the actual coverage achieved by execution weaving or enforce architectural constraints ensuring every caller uses proxies.

### 10.2. Intercepting Exact Call Sites

A call join point selects **the location issuing the call**, distinguishing a caller in module A from one in module B. For coverage, the relevant **caller code** must be instrumented. Weaving only the target body does not automatically reveal which call site invoked it.

Proxies know calls arrived via the proxy object without automatically holding callers' lexical source locations. If policy depends on caller/source location, check the engine's call join point support.

### 10.3. Internal Calls

~~~java
class Task {
    void outer() { inner(); }
    void inner() { /* work */ }
}
~~~

This snippet is illustrative only. If an external caller invokes `proxy.outer()`, the proxy can intercept `outer`; inside the target, however, **`inner()` does not automatically route back through the proxy**.

A weaver at **`inner` execution** can observe `inner` if the method is instrumented and the pointcut matches. Do not turn a proxy's self-invocation limit into a universal law of AOP.

### 10.4. Overrides and Subtypes

~~~java
BaseService service = new FastService();
service.execute();
~~~

This illustrates two classes that would need definitions. The compiler sees `BaseService`'s signature at the call site; runtime dispatches to the `FastService.execute` override. Therefore:

- Call pointcuts may inspect the caller-visible signature.
- Execution pointcuts may inspect `FastService`'s body.
- Dynamic target conditions may inspect the object's runtime type.
- Weaving only `Base` without `FastService`'s override may fail requirements.

Test both **non-overriding** subclasses, **overriding** subclasses, interface implementations, and compiler-generated methods like bridges when bytecode tooling is involved.

### 10.5. Static, Private, Final, and Constructors

One cannot rank "CTW always intercepts" or "LTW always intercepts." Capability depends on the AOP language and join point model.

- **Static:** no receiver instance in the instance-method sense.
- **Private:** not exposed via ordinary interface proxies; a bytecode weaver may support execution depending on the engine.
- **Final:** cannot be overridden by subclass proxies; a direct bytecode weaver faces different constraints.
- **Constructor:** some weavers offer constructor call/execution join points; interface proxies do not automatically intercept target initialization.
- **Field get/set:** can be join points in rich weaving models; method-only proxies do not directly observe field access.

### 10.6. Class Loaders and Library Code

Later weaving time **does not automatically mean broader coverage**. Load-time engines can see many runtime classes yet still be constrained by loaders, modules, and registration timing. A properly configured post-compile binary weaver may have clearer library coverage, yet misses runtime-generated code unless addressed separately.

Coverage must be proven via **instrumented classes/call sites** plus **runtime invocation tests**, not by phase labels.

## 11. Three-Phase Cost Model

For fair comparison, split cost into:

**A. Artifact/Configuration Creation Cost**

- Build/compile, parsing pointcuts, matching type hierarchies.
- Binary transformation and validation.
- Constructing proxies and interceptor chains.

**B. Startup / Class-Load Cost**

- Agent initialization and transformer work.
- Class loading/verification/linking and helper initialization.
- Proxy/graph creation if performed at startup.

**C. Per-Invocation Cost**

- Dynamic type/args/control-flow checks.
- Interceptor dispatch/delegation or woven advice call.
- Advice body (logging, trace export, security checks, metrics).
- Side effects and synchronization.

A useful total cost model:

~~~text
TotalCost ~= BuildCost
           + NumberOfStarts * StartupCost
           + NumberOfInvocations * AverageInvocationCost
           + OperationalCost
~~~

This is a **qualitative model**, not an exact formula putting every resource cost in the same unit. Build time, latency, CPU, memory, artifact size, and operational effort cannot be summed directly without a conversion basis.

### 11.1. Shifting Cost Does Not Mean Eliminating Cost

- CTW/PCW shifts transformation cost to build time, yet runtime advice still executes.
- LTW can raise startup/class-load time, yet **does not re-transform on every method call**.
- Proxies incur object creation costs during graph wiring and invocation routing costs afterward.
- Logging I/O often dwarfs dispatch costs; debating "proxies vs. bytecode by a few nanoseconds" may be irrelevant to the real bottleneck.

### 11.2. Cold-Start vs. Steady-State Costs Differ

A long-lived service running for days can accept extra startup time in exchange for required behavior. A short-lived/frequently-restarted serverless workload may be sensitive to load-time instrumentation or object-graph startup.

Conversely, a method called millions of times may warrant measuring steady-state dispatch overhead. Neither startup metrics nor steady-state metrics represent the other.

## 12. How to Benchmark Without Fooling Yourself

Never cite nanosecond tables or "slowdown percentages" without a shared, verified benchmark setup. When actually measuring:

1. Keep **identical target functionality**, inputs, and advice behavior across scenarios.
2. Establish an **advice-free baseline**, then measure each mechanism with equivalent policies.
3. Separate **build time**, **startup**, **class-load**, **steady-state throughput**, **p50/p95/p99 latency**, **allocations**, and **memory footprint**.
4. In Java, use a proper microbenchmark harness like **JMH** for small overhead measurements, including warmup, forks, dead-code elimination prevention, and JIT control.
5. Avoid timing a manual loop once inside `main` to judge relative engine speed.
6. Vary configurations across **few/many join points**, **few/many advice**, with/without dynamic predicates.
7. Separate empty/lightweight advice experiments from advice doing real I/O.
8. Inspect GC, allocations, logging queue/backpressure, and contention.
9. Measure on the **exact JDK, hardware, toolchain, and workload** of the target system.
10. Report variance, error bounds, and trade-offs instead of cherry-picking one fastest run.

**Never use the JDK proxy demo below to claim one technique is faster than another.** The demo verifies interception scope and call counts only; performance comparisons require dedicated benchmarks.

## 13. Operational Complexity: What Must Be Managed?

### 13.1. Build and Release

- CTW requires compiler integration, generated-code consistency, cache invalidation, and rebuilds when aspects change.
- PCW requires storing original/woven artifacts, verifying binary provenance, and preventing double weaving.
- LTW requires agents/transformers ready in time and class loader/module compatibility.
- Proxies require factories, wiring, and reference lifecycle control.

### 13.2. Incident Diagnosis

"Missing advice log" can stem from:

- Pointcut did not match.
- Join point never executed.
- Class was not woven.
- Unwoven binary was accidentally packaged.
- Class was defined before the transformer.
- Class loader was out of scope.
- Caller bypassed the proxy.
- Dynamic predicate evaluated to false.
- Outer around advice skipped calling `proceed`.
- Logs were dropped or the exporter failed.

Each mechanism yields **different diagnostic evidence**. With proxies, inspect references; with LTW, inspect loaders/agents; with binary weaving, inspect the running artifact.

### 13.3. Rollback and Incident Response

- Woven artifacts: roll back to a **verified artifact version**.
- LTW: may require updating agent/config and restarting, or supported retransformation.
- Proxies: can swap interceptor chains/wiring per lifecycle, though callers holding old proxies may not update immediately.
- Source generation: requires rebuilding/redeploying once rules are baked into binaries.

Systems demanding rapid rollback may favor the approach offering the clearest **versioning and runtime state verifiability** for that environment.

### 13.4. Observability and Monitoring

Collect signals such as:

- Count of matched join points and advice invocations.
- Target invocations vs. advice counts, especially with retries/short-circuits.
- Build/weave warnings or runtime transformer errors.
- Class loader/class-definition diagnostics when needed.
- Proxy routing anomalies or bypass detection in tests.
- Startup time, class-loading latency, allocations, and CPU overhead.
- Dropped log/trace counts if using async exporters.

**Advice invocation count does not automatically equal business operation count.** One request can hit multiple join points or multiple retries.

## 14. Runnable Java 17 Demo: Proving Runtime Proxy Coverage Limits

The standalone program below uses **JDK dynamic proxies**. Its goal is distinguishing:

- Direct calls to the target.
- Calls through the proxy.
- Internal calls from one target method to another on the same target.
- Separate calls to that method through the proxy.
- Interceptor count vs. actual method body execution counts.

It **does not implement bytecode weaving**. Therefore, do not use this example to infer overhead numbers or constructor/field join point capabilities of other engines.

Create **`CoverageBoundaryDemo.java`**:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.util.concurrent.atomic.AtomicInteger;

public class CoverageBoundaryDemo {
    interface Service {
        int process(int value);
        void internalStep();
    }

    static final class Core implements Service {
        int processCalls;
        int stepCalls;

        @Override
        public int process(int value) {
            processCalls++;
            System.out.println("core: process " + value);
            internalStep();
            return value * 2;
        }

        @Override
        public void internalStep() {
            stepCalls++;
            System.out.println("core: step");
        }
    }

    static Service proxy(Service target, AtomicInteger interceptions) {
        return (Service) Proxy.newProxyInstance(
                Service.class.getClassLoader(),
                new Class<?>[]{Service.class},
                (instance, method, args) -> {
                    interceptions.incrementAndGet();
                    System.out.println("proxy: before " + method.getName());
                    try {
                        return method.invoke(target, args);
                    } catch (InvocationTargetException error) {
                        throw error.getCause();
                    } finally {
                        System.out.println("proxy: exit " + method.getName());
                    }
                });
    }

    public static void main(String[] args) {
        Core core = new Core();
        AtomicInteger interceptions = new AtomicInteger();
        Service observed = proxy(core, interceptions);

        System.out.println("direct:");
        System.out.println("result=" + core.process(2));

        System.out.println("through proxy:");
        System.out.println("result=" + observed.process(3));

        System.out.println("separate proxy step:");
        observed.internalStep();

        System.out.println("interceptions=" + interceptions.get());
        System.out.println("core processes=" + core.processCalls);
        System.out.println("core steps=" + core.stepCalls);
    }
}
~~~

Compile and run on JDK 17+:

~~~bash
javac --release 17 CoverageBoundaryDemo.java
java CoverageBoundaryDemo
~~~

Exact stdout:

~~~text
direct:
core: process 2
core: step
result=4
through proxy:
proxy: before process
core: process 3
core: step
proxy: exit process
result=6
separate proxy step:
proxy: before internalStep
core: step
proxy: exit internalStep
interceptions=2
core processes=2
core steps=3
~~~

### 14.1. Coverage Analysis

- **`core.process(2)`** calls the target directly: the method body runs, yet the interceptor never sees the call.
- **`observed.process(3)`** traverses the proxy: the handler prints **before process**, then the target runs.
- Inside `Core.process`, calling **`internalStep()`** still runs as a normal Java method and increments **`stepCalls`**, yet does not re-enter the proxy to emit another interceptor event.
- **`observed.internalStep()`** is called separately via the proxy, producing **before internalStep** and **exit internalStep**.
- **`interceptions=2`** while **`core steps=3`**: counting method body runs differs from counting interceptions.

**Comparison takeaway:** a bytecode weaver directly instrumenting `internalStep` execution can observe these self-calls if the right class/method is woven; the proxy in this example does not. Do not conclude bytecode weaving always covers every method: it too depends on pointcuts, scope, and the join point model.

### 14.2. The Example Does Not Measure Performance

`System.out.println` is expensive and unstable I/O. `AtomicInteger` also has synchronization semantics. Therefore, never measure total runtime of this program and claim proxy overhead equals some fixed ratio.

### 14.3. Why Unwrap `InvocationTargetException`?

When `Method.invoke` calls the target and the target throws an exception, Java reflection wraps the error in **`InvocationTargetException`**. The handler calls **`getCause()`** to rethrow the original error. This is part of the **correctness cost** of interception: even tracing-only logic can accidentally alter exceptions if wrappers mishandle them.

## 15. Scenario 1: Mandatory Policy on Every Execution Path of a Method

Suppose a system has multiple callers; some hold direct references to the raw target. The requirement is "every execution of a critical method must be recorded."

**Proxy approach:** may be insufficient because some callers bypass. It can be solved by refactoring architecture so callers receive only proxies and cannot access targets directly, yet that invariant must be enforced via code review and integration tests.

**Execution weaving approach:** may fit better if the execution method itself is instrumented, including important subclass overrides and relevant class loaders. Still verify weave scope, dynamic pointcuts, refactor breakage, and whether advice can throw.

Trade-off: stronger coverage within woven methods can come with **greater toolchain, class loading, and operational complexity**. Do not pick deep weaving if a tightly controlled boundary proxy already satisfies requirements.

## 16. Scenario 2: Binary-Only Library Without Source Control

Input may be a library JAR.

- **Source-level weaving:** no source to transform in a standard pipeline.
- **Post-compile binary weaving:** applicable if the engine supports the class version, legal/technical bounds allow, and output remains valid.
- **Load-time weaving:** can instrument classes at runtime load, requiring agent, loader, module, and compatibility management.
- **Proxy:** can wrap public APIs if callers use proxies, yet misses internal methods/fields.

The decision question is not just "do we have binaries?", but **whether target join points lie on the API or deep inside the implementation**, and whether runtime/classloaders are controllable.

## 17. Scenario 3: Fast Startup and Frequent Deployments

A system frequently spinning instances up and down may be startup-sensitive:

- CTW/PCW pays most transformation cost at build/release time.
- LTW can add cost during class loading/definition, noticeable on cold starts.
- Proxies pay chain creation costs during object-graph wiring plus per-call dispatch.
- Advice I/O can still dominate across all strategies.

However, do not conclude "LTW always starts slower" without measuring: count of instrumented classes, agent implementation, lazy loading, JIT, class sharing, and tool details all play a part.

An informed decision needs at least **p95 cold-start, total boot time, peak CPU/memory**, alongside steady-state latency. If builds lengthen while deploys speed up, weigh CI/CD times against availability needs.

## 18. Scenario 4: Toggling or Changing Concerns Without Rebuilding

Runtime interceptor chains are often convenient for flexible config **if** the architecture supports reissuing proxies or swapping handlers validly. Yet not every existing proxy auto-updates on config changes.

LTW can pick up new config for **subsequently defined** classes, whereas already-defined classes may require restarts or supported retransformation/redefinition. CTW/PCW typically require a new artifact once aspects are embedded in binaries.

If fast policy changes are required, specify clearly:

- Must live classes/objects update?
- Are restarts acceptable?
- What rollout and rollback speeds are required?
- Must all instances enforce the same policy simultaneously?
- How do we verify the exact policy version applied to an invocation?

A "dynamic" solution lacking runtime version observability can be harder to control than deploying immutable artifacts.

## 19. Scenario 5: Multiple Class Loaders and Extensions/Plugins

In the JVM, class identity binds to **binary name** and **defining class loader**. Identically named classes can be defined separately across two loaders.

- Compile-time/post-compile needs to know **which artifact** contains the class runtime will actually use.
- LTW must have the transformer apply to the relevant **loaders**, with proper dependencies and visibility.
- Proxies must be generated for **interfaces/classes with identity compatible** with both callers and targets.
- Aspect helpers must be present in the right loading context to prevent unintended `LinkageError` or class-cast issues.

When modules/plugins generate and dynamically load code, verify the exact loading path rather than trusting class names in logs. "Class A was woven" does not automatically mean every class with that name across all loaders was woven.

## 20. Risk of Layering Multiple Mechanisms

An application might have both proxies at service boundaries and a bytecode weaver instrumenting execution:

~~~text
Caller
   +-> Proxy trace
           +-> Woven target execution
                   +-> Business core
~~~

The result can be **two events** for a single business invocation. If the proxy retries, woven execution can run multiple times while the proxy emits only one outer event around retries.

To avoid mismeasurement:

1. Assign an **owner** to each concern and measurement boundary.
2. Record **join point kind, signature, correlation ID** in tests.
3. Verify advice ordering across layers.
4. Distinguish target execution counts from interceptor invocation counts.
5. Never reuse the same metric label `"request completed"` on both call and execution boundaries when they can nest.
6. Ensure around side-effecting operations, retries are safe/idempotent.

Combining strategies is not inherently wrong, yet increases config, debugging, and semantic comprehension costs.

## 21. Operational Complexity Comparison Table by Task

| Operational Task | Compile-Time | Post-Compile | Load-Time | Proxy |
|---|---|---|---|---|
| Changing aspect | Rebuild | Reweave + redeploy | Update config/agent, inspect class lifecycle | Update chain/references, inspect object lifecycle |
| Inspecting output | Source/compiled artifact | Woven binary | Runtime bytes/classes, diagnostics | Object graph/handler order |
| Debugging non-match | Compiler/pointcut diagnostics | Binary match report | Loader/transform logs | Routing and dynamic match |
| Supporting new JVM version | Compiler/plugin compatibility | Bytecode parser/verification | Agent/transformer compatibility | Proxy API/handler compatibility |
| Rollback | Prior build | Prior woven artifact | Valid config/agent/restart | Prior wiring/handler version |
| Runtime-generated classes | Outside build, may be missed | Outside release, may be missed | Can instrument at define | Can wrap on object creation |
| Intercepting self-invocation | Depends on woven join points | Depends on woven execution | Depends on woven execution | Typically bypassed |
| Controlling direct paths | Woven body can still intercept | Woven body can still intercept | Woven body can still intercept | Must prevent bypasses |

The occurrences of "may/can/depends" in the table are deliberate qualifiers: **capabilities depend on the tool and configuration**, not timing alone.

## 22. Matrix-Based Coverage Testing Instead of One Happy Path

Create a test fixture:

~~~text
Interface Operation
       ^
       |
BaseOperation
       ^
       +-- InheritingOperation  (no override)
       +-- OverridingOperation (overrides)

Caller A via interface
Caller B via raw target
Target calls internal method
A class from another loader if architecture uses multiple
~~~

Questions tests must ask:

| Scenario | Mandatory Verification |
|---|---|
| Caller via proxy | Does advice run once at the boundary? |
| Caller direct to target | Does it bypass proxy; does policy allow it? |
| Target self-call | Execution advice runs if woven, or no proxy event? |
| Subclass override | Where is actual execution; was subclass woven? |
| Inherited method | Was the superclass body instrumented? |
| Two distinct callers | Did call pointcut include all required callers? |
| Static/private/final | How do the join point model and interception support them? |
| Target throws exception | Are advice ordering/exception contracts preserved? |
| Before/after advice throws | Does it accidentally block/mask business errors? |
| Retry/nested method | Are target and advice counts accurate? |
| Dynamic condition false | Does advice skip excluded cases? |
| Multiple class loaders | Are exact runtime definitions covered? |
| Aspect/config changes | Are old/new outputs applied consistently? |

"Must not run" tests catch overly broad pointcuts; "must run" tests catch missing paths. Checking logs on a single happy path does not prove coverage.

## 23. Repeatable Decision Process

### Step 1 — Write the Policy

For example, "every execution of the payment method across all implementations must pass policy" vs. "only count requests crossing the API boundary." These two requirements are not equivalent.

### Step 2 — Enumerate Join Points and Call Paths

Note call/execution, caller, receiver, overrides, self-calls, and constructors/fields/statics if relevant. Identify which classes require instrumentation and which callers might bypass.

### Step 3 — Weight Objectives

Separate **mandatory** from **desirable**:

- Coverage correctness.
- Startup latency.
- Steady-state overhead.
- Build time and release cadence.
- Operability/debuggability.
- Policy update/rollback speed.
- Source/binary access rights and security.

Do not mechanically add scores when a **mandatory** criterion fails. For instance, if security requires full path coverage while proxy references are unmanaged: "easy proxy operations" cannot compensate for a coverage hole.

### Step 4 — Pick Two Viable Candidates

Immediately rule out solutions lacking the join point model or call-path control. Benchmark only options meeting functional requirements.

### Step 5 — Build a Realistic PoC

Exercise one primary method, one self-call, one subclass override, one error path, and one bypass path. For LTW, test late-loaded classes; for PCW, verify the exact woven artifact; for proxies, verify callers receive proxies.

### Step 6 — Measure Costs Under Identical Workloads

Separate build/startup/per-invocation and advice I/O. Use identical JDK and environment; report throughput, p95/p99 latency, allocations, memory, and stability.

### Step 7 — Test Incidents and Rollback

Simulate "pointcut stops matching after refactor," "transformer fails at startup," or "proxy wiring bypassed," and measure time to diagnose and recover.

### Step 8 — Finalize with Evidence

Record a decision log containing requirements, rejected options, residual risks, test coverage, real benchmarks, and rollback plans. Never record performance numbers you did not measure.

## 24. Common Mistakes

**Mistake 1 — "Compile-time always has lower runtime cost."** Advice and dynamic predicates still execute whenever needed; only part of transformation cost moves to build time.

**Mistake 2 — "Load-time transformers run on every method call."** They typically run when classes are defined, while methods run many times afterward.

**Mistake 3 — "Proxies are always slower than bytecode by a fixed ratio."** Performance depends on implementation, JIT, interceptor count, advice body, and workload; benchmark it.

**Mistake 4 — "Compile-time weaving guarantees external library coverage."** Only sources/artifacts passed into the pipeline and supported by the engine can be woven.

**Mistake 5 — "With a proxy, self-invocation is also intercepted."** Internal calls on the target can bypass the proxy.

**Mistake 6 — "LTW covers every class after the agent registers."** Check loaders, includes/excludes, modules, pointcuts, prior definitions, and compatibility.

**Mistake 7 — "A before log means original code was transformed."** Runtime proxies/decorators can also produce logs while target binaries remain intact.

**Mistake 8 — "A woven binary on disk means the JVM is running it."** Classpath or loaders may pull another binary at runtime.

**Mistake 9 — "Advice count 2 means target processed two requests."** Call/execution, retries, nested methods, and multiple aspects can emit more advice events than business operations.

**Mistake 10 — "Cost is only per-invocation CPU."** Build time, cold-start, memory, artifact size, debugging, and incident recovery all carry operational cost.

**Mistake 11 — "Aspects can change at runtime and every class/instance updates instantly."** Depends on composition phase, lifecycle, and update support.

**Mistake 12 — "Broad pointcuts are safer."** They can hit helpers, trigger recursion, log sensitive data, or alter unintended behavior.

**Mistake 13 — "Final/private/static can never use AOP."** Overly broad conclusion; distinguish subclass proxies, interface proxies, and bytecode execution weaving.

**Mistake 14 — "A tool with richer join points is always easier to operate."** Greater coverage often brings higher debugging, startup, and compatibility complexity.

## 25. Self-Check Questions and Answers

**Question 1.** A class was woven at build time, yet the method has not run. Has an advice invocation occurred?

**Answer:** Not just from weaving completing. Advice runs when matching join points actually occur.

**Question 2.** If a security requirement must apply to every method execution while callers can invoke the target directly, do proxies meet it by default?

**Answer:** No. Every reference path must be controlled, or use another mechanism with verified coverage.

**Question 3.** Why can load-time weaving increase startup cost without necessarily re-transforming on every invocation?

**Answer:** Transformers do their work when classes are defined; instrumented code then executes as the JVM-defined class.

**Question 4.** Why does post-compile weaving require strict provenance management?

**Answer:** To ensure runtime loads the exact woven binary and artifacts can be reproduced/rolled back without confusing them with originals.

**Question 5.** If a bytecode weaver intercepts execution of `inner`, can an internal call from `outer` to `inner` be observed by advice?

**Answer:** Yes, if that class/method execution was genuinely woven and the pointcut matches—unlike self-calls bypassing proxies.

**Question 6.** Should we conclude proxies are slower if a demo prints more log lines?

**Answer:** No. Logging I/O distorts measurements; run controlled benchmarks with equivalent advice and warmup/JIT.

**Question 7.** A class with the same name is defined by loader A and loader B. Does weaving in A guarantee B is woven?

**Answer:** No. Runtime class identity and transformer scope must consider each defining loader.

**Question 8.** A pointcut has a target subtype condition. Can compile-time weaving automatically know every runtime object will satisfy it?

**Answer:** Not necessarily. The engine may need to inject runtime type checks at candidate join points.

**Question 9.** When both a proxy and execution advice on the target exist, can one request produce two traces?

**Answer:** Yes; distinguish join points and metric ownership to avoid double counting.

**Question 10.** Two options have identical functionality; one lowers runtime overhead while slowing builds. How do you choose?

**Answer:** Weigh build frequency, invocation volume, startup, SLOs, CI/CD cost, actual benchmarks, and rollback complexity. No single universal winner exists.

**Question 11.** Is seeing the tool report "weaving complete" enough to prove coverage?

**Answer:** No. Verify used artifacts/classes/routes and test both matching and non-matching join points at runtime.

**Question 12.** When do runtime proxies hold an operational advantage?

**Answer:** When boundaries are clear, references are controlled, deep internal interception is unneeded, and chains are easy to configure/observe within the app lifecycle.

## 26. Short Decision Flowchart

~~~text
          Which join points must the policy observe?
                            |
                 +----------+----------+
                 v                     v
       API boundary with           Must intercept internal
       controlled references?      execution / call sites?
                 |                     |
                 v                     v
          Proxy/decorator         Source/IR/bytecode weave
          is a candidate          is a candidate
                 |                     |
                 +----------+----------+
                            v
                 Do we have source/binary and
                 control the build?
                      +-----+------+
                      v            v
                     Yes          No/Hard
                      |            |
                      v            v
              Compile/post-     Consider load-time
              compile weave     if engine supports
                      |            |
                      +-----+------+
                            v
                 Test mandatory coverage
                 and non-matching cases
                            |
                            v
                 Measure build/startup/runtime
                 + operational/rollback cost
                            |
                            v
                  Choose per real requirements
~~~

**Conclusion:** no single AOP weaving time optimizes every axis simultaneously. Compile-time/post-compile helps package outcomes into artifacts before deployment; load-time enables instrumenting at class load while raising agent/classloader management difficulty; proxies fit clear boundaries yet depend on call paths. Choosing well requires a **verifiable coverage matrix**, **per-phase cost breakdown**, **debugging/rollback procedures**, and benchmarks on the real system.

## References

- [Java Virtual Machine Specification, Java SE 17 – The Class File Format](https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-4.html): class file structure and bytecode verification constraints.
- [Java Virtual Machine Specification, Java SE 17 – Loading, Linking, and Initializing](https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-5.html): class lifecycle, loading, and initialization.
- [Java SE 17 – Instrumentation API](https://docs.oracle.com/en/java/javase/17/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): transformers, retransform/redefine, and runtime limits.
- [Java SE 17 – InvocationHandler](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/InvocationHandler.html): JDK dynamic proxy used in the runnable Java example.
- [AspectJ Programming Guide](https://eclipse.dev/aspectj/doc/latest/progguide/progguide.html): join point models, pointcuts, advice, and weaving strategies in a concrete AOP language.
