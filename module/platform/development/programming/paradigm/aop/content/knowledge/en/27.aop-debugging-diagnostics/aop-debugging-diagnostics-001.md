# Confirming an Aspect Is Configured and Loaded in AOP

## 1. Why Checking That an Aspect File Exists Is Not Enough

In Aspect-Oriented Programming (AOP), an **aspect** modularizes a cross-cutting concern such as logging, timing, tracing, access control, or error monitoring. A **pointcut** selects the **join points** where the aspect should intervene; **advice** is the logic executed at those points. Depending on the AOP model, the application mechanism can be weaving, an interceptor, a proxy, a decorator, or another form of instrumentation.

When an expected log statement does not appear, many people immediately conclude that the pointcut is wrong. However, an aspect may **never have been registered, loaded, or attached to the program**. Conversely, an aspect may have loaded successfully while still having **no matching join points**, or calls may pass through an uninstrumented path.

Therefore, at least four layers of evidence must be distinguished:

1. **Declared/configured**: the program has information indicating that the aspect should be applied.
2. **Discovered and loaded/initialized**: the aspect code or the object containing the advice has been recognized by the runtime/build pipeline and is ready to operate.
3. **Bound to the right execution points**: weaving, a proxy, or an interceptor chain is actually present at the join point to be observed.
4. **Activated in a concrete execution**: the execution point occurs, the pointcut/runtime conditions are satisfied, and the advice runs according to policy.

One must not infer from level 1 that level 4 is definitely true. Similarly, a missing log **is not enough** to conclude that the aspect was not loaded: the log may be filtered, the sink may be broken, a conditional branch may not be satisfied, or the operation may not have passed through the join point.

The ultimate goal is not "seeing the aspect name in the configuration" but having **verifiable evidence from configuration to actual behavior**.

## 2. Diagnostic Vocabulary

**Aspect:** a module that defines a concern, pointcuts, and advice or related rules. Some AOP implementations instantiate an aspect object at runtime; others weave advice logic into bytecode ahead of time. Therefore, "loaded an aspect instance" is not a universal check.

**Join point:** a point where the AOP mechanism can observe or intervene, such as a method call or method execution depending on the join point model.

**Pointcut:** an expression/rule that selects join points. It may contain static conditions on methods/types and dynamic conditions on arguments, objects, or control flow.

**Advice:** behavior that runs before, after, or around a join point, and can control target execution according to its contract.

**Weaving:** the operation of attaching an aspect to a program. Weaving can happen at compile time, on existing bytecode, at class load time, or via suitable instrumentation mechanisms. Not all AOP uses bytecode weaving.

**Proxy/interceptor:** an intermediary layer or callback chain controlling calls that pass through a representative object. If a caller invokes the target directly, the call may bypass the proxy.

**Activation:** a concrete execution run that causes the advice to execute. To confirm activation, you need an invocation and independent evidence such as an advice counter, a test-only marker, or an observable outcome.

**Coverage:** the scope of point types, classes, methods, call sites, and entry paths actually protected. A single advice run **does not prove** that the entire application has complete coverage.

## 3. Verification Chain from Intent to Behavior

~~~text
Aspect is declared
         |
         v
Configuration / registration is read
         |
         v
Aspect is recognized and ready
         |
         v
Target/join point is within instrumentation scope
         |
         v
Pointcut matches (and dynamic conditions hold)
         |
         v
Caller passes through the right boundary
         |
         v
Advice actually runs
         |
         v
Errors/return values/side effects still conform to policy
~~~

Each arrow is an independently testable assumption. Do not jump from "there is an annotation/config file" to "the advice definitely runs" without verifying the links in between.

Verification table:

| Level | Question | Suitable Evidence |
| --- | --- | --- |
| Declaration | Is there a rule selecting the aspect in config/build? | Correct configuration source and build artifact |
| Registration | Has the manager registered the aspect/interceptor? | Runtime metadata or registration list |
| Load/initialization | Can the runtime use the aspect code? | Lifecycle diagnostics, load logs, or instance inspection when applicable |
| Instrumentation | Is the target/call site woven/wrapped? | Weave report, bytecode/proxy chain inspection, or appropriate tooling |
| Pointcut | Do the signature and conditions match? | Match diagnostics, test invoking the exact method/context |
| Invocation | Does the caller actually pass through the instrumented point? | Test-only trace or invocation spy |
| Activation | How many times and when did the advice run? | Counter/marker from inside the advice itself |
| Outcome | Does the advice preserve/alter the result according to policy? | Assertions on return value, exception, and side effects |

