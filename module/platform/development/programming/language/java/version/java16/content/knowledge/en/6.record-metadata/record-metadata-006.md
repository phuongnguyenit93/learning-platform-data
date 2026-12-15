# Annotation Target RECORD_COMPONENT and Retention When Reading Metadata

Records allow annotations to be declared directly on each component in the record header. Starting in Java 16, annotations can use `ElementType.RECORD_COMPONENT` to specify that they apply to a record component. When this information needs to be read via Reflection, the annotation must also have an appropriate retention policy: typically `RetentionPolicy.RUNTIME`.

These two concepts solve two different problems:

- **Target** specifies where an annotation is allowed to appear, and also affects whether an annotation on a record component is propagated to the corresponding field, accessor, or canonical constructor parameter.
- **Retention** specifies how long the annotation is retained. To read an annotation via Reflection at runtime, `RUNTIME` is required.

This lesson belongs to the **Record Metadata** chapter of the **JAVA_VERSION_JAVA16** module. The APIs and rules below are official features since Java 16 and remain usable in modern Java.

## 1. Record Components Can Carry Annotations

Example record:

```java
record Customer(
        long id,
        String name
) {}
```

Each element in the record header is a record component. You can attach annotations to components to describe data semantics, such as display labels, validation rules, or mapping metadata:

```java
record Customer(
        @DisplayName("Customer ID") long id,
        @DisplayName("Customer Name") String name
) {}
```

To make an annotation apply only to record components, declare:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.RECORD_COMPONENT)
@interface DisplayName {
    String value();
}
```

`ElementType.RECORD_COMPONENT` was added in Java 16 along with records. It lets the compiler verify that the annotation is placed in a valid record component position. This annotation does not automatically become an annotation on the corresponding field or accessor.

## 2. How Do Target and Retention Differ?

`@Target` and `@Retention` are both meta-annotations used to define how an annotation behaves, but they serve distinct roles.

### 2.1. `@Target` — Allowed Placement Locations

`@Target` accepts `ElementType` values. For records, notable targets include:

| Target | Application site |
| --- | --- |
| `RECORD_COMPONENT` | The record component itself in the record header |
| `FIELD` | The corresponding field |
| `METHOD` | The corresponding accessor method |
| `PARAMETER` | The corresponding canonical constructor parameter |
| `TYPE_USE` | A type use site, such as the component type or a nested generic type |

If an annotation only declares:

```java
@Target(ElementType.RECORD_COMPONENT)
```

then the annotation can be placed on the component and read via the component's metadata. It is not applied to the field, accessor, or constructor parameter.

An easily confused point: an annotation **without** the `RECORD_COMPONENT` target can still be written at the record component position if its target matches a related context such as `FIELD`, `METHOD`, `PARAMETER`, or `TYPE_USE`. In that case, the annotation applies to the corresponding declaration or type, not necessarily to the record component itself. For example, an annotation with only the `FIELD` target can be placed before the component type and propagated to the field; `RecordComponent.getAnnotation(...)` cannot read this annotation because it does not apply in the record component context.

Short example with a field-only annotation:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.FIELD)
@interface FieldTag {}

record Item(@FieldTag String code) {}

// component.getAnnotation(FieldTag.class) -> null
// Item.class.getDeclaredField("code")
//         .getAnnotation(FieldTag.class) -> FieldTag annotation
```

If you want the annotation to also appear on compiler-generated members, you must declare the corresponding targets. Specific propagation rules also depend on whether the accessor and canonical constructor are declared explicitly or implicitly; see Section 5.

If `@Target` is omitted, the annotation is not restricted to a specific target list. However, when designing annotations for records, explicitly declaring the target clarifies intent and prevents misplaced usage.

### 2.2. `@Retention` — How Long Is the Annotation Retained?

`@Retention` accepts a `RetentionPolicy` value:

| Retention | Behavior | Readable via Reflection at runtime? |
| --- | --- | :---: |
| `SOURCE` | Exists only in source code; discarded by the compiler from bytecode | No |
| `CLASS` | Recorded in the class file, but the VM is not required to retain it for runtime Reflection | No |
| `RUNTIME` | Retained so it can be accessed via Reflection at runtime | **Yes** |

