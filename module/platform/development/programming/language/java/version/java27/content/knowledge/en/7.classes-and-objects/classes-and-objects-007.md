# Enum with Data, Behavior, and Finite-State Models in Java 27

In Java, an `enum` defines a type with a **finite, named set of values known at compile time**. Each value is a unique object of that enum type. Beyond naming states or options, an enum can carry data, declare methods, and organize state transition rules.

This article belongs to the **Classes and Objects** chapter of Java 27. The content uses capabilities officially supported in current Java, including enums, `switch` expressions, `EnumSet`, and `EnumMap`; no preview flags are needed.

## 1. When should you use an enum?

Suppose an order management application accepts only these states:

- `NEW`: newly created;
- `CONFIRMED`: confirmed;
- `PAID`: paid;
- `SHIPPED`: shipped;
- `COMPLETED`: completed;
- `CANCELED`: canceled.

If `String` is used for every state, developers might accidentally pass `"PAYED"`, `"paid"`, or an undefined string. With an enum:

```java
enum OrderState {
    NEW,
    CONFIRMED,
    PAID,
    SHIPPED,
    COMPLETED,
    CANCELED
}

OrderState current = OrderState.NEW;

if (current == OrderState.NEW) {
    System.out.println("New order created");
}
```

The compiler recognizes the `OrderState` type, IDEs can suggest valid values, and passing arguments to a method expecting `OrderState` is type-checked at compile time.

Enums are especially well suited for closed sets of concepts, such as days of the week, permissions within an application, operation kinds, processing outcomes, or workflow states. They are less suitable if the value set grows continuously from configuration or a database without redeploying the program.

## 2. An enum is a special kind of class

Basic syntax:

```java
public enum Priority {
    LOW,
    MEDIUM,
    HIGH
}
```

Enum constants are separated by commas. The semicolon after the last constant can be omitted when the enum declares no other members. When declaring fields, constructors, or methods below the constant list, place a `;` before the member declarations.

```java
enum Priority {
    LOW,
    MEDIUM,
    HIGH;

    public boolean isUrgent() {
        return this == HIGH;
    }
}
```

Key characteristics:

| Characteristic | Meaning |
|---|---|
| Each constant is an instance | `Priority.HIGH` is a unique object of the enum |
| Closed set of instances | Cannot instantiate additional values via `new Priority(...)` |
| Direct superclass | Every enum `E` implicitly extends `java.lang.Enum<E>` |
| Inheritance | Cannot declare `extends` for another class; an enum can `implements` interfaces |
| Behavior | Can have fields, constructors, methods, initializers, and per-constant behavior |
| Comparison | Can use `==` and `!=` to compare enum constants |
| Nested declarations | Member enums and local enums are treated as static per language rules |

An enum cannot be explicitly declared `final`, `abstract`, `sealed`, or `non-sealed`. Under JLS Java 27, an enum without constant-specific class bodies is **implicitly final**; an enum with at least one constant having a class body is **implicitly sealed**, with its permitted subclasses being the anonymous classes attached to those constants. In both cases, external code cannot extend the enum's set of constants.

### 2.1. Comparing enum constants

```java
Priority priority = Priority.HIGH;

System.out.println(priority == Priority.HIGH);    // true
System.out.println(priority.equals(Priority.HIGH)); // true
```

`==` fits enums well because there cannot be two distinct instances representing the same constant. When a value might be `null`, `Priority.HIGH == priority` is also null-safe, whereas `priority.equals(...)` can throw `NullPointerException`.

## 3. Enums carrying data via fields and constructors

An enum is not merely a list of names. Each constant can pass arguments to a constructor to initialize its own data.

```java
public enum Priority {
    LOW("Low", 3),
    MEDIUM("Medium", 2),
    HIGH("High", 1);

    private final String label;
    private final int sortOrder;

    Priority(String label, int sortOrder) {
        this.label = label;
        this.sortOrder = sortOrder;
    }

    public String label() {
        return label;
    }

    public int sortOrder() {
        return sortOrder;
    }
}
```

Usage:

```java
Priority priority = Priority.HIGH;

System.out.println(priority.label());      // High
System.out.println(priority.sortOrder());  // 1
```

During enum class initialization, Java creates the constants in declaration order. Each constant passes its arguments to the matching constructor. Each enum constant is initialized only once in the lifetime of its corresponding class.

