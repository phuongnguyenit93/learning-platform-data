# Inspecting Generic Types of Fields, Parameters, and Return Values

## 1. Why Is Reflection Needed for Generics?

`Generics` were introduced in Java 5 so the compiler can type-check constructs such as `List<String>`, `Map<Long, Order>`, and generic methods. In modern Java, JSON processing libraries, data mapping tools, API validators, and frameworks still routinely read the **generic type declarations** of fields or methods to decide how to handle metadata.

Example:

```java
import java.util.List;

class UserProfile {
    List<String> tags;
}
```

Normally, `UserProfile.class.getDeclaredField("tags").getType()` only returns `List.class`. If we want to know that the field is **declared** as `List<String>`, we must use `getGenericType()` and the `java.lang.reflect.Type` interface.

Java still uses **type erasure**: most type parameters are not retained on individual objects at runtime. Reflection can read generic information stored in the declared signatures of classes, fields, and methods, but that does not mean you can query the exact type argument that every generic object was created with.

This lesson focuses on practical operations:

- Reading the generic declared type of a **field** using `Field.getGenericType()`.
- Reading the generic types of **method parameters** using `Method.getGenericParameterTypes()`.
- Reading the generic type of a **return value** using `Method.getGenericReturnType()`.
- Analyzing `Type` structures such as `ParameterizedType`, `TypeVariable`, `WildcardType`, and `GenericArrayType`.
- Distinguishing declaration generic metadata from the actual types of data elements, handling unresolved types, and ensuring safety when using reflection.

## 2. Two API Groups: Erased Types and Generic Declared Types

Suppose we have a class:

```java
import java.util.List;
import java.util.Map;

class ProductService {
    List<String> names;

    Map<String, Integer> countByName(List<String> input, int limit) {
        return java.util.Collections.emptyMap();
    }
}
```

Basic and generic reflection APIs reflect **two different views** of the same declaration:

| Inspection Site | API for Erased/Raw Type | API for Generic Declared Type |
| --- | --- | --- |
| Field | `Field.getType()` → `Class<?>` | `Field.getGenericType()` → `Type` |
| Method parameters | `Method.getParameterTypes()` → `Class<?>[]` | `Method.getGenericParameterTypes()` → `Type[]` |
| Return value | `Method.getReturnType()` → `Class<?>` | `Method.getGenericReturnType()` → `Type` |
| Single parameter (Java 8+) | `Parameter.getType()` | `Parameter.getParameterizedType()` |

With the example above:

- The `names` field has erased type `java.util.List`; its declared generic type is `java.util.List<java.lang.String>`.
- The first parameter `input` has erased type `List`; its generic declaration is `List<String>`.
- The `limit` parameter has type `int` in both views, because it is not itself a parameterized type.
- The return type `Map<String, Integer>` has erased type `Map`, while `getGenericReturnType()` still sees the two type arguments.

**Only use `getType()` or `getReturnType()` when you need the runtime `Class`; use the `getGeneric...()` variants when you need to inspect declarations with type parameters.**

### 2.1. `Type` Is Not Always `Class`

A common mistake is casting directly:

```java
import java.lang.reflect.Field;
import java.lang.reflect.Type;
import java.util.List;

class Sample {
    List<String> values;
}

Field field = Sample.class.getDeclaredField("values");
Type declaredType = field.getGenericType();

// Class<?> cls = (Class<?>) declaredType;
// Có thể ném ClassCastException: declaredType là ParameterizedType.
```

The `Field`-reading snippet above is an **illustration placed inside a method** declaring `throws NoSuchFieldException` or handling the corresponding exception. When a field has a parameterized type such as `List<String>`, `Type` is usually a `ParameterizedType`, not a `Class<?>`.

To handle it properly, check the kind of `Type` before casting.

## 3. The `java.lang.reflect.Type` Taxonomy

`Type` is the common interface representing type forms in reflection metadata. Common forms:

