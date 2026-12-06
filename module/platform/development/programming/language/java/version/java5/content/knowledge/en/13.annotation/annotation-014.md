# Package-Level Annotations via package-info.java

## 1. Why do we need annotations at the package level?

When multiple classes belong to the same functional group, certain information describing the **entire package** can be more useful than repeating the same annotation on every class. For example, in a Java system with package `com.example.orders`, a development team wants to record:

- The team responsible for maintaining the package.
- The design or documentation review cycle.
- Teams that must participate in reviewing related changes.

This information can be declared once using a **package-level annotation**, placed on the `package` declaration in the file `package-info.java`.

Java 5 introduced custom annotations into the language, including package annotations. This technique remains relevant in modern Java: compilers, code analysis tools, documentation generators, and programs using reflection can read metadata under a defined contract. The important point is that **annotations describe metadata; the presence of an annotation does not automatically enforce checks, authorization, logging, or operational policies**.

This lesson belongs to the **Annotation** chapter of module `JAVA_VERSION_JAVA5`. The content focuses on the `package-info.java` mechanism, standard APIs still usable today, and safe organization in modern Java projects.

## 2. What does package-info.java contain?

A `package-info.java` file can contain:

1. A **Javadoc** block describing the package's purpose, scope, and usage conventions.
2. One or more **annotations attached to the package declaration**, if needed.
3. The `package some.name;` declaration, followed by `import` declarations serving annotations or source documentation.

General example:

```java
/**
 * Chứa các API liên quan đến xử lý đơn hàng.
 *
 * <p>Thay đổi trong package này cần được rà soát theo quy ước của nhóm.</p>
 */
@PackagePolicy(owner = "order-platform", reviewIntervalDays = 30)
package com.example.orders;

import com.example.meta.PackagePolicy;
```

In this example, `@PackagePolicy(...)` sits **immediately before the `package` statement**. The annotation applies to package `com.example.orders`, not specifically to a single class.

Typical directory structure:

```text
src/
└── com/
    └── example/
        ├── meta/
        │   └── PackagePolicy.java
        └── orders/
            ├── package-info.java
            ├── OrderService.java
            └── OrderValidator.java
```

The filename `package-info.java` is the standard convention recommended by Java for storing package-level information. The file can contain only Javadoc and the `package` declaration when no annotation is needed; you do not create a class named `PackageInfo`.

**Note on placement:** the `import` section in the Java file sits **after the package declaration**, even though the annotation name appears before the `package` line. The compiler can still resolve the annotation name via the `import` statements of the same compilation unit.

## 3. Declaring an annotation exclusively for packages

To create a custom annotation, use `@interface` and the meta-annotations in `java.lang.annotation`:

```java
package com.example.meta;

import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Documented
@Target(ElementType.PACKAGE)
@Retention(RetentionPolicy.RUNTIME)
public @interface PackagePolicy {
    String owner();
    int reviewIntervalDays() default 90;
    String[] reviewers() default {};
}
```

Explanation:

| Component | Meaning | Thing to remember |
| --- | --- | --- |
| `@interface PackagePolicy` | Declares an annotation type | Use name `PackagePolicy` at the annotation site |
| `@Target(ElementType.PACKAGE)` | Allows use only on package declarations | Compiler catches placement on classes, methods, or fields |
| `@Retention(RetentionPolicy.RUNTIME)` | Retains metadata for runtime access | Needed for the reflection example below |
| `@Documented` | Requests appropriate doc tools to display the annotation | Does not replace the package's explanatory Javadoc |
| `String owner();` | Required element | Must pass `owner = "..."` when used |
| `int reviewIntervalDays() default 90;` | Optional element | If omitted, the value read is `90` |
| `String[] reviewers() default {};` | Optional array element | Can pass one or more constant strings |

**`ElementType.PACKAGE` is the most important distinguishing point.** When an annotation has this target, the declaration below is valid:

```java
@PackagePolicy(owner = "order-platform")
package com.example.orders;

import com.example.meta.PackagePolicy;
```

However, this is invalid:

```java
// @PackagePolicy(owner = "order-platform")
// public class OrderService { }
// Lỗi biên dịch: PackagePolicy không áp dụng cho TYPE.
```

Do not omit `@Target` if the design clearly requires the annotation to apply only to packages. Missing `@Target` can allow the annotation to be attached in unintended places.

## 4. Complete example: declaring and reading the annotation at runtime

The example below uses **four Java files** and the standard library, with no framework dependencies. The snippets form one unified program.

