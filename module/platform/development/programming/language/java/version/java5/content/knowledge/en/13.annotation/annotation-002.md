# Syntax for Applying and Declaring Annotation Types

## 1. Lesson objectives

An **annotation** is structured metadata, written with syntax starting with the `@` sign, attached to declarations or data type locations supported by Java. Annotations appeared in Java 5 and remain important in modern Java: compile-time checks, API contract descriptions, framework configuration, code generation in annotation processors, and metadata for reflection.

In module `JAVA_VERSION_JAVA5`, this lesson focuses on the fundamentals of **usage syntax** and **how to declare an annotation type**. The concepts apply to `@Override`, `@Deprecated`, `@SuppressWarnings`, custom annotations, and library-provided annotations.

After this lesson, you should be able to:

1. Read and write the three forms of annotations correctly: **marker**, **single-element**, and **normal**.
2. Declare an annotation type using `@interface`, defining elements and default values.
3. Know which data types can be used as annotation elements and which values are permitted.
4. Use `@Target` and `@Retention` to specify attachment locations and persistence after compilation.
5. Understand that an annotation **does not execute business logic on its own**; the compiler, annotation processor, framework, or reflection code interprets the metadata.
6. Recognize syntax/argument errors and common misconceptions when using annotations in modern applications.

## 2. What is an annotation and how does it differ from a method call?

Consider the familiar example:

```java
class Parent {
    void process() {
    }
}

class Child extends Parent {
    @Override
    void process() {
        System.out.println("Processing");
    }
}
```

`@Override` is an annotation attached to a **method declaration**. It instructs the compiler to check that the method actually overrides or implements a corresponding method. This annotation is not a call to `Override()` and does not cause Java to call `process()` automatically.

Common annotations that remain useful today:

| Annotation | Where used | Typical effect |
| --- | --- | --- |
| `@Override` | Method | Verifies overriding/implementing at compile time |
| `@Deprecated` | Supported declarations | Marks an API as no longer recommended; compiler and tools may warn |
| `@SuppressWarnings("unchecked")` | Supported declarations | Instructs the compiler to ignore a specific warning category in the applied scope |
| `@FunctionalInterface` | Interface | Checks that an interface satisfies functional interface conditions |
| Custom annotation | Depends on `@Target` | Stores metadata for code or tools capable of processing it |

`@FunctionalInterface` was added after Java 5, but it is an appropriate modern example in this context; the annotation declaration principles remain the same.

**Distinguish three roles:**

- **The Java language** provides syntax, type rules, usage locations, and retention.
- **The compiler or annotation processor** can check or process metadata during compilation.
- **Runtime code or frameworks** only read/apply metadata if written to do so; to read via reflection, the annotation needs an appropriate retention.

A custom annotation like `@RequiresRole("ADMIN")`, without an accompanying interpretation and enforcement mechanism, **does not automatically protect the method**.

## 3. Three annotation usage forms

To see all three forms, suppose the following annotations have been declared:

```java
@interface Audited {
}

@interface Label {
    String value();
}

@interface Route {
    String value();
    String method() default "GET";
    String[] roles() default {};
}
```

### 3.1. Marker annotation: no elements passed

```java
@Audited
class AuditRecord {
}
```

`@Audited` has no parentheses or arguments. It merely indicates the presence of a marker that code or tools can inspect.

The syntax `@Audited()` is also valid; `@Audited` is shorter and more common when there are no elements.

### 3.2. Single-element annotation: using the special name `value`

When an annotation has an element named `value`, you can use shorthand syntax:

```java
@Label("Khách hàng")
class Customer {
}
```

Equivalent to:

```java
@Label(value = "Khách hàng")
class Customer {
}
```

Point to remember: the shorthand syntax applies to an element **with the exact name `value`**. Changing it to `String text();` makes `@Label("Khách hàng")` invalid; you must write `@Label(text = "Khách hàng")` with the matching definition.

