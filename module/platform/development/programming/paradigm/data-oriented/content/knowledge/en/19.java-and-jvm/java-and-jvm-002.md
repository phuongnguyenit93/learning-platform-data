# Record Patterns and Type-Based Switch in Multi-Variant Models

An application often receives data belonging to **multiple variants with different structures**: an entity-creation command needs an initial position, a move command needs target coordinates, a damage command needs a damage amount, and a removal command needs only an ID. If you use a single object containing all optional fields or a `Map<String, Object>`, processing code must continually check which fields are present, cast types, and guard against invalid state combinations.

Modern Java provides three complementary tools: **record** describes a data product with explicit field names; **sealed interface/class** restricts the set of valid variants; and **record pattern** along with **pattern matching for switch** destructure and dispatch based on the variant's type. These tools are useful in **Data Oriented Programming (DOP)** because they establish explicit data contracts and separate processing from data storage structures.

This lesson belongs to the **Java and JVM** chapter of the **DATA_ORIENTED_PROGRAMMING** module. Following the module's focus, we consider data clarity, minimizing mutation, and separating processing from models alongside memory layout, locality, ECS, batch processing, and SIMD. Crucially: **record patterns and type-based switch support logical data design, but do not automatically optimize physical RAM layout or generate SIMD**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Model multi-variant data using a **sealed hierarchy combined with records** instead of unrelated nullable fields.
2. Distinguish **type patterns** from **record patterns**, and read nested destructuring syntax.
3. Write type-based `switch` statements/expressions with strongly typed `case` branches without manual casting.
4. Explain **exhaustiveness**, **dominance**, `when` guards, pattern variable scope, and behavior with `null`.
5. Write sample Java 21 code that checks invariants in constructors and processes data through a separate function.
6. Know how to choose among `sealed record`, `enum`, polymorphism, visitor, plain DTOs, and columnar data tables.
7. Avoid confusing **reference-level immutability** with deep immutability, or assuming pattern-matching code is fast by default.
8. Test variants, invalid data, and performance trade-offs when processing millions of records on the JVM.

## 2. Java Versions: Milestones to Establish First

The main examples target **Java 21**, where the relevant features below are standard without requiring preview flags:

| Feature | Standard Java Milestone | Role in This Lesson |
| --- | --- | --- |
| `record` | **Java 16** (JEP 395) | Defines data records with named components. |
| `sealed class/interface` | **Java 17** (JEP 409) | Restricts which types may directly extend or implement. |
| **Record patterns** | **Java 21** (JEP 440) | Destructures a record into component values. |
| **Pattern matching for switch** | **Java 21** (JEP 441) | Dispatches by type and binds pattern variables, supporting guards and deliberate `null` handling. |

These features went through preview versions before becoming standard. Code written with Java 21 syntax **does not automatically compile on Java 17** just because `record` and `sealed` already existed in Java 17.

To run the full example, use **JDK 21 or newer supporting the Java 21 language level**. With JDK 21:

~~~bash
java --version
javac --version
javac --release 21 VariantDemo.java
java VariantDemo
~~~

Running `javac` on a JDK older than 21 cannot select `--release 21`. For Gradle, Maven, or IDEs, configure the appropriate source level and toolchain. This lesson does not rely on features introduced only after Java 21, such as certain newer unnamed pattern syntaxes.

## 3. The Problem: Data with Multiple Valid Shapes

Suppose a simulation system receives four commands:

- **Spawn:** create an entity at an initial position with initial health.
- **Move:** set a destination position for an entity.
- **Damage:** apply a damage amount to an entity.
- **Despawn:** remove an entity from the world.

These commands share **one concept of "Command"**, but require different data:

| Variant | Required Data | Not Applicable |
| --- | --- | --- |
| Spawn | `entityId`, `position`, `initialHealth` | Damage amount. |
| Move | `entityId`, `destination` | Initial health and damage amount. |
| Damage | `entityId`, `amount` | Coordinates. |
| Despawn | `entityId` | Coordinates, initial health, damage. |

An under-constrained modeling approach looks like:

~~~java
// Anti-example: many meaningless states.
record LooseCommand(
    String kind,
    long entityId,
    Double x,
    Double y,
    Integer initialHealth,
    Integer damage
) {}
~~~

With this structure, a program can construct `kind="DAMAGE"` with `damage=null`, or `kind="DESPAWN"` with coordinates. Optional fields cannot express **required field combinations**; processing code must detect errors in many places.

Instead, a multi-variant model should make clear:

1. **Which variants exist?**
2. **Which required fields does each variant carry?**
3. **Where are each variant's invariants checked?**
4. **How does a processing function know what to do for each variant?**

## 4. Record: Describing Data by Components

A simple example:

~~~java
record Position(double x, double y) {}
~~~

The record declares two **record components**, `x` and `y`. Java automatically provides the canonical constructor, accessors `x()`/`y()`, `equals`, `hashCode`, and `toString` matching those components. There is no need to write `getX()` getters or setters for a simple value model.

~~~java
Position p = new Position(3.0, 4.0);
System.out.println(p.x());             // 3.0
System.out.println(p.y());             // 4.0
System.out.println(p);                 // Position[x=3.0, y=4.0]
System.out.println(p.equals(
    new Position(3.0, 4.0)));          // true
~~~

A record is a **final class** in the usual sense and has `private final` component fields; it has **no setters** for its components. However, that alone does not prove every referenced object inside is immutable.

### 4.1. Enforcing Contracts with a Compact Constructor

~~~java
record Position(double x, double y) {
    Position {
        if (!Double.isFinite(x) || !Double.isFinite(y)) {
            throw new IllegalArgumentException(
                "Coordinates must be finite"
            );
        }
    }
}
~~~

This is a **compact canonical constructor**: it does not repeat the parameter list; Java automatically assigns parameters to component fields after the constructor body completes. This example rejects `NaN` and `Infinity` coordinates at value creation time.

Records can also define methods or additional constructors, but you should avoid turning them into objects packed with unrelated behavior if the goal is to use records as **data contracts**.

### 4.2. Records Are Not Deeply Immutable by Default