### 4.1. Source code layout

```text
src/
└── demo/
    ├── App.java
    ├── meta/
    │   └── PackagePolicy.java
    └── orders/
        ├── package-info.java
        └── OrderService.java
```

### 4.2. File 1 — Define the annotation

`src/demo/meta/PackagePolicy.java`:

```java
package demo.meta;

import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Documented
@Target(ElementType.PACKAGE)
@Retention(RetentionPolicy.RUNTIME)
public @interface PackagePolicy {
    String owner();
    int reviewIntervalDays() default 90;
    String[] reviewers() default {};
}
```

The annotation type is `public` so package `demo.orders` can use it. This is a normal Java definition and can be referenced from multiple packages.

### 4.3. File 2 — Attach the annotation to a package

`src/demo/orders/package-info.java`:

```java
/**
 * Cung cấp các thao tác và quy tắc nghiệp vụ cho đơn hàng.
 *
 * <p>Các thay đổi trong package này được rà soát theo
 * chính sách review khai báo bởi PackagePolicy.</p>
 */
@PackagePolicy(
    owner = "commerce-team",
    reviewIntervalDays = 30,
    reviewers = {"api-review", "security-review"}
)
package demo.orders;

import demo.meta.PackagePolicy;
```

From the language perspective:

- `package demo.orders;` identifies **the exact package** being annotated.
- `@PackagePolicy(...)` attaches metadata to package `demo.orders`.
- `owner` is a required element; `reviewIntervalDays` and `reviewers` are explicitly provided even though they have defaults.
- The Javadoc block is the explanation for documentation readers; reflection is not used to read it as an annotation.

### 4.4. File 3 — A regular class in the package

`src/demo/orders/OrderService.java`:

```java
package demo.orders;

public final class OrderService {
    public String confirm() {
        return "Order confirmed";
    }
}
```

There is no need to repeat `@PackagePolicy` on the class. The class belongs to the package via `package demo.orders;`, while the package-level annotation lives in `package-info.java`.

### 4.5. File 4 — Reading metadata via reflection

`src/demo/App.java`:

```java
package demo;

import demo.meta.PackagePolicy;
import demo.orders.OrderService;
import java.util.Arrays;

public final class App {
    public static void main(String[] args) {
        Package pkg = OrderService.class.getPackage();

        PackagePolicy policy = pkg.getAnnotation(PackagePolicy.class);
        if (policy == null) {
            throw new IllegalStateException(
                "Thiếu PackagePolicy cho " + pkg.getName()
            );
        }

        System.out.println("package=" + pkg.getName());
        System.out.println("owner=" + policy.owner());
        System.out.println("reviewIntervalDays=" + policy.reviewIntervalDays());
        System.out.println("reviewers=" + Arrays.toString(policy.reviewers()));
        System.out.println(
            "onClass=" + OrderService.class.isAnnotationPresent(PackagePolicy.class)
        );
    }
}
```

`OrderService.class.getPackage()` obtains the `java.lang.Package` object corresponding to the class's package. `Package` implements `AnnotatedElement`, so `getAnnotation` or `isAnnotationPresent` can be used to inspect annotations at the **package level**.

On the final line, `OrderService.class.isAnnotationPresent(PackagePolicy.class)` returns `false`: the annotation was attached to the **package**, so it does not automatically appear as an annotation on individual classes.

### 4.6. Compile, run, and output

From the directory containing `src`, using a JDK supporting Java 5 or newer:

```bash
mkdir out
javac -d out src/demo/meta/PackagePolicy.java src/demo/orders/package-info.java src/demo/orders/OrderService.java src/demo/App.java
java -cp out demo.App
```

Expected output:

```text
package=demo.orders
owner=commerce-team
reviewIntervalDays=30
reviewers=[api-review, security-review]
onClass=false
```

When using Maven, Gradle, or an IDE, keep `package-info.java` in the same source set as the corresponding package and make sure the build process **includes package metadata in the output**. With the direct compilation example, `javac` generates the necessary class files in `out`; application packaging must likewise retain package-level annotation info when runtime reading is desired.

## 5. Scope of a package-level annotation

### 5.1. It belongs to the package, not each class

Consider the classes:

```text
demo.orders.OrderService
demo.orders.OrderValidator
demo.orders.internal.CacheHelper
```

`OrderService` and `OrderValidator` both belong to `demo.orders`. `CacheHelper` belongs to `demo.orders.internal`, which is **a different package**.

An annotation on `demo.orders`:

- Can be looked up via `OrderService.class.getPackage()` or `OrderValidator.class.getPackage()`.
- Does not become a direct annotation on `OrderService.class`, `OrderValidator.class`, or their methods.
- **Does not automatically apply to `demo.orders.internal`**. Subpackages by naming convention do not inherit metadata from parent packages.

If `demo.orders.internal` also needs `@PackagePolicy`, declare it separately in `demo/orders/internal/package-info.java` and define appropriate values.

This is especially important when a tool wants to check all annotated packages: **never assume that because a package is annotated, all packages sharing its name prefix are also annotated**.

### 5.2. `@Inherited` does not make subpackages inherit annotations

The `@Inherited` meta-annotation has specific semantics regarding looking up an annotation on **class declarations** through class inheritance. It does not turn package naming structure into an annotation inheritance relationship.

For example, given `demo.orders` and `demo.orders.internal`, adding `@Inherited` to `PackagePolicy` does not cause metadata from `demo.orders` to automatically appear on `demo.orders.internal`.

### 5.3. A package should have one metadata declaration place

A project typically has many `.java` files sharing the `package demo.orders;` statement, yet **package-level** annotations should be declared centrally in a single `package-info.java`. Avoid placing duplicate package annotations in multiple compilation units of the same package: that causes conflicting configuration or compile errors.

`package-info.java` does not replace the `package` statement in other source files. Each class still declares its package following normal source layout.

## 6. Retention determines whether data is readable at runtime

`@Retention` specifies until which stage the annotation is kept:

| Policy | In source | In `.class` | Reflection at runtime |
| --- | --- | --- | --- |
| `RetentionPolicy.SOURCE` | Yes | No | No |
| `RetentionPolicy.CLASS` | Yes | Yes | No |
| `RetentionPolicy.RUNTIME` | Yes | Yes | **Yes** |

If `@Retention` is omitted, the default is **`CLASS`**. Hence, the definition:

```java
@Target(ElementType.PACKAGE)
public @interface PackageTag {
    String value();
}
```

can be used in `package-info.java`, yet `pkg.getAnnotation(PackageTag.class)` will **not be able to read that annotation at runtime** without `RetentionPolicy.RUNTIME`.

How to choose:

- If a tool or annotation processor inspects source/metadata during compilation, `SOURCE` or `CLASS` can be used as needed.
- If the application needs `Package.getAnnotation(...)` at runtime, choose `RUNTIME`.
- If the annotation only assists documentation generation, consider the specific doc tool and appropriate retention policy, rather than defaulting to `RUNTIME`.

**Do not confuse `@Documented` with `@Retention(RUNTIME)`.** `@Documented` relates to how annotations are displayed in API documentation; it does not make reflection read an annotation lacking runtime retention.

## 7. package-info.java and Javadoc documentation

One of the enduring values of `package-info.java` is providing **package-level documentation**:

```java
/**
 * Các kiểu dữ liệu đầu vào cho nghiệp vụ đơn hàng.
 *
 * <p>Mọi API công khai trong package cần giữ hợp đồng nhất quán.</p>
 *
 * @since 1.0
 */
package demo.orders.dto;
```

This snippet **needs no annotation**. When generating Javadoc from source, the package description helps readers understand the purpose and conventions of that group of classes.

Javadoc and annotations complement each other:

| Element | Used to | Who typically consumes it |
| --- | --- | --- |
| Javadoc before `package` | Describe in natural language | Developers, API docs |
| `@PackagePolicy(...)` | Structured, type-checked data | Annotation processors, build checks, reflection |
| `@Documented` on annotation type | Request including annotation in generated docs when applicable | Javadoc tool |

Do not use annotations with many long strings to replace detailed narrative documentation. Keep metadata concise and machine-readable; use Javadoc to explain context, rationale, and usage.

## 8. Valid element types and suitable data for package annotations

Package annotations follow the **same element rules** as any other annotation. Valid element types include primitives, `String`, `Class`, enums, other annotation types, and one-dimensional arrays thereof.

Example:

```java
enum DataClass {
    INTERNAL, CONFIDENTIAL
}

@Target(ElementType.PACKAGE)
@Retention(RetentionPolicy.RUNTIME)
@interface DataPolicy {
    DataClass classification();
    String[] reviewers() default {};
    boolean requiresReview() default true;
}
```

At the usage site:

```java
@DataPolicy(
    classification = DataClass.CONFIDENTIAL,
    reviewers = {"architecture", "security"},
    requiresReview = true
)
package demo.reports;

import demo.meta.DataClass;
import demo.meta.DataPolicy;
```

This snippet only illustrates syntax; in a real project, `DataPolicy` and `DataClass` must be declared accessible from the package using them, such as `public` types in package `demo.meta`.

Restrictions to remember:

- Typical `String`/primitive values must be **valid compile-time constant expressions**; do not directly read environment variables or invoke runtime functions inside annotations.
- Do not declare elements of type `List<String>`, `Map<String, Object>`, or arbitrary objects.
- Do not pass `null` as an annotation element value.
- Elements without `default` must be supplied at the usage site.
- With a single primary element named `value`, shorthand form like `@PackageTag("orders")` can be written.

If an attribute varies by deployment environment, user, or runtime data, move it into an appropriate dynamic configuration mechanism. Package annotations are not places for passwords, tokens, or deployment secrets.

## 9. Use an annotation processor or reflection?

The same package-level annotation can be consumed at different stages:

| Processing method | Timing | Approach |
| --- | --- | --- |
| Annotation processing | Compile time | Processor reads `PackageElement` metadata, verifies conventions, or generates docs/code |
| Reflection | Runtime | Obtains `Package` from a loaded class, then calls `getAnnotation(...)` |
| Documentation generator | Source/Javadoc processing | Extracts package-level descriptions and annotations to build docs |

A tool that **enforces that every business package has an owner** can run during build. This catches missing metadata early, before deploying the application.

Reading via reflection suits cases where the application genuinely needs to look up metadata at runtime, though keep in mind:

- Runtime must have the compiled and packaged annotation info.
- Not every package necessarily has a loadable class handy as a starting point to obtain the `Package` object.
- There is no mechanism in `Package.getAnnotation(...)` that automatically scans the entire classpath or enforces business policies.
- Different class loaders or modules can create distinct package contexts. Do not treat a package name string as a globally invariant metadata identifier across all class loaders.

Hence, if the goal is merely **checking source conventions** or **generating documentation**, build-time processing is usually clearer than building a complex runtime reflection system.

## 10. Common mistakes

### 10.1. Placing the annotation before a class instead of before package

Wrong placement:

```java
package demo.orders;

// @PackagePolicy(owner = "commerce-team")
// class OrderService {}
// Không hợp lệ vì @Target chỉ cho phép ElementType.PACKAGE.
```

Right way:

```java
@PackagePolicy(owner = "commerce-team")
package demo.orders;

import demo.meta.PackagePolicy;
```

### 10.2. Mixing up the order of annotation, package, and import

Valid structure:

```java
/** Tài liệu về package. */
@PackagePolicy(owner = "team-a")
package demo.orders;

import demo.meta.PackagePolicy;
```

You cannot put `import` **before the `package` statement**, nor place a package-level annotation at the end of a file after class declarations. Java grammar requires package annotations to appear as part of the **package declaration**.

### 10.3. Reading the annotation on `Class` instead of `Package`

Wrong query level:

```java
// Sai mục tiêu: không tìm thấy annotation đã đặt lên package.
PackagePolicy fromClass =
    OrderService.class.getAnnotation(PackagePolicy.class);
```

Right level:

```java
Package pkg = OrderService.class.getPackage();
PackagePolicy fromPackage = pkg.getAnnotation(PackagePolicy.class);
```

If `fromPackage` might be `null`, check before calling `owner()` or other elements.

### 10.4. Forgetting runtime retention policy

A definition lacking `@Retention(RUNTIME)` will not yield expected results when calling `Package.getAnnotation(...)` at runtime.

Also, if the build omits `package-info.java` or excludes the corresponding `package-info.class` from the packaged artifact, the application may likewise miss the needed metadata. Check source set configuration and output files whenever development and runtime environments differ.

### 10.5. Assuming subpackages inherit information

`demo.orders.internal` does not automatically receive `demo.orders`'s `@PackagePolicy`. If a policy truly applies to an entire package tree, **propagation rules must be defined and implemented in tooling**. Java does not automatically propagate rules via `package-info.java`.

### 10.6. Treating the annotation as policy enforcement

Suppose this is declared:

```java
@PackagePolicy(owner = "team-a", reviewIntervalDays = 30)
package demo.orders;

import demo.meta.PackagePolicy;
```

This does not prove the package was reviewed within the last 30 days. It only stores **declared values**. To verify compliance, the system needs separate processes, actual records, and auditing tools. For security- or audit-related information, distinguish target metadata from evidence of enforcement.

