# Constant-Specific Class Bodies

In Java, each constant of an `enum` is not merely a name representing a fixed value: it is also **an object**. A constant can declare a **constant-specific class body** to define or override behavior that applies only to that constant. This mechanism is especially useful when a finite set of choices shares the same operation interface, yet each choice performs the operation differently.

This knowledge belongs to the **Enum** topic in the `JAVA_VERSION_JAVA5` module. Enums were introduced in Java 5, and attaching behavior to individual constants remains a practical technique in modern Java, especially when modeling business rules, operations, fee policies, or states with well-defined behavior. This lesson focuses on usages that remain relevant today.

## 1. What Is a Constant-Specific Class Body?

A regular `enum` can declare simple constants:

```java
enum Priority {
    LOW, MEDIUM, HIGH
}
```

When per-constant behavior is needed, place a pair of curly braces `{ ... }` right after the constant name:

```java
enum Operation {
    ADD {
        @Override
        public int apply(int left, int right) {
            return left + right;
        }
    },
    SUBTRACT {
        @Override
        public int apply(int left, int right) {
            return left - right;
        }
    };

    public abstract int apply(int left, int right);
}
```

Usage:

```java
System.out.println(Operation.ADD.apply(6, 2));      // 8
System.out.println(Operation.SUBTRACT.apply(6, 2)); // 4
```

`apply(int, int)` is an **abstract instance method** declared in the enum. Both `ADD` and `SUBTRACT` must provide their own implementations. Java selects the implementation matching the constant object when the method is called; this is **polymorphism**.

In terms of language semantics, each constant with a class body creates an **anonymous subclass** of the enclosing enum type. Thus, `ADD` and `SUBTRACT` both have the usage type `Operation`, while being able to execute different versions of `apply`. Developers neither need to nor can create additional instances using `new Operation(...)`.

### Structure to Remember

```java
enum Example {
    FIRST {
        @Override
        void execute() {
            System.out.println("FIRST");
        }
    },
    SECOND {
        @Override
        void execute() {
            System.out.println("SECOND");
        }
    };

    abstract void execute();
}
```

- The constant-specific class body goes **after each constant's name**, before the comma separating constants.
- When methods, fields, or constructors follow the constant list, a `;` is required to terminate the constant list.
- The overridden method must be an overridable instance method; you cannot override `static`, `private`, or `final` methods.
- Use `@Override` so the compiler checks the method signature and catches typos.
- A constant's class body can use valid fields and methods of the enum according to standard Java access rules.

## 2. Two Ways to Organize Behavior: Mandatory and Optional

There are two common ways to use a constant-specific class body.

### 2.1. Declaring an `abstract` Method: All Constants Must Implement It

The `Operation` example above uses:

```java
public abstract int apply(int left, int right);
```

Because `apply` has no default implementation, every constant must provide an implementation via its own class body. If you add `MULTIPLY` but forget to implement `apply`, the compiler reports an error. This is a useful constraint: when extending the set of constants, the developer is forced to consider the new constant's behavior.

### 2.2. Default Implementation: Only Some Constants Override

```java
enum MessageStyle {
    PLAIN,
    PREFIXED {
        @Override
        public String render(String message) {
            return "[APP] " + message;
        }
    };

    public String render(String message) {
        return message;
    }
}
```

```java
System.out.println(MessageStyle.PLAIN.render("Ready"));    // Ready
System.out.println(MessageStyle.PREFIXED.render("Ready")); // [APP] Ready
```

`PLAIN` uses the shared implementation in the enum; `PREFIXED` overrides it to prepend a prefix. A method with a default implementation fits when **most constants genuinely share the same behavior**, avoiding declaring many class bodies just to repeat code. You should not pick a default implementation arbitrarily if every constant truly requires its own rule.

| Criterion | `abstract` Method | Method with Default Implementation |
| --- | --- | --- |
| Does a constant need its own class body? | Yes, to implement the abstract method | Only constants needing distinct behavior |
| When adding a new constant | Must implement the behavior | Can inherit the shared behavior |
| Best suited for | Each option requires its own rule | A common rule with a few exceptions |
| Risk to watch out for | Code duplication if many constants are identical | Easy to forget to override when a new constant actually needs special handling |

## 3. Practical Example: Each Shipping Method Has Its Own Fee Calculation

Suppose an application has two shipping options: standard and express. Both take the package weight, but their fee formulas differ. We need a unified API while validating input once so every option follows the same rule.

The following example uses Java syntax available since Java 5 and still runs on modern Java:

```java
public class ShippingDemo {
    enum ShippingMode {
        STANDARD("Tiêu chuẩn") {
            @Override
            protected long calculateValidFee(int weightKg) {
                return 20000L + 5000L * weightKg;
            }
        },
        EXPRESS("Giao nhanh") {
            @Override
            protected long calculateValidFee(int weightKg) {
                return 50000L + 12000L * weightKg;
            }
        };

        private final String displayName;

        ShippingMode(String displayName) {
            this.displayName = displayName;
        }

        public String displayName() {
            return displayName;
        }

        public final long shippingFee(int weightKg) {
            if (weightKg <= 0) {
                throw new IllegalArgumentException(
                    "Trọng lượng phải lớn hơn 0 kg"
                );
            }
            return calculateValidFee(weightKg);
        }

        protected abstract long calculateValidFee(int weightKg);
    }

    public static void main(String[] args) {
        int weightKg = 2;

        for (ShippingMode mode : ShippingMode.values()) {
            System.out.println(mode.displayName()
                + ": " + mode.shippingFee(weightKg) + " VND");
        }

        ShippingMode selectedMode = ShippingMode.EXPRESS;
        System.out.println(selectedMode.shippingFee(2));
    }
}
```

Output:

```text
Tiêu chuẩn: 30000 VND
Giao nhanh: 74000 VND
74000
```

Design analysis:

1. `STANDARD` and `EXPRESS` carry **shared data** (`displayName`), passed into the enum's constructor.
2. Each constant has **distinct behavior** by overriding `calculateValidFee(int)`.
3. `shippingFee(int)` performs shared weight validation and is marked `final`, so individual constant class bodies cannot bypass this check.
4. `calculateValidFee(int)` is `abstract`, forcing every constant to declare its fee formula.
5. `selectedMode` has type `ShippingMode`; when `shippingFee` is called, the internal method dispatches to `EXPRESS`'s own formula.

In real-world applications, fee schedules may depend on address, time, or external configuration. When pricing changes frequently, move pricing data to configuration or a dedicated service; constant-specific class bodies are better suited for **algorithmic differences over a stable set of choices**.

## 4. Understanding Object Types and Method Dispatch

A surprising detail is that when a constant has its own class body, the runtime class of that constant is not identical to the `ShippingMode` class itself:

```java
ShippingDemo.ShippingMode mode = ShippingDemo.ShippingMode.EXPRESS;

System.out.println(mode instanceof ShippingDemo.ShippingMode); // true
System.out.println(mode.getDeclaringClass()
    == ShippingDemo.ShippingMode.class);                       // true
System.out.println(mode.getClass()
    == ShippingDemo.ShippingMode.class);                       // false
```

`getClass()` returns the specific runtime class. For a constant with its own class body, that is a compiler-generated anonymous subclass. `getDeclaringClass()` returns the enum type declaring the constant, making it suitable when you need **the root enum type**.

Constants still retain all ordinary enum properties:

```java
ShippingDemo.ShippingMode.EXPRESS.name();    // "EXPRESS"
ShippingDemo.ShippingMode.EXPRESS.ordinal(); // 1
ShippingDemo.ShippingMode.values();          // Mảng các hằng theo thứ tự khai báo
ShippingDemo.ShippingMode.valueOf("STANDARD");
```

When comparing enum constants, you can use `==` because each constant represents a unique object of its enum type:

```java
if (mode == ShippingDemo.ShippingMode.EXPRESS) {
    System.out.println("Đã chọn giao nhanh");
}
```

Do not rely on anonymous subclass names or `ordinal()` results to express business rules or store long-term identifiers: they depend on implementation details or declaration order and easily break when code is edited. A constant-specific class body does not turn an enum into a set of arbitrarily instantiable objects; the constant set is still determined solely by the enum declaration.

## 5. Constraints and Common Mistakes

### 5.1. Forgetting to Implement an Abstract Method for a Constant

The following snippet **does not compile**:

```java
enum InvalidOperation {
    ADD {
        @Override
        int apply(int x, int y) {
            return x + y;
        }
    },
    MULTIPLY; // Thiếu phần triển khai apply

    abstract int apply(int x, int y);
}
```

When an enum declares an `abstract` method, every constant must implement it. The fix is to add a class body to `MULTIPLY` with an `apply` method, or switch to a default implementation if that accurately reflects the business domain.

### 5.2. Overriding the Wrong Method or Using Wrong Access Visibility

```java
enum ValidAction {
    RUN {
        @Override
        public void execute() {
            System.out.println("Running");
        }
    };

    public abstract void execute();
}
```