### 3.1. Why are enum constructors not public?

An enum constructor cannot be declared `public` or `protected`. If no access modifier is written, an enum constructor defaults to `private`; you may write `private` explicitly to make the intent clear.

```java
enum TaxRate {
    STANDARD(0.10),
    REDUCED(0.05);

    private final double rate;

    private TaxRate(double rate) {
        this.rate = rate;
    }

    public double rate() {
        return rate;
    }
}
```

Preventing instantiation with `new` ensures the set of instances always matches the declared constant list.

### 3.2. Preferring immutable data

Usually, fields holding enum constant attributes should be declared `private final`. Enum objects are shared widely, so mutable fields cause confusion and easily lead to concurrency issues.

**Avoid designs like this:**

```java
enum BadStatus {
    PAID;

    int currentOrderAmount; // should not store per-order data
}
```

`BadStatus.PAID` is a single object shared across all orders; its `currentOrderAmount` field would be shared among orders. **Per-order** data belongs on the order object. An enum should only hold data **intrinsic to the state kind itself**, such as a code, label, or shared rule.

### 3.3. Initialization caveats

Do not design an enum constructor or instance initializer to depend on an uninitialized static field of the same enum. Java restricts references to static fields during enum construction to prevent initialization cycles.

Simple fixed fields passed via the constructor like `label` and `sortOrder` form an easy-to-follow design. Complex static lookup tables should be built after enum constants are ready, in an appropriate static initializer or in a separate class.

## 4. Methods and shared enum behavior

An enum can declare methods just like an ordinary class. A method can read a constant's fields, compute based on the current constant, or return another value.

For example, grouping user permissions:

```java
enum Role {
    VIEWER,
    EDITOR,
    ADMIN;

    public boolean canEdit() {
        return this == EDITOR || this == ADMIN;
    }

    public boolean canManageUsers() {
        return this == ADMIN;
    }
}
```

Usage:

```java
Role role = Role.EDITOR;

System.out.println(role.canEdit());        // true
System.out.println(role.canManageUsers()); // false
```

This keeps simple rules close to the data type they describe. However, rules that depend on a database, configuration, or per-user information should live in an appropriate service or domain object so the enum does not turn into a class containing all application logic.

### 4.1. Enums implementing interfaces

An enum can implement interfaces to participate in a shared API:

```java
interface Labeled {
    String label();
}

enum PaymentMethod implements Labeled {
    CARD("Card"),
    BANK_TRANSFER("Bank Transfer"),
    CASH("Cash");

    private final String label;

    PaymentMethod(String label) {
        this.label = label;
    }

    @Override
    public String label() {
        return label;
    }
}
```

This is useful when multiple distinct enums need to support the same behavior, such as `label()`, `code()`, or `description()`.

## 5. Per-constant behavior

Each enum constant can declare a *constant-specific class body*, overriding methods declared in the enum. This is a polymorphic approach that avoids long `if` or `switch` chains when each constant has its own algorithm.

```java
enum Operation {
    ADD {
        @Override
        double apply(double left, double right) {
            return left + right;
        }
    },
    SUBTRACT {
        @Override
        double apply(double left, double right) {
            return left - right;
        }
    },
    MULTIPLY {
        @Override
        double apply(double left, double right) {
            return left * right;
        }
    },
    DIVIDE {
        @Override
        double apply(double left, double right) {
            if (right == 0.0) {
                throw new IllegalArgumentException("Divisor must be non-zero");
            }
            return left / right;
        }
    };

    abstract double apply(double left, double right);
}
```

Usage:

```java
double result = Operation.MULTIPLY.apply(6, 7);
System.out.println(result); // 42.0
```

Because the enum declares `abstract double apply(...)`, **every constant** must have a class body implementing this method. Forgetting to implement it on any constant triggers a compiler error.

A constant-specific class body cannot declare its own constructor. It is a special anonymous class generated by Java to implement the constant's behavior. New methods declared solely inside one constant's class body do not become callable via the general enum type; declare the method on the enum and override it if callers need to invoke it.

**Choosing an implementation style:**

- A few shared rules or simple choices: use a method with a `switch` expression.
- Each constant has a relatively independent algorithm: consider constant-specific methods.
- Large business rules that change often or require many dependencies: consider extracting logic into a separate class/service.

## 6. Built-in enum methods

