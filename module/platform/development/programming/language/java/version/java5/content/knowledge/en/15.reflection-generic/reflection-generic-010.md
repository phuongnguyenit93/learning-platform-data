# Distinguishing getType() from getGenericType()

## 1. Problem: Same Field, Two Views of Its Type

Suppose a Java class declares these fields:

```java
import java.util.List;
import java.util.Map;

class ProductCatalog {
    private String name;
    private List<String> tags;
    private Map<String, List<Integer>> quantitiesByWarehouse;
}
```

If you use Reflection to read the type of the `tags` field, the two calls below return different kinds of information:

```java
import java.lang.reflect.Field;
import java.lang.reflect.Type;

Field field = ProductCatalog.class.getDeclaredField("tags");

Class<?> rawType = field.getType();  // java.util.List
Type genericType = field.getGenericType(); // java.util.List<java.lang.String>
```

- **`Field.getType()`** returns a `Class<?>` describing the field type after Java applies **type erasure**. For `List<String>`, that type is `List.class`; the `String` argument is no longer in the result.
- **`Field.getGenericType()`** returns a `java.lang.reflect.Type` describing the **declared type**, including generic information if the field has it. For `List<String>`, the return value is normally a `ParameterizedType` object whose raw type is `List` and type argument is `String`.

These two APIs are foundational for building data-model inspectors, serializers, dependency injection, and mappers that handle generic types. The generic mechanism and corresponding reflection APIs appeared in Java 5, and the core rules remain useful in modern Java.

This lesson belongs to the **Reflection generic** chapter of the `JAVA_VERSION_JAVA5` module. The focus is on reading **declared type information safely**, understanding limits caused by erasure, and distinguishing reflection results from the actual runtime types of objects.

## 2. Core Differences Between the Two Methods

Both `getType()` and `getGenericType()` are defined on `java.lang.reflect.Field`.

| Criterion | `Field.getType()` | `Field.getGenericType()` |
| --- | --- | --- |
| Return type | `Class<?>` | `Type` |
| Perspective | Java type at the erasure level | Declared type, preserving generic structure when present |
| Field `String name` | `String.class` | `String.class` |
| Field `List<String> tags` | `List.class` | `ParameterizedType` representing `List<String>` |
| Field `T value` with `T extends Number` | `Number.class` | `TypeVariable` representing `T` |
| Field `List<? extends Number> data` | `List.class` | `ParameterizedType` containing `WildcardType` |
| Field `List<String>[] groups` | Array class type `List[]` | `GenericArrayType` representing `List<String>[]` |
| When to use | Checking raw type, `isAssignableFrom`, primitive/array kinds | Reading type arguments, type variables, wildcards, and nested structures |

`getGenericType()` **is not guaranteed to always return `ParameterizedType`**. If a field only has type `String`, `int`, `String[]`, or an unparameterized raw type, the method can return the `Class<?>` object itself.

An easy point of confusion: `Type` is a **type-representing interface**, not a superclass of `Class<?>` in the class-inheritance sense; in fact, `Class` implements `Type`. Certain generic structures cannot be described by a single `Class<?>`.

### 2.1. What Is Erasure?

Java generics are largely implemented via *type erasure*. At compile time, many generic declarations share the same raw type at the level of method linkage and runtime objects.

Example:

```java
List<String> names;
List<Integer> ids;
```

Both fields produce `getType() == List.class`. The `String` and `Integer` information can still reside in the **generic signature of the field declaration** in the `.class` file and be read back by `getGenericType()`; that does not mean every `ArrayList` instance carries its own type parameter at runtime.

## 3. Complete Program: Seeing the Results Directly

Create `GenericFieldTypesDemo.java`:

