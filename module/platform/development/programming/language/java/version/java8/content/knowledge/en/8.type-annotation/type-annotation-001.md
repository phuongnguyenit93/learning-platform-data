# Type-use Annotations in Java 8

## 1. Concept

Since Java 8, **type-use annotations** allow placing annotations on **a use of a type** (*type context*), alongside the traditional annotation style that marks a **declaration**. This mechanism originates from JSR 308 and **still applies in modern Java**. It supports adding descriptive metadata to field types, parameters, return types, generic arguments, wildcard bounds, array components/levels, casts, and other type positions. Do not use deprecated APIs to implement this feature.

For example, suppose `@Mark` is declared with `@Target(TYPE_USE)`:

```java
@Mark("outer") List<String> first;
List<@Mark("element") String> second;
```

These two lines are **illustrative fields in a class**, with `List` imported. The first line marks the **List** type; the second marks the **String type used as a generic argument**. Those are two different annotation positions even though both fields remain `List<String>` under the default generic type system.

After this lesson, you will be able to:

- Distinguish declaration annotations from type-use annotations.
- Define custom annotations using `@Target(ElementType.TYPE_USE)`, `TYPE_PARAMETER`, and `@Retention`.
- Place markers at the right positions in generics, wildcards, arrays, return/parameter types, casts, `implements`, and `extends`.
- Read metadata using `AnnotatedType` and the Java 8 reflection APIs.
- Understand why a custom-defined annotation does not automatically make `javac` check nullness or taint.
- Identify the limits of retention, type erasure, reflection, and common mistakes when designing library contracts.

## 2. Declaration Annotations and Type Annotations Differ

An annotation intended for field declarations:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;

@Target(ElementType.FIELD)
@interface FieldTag { }

class Example {
    @FieldTag String name;
}
```

`@FieldTag` is attached to the **declaration of field `name`**, because of `@Target(FIELD)`. It is not allowed as `List<@FieldTag String>`: a generic type argument is not a field declaration.

An annotation intended for a use of a type:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Target;
import java.util.List;

@Target(ElementType.TYPE_USE)
@interface TypeTag { }

class Example {
    @TypeTag String name;
    List<@TypeTag String> names;
}
```

In the second example, `TypeTag` marks the **String type**, whether as a field type or a type argument. The JLS specifies that in certain syntactic positions, an annotation may apply to a declaration, a type-use, or **both** depending on `@Target`. Therefore, when using reflection:

- `Field.getAnnotation(X.class)` looks up the annotation on the **declaration**.
- `Field.getAnnotatedType().getAnnotation(X.class)` looks up the annotation on the **type-use of the field**.
- The two queries cannot be arbitrarily substituted for each other.

This is a difference in **metadata location**, not a new generic type. `List<@TypeTag String>` does not automatically become a runtime class distinct from `List<String>`, and Java does not automatically validate data based on the `TypeTag` string.

## 3. Declaring a Type-use Annotation Properly