~~~java
record Tags(java.util.List<String> names) {}

java.util.List<String> mutable =
    new java.util.ArrayList<>(java.util.List.of("new"));
Tags tags = new Tags(mutable);
mutable.add("updated");
System.out.println(tags.names()); // [new, updated]
~~~

The record's `names` field cannot be reassigned to another list after construction, but **the list object it points to can still mutate**. For a stable snapshot:

~~~java
record SafeTags(java.util.List<String> names) {
    SafeTags {
        names = java.util.List.copyOf(
            java.util.Objects.requireNonNull(names)
        );
    }
}
~~~

`List.copyOf` creates a list whose structure cannot be mutated through the list API and rejects `null` elements, though it **does not deep-copy** mutable objects inside. For arrays, consider copying on input and output because Java arrays are mutable; `List.copyOf` is just an example for lists.

## 5. Sealed Hierarchy: Restricting the Set of Variants

A `sealed interface` defines which types are permitted to implement it directly:

~~~java
sealed interface Command
    permits Spawn, Move, Damage, Despawn {}

record Spawn(long entityId, Position at, int initialHealth)
    implements Command {}

record Move(long entityId, Position destination)
    implements Command {}

record Damage(long entityId, int amount)
    implements Command {}

record Despawn(long entityId)
    implements Command {}
~~~

Each record is its own data type and a valid variant of `Command`. Because records are final, they satisfy the subtype classification rule for direct subtypes in a sealed hierarchy. In other hierarchies, a direct subtype can be `final`, `sealed`, or `non-sealed` according to Java's rules.

**Note on `permits` scope:** `sealed` restricts **direct subtypes**. If a `non-sealed` subtype is permitted, the actual set of descendant types can expand; it no longer guarantees that every value belongs only to a small set of final classes as in this example.

### From a Data Modeling Perspective

A record is a **product** type: a Spawn value simultaneously contains an ID, a position, and initial health.

A sealed hierarchy is a **sum/choice** type: a Command must have the shape of **one of the valid variants**.

~~~text
Command
  ├── Spawn(entityId, Position, initialHealth)
  ├── Move(entityId, Position)
  ├── Damage(entityId, amount)
  └── Despawn(entityId)

Position = (x, y)
~~~

Combining these two constructs **clearly describes representable states**. It does not automatically guarantee all values are valid—for instance, `new Damage(-1, -20)` still requires constructor validation if the domain disallows negative numbers.

## 6. Type Patterns: Selecting Variants Without Manual Casting

In traditional code, we often see:

~~~java
static String describeOld(Command command) {
    if (command instanceof Spawn) {
        Spawn spawn = (Spawn) command;
        return "Spawn " + spawn.entityId();
    }
    if (command instanceof Move) {
        Move move = (Move) command;
        return "Move " + move.entityId();
    }
    if (command instanceof Damage) {
        Damage damage = (Damage) command;
        return "Damage " + damage.amount();
    }
    if (command instanceof Despawn) {
        Despawn despawn = (Despawn) command;
        return "Despawn " + despawn.entityId();
    }
    throw new IllegalStateException("Unsupported command");
}
~~~

Pattern matching condenses the type check and cast:

~~~java
static String describeByType(Command command) {
    return switch (command) {
        case Spawn spawn ->
            "Spawn " + spawn.entityId();
        case Move move ->
            "Move " + move.entityId();
        case Damage damage ->
            "Damage " + damage.amount();
        case Despawn despawn ->
            "Despawn " + despawn.entityId();
    };
}
~~~

In `case Spawn spawn`, the variable `spawn` already has type `Spawn`. There is no need to cast `Command` to `Spawn` again.

**The key advantage is not just shorter syntax:** because `Command` is sealed and its four subtypes are final, the compiler can verify whether `switch` covers the known set of variants.

## 7. Record Patterns: Destructuring Values into Components

A **type pattern** captures the whole object:

~~~java
if (command instanceof Move move) {
    System.out.println(move.destination().x());
}
~~~

A **record pattern** can extract the record's components directly:

~~~java
if (command instanceof Move(long id, Position destination)) {
    System.out.println(id);
    System.out.println(destination.x());
}
~~~

Here:

- `Move(...)` checks that the value has the `Move` record shape and destructures its two components.
- `long id` and `Position destination` are named component patterns.
- The variables are in scope only where the compiler knows the pattern matched.

### 7.1. Nested Record Patterns

`Position` itself is a record, so it can be destructured further:

~~~java
if (command instanceof
        Move(long id, Position(double x, double y))) {
    System.out.println(
        "Entity " + id + " to (" + x + ", " + y + ")"
    );
}
~~~

This is a **nested record pattern**: `Move` contains `Position`, and `Position` contains two `double` values.

### 7.2. `var` in Record Patterns

When types are clearly inferred from record components:

~~~java
if (command instanceof Move(var id, var destination)) {
    // id has type long; destination has type Position.
    System.out.println(destination.y());
}
~~~

Using `var` reduces repeated type names, but **does not remove the type contract**. When a lesson or code review needs to highlight units and numeric types, writing `long` or `Position` explicitly can be clearer.

### 7.3. Distinguish Destructuring from Copying

A record pattern **reads components** and binds them to variables; it **does not automatically deep-copy** objects. If a component is a mutable list, the pattern can give you a reference to that list. Therefore, protect ownership in constructors or at data boundaries rather than expecting record patterns to make data immutable.

## 8. Pattern Matching for Switch: Dispatching by Variant in One Step

Suppose we need to produce a structured log line:

~~~java
static String describe(Command command) {
    return switch (command) {
        case Spawn(long id, Position p, int health) ->
            "spawn id=" + id + " at=" + p + " hp=" + health;

        case Move(long id, Position destination) ->
            "move id=" + id + " to=" + destination;

        case Damage(long id, int amount) ->
            "damage id=" + id + " amount=" + amount;

        case Despawn(long id) ->
            "despawn id=" + id;
    };
}
~~~

Each branch matches the **data shape** of its corresponding record. There is no need to convert `Command` to `Map<String,Object>`, fetch `"kind"`, and cast fields.

### Switch Expressions vs. Switch Statements

