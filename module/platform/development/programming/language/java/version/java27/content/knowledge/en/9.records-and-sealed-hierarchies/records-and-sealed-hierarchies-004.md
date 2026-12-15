# Sealed Classes, Sealed Interfaces, and the `permits` List in Java 27

In many applications, we know in advance the possible forms data can take. The result of processing a payment can be succeeded, failed, or pending confirmation; a node in an expression tree can be a constant, an addition, or a multiplication. With ordinary interfaces, other libraries or components could still create additional implementations outside the original model.

**Sealed classes** and **sealed interfaces** allow an API author to declare which **direct subtypes** are permitted to extend or implement a parent type. The **`permits`** clause is the list of those direct branches. Each branch then decides whether to close completely, close in a controlled manner, or reopen for free extension.

This has been a standard Java feature since Java 17 and continues to be supported in **Java 27**. The `sealed`, `record`, and `switch` pattern matching syntax used in this lesson are all stable features, requiring no preview flags. This article is based on [JLS 27, Chapter 8: Classes](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html), [Chapter 9: Interfaces](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-9.html), and [Chapter 14: Blocks, Statements, and Patterns](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-14.html).

## 1. Distinguishing `sealed`, `final`, and ordinary types

| Declaration | Extensibility | Use when |
| --- | --- | --- |
| Ordinary `class` | Can be subclassed if access and Java rules allow | You want to allow external classes to extend freely |
| Ordinary `interface` | Can be implemented or extended by other types | Designing an open contract for multiple components |
| `final class` | No class may extend it | The class is complete and needs no subclasses |
| `sealed class` | Only permitted **classes** may directly extend it | Class hierarchy with known branches |
| `sealed interface` | Only permitted **classes or interfaces** may directly implement or extend it | Set of result variants, events, AST nodes |
| `non-sealed class/interface` | Reopens a branch of a sealed parent | You want to control the top level while opening a specific branch |

`sealed` does not mean `final`: a sealed type can still have subtypes. `sealed` also does not mean immutable: a subtype can still hold mutable state. It restricts **the type hierarchy**, rather than limiting object counts or automatically validating per-object data.

When a parent type merely represents a general concept, an `abstract sealed class` or `sealed interface` is typically used. However, a `sealed class` does not have to be abstract and can be instantiated directly if its constructors permit.

## 2. Declaring a sealed interface with `permits`

Consider three states of an order:

~~~~java
sealed interface OrderStatus permits Created, Shipped, Cancelled {
}

record Created(String orderId) implements OrderStatus {
}

record Shipped(String orderId, String trackingCode) implements OrderStatus {
}

record Cancelled(String orderId, String reason) implements OrderStatus {
}
~~~~

Parts of the declaration:

1. `sealed interface OrderStatus` defines the parent type with a controlled list of implementations.
2. `permits Created, Shipped, Cancelled` names **every permitted direct branch**.
3. Each record has `implements OrderStatus` to confirm the direct relationship.
4. Records are **implicitly final**, so these branches cannot have further subclasses.

This models a value belonging to **one of three forms**. Callers work with variables of type `OrderStatus`, while each form holds the data relevant to it.

A new type not in the list is rejected by the compiler:

~~~~java
// INVALID EXAMPLE: Unknown is not in OrderStatus.permits.
final class Unknown implements OrderStatus {
}
~~~~

Simply adding `final` does not fix this; you must explicitly update the parent's `permits` list if this is genuinely a valid domain variant.

## 3. Declaring a sealed class

When branches need to inherit shared state and behavior from a class, a sealed class can be used:

~~~~java
import java.util.Objects;

abstract sealed class DeliveryFailure
        permits InvalidAddress, CarrierUnavailable {

    private final String message;

    protected DeliveryFailure(String message) {
        this.message = Objects.requireNonNull(message, "message");
    }

    public String message() {
        return message;
    }
}

final class InvalidAddress extends DeliveryFailure {
    InvalidAddress(String message) {
        super(message);
    }
}

final class CarrierUnavailable extends DeliveryFailure {
    CarrierUnavailable(String message) {
        super(message);
    }
}
~~~~

`DeliveryFailure` is `abstract` because creating a generic failure directly makes no sense; `sealed` ensures only two classes may directly extend it. Both subclasses choose `final` to close their branches.

