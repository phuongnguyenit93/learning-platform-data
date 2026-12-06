# Default Values and Compile-Time Constant Rules

## 1. Context and objectives

Annotations (source code metadata tags) were introduced in Java 5 and remain the foundation of many modern Java tools: compile-time checks, annotation processing, framework configuration, and reading metadata via reflection. An annotation can declare **elements** (*elements*) via parameterless methods in `@interface`. When using an annotation, the code author supplies values for required elements and may omit elements that already have default values.

The point to understand deeply is that annotation values are subject to **specific compile-time rules**. You cannot arbitrarily pass a variable, method call, or object computed at runtime. At the same time, the `default` keyword in an annotation declaration does not carry the same meaning as a `default` method of a regular interface.

After this lesson, you will:

- Declare and use default values with proper `default` syntax.
- Identify required elements versus elements that can be omitted when applying an annotation.
- Distinguish a **constant expression** from a `final` variable that is assigned only once but whose value is computed at runtime.
- Know the value rules for primitives, `String`, `Class`, enums, nested annotations, and arrays.
- Explain the impact of changing a default value on already-compiled code and metadata read via reflection.
- Apply annotation design practices that are readable and stable to maintain.

## 2. Syntax for declaring elements and default values

Example of an annotation used to describe a task execution policy:

```java
@interface TaskPolicy {
    String name();                   // Bắt buộc: không có default
    int maxAttempts() default 3;     // Có thể bỏ qua
    boolean enabled() default true;  // Có thể bỏ qua
}

@TaskPolicy(name = "send-email")
class EmailJob {
}

@TaskPolicy(name = "sync-data", maxAttempts = 5, enabled = false)
class SyncJob {
}
```

The `name()` element must be provided at the usage site because it has no default value. For `EmailJob`, the effective values are `maxAttempts() = 3` and `enabled() = true`. `SyncJob` overrides the defaults to `5` and `false`.

For the element:

```java
int maxAttempts() default 3;
```

- `int` is the data type of the annotation element.
- `maxAttempts` is the element name, represented by a **parameterless** method declaration.
- `default 3` is the value used when no explicit value is given at the usage site.
- `;` ends the declaration; there is no method body.

An annotation element with a default value is **not** a `default method` (a method with an implementation) of an ordinary interface. In annotations, `default` attaches **value metadata**, not executable code.

Invalid example:

```java
@TaskPolicy
class MissingName {
}
// LỖI BIÊN DỊCH: thiếu giá trị cho phần tử name() không có default.
```

To use the bare `@TaskPolicy` form without parentheses and without assigning elements, all elements of that annotation must have default values.

## 3. Which data types are allowed for elements?

Per JLS §9.6.1, the return type of an annotation element belongs to one of the supported groups:

| Type group | Valid declaration example |
| --- | --- |
| Primitives (8 types) | `int retries() default 3;`, `boolean enabled() default true;` |
| `String` | `String category() default "general";` |
| `Class` or an appropriately parameterized `Class` type | `Class<?> handler() default Void.class;` |
| An `enum` type | `Mode mode() default Mode.SAFE;` |
| Another annotation type | `Info info() default @Info(value = "basic");` |
| **One-dimensional** array of the valid types above | `String[] tags() default {};`, `Mode[] modes() default {Mode.SAFE};` |

Example combining valid groups:

```java
enum Mode {
    FAST, SAFE
}

@interface Info {
    String value();
}

@interface JobOptions {
    int retries() default 3;
    String label() default "job";
    Class<?> payloadType() default String.class;
    Mode mode() default Mode.SAFE;
    Info info() default @Info("standard");
    String[] tags() default {};
}
```

You cannot declare annotation elements of type `Integer`, `Object`, `List<String>`, `Map<String, String>`, or multidimensional arrays such as `String[][]`. These types can be used elsewhere in Java, but **they are not in the set of annotation element types permitted by the JLS**.

```java
// Các khai báo sau đều KHÔNG HỢP LỆ nếu đặt trong @interface:
// Integer retries() default 3;
// Object payload();
// java.util.List<String> tags();
// String[][] matrix();
```

