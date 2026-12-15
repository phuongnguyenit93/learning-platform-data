# Type Conversion, Casting, and Risk of Data Loss

In Java 27, **type conversion** is the process of converting a value from a source type to a target type so that it fits an assignment, method parameter, operation, or another expression. Java can perform some conversions automatically when language rules permit; for cases requiring narrowing or explicit checking, developers use a **cast**.

A type conversion may only change how the compiler views a value, may change the value's representation, or may require a runtime check. Therefore, a cast that compiles successfully does not guarantee the original value is preserved. When converting data, clarify three things: the source type, the target type, and whether the value lies within the target type's representation range.

This lesson uses the current rules in Java SE 27, focusing on primitive numeric conversions, reference types, boxing/unboxing, numeric promotion, and situations that can cause data loss.

## 1. How are type conversion and casting different?

**Type conversion** is a general concept in the Java language. A conversion can be:

- **Implicit conversion:** applied automatically by the compiler when the context permits, such as assigning an **int** value to a **long**.
- **Explicit conversion:** the programmer explicitly specifies the target type using the cast operator, such as **(int) price**.

Example:

    int quantity = 25;
    long totalQuantity = quantity;       // Implicit conversion int -> long

    double price = 19.75;
    int wholePrice = (int) price;        // Explicit cast double -> int

The result of the second example is **19**. The fractional part is discarded because converting from floating-point to integer applies truncation toward 0. The cast operator does not mean "round to nearest".

Java checks the validity of a conversion at two times:

- **Compile time:** determines the source type, target type, and whether the conversion is permitted in that context. Disallowed conversions cause a compilation error.
- **Runtime:** some conversions require checking the actual value. Reference casts can throw **ClassCastException**; unboxing a **null** value can throw **NullPointerException**.

Casting is not a business-data validation operation. For example, **(byte) value** does not check whether **value** lies between -128 and 127; it still produces a result according to Java's narrowing rules.

## 2. Conversions between primitive types

Java has eight primitive types. Seven represent numbers or characters: **byte**, **short**, **int**, **long**, **float**, **double**, and **char**. The **boolean** type represents true/false values and does not participate in numeric conversions.

### 2.1. Widening primitive conversion

A widening conversion converts a value to a primitive type with a broader representation range according to the pairs permitted by Java. Valid widening conversions include:

| Source type | Permitted target types |
| --- | --- |
| **byte** | **short**, **int**, **long**, **float**, **double** |
| **short** | **int**, **long**, **float**, **double** |
| **char** | **int**, **long**, **float**, **double** |
| **int** | **long**, **float**, **double** |
| **long** | **float**, **double** |
| **float** | **double** |

Example:

    byte small = 100;
    int number = small;
    long large = number;
    double measurement = large;

The assignments above do not require a cast. When converting a signed integer to a wider integer type, Java sign-extends the sign bit; when converting **char** to an integer type, Java zero-extends with 0 bits because **char** is a 16-bit unsigned type.

**Widening does not guarantee absolute precision in every case.** Converting **int** to **float**, **long** to **float**, or **long** to **double** can lose low-order significant bits because floating-point types cannot represent every large integer.

    int original = 1_234_567_890;
    float approximate = original;

    System.out.println(original);                    // 1234567890
    System.out.println((int) approximate);           // 1234567936
    System.out.println(original - (int) approximate); // -46

The **float** value has been rounded according to floating-point rules. Casting back to **int** cannot recover the lost bits.

Certain widening conversions preserve the exact value, such as **int** to **long**, **int** to **double**, **float** to **double**, and **byte**, **short**, **char** to **float** or **double**. Nevertheless, examine the exact source and target types rather than inferring solely from the word "widening".

### 2.2. Narrowing primitive conversion

A narrowing conversion converts a value to a primitive type with a smaller representation range or lower precision. These conversions can lose bits, fractional parts, precision, or representation range.

Most narrowing conversions require an explicit cast:

    long population = 9_000_000_000L;
    int truncatedPopulation = (int) population;

    double temperature = 36.8;
    int wholeTemperature = (int) temperature;

