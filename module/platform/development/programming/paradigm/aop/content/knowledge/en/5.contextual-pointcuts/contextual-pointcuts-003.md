# Selecting by Annotations and Program Metadata

## Lesson Objectives

A **pointcut** in Aspect-Oriented Programming (AOP) specifies which **join points** an advice will apply to. Beyond selecting by name, signature, type, or program location, many AOP mechanisms allow selection based on **annotations** and other forms of **metadata**. This provides a way to describe the intent of an interception point without tightly coupling pointcuts to function names.

For example, instead of writing “select all methods whose name starts with `process`”, a team can place an `@Observed` marker on operations that need timing. An appropriate pointcut then selects join points carrying the corresponding metadata.

This lesson helps you:

1. Distinguish **annotations as descriptive data** from **pointcuts as selection rules** and **advice as executed behavior**.
2. Understand that metadata can reside on **classes, interfaces, methods, parameters, fields, constructors, other annotations**, or come from build/runtime systems.
3. Identify the roles of `@Target`, `@Retention`, `@Inherited`, `@Repeatable`, inheritance relationships, and Java reflection mechanisms.
4. Design composite expressions combining metadata with names, types, program scope, and runtime info while keeping the join point set under control.
5. Distinguish **which declaration holds metadata** from **which declaration the matcher inspects**, especially across interfaces vs. implementations, overridden methods, and bridge methods.
6. Understand the differences among **static matching**, **dynamic matching**, **proxies**, and **weaving**, along with how to test both what should be selected and what must be excluded.

This knowledge applies to **AOP in general**. The Java 17 examples use annotations and reflection to illustrate the mechanics; no single pointcut syntax applies to every AOP tool.

## 1. Foundational concepts: three roles not to conflate

| Component | Question answered | Illustration |
| --- | --- | --- |
| **Annotation / metadata** | What descriptive information is attached to a program element? | Method `submit` is marked `@Observed`. |
| **Join point** | Where in the execution flow can an interception event occur? | An execution or a call of `submit`, depending on the AOP model. |
| **Pointcut** | Among available join points, which ones are selected? | Select only executions of methods carrying `@Observed`. |
| **Advice** | When a selected point occurs, what happens? | Measure latency, attach correlation ID, record outcome. |
| **Weaving / interception** | How is advice actually combined with the program? | Proxy, code transformation, instrumentation, or another mechanism. |

**An annotation does not execute behavior on its own.** In Java, the declaration:

```java
@Observed
void submit() {
    // logic
}
```

does not automatically produce logs, measure time, or alter control flow. There must be a **component reading the marker**, a point-selection rule, and an advice execution mechanism. Tools may evaluate annotations at build time, class-load time, or runtime; metadata merely provides the **basis for selection**.

In other words:

```text
metadata on code
       |
       v
pointcut reads/interprets metadata
       |
       v
filters join points within the tool-supported set
       |
       v
AOP mechanism triggers advice at matching executions
```

No single step automatically guarantees the rest. For instance, a matcher may properly select a method by marker, yet a call going straight to the target bypasses the proxy so no advice runs.

## 2. “Program metadata” is broader than a single annotation

**Metadata** is information describing a program or program element, not necessarily direct business logic. In many languages, metadata can include:

- **Annotation / attribute / decorator metadata:** markers, policy names, observability levels, technical labels.
- **Types and signatures:** class names, implemented interfaces, method names, parameter and return types, visibility, modifiers.
- **Ownership structure:** package, namespace, module, declaring type, inheritance and override relationships.
- **Build or bytecode info:** annotations, compiler flags, generated code, metadata that may exist at compile time but not at runtime.
- **External conventions or registries:** configuration mapped to types and methods; may be loaded by an AOP engine as a rule set.

Not everything above is an *annotation*, and not every AOP tool allows all of them as pointcut conditions. Therefore, accurately identify the **metadata source**, **storage location**, **lifetime across stages**, and **how the matcher accesses it**.

### 2.1. Markers and annotations with attributes

An empty marker expresses only presence/absence:

```java
@interface Observed {}
```

An annotation with attributes carries extra data:

```java
@interface Observed {
    String operation();
    int sampleRate() default 100;
}
```

