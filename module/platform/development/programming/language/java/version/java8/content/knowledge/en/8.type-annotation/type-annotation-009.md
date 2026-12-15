# AnnotatedType and Annotated Type Structures in Java

## Learning Objectives

In Java, `java.lang.reflect.AnnotatedType` represents **a use of a type that may carry annotations**, rather than merely a simple type name. Since Java 8, *type annotations* allow placing metadata across multiple levels of a type, such as `List<@Tag String>`, `Map<String, List<@Tag Integer>>`, `String @Tag []`, or `List<? extends @Tag Number>`. Reflection therefore needs a **structural tree of annotated types**, rather than just a string of type names.

This lesson focuses on APIs supported by modern Java:

- `AnnotatedType` and its relationship to `Type` and `AnnotatedElement`.
- `AnnotatedParameterizedType` for generic type arguments.
- `AnnotatedArrayType` for array types and each component level.
- `AnnotatedWildcardType` for `? extends` / `? super`.
- `AnnotatedTypeVariable` and `TypeVariable<?>` for type-variable use sites vs. type parameter declarations.
- `getAnnotatedOwnerType()` for owners of nested types in appropriate contexts.
- `Field`, `Method`, `Constructor`, `Class`, and reflection entry points.
- `@Target(TYPE_USE)`, `@Retention(RUNTIME)`, the limits of type erasure, and why annotations **do not enforce validation on their own**.

By the end, you will be able to write reflection code traversing multiple levels of generic types, verify annotations appear at the right positions, and pick the appropriate API instead of misreading declaration annotations.

## 1. From Type to AnnotatedType

Java has the `java.lang.reflect.Type` API to represent a type in the generic reflection system. Common representations include:

| `Type` | Structural example |
| --- | --- |
| `Class<?>` | `String`, `String[]`, `int` |
| `ParameterizedType` | `List<String>`, `Map<String, Integer>` |
| `TypeVariable<?>` | `T` in `class Box<T>` |
| `WildcardType` | `? extends Number` |
| `GenericArrayType` | `T[]` in generic declarations |

`Type` answers the question: **how is the type at this position structured?** Yet if you declare:

~~~java
java.util.List<@Mark String> labels;
~~~

`List<String>` describes the generic structure, while `@Mark` on **`String` is type-use metadata**. Reading only `field.getGenericType()` is insufficient to access that annotation via the annotated-type API.

`AnnotatedType` adds two important capabilities:

1. `getType()` returns the `Type` object representing the **underlying Java type** at that position.
2. Methods inherited from `AnnotatedElement` such as `getAnnotation(...)`, `getAnnotations()`, and `getDeclaredAnnotations()` retrieve **annotations on the current type-use position itself** (if metadata is suitably retained).

Example of obtaining an entry point:

~~~java
java.lang.reflect.Field field =
        Example.class.getDeclaredField("labels");

java.lang.reflect.Type genericType =
        field.getGenericType();

java.lang.reflect.AnnotatedType annotatedType =
        field.getAnnotatedType();
~~~

This is **illustrative code** assuming class `Example` has field `labels` in a context handling `ReflectiveOperationException`. `genericType` and `annotatedType` are two views of the **same declaration position**, not two types of two different variables.

**Do not confuse:** A type-use annotation does not automatically become a new Java type. In the standard type system, `List<@Mark String>` still has the underlying generic structure of `List<String>`; additional meaning of the marker requires analysis tooling or an application that knows how to read it.

## 2. @Target and @Retention: Two Independent Conditions

For an annotation to appear at a type-use position, it needs an appropriate target:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface Mark {
    String value();
}
~~~

- `TYPE_USE` allows using `@Mark` at type-annotating positions, including type arguments, bounds, field types, return types, parameter types, arrays, wildcards, and other JLS-permitted locations.
- `RUNTIME` retains the annotation in the class file and makes it accessible from Java reflection at positions supported by the API.
- `Mark.value()` is an element carrying a string so the examples can distinguish metadata levels.

If `@Retention` is **omitted**, the default is `RetentionPolicy.CLASS`. In that case the annotation usually stays in the class file yet is **not** accessible via standard runtime reflection. `RetentionPolicy.SOURCE` does not keep the annotation in the class file.

An annotation targeting `TYPE_PARAMETER` focuses strictly on **generic type parameter declarations** such as `<@DeclarationMark T>`; it does not replace `TYPE_USE` if you want to write `List<@Mark String>`. Note that per the JLS, `TYPE_USE` also covers certain type parameter declaration contexts; when writing analyzers, still distinguish **annotations at declarations** from **annotations at a type use**.

**Important:** Java SE does not enforce business rules automatically merely because markers named `@NonNull`, `@Positive`, or `@Safe` are present. `@Target` ensures syntactic placement validity; `@Retention` governs metadata storage/readability; a semantic checker or runtime code is what actually applies the rule.

## 3. The AnnotatedType Tree Differs from Type Name Strings

Consider:

~~~java
java.util.Map<
        @Mark("key") String,
        java.util.List<@Mark("element") Integer>
> counts;
~~~

Structurally this can be pictured as:

~~~text
AnnotatedParameterizedType: Map<String, List<Integer>>
  ├── annotated argument[0]: String
  │     └── @Mark("key")
  └── annotated argument[1]: List<Integer>
        └── annotated argument[0]: Integer
              └── @Mark("element")