If `@Retention` is omitted, the default retention is `CLASS`. Thus, an annotation may appear in source code and the class file, yet `RecordComponent.getAnnotation(...)` cannot read it at runtime.

When the goal is to read metadata via Reflection, explicitly declare:

```java
@Retention(RetentionPolicy.RUNTIME)
```

**Remember:** `@Target(RECORD_COMPONENT)` allows attaching the annotation to the component; `@Retention(RUNTIME)` enables Reflection to read the annotation at runtime. Having only one of the two is not sufficient for this goal.

## 3. Complete Example: Reading an Annotation from RecordComponent

Save as `RecordComponentAnnotationDemo.java`:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.RecordComponent;

public class RecordComponentAnnotationDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.RECORD_COMPONENT)
    @interface DisplayName {
        String value();
    }

    public record Customer(
            @DisplayName("Customer ID") long id,
            @DisplayName("Customer Name") String name
    ) {}

    public static void main(String[] args) {
        for (RecordComponent component :
                Customer.class.getRecordComponents()) {
            DisplayName annotation =
                    component.getAnnotation(DisplayName.class);

            String label = annotation == null
                    ? component.getName()
                    : annotation.value();

            System.out.printf("%s -> %s%n",
                    component.getName(), label);
        }
    }
}
```

Compile and run with JDK 16 or later:

```bash
javac RecordComponentAnnotationDemo.java
java RecordComponentAnnotationDemo
```

Output:

```text
id -> Customer ID
name -> Customer Name
```

Key points in the example:

1. `DisplayName` is restricted by `@Target(ElementType.RECORD_COMPONENT)`.
2. `@Retention(RetentionPolicy.RUNTIME)` keeps the annotation available for Reflection.
3. `Customer.class.getRecordComponents()` returns metadata for each component.
4. `component.getAnnotation(DisplayName.class)` retrieves the annotation attached directly to the component.
5. If no annotation is present, the program uses the component name as the default label.

`RecordComponent` provides the familiar methods of `AnnotatedElement`, including `getAnnotation(...)`, `getAnnotations()`, and `getDeclaredAnnotations()`. For annotations placed directly on the component, `getAnnotation(...)` is the concise way to read them.

## 4. Distinguishing Component Annotations from Type Annotations

An annotation may describe a **component declaration** or describe a **type use**. These two locations have different corresponding Reflection APIs.

- Annotations targeting `RECORD_COMPONENT` are read from `RecordComponent`.
- Annotations targeting `TYPE_USE` are read from the `AnnotatedType` object returned by `RecordComponent.getAnnotatedType()`.

Example of an annotation marking a data type:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedParameterizedType;
import java.lang.reflect.AnnotatedType;
import java.lang.reflect.RecordComponent;
import java.util.List;

public class RecordTypeUseAnnotationDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE_USE)
    @interface Sensitive {}

    record Contact(List<@Sensitive String> labels) {}

    public static void main(String[] args) {
        RecordComponent component =
                Contact.class.getRecordComponents()[0];

        AnnotatedType annotatedType = component.getAnnotatedType();
        AnnotatedParameterizedType parameterizedType =
                (AnnotatedParameterizedType) annotatedType;

        AnnotatedType elementType =
                parameterizedType.getAnnotatedActualTypeArguments()[0];

        System.out.println(
                elementType.getAnnotation(Sensitive.class) != null);
    }
}
```

Output:

```text
true
```

Here, `@Sensitive` is attached to the `String` element type inside `List`, so you must navigate from `getAnnotatedType()` to the type argument using `AnnotatedParameterizedType`. It is not a declaration annotation of the record component and should not be looked up with `component.getAnnotation(Sensitive.class)`.

For a component with a simple type like `@Sensitive String name`, the type annotation is read directly via `component.getAnnotatedType().getAnnotation(Sensitive.class)`. When analyzing nested generic types, you must traverse through `AnnotatedParameterizedType`, `AnnotatedArrayType`, or the appropriate `AnnotatedType` subtype.

## 5. Annotations Can Propagate to Fields, Accessors, and Constructor Parameters

A record component is associated with members generated by Java:

- The field storing the component value.
- The accessor method reading the component value.
- The corresponding parameter in the canonical constructor.

If an annotation declares multiple suitable targets, an annotation placed on the record component can be propagated by the compiler to the corresponding members. Annotations are propagated according to the targets they support; not every component annotation automatically appears at every location.

