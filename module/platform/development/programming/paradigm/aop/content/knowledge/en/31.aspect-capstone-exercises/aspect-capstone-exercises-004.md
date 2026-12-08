# Experimenting with the Difference Between Call Sites and Execution Sites

## 1. Experiment objectives

In aspect-oriented programming (**AOP**), a method can be observed from two distinct places:

- **Method-call join point**: the place where the program invokes the method, i.e., on the *caller* side.
- **Method-execution join point**: the event where a method begins executing on the *callee/target* side.

The two concepts are related yet not identical. One method may have many call sites; a single call site may reach multiple implementations via polymorphism; and indirect calls via reflection do not necessarily produce a static call site matching the target method in a pointcut selector. Moreover, not every AOP system exposes both join point kinds.

This lesson is **a structured experiment with hypotheses, runnable code, results, and analysis** to help you:

1. Draw the flow accurately from caller to target, distinguishing observation at the call end from observation at the execution end.
2. Explain differences when multiple callers invoke the same method, when an object calls its own method, and when reflection is used.
3. Understand how pointcuts, weaving/proxies, dynamic dispatch, and around advice affect experimental results.
4. Run a Java 17+ program that deterministically logs events with no external libraries.
5. Transition from manual event logging to a real AOP test with matching pointcuts, without overgeneralizing beyond the evidence.

**Scope:** general AOP, without assuming one specific framework or engine. References to AspectJ-style pointcut syntax serve as **examples of a system supporting both `call` and `execution`**, not a claim that such syntax exists in every AOP engine.

## 2. Two positions along the same path

Consider a call:

~~~java
// Illustrative snippet inside a caller method, not a standalone file.
Calculator calculator = new Calculator();
int answer = calculator.add(2, 3);
~~~

Inside the target method:

~~~java
// Illustrative snippet forming the body of a Calculator class.
public int add(int a, int b) {
    return a + b;
}
~~~

Diagram:

~~~text
Caller.main()                                 Calculator.add()
    |                                               |
    |  [CALL: site calculator.add(2,3)]             |
    +---------------------------------------------->|
                                                    | [EXECUTION: add begins running]
                                                    | return 5
    <-----------------------------------------------+
    | caller receives 5
~~~

The call point belongs to **the call expression/instruction at the caller**; the execution point belongs to **running the method body at the callee**. Many tools conceptually express these two pointcut forms as:

~~~text
call(<method signature pattern>)
execution(<method signature pattern>)
~~~

This is **conceptual notation**. Each tool supports its own join point set and syntax; a proxy mechanism that only intercepts method entry through a proxy generally does not expose call join points across arbitrary source sites.

### 2.1. Counting accurately

Do not confuse “a method has one execution join point in its definition” with “the method executes only once”. If a caller calls `Calculator.add` twice, without short-circuiting and when every call reaches the target, there will be two executions. Conversely, if two different callers both invoke `add`, there are **two call sites** (two code locations), each traversed any number of times at runtime.

Separate these three notions:

| Concept | Observation unit | Example |
| --- | --- | --- |
| **Call site location** | Statement/bytecode site holding an invocation | The line calling `add` in `callerA` |
| **Call event count** | How many times execution passes through that site | Loop calling `add` 10 times: 10 events at one site |
| **Execution event count** | How many times the real target method starts | 10 calls reaching the body of `add`: 10 executions |

Hence “call count exceeds execution count” is not always true. Advice at a call site may return early so no execution occurs; advice at execution may intercept before the target body; reflection, native code, generated code, or unwoven classes can create discrepancies between the events an engine actually observes.

## 3. Hypotheses and test cases

Use an `Engine` class with a `run(String)` method. Prepare four paths:

- **T1 — Caller A:** `callerA` invokes `engine.run("A")`.
- **T2 — Caller B:** `callerB` invokes `engine.run("B")`.
- **T3 — Self-invocation:** `Engine.selfInvoke` calls `run("self")` on the same object.
- **T4 — Reflection:** `reflective` invokes `java.lang.reflect.Method.invoke` to run `Engine.run("reflect")`.

Pre-run hypotheses:

