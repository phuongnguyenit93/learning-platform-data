# Impact of Dynamic Class Loading, Changing Profiles, and Rare Branches

## 1. Why can optimized JIT code still have to fall back?

The JIT compiler does not know in advance every object type, conditional branch, and behavior an application will encounter over its lifetime. It observes the running program, collects profiles, and optimizes based on what it has seen. For example:

- An interface call repeatedly receives only objects of `CardPayment`.
- A branch `if (request.isAdmin())` almost always evaluates to `false`.
- A class currently has only one concrete implementation in the class hierarchy visible to the compiler.

From those profiles, the compiler can inline calls, omit certain check branches, or optimize the common execution path. This is **speculative optimization**: optimizing based on assumptions backed by evidence from the current workload while maintaining safeguards for those assumptions.

When the application loads an additional class altering the class hierarchy, when actual receiver types diverge from the old profile, or when a rare branch unexpectedly runs, the optimization assumption may no longer hold. The JVM must preserve Java semantics. It can invalidate compiled code depending on the assumption, perform **deoptimization** where needed, update the profile, and recompile with a better-suited strategy.

Not every class load, counter change, or entry into a rare branch causes deoptimization. Deoptimization happens only when optimized code has a dependency or guard that must be handled and actual execution renders the corresponding assumption invalid.

## 2. How does the JIT rely on profiles to optimize?

In HotSpot, methods typically start executing via the interpreter or lower compilation tiers. The runtime collects information about invocation counts, loops, receiver types, branches, and other behaviors. Once a method becomes hot enough, the JIT can compile it at a higher optimization tier.

Profiles typically help the compiler answer questions such as:

- Which methods are called frequently?
- Which receiver types do virtual/interface calls usually receive?
- Which branches are taken frequently and which are rare?
- How many times do loops execute and which exit paths are uncommon?
- Which data types or values commonly appear at a point in bytecode?

HotSpot uses tiered compilation. C1 typically handles fast compilation and profile collection; C2 can use profiles to perform deeper optimizations. Actual configuration and compilers depend on version, platform, and JVM flags.

### 2.1. Receiver type profiles

For virtual or interface calls, the compiler can observe actual object types at the call site:

```java
interface Payment {
    int charge(int amount);
}

class CardPayment implements Payment {
    public int charge(int amount) {
        return amount + 1;
    }
}

static int process(Payment payment, int amount) {
    return payment.charge(amount);
}
```

If `process()` frequently receives only `CardPayment`, the profile can become *monomorphic* (one dominant receiver type). The JIT can generate a guard checking the receiver and then inline the body of `CardPayment.charge()`.

If two receiver types appear frequently, the profile may be *bimorphic*. The compiler can generate type-check branches and inline the matching targets. If very many types appear, the profile may become *megamorphic*, making type-specific inlining harder to keep profitable.

This describes profile behavior conceptually. Actual thresholds and strategies depend on the compiler, compilation level, and HotSpot version.

### 2.2. Branch profiles

With this code:

```java
static int calculate(boolean premium, int amount) {
    if (premium) {
        return amount * 2;
    }
    return amount;
}
```

If the profile shows `premium == false` is almost always true, the JIT can favor the common path and treat the `premium == true` branch as rare. The compiler can lay out machine code so the common path runs smoothly while placing an uncommon trap or separate handling path for the rare branch.

Profiles are observations from past executions. They are not a guarantee that future input data will share the exact same distribution.

## 3. Loading new classes can alter class hierarchy assumptions

### 3.1. Class Hierarchy Analysis (CHA)

**Class Hierarchy Analysis (CHA)** enables the compiler to analyze the existing inheritance tree to infer targets of virtual/interface calls. If within the scope the JVM is examining there is only one eligible implementation, the compiler can optimize the call as a direct call or inline it.

For example, initially the application loads only:

```java
interface Formatter {
    String format(int value);
}

class DecimalFormatter implements Formatter {
    public String format(int value) {
        return "value=" + value;
    }
}

static String render(Formatter formatter, int value) {
    return formatter.format(value);
}
```

If the compiler proves the current target is unique in the relevant hierarchy, compiled code for `render()` can depend on that assumption. Later, the application loads another implementation:

```java
class HexFormatter implements Formatter {
    public String format(int value) {
        return "0x" + Integer.toHexString(value);
    }
}
```

If `HexFormatter` is defined against the same `Formatter` definition in the corresponding class-loader namespace, the class hierarchy has changed. A compiled method depending on the CHA assumption may be invalidated. HotSpot tracks related dependencies; when a dependency no longer holds, compiled code can be marked unusable for new entries and active frames must be deoptimized when appropriate.

### 3.2. Loading a class does not cancel all JIT code

A new class affects only compiled code with related dependencies. For example:

- Loading a class unrelated to the target's hierarchy generally does not invalidate other methods.
- Loading a new subclass can affect methods optimized under a closed-hierarchy or single-target assumption.
- If a call already uses general dispatch and does not rely on the broken assumption, it can keep running without deoptimizing.
- A class with the same name defined by a different defining loader is a distinct type; it does not automatically become a subclass/implementation of the same-named type in another loader.

Therefore, when seeing class-loading logs near compilation changes, verify whether the new class participates in the exact hierarchy and whether any dependency was invalidated. Mere temporal proximity does not prove causality.

### 3.3. Plugin and class-loader identity example

Suppose the host defines `Formatter` via the application class loader. A plugin needs to implement that exact interface to pass objects back to the host. The plugin loader must see the same `Formatter` definition provided by the parent.

If the plugin packages its own copy of `Formatter` and defines it via a child loader, `PluginFormatter` implements its own interface definition. It is not an implementation of the `Formatter` used by the host. The error then can be `ClassCastException` or `LinkageError`, rather than a valid change within the same class hierarchy.

To analyze class-loading effects on the JIT, confirm both the class name and defining loader of the interface, superclass, and implementation.

## 4. Guards and dependencies protect optimizations

The JIT must ensure an assumption-based optimization does not alter program behavior. Two common general mechanisms exist:

- **Guards in machine code:** check a condition at runtime, such as whether the receiver has the predicted type. If the guard passes, run the optimized path; if it fails, transition to another handling path or uncommon trap.
- **Runtime-tracked dependencies:** compiled code declares that it relies on a runtime property, such as the current hierarchy having only one matching target. When that property changes via class loading, the JVM can invalidate the affected compiled code.

Guards and dependencies operate differently. Guards typically detect invalid conditions directly at the execution point. Dependencies can be invalidated when the runtime recognizes a structural change, even before the specific call path runs again.

Not every optimization needs a separate guard. Some optimizations are proven safe by bytecode semantics or rely on immutable properties.

## 5. How do runtime profiles change?

Profiles can shift over an application's lifecycle because actual workloads change:

- Receiver type ratios shift when new plugins, implementations, or tenants appear.
- A previously rare branch becomes common after enabling a new feature.
- Input data changes in size, distribution, or values.
- A method that previously ran only at startup becomes a hot path.
- A new endpoint or request type begins generating significant load.

The JIT does not necessarily deoptimize immediately when a counter changes. Profiles are typically updated gradually; the compiler can use that data in a later compilation. Deoptimization requires an event that invalidates a guard or dependency of current code, or a runtime decision to return to another state to continue safely.

### 5.1. Monomorphic turning polymorphic

A call site initially sees only `CardPayment`, then begins seeing `WalletPayment` and `BankTransferPayment`. The profile can shift from monomorphic to polymorphic and then megamorphic.

Consequences can include:

- The old type guard no longer holds for all receivers.
- A call receiving an unexpected type may enter an uncommon trap or general dispatch path.
- Old compiled code may be deoptimized or replaced by another compilation depending on initial optimization.
- New compilations may target multiple implementations, inline less, or keep a general interface call.

This is not necessarily a regression. If the workload is genuinely polymorphic, more general code can be the appropriate and more stable choice.

### 5.2. Changing branch profiles

A rare branch can become common when configuration, data, or system state changes. If optimized code placed that branch behind an uncommon path, the first executions of the branch may cause deoptimization. Once the profile updates, the compiler can recompile and bring the branch into normal execution code.

Not every rare branch is turned into an uncommon trap. The compiler may simply adjust code layout or branch prediction without needing deoptimization. Whether a trap occurs depends on profiles, optimization type, and compiler version.

