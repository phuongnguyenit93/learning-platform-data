# Reading Annotation Element Values and Defaults

## 1. Context: what information do annotations store at runtime?

Annotations are a foundational feature introduced in Java 5 that remains widely used in modern Java, especially in frameworks, testing libraries, data mapping tools, and metadata-driven configuration systems. An annotation can contain **elements**, such as retry counts, operation names, or permission lists. These elements are declared like parameterless methods inside `@interface`.

When an annotation has `@Retention(RetentionPolicy.RUNTIME)`, a program can use **reflection** to find the annotation on a class, method, field, or other component, and then read its elements. An element may have been passed **explicitly** where the annotation is applied, or it may receive its **default value** from the annotation definition.

Example:

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;

@Retention(RetentionPolicy.RUNTIME)
@interface RetryPolicy {
    int attempts() default 3;
    String operation();
}

@RetryPolicy(operation = "send-email")
class EmailJob {
}
```

For `EmailJob`:

- `operation()` returns `"send-email"` because the value was specified explicitly.
- `attempts()` returns `3` because this element was omitted at the usage site and has `default 3` in the definition.

The goal of this lesson is to understand **reading effective values** and **reading declared default values** using standard Java APIs, while properly handling cases where an annotation is absent or has no default.

After this lesson, you will be able to:

1. Declare annotations readable at runtime and choose an appropriate target scope.
2. Find annotations on a class, method, or field using `getAnnotation(...)`.
3. Read element values through methods on the annotation object.
4. Use `Method.getDefaultValue()` to determine whether an annotation definition has a default.
5. Distinguish `null` meaning "annotation absent", "no default", and a valid annotation element value.
6. Handle primitive, enum, `Class`, nested annotation, and array types when reading metadata.

## 2. Conditions for reading annotations at runtime

The three common values of `RetentionPolicy`:

| Retention | Meaning | Readable via core reflection at runtime? |
| --- | --- | --- |
| `SOURCE` | Kept only in source code, not included in the class file under standard annotation retention | No |
| `CLASS` | Written to the class file, but not required to be present for reflection at runtime; this is the default retention when `@Retention` is omitted | Not via standard `getAnnotation(...)` |
| `RUNTIME` | Retained so the program can read it via reflection | Yes |

To read an annotation in a running program, declare:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
@interface Tracked {
    String value() default "default-name";
}
```

`@Target` specifies where the annotation is allowed to appear. Here `TYPE` allows placing it on classes and `METHOD` allows placing it on methods. `@Target` does not determine whether the annotation is retained at runtime; that is the responsibility of `@Retention`.

A practical note: **having an annotation in source code is not enough for `getAnnotation` to read it**. If `@Retention(RUNTIME)` is omitted, reading may return `null` even though the annotation is attached in source code.

## 3. Finding annotations via reflection

Reflective elements in Java such as `Class`, `Method`, and `Field` implement the `AnnotatedElement` interface. This interface provides the annotation-reading API, with `getAnnotation(Class<T>)` being the most fundamental option.

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;

@Retention(RetentionPolicy.RUNTIME)
@interface Role {
    String value();
}

@Role("administrator")
class AdminService {
}

class GuestService {
}

public class RoleReader {
    public static void main(String[] args) {
        Role admin = AdminService.class.getAnnotation(Role.class);
        if (admin != null) {
            System.out.println(admin.value()); // administrator
        }

        Role guest = GuestService.class.getAnnotation(Role.class);
        System.out.println(guest == null); // true
    }
}
```

Calling `AdminService.class.getAnnotation(Role.class)` returns an annotation instance if an annotation of type `Role` is present according to API rules; otherwise, it returns `null`. Therefore, you must **check for `null` before calling elements** like `value()`.

### 3.1. On classes, methods, and fields

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.reflect.Field;
import java.lang.reflect.Method;

@Retention(RetentionPolicy.RUNTIME)
@interface Label {
    String value() default "unnamed";
}

@Label("type")
class OrderService {
    @Label("id-field")
    private long id;

    @Label("submit-method")
    public void submit() {
    }
}

public class LabelReader {
    public static void main(String[] args) throws ReflectiveOperationException {
        Label typeLabel = OrderService.class.getAnnotation(Label.class);

        Field idField = OrderService.class.getDeclaredField("id");
        Label fieldLabel = idField.getAnnotation(Label.class);

        Method submit = OrderService.class.getDeclaredMethod("submit");
        Label methodLabel = submit.getAnnotation(Label.class);

        System.out.println(typeLabel.value());   // type
        System.out.println(fieldLabel.value());  // id-field
        System.out.println(methodLabel.value()); // submit-method
    }
}
```

