# Reading Configuration Values from Annotations in Advice — Aspect/AOP

In **Aspect-Oriented Programming (AOP)**, an **advice** may need per-interception-point configuration: business group names for logs, tracking levels, whether results may be recorded, latency thresholds, strategies for picking safe fields, or audit policy codes. Hardcoding all this information inside the advice body using method-name comparisons quickly becomes unmaintainable.

**Annotations** allow attaching **typed metadata** to a declaration. For instance, a method might carry an annotation such as `@Observe(category = "inventory", logReturn = false)`. When a matching join point is intercepted, the advice can **receive the annotation bound by the AOP tool**, or **read the annotation via Java reflection**, and then use its values under a defined contract.

The key is separating three questions:

1. **Which points are selected?** A pointcut may select annotated methods or method executions within a target set.
2. **Which annotation values are read?** Annotations on the interface-declared method or the implementation method, on the class, parameter, or inherited annotations? Lookup rules must be explicit.
3. **What is the advice permitted to do with those values?** For instance, `logReturn=true` must not become license to log secret tokens, and `maxAttempts=3` does not automatically mean every transaction is safe to retry.

Thus, **reading configuration from annotations in advice** bridges **program metadata** and **controlled cross-cutting behavior**. This article presents **general** basic and advanced Aspect/AOP concepts. When showing pointcut syntax specific to an AOP language, it labels it explicitly. The complete example uses **Java 17 and a JDK dynamic proxy** to simulate calling advice, without claiming to be a weaver covering all join points.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Create annotations containing typed **annotation elements**, default values, and placement restrictions.
2. Distinguish `@Retention(SOURCE)`, `CLASS`, `RUNTIME`; understand why runtime reflection typically requires `RUNTIME`.
3. Distinguish `@Target(METHOD)`, `TYPE`, `PARAMETER`, and other targets in Java.
4. Read configuration via `getAnnotation`, `getDeclaredAnnotation`, `getAnnotationsByType`, or via annotation binding in pointcuts when supported by the tool.
5. Handle cases where the method declared on an **interface** differs from the concrete method on the **implementation class**, especially with proxies.
6. Specify precedence among implementation/interface/type annotations and fallbacks, avoiding reading the wrong value.
7. Check defaults, invalid values, repeatable annotations, meta-annotations, inheritance, and reflection on generic/bridge methods.
8. Read configuration **safely**: without exposing sensitive data, without letting arbitrary flags disable mandatory policies.
9. Identify limits of **compile-time/weaving**, proxies, modules, class loaders, self-invocation, and caching.
10. Write, run, and analyze a Java 17 program demonstrating reading annotations in advice while preserving results and errors.
11. Design tests for annotated points, unannotated points, missing runtime retention, override/fallback, errors, and concurrency.

## 2. What Is an Annotation, and What Is It Not?

In Java, an annotation type is declared with `@interface` and provides **typed data elements**:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface OperationTag {
    String category() default "general";
    boolean logReturn() default false;
    int slowThresholdMs() default 100;
    String[] tags() default {};
}
```

This is a **valid declaration snippet** but not a standalone program with `main`. Expressions like `category()` and `logReturn()` are **annotation elements**; when reading an annotation instance, Java provides these methods to retrieve values. They are not mutable instance fields that can be arbitrarily modified after reading.

Used on a method:

```java
@OperationTag(
    category = "inventory",
    logReturn = false,
    slowThresholdMs = 250,
    tags = {"read", "internal"}
)
public String load(String sku) {
    return "item:" + sku;
}
```

This is an **illustrative method snippet**; it will not compile as a standalone file without an enclosing class.

What annotations **do not do on their own**:

- Do not run advice simply by existing.
- Do not create pointcuts, weaving, or proxies.
- Do not guarantee authorization, logging, transactions, or retries.
- Do not automatically change whenever an external config file changes: annotation values are typically **metadata shipped with compiled code**.
- Do not automatically "propagate" from interface methods to implementation methods according to whatever rule the author hopes for.
- Do not self-validate safe values; `slowThresholdMs = -10` still must be caught if the contract forbids negatives.

**Annotations are a metadata source; AOP logic decides how to select, read, validate, and use that source.**

## 3. Allowed Elements and Values in Annotations

Annotation elements in Java are permitted to have eligible types such as primitives, `String`, `Class`, enums, other annotation types, and one-dimensional arrays of permitted types. Do not arbitrarily declare `List<String>` as an annotation element and assume the compiler accepts it.

Example:

```java
enum Sensitivity { PUBLIC, INTERNAL, RESTRICTED }

