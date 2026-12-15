# Containing Annotations and the value Attribute in Repeatable Annotations (Java)

In Java, an annotation can describe a class, method, field, parameter declaration, or other locations permitted by `@Target`. Normally, you cannot place **multiple annotations of the same type** on the same location. Since **Java 8**, `@Repeatable` allows doing so when the annotation type is declared properly and has a **containing annotation type** (*container annotation*).

This lesson focuses on two indispensable components:

1. **The containing annotation** is the annotation type used to group instances of the repeatable annotation. For example, `@Roles` contains `@Role` annotations.
2. **The `value()` attribute of the containing annotation** must return an **array of the exact repeatable annotation type**, e.g., `Role[] value();`, rather than `String[]`, `Object[]`, or a `List<Role>`.

This relationship is declared with `@Repeatable(ContainerType.class)` directly on the **annotation to be repeated**.

Short example:

```java
import java.lang.annotation.Repeatable;

@Repeatable(Roles.class)
@interface Role {
    String value();
}

@interface Roles {
    Role[] value();
}

@Role("reader")
@Role("writer")
class AccountService {
}
```

The two `@Role(...)` lines can appear together because `Role` designates `Roles` as its container. When multiple `@Role` annotations need to be represented on the same element, the compiler uses a structurally equivalent form with one `@Roles` containing an array of `@Role` in order of appearance. This mechanism still exists in modern Java; it is not a legacy feature.

**Remember three sentences:**

- `@Repeatable(Roles.class)` is placed on `Role` — **the type allowed to repeat**.
- `Roles.value()` must return `Role[]` — **the child annotations**.
- To retrieve each `Role` via reflection, prefer `getAnnotationsByType(Role.class)` or `getDeclaredAnnotationsByType(Role.class)`; do not assume `getAnnotation(Role.class)` will unwrap the container automatically.

## 1. Distinguishing repeatable annotation, container, and an annotation use

There are three entities that are easy to confuse:

| Concept | Example | Meaning |
| --- | --- | --- |
| Repeatable annotation type | `@interface Role` | Defines the kind of metadata that can appear multiple times |
| Containing annotation type | `@interface Roles` | Defines where `Role` instances are held in `value()` |
| Annotation instance / annotation use | `@Role("reader")` | A concrete metadata value attached at a permitted location |

This can be visualized as:

```text
@Role("reader")
@Role("writer")
class AccountService { }

Logical representation of the container when repeated multiple times:
@Roles({
    @Role("reader"),
    @Role("writer")
})
class AccountService { }
```

This is a structural illustration, not a claim that a class always holds both source forms at the exact same location simultaneously. In the same location, **do not write both repeated `@Role` annotations and an explicit `@Roles` simultaneously**, because the JLS restricts mixing repeatable annotations with their container in the same context.

### 1.1. `@Repeatable` is a standard annotation

`@Repeatable` belongs to the package:

```java
java.lang.annotation.Repeatable
```

It accepts the **class token** of the containing annotation type:

```java
@Repeatable(Roles.class)
@interface Role {
    String value();
}
```

`Roles.class` is a type reference to the container, **not** an `@Roles` instance, and not the string name `"Roles"`. You can declare `Roles` before or after `Role` in valid source code; the compiler resolves references according to Java rules.

### 1.2. Each repeatable type selects only one direct container

An annotation type declared with `@Repeatable(Container.class)` specifies **only one container type** for its own repetition mechanism. You cannot create two interchangeable alternatives depending on usage site, such as `@Repeatable(Roles.class)` and `@Repeatable(OtherRoles.class)` on the same `Role` type.

A container may have its own metadata, but **do not confuse** a container having extra elements with having two repetition-wrapping choices for the compiler to choose between.

## 2. `value()` is the mandatory contract of the containing annotation

Consider:

```java
@interface Roles {
    Role[] value();
}
```

Here, `value` is the **mandatory element/method name** required by the repeatable annotation container contract. The return type must be **exactly `Role[]`** if `Roles` is declared as the container for `Role`.

| Declaration of `value()` in `Roles` | Valid as container of `Role`? | Why |
| --- | --- | --- |
| `Role[] value();` | Yes, if all other rules hold | Exact array of the repeatable annotation |
| `String[] value();` | No | String array, not `Role[]` |
| `Object[] value();` | No | Wrong element type, even though every annotation is an object |
| `Role value();` | No | Single `Role`, missing array |
| `List<Role> value();` | No | Annotation elements do not allow `List` types here either |
| `Role[][] value();` | No | Two-dimensional array is not `Role[]` |
| `Role[] roles();` without `value()` | No | Missing mandatory element name `value` |

