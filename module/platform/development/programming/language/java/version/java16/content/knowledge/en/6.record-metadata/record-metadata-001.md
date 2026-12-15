# Identifying Records with `Class.isRecord()`

Starting in Java 16, a **record** is a standard class declaration form in the Java language, well suited for representing clearly structured data aggregates. When building reflection-based tools, type checkers, data-mapping libraries, or API documentation generators, you often need to answer the question: *Is a Java type actually declared as a record?*

The standard API to answer that question is **`Class.isRecord()`**. This method has been available since Java 16 and remains the direct, stable way to identify records in modern Java.

## 1. What does `Class.isRecord()` check?

Method signature in `java.lang.Class`:

```java
public boolean isRecord()
```

Return value:

- `true` if the `Class<?>` object represents **a record class**.
- `false` if it represents an ordinary class, interface, enum, primitive type, array type, or the base class `java.lang.Record` itself.

For example, the following two types both hold customer data, yet only the first type is a record:

```java
record Customer(long id, String name) {}

final class CustomerClass {
    private final long id;
    private final String name;

    CustomerClass(long id, String name) {
        this.id = id;
        this.name = name;
    }
}
```

`Customer.class.isRecord()` returns `true`, whereas `CustomerClass.class.isRecord()` returns `false`. Having `private final` fields, a constructor, or record-like getters does not turn a class into a record. The result is determined by the class kind at runtime, not by name, naming conventions, or API shape.

> **Distinction:** `java.lang.Record` is the direct base class of records, but `Record` itself is **not** a record. Therefore, `Record.class.isRecord()` returns `false`.

## 2. Complete Example: Identifying Various `Class` Kinds

Save the following code to `RecordInspectionDemo.java`:

```java
import java.lang.reflect.RecordComponent;

public class RecordInspectionDemo {
    record Customer(long id, String name) {}
    record EmptyRecord() {}

    static final class CustomerClass {
        private final long id;
        private final String name;

        CustomerClass(long id, String name) {
            this.id = id;
            this.name = name;
        }
    }

    public static void main(String[] args) {
        inspect(Customer.class);
        inspect(CustomerClass.class);
        inspect(EmptyRecord.class);
        inspect(java.lang.Record.class);
        inspect(String[].class);
        inspect(int.class);
    }

    private static void inspect(Class<?> type) {
        System.out.printf("%s -> isRecord=%s%n",
                type.getSimpleName(), type.isRecord());

        if (!type.isRecord()) {
            return;
        }

        for (RecordComponent component : type.getRecordComponents()) {
            System.out.printf("  %s: %s [accessor: %s()]%n",
                    component.getName(),
                    component.getType().getTypeName(),
                    component.getAccessor().getName());
        }
    }
}
```

Run with JDK 16 or later:

```bash
javac RecordInspectionDemo.java
java RecordInspectionDemo
```

Output:

```text
Customer -> isRecord=true
  id: long [accessor: id()]
  name: java.lang.String [accessor: name()]
CustomerClass -> isRecord=false
EmptyRecord -> isRecord=true
Record -> isRecord=false
String[] -> isRecord=false
int -> isRecord=false
```

Key observations:

1. `Customer` is a record so it returns `true`, and it also has two *record components*: `id` and `name`.
2. `CustomerClass` is an ordinary class, even though it has immutable fields, so it returns `false`.
3. `EmptyRecord` is still a record even though it declares no components.
4. `java.lang.Record` does not report itself as a record; `String[]` is an **array type**, and `int` is a primitive type.

In the example, the `inspect` method calls `getRecordComponents()` only after `isRecord()` returns `true`. This is a safe, clear-intent, and maintainable usage pattern.

## 3. Identifying a Record from a Runtime Object

When you already have a `Class<?>`, call `type.isRecord()` directly. If you only have an object, you can obtain its runtime type using `getClass()`. For example:

```java
public class RecordInstanceDemo {
    record OrderId(long value) {}

    static boolean isRecordInstance(Object value) {
        return value != null && value.getClass().isRecord();
    }

    public static void main(String[] args) {
        System.out.println(isRecordInstance(new OrderId(1001))); // true
        System.out.println(isRecordInstance("ORD-1001"));        // false
        System.out.println(isRecordInstance(null));              // false
    }
}
```

The essential point is the `value != null` check: calling `getClass()` on `null` throws a `NullPointerException`.

Different checks serve different situations:

| Available input | How to check | Example |
| --- | --- | --- |
| A `Class<?>` type | `type.isRecord()` | `OrderId.class.isRecord()` |
| An object of unknown type | `value != null && value.getClass().isRecord()` | `isRecordInstance(new OrderId(1))` |
| The element type of an array | `arrayType.getComponentType().isRecord()`, after confirming it is an array | `OrderId[].class.getComponentType().isRecord()` |

**Note on arrays:** `OrderId[].class.isRecord()` is `false` because the *array type* itself is not a record class. If you need to know whether the **array element** is a record, check `getComponentType()`:

```java
System.out.println(OrderId[].class.isRecord());                  // false
System.out.println(OrderId[].class.getComponentType().isRecord()); // true
```

You should not call `getComponentType().isRecord()` on a type that has not been verified to be an array, because `getComponentType()` returns `null` when the type is not an array.

## 4. Using `isRecord()` Before Reading Metadata

`isRecord()` only answers **yes or no**. When you need to know which components a record consists of, use `Class.getRecordComponents()`, which returns a `java.lang.reflect.RecordComponent[]` array.

| API | Meaning | Result for non-record types |
| --- | --- | --- |
| `Class.isRecord()` | Identifies a record class | `false` |
| `Class.getRecordComponents()` | Retrieves metadata of the components in the record header | `null` |
| `RecordComponent.getName()` | Component name | Only called on an obtained `RecordComponent` |
| `RecordComponent.getType()` | Component type as a `Class<?>` | Only called on an obtained `RecordComponent` |
| `RecordComponent.getGenericType()` | Declared type information, including generic type if present | Only called on an obtained `RecordComponent` |
| `RecordComponent.getAccessor()` | Corresponding accessor method, such as `name()` | Only called on an obtained `RecordComponent` |

**Important rules:**

- If `type.isRecord() == false`, then `type.getRecordComponents() == null`.
- If `type.isRecord() == true`, then `type.getRecordComponents()` is **non-null**; it may be an empty array when the record has no components.
- The components are returned in **the exact order declared in the record header**.

Example of a metadata-reading function to build an input structure description:

```java
import java.lang.reflect.RecordComponent;

public class RecordSchemaDemo {
    record Product(String sku, int quantity, double unitPrice) {}

    static void printSchema(Class<?> type) {
        if (type == null || !type.isRecord()) {
            throw new IllegalArgumentException("Expected a record class");
        }

        System.out.println("Record: " + type.getSimpleName());
        for (RecordComponent component : type.getRecordComponents()) {
            System.out.printf("- %s: %s%n",
                    component.getName(),
                    component.getType().getTypeName());
        }
    }

    public static void main(String[] args) {
        printSchema(Product.class);
    }
}
```

Output:

```text
Record: Product
- sku: java.lang.String
- quantity: int
- unitPrice: double
```

For schema-generation applications, checking `isRecord()` is the first step. Afterward, you can use `RecordComponent` to retrieve names, types, generic information, annotations, and accessors as needed. These are standard reflection APIs; `isRecord()` by itself **does not** generate a schema, convert objects to JSON, or automatically map data.

## 5. Distinguishing Easily Confused Cases