@interface RecordPolicy {
    String category();
    Sensitivity sensitivity() default Sensitivity.INTERNAL;
    Class<?> serializer() default Object.class;
    String[] labels() default {};
}
```

These are illustrative declarations without `main`. If an element **has no default**, annotation usage sites must provide it per Java rules. If it has a default, advice reads the value defined under the annotation contract without writing manual `if` fallbacks at every usage site.

### 3.1. Default Does Not Mean "Absent"

With:

```java
@interface TraceRule {
    String group() default "general";
    boolean revealResult() default false;
}
```

The declarations `@TraceRule` and `@TraceRule(group = "general", revealResult = false)` can give advice **the exact same element values**. An advice calling `rule.group()` sees `"general"` in both cases.

If the design must distinguish **"caller omitted"** from **"caller explicitly set the default"**, default annotation elements do not carry that flag by themselves. You need another contract, such as a meaningful sentinel, separate annotations, or explicit configuration; do not infer value origin from ordinary runtime data.

### 3.2. Configuration Values Must Be Validated

Even though the compiler checks types, it does not know whether `slowThresholdMs=-1` makes business sense. Enforce constraints:

- `category` must not be blank if it is a metric key.
- `slowThresholdMs` must be non-negative and within a reasonable budget.
- `logReturn` applies only to results classified as safe.
- `tags` should limit count/length and avoid cardinality explosion.
- `Class<?>` should only be used as a strategy type after checking compatibility and instantiation permissions.

Do not use annotations as a channel to load untrusted code just because they were compiled.

## 4. `@Retention` Determines Runtime Readability

For **advice reading configuration via Java Reflection at runtime**, the annotation type must usually declare `@Retention(RetentionPolicy.RUNTIME)`. If `@Retention` is omitted, the default is `CLASS`; `SOURCE` is also not exposed by reflection. This does not rule out a compiler/binary weaver reading `SOURCE` or `CLASS` metadata at **another stage**.

For example, observation needing an annotation instance to read config elements:

```java
Observe mark = method.getAnnotation(Observe.class);
```

The value `mark` can still be `null` even when the annotation appears in source if the resolver reads **the wrong declaration**. Clarify whether the method belongs to the interface or implementation. `@Target(METHOD)` only permits placement on method declarations; `@Target(TYPE)`, `PARAMETER`, and `TYPE_USE` express other locations requiring corresponding reading APIs (`Class.getAnnotation`, `getParameterAnnotations`, `AnnotatedType`).

**Specific to reading configuration:** before invoking elements like `mark.operation()`, know which precedence policy resolves the annotation; if not found, choose an explicit default/failure policy rather than silently applying an arbitrary rule. If advice is mandatory for security or auditing, do not treat `null` as a reason to automatically skip the control. `@Retention` and `@Target` should be declared explicitly so callers know where valid configuration can be supplied.

## 5. Two Ways to Pass Annotations into Advice

### 5.1. Binding Directly in the Pointcut When Technology Supports It

Some AOP languages allow a pointcut to check for an annotation at a join point and **bind** the annotation instance to an advice parameter. Pseudocode:

```text
pointcut: methodExecutionHasAnnotation(Observe config)

before(config):
    validate(config)
    record(config.category())
```

This is **intentional pseudocode**, not a universal API of Java or all AOP. In a tool supporting annotation pointcuts and binding, this avoids having advice guess which method carries the annotation. Still, you must understand **on which declaration the annotation is evaluated**, binding capabilities for class/method/parameter, and weaving limits.

An example of **AspectJ-specific syntax**, requiring matching declarations/types and an AOP compiler/weaver, not runnable with plain `javac`:

```java
// Observe is an annotation type with @Retention(RUNTIME) and @Target(METHOD).
public aspect ObservationAspect {
    before(Observe cfg):
        execution(* *(..)) && @annotation(cfg) {
        System.out.println("Category = " + cfg.category());
    }
}
```

This illustrates the semantics of **binding an annotation at an execution join point**. Do not infer that an annotation placed only on an interface method is guaranteed to bind when the weaver selects **implementation execution**. Pointcut declaration rules, dispatch, and actual weaving decide the outcome.

### 5.2. Reading via Reflection Inside Advice/Interceptors

When the AOP mechanism provides `Method` or join-point data, advice can call reflection:

```java
Observe config = method.getAnnotation(Observe.class);
if (config != null) {
    String category = config.category();
    boolean logReturn = config.logReturn();
}
```

This is an **illustrative snippet**, assuming variable `method` and annotation `Observe`. Its advantage is using familiar Java APIs, yet you must check:

- Is `method` from a proxy interface or concrete class?
- Does the metadata have `RUNTIME` retention?
- Does an implementation override declare a different annotation?
- Is the annotation placed on the class, method, or parameter?
- Is the method synthetic/bridge or declared on a superclass?
- Is access to the class/method restricted by modules/classloaders?
- Does the AOP mechanism actually route the call through this advice?

**Reading a `Method` with the right name is not always enough.** A corresponding method on an interface and a method on an implementation are **two distinct declarations**, so they can carry different metadata.

## 6. Getting the Right Method: Interface and Implementation

With a JDK dynamic proxy, `InvocationHandler.invoke(proxy, method, args)` usually receives a `Method` belonging to **the interface the proxy exposes**. Calling only `method.getAnnotation` may miss an annotation placed **solely on the implementation**.

Example:

```java
interface Store {
    void save(String id);
}

class StoreImpl implements Store {
    @Observe(category = "database-write")
    public void save(String id) {}
}
```

This snippet illustrates a pair of declarations; `Observe` must be defined. Inside `InvocationHandler`, `method` corresponding to `Store.save` may lack the annotation, while `StoreImpl.save` has it.

A simple strategy for **public methods with identical parameter types**:

```java
Method implementationMethod =
    target.getClass().getMethod(
        interfaceMethod.getName(),
        interfaceMethod.getParameterTypes());

