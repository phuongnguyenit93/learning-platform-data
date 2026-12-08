# Checking for Missing, Conflicting, or Misplaced Annotations in AOP

In **Aspect-Oriented Programming (AOP)**, annotations allow a method, type, or parameter to **declare intent** regarding a cross-cutting concern: observation, auditing, access control, retry, timeout, caching, or validation. However, having an annotation in source **does not mean the behavior is enforced**. A system using annotation-driven AOP can suffer three especially dangerous kinds of bugs:

1. **Missing:** a place requiring a mandatory annotation lacks it, or the annotation has a retention preventing the metadata reader from finding it.
2. **Conflicting:** two annotations dictate opposing behaviors, attribute values are invalid, or multiple policies cannot hold simultaneously.
3. **Misplaced:** the annotation is syntactically valid in Java, yet placed on a member or join-point kind **not observed by the current interception system**, or placed on the implementation when the resolver only queries the interface.

For example, a missing **`@Observe`** on a method can lead to missing metrics; a method with both **`@Observe`** and **`@IgnoreObserve`** may behave ambiguously depending on evaluation; a **`@RequiresPermission`** placed solely on a method that runtime does not intercept can mislead developers into believing access is protected.

**Lesson goal:** learn to define a metadata policy before checking it; recognize syntax errors, semantic placement errors, and interception coverage gaps; use build/startup validation mechanisms; distinguish interface annotations from implementation annotations; and verify results with Java 17 and a test suite with independent oracles.

This lesson belongs to the **Annotations and Metadata** topic and covers **general basic/advanced AOP knowledge** without relying on a specific framework. The Java 17 example is a **policy validator reading metadata via reflection**; it is not a bytecode weaver and does not replace tests running real advice.

## 1. Distinguishing Annotations, Pointcuts, and Enforcement

Concepts:
- **Join point** is a point in the program where interception can occur, such as a method call or method execution if supported by the model.
- **Pointcut** is a condition selecting join points, potentially based on method/type annotations.
- **Advice** is before, after, around, or other behavior executed at selected join points.
- **Aspect** groups pointcuts/advice and application policies.
- **Weaving/interception** inserts advice into the execution path via compile-time, post-compile, load-time, or proxy/wrapper mechanisms.
- **Annotation metadata** expresses declarations and attributes only; it does not call advice by itself.
- **Metadata resolver** determines which annotation is **effective** when declarations sit on interfaces, implementations, superclasses, types, or meta-annotations.
- **Validator** checks completeness, conflicts, placement, retention, and configuration before or while the application runs.

~~~text
Source annotation declares intention
                |
                v
       Annotation validator
        /              \
   Invalid             Valid
       |                 |
  Error/Warning   Effective metadata lookup
                         |
                         v
                 Pointcut selection
                         |
                         v
             Does interception occur?
                  /            \
                 No            Yes
                 |              |
          No advice event    Advice + target
~~~

Crucially, **do not equate three separate questions**: is metadata valid, is the join point intercepted, and is the business/security contract preserved at runtime?

A flawless annotation can still do nothing if calls bypass the proxy. Conversely, advice can run on an unannotated method if a pointcut selects by signature or package. Both depend on the AOP contract.

## 2. Classifying Errors with a Verification Table

| Type | Example | What to Check? |
| --- | --- | --- |
| Missing mandatory | Public API operation lacks `@Observe` | Which interfaces/types are covered; is opt-out allowed? |
| Direct conflict | Both `@Observe` and `@IgnoreObserve` | Mutually exclusive or precedence-ordered? |
| Invalid value | `@Observe("")` | Is operation label nonblank and valid? |
| Wrong ElementType | `METHOD` annotation placed on a field | Compiler checks `@Target` |
| Wrong AOP boundary | Annotation on private helper; proxy only sees interface | Can the method actually be instrumented? |
| Wrong metadata source | Interface lacks marker, implementation has it | Where does the resolver read? |
| Wrong retention | `SOURCE` annotation queried by runtime reflection | `@Retention` and reading phase |
| Type/method conflict | Type requires audit; method wants to skip | Is overriding allowed? |
| Inter-aspect conflict | Two advices form a precedence cycle | Check precedence graph |
| Repeatable/composed | Two role annotations or meta-annotations | How does resolver interpret multiple markers? |
| Dynamic risk | Security marker present yet direct call bypasses | Integration test actual enforcement |

