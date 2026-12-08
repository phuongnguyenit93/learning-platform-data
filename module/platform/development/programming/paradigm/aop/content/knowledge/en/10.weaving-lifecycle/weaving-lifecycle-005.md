# Aspect Changes and Rebuilding or Restarting Requirements

When modifying an **aspect** in **Aspect-Oriented Programming (AOP)**, does the system need to **recompile, re-weave, repackage, redeploy, or restart**? The answer depends first on **weaving timing** and **the kind of change**. There is no universal rule like "editing an aspect always requires a restart" or "changing a pointcut automatically updates live execution" that holds for every system.

Several activities must be distinguished:

- **Modifying definitions:** advice code, pointcut expressions, precedence declarations, enable/disable flags, or members added to classes.
- **Producing new artifacts:** compiling the aspect, recompiling affected classes, re-weaving source/bytecode, and packaging.
- **Delivering artifacts to the execution environment:** updating class/JAR files, class loaders, or proxy chains.
- **Changing the running program:** restarting the process, creating a new class loader, rebuilding proxies, or using instrumentation mechanisms supporting transformation of already-loaded classes.

**Key point:** replacing `.class`/`.jar` files on disk **does not automatically replace class definitions already loaded by the JVM**. Conversely, if an advice **already wired into the call path** merely checks a dynamic configuration flag, operators can alter advice behavior **without changing pointcuts or re-weaving bytecode**. These two situations differ structurally and carry different risks.

This lesson focuses on **general AOP**, using Java 17 to illustrate class-loading boundaries and a runtime wrapper model. Configuration syntax, reweaving support, and hot reload capabilities must be verified against the specific tool.

## 1. From Aspect to Running Behavior

An **aspect** groups cross-cutting concerns and may include:

- **Pointcut:** selects join points supported by the AOP model.
- **Advice:** behavior running before, after, or around the selected points.
- **Precedence/ordering:** composition order when multiple advice match.
- **State/lifecycle:** aspect state, instance scope, and storage if any.
- **Inter-type declarations or type-extension mechanisms:** in AOP systems that support adding members/type relationships.

A change can occur in the **set of points**, **processing logic**, or **orchestration**:

| What Is Modified | Example | What May Need Updating |
| --- | --- | --- |
| Advice body | Change timing calculation, update audit logic | Advice code or running interceptor |
| Pointcut | From selecting `pay()` to also selecting `refund()` | Set of woven/intercepted join points |
| Precedence | Move Authorization outside Cache | Advice chain and short-circuit behavior |
| Runtime configuration | Enable extra logging in existing advice | Config values if read dynamically by advice |
| Types or signatures | Advice depends on a new method signature | Compilation, weaving, and compatibility checks |
| Members generated into classes | Add new field/method where platform supports | Post-weave class structure, may exceed hot-redefine limits |
| Dependency library | Upgrade JAR version containing aspect | Classpath, artifacts, loaders, runtime compatibility |

Do not use toggling an **enable/disable flag** as proof that you can add a **new join point** to already-loaded classes. Toggling only alters behavior of code already reachable.

## 2. Four Composition Timings/Approaches and Consequences of Aspect Edits

| Mechanism | Editing Advice/Pointcut Typically Requires | Bringing Changes Into a Running Process |
| --- | --- | --- |
| **Compile-time weaving** | Recompiling/re-weaving affected sources and classes; repackaging | Usually deploying the new artifact and restarting or switching to a version loaded by a new loader |
| **Post-compile/binary weaving** | Re-weaving compiled classes/JARs with the new aspect; creating a new artifact | Must ensure runtime loads the new woven build; replacing a JAR on disk does not auto-update running classes |
| **Load-time weaving** | Preparing new aspect/config for loader/agent; sometimes compiling aspect | Primarily affects **subsequently loaded classes**; already-loaded classes usually need restart/reload or separate redefine/retransform mechanisms |
| **Runtime proxy/wrapper** | Reconfiguring/rebuilding the interception chain depending on design | Can change behavior dynamically if proxy reads updatable config/handlers; static proxies or unwrapped points may need recreation/redeploy |