| Kind | Example in Java Declaration | Meaning When Read |
| --- | --- | --- |
| `Class<?>` | `String`, `int`, `String[]`, raw `List` | A type directly representable by `Class` |
| `ParameterizedType` | `List<String>`, `Map<String, Long>` | A type with declared type arguments |
| `TypeVariable<?>` | `T` in `class Box<T>` | A type variable declared on a class or method |
| `WildcardType` | `? extends Number`, `? super Integer` | A type argument with a wildcard symbol and bounds |
| `GenericArrayType` | `T[]`, `List<String>[]` | An array type whose component is a generic type not fully representable by `Class` |

A complex type can nest these forms. For instance:

```java
Map<String, List<? extends Number>>
```

is understood as a tree:

```text
ParameterizedType: Map<String, List<? extends Number>>
  raw type: Map
  argument[0]: Class String
  argument[1]: ParameterizedType List<? extends Number>
    raw type: List
    argument[0]: WildcardType ? extends Number
      upper bound: Class Number
```

The key is **not just reading `getTypeName()` and parsing the string by splitting characters**. When reliable logic is needed, use the sub-interfaces of `Type` to query the declaration structure.

## 4. Reading a Field's Generic Type with `Field.getGenericType()`

Example with regular, nested generic, and type-variable fields:

```java
import java.util.List;
import java.util.Map;

class Inventory<T extends Number> {
    List<String> tags;
    Map<String, List<? extends Number>> quantities;
    T currentQuantity;
    List<String>[] batches;
    String[] codes;
}
```

Using reflection:

```java
import java.lang.reflect.Field;
import java.lang.reflect.Type;

Field tags = Inventory.class.getDeclaredField("tags");

Class<?> erased = tags.getType();
Type generic = tags.getGenericType();

System.out.println(erased.getTypeName());
// java.util.List

System.out.println(generic.getTypeName());
// java.util.List<java.lang.String>
```

The statements above are an illustrative snippet inside a method handling `NoSuchFieldException`.

`Field.getGenericType()` returns metadata **declared on the field**, including nested type arguments when generic signatures are available. For simple non-parameterized types such as `int` or `String`, the result can be a `Class` object directly.

### 4.1. Reading Type Arguments from `ParameterizedType`

To find out that `List<String>` has a declared element type of `String`:

```java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;

Type t = Inventory.class.getDeclaredField("tags").getGenericType();
if (t instanceof ParameterizedType) {
    ParameterizedType pt = (ParameterizedType) t;
    System.out.println(pt.getRawType().getTypeName());
    // java.util.List

    for (Type argument : pt.getActualTypeArguments()) {
        System.out.println(argument.getTypeName());
        // java.lang.String
    }
}
```

Three methods to remember:

- `getRawType()`: the base type declared in parameterized form, e.g. `java.util.List`.
- `getActualTypeArguments()`: an array of type arguments, e.g. `String` for `List<String>`, or `String` and `Integer` for `Map<String, Integer>`.
- `getOwnerType()`: the owner type when working with certain nested member types; the value may be `null` for top-level types like `List<String>`.

The method name `getActualTypeArguments()` can sometimes be misleading. In this context, "actual" refers to **type arguments in the declared signature**, not inspecting all objects currently held inside a list at runtime.

### 4.2. Nested Generic Types Must Be Read Recursively

For the `quantities` field of `Inventory`, the call:

```java
Type type = Inventory.class
        .getDeclaredField("quantities")
        .getGenericType();

ParameterizedType mapType = (ParameterizedType) type;
Type keyType = mapType.getActualTypeArguments()[0];   // String.class
Type valueType = mapType.getActualTypeArguments()[1]; // List<? extends Number>

ParameterizedType listType = (ParameterizedType) valueType;
Type elementType = listType.getActualTypeArguments()[0];

System.out.println(keyType.getTypeName());     // java.lang.String
System.out.println(elementType.getTypeName()); // ? extends java.lang.Number
```