```java
import java.lang.reflect.Field;
import java.lang.reflect.GenericArrayType;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.lang.reflect.TypeVariable;
import java.lang.reflect.WildcardType;
import java.util.List;
import java.util.Map;

public class GenericFieldTypesDemo {

    static class Model<T extends Number> {
        int count;
        String title;
        List<String> tags;
        Map<String, List<Integer>> countsByKey;
        T threshold;
        List<? extends Number> samples;
        List<String>[] groups;
        String[] codes;

        @SuppressWarnings("rawtypes")
        List rawItems;
    }

    static String kindOf(Type type) {
        if (type instanceof ParameterizedType) {
            return "ParameterizedType";
        }
        if (type instanceof TypeVariable<?>) {
            return "TypeVariable";
        }
        if (type instanceof WildcardType) {
            return "WildcardType";
        }
        if (type instanceof GenericArrayType) {
            return "GenericArrayType";
        }
        if (type instanceof Class<?>) {
            return "Class";
        }
        return "Other Type";
    }

    public static void main(String[] args) throws NoSuchFieldException {
        String[] names = {
            "count", "title", "tags", "countsByKey",
            "threshold", "samples", "groups", "codes", "rawItems"
        };

        for (String name : names) {
            Field field = Model.class.getDeclaredField(name);
            Class<?> erased = field.getType();
            Type declared = field.getGenericType();

            System.out.println(name);
            System.out.println("  getType:        " + erased.getTypeName());
            System.out.println("  getGenericType: " + declared.getTypeName());
            System.out.println("  kind:           " + kindOf(declared));
        }
    }
}
```

Compile and run with JDK 8 or later (the example uses `Type.getTypeName()`, available since Java 8):

```bash
javac GenericFieldTypesDemo.java
java GenericFieldTypesDemo
```

Important lines in the output:

```text
count
  getType:        int
  getGenericType: int
  kind:           Class
title
  getType:        java.lang.String
  getGenericType: java.lang.String
  kind:           Class
tags
  getType:        java.util.List
  getGenericType: java.util.List<java.lang.String>
  kind:           ParameterizedType
countsByKey
  getType:        java.util.Map
  getGenericType: java.util.Map<java.lang.String, java.util.List<java.lang.Integer>>
  kind:           ParameterizedType
threshold
  getType:        java.lang.Number
  getGenericType: T
  kind:           TypeVariable
samples
  getType:        java.util.List
  getGenericType: java.util.List<? extends java.lang.Number>
  kind:           ParameterizedType
groups
  getType:        java.util.List[]
  getGenericType: java.util.List<java.lang.String>[]
  kind:           GenericArrayType
codes
  getType:        java.lang.String[]
  getGenericType: java.lang.String[]
  kind:           Class
rawItems
  getType:        java.util.List
  getGenericType: java.util.List
  kind:           Class
```

Observations:

1. `count` and `title` have no type arguments, so the two methods provide equivalent information.
2. `tags` and `countsByKey` have concrete generic types; `getGenericType()` preserves the declared type arguments.
3. `threshold` is `T extends Number`: the erased type is `Number`, whereas the declared type remains the type variable `T`.
4. `samples` has a wildcard **inside** `List`; the outermost `Type` object is `ParameterizedType`, while its type argument is `WildcardType`.
5. `groups` illustrates an array with a generic component type; `getGenericType()` returns `GenericArrayType`. For a regular `String[]` array, the result is `Class<?>`.
6. `rawItems` uses the raw type `List`, with no type arguments to retrieve.

**Note:** the example output reflects the **field types declared in source/bytecode**. They do not inspect what elements any `List` objects currently contain.

## 4. The `java.lang.reflect.Type` Type System

`Type` is a common interface; when reading actual data, you must check the appropriate sub-interface before casting.

| Reflective Type | Represents | Example |
| --- | --- | --- |
| `Class<?>` | Unparameterized type at that position, primitive, regular array type, or raw type | `String`, `int`, `List`, `String[]` |
| `ParameterizedType` | Type with type arguments | `List<String>`, `Map<String, List<Integer>>` |
| `TypeVariable<?>` | Type variable declared at a class or method | `T` in `class Box<T>` |
| `WildcardType` | Wildcard type argument `?`, `? extends ...`, or `? super ...` | `List<? extends Number>` |
| `GenericArrayType` | Array whose component is a generic type not directly representable by `Class` | `List<String>[]`, `T[]` |

These types can be **nested**. For example, a `ParameterizedType` describing `Map<String, List<Integer>>` has two type arguments: `String.class` and another `ParameterizedType` for `List<Integer>`.

### 4.1. Retrieving Raw Type and Actual Type Arguments

Suppose the field is:

```java
Map<String, List<Integer>> countsByKey;
```

Using the `ParameterizedType` API:

```java
Field field = Model.class.getDeclaredField("countsByKey");
Type type = field.getGenericType();

if (type instanceof ParameterizedType) {
    ParameterizedType parameterized = (ParameterizedType) type;

    Type raw = parameterized.getRawType();
    Type[] args = parameterized.getActualTypeArguments();

    System.out.println(raw.getTypeName());     // java.util.Map
    System.out.println(args[0].getTypeName()); // java.lang.String
    System.out.println(args[1].getTypeName());
    // java.util.List<java.lang.Integer>
}
```

