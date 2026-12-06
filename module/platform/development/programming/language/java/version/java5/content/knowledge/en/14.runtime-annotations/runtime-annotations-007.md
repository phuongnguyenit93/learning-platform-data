# Errors When Annotation Types or Referenced Values Become Incompatible

## 1. Why can an annotation that was valid at compile time fail at runtime?

Annotations are metadata attached to Java declarations: classes, methods, fields, parameters, or other elements. Since Java 5, annotations can be retained in class files and read via **reflection** at runtime, helping frameworks configure processing without hard-coding every class.

For example, a task-processing library marks classes with an annotation:

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.annotation.ElementType;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface TaskPolicy {
    int timeoutSeconds() default 30;
}
```

The application compiles the task class:

```java
@TaskPolicy(timeoutSeconds = 60)
public class BillingTask {
}
```

A runtime component reads the configuration:

```java
TaskPolicy policy = BillingTask.class.getAnnotation(TaskPolicy.class);
if (policy != null) {
    System.out.println(policy.timeoutSeconds()); // 60 nếu các binary tương thích
}
```

If **the task class was compiled against library version A** but at runtime loads **the annotation definition or types referenced by the annotation from version B**, the metadata may no longer match. For instance:

- An enum constant that previously existed was deleted or renamed.
- A class stored in an annotation element disappeared from the classpath/module path.
- The return type of an annotation element changed from `int` to `String`.
- A required element was added to the annotation, yet old classes did not declare that element.
- Annotation data or a repeatable annotation's container no longer matches the format reflection expects.

**Result:** the source code of each component may have compiled normally, yet the program fails when reading metadata at runtime. This is a significant group of binary compatibility risks in modern Java applications, especially when updating dependencies, using plugins, or deploying multiple service versions.

This lesson clarifies **what errors appear, which conditions trigger them, how to detect them early, and how to design annotations capable of safe evolution**. The core mechanisms have existed since Java 5; repeatable annotations from Java 8 are included because they remain common today.

## 2. Runtime annotation reading mechanism: from class file to value

For reflection to read an annotation in the standard way, the annotation type needs `RUNTIME` retention:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface ComponentRole {
    String value();
}
```

Conceptually, the steps are:

```mermaid
flowchart TD
    A["Biên dịch class đã gắn annotation"] --> B["Lưu metadata vào .class"]
    B --> C["Chạy với classpath / module path hiện tại"]
    C --> D["Reflection: getAnnotation / getAnnotationsByType"]
    D --> E["Đọc từng phần tử: value(), type(), mode() ..."]
    E --> F{"Metadata còn khớp định nghĩa đang nạp?"}
    F -->|"Có"| G["Trả về giá trị"]
    F -->|"Không"| H["Exception hoặc lỗi định dạng phù hợp"]
```

You must distinguish between **the returned annotation object** and **the value of each element** of the annotation:

```java
TaskPolicy policy = BillingTask.class.getAnnotation(TaskPolicy.class);
int timeout = policy.timeoutSeconds();
```

The first call retrieves the annotation; the second call requests decoding the `timeoutSeconds` value. Some errors related to invalid values may appear **when accessing the element**; some malformed metadata errors may appear **immediately during scanning/reading the annotation**. Do not assume every error occurs on the exact same line across all JVM versions and all APIs.

`@Retention(CLASS)` is the default if retention is omitted; the annotation may remain in the class file but is **not available through standard reflection**. `@Retention(SOURCE)` only retains for the source stage. Not seeing an annotation due to retention is not an element compatibility error like the exceptions in the next table.

## 3. Identification table of important errors