`elementType` here is not `Number.class`. It is a `WildcardType` describing the `? extends Number` notation. Only cast to `Class<?>` after checking the kind and when the semantics truly allow doing so.

## 5. Reading Method Parameter Types

`Method.getGenericParameterTypes()` returns a `Type[]` array corresponding to the parameters in the method signature. In contrast, `Method.getParameterTypes()` only returns the `Class<?>` values after type erasure is applied.

```java
import java.util.List;
import java.util.Map;

class QueryService {
    public Map<String, Long> count(
            List<String> categories,
            Map<String, ? extends Number> weights,
            int limit) {
        return java.util.Collections.emptyMap();
    }
}
```

Look up the method using the **erased** parameter types:

```java
import java.lang.reflect.Method;
import java.lang.reflect.Type;
import java.util.List;
import java.util.Map;

Method method = QueryService.class.getDeclaredMethod(
        "count", List.class, Map.class, int.class);

Type[] parameters = method.getGenericParameterTypes();
for (int i = 0; i < parameters.length; i++) {
    System.out.println(i + ": " + parameters[i].getTypeName());
}
```

Output:

```text
0: java.util.List<java.lang.String>
1: java.util.Map<java.lang.String, ? extends java.lang.Number>
2: int
```

In the `getDeclaredMethod(...)` call, you cannot pass `List<String>.class` or `Map<String, ? extends Number>.class`. **Java does not support class literals for parameterized types**; only `List.class` and `Map.class` exist. After finding the method, `getGenericParameterTypes()` reads the declared parameterized types.

### 5.1. Distinguishing Parameter Types from Parameter Names

Generic type APIs do not depend on whether parameter names are retained in the class file. For example, even without compiling with the `-parameters` option, `getGenericParameterTypes()` can still return `List<String>` and `Map<String, ? extends Number>` based on the stored generic signature.

In Java 8+, `Method.getParameters()` and `Parameter.getParameterizedType()` provide a way to iterate through each parameter as a `Parameter` object:

```java
import java.lang.reflect.Parameter;

for (Parameter parameter : method.getParameters()) {
    System.out.println(parameter.getParameterizedType().getTypeName());
}
```

If you need the **original parameter names** to generate error messages or map requests, note that retaining names in class files depends on compilation flags; `Parameter.getName()` may return names like `arg0`, `arg1`. Do not infer source parameter names solely from generic types.

### 5.2. Constructors Also Have Generic Parameters

A constructor can take a parameterized argument list. When needed, `Constructor.getGenericParameterTypes()` can be used with the same principle. However, this lesson focuses on fields and methods since those are the places most commonly encountered in metadata-processing libraries.

## 6. Reading the Generic Type of a Return Value

With the `QueryService.count(...)` method above:

```java
import java.lang.reflect.Method;
import java.lang.reflect.Type;

Method method = QueryService.class.getDeclaredMethod(
        "count", java.util.List.class, java.util.Map.class, int.class);

Class<?> erasedReturn = method.getReturnType();
Type genericReturn = method.getGenericReturnType();

System.out.println(erasedReturn.getTypeName());
// java.util.Map

System.out.println(genericReturn.getTypeName());
// java.util.Map<java.lang.String, java.lang.Long>
```

When wanting to find the type declared in the value part of `Map<String, Long>`:

```java
if (genericReturn instanceof ParameterizedType) {
    ParameterizedType mapType = (ParameterizedType) genericReturn;
    Type[] args = mapType.getActualTypeArguments();
    System.out.println(args[0].getTypeName()); // java.lang.String
    System.out.println(args[1].getTypeName()); // java.lang.Long
}
```

The illustrative snippets above assume appropriate imports of `java.lang.reflect.ParameterizedType` and `java.lang.reflect.Type`. Reading the return type does not require invoking the business method `count(...)`; reflection only inspects the declaration.