**Important distinction:** a record cannot `extends` a sealed class because records already extend `java.lang.Record`. If you want the variants to be records, use a sealed **interface** as the parent type.

## 4. Rules for `permits`

### 4.1. `permits` only appears alongside `sealed`

~~~~java
// INVALID: missing sealed, yet permits is present.
interface Response permits Ok, Error {
}
~~~~

The `permits` clause does not replace `extends` or `implements`. It only declares which types are **authorized** to participate in the hierarchy; the subtypes themselves must still declare the inheritance relationship.

### 4.2. Listed names must be direct subtypes

For a sealed class, each entry in `permits` must be a class that **directly extends** the sealed class. For a sealed interface, each entry must be a class that **directly implements** or an interface that **directly extends** that sealed interface.

~~~~java
sealed interface Message permits TextMessage, MediaMessage {
}

record TextMessage(String text) implements Message {
}

sealed interface MediaMessage extends Message permits PhotoMessage {
}

record PhotoMessage(String url) implements MediaMessage {
}
~~~~

Relationship:

~~~~text
Message (sealed interface)
├── TextMessage (record, implicit final)
└── MediaMessage (sealed interface)
    └── PhotoMessage (record, implicit final)
~~~~

`PhotoMessage` is an **indirect subtype** of `Message`, so it appears in `MediaMessage.permits`, not in `Message.permits`. Listing `PhotoMessage` in `Message.permits` without a direct relationship causes a compiler error.

Each name in `permits` must refer to an accessible type with no duplicates, even if the same type is written under two different names. Listing order does not impose any business processing order.

### 4.3. Both sides of the relationship must match

~~~~java
// INVALID: B is in permits but does not directly extend A.
sealed class A permits B {
}

final class B {
}
~~~~

The declaration above is invalid because `B` does not declare `extends A`. Conversely, a class that directly writes `extends A` without being in the permitted list is also invalid.

### 4.4. Module and package restrictions

The Java 27 specification requires direct sealed branches to reside within the same management scope:

| Organization | Requirement |
| --- | --- |
| Sealed parent is in a **named module** | Every direct subtype permitted by `permits` must belong to the **same named module** as the parent |
| Sealed parent is in an **unnamed module** (common with classpath) | Every direct subtype must belong to the **same package** as the parent |

In a named module, subtypes may reside in different packages provided they remain in the same module and satisfy accessibility rules. In an unnamed module, merely being in the same module is not enough: they must be in the same package. You cannot pull an implementation from a completely different module into the direct subtype list simply by adding its name to `permits`.

The sealed parent and its subtypes must mutually reference each other via `permits` and `extends`/`implements`. Hence, Java requires them to belong to the same manageable compilation scope.

### 4.5. When can `permits` be omitted?

Java allows **inferring** the list of direct subtypes if they are declared in the **same compilation unit** (typically the same `.java` file), have a canonical name, and actually directly extend/implement the parent type.

~~~~java
// Entire example is in TokenDemo.java.
sealed interface Token {
}

record IdentifierToken(String text) implements Token {
}

record NumberToken(int value) implements Token {
}

public class TokenDemo {
    public static void main(String[] args) {
        Token token = new NumberToken(42);
        System.out.println(token);
    }
}
~~~~

The compiler infers that `Token` permits `IdentifierToken` and `NumberToken`. Omitting an explicit `permits` clause is valid here.

**The requirement is the same compilation unit, not merely the same package.** If you move the records to separate files, declare `permits IdentifierToken, NumberToken` on the parent interface. Local classes or anonymous classes do not qualify as inferred subtypes through this mechanism because they lack an appropriate canonical name. If there is no `permits` clause and no valid direct subtypes to infer, the sealed declaration fails to compile.

## 5. Every direct subtype must choose how to handle extension

Java requires a class directly extending a sealed parent to explicitly state its decision for the branch's future:

| Modifier on subclass | Meaning | Consequence |
| --- | --- | --- |
| `final` | Terminates the branch | No further subclasses allowed |
| `sealed` | Continues controlled branching | Must specify or allow inferring its direct subtypes |
| `non-sealed` | Reopens the branch | Other types may extend per ordinary access rules |

