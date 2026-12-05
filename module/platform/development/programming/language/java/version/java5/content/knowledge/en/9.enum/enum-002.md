# Declaring Enums and Enum Constants

## 1. What Is an Enum and When Should It Be Used?

**Enum** (enumerated type, written with the `enum` keyword) was added to Java in **Java 5** to represent a finite, named, predefined set of values. Instead of passing around loose strings or integers such as `"PAID"`, `"CANCELLED"`, `1`, or `2`, programs can use explicitly typed constants.

For example, an order can only be in one of the defined states:

```java
public enum OrderStatus {
    NEW,
    PAID,
    SHIPPED,
    COMPLETED,
    CANCELLED
}
```

In this example:

- `OrderStatus` is the **enum type**.
- `NEW`, `PAID`, `SHIPPED`, `COMPLETED`, `CANCELLED` are the **enum constants**.
- Each constant is a **unique object** of type `OrderStatus` within the scope of the loaded class; a constant is neither a string nor an integer.
- The enum type is checked by the compiler, helping prevent accidentally passing a value outside the declared status set.

Usage:

```java
OrderStatus current = OrderStatus.PAID;

if (current == OrderStatus.PAID) {
    System.out.println("Đơn hàng đã thanh toán");
}
```

This is one of the Java 5 features that remains very practical in modern Java, especially when designing APIs, state models, authorization, event types, or configuration options with a fixed value set.

**When should you use an enum?** When the value set is small, clearly named, relatively stable, and carries shared business meaning. If users are allowed to arbitrarily create new values at runtime (for instance, product category names configured by an administrator), a fixed enum is usually not suitable.

## 2. Declaration Syntax and Accessing Constants

Basic syntax:

```java
[access_modifier] enum EnumName {
    CONSTANT_1,
    CONSTANT_2,
    CONSTANT_3
}
```

`access_modifier` is optional depending on the declaration context; the square brackets here only indicate syntax notation and are not typed in Java code.

A top-level enum in a source file can be `public` or have package-private access (without an access keyword). If you declare `public enum OrderStatus` at the top level, the file must be named **`OrderStatus.java`**.

```java
// File: Priority.java
public enum Priority {
    LOW,
    MEDIUM,
    HIGH,
    CRITICAL
}
```

Accessing a constant through the type name:

```java
Priority priority = Priority.HIGH;
System.out.println(priority); // HIGH
```

Key rules:

1. Enum constants are declared **first inside the enum body**, separated by commas. Constant names are conventionally written in uppercase with underscores in Java, such as `VERY_HIGH`.
2. When an enum **contains only the list of constants**, the semicolon after the last constant may be omitted. When there are fields, constructors, or methods, use `;` to terminate the constant list.
3. Each constant has the exact type of its enclosing enum, for example `Priority.HIGH` has type `Priority`.
4. Do not use `new Priority()`: Java manages creating the constant objects during enum initialization.
5. You cannot extend an enum by declaring a regular subclass; an enum can **implement interfaces** (`implements`) but cannot `extends` another class because it already inherits from `java.lang.Enum`.
6. You can declare an enum nested inside a class or interface to scope its usage.

Example of a nested enum:

```java
public class HttpRequest {
    public enum Method {
        GET, POST, PUT, DELETE
    }

    private Method method;

    public HttpRequest(Method method) {
        this.method = method;
    }

    public Method getMethod() {
        return method;
    }
}

// Sử dụng: new HttpRequest(HttpRequest.Method.POST)
```

Here the enum is only used to classify the method; which methods are supported in a specific protocol or application needs to be determined separately.

## 3. Enum Constants Are Objects, Not `int` or `String`

Java automatically creates the objects corresponding to each constant. In terms of usage, you can think of an enum constant as a named singleton value: `OrderStatus.PAID` always refers to the same enum object within a loaded type.

Therefore, identity comparison with `==` is the natural choice:

```java
OrderStatus first = OrderStatus.PAID;
OrderStatus second = OrderStatus.PAID;

System.out.println(first == second);      // true
System.out.println(first.equals(second)); // true
```

Because `==` on two enum references does not require invoking a method, it is also safe when one side is `null`:

```java
OrderStatus status = null;

System.out.println(status == OrderStatus.PAID); // false
// status.equals(OrderStatus.PAID); // NullPointerException
```

**Note:** A variable of an enum type is a reference type, so it *can still accept `null`*. The enum type prevents passing the wrong constant, but by itself it does not guarantee non-`null` data.

Compared to status strings:

```java
// Chuỗi tự do: dễ viết sai nhưng vẫn biên dịch
String statusText = "PAIDD";

// Enum: tên hằng sai sẽ bị báo lỗi khi biên dịch
// OrderStatus status = OrderStatus.PAIDD;
OrderStatus status = OrderStatus.PAID;
```