In this example, `args[1]` is also a `ParameterizedType`. To access `Integer`, you need to descend further into its `getActualTypeArguments()`.

`getRawType()` has return type `Type`, though for ordinary Java class/interface declarations it represents a `Class<?>`. Check the reflective type before casting, especially when writing general-purpose tools for diverse signatures.

### 4.2. Analyzing Wildcards

Consider the field:

```java
List<? extends Number> samples;
```

How to locate the wildcard:

```java
Field field = Model.class.getDeclaredField("samples");
Type declared = field.getGenericType();

if (declared instanceof ParameterizedType) {
    ParameterizedType listType = (ParameterizedType) declared;
    Type argument = listType.getActualTypeArguments()[0];

    if (argument instanceof WildcardType) {
        WildcardType wildcard = (WildcardType) argument;

        for (Type upper : wildcard.getUpperBounds()) {
            System.out.println(upper.getTypeName()); // java.lang.Number
        }
        System.out.println(wildcard.getLowerBounds().length); // 0
    }
}
```

With `List<? super Integer>`, `getLowerBounds()` provides the lower constraint `Integer`, while the upper bound is usually `Object`. With an unbounded wildcard `?`, the upper bound is `Object`.

Do not interpret `? extends Number` as "the element type is strictly `Number`." It describes a set of allowed types at the declaration site, not a specific type argument of every `List` object at runtime.

### 4.3. Analyzing Type Variables

Field:

```java
class Bucket<T extends Number> {
    T value;
}
```

When using `Bucket.class.getDeclaredField("value")`:

```java
Field field = Bucket.class.getDeclaredField("value");
Type declared = field.getGenericType();

if (declared instanceof TypeVariable<?>) {
    TypeVariable<?> variable = (TypeVariable<?>) declared;
    System.out.println(variable.getName()); // T
    for (Type bound : variable.getBounds()) {
        System.out.println(bound.getTypeName()); // java.lang.Number
    }
}
```

`getType()` here returns `Number.class` because `Number` is the first bound and the erasure of `T`. If `T` is declared without an explicit bound, erasure is `Object`.

`TypeVariable.getBounds()` describes the **declared** bounds, not a concrete type argument that individual objects used to instantiate `Bucket<T>`.

### 4.4. Analyzing Generic Arrays

Field:

```java
List<String>[] groups;
```

The component type can be read with:

```java
Type type = Model.class.getDeclaredField("groups").getGenericType();

if (type instanceof GenericArrayType) {
    GenericArrayType arrayType = (GenericArrayType) type;
    Type component = arrayType.getGenericComponentType();

    System.out.println(component.getTypeName());
    // java.util.List<java.lang.String>
}
```

For `String[]`, `getGenericType()` returns a `Class<?>` representing the array type, and `Class.getComponentType()` is used if you need the component type.

An array with a generic component type can be **declared as a field**, yet Java does not allow creating an array directly with an expression like `new List<String>[5]` because generic array creation is restricted. When working with generic arrays, you also need to understand the difference between compile-time element types and runtime array element checks.

## 5. Why Does getGenericType() Not Reveal the Type Argument of an Object?

Consider:

```java
List<String> names = new java.util.ArrayList<>();
List<Integer> numbers = new java.util.ArrayList<>();

System.out.println(names.getClass() == numbers.getClass()); // true
```

Both objects are created from `ArrayList`; `getClass()` itself does not remember that variable `names` was declared as `List<String>` while `numbers` was `List<Integer>`.

Differences:

- **Field reflection** reads the type recorded on the **field declaration** (`Field`), e.g. `List<String> names;`.
- **Class reflection of an object** reads the actual class of the object, such as `ArrayList.class`, without inferring generic arguments from the variable referencing it.
- **Generic signatures** are stored in the metadata of classes/methods/fields when generic declarations exist; they do not turn every runtime value into an object holding `String` or `Integer` as a type parameter readable via `getClass()`.

Therefore, the following snippet cannot automatically discover "`String`" from the `names` object:

```java
Class<?> runtimeClass = names.getClass();  // ArrayList
Type genericSuperclass = runtimeClass.getGenericSuperclass();
// Với ArrayList thông thường, kiểu cha phản ánh khai báo
// của ArrayList, không phải List<String> của biến names.
```