## 6. Rare branches and uncommon traps

An **uncommon trap** is a HotSpot mechanism used when an execution path marked rare in compiled code actually happens. Instead of keeping dedicated optimized code for an infrequent situation, the compiler can hand that case off to runtime handling by deoptimizing at the corresponding bytecode index.

Situations that can involve uncommon traps include:

- A receiver has a different type than the one speculatively inlined.
- A branch profiled as very rare unexpectedly executes.
- A type or value check fails to satisfy an optimization assumption.
- A special handling path separated by the compiler from the hot path.

Exact trap reason names depend on HotSpot and its version. Do not label every exception or every `else` branch an uncommon trap.

### 6.1. Rare branch example

```java
static int compute(boolean exceptionalMode, int value) {
    if (exceptionalMode) {
        return slowFallback(value);
    }
    return value * 3 + 1;
}

static int slowFallback(int value) {
    // Simulates an infrequent path with extra work.
    return Math.abs(value) + 100;
}
```

If `compute(false, value)` is called very many times and `exceptionalMode == true` almost never occurs, the JIT can optimize the common path. If the `true` branch later appears and the compiler placed it in an uncommon path, the runtime can deoptimize at the corresponding point and resume executing the branch in the interpreter or a less optimized code form.

Once this branch is recorded in the profile, the compiler can recompile with updated information. The outcome may include bringing the branch into compiled code or keeping it on a separate path without relying on the old assumption.

This example illustrates a possibility, not a guarantee that a specific JDK will emit an uncommon trap for this snippet. The JIT may pick a different strategy.

### 6.2. Uncommon traps are not exceptions

An exception is a language/runtime mechanism for handling error conditions or special cases under Java semantics. An uncommon trap is a JIT optimization mechanism for exiting compiled code when an assumption or rare path requires more general handling.

An exception can be handled directly inside compiled code without deoptimizing the entire method. Conversely, an uncommon trap can occur without any exception being thrown to the application.

## 7. How does deoptimization proceed?

When compiled code no longer matches runtime state, HotSpot must transition execution to a Java state that can continue safely. General steps:

1. **Detection:** a guard fails, an uncommon trap fires, or a compiled method dependency is invalidated.
2. **Identify continuation point:** the JVM knows the matching bytecode index (BCI) and compiled code metadata.
3. **Reconstruct frames:** the JVM reconstructs interpreter frames, local variables, the operand stack, and needed logical state.
4. **Materialize if needed:** scalar-replaced objects can be rebuilt if state requires an observable object.
5. **Resume:** the thread continues in the interpreter or another execution form matching the reconstructed state.
6. **Update profile:** the runtime records the new event or execution path so the compiler has fresh data.
7. **Recompile when appropriate:** the method can be recompiled with revised assumptions or strategy.

```mermaid
flowchart TD
    A[Current profile and hierarchy] --> B[JIT produces optimized compiled code]
    B --> C[Application continues running]
    C --> D{Assumptions still valid?}
    D -->|Yes| C
    D -->|No| E[Guard fail / dependency invalid / uncommon trap]
    E --> F[Deoptimization]
    F --> G[Reconstruct Java frames and state]
    G --> H[Continue with interpreter or less optimized code]
    H --> I[Update profile]
    I --> J{Enough data and eligible to compile?}
    J -->|Yes| K[Recompile with new profile]
    K --> C
    J -->|Not yet| H
```

The JVM has metadata mapping machine code locations back to bytecode state. Consequently, deoptimizing does not restart the program from the beginning; it continues from the corresponding logical state.

### 7.1. Invalidated compiled methods

In HotSpot, a compiled method (often called an `nmethod`) can be marked *not entrant* when new calls should no longer enter it. Active frames may need deoptimization to exit invalid code. Code is not necessarily removed from the code cache immediately; the JVM must ensure no frames or runtime references still need it before reclaiming it.

The `made not entrant` message in compilation logs indicates compiled code is no longer used for new entries. By itself, it does not tell you whether the cause was class loading, an uncommon trap, invalidation, or another code-management decision. Cross-check detailed logs or JFR.

### 7.2. Recompilation does not always happen immediately

