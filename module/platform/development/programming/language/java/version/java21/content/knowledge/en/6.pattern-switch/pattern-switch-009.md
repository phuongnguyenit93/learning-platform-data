# Qualified Enum Constants in Applicable Switches

Java 21 allows using qualified enum constants in `case` labels, with the syntax `EnumName.CONSTANT_NAME`. This notation is useful when the static type of the switched value is not the enum type itself, but rather a supertype or interface that the enum implements. By specifying the enum name explicitly, a single switch can distinguish constants coming from multiple enums that share a contract.

Within the scope of `JAVA_VERSION_JAVA21` (Java 21), qualified enum constants are part of Pattern Matching for `switch` stabilized in JEP 441. This feature is especially well-suited when a sealed interface has enums as its permitted subtypes and each constant needs distinct handling. This is an enum constant label, not a type pattern or record pattern.

## Why are qualified enum constants needed?

When a selector has an enum type, the familiar style uses the constant name directly:

```java
enum OrderStatus {
    NEW, PAID, CANCELLED
}

static String label(OrderStatus status) {
    return switch (status) {
        case NEW -> "Newly created";
        case PAID -> "Paid";
        case CANCELLED -> "Cancelled";
    };
}
```

Here the static type of `status` is `OrderStatus`, so the constants `NEW`, `PAID`, and `CANCELLED` are already clear. However, in a system where multiple enums implement a common interface, the selector might only be declared with the interface type. In that situation, the constant name must be accompanied by the enum name to identify its exact origin.

For example, an application handling events from multiple groups:

```java
interface ApplicationEvent {}

enum OrderEvent implements ApplicationEvent {
    CREATED, PAID, CANCELLED
}

enum AccountEvent implements ApplicationEvent {
    OPENED, LOCKED, CLOSED
}
```

If a method accepts `ApplicationEvent`, the selector can be any constant from either enum above. Qualified enum constants let you write `OrderEvent.PAID` or `AccountEvent.LOCKED`, avoiding ambiguity when enums share constant names.

## Syntax and conditions for use

A qualified enum constant has the form:

```java
case EnumName.CONSTANT_NAME -> ...;
```

An important requirement is that the enum type containing the constant must be a subtype of the selector type. For example, if the selector has type `ApplicationEvent`, the enums `OrderEvent` and `AccountEvent` can appear in labels because both implement that interface.

When the selector has a concrete enum type, you normally use unqualified enum labels such as `case PAID`. When the selector has a supertype or interface type, use the enum name to identify the constant, such as `case OrderEvent.PAID`. A qualified enum constant is a constant label; it does not create a variable binding the object like `case OrderEvent event` does.

## Using multiple enums through an open interface

If the interface is designed to allow other modules to add implementing types, the switch cannot know all possible values ahead of time. Qualified enum constants still handle the known constants, while `default` covers other types or values:

```java
interface ApplicationEvent {}

enum OrderEvent implements ApplicationEvent {
    CREATED, PAID, CANCELLED
}

enum AccountEvent implements ApplicationEvent {
    OPENED, LOCKED, CLOSED
}

static String describe(ApplicationEvent event) {
    return switch (event) {
        case null -> "No event";
        case OrderEvent.CREATED -> "Order created";
        case OrderEvent.PAID -> "Order paid";
        case OrderEvent.CANCELLED -> "Order cancelled";
        case AccountEvent.OPENED -> "Account opened";
        case AccountEvent.LOCKED -> "Account locked";
        case AccountEvent.CLOSED -> "Account closed";
        default -> "Unsupported event";
    };
}
```

Each label matches exactly one enum constant. `default` is required because `ApplicationEvent` is an open interface: another class or another enum can still implement it within valid access boundaries. `case null` handles the null value separately; `default` does not cover `null`.

If the application needs to handle all constants of an enum the same way, a type pattern can be shorter:

```java
static String describe(ApplicationEvent event) {
    return switch (event) {
        case null -> "No event";
        case OrderEvent orderEvent -> "Order event: " + orderEvent;
        case AccountEvent accountEvent -> "Account event: " + accountEvent;
        default -> "Extended event: " + event;
    };
}
```

`case OrderEvent orderEvent` is a type pattern: it matches every constant of the `OrderEvent` enum and binds the value to the variable `orderEvent`. Choose qualified enum constants when individual constants have distinct behavior; choose type patterns when all constants of an enum share the same handling.

## Combining with a sealed interface for exhaustive switch

When the set of event types is genuinely closed, you can declare the interface as `sealed` and list the enums permitted to implement it directly. When the switch lists all constants of every permitted enum, the compiler can verify exhaustiveness without needing `default`.

```java
sealed interface CardClassification permits Suit, Tarot {}

enum Suit implements CardClassification {
    CLUBS, DIAMONDS, HEARTS, SPADES
}

enum Tarot implements CardClassification {
    CUPS, COINS, SWORDS, WANDS
}

static String describe(CardClassification card) {
    return switch (card) {
        case null -> "No card";
        case Suit.CLUBS -> "Clubs";
        case Suit.DIAMONDS -> "Diamonds";
        case Suit.HEARTS -> "Hearts";
        case Suit.SPADES -> "Spades";
        case Tarot.CUPS -> "Cups";
        case Tarot.COINS -> "Coins";
        case Tarot.SWORDS -> "Swords";
        case Tarot.WANDS -> "Wands";
    };
}
```

