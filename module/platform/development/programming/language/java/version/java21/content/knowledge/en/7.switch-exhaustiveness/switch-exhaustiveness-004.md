# Exhaustiveness with enums and qualified enum constants

## 1. What is exhaustiveness?

A `switch` is called **exhaustive** when its case labels cover every possible value belonging to the selector type according to Java's rules. When a `switch` is exhaustive, readers can verify that every valid case is handled or routed to a defined fallback branch.

With an `enum`, the compiler knows the set of constants declared in the enum ahead of time. Therefore, if the selector has an enum type, Java can determine exhaustiveness by checking which enum constants appear in the case labels.

```java
enum OrderStatus {
    CREATED,
    PAID,
    SHIPPED,
    CANCELLED
}

static String describe(OrderStatus status) {
    return switch (status) {
        case CREATED -> "Order created";
        case PAID -> "Payment received";
        case SHIPPED -> "Order shipped";
        case CANCELLED -> "Order cancelled";
    };
}
```

This is an exhaustive `switch` expression because all four constants of `OrderStatus` are handled. There is no need to write `default` solely to make this switch expression exhaustive.

Exhaustiveness is especially important for switch expressions because an expression must produce a value or terminate with an exception along every execution path. Java also applies exhaustiveness rules to enhanced switch statements, helping prevent a branch from going unhandled while the program silently continues.

## 2. Exhaustiveness when the selector has an enum type

### 2.1. Listing all enum constants in a switch expression

If the selector has enum type `E`, the set of unguarded case elements must contain the names of all enum constants belonging to `E` for the `switch` to be considered exhaustive without `default`.

```java
enum Priority {
    LOW,
    NORMAL,
    HIGH
}

static int weight(Priority priority) {
    return switch (priority) {
        case LOW -> 1;
        case NORMAL -> 2;
        case HIGH -> 3;
    };
}
```

If `case HIGH` is omitted, the compiler reports that the switch expression is not exhaustive. You can replace the full enumeration with `default` when you truly want to fold all remaining cases into one branch:

```java
static int weight(Priority priority) {
    return switch (priority) {
        case LOW -> 1;
        case NORMAL -> 2;
        default -> 3;
    };
}
```

In the second example, `default` makes the `switch` exhaustive, but the compiler no longer requires the source code to list every enum constant. If `URGENT` is later added to `Priority`, the `default` branch will also handle the new value. This is an appropriate choice when new values share the same handling policy; if each state needs its own logic, list each constant explicitly so the compiler can help detect changes.

### 2.2. Combining multiple enum constants in a single case label

Constants with the same behavior can be placed together in one case label, separated by commas:

```java
enum DayType {
    MONDAY,
    TUESDAY,
    WEDNESDAY,
    THURSDAY,
    FRIDAY,
    SATURDAY,
    SUNDAY
}

static String group(DayType day) {
    return switch (day) {
        case MONDAY, TUESDAY, WEDNESDAY, THURSDAY, FRIDAY -> "Weekday";
        case SATURDAY, SUNDAY -> "Weekend";
    };
}
```

Each enum constant still counts toward the covered set of values even when multiple constants appear in the same label. What matters is not omitting any constant and not repeating the same constant across different labels.

When the selector has an enum type, the usual form is the constant name without the enum name, such as `case MONDAY`. The constant name is resolved against the selector's enum type.

### 2.3. `null` is not an enum constant

An enum variable can hold `null`, but `null` does not belong to the set of enum constants. Therefore, listing all constants does not mean the `switch` automatically handles `null`.

```java
static String describe(Priority priority) {
    return switch (priority) {
        case null -> "Priority not provided";
        case LOW -> "Low priority";
        case NORMAL -> "Normal priority";
        case HIGH -> "High priority";
    };
}
```

`case null` handles a `null` selector separately. Without this label, a `switch` receiving a `null` selector throws `NullPointerException`, even when all enum constants are listed or a regular `default` is present.

