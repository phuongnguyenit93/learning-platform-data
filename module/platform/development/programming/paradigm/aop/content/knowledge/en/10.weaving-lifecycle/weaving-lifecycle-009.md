# Choosing Weaving Timing Based on System Requirements

## 1. Problem Statement: When to Weave, and to Meet Which Requirements?

In **Aspect-Oriented Programming (AOP)**, **weaving** is the process of combining aspect behavior with a program at **join points** supported by the AOP model and selected by **pointcuts**. Composition can occur when building code, after compilation yet prior to deployment, when classes are loaded, or via an interception mechanism while the program is running. Each timing gives different control, scope, costs, and risks.

When designing a system needing AOP, the right question is not simply "is compile-time weaving better or is runtime weaving better?", but rather:

> **Which point kinds must be intercepted, at which timings can the tool in use perform weaving, who controls artifacts/loaders/runtime, what are the performance and operational requirements, and what evidence proves the system was actually woven properly?**

A mechanism suited to a monolithically built and deployed Java application may not suit a plugin application with multiple classloaders, dynamic initialization environments, native executables, or situations where dependency bytecode cannot be touched.

### What Will You Learn?

1. Distinguish **source/compile-time weaving**, **post-compile/binary weaving**, **load-time weaving**, **runtime instrumentation/retransformation**, and **proxy/decorator interception**.
2. Understand differences among **behavior composition time**, **advice trigger time**, and **runtime join point occurrence**.
3. Evaluate trade-offs: artifact control, policy mutability, classloaders/modules, startup, build complexity, runtime overhead, rollback, and security.
4. Select a strategy using a **requirements matrix**, rather than marketing claims or technique labels.
5. Understand limits: method call differs from method execution; proxies do not automatically cover self-invocation; not every JVM runtime transformer can arbitrarily edit loaded classes.
6. Design a QA process proving **weaving scope**, **matched pointcuts**, **runtime advice**, plus negative/bypass cases.
7. Run a Java 17 example comparing an **explicitly wired decorator** with a **runtime-created dynamic proxy** without confusing them with bytecode weaving.

This lesson focuses on **general AOP**, covering both foundational principles and advanced architectural considerations. There is no single weaving configuration syntax universal across all tools/languages.

## 2. Four Concepts to Distinguish Before Choosing Timing

### 2.1. A Join Point Is a Modeled Event or Point, Not Merely a Line of Code

Depending on the AOP model, a join point can be method execution, method call, constructor execution, field access, or other events. For example, one call site inside a loop can trigger multiple method executions.

Ask whether the tool supports the needed **join point kind** before asking when it weaves. If a technique only intercepts interface invocations, changing when proxies are constructed will not magically intercept direct field access.

### 2.2. Pointcut Is the Selection Rule, Weaving Is Composition

A pointcut may specify "every execution of methods annotated `@Observed`." Yet having markers and matching pointcuts is not enough: classes must lie within the tool's processable scope, aspects must be active, artifacts must carry hooks, and runtime execution must actually reach those points.

```text
Class/artifact within tool's weaveable scope?
   |
   +-- no ---> no hooks from that mechanism
   |
   +-- yes --> join-point kind supported?
                   |
                   +-- no ---> cannot select that point kind
                   |
                   +-- yes --> pointcut and conditions match?
                                   |
                                   +-- no ---> no corresponding advice
                                   |
                                   +-- yes --> runtime occurrence?
                                                   |
                                                   +-- no ---> advice does not run
                                                   |
                                                   +-- yes --> advice can fire
```

Do not infer advice ran just because a tool lists transformed classes; nor infer weaving failed just because tests never traversed the selected point.

### 2.3. "Runtime Weaving" Means Different Things

The phrase "runtime AOP" is often used loosely and can refer to:

- **Proxies/wrappers** created at runtime that receive calls through the proxy.
- **Load-time weaving** as classes are defined by a loader.
- **Instrumentation/retransformation** of already-loaded classes, if supported by runtime and tool.
- **Pre-inserted compiler hooks** toggled by runtime conditions.
- **Dynamic dispatch** or interceptor mechanisms inside frameworks.

These are not the same mechanism. They differ in **unit affected**, **interceptable points**, **hook removal capability**, **configuration authority**, and **cost**.

### 2.4. Distinguish "Installing a Hook" from "Invoking a Hook"

A method woven at build time **does not mean advice runs at build time**. Builds only combine code or produce artifacts carrying hooks; when the running program hits a join point, advice executes.

Conversely, a runtime proxy is created while the program runs, yet its handler still executes **only when a caller invokes through the proxy**. Creating the proxy does not execute business advice.

## 3. Landscape of Common Strategies

| Strategy | When Behavior Is Combined | Unit Processed | Considerations |
| --- | --- | --- | --- |
| **Source-time / compile-time weaving** | Inside compilation pipeline or source/IR transform. | Source, AST/IR, or output code. | Needs build/compiler integration; artifacts typically verified pre-run. |
| **Post-compile / binary weaving** | After compilation, before package/deploy or before run. | Already-compiled bytecode/binaries. | Can transform artifacts from elsewhere, yet must manage binaries and compatibility. |
| **Load-time weaving** | When runtime loaders bring classes/modules into use. | Class definition about to load. | Depends on loaders, agent order, runtime permissions, and transformer registration timing. |
| **Runtime retransformation/redefinition** | After class load, if API/runtime allows. | Selected classes already in process. | Restricted on change kinds, attach/agent rights, live state, and rollback. |
| **Runtime proxy/decorator** | When objects or wrappers are created/wired. | Object references and calls traversing wrappers. | Needs no target bytecode changes, yet join point set and call paths are usually narrow. |