For a method returning `void`, `getGenericReturnType()` returns the `Class` object representing `void`. For a method directly returning `String`, the result is also `Class<String>`. Only when the signature has generic structure does `Type` need further analysis.

## 7. `TypeVariable`: The Name `T` Is Not Yet a Concrete Type

Consider:

```java
import java.util.List;

class Box<T extends Number> {
    T value;

    T choose(List<? extends T> candidates, T fallback) {
        return fallback;
    }
}
```

Reading these types:

- `Box.class.getDeclaredField("value").getGenericType()` is a `TypeVariable` named `T`.
- The second parameter of `choose(...)` is also declared as `T`.
- The return type of `choose(...)` is `T`.
- The field's `getType()` and the method's erased return type are `Number.class`, because `Number` is the first bound of `T`.

Analyzing a type variable:

```java
import java.lang.reflect.Type;
import java.lang.reflect.TypeVariable;

Type t = Box.class.getDeclaredField("value").getGenericType();
if (t instanceof TypeVariable<?>) {
    TypeVariable<?> variable = (TypeVariable<?>) t;
    System.out.println(variable.getName()); // T

    for (Type bound : variable.getBounds()) {
        System.out.println(bound.getTypeName()); // java.lang.Number
    }
}
```

`TypeVariable.getBounds()` reveals the declared **upper bounds**. It does **not** tell whether `T` was substituted with `Integer` or `Long` in any specific instance.

Example:

```java
Box<Integer> intBox = new Box<Integer>();
Box<Long> longBox = new Box<Long>();

System.out.println(intBox.getClass() == longBox.getClass()); // true
```

Both objects share the same runtime class `Box.class`. Substituting `T` in source code does not automatically create two distinct runtime classes.

### 7.1. Generic Methods Have Their Own Type Variables

```java
class GenericHelper {
    public static <E extends CharSequence> E identity(E value) {
        return value;
    }
}
```

Reflecting on `identity` gives `getGenericReturnType()` as type variable `E`, and `Method.getTypeParameters()` provides the declaration `E extends CharSequence`. This data describes the **method's** signature, not the specific type of each invocation like `identity("abc")`.

## 8. `WildcardType`: Reading `extends` and `super`

For `List<? extends Number>` or `List<? super Integer>`, the type argument inside `ParameterizedType` is a `WildcardType`.

```java
import java.util.List;

class RangeData {
    List<? extends Number> producers;
    List<? super Integer> consumers;
}
```

How to read bounds:

```java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.lang.reflect.WildcardType;

Type listType = RangeData.class
        .getDeclaredField("consumers")
        .getGenericType();

ParameterizedType parameterized = (ParameterizedType) listType;
WildcardType wildcard =
        (WildcardType) parameterized.getActualTypeArguments()[0];

for (Type upper : wildcard.getUpperBounds()) {
    System.out.println("upper = " + upper.getTypeName());
}
for (Type lower : wildcard.getLowerBounds()) {
    System.out.println("lower = " + lower.getTypeName());
}
```

With `? super Integer`, the lower bounds contain `Integer`; the default upper bound is `Object`. With `? extends Number`, the upper bounds contain `Number` and there are no declared lower bounds.

| Wildcard Type | `getUpperBounds()` | `getLowerBounds()` |
| --- | --- | --- |
| `?` | `Object` | Empty |
| `? extends Number` | `Number` | Empty |
| `? super Integer` | `Object` | `Integer` |

A wildcard expresses a **constraint**, not a single specific element type. Therefore, a metadata reader should not convert `? extends Number` into `Number.class` and claim every runtime element has exact class `Number`.

## 9. `GenericArrayType`: Arrays Containing Generic Components

A field of type `String[]` normally has `getGenericType()` as the `Class` representing the array. However, for `T[]` or `List<String>[]`, reflection uses `GenericArrayType` because the component type is not a simple `Class`.

```java
import java.util.List;

class ArrayFields<T> {
    String[] ordinary;
    List<String>[] grouped;
    T[] values;
}
```