When an API needs the exact generic type at runtime, design a clear source of information: take it from a `Field` or `Method` declaration, pass `Type`/`Class<?>` from the caller, or use a mechanism that retains types through a declaration with a suitable generic signature. Do not guess the type argument of a collection based on its first element or runtime class name.

## 6. Subtle Detail: getGenericType() Does Not Automatically Substitute T in Subclasses

A common mistake in mappers/serializers is assuming `getGenericType()` will automatically return the specialized type in a subclass.

Consider:

```java
class Box<T> {
    T value;
}

class StringBox extends Box<String> {
}
```

When reading the `value` field from the declaring class:

```java
Field field = Box.class.getDeclaredField("value");

System.out.println(field.getType().getTypeName());        // java.lang.Object
System.out.println(field.getGenericType().getTypeName()); // T
```

The reason is that the field is **declared in `Box<T>`**, so the field's generic signature still contains `T`. The subclass `StringBox` fixing `T = String` **does not modify the metadata of the field inside `Box`**.

To find the type mapping from the subclass, inspect the signature of the inheritance relationship:

```java
Type superclass = StringBox.class.getGenericSuperclass();

if (superclass instanceof ParameterizedType) {
    ParameterizedType parent = (ParameterizedType) superclass;

    System.out.println(parent.getRawType().getTypeName());
    // Box

    System.out.println(parent.getActualTypeArguments()[0].getTypeName());
    // java.lang.String
}
```

A library that needs to **resolve `T` in the subclass context** must combine information from `Box`'s `TypeVariable` with the type argument in `StringBox extends Box<String>`. With multiple inheritance levels, interfaces, wildcards, or nested generics, this algorithm requires handling more mappings than a single `getGenericType()` call.

The example above does not imply there is a standard method on `Field` that automatically performs all type-variable substitutions; Java Reflection provides structural data for applications or libraries to carry that out.

## 7. Related APIs on Method, Constructor, Class, and RecordComponent

For `Field`, the direct name pair is `getType()` / `getGenericType()`. For other elements, the idea is similar though the method names differ:

| Reflected Element | Post-Erasure Type | Generic Information |
| --- | --- | --- |
| `Field` | `getType()` | `getGenericType()` |
| `Method` – return type | `getReturnType()` | `getGenericReturnType()` |
| `Method` – parameters | `getParameterTypes()` | `getGenericParameterTypes()` |
| `Constructor<?>` – parameters | `getParameterTypes()` | `getGenericParameterTypes()` |
| `Class<?>` – superclass | `getSuperclass()` | `getGenericSuperclass()` |
| `Class<?>` – interfaces | `getInterfaces()` | `getGenericInterfaces()` |
| `RecordComponent` (Java 16+) | `getType()` | `getGenericType()` |

Example:

```java
import java.util.List;

class ReportService {
    List<String> load(List<Integer> identifiers) {
        return java.util.List.of();
    }
}
```

Using Reflection:

```java
Method method =
    ReportService.class.getDeclaredMethod("load", List.class);

System.out.println(method.getReturnType().getTypeName());
// java.util.List

System.out.println(method.getGenericReturnType().getTypeName());
// java.util.List<java.lang.String>

System.out.println(method.getParameterTypes()[0].getTypeName());
// java.util.List

System.out.println(method.getGenericParameterTypes()[0].getTypeName());
// java.util.List<java.lang.Integer>
```

`getDeclaredMethod("load", List.class)` requires the **erased parameter types**, not `List<Integer>.class`; the class literal expression `List<Integer>.class` is invalid in Java.

`List.of()` was introduced in Java 9 and is used here merely for a concise method body. If source code needs to target an older level, it can be replaced with `java.util.Collections.emptyList()`. The reflection meaning of the example does not change.

### 7.1. Reading Annotations at Type-Use Positions

Since Java 8, annotations with `@Target(ElementType.TYPE_USE)` can be attached to type-use positions. `Field.getGenericType()` only provides **type structure**; if you also need annotations on the type position itself, additionally use `Field.getAnnotatedType()` and the corresponding `AnnotatedType` forms.

This is useful in nullability checkers or API contract analysis tools. Do not assume that calling `getGenericType()` alone will capture type-use annotation metadata.

## 8. Common Mistakes