This table states **architectural tendencies**, not guarantees for every implementation. Some systems support deployment without stopping the entire process by loading a new version in a **different class loader**; others only allow restarts. Some weaving tools support reweaving or runtime instrumentation; distinguish those features from **ordinary load-time weaving**.

### 2.1 Why "Recompiling" Does Not Equal "Restarting"

- **Recompile:** regenerate intermediate code or bytecode from source.
- **Reweave:** run the weaver to produce artifacts containing advice per the new pointcut.
- **Repackage/redeploy:** publish and place the new artifact into the environment.
- **Reload:** load new definitions/versions across a suitable loader boundary.
- **Restart:** terminate the process or instance and start fresh with new artifacts/config.
- **Runtime redefinition/retransformation:** use special JVM/agent capabilities to modify **already-loaded** class definitions within supported limits.

A change can finish at the build step yet **not be used by the running JVM**. Conversely, changing dynamic configuration in an already-deployed advice may produce no new artifacts at all.

## 3. Compile-Time Weaving: Changing an Aspect Usually Requires Rebuilding

In **compile-time weaving**, the compiler/weaver produces bytecode already containing advice:

~~~text
Business source + Aspect source/config
                  |
                  v
            Compile/weave
                  |
                  v
           Woven classes/JAR
                  |
                  v
         Deploy + start runtime
~~~

When editing an **advice body**, the new advice code must be incorporated into the artifacts that execute it. When editing a **pointcut**, a class previously **unwoven** may now need advice and a previously matched class may need old instrumentation removed; hence recompiling only the aspect class **may not suffice**.

For example, previously the pointcut selected execution of `BillingService.pay`. After changing it to also select `BillingService.refund`, the class containing `refund` must appear in the **new weaving set**. If an incremental build recompiles only the aspect source and reuses old woven business classes, the result may lack advice on `refund`.

Principles:

1. Analyze **dependencies among aspects, pointcuts, and candidate classes**.
2. Ensure incremental builds invalidate all affected artifacts.
3. Re-run weaving or a full build per tool-supported workflows.
4. Inspect output classes/JARs and run runtime tests.
5. Deploy the new build so the process executes it.

### 3.1 Type Changes Added by Advice Into the Program

Some AOP systems allow declaring additional **methods, fields, or type relationships** during weaving. If business code needs to compile against added members, weaving must occur early enough for the compiler to see them.

Modifying such declarations typically affects **class structure**, not just method bodies. Do not treat it like flipping a dynamic log flag. Hot redefinition on a standard JVM also has specific restrictions on structural changes.

### 3.2 Must the Whole Server Restart?

Not necessarily the **whole machine or whole cluster**. In practice, multiple instances can be deployed in parallel and traffic shifted to new instances (rolling/canary deployment). Still, each JVM instance running the old build usually must **stop using old class definitions** in a valid way: restarting the process, swapping the application class loader, or using a supported update mechanism. Dropping a new JAR into a directory does not auto-upgrade old instances.

## 4. Post-Compile Weaving: Aspect Edits Alter Binary Artifacts

**Binary weaving** takes compiled classes/JARs and produces a woven version. When advice or pointcuts change:

~~~text
UNWOVEN library/app binaries
             +
UPDATED aspect definitions
             |
             v
        Binary weaver
             |
             v
      NEW woven artifact
             |
             v
        Test / publish
             |
             v
   Runtime loads new artifact
~~~

Key considerations:

- If **unwoven inputs** are unchanged, business sources usually do not need recompilation; **re-weave the binaries with the updated aspect definitions**.
- If **aspects are stored as source**, they may need compiling as part of the weave step.
- If input is a third-party JAR, keep the **original JAR** to regenerate the woven version when pointcuts change.
- **Do not arbitrarily re-weave over old output**: reweaving/idempotency depends on the tool and may fail or yield different results.
- After producing the new woven JAR, verify **runtime actually loads** the new build, not an old artifact on the classpath/container.
- Classes already loaded in the JVM do not automatically change when the JAR on disk is replaced.