The rows in the table are **signature patterns**, not definitions you can copy together into the same interface. Check both the **name** and the **return type**.

### 2.1. Why does the attribute name `value` matter?

In Java annotations, an element named `value` enables **shorthand syntax** when it is the only element to supply:

```java
@Role("reader")
```

which is equivalent to:

```java
@Role(value = "reader")
```

Similarly, when declaring the container explicitly:

```java
@Roles({@Role("reader"), @Role("writer")})
```

which is equivalent to:

```java
@Roles(value = {@Role("reader"), @Role("writer")})
```

**However, distinguish the two `value()` methods:**

- `Role.value()` is the data of **each Role**, returning `String` in this example.
- `Roles.value()` is the **`Role[]` array**, mandatory for `Roles` to serve as a container.

There is no requirement that `Role` also has a `value()` element; a repeatable annotation can perfectly well use `String name()`, `int priority()`, etc. The fixed requirement for an array `value()` belongs to the **container type**.

### 2.2. Declaring a container with additional elements

A container **is allowed to have elements besides `value()`**, but **every additional element must have a default value** if the container is used for `@Repeatable`:

```java
@interface Roles {
    Role[] value();
    String origin() default "declaration";
    boolean audited() default false;
}
```

This is a valid container if the remaining conditions also hold. Because the compiler must be able to synthesize an implicit container from multiple `@Role` annotations, extra elements must have default values; otherwise, the implicit container could not populate all required values.

When you want to configure additional container metadata explicitly:

```java
@Roles(
    value = {@Role("reader"), @Role("writer")},
    origin = "manual",
    audited = true
)
class ExplicitService {
}
```

The `origin` and `audited` values apply to the **container**, and are not automatically copied as elements onto each `Role`. When using the concise repeated `@Role` syntax, the implicit container takes the default values of those extra elements.

## 3. Why must the container be defined properly?

When the compiler encounters:

```java
@Role("reader")
@Role("writer")
class AccountService {}
```

it needs a standardized way to represent annotations of the same type. According to the JLS on multiple annotations, multiple `@Role` annotations in the same context can be treated as an implicit containing annotation, with `value` comprising the repeated annotations **in left-to-right order** as they appeared in source.

This provides three benefits:

1. **Metadata structural compatibility:** multiple repeatable annotations are packaged in a strongly typed container.
2. **Consistent inference:** the compiler knows the exact annotation type forming the array.
3. **Convenient reflection:** Java 8 provides APIs to read directly/indirectly present repeatable annotations without requiring users to unwrap containers manually in common cases.

Annotation systems prior to Java 8 had projects using a "manual container" pattern such as `@Roles({@Role(...), ...})`. Java 8 added `@Repeatable` so users can write `@Role` multiple times naturally while keeping the container type as part of the contract. In modern code, **it is not necessary to force users to always write the container explicitly**.

## 4. Complete example: declaring `@Repeatable` and container consistently

Here is a typical set of declarations when an application needs to read metadata at runtime:

```java
import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Documented
@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
@Repeatable(Tags.class)
@interface Tag {
    String value();
    int level() default 1;
}

@Documented
@Inherited
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
@interface Tags {
    Tag[] value();
    String source() default "implicit";
}
```

The two types `Tag` and `Tags` relate as follows:

```text
Tag:
  @Repeatable(Tags.class)
  value(): String
  level(): int = 1

Tags:
  value(): Tag[]              [mandatory]
  source(): String = implicit [extra element with default]
```

`@Retention(RUNTIME)`, `@Target`, `@Documented`, and `@Inherited` are written consistently on both types to satisfy JLS rules and runtime-reading goals. Not every problem needs `@Inherited` or `@Documented`; here they are used to illustrate specific constraints and meanings.

### 4.1. Using only two repeated annotations, without explicit `@Tags`

```java
@Tag("stable")
@Tag(value = "audited", level = 2)
class OrderHandler {
}
```

This is the syntax unlocked by `@Repeatable`. The compiler can represent the same two tags under a container whose `value` holds the two `Tag` instances in the order above.

### 4.2. Using an explicit container when there is a reason

```java
@Tags(
    value = {
        @Tag("stable"),
        @Tag(value = "audited", level = 2)
    },
    source = "configuration"
)
class ConfiguredHandler {
}
```

This syntax makes sense when you genuinely need to set the container-level `source` element. If you only want two `Tag` annotations and do not need extra attributes, the concise repeated syntax is usually easier to read.