After deoptimization, the JVM can continue in the interpreter to collect further profiles. A method is recompiled only when eligible and worthwhile according to heuristics. If profiles keep fluctuating, the compiler may select more general code or delay compilation to avoid churn.

## 8. Performance impact when class loading or profiles change

Deoptimization is normally a state-transition cost, not necessarily a bug. However, if it occurs frequently on hot paths, it can affect:

- **Latency:** the first requests hitting a rare branch or new type may be slower due to traps, frame reconstruction, and interpreter execution.
- **CPU:** the interpreter and recompilation consume CPU; the code cache and compiler threads incur extra work.
- **Throughput:** repeated deoptimizations/recompilations can reduce time spent running in optimized code.
- **Warm-up:** the application may take longer to stabilize after new plugins, tenants, or workloads arrive.
- **Code cache:** multiple compiled method versions can raise code cache pressure in certain scenarios.

Infrequent deoptimizations are rarely concerning if the application meets latency and throughput targets. Signs warranting investigation include continuous repeated traps, compilation churn, many hot methods invalidated, or latency rising right as workloads shift.

## 9. Practical scenarios

### 9.1. A new plugin loads after the application has warmed up

An application processes payments. Initially only `CardPayment` exists; the JIT optimizes call paths based on current receiver types and/or class hierarchy. After deploying a `WalletPayment` plugin, the application loads the new class.

Possibilities:

1. If compiled code relied on CHA for a single target and the new class breaks the dependency, HotSpot can invalidate the compiled method.
2. If code used a type guard for `CardPayment`, the first `WalletPayment` call can fail the guard and hit an uncommon trap.
3. If compiled code already used general dispatch, no deoptimization may be needed.
4. If the plugin defines a separate `Payment` interface via a different loader, it may not belong to the host's hierarchy and can trigger type/linkage errors instead of a valid profile shift.

When investigating, record when the plugin loaded, the defining loaders of interfaces and implementations, compilation logs, and deoptimization events. Compare latency before and after plugin activation.

### 9.2. A rare branch becomes the common branch

An API normally processes valid requests. For hours, the fallback branch barely runs. After a data change, most requests enter the fallback.

If the JIT optimized based on the old profile, the first fallback entries can trigger uncommon traps. The profile then reflects the new ratio and subsequent compilation can reorganize the code. During the transition period, latency may increase even though the code has no logic bug.

To separate deoptimization from other system issues, compare trap/compilation counts, branch frequencies, GC pauses, I/O, and CPU load at the same timestamps.

### 9.3. Type profile becomes megamorphic

A call site initially receives one or two receiver types, and later receives many implementations. The compiler may no longer inline targets as before. New code may use more general interface dispatch. This reflects a change in workload characteristics; code changes are not necessarily required if dispatch cost remains within the performance budget.

## 10. Observing class loading, compilation, and deoptimization

### 10.1. Tracking class loading

On JDK 9 and later, unified logging can record loaded classes:

```bash
java -Xlog:class+load=info -jar app.jar
```

Logs help identify which classes loaded and their relative timing. They do not by themselves prove a class invalidated a compiled method. Cross-check class names, loaders, hierarchies, and compilation logs.

### 10.2. Tracking compilation and inlining on HotSpot

Common HotSpot diagnostic flags:

```bash
java -XX:+UnlockDiagnosticVMOptions \
     -XX:+PrintCompilation \
     -XX:+PrintInlining \
     -jar app.jar
```

- `PrintCompilation` displays compiled methods and certain compilation state changes.
- `PrintInlining` displays inline decisions and rejection reasons in many cases.

These flags can produce large logs and their formatting changes across JDKs. They are useful during controlled reproductions; do not leave them on indefinitely in high-traffic systems without assessing overhead.

### 10.3. Writing compilation logs for deep analysis

On supported HotSpot builds:

```bash
java -XX:+UnlockDiagnosticVMOptions \
     -XX:+LogCompilation \
     -XX:LogFile=jit.xml \
     -jar app.jar
```

The XML log file can be analyzed with JITWatch to inspect compilation tasks, inline decisions, uncommon traps, and related details. JITWatch is an external tool outside the JDK; log schema and details depend on HotSpot version.