**Important:** This is an architectural taxonomy, not a quality ranking. A program can combine multiple techniques. A system's "compile-time" step might generate wrappers instead of injecting hooks into every method body; check what is actually generated and join-point model limits.

## 4. Source/Compile-Time Weaving

### 4.1. General Mechanism

A tool analyzes source, AST, intermediate representation, or compiler structures, locates matching points, and emits code incorporating advice.

```text
Source + aspect/pointcut descriptions
          |
          v
Compiler / source transformer
          |
          v
Artifact incorporating interception logic
          |
          v
Deploy -> runtime executes hooks
```

For tightly controlled pipelines, weaving outputs can be treated as **part of the build product**. They can be verified in CI, artifact-signed, tested, and deployed as the exact evaluated binaries.

### 4.2. Typical Advantages

- **Opportunity to catch errors early:** tools can report certain matching, type/visibility, or transformation errors before deployment.
- **Reproducible artifacts:** identical source, dependencies, compiler, flags, and rules can emit versioned, tested, signed, and rolled-out outputs.
- **No need to wait for runtime classloading to insert hooks:** part of analysis/transformation finishes pre-startup.
- **Easier scope auditing:** transformed code or lists of join-point shadows/hooks can be inspected if supported by the tool.
- **Fits policies banning runtime agent attachment:** necessary logic can reside directly inside the artifact.

Never promise "compile-time weaving always has zero runtime overhead." When join points occur, advice still executes and does work. Some mechanisms add dynamic checks, allocations, or I/O; measure actual overhead.

### 4.3. Trade-Offs and Risks

- Requires control over the **build pipeline**; harder with closed binaries, missing source, or unmodifiable build steps.
- Build duration, caching, incremental builds, and reproducibility can be affected.
- Frequent aspect/pointcut edits may require **rebuilds + redeploys**.
- Source/generated code emitted by other compilers might sit outside the chosen transformer.
- Multiple compiler plugins can conflict over ordering or AST/IR structures.
- Native image/AOT and optimizers can impose separate requirements; do not assume all source-weaving tools are compatible.

### 4.4. When to Consider

Suitable when a system:

- Has centralized build/release pipelines and ships QA-verified artifacts.
- Wants tight control over code changes and forbids arbitrary production class transformation agents.
- Does not need toggling hook sets via dynamic runtime bytecode edits.
- Needs broad coverage across join point kinds **actually supported by the compile-time tool under review**.

**Counterexample:** an operations team only has production config rights and cannot rebuild artifacts. Despite compile-time weaving's strengths, it may not satisfy real deployment constraints.

## 5. Binary/Post-Compile Weaving Before Deployment

### 5.1. Position in the Pipeline

```text
Source --compile--> original bytecode
                        |
                        v
                  binary weaver
                        |
                        v
                  woven bytecode
                        |
                        v
                  package/deploy
```

At this stage the system has binaries not yet running. A tool modifies class files, assemblies, or artifacts under supported conditions.

### 5.2. When This Model Helps

- Separating ownership between business code compilation and instrumentation.
- Multiple source languages emitting a shared intermediate/bytecode format understood by the weaver.
- Inspecting and verifying the **final artifact** prior to runtime.
- Producing woven and unwoven artifact variants for rollouts or performance experiments.

### 5.3. Crucial Conditions

- Rights to **modify and distribute** involved artifacts; check licensing, binary signatures, and software supply-chain policies.
- Clear distinction between **unwoven / woven** artifacts to prevent double weaving causing duplicate hooks or broken binaries.
- If a library is signed, transformation can invalidate old signatures; packaging/signing flows must account for it.
- Source line mappings and stack traces post-weaving may shift; test debugging/diagnostics.
- Output uses compatible compiler/weaver/runtime versions, not just "valid classfiles on one machine."

### 5.4. Post-Compile Is Not Load-Time

Both models can transform bytecode, yet **timing and class state differ**: post-compile transforms files before execution; load-time intervenes just as a loader prepares to define classes. That impacts testing, reversibility, ownership, and coverage for dynamically generated/loaded classes.

## 6. Load-Time Weaving: Combining When Classes Load

### 6.1. General Mechanism

A class transformer, classloader, or similar hook processes classes before they are defined at runtime.

```text
Runtime needs to load a class
         |
         v
Classloader / transformer pipeline
         |
         +-- class outside include --> leave unmodified
         |
         +-- eligible class ---------> evaluate pointcuts / weave
                                       |
                                       v
                              Runtime defines class
                                       |
                                       v
                              Future invocations
```

Classes loaded before the tool is installed may **miss that load-time hook**, unless a separate mechanism handles loaded classes. Therefore, **agent attach/transformer registration timing** and multi-loader runtime layouts matter greatly.

### 6.2. Benefits

- Can avoid shipping pre-transformed binaries if runtime accepts load-time transformation.
- Can scope using runtime classloader/module/metadata unavailable to the build pipeline.
- Can suit applications with **dynamically loaded modules/plugins** if the weaver is configured and permitted to observe the right loaders.
- Somewhat easier scope adjustments for **not-yet-loaded** classes, as supported by the tool.

### 6.3. Trade-Offs

