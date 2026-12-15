# Generic Types and `AnnotatedType` of Record Components via Reflection

## 1. Goal and Scope

A Java record declares its state using **record components** in its header:

~~~java
record Response<T>(String requestId, List<T> results) {}
~~~

When building automated tools such as data mappers, schema generators, annotation checkers, or serializers, looking only at `String` or `List` at the `Class<?>` level is often not enough. You also want to know:

- Component `results` is declared as `List<T>`, not merely `List`.
- `T` is a **type variable** of a generic record, with *bounds* if declared.
- An annotation can be attached directly to the **component** or to a **type-use** position, including nested types inside `List<...>`.
- Reflection returns different representations for the **erased type**, the **generic structure**, and the **annotated type tree**.

The core APIs in this lesson are `Class.isRecord()`, `Class.getRecordComponents()`, and the methods of `java.lang.reflect.RecordComponent`:

- `getName()`, `getType()`;
- `getGenericType()`;
- `getAnnotatedType()`;
- `getAnnotation(...)` / `getDeclaredAnnotations()`;
- `getAccessor()` and `getDeclaringRecord()` when linking to members is needed.

**Currency:** Records appeared in Java 14 as a preview feature, then were standardized in **Java 16**. `RecordComponent` and the record reflection APIs have been standard features since Java 16 and remain applicable on modern JDKs. All runnable examples in this lesson target **Java 17+**, without using legacy preview syntax or flags.

## 2. Retrieving Component Metadata from a Record

To read components, start from the record's `Class<?>` itself:

~~~java
import java.lang.reflect.RecordComponent;

record KeyValue<K, V>(K key, V value) {}

class ReadComponents {
    static void inspect() {
        Class<?> type = KeyValue.class;
        if (!type.isRecord()) {
            return;
        }

        for (RecordComponent component : type.getRecordComponents()) {
            System.out.println(component.getName());
        }
    }
}
~~~

This is an illustrative Java snippet that can be placed in the same file (package-private top-level types are not `public`). When `ReadComponents.inspect()` is called, stdout consists of two lines: `key` and `value`, in the order they appear in the header.

Several important rules:

1. `isRecord()` is true only for types declared as records.
2. `getRecordComponents()` returns a `RecordComponent[]` array in **header declaration order**.
3. For an **empty record** such as `record Empty() {}`, the array has length `0`.
4. For a **non-record class**, `getRecordComponents()` returns **`null`**. Do not access `.length` or iterate over the array before checking.
5. `RecordComponent` is **metadata describing a component**, not an object holding a concrete value of that component. To invoke the accessor on an instance, use `getAccessor()` returning a `Method` and apply reflection appropriately.

### 2.1. Components and Members Generated from the Header

~~~java
record Pair<A, B>(A left, B right) {}
~~~

Java provides `private final` fields for `left` and `right`, accessors `left()` / `right()`, and the canonical constructor. However, `RecordComponent` **differs** from `java.lang.reflect.Field` and `java.lang.reflect.Method`. When you need to describe the exact **header** and generic declaration of a component, use `RecordComponent` as your starting point. When you need accessor behavior, use `getAccessor()` and then work with the `Method` object.

## 3. Three Views of a Component's Type

Suppose:

~~~java
record Bounded<T extends Number>(
        List<T> numbers,
        T latest,
        String label
) {}
~~~

The following table compares the APIs:

| API | Return type | Preserves generics? | Preserves type-use annotations? | Purpose |
| --- | --- | --- | --- | --- |
| `getType()` | `Class<?>` | No: yields **erasure** | No | Know the declared runtime type as a class/array |
| `getGenericType()` | `java.lang.reflect.Type` | Yes: `T`, `List<T>`, wildcards, generic arrays | No | Read the **generic structure** of the component |
| `getAnnotatedType()` | `java.lang.reflect.AnnotatedType` | Yes: this object's `getType()` returns the `Type` representing the declaration | Yes, if annotations are retained at runtime | Read the **annotated type tree**, including parameterized/nested types |