An easy-to-use definition for learning examples:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE_USE, ElementType.TYPE_PARAMETER})
@interface Mark {
    String value();
}
```

Roles:

- **`TYPE_USE`** allows the annotation in **type contexts**: type arguments `<String>`, return/parameter types, array levels, casts, wildcard bounds, and other type-use positions. According to the Javadoc/JLS, this target also covers certain declaration contexts, including class/interface declarations and type-parameter declarations.
- **`TYPE_PARAMETER`** allows marking **type parameter declarations** such as `T` in `class Box<@Mark("T") T>`. This differs from marking `String` at a use site such as `Box<@Mark("arg") String>`.
- **`TYPE`** is primarily for **class/interface/enum/annotation type declarations**; it does not replace `TYPE_USE` if you want to annotate `List<@X String>`.
- **`FIELD`**, **`METHOD`**, and **`PARAMETER`** target their respective declaration contexts. They are not synonymous with the type of the field/method/parameter.
- **`@Retention(RUNTIME)`** makes the annotation accessible via runtime reflection at positions supported by the API.

You can use `TYPE_USE` without separately declaring `TYPE_PARAMETER` in cases permitted by the language; declaring both as shown above makes the lesson's intent explicit. Not every production annotation needs every target.

| Purpose | Target |
| --- | --- |
| Field declaration | `FIELD` |
| Method declaration | `METHOD` |
| Formal parameter declaration | `PARAMETER` |
| Generic type parameter declaration `<T>` | `TYPE_PARAMETER` or `TYPE_USE` per JLS |
| Annotation on `List<@X String>` | `TYPE_USE` |
| Annotation on array component or dimension | `TYPE_USE` |
| Annotation on cast, wildcard bound, `implements` | `TYPE_USE` |

## 4. Retention: Until When Is Metadata Retained?

`@Target` controls where an annotation **may be written**; `@Retention` controls **how long the metadata persists**.

| `RetentionPolicy` | Meaning | Queryable via Java runtime reflection? |
| --- | --- | --- |
| `SOURCE` | Annotation is for source tools or annotation processing; not written to the class file | No |
| `CLASS` | Annotation is written to the class file per Java's contract, but not reflected like RUNTIME | No |
| `RUNTIME` | Annotation can be read at runtime through the appropriate reflection API | Yes |

**The default retention is `CLASS`** if `@Retention` is omitted. This is a very common mistake: a developer creates an `@Target(TYPE_USE)` annotation, then calls `Field.getAnnotatedType().getAnnotation(...)` and gets nothing. The cause may simply be that the annotation lacks `RUNTIME` retention, not that the type-use feature is broken.

Example of metadata needed only in the class file:

```java
@Retention(RetentionPolicy.CLASS)
@Target(ElementType.TYPE_USE)
@interface BuildMark { }
```

This is an illustrative annotation declaration with the corresponding imports. If a static analyzer needs to read class files, `CLASS` can be appropriate. If a **framework running in the JVM** must access the marker, `RUNTIME` is required (and the framework must use the right API).

Retention does not perform validation on its own, and `RUNTIME` does not turn an annotation into a `javac` rule either.

## 5. Type-use Positions to Master

### 5.1. Field, local, and parameter types

```java
class Sample {
    @Mark("field-type") String name;

    void rename(@Mark("input-type") String value) {
        @Mark("local-type") String cleaned = value.trim();
        name = cleaned;
    }
}
```

This is an illustrative class, assuming `Mark` has already been defined. All three annotations describe the **type being used**, not automatically the field/method/parameter declaration annotation. Type-use annotations on local variables or casts inside a method body may be retained as class-file metadata, but core reflection has no general API to traverse every expression in a method; a static analyzer or bytecode tooling may be required to inspect them.

### 5.2. Type parameter vs. type argument

```java
class Box<@Mark("decl-T") T> {
    java.util.List<@Mark("element-String") String> values;
}
```

`@Mark("decl-T")` belongs to the **declaration of T**. `@Mark("element-String")` belongs to the **use of String** as a type argument. Similarly, a client site `Box<@Mark("client-arg") String>` describes the type use at the client, without modifying the definition of `Box<T>`.

With nested generics:

```java
java.util.Map<@Mark("key") String,
        java.util.List<@Mark("item") Integer>> table;
