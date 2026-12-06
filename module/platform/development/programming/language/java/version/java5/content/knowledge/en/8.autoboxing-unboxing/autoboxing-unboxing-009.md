# Type Conversion in Ternary Conditional Expressions

## 1. Why is this topic important?

The ternary conditional operator `? :` selects one of two values based on a `boolean` condition. However, in Java, the result of the expression **does not simply have the type of the branch chosen at runtime**. The compiler must determine the type of **the entire expression** from both branches before knowing which branch will execute. That process can entail:

- **Boxing**: converting from a primitive type to a wrapper class, e.g. `int` → `Integer`.
- **Unboxing**: converting from a wrapper class to a primitive type, e.g. `Integer` → `int`.
- **Numeric promotion**: converting numbers to a common type, e.g. `int` and `long` → `long`.
- **Target-typed conversion**: in certain reference expressions, the type of the receiving variable or method parameter affects how type checking works.

The boxing/unboxing rules introduced in Java 5 are still used in modern Java, especially when working with `Integer`, `Long`, `Boolean`, nullable data, collections, APIs returning wrappers, and code with multiple conditional branches. Understanding these rules helps avoid `NullPointerException` (NPE), unexpected result types, and compilation errors.

**After this lesson, you should be able to:** determine the type of a `condition ? a : b` expression, predict where boxing/unboxing occurs, explain why a branch containing `null` can crash the program, and write safe value selections when optional data is present.

## 2. Syntax, execution order, and type-determination steps

```java
ResultType result = condition ? valueWhenTrue : valueWhenFalse;
```

1. `condition` must have type `boolean` or `Boolean`. If it is `Boolean`, Java unboxes it to evaluate the condition; `condition == null` will cause an NPE.
2. The compiler uses **the types of both `valueWhenTrue` and `valueWhenFalse`** to determine the type of the `?:` expression according to the rules in the sections below.
3. At runtime, Java **evaluates only the chosen branch**, then converts that branch's value to the determined type if needed. The other branch does not run.
4. If the value is assigned to a variable or passed to a method, **an additional conversion** may occur according to the target type.

```java
boolean chooseFirst = true;
Integer missing = null;

int value = chooseFirst ? 42 : missing; // 42: nhánh missing không chạy
// Nếu chooseFirst = false, việc unbox missing thành int gây NPE.
```

Both branches are **type-analyzed at compile time**, whereas only one branch is **evaluated for its value at runtime**. Do not confuse these two phases.

> Key principle: **the declared type of the receiving variable does not by itself turn a numeric ternary expression into a wrapper type**. For example, `Integer answer = flag ? boxed : 0;` still has a ternary expression of type `int`, and only afterwards boxes to assign into `Integer`.

## 3. Three categories of conditional expressions

According to the [Java Language Specification (JLS), Section 15.25](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.25), there are three categories: **boolean conditional**, **numeric conditional**, and **reference conditional**. The expression category is determined first, and then the corresponding typing rules apply.

### 3.1. Both branches are `boolean` or `Boolean`

If **both branches are `Boolean`**, the expression has type `Boolean`. All remaining boolean cases (for instance `boolean` combined with `Boolean`) have the primitive type `boolean`.

```java
boolean flag = true;
Boolean uncertain = null;

Boolean a = flag ? Boolean.TRUE : uncertain; // Kiểu biểu thức: Boolean
boolean b = flag ? true : uncertain;         // Kiểu biểu thức: boolean
```

In the example, `a` receives `Boolean.TRUE`, `b` receives `true`. If `flag` is `false`, the expression producing `b` will attempt to unbox `uncertain`, which is `null`, and throw NPE. For `a`, the `uncertain` branch keeps the `null` reference as-is if chosen, because both branches are `Boolean`; only when `a` is later used where `boolean` is required is there a risk of NPE.

In particular, the condition itself can also be a wrapper:

```java
Boolean enabled = null;
// int port = enabled ? 8080 : 9090; // NPE: unbox ngay tại điều kiện

int port = Boolean.TRUE.equals(enabled) ? 8080 : 9090; // 9090, an toàn với null
```

`Boolean.TRUE.equals(enabled)` returns `true` only when `enabled` is `Boolean.TRUE`. This idiom is appropriate when the business convention treats `null` as `false`; if `null` has its own meaning, handle it explicitly.

### 3.2. Both branches are numeric expressions: numeric primitives and wrappers