For an enum `Priority`, Java implicitly generates `Priority.values()` and `Priority.valueOf(String)`. In addition, constants inherit methods from `java.lang.Enum`.

| Method | Purpose | Notes |
|---|---|---|
| `Priority.values()` | Obtains an array containing all constants in declaration order | Each call returns a new array |
| `Priority.valueOf("HIGH")` | Looks up a constant by its **exact declared name** | Case-sensitive; throws `IllegalArgumentException` if not found |
| `name()` | Gets the constant name exactly as written in source code | Not a display label for end users |
| `ordinal()` | Zero-based position of the constant | Unsuitable as a stable ID in stored data |
| `toString()` | Descriptive string for the constant | Can be overridden; default typically matches `name()` |
| `getDeclaringClass()` | Gets the declaring enum class | Useful when constants have constant-specific class bodies |

Example:

```java
for (Priority priority : Priority.values()) {
    System.out.printf("%s: %s%n", priority.name(), priority.label());
}

Priority parsed = Priority.valueOf("MEDIUM");
System.out.println(parsed == Priority.MEDIUM); // true
```

Calling `Priority.valueOf("medium")` throws `IllegalArgumentException`; `valueOf(null)` throws `NullPointerException`. If input comes from users or external APIs, handle invalid input intentionally.

### 6.1. Distinguishing technical names from durable data codes

`name()` is tied directly to the constant identifier in source code. If used as a value stored in a database or API contract, renaming the constant can break persisted data.

You can declare a separate stable code:

```java
enum ShippingSpeed {
    STANDARD("standard", "Standard"),
    EXPRESS("express", "Express");

    private final String code;
    private final String label;

    ShippingSpeed(String code, String label) {
        this.code = code;
        this.label = label;
    }

    public String code() {
        return code;
    }

    public String label() {
        return label;
    }

    public static java.util.Optional<ShippingSpeed> fromCode(String input) {
        if (input == null) {
            return java.util.Optional.empty();
        }

        for (ShippingSpeed value : values()) {
            if (value.code.equalsIgnoreCase(input.strip())) {
                return java.util.Optional.of(value);
            }
        }
        return java.util.Optional.empty();
    }
}
```

For public APIs, codes like `"standard"` and `"express"` form part of the data contract; if changed, a compatibility and data migration plan is needed.

**Do not use `ordinal()` to generate business codes or database IDs.** Inserting or reordering constants alters ordinals.

## 7. Combining enums with switch expressions

One benefit of enums is that `switch` can enumerate all cases exhaustively. Since Java 14, `switch` expressions are a finalized feature and work seamlessly in Java 27.

```java
enum TrafficLight {
    RED, YELLOW, GREEN
}

String instruction(TrafficLight light) {
    return switch (light) {
        case RED -> "Stop";
        case YELLOW -> "Prepare to stop";
        case GREEN -> "Go";
    };
}
```

Because every constant of `TrafficLight` has a corresponding branch, the `switch` expression here is **exhaustive** (covering all enum values). No `default` branch is required merely to make this example compile.

When adding a new constant, such as `FLASHING_YELLOW`, without adding a handling branch, recompiling the code catches the unhandled case. This is why it is usually better to list states explicitly rather than placing a catch-all `default`.

For `null`, a `switch` like the one above normally throws `NullPointerException`. Check for `null` before switching on state, or use `case null` when you genuinely intend to handle that case.

If a branch needs multiple statements, use a block and `yield` to return the branch result:

```java
String text = switch (TrafficLight.GREEN) {
    case RED -> "Stop";
    case YELLOW -> "Wait";
    case GREEN -> {
        String message = "Go";
        yield message;
    }
};
```

## 8. EnumSet and EnumMap for finite state sets

The Java Collections Framework includes two specialized data structures for enums. They help express permissions, event sets, and rule tables efficiently and in a type-safe manner.

### 8.1. EnumSet: a set of enum constants

`EnumSet<E>` is a specialized `Set` for a single enum type. It is typically backed by bit vectors, making it ideal for permission sets or valid action sets.

```java
import java.util.EnumSet;

enum Permission {
    READ, WRITE, DELETE, APPROVE
}

class PermissionDemo {
    public static void main(String[] args) {
        EnumSet<Permission> editor =
                EnumSet.of(Permission.READ, Permission.WRITE);

        editor.add(Permission.APPROVE);

        System.out.println(editor.contains(Permission.DELETE));  // false
        System.out.println(editor.contains(Permission.APPROVE)); // true
    }
}
```