A `switch` **expression** returns a value and must be exhaustive for the values it can handle:

~~~java
String label = switch (command) {
    case Spawn s -> "spawn";
    case Move m -> "move";
    case Damage d -> "damage";
    case Despawn d -> "despawn";
};
~~~

A `switch` **statement** is often used when the goal is performing actions/effects:

~~~java
switch (command) {
    case Spawn s ->
        System.out.println("Spawn " + s.entityId());
    case Move m ->
        System.out.println("Move " + m.entityId());
    case Damage d ->
        System.out.println("Damage " + d.entityId());
    case Despawn d ->
        System.out.println("Despawn " + d.entityId());
}
~~~

With pattern switches belonging to modern Java's **enhanced switch** group, the compiler enforces appropriate exhaustiveness requirements; do not assume only `switch` expressions care about exhaustiveness. A `switch` expression is often preferable when separating **computing a value** from **applying side effects**.

## 9. Exhaustiveness: What Benefit Does a Sealed Hierarchy Provide?

With `Command permits Spawn, Move, Damage, Despawn`, the compiler knows all direct subtypes permitted in this model. A `switch` covering these four types can be **exhaustive** without a `default` branch.

~~~java
static String category(Command command) {
    return switch (command) {
        case Spawn s -> "lifecycle";
        case Move m -> "movement";
        case Damage d -> "combat";
        case Despawn d -> "lifecycle";
    };
}
~~~

If a new variant is added later:

~~~java
record Heal(long entityId, int amount)
    implements Command {}
~~~

the `permits` clause must be updated. Recompiling the `switch` code causes the compiler to report **missing variant coverage**, forcing the developer to decide behavior for `Heal` instead of silently falling into a default branch.

### Why Shouldn't You Add `default` Just to Silence Errors?

~~~java
// Easily hides newly added variants:
return switch (command) {
    case Spawn s -> "spawn";
    case Move m -> "move";
    default -> "other";
};
~~~

This code compiles, but when `Heal` or `Damage` is added, the new value easily falls into `"other"` without prompting the developer to think about domain rules. **Omitting `default`** is an advantage in a closed sealed model when every variant is designed to have explicit handling.

However, **`default` is still needed** in genuinely open problems or when a meaningful fallback policy exists: for example, receiving an unknown type from an external library and logging an unsupported event. The decision must follow the contract.

### Limitations to Remember

The compiler checks **Java types visible at compile time**; it does not prove that incoming network data conforms to the schema. Changing a sealed hierarchy between compile time and runtime can cause binary compatibility failures if older code encounters a new unknown variant; do not use compile-time exhaustiveness as a substitute for controlled versioning and deployment.

## 10. Nested Record Patterns and the `null` Problem

Consider a move command:

~~~java
record Move(long entityId, Position destination)
    implements Command {}
~~~

Nested record pattern:

~~~java
if (command instanceof
        Move(long id, Position(double x, double y))) {
    System.out.println(x + y);
}
~~~

If `destination` is `null`, the pattern `Position(double x,double y)` **does not match**. It does not interpret `null` as default coordinates, nor does it let you skip data validation.

A safe approach is **forbidding null in the constructor**:

~~~java
record Move(long entityId, Position destination)
    implements Command {

    Move {
        if (entityId <= 0) {
            throw new IllegalArgumentException("ID must be positive");
        }
        java.util.Objects.requireNonNull(
            destination, "destination"
        );
    }
}
~~~

If `null` **has a valid meaning** in the domain, represent it with a meaningful variant or data type rather than assuming a nested pattern covers everything. For example, `ClearDestination` can be a separate command if "clearing the movement target" is a real business operation.

### An Exhaustiveness Pitfall

Suppose you write only a nested destructuring branch for `Move` in a `switch`. In a model that does not forbid null, that branch may **not cover all `Move` values**, because `destination` could be `null`.

A `case Move move -> ...` branch is broader than `case Move(long id, Position(...))`. If you need both, place the **specific branch before the general branch**, or forbid null at record construction and use a general branch to handle invalid data explicitly.

## 11. `switch` and a `null` Selector

With Java 21 pattern switches, you can write an explicit `case null` branch:

~~~java
static String describeNullable(Command command) {
    return switch (command) {
        case null -> "no command";
        case Spawn s -> "spawn";
        case Move m -> "move";
        case Damage d -> "damage";
        case Despawn d -> "despawn";
    };
}
~~~

If **no branch handles null**, a `switch` over a `null` selector throws `NullPointerException`. Covering all sealed variants **does not mean** `null` is handled.

**Do not add `case null` merely to avoid an exception.** If the contract requires a command to always be present, you can choose:

~~~java
java.util.Objects.requireNonNull(command, "command");
~~~

at the top of the method, and then use an exhaustive `switch` for non-null values. If `null` means "no command sent," giving it its own branch makes sense. What matters is that **the null case has a declared meaning**, not a hidden bug.

### `default` Also Does Not Automatically Mean "null Is Handled"

Do not assume that having `default` will handle a `null` selector as expected. If you want to define null behavior, write `case null` explicitly or check for null before `switch`.

## 12. `when` Guards: Conditions on Destructured Values

A pattern identifies the variant and extracts fields; a **guard** decides based on their values.

~~~java
static String damageLevel(Command command) {
    return switch (command) {
        case Damage(long id, int amount) when amount >= 100 ->
            "large damage to " + id;
        case Damage(long id, int amount) ->
            "ordinary damage to " + id;
        case Spawn s -> "not damage";
        case Move m -> "not damage";
        case Despawn d -> "not damage";
    };
}
~~~

The first branch accepts only `Damage` with `amount >= 100`; the second accepts the remaining `Damage` values.

**A guard must follow the pattern using `when`**, not the `case Damage d && d.amount() > 0` syntax from older preview versions.

### Guards Do Not Replace Constructor Contracts

If the domain specifies `Damage.amount > 0`, validate that **when creating `Damage`**, not only in a display branch. Otherwise, another part of the application could still receive `Damage(-10)` and persist invalid data.

Guards are suited for choosing **different handling for already valid values**, such as high/low damage tiers, display thresholds, or priority policies.

