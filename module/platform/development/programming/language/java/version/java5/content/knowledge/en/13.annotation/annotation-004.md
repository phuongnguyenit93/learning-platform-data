# Valid Return Types for Annotation Elements

## 1. Context and objectives

Annotations were introduced into Java in version 5 and remain an important mechanism for attaching **structured metadata** to classes, methods, fields, and other parts of a program. Annotations are used in compilation, code inspection tools, testing libraries, dependency injection, data mapping, and many modern frameworks.

A custom annotation is declared using `@interface`. The parameterless methods in the declaration body are called **annotation elements** (*annotation elements*). Unlike ordinary Java methods, **the return type of an annotation element is strictly restricted**. You cannot arbitrarily declare `List`, `Map`, a business object, or a two-dimensional array as an element.

This lesson belongs to the **Annotation** chapter of module **JAVA_VERSION_JAVA5**, focusing on valid element types that still apply in modern Java. After this lesson, you will be able to:

- Accurately identify the groups of types accepted by Java in annotation elements.
- Declare elements of primitive types, `String`, `Class`, `enum`, another annotation, and one-dimensional arrays of valid types.
- Write annotation values and `default` values with valid syntax and compile-time constant constraints.
- Distinguish **element type** from **expressions allowed as values**.
- Handle complex configuration needs through appropriate metadata design without trying to stuff dynamic objects into annotations.

## 2. Element syntax and general rules

Example of an annotation for task-processing methods:

~~~java
@interface TaskInfo {
    String name();
    int timeoutSeconds() default 30;
    boolean enabled() default true;
}
~~~

In this declaration:

- `name()` is an element of type `String` with no default, so callers must provide it.
- `timeoutSeconds()` is an element of type `int`, with a default value of `30`.
- `enabled()` is an element of type `boolean`, with a default value of `true`.
- The parentheses `()` **have no parameters**. Annotation elements are declared like zero-argument methods with no body.

Usage:

~~~java
class Worker {
    @TaskInfo(name = "sync-data", timeoutSeconds = 45)
    void synchronize() {
        // Xử lý công việc.
    }

    @TaskInfo(name = "generate-report")
    void generateReport() {
        // Dùng các giá trị mặc định.
    }
}
~~~

In `generateReport()`, the two values `timeoutSeconds = 30` and `enabled = true` come from the annotation declaration.

**Keep in mind:** annotation members have types determined at compile time. They are not free-form properties that can accept arbitrary objects like JSON configuration.

## 3. Complete list of valid type groups

An annotation element is permitted to use **one of the following types**:

| Group | Element example | Illustrative value |
|---|---|---|
| 8 primitive types | `int retries();`, `boolean active();` | `3`, `true` |
| `String` | `String description();` | `"batch-job"` |
| `Class` or a parameterized form of `Class` | `Class<?> type();`, `Class<? extends Runnable> worker();` | `String.class`, `MyRunnable.class` |
| An `enum` type | `Mode mode();` | `Mode.SAFE` |
| Another annotation type | `Audit audit();` | `@Audit(team = "security")` |
| **One-dimensional array** of a valid type above | `String[] tags();`, `Mode[] modes();` | `{"fast", "safe"}`, `{Mode.SAFE}` |

The eight accepted primitive types are:

`byte`, `short`, `int`, `long`, `float`, `double`, `char`, and `boolean`.

There are two easily overlooked restrictions:

1. **`void` is not a valid element type**, even though Java has a `void` return type for ordinary methods.
2. **Only one-dimensional arrays** of valid element types are permitted. `String[][]`, `int[][]`, or `Class<?>[][]` are invalid.

`String` and `Class` here are two special types specified by the language; you cannot generalize that any class in `java.lang` can be used.

## 4. Primitive type group

Every primitive except `void` is allowed as an element type:

~~~java
@interface RuntimeLimits {
    byte priority() default 1;
    short retries() default 3;
    int timeoutMillis() default 1000;
    long maxItems() default 100000L;
    float threshold() default 0.5f;
    double ratio() default 0.75;
    char category() default 'A';
    boolean enabled() default true;
}
~~~

Usage:

~~~java
@RuntimeLimits(
    priority = 2,
    retries = 5,
    timeoutMillis = 2000,
    maxItems = 50000L,
    threshold = 0.8f,
    ratio = 0.95,
    category = 'B',
    enabled = false
)
class ImportTask {
}
~~~

Values must be **compatible with the declared type** according to Java's rules for annotations. You cannot assign an arbitrary value of another type. For example:

~~~java
@interface Retry {
    int count();
}

// Hợp lệ:
@Retry(count = 3)
class FirstJob {
}

// Không hợp lệ:
// @Retry(count = "3") // String không chuyển thành int.
// class SecondJob { }
~~~

One case to note is **compile-time constant expressions**. The following is valid:

~~~java
class ConfigConstants {
    static final int DEFAULT_RETRIES = 2 + 1;
}

@Retry(count = ConfigConstants.DEFAULT_RETRIES)
class JobWithConstants {
}
~~~

`DEFAULT_RETRIES` is a *constant variable* because it has a primitive type, is `final`, and is initialized from a constant expression.

Conversely, a `static final` variable whose value is computed at runtime does not automatically become a constant expression:

~~~java
class DynamicConstants {
    static final int REBUILD_INTERVAL =
        Integer.parseInt("30"); // Tính khi chạy, không phải constant expression.
}

// Không hợp lệ nếu dùng trong annotation:
// @Retry(count = DynamicConstants.REBUILD_INTERVAL)
// class DynamicJob { }
~~~

Even though `REBUILD_INTERVAL` does not change after initialization, the call `Integer.parseInt(...)` is not a constant expression for an annotation value.

## 5. `String`: constant text as metadata

`String` is the natural choice for labels, configuration keys, business codes, or short messages that need to be declared statically.

~~~java
@interface Route {
    String path();
    String description() default "";
}

@Route(path = "/orders", description = "Tra cứu đơn hàng")
class OrdersResource {
}
~~~

A `String` value can be a string literal or a constant string expression:

~~~java
final class RoutePaths {
    private RoutePaths() {
    }

    public static final String PREFIX = "/api";
    public static final String ORDERS = PREFIX + "/orders";
}

@Route(path = RoutePaths.ORDERS)
class OrdersApi {
}
~~~

This is constant string concatenation, so it is valid.

A value returned from a method executed at runtime is invalid:

~~~java
class PathProvider {
    static String buildPath() {
        return "/orders";
    }
}

// Không hợp lệ:
// @Route(path = PathProvider.buildPath())
// class InvalidApi { }
~~~

An annotation describes metadata **at compile time**; it is not the place to invoke logic that builds dynamic data.

## 6. `Class` and `Class<?>`: referencing a Java type

An element can carry information about a Java class or type using `Class`, often written in parameterized form to increase type safety:

~~~java
@interface DataMapping {
    Class<?> valueType();
}

@DataMapping(valueType = String.class)
class StringMapping {
}
~~~

The value `String.class` is a **class literal**, a valid expression when assigning to an element of type `Class<?>`. Java does not require creating a `String` instance.

### Constraints using generics on Class

You can constrain the chosen class to implement an interface or be a subclass of a specific type:

~~~java
interface Processor {
    void process();
}

class DefaultProcessor implements Processor {
    public void process() {
        System.out.println("Processing");
    }
}

@interface UseProcessor {
    Class<? extends Processor> value();
}

@UseProcessor(DefaultProcessor.class)
class ProcessingTask {
}
~~~

`Class<? extends Processor>` is a **valid element type**: it is a parameterized use of `java.lang.Class`. The generic bound helps the compiler reject incompatible choices:

~~~java
// Không hợp lệ: String không triển khai Processor.
// @UseProcessor(String.class)
// class InvalidProcessingTask { }
~~~

Common valid forms:

~~~java
@interface TypeReferences {
    Class<?> anyType();
    Class<? extends Number> numericType();
    Class<?>[] candidateTypes() default {};
}
~~~

Usage:

~~~java
@TypeReferences(
    anyType = String.class,
    numericType = Integer.class,
    candidateTypes = {String.class, Integer.class, Long.class}
)
class TypeReferenceDemo {
}
~~~