With `Bounded<T extends Number>`:

- Component `numbers`: `getType()` yields `List.class`; `getGenericType()` represents `List<T>`.
- Component `latest`: `getType()` yields `Number.class` because `T` has upper bound `Number`; `getGenericType()` is a type variable named `T`.
- Component `label`: `getType()` yields `String.class`; `getGenericType()` is typically the `Class` object representing `String` because there is no generic structure to preserve.

**Distinguishing two methods with the same name `getType()`:**
- `component.getType()` returns the erased `Class<?>`.
- `component.getAnnotatedType().getType()` returns the `Type` of the annotated type representation; it can be a `ParameterizedType`, `TypeVariable`, etc., **not equivalent** to the erasure from `component.getType()`.

This is an essential distinction when writing generic reflection code.

## 4. The `Type` Hierarchy and Cases to Handle

`getGenericType()` returns the `Type` interface. Do not cast the result directly to `Class<?>` for every component. Depending on the declaration, it can fall into several categories:

| Declaration form | Common Reflection representation | Useful accessors |
| --- | --- | --- |
| `String name`, `int count` | `Class<?>` | `getTypeName()` or class checks |
| `List<String> names` | `ParameterizedType` | `getRawType()`, `getActualTypeArguments()` |
| `T value` | `TypeVariable<?>` | `getName()`, `getBounds()` |
| `List<? extends Number> values` | `ParameterizedType` containing `WildcardType` | `getUpperBounds()`, `getLowerBounds()` |
| `T[] values` | `GenericArrayType` | `getGenericComponentType()` |
| `int[] values` | Array `Class<?>` | `getComponentType()` |

Example of safely checking `List<String>`:

~~~java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.RecordComponent;
import java.lang.reflect.Type;

record Names(List<String> values) {}

class GenericInspector {
    static void inspect() {
        RecordComponent c = Names.class.getRecordComponents()[0];
        Type type = c.getGenericType();

        if (type instanceof ParameterizedType p) {
            System.out.println(p.getRawType().getTypeName());
            System.out.println(p.getActualTypeArguments()[0].getTypeName());
        }
    }
}
~~~

This illustrative snippet needs `import java.util.List` when placed in a standalone file. When `GenericInspector.inspect()` is called, the two lines are `java.util.List` and `java.lang.String`.

For `TypeVariable<?>`, bounds can contain other types rather than necessarily a simple `Class`. For wildcard `? extends T`, read upper bounds via `WildcardType.getUpperBounds()`; for `? super T`, read lower bounds via `getLowerBounds()`. General-purpose processing code should check the exact type form before casting.

## 5. What Is `AnnotatedType` and How Does It Differ from Component Annotations?

Java supports annotations placed at **type-use positions**, not only on a field, method, or record component declaration. For example:

~~~java
record Sample<T>(
        @Column("items") List<@TypeHint("element") T> items
) {}
~~~

This is an **illustrative excerpt**: `Column` and `TypeHint` must be defined beforehand (Section 6 provides the complete program).

The two annotations serve different purposes:

- `@Column("items")` is attached to the **component declaration**. If the annotation has `@Target(RECORD_COMPONENT)` and `@Retention(RUNTIME)`, query it via `component.getAnnotation(Column.class)` or `getDeclaredAnnotations()`.
- `@TypeHint("element")` is attached to the **use of type `T`** inside the generic argument of `List`. If it has `@Target(TYPE_USE)` and `@Retention(RUNTIME)`, it must be read from **`component.getAnnotatedType()`**, then navigating down to the generic argument.

### 5.1. Two Separate Metadata Locations

An annotation on a component **is not the same as** an annotation on a type use. `RecordComponent.getAnnotations()` and `getDeclaredAnnotations()` represent **declaration annotations** on the component. To read **type-use annotations**, use `getAnnotatedType().getAnnotations()` on the exact type node of interest.

