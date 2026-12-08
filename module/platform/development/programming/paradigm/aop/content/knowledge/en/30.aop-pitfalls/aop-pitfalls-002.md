# Overly Broad Pointcuts or Dependence on Fragile Details

## 1. Core problem

In **Aspect-Oriented Programming (AOP)**, a *pointcut* determines **which join points** are selected to apply *advice*. A pointcut can be written very concisely yet affect hundreds of methods. When the scope is chosen incorrectly, AOP can become a subtle source of bugs: extra behavior appears unexpectedly, required points are missed, overhead increases, or outcomes change after a seemingly harmless package rename.

Two failure modes must be distinguished:

1. **Overmatching:** the pointcut matches more join points than intended. For example, wanting only to audit order-placement operations but ending up applying logging to every method in the business package, including getters, internal checks, and sensitive operations.
2. **Brittle matching (dependence on fragile details):** the pointcut identifies the "right" behavior via class name, method name, file/package location, parameter types, or code layout that is not part of the business contract. During refactoring, advice silently disappears or shifts to a different method.

There is also the symmetric error of **undermatching**: the pointcut captures only some of the join points that ought to be protected or observed. A good pointcut must have both **accurate coverage** and **accurate selectivity**, not merely "work on the first example."

This article discusses **AOP in general**, illustrating pointcut syntax in AspectJ style where needed. The range of supported join points depends on the specific weaving/interception tool; never assume every AOP system provides the same set of designators or handles internal calls identically.

## 2. Concepts to keep separate

- **Join point:** a point during execution where the AOP model allows intervention; some systems support method execution, method call, field access, constructor, handler, etc., depending on the mechanism.
- **Pointcut:** a predicate selecting a set of join points. It may include static selection (type, signature, annotation) and conditions depending on runtime context.
- **Advice:** additional logic running before, after, or around selected join points.
- **Weaving/interception:** how advice is connected to join points, such as bytecode transformation at build/class-load time or routing calls through an intermediary object.
- **Shadow:** in some weaving models, a code location that can become a join point at runtime; whether a shadow is selected may be partially decided at build time.

**A pointcut is a behavior-selection contract.** That contract must be able to state "why a join point is in scope," have counterexamples, and be tested as the codebase evolves.

## 3. Why are overly broad pointcuts usually dangerous?

### 3.1. Contrasting examples

Suppose we only want to measure the duration of business operations that update orders. An illustrative expression in AspectJ syntax:

```java
// Too broad: every method execution in package demo and subpackages.
pointcut almostEverything():
    execution(* demo..*.*(..));
```

This is a **syntax fragment inside an aspect**, not a standalone Java program. `execution` selects method execution join points; `*` stands for matching type/name patterns; `(..)` matches an arbitrary parameter list; `demo..*` matches types in package `demo` and subpackages. Exact matching behavior must be verified against the AOP tool in use.

If the package contains `OrderService.place`, `OrderService.status`, `Inventory.read`, and helpers, the advice may run many more times than expected. If the pointcut is used for data auditing, an otherwise "harmless" getter could expose information in logs or create unnecessary overhead.

A more selective option:

```java
// Narrow to current signature and intent:
pointcut placeOrder():
    execution(public void demo.order.OrderService.place(java.lang.String));
```

This expression targets one specific operation, trading off for **strong coupling to class name and signature**. Changing the method name, parameter type, or moving the implementation can cause the pointcut to stop matching. Treat this as reasonable when the signature is stable and guarded by tests, not as a default choice for every concern.

### 3.2. Correctness consequences

An overly broad pointcut can:

- Log private or sensitive data outside policy because advice captures args/results on methods never meant to be observed.
- Execute authorization checks or transaction logic in inappropriate contexts, causing unexpected failures.
- Run advice multiple times in a nested call chain; a single request can be measured/logged as multiple events instead of one business event.
- Pull in recursive methods or technical operations, increasing call-stack depth, causing logging storms, or causing *re-entrancy*.
- Alter side-effect order, exceptions, or results when around advice mishandles `proceed`.
- When a developer adds a new method under an intercepted package, advice applies to that method too without an explicit design decision.

