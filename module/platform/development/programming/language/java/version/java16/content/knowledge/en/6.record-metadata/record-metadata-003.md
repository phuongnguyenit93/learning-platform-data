# RecordComponent.getName, getType, and getGenericType

When using Java Reflection to read a record's structure, each element returned by `Class.getRecordComponents()` is a `RecordComponent` object. This object describes one component in the record header. The three methods most commonly used first are **`getName()`**, **`getType()`**, and **`getGenericType()`**: they respectively provide the name, the runtime type after type erasure, and the declared type preserving generic information.

This lesson belongs to the **Record Metadata** chapter of the **JAVA_VERSION_JAVA16** module. Records and their related reflection APIs were standardized in Java 16; the examples below use standard APIs that still apply in modern Java versions. The focus is on reading metadata accurately, especially distinguishing erased types from declared types.

## 1. Three Methods Providing Three Pieces of Information

Suppose we have the record:

```java
import java.util.List;

record SearchResult<T>(String query, T first, List<T> matches) {}
```

Each component can be inspected with the three methods:

| Method | Return type | Meaning |
| --- | --- | --- |
| `getName()` | `String` | Component name in the record header |
| `getType()` | `Class<?>` | `Class` object representing the type after type erasure |
| `getGenericType()` | `Type` | Declared type as a reflection model, preserving generic info when available |

For `SearchResult<T>`:

| Component | `getName()` | `getType()` | `getGenericType()` |
| --- | --- | --- | --- |
| `query` | `"query"` | `String.class` | `String.class` |
| `first` | `"first"` | `Object.class` | `T` (a `TypeVariable`) |
| `matches` | `"matches"` | `List.class` | `List<T>` (a `ParameterizedType`) |

Important point: `getType()` and `getGenericType()` are not interchangeable calls. If you only need to check the runtime type or compare against a concrete class, `getType()` is usually appropriate. If you need to generate schemas, display the declared type, or analyze generic parameters, use `getGenericType()`.

## 2. `getName()` — Reading the Component Name

Signature:

```java
public String getName()
```

This method returns the component name declared in the record header. For example:

```java
record Employee(long employeeId, String displayName) {}

// When iterating Employee.class.getRecordComponents():
// the first component is named "employeeId"
// the second component is named "displayName"
```

The component name is part of the record definition. It is useful when:

- Generating schemas or data-description documentation.
- Mapping components to property names in an interchange format.
- Producing contextual error messages, e.g., "component `employeeId` has an invalid type".
- Combining metadata with the corresponding accessor to read values from an instance.

`getName()` returns the name, not the component's value in a specific object. For instance, with `Employee employee`, to get the employee ID value you call `employee.employeeId()`; the metadata `Employee.class.getRecordComponents()[0].getName()` only returns `"employeeId"`.

## 3. `getType()` — Getting the Type as `Class<?>`

Signature:

```java
public Class<?> getType()
```

This method returns the `Class<?>` object representing the component type after Java's **type erasure** mechanism is applied.

For example:

```java
import java.math.BigDecimal;
import java.util.List;

record Invoice(
        long id,
        BigDecimal total,
        List<String> labels
) {}

// Invoice.class.getRecordComponents():
// id     -> long.class
// total  -> BigDecimal.class
// labels -> List.class
```

For non-generic types, the result is usually what you expect. For generic types, type parameters are erased according to Java rules:

- `List<String>` has `getType()` equal to `List.class`.
- An unbounded `T` in `record Box<T>(T value) {}` has `getType()` equal to `Object.class`.
- `T` in `record NumericBox<T extends Number>(T value) {}` has `getType()` equal to `Number.class` because the first bound is `Number`.

If a component has a primitive type, `getType()` returns the `Class` object for that primitive type, such as `int.class` or `long.class`; it does not automatically convert it to `Integer.class` or `Long.class`.

Example checking types using `getType()`:

```java
import java.lang.reflect.RecordComponent;
import java.util.List;

record Member(String name, List<String> roles, int level) {}

public class ComponentTypeDemo {
    public static void main(String[] args) {
        for (RecordComponent component : Member.class.getRecordComponents()) {
            Class<?> type = component.getType();
            System.out.printf("%s -> %s%n",
                    component.getName(), type.getTypeName());
        }
    }
}
```

Output:

```text
name -> java.lang.String
roles -> java.util.List
level -> int
```

`getType()` is suitable for checks such as:

```java
if (component.getType() == String.class) {
    // Handle a component whose type is String after type erasure.
}
```

However, this comparison does not distinguish `List<String>` from `List<Long>`, because both have the runtime type `List.class`. When you need to distinguish generic arguments, look at `getGenericType()`.

## 4. `getGenericType()` — Preserving Declared Type Information

Signature:

```java
public Type getGenericType()
```

This method returns an object belonging to the `java.lang.reflect.Type` hierarchy. The specific value may be:

- `Class<?>`: a class or primitive type without generic parameters.
- `ParameterizedType`: a parameterized type, such as `List<String>` or `Map<String, Integer>`.
- `TypeVariable<?>`: a type variable, such as `T`.
- `GenericArrayType`: an array type whose component is a generic type, such as `T[]`.
- `WildcardType`: a wildcard within a type expression, such as `List<? extends Number>`.

You should not assume the result is always `Class<?>`. That is the most important difference when working with `getGenericType()`.

### 4.1. Parameterized Types: `ParameterizedType`

Example:

```java
import java.util.List;
import java.util.Map;

record Directory(
        List<String> names,
        Map<String, Integer> scores
) {}
```

For the `names` component:

- `getType()` returns `List.class`.
- `getGenericType()` returns a `ParameterizedType` describing `List<String>`.

For the `scores` component:

- `getType()` returns `Map.class`.
- `getGenericType()` describes `Map<String, Integer>`.

You can read the type arguments using `ParameterizedType.getActualTypeArguments()`:

```java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.RecordComponent;
import java.lang.reflect.Type;
import java.util.List;

record Playlist(List<String> tracks) {}

public class ParameterizedComponentDemo {
    public static void main(String[] args) {
        RecordComponent tracks =
                Playlist.class.getRecordComponents()[0];

        Type genericType = tracks.getGenericType();
        if (genericType instanceof ParameterizedType parameterizedType) {
            System.out.println("Raw type: "
                    + parameterizedType.getRawType().getTypeName());

            for (Type argument :
                    parameterizedType.getActualTypeArguments()) {
                System.out.println("Type argument: "
                        + argument.getTypeName());
            }
        }
    }
}
```

Output:

```text
Raw type: java.util.List
Type argument: java.lang.String
```

Pattern matching for `instanceof` in the example above is modern Java syntax standardized since Java 16. It lets you check the type and declare the `parameterizedType` variable in the same expression.

### 4.2. Type Variables: `TypeVariable`

For a generic record:

```java
record Box<T>(T value) {}
```

The `value` component has:

- `getType()` returning `Object.class` if `T` declares no bounds.
- `getGenericType()` returning a `TypeVariable<?>` representing `T`.

Example reading the type variable name and bounds:

```java
import java.lang.reflect.RecordComponent;
import java.lang.reflect.Type;
import java.lang.reflect.TypeVariable;

record NumericBox<T extends Number>(T value) {}

public class TypeVariableDemo {
    public static void main(String[] args) {
        RecordComponent value =
                NumericBox.class.getRecordComponents()[0];

        System.out.println(value.getType().getTypeName());

        Type genericType = value.getGenericType();
        if (genericType instanceof TypeVariable<?> variable) {
            System.out.println("Variable: " + variable.getName());
            for (Type bound : variable.getBounds()) {
                System.out.println("Bound: " + bound.getTypeName());
            }
        }
    }
}
```

Output:

```text
java.lang.Number
Variable: T
Bound: java.lang.Number
```

`getGenericType()` preserves the fact that the component is declared with the type variable `T`. However, it does not automatically replace `T` with the actual type argument of an instance. For example, even when you have a `NumericBox<Integer>` object, reading components from `NumericBox.class` still gives metadata for the type variable `T extends Number`.

### 4.3. Wildcards and Generic Array Types

Consider the declaration:

```java
record NumberGroup(
        java.util.List<? extends Number> values,
        T[] items
) {}
```

The snippet above is not valid because `T` is not declared. The valid generic version is:

```java
record NumberGroup<T>(
        java.util.List<? extends Number> values,
        T[] items
) {}
```

In the metadata:

- `values` has generic type `List<? extends Number>`; the wildcard part can be represented by `WildcardType`.
- `items` has generic type `T[]`; this type can be represented by `GenericArrayType`.

These cases show that `getGenericType()` returns a general type model. When building analysis tools, you should handle each `Type` kind using the corresponding `instanceof` check instead of casting directly.

## 5. Comprehensive Example: Printing Name, Runtime Type, and Declared Type

The following program iterates over the components of a generic record and prints all three pieces of information:

```java
import java.lang.reflect.RecordComponent;
import java.util.List;

record ApiResponse<T>(
        String requestId,
        T data,
        List<T> history
) {}

public class RecordComponentMetadataDemo {
    static void printMetadata(Class<?> recordType) {
        if (recordType == null || !recordType.isRecord()) {
            throw new IllegalArgumentException("Expected a record class");
        }

        for (RecordComponent component :
                recordType.getRecordComponents()) {
            System.out.printf(
                    "name=%s, type=%s, genericType=%s%n",
                    component.getName(),
                    component.getType().getTypeName(),
                    component.getGenericType().getTypeName()
            );
        }
    }

    public static void main(String[] args) {
        printMetadata(ApiResponse.class);
    }
}
```

Output:

```text
name=requestId, type=java.lang.String, genericType=java.lang.String
name=data, type=java.lang.Object, genericType=T
name=history, type=java.util.List, genericType=java.util.List<T>
```

The program demonstrates three typical cases:

1. `requestId` has a concrete type, so the runtime type and generic type are the same.
2. `data` uses an unbounded type variable `T`, so the erased type is `Object`, while the generic type retains `T`.
3. `history` has raw type `List`, while the generic type retains the `T` parameter.

The `Class<?>` passed into the function represents the record class declaration. When you need to analyze a type parameterized at another declaration site, you must locate the corresponding `Type` object; you cannot rely on an instance to recover all erased generic information.

## 6. Which API to Choose for Each Need?

| Need | Recommended API | Reason |
| --- | --- | --- |
| Display the component name | `getName()` | Returns the name in the record header |
| Check if a component has type `String` after erasure | `getType() == String.class` | Direct comparison with `Class` |
| Check if a component has raw type `List` | `getType() == List.class` | Generic parameters are not part of `Class<?>` |
| Distinguish `List<String>` and `List<Long>` in declared metadata | `getGenericType()` | Preserves type argument information |
| Detect a component declared with `T` | `getGenericType()` combined with `TypeVariable` | Identifies the type variable |
| Read bounds of a type variable | `TypeVariable.getBounds()` | Retrieves declared type bounds |
| Read wildcards in a generic type | `getGenericType()` combined with `ParameterizedType` and `WildcardType` | Analyzes type arguments |

A simple inspection function can use both APIs:

```java
import java.lang.reflect.RecordComponent;
import java.lang.reflect.Type;
import java.util.List;

static void inspectListComponent(RecordComponent component) {
    if (component.getType() == List.class) {
        Type declaredType = component.getGenericType();
        System.out.println("List component: "
                + declaredType.getTypeName());
    }
}
```

Here, `getType()` confirms the raw type is `List`; `getGenericType()` provides the declared type for display or deeper analysis.

## 7. Mistakes and Limitations to Understand Correctly

**Casting the result of `getGenericType()` to `Class<?>`**

This is a common mistake:

```java
Class<?> type = component.getGenericType(); // Does not compile
```

The method returns `Type`, not `Class<?>`. A generic type may be represented by `ParameterizedType`, `TypeVariable`, or other `Type` subtypes. Keep the `Type` type or check the concrete subtype before processing.

**Assuming `getType()` always returns the type as written literally**

For `List<String>`, `getType()` only returns `List.class`. For an unbounded `T`, it returns `Object.class`. This is a consequence of type erasure, not a reflection bug.

**Assuming `getGenericType()` recovers the actual type of an instance**

The API returns the type information declared in the record component. It does not inspect object values and cannot recover generic arguments erased from an instance just by calling `getGenericType()` on `Class`.

**Confusing primitive types with wrappers**

A component declared as `int count` has `getType()` equal to `int.class`. If you need to check the type, compare against `int.class` rather than `Integer.class`.

**Assuming every component has generic parameters**

For a `String name` component, both `getType()` and `getGenericType()` return the `Class` object corresponding to `String.class`. Only types with generic structure require handling other `Type` forms.

**Reading metadata without checking the input type**

`getName()`, `getType()`, and `getGenericType()` are called on a valid `RecordComponent` object. When obtaining components from `Class.getRecordComponents()`, confirm the class is a record first or handle the `null` result. A record with no components returns an empty array, so the loop executes zero times.

## 8. Self-Check Exercise

Given the declaration:

```java
import java.util.List;
import java.util.Map;

record CacheEntry<K, V>(
        K key,
        V value,
        List<V> previousValues,
        Map<String, V> attributes,
        long createdAt
) {}
```

Determine:

1. What does `getName()` of the third component return?
2. Which class does `getType()` of `previousValues` return?
3. What type does `getGenericType()` of `previousValues` represent?
4. What is `getType()` of `key` if `K` has no bounds?
5. What kind of `Type` is `getGenericType()` of `value`?
6. What is `getType()` of `createdAt`?

**Answers:**

1. `"previousValues"`.
2. `List.class`.
3. `List<V>`, typically represented by `ParameterizedType`.
4. `Object.class` because `K` is unbounded, so its erasure is `Object`.
5. `TypeVariable<?>` representing the type variable `V`.
6. `long.class`.

## Key Takeaways

The three methods of `RecordComponent` complement each other: **`getName()` returns the component name; `getType()` returns the `Class<?>` after type erasure; `getGenericType()` returns a `Type` preserving the declared generic structure when available.** Use `getType()` for runtime type checks and `getGenericType()` for schema analysis or inspecting type parameters. Always handle `Type` according to its actual form, because it is not always `Class<?>`.

## References

- [Oracle Java SE API — `RecordComponent`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/RecordComponent.html)
- [Oracle Java SE API — `Type`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Type.html)
- [Oracle Java SE API — `ParameterizedType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/ParameterizedType.html)
- [Oracle Java SE API — `TypeVariable`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/TypeVariable.html)
- [Oracle Java SE API — `WildcardType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/WildcardType.html)
- [Oracle Java SE — Type Erasure](https://docs.oracle.com/javase/tutorial/java/generics/erasure.html)