**Do not use `new Class(...)`, `Class.forName(...)`, or method calls to produce element values**. For example, `Class.forName("java.lang.String")` only makes sense as a runtime operation, whereas an annotation requires an appropriate class literal.

Some common design questions:

- Can `int.class` be used as a `Class<?>` value? **Yes**.
- Can `String[].class` be used? **Yes**: that is a class literal of an array type.
- Can an element of type `Class<?>[]` be declared? **Yes**: that is a one-dimensional array where **each element** is a `Class`.
- Can `Class<?>[][]` be declared? **No**: an annotation element cannot be a two-dimensional array.

The last point highlights the difference between **a class literal representing an array type** (for example `String[][].class`, which is a single `Class<?>`) and **an annotation element holding a two-dimensional array of Class objects**, which is not allowed.

## 7. `enum`: restricting to a named set of values

If an option has a fixed set of choices, an enum helps avoid typos and provides compile-time type checking.

~~~java
enum ExecutionMode {
    SAFE,
    FAST,
    STRICT
}

@interface JobMode {
    ExecutionMode value() default ExecutionMode.SAFE;
}

@JobMode(ExecutionMode.STRICT)
class StrictJob {
}
~~~

The `value()` element has type `ExecutionMode`. At the annotation usage site, the value must be an **enum constant of the right type**, such as `ExecutionMode.STRICT`.

~~~java
// Không hợp lệ:
// @JobMode("STRICT")                 // String không phải ExecutionMode.
// @JobMode(ExecutionMode.valueOf("STRICT")) // Lời gọi phương thức không hợp lệ.
// class InvalidJob { }
~~~

For annotations, do not rely on dynamic value conversion to assign an enum element. If data comes from a config file or request, convert and validate it **at the runtime processing layer**, not in annotation syntax.

**Design benefit:** when adding a new option to `ExecutionMode`, code using the enum type is checked for syntax and type. However, if a framework reads and processes the enum value, runtime logic still needs updating to understand the meaning of the new option.

## 8. Nested annotation types as element values

Another annotation can be declared as the type of an element. This helps group structured metadata while staying within language restrictions.

~~~java
@interface AuditInfo {
    String owner();
    boolean required() default true;
}

@interface AuditedAction {
    String name();
    AuditInfo audit();
}

@AuditedAction(
    name = "delete-account",
    audit = @AuditInfo(owner = "security", required = true)
)
class DeleteAccountAction {
}
~~~

The `audit` value is an **annotation literal** starting with `@AuditInfo`. It is not an object created with `new AuditInfo(...)`.

Declaring elements typed as another annotation is also very useful for multi-level configuration:

~~~java
@interface Header {
    String name();
    String value();
}

@interface RequestConfig {
    Header[] headers() default {};
}

@RequestConfig(headers = {
    @Header(name = "Accept", value = "application/json"),
    @Header(name = "X-Client", value = "learning-platform")
})
class RequestHandler {
}
~~~

`Header[]` is a **one-dimensional** array of a valid annotation type; each value in the array is a `@Header(...)` annotation.

You cannot declare a two-dimensional array `Header[][]`. If deeper structured data is needed, you can use an auxiliary annotation as an element and an array of auxiliary annotations, like `Header[]` above.

## 9. One-dimensional arrays of valid types

Arrays allow an annotation element to hold multiple values of the same type. Since Java 5, this has been a common way to declare lists of roles, labels, handler classes, or enums.

~~~java
@interface AccessPolicy {
    String[] roles() default {};
    int[] allowedPorts() default {8080, 8443};
    Class<?>[] listeners() default {};
    ExecutionMode[] modes() default {ExecutionMode.SAFE};
}
~~~

Usage:

~~~java
@AccessPolicy(
    roles = {"READER", "EDITOR"},
    allowedPorts = {8080, 9090},
    listeners = {Runnable.class, CharSequence.class},
    modes = {ExecutionMode.SAFE, ExecutionMode.STRICT}
)
class ApplicationPolicy {
}
~~~

**Important rule:** array syntax in annotation values uses a list inside curly braces `{ ... }`, not a `new String[] { ... }` expression.

~~~java
// Đúng:
@AccessPolicy(roles = {"ADMIN", "OPERATOR"})
class ValidArrayPolicy {
}

