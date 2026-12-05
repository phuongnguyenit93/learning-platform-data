# Enumerated Types and Modeling Finite Value Sets

## 1. The Problem to Solve

In real-world systems, many attributes are only allowed to take **one value from a finite set of choices**:

- Order status: `CREATED`, `PAID`, `SHIPPED`, `DELIVERED`, `CANCELLED`.
- Priority level: `LOW`, `MEDIUM`, `HIGH`.
- Operation type or authentication method supported by the system.

If using `String`, developers might accidentally write `"SHPPED"` instead of `"SHIPPED"`. If using `int` constants, one might mistakenly pass a completely invalid number or confuse two groups of constants. Both approaches cause errors to only surface at runtime.

**`enum`**, introduced in Java 5 and still widely used in modern Java, lets you name and create a dedicated type for that value set:

```java
public enum OrderStatus {
    CREATED,
    PAID,
    SHIPPED,
    DELIVERED,
    CANCELLED
}
```

```java
OrderStatus status = OrderStatus.PAID;

if (status == OrderStatus.PAID) {
    System.out.println("Đơn hàng đã được thanh toán");
}

// Không biên dịch: "PAID" là String, không phải OrderStatus.
// OrderStatus invalid = "PAID";
```

You can think of the `OrderStatus` type as representing the set `{CREATED, PAID, SHIPPED, DELIVERED, CANCELLED}`. Each variable of type `OrderStatus` holds one element of this set (or `null` for a reference variable that has not been constrained as non-null). Thanks to this, the **compiler checks types**, the IDE suggests valid values, and the source code clearly expresses business semantics.

> **Lesson scope:** Focuses on enum features from Java 5 that remain useful: defining a closed value domain, attaching data/behavior, exhaustive checking with `switch`, representing subsets with `EnumSet`, mapping with `EnumMap`, and safe design when integrating APIs or persisting data. Examples use modern Java syntax where appropriate and explicitly note when a feature appeared after Java 5.

## 2. An Enum Is a Distinct Type, Not Just a Group of Constants

Each `enum` declaration creates a distinct **reference type**. Each name such as `OrderStatus.PAID` is a unique instance of that type within the scope of its corresponding class loader. Java creates and manages these instances; you cannot use `new OrderStatus()` to create additional values.

| Characteristic | Design Implication |
|---|---|
| Pre-declared set of constants | Valid cases are clearly visible in the source code. |
| Strong typing | Cannot assign a `PaymentStatus` to an `OrderStatus` variable even if both enums have constants with the same name. |
| Instance identity | Two values of the same enum can be compared using `==` or `!=`. |
| Supports fields and methods | A value has both a name and business metadata or behavior. |
| Integrates with `switch`, `EnumSet`, `EnumMap` | Easy to express branching, permission sets, and lookup maps. |

An enum implicitly extends `java.lang.Enum<E>`, so several methods are available out of the box:

```java
OrderStatus status = OrderStatus.SHIPPED;

System.out.println(status.name());     // SHIPPED
System.out.println(status.ordinal());  // 2, tính từ 0 theo thứ tự khai báo

OrderStatus parsed = OrderStatus.valueOf("PAID");
OrderStatus[] all = OrderStatus.values();

System.out.println(parsed == OrderStatus.PAID); // true
System.out.println(all.length);                 // 5
```

Distinguishing the roles of these methods:

- `name()` returns the **exact constant name** declared in code.
- `valueOf(String)` looks up a constant by exact name, **case-sensitively**; a nonexistent name throws `IllegalArgumentException`, and a `null` argument throws `NullPointerException`.
- `values()` returns an array containing the values in declaration order; it can be used for iteration, and each call returns a new array.
- `ordinal()` returns the declaration position, **and should only be used when the internal position is genuinely needed**. Inserting or reordering constants changes this position, so do not use it as a business code, database ID, or interchange format.
- `toString()` defaults to returning the constant name, though an enum can override it for display purposes. Do not assume `toString()` is a stable storage code.

Enum constants can be passed into methods, returned from methods, used as map keys, or serve as fields of objects just like other reference types.

## 3. Attaching Business Data and Keeping Enums Immutable

Enum values often need more information than just the constant name. For example, a payment status has a **stable interchange code** and indicates whether the workflow has ended:

```java
import java.util.Objects;

public enum PaymentStatus {
    PENDING("pending", false),
    PAID("paid", true),
    FAILED("failed", true),
    CANCELLED("cancelled", true);

    private final String externalCode;
    private final boolean terminal;

    PaymentStatus(String externalCode, boolean terminal) {
        this.externalCode = externalCode;
        this.terminal = terminal;
    }

    public String externalCode() {
        return externalCode;
    }

    public boolean isTerminal() {
        return terminal;
    }

    public static PaymentStatus fromExternalCode(String code) {
        Objects.requireNonNull(code, "code");

        for (PaymentStatus status : values()) {
            if (status.externalCode.equals(code)) {
                return status;
            }
        }

        throw new IllegalArgumentException(
                "Unsupported payment status: " + code);
    }
}
```

Usage example:

```java
PaymentStatus status = PaymentStatus.fromExternalCode("paid");
System.out.println(status == PaymentStatus.PAID); // true
System.out.println(status.isTerminal());          // true
System.out.println(status.externalCode());        // paid
```

**Design rationale:**

1. `PaymentStatus` instances exist globally across the application. `private final` fields give each value stable metadata, preventing one thread or request from modifying data and affecting all other requests.
2. An enum constructor cannot be called from external code to create an arbitrary status. Values are initialized alongside the constants.
3. The `externalCode` is separated from `name()`: if you rename the Java constant to improve the codebase, you can still preserve the data exchange contract.
4. `fromExternalCode` defines how the system handles unknown codes: **explicitly rejecting** them with an exception. For data coming from external systems, you may choose another policy (such as returning `Optional<PaymentStatus>`), but you should not silently treat an unrecognized code as a valid status.

For small enums with infrequent parsing, iterating over `values()` is simple and clear. If lookups happen very frequently, you can create an immutable `Map<String, PaymentStatus>` for fast lookup while checking for duplicate codes during initialization.

Note: `final` only prevents **reassigning the reference**. If a `final` field holds a mutable `List` or `Map`, the object is not necessarily immutable; you must make defensive copies and use unmodifiable collections. Avoid storing counters, sessions, request timestamps, or per-user data inside enum constants.

## 4. Putting Behavior in the Right Place

An enum can have regular methods, or each constant can have a different implementation. This is useful when all choices form a closed set and each choice has its own rule.

```java
public enum ArithmeticOperation {
    ADD {
        @Override
        public int apply(int left, int right) {
            return Math.addExact(left, right);
        }
    },
    MULTIPLY {
        @Override
        public int apply(int left, int right) {
            return Math.multiplyExact(left, right);
        }
    };

    public abstract int apply(int left, int right);
}
```

```java
int result = ArithmeticOperation.ADD.apply(4, 5); // 9
```

Each constant implements the same `apply` contract; the caller does not need its own `if/else` branching to choose the operation. `Math.addExact` and `Math.multiplyExact` (available since Java 8) throw an error on integer overflow instead of silently returning an incorrect result.

However, **not all behavior belongs in an enum**. When logic requires repositories, transactions, external APIs, or many frequently changing dependencies, place the processing in an appropriate service/strategy. The enum can act as a **selection key** for the service to determine the strategy; avoid turning each constant into a container for the entire business logic.

## 5. Exhaustive Branching with switch

When an action depends on **one** status, `switch` clearly expresses the cases of the finite set:

```java
public static String describe(OrderStatus status) {
    return switch (status) {
        case CREATED -> "Đơn mới";
        case PAID -> "Đã thanh toán";
        case SHIPPED -> "Đang vận chuyển";
        case DELIVERED -> "Đã giao";
        case CANCELLED -> "Đã hủy";
    };
}
```

This is a **switch expression** (standardized in Java 14), usable in Java 17 and later. When switching on an enum, you do not need to write `OrderStatus.PAID` in each branch; `case PAID` is sufficient.

A useful property of a switch expression is **exhaustiveness**: the compiler requires all enum cases to be handled or a `default` branch to be present. In the example, omitting `default` helps detect at compile time when a new constant is added without updating the handling branches. When constants have distinct business meanings, this is usually a better signal than a generic `default` masking the new case.

For `status == null`, the example will throw `NullPointerException`. API design should clearly specify whether `null` is valid; you can use `Objects.requireNonNull(status)` at the method boundary. Do not treat `null` as an enum state.

**When to use which approach?** If a rule is a natural, fixed property of each constant (such as `isTerminal()`), it can live in the enum. If the question depends on the context of a use case (such as UI wording or permissions of the currently logged-in user), a `switch` in the application layer is usually easier to maintain.

## 6. Single Value or a Set of Values: EnumSet