`getDeclaredField` and `getDeclaredMethod` find members **declared in the class**, including `private` ones. Retrieving a `Field` or `Method` object and reading its annotations does not require executing the method or reading the field's value. In modern Java, you should still keep **reading metadata** separate from **accessing private data**; the two operations have different access rules.

Complete program snippets in this lesson can be placed in separate `.java` files matching the `public` class name; do not combine multiple `public` classes from different examples into the same file.

### 3.2. `getAnnotation` differs from `getDeclaredAnnotation`

Since Java 8, `AnnotatedElement` also provides `getDeclaredAnnotation(...)` to retrieve only annotations **directly attached**. This remains a useful API today.

```java
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@interface Region {
    String value() default "global";
}

@Region("asia")
class BaseService {
}

class ChildService extends BaseService {
}

public class InheritedAnnotationDemo {
    public static void main(String[] args) {
        Region fromHierarchy = ChildService.class.getAnnotation(Region.class);
        Region direct = ChildService.class.getDeclaredAnnotation(Region.class);

        System.out.println(fromHierarchy.value()); // asia
        System.out.println(direct == null);         // true
    }
}
```

`@Inherited` only affects annotation inheritance on **classes**; it does not automatically apply to overridden or hidden method/field annotations. If you need to check "was this annotation written directly on this exact element?", `getDeclaredAnnotation` expresses that intent more clearly.

## 4. Reading effective values using element methods

The simplest and most strongly typed way to read values is **calling the element method directly on the annotation object**.

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;

@Retention(RetentionPolicy.RUNTIME)
@interface RateLimit {
    int requestsPerMinute() default 60;
    String group();
}

@RateLimit(group = "public")
class PublicEndpoint {
}

@RateLimit(group = "internal", requestsPerMinute = 120)
class InternalEndpoint {
}

public class RateLimitReader {
    public static void main(String[] args) {
        RateLimit first = PublicEndpoint.class.getAnnotation(RateLimit.class);
        RateLimit second = InternalEndpoint.class.getAnnotation(RateLimit.class);

        System.out.println(first.group());             // public
        System.out.println(first.requestsPerMinute()); // 60 (default)

        System.out.println(second.group());             // internal
        System.out.println(second.requestsPerMinute()); // 120 (tường minh)
    }
}
```

Note:

- `group()` returns `String`, while `requestsPerMinute()` returns a primitive `int`. These are **metadata-reading methods**, not constructors or request-handling functions.
- When the annotation is found and metadata is valid, calling an element method returns the **effective value**: the explicit value if provided, or the `default` value otherwise.
- Reading only describes metadata. Annotations do not automatically throttle requests; the application or framework must implement the rate-limiting logic.

### 4.1. Explicit value matching the default value

```java
@RateLimit(group = "a")
class AEndpoint {
}