Observe config = implementationMethod.getAnnotation(Observe.class);
if (config == null) {
    config = interfaceMethod.getAnnotation(Observe.class);
}
```

This is a snippet assuming `target`, `interfaceMethod`, type `Observe`, and reflection imports. It expresses an **application-designed precedence rule**: implementation annotations take precedence, and if absent, the interface annotation is taken. This is **not a mandatory default rule** across all AOP.

### 6.1. Why Not Use Method Name Alone?

If the target has overloads:

```java
void process(String id);
void process(String id, boolean dryRun);
```

then `getMethod("process", parameterTypes)` needs the exact parameter types list. Using `getName()` alone or picking the first method via a stream can read the wrong overload's annotation.

Advanced concerns also include **varargs**, generic erasure, covariant returns, bridge/synthetic methods, and inherited methods. Java reflection may return a `Method` of a declaration different from where configuration was actually defined; a concrete lookup contract is needed.

### 6.2. Interface Annotations Do Not Auto-Inherit to Implementation Methods

In standard Java, an annotation on a method declared in an interface **does not automatically appear** when querying:

```java
implementationMethod.getAnnotation(Observe.class)
```

If the implementation does not declare that annotation itself, the result can be `null`. Therefore, if the interface should serve as a fallback, perform an **explicit lookup** or use the AOP tool's own metadata resolution capabilities if available.

### 6.3. Rules When Multiple Interfaces Exist

A class may implement two interfaces both containing a method with the same signature yet different annotations. A JDK proxy can receive a `Method` corresponding to one interface under the proxy's duplicate-method rules; it does not automatically know which interface the caller cast the proxy to.

If two annotations contradict each other, do not arbitrarily pick "whichever interface came first." Decide **a unified contract for the method**, or detect the conflict and reject the configuration; for mandatory security policies, never infer `ALLOW` from a conveniently located annotation.

## 7. Metadata Precedence Order Must Be a Contract

There are many possible locations:

1. Annotation attached directly to the **implementation method**.
2. Annotation attached directly to the **interface method**.
3. Annotation on the **implementation class**.
4. Annotation on the **interface type**.
5. Annotation from a **superclass or overridden method**.
6. Annotation on a **package/module** or external configuration source.
7. Annotation default values or policy defaults.

There is no single automatic order for all cases. **Publish the precedence order** and test each case.

Example of a convention for observation advice:

```text
implementation method annotation
  -> matching interface method annotation
  -> implementation class default annotation
  -> local observer default
```

If allowing "implementation overrides interface," check whether that policy makes sense in your organization: if an interface annotation expresses a **mandatory requirement**, letting an implementation disable it with `enabled=false` can break invariants. Rules for **optional telemetry** can differ completely from rules for **mandatory audit/authorization**.

### 7.1. Separate "No Annotation" from "Disabled Configuration"

Two cases:

- Method **has no annotation**.
- Method has `@Observe(enabled = false)`.

They are not necessarily identical. The first may mean **outside the pointcut**; the second may mean **within policy scope but explicitly opting out of observation**. For security/audit, disabling must be approved by the policy owner; do not let an annotation from an untrusted module declare itself exempt from a guard.

### 7.2. Consistency Between Pointcut and Lookup

A subtle bug: the pointcut only matches annotations **on the interface**, yet advice only reads **the implementation method**. Then:

- The pointcut matches, yet advice sees `null`.
- Advice defaults wrongly and skips configuration.
- Or the real point is not selected because the tool evaluates a different declaration.

Define clearly **which rule selects the join point** and **which rule retrieves the annotation instance**, and verify the two steps align.

## 8. Runnable Java 17 Example: Advice Reading Runtime Configuration

The following program illustrates **in a single example**:

- An `@Observe` annotation with `RUNTIME` retention, method-only target, containing `category`, `logReturn`, and `tags`.
- A `fetch` method annotated **only on the interface**; advice reads it via fallback.
- A `save` method annotated on both interface and implementation; **implementation takes precedence** per custom rule.
- A `reject` method annotated **only on the implementation**, where target throws an error; advice reports the error and rethrows the original.
- A `plain` method with no annotation, so the handler invokes the target directly without advice output.
- Safe result `saved:B2` is printed only when `logReturn=true`; `fetch`'s result is not printed inside advice.
- Calls through the **JDK dynamic proxy** are intercepted; the example does not directly weave the target class.

**Note:** the program uses `System.out` for deterministic stdout. Logging the result relies on simulated non-sensitive data; in real systems, check classification/redaction/retention before allowing result printing. This is not a durable security or audit example.

Create the file `AnnotationConfigAdviceDemo.java`:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.Arrays;

public class AnnotationConfigAdviceDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    public @interface Observe {
        String category() default "general";
        boolean logReturn() default false;
        String[] tags() default {};
    }

    public interface Gateway {
        @Observe(category = "read", tags = {"public", "safe"})
        String fetch(String id);

        @Observe(category = "interface-write")
        String save(String id);

        String reject(String id);
        String plain();
    }

    public static final class GatewayImpl implements Gateway {
        @Override
        public String fetch(String id) {
            System.out.println("TARGET fetch " + id);
            return "value:" + id;
        }

        @Override
        @Observe(category = "impl-write",
                 logReturn = true, tags = {"mutation"})
        public String save(String id) {
            System.out.println("TARGET save " + id);
            return "saved:" + id;
        }

        @Override
        @Observe(category = "reject")
        public String reject(String id) {
            System.out.println("TARGET reject " + id);
            throw new IllegalArgumentException("blocked:" + id);
        }

        @Override
        public String plain() {
            System.out.println("TARGET plain");
            return "no-advice";
        }
    }

    static Observe configuration(
            Method interfaceMethod, Class<?> targetClass) {
        final Method implementation;
        try {
            implementation = targetClass.getMethod(
                    interfaceMethod.getName(),
                    interfaceMethod.getParameterTypes());
        } catch (NoSuchMethodException error) {
            throw new IllegalStateException(
                    "implementation method not found", error);
        }

        Observe local = implementation.getAnnotation(Observe.class);
        return local != null
                ? local
                : interfaceMethod.getAnnotation(Observe.class);
    }

    static Object invokeTarget(
            Method method, Object target, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException wrapped) {
            throw wrapped.getCause();
        }
    }

    static Gateway wrap(Gateway target) {
        return (Gateway) Proxy.newProxyInstance(
                Gateway.class.getClassLoader(),
                new Class<?>[] { Gateway.class },
                (proxy, method, args) -> {
                    if (method.getDeclaringClass() == Object.class) {
                        return invokeTarget(method, target, args);
                    }

                    Observe cfg = configuration(method, target.getClass());
                    if (cfg == null) {
                        return invokeTarget(method, target, args);
                    }

                    String category = cfg.category();
                    if (category.isBlank()) {
                        throw new IllegalStateException("blank category");
                    }

                    System.out.println("ADVICE before " + category
                            + " tags=" + Arrays.toString(cfg.tags()));

                    try {
                        Object result = invokeTarget(method, target, args);
                        if (cfg.logReturn()) {
                            System.out.println("ADVICE return " + result);
                        }
                        return result;
                    } catch (Throwable error) {
                        System.out.println("ADVICE throw "
                                + error.getClass().getSimpleName());
                        throw error;
                    } finally {
                        System.out.println("ADVICE finally " + category);
                    }
                });
    }

    public static void main(String[] args) {
        Gateway port = wrap(new GatewayImpl());

        System.out.println("CALL " + port.fetch("A1"));
        System.out.println("CALL " + port.save("B2"));

        try {
            port.reject("C3");
        } catch (IllegalArgumentException error) {
            System.out.println("CALL_ERROR " + error.getMessage());
        }

        System.out.println("CALL " + port.plain());
    }
}
```