For example, `@Observed(operation = "checkout", sampleRate = 10)` holds metadata. An AOP mechanism may use the **presence of the annotation** as a selection condition, or if supported, **read its attributes** to configure advice. Some tools let you bind the annotation into an advice parameter; others require code to look it up manually.

Do not use annotation attributes to store sensitive information or data that changes per request. Declarative metadata is typically **relatively static configuration**, whereas request/transaction data is **runtime context**.

### 2.2. Selection rules based on semantic intent

For example, consider two ways to describe selection:

```text
Naming-convention approach:
  methodNameStartsWith("save")

Semantic-intent approach:
  methodHasAnnotation("Observed")
```

The second approach is helpful when differently named methods share a technical policy, such as `send`, `save`, and `publish`. It lets the method author **explicitly declare intended application points**. Yet markers also create responsibilities: who must apply the marker, is marker removal reviewed, and could inheritance rules cause an unexpected method to be selected?

### 2.3. Annotations are not business invariants

Putting `@RequireOwnership` on a method does not by itself prove every data update path is protected. If permission checks depend on document ownership, record state, or multi-step flows, invariants must be enforced at trusted boundaries and in business logic. AOP can help apply a clearly defined technical policy, but metadata + pointcuts may not cover every call path.

## 3. Annotations in Java: Target, Retention, and declaration scope

In Java, `@interface` declares an annotation type. Three groups of questions should be kept separate:

1. **Where may the annotation be placed?** Governed by `@Target` if present.
2. **At which stages does the annotation exist?** Governed by `@Retention`.
3. **On which declaration and at what time does the AOP tool check the annotation?** Decided by the engine/matcher and execution path.

### 3.1. `@Target`: where an annotation can be used

Example:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target({ElementType.TYPE, ElementType.METHOD})
@interface Observed {}
```

The marker above can be placed on **type declarations** and **method declarations**. Java also defines elements like `FIELD`, `PARAMETER`, `CONSTRUCTOR`, `ANNOTATION_TYPE`, `TYPE_USE`, `TYPE_PARAMETER`, `PACKAGE`, `MODULE`, and `RECORD_COMPONENT` (depending on version). Being allowed on an element **does not mean** an AOP engine has a corresponding join point for that element.

For example, `@Target(FIELD)` allows marking a field, yet an interface dynamic proxy does not automatically intercept field reads/writes. Selecting **field-access join points** requires tool support for that join point kind along with suitable weaving.

If `@Target` is omitted, an annotation may be applied to declaration kinds within Java's rules; that offers no guarantee of AOP matching or interception capability.

### 3.2. `@Retention`: SOURCE, CLASS, and RUNTIME

| Policy | Characteristics | Consequence for pointcuts |
| --- | --- | --- |
| `RetentionPolicy.SOURCE` | Metadata is used in source and discarded by the compiler from class files. | Cannot rely on runtime reflection to read this annotation directly from compiled classes. Source-analysis tools can use it beforehand. |
| `RetentionPolicy.CLASS` | Metadata is recorded in class files, though Java reflection is not required to return it at runtime. | Bytecode reading/transformation tools can use it; runtime-reflection-only matchers should not expect it. |
| `RetentionPolicy.RUNTIME` | Metadata can be read via reflection at runtime. | Suitable for runtime proxy/reflective matcher examples. |

**The default for a Java annotation without `@Retention` is `RetentionPolicy.CLASS`.** If designing a matcher using `Method.getAnnotation(...)` or `isAnnotationPresent(...)`, the annotation needs `RUNTIME` retention at the location being inspected. Do not conclude that metadata unreadable via reflection is useless to **all** AOP tools: compile-time or load-time tools can inspect class-file structures or source.

Example runtime marker:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Traced {
    String category() default "general";
}
```

The snippet above is an **annotation declaration intended for use with other code**; by itself it is not a standalone program with `main`.

### 3.3. An annotation in the right place does not guarantee the right pointcut

`@Traced` on a method does not automatically mean “every corresponding method call is intercepted”. If a pointcut selects **method execution**, the event kind examined differs from **method call**. If a tool only intercepts calls via a proxy, having an annotation still does not make direct calls to the target run advice.