### 8.1. Casting Every Type to ParameterizedType

Wrong:

```java
Field field = Model.class.getDeclaredField("title");
// ParameterizedType type = (ParameterizedType) field.getGenericType();
// ClassCastException: title là String, generic type là Class<?>.
```

Right:

```java
Type type = field.getGenericType();
if (type instanceof ParameterizedType) {
    ParameterizedType parameterized = (ParameterizedType) type;
    // Đọc các type argument ở đây.
} else if (type instanceof Class<?>) {
    Class<?> clazz = (Class<?>) type;
    // Kiểu thường, mảng thường hoặc raw type.
}
```

**You must check the `Type` kind before casting.** Even an outer `ParameterizedType` can contain type arguments that are not `Class<?>`.

### 8.2. Assuming List<String> and List<Integer> Are Two Different Classes

```java
System.out.println(
    Model.class.getDeclaredField("tags").getType() == List.class
); // true
```

`List<String>` does not have a separate `Class` object; the class literal `List<String>.class` does not exist. Use `getGenericType()` if you need type arguments at the declaration level.

### 8.3. Treating T as String Just Because a Subclass Bound String

`Box.class.getDeclaredField("value").getGenericType()` returns `T`, even when the application is working with a `StringBox` instance. To resolve `T`, read the generic context of the inheritance chain and perform type-variable substitution.

### 8.4. Confusing Array Element Types

`List<String>[]` can return `GenericArrayType`, whereas `String[]` returns `Class<?>`. Do not use `(Class<?>) field.getGenericType()` without checking the actual kind.

### 8.5. Assuming Metadata Guarantees Runtime Values Conform to Generics

Generic metadata describes the **declared type**; it does not check every element of the collection object assigned to the field. Due to raw types, unsafe casts, reflection, or interaction with external data, non-conforming data can still exist.

A serializer or validator using `getGenericType()` needs to combine **actual data validation**, conversion strategies, and appropriate error handling; metadata does not guarantee that a `List<String>` contains only valid strings.

### 8.6. Confusing getGenericType with getAnnotatedType

`getGenericType()` gives generic structure; `getAnnotatedType()` is for annotation metadata attached to type-use positions. Choose the right API for your analysis goal.

### 8.7. Using Display Names as the Basis for Type Checks

`Type.getTypeName()` is very useful for **displaying or logging**, but you should not use `String.contains("List")` or string comparisons of types to drive logic. When you need to know the type, use `instanceof ParameterizedType`, `getRawType()`, `getActualTypeArguments()`, and compare `Class<?>` appropriately.

## 9. Error Handling and Invalid Bytecode Data

In normal validly compiled code, `getGenericType()` reads available declaration information. However, generic signatures in bytecode can be **invalid**, reference non-existent types, or describe parameterizations that cannot instantiate corresponding type objects.

Depending on the case, generic reflection APIs can throw:

- `GenericSignatureFormatError` if the generic signature in the class file is malformed.
- `TypeNotPresentException` if a type mentioned in the generic signature cannot be resolved.
- `MalformedParameterizedTypeException` if the signature describes a parameterized type that cannot be instantiated according to the reflection contract.

These cases are mainly relevant in bytecode analysis libraries, plugin systems, dynamic class-loading applications, or when source code and libraries are compiled/packaged inconsistently.

There is no need to wrap every reflection snippet in broad `catch` blocks, yet if you are building a framework serving untrusted data or multiple bytecode sources, define a clear metadata error-reporting policy.

## 10. When Should You Use Which Method in Applications?

| Need | Prefer | Why |
| --- | --- | --- |
| Check whether a field is `int`, `String`, enum, or regular array | `getType()` | `Class<?>` is enough for basic type checks |
| Check whether a field implements or extends `List` | `getType()` with `isAssignableFrom` | Compares raw types along inheritance relationships |
| Distinguish `List<String>` from `List<Integer>` in a data model | `getGenericType()` | Preserves declaration type argument information |
| Analyze `Map<String, List<User>>` | `getGenericType()` and recursive `Type` analysis | Contains nested generics |
| Read bounds of `T extends Number` | `getGenericType()` and `TypeVariable.getBounds()` | Raw type only reveals erasure |
| Analyze `List<? super Integer>` | `getGenericType()` with `WildcardType` | Needs lower/upper bounds |
| Read array type `List<String>[]` | `getGenericType()` with `GenericArrayType` | Needs to preserve element type arguments |
| Read annotations at type-use positions | `getAnnotatedType()` | Type-use annotation metadata is separate information |
| Choose conversion based on the actual class of a value | `value.getClass()` with type policy | Cannot rely on generic signatures to know all runtime data |

