# Final, Sealed, and Non-Sealed in Type Hierarchies

When designing class and interface hierarchies in Java 27, an important question is: **who is allowed to create subtypes, and where should extensibility stop?** Java provides three direct controls: `final` to terminate inheritance, `sealed` to restrict which direct subtypes are permitted, and `non-sealed` to deliberately reopen extensibility on a branch of the hierarchy.

These mechanisms are especially useful when modeling state sets, event kinds, processing outcomes, or expression trees using classes, interfaces, and records. They also work together with pattern matching in `switch` so the compiler checks which cases the program must handle.

This lesson uses features that have been stabilized in modern Java and remain applicable within the Java 27 learning scope. The examples do not require enabling preview features.

## 1. Why control inheritance?

Suppose a program has a processing result interface:

~~~java
interface PaymentResult {
}
~~~

If the interface is public and has no further restrictions, classes elsewhere can create additional implementations:

~~~java
class Accepted implements PaymentResult {
}

class Rejected implements PaymentResult {
}

class UnknownResult implements PaymentResult {
}
~~~

This design is appropriate when an application wants external code to add new types. However, if the business domain defines an exact set of cases, leaving it completely open prevents the compiler from knowing all variants that must be handled.

Using `sealed`, we can explicitly declare the list of accepted direct subtypes:

~~~java
sealed interface PaymentResult permits Accepted, Rejected {
}

final class Accepted implements PaymentResult {
}

final class Rejected implements PaymentResult {
}
~~~

Now a third unlisted class cannot directly `implements PaymentResult` under standard Java rules. The hierarchy is controlled right at the parent type's declaration.

Note: `sealed` restricts **direct subtypes**. A branch can still be extended further if a permitted subtype is declared `non-sealed`; a later section analyzes this.

## 2. Distinguishing final, sealed, and non-sealed

| Keyword | Meaning for the hierarchy | Can it have new direct subtypes? | When to use |
|---|---|---|---|
| `final` | The class is the end of inheritance | No | Data or behavior types that should not be subclassed |
| `sealed` | Class/interface accepts only permitted direct subtypes | Only types in `permits` or validly inferred | Business domain with a controlled list of kinds |
| `non-sealed` | A direct branch of a `sealed` type is reopened | Yes, per standard inheritance rules | Keep the core closed while allowing one branch to extend |

The relationship can be visualized as:

~~~text
                  sealed Shape
                  /     |     \
                 /      |      \
          final Circle  sealed Polygon  non-sealed CustomShape
                         /     \                 |
                final Triangle final Square     +-- PartnerShape
                                                 +-- AnotherShape
~~~

`Shape` restricts its three direct subtypes to `Circle`, `Polygon`, and `CustomShape`. `Polygon` further restricts its own subtypes. `CustomShape` is extensible, so deeper types beneath this branch do not need to appear in `Shape`'s `permits` list.

The difference lies in **inheritance rights** of each branch, not the number of objects that can be created. A `final` class can still have many instances created, and a `sealed` class can still hold ordinary state and behavior.

## 3. final: the endpoint of an inheritance branch

### 3.1. final class

Declaring a `final class` prevents other classes from extending it:

~~~java
public final class CurrencyCode {
    private final String value;

    public CurrencyCode(String value) {
        this.value = java.util.Objects.requireNonNull(value);
    }

    public String value() {
        return value;
    }
}
~~~

The following code is invalid:

~~~java
// Compilation error: CurrencyCode is final
// class SpecialCurrencyCode extends CurrencyCode { }
~~~

A `final` class can still implement interfaces:

~~~java
interface Printable {
    String print();
}

final class Receipt implements Printable {
    @Override
    public String print() {
        return "Receipt";
    }
}
~~~

However, `Receipt` cannot have subclasses.

### 3.2. final method does not mean final class

An ordinary class can allow inheritance while forbidding overriding specific methods:

~~~java
class BaseService {
    public final String protocolVersion() {
        return "v1";
    }

    public String handle() {
        return "base";
    }
}

class CustomService extends BaseService {
    @Override
    public String handle() {
        return "custom";
    }

    // Cannot override protocolVersion():
    // public String protocolVersion() { return "v2"; }
}
~~~

`final` on a method prevents overriding that method. Other non-`final` instance methods can still be overridden if access and inheritance rules permit.

### 3.3. final variable does not mean immutable object

~~~java
final StringBuilder builder = new StringBuilder("Java");

