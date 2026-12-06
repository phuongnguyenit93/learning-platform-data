# @Target and Restricting Declaration Targets

## 1. What problem does `@Target` solve?

An **annotation** is a mechanism for attaching metadata to a Java program, introduced in Java 5 and continuing to play an important role in modern Java: marking methods needing inspection, describing data constraints, supplying information to annotation processors or frameworks, or supporting static analysis tools.

When defining custom annotations, you need to specify **where the annotation can be written**. For instance, `@AuditAction` describing an action to log should be placed on methods, while `@ColumnName` describing a column name may need to be placed on fields. If used in the wrong place, the mistake should be caught immediately at compile time.

`@Target` is a **meta-annotation** in `java.lang.annotation`, used to declare the kinds of locations where another annotation is permitted to appear.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target(ElementType.METHOD)
@interface AuditAction {
}
```

With this declaration, `@AuditAction` is permitted on **methods**:

```java
class OrderService {
    @AuditAction
    public void submitOrder() {
        System.out.println("Submitted");
    }

    // @AuditAction // Lỗi biên dịch: annotation không áp dụng cho field
    private String orderId;
}
```

Here, `@Target` **controls syntax and usage context**, whereas actual audit behavior must be handled by separate processing code, a framework, or tools. Simply putting `@AuditAction` on a method does not make Java write logs automatically.

## 2. Exact syntax of `@Target`

There are two common ways to use it:

**Only one kind of location:**

```java
@Target(ElementType.METHOD)
@interface Endpoint {
}
```

**Allowing multiple kinds of locations:**

```java
@Target({ElementType.FIELD, ElementType.PARAMETER})
@interface ValidCode {
}
```

The value of `@Target` has type `ElementType[]`. When there is only one element, Java allows omitting curly braces `{}`; when there are multiple elements, list them inside `{}`.

Example declaring multiple targets and using them:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target({ElementType.FIELD, ElementType.PARAMETER})
@interface ValidCode {
}

class CouponService {
    @ValidCode
    private String currentCode;

    public void apply(@ValidCode String code) {
        currentCode = code;
    }

    // @ValidCode // Không hợp lệ: METHOD không có trong @Target
    public void clear() {
        currentCode = null;
    }
}
```

Notes:

- `@Target` is placed **on the annotation type declaration** (`@interface`), not directly on business classes or methods to define scope.
- `ElementType` values are constants of the enum `java.lang.annotation.ElementType`.
- Declaring `@Target({ElementType.FIELD, ElementType.FIELD})` with the **same constant repeated** is a compile error.
- The `@` before `Target` indicates an annotation; the `@` in `@interface` declares a new annotation type.
- `@Target` does not determine `public` or `private` accessibility of members and does not automatically trigger annotation processing.

## 3. `ElementType` values still used in modern Java

The following constants describe the locations to consider when designing annotations:

| `ElementType` | Typical valid location | Example |
| --- | --- | --- |
| `TYPE` | Class, interface (including annotation), enum, or record declaration | `@Marker class Report {}` |
| `ANNOTATION_TYPE` | Declaration of an annotation type | `@Marker @interface Rule {}` |
| `FIELD` | Field, including enum constant fields | `@Marker private int id;` |
| `METHOD` | Method declaration | `@Marker void run() {}` |
| `PARAMETER` | Formal parameter declaration of a method/constructor | `void run(@Marker String name)` |
| `CONSTRUCTOR` | Constructor declaration | `@Marker Report() {}` |
| `LOCAL_VARIABLE` | Local variable declaration | `@Marker int index = 0;` |
| `PACKAGE` | Package declaration in `package-info.java` | `@Marker package demo;` |
| `TYPE_PARAMETER` | Generic type parameter declaration (Java 8+) | `class Box<@Marker T> {}` |
| `TYPE_USE` | Type use location: generic argument, return type, type in declaration, cast, etc. (Java 8+) | `List<@Marker String>` |
| `MODULE` | Module declaration in `module-info.java` (Java 9+) | `@Marker module demo.app {}` |
| `RECORD_COMPONENT` | Record component declaration (Java 16+) | `record Item(@Marker String id) {}` |

