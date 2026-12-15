# Arithmetic, Logical, Bitwise Operators, and Operator Precedence in Java

In Java 27, an operator is a symbol that combines operands to form an expression. An expression can compute a value, produce a boolean result, or perform an assignment and mutate state. Understanding operand data types, how Java converts types, operator precedence, and evaluation rules helps prevent subtle bugs in calculations and conditions.

This lesson belongs to the **Data Types and Expressions** chapter of the Java 27 module. The rules and examples below use current Java syntax; they do not rely on behavior from obsolete versions.

## 1. Operator categories

Java has many operator categories. The main groups relevant to calculations and conditional expressions are summarized below.

| Category | Operators | Purpose |
|---|---|---|
| Arithmetic | `+`, `-`, `*`, `/`, `%` | Addition, subtraction, multiplication, division, and remainder |
| Unary | `+`, `-`, `++`, `--` | Unary plus, negation, increment, or decrement by one |
| Comparison | `<`, `<=`, `>`, `>=`, `==`, `!=` | Compare two values |
| Logical | `!`, `&&`, `||` | Logical NOT, short-circuit AND, and short-circuit OR |
| Bitwise | `~`, `&`, `|`, `^` | Bitwise complement, AND, OR, and XOR |
| Bit shift | `<<`, `>>`, `>>>` | Left shift, signed right shift, and unsigned (zero-fill) right shift |
| Conditional | `?:` | Choose one of two expressions based on a condition |
| Assignment | `=`, `+=`, `-=`, `*=`, `/=`, `%=`, ... | Assign or perform an operation and assign back |

Some symbols can belong to multiple contexts. For example, `+` both adds numbers and concatenates strings; `&`, `|`, and `^` can operate on integer bits or combine boolean values.

## 2. Arithmetic operators

### 2.1. Basic operations

Commonly used binary arithmetic operators are:

| Operator | Meaning | Example | Result |
|---|---|---|---:|
| `+` | Addition | `12 + 5` | `17` |
| `-` | Subtraction | `12 - 5` | `7` |
| `*` | Multiplication | `12 * 5` | `60` |
| `/` | Division | `12 / 5` | `2` if integers |
| `%` | Remainder | `12 % 5` | `2` |

Example:

```java
int quantity = 17;
int boxSize = 5;

int fullBoxes = quantity / boxSize;
int remaining = quantity % boxSize;

System.out.println(fullBoxes); // 3
System.out.println(remaining); // 2
```

### 2.2. Integer division and floating-point division

When both operands of division are integer types, Java performs integer division and discards the fractional part by rounding toward 0:

```java
System.out.println(7 / 2);    // 3
System.out.println(-7 / 2);   // -3
System.out.println(7 / -2);   // -3
System.out.println(7.0 / 2);  // 3.5
```

To retain the fractional part, at least one operand must be a floating-point type, such as `float` or `double`. Casting must occur before the division:

```java
int total = 7;
int count = 2;

double average = (double) total / count;
System.out.println(average); // 3.5
```

If you write `(double) (total / count)`, integer division has already occurred before converting the result to `double`, so the result is still `3.0`.

Dividing an integer by `0` throws `ArithmeticException`. For floating-point numbers, dividing by `0.0` produces infinity or `NaN` according to Java's floating-point rules:

```java
System.out.println(1.0 / 0.0); // Infinity
System.out.println(0.0 / 0.0); // NaN
```

### 2.3. Remainder division

The `%` operator returns the remainder of division. With integer operands, the sign of the remainder matches the sign of the left-hand operand:

```java
System.out.println(7 % 3);    // 1
System.out.println(-7 % 3);   // -1
System.out.println(7 % -3);   // 1
System.out.println(-7 % -3);  // -1
```

Therefore, `%` in Java is a remainder operator, and does not always produce a non-negative modulo result. If you need a remainder consistent with floor division, use `Math.floorMod(a, b)`; the sign of its result matches the divisor.

### 2.4. Integer overflow and floating-point precision

The integral types `byte`, `short`, `char`, `int`, and `long` have fixed representation ranges. In arithmetic expressions, `byte`, `short`, and `char` are generally promoted to `int`; thus addition, subtraction, or multiplication is performed in the promoted type. When an operation on `int` or `long` exceeds the computation type's range, the result overflows according to Java's integer representation and normally does not automatically throw an exception. Casting a result back to `byte` or `short` can also discard high-order bits.

```java
int maximum = Integer.MAX_VALUE;
int result = maximum + 1;

System.out.println(result); // -2147483648
```