### 10.4. Using JFR

On HotSpot builds supporting Java Flight Recorder:

```bash
jcmd 24680 JFR.start name=jit-change settings=profile duration=120s filename=jit-change.jfr
```

Replace the PID with the real process ID. Open the file with Java Mission Control and inspect compilation, deoptimization, class loading, and execution sample events if provided by the recording template/version. Specific events and detail levels depend on the JDK; inspect the recording's event metadata to confirm recorded events.

JFR helps align event timestamps on a timeline. However, a recording missing deoptimization events does not definitively prove zero deoptimization occurred: the recording may not have enabled that event or the runtime version may not provide it.

### 10.5. Inspecting a process with `jcmd`

```bash
jcmd -l
jcmd 24680 Compiler.queue
jcmd 24680 Compiler.codecache
jcmd 24680 VM.flags -all
```

Available diagnostic commands depend on JVM version and implementation. Use:

```bash
jcmd 24680 help
```

to list commands supported by the process. `Compiler.queue` and `Compiler.codecache` help inspect the compiler queue and code cache state; they do not replace deoptimization event logs.

## 11. Controlled experiments

The experiment's goal is to observe profile changes when a new receiver type or branch appears. Avoid `System.out.println()` inside hot loops because I/O can overwhelm JIT costs.

Example with an interface call site:

```java
interface Rule {
    int apply(int value);
}

class FastRule implements Rule {
    public int apply(int value) {
        return value + 1;
    }
}

class SpecialRule implements Rule {
    public int apply(int value) {
        return value * 10;
    }
}

public class ProfileChangeDemo {
    static int evaluate(Rule rule, int value) {
        return rule.apply(value);
    }

    public static void main(String[] args) throws Exception {
        Rule fast = new FastRule();

        long sum = 0;
        for (int i = 0; i < 2_000_000; i++) {
            sum += evaluate(fast, i);
        }

        // Load and instantiate a new implementation after warmup.
        Class<?> type = Class.forName("SpecialRule");
        Rule special = (Rule) type.getDeclaredConstructor().newInstance();

        for (int i = 0; i < 100_000; i++) {
            sum += evaluate(special, i);
        }

        System.out.println(sum);
    }
}
```

Place classes in the same class loader so `SpecialRule` implements the exact `Rule` definition used by `ProfileChangeDemo`. If running in a named package, adjust the name passed to `Class.forName()` to the fully qualified name.

This is a directional experiment, not a guarantee that every HotSpot build produces the same deoptimization sequence. The compiler may choose not to compile `evaluate()` at the highest tier, use general dispatch, or handle the new type without trapping. To improve observability, run multiple forks, keep the workload stable, and capture compilation/JFR logs.

### 11.1. Branch profile experiment

```java
public class RareBranchDemo {
    static int choose(boolean rare, int value) {
        if (rare) {
            return value * 17 + 3;
        }
        return value + 1;
    }

    public static void main(String[] args) {
        long sum = 0;

        // Warm up with the rare branch not taken.
        for (int i = 0; i < 3_000_000; i++) {
            sum += choose(false, i);
        }

        // Introduce the rare branch into the workload after warmup.
        for (int i = 0; i < 100_000; i++) {
            sum += choose(true, i);
        }

        System.out.println(sum);
    }
}
```

Monitor compilation logs and JFR to see whether the runtime deoptimizes or recompiles. Not seeing an uncommon trap is still valid behavior: the compiler may keep both branches in code or avoid speculative optimization for this example.

## 12. Distinguishing deoptimization from other phenomena

| Phenomenon | What happens | Indicators to look for |
|---|---|---|
| Deoptimization | Exits compiled code and reconstructs Java state to continue safely | JFR deoptimization events if available; uncommon traps/LogCompilation; nmethod state changes |
| Recompilation | Compiler produces a new code version based on current profile/strategy | Compilation log, compilation level, and new method entry |
| Class loading | JVM defines a new class | Class loading log, class loader, and module |
| Class unloading | Class is reclaimed when its defining loader becomes unreachable and GC supports unloading | Class unloading log, class loader statistics |
| Exception | Program throws or handles an exception under Java semantics | Exception stack trace and exception events |
| OSR (On-Stack Replacement) | Transitions a running loop from interpreter/one compilation level to other compiled code | Compilation log shows OSR entry; does not mean deoptimization |
| GC | Reclaims unreachable objects | GC log, pauses/phases, and heap metrics |