```

This is an illustrative field. The markers on key and item reside at **two different nodes** of the type tree. When reading them, follow the type-argument path; do not read the annotation on the outer `Map` and conclude that all arguments are unannotated.

### 5.3. Wildcard bounds

```java
java.util.List<? extends @Mark("upper") Number> numbers;
java.util.List<? super @Mark("lower") Integer> integers;
```

The markers are on the **bound type**. Java's normal generic rules still apply: `? extends Number` is used when reading `Number` as a producer; `? super Integer` allows passing `Integer` as a consumer under the usual limits. `AnnotatedWildcardType` provides methods to inspect the upper/lower annotated bounds.

### 5.4. Arrays: annotation before the type vs. annotation at `[]`

```java
@Mark("component") String[] names;
String @Mark("array") [] labels;
String @Mark("outer") [] @Mark("inner") [] matrix;
```

All of these are illustrative fields. In type annotations:

- `@Mark String[]`: marker on the **component type `String`**.
- `String @Mark []`: marker on the **array type `String[]`**.
- `String @Mark [] @Mark []`: marks **different array levels** in `String[][]`.

When applying nullness analysis, the two assertions "the array reference is non-null" and "each `String` element is non-null" are **two different contracts**. Placing the annotation before `String` instead of near `[]` can cause the checker to misinterpret your intent.

Reflection supports traversing arrays via `AnnotatedArrayType` and `getAnnotatedGenericComponentType()`. For multidimensional arrays, you can continue traversing the component at each level.

### 5.5. Return, parameter, and type inheritance

```java
static @Mark("return") String normalize(
        @Mark("parameter") String value) {
    return value.trim();
}
```

This is an illustrative method inside a class. The first marker belongs to the **return type**, and the second belongs to the **formal parameter type**. Java core reflection provides `getAnnotatedReturnType()` and `getAnnotatedParameterTypes()` to read these positions.

With `implements`:

```java
class Job implements @Mark("interface") Runnable {
    @Override public void run() { }
}
```

This is a valid illustrative class. The marker is placed on the **use of the `Runnable` type in `implements`**, not on the `Runnable` class declaration in the JDK. You can use `Class.getAnnotatedInterfaces()` to read it. Type-use annotations can also be placed on the superclass type in `extends`.

### 5.6. Casts and object creation expressions

```java
Object value = "text";
String text = (@Mark("cast") String) value;
```

These are illustrative statements inside a method. The marker belongs to the **target type of the cast**; the cast is still checked according to normal JVM rules. If the object is not a `String`, the marker does not prevent `ClassCastException`. Certain type contexts in `new` and exception types can also be annotated according to JLS syntax and constraints.

**Do not confuse type-use metadata with automatic data protection mechanisms.**

## 6. Reading Type-use Annotations with Reflection

Java reflection provides **`AnnotatedType`**, representing a type use that may carry annotations:

| API | Which metadata does it read? |
| --- | --- |
| `Field.getAnnotatedType()` | The field's type |
| `Method.getAnnotatedReturnType()` | The return type |
| `Executable.getAnnotatedParameterTypes()` | Method/constructor parameter types |
| `Class.getAnnotatedSuperclass()` | The superclass type used in the declaration |
| `Class.getAnnotatedInterfaces()` | The interface types used in the declaration |
| `TypeVariable.getAnnotatedBounds()` | The bounds of a type variable |
| `AnnotatedParameterizedType.getAnnotatedActualTypeArguments()` | Generic type arguments |
| `AnnotatedArrayType.getAnnotatedGenericComponentType()` | Array component |
| `AnnotatedWildcardType.getAnnotatedUpperBounds()` | Wildcard upper bounds |
| `AnnotatedWildcardType.getAnnotatedLowerBounds()` | Wildcard lower bounds |
| `AnnotatedType.getAnnotation(Mark.class)` | Annotation at the **current type-use node** |

A field `List<@Mark("item") String>` does not necessarily have a marker on the **outer `List` node**. It resides at `getAnnotatedActualTypeArguments()[0]`. Type-level reflection must **traverse the type tree**, not just call `getAnnotation` on the root node.

Comparison:

```java
field.getAnnotation(Column.class); // Annotation on the field declaration.
field.getAnnotatedType();          // Metadata on the field's type.
field.getGenericType();            // Generic type; does not itself expose type-use markers.
```

The lines above are illustrative, assuming the variable `field` and the annotation `Column` already exist. An annotation can be configured to target both declaration and type-use; in that case the same source position can be reflected through different APIs per the JLS.

## 7. Standalone Java Program: Generics, Arrays, Implements, and Reflection

Create the file **`TypeUseDemo.java`**:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedArrayType;
import java.lang.reflect.AnnotatedParameterizedType;
import java.lang.reflect.AnnotatedType;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.Arrays;
import java.util.List;

public class TypeUseDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target({ElementType.TYPE_USE, ElementType.TYPE_PARAMETER})
    @interface Mark {
        String value();
    }

    static class Box<@Mark("type-parameter") T> {
        @Mark("list-type") List<@Mark("element-type") String> items;
        String @Mark("array-type") [] labels;

        Box(List<String> items) {
            this.items = items;
            this.labels = new String[]{"a", "b"};
        }
    }

    static class Job implements @Mark("interface-type") Runnable {
        @Override public void run() { }
    }

    static @Mark("return-type") String echo(
            @Mark("parameter-type") String text) {
        return text;
    }

    static String mark(AnnotatedType type) {
        Mark mark = type.getAnnotation(Mark.class);
        return mark == null ? "(none)" : mark.value();
    }

    public static void main(String[] args) throws Exception {
        Field items = Box.class.getDeclaredField("items");
        AnnotatedParameterizedType parameterized =
                (AnnotatedParameterizedType) items.getAnnotatedType();
        System.out.println("outer=" + mark(parameterized));
        System.out.println("element=" +
                mark(parameterized.getAnnotatedActualTypeArguments()[0]));

        AnnotatedArrayType array = (AnnotatedArrayType)
                Box.class.getDeclaredField("labels").getAnnotatedType();
        System.out.println("array=" + mark(array));

        System.out.println("typeParameter=" +
                Box.class.getTypeParameters()[0].getAnnotation(Mark.class).value());
        System.out.println("implements=" +
                mark(Job.class.getAnnotatedInterfaces()[0]));

        Method echo = TypeUseDemo.class.getDeclaredMethod("echo", String.class);
        System.out.println("return=" + mark(echo.getAnnotatedReturnType()));
        System.out.println("parameter=" + mark(echo.getAnnotatedParameterTypes()[0]));

        Box<String> box = new Box<>(Arrays.asList("alpha", "beta"));
        System.out.println("values=" + box.items + ", " + Arrays.toString(box.labels));
        System.out.println("echo=" + echo("ok"));
    }
}
```