Reading the component type:

```java
import java.lang.reflect.GenericArrayType;
import java.lang.reflect.Type;

Type groupedType = ArrayFields.class
        .getDeclaredField("grouped")
        .getGenericType();

if (groupedType instanceof GenericArrayType) {
    GenericArrayType arrayType = (GenericArrayType) groupedType;
    Type component = arrayType.getGenericComponentType();
    System.out.println(component.getTypeName());
    // java.util.List<java.lang.String>
}
```

This does not mean you can directly instantiate `new List<String>[10]`. **Declaring** a field of a generic array type and **creating an array of a non-reifiable type** are two separate things; Java does not allow directly creating an array with a component type like `List<String>`.

## 10. Complete Runnable Program

The following complete example demonstrates reading fields, parameters, and return values of the same generic class. Save it as `GenericReflectionDemo.java`.

```java
import java.lang.reflect.Field;
import java.lang.reflect.GenericArrayType;
import java.lang.reflect.Method;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.lang.reflect.TypeVariable;
import java.lang.reflect.WildcardType;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public class GenericReflectionDemo {
    static class Repository<T extends Number> {
        List<String> labels;
        Map<String, List<? extends Number>> metrics;
        T current;
        List<String>[] batches;
        String[] ordinaryArray;

        public List<? super T> merge(List<? extends T> input, T value) {
            List<T> result = new ArrayList<T>();
            result.addAll(input);
            result.add(value);
            return result;
        }
    }

    private static void showType(Type type, String indent) {
        System.out.println(indent + type.getTypeName());

        if (type instanceof ParameterizedType) {
            ParameterizedType parameterized = (ParameterizedType) type;
            showType(parameterized.getRawType(), indent + "  raw: ");

            Type[] arguments = parameterized.getActualTypeArguments();
            for (int i = 0; i < arguments.length; i++) {
                showType(arguments[i], indent + "  arg[" + i + "]: ");
            }
        } else if (type instanceof TypeVariable<?>) {
            TypeVariable<?> variable = (TypeVariable<?>) type;
            // Không phân tích đệ quy bounds vì có thể tự tham chiếu.
            for (Type bound : variable.getBounds()) {
                System.out.println(indent + "  bound: " + bound.getTypeName());
            }
        } else if (type instanceof WildcardType) {
            WildcardType wildcard = (WildcardType) type;
            for (Type upper : wildcard.getUpperBounds()) {
                System.out.println(indent + "  upper: " + upper.getTypeName());
            }
            for (Type lower : wildcard.getLowerBounds()) {
                System.out.println(indent + "  lower: " + lower.getTypeName());
            }
        } else if (type instanceof GenericArrayType) {
            GenericArrayType array = (GenericArrayType) type;
            showType(array.getGenericComponentType(), indent + "  component: ");
        }
    }

    public static void main(String[] args)
            throws ReflectiveOperationException {
        String[] fieldNames = {
            "labels", "metrics", "current", "batches", "ordinaryArray"
        };

        for (String name : fieldNames) {
            Field field = Repository.class.getDeclaredField(name);
            System.out.println("FIELD " + name
                    + " | erased=" + field.getType().getTypeName());
            showType(field.getGenericType(), "  generic: ");
        }

        // T extends Number nên tham số T bị xóa thành Number.
        Method merge = Repository.class.getDeclaredMethod(
                "merge", List.class, Number.class);

        Type[] genericParameters = merge.getGenericParameterTypes();
        Class<?>[] erasedParameters = merge.getParameterTypes();
        for (int i = 0; i < genericParameters.length; i++) {
            System.out.println("PARAM " + i
                    + " | erased=" + erasedParameters[i].getTypeName());
            showType(genericParameters[i], "  generic: ");
        }

        System.out.println("RETURN | erased="
                + merge.getReturnType().getTypeName());
        showType(merge.getGenericReturnType(), "  generic: ");
    }
}
```