For a **direct subinterface**, only `sealed` and `non-sealed` are options; an interface cannot be declared `final`. For a **record**, `final` is implicit; for an **enum** implementing a sealed interface, closed inheritance status is determined implicitly by enum rules.

### 5.1. `final` terminates a branch

~~~~java
sealed interface UserEvent permits LoginEvent, LogoutEvent {
}

record LoginEvent(String userId) implements UserEvent {
}

final class LogoutEvent implements UserEvent {
    private final String userId;

    LogoutEvent(String userId) {
        this.userId = userId;
    }
}
~~~~

`LoginEvent` is implicitly final because it is a record. `LogoutEvent` is a regular class, so it declares `final` explicitly.

### 5.2. `sealed` continues controlled branching

~~~~java
sealed interface Command permits ReadCommand, WriteCommand {
}

record ReadCommand(String key) implements Command {
}

sealed interface WriteCommand extends Command
        permits CreateCommand, DeleteCommand {
}

record CreateCommand(String key, String value)
        implements WriteCommand {
}

record DeleteCommand(String key) implements WriteCommand {
}
~~~~

At the `Command` level, the direct branches are only `ReadCommand` and `WriteCommand`. At the `WriteCommand` level, they are `CreateCommand` and `DeleteCommand`. Each level manages its own `permits` list.

### 5.3. `non-sealed` reopens a specific branch

~~~~java
sealed interface Notification
        permits EmailNotification, ExternalNotification {
}

record EmailNotification(String recipient, String body)
        implements Notification {
}

non-sealed interface ExternalNotification extends Notification {
}

record ChatNotification(String channel, String body)
        implements ExternalNotification {
}

final class PushNotification implements ExternalNotification {
}
~~~~

`ChatNotification` and `PushNotification` are not **direct** subtypes of `Notification`, so they do not need to appear in `Notification.permits`. They simply implement the reopened `ExternalNotification` branch. Other implementations can continue to appear where access rules permit.

Consequence: a sealed parent does not guarantee a **finite number of leaf classes** if it contains a `non-sealed` branch. It guarantees a controlled set of **direct branches**.

`non-sealed` is only valid when a class or interface has a **direct** sealed superclass or sealed superinterface. You cannot arbitrarily put `non-sealed` on an ordinary type with no sealed parent and expect it to have meaning.

## 6. Choosing sealed + record vs. enum

When variants carry different data, a sealed interface combined with records usually expresses the model more accurately than an enum:

~~~~java
sealed interface PaymentOutcome permits Paid, Declined, Pending {
}

record Paid(String transactionId) implements PaymentOutcome {
}

record Declined(String reason) implements PaymentOutcome {
}

record Pending(long estimatedSeconds) implements PaymentOutcome {
}
~~~~

Each form is a distinct type with its own data. Conversely, if you need a set of constant names with no per-case data structures, an enum remains simpler:

~~~~java
enum PaymentState {
    PAID,
    DECLINED,
    PENDING
}
~~~~

An enum can also directly implement a sealed interface if listed in `permits`:

~~~~java
sealed interface ProcessingResult permits Finished, Aborted {
}

record Finished(int processedCount) implements ProcessingResult {
}

enum Aborted implements ProcessingResult {
    CANCELLED_BY_USER,
    TIMEOUT
}
~~~~

Do not write `final enum`; Java determines an enum's inheritance status implicitly. Likewise, do not write `final record`.

## 7. Sealed types enable exhaustive handling with `switch`

In Java 27, pattern matching for `switch` is a stable feature. Given a sealed interface with closed branches, the compiler checks whether a `switch` expression covers all cases.

Here is a complete program you can save as `PaymentExample.java`:

~~~~java
import java.util.Objects;

sealed interface PaymentOutcome permits Paid, Declined, Pending {
}

record Paid(String transactionId) implements PaymentOutcome {
}

record Declined(String reason) implements PaymentOutcome {
}

record Pending(long estimatedSeconds) implements PaymentOutcome {
}

public class PaymentExample {
    static String describe(PaymentOutcome outcome) {
        return switch (Objects.requireNonNull(outcome, "outcome")) {
            case Paid paid ->
                    "Paid: " + paid.transactionId();
            case Declined declined ->
                    "Declined: " + declined.reason();
            case Pending pending ->
                    "Pending, estimated " + pending.estimatedSeconds() + " seconds";
        };
    }