### 4.1 Build Caches Easily Cause Inconsistent Woven Builds

A cache key for the weaving step should reflect at least:

- Hash/version of **input classes/JARs**.
- Version and content of aspects or aspect JARs.
- Pointcut, precedence, and include/exclude filter configurations.
- Weaver version, JDK/class-file target.
- Classpath/module path and dependencies affecting matching.
- Depending on the tool, metadata, generated sources, or weaving options.

If the cache inspects only timestamps of business source files, editing an aspect may fail to invalidate classes needing weaving. This leads to environments where part of the artifacts carry old advice and part carry new advice even though the build reports success.

### 4.2 Changes Requiring Digital Signature and Provenance Updates

Weaving a signed JAR modifies its binary content. Releasing a new woven build requires managing licenses/modification rights, integrity, signature metadata, provenance, and rollback; do not retain misleading labels suggesting the new JAR is the unmodified original.

## 5. Load-Time Weaving: "Load Time" Is the Key Boundary

With **load-time weaving (LTW)**, the weaver intervenes when a class loader defines a class under matching configuration:

~~~text
Unwoven class bytes
        |
        v
Loader/agent with weaving configuration
        |
        v
Woven class definition installed in JVM
        |
        v
Object instances and method executions
~~~

Editing a pointcut or configuration after many classes have already been **defined/loaded** raises the question: are old classes re-woven? In ordinary load-time weaving, **not automatically**.

Example:

1. JVM starts; class `A` is loaded with aspect configuration version 1.
2. Aspect configuration version 2 is later updated to also select methods in `A`.
3. Without a redefine/retransform mechanism for loaded classes, **`A` retains the definition installed at load time**.
4. A class `B` loaded afterward **may** be woven with the new config if the loader/agent actually picks up the new version and platform rules allow it.
5. The result can be **two sets of classes enforcing different policies**, which is dangerous when aspects govern authorization or mandatory auditing.

In an LTW model where aspect configuration is locked **before the loader loads target types**, changing config cannot simply "reload XML" and assume the new aspect applies to all old classes. When application-wide consistency is required, restarting or redeploying under a new class loader is usually easier to control.

### 5.1 Class Loaders Determine Weaving Scope

Components may be loaded through different loaders:

- Application loader.
- Plugin or module loaders.
- Parent loaders sharing libraries.
- Test-environment-specific loaders.

A weaver may intervene only on class loaders it controls or is registered for. When restarting a module with a new loader, classes belonging to a parent loader may **remain the old version**. Identify precisely **which class is defined by which loader**, rather than relying only on package names.

### 5.2 Are Restarting and Reloading the Same Thing?

No. **Reloading with a new class loader** can load a new class version inside the same process, yet old object instances, static state, and references from the old loader may linger. If those references are not cleaned up, memory leaks or mixed behavior across versions can easily occur.

**Restarting a process** gives a clean JVM with controlled config and artifacts, though it also brings availability, session, state, and rollout considerations; it does not imply stopping the whole system when deploying across multiple instances.

## 6. Do Not Confuse LTW with Runtime Instrumentation

Java's `java.lang.instrument` package provides APIs for **agents** to transform class code. Under certain conditions, an agent can support:

- `Instrumentation.isRetransformClassesSupported()` and `retransformClasses(...)`: request re-transformation of already-loaded classes.
- `Instrumentation.isRedefineClassesSupported()` and `redefineClasses(...)`: replace class definitions with new class-file bytes.
- `Instrumentation.isModifiableClass(...)`: check whether a specific class can be modified.

However, **these are optional capabilities**, requiring proper agent manifest/configuration and actual JVM support. Do not assume an arbitrary LTW tool or AOP agent provides hot re-weaving.

Important limitations of common JVM mechanisms:

- Redefine/retransform impose limits on **structural changes**, such as not freely adding/removing fields or methods, changing method signatures, or altering inheritance hierarchy in the corresponding JVM TI model.
- Not every class is modifiable.
- **Active stack frames** can continue running old bytecode; new invocations can use the new definition per the instrumentation contract.
- Updating a class definition **does not automatically re-run class initializers** and does not reset existing static field values.
- New bytecode must pass verifier/runtime checks and stay compatible with linkages to other classes.
- Live aspect/proxy state may remain unchanged if an agent modifies only one class's code without updating other objects/state.

**Conclusion of this section:** runtime redefinition can reduce restarts in certain scenarios, yet it is not a magic switch to change arbitrary pointcuts, generate arbitrary new members, or apply uniformly to all active frames/classes immediately.

## 7. Runtime Proxy/Wrapper: Behavior Can Change Without Changing Bytecode

A **runtime wrapper/proxy** architecture can read dynamic configuration on each invocation. That allows altering already-installed advice behavior by updating a thread-safe **state holder**.

Diagram:

~~~text
Caller
   |
   v
Stable wrapper/proxy
   |         |
   |         +--> Current policy snapshot
   |                 trace on/off
   |                 validation on/off
   v
Target business method
~~~

If the wrapper is designed to read config as **one snapshot per call**, it can toggle tracing or pre-written validation **without rebuilding classes or restarting the process**. However:

- The wrapper covers only calls passing **through it**.
- If the initial pointcut did not select a method, **flipping a logic flag** does not magically create a wrapper around that method.
- If a join point kind unsupported by the proxy model must be added, an appropriate interception technique is required.
- Unless designed to swap handlers/interceptor chains dynamically, editing the proxy implementation class may still require rebuild/redeploy.
- Toggling a pre-built policy differs from replacing advice source with new source code and expecting it to appear immediately in the old JVM.

### 7.1 Distinguishing Three Kinds of Changes

| Scenario | Can Be Changed Dynamically in a Suitably Designed Wrapper? |
| --- | --- |
| Enable/disable logging code **that already exists** | Possible: toggle config flag |
| Change warning threshold already read dynamically by advice | Possible: update config |
| Change `execution(pay)` to `execution(refund)` on an unintercepted class | Not automatically by a flag alone; requires updating interception scope |
| Change bytecode of an already-loaded business method | Not by a flag alone; requires appropriate deploy/reload/instrumentation |
| Add field/method to an already-defined class | Not by a flag or arbitrary hot redefinition |
| Change interceptor chain order | Possible if chain is designed for dynamic swapping and updated consistently; not guaranteed for every proxy |

When changing handlers/chains at runtime, avoid **half-old/half-new mixed config** within a single request. One technique is storing an **immutable** configuration object and swapping its reference atomically so each invocation captures one consistent snapshot.

## 8. Standalone Java 17 Example: Updating Policy While the Process Runs

The following program illustrates **a hand-written wrapper carrying advice semantics**, not the aspect syntax of any AOP framework. The goal is to clearly see: changing **processing flags inside pre-installed advice** can take effect on subsequent calls **without rebuilding or restarting**.

We use `AtomicReference<Policy>` and an immutable `record Policy`. The wrapper captures a single policy at the start of each call for consistent processing throughout that invocation.

Save the entire code as `DynamicAdvicePolicyDemo.java`:

~~~java
import java.util.concurrent.atomic.AtomicReference;

public class DynamicAdvicePolicyDemo {
    interface Task {
        String execute(String id);
    }

    record Policy(boolean trace, boolean validate) {}

    static final class BusinessTask implements Task {
        @Override
        public String execute(String id) {
            System.out.println("BUSINESS " + id);
            return "done:" + id;
        }
    }

    static final class AdviceWrapper implements Task {
        private final Task target;
        private final AtomicReference<Policy> policy;

        AdviceWrapper(Task target, AtomicReference<Policy> policy) {
            this.target = target;
            this.policy = policy;
        }