Here, the selector type is `CardClassification`, not `Suit` or `Tarot`. Therefore, each constant is written qualified with its containing enum. `CardClassification` is sealed and permits only `Suit` and `Tarot` as direct subtypes. Both enums list specific constants, and the switch handles all of those constants. No `default` branch is needed for an unknown variant.

If a new constant is added to `Suit` or `Tarot`, or a new permitted subtype is added to `CardClassification`, the switch may cease to be exhaustive. Recompiling helps detect where handling needs to be added. This is an important benefit when a closed model accurately reflects business rules.

An ordinary enum is a final (implicitly final) subtype of a sealed interface it implements, so it can be a permitted subtype. Enums and sealed interfaces must also follow the module/package rules that apply to sealed hierarchies: the same named module, or the same package if in the unnamed module.

## How do qualified enum constants differ from type patterns?

The two label forms have different purposes:

| Label | Example | Matched values |
| --- | --- | --- |
| Qualified enum constant | `case OrderEvent.PAID` | Exactly the `PAID` constant of the `OrderEvent` enum |
| Type pattern | `case OrderEvent event` | Any value of type `OrderEvent`, bound to `event` |
| Default label | `default` | Values not matching other labels, except `null` |

For example, if you need to handle `CREATED` and `PAID` separately, while grouping remaining order constants into one branch:

```java
static String describe(ApplicationEvent event) {
    return switch (event) {
        case null -> "No event";
        case OrderEvent.CREATED -> "Order just created";
        case OrderEvent.PAID -> "Order paid";
        case OrderEvent orderEvent -> "Other order event: " + orderEvent;
        case AccountEvent accountEvent -> "Account event: " + accountEvent;
        default -> "Extended event: " + event;
    };
}
```

Specific constants are evaluated before the `OrderEvent orderEvent` type pattern, because this type pattern matches every constant of `OrderEvent`. If the type pattern were placed first, the subsequent `OrderEvent.CREATED` and `OrderEvent.PAID` labels would be covered by the broad branch and could never be selected. This is the dominance rule: a broad label must not precede a narrow label that it covers.

## Null, default, and exhaustiveness

When the selector has an interface or class type:

- A qualified enum constant matches only the specified constant.
- A type pattern matches only non-null values of the corresponding type.
- `default` does not match `null`.
- If the selector is `null` and the switch lacks `case null`, the switch throws `NullPointerException` at runtime.

For an open interface, `default` or a pattern covering extended types is usually needed. For a sealed interface, you can list all subtypes and enum constants so the switch is exhaustive. Do not add `default` out of habit if you want the compiler to catch changes to the sealed hierarchy.

If the method contract forbids `null`, you can check before the switch:

```java
static String describeRequired(ApplicationEvent event) {
    java.util.Objects.requireNonNull(event, "event");

    return switch (event) {
        case OrderEvent.CREATED -> "Order created";
        case OrderEvent.PAID -> "Order paid";
        case OrderEvent.CANCELLED -> "Order cancelled";
        case AccountEvent.OPENED -> "Account opened";
        case AccountEvent.LOCKED -> "Account locked";
        case AccountEvent.CLOSED -> "Account closed";
        default -> "Unsupported event";
    };
}
```

Checking before the switch makes the input contract explicit. With an open interface, `default` is still needed to handle implementing types outside the two known enums.

## When should qualified enum constants be used?

| Situation | Approach to consider |
| --- | --- |
| Selector has a concrete enum type | Use regular enum constants such as `case PAID` |
| Selector has an interface/supertype type and individual enum constants need distinct handling | Use qualified enum constants such as `case OrderEvent.PAID` |
| All constants of an enum share the same behavior | Use a type pattern such as `case OrderEvent event` |
| Interface is open and unknown implementations may exist | Add `default` or a pattern covering extensions |
| Sealed interface implemented by enums with a known set of constants | List qualified enum constants so the switch is exhaustive |
| Branching only by state within a single enum | A regular enum switch may be easier to read |

Qualified enum constants are particularly useful when multiple enums implement one interface and may use identical constant names. They let the switch indicate precisely which enum is being handled without casting beforehand or writing `if/else` chains to tell them apart.

There is no need to use qualified enum constants if the selector already has a concrete enum type. Nor is there a need to list individual constants if all values of an enum are handled identically; a type pattern can express that intent more concisely.

## Workflow for applying in a Java 21 project

1. **Check the selector's static type.** If the selector is the enum itself, use regular enum labels; if it is an interface or supertype, consider qualified enum constants.
2. **Verify type relationships.** The enum written in the label must be a subtype of the selector type.
3. **Choose the level of handling.** Use qualified enum constants for individual constants; use a type pattern if handling all constants of an enum the same way.
4. **Evaluate the hierarchy.** If the interface is open, provide a fallback for other implementations; if sealed, identify all subtypes and constants to cover.
5. **Handle null explicitly.** Use `case null` when null is a valid input to process; otherwise, validate before the switch.
6. **Check dominance and exhaustiveness.** Place specific constants before broad type patterns; recompile after modifying enums or sealed hierarchies.
7. **Compile targeting Java 21.** Qualified enum constants in switch are stable Java 21 syntax, requiring no `--enable-preview`.

Qualified enum constants allow a switch on a supertype to still distinguish individual constants across multiple enums. Combined with a sealed interface, they also let the compiler verify whether the switch handles all cases of a closed model. Use this label form when the selector type is a supertype and business logic needs to distinguish specific constants.