- **Startup/classloading overhead:** transformers can consume CPU, allocations, I/O, or add class-load latency.
- **Diagnosability:** must separate "class loader attempted," "class actually transformed," and "pointcut placed hook."
- **Classloader isolation:** out-of-scope loaders can bypass instrumentation.
- **Agent/transformer ordering:** multiple tools may touch the same bytecode.
- **Runtime permissions:** environments may forbid attach/transformers or module access.
- **Rollback:** config changes may not strip hooks from already-loaded classes.

### 6.4. Do Not Assume "Load-Time Equals Dynamic Hot-Swap"

A class is typically defined once per classloader; "load-time weaving" does not automatically mean modifying any running method at any moment. Separate **unloaded classes picking up new policies** from **already-loaded classes retaining prior runtime definitions**.

### 6.5. When Suitable

Consider when:

- Pre-weaving artifacts is undesirable or impossible.
- You have authority to initialize/configure loaders or JVM agents **before target classes load**.
- Instrumentation is needed for dynamically loaded code under known rules.
- Startup overhead is acceptable and tests cover the real loader/module layout.

## 7. Runtime Instrumentation and Class Retransformation

### 7.1. Why Is This a Distinct Layer from Load-Time?

Some tools attach to a running process and ask the runtime to transform or redefine **selected loaded classes**. On the JVM, instrumentation APIs expose **retransform/redefine**; actual capabilities must be declared by the runtime and agent.

Never assume you can freely add/remove arbitrary fields, change class hierarchies, alter signatures, or patch any bytecode on running classes. Limits exist on **change kinds**, class modifiability, access permissions, and class state.

### 7.2. When Needed

- Diagnosing a running system where redeployment is costly, if policies allow attaching/instrumenting.
- Temporarily enabling profiling/tracing to hunt bottlenecks.
- Adjusting measurement scope at runtime without rebuilding all artifacts, within engine support.

### 7.3. Operational Risks

- Requires **agent attach permissions** and security approvals.
- May incur brief pauses or safepoint synchronization during retransformation; cost depends on runtime.
- Two agents instrumenting one class can conflict.
- A bad transformation can impact live traffic-serving processes.
- "Disabling the agent" does not guarantee modified bytecode reverts cleanly unless the tool provides reliable undo/retransformation.
- Mutating live classes complicates diagnostics and hook version tracking.

Therefore runtime modification needs **canaries, rollback, observability, audit trails, and testing on the exact runtime version**.

### 7.4. "Toggling Logging" Does Not Always Require Retransformation

If hooks are already installed, toggling log emission via runtime config can suffice without touching classes. Still, installed hooks may retain minimal overhead and pointcut/runtime guard checks; measure it.

Distinguish:

- **Installing or removing interception points** (structural change).
- **Enabling/disabling installed advice behavior** (behavior/config change).
- **Filtering recorded/displayed events** (observability pipeline).

These three have different correctness and performance impacts.

## 8. Runtime Proxy/Decorator: Bytecode Weaving Is Not Always Necessary

### 8.1. Dynamic Proxy

An interface proxy can receive calls from callers, execute handlers, and then invoke the target. Proxy creation can occur at runtime while the target class **remains untransformed**.

```text
Caller --> Proxy --> Handler/advice --> Target
Caller -------------------------------> Target   (bypass)
```

Advantages:
- Can be wired/disabled at object-creation boundaries.
- Does not require modifying target source/bytecode.
- Easy to test individual wrappers and contract-based dependency injection.

Limits:
- Callers may hold the original target and bypass the proxy.
- Self-invocation on `this` may not traverse the proxy.
- Interface-based JDK dynamic proxies do not automatically intercept constructors/field accesses.
- Object identity, types, and reflection on proxies may differ from targets.

### 8.2. Explicit Decorator

A decorator written in plain Java is a wrapper implementing the same interface and calling the target. It can be **written at dev time yet wired at build startup or runtime**; do not call it "compile-time bytecode weaving" just because the decorator class was compiled.

Decorators shine when explicit flow visibility is desired without complex join-point models. Proxies fit when many interface methods need uniform handling. Both illustrate **interception mechanism** choices without substituting for real weaving discussions.

### 8.3. When Do Proxies Meet Requirements?

If the system only needs to intercept **public calls across a controlled interface boundary**, proxies/decorators may be the simplest option.

If interception is needed for **field accesses, constructors, private methods**, or internal calls bypassing boundaries, choose a tool with the right join-point model and mechanism; an include pattern cannot turn a proxy into an all-seeing engine.

## 9. Requirements Matrix for Choosing Timing

The table below is a **qualitative decision framework**, not benchmark numbers or product guarantees.

| Requirement | Direction Worth Considering | What Must Be Verified |
| --- | --- | --- |
| Artifacts must be signed, reviewed, and reproducible pre-deploy. | Controlled compile-time or post-compile weaving. | Final artifact was woven and signed in the right order. |
| Runtime agents/attach forbidden. | Build/binary weaving or packaged wrappers. | Runtime requires no transformation privileges. |
| Binary-only without build pipeline control. | Load-time/runtime instrumentation if allowed; or boundary proxies. | Licensing, agent privileges, classloaders, compatibility. |
| Plugins/classloaders loaded post-startup. | Loader-scoped load-time weaving; plugin boundary wrappers. | Transformer sees right loaders and classes. |
| Need instrumentation changes inside live process. | Runtime config on existing hooks; retransformation when needed/available. | Modifiable class limits, rollback, overhead. |
| Startup latency highly sensitive. | Pre-runtime weaving or measured lightweight proxies. | How costs shift between startup and build/run. |
| Must intercept private/constructor/field. | Engine with broad join-point model plus suitable compile/load-time weaving. | Syntax, visibility, class constraints. |
| Only need logging at service interface boundaries. | Decorators/dynamic proxies or narrowly scoped weaving. | Do all callers actually traverse wrappers? |
| Security policy must never be bypassed. | Enforce at trusted boundary/domain invariant; weaving only assists. | No access paths bypass the invariant. |
| Want predictable, benchmarkable overhead. | Any model can fit if thoroughly measured. | Runtime occurrences, dynamic guards, logging cost. |
| Need production canary/rollback. | Artifact-based rollouts or instrumentation with verified undo. | Do not confuse "config off" with unweaving classes. |
| Native/AOT/closed deployments. | Mechanism supported by AOT toolchain; usually early build integration. | Reflection/proxy/agent availability and closed-world constraints. |