~~~

Metadata on `String` **does not appear automatically** when you call `getAnnotations()` on the `Map` node. You must navigate to `getAnnotatedActualTypeArguments()[0]` to read `"key"`.

Similarly, `@Mark("element")` resides on `Integer` inside `List`, so you must:
1. Obtain the annotated type of field `counts`.
2. Cast the root node to `AnnotatedParameterizedType`.
3. Select the second type argument, `List<Integer>`.
4. Cast the `List` node to `AnnotatedParameterizedType`.
5. Select the first annotated type argument, `Integer`.
6. Call `getAnnotation(Mark.class)` on the `Integer` node.

**Do not format `getType().getTypeName()` into a string and search for `@Mark` inside it.** Annotations occupy dedicated positions in the reflection structure; parsing type names with regex often loses wildcard, array dimension, and owner type information.

## 4. The AnnotatedType Interface and Fundamental Methods

`AnnotatedType` resides in `java.lang.reflect` and extends `AnnotatedElement`. Essential entry points:

~~~java
AnnotatedType type = field.getAnnotatedType();

Type base = type.getType();
Mark mark = type.getAnnotation(Mark.class);
Annotation[] annotations = type.getAnnotations();
~~~

The lines above are **illustrative code** with required imports. Meaning:

- `getType()`: returns the underlying `Type`; for generic types this is typically a `ParameterizedType`.
- `getAnnotation(Mark.class)`: retrieves the marker **at the current node**, or `null` if absent.
- `getAnnotations()`: lists annotations of the node per the `AnnotatedElement` contract, **without automatically traversing child nodes**.
- `getAnnotatedOwnerType()`: queries the annotated owner type when the type structure has an applicable owner; check for `null` first.

An `AnnotatedType` is **not** an instance of `Class<?>`. An `AnnotatedType` represents **a use of a type described in a declaration**, whereas `Class<?>` typically represents a class/interface at runtime.

Subtypes are chosen based on the node's shape rather than guessed from annotations:

| Interface | Structural type | Specialized API |
| --- | --- | --- |
| `AnnotatedParameterizedType` | `List<String>`, `Map<K,V>` | `getAnnotatedActualTypeArguments()` |
| `AnnotatedArrayType` | `String[]`, `T[]` | `getAnnotatedGenericComponentType()` |
| `AnnotatedWildcardType` | `? extends Number`, `? super Integer` | `getAnnotatedUpperBounds()`, `getAnnotatedLowerBounds()` |
| `AnnotatedTypeVariable` | Use of type variable `T` | `getAnnotatedBounds()` |
| Plain `AnnotatedType` | Types like `String`, `Number`, primitives | `getType()`, reading current annotations |

**Not every `AnnotatedType` is an `AnnotatedParameterizedType`.** For example, a field `String text` may just be a plain node, so blind casting throws `ClassCastException`. In general-purpose tools, use `instanceof` checks before every cast.

## 5. AnnotatedParameterizedType: Stepping into Type Arguments

Suppose a field declares:

~~~java
java.util.List<@Mark("item") String> words;
~~~

You can read the annotation as follows:

~~~java
Field field = Example.class.getDeclaredField("words");

AnnotatedParameterizedType listType =
        (AnnotatedParameterizedType) field.getAnnotatedType();

AnnotatedType item =
        listType.getAnnotatedActualTypeArguments()[0];

Mark mark = item.getAnnotation(Mark.class);
System.out.println(mark.value()); // item
~~~

This is an **illustrative snippet** using class `Example` and appropriate imports. `getAnnotatedActualTypeArguments()` returns an array in the **order of type arguments** in the declaration. `List<E>` has one argument; `Map<K,V>` has two.

If an annotation is also placed on the **outer list type**:

~~~java
@Mark("list") java.util.List<@Mark("item") String> words;
~~~

then:
- `field.getAnnotatedType().getAnnotation(Mark.class)` gets `"list"`.
- `listType.getAnnotatedActualTypeArguments()[0].getAnnotation(Mark.class)` gets `"item"`.

The two positions have independent meanings: metadata about the **collection reference** does not automatically match metadata about **each element**. When applying a nullability checker, distinguish the constraint "list is non-null" from "elements are non-null", following the conventions of the checker in use.

### Multi-level nested generics

With `Map<String,List<@Mark Integer>>`, the second type argument of `Map` is itself an `AnnotatedParameterizedType`. Traverse **by structure**, not by counting `<` characters or text positions of generic names.

When an API has multiple wrapper layers such as `Optional<List<Map<String,Order>>>`, this traversal lets you identify whether an annotation belongs to **the entire wrapper, a type argument, or a deeper component**. Each layer must be read individually.

## 6. AnnotatedArrayType: Annotations on Components and Dimensions

Arrays create an easy point of confusion: type annotations can be placed **before the component type** or **on the array brackets**.

~~~java
@Mark("component") String @Mark("array") [] labels;
~~~

In the reflection structure:

- The array node is an `AnnotatedArrayType`; `getAnnotation(Mark.class)` on the array node can return `"array"`.
- `getAnnotatedGenericComponentType()` returns the node for component `String`; `getAnnotation(Mark.class)` on the component returns `"component"`.