### 4.3. A single annotation does not require synthesizing an implicit container

When there is one `@Tag`:

```java
@Tag("single")
class SingleTag {
}
```

In this case, the `Tag` annotation can be **directly present** on the declaration; there is not necessarily a wrapping `@Tags`. That affects how you query via reflection:

- `SingleTag.class.getAnnotation(Tag.class)` can return `Tag` directly.
- `SingleTag.class.getAnnotation(Tags.class)` typically returns `null` if no container is declared.
- `SingleTag.class.getAnnotationsByType(Tag.class)` returns one element.

With multiple `@Tag` annotations at the same location, an implicit container normally appears; in that case, `getAnnotation(Tag.class)` is not a reliable API for getting the full list.

## 5. Mandatory constraints of a containing annotation under the JLS

For `@Repeatable(Tags.class)` to be valid, `Tags` must be a genuine *containing annotation type* of `Tag`. The JLS sets clear conditions, not merely checking `value()`.

### 5.1. Rule 1 — `value()` must return an array of the exact type

```java
@interface Tags {
    Tag[] value();
}
```

If you write `String[] value()`, `Object[] value()`, or `Tag value()`, the compiler rejects the `@Repeatable(Tags.class)` declaration. You cannot bypass this check with a cast.

### 5.2. Rule 2 — Other elements must have default values

Valid:

```java
@interface Tags {
    Tag[] value();
    String note() default "";
}
```

Invalid as a container for `Tag`:

```java
@interface Tags {
    Tag[] value();
    String note(); // NO default.
}
```

In the erroneous example, synthesizing an implicit container from multiple `@Tag` annotations has no required value for `note`, so the compiler cannot satisfy the contract. The snippets in Section 5 are **independent variants for analysis**, not repeated declarations of `Tags` in the same file.

### 5.3. Rule 3 — Container retention must not be shorter than the repeatable annotation

`@Retention` selects how long an annotation persists:

| Policy | Meaning |
| --- | --- |
| `SOURCE` | Exists only at the source level |
| `CLASS` | Stored in the class file, not required to be reflected via standard runtime reflection |
| `RUNTIME` | Readable via reflection when written at a supported location |

According to the JLS, **the container must be retained at least as long as the repeatable annotation**:

- If `Tag` has `RUNTIME`, `Tags` must also have `RUNTIME`.
- If `Tag` has `CLASS`, `Tags` can be `CLASS` or `RUNTIME`.
- If `Tag` has `SOURCE`, the container can have a retention policy no shorter than `SOURCE`.
- Without `@Retention`, the default is `CLASS`; do not assume it is `RUNTIME`.

A `RUNTIME` annotation type whose container is only `CLASS` is rejected by the compiler as an invalid `@Repeatable` pair.

**Simplest design:** when runtime reflection is needed, put the same `@Retention(RUNTIME)` on both the repeatable annotation and the container.

### 5.4. Rule 4 — `@Target` must be compatible

`@Target` restricts which program element kinds an annotation can be applied to.

Transparent, maintainable example:

```java
@Target({ElementType.TYPE, ElementType.METHOD})
@Repeatable(Tags.class)
@interface Tag {
    String value();
}

@Target({ElementType.TYPE, ElementType.METHOD})
@interface Tags {
    Tag[] value();
}
```

For class/method annotations, keeping `@Target` consistent like the example above avoids many errors and misunderstandings. The exact JLS rules for containers have special cases involving `TYPE`/`TYPE_USE`, `TYPE_PARAMETER`/`TYPE_USE`, as well as `ANNOTATION_TYPE` and certain other declaration contexts. Therefore, **do not state rigidly** that the two `@Target` sets must always be identical; the requirement is that they are **compatible per the JLS**, and actual repetition sites must be valid for both the base annotation and the implicit container.

If you want to repeat on fields, add `ElementType.FIELD` validly to both. If you want to repeat on type-use, check `TYPE_USE` and type annotation rules; do not assume a method-only annotation can be repeated on every type-use.

### 5.5. Rule 5 — `@Documented` must carry over to the container

If the repeatable annotation `Tag` is declared `@Documented`, the container `Tags` **must also** be declared `@Documented`.

`@Documented` assists documentation tools such as Javadoc. It does not make an annotation automatically reflected at runtime. The reverse direction is permitted: a container can be `@Documented` even if the base annotation is not.

### 5.6. Rule 6 — `@Inherited` must carry over to the container