1. T1 and T2 have two distinct call sites, yet both enter the same `Engine.run` definition.
2. T3 is an internal call. With woven bytecode at the internal call site, this call can be observed; with a proxy that only intercepts calls **through the proxy object**, direct calls on the underlying target may bypass interception.
3. T4 has a static call to **`Method.invoke`** at the caller, without a direct `engine.run("reflect")` expression there. If `Engine.run` itself is woven, its execution can still be observed. What call join points a weaver recognizes depends on the specific engine.
4. Calling `run` repeatedly increases the execution count by **the number of times the method body begins**, regardless of how many distinct call sites exist.

**Decision point:** the next section simulates boundary logging to teach how to read event data. It **does not implement AOP weaving itself**. To prove true `call`/`execution` pointcut semantics, also run the real AOP tool test in section 7.

## 4. Standalone Java 17+ experiment: explicit event recording

Save the following program as **CallExecutionLab.java**:

~~~java
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;

public class CallExecutionLab {
    private static final List<String> EVENTS = new ArrayList<>();

    static void event(String message) {
        EVENTS.add(message);
    }

    static final class Engine {
        void run(String value) {
            event("EXEC Engine.run(" + value + ")");
        }

        void selfInvoke() {
            event("EXEC Engine.selfInvoke");
            event("CALL Engine.selfInvoke -> run");
            run("self");
        }
    }

    static void callerA(Engine engine) {
        event("CALL callerA -> Engine.run");
        engine.run("A");
    }

    static void callerB(Engine engine) {
        event("CALL callerB -> Engine.run");
        engine.run("B");
    }

    static void reflective(Engine engine) throws Exception {
        Method method = Engine.class.getDeclaredMethod("run", String.class);
        event("CALL reflective -> Method.invoke");
        method.invoke(engine, "reflect");
    }

    public static void main(String[] args) throws Exception {
        Engine engine = new Engine();
        callerA(engine);
        callerB(engine);
        engine.selfInvoke();
        reflective(engine);
        EVENTS.forEach(System.out::println);
    }
}
~~~

Run from the file's directory with **JDK 17 or later**:

~~~bash
javac CallExecutionLab.java
java CallExecutionLab
~~~

If using a newer compiler and needing to verify Java 17 syntax/source APIs:

~~~bash
javac --release 17 CallExecutionLab.java
java CallExecutionLab
~~~

**Verified actual stdout** when compiled with `javac 24.0.2` using `--release 17` and run on JDK 24.0.2:

~~~text
CALL callerA -> Engine.run
EXEC Engine.run(A)
CALL callerB -> Engine.run
EXEC Engine.run(B)
EXEC Engine.selfInvoke
CALL Engine.selfInvoke -> run
EXEC Engine.run(self)
CALL reflective -> Method.invoke
EXEC Engine.run(reflect)
~~~

### 4.1. Explaining the order of each event

**T1 — Caller A**

~~~text
CALL callerA -> Engine.run
EXEC Engine.run(A)
~~~

Inside `callerA`, the program records a `CALL` event **immediately before** `engine.run`. Once control enters `Engine.run`, the method records `EXEC`. The recording points are two distinct source locations on opposite sides of the call boundary.

**T2 — Caller B**

~~~text
CALL callerB -> Engine.run
EXEC Engine.run(B)
~~~

A different call site still reaches the same `run` body. Observing only the execution end without passing caller information shows two runs of `Engine.run` with different arguments. Observing only the call site reveals where each invocation originated.

**T3 — Call from the same object**

~~~text
EXEC Engine.selfInvoke
CALL Engine.selfInvoke -> run
EXEC Engine.run(self)
~~~

`Engine.selfInvoke` executes, then calls `run` on the current object. Because the example inserts logs directly in the method body and before the internal call statement, both markers appear. **Never use this output to claim that any arbitrary AOP proxy intercepts self-invocation**: the markers here were written manually in source.

**T4 — Call via reflection**

~~~text
CALL reflective -> Method.invoke
EXEC Engine.run(reflect)
~~~

The caller **invokes `Method.invoke`**, while the target method is triggered indirectly. In the example, the `EXEC` marker inside `run` always prints when `run` executes, regardless of caller. Yet the `CALL` marker shows what Java code directly calls at the caller site: `Method.invoke`. This illustrates why a `call Engine.run` pointcut based on static call sites may miss such indirect invocations.