## 3. Distinguishing switch expressions and switch statements on enums

Java 21 has an important difference in exhaustiveness requirements between switch expressions and switch statements.

| Construct | When selector is an enum and only enum constant labels are used | Exhaustiveness requirement |
|---|---|---|
| `switch` expression | Must handle all enum constants or have `default` | Required |
| Traditional `switch` statement | May omit enum constants | Not required for compatibility reasons |
| Enhanced `switch` statement with `case null` or patterns | Must fully handle cases according to selector type | Required |

The following example is a switch statement using only enum constant labels. Even without `case SHIPPED` or `default`, the code is valid in Java 21:

```java
enum ShipmentStatus {
    CREATED,
    SHIPPED,
    DELIVERED
}

static void logStatus(ShipmentStatus status) {
    switch (status) {
        case CREATED -> System.out.println("Created");
        case DELIVERED -> System.out.println("Delivered");
    }
}
```

This is a traditional switch statement because the selector has an enum type and the switch block contains no pattern labels or `null` labels. If `status` is `SHIPPED`, no label applies and the switch statement finishes normally without executing any branch.

If `case null` is added, the switch statement becomes an **enhanced switch statement**. In that case it must be exhaustive:

```java
static void logStatus(ShipmentStatus status) {
    switch (status) {
        case null -> System.out.println("Missing status");
        case CREATED -> System.out.println("Created");
        case SHIPPED -> System.out.println("Shipped");
        case DELIVERED -> System.out.println("Delivered");
    }
}
```

In this example, the compiler requires covering all three enum constants; `case null` additionally handles the `null` value. If `case SHIPPED` is omitted, the enhanced switch statement is not exhaustive and fails to compile.

This rule preserves compatibility with enum switch statements that existed prior to Java 21, while switch expressions and enhanced switch statements are checked for exhaustiveness at compile time.

## 4. What is a qualified enum constant?

When the selector has the enum type directly, an unqualified constant name can be used, for example:

```java
case CREATED -> ...
```

However, if the selector's type is a common interface implemented by multiple enums, Java cannot rely on the selector type to determine which enum an unqualified constant name belongs to. In that case, use a **qualified enum constant** by writing the full enum name and constant name:

```java
case WorkflowStatus.CREATED -> ...
case SyncStatus.RUNNING -> ...
```

A qualified enum constant is an enum constant written together with its enclosing enum type name. It is still a **case constant**, not a type pattern. Java compares the selector value against that exact enum constant.

An important requirement is that the enum constant's type must be assignment-compatible with the static type of the selector. For example, if the selector has type `ProcessStatus`, then enums `WorkflowStatus` and `SyncStatus` can be used as case constants if they implement `ProcessStatus`.

## 5. Using qualified enum constants with a sealed interface

Qualified enum constants are useful when a sealed interface is implemented by multiple enums. Each enum can define its own set of constants, even when constant names overlap.

```java
sealed interface CardClassification permits Standard, Tarot {}

enum Standard implements CardClassification {
    SPADE,
    HEART,
    DIAMOND,
    CLUB
}

enum Tarot implements CardClassification {
    SPADE,
    HEART,
    DIAMOND,
    CLUB,
    TRUMP,
    EXCUSE
}

static String describe(CardClassification card) {
    return switch (card) {
        case Standard.SPADE -> "Spades";
        case Standard.HEART -> "Hearts";
        case Standard.DIAMOND -> "Diamonds";
        case Standard.CLUB -> "Clubs";
        case Tarot.SPADE -> "Spades or Piques";
        case Tarot.HEART -> "Hearts or Coeur";
        case Tarot.DIAMOND -> "Diamonds or Carreaux";
        case Tarot.CLUB -> "Clubs or Trefles";
        case Tarot.TRUMP -> "Trumps";
        case Tarot.EXCUSE -> "The Fool";
    };
}
```