@RateLimit(group = "b", requestsPerMinute = 60)
class BEndpoint {
}
```

When reading via `getAnnotation(...).requestsPerMinute()`, both classes return `60`. The standard annotation object API **does not have a `wasExplicitlySpecified()` method**. Simply comparing the effective value against the default cannot tell for sure whether the annotation author specified it explicitly or omitted the element, since both cases can yield the same value.

If business logic needs to distinguish "user did not configure" from "explicitly configured equal to the default", encode that distinction into the metadata or configuration design instead of guessing from the read result.

## 5. Reading declared default values with `Method.getDefaultValue()`

There are two different questions:

1. "How many requests per minute does the annotation on `PublicEndpoint` specify?" → Retrieve the annotation object and call `requestsPerMinute()`, receiving `60`.
2. "What default does the `RateLimit` annotation type define for `requestsPerMinute()`?" → Reflect on **the element method in `RateLimit.class`** and call `Method.getDefaultValue()`, receiving `Integer.valueOf(60)`.

Example:

```java
import java.lang.reflect.Method;

public class DefaultValueReader {
    public static void main(String[] args) throws NoSuchMethodException {
        Method limitElement =
                RateLimit.class.getDeclaredMethod("requestsPerMinute");
        Object declaredDefault = limitElement.getDefaultValue();

        System.out.println(declaredDefault);                  // 60
        System.out.println(declaredDefault instanceof Integer); // true

        Method requiredElement = RateLimit.class.getDeclaredMethod("group");
        System.out.println(requiredElement.getDefaultValue()); // null
    }
}
```

In this example, `RateLimit` is the annotation type declared in the previous section; when placed in a standalone file, the `RateLimit` definition must be on the classpath.

Contract of `Method.getDefaultValue()`:

- Returns an `Object` representing the default value of the **annotation element** represented by the `Method` object.
- When the element has a primitive type, the returned result is **boxed** into its corresponding wrapper class: `int` → `Integer`, `boolean` → `Boolean`, etc.
- Returns `null` if the element **has no default** or if the `Method` does not represent an element declared in an annotation type.
- Does not tell the effective value on a specific annotated class or method; it only reflects the definition of the **annotation type**.

General example when analyzing an annotation type:

```java
import java.lang.reflect.Method;

for (Method element : RateLimit.class.getDeclaredMethods()) {
    System.out.println(element.getName()
            + " -> default=" + element.getDefaultValue());
}
```

The output may include `requestsPerMinute -> default=60` and `group -> default=null`. **The order** returned by `getDeclaredMethods()` is not guaranteed; do not write logic relying on this print order.

### 5.1. Do not confuse `getDefaultValue()` with `isDefault()`

`Method.getDefaultValue()` reads the default value of an **annotation element** (an API since Java 5).

In modern Java, `Method.isDefault()` has a different meaning: it checks whether a method is an **interface default method** (a method with an implementation body). Do not use `isDefault()` to check whether an annotation element declares `default 60`.

## 6. Data types readable at runtime

Annotation element types are restricted by the JLS: primitives, `String`, `Class`, enums, another annotation type, or one-dimensional arrays of those types. When read via the element method, the result has the exact declared type; when reading the default via reflection, the result has type `Object` and must be handled appropriately.

Example:

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.util.Arrays;

enum Mode {
    SAFE, FAST
}

@Retention(RetentionPolicy.RUNTIME)
@interface Owner {
    String name();
}

@Retention(RetentionPolicy.RUNTIME)
@interface JobMetadata {
    int retries() default 3;
    boolean enabled() default true;
    String category() default "general";
    Mode mode() default Mode.SAFE;
    Class<?> payloadType() default String.class;
    Owner owner() default @Owner(name = "unknown");
    String[] tags() default {};
}

@JobMetadata(tags = {"batch", "io"}, mode = Mode.FAST)
class ImportTask {
}

public class MetadataTypesDemo {
    public static void main(String[] args) {
        JobMetadata metadata = ImportTask.class.getAnnotation(JobMetadata.class);

        int retries = metadata.retries();
        boolean enabled = metadata.enabled();
        String category = metadata.category();
        Mode mode = metadata.mode();
        Class<?> payloadType = metadata.payloadType();
        String ownerName = metadata.owner().name();
        String[] tags = metadata.tags();

        System.out.println(retries);                 // 3
        System.out.println(enabled);                 // true
        System.out.println(category);                // general
        System.out.println(mode);                    // FAST
        System.out.println(payloadType.getName());   // java.lang.String
        System.out.println(ownerName);               // unknown
        System.out.println(Arrays.toString(tags));   // [batch, io]
    }
}
```