`OrderStatus` represents **one** status at a time. However, some attributes allow **multiple choices to coexist**, such as granted permissions. In that case, `EnumSet<E>` in `java.util` is a specialized collection for enum elements:

```java
import java.util.EnumSet;

enum Permission {
    READ, WRITE, EXPORT, AUDIT
}

EnumSet<Permission> permissions =
        EnumSet.of(Permission.READ, Permission.EXPORT);

boolean canExport = permissions.contains(Permission.EXPORT); // true
permissions.add(Permission.AUDIT);
permissions.remove(Permission.READ);

EnumSet<Permission> all = EnumSet.allOf(Permission.class);
EnumSet<Permission> none = EnumSet.noneOf(Permission.class);
EnumSet<Permission> copy = EnumSet.copyOf(permissions);
```

Explanation:

- `EnumSet.of(...)` creates a subset; the same permission cannot appear twice.
- `EnumSet.allOf(...)` and `noneOf(...)` create the full set and empty set; they work with `add`, `remove`, and `contains`.
- Iteration order follows the **declaration order** of the constants. Do not rely on that order as a business presentation order if it might change.
- `EnumSet` is very compact and efficient for sets of enum values, making it a better fit than manually handling integer bit flags. It is **mutable**, so when using it as configuration or returning it from an API, consider copying it and protecting it against unintended modification.
- `EnumSet` does not contain `null`; attempts to add `null` are rejected.

Clearly distinguish between these models:

| Need | Recommended Representation |
|---|---|
| An order has exactly one current status | `OrderStatus` |
| An account can have multiple permissions | `EnumSet<Permission>` |
| Need a table associating data with each status | `EnumMap<OrderStatus, V>` |

## 7. Using Enums as Keys with EnumMap

`EnumMap<K, V>` is optimized for cases where **all keys belong to the same enum**. It lets you express status-associated rules without concatenating strings to form keys:

```java
import java.util.EnumMap;

EnumMap<OrderStatus, String> labels =
        new EnumMap<>(OrderStatus.class);

labels.put(OrderStatus.CREATED, "Mới tạo");
labels.put(OrderStatus.PAID, "Đã thanh toán");
labels.put(OrderStatus.SHIPPED, "Đang giao");
labels.put(OrderStatus.DELIVERED, "Hoàn tất");
labels.put(OrderStatus.CANCELLED, "Đã hủy");

System.out.println(labels.get(OrderStatus.PAID)); // Đã thanh toán
```

`EnumMap` only accepts enum keys of the declared type, disallows `null` keys, and iterates over keys in declaration order. **Values** can be `null`, so `get(key) == null` is not enough to distinguish a missing key from a key mapped to null; if needed, also check `containsKey(key)`.

`EnumMap` is well suited for configurations, display prices, processing deadlines, or handler tables keyed by status. It is still a mutable `Map`; if exposing it outside a module boundary, consider providing a copy or an unmodifiable view.

## 8. Enums and Finite State Machine Modeling

A system often cares not only about **which states exist**, but also **which transitions between states are allowed**. An enum expresses the state domain; a dedicated function describes the valid transition edges.

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED
    SUBMITTED --> APPROVED
    SUBMITTED --> REJECTED
```

```java
public enum ReviewStatus {
    DRAFT,
    SUBMITTED,
    APPROVED,
    REJECTED;

    public boolean canTransitionTo(ReviewStatus next) {
        return switch (this) {
            case DRAFT -> next == SUBMITTED;
            case SUBMITTED -> next == APPROVED || next == REJECTED;
            case APPROVED, REJECTED -> false;
        };
    }
}
```

```java
ReviewStatus current = ReviewStatus.SUBMITTED;