A program can pass the early steps and fail the final step, or conversely a log may accidentally appear from manual code while the aspect has not actually activated. Evidence must be **tied to the exact AOP mechanism**.

## 4. Step 1 — Identify the Effective Configuration, Not Just Configuration on Disk

"Configured" means that the configuration **is actually used by the current build or runtime**. Common mistakes include:

- The config file exists in the source tree but is not packaged into the final artifact.
- A profile or environment variable disables instrumentation.
- Conditions allowing aspect loading are enabled only in development and disabled in production.
- The build changed, but the application is running stale bytecode/artifacts.
- Two configurations share the same name, and the newer one is not selected.
- A module/plug-in containing the aspect is not on the classpath/module path.
- Load-time agent configuration is not passed to the right process.
- Aspect registration executes too late: some objects/call sites were already created before the interceptor was installed.

Questions to answer:

1. **Which process** is being diagnosed, and which artifact/build is it running?
2. **Which aspects** are selected in the **effective configuration**?
3. **Who reads the configuration**: the build tool, class loader, agent, application container, or self-registering interceptor code?
4. **When** is the configuration read—before or after targets are compiled/created/loaded?
5. Is there any feature toggle, environment condition, or predicate preventing the aspect from registering?

When using runtime configuration, emit a **controlled diagnostic summary**: component name, config version, instrumentation type, list of target patterns, and enabled/disabled status. There is no need to dump secrets/tokens or entire sensitive configs to prove the aspect was selected.

## 5. Step 2 — Distinguish "Created/Loaded" from "Woven into Target"

A common confusion is treating the execution of an aspect class constructor or static initializer as proof that the aspect works at every join point. That only proves the code was loaded/initialized along that path; it **does not prove** that the pointcut matches or that target methods are instrumented.

Conversely, in some static weaving mechanisms, advice logic may be embedded into bytecode without managing an aspect instance like a regular object. Therefore, "must find a bean/instance named X" should not be treated as a universal rule for AOP.

### In an Interceptor or Proxy Model

Evidence may include:

- The interceptor/advice registration is present in the chain.
- The object used by the caller is actually the proxy/decorator object.
- The invocation handler points to the right target and chain.
- The object is constructed via the proper composition root/factory rather than instantiated directly via constructor.
- The registration has the right version, pointcut, or interceptor order.

### In a Weaving Model

Evidence may include:

- Compiler/weaver report on which classes and join points were woven.
- The actual class/jar or artifact already contains the woven output.
- The agent/class loader is enabled on the exact process for load-time weaving.
- Target classes were loaded after instrumentation was set up if required by the mechanism.
- The actually executed code is the woven bytecode rather than an unwoven duplicate.

**A successfully loaded class is different from a woven class.** Both states can be true simultaneously, only one may be true, or their meaning may vary depending on the model.

## 6. Step 3 — Match the Pointcut and Identify the Right Join Point Kind

Only after registration and instrumentation are verified should you investigate **selection** when advice still does not run:

- Do the class, package, module, or method names differ from the pattern?
- Did the method signature gain overloads, change return type, or change parameters?
- Does the pointcut select **method call** or **method execution**?
- Is that join point kind supported by the runtime?
- Does the method belong to an instrumented class or was it loaded by a different class loader?
- Do annotation conditions have the right retention and placement?
- Are argument, object identity, or dynamic control-flow conditions satisfied?
- Are there exclusion conditions or negated pointcuts causing a mismatch?
- Is the aspect short-circuited by precedence or another around advice before reaching the inner part?

For example, a pointcut expression in a concrete AOP language might select method execution:

~~~java
// Code illustrating the concept of a pointcut language; not standalone Java.
execution(* ReportService.export(..))
~~~

**General takeaway:** distinguish "aspect configuration is loaded" from "the expression selects the right point." The syntax above merely illustrates one pointcut language and should not be treated as a mandatory standard across all AOP technologies.

