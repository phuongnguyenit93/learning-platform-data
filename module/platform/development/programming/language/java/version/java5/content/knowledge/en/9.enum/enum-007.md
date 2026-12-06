# Enums Implementing Interfaces

## 1. Why Would an Enum Need to Implement an Interface?

**Enums** were introduced in Java 5 to represent a finite, strongly typed set of constants, such as order statuses, priority levels, or operation types. In modern Java, enums remain useful because each constant is an object that can carry its own data and behavior.

An enum can implement (`implements`) one or more **interfaces**. As a result, enum constants can be passed to APIs that work with a *shared behavioral contract*, without needing to depend on a concrete enum type.

For example, a system needs every status to have a stable code for display or exchange with external systems:

```java
interface HasCode {
    String code();
}

enum TicketStatus implements HasCode {
    OPEN("O"),
    IN_PROGRESS("P"),
    CLOSED("C");

    private final String code;

    TicketStatus(String code) {
        this.code = code;
    }

    @Override
    public String code() {
        return code;
    }
}

public class Demo {
    static void printCode(HasCode item) {
        System.out.println(item.code());
    }

    public static void main(String[] args) {
        TicketStatus status = TicketStatus.IN_PROGRESS;
        printCode(status); // P
    }
}
```

`TicketStatus` is both an **enum type** with three valid values and satisfies the `HasCode` **interface type**. The `printCode()` method only cares that the object provides `code()`.

General syntax:

```java
enum TenEnum implements GiaoDienA, GiaoDienB {
    HANG_1, HANG_2;
    // Các trường và phương thức nếu cần
}
```

Important language rules:

- Every enum implicitly extends `java.lang.Enum<TenEnum>`; an enum cannot `extends` another class, but it can `implements` multiple interfaces.
- Methods implementing an interface contract must have the exact signature and valid access visibility; typically `public`. Use `@Override` to catch mistakes at compile time.
- If fields, constructors, or methods follow the constant list, terminate the constant list with `;`. Enum constructors cannot be `public` or `protected`.
- Enum constants are created and managed by the JVM; application code cannot create new constants with `new`.

## 2. Two Ways to Provide Behavior for an Interface

Constants can **share a single implementation** or **provide different implementations**.

### 2.1. Shared Method at the Enum Level

In the `TicketStatus` example, all constants share the method:

```java
@Override
public String code() {
    return code;
}
```

The difference lies in the `code` data passed into the constructor. This approach fits when constants only differ in *parameters* or *immutable data*. There is no need to repeat the same method for each constant.

### 2.2. Per-Constant Method

When behavior genuinely differs, Java allows placing a class body immediately after the constant name (*constant-specific class body*). For example, an enum implementing the standard `IntBinaryOperator` interface for calculations:

```java
import java.util.function.IntBinaryOperator;

enum Calculation implements IntBinaryOperator {
    ADD {
        @Override
        public int applyAsInt(int left, int right) {
            return Math.addExact(left, right);
        }
    },
    MAX {
        @Override
        public int applyAsInt(int left, int right) {
            return Math.max(left, right);
        }
    };
}

public class CalculationDemo {
    static int execute(IntBinaryOperator operation, int a, int b) {
        return operation.applyAsInt(a, b);
    }

    public static void main(String[] args) {
        System.out.println(execute(Calculation.ADD, 8, 5)); // 13
        System.out.println(execute(Calculation.MAX, 8, 5)); // 8
    }
}
```

`IntBinaryOperator` is a functional interface in `java.util.function`, added in Java 8 and still commonly used. `Math.addExact()` also arrived in Java 8 and throws `ArithmeticException` if `int` addition overflows. This is an example of combining the Java 5 enum foundation with modern Java APIs.

Each constant `ADD` and `MAX` supplies its own algorithm for the same `applyAsInt` contract. `execute()` does not need `if` or `switch` to distinguish constants. If there is no shared implementation of an abstract method, constants with their own bodies must supply the required implementation; otherwise a compile-time error occurs.