**The Java compiler does not automatically understand all AOP constraints.** The compiler catches annotations placed on element kinds forbidden by `@Target`; it does not know whether a team forbids `@Observe` on private methods. That is an architectural policy that must be specified separately.

## 3. Finding Missing Annotations Requires Defining "Required Where"

A common mistake is scanning every method and reporting missing annotations on every getter, helper, generated method, and internal function. Then the validator produces false positives, prompting developers to turn off the rule entirely.

Instead, write a **verifiable contract**. For example:
- Interfaces marked **`@CheckedService`** contain public operations requiring an observation policy decision.
- Every method **declared in that interface** must have **exactly one** of two choices: `@Observe` or `@IgnoreObserve`.
- `@IgnoreObserve` is only for an **optional** observation concern, and must carry a reason.
- If `@Observe` is present, the operation name must not be blank.
- Having both annotations on the same method is an error; do not pick whichever annotation "appears first" in source.
- Implementation-only annotations are not automatically read by an interface-only resolver.
- Annotated methods absent from the interface are checked as **potentially misplaced outside scope**.

This scope was chosen to build an **illustrative validator**. A real system might select all exported operations by class, package, module, another annotation, or the set of static join points recognized by the weaver.

### 3.1 Are All Annotations Mandatory?

No. For logging and metrics, policy can be opt-in, annotating only needed methods. Yet if a module declares "all public operations must be audited," a missing annotation violates a **mandatory invariant**.

For authorization, be cautious: **do not offer an easy opt-out** that drops permission checks. Fail closed on missing/conflicting configurations and enforce protection at a trusted boundary instead of relying solely on annotations.

### 3.2 Do Not Conclude an Annotation Is Missing Just Because Logs Are Missing

Missing logs can also happen because:
- The method never ran.
- The method ran without passing through the proxy.
- An outer around advice short-circuited before reaching inner advice.
- Advice ran, yet the log sink/exporter filtered or failed.
- The annotation is on the interface while the resolver reads the implementation.
- An exception path skipped after-returning advice.

To diagnose, separate **declaration tests**, **metadata lookup tests**, **interception coverage tests**, and **runtime behavior tests**.

## 4. `@Target`: Valid Syntax Does Not Prove Valid Placement

Java defines annotations with **`@interface`**. Example:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Observe {
    String value();
}
~~~

This is a declaration snippet without `main`. `@Target(METHOD)` specifies the annotation is used on **method declarations**. It does not state the method must be public or belong to an interface.

Other `ElementType` values: **`TYPE`**, **`FIELD`**, **`PARAMETER`**, **`CONSTRUCTOR`**, **`ANNOTATION_TYPE`**, **`TYPE_USE`**. Choose the right kind matching what the pointcut/resolver can observe.

Placing a `METHOD`-only annotation on a field is rejected by the compiler. Yet the following example **can be syntactically valid**:

~~~java
@Observe("internal")
private void helper() {
    // helper is not exposed via the interface proxy
}
~~~

If the project uses a **JDK interface proxy**, calls to the private helper **do not appear as method calls on the proxy interface**. Therefore, the annotation here is **misplaced for the chosen AOP mechanism**, even though it is not a `@Target` error.

Conversely, a weaver targeting method executions directly may cover a different set of join points. Do not claim no AOP mechanism can ever intercept private methods. Validators must be written **for the actual execution model**, not vague assumptions.

### 4.1 Type-Level and Method-Level Differ

An annotation placed on a class does not automatically become an annotation on every method. For a type-level marker to supply a default policy across all methods, the resolver must have **explicit rules**:
- Include public declared methods only or inherited methods too?
- Exclude static/bridge/synthetic methods?
- Is method-level opt-out allowed?
- If superclass/interface and concrete type conflict, which wins?

Likewise, annotations on parameters or type-uses do not automatically show up in `Method.getAnnotation`.

## 5. `@Retention`: Annotations Can Vanish Before Runtime Reads Them

Java supports:
- **`RetentionPolicy.SOURCE`:** only needed in source; not stored in the classfile per retention policy.
- **`RetentionPolicy.CLASS`:** stored in the classfile, but lacks a runtime reflection contract like `RUNTIME`.
- **`RetentionPolicy.RUNTIME`:** readable via reflection on the corresponding element at runtime.

If a runtime interceptor queries **`Method.getAnnotation(Observe.class)`**, the annotation must have **`RUNTIME` retention**. If the architecture only checks via a source processor, `SOURCE` may be the right choice.

