# Distinguishing Pointcut Mismatches from Calls Bypassing the Proxy in AOP

## 1. The Problem: Same Missing Advice, Two Different Root Causes

When an advice fails to appear in logs or a cross-cutting check does not run, concluding "the pointcut is written wrong" can lead to fixing the wrong layer. In proxy/interceptor-based AOP, a call passes through advice only when it **actually hits the interception boundary** and **is accepted by the join point/pointcut matcher**. Two failures must be distinguished:

1. **Pointcut mismatch:** the call **entered** the proxy/interceptor, yet selection did not apply the advice to this event—possibly due to wrong method name/scope, wrong join point kind, unmet annotation/argument conditions, or an unsupported event type.
2. **Call bypassing the proxy:** the target method still ran, yet the caller held a raw target reference, made an internal `this` call, took a branch bypassing the wrapper, or executed where no interception was installed. The pointcut may match that method, yet it never had a chance to be evaluated along the actual call path.

A third state must be added: **the call reached the interceptor and the matcher reported a match, yet advice still did not run**. This is a failure in advice configuration/interceptor chain, ordering, runtime conditions, exception paths, or the observation mechanism itself; do not force it into either of the first two conclusions.

> Scope of this lesson: general Aspect-Oriented Programming (AOP) concepts, especially **proxy-based AOP** versus **code weaving**. No single execution rule applies identically to every AOP toolset.

## 2. Two-Layer Model: Intercept the Call First, Then Select Advice

A proxy-based AOP pipeline conceptually looks like:

```text
Caller
  |
  v
Reference to proxy? -- NO --> Target.method() (no proxy interception)
  |
 YES
  v
Proxy / interception boundary
  |
  v
Is this call type interceptable? -- NO --> no matching join point created
  |
 YES
  v
Evaluate pointcut / matcher
  |
  +-- FALSE --> Target.method() (corresponding advice skipped)
  |
 TRUE
  v
Advice chain --> proceed / invoke Target.method()
```

Distinguishing concepts:

| Concept | Role and Diagnostic Meaning |
| --- | --- |
| **Target** | Object containing business logic; calling the target directly can completely bypass the proxy. |
| **Proxy** | Intermediary object serving as the entry point to interception; a variable named `service` does not prove it is a proxy. |
| **Join point** | Interceptable event: method call, method execution, field read/write, initialization, etc., depending on the AOP model. |
| **Pointcut** | Rule identifying a set of join points, potentially including static and runtime conditions. |
| **Advice** | `before`, `after`, `around`, etc. logic attached to selected join points. |
| **Weaving** | Mechanism for injecting AOP behavior into execution flow, such as bytecode transformation or compile/load-time intervention. |

**Mental formula:** in a proxy model, missing advice can result from **the call path not being intercepted** or **the interceptor running while the pointcut does not select it**. Therefore, the symptom "advice log line missing" **is insufficient** to tell them apart.

Some systems evaluate pointcuts early to decide whether to create a proxy at all; not every tool invokes the matcher on **every** invocation. The diagram above shows logical conditions, not a claim about every library's internal implementation order.

## 3. Case A — Entry Point Intercepted, Pointcut Does Not Match

Common causes include:

### 3.1. Wrong Signature, Scope, or Method Kind

The pointcut expects `InvoiceService.submit(..)` while code calls `InvoiceService.preview(..)`; or the object lives in another package; or the overload has different parameter/return types. Similar method names do not prove identical signatures.

Check **declaring class name**, method name, parameter types, return type, modifiers, and join point kind in the exact DSL used. With generics, Java may generate **bridge methods** to preserve type-erasure compatibility; compiler-generated members must also be considered if the matcher or weaver observes them.

### 3.2. Confusing `call` and `execution`

In AOP models supporting both join point kinds:

- `call` is the event at the **call site** (caller); the call location must be inside the woven/observed area.
- `execution` is the event at **method body execution** (callee); the method body must be woven/observed.

Illustrative AspectJ-style pointcut notation, **for reading semantics only**, not a standalone Java program:

```java
// Selects call sites invoking process(...) in woven code:
call(* demo.Payments.process(..))

// Selects execution of process(...) body in woven code:
execution(* demo.Payments.process(..))
```

An engine instrumenting only method execution does not automatically synthesize `call` join points at every caller, and vice versa. If an interception platform only supports proxy method invocation, `call`/`execution` weaving syntax is not supported by default either. Diagnosis must start from the join point set **actually provided by the AOP engine**.

### 3.3. Annotation, Target Object, or Argument Conditions Unmet

A pointcut may be constrained by annotations, subtypes, runtime state, or argument values. For example, the matcher looks for an annotation on the **implementation method**, while metadata lookup reads the **interface method** (or vice versa). Annotations are not always inherited or exposed the way pointcut authors expect.

A pointcut may match one overload and not another; with runtime type conditions, the same method may match on one call and not on another. When investigating, record **static signature**, **runtime receiver**, **args**, pointcut kind, and where metadata is read.

### 3.4. Overly Broad Exclusions or Missing Conditions

Negations like `!within(...)`, package scopes, `cflow`, and exclusion predicates can filter out the exact method. When reading complex expressions, split them into clauses and record each clause's result for **one concrete join point**. Simplifying the expression in a small test verifies effectively, though the final version must preserve exact business boundaries.

### 3.5. How to Prove It Truly Is a Match Failure

Place a diagnostic log **at the interceptor boundary**, **before pointcut evaluation**, for example:

```text
interceptor.enter method=preview
pointcut.evaluate method=preview result=false
target.enter method=preview
```

This proves the call passed through the interceptor; the advice simply was not selected. If the toolset does not expose the matcher directly, create a **temporary**, narrow-scope interceptor that "matches all supported calls" with minimal tracing, and compare. You do not need to rely on logs inside the missing advice.

## 4. Case B — Call Bypasses the Proxy/Interception Boundary

A **delegating** proxy usually holds an inner target object. Callers invoking methods through the proxy enter advice; callers invoking the target directly go straight to business logic.

### 4.1. Caller Holds a Raw Target Reference

```text
Client -> proxy.process()  -> interceptor -> advice (if match) -> target.process()
Client -> target.process() -------------------------------> target.process()
```

The same `target.process()` runs on both paths; only the first path creates an opportunity for proxy advice. Common places raw references leak: instantiating targets with `new` and passing them around, exposing targets via fields/getters, registering callbacks with `target`, or another object receiving `target` before the proxy wrapper was applied.

To verify, inspect the object actually **held by the caller** at call time, not just a variable named "proxy" in configuration code.

### 4.2. Self-Invocation via `this`

In a delegating proxy, when `proxy.outer()` delegates to `target.outer()`, inside `target.outer()` it may call `this.inner()`. `this.inner()` executes directly on the target, **never returning through the proxy**; advice on `inner` can be absent even when the pointcut matches `inner`.

```text
proxy.outer()
  -> interceptor sees outer
     -> target.outer()
        -> this.inner()   // direct call inside target, bypasses proxy
```

This is a classic way to test **the same method**: `proxy.inner()` runs advice, whereas `proxy.outer()` causes `this.inner()` to run without `inner`'s advice.

**Important caveat:** self-invocation **does not always** bypass AOP in every mechanism. Bytecode weaving at method `execution` can intercept internal calls because instrumentation sits in the method body. An **inheritance/override** proxy also has different semantics from a **delegation** proxy; virtual calls on `this` may hit the override if the runtime receiver is actually the subclass proxy. Check the specific mechanism and actual runtime references before diagnosing.

### 4.3. Proxy Type and Method Limitations

With `java.lang.reflect.Proxy` in the JDK, the proxy implements **declared interfaces**; a method existing only on the concrete class and absent from the interface cannot be called via that interface proxy variable. `Object` methods (`equals`, `hashCode`, `toString`) also follow distinct dispatch rules worth checking during logging/metrics.

With subclass/override proxies, `final` methods cannot be overridden, `private` methods cannot be overridden, `static` methods are not virtually dispatched, and constructors are not instance methods to override. Yet do not generalize that "`final` methods can never have advice": an **interface-based delegation proxy** can still intercept calls before delegating to an implementation with a `final` method; bytecode weaving has different capabilities too.