Any conclusion about coverage must verify **join-point kind + metadata location + matcher + interception path**.

## 4. Difference between method annotations and type annotations

Consider:

```java
@Observed
class ImportService {
    void importFile() { }
    void validate() { }
}
```

There are two very different pointcut designs:

- **Select directly annotated methods:** the matcher asks whether `importFile`'s own declaration has `@Observed`. If the marker is only on the class, a simple `Method.getAnnotation(Observed.class)` lookup usually **does not** return the class marker.
- **Select methods within an annotated type:** the matcher asks whether the *declaring type* or **runtime target type** has `@Observed`. That can select both `importFile` and `validate` per the matcher's rules.

These two questions are different. Placing an annotation on a class often conveys **a group of methods sharing a policy**, though it is not automatically the behavior of every engine. Confirm whether the matcher checks the declaring type, hierarchy, interfaces, or runtime class.

### 4.1. Annotations on interfaces and implementations

Consider:

```java
interface FileApi {
    @Traced
    void save();
}

class FileService implements FileApi {
    @Override
    public void save() {}
}
```

In standard Java reflection, `FileApi.class.getMethod("save")` and `FileService.class.getMethod("save")` are **two `Method` objects describing two different declarations**. Calling `getAnnotation(Traced.class)` on the implementation's method does not automatically retrieve an annotation placed on the interface's method.

Therefore:

- A matcher inspecting the **interface method** can see `@Traced`.
- A matcher inspecting the **implementation method** may miss the annotation if the marker is only on the interface.
- An AOP tool may proactively traverse interfaces/implementations and merge metadata; that is a **tool-specific capability**, not default Java reflection behavior.
- An interface-based proxy typically receives `Method` objects describing calls through the **interface**; a weaving mechanism may use different metadata.

**Study rule:** Always ask “where is the annotation placed?” and “which `Method` or `Class` does the pointcut inspect?” before concluding whether it matches.

### 4.2. Overloads, overrides, and generic bridge methods

`save(String)` and `save(byte[])` are two separate declarations. Annotating one overload does not annotate the other.

When overriding, annotations placed on a superclass or interface method are not automatically inherited under the `@Inherited` rule meant for **class-level annotations**. A tool may define its own strategy for locating markers on overridden methods.

With generics and *type erasure*, the Java compiler can generate **bridge methods** to preserve dispatch. Reflection/bytecode matchers may encounter synthetic or bridge methods. To avoid wrong selection or duplicate processing, understand whether the engine ignores, maps, or normalizes bridge methods; test with generic interfaces when scope is critical.

## 5. `@Inherited`, `@Repeatable`, and meta-annotations: subtle limits

### 5.1. `@Inherited` applies only under class-level rules

Java provides `@Inherited` to indicate that an annotation **on a class** can be inherited by subclasses when queried through appropriate Java reflection mechanisms.

Conceptual example:

```java
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@interface AuditedType {}

@AuditedType
class BaseService {}

class ChildService extends BaseService {}
```

In this example, `ChildService.class.isAnnotationPresent(AuditedType.class)` can return `true` under `@Inherited` rules. However:

- `@Inherited` **does not** cause method annotations to be automatically inherited by overriding methods.
- This inheritance rule relates to **superclasses**, meaning annotations on an interface do not automatically become class annotations on implementing classes.
- An AOP tool's matcher may use custom lookup logic differing from `Class.getAnnotation`; check its contract.

### 5.2. `@Repeatable`: a single declaration can carry multiple annotations of the same type

Java allows an annotation marked `@Repeatable` to appear multiple times via a container annotation. For example, a method might carry two distinct technical tags describing two observation groups.

With reflection, `getAnnotationsByType(SomeAnnotation.class)` is the appropriate API for collecting repeated annotations per Java's contract; calling only `getAnnotation` can miss the container representation in some situations. When an AOP tool selects by “has annotation” and that annotation is repeatable, verify how the matcher interprets **the container and its inner elements**.

Do not assume “two annotations of the same type = advice runs twice”: having multiple markers is data, whereas the number of advice activations depends on **the pointcut, configuration, and each occurrence**.

### 5.3. Meta-annotations: annotations describing other annotations