The selector has type `CardClassification`, not an enum type. Therefore, each enum constant is written as a qualified name such as `Standard.SPADE` or `Tarot.TRUMP`.

The switch expression above is exhaustive without `default` because:

1. `CardClassification` is a sealed interface and permits only two direct subtypes: `Standard` and `Tarot`.
2. `Standard` is an enum and all of its constants are listed.
3. `Tarot` is an enum and all of its constants are listed.
4. There are no other permitted subtypes of `CardClassification` left to handle.

The compiler uses the set of permitted direct subclasses of the sealed interface together with the enum constant sets to determine type coverage. Consequently, listing all constants of each enum subtype can make a `switch` over a sealed supertype exhaustive.

### 5.1. Why are qualified names needed?

Both `Standard` and `Tarot` declare `SPADE`, `HEART`, `DIAMOND`, and `CLUB`. When the selector is `CardClassification`, writing `case SPADE` does not identify which enum the constant belongs to. A qualified name clarifies the constant's identity and ensures each case label refers to the exact value.

### 5.2. When a sealed hierarchy has additional subtypes

If a sealed interface also has a permitted record or class, the `switch` must cover that type as well. For example:

```java
sealed interface Result permits ResultCode, MessageResult {}

enum ResultCode implements Result {
    SUCCESS,
    FAILURE
}

record MessageResult(String message) implements Result {}

static String describe(Result result) {
    return switch (result) {
        case ResultCode.SUCCESS -> "Success";
        case ResultCode.FAILURE -> "Failure";
        case MessageResult message -> message.message();
    };
}
```

The enum constants cover every value of `ResultCode`; the type pattern `MessageResult message` covers the remaining record type. Because `Result` is sealed and every permitted subtype is covered, the switch expression is exhaustive.

If a permitted subtype is `non-sealed`, that subtype can have subclasses unknown at compile time. In that case, a type pattern covering that open subtype or `default` is required; merely listing some enum constants of other branches is not enough.

## 6. Qualified enum constants do not automatically make every switch exhaustive

A qualified enum constant covers only a single enum value. It does not represent every instance of the selector type.

For example, a selector of type `Object` can hold a string, number, record, or any other object. Even when all constants of `WorkflowStatus` are listed, the `switch` is still not exhaustive for type `Object`:

```java
enum WorkflowStatus {
    CREATED,
    RUNNING,
    FINISHED
}

static String describe(Object value) {
    return switch (value) {
        case WorkflowStatus.CREATED -> "Created";
        case WorkflowStatus.RUNNING -> "Running";
        case WorkflowStatus.FINISHED -> "Finished";
        default -> "Other object";
    };
}
```

`default` is required because the selector is `Object`, an open type that can hold many kinds of values beyond `WorkflowStatus`. The enum constants cover only the specific values of `WorkflowStatus`, not all of `Object`.

By contrast, with a selector of a sealed interface type whose permitted subtypes are all enums whose constants are completely listed, the compiler has enough information to prove coverage without `default`.

## 7. Impact when an enum is extended

Adding an enum constant to an enum class is a binary-compatible change for already-compiled binaries. However, a previously compiled exhaustive `switch` may encounter a new constant it does not yet know about.

For example, the initial version of the enum:

```java
enum ConnectionState {
    DISCONNECTED,
    CONNECTED
}
```

Switch expression compiled when the enum had only two constants:

```java
static String message(ConnectionState state) {
    return switch (state) {
        case DISCONNECTED -> "Offline";
        case CONNECTED -> "Online";
    };
}
```

Later, the enum library is updated to add `CONNECTING`, but the class containing the `switch` is not recompiled. When `CONNECTING` arrives, no case label in the old binary matches. For a switch expression that listed all enum constants at compile time, the compiler generates an implicit `default` to guard against the enum being extended; if this fallback executes, the switch expression terminates with `MatchException`.

Therefore, when upgrading a library containing enums:

- Recompile modules containing exhaustive enum switch expressions so the compiler detects new constants.
- Decide explicitly whether the new constant needs dedicated behavior or can share a `default` branch.
- For traditional non-exhaustive enum switch statements, check whether a new constant could cause execution to skip all branches.
- If a `switch` uses qualified enum constants on a sealed interface, update and recompile the `switch` whenever an enum subtype adds new constants.

Do not treat the compiler's acceptance of a `switch` as proof that old binaries automatically understand future enum constants. Exhaustiveness is checked against the type and enum constant information available at compile time.

## 8. Process for checking exhaustiveness

When designing a `switch` with enums or qualified enum constants, proceed step by step:

1. **Identify the static type of the selector**: Is the selector directly an enum type, a sealed interface, a regular interface, or `Object`?
2. **If the selector is an enum**: List all enum constants, grouping constants with the same behavior if appropriate.
3. **If the selector is not an enum**: Use qualified enum constants only when the constant type is assignment-compatible with the selector.
4. **If the selector is a sealed type**: Inspect all permitted direct subtypes; for enum subtypes, list all constants; for class/record subtypes, use patterns covering those types.
5. **Check open types**: If there is a `non-sealed` subtype or the selector is an open type like `Object`, add an appropriate general pattern or `default`.
6. **Handle `null` separately**: If input can be `null` and explicit behavior is required, add `case null`.
7. **Choose switch expression or statement**: A switch expression always needs exhaustiveness; an enum switch statement using only constant labels may remain a legacy switch that does not require exhaustiveness.
8. **Recompile when the enum model changes**: Review all related switches after adding or removing enum constants.

## 9. Common mistakes

| Mistake | Cause | How to fix |
|---|---|---|
| Switch expression missing an enum constant | Case constant set does not cover the enum | Add the missing constant or use an intentional `default` |
| Assuming `default` handles `null` | `default` does not match a null selector | Add `case null` if null handling is needed |
| Using an unqualified enum constant name when the selector is an interface | Cannot determine which enum contains the constant | Use `EnumType.CONSTANT` |
| Switch on `Object` listing only enum constants without `default` | Enum constants do not cover all of `Object` | Add `default` or patterns covering the remaining types |
| Omitting a constant in an enum subtype of a sealed interface | Sealed coverage does not cover that enum subtype | List all constants or use a suitable pattern covering the enum subtype |
| Assuming every enum switch statement must be exhaustive | Confusing a legacy switch statement with an enhanced switch statement | Check the selector type and whether the switch has pattern or `null` labels |

## 10. Official references

- [Java Language Specification, Java SE 21 — Exhaustive Switch Blocks](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.11.1.1): coverage rules for enums and sealed hierarchies.
- [Java Language Specification, Java SE 21 — The switch Statement](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.11): selector type compatibility, enum constant labels, and enhanced switch statements.
- [Java Language Specification, Java SE 21 — Run-Time Evaluation of switch Expressions](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.28.2): behavior when no switch label applies.
- [Java Language Specification, Java SE 21 — Evolution of Enum Classes](https://docs.oracle.com/javase/specs/jls/se21/html/jls-13.html#jls-13.4.26): impact of adding or modifying enum constants on already-compiled binaries.
- [Java SE 21 — Pattern Matching for switch](https://docs.oracle.com/en/java/javase/21/language/pattern-matching-switch.html): qualified enum constants and examples of enums implementing a sealed interface.
- [JEP 441 — Pattern Matching for switch](https://openjdk.org/jeps/441): design and finalized status of pattern switch in Java 21.

When checking exhaustiveness, start from the static type of the selector. With an enum selector, every enum constant must be covered in a switch expression. With a sealed supertype, qualified enum constants can be used to cover each enum subtype if all of their constants are listed. Always separate your `null` policy and keep in mind the differences among switch expressions, enhanced switch statements, and legacy enum switch statements.