Common factory methods:

| Method | Meaning |
|---|---|
| `EnumSet.noneOf(Permission.class)` | Creates an empty set knowing the enum type |
| `EnumSet.allOf(Permission.class)` | Creates a set containing all constants |
| `EnumSet.of(READ, WRITE)` | Creates a set from specific constants |
| `EnumSet.range(READ, DELETE)` | Creates a set over a declaration-order range, inclusive of both endpoints |
| `EnumSet.copyOf(existing)` | Copies an existing enum set |

`EnumSet` is **mutable**, rejects `null` elements, and is not synchronized when multiple threads access it and one modifies it. If returning an internal set to external code, consider making a copy or returning an unmodifiable `Set`.

### 8.2. EnumMap: lookup table keyed by enum

`EnumMap<K, V>` specializes in using enums as keys. Keys belong to a specific enum type and are iterated in declaration order; this structure fits mappings from states to configuration data or allowed event sets.

```java
import java.util.EnumMap;
import java.util.EnumSet;

enum State {
    NEW, PROCESSING, DONE
}

enum Action {
    START, FINISH, CANCEL
}

class ActionTableDemo {
    public static void main(String[] args) {
        EnumMap<State, EnumSet<Action>> allowed =
                new EnumMap<>(State.class);

        allowed.put(State.NEW, EnumSet.of(Action.START, Action.CANCEL));
        allowed.put(State.PROCESSING, EnumSet.of(Action.FINISH, Action.CANCEL));
        allowed.put(State.DONE, EnumSet.noneOf(Action.class));

        boolean canStart = allowed.get(State.NEW).contains(Action.START);
        System.out.println(canStart); // true
    }
}
```

`EnumMap` rejects `null` keys, though it accepts `null` values. It is itself mutable and unsynchronized. Notably, `Map.copyOf(allowed)` only creates an unmodifiable outer map structure; the `EnumSet` instances held inside can still be mutated if references remain. To make a rule table truly immutable, handle the nested set values inside the map as well.

## 9. What is a finite-state model?

A *finite-state machine* (FSM) describes an entity that has:

1. A finite set of states.
2. A set of events or input signals.
3. A rule transitioning from the current state to the next state.
4. An initial state and, if needed, terminal states.
5. Guards and side-effect actions tied to business logic.

The transition rule can be expressed as:

```text
nextState = transition(currentState, event)
```

In an order management application, enums define **possible states and events**; the current state of **each individual order** resides in that order object.

### 9.1. Defining transition rules

Consider the following order flow:

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> CONFIRMED: CONFIRM
    NEW --> CANCELED: CANCEL
    CONFIRMED --> PAID: PAY
    CONFIRMED --> CANCELED: CANCEL
    PAID --> SHIPPED: SHIP
    SHIPPED --> COMPLETED: DELIVER
    COMPLETED --> [*]
    CANCELED --> [*]
```

`COMPLETED` and `CANCELED` are terminal states in this example model. Business rules may differ in real systems: many platforms also allow refunds, post-payment cancellations, or returns; in those cases, add the corresponding states and events.

Transition table:

| Current state | Event | Next state |
|---|---|---|
| `NEW` | `CONFIRM` | `CONFIRMED` |
| `NEW` | `CANCEL` | `CANCELED` |
| `CONFIRMED` | `PAY` | `PAID` |
| `CONFIRMED` | `CANCEL` | `CANCELED` |
| `PAID` | `SHIP` | `SHIPPED` |
| `SHIPPED` | `DELIVER` | `COMPLETED` |

Any state/event pair not present in the table is invalid in this model.

### 9.2. Complete runnable example on Java 27

Save the contents below into `OrderFlowDemo.java`. The example uses two enums, a class holding the current state, and a method controlling every transition.

```java
import java.util.Objects;

enum OrderEvent {
    CONFIRM,
    PAY,
    SHIP,
    DELIVER,
    CANCEL
}

enum OrderState {
    NEW,
    CONFIRMED,
    PAID,
    SHIPPED,
    COMPLETED,
    CANCELED;

    public boolean isTerminal() {
        return this == COMPLETED || this == CANCELED;
    }