If the repeatable annotation `Tag` is declared `@Inherited`, the container `Tags` **must also** have `@Inherited`.

`@Inherited` operates within **class-level** annotation inheritance, not as a general mechanism for method, field, interface, or type-use annotations. A container can be `@Inherited` even when the base annotation is not, though that is usually a confusing configuration when using reflection; for clear tag inheritance needs, choose consistent metadata.

### 5.7. Summary of conditions

| Condition on container | Requirement |
| --- | --- |
| `value()` | Exact array `Tag[]` |
| Other elements | Must have defaults |
| Retention | No shorter than `Tag` |
| Target | Compatible per `@Target` rules |
| `@Documented` | Required if `Tag` has it |
| `@Inherited` | Required if `Tag` has it |

A container that merely has the right `value()` type **does not guarantee** a valid `@Repeatable` declaration pair if it violates the remaining conditions.

## 6. How does the compiler handle multiple annotations of the same type?

Given repeated annotations:

```java
@Tag("first")
@Tag("second")
@Tag("third")
class MultiTagged {}
```

When repeatable and applicability rules are satisfied, the compiler creates an implicit container annotation in metadata representation with content corresponding to:

```java
@Tags({
    @Tag("first"),
    @Tag("second"),
    @Tag("third")
})
class MultiTagged {}
```

The **array order** of `value()` is the order of repetitions in source, from left to right. This is a useful detail when an application treats tags as ordered metadata. Still, for semantics like permissions or feature flags, you should specify in the contract whether order matters, rather than accidentally relying on order to create an unclear policy.

### 6.1. Container is synthesized when repeated two or more times

For a single `@Tag`, there is typically a direct `Tag` annotation rather than an implicit `Tags` container. For multiple `@Tag` annotations at the same location, the annotations are represented **indirectly through the container** for APIs that do not unwrap containers automatically.

This explains why two query styles can return different results:

```java
// For a class with two @Tag annotations at the same location:
Tag direct = MultiTagged.class.getAnnotation(Tag.class);
Tag[] all = MultiTagged.class.getAnnotationsByType(Tag.class);
```

`direct` may be `null` because no `Tag` is directly present; `all` has three elements in the three-tag example.

### 6.2. Do not mix repeated `@Tag` with `@Tags` on the same element

The following code is intentionally invalid in the same declaration context:

```java
// DOES NOT COMPILE:
// @Tag("one")
// @Tags({@Tag("two"), @Tag("three")})
// class InvalidCombination {}
```

This is a conflict between a repeatable annotation use and an explicit container in the same context. Choose one approach: **repeat `@Tag`** or **use a single `@Tags` holding an array**.

Having only a single repeatable annotation in a program does not force you to write the container manually. Use an explicit container only when you need to express its extra metadata or interoperate with a specific API.

## 7. Reflection: how to read the container's `value()`

When `@Retention(RUNTIME)` is applied properly, you can obtain the container to read the array:

```java
Tags container =
        MultiTagged.class.getDeclaredAnnotation(Tags.class);

if (container != null) {
    for (Tag tag : container.value()) {
        System.out.println(tag.value());
    }
}
```

In the `MultiTagged` example with multiple `@Tag` annotations, the compiler can place an implicit container in metadata. `container.value()` returns a `Tag[]` array; `tag.value()` inside returns a `String`. The two calls share the name `value()`, but operate at **two different data layers**.

### 7.1. Need to read one or multiple annotations?

`getAnnotation(Tag.class)` and `getDeclaredAnnotation(Tag.class)` search for **one direct/present annotation under their respective rules**. For repeatable annotations wrapped in a container, they are **not the default choice for retrieving the entire list**.

The Java 8 API to use is:

```java
Tag[] tags = MultiTagged.class.getAnnotationsByType(Tag.class);
```

When you want **only annotations declared on the element itself** without considering class inheritance:

```java
Tag[] tags =
        MultiTagged.class.getDeclaredAnnotationsByType(Tag.class);
```

The two methods suffixed with `ByType` understand repeatable annotation types and can **look through the container** to return the inner instances without requiring you to call `container.value()` manually.

### 7.2. Distinguishing reflection APIs

