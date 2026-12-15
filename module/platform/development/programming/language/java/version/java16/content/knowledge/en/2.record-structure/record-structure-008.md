# Records Without Components and the Meaning of an Empty Value Set

## 1. What Is a Record Without Components?

A record normally declares components in its record header, such as `record Point(int x, int y)`. However, Java also permits an empty header:

```java
record RefreshRequested() {}
```

`RefreshRequested` is a valid record even though it carries no components. The record feature was finalized in **Java 16** (JEP 395), and empty header syntax remains a stable part of modern Java.

A componentless record is still a class and still retains the general properties of a record:

- Is a reference type, creating instances with `new`.
- Is implicitly `final` and directly extends `java.lang.Record`.
- Has a parameterless canonical constructor.
- Has no component fields and no component accessors.
- Has `equals()`, `hashCode()`, and `toString()` according to record rules.
- Can implement interfaces and declare valid methods and `static` members.

The distinctive point lies in default value semantics: because the record has no components to compare, two instances of the **same record class** are equal according to the compiler-provided `equals()`. A record can still override `equals()` itself, provided it preserves that method's contract. This is a way to represent a value carrying no data, sometimes called a *unit-like value*.

Lesson objectives:

- Write empty record header syntax accurately.
- Understand the members still provided even with no components.
- Explain why instances of the same empty record type are equal according to `equals()`.
- Identify appropriate scenarios for using an empty record.
- Distinguish empty records from enum singletons and regular classes.
- Combine empty records with interfaces and pattern matching `instanceof`, stable since Java 16.

## 2. Syntax: Parentheses Are Still Mandatory

A componentless record declaration must still include the pair of parentheses in the header:

```java
record EmptyResult() {}
record RefreshRequested() {}
record NoPayloadCommand() {}
```

The form `record EmptyResult() {}` is valid. You cannot omit the header entirely:

```java
// Invalid: a record declaration must still have a record header.
// record EmptyResult {}
```

With regular records, components sit between the parentheses. With an empty record, the space inside is left empty. The body can be empty or contain valid members such as constructors, instance methods, `static` methods, `static` constants, and nested types.

## 3. Which Members Are Generated When the Header Is Empty?

Consider:

```java
record EmptyResult() {}
```

This record has no components, so Java generates no component fields or component accessors. Nevertheless, the basic record members still exist:

| Member | For `EmptyResult()` |
| --- | --- |
| Component fields | No instance fields generated from components. |
| Canonical constructor | Parameterless constructor `EmptyResult()`. |
| Component accessors | No accessors because there are no components. |
| `equals(Object)` | Compares according to record value semantics. |
| `hashCode()` | Has an implementation consistent with `equals()`. |
| `toString()` | Represents the record name; typically in the form `EmptyResult[]`. |

The parameterless canonical constructor is provided implicitly. You can create instances with:

```java
EmptyResult first = new EmptyResult();
EmptyResult second = new EmptyResult();
```

There are no methods such as `first.value()` or `first.name()` because the header declares no components. If you need data to read, compare, or process, declare the corresponding components instead of trying to add instance fields in the body.

### Empty Records Still Cannot Add Arbitrary Instance Fields

Record rules restrict instance state to components in the header. When the header is empty, the record has no declared instance state:

```java
// Invalid: cannot add instance fields outside record components.
// record EmptyResult() {
//     private int internalState;
// }
```

You can declare `static` members because they belong to the class, not per-instance state:

```java
record RefreshRequested() {
    static final String COMMAND_NAME = "refresh";

    String description() {
        return "Request to refresh data";
    }
}
```

Instance methods can provide behavior, but cannot store additional instance state with separate fields. In this example, every instance of `RefreshRequested` returns the same description.

## 4. Parameterless Canonical Constructor

For `record RefreshRequested() {}`, the canonical constructor has a parameterless signature:

```java
RefreshRequested()
```

The compiler provides this constructor if you do not declare one yourself. Because there are no components, there are no parameters to assign and no accessors to generate.

If you need to declare the constructor explicitly, you can write:

```java
record RefreshRequested() {
    RefreshRequested() {
        // No components to validate or assign.
    }
}
```

A compact canonical constructor can also be written with an empty header:

```java
record RefreshRequested() {
    RefreshRequested {
        // Compact constructor body.
    }
}
```

In practice, there is no need to declare a constructor solely to repeat the default empty constructor. Because the record has no input data, validating component values is meaningless. Only add a constructor when there is a clear initialization reason; do not use a constructor to produce arbitrary side effects every time a stateless value is created.