    public OrderState transition(OrderEvent event) {
        Objects.requireNonNull(event, "event");

        return switch (this) {
            case NEW -> switch (event) {
                case CONFIRM -> CONFIRMED;
                case CANCEL -> CANCELED;
                default -> throw invalidTransition(event);
            };
            case CONFIRMED -> switch (event) {
                case PAY -> PAID;
                case CANCEL -> CANCELED;
                default -> throw invalidTransition(event);
            };
            case PAID -> switch (event) {
                case SHIP -> SHIPPED;
                default -> throw invalidTransition(event);
            };
            case SHIPPED -> switch (event) {
                case DELIVER -> COMPLETED;
                default -> throw invalidTransition(event);
            };
            case COMPLETED, CANCELED ->
                    throw invalidTransition(event);
        };
    }

    private IllegalStateException invalidTransition(OrderEvent event) {
        return new IllegalStateException(
                "Cannot execute " + event + " when state is " + this
        );
    }
}

public class OrderFlowDemo {
    private OrderState state = OrderState.NEW;

    public OrderState state() {
        return state;
    }

    public void dispatch(OrderEvent event) {
        // Update only after computing a valid state.
        state = state.transition(event);
    }

    public static void main(String[] args) {
        OrderFlowDemo order = new OrderFlowDemo();

        System.out.println(order.state());
        order.dispatch(OrderEvent.CONFIRM);
        System.out.println(order.state());
        order.dispatch(OrderEvent.PAY);
        System.out.println(order.state());
        order.dispatch(OrderEvent.SHIP);
        System.out.println(order.state());
        order.dispatch(OrderEvent.DELIVER);
        System.out.println(order.state());
        System.out.println(order.state().isTerminal());
    }
}
```

Compile and run:

```bash
javac OrderFlowDemo.java
java OrderFlowDemo
```

Output:

```text
NEW
CONFIRMED
PAID
SHIPPED
COMPLETED
true
```

If `order.dispatch(OrderEvent.PAY)` is called while the state is still `NEW`, `transition` throws `IllegalStateException` and the `state` field is not assigned a new state.

**Why is this design useful?**

- The `OrderState` enum holds a closed set of states and core transition rules.
- The `OrderEvent` enum defines type-safe event kinds.
- Each `OrderFlowDemo` object holds the per-order current state.
- The `dispatch` method centralizes state updates, avoiding scattered ad-hoc state mutations.
- The `switch` expression enumerates states exhaustively; when adding a new state, the compiler helps locate missing branches.

The example above illustrates an **in-memory, sequential** FSM. A real system must add persistent storage, transactions, concurrency control, and corresponding business rules.

### 9.3. Transition guards and side effects

In practice, knowing only the state and event may not suffice. For example, `PAY` should succeed only if the payment transaction has been verified by the system. `SHIP` might need to verify address and inventory.

Distinguish between:

- **Transition rule:** which state and event pairs are allowed, and what the next state is.
- **Guard:** a business condition that must hold true before transitioning.
- **Action:** a side effect upon successful transition, such as recording history or emitting an integration event.

Example adding a guard:

```java
public void confirmPayment(boolean paymentVerified) {
    if (!paymentVerified) {
        throw new IllegalStateException("Payment has not been verified");
    }

    dispatch(OrderEvent.PAY);
}
```

This method assumes it sits inside the order management class from the previous example. The guard checks payment proof, while `dispatch` verifies whether the current state allows the `PAY` event.

In production applications, do not execute major side effects only to discover afterward that the state transition was invalid. Define transaction boundaries so state and related data update consistently.

## 10. Two ways to organize FSM rules

There are several ways to represent an FSM with enums. Two straightforward options are a `switch` on state and a separately stored transition table.

### 10.1. Rules living inside the enum

Use a `transition(event)` method as in the earlier example. This works well when the number of states and events is relatively small, rules are stable, and they do not depend on many external services.

Its strength is keeping logic close to the state type, with clear `switch` expressions and compiler exhaustiveness checks. Its drawback is that the transition method can grow long as workflows become complex.

### 10.2. Transition table with EnumMap

When rules are simple `(state, event) -> nextState` mappings, nested `EnumMap` structures can represent the data more clearly.

```java
import java.util.EnumMap;
import java.util.Map;
import java.util.Optional;

enum Phase {
    NEW, ACTIVE, CLOSED
}

enum Signal {
    START, CLOSE
}

final class PhaseTransitions {
    private static final Map<Phase, Map<Signal, Phase>> RULES = createRules();