### 4.2. Strengths and limitations of the experiment

The program proves the control path and ordering of **manually placed markers**. It does not prove which join point kinds an AOP engine supports, whether pointcuts match accurately, or whether bytecode invocations inside reflection/runtime are visible. To test those, use a tool with documented `call`/`execution` support (see section 7) and repeat the same four cases.

Placing a `CALL` marker **before** the call statement has one subtlety: if evaluating the receiver or arguments throws before the invocation actually happens, a manually placed log could emit `CALL` even though an engine pointcut would not enter the call join point yet. Thus the markers here serve as a teaching model, not an exact bytecode measurement.

## 5. Prediction and verification table

From section 4 data, construct the table:

| Path | Caller-side marker | Target-side marker | Takeaway |
| --- | --- | --- | --- |
| callerA → run | CALL callerA → Engine.run | EXEC Engine.run(A) | Caller A has its own invocation site |
| callerB → run | CALL callerB → Engine.run | EXEC Engine.run(B) | One method definition can have many call sites |
| selfInvoke → run | CALL Engine.selfInvoke → run | EXEC Engine.run(self) | Internal call still executes target; proxies may bypass interception |
| Method.invoke → run | CALL reflective → Method.invoke | EXEC Engine.run(reflect) | Indirect call and target execution lie in different contexts |

In this run there are **four entries into `Engine.run`**, yet only **three direct `CALL` markers to `run`** placed in source (A, B, selfInvoke); the fourth is `CALL` to `Method.invoke`. Do not turn this count into a rule that “an AOP call pointcut runs only three times” without testing on a real weaving engine.

**Verification check you can run:** label each printed line as **call-side** or **execution-side**, then pair them across T1–T4. Each caller-target pair can be examined separately to compare error-catching responsibilities, pointcut selection, and timing.

## 6. How `call` and `execution` differ in pointcut conditions

### 6.1. `call` pointcuts emphasize the calling context

In a system supporting method-call join points, the selector can intervene right at the call site. This helps when you care about:

- **Who called the API?** For instance, applying a policy only to call sites in a specific package.
- **From which region was the call issued?** Distinguishing internal library code from external callers.
- **Must it be intercepted before entering the target?** An around advice at the call site can skip the call when the contract permits.
- **Attachment point in built code:** to see `call` join points at callers, the engine typically must inspect or weave the classes containing those call sites.

Do not confuse a “call pointcut” with “the caller's entire call stack”; a join point is a **specific event**, not every frame along the path.

### 6.2. `execution` pointcuts emphasize the executed method

In a system supporting method-execution join points, the selector acts on the target method as it enters execution, which helps to:

- Observe **every call path** reaching the woven implementation, even across many callers.
- Tie policies to the operation of the method itself rather than individual call sites.
- Collect target, call, method-body timing, and return/throw details per engine semantics.
- Reduce the need to weave every caller when the engine supports weaving target classes within configured scope.

Distinguish **entry into an execution join point** from **the method body actually running**. An around advice on execution can alter or skip continuation of the method body; an execution advice event may then be observed even though the real body never ran. To prove the body ran, place a log or counter **directly inside the target**.

### 6.3. Conditional comparison table

| Comparison axis | Call join point | Execution join point |
| --- | --- | --- |
| Conceptual site | Where code calls the method | Where the method begins running |
| Prominent context | Caller and call site | Callee/target and method body |
| Multiple callers, same target | Potentially many call sites | One target definition |
| Reflection | Does not assume a static call site to target | Can see target execution if target is woven |
| Self-invocation in same object | Can have a call join point at internal site if woven | Execution can be intercepted if method body is woven |
| Object-wrapping proxy only | Does not represent all call sites | Closer to intercepting calls via proxy, yet still not general execution weaving |
| Required instrumentation scope | Code containing matching call sites | Code containing matching target methods |

This is a **conceptual model comparison**, not a capability guarantee for every runtime. An AOP system offering only proxy-based interception may not expose `call` join points for independent selection.

## 7. Extending to a real AOP test with `call`/`execution` pointcuts

