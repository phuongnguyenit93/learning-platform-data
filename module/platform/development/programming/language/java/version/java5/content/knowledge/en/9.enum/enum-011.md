# Using Enums in switch Statements

## 1. The Problem and Core Idea

`enum` represents a finite, named, strongly typed set of values. With statuses such as `NEW`, `PAID`, `SHIPPED`, or `CANCELLED`, a `switch` statement lets you select the matching handling branch without chaining many `if/else` conditions.

Since **Java 5**, `switch` has directly supported arguments of type `enum`. This remains a useful foundation in modern Java. Starting in **Java 14**, `switch` expressions and `->` branch syntax were officially standardized, making mapping an enum to a result concise and reducing fall-through bugs.

This lesson belongs to the **Enum** chapter, within the scope of the **JAVA_VERSION_JAVA5** foundation: it focuses on ways of using enums with `switch` that apply today, while also showing how to read legacy syntax when maintaining Java code.

Example of an order status set:

```java
enum OrderStatus {
    NEW,
    PAID,
    SHIPPED,
    DELIVERED,
    CANCELLED
}
```

Each value, such as `OrderStatus.PAID`, is an enum constant of type `OrderStatus`. Variables of this type only accept the enum's constants (or `null` if unchecked), reducing errors from misspelled strings like `"payed"` or `"shiped"`.

## 2. Writing switch with Enums Since Java 5

The traditional syntax uses a colon `:` and typically ends each branch with `break`:

```java
static String describeTraditional(OrderStatus status) {
    String description;

    switch (status) {
        case NEW:
            description = "Đơn mới tạo";
            break;
        case PAID:
            description = "Đã thanh toán";
            break;
        case SHIPPED:
            description = "Đang vận chuyển";
            break;
        case DELIVERED:
            description = "Đã giao";
            break;
        case CANCELLED:
            description = "Đã hủy";
            break;
        default:
            throw new IllegalStateException("Trạng thái không hỗ trợ: " + status);
    }

    return description;
}
```

In `switch (status)`, the expression has type `OrderStatus`. In `case` labels, you only write the **constant name** such as `case PAID:`, not `OrderStatus.PAID`. This style is compatible with enum switch syntax available since Java 5.

Three points should be distinguished:

- `break` exits the `switch`, preventing execution from continuing into the branch body below.
- If a branch does not end with `break`, `return`, or `throw`, execution can **fall through** into the next branch, even when the next `case` label does not match.
- `default` is the fallback branch when no label matches; for an ordinary `switch statement`, Java does not require `default` or listing every enum constant.

### Grouping Multiple Statuses in Traditional switch

Several statuses can share the same behavior:

```java
static boolean isFinishedTraditional(OrderStatus status) {
    switch (status) {
        case DELIVERED:
        case CANCELLED:
            return true;
        case NEW:
        case PAID:
        case SHIPPED:
            return false;
        default:
            throw new IllegalStateException("Trạng thái không hỗ trợ: " + status);
    }
}
```

Here `case DELIVERED:` and `case CANCELLED:` intentionally lead together to `return true`. That is an intentional fall-through, yet merely forgetting a `break` while editing code can introduce subtle business bugs.

## 3. Modern switch Syntax: Arrows and Expressions

Modern Java supports two enhancements usable with enums:

| Feature | `switch statement` using `case ...:` | `switch` with `case ... ->` | `switch expression` |
| --- | --- | --- | --- |
| Purpose | Execute one or more statements | Execute a branch with clear syntax | **Produce a value** |
| Direct return value | No | No, if used as a statement | Yes, can be assigned or returned via `return` |
| Implicit fall-through | Possible | No | With `->` branches, no |
| Exhaustive enum branch checking | Not required for ordinary switch statements | Not required if still an ordinary statement | **Requires covering all cases** |
| Current use case | Reading/maintaining legacy code | Actions with side effects | Mapping an enum to a value |

**The `->` syntax and `switch expression` became standard features in Java 14.** When a project still targets a lower language level, choose syntax supported by that compiler version.

### 3.1. Switch Statement with `->` Branches

