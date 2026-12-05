# Marker, Single-Element, and Multi-Element Annotations

## 1. What are annotations used for?

An **annotation** is metadata (*metadata*) attached to declarations or type-use locations in Java code. An annotation can provide information to the compiler, code analysis tools, annotation processors, or frameworks. Annotations **do not execute business logic on their own** merely by appearing before a class or method: a component is needed to read and process that metadata.

Java 5 introduced the mechanism for declaring custom annotations using `@interface`. This mechanism remains widely used in modern Java to express contracts, validation rules, configuration descriptions, and component markers.

A familiar annotation example:

```java
@Override
public String toString() {
    return "Example";
}
```

`@Override` helps the compiler check that a method actually overrides or implements a matching method from a supertype. This is a useful example of a **marker annotation**: no extra values need to be passed.

This lesson belongs to the **Annotation** chapter of module `JAVA_VERSION_JAVA5`. The focus is on three annotation representations that remain practical: **marker**, **single-element**, and **multi-element (*normal annotation*)**; followed by how to design custom annotations so they can be used, read, and maintained clearly.

## 2. Distinguishing the three annotation forms

Consider three scenarios in a request management system:

- Only need to **mark** that a method must be audited.
- Need to attach **one label** identifying the team owning the method.
- Need to attach **multiple attributes** such as request ID, priority, and a list of labels.

The corresponding forms:

| Form | Usage example | Meaning |
| --- | --- | --- |
| Marker | `@Audited` | The presence of the annotation itself is the information |
| Single-element | `@Owner("payments")` | Value is passed to the element named `value` |
| Multi-element (*normal annotation*) | `@TaskInfo(id = "T-42", priority = 1)` | Passes `name = value` pairs |

The three notations reflect **syntax at the usage site**, not necessarily three completely separate Java types. An annotation with default elements can still use marker notation `@Config` if all elements have `default`; an annotation with a `value` element and several elements with default values can still be written `@Config("x")` if only `value` is provided.

## 3. Marker annotation

### 3.1. Declaration and usage

Declare an annotation type using the `@interface` keyword:

```java
@interface Audited {
}
```

The `Audited` type declares no elements. At the usage site, simply write the annotation name:

```java
class PaymentService {
    @Audited
    public void confirmPayment() {
        System.out.println("Xác nhận thanh toán");
    }
}
```

**Meaning:** the presence of `@Audited` can be understood by a tool or framework as "this method needs to be tracked". Without logic reading `@Audited`, adding the annotation **does not automatically generate logs or record audits**.

In real programs, processing rules can be implemented via annotation processors, code inspection steps, or a specific runtime mechanism. You should not rely on the presence of an annotation to assume security, access control, or transaction features have been implemented.

### 3.2. Marker syntax and empty parentheses

Two notations may be encountered:

```java
@Audited
void actionA() {}

@Audited()
void actionB() {}
```

Both are valid when the annotation requires no elements. `@Audited` is *marker annotation* syntax; `@Audited()` is *normal annotation* syntax with an empty element list. In this example, they carry the same information.

Marker annotations are well suited for "yes/no" flags, such as instructing a checker to identify a component. If additional information such as level or configuration code is needed, declare appropriate elements instead of creating numerous similarly named markers.

## 4. Single-element annotation

### 4.1. Element named `value`

Java allows declaring an annotation element as a **bodyless**, parameterless method:

```java
@interface Owner {
    String value();
}
```

When the element is named `value` exactly, callers are allowed to omit `value =`:

```java
@Owner("payments")
class PaymentModule {
}
```

That notation is equivalent to:

```java
@Owner(value = "payments")
class PaymentModuleWithExplicitName {
}
```

The word `value` has a special role **only in shorthand syntax when using an annotation**. It remains a normal element in the declaration and is still read via the `value()` method.

If the element is named `team` instead of `value`, shorthand syntax **does not apply**:

```java
@interface Team {
    String team();
}

@Team(team = "payments")
class BillingModule {
}

// @Team("payments") // Lỗi biên dịch: không có phần tử tên value.
```

### 4.2. The `value` element and default elements

An annotation does not have to contain strictly one element to use shorthand syntax. Example:

```java
@interface OwnerInfo {
    String value();
    boolean notifyOnChange() default true;
}

@OwnerInfo("payments")
class PaymentTeam {
}

@OwnerInfo(value = "platform", notifyOnChange = false)
class PlatformTeam {
}
```

`@OwnerInfo("payments")` is valid because only `value` is provided; `notifyOnChange` receives the default value `true`. When wanting to pass additional elements, use `name = value` syntax as in the `PlatformTeam` example.

**Rule to remember:** when writing `@Name("...")`, Java looks for the element named `value`. All other required elements not specified must have a `default` value; otherwise, the compiler reports missing elements.

### 4.3. Array elements with one or more values

Single-element syntax is also convenient for annotations accepting arrays:

```java
@interface Labels {
    String[] value();
}

@Labels({"core", "api"})
class CoreApi {
}

@Labels("core")
class SingleLabel {
}
```

For array-typed elements, Java allows passing a single element value and treats it as a single-element array. `@Labels("core")` is equivalent to `@Labels({"core"})`. Do not confuse this with arbitrary conversions between array types, or with varargs in method declarations: the annotation element is `String[] value()`, **do not** declare `String... value()`.

## 5. Multi-element annotation (normal annotation)

### 5.1. Declaring named elements

When an annotation needs to describe multiple attributes, declare independent elements:

```java
enum Severity {
    LOW, MEDIUM, HIGH
}

@interface TaskInfo {
    String id();                          // Bắt buộc.
    Severity severity() default Severity.MEDIUM;
    String[] tags() default {};
    boolean enabled() default true;
}
```

Each declaration like `String id();` is an **annotation element**; it resembles a parameterless interface method declaration, not an instance variable. Parentheses `()` are required when declaring elements, though at the usage site data is passed by element name.

Applying it:

```java
@TaskInfo(
    id = "T-42",
    severity = Severity.HIGH,
    tags = {"audit", "payments"},
    enabled = true
)
class PaymentTask {
}
```

Where:

- `id` has no `default` so it must be provided;
- `severity`, `tags`, and `enabled` all have default values and can be omitted when used;
- `tags` is a `String[]` array so `{"audit", "payments"}` can be written;
- `Severity.HIGH` is an `enum` constant, helping avoid arbitrary undefined values like `"VERY_HIGH"`.

The following minimal usage is also valid:

```java
@TaskInfo(id = "T-43")
class SimpleTask {
}
```

It uses `Severity.MEDIUM`, an empty tag array, and `enabled = true` from the `default` declarations.

### 5.2. Which items are required and which are optional?

| Element declaration | When used | If omitted |
| --- | --- | --- |
| `String id();` | `id = "T-42"` | Compile error |
| `int priority() default 3;` | `priority = 1` | Receives `3` |
| `boolean active() default true;` | `active = false` | Receives `true` |
| `String[] tags() default {};` | `tags = {"a", "b"}` | Receives empty array |

`default` is a value defined **inside the annotation type**. It does not mean `null` can be passed at the usage site; annotation element values **cannot be `null`**.

Elements cannot be written like configuration variables `String id = "x";` inside `@interface`. Elements must be declared like methods, using `default` when providing a default value.

### 5.3. Named argument order does not determine meaning

Pairs in a normal annotation are distinguished by **element name**, so:

```java
@TaskInfo(enabled = false, id = "T-99", severity = Severity.LOW)
class AnotherTask {
}
```

does not depend on pair order. However, misspelling a name, repeating the same name twice, or passing the wrong type all result in compile errors.

Single-element and multi-element syntax can be used with the same annotation type:

```java
@interface Feature {
    String value();
    boolean enabled() default true;
}

@Feature("reports")
class Reports {
}

@Feature(value = "export", enabled = false)
class Export {
}
```

The notation is chosen according to **which elements actually need to be supplied**.

## 6. Which data types are allowed as annotation elements?

Java restricts the return type of annotation elements so tools can read metadata in a deterministic structure. Valid groups include:

| Type group | Declaration example |
| --- | --- |
| Primitive | `int count();`, `boolean enabled();` |
| `String` | `String name();` |
| `Class` and supported parameterized forms | `Class<?> handler();` |
| `enum` type | `Severity severity();` |
| Another annotation type | `Details details();` |
| One-dimensional array of the above types | `String[] tags();`, `int[] ports();` |

Nested annotation example:

```java
@interface Details {
    String author();
}

@interface WorkItem {
    String name();
    Details details();
}

@WorkItem(name = "Import", details = @Details(author = "team-a"))
class ImportTask {
}
```

The following types cannot be declared directly as elements:

```java
// Các khai báo không hợp lệ trong @interface:
//
// List<String> names();    // Collection không phải kiểu element hợp lệ.
// Object metadata();       // Object không phải kiểu element hợp lệ.
// String[][] matrix();     // Mảng hai chiều không được phép.
// void action();           // Không thể trả về void.
// String name(String p);   // Phần tử annotation không có tham số.
```

Values passed into annotations must be forms permitted by Java at compile time: suitable constant expressions for `String`/primitives, enum constants, class literals, nested annotations, or suitable array initializers. Arbitrary runtime-computed results cannot be passed:

```java
@interface Timeout {
    int seconds();
}

class TimeoutExamples {
    static final int FIXED_TIMEOUT = 30; // Hằng số biên dịch.
    static int dynamicTimeout() { return 45; }

    @Timeout(seconds = FIXED_TIMEOUT)
    static class FixedJob {
    }

    // @Timeout(seconds = dynamicTimeout()) // Lỗi: không phải constant expression.
    // static class DynamicJob {}
}
```

This example illustrates a key point: annotations are **static declarations in source code**, unlike arguments passed to ordinary methods at runtime.

## 7. Meta-annotations: where can an annotation be attached, and how long does it persist?

When defining custom annotations, **meta-annotations** from the `java.lang.annotation` package are often needed:

- `@Target`: restricts locations where an annotation can be attached, such as classes or methods.
- `@Retention`: specifies whether an annotation persists to source, class file, or runtime.
- `@Documented`: indicates that the annotation should be included in API documentation generated by appropriate documentation tools.

Example:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Audited {
}
```

`@Target(ElementType.METHOD)` helps catch errors if someone puts `@Audited` on a class or field instead of a method. `@Retention(RetentionPolicy.RUNTIME)` allows runtime code to read the annotation via reflection.

### 7.1. Three retention policies

| Policy | In source code | In `.class` file | Readable by reflection at runtime |
| --- | --- | --- | --- |
| `RetentionPolicy.SOURCE` | Yes | No | No |
| `RetentionPolicy.CLASS` | Yes | Yes | No |
| `RetentionPolicy.RUNTIME` | Yes | Yes | Yes |

If `@Retention` is omitted, the default is **`CLASS`**, so custom annotations are **not readable via reflection by default**.

Choose based on actual need:

- Annotations for compiler checks or source-processing tools can use `SOURCE`.
- Annotations needing storage in bytecode without reflection use `CLASS`.
- Annotations read at runtime, such as in the demonstration program below, must use `RUNTIME`.

### 7.2. Appropriate targets and modern Java extensions

Some common `ElementType` values:

| Target | Attachment site |
| --- | --- |
| `TYPE` | Class, interface, enum, record, or annotation type declaration |
| `METHOD` | Method declaration |
| `FIELD` | Field |
| `PARAMETER` | Method or constructor parameter |
| `CONSTRUCTOR` | Constructor |
| `ANNOTATION_TYPE` | Declaration of another annotation type |
| `TYPE_USE` | Type-use location (supported since Java 8) |

To allow multiple locations, pass an array:

```java
@Target({ElementType.TYPE, ElementType.METHOD})
@interface Reviewed {
}
```

For instance, annotations checking nullability at type-use positions typically require `TYPE_USE`. This is a relevant modern feature, though not every annotation declared on classes/methods automatically has type-use semantics.

## 8. Complete example: all three forms and reflection

The example below is self-contained in one file using only the standard Java library. It defines the marker `@Audited`, single-element `@Owner`, and multi-element `@TaskInfo`, then reads the metadata at runtime.

Create file `AnnotationFormsDemo.java`:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;
import java.util.Arrays;

enum Severity {
    LOW, MEDIUM, HIGH
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Audited {
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface Owner {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface TaskInfo {
    String id();
    Severity severity() default Severity.MEDIUM;
    String[] tags() default {};
    boolean enabled() default true;
}

public class AnnotationFormsDemo {
    @Audited
    @Owner("payments")
    @TaskInfo(
        id = "T-42",
        severity = Severity.HIGH,
        tags = {"audit", "payments"}
    )
    public void processPayment() {
        System.out.println("Processing...");
    }

    public static void main(String[] args) throws NoSuchMethodException {
        Method method =
            AnnotationFormsDemo.class.getDeclaredMethod("processPayment");

        boolean audited = method.isAnnotationPresent(Audited.class);
        Owner owner = method.getAnnotation(Owner.class);
        TaskInfo task = method.getAnnotation(TaskInfo.class);

        System.out.println("audited=" + audited);
        System.out.println("owner=" + owner.value());
        System.out.println("id=" + task.id());
        System.out.println("severity=" + task.severity());
        System.out.println("tags=" + Arrays.toString(task.tags()));
        System.out.println("enabled=" + task.enabled());
    }
}
```

