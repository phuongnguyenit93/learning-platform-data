# WildcardType and Upper/Lower Bounds

## 1. Problem: Inspecting Wildcard Notation Using Reflection

In Java, generics allow expressing contracts such as `List<? extends Number>`, `List<? super Integer>`, or `List<?>`. Wildcards allow APIs to accept more list types while still maintaining type checking at compile time.

When writing metadata-processing libraries, component registries, documentation generators, or type-mapping frameworks, we sometimes need to **inspect the generic declaration of a field, parameter, or return type**. Reflection provides the `java.lang.reflect.WildcardType` interface to represent the `?` symbol and its bounds.

For example, from the declaration:

```java
List<? extends Number> values;
```

Reflection can trace the structure:

```text
Field: values
└── ParameterizedType: java.util.List<? extends java.lang.Number>
    ├── raw type: java.util.List
    └── type argument[0]: WildcardType
        ├── upper bounds: [java.lang.Number]
        └── lower bounds: []
```

`WildcardType` is a **model of the declared type**. It is not a list, nor does it automatically tell you the actual objects currently inside the list at runtime. This is the core point when using reflection with generics after *type erasure*.

After this lesson, you should be able to:

- Distinguish the meanings of `? extends T`, `? super T`, and `?` in generics.
- Obtain a `WildcardType` from a `Field`, `Method`, or a nested `ParameterizedType`.
- Correctly explain the results of `getUpperBounds()` and `getLowerBounds()`.
- Handle bounds represented by `Class`, `ParameterizedType`, or `TypeVariable`.
- Avoid incorrect runtime-type inferences and avoid using reflection to bypass type-safety guarantees.

## 2. Reviewing the Three Wildcard Forms

### 2.1. Upper Bound: `? extends T`

`List<? extends Number>` describes a list whose element type is **an unknown type that is a subtype of `Number` or `Number` itself**.

```java
import java.util.List;

static double sum(List<? extends Number> numbers) {
    double result = 0.0;
    for (Number number : numbers) {
        result += number.doubleValue();
    }
    return result;
}

double a = sum(List.of(1, 2, 3));       // List<Integer>
double b = sum(List.of(1.5, 2.5));       // List<Double>
```

Reading elements as `Number` is valid. However, **you cannot arbitrarily add an `Integer` or `Double`** to this list: the actual element type may be another subtype of `Number`.

```java
static void cannotInsert(List<? extends Number> numbers) {
    Number first = numbers.get(0); // được
    // numbers.add(42);           // lỗi biên dịch
    numbers.add(null);             // hợp lệ về mặt hệ thống kiểu
}
```

An upper-bounded wildcard is commonly called a **producer** position, because receiving code can read values under the upper-bound type.

### 2.2. Lower Bound: `? super T`

`List<? super Integer>` describes a list whose element type is **an unknown type that is `Integer` or a supertype of `Integer`**, such as `Number` or `Object`.

```java
static void appendDefaults(List<? super Integer> target) {
    target.add(10);  // hợp lệ
    target.add(20);  // hợp lệ

    Object element = target.get(0); // chỉ bảo đảm đọc dưới kiểu Object
    // Integer value = target.get(0); // lỗi biên dịch
}
```

We can write `Integer` values into a list taking `? super Integer`. Conversely, when reading, Java only guarantees the result is `Object` because the list could be a `List<Object>` containing non-`Integer` values.

A lower-bounded wildcard is typically suited for a **consumer** position.

### 2.3. Unbounded: `?`

`List<?>` represents a list whose element type is unspecified. We can read each element as `Object`, but cannot add any non-`null` value without knowing the actual element type.

```java
static void describe(List<?> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}

describe(List.of("A", "B"));
describe(List.of(100, 200));
```

Regarding bounds, `?` has an implicit upper bound of `Object` and no declared lower bound. That does not make it equivalent to `List<Object>`: `List<String>` can be passed to `List<?>`, but cannot be automatically assigned to `List<Object>`.

