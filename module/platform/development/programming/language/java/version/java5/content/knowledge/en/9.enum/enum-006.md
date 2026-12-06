# Abstract Methods Implemented per Enum Constant

## 1. From a Set of Constants to a Set of Behaviors

`enum` appeared in Java 5 and remains a useful choice whenever a program has **a finite, predefined set of values**: statuses, priority levels, operation types, fee rules, authentication modes, and so on. Beyond naming values, each `enum` constant can **implement its own behavior** through an abstract method and a constant-specific class body.

For example, instead of having multiple places in a program write `if`/`switch` blocks to determine how to compare values, you can place the logic right inside the `LESS`, `EQUAL`, and `GREATER` constants. Calling code only needs to know the `Comparison` type and the `test` method; Java automatically picks the implementation matching the specific constant.

This design pattern is based on **polymorphism**. It still applies in modern Java when the options are genuinely fixed and behavior is tightly bound to each option.

After this lesson, you will be able to:

- Declare an abstract method inside an `enum` and have each constant implement it with `@Override`.
- Explain why each constant can execute differently while sharing the same `enum` type.
- Combine shared methods, input validation, and abstract methods within the same `enum`.
- Choose appropriate usages while avoiding mutable state inside shared constants.

## 2. Basic Example: Each Constant Decides Its Own Comparison

Create the file `Comparison.java`:

```java
public enum Comparison {
    LESS {
        @Override
        public boolean test(int left, int right) {
            return left < right;
        }
    },
    EQUAL {
        @Override
        public boolean test(int left, int right) {
            return left == right;
        }
    },
    GREATER {
        @Override
        public boolean test(int left, int right) {
            return left > right;
        }
    };

    public abstract boolean test(int left, int right);
}
```

Using it from application code:

```java
Comparison condition = Comparison.GREATER;

boolean first = condition.test(10, 7); // true
boolean second = Comparison.LESS.test(10, 7); // false

for (Comparison option : Comparison.values()) {
    System.out.println(option + ": " + option.test(5, 5));
}
// LESS: false
// EQUAL: true
// GREATER: false
```

Points to observe:

1. `Comparison` publishes the **contract** `public abstract boolean test(int left, int right)`. This is an instance method without a body at the `enum` level.
2. Each constant has a `{ ... }` block containing a method with the matching signature and `@Override`; the implementation body reflects the meaning of that constant.
3. The `;` after `GREATER { ... }` separates the constant list from the `enum`'s method declarations.
4. The call `condition.test(10, 7)` is **dynamically dispatched** to `GREATER`'s implementation. Calling code does not have to branch by constant name.

`Comparison.GREATER` is still a value of type `Comparison`. API callers do not need to cast or know details of the compiler-generated class.

## 3. How Does Java Represent a Constant-Specific Body?

When an `enum` constant has a `{ ... }` body, Java treats that body as a constant-specific class body, akin to an **anonymous class extending the enum type**. Consequently, each constant can override instance methods with its own implementation.

```text
              Comparison
       abstract test(int, int)
                    |
         +----------+----------+
         |          |          |
        LESS       EQUAL      GREATER
       test():<   test():==   test():>
```

This illustrates the implementation relationship, not subclasses that developers create and instantiate themselves with `new`. The constants are defined in the `enum` source code; the application cannot create a fourth constant at runtime.

Several important rules:

| Element | Rule |
| --- | --- |
| Abstract method | Has a signature, no body; declared in the `enum` or inherited from an interface. |
| Constant body | Allows overriding and providing a concrete implementation. |
| Number of constants that must implement | If the `enum` declares an unimplemented abstract method, **every constant** must provide a valid implementation. |
| `@Override` | Helps the compiler catch misspelled names or mismatched signatures during implementation. |
| Access level | An overriding method cannot reduce access visibility. For example, a `public abstract` method must be overridden as `public`. |
| `static`, `final`, `private` | A method cannot be declared `abstract` together with these modifiers. |

Intentional example that **does not compile** because `SECOND` has not implemented `size()`:

```java
// enum InvalidSize {
//     FIRST {
//         @Override
//         public int size() {
//             return 1;
//         }
//     },
//     SECOND; // lỗi: thiếu phần triển khai size()
//
//     public abstract int size();
// }
```

The case of an `enum` with a **non-abstract** method is different: each constant can share the default implementation; only constants needing special behavior override it. An abstract method is chosen when you want the compiler to **require** the author to provide custom behavior for every constant.

## 4. Practical Example: Shipping Fee Rules

Suppose a store has three fixed shipping policies:

- `STANDARD`: 30,000 VND fee, free from 500,000 VND.
- `EXPRESS`: 60,000 VND fee.
- `STORE_PICKUP`: customer picks up in store, zero shipping fee.

The input is the order total, non-negative, represented as a `long` in VND. We keep input validation in **one shared method**, and let the constants implement the calculation:

```java
public enum ShippingFeeRule {
    STANDARD {
        @Override
        protected long calculateFee(long orderTotalVnd) {
            return orderTotalVnd >= 500000L ? 0L : 30000L;
        }
    },
    EXPRESS {
        @Override
        protected long calculateFee(long orderTotalVnd) {
            return 60000L;
        }
    },
    STORE_PICKUP {
        @Override
        protected long calculateFee(long orderTotalVnd) {
            return 0L;
        }
    };

    // Điểm vào chung: luôn kiểm tra điều kiện trước khi tính phí.
    public final long feeFor(long orderTotalVnd) {
        if (orderTotalVnd < 0L) {
            throw new IllegalArgumentException(
                "Tong gia tri don hang phai khong am"
            );
        }

        return calculateFee(orderTotalVnd);
    }

    // Mỗi hằng bắt buộc định nghĩa cách tính phí.
    protected abstract long calculateFee(long orderTotalVnd);
}
```

Calling from outside:

```java
long total = 700000L;

long normalFee = ShippingFeeRule.STANDARD.feeFor(total);  // 0
long expressFee = ShippingFeeRule.EXPRESS.feeFor(total);  // 60000
long pickupFee = ShippingFeeRule.STORE_PICKUP.feeFor(total); // 0

ShippingFeeRule selectedRule = ShippingFeeRule.STANDARD;
long smallOrderFee = selectedRule.feeFor(100000L); // 30000

// selectedRule.feeFor(-1L); // ném IllegalArgumentException
```

Here there are two layers of responsibility:

| Component | Responsibility |
| --- | --- |
| `feeFor(...)` | `public final` method shared by all constants; protects input invariants and dispatches the call. |
| `calculateFee(...)` | `protected abstract` method; each constant must define its own rule. |
| `STANDARD`, `EXPRESS`, `STORE_PICKUP` | Fixed values with corresponding fee-calculation behavior. |

This organization resembles *Template Method*: the shared method controls the processing flow, while each constant fills in the varying step. Making `feeFor` `final` prevents individual constants from bypassing the validation step. If a new rule `SAME_DAY` is added, the compiler requires the new constant to implement `calculateFee`.

In this example, all input information is passed via arguments; the `enum` does not store orders or computed fees in mutable fields. That fits the fact that each `enum` constant is a shared object across the entire application.

## 5. How Does This Differ from `switch`?

An alternative is placing all rules in one method and branching:

```java
static long feeFor(ShippingFeeRule rule, long orderTotalVnd) {
    if (orderTotalVnd < 0L) {
        throw new IllegalArgumentException("Gia tri am");
    }

    switch (rule) {
        case STANDARD:
            return orderTotalVnd >= 500000L ? 0L : 30000L;
        case EXPRESS:
            return 60000L;
        case STORE_PICKUP:
            return 0L;
        default:
            throw new IllegalStateException("Quy tac khong duoc ho tro");
    }
}
```

Both approaches can be right. The advantage of an abstract method is that **the handling code sits right where the constant is declared**; the same `enum` can provide multiple behaviors without callers knowing how to branch. When adding a new constant, the requirement to implement the abstract method is checked at compile time.

However, not every `enum` needs an abstract method. If you are only mapping a simple value or have one very short operation, a `final` field, shared method, or `switch` may be easier to read. Modern Java also has *switch expressions* with exhaustive checking across `enum` branches, making handling a fixed set of choices very clear.

The choice should be based on **the number of behaviors, how much the constants differ, and where the logic should be maintained**, rather than assuming one style is always superior.

## 6. Combining with Interfaces and Polymorphism

An `enum` can `implements` interfaces. When an interface requires a method, constant-specific bodies can also provide implementations directly, allowing the `enum` to be passed into code that depends only on the interface.

Example with a value-checking contract:

```java
interface NumberRule {
    boolean matches(int value);
}

enum SignRule implements NumberRule {
    POSITIVE {
        @Override
        public boolean matches(int value) {
            return value > 0;
        }
    },
    ZERO {
        @Override
        public boolean matches(int value) {
            return value == 0;
        }
    },
    NEGATIVE {
        @Override
        public boolean matches(int value) {
            return value < 0;
        }
    };
}
```

Using through the interface:

```java
static boolean check(NumberRule rule, int number) {
    return rule.matches(number);
}

boolean valid = check(SignRule.POSITIVE, 15); // true
```

In this case, `SignRule` **inherits the abstract `matches` contract from `NumberRule`**; each constant implements the contract. It is not mandatory to redeclare `public abstract boolean matches(int value);` inside the `enum`.

The difference when using an interface is that calling code can accept other implementing classes in the future, not necessarily only `SignRule`. If you want to restrict input strictly to the three fixed values, accepting `SignRule` or `ShippingFeeRule` directly is usually clearer.

## 7. Common Errors and How to Handle Them

### 7.1. Forgetting to Implement on One Constant

When an `enum` has an abstract method, no constant may lack the required body. The compiler reports an error immediately at build time. This is one of the key benefits of this pattern: required rules must be defined completely.

### 7.2. Overriding with Wrong Signature or Access Level

```java
// Ví dụ sai, chỉ để phân tích:
// enum BadRule {
//     A {
//         @Override
//         protected int apply(long value) { // lỗi: giảm quyền từ public
//             return 1;
//         }
//     };
//
//     public abstract int apply(long value);
// }
```