There are three details to distinguish:

- **Field:** the component field is implicitly declared. An annotation is propagated to the field if it is applicable in the field declaration context (`FIELD`) or an appropriate type context.
- **Accessor:** an annotation is propagated to an **implicit** accessor if it is applicable in the method declaration context (`METHOD`) or an appropriate type context. If the record explicitly declares the accessor, annotations on the component are not automatically propagated to that method; you must annotate the method directly if you want Reflection to read it there.
- **Canonical constructor parameter:** an annotation is propagated to implicitly declared formal parameters, such as when the canonical constructor is compiler-generated or written in compact form. If using a normal canonical constructor with an explicitly written parameter list, annotations on the component and annotations on the parameter can differ; annotate the parameter directly if needed.

Example of a component-only annotation:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.RECORD_COMPONENT)
@interface ComponentLabel {
    String value();
}
```

With `ComponentLabel`, Reflection reads the annotation via `RecordComponent`. This annotation is not copied to the field, accessor, or canonical constructor parameter because the target does not include `FIELD`, `METHOD`, or `PARAMETER`.

If you want the annotation to be present at those locations as well, declare the corresponding targets:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target({
        ElementType.RECORD_COMPONENT,
        ElementType.FIELD,
        ElementType.METHOD,
        ElementType.PARAMETER
})
@interface AuditTag {
    String value();
}
```

Complete example reading the annotation at each location:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.Parameter;
import java.lang.reflect.RecordComponent;

public class RecordAnnotationPropagationDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target({
            ElementType.RECORD_COMPONENT,
            ElementType.FIELD,
            ElementType.METHOD,
            ElementType.PARAMETER
    })
    @interface AuditTag {
        String value();
    }

    public record Customer(@AuditTag("customer-id") long id) {}

    public static void main(String[] args) throws ReflectiveOperationException {
        RecordComponent component =
                Customer.class.getRecordComponents()[0];

        Field field = Customer.class.getDeclaredField("id");
        Method accessor = component.getAccessor();
        Parameter constructorParameter =
                Customer.class.getDeclaredConstructor(long.class)
                        .getParameters()[0];

        System.out.println(component.getAnnotation(AuditTag.class).value());
        System.out.println(field.getAnnotation(AuditTag.class).value());
        System.out.println(accessor.getAnnotation(AuditTag.class).value());
        System.out.println(
                constructorParameter.getAnnotation(AuditTag.class).value());
    }
}
```

Output:

```text
customer-id
customer-id
customer-id
customer-id
```

The example shows the same annotation read at all four locations because `@Target` lists all four declaration kinds. In applications, you should declare only the targets the annotation actually needs to support. If the purpose is solely to describe the component for a schema, targeting `RECORD_COMPONENT` is sufficient and clearer in intent.

The example above uses an implicit accessor and canonical constructor. If the record explicitly declares the accessor or normal canonical constructor, do not assume the annotation will be copied to those explicit declarations. The two variants below are written inside the same `RecordAnnotationPropagationDemo` class from the previous example, where the `AuditTag` annotation is already declared. An explicit accessor needs the annotation on the method itself:

```java
public record Customer(@AuditTag("component") long id) {
    @AuditTag("accessor")
    public long id() {
        return id;
    }
}
```

Similarly, with an explicit normal canonical constructor, place the annotation on the formal parameter if you want to read it via `Parameter.getAnnotation(...)`:

```java
public record Customer(@AuditTag("component") long id) {
    public Customer(@AuditTag("constructor-parameter") long id) {
        this.id = id;
    }
}
```

The two snippets above are two separate variants of the `Customer` record, not declared simultaneously in the same class.

## 6. Why Might Reflection Fail to Read an Annotation?

If `component.getAnnotation(MyAnnotation.class)` returns `null`, check the following causes:

| Cause | Consequence | How to verify |
| --- | --- | --- |
| `@Retention` not declared | Defaults to `CLASS` | Add `@Retention(RetentionPolicy.RUNTIME)` |
| Uses `RetentionPolicy.SOURCE` | Annotation is omitted from the class file | Change to `RUNTIME` if runtime reading is needed |
| Uses `RetentionPolicy.CLASS` | Annotation is in the class file, but not available to runtime reflection | Change to `RUNTIME` |
| Annotation lacks `RECORD_COMPONENT` target | May still be written at the component site if its target matches field, method, parameter, or type; in that case it cannot be read as a component annotation | Check the applicable context and read the right Field, Method, Parameter, or AnnotatedType |
| Reading the wrong location | Annotation may reside on field, accessor, parameter, or type instead of component | Use the reflection API matching the location |
| Reading the wrong annotation type | The argument to `getAnnotation(...)` is not the attached annotation type | Verify the exact annotation class |

Example of an annotation with default retention:

```java
@interface InternalNote {
    String value();
}
```

This annotation defaults to `CLASS` retention. Even when placed in a valid location, Reflection cannot use `getAnnotation(InternalNote.class)` to read the annotation at runtime. When runtime metadata is needed, explicitly declare `@Retention(RetentionPolicy.RUNTIME)`.

Another case is an annotation with runtime retention that only applies to fields. In that case, read it using `Field.getAnnotation(...)`; calling `RecordComponent.getAnnotation(...)` does not search the field on behalf of the component.

## 7. Choosing the Reflection API for the Right Location

| Annotation location | API to read |
| --- | --- |
| Record component declaration | `RecordComponent.getAnnotation(...)` |
| Corresponding field | `Field.getAnnotation(...)` |
| Accessor method | `Method.getAnnotation(...)` |
| Canonical constructor parameter | `Parameter.getAnnotation(...)` |
| Component type | `RecordComponent.getAnnotatedType()` then read `AnnotatedType` |

For example, if the goal is to obtain the component's label, there is no need to look up the field or accessor:

```java
for (RecordComponent component : Customer.class.getRecordComponents()) {
    DisplayName label = component.getAnnotation(DisplayName.class);
    if (label != null) {
        System.out.println(label.value());
    }
}
```

If the goal is to read a propagated annotation, access the corresponding member directly. If the goal is to read an annotation on a generic type, use `getAnnotatedType()`. Distinguishing locations avoids mixing up component metadata with the metadata of generated members.

## 8. Self-Check Exercise

Given the annotation and record:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target({
        ElementType.RECORD_COMPONENT,
        ElementType.FIELD
})
@interface ColumnName {
    String value();
}

record Order(@ColumnName("order_code") String code) {}
```