| Scenario occurring | Common error type | Technical cause |
|---|---|---|
| A `Class<?>` element references a class that cannot be loaded in the JVM | `TypeNotPresentException` | The class value in metadata cannot be resolved into a `Class` |
| An enum element points to a constant that was removed/renamed | `EnumConstantNotPresentException` | The enum value stored in metadata no longer exists |
| The type of an annotation element changed incompatibly | `AnnotationTypeMismatchException` | Compiled data does not match the current element type |
| A new required element was added without old annotations providing a value | `IncompleteAnnotationException` | Missing element with no `default` either |
| Malformed annotation metadata; invalid repeatable annotation container | `AnnotationFormatError` | Parser or reflection API detects invalid annotation structure |
| Changed/missing dependency causes a class needed for loading not to exist | May be `ClassNotFoundException`, `NoClassDefFoundError`, or other linkage errors | General class loading and linking issue; distinguish from annotation element errors |

The first four exception types are common **unchecked** exceptions when accessing annotation elements under mismatched binary versions. `AnnotationFormatError` extends `Error`, indicating an abnormal issue in metadata structure; its operational handling differs from regular input configuration errors.

Do not treat this table as a guarantee that a given operation always throws one exact error type: the outcome depends on **where the error actually arises**, type loadability, and the API being called.

## 4. EnumConstantNotPresentException: enum constant no longer exists

An annotation can declare an enum-typed element. Each enum value in an annotation is described by the enum type and **constant name**, not by `ordinal()`.

### 4.1. Initial library version

Suppose version 1 has the enum:

```java
public enum DeliveryMode {
    STANDARD,
    EXPRESS
}
```

And the annotation:

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.annotation.ElementType;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface Delivery {
    DeliveryMode mode();
}
```

A class compiled against version 1:

```java
@Delivery(mode = DeliveryMode.EXPRESS)
public class CheckoutHandler {
}
```

### 4.2. New library version no longer has EXPRESS

Version 2 changes the enum:

```java
public enum DeliveryMode {
    STANDARD,
    PRIORITY
}
```

If the old `CheckoutHandler.class` is kept while runtime uses version 2 of `DeliveryMode`, the metadata still references the name `EXPRESS`. When read at runtime:

```java
Delivery config = CheckoutHandler.class.getAnnotation(Delivery.class);

DeliveryMode mode = config.mode();
// Có thể ném EnumConstantNotPresentException:
// enum không còn hằng số EXPRESS.
```

`EnumConstantNotPresentException` provides diagnostic information:

```java
try {
    DeliveryMode mode = config.mode();
    System.out.println(mode);
} catch (EnumConstantNotPresentException ex) {
    System.err.println("Enum type: " + ex.enumType().getName());
    System.err.println("Missing constant: " + ex.constantName());
    throw ex;
}
```

**Proper fix:** restore compatibility by keeping the old constant while consumers still exist, recompile all dependent classes, and/or perform contract-guided migration. Avoid assuming renaming an enum is just an internal refactor when the enum appears in annotations or persisted data.

### 4.3. Distinguishing from valueOf

```java
DeliveryMode.valueOf("EXPRESS");
```

If only version 2 of the enum is present, `valueOf` throws `IllegalArgumentException`. That is a normal enum name lookup error. **When retrieving a missing enum value from compiled annotation metadata**, the specific exception is `EnumConstantNotPresentException`. Both situations have similar causes, but different API contexts.

## 5. TypeNotPresentException: Class element references an unloadable class

An annotation often carries information about an implementation class, such as a strategy or handler:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface UsesHandler {
    Class<?> value();
}
```

When compiled against version 1:

```java
@UsesHandler(LegacyHandler.class)
public class EventSubscriber {
}
```

In a later runtime version, if `LegacyHandler` is deleted, moved to another package, or absent from the corresponding module/class loader, reading the `Class` from the annotation can fail:

```java
UsesHandler meta =
        EventSubscriber.class.getAnnotation(UsesHandler.class);

Class<?> handlerType = meta.value();
// Có thể ném TypeNotPresentException
// nếu LegacyHandler không thể được JVM truy cập.
```

This exception holds useful details:

```java
try {
    Class<?> handlerType = meta.value();
    System.out.println(handlerType.getName());
} catch (TypeNotPresentException ex) {
    System.err.println("Unavailable type: " + ex.typeName());
    System.err.println("Underlying cause: " + ex.getCause());
    throw ex;
}
```