    private static Map<Phase, Map<Signal, Phase>> createRules() {
        EnumMap<Phase, Map<Signal, Phase>> all =
                new EnumMap<>(Phase.class);

        EnumMap<Signal, Phase> fromNew = new EnumMap<>(Signal.class);
        fromNew.put(Signal.START, Phase.ACTIVE);
        all.put(Phase.NEW, Map.copyOf(fromNew));

        EnumMap<Signal, Phase> fromActive = new EnumMap<>(Signal.class);
        fromActive.put(Signal.CLOSE, Phase.CLOSED);
        all.put(Phase.ACTIVE, Map.copyOf(fromActive));

        all.put(Phase.CLOSED, Map.of());
        return Map.copyOf(all);
    }

    static Optional<Phase> next(Phase current, Signal event) {
        Map<Signal, Phase> options = RULES.get(current);
        return Optional.ofNullable(
                options == null ? null : options.get(event)
        );
    }
}
```

Usage:

```java
PhaseTransitions.next(Phase.NEW, Signal.START)
        .ifPresent(System.out::println); // ACTIVE
```

This example uses `Map.copyOf` for both outer and inner maps to prevent other code from altering the rule table. The method returns `Optional.empty()` when no transition rule exists; callers decide whether to throw an error, ignore it, or handle it according to business logic.

Transition tables are easy to inspect and test when there are many state/event pairs. If guards and actions grow complex, extracting a dedicated workflow or state machine class is usually easier to maintain.

## 11. Important design decisions

### 11.1. Do not store per-object state in enum constants

Incorrect modeling:

```java
enum OrderState {
    PAID;

    private String orderId; // one field shared across all PAID orders
}
```

Better: let the enum describe the state kind, while each order keeps its own field:

```java
class Order {
    private final String orderId;
    private OrderState state = OrderState.NEW;

    Order(String orderId) {
        this.orderId = orderId;
    }

    public String id() {
        return orderId;
    }