Compile and run with JDK 17 or higher:

```bash
javac -encoding UTF-8 AnnotationConfigAdviceDemo.java
java AnnotationConfigAdviceDemo
```

**Exact expected stdout**:

```text
ADVICE before read tags=[public, safe]
TARGET fetch A1
ADVICE finally read
CALL value:A1
ADVICE before impl-write tags=[mutation]
TARGET save B2
ADVICE return saved:B2
ADVICE finally impl-write
CALL saved:B2
ADVICE before reject tags=[]
TARGET reject C3
ADVICE throw IllegalArgumentException
ADVICE finally reject
CALL_ERROR blocked:C3
TARGET plain
CALL no-advice
```

### 8.1. Why Can `fetch` Read the Annotation?

`Gateway.fetch` has `@Observe(category="read", ...)`; implementation `GatewayImpl.fetch` has no annotation. Inside the handler, `configuration` looks up the target's method, tries getting the annotation on the implementation (receives null), and then **falls back to the interface method** supplied by the proxy.

Therefore `ADVICE before read ...` appears. `logReturn` takes its default `false`, so there is no `ADVICE return value:A1` line, even though the caller still receives `value:A1`.

### 8.2. Why Does `save` Use `impl-write` Instead of `interface-write`?

Both interface and implementation carry `@Observe`. The `configuration` function sets **implementation precedence**; since the local annotation is non-null, it is returned immediately.

Hence the label is `impl-write` and `logReturn=true`, causing advice to print `saved:B2`. This is a **rule designed by the example**, not a rule enforced by all AOP frameworks.

### 8.3. Why Does `reject` Still Run Advice and Return the Original Error?

`Gateway.reject` is unannotated, whereas `GatewayImpl.reject` has `@Observe(category="reject")`. The lookup function finds the annotation on the implementation, so advice applies.

The target prints `TARGET reject C3` and throws `IllegalArgumentException("blocked:C3")`. `Method.invoke` wraps the target exception in `InvocationTargetException`; `invokeTarget` extracts `getCause()`, advice records the error type, and then **rethrows that exact error**. The caller catches the exact `IllegalArgumentException`. `finally` still runs on the throw path.

### 8.4. Why Does `plain` Have No ADVICE Lines?

This method lacks annotations on both interface and implementation. `configuration` returns `null`, and the handler delegates straight to the target. Thus `TARGET plain` appears before `CALL no-advice`, with no advice messages.

### 8.5. Limitations to Recognize

- The handler uses a JDK dynamic proxy; **direct** calls `new GatewayImpl().save(...)` bypass the proxy and do not run advice.
- The handler demonstrates public methods on an interface. It does not automatically intercept field access, constructors, private methods, or target self-invocations.
- Looking up interfaces via the proxy `Method` only handles simple cases; it does not resolve conflicts among multiple interfaces with the same method signature.
- `targetClass.getMethod` finds public methods; if production code involves bridge methods, generic signatures, interface defaults, or multiple overloads, a more accurate resolver and tests are needed.
- `configuration` uses reflection on every invocation for clarity; high-throughput apps can safely cache metadata per method and class with proper concurrency/loader lifecycle structures.
- The example has no async, transactions, retries, durable audit, or failing loggers. Those policies do not appear automatically from `@Observe`.
- `logReturn=true` **is not permission to log any payload**. Sensitive data and privacy policies must be verified independently.
- `category.isBlank()` checks only a simple constraint; production should also check length, allowed values, and other metadata.
- The handler does not support multiple simultaneous policies, pointcut precedence, or non-annotation selectors; those relationships belong to broader design.

## 9. `getAnnotation`, `getDeclaredAnnotation`, `getAnnotationsByType`

Metadata reading APIs do not all have the exact same meaning.

| API | Meaning to Note |
| --- | --- |
| `element.getAnnotation(A.class)` | Retrieves annotation `A` per Java rules for the reflected element, or null |
| `element.getDeclaredAnnotation(A.class)` | Inspects annotations **directly** on the declaration per API rules |
| `element.getAnnotations()` | Lists annotations present per element semantics |
| `element.getDeclaredAnnotations()` | Only directly declared annotations |
| `element.getAnnotationsByType(A.class)` | Useful for **repeatable annotations**, considering containers and some inheritance rules |
| `method.getParameterAnnotations()` | Annotations on each parameter declaration |
| `method.getAnnotatedReturnType()` | Type-use annotations on the return type, if present |