Run with a modern JDK:

```bash
javac AnnotationFormsDemo.java
java AnnotationFormsDemo
```

Output:

```text
audited=true
owner=payments
id=T-42
severity=HIGH
tags=[audit, payments]
enabled=true
```

Step-by-step explanation:

1. `@Audited` merely marks method `processPayment()`. `isAnnotationPresent` indicates whether the annotation is present on the inspected method.
2. `@Owner("payments")` assigns the string to `Owner`'s `value()` element. Reflection reads it back via `owner.value()`.
3. `@TaskInfo(...)` provides `id`, `severity`, `tags`. The `enabled` element is omitted so it returns the default value `true`.
4. All three annotations are declared with `RetentionPolicy.RUNTIME` so `getAnnotation(...)` can access them at runtime.
5. The program **only reads and prints metadata**. It does not yet implement audit logging, permission control, or automatic task configuration.

In production code, check the result of `getAnnotation(...)` before accessing elements if the annotation may be absent, because this method can return `null`.

## 9. Which syntax should be used in each situation?

| Need | Typically suitable design | Example |
| --- | --- | --- |
| Only need a yes/no flag | Marker with no elements | `@Audited` |
| Only need one primary value | Element `value()` | `@Owner("payments")` |
| One primary value plus a few options | `value()` plus `default` elements | `@OwnerInfo("payments")` |
| Multiple values with distinct meanings | Clearly named elements | `@TaskInfo(id = "T-42", severity = Severity.HIGH)` |
| Value belongs to a fixed set | `enum`-typed element | `Severity severity()` |
| Need a list of values | Valid array-typed element | `String[] tags() default {};` |
| Need to read via reflection | `@Retention(RUNTIME)` and appropriate `@Target` | `@TaskInfo` read via `Method` |

Good annotation design usually means **few elements but meaningful ones**. Avoid putting large configurations, dynamic data, or state changing at runtime into annotations, because annotations are static metadata and all elements must satisfy the value types permitted by the JLS.

For complex or environment-dependent business rules, consider a configuration class, method parameters, or an appropriate data structure. Annotations can serve as the "declaration point" for tools to wire components, while the processing logic should be designed and tested separately.

## 10. Common mistakes

### 10.1. Forgetting a required element

```java
@interface Endpoint {
    String path();
    String method() default "GET";
}

// @Endpoint             // Lỗi: thiếu path.
// @Endpoint()           // Lỗi: thiếu path.
@Endpoint(path = "/health")
class HealthEndpoint {
}
```

The `path()` element has no `default`, so it cannot be omitted just because empty parentheses are allowed in other cases.

### 10.2. Confusing an arbitrary element name with `value`

```java
@interface Role {
    String role();
}

// @Role("admin")          // Sai: không có value().
@Role(role = "admin")     // Đúng.
class AdminRole {
}
```

The syntax that omits the element name is exclusively for an element named exactly `value`.

### 10.3. Using a non-constant invalid value

```java
@interface Retry {
    int maxAttempts();
}

// @Retry(maxAttempts = Integer.parseInt("3")) // Sai: gọi hàm lúc chạy.
@Retry(maxAttempts = 3)                        // Đúng.
class RetryPolicy {
}
```

Primitive values in annotations must be suitable constant expressions; you cannot rely on runtime results to create annotation values.

### 10.4. Forgetting `@Retention(RUNTIME)` when reflection is needed

