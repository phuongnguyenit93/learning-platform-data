# Annotations on Records, Components, and Component Types

## 1. Three Easily Confused Places When Using Annotations with Records

A record describes data using **components** declared in its header. For example:

```java
record Customer(String id, String name) {}
```

A record can carry annotations in positions with different meanings:

1. **On the record class itself**: an annotation describing the `Customer` type, similar to an annotation on a regular class.
2. **On a component declaration** (record component): an annotation attached to the `id` or `name` component in the record header; it may be retained on the component and/or propagated to the field, accessor, and constructor parameter depending on `@Target`.
3. **On a component's data type** (type use): an annotation describing the type usage `String`, `List<...>`, a generic type argument, or an array type. This is where `ElementType.TYPE_USE` applies.

The key principle is: **an annotation placed before a type in a record header can serve multiple contexts**, yet not every annotation automatically appears in all related places. Applicability is governed by `@Target`; whether it can be read via reflection is governed by `@Retention` and by calling the right reflection API.

**Version scope:** Records were a preview feature in Java 14 and became standardized in Java 16. This lesson uses **stable record syntax and Java 17+ APIs**, focusing on annotation rules that still apply in modern Java; no preview flag or legacy preview syntax is needed.

## 2. `@Target` Determines Where an Annotation Applies

`@Target` is an annotation used to declare the program locations where an annotation type is allowed to appear. The values directly relevant to records are:

| `ElementType` | Where it applies | Meaning for a record |
| --- | --- | --- |
| `TYPE` | Class, interface, and corresponding type declarations | Annotates the **record class**, e.g., `@DomainModel record Order(...) {}` |
| `RECORD_COMPONENT` | Component in a record header | Read directly from `RecordComponent` via reflection, if retained at runtime |
| `FIELD` | Data field | An annotation on a component may propagate to the **implicitly generated `private final` field** |
| `METHOD` | Method declaration | An annotation on a component may propagate to the **implicitly generated accessor**, e.g., `code()` |
| `PARAMETER` | Method/constructor parameter | An annotation on a component may propagate to the **derived canonical constructor parameter** |
| `TYPE_USE` | A type-use location | Annotation attached to the **component type**, parameter type, return type, generic type argument, etc. |
| `TYPE_PARAMETER` | Generic type parameter declaration | Used when annotating a type parameter, such as `<@Tag T>`; distinct from `TYPE_USE` on a component's type |

The two most important entries in this lesson are **`RECORD_COMPONENT` and `TYPE_USE`**:

- `RECORD_COMPONENT` marks the **declared component**, such as the component named `id`. It is not synonymous with `FIELD`, `METHOD`, or `PARAMETER`.
- `TYPE_USE` marks **a type being used**. For example, in `record Box(List<@TypeMark String> names) {}`, `@TypeMark` attaches to the `String` type inside the generic type argument; it is not an annotation on the `names` component declaration itself.

For an annotation placed before `String`, such as `@A String name`, `@Target` determines whether that annotation is a component declaration annotation, a type-use annotation, or can be propagated to related members. An annotation type can also specify **multiple targets** in `@Target({ ... })`.

### Example of Declaring Annotation Types

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface DomainModel {}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.RECORD_COMPONENT)
@interface ComponentMark {}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface TypeMark {}