They are two different positions. For a multidimensional array:

~~~java
String @Mark("outer") []
       @Mark("inner") [] matrix;
~~~

each call to `getAnnotatedGenericComponentType()` steps down **one component level**. A multidimensional array node can lead to the remaining array node, and then to the element type.

### Comparison with getGenericType()

~~~java
Type type = field.getGenericType();
AnnotatedType annotated = field.getAnnotatedType();
~~~

`type` may still describe a `Class<?>` representing `String[]`, yet type-use annotations on each level cannot be inferred from the array class name. Use `AnnotatedArrayType` to traverse the structure **along with annotations**.

### Important limitation

Java arrays can have multiple dimensions, yet there is no "annotation automatically applied to every runtime element". Markers on an array type or component describe metadata of the **type-use in the declaration**, without iterating over every array slot to validate at runtime. If an application needs to validate contents, run an appropriate checker or check at boundaries.

## 7. AnnotatedWildcardType: ? extends and ? super

Wildcards in generics provide type bounds:

~~~java
java.util.List<
        @Mark("wildcard") ? extends @Mark("upper") Number
> numbers;
~~~

Two independent positions:

- `@Mark("wildcard")` sits directly on the **wildcard use** `?`.
- `@Mark("upper")` sits on the **upper-bound type `Number`**.

To step into them:

~~~java
AnnotatedParameterizedType listType =
        (AnnotatedParameterizedType) field.getAnnotatedType();

AnnotatedWildcardType wildcard =
        (AnnotatedWildcardType)
                listType.getAnnotatedActualTypeArguments()[0];

Mark onWildcard = wildcard.getAnnotation(Mark.class);
Mark onBound = wildcard.getAnnotatedUpperBounds()[0]
                       .getAnnotation(Mark.class);
~~~

For `? super Integer`, use `getAnnotatedLowerBounds()` to inspect the explicit lower bound. For `? extends Number`, use `getAnnotatedUpperBounds()`. Do not assume both arrays are non-empty in every structure. For a wildcard with no explicit bound, Java still has the implicit default upper bound `Object`, yet **you should not assume the author declared an annotation on that bound**.

### Wildcards differ from type variables

- `? extends Number` is a **wildcard**: a type argument with a bound.
- `T extends Number` in `class Box<T extends Number>` is a **type parameter declaration**.
- `T` used as a field type, return type, or type argument is a **type-variable use**.

Reflect these positions through different APIs. Do not cast `AnnotatedWildcardType` to `AnnotatedTypeVariable` because the two structures are not identical.

## 8. AnnotatedTypeVariable and TypeVariable: Using and Declaring T

Example:

~~~java
@Target(ElementType.TYPE_PARAMETER)
@Retention(RetentionPolicy.RUNTIME)
@interface DeclMark {
    String value();
}

@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.RUNTIME)
@interface UseMark {
    String value();
}

class Box<
        @DeclMark("parameter") T
                extends @UseMark("bound") Number> {

    @UseMark("use-of-T") T current;
}
~~~

Here there are **three positions**:

1. `@DeclMark("parameter")` marks the **declaration of type parameter `T`**.
2. `@UseMark("bound")` marks the **type `Number` as `T`'s bound**.
3. `@UseMark("use-of-T")` marks the **use of type variable `T` as a field type**.

Appropriate reflection approach:

~~~java
TypeVariable<?> tv = Box.class.getTypeParameters()[0];
DeclMark declaration = tv.getAnnotation(DeclMark.class);

AnnotatedType bound = tv.getAnnotatedBounds()[0];
UseMark onBound = bound.getAnnotation(UseMark.class);

Field field = Box.class.getDeclaredField("current");
AnnotatedType usedType = field.getAnnotatedType();
UseMark onUse = usedType.getAnnotation(UseMark.class);
~~~

`tv` represents the **type parameter declaration**, while `usedType` represents the **type use at the field**. When a type use is a type variable, reflection provides `AnnotatedTypeVariable` to access annotated bound information of the type variable via `getAnnotatedBounds()`.

**Easy-to-miss detail:** An annotation on declaration `<@DeclMark T>` does not automatically appear on every use of `T`. Conversely, an annotation on field `@UseMark T current` does not automatically attach to the declaration `T`. Tool users must understand clearly where an annotation is published and what scope it applies to.

## 9. getAnnotatedOwnerType(): Nested Member Types

Some types have an **owner type**, such as an inner class associated with an enclosing class:

~~~java
class Outer<A> {
    class Inner<B> {
    }
}
~~~

A type use such as `Outer<String>.Inner<Integer>` contains both an **owner part `Outer<String>`** and a **member part `Inner<Integer>`**. In Java 9+, `AnnotatedType.getAnnotatedOwnerType()` allows querying the annotated owner type when the structure has an applicable owner.

Things to remember:

- A node can return `null` if it has no owner type.
- An owner type is not the same as a type argument: `getAnnotatedActualTypeArguments()` on `Inner` returns the type arguments of the reflected component, whereas `getAnnotatedOwnerType()` lets you trace the corresponding owner part.
- With deeply nested types, an owner can itself have another owner. A type walker should handle recursion and guard against `null`.
- Do not force the assumption that **every nested type has identical owner metadata** in all contexts; static nested classes, member classes, and local/anonymous types have different language rules.