All of these issues **can exist even while pure business unit tests pass**, because the discrepancy only appears when the weaving/interception mechanism is active on the actual runtime artifact.

### 3.3. Performance consequences

Even if the advice itself is very lightweight, execution count is the decisive factor:

```text
Relative cost ≈ number of intercepted join points ×
                dispatch/condition/advice cost per call
                + secondary impact on allocation, I/O, JIT, and GC
```

This is a mental model, not an exact benchmark formula. A logging call on a hot path invoked millions of times can cost far more than intercepting a boundary API called a few hundred times. Broad pointcuts can also increase matching/weaving work, the number of transformed classes, metadata memory, or class-loading time; extent depends on the tool.

**Rule of thumb:** before optimizing a handler by a few nanoseconds, check whether you are intercepting too many join points.

## 4. Why are name- and structure-based pointcuts fragile?

Consider several coupling patterns:

| Pointcut coupling form | Change that breaks it | Symptom |
|---|---|---|
| `execution(* *..*Service.*(..))` | Rename class suffix, split interface/implementation | Advice stops running even though business intent is unchanged |
| `within(com.acme.oldpackage..*)` | Move classes to a new package | Entire branch of behavior loses advice |
| `execution(* *.save*(..))` | Rename `save` to `persist`, add `saveDraft` | Can both miss intended calls and accidentally match unintended ones |
| `execution(* *(java.lang.String))` | Change DTO, overload, boxing/parameter change | Behavior applies by signature shape instead of meaning |
| `call(* SomeType.*(..))` | Move calling logic, add wrapper/adapter | Call site changes even though target method is unchanged |
| Business-meaning annotation | Forget to attach/accidentally remove marker; misapply annotation | Pointcut can still be wrong even without name coupling |

The syntax examples in the table only illustrate **coupling styles**; some abbreviated patterns must be placed in a full pointcut expression and verified against the chosen weaver's syntax.

Fragility depends on **signal stability**. Package names often reflect technical layout, whereas a purposeful marker like `@AuditedOperation` can express the contract clearly. Yet markers also need an owner, review process, inheritance policy, and tests to avoid misapplication.

### 4.1. A refactor silently drops advice

Before refactoring:

```text
demo.order.OrderService.place(String)
  └─ pointcut matches exact name/signature → audited
```

After refactoring:

```text
demo.order.CheckoutWorkflow.submit(OrderCommand)
  └─ preserves the same meaning "confirm order placement"
  └─ old pointcut on OrderService.place(String) → no longer matches
```

If the compiler is not configured to warn when a mandatory pointcut fails to match, the build can still succeed. Only a test combining both **the business flow** and **advice expectations** will easily catch the issue.

### 4.2. Pitfall of relying on package names

Packages are renamed to reorganize directories, split modules, or isolate shared components. A package-based pointcut can:

- Lose effect when a package is renamed.
- Accidentally cover classes moved into a matching package.
- Produce different scopes across artifact versions, class loaders, or weaving configurations.
- When using external libraries, package names change outside the application team's control.

Packages remain useful as an **outer technical boundary** (scope), especially to avoid weaving JDK code, libraries, or the aspect's own infrastructure. On their own, however, packages are rarely sufficient to express a business rule.

## 5. Principles for designing durable pointcuts

### 5.1. Start from the business contract

Write it explicitly in words:

> "Audit **order-confirmation operations exposed as business APIs**; do not audit status queries, helpers, or administrative functions."

Only then choose how to express it: marker annotation, interface/contract, type hierarchy, stable signature, or combined conditions. If the expected join point set cannot be clearly stated in words and tests, the pointcut risks being written against whatever code structure happens to be convenient.

### 5.2. Use purposeful boundaries

Commonly useful ways to define scope:

1. **Semantic marker:** annotate the exact methods/types that need the concern, e.g. `@AuditedOperation`, so reviews can easily verify intent. Policy on where markers are placed and read must be clear.
2. **Stable interface or type:** apply to implementations of a capability with a stable contract. Mind the difference between method execution and proxy interface interception.
3. **Named pointcut:** group complex expressions into a clearly named pointcut; multiple advices reuse one definition to avoid logic drift.
4. **Package/type constraint:** add conditions to avoid scanning the entire application or dependencies; do not use broad wildcards as the whole contract.
5. **Explicit exclusion:** exclude helpers/diagnostics or classes used by the advice itself, when needed to prevent recursion or unintended effects.

The last point does not mean piling on `!within(...)` fixes the root cause. A constantly growing exclusion list signals that the base pointcut is too broad or the boundary is poorly defined.

### 5.3. Prefer readability

Compare two ideas:

```java
// Hard to read intent, lots of wildcards:
execution(* *(..)) && !within(demo.debug..*)
                  && !within(demo.generated..*)
                  && !within(demo.internal..*)
```

```java
// Example expression fragment with clearer intent:
execution(public * demo.orders.api..*(..))
    && @annotation(demo.audit.AuditedOperation)
```

The second fragment still requires checking the exact method kinds matched and `@annotation` semantics in the framework/weaver in use. The key point is **API scope + purposeful business signal**, not every method name that looks business-related.

### 5.4. Static vs. dynamic conditions

Some pointcuts can filter at weave time by signature/type/annotation, while conditions on arguments or control flow must be evaluated at runtime. For example, `args(...)` can bind runtime context types/values, `if()` can set dynamic conditions, and `cflow(...)` selects call-flow context; exact syntax and cost depend on the tool.

Do not push all filtering logic into dynamic advice conditions when a reliable static boundary can be defined. However, a condition depending on **request data** may legitimately require runtime evaluation; avoid concluding that every dynamic condition should be eliminated.

## 6. Runnable Java 17+ example: precise pointcut and negative tests

This is a **standalone AspectJ weaving** example using Java 17. It demonstrates that the business operation is audited while the status query method is unaffected. It requires the `ajc` tool and matching-version AspectJ runtime library. `.aj` syntax is compiled by the AspectJ compiler, **not by plain `javac`**.

### 6.1. Create the source files

Structure:

```text
pointcut-example/
└── src/
    └── demo/
        └── orders/
            ├── OrderService.java
            ├── Main.java
            └── OrderAudit.aj
```

`src/demo/orders/OrderService.java`:

```java
package demo.orders;

public final class OrderService {
    public void place(String id) {
        System.out.println("PLACED: " + id);
    }

    public String status() {
        return "READY";
    }
}
```

`src/demo/orders/Main.java`:

```java
package demo.orders;

public final class Main {
    public static void main(String[] args) {
        OrderService service = new OrderService();
        service.place("A-17");
        System.out.println("STATUS: " + service.status());
    }
}
```

`src/demo/orders/OrderAudit.aj`:

```java
package demo.orders;

public aspect OrderAudit {
    pointcut confirmedOrder():
        execution(public void demo.orders.OrderService.place(java.lang.String));

    before(): confirmedOrder() {
        System.out.println("AUDIT: placing order");
    }
}
```

`confirmedOrder` is a named pointcut, separating scope definition from advice. `execution` targets the **execution** of `place(String)`, so the `status()` call is out of scope. The example does not require modifying Java methods to invoke the aspect manually.

### 6.2. Compile, weave, and run

Assume running from `pointcut-example`, with JDK 17 and two matching-version JARs, e.g. AspectJ 1.9.24:

```text
tools/aspectjtools-1.9.24.jar
tools/aspectjrt-1.9.24.jar
```

Run on a POSIX shell (Linux/macOS); replace `:` in the classpath with `;` on Windows:

```bash
mkdir -p build/woven

java -cp tools/aspectjtools-1.9.24.jar \
  org.aspectj.tools.ajc.Main \
  -17 -encoding UTF-8 \
  -classpath tools/aspectjrt-1.9.24.jar \
  -showWeaveInfo \
  -d build/woven \
  src/demo/orders/OrderService.java \
  src/demo/orders/Main.java \
  src/demo/orders/OrderAudit.aj

java -cp "build/woven:tools/aspectjrt-1.9.24.jar" \
  demo.orders.Main
```

Program stdout lines (excluding compiler/weaver messages printed during build):

```text
AUDIT: placing order
PLACED: A-17
STATUS: READY
```

Observable behavior:

- Advice appears **once** before `place`.
- The business method still produces `PLACED: A-17`.
- `status()` returns `READY` with **no extra audit line**.
- The narrow pointcut expression selected the exact **one execution join point** illustrated.

Testing output does not prove every program variant is correct; it is a minimal check for one **positive/negative** pair. Inspect the weave report directly and run tests against the exact packaged artifact that will be deployed.

### 6.3. What changes if replaced with an overly broad pointcut?

Purely to illustrate the consequence, if `confirmedOrder()` is changed to:

```java
pointcut confirmedOrder():
    execution(* demo.orders..*.*(..));
```

Then the pointcut targets nearly all method executions of types in this package, including `status` and `main`, depending on weaving scope/mechanism. The order/count of audit lines will no longer match the narrow version's output. If `OrderService.healthCheck` is added later, the broad pointcut may apply to it as well without editing the aspect. **This is a significant change to the observation contract**, not just a change in regex notation.

Do not rely on a fixed output for the overly broad variant because woven join points also depend on methods/constructors/compiler-generated artifacts and configuration; inspect the actual weave report of the version being run.

### 6.4. Mechanical positive and negative testing

For the narrow pointcut version, you can create a minimal shell check:

```bash
actual=$(java -cp "build/woven:tools/aspectjrt-1.9.24.jar" \
  demo.orders.Main)
expected=$(printf 'AUDIT: placing order\nPLACED: A-17\nSTATUS: READY')
test "$actual" = "$expected"
```

If advice stops applying after a refactor, the `AUDIT` line disappears and the test fails. If advice overmatches `status()` or `Main.main`, extra audit lines also fail the test. In CI, keep output clean and assert explicitly on side effects rather than relying only on stdout if the real program uses concurrency or async logging.

## 7. Annotations as a semantic contract

When multiple methods carry the same cross-cutting meaning, using a consistent marker can reduce coupling to class, package, and method names. The example below is a **design illustration**; place it within a complete AspectJ configuration and re-test in real integration.

Declare `demo.audit.AuditedOperation`:

```java
package demo.audit;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface AuditedOperation {
}
```

Deliberately attach the marker to the business-update method:

```java
@AuditedOperation
public void place(String id) {
    // Business code.
}
```

In an AspectJ-style aspect:

```java
pointcut auditedOperation():
    execution(public * demo.orders..*.*(..))
    && @annotation(demo.audit.AuditedOperation);
```

Meaning: restrict scope to public method executions within the defined business area **that also** carry the audit annotation. When `place` is renamed to `submit` or parameter types change, the marker still expresses the intent to audit as long as it is preserved on the new method.

**Annotations are not a silver bullet:**

- If a developer forgets to add the marker to a new method, advice is still missed.
- If the marker is copied onto a helper or getter during refactoring, advice can overmatch.
- If the marker is placed on an interface method while weaving inspects implementation methods, matching may differ from expectations. Test specifically; never assume method annotations are inherited automatically.
- `@Inherited` in Java applies to class annotations; it does not make method annotations automatically "inherit" across overriding.
- Retention policy, module visibility, and weaving tools can affect how annotations are inspected. Never assume annotations with `SOURCE` retention remain visible for all binary/runtime weaving cases.

A sustainable approach is to **place markers at reviewed policy boundaries**, test important implementations, and use static analysis/conventions to catch missing markers where needed.