### Case Ordering Matters

~~~java
return switch (command) {
    case Damage(long id, int amount) when amount >= 100 ->
        "large";
    case Damage d -> "ordinary";
    case Spawn s -> "spawn";
    case Move m -> "move";
    case Despawn d -> "despawn";
};
~~~

If `case Damage d` is placed **before** the guarded Damage branch, the general branch dominates the specific one and the compiler reports a dominance error.

## 13. Dominance: Never Let a Broad Case Shadow a Narrow Case

In a pattern switch, Java checks whether an earlier case **always matches before** a later case, making the later case unreachable.

~~~java
// Compile-time dominance error:
static String broken(Command command) {
    return switch (command) {
        case Command any -> "all commands";
        case Move m -> "move";
        default -> "other";
    };
}
~~~

`case Command any` matches every non-null `Command`; the subsequent `case Move m` has no reachable execution path.

The proper ordering is **specific first, general last**:

~~~java
static String withFallback(Command command) {
    return switch (command) {
        case Move m -> "move";
        case Command any -> "other command";
    };
}
~~~

In this example, `case Command any` covers the remaining `Command` variants. A `null` selector still requires its own rule if allowed.

### Type Patterns Differ from Guards

`case Move m` constrains the **runtime type**. `case Move m when m.entityId() > 100` adds a **value condition**. These are two different branching mechanisms; when optimizing, consider variant frequencies and value distributions.

Do not try to eliminate every case just to "have the fastest switch." Pattern matching prioritizes **clarity and compile-time checks**. If a real bottleneck exists, see the later sections on layout and batching trade-offs.

## 14. Pattern Variable Scope and Match Certainty

Variables declared in a pattern are scoped by **definite matching in control flow where the compiler knows the pattern matched**.

~~~java
if (command instanceof Damage(long id, int amount)) {
    System.out.println(id + ": " + amount);
}
// id and amount cannot be used here.
~~~

Inside a `case`:

~~~java
String summary = switch (command) {
    case Move(long id, Position p) ->
        "Move " + id + " to " + p;
    case Spawn s -> "Spawn " + s.entityId();
    case Damage d -> "Damage " + d.entityId();
    case Despawn d -> "Despawn " + d.entityId();
};
~~~

The `id` and `p` variables of the `Move` branch are not shared variables in the `Damage` branch. This prevents mismatched casts and accessing attributes of the wrong variant.

**Renaming pattern variables does not change record structure.** Sub-pattern order must match the **declaration order of record components**, not the variable names in the pattern.

For example, `record Move(long entityId, Position destination)` requires the first pattern for the ID and the second for `Position`. You cannot swap their order for aesthetics and expect the compiler to match by variable name.

## 15. Complete Java 21 Example: Contracted Command Model

The following example is a **self-contained program**. Save it as `VariantDemo.java` and compile/run with JDK 21. Types are nested inside a single class to avoid creating multiple files. They demonstrate:

- A sealed hierarchy with four variants.
- Records with compact constructors validating data.
- Type-based `switch` **without `default`**.
- Record patterns and nested record patterns.
- A `when` guard.
- Read-only outputs that do not mutate world state.

~~~java
import java.util.List;
import java.util.Objects;

public final class VariantDemo {
    sealed interface Command
            permits Spawn, Move, Damage, Despawn {}

    record Position(double x, double y) {
        Position {
            if (!Double.isFinite(x) || !Double.isFinite(y)) {
                throw new IllegalArgumentException(
                    "Position must be finite"
                );
            }
        }
    }

    record Spawn(
            long entityId,
            Position position,
            int initialHealth
    ) implements Command {
        Spawn {
            checkEntityId(entityId);
            Objects.requireNonNull(position, "position");
            if (initialHealth < 0) {
                throw new IllegalArgumentException(
                    "initialHealth cannot be negative"
                );
            }
        }
    }

    record Move(long entityId, Position destination)
            implements Command {
        Move {
            checkEntityId(entityId);
            Objects.requireNonNull(
                destination, "destination"
            );
        }
    }

    record Damage(long entityId, int amount)
            implements Command {
        Damage {
            checkEntityId(entityId);
            if (amount <= 0) {
                throw new IllegalArgumentException(
                    "amount must be positive"
                );
            }
        }
    }

    record Despawn(long entityId) implements Command {
        Despawn {
            checkEntityId(entityId);
        }
    }

    static void checkEntityId(long id) {
        if (id <= 0) {
            throw new IllegalArgumentException(
                "entityId must be positive"
            );
        }
    }

    static String label(Command command) {
        Objects.requireNonNull(command, "command");
        return switch (command) {
            case Spawn spawn ->
                "spawn:" + spawn.entityId();
            case Move move ->
                "move:" + move.entityId();
            case Damage damage ->
                "damage:" + damage.entityId();
            case Despawn despawn ->
                "despawn:" + despawn.entityId();
        };
    }

    // Record pattern including nested record destructuring.
    static String destination(Command command) {
        Objects.requireNonNull(command, "command");
        if (command instanceof
                Move(long id, Position(double x, double y))) {
            return id + " -> (" + x + ", " + y + ")";
        }
        return "not a Move command";
    }

    static String severity(Command command) {
        Objects.requireNonNull(command, "command");
        return switch (command) {
            case Damage(long id, int amount)
                    when amount >= 100 ->
                "large damage:" + id;
            case Damage(long id, int amount) ->
                "damage:" + id + ":" + amount;
            case Spawn s -> "no damage";
            case Move m -> "no damage";
            case Despawn d -> "no damage";
        };
    }

    public static void main(String[] args) {
        List<Command> commands = List.of(
            new Spawn(7, new Position(1.0, 2.0), 100),
            new Move(7, new Position(3.0, 4.0)),
            new Damage(7, 20),
            new Despawn(7)
        );

        for (Command command : commands) {
            System.out.println(label(command));
        }
        System.out.println(destination(commands.get(1)));
        System.out.println(severity(
            new Damage(7, 120)
        ));

        // Contract: Position always has finite numbers.
        try {
            new Position(Double.NaN, 1.0);
            throw new AssertionError("Should reject NaN");
        } catch (IllegalArgumentException expected) {
            System.out.println("Rejected invalid Position");
        }
    }
}
~~~