These phenomena can happen close together. For instance, class loading can invalidate code, deoptimization can follow, and then a new compilation appears. Use timestamps and method identities to reconstruct the sequence of events.

## 13. Procedure for investigating performance shifts after deploy

1. **Pinpoint timing:** record deployment time, plugin loading, data changes, and when latency/throughput shifted.
2. **Collect class loading logs:** identify new classes, defining loaders, and definition timestamps.
3. **Collect compilation logs:** identify hot methods, compilation levels, inline decisions, and `made not entrant` markers.
4. **Capture JFR:** inspect class loading, compilation, deoptimization events if present, execution samples, CPU, and allocations.
5. **Cross-check dependencies:** determine whether compiled methods relied on CHA or type profiles that changed.
6. **Inspect new profiles:** check whether receiver types, branch frequencies, and workloads still match the warmup phase.
7. **Isolate transition costs:** measure latency right after deploy versus after the runtime stabilizes.
8. **Reproduce with representative workloads:** keep JDK, flags, heap, data, and thread counts fixed; vary one factor at a time.
9. **Choose remediation:** adjust rollout/warm-up, refine call-site architecture, reduce implementation churn, or accept general dispatch if cost is reasonable.
10. **Validate with metrics:** compare p50/p95/p99, throughput, CPU, compilation activity, and deoptimization counts over matching load intervals.

Do not disable the JIT or force all methods into the interpreter simply because of a few deoptimizations. This mechanism is a normal part of an adaptive runtime; measure actual frequency and cost before changing configuration.

## 14. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Loading any new class deoptimizes the entire JVM | Only compiled code with affected dependencies needs invalidation/deoptimization |
| Slight profile changes make the JIT recompile immediately | Profiles update gradually; compiler uses heuristics and deoptimization requires specific triggers |
| A rare branch always emits an uncommon trap | The compiler can keep the branch in code or pick another strategy |
| An uncommon trap is an exception | A trap is an optimization mechanism; it can occur without throwing an exception to the application |
| Deoptimization restarts the method from the beginning | The JVM reconstructs frames and resumes at the matching bytecode state |
| `made not entrant` always means class loading broke CHA | It only marks that an entry is no longer used; other logs are needed to identify the cause |
| Deoptimization is always a performance bug | Some deoptimizations are normal; what matters is frequency and hot-path impact |
| Loading a class with the same name always alters the hierarchy | Class identity includes the defining loader; two same-named classes in different loaders are distinct types |
| Every exception in compiled code deoptimizes | Exceptions can be handled within compiled code; not every exception requires deoptimization |
| OSR and deoptimization are the same | OSR moves a running loop into compiled code; deoptimization leaves compiled code to restore Java state |

## 15. Self-check questions

1. What does the JIT use type profiles and branch profiles to optimize?
2. How do monomorphic, bimorphic, and megamorphic call sites differ?
3. What assumptions can CHA make about the target of a virtual/interface call?
4. Why does a new class invalidate only certain compiled methods rather than the entire JVM?
5. Distinguish a guard in machine code from a runtime-tracked dependency.
6. What can happen when a rare branch unexpectedly becomes a common branch?
7. How does an uncommon trap differ from an exception?
8. How does the JVM reconstruct interpreter frames and resume execution after deoptimization?
9. What does `made not entrant` tell you, and what does it not tell you?
10. How should class loading logs, compilation logs, and JFR be combined to investigate post-deploy latency increases?

## 16. Key takeaways

The JIT optimizes based on profiles and verifiable assumptions. Loading a new class can alter the class hierarchy and invalidate compiled code relying on CHA; changing receiver or branch profiles can cause guards to fail or cause a previously rare branch to execute frequently. Uncommon traps and deoptimization enable the JVM to reconstruct Java state, update profiles, and recompile when appropriate. When performance shifts after deploy, correlate class loading, compilation, deoptimization, and workload along the same timeline; do not treat every deoptimization as a bug or every class load as the root cause.