All `@Marker` examples in the table **only make sense if the `Marker` annotation type is declared to allow the corresponding `ElementType`**. They are separate scenarios, not a single snippet to paste verbatim.

### Distinguishing declaration contexts from type-use contexts

Two groups of concepts must be separated:

- **Declaration context:** marks the declaration itself of a class, field, method, parameter, or other element.
- **Type context:** marks the occurrence of **a data type** at a particular position, such as `String` in `List<String>` or the type of a variable.

`FIELD` targets a **field declaration**; `TYPE_USE` targets the **type of the field** and many other type uses. The two positions can appear adjacent in source code yet carry different meanings, especially for reflection.

`TYPE_USE` is specified by Java to apply broadly to type-use contexts and can also apply to certain type declarations or type parameters. When the goal is only to mark generic declarations, `TYPE_PARAMETER` expresses a narrower and clearer intent.

## 4. Restricting to one kind of location: `METHOD`

This is the easiest pattern to start with if an annotation only makes sense when placed on methods:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target(ElementType.METHOD)
@interface Measured {
}

class InventoryService {
    @Measured
    public int countAvailable() {
        return 42;
    }

    // @Measured // Không hợp lệ: không được đặt trên constructor
    public InventoryService() {
    }
}
```

When writing `@Measured` on a constructor or field, the compiler reports an error stating **the annotation is not applicable to that location**. The error is detected even when no annotation processor is installed.

For an annotation used on both methods and constructors, declare both targets explicitly:

```java
@Target({ElementType.METHOD, ElementType.CONSTRUCTOR})
@interface TimedOperation {
}
```

Then you can write:

```java
class Worker {
    @TimedOperation
    Worker() {
    }

    @TimedOperation
    void execute() {
    }
}
```

`@Target` permits the locations, while actually measuring execution time requires corresponding runtime code or observability tools.

## 5. Two adjacent locations with different meanings: `PARAMETER` and `TYPE_USE`

Consider a method:

```java
void save(String value) {
}
```

Here:

- `value` is a **parameter declaration**.
- `String` is the **data type** used in that declaration.

To annotate the entire parameter declaration, use `PARAMETER`:

```java
@Target(ElementType.PARAMETER)
@interface FromRequest {
}

void save(@FromRequest String value) {
}
```

To annotate the **`String` type**, use `TYPE_USE`:

```java
@Target(ElementType.TYPE_USE)
@interface NonNullHint {
}

void save(@NonNullHint String value) {
}
```

These two examples use different annotation types. The syntax where `@` is placed may look identical, yet `@Target` determines which context the annotation belongs to.

**Important:** `@NonNullHint` in the example is only a **metadata hint**. Java **does not automatically check for null** just because the type carries that annotation. Guaranteeing non-null requires runtime checks, static analyzers, or a framework enforcing the corresponding rule.

## 6. `TYPE_PARAMETER` and `TYPE_USE` since Java 8

### 6.1. Annotating generic type parameter declarations

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target(ElementType.TYPE_PARAMETER)
@interface DomainTypeParameter {
}

class Repository<@DomainTypeParameter ID> {
    private final ID id;

    Repository(ID id) {
        this.id = id;
    }

    ID getId() {
        return id;
    }
}
```

`@DomainTypeParameter` is placed on the **declaration of `ID`** inside `<ID>`. Trying to use this annotation on the `id` field is invalid because neither `FIELD` nor `TYPE_USE` is declared as a target for that annotation type.

### 6.2. Annotating type-use positions

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;
import java.util.List;

@Target(ElementType.TYPE_USE)
@interface VerifiedType {
}

class DocumentQueue {
    private List<@VerifiedType String> documentIds;

    public @VerifiedType String findFirst() {
        return documentIds.get(0);
    }

