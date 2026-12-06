# Limitations in Inferring Type Arguments of Arbitrary Instances

## 1. A Seemingly Simple Question: Does This Object Have Type `List<String>`?

Generics appeared in Java 5 and are still used every day in modern Java: `List<String>`, `Map<Long, User>`, `Optional<Order>`, `Future<Result>`, collection APIs, and data-processing frameworks. Reflection also has APIs to read generic information. However, **reading the generic signature of a declaration** is completely different from **inferring type arguments from an arbitrary existing object**.

Example:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<String>();
List<Integer> counts = new ArrayList<Integer>();

System.out.println(names.getClass() == counts.getClass()); // true
```

The two variables have different generic types in source code, yet both point to objects whose runtime class is `java.util.ArrayList`. Calling `getClass()` does **not** return `ArrayList<String>` or `ArrayList<Integer>` as two different `Class` objects.

This is not a reflection bug: it is an intentional consequence of **type erasure**, a mechanism of Java generics since their introduction. It still exists in modern Java.

After this lesson, learners will be able to:

- Distinguish **type arguments at declaration sites** from **types observable on an instance at runtime**.
- Explain why it is impossible to reliably recover `T` of every `Box<T>`, `List<T>`, or `Map<K,V>` from an object alone.
- Understand cases where extra metadata exists: explicitly typed fields/methods, subclasses specifying type arguments, anonymous subclasses, and type tokens.
- Recognize the limits of `getGenericSuperclass()`, `ParameterizedType`, and type variables across inheritance chains.
- Design APIs accepting explicit `Class<T>` or `Type` when an application genuinely needs to know the type at runtime.

## 2. What Does Type Erasure Preserve and What Does It Discard?

At compile time, Java checks generic constraints. When compiling code into the JVM execution model, type parameters are generally **erased** according to JLS §4.6:

```java
class Box<T> {
    private T value;