Compile and run on JDK 17+; the code only uses APIs from Java 8:

```bash
javac TypeUseDemo.java
java TypeUseDemo
```

Exact stdout:

```text
outer=list-type
element=element-type
array=array-type
typeParameter=type-parameter
implements=interface-type
return=return-type
parameter=parameter-type
values=[alpha, beta], [a, b]
echo=ok
```

**Explanation of each output:**

1. `outer=list-type`: `getAnnotatedType()` on field `items` is an `AnnotatedParameterizedType` at the **outer `List` node**, where `@Mark("list-type")` is placed.
2. `element=element-type`: `getAnnotatedActualTypeArguments()[0]` accesses the type argument `String`, which has its own marker.
3. `array=array-type`: `String @Mark("array-type") []` places the marker at the array level, observed through `AnnotatedArrayType`.
4. `typeParameter=type-parameter`: `Box.class.getTypeParameters()[0]` is the declaration of `T`, whose annotation is retained until runtime.
5. `implements=interface-type`: `Job.class.getAnnotatedInterfaces()[0]` is the type-use of `Runnable` in the `implements` clause.
6. `return=return-type` and `parameter=parameter-type`: two separate paths to the return type and parameter type of `echo`.
7. `values=...` and `echo=ok`: the code processes lists and strings normally. `Mark` only enables reflection to read metadata; it does not alter how `List` or `String` behaves.

This is a **standalone program** that does not rely on external tools. It verifies where metadata resides and how to read it properly at runtime. In a real framework, check `instanceof AnnotatedParameterizedType` or the corresponding subtype before casting to avoid `ClassCastException` if a signature differs from expectations.

## 8. Type Erasure Does Not Make All Generic Metadata Disappear

Java generics use **type erasure**, yet class files can still store generic signatures and type-use annotation metadata in appropriate locations. It is important to distinguish:

- **The runtime class of an object**, such as `java.util.ArrayList`.
- **The generic type declared on a field/method**, such as `List<String>`.
- **The annotation attached to a type use in a signature**, such as `List<@Mark String>`.

A `String` instance **does not itself carry** markers from every place `String` was referenced. However, a framework that inspects a **field/method signature** can read `RUNTIME` markers at the exact position through `AnnotatedType`.

Java core reflection has a defined scope: field types, method return/parameter types, superclass/interfaces, generic type arguments, and annotated bounds have explicit APIs. Type-use metadata inside a **method body** (casts, local variables) may be present in the class file, but there is no unified reflection path through `Method` for every expression. A bytecode analyzer or source analyzer may be needed to inspect them.

With `CLASS` retention, a class-file tool can read the metadata by design, whereas Java runtime reflection is not required to expose that annotation.

## 9. Type-use Annotations and Static Analysis: Nullness, Taint, Immutability

Example of an annotation attached to a type:

```java
@Target(ElementType.TYPE_USE)
@interface NonNull { }
```

This is an example declaration requiring imports for `ElementType` and `Target`. If you only define `@NonNull` like this, standard `javac` **does not automatically forbid**:

```java
@NonNull String name = null;
```

In terms of syntactic annotation target, the line above can be a valid declaration inside a method/class; **no nullness rule exists yet** without an analyzer that understands `NonNull`.

To obtain meaningful guarantees:

1. **Define semantics:** does non-null apply to the array reference or each element, the generic argument or the collection object, input or return?
2. **Choose a checker/framework:** each tool has its own set of annotations and rules; a self-named `@NonNull` is not guaranteed to be compatible with a tool.
3. **Integrate into build/CI:** enable checking mode and run a **negative test** to confirm violations are actually detected.
4. **Validate data outside the type system:** databases, networks, reflection, and deserialization can still bring in invalid data; use runtime validation at boundaries when needed.
5. **Update APIs with discipline:** changing a type annotation in a public method, even without changing the Java descriptor, can still affect clients verified by a static checker.