Safe query example:

~~~java
AnnotatedType member = field.getAnnotatedType();
AnnotatedType owner = member.getAnnotatedOwnerType();

if (owner != null) {
    System.out.println(owner.getType().getTypeName());
}
~~~

This is **illustrative code** assuming `field` describes a valid member type. `getAnnotatedOwnerType()` exists in modern JDKs, yet **was not in all initial Java 8 APIs**: when compiling with `--release 8`, verify the `@since` level of this method and choose a compatible solution.

## 10. Reflection Entry Points to Know

You do not always start from `Field`. A program reading type annotations may need several entry points:

| Declaration site | Reflection API returning annotated type | What can be queried |
| --- | --- | --- |
| Field | `Field.getAnnotatedType()` | Field type |
| Method result | `Method.getAnnotatedReturnType()` | Return type |
| Method parameter types | `Method.getAnnotatedParameterTypes()` | Each parameter type |
| Method/constructor exceptions | `Executable.getAnnotatedExceptionTypes()` | Exception types declared in `throws` |
| Generic type parameter declaration | `Class.getTypeParameters()`, `Method.getTypeParameters()`, `Constructor.getTypeParameters()` | `TypeVariable<?>` of `<T>` |
| Bound of type variable | `TypeVariable.getAnnotatedBounds()` | Bound types |
| Superclass type | `Class.getAnnotatedSuperclass()` | Annotated superclass type |
| Superinterfaces | `Class.getAnnotatedInterfaces()` | Interface type-uses in `implements`/`extends` |
| Receiver type | `Executable.getAnnotatedReceiverType()` | Receiver type when an applicable receiver exists |

For constructors, parameter/exception types are retrieved from `Constructor<?>` since it extends `Executable`. `Method` is also an `Executable`.

### Distinguishing from declaration annotations

The following lookups are **not equivalent**:

~~~java
field.getAnnotation(Mark.class);
field.getAnnotatedType().getAnnotation(Mark.class);
~~~

The first call reads the **annotation attached to the field declaration**; the second reads the **annotation on the field type**. For `@Target(TYPE_USE)`, the second is the appropriate entry point.

Similarly:

~~~java
method.getParameterAnnotations();
method.getAnnotatedParameterTypes();
~~~

`getParameterAnnotations()` returns declaration annotations of **value parameters**; `getAnnotatedParameterTypes()` returns their annotated types. Different reflection APIs exist not because annotations have "different names", but because their syntactic positions genuinely differ.

## 11. Standalone Java 17+ Program: Traversing Parameterized, Nested, Wildcard, Array, and Bounds

Save the entire program as **`AnnotatedTypeStructureDemo.java`**.

~~~java
import java.io.IOException;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.AnnotatedArrayType;
import java.lang.reflect.AnnotatedParameterizedType;
import java.lang.reflect.AnnotatedType;
import java.lang.reflect.AnnotatedWildcardType;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.TypeVariable;
import java.util.List;
import java.util.Map;

public class AnnotatedTypeStructureDemo {

    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.TYPE_USE)
    @interface Tag {
        String value();
    }

    static class Sample<T extends @Tag("number-bound") Number> {

        @Tag("field-type")
        String title;

        List<@Tag("list-element") String> names;

        Map<String, List<@Tag("nested-element") Integer>> nested;

        @Tag("array-component")
        String @Tag("array-dimension") [] values;

        List<@Tag("wildcard") ? extends @Tag("upper-bound") Number>
                numbers;

        @Tag("return-list")
        List<@Tag("return-element") String> labels(
                @Tag("parameter-type") String input)
                throws @Tag("exception-type") IOException {
            return List.of(input);
        }
    }

    static String tag(AnnotatedType type) {
        Tag annotation = type.getAnnotation(Tag.class);
        return annotation == null ? "-" : annotation.value();
    }

    public static void main(String[] args)
            throws ReflectiveOperationException {

        Class<?> cls = Sample.class;

        Field title = cls.getDeclaredField("title");
        System.out.println("field=" +
                tag(title.getAnnotatedType()));

        Field names = cls.getDeclaredField("names");
        AnnotatedParameterizedType namesType =
                (AnnotatedParameterizedType) names.getAnnotatedType();
        System.out.println("list.element=" +
                tag(namesType.getAnnotatedActualTypeArguments()[0]));

        Field nested = cls.getDeclaredField("nested");
        AnnotatedParameterizedType mapType =
                (AnnotatedParameterizedType) nested.getAnnotatedType();
        AnnotatedParameterizedType listType =
                (AnnotatedParameterizedType)
                        mapType.getAnnotatedActualTypeArguments()[1];
        System.out.println("map.value.element=" +
                tag(listType.getAnnotatedActualTypeArguments()[0]));

        Field values = cls.getDeclaredField("values");
        AnnotatedArrayType arrayType =
                (AnnotatedArrayType) values.getAnnotatedType();
        System.out.println("array.dimension=" +
                tag(arrayType));
        System.out.println("array.component=" +
                tag(arrayType.getAnnotatedGenericComponentType()));

        Field numbers = cls.getDeclaredField("numbers");
        AnnotatedParameterizedType numberListType =
                (AnnotatedParameterizedType) numbers.getAnnotatedType();
        AnnotatedWildcardType wildcard =
                (AnnotatedWildcardType)
                        numberListType.getAnnotatedActualTypeArguments()[0];
        System.out.println("wildcard=" + tag(wildcard));
        System.out.println("wildcard.upper=" +
                tag(wildcard.getAnnotatedUpperBounds()[0]));

        TypeVariable<?> variable = cls.getTypeParameters()[0];
        System.out.println("variable=" + variable.getName());
        System.out.println("variable.bound=" +
                tag(variable.getAnnotatedBounds()[0]));

        Method method =
                cls.getDeclaredMethod("labels", String.class);

        AnnotatedParameterizedType returnType =
                (AnnotatedParameterizedType)
                        method.getAnnotatedReturnType();
        System.out.println("return=" + tag(returnType));
        System.out.println("return.element=" +
                tag(returnType.getAnnotatedActualTypeArguments()[0]));

        System.out.println("parameter=" +
                tag(method.getAnnotatedParameterTypes()[0]));
        System.out.println("throws=" +
                tag(method.getAnnotatedExceptionTypes()[0]));

        Sample<Integer> sample = new Sample<>();
        System.out.println("call=" + sample.labels("Java"));
    }
}
~~~