Both kinds of metadata can coexist in the same declaration. Java also defines rules for propagating annotations from a record component to the corresponding field/accessor/constructor parameter according to appropriate `@Target` settings; propagation depends on the annotation type and member declarations. To inspect the **original component**, do not guess metadata from fields or accessors: read `RecordComponent`.

### 5.2. Why Is `@Retention(RUNTIME)` Required?

An annotation must have `RUNTIME` retention to appear in Reflection while the program runs. The default retention is `CLASS`, so do not deduce "the annotation is in the source code, therefore `getAnnotation(...)` will definitely find it at runtime."

`@Target(TYPE_USE)` governs **whether an annotation can be placed at a type-use position**; `@Target(RECORD_COMPONENT)` governs **whether it can be placed on a record component declaration**. These are distinct conditions. `TYPE_USE` also does not perform null checking or validation automatically: annotations are purely metadata, requiring a program or framework to read them and enforce rules.

### 5.3. Tree Structure of `AnnotatedType`

`AnnotatedType` is the root for several representations:

| Form | Additional API | Example |
| --- | --- | --- |
| `AnnotatedParameterizedType` | `getAnnotatedActualTypeArguments()` | `List<@TypeHint T>` |
| `AnnotatedTypeVariable` | `getAnnotatedBounds()` | Use of type variable `T` with related bounds |
| `AnnotatedWildcardType` | `getAnnotatedUpperBounds()`, `getAnnotatedLowerBounds()` | `@TypeHint ? extends T` |
| `AnnotatedArrayType` | `getAnnotatedGenericComponentType()` | `T @TypeHint []` |
| Simple `AnnotatedType` | `getType()`, `getAnnotations()` | `@TypeHint String` |

**Read an annotation at the exact level where it sits**. In `List<@TypeHint String>`, the annotation sits on **`String`**, not on the outer `List` object. In `T @TypeHint []`, the annotation sits on the annotated **array dimension**; to reach element type `T`, call `getAnnotatedGenericComponentType()`.

## 6. Complete Example (Java 17+): Generics, Annotated Wildcards, and Generic Arrays

Save the entire program below to **`RecordGenericReflectionDemo.java`**. The example uses two separate annotations: `Column` for record component declarations and `TypeHint` for type-use positions. It also demonstrates **generic type erasure** at runtime.

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedArrayType;
import java.lang.reflect.AnnotatedParameterizedType;
import java.lang.reflect.AnnotatedType;
import java.lang.reflect.AnnotatedWildcardType;
import java.lang.reflect.GenericArrayType;
import java.lang.reflect.RecordComponent;
import java.lang.reflect.TypeVariable;
import java.util.List;
import java.util.Map;