builder.append(" 27");                 // Valid
System.out.println(builder);          // Java 27
// builder = new StringBuilder();     // Error: cannot reassign final variable
~~~

`final` on a reference variable only prevents reassigning the variable; the object's state may still change. Thus, distinguish between `final class`, `final method`, and `final variable`.

A class cannot be both `abstract` and `final` because an abstract class needs to be completable via subclasses, whereas `final` forbids that. An interface cannot be declared `final interface`; to control implementing types, use `sealed interface`.

## 4. sealed: declaring permitted subtypes

### 4.1. sealed class syntax

~~~java
abstract sealed class Document permits Invoice, Note {
}

final class Invoice extends Document {
}

non-sealed class Note extends Document {
}
~~~

In this example:

- `Document` is an abstract class restricting its direct subclasses to `Invoice` and `Note`.
- `Invoice` closes its branch with `final`.
- `Note` reopens inheritance with `non-sealed`.
- A new class cannot directly `extends Document` unless permitted by `Document`'s declaration.

A `sealed` class is **not required** to be `abstract`. A concrete `sealed class` can still be instantiated if constructors and access allow. This must be remembered when writing a `switch` intended to cover all values of the parent type.

### 4.2. sealed interface syntax

An interface can restrict both implementing classes and subinterfaces:

~~~java
sealed interface Message permits TextMessage, MediaMessage {
}

record TextMessage(String text) implements Message {
}

non-sealed interface MediaMessage extends Message {
}
~~~

`TextMessage` is a record and is implicitly `final`, so no extra modifier needs to be written. `MediaMessage` is an open subinterface; other classes can implement `MediaMessage` without appearing in `Message`'s `permits` list.

A direct subinterface of a `sealed interface` normally requires `sealed` or `non-sealed`. There is no concept of a `final interface`.

### 4.3. permits only lists direct subtypes

~~~java
sealed interface Root permits Branch {
}

non-sealed interface Branch extends Root {
}

final class Leaf implements Branch {
}
~~~

`Leaf` is an indirect subtype of `Root` through `Branch`. `Leaf` does not need to—and must not—be listed in `Root`'s `permits` as a direct subtype.

A quick check is to inspect the `extends` or `implements` clause of the listed type: it must directly declare the relationship to the corresponding `sealed` type.

## 5. Mandatory rules for direct subtypes

When a class or interface directly extends or implements a `sealed` type, Java requires that type to explicitly specify how the hierarchy proceeds from there.

For an **ordinary class** that is a direct subtype, exactly one of three states must be chosen:

- `final`: no further subclasses.
- `sealed`: continues restricting its direct subclasses.
- `non-sealed`: reopens inheritance under ordinary rules.

For a **direct subinterface**, choose `sealed` or `non-sealed`. A **record** is allowed to directly implement a `sealed` interface because records are implicitly `final`. Enums also have their own final/sealed rules in the specification, though in new data models, records are often clearer and more concise.

Invalid example because the implementing class has not specified a state:

~~~java
sealed interface Command permits Start {
}

// Compilation error: missing final, sealed, or non-sealed
// class Start implements Command {
// }
~~~

Fixed version:

~~~java
sealed interface Command permits Start {
}

final class Start implements Command {
}
~~~

You cannot declare `final sealed class` or `sealed non-sealed class` because those modifiers describe mutually exclusive inheritance directions.

## 6. non-sealed: deliberately reopening a branch

`non-sealed` means **removing the restriction on direct subtypes for the current branch**. It is only valid when that class or interface has at least one direct superclass or direct superinterface carrying the `sealed` modifier.

~~~java
sealed interface PluginEvent permits BuiltInEvent, ExtensionEvent {
}

record BuiltInEvent(String code) implements PluginEvent {
}

non-sealed interface ExtensionEvent extends PluginEvent {
}

final class ThirdPartyEvent implements ExtensionEvent {
}
~~~

`ThirdPartyEvent` is valid even though it is not listed in `PluginEvent`, because it goes through the reopened `ExtensionEvent` branch. External classes can continue implementing `ExtensionEvent` if access/module rules permit.

Conversely, the following declaration is an error:

~~~java
// Compilation error: no sealed direct superclass/superinterface
// non-sealed class OrdinaryClass {
// }
~~~

A class extending **directly from a non-sealed class** returns to ordinary inheritance rules. It does not automatically inherit the `non-sealed` modifier, nor may it use that modifier unless it has another direct `sealed` parent type.