Compile and run with JDK 17+:

~~~bash
javac --release 17 AnnotatedTypeStructureDemo.java
java AnnotatedTypeStructureDemo
~~~

**Exact expected stdout:**

~~~text
field=field-type
list.element=list-element
map.value.element=nested-element
array.dimension=array-dimension
array.component=array-component
wildcard=wildcard
wildcard.upper=upper-bound
variable=T
variable.bound=number-bound
return=return-list
return.element=return-element
parameter=parameter-type
throws=exception-type
call=[Java]
~~~

### Program explanation

1. `Sample` has type parameter `T extends Number`; annotation `"number-bound"` sits on the **bound `Number`**, retrieved via `TypeVariable.getAnnotatedBounds()[0]`.
2. `title` receives `@Tag("field-type")` on the **field's `String` type**, so `Field.getAnnotatedType()` reads it.
3. `names` is `List<String>`, yet `"list-element"` sits on the **String type argument**, not on the `List` node. Hence `AnnotatedParameterizedType.getAnnotatedActualTypeArguments()[0]` must be used.
4. `nested` is `Map<String,List<Integer>>`; the second type argument of `Map` is `List<Integer>`, and the first type argument of `List` is the node containing `"nested-element"`.
5. `values` separates annotations on the **array dimension** and the **`String` component** via `AnnotatedArrayType`.
6. `numbers` places annotations on the wildcard `?` itself and on upper bound `Number`; `AnnotatedWildcardType` grants separate access.
7. `labels` returns `List<String>`; annotations on the `List` return type and on the `String` type argument are queried at two different levels.
8. The value parameter type of `labels` is read with `getAnnotatedParameterTypes()`; the exception type in `throws` is read with `getAnnotatedExceptionTypes()`.
9. The actual call `sample.labels("Java")` returns `List.of("Java")`; **annotations do not alter the result**.

The program uses `List.of` from **Java 9** and the `--release 17` compiler option. The core reflection interfaces for type annotations date from Java 8; when Java 8 support is required, check specifically which newer APIs were used. Do not rely on an old runtime solely because the feature was introduced in Java 8.

## 12. Metadata Checking Must Not Be Confused with Data Validation

Suppose an annotation named `@NonNull`:

~~~java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE_USE)
@interface NonNull {
}
~~~

And a field:

~~~java
@NonNull String name;
~~~

`javac` can compile even when `name` is unassigned and defaults to `null` for an instance field. **Annotations alone do not make the JVM automatically forbid null**.

There are at least three distinct concerns:

| Concern | Mechanism |
| --- | --- |
| Being allowed to write `@NonNull` on a type | `@Target(TYPE_USE)` |
| Metadata retained for reflection to read at runtime | `@Retention(RUNTIME)` |
| Catching null violations per contract | Static analysis/checker or validation that actually interprets the annotation |

Do not confuse "reflection found the marker" with "business rules are guaranteed". If no tool checks it, the marker is merely descriptive data.

### Collection nullability is a classic example

~~~java
@NonNull List<String> listA;
List<@NonNull String> listB;
~~~

Under the conventions of **a checker supporting nullness**, these two declarations can have different meanings:

- `listA` annotates the **list reference type**.
- `listB` annotates the **list element type**.

However, Java SE does not automatically assign non-null meaning to a marker you define. Draw exact conclusions only after checking the **specification of the annotation/checker in use**.

## 13. Traversing Types with instanceof: Safer Than Blind Casting

In the `Sample` example, the author already knew the specific fields. When writing a generic walker for many unknown types, avoid casting every node to `AnnotatedParameterizedType`.

Conceptual skeleton:

~~~java
static void inspect(AnnotatedType type) {
    System.out.println(type.getType().getTypeName());

    if (type instanceof AnnotatedParameterizedType) {
        AnnotatedParameterizedType parameterized =
                (AnnotatedParameterizedType) type;
        for (AnnotatedType argument :
                parameterized.getAnnotatedActualTypeArguments()) {
            inspect(argument);
        }
    } else if (type instanceof AnnotatedArrayType) {
        inspect(((AnnotatedArrayType) type)
                .getAnnotatedGenericComponentType());
    } else if (type instanceof AnnotatedWildcardType) {
        AnnotatedWildcardType wildcard =
                (AnnotatedWildcardType) type;
        for (AnnotatedType upper :
                wildcard.getAnnotatedUpperBounds()) {
            inspect(upper);
        }
        for (AnnotatedType lower :
                wildcard.getAnnotatedLowerBounds()) {
            inspect(lower);
        }
    }
}
~~~