| Declaration | Can Read As | Can Add Non-Null Elements |
| --- | --- | --- |
| `List<? extends Number>` | `Number` | No, unless additional type info exists |
| `List<? super Integer>` | `Object` | `Integer` |
| `List<?>` | `Object` | No |

The mnemonic **PECS — Producer Extends, Consumer Super** is useful when designing API signatures. This is a rule for **compile-time type checking**; `WildcardType` lets us **observe that signature via reflection**.

## 3. Where Does WildcardType Sit in the Reflection System?

Generic declarations can contain multiple forms of `Type`:

| Reflection Type | Common Representation |
| --- | --- |
| `Class<?>` | Concrete types such as `String`, `Number`, or raw type `List` |
| `ParameterizedType` | Parameterized types such as `List<String>`, `Map<String, Integer>` |
| `WildcardType` | Wildcard arguments such as `? extends Number`, `? super Integer`, `?` |
| `TypeVariable<?>` | Named type parameters such as `T` in `class Box<T>` |
| `GenericArrayType` | Array types with non-reifiable generic components such as `T[]` |

All of these are ways of representing a `java.lang.reflect.Type`. Notably, when encountering a declaration `List<? extends Number>`:

- **The whole declaration `List<? extends Number>`** is a `ParameterizedType`.
- **The argument `? extends Number` inside `List`** is the `WildcardType`.
- **The bound `Number`** is usually a `Class<?>`.

Therefore, do not immediately cast the result of `Field.getGenericType()` to `WildcardType`. First identify the outer type, then navigate to the appropriate generic argument.

```java
Type declared = field.getGenericType();

if (declared instanceof ParameterizedType parameterized) {
    Type[] arguments = parameterized.getActualTypeArguments();
    if (arguments.length > 0 && arguments[0] instanceof WildcardType wildcard) {
        // Đã tìm được wildcard của đối số generic đầu tiên.
    }
}
```

The code uses *pattern matching for instanceof* (standard syntax since Java 16) for clarity. On older Java versions, you can check with `instanceof` and then cast in the traditional way. The `WildcardType` API remains a modern reflection mechanism, even though it was introduced in Java 5.

## 4. Two Key Methods: getUpperBounds and getLowerBounds

`WildcardType` exposes two methods:

```java
Type[] getUpperBounds();
Type[] getLowerBounds();
```

Each method returns a **`Type[]` array**, not `Class<?>[]`. This matters because a bound can be a nested generic type or a type parameter.

| Wildcard Notation | `getUpperBounds()` | `getLowerBounds()` |
| --- | --- | --- |
| `? extends Number` | `[Number]` | `[]` |
| `? super Integer` | `[Object]` | `[Integer]` |
| `?` | `[Object]` | `[]` |
| `? extends Comparable<?>` | `[Comparable<?>]` | `[]` |
| `? extends T` where `T extends Number` | `[T]` | `[]` |

When no upper bound is explicitly written, `getUpperBounds()` returns the implicit upper bound `Object`. When there is no lower bound, `getLowerBounds()` returns an empty array.

**Do not confuse `? super Integer` with "upper bound is Integer."** In this case, `Integer` is the **lower bound**, while the implicit upper bound remains `Object`.

A general-purpose reflection API should iterate through the `Type[]` array instead of assuming the first element is a `Class<?>`. For common wildcard declarations in Java, we usually see one upper bound and zero or one lower bound, yet the API uses array form to represent structure according to the reflection contract.

## 5. Complete Example: Reading Bounds from Fields and Method Parameters

Create `WildcardReflectionDemo.java`. The example below uses pure JDK APIs and modern Java syntax.