**Important:** a `Class<?>` annotation value is a **class descriptor**, not an object instantiated with `new`. Reading `meta.value()` retrieves the `Class` object; instantiating the handler is a separate step where other errors may occur.

Similar situations can arise with `Class<?>[]` elements or nested annotations containing class-typed elements. A class can "exist" in source code yet be unavailable in the running environment due to packaging missing a JAR, an unresolved module, or a class loader unable to see that type.

### 5.1. Do not equate every missing-class error with TypeNotPresentException

`Class.forName("...")` can throw `ClassNotFoundException` when manually loading a class by name. When the JVM links classes that directly depend on a non-existent class, `NoClassDefFoundError` can occur. **`TypeNotPresentException` in this lesson is tied to reading a class-typed annotation element**; do not use it to explain all classpath errors.

Examine the full stack trace and class name reported in the exception to distinguish **a class missing application-wide** from **an unresolvable class value referenced by an annotation**.

## 6. AnnotationTypeMismatchException: annotation element type changed

The compiler records metadata according to **the annotation definition at the time the annotated class was compiled**. If that definition later changes an element type, old metadata can become wrongly typed.

### 6.1. Version 1: timeout has type int

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface RetryPolicy {
    int timeoutSeconds();
}

@RetryPolicy(timeoutSeconds = 20)
public class PaymentWorker {
}
```

The `import` statements for `Retention`, `Target`, `ElementType`, and `RetentionPolicy` are omitted in this short snippet; use the full imports as in the Section 2 example when creating an actual file.

### 6.2. Version 2: return type changed to String

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface RetryPolicy {
    String timeoutSeconds();
}
```

If `PaymentWorker.class` compiled from version 1 is kept while the JVM loads version 2 of `RetryPolicy.class`, the value `20` is encoded as an integer, whereas `timeoutSeconds()` now has return type `String`.

```java
RetryPolicy policy =
        PaymentWorker.class.getAnnotation(RetryPolicy.class);

String timeout = policy.timeoutSeconds();
// Có thể ném AnnotationTypeMismatchException.
```

This exception provides:

```java
try {
    System.out.println(policy.timeoutSeconds());
} catch (java.lang.annotation.AnnotationTypeMismatchException ex) {
    if (ex.element() != null) {
        System.err.println("Changed element: " + ex.element().getName());
    }
    System.err.println("Found old data type: " + ex.foundType());
    throw ex;
}
```

`foundType()` is a string describing the data found; **the format is not fixed by specification** and may or may not include the value. `element()` may be absent in certain situations; therefore, do not parse the error message by splitting strings.

**Better approach:** avoid changing the return type of a released annotation element. To add a value represented in a new format, create a new element with a different name and keep the old element working during a transition period; or release a new annotation type with its own contract.

## 7. IncompleteAnnotationException: adding a required element absent from old data

An annotation type can gain new elements. But what happens with classes compiled before that element existed?

### 7.1. Initial version

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface Feature {
    String name();
}

@Feature(name = "payments")
public class PaymentFeature {
}
```

### 7.2. Later version adds required owner

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface Feature {
    String name();
    String owner(); // Không có giá trị mặc định
}
```

If the old `PaymentFeature.class` runs against the new `Feature` definition, the old class's metadata **does not contain the `owner` element**, while the new definition requires that element and has no default.

```java
Feature feature = PaymentFeature.class.getAnnotation(Feature.class);

System.out.println(feature.name());  // Có thể đọc "payments".
System.out.println(feature.owner()); // IncompleteAnnotationException
```

This exception indicates **the annotation is missing a component required by the current contract**:

```java
try {
    System.out.println(feature.owner());
} catch (java.lang.annotation.IncompleteAnnotationException ex) {
    System.err.println("Annotation: " + ex.annotationType().getName());
    System.err.println("Missing element: " + ex.elementName());
    throw ex;
}
```

### 7.3. Adding a default to preserve compatibility

