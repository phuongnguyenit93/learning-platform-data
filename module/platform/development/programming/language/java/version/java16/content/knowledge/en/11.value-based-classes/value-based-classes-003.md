# Using equals Instead of == When Comparing Object Values

In Java, **==** and **equals()** can produce the same result in some cases, but they test two different things. For primitive types, **==** compares values. For two reference variables, **==** checks whether they point to the same object. Meanwhile, **equals()** is used to check whether two objects are equal according to the class's definition.

When working with objects that represent data such as **String**, **Integer**, **Optional**, **LocalDate**, or application value object classes, use **equals()** to compare values. This lesson presents how to choose the right comparison, how to handle **null**, the **equals()** and **hashCode()** contract, and special cases still commonly encountered in modern Java.

## 1. Two Comparisons Answer Two Different Questions

### == with Primitive Types

For primitive types such as **int**, **long**, **double**, **char**, and **boolean**, the **==** operator compares values:

~~~java
int first = 10;
int second = 10;

System.out.println(first == second); // true
~~~

This is the right comparison because the two variables hold primitive values, not two object references.

### == with Object References

When both operands are references, **==** checks whether they refer to the same object:

~~~java
String first = new String("Java");
String second = new String("Java");

System.out.println(first == second);      // false
System.out.println(first.equals(second)); // true
~~~

The two **String** objects contain the same character sequence, but were created as two distinct objects. Therefore, the identity comparison with **==** returns **false**, whereas **equals()** returns **true**.

If two variables refer to the same object, both **==** and **equals()** normally return **true**:

~~~java
String first = new String("Java");
String second = first;

System.out.println(first == second);      // true
System.out.println(first.equals(second)); // true
~~~

In this case, the results are the same because the two variables point to the same object. That does not turn **==** into a value comparison.

### equals() Expresses Equality According to the Class's Contract

**equals()** is a method declared in **Object**. By default, the implementation of **Object.equals()** only considers two references equal when they point to the same object. A class may override this method to define what it means for two instances to have the same value.

For example, **String** overrides **equals()** to compare string contents. Wrapper classes, **Optional**, and many classes in **java.time** also define equality based on the values they represent.

Therefore, not every **equals()** call automatically means content comparison. Read the contract of the class being used. If the class does not override **equals()**, the behavior inherited from **Object** remains identity comparison.

## 2. Comparing Value Objects with equals()

### String

For strings, use **equals()** when you need to check content:

~~~java
String expected = "Java 16";
String actual = new String("Java 16");

if (expected.equals(actual)) {
    System.out.println("Contents match");
}
~~~

Do not use **==** to check whether two strings have the same content. String literals may be interned and share an object in the string pool, so some **==** comparisons may coincidentally return **true**. That is a property of string identity management, not a way to compare content.

If you need case-insensitive comparison, use **equalsIgnoreCase()**:

~~~java
String input = "java";
boolean matches = "JAVA".equalsIgnoreCase(input); // true
~~~

### Wrappers and Value-Representing Classes

Wrapper classes such as **Integer**, **Long**, **Boolean**, **Double** along with many date/time types in **java.time** have a value comparison contract. For example:

~~~java
Integer first = Integer.valueOf(1000);
Integer second = Integer.valueOf(1000);

System.out.println(first.equals(second)); // true
~~~

Do not rely on whether the JVM caches or reuses wrappers. The value-based contract does not guarantee that two factory calls must create separate objects or must share the same object. Equal instances should be treated as interchangeable in the operations defined by the class.

For **LocalDate**, also compare by the date the object represents:

~~~java
import java.time.LocalDate;

LocalDate dateFromFactory = LocalDate.of(2026, 11, 27);
LocalDate dateFromText = LocalDate.parse("2026-11-27");

System.out.println(dateFromFactory.equals(dateFromText)); // true
~~~

### Application-Defined Classes

Suppose an application has a **UserId** class to represent a user identifier. Two instances with the same code should be considered equal, even if created at two different times:

~~~java
import java.util.Objects;

public final class UserId {
    private final String value;

    public UserId(String value) {
        this.value = Objects.requireNonNull(value, "value");
    }

    public String value() {
        return value;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof UserId)) {
            return false;
        }

        UserId that = (UserId) other;
        return value.equals(that.value);
    }

    @Override
    public int hashCode() {
        return value.hashCode();
    }
}
~~~