For a `public abstract` method, the implementation must be `public`. Always write `@Override` to catch typos in names or changes in parameter types.

### 7.3. Placing Mutable State in Constants

Each `enum` constant is a shared object. For instance, if `EXPRESS` had a `lastOrderId` field updated on every request, processing threads could overwrite each other's data. A better design is passing request data into methods and returning the result.

```java
// Hành vi không giữ dữ liệu của đơn hàng giữa các lần gọi:
long fee1 = ShippingFeeRule.EXPRESS.feeFor(120000L);
long fee2 = ShippingFeeRule.EXPRESS.feeFor(780000L);
```

If configuration frequently changes per store, user, time, database, or external system, consider a service/strategy object with injected dependencies. A fixed `enum` will not dynamically expand to accept new runtime strategies.

### 7.4. Confusing Constant Names with Long-Lived Business Identifiers

`name()` returns the constant's name in source code, such as `STANDARD`. If that name is stored directly in a database, public API, or integration message, renaming the constant later can break persisted data and API consumers. When a stable identifier is needed, declare a separate, immutable business code:

```java
public enum PaymentChannel {
    CARD("card") {
        @Override
        public boolean requiresManualConfirmation() {
            return false;
        }
    },
    BANK_TRANSFER("bank_transfer") {
        @Override
        public boolean requiresManualConfirmation() {
            return true;
        }
    };

    private final String code;

    PaymentChannel(String code) {
        this.code = code;
    }

    public String code() {
        return code;
    }

    public abstract boolean requiresManualConfirmation();
}
```

In this example, `code()` is shared and reads a `final` field, while `requiresManualConfirmation()` is implemented by each constant. When mapping codes from untrusted sources, handle unknown values explicitly; do not assume every string is valid for `valueOf()`.

## 8. When Should You Apply This?

| Consider an `enum` abstract method when... | Consider another approach when... |
| --- | --- |
| You have a small, finite, relatively stable set of options. | Strategies can be dynamically installed or added via plugins. |
| Each value has distinct behavior under a single contract. | Constants only hold names/codes/config values without genuinely different behavior. |
| You want the compiler to require every constant to implement behavior when adding a new constant. | Rules change frequently depending on data, users, or external configuration. |
| You want logic close to the values and to avoid repeated branching in multiple places. | Logic is large, has many dependencies, and needs dedicated service classes for maintainability. |

When designing, it is usually best to:

1. Name methods after **business behavior** (`feeFor`, `matches`, `calculate`), avoiding generic names like `execute` if they do not clarify intent.
2. Keep each constant's implementation short and easy to verify; lift common validation into a regular method in the `enum`.
3. Prefer immutable data; pass per-call varying data via parameters.
4. Use clear return types and unit conventions (for example amounts in VND) to prevent integration bugs.
5. Choose an interface if you need a contract shared between an `enum` and other objects; use the `enum` type directly if the fixed value set is part of the contract.

## 9. Self-Practice

### Exercise 1: Predict the Output

```java
enum Direction {
    LEFT {
        @Override
        int move(int position) {
            return position - 1;
        }
    },
    RIGHT {
        @Override
        int move(int position) {
            return position + 1;
        }
    };

    abstract int move(int position);
}

Direction selected = Direction.RIGHT;
System.out.println(selected.move(8));
System.out.println(Direction.LEFT.move(8));
```

**Answer:** The two lines print `9` and `7` respectively. Each call runs the `move` implementation of the corresponding constant.

### Exercise 2: Identify the Compile Error

```java
// enum StatusAction {
//     START {
//         @Override
//         public String message() {
//             return "Bat dau";
//         }
//     },
//     STOP;
//
//     public abstract String message();
// }
```

**Answer:** `STOP` has not implemented `message()`. To fix it, add a body to `STOP` and provide `public String message()`. If you do not want every constant forced to implement it, consider changing to a concrete method with a default value.

### Exercise 3: Choose a Design

An application has three fixed levels `LOW`, `MEDIUM`, `HIGH`. Each level returns a constant multiplier and has no separate logic. Is it necessary to create an abstract method implemented per constant?

**Answer:** No. A `private final int weight` field initialized via the `enum` constructor together with a getter method is sufficient. Abstract methods are more useful when each constant has **genuinely different processing logic**, not merely returning a configuration value.

## 10. Takeaways and References

An abstract method in an `enum` defines **a shared behavioral contract** and requires **every constant to supply a concrete implementation**. Java selects the implementation per constant at runtime. This is a lasting polymorphic mechanism, starting in Java 5 and still used in modern Java applications with a fixed set of options.

References for checking language rules:

- [Java Language Specification, §8.9 — Enum Classes](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.9): `enum` declarations, constants, methods, and constant-specific bodies.
- [Java Language Specification, §8.9.1 — Enum Constants](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.9.1): `enum` constant bodies.
- [Java Language Specification, §8.4.8 — Inheritance, Overriding, and Hiding](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.8): method overriding rules.