## 8. Commonly confused pointcut pairs

### 8.1. `call` vs. `execution`

```java
// Two different join point kinds, use only if the weaver supports them:
call(* demo.orders.OrderService.place(..))
execution(* demo.orders.OrderService.place(..))
```

- `call` selects the point of **calling** the method at the caller (if that join point kind is supported and the caller is within weaving scope).
- `execution` selects the **execution** of the target method body (if the target is woven).
- A new call site, wrapper, or unwoven caller can affect `call` differently from `execution`.
- If AOP is proxy-based, the actual join point set may only include calls passing through the proxy. Do not mechanically carry bytecode-weaving conclusions over to proxies.

If the goal is "every time the order-placement operation runs," execution-level usually tracks intent more closely; if you need "every outgoing call from layer X to layer Y," call-level may reflect a different boundary. Choose based on **the event to observe**, not just convenient syntax.

### 8.2. `within` vs. `withincode`

- `within(TypePattern)` restricts join points to matching types/classes.
- `withincode(SignaturePattern)` restricts join points by the lexical code location where they appear, depending on join point kind.
- A lexical condition can change when statements are extracted into a helper, even though business logic is unchanged.

Use lexical conditions when **code location itself** is part of the contract, not as a substitute for a semantically stable business marker.

### 8.3. `this` and `target`

In pointcut models supporting these two designators, `this` refers to the contextually executing object at the join point, while `target` refers to the target object of the join point; exact values and meaning per join point kind must be read from the tool's semantics. With proxy-based interception, the proxy object and target object can differ. Confusing them can make a pointcut match only one implementation or the wrong runtime type.

You cannot generalize "`this` is always the caller" or "`target` is always the proxy" across all join point kinds.

### 8.4. `args` vs. parameter type checks in signatures

A signature pattern can select by **declared** parameter types; `args(...)` typically relates to objects/arguments present at runtime and can bind values. Overloads, subtypes, or `null` arguments can lead to matching behavior different from intuition. When using these conditions for security or transaction control, include edge-case types in tests.

## 9. Specific risks of overly broad pointcuts in critical advice

### 9.1. Logging, auditing, and observability

An advice logging all arguments on `execution(* *(..))` can accidentally read passwords, tokens, personal data, or large payloads. The issue is not only throughput but also **the scope of data permitted to be observed**. Enforce an allowlist of join points and fields, strip or mask sensitive data, and check output on both success and exceptions. Whenever renaming or moving classes, re-verify allowlists and exclusions.

### 9.2. Authorization

If access control relies on a method-name pointcut like `*Admin*`, renaming can silently drop checks even though the endpoint/behavior remains sensitive. Security policy should never rely solely on an untested name pattern. Test both denied and allowed cases, and ensure every entry point is protected. Never treat "advice ran in at least one test" as proof that every entry path is secure.

### 9.3. Transactions and resource cleanup

Advice managing transactions or resources can break lifecycle boundaries if it matches helpers and sub-methods, creating nested transactions or closing resources at the wrong time. With around advice, calling `proceed` the wrong number of times or swallowing exceptions can alter business meaning. Define the exact boundary the advice owns and test nested calls, exception paths, and retries.

### 9.4. Metrics/tracing

One business request calls many small methods. If a pointcut is too broad, the system creates countless spans or metric labels, increasing overhead, latency, and cardinality. Broad naming-convention pointcuts also expand automatically with new code without control. Prefer meaningful observation points, and separate transaction-level traces from granular metrics if needed.

## 10. Managing pointcuts during refactoring

Pointcuts must be reviewed as a **public behavioral contract** of the system, even though they do not appear in ordinary method signatures.

### 10.1. Before refactoring

1. List affected concerns: audit, tracing, caching, authorization checks, transactions, etc.
2. Identify named pointcuts and the list of join points currently woven/intercepted.
3. Lock down **must match** and **must not match** sets.
4. Check weak spots: name patterns, packages, overloads, visibility, annotation placement, call/execution semantics, target loader.
5. If changing method signatures or moving classes, build a mapping table from old join points to new join points by **business meaning**.