Notable lines in the output:

```text
FIELD labels | erased=java.util.List
  generic: java.util.List<java.lang.String>
FIELD current | erased=java.lang.Number
  generic: T
FIELD ordinaryArray | erased=java.lang.String[]
  generic: java.lang.String[]
PARAM 0 | erased=java.util.List
  generic: java.util.List<? extends T>
PARAM 1 | erased=java.lang.Number
  generic: T
RETURN | erased=java.util.List
  generic: java.util.List<? super T>
```

The program also prints detailed lines for `raw`, type arguments, wildcard bounds, and generic arrays. This is the **declared metadata structure**, not data read from a specific `Repository<Integer>` or `Repository<Long>` instance.

Technical points of the sample code:

- Does not assume the ordering of `getDeclaredFields()`; the program accesses fields by chosen names.
- Looks up the method using the erased types `List.class` and `Number.class`.
- Checks `instanceof` before casting `Type` to a sub-interface.
- For `TypeVariable`, only prints bound names rather than recursing uncontrollably. Types such as `T extends Comparable<T>` can create cycles if a type-traversal utility does not track visited nodes.

## 11. Important Limitation: Metadata Does Not Eliminate Type Erasure

Reflection can read the declaration:

```java
List<String> labels;
```

but **cannot reliably deduce from any arbitrary `ArrayList` instance that the type argument at object creation time was `String`**:

```java
List<String> names = new ArrayList<String>();
List<Integer> counts = new ArrayList<Integer>();

System.out.println(names.getClass() == counts.getClass()); // true
```

Both objects belong to the same runtime class `ArrayList`; the type argument `String` or `Integer` is not normally stored as a separate runtime type field for each instance.

A useful **conditional** exception is a subclass that **concretely declares** the type argument on its superclass/interface:

```java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.util.ArrayList;

class StringList extends ArrayList<String> {
}

Type parent = StringList.class.getGenericSuperclass();
ParameterizedType parameterized = (ParameterizedType) parent;
System.out.println(parameterized.getActualTypeArguments()[0].getTypeName());
// java.lang.String
```

The `String` information here comes from the **superclass signature declared in `StringList`**, not because an `ArrayList<String>` object carries full type parameter information on its own. `getGenericSuperclass()` and `getGenericInterfaces()` can help analyze declared signatures in an inheritance chain; if `TypeVariable` resolution across multiple inheritance levels is needed, a type-variable mapping must be built between levels rather than just reading one field and casting to `Class`.

### 11.1. Reflection Does Not Validate Data Inside Collections

If a field is declared `List<String>`, `getGenericType()` tells you the **type intent in source code**. It does not iterate over or check every list element at runtime. Code using raw types or unchecked casts can cause the actual collection to hold invalidly typed data and fail when used.

Therefore, JSON converters, database mappers, or frameworks receiving external data still need to validate/decode valid data. Generic metadata helps design processing rules, but it is not a guarantee that current values satisfy all constraints.

## 12. Error Handling and Using Reflection Safely

Reflection APIs can throw exceptions depending on the access point and type signature:

| Situation | Recommended Response |
| --- | --- |
| Field does not exist | `getDeclaredField(...)` throws `NoSuchFieldException`; check the name and handle explicitly |
| Method not found | `getDeclaredMethod(...)` throws `NoSuchMethodException`; remember to use erased parameter types |
| Casting every `Type` to `Class<?>` | May throw `ClassCastException`; branch by `Type` kind |
| Invalid generic signature in class file | `GenericSignatureFormatError` may occur when reading metadata |
| Referenced type in signature no longer exists | `TypeNotPresentException` may occur |
| Parameterized type cannot be validly represented | `MalformedParameterizedTypeException` may occur |
| Using reflection to access private data | May hit access restrictions, especially with Java modules; separate reading metadata from accessing data |