| Declaration or expression | `isRecord()` | Explanation |
| --- | :---: | --- |
| `record Point(int x, int y) {}` — `Point.class` | `true` | Declared as a record |
| `record Marker() {}` — `Marker.class` | `true` | A record without components is still a record |
| `final class PointClass { ... }` — `PointClass.class` | `false` | `final` does not mean record |
| `java.lang.Record.class` | `false` | This is the base class, not a record declaration |
| `Point[].class` | `false` | This is an array type |
| `int.class` | `false` | This is a primitive type |
| `String.class` | `false` | This is an ordinary class |

Common pitfalls to avoid:

- **Guessing a record by its superclass.** A record has `java.lang.Record` as its direct superclass, but `Class.isRecord()` expresses the intent more clearly and is the API specifically designed for identifying records.
- **Counting fields to identify a record.** `getDeclaredFields()` reports the fields declared in the class, including `static` fields; it does not replace the list of components in the record header. Use `getRecordComponents()` when you need record metadata.
- **Assuming a record always has components.** `record Empty() {}` is valid; the array returned by `getRecordComponents()` in this case has length 0.
- **Equating records with deep immutability.** Record component fields are `final`, but if a component references a mutable object (such as a modifiable `List`), the internal state of that object can still change. Identifying a type with `isRecord()` provides no guarantee of deep immutability.
- **Calling reflection without null checks.** `type.isRecord()` itself requires `type` to be non-null; and `getRecordComponents()` can return `null` for non-record types.

## 6. When Should It Be Used?

In ordinary application code, if you already know a type is a record at compile time, you can access its components through accessors such as `product.sku()` and `product.quantity()`. You do not need reflection just to use a record whose type is already known.

`Class.isRecord()` is particularly useful when **the type is only known at runtime**:

1. Schema generators that need to distinguish records from ordinary Java classes before listing data fields.
2. Mapping or serialization libraries that need to choose the appropriate processing branch for components in the record header; specific support still depends on the library.
3. Data model structure validators that need to apply specific rules for records, such as reporting an error if an API requires the input to be a record.
4. Metadata analyzers or documentation tools that need to display components in declaration order.

If you need to write a reusable check function in an application, you can include a null check right at the entry point:

```java
static boolean isRecordType(Class<?> type) {
    return type != null && type.isRecord();
}
```

The function above is suitable when the source providing `Class<?>` may return `null`. For a `Class<?>` guaranteed to be non-null, calling `isRecord()` directly is sufficient.

## 7. Self-Check Questions

**Question 1.** What does the following code print?

```java
class EmptyRecordCheck {
    record Empty() {}

    public static void main(String[] args) {
        System.out.println(Empty.class.isRecord());
        System.out.println(Empty.class.getRecordComponents().length);
    }
}
```

Answer: `true` and `0`. A record is not required to have components.

**Question 2.** Why does `java.lang.Record.class.isRecord()` return `false`?

Answer: `java.lang.Record` is the base class for records. It is not a class declared as a record.

**Question 3.** Can `type.isRecord()` be replaced with `type.getRecordComponents().length > 0` to identify a record?

Answer: No. For non-record types, `getRecordComponents()` returns `null`, leading to a `NullPointerException` when accessing `length`. For an empty record, the length is 0 even though it is still a record.

**Question 4.** Why does `SomeRecord[].class.isRecord()` return `false` when the array elements are records?

Answer: `isRecord()` inspects the `Class` object of the **array**, not the `Class` of the element type. You need to call `getComponentType()` if your goal is to check the element type.

## Key Takeaways

**`Class.isRecord()` is the standard API to determine whether a `Class<?>` represents a record class.** It has been available since Java 16, works even for records with no components, and pairs naturally with `getRecordComponents()` when metadata needs to be read. When the input might be null or an array type, determine the exact type to inspect before calling the method.

## References

- [Oracle Java SE API — `Class.isRecord()` and `Class.getRecordComponents()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html)
- [Oracle Java SE API — `RecordComponent`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/RecordComponent.html)
- [Oracle Java SE — Record Classes](https://docs.oracle.com/en/java/javase/25/language/records.html)
