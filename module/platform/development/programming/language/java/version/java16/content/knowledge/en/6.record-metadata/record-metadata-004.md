# Getting the Accessor with RecordComponent.getAccessor and Invoking via Public API

Once you have retrieved the list of record components using `Class.getRecordComponents()`, you may need to read each component's value from a specific record object. Each component has a corresponding **accessor**—for example, component `code` has accessor `code()`. In Java Reflection, `RecordComponent.getAccessor()` returns the `Method` object representing that accessor.

When the record type is only known at runtime, you can invoke the accessor through the public Reflection API `Method.invoke()`. This is useful for schema generators, mappers, data validators, and libraries that handle multiple record types. The content below focuses on the official API available since Java 16 and the access rules that still apply in modern Java.

## 1. What is a record accessor?

With the declaration:

```java
record Product(String code, int quantity) {}
```

Java provides an accessor for each component:

| Component | Accessor | Return type |
| --- | --- | --- |
| `code` | `code()` | `String` |
| `quantity` | `quantity()` | `int` |

An accessor is a parameterless instance method whose name matches the component name and whose return type matches the component type. Normal invocation when the type is known at compile time:

```java
Product product = new Product("BK-100", 3);

String code = product.code();
int quantity = product.quantity();
```

Record accessors do not follow the JavaBeans convention `getCode()` or `getQuantity()`. The method name is the component name itself.

If the program already knows the `Product` type, calling the accessor directly is the clearest approach. Reflection is useful when the program only has an `Object` or `Class<?>` and needs to process many record types without knowing component names in advance.

## 2. What does `RecordComponent.getAccessor()` return?

API signature:

```java
public Method getAccessor()
```

This method belongs to `java.lang.reflect.RecordComponent` and returns a `java.lang.reflect.Method` object describing the corresponding accessor.

Information obtainable from `Method`:

| API | Meaning |
| --- | --- |
| `getName()` | Accessor name, matching the component name |
| `getParameterCount()` | Number of parameters; accessors take no parameters, so the result is `0` |
| `getReturnType()` | Return type as a `Class<?>` |
| `getGenericReturnType()` | Return type as a `Type`, which may preserve generic information |
| `getModifiers()` | Method modifiers; record accessors are public |
| `getDeclaringClass()` | Class declaring the accessor |

Example reading accessor information:

```java
import java.lang.reflect.Method;
import java.lang.reflect.RecordComponent;

record Customer(long id, String name) {}

public class AccessorMetadataDemo {
    public static void main(String[] args) {
        for (RecordComponent component :
                Customer.class.getRecordComponents()) {
            Method accessor = component.getAccessor();

            System.out.printf(
                    "component=%s, method=%s, returnType=%s, parameters=%d%n",
                    component.getName(),
                    accessor.getName(),
                    accessor.getReturnType().getTypeName(),
                    accessor.getParameterCount()
            );
        }
    }
}
```

Output:

```text
component=id, method=id, returnType=long, parameters=0
component=name, method=name, returnType=java.lang.String, parameters=0
```

There is no need to construct the method name manually and look it up with `getDeclaredMethod()`. `getAccessor()` already returns the exact accessor for the component, helping avoid guessing the wrong name or picking the wrong method.

## 3. Invoking the Accessor with `Method.invoke()`

Commonly used signature:

```java
public Object invoke(Object obj, Object... args)
```

For a record accessor, the method takes no parameters, so you only pass the record instance as the first argument:

```java
Object value = accessor.invoke(recordInstance);
```

Where:

- `accessor` is the `Method` obtained from `component.getAccessor()`.
- `recordInstance` is the record object to read.
- The return value has static type `Object`. If the accessor returns a primitive type, Java boxes the value into its corresponding wrapper, such as `int` into `Integer`.

### Complete Example