However, choosing `RUNTIME` **does not fix** interface/implementation mismatches by itself, does not make proxies intercept raw target calls, and does not guarantee policies cannot be bypassed.

The checker should verify:
1. Does the annotation type have the expected retention?
2. Does the tool read source, classfile, or runtime elements?
3. If runtime, is it reading the right `Method`/`Type`/`Parameter`?
4. If bytecode transformations/introductions occur, how is metadata preserved/transformed?
5. Do reflection tests check the right element after compilation?

## 6. Interface Methods Differ from Implementation Methods

A classic example:

~~~java
interface BillingApi {
    @Observe("charge")
    String charge(String id);
}

class BillingImpl implements BillingApi {
    public String charge(String id) {
        return "charged:" + id;
    }
}
~~~

This is an illustrative snippet requiring `@Observe` declared. The annotation sits on the **interface method**. Calling **`BillingApi.class.getMethod(...).getAnnotation(Observe.class)`** sees it; **`BillingImpl.class.getMethod(...).getAnnotation(Observe.class)`** does not automatically contain method annotations from the interface.

Java **`@Inherited`** does not solve this. `@Inherited` concerns class-level annotations inherited via superclasses under matching APIs; it **does not copy method annotations automatically**, and does not perform interface-to-implementation annotation inheritance.

If an AOP proxy supplies the interface `Method` to the interceptor, a resolver reading the interface makes sense. If a weaver selects implementation method execution, the resolver needs to read metadata from the implementation or fall back to the interface per policy. **There is no universal resolution order shared by all AOP engines.**

### 6.1 Conflicts Across Metadata Sources

Suppose:
- Interface method has `@Observe("transfer")`.
- Implementation method has `@IgnoreObserve`.
- Class has a default observation annotation.

Those sources **do not reconcile automatically**. Decide:
- Can an explicit marker on the implementation override the interface contract?
- If yes, is opt-out allowed for security concerns?
- If multiple interfaces declare the same signature with different policies, reject it?
- Does a method overriding a superclass "inherit" policy via a custom resolver?
- With overloaded methods, does the resolver match exact parameter types?

A safe option for mandatory invariants is **fail fast** when declarations conflict, rather than picking arbitrarily based on reflection order.

## 7. Annotation Conflicts Are Policy Relationships

Two different annotation types on the same method can be syntactically valid:

~~~java
@Observe("refund")
@IgnoreObserve(reason = "manual")
String refund();
~~~

This is an illustrative snippet. If policy states one must observe and the other must skip, we have a **semantic conflict**.

However, **not every pair of annotations conflicts**. `@Observed` and `@Measured` can be two complementary concerns. A validator needs a **compatibility matrix**:

| Pair / Relationship | Potentially Valid? | Question to Answer |
| --- | --- | --- |
| `Observe` + `IgnoreObserve` | No if mutually exclusive | Reject or allow valid override? |
| `Observe` + `Measured` | Yes | What is advice order / unit of count? |
| `Retry` + `Transaction` | Conditionally | Does each attempt get its own transaction? |
| `Retry` + non-idempotent mutation | Risky | Dedup/idempotency and budget? |
| `Cache` + `Authorization` | Conditionally | Does authorization run before private cache hit? |
| Type policy + method policy | Conditionally | Is override rule allowed? |
| Interface policy + impl policy | Conditionally | Which metadata source takes precedence? |
| Two opposing precedence edges | No if both mandatory | Is there a cycle? |

A conflict checker may need to combine:
- Checking mutually exclusive pairs.
- Checking attribute values/uniqueness.
- Checking the precedence graph across multiple aspects.
- Checking security restrictions and forbidden combinations.

**Never use annotation order in source as advice order.** Advice order is determined by the precedence/weaving model, and must be tested across success, errors, short-circuits, and retries.

## 8. Complete Java 17 Example: Missing, Conflicting, and Misplaced Validator

The **`AnnotationRuleDemo.java`** program uses Java reflection and a custom policy. It defines one valid interface and one interface with errors:
- **ARC001:** a method in the contract lacks both `Observe` and `IgnoreObserve`.
- **ARC002:** two mutually exclusive annotations coexist.
- **ARC003:** `Observe` has a blank operation.
- **ARC004:** an annotation on an implementation method **is absent from the validated interface**.
- **ARC005:** an implementation-only annotation is invisible to an **interface-only metadata resolver**.