    void setDocumentIds(List<@VerifiedType String> ids) {
        this.documentIds = ids;
    }
}
```

In the example:

- `List<@VerifiedType String>` annotates the **`String` type argument** of a generic.
- `@VerifiedType String` before the method name annotates the **return type**.
- `TYPE_USE` also supports other type contexts such as `new`, `instanceof` (depending on syntactic position), casts, and other type positions per Java's rules.

`TYPE_USE` allows expressing fine-grained properties of **the occurrence of a type itself**. This is the foundation for static nullness analyzers or pluggable type systems. It does not create data validation rules by itself.

### 6.3. Do not confuse with `TYPE`

`@Target(ElementType.TYPE)` primarily targets **type declarations** such as `class Order {}` or `interface Service {}`, rather than a type argument nested inside `List<...>`.

```java
@Target(ElementType.TYPE)
@interface AggregateRoot {
}

@AggregateRoot
class Order {
}
```

If you want to mark `String` inside `List<String>`, you need an annotation accepting `TYPE_USE`; adding only `TYPE` is insufficient. When designing a library, choosing the right target helps users understand intent and prevents writing annotations in unrelated contexts.

## 7. Differences between `@Target` and `@Retention`

The two meta-annotations serve **two independent questions**:

| Meta-annotation | Question answered | Examples |
| --- | --- | --- |
| `@Target` | At **which locations** in Java code can the annotation be written? | `METHOD`, `FIELD`, `TYPE_USE` |
| `@Retention` | Until **which stage** is the metadata retained? | `SOURCE`, `CLASS`, `RUNTIME` |

`RetentionPolicy` has the values:

- `SOURCE`: kept only in source code, not placed into class files.
- `CLASS`: written into class files, not available by default via runtime reflection.
- `RUNTIME`: retained and readable through appropriate reflection APIs.

Standalone runnable example on modern Java:

```java
// File: TargetReflectionDemo.java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;

@Target(ElementType.METHOD)
@Retention(RetentionPolicy.RUNTIME)
@interface ActionName {
    String value();
}

public class TargetReflectionDemo {
    @ActionName("process-order")
    public void process() {
    }

    public static void main(String[] args) throws NoSuchMethodException {
        Method method = TargetReflectionDemo.class.getDeclaredMethod("process");
        ActionName annotation = method.getAnnotation(ActionName.class);

        System.out.println(annotation.value()); // process-order
    }
}
```

Here:

1. `@Target(METHOD)` ensures `@ActionName` is placed only at locations matching the method target.
2. `@Retention(RUNTIME)` lets reflection read the annotation on the method at runtime.
3. Application code **actively** calls `getAnnotation` and processes the value; `@Target` does not execute behavior on its own.

If `@Retention` is omitted, the default policy is `RetentionPolicy.CLASS`. When designing annotations that must be read via reflection, you must explicitly choose `RUNTIME`.

### Reflection of type-use annotations

The same `@...` syntax may be read using **different reflection APIs** depending on whether the annotation is attached to a declaration or to a type. Example:

```java
// File: TypeUseReflectionDemo.java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Field;

@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.RUNTIME)
@interface NonNullType {
}

public class TypeUseReflectionDemo {
    private @NonNullType String name;

    public static void main(String[] args) throws NoSuchFieldException {
        Field field = TypeUseReflectionDemo.class.getDeclaredField("name");

        System.out.println(
                field.getAnnotatedType().isAnnotationPresent(NonNullType.class)
        ); // true: annotation nằm trên kiểu của field

        System.out.println(
                field.isAnnotationPresent(NonNullType.class)
        ); // false: annotation không nhắm đến khai báo FIELD
    }
}
```

For this reason, a framework wanting to read type-use annotations must use the appropriate access path, such as `Field.getAnnotatedType()` or `Method.getAnnotatedReturnType()`, rather than always querying annotations directly on `Field` or `Method`.

## 8. What happens if `@Target` is omitted?

If an annotation type **does not declare `@Target`**, Java permits using it in many default **declaration contexts**. However, that does **not** mean the annotation is allowed in every type-use position such as `List<@Hint String>`; those contexts require `TYPE_USE` support. Generic type parameter declarations also have their own applicability rules.

```java
@interface Note {
    String value();
}