To verify true join points, you need an **engine supporting both method-call and method-execution pointcuts**. The following example uses **AspectJ** pointcut syntax as one experimental choice, without requiring learners to adopt this engine for all projects.

Distinguish two levels of evidence:

1. **Java experiment in section 4:** standalone program with verified stdout; markers placed manually.
2. **Engine experiment in section 7:** requires installing and running a compiler/weaver and runtime compatible with your JDK; exact stdout and frames depend on engine weaving/configuration. The code below is **a three-file engine input set**—the `.aj` file cannot be compiled by ordinary `javac`.

### 7.1. WorkUnit.java

~~~java
public class WorkUnit {
    public void execute(String label) {
        System.out.println("BODY " + label);
    }

    public void callSelf() {
        execute("self");
    }
}
~~~

### 7.2. Client.java

~~~java
public class Client {
    public static void main(String[] args) {
        WorkUnit unit = new WorkUnit();
        unit.execute("external");
        unit.callSelf();
    }
}
~~~

### 7.3. ObserveJoinPoints.aj

~~~java
public aspect ObserveJoinPoints {
    before(): call(void WorkUnit.execute(String)) {
        System.out.println("CALL " + thisJoinPointStaticPart.getSourceLocation());
    }

    before(): execution(void WorkUnit.execute(String)) {
        System.out.println("EXEC " + thisJoinPoint.getArgs()[0]);
    }
}
~~~

This uses **AspectJ-style `.aj`** syntax; it requires a compiler/weaver supporting the aspect language, plus compatible classpath/runtime configuration. `SOURCE LOCATION` output can vary across environments due to paths and debug info; never hardcode that verbatim string in assertions.

**What to observe when all relevant classes are properly woven:**

- For `unit.execute("external")` in `Client`: expect **CALL in `Client`** and **EXEC of `WorkUnit.execute`**, in addition to `BODY`.
- For `execute("self")` in `WorkUnit.callSelf`: expect **CALL in `WorkUnit.callSelf`** and **EXEC of `WorkUnit.execute`**, in addition to `BODY`.
- If only `WorkUnit` is woven while `Client` is not per engine rules, **call sites in `Client` may lack `call` advice**, while `execution` advice in `WorkUnit` can still run.
- If only a `call` pointcut is selected, do not assume it observes all indirect paths into `WorkUnit`. If an `execution` pointcut is selected, verify the target class itself was woven.

A sound experimental workflow is to use an installed AspectJ toolkit following the official documentation for your version, compile all three files with the `.aj`-capable compiler, verify **weaving logs for both `Client` and `WorkUnit`**, and run **the woven artifact** with a compatible runtime. Because compiler version, classpath, and weaving mode depend on local setup, this section omits a single command line assumed to work identically on every machine.

### 7.4. Note on advice ordering

When both advice apply to a call, `CALL` and `EXEC` sit at **two different boundaries**. On a normal path, `call` advice on the caller side runs before entering the method, followed by `execution` advice upon reaching the target. However, an around advice may skip `proceed`, return early, or throw; thus in real cases never assume `CALL`/`EXEC` pairs always appear one-to-one.

With multiple aspects, precedence policies and before/after/around ordering also affect print order. To draw conclusions, inspect an **event trace tagged with join point and advice**, rather than merely counting the words `CALL` and `EXEC` at program exit.

## 8. Advanced test: polymorphism and static vs. dynamic types

Consider the snippet:

~~~java
interface Processor {
    void process();
}

final class FastProcessor implements Processor {
    @Override
    public void process() {
        System.out.println("FAST");
    }
}

// Inside a caller method:
Processor service = new FastProcessor();
service.process();
~~~

At the call site, the declared variable type is `Processor`, while the actual runtime object is `FastProcessor`. Execution takes place in `FastProcessor.process()` after dynamic dispatch. A pointcut matching the **static signature at the call site** and a pointcut matching **actual method execution** can match differently depending on pointcut language, matching rules, and engine.

Check:
- Which signature does the compiler/weaver record when matching `call`?
- Does `execution` advice match the interface, the implementing class, or both per the pointcut?
- Could the runtime target object be a subclass or another implementation?
- Do bridge methods, default methods, or overrides generate extra intermediate methods?