Results:

- **truncatedPopulation** no longer holds the original population value because **int** lacks sufficient range.
- **wholeTemperature** equals **36**; the fractional part **.8** is discarded.

When converting from an integer type to a narrower integer type, Java retains the lowest-order bits and discards the higher-order bits. As a result, the outcome can change both in magnitude and sign:

    int source = 130;
    byte result = (byte) source;

    System.out.println(result); // -126

**byte** is an 8-bit signed integer. The value 130 has low 8 bits corresponding to **10000010**; when interpreted as **byte**, the result is -126.

Some easily misunderstood cases:

    System.out.println((byte) 255);         // -1
    System.out.println((short) 0x12345678); // 22136, i.e. 0x5678
    System.out.println((int) (char) -1);    // 65535

**char** has a value range from 0 to 65,535. Casting **-1** to **char** keeps the low 16 bits and produces 65,535; when subsequently widened to **int**, this value is extended into a positive integer.

A **char** value represents a UTF-16 code unit, not always an entire Unicode character. Characters outside the Basic Multilingual Plane are represented by a surrogate pair, so **int** should be used to hold code points when fully handling those characters:

    String symbol = new String(Character.toChars(0x1F600));
    int codePoint = symbol.codePointAt(0);
    System.out.println(Integer.toHexString(codePoint)); // 1f600

### 2.3. Converting from floating-point to integer

When casting **float** or **double** to **byte**, **short**, **char**, **int**, or **long**, Java follows a deterministic rule:

1. The fractional part is discarded by rounding toward 0. For example, **12.9** becomes **12**, and **-12.9** becomes **-12**.
2. If the value is **NaN**, the intermediate conversion produces **0**.
3. If the value is too large, too small, or infinite, the intermediate conversion produces the largest or smallest value representable by **int** or **long**.
4. If the target type is **byte**, **short**, or **char**, the intermediate result is further narrowed by keeping the low-order bits.

Example:

    System.out.println((int) 12.99);                    // 12
    System.out.println((int) -12.99);                   // -12
    System.out.println((int) Double.NaN);               // 0
    System.out.println((int) Double.POSITIVE_INFINITY); // 2147483647
    System.out.println((int) Double.NEGATIVE_INFINITY); // -2147483648

This is the behavior specified by the Java Language Specification. Primitive casts of this kind do not throw an exception just because a value overflows or loses information; the result may differ greatly from the source value.

### 2.4. Converting from double to float

**float** has smaller precision and range than **double**. When narrowing:

- A value may be rounded to a nearest **float**.
- A finite value that is too large may become positive or negative infinity.
- A nonzero value that is too small may become **0.0f**.
- **NaN** and infinities remain represented by their corresponding special values.

    double precise = 0.1;
    float rounded = (float) precise;

    double tooLarge = 1.0e100;
    float infinity = (float) tooLarge;

    double tooSmall = 1.0e-50;
    float zero = (float) tooSmall;

    System.out.println(rounded);
    System.out.println(infinity); // Infinity
    System.out.println(zero);     // 0.0

Do not use **float** for data requiring strict decimal precision, such as monetary amounts or accounting figures.

## 3. Conversions in assignments and method invocations

Java applies different rule sets depending on the context. Just because a conversion is accepted in a variable assignment does not mean it is automatically accepted when passing an argument to a method.

### 3.1. Assignment conversion

In an assignment, Java permits identity conversion, widening conversion, certain boxing/unboxing conversions, and a narrowing exception for compile-time integer constant expressions.

Example:

    byte level = 100;       // int constant 100 narrows safely to byte
    int count = 100;
    long total = count;     // Widening int -> long

    final int MAX_LEVEL = 120;
    byte configuredLevel = MAX_LEVEL; // Permitted because constant fits in byte

A constant expression of type **byte**, **short**, **char**, or **int** can be narrowed when assigned to **byte**, **short**, or **char** if the expression's value lies within the target type's range.