Choosing timing is a **multi-criteria problem**. "Performance-sensitive" does not automatically imply compile-time weaving; if advice writes network logs on a hot path, any weaving timing can be expensive.

## 10. Eight-Step Decision Process

### Step 1 — State the Concern and Behavioral Contract

Are you timing, auditing, retrying, managing transactions, or enforcing permissions? Is advice observation-only or can it alter results/exceptions? Must bypasses be impossible?

If behavior impacts data safety or authorization, protect it at an appropriate **domain/trusted boundary** first; weaving can support it, yet is not sole proof every path is guarded.

### Step 2 — Choose the Required Join-Point Model

Specify clearly:
- Method call or execution?
- Constructor, field get/set, or specialized events?
- Need caller, runtime receiver, arguments, or annotations?
- Must it span async **task completion**, not merely method return?

If you only have proxies while requiring private field writes, the plan is infeasible; change the tool or architectural boundary.

### Step 3 — Identify Code/Artifact Ownership

Does the system have:
- Source code and build authority?
- Third-party binaries without source?
- Externally loaded modules post-deploy?
- Signed artifacts or supply-chain attestation requirements?
- Policies forbidding altering dependency binaries?

A weaving tool might technically succeed while being prohibited by distribution policies or access rules.

### Step 4 — Identify When Changes Are Permitted

If policies lock per release -> pre-runtime weaving aids QA. If enabling instrumentation in a running process is needed -> evaluate runtime config/retransformation. If classes load dynamically and agents exist from startup -> load-time may fit. If changing only a wrapper at module boundaries -> proxies/decorators may suffice.

### Step 5 — Quantify Startup, Throughput, and Footprint

Measure distinct costs:
- Extra **build time** from weaving.
- Extra **startup/classload time** from transformers.
- **Memory/metadata footprint** of hooks, proxies, caches.
- **Steady-state overhead** when join points fire.
- **Advice cost**: log I/O, serialization, metric cardinality, locks.
- **Config change/rollout cost**.

Never collapse everything into one "AOP overhead" figure.

### Step 6 — Select Include/Exclude Policies

Prefer explicit allowlists, specify eligible classes/modules/packages/loaders, and exclude instrumentation code to avoid recursion. Distinguish **weaving eligibility** from **pointcut exclusion**: excluding a whole class from weaving can strip hooks from multiple aspects; excluding one pointcut has narrower impact.

Document precedence if a class matches both include and exclude. Never assume deny always wins across tools; verify the contract.

### Step 7 — Build Tests Matching Actual Runtime

Do not test only pointcut expressions. Test:
- Did build/artifact outputs actually weave?
- Which classloaders did the transformer see?
- Which join points did pointcuts match?
- Do positive/negative runtime occurrences trigger advice properly?
- Proxy bypass, self-calls, async completion?
- Error paths/advice order/context/thread safety?
- Performance under realistic load?

### Step 8 — Have Operations and Rollback Plans

For build weaving: roll back artifact/version. For load-time: revert config and restart/rollout if loaded classes cannot unweave. For runtime retransformation: verify real undo and agent-failure behavior. For proxies: adjust wiring/references per policy, ensuring callers do not hold raw targets unintentionally.

## 11. Three Detailed Strategy Selection Scenarios

### Scenario A — Strict-Release Transaction Processing Application

**Requirements:**
- Application code owned by the team.
- Every artifact needs CI/test/scan/signing prior to production.
- Dynamic agent attachment is forbidden.
- Need to log method executions at stable layers.

**Decision direction:** consider compile-time or post-compile weaving if the engine supports the join points, or fixed boundary interceptors/decorators when sufficient. Key point: **the final artifact carries the exact hooks and passes QA before signing/distribution**.

**Do not infer:** build weaving automatically covers every security policy; still test bypasses, errors, and transaction semantics.

### Scenario B — Dynamic Plugin Platform

**Requirements:**
- Plugins load after startup with dedicated classloaders.
- Cannot rebuild all plugins whenever the host upgrades.
- Need to measure latency on permitted plugin classes.

**Decision direction:** load-time weaving can fit if transformers register before plugin loading and have visibility into plugin loaders. A decorator around the **plugin API boundary** may also be superior if measuring host-to-plugin calls suffices.

**Risks to check:** class patterns look right yet plugins use loaders unseen by the transformer; version mismatches; unloading plugins while agent metadata caches hold classloaders; internal plugin calls bypassing the API boundary.

### Scenario C — Short-Lived Production Incident Investigation

**Requirements:**
- System is running; immediate redeployment is difficult.
- Need temporary extra traces on select classes for a bounded window.
- Policy permits authorized diagnostic tooling.

