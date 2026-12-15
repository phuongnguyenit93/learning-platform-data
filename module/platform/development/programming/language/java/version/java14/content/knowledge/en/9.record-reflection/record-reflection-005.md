# Annotations Present Directly on Record Components via Reflection (Java 16+)

> This lesson explains annotations **directly on `RecordComponent`**, how to use `getDeclaredAnnotation()`/`getDeclaredAnnotations()`, and how they differ from annotations on fields, accessors, canonical constructor parameters, and type annotations (`TYPE_USE`). Records have been an **official Java feature since Java 16**; examples use JDK 17+ and do not require Java 14/15 preview flags.

## 1. A Record Component Is a Distinct Reflection Element

With the declaration:

```java
record Customer(String id, String name) {}
```

`id` and `name` are **record components** declared in the header. Java generates `private final` fields, accessors `id()`/`name()`, and the corresponding canonical constructor. However, a record component **is not identical** to a field, method, or parameter: Java provides `java.lang.reflect.RecordComponent` to represent each component separately.

Example reading component names and types (illustrative snippet placed alongside the `Customer` declaration, statements executed inside a method):

```java
Class<?> type = Customer.class;
if (type.isRecord()) {
    for (java.lang.reflect.RecordComponent c : type.getRecordComponents()) {
        System.out.println(c.getName() + ":" + c.getType().getSimpleName());
    }
}
```

Output is `id:String` then `name:String` in component declaration order. `getRecordComponents()` returns an empty array if the record has no components, and returns `null` if `Class` does not represent a record; check `type.isRecord()` before iterating.

Component annotation info is read **directly on `RecordComponent`**. If you fetch `getDeclaredField("id")` or `getAccessor()`, you are reading annotations of **two other declarations** and may get different results.

## 2. Defining an Annotation Directly for a Record Component

For an annotation in a record header to be recognized by Reflection **directly on the component**, the annotation type needs target `ElementType.RECORD_COMPONENT`. To be queryable at runtime, the annotation needs `@Retention(RetentionPolicy.RUNTIME)`.

```java
import java.lang.annotation.*;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.RECORD_COMPONENT)
@interface ColumnName {
    String value();
}

record Person(@ColumnName("person_id") String id, String displayName) {}
```

Here `@ColumnName("person_id")` applies directly to component `id`, not to `displayName`. Because the target is only `RECORD_COMPONENT`, this annotation **is not automatically attached** to field `id`, accessor `id()`, or parameter `id` of the canonical constructor.

Reading the annotation directly (place statements in a method where `Person` and `ColumnName` are defined):

```java
java.lang.reflect.RecordComponent id = Person.class.getRecordComponents()[0];
ColumnName annotation = id.getDeclaredAnnotation(ColumnName.class);
System.out.println(id.getName());                    // id
System.out.println(annotation.value());              // person_id
System.out.println(id.isAnnotationPresent(ColumnName.class)); // true
```

`getDeclaredAnnotation()` returns the annotation object of that exact type or `null` if absent, so general-purpose code should check `null` before calling `value()`. Reading metadata does not require creating a `new Person(...)` instance.

### `@Target` and `@Retention` Are Two Independent Conditions

| Annotation placed on header component | Directly readable via `RecordComponent.getDeclaredAnnotation(...)`? |
|---|---|
| `@Target(RECORD_COMPONENT)` and `@Retention(RUNTIME)` | **Yes**, if the annotation is declared on the component |
| `@Target(RECORD_COMPONENT)` and `@Retention(CLASS)` | No, runtime Reflection does not return it |
| `@Target(RECORD_COMPONENT)` and `@Retention(SOURCE)` | No, exists only during source compilation |
| `@Target(FIELD)` and `@Retention(RUNTIME)` | Not on `RecordComponent`; the annotation can propagate to the implicit field |
| `@Target(METHOD)` and `@Retention(RUNTIME)` | Not on `RecordComponent`; can appear on the implicit accessor |
| `@Target(PARAMETER)` and `@Retention(RUNTIME)` | Not on `RecordComponent`; can appear on the generated canonical constructor parameter |
| `@Target(TYPE_USE)` and `@Retention(RUNTIME)` | Not as a component declaration annotation; read via `getAnnotatedType()` |
| `@Target({RECORD_COMPONENT, FIELD, METHOD, PARAMETER})` and `@Retention(RUNTIME)` | Yes directly on the component **and** can propagate to eligible declarations |

If `@Retention` is omitted, the default is `RetentionPolicy.CLASS`, so even though the source code contains the annotation, `RecordComponent.getAnnotation()` still will not find it at runtime. When designing a reflection-based metadata library, specify which annotations have `RUNTIME` retention and which targets they use.

## 3. APIs for Reading Direct Annotations

`RecordComponent` implements `java.lang.reflect.AnnotatedElement`. Key APIs:

| API | Meaning |
|---|---|
| `getDeclaredAnnotation(A.class)` | Gets annotation `A` declared **directly** on the component; returns `null` if absent |
| `getDeclaredAnnotations()` | Returns array of directly declared annotations; empty array if none |
| `getAnnotation(A.class)` | Gets annotation `A` present on the element; for record components, there is no annotation inheritance from a superclass component |
| `getAnnotations()` | Gets present annotations; for a normal record component, this set corresponds to the direct annotations |
| `isAnnotationPresent(A.class)` | Checks whether annotation `A` is present, useful for marker annotations |
| `getDeclaredAnnotationsByType(A.class)` | Gets all annotations of type `A` (including indirectly contained ones when `A` is `@Repeatable`) |
| `getAnnotationsByType(A.class)` | Variant for present annotations of the same type, convenient for repeatable annotations |

Other metadata APIs commonly used alongside these are `getName()`, `getType()`, `getGenericType()`, `getAnnotatedType()`, `getAccessor()`, and `getDeclaringRecord()`. `getGenericType()` is useful when a component has `List<String>`; `getType()` only gives raw class `List.class`. `getAnnotatedType()` is for **type-use** annotations, which have a different meaning from component declaration annotations.

Do not look up annotations by string-matching `toString()` on `RecordComponent`; use typed APIs like `getDeclaredAnnotation(MyTag.class)` to get the exact return type. To list all annotation kinds, use `for (Annotation a : c.getDeclaredAnnotations())` and `a.annotationType()`.

**Do not rely on `@Inherited` for record components:** Java's `@Inherited` mechanism mainly applies to class annotations. A record class cannot extend another record to inherit components; annotations on a class, field, or accessor do not become direct component annotations simply by sharing a name.

## 4. Why Can an Annotation in the Header Appear on a Field, Method, and Parameter?

The JLS specifies that annotations written in a record header can be **propagated** to related members when the annotation type has matching targets. This process is independent of whether the annotation is directly on `RecordComponent`.

| Target in `@Target(...)` | Reflection object that can receive the annotation | Special condition |
|---|---|---|
| `RECORD_COMPONENT` | `RecordComponent` | Has `RUNTIME` to be read at runtime |
| `FIELD` | `Class.getDeclaredField(componentName)` | Java-generated component field |
| `METHOD` | `RecordComponent.getAccessor()` | Propagates only to an **implicit accessor**, not to a hand-written accessor |
| `PARAMETER` | `Constructor.getParameters()[index]` | Parameter of an implicit canonical constructor or compact constructor; does not propagate to parameters of an explicitly written normal canonical constructor |
| `TYPE_USE` | `RecordComponent.getAnnotatedType()` | Annotates the used type; not a declaration annotation |

For example, a `@Target(FIELD)` annotation can be placed in the record header so the implicit field receives it, yet `RecordComponent.getDeclaredAnnotations()` will not see it. A `@Target(METHOD)` annotation can propagate to an implicit `code()` accessor; if you write the accessor yourself, this propagation does not happen automatically.

### Case of an Explicit Accessor

Suppose annotation `@Tracked` has `@Target({RECORD_COMPONENT, METHOD})` and `@Retention(RUNTIME)`:

```java
record ExplicitAccessor(@Tracked String code) {
    public String code() { return code; }
}
```

`RecordComponent.getDeclaredAnnotation(Tracked.class)` still finds `@Tracked`, but `getAccessor().getDeclaredAnnotation(Tracked.class)` returns `null` because the accessor was explicitly declared. To put the annotation on the accessor, write it directly if the annotation allows the `METHOD` target:

```java
record ExplicitAccessor(@Tracked String code) {
    @Tracked
    public String code() { return code; }
}
```

The two snippets above are **two alternative versions** of the same record; do not place both side-by-side in the same program.

### Case of an Explicit Canonical Constructor

With `@Tracked` having both `RECORD_COMPONENT` and `PARAMETER` targets:

```java
record ExplicitCanonical(@Tracked String code) {
    ExplicitCanonical(String code) { this.code = code; }
}
```

The author-declared `String code` parameter **does not automatically receive** `@Tracked` from the header; to give the parameter the annotation, write `ExplicitCanonical(@Tracked String code)` if the `PARAMETER` target is permitted. With a **compact canonical constructor** `ExplicitCanonical { ... }`, the parameter list is generated implicitly, so component annotations targeting `PARAMETER` are propagated to that parameter. Do not confuse these two cases.

## 5. `TYPE_USE` Annotations Require `getAnnotatedType()`

An annotation with `@Target(ElementType.TYPE_USE)` describes the **component's type**, not necessarily the component declaration itself. If you only read `getDeclaredAnnotations()`, you may miss type-use information.

```java
import java.lang.annotation.*;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface TypeFlag {}

record Note(@TypeFlag String text) {}
```