Type-use annotations in modern Java can express nullness, taint/trust, ownership, units of measure, or other qualifiers, but **the specific meaning is not a built-in Java rule**. Corresponding documentation and tooling implementation are required.

## 10. Common Mistakes

| Mistake | Correct understanding |
| --- | --- |
| `@Target(FIELD)` and then writing `List<@X String>` | A type argument requires `TYPE_USE`, not a field declaration target. |
| Using `TYPE` instead of `TYPE_USE` | `TYPE` is mainly for type declarations and does not cover all type contexts. |
| Forgetting `@Retention(RUNTIME)` when intending to use reflection | Default is `CLASS`; runtime reflection requires appropriate retention. |
| Calling only `field.getAnnotation(X.class)` | For the field's type, use `field.getAnnotatedType()`; for type arguments, continue traversing the tree. |
| `getAnnotatedType().getAnnotation(X.class)` returns null on `List<@X String>` | The marker may be on the **`String` node**, not the `List` node. |
| Confusing `@X String[]` with `String @X []` | Annotating the component type differs from the array level. |
| Confusing `<@X T>` with `<@X String>` | Type-parameter declaration differs from type-argument use. |
| Expecting `@NonNull` to change Java's type system by itself | A custom annotation does not self-enforce; you must integrate a checker/validation. |
| Thinking `List<@X String>` is a different runtime class from `List<String>` | A type-use marker is metadata; it does not create a specialized JVM class. |
| Expecting every marker in a method body to be readable via core reflection | Some positions require a source/bytecode analyzer. |
| Using a marker as policy without documenting semantics | Callers and tools may interpret it differently; define a clear contract. |
| Changing a public API annotation without testing clients | Analyzers may report new errors even though the Java signature did not change. |

## 11. Exercises with Answers

**Question 1.** Which target is used to annotate `String` in `List<@X String>`?  
**Answer:** `TYPE_USE`, because this is a generic type argument.

**Question 2.** Where does `class C<@X T>` attach the marker?  
**Answer:** On the **type parameter declaration `T`**, not on a type argument when a client uses `C`.

**Question 3.** Do `@X String[] a` and `String @X [] a` refer to the same position?  
**No.** One marker is on the `String` component, and the other is on the array type.

**Question 4.** If an annotation has no `@Retention`, is Java runtime reflection guaranteed to see it?  
**No.** The default is `CLASS`, not `RUNTIME`.

**Question 5.** What must you do to retrieve the `@X` marker in `List<@X String>`?  
**Answer:** Access `AnnotatedParameterizedType.getAnnotatedActualTypeArguments()[0]` and read the annotation at the child node.

**Question 6.** Does `@NonNull String s = null;` automatically produce a compiler error?  
**No**, if you only created the annotation yourself without integrating a checker that understands its semantics.

**Question 7.** Which API reads an annotation on a method's return type?  
**Answer:** `Method.getAnnotatedReturnType()`.

**Question 8.** Which API can read the annotation in `implements @X Runnable`?  
**Answer:** `Class.getAnnotatedInterfaces()`.

**Question 9.** Is `List<@X String>` an independent JVM generic specialization?  
**No.** Annotations do not turn generics into new reified classes.

**Question 10.** Can changing a nullable marker to non-null in a public API affect clients?  
**Yes**, if a static analyzer or framework treats the marker as part of the contract.

## 12. Implementation Checklist and Summary

When designing an annotation, determine **whether you are marking a declaration or a type-use**, set the right `@Target`, follow the right **type path**, choose the right retention, document semantics, verify via compilation/reflection, and integrate a checker if data constraints are genuinely needed. For arrays and nested generics, inspect each level separately. For public APIs, treat markers as part of the tooling contract and test across version changes.

**In summary:** type-use annotations expand the ability to describe uses of types in Java 8 and remain in use in modern Java. `TYPE_USE` allows marking type contexts; `TYPE_PARAMETER` describes generic parameter declarations; `AnnotatedType` helps read runtime metadata appropriately. Annotations do not automatically enforce non-nullness or alter core Java types: enforcement depends on a **checker/framework that actually interprets the annotation**.

**Official references:**

- [JLS §9.7.4 — Where Annotations May Appear](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.7.4).
- [JLS §4.11 — Where Types Are Used](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.11).
- [`ElementType` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/ElementType.html).
- [`AnnotatedType` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedType.html).
- [`AnnotatedParameterizedType` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedParameterizedType.html).
- [`AnnotatedArrayType` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedArrayType.html).