```java
@interface InternalTag {
}

@InternalTag
class Handler {
}

// Handler.class.getAnnotation(InternalTag.class) trả về null:
// vì @Retention mặc định là CLASS.
```

Just because an annotation appears in source code and compiles successfully does not mean the reflection API will see it. Declare a retention policy matching how tools will consume the metadata.

### 10.5. Using a marker and assuming functionality already exists

```java
@Audited
public void transfer() {
    // Mã xử lý nghiệp vụ.
}
```

The `@Audited` line does not prove that an audit record exists. To turn a marker into behavior, you must add a mechanism that reads the annotation and implements the corresponding handling. For critical functions like authentication, authorization, and auditing, test that mechanism directly rather than only checking for the annotation in source code.

### 10.6. Misunderstanding annotation inheritance and extension

`@Inherited` (if used) only affects annotation lookup on classes through the class inheritance chain under conditions specified by the JLS; it **does not automatically apply to annotations on methods**, nor does it mean all annotations propagate to subtypes. When building a reflection mechanism, accurately define the search scope for annotations.

Modern Java also supports `@Repeatable` for cases needing multiple occurrences of the same annotation type on one declaration. This feature was standardized in Java 8 and differs from a single annotation containing multiple elements like `@TaskInfo(...)`. Use repeatable annotations only when the model truly has **multiple independent annotation records**.

## 11. Self-check exercises

Given the declarations:

```java
@interface Trace {
}

@interface Category {
    String value();
    boolean visible() default true;
}

@interface Ticket {
    String code();
    int priority() default 3;
    String[] labels() default {};
}
```

Determine whether each statement is valid or not:

```java
@Trace
class A {}

@Trace()
class B {}

@Category("payments")
class C {}

@Category(value = "security", visible = false)
class D {}

@Ticket(code = "T-1", labels = {"api", "auth"})
class E {}

// @Category(visible = false) class F {}  // (1)
// @Ticket("T-2") class G {}             // (2)
// @Ticket(code = "T-3") class H {}      // (3)
// @Category(value = null) class I {}   // (4)
```

Questions:

1. Do `@Trace` and `@Trace()` have the same content? Where do they differ syntactically?
2. Why is `@Category("payments")` valid even though `Category` declares two elements?
3. Are lines (1), (2), (3), (4) valid or not? State the reason.
4. If `@Retention` is not declared for `Ticket`, does `Ticket.class` or `Class.getAnnotation` cause the annotation on `H` to automatically appear in reflection?
5. When should an `enum`-typed element be used instead of `String` for a configuration value?

**Answers and explanations:**

1. Both are valid and both signify the presence of `Trace` with no elements. `@Trace` is marker form, `@Trace()` is normal annotation form with an empty list.
2. `Category` has a required `value()` element and `visible()` has a default value, so providing only `value` is sufficient.
3. (1) **invalid**, missing required `value`; (2) **invalid**, `Ticket` does not declare a `value()` element; (3) **valid**, `priority` and `labels` have default values; (4) **invalid**, `null` cannot be assigned to an annotation element.
4. Default retention is `CLASS`, so annotations attached to declarations are not accessible via runtime reflection using `getAnnotation` unless `RUNTIME` is specified. `Ticket.class` is merely the class object of the **annotation type**, not changing the retention of usages to runtime.
5. When data must be chosen from a finite, stable set of names in Java code, an enum type helps the compiler catch invalid values. If the data is actually a flexible external code, consider designing a separate data contract instead of assuming every string maps to an enum constant.

## 12. References

- [JLS 9.6 — Annotation Interfaces](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6): how to declare elements, valid element types, and default values.
- [JLS 9.7 — Annotations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.7): marker, single-element, normal forms and usage rules.
- [Java SE API — Retention](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Retention.html): annotation retention policies.
- [Java SE API — Target](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Target.html): locations permitted for applying annotations.
- [Java SE API — AnnotatedElement](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedElement.html): methods for reading annotations via reflection.

**Remember:** `@Marker` expresses presence; `@Single("x")` abbreviates the element named `value`; `@Multiple(key = "x", enabled = true)` passes multiple elements by name. When defining `@interface` yourself, choose valid element types, assign `default` for optional elements, use `@Target` to restrict locations, and use `@Retention(RUNTIME)` if the program needs to access it via reflection.