**Illustrative output:**

~~~text
spawn:7
move:7
damage:7
despawn:7
7 -> (3.0, 4.0)
large damage:7
Rejected invalid Position
~~~

The program above **describes** commands without applying them to a stateful world. That is intentional: **decoding/validating a command**, **classifying a command**, and **committing changes to the world** should have separate responsibility boundaries.

## 16. From Command Data to Independent Transformations

In DOP, having a sealed hierarchy does not mean cramming all business logic into methods on each record. You can organize it as:

~~~mermaid
flowchart LR
    A["External input: JSON / event"] --> B["Decode + validate"]
    B --> C["Sealed Command records"]
    C --> D{"Pattern switch / dispatch"}
    D --> E["Spawn handling"]
    D --> F["Move handling"]
    D --> G["Damage handling"]
    D --> H["Despawn handling"]
    E --> I["Validated changes"]
    F --> I
    G --> I
    H --> I
    I --> J["World commit with write ownership"]
    J --> K["Snapshot / output"]
~~~

**Input boundary:** the parser receives untrusted data, validates schema and types, and creates a valid `Spawn`, `Move`, `Damage`, or `Despawn`. Never blindly cast an unvalidated map into a record.

**Processing boundary:** a `switch` selects the algorithm suited to the variant. Handler functions can take snapshots/DTOs or contracted data-access interfaces rather than accessing global variables.

**Update boundary:** a commit step verifies ownership, versioning, and state-related invariants. Records are clear data, but **do not automatically provide transactions or thread safety**.

### Example Handler Returning a Result Without Mutating the World

Suppose we only need to convert a `Command` into audit data:

~~~java
record Audit(long entityId, String action, String detail) {}

static Audit toAudit(Command command) {
    return switch (command) {
        case Spawn(long id, Position p, int health) ->
            new Audit(id, "spawn",
                "position=" + p + ", health=" + health);
        case Move(long id, Position destination) ->
            new Audit(id, "move",
                "destination=" + destination);
        case Damage(long id, int amount) ->
            new Audit(id, "damage",
                "amount=" + amount);
        case Despawn(long id) ->
            new Audit(id, "despawn", "");
    };
}
~~~

This is a **supplementary snippet example**: place definitions in the same scope containing `Command`, or adjust modifiers/visibility appropriately if splitting into separate files. Variant structure gives the `Audit`-returning function strong typing without relying on stringly-typed field names.

## 17. Deeply Nested Record Patterns: Choosing a Reasonable Depth

Suppose:

~~~java
record Point2D(double x, double y) {}
record Bounds(Point2D min, Point2D max) {}
record Resize(long entityId, Bounds bounds) {}
~~~

A nested pattern can express the structure directly:

~~~java
if (value instanceof
        Resize(long id,
               Bounds(Point2D(double minX, double minY),
                      Point2D(double maxX, double maxY)))) {
    System.out.println(
        id + ": [" + minX + "," + minY +
        "] to [" + maxX + "," + maxY + "]"
    );
}
~~~

This is a standalone snippet where `value` has an appropriate reference type, such as `Object`. Record patterns can nest multiple levels when the record structure allows it.

**Do not destructure maximally just because syntax allows it.** If you only need `Bounds`, the pattern `Resize(long id, Bounds bounds)` is clearer. Very deep patterns make code harder to read, and with nullable reference components, nested matching introduces conditions easily overlooked.

Guidelines for choosing:

- Extract only the fields **the transformation actually reads**.
- If a sub-value has its own invariants, keep it as a **named record** rather than destructuring unconditionally.
- Validate data in constructors/decoders instead of repeating error branches in every switch.
- For complex algorithms, delegate from the switch to a named handler function; keep the switch strictly as **dispatch**.

## 18. Sealed Records, Enum, Tags, and Polymorphism

Not every multi-value model needs sealed records. Choose based on **whether variants carry different data shapes**.

| Design | Suitable When | Trade-off |
| --- | --- | --- |
| **`enum`** | Finite set of choices without varying per-choice data fields. | Adding many optional fields per enum constant can allow invalid states. |
| **Sealed interface + records** | Each variant has different required fields; want compiler-checked exhaustive switch. | Each variant is a type, increasing declarations and requiring model updates when adding variants. |
| **Single record + tag** | Data shapes are similar and difference is purely a status value. | If the tag dictates different required field sets, constructors carry heavy validation. |
| **Polymorphism/virtual methods** | Want behavior co-located with types and to add types without editing existing consumers. | Harder to centralize independent transformations in one place; trade-off depends on architecture. |
| **Visitor** | Need separated behavior, compatibility with older Java versions, or library conventions. | More boilerplate than pattern switch; adding visitors/variants requires coordinating both. |
| **Dynamic Map/JSON** | Transport boundary lacks full schema or represents arbitrary external data. | Must decode and validate before entering domain logic; type errors surface late. |

### Example Where `enum` Is Enough

~~~java
enum Direction {
    NORTH, SOUTH, EAST, WEST
}

static int deltaX(Direction direction) {
    return switch (direction) {
        case EAST -> 1;
        case WEST -> -1;
        case NORTH, SOUTH -> 0;
    };
}
~~~

Here the choices do not carry distinct payloads. Creating four final records and a sealed interface would only obscure the design.

### When Sealed Records Have an Advantage

If `PaymentCreated` has `transactionId, amount` while `PaymentCanceled` only has `transactionId, reason`, splitting into two records avoids carrying `amount=null` on a canceled object. **Each variant carries its own contract**; the compiler guides developers to the right fields for that variant.

### Open Plugin Problems

If a system must accept **new types defined by external plugins at runtime**, a closed sealed hierarchy may not fit that open boundary. You can use a non-sealed interface, a handler registry, or decode external data into a controlled internal set of commands. Do not force a closed model onto an open extension point.

## 19. Do Record Patterns Replace Optional Data States?

Suppose part of the data may have an **unknown position**. Two different models:

~~~java
record Actor(long id, Position position) {}
~~~