        @Override
        public String execute(String id) {
            Policy current = policy.get(); // One snapshot for this call.
            if (current.trace()) {
                System.out.println("ADVICE BEFORE");
            }

            try {
                if (current.validate()
                        && (id == null || id.isBlank())) {
                    throw new IllegalArgumentException("blank id");
                }

                String result = target.execute(id);

                if (current.trace()) {
                    System.out.println("ADVICE AFTER " + result);
                }
                return result;
            } catch (RuntimeException error) {
                if (current.trace()) {
                    System.out.println("ADVICE ERROR "
                            + error.getClass().getSimpleName());
                }
                throw error;
            }
        }
    }

    public static void main(String[] args) {
        AtomicReference<Policy> setting =
                new AtomicReference<>(new Policy(false, false));

        Task task = new AdviceWrapper(new BusinessTask(), setting);

        System.out.println("CASE original");
        System.out.println("RESULT " + task.execute("A"));

        // Change config; no new class/proxy created and no restart.
        setting.set(new Policy(true, true));
        System.out.println("CASE live-update");
        System.out.println("RESULT " + task.execute("B"));

        System.out.println("CASE invalid");
        try {
            task.execute("");
        } catch (IllegalArgumentException error) {
            System.out.println("CALLER " + error.getMessage());
        }

        setting.set(new Policy(false, true));
        System.out.println("CASE trace-off");
        System.out.println("RESULT " + task.execute("C"));
    }
}
~~~

Compile and run on JDK 17+:

~~~bash
javac DynamicAdvicePolicyDemo.java
java DynamicAdvicePolicyDemo
~~~

Stdout:

~~~text
CASE original
BUSINESS A
RESULT done:A
CASE live-update
ADVICE BEFORE
BUSINESS B
ADVICE AFTER done:B
RESULT done:B
CASE invalid
ADVICE BEFORE
ADVICE ERROR IllegalArgumentException
CALLER blank id
CASE trace-off
BUSINESS C
RESULT done:C
~~~

### 8.1 What Do the Results Illustrate?

**Call A:** the wrapper exists, yet `trace=false`, `validate=false`. It calls business logic and returns `done:A` without printing advice.

**Config update:** `setting.set(new Policy(true, true))` replaces the Policy object atomically. There is no compile/weave/class-reload step; only the state read by the wrapper on subsequent calls changes.

**Call B:** the wrapper reads the new snapshot, prints BEFORE, invokes business logic, and prints AFTER with the result.

**Empty ID call:** `validate=true` makes the wrapper throw `IllegalArgumentException` **before calling** `BusinessTask`; it still prints the ADVICE ERROR branch because tracing is on. No `BUSINESS` line appears for this request.

**Call C:** tracing is disabled again while validation remains enabled; business receives a valid ID and returns normally with no tracing output.

### 8.2 What the Example Does NOT Prove

- There is no weaver auto-injecting advice or real pointcut language. This is a **manual Java wrapper** simulating AOP behavior at an already-wrapped point.
- No new join point is added; `Task.execute` was wrapped from the start.
- It does not alter `BusinessTask` bytecode, redefine classes, install agents, or touch class loaders.
- If `new BusinessTask().execute("X")` is called directly, the wrapper does not see it; thus this example cannot be used as proof of coverage for a mandatory security policy.
- `AtomicReference` safely swaps the policy reference, yet **does not automatically synchronize rollouts across multiple JVMs** or make in-flight requests switch policies mid-way; each invocation in the example captures one snapshot.
- The code intentionally integrates no authentication source. If validation in production affects security, every entry path must be enforced at a trusted boundary rather than relying solely on a flag that could be misconfigured off.

## 9. Example Rebuild Flow in Compile-Time/Post-Compile Weaving

For compile-time or binary weaving systems, when modifying a pointcut apply the pipeline:

~~~text
1. Edit aspect source / pointcut / precedence
2. Compile aspect (when required)
3. Reweave all impacted sources/classes/JARs
4. Test woven artifact and compare join point coverage
5. Publish artifact version
6. Deploy new version (restart/reload as supported)
7. Verify runtime loaded the intended version
~~~