Note that an annotation can have **multiple elements** and still use single-element syntax if all other elements have default values. For example, `@Route("/orders")` is valid because both `method` and `roles` have `default`.

### 3.3. Normal annotation: specifying element names explicitly

```java
@Route(value = "/orders", method = "POST", roles = {"ADMIN", "OPERATOR"})
class OrderController {
}
```

The `name = value` pairs have names matching the **elements in the annotation type**. The order of pairs does not change the meaning.

```java
@Route(method = "POST", roles = {"ADMIN", "OPERATOR"}, value = "/orders")
class AnotherController {
}
```

An annotation does not allow assigning the **same element twice**:

```java
// @Route(value = "/a", value = "/b") // Lỗi biên dịch: value bị lặp.
```

For array elements, curly braces can be used:

```java
@Route(value = "/reports", roles = {"ANALYST"})
class ReportController {
}
```

Java also allows single-element syntax when the expected value is an array:

```java
@Route(value = "/reports", roles = "ANALYST")
class AnotherReportController {
}
```

Both `roles = {"ANALYST"}` and `roles = "ANALYST"` produce an annotation value corresponding to a one-element `String[]`; be consistent with your project's code conventions.

**Invalid ways of writing:**

```java
// @Route("/orders", method = "POST") 
// Không được trộn shorthand value với cặp name=value trong cùng annotation.
// Viết: @Route(value = "/orders", method = "POST")

// @Route(method = "POST")
// Lỗi: thiếu value bắt buộc (không có default).
```

## 4. Declaring an annotation type with `@interface`

In Java, an annotation type is declared using the compound keyword `@interface`:

```java
@interface Owner {
    String value();
    int priority() default 1;
    String[] tags() default {};
}
```

This is a **type declaration**, not an annotation invocation. Inside:

- `String value();` is a required element, whose syntax resembles a parameterless method.
- `int priority() default 1;` is an element with a default value of `1`.
- `String[] tags() default {};` is an array element defaulting to empty.
- Each element is declared with a return type, name, and `()`; there is no method body.

Using the newly declared annotation:

```java
@Owner("team-platform")
class PlatformJob {
}

@Owner(value = "team-security", priority = 3, tags = {"review", "critical"})
class SecurityJob {
}
```

In `PlatformJob`, `priority()` receives the default value `1` and `tags()` receives an empty array. In `SecurityJob`, the explicitly written values override the defaults.

**`default` values are defined inside the annotation type**, not at the annotation usage site. Annotations have no mechanism to "change default" per object or at runtime.

### 4.1. Restrictions on annotation elements

An annotation element has syntax similar to a **parameterless abstract method**, but it is not an ordinary method with a code body. You cannot write:

```java
@interface InvalidExamples {
    // String name(String prefix);           // Sai: có tham số.
    // String name() { return "x"; }          // Sai: có thân hàm.
    // String other() throws Exception;      // Sai: throws.
    // java.util.List<String> tags();        // Sai: loại trả về không hợp lệ.
    // String fallback() default null;       // Sai: null không hợp lệ làm giá trị default.
}
```

There are no constructors, setters, or computation logic in `@interface`. If you want constraints, consistency checks, or computation from metadata, write **separate processing code** or an annotation processor.

### 4.2. File organization and access scope

File-level type declaration rules are similar to regular classes/interfaces. If you create a top-level `public @interface ServiceTag`, save it in `ServiceTag.java`:

```java
// File: ServiceTag.java
public @interface ServiceTag {
    String value();
}
```

Non-`public` annotation types can be declared in the same Java file as a `public` class for small examples. In real projects, reusable annotations should be placed in a clear package with documentation of each element's contract.

## 5. Valid data types in annotation elements

Java only permits a restricted set of types:

| Group | Valid element examples |
| --- | --- |
| Primitive types | `int level();`, `boolean enabled();`, `double ratio();` |
| `String` | `String path();` |
| `Class` or parameterized `Class` | `Class<?> handler();` |
| Enum | `Severity severity();` |
| Another annotation type | `Constraint rule();` |
| One-dimensional array of the above | `String[] tags();`, `Class<?>[] handlers();` |