ARC001–ARC004 are **ERROR** under the example policy; ARC005 is **WARNING** prompting inspection/fixes. For mandatory security or auditing, an ineffective implementation-only annotation may also need elevation to `ERROR`.

The code **compiles and runs with JDK `--release 17`**, with no external library dependencies. Save as **`AnnotationRuleDemo.java`**:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;

public class AnnotationRuleDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE)
    @interface CheckedService {}

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface Observe { String value(); }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface IgnoreObserve { String reason(); }

    @CheckedService
    interface HealthyApi {
        @Observe("ping") String ping();
        @IgnoreObserve(reason = "low value") String health();
    }

    static final class HealthyImpl implements HealthyApi {
        public String ping() { return "pong"; }
        public String health() { return "ok"; }
    }

    @CheckedService
    interface BillingApi {
        @Observe("charge") String charge(String id);
        String status();
        @Observe("refund") @IgnoreObserve(reason = "manual") String refund();
        @Observe("") String report();
        @IgnoreObserve(reason = "low value") String health();
    }

    static final class BillingImpl implements BillingApi {
        public String charge(String id) { return "charged:" + id; }
        @Observe("status") public String status() { return "ready"; }
        public String refund() { return "refunded"; }
        public String report() { return "report"; }
        public String health() { return "ok"; }
        @Observe("internal") private String helper() { return "secret"; }
    }

    static List<String> validate(Class<?> api, Class<?> implementation) {
        List<String> issues = new ArrayList<>();
        if (!api.isAnnotationPresent(CheckedService.class)) {
            issues.add("ERROR ARC000 " + api.getSimpleName()
                    + ": missing @CheckedService");
        }

        Method[] interfaceMethods = api.getDeclaredMethods();
        Arrays.sort(interfaceMethods, Comparator.comparing(Method::getName));
        for (Method method : interfaceMethods) {
            Observe observed = method.getAnnotation(Observe.class);
            IgnoreObserve ignored =
                    method.getAnnotation(IgnoreObserve.class);
            if (observed == null && ignored == null) {
                issues.add("ERROR ARC001 " + method.getName()
                        + ": missing @Observe or @IgnoreObserve");
            } else if (observed != null && ignored != null) {
                issues.add("ERROR ARC002 " + method.getName()
                        + ": conflicting @Observe and @IgnoreObserve");
            } else if (observed != null && observed.value().isBlank()) {
                issues.add("ERROR ARC003 " + method.getName()
                        + ": blank operation");
            }
        }

        for (Method implMethod : implementation.getDeclaredMethods()) {
            Observe mark = implMethod.getAnnotation(Observe.class);
            if (mark == null) continue;
            try {
                Method contract = api.getMethod(
                        implMethod.getName(), implMethod.getParameterTypes());
                if (!contract.isAnnotationPresent(Observe.class)) {
                    issues.add("WARNING ARC005 " + implMethod.getName()
                            + ": implementation-only @Observe"
                            + " invisible to interface-only resolver");
                }
            } catch (NoSuchMethodException error) {
                issues.add("ERROR ARC004 " + implMethod.getName()
                        + ": @Observe on method absent from interface");
            }
        }
        issues.sort(Comparator.naturalOrder());
        return issues;
    }

    static void scenario(String name, Class<?> api, Class<?> implementation) {
        List<String> issues = validate(api, implementation);
        System.out.println("CASE " + name);
        issues.forEach(System.out::println);
        long errors = issues.stream()
                .filter(s -> s.startsWith("ERROR")).count();
        long warnings = issues.stream()
                .filter(s -> s.startsWith("WARNING")).count();
        System.out.println("RESULT " + (errors == 0 ? "PASS" : "FAIL")
                + " errors=" + errors + " warnings=" + warnings);
    }

    public static void main(String[] args) {
        scenario("valid", HealthyApi.class, HealthyImpl.class);
        scenario("invalid", BillingApi.class, BillingImpl.class);
    }
}
~~~

Compile/run with **JDK 17+**:

~~~bash
javac --release 17 AnnotationRuleDemo.java
java AnnotationRuleDemo
~~~

Verified stdout:

~~~text
CASE valid
RESULT PASS errors=0 warnings=0
CASE invalid
ERROR ARC001 status: missing @Observe or @IgnoreObserve
ERROR ARC002 refund: conflicting @Observe and @IgnoreObserve
ERROR ARC003 report: blank operation
ERROR ARC004 helper: @Observe on method absent from interface
WARNING ARC005 status: implementation-only @Observe invisible to interface-only resolver
RESULT FAIL errors=4 warnings=1
~~~

