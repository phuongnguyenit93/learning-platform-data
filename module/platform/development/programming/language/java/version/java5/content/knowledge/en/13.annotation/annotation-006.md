# Array Annotation Elements and Nested Annotations

## 1. Why do we need arrays and nested annotations?

Annotations are a mechanism for declaring metadata directly on Java code elements. Introduced in Java 5, annotations continue to play an important role in modern Java: marking validation rules, describing APIs, configuring tools, or passing information to frameworks and annotation processors.

A simple annotation can carry a single string, such as `@Label("guest")`. When you need to describe **multiple values of the same kind** or **a structured group of attributes**, Java supports two practical options:

- **Array-typed elements:** `String[] roles()`, `int[] retryCodes()`, or `Class<?>[] handlers()`, allowing a list of values to be declared.
- **Annotation-typed elements:** `Rule validation()` or `Rule[] rules()`, allowing one annotation to be placed as a value inside another annotation.

They produce structured metadata, yet **do not automatically run tests, validate data, or alter program behavior**. A compiler, annotation processor, reflection, or framework is required to read the metadata and enforce the corresponding rules.

Objectives of this lesson: declare element types properly, write concise and clear usage syntax, design default values, distinguish nested annotations from repeatable annotations, and read metadata at runtime when needed.

## 2. How are annotation elements declared?

In an annotation type (`@interface`), elements have syntax resembling **parameterless** methods. Element declarations only describe metadata; they are not methods with bodies that execute business logic on their own.

```java
public @interface ApiAccess {
    String[] roles();                  // Mảng chuỗi, bắt buộc truyền giá trị
    int[] retryableCodes() default {}; // Mảng rỗng theo mặc định
    boolean enabled() default true;    // Giá trị đơn
}
```

The annotation element types permitted by Java include:

| Element type | Sample declaration | Sample annotation value |
| --- | --- | --- |
| Primitive types | `int limit() default 5;` | `limit = 10` |
| `String` | `String name();` | `name = "report"` |
| `Class` or compatible `Class<?>` | `Class<?> handler();` | `handler = String.class` |
| `enum` type | `Mode mode();` | `mode = Mode.READ_ONLY` |
| Another annotation type | `Rule check();` | `check = @Rule(name = "mfa")` |
| **One-dimensional array** of the above types | `String[] roles();` | `roles = {"ADMIN", "OPS"}` |

Elements cannot be declared arbitrarily like properties of a POJO. For instance, the following types are **invalid** as annotation element types:

```java
// Các khai báo sai, chỉ để minh họa — không đặt trong annotation thật.
// List<String> roles();
// String[][] groups();
// Object configuration();
```

`List<String>` is not a supported element type; `String[][]` is a multidimensional array; `Object` is not a valid type for an annotation element. To represent a group of data, declare **another annotation** and use that annotation or an array of annotations as an element.

### Only one-dimensional arrays are accepted, yet elements can be structured

`Rule[]` is a **one-dimensional array**, even though each `Rule` has multiple elements `name`, `level`. This lets you model lists of structured metadata objects without needing `Rule[][]`.

## 3. Syntax for passing values to array elements

Suppose we define the annotation:

```java
@interface AllowedRoles {
    String[] value();
}
```

With an element named `value`, `value =` can be omitted when specifying only that element:

```java
@AllowedRoles({"ADMIN", "AUDITOR"})
class AdminPage {}

@AllowedRoles("ADMIN")
class AdminOnlyPage {}

@AllowedRoles({})
class PublicPage {}
```

The three cases above produce metadata equivalent to arrays with **two elements**, **one element**, and **zero elements**, respectively. These are three annotations on three different classes; they do not perform automatic access control.

If the array has **exactly one value**, the curly braces can be omitted:

```java
@AllowedRoles(value = {"ADMIN"})
class A {}

@AllowedRoles(value = "ADMIN")
class B {}
```

`A` and `B` have the same metadata content. Curly braces should still be kept when they help readers immediately see this is a list, especially if a second element might be added later.

### When an annotation has multiple elements