### 9.1. `@Inherited` Does Not Make Method Annotations Auto-Inherited

`@Inherited` in Java applies to annotation types used on **classes** under class/subclass annotation inheritance semantics. It **does not cause annotations attached to interface methods or overridden methods to appear automatically** when reading the implementation method.

For example, a subclass inheriting a method implementation does not mean an overriding method's annotation is "transferred" arbitrarily. Relying solely on `@Inherited` and skipping interface/supermethod lookups will cause configuration bugs.

Nor should you assume an annotation on an interface type counts as an inherited annotation on an implementing class: review `AnnotatedElement` rules and design fallbacks explicitly if needed.

### 9.2. Repeatable Annotations

An annotation marked `@Repeatable(Container.class)` can appear multiple times in the same place if the container is declared validly. When wanting to read **all configuration entries**, `getAnnotationsByType(A.class)` is more suitable than a single `getAnnotation(A.class)`.

Example of intended metadata:

```java
@Tag("finance")
@Tag("critical")
void process() {}
```

This snippet **only illustrates usage**, without defining `@Tag`, container, or class, so it cannot run standalone. You must define **the order and merge rule** for multiple configs: do they accumulate or does the second overwrite the first? If two `@RetryPolicy` entries have different max attempts, do not pick one at random.

### 9.3. Meta-Annotations Are Not Scanned Recursively by Default

An annotation `@CriticalOperation` can itself carry `@Observe(category="critical")` if the annotation target allows applying to annotation types. However:

```java
method.getAnnotation(Observe.class)
```

does not guarantee **tracing through annotations on another annotation type** to find `Observe` in all cases. You need explicit meta-annotation lookup code with clear rules, or a library/tool capability that has been verified.

Questions to define: how many levels to scan, how to handle meta-annotation cycles, which annotation values win, and whether attribute aliasing is supported? There is no universal alias/merge mechanism created by Java reflection for all annotations.

## 10. Contract-Style Configuration or Just a Hint?

Not all metadata values have the same trust level.

**Observation hints:** `category="inventory"`, `samplePercent=20`, `logReturn=false`. They can govern observation level **as long as** they do not bypass mandatory obligations.

**Mandatory constraints:** `requiresAuthorization=true`, `auditRequired=true`, or `maxRetries` on a sensitive operation. If an annotation can be placed/edited by a party without policy authority, do not allow it to disable a mandatory guard by default.

### 10.1. Do Not Place Access Control Solely in a Boolean Annotation

If a method declares `@ProtectedOperation(enabled=false)`, that does not prove the operation is permitted to run without permission checks. Identify **the trusted source of policy**, mandatory enforcement boundaries, and how missing or invalid annotations are handled.

For guards, "missing annotation" may need to **fail closed** rather than "skip aspect" if that boundary must always be controlled.

### 10.2. Log Configuration Can Also Cause Data Leaks

`@Observe(logReturn=true)` sounds convenient, yet a method might return health data, credentials, accounts, or objects containing sensitive fields. Calling `toString()` indiscriminately can expose data or throw errors.

Design:

- An allowlist of result types permitted for logging.
- Masking/redaction per schema and caller/sink privileges.
- Limits on length, rate, cardinality, and retention.
- Do not log raw `Throwable.getMessage()` if it contains sensitive payloads.
- Do not print all `args` just because an annotation enables a flag.
- Logger error rules so observer failures do not alter target return/throw when the observer is optional.

In the Java example, the string `saved:B2` is assumed safe for educational purposes; it is not advice to log arbitrary results.

## 11. Validation: When, and What to Do When Invalid?

There are three common strategies:

1. **Compile-time/build validation:** tools check annotations are in valid places and values satisfy constraints detectable early.
2. **Startup validation:** scans managed join points, detecting blank/semantically invalid configs before serving traffic.
3. **Per-invocation validation:** checks when advice runs; useful when target/metadata are dynamic, but carries runtime cost and late errors.

Not every system can scan all classes at startup, especially with dynamic proxies/modules/plugin loaders. Combine **real evidence** rather than claiming full coverage from one scan step.

### 11.1. Failure Rules Must Fit the Policy

If a telemetry annotation has `category=""`:

- You can reject module startup if invalid config is a developer bug.
- Or emit a degraded signal and skip recording samples **if** telemetry is genuinely optional and the contract permits it.

If a mandatory access-control annotation is invalid:

- Never fall back to `ALLOW`.
- Reject the operation, report the config error, and fix through a trusted process.

**Do not wrap everything in a broad `catch (Throwable)` that swallows errors and proceeds to target for all annotations**, as that can mask policies meant to fail closed.

### 11.2. Handling Defaults When Evolving Annotation Versions

When adding a new element to an annotation used across many modules, providing a valid default helps compatibility. However, changing a default's meaning can alter the behavior of **all already-annotated methods**.

If a new element **lacks a default**, older declarations may fail the contract on recompile. With class files compiled against different annotation versions, metadata/runtime errors like `IncompleteAnnotationException` can occur when reading missing elements under certain conditions.

Check binary/source compatibility and test the real deployed artifacts, not only unit tests where all classes are rebuilt together.

## 12. Annotations and Advice Binding Parameters

An advice usually needs **two kinds of data**:

- **Metadata**: annotation instance containing category, threshold, mode, tags.
- **Invocation data**: method, target, args, return type, exception, start time, call context.

Do not confuse `@Observe(category="A")` with a `category` argument passed by a caller at runtime. The annotation is **declaration metadata**; `args` belong to the **runtime invocation**.

Pseudocode:

```text
advice around join point:
    config = resolveAnnotation(joinPoint)
    validate(config)
    started = monotonicClock()
    try:
        result = proceed exactly once
        if config permits safe result recording:
            record(result)
        return result
    catch original error:
        recordSafeFailure(error)
        rethrow original error
    finally:
        recordDuration(config, monotonicClock() - started)
```

This is **pseudocode**; there is no universal API named `proceed` across all technologies. It applies only where advice is actually attached.

### 12.1. Thresholds and Clocks

If an annotation specifies `slowThresholdMs=250`, measure elapsed time with a suitable **monotonic** source such as `System.nanoTime()` to compare durations, rather than subtracting wall-clock timestamps that can jump on clock adjustments.

Watch for overflow/unit conversion, and only conclude "slow" according to whether policy defines measuring **synchronous method execution** or **future completion**. For methods returning `CompletableFuture`, returning the future does not mean the work is done.

### 12.2. Exception Contract

An observation aspect should not use annotation values to arbitrarily turn business errors into `null`. If the target throws, advice should preserve the exception per contract. If the logging backend throws, handle **logging errors separately** under observer policy rather than catching all of `proceed` and declaring the target succeeded.

### 12.3. Ordering Multiple Advices

A method can carry both a timing annotation and an auditing requirement annotation. Ordering affects:

- Does duration measure the whole chain or just the target?
- Does audit record attempt, normal return, or committed effect?
- Does retry invoke the target multiple times?
- Does authorization run before cache-hit short-circuiting?
- Do exporter errors mask target errors?

Annotations describe configuration; they **do not determine precedence by themselves**. Independent composition rules per the AOP mechanism and tests are required.

## 13. Optimizing Reflection and Caching Configuration

Calling `target.getClass().getMethod(...).getAnnotation(...)` on every invocation can carry overhead. When class metadata is stable, you can cache a **resolved configuration** under a sufficiently exact key, for example:

```text
(target runtime class, interface Method, annotation type)
    -> validated immutable configuration
```

This is a cache key model; depending on design, you may also need class loader/generic variants/pointcut. A `ConcurrentHashMap` helps with thread safety, yet it **can strongly retain `Class` keys** and hinder class loader garbage collection in plugin/redeploy environments.

Choose an appropriate approach:

- Cache metadata using `ClassValue` where suitable to avoid some retention leaks.
- Never key caches solely by **method name**, because overloads will collide.
- Have a strategy for **dynamic class loading/redefinition** if supported by the environment.
- Validate before inserting into the cache.
- Distinguish "no annotation" from "invalid annotation."
- If the annotation type changes on deploy, stale caches will not automatically reflect new artifacts.
- Use reliable microbenchmarks to prove reflection is a bottleneck before building complex caches.

**Caching is not always better.** At low traffic, simple lookups are easier to understand and less risky than a long-lived registry pinning thousands of class loaders.

## 14. Generic Methods, Bridges, and Default Interface Methods

Be cautious when method resolution is non-trivial:

### 14.1. Generic Erasure and Bridge Methods

Implementing a generic interface can cause the Java compiler to generate synthetic **bridge methods** to preserve polymorphism after erasure. A metadata scanner might see both the bridge and implementation method, while the annotation sits on another specific declaration.

Do not assume calling `getMethods()` and taking the first method with a matching name is right. Check `Method.isBridge()`, `isSynthetic()`, parameter types, declaring class, and the rules of the tool in use.

### 14.2. Default Interface Methods

A default method has a body on the interface. When a class does not override it, calls may execute the interface's implementation. A resolver using `getMethod` can receive a `Method` declared on the interface rather than "a method written in the target class."

Precedence rules must still read annotations from the right declaration, rather than assuming `getMethod` always returns a method declared directly by the implementing class.

### 14.3. Method Overrides

An overriding method on a subclass may carry a different annotation or none at all. Standard Java method annotations are not automatically inherited across overrides. If falling back to a superclass method is desired, define stopping points and search order explicitly.

With multiple inherited interfaces, choose the meaningful declaration as well. If two interfaces define conflicting configurations, detect the conflict rather than silently picking one based on undocumented iteration order.

## 15. Modules, Access, and Class Loaders

A runtime with the Java Platform Module System (**JPMS**) can restrict access. `exports` grants access to public APIs at module boundaries per rules; `opens` governs deep reflection. They are distinct mechanisms.

An annotation type or target method inaccessible from the module performing lookup/invocation can cause linkage or reflection errors. `setAccessible(true)` is not guaranteed to succeed under strong encapsulation.

In multi-class-loader environments, two classes with the **same binary name** defined by different loaders can be two distinct runtime types. Then:

```java
method.getAnnotation(Observe.class)
```

may not see the expected annotation type if `Observe.class` belongs to a different loader/version. Do not match annotation names purely as strings and arbitrarily cast to a type from another loader.

Checks to verify:

- Is the annotation type loaded by the right loader?
- Is the target class properly processed by the weaver/proxy?
- Is the `public` method genuinely accessible across modules?
- Does the artifact retain runtime annotations in bytecode?
- Are woven and unwoven classes mixed?
- Does the metadata cache retain old class loaders?

## 16. Reading Configuration from Annotations Is Not Remote Dynamic Config

Annotations are typically **baked into class files**. Changing `@Observe(category="billing")` to `"warehouse"` in a compiled implementation normally requires **changing code/bytecode and rebuilding/deploying**, unless the tool uses specialized transformation mechanisms.

A dynamic configuration manager can combine metadata with values from elsewhere:

```text
Annotation declaration:
    policyId = "invoice-tracing"

Runtime policy registry:
    invoice-tracing -> sampling = 10%, enabled = true
```