### 8.1 Why Does `HealthyApi` PASS?

**`ping()`** has `@Observe`, and **`health()`** has `@IgnoreObserve` with a reason. Both satisfy the rule requiring exactly one of the two. The implementation has no ineffective annotations checked. The result is **0 errors, 0 warnings**.

For a **mandatory** concern, do not copy the example opt-out as a policy allowing security checks to be skipped. This is only a model for observability with explicit exclusions.

### 8.2 ARC001: `status` Missing on Interface

**`BillingApi.status()`** declares neither option, violating the contract marked by `@CheckedService`. Having `@Observe` on **`BillingImpl.status()`** **does not fix** the omission on the interface if the resolver reads only interface methods.

This explains why `status` produces both `ARC001` and `ARC005`: they are two distinct pieces of evidence for **missing contract annotation** and **invisible implementation-only intent**.

### 8.3 ARC002: `refund` Conflicting

**`BillingApi.refund()`** carries both `@Observe` and `@IgnoreObserve`. Both markers are valid for Java's `METHOD` target, yet conflict under application policy. Never pick accidentally whichever annotation comes first in source.

### 8.4 ARC003: `report` Annotated Yet Misconfigured

**`BillingApi.report()`** has `@Observe("")`, so it is not missing a marker, yet the operation label is invalid. Value checking differs from presence checking. In practice, also constrain label length, format, cardinality, and sensitive data fields.

### 8.5 ARC004: `helper` Annotated Out of Scope

**`BillingImpl.helper()`** is private and has no corresponding method on the interface. In the **interface-only** example, that is a misplacement. With execution weaving capable of seeing other methods, the rule may need adjustment; `ARC004` is a rule of this **specific checking model**, not a Java restriction.

### 8.6 ARC005: Implementation-Only Marker

Implementation method `status` has `@Observe`, while the interface method lacks it. An interceptor reading only **the `Method` from an interface proxy** will miss the implementation marker. The warning directs developers toward the annotation placement policy or a metadata resolver supporting another contract.

### 8.7 Scope This Example Does Not Prove

This is a **reflection-based metadata validator**; it creates no proxies and weaves no method executions:
- It only inspects **methods declared on the specified interface**, not scanning the whole application.
- It does not yet check inherited interface methods or generic bridge methods.
- It does not check blank reasons on `@IgnoreObserve`; that can be added if policy requires.
- It does not prove aspects are registered or pointcuts are applied at runtime.
- It does not validate security principals, tokens, or tenant identities.

**A `PASS` from the validator is not proof advice executed.** To prove behavior, write integration tests calling methods across the instrumented boundary and assert hit counts, return values, exceptions, short-circuits, and bypass paths.

## 9. Checking at Compile Time, Startup, and Runtime

There are three complementary checking groups (plus bytecode checks):

| Phase | Good at Checking? | Does Not Prove by Itself |
| --- | --- | --- |
| **Compile-time/source** | `@Target`, `@Retention` policy, types, attributes, contract completeness via processor/analyzer | Correct target selected at runtime |
| **Post-compile/bytecode** | Classfile annotations, generated methods, introductions, post-weave structure | Every request is authorized |
| **Startup/reflection** | Effective runtime metadata, interface/implementation conflicts, configuration | Every call crosses the proxy |
| **Runtime integration** | Advice runs properly when join point occurs; result/error/cancellation | Entire artifact structure if coverage tests are insufficient |

An annotation processor can inspect certain annotation declarations at compile time and emit warnings/errors. However, a processor **does not automatically turn every method body into an around advice**. Runtime weaving or proxies remain a separate responsibility.

### 9.1 Fail Fast by Severity

For required metadata and definite violations, emit **ERROR** at build or startup. For signals that might still be valid under the model, emit **WARNING** with a clear scope.

Do not silently ignore errors because the system "still runs" in a test environment. If a mandatory validator is disabled, the honest status is **unchecked**, not `PASS`.

### 9.2 Actionable Diagnostics

A good diagnostic message contains:
- Stable ID and severity.
- Interface/type/method signature.
- Observed annotations and required annotations.
- Instrumentation/resolution boundary.
- Suggested fix or exception-request process.

Example:

~~~text
ERROR ARC001 BillingApi.status(): no observation choice
Observed: no @Observe and no @IgnoreObserve on interface method
Policy: @CheckedService requires exactly one choice per method
Suggestion: annotate interface method or change policy explicitly
~~~