If `position=null` is allowed, every piece of code reading `position` must account for it. Options include:

1. Use an explicit optional data type, such as `Optional<Position>`, at an appropriate boundary.
2. Use **two variants**, such as `LocatedActor` and `UnlocatedActor`, if they genuinely differ in behavior and required fields.
3. Choose one record with an **explicit status** if an unknown position is merely temporary data and does not justify splitting variants.

**Do not use a sealed hierarchy solely to avoid every null** if it needlessly multiplies variants. And do not use `null` to conflate "unknown," "not applicable," "deleted," and "use default."

### Case Where a Nested Record Pattern Does Not Match

~~~java
Object value = new Actor(1, null);

if (value instanceof
        Actor(long id, Position(double x, double y))) {
    // Does not enter this branch because Position is null.
}
~~~

This does not throw an exception from `instanceof`; it is simply a **non-matching pattern**. However, if a switch only handles the case with a position and lacks an appropriate fallback, handling may be incomplete or fail at runtime depending on the switch and hierarchy.

**Preferred solution:** represent data meaning accurately in the model and validate inputs, rather than expecting pattern matching to enforce invariants for you.

## 20. Type Switch and ECS: Two Different Layers of Decisions

In an ECS system, we may receive **multiple command types** at the boundary:

~~~text
Spawn / Move / Damage / Despawn
          |
          v
pattern switch at command boundary
          |
          v
world / ECS component stores
          |
          v
MovementSystem reads Position + Velocity
DamageSystem reads Health + DamageEvents
RenderSystem reads Position + Sprite
~~~

**Sealed records** at input determine **command type and payload**. **ECS** organizes **entity state and processing by component sets**. These are not the same concern:

- A `Move` command is **a data value** describing intent.
- `Position`/`Velocity` are **state** components with lifecycles.
- `MovementSystem` can process millions of elements in batches; it does not need to switch on a command object for every entity on every tick.

Thus, you can use pattern `switch` **once at the boundary**, then feed data into numeric columns/chunks so hot kernels run without repeating type dispatch on every iteration.

### Avoid Allocating an Object for Every Small Calculation Just Because Records Exist

A record is great for clarity, but a `List<Position>` in standard Java is an **array of references to `Position` objects**, not a contiguous array of primitive `double` values. If you must compute millions of coordinates per frame, examine:

- Object count, allocation pressure, and garbage collection.
- Pointer indirection and data locality.
- JIT optimization opportunities such as escape analysis or scalar replacement in the specific context; do not assume they always occur.
- Cost of converting from record objects to primitive columns.
- Correctness of ID/entity mapping when reordering data.

**Clear logical design and good physical layout are complementary goals**, not mutually exclusive choices.

## 21. When a Hot Loop Needs a Columnar Layout

Suppose we need to update one million positions by velocity without checking command variants at every step. Instead of an array of records:

~~~java
record Motion(long entityId, double x, double vx) {}
~~~

we can use a columnar buffer for the kernel:

~~~java
final class MotionColumns {
    final long[] entityIds;
    final double[] x;
    final double[] vx;

    MotionColumns(long[] entityIds, double[] x, double[] vx) {
        if (entityIds == null || x == null || vx == null ||
            entityIds.length != x.length ||
            x.length != vx.length) {
            throw new IllegalArgumentException(
                "Columns do not have the same row count"
            );
        }
        // In this example, constructor clones to keep its own snapshot.
        this.entityIds = entityIds.clone();
        this.x = x.clone();
        this.vx = vx.clone();
    }
}

static void integrate(MotionColumns columns, double dt) {
    if (!Double.isFinite(dt) || dt < 0) {
        throw new IllegalArgumentException("Invalid dt");
    }
    for (int i = 0; i < columns.x.length; i++) {
        double next = columns.x[i] + columns.vx[i] * dt;
        if (!Double.isFinite(next)) {
            throw new ArithmeticException("Non-finite position");
        }
        columns.x[i] = next;
    }
}
~~~

This is a standalone illustrative snippet that can be placed in an appropriate Java class. The columnar portion uses **contiguous primitive arrays**; each row `i` across `entityIds`, `x`, and `vx` must belong to the same entity.

**Ownership limitations:** the arrays remain mutable; `final` fields only prevent reassigning field references. The example clones in the constructor to avoid sharing source arrays, while still allowing `integrate` to write into `x`. Achieving deep immutability requires a different design (snapshots, copy-on-write, write-restricted APIs). Checking `Double.isFinite` inside the loop may also affect auto-vectorization; further optimization must preserve equivalent result contracts and be measured on a real JVM.

### Grouping by Variant Before Numeric Processing

A pipeline can:

1. Use `switch` to classify `Command` into Spawn/Move/Damage/Despawn.
2. Collect **independent and order-equivalent** operations into batches.
3. Convert needed numeric fields into SoA or chunks when genuinely beneficial.
4. Run the kernel and record results with IDs/sequences.
5. Commit in the proper order and according to business rules.

**Do not arbitrarily group commands whose side effects depend on order.** For example, `Move` followed by `Despawn` for the same entity cannot be freely reordered; batch command processing must preserve sequence and authoritative state snapshots.

## 22. Distinguishing Branch Optimization from Data Optimization

A type-based `switch` can express **dispatch** more clearly than a chain of `if (x instanceof ...)`. However, actual performance depends on:

| Concern | Question to Ask |
| --- | --- |
| **Dispatch frequency** | Once per incoming command, or per entity across a million iterations? |
| **Variant distribution** | Which kind is common, and is data already grouped? |
| **Object memory** | How many records, how long do they live, and is GC a bottleneck? |
| **Access pattern** | Does the loop read the whole record or only two numbers across many records? |
| **JIT compiler** | Does it inline, devirtualize, or auto-vectorize in this specific case? |
| **Grouping** | Can variants with the same calculation be grouped without altering business order? |
| **Layout conversion** | Does copy/pack/scatter cost outweigh kernel gains? |
| **SIMD** | Are primitive data contiguous, operations independent, and how well do compiler/runtime support it? |