When both branches are numeric expressions (including `Byte`, `Short`, `Character`, `Integer`, `Long`, `Float`, `Double`), the entire `?:` is a **numeric conditional expression**. The result type is determined by dedicated rules, often involving unboxing and numeric promotion. This is a common source of surprises.

Rules to remember, in order of application:

1. **Same type:** the result keeps that type. `Integer`/`Integer` yields `Integer`; `long`/`long` yields `long`.
2. **Primitive and corresponding wrapper:** the result is **the primitive type**. `int`/`Integer` yields `int`, `long`/`Long` yields `long`.
3. **`byte`/`Byte` combined with `short`/`Short`:** the result is `short`.
4. **Exception for `int` constants:** if one branch is `byte`, `short`, `char` (or the corresponding wrapper), and the other branch is a **constant expression** of type `int` whose value falls within the representable range of the smaller type, the result can keep the smaller **primitive** type. If the constant does not fit, ordinary numeric promotion applies.
5. **All other numeric cases:** use numeric promotion. For example, `int` with `long` → `long`; `Integer` with `Double` → `double` after unboxing.

| Two branches of `?:` | Type of the `?:` expression | Point to note |
| --- | --- | --- |
| `int` and `Integer` | `int` | The `Integer` branch must unbox if chosen |
| `Integer` and `Integer` | `Integer` | Can hold `null` value |
| `boolean` and `Boolean` | `boolean` | The `Boolean` branch can cause NPE |
| `Boolean` and `Boolean` | `Boolean` | Preserves reference, including `null` |
| `int` and `long` | `long` | The `int` branch is widened to `long` |
| `Integer` and `Long` | `long` | Unboxes both types along the numeric path |
| `byte` and `int` constant `100` | `byte` | `100` is within the `byte` range |
| `byte` and `int` constant `200` | `int` | `200` is outside the `byte` range |
| `Byte` and `int` constant `10` | `byte` | May require unboxing `Byte` |
| `byte` and `short` | `short` | Special rule for the two small types |

Example analyzing type promotion:

```java
boolean flag = true;
Integer quantity = Integer.valueOf(12);
Long total = Long.valueOf(30L);

int x = flag ? quantity : 0;      // int: Integer → int khi flag = true
long y = flag ? quantity : total; // long: unbox, rồi nâng int → long nếu cần
double z = flag ? 1 : 2.5;        // double: nhánh 1 thành 1.0
```

On line `y`, declaring the variable as `long` matches the expression type already determined to be `long`. If `quantity` is replaced with `null` and that branch is selected, NPE occurs when unboxing; assigning the result to `Long`, `Number`, or `Object` does not prevent this error either.

**`int` constant exception and the pitfall between constants and variables:**

```java
boolean flag = true;
byte small = 7;
int ordinary = 100;

byte a = flag ? small : 100; // Hợp lệ: biểu thức có kiểu byte
int b = flag ? small : ordinary; // Biểu thức có kiểu int, dù ordinary == 100

// byte c = flag ? small : ordinary;
// Lỗi biên dịch: biểu thức int không tự thu hẹp về byte.

int d = flag ? small : 200; // int: 200 vượt miền byte
```

`ordinary` is a variable, not a **constant expression** of type `int`; therefore the constant expression exception does not apply. `final int constant = 100;` with a constant-expression initializer can satisfy this condition.

### 3.3. Reference branch not belonging to the two groups above

If it is neither a boolean conditional nor a numeric conditional, it is a **reference conditional expression**. Common cases are `null`, `String`, any arbitrary object, or a numeric branch combined with a non-numeric branch.

```java
boolean flag = true;

Integer nullable = flag ? null : 5;            // Có thể nhận null
String label = flag ? "active" : null;          // Kiểu String
Object mixed = flag ? Integer.valueOf(5) : "x"; // Giữ Integer hoặc String
```

`nullable` in the example above can receive `null` without throwing NPE because the `null` branch is paired with an `int` branch in a **reference** expression compatible with target type `Integer` (with boxing when needed), without forming a numeric `int`/`Integer` pair forcing unboxing.

In modern Java, a reference conditional expression can be a **poly expression** when located in an assignment or method call argument: both branches are checked against the **target type**. Outside those contexts, it is a **standalone expression** and the type is inferred from the branches, via common reference type rules (`lub`, least upper bound) when needed. Target typing for reference conditionals was improved in Java 8 and continues to apply; do not apply this rule to numeric conditionals.

```java
import java.util.Collections;
import java.util.List;

// Trong ngữ cảnh Java 8 trở lên:
List<String> names = flag
    ? Collections.emptyList()
    : Collections.singletonList("Lan");
```