## 5. Default `equals` Semantics: Instances of the Same Record Class Are All Equal

This is the most important property of a componentless record.

With the default `equals()` implementation, two instances are equal if they belong to the same record class and their corresponding components are equal. With an empty component set, there are no pairs of components to compare. The component condition is satisfied trivially (*vacuously true*).

```java
record RefreshRequested() {}
record CancelRequested() {}

RefreshRequested first = new RefreshRequested();
RefreshRequested second = new RefreshRequested();
CancelRequested cancel = new CancelRequested();

System.out.println(first == second);      // false
System.out.println(first.equals(second)); // true
System.out.println(first.equals(cancel)); // false
```

Explanation:

- `first` and `second` are two separate objects created by two `new` calls, so `==` is `false`.
- They belong to the same record class `RefreshRequested`, and no components differ, so `equals()` is `true`.
- `cancel` belongs to a different record class, so it is not equal to `RefreshRequested`, even though both have no components.

Therefore, an empty record is still an object with its own identity, yet its default equality is based on record type rather than identity. This conclusion applies when using the compiler-generated `equals()`; if overridden manually, the record can define different equality rules, provided Java's contract is upheld.

### `hashCode` and `toString`

If two instances of the same empty record type are equal, Java's contract requires them to have the same `hashCode()`:

```java
RefreshRequested a = new RefreshRequested();
RefreshRequested b = new RefreshRequested();

System.out.println(a.hashCode() == b.hashCode()); // true
System.out.println(a); // Textual representation of the record
```

Do not rely on a specific `hashCode()` number. Java does not promise that numeric value is a fixed constant across versions or runs. Only rely on the contract that two equal objects must have the same hash code.

The default `toString()` is still provided even without components; the representation typically looks like `RefreshRequested[]`. Do not use this string as a storage or data-exchange protocol.

## 6. When Is an Empty Record Useful?

An empty record is suitable when a data type represents a meaningful value that does not need to carry a payload.

### Signals or Commands with No Input Data

Some operations only need to express intent, such as requesting a cache refresh or configuration reload:

```java
interface Command {
    String name();
}

record RefreshCache() implements Command {
    @Override
    public String name() {
        return "refresh-cache";
    }
}

record ReloadConfiguration() implements Command {
    @Override
    public String name() {
        return "reload-configuration";
    }
}
```

Both records can be passed through the same `Command` interface. There is no need to add a dummy component just to distinguish command kinds; the record type itself carries the kind information.

### Results Carrying No Payload

An internal API sometimes needs to represent a successful outcome with no returned data:

```java
record OperationCompleted() {}

OperationCompleted result = new OperationCompleted();
```

However, if the API needs to distinguish success, failure, error codes, or messages, represent that information with components or a structured result type. Do not use an empty record to hide state that the caller actually needs to know.

### Marker Values in a Data Model

An empty record can represent a kind of state or signal containing no extra properties. When used in a multi-message model, each empty record is its own type and can implement the same interface.

Distinguish signals of the same kind from distinct occurrences of an event. If each occurrence needs its own identity or timestamp, add components such as `eventId` or `occurredAt`. Without components, all instances of the same record type will be equal under `equals()`.

## 7. Using Empty Records via Interfaces and Pattern Matching `instanceof`

A record can implement interfaces even with no components. This is a useful way to group command or message types:

```java
interface AppCommand {
    String description();
}

record RefreshCache() implements AppCommand {
    @Override
    public String description() {
        return "Refresh cache";
    }
}

record StopService() implements AppCommand {
    @Override
    public String description() {
        return "Stop service";
    }
}

public class Demo {
    static void handle(AppCommand command) {
        if (command instanceof RefreshCache refresh) {
            System.out.println(refresh.description());
        } else if (command instanceof StopService stop) {
            System.out.println(stop.description());
        }
    }

    public static void main(String[] args) {
        handle(new RefreshCache());
        handle(new StopService());
    }
}
```

Pattern matching for `instanceof` was finalized in Java 16 (JEP 394), so the example above needs no preview flags. The pattern variable `refresh` or `stop` has the concrete type after a successful check.

Because the record has no components, the pattern here checks the **message type**, without extracting data from the header. If you need to read a payload, use a record with components.

Do not confuse stable `instanceof` syntax in Java 16 with pattern matching for `switch`, which was finalized in a later Java version. This lesson only uses the `instanceof` feature official since Java 16.