@Note("class")
class Task {
    @Note("field")
    private String id;

    @Note("method")
    void execute() {
    }
}
```

Declaring without `@Target` can be convenient for experimental annotations used across many declarations, yet **for public APIs or frameworks an explicit `@Target` should be set**. Users will be clearly guided by the compiler regarding supported positions.

An annotation type without `@Target` also **does not automatically have runtime retention**. The two meta-annotations remain independent of each other.

## 9. `PACKAGE`, `MODULE`, and `RECORD_COMPONENT` in modern Java

Targets that appear less often in basic lessons yet remain useful in real projects.

### 9.1. `PACKAGE` and `package-info.java`

When an annotation applies to a package declaration, place it on the `package` statement in `package-info.java`:

```java
// File: demo/package-info.java
@PackageFeature
package demo;
```

In the same package, you can declare an annotation with `@Target(ElementType.PACKAGE)`:

```java
// File: demo/PackageFeature.java
package demo;

import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target(ElementType.PACKAGE)
public @interface PackageFeature {
}
```

`package-info.java` is used to describe documentation and metadata at package level. Do not place package annotations arbitrarily before the `package` statement in any source file; `package-info.java` is the designated convention for this purpose.

### 9.2. `MODULE` (Java 9+)

In projects using the **Java Platform Module System (JPMS)**, annotations targeting `MODULE` can be written on the module declaration in `module-info.java`.

```java
// Tệp annotation, đặt trong một module cung cấp annotation
@Target(ElementType.MODULE)
public @interface ModuleMarker {
}

// Trong module-info.java của module dùng annotation
@ModuleMarker
module demo.app {
}
```

The snippets above illustrate **annotation placement**, not a complete standalone compilable set of files; in real projects you must declare packages and configure module dependencies accordingly. The `MODULE` scope is the module declaration; it does not mean the annotation automatically applies to every class inside the module.

### 9.3. `RECORD_COMPONENT` (Java 16+)

For a **record**, a component appearing in its header is called a *record component*. Java provides `ElementType.RECORD_COMPONENT` so annotations can target this location explicitly.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target(ElementType.RECORD_COMPONENT)
@interface ColumnLabel {
    String value();
}

record Invoice(@ColumnLabel("Mã hóa đơn") String id, long amount) {
}
```

This is a valid example on Java 16 and later. When designing an annotation to apply simultaneously to record components, fields, accessors, or constructor parameters, study record annotation propagation rules and declare the corresponding targets. **Do not assume** `RECORD_COMPONENT` automatically implies `FIELD`, `METHOD`, or `PARAMETER`.

## 10. Common mistakes

| Situation | Cause | How to handle |
| --- | --- | --- |
| Marking a field with an annotation that only has `METHOD` | Target does not allow `FIELD` | Move annotation to a method, or add `FIELD` if design genuinely supports it |
| Using `@Target({FIELD, FIELD})` | Duplicate `ElementType` element | Declare each target only once |
| Attaching `@Target(FIELD)` annotation to `List<@X String>` | Annotating the **`String` type**, not the field declaration | Needs `TYPE_USE` |
| Using `@Target(TYPE)` and expecting to annotate every generic argument | `TYPE` primarily targets type declarations | Choose `TYPE_USE` for type-use locations |
| Omitting `@Retention(RUNTIME)` while wanting to read via reflection | Default retention is `CLASS` | Add `@Retention(RUNTIME)` when runtime reading is needed |
| Expecting `@NonNullHint` to automatically block `null` values | Annotations only carry metadata | Need a processor, analyzer, or runtime check |
| Expecting `Field` reflection to read an annotation attached only to the field's type | Accessing wrong context | Use `getAnnotatedType()` for type-use annotations |
| Using `MODULE` or `RECORD_COMPONENT` in an unsupported compile configuration | `ElementType` constants correspond to specific Java versions | Base on the compiling JDK and project's `--release` level |