**Decision direction:** flip runtime config on pre-installed hooks if available. If no hooks exist, runtime instrumentation/retransformation can be an option **only when** supported by runtime/agent with canary + rollback.

**Risks:** mutating sensitive classes while serving traffic; overhead worsening the incident; logs leaking data; lacking clean unweaving. Enforce TTLs on diagnostic configs, sampling, and access controls.

## 12. Runnable Java 17: Boundaries of Explicit Decorators vs. Runtime Dynamic Proxies

Standard Java lacks a general "weave every join point" API. To contrast **explicitly wiring a wrapper** with **creating a proxy at runtime**, we use an interface, target, decorator, and JDK dynamic proxy.

**Important:** The program below **does not implement compile-time weaving, post-compile binary weaving, load-time transformers, or retransformation**. It illustrates only two interception models based on **object references**. Never conclude from this demo that any bytecode was woven.

Create **`WeavingTimingDecisionDemo.java`**:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;

public class WeavingTimingDecisionDemo {
    interface Work {
        String run(String value);
    }

    static final class RealWork implements Work {
        @Override
        public String run(String value) {
            System.out.println("TARGET " + value);
            if ("FAIL".equals(value)) {
                throw new IllegalStateException("operation failed");
            }
            return "OK:" + value;
        }
    }

    static Work decorate(Work target) {
        return new Work() {
            @Override
            public String run(String value) {
                System.out.println("DECORATOR before");
                try {
                    String result = target.run(value);
                    System.out.println("DECORATOR returning");
                    return result;
                } catch (RuntimeException ex) {
                    System.out.println("DECORATOR throwing "
                            + ex.getClass().getSimpleName());
                    throw ex;
                }
            }
        };
    }

    static Work proxy(Work target) {
        return (Work) Proxy.newProxyInstance(
                Work.class.getClassLoader(),
                new Class<?>[] { Work.class },
                (proxyInstance, method, args) -> {
                    System.out.println("PROXY before");
                    try {
                        Object result = method.invoke(target, args);
                        System.out.println("PROXY returning");
                        return result;
                    } catch (InvocationTargetException wrapped) {
                        Throwable original = wrapped.getCause();
                        System.out.println("PROXY throwing "
                                + original.getClass().getSimpleName());
                        throw original;
                    }
                }
        );
    }