Example:

```java
enum Severity {
    LOW, MEDIUM, HIGH
}

@interface Constraint {
    String message();
}

@interface ReviewPolicy {
    Severity severity() default Severity.LOW;
    Class<?> handler() default Object.class;
    Class<?>[] fallbackHandlers() default {};
    Constraint constraint() default @Constraint(message = "valid");
    int[] thresholds() default {10, 20};
}
```

Usage:

```java
@ReviewPolicy(
    severity = Severity.HIGH,
    handler = String.class,
    fallbackHandlers = {Integer.class, Long.class},
    constraint = @Constraint(message = "must pass"),
    thresholds = {5, 10, 25}
)
class ValidatedAction {
}
```

**Invalid** types for elements include `Object`, `List<String>`, `Map<String, Integer>`, custom generic types, multidimensional arrays like `String[][]`, and `void`.

### 5.1. Values must be valid compile-time expressions

Annotation element values are constrained at compile time. In common cases:

- For `String` or primitives, use a compatible **constant expression** (or a constant expression convertible under the appropriate rules).
- For enums, use an **enum constant** such as `Severity.HIGH`.
- For `Class<?>`, use a **class literal** such as `String.class` or `Integer.class`.
- For nested annotation elements, use syntax like `@Constraint(message = "ok")`.
- For arrays, supply a list of element values meeting the corresponding rules.

```java
final class Paths {
    static final String ROOT = "/api"; // Biểu thức hằng khi biên dịch.
}

// Hợp lệ: ROOT là constant variable có giá trị xác định khi biên dịch.
@Route(Paths.ROOT)
class ApiRoot {
}
```

You cannot pass values computed at runtime:

```java
// @Route(System.getenv("API_PATH"))       // Sai: lời gọi phương thức.
// @Route(new String("/api"))             // Sai: không phải biểu thức hằng.
// @ReviewPolicy(handler = new Object())  // Sai: không phải class literal.
```

You cannot use `null` as an element value or `default` value. This differs from an ordinary Java object field, which can accept `null`.

## 6. `@Target`: Where is the annotation placed?

`@Target` is a **meta-annotation** (an annotation attached to an annotation type) in package `java.lang.annotation`. It restricts the valid locations where the annotation can be used.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target(ElementType.METHOD)
@interface Timed {
}
```

Then:

```java
class DataService {
    @Timed
    void load() {
    }
}

// @Timed
// class AnotherService {} // Lỗi biên dịch: Timed không áp dụng cho TYPE.
```

An annotation can support multiple locations:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target({ElementType.TYPE, ElementType.METHOD})
@interface Auditable {
}
```

Some `ElementType` values currently in use:

| `ElementType` | Where it can be attached |
| --- | --- |
| `TYPE` | Type declarations such as class, interface, enum, and annotation type |
| `METHOD` | Method declaration |
| `FIELD` | Field |
| `PARAMETER` | Formal parameter |
| `CONSTRUCTOR` | Constructor |
| `LOCAL_VARIABLE` | Local variable |
| `ANNOTATION_TYPE` | Declaration of an annotation type |
| `PACKAGE` | Package declaration |
| `TYPE_PARAMETER` | Type parameter (generics), available since Java 8 |
| `TYPE_USE` | Type use location, available since Java 8 |
| `MODULE` | Module declaration, available since Java 9 |
| `RECORD_COMPONENT` | Record component, available since Java 16 |

For example, `TYPE_USE` differs from `TYPE`: it targets **where a type is used**, such as a generic element type or the type of an expression.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target(ElementType.TYPE_USE)
@interface Checkable {
}

