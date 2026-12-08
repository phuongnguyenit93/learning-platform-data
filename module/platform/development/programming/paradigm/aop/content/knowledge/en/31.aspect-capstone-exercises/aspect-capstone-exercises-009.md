# AOP Capstone Exercise: Refactoring Code Structure to Detect Fragile Pointcuts

## 1. Learning objectives

A pointcut that works today can **silently change its matched join point set** when business code is refactored. Renaming a method, moving a class to another package, adding an overload, extracting a helper, or switching from direct calls to callbacks can make advice vanish or appear where unwanted. Worst of all, many changes still compile and pass business tests while AOP rules silently break.

This exercise asks you to **make intentional code-structure changes**, observe the join point set before and after, and determine whether a pointcut is **fragile**. The goal is not to prove one pointcut style is always superior; the goal is learning to write **selection contracts**, test positive and negative cases, and know when refactoring requires updating an aspect.

**Completed when you can:**

1. Explain why the same pointcut matches differently when names, packages, method signatures, annotations, hierarchies, or call graphs change.
2. State **match / no-match** expectations before running tests and compare against actual join points.
3. Reproduce at least one **false negative** (missing an intended interception) and one **false positive** (intercepting an unintended point).
4. Propose a more stable pointcut grounded in **semantics/contracts**, where the problem allows.
5. Distinguish matcher bugs from **missing interception/weaving** at the call path.
6. Run a Java 17 proxy-based AOP simulation and understand its limits compared to bytecode-weaving AOP.
7. Build a regression test matrix and assess business impact when a pointcut drifts.

## 2. What is a fragile pointcut?

In Aspect-Oriented Programming, a **join point** is an interceptable site or event (such as method execution, method call, construction, or field access depending on engine); a **pointcut** describes the selected event set; **advice** is the behavior executed at selected join points. **Weaving or interception** determines where AOP can participate.

Suppose a timing aspect selects:

```java
// AspectJ-style pointcut, syntax illustration only:
execution(* demo.billing.InvoiceService.submit(..))
```

It depends on **type name**, **package**, and **method name**. If the method is renamed to `placeOrder` while its business role remains “submit order”, that expression stops matching. A plain Java compiler raises no error because a pointcut is merely a pattern evaluated during AOP processing.

Conversely, an overly broad pointcut:

```java
execution(* demo.billing..*.*(..))
```

can match a newly added logging helper or network client moved into `demo.billing`. If advice also invokes that helper, the system risks log loops, extra overhead, or infinite recursion.

**Pragmatic definition:** a pointcut is fragile when a code change **that does not change the cross-cutting requirement** causes the matched join point set to change unexpectedly. Not every match change is wrong: if a requirement intentionally binds to a name or package, renaming or moving it may rightly require updating the policy too.

## 3. Establishing a selection contract before refactoring

Before editing code, document answers to:

- **Business intent:** which operations must be intercepted? E.g., “every order placement” or “every method in the adapters package”?
- **Event kind:** `call` at caller, `execution` at callee, proxy method interception, or another join point kind?
- **Selection basis:** method declaration, annotation, interface, hierarchy, package, signature, or runtime arguments?
- **Depth:** should child calls, self-invocation, recursion, callbacks, or async completions be matched?
- **Exclusions:** which helpers, serializers, loggers, or health checks must never match?
- **Drift risk:** lost metrics, skipped authorization, duplicate audits, doubled side effects, altered exceptions, or latency spikes?

Define an independent **oracle** for each test: which methods/events **must** run advice and which **must not**. Never build an oracle by copying the exact pointcut expression into the test, or a shared flawed assumption makes the test pass falsely.

### 3.1. Two failure modes (and related causes)

| Kind | Definition | Example | Impact |
| --- | --- | --- | --- |
| False negative | Join point in requirement is not selected | Renaming `submit()` to `send()` while pattern still matches `submit` | Required logs/audits/guards skipped |
| False positive | Join point outside requirement gets selected | Adding `submitDebug()` in package under `submit*` wildcard | Extra advice runs, overhead, side effects, or recursion |
| Lost interception | Matcher is fine yet calls bypass proxy/weaving | Target calls `this.send()` inside delegating proxy | Advice never gets a chance to run |
| Wrong event kind | Matcher binds to unexpected join point kind | Weaving `call` on some callers while code moves to another caller | Some events go unobserved |
| Right match, broken advice | Pointcut matches accurately yet advice breaks contract | `around` calls `proceed` twice after retry refactoring | Side effects duplicated |