If an application needs to detect overflow, use methods such as `Math.addExact`, `Math.subtractExact`, and `Math.multiplyExact`. These methods throw `ArithmeticException` when an integer operation overflows the range.

The `float` and `double` types represent floating-point numbers under IEEE 754. Many decimal numbers cannot be represented exactly in binary form, so calculation results may exhibit rounding error:

```java
double value = 0.1 + 0.2;
System.out.println(value); // typically prints 0.30000000000000004
```

When comparing floating-point calculation results, consider an acceptable error margin (epsilon) appropriate for the problem rather than assuming two results must be strictly equal.

### 2.5. Increment, decrement, and sign operators

The unary operator `++` increments a variable by 1; `--` decrements it by 1. Prefix and postfix forms differ in the value of the expression:

```java
int number = 4;

int before = number++; // before = 4, number = 5
int after = ++number;  // number = 6, after = 6

System.out.println(before); // 4
System.out.println(after);  // 6
System.out.println(number); // 6
```

- `number++`: takes the current value as the expression's value, then increments the variable.
- `++number`: increments the variable first, then uses the new value as the expression's value.
- `number--` and `--number` follow the same rules in the decrement direction.

Unary `+` preserves the sign; `-` negates it:

```java
int temperature = 8;
System.out.println(+temperature); // 8
System.out.println(-temperature); // -8
```

Avoid combining multiple increments/decrements on the same variable inside a complex expression. Writing them as separate statements keeps the order of state changes clear.

### 2.6. Addition operator with strings

When one operand of `+` is `String`, the operator performs string concatenation. Expressions are grouped according to operator precedence and associativity:

```java
System.out.println(1 + 2 + "3"); // "33"
System.out.println("1" + 2 + 3); // "123"
System.out.println("Total: " + (1 + 2)); // "Total: 3"
```

Arithmetic addition is performed before string concatenation if numeric operands are grouped first. When performing arithmetic inside a message string, use parentheses to make intent clear.

## 3. Numeric type promotion in expressions

Before many arithmetic operations, Java applies *numeric promotion* to convert operands to suitable types. This explains why the result of arithmetic on `byte`, `short`, or `char` usually has type `int`.

### 3.1. Unary numeric promotion

In unary arithmetic contexts and certain other contexts, `byte`, `short`, and `char` are promoted to `int`. `int`, `long`, `float`, and `double` retain their respective types.

```java
byte first = 10;
byte second = 20;

int sum = first + second; // result has type int
// byte total = first + second; // compilation error
byte total = (byte) (first + second);
```

### 3.2. Binary numeric promotion

For binary operations on numeric types, Java chooses a common type in order:

1. If either operand is `double`, the result uses `double`.
2. Otherwise, if either operand is `float`, the result uses `float`.
3. Otherwise, if either operand is `long`, the result uses `long`.
4. Otherwise, both operands are treated as `int`.

Example:

```java
byte small = 2;
int integer = 3;
long large = 4L;
float decimal = 1.5F;

var first = small + integer; // int
var second = integer + large; // long
var third = large + decimal; // float
```

The `var` keyword in the example infers the local variable type from the expression on the right; it does not alter the operator's promotion rules.

### 3.3. Compound assignment operators

Java provides compound assignment operators such as `+=`, `-=`, `*=`, `/=`, `%=`, `&=`, `|=`, `^=`, `<<=`, `>>=`, and `>>>=`.

```java
int score = 10;
score += 5; // equivalent in result to score = score + 5
score *= 2; // score = 30
```

Compound assignment includes a rule that casts back to the type of the left-hand variable. Therefore:

```java
byte count = 10;
count += 1;          // valid
// count = count + 1; // error: count + 1 has type int
```

For expressions with a complex left-hand side such as an array element or field, compound assignment also evaluates the target location only once. This difference is important when expressions have side effects.

## 4. Comparison operators

Comparison operators produce a `boolean` result, namely `true` or `false`.

| Operator | Meaning | Example |
|---|---|---|
| `<` | Less than | `age < 18` |
| `<=` | Less than or equal to | `score <= 100` |
| `>` | Greater than | `temperature > 30` |
| `>=` | Greater than or equal to | `quantity >= 1` |
| `==` | Equal to | `left == right` |
| `!=` | Not equal to | `left != right` |

The four operators `<`, `<=`, `>`, `>=` compare integer or floating-point numeric values. They are not used to compare the ordering of two `String` objects.

### 4.1. Comparing primitive values and references