class CheckableExample {
    java.util.List<@Checkable String> labels;
}
```

`@Checkable` above is only metadata we defined; **Java does not automatically perform null-checks, validation, or safety checks just because this annotation appears**. Tools/processors/frameworks decide how to handle it.

## 7. `@Retention`: How long does metadata persist?

`@Retention` specifies the lifetime of an annotation. There are three levels:

| `RetentionPolicy` | In source code | In `.class` file | Readable via runtime reflection? |
| --- | --- | --- | --- |
| `SOURCE` | Yes | Not retained | No |
| `CLASS` | Yes | Yes | Not provided to runtime reflection by contract |
| `RUNTIME` | Yes | Yes | Yes, at locations supporting corresponding reflection |

Example annotation for reflection:

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;

@Retention(RetentionPolicy.RUNTIME)
@interface FeatureFlag {
    String value();
}
```

If **`@Retention` is not declared**, the default level is **`RetentionPolicy.CLASS`**, not `RUNTIME`.

- Use `SOURCE` for annotations where the compiler or compile-time processing tools suffice.
- Use `CLASS` when metadata is needed in the class file without requiring standard runtime reflection.
- Use `RUNTIME` when application code or frameworks need to read the annotation at runtime via reflection.

`@Retention(RUNTIME)` does not cause a method to be "automatically called"; it only ensures the necessary metadata can be reflected through the corresponding APIs.

Some Java-provided annotations like `@Override` have their own retention suitable for compiler use. There is no need to change every annotation to `RUNTIME`.

## 8. Complete example: Declaring, applying, and reading an annotation via reflection

The following example contains **one `public` class** and a package-private annotation in the same file. The whole snippet can be placed in `AnnotationSyntaxDemo.java`.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
@interface AuditTag {
    String value();
    int level() default 1;
    String[] labels() default {};
}

@AuditTag(value = "billing", level = 2, labels = {"critical", "payment"})
public class AnnotationSyntaxDemo {
    @AuditTag("operation")
    public void process() {
        System.out.println("Processing...");
    }

    public static void main(String[] args) throws NoSuchMethodException {
        AuditTag typeTag =
                AnnotationSyntaxDemo.class.getAnnotation(AuditTag.class);

        System.out.println(typeTag.value());          // billing
        System.out.println(typeTag.level());          // 2
        System.out.println(typeTag.labels().length);  // 2

        AuditTag methodTag = AnnotationSyntaxDemo.class
                .getDeclaredMethod("process")
                .getAnnotation(AuditTag.class);

        System.out.println(methodTag.value());  // operation
        System.out.println(methodTag.level());  // 1 (default)

        System.out.println(AnnotationSyntaxDemo.class
                .isAnnotationPresent(AuditTag.class)); // true
    }
}
```

Compile and run in the directory containing the file:

```text
javac AnnotationSyntaxDemo.java
java AnnotationSyntaxDemo
```

Expected output (since `process()` is not called):

```text
billing
2
2
operation
1
true
```

Explanation:

1. `@AuditTag(...)` on the class records metadata for the class.
2. `@AuditTag("operation")` on the method only specifies `value`, while `level` and `labels` receive defaults.
3. `getAnnotation(AuditTag.class)` reads the runtime annotation when retained by `RUNTIME`.
4. `getDeclaredMethod("process")` looks up the method declared on the class; this snippet does not call `process()`.
5. `isAnnotationPresent(...)` checks annotation presence per the `AnnotatedElement` contract.

This is an example of **reading metadata**, not yet enforcing an automatic audit policy. If logging, permission checks, or event handling are needed, a corresponding component that consumes the annotation must be designed.

## 9. Other useful meta-annotations in modern Java

Besides `@Target` and `@Retention`, several meta-annotations are widely used to determine how annotations appear in documentation, are inherited, or are repeated.

### 9.1. `@Documented`

`@Documented` tells documentation generation tools like Javadoc that the annotation should be shown in the documentation of the annotated element.

```java
import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Documented
@Target(ElementType.TYPE)
@interface PublicApi {
}
```

`@Documented` does not give an annotation runtime retention, does not replace `@Retention`, and does not automatically add business explanations to Javadoc. Document the meaning of the annotation with normal Javadoc.

### 9.2. `@Inherited`

`@Inherited` affects annotation lookup on a **subclass** when the annotation is declared on a superclass according to reflection rules. It does **not** cause annotations to be automatically inherited on methods, fields, or through interfaces.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Classified {
    String value();
}

@Classified("internal")
class BaseService {
}

class ChildService extends BaseService {
}
```