You can verify:

~~~java
UserId first = new UserId("U-100");
UserId second = new UserId("U-100");

System.out.println(first == second);      // false
System.out.println(first.equals(second)); // true
~~~

The class overrides both **equals()** and **hashCode()**. This is important when **UserId** is used as a key in **HashMap** or an element in **HashSet**.

Since Java 16, if a class is simply a group of data and fits record semantics, it can be expressed more concisely:

~~~java
public record UserKey(String value) {}
~~~

A record automatically generates **equals()** and **hashCode()** based on its components. For a component that is an object reference, component equality is evaluated according to the corresponding **equals()** contract. If a component is an array, remember that arrays do not override **equals()** to compare contents; two arrays that are different objects still are not equal this way. Choose component types and equality definitions that match the meaning of the data.

## 3. Handling null When Calling equals()

A common error is calling **equals()** on a reference that may currently be **null**:

~~~java
String actual = null;

boolean matches = actual.equals("Java"); // NullPointerException
~~~

There are two common ways to handle this.

### Calling equals on a Value Guaranteed to Be Non-null

If you know the receiver object is always non-**null**, you can write:

~~~java
String actual = null; // Can be replaced with data received from the application

if ("Java".equals(actual)) {
    System.out.println("Correct value");
}
~~~

The string literal **"Java"** is non-null, so the call is safe even when **actual** is **null**. The result in that case is **false**.

### Using Objects.equals()

When both values can be **null**, use **Objects.equals(a, b)**:

~~~java
import java.util.Objects;

String first = null;
String second = null;

System.out.println(Objects.equals(first, second)); // true
System.out.println(Objects.equals(first, "Java")); // false
~~~

This method handles three cases:

| First Value | Second Value | Result |
| --- | --- | --- |
| **null** | **null** | **true** |
| **null** | non-null object | **false** |
| non-null object | non-null object | Calls **equals()** on the first value |

**Objects.equals()** does not automatically give any two classes the same equality semantics. When both are non-**null**, the result still depends on the **equals()** implementation of the first object.

### Be Careful with Unboxing

Wrappers can be automatically unboxed when compared with a primitive. If the wrapper is **null**, the unboxing operation throws **NullPointerException**:

~~~java
Integer count = null;

// Throws NullPointerException when unboxing count
// boolean isZero = count == 0;
~~~

If you need to compare a wrapper with a primitive value, check for null first:

~~~java
Integer count = null;

if (count != null && count.intValue() == 0) {
    System.out.println("Equal to zero");
}
~~~

If you need to compare two wrappers as two value objects, you can use **Objects.equals(first, second)**.

## 4. The equals() and hashCode() Contract

When overriding **equals()** for a custom class, the implementation must obey the **Object.equals()** contract:

1. **Reflexive:** for any non-null reference **x**, **x.equals(x)** must return **true**.
2. **Symmetric:** if **x.equals(y)** is **true**, then **y.equals(x)** must also be **true**.
3. **Transitive:** if **x.equals(y)** and **y.equals(z)** are both **true**, then **x.equals(z)** must be **true**.
4. **Consistent:** multiple invocations must return the same result provided the information used in comparisons has not changed.
5. **Non-nullity:** for any non-null reference **x**, **x.equals(null)** must return **false**.

**hashCode()** has a contract paired with **equals()**:

- If two objects are equal according to **equals()**, they must have the same **hashCode()**.
- If two objects have the same **hashCode()**, it cannot yet be concluded that they are equal.
- The **hashCode()** result must be consistent during a single execution as long as the information used in comparisons does not change.

Therefore, when overriding **equals()**, you normally must also override **hashCode()** and use the same fields that determine equality.

For example, if two **UserId** instances have the same **value**, both must have the same hash code. If you only override **equals()** while keeping the default **hashCode()** from **Object**, **HashSet** or **HashMap** may fail to find an equal key even though **equals()** returns **true**.

~~~java
import java.util.HashSet;
import java.util.Set;

Set<UserId> ids = new HashSet<>();
ids.add(new UserId("U-100"));

boolean exists = ids.contains(new UserId("U-100")); // true
~~~

The expected result is achieved only when **equals()** and **hashCode()** are implemented consistently.

## 5. Cases Where equals() Should Not Be Applied Mechanically

**equals()** is the usual choice when comparing object values, but some data types have their own semantics. Choose the comparison according to the API contract.