With primitive types, `==` compares values. With reference types, `==` checks whether two references point to the same object (or whether both are `null`).

```java
int first = 10;
int second = 10;
System.out.println(first == second); // true

String name1 = new String("Java");
String name2 = new String("Java");

System.out.println(name1 == name2);      // false: two different objects
System.out.println(name1.equals(name2)); // true: equal contents
```

When comparing string contents, use `equals` or `equalsIgnoreCase` as required. If you need safe comparison when one value may be `null`, use `Objects.equals(a, b)`.

### 4.2. Comparing floating-point numbers

Special values of `double` and `float` have specific comparison rules:

- `NaN == NaN` is `false`.
- `NaN != NaN` is `true`.
- `+0.0 == -0.0` is `true`.

Therefore, to test whether a value is `NaN`, use `Double.isNaN(value)` or `Float.isNaN(value)`.

## 5. Logical operators

Logical operators work with boolean values. They are commonly used to combine multiple conditions in `if`, `while`, or other conditional expressions.

| Operator | Name | Result |
|---|---|---|
| `!` | NOT | Inverts `true` to `false` and vice versa |
| `&&` | Short-circuit AND | `true` when both conditions are true |
| `||` | Short-circuit OR | `true` when at least one condition is true |

### 5.1. Logical negation

```java
boolean isActive = true;
System.out.println(!isActive); // false
```

### 5.2. Short-circuit AND and OR

`&&` evaluates its right-hand operand only if its left-hand operand is `true`. If the left-hand side is `false`, the whole expression is guaranteed to be `false`, so the right-hand side is skipped.

`||` evaluates its right-hand operand only if its left-hand operand is `false`. If the left-hand side is `true`, the whole expression is guaranteed to be `true`.

```java
String name = null;

if (name != null && !name.isBlank()) {
    System.out.println(name);
}
```

In the example, `name.isBlank()` is called only when `name != null` is `true`. This is a common way to guard operations that would fail if the object were `null`.

Another example:

```java
boolean hasAdminRole = true;
boolean accountLocked = false;

if (hasAdminRole || !accountLocked) {
    System.out.println("Access condition passed");
}
```

### 5.3. Combining conditions and parentheses

Use parentheses when a condition has multiple groups to express intent clearly:

```java
int age = 22;
boolean hasTicket = true;
boolean withGuardian = false;

boolean canEnter = age >= 18 && hasTicket
        || withGuardian && hasTicket;
```

The expression above is equivalent to:

```java
boolean canEnter = (age >= 18 && hasTicket)
        || (withGuardian && hasTicket);
```

Even though Java has deterministic precedence rules, parentheses let readers see condition groupings immediately.

## 6. Bitwise operators

Bitwise operators manipulate the bits of integer types directly. Java supports the integral types `byte`, `short`, `char`, `int`, and `long`; in bitwise expressions, types narrower than `int` are typically promoted to `int` before the operation. Specifically, `&`, `|`, and `^` also accept two `boolean` operands; in that case they combine logical values while still evaluating both operands.

| Operator | Name | Bitwise rule |
|---|---|---|
| `~` | Bitwise NOT | Flips 0 to 1 and 1 to 0 |
| `&` | Bitwise AND | Result bit is 1 when both bits are 1 |
| `|` | Bitwise OR | Result bit is 1 when at least one bit is 1 |
| `^` | Bitwise XOR | Result bit is 1 when the two bits differ |

### 6.1. Binary representation and examples

For `int`, Java uses 32 bits; for `long`, Java uses 64 bits. Example operations on two small integers:

```java
int a = 6; // 0110
int b = 3; // 0011

System.out.println(a & b); // 2: 0010
System.out.println(a | b); // 7: 0111
System.out.println(a ^ b); // 5: 0101
System.out.println(~a);    // -7
```

The `~` operator flips all bits of the value after applying unary numeric promotion. Because Java integers are signed, the result is often not positive. For instance, `~6` equals `-7`.

### 6.2. Using bit masks

A bit mask lets you store multiple boolean flags in a single integer variable. Each flag uses a distinct bit:

```java
final int READ    = 1 << 0; // 0001
final int WRITE   = 1 << 1; // 0010
final int EXECUTE = 1 << 2; // 0100

int permissions = READ | EXECUTE;

// Check a flag
boolean canRead = (permissions & READ) != 0;

// Set the WRITE flag
permissions |= WRITE;

// Clear the EXECUTE flag
permissions &= ~EXECUTE;

// Toggle the READ flag
permissions ^= READ;
```

