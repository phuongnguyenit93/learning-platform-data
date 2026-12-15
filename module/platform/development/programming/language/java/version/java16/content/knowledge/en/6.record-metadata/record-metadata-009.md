# Writing a Component- and Constructor-Based Mapper Instead of Mutating Final Fields

Records are designed to represent immutable data according to a declared structure. Each component has a `private final` field, an accessor, and a corresponding parameter in the canonical constructor. When mapping data from a `Map`, configuration, query results, or another source into a record, the proper approach is to **read component metadata and then create a new instance via the canonical constructor**.

Java Reflection provides all the standard APIs to perform this task:

- `Class.getRecordComponents()` retrieves the name, type, and accessor of each component in declaration order.
- `RecordComponent.getAccessor()` and `Method.invoke()` read values from an existing record.
- `RecordComponent.getType()` provides the runtime type needed to locate the constructor.
- `Class.getDeclaredConstructor(...)` locates the canonical constructor matching the exact component order.
- `Constructor.newInstance(...)` creates a new record from the mapped values.

This lesson belongs to the **Record Metadata** chapter of the **JAVA_VERSION_JAVA16** module. Records and the APIs above were standardized in Java 16 and remain the stable approach in modern Java. Examples focus on a general-purpose mapper, data validation rules, and how to create a record copy when a value needs to change.

## 1. Why Shouldn't a Mapper Mutate Record Fields?

Consider the record:

```java
record Product(String sku, int quantity) {}
```

Record component fields are `private final`. Values are set when the constructor runs; records provide no setters to mutate components after object creation.

Therefore, an approach like the following is not a valid record-updating strategy:

```java
Field field = Product.class.getDeclaredField("quantity");
field.setAccessible(true);
field.set(product, 10);
```

Java does not permit using Reflection to enable write access to final fields of a record. `Field.set(...)` will fail to write to that field and may throw `IllegalAccessException`, even when `setAccessible(true)` has been called. `setAccessible` does not turn a record into a field-mutable object.

A mapper should create a **new instance** with the target values:

```java
Product updated = new Product(product.sku(), 10);
```

This aligns with the record data model. If the record has a compact or normal canonical constructor containing validation checks, that logic still runs when creating the new instance.

## 2. Which Metadata Enables a General-Purpose Mapper?

With:

```java
record Product(String sku, int quantity, java.math.BigDecimal price) {}
```

`Product.class.getRecordComponents()` returns the components in exact record header order:

| Position | Name | `getType()` |
| ---: | --- | --- |
| 0 | `sku` | `String.class` |
| 1 | `quantity` | `int.class` |
| 2 | `price` | `BigDecimal.class` |

Each `RecordComponent` provides the information a mapper needs:

| API | Role in the mapper |
| --- | --- |
| `getName()` | Looks up the source value by component name |
| `getType()` | Checks value type and builds the constructor signature |
| `getGenericType()` | Reads declared type if generic handling is needed |
| `getAccessor()` | Obtains the method to read values from an existing instance |

The key point is that the mapper uses **component names to look up data**, yet uses **component order to build the constructor parameter array**. Entry order in a `Map` does not affect the result.

## 3. Mapping Flow from a Map to a Record

Suppose the data source is:

```java
Map<String, Object> values = new HashMap<>();
values.put("price", new BigDecimal("125000.00"));
values.put("sku", "BK-100");
values.put("quantity", 3);
```

The mapper performs these steps:

1. Confirm the target type is a record using `Class.isRecord()`.
2. Retrieve the component list using `getRecordComponents()`.
3. Iterate through components in declaration order, retrieving values from the map via `component.getName()`.
4. Verify each value is compatible with the component type.
5. Build `Class<?>[]` from `component.getType()` in the exact order.
6. Locate the canonical constructor using `getDeclaredConstructor(parameterTypes)`.
7. Invoke `newInstance(arguments)` to create the new record.

For instance, even though map entries were added in the order `price`, `sku`, `quantity`, the argument array must still be built in the order `sku`, `quantity`, `price`.

## 4. Complete Example: Bidirectional Map and Record Mapper

The following code creates a small mapper with no external library dependencies. The mapper:

- Converts a `Map<String, ?>` into a record.
- Converts a record into a map in component order.
- Checks for missing keys, extra keys, null values for primitive types, and incompatible data types.
- Uses the canonical constructor to create instances.

Save as `RecordMapperDemo.java`:

```java
import java.lang.reflect.Constructor;
import java.lang.reflect.Method;
import java.lang.reflect.RecordComponent;
import java.math.BigDecimal;
import java.util.Collections;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class RecordMapperDemo {

    public record Product(
            String sku,
            int quantity,
            BigDecimal price
    ) {}

    public static <T> T fromMap(
            Class<T> recordType,
            Map<String, ?> values
    ) throws ReflectiveOperationException {
        Objects.requireNonNull(recordType, "recordType");
        Objects.requireNonNull(values, "values");

        if (!recordType.isRecord()) {
            throw new IllegalArgumentException(
                    "Target type must be a record: " + recordType.getName());
        }

        RecordComponent[] components = recordType.getRecordComponents();
        Class<?>[] parameterTypes = new Class<?>[components.length];
        Object[] arguments = new Object[components.length];
        Set<String> componentNames = new HashSet<>();

        for (int i = 0; i < components.length; i++) {
            RecordComponent component = components[i];
            String name = component.getName();
            Class<?> componentType = component.getType();
            componentNames.add(name);

            if (!values.containsKey(name)) {
                throw new IllegalArgumentException(
                        "Missing component: " + name);
            }

            Object value = values.get(name);
            if (value == null && componentType.isPrimitive()) {
                throw new IllegalArgumentException(
                        "Primitive component cannot be null: " + name);
            }

            Class<?> expectedType = boxedType(componentType);
            if (value != null && !expectedType.isInstance(value)) {
                throw new IllegalArgumentException(
                        "Component " + name + " expects "
                                + expectedType.getTypeName() + " but got "
                                + value.getClass().getTypeName());
            }

            parameterTypes[i] = componentType;
            arguments[i] = value;
        }

        Set<String> unknownNames = new HashSet<>(values.keySet());
        unknownNames.removeAll(componentNames);
        if (!unknownNames.isEmpty()) {
            throw new IllegalArgumentException(
                    "Unknown components: " + unknownNames);
        }

        Constructor<T> canonicalConstructor =
                recordType.getDeclaredConstructor(parameterTypes);

        return canonicalConstructor.newInstance(arguments);
    }

    public static Map<String, Object> toMap(Object record)
            throws ReflectiveOperationException {
        if (record == null || !record.getClass().isRecord()) {
            throw new IllegalArgumentException(
                    "Source value must be a non-null record");
        }

        Map<String, Object> result = new LinkedHashMap<>();
        for (RecordComponent component :
                record.getClass().getRecordComponents()) {
            Method accessor = component.getAccessor();
            Object value = accessor.invoke(record);
            result.put(component.getName(), value);
        }

        return Collections.unmodifiableMap(result);
    }

    private static Class<?> boxedType(Class<?> type) {
        if (!type.isPrimitive()) {
            return type;
        }
        if (type == boolean.class) return Boolean.class;
        if (type == byte.class) return Byte.class;
        if (type == short.class) return Short.class;
        if (type == char.class) return Character.class;
        if (type == int.class) return Integer.class;
        if (type == long.class) return Long.class;
        if (type == float.class) return Float.class;
        if (type == double.class) return Double.class;
        throw new IllegalArgumentException("Unsupported primitive: " + type);
    }

    public static void main(String[] args)
            throws ReflectiveOperationException {
        Map<String, Object> input = new LinkedHashMap<>();
        input.put("price", new BigDecimal("125000.00"));
        input.put("quantity", 3);
        input.put("sku", "BK-100");

        Product product = fromMap(Product.class, input);
        System.out.println(product);
        System.out.println(toMap(product));
    }
}
```

Compile and run with JDK 16 or later:

```bash
javac RecordMapperDemo.java
java RecordMapperDemo
```

Output:

```text
Product[sku=BK-100, quantity=3, price=125000.00]
{sku=BK-100, quantity=3, price=125000.00}
```

`fromMap` retrieves data by name yet builds `parameterTypes` and `arguments` using index `i` in the component array. Thus, the constructor signature and values always match the record header. `toMap` uses each component's accessor and `LinkedHashMap`, so output order also reflects declaration order.

`Collections.unmodifiableMap` creates a read-only view while still allowing the map to contain null values. This is helpful because `Map.copyOf(...)` does not accept null keys or values.

## 5. Why Must Component Types Be Used to Find the Constructor?

The canonical constructor accepts all components in declaration order. You can construct the signature yourself with reflection:

```java
RecordComponent[] components = recordType.getRecordComponents();
Class<?>[] parameterTypes = new Class<?>[components.length];

for (int i = 0; i < components.length; i++) {
    parameterTypes[i] = components[i].getType();
}

Constructor<?> constructor =
        recordType.getDeclaredConstructor(parameterTypes);
```