```java
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.lang.reflect.WildcardType;
import java.util.Arrays;
import java.util.List;
import java.util.Map;

public class WildcardReflectionDemo {

    static final class Samples {
        List<? extends Number> upper;
        List<? super Integer> lower;
        List<?> unknown;
        Map<String, List<? super Integer>> nested;

        public void copy(
                List<? extends Integer> source,
                List<? super Integer> destination) {
            destination.addAll(source);
        }
    }

    private static String names(Type[] bounds) {
        return Arrays.toString(
                Arrays.stream(bounds)
                      .map(Type::getTypeName)
                      .toArray(String[]::new));
    }

    private static void inspectWildcard(Type argument) {
        if (!(argument instanceof WildcardType wildcard)) {
            System.out.println("Not a wildcard: " + argument.getTypeName());
            return;
        }

        System.out.println("  wildcard = " + wildcard.getTypeName());
        System.out.println("  upper = " + names(wildcard.getUpperBounds()));
        System.out.println("  lower = " + names(wildcard.getLowerBounds()));
    }

    public static void main(String[] args)
            throws NoSuchFieldException, NoSuchMethodException {

        // A. Các trường List với ba loại wildcard.
        for (String fieldName : List.of("upper", "lower", "unknown")) {
            Field field = Samples.class.getDeclaredField(fieldName);
            Type genericType = field.getGenericType();

            System.out.println(fieldName + ": " + genericType.getTypeName());
            if (genericType instanceof ParameterizedType listType) {
                Type argument = listType.getActualTypeArguments()[0];
                inspectWildcard(argument);
            }
        }

        // B. Bên trong Map<String, List<? super Integer>>.
        Field nestedField = Samples.class.getDeclaredField("nested");
        ParameterizedType mapType =
                (ParameterizedType) nestedField.getGenericType();
        Type secondArgument = mapType.getActualTypeArguments()[1];
        ParameterizedType nestedList = (ParameterizedType) secondArgument;

        System.out.println("nested list: " + nestedList.getTypeName());
        inspectWildcard(nestedList.getActualTypeArguments()[0]);

        // C. Tham số phương thức: phản chiếu theo kiểu đã bị xóa (List.class).
        Method method = Samples.class.getDeclaredMethod(
                "copy", List.class, List.class);
        Type[] parameters = method.getGenericParameterTypes();

        for (int index = 0; index < parameters.length; index++) {
            ParameterizedType listType = (ParameterizedType) parameters[index];
            System.out.println("parameter " + index);
            inspectWildcard(listType.getActualTypeArguments()[0]);
        }
    }
}
```

Key output (abbreviated):

```text
upper: java.util.List<? extends java.lang.Number>
  wildcard = ? extends java.lang.Number
  upper = [java.lang.Number]
  lower = []
lower: java.util.List<? super java.lang.Integer>
  wildcard = ? super java.lang.Integer
  upper = [java.lang.Object]
  lower = [java.lang.Integer]
unknown: java.util.List<?>
  wildcard = ?
  upper = [java.lang.Object]
  lower = []
nested list: java.util.List<? super java.lang.Integer>
  wildcard = ? super java.lang.Integer
  upper = [java.lang.Object]
  lower = [java.lang.Integer]
parameter 0
  wildcard = ? extends java.lang.Integer
  upper = [java.lang.Integer]
  lower = []
parameter 1
  wildcard = ? super java.lang.Integer
  upper = [java.lang.Object]
  lower = [java.lang.Integer]
```

The `getGenericParameterTypes()` method reveals the **generic parameter declarations**, whereas `getParameterTypes()` reveals the **erased parameter types**. Therefore, `getDeclaredMethod("copy", List.class, List.class)` is the appropriate way to look up the reflective signature; you cannot write `List<Integer>.class` or `List<? super Integer>.class`.

## 6. Reading Nested Generic Structures

A field declaring:

```java
Map<String, List<? super Integer>> nested;
```

has the structure:

```text
ParameterizedType Map<String, List<? super Integer>>
├── Class String
└── ParameterizedType List<? super Integer>
    └── WildcardType ? super Integer
        ├── upper bound: Class Object
        └── lower bound: Class Integer
```

You cannot obtain the wildcard directly by casting `mapType.getActualTypeArguments()[1]` to `WildcardType`: the second argument of `Map` is **`List<? super Integer>`**, which is of kind `ParameterizedType`.