In the Reflection query method:

```java
java.lang.reflect.RecordComponent c = Note.class.getRecordComponents()[0];
System.out.println(c.isAnnotationPresent(TypeFlag.class)); // false
System.out.println(c.getAnnotatedType().isAnnotationPresent(TypeFlag.class)); // true
```

For generic types such as `List<@TypeFlag String>`, the annotation sits on the inner type argument inside `AnnotatedParameterizedType`. `RecordComponent.getGenericType()` gives the generic type, while `getAnnotatedType()` opens access to the type's annotation structure. Do not assume `TYPE_USE` is always a direct declaration annotation.

## 6. Complete Java 17+ Example: Comparing Annotation Locations

Create **`RecordAnnotationCheck.java`** below. The program displays annotations directly on the component, annotations propagated to fields, accessors, parameters, and type-use positions, while comparing implicitly generated members with explicitly declared ones.

```java
import java.lang.annotation.*;
import java.lang.reflect.*;

public class RecordAnnotationCheck {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.RECORD_COMPONENT)
    public @interface Label { String value(); }

    @Retention(RetentionPolicy.RUNTIME)
    @Target({ElementType.RECORD_COMPONENT, ElementType.FIELD,
             ElementType.METHOD, ElementType.PARAMETER})
    public @interface Tracked {}

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.FIELD)
    public @interface FieldOnly {}

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE_USE)
    public @interface TypeFlag {}

    public record User(
        @Label("identifier") @Tracked @FieldOnly @TypeFlag String id,
        String role
    ) {}

    public record Custom(@Tracked String code) {
        @Override public String code() { return code; }
    }

    public record Explicit(@Tracked String code) {
        public Explicit(String code) { this.code = code; }
    }

    public record Compact(@Tracked String code) {
        public Compact { code = code.strip(); }
    }

    public static void main(String[] args) throws Exception {
        RecordComponent c = User.class.getRecordComponents()[0];
        System.out.println("record=" + User.class.isRecord());
        System.out.println("name=" + c.getName());
        System.out.println("label=" + c.getAnnotation(Label.class).value());
        System.out.println("componentTracked=" +
            c.isAnnotationPresent(Tracked.class));
        System.out.println("componentFieldOnly=" +
            c.isAnnotationPresent(FieldOnly.class));
        System.out.println("fieldOnlyOnField=" +
            User.class.getDeclaredField("id").isAnnotationPresent(FieldOnly.class));
        System.out.println("trackedOnAccessor=" +
            c.getAccessor().isAnnotationPresent(Tracked.class));
        System.out.println("trackedOnParameter=" +
            User.class.getDeclaredConstructor(String.class, String.class)
                .getParameters()[0].isAnnotationPresent(Tracked.class));
        System.out.println("typeFlagOnType=" +
            c.getAnnotatedType().isAnnotationPresent(TypeFlag.class));
        System.out.println("typeFlagOnComponent=" +
            c.isAnnotationPresent(TypeFlag.class));

        RecordComponent custom = Custom.class.getRecordComponents()[0];
        System.out.println("customComponent=" +
            custom.isAnnotationPresent(Tracked.class));
        System.out.println("customAccessor=" +
            custom.getAccessor().isAnnotationPresent(Tracked.class));
        System.out.println("explicitParameter=" +
            Explicit.class.getDeclaredConstructor(String.class)
                .getParameters()[0].isAnnotationPresent(Tracked.class));
        System.out.println("compactParameter=" +
            Compact.class.getDeclaredConstructor(String.class)
                .getParameters()[0].isAnnotationPresent(Tracked.class));
    }
}
```

Compile and run with JDK 17+:

```bash
javac -encoding UTF-8 RecordAnnotationCheck.java
java RecordAnnotationCheck
```

**Exact stdout** (confirmed with equivalent code on OpenJDK 24):

```text
record=true
name=id
label=identifier
componentTracked=true
componentFieldOnly=false
fieldOnlyOnField=true
trackedOnAccessor=true
trackedOnParameter=true
typeFlagOnType=true
typeFlagOnComponent=false
customComponent=true
customAccessor=false
explicitParameter=false
compactParameter=true
```

Explanation:

- `Label` has only the `RECORD_COMPONENT` target, so it is found on the component and yields `identifier`.
- `Tracked` has multiple targets, so it is on the component and also attached to the **implicitly generated** accessor and parameter.
- `FieldOnly` is propagated only to field `id`, not as a direct annotation of `RecordComponent`.
- `TypeFlag` belongs only to `TYPE_USE` and must be read via `getAnnotatedType()`.
- `Custom` has a hand-written accessor, so the accessor does not automatically receive `Tracked`, even though the component still has it.
- `Explicit` has a hand-written normal canonical constructor, so the parameter does not automatically receive `Tracked`.
- `Compact` has a compiler-generated parameter, so annotations targeting `PARAMETER` are propagated to it.