This is **illustrative code requiring imports and an enclosing class**. To become a complete general walker, you also need to handle:

- `AnnotatedTypeVariable` and its bounds.
- `getAnnotatedOwnerType()`.
- Annotations directly on the **current node** before descending.
- Avoiding infinite recursion with self-referential bounds, such as `T extends Comparable<T>`.
- Representing node paths when reporting results, such as `Map.value.List.element`.
- The fact that type-use nodes can hold different metadata even when `getType()` looks similar.

**Warning about recursion:** Generic bounds can form a graph looping back to a type variable, rather than a finite tree under naive traversal. If you traverse bounds of `AnnotatedTypeVariable` as well, you may need a mechanism recording visited nodes/type-variables or traversal depth limits. Never run unbounded recursive loops in runtime introspection of large APIs.

## 14. AnnotatedTypeVariable: Differences Between Use-Site and Declaration-Site

Consider:

~~~java
@Target(ElementType.TYPE_PARAMETER)
@Retention(RetentionPolicy.RUNTIME)
@interface Param {
}

@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.RUNTIME)
@interface Use {
}

class Store<@Param T extends @Use Number> {
    @Use T value;
}
~~~

Three positions:

- `@Param` on **declaration `T`**: retrieved with `Store.class.getTypeParameters()[0].getAnnotation(Param.class)`.
- `@Use` on **bound `Number`**: retrieved with `Store.class.getTypeParameters()[0].getAnnotatedBounds()[0].getAnnotation(Use.class)`.
- `@Use` on **use-site `T` on the field**: retrieved with `Store.class.getDeclaredField("value").getAnnotatedType().getAnnotation(Use.class)`.

When reflecting the annotated type of field `value`, this node represents **a use of a type variable**, so it can be handled as an `AnnotatedTypeVariable`.

If you only read `field.getGenericType()`, you can obtain the `TypeVariable<?>` describing `T`, yet lose the ability to directly retrieve markers **on that specific field's use of `T`** the way `AnnotatedType` does. That is why both APIs exist side by side.

## 15. Owner Types and Nested Generics: Avoiding Wrong Conclusions

Nested generic syntax example:

~~~java
class Outer<A> {
    class Inner<B> {
    }
}
~~~

On a field typed `Outer<String>.Inner<Integer>`, the `Inner<Integer>` node can have an annotated owner for the `Outer<String>` part.

When analyzing:

~~~java
AnnotatedType type = field.getAnnotatedType();

AnnotatedType owner = type.getAnnotatedOwnerType();
if (owner != null) {
    // Read type annotations/structure on owner,
    // then inspect the member type part.
}
~~~

**Practical notes:**
- `getAnnotatedOwnerType()` returns the annotated owner **when applicable**; it does not fabricate an owner for type uses that have none.
- Annotations placed on the owner and annotations placed on the member are not synonymous.
- With nested parameterized types, do not confuse type arguments of the owner with type arguments of the member.
- When a nested type is static or not an inner member, the owner generic model must be read per JLS/Reflection API, rather than assuming every nested class captures outer type parameters.

If you run a reflection library across multiple JDK versions, note that `getAnnotatedOwnerType()` is an API of modern JDKs; there are `@since` differences compared to the original Java 8 API set. This lesson uses Java 17+ as the main code baseline.

## 16. Annotations on Return, Parameter, Receiver, and Exceptions

A method can contain type uses at many points:

~~~java
@Mark("result")
String convert(@Mark("input") String raw)
        throws @Mark("failure") java.io.IOException {
    return raw.strip();
}
~~~

This is an example in a class with `@Mark` and suitable imports; `String.strip()` is from Java 11. Reading:

~~~java
Method method =
        Example.class.getDeclaredMethod("convert", String.class);

AnnotatedType result = method.getAnnotatedReturnType();
AnnotatedType input = method.getAnnotatedParameterTypes()[0];
AnnotatedType failure = method.getAnnotatedExceptionTypes()[0];
~~~

If you need metadata on the **declaration** of a parameter such as `@SomeParameterAnnotation String raw` with an annotation targeting `PARAMETER`, the entry point differs:

~~~java
java.lang.annotation.Annotation[][] declared =
        method.getParameterAnnotations();
~~~

Both groups of reflection APIs can be important for frameworks, yet **are not identical in meaning**. An annotation with multiple targets can be stored at different declaration/type positions per JLS rules; when designing framework annotations, specify which API reads the data.

### Receiver type

Java has the concept of a receiver parameter in certain declaration contexts. Reflection `Executable.getAnnotatedReceiverType()` accesses the annotated receiver type when valid. This is a niche feature useful for static analyzers, though unnecessary for most business logic. Do not write receiver annotations just to replace `this` in method calls; read JLS `8.4.1` and syntactic constraints before using it.

## 17. Type Erasure: Annotated Types Are Not Runtime Reification