An overriding method must have a compatible signature and cannot reduce visibility: if the shared declaration is `public`, the version in the constant's class body must also be `public`. `@Override` helps catch signature mismatches at compile time. Enum constructors initialize shared fields; constant-specific class bodies **cannot declare their own constructors**, and an enum cannot be instantiated externally with `new`.

### 5.3. Using Mutable Fields in an Enum

Each enum constant is an object reused across many parts of the program. If you add a counter or mutable state directly inside a constant's class body, that state may be shared across multiple threads and requests:

```java
// Không nên dùng trạng thái này để lưu số yêu cầu riêng cho từng người dùng:
// enum Mode { A { private int requestCount; ... } }
```

Prefer keeping enums **immutable**: `private final` data fields, and behavior that does not depend on mutable state. State belonging to a request, user, or transaction should live on the corresponding service or request objects. If state genuinely must be shared, design proper synchronization and a clear lifecycle.

### 5.4. Calling an Overridable Method from an Enum Constructor

Avoid calling a method overridden by constant class bodies from an enum constructor or during enum field initialization. At that time, subclass-specific state may not yet be initialized; a polymorphic call could observe unexpected default values. Use the constructor to set up shared data, and invoke constant-specific behavior only after the constant is completely initialized.

### 5.5. Overusing Class Bodies for Overly Large Rules

If each constant contains hundreds of lines, numerous service dependencies, database access, or constantly changing configuration, the enum becomes hard to maintain and unit test in isolation. In that case, keep the enum as a **choice identifier**, and move complex algorithms into classes implementing an interface or into a dedicated service.

## 6. When to Use Constant-Specific Class Bodies vs. Alternatives

| Problem | Suitable Choice | Reason |
| --- | --- | --- |
| Fixed set of operations, each sharing a signature but computing differently | Enum with `abstract` method and constant-specific class bodies | Every constant must declare the right behavior |
| Most constants behave identically, with only a few exceptions | Enum with a default method overridden per constant | Reduces duplication, highlights exceptions clearly |
| Each constant only carries fixed codes, labels, or parameters | Enum with `private final` fields and constructor | No need for anonymous subclasses for simple data |
| Mapping only a few constants to values at a single call site | `switch` on enum or a lookup map | Can be easier to read when rules are very short |
| Dynamically extensible algorithm set needing dependency injection | Interface/Strategy and implementing classes | Separates complex behavior from a fixed constant set |

Constant-specific class bodies resemble the **Strategy pattern for a closed set of strategies**: the strategy name and its implementation live together, while callers simply invoke one unified method. For variants added by plugins or configured dynamically at runtime, regular Strategy classes are more flexible.

## 7. Practice: Predicting and Extending Behavior

Read the following snippet and predict the output:

```java
enum NotificationChannel {
    EMAIL {
        @Override
        String format(String content) {
            return "Email: " + content;
        }
    },
    SMS {
        @Override
        String format(String content) {
            return "SMS: " + content;
        }
    };

    abstract String format(String content);
}

class NotificationDemo {
    public static void main(String[] args) {
        NotificationChannel channel = NotificationChannel.SMS;

        System.out.println(channel.format("Đơn hàng đã được xác nhận"));
        System.out.println(channel.getDeclaringClass()
            == NotificationChannel.class);
    }
}
```

Output:

```text
SMS: Đơn hàng đã được xác nhận
true
```

Explanation: `channel` has static type `NotificationChannel`, yet refers to constant `SMS`, so calling `format` runs `SMS`'s implementation. `getDeclaringClass()` still returns `NotificationChannel.class`.

**Extension task:** add a `PUSH` constant formatting content as `"Push: " + content`. Because `format` is an `abstract` method, the author is forced to provide an implementation in `PUSH`'s class body. Then iterate over `NotificationChannel.values()` and call `format("Xin chào")` to test all three constants. This clearly demonstrates the value of enforcing behavior at compile time.

## 8. Takeaways for Applying This in Modern Java

1. Use **constant-specific class bodies** when an enum has a fixed constant set and constants need different behavior under the same API.
2. Use **`abstract` methods** to force every constant to provide its own implementation; use a method with a shared body only when a genuine default behavior exists.
3. Keep shared validation and common rules in enum-level methods; consider marking them `final` if individual constants should not alter them.
4. Keep enum state immutable, and avoid relying on anonymous subclass `getClass()` or `ordinal()` in application logic.
5. When algorithms or dependencies grow complex, consider moving to separate Strategy classes or services to keep code easy to evolve and test.

The ability to attach per-constant behavior shows that Java enums are **polymorphic object types**, not merely lists of constant values. Understanding this mechanism lets you model business variants explicitly, check them at compile time, and apply a pattern that remains relevant in modern Java development.