In practice, a generic signature reader should **recursively traverse** the forms of `Type`:

1. If `Class<?>`, read the type name or class information.
2. If `ParameterizedType`, retrieve the raw type, owner type if any, and iterate over each `getActualTypeArguments()`.
3. If `WildcardType`, iterate over `getUpperBounds()` and `getLowerBounds()`.
4. If `TypeVariable<?>`, inspect the parameter name and `getBounds()`.
5. If `GenericArrayType`, proceed with `getGenericComponentType()`.

This traversal approach prevents libraries from getting locked into simplistic assumptions like "every bound is a `Class<?>`" or "the wildcard is always at the first argument."

### Case Where the Bound Is ParameterizedType

```java
static final class NestedBound {
    List<? extends Comparable<?>> comparableValues;
}

Field field = NestedBound.class.getDeclaredField("comparableValues");
ParameterizedType list = (ParameterizedType) field.getGenericType();
WildcardType wildcard =
        (WildcardType) list.getActualTypeArguments()[0];
Type upper = wildcard.getUpperBounds()[0];

System.out.println(upper.getTypeName());
// java.lang.Comparable<?>

System.out.println(upper instanceof ParameterizedType); // true
```

This snippet illustrates that **an upper bound is not necessarily a `Class<?>`**. Here it is `Comparable<?>`, a parameterized type that itself contains another wildcard.

## 7. When the Upper Bound Contains a TypeVariable

Consider a generic class:

```java
class NumberContainer<T extends Number> {
    List<? extends T> data;
}

class IntegerContainer extends NumberContainer<Integer> {
}
```

Reading the declaration on the base class:

```java
Field field = NumberContainer.class.getDeclaredField("data");
ParameterizedType list = (ParameterizedType) field.getGenericType();
WildcardType wildcard =
        (WildcardType) list.getActualTypeArguments()[0];

Type upper = wildcard.getUpperBounds()[0];
System.out.println(upper.getTypeName());               // T
System.out.println(upper instanceof java.lang.reflect.TypeVariable<?>); // true

java.lang.reflect.TypeVariable<?> variable =
        (java.lang.reflect.TypeVariable<?>) upper;
System.out.println(variable.getName());                // T
System.out.println(variable.getBounds()[0].getTypeName()); // java.lang.Number
```

This is very important:

- The wildcard in the `data` field is declared as `? extends T`.
- `WildcardType.getUpperBounds()[0]` returns **`TypeVariable` named `T`**, and does not automatically substitute it with `Number` or `Integer`.
- The bounds of `T` itself can be read using `TypeVariable.getBounds()`.

Even though `IntegerContainer` extends `NumberContainer<Integer>`, reflecting directly on the field declaration in `NumberContainer` still shows the original signature containing `T`. To infer `T = Integer` in the subclass context, a library must also analyze `IntegerContainer.class.getGenericSuperclass()` and map type parameters through the hierarchy.

```java
Type parent = IntegerContainer.class.getGenericSuperclass();
System.out.println(parent.getTypeName());
// NumberContainer<java.lang.Integer>
```

Reflection provides the pieces of data to analyze, but does not automatically resolve all type substitutions across an arbitrary hierarchy. This is one reason why libraries handling complex generics have their own type-resolution engines.

## 8. Connection to PECS Through a Properly Typed API Example

Wildcards are not merely data to observe via reflection; they are a vital part of **generic contracts**.

Example of a method copying integers:

```java
import java.util.ArrayList;
import java.util.List;

static void appendIntegers(
        List<? extends Integer> source,
        List<? super Integer> destination) {
    for (Integer value : source) {
        destination.add(value);
    }
}

List<Integer> input = List.of(2, 4, 6);
List<Number> output = new ArrayList<>();

appendIntegers(input, output);
System.out.println(output); // [2, 4, 6]
```

`source` is the **producer**: reading `Integer` values. `destination` is the **consumer**: able to accept `Integer` even though it may be a list of `Number` or `Object`.