if (!current.canTransitionTo(ReviewStatus.APPROVED)) {
    throw new IllegalStateException("Invalid status transition");
}
```

The `canTransitionTo` method is a **pure** rule: it only checks the current and next state pair and does not write to the database itself. When updating the actual state, the application service still must check permissions, business conditions, and handle concurrency conflicts if multiple requests modify the same record simultaneously. An enum does not guarantee atomicity of an update operation on its own.

If state transitions vary by configuration or depend on many types of actors, extract the rules into a dedicated component instead of embedding everything in the enum.

## 9. API Boundaries, Persisted Data, and Evolvability

Enum values can be part of an internal Java contract or interchange data across multiple systems. These two scenarios require different handling.

**Within the same Java application:** prefer passing the enum type directly, such as `updateStatus(OrderStatus next)`. The compiler helps prevent passing the wrong type.

**When exchanging JSON, messages, or database records:** clearly choose the external representation and conversion method:

```java
String storedCode = PaymentStatus.PAID.externalCode(); // "paid"
PaymentStatus restored = PaymentStatus.fromExternalCode(storedCode);
```

Several contract stability principles:

1. **Do not store `ordinal()`.** Adding, removing, or reordering constants can give old numbers new meanings.
2. **Consider `name()` carefully when data leaves the codebase.** Constant names are convenient, but renaming them affects payloads or persisted records. Use an explicit code like `externalCode` if an independent lifecycle is needed.
3. **Define how unknown values are handled.** An API consumer might not yet be upgraded when the sender adds a new status. Decide explicitly: reject, return a structured error, or map to an `UNKNOWN` status if the business domain truly accepts it. Do not automatically turn every invalid value into `UNKNOWN` if doing so masks data errors.
4. **Distinguish between constant names, display labels, and interchange codes.** Vietnamese labels or `toString()` text may be localized or changed per product; they should not be used as stable keys.
5. **Configure serializers/ORMs according to the actual contract.** For example, JPA `@Enumerated(EnumType.STRING)` persists the **constant name**, not `externalCode` automatically. Storing a custom code requires an appropriate converter (such as `AttributeConverter`).

**Adding an enum constant** is a change to the business value set. Usage sites need to be reviewed: `switch` statements, transition checks, access permissions, DB mappings, and API clients. Do not assume adding a constant is a backward-compatible change for every consumer.

## 10. When Should You Choose an Enum and When Should You Not?

| Good Fit for Enum | Consider Another Approach |
|---|---|
| Message types, processing roles, or priorities with a catalog controlled by source code | Product catalogs, locations, or partners frequently added by users or administrators |
| Workflows with a finite, well-defined set of states | States defined dynamically at will by plugins or external services |
| Choice-based rules that are reasonably small and stable | Objects with their own lifecycle and mutable data that must be persisted or managed independently |
| Fixed permission sets that need to be combined using `EnumSet` | Dynamic permission systems with complex conditions, scopes, and policies |

**Common mistakes:**

- Using `ordinal()` as an ID or interchange value because it currently looks compact.
- Keeping per-request mutable data in an enum field, causing the entire program to share that state.
- Calling `valueOf()` directly on input data without defining how invalid values are reported.
- Assuming `null` is an enum case and forgetting to design boundary handling.
- Using one overly large enum to lump multiple distinct value domains together; name each type after a single business concept.
- Using `EnumSet` to represent a status that **can only have one value**, or using a single enum to express **multiple simultaneous choices**.
- Relying on `values()` order for business priority order, even though declaration order can change.

## 11. Practice Exercise

**Scenario:** A document review service has four states: `DRAFT`, `SUBMITTED`, `APPROVED`, `REJECTED`. When newly created, a document is `DRAFT`; the author can only submit from `DRAFT`; the reviewer can approve or reject from `SUBMITTED`.

Complete the following steps in order:

1. Declare `enum ReviewStatus` and write `canTransitionTo(ReviewStatus next)` returning `true` only for the three valid transition edges. Compare with the example in Section 8.
2. Write a `switch expression` to display a message for all four states; intentionally add an `ARCHIVED` state to observe the compiler requiring the new case to be handled upon recompilation.
3. Declare `enum ReviewerPermission { VIEW, SUBMIT, APPROVE, REJECT }`. Use `EnumSet` to represent the permissions a role is allowed to perform and check `contains(APPROVE)`.
4. Attach stable external codes (`"draft"`, `"submitted"`, `"approved"`, `"rejected"`) to each state. Write a method to convert from code to enum and test behavior when the code does not exist.

**Self-check criteria:** Valid cases are represented directly by enum types; no magic strings in status logic; `ordinal()` is not used for storage; enums hold no mutable per-request data; adding a new status forces developers to review handling branches.

## 12. Takeaways

An enum is a way to model a **finite, source-code-controlled value domain** with type safety. When you need a single value, use the enum type itself; when you need a set of values, use `EnumSet`; when you need a mapping from an enum to data, use `EnumMap`. Keep immutable metadata and small, stable behavior close to the constants; keep context-dependent logic in the application layer. At system boundaries, define interchange codes and policies for invalid values rather than relying on `ordinal()` or Java constant names that may be renamed.

**Official references for deeper lookup:**

- [Java API — `Enum`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Enum.html)
- [Java API — `EnumSet`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumSet.html)
- [Java API — `EnumMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumMap.html)
- [Java Language Specification — Enum Classes](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.9)