Common patterns:

| Purpose | Expression |
|---|---|
| Set bits in mask | `value |= mask` |
| Clear bits in mask | `value &= ~mask` |
| Toggle bits in mask | `value ^= mask` |
| Test whether at least one bit in mask is set | `(value & mask) != 0` |
| Test whether all bits in mask are set | `(value & mask) == mask` |

When working with bit 31 of `int` or higher positions of `long`, choose the right type for the mask. For example, `1 << bitIndex` is an `int` shift; use `1L << bitIndex` when a `long` mask is needed.

## 7. Bit shift operators

Java has three bit shift operators:

| Operator | Name | How it works |
|---|---|---|
| `<<` | Left shift | Shifts bits left, filling with 0 on the right |
| `>>` | Signed right shift | Shifts right and preserves the sign bit on the left |
| `>>>` | Unsigned right shift | Shifts right and fills with 0 on the left |

Example:

```java
int value = 8; // ...00001000

System.out.println(value << 1);  // 16
System.out.println(value >> 1);  // 4
System.out.println(value >>> 1); // 4

int negative = -8;
System.out.println(negative >> 1);  // -4
System.out.println(negative >>> 1); // 2147483644
```

For negative numbers, `>>` preserves the sign bit, so the result remains negative in the example above. `>>>` fills with 0 on the left, so the result can become a large positive number.

The left operand undergoes unary numeric promotion; the result type is `int` or `long` according to the promoted type of the left operand. The shift distance is taken from the low-order bits of the right operand:

- For an `int` result, only the lowest 5 bits are used (shift distance from 0 to 31).
- For a `long` result, only the lowest 6 bits are used (shift distance from 0 to 63).

Example:

```java
System.out.println(1 << 32);  // 1: shift distance 32 is treated as 0 for int
System.out.println(1L << 64); // 1: shift distance 64 is treated as 0 for long
```

Left shifting is not safe arithmetic multiplication in all cases: bits can be shifted out of the representation range. Check data bounds and choose `int` or `long` appropriately.

## 8. Operator precedence

When an expression contains multiple operators, Java uses operator precedence to determine how operands are grouped. The table below orders common groups from highest to lowest precedence.

| Level | Category | Operators |
|---:|---|---|
| 1 | Postfix | `expr++`, `expr--` |
| 2 | Unary, prefix, cast | `++expr`, `--expr`, `+`, `-`, `!`, `~`, `(type)` |
| 3 | Multiplicative | `*`, `/`, `%` |
| 4 | Additive | `+`, `-` |
| 5 | Bit shift | `<<`, `>>`, `>>>` |
| 6 | Relational and type | `<`, `<=`, `>`, `>=`, `instanceof` |
| 7 | Equality | `==`, `!=` |
| 8 | Bitwise AND | `&` |
| 9 | Bitwise XOR | `^` |
| 10 | Bitwise OR | `|` |
| 11 | Logical AND | `&&` |
| 12 | Logical OR | `||` |
| 13 | Ternary conditional | `?:` |
| 14 | Assignment | `=`, `+=`, `-=`, `*=`, `/=`, `%=`, `&=`, `^=`, `|=`, `<<=`, `>>=`, `>>>=` |

Example:

```java
int result = 10 + 6 * 2;
```

Multiplication has higher precedence than addition, so the expression is grouped as:

```java
int result = 10 + (6 * 2); // 22
```

If you want to add first, use parentheses:

```java
int result = (10 + 6) * 2; // 32
```

Another example:

```java
boolean result = 8 > 3 && 5 < 2 || true;
```

Because `>` and `<` have higher precedence than `&&`, and `&&` has higher precedence than `||`, the expression is grouped as:

```java
boolean result = ((8 > 3) && (5 < 2)) || true;
```

The result is `true`.

## 9. Associativity and evaluation order

Operator precedence determines which operator is grouped first. Associativity determines how operators of the same precedence level are grouped. Both concepts differ from the runtime evaluation order of operands.

### 9.1. Left-to-right and right-to-left associativity

Most binary operators at the same precedence level associate from left to right:

```java
int result = 20 - 5 - 3;
// grouped as (20 - 5) - 3
// result: 12
```

Assignment operators associate from right to left:

```java
int a;
int b;
int c;

a = b = c = 10;
// equivalent to a = (b = (c = 10))
```

The conditional operator `?:` also associates from right to left. When conditional expressions are nested, use parentheses or split them into intermediate variables for readability.

### 9.2. Operand evaluation order