For a more general library, this can be lifted into a generic method:

```java
static <T> void appendAll(
        List<? extends T> source,
        List<? super T> destination) {
    for (T value : source) {
        destination.add(value);
    }
}

List<Integer> source = List.of(1, 2);
List<Number> destination = new ArrayList<>();
appendAll(source, destination);
```

If using reflection to inspect the two parameters of `appendAll`, the wildcard bounds are no longer a concrete class: `getUpperBounds()` of `? extends T` contains `TypeVariable T`, while `getLowerBounds()` of `? super T` also contains `TypeVariable T`. That result **accurately matches the source signature**, not a reflection bug.

## 9. Type Erasure and Limits of Runtime Information

**Type erasure** strips most information about generic arguments from runtime object types, whereas **declared generic signatures** can remain in class file metadata for reflection to read.

Distinguish the following two queries:

```java
Field field = Samples.class.getDeclaredField("upper");

System.out.println(field.getType());         // interface java.util.List
System.out.println(field.getGenericType());  // java.util.List<? extends java.lang.Number>
```

| Query | Indicates |
| --- | --- |
| `field.getType()` | The field type after erasure, here `List` |
| `field.getGenericType()` | The parameterized declaration `List<? extends Number>` if generic metadata is available |
| `method.getParameterTypes()` | Runtime types of parameters after erasure |
| `method.getGenericParameterTypes()` | Generic signatures of parameters |
| `method.getReturnType()` / `getGenericReturnType()` | Erased return type / return type with generic declaration |

This metadata **does not prove that actual elements in a specific `List` object conform to the signature**. For instance, raw-type code or unchecked casts can introduce improperly typed data and lead to `ClassCastException` when read.

```java
List<Integer> numbers = new ArrayList<>();
numbers.add(5);

Class<?> runtimeClass = numbers.getClass();
System.out.println(runtimeClass.getTypeParameters().length); // 1 đối với ArrayList
```

`getTypeParameters()` here states that **the `ArrayList` class is declared with one type parameter**, not that the current `numbers` object carries the type argument `Integer`. Another object such as `List<String>` can also be created from the same `ArrayList` class.

### Should Reflection Be Used to Validate Data?

Do not take `WildcardType` as proof that collection contents have been checked. If data arrives from JSON, network messages, plugins, or untrusted sources, values must be checked and converted according to the actual contract. Reflection primarily supplies **declared type descriptions**, not a replacement for data validation.

## 10. Common Mistakes

| Mistake | Why It Is Wrong | How to Handle |
| --- | --- | --- |
| Casting `field.getGenericType()` directly to `WildcardType` when declaring `List<?>` | The outer type is `ParameterizedType` | Call `getActualTypeArguments()` and then check `WildcardType` |
| Thinking `? super Integer` has upper bound `Integer` | `Integer` is the **lower bound** | Read `getLowerBounds()` separately; default upper bound is `Object` |
| Assuming `getUpperBounds()` always returns `Class<?>` | Can contain `ParameterizedType` or `TypeVariable` | Keep the value as `Type` and branch by kind |
| Thinking `?` and `? extends Object` can be distinguished solely by the two bounds arrays | Both have upper bound `Object` and empty lower bounds | Retain info from `getTypeName()`/signature if distinguishing written syntax is needed |
| Believing the generic type of an `ArrayList<Integer>` instance is visible at runtime | Instance generic arguments are typically erased | Rely on declarations with metadata or explicitly passed type information |
| Treating `List<? extends Number>` as a list you can add any `Number` to | Concrete element type is unknown | Only read using the upper bound or design an appropriate signature |
| Treating `List<? super Integer>` as a list that always contains only `Integer` | May be a `List<Object>` | When reading, handle as `Object` |
| Forgetting generics can be nested | Wildcard is not necessarily an argument of the outermost type | Traverse `ParameterizedType` recursively |
| Assuming reflection automatically deduces `T = Integer` when inspecting a field declared in a superclass | Substitution info belongs to the inheritance context | Analyze `getGenericSuperclass()` and map type variables |