Java generics are primarily implemented through **type erasure**. At runtime, creating two objects:

~~~java
java.util.List<String> strings =
        new java.util.ArrayList<>();

java.util.List<Integer> integers =
        new java.util.ArrayList<>();
~~~

does not create two different `Class` objects for `ArrayList<String>` and `ArrayList<Integer>`. You cannot simply call `strings.getClass()` and expect to read the exact `String` type argument from the instance.

Reflection can read **declarations**:

~~~java
List<@Mark("element") String> data;
~~~

if the class file retains appropriate metadata and you have the corresponding `Field`. That does not mean type annotations are stored per **individual object** of the same runtime class.

Other limitations:

- Annotations with `RetentionPolicy.CLASS` can remain in the class file, yet standard Java runtime reflection does not expose them as `RUNTIME`.
- Annotations with `RetentionPolicy.SOURCE` serve source/compile-stage checks and do not remain via runtime reflection.
- Annotations with only declaration targets may not appear in `getAnnotatedType()` at the position you expect.
- Generic type signatures can retain information for a **declaration**, without reifying every generic instantiation occurring at runtime.
- Bytecode libraries and manipulators may have their own ways of reading metadata; verify their support rather than assuming they behave identically to Java reflection.

## 18. When to Use AnnotatedType in Real Applications?

Valuable scenarios:

1. **Static analysis/checkers**: discovering annotations placed at type arguments, array components, or bounds.
2. **Schema / serialization frameworks**: needing to determine metadata at declared generic levels when building schemas or validation; only do so if the framework has proper rules to read and interpret them.
3. **Public API analysis**: tools documenting type-use annotations on return types/parameters and nested generics.
4. **Explicitly designed runtime validation**: using annotation metadata as input to a real checking engine, without assuming reflection validates on its own.
5. **Tooling tests**: verifying markers sit at the right type-use paths after compiling/packaging/refactoring.

However, if you only need to check whether a field has a declaration annotation such as `@Deprecated` or a framework annotation on the field itself, `Field.getAnnotation(...)` can be more suitable. Do not turn every metadata need into a complex `AnnotatedType` traversal.

### Choosing retention matching your needs

If using Java reflection at runtime, `RUNTIME` is typically required. If processing only source with an annotation processor or compile-time checker, retention and consumption APIs differ; pushing markers to runtime may be unnecessary.

Additionally, the same annotation name such as `NonNull` from different libraries **does not guarantee identical semantics**. Verify package, version, target, retention, and the tool actually processing it.

## 19. Common Mistakes

| Mistake | Why is it wrong? | Correct approach |
| --- | --- | --- |
| `field.getAnnotation(Mark.class)` for an annotation on the field type | Confuses declaration annotation with type use | `field.getAnnotatedType().getAnnotation(...)` |
| Calling `getAnnotation` only on the `List` node | `String`'s annotation is on a child node | Use `AnnotatedParameterizedType.getAnnotatedActualTypeArguments()[0]` |
| Casting every node to `AnnotatedParameterizedType` | Node may be a class, array, wildcard, or type variable | Check with `instanceof` |
| Treating `@Mark String[]` and `String @Mark []` as the same | Component type and dimension differ | Use `AnnotatedArrayType` |
| Reading annotations on `T` declaration via field use | Declaration and use-site differ | Use `TypeVariable` or `AnnotatedTypeVariable` as appropriate |
| Expecting `@Retention(CLASS)` to appear in runtime reflection | `CLASS` does not guarantee reflection visibility | Use `RUNTIME` if reflection is needed |
| Treating `getType().getTypeName()` as full annotation structure | `Type` does not hold marker info per type-use path | Traverse `AnnotatedType` nodes |
| Assuming `@NonNull` is always enforced by `javac` | Java SE does not auto-interpret custom annotations | Use a checker with a clear contract |
| Accessing `getAnnotatedOwnerType()` without checking `null` | Not every type has an owner | Check before traversing |
| Traversing generic bounds without cycle detection | Bounds can self-reference, such as `T extends Comparable<T>` | Use a visited set / traversal limits |
| Thinking annotations turn `List<String>` into a separate runtime class | Generics still have type erasure | Separate declaration metadata from runtime objects |
| Testing only direct fields, skipping nested generics | Info sits in deeper nodes | Write tests for each type-use path |

## 20. Checklist for Implementing an Annotated-Type Reader

When implementing reflection code for a library or application, use this checklist:

1. **Identify the expected metadata location**: field declaration, field type, type argument, method return, generic bound, or receiver.
2. **Verify the annotation target**: `TYPE_USE` for type-uses; `TYPE_PARAMETER` for type-parameter declarations when needed.
3. **Verify retention**: runtime reflection requires `RUNTIME`.
4. **Pick the right entry point**: `getAnnotatedType()`, `getAnnotatedReturnType()`, `getAnnotatedParameterTypes()`, `getAnnotatedExceptionTypes()`, `getTypeParameters()`, or related methods.
5. **Traverse by node shape**: parameterized, array, wildcard, type variable, owner type.
6. **Read annotations at each node**; do not assume a parent's annotation applies automatically to children.
7. **Handle absent annotations**: `getAnnotation(...)` returns `null` when missing.
8. **Read bounds properly**: upper/lower wildcard, type-variable bounds; pay attention to declaration vs. use.
9. **Avoid unbounded recursion** on self-referential generic bounds.
10. **Test on the project's JDK/`--release` version**, especially when using methods added after Java 8.
11. **Separate metadata reading from applying semantic rules**: traversal only collects data, while a checker/validator decides their meaning.
12. **Inspect class files/packaging** when testing runtime annotations; missing annotations may be a retention, target, or build/instrumentation issue rather than a generic bug.