To diagnose an error, look at **which syntactic construct the annotation precedes**: a member declaration, a type parameter declaration, or a type-use position. That is the first step before deciding to change `@Target`.

## 11. Principles for designing clearly scoped annotations

When building annotations for long-term use, apply the following principles:

1. **Choose the narrowest scope that accurately reflects intent.** If an annotation is only for handler methods, use `METHOD`; do not add `TYPE` or `FIELD` just because "it might be needed later".
2. **Separate declaration targets from type-use targets.** If you want to mark generic type arguments, return types, or array component types, consider `TYPE_USE`.
3. **Specify where tools read metadata.** With runtime reflection, verify `@Retention(RUNTIME)` and select the reflection API matching the target location.
4. **Do not promise behavior solely from an annotation's presence.** `@Target` prevents misplacement; validation, auditing, mapping, or code generation must be implemented separately.
5. **Consider Java version compatibility.** `TYPE_USE` and `TYPE_PARAMETER` date from Java 8, `MODULE` from Java 9, `RECORD_COMPONENT` from Java 16. Use them when the project targets the appropriate version.
6. **Check annotations against framework contracts.** A framework might only scan `FIELD` or `METHOD` even if the annotation is permitted more broadly; `@Target` does not guarantee every tool will read every valid position.

An annotation does not need to support every possible declaration location. A design with a clear target makes the API easy to understand, prevents misuse early, and reduces the burden of future changes.

## 12. Self-check exercises

### Exercise 1 — Choose target

For each requirement, propose the appropriate `@Target`:

- Mark methods executing tasks that need monitoring.
- Mark fields and external parameters that must pass validation.
- Annotate `String` in `List<String>` for a static analyzer to read.
- Annotate type parameters in `class Cache<K, V>`.
- Mark components of a record.

Hints in order: `METHOD`; `{FIELD, PARAMETER}`; `TYPE_USE`; `TYPE_PARAMETER`; `RECORD_COMPONENT`.

### Exercise 2 — Find the compilation error

Given the definition:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target(ElementType.FIELD)
@interface Sensitive {
}
```

Consider the locations:

```java
class Credentials {
    @Sensitive
    private String password; // A

    // @Sensitive // B: ngay trước phương thức
    String getPassword() {
        return password;
    }
}
```

Is location A valid? If B is uncommented, what happens? Fix the design if the requirement is to mark both fields and methods.

### Exercise 3 — `@Target` and `@Retention`

Create an annotation `@VisibleAction` targeting only `METHOD` that needs to be read via reflection. Write the full annotation definition and an example using `getAnnotation`. What changes if `@Retention(RUNTIME)` is removed?

### Exercise 4 — Distinguish field and type use

Write two annotations:

- `@FieldTag` with target `FIELD`.
- `@TypeHint` with target `TYPE_USE`.

Attach both to a field of type `List<String>`, where `@TypeHint` sits before `String` inside the generic list. Explain which annotation attaches to the **field declaration** and which attaches to the **generic argument type**.

## 13. Key takeaways

- `@Target` defines **the valid locations** to write an annotation; the compiler enforces these restrictions.
- Declare with `@Target(ElementType.METHOD)` for a single target or `@Target({ElementType.FIELD, ElementType.PARAMETER})` for multiple targets.
- Distinguish annotations on **declarations** (`FIELD`, `METHOD`, `PARAMETER`, ...) from annotations on **type-use locations** (`TYPE_USE`); `TYPE_PARAMETER` targets generic parameter declarations.
- `MODULE` and `RECORD_COMPONENT` are additional targets in modern Java; choose according to the JDK version supported by the project.
- `@Target` and `@Retention` are two distinct responsibilities: **where it can be used** and **until which stage metadata persists**.
- Annotations supply metadata; they **do not automatically execute auditing, validation, or null constraints** without supporting code or tools.