### 10.2. During refactoring

- When renaming packages or methods, search for pointcuts that might reference the old structure; IDE rename does not necessarily update every pattern string.
- If an aspect contains wildcards, re-run the weaving report: wildcards may match additional code just moved into scope.
- When splitting a business method into multiple helpers, decide whether advice belongs on the outer boundary or all helpers; do not let matching mechanics decide by accident.
- If using markers, check that the marker stays on the **intended implementing method**, not only copied onto an interface.
- If changing call paths or switching from direct calls to proxies/adapters, re-check which join point kinds the AOP mechanism supports.

### 10.3. After refactoring

Re-run tests on the **woven / interception-configured artifact**. Compare the before/after join point sets and explain any differences. Do not compare only total counts, because one dropped join point and one extra join point can leave the total unchanged.

If using AspectJ, `ajc` can print weaving information via `-showWeaveInfo`. Logs help review, though formats may change between versions; combine them with behavioral tests. Other AOP tools may have their own join point reporting.

## 11. Testing pointcuts: an explicit decision table

Suppose the goal is to audit real order-placement operations:

| Case | Expected | Reason |
| --- | --- | --- |
| `OrderService.place("A-17")` | **MATCH** | Operation requiring audit |
| `OrderService.status()` | **NO MATCH** | Read-only query |
| `OrderService.place(...)` after parameter change | **MATCH** if same semantics | Must not lose audit due to DTO change |
| `CheckoutWorkflow.submit(...)` after business move | **MATCH** as the new entry point | Boundary was replaced |
| Helper `OrderFormatter.format(...)` | **NO MATCH** | Not an audited behavior |
| New method `OrderService.preview(...)` | **NO MATCH** if preview-only | Prevent wildcards from overmatching |
| Audit method calling its own logger/helper | **NO MATCH** for advice's own infrastructure | Prevent recursion and log storms |
| Update operations across threads/loaders | **MATCH** per contract in target environment | Do not miss due to runtime environment |

### 11.1. Three-tier testing

**(A) Declaration inspection:** the pointcut clearly expresses the intended join point set; documentation describes scope and exclusions. Linting can flag particularly broad patterns (e.g., `execution(* *(..))`) lacking additional constraints.

**(B) Weaving/configuration inspection:** verify selected classes/methods via weave reports or AOP introspection. Changes to the join point set should be visible to reviewers.

**(C) Runtime behavior testing:** run positive and negative cases and verify side effects, return values, exceptions, order, advice count, and code that must **not** be intercepted.

No single tier completely replaces the other two. A "looks right" expression can still fail to apply to runtime classes due to class loaders, weaving scope, artifact versions, or proxy mechanics.

### 11.2. Purposeful mutation testing

To test the strength of your test suite, try controlled edits on a development branch:

- Rename an audited class/method while keeping business meaning.
- Add a `preview` or `healthCheck` method in the same package.
- Temporarily remove the marker annotation from a required audited operation.
- Move a method to a helper, add an overload, or change a DTO type.

If tests still pass when advice disappears from a mandatory point, the test suite is not strong enough. When testing matchers, do not write a "test" that just checks the exact pattern string copied from the implementation; test **meaningful behavior**.

## 12. Performance, maintainability, and strategy selection

| Strategy | Advantages | Trade-offs |
| --- | --- | --- |
| Explicit signature | Easy to predict current scope, few false matches | Brittle on method/class refactors; verbose declarations |
| Package/type boundary | Easy to organize by code area | Packages do not necessarily carry business meaning |
| Annotation marker | Expresses policy clearly, resilient to many renames | Requires proper marker placement, checking retention/placement |
| Interface/capability | Tracks hierarchy/published contracts | Can differ depending on whether execution is on implementation or proxy |
| Composed named pointcuts | Reusable, easier to review and extend under control | Complex expressions, requires testing both inclusion and exclusion |
| Runtime conditions | Allows decisions based on data context | Adds overhead and reduces predictability; easy to hide logic in advice |