### Call and Execution Can Produce Different Results

~~~text
CallerA ----- call site A ----+
                             |
CallerB ----- call site B ---> Target.process()
                             ^ method execution
~~~

A mechanism that instruments call sites only applies at instrumented callers. A mechanism that instruments method execution can observe the method body regardless of the specific caller, provided the body is instrumented. Therefore, check the **actual caller path** when diagnosing, not just the method name.

A self-call within the same object may bypass proxy-based interception while still going through method-execution weaving. Do not conclude "AOP always skips internal calls" or "AOP always intercepts internal calls" without knowing the mechanism in use.

## 7. Step 4 — Create a Minimal Probe with Independently Observable Results

The most reliable way to confirm advice works is to create a **targeted test**:

1. Choose a small, deterministic method/operation with no dangerous side effects.
2. Ensure the test calls the exact object or artifact that should be instrumented.
3. Enable a marker in the advice itself for the test environment, or count how many times the advice executes.
4. Invoke the method exactly once through the path under test.
5. Assert that the business outcome remains correct and that the advice ran the exact expected number of times.
6. Include a **negative control**: invoke an uninstrumented path (if allowed) to see the marker does not appear, or disable registration in a test.
7. If there are multiple advices, check ordering and interaction; one `before` running does not mean `around`/`after` are also correct.

Separate three signals:

- **Target ran**: only proves the business method was called.
- **Advice marker ran**: proves a specific advice was activated.
- **Business outcome correct**: proves adding advice did not corrupt return/exception behavior in the test case.

A marker placed outside the advice—for example, the handler manually logging "ABOUT TO CALL"—is **not** proof that the advice ran.

### Do Not Rely on Production Logging as the Sole Source

If the log sink is disabled, filtered, or failing, the advice may have run without the log line appearing. Conversely, a log line might be printed manually from a handler unrelated to the aspect. In tests, prefer counters/spies placed directly in the advice with explicit assertions. In production, dedicated diagnostic events/metrics can be used in accordance with security and system load policies.

## 8. Runnable Java 17+ Example: Proving Registration and Interception

The following example requires no external AOP library. It uses a Java dynamic proxy to **illustrate an invocation interception mechanism**, clearly showing the layers of evidence. Java dynamic proxy is an **illustrative vehicle**, not the full definition of AOP or a replacement for all weaving capabilities.

Goals:

- Have a handler acting as advice around method invocation.
- When the caller uses the proxy object, the handler runs.
- When the caller holds the target object and invokes it directly, the handler **does not run**.
- When the target calls another method on the same instance, the internal call does not automatically pass through the outer proxy.
- Still verify the return value of each call and the target execution count.

Create the file **AspectActivationDemo.java**:

~~~java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class AspectActivationDemo {
    interface Work {
        String run(String input);
        String internal();
    }

    static final class WorkImpl implements Work {
        int runs = 0;

        @Override
        public String run(String input) {
            runs++;
            System.out.println("TARGET run " + input);
            return "OK:" + input;
        }

        @Override
        public String internal() {
            System.out.println("TARGET internal");
            return run("inner");
        }
    }

    static final class TraceHandler implements InvocationHandler {
        private final Work target;
        int adviceCalls = 0;

        TraceHandler(Work target) {
            this.target = target;
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws Throwable {
            adviceCalls++;
            System.out.println("ADVICE before " + method.getName());
            try {
                Object result = method.invoke(target, args);
                System.out.println("ADVICE after " + method.getName());
                return result;
            } catch (InvocationTargetException ex) {
                throw ex.getCause();
            }
        }
    }

    public static void main(String[] args) {
        WorkImpl target = new WorkImpl();
        TraceHandler handler = new TraceHandler(target);

        Work proxy = (Work) Proxy.newProxyInstance(
                Work.class.getClassLoader(),
                new Class<?>[] { Work.class },
                handler);

        System.out.println("PROXY " + Proxy.isProxyClass(proxy.getClass()));
        System.out.println("RESULT outer=" + proxy.run("outer"));
        System.out.println("RESULT internal=" + proxy.internal());
        System.out.println("RESULT direct=" + target.run("direct"));
        System.out.println("ADVICE_CALLS " + handler.adviceCalls);
        System.out.println("TARGET_RUNS " + target.runs);

        if (handler.adviceCalls != 2 || target.runs != 3) {
            throw new AssertionError("Unexpected interception coverage");
        }
    }
}
~~~

Compile and run on JDK 17+:

~~~bash
javac AspectActivationDemo.java
java AspectActivationDemo
~~~

Expected output (deterministic for this program):

~~~text
PROXY true
ADVICE before run
TARGET run outer
ADVICE after run
RESULT outer=OK:outer
ADVICE before internal
TARGET internal
TARGET run inner
ADVICE after internal
RESULT internal=OK:inner
TARGET run direct
RESULT direct=OK:direct
ADVICE_CALLS 2
TARGET_RUNS 3
~~~

### Explaining Why the Two Counters Differ

- The proxy object is created and the caller uses it through the `Work` interface; the line `PROXY true` confirms the proxy class was created.
- `proxy.run("outer")` goes through `InvocationHandler`: `adviceCalls` increments once; `target.run` also increments once.
- `proxy.internal()` goes through `InvocationHandler` again, so `adviceCalls` increments to two.
- The body of `target.internal()` calls `run("inner")` **on the target object itself**, not through the proxy; therefore no `ADVICE before run` line appears at this step.
- `target.run("direct")` is called directly on `target`, also bypassing the proxy.
- In total, there are **two interceptor invocations** and **three executions of the target's `run` method** (`outer`, `inner`, `direct`).

This illustrates the difference between:

1. Registration/creation of the proxy.
2. The caller using the proxy at the right boundary.
3. The advice actually activating.
4. Coverage not including direct calls or self-calls.

**Limitations of the example:** Java dynamic proxy intercepts calls through the interfaces implemented by the proxy; it does not add method-execution weaving to target bytecode, does not intercept all field accesses, and is not a full-featured AOP engine. With a different instrumentation mechanism, self-invocation may behave differently. Do not directly generalize the example's conclusions into a universal rule for all AOP.

## 9. How Much Is "Loaded" Evidence Worth?

Diagnostic signals can be ranked by strength:

| Evidence | Valid Conclusion | Insufficient to Prove |
| --- | --- | --- |
| Aspect file/annotation exists in source | Declared in source | Runtime uses that exact file |
| Effective config mentions aspect | Runtime/build is instructed to apply aspect | Aspect has instrumented targets |
| Aspect class loaded by class loader | Class is present in the process/loader | Any join point matches |
| Aspect constructor/initializer runs | Object/component was initialized | Every protected method goes through advice |
| Woven-bytecode/weaver report exists | Corresponding target/join point instrumented per report | A runtime run will definitely activate |
| Proxy object exists | A delegate was created | All callers use the proxy object |
| Counter in advice increments after test call | Advice ran on that test call | All entry paths are protected |
| Runtime tests across multiple paths PASS | Coverage verified across the tested cases | Absolute coverage of untested paths/versions |

No single signal replaces the entire chain. The strongest confirmation that an "aspect is loaded" is usually a **bundle of evidence**: effective config, proper registration/weaving of targets, and a test running the advice along the intended entry path.

## 10. Diagnosing When Advice Does Not Run: Decision Tree

~~~text
Advice execution not observed
        |
        v
Does effective config enable/register the aspect?
   | NO -> check packaging, profile, module, startup
   | YES
   v
Was aspect code recognized/loaded per AOP model?
   | NO -> check discovery, loader, agent, compiler, classpath
   | YES
   v
Is the target/call site instrumented/wrapped?
   | NO -> check weaving/proxy creation and object identity
   | YES
   v
Does pointcut match join point and runtime conditions?
   | NO -> check signature, annotation, args, exclusions
   | YES
   v
Did caller pass through the right boundary?
   | NO -> direct call, self-call, unmanaged object
   | YES
   v
Does another advice short-circuit or change order?
   | YES -> check chain and precedence
   | NO
   v
Did advice run while evidence/logs were filtered/broken?
   | YES -> use direct counter/spy/test marker
   | NO -> check build artifact, concurrency, runtime diagnostics
~~~

This is an **economical investigation order**: first prove registration and instrumentation exist, then dig into the pointcut. Do not start by blindly changing patterns, because doing so can accidentally widen coverage and cause unintended side effects.

## 11. Common Configuration and Loading Causes

### 11.1. Aspect Not Packaged into the Artifact

A source file appears in the IDE but is excluded from compilation/packaging. Inspect the artifact the process actually runs, not just the developer's working tree.

### 11.2. Code Compiled Without Weaving

A standard Java compilation may produce target classes without instrumentation while the aspect definition still sits in the project. If the model requires compile-time weaving, ensure the build pipeline ran the compiler/weaver with both aspect and target.

### 11.3. Load-Time Agent Not Enabled in the Real Process

A local environment may pass the agent to the JVM while staging/production does not. Check the launch arguments and class loaders of the exact process. Do not conclude based on another console or the wrong process.

### 11.4. Target Object Instantiated Directly

If only objects built via a factory/proxying layer carry interceptors, code calling `new Target()` may bypass them. Check the object identity and class of the instance held by the caller.

### 11.5. Registered After Objects or Classes Were Created/Loaded

Some mechanisms require registration before creating proxies or before classes are instrumented. If setup runs late, older objects may not be updated automatically.

### 11.6. Wrong Join Point Kind Selected

A pointcut for call sites is not automatically equivalent to a pointcut for method execution. If callers are not instrumented, call advice may not run even though the method executes.

### 11.7. Dynamic Conditions Not Satisfied

A pointcut may match the method name but activate only when arguments, annotations, actor, or control flow match. Test both matching and non-matching cases; looking at a single non-matching run makes misdiagnosis easy.

### 11.8. Another Aspect Alters Control Flow

An outermost around advice may return a fallback without continuing the chain, so inner advice and the target do not run. This is **valid control-flow behavior according to a policy**, not necessarily an aspect-loading error.

### 11.9. Running a Different Class Version

Classpath order, duplicate dependencies, shading, stale jars, or separate class loaders can cause the runtime to pick bytecode different from what you inspected. Compare build identifiers, class origins, and versions; do not log sensitive info beyond diagnostic needs.

### 11.10. Telemetry Errors Mislead Results

A filtered logger or an exception caught elsewhere can make markers vanish. Advice may run without producing log lines; use spies/counters with assertions rather than searching text strings alone.

## 12. Matching Aspect-Loaded Evidence to the Running AOP Mechanism

There is no single **"aspect loaded"** signal applicable to all mechanisms. Choose the right **activation evidence**, then test one positive join point and one negative join point:

| Mechanism | Minimum Evidence of Config/Load | Additional Evidence to Confirm Advice Works |
| --- | --- | --- |
| **Compile-time weaving** | Aspect and target sources are actually inputs to the AOP compiler in that build | Weave diagnostics/woven artifact and a call to the target method in the final artifact |
| **Post-compile weaving** | Binary aspect/weaver ran on the exact input classes/JARs | Woven output **differs** from original, is packaged and actually loaded; positive/negative tests on output |
| **Load-time weaving** | Agent/config active **before** target class is defined and classloader is in scope | Weaving log for target class and post-load invocation; do not assume an already-loaded class is re-woven automatically |
| **Proxy/interceptor** | Registry/composition root builds chain and caller holds the right **proxy reference** | Counter in interceptor shows calls pass through chain; test self-call/direct target separately |
| **Manual decorator** | Wrapper installed at the site providing the object to caller | Test going through wrapper, contrasted with path using core directly |

For example, when the aspect constructor is called while the interceptor counter stays 0, you only have **evidence that the class/instance was created**, not that the matcher is right or that call paths were woven/intercepted. If the weave log shows a match while runtime executes the original JAR, the bug is in the **deployed artifact**, not necessarily the pointcut.

For each mechanism, the final conclusion requires two distinct layers: **properly installed/configured/loaded** and **advice actually runs at expected join points without wrongly altering return values, exceptions, or side effects**. Do not tweak pointcuts by intuition before the prior layer has evidence.

## 13. Asynchronous Execution: Aspect Loaded, Wrong Observation Point

A call may return a pending `CompletableFuture` or register a callback and return immediately. Around/after-returning on that call may run completely accurately, yet no "task completed" log appears because the task has not finished yet.

Example timeline:

~~~text
t0: caller -> advice -> submitTask()
t1: submitTask returns pending future; after-returning advice runs
t2: worker executes, possibly on another thread
t3: future completes success/error/cancel
~~~

If the goal is to confirm the **invocation aspect** is loaded and runs, markers at t0/t1 are appropriate. If the goal is to observe **completion** at t3, hook the proper asynchronous model; after-returning not waiting for completion **is not an activation failure**.

Other considerations:

- Callbacks may run immediately upon registration or later; do not assume they always run on another thread.
- `ThreadLocal`/correlation context does not automatically follow executors; diagnostic loggers may miss trace IDs even though advice ran.
- Errors in completion callbacks can affect dependent stages; test markers should not alter business outcomes.
- A task cancelled before running may never emit execution advice/markers, even if submission advice ran.
- A publisher may only be created without being subscribed; do not subscribe from inside advice just to "test," as that may introduce new side effects.

Therefore, before concluding the aspect was not loaded, explicitly write down **which join point** should occur and **which event** must trigger it.

## 14. Multiple Entry Points and Coverage

Even after a test shows one call has the right marker, the system can still miss:

- Secondary HTTP endpoints or administrative operations.
- CLI/batch/schedulers.
- Message consumers and retry workers.
- Callbacks, event listeners, or executor tasks.
- Direct service calls, self-invocation, or reflection.
- New method overloads or overrides.
- A different class loader/module.
- An instance created outside the managed factory.
- A new artifact version lacking the corresponding weaving config.

If the concern is logging, missing one path loses operational visibility. If the concern is authorization, missing one path can become a vulnerability. Therefore, test **the same policy across critical entry points**.

A useful test does not just check `adviceCalls > 0`. It verifies **exact counts** and **exact objects**: one call through proxy may increment `adviceCalls` by 1; an internal call may not increment it; a method retried may increment multiple times according to policy.

## 15. How Diagnostic Markers Should Be Designed

A good diagnostic marker must:

1. Be emitted **inside the very advice** being verified.
2. Carry a clear join point/operation identifier.
3. Distinguish phases (before, after-returning, after-throwing, around).
4. Include a correlation ID or invocation ID when concurrent execution matters.
5. Be enabled in a controlled manner to avoid log flooding under high load.
6. Not expose sensitive arguments, tokens, passwords, or payload contents.
7. Not throw or block in a way that alters business outcomes outside policy.
8. Be independently testable without relying on inspecting stdout.

Illustrative fragment:

~~~java
// Fragment inside advice; counter is supplied via test fixture.
long n = adviceCounter.incrementAndGet();
debugProbe.record("method-entry", n);
~~~

This is not a standalone program: `adviceCounter` and `debugProbe` are test components. In production, thread-safe per-thread counters and sampling may be needed; avoid excessive performance impact or masking business errors with reporter errors.

If a logger drops data, counters in tests run more reliably. If the counter also fails to increment, continue tracing registration/instrumentation/pointcut/invocation.

## 16. Precedence and Short-Circuiting: Properly Initialized Yet Expected Advice May Not Run

Suppose there is a chain:

~~~text
Around A (outermost)
  -> Before B
    -> Around C
      -> Target
~~~

If A does not invoke continuation, B, C, and Target may not run. B not emitting a marker does not necessarily mean B is unregistered. It may lie inside a short-circuited branch.

Another failure is A throwing an exception before proceeding, stopping the chain. If advice ordering is not explicitly designed, a security check might run after an unsafe action, or telemetry might record inaccurately.

When multiple aspects match:

- Define which must run first/outer/inner.
- Emit markers per phase rather than a single generic log.
- Test both when the target succeeds and when it throws.
- Verify that `around` invokes continuation the exact number of times required by contract.
- Intentionally test fallback/deny/cached result branches.
- Verify that retries do not duplicate side effects outside policy.

**"Aspect loaded"** is only a necessary condition; **ordering and control-flow conditions** also decide whether a given advice runs.

## 17. Observing Errors and Return Values to Avoid False Positives

A "marker present" test can pass while the aspect is still broken if:

- Advice calls the target twice.
- Advice returns an incorrect replacement value.
- Advice swallows a business exception.
- An after/finally logger throws an exception that masks the target's error.
- Advice executes on an unauthorized thread, altering context.
- A call is blocked even though policy should allow it.
- Advice intercepts unintended methods because the pointcut is too broad.

Therefore, tests should assert:

| Case | Required Evidence |
| --- | --- |
| Target success | Caller receives the exact return value and target runs the exact expected count |
| Target throw | Caller receives the exception type/cause/instance matching the contract |
| Logging failure | Does not mask business outcome if policy is best-effort |
| Denied access | Target is not called, no side effects if policy requires |
| Async completion | Appropriate observer sees the right terminal event |
| Direct/self-call | Coverage is defined and verified |
| Multiple aspects | Order and invocation counts conform to policy |

If the aspect is purely observational, tests must prove it **does not alter business outcomes**. If the aspect intentionally controls flow such as access control or caching, the new outcome must be specified as a concrete contract.

## 18. When to Use Debug Logs, Weave Reports, Test Spies, and Bytecode Inspection

| Technique | Strengths | Limitations |
| --- | --- | --- |
| Effective config / registration listing | Confirms software intends to enable aspect | Does not prove points are intercepted |
| Build/weaver diagnostics | Shows which points were woven or why not | May not reflect the artifact actually executed |
| Runtime class/proxy inspection | Verifies caller holds proxy or specific class version | Does not prove dynamic pointcuts will match |
| Direct marker/counter inside advice | Evidence advice ran in the test run | Only covers tested invocations |
| Integration test per entry point | Proves real entry paths | May miss unlisted paths |
| Bytecode inspection | Shows instrumentation signs in class/jar | Does not replace runtime behavior testing |
| Production telemetry/traces | Observes diverse real scenarios | Sampling, filters, drops, or missing context |
| Negative control | Helps distinguish instrumentation from normal run | Requires picking a valid control branch that doesn't mutate data |

Do not use a tool to answer a question for which it provides no evidence. For example, **class loaded** does not prove **advice executed**, and **advice executed** in one test does not prove **all callers are covered**.

## 19. Practical Cost-Ordered Diagnostic Workflow

### Phase A — Confirm the Goal

Write a clear verifiable statement: "Entry-logging advice of operation X must run exactly once when method Y is invoked via path Z with valid context." Without a concrete target, generic logs easily conflate symptoms.

### Phase B — Check Effective Configuration

Identify the exact artifact, process, version, class loader, and profile. Find evidence that the aspect is registered/enabled. Do not modify pointcuts before proving the runtime uses the required configuration.

### Phase C — Check Target Instrumentation

For weaving, check diagnostics/output binaries; for proxies, check object/handler chains; for decorators, check caller wiring. Separate "object exists" from "the right execution path passes through it."

### Phase D — Check Selection

Verify signature, annotations, join point kind, `args`/`cflow` conditions, exclusions, and target version. Test a very narrow pointcut on a safe test method rather than widening across the entire system.

### Phase E — Controlled Test Activation

Use a test-only marker placed inside the advice, make one deterministic call, and assert advice/target counts as well as return values/exceptions. Include a negative control where feasible.

### Phase F — Expand Coverage and Remediate

Test direct calls, self-invocation, callbacks, workers, retries, and startup order. After finding the bug, fix the right layer (packaging, registration, instrumentation, selection, or control flow), then rerun regression tests.

This is a workflow that **moves from configuration to evidence**, rather than randomly editing multiple components and obscuring the root cause.

## 20. Common Diagnostic Pitfalls

**"Aspect file in project means it is loaded."** False. Build/runtime may not use that file.

**"Aspect class was loaded so advice definitely runs."** False. Still unproved whether targets are instrumented or pointcuts match.

**"A proxy exists so all methods go through the proxy."** False. Callers may hold the direct target, or self-calls bypass the proxy.

**"No log means advice did not run."** Not necessarily. Logging may be filtered or failing.

**"Pointcut looks right on paper so runtime surely matches."** False. There are dynamic conditions, overloads, type visibility, and weaving scope.

**"Advice ran once so the whole system is covered."** False. Critical entry paths must be tested.

**"Outermost around not calling proceed means inner advice is misconfigured."** False. That can be intentional control-flow modification; check precedence/policy.

**"After returning ran means async task succeeded."** False. Only the method returned a handle normally.

**"Use the aspect's constructor log as the sole test."** False. It does not prove activation at join points.

**"Checking class files in the build directory is enough."** False. The process may be running a different artifact.

## 21. Self-Assessment Exercises

**Question 1.** An aspect class exists in source, but no log appears at runtime. What should you check first?

**Answer:** Determine the effective configuration/build/artifact and whether the AOP mechanism has registered/recognized the aspect. Do not change the pointcut before knowing whether the aspect participates at runtime.

**Question 2.** The runtime instantiated the aspect instance. Does that prove sensitive methods are protected?

**Answer:** No. You need evidence that join points are instrumented, pointcuts match, and callers pass through the proper execution boundary.

**Question 3.** A Java dynamic proxy exists, yet the caller invokes the target directly. Will the advice run?

**Answer:** Not through that proxy. Check which object reference the caller uses or another enforcement point. Under method-execution weaving mechanisms, the result may differ.

**Question 4.** In the Java example, why is `ADVICE_CALLS` 2 while `TARGET_RUNS` is 3?

**Answer:** Two external calls go through the proxy (`run("outer")` and `internal()`). `target.internal()` calls `run("inner")` directly on itself, and `main` calls `target.run("direct")` directly—hence three `run` executions but only two interceptor passes.

**Question 5.** Advice log lines disappear. How do you distinguish advice not running from a filtered logger?

**Answer:** Use a test-only counter/spy placed directly inside the advice and assert after an invocation. Simultaneously inspect logger status via appropriate diagnostic channels.

**Question 6.** Why might another advice prevent a loaded advice from running?

**Answer:** An outer around advice may short-circuit or throw before continuing the chain. Precedence and control-flow branches determine whether inner points execute.

**Question 7.** After-returning on a method returning `CompletableFuture` has run; does that prove the task completed?

**Answer:** No. That is invocation return. Hook completion to prove the future's terminal state.

**Question 8.** An integration test shows advice runs via HTTP but not via CLI. What should you inspect?

**Answer:** CLI wiring/target, instrumentation/pointcut scope, class loader, and mandatory guards. Do not assume an HTTP test protects every entry point.

**Question 9.** A weaving report says method X was woven, yet the test marker does not appear. Is that a contradiction?

**Answer:** Not necessarily. Runtime may use a different artifact, dynamic pointcut conditions may not hold, caller may not take that path, or the marker/logger may be disabled. Check evidence per layer.

**Question 10.** After confirming advice has run, what else must be checked?

**Answer:** Target call count, return values/exceptions, side effects, ordering across multiple advices, entry-path coverage, and impact when instrumentation fails.

## 22. Checklist for Confirming an Aspect Is Configured and Loaded

- [ ] Confirmed exact process, artifact, and version running.
- [ ] Read the **effective configuration**, not just sample files.
- [ ] Verified registration/discovery of the aspect or interceptor.
- [ ] Identified whether the application mechanism is weaving, proxy, decorator, or another form.
- [ ] Checked that targets/call sites are properly instrumented.
- [ ] Confirmed pointcuts match relevant static and dynamic conditions.
- [ ] Tested invoking the exact object and join point to observe.
- [ ] Recorded a marker/counter **inside the advice** and matched execution counts.
- [ ] Added an appropriate negative control to detect bypasses.
- [ ] Tested direct calls, self-calls, overloads, and async paths where applicable.
- [ ] Verified errors/returns/side effects are not altered outside policy.
- [ ] Checked precedence/short-circuiting if multiple aspects exist.
- [ ] Distinguished dropped logs from unactivated advice.
- [ ] Confirmed coverage across critical entry paths, not just a single flow.
- [ ] Saved repeatable evidence in integration tests to prevent regressions.

## Conclusion

"The aspect is configured and loaded" should be treated as **a claim requiring multi-layer evidence**: effective configuration, registration/discovery mechanism, instrumentation at join points, matching pointcuts, and actual advice activation along target execution paths. AOP does not automatically guarantee advice on every call just because an aspect module exists. Reliable diagnosis proceeds layer by layer from build/runtime to activation testing while verifying return values, exceptions, side effects, and distinct entry paths.