## 8. How Does an Empty Record Differ from an Enum Singleton?

An empty record and an enum with a single constant can both represent a dataless signal, but their semantics differ.

```java
record RefreshRequested() {}

enum RefreshSignal {
    INSTANCE
}
```

| Characteristic | Empty Record | Enum Singleton |
| --- | --- | --- |
| Number of instances | Can create multiple instances with `new`. | One `INSTANCE` constant per enum constant. |
| Default equality | Two instances of the same record class are equal due to empty components. | Enum constants use identity; the same constant is always the same instance. |
| Public constructor | Canonical constructor matching the record's access level. | Cannot call an enum constructor externally to create a new constant. |
| Type extension | Can implement interfaces. | Enums can also implement interfaces. |
| Common meaning | A stateless value with record semantics. | A finite choice or unique singleton. |

If the requirement is **strictly one instance** needing unique identity, an enum singleton usually expresses intent more clearly:

```java
enum RefreshSignal {
    INSTANCE
}
```

If the requirement is a stateless value type that can be instantiated like a record and participate in a shared data model, an empty record is a valid choice. Do not use an empty record expecting it to automatically restrict the instance count to one.

## 9. How Does an Empty Record Differ from a Regular Class Without Fields?

You can declare a class with no fields, yet that class does not automatically receive record semantics:

```java
final class EmptyMarker {
}
```

A regular class inherits `Object` if no superclass is declared, having identity-based default `equals()` and `hashCode()`. Two instances of `EmptyMarker` are normally not equal unless `equals()` is overridden.

Conversely:

```java
record EmptyMarkerRecord() {}
```

two instances of the same `EmptyMarkerRecord` are equal under record rules because the component set is empty. The record also has a canonical constructor and `toString()` provided under record rules.

| Need | Choice |
| --- | --- |
| Stateless value, equality by record type | Empty record. |
| Strictly one instance with fixed identity | Enum singleton. |
| Fieldless object needing custom identity/equality | Regular class. |
| Dataless messages with multiple kinds | Empty records implementing a shared interface. |
| Each event occurrence must be distinguished | Record with `eventId` or timestamp, or a class with appropriate identity semantics. |

## 10. Common Mistakes

1. **Omitting the parentheses:** a componentless record must still be written `record Empty()`.
2. **Expecting accessors:** with no components, there are no component accessors.
3. **Thinking every instance is the same object:** `new Empty()` creates a new object; `==` still compares identity.
4. **Confusing equality with identity:** instances of the same empty record class are equal under `equals()`, even with different references.
5. **Using an empty record for events needing per-occurrence distinction:** add an ID or timestamp if each occurrence is a distinct value.
6. **Expecting an empty record to be a singleton:** use an enum if a single unique instance is needed.
7. **Adding instance fields in the body:** a record's instance state must be described by components; an empty header does not permit adding instance fields.
8. **Adding a dummy component to distinguish command kinds:** consider using separate record types or interfaces instead of meaningless payloads.

## 11. Practice Exercises

1. Declare `record NoOperation() {}`. Create two instances and predict the results of `==`, `equals()`, and `hashCode()`.
2. Declare two differently named empty records, such as `record Start() {}` and `record Stop() {}`. Verify why two instances of different types are not equal.
3. Create a `Command` interface and two empty records implementing that interface. Use pattern matching `instanceof` to handle each command.
4. Compare `record EmptyValue() {}` with `enum EmptyValue { INSTANCE }`. When do you need strictly one instance?
5. Redesign an empty record into a record with an `eventId` component to distinguish two occurrences of the same event kind.
6. Explain why an empty record cannot add instance fields to its body yet can still declare `static` constants.

## Key Takeaways

A record without components must still have a header with parentheses, such as `record RefreshRequested() {}`. Java provides a parameterless canonical constructor along with record methods, but generates no component fields or accessors. Under default `equals()`, all instances of the same record class are equal; they remain distinct objects so `==` can be `false`. Empty records are useful for signals, commands, or stateless values; if a single unique instance is required, consider an enum singleton, whereas if each event must be distinguished per occurrence, add an identifying component. These are stable record syntax and semantics since Java 16, continuing to apply in modern Java.

**Official references:**

- [OpenJDK JEP 395 – Records](https://openjdk.org/jeps/395)
- [Java Language Specification – Record Classes, Section 8.10](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.10)
- [Java API – java.lang.Record](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Record.html)
- [OpenJDK JEP 394 – Pattern Matching for instanceof](https://openjdk.org/jeps/394)