The exercise focuses on the first two rows, yet during investigation you must rule out the bottom three so you fix the actual cause.

## 4. Code-structure change matrix

Execute these experiments **one change at a time**, comparing the matched set against the baseline:

| Code change | What can happen to name/package/signature pointcuts? | What to observe |
| --- | --- | --- |
| Rename `submit` to `place` | Misses renamed method or matches another method of old name | Does order placement still trigger advice? |
| Move `InvoiceService` to new package | Old package pattern stops matching | Does weaving still process the moved class? |
| Add overload `submit(String,int)` | Wildcard `submit(..)` catches the overload too | Does the new overload belong in contract or not? |
| Change parameter/return types | Tight signature pattern drops the match | Compiler warnings, matched join point count, return value |
| Extract `submit` into helper or delegate | `execution` matches extra layer; `call` shifts site | Does advice run once or multiple times? |
| Extract interface / swap implementation | Type pattern or annotation lookup changes | Which method actually gets selected? |
| Rename annotation or move placement | `@annotation` and metadata lookup can miss | Is annotation present where the engine checks? |
| Add class/helper to broadly matched package | False positive, including logging helpers | Recursive advice or noisy metrics? |
| Move call into callback/lambda | `call` site shifts or proxy boundary bypassed | Is the new caller woven/intercepted? |
| Change method modifiers/visibility | Proxy interception capability can change | Does method still pass through supported interception? |

Note: actual impact depends on **the AOP mechanism**. With `execution` weaving, an internal call can still trigger advice if the target method is woven. With **delegating proxies**, `this.method()` typically stays outside the proxy. Never substitute a generic table for testing your running engine.

## 5. Experimenting with name-based pointcuts

### 5.1. Baseline

Suppose business code before refactoring:

```java
package demo.orders;

public class OrderOperations {
    public String submit(String code) {
        return "accepted:" + code;
    }
}
```

An illustrative AspectJ pointcut:

```java
execution(String demo.orders.OrderOperations.submit(String))
```

Expectation: only `OrderOperations.submit(String)` receives advice. Traces should show a match when calling it, and no match for `health`, `validate`, or other methods.

### 5.2. Behavior-preserving rename

Rename `submit` to `confirmOrder`; update all callers so the program still runs. If you **forget to update the pointcut**, advice drops off the new method even though business execution works fine.

```java
package demo.orders;

public class OrderOperations {
    public String confirmOrder(String code) {
        return "accepted:" + code;
    }
}
```

Verification signal:

```text
Before: business call=submit        expectedMatch=true  actualMatch=true
After:  business call=confirmOrder  expectedMatch=true  actualMatch=false
```

This is an **illustrative expected trace**, not stdout from a standalone program. The proper fix is updating the pointcut to match the new contract or using a more reliable semantic marker.

### 5.3. Over-widening wildcards

A common bad reaction is changing to:

```java
execution(* demo.orders.OrderOperations.*(..))
```

That “fixes” the missed match yet silently captures `health()`, `validate()`, and future helpers. Always run **negative tests** after widening. Wildcards make sense only when the requirement truly spans every method in that scope.

## 6. Standalone Java 17 experiment: method name vs. contract marker

The following program uses a **JDK dynamic proxy** to simulate an AOP interceptor. It compares:

- A **fragile** name-based condition: `method.getName().equals("submit")`.
- A **contract-stable** condition: interface method carries `@Observed`.

In the experiment, `@Observed` sits **on the interface method**, and the JDK proxy `InvocationHandler` receives the `Method` representing that interface method. This example **does not claim** every weaving tool resolves interface annotations the same way; with implementation-execution weaving, declare and test annotations on the method the engine actually inspects.