If you need to express a list, use a one-dimensional array with valid elements. If you need to describe a complex structure, you can use nested annotations or simple identifiers and process them in application code. Do not try to store a runtime object directly in annotation metadata.

## 4. Primitive and `String` values must be constant expressions

When an element has a primitive or `String` type, the value assigned at the annotation usage site or after `default` must be a **constant expression** per JLS §15.29, of a compatible type.

Valid examples:

```java
@interface Retry {
    int maxAttempts() default 2 + 1;
    long timeoutMillis() default 2L * 1000L;
    String prefix() default "job-" + "ready";
    boolean tracing() default false;
}

@Retry(maxAttempts = 4 * 2, prefix = "batch-" + "sync")
class BatchJob {
}
```

`2 + 1`, `2L * 1000L`, and concatenations of constant strings are evaluated in a compile-time context. The annotation value is determined without calling business methods or accessing an object at runtime.

### 4.1. Constant variable vs. `final` variables in general

A **constant variable** (JLS §4.12.4) is a `final` variable of primitive type or `String` initialized with a constant expression. For class fields, `static final` is often used to declare constants referenceable in annotations, yet **these two modifiers alone are not enough** to turn a runtime expression into a compile-time constant.

```java
final class Defaults {
    static final int RETRIES = 2 + 1;               // constant variable
    static final String LABEL = "order-" + "worker"; // constant variable

    static final int CALCULATED = Integer.parseInt("3");
    static final String FROM_ENV = System.getProperty("app.name");

    private Defaults() {
    }
}

@interface JobConfiguration {
    int retries() default Defaults.RETRIES;     // Hợp lệ
    String label() default Defaults.LABEL;      // Hợp lệ
}

@JobConfiguration(retries = Defaults.RETRIES)
class OrderWorker {
}
```

`Defaults.CALCULATED` and `Defaults.FROM_ENV` are not constant variables because they are initialized by method calls. They cannot be used for `int` or `String` elements of an annotation:

```java
// @interface InvalidConfiguration {
//     int retries() default Defaults.CALCULATED; // LỖI BIÊN DỊCH
//     String name() default Defaults.FROM_ENV;   // LỖI BIÊN DỊCH
// }

// @JobConfiguration(retries = Integer.parseInt("3"))
// class InvalidJob { } // LỖI BIÊN DỊCH
```

Review checklist point: **can the value be completely determined at compile time?** If a `static final` field is initialized via a method call, `new ...`, or runtime configuration data, it does not satisfy the constant expression condition.

### 4.2. Do not confuse compile-time constants with any valid Java expression

Most Java expressions can appear inside a method body, but not all are valid inside an annotation.

| Expression for `int` or `String` element | Valid? | Reason |
| --- | --- | --- |
| `3`, `2 + 1`, `"api" + "-v1"` | Yes | Constant expression |
| `Defaults.RETRIES` | Yes | Reference to an eligible constant variable |
| `Integer.parseInt("3")` | No | Method call |
| `Math.max(2, 3)` | No | Method call even though the result is predictable |
| `System.getenv("RETRY_COUNT")` | No | Runtime value |
| `new String("job")` | No | Object creation expression |
| `Defaults.CALCULATED` | No | `final` but not a constant variable |
| `null` | No | Annotation elements do not accept `null` |

The fact that an element uses `String` does not make transformations like `toUpperCase()` constant values. If you need environment-dependent values, read configuration data at runtime from an appropriate source instead of trying to put that expression into an annotation.

## 5. Values for `enum`, `Class`, and nested annotations

The **constant expression** rule applies to primitives and `String`. Other type groups have their own rules; you should not generalize that *every annotation value must be a numeric or string constant*.

### 5.1. Enum elements: use enum constant names

```java
enum Level {
    LOW, NORMAL, HIGH
}

@interface Priority {
    Level value() default Level.NORMAL;
}

@Priority(Level.HIGH)
class UrgentJob {
}
```

`Level.NORMAL` or `Level.HIGH` is a valid enum constant name. It cannot be replaced with dynamic value computation:

```java
// @Priority(Level.valueOf("HIGH"))
// class InvalidUrgentJob { } // LỖI: method call không phải hằng enum
```

An enum constant **is not a constant expression as defined for primitives and `String`**; it is valid because the JLS has a separate rule for enum-typed elements.

### 5.2. `Class` elements: use class literals

```java
@interface Payload {
    Class<?> value() default String.class;
}

@Payload(Integer.class)
class NumericMessage {
}
```

`String.class` and `Integer.class` are **class literals**, the exact value form permitted for `Class` elements. Calls like the following cannot be used:

```java
// @Payload(Class.forName("java.lang.Integer"))
// class InvalidMessage { } // LỖI BIÊN DỊCH
```

Bounded types can be used to avoid choosing the wrong class:

```java
@interface NumberType {
    Class<? extends Number> value() default Integer.class;
}

@NumberType(Long.class)
class NumericTask {
}

// @NumberType(String.class) // LỖI: String không extends Number
// class InvalidNumericTask { }
```

### 5.3. Nested annotations: the value is also an annotation

```java
@interface Owner {
    String name();
    String team() default "platform";
}

@interface ServiceInfo {
    Owner owner() default @Owner(name = "unknown");
}

@ServiceInfo(owner = @Owner(name = "Mai", team = "backend"))
class InventoryService {
}
```

The `owner` value is another **annotation** with a valid structure. The `name` element of `Owner` is still required, even when `Owner` appears inside `ServiceInfo`'s `default` expression.

## 6. Array elements: declaration, empty values, and single values

Arrays in annotations may only be **one-dimensional**, and elements must belong to one of the permitted types. The standard syntax uses curly braces, not array creation expressions with `new`:

```java
@interface Roles {
    String[] value() default {};
}

@Roles({"reader", "writer"})
class Editor {
}

@Roles("reader")
class Viewer {
}

@Roles
class Guest {
}
```

All the usages above are valid:

- `@Roles({"reader", "writer"})` passes an array with two values.
- `@Roles("reader")` is shorthand syntax allowed by Java: a single element corresponds to a single-element array.
- `@Roles` uses the default value `{}`, i.e. an empty array.

Example of an annotation with multiple elements:

```java
@interface Route {
    String path();
    String[] methods() default {"GET"};
    int[] successCodes() default {200};
}

@Route(path = "/orders")
class OrderEndpoint {
}

@Route(path = "/orders", methods = {"GET", "POST"}, successCodes = {200, 201})
class OrderEndpointCustom {
}
```

`@Route(path = "/orders", methods = "POST")` is also valid; `methods` when read will be a one-element array containing `"POST"`. This is the *singleton syntax* for annotation array elements, not changing the declared type `String[]`.

Invalid examples:

```java
// @Route(path = "/orders", methods = new String[]{"GET"})
// class InvalidArraySyntax { } // LỖI: không dùng 'new' để tạo element value

// @interface InvalidArrayType {
//     String[][] paths(); // LỖI: mảng nhiều chiều
// }

// @interface InvalidNullValue {
//     String[] roles() default null; // LỖI: không được dùng null
// }
```

An empty array `{}` is a valid value; `null` is not an alternative. If business logic needs to distinguish "not configured" from "configured empty", design an extra status-indicating element or clear convention and check it at the metadata-processing layer.

## 7. When a default element is omitted, how is the annotation interpreted?

An annotation **must** explicitly specify a value for every element without `default`; any element with `default` may be omitted. Users can also explicitly write a value identical to the default.

```java
@interface RetryPolicy {
    int attempts() default 3;
    boolean backoff() default true;
}

@RetryPolicy
class JobA {
}

@RetryPolicy(attempts = 3)
class JobB {
}

@RetryPolicy(attempts = 5, backoff = false)
class JobC {
}
```

At the time of using the current definition, `JobA` and `JobB` both have `attempts() == 3`. However, the two declarations **differ in whether an explicit value is written**, and this difference matters when changing defaults in the future.

### 7.1. Element named `value` and shorthand syntax

If an element is named `value`, and all other elements have `default`, `value =` can be omitted:

```java
@interface Operation {
    String value();
    boolean audited() default true;
}

@Operation("create")
class CreateAction {
}

@Operation(value = "delete", audited = false)
class DeleteAction {
}
```

`@Operation("create")` is equivalent to `@Operation(value = "create")`. Because `audited` has a default value, it does not need to appear.

However, `@Operation` standing alone is **invalid**, because `value()` has no `default`. The shorthand rule does not eliminate the obligation to provide required elements.

### 7.2. Does not mean "initialize values when an object is created"

Annotations do not act like object-level constructors. `default 3` is information in the annotation definition, not a constructor call executed each time an instance of the annotated class is created.

For example, `@RetryPolicy(attempts = 5)` on `JobC` does not automatically retry the task five times. It only provides metadata; a framework or application code **must read and actively use** that value to produce the corresponding behavior.

## 8. Default values are applied when the annotation is read

JLS §9.6.2 specifies that default values **are not compiled into each annotation usage site**. Instead, default values are applied when the annotation is read, based on the annotation definition in effect at that time.

Consider:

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

Suppose the definition is later changed to:

```java
@interface Timeout {
    int seconds() default 30;
}
```

When running with the **new annotation definition version**, usages of `@Timeout` that omit `seconds` like `ServiceA` will receive the new default value `30`, even if that class was compiled before the default was modified. Conversely, `ServiceB` explicitly wrote `seconds = 10` so it still carries the value `10`.

This is a **behavioral compatibility** issue: changing `default` in a public annotation library can alter how the system handles older compiled code. When changing default values, evaluate classes that omit that element, test compatibility, and update documentation or behavioral tests accordingly.

## 9. Reading default values via reflection

If you want to read annotations while the program runs, declare `@Retention(RetentionPolicy.RUNTIME)`. Without declaring retention, the default is `CLASS`, so the annotation may exist in the class file yet **not be exposed to reflection at runtime** in the standard way.

The standalone program below can be saved as `AnnotationDefaultDemo.java` and run on modern Java:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.Arrays;

enum ExecutionMode {
    NORMAL, STRICT
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface JobSettings {
    String name();                                  // Bắt buộc
    int attempts() default 2 + 1;                  // Constant expression
    ExecutionMode mode() default ExecutionMode.NORMAL;
    Class<?> handlerType() default Void.class;
    String[] tags() default {};
}

@JobSettings(name = "import")
class ImportJob {
}

@JobSettings(
    name = "export",
    attempts = 5,
    mode = ExecutionMode.STRICT,
    handlerType = String.class,
    tags = {"batch", "io"}
)
class ExportJob {
}

public class AnnotationDefaultDemo {
    static void describe(Class<?> type) {
        JobSettings settings = type.getAnnotation(JobSettings.class);
        System.out.println(type.getSimpleName()
            + " | name=" + settings.name()
            + " | attempts=" + settings.attempts()
            + " | mode=" + settings.mode()
            + " | handler=" + settings.handlerType().getSimpleName()
            + " | tags=" + Arrays.toString(settings.tags()));
    }