Do not treat “`call` sees only the interface, `execution` always sees the implementation” as an absolute rule across all AOP frameworks. Use **the exact engine** to print join point metadata and compare signature, declaring type, and runtime target.

## 9. Advanced test: self-invocation

There is a prominent difference between instrumentation via weaving and interception via proxies.

### 9.1. Weaving at call sites or method bodies

If code inside `WorkUnit.callSelf()` is woven, a `call` join point at `execute("self")` can receive matching advice. If `WorkUnit.execute()` is woven for an `execution` pointcut, every entry into that method—including internal calls—can trigger `execution` advice.

The woven join point set still depends on matching rules, class scope, and configuration. There is no guarantee that “every self-call is intercepted” merely because a weaver is enabled.

### 9.2. Interception via proxy

A proxy typically operates when callers go **through the proxy object**. When the target calls `this.execute()` or invokes another method directly on the target instance itself, that path can stay inside the target without re-entering the proxy. Hence advice attached only to the proxy can run on external calls yet disappear on self-calls.

Scenario to test:

~~~text
externalCaller --> proxy --> target.callSelf()
                            |
                            +--> this.execute() --> target.execute()
                                 (may bypass the proxy)
~~~

If you test with a proxy yet call the raw target directly from `main`, you bypass the interceptor yourself. Experiments must record which reference the caller holds: proxy or raw target.

## 10. Advanced test: reflection, method handles, and generated code

In Java, `Method.invoke` calls a method via reflection:

~~~java
// Illustrative snippet inside a method holding WorkUnit unit.
java.lang.reflect.Method method =
        WorkUnit.class.getMethod("execute", String.class);
method.invoke(unit, "via-reflection");
~~~

In caller source code, the direct invocation is **`method.invoke(...)`**, not **`unit.execute(...)`**. If an engine relies on weaving static call sites, do not assume it transforms reflection calls into `call` join points for `WorkUnit.execute`. However, if the body of `WorkUnit.execute` is woven for `execution`, running through reflection can still trigger advice when the real target method starts.

Similarly, dynamically generated code, method handles, JNI, bytecode generators, and separate class loaders can create non-standard call paths. Separate:

- **Code actually running at the caller**: which instructions/call sites are visible?
- **Method ultimately executed**: which target receives control?
- **Instrumentation/weaving scope**: which bytecode was actually processed by the engine?
- **Logs and exceptions**: are traces coming from caller, target, proxy, or generated code?

If a join point kind is not observed, the cause may be engine capability, instrumentation configuration, or a non-matching control path rather than AOP being “broken”.

## 11. Advice can break the one-call, one-execution relationship

Not every call produces exactly one target body execution. Key cases:

| Case | At call end | At execution end | Why test it |
| --- | --- | --- | --- |
| Normal call | One call event per traversal of instrumented call site | One execution if target entered normally | Baseline |
| Around at `call` returning early | Call advice runs | Target is never entered | Intentional caching or authorization |
| Around at `call` calling `proceed` twice | One entry into call advice | Target may execute twice | Retry / side effects |
| Around at `execution` returning early | Call may still be observed | Execution advice runs, target body may not | Distinguish advice entry from body entry |
| Target throws exception | Call occurred | Target ran then threw | Failed outcome is still an execution |
| Multiple callers | Different call sites | Same method entered multiple times | Do not count call sites as invocations |
| Reflection | Caller directly invokes reflection API | Target may still execute | Join point selection mechanics differ |

**Reasoning example:** if an around advice on the `call` side hits a cache and returns without `proceed`, you may observe a **call event** and **zero target executions**. That may be intended behavior. Yet if logging advice prints “method executed” upon `call` entry, metrics will be wrong.

In measurements:
- **Logical call count** does not always equal **attempt count**.
- **Advice trigger count** does not always equal **actual target body run count**.
- **Number of call site locations** is a structural metric, not a runtime execution counter.

When verifying, place one counter at the very start of **the target method body** and another counter per advice/event. Those two counters reveal precisely where discrepancies occur.

## 12. Pointcuts by caller location vs. by target