## 7. Repeatable Annotations: Use `getDeclaredAnnotationsByType()`

For an annotation marked `@Repeatable`, to read all values of the same type on a component, use `getDeclaredAnnotationsByType()` instead of calling only `getDeclaredAnnotation()`.

```java
import java.lang.annotation.*;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.RECORD_COMPONENT)
@Repeatable(Tags.class)
@interface Tag { String value(); }

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.RECORD_COMPONENT)
@interface Tags { Tag[] value(); }

record Asset(@Tag("index") @Tag("public") String code) {}

// Place the following statements inside a method:
Tag[] tags = Asset.class.getRecordComponents()[0]
    .getDeclaredAnnotationsByType(Tag.class);
System.out.println(tags.length); // 2
```

The snippet above illustrates repeatable declaration syntax with an appropriate container. `@Tag` and container `@Tags` both have target `RECORD_COMPONENT` and `RUNTIME` retention. When processing a non-repeatable annotation type, `getDeclaredAnnotation()` remains the most direct choice.

## 8. Applying Metadata and Common Mistakes

**Application:** a mapping library can put `@ColumnName("person_id")` on a record component, iterate `clazz.getRecordComponents()`, read name, type, and annotations, and build mapping configuration. This approach only works if the library's contract actually reads annotations from `RecordComponent`; another library might read fields or accessors, yielding different results.

**Annotations do not enforce validation automatically.** Writing `@NotBlank` or `@Required` on a component only stores metadata per its target/retention. A framework must run a validator, or invariants must be checked directly in the canonical constructor. Never use a marker annotation as a substitute for authorization or input validation.

| Mistake | Cause | Fix |
|---|---|---|
| Annotation is in the header, yet `getDeclaredAnnotation` is `null` | Target lacks `RECORD_COMPONENT` or retention is not `RUNTIME` | Check annotation definition; read the right Reflection object if target is `FIELD`/`METHOD`/`PARAMETER`/`TYPE_USE` |
| `@Target(FIELD)` does not appear in `RecordComponent.getAnnotations()` | The annotation propagated to the implicit field | Use `getDeclaredField(name)` or add target `RECORD_COMPONENT` if modifying the annotation is allowed |
| `@Target(METHOD)` does not appear on a hand-written accessor | Propagation applies only to implicit accessors | Place the annotation on the explicit accessor |
| `@Target(PARAMETER)` is missing on an explicit normal canonical constructor | Explicitly declared parameters have their own annotations | Place the annotation on that parameter or use an implicit/compact canonical constructor if appropriate |
| `TYPE_USE` is treated as a component annotation | Two distinct metadata kinds | Use `getAnnotatedType()` |
| Calling `getRecordComponents()` on a regular class and iterating | API returns `null` for non-record classes | Check `isRecord()` before iterating |
| Using `getDeclaredAnnotation(A.class)` to fetch all repeatable annotations | Annotations may be inside a repeatable container | Use `getDeclaredAnnotationsByType(A.class)` |
| Expecting validation to run automatically because of an annotation | Annotations are metadata only | Integrate a validator or constructor checks |

## 9. Completion Checklist

1. Use `Class.isRecord()` to verify the right object and `Class.getRecordComponents()` to retrieve components.
2. Want an annotation **directly** on the component? Check `@Target(ElementType.RECORD_COMPONENT)`.
3. Want to read annotations via Reflection at runtime? Check `@Retention(RetentionPolicy.RUNTIME)`.
4. Know when to use `getDeclaredAnnotation`, `getDeclaredAnnotations`, `isAnnotationPresent`, and `getDeclaredAnnotationsByType`.
5. Distinguish `RecordComponent`, `Field`, `Method`, `Parameter`, and `AnnotatedType`; do not infer results on one object from another.
6. Check whether accessors and the canonical constructor are implicitly generated, compact, or explicitly declared; this affects propagation.
7. If a component is generic or uses type-use annotations, read `getGenericType()`/`getAnnotatedType()` appropriately.
8. Test both present and absent annotations, repeatable annotations, and non-record class branches.
9. Use official Java 16+, preferring JDK 17+ for learning examples; no Java 14/15 preview flags are needed.

## Official References

- Java Language Specification, §8.10.1 *Record Components*: https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10.1
- Java Language Specification, §8.10.3 *Record Members*: https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10.3
- Java Language Specification, §8.10.4 *Record Constructor Declarations*: https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10.4
- Java SE 25 API, `RecordComponent`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/RecordComponent.html
- Java SE 17 API, `ElementType.RECORD_COMPONENT`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/annotation/ElementType.html#RECORD_COMPONENT
- Java SE 17 API, `AnnotatedElement`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/AnnotatedElement.html