This is an architectural diagram, not Java. In this model, the annotation is only a **policy selection key**, while dynamic values come from the registry. Document precedence, versioning, unavailability errors, and trust level. Do not equate "reading annotations in advice" with reading the latest values from a config service.

For critical security configurations, using a dynamic service also requires authentication, integrity, cache freshness, and fail-safe fallback; an annotation alone guarantees none of those.

## 17. Common Mistakes and How to Spot Them

| Mistake | Symptom | Fix |
| --- | --- | --- |
| Missing `@Retention(RUNTIME)` | `getAnnotation` returns null despite source annotation | Set right retention when reflection is needed |
| Wrong `@Target` | Annotation cannot be placed where desired | Define appropriate `METHOD`/`TYPE`/`PARAMETER` |
| Reading only interface method | Loses configuration on implementation | Resolve implementation and publish precedence |
| Reading only implementation method | Loses annotation on interface | Deliberate fallback if contract permits |
| Treating `@Inherited` as applying to overridden methods | Configuration missing | Explicit method hierarchy lookup |
| Treating meta-annotations as recursively discovered automatically | `getAnnotation` returns null | Write resolver/meta-lookup or use verified tool |
| Reading repeatable annotations with a single `getAnnotation` | Misses repeated declarations | Use `getAnnotationsByType` and merge rule |
| Matching only by method name | Gets metadata from wrong overload | Use parameter types/signature |
| Ignoring bridge/synthetic methods | Reads wrong declaration or metadata | Handle resolver with exact semantics |
| Not validating default/supplied values | Blank category, negative timeout, cardinality spike | Validate at build/startup/runtime |
| Using `logReturn=true` with sensitive data | Data leaks in logs | Redaction, allowlists, policy review |
| Annotation arbitrarily disables mandatory guard | Loss of authorization/audit | Policy from trusted source, fail closed |
| Wrapping `proceed` in "logger offline" catch | Swallows target errors | Catch observer failures separately |
| Assuming proxy auto-intercepts self-invocation | Advice does not run | Verify paths via proxy/weaver |
| Caching by method name | Wrong metadata across overloads/classes | Sufficiently precise cache keys |
| Caching `Class`/`Method` in unbounded global map | Class-loader retention leak | Lifetime and eviction or `ClassValue` |
| Assuming annotations are dynamic config | Changing runtime config has no effect | Separate declarations and registry |
| Not testing deployment artifact | Runtime missing metadata/weaving | Verify real class files, loaders, and toolchain |

## 18. Testing Matrix for Advice Reading Annotations

| Scenario | Expected Outcome |
| --- | --- |
| Method with `RUNTIME` annotation on implementation | Reads exact element values |
| Method annotated only on interface | Falls back properly when policy requires |
| Both interface and implementation annotated | Picks published precedence |
| Unannotated method | Does not apply observer if contract specifies |
| Method annotated with defaults | Exact default values used |
| Method with blank category | Reports config error or degrades per policy |
| Annotation missing `RUNTIME` retention | Reflection does not see it, does not fake presence |
| Multiple overloads with same name | Does not misread annotation |
| Overriding superclass annotation | Falls back or not per rules |
| Repeatable annotations | Reads and merges all occurrences properly |
| Meta-annotations | Read only if resolver supports defined rules |
| Method with `logReturn=false` | Result not logged in advice |
| Method with `logReturn=true` | Logs result only when policy-safe |
| Target returns normally | Return value unaltered by observer |
| Target throws | Original error not masked |
| Logger/exporter fails | Observer error handling does not swallow target error |
| Two aspects match | Accurate precedence/nesting |
| Proxy bypass | Direct target does not trigger advice |
| Async method returning future | Distinguishes method return from future completion |
| Multi-threaded | Metadata cache/target state safe |
| Class/module loader changes | Lookup does not hold stale version |
| Post-weaving artifact | Annotations/advice present in real build |

### 18.1. Negative Tests Are as Important as Positive Tests

Asserting only that `save` produces logs is insufficient. Assert that `plain` emits **no** advice messages, `fetch` does **not** log its result when the annotation forbids it, another method with the same name but different signature is not mismatched, and target errors still reach the caller intact.

### 18.2. Test Values, Not Just Existence

A test like `assertNotNull(getAnnotation(...))` does not prove `category`, `tags`, `logReturn` are right or that implementation-first precedence is respected. Assert **individual element values and advice behavior using that configuration**.

### 18.3. Test on the Real Call Path

If using a JDK proxy, tests must call **through the proxy**; if using a weaver, tests must run on the **woven artifact**. Test direct target calls and self-invocation to discover unintercepted scopes. "Annotation exists in class file" and "advice actually runs" are **two separate facts**.

## 19. Design Checklist

1. Does the annotation have a clear **purpose and owner**?
2. Does `@Target` match the declaration kind advice inspects?
3. Is `@Retention` sufficient for the retrieval stage (runtime or build)?
4. Do annotation elements have clear types, defaults, and constraints?
5. Which **method/interface/implementation/type** does the pointcut select?
6. Does the resolver have published **precedence and fallback** rules?
7. Are conflicting multiple interfaces or method overrides handled?
8. Do repeatable/meta/inherited annotations need dedicated handling?
9. Are values **observation hints** or **mandatory policies**?
10. Does advice enforce sensitive-data limits before logging args/results?
11. Are observer errors isolated from target errors?
12. Can the annotation unintentionally alter retry/transaction/authorization?
13. Are reflection lookup/caching accurate across overloads, class loaders, and modules?
14. Are annotation/schema versioning and binary compatibility tracked?
15. Are return/throw, unannotated methods, overrides, and direct-target bypass tested?
16. Are tests run using the **real** toolchain/artifact rather than standalone snippets?