When designing classes, use `OrderStatus` for fields or parameters representing status, instead of converting back and forth to `String` throughout the business layer.

## 4. Adding Data to Each Enum Constant

An enum is not just a list of names: it can contain **fields, constructors, and methods**. For example, each order status has a stable interchange code, a display label, and a flag indicating whether the order has ended.

```java
// File: OrderStatus.java
public enum OrderStatus {
    NEW("N", "Mới tạo", false),
    PAID("P", "Đã thanh toán", false),
    SHIPPED("S", "Đang giao", false),
    COMPLETED("D", "Hoàn thành", true),
    CANCELLED("C", "Đã hủy", true);

    private final String code;
    private final String displayName;
    private final boolean terminal;

    OrderStatus(String code, String displayName, boolean terminal) {
        this.code = code;
        this.displayName = displayName;
        this.terminal = terminal;
    }

    public String getCode() {
        return code;
    }

    public String getDisplayName() {
        return displayName;
    }

    public boolean isTerminal() {
        return terminal;
    }

    public static OrderStatus fromCode(String code) {
        for (OrderStatus item : values()) {
            if (item.code.equals(code)) {
                return item;
            }
        }
        throw new IllegalArgumentException("Mã trạng thái không hợp lệ: " + code);
    }
}
```

Usage:

```java
OrderStatus status = OrderStatus.SHIPPED;

System.out.println(status.getCode());        // S
System.out.println(status.getDisplayName()); // Đang giao
System.out.println(status.isTerminal());     // false

OrderStatus restored = OrderStatus.fromCode("D");
System.out.println(restored == OrderStatus.COMPLETED); // true
```

Analyzing the key points:

- When listing constants, the parentheses `("S", "Đang giao", false)` pass arguments into the constructor for that constant.
- An enum constructor cannot be declared `public` or `protected`. In the example, no access modifier is written; an enum constructor is private by default.
- Fields are declared `private final` because the code, label, and status meaning should not change after initialization. This **immutable** design avoids creating shared state that could be mutated across threads.
- `fromCode` is a custom method accepting an interchange code such as `"D"`. It is **different** from Java's generated `valueOf`, which accepts a constant name such as `"COMPLETED"`.
- When the passed code does not exist, the method chooses to fail explicitly with an error. For systems needing input error feedback, you can design an API returning an absent state instead of automatically picking a default constant.

**Why is a separate code needed?** `name()` is tied to the constant name in source code. When an enum is used to exchange data with other systems or for long-term storage, a stable code defined in a contract is easier to control than relying on display names or declaration order.

> You should not design enum fields to be arbitrarily mutable (`setCode`, `setDisplayName`, etc.). Each constant is shared across every place using that type; mutating a constant's data can affect the entire program.

## 5. Built-in Methods for Working with Enum Constants

The compiler provides `values()` and `valueOf(String)` for every enum type. Constants also inherit useful methods from `java.lang.Enum`.

| Method | Purpose | Example with `OrderStatus.PAID` |
| --- | --- | --- |
| `OrderStatus.values()` | Gets an array of constants in declaration order | `[NEW, PAID, SHIPPED, COMPLETED, CANCELLED]` |
| `OrderStatus.valueOf("PAID")` | Looks up a constant by **exact name**, case-sensitive | `OrderStatus.PAID` |
| `status.name()` | Exact name of the constant declared in code | `"PAID"` |
| `status.ordinal()` | Zero-based position (`0`) in the declaration list | `1` |
| `status.toString()` | String representation; defaults to `name()` | `"PAID"` if not overridden |
| `status.getDeclaringClass()` | Gets the enum type declaring the constant | `OrderStatus.class` |

Iterating over constants:

```java
for (OrderStatus status : OrderStatus.values()) {
    System.out.println(status.name() + " -> " + status.getDisplayName());
}
```

Converting from a string to a constant:

```java
OrderStatus status = OrderStatus.valueOf("PAID");

// OrderStatus.valueOf("paid");
// Ném IllegalArgumentException vì phân biệt chữ hoa/chữ thường.

// OrderStatus.valueOf("UNKNOWN");
// Ném IllegalArgumentException vì không tồn tại hằng.

// OrderStatus.valueOf(null);
// Ném NullPointerException vì đối số null.
```

If input data comes from users, validate or intentionally normalize it before calling `valueOf`. For example, only convert to uppercase if the input format is allowed to be case-insensitive; if the protocol specifies fixed codes, validate the code against the contract.

**Do not use `ordinal()` as a storage code or business code.** When inserting or reordering constants in source code, `ordinal()` values can shift and corrupt persisted data. Similarly, display labels should use a dedicated field or localization mechanism; do not assume `toString()` or `name()` is suitable as a user-facing display message.

Each call to `values()` returns a **new array** containing references to the constants; modifying elements of the returned array does not change the list of constants in the enum type.