`non-sealed` only governs type extensibility. It does not bypass constructor visibility, `private`, `package-private`, `final method`, or other Java constraints.

## 7. Combining sealed across multiple levels

A hierarchy can have multiple levels of control:

~~~java
sealed interface Expression permits Literal, Operation {
}

record Literal(int value) implements Expression {
}

sealed interface Operation extends Expression
        permits Add, Multiply {
}

record Add(Expression left, Expression right)
        implements Operation {
}

record Multiply(Expression left, Expression right)
        implements Operation {
}
~~~

Diagram:

~~~text
sealed Expression
├── Literal                  (record, implicitly final)
└── sealed Operation
    ├── Add                  (record, implicitly final)
    └── Multiply             (record, implicitly final)
~~~

`Expression` knows only two direct subtypes: `Literal` and `Operation`. `Operation` in turn specifies its own two direct subtypes.

Benefits of a multi-level structure:

- Each level clearly expresses the boundary of a group of concepts.
- You can handle `Operation` generically or distinguish `Add` and `Multiply` as needed.
- When adding a new operation, you change the `permits` set at the level owning operations; `switch` sites can be flagged by the compiler for updates.

Avoid creating too many `sealed` layers just to reduce lines in a `switch`. The hierarchy should reflect meaningful domain relationships.

## 8. Records and sealed hierarchies

A record is a class specialized for data. A record declaration generates private `final` component fields, accessors, the appropriate constructor, and methods such as `equals`, `hashCode`, and `toString` according to language rules.

Example:

~~~java
sealed interface Response permits Success, Failure {
}

record Success(String body) implements Response {
}

record Failure(int statusCode, String reason) implements Response {
}
~~~

This is a concise way to model data variants:

- `Response` restricts the set of supported variants.
- `Success` and `Failure` carry the data corresponding to each variant.
- Records are implicitly `final`; there is no need to declare `final record`.
- The compiler can verify that valid instances of `Response` belong to the permitted variants.

### 8.1. Why don't records use sealed or non-sealed?

A record is implicitly a `final` class, so it cannot serve as a superclass for other classes. Both `sealed record` and `non-sealed record` declarations are invalid. A record also cannot arbitrarily extend a developer-defined class: it extends `java.lang.Record`.

Therefore, when combining records with a type hierarchy, usually place a **sealed interface** at the root and have the records `implements` that interface.

~~~java
sealed interface TaskState permits Queued, Running, Completed {
}

record Queued() implements TaskState {
}

record Running(int percent) implements TaskState {
}

record Completed(String result) implements TaskState {
}
~~~

If the domain needs a branch that allows further class inheritance, use an ordinary class with the appropriate modifier instead of a record at that branch.

### 8.2. final does not guarantee deep immutability

A record has `final` component fields, yet a component can reference a mutable object. For example:

~~~java
record Batch(java.util.List<String> items) {
}

var items = new java.util.ArrayList<String>();
items.add("A");
Batch batch = new Batch(items);

items.add("B");
System.out.println(batch.items()); // [A, B]
~~~

If state protection is required, the record design must perform defensive copying or use immutable components as needed. Being implicitly `final` only controls inheritance and reassignment of component fields.

## 9. Package scope, module scope, and permits rules

Java does not allow a `sealed` hierarchy to be scattered arbitrarily across unrelated modules.

| Context | Permitted locations for direct subtypes |
|---|---|
| Sealed type belongs to a **named module** | Direct subtypes must belong to the **same named module**; they may be in different packages if access allows |
| Sealed type belongs to an **unnamed module** | Direct subtypes must belong to the **same package** |

Example with files in the same package:

~~~text
src/
└── example/
    └── model/
        ├── Shape.java
        ├── Circle.java
        └── Rectangle.java
~~~

Contents of `Shape.java`:

~~~java
package example.model;

public sealed interface Shape permits Circle, Rectangle {
}
~~~

Contents of `Circle.java`:

~~~java
package example.model;

public record Circle(double radius) implements Shape {
}
~~~

Contents of `Rectangle.java`:

~~~java
package example.model;

public record Rectangle(double width, double height)
        implements Shape {
}
~~~

This is a valid structure when compiling files in the same package. In a project using named modules, direct subtypes can live in different packages yet must still reside in the same module, while ensuring they can access each other according to Java rules.

### 9.1. When can permits be omitted?

