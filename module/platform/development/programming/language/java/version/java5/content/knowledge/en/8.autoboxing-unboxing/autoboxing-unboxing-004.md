# NullPointerException When Unboxing null Values

## 1. The problem: code compiles but fails at runtime

Since Java 5, **autoboxing** allows Java to automatically convert primitive type values (`int`, `long`, `boolean`, ...) to their corresponding wrapper classes (`Integer`, `Long`, `Boolean`, ...); **unboxing** does the reverse. This mechanism is still used frequently in modern Java, especially when working with generics, collections, APIs returning wrapper classes, or status flags that may lack data.

The danger arises when a wrapper class variable holds **`null`** while an expression requires a primitive value. Java attempts to unbox that variable and throws `NullPointerException` (NPE) **at runtime**.

```java
Integer quantity = null;
int value = quantity; // Biên dịch được; ném NullPointerException khi chạy
```

Semantically, the statement above is equivalent to the call:

```java
int value = quantity.intValue(); // quantity == null nên không thể gọi intValue()
```

This is the core cause: **`null` signifies there is no object, so no primitive value exists to extract**. The compiler does not necessarily know at compile time that the variable will be `null` when the program runs.

> Remember: The primitive type `int` cannot hold `null`; the wrapper class `Integer` can hold `null`. When converting `Integer` to `int`, ensure the object is non-null.

## 2. Where does implicit unboxing occur?

It is not only assigning `Integer` to `int` that causes errors. Any context requiring a primitive value can trigger unboxing.

| Context | Example that can throw NPE | Why? |
| --- | --- | --- |
| Assigning to a primitive type | `int n = boxed;` | Needs `boxed.intValue()`. |
| Arithmetic computation | `int total = boxed + 1;` | The `+` operator requires primitive numeric values. |
| Comparing with a primitive type | `if (boxed > 0)` or `if (boxed == 0)` | Java unboxes `boxed` to compare. |
| Increment/decrement operators | `boxed++;` | Needs the current value to add one, then boxes back. |
| Passing a primitive-typed argument | `consume(boxed);` with `consume(int n)` | Needs to convert `Integer` to `int`. |
| Logical condition | `if (enabled)` with `Boolean enabled` | Needs `enabled.booleanValue()`. |
| Operation using a collection element | `sum += counts.get(key);` | `Map.get` may return `null`. |

For example, the following cases are **independent of one another** and all can throw NPE if the corresponding variable is `null`:

```java
Integer count = null;
Boolean enabled = null;

// int a = count;                // NPE: unboxing khi gán
// int b = count + 10;           // NPE: unboxing trong phép cộng
// boolean c = count > 0;        // NPE: unboxing để so sánh
// count++;                      // NPE: unboxing để tăng
// if (enabled) { /* ... */ }    // NPE: unboxing Boolean
```

**Important distinction:** `boxed == null` is a reference check, does not unbox, and is therefore safe. When both operands have reference type `Integer`, `==` can compare object identity; however, `boxed == 0` has one `int` operand so it causes unboxing. Therefore, do not use `==` to compare *values* between two wrapper classes; consider `equals` or `Objects.equals` depending on your `null` policy.

## 3. Three situations easily missed in real programs

### 3.1. `Map.get()` returns `null`

Generic collections like `Map<String, Integer>` store `Integer` objects rather than `int` directly. When a key is not found, `Map.get()` typically returns `null`; additionally, some implementations like `HashMap` allow a key to be mapped directly to `null`.

```java
Map<String, Integer> stock = new HashMap<>();
stock.put("BOOK", 12);

int books = stock.get("BOOK"); // 12: an toàn với dữ liệu hiện tại
int pens  = stock.get("PEN");  // NPE: khóa "PEN" không tồn tại
```

Even `Map.getOrDefault()` (available since Java 8) does **not automatically replace a `null` value already assigned to a key**:

```java
Map<String, Integer> stock = new HashMap<>();
stock.put("PEN", null);

int pens = stock.getOrDefault("PEN", 0); // Vẫn NPE
```

`getOrDefault` uses the default value when **there is no mapping for the key**, but returns `null` if the key exists with value `null` in `HashMap`. If the data source can contain `null`, that case must be handled before unboxing.