### 6.1. Reading typed defaults via reflection

Assuming `JobMetadata` is defined as above:

```java
import java.lang.reflect.Method;
import java.util.Arrays;

Method retriesMethod = JobMetadata.class.getDeclaredMethod("retries");
Integer retriesDefault = (Integer) retriesMethod.getDefaultValue();

Method tagsMethod = JobMetadata.class.getDeclaredMethod("tags");
String[] tagsDefault = (String[]) tagsMethod.getDefaultValue();

Method ownerMethod = JobMetadata.class.getDeclaredMethod("owner");
Owner ownerDefault = (Owner) ownerMethod.getDefaultValue();

System.out.println(retriesDefault);              // 3
System.out.println(Arrays.toString(tagsDefault)); // []
System.out.println(ownerDefault.name());          // unknown
```

These are **illustrative statements inside a method** declared with `throws NoSuchMethodException` or equivalent exception handling.

For array elements, use `Arrays.toString(...)` or iterate over elements to display contents; printing an array directly via `System.out.println(tags)` does not produce a readable list. Do not mutate a returned array expecting to alter the actual annotation: annotation metadata is treated as declarative configuration, not mutable storage updatable through reflective results.

## 7. Distinguishing `null` cases

Several reflection APIs return `null` but carry different meanings:

| Expression | When is it `null`? | How to handle |
| --- | --- | --- |
| `clazz.getAnnotation(Config.class)` | An annotation of type `Config` is not present per API rules | Check before reading elements |
| `elementMethod.getDefaultValue()` | The annotation element has no default; or the method is not an annotation element | Check the element definition or apply a required rule |
| `annotation.value()` | Does not return `null` for a valid annotation per annotation value rules | Do not use `null` to represent "declared empty default" |

An annotation element **cannot be declared with a `null` value** at the usage site or in `default`. Therefore:

```java
@interface Limits {
    String[] tags() default {};
    String label() default "";
}
```

In the example, `tags()` defaults to an empty array and `label()` defaults to an empty string. Both differ from `null`. If you need to represent "unconfigured", explicitly define a meaningful sentinel value or use a separate metadata structure.

### 7.1. Using `isAnnotationPresent(...)` when only presence matters

```java
boolean present = EmailJob.class.isAnnotationPresent(RetryPolicy.class);
if (present) {
    RetryPolicy policy = EmailJob.class.getAnnotation(RetryPolicy.class);
    System.out.println(policy.attempts());
}
```

If you already need to read values, you can call `getAnnotation(...)` once and check for `null` to avoid repeating the lookup. `isAnnotationPresent` is useful when only a boolean condition is needed.

## 8. Runnable comprehensive example

Save the entire snippet below to `RuntimeAnnotationReadDemo.java`. It demonstrates reading elements with explicit values, elements using defaults, an absent annotation, and how to retrieve declared defaults via reflection. All main APIs remain relevant in modern Java.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedElement;
import java.lang.reflect.Method;
import java.util.Arrays;

enum Priority {
    NORMAL, HIGH
}

@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
@interface RetryPolicy {
    String operation();                            // không có default
    int attempts() default 3;                      // primitive
    Priority priority() default Priority.NORMAL;   // enum
    Class<?> handler() default Void.class;         // Class literal
    String[] tags() default {};                    // mảng rỗng
}

@RetryPolicy(operation = "mail")
class EmailJob {
    @RetryPolicy(
        operation = "send",
        attempts = 5,
        priority = Priority.HIGH,
        tags = {"external", "urgent"}
    )
    public void send() {
    }

    public void unannotated() {
    }
}