If the valid direct subtypes are declared **within the same compilation unit (i.e., source file)** as the `sealed` type, the compiler can infer the permitted list from those declarations.

~~~java
sealed interface Token {
}

record Word(String text) implements Token {
}

record End() implements Token {
}
~~~

All three declarations are in the same file, so `permits Word, End` is not required. Inferred types must have valid canonical names; local or anonymous classes do not participate in this inferred list.

For hierarchies spanning multiple files, declare `permits` explicitly. **Being in the same package does not mean `permits` can be omitted if the classes are in different source files.**

### 9.2. Names in permits must be valid

The `permits` list:

- Contains only types accessible in the declaration's context.
- Must not list the same type multiple times.
- Each type must genuinely be a direct subtype of the `sealed` type.
- Must obey the same-named-module or same-package-in-unnamed-module rule.

For example, `sealed interface A permits C` where `C` only indirectly implements `A` is invalid. When using separate files, check both the parent's `permits` clause and the child's `implements`/`extends`.

## 10. Combining sealed with pattern matching in switch

A major benefit of a `sealed` hierarchy is **exhaustiveness checking** when using `switch`.

Given the hierarchy:

~~~java
sealed interface Outcome permits Ok, Error {
}

record Ok(String value) implements Outcome {
}

record Error(String message) implements Outcome {
}
~~~

It can be handled as:

~~~java
static String describe(Outcome outcome) {
    return switch (outcome) {
        case Ok ok -> "Success: " + ok.value();
        case Error error -> "Failure: " + error.message();
    };
}
~~~

The `switch` expression covers both direct subtypes of the `Outcome` interface, so no `default` is needed. If a new variant is added to `permits`, the compiler will detect `switch` expressions that are no longer exhaustive upon recompilation.

This makes state-handling code clearer because each variant has its own branch.

### 10.1. What happens with a non-sealed branch?

Suppose one branch is declared `non-sealed`:

~~~java
sealed interface Notice permits InternalNotice, ExternalNotice {
}

record InternalNotice(String text) implements Notice {
}

non-sealed interface ExternalNotice extends Notice {
}
~~~

Any class implementing `ExternalNotice` is also a `Notice`. When using `switch`, a branch `case ExternalNotice external` can cover all implementations of that interface:

~~~java
static String category(Notice notice) {
    return switch (notice) {
        case InternalNotice internal -> "Internal";
        case ExternalNotice external -> "External";
    };
}
~~~

The fact that `switch` is considered exhaustive does not mean the compiler knows all **concrete classes** under `ExternalNotice`. It simply knows the `case ExternalNotice` branch will handle any instance of those classes.

### 10.2. How is null handled?

`null` is not a subtype of any `sealed` type. A `switch` on a `null` reference normally throws `NullPointerException` if there is no `case null` branch.

Explicit handling example:

~~~java
static String describeNullable(Outcome outcome) {
    return switch (outcome) {
        case null -> "No result yet";
        case Ok ok -> "Success: " + ok.value();
        case Error error -> "Failure: " + error.message();
    };
}
~~~

Or, if `null` is invalid input, use `Objects.requireNonNull(outcome)` before the `switch`.

Determine the null policy based on the data's meaning; `sealed` does not automatically make references non-null.

### 10.3. When evolving new variants

If client code was compiled against an older subtype set while the `permits` set changed at runtime, a `switch` previously deemed exhaustive at compile time may encounter `MatchException` in certain unmatched cases at runtime. Therefore, when extending a sealed hierarchy used in `switch`, recompile and test affected consumers.

Avoid adding `default` merely to mask missing known variants when the goal is letting the compiler remind you to update logic. A `default` with genuine business meaning remains a valid choice.

## 11. Complete example: notification hierarchy

The following example places all declarations in a single file `NotificationDemo.java`. It demonstrates all three directions `final`, `sealed`, and `non-sealed`, records, and `switch` pattern matching.

~~~java
import java.util.Objects;

public class NotificationDemo {
    sealed interface Notification
            permits Email, Push, PartnerNotification {
    }

    // Records are implicitly final.
    record Email(String address) implements Notification {
        Email {
            Objects.requireNonNull(address, "address");
        }
    }

    record Push(String token) implements Notification {
        Push {
            Objects.requireNonNull(token, "token");
        }
    }

    // Branch allowing partners to create subclasses.
    static non-sealed class PartnerNotification implements Notification {
        private final String source;

        PartnerNotification(String source) {
            this.source = Objects.requireNonNull(source, "source");
        }

        String source() {
            return source;
        }
    }