Never assert that type-based `switch` is **always faster** than virtual dispatch, or that records are always slower than hand-written classes. Bytecode, JIT optimizations, data distribution, allocation sites, and object lifetimes can change results. **JMH** or an appropriate harness verifies microbenchmarks; end-to-end profiling reveals production impact.

### The JVM Does Not Automatically Convert `List<Record>` to SoA

A Java record with primitive components is still a regular object in the Java programming model. A `Position[]` array stores **references**, not two guaranteed physically contiguous columns of `x` and `y` fields. If you want columnar locality, you must **design the appropriate layout** (e.g., primitive arrays, buffers, chunks) and measure again.

Likewise, automatic vectorization cannot be inferred solely from record-pattern syntax. Java also has specialized vector APIs at various stages of evolution across versions; this lesson does not rely on them and does not assume every runtime provides identical vectorization capabilities.

## 23. Correctness When Processing Variants in Batches or Concurrently

Sealed records make each command's data explicit, but **concurrency** introduces additional requirements:

- **Who owns state?** Does one thread process commands for an entity, or do multiple threads update concurrently?
- **Order per ID?** Can two commands with the same `entityId` be reordered?
- **Is the ID still valid?** An entity might already be despawned when a command arrives.
- **Which snapshot produced the result?** Can a computation based on state version 10 be committed when the world is already at version 11?
- **Are transactions needed?** Multiple fields/components may need to update as a single authoritative operation.
- **Are retries safe?** Reprocessing a `Damage` command could subtract health twice without an event ID or idempotency.

An illustrative flow:

~~~mermaid
flowchart TD
    A["Receive command with messageId + sequence"] --> B["Decode into sealed record"]
    B --> C["Validate + partition by entityId"]
    C --> D["Compute plan on snapshot"]
    D --> E["Check version and constraints"]
    E --> F["Commit under ownership"]
    F --> G["Publish snapshot / event"]
~~~

`record` does not make referenced inner objects deeply immutable; `sealed` does not prevent races; `switch` does not enforce ordering. All of these require **contracts for ownership, snapshots, ordering, and commit**.

## 24. Serialization and External Data Boundaries

External data often looks like:

~~~json
{
  "type": "move",
  "entityId": 7,
  "destination": { "x": 3.0, "y": 4.0 }
}
~~~

**JSON does not automatically become `Move` just because its structure resembles the record.** The decoder step must:

1. Verify `type` is permitted and check schema version.
2. Read `entityId` within its valid domain; never confuse IDs with array indexes.
3. Verify `destination` has both `x` and `y` of the right type and finite.
4. Construct `new Move(id, new Position(x,y))` so constructors validate invariants.
5. Return structured errors specifying invalid field types or paths.

When sending data outward, choose a **wire-format tag** like `"move"` as part of a versioned contract, rather than relying on `Class.getName()` or internal Java class names as an immutable public schema.

### Extending Variants and Compatibility

When adding a `Heal` command to the application:

- The compiler can require updating exhaustive switches after modifying the sealed hierarchy.
- Decoders/APIs must recognize the new wire tag and validate its structure.
- Older consumers may not understand the new message: a versioning strategy, rejection policy, or compatible evolution is required.
- Previously recorded event logs may hold old versions: conversion/migration policies are needed.

**Exhaustive `switch` is a compile-time aid inside Java code, not a schema negotiation mechanism across multiple services.**

## 25. Pitfalls and Remedies

| Pitfall | Consequence | Remedy |
| --- | --- | --- |
| One record for all variants with many `null` fields | Many invalid data combinations | Split into sealed records when variants carry distinct payloads. |
| Thinking `record` automatically ensures all values are valid | Negative IDs, `NaN`, and nulls still slip through | Validate contracts in compact constructors/decoders. |
| Thinking records are deeply immutable | Lists/arrays inside records can still mutate | Defensive copies and ownership policies. |
| Using nested record patterns on nullable components | Branches fail to match as expected | Check/forbid null or provide a meaningful fallback. |
| Adding `default` to every sealed switch | Hides newly added missing variants | Prefer exhaustive cases when the domain is closed. |
| General case placed before specific case | Dominance / unreachable case | Place guarded/specific cases before general cases. |
| Guards become the only place validating payloads | Other code paths still receive invalid values | Validate at record construction; use guards only to classify behavior. |
| Using preview syntax on Java 21 | Code fails to compile | Use standard Java 21 record patterns/switch. |
| Believing type-based `switch` automatically produces SIMD | Wrong performance conclusions | Use columnar data and measure compiler/JIT/runtime. |
| Processing millions of record objects without profiling | May incur GC/cache overhead from many references | Compare against primitive arrays/SoA/batch when bottlenecks appear. |
| Grouping commands by type and applying out of order | Alters business semantics | Preserve IDs, sequence, snapshots, and commit order. |
| Exposing Java class names as wire tags | Hard to evolve API and maintain compatibility | Use public schema/enum tags and explicit decoders. |
| Treating sealed hierarchies as open plugin extensibility | Blocks extensions outside the permitted list | Use open interfaces/registries at appropriate boundaries. |

## 26. Practice Exercises

### Exercise 1 — Choosing Data Shapes

A system has three messages:

~~~text
Started(jobId, startedAt)
Progress(jobId, percent)
Finished(jobId, success, outputUri?)
~~~

**Task:** Propose a sealed hierarchy with three records, each with appropriate components. Should `outputUri` only have meaning when successful? Explicitly decide how absence is represented and why.

*Hint:* Do not put all fields into one `JobMessage` with `type` and many `null`s. If `Finished` success/failure payloads differ substantially, consider two variants `Succeeded` and `Failed`; if differences are minor, one record with a clear validation contract can suffice.

### Exercise 2 — Nested Record Patterns

Given:

~~~java
record Point(int x, int y) {}
record Rectangle(Point topLeft, Point bottomRight) {}
~~~

**Task:** Write an `instanceof` record pattern that extracts `left`, `top`, `right`, and `bottom` directly from an `Object value` variable.

**Suggested solution:**

~~~java
if (value instanceof
        Rectangle(Point(int left, int top),
                  Point(int right, int bottom))) {
    System.out.println(
        left + "," + top + " -> " + right + "," + bottom
    );
}
~~~