If the new element **has a sensible default**, previously compiled classes can use the default value without re-annotating:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface Feature {
    String name();
    String owner() default "unassigned";
}
```

When reading the old class, `feature.owner()` receives `"unassigned"` provided by the current annotation type definition. This is a pragmatic choice when the default value has safe and acceptable semantics.

**Do not abuse defaults:** if `owner` is mandatory for access control or compliance, an arbitrary default value can hide missing configuration. In that case, manage migration and validate explicitly at startup; do not sacrifice correctness merely to avoid an exception.

## 8. AnnotationFormatError: invalid metadata structure

`AnnotationFormatError` is an `Error` thrown when the parser reads annotation metadata in a class file and detects an invalid structure.

A notable case in Java 8+ is **repeatable annotations**. A repeatable annotation type has a **container annotation**, typically owning a `value()` element returning an array of the repeatable annotation type.

Valid declaration pair:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@Repeatable(Tags.class)
@interface Tag {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Tags {
    Tag[] value();
}

@Tag("billing")
@Tag("critical")
class PaymentOperation {
}
```

Reading the list:

```java
Tag[] tags = PaymentOperation.class.getAnnotationsByType(Tag.class);

for (Tag tag : tags) {
    System.out.println(tag.value());
}
```

If in an incompatible binary state, `@Repeatable` on `Tag` still points to `Tags` yet the container **no longer declares `value()` returning `Tag[]`**, annotation-reading APIs can throw `AnnotationFormatError`.

Example **solely to illustrate the erroneous idea**, not a pair of sources that can compile together:

```java
// Metadata Tag vẫn chỉ tới Tags.
// Nhưng bản binary Tags được nạp lại mang hợp đồng sai:

@interface Tags {
    String[] value(); // Không còn là Tag[].
}

// Nếu biên dịch các kiểu này cùng @Repeatable(Tags.class),
// compiler phải từ chối cấu trúc container sai.
```

In practice, this error can arise from **mixing multiple JAR versions**, generating bytecode with another tool, or invalid metadata transformations. Do not try to work around it by "ignoring an annotation" and continuing to run when critical configuration metadata is corrupted.

Distinguish: `AnnotationFormatError` is a structural error reading annotations, whereas `AnnotationTypeMismatchException` is an error when a specific element holds data whose type no longer matches. Identifying the exact cause relies on **the stack trace and the loaded pair of binaries**.

## 9. What happens when the annotation type itself no longer exists?

There are two situations easily lumped together:

**Situation A — An annotation element points to a class that disappeared.** For example, `@UsesHandler(LegacyHandler.class)` in Section 5: when accessing the class-valued element, `TypeNotPresentException` is the typical error.

**Situation B — The annotation definition itself disappeared.** For example, an old class file still records `@OldAudit`, yet `OldAudit.class` is absent at runtime. In this case, behavior depends on the JVM, class loader, and scanning API in use: one tool might simply not see an annotation it cannot load, while another tool might fail when actively loading classes or linking dependencies.

Do not assert that Situation B **always** causes `TypeNotPresentException`. Check whether the system uses standard reflection, a bytecode scanner, or another annotation processor/framework; each mechanism may have its own metadata-reading and error-reporting policy.

Several things to check:

- Is the annotation type present in the right dependency version?
- Are multiple versions with the same binary name on the classpath or module path?
- Which class loader is the component running in? Do plugins and the host application share the same annotation API?
- Was the package/class renamed without recompiling old artifacts?
- Does the annotation have `@Retention(RUNTIME)`? Changing retention can prevent reflection from seeing the annotation even when the class loads fine.

Loading/linking issues and annotation parsing issues can be related, so handle them according to the actual mechanism rather than relying on a single exception type.

## 10. Timing of errors: getAnnotation may succeed, and reading a member fails

Consider:

```java
Feature annotation = PaymentFeature.class.getAnnotation(Feature.class);

if (annotation != null) {
    String name = annotation.name();
    String owner = annotation.owner(); // Có thể lỗi với binary cũ.
}
```