Answer the following:

1. Why can `Order.class.getRecordComponents()[0].getAnnotation(ColumnName.class)` read the annotation?
2. Why can `Order.class.getDeclaredField("code").getAnnotation(ColumnName.class)` also read the annotation?
3. Is the `code()` accessor guaranteed to have the `ColumnName` annotation?
4. If `@Retention(RetentionPolicy.RUNTIME)` is removed, can Reflection read the annotation?
5. If an annotation only has `@Target(ElementType.TYPE_USE)`, which API should be used to read it?

**Answers:**

1. Because the annotation has target `RECORD_COMPONENT` and retention `RUNTIME`.
2. Because the targets include `FIELD`, so the annotation is propagated to the corresponding field.
3. No. The targets do not include `METHOD`, so the annotation is not propagated to the accessor.
4. No. If `@Retention` is omitted, the default retention is `CLASS`.
5. Use `Order.class.getRecordComponents()[0].getAnnotatedType()` and read the annotation from the resulting `AnnotatedType`.

## Key Takeaways

**To read an annotation attached directly to a record component using Reflection, you must declare `@Target(ElementType.RECORD_COMPONENT)` and `@Retention(RetentionPolicy.RUNTIME)`.** Target determines where the annotation can be applied and where it is propagated; retention determines whether the annotation remains present at runtime. Use `RecordComponent.getAnnotation(...)` for component annotations, `getAnnotatedType()` for type annotations, and the field, method, or parameter APIs when reading metadata at those sites.

## References

- [Oracle Java SE API — `ElementType.RECORD_COMPONENT`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/ElementType.html)
- [Oracle Java SE API — `Retention` and `RetentionPolicy`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/Retention.html)
- [Oracle Java SE API — `RecordComponent`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/RecordComponent.html)
- [Oracle Java SE API — `AnnotatedType` and `AnnotatedParameterizedType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedType.html)
- [Java Language Specification — Where Annotations May Appear](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.7.4)
- [Java Language Specification — Record Members](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10.3)
- [Java Language Specification — Record Constructor Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10.4)