### Enum

Each enum constant is a unique instance in the JVM. Comparing two enum values with **==** is valid and clear:

~~~java
enum Status {
    ACTIVE, INACTIVE
}

Status status = Status.ACTIVE;

if (status == Status.ACTIVE) {
    System.out.println("Active");
}
~~~

### Array

Java arrays do not override **equals()** to compare elements. Therefore, **array1.equals(array2)** still checks identity. Use **Arrays.equals()** for one-dimensional arrays and **Arrays.deepEquals()** for nested arrays:

~~~java
import java.util.Arrays;

int[] first = {1, 2, 3};
int[] second = {1, 2, 3};

System.out.println(first == second);              // false
System.out.println(first.equals(second));         // false
System.out.println(Arrays.equals(first, second)); // true
~~~

For multidimensional object arrays or nested arrays, use **Arrays.deepEquals()** to compare contents deeply.

### BigDecimal

**BigDecimal.equals()** considers both numeric value and scale. Therefore, **2.0** and **2.00** are not equal according to **equals()**, even though they have the same numeric value. If business requirements only care about numeric value, use **compareTo()**:

~~~java
import java.math.BigDecimal;

BigDecimal first = new BigDecimal("2.0");
BigDecimal second = new BigDecimal("2.00");

System.out.println(first.equals(second));         // false
System.out.println(first.compareTo(second) == 0); // true
~~~

Decide clearly whether the business logic distinguishes scale before choosing a comparison. This is also important when using **BigDecimal** in collections: **HashSet** relies on **equals()**/**hashCode()**, whereas **TreeSet** relies on comparison ordering.

### Floating-Point Comparisons

For primitive **float** and **double**, **==** compares according to Java's floating-point rules. There are two cases to remember:

~~~java
double nan = Double.NaN;

System.out.println(nan == nan);   // false
System.out.println(+0.0 == -0.0); // true
~~~

If specific comparison rules are needed, inspect the **Double.compare()** or **Float.compare()** API and the contract of the corresponding wrapper class. Do not arbitrarily switch between primitive comparison and object comparison because rules for NaN and signed zero may differ.

## 6. Choosing the Appropriate Comparison

The following table can serve as a quick guide when writing code:

| Need | How to Use |
| --- | --- |
| Compare two primitive values | Use **==** |
| Check whether two references point to the same object | Use **==** |
| Compare contents of objects with a value equality contract | Use **equals()** |
| Compare two possibly null objects | Use **Objects.equals()** |
| Compare array contents | Use **Arrays.equals()** or **Arrays.deepEquals()** |
| Compare two enum constants | Use **==** |
| Compare **BigDecimal** numbers by numeric value, ignoring scale | Use **compareTo() == 0** |
| Check whether a reference is null | Use **== null** or **!= null** |

A few principles to help avoid bugs:

- Do not rely on the string pool or wrapper cache to compare objects with **==**.
- Do not assume every class defines **equals()** by content; a class may retain the default **Object** implementation.
- When designing a value object, clearly identify which fields participate in equality and implement **equals()**/**hashCode()** consistently.
- When using an object as a key in a hash-based collection, do not mutate fields that participate in equality while the object is being used as a key.
- For APIs with special comparison semantics such as arrays, **BigDecimal**, or floating-point types, read the JavaDoc before deciding.

## 7. Conclusion

**==** and **equals()** cannot be interchanged arbitrarily. **==** compares values when used with primitives and identity when used with references. **equals()** checks equality according to the contract defined by the class; for value-based classes, it is the appropriate comparison for working by value.

In modern Java code, use **equals()** or **Objects.equals()** for value objects, check for null before unboxing wrappers, and always implement a compatible **hashCode()** when overriding **equals()**. For enums, arrays, **BigDecimal**, and floating-point numbers, choose the comparison according to the data type's API semantics.

## References

- [Object.equals() — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Object.html#equals(java.lang.Object))
- [Object.hashCode() — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Object.html#hashCode())
- [Objects.equals() — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Objects.html#equals(java.lang.Object,java.lang.Object))
- [String — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/String.html)
- [Arrays — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Arrays.html)
- [BigDecimal — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/math/BigDecimal.html)
- [Enum — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Enum.html)
- [Value-based Classes — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/doc-files/ValueBased.html)
- [Record Classes — Java SE 27 Language Specification](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html#jls-8.10)