| Criterion | Shared Implementation | Per-Constant Implementation |
| --- | --- | --- |
| Behavior | Same algorithm, different data | Different algorithms |
| Location | Inside the main body of the enum | Inside `{ ... }` of each constant |
| Best suited for | Fixed codes, labels, configuration | Calculation rules, fixed behaviors |
| Watch out for | Avoid creating an overly long `switch` to describe too many differences | Avoid duplicating identical logic that differs by only one parameter |

## 3. One Interface Can Unify Multiple Different Enums

Business modules may have their own event sets yet all need audit logging. An interface allows accepting them through a single contract:

```java
interface AuditEvent {
    String code();
}

enum AccountEvent implements AuditEvent {
    SIGN_IN("account.sign_in"),
    SIGN_OUT("account.sign_out");

    private final String code;

    AccountEvent(String code) {
        this.code = code;
    }

    @Override
    public String code() {
        return code;
    }
}

enum OrderEvent implements AuditEvent {
    CREATED("order.created"),
    CANCELLED("order.cancelled");

    private final String code;

    OrderEvent(String code) {
        this.code = code;
    }

    @Override
    public String code() {
        return code;
    }
}

public class AuditDemo {
    static void record(AuditEvent event) {
        System.out.println("Audit: " + event.code());
    }

    public static void main(String[] args) {
        record(AccountEvent.SIGN_IN); // Audit: account.sign_in
        record(OrderEvent.CREATED);   // Audit: order.created
    }
}
```

In this design, `AccountEvent` and `OrderEvent` still keep separate constant sets per domain. Both implement `AuditEvent`, so `record(AuditEvent)` accepts both without special type checks.

External codes like `"account.sign_in"` may need to remain stable for compatibility with persisted data. If `name()` is used as the interchange code, renaming a Java constant can break compatibility; if `ordinal()` is used, reordering constant declarations can corrupt data. A dedicated `code` field keeps the external contract under control.

This is **interface-based polymorphism**: multiple distinct enums provide shared behavior without merging all values into one giant enum.

## 4. Implementing Multiple Interfaces and Using `default` Methods

An enum can implement multiple contracts. For instance, one contract provides an ID and another provides a description:

```java
interface Identified {
    String id();
}

interface Described {
    String description();
}

enum Severity implements Identified, Described {
    LOW("L", "Thấp"),
    HIGH("H", "Cao");

    private final String id;
    private final String description;

    Severity(String id, String description) {
        this.id = id;
        this.description = description;
    }

    @Override
    public String id() {
        return id;
    }

    @Override
    public String description() {
        return description;
    }
}
```

Since Java 8, interfaces can define `default` methods, allowing small pieces of logic to be shared without repeating them across multiple enums:

```java
interface LabeledCode {
    String code();

    default String displayCode() {
        return "[" + code() + "]";
    }
}

enum ProcessState implements LabeledCode {
    READY("READY"),
    FAILED("FAILED");

    private final String code;

    ProcessState(String code) {
        this.code = code;
    }

    @Override
    public String code() {
        return code;
    }
}

// ProcessState.READY.displayCode() trả về "[READY]".
```

If two interfaces both provide a `default` method with the same signature and an inheritance conflict occurs, the enum must resolve the conflict, typically by overriding that method itself.

## 5. Interface Types Do Not Replace All Enum Capabilities

When a reference is declared with an interface type, you can only call methods present in that contract directly. Enum-specific methods do not automatically appear on the interface:

```java
AuditEvent event = AccountEvent.SIGN_IN;
System.out.println(event.code()); // account.sign_in

// event.name();              // Lỗi biên dịch: AuditEvent không khai báo name()
// AuditEvent.values();       // Lỗi biên dịch: interface không có values()
// AuditEvent.valueOf("..."); // Không có phương thức như enum cụ thể

System.out.println(AccountEvent.SIGN_IN.name()); // SIGN_IN
System.out.println(AccountEvent.values().length); // 2
```

`values()` and `valueOf(String)` are provided on **each concrete enum type**, not on the interfaces an enum implements. If an API needs to enumerate the constants of an enum, it must know that exact enum type or be given the corresponding `Class` object to use appropriate reflection APIs.