```java
static void handle(OrderStatus status) {
    switch (status) {
        case NEW -> System.out.println("Đợi khách thanh toán");
        case PAID -> System.out.println("Chuẩn bị giao hàng");
        case SHIPPED -> System.out.println("Theo dõi vận chuyển");
        case DELIVERED, CANCELLED -> System.out.println("Đơn đã kết thúc");
    }
}
```

Arrow `->` branches **do not fall through**, so `break` is unnecessary. Multiple constants can be listed after a single `case`, separated by commas. This structure fits when each status needs to log, invoke a service, or perform an action without producing a result value.

### 3.2. Switch Expression When Returning a Value

```java
static String label(OrderStatus status) {
    return switch (status) {
        case NEW -> "Mới tạo";
        case PAID -> "Đã thanh toán";
        case SHIPPED -> "Đang giao";
        case DELIVERED -> "Đã hoàn thành";
        case CANCELLED -> "Đã hủy";
    };
}
```

`switch` is used as **an expression** right after `return`. Each branch produces a `String`. The semicolon after `}` terminates the `return` statement containing the `switch` expression.

Because all five values of `OrderStatus` are listed, the example needs no `default`. When a new enum constant is added and recompiled, the compiler forces updating the `switch expression` to cover all statuses again, helping catch missing logic.

### 3.3. Multiple Statements in a Branch and the `yield` Keyword

When a branch of a `switch expression` needs multiple steps, use a `{ ... }` block and `yield` to supply the value for the expression:

```java
static String nextStep(OrderStatus status) {
    return switch (status) {
        case NEW -> "Thanh toán";
        case PAID -> {
            String task = "Đóng gói";
            yield task + " và bàn giao vận chuyển";
        }
        case SHIPPED -> "Theo dõi giao hàng";
        case DELIVERED, CANCELLED -> "Không còn bước xử lý";
    };
}
```

`yield` returns **the value for the switch expression**, whereas `return` would return from the enclosing method. Do not use `break` to return a value in a `switch expression`.

## 4. Complete Java Program

The following example uses syntax standardized since Java 14 and requires only the standard library. Save it as `EnumSwitchDemo.java`:

```java
import java.util.Objects;

public class EnumSwitchDemo {
    enum OrderStatus {
        NEW, PAID, SHIPPED, DELIVERED, CANCELLED
    }

    static String displayName(OrderStatus status) {
        Objects.requireNonNull(status, "status");

        return switch (status) {
            case NEW -> "Mới tạo";
            case PAID -> "Đã thanh toán";
            case SHIPPED -> "Đang giao";
            case DELIVERED -> "Đã giao thành công";
            case CANCELLED -> "Đã hủy";
        };
    }

    static boolean canCancel(OrderStatus status) {
        Objects.requireNonNull(status, "status");

        return switch (status) {
            case NEW, PAID -> true;
            case SHIPPED, DELIVERED, CANCELLED -> false;
        };
    }

    static void process(OrderStatus status) {
        Objects.requireNonNull(status, "status");

        switch (status) {
            case NEW -> System.out.println("Đợi thanh toán");
            case PAID -> System.out.println("Chuẩn bị giao hàng");
            case SHIPPED -> System.out.println("Theo dõi vận chuyển");
            case DELIVERED, CANCELLED ->
                System.out.println("Đơn không còn xử lý");
        }
    }

    public static void main(String[] args) {
        OrderStatus status = OrderStatus.PAID;
        System.out.println(displayName(status));
        System.out.println(canCancel(status));
        process(status);
    }
}
```

Compile and run with JDK 14 or later:

```bash
javac EnumSwitchDemo.java
java EnumSwitchDemo
```

Output:

```text
Đã thanh toán
true
Chuẩn bị giao hàng
```

Analysis:

1. `status` has static type `OrderStatus` and value `PAID`, so each `switch` runs only the `PAID` branch.
2. `displayName` uses a `switch expression` to map the enum to a display string.
3. `canCancel` uses a `switch` expression to return a `boolean` and groups statuses sharing the same policy.
4. `process` uses a `switch statement` with `->` branches to perform console printing.
5. `Objects.requireNonNull` enforces input preconditions at the API boundary: if `status == null`, the method fails immediately with a message indicating the invalid argument.