Do not catch all reflection errors and assume "no generics means default to `Object`." When metadata is missing or an incompatible signature is present, a library should return a clearly classified result or report an error at the boundary where data is trusted.

### 12.1. Should `getTypeName()` Be Used for Logic?

`Type.getTypeName()` is useful for logging and displaying types such as `java.util.Map<java.lang.String, java.lang.Integer>`. This method has existed since Java 8 and continues to be used in modern Java.

Do not compare strings like `type.getTypeName().equals("java.util.List<java.lang.String>")` to decide types. Inspect `ParameterizedType.getRawType()`, `getActualTypeArguments()`, `WildcardType.getUpperBounds()`, and the corresponding `Type` kinds. Strings are only for presentation; the `Type` structure is the interface to use for logic.

### 12.2. When to Use `getGeneric...()`?

| Need | Appropriate API |
| --- | --- |
| Check whether a field has runtime type `List` | `field.getType()`, then check against `List.class` |
| Know whether a field declares `List<String>` or `List<Integer>` | `field.getGenericType()` |
| Find a method overload via reflection | `getDeclaredMethod(name, erasedParameterTypes...)` |
| Analyze parameter declaration `List<? extends Number>` | `method.getGenericParameterTypes()` |
| Know whether a method declares returning `Map<String, Integer>` | `method.getGenericReturnType()` |
| Inspect type arguments of a concretely declared superclass | `getGenericSuperclass()` and analyze `Type` |
| Check the class of individual runtime data elements | Inspect each actual value; generic metadata does not replace this step |

## 13. Self-Practice Exercises

1. Create a class with fields `List<Long> ids`, `Map<String, List<Integer>> index`, `String title`, and `List<? super Integer> receivers`. Use reflection to print `getType()` and `getGenericType()`; explain why the results differ.
2. Write a method `Map<String, Double> calculate(List<String> names, int limit)`. Look up the method using `getDeclaredMethod`; print each `Type` of the parameters and return type.
3. Extract the type argument inside `List<? super Integer>` and inspect `getLowerBounds()`. Compare it with `List<? extends Number>`.
4. Create a class `Holder<T extends Number>` with field `T value`. Compare `getType()` and `getGenericType()`. Try creating `Holder<Integer>` and `Holder<Long>` and explain why reflection does not automatically tell the type argument of the two instances.
5. Write a function to analyze `Type` across each branch: `Class`, `ParameterizedType`, `TypeVariable`, `WildcardType`, `GenericArrayType`. Test with nested structures and self-referential type bounds, ensuring no infinite recursion occurs.

## 14. Rules for Modern Projects

When reading generic metadata, start from the **declaration you need to analyze**: `Field` for fields, `Method` for parameters and return types. Use `getGenericType()`, `getGenericParameterTypes()`, and `getGenericReturnType()` to obtain `Type` objects; then classify them by concrete sub-interface before inspecting their structure.

Maintain a clear boundary between **declared types** and **runtime values**. Generic metadata helps frameworks understand the code's type contracts, but type erasure still exists and does not remove the need for data validation. For shared reflection utilities, handle nested types, wildcards, type variables, and malformed signatures explicitly instead of assuming every type can be converted to `Class<?>`.

## References

- [Java SE API – `Field.getGenericType()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Field.html#getGenericType()) — reading the generic declared type of a field.
- [Java SE API – `Method.getGenericParameterTypes()` and `Method.getGenericReturnType()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html) — reading parameters and return value according to generic declarations.
- [Java SE API – `java.lang.reflect.Type`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Type.html), [`ParameterizedType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/ParameterizedType.html), [`TypeVariable`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/TypeVariable.html), [`WildcardType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/WildcardType.html), [`GenericArrayType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/GenericArrayType.html) — kinds of generic metadata.
- [Java Language Specification – §4.6 Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6) — type erasure rules of Java generics.
- [Java Language Specification – §8.4.4 Generic Methods](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.4) — type variables and type bounds of generic methods.