The two enum-optimized collections also require a **concrete enum type**:

```java
import java.util.EnumMap;
import java.util.EnumSet;

EnumSet<AccountEvent> watched = EnumSet.of(
    AccountEvent.SIGN_IN, AccountEvent.SIGN_OUT
);

EnumMap<AccountEvent, Integer> counts =
    new EnumMap<>(AccountEvent.class);
counts.put(AccountEvent.SIGN_IN, 1);

// EnumSet<AuditEvent> invalid; // AuditEvent chỉ là interface
// EnumMap<AuditEvent, Integer> invalid;
```

`EnumSet<E>` and `EnumMap<K, V>` require the element or key type parameter to be an enum type. Therefore, you cannot declare them with `AuditEvent`, even if every runtime object is an enum. If you need a collection of different enums implementing a shared interface, use standard collections such as `List<AuditEvent>` or `Set<AuditEvent>`.

For constants of the **same enum type**, the `==` operator is a valid and generally preferred comparison because each constant is a unique object:

```java
boolean same = AccountEvent.SIGN_IN == AccountEvent.SIGN_IN; // true
```

Do not generalize this property to wrapper classes like `Integer`, where `==` on two references does not represent value equality.

## 6. Choosing the Right Design in Modern Java

| Need | Design Approach | Reason |
| --- | --- | --- |
| Fixed value set all providing a code/label | Enum with immutable fields, implementing an interface | Clear contract, minimal code duplication |
| Each value has a distinct algorithm | Enum implementing an interface, constants overriding methods | Polymorphism, avoids scattered conditionals |
| Multiple enums across domains need a shared API | Common interface implemented by each enum | Preserves boundaries of each domain |
| Behavior depends on external services or per-request data | Managed strategy/service with dependency injection | Enums should not hold per-request mutable state |
| Code needs to be persisted in a DB or exchanged via API | Explicitly declared stable code field | Avoids relying on constant names or declaration order |
| Need `EnumSet` or `EnumMap` | Use concrete enum types | These collections require an enum type constraint |

**Avoid placing per-request mutable state in enum fields.** Enum constants are shared across the application; mutable state will cause logic bugs or concurrency issues if not carefully managed. These examples use `private final` fields and methods that do not mutate constant state. For operations with dependencies such as database access, service calls, or dynamic configuration, consider moving behavior into a service/strategy class.

Enums implementing interfaces work best when the **set of choices is fixed** and the **behavioral contract is stable**. If constants only differ by a label, a data field and shared method are usually sufficient; creating per-constant bodies is unnecessary.

## 7. Practice Exercises

**Exercise 1 — Shared method:** Create an interface `CodeLabel` with `String code()` and an enum `PaymentState` containing `PENDING("P")`, `PAID("D")`, `FAILED("F")`. Write a function accepting `CodeLabel` and printing its code. Verify `PaymentState.PAID` outputs `D`.

**Exercise 2 — Per-constant behavior:** Create an enum `NumberOperation implements IntBinaryOperator` with `MULTIPLY` (using `Math.multiplyExact`) and `MIN` (using `Math.min`). Write a function taking `IntBinaryOperator` and two integers; inputs `(6, 4)` produce `24` and `4` respectively.

**Exercise 3 — Multiple enums sharing an interface:** Create `UserEvent` and `InvoiceEvent`, each having a stable code and implementing `DomainEvent { String code(); }`. Write `publish(DomainEvent event)` accepting both types. Explain why `EnumSet<DomainEvent>` is invalid.

When reviewing your solution, ask three questions: is the method implemented **at the enum level or per constant**; does the API see **the enum type or the interface type**; and is the stored data truly **immutable state of a constant**?

**Takeaway:** The ability for enums to implement interfaces has existed since Java 5 and remains a useful design foundation. It combines type-safe constant sets with polymorphism and works smoothly with modern APIs such as `java.util.function`, `default` methods, `EnumSet`, and `EnumMap` when appropriate.