@DomainModel
record Customer(
    @ComponentMark @TypeMark String id,
    String name
) {}
```

This snippet illustrates declaring annotations with explicit targets. `@DomainModel` attaches to the **`Customer` class**; `@ComponentMark` attaches to the `id` component; `@TypeMark` attaches to the **`String` type of `id`**. Annotations create **metadata** only; by themselves they do not validate data, forbid `null`, or execute business logic.

## 3. Where Do Annotations on a Component Propagate?

Each record component corresponds to several other Java constructs:

- An implicitly generated **`private final` field** to store the value.
- An **accessor** with the same name as the component, such as `id()`, implicitly generated if not declared explicitly.
- A **canonical constructor parameter**, derived from the record header when using an implicit canonical constructor or a compact constructor.

The JLS specifies annotation propagation from the record header based on **the contexts to which the annotation type is applicable**:

| Annotation on a component with `@Target` | Where can it appear? | Appropriate way to observe it |
| --- | --- | --- |
| `RECORD_COMPONENT` only | On the record component itself | `RecordComponent.getAnnotation(...)` |
| `FIELD` only | On the implicitly generated component field | `Class.getDeclaredField(...).getAnnotation(...)` |
| `METHOD` only | On the **implicitly generated accessor** | `Method.getAnnotation(...)` |
| `PARAMETER` only | On the **derived parameter** of the canonical constructor | `Parameter.getAnnotation(...)` |
| `TYPE_USE` only | On the corresponding type-use sites | `getAnnotatedType()`, `getAnnotatedReturnType()`, `Parameter.getAnnotatedType()` |
| Multiple targets, e.g. `{RECORD_COMPONENT, FIELD, METHOD, PARAMETER}` | May be present at each corresponding site | Inspect each corresponding reflection object |

**"Propagating" does not mean removing the annotation from the original place.** With `@Target({RECORD_COMPONENT, FIELD})`, the annotation can exist on the record component and also be propagated to the field. If an annotation type allows only `FIELD`, do not expect `RecordComponent.getAnnotation(...)` to return that annotation.

Automatic propagation also **does not always occur for developer-declared members**: explicitly declared accessors and explicitly declared canonical constructor parameters have separate rules, explained in Section 6.

### Quick Illustration: A Multi-Target Annotation

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target({
    ElementType.RECORD_COMPONENT,
    ElementType.FIELD,
    ElementType.METHOD,
    ElementType.PARAMETER
})
@interface AuditMark {}

record Account(@AuditMark String code) {}
```

In this example, `@AuditMark` is written once on the `code` component declaration. With an **implicit accessor and implicit canonical constructor**, the applicable annotation will be present on the record component, field, accessor, and constructor parameter. This propagation supports tools reading metadata from different places, though `@AuditMark` itself still performs no validation or logging automatically.

## 4. `TYPE_USE`: Annotations on Component Types and Nested Types

An annotation with `@Target(TYPE_USE)` describes a **type-use location**, not directly a record component declaration annotation. Example:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.List;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface CheckedType {}

record Batch(
    @CheckedType String label,
    List<@CheckedType String> names
) {}
```

- `@CheckedType String label`: annotates the `String` type used to declare the `label` component.
- `List<@CheckedType String> names`: annotates the **`String` type argument inside `List`**, not the entire `List` type and not the `names` component declaration.
- You can also write `@CheckedType List<...>` if you genuinely want to annotate the **`List` type**; that is a different location.

When reading annotated type metadata:

- `RecordComponent.getAnnotatedType()` returns an `AnnotatedType` describing the declared type of the component.
- For generic types, you can inspect the type arguments via `AnnotatedParameterizedType.getAnnotatedActualTypeArguments()`.
- For fields: `Field.getAnnotatedType()`.
- For accessors: `Method.getAnnotatedReturnType()`.
- For constructor parameters: `Parameter.getAnnotatedType()`.

**Key distinction:** `component.getAnnotation(CheckedType.class)` looks for an annotation **on the component declaration**, whereas `component.getAnnotatedType().getAnnotation(CheckedType.class)` looks for an annotation **on the component's type**. If `CheckedType` targets only `TYPE_USE`, the first call is not the right way to read it. Reflection sees the annotation when `@Retention(RUNTIME)` is used and the metadata location actually carries the annotation.

## 5. Complete Java 17+ Example: Inspecting Each Position via Reflection

Save the following into **`RecordAnnotationsDemo.java`**. Each annotation has a single target so it is easy to distinguish where it appears.

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.Parameter;
import java.lang.reflect.RecordComponent;

public class RecordAnnotationsDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE)
    @interface OnRecord {}

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.RECORD_COMPONENT)
    @interface OnComponent {}

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.FIELD)
    @interface OnField {}

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface OnAccessor {}

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.PARAMETER)
    @interface OnParameter {}

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE_USE)
    @interface OnTypeUse {}

    @OnRecord
    record Product(
        @OnComponent @OnField @OnAccessor
        @OnParameter @OnTypeUse String code,
        int quantity
    ) {}

    public static void main(String[] args)
            throws ReflectiveOperationException {

        Class<Product> type = Product.class;
        RecordComponent component = type.getRecordComponents()[0];
        Field field = type.getDeclaredField("code");
        Method accessor = type.getDeclaredMethod("code");

        Constructor<Product> ctor = type.getDeclaredConstructor(
                String.class, int.class);
        Parameter parameter = ctor.getParameters()[0];

        System.out.println("record=" +
                type.isAnnotationPresent(OnRecord.class));
        System.out.println("component=" +
                component.isAnnotationPresent(OnComponent.class));
        System.out.println("field=" +
                field.isAnnotationPresent(OnField.class));
        System.out.println("accessor=" +
                accessor.isAnnotationPresent(OnAccessor.class));
        System.out.println("parameter=" +
                parameter.isAnnotationPresent(OnParameter.class));

        System.out.println("componentType=" +
                component.getAnnotatedType()
                        .isAnnotationPresent(OnTypeUse.class));
        System.out.println("fieldType=" +
                field.getAnnotatedType()
                        .isAnnotationPresent(OnTypeUse.class));
        System.out.println("accessorReturnType=" +
                accessor.getAnnotatedReturnType()
                        .isAnnotationPresent(OnTypeUse.class));
        System.out.println("parameterType=" +
                parameter.getAnnotatedType()
                        .isAnnotationPresent(OnTypeUse.class));

        System.out.println("typeUseAsComponentDeclaration=" +
                component.isAnnotationPresent(OnTypeUse.class));
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac --release 17 RecordAnnotationsDemo.java
java RecordAnnotationsDemo
```