The diagram above is a **conceptual workflow**, not command syntax shared by every weaver.

### 9.1 Logic Before/After Pointcut Change

Before change:

~~~text
P_v1 = execution(payment.process(..))
Advice applies to:
    payment.process
~~~

After change:

~~~text
P_v2 = execution(payment.process(..))
       OR execution(refund.process(..))
Advice should apply to:
    payment.process
    refund.process
~~~

This is **pseudocode describing the set of points**, not universal AOP syntax. With a weaver generating code at build time, `refund.process` must actually appear in the newly woven build. If runtime keeps using unwoven classes or only `P_v1`, editing the aspect source cannot make advice appear on `refund`.

### 9.2 When Is Editing Configuration Enough?

If an aspect already has a dynamic condition:

~~~text
selected join point = all operations needed
within advice:
    if currentConfig.traceEnabled:
        emit event
    proceed
~~~

changing `traceEnabled` can be just a config update, **provided advice was already woven/intercepted across the right scope**, configuration is read dynamically, and config management guarantees consistency. Setting an overly broad pointcut just to allow arbitrary future toggles carries **cost and risk**: every join point in scope can still incur the overhead of dynamic checks.

## 10. Aspect Changes Affect Advice Ordering and State

### 10.1 Precedence Can Alter Security Boundaries

Suppose:

~~~text
Authorize(Cache(Business))
~~~

Authorization wraps outside Cache: even on a cache hit, permissions are checked first. If precedence/config is changed to:

~~~text
Cache(Authorize(Business))
~~~

an outer cache hit may **skip proceeding** and bypass the inner check. Hence changing precedence **is not merely reordering logs**, and must be deployed/tested as a semantic change impacting security.

### 10.2 Changing Aspect State Can Differ from Changing Advice Code

An aspect can hold counters, caches, temporary data, or instance/thread-scoped configuration. When deploying new aspect code, determine:

- Does old state persist in old objects?
- Are new aspect instances created, or are old instances kept while only code changes?
- Do counters/caches/registrations need migrating or resetting?
- Are thread-local values cleaned up properly?
- Are multiple class loaders/aspect versions present simultaneously?
- Will in-flight requests use old or new rules?

Changing only a flag in a state holder leaves class code unchanged. Adding a field to an already-loaded class may not be supported by hot redefinition. Switching loaders entirely can leave old objects holding references to the old aspect, causing mixed behavior.

### 10.3 New Points Generated at Runtime

If a plugin or generator loads new classes after weaving configuration changes, depending on the load-time weaver, those classes **may** be woven with the new version. Yet that does **not** mean earlier classes were updated. Mixed-version risk is significant when an auditing or authorization policy must apply uniformly.

## 11. Real-World Deployment: Is Downtime Required?

A multi-instance system can perform a **rolling deployment**:

~~~text
Instance A: old woven version
Instance B: old woven version
Instance C: old woven version

Deploy new version to A and verify
Deploy new version to B and verify
Deploy new version to C and verify
~~~

During the transition, **two aspect versions** can coexist simultaneously. If the aspect affects security, serialization, transactions, or cross-instance protocols, verify whether that window is acceptable.

Strategies to consider:

- **Rolling update:** replace instances gradually; ensure old/new policy versions can coexist safely.
- **Blue–green:** prepare a new instance group, test, then shift traffic; check shared state/data.
- **Canary:** apply to a small traffic percentage and measure behavior before expanding.
- **Planned restart:** when state or class loaders make hot swapping unsafe.
- **Dynamic toggle:** for behavior designed to toggle safely, not as a substitute for testing.

"Not restarting the whole cluster" differs from "no instance needs to restart." Stopping individual JVMs to load newly woven classes can still be hidden from users via multi-replica deployment architectures and proper traffic shifting.

## 12. Testing Before Deciding Not to Restart