Some interceptors act only at method boundaries and do not intercept field access, constructor execution, or call sites. If the operation to monitor lies outside the supported join point set, you must change the AOP mechanism or interception design—editing the pointcut string alone may not solve it.

### 4.4. Do Not Equate "Not Through Proxy" with "No Weaving"

With bytecode-weaving AOP, advice can be inserted into method `execution`. Then calls from the target, from `this`, or through any reference can still encounter advice **if the method is woven and the join point matches**. Investigating weaving requires checking transformed classes, classloaders, load timing, and weave configs rather than only checking for proxies.

## 5. Standalone Java 17 Example: Separating Both Failures in One Test

The example below builds an **interface delegation proxy** using Java Reflection. It models AOP principles: `interceptor` observes calls, `method.getName().equals("detail")` acts as the pointcut, and `advice: detail` represents the advice.

Save the full code as **`ProxyDiagnosisDemo.java`**:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;

public final class ProxyDiagnosisDemo {
    public interface Work {
        void entry();
        void detail();
        void skipped();
    }

    public static final class WorkImpl implements Work {
        @Override
        public void entry() {
            System.out.println("target.entry");
            detail(); // self-invocation on target, not through delegating proxy
        }

        @Override
        public void detail() {
            System.out.println("target.detail");
        }

        @Override
        public void skipped() {
            System.out.println("target.skipped");
        }
    }

