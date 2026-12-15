# Distinguishing Annotations on a Component from Annotations on a Data Type

In a record header, an annotation can describe **the record component itself** or describe **the component's data type**. These two kinds of annotations are sometimes written at the same syntactic position, yet Java distinguishes them based on the `@Target` of the annotation type.

This difference directly affects how metadata is read:

- Annotations applied to a record component declaration are read via `RecordComponent.getAnnotation(...)`.
- Annotations applied to a data type are read via `RecordComponent.getAnnotatedType()` and the corresponding `AnnotatedType` APIs.

If an annotation has both `RECORD_COMPONENT` and `TYPE_USE` targets, an annotation at that position can apply simultaneously to both the declaration and the nearest type. Therefore, you should inspect both metadata surfaces properly when designing libraries or record analysis tools.

This lesson belongs to the **Record Metadata** chapter of the **JAVA_VERSION_JAVA16** module, focusing on the official annotation and reflection APIs since Java 16, which still apply in modern Java.

## 1. Two Concepts: Declaration Annotations and Type-Use Annotations

Consider the declaration:

```java
record Customer(String name) {}
```

The `name` record component has two aspects:

1. **Declaration:** this is a component named `name` in the record header.
2. **Type:** the declared type of the component is `String`.

An annotation placed before the type can apply to either aspect, depending on its target:

| Annotation kind | Target | What it describes | Reflection API |
| --- | --- | --- | --- |
| Declaration annotation | `ElementType.RECORD_COMPONENT` | Component declaration | `RecordComponent.getAnnotation(...)` |
| Type-use annotation | `ElementType.TYPE_USE` | Component's data type | `RecordComponent.getAnnotatedType()` |
| Both | `RECORD_COMPONENT` and `TYPE_USE` | Both the declaration and the nearest type | Read via both APIs |

This is a rule of the Java Language Specification on annotation placement. Placing an annotation before a type syntactically does not by itself determine whether it belongs to the declaration or the type; the applicability of the annotation type is the deciding factor.

## 2. Annotations Only for Record Components

If you want to describe a component as a data field in a schema, declare an annotation with the `RECORD_COMPONENT` target:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.RECORD_COMPONENT)
@interface DisplayLabel {
    String value();
}
```

Usage:

```java
record Customer(
        @DisplayLabel("Customer ID") String code,
        @DisplayLabel("Customer Name") String name
) {}
```

Reading metadata:

```java
import java.lang.reflect.RecordComponent;

for (RecordComponent component : Customer.class.getRecordComponents()) {
    DisplayLabel label = component.getAnnotation(DisplayLabel.class);
    System.out.println(component.getName() + " -> " + label.value());
}
```

Output:

```text
code -> Customer ID
name -> Customer Name
```

`DisplayLabel` describes the meaning of the component. It is not an annotation on the `String` type, because its targets do not include `TYPE_USE`. Therefore, do not look up this annotation with `component.getAnnotatedType().getAnnotation(DisplayLabel.class)`.

## 3. Annotations Only for Data Types

When you need to mark a type, declare `@Target(ElementType.TYPE_USE)`:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface Sensitive {}
```

Applied to the component's type:

```java
record Account(@Sensitive String secret) {}
```

Here, `@Sensitive` applies to the component's `String` type. It is not a declaration annotation of the record component. Therefore:

- `component.getAnnotation(Sensitive.class)` returns `null`.
- `component.getAnnotatedType().getAnnotation(Sensitive.class)` returns the `Sensitive` annotation.

Example reading from the correct location:

```java
import java.lang.reflect.AnnotatedType;
import java.lang.reflect.RecordComponent;

public class TypeUseReadDemo {
    public static void main(String[] args) {
        RecordComponent component =
                Account.class.getRecordComponents()[0];

        AnnotatedType annotatedType = component.getAnnotatedType();
        Sensitive annotation =
                annotatedType.getAnnotation(Sensitive.class);

        System.out.println(component.getAnnotation(Sensitive.class));
        System.out.println(annotation != null);
    }
}
```

Output:

```text
null
true
```

`RecordComponent.getAnnotatedType()` returns an `AnnotatedType` object describing the type along with annotations attached to that type. If you only use `getType()`, you receive a `Class<?>` and have no API to read type-use annotations from that `Class` object.

## 4. A Single Annotation Can Apply to Both Declaration and Type