## 21. Practice Exercises

**Exercise 1 — One generic level.** Declare field `List<@Mark("item") String> values`. Write reflection code to retrieve `"item"`, and explain why checking annotations on the `List` node does not return it.

**Exercise 2 — Two generic levels.** Given `Map<String,List<@Mark("number") Integer>> numbers`, state the exact sequence of `getAnnotatedActualTypeArguments()` calls to retrieve the marker on `Integer`.

**Exercise 3 — Arrays.** Declare `@Mark("component") String @Mark("array") [] values`. Answer which node is `AnnotatedArrayType` and which node must be obtained via `getAnnotatedGenericComponentType()`.

**Exercise 4 — Wildcards.** With `List<@Mark("wildcard") ? extends @Mark("bound") Number>`, show the APIs reading the markers on `?` and on `Number`.

**Exercise 5 — Type variables.** Given `class Box<@DeclMark T extends @UseMark Number> { @UseMark T field; }`, read the markers at declaration `T`, bound `Number`, and use-site `T` using distinct APIs.

**Exercise 6 — Reflection from methods.** Write a method returning `List<@Mark String>` and taking `@Mark String`. Use `getAnnotatedReturnType()` and `getAnnotatedParameterTypes()` to read both positions.

**Exercise 7 — Retention.** Change the marker from `RUNTIME` to `CLASS`. Predict the result of `getAnnotation(Mark.class)`. Why can data still exist in the class file while runtime reflection misses it?

**Exercise 8 — Owner types.** Write nested inner class `Outer<A>.Inner<B>`. Query `getAnnotatedOwnerType()` on a field using that type, check for `null`, and inspect owner `Outer`. Distinguish type arguments `A` and `B`.

**Exercise 9 — Self-referential bounds.** Given `class E<T extends Comparable<T>>`, explain the risk of a recursive function traversing both `AnnotatedTypeVariable` and bounds without loop protection.

**Exercise 10 — Nullness semantics.** An application has `List<@NonNull String>` yet allows inserting `null`. Identify which part belongs to Java SE type checking and which part belongs to a semantic checker/runtime validation.

## 22. Key Takeaways

- **`AnnotatedType` = the structure of a type use + annotation metadata on that node itself.** `getType()` returns the underlying `Type`, yet cannot replace accessing annotations at each level.
- **`AnnotatedParameterizedType`** reads annotated type arguments; essential for `List<@Mark String>` and nested generics.
- **`AnnotatedArrayType`** lets you distinguish annotations on array dimensions from components.
- **`AnnotatedWildcardType`** provides annotated upper/lower bounds; annotations on the wildcard and annotations on bounds are two separate positions.
- **`AnnotatedTypeVariable` and `TypeVariable`** serve related yet distinct perspectives: a type-variable use vs. a type parameter declaration/bounds.
- **`getAnnotatedOwnerType()`** is for applicable owner types and requires `null` checks.
- **Reflection entry points must match annotation placement**: declaration annotations differ from annotations on field/return/parameter types.
- **`@Target(TYPE_USE)` permits syntactic placement, `@Retention(RUNTIME)` enables reflection reading**; neither enforces nullness or validation on its own.
- **Java generics are still subject to type erasure**. Reflection reads metadata of declarations rather than reifying every type argument of each runtime object.
- These structures remain applicable knowledge in modern Java; use the right JDK/API baseline and actual annotation-reading tools.

## 23. Official References

- Java SE 17 API, **AnnotatedType**: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/AnnotatedType.html
- Java SE 17 API, **AnnotatedParameterizedType**: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/AnnotatedParameterizedType.html
- Java SE 17 API, **AnnotatedArrayType**: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/AnnotatedArrayType.html
- Java SE 17 API, **AnnotatedWildcardType**: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/AnnotatedWildcardType.html
- Java SE 17 API, **AnnotatedTypeVariable**: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/AnnotatedTypeVariable.html
- Java SE 17 API, **TypeVariable**: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/TypeVariable.html
- Java SE 17 API, **AnnotatedElement**: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/AnnotatedElement.html
- Java SE 17 API, **ElementType** (`TYPE_USE`/`TYPE_PARAMETER`): https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/annotation/ElementType.html
- Java SE 17 API, **RetentionPolicy**: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/annotation/RetentionPolicy.html
- Java Language Specification, **`4.11 Where Types Are Used**: https://docs.oracle.com/javase/specs/jls/se17/html/jls-4.html#jls-4.11
- Java Language Specification, **`9.7 Annotations**: https://docs.oracle.com/javase/specs/jls/se17/html/jls-9.html#jls-9.7

For reflection tools to work reliably, start from the **specific type-use position**, traverse the right node in the structure, verify retention/target, and test metadata after compilation. Do not assume validation, type reification, or annotation propagation unless the Java system and checker contract confirm it.