## 20. Applied Exercises and Answers

### Exercise 1 — Annotation Missing at Runtime

A method has `@TraceRule` in source, yet `method.getAnnotation(TraceRule.class) == null`. First cause to check?

**Answer:** `@Retention(RetentionPolicy.RUNTIME)` on the annotation type, then the exact `Method` declaration reflected upon. Default `CLASS` retention does not guarantee runtime reflection readability.

### Exercise 2 — Interface and Implementation

`Gateway.save` on the interface has `@Observe(category="A")`, while `GatewayImpl.save` has `@Observe(category="B")`. Under the example's implementation-first contract, which category is used?

**Answer:** `B`. The resolver prioritizes the implementation method; only when absent does it use the interface. This is a design decision, not an automatic rule of all AOP.

### Exercise 3 — No Annotation

A method carries no `@Observe` anywhere checked by lookup rules. Should observation advice print logs?

**Answer:** In the example's contract, no. It delegates straight to the target. However, if a mandatory policy must cover all sensitive methods, **absence of annotation** should not automatically allow bypass.

### Exercise 4 — Default vs Explicit Configuration

`@Observe` has `logReturn() default false`. Does it differ from `@Observe(logReturn=false)` when advice calls `cfg.logReturn()`?

**Answer:** Not in the **read value**. Both return `false`. If you need to distinguish "unspecified" intent, an additional contract is required.

### Exercise 5 — Method Overrides

The interface method is annotated; the implementation method is not. Why can `implementationMethod.getAnnotation(...)` return `null`?

**Answer:** Java method annotations are not automatically inherited from interface declarations to implementations. The resolver needs a fallback if policy allows.

### Exercise 6 — Repeatable Annotations

A method has two repeatable `@Tag` annotations. Why can calling only `getAnnotation(Tag.class)` miss them?

**Answer:** Because multiple annotations are represented through repeatable/container semantics. Use `getAnnotationsByType(Tag.class)` when needing both and define how to merge them.

### Exercise 7 — Logging Safety

A method returns an object holding credentials, and the annotation sets `logReturn=true`. Should `result.toString()` be printed immediately?

**Answer:** No. The flag does not replace data governance. Restrict result types, apply redaction, and obey logging policies; refuse logging when data is unsafe.

### Exercise 8 — Annotation Types and Configuration Errors

A method carries `@Observe(category="")`. Why does the compiler accept it while advice should report an error?

**Answer:** An empty string is still a type-valid `String`; the constraint "non-blank category" is a business invariant of the annotation requiring dedicated validation.

### Exercise 9 — Java 17 Demo

Why does `fetch("A1")` print `ADVICE before read` without `ADVICE return value:A1`?

**Answer:** The interface carries `@Observe(category="read", ...)`; the implementation is unannotated, so fallback uses the interface. `logReturn()` defaults to `false`, so advice does not print the result; the caller still receives and prints `CALL value:A1`.

### Exercise 10 — Target Error

`reject("C3")` throws `IllegalArgumentException`. Why does the caller receive that exact exception instead of `InvocationTargetException`?

**Answer:** The reflection helper catches the `InvocationTargetException` wrapper and throws `getCause()`, while advice merely observes and rethrows. `finally` still runs.

### Exercise 11 — Meta-Annotation

`@Critical` has `@Observe` placed on its annotation type. Why does `method.getAnnotation(Observe.class)` not automatically guarantee finding `Observe`?

**Answer:** Reflection has no arbitrary multi-level meta-annotation scanning rule for all use cases. You must design a resolver or use a tool with verified semantics.

### Exercise 12 — Multiple Interfaces with the Same Method

Two interfaces declare `save(String)` with different annotations. Should the handler assume it knows which interface the caller cast through?

**Answer:** No. JDK Proxy handles duplicate signatures under its own rules; a handler must not infer caller intent from casts. Define a unified contract or detect conflicts.

### Exercise 13 — Runtime Configuration

You edit an application YAML file, yet `@Observe(category="old")` in the class file does not change. Why does advice still read `old`?

**Answer:** Annotations ship with the compiled declaration, not as a live link to a remote config file. For dynamic policies, build a separate runtime source and merge/versioning rules.

### Exercise 14 — Proxy Bypass

A class has an annotation on `save`, yet callers hold the raw target instead of the proxy. Is the annotation enough to make advice run?

**Answer:** No. Annotations are only metadata; an interception mechanism must actually cover the call path. In the JDK proxy example, calling the raw target directly skips advice.

## 21. Key Takeaways

- **Reading annotations in advice requires pinpointing the right declaration, retention, and value-usage contract**, not just calling `getAnnotation` and trusting the output.
- **`RUNTIME` retention** matters for Java reflection; `@Target` must match the method/type/parameter actually inspected.
- **Interface methods differ from implementation methods**; their annotations are not merged automatically. Fallback/precedence must be published and tested.
- **`@Inherited` does not automatically propagate method annotations**; repeatable and meta-annotations need dedicated APIs/rules.
- **Annotation values are typed metadata**, not remote dynamic config or permission to bypass security policies.
- **Advice can bind annotations via pointcuts or look them up via reflection** depending on language/tool capabilities; selection and resolution must align.
- **Never log sensitive results merely because a flag enables it**; validation, data classification, and failure contracts are mandatory by design.
- Reflection caching requires precise keys, thread safety, and class loader management; do not optimize prematurely.
- **Proxy/weaving coverage** determines whether advice runs; an annotation present in a class file does not prove the join point is intercepted.
- Test **positive/negative cases, method variants, inheritance, return/throw, proxy bypass, metadata versions, and real runtime artifacts**.