According to JLS 9.7.4, if an annotation type is applicable in both a record component declaration context and a type context, an annotation at that syntactic position is considered to apply to **both**.

Example:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.RecordComponent;

public class DualTargetAnnotationDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target({
            ElementType.RECORD_COMPONENT,
            ElementType.TYPE_USE
    })
    @interface Metadata {
        String value();
    }

    record User(@Metadata("user-name") String name) {}

    public static void main(String[] args) {
        RecordComponent component =
                User.class.getRecordComponents()[0];

        Metadata declarationAnnotation =
                component.getAnnotation(Metadata.class);
        Metadata typeAnnotation =
                component.getAnnotatedType().getAnnotation(Metadata.class);

        System.out.println(declarationAnnotation.value());
        System.out.println(typeAnnotation.value());
    }
}
```

Output:

```text
user-name
user-name
```

The two calls read the same annotation type, but in two different contexts:

- `getAnnotation(Metadata.class)` reads the annotation of the record component declaration.
- `getAnnotatedType().getAnnotation(Metadata.class)` reads the annotation of the component type.

This does not mean Reflection automatically merges the two pieces of metadata. Each API still reflects the exact location it represents. If an annotation has only one target, only the corresponding context receives the annotation.

## 5. `getType()`, `getGenericType()`, and `getAnnotatedType()`

These three APIs relate to the component type but provide different layers of information:

| API | Return type | Information |
| --- | --- | --- |
| `RecordComponent.getType()` | `Class<?>` | Runtime type after type erasure |
| `RecordComponent.getGenericType()` | `Type` | Declared type, including generic structure if present |
| `RecordComponent.getAnnotatedType()` | `AnnotatedType` | Declared type structure along with annotations on type positions |

Example:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedParameterizedType;
import java.lang.reflect.RecordComponent;
import java.lang.reflect.Type;
import java.util.List;

public class AnnotatedGenericTypeDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE_USE)
    @interface Sensitive {}

    record Document(List<@Sensitive String> labels) {}

    public static void main(String[] args) {
        RecordComponent component =
                Document.class.getRecordComponents()[0];

        System.out.println(component.getType().getTypeName());

        Type genericType = component.getGenericType();
        System.out.println(genericType.getTypeName());

        AnnotatedParameterizedType annotatedType =
                (AnnotatedParameterizedType) component.getAnnotatedType();
        Type argumentType =
                annotatedType.getAnnotatedActualTypeArguments()[0].getType();
        boolean sensitive = annotatedType
                .getAnnotatedActualTypeArguments()[0]
                .isAnnotationPresent(Sensitive.class);

        System.out.println(argumentType.getTypeName());
        System.out.println(sensitive);
    }
}
```

Output:

```text
java.util.List
java.util.List<java.lang.String>
java.lang.String
true
```

We can observe:

- `getType()` only reveals the raw type `List`.
- `getGenericType()` preserves the `List<String>` structure, but provides no API to read annotations.
- `getAnnotatedType()` lets you navigate into the `String` argument and read `@Sensitive` on that type.

When building schema or validation frameworks, this is a very important point: knowing the generic type and knowing the annotations at each generic position are two different requirements.

## 6. Reading Annotations in Nested Generics

With nested generic types:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedParameterizedType;
import java.lang.reflect.AnnotatedType;
import java.lang.reflect.RecordComponent;
import java.util.List;
import java.util.Map;