## 6. Enums in `switch`

Enums are well suited for branching over a finite set of states. Traditional `switch` syntax has worked since Java 5:

```java
static String actionFor(OrderStatus status) {
    switch (status) {
        case NEW:
            return "Chờ thanh toán";
        case PAID:
            return "Chuẩn bị giao hàng";
        case SHIPPED:
            return "Theo dõi vận chuyển";
        case COMPLETED:
            return "Đã hoàn tất";
        case CANCELLED:
            return "Không thực hiện thêm";
        default:
            throw new IllegalStateException("Trạng thái chưa được xử lý: " + status);
    }
}
```

In the `case` labels, use the constant name like `PAID`, not `OrderStatus.PAID`.

On **Java 14 and later**, you can use a `switch` expression with `->` branches, which is more concise and returns a value directly:

```java
static String actionFor(OrderStatus status) {
    return switch (status) {
        case NEW -> "Chờ thanh toán";
        case PAID -> "Chuẩn bị giao hàng";
        case SHIPPED -> "Theo dõi vận chuyển";
        case COMPLETED -> "Đã hoàn tất";
        case CANCELLED -> "Không thực hiện thêm";
    };
}
```

This is a modern syntax applied to enums originating from Java 5. A `switch` expression must cover all valid cases; in the example, all constants are listed so `default` is not needed. When adding a new constant, review the handling branches to update business behavior.

When `status` can be `null`, check it at the input boundary before using the `switch` snippets above. In particular, a traditional `switch` with a `null` selector throws `NullPointerException`.

## 7. Per-Constant Behavior

In addition to attaching data, each constant can define **its own behavior** using a constant-specific class body. This is useful when each case performs a different operation while sharing the same contract.

```java
public enum Operation {
    ADD {
        @Override
        public int apply(int a, int b) {
            return a + b;
        }
    },
    MULTIPLY {
        @Override
        public int apply(int a, int b) {
            return a * b;
        }
    };

    public abstract int apply(int a, int b);
}
```

Usage:

```java
int result = Operation.MULTIPLY.apply(4, 5);
System.out.println(result); // 20
```

Each constant is required to implement `apply`; instead of a large external `if/else` or `switch` block, the behavior is placed right next to the corresponding constant. This fits when the behavior set is bounded and tightly coupled to the enum. If logic grows large, needs multiple service dependencies, or requires dynamic extension, consider separating it into classes implementing an appropriate interface.

An enum can also implement interfaces:

```java
interface Labelled {
    String label();
}

public enum Channel implements Labelled {
    EMAIL("Email"),
    SMS("Tin nhắn");

    private final String text;

    Channel(String text) {
        this.text = text;
    }

    @Override
    public String label() {
        return text;
    }
}
```

The code above shows that an enum type can participate in shared contracts via `implements`; this remains a widely used feature in modern Java.

## 8. Combining Enums with Collections

Java 5 introduced two collections especially useful for enum types:

- **`EnumSet<E>`**: a set of constants from the same enum, with no duplicate elements, specialized for flag sets or status sets.
- **`EnumMap<K, V>`**: a map whose keys belong to an enum type, useful for storing configuration or statistics per constant.

Example using `OrderStatus` from above:

```java
import java.util.EnumMap;
import java.util.EnumSet;
import java.util.Map;
import java.util.Set;

public class EnumCollectionsDemo {
    public static void main(String[] args) {
        Set<OrderStatus> active = EnumSet.of(
                OrderStatus.NEW,
                OrderStatus.PAID,
                OrderStatus.SHIPPED
        );

        System.out.println(active.contains(OrderStatus.PAID));      // true
        System.out.println(active.contains(OrderStatus.CANCELLED)); // false

        Map<OrderStatus, Integer> counts = new EnumMap<>(OrderStatus.class);
        counts.put(OrderStatus.NEW, 4);
        counts.put(OrderStatus.PAID, 7);

        System.out.println(counts.get(OrderStatus.PAID)); // 7
    }
}
```

Element iteration order in `EnumSet` and key iteration order in `EnumMap` follow the declaration order of the constants; you should not rely on this order as an immutable business priority rule. Both are optimized for enum element/key domains and are generally more suitable than `HashSet` or `HashMap` when working exclusively with enum constants.

Note: `EnumSet` does not allow `null` elements, and `EnumMap` does not allow `null` keys. For `EnumMap` values, handle `null` explicitly if business logic permits storing it.

## 9. Complete Example: Order Cancellation Rule

Suppose a business allows canceling an order in the `NEW` or `PAID` state; shipped or completed orders cannot be canceled through this flow. We represent the allowed status set using `EnumSet`, thereby avoiding arbitrary strings.