Save as `RecordAccessorDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.RecordComponent;
import java.math.BigDecimal;

public class RecordAccessorDemo {

    public record Product(
            String code,
            int quantity,
            BigDecimal price
    ) {}

    static void printRecordValues(Object value) {
        if (value == null || !value.getClass().isRecord()) {
            throw new IllegalArgumentException("Expected a non-null record");
        }

        Class<?> recordType = value.getClass();
        for (RecordComponent component :
                recordType.getRecordComponents()) {
            Method accessor = component.getAccessor();

            try {
                Object componentValue = accessor.invoke(value);
                System.out.printf(
                        "%s (%s) = %s%n",
                        component.getName(),
                        component.getType().getTypeName(),
                        componentValue
                );
            } catch (IllegalAccessException e) {
                throw new IllegalStateException(
                        "Cannot access accessor: " + accessor.getName(), e);
            } catch (InvocationTargetException e) {
                throw new IllegalStateException(
                        "Accessor failed: " + accessor.getName(),
                        e.getCause()
                );
            }
        }
    }

    public static void main(String[] args) {
        Product product = new Product(
                "BK-100",
                3,
                new BigDecimal("125000.00")
        );

        printRecordValues(product);
    }
}
```

Compile and run with JDK 16 or later:

```bash
javac RecordAccessorDemo.java
java RecordAccessorDemo
```

Output:

```text
code (java.lang.String) = BK-100
quantity (int) = 3
price (java.math.BigDecimal) = 125000.00
```

The `printRecordValues` method does not need to know in advance what components the record has. It retrieves the object's runtime type, iterates through the metadata, and invokes the corresponding accessors. This is a common pattern in general-purpose record-processing tools.

## 4. Handling Return Values and Generic Types

`Method.invoke()` always returns `Object`. For reference-type components, the result is the corresponding object; for primitive types, the result is boxed:

| Accessor type | Value from `invoke()` |
| --- | --- |
| `String` | A `String` object |
| `BigDecimal` | A `BigDecimal` object |
| `int` | An `Integer` |
| `long` | A `Long` |
| `boolean` | A `Boolean` |

Example:

```java
import java.lang.reflect.Method;

public class CounterAccessorDemo {
    record Counter(int value) {}

    public static void main(String[] args) throws ReflectiveOperationException {
        Counter counter = new Counter(7);
        Method accessor = Counter.class
                .getRecordComponents()[0]
                .getAccessor();
        Object result = accessor.invoke(counter);

        System.out.println(result);                    // 7
        System.out.println(result instanceof Integer); // true
    }
}
```

If you need to use the value as a specific type, you must check or cast it appropriately:

```java
if (result instanceof Integer number) {
    int value = number;
    System.out.println(value + 1);
}
```

For a generic record:

```java
record Box<T>(T value) {}
```

The accessor for the `value` component has declared type `T`, but the return type at the bytecode level is subject to type erasure. When invoked via reflection, the result is still `Object`. The actual value can be a `String`, `Integer`, or another reference type depending on the created object. If declared type metadata is needed, read `component.getGenericType()` or `accessor.getGenericReturnType()`.

You should not cast the result blindly. When handling records of unknown types, keep the result as `Object` or check it with pattern matching for `instanceof` before using it.

## 5. Access Permissions: Why Can a Public Accessor Still Fail?

Record accessors are `public` methods. That allows calling them as public API when the record class and its package are accessible from the call site.

However, method accessibility also depends on **the class declaring the method** and module/package boundaries. A public method inside a class that is not accessible from the caller can still cause an `IllegalAccessException` when invoked via reflection.

For calls via the public API to work reliably:

1. Place the record in a class accessible from the call site, typically a `public record` or a `public` nested record inside a public class.
2. If using the Java Platform Module System, the package containing the public type must be declared with `exports` by its module for the calling module.
3. Obtain the accessor via `getAccessor()` and invoke it using `Method.invoke()` as shown in the example.
4. Handle `IllegalAccessException` to detect configuration or access permission errors.

Example module declaration with a public package:

```java
module com.example.models {
    exports com.example.models.api;
}
```

When a record type is in the `com.example.models.api` package and declared public, other modules can read the package's public API after declaring the appropriate module readability relationship.

There is no need to call `setAccessible(true)` merely to use a public accessor in a properly configured public API. `setAccessible` and `trySetAccessible` are for deeper access scenarios; they are subject to module restrictions and are not the default fix for an improperly designed or misconfigured public API package.