public class NestedGenericTypeUseDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE_USE)
    @interface Sensitive {}

    record SearchIndex(
            Map<String, List<@Sensitive String>> tagsByLanguage
    ) {}

    public static void main(String[] args) {
        RecordComponent component =
                SearchIndex.class.getRecordComponents()[0];

        AnnotatedParameterizedType mapType =
                (AnnotatedParameterizedType) component.getAnnotatedType();

        // Map has two type arguments: key String and value List<@Sensitive String>.
        AnnotatedType valueType =
                mapType.getAnnotatedActualTypeArguments()[1];

        AnnotatedParameterizedType listType =
                (AnnotatedParameterizedType) valueType;

        AnnotatedType elementType =
                listType.getAnnotatedActualTypeArguments()[0];

        boolean sensitive =
                elementType.isAnnotationPresent(Sensitive.class);

        System.out.println(sensitive); // true
    }
}
```

You should not inspect annotations only at the outermost layer. `SearchIndex` has a component of type `Map`, so `component.getAnnotatedType().getAnnotation(Sensitive.class)` returns `null` in this example; the annotation resides on the element type of the nested list inside.

### Other Type Structure Forms

Depending on the component declaration, `AnnotatedType` can be one of these forms:

| Type | Used to analyze |
| --- | --- |
| `AnnotatedType` | Simple types or general types |
| `AnnotatedParameterizedType` | Parameterized generic types, such as `List<String>` |
| `AnnotatedArrayType` | Array types and the array's component type |
| `AnnotatedWildcardType` | Wildcards, such as `? extends Number` |
| `AnnotatedTypeVariable` | Type variables, such as `T extends CharSequence` |

For arrays, `AnnotatedArrayType.getAnnotatedGenericComponentType()` lets you read annotations on the element type. For wildcards and type variables, use the corresponding methods to retrieve annotated bounds. Each layer can carry its own annotations, so you must traverse to the exact position to be checked.

## 7. Annotations on Array Types: Placement Matters Too

Type-use annotations can mark the array type, individual array dimensions, or the element type. For example:

Two placements are not quite the same:

- `@Sensitive String[]` places the annotation on the `String` element type.
- `String @Sensitive []` places the annotation on the array type.

You can read the structure using `AnnotatedArrayType`:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedArrayType;
import java.lang.reflect.AnnotatedType;
import java.lang.reflect.RecordComponent;

public class AnnotatedArrayTypeDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE_USE)
    @interface Sensitive {}

    record Asset(
            @Sensitive String[] secretNames,
            String @Sensitive [] protectedArray
    ) {}

    public static void main(String[] args) {
        RecordComponent[] components = Asset.class.getRecordComponents();

        AnnotatedArrayType first =
                (AnnotatedArrayType) components[0].getAnnotatedType();
        AnnotatedArrayType second =
                (AnnotatedArrayType) components[1].getAnnotatedType();

        AnnotatedType firstElement =
                first.getAnnotatedGenericComponentType();

        System.out.println(
                firstElement.isAnnotationPresent(Sensitive.class));
        System.out.println(
                second.isAnnotationPresent(Sensitive.class));
    }
}
```

The outputs are `true` and `true` respectively, yet the annotation resides at two different layers. If you need to determine accurately whether an annotation marks the element or the array, check both `AnnotatedArrayType` and `getAnnotatedGenericComponentType()`.

## 8. Annotation Types Without a Declared Target

In modern Java, if an annotation interface has no `@Target`, the annotation can be used in declaration contexts, but is not considered applicable in type contexts. Therefore, do not rely on omitting `@Target` to annotate data types.