In Java expressions, operands are evaluated from left to right. However, `&&`, `||`, and `?:` have short-circuit rules or evaluate only the selected branch:

- `left && right`: skips `right` if `left` is `false`.
- `left || right`: skips `right` if `left` is `true`.
- `condition ? first : second`: evaluates only `first` or `second`, depending on the result of `condition`.

The boolean operators `&`, `|`, and `^` evaluate both operands. Therefore, do not substitute `&` for `&&` or `|` for `||` when the right-hand side can fail or has side effects.

## 10. Common mistakes and how to avoid them

| Mistake | Cause | Clearer way to write |
|---|---|---|
| Division result missing fractional part | Both operands are integers | Convert one operand to `double` before dividing |
| Assigning the sum of two `byte`s to a `byte` | Addition is promoted to `int` | Cast intentionally or use type `int` |
| Comparing two strings with `==` | `==` compares object identity | Use `equals` or `Objects.equals` |
| Calling a method on `null` in a condition | Right-hand side is still evaluated | Use `&&` to check for null first |
| Confusing `&` with `&&` | `&` does not short-circuit | Use `&&` for normal conditions |
| Confusing `>>` with `>>>` | The two right shifts handle the sign bit differently | Choose based on how left bits should be filled |
| Wrong expression grouping | Guessing operator precedence | Use parentheses for important groupings |
| Integer overflow | Result exceeds type range | Choose a wider type or use `Math.*Exact` |
| Using `1 << n` for a `long` mask | Constant `1` has type `int` | Use `1L << n` |

Additional notes:

- Java has no `**` exponentiation operator; use `Math.pow(base, exponent)` for floating-point calculations or arithmetic APIs appropriate for the value domain.
- Java does not support operator overloading for user-defined classes. For example, `BigInteger` provides methods such as `add`, `multiply`, and `and` instead of allowing `+`, `*`, and `&` directly on `BigInteger` objects.
- When an expression is long, prefer meaningfully named intermediate variables. This makes types, values, and side effects easier to inspect.

## 11. Practice exercises

### Exercise 1: Boxes and remainder

A store has 53 products, and each box holds 8 products. Write a program to compute the number of full boxes and the number of remaining products.

```java
int products = 53;
int capacity = 8;

int fullBoxes = products / capacity;
int remaining = products % capacity;

System.out.println("Full boxes: " + fullBoxes);
System.out.println("Remaining: " + remaining);
```

Expected output:

```text
Full boxes: 6
Remaining: 5
```

### Exercise 2: Checking access conditions

An account is granted access when it is authenticated and (has an admin role or the resource is public). Write a boolean expression describing this condition.

```java
boolean authenticated = true;
boolean admin = false;
boolean resourcePublic = true;

boolean canAccess = authenticated && (admin || resourcePublic);
System.out.println(canAccess); // true
```

### Exercise 3: Managing permission flags with bit masks

Use three flags `READ`, `WRITE`, `EXECUTE`. Turn on `READ` and `WRITE`, check `EXECUTE`, then turn off `WRITE`. Explain the variable's value after each operation.

### Exercise 4: Analyzing operator precedence

Without running the program immediately, group the expressions yourself and predict the results:

```java
int value = 4 + 12 / 3 * 2 - 1;
boolean accepted = value > 8 && value < 12 || false;
```

Then add explicit parentheses to both expressions and verify the results in Java.

## 12. Summary

Arithmetic operators perform computations and follow numeric type promotion rules; pay particular attention to integer division, remainders, overflow, and the precision of `float`/`double`. Comparison operators produce boolean values; `==` on reference types checks object identity, while string content comparisons should use `equals`.

The logical operators `&&` and `||` short-circuit, making them suitable for combining conditions and guarding operations on the right-hand side. Bitwise and shift operators manipulate the binary representation of integers and are commonly used in bit masks, flags, and low-level data processing.

Precedence determines how operators are grouped; associativity determines how operators of equal precedence are grouped. Java evaluates operands from left to right, except for parts skipped by short-circuiting or conditional branches. Use parentheses and intermediate variables when expressions are complex so code stays readable, verifiable, and less error-prone.

## References

- [Java Language Specification, Java SE 27 — Chapter 15: Expressions](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-15.html)
- [Java Language Specification, Java SE 27 — §4.2 Primitive Types and Values](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-4.html#jls-4.2)
- [Java Language Specification, Java SE 27 — §5.6 Numeric Contexts](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-5.html#jls-5.6)
- [Java SE 27 API — Class Math](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Math.html)