Output:

```text
record=true
component=true
field=true
accessor=true
parameter=true
componentType=true
fieldType=true
accessorReturnType=true
parameterType=true
typeUseAsComponentDeclaration=false
```

Explanation based on the output:

1. `@OnRecord` targets `TYPE`, so it is found on `Product.class` itself.
2. `@OnComponent` targets `RECORD_COMPONENT`, so it appears when inspecting `Product.class.getRecordComponents()[0]`.
3. `@OnField` targets `FIELD`, so it appears on the `code` field generated by the record.
4. `@OnAccessor` targets `METHOD`, so it appears on the **implicitly generated** `code()` accessor.
5. `@OnParameter` targets `PARAMETER`, so it appears on the `code` parameter of the **implicitly generated** canonical constructor.
6. `@OnTypeUse` targets `TYPE_USE`, so metadata for the **`String` type** is present via `AnnotatedType` on the component, field, accessor return type, and derived parameter type.
7. `typeUseAsComponentDeclaration=false` reminds us that a `TYPE_USE`-only annotation is **not** a `RECORD_COMPONENT` declaration annotation.

The example intentionally uses `@Retention(RUNTIME)` so reflection can read it. If an annotation has a different retention policy, how it is compiled, stored in bytecode, or inspected at runtime will differ.

## 6. Two Important Exceptions When Writing Accessors or Constructors Manually

### 6.1. Explicitly Declared Accessors Do Not Automatically Inherit Annotations from Components

For a simple record, Java automatically generates the accessor and propagates applicable `METHOD` or `TYPE_USE` annotations. However, **when you declare an accessor manually**, annotations on the component are **not automatically copied onto the explicit method declaration**:

```java
import java.lang.annotation.*;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface ReadMark {}

record User(@ReadMark String name) {
    public String name() {
        return name;
    }
}
```

This is a valid Java example; `@ReadMark` is written in the header while the `name()` accessor is declared by the author. Calling `User.class.getDeclaredMethod("name").isAnnotationPresent(ReadMark.class)` returns **`false`**. If a library actually reads annotations from the **accessor**, you need to declare the annotation on that method, for example:

```java
record User(@ReadMark String name) {
    @ReadMark
    public String name() {
        return name;
    }
}
```

These two examples are **two alternative versions of the same record**, not placed simultaneously in one file. They illustrate why you should check which metadata location a framework reads. The `@ReadMark` annotation on the record component remains at its original place in source code; because it only targets `METHOD`, it does not automatically become a `RECORD_COMPONENT` annotation.

### 6.2. Explicitly Declared Canonical Constructor Parameters

With an **implicit canonical constructor** or a **compact constructor**, parameters are derived from the record header and receive applicable `PARAMETER`/`TYPE_USE` annotations. Example:

```java
import java.lang.annotation.*;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.PARAMETER)
@interface InputMark {}

record Name(@InputMark String value) {
    Name {
        if (value == null) {
            throw new IllegalArgumentException("value is null");
        }
    }
}
```

The compact constructor `Name { ... }` does not redeclare the parameter list, so parameter information is derived from the component. When declaring a **normal canonical constructor** with an explicit parameter list, the annotations on those parameters must be managed **directly on the explicit parameter declarations**; Java does not automatically copy `PARAMETER` annotations from the header:

```java
record Name(@InputMark String value) {
    Name(String value) {
        this.value = value;
    }
}
```