In applications using the Java Platform Module System (JPMS), **reading generic metadata of a field** with `getGenericType()` does not require accessing the private value of the field. Avoid calling `setAccessible(true)` solely to inspect signatures; `opens`/`exports` rules and accessibility constraints when operating on members must still be respected when using deeper reflection.

## 11. Self-Check Exercises

### Exercise 1. Predict the Bounds

Given the fields:

```java
List<? extends CharSequence> a;
List<? super String> b;
List<?> c;
```

Write down the results of `getUpperBounds()` and `getLowerBounds()` for the wildcard in each field.

**Answers:**

| Field | Upper bounds | Lower bounds |
| --- | --- | --- |
| `a` | `[CharSequence]` | `[]` |
| `b` | `[Object]` | `[String]` |
| `c` | `[Object]` | `[]` |

### Exercise 2. Find the Incorrect Cast

```java
Field field = Samples.class.getDeclaredField("lower");
// WildcardType wildcard = (WildcardType) field.getGenericType();
```

Why is the commented-out line incorrect?

**Answer:** `getGenericType()` of the field `List<? super Integer>` returns `ParameterizedType` for `List`, not yet the wildcard. You must obtain `((ParameterizedType) field.getGenericType()).getActualTypeArguments()[0]`, check it, and cast it to `WildcardType`.

### Exercise 3. Inspect Nested Types Correctly

```java
Map<String, List<? extends Number>> values;
```

Describe the reflection type chain to read the `Number` bound.

**Answer:** `Map<...>` is a `ParameterizedType`. Its second argument is `List<? extends Number>`, another `ParameterizedType`. The first argument of `List` is a `WildcardType`; calling `getUpperBounds()` on it reveals `Number`.

### Exercise 4. Why Cannot Integer Be Read?

```java
class Holder<T extends Number> {
    List<? extends T> entries;
}

class IntHolder extends Holder<Integer> {
}
```

When inspecting the declaration of `entries` from `Holder.class`, why is the upper bound not directly `Integer`?

**Answer:** The original signature of `entries` is `? extends T`, so the returned bound is `TypeVariable T`. To replace `T` with `Integer`, you need to analyze the context `IntHolder extends Holder<Integer>` and apply a type-parameter mapping; reflection does not do that automatically when inspecting the field declaration on the base class alone.

### Exercise 5. API Design

You need a function that takes data from `List<Integer>` and puts it into `List<Number>` or `List<Object>`. Input elements are not modified, while the destination list has elements added. Which wildcards should be used?

**Answer:** Use `List<? extends Integer>` for the source and `List<? super Integer>` for the destination. For a generic method, you can use `<T> void copy(List<? extends T> source, List<? super T> destination)`.

## 12. Reference Documentation

- [Java SE 25 API — WildcardType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/WildcardType.html): meaning of `getUpperBounds()` and `getLowerBounds()`.
- [Java SE 25 API — ParameterizedType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/ParameterizedType.html): `getActualTypeArguments()` and generic arguments.
- [Java SE 25 API — TypeVariable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/TypeVariable.html): declaration and bounds of type variables.
- [Java SE 25 API — Field](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Field.html): `getType()` and `getGenericType()`.
- [Java SE 25 API — Method](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html): `getGenericParameterTypes()`, `getGenericReturnType()`.
- [Java Language Specification — `4.5.1 Type Arguments of Parameterized Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5.1): wildcards, upper/lower bounds, and type relationships.
- [Java Language Specification — `4.6 Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): meaning of erasure with generics.

**Key takeaway:** `WildcardType` describes a `?` type argument in a **declared generic signature**. `getUpperBounds()` reports upper bounds, and `getLowerBounds()` reports lower bounds; `? super T` still has an implicit upper bound of `Object`. When using reflection, navigate through `ParameterizedType` at the right level, keep values as `Type`, and distinguish declaration metadata from actual runtime value types.