*Follow-up question:* If `bottomRight` is null, does the pattern match? No: a nested `Point` pattern does not match null.

### Exercise 3 — Exhaustive Switch

Given `sealed interface Notification permits Email, Sms` and two corresponding records, write a `switch` returning the channel name **without `default`**. Then add a `Push` variant to the `permits` list.

*Guidance:* After updating the model and recompiling, any switch not handling `Push` must be updated to restore exhaustiveness. This is a strength of closed models when multiple independent operations evolve.

### Exercise 4 — Guards and Dominance

Given `record Temperature(double celsius)`, write two switch branches for `Temperature`: values of 40°C or higher are warnings; all other values are normal. Why must `case Temperature t` appear **after** the `when` branch?

**Guidance:** The general case covers every non-null `Temperature`; if placed first, the warning branch would be unreachable. Guards classify **valid** values; checking `Double.isFinite` belongs in the constructor.

### Exercise 5 — Choosing `enum` vs. `sealed`

One controller has only directions `NORTH, SOUTH, EAST, WEST`. Another accepts `MoveTo(x,y)`, `Rotate(angle)`, and `Stop()`.

**Question:** Which case fits `enum`, and which fits sealed records?

**Answer:** A direction set without varying payloads fits `enum`. Commands with different shapes and required fields fit a sealed hierarchy with records.

### Exercise 6 — Records Are Not Deeply Immutable

Given:

~~~java
record Scores(java.util.List<Integer> values) {}
~~~

You construct `Scores` from an `ArrayList`, then mutate the original list. Does the value observed via the record change? Add a compact constructor using `List.copyOf` and state its limitation.

**Guidance:** Sharing a reference to the same list makes changes observable through the record. `List.copyOf` creates a snapshot list unmodifiable via its API, but does not deep-copy mutable objects inside.

### Exercise 7 — Optimizing Numeric Loops

A system has 5 million `Position(x,y)` records and every tick only adds `vx`/`vy` to positions. The team proposes simply switching from `if/else` to pattern `switch`.

**Question:** Why is that insufficient to claim a performance gain?

*Guidance:* Dispatch is not the only factor; `List<Position>` holds object references and can be constrained by locality and GC. Measure kernels, branch distribution, cache, allocation, and the cost of converting to `double[] x/y/vx/vy` or chunks. Do not overlook correctness and ID mapping.

### Exercise 8 — Commit Boundaries and Ordering

Two commands for the same entity arrive in order: `Move(id, target)` followed by `Despawn(id)`. A batch grouping step runs all `Despawn` commands before all `Move` commands.

**Question:** Is the result still equivalent?

*Guidance:* Equivalence cannot be assumed. When `Despawn` runs first, `Move` may become an error or a no-op. Preserve per-ID/sequence ordering or prove transformations commute, handling commits and idempotency properly.

### Exercise 9 — Null at API Boundaries

A client sends `{"type":"move","entityId":7,"destination":null}`. The domain design forbids a null destination. Should you adjust the `switch` to default to coordinates `(0, 0)` or reject the request?

**Guidance:** Reject or return a structured validation error per contract. Do not silently replace null with `(0, 0)` unless business rules explicitly define that as the default. Record constructors help block invalid data.

### Exercise 10 — Open Design

A plugin API lets external libraries define hundreds of event types unknown to the host application at compile time. Is a single closed sealed interface appropriate for all event types?

**Guidance:** Not necessarily. You can use an open interface and handler registry at the plugin layer, then decode/normalize handled values into a closed internal sealed command set. External and internal boundaries have different evolution needs.

## 27. Adoption Checklist

Before adopting record patterns and pattern switches in production code:

1. **Java version:** Does the project target Java 21 or higher for this syntax?
2. **Variants:** Do variants genuinely have different data shapes, or is `enum`/a single record enough?
3. **Open vs. closed set:** Does `sealed` fit how new types and plugins are added?
4. **Invariants:** Do constructors/decoders validate IDs, `null`, numeric bounds, units, and missing values?
5. **Deep immutability:** Are there Lists, Maps, arrays, or mutable objects inside records? Who owns them?
6. **Exhaustiveness:** Does the switch cover all variants, and is `default` required by the contract?
7. **Null:** What do a `null` selector or `null` record components mean, and where are they handled?
8. **Guards/dominance:** Are specific cases placed before general cases so no branch is shadowed?
9. **Processing step:** Does the switch only dispatch, or is it mixing I/O/DB/commits that hinder testing?
10. **Ordering:** Can commands be grouped by kind, or is per-entity/event ordering mandatory?
11. **Performance:** Have you profiled existing code to determine whether the bottleneck is dispatch, allocation, or memory layout?
12. **API boundaries:** Are wire tags, schemas, and versions independent of Java class names and runtime details?

Only when these contracts hold is replacing an `instanceof` chain with `switch` a **sound design improvement**. Performance optimization is an additional decision driven by measurements.

## 28. Summary

- **Records** represent values with named data components; compact constructors enforce invariants at creation time.
- **Sealed hierarchies** restrict the set of variants; combined with records, they form a clear **sum-of-products** model for commands, events, and multi-shaped domain data.
- **Record patterns** destructure records, including nested ones; **pattern matching for switch** dispatches by type and binds variables without manual casts.
- **Exhaustiveness, guards, dominance, and null** are key details for correct switches: new cases must be considered when hierarchies change, specific cases precede general ones, and `null` has an explicit contract.
- **Records are not deeply immutable by default**; sealed types and pattern switches do not replace validation, ownership, transactions, ordering, or entity lifecycle checks.
- **Logical data modeling and physical layout are separate layers.** Records make domain APIs clear; hot loops may still need primitive arrays, SoA, chunks, ECS, or batching for locality.
- **Java 21 is the stable practical baseline** for this lesson's record patterns and pattern switches; verify your toolchain, benchmark on the target JVM, and keep feature-equivalent baselines.

**Closing question:** For a multi-variant model, can you specify **which types are valid variants, which fields are required for each, whether switches cover all cases and null, where write ownership lives, and whether data needs a different layout on hot loops**?