This is an **alternative** version of `Name` from above. If you want `InputMark` to appear on this constructor parameter, write `Name(@InputMark String value) { this.value = value; }`. Do not assume that annotating the component automatically puts the annotation on every manually written constructor.

**Note:** When writing custom accessors/constructors, you must still satisfy valid record rules (signature, accessibility, canonical constructor parameter order/types, field initialization, etc.). This section analyzes only the effect **on annotations**.

## 7. `@Retention` and Querying Metadata

`@Target` specifies **where** an annotation can be placed, whereas `@Retention` specifies **how long** the annotation is retained:

| `RetentionPolicy` | Meaning | Standard Java Reflection |
| --- | --- | --- |
| `SOURCE` | Exists only in source code; source-processing tools can use it at compile time | Not readable at runtime |
| `CLASS` | Stored in the `.class` file, not required to be exposed by the JVM via reflection | Do not use `getAnnotation` expecting to find it at runtime |
| `RUNTIME` | Stored and exposed to reflection when valid at the corresponding element | Readable via `Class`, `RecordComponent`, `Field`, `Method`, `Parameter`, `AnnotatedType` |

If `@Retention` is omitted, the default policy is `CLASS`, **not `RUNTIME`**. Thus an annotation "written in source code" may still be absent when calling `getAnnotation` at runtime. A compile-time annotation processor can use `SOURCE` or `CLASS` by design; that does not make the annotation wrong.

Example:

```java
import java.lang.annotation.*;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.RECORD_COMPONENT)
@interface Label {
    String value();
}

record Person(@Label("Display name") String name) {}
```

`Person.class.getRecordComponents()[0].getAnnotation(Label.class).value()` can return `"Display name"` because the annotation is both allowed on `RECORD_COMPONENT` and retained at `RUNTIME`. The annotation does not automatically modify or validate `name`.

## 8. Distinguishing Reflection Across Metadata Layers

When reading record annotations, clarify what you are asking before calling an API:

- **"What annotations does the record type have?"** → `Product.class.getAnnotations()` or `getAnnotation(...)`.
- **"What declaration annotations does component `code` have?"** → `Product.class.getRecordComponents()`, pick the matching `RecordComponent`, and call `getAnnotation(...)`.
- **"What annotations does field `code` have?"** → `Product.class.getDeclaredField("code")`.
- **"What annotations does accessor `code()` have?"** → `RecordComponent.getAccessor()` or `Class.getDeclaredMethod("code")`.
- **"What annotations does the canonical constructor parameter have?"** → `getDeclaredConstructor(...)` then `getParameters()`.
- **"How is the type of `code` annotated?"** → `RecordComponent.getAnnotatedType()`; for generics, inspect `AnnotatedParameterizedType` and its type arguments.
- **"What `TYPE_USE` annotations are on the accessor return type or constructor parameter type?"** → `Method.getAnnotatedReturnType()` or `Parameter.getAnnotatedType()`.

Do not confuse `RecordComponent.getType()` (returns the `Class<?>` of the type) with `getAnnotatedType()` (returns annotation metadata on the type use). For generics, `getGenericType()` provides general type information while `getAnnotatedType()` lets you drill into type annotations. Also, calling `getRecordComponents()` on a **non-record class** returns `null`; check `Class.isRecord()` when handling arbitrary input types.

## 9. Practical Applications and Common Pitfalls

### Suitable Use Cases

- **Data mapping / serialization**: a library might mark a logical field name on `RECORD_COMPONENT`, `FIELD`, or `METHOD`. Read the library's contract to see which locations and retention policy it supports.
- **Data constraints / validation**: libraries may rely on annotations placed on `FIELD`, `METHOD`, `PARAMETER`, or `TYPE_USE`, though enforcement is behavior provided by the **specific library**, not by Java itself.
- **Code generation or static analysis tools**: may process `SOURCE`/`CLASS` annotations during compilation and do not necessarily require `RUNTIME`.
- **Generic type analysis and null-safety**: `TYPE_USE` annotations can describe types inside `List<...>`, yet Java does not automatically treat an arbitrary annotation as "non-null" without a supporting analyzer or runtime tool.