| API | Automatically unwraps `@Repeatable` container? | Can involve class inheritance? |
| --- | --- | --- |
| `getAnnotation(Tag.class)` | No; finds a single `Tag` in the direct/present sense | Yes, per `@Inherited` when applicable |
| `getDeclaredAnnotation(Tag.class)` | No | No |
| `getAnnotationsByType(Tag.class)` | **Yes** | Yes, when `@Inherited` and associated-annotation rules allow |
| `getDeclaredAnnotationsByType(Tag.class)` | **Yes** | No |
| `getAnnotation(Tags.class)` | Returns the container itself if present; does not convert to `Tag[]` | Yes, depending on container's `@Inherited` |
| `getDeclaredAnnotation(Tags.class)` | Returns the container directly if present | No |

**Tip:** code processing repeatable annotations should normally start with `getAnnotationsByType(Tag.class)` or `getDeclaredAnnotationsByType(Tag.class)`. Only code needing container-specific metadata, such as `source()`, should query `Tags.class` and call `value()`/`source()`.

### 7.3. `getAnnotations()` may surprise you

`Class.getDeclaredAnnotations()` or `getAnnotations()` returns declaration-level annotations under the "directly present / present" model. With multiple wrapped `@Tag` annotations, you may encounter **one `Tags` annotation** instead of multiple individual `Tag` objects.

Therefore, do not iterate over `getDeclaredAnnotations()` and filter with `instanceof Tag` to collect all repeatable annotations. The `ByType` APIs are designed specifically for that scenario.

### 7.4. Do not confuse declaration annotations with type-use annotations

If a repeatable annotation has `@Target(TYPE_USE)` and is placed on a **type use**, the appropriate reflection site may be `AnnotatedType`, such as `Field.getAnnotatedType()` or `Method.getAnnotatedReturnType()`, instead of only checking declaration annotations on `Field`/`Method`.

The query method must reflect the **actual annotated location**. Having `getAnnotationsByType` on `AnnotatedElement`-implementing objects does not mean every type-use annotation automatically resides on the class/field declaration. Do not treat repeatable annotations and annotation placement locations as the same concept.

## 8. `@Inherited` and repeatable annotations: inherited vs. local differ

`@Inherited` only has meaning for annotations attached to a **class declaration** as Java defines it; it does not automatically inherit annotations onto overriding methods.

For example:

```java
@Tag("base-a")
@Tag("base-b")
class BaseHandler {}

class SubHandler extends BaseHandler {}
```

If both `Tag` and `Tags` are declared `@Inherited`, then:

```java
Tag[] inherited =
        SubHandler.class.getAnnotationsByType(Tag.class);
// Two elements associated from BaseHandler per @Inherited rules.
```

However:

```java
@Tag("local")
class CustomHandler extends BaseHandler {}
```

then `CustomHandler.class.getAnnotationsByType(Tag.class)` returns the **local** annotation. It does not automatically append the superclass's two tags to the end of the list. This is an important rule: **an annotation present on a subclass does not mean lists are accumulated across the class hierarchy**.

If business logic truly needs to merge tags from multiple inheritance levels, you must explicitly write traversal and merge policies in code, rather than expecting `getAnnotationsByType` to collect from every superclass automatically.

### 8.1. `@Inherited` does not behave like method overriding

A subclass can inherit class metadata according to the `@Inherited` policy. This **does not mean** annotations on a superclass method will automatically appear on an overriding method in a subclass. Reflection on a specific method examines metadata according to the declaration you query.

### 8.2. Container and inherited metadata must be declared consistently

If you want the repeatable annotation `Tag` to exhibit inheritance behavior, the JLS requires the `Tags` container to also have `@Inherited`. Both pieces of metadata must match **when declaring the annotation types**; you cannot "enable" inheritance at the call site by casting or modifying the reflection query.

## 9. Complete Java program: repetition, container, and `value()`

Create the file **`RepeatableContainerDemo.java`**. The program compiles on JDK 17+ and uses only syntax/APIs supported since Java 8. It tests:

1. Two repeated `@Tag` annotations on a class.
2. Implicit container and `Tag[] value()` array.
3. A single `@Tag` without an implicit container.
4. An explicitly declared container with extra element `source`.
5. `@Inherited` on a class, contrasted with declaring a local tag on a subclass.
6. Multiple annotations on a method read via `getDeclaredAnnotationsByType`.