    public static void main(String[] args) {
        PaymentOutcome result = new Paid("TX-1001");
        System.out.println(describe(result));
    }
}
~~~~

No `default` branch is needed, because the three branches `Paid`, `Declined`, and `Pending` cover the entire permitted subtype set and none of them can have subclasses.

If a `Refunded` variant is later added to `PaymentOutcome.permits`, `switch` expressions that do not handle it will no longer be exhaustive upon recompilation. Thus, the compiler helps detect missing business branches.

### 7.1. When a `non-sealed` branch exists

A `non-sealed` branch allows unknown future subtypes. However, a pattern matching the type of **the entire open branch** can still cover all subtypes of that branch:

~~~~java
sealed interface Result permits Success, ExtensionFailure {
}

record Success(String value) implements Result {
}

non-sealed interface ExtensionFailure extends Result {
    String message();
}

record RemoteFailure(String message) implements ExtensionFailure {
}

class ResultFormatter {
    static String format(Result result) {
        return switch (result) {
            case Success success -> success.value();
            case ExtensionFailure failure -> failure.message();
        };
    }
}
~~~~

`case ExtensionFailure failure` handles all current or future implementations of `ExtensionFailure`. The compiler still considers the `switch` exhaustive over the parent type `Result`.

### 7.2. Handling `null` and guards

Being `sealed` does not make `null` a subtype. By default, when a `switch` selector is null without an appropriate null-handling label, Java throws `NullPointerException`. If the contract permits null, you can add:

~~~~java
static String describeNullable(PaymentOutcome outcome) {
    return switch (outcome) {
        case null -> "No result yet";
        case Paid paid -> "Paid: " + paid.transactionId();
        case Declined declined -> "Declined: " + declined.reason();
        case Pending pending -> "Pending";
    };
}
~~~~

If null input is prohibited, use `Objects.requireNonNull` at the method boundary as in the main example.

A guard of the form `case SomeType value when condition ->` only matches values that satisfy **both the type and the condition**. Therefore, a guarded case does not automatically cover the entire subtype; check the `switch` exhaustiveness rules when using guards.

### 7.3. Changing the hierarchy after compilation

The compiler verifies exhaustiveness based on the subtypes known **at compile time**. If a library containing a sealed type is updated without recompiling a dependent program, runtime errors or binary compatibility issues can occur. When modifying a `permits` list in a widely used API, rebuild and retest dependent components.

Avoid adding `default` to every `switch` over a closed set of branches just to avoid updating cases later. Doing so hides the very compiler warning that is useful when adding a new variant. For partially open hierarchies, use a case covering the open branch or an intentionally designed fallback.

## 8. Reflection: inspecting permitted subtypes

The `java.lang.Class` API provides:

- `Class.isSealed()`: indicates whether a class or interface is sealed.
- `Class.getPermittedSubclasses()`: returns the permitted **direct** subtypes obtainable at runtime.

Complete example, saved as `SealedReflectionDemo.java`:

~~~~java
import java.util.Arrays;

sealed interface Event permits Started, Stopped {
}

record Started(long atMillis) implements Event {
}

record Stopped(long atMillis) implements Event {
}

public class SealedReflectionDemo {
    public static void main(String[] args) {
        Class<Event> type = Event.class;
        System.out.println(type.isSealed()); // true

        Class<?>[] direct = type.getPermittedSubclasses();
        String[] names = Arrays.stream(direct)
                .map(Class::getSimpleName)
                .sorted()
                .toArray(String[]::new);
        System.out.println(Arrays.toString(names));
        // [Started, Stopped]

        System.out.println(Started.class.isSealed()); // false
    }
}
~~~~

The API **does not guarantee the order** of results from `getPermittedSubclasses()`. For non-sealed types, the method returns **null**, not an empty array. For sealed types, it returns a non-null array, though it might omit a subtype if the class loader cannot obtain the corresponding `Class`. Check `isSealed()` before using it.

Reflection serves structural inspection tools, documentation generation, or type-system analysis. For normal business logic, prefer static compiler type checking and `switch` where appropriate.

## 9. Common design and compilation errors