There is no single best choice for every system. Stability should be evaluated with the question: **"If code is refactored while business meaning stays unchanged, will the pointcut still select the exact right set of behaviors?"**

## 13. Common mistakes and fixes

**Mistake 1 — Selecting the entire application so "nothing is missed."** Result: advice runs on getters/helpers, creates excessive logs/spans, and may touch sensitive data. *Fix:* define positive and negative scope, and add must-not-match test cases.

**Mistake 2 — Trusting wildcards to express business meaning.** `save*(..)` does not mean "every persistent write operation"; a `savePreview` method might only create a draft. *Fix:* define reviewed markers/capabilities or stable signatures.

**Mistake 3 — Tying pointcuts to volatile packages.** Directory refactoring silently drops advice while builds still succeed. *Fix:* add semantic-protection tests and compare weave reports before/after package moves.

**Mistake 4 — Testing only matched cases.** Pointcuts overmatch while tests still pass. *Fix:* test must-not-match cases, especially when adding new methods/packages.

**Mistake 5 — Assuming annotations are always inherited.** Method markers on an interface/base class are not necessarily visible on implementing/overriding methods in every AOP mechanism. *Fix:* define placement policy and test concrete classes at binary/runtime level.

**Mistake 6 — Confusing join point kinds.** `call` differs from `execution`; proxy interception is not equivalent to weaving all call sites. *Fix:* describe the event to capture and check class loader/weaving boundaries.

**Mistake 7 — Advice re-triggering itself.** Broad pointcuts include advice helpers, causing recursion or logging storms. *Fix:* isolate infrastructure scope, exclude explicitly, and test re-entrancy paths.

**Mistake 8 — Maintaining an ever-growing exclusion blacklist.** Every new class adds another `!within(...)` and hurts readability. *Fix:* design an allowlist based on business boundaries.

**Mistake 9 — Using compiler success as the sole criterion.** A valid compilation does not mean required join points were woven. *Fix:* check actual matches and run integration tests on the final artifact.

**Mistake 10 — Ignoring real load.** Advice is placed on a hot method with only functional tests. *Fix:* measure invocation count, allocations, CPU, and tail latency with AOP enabled; fix scope before micro-optimizing.

## 14. Pre-production pointcut review checklist

- [ ] The pointcut is named and describes **the behavior to select**, not merely code structure.
- [ ] At least one representative **must match** and one **must not match** case are listed.
- [ ] Wildcards are bounded by package/type/marker where possible; does not accidentally scan advice infrastructure or dependencies.
- [ ] Clear justification exists for any coupling to class name, method name, signature, or package; corresponding refactors are tested.
- [ ] Join point kind (**call, execution, field, constructor...**) and limitations of the AOP mechanism in use are properly understood.
- [ ] Does not assume annotations inherit automatically or proxies intercept all internal calls.
- [ ] Checked overloads, visibility, exceptions, nested call paths, and concurrency where relevant.
- [ ] Tests catch both missed calls **and** overmatches; not just asserting "some advice ran."
- [ ] Weaving/interception is actually enabled on the deployed artifact and target JVM.
- [ ] Assessed overhead at realistic invocation counts and sensitive-data exposure risks in advice.
- [ ] During refactors, the before/after diff of the join point set is reviewed semantically, even if total match count stays constant.

## 15. Practical conclusion

A good pointcut selects **the right behavior according to a clear contract**. Overly broad pointcuts leak advice into out-of-policy code; overly name- and location-coupled pointcuts make policies vanish during refactoring. The effective remedy is to define business boundaries first, pick appropriate static/marker/capability conditions, test both **match and no-match**, and verify weaving on the actual artifact. When code is restructured without changing meaning, what must remain stable is **the set of behaviors governed by the advice**, not the character string of an old method name.