    public static void main(String[] args) throws NoSuchMethodException {
        describe(ImportJob.class);
        describe(ExportJob.class);

        Object defaultAttempts =
                JobSettings.class.getMethod("attempts").getDefaultValue();
        System.out.println("Declared default attempts=" + defaultAttempts);
    }
}
```

Expected output:

```text
ImportJob | name=import | attempts=3 | mode=NORMAL | handler=Void | tags=[]
ExportJob | name=export | attempts=5 | mode=STRICT | handler=String | tags=[batch, io]
Declared default attempts=3
```

In the program:

1. `ImportJob` only passes `name`, so all other elements use defaults.
2. `ExportJob` specifies explicit values, so they override the defaults.
3. `Class.getAnnotation(JobSettings.class)` retrieves the annotation with `RUNTIME` retention attached directly to the class.
4. `Method.getDefaultValue()` reads the `default` value declared on the **annotation type's element**, distinct from reading the effective value of a specific usage site.

If retention is changed to `SOURCE` or `CLASS`, the `getAnnotation(JobSettings.class)` call in the example above will not return an annotation object at runtime; therefore, clearly determine whether an annotation is meant for the compiler, build tools, or reflection.

## 10. Common errors and how to handle them

| Situation | Outcome or risk | Correct approach |
| --- | --- | --- |
| Omitting an element without `default` | Compile error | Supply a value at the annotation usage site |
| Using `default Integer.parseInt("3")` for `int` | Compile error | Use a constant expression like `default 3` |
| Using `static final int X = compute()` as an `int` value | Compile error because `X` is not a constant variable | Declare a true constant or move configuration to runtime |
| Using `Integer` or `List<String>` as an element type | Outside valid type set | Choose primitive, `String`, `Class`, enum, annotation, or 1D array |
| Using `null` to represent an empty default | Compile error | For array elements use `{}`; for other types design a meaningful sentinel value if needed |
| Using `Enum.valueOf(...)` in an annotation | Compile error | Use an explicit enum constant name |
| Using `Class.forName(...)` for a `Class<?>` element | Compile error | Use a class literal like `String.class` |
| Expecting an annotation to alter behavior without a tool reading it | No corresponding execution logic | Implement a clear processor/framework or reflection logic |
| Changing `default` and assuming older classes are unaffected | May alter behavior when reading annotations | Assess compatibility of usages that omitted the element |
| Using reflection while forgetting `@Retention(RUNTIME)` | Annotation not visible at runtime | Choose the retention suited to the need |

## 11. Modern annotation design recommendations

- **Choose defaults with stable semantics.** For example, `enabled() default true` is only appropriate when being enabled by default is genuinely safe and consistent for all usage sites.
- **Separate required parameters from optional parameters.** Important identifying data like `name` or `path` should usually be explicitly required; common options should have `default`.
- **Do not put runtime configuration in annotation values.** Expressions fetching environment variables, calling services, or reading files cannot appear directly as element values. Use annotations to declare intent, and read runtime configuration in processing code.
- **Consider the impact of changing defaults.** For annotations exposed by public libraries/frameworks, changing a default is a behavioral contract change even without modifying usage sites.
- **Prefer `enum` or `Class` types when semantically appropriate.** Avoid free-form strings parsed manually if the set of choices is clearly defined.
- **Keep annotations easy to inspect.** Constant expressions and nested annotations should be concise; multi-level, highly dynamic, or heavily relational configurations usually fit runtime configuration objects better.

### Self-check exercises

1. Write an `@Audit` annotation with a required `String event()` element and an optional `boolean enabled() default true` element. Try using `@Audit` without passing `event`, then fix it so it compiles cleanly.
2. Given `static final int LIMIT = Math.max(2, 5)`. Explain why `@Limit(LIMIT)` is invalid if `Limit.value()` has type `int`; replace it with a constant variable.
3. Declare `String[] roles() default {}`. Use the annotation with 0, 1, and 2 roles, distinguishing an empty array from a single element.
4. Create an element `Class<? extends Number> numericType() default Integer.class`. Pick one valid value and one invalid value.
5. Compile a class using `@Timeout` while omitting `seconds`. Then change the default in the annotation definition and explain what changes when using the new definition to read the annotation.

## References

- [Java Language Specification, Java SE 26 – §9.6.1 Annotation Interface Elements](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-9.html#jls-9.6.1) — permitted element types.
- [Java Language Specification, Java SE 26 – §9.6.2 Defaults for Annotation Interface Elements](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-9.html#jls-9.6.2) — syntax, default values, and mechanism applied when reading annotations.
- [Java Language Specification, Java SE 26 – §9.7 Annotations](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-9.html#jls-9.7) — element values, single-element annotations, array elements, and validity rules.
- [Java Language Specification, Java SE 26 – §4.12.4 `final` Variables](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-4.html#jls-4.12.4) and [§15.29 Constant Expressions](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-15.html#jls-15.29) — distinguishing constant variables from runtime values.
- [Java SE 26 API – `java.lang.reflect.Method.getDefaultValue()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Method.html#getDefaultValue()) — reading the default value of an annotation element via reflection.