```java
System.out.println(ChildService.class
        .getAnnotation(Classified.class).value()); // internal
```

The last snippet is placed inside an appropriate method when used. Lookup via `getAnnotation` can see annotations inherited under `@Inherited` rules; `getDeclaredAnnotation` on `ChildService.class` only considers directly declared annotations and will return `null`.

### 9.3. `@Repeatable` (since Java 8)

When an element can have **multiple metadata values of the same kind**, declare a repeatable annotation with a container:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@Repeatable(Policies.class)
@interface Policy {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Policies {
    Policy[] value();
}

@Policy("read")
@Policy("export")
class ReportService {
}
```

When reading multiple repeated annotations, prefer `getAnnotationsByType(Policy.class)`:

```java
Policy[] policies = ReportService.class
        .getAnnotationsByType(Policy.class);

System.out.println(policies.length); // 2
System.out.println(policies[0].value()); // read
```

`@Repeatable` allows using the same annotation multiple times on a valid element; it does not mean a single annotation can specify the same **member element** twice in one usage.

## 10. Designing meaningful annotations: an API contract example

Suppose a service wants to mark methods requiring a permission check. You can declare:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface RequiresPermission {
    String value();
}
```

Usage:

```java
class InvoiceService {
    @RequiresPermission("invoice:approve")
    public void approve(long invoiceId) {
        // Logic phê duyệt hóa đơn.
    }
}
```

**The contract of the annotation** is: `value` holds the permission code that the permission-checking component needs to read. Simply attaching `@RequiresPermission` will **not prevent** an unauthorized caller from invoking `approve()`. The application must ensure a permission-checking mechanism exists on every relevant execution path, such as an interceptor, proxy, filter, or properly implemented direct check call.

Good practices for writing readable annotations generally include:

- **Meaningful names:** `@RequiresPermission` expresses intent better than a generic `@Config`.
- **`@Target` restricted to the right locations:** only `METHOD` if used solely on methods.
- **`@Retention` matched to the processing method:** `RUNTIME` if the executing component reads via reflection; otherwise if processed only at compile time.
- **Elements with specific types:** `String permission()` or `String value()`, avoiding many confusing attributes.
- **Careful default values:** do not assign defaults that hide required configuration.
- **Documenting responsibilities:** who reads the annotation, when, and how missing/invalid metadata is handled.

If metadata contains multiple modes with a closed set of values, an enum is clearer than free-form strings:

```java
enum LogLevel {
    BASIC, DETAILED
}

@interface Traceable {
    LogLevel level() default LogLevel.BASIC;
}
```

There is no need for a large runtime data class when a few annotation elements suffice. Conversely, if configuration changes per request, user, time, or environment, compile-time fixed annotation values **cannot replace** runtime configuration.

## 11. Compilation errors and common misconceptions

| Wrong understanding or syntax | Correct rule |
| --- | --- |
| `@interface` is like an ordinary interface and can contain any method | Annotation elements have no parameters, no body, no `throws`; return types are restricted |
| `@Owner("team")` is always valid for any single-field annotation | Shorthand applies only to an element named `value` |
| An annotation has a required element but no value is provided | Must pass a value or declare `default` |
| `@Route(value="/a", value="/b")` | An element cannot be specified more than once in the same usage |
| `List<String>` or `Map` can be used as elements | Only primitives, `String`, `Class`, enums, annotations, and 1D arrays thereof |
| `default null` is valid | Annotation values and defaults do not accept `null` |
| `@Route(getPathFromEnv())` is valid | `String` values must satisfy compile-time constant expression rules |
| Omitting `@Retention` still lets reflection read it | Default retention is `CLASS`, not `RUNTIME` |
| Has `@Target(METHOD)` but applied to a class | Compiler rejects it due to invalid target |
| `@Inherited` makes annotations pass through interfaces or overridden methods | Only provides class-level inheritance behavior as specified |
| `@RequiresPermission` automatically enforces authorization | Annotations are only metadata; an execution component is needed to check permissions |
| `@Repeatable` is a default feature of every annotation | Must declare `@Repeatable` with an appropriate container |

### Be careful when changing published annotation attributes

If an annotation is used across multiple modules, its elements are part of the public contract. Adding a **required element without a default** can cause existing usages to stop compiling. Renaming an element or changing its type can affect source code, class files, and metadata-reading tools.

Preferred example:

```java
@interface EventInfo {
    String name();                    // Phần tử bắt buộc hiện có.
    boolean enabled() default true;  // Phần tử mới, có mặc định.
}
```

Using `default` can help maintain syntactic compatibility for existing usages. However, when designing API versions, you still need to consider the impact on processors/frameworks reading the annotation, as well as binary compatibility or already-compiled data.

## 12. Self-check questions and answers

Given the definitions:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
@interface Endpoint {
    String value();
    String[] roles() default {};
    int timeoutSeconds() default 30;
}
```

**Question 1.** Which forms are valid?

```java
@Endpoint("/users")
class UsersEndpoint {
}

@Endpoint(value = "/reports", roles = {"ADMIN"}, timeoutSeconds = 10)
class ReportsEndpoint {
}

// @Endpoint(roles = "ADMIN")
// class InvalidEndpoint {}
```

**Question 2.** Why is `@Endpoint("/users")` valid even though the annotation has three elements?

**Question 3.** Is `@Endpoint(value = getPath())` valid if `getPath()` returns `String`?

**Question 4.** Can `@Endpoint` be placed on a field with the current `@Target` definition?

**Question 5.** If `@Retention(RUNTIME)` is removed, what does `UsersEndpoint.class.getAnnotation(Endpoint.class)` return?

**Question 6.** If `roles` is not passed, what is its value when read?

**Question 7.** Which declarations are valid: `String[] tags();`, `String[][] tags();`, `java.util.List<String> tags();`?

**Reference answers:**

1. The first two classes are valid; the third example misses the required `value` element and will fail compilation.
2. Because `value` is passed in shorthand form, while `roles` and `timeoutSeconds` both have defaults.
3. No, a runtime method call is not a valid constant expression for a `String` element.
4. No; `@Target` only allows `TYPE` and `METHOD`.
5. With the default `CLASS` retention, the annotation is not exposed to runtime reflection, so this call returns `null`.
6. Receives an empty `String[]` array of length `0`.
7. Only `String[] tags();` is valid; multidimensional arrays and `List<String>` are not permitted annotation element types.

## 13. References

- [Java Language Specification, `9.6 — Annotation Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6): syntax and rules for declaring annotation types, element types, defaults, and meta-annotations.
- [Java Language Specification, `9.7 — Annotations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.7): marker, single-element, normal forms and usage rules.
- [Java SE 25 API — `java.lang.annotation`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/package-summary.html): `Target`, `Retention`, `Documented`, `Inherited`, and `Repeatable`.
- [Java SE 25 API — `AnnotatedElement`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedElement.html): APIs for reading annotations at runtime, including `getAnnotation`, `getAnnotationsByType`, and `isAnnotationPresent`.

**Remember:** `@interface` declares a **metadata type** whose elements and defaults are checked at compile time. Use `@Annotation`, `@Annotation("value")`, or `@Annotation(name = value)` depending on the definition; set `@Target` and `@Retention` according to where it is used and how it is processed. Annotations take effect only when the compiler, tools, or runtime code actually read and interpret them.