| Change | Mandatory Checks |
| --- | --- |
| Logging advice changes format | Is new code actually invoked? Does it leak sensitive data? Does logging throw errors? |
| Pointcut broadened | Do new join points appear in artifacts/traces as intended? |
| Pointcut narrowed | Do old classes still retain prior advice? |
| Precedence changed | Are authorization, transaction, audit, cache, and retry in the right order? |
| LTW config changed | Are loaded classes updated or only subsequently loaded ones? |
| Proxy handler swapped dynamically | Do all proxies really see the new state/chain? Do in-flight calls have stable snapshots? |
| Agent retransform | Do JVM/agent permit it? Are classes modifiable? Are changes within limits? |
| Code adds fields/methods | Is this a structural change unsupported by hot redefine? |
| Build cache/incremental | Do clean and incremental builds produce equivalent join points/behavior? |
| Library dependency changed | Are classpath/module path and binary compatibility still valid? |
| Rolling deployment | Can two policy versions coexist safely? |
| Rollback | Are old artifacts/configs and a mechanism to restore stable state available? |

### 12.1 Three Layers of Verification

**Artifact verification:** hash/version, woven bytecode, join point list, right JAR on classpath, no duplicate instrumentation.

**Runtime verification:** advice actually executes on required call paths, before/after order, results and exceptions preserved, error and cleanup behavior correct.

**Operational verification:** rollout and rollback, multiple instances, timing of config application, metrics/audits, performance, sensitive data, and policy consistency.

Merely seeing a new build file or a "configuration reloaded" log does not prove the entire system has switched to the new aspect version.

## 13. Misconceptions to Avoid

1. **"Editing aspect source makes the JVM pick it up automatically."** False when classes/advice are already compiled/woven and loaded without an update mechanism.
2. **"Post-compile weaving must recompile all business source."** Not necessarily; unwoven binaries can be re-woven, yet all affected artifacts must be updated.
3. **"Changing a pointcut is like changing a log threshold."** No: a pointcut can change the set of intercepted join points.
4. **"Load-time weaving always applies even to already-loaded classes."** No; usually requires reload/restart or separate instrumentation support.
5. **"Replacing the JAR on disk makes the running JVM use the new code."** Does not automatically replace already-loaded class definitions.
6. **"Every JVM supports retransforming/redefining every class."** False; capabilities depend on the JVM/agent and each class.
7. **"Any class structural change can be hot-swapped."** No; field/method/inheritance limits apply in the corresponding standard mechanisms.
8. **"All stack frames immediately run the new code."** False for active methods under instrumentation semantics.
9. **"Since toggling tracing needs no restart, adding a new execution join point needs none either."** Does not follow; flipping a flag does not create a new hook.
10. **"After changing LTW config, old and new classes are definitely in sync."** No; load timing and loaders can produce mixed versions.
11. **"A proxy created once always reads the new chain."** True only when designed for dynamic chain/config replacement.
12. **"Reweaving is always idempotent."** No universal guarantee; follow the tool's contract.
13. **"Aspect file order determines advice precedence."** Cannot rely on file order unless defined by the model.
14. **"Cluster-wide restart is the only way."** No; per-instance rollout is possible, though policy consistency must be verified.
15. **"Tests can be skipped because only logging changed."** False: advice can introduce errors, overhead, or data leaks.

## 14. Decision Checklist

When asked to modify an aspect used in production, proceed in order:

1. **Identify the change:** modifying advice source, pointcut, precedence, inter-type, state, or only config?
2. **Confirm weaving model:** compile-time, post-compile, LTW, runtime proxy, or hybrid?
3. **Analyze scope:** which join points/classes are or will be affected?
4. **Verify load timing:** have target classes already been defined in the JVM? Under which class loaders?
5. **Choose update mechanism:** rebuild/reweave, new class loader, process restart, dynamic chain/config, or supported runtime instrumentation?
6. **Check capabilities:** if hot redefine/retransform, do the JVM and agent genuinely support that class and change kind?
7. **Preserve state:** what happens to aspect instances, caches, counters, thread context, transactions, and active frames?
8. **Packaging:** are artifact/version/manifest/dependencies/provenance right? Is there an unwoven baseline to regenerate from?
9. **Testing:** success/error, call/execution, proxy bypass, security, audit, retry, short-circuit, overhead.
10. **Rollout and rollback:** per-instance or all at once; is there a mixed-version window?
11. **Observe:** verify via traces and actual outcomes that **the new version is in effect**.
12. **Document:** clearly state which conditions need no restart and which require restart or reload.