### 10.1. Example of Safe Raw-Type Checking

```java
Field field = Model.class.getDeclaredField("tags");
Class<?> type = field.getType();

if (List.class.isAssignableFrom(type)) {
    System.out.println("Đây là một trường có kiểu List hoặc kiểu con.");
}
```

### 10.2. Example of Checking List<String> at the Declaration Level

```java
Field field = Model.class.getDeclaredField("tags");
Type type = field.getGenericType();

if (type instanceof ParameterizedType) {
    ParameterizedType listType = (ParameterizedType) type;

    if (listType.getRawType() == List.class) {
        Type[] arguments = listType.getActualTypeArguments();
        if (arguments.length == 1 && arguments[0] == String.class) {
            System.out.println("Trường khai báo chính xác List<String>.");
        }
    }
}
```

This check only matches the **exact raw declaration `List`**, and does not automatically match `ArrayList<String>` or other variants. If business logic permits any class implementing `List`, you must write a generic-analysis algorithm across the corresponding type tree; simply comparing `getRawType() == List.class` will not cover all cases.

## 11. Self-Check Exercises

Given the class:

```java
import java.util.List;
import java.util.Map;

class Example<T extends CharSequence> {
    String title;
    List<Integer> ids;
    Map<String, List<Long>> mapping;
    T payload;
    List<? super Integer> consumers;
    List<String>[] batches;
    int[] positions;
}
```

Answer before checking the solutions:

1. Are `getType()` and `getGenericType()` of `title` the same?
2. Which `Class` does `getType()` of `ids` return? Which `Type` kind does `getGenericType()` usually belong to?
3. For `mapping`, how do you retrieve the `Long` type argument inside the nested `List<Long>`?
4. For `payload`, which type does `getType()` return and what information does `getGenericType()` carry?
5. For `consumers`, what lower bound does the wildcard have?
6. For `batches` and `positions`, do the `getGenericType()` results have the same kind of reflection object?
7. If you define `class StringExample extends Example<String>`, does calling `Example.class.getDeclaredField("payload").getGenericType()` automatically return `String.class`?

**Answers:**

1. Yes, both represent `String.class` because `title` has no type arguments.
2. `getType() == List.class`; `getGenericType()` is a `ParameterizedType` containing the type argument `Integer.class`.
3. Get the `ParameterizedType` of `Map`, retrieve the second type argument (`List<Long>`), safely cast it to `ParameterizedType`, and then retrieve the first type argument (`Long.class`).
4. `getType() == CharSequence.class` due to erasure; `getGenericType()` is a `TypeVariable` representing `T` with bound `CharSequence`.
5. `WildcardType.getLowerBounds()` contains `Integer.class`; the implicit upper bound is `Object`.
6. No. `List<String>[]` is typically represented by `GenericArrayType`; `int[]` returns a `Class<?>` for the primitive array type.
7. No. The field signature inside `Example<T>` remains `T`. You must read the `StringExample extends Example<String>` relationship and perform type-variable substitution.

## 12. References

- [Java SE API — Field](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Field.html): contracts of `getType()`, `getGenericType()`, and `getAnnotatedType()`.
- [Java SE API — Type](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Type.html): interface representing Java types, `getTypeName()`.
- [Java SE API — ParameterizedType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/ParameterizedType.html): `getRawType()` and `getActualTypeArguments()`.
- [Java SE API — TypeVariable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/TypeVariable.html): type variable names and bounds.
- [Java SE API — WildcardType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/WildcardType.html): `getUpperBounds()` and `getLowerBounds()`.
- [Java SE API — GenericArrayType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/GenericArrayType.html): component types of generic arrays.
- [Java Language Specification, chapter 4](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html): Java type system, parameterized types, and type erasure.

**Key takeaway:** `Field.getType()` returns an erased `Class<?>`; `Field.getGenericType()` returns a `Type` preserving generic structure **at the field declaration** when available. Branch according to `Class`, `ParameterizedType`, `TypeVariable`, `WildcardType`, and `GenericArrayType`; do not infer generic arguments of individual objects from `getClass()`, and do not assume reflection automatically substitutes `T` across subclasses.