Here, the target type `List<String>` helps infer the element type for both branches. Distinguish the foundational boxing/unboxing knowledge introduced in Java 5 from reference type inference mechanisms developed in later Java versions.

## 4. Situations likely to cause `NullPointerException`

### Case A: Assigning to `Integer` still unboxes first

```java
boolean useRemote = true;
Integer remoteCount = null;

// Integer count = useRemote ? remoteCount : 0;
// NPE nếu useRemote == true.
```

Analyze in exact order:

1. `remoteCount` has type `Integer`; `0` has type `int`.
2. Because these are two numeric expressions and a wrapper/primitive pair, the type of `?:` is **`int`**.
3. When `useRemote == true`, Java selects `remoteCount` and **unboxes `null` to `int`**, causing NPE.
4. The boxing step from `int` back to `Integer` for assignment **never gets a chance to run**.

If you want to preserve absence as `null`, keep both branches in reference semantics:

```java
Integer count = useRemote ? remoteCount : null; // Có thể nhận null, không unbox
```

If `null` means using a default value, handle the intent explicitly:

```java
int count = useRemote && remoteCount != null
        ? remoteCount.intValue()
        : 0;
```

### Case B: `null` literal and `(Integer) null` differ

```java
boolean chooseNull = true;

Integer safeNullable = chooseNull ? null : 5;           // null, hợp lệ
// Integer throwsNpe = chooseNull ? (Integer) null : 5; // NPE
```

The `null` literal does not have type `Integer`; the first expression belongs to the reference group. Conversely, the cast `(Integer) null` has type `Integer`, which combined with `5` (`int`) creates **a numeric expression of type `int`**. When the first branch is selected, the JVM attempts to unbox `null` and throws NPE. Adding a cast to "clarify the type" can **completely change the semantics**.

### Case C: Two different wrapper types cause the result to become a third wrapper

```java
boolean chooseInteger = true;

Object value = chooseInteger
        ? Integer.valueOf(7)
        : Long.valueOf(8L);

System.out.println(value.getClass().getSimpleName()); // Long
System.out.println(value);                            // 7
```

`Integer` and `Long` are two numeric operands, so Java unboxes and promotes them to `long`. Because the target variable is `Object`, the `long` value is boxed into `Long`. Even when the `Integer` branch is chosen, the result stored in `Object` is still **`Long`**. You should not rely on the runtime class of the original branch to predict the runtime class of the result.

Contrast this with the case where one branch is a string:

```java
Object result = chooseInteger
        ? Integer.valueOf(7)
        : "không có số";

System.out.println(result.getClass().getSimpleName()); // Integer
```

Here it is a **reference** expression, so when the numeric branch is chosen, the `Integer` object is preserved.

### Case D: Unboxing at the condition, even when both branches are safe

```java
Boolean isPremium = null;

// int fee = isPremium ? 0 : 100; // NPE ở chính isPremium
int fee = Boolean.TRUE.equals(isPremium) ? 0 : 100;
```

Do not only check `null` for the two value branches; also check the condition if it is a nullable `Boolean`.

## 5. Complete runnable example

The following snippet uses only common syntax and APIs, avoids unnecessary wrapper constructors, and illustrates the key conversion paths. Each comment explains the expected output.

```java
public final class ConditionalConversionDemo {
    public static void main(String[] args) {
        boolean chooseFirst = true;

        Integer missing = null;
        Integer nullable = chooseFirst ? null : 5;
        System.out.println(nullable == null); // true

        int lazy = chooseFirst ? 42 : missing;
        System.out.println(lazy); // 42; không động đến missing

        Integer boxed = Integer.valueOf(7);
        int primitive = chooseFirst ? boxed : 0;
        System.out.println(primitive); // 7

        Object promoted = chooseFirst
                ? Integer.valueOf(7)
                : Long.valueOf(9L);
        System.out.println(promoted.getClass().getSimpleName()); // Long
        System.out.println(promoted); // 7

        Boolean unknown = null;
        boolean enabled = Boolean.TRUE.equals(unknown);
        System.out.println(enabled ? "on" : "off"); // off

        byte small = 4;
        byte narrowed = chooseFirst ? small : 100;
        System.out.println(narrowed); // 4
    }
}
```

Save as `ConditionalConversionDemo.java`, compile with `javac ConditionalConversionDemo.java`, and run `java ConditionalConversionDemo` in an appropriate Java environment. To observe the NPE yourself, you can change `chooseFirst` to `false` on the line computing `lazy`; then `missing` is selected and unboxed. **Only make this change when deliberately testing the error.**