## 11. How do package annotations relate to module-info.java?

In modern Java, **package** and **module** are two distinct organizational levels:

- `package-info.java` describes and attaches metadata to a **package** such as `demo.orders`.
- `module-info.java` (module system since Java 9) describes a **module**, including module name, dependencies, and packages exported/opened by the module declaration.
- `ElementType.PACKAGE` is for packages; `ElementType.MODULE` is used when designing annotations for module declarations and supporting tools.

Do not move package metadata into `module-info.java` just because a project uses Java modules. A single module can contain multiple packages with different purposes, owners, or documentation policies.

Similarly, package annotations do not replace module system access rules; `@PackagePolicy` does not cause a package to automatically be exported, opened, or accessible via reflection.

## 12. Design and maintenance guidelines

1. **Place annotations at the right scope:** use `package-info.java` for metadata applying to the entire package; place class/method-specific metadata directly on those declarations.
2. **Declare `@Target(ElementType.PACKAGE)`:** helps the compiler catch invalid usages.
3. **Choose `@Retention` based on the consumer:** use `RUNTIME` only when runtime reading is needed.
4. **Name elements meaningfully:** e.g., `owner()`, `reviewIntervalDays()` rather than overly generic names like `config()`.
5. **Keep values as stable metadata:** do not embed dynamic data, secrets, or environment-dependent logic.
6. **Centralize in one declaration source:** each package has one `package-info.java` in its proper source set to avoid overlap.
7. **Verify build integration:** for applications using reflection, verify the annotation is present in build output and packaged archives.
8. **Do not infer from subpackage names:** when tree-wide package policies are needed, define an explicit resolution algorithm and test it separately.

## 13. Self-check exercises

Given the annotation type:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.PACKAGE)
@Retention(RetentionPolicy.RUNTIME)
public @interface TeamOwner {
    String value();
    String[] contacts() default {};
}
```

Assume this type is placed in `demo/meta/TeamOwner.java` with an appropriate `package demo.meta;` declaration.

File `src/demo/inventory/package-info.java`:

```java
/**
 * Các thành phần quản lý kho.
 */
@TeamOwner(value = "inventory-team", contacts = {"maintainer", "reviewer"})
package demo.inventory;

import demo.meta.TeamOwner;
```

Answer:

1. Is `@TeamOwner("inventory-team")` valid? If valid, what is the value of `contacts()`?
2. Can `@TeamOwner` be placed directly on class `StockService`? Why?
3. How do `StockService.class.getAnnotation(TeamOwner.class)` and `StockService.class.getPackage().getAnnotation(TeamOwner.class)` differ?
4. Does `demo.inventory.internal` receive the same annotation because it shares the package prefix?
5. If retention is changed to `CLASS`, what happens when reading the annotation via reflection?
6. If no tool reads `@TeamOwner`, does the annotation automatically create notification tasks for the team?

**Answers:**

1. **Yes**, because `value()` is the special element name allowing single-element syntax. `contacts()` receives an empty array per `default {}`.
2. **No**, because `@Target(ElementType.PACKAGE)` only permits placement on package declarations.
3. Calling on `Class` does not see package-level annotations; calling on `Package` can see it when runtime retention and packaged metadata are right.
4. **No.** `demo.inventory.internal` is a separate package and must declare its own if corresponding metadata is needed.
5. `getAnnotation(...)` on `Package` returns `null`, because metadata is not retained for runtime reflection.
6. **No.** Annotations only declare metadata; a tool or processing code must actually implement that behavior.

## 14. Standard references

- [JLS 7.4.1 — Named Packages](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.4.1): package declarations, package annotations, and `package-info.java` conventions.
- [JLS 9.7 — Annotations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.7): applying annotations at valid locations.
- [Java SE API — ElementType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/ElementType.html): `ElementType.PACKAGE` and other positions.
- [Java SE API — Retention](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Retention.html): metadata retention policies.
- [Java SE API — Package](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Package.html): `Package` object and APIs inherited from `AnnotatedElement` for reading annotations.

**Remember:** `package-info.java` is the standard place to write Javadoc and attach annotations for **a package**. Use `@Target(ElementType.PACKAGE)` to restrict placement, `@Retention(RetentionPolicy.RUNTIME)` if reflection is needed, and look up via `SomeClass.class.getPackage().getAnnotation(...)`. This metadata does not automatically propagate to classes or subpackages and only produces behavior when corresponding code or tools process it.