Do not pick the first constructor from `getDeclaredConstructors()`, because a record can have overloaded constructors. `getDeclaredConstructor(parameterTypes)` finds the exact canonical signature based on component types and order.

This also works with:

- Compact canonical constructors: the compiler generates the parameter list from the record header.
- Normal canonical constructors: the signature still matches the components.
- Generic records: the runtime signature uses types after type erasure.
- Records with no components: an empty type array corresponds to the parameterless constructor.

Example with generics:

```java
record Box<T>(T value) {}
```

`getType()` of the `value` component is `Object.class` when `T` has no bounds, so the runtime signature is:

```java
Box.class.getDeclaredConstructor(Object.class);
```

`getGenericType()` is useful for understanding the declared type `T`, but `getDeclaredConstructor(...)` accepts `Class<?>...`; therefore, the mapper needs `getType()` to locate the runtime constructor.

## 6. Type Checking and Limitations of a Simple Mapper

The mapper in the example above chooses strict type-checking rules:

- For reference components, the value must be an instance of the component type.
- For primitive components, the value must be the corresponding wrapper, such as `Integer` for `int`, `Long` for `long`.
- Null values are accepted for reference types; the canonical constructor may continue checking for null according to business rules.
- Null values cannot be assigned to primitive components.
- Keys absent from the record are rejected, helping detect typos or inconsistent schemas.

This rule is intentional: the mapper does not automatically convert `Integer` to `Long`, strings to dates, or `BigDecimal` to `double`. If the data source requires conversions, add an explicit converter layer per type or per component before calling the constructor.

`getType()` only reveals the raw type after type erasure. For a `List<String>` component, a simple mapper can confirm the value is a `List`, but cannot verify every element is a `String`. To check generics, read `getGenericType()` or `getAnnotatedType()` and write an appropriate validator/converter. Do not assume Reflection can infer full element types from an arbitrary `List` at runtime.

This mapper also handles only a single data level. If a component is a nested record, the source map must be converted into the child record instance via recursive mapping or a custom converter. For collections, maps, or domain types such as `LocalDate`, `UUID`, or enums, separate conversion rules are needed according to the data contract.

## 7. Handling Missing Keys, Nulls, and Constructor Validation

There are three situations to distinguish:

| Source data | Mapper behavior |
| --- | --- |
| Missing component key | Reports missing component error |
| Key present with null value for reference type | Passes null to the constructor; the constructor decides whether it is valid |
| Key present with null value for primitive type | Reports an error before calling the constructor |

Do not use `values.get(name) == null` to check whether a key exists, because `null` may be an intentionally supplied value. Use `containsKey(name)` as shown in the example.

If the record has a compact canonical constructor:

```java
record Customer(String name, int age) {
    Customer {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name is required");
        }
        if (age < 0) {
            throw new IllegalArgumentException("age must not be negative");
        }
    }
}
```

`Constructor.newInstance(...)` executes this constructor. When validation throws an exception, Reflection wraps the original error in `InvocationTargetException`; you can read the cause via `getCause()`. Therefore, a mapper must not bypass validation rules merely because data has passed type checks.

## 8. Creating a Record Copy When Updating a Component

Records have no setters to mutate components. When an update is needed, read the current values, replace the values to change in intermediate data, and then create a new instance.

You can add the following method to `RecordMapperDemo`:

```java
public static <T> T withChanges(
        Class<T> recordType,
        T current,
        Map<String, ?> changes
) throws ReflectiveOperationException {
    Objects.requireNonNull(recordType, "recordType");
    Objects.requireNonNull(changes, "changes");
    if (current == null || !recordType.isInstance(current)) {
        throw new IllegalArgumentException(
                "Current value must be an instance of recordType");
    }

    Map<String, Object> merged = new LinkedHashMap<>(toMap(current));
    merged.putAll(changes);
    return fromMap(recordType, merged);
}
```

Usage:

```java
Product original = new Product(
        "BK-100", 3, new BigDecimal("125000.00"));

Map<String, Object> changes = Map.of("quantity", 5);
Product updated = withChanges(Product.class, original, changes);

System.out.println(original.quantity()); // 3
System.out.println(updated.quantity());  // 5
```

`original` keeps its old value; `updated` is a new record. `withChanges` reuses the mapper to ensure data is validated and the canonical constructor is invoked.