```java
@interface EndpointPolicy {
    String[] roles() default {};
    int[] allowedStatusCodes() default {200};
    boolean audit() default true;
}

@EndpointPolicy(
    roles = {"ADMIN", "SUPPORT"},
    allowedStatusCodes = {200, 202},
    audit = true
)
class SupportEndpoint {}
```

Only an element named `value` can use the name-omitted syntax when it is the sole element specified. For an element named `roles`, you must write `roles = ...`; you cannot write `@EndpointPolicy({"ADMIN"})`.

## 4. Nested annotations: an annotation as a value of another annotation

Suppose a system needs to declare an access policy: accepted roles and multiple conditions to check. Each condition has a name and a level. Using parallel arrays such as `String[] names` and `int[] levels` risks mismatched lengths or misaligned pairs. **An array of annotations** represents those paired data items much more clearly.

The following code is complete in a single file `AnnotationMetadataDemo.java`:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.Arrays;

public class AnnotationMetadataDemo {

    @Retention(RetentionPolicy.RUNTIME)
    public @interface Check {
        String name();
        int level() default 1;
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE)
    public @interface AccessPolicy {
        String[] roles() default {};
        Check[] checks() default {};
        Check primaryCheck() default @Check(name = "none");
    }

    @AccessPolicy(
        roles = {"ADMIN", "AUDITOR"},
        checks = {
            @Check(name = "mfa", level = 2),
            @Check(name = "audit-trail")
        },
        primaryCheck = @Check(name = "mfa", level = 2)
    )
    static final class AdminReport {
    }

    public static void main(String[] args) {
        AccessPolicy policy =
                AdminReport.class.getAnnotation(AccessPolicy.class);

        System.out.println(Arrays.toString(policy.roles()));
        // [ADMIN, AUDITOR]

        for (Check check : policy.checks()) {
            System.out.println(check.name() + " / level=" + check.level());
        }
        // mfa / level=2
        // audit-trail / level=1

        System.out.println(policy.primaryCheck().name());
        // mfa
    }
}
```

Key points:

1. `Check` is a semantically independent **annotation type**, declared inside the example class to keep the code in one file.
2. `AccessPolicy.checks()` has type `Check[]`, i.e., **an array of annotation values**.
3. `AccessPolicy.primaryCheck()` has type `Check`, i.e., **a single nested annotation value** (not an array).
4. `@Check(name = "audit-trail")` omits `level` because that element has `default 1`.
5. `@Retention(RetentionPolicy.RUNTIME)` allows the example to read the annotation via reflection when the program runs.

In this context, "nested annotation" refers to an **annotation used as an element value**. It does not require the `Check` type to be declared inside another class or annotation; it can be declared at package level in an appropriate file.

### A single nested annotation can also omit curly braces

If the target element is `Check[]` and only one element is needed, the following syntax is valid:

```java
@AnnotationMetadataDemo.AccessPolicy(
    checks = @AnnotationMetadataDemo.Check(name = "mfa"))
class AccountEndpoint {}

@AnnotationMetadataDemo.AccessPolicy(
    checks = {@AnnotationMetadataDemo.Check(name = "mfa")})
class EquivalentAccountEndpoint {}
```

Both classes have a `checks` array containing exactly one annotation. By contrast, `primaryCheck` has type `Check`, so it takes a single annotation, e.g. `primaryCheck = @Check(name = "mfa")`.

## 5. Important rules on values and `default`

### 5.1. Empty arrays are valid, `null` is invalid

Annotation elements **do not accept `null` as a value**. You can declare an empty array, but you cannot use `null` to represent "no annotation":

```java
@interface FeatureConfig {
    String[] flags() default {};
}

@FeatureConfig(flags = {})
class NoFlags {}

// Sai, không biên dịch:
// @FeatureConfig(flags = null)
// class BadFlags {}