This is an **explanatory diagnostic template**, not actual stdout of the demo.

## 10. `@Inherited`, `@Repeatable`, Meta-Annotations, and Overrides

### 10.1 `@Inherited` Does Not Apply to Method Overrides as Many Assume

Java `@Inherited` mainly relates to class-level annotations queried across a superclass hierarchy. It does not make interface method annotations automatically appear on implementation methods.

If you want annotations treated as inherited on methods, you need a **custom metadata resolver**, tested for superclasses, interfaces, overrides, and conflicts.

### 10.2 `@Repeatable`

When an annotation type has `@Repeatable` and an appropriate container, an element can hold multiple declarations of the same type. A resolver needing all of them typically uses **`getAnnotationsByType`**.

Do not assume a repeatable annotation means advice automatically runs multiple times. The contract may be a set of policies/labels while advice runs once.

Things to check:
- Are duplicate labels valid?
- Do two permissions combine with AND or OR?
- If a repeatable conflicts with a type-level default, what is precedence?
- Is code reading `getAnnotation` and silently missing elements inside the container?

### 10.3 Meta-Annotations

An annotation type can be decorated by another annotation; Java reflection **does not automatically** turn every meta-annotation into a direct annotation on the method using it.

If supporting composed annotations, the resolver must traverse the meta-annotation graph, guard against recursion/cycles, and handle attribute aliases, duplicate metadata, and precedence. Do not build a resolver assuming "an annotation somewhere in the graph acts as if placed directly."

## 11. Multiple Aspects and Conflicting Policies

A method can simultaneously be observed, audited, and timed with **no conflict whatsoever**. The issue is **composition semantics**:
- Which advice wraps which?
- If cache short-circuits, are inner metrics/audits invoked?
- If `Retry` calls continuation multiple times, do we count requests or attempts?
- If security advice sits inside a cache returning private data, is mandatory authorization bypassed?
- If an advice translates exceptions, does audit see the final outcome or original exception?
- If a method returns `CompletionStage`, is the success event recorded on stage return or completion?

A precedence graph with edges `A→B`, `B→C`, `C→A` is **impossible** if every edge means `A` must wrap `B`. Architecture validators can detect cycles prior to running.

Crucially, **the order annotations appear in source is not advice order**; rely only on published policies and test execution order.

## 12. Valid Annotations Yet Unintercepted

With proxy-based AOP:
- Calling through the proxy can trigger handlers/advice.
- Calling the raw target can **bypass the proxy**.
- In delegation models, self-invocation on the target may not pass through the proxy.
- Methods absent from the proxy interface cannot be dispatched as interface methods.
- Direct weaving mechanisms have a different join-point set.

Therefore **wrong placement** is not only wrong `@Target`, but also **placing an annotation on a point invisible to the mechanism in use**.

### 12.1 How to Analyze When Advice Does Not Run

~~~text
Did the method actually execute?
       |
       +-- No --> no join point occurrence, no advice expected
       |
       +-- Yes --> did the call cross an interception boundary?
                       |
                       +-- No --> coverage/bypass issue
                       |
                       +-- Yes --> did resolver see effective metadata?
                                       |
                                       +-- No --> retention/placement problem
                                       |
                                       +-- Yes --> did pointcut select it?
                                                       |
                                                       +-- No --> matcher problem
                                                       +-- Yes --> advice order,
                                                                  short-circuit,
                                                                  error/log filtering
~~~

Do not blindly edit annotations when logs are missing. The bug may sit in the call path, pointcut, or telemetry rather than annotation source.

## 13. Required Test Cases

| Case | Expectation |
| --- | --- |
| Required interface method properly annotated | PASS |
| Required method missing marker | Missing ERROR |
| `Observe` and `IgnoreObserve` on same method | Conflict ERROR |
| Blank or invalid operation value | Attribute ERROR |
| Marker on private method outside proxy interface | Placement violation per policy |
| Implementation-only annotation, interface-only resolver | Missing + warning/error on mismatch |
| `@Target` `METHOD` placed on `FIELD` | Compiler error |
| `SOURCE` retention when runtime reflection needs marker | Not visible at runtime |
| `@Inherited` on class vs method override | No mistaken inheritance inference |
| Two repeatable annotations | Resolver retrieves all values |
| Meta-annotation | Effective only if resolver supports it |
| Different interface and implementation annotations | Apply documented conflict policy |
| Overloaded methods | Distinguish signatures, not just names |
| Bridge/synthetic methods | Proper contract scope, no false missing errors |
| Bytecode introduction adding members | Verify pre/post-weave representation properly |
| Direct call bypassing proxy | Do not misreport false metadata |
| Self-invocation on target | Test actual coverage |
| Exception path | Advice preserves business error |
| Cache hit and short-circuit | Mandatory concerns not bypassed |
| Async completion | Do not confuse method return with completion |
| Concurrent invocations | No shared mutable `currentAnnotation`/`currentUser` |
| Validator skipped | Do not report false PASS |