`getAnnotation(...)` may construct/return an object representing the annotation before all elements have been accessed. Missing-element or type-mismatch errors are often reported when calling the corresponding element method.

However, for malformed metadata or failed class loading, an annotation-scanning API may fail earlier. Therefore, when writing configuration classes, **read and validate all required elements in a configuration validation step**, rather than deferring until the first request.

### 10.1. APIs with different purposes

| API | Purpose | Diagnostic reminder |
|---|---|---|
| `getAnnotation(A.class)` | Find an annotation of type `A` on an element | May return `null`; member values might not yet be accessed |
| `getDeclaredAnnotation(A.class)` | Read only directly declared annotations | Does not search superclasses via `@Inherited` |
| `getAnnotations()` | Retrieve present annotations | May trigger metadata parsing during scan |
| `getAnnotationsByType(A.class)` | Retrieve annotations including repeatable ones | Pay attention to the `@Repeatable` container |
| `annotation.member()` | Read element value | May trigger element compatibility errors per the table in Section 3 |

Two APIs returning different results **is not enough to conclude the class file is corrupted**. For example, `@Inherited` and `@Repeatable` naturally alter how annotations are looked up; separate **"not found"** issues from **"found but cannot be decoded"** issues.

## 11. Reading metadata safely at startup boundaries

A custom library using annotations should have a centralized point to turn metadata into **validated** application configuration, instead of letting many services arbitrarily read annotations at different times.

Example class reusing the `TaskPolicy` definition from Section 1:

```java
import java.lang.annotation.AnnotationTypeMismatchException;
import java.lang.annotation.IncompleteAnnotationException;

public final class PolicyReader {
    private PolicyReader() {
    }

    public static int timeoutSeconds(Class<?> taskType) {
        TaskPolicy annotation =
                taskType.getAnnotation(TaskPolicy.class);

        if (annotation == null) {
            throw new IllegalArgumentException(
                    "Missing @TaskPolicy on " + taskType.getName());
        }

        try {
            int timeout = annotation.timeoutSeconds();
            if (timeout <= 0) {
                throw new IllegalArgumentException(
                        "timeoutSeconds must be positive: "
                        + taskType.getName());
            }
            return timeout;
        } catch (AnnotationTypeMismatchException
                 | IncompleteAnnotationException
                 | EnumConstantNotPresentException
                 | TypeNotPresentException ex) {
            throw new IllegalStateException(
                    "Incompatible annotation metadata on "
                    + taskType.getName(), ex);
        }
    }
}
```

The exceptions listed in the example are the group that can occur when extending `TaskPolicy` to other elements; specifically, `int`-typed `timeoutSeconds()` in the current example relates most directly to **type mismatch** or **incomplete annotation**. Listing the remaining error types shows where to group errors when adding enum-valued or class-valued elements; it does not mean an `int` call could throw all of them on its own.

In production systems, read **all truly required elements** during the startup phase, validate value ranges, and log full class/annotation names; afterward, use only normalized configuration. Do not catch all `RuntimeException`s, as that can mask other application bugs.

**`AnnotationFormatError` is an `Error`**, which is why the example intentionally excludes it from recoverable exceptions. When a system reading critical metadata encounters a format error, the usual remedy is fixing the artifact/dependency and restarting with the right build, rather than continuing to operate in an indeterminate state.

## 12. Why is changing an annotation type a public contract change?

Annotations are not merely "decorative comments." Once `Retention(RUNTIME)` is used and a library reads it, element names, element types, enums, and class-valued references become a **contract between producer and consumer**.

Consider an upgrade lifecycle:

```mermaid
sequenceDiagram
    participant P as Producer (biên dịch class)
    participant B as Class file cũ
    participant R as Runtime mới
    participant A as Annotation reader

    P->>B: Ghi @Feature(name="payments")
    R->>R: Nạp Feature mới có owner() bắt buộc
    A->>B: getAnnotation(Feature.class)
    B-->>A: Metadata từ phiên bản cũ
    A->>B: feature.owner()
    B-->>A: IncompleteAnnotationException
```