This is the appropriate update pattern for records. However, records are only immutable at the component references: if a component points to a `List` or other mutable object, the contents of the referenced object can still change. For deep immutability, design components and data-copying rules accordingly.

## 9. Access Permissions and Reflection Errors

`getDeclaredConstructor(...)` can find a constructor declared in a record, but finding it does not mean having permission to invoke it from everywhere.

Practical conditions:

- The record type and constructor must be accessible from the mapper's location.
- For a public record in an appropriately exported package, the public canonical constructor is a convenient API for the mapper.
- If the record or constructor is not public, invocation may throw `IllegalAccessException`.
- In applications using modules, readability and `exports`/`opens` must be configured according to actual access patterns.

Do not default to calling `setAccessible(true)` to bypass every access error. Expose the record API according to your application's package/module boundaries.

Mapper errors to distinguish:

| Error | Source | How to handle |
| --- | --- | --- |
| `IllegalArgumentException` | Missing key, extra key, invalid value type, or target type is not a record | Check schema and source data |
| `NoSuchMethodException` | Cannot find constructor matching component types | Check `parameterTypes` construction and record type |
| `IllegalAccessException` | Mapper is not permitted to invoke constructor or accessor | Check class, package, and module accessibility |
| `InvocationTargetException` | Constructor or accessor threw an exception | Read `getCause()` to see the root error |
| `NullPointerException` | Required input such as `recordType`, `values`, or source record is null | Check at API boundaries |

## 10. When to Use a Custom Mapper vs. a Library?

| Situation | Choice |
| --- | --- |
| Need to map a few simple records from a `Map` | Small mapper based on components and canonical constructor |
| Need to convert numbers, dates, enums, or domain types | Add explicit converters or use a mapping library |
| Need JSON support, complex schemas, nested generics, and annotations | Use a serialization/mapping library with explicit record support |
| Record type known at compile time | Calling the constructor directly is usually more readable and type-safe |
| Need to handle many record types only known at runtime | Reflection based on `RecordComponent` and canonical constructor |

A modern mapping library can support records via the canonical constructor. When choosing a library, check its version and record-support contract; there is no need to write final-field mutation mechanisms to force records to work with a mapper.

## 11. Self-Check Exercise

Given the record:

```java
record Order(String orderId, long totalCents, boolean paid) {}
```

And source map:

```java
Map<String, Object> values = new HashMap<>();
values.put("paid", true);
values.put("orderId", "OD-200");
values.put("totalCents", 450_000L);
```

Answer the following:

1. What is the order of `parameterTypes` to pass to `getDeclaredConstructor(...)`?
2. Why does the entry order in `HashMap` not affect the constructor parameter order?
3. What wrapper type should the value for the `totalCents` component have in the strict mapper from this lesson?
4. What happens if the `paid` key is missing?
5. Why should `Field.set(...)` not be used to update `totalCents`?
6. If a component has type `List<String>`, does checking `getType().isInstance(value)` confirm every element is a `String`?

**Answers:**

1. `String.class`, `long.class`, `boolean.class`, in record header order.
2. The mapper iterates `RecordComponent[]` in declaration order and looks up each value by component name.
3. `Long`, because `long` is a primitive type and the mapper requires the corresponding wrapper.
4. The mapper reports a missing component error before calling the constructor.
5. Record fields are final and Java does not allow Reflection to enable write access to final fields of a record.
6. No. That check only confirms the value is a `List`; checking elements requires separate generic validator logic.

## Key Takeaways

**A mapper for records should read and write data through components and constructors.** When reading, iterate `RecordComponent[]` and invoke accessors. When creating, obtain each component's name and type, build the parameter array in exact record header order, locate the canonical constructor, and call `newInstance(...)`. This respects the final design of records, preserves constructor validation, and creates new instances with consistent structure. If complex type conversions or deep generic checks are needed, add explicit converters/validators instead of mutating fields via Reflection.

## References

- [Oracle Java SE API — `Class.getRecordComponents()` and `Class.getDeclaredConstructor()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html)
- [Oracle Java SE API — `RecordComponent`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/RecordComponent.html)
- [Oracle Java SE API — `Constructor.newInstance()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Constructor.html#newInstance(java.lang.Object...))
- [Oracle Java SE API — `Field.set()` and access restrictions for record fields](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Field.html#set(java.lang.Object,java.lang.Object))
- [Oracle Java SE — Record Classes](https://docs.oracle.com/en/java/javase/25/language/records.html)
- [Java Language Specification — Record Classes](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10)