Conversely:

    int count = 100;
    // byte level = count; // Compilation error: variable count is not a constant expression
    byte level = (byte) count;

The cast in the last example makes the program compile, but the author must ensure the data fits within the **byte** range.

### 3.2. Method invocation conversion

When calling a method or constructor, Java allows conversions such as primitive widening, reference widening, boxing, and unboxing under overload resolution rules. However, method invocations **do not apply the integer constant narrowing exception** that assignments do.

    static void acceptByte(byte value) {
        System.out.println(value);
    }

    public static void main(String[] args) {
        // acceptByte(10);       // Compilation error: argument 10 has type int
        acceptByte((byte) 10);   // Valid due to explicit cast
    }

When multiple overloads exist, conversion rules also participate in selecting the matching method. Avoid casting arbitrarily to "fix" overload errors; first inspect parameter types and the meaning of the data.

### 3.3. Compound assignment

Compound assignment operators such as **+=**, **-=**, **\*=**, **/=** have a special conversion rule. The operation result is implicitly cast back to the type of the left-hand side:

    byte score = 10;
    score += 5;          // Valid

    // score = score + 5; // Compilation error: score + 5 has type int
    score = (byte) (score + 5);

**score += 5** does not mean addition is performed directly on **byte**. The operands still undergo numeric promotion; after the operation, the result is converted back to the target variable's type. If the result exceeds the **byte** range, data can still be lost.

## 4. Numeric promotion — promoting types in arithmetic expressions

Java generally promotes smaller primitive types before performing operations. This is why adding two **byte** variables still yields a result of type **int**.

### 4.1. Unary numeric promotion

When applying a unary arithmetic operator such as **+**, **-**, or **~**, **byte**, **short**, and **char** values are promoted to **int**. **int**, **long**, **float**, and **double** values retain their respective types.

    byte value = 5;
    int negative = -value;

### 4.2. Binary numeric promotion