public class RecordGenericReflectionDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.RECORD_COMPONENT)
    public @interface Column {
        String value();
    }

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE_USE)
    public @interface TypeHint {
        String value();
    }

    public record Report<T extends Number>(
            @Column("items") List<@TypeHint("element") T> items,
            @Column("latest") @TypeHint("component") T latest,
            @Column("history") Map<String, List<@TypeHint("wildcard") ? extends T>> history
    ) {
    }

    public record GenericArray<T>(T @TypeHint("array") [] values) {
    }

    public static void main(String[] args) {
        Class<?> clazz = Report.class;
        System.out.println("Record: " + clazz.isRecord());

        for (RecordComponent component : clazz.getRecordComponents()) {
            System.out.println(component.getName()
                    + " | erased=" + component.getType().getTypeName()
                    + " | generic=" + component.getGenericType().getTypeName()
                    + " | column=" + component.getAnnotation(Column.class).value());
        }

        RecordComponent[] components = clazz.getRecordComponents();
        AnnotatedParameterizedType itemsType =
                (AnnotatedParameterizedType) components[0].getAnnotatedType();
        AnnotatedType elementType = itemsType.getAnnotatedActualTypeArguments()[0];
        System.out.println("Element hint: "
                + elementType.getAnnotation(TypeHint.class).value());

        System.out.println("Latest is TypeVariable: "
                + (components[1].getGenericType() instanceof TypeVariable<?>));
        System.out.println("Latest type hint: "
                + components[1].getAnnotatedType().getAnnotation(TypeHint.class).value());

        AnnotatedParameterizedType mapType =
                (AnnotatedParameterizedType) components[2].getAnnotatedType();
        AnnotatedParameterizedType nestedList =
                (AnnotatedParameterizedType) mapType.getAnnotatedActualTypeArguments()[1];
        AnnotatedWildcardType wildcard =
                (AnnotatedWildcardType) nestedList.getAnnotatedActualTypeArguments()[0];

        System.out.println("Wildcard hint: "
                + wildcard.getAnnotation(TypeHint.class).value());
        System.out.println("Wildcard upper bound: "
                + wildcard.getAnnotatedUpperBounds()[0].getType().getTypeName());
        System.out.println("TypeHint is declaration annotation: "
                + (components[0].getAnnotation(TypeHint.class) != null));

        RecordComponent arrayComponent =
                GenericArray.class.getRecordComponents()[0];
        System.out.println("Generic array type: "
                + (arrayComponent.getGenericType() instanceof GenericArrayType));
        System.out.println("Annotated array type: "
                + (arrayComponent.getAnnotatedType() instanceof AnnotatedArrayType));
        System.out.println("Array dimension hint: "
                + arrayComponent.getAnnotatedType().getAnnotation(TypeHint.class).value());
        System.out.println("Array element type: "
                + ((AnnotatedArrayType) arrayComponent.getAnnotatedType())
                        .getAnnotatedGenericComponentType().getType().getTypeName());

        Report<Integer> instance = new Report<>(List.of(1), 1, Map.of());
        System.out.println("Record type variable: "
                + clazz.getTypeParameters()[0].getName());
        System.out.println("Runtime instance class: "
                + instance.getClass().getSimpleName());
        System.out.println("Nonrecord components null: "
                + (String.class.getRecordComponents() == null));
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac -encoding UTF-8 --release 17 RecordGenericReflectionDemo.java
java RecordGenericReflectionDemo
~~~

**Exact verified stdout:**

~~~text
Record: true
items | erased=java.util.List | generic=java.util.List<T> | column=items
latest | erased=java.lang.Number | generic=T | column=latest
history | erased=java.util.Map | generic=java.util.Map<java.lang.String, java.util.List<? extends T>> | column=history
Element hint: element
Latest is TypeVariable: true
Latest type hint: component
Wildcard hint: wildcard
Wildcard upper bound: T
TypeHint is declaration annotation: false
Generic array type: true
Annotated array type: true
Array dimension hint: array
Array element type: T
Record type variable: T
Runtime instance class: Report
Nonrecord components null: true
~~~

The example compiled cleanly with `javac --release 17` and produced the exact stdout shown above.

## 7. Explaining Each Output of the Program

### 7.1. `items`: Generic Type with an Annotation on Argument `T`

Header:

~~~java
@Column("items") List<@TypeHint("element") T> items
~~~

Reflection reveals:

- `getType().getTypeName()` is `java.util.List`. This is the **erased type**.
- `getGenericType().getTypeName()` is `java.util.List<T>`. This is the **generic declaration**.
- `getAnnotation(Column.class).value()` is `items` because `Column` is attached to the declaration and retained at runtime.
- `getAnnotatedType()` represents `List<@TypeHint T>`; at the outer node, the object is typically an `AnnotatedParameterizedType`.
- `getAnnotatedActualTypeArguments()[0]` enters the **first type argument** (`T`); calling `getAnnotation(TypeHint.class)` at this node retrieves `element`.

Calling `component.getAnnotation(TypeHint.class)` alone returns `null` because `TypeHint` has `@Target(TYPE_USE)`, not a component declaration annotation.

### 7.2. `latest`: Bounded Type Variable

Header:

~~~java
@Column("latest") @TypeHint("component") T latest
~~~

`T extends Number` is a type parameter of `Report`. Therefore:

- `getType()` yields `Number.class`: erasure of `T` takes the **first upper bound** `Number`.
- `getGenericType()` yields a `TypeVariable<?>` named `T`, and **does not automatically turn into `Integer`** when an instance is constructed with `Report<Integer>`.
- `getAnnotatedType().getAnnotation(TypeHint.class)` reads the annotation on the **use of type `T`** at the component itself, returning `component`.

`@TypeHint("component")` is metadata for **how `T` is used at this component**. It does not turn `T` into a new type or add any runtime constraint.

### 7.3. `history`: Type-Use Annotation on a Nested Wildcard

Header:

~~~java
@Column("history") Map<String, List<@TypeHint("wildcard") ? extends T>> history
~~~

The generic layers are:

~~~text
Map<String, List<? extends T>>
  └─ argument[1] → List<? extends T>
                       └─ argument[0] → ? extends T
                                         └─ upper bound → T
~~~

The reflection code walks through three exact steps:

1. Outer `Map` → `AnnotatedParameterizedType`.
2. Second argument (`List`) → nested `AnnotatedParameterizedType`.
3. First argument of `List` (`? extends T`) → `AnnotatedWildcardType`. The `@TypeHint("wildcard")` annotation sits on the **wildcard node**, so it is read directly from this node.

`wildcard.getAnnotatedUpperBounds()[0].getType().getTypeName()` returns `T` because the wildcard's upper bound is that type variable. Do not confuse an annotation on the wildcard with an annotation on the upper bound: they are **two different syntactic positions**.

### 7.4. `GenericArray<T>`: Generic Array

Header:

~~~java
public record GenericArray<T>(T @TypeHint("array") [] values) {}
~~~

- `getGenericType() instanceof GenericArrayType` is `true` because the component has type `T[]` with a generic element.
- `getAnnotatedType() instanceof AnnotatedArrayType` is `true` because this is an array form in the annotated type tree.
- `getAnnotatedType().getAnnotation(TypeHint.class)` receives `array`, because the annotation is attached **to the array dimension** per `T @TypeHint("array") []`.
- `getAnnotatedGenericComponentType().getType().getTypeName()` returns `T`, which is the element type.
- `getType()` of the component is the erased array type (here `Object[]` because `T` has no explicit bound).

For multi-dimensional arrays, each array level can carry its own annotations; you must traverse `getAnnotatedGenericComponentType()` step by step rather than looking only at a single annotation on the outermost level.

### 7.5. A Generic Record Instance Does Not Tell You `Integer` via `getClass()`

Even when creating:

~~~java
Report<Integer> instance = new Report<>(List.of(1), 1, Map.of());
~~~

`instance.getClass()` still represents **class `Report`**. Header metadata still says `T`; it does not become `Integer` merely because an instance uses `Report<Integer>`. This is a consequence of **type erasure**.

To infer concrete types in a serializer/schema system, you sometimes must inspect a **parameterized type declaration site** on a field, method return type, or input provided by a framework, and build a `T -> Integer` mapping. Calling `getRecordComponents()` on `Report.class` alone **is not enough** to know each instance's type arguments.

## 8. Exploring and Handling `Type` / `AnnotatedType` Safely

### 8.1. Looking Up Components by Name Instead of Hardcoding Indices

The practical example above uses `components[0]`, `components[1]`, `components[2]` to illustrate on a known header. In a library supporting arbitrary records, look up components by name:

~~~java
static RecordComponent findComponent(Class<?> type, String name) {
    if (!type.isRecord()) {
        throw new IllegalArgumentException("Not a record: " + type.getName());
    }
    for (RecordComponent component : type.getRecordComponents()) {
        if (component.getName().equals(name)) {
            return component;
        }
    }
    throw new IllegalArgumentException("Missing component: " + name);
}
~~~

This is an **illustrative method**, requiring `import java.lang.reflect.RecordComponent` and placement in an appropriate class. It does not assume which index a component occupies, and gives a clear error on invalid input.

### 8.2. Always Check the Type Kind Before Casting

~~~java
AnnotatedType annotated = component.getAnnotatedType();

if (annotated instanceof AnnotatedParameterizedType p) {
    AnnotatedType[] args = p.getAnnotatedActualTypeArguments();
    // Descend into args nodes when reading type-use annotations.
} else if (annotated instanceof AnnotatedArrayType a) {
    AnnotatedType element = a.getAnnotatedGenericComponentType();
} else if (annotated instanceof AnnotatedWildcardType w) {
    AnnotatedType[] upper = w.getAnnotatedUpperBounds();
}
~~~

This is an **illustrative snippet** inside a method having variable `component` of type `RecordComponent` and appropriate `java.lang.reflect.*` imports. Not every `AnnotatedType` is an `AnnotatedParameterizedType`. Casting rashly throws `ClassCastException` on simple, array, wildcard, or type-variable components.

When handling a general **nested generic tree**, you can write a recursive function across the specialized interfaces, but you must avoid infinite loops when a type variable has self-referential bounds, such as `T extends Comparable<T>`. For specific tasks, traversing only the branches you need to read is usually easier to control.

### 8.3. Reading Annotations at the Right Level

The following two lines ask two different questions:

~~~java
// Queries an annotation attached to the component declaration.
Column declaration = component.getAnnotation(Column.class);

// Queries an annotation on the outermost type of the component.
TypeHint topLevelTypeUse =
        component.getAnnotatedType().getAnnotation(TypeHint.class);
~~~

If the annotation is in `List<@TypeHint String>`, `topLevelTypeUse` can be `null` even though the annotation exists inside the generic argument. You must use `AnnotatedParameterizedType.getAnnotatedActualTypeArguments()` to enter the **`String` node**.

Note: this code is an **illustrative excerpt** using `Column`, `TypeHint`, and `component` already declared in the complete program.

## 9. Practical Applications

### 9.1. Schema Generators

A schema generator can iterate through components in header order, obtain names via `getName()`, generic structure via `getGenericType()`, and then inspect runtime annotations to determine column names or data rules.

For example, with `List<T>`, if you only use `getType() == List.class`, the schema loses information about `T`. When the declaration is `List<String>`, `ParameterizedType` preserves `String`. When it is `List<T>`, the system must preserve or resolve `T` from the generic context.

### 9.2. Layered Annotation Inspection

A type-checking tool can place annotations on:
- **Component declaration**, e.g. `@Column("items")` to specify mapping.
- **Outer type use**, e.g. `@TypeHint T value` to express a rule on how the component's type is used.
- **Inner type use**, e.g. `List<@TypeHint String>`.
- **Wildcard or array**, e.g. `List<@TypeHint ? extends Number>` and `String @TypeHint []`.

Simply calling `getAnnotations()` on the component is insufficient if the system needs to see annotations on **deeply nested type parameters**. However, annotations only store metadata; validation only happens when code/frameworks read them and apply the corresponding rules.

### 9.3. Mapping and Serialization Should Not Assume All Generics Are Concrete

With `Report<T>`, the metadata has `T` and `? extends T`. A mapper that needs the actual element type must retain type-variable substitution context. Do not guess that `T` is `Integer` from a single value passing through a method, because that relationship is not stored directly on the record's `Class`.

## 10. Common Mistakes and How to Fix Them

| Error | Cause | Fix |
| --- | --- | --- |
| Calling `getRecordComponents()` on a regular class and iterating directly | Non-record classes return `null` | Check `isRecord()` or `null` first |
| `(Class<?>) component.getGenericType()` on `List<T>` | The generic type is `ParameterizedType`, not `Class` | Check `instanceof ParameterizedType` and read type args |
| `getType()` returns `Number` when expecting `Integer` | `T extends Number` erases to its bound | Read `getGenericType()` and resolve the type variable from declaration context |
| Checking `getAnnotations()` and not finding `@TypeHint` | Querying declaration annotations when the annotation is `TYPE_USE` | Read `getAnnotatedType()` at the corresponding node |
| Calling `getAnnotatedType().getAnnotation(...)` only once | The annotation may be deeper inside `List<...>` arguments | Traverse `AnnotatedParameterizedType` and nested types |
| Forgetting `@Retention(RUNTIME)` | The annotation is unavailable to runtime reflection | Define proper retention when runtime reflection is needed |
| Placing `@Target(RECORD_COMPONENT)` and expecting it on a type argument | That target applies to the component declaration | Use `TYPE_USE` for type positions |
| Casting every `AnnotatedType` to `AnnotatedParameterizedType` | Array, wildcard, type variable, and simple types also exist | Use `instanceof` before casting |
| Taking `Report.class` and expecting to see `Integer` from an instance | Generics undergo erasure; class metadata only knows `T` | Obtain parameterized types from a declaration site with full context |
| Treating an annotation as automatic null checking | Annotations only describe metadata | Integrate a validator or explicit check logic |
| Reading a type-use annotation on a wildcard instead of its bound, or vice versa | Different nodes in the tree | Read the right `AnnotatedWildcardType` and bounds |

## 11. Self-Check Exercises

Consider the record:

~~~java
import java.util.List;

record Container<T extends CharSequence>(
        List<T> values,
        T primary,
        List<? super T> output
) {}
~~~

1. `values`: what type does `getType()` return? What does `getGenericType()` represent?
2. `primary`: does `getType()` return `CharSequence.class` or `String.class`? Why?
3. `output`: what kind of type is the first type argument when retrieved from `ParameterizedType`?
4. If you instantiate `new Container<String>(...)`, does `Container.class.getRecordComponents()` automatically turn `T` into `String`?
5. If you add an annotation that only has `@Target(TYPE_USE)` inside `List<...>`, should you call `getAnnotation(...)` on `RecordComponent` or traverse `getAnnotatedType()`?

**Answers and Explanations:**

1. `values` has erasure `List.class`, while `getGenericType()` represents `List<T>`.
2. `primary` has erasure `CharSequence.class` because the upper bound is `CharSequence`; `T` does not automatically become `String`.
3. `? super T` is a `WildcardType`; it has lower bound `T`. When using annotated reflection, the corresponding node can be `AnnotatedWildcardType`.
4. No. `Container.class` keeps type parameter `T` in the class declaration and does not store per-instance concrete type bindings.
5. Use `getAnnotatedType()` and navigate to the corresponding generic argument. `RecordComponent.getAnnotation(...)` serves **declaration** annotations.

## 12. Key Takeaways

- `getType()` gives the **erased type** as a `Class<?>`.
- `getGenericType()` gives a **`Type`**, preserving generic structure such as `List<T>`, `? extends T`, `T[]`.
- `getAnnotatedType()` gives an **`AnnotatedType`**, allowing you to read type-use annotations across **the entire type tree**, including generic arguments, wildcards, bounds, and array dimensions.
- `getAnnotation(...)` on `RecordComponent` is for component **declaration annotations**; it does not replace `getAnnotatedType()`.
- To appear at runtime, an annotation needs appropriate retention, typically `@Retention(RUNTIME)`; `TYPE_USE` and `RECORD_COMPONENT` serve distinct roles.
- Generic records follow **type erasure**: `Report<Integer>` does not turn `Report.class` metadata into `Report<Integer>`.
- Before reading metadata, check `isRecord()` and the kind of `Type` / `AnnotatedType`; in general-purpose libraries, locate components by name or metadata rather than hardcoding indices.

**Official Sources:**
- [Java SE 17 — `java.lang.reflect.RecordComponent`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/RecordComponent.html).
- [Java SE 17 — `AnnotatedType`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/AnnotatedType.html).
- [Java SE 17 — `AnnotatedParameterizedType`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/AnnotatedParameterizedType.html), [`AnnotatedWildcardType`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/AnnotatedWildcardType.html), and [`AnnotatedArrayType`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/AnnotatedArrayType.html).
- [Java SE 17 — Record Classes](https://docs.oracle.com/en/java/javase/17/language/records.html), including component structure and annotation rules.
- [Java Language Specification SE 25 — §8.10 Record Classes](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10).