// Không hợp lệ:
// @AccessPolicy(roles = new String[]{"ADMIN", "OPERATOR"})
// class InvalidArrayPolicy { }
~~~

### Shorthand for single-element arrays

For array-typed elements, Java lets you omit curly braces when the value has only **one element**:

~~~java
@AccessPolicy(roles = "ADMIN")
class AdminOnly {
}
~~~

Equivalent in value to:

~~~java
@AccessPolicy(roles = {"ADMIN"})
class AdminOnlyExplicit {
}
~~~

This is syntactic convenience when *assigning a value to an array element*, not meaning the type of `roles()` has changed to `String`. When read via reflection, `roles()` still has type `String[]`.

### Empty sets and array constraints

~~~java
@interface Labels {
    String[] value() default {};
}

@Labels({})
class NoLabels {
}

@Labels({"stable"})
class OneLabel {
}
~~~

`{}` represents a valid empty array. Conversely:

~~~java
// Không hợp lệ:
// @Labels(null)             // Giá trị annotation không thể là null.
// @Labels({null})           // Phần tử trong mảng cũng không thể là null.
// @Labels({new String("x")}) // new String(...) không phải constant expression.
// class InvalidLabels { }
~~~

Each element inside the array must still obey the annotation value expression rules of its type.

## 10. Invalid types and why

The following types are **not permitted** as the return type of an annotation element:

| Attempted declaration | Valid? | Reason |
|---|---|---|
| `int count();` | Yes | Primitive type |
| `String id();` | Yes | `String` is permitted by the language |
| `Class<?> handler();` | Yes | `Class` with type argument |
| `ExecutionMode mode();` | Yes | Enum type |
| `AuditInfo audit();` | Yes | Annotation type |
| `String[] tags();` | Yes | One-dimensional array of `String` |
| `Integer retries();` | **No** | Wrapper `Integer` is not primitive `int` |
| `Object value();` | **No** | `Object` does not belong to valid type groups |
| `List<String> values();` | **No** | Collection is not a permitted element type |
| `Map<String, String> options();` | **No** | `Map` is not a permitted element type |
| `Optional<String> name();` | **No** | `Optional` does not belong to valid type groups |
| `int[][] matrix();` | **No** | Two-dimensional array |
| `Class<?>[][] types();` | **No** | Two-dimensional array |
| `void action();` | **No** | `void` is not an element type |

Code illustrating **invalid** declarations (commented out so they do not break runnable examples):

~~~java
// Không hợp lệ:
// @interface InvalidMetadata {
//     Integer retries();
//     java.util.List<String> tags();
//     int[][] matrix();
//     Object value();
// }
~~~

Why does Java restrict it this way? Annotation metadata must be representable, verifiable by the compiler, and storable as prescribed values in class files. Arbitrary objects like `List`, `Map`, or a bean with its own lifecycle do not belong to the annotation value model.

### Do not use two-dimensional arrays to describe multi-level data

Suppose you want to store a list of `key-value` pairs. Instead of `String[][]`, you can declare a pair-type annotation:

~~~java
@interface Entry {
    String key();
    String value();
}

@interface Entries {
    Entry[] value();
}

@Entries({
    @Entry(key = "host", value = "localhost"),
    @Entry(key = "port", value = "8080")
})
class ConnectionMetadata {
}
~~~

For configuration that varies by environment (hosts, credentials, dynamic timeouts), store configuration in a dedicated system and keep only lookup keys or static metadata in annotations. Do not embed secrets or environment-dependent values in annotations in source code.

## 11. `default` values must match the type and be known at compile time

The `default` keyword after an annotation element declares a **default value**, not a `default` method of a modern interface.

~~~java
@interface RetryPolicy {
    int maxRetries() default 3;
    String strategy() default "FIXED";
    ExecutionMode mode() default ExecutionMode.SAFE;
    Class<?> processorType() default DefaultProcessor.class;
    String[] labels() default {"normal", "retry"};
}
~~~

Some rules:

1. **You cannot use `null` as a default value.** For arrays, use `{}` if "no value" is represented by an empty set.
2. **The default of a `Class` element must be a compatible class literal**, such as `String.class`.
3. **The default of an enum element must be an enum constant** of the same type, such as `ExecutionMode.SAFE`.
4. **The default of an annotation element is an annotation literal**, such as `@AuditInfo(owner = "security")`.
5. **The default of a primitive or `String` element is an appropriate constant expression**, not the result of a runtime method call.
6. **The default of an array** can be `{}`, `{...}`, or in the single-element case an appropriate single expression.

Example:

~~~java
@interface AuditRule {
    AuditInfo info() default @AuditInfo(owner = "platform");
    String[] roles() default {};
}
~~~

When an annotation usage site omits an element with a default, the value is taken from the element declaration's `default`. Changing a default later can affect the behavior of code reading the annotation, including sites that did not declare an explicit value. Therefore, consider compatibility when changing defaults in shared APIs or frameworks.

## 12. Special case: element named `value()`

Java supports shorthand syntax when an annotation element is named **`value`**:

~~~java
@interface FeatureKey {
    String value();
}

@FeatureKey("checkout")
class CheckoutFeature {
}
~~~

The above notation is equivalent to:

~~~java
@FeatureKey(value = "checkout")
class CheckoutFeatureExplicit {
}
~~~

If there are multiple elements, the other elements may be omitted **when they have default values**:

~~~java
@interface FeatureFlag {
    String value();
    boolean enabled() default true;
}

@FeatureFlag("export")
class ExportFeature {
}

@FeatureFlag(value = "billing", enabled = false)
class BillingFeature {
}
~~~

You cannot omit a required element just because `value()` has been specified:

~~~java
@interface Endpoint {
    String value();
    String method();
}

// Không hợp lệ vì thiếu method():
// @Endpoint("/orders")
// class InvalidEndpoint { }
~~~

Distinguish `value()` from return type `String`: the shorthand rule relates to the **element name `value`**, not limited to `String`. An `int value()` or `ExecutionMode value()` element can also use the corresponding shorthand syntax.

## 13. Complete example: annotation containing all type groups

The following example uses one file `AnnotationElementTypesDemo.java`. It includes `String`, `int`, `boolean`, `enum`, `Class<? extends ...>`, `String[]` array, and a nested annotation. `@Retention(RUNTIME)` allows the program to read data via reflection.

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.Arrays;

enum Severity {
    LOW,
    NORMAL,
    HIGH
}

interface Processor {
    void execute();
}

class DefaultProcessor implements Processor {
    public void execute() {
        System.out.println("Executing");
    }
}