// Sai, không biên dịch:
// @interface BadDefault { String[] flags() default null; }
```

The same applies to nested annotations: `primaryCheck = null` is invalid. If "no value" is a state that needs representing, you can design `Check[] checks() default {}` so an empty array represents no conditions, or use an enum describing business state clearly.

### 5.2. Values must obey annotation constant rules

For primitive and `String` elements, values must be **compile-time constant expressions**. `Class<?>` takes a class literal, enum takes an enum constant, annotation-typed elements take an annotation expression; array elements take the corresponding values via array initializer syntax.

```java
public class ConstantDemo {
    static final String CATEGORY = "SECURITY"; // Constant variable
    static String runtimeName() {
        return "SECURITY";
    }

    @interface Category {
        String value();
    }

    @Category(CATEGORY)
    static class Valid {}

    // Sai, không biên dịch: gọi phương thức runtime không phải hằng
    // @Category(runtimeName())
    // static class Invalid {}
}
```

Similarly, you cannot construct an array using `new String[] {"A", "B"}` inside an annotation element value; use `{"A", "B"}` syntax. You cannot pass results from method calls, local variables, or dynamic collection structures as annotation content.

### 5.3. `default` values belong to the annotation type definition

```java
@interface RetryPolicy {
    int[] retriableCodes() default {429, 503};
    int maxAttempts() default 3;
}

@RetryPolicy
class DefaultRetry {}

@RetryPolicy(retriableCodes = {}, maxAttempts = 1)
class NoAutomaticRetry {}
```

`@RetryPolicy` is valid because **every element** has a default value. Conversely, an element without `default` must be supplied when using that annotation.

Changing `default` in a new library version can affect how existing metadata is interpreted. Therefore, for critical business rules, clearly define the meaning of defaults and manage changes as part of the API contract.

## 6. Retention and where annotations can be attached

`@Retention` and `@Target` are *meta-annotations*, meaning annotations attached to **the definition of an annotation type**.

| Meta-annotation | Role | Relation to nested elements |
| --- | --- | --- |
| `@Retention(RetentionPolicy.SOURCE)` | Keeps metadata in source, discarded after compilation. | Suits source analysis tools; runtime reflection cannot read it. |
| `@Retention(RetentionPolicy.CLASS)` | Kept in `.class` but unavailable via normal runtime reflection contract. | Can serve bytecode analysis tools. |
| `@Retention(RetentionPolicy.RUNTIME)` | Allows reflection queries at runtime. | Needed when the program actively reads `@AccessPolicy` with `getAnnotation()`. |
| `@Target(ElementType.TYPE)`, `@Target(ElementType.METHOD)`, ... | Restricts where **the annotation is attached**. | Does not alter the data type of elements `Rule[]` or `Rule`. |

When `@Retention` is omitted, the default policy is `RetentionPolicy.CLASS`. The example in section 4 intentionally uses `RUNTIME` to read the annotation in `main`. Compile-time annotation processing tools can process annotations without needing `RUNTIME`.

Illustrative metadata model:

```text
AdminReport
  └── @AccessPolicy
        ├── roles: String[]
        │     ├── "ADMIN"
        │     └── "AUDITOR"
        ├── checks: Check[]
        │     ├── @Check(name="mfa", level=2)
        │     └── @Check(name="audit-trail", level=1)
        └── primaryCheck: Check
              └── @Check(name="mfa", level=2)
```

**Note:** `@Retention` describes how metadata is kept across stages, while whether an annotation **attached directly** to a source element can be read depends on that annotation type's retention policy. An annotation used as an element value must still conform to its declared type and syntax; do not confuse structural nesting with annotation inheritance.

## 7. Distinguishing annotation arrays from `@Repeatable`

Since Java 8, `@Repeatable` allows **attaching the same annotation type multiple times to a single declaration element**. This is easily confused with an annotation having an array-typed element:

| Need | Suitable mechanism |
| --- | --- |
| A single `@AccessPolicy` configuration containing multiple detailed rules | Element `Check[] checks()` and `@Check(...)` values. |
| Attaching multiple independent `@Tag` annotations to the same class/method | `@Repeatable` with a container annotation having element `Tag[] value()`. |

Example of repeatable annotations (a modern pattern, still built on an annotation array inside the container):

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

@Tag("security")
@Tag("internal")
class ReportService {}
```