Each fixture should have an **explicit oracle**: error ID, severity, location, advice count, or expected behavior. Avoid computing expected results by calling the very validator under test.

### 13.1 Test Valid Cases Too

An overly broad validator can flag missing annotations on every helper and block policy-permitted cases. Therefore always include:
- **Positive fixtures:** complete metadata, no conflicts, valid placement.
- **Negative fixtures:** missing/conflicting/misplaced.
- **Boundary fixtures:** inheritance, repeatables, overloads, generated methods, interface/implementation mismatches.
- **Behavior tests:** invoke via real proxy/weaving, observe advice, and verify returns/errors.
- **Security tests:** every protected path is enforced, not merely annotated.

## 14. Warnings, Errors, and Governing Policies in CI

| Finding | Appropriate Level |
| --- | --- |
| Missing annotation required for security | ERROR, fail closed |
| Direct conflict between mandatory options | ERROR |
| Invalid operation label | ERROR |
| Implementation-only annotation when resolver is interface-only | WARNING or ERROR if mandatory |
| Legacy annotation to phase out | WARNING |
| Annotation in location outside known capability | ERROR if intent certainly cannot apply |
| Potential false positive | Review the rule; do not fail blindly |

In CI:
1. Compiler checks syntax/`@Target`.
2. Source/type analyzer checks completeness and static constraints.
3. Weaving/instrumentation builds real structures if used.
4. Validator reads **effective metadata** after transformation when required by contract.
5. Integration tests verify **advice execution**.
6. Do not package artifacts when mandatory checks fail.

Test both **clean** and **incremental builds**, especially when metadata comes from generated sources, bridge methods, or structural introductions. A `PASS` when checkers were skipped is **invalid** as architectural evidence.

## 15. Security and Sensitive Data

An annotation named `@RequiresPermission` does not enforce authorization on its own. If the system allows skipping a required marker or an outer cache can short-circuit before permission checks, a bypass path is created.

Measures:
- Keep permission-checking boundaries **trustworthy**, not relying solely on voluntary metadata.
- Missing or conflicting required annotations must fail per policy.
- Do not use logging guards to skip mandatory security/audits.
- Verify identity from authenticated sources; do not treat self-declared trace IDs or tenant strings as authority.
- Never log raw args, tokens, passwords, PII, or payloads just to diagnose the validator.
- With async, distinguish returning a stage from successful completion and whether privileges remain valid at execution time.
- Test direct/proxy calls, cache hits, denied requests, exceptions, and retries.

Validators protect **configuration quality**; runtime checks protect **actual behavior**.

## 16. AOP Annotation Validation Checklist

- [ ] Accurately identify APIs/types/methods in mandatory scope.
- [ ] Define missing policy and whether opt-out is allowed.
- [ ] Define mutually exclusive pairs and acceptable precedence.
- [ ] Validate required attributes such as nonblank operations and data bounds.
- [ ] Set `@Target` to the right element kind; add semantic placement rules.
- [ ] Choose `@Retention` matching where metadata is read.
- [ ] Define interface/implementation/superclass/type metadata resolution.
- [ ] Do not rely on `@Inherited` for method/interface annotations.
- [ ] Verify repeatable/composed annotations when supported by the resolver.
- [ ] Know the interception model: call, execution, proxy, weaving.
- [ ] Check whether annotated private/static/helper/constructor elements are actually instrumented.
- [ ] Report diagnostics with ID, severity, method/signature, and suggestions.
- [ ] Thoroughly test valid, missing, conflicting, misplaced, and blank-value cases.
- [ ] Test overloads, overrides, inherited interfaces, bridge/generated methods.
- [ ] Test direct calls, self-invocation, short-circuits, exceptions, and async.
- [ ] Distinguish metadata validation from runtime enforcement.
- [ ] Disallow annotation opt-outs from dropping mandatory security/audits.
- [ ] Ensure validators are not skipped in CI; clean/incremental builds stay consistent.
- [ ] Measure metadata resolver overhead/caching when applied broadly.
- [ ] Never store request-specific state in shared aspects or metadata caches.