Version mismatches can occur even within **a single application** if build caches are stale, dependency resolution differs between compile and runtime, or old JARs are packaged alongside new JARs.

Hence we must distinguish:

- **Source compatibility:** if old source code is recompiled against the new API, will the compiler accept it?
- **Binary compatibility:** can already-compiled class files link against the new runtime API?
- **Behavioral compatibility:** does the program continue reading metadata with the intended semantics?

A change might cause no error during class loading, yet fail **when an annotation element is read**. You cannot conclude the system is compatible simply because the application started and loaded its classes.

## 13. Design practices to avoid errors

### 13.1. Prefer additive evolution with defaults

When adding a new element to an already-released annotation:

```java
public @interface TaskPolicy {
    int timeoutSeconds() default 30;
    String owner() default "unassigned";
}
```

If the default has valid semantics, older classes do not need to write `owner` explicitly. This reduces the risk of `IncompleteAnnotationException` when reading old class files.

However, if `owner` is mandatory for security, do not invent a fake default. Instead, require updating all annotation usage sites, run tests before rollout, and validate configuration at startup.

### 13.2. Avoid renaming enum constants already referenced

```java
enum Mode {
    BASIC,
    ADVANCED
}
```

If `@Policy(mode = Mode.ADVANCED)` already exists in old class files, replacing `ADVANCED` with `PREMIUM` without converting old artifacts can trigger `EnumConstantNotPresentException`. Retain the old constant for a compatibility period or publish a new annotation schema if semantics must change.

### 13.3. Keep element return types stable

Do not replace:

```java
int timeoutSeconds();
```

with:

```java
String timeoutSeconds();
```

within the same annotation type already used by many classes, unless there is a synchronized upgrade and recompilation plan. If you want to add a new configuration form, consider a differently named element or a new annotation type.

### 13.4. Be careful with class-valued elements

A configuration like `@UsesHandler(HandlerV1.class)` creates a binary dependency on the `HandlerV1` class. When renaming/moving classes, audit every annotated class and the modules that must load them.

You can replace configuration with stable logical names (`String`) in some plugin systems to reduce direct binary coupling to classes, but when doing so, maintain a validated registry and a policy for unknown names. **Do not switch to strings just to hide missing-class errors**, because strings sacrifice compile-time type checking.

### 13.5. Keep repeatable annotations and containers synchronized

With `@Repeatable(Container.class)`, `Container.value()` must return an array of the exact repeatable annotation type. Changing type, retention, or target without synchronized updates can lead to compile errors or metadata errors when mixing binaries.

### 13.6. Packaging and classpath control

In CI/CD, inspect the dependency tree, detect duplicate versions of the same library, and ensure compile/runtime artifacts are built from matching BOMs or lockfiles. With plugins or custom class loaders, define clearly in which class loader the annotation API must be shared.

## 14. Guide to diagnosing a real incident

Suppose a service reports:

```text
java.lang.EnumConstantNotPresentException:
    example.DeliveryMode.EXPRESS
```

Do not immediately add a `catch` to ignore the value. Proceed in order:

1. **Read the exception and stack trace:** identify the annotation type, the element being accessed, the missing enum/class name, or the mismatched data type.
2. **Identify the annotated class:** against which dependency version was this class compiled, and when? Is an artifact class file left over from an old build?
3. **Check the running version:** from which artifact/JAR did the runtime load the enum, annotation type, and dependency? Are there duplicate versions on the classpath?
4. **Compare contracts:** between compile-time and runtime, was a constant deleted, a return type changed, a required element added, or a container modified?
5. **Fix the root cause:** align binaries to compatible versions, add a valid default, or build a migration; then build/redeploy synchronously.
6. **Prevent recurrence:** add integration tests that read metadata of **all supported classes**, rather than testing only a newly compiled class.

### 14.1. Quick differentiation via exception properties

Useful diagnostic methods:

```java
// enum missing:
ex.enumType();
ex.constantName();

// class-valued member missing:
typeEx.typeName();
typeEx.getCause();

// annotation type/value mismatch:
mismatchEx.element();
mismatchEx.foundType();

// missing required annotation member:
incompleteEx.annotationType();
incompleteEx.elementName();
```

The variable names merely illustrate methods on **the exact exception types**, not a standalone compilable Java block. For `foundType()`, do not assume a fixed string format. When logging, include the scanned class name, class loader, or module if the environment has multiple dependency sources.

## 15. Practice exercise: library upgrade scenario

**Context:** A library `task-api` provides a `@TaskConfig` annotation used on task classes. An application retains classes compiled before upgrading the library.

First version:

```java
enum Engine {
    STANDARD,
    FAST
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface TaskConfig {
    Engine engine();
    int retries() default 1;
}

@TaskConfig(engine = Engine.FAST)
class DailyTask {
}
```

Address the following requirements without mixing different versions of the annotation definition in the same source compilation:

1. **Removed constant:** Suppose `Engine.FAST` is removed from the runtime binary while the old `DailyTask.class` is kept. Predict the exception when accessing `config.engine()` and propose an upgrade plan.
2. **Added required element:** Suppose the new annotation adds `String owner();` without a default. Analyze the result when reading `config.owner()` on the old class.
3. **Added element with default:** Change it to `String owner() default "unknown";`. Explain why the old class can retrieve this value and evaluate whether the default is valid for business logic.
4. **Changed element type:** Try replacing `int retries()` with `String retries()` in the new annotation type. Predict the error when reading old data.
5. **Class-valued element:** Add `Class<?> handler()` and attach `LegacyHandler.class` in the compiled application version. When `LegacyHandler` is missing at runtime, identify the error that may occur when accessing the element.
6. **Container violating contract:** With `@Repeatable`, explain the requirement on `Container.value()` and the error group when the container binary is structurally invalid.
7. **Test design:** Describe an integration test that reads **every element** of annotations across real classes, including class files compiled with the old version, using the exact new runtime dependency set.

**Evaluation criteria:** learners correctly identify the scenarios for `EnumConstantNotPresentException`, `TypeNotPresentException`, `AnnotationTypeMismatchException`, `IncompleteAnnotationException`, and `AnnotationFormatError`; distinguish annotation decoding errors from general class-loading errors; and propose fixes via **contract compatibility**, without hiding errors with unconditional `catch` blocks.

## 16. Core takeaways

- Annotations with `RUNTIME` retention are only safe when **the annotated class** and **the annotation, enum, and referenced type definitions at runtime** remain compatible.
- `EnumConstantNotPresentException` is typically tied to an **enum constant that disappeared** from the runtime definition.
- `TypeNotPresentException` is typically tied to a **`Class`-typed element** pointing to a type absent or inaccessible in the JVM.
- `AnnotationTypeMismatchException` reflects **metadata value not matching the current annotation element type**.
- `IncompleteAnnotationException` reflects a **missing required element with no default**.
- `AnnotationFormatError` is an **Error** for invalid annotation metadata structure; for repeatable annotations, keep the container faithful to its contract.
- Errors may appear when **reading individual elements**, even after successfully retrieving the annotation object. Validate configuration early and verify binaries in the deployment pipeline.
- When evolving an annotation API, prefer **meaningful defaults**, keep element names/types stable, and avoid removing enum constants or class-valued dependencies while users still have old class files.

### Standard references

- [Java SE API — AnnotatedElement (semantics and errors when reading annotations)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedElement.html)
- [Java SE API — TypeNotPresentException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/TypeNotPresentException.html)
- [Java SE API — EnumConstantNotPresentException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/EnumConstantNotPresentException.html)
- [Java SE API — AnnotationTypeMismatchException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/AnnotationTypeMismatchException.html)
- [Java SE API — IncompleteAnnotationException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/IncompleteAnnotationException.html)
- [Java SE API — AnnotationFormatError](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/AnnotationFormatError.html)
- [Java Language Specification — Section 9.6 on annotation interfaces](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6)