In real applications, `canCancel` also depends on user permissions or business policies. This example illustrates state-based branching, not a complete model for every order system.

## 5. Exhaustiveness: What Happens When a Branch Is Missing?

Suppose `OrderStatus` initially contains `NEW`, `PAID`, `SHIPPED`, `DELIVERED`, and `CANCELLED`. Later the system adds `REFUNDED`.

With a `switch expression` that has no `default`, recompiling this snippet reports an error because not all constants are covered:

```java
// Giả sử enum đã có thêm REFUNDED.
static String label(OrderStatus status) {
    return switch (status) {
        case NEW -> "Mới tạo";
        case PAID -> "Đã thanh toán";
        case SHIPPED -> "Đang giao";
        case DELIVERED -> "Đã hoàn thành";
        case CANCELLED -> "Đã hủy";
        // Thiếu REFUNDED -> lỗi biên dịch về tính đầy đủ.
    };
}
```

Conversely, an ordinary `switch statement` may still compile when omitting `REFUNDED`; without a `default`, a call with this status may execute no branch at all. That is especially dangerous in business logic where every status must be handled.

There are two design directions:

- **Enum owned by the application where every status must be handled:** prefer a `switch expression` listing all constants explicitly and omitting `default`. Adding a status produces a compile-time error signal upon recompilation.
- **Enum from an external library or needing an explicit fallback policy:** consider `default -> throw new IllegalStateException("Chưa hỗ trợ: " + status)`. This fails explicitly upon encountering an unhandled value, though because `default` covers new cases, **the compiler will not remind you to update branches** when the enum grows.

In environments with asynchronous dependency updates, a new enum value can also appear at runtime without the application code having been recompiled. Therefore, integration tests and version management remain necessary even with compile-time exhaustiveness checks.

## 6. Error-Prone Cases

### 6.1. `null` Is Not an Enum Constant

`null` is not a constant of `OrderStatus`. In a traditional `switch`, when the argument is `null`, Java throws `NullPointerException`; the `default` branch is **not** a branch for `null`.

```java
OrderStatus status = null;

// switch (status) {
//     case NEW -> System.out.println("Mới");
//     default -> System.out.println("Khác");
// }
// Trong switch thông thường không có case null, lời gọi trên ném
// NullPointerException trước khi chạy một nhánh nào.
```

If `null` is invalid data, check the input with `Objects.requireNonNull(status, "status")`. If `null` is a valid business signal, handle it with `if (status == null)` before the `switch`.

Since Java 21, `case null -> ...` syntax is supported in `switch` in modern Java. Only use this syntax when the project targets the corresponding language level and genuinely has a `null`-handling policy; it is unnecessary for code meant to stay compatible from Java 14.

### 6.2. Do Not Rely on `ordinal()`

`switch (enum)` works on **enum constant names defined in source code**, without requiring developers to convert enums to indices. Avoid the following:

```java
// Không nên:
switch (status.ordinal()) {
    case 0 -> System.out.println("Mới");
    case 1 -> System.out.println("Đã thanh toán");
    default -> System.out.println("Khác");
}
```

`ordinal()` depends on the **declaration order** of constants. Inserting or reordering enum constants changes the meaning of `0`, `1`, ... and breaks the result. Branch directly using `switch (status)` and `case NEW`, `case PAID`.

If data needs long-term storage or API exchange, do not use enum ordinal numbers as identifiers. When stability with external data is required, declare a separate business code for each constant.

### 6.3. Do Not Compare Enum Names as Strings

`switch` on an enum accepts the `OrderStatus` type. There is no need to call `status.name()` or `status.toString()` to branch:

```java
// Ưu tiên:
switch (status) {
    case PAID -> System.out.println("Đã thu tiền");
    default -> System.out.println("Trạng thái khác");
}

// Tránh chuyển sang String chỉ để quyết định nhánh:
// switch (status.name()) { ... }
```

Branching directly on the enum lets the compiler validate constant names and catch typos or renamed constants. With `String`, those names are just character data without the same level of type checking.

### 6.4. `switch` Does Not Replace State Transition Validation

An enum typically describes **states**, whereas whether a transition is valid may depend on the prior state, access permissions, and system conditions. You can express preconditions explicitly:

```java
static OrderStatus markPaid(OrderStatus current) {
    Objects.requireNonNull(current, "current");

    return switch (current) {
        case NEW -> OrderStatus.PAID;
        case PAID, SHIPPED, DELIVERED, CANCELLED ->
            throw new IllegalStateException("Không thể thanh toán khi trạng thái là " + current);
    };
}
```

This example uses `Objects` from `java.util` as in the complete program. For more complex business flows, design controlled state transition rules with dedicated tests; a `switch` merely expresses a decision and does not automatically guarantee transactions or data consistency.

## 7. When Should You Use switch vs. Putting Behavior in the Enum?

`switch (enum)` fits when **a function needs to decide based on a fixed set of states**, such as mapping a status to a display label, color code, priority level, control branch, or next action.

| Situation | Suitable Approach | Reason |
| --- | --- | --- |
| Mapping a state to a result | `switch expression` | Concise, clear result type, exhaustive constant check |
| Executing an action by state | `->`-style `switch statement` | No fall-through, easy to follow control flow |
| Reading code written since Java 5 | `case ...:` with `break` | Accurately understand execution flow and fall-through |
| The same behavior always belongs to the enum itself | Consider fields/methods inside the enum | Avoids repeating the same `switch` rule in many places |
| Many context-dependent conditions | Consider extracting business rules into separate classes/methods | Keeps conditions clear, easy to test and maintain |

For example, if every `OrderStatus` value always has one fixed label, you can store the label inside the enum. But if multiple screens need different labels, a context-specific mapping function using a `switch expression` remains a clear choice.

**Do not build giant `switch` blocks** that simultaneously authorize permissions, mutate databases, make network calls, send notifications, and log inside a single branch. Move the actual work into well-named functions so the `switch` clearly expresses the core decision.

## 8. Self-Check Exercise

Given the enum and two methods:

```java
enum Priority {
    LOW, MEDIUM, HIGH, CRITICAL
}

static int retryLimit(Priority priority) {
    return switch (priority) {
        case LOW, MEDIUM -> 3;
        case HIGH -> 1;
        case CRITICAL -> 0;
    };
}

static void notify(Priority priority) {
    switch (priority) {
        case CRITICAL -> System.out.println("Gọi trực");
        case HIGH -> System.out.println("Thông báo gấp");
        case MEDIUM, LOW -> System.out.println("Theo dõi");
    }
}
```

Answer on your own:

1. What does `retryLimit(Priority.MEDIUM)` return? Why does the `LOW, MEDIUM` branch not need `break`?
2. What does `notify(Priority.CRITICAL)` print? Does this method have a return value?
3. If `BLOCKER` is added to `Priority`, which method causes a compile error due to a missing branch? What is the right update?
4. Why does replacing `switch (priority)` with `switch (priority.ordinal())` make the code harder to maintain?

**Answers:**

1. Returns `3`. Arrow `->` branches have no fall-through.
2. Prints `Gọi trực`. `notify` returns `void` and uses a `switch statement`.
3. `retryLimit` is missing a case in its `switch expression`, so recompiling reports an error. Add `case BLOCKER -> ...` after determining the retry policy. `notify` is an ordinary `switch statement` so it might not fail compilation, yet its behavior should also be updated.
4. `ordinal()` couples logic to declaration order. Adding or reordering constants gives the numbers different meanings, whereas `case HIGH` and `case LOW` directly express intent and are checked by the compiler.

## 9. References

- [JLS, Chapter 14 — The switch Statement](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.11): syntax and semantics of the `switch` statement.
- [JLS, Chapter 15 — Switch Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.28): `switch` expressions and exhaustiveness conditions.
- [OpenJDK JEP 361 — Switch Expressions](https://openjdk.org/jeps/361): feature standardized in Java 14.
- [OpenJDK JEP 441 — Pattern Matching for switch](https://openjdk.org/jeps/441): Java 21 update, including handling `null` in `switch`.

**Takeaway:** When working with enums, use `switch` directly on the enum type. Prefer `->` branches to prevent fall-through and `switch` expressions when producing a value; understand legacy syntax when reading Java 5 code. Pay attention to `null`, case exhaustiveness, and the impact when the enum constant set changes.