```java
import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Inherited;
import java.lang.annotation.Repeatable;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Method;

public class RepeatableContainerDemo {

    @Documented
    @Inherited
    @Retention(RetentionPolicy.RUNTIME)
    @Target({ElementType.TYPE, ElementType.METHOD})
    @Repeatable(Tags.class)
    public @interface Tag {
        String value();
        int level() default 1;
    }

    @Documented
    @Inherited
    @Retention(RetentionPolicy.RUNTIME)
    @Target({ElementType.TYPE, ElementType.METHOD})
    public @interface Tags {
        Tag[] value();
        String source() default "implicit";
    }

    @Tag("api")
    @Tag(value = "stable", level = 2)
    static class Service {
    }

    @Tag("only")
    static class Single {
    }

    @Tags(
        value = {@Tag("manual-a"), @Tag("manual-b")},
        source = "manual"
    )
    static class Explicit {
    }

    @Tag("base-a")
    @Tag("base-b")
    static class Base {
    }

    static class Child extends Base {
    }

    @Tag("local")
    static class LocalChild extends Base {
    }

    @Tag("audit")
    @Tag("billing")
    public static void execute() {
    }

    public static void main(String[] args) throws Exception {
        Tag[] serviceTags =
                Service.class.getAnnotationsByType(Tag.class);

        System.out.println("Service count: " + serviceTags.length);
        for (Tag tag : serviceTags) {
            System.out.println("Service tag: "
                    + tag.value() + "/" + tag.level());
        }

        Tags rawContainer =
                Service.class.getDeclaredAnnotation(Tags.class);
        System.out.println("Raw container count: "
                + rawContainer.value().length);
        System.out.println("Raw container source: "
                + rawContainer.source());

        System.out.println("Service direct Tag: "
                + (Service.class.getDeclaredAnnotation(Tag.class)
                        != null));

        System.out.println("Single direct Tag: "
                + (Single.class.getDeclaredAnnotation(Tag.class)
                        != null));
        System.out.println("Single direct container: "
                + (Single.class.getDeclaredAnnotation(Tags.class)
                        != null));

        Tags explicitContainer =
                Explicit.class.getDeclaredAnnotation(Tags.class);
        System.out.println("Explicit count: "
                + Explicit.class.getAnnotationsByType(Tag.class).length);
        System.out.println("Explicit source: "
                + explicitContainer.source());

        System.out.println("Inherited count: "
                + Child.class.getAnnotationsByType(Tag.class).length);
        System.out.println("Local child count: "
                + LocalChild.class.getAnnotationsByType(Tag.class).length);

        Method method = RepeatableContainerDemo.class
                .getDeclaredMethod("execute");
        System.out.println("Method count: "
                + method.getDeclaredAnnotationsByType(Tag.class).length);
        System.out.println("Method direct Tag: "
                + (method.getDeclaredAnnotation(Tag.class) != null));
    }
}
```

Compile and run:

```bash
javac RepeatableContainerDemo.java
java RepeatableContainerDemo
```

**Exact expected stdout:**

```text
Service count: 2
Service tag: api/1
Service tag: stable/2
Raw container count: 2
Raw container source: implicit
Service direct Tag: false
Single direct Tag: true
Single direct container: false
Explicit count: 2
Explicit source: manual
Inherited count: 2
Local child count: 1
Method count: 2
Method direct Tag: false
```

Stdout explanation:

- `Service` has two `@Tag` annotations, so `getAnnotationsByType` returns 2 and preserves source order `api` before `stable`. `level` defaults to 1 on the first tag and is explicitly set to 2 on the second.
- `getDeclaredAnnotation(Tags.class)` on `Service` receives the implicit container; `value().length` equals 2, and `source()` takes the default `"implicit"` since no other value was configured.
- `Service.class.getDeclaredAnnotation(Tag.class)` does not find a direct `Tag` because the two `Tag` annotations are represented indirectly through the container. Conversely, `Single` has only one `@Tag`, so the direct query succeeds and there is no implicit `Tags`.
- `Explicit` declares a `@Tags` containing two `Tag` instances and sets `source="manual"`. Reflection via `getAnnotationsByType(Tag.class)` still returns both inner annotations.
- `Child` inherits two annotations from `Base` when using `@Inherited` under class annotation rules. `LocalChild` has a local `@Tag`, so `getAnnotationsByType` does not automatically merge the two annotations from `Base`.
- `execute` has two `@Tag` annotations attached to the method. `getDeclaredAnnotationsByType` returns 2, whereas `getDeclaredAnnotation(Tag.class)` does not unwrap containers and thus returns null.

The program does not depend on the order in which reflection returns **unrelated annotation types**; it only reads annotations of the same repeatable type in the order defined by the JLS for the container.

## 10. Common compilation errors and how to fix them

### 10.1. Container has `value()` with the wrong type

Wrong:

```java
@Repeatable(Roles.class)
@interface Role {
    String name();
}

@interface Roles {
    String[] value(); // WRONG: must be Role[].
}
```