    public static void main(String[] args) {
        Work target = new WorkImpl();
        Work proxy = (Work) Proxy.newProxyInstance(
            Work.class.getClassLoader(),
            new Class<?>[] { Work.class },
            (proxyInstance, method, methodArgs) -> {
                boolean matches = method.getName().equals("detail");
                System.out.println(
                    "interceptor: " + method.getName() + " match=" + matches
                );
                if (matches) {
                    System.out.println("advice: detail");
                }
                try {
                    return method.invoke(target, methodArgs);
                } catch (InvocationTargetException ex) {
                    throw ex.getCause();
                }
            }
        );

        System.out.println("1. proxy.skipped()");
        proxy.skipped();

        System.out.println("2. proxy.detail()");
        proxy.detail();

        System.out.println("3. target.detail()");
        target.detail();

        System.out.println("4. proxy.entry()");
        proxy.entry();
    }
}
```

Compile and run (JDK 17+):

```bash
javac ProxyDiagnosisDemo.java
java ProxyDiagnosisDemo
```

Standard output:

```text
1. proxy.skipped()
interceptor: skipped match=false
target.skipped
2. proxy.detail()
interceptor: detail match=true
advice: detail
target.detail
3. target.detail()
target.detail
4. proxy.entry()
interceptor: entry match=false
target.entry
target.detail
```

**Interpreting each case:**

1. `proxy.skipped()`: interceptor **ran** (printed `interceptor`) yet matcher returned `false`; this is a **pointcut mismatch**.
2. `proxy.detail()`: interceptor ran, matcher `true`, advice ran; this is the **baseline** proving `detail` *can* be caught by advice.
3. `target.detail()`: only `target.detail`, **no `interceptor`**; the same matchable method was called **directly on the target**, i.e., proxy bypass.
4. `proxy.entry()`: interceptor saw `entry`, matcher `false` so no advice on `entry`; inside `entry`, `this.detail()` runs directly on `target`, so **no** separate interceptor line for `detail` appears even though it is selected when invoked via proxy. This single call illustrates both `entry` mismatching and `detail` self-invocation bypassing the proxy.

Interesting detail: `method.invoke(target, ...)` transfers the call from proxy to target. When target code calls another method via `this`, it does not return to `InvocationHandler`. Self-contained code removes environment-specific config variables, isolating the mechanism cleanly.

**Remember the example's limits:** this is standard JDK `java.lang.reflect.Proxy`, not a complete AOP engine. It only demonstrates boundary, matcher, and self-invocation rules for a delegating proxy. `Proxy` only defines call interception through listed interfaces; it cannot be used to infer directly about bytecode weaving.

## 6. Verification Matrix to Distinguish Causes

Do not test only the "broken" case. Construct four call paths on **the same target method**, if architecture permits:

| Test Case | Call Path | Interceptor Probe | Pointcut | Conclusion |
| --- | --- | --- | --- | --- |
| A | Call matching method via proxy | Yes | true | Advice must have a chance to run; if not, check advice chain/activation. |
| B | Call non-matching method via proxy | Yes | false | Evidence of **pointcut mismatch**, not bypass. |
| C | Call matching method directly on target | No | Not evaluated at proxy boundary | Evidence of **proxy bypass** on that call path. |
| D | Call method A via proxy, A calls B on target's `this` | Yes for A; No for B | Depends on A, B | If B matches when called via proxy directly yet isn't intercepted here: **self-invocation bypass**. |

On tools that do not allow direct logging at the interception point, use a very narrow test interceptor with predicate `true` or invocation counters on the boundary under investigation. If another interceptor runs while the expected advice does not, you have evidence the call did not bypass **the entire** interception boundary; however, verify whether it truly sits on **the same boundary**.

**Avoid circular reasoning:** claiming "the pointcut is right" based only on signature without proving engine metadata/runtime matching; or claiming "there is a proxy" based on proxy creation without proving the caller holds that proxy at call time.

## 7. Step-by-Step Diagnostic Workflow

### Step 1 — Prove Business Logic Actually Executed

First place a marker inside the method body or verify side effects/return values. If the target never ran, "missing advice" may simply mean control flow never reached it. Keep markers free of side effects; avoid calling complex `toString()` on argument objects inside interceptors because log formatting itself might trigger advised code.

Record at least: `requestId`, `invocationId`, `thread`, signature, timestamp/sequence, and outcome. Distinguish "one request" from "one method invocation" since one request can invoke the same method multiple times.

### Step 2 — Identify Exact Caller and Reference

Trace from the actual call site to the actual receiver:

- Does the caller hold the **proxy** or the **raw target**? Was the reference replaced, cached, passed through a callback, or created manually with `new`?
- Does the call go through the designed interface/decorator/delegating wrapper?
- Is the method called externally or from inside the target via `this`?
- Is the receiver within the class/module/classloader scope managed by the interception mechanism?

When using `java.lang.reflect.Proxy`, you can check:

```java
boolean jdkProxy = Proxy.isProxyClass(receiver.getClass());
```

This is an **illustrative snippet**, assuming `receiver` is the identified object; not a standalone program. A `false` result only means that object is **not** a proxy class generated by `java.lang.reflect.Proxy`—it does not prove it is not another kind of proxy. To check identity, `receiver == expectedProxy` is more reliable than `equals()`, which may be overridden or intercepted.

### Step 3 — Place a "Probe" Before the Pointcut, Then Compare Events and Matcher

Minimal ordered trace events:

```text
caller: BEFORE call              (identifies call site)
interceptor: ENTER method=...    (entered interception boundary)
pointcut: MATCH=true|false       (when engine exposes evaluation)
advice: ENTER advice=...         (advice invoked)
target: ENTER method=...         (business logic runs)
```

Tag markers with a shared correlation ID. In some engines, matchers are precomputed before proxies are created, so all five markers may not always exist; in that case use engine diagnostics listing intercepted methods, join point kinds, and proxy/weaving configuration tables.

How to read:

- `target` present, **no `interceptor`**, while caller confirmed calling that target: likely bypass/uninstrumented; verify the probe is attached to the right boundary.
- `interceptor` present, `MATCH=false`: **pointcut mismatch**.
- `interceptor` present, `MATCH=true`, missing `advice`: check advice registration, chain, enablement flags, or errors before advice.
- `advice` present yet expected log missing: bug may be in logging logic, swapped/filtered appenders, exceptions, or flush timing; not automatically AOP.
- Neither `target` nor `interceptor`: locate the business branch first; you cannot conclude anything about the pointcut from this.

### Step 4 — Decompose the Pointcut Against the **Actual Join Point**

Explicitly record:

1. **Event kind:** `call` or `execution`, or method interception that does not distinguish them.
2. **Static signature:** declaring class, method name, return type, parameter types; check overrides/bridges/overloads.
3. **Runtime receiver:** proxy class, implementation class, classloader.
4. **Annotations/types/args:** read annotation on interface or implementation? How does the matcher handle generics/erasure? Are there `args`/dynamic conditions?
5. **Exclusions:** is the pointcut excluded by `within`, `!within`, control flow, or other conditions?
6. **Weaving region:** were caller/callee woven, and was the class loaded before instrumentation config took effect?

Test one concrete join point through each clause; only after understanding why it was rejected should you update the production pointcut. Do not widen pointcuts system-wide just to "catch it somehow," as that can trigger logging/audit recursion or duplicate side effects.

### Step 5 — Reproduce with a Controlled Test

For a delegating proxy, test the same method through the proxy reference and through the target reference (if accessibility/test architecture allows). Keep input, thread, state, and feature flags equivalent; compare **target execution count**, **interceptor entry count**, and **advice execution count**. If the proxy call runs advice while the raw target call does not, the matcher has a positive proof and the bug lies in the **call path**.

For weaving, adjust the check: gather evidence of woven classes/methods, join point kinds, and matcher conditions. "No proxy" is not a bug in a pure weaving architecture.

### Step 6 — Fix the Right Layer and Verify Regressions

After confirming the root cause, fix the exact call graph, reference, or predicate; rerun both positive and negative tests, including internal calls, exception paths, and concurrency if applicable. Keep detailed diagnostics scoped appropriately; permanently tracing every method can add overhead and cause nested calls.

## 8. Proxy Bypass Patterns That Commonly Cause Confusion

### 8.1. Self-Invocation vs. Direct Target Access

These two branches are close yet originate in different places: **self-invocation** arises inside the target; **direct target access** arises when an external caller holds the wrong reference. Both cause the method to run without entering the delegating proxy.

Architectural fixes may include ensuring callers receive only the proxy, moving advised logic to a component called across a valid boundary, or choosing weaving if execution interception on every call is genuinely required. Do not turn a proxy self-loop into a hidden dependency when a cleaner design is available.

### 8.2. Proxy Covers Only Part of an API

An interface proxy does not expose methods outside that interface contract; a subclass proxy cannot override every form of method. Merely changing a pointcut from `foo` to `*` creates no join points for methods the proxy cannot intercept. Cross-check **proxy technology**, method visibility/modifiers, and actual interception capabilities.

### 8.3. Nested Proxies or Bypassed Intermediate Layers

Systems can have chained decorators/proxies: `Caller → Proxy A → Proxy B → Target`. A log appearing at A does not prove B was also traversed; A might invoke the target directly on one branch. Place probes with explicit boundary names (`A.enter`, `B.enter`) and correlation IDs to pinpoint which layer was skipped.

### 8.4. Callbacks, Events, and Asynchronous Execution

When a target registers `this` as a listener or callback, later invocations can hit the target directly. When work moves to another thread, missing markers can stem from a different call path, lost observation context, or uncollected logs. Do not rush to edit the matcher before reconstructing the dispatch chain and identifying the actual receiver of each callback.

## 9. When Advice Is Still Missing Despite Passing Through Proxy and Matching Pointcut

Keep this third group separate during investigation:

- **Advice unregistered/inactive:** aspect not loaded, pointcut wired to wrong advice, or initialization order skipped configuration.
- **Interceptor chain stops:** an outer `around` chose not to invoke `proceed`/next; inner advices therefore never execute.
- **Different advice type runs on another branch:** `after returning` does not run when the join point throws; `after throwing` does not run on normal return. Logging after `proceed` outside `finally` can also vanish on exceptions.
- **Runtime data branches:** static matcher allows the method while a runtime condition blocks a specific invocation.
- **Broken observation:** logger filtered, two appenders misconfigured, async log delayed, or correlation ID not propagated.

A created proxy does not guarantee every advice runs. Diagnostics should separate at least three events: **intercepted**, **selected**, and **advice actually entered**.

## 10. Choosing the Fix Based on Evidence

| Evidence-Backed Conclusion | Appropriate Fix Direction | What to Re-Verify |
| --- | --- | --- |
| Interceptor saw method, matcher false | Adjust pointcut signature, annotation lookup, join point kind, runtime conditions, or exclusions | Negative cases remain unselected; positive cases selected |
| Caller holds raw target | Pass proxy reference at call site / wiring root | Proxy call shows probe and advice; business logic unchanged |
| `this.inner()` bypasses delegating proxy | Refactor call boundary; move logic to an intercepted component, or consider weaving | Calls to inner from outside and business flow both satisfy contract |
| Method outside proxy capabilities | Use API/proxy model that intercepts it, or suitable weaving | Method actually appears at interception boundary |
| Weaving config missed class/call site | Fix weaving scope, classloader, or instrumentation timing | Bytecode/join point evidence in actual runtime environment |
| Matcher true, advice not entered | Inspect registration, chain, `around`, runtime conditions, and exception paths | Advice runs on right branches, order, and counts |
| Advice entered yet logs unseen | Fix observation and propagation logic, do not widen pointcut | Traces match real events with no false gaps |

When fixing, prefer the **smallest change at the identified layer**. Widening a pointcut when the bug is a direct target call usually does nothing; swapping a reference to a proxy when the matcher is `false` will not satisfy match conditions either.

## 11. Reasoning Traps and Limits to Remember

1. **"Method ran so advice must run."** False: business execution does not prove proxy traversal or pointcut selection.
2. **"Method is in the right package so pointcut must match."** False: signature, join point kind, annotation source, runtime args, or exclusions may differ.
3. **"A proxy variable exists so all callers use the proxy."** False: many places still hold raw targets or earlier references.
4. **"Self-invocation always skips AOP."** False for method-execution bytecode weaving; it depends on call path and how AOP is applied.
5. **"`final` methods cannot have advice."** Not true for all proxies: interface delegation can intercept before calling a `final` implementation; subclass overrides have specific limits.
6. **"When calling through a proxy, the matcher is always evaluated at runtime invocation."** Some frameworks precompute matches and may also have runtime guards; observe at the right engine layer.
7. **"Seeing the interceptor on one method guarantees it runs on other methods."** False: boundaries, API surfaces, and call paths may differ.
8. **"No advice log means advice did not run."** False if logs are filtered, execution never reaches the log line, or logs go to another sink.
9. **"Two proxies with the same type name are the same instance."** False: check object identity and correlation rather than printing class names or `equals()`.
10. **"Enabling logs on every method is a safe debugging method."** Not necessarily: tracing can skew timing, trigger recursion, or flood logs; limit scope and avoid calling business code from loggers.

## 12. Post-Fix Verification Checklist

- [ ] Confirmed target method actually executes in the test scenario.
- [ ] Identified receiver at the **actual call site** as proxy, raw target, or another wrapper.
- [ ] Identified clearly whether AOP uses delegation proxy, subclass override, weaving, or a combination.
- [ ] Placed or collected evidence at the **interception boundary**, independent of the missing advice.
- [ ] Verified pointcut against the actual join point (event kind, signature, receiver, annotations, runtime args).
- [ ] Tested **proxy + match true** and **proxy + match false** paths.
- [ ] Tested **direct target** and **self-invocation** if part of the architecture.
- [ ] Separated "matcher true yet advice not executed" from the two main causes.
- [ ] Verified method modifiers, interface/subclass limits, and weaving scope where relevant.
- [ ] Reran positive/negative tests including exception, callback, and async paths if involved in the bug.
- [ ] Introduced no duplicate advice, logging recursion, or altered business side effects.

**Technical conclusion:** Observe whether **the call reaches the interception boundary** before blaming the pointcut. Once at the boundary, inspect the matcher and advice chain; if not reached, trace the receiver and proxy/weaving mechanism. Both causes produce the same symptom, yet lie at **completely different layers** and require different fixes.