## 17. Common Misconceptions

1. **`@Target(METHOD)` means the method must be public.** False; private methods are methods too.
2. **Having an annotation makes advice run automatically.** False; pointcuts and weaving/interception are needed.
3. **`RUNTIME` retention means every method invocation is selected.** No, it only lets reflection see the marker on the matching element.
4. **`@Inherited` applies automatically to method overrides in interfaces.** No.
5. **Annotations on interfaces appear automatically on implementation methods.** No.
6. **Implementation-only markers are always read by JDK interface proxies.** No.
7. **Two annotations on a method always conflict.** Only when they conflict under the relevant policy.
8. **The Java compiler catches all semantic conflicts automatically.** No, the compiler mainly checks language rules.
9. **Having an Ignore marker is valid for every concern.** Not for mandatory security/audits.
10. **No logs means the method has no annotation.** Coverage/pointcuts/log sinks could be misconfigured.
11. **A reflection checker is a bytecode weaver.** No.
12. **One `PASS` proves all call paths are protected.** No.
13. **A type-level marker is automatically inherited down to every method.** Needs a resolver policy.
14. **Repeatable annotations force advice to run multiple times.** No.
15. **Static analyzers always know all dynamic targets/reflection calls.** No.
16. **Only test violations; no need for valid fixtures.** Prone to false positives.
17. **Multiple aspects can be ordered by annotation appearance order.** No.
18. **Shared aspects should hold `currentUser` in a field.** Risks data races/cross-request contamination.

## 18. Review Questions

**Question 1.** An interface is marked `@CheckedService`, yet a method carries neither `Observe` nor `IgnoreObserve`. Under the example policy, which error?

**Answer:** `ARC001`, missing annotation on an operation belonging to a required contract.

**Question 2.** A method has both `@Observe` and `@IgnoreObserve`. Can Java compile it?

**Answer:** Yes, it can compile because both annotation types allow `METHOD`; the business rule emits `ARC002` conflict.

**Question 3.** An annotation sits on a private helper in a system using only interface proxies. Is that a Java syntax error?

**Answer:** No. `@Target(METHOD)` permits it, yet it is wrong placement for the interception boundary so it can emit `ARC004`.

**Question 4.** An implementation method has `@Observe`, while the corresponding interface method lacks it. Does an interface-only resolver see the implementation annotation automatically?

**Answer:** No. Move the annotation or choose another resolver policy. The demo emits missing `ARC001` and warning `ARC005`.

**Question 5.** Does `@Retention(RUNTIME)` ensure an annotation on the implementation appears automatically on the interface `Method`?

**Answer:** No. Retention only determines whether metadata can be read on the exact element; it does not copy across method declarations.

**Question 6.** Does `@Inherited` propagate an annotation on an interface method into an implementation override?

**Answer:** No, because `@Inherited` does not provide those semantics.

**Question 7.** How does a method with `@Observe("")` differ from an unannotated one?

**Answer:** It has the marker with an invalid config value, `ARC003`; unannotated is missing `ARC001`.

**Question 8.** If a required authorization annotation exists yet a call bypasses the proxy, is access guaranteed to have been checked?

**Answer:** No. Enforcement at a trusted boundary and integration tests for bypass paths are required.

**Question 9.** Is a startup validator `PASS` enough to confirm advice is invoked for annotated methods?

**Answer:** Not yet. It checks metadata; behavior tests on the real interception boundary are required.

**Question 10.** When a checker emits no errors, what should you ask first?

**Answer:** Did the rule actually run, did it inspect the right source/effective metadata, and did it check all methods/join points in the contract?

## 19. Conclusion

**Checking for missing, conflicting, or misplaced annotations** is a problem of designing a **metadata contract** alongside real AOP interception capability:
- **Missing:** identify which elements must be annotated.
- **Conflicting:** detect incompatible policies and values.
- **Misplaced:** distinguish valid Java `@Target` from methods/types that real interceptors can observe.
- **Right source:** resolve annotations clearly across interfaces, implementations, hierarchies, and retentions.
- **Right behavior:** verify join points, advice, results, exceptions, security, and coverage.

**Remember:** annotations are **intent**, not enforcement by themselves. A good metadata validator catches invalid configuration early, while interception/runtime tests prove the concern was enforced on the required execution paths.