This snippet **intentionally fails to compile**. Fix:

```java
@interface Roles {
    Role[] value();
}
```

### 10.2. Container is missing `value()`

Wrong:

```java
@Repeatable(Roles.class)
@interface Role {
    String name();
}

@interface Roles {
    Role[] entries(); // WRONG: name must be value().
}
```

Even though `entries()` returns the correct `Role[]` array, it does not satisfy the container's **element name** requirement. It must be changed to `Role[] value();`.

### 10.3. Extra container element has no default

Wrong:

```java
@Repeatable(Roles.class)
@interface Role {
    String name();
}

@interface Roles {
    Role[] value();
    String owner(); // WRONG: no default.
}
```

Fix it to `String owner() default "";` or remove `owner` if unnecessary. This allows the compiler to synthesize the implicit container when `@Role` is repeated.

### 10.4. Base annotation is RUNTIME, container is only CLASS

Retention error:

```java
@Retention(RetentionPolicy.RUNTIME)
@Repeatable(Roles.class)
@interface Role {
}

@Retention(RetentionPolicy.CLASS)
@interface Roles {
    Role[] value();
}
```

Java rejects a container configuration whose retention is shorter than the repeatable annotation's retention. To read via reflection, choose `RUNTIME` for both.

### 10.5. Base has `@Inherited`, container does not

```java
@Inherited
@Repeatable(Roles.class)
@interface Role {
}

@interface Roles {
    Role[] value();
}
```

This is an invalid configuration for `Roles` to act as the container of `Role`. When `Role` declares `@Inherited`, `Roles` must also have `@Inherited`.

### 10.6. Base has `@Documented`, container does not

```java
@Documented
@Repeatable(Roles.class)
@interface Role {
}

@interface Roles {
    Role[] value();
}
```

If `Role` has `@Documented`, `Roles` must be marked `@Documented`. This error relates to annotation type declaration rules, not a missing Javadoc command.

### 10.7. Incompatible `@Target` between base and container

If `Role` can repeat on `ElementType.METHOD` while `Roles` is only allowed on an incompatible declaration kind, multiple `@Role` annotations on a method cannot be validly represented. Check the JLS rules and choose a container with compatible targets.

Usual solution: place the same `@Target({ElementType.TYPE, ElementType.METHOD})` on both `Role` and `Roles` if those are indeed the business locations to support.

### 10.8. Mixing repeated base annotations and container at the same location

Wrong:

```java
// DOES NOT COMPILE:
// @Role(name = "reader")
// @Roles({@Role(name = "writer")})
// class Mixed {}
```

Choose only multiple `@Role` annotations or only one explicit `@Roles`. Do not try to "supplement what is missing" by mixing both representation styles at the same declaration context.

### 10.9. Using `getAnnotation(Role.class)` to fetch all Roles

`getAnnotation` does not automatically unwrap indirectly contained elements when there are multiple `@Role` annotations. When the application needs all of them, you must use `getAnnotationsByType(Role.class)` or read `Roles.value()` directly if there is a reason to manipulate the container.

### 10.10. Assuming `@Repeatable` replaces `@Retention`

`@Repeatable` only enables the repetition mechanism; it does not force metadata to be retained until runtime. If reflection is needed, you still must use `@Retention(RUNTIME)` and ensure the container has retention no shorter. If retention is omitted, the default is `CLASS`.

## 11. Sustainable annotation API design

### 11.1. Prefer plural names for containers

For example:

- `@Role` / `@Roles`.
- `@Tag` / `@Tags`.
- `@Permission` / `@Permissions`.

Plural naming is a **readability convention**, not a compiler constraint. The compiler only checks `@Repeatable(Container.class)` and the conditions on the containing annotation.

### 11.2. Do not use containers to mislead business logic

Suppose the `@Permission` annotation describes access permissions. You can have multiple annotations, but you should clearly define whether the permissions are:

- An OR set (only one permission required).
- An AND set (all permissions required).
- A prioritized, ordered list.
- A rule table merged by role, tenant, or environment.

**`@Repeatable` does not provide security semantics.** It only enables repeated metadata syntax and containerization. Every authentication/authorization decision requires tested policy code or framework logic.

### 11.3. Use extra container elements intentionally

If you need `source` or `group` at the container level, consider:

- Do those elements truly share a common meaning across all tags in the array?
- Is there a sensible default value? The JLS **requires defaults** for extra elements.
- Will users need to declare the container explicitly to set extra elements?
- If information is missing, should the data live on each base annotation instead of the container?