```java
// File: OrderCancellationDemo.java
// Cần có OrderStatus.java đã khai báo ở phần 4.
import java.util.EnumSet;
import java.util.Set;

public class OrderCancellationDemo {
    private static final Set<OrderStatus> CANCELLABLE =
            EnumSet.of(OrderStatus.NEW, OrderStatus.PAID);

    public static boolean canCancel(OrderStatus status) {
        return status != null && CANCELLABLE.contains(status);
    }

    public static void main(String[] args) {
        OrderStatus current = OrderStatus.PAID;

        if (canCancel(current)) {
            System.out.println("Có thể hủy: " + current.getDisplayName());
        }

        System.out.println(canCancel(OrderStatus.SHIPPED)); // false
        System.out.println(canCancel(null));                // false
    }
}
```

In the example, `CANCELLABLE` is kept private to the class and used only for reading. A `final` field only prevents reassigning the set **reference**, not mutating the set itself; avoid exposing a mutable set externally so other components cannot alter cancellation rules. If there is a requirement to expose this set publicly, return a copy or an unmodifiable view.

This example primarily illustrates declaring and using enum constants in a specific business rule; actual order cancellation rules may also depend on payments, inventory, and other conditions.

## 10. Common Mistakes

| Mistake | Consequence | How to Handle |
| --- | --- | --- |
| Using `String` for all statuses even when the value set is fixed | Typos only surface at runtime, hard to track usages | Use enums in internal APIs; convert at data boundaries |
| Calling `OrderStatus.valueOf("paid")` | Throws `IllegalArgumentException` | Define input standards, distinguish `name()` and business codes |
| Treating `ordinal()` as a fixed code to store in a database | Reordering constants changes the codes | Use a stable `code` field and a controlled parse method |
| Using `new OrderStatus()` | Does not compile | Reference `OrderStatus.NEW`, `OrderStatus.PAID`, ... |
| Allowing fields inside a constant to be mutated | Shared constant data changes unexpectedly | Prefer `private final`; keep enums immutable |
| Using `status.equals(OrderStatus.PAID)` when `status` may be `null` | Throws `NullPointerException` | Use `status == OrderStatus.PAID` or check for `null` |
| Using `toString()` labels as interchange identifiers | Changing display text can break interoperable data | Separate stable codes, constant names, and display labels |

An additional note on compatibility: **adding** a new constant can affect status-handling rules in many places; renaming or removing a constant can break persisted data and configurations saved by name. Therefore, changing an enum list should be accompanied by reviewing APIs, `switch` statements, stored data, and integrated systems.

## 11. Practice and Self-Check

**Exercise 1 — Declaring an enum:** Create an enum `TicketPriority` with `LOW`, `NORMAL`, `HIGH`, `URGENT`. Write code that iterates over `values()` and prints `name()` for each constant. Then compare `TicketPriority.HIGH == TicketPriority.HIGH` and explain the result.

**Exercise 2 — Constants with data:** Add a Vietnamese label and a stable code (for example `"L"`, `"N"`, `"H"`, `"U"`) to each `TicketPriority` constant. Use `private final`, a constructor, and getters; write a `fromCode` method. Test with a valid code, a nonexistent code, and `null`, then decide on the appropriate API response.

**Exercise 3 — Using in collections:** Create an `EnumSet<TicketPriority>` containing `HIGH` and `URGENT` to mark levels requiring priority handling. Create an `EnumMap<TicketPriority, Integer>` storing the number of tickets at each priority level. Write a condition checking whether a ticket belongs to the priority set.

Answer on your own before viewing the hints:

1. Why can `enum` constants be meaningfully compared using `==`?
2. Can an enum constructor be declared `public`? Why is `new` not used to create constants?
3. How do `name()`, `ordinal()`, and a custom `getCode()` differ?
4. When should `EnumSet` be used instead of a set of status strings?
5. How can adding a new constant affect `switch` expressions?

**Hints:** Enum constants are objects with fixed identity; constructors are managed by Java; `name()` is the name in source code, `ordinal()` is the declaration position, and `getCode()` can be defined by the business contract. `EnumSet` is suitable when operating on subsets of known constants. Whenever the constant list changes, always re-check every place containing status-dependent logic.

## 12. Takeaways

- Declare an `enum` with the list of constants at the top of the type body; terminate the list with `;` if adding fields, constructors, or methods.
- Each constant is an object of the exact enum type; access via `EnumName.CONSTANT` and compare using `==`.
- Enums support `private final` fields, constructors, methods, implementing interfaces, and constant-specific behavior.
- `values()`, `valueOf()`, `name()`, and `ordinal()` serve different purposes. Do not use `ordinal()` as a stable storage code.
- Use `switch`, `EnumSet`, and `EnumMap` when they clearly express logic over a finite value set.
- Design immutable constants, account for `null` at input boundaries, and define dedicated interchange codes if the enum participates in long-lived data.