Save as **`FragilePointcutDemo.java`**:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public final class FragilePointcutDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface Observed {}

    interface LegacyOrders {
        @Observed String submit(String orderId);
        String submit(String orderId, int attempts);
    }

    interface RefactoredOrders {
        @Observed String confirmOrder(String orderId);
    }

    static final class LegacyService implements LegacyOrders {
        @Override
        public String submit(String orderId) {
            return "accepted:" + orderId;
        }

        @Override
        public String submit(String orderId, int attempts) {
            return "accepted:" + orderId + ":attempts=" + attempts;
        }
    }

    static final class RefactoredService implements RefactoredOrders {
        @Override
        public String confirmOrder(String orderId) {
            return "accepted:" + orderId;
        }
    }

    @SuppressWarnings("unchecked")
    static <T> T trace(Class<T> contract, T target) {
        return (T) Proxy.newProxyInstance(
            contract.getClassLoader(),
            new Class<?>[] {contract},
            (proxy, method, args) -> {
                boolean byName = method.getName().equals("submit");
                boolean byContract = method.isAnnotationPresent(Observed.class);
                System.out.println("pointcut method=" + method.getName()
                        + " name=" + byName
                        + " marker=" + byContract);
                try {
                    return method.invoke(target, args);
                } catch (InvocationTargetException error) {
                    throw error.getCause();
                }
            }
        );
    }

    public static void main(String[] args) {
        LegacyOrders original = trace(LegacyOrders.class, new LegacyService());
        RefactoredOrders renamed =
                trace(RefactoredOrders.class, new RefactoredService());

        System.out.println("result=" + original.submit("A1"));
        System.out.println("result=" + original.submit("A2", 2));
        System.out.println("result=" + renamed.confirmOrder("A3"));
    }
}
```

Run with JDK 17 or later:

```bash
javac FragilePointcutDemo.java
java FragilePointcutDemo
```

**Exact standard output:**

```text
pointcut method=submit name=true marker=true
result=accepted:A1
pointcut method=submit name=true marker=false
result=accepted:A2:attempts=2
pointcut method=confirmOrder name=false marker=true
result=accepted:A3
```

Analysis:

1. **Original `submit(String)`:** both name and annotation match; this is the positive control.
2. **Overload `submit(String,int)`:** the name check returns `true` even though the overload lacks `@Observed`. When the requirement covers only marked methods, this is a **false positive** from an imprecise name check.
3. **Refactored `confirmOrder(String)`:** the name check returns `false` even though the method is marked and still performs order submission. This is a **false negative** caused by renaming.
4. The `@Observed` matcher still selects the exact two declared methods in **this JDK proxy model**; annotations capture business intent better than incidental method names.
5. This code only **prints matcher decisions** without running timing or audit advice. A complete AOP engine uses match results to dispatch advice; the experiment separates selection from side effects for clean diagnosis.

**Essential limit to remember:** JDK dynamic proxies intercept only calls passing through proxies of those interfaces. They do not expose all join point kinds of a bytecode weaver. If an annotation lives **only on the implementation method**, `method.isAnnotationPresent` on the interface `Method` behaves differently. Moving from names to annotations does not automatically make every pointcut safe; **annotation placement and lookup semantics** must be tested.

## 7. Annotation-based pointcuts: when are they more durable?

When an AOP policy attaches to an **intentional business capability**, a marker annotation or contract interface is often less sensitive to method or package renames. For example, AspectJ syntax selecting executions of **methods carrying `@Measured`** at the site inspected by the weaver:

```java
// Pointcut syntax snippet for an engine supporting @annotation:
execution(* demo..*.*(..)) && @annotation(demo.Measured)
```

This is a **pointcut fragment**, not a standalone runnable Java file. A full setup requires declaring `demo.Measured` with suitable retention/target, compiling the aspect, and ensuring target classes fall inside weaving scope.

Verify when using annotations:

- Does the annotation sit on the **implementation method**, interface method, superclass method, or class? `@annotation` depends on what metadata and event the engine inspects.
- Is the annotation retained in bytecode/runtime as the matcher requires? Runtime Java reflection requires `RetentionPolicy.RUNTIME`; bytecode weavers may have separate rules.
- When refactoring into a new method, is the annotation or contract carried along? If developers forget to annotate new methods, matchers still miss them.
- Do overloads need distinct policies or shared matching? Annotating individual methods avoids overbroad wildcards while still requiring care on new overloads.
- Are annotations prohibited from sneaking onto helpers or non-business methods? Negative tests remain essential.
- Are annotated classes inside the module/package/classloader handled by the weaver/agent? A valid pointcut without weaving produces zero advice.

The best markers are **reviewed parts of the business contract**, not decorative tags. When a requirement genuinely follows architectural placement (e.g., every persistence-layer method), type/package pointcuts may fit better than annotations; express selection in the terms closest to the requirement.

## 8. Package, type, and hierarchy changes

### 8.1. Changing packages

Example pointcut:

```java
execution(* demo.orders..*.*(..))
```

Moving `demo.orders.OrderService` to `demo.checkout.OrderService` drops the match. Conversely, moving a logging helper into `demo.orders` can pull it in unexpectedly.

**Experiment:** build a table of fully qualified method signatures before and after. Verify both **include** and **exclude** paths: “are critical methods still matched?” and “was the new helper mistakenly matched?”. When package scope represents an intentional architectural boundary, moving packages must include updating policy and tests.

### 8.2. Extracting interfaces / swapping implementations

Moving a method from a concrete class to an interface or swapping implementations can invalidate `execution(* demo.orders.OrderService.submit(..))`. Depending on matching rules, subtype patterns, and engine semantics, targeting the contract interface may be more resilient. Yet **never assume** interface annotations appear automatically at implementation executions; in particular, method annotations are not inherited via `@Inherited` (which applies only to class-level annotations).

**Experiment:** place the marker on the interface method, on the implementation method, and on both; run the matcher at the real join point. Record actual behavior in every case instead of extrapolating from unrelated reflection calls.

### 8.3. Overloads, generics, and bridge methods

Suppose you add `submit(String,int)`, `submit(Order)`, or a generic interface with erased signatures. `submit(..)` catches the new overload; `submit(String)` skips it; the compiler may also emit synthetic bridge methods under generic inheritance.

**Experiment:** log declaring class, method name, parameter descriptors, return type, modifiers, and event kind for every match. Matching by bare method name is insufficient verification. If an engine offers flags to skip synthetic/bridge methods, verify behavior in docs and tests rather than assuming parity across engines.

## 9. Refactoring the call graph and `call` vs. `execution`

### 9.1. Splitting methods

Before refactoring:

```text
Caller -> OrderService.submit()
```

After refactoring:

```text
Caller -> OrderFacade.submit()
            -> OrderCore.process()
                 -> Repository.save()