    static final class MarketplaceNotification
            extends PartnerNotification {
        MarketplaceNotification() {
            super("Marketplace");
        }
    }

    static String summarize(Notification notification) {
        Objects.requireNonNull(notification, "notification");

        return switch (notification) {
            case Email email ->
                    "Email to: " + email.address();
            case Push push ->
                    "Push token: " + push.token();
            case PartnerNotification partner ->
                    "Partner: " + partner.source();
        };
    }

    public static void main(String[] args) {
        Notification email = new Email("an@example.test");
        Notification partner = new MarketplaceNotification();

        System.out.println(summarize(email));
        System.out.println(summarize(partner));
    }
}
~~~

Output:

~~~text
Email to: an@example.test
Partner: Marketplace
~~~

Analysis:

1. `Notification` is a `sealed` type listing exactly three direct subtypes.
2. `Email` and `Push` are records, terminating inheritance automatically.
3. `PartnerNotification` is declared `non-sealed` because the application domain allows creating other partner notification classes.
4. `MarketplaceNotification` extends `PartnerNotification` and does not need to appear in `Notification.permits`.
5. `summarize` has branches covering all types permitted by the root interface, including classes under the `PartnerNotification` branch.
6. `Objects.requireNonNull` makes the contract clear: method input must not be `null`.

Run the example from the directory containing the file:

~~~shell
javac -encoding UTF-8 NotificationDemo.java
java NotificationDemo
~~~

The example uses only current Java syntax and APIs; no preview configuration is needed.

## 12. When should each modifier be used?

| Design need | Typically suitable choice | Reason |
|---|---|---|
| Complete data type needing no inheritance | `final class` or `record` | Prevents creating subclasses |
| Finite set of domain variants expressible as data types | `sealed interface` + records | Restricts variants, easy to use with `switch` |
| Parent class needing to share state/implementation with a controlled set of subclasses | `abstract sealed class` | Controls inheritance and reuses code |
| A branch that should be further restricted to specific subtypes | `sealed` on that branch | Manages multi-level hierarchy structure |
| Core is closed while one branch is meant for extension | `non-sealed` at the direct branch | Allows external code to develop subtypes at the open point |
| Public plugin API for third parties to add implementations | Ordinary interface or `non-sealed` branch | No need to update `permits` list for every plugin |
| Only want to forbid overriding one method | `final method` | No need to close the entire class |
| Want a reference variable that cannot be reassigned | `final variable` | Unrelated to type inheritance rights |

A hierarchy should use `sealed` when the set of variants is controlled by the team owning the API. If the goal is an extension point for external plugins, deliberately leave a `non-sealed` branch or an ordinary interface.

Do not view `sealed` as a security mechanism replacing access control, authentication, or authorization. It is a constraint of the type system and class loading/linking in the Java model.

## 13. Common compilation errors

### 13.1. Forgetting the modifier on a direct subtype

~~~java
sealed interface State permits Ready {
}

// Invalid:
// class Ready implements State {}

// Valid:
final class Ready implements State {
}
~~~

### 13.2. Subtype not listed in permits

~~~java
sealed interface Channel permits Sms {
}

record Sms(String number) implements Channel {
}

// Invalid: Email is not permitted by Channel.
// record Email(String address) implements Channel { }
~~~

To add `Email`, you must update `Channel`'s `permits` list and declare a valid subtype.

### 13.3. Writing non-sealed in an invalid place

~~~java
class Base {
}

// Invalid: Base is not sealed.
// non-sealed class Derived extends Base { }
~~~

`non-sealed` is for a class or interface that has at least one direct parent type declared `sealed`. A subclass beneath an opened branch typically uses a regular `class` declaration, or chooses `final`/`sealed` if needed.

### 13.4. Trying to extend a record or final class

~~~java
record UserId(long value) {
}

// Invalid: records are implicitly final.
// class SpecialUserId extends UserId { }
~~~

When you need to represent different cases with records, create a `sealed` interface and have multiple records implement that interface.

### 13.5. Using a sealed hierarchy across packages in an unnamed module

If `Shape` is in package `a` and `Circle` is in package `b` while the application belongs to an unnamed module, `Circle` cannot be declared a permitted direct subtype of `Shape`. Being in the same package is mandatory in this case.

In a named module, direct subtypes can be placed in different packages **within the same module**, with appropriate access rights.

### 13.6. Misunderstanding exhaustiveness