### 3.2. Three-state `Boolean` used like `boolean`

A `Boolean` can be `true`, `false`, or `null`. When placed directly in an `if`, Java needs a `boolean` and thus attempts to unbox.

```java
Boolean approved = null;

// if (approved) {                // NPE
//     sendNotification();
// }
```

If business requirements allow treating `null` as `false`, you can write:

```java
if (Boolean.TRUE.equals(approved)) {
    sendNotification();
}
```

If `null` must be handled separately, check explicitly:

```java
if (approved == null) {
    throw new IllegalStateException("Chưa xác định trạng thái phê duyệt");
}

if (approved) { // An toàn: đã loại trừ null
    sendNotification();
}
```

The expression `approved != null && approved` is also safe because `&&` **stops evaluating** when the left-hand side is `false`. Avoid replacing `&&` with `&`: with boolean operands, `&` always evaluates both sides, which can cause an NPE on the `approved` side.

### 3.3. The ternary operator (`?:`) automatically unboxes

With two branches typed `Integer` and `int`, the numeric ternary operator can determine the result type to be `int`; the selected `Integer` branch will be unboxed.

```java
Integer cached = null;
boolean useCache = true;

Integer result = useCache ? cached : 0; // NPE dù biến nhận là Integer
```

Here, `Integer result` does **not** prevent unboxing in the expression: the `cached` branch is chosen, so Java must convert it to `int` before it can box the result back.

An explicit way to write this when `null` is allowed to be treated as `0`:

```java
Integer cached = null;
int result = cached != null ? cached : 0; // 0, không NPE
```

This expression is safe because it only selects the `cached` branch when it is non-null. If `null` has its own meaning, you should not silently replace it with `0`.

## 4. Choose a `null`-handling policy before unboxing

No single handling approach fits every business case. Decide the meaning of `null` **at the data boundary** (received from API, database, configuration, collection) and apply it consistently.

| Meaning of `null` | Appropriate handling | Example |
| --- | --- | --- |
| Missing data is equivalent to a valid default value | Replace with default value *after* checking `null` | Missing order quantity becomes `0`, if that is a confirmed rule. |
| Missing data is a business error | Check and throw an exception with a clear message | Missing required price rejects calculating the total. |
| Missing data is a distinct valid state | Keep `Integer`/`Boolean` type, or model absence explicitly | An ungraded score differs from a score of `0`. |
| Value guaranteed non-`null` by contract | Validate the precondition at entry; only then unbox | Check the `count` parameter before computing. |

**Approach 1 — Check then set default** when a default is valid:

```java
static int quantityOrZero(Map<String, Integer> quantities, String sku) {
    Integer value = quantities.get(sku);
    return value != null ? value : 0;
}
```

This handles both nonexistent keys and keys with value `null`. However, make sure `0` genuinely represents the missing-quantity situation.

**Approach 2 — Fail early** when data is required:

```java
static int requiredQuantity(Map<String, Integer> quantities, String sku) {
    Integer value = quantities.get(sku);
    if (value == null) {
        throw new IllegalArgumentException("Thiếu số lượng cho mã hàng: " + sku);
    }
    return value; // Unboxing chỉ xảy ra sau khi kiểm tra
}
```

In modern Java, you can use `Objects.requireNonNull(value, "quantity must not be null")` to clearly signal a contract that forbids `null`. This method intentionally throws NPE with the chosen message; it does **not** supply a fallback value.

**Approach 3 — Preserve the absent state** if distinction is needed:

```java
static Integer findRating(Map<String, Integer> ratings, String userId) {
    return ratings.get(userId); // Caller xử lý trạng thái không có kết quả
}
```

When designing new APIs, `OptionalInt` (Java 8+) can represent a potentially absent `int` value. It is not necessary to wrap every field or parameter in `OptionalInt`; choose the type that accurately reflects the API contract.

## 5. Complete example: handling data from collections

The example below runs on modern Java and simultaneously illustrates unboxing of `Integer`, `Boolean`, and missing-data handling policies:

```java
import java.util.HashMap;
import java.util.Map;

public class NullUnboxingDemo {
    static int quantityOrZero(Map<String, Integer> quantities, String sku) {
        Integer value = quantities.get(sku);
        return value == null ? 0 : value;
    }

    static boolean shouldShip(Boolean approved) {
        return Boolean.TRUE.equals(approved); // null được xem là false
    }

    static int requiredPrice(Map<String, Integer> prices, String sku) {
        Integer value = prices.get(sku);
        if (value == null) {
            throw new IllegalArgumentException("Thiếu đơn giá cho: " + sku);
        }
        return value;
    }

    public static void main(String[] args) {
        Map<String, Integer> quantities = new HashMap<>();
        quantities.put("A", 3);
        quantities.put("B", null);

        System.out.println(quantityOrZero(quantities, "A")); // 3
        System.out.println(quantityOrZero(quantities, "B")); // 0
        System.out.println(quantityOrZero(quantities, "C")); // 0

        Boolean approved = null;
        System.out.println(shouldShip(approved)); // false

        Map<String, Integer> prices = new HashMap<>();
        prices.put("A", 150);
        System.out.println(requiredPrice(prices, "A")); // 150

        // requiredPrice(prices, "B");
        // Ném IllegalArgumentException có thông điệp chủ động.
    }
}
```

The example methods use different policies because **the data has different meanings**: missing quantity defaults to `0`, missing approval status is treated as unapproved, while missing unit price is an error. In real systems, these rules must be aligned with business requirements.

## 6. How to investigate an unboxing-related NPE

When encountering a `NullPointerException` on a line that looks like it only has arithmetic or a condition:

1. **Find the wrapper variable:** `Integer`, `Long`, `Double`, `Boolean`, `Character`... or the result of `Map.get()`, or a method returning a wrapper class.
2. **Identify where a primitive type is needed:** assignment, arithmetic operation, comparison, `if`, method taking a primitive parameter, or `?:` expression.
3. **Trace the source of `null`:** missing key, mapping with value `null`, unassigned default value, unset field from an API, or a lookup result that can be absent.
4. **Define the meaning of `null`:** default value, required-field error, or state to preserve; fix it right at the data boundary.
5. **Add tests for each state:** valid value, `null`, missing key, and (if applicable) actual `0`/`false` values. They can carry different meanings.

A common mistake is trying to wrap the whole computation in `try/catch (NullPointerException)` and defaulting to `0`. This easily hides bad data and masks NPEs from other causes. Checking `null` directly where data enters the program makes code easier to read and verify.

## 7. Self-check understanding

Consider the independent code snippets below:

```java
Integer a = null;
Integer b = null;
boolean x = (a == null);      // A
boolean y = (a == b);         // B
// boolean z = (a == 0);      // C

Boolean flag = null;
boolean p = Boolean.TRUE.equals(flag); // D
boolean q = flag != null && flag;      // E

Integer count = null;
int n = count != null ? count : 0;     // F
```

| Expression | Result | Explanation |
| --- | --- | --- |
| A | `true` | Reference comparison with `null`, no unboxing. |
| B | `true` | Both references are `null`, so equal under `==`; no unboxing. |
| C (if uncommented) | Throws NPE | Comparing `Integer` with `int` causes unboxing. |
| D | `false` | `Boolean.TRUE.equals(null)` is safe. |
| E | `false` | `&&` does not evaluate right-hand side when `flag == null`. |
| F | `0` | Only unboxes the `count` branch after non-`null` check. |

**Practice exercise:** Write a method to sum quantities from a `Map<String, Integer>` where missing keys are treated as `0`, but keys with a `null` value must report an error. Hint: use `containsKey` to distinguish **a key that does not exist** from **a key that exists and has value `null`**, before converting the value to `int`.

## 8. Key takeaways

- Java automatically unboxes wrappers when the context requires a primitive type; unboxing `null` throws `NullPointerException` at runtime.
- `if (nullableBoolean)`, arithmetic with `Integer`, `Map.get()`, and `?:` mixing `Integer`/`int` are places easily overlooked.
- Check for `null` **before** unboxing. For nullable flags, `Boolean.TRUE.equals(flag)` is safe when `null` is understood as `false`.
- Do not assume missing data equals `0` or `false` if business logic needs to distinguish them; establish an explicit policy right at the input.