```

If a pointcut uses broad name wildcards, introducing facades/helpers can trigger advice at **two layers**. If pinned to `OrderService.submit`, the refactored flow can stop matching altogether. Clarify intent: are you measuring **use-case entry**, persistence calls, or every internal execution?

### 9.2. Distinguishing call-site and execution-site

- `call` observes the call at the caller (when that site is woven). Refactoring the call into an unwoven caller removes it from observation.
- `execution` observes the method body (when that body is woven). Callers can relocate while still hitting the same woven execution join point.
- Proxy interception generally depends on **calls passing through the proxy**, which differs from execution weaving. For example, `this.process()` inside a delegating proxy usually bypasses the proxy, whereas woven execution still matches.

**Exercise:** document whether the observed event sits at caller or callee before restructuring code, then trace each alternative. Never blame “the pointcut is wrong” without checking whether weaving/interception even reached the real join point.

### 9.3. Callbacks, lambdas, and async execution

Switching from synchronous direct calls to callbacks, executors, or future chains alters invocation timing, threads, and receivers. An `execution` pointcut on the business method may still match on the worker thread; an old caller `call` pointcut may miss the new lambda call site; proxy references may be bypassed inside callbacks.

If advice measures only up to returning a `CompletionStage`, it does not measure task completion. In refactoring exercises, verify **join point coverage** first before analyzing latency or outcome semantics.

## 10. Controlled refactoring workflow

### Phase A — lock down baseline

1. Pick an existing pointcut and document why it must select its target methods.
2. List **positive cases** (must match) and **negative cases** (must not match).
3. Enable AOP engine diagnostics or a temporary tracer to log exact matched methods/events.
4. Record baseline metrics: match count, signatures, advice invocation counts, and key outcomes.
5. Pin exact artifacts, tool versions, and weave configs for reproducibility.

### Phase B — one refactoring at a time

1. Vary **a single dimension**: name, package, overload, annotation, hierarchy, or call graph.
2. Verify business behavior remains identical on equivalent inputs.
3. Re-run positive/negative tests. Compare matches against the **business contract**, not raw counts alone.
4. Identify false negatives or false positives and pinpoint the structural cause.
5. Decide whether to update the pointcut, annotation/contract, weaving scope, or interception boundary.
6. Save findings before moving on to the next refactoring.

### Phase C — deliberately induce both bugs

**False negative:** rename `submit` to `confirmOrder` while keeping `name == "submit"`; matcher yields `false` despite belonging to the intercepted use case.

**False positive:** add an out-of-policy overload `submit(String,int)`; `name == "submit"` yields `true` and selects the wrong method.

`FragilePointcutDemo` above provides both scenarios out of the box. Extend it to compare interface annotations, implementation annotations, and exact signatures.

### Phase D — fix and prove non-regression

After fixing, re-run the entire matrix; a fix passes when:

- All positive cases match, including supported refactorings.
- All negative cases do not match; helpers and health checks remain untouched.
- Advice runs once per valid invocation, or the exact designed count.
- Business results and exceptions remain unchanged for observational advice.
- Tests execute against **woven artifacts / production-like proxy wiring**.

## 11. Practical verification in builds and runtime

Build a two-tier test suite:

| Tier | What it proves | Limitation |
| --- | --- | --- |
| Predicate / matcher tests | Given signature + annotation + args, matcher obeys contract | Does not prove real classes/call sites are instrumented/woven |
| AOP integration tests | Advice actually runs at join points in proper build/launcher | Harder to isolate matcher bugs from weave config without diagnostics |

For AspectJ/bytecode weaving, enable weave info at build/launch and confirm classes lie inside source roots, `-inpath`, `-aspectpath`, or LTW scope. For proxies, inspect actual receivers at call sites and interceptor wiring. After refactoring, moved classes can fall outside build tasks, agents, or class loaders—leaving a valid pointcut unexecuted.

Useful trace format:

```text
revision=before event=execution method=demo.orders.OrderService.submit(String) expected=true actual=true
revision=after event=execution method=demo.checkout.OrderService.confirmOrder(String) expected=true actual=false
revision=after event=execution method=demo.checkout.DebugHelper.flush() expected=false actual=true
```

This is an **illustrative trace format**. Before declaring a pointcut fragile, verify `event` and `method` match real existing join points; never compare renamed methods by raw string equality when both represent the same business action.

You can emit a “coverage manifest” from builds or integration tests listing `(joinPointId, policyId)` pairs and diff against baseline. When refactoring changes a signature, map **business semantics** from old to new method before flagging missing or extra matches.

## 12. Criteria for evaluating pointcut stability

A good pointcut stays **stable across expected code changes**, not one that matches the widest set of methods.

### 12.1. Signs of relative stability

- Rules express explicit business intent via owned annotations or contracts.
- Narrow boundaries paired with **negative tests** for helpers, loggers, and lifecycle methods.
- Type/annotation/argument conditions align with the join point kind the engine actually observes.
- Build/CI runs AOP integration checks after refactorings, not only unit tests on business logic.
- Method/package refactorings follow a checklist updating policies, markers, and weave scopes.
- Include/exclude scopes are governed by code review rather than ad-hoc wildcards.

### 12.2. Signs of fragility

- Anchored to incidental packages or names unrelated to any contract.
- Using broad wildcards to “avoid touching aspects during refactors” without negative tests blocking false positives.
- Matcher checks interface reflection while markers sit on implementations without an explicit lookup rule.
- Testing only “advice ran once” without checking multiple scenarios and counts.
- Refactoring sources without re-running weaving tasks or testing the final artifact.
- Relying on compiler-generated method order/types without pinning toolchains and tests.
- Failing to distinguish nested calls, retries, overloads, and distinct invocations.

**Balance note:** annotation-based pointcuts can also be fragile if developers forget annotations on split methods; package-based pointcuts can be durable when packages **are enforced architectural boundaries**. Durability depends on whether the rule binds to the true requirement or merely to today's incidental code shape.

## 13. Additional exercises with clear grading criteria

### Exercise A — rename while preserving semantics

In `FragilePointcutDemo`, rename `confirmOrder` to `placeOrder` keeping `@Observed`. Predict every line before running. Show the name matcher stays `false` while the marker matcher stays `true`. Then remove the marker and observe the new failure.

**Pass:** explain why annotations remain durable only when maintained as contracts.

### Exercise B — add an overload

Add an unmarked `submit(long orderId)` method and implementation to `LegacyOrders`. Show the name matcher catches all overloads while policy selects only marked ones. Tighten the name predicate to check full parameter types, then assess whether it remains fragile to signature refactorings.

**Pass:** demonstrate one false positive and one fix, articulating the trade-off between precision and durability.

### Exercise C — move packages

Create two classes sharing a role in `demo.orders` and `demo.checkout`. Define a package-based pointcut and test before/after moving. Then add a logger helper into the matched package as a negative case.

**Pass:** provide an expected/actual table proving the logger helper is never accidentally matched.

### Exercise D — change the call graph

Split a business method into `Facade.accept()` and `Processor.execute()`. Match by name `execute` and compare advice counts against matching at the facade. If your tool supports both `call` and `execution`, run both and analyze exact observed spans.

**Pass:** pinpoint double-layer matching cases while keeping business side effects single-run.

### Exercise E — relocate annotations

Place the marker on the interface method, implementation method, both, and neither. Test with proxy reflection and execution weaving (if toolchain available). Record exact event kind and where metadata was resolved.

**Pass:** avoid claiming “interface annotations are always inherited by implementations”.

### Exercise F — CI regression guard

Create a compact test dataset:

```text
case                         expectedMatch
LegacyOrders.submit(String)  true
LegacyOrders.submit(String,int) false
RefactoredOrders.confirmOrder(String) true
DebugHelper.flush()          false
HealthService.ping()         false
```

Assert at both matcher and integration levels. On subsequent refactorings, tests must fail whenever a required method disappears or an out-of-policy method matches. Test data must reflect **business intent**, never generated from the pointcut under test.

## 14. Common reasoning errors

1. **“Build succeeded, so the pointcut is right.”** False: a pointcut can match zero join points and still compile cleanly.
2. **“Advice didn't run, so the pointcut is wrong.”** Callers may have bypassed the proxy, classes/call sites may be unwoven, or advice chains disabled.
3. **“Wider wildcards avoid refactoring bugs.”** They reduce false negatives at the cost of severe false positives.
4. **“Renaming a method is harmless to AOP.”** Name- and signature-based pointcuts break directly on renames.
5. **“Interface annotations are always seen at implementation execution.”** No universal rule guarantees that across engines and join point kinds.
6. **“Same method name means same join point.”** Overloads, bridge methods, event kinds, and declaring classes can differ.
7. **“Higher advice count always means a bug.”** Expected join points may grow with new requirements; compare against the contract, not a stale number.
8. **“One positive test is enough.”** Fails to catch wildcards pulling in helpers or overloads.
9. **“Self-invocation always drops advice.”** Depends on proxy vs. weaving model; never overgeneralize.
10. **“Refactoring and rebuilding cannot affect weaving.”** Build graphs, class loaders, source roots, aspectpath/inpath, and packaged artifacts can all shift.
11. **“Adding a debug logger is harmless.”** A helper added inside pointcut scope can trigger recursion or metric explosions.
12. **“Test expectations can be derived from the pointcut.”** That removes any independent oracle capable of detecting matcher bugs.

## 15. Submission checklist

- [ ] Clearly described which business actions require AOP and which event acts as the join point.
- [ ] Captured baseline positive and negative matches prior to refactoring.
- [ ] Refactored at least **method name**, **overload**, and one of **package/hierarchy/call graph**.
- [ ] Reproduced and explained at least one false negative and one false positive from the pointcut.
- [ ] Ran the Java 17 program and explained why interface annotations are visible via JDK proxy.
- [ ] Avoided assuming all bytecode weavers share identical interface-annotation semantics.
- [ ] Verified actual proxy/weaving path, signatures, event kinds, and running artifact.
- [ ] Fixed expressions/markers per explicit contract without reckless wildcards.
- [ ] Positive and negative tests all PASS after refactoring.
- [ ] No recursive advice, unintended repeated execution, altered returns/exceptions, or doubled side effects.
- [ ] Report includes a `before/after` table with `expected/actual` and root-cause explanations.

**Practical takeaway:** when refactoring, do not ask only “does the Java code still run?”. Also ask **“does the selected join point set still honor the AOP contract?”**. A solid pointcut must be proven with **both included and excluded cases** on the actual weaving/interception mechanism in deployment.