public class RuntimeAnnotationReadDemo {
    static void show(String subject, AnnotatedElement element) {
        RetryPolicy policy = element.getAnnotation(RetryPolicy.class);
        if (policy == null) {
            System.out.println(subject + ": (no RetryPolicy)");
            return;
        }

        System.out.println(subject
            + " operation=" + policy.operation()
            + " attempts=" + policy.attempts()
            + " priority=" + policy.priority()
            + " handler=" + policy.handler().getSimpleName()
            + " tags=" + Arrays.toString(policy.tags()));
    }

    public static void main(String[] args) throws NoSuchMethodException {
        show("class", EmailJob.class);
        show("send", EmailJob.class.getDeclaredMethod("send"));
        show("other", EmailJob.class.getDeclaredMethod("unannotated"));

        Method attemptsElement =
                RetryPolicy.class.getDeclaredMethod("attempts");
        Method operationElement =
                RetryPolicy.class.getDeclaredMethod("operation");

        System.out.println("declared default attempts="
                + attemptsElement.getDefaultValue());
        System.out.println("declared default operation="
                + operationElement.getDefaultValue());
    }
}
```

Output:

```text
class operation=mail attempts=3 priority=NORMAL handler=Void tags=[]
send operation=send attempts=5 priority=HIGH handler=Void tags=[external, urgent]
other: (no RetryPolicy)
declared default attempts=3
declared default operation=null
```

Analysis:

1. `EmailJob` has `@RetryPolicy(operation = "mail")`, so `attempts()` uses the default `3`, `priority()` is `NORMAL`, and `tags()` is an empty array.
2. The `send()` method has explicit values for `attempts`, `priority`, and `tags`, so they override the defaults.
3. The `unannotated()` method has no corresponding annotation, so `getAnnotation(RetryPolicy.class)` returns `null`. **An absent annotation does not automatically receive all default values.**
4. `RetryPolicy.class.getDeclaredMethod("attempts").getDefaultValue()` returns the default in the **annotation type declaration**, independent of which class or method carries the annotation.
5. `operation()` is a required element with no default. Therefore, `getDefaultValue()` on this element returns `null`; that is not the value of `operation()` on `EmailJob`.

## 9. What happens when a library changes a default value?

According to JLS §9.6.2, **default values are not copied into each annotation usage site**. They are applied when the annotation is read, based on the annotation definition in effect at that time.

Initial example:

```java
@interface Timeout {
    int seconds() default 10;
}

@Timeout
class ServiceA {
}