    public static void main(String[] args) {
        Work target = new RealWork();

        System.out.println("RESULT " + target.run("A"));

        Work decorator = decorate(target);
        System.out.println("RESULT " + decorator.run("B"));

        Work runtimeProxy = proxy(target);
        System.out.println("RESULT " + runtimeProxy.run("C"));

        try {
            runtimeProxy.run("FAIL");
        } catch (IllegalStateException ex) {
            System.out.println("CALLER caught " + ex.getMessage());
        }

        System.out.println("RESULT " + target.run("DIRECT"));
    }
}
```

Compile and run:

```bash
javac WeavingTimingDecisionDemo.java
java WeavingTimingDecisionDemo
```

Stdout in exact order:

```text
TARGET A
RESULT OK:A
DECORATOR before
TARGET B
DECORATOR returning
RESULT OK:B
PROXY before
TARGET C
PROXY returning
RESULT OK:C
PROXY before
TARGET FAIL
PROXY throwing IllegalStateException
CALLER caught operation failed
TARGET DIRECT
RESULT OK:DIRECT
```

### 12.1. Direct Target — No Interception

`target.run("A")` and `target.run("DIRECT")` go straight to `RealWork`, producing only TARGET/RESULT lines. Wrapping the target with a decorator or proxy elsewhere does not alter the call path of the raw reference.

This matters when considering proxies: **the ability to build a wrapper differs from the ability to force every caller to use it**.

### 12.2. Decorator — Controlled Wiring

`decorate(target)` creates another object implementing `Work`. Decorator code is written explicitly, while wiring it into the application happens at runtime. Calling `decorator.run("B")` prints before, target, returning, then result.

Do not call this "the compiler wove the body of `RealWork`." It is developer-written composition/wrapping.

### 12.3. Dynamic Proxy — Handler Attached at Runtime

`Proxy.newProxyInstance` produces a proxy object implementing `Work`; the handler receives invocations through the proxy. The handler uses reflection to invoke the target, logs before/after, and unwraps `InvocationTargetException` when the target throws.

On `runtimeProxy.run("FAIL")`, target prints `TARGET FAIL` and throws `IllegalStateException`; the handler prints `PROXY throwing IllegalStateException` and forwards the cause so the caller catches `operation failed`.

**Note:** This code illustrates a single caller-invoked method. For interfaces with `Object`-inherited methods, overloads, or default methods, a real handler must dispatch those invocations properly per contract; do not rely on a simple demo to claim proxies handle every case.

### 12.4. Conclusions from the Demo — And Limits of Those Conclusions

You can prove:
- Decorators/proxies can establish a call-controlling boundary.
- Advice in wrappers runs **when callers use the wrapper**.
- Direct calls to the target bypass the wrapper.
- Results/exceptions can be preserved by forwarding to the target properly.

You **cannot** prove:
- A class was compile-time/load-time woven.
- Constructors, fields, or private methods have hooks.
- Any specific AOP tool supports retransforming loaded classes.
- Creating a proxy modifies target bytecode.
- Every caller of the target is covered.

To verify those, use an appropriate weaving tool and inspection/runtime tests on the chosen artifact itself.

## 13. Choose by Join Point Kind Rather Than Timing Label Alone

### 13.1. Method Execution vs. Method Call

A tool may distinguish join points where a **method body starts executing** from join points at **the site calling the method**. One method can be called from many sites; one call site in a loop can fire many times.

If measuring every execution of a method, a hook on the implementation may fit better than hooks at select call sites. If tracking specific callers, method-call join points may be necessary. Check which tool supports which point kinds at each weaving time; never assume every technique shares the same point set.

### 13.2. Field Access and Constructors

JDK interface proxies do not automatically intercept field reads/writes or object construction before a proxy exists. Some source/bytecode weaving tools support those points, subject to visibility, class verification, and join-point model definitions.

This illustrates **point kind outranking the "compile/load/runtime" label**. Picking the wrong tool at the right timing still fails requirements.

### 13.3. Self-Invocation and Recursion

If the target calls another method on `this`, that path typically **does not re-enter a JDK proxy**. With an engine weaving directly into bodies, outcomes can differ. If all executions including internal/recursive calls must be measured, verify via real tests rather than inferring from the word "AOP."

### 13.4. Async Completion

Around advice wrapping a method returning `CompletionStage` normally ends when the method **returns the handle**, not automatically when the task finishes. To measure end-to-end latency, hook the completion API or another join point supported by the tool. When hooks are installed on classes **does not solve asynchronous lifecycles by itself**.

## 14. Technological Constraints and Compatibility

### 14.1. Bytecode Version and Verifier

A transformer must emit output compatible with the class file format and runtime verifier. After upgrading compilers/JDKs, an engine not yet supporting newer bytecode can fail during loading or generate broken instrumentation. Pin and test the actual compiler, JDK, weaver, and dependency matrix.

### 14.2. Debug Symbols and Stack Traces

Source-time/post-compile/load-time weaving can change instruction counts, frames, synthetic methods, or call stacks. Tools may preserve mappings well, yet never promise identical line numbers/stack traces pre- and post-weaving in all cases. Test logging, exceptions, and profiling.

### 14.3. Reflection, Modules, and Security Boundaries

Some agents/proxies use reflection or need module access. Runtime access may be restricted. Including a class in weaving config is insufficient to bypass module system rules or security policies. Avoid over-broadening runtime permissions merely to "get weaving working."

### 14.4. Native Image or AOT

In closed-world/AOT environments, runtime bytecode generation, reflection, or attach may not exist as on a dynamic JVM. If AOT/native is required, evaluate the toolchain early; a build-time choice may fit, yet still depends on framework, compiler, reflection configs, and supported weaving mechanisms.

### 14.5. Dynamic Code Generation

When an application generates classes at runtime, those classes do not exist in build artifacts. Build-time weaving will not automatically process uncreated code unless the architecture explicitly instruments outputs before or during generation. Load-time transformers may observe generated classes in certain models, given the right loader/hook; there is no universal guarantee.

## 15. Scope Control, Multiple Agents, and Duplicate Hook Risks

### 15.1. Include/Exclude at the Right Layer

A policy may comprise:
- **Eligible classes/artifacts**: which classes may be transformed.
- **Join-point kind**: which event kinds the engine supports.
- **Pointcut matcher**: which methods/annotations/arguments match.
- **Runtime condition**: which occurrences satisfy dynamic predicates.

Excluding an entire class from weaving can disable multiple aspects on that class, whereas a `NOT internal` condition on one pointcut disables only one advice. Check side effects on tracing, metrics, audits, and other technical logic.

### 15.2. Two Weavers Touching the Same Class

If a pipeline runs multiple compiler transforms, binary weavers, or runtime agents, they can act on one another's outputs. Transformation order, idempotency, and compatibility are critical.

Situations requiring checks:
- Build-woven artifact also instrumented on the same method by a runtime agent.
- An agent retransforms a class repeatedly and injects duplicate hooks.
- One transformer assumes original bytecode structure after a prior transformer changed it.
- A broad pointcut catches instrumentation code itself, causing an `advice -> logger -> advice` loop.

Enforce rules preventing unintended transformation of logging/metrics/advice runtime code, while testing that unrelated policies are not accidentally excluded.

### 15.3. Do Not Treat Every Duplicate Log as "Double Weaving"

Two distinct aspects can legitimately select the same join point. One logical operation can also traverse both method call and execution join points, or retry multiple times. Distinguish **unintended duplicate hooks** from **intentional multi-event/advice** using correlation IDs, attempt IDs, and interception-point info.

## 16. Evaluating Performance with the Right Metrics

One approach may increase **build time** while lowering **startup transform time**. Another may not slow builds yet increase **classloading latency**. Proxies can add per-invocation dispatch/reflection costs. These numbers measure different things and cannot simply be summed as "slower."

### 16.1. Metrics Worth Collecting

| Timing | Valuable Metrics |
| --- | --- |
| Compile/build weaving | Compile/transform duration, artifact size, processed class count, cache misses. |
| Post-compile binary weaving | Modified bytecode artifact count, patch duration, signing/verify time, class verification error count. |
| Load-time weaving | Startup time, time spent transforming, loaded/transformed class counts, loader error count. |
| Runtime retransformation | Retransform time, affected class count, pause/disruption level, errors, rollback duration. |
| Runtime proxy/decorator | Per-invocation dispatch cost, allocations, inlining/optimization behavior, call-path coverage. |
| All strategies | Advice invocation rate, CPU/memory, tail latency, telemetry I/O, GC, throughput. |

An eligible class whose methods are rarely called adds minimal runtime overhead; a hot-path method called millions of times can be costly even with only one woven class. Measure by **runtime occurrences** and realistic payloads.

### 16.2. Benchmarks Must Separate Mechanism Overhead from Advice Overhead

Measurements can compare:
1. Uninstrumented baseline.
2. Hook installed with empty/no-I/O advice.
3. Real advice using a controlled dummy sink.
4. Production logging/tracing with sampling, queues, and backends.

Comparing AOP with network logging against unlogged code proves nothing about **weaving timing**. Measure p50/p95/p99 across representative workloads, including startup/redeploy when required.

### 16.3. Stability Requirements Also Include Failure Modes

A buggy transformer at load time can prevent class definition and crash startup. A failing proxy handler can fail invocations. An aspect throwing inside cleanup can mask target errors. Therefore, evaluate performance alongside **resilience/correctness**, not microbenchmarks alone.

## 17. CI/CD, Artifact Provenance, and Rollback

### 17.1. Pre-Runtime Weaving

Recommended pipeline:

```text
Compile
  -> Weave / transform
  -> Inspect / verify output
  -> Unit + integration tests
  -> Performance / compatibility checks
  -> Package + sign
  -> Deploy canary
  -> Promote / rollback artifact