## 6. How to quickly read a `?:` expression during code review

When encountering an expression with `Integer`, `Long`, `Boolean`, or `null`, answer sequentially:

1. **What is the condition type?** If it is `Boolean`, is it guaranteed non-`null`?
2. **Which category do the two branches belong to?** Both boolean, both numeric (including numeric wrappers), or reference category?
3. **What is the type of `?:` itself?** Apply the type table and small-constant cases. Do not look at the left-hand variable type and guess.
4. **Does the chosen branch have to unbox?** If so, can the wrapper be `null`?
5. **Is there a subsequent conversion during assignment/argument passing?** For example `long` → `Long` → `Object`, or `Boolean` → `boolean`.
6. **Should an explicit `if` be written instead?** With multiple branches, nullability, and business logic, a few lines of `if` often show readers the exact place where `null` is handled.

Practical example: a service receives an optional request limit from configuration. `null` means no custom limit is supplied and the default must be used:

```java
public static int resolveLimit(Boolean overrideEnabled,
                               Integer configuredLimit,
                               int defaultLimit) {
    if (!Boolean.TRUE.equals(overrideEnabled)) {
        return defaultLimit;
    }
    if (configuredLimit == null) {
        return defaultLimit;
    }
    return configuredLimit.intValue();
}
```

Writing it this way makes the `null` convention clear right in the code. If the goal is to preserve the absent value to pass onward into an API using wrappers, return `Integer` and keep `null` in the reference branch instead of unboxing early.

## 7. Misconceptions to avoid

| Misconception | Reality |
| --- | --- |
| "Choosing the `Integer` branch means the result is always `Integer`." | If the other branch is `int`, the numeric expression has type `int`. |
| "The receiving variable is `Object`, so it cannot unbox." | The numeric expression is processed first; `Integer`/`Long` can become `long` and then box to `Long`. |
| "The other branch does not run, so it has no effect." | It is not evaluated at runtime, but its type still affects the expression's type at compile time. |
| "`null` is always safe because `?:` only picks one branch." | `null` causes NPE if unboxing occurs at the condition, the chosen branch, or the subsequent assignment. |
| "Casting `(Integer) null` is equivalent to `null`." | The cast can turn a reference expression into a numeric expression and trigger unboxing. |
| "Two numbers with small values always yield a small type." | The small-type exception only applies to `int` constant expressions meeting the rule; ordinary `int` variables do not qualify. |

You do not need to avoid the `?:` operator altogether: it is suited for simple choices with clearly typed branches and no unexpected nullable values. With nullable data, error handling, or multiple type conversions, prioritize expressing intent clearly over reducing line count.

## 8. Self-check understanding

Predict **the expression type**, **the value**, and **the possibility of NPE** before viewing the solutions:

```java
boolean yes = true;
Integer maybe = null;

// A
Integer a = yes ? null : 10;

// B
// Integer b = yes ? maybe : 10;

// C
Object c = yes ? Integer.valueOf(1) : Double.valueOf(2.0);

// D
boolean d = yes ? true : Boolean.FALSE;

// E
byte k = 10;
byte e = yes ? k : 100;
```

**Solutions:**

- **A:** reference conditional, compatible with `Integer`; `a == null`, no NPE in assignment.
- **B:** numeric conditional of type `int` due to combining `Integer` with `int`; if run, will NPE when selecting `maybe == null`, even though the receiving variable is `Integer`.
- **C:** numeric conditional of type `double` due to unboxing and numeric promotion; when assigned to `Object`, boxed to `Double`, value `1.0`.
- **D:** boolean conditional of type `boolean`; result `true`. The `Boolean.FALSE` branch only needs unboxing if selected.
- **E:** numeric conditional of type `byte` because constant `100` is within the `byte` range; result `10`.

## 9. Standard reference documentation

- [JLS §15.25 — Conditional Operator `? :`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.25): classification rules for boolean, numeric, reference expressions; type determination table and evaluation order.
- [JLS §5.1.7 — Boxing Conversion](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.7): rules for converting primitives to wrappers.
- [JLS §5.1.8 — Unboxing Conversion](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.8): rules for unboxing wrappers, including NPE when the reference is `null`.
- [JLS §5.6 — Numeric Contexts](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.6): numeric promotion rules.

The links above use the Java SE 25 JLS to reference a stable edition of the specification. The core content describes Java behavior that still applies, even when programming with newer JDKs.