Because repeated `@Tag` syntax does not carry container options like `source`, extra-element design should avoid fields that are mandatory in business terms yet forced by the JLS to have defaults at the container annotation level.

### 11.4. Do not assume every repeatable annotation is a class declaration annotation

`@Target` determines placement. You can have repeatable annotations for methods, fields, parameters, or type-use. Each placement corresponds to a different way of retrieving metadata via reflection or compiler APIs.

For repeated type-use annotations in generics or variable types, inspect the appropriate `AnnotatedType` API; do not assume `Class.getAnnotationsByType` covers every place where an annotation appears.

### 11.5. When is an explicit container needed?

Normally, callers only need to repeat:

```java
@Tag("first")
@Tag("second")
```

Use explicit `@Tags({...})` when:

- An API or processing tool requires a specifically configured container structure.
- You want to supply extra container elements such as `source`.
- You are interoperating with an existing annotation design that already exposed the container as part of its configuration interface.

Do not force callers to write the container manually when `@Repeatable` already meets the requirements.

## 12. Checklist before publishing a repeatable annotation

1. Clearly define the base annotation, e.g., `@interface Tag`.
2. Choose the container name, e.g., `@interface Tags`.
3. Place `@Repeatable(Tags.class)` on the base.
4. Ensure the container has **`Tag[] value();`**, with the exact name and type.
5. Ensure every other element in the container has a `default`.
6. Choose retention: if reflection is needed, both use `@Retention(RUNTIME)`.
7. Choose compatible targets between base and container per JLS; start with the same `@Target` if appropriate.
8. If the base has `@Documented`, the container must also have it.
9. If the base has `@Inherited`, the container must also have it; understand that inheritance only has relevant semantics for classes.
10. Write tests for one base annotation, two base annotations, and an explicit container.
11. Test `getAnnotationsByType` and `getDeclaredAnnotationsByType`; avoid using only `getAnnotation`.
12. If the container has extra elements, test both their default and explicit values.
13. Define business policies for ordering, duplicates, or metadata conflicts.
14. When upgrading a published annotation, test compatibility with older classes/libraries and reflection consumers.
15. Use actually supported JDK tools/compilers, without relying on framework-specific annotation syntax if this is meant to be a pure Java contract.

## 13. Summary and self-check questions

**Summary:**

- `@Repeatable(Tags.class)` declares `Tag` as repeatable, with `Tags` as the containing annotation.
- `Tags` **must** have `Tag[] value();`.
- Every other element of `Tags` must have a default value.
- Retention and target must be valid; `@Documented`/`@Inherited` on the base impose constraints on the container.
- Multiple `@Tag` annotations at the same location are represented via the container with the `value()` array in left-to-right order.
- A single `@Tag` can be directly present without an implicit container.
- `getAnnotationsByType(Tag.class)` retrieves all base annotations, including when wrapped inside a container.
- `getDeclaredAnnotationsByType(Tag.class)` reads only the element's own declaration, without inheriting from a superclass.
- `@Inherited` does not mean accumulating every annotation across the entire inheritance chain.
- The container is a metadata structure and **does not define business policies by itself**.

**Self-check:**

1. Why must `Role[] value();` belong to the `Roles` container, while `Role.value()` can be `String`?
2. If `Roles` adds `String owner();` without a `default`, how does the compiler handle the `@Repeatable(Roles.class)` declaration?
3. Why is `@Retention(CLASS)` on the container invalid if the repeatable annotation has `RUNTIME`?
4. When a class has three `@Tag` annotations, how do `getAnnotation(Tag.class)` and `getAnnotationsByType(Tag.class)` differ?
5. When a class has only one `@Tag`, does an implicit `@Tags` necessarily exist?
6. If `@Tag` has `@Inherited`, which meta-annotation does the container need? Does this make method annotations automatically inherited?
7. If you want to add `source="manual"` to the container, should you use repeated syntax or an explicit container?
8. When checking a repeatable type annotation on a method's return type, should you inspect `Method.getAnnotationsByType` or `Method.getAnnotatedReturnType()`?

## Official documentation

- Java Language Specification (Java SE 25), **`9.6.3 Repeatable Annotation Interfaces**: https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6.3
- Java Language Specification (Java SE 25), **`9.7.5 Multiple Annotations of the Same Interface**: https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.7.5
- Java SE API, **`java.lang.annotation.Repeatable`**: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Repeatable.html
- Java SE API, **`java.lang.reflect.AnnotatedElement`**: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedElement.html