```

Ensure **the signed artifact is the artifact that runs**; never sign binaries first and weave afterward, breaking signature alignment with actual bytes. If the system uses SBOMs and provenance, document transformation steps inside the build pipeline.

### 17.2. Load-Time Weaving

Pipelines still must test with the **exact flags/agent order, classloader graph, and module permissions** used in production. Unit tests running without the transformer enabled are insufficient.

Rollouts may require restarts for already-loaded classes to receive new woven versions. Do not assert restarts are universally needed across all engines; verify your tool's unweaving/retransformation support.

### 17.3. Runtime Instrumentation

Ensure:
- Identity and authorization of users/processes allowed to attach.
- List of classes/pointcuts in scope.
- Canaries and abort thresholds if CPU/latency/error rates spike.
- Safeguards against recording sensitive data.
- TTL for diagnostic configs.
- Verified real rollback/untransform mechanisms.
- Audit logs of instrumentation changes.

A "toggle OFF" may merely stop advice from logging while transformed bytecode remains active. Rollout reports must accurately state what changed.

## 18. Tests Proving the Chosen Timing Meets Requirements

### 18.1. Unit Tests for Policy Selectors

Given representative classes/modules:

| Class/Type | Expectation |
| --- | --- |
| `app.orders.OrderService` | Included if on the allowlist. |
| `app.internal.Metrics` | May be excluded from pointcuts/logging to avoid recursion. |
| `vendor.adapter.Client` | Included or excluded per dependency instrumentation policy. |
| `app.generated.Mapper` | Follows explicit generated-code strategy. |
| Nested/bridge/synthetic classes | Tested by actual binary names/metadata, not source guesses. |

If the engine supports classloader/module includes/excludes, add tests at those exact boundaries.

### 18.2. Build-Time Evidence

For compile/post-compile weaving, inspect real binaries:
- Are hooks or transformations present in the final artifact?
- Are method names/descriptors still valid?
- Does bytecode verify on the target runtime?
- Do pointcuts match cleanly without duplicate advice?
- Is debug/exception behavior correct?

Do not trust green builds alone: weaving can be skipped due to config, incremental caches, or deploying the wrong artifact.

### 18.3. Load-Time Evidence

For load-time:
- Was the transformer registered **before** target classes loaded?
- Which classes were **inspected** vs. **actually transformed**?
- Which classloaders and modules handled them?
- Were there module access/verification errors?
- Were identically named classes across loaders handled accurately?

### 18.4. Runtime Evidence

Regardless of mechanism:
- **Positive:** eligible join point, matching pointcut, runtime occurrence -> right advice runs.
- **Negative scope:** ineligible classes are not accidentally altered.
- **Negative pointcut:** non-matching methods receive no advice.
- **Bypass:** direct target calls in proxy models are explicitly accounted for.
- **Nested/self-calls:** observed directly rather than assumed.
- **Error paths:** exception types/causes preserved per contract.
- **Async:** handle return vs. task completion classified properly.
- **Concurrency:** no context leaks or cross-invocation state corruption.
- **Performance:** cost fits budgets under real workloads.

### 18.5. Upgrade and Rollback Tests

When updating compiler/runtime/weaver:
1. Rebuild with the new version.
2. Compare transformed artifacts and class counts.
3. Run integration tests for both targets and advice.
4. Compare performance and startup.
5. Deploy canary and monitor errors/latency.
6. Drill the exact rollback procedure on failure.

A strategy "attachable at runtime" yet **lacking safe rollback** can be less production-suitable than an artifact-based release even if updates take longer.

## 19. Common Mistakes When Selecting Weaving Timing

**"Compile-time weaving means advice runs at compile time."** False. Advice normally runs at runtime when reaching join points; compile-time is when logic is installed.

**"Load-time weaving can modify any class at any time."** False. Already-loaded classes require separate mechanisms with their own limits.

**"With a Java agent, any class structural change can be retransformed."** False. Check runtime capabilities, class modifiability, and allowed change kinds.

**"Runtime proxy means target bytecode was woven."** False. Proxies can be separate objects; original targets stay unmodified.

**"Choosing compile-time always gives optimal runtime performance."** No guarantee. Advice still incurs costs and tools carry distinct trade-offs.

**"Choosing load-time means no artifact testing is needed."** False. Original binaries, transformers, configs, classloaders, and runtimes combine to produce final behavior.

**"Pointcut matches, so every caller runs advice."** False if callers bypass proxies, join points never occur, or classes were not woven.

**"Hot-reloading config means unweaving installed code."** Cannot be assumed. Verified undo/retransformation mechanisms are required.

**"Pre-runtime weaving always covers generated code."** Not if that code is generated after weaving or outside the build graph.

**"All apps share the same requirements because they all use Java 17."** False. Classloaders, modules, packaging, lifecycles, JIT, native images, and operational policies differ.

**"One small benchmark suffices to pick a strategy."** No. Account for build/startup/run overhead, failure modes, policy changes, rollbacks, and exact join-point models.

**"For security, just weave permission-checking advice."** Insufficient when bypass paths exist or transformation lacks coverage. Authorization invariants belong at trusted layers.

## 20. Decision Exercises

### Exercise 1 — Runtime Forbids Agent Attachment

An application owns source and has strict CI. Policy demands every final binary be signed; runtime forbids attaching agents. Which direction do you pick?

**Suggested answer:** Consider compile-time/post-compile weaving or packaged wrappers; if binary-weaving, verify/test/sign **after transformation**. Verify the tool supports required join points rather than choosing by label alone.

### Exercise 2 — Interface Boundary Only

The app only needs tracing when calling `PaymentPort.charge()`, and all callers obtain instances from one factory. Is bytecode weaving strictly necessary?

**Answer:** Not strictly. A decorator or interface proxy can suffice if call paths are enforced and observability contracts are clear; test bypass/self-calls.

### Exercise 3 — Plugins Loaded Post-Startup

A host loads plugins through dedicated loaders. A load-time transformer is attached only to the app classloader. Class patterns look right, yet no advice runs. Likely causes?

**Answer:** The transformer never sees plugin loaders, or plugin classes loaded before the hook installed, alongside possibilities like non-matching pointcuts. Check classloader and load-timing diagnostics.

### Exercise 4 — Need to Toggle Logging Immediately in Production

If hooks already exist with runtime config toggling logging on/off, must classes be retransformed?

**Answer:** No. You can just flip the existing advice/hook policy; measure residual overhead and data limits without confusing this with unweaving.

### Exercise 5 — Need to Observe Field Writes

JDK interface proxies work well for method calls. Can we add `@Observed` to a field so the proxy automatically catches setter bypasses and direct field writes?

**Answer:** No. Annotations are just metadata; proxies do not gain field-access join points. You need a tool supporting that point kind and an appropriate mechanism.

### Exercise 6 — End-to-End Async Measurement

A compile-time around advice wraps a method returning `CompletableFuture`, measuring until `proceed()` returns the handle. Has it measured the entire task?

**Answer:** No. Weaving timing does not remove the difference between method return and task completion. Observe the terminal event of the future/task.

### Exercise 7 — Rollback

You disable an agent after instrumenting a running class. Does that guarantee the method reverts to original bytecode?

**Answer:** Not by default. Check whether the agent performs undo/retransformation or if a restart/artifact rollback is required; disabling only a handler can leave transformed bytecode intact.

### Exercise 8 — Performance Optimization

Load-time weaving slows startup significantly while steady-state throughput matches. Most deployments are short-lived serverless tasks. How should you evaluate?

**Answer:** Startup/cold-start is a critical requirement; consider pre-runtime weaving or narrower scope, benchmark the exact workload, and test feasibility. Do not assert the new strategy is definitely faster before measuring.

## 21. Checklist for Choosing and Governing Weaving Timing

1. **Goal:** What is the concern; is advice observation-only or behavior-modifying?
2. **Join points:** Call, execution, constructor, field, or specialized events?
3. **Artifact ownership:** Do you have source, binaries, and rights to build/modify/sign/deploy?
4. **Timing:** When are classes generated/loaded; do policies change in-process?
5. **Tool capability:** Which points/bytecode versions do compiler/weaver/agent support?
6. **Runtime policy:** Are agents, retransformation, and reflection/module access permitted?
7. **Scope:** Which modules/classloaders/artifacts are eligible, and how are exclusions handled?
8. **Compatibility:** Compiler/JDK/native image/modules, generated classes, and dependencies?
9. **Artifact evidence:** Can transform outputs be inspected and deployed bytes verified?
10. **Runtime evidence:** Do positive/negative tests prove real hooks and occurrences?
11. **Error semantics:** Are exceptions, results, advice precedence, and retries preserved properly?
12. **Async semantics:** Method invocation only, or full task completion?
13. **Performance:** Separated build/startup/retransform/invocation/advice I/O overhead?
14. **Privacy/security:** Sensitive data protected and critical policies guarded against bypass?
15. **Operational change:** What hot config, canary, rollback, and audit trails are needed?
16. **Maintenance:** Can refactors/package/module updates silently alter scope?

## Conclusion

There is no single AOP weaving timing that is "best for every system." **Compile/source-time** and **post-compile weaving** excel when you want to control, test, and distribute transformed artifacts before runtime; **load-time weaving** fits when classes must be handled as loaded and loaders are managed; **runtime instrumentation** offers flexibility within permission and class-modification limits; **proxies/decorators** are simpler for controlled boundaries yet do not provide every join point automatically.

Decide from **join-point model requirements, artifact ownership, operability, per-phase costs, and QA evidence**. Picking the right timing is only part of the job: you must also ensure classes fall in scope, pointcuts match, hooks are installed, and runtime execution actually traverses them. A good choice is one you can **explain, test, measure, deploy, and roll back** with controlled risk.