An annotation can be placed on an **annotation type** to express classification:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.ANNOTATION_TYPE)
@interface ObservabilityMarker {}

@ObservabilityMarker
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Counted {}
```

A method annotated with `@Counted` **does not automatically carry `@ObservabilityMarker` directly** according to `method.isAnnotationPresent(ObservabilityMarker.class)`. A matcher wanting to recognize meta-annotations must inspect the annotations on the method and check whether their annotation types carry `@ObservabilityMarker`, or use a dedicated API if provided by the tool.

Some AOP engines support meta-annotations/composed annotations; others check only direct annotations. This is a meaningful difference in the **matching model**, not merely marker naming.

## 6. Selecting points by metadata: four common levels

The four selection patterns below may be supported individually or combined, depending on the tool.

### Level 1: Selecting by annotation presence

Pseudocode:

```text
methodExecution
AND methodHasAnnotation("Observed")
```

Selects only method execution occurrences where the matcher identifies the appropriate marker. With static matching, the engine can determine this from signature/bytecode upfront; with runtime matching, it can query reflective metadata.

### Level 2: Selecting by annotation attributes

Pseudocode:

```text
methodHasAnnotation("Observed")
AND annotationAttribute("category") == "io"
```

Not every DSL offers direct attribute comparisons. Another approach is binding the annotation instance into advice so the policy reads `category`. Distinguish **point-selection conditions** from **configuration data for advice behavior after selection**.

### Level 3: Combining annotations with types, names, and scopes

Pseudocode:

```text
methodExecution
AND (methodHasAnnotation("Observed") OR typeHasAnnotation("MonitoredType"))
AND NOT belongsToModule("internal.instrumentation")
```

Parentheses clarify exclusion scope: writing `A OR (B AND NOT C)` instead of `(A OR B) AND NOT C` lets one branch bypass the exclusion condition. When rules mix **OR + NOT**, negative tests are needed for every branch.

### Level 4: Combining static metadata with runtime context

Pseudocode:

```text
methodHasAnnotation("Sampled")
AND runtimeContext.sampled == true
```

Metadata identifies candidates; runtime conditions can vary per invocation. The same annotated method may be selected by advice on one call and skipped on another. Not all tools let matchers read runtime context or bind arguments; do not treat pseudocode as universal syntax.

### 6.1. Separate “marking for selection” and “marking for configuration”

If `@Observed(category = "payment")` is used only to **select** points, a policy can treat all annotated methods identically. If `category` is used to **route metrics** after advice runs, the annotation becomes input data to the advice. If `category` decides **whether advice runs at all**, the matcher needs value-comparison capability.

The same annotation can serve multiple roles, but documentation must state clearly which role is used to avoid misunderstandings.

## 7. Runnable Java 17 example: selecting by marker and excluding metadata

This example uses a **JDK dynamic proxy** to illustrate part of the AOP idea. The handler reads annotations on **interface methods**, selecting according to the formula:

```text
hasAnnotation(Tracked)
AND NOT hasAnnotation(Internal)
```

When selected, the handler logs messages before/after or when the target throws an exception. This is a runnable standard Java example for learning **how a matcher uses metadata**, not a complete AOP engine.

Create file `AnnotationPointcutDemo.java`:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;

public class AnnotationPointcutDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface Tracked {
        String category();
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface Internal {}

    interface TaskApi {
        @Tracked(category = "orders")
        String submit(String id);

        @Tracked(category = "health")
        @Internal
        String sync();

        String status();
    }

    static final class TaskService implements TaskApi {
        @Override
        public String submit(String id) {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("id required");
            }
            System.out.println("TARGET submit " + id);
            return "ACCEPTED " + id;
        }

        @Override
        public String sync() {
            System.out.println("TARGET sync");
            return "SYNCED";
        }

        @Override
        public String status() {
            System.out.println("TARGET status");
            return "READY";
        }
    }

    static TaskApi observed(TaskApi target) {
        return (TaskApi) Proxy.newProxyInstance(
                TaskApi.class.getClassLoader(),
                new Class<?>[] { TaskApi.class },
                (proxy, method, arguments) -> {
                    Tracked tracked = method.getAnnotation(Tracked.class);
                    boolean selected = tracked != null
                            && !method.isAnnotationPresent(Internal.class);

                    if (selected) {
                        System.out.println("ADVICE before "
                                + tracked.category() + ":" + method.getName());
                    }

                    try {
                        Object result = method.invoke(target, arguments);
                        if (selected) {
                            System.out.println("ADVICE success " + method.getName());
                        }
                        return result;
                    } catch (InvocationTargetException ex) {
                        if (selected) {
                            System.out.println("ADVICE failure " + method.getName());
                        }
                        throw ex.getCause();
                    }
                }
        );
    }

    public static void main(String[] args) {
        TaskApi target = new TaskService();
        TaskApi proxy = observed(target);

        System.out.println("RESULT " + proxy.submit("A-7"));
        System.out.println("RESULT " + proxy.sync());
        System.out.println("RESULT " + proxy.status());

        try {
            proxy.submit("");
        } catch (IllegalArgumentException ex) {
            System.out.println("CALLER caught " + ex.getMessage());
        }

        System.out.println("RESULT " + target.submit("DIRECT"));
    }
}
```