| Situation | Cause | Fix |
| --- | --- | --- |
| Subclass reports it is not allowed to extend | Not listed in `permits` of the direct parent | Update the list at the right level if domain allows |
| Already in `permits` yet still fails | Missing direct `extends`/`implements` relationship | Declare the relationship properly or remove the invalid name |
| Direct subclass missing modifier | Did not choose `final`, `sealed`, or `non-sealed` | Decide and declare the branch's extensibility |
| Direct subinterface missing modifier | Did not choose `sealed` or `non-sealed` | Declare one of the two |
| `permits` appears on an ordinary type | Missing `sealed` declaration | Add `sealed` or remove `permits` |
| `non-sealed` reports an error | No direct sealed parent | Remove the modifier or fix hierarchy design |
| Subtype in a different named module | Violates same-module constraint | Organize the sealed hierarchy in the same named module |
| Subtype in a different package in unnamed module | Violates same-package constraint | Move to the same package or organize a proper named module |
| Omitting `permits` then moving subtype to another file | Compiler cannot infer from current compilation unit | Write `permits` explicitly |
| `switch` expression missing case | Does not cover all sealed branches | Add the missing cases and recompile |
| `switch` fails on null | No null-handling branch | Use `case null` or reject null per contract |
| Trying to declare a record extending a sealed class | Record already extends `java.lang.Record` | Use a sealed interface or a regular class |

### Sealed does not replace all design constraints

`sealed` does not automatically validate input data, make objects immutable, prevent side effects, or replace access control rules. A `permits`-listed class can still accept invalid arguments if its constructor does not validate them. A `final` class can still mutate internal state.

In particular, `sealed` is unsuitable if the primary purpose of an API is allowing **out-of-module** plugins to directly implement a new interface. When an extension point is needed, use an open interface or design a deliberately published `non-sealed` branch.

## 10. Selection criteria in Java 27 projects

| Scenario | Suitable representation |
| --- | --- |
| Simple set of constants with no per-constant data | `enum` |
| A few result variants carrying different data | `sealed interface` combined with `record` |
| Subclasses needing shared state/behavior from a parent class | `abstract sealed class` and its subclasses |
| Hierarchy requiring multi-level control | Multiple `sealed` layers with individual `permits` |
| Wanting to leave one branch open for extension | `non-sealed` at that exact direct branch |
| Public plugin API for third parties to add implementations | Ordinary interface or an intentional open branch |

When evolving a sealed API, treat adding, removing, or renaming permitted subtypes as a **contract change**. A new variant may require updates to client switches and processing logic. Recompile dependent modules, check for unhandled branches, and document changes in the API documentation.

Checklist before finalizing design:

- [ ] Parent type is `sealed class` or `sealed interface` matching the intended purpose and inheritance capability.
- [ ] `permits` lists the exact **direct subtypes** with no duplicates.
- [ ] Subtypes have the corresponding `extends`/`implements` relationships.
- [ ] Types reside in the same named module, or the same package if in an unnamed module.
- [ ] Direct classes choose `final`, `sealed`, or `non-sealed`; records/enums follow implicit rules.
- [ ] Direct subinterfaces choose `sealed` or `non-sealed`.
- [ ] If `permits` is omitted, direct subtypes qualify for inference in the **same compilation unit**.
- [ ] `switch` handles all subtypes, including null policy if applicable.
- [ ] Each subtype's data is validated and protected for immutability as needed.
- [ ] Dependent components are recompiled and retested if the sealed hierarchy changes.

## References

- [JLS Java SE 27, sections 8.1.1.2 and 8.1.6 – Sealed Classes and Permitted Direct Subclasses](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.1.6).
- [JLS Java SE 27, sections 9.1.1.4 and 9.1.4 – Sealed Interfaces and Permitted Direct Subinterfaces](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-9.html#jls-9.1.4).
- [JLS Java SE 27, section 14.11.1 – Exhaustive Switch Blocks](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-14.html#jls-14.11.1).
- [Java SE 27 API: Class.isSealed() and Class.getPermittedSubclasses()](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Class.html).

Sealed classes and sealed interfaces define the boundaries of a type hierarchy that an author wants to control. **`permits` lists only the direct branches**, while `final`, `sealed`, and `non-sealed` determine how those branches may evolve further. Understanding this relationship helps design tight data models, combine cleanly with records, and leverage the compiler's exhaustiveness checking in Java 27.