To make an annotation apply to data types, explicitly declare `ElementType.TYPE_USE`. To read an annotation on a component declaration, declare `ElementType.RECORD_COMPONENT`. If both are needed, list both:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target({
        ElementType.RECORD_COMPONENT,
        ElementType.TYPE_USE
})
@interface ComponentAndType {}
```

When reading metadata, do not infer the target from the annotation's name or its placement in source code. Inspect the annotation type definition and invoke the appropriate Reflection API.

## 9. Annotation Propagation and Metadata Reading APIs

An annotation on a component can be applied to related members if the annotation's target matches the destination context. This can occur for the component field, implicit accessor, and formal parameters of an implicit or compact canonical constructor.

For declaration annotations:

| Location | API to read declaration annotation |
| --- | --- |
| Component | `RecordComponent.getAnnotation(...)` |
| Field | `Field.getAnnotation(...)` |
| Accessor | `Method.getAnnotation(...)` |
| Constructor parameter | `Parameter.getAnnotation(...)` |

For type-use annotations:

| Location | API to read type annotation |
| --- | --- |
| Component type | `RecordComponent.getAnnotatedType()` |
| Field type | `Field.getAnnotatedType()` |
| Accessor return type | `Method.getAnnotatedReturnType()` |
| Constructor parameter type | `Parameter.getAnnotatedType()` |

Explicit accessors and explicit normal canonical constructors follow separate rules: component annotations do not automatically propagate to those explicit declarations. If annotations are needed at those sites, declare them directly on the method or formal parameter. For type-use annotations, you also need to read the annotated type of the corresponding declaration.

## 10. Retention: Condition for Reflection to Read Annotations

Target determines where an annotation applies. Retention determines whether the annotation is preserved to be read at runtime.

| Retention | Behavior |
| --- | --- |
| `SOURCE` | Present only in source code; not present in the class file |
| `CLASS` | Present in the class file, but not readable via runtime Reflection |
| `RUNTIME` | Readable via Reflection when the program runs |

If `@Retention` is omitted, the default is `RetentionPolicy.CLASS`. Thus, annotations used for reflection metadata need to declare:

```java
@Retention(RetentionPolicy.RUNTIME)
```

When `getAnnotation(...)` or `getAnnotatedType().getAnnotation(...)` returns `null`, check both target and retention before concluding that no annotation exists.

## 11. Common Mistakes

**Using `RecordComponent.getAnnotation()` to read a type-use annotation**

This API reads annotations on the component declaration. For annotations on the type, use `getAnnotatedType()`.

**Using `getAnnotatedType().getAnnotation()` to read a declaration annotation**

Declaration annotations reside on `RecordComponent`. Use `component.getAnnotation(...)`.

**Assuming an annotation placed before the component name is always a component annotation**

The syntactic position can correspond to the declaration, the type, or both. `@Target` determines which contexts the annotation applies to.

**Assuming `getType()` preserves annotations**

`getType()` returns the `Class<?>` after type erasure. Use `AnnotatedType` to read annotations on types.

**Inspecting only the outermost generic type**

Annotations may reside on generic type arguments or deeper nested types. Traverse `AnnotatedParameterizedType` to the exact layer.

**Forgetting runtime retention**

An annotation with the right target but `CLASS` or `SOURCE` retention still cannot be read via Reflection at runtime.

## 12. Self-Check Exercise

Given the annotations and record:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.List;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.RECORD_COMPONENT)
@interface Label {
    String value();
}

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface Confidential {}

@Retention(RetentionPolicy.RUNTIME)
@Target({
        ElementType.RECORD_COMPONENT,
        ElementType.TYPE_USE
})
@interface Both {
    String value();
}

record Employee(
        @Label("Employee ID") String id,
        @Confidential String secret,
        @Both("Display Name") String displayName,
        List<@Confidential String> aliases
) {}
```

Determine:

1. Which API reads the `Label` annotation of component `id`?
2. Which API reads the `Confidential` annotation on the `String` type of `secret`?
3. Does `component.getAnnotation(Confidential.class)` find the annotation on `secret`?
4. At which locations can the `Both` annotation of `displayName` be read?
5. How do you check the `Confidential` annotation on the `String` element of `aliases`?
6. Why is `getType()` insufficient for checking Question 5?

**Answers:**

1. `RecordComponent.getAnnotation(Label.class)`.
2. `RecordComponent.getAnnotatedType().getAnnotation(Confidential.class)`.
3. No. `Confidential` only has the `TYPE_USE` target and does not apply to record component declarations.
4. Both `component.getAnnotation(Both.class)` and `component.getAnnotatedType().getAnnotation(Both.class)` can read it because the annotation has both targets.
5. Obtain `AnnotatedParameterizedType` from `component.getAnnotatedType()`, then call `getAnnotatedActualTypeArguments()[0].isAnnotationPresent(Confidential.class)`.
6. `getType()` only returns the `Class<?>` of the raw type `List` and does not preserve annotations on the `String` type argument.

## Key Takeaways

**Component annotations describe the declaration; type annotations describe the type use.** Use `RecordComponent.getAnnotation(...)` to read declaration annotations and `RecordComponent.getAnnotatedType()` to read annotations on types. If an annotation has both `RECORD_COMPONENT` and `TYPE_USE` targets, it can apply to both simultaneously. For generics or arrays, traverse the `AnnotatedType` structure to the exact site; `getType()` and `getGenericType()` do not substitute for reading the annotated type.

## References

- [Java Language Specification — Where Annotations May Appear](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.7.4)
- [Java Language Specification — Record Components](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10.1)
- [Oracle Java SE API — RecordComponent](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/RecordComponent.html)
- [Oracle Java SE API — AnnotatedType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedType.html)
- [Oracle Java SE API — AnnotatedParameterizedType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedParameterizedType.html)
- [Oracle Java SE API — AnnotatedArrayType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedArrayType.html)
- [Oracle Java SE API — ElementType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/ElementType.html)