If a `sealed class` is **concrete** and can be instantiated directly, instances whose type is the root class itself must still be handled. Simply listing the subclasses in `case` clauses does not necessarily cover values of the root class.

Use `abstract sealed class` when the root type is only an abstract concept and should not be instantiated, or add an appropriate handling branch when the root is a concrete class.

## 14. Notes on API design and evolution

### 14.1. A controlled set of variants does not mean it will never change

`sealed` allows changing the list of variants by editing source code and recompiling. It does not freeze the API contract forever.

When adding a new subtype:

- Determine which direct subtype must be added to `permits`.
- Check every `switch` handling the parent type and update the corresponding branches.
- Check serialization, mapping, persisted data, or transmission protocols if they depend on the variant list.
- Recompile and retest components using the API, especially if distributed as separate libraries.

### 14.2. Avoid using non-sealed when there is no real extension point

A `non-sealed` branch can have an unbounded number of subtypes conceptually. This reduces the ability to enumerate exact leaf types of the hierarchy.

If the domain needs a finite and fully controlled set of variants, use `final` or continue `sealed` on that branch. If there is a clear external extension need, use `non-sealed` and define a behavioral contract for that branch.

### 14.3. Prefer clear data models

For states that do not require complex behavioral inheritance relationships, `sealed interface` combined with records is usually simpler than a multi-level class inheritance tree. Use `abstract sealed class` when there is a specific reason to share logic or state that records cannot inherit.

There is also no need to use a `sealed` hierarchy for every data type. If you only have a set of constants without differing data structures, an `enum` may be more appropriate and easier to manage.

## 15. Practice exercises

### Exercise 1: Classifying access levels

Design an `AccessDecision` interface with two variants:

- `Allowed(String role)`
- `Denied(String reason)`

Requirement: use a `sealed` interface, two records, and a `message` method using a `switch` expression that covers both cases without adding `default` unnecessarily.

### Exercise 2: Opening a special branch

Extend the model with `ExternalDecision` so partners can add new kinds of access decisions.

Requirement: determine the modifier needed for `ExternalDecision`, add it to the parent's `permits` list, and update the `switch` so all kinds of `ExternalDecision` are handled.

### Exercise 3: Identifying errors

Given the code snippet:

~~~java
sealed interface Job permits LocalJob {
}

class LocalJob implements Job {
}

non-sealed class RemoteJob {
}
~~~

Questions:

1. Why is `LocalJob` invalid?
2. Why is `RemoteJob` invalid?
3. If you want `RemoteJob` to be a direct subtype of `Job` and allow further inheritance, which declarations need to change?

Hint: a direct subtype of `sealed` must specify its inheritance direction; `non-sealed` must have a direct `sealed` parent.

## 16. Quick recap

- `final class`: terminates inheritance for the class.
- `sealed class/interface`: controls **direct** subtypes, usually via `permits`.
- `non-sealed class/interface`: reopens inheritance at a direct branch of a `sealed` type.
- A direct subtype of `sealed` must choose a valid state; records are implicitly `final`.
- Records can `implements sealed interface` but cannot `extends` a user-defined class.
- In a named module, direct subtypes must be in the same module; in an unnamed module, they must be in the same package.
- `permits` can be omitted when qualifying direct subtypes are declared in the same compilation unit and the compiler can infer the list.
- Pattern matching `switch` can check exhaustiveness over variants of a `sealed` hierarchy, including a `non-sealed` branch covered by that branch's parent type.
- `sealed` does not automatically handle `null`, make objects immutable, or replace API access control design.
- When changing the permitted types list, inspect and recompile components handling the variants.

## References

The rules in this lesson are based on the current Oracle Java specifications and guides, which apply to the stabilized `final`, `sealed`, `non-sealed`, and `record` features:

- [Java Language Specification — Class Modifiers, Sealed Classes, Permitted Subclasses (Java SE 26)](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html)
- [Java Language Specification — Interfaces (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-9.html)
- [Java Language Specification — Switch Exhaustiveness (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-14.html)
- [Oracle Java Language Guide — Sealed Classes and Interfaces](https://docs.oracle.com/en/java/javase/26/language/sealed-classes-interfaces.html)
- [Oracle Java Language Guide — Pattern Matching with switch](https://docs.oracle.com/en/java/javase/26/language/pattern-matching-switch.html)
- [Oracle Java Language Guide — Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/26/language/switch-expressions-statements.html)