@Timeout(seconds = 10)
class ServiceB {
}
```

If a new library version changes `default 10` to `default 30`, then when running with the new definition:

| Usage site | Initial declaration | `seconds()` with old definition | `seconds()` with new definition |
| --- | --- | --- | --- |
| `ServiceA` | `@Timeout` | `10` | `30` |
| `ServiceB` | `@Timeout(seconds = 10)` | `10` | `10` |

Important observations:

- When no explicit value was given, the read result can change **even if the annotated class has not been recompiled**.
- Explicitly specified values typically retain their meaning if the element type definition remains compatible.
- Changing the default of a public annotation is a **behavioral contract change** for metadata-reading systems, so impact should be evaluated when upgrading libraries.

Another scenario is adding a **new element without a default** to an annotation type while still using older compiled classes. When reading the new element for which old annotations stored no value, the program can encounter `IncompleteAnnotationException`. Annotation designs shared across multiple versions should consider compatibility and suitable defaults for added elements.

## 10. Common errors when reading annotations at runtime

| Situation | Symptom | How to handle |
| --- | --- | --- |
| `@Retention(RUNTIME)` omitted | `getAnnotation` returns `null` despite annotation appearing in source | Choose appropriate retention when designing the annotation |
| Calling `annotation.value()` when `getAnnotation` returns `null` | `NullPointerException` | Check presence first |
| Using `getDefaultValue()` on a business method | Returns `null` | Reflect on the exact element method of the `@interface` type |
| Thinking `getDefaultValue() == null` means "effective value is null" | Misinterpretation | `null` means no default (or not an annotation element) |
| Thinking an absent `@Config` still gets element defaults | Semantically wrong | Only apply defaults when the annotation is actually present |
| Printing array directly with `println(array)` | Hard to read element contents | Use `Arrays.toString(array)` |
| Assuming `getDeclaredMethods()` preserves declaration order | Implementation-dependent results | Look up by name or sort when stable display is needed |
| Using `getAnnotation` and assuming inherited annotations are direct | Easy to confuse with `@Inherited` | Use `getDeclaredAnnotation` when checking direct declarations |
| Assuming defaults remain constant across library versions | Behavior may change when read | Check API changes upon upgrade |
| Calling elements on incompatible metadata | Annotation-related exceptions may occur at runtime | Manage library versions, verify compatibility, and handle errors at reflection boundaries |

### 10.1. Specific errors when metadata and definition are incompatible

When a class containing annotations was compiled against one library version while runtime loads a different annotation definition, reading can fail. The reflection API defines exceptions such as `IncompleteAnnotationException` (missing required element), `AnnotationTypeMismatchException` (stored value is no longer compatible with the element type), or `TypeNotPresentException` (referenced type does not exist at runtime).

Do not resolve this by catching all `RuntimeException`s and silently falling back to a default configuration. For metadata relating to permissions, limits, or security policies, report errors clearly and verify library/deployment version compatibility.

## 11. Safe design and usage practices

- **Read through the annotation type** when the type and elements needed are known: `Config cfg = element.getAnnotation(Config.class); cfg.timeout();` is clearer than invoking reflected methods by string names.
- **Use `getDefaultValue()` when building generic tools**: annotation schema readers, configuration validators, or metadata viewers that need to know defaults declared in `@interface`.
- **Distinguish "annotation absent" from "annotation with default"** right in the processing API. Decide separately how policy applies in each case.
- **Keep default elements stable** for annotations used across multiple library or framework versions. Test call sites that omitted elements when changing a default.
- **Avoid assuming element names are a runtime business API.** Annotations only store metadata; behavior depends on the tool or code reading the annotation.
- **For multiple annotations of the same type**, if designed as `@Repeatable`, use `getAnnotationsByType(...)` (available since Java 8) to receive repeated values per contract; `getAnnotation(...)` is only suitable for standard single-presence cases.
- **Keep reflection processing scope clear**: check for `null`, member lookup errors, and incompatibility errors; do not use method names and metadata strings from external sources in an uncontrolled manner.

### Practice exercises

1. Create `@CacheRule` with `int ttlSeconds() default 60` and a required `String region()`, with `@Retention(RUNTIME)`. Apply it to two classes, one using the default and one passing `ttlSeconds = 120`. Write a program to print the effective values.
2. Use `CacheRule.class.getDeclaredMethod("ttlSeconds").getDefaultValue()` to read the default value, then read `getDefaultValue()` of `region()`. Explain the `null` result.
3. Attach an annotation to a method with `@Target(METHOD)`, use `getDeclaredMethod(...)` and `getAnnotation(...)` to read values without invoking that method.
4. Add a `String[] tags() default {}` element; display it using `Arrays.toString(...)` and explain the difference between an empty array and an absent annotation.
5. Change the default of `ttlSeconds` from `60` to `90`, and predict the output when the application runs with the new definition for annotation sites that did not specify an explicit value.

## References

- [Java Language Specification, Java SE 25 – §9.6.2 Defaults for Annotation Interface Elements](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6.2) — how default values are applied when reading annotations.
- [Java SE 25 API – `AnnotatedElement`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedElement.html) — `getAnnotation`, `getDeclaredAnnotation`, `isAnnotationPresent`, and related methods.
- [Java SE 25 API – `Method.getDefaultValue()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html#getDefaultValue()) — declared default value of an annotation element.
- [Java SE 25 API – `RetentionPolicy`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/RetentionPolicy.html) — annotation retention scope in source, class files, and runtime.
- [Java SE 25 API – `IncompleteAnnotationException`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/IncompleteAnnotationException.html) — error for missing required annotation element when reading incompatible metadata.