Run with JDK 17 or later:

```bash
javac AnnotationPointcutDemo.java
java AnnotationPointcutDemo
```

Stdout in exact order:

```text
ADVICE before orders:submit
TARGET submit A-7
ADVICE success submit
RESULT ACCEPTED A-7
TARGET sync
RESULT SYNCED
TARGET status
RESULT READY
ADVICE before orders:submit
ADVICE failure submit
CALLER caught id required
TARGET submit DIRECT
RESULT ACCEPTED DIRECT
```

### 7.1. Selection comparison table

| Interface method | `@Tracked`? | `@Internal`? | Advice runs when called via proxy? |
| --- | --- | --- | --- |
| `submit` | Yes; category = `orders`. | No. | **Yes**, both success and failure. |
| `sync` | Yes; category = `health`. | Yes. | **No**, excluded by the NOT condition. |
| `status` | No. | No. | **No**, missing the positive selection condition. |

The call `target.submit("DIRECT")` prints no advice messages because it **goes straight to the target**, bypassing the proxy. This is a limitation of the JDK proxy mechanism in the example, not of every weaving approach.

### 7.2. Why handle exceptions this way?

`Method.invoke(target, arguments)` wraps exceptions thrown by the target inside `InvocationTargetException`. The handler records the failure event and runs `throw ex.getCause()` so the caller receives the original `IllegalArgumentException`. If the handler swallowed the error and returned a default value, the method contract would be altered unintentionally.

If the **logging advice itself** throws an exception, the example has no separate error policy defined. In real systems, you must decide whether business logic should continue when logging/metrics fail; this depends on how mandatory the policy is.

### 7.3. Why must `@Internal` be read from the same place as `@Tracked`?

In the demo, both markers are placed on the **interface method**, and the handler inspects the interface's `Method`. If only `@Internal` were moved down to the implementation, the handler would fail to see the exclusion condition and inadvertently run advice for `sync`. This is a practical example of the bug where **metadata sits on a different declaration than the one inspected by the matcher**.

### 7.4. Exercises changing exactly one factor

1. Remove `@Internal` on `TaskApi.sync`: calls through the proxy begin emitting advice messages with category `health`.
2. Move `@Tracked` from `TaskApi.submit` to `TaskService.submit` while **keeping the handler unchanged**: the matcher checking interface methods no longer sees the marker, so no advice is applied to `submit`.
3. Change `@Retention(RetentionPolicy.RUNTIME)` to `CLASS` on `Tracked`: the reflection-based matcher can no longer see the annotation under the current implementation.
4. Keep annotations unchanged, but call `target.submit("X")` directly: the target runs, the proxy handler does not.
5. Add an overloaded method on the interface and annotate only one overload: predict which overload gets selected.

Each change should be verified against **expected stdout**, noting clearly which pointcut condition changed.

## 8. Distinguishing static metadata from execution data

Metadata such as annotations is generally fixed per program artifact. A join point occurring at runtime carries varying information:

- **Receiver:** what actual type does the object executing the method have?
- **Arguments:** what values do the current arguments have?
- **Result/exception:** did the method return normally or throw an error?
- **Thread/context:** which task or correlation context is active?
- **Timing:** before/after which event is the current call happening?

A pointcut using annotations and an argument-based condition can express two layers:

```text
STATIC:  methodHasAnnotation("Traced")
DYNAMIC: argument("important") == true

SELECT: STATIC AND DYNAMIC
```

In a mechanism supporting dynamic matching, if an annotated method is called ten times and only four satisfy `important=true`, advice may run on those four occurrences (assuming no other restrictions). Do not use the count of annotated methods to infer the count of advice invocations.

**Note on runtime-modifiable metadata:** Some languages support dynamic metadata or monkey-patching; on the JVM there are dedicated instrumentation and class-loading mechanisms. Do not project one language's intuition onto another. For Java runtime annotations, treat declaration metadata as stable class information for the loaded class unless a well-defined transformation mechanism is present.

## 9. Same annotation, different join-point models

Metadata may look identical while pointcuts select different **event kinds**:

| Kind to select | What to verify |
| --- | --- |
| **Method execution** | Does the engine recognize the executing implementation method? Does it read metadata on the interface, override, or implementation? |
| **Method call** | Does the engine support points on the caller side? Is called-method metadata taken from the static type or runtime target? |
| **Constructor execution/call** | Does the tool support constructor join points? How are constructor annotations read? |
| **Field get/set** | Does the tool observe field access or only method wrappers? `@Target(FIELD)` alone does not create hooks. |
| **Type initialization** | Does the tool support this join point kind? When is type metadata resolved? |
| **Runtime proxy invocation** | Do callers actually go through the proxy? Which `Method` does the proxy inspect? Are self-invocations skipped? |

There is no single “annotation pointcut syntax” guaranteed to select all join point kinds. Before writing a matcher, pick the **join point kind** matching the policy. For example, “monitor every data save” requires checking whether hooking storage-layer method executions covers all call paths; a marker on an interface alone does not solve all coverage issues.

## 10. Metadata location and inheritance depth

To test an annotation-based pointcut, build a **declaration matrix** instead of testing only one simple method:

| Case | Key question |
| --- | --- |
| Annotation on interface method | Does the matcher traverse interface methods? |
| Annotation on implementation method | Does the matcher check the executing method or only interface methods? |
| Annotation on type | Is the pointcut selecting type annotations or method annotations? |
| Superclass with `@Inherited` on type | Does the matcher follow Java reflection rules or a custom inheritance strategy? |
| Overridden method | Does the matcher find annotations on the base method via its own policy? |
| Overloads with same name | Which exact signature carries the annotation? |
| Generic/bridge methods | Does the tool normalize bridge/synthetic methods without duplicate processing? |
| Repeatable annotation | How does the matcher handle direct annotations vs. containers? |
| Meta-annotation | Does the matcher inspect annotation types or only direct annotations? |
| Annotation with `CLASS` retention, not `RUNTIME` | Does the tool use a bytecode matcher or runtime reflection? |

There is no single “yes/no” answer across every row for every tool. Instead of guessing, create test classes/methods and observe **positive matching**, **negative matching**, and actual call paths.

### Example of “same name” but different metadata

Suppose an interface has `process(String)`, an implementation overrides it, and another class has a method of the same name. A “method named process” pointcut may match all three broadly, whereas a marker sits on **one single declaration**. Metadata specifies **semantic intent**, yet you must still determine how the engine resolves interface/implementation relationships.

## 11. Designing scoped composite pointcuts with annotations

A realistic problem: measure latency for operations in an I/O group that are annotated or belong to an observed interface, while excluding the module containing the measurement code itself.

Stated in words:

> Select method executions at the I/O boundary when the method has `@Observed` **or** the type has `@MeasuredType`, **and** it does **not** belong to the instrumentation module.

Pseudocode:

```text
execution(method in IO boundary)
AND (
    methodHasAnnotation("Observed")
    OR targetTypeHasAnnotation("MeasuredType")
)
AND NOT belongsToModule("instrumentation")
```

Must clarify:

- **`execution`:** Does the tool have method-execution join points?
- **`methodHasAnnotation`:** On which method declaration is the marker read?
- **`targetTypeHasAnnotation`:** Is this the declared type or runtime target type? Does it inspect superclasses and interfaces?
- **`NOT instrumentation`:** Does the exclusion cover the entire OR branch?
- **`IO boundary`:** Which module/package/class scope is this, and could refactoring break it?
- **Result:** Does advice run on every rule-matching occurrence or only at proxy boundaries?

### 11.1. Exclusion conditions must cover the entire OR branch

Difference:

```text
(A OR B) AND NOT C       // C is excluded from both A and B
A OR (B AND NOT C)       // branch A is still selected even if C is true
```

If C represents internal logging code, the second expression could let logging re-trigger the aspect and cause recursion. Use explicit parentheses and test methods satisfying both A and C.

### 11.2. Binding annotations across different branches

If a tool lets advice receive the annotation object through a bound variable, an OR expression like:

```text
hasAnnotation(Tracked, bind annotation as tag)
OR typeMatches(ObservedType)
```

can create a situation where the second branch matches without **a value for `tag`**. The engine may reject this, require consistent bindings across branches, or define specialized rules. Do not treat a Boolean OR as sufficient proof of valid binding. You may split into two pointcuts/advices or design a clear shared configuration source.

## 12. When to use and when not to use annotation-based pointcuts

### Worth considering

- A group of methods or types needs the same **technical observability policy**, independent of business details.
- Differently named methods share **selection semantics**, such as needing tracing or metrics.
- Developers should see directly at the declaration that a policy applies.
- The selected set is governed by clear reviews and tests; annotations have owners and usage conventions.
- The interception/weaving mechanism has been verified to cover intended execution paths.

### Consider alternatives

- Pricing decisions, order states, data ownership, or critical domain rules: express them in explicit domain services/policies or workflows.
- Mandatory policies that must never miss any access path, relying only on humans remembering to add markers: enforce at trusted guard boundaries and control actual invariants.
- A few methods needing distinct ordering or semantics: direct calls, decorators, or clear boundary interceptors may be more maintainable.
- Markers needing per-user or per-request changing data: use an appropriate runtime context instead of forcing dynamic values into annotation declarations.
- Each method needing numerous individual exceptions making pointcuts long and hard to test: revisit responsibility boundaries and concern grouping.

**Key criterion:** A good annotation-based pointcut is not just convenient to mark; it lets maintainers **answer precisely which points are selected and why**.

## 13. Maintenance, security, and operational considerations

### 13.1. Pointcuts can silently lose effect after refactoring

Renaming packages/classes, extracting interfaces, moving markers, or routing a method through a new call path can alter what the matcher selects while business logic continues running normally. Maintain coverage tests and review impact when changing declarations/metadata.

### 13.2. Annotations are not a security barrier

If advice checks permissions yet some paths bypass the proxy or certain methods lack the marker, checks can be skipped. Beyond metadata tests, enforce invariants at **trusted boundaries** or relevant business layers. Never rely on annotations as sole proof that all access paths are secured.

### 13.3. Avoid overly broad pointcuts and logging sensitive data

An `@Observed` placed on an entire type can inadvertently monitor methods accessing sensitive data. Advice should not automatically dump all arguments/results; use masking, sampling, and cardinality controls. Hot-path logging can outweigh the overhead of interception itself.

### 13.4. Test both target failures and advice failures

An advice recording success upon method return does not prove a transaction committed or an event was durably persisted. If recording metrics fails, fail-open/fail-closed policies must be explicit. Never let an exception thrown by advice unintentionally mask the original error.

### 13.5. Asynchrony shifts observation milestones

Methods returning `Future`/promises may finish their call before the work actually completes. An annotation on the method does not make advice observe task completion automatically; hook at the appropriate milestone when measuring end-to-end latency. Context like correlation IDs also does not automatically propagate across every scheduler/thread.

## 14. Process for testing annotation pointcuts

Recommended matrix covering features and boundaries:

| Case | Input/setup | Expectation |
| --- | --- | --- |
| Positive direct marker | Interface method has `@Tracked`, called via proxy. | Advice runs the exact number of times, reads category. |
| Negative missing marker | Method lacks marker, called via proxy. | No advice behavior. |
| Negative excluded | Method has `@Tracked` and `@Internal`. | Exclusion condition wins. |
| Error path | Selected method throws exception. | Failure advice runs; caller gets error per contract. |
| Direct target | Bypasses proxy. | Proxy handler does not run. |
| Annotation on implementation | Marker exists only on implementation. | Observe and document whether interface-only matcher finds it. |
| Marker on type | Only class is annotated. | Distinguish type matcher from method matcher. |
| Override/overload | Marker on base method or one overload. | Pointcut set matches specification accurately. |
| `SOURCE`/`CLASS` retention | Runtime matcher reads via reflection. | Do not assume marker remains visible. |
| Repeatable/meta-annotation | Repeated marker or wrapped via meta-annotation. | Behavior matches the active tool's matcher. |
| Async | Selected method returns work handle. | Separate method return from true completion. |
| Performance | Pointcut called frequently. | Measure overhead, log volume, allocations, and ensure no data leaks. |

**Sensible QA order:**

1. Check annotation declarations, `@Target`, `@Retention`, attributes, and placement locations.
2. Check which `Class`, `Method`, or bytecode information the matcher reads.
3. Check which join point kinds the tool supports.
4. Check the actual interception path: proxy vs. weaving, and whether callers are covered.
5. Run positive/negative tests, error paths, and cross-layer inheritance/metadata cases.
6. Test concurrency and load if advice uses context or carries significant cost.

Do not merely test “does advice run on one example”; also test **where it must not run** and potential bypass paths.

## 15. Self-assessment questions

**1.** A Java method has `@Tracked`, yet no tool reads the annotation or binds advice. What happens?

**Answer:** The marker remains metadata per its retention policy; no AOP behavior happens automatically.

**2.** Why is `@Retention(RUNTIME)` needed in the JDK proxy example?

**Answer:** The handler uses runtime reflection to retrieve annotations from `Method`; if the marker is not retained at runtime, this matcher cannot observe it.

**3.** Does a marker on an interface method automatically become a marker on the implementation method under `Method.getAnnotation`?

**Answer:** No. They are two separate declarations; the matcher must explicitly traverse or merge them if desired.

**4.** Does `@Inherited` cause overriding methods to inherit annotations from superclass methods?

**Answer:** No. `@Inherited` in Java governs annotation lookup on **classes** along superclass chains, not method annotation inheritance.

**5.** Does `@Observed` on a class make `Method.isAnnotationPresent(Observed.class)` true for all its methods?

**Answer:** Not by default. You need a type matcher or explicit lookup logic on the appropriate declaring/runtime class.

**6.** A repeatable annotation appears twice. Can we conclude advice runs twice?

**Answer:** No. The annotation count is data; pointcuts/advices have their own matching and occurrence rules.

**7.** A method is marked `@Tracked`, yet the target is called directly in a proxy-only system. Is advice guaranteed to run?

**Answer:** No. Metadata conditions may hold, yet the handler never receives calls bypassing the proxy.

**8.** A method is marked `@Counted` and annotation type `Counted` has meta-annotation `@ObservabilityMarker`. Why is `method.isAnnotationPresent(ObservabilityMarker.class)` not a reliable way to select the method?

**Answer:** Because `ObservabilityMarker` is declared on the **annotation type**, not directly on the method. A matcher supporting meta-annotations or multi-level metadata traversal is required.

**9.** What are the benefits and risks of selecting by annotation instead of method name?

**Answer:** Markers express semantic intent and rely less on naming conventions; however, missing markers, placing them on the wrong declaration, wrong retention, or uncovered interception paths will cause advice to be skipped.

## Conclusion

Selecting join points by annotations and metadata lets pointcuts express **semantic intent and applicability** rather than relying solely on names/signatures. To be accurate, you must answer four questions simultaneously: **where is the metadata located, at which stages does it survive, which exact declaration does the matcher read, and does the execution path pass through the AOP mechanism**. In Java, pay particular attention to retention, type-vs-method, interface-vs-implementation, `@Inherited`, repeatable/meta-annotations, and proxy/weaving capabilities. A reliable annotation-based pointcut requires positive tests, negative tests, error paths, and evidence of runtime coverage.