    Box(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}

Box<String> textBox = new Box<String>("hello");
Box<Integer> numberBox = new Box<Integer>(42);

System.out.println(textBox.getClass() == numberBox.getClass()); // true
```

When `T` has no explicit bound, the erased type of `T` is `Object`. With `T extends Number`, the erasure of `T` is `Number` (the first bound after erasure rules). The compiler uses generic information for checking and may insert necessary casts at usage sites.

However, **an ordinary instance does not have a dedicated `Type` object attached to it carrying the type argument of the expression that created it**. For example, `new Box<String>("hello")` and `new Box<Integer>(42)` normally share the same runtime class `Box.class`.

This does not mean all generic information disappears from `.class` files. Java can store **generic signatures of declarations** (via metadata such as the `Signature` attribute) for reflection to read back. The important boundary is:

| Need to Know | Knowable Solely from an Ordinary Object? | Appropriate Information Source |
| --- | --- | --- |
| Whether runtime class is `ArrayList` or `HashMap` | Yes | `object.getClass()` |
| Whether a field is declared `List<String>` | Yes, when the declaring field is known | `Field.getGenericType()` |
| Whether a method declares returning `Map<String, Integer>` | Yes, when the method is known | `Method.getGenericReturnType()` |
| `T` of an instance created via `new Box<String>()` | **Not guaranteed** | Needs metadata passed/stored additionally or a concrete subclass declaration |
| Subclass declared `extends Box<String>` | Subclass signature can be read | `Class.getGenericSuperclass()` |
| Actual type of each element currently in a collection | Only by checking each value at runtime | Iterate elements, check via `Class.isInstance()` or `Class.cast()` |

**Technical conclusion:** reflection reflects type structures **published in declarations**, not an automatic memory recording every type-argument choice of each constructor call.

## 3. Invalid Inferences from `getClass()`

### 3.1. `Class<?>` Does Not Contain a Specialization for Each `List<T>`

```java
List<String> a = new ArrayList<String>();
List<Long> b = new ArrayList<Long>();

Class<?> aClass = a.getClass();
Class<?> bClass = b.getClass();

System.out.println(aClass == bClass); // true
System.out.println(aClass.getName()); // java.util.ArrayList
```

There is no valid Java syntax `List<String>.class` or `ArrayList<Integer>.class`. Such class literals cannot be used to fully describe a parameterized type.

`List.class` only describes the **raw class** `List`. `List<?>` can be used in an `instanceof` check, whereas `List<String>` cannot be checked directly with `instanceof`:

```java
Object value = new ArrayList<String>();

System.out.println(value instanceof List<?>); // true

// if (value instanceof List<String>) { ... }
// LỖI BIÊN DỊCH: List<String> không phải kiểu reifiable thích hợp.
```

`instanceof List<?>` checks whether the object is a `List`; it does not verify that every element has type `String`.

### 3.2. `getTypeParameters()` Returns Type Variables, Not Instance Arguments

```java
import java.lang.reflect.TypeVariable;
import java.util.ArrayList;

for (TypeVariable<?> parameter : ArrayList.class.getTypeParameters()) {
    System.out.println(parameter.getName()); // E
}
```

`E` is the name of the **type parameter in the class definition `ArrayList<E>`**. There is no automatic mapping from `E` to `String` just because you passed an `ArrayList<String>` into this code snippet.

Similarly:

```java
Box<String> box = new Box<String>("x");
System.out.println(box.getClass().getTypeParameters()[0].getName()); // T
```

If you call `getGenericSuperclass()` directly on `Box.class`, the returned value is the direct superclass (`Object`), **not** `Box<String>`. Calling `getClass()` does not create an extra generic signature for an instance.

## 4. When Does Reflection Actually See Type Arguments?

Reflection can read type arguments **if they are explicitly recorded in the declaration that the runtime class points to**. Distinguish that case from an ordinary instance merely created from a parameterized expression.

### 4.1. Subclass Concretely Declaring Its Superclass

```java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;

class Box<T> {
}

class StringBox extends Box<String> {
}

public class DeclaredSubclassDemo {
    public static void main(String[] args) {
        Type parent = StringBox.class.getGenericSuperclass();
        System.out.println(parent.getTypeName());
        // Có chứa Box<java.lang.String>

        ParameterizedType p = (ParameterizedType) parent;
        System.out.println(p.getRawType().getTypeName());
        // Box
        System.out.println(p.getActualTypeArguments()[0].getTypeName());
        // java.lang.String
    }
}
```

The `StringBox` class **declares** `extends Box<String>`. Consequently, `StringBox`'s superclass signature can contain the `String` argument, and `StringBox.class.getGenericSuperclass()` can return the corresponding `ParameterizedType`.

The difference:

```java
Box<String> direct = new Box<String>();
Box<String> subclass = new StringBox();

System.out.println(direct.getClass() == Box.class);     // true
System.out.println(subclass.getClass() == StringBox.class); // true
```

On variable `direct`, the runtime class is `Box`, so there is no `extends Box<String>` signature to read. On variable `subclass`, the actual class is `StringBox`, which publishes `String` in its `extends` declaration.

### 4.2. Anonymous Subclasses Can Carry Concrete Generic Signatures

```java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.util.ArrayList;
import java.util.List;

List<String> ordinary = new ArrayList<String>();
List<String> anonymous = new ArrayList<String>() { };

System.out.println(ordinary.getClass().getName());
// java.util.ArrayList

Type parent = anonymous.getClass().getGenericSuperclass();
System.out.println(parent.getTypeName());
// Có chứa java.util.ArrayList<java.lang.String>

ParameterizedType p = (ParameterizedType) parent;
System.out.println(p.getActualTypeArguments()[0].getTypeName());
// java.lang.String
```

`new ArrayList<String>() { }` creates **an anonymous subclass**; this subclass declares its superclass as `ArrayList<String>`. That is why reflection can read `String` in the example. This mechanism differs from `new ArrayList<String>()` without an anonymous class body.

Do not recommend that every API add anonymous subclasses just to query types. Creating a subclass changes the runtime class, which can affect `final` classes, exact-class logic, frameworks, or optimizations. Use type-preserving subclasses deliberately when the design calls for them.

### 4.3. Reading a Field's Generic Signature Is Not Inferring from the Field's Value

```java
import java.lang.reflect.Field;
import java.util.List;

class Container {
    List<String> names;
}

Field field = Container.class.getDeclaredField("names");
System.out.println(field.getType().getTypeName());
// java.util.List

System.out.println(field.getGenericType().getTypeName());
// java.util.List<java.lang.String>
```

The code above consists of illustrative statements placed inside a method handling `NoSuchFieldException`.

The `List<String>` information exists because **the field is declared** that way. It does not prove that the actual value of the field is always a collection containing only `String`: raw-type code, unchecked casts, or unvalidated data can cause current data to violate expectations.

## 5. Subclass Generic Signatures Also Have Limitations

`getGenericSuperclass()` does not always return a concrete type. It can return `Class<?>`, a `ParameterizedType` containing a `TypeVariable`, or another structure, depending on the **declaration**.

### 5.1. Type Variables May Still Be Unbound

```java
import java.lang.reflect.Type;
import java.util.List;

class Parent<T> {
}

class Child<U> extends Parent<List<U>> {
}

Type parentOfChild = Child.class.getGenericSuperclass();
System.out.println(parentOfChild.getTypeName());
// Có chứa Parent<java.util.List<U>>
```

The signature here tells us `Parent` takes `List<U>`, but does not yet tell whether `U` is `String`, `Integer`, or another type.

```java
Child<Integer> one = new Child<Integer>();
Child<String> two = new Child<String>();

System.out.println(one.getClass() == two.getClass()); // true
```

An instance `Child<Integer>` does not automatically attach a `U → Integer` mapping onto `Child.class`.

### 5.2. Multiple Inheritance Levels Require Substituting Type Variables Level by Level

```java
import java.util.List;

class Parent<T> {
}

class Middle<U> extends Parent<List<U>> {
}

class FinalChild extends Middle<Integer> {
}
```

Here, when analyzing:

1. `FinalChild.class.getGenericSuperclass()` describes `Middle<Integer>`.
2. `Middle.class.getGenericSuperclass()` describes `Parent<List<U>>`.
3. To deduce how `FinalChild` specializes `Parent<T>`, you must combine the mapping `U → Integer` to infer `T → List<Integer>`.

**No single `getGenericSuperclass()` call automatically substitutes all type variables across all inheritance levels.** A library resolving generics across multiple levels must track `TypeVariable` per class/interface and handle raw types, wildcards, owner types, or type-bound cycles.

In addition to superclasses, check `getGenericInterfaces()` when types are published in `implements` declarations. However, declared signatures still do not prove that every instance of a raw class carries a concrete type argument.

## 6. Generic Types Cannot Be Reliably Inferred by Inspecting Existing Elements

A seemingly reasonable approach is taking the first element and calling `getClass()`:

```java
List<Number> values = new ArrayList<Number>();
values.add(Integer.valueOf(1));
values.add(Double.valueOf(2.5));

Class<?> firstClass = values.get(0).getClass();
System.out.println(firstClass == Integer.class); // true
```

The value `Integer.class` only tells us **the first element happens to be an `Integer`**. It does not prove the list was declared `List<Integer>`. In the example, the list has compile-time type `List<Number>` and also contains a `Double`.

Cases showing why guessing from contents cannot replace metadata:

- **Empty collections:** `new ArrayList<String>()` has no elements to inspect.
- **`null` elements:** you cannot call `getClass()` on `null`.
- **Supertypes/interfaces:** `List<Number>` is valid when containing both `Integer` and `Double`.
- **Wildcards:** `List<? extends Number>` expresses an unknown, bounded element type; it is not synonymous with `List<Number>`.
- **Raw/unchecked code:** actual values may not conform to the generic type expected by new code.
- **Proxy objects or auto-generated classes:** the runtime class may reflect framework mechanics rather than the type argument choice the caller intended to pass.

Even if you iterate over **all current elements** and see they are all `String`, you have only checked data at the **moment of observation**, without recovering the variable's exact original generic declaration or guaranteeing the list will not change.

**Distinguish two tasks:** inferring declared types from metadata and validating actual data against desired type rules. They have different goals and APIs.

## 7. Passing Type Information Explicitly via `Class<T>`

When an API needs to **check the runtime class of each element**, it can require the caller to supply `Class<T>` instead of trying to guess from `List<T>`.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class CheckedLists {
    private CheckedLists() {
    }

    public static <T> List<T> checkedCopy(
            List<?> source, Class<T> elementClass) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(elementClass, "elementClass");

        List<T> result = new ArrayList<T>();
        for (Object value : source) {
            if (value == null) {
                throw new IllegalArgumentException("Null element is not allowed");
            }
            result.add(elementClass.cast(value));
        }
        return result;
    }
}
```

Usage:

```java
import java.util.Arrays;
import java.util.List;

List<?> rawInput = Arrays.asList("A", "B", "C");
List<String> names = CheckedLists.checkedCopy(rawInput, String.class);
System.out.println(names); // [A, B, C]
```

`Class.cast(...)` checks whether each value is compatible with the passed runtime class. If an incompatible element is encountered, it throws `ClassCastException`; the code above rejects `null` per the illustrative contract.

However, `Class<T>` only describes **types representable by `Class`**, such as `String.class` or `Number.class`. It does not fully represent `List<String>`, `Map<String, List<Integer>>`, or `Optional<Long>`. There is no `List<String>.class`.

If nested structures matter, a richer type model or a decoder with a schema and level-by-level validation logic is needed. Passing `List.class` only lets you check whether a value is a `List`; it does not validate inner element types.

## 8. When Full Generic Types Must Be Stored: Pass `Type` or Use a Type Token

Java has the `java.lang.reflect.Type` interface to represent complex type declarations: `ParameterizedType`, `TypeVariable`, `WildcardType`, `GenericArrayType`, and `Class`. If the program knows the generic declaration at the call site, it can **pass `Type` explicitly** or use an anonymous subclass to capture the type signature.

A minimal approach requiring no external libraries:

```java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;

abstract class TypeRef<T> {
    private final Type capturedType;

    protected TypeRef() {
        Type parent = getClass().getGenericSuperclass();
        if (!(parent instanceof ParameterizedType)) {
            throw new IllegalStateException("Create a parameterized subclass");
        }
        ParameterizedType parameterized = (ParameterizedType) parent;
        capturedType = parameterized.getActualTypeArguments()[0];
    }

    public final Type type() {
        return capturedType;
    }
}
```

Usage via an **anonymous subclass concretely declaring the type argument**:

```java
import java.lang.reflect.Type;
import java.util.List;
import java.util.Map;

Type expectedType =
        new TypeRef<Map<String, List<Integer>>>() { }.type();

System.out.println(expectedType.getTypeName());
// java.util.Map<java.lang.String, java.util.List<java.lang.Integer>>
```

Because the anonymous class directly `extends TypeRef<Map<String, List<Integer>>>`, the generic signature of the **anonymous class's** superclass supplies the `Map<String, List<Integer>>` structure. The program reads that structure via reflection.

**Limitations of this pattern:**

1. It records **the type written in the subclass declaration**, not a "secret type" read from some `Map` object.
2. The illustrative `TypeRef` requires a subclass **directly** extending `TypeRef<T>` with a type argument; if inherited indirectly, logic to climb multiple levels and substitute type variables is required.
3. A `Type` object describing a generic **does not automatically validate** runtime values. Data-conversion libraries must still validate/decode contents according to the published type.
4. Type tokens preserve explicitly specified declaration parts. If the declaration still contains an unbound type variable, creating a type token does not magically "discover" the caller's concrete type argument.

### 8.1. Subclasses Using a Type Variable Still Only Retain the Type Variable

```java
import java.lang.reflect.Type;
import java.util.List;

static <E> Type captureInsideGenericMethod() {
    return new TypeRef<List<E>>() { }.type();
}
```

This is an **illustrative method placed inside a class** with a suitable `TypeRef` definition. Even if the caller invokes `SomeClass.<String>captureInsideGenericMethod()`, the signature recorded on the anonymous subclass here contains the **type variable `E`**, rather than turning into `String` for each runtime call.

Therefore, APIs that need to know the exact element type must additionally accept `Class<E>` or a concretely constructed/published `Type`. Merely supplying a type argument in a generic method call does not guarantee it appears as reified data at runtime.

### 8.2. When to Choose Which Token?

| Need | Design Suggestion |
| --- | --- |
| Instantiate or check an object of a concrete class | Pass `Class<T>` such as `String.class` |
| Know the actual types of elements currently in a list | Check each element against a known class/schema; consider `null` and subclasses |
| Describe structures like `List<String>`, `Map<String, List<Integer>>` | Pass `Type` or a type token with a concrete signature |
| Read generic signatures of a known field/method | Use `Field.getGenericType()`, `Method.getGenericReturnType()`, `getGenericParameterTypes()` |
| Analyze generics across multiple inheritance levels | Build and apply mappings of `TypeVariable`s level by level |
| Have no metadata and only an `Object` | Accept that the original type arguments cannot be reliably determined |

## 9. Complete Runnable Example

Save the program below as `GenericObjectLimitsDemo.java`. It places side by side cases where **type arguments cannot be inferred** and where **type arguments can be read from a concrete declaration**. All reflection APIs used are mechanisms still appropriate in modern Java.

```java
import java.lang.reflect.Field;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public class GenericObjectLimitsDemo {
    static class Box<T> {
        private final T value;

        Box(T value) {
            this.value = value;
        }

        T value() {
            return value;
        }
    }

    static final class StringBox extends Box<String> {
        StringBox(String value) {
            super(value);
        }
    }

    static class Middle<U> extends Box<List<U>> {
        Middle(List<U> value) {
            super(value);
        }
    }

    static final class IntegerMiddle extends Middle<Integer> {
        IntegerMiddle(List<Integer> value) {
            super(value);
        }
    }

    static class DeclaredFields {
        List<String> names;
    }

    static abstract class TypeRef<T> {
        private final Type type;

        protected TypeRef() {
            Type parent = getClass().getGenericSuperclass();
            if (!(parent instanceof ParameterizedType)) {
                throw new IllegalStateException("Parameterized subclass required");
            }
            type = ((ParameterizedType) parent).getActualTypeArguments()[0];
        }

        final Type type() {
            return type;
        }
    }

    static <T> Type captureInGenericMethod() {
        return new TypeRef<List<T>>() { }.type();
    }

    public static void main(String[] args) throws NoSuchFieldException {
        List<String> names = new ArrayList<String>();
        List<Integer> numbers = new ArrayList<Integer>();
        System.out.println("Same runtime class: "
                + (names.getClass() == numbers.getClass()));
        // Same runtime class: true

        Box<String> direct = new Box<String>("hello");
        System.out.println("Direct type parameter: "
                + direct.getClass().getTypeParameters()[0].getName());
        // Direct type parameter: T

        Type subclassParent =
                new StringBox("x").getClass().getGenericSuperclass();
        System.out.println("Named subclass parent: "
                + subclassParent.getTypeName());
        // Chứa Box<java.lang.String>

        List<String> anonymous = new ArrayList<String>() { };
        System.out.println("Anonymous subclass parent: "
                + anonymous.getClass().getGenericSuperclass().getTypeName());
        // java.util.ArrayList<java.lang.String>

        Field field = DeclaredFields.class.getDeclaredField("names");
        System.out.println("Field declaration: "
                + field.getGenericType().getTypeName());
        // Field declaration: java.util.List<java.lang.String>

        IntegerMiddle specialized =
                new IntegerMiddle(new ArrayList<Integer>());
        System.out.println("Intermediate superclass: "
                + specialized.getClass().getGenericSuperclass().getTypeName());
        // Chứa Middle<java.lang.Integer>, chưa trực tiếp là Box<List<Integer>>

        Type token = new TypeRef<Map<String, List<Integer>>>() { }.type();
        System.out.println("Explicit type token: " + token.getTypeName());
        // java.util.Map<java.lang.String, java.util.List<java.lang.Integer>>

        Type genericToken =
                GenericObjectLimitsDemo.<String>captureInGenericMethod();
        System.out.println("Generic method token: " + genericToken.getTypeName());
        // java.util.List<T>: biến kiểu T chưa được ràng buộc trong chữ ký
    }
}
```

Interpret the results by **metadata origin**, not by what data an object happens to hold:

- `names` and `numbers` are both `ArrayList` at runtime, so they cannot be separated into two type arguments via `getClass()`.
- `direct.getClass().getTypeParameters()` gives `T` because it reflects the `Box<T>` declaration.
- `StringBox` and the anonymous subclass record `String` explicitly in the **superclass signature**, so reflection can read it.
- `DeclaredFields.names` has signature `List<String>`, regardless of whether the field currently holds an object or is `null`.
- `IntegerMiddle` publishes `Middle<Integer>`. To deduce the type of `Box<T>`, you must also analyze the `Middle<U> extends Box<List<U>>` level.
- The type token holds the `Map<String, List<Integer>>` structure because the caller **proactively declared** it. The token created inside the generic method still has `T`.

## 10. Common Misconceptions and How to Evaluate Them

| Misconception | What Java Actually Guarantees |
| --- | --- |
| "Calling `getClass()` on `List<String>` returns a type carrying `String`." | Returns the runtime class, e.g. `ArrayList.class`, not retaining type arguments of ordinary instances. |
| "`getTypeParameters()` on `ArrayList.class` reveals `E = String`." | It returns the class's declared type parameter `E`, without knowing what each instance bound `E` to. |
| "`getGenericSuperclass()` always retrieves concrete type arguments." | The result can be `Class`, a `ParameterizedType` containing type variables, or lack the needed info. |
| "Reading the first element with class `String` means the list is `List<String>`." | Only reveals the class of that element; the list could be `List<Object>`, `List<CharSequence>`, empty, or mutated. |
| "A type token can automatically check the types of any object." | A type token only stores a **type description**; separate data validation/decoding logic is needed. |
| "Putting `T` into an anonymous subclass inside a generic method preserves the type the caller passed." | The signature can still contain the type variable `T`; it does not turn into a concrete type at runtime. |
| "Using `instanceof List<String>` confirms all elements." | Java does not allow checking this non-reifiable parameterized type. |
| "`Class<List<String>>` can be obtained via `List<String>.class`." | There are no class literals for parameterized types. |
| "Generic signatures always prove existing data has the right types." | Signatures describe declarations; runtime data still needs validation. |

### 10.1. Additional Limitations When Writing Reflection Libraries

Not every class file contains complete generic signatures as expected. Metadata may come from raw code, libraries that underwent bytecode transformation, or incompatible versions. Signature-reading APIs may encounter `TypeNotPresentException`, `MalformedParameterizedTypeException`, or `GenericSignatureFormatError` in corresponding failure cases.

`Type` structures can also have self-referential bounds, such as `T extends Comparable<T>`. General-purpose type walkers should track visited nodes or avoid unbounded infinite recursion; do not assume every `Type` is a `Class<?>`.

For data received from networks, databases, or configuration files, treat generic signatures as the **desired schema**, while data acceptance must rely on actual validation/decoding. If metadata influences security decisions, incompatible errors should be reported clearly instead of silently defaulting the type to `Object`.

## 11. Practice Exercises

1. Create `List<String>` and `List<Integer>` using the same `ArrayList` class. Compare `getClass()`, then explain why the two objects do not hold type arguments at runtime.
2. Write `class ItemBox<T>` and `class StringItemBox extends ItemBox<String>`. Inspect `getTypeParameters()` of `ItemBox.class` and `getGenericSuperclass()` of `StringItemBox.class`.
3. Create `new ArrayList<String>() { }`, read its superclass via `ParameterizedType`, and compare it with a regular `new ArrayList<String>()`. Explain the origin of the reflected type argument.
4. Create `class A<T>`, `class B<U> extends A<List<U>>`, and `class C extends B<Long>`. Trace the type mappings across levels to determine the type of `A<T>` at class `C`.
5. Write `checkedCopy(List<?> source, Class<E> elementType)`; test with `String` and `Integer` elements to observe where `ClassCastException` occurs. Add a policy for handling `null` elements.
6. Use `TypeRef<Map<String, List<Integer>>>`; compare with `TypeRef<Map<String, List<T>>>` created inside a generic method. Distinguish concrete type arguments from unbound type variables.

## 12. Principles for Modern Java

When you need to know a generic type, ask **where that information resides**. If it is published on a field, method, superclass, or interface declaration, use reflection to read the appropriate signature. If you only have an ordinary object created from an erased generic type, there is no general solution to reliably recover the type arguments of the object-creation expression.

For new APIs, pass `Class<T>` when you only need the runtime class of individual elements, or pass `Type`/type tokens when you need to describe nested generic structures. Then validate data against the supplied metadata. **Separating declaration metadata, caller-supplied type info, and runtime data validation** keeps reflection code accurate, maintainable, and free from false assumptions about type erasure.

## References

- [Java Language Specification, Java SE 25 – §4.6 Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6) — erasure rules for types and type variables.
- [Java Language Specification, Java SE 25 – §4.7 Reifiable Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.7) — types fully representable at runtime, relevant to `instanceof` and arrays.
- [Java SE 25 API – `Class.getGenericSuperclass()` and `getTypeParameters()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html) — reading the generic signature of a superclass and type variables of a class declaration.
- [Java SE 25 API – `ParameterizedType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/ParameterizedType.html), [`TypeVariable`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/TypeVariable.html) — analyzing declared type arguments and unbound type variables.
- [Java SE 25 API – `Field.getGenericType()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Field.html#getGenericType()) — reading field signatures; [`Class.cast()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html#cast(java.lang.Object)) — checking a value against a provided runtime class.