### Troubleshooting Table

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `RecordComponent.getAnnotation(...)` is `null` | Annotation targets only `FIELD`/`METHOD`/`PARAMETER`/`TYPE_USE`, not `RECORD_COMPONENT` | Query the location where the annotation actually applies or add the target if appropriate |
| Annotation missing on accessor after writing `public String name()` | Explicit accessor does not receive copied annotations from the component | Place the annotation directly on the accessor or leave the accessor implicit |
| Annotation missing on normal canonical constructor parameter | Parameter is explicitly declared by the author | Annotate the parameter directly in the constructor |
| Annotation is in source code but missing via reflection | Retention policy is `SOURCE`/`CLASS` | Use `RUNTIME` when runtime reflection is genuinely needed |
| `TYPE_USE` annotation not found via `getAnnotation` on record component | Querying the declaration instead of the type use | Use `getAnnotatedType()`, traversing generic structure if needed |
| Placing `@Target(TYPE)` on a component parameter | `TYPE` is for type declarations, not components | Use `RECORD_COMPONENT`, `TYPE_USE`, or another appropriately scoped target |
| Assuming `@Label` automatically validates names/constraints | Annotations are metadata only | Implement validation in the constructor or use an annotation-processing tool |
| A framework ignores a record's annotation | The framework scans another element, e.g., field instead of component | Check framework documentation for record support, targets, and retention |

Effective verification workflow: decide **which program element the annotation is meant to describe**, pick the right `@Target`, pick `@Retention` matching when it is read, and write a reflection test checking the **exact location** the tool inspects. This avoids guessing that "an annotation on a record appears everywhere".

## 10. Self-Practice Exercises with Answers

**Question 1.** If `@Target(RECORD_COMPONENT)` and `@Retention(RUNTIME)` are set, does the annotation on `record R(@Tag String x) {}` automatically appear on `R.class.getDeclaredField("x")`? **No** under the `FIELD` target, because the annotation applies only to `RECORD_COMPONENT`. Read it via `getRecordComponents()`.

**Question 2.** If `@Target(FIELD)` is placed on a record component, does the annotation appear in `RecordComponent.getAnnotation(...)`? **No**, unless the annotation type also permits `RECORD_COMPONENT` and has the appropriate retention policy. With `FIELD`, it applies to the implicitly generated field.

**Question 3.** What does `List<@CheckedType String>` annotate? **The `String` type argument**, not the record component or the entire `List`.

**Question 4.** Why does `@Retention(CLASS)` not appear via `RecordComponent.getAnnotation(...)` at runtime? **Because it is not guaranteed to be exposed to runtime reflection**. For runtime queries, `RUNTIME` and the right target are required.

**Question 5.** Does an explicitly written accessor automatically receive `@Target(METHOD)` from the record header? **No**. Annotate the method directly if a library needs to read it at `METHOD`.

**Question 6.** What is the difference between a compact constructor and an explicit normal canonical constructor with respect to `PARAMETER` annotations? **Compact constructors** use derived parameters; **normal constructors declare parameters explicitly**, so you must annotate those parameters directly as needed.

**Question 7.** Does seeing `@Target(TYPE_USE)` on `@Tag String id` mean `id` cannot be `null`? **No**. That is metadata attached to the type; enforcing any constraint depends on a library, static analyzer, or explicit validation code.

## 11. Takeaways and Official Sources

To use annotations accurately on records, always separate three questions: **does the annotation belong to the record class, to the component declaration, or to the type use?** Next: **is the annotation allowed to propagate to the field/accessor/parameter?** Finally: **when and where does the tool read the metadata?**

- `@Target` determines valid placement and where an annotation can propagate.
- `@Retention` determines whether it can be read at runtime via reflection.
- Annotations on **explicitly declared accessors or canonical constructors** must be controlled directly on those declarations.
- `TYPE_USE` and `RECORD_COMPONENT` are distinct contexts, even when written side by side before a type in a record header.
- These semantics belong to the record system **standardized since Java 16 and remain useful in current Java**.

Official documentation:

- [JLS Java SE 21 `8.10.1 — Record Components](https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.10.1): annotations on record components and propagation rules.
- [JLS Java SE 21 `8.10.3 — Record Members](https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.10.3): annotations on implicitly generated fields and accessors; explicit accessors.
- [JLS Java SE 21 `8.10.4 — Record Constructor Declarations](https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.10.4): derived parameters and explicit constructors.
- [JLS Java SE 21 `9.6.4.1–2 and `9.7.4](https://docs.oracle.com/javase/specs/jls/se21/html/jls-9.html): `@Target`, `@Retention`, and valid annotation locations.
- [Java SE 21 `RecordComponent` API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/reflect/RecordComponent.html): reflection methods on record components and component types.
- [Oracle Java — Record Classes](https://docs.oracle.com/en/java/javase/25/language/records.html): description of annotations on records and propagation to members.