## 15. Self-Check Exercises

**Exercise 1.** A compile-time woven aspect selects `execution(pay)`. The pointcut is updated to also select `execution(refund)`, and only the config file is changed without rebuilding the `refund` class. Is advice guaranteed to appear on `refund`?

**Answer:** no. The woven join point set is normally decided at build time; impacted classes must be re-woven and the new artifact executed.

**Exercise 2.** A JAR was binary-woven yesterday. Today the aspect source changes, yet the JVM is still running old classes. Is replacing the woven JAR on disk sufficient?

**Answer:** no. You must ensure runtime **loads the new definition** via restart/reload or an appropriate redefine/retransform capability.

**Exercise 3.** An LTW agent starts with pointcut v1 and loads class A. Later, config is updated to select an additional method on A. Does class A automatically update?

**Answer:** cannot assume so. Normal load-time weaving weaves at class load time; updating already-defined classes requires dedicated support or reloading in a fresh environment.

**Exercise 4.** Advice is pre-installed around `execute` and reads `AtomicReference<Policy>`. Does changing `Policy` require rebuilding/restarting?

**Answer:** in the Java example model, no. The wrapper already exists and reads a fresh snapshot per invocation. Yet this **adds no new join points** and does not guarantee simultaneous updates across all JVMs.

**Exercise 5.** A field needs to be added to an already-loaded business class because a new aspect declares state. Can we assume Java Instrumentation can redefine the class without restarting?

**Answer:** no. Adding fields is a structural change restricted under standard redefine/retransform capabilities; verify alternatives, typically requiring build/redeploy and new class definitions.

**Exercise 6.** The agent supports retransformation, yet a current invocation is running old bytecode. Does a successful retransformation automatically switch those active frames?

**Answer:** not under standard Java Instrumentation contracts: active frames can continue running the old definition, while new calls use the updated definition.

**Exercise 7.** Why must a security aspect change consider the rolling deployment window?

**Answer:** because old and new instances may simultaneously serve requests with differing permission-check rules. Policy versioning and compatible rollout strategies must be designed to avoid security gaps.

## 16. References

- [AspectJ Developer Guide – Load-Time Weaving](https://eclipse.dev/aspectj/doc/latest/devguide/ltw.html): describes compile-time, post-compile, and load-time weaving timings in a JVM AOP system, along with class-loader conditions and loaded-class limits.
- [Java SE 17 – Instrumentation API](https://docs.oracle.com/en/java/javase/17/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): `isRetransformClassesSupported`, `retransformClasses`, `redefineClasses`, and impact on active stack frames/defined classes.
- [Java SE 17 – ClassFileTransformer](https://docs.oracle.com/en/java/javase/17/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html): transformer contract, application timing, and transformation order.
- [Java SE 17 – AtomicReference](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): example holder for configuration that can be safely updated at runtime.
- [JVM Specification, Java 17 – Class Loading and Linking](https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-5.html): concepts of loading, linking, and defining classes.

**Key Takeaway:** whether you need to **rebuild**, **reweave**, **redeploy**, or **restart** depends on **when the aspect is combined with the program** and **what structures change**. Compile-time and post-compile weaving usually require producing new artifacts; ordinary LTW applies only when classes are loaded; dynamic wrappers can allow modifying pre-installed behavior; runtime instrumentation is a separate capability with limits. Always verify **effective join point sets, loaded artifacts, live state, and business outcomes**, rather than relying on a blanket assertion that "the aspect was reloaded."