In this example, to retrieve the `Tag` values on `ReportService` via reflection, use `ReportService.class.getAnnotationsByType(Tag.class)`. Merely calling `getAnnotation(Tag.class)` does not replace the logic for reading multiple repeated annotations.

An array element `Check[]` in `@AccessPolicy` **does not automatically make `Check` a repeatable annotation**: the `@Repeatable` mechanism is a separate contract requiring a valid container declaration.

## 8. Risks of overly complex metadata design

### Using parallel arrays instead of structured groups

```java
// Dễ lệch cặp, khó review:
@interface ParallelChecks {
    String[] names();
    int[] levels();
}

// Rõ hơn: mỗi rule giữ dữ liệu thuộc về nó.
@interface RulePart {
    String name();
    int level();
}

@interface CheckConfig {
    RulePart[] value();
}
```

Parallel arrays are valid, yet nothing in annotation syntax guarantees `names.length == levels.length`. For structures with multiple attributes belonging together, an array of sub-annotations is usually easier to read and validate.

### Storing constantly changing business data in annotations

Annotations are especially suited for **static configuration metadata** tied to source code. Permissions, partner lists, or business rules varying by tenant/user should be retrieved from a suitable configuration source or database, rather than forcing source edits and rebuilds just to update a list.

### Skipping validation at the processing layer

Java checks the **types** and **expression forms** of annotations, but does not automatically know business rules such as "each `Check.name` must be unique" or "`roles` must not be empty". Annotation processors or runtime frameworks must validate those invariants.

## 9. Exercises and answers

**Question 1.** Given `@interface Roles { String[] value(); }`, do `@Roles("ADMIN")` and `@Roles({"ADMIN"})` differ?

**Answer:** No difference in declared value; both create a one-element array `"ADMIN"`.

**Question 2.** Can `String[][] permissions();` or `List<String> permissions();` be declared in an annotation?

**Answer:** No. Annotation element types only accept a specific set of types and one-dimensional arrays thereof. Structured data can be modeled using `@interface Permission` together with element `Permission[] permissions()`.

**Question 3.** Is `@AccessPolicy(checks = @Check(name = "mfa"))` valid when `checks()` is declared as `Check[]`?

**Answer:** Yes. A single value can be used in place of a single-element array initializer; the explicit notation `checks = {@Check(name = "mfa")}` is also valid.

**Question 4.** Why does the `getAnnotation(AccessPolicy.class)` example need `@Retention(RetentionPolicy.RUNTIME)`?

**Answer:** Because the program reads metadata via reflection at runtime; if the annotation is only retained at `SOURCE` or `CLASS`, reflection APIs cannot see it that way.

**Question 5.** An element `Check[] checks() default {};` is omitted at the usage site. What value does it have?

**Answer:** An empty `Check[]` array. The annotation does not treat an empty array as an error; meaning and validation depend on the system consuming the metadata.

**Question 6.** To attach two `@Tag` annotations to the same class, is declaring `Tag[] value()` inside `@Tags` sufficient?

**Answer:** Not yet. To attach `@Tag` repeatedly directly, you need to declare `@Repeatable(Tags.class)` on `Tag` and a valid `Tags` container.

## Key takeaways

Java 5 annotations allow declaring **one-dimensional arrays** of valid element types, as well as using **an annotation or array of annotations** as an element of another annotation. Empty arrays are allowed; `null`, arbitrary collections, and multidimensional arrays are invalid in annotation value declarations. Use sub-annotation arrays to describe structured metadata, design meaningful `default` values, and specify an appropriate `@Retention` if reading via reflection is needed. In modern Java, `@Repeatable` is an added feature for attaching the same annotation repeatedly, distinct from an annotation-array element.

### References

- [Java Language Specification, Section 9.6 — Annotation Interfaces](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6): valid element types, default values, and annotation structure.
- [Java Language Specification, Section 9.7 — Annotations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.7): array value syntax, nested annotation values, and expression rules.
- [Java SE API — `Retention`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Retention.html) and [`Target`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Target.html): retention policies and allowed annotation attachment sites.
- [Java SE API — `Repeatable`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Repeatable.html): how to declare repeatable annotations with a container.