For binary arithmetic operators such as **+**, **-**, **\***, **/**, **%**, Java selects a common type in order:

1. If either operand is **double**, the operation type is **double**.
2. Otherwise, if either operand is **float**, the operation type is **float**.
3. Otherwise, if either operand is **long**, the operation type is **long**.
4. Otherwise, all remaining operands of type **byte**, **short**, **char**, or **int** are promoted to **int**.

Example:

    byte first = 10;
    byte second = 20;
    int sum = first + second;        // Addition performed in int

    long distance = 100L;
    float ratio = 1.5f;
    float result = distance * ratio; // long is converted to float

Because **byte + byte** produces an **int** result, `byte sum = first + second;` will not compile without a cast. In a mixed **long** and **float** expression, the result is **float**; large **long** values can lose precision when converted to **float**.

### 4.3. Overflow in operations

A common mistake is assuming Java automatically promotes an operation to **long** just because the variable receiving the result is **long**. The operation's type is determined from its operands before assigning the result.

    int a = Integer.MAX_VALUE;
    int b = 1;

    long wrong = a + b;          // int addition overflows before assignment
    long correct = (long) a + b; // Widen a before adding

**wrong** receives a negative value because the **int** addition overflowed; assigning the result to **long** cannot recover the lost value. Ordinary integer operations do not automatically throw an exception on overflow.

If overflow detection is required, use **Math** checking methods:

    int sum = Math.addExact(a, b);
    int product = Math.multiplyExact(a, b);

Methods such as **addExact**, **subtractExact**, **multiplyExact**, **incrementExact**, **decrementExact**, and **toIntExact** throw **ArithmeticException** when the result overflows the target type's range. Choose the appropriate overload for **int** or **long**.

### 4.4. Integer division

Dividing two integers produces an integer result and discards the remainder toward 0:

    System.out.println(7 / 2);    // 3
    System.out.println(-7 / 2);   // -3

If a decimal result is needed, at least one operand must be **float** or **double** before the division is performed:

    double average = 7 / 2.0;     // 3.5

Writing **double average = 7 / 2;** still yields **3.0**, because the **int** division already produced **3** before assigning to **double**.

## 5. Boxing and unboxing

Java has wrapper classes corresponding to primitive types:

| Primitive | Wrapper |
| --- | --- |
| **boolean** | **Boolean** |
| **byte** | **Byte** |
| **short** | **Short** |
| **char** | **Character** |
| **int** | **Integer** |
| **long** | **Long** |
| **float** | **Float** |
| **double** | **Double** |

**Boxing** converts a primitive value into an instance of the corresponding wrapper class. **Unboxing** extracts the primitive value from a wrapper object.

    int primitiveValue = 42;
    Integer boxedValue = primitiveValue; // Boxing

    Integer storedValue = 100;
    int unboxedValue = storedValue;       // Unboxing

The compiler can automatically perform these conversions in assignments and method calls when context rules permit. Combined conversions can also occur; for example, **Integer** to **long** involves unboxing to **int**, followed by widening to **long**.

**Unboxing a null reference throws NullPointerException:**

    Integer optionalCount = null;
    // int count = optionalCount; // NullPointerException at runtime

Before unboxing potentially null data, check for null or use an appropriate API for representing absent values. Do not assume a wrapper always contains a number.

Boxing also produces reference objects under Java's rules. Do not use **==** to compare numeric values inside two wrappers; use **equals**, convert to primitives when guaranteed non-null, or use an appropriate comparison method.

## 6. Reference type conversion and casting

Converting between reference types does not change the actual runtime class of the object. It changes the type through which the variable or expression is allowed to be accessed at compile time.

### 6.1. Widening reference conversion — upcasting

Converting from a subclass to a superclass or an interface implemented by that class is a widening reference conversion. This operation is safe and usually requires no cast:

    String message = "Java 27";
    Object value = message;

The **value** variable has declared type **Object**, while the actual object remains a **String**.

### 6.2. Narrowing reference conversion — downcasting

Converting from a general type to a more specific type requires an explicit cast. Java can check the object's actual type at runtime:

    Object value = "Java 27";
    String message = (String) value;

If the object is not a **String** or a compatible subclass, the JVM throws **ClassCastException**:

    Object value = Integer.valueOf(27);
    // String message = (String) value; // ClassCastException at runtime

A reference cast is only valid if the two types have a compatible relationship under Java's rules. Casting does not turn an **Integer** object into a **String**; it only asks the JVM to verify whether the current object can be viewed as the target type.

### 6.3. Checking types before use

You can check the type with **instanceof** before downcasting. Pattern matching for **instanceof** has been a stable feature in modern Java releases:

    Object value = "Java 27";

    if (value instanceof String text) {
        System.out.println(text.length());
    }

If the check succeeds, the pattern variable **text** has type **String** in its permitted scope. This avoids unsafe casts and reduces the chance of **ClassCastException**.

### 6.4. Casting with generics

Due to type erasure, the JVM cannot check all generic type parameters fully at runtime. A cast like:

    Object candidate = List.of("Java", "27");
    // List<Integer> numbers = (List<Integer>) candidate;

can produce an unchecked warning. The cast may pass raw type checking at runtime without proving that the elements inside are actually **Integer**. Failures may surface only later when reading an element and converting it to a concrete type.

When receiving data of unknown type, prefer checking **List<?>**, iterating elements as **Object**, and validating each element's type with **instanceof**. Do not use **@SuppressWarnings("unchecked")** just to silence a warning without proving the data is safe.

## 7. Converting numbers and strings are two different operations

Casting only converts between types permitted by Java's rules. You cannot use a cast to turn a string containing digits into a number:

    String text = "123";
    // int value = (int) text; // Compilation error

Use string parsing APIs instead:

    int count = Integer.parseInt("123");
    long total = Long.parseLong("9000000000");
    double rate = Double.parseDouble("12.5");

If the string is malformed, parsing methods throw **NumberFormatException**. **Integer.parseInt** and **Long.parseLong** also throw an exception when the value exceeds the target type's range. For **Float.parseFloat** and **Double.parseDouble**, excessively large numeric values can be converted to infinity, while excessively small values can become 0; use **Float.isFinite** or **Double.isFinite** if business logic accepts only finite numbers. For data from users or external systems, handle parse errors and check business bounds.

To convert a value to a string, use **String.valueOf(value)**, **Integer.toString(value)**, or the appropriate **toString()** method. String concatenation with **+** also performs string conversion on non-**String** operands.

## 8. Data-loss scenarios to recognize

| Scenario | Risk | Example or symptom |
| --- | --- | --- |
| **long** to **int** | Loss of high bits, change in magnitude or sign | **(int) 9_000_000_000L** |
| **int** to **float** | Loss of precision in low bits | **1_234_567_890** is not represented exactly as **float** |
| **double** to **int** | Fractional part discarded; out-of-range values clamped to bounds | **(int) 12.9** yields **12** |
| **double** to **float** | Loss of precision or range; may become infinity/0 | **(float) 1.0e100** |
| **char** to **byte** | Loss of high bits; result may be negative | **(byte) 0x20AC** |
| **int** addition overflow | Value overflows before assigning to wider type | **long x = Integer.MAX_VALUE + 1** |
| Unboxing null wrapper | Runtime exception | **int x = (Integer) null** |
| Invalid reference downcast | Runtime exception | **(String) Integer.valueOf(1)** |
| Unverified generic cast | Unchecked warning, failure may appear when reading elements | Casting **Object** to **List<String>** |
| Parsing malformed numeric string | Cannot produce a numeric value | **Integer.parseInt("12x")** |

Note: narrowing conversions between primitive types do not automatically throw exceptions on overflow. This is an important difference compared to reference downcasts, null unboxing, or checked conversion APIs.

## 9. Safe conversion practices in applications

### 9.1. Checking before narrowing integers

When converting **long** to **int** and needing to ensure no data is lost, use **Math.toIntExact**:

    long source = 2_000_000_000L;
    int result = Math.toIntExact(source);

If the value exceeds the **int** range, the method throws **ArithmeticException** instead of silently discarding bits.

### 9.2. Using overflow-checked arithmetic

If data can approach numeric type limits, use **Math.addExact**, **Math.subtractExact**, or **Math.multiplyExact**:

    int subtotal = Math.multiplyExact(unitPrice, quantity);
    int total = Math.addExact(previousTotal, subtotal);

These methods detect overflow at the exact operation causing the problem. If business logic requires handling numbers larger than **long**, consider **BigInteger** or **BigDecimal**.

### 9.3. Using BigDecimal for decimal numbers requiring precision

**float** and **double** represent floating-point numbers in binary. Many decimal fractions, such as **0.1**, have no finite binary representation. Therefore, calculations can introduce rounding errors.

    double sum = 0.1 + 0.2;
    System.out.println(sum); // Typically prints 0.30000000000000004

For currency or decimal calculations requiring controlled precision, use **BigDecimal** and specify a rounding policy:

    import java.math.BigDecimal;
    import java.math.RoundingMode;

    BigDecimal price = new BigDecimal("19.90");
    BigDecimal taxRate = new BigDecimal("0.10");
    BigDecimal tax = price.multiply(taxRate)
            .setScale(2, RoundingMode.HALF_UP);

    BigDecimal total = price.add(tax);

Prefer constructing **BigDecimal** from a decimal string or using **BigDecimal.valueOf(double)** when the source must be a **double**. The **new BigDecimal(double)** constructor preserves the exact binary value of the **double**, so **new BigDecimal(0.1)** does not produce the exact decimal 0.1 as many expect.

If you need to convert **BigDecimal** to an integer type without allowing loss of fractional parts or range overflow, use **intValueExact()**, **longValueExact()**, **shortValueExact()**, or **byteValueExact()**. These methods throw **ArithmeticException** when an exact conversion is not possible.

### 9.4. Specifying rounding rules explicitly

Do not choose a cast just because you want an integer. Casting a floating-point number to an integer always truncates the fractional part toward 0. If business logic requires rounding, choose a rounding method with matching semantics and specify how ties halfway between two numbers are handled.

With **BigDecimal**, use **setScale(scale, RoundingMode)** to state the decimal scale and rounding policy clearly. Avoid legacy integer constants representing rounding modes; use the current **RoundingMode** enum.

### 9.5. Handling unsigned bytes when reading binary data

In Java, **byte** is a signed integer. If a protocol or file format specifies a byte as an unsigned number from 0 to 255, do not read the **byte** value directly as a positive number:

    byte raw = (byte) 0xFF;
    int signedValue = raw;                       // -1
    int unsignedValue = Byte.toUnsignedInt(raw); // 255

**Byte.toUnsignedInt** converts the byte's interpretation to the corresponding unsigned range. This is useful when handling headers, status codes, network data, or binary formats.

### 9.6. Validating reference types and external data

For objects of a general type like **Object**, check with **instanceof** before using them. For string data, parse and catch format errors. For numbers, validate business bounds before casting. For wrappers, handle **null** before unboxing. Each check addresses a distinct category of risk.

## 10. Decision process for choosing a conversion

When converting a value, answer in order:

1. **What are the source and target types?** Primitive, wrapper, reference type, generic, or string?
2. **Which context is requiring the conversion?** Assignment, method argument, arithmetic expression, cast, or pattern matching?
3. **Does Java permit an implicit conversion?** If so, check whether widening to **float** or **double** could lose precision.
4. **If narrowing is required, is the data within the target range?** Check fractional parts, numeric bounds, **NaN**, infinities, and null.
5. **Does the application need an approximate or exact result?** Choose a cast, overflow-checking methods, **BigInteger**, **BigDecimal**, or an appropriate rounding rule.
6. **Can it fail at runtime?** Consider **ClassCastException**, **NullPointerException**, **NumberFormatException**, and **ArithmeticException**.
7. **Are boundary tests covered?** Test minimum values, maximum values, just outside bounds, negative numbers, zero, fractional parts, **NaN**, infinities, and null data where the type allows.

## 11. Summary

Widening conversions often allow Java to convert types automatically, yet **int** to **float** or **long** to **double** can still lose precision. Narrowing conversions must be reviewed carefully because they can discard bits, truncate fractions, lose range, or produce infinity/0. Numeric promotion also causes operations on **byte**, **short**, and **char** to usually execute as **int**; operations can overflow before the result is assigned.

For reference types, upcasting is safe along inheritance relationships; downcasting requires checking the actual runtime type. Boxing/unboxing is convenient, but unboxing null throws **NullPointerException**. Converting strings to numbers requires parsing APIs and error handling.

In real-world applications, use **Math.toIntExact** and **Math.*Exact** operations when overflow must be detected, use **BigDecimal** for decimal numbers requiring precision, validate data before casting, and test boundary values. The goal is to preserve the meaning of data throughout the entire conversion process.

## References

- [Java Language Specification, Java SE 27 — Chapter 5: Conversions and Contexts](https://docs.oracle.com/javase/specs/jls/se27/html/jls-5.html) — official rules on conversion categories, assignment/invocation/casting contexts, boxing/unboxing, and numeric promotion.
- [Java Language Specification, Java SE 27 — Chapter 15: Expressions](https://docs.oracle.com/javase/specs/jls/se27/html/jls-15.html) — cast operator, arithmetic operations, and compound assignment.
- [Math (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Math.html) — **toIntExact**, **addExact**, **subtractExact**, **multiplyExact**, and overflow-checked operations.
- [BigDecimal (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/math/BigDecimal.html) — decimal precision, rounding modes, and exact conversion methods.
- [BigInteger (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/math/BigInteger.html) — arbitrary-magnitude integers and checked conversion methods.
- [Byte (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Byte.html) — **byte** value range and methods for handling unsigned byte values.