## 6. Exceptions to Understand When Calling `Method.invoke()`

| Exception | Common cause | How to handle |
| --- | --- | --- |
| `IllegalAccessException` | Caller lacks permission to access the method or declaring class | Check modifiers, class accessibility, and module configuration |
| `IllegalArgumentException` | Target object is incompatible with the declaring class, or wrong number/type of arguments passed | Use the proper record instance; accessors take no arguments |
| `NullPointerException` | Target object is `null` while the accessor is an instance method | Check the instance before calling |
| `InvocationTargetException` | The accessor itself threw an exception during execution | Read `getCause()` to see the root cause |

`InvocationTargetException` differs from `IllegalAccessException`: the former means the call entered the accessor and its execution threw an error; the latter means reflection could not perform the call due to access permissions.

If an accessor is explicitly declared in the record, the reflective call executes that method's implementation. Therefore, you should not assume every custom accessor is merely a simple field read or cannot throw runtime errors.

The core handling snippet below sits inside a function iterating over components; the `accessor` and `recordInstance` variables have already been determined:

```java
try {
    Object result = accessor.invoke(recordInstance);
} catch (IllegalAccessException e) {
    throw new IllegalStateException("Cannot access accessor", e);
} catch (InvocationTargetException e) {
    Throwable cause = e.getCause();
    System.err.println("Accessor threw: " + cause);
}
```

In real-world applications, you should log the record name, component name, and root cause to aid diagnostics.

## 7. When to Call the Accessor Directly vs. Using Reflection?

| Situation | Appropriate approach |
| --- | --- |
| Record type known at compile time | Call the accessor directly, e.g., `product.code()` |
| Record type only known at runtime | `getAccessor()` combined with `Method.invoke()` |
| Want to generate schemas from multiple record types | Iterate `getRecordComponents()` and read metadata |
| Want to invoke an accessor whose name and type are known | Call directly if possible; if using reflection, get the exact `Method` from the component |
| Want to read internal fields or non-component state | Re-evaluate requirements; accessors only expose the component API |

For example, if the type is already known:

```java
Product product = new Product("BK-100", 3, new BigDecimal("125000"));
String code = product.code();
```

is simpler and more type-safe than reflection. If building a shared library for `Product`, `Customer`, `Order`, and many other records, reflection lets you process them through a single unified flow.

## 8. Self-Check Exercise

Given the record:

```java
record Account(String username, boolean active, long createdAt) {}
```

Answer the following:

1. What does `Account.class.getRecordComponents()[0].getAccessor().getName()` return?
2. How many parameters does the `active` accessor have?
3. When invoking the `active` accessor via `Method.invoke(account)`, what is the runtime type of the result?
4. What return type does `Method.invoke()` have in its API declaration?
5. Which exception wraps an exception thrown by the accessor itself?
6. Why can a public accessor inside an inaccessible class still cause a reflection error?

**Answers:**

1. `"username"`.
2. `0`.
3. `Boolean` because the primitive `boolean` value is boxed into its wrapper when returned as `Object`.
4. `Object`.
5. `InvocationTargetException`; the root cause is in `getCause()`.
6. Because access checks also consider the declaring class and package/module accessibility, not just the method's modifier.

## Key Takeaways

**`RecordComponent.getAccessor()` returns the `Method` representing the component's public accessor.** When the type is only known at runtime, call `accessor.invoke(recordInstance)` to read the value; the result has type `Object` and primitive values are boxed. Always validate the instance, handle `IllegalAccessException`, and read `InvocationTargetException.getCause()` when the accessor throws an error. When the type is known at compile time, calling the accessor directly remains the simplest choice.

## References

- [Oracle Java SE API — `RecordComponent.getAccessor()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/RecordComponent.html#getAccessor())
- [Oracle Java SE API — `Method.invoke(Object, Object...)`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html#invoke(java.lang.Object,java.lang.Object...))
- [Oracle Java SE API — `InvocationTargetException`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/InvocationTargetException.html)
- [Oracle Java SE — Record Classes](https://docs.oracle.com/en/java/javase/25/language/records.html)
- [Oracle Java Platform Module System — `exports`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.7.2)