One benefit of distinguishing `call` and `execution` is intentional pointcut design.

### 12.1. Wanting to observe callers

Example: tracking calls from external modules into an API. If the engine supports `call` join points and lexical/`within`/`withincode` scoping, you can select call sites in a specific caller package or class.

The catch is that if caller modules are outside weaving scope, `call` advice there will not appear. Thus **relying on `call` pointcuts may require instrumenting consumers**; placing an aspect only on the target library does not automatically weave callers.

### 12.2. Wanting to observe every target entry

Example: counting how many times an implementation handles work regardless of caller module. If the engine supports `execution` join points, instrumenting the target method is usually more natural. Still, define the woven target class set accurately and note that `execution` advice can skip the method body.

### 12.3. Wanting to observe policy at a proxy boundary

If an AOP tool supports only proxy interception, state explicitly that **calls through the proxy** are the unit of observation. Do not label metrics “all method calls in the JVM” or equate them with woven `call` pointcuts. A proxy interceptor can inspect `Method`/args/target, yet that alone does not make it call-site weaving.

### 12.4. Avoiding overly broad pointcuts

A `call` pointcut matching logging code's own calls can trigger reentrancy or recursion. An overly broad `execution` pointcut can slow down helpers or alter unintended code.

Design **positive and negative cases**: a method that must match and one that must never match. Document the scoping rationale and verify with real traces.

## 13. Reading stack traces during experiments

Stack traces also help trace execution paths, though they should not be treated as a list of all AOP join points:

~~~text
Caller.callerA(...)
  --> Engine.run(...)
      --> error thrown
~~~

When an exception is created in `Engine.run`, the stack trace typically shows the target method near the top and the caller below it. With proxies, reflection, or weavers, intermediate frames or generated methods may appear. Conversely, advice woven directly into bytecode may **have no separate stack frame**.

Distinguish:

- **Current call stack** at capture time.
- **Stack trace captured inside a `Throwable`** when the error was constructed, which can contain frames already unwound from the current stack.
- **Call/execution events** emitted by advice or instrumentation: a timeline of events, not necessarily equivalent to one stack snapshot.

A target exception caught by advice to return a fallback can leave an `execution` event without any exception reaching the caller. If `call`-site advice throws before `proceed`, no target `execution` event may occur. Combine traces, event logs, attempt counts, and final outcomes.

## 14. Designing controlled experiments

To reach solid conclusions, execute a controlled matrix rather than a single run:

| Run | Condition varied | Held constant | Evidence to collect |
| --- | --- | --- | --- |
| A | Direct call from `callerA` | Same target, same input | Call marker and execution marker |
| B | Call from `callerB` | Same target implementation | Distinguish call sites |
| C | Call from target itself | Same `run` method | Presence of self-call |
| D | Call via reflection | Same `run` method | Caller calls `Method.invoke` while target still enters method |
| E | Enable only `call` advice in real engine | Same code and recorded weave scope | Which sites match? |
| F | Enable only `execution` advice | Same code and recorded weave scope | Which targets are actually instrumented? |
| G | Enable both advice types | Same code, same input | Event order, counts, exceptions |
| H | Around `call` blocks or retries (if permitted) | Same target | Call advice count vs. target-body count |
| I | Change caller weaving scope | Target unchanged | How call sites appear/disappear |

**In each run, vary only one factor** and record:
- JDK/AOP engine version, compiler/weaver, build flags.
- Which classes were woven; which were proxy-generated; whether callers go through proxies.
- Source file, method, thread, logical request ID, attempt ID.
- Actual results and exceptions, target-body counter, logs from `call`/`execution` advice.
- Execution command and expected/observed output.

If results deviate from predictions, first verify that the method was actually called and the engine instrumented the right bytecode. A missing event does not automatically prove a business-logic bug.

## 15. Common mistakes when analyzing the two join point kinds