@Retention(RetentionPolicy.RUNTIME)
@Target({})
@interface OwnerInfo {
    String team();
    boolean audited() default false;
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface JobDefinition {
    String name();
    int timeoutSeconds() default 30;
    boolean enabled() default true;
    Severity severity() default Severity.NORMAL;
    Class<? extends Processor> processor() default DefaultProcessor.class;
    String[] roles() default {};
    OwnerInfo owner() default @OwnerInfo(team = "platform");
}

@JobDefinition(
    name = "daily-report",
    timeoutSeconds = 60,
    severity = Severity.HIGH,
    processor = DefaultProcessor.class,
    roles = {"REPORT_READER", "REPORT_WRITER"},
    owner = @OwnerInfo(team = "analytics", audited = true)
)
public class AnnotationElementTypesDemo {
    public static void main(String[] args) {
        JobDefinition info =
            AnnotationElementTypesDemo.class.getAnnotation(JobDefinition.class);

        if (info == null) {
            throw new IllegalStateException("Không tìm thấy JobDefinition");
        }

        System.out.println(info.name());                 // daily-report
        System.out.println(info.timeoutSeconds());       // 60
        System.out.println(info.enabled());              // true
        System.out.println(info.severity());             // HIGH
        System.out.println(info.processor().getName());  // DefaultProcessor
        System.out.println(Arrays.toString(info.roles()));
        // [REPORT_READER, REPORT_WRITER]
        System.out.println(info.owner().team());         // analytics
        System.out.println(info.owner().audited());      // true
    }
}
~~~

Analysis:

| Element | Declared type | Assigned data |
|---|---|---|
| `name` | `String` | `"daily-report"` |
| `timeoutSeconds` | `int` | `60` |
| `enabled` | `boolean` | Uses default `true` |
| `severity` | `Severity` | `Severity.HIGH` |
| `processor` | `Class<? extends Processor>` | `DefaultProcessor.class` |
| `roles` | `String[]` | Two strings |
| `owner` | `OwnerInfo` | `@OwnerInfo(team = "analytics", audited = true)` |

`@Target({})` in `OwnerInfo` indicates that this annotation type is designed to be used as a **value nested inside another annotation**, not intended to be attached directly to class or method declarations. `@Target(ElementType.TYPE)` in `JobDefinition` restricts attachment to types; `@Retention(RetentionPolicy.RUNTIME)` retains metadata to be read at runtime. These `Target` and `Retention` rules are aspects of annotation usage, independent of element type rules.

The example still uses annotation syntax, enums, generics, and reflection from Java 5; modern Java applications can use them similarly.

## 14. When designing annotation APIs in modern applications

Not all "configuration" data should be put into annotations. Choose elements according to the nature of the data:

| Need | Appropriate element type | Reason |
|---|---|---|
| Fixed retry count | `int` | Compile-time type and constant value checking |
| Static feature toggle | `boolean` | Expresses a clear choice |
| Identifier or config key | `String` | Stores stable metadata |
| Selection among defined modes | `enum` type | Avoids misspelled strings |
| Selecting a handler class per interface contract | `Class<? extends Interface>` | Provides type-bound checking |
| Static list of permission names | `String[]` or `Enum[]` | Holds multiple values of the same type |
| Multiple small structured metadata items | Nested annotations and annotation arrays | No need for `Map` or two-dimensional arrays |
| Values needing change while program runs | Runtime config, service, or separate object | Annotations are not suited to represent dynamic state |

Two practical limitations deserve special attention:

**First, encoding configuration into class files reduces runtime flexibility.** If ports, endpoints, or security details vary by environment, putting those values in annotations can hinder manageability. Annotations should describe static metadata; the configuration system resolves dynamic data.

**Second, do not confuse "type-valid" with "business-valid".** `int timeoutSeconds()` accepts syntactically valid integers, yet a negative number may make no sense. If an annotation is consumed by a framework or processor, additional business constraints must be validated at the processing site; element types only guarantee part of the contract.

## 15. Common errors and how to fix them

### Error 1: Using a wrapper instead of a primitive

~~~java
// Sai:
// @interface Retry {
//     Integer attempts();
// }

// Đúng:
@interface Retry {
    int attempts();
}
~~~

`Integer` is not among valid element types, whereas `int` belongs to the permitted primitive group.

### Error 2: Using List to hold multiple values

~~~java
// Sai:
// @interface Tags {
//     java.util.List<String> names();
// }

// Đúng:
@interface Tags {
    String[] names();
}
~~~

If the actual list must be populated from a database or changed at runtime, keep that data at the runtime layer.

### Error 3: Using a runtime expression as a value

~~~java
@interface Timeout {
    int seconds();
}

class RuntimeOptions {
    static int defaultSeconds() {
        return 60;
    }
}

// Sai:
// @Timeout(seconds = RuntimeOptions.defaultSeconds())
// class BackgroundTask { }

// Đúng:
@Timeout(seconds = 60)
class BackgroundTask {
}
~~~

If you need to use a constant name, create a `static final int` initialized with a constant expression instead of calling a method.

### Error 4: Using a string instead of an enum constant

~~~java
// Sai:
// @JobMode("SAFE")
// class SafeJob { }

// Đúng:
@JobMode(ExecutionMode.SAFE)
class SafeJob {
}
~~~

Using an enum type lets the compiler check for valid values.

### Error 5: Confusing an array of values with a two-dimensional array element

~~~java
@interface Classes {
    Class<?>[] value();
}

@Classes({String.class, Integer.class})
class ValidClasses {
}

// Không hợp lệ: kiểu phần tử hai chiều.
// @interface InvalidClasses {
//     Class<?>[][] value();
// }
~~~

A `Class<?>[]` array is valid; `Class<?>[][]` is invalid even though each `Class` object inside can describe an array type.

### Error 6: Using null to mean "unset"

~~~java
// Sai:
// @interface OptionalName {
//     String value() default null;
// }

// Đúng khi chuỗi rỗng là một sentinel đã quy ước:
@interface OptionalName {
    String value() default "";
}
~~~

There is no universal representation of an absent value for all annotations. If `""` is also a meaningful value, pick another convention or design additional elements to express state.

## 16. Self-check exercises

### Exercise 1: Classify types

Mark each element as valid or invalid:

~~~java
// Xét riêng từng khai báo:
boolean active();
String[] names();
Class<? extends Runnable> handler();
Long timeout();
int[][] matrix();
ExecutionMode[] modes();
AuditInfo reviewer();
java.util.Set<String> tags();
~~~

**Answer:** valid ones are `boolean`, `String[]`, `Class<? extends Runnable>`, `ExecutionMode[]`, and `AuditInfo`. Invalid ones are `Long` (wrapper), `int[][]` (two-dimensional array), and `Set<String>` (collection outside permitted groups).

### Exercise 2: Identify valid annotation expressions

Given:

~~~java
@interface Batch {
    int size();
    String label();
}

class BatchDefaults {
    static final int FIXED_SIZE = 10 + 5;
    static final int DYNAMIC_SIZE = Integer.parseInt("15");
}
~~~

Which usages are valid?

~~~java
@Batch(size = 15, label = "main")
class BatchA {
}

@Batch(size = BatchDefaults.FIXED_SIZE, label = "fixed")
class BatchB {
}

// @Batch(size = BatchDefaults.DYNAMIC_SIZE, label = "dynamic")
// class BatchC { }
~~~

**Answer:** `BatchA` and `BatchB` are valid. `BatchC` is invalid because `DYNAMIC_SIZE` is computed via a runtime method call and is not a constant variable.

### Exercise 3: Write an annotation with arrays and default values

Requirement: create `@AccessRule` containing:

- `String resource()` required.
- `ExecutionMode mode()` defaulting to `ExecutionMode.SAFE`.
- `String[] roles()` defaulting to empty.
- `Class<?>[] handlers()` defaulting to empty.

**Suggested solution:**

~~~java
@interface AccessRule {
    String resource();
    ExecutionMode mode() default ExecutionMode.SAFE;
    String[] roles() default {};
    Class<?>[] handlers() default {};
}

@AccessRule(
    resource = "orders",
    roles = {"READER", "AUDITOR"},
    handlers = {DefaultProcessor.class}
)
class OrderAccess {
}
~~~

### Exercise 4: Design multi-pair key-value metadata

An annotation needs to declare two `name-value` pairs. Why can `String[][]` not be used? Create `Pair` and `PairList` accordingly.

**Suggested solution:**

~~~java
@interface Pair {
    String name();
    String value();
}

@interface PairList {
    Pair[] value();
}

@PairList({
    @Pair(name = "environment", value = "staging"),
    @Pair(name = "owner", value = "platform")
})
class DeploymentInfo {
}
~~~

`Pair[]` is a one-dimensional array of the `Pair` annotation, matching the element type rules.

### Exercise 5: Distinguish element type and value

Consider:

~~~java
@interface EnabledFeatures {
    String[] value();
}

@EnabledFeatures("search")
class SearchFeature {
}
~~~

Does `value()` change its type to `String` because there is only one value?

**Answer:** No. `value()` still returns `String[]`. The `"search"` syntax at the assignment site is understood by Java as a single-element array. Equivalent to `@EnabledFeatures({"search"})`.

## 17. Key takeaways to apply

Annotation element types are restricted to **primitives (except `void`), `String`, `Class` and parameterized forms of `Class`, enums, annotations, and one-dimensional arrays thereof**. Types common in application code such as `Integer`, `List`, `Map`, `Optional`, business objects, and multidimensional arrays are not permitted. When applying an annotation, values must be declared with valid static syntax: constant expressions for primitives/`String`, class literals for `Class`, enum constants for enums, annotation literals for annotations, and valid element lists for arrays.

In modern Java, use annotations to describe stable, well-typed, easily verifiable metadata; keep runtime-varying configuration in the appropriate processing layer. If data needs many small structured fields, combine **nested annotations and one-dimensional arrays** instead of trying to put collections or runtime objects into elements.