    public OrderState state() {
        return state;
    }
}
```

`OrderState` here is the enum declared in the FSM example. A single `OrderState.PAID` is used by many orders as a **state value**, while the `state` field resides on each `Order` object.

### 11.2. Do not use ordinal to control workflows

For example, `if (state.ordinal() >= 2)` can break when constants are reordered. Business rules must rely on state names or meaningful methods:

```java
boolean isPaidOrLater(OrderState state) {
    return switch (state) {
        case PAID, SHIPPED, COMPLETED -> true;
        case NEW, CONFIRMED, CANCELED -> false;
    };
}
```

The phrase `"or later"` here is merely a naming convention for the example workflow; clarify whether `CANCELED` counts as having been paid in your specific business model. In real designs, a more accurate name such as `hasSuccessfulPayment` based on actual payment records can be used.

### 11.3. Evolving workflows under control

Adding an enum constant is a model change. After adding a new state or event, audit:

- `switch` branches and transition logic.
- Persisted data and migration rules from older versions.
- APIs, messages, logs, or integration contracts that rely on `name()` or enum codes.
- Dashboards, reports, and background jobs filtering by state.
- Exceptional flows such as timeouts, retries, cancellations, refunds, and rollbacks.

An exhaustive `switch` expression without a catch-all `default` aids this process via compile errors whenever a new value is added without a handling branch.

### 11.4. Concurrency and consistency

Enum constants are shared objects, yet that does not make updating state on a business entity thread-safe. Two concurrent requests can read the same old state and overwrite each other.

In multi-request server systems, use appropriate coordination such as internal synchronization, locking during updates, optimistic locking via version numbers, or database transactions. Choose the mechanism based on where state is stored and consistency needs. Never use mutable fields inside an enum to manage state for multiple entities.

## 12. Enum, record, sealed type, or State pattern: which to choose?

Java 27 offers multiple domain-modeling tools. They solve different needs.

| Tool | Suitable when | Main limitation |
|---|---|---|
| `enum` | Closed, finite value set whose constants have distinct identity | Cannot instantiate arbitrary per-entity instances |
| `enum` + `switch` | Small FSM with clear transition rules | `switch` can get long for large workflows |
| `EnumMap` | Rules structured as a state/event lookup table | Complex guards and actions are hard to express in a table alone |
| `record` | Per-object immutable data, such as processing results or state snapshots | Does not restrict instances to a fixed set of constants |
| `sealed interface` with implementing classes/records | State variants carrying different data or requiring type-based branching | More types and structure than an enum |
| State pattern | Each state has rich behavior and distinct dependencies | Adds extra classes and requires careful design |

For instance, if states are simply `NEW`, `PAID`, `CANCELED`, an enum makes great sense. If each state needs distinct data like `Paid(transactionId)` or `Rejected(reason)`, consider a sealed interface with records representing each variant.

You do not have to pick a single tool exclusively: enums can represent event types, records can carry payloads, and a service can coordinate the FSM.

## 13. Common mistakes

| Mistake | Cause | How to avoid |
|---|---|---|
| Writing `new MyEnum()` | An enum only has its declared constants | Use `MyEnum.VALUE` |
| Declaring an enum constructor `public` | Enum constructors cannot be public/protected | Use a `private` constructor or omit the modifier |
| Forgetting `;` before fields/methods | Member declarations follow the constant list | Place a semicolon after the last constant |
| Mutating fields inside a constant | Each constant is a shared singleton instance | Prefer immutable fields; per-entity data belongs in a separate class |
| Storing `ordinal()` in a database | Reordering constants changes ordinals | Use an explicitly declared stable code |
| Calling `valueOf` on arbitrary input | Names must match exactly | Validate or write a parser returning `Optional` |
| Allowing arbitrary state transitions | Checking only valid enum values without checking transitions | Centralize state transitions in a single method or service |
| Ignoring terminal states | Allows invalid workflow progression | Model terminal states and fail clearly |
| Attaching customer/order data onto an enum | Data gets shared across entities | Store it in the entity/record for that entity |
| Assuming `EnumSet`/`EnumMap` are immutable | Both collections are mutable by default | Copy or encapsulate before exposing |
| Using enums for dynamically growing value sets | Adding values requires changing source code | Use configuration or database data if the set must expand at runtime |
| Confusing exhaustive `switch` with full business validation | Covering states does not guarantee guards, concurrency, or side effects | Validate events, guards, and transactions thoroughly |

## 14. Practice exercises

### Exercise 1. Enum with data and behavior

Create a `SubscriptionPlan` enum containing `FREE`, `STANDARD`, and `PREMIUM`. Each constant has a stable code, display name, and project limit. Write `canCreateProject(int currentCount)` returning `boolean`.

### Exercise 2. Analyzing constant-specific behavior

Create a `DiscountRule` enum containing `NONE`, `PERCENT_10`, and `FIXED_50000`. Each constant implements `apply(long originalPrice)`, ensuring the discounted price is non-negative.

### Exercise 3. Testing states and events

Extend the order FSM from section 9 with a `REFUND` event and `REFUNDED` state. Decide which scenarios permit refunds. Update the diagram, transition table, and `switch` branches, and explain when refunds are disallowed.

### Exercise 4. Using EnumSet

Using the `Permission` enum, create permission sets for roles `VIEWER`, `EDITOR`, and `ADMIN`. Write `hasAllPermissions(Set<Permission> actual, Set<Permission> required)` based on `containsAll`.

### Exercise 5. Testing state transition rules

List all valid and invalid `(OrderState, OrderEvent)` pairs from section 9. For invalid pairs, verify the method throws `IllegalStateException` and the initial state remains unchanged.

## 15. Summary

In Java 27, `enum` is a special kind of class whose instance set is defined by its declared constants. Enums can contain fields, private constructors, methods, and per-constant implementations. Methods `values()`, `valueOf()`, and `name()` support iteration and lookup; `ordinal()` should not be used as a durable data code.

`EnumSet` fits sets of constants of the same type; `EnumMap` fits enum-keyed mappings. Combining enums with `switch` expressions or rule tables produces clean FSM implementations. Let the enum define states and general rules while storing per-entity data and current state inside each business object. As systems scale, add guards, actions, persistent storage, and concurrency control.

## References

- [Java Language Specification, Java SE 27 — §8.9 Enum Classes](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.9)
- [Java Language Specification, Java SE 27 — §14.11.1.1 Exhaustive Switch Blocks](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-14.html#jls-14.11.1.1)
- [Java SE 27 API — java.lang.Enum](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Enum.html)
- [Java SE 27 API — java.util.EnumSet](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/EnumSet.html)
- [Java SE 27 API — java.util.EnumMap](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/EnumMap.html)