1. **Calling a call site every execution:** one call site can run 100 times, and one method can have 100 callers. Always count sites and events separately.
2. **Thinking proxy interception is a full `call` pointcut:** proxies typically see only calls passing through the proxy, without weaving callers.
3. **Ignoring self-invocation:** external tests pass while internal calls bypass proxies; with weaving, results still depend on instrumentation scope.
4. **Using reflection and expecting a static call to target:** caller code invokes the reflection API. Distinguish the path reaching the target from the bytecode call site.
5. **Assuming missing `EXEC` means the target did nothing:** advice or logging may be missing due to configuration; use a target-body counter and real traces.
6. **Assuming seeing `execution` advice means the body ran:** around advice can skip `proceed`. Use a body-entry marker to prove it.
7. **Ignoring dynamic dispatch:** call signatures and execution implementations can match differently across interfaces, inheritance, and overrides.
8. **Not recording weave scope:** caller classes may be unwoven even when target classes are woven, causing caller `call` advice to disappear.
9. **Confusing event timelines with stack snapshots:** one stack trace does not capture the complete history of `call`/`execution` advice.
10. **Counting executions from logs instead of the target:** retries, caches, fallbacks, or logger errors cause log counts to diverge from actual executions.
11. **Relying on file order to infer advice order:** precedence must be configured and verified on the actual engine.
12. **Toggling multiple variables at once:** destroys any basis for concluding which change caused or eliminated a difference.

## 16. Practice exercises with clear grading criteria

### Exercise A — Looping over a single call site

In `main` of `CallExecutionLab`, add a loop calling `callerA(engine)` three times. Before running, predict how many new `CALL callerA` and `EXEC Engine.run(A)` lines will appear. After running, explain the difference between **increased log line count** and **number of call statement locations in source**.

**Criteria:** three calls to `callerA` produce three additional event pairs; the call site in `callerA` remains a single code location.

### Exercise B — Creating two implementations

Replace `Engine` with a `Worker` interface having two implementations; have one caller hold a `Worker` reference and assign each implementation in turn. Place markers in both method bodies. Predict whether the caller's call site changes, and which implementation receives `execution`.

**Criteria:** distinguish reference declared type, runtime dispatch, and actual execution site.

### Exercise C — Creating indirect calls

Write a helper using `Method.invoke` or `MethodHandle` to invoke `Engine.run`. Record markers at the helper call, at the invocation API, and inside the target body. Compare with direct `callerA`.

**Criteria:** never label a bytecode site calling `Method.invoke` as `CALL Engine.run`; make claims about AOP `call` pointcuts only after testing on an AOP engine.

### Exercise D — Comparing weaving and proxies

On an AOP engine supporting `call`/`execution` weaving, run the same target with both advice and log join point signature, source location, and thread. If possible, also run proxy interception to compare self-invocation.

**Criteria:** state engine/version, woven classes, proxy path, actually observed events, and bounds of conclusions.

### Exercise E — Around short-circuiting before the target

Create an `around` advice on a `call` join point that returns a cached result without `proceed`. Place a counter in the target. Call twice with cached/uncached inputs and compare `call` advice, `execution` advice, and target-body counts.

**Criteria:** distinguish intentional short-circuiting from “missing execution due to misconfiguration”, while never accepting cache entries violating the contract.

## 17. Pre-conclusion checklist

- [ ] Know whether I am comparing **call site locations**, **call event counts**, or **method execution counts**.
- [ ] Can distinguish caller and callee, plus where each side records events.
- [ ] Tested at least two callers, one self-call, and one indirect call.
- [ ] Know whether evidence comes from manual Java markers or a real AOP engine's join points; never equate the two.
- [ ] Verified proxy/weaving mechanism, engine version, instrumented class set, and pointcut.
- [ ] Understand that around advice can skip or repeat `proceed`.
- [ ] Considered polymorphism, reflection, exceptions, internal calls, and generated code where relevant.
- [ ] Captured exact stdout/event trace or assertions alongside actual target run counts.
- [ ] Included both must-match and must-not-match tests, varying one condition per run.
- [ ] Every conclusion speaks only about the mechanism, engine, and scenarios verified.

**Experimental takeaway:** the call point answers **“where was the call made, and by whom?”**, whereas the execution point answers **“which method is being entered for execution?”**. They are related yet non-interchangeable. Separating call-site events, target-body events, and interception events explains multiple callers, self-calls, reflection, polymorphism, retries, and short-circuiting cleanly—without wrongly blaming AOP when a marker does not appear.