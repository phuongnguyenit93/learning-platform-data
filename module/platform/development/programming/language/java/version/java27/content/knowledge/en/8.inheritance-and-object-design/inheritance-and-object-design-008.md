# Designing Small, Consistent, and Extensible APIs

In Java 27, an **API (Application Programming Interface)** is the set of types, methods, constructors, and behavioral contracts a component exposes for other code to use. An API can exist in a public library, across modules, or directly between packages inside a single application.

A well-designed API is not one packed with methods. It provides **exactly the capabilities needed**, with clear naming, consistent rules, and boundaries stable enough that internals can change without forcing consumers to rewrite code. In object-oriented design, this is commonly achieved through **encapsulation**, **abstraction**, **polymorphism**, and sound choices between **inheritance** and **composition**.

This article focuses on current Java 27 practices: appropriate data types and methods, interfaces, records, sealed types, generics, input validation, managing API evolution, and contract testing. Examples use finalized Java syntax without depending on deprecated APIs or preview features.

## 1. What Does a Small API Mean?

The **API surface** is everything callers of a component can see and depend upon. It covers more than the count of public methods:

- Names and signatures of classes, interfaces, methods, and constructors.
- Parameter types, return types, generic type parameters, and access modifiers.
- Input validity rules, output semantics, and exceptions that may be thrown.
- Contracts around state, ordering, immutability, and concurrency, where applicable.
- Observable behaviors callers can rely on when writing code.

A **small** API exposes only the minimal set of capabilities callers need. It does not mean cramming everything into a single method or hiding essential domain concepts.

For example, a notification service only needs to expose sending capability:

~~~java
interface NotificationSender {
    void send(Notification notification);
}
~~~

Callers do not need to know which HTTP client the service uses, how connections are opened, or which data structures store metrics. Those details belong in the implementation.

Conversely, an API exposing internal operations like **openSocket()**, **buildHttpHeaders()**, **flushQueue()**, and **closeInternalConnection()** couples consumers to internal implementation steps even when they merely want to send a notification.

### Impact of a Large API Surface

Every public member adds another decision callers must understand and another contract maintainers must uphold. When an API is overly broad:

- Finding the right method for a task becomes harder.
- Multiple similar ways to do the same thing invite behavioral inconsistencies.
- Internal changes risk breaking external callers.
- Testing and documentation must cover far more combinations.
- Implementation details accidentally become long-term dependencies.

Practical rule: **expose essential behavior, keep implementation details as narrow as reasonably possible**.

## 2. Start from Use Cases Rather Than Data Structures

Before writing classes, describe the actions callers genuinely need. For instance, an order management system needs to:

1. Place a purchase order with valid data.
2. Look up an order by identifier.
3. Cancel an order if its status allows.

The API can be sketched in domain terms:

~~~java
interface OrderService {
    OrderId place(CreateOrderRequest request);

    java.util.Optional<OrderView> findById(OrderId id);

    void cancel(OrderId id);
}
~~~

**OrderService** is a behavior-oriented contract. It does not require consumers to manipulate database sessions, SQL queries, or cache entries directly.

Types such as **OrderId**, **CreateOrderRequest**, and **OrderView** here are domain types defined by the application. They express concrete inputs and outputs instead of relying on long lists of disconnected parameters.

You do not need an interface for every class. If a component has a single implementation, no immediate need for substitution, and no dependency boundary to decouple, a concrete class with a small API can be simple enough.

### Cohesion

A class's methods should serve a single clearly related responsibility. For example, **OrderService** should not also send marketing emails, export HR reports, and manage network sockets. When responsibilities are separated, APIs become easier to name, test, and evolve.

However, do not fragment mechanically until every single operation lives in a separate hard-to-find class. Sound boundaries reflect real domain needs and rates of change.

## 3. Use Access Modifiers to Maintain Clear Boundaries

In Java, a member's access level determines what code can access it directly.

| Access level | Practical meaning |
|---|---|
| **public** | Exposed to code that can access the declaring type, subject to package and module rules |
| **protected** | Open to code in the same package and subclasses under Java's access rules |
| No modifier (package-private) | Accessible directly only to code in the same package |
| **private** | Keeps the member within the private access boundary of the declaring type |

Example:

~~~java
public final class TicketCounter {
    private int nextNumber = 1;

    public int issue() {
        return nextNumber++;
    }

    int peekNextNumberForPackageUse() {
        return nextNumber;
    }
}
~~~

**issue()** is the public behavior; **nextNumber** is private state. The package-private method serves only code in the same package and does not become part of the public API. The example assumes single-threaded execution; this class does not promise thread safety under concurrent calls.

### Be Cautious with `protected`

A **protected** method can become an extension point that external subclasses rely on. This creates a long-term constraint: modifying or removing the method may break downstream subclasses.

Use **protected** only when intentionally designing an inheritance contract. If behavior is not meant to be altered via inheritance, keep methods **private** or package-private; use **final** on classes or methods when overriding must be prevented.

### `public` in the Module System

Under the Java Platform Module System (JPMS), a **public** class inside a named module is not automatically accessible from every other module. The API package must be exported via an appropriate **exports** directive, and consuming modules must read the providing module.

Example in the provider module's **module-info.java**:

~~~java
module com.example.orders {
    exports com.example.orders.api;
}
~~~

The package **com.example.orders.internal** is not exported, so it does not become part of the public cross-module API under normal access rules even if it contains classes declared **public**. Implementation details can evolve inside the module without exposing internal packages.

## 4. Consistent Naming and Clear Signatures

Method names should describe what they do so callers never have to guess.

Example:

~~~java
interface Inventory {
    boolean contains(String sku);

    int availableQuantity(String sku);

    void reserve(String sku, int quantity);
}
~~~

These three names clearly express their intent: checking presence, retrieving available quantity, and reserving inventory.

Avoid APIs with multiple methods serving the same purpose under inconsistent names like **getQuantity()**, **quantityOf()**, and **loadQuantity()** unless they carry genuinely distinct semantics. Consistency helps users predict the rest of the API from the methods they already know.

### Avoid Unreadable Boolean Parameters

The call below does not reveal what the final argument means:

~~~java
// Hard-to-read API at the call site:
send(message, true);
~~~

When a flag represents a domain choice, an enum expresses it much more clearly:

~~~java
enum DeliveryPriority {
    NORMAL,
    URGENT
}

interface DeliveryService {
    void send(String message, DeliveryPriority priority);
}
~~~

Call site:

~~~java
service.send("Your order is ready", DeliveryPriority.URGENT);
~~~

Not every boolean parameter is wrong. If the method name and flag meaning are immediately obvious, a boolean can fit well. Use an enum when representing a significant option or one likely to grow with more choices later.

### Avoid Confusing Overloads

Overloading uses the same method name with different parameter lists. It makes sense when variants perform the same operation, yet excessive overloading causes confusing call sites—especially with **null**, generics, or autoboxing/unboxing.

~~~java
void log(String message) {
    System.out.println(message);
}

void log(Throwable error) {
    System.out.println(error);
}
~~~

Calling **log(null)** in this example is ambiguous at compile time because both overloads accept **null** and neither type is more specific than the other.

A clearer API might choose distinct names like **logMessage(String)** and **logError(Throwable)** when the two operations differ semantically. Do not create overloads solely to save a few characters.

## 5. Design Data Contracts and Protect Invariants

An API should enforce valid data state at creation or entry points. If an object always requires a non-blank product SKU and positive quantity, enforce those rules in constructors or factories.

**Records** suit data-transfer types with fixed structure. Example:

~~~java
import java.util.Objects;

public record OrderLine(String sku, int quantity) {
    public OrderLine {
        Objects.requireNonNull(sku, "sku");

        if (sku.isBlank()) {
            throw new IllegalArgumentException("sku must not be blank");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
    }
}
~~~

The record has two components: **sku** and **quantity**. Java provides matching accessors **sku()** and **quantity()**, along with **equals()**, **hashCode()**, and **toString()** derived from record state.

The **public OrderLine { ... }** block is a compact canonical constructor, enabling validation before component fields are automatically assigned.

~~~java
OrderLine line = new OrderLine("BOOK-01", 3);

System.out.println(line.sku());      // BOOK-01
System.out.println(line.quantity()); // 3
~~~

Calling **new OrderLine("", 3)** is rejected with **IllegalArgumentException**, preventing invalid values from leaking into downstream processing.

### Do Not Overuse Primitives or `String` for Every Concept

When multiple parameters share the same type but have distinct meanings, callers can easily swap their order:

~~~java
// Both are String, so they can easily be swapped at call sites:
void transfer(String senderAccount, String recipientAccount);
~~~

For sufficiently important domain concepts, define dedicated types—such as **AccountId**—to validate data and make signatures self-documenting. Introducing new types should be balanced against practical complexity; not every `String` needs to become a record.

### Validate Inputs at API Boundaries

In Java, **Objects.requireNonNull()** is useful for rejecting null references when null is invalid. Use **IllegalArgumentException** for argument values violating business preconditions; use **IllegalStateException** when an operation is invalid in the object's current state.

Exception policies should be consistent and documented so callers know which errors indicate programming mistakes and which reflect expected domain outcomes.

## 6. Do Not Expose Mutable Internal State

A seemingly simple API returning an internal collection can inadvertently let external code mutate the object's state.

Example to avoid in public APIs:

~~~java
import java.util.ArrayList;
import java.util.List;

class UnsafeCart {
    private final List<String> items = new ArrayList<>();

    public List<String> items() {
        return items; // Directly returns the internal reference.
    }
}
~~~

External code can call **cart.items().clear()** and alter the cart's state while bypassing the class's rules.

Return an unmodifiable snapshot with **List.copyOf()** instead:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

class Cart {
    private final List<String> items = new ArrayList<>();

    public void add(String sku) {
        items.add(Objects.requireNonNull(sku, "sku"));
    }

    public List<String> items() {
        return List.copyOf(items);
    }
}
~~~

Calling **items()** returns a list that disallows modifying elements through the returned `List` API. The snapshot list also does not reflect subsequent changes to **items** inside the cart.

Keep in mind:

- **List.copyOf()** creates an unmodifiable list, but does not automatically deep-copy element objects.
- In the example above, elements are **String** (immutable), so there is no risk of mutating individual elements.
- If elements are mutable objects, copying the list does not make the element objects immutable.
- **List.copyOf()** rejects null elements; the API should make its null policy clear.
- Do not implicitly assume the **Cart** example above is thread-safe; concurrent access requires a separate synchronization contract.

A **record** has `final` component fields, yet does not automatically ensure deep immutability. A record holding a **List** can use its canonical constructor to make a defensive copy:

~~~java
import java.util.List;

public record OrderRequest(List<OrderLine> lines) {
    public OrderRequest {
        lines = List.copyOf(lines);
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Order must contain lines");
        }
    }
}
~~~

Here, **OrderLine** is a record containing **String** and **int**. Because those elements are immutable, the copied list also avoids element-mutation risks in this specific case.

## 7. Depend on Abstractions, Use Composition When Appropriate

To keep an API extensible, a component can define an **interface** for capabilities that vary by implementation and use **composition** to assemble them.

~~~java
interface PaymentGateway {
    void charge(String paymentId, long amountInCents);
}

final class CheckoutService {
    private final PaymentGateway gateway;

    CheckoutService(PaymentGateway gateway) {
        this.gateway = java.util.Objects.requireNonNull(gateway);
    }

    void checkout(String paymentId, long amountInCents) {
        if (amountInCents <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }

        gateway.charge(paymentId, amountInCents);
    }
}
~~~

**CheckoutService** does not inherit from a concrete payment gateway. It receives a **PaymentGateway** implementation and invokes **charge()** through the shared contract. A real gateway can be replaced with a test fake without changing checkout business logic.

### When Should You Use `extends`?

**Class inheritance** fits when a subclass is genuinely a specialized kind of superclass and upholds the superclass's behavioral contract. Inheritance also introduces coupling to overridable methods and superclass initialization behavior.

When the relationship is simply "uses another component," composition expresses it more accurately.

For example, **CheckoutService** *has a* **PaymentGateway**. It is not a kind of **PaymentGateway**, so extending a gateway solely to reuse code is unnatural.

When designing extension points via inheritance:

- Clearly identify which methods are permitted to be overridden.
- Avoid calling overridable methods from constructors if they may observe uninitialized subclass state.
- Do not expose **protected** fields just so subclasses can mutate state directly.
- Document the invariants every subclass must maintain.

When inheritance is not needed, a **final** class helps protect invariants and prevents unintended extension contracts.

## 8. Small Interfaces, Without Excessive Fragmentation

An interface should describe a cohesive set of behaviors meaningful to a group of consumers. Avoid forcing every implementation to provide methods unrelated to its responsibility.

An overly broad interface:

~~~java
interface ResourceManager {
    void read();
    void write();
    void delete();
    void printReport();
    void sendNotification();
}
~~~

An implementation that only reads data would still be forced to handle unrelated methods, leading to empty stubs or "unsupported" exceptions.

Split by domain capability:

~~~java
interface Reader<T> {
    T read();
}

interface Writer<T> {
    void write(T value);
}
~~~

A read-only component depends on **Reader<T>**; a component needing both reading and writing can use both capabilities.

Even so, splitting interfaces should serve a clear purpose. If every caller always needs a cohesive group of methods belonging to one responsibility, keeping them in one unified interface can be clearer than shattering them into dozens of single-method interfaces.

### Functional Interfaces for Small Extension Points

When a contract has a single abstract method, lambdas can be used:

~~~java
@FunctionalInterface
interface PriceAdjustment {
    long apply(long originalPriceInCents);
}

PriceAdjustment discount = price -> price * 90 / 100;
~~~

Single-abstract-method interfaces work well for concise transformations or callbacks. You do not need named subclasses for every simple transformation, provided the lambda remains clear.

When standard functional interfaces like **Function**, **Predicate**, **Consumer**, or **UnaryOperator** already fit the semantics, prefer using them. Define a custom interface when you want a specific domain contract name or need dedicated contract documentation.

## 9. Contracts for Null, Not-Found, and Errors

An API must clearly define outcomes when data is absent, inputs are invalid, or operations fail.

Do not conflate these three cases:

| Scenario | Example | Possible representation |
|---|---|---|
| Not found is a normal outcome | Looking up an order ID that does not exist | **Optional<Order>** or a domain result type |
| Input violates API preconditions | Null order ID when API forbids null | **NullPointerException** from non-null checks, or appropriate exception |
| Execution failure | Unable to connect to storage service | Exception with clear semantics and documented contract |

Lookup API example:

~~~java
import java.util.Optional;

interface OrderLookup {
    Optional<OrderView> findById(OrderId id);
}
~~~

**Optional<OrderView>** clearly expresses "present or absent result." Callers do not have to guess whether **null** means not found, connection error, or uninitialized state.

Use **Optional** to represent potentially absent return results. You do not have to replace every parameter or field with **Optional**; stay consistent with the system's contracts.

### Use Meaningful Exceptions

An API method may throw an exception when callers violate preconditions:

~~~java
void withdraw(long amountInCents) {
    if (amountInCents <= 0) {
        throw new IllegalArgumentException("amount must be positive");
    }
    // Proceed if remaining conditions are met.
}
~~~

If insufficient funds is an expected domain outcome, the API may consider a result type modeling success/failure instead of relying solely on a generic exception. The choice depends on how callers need to handle that condition.

For public APIs, document important exceptions and keep behavior predictable. Avoid returning sentinel values like **-1** or empty strings to signal errors if those values could be mistaken for valid data.

### Domain Result Types

When outcomes form a well-defined set, you can use a sealed interface and records:

~~~java
sealed interface SaveResult permits Saved, Rejected {}

record Saved(String id) implements SaveResult {}

record Rejected(String reason) implements SaveResult {}
~~~

Callers receive a **SaveResult** and branch on the concrete result type. This fits naturally when success and rejection are normal business outcomes worth modeling explicitly.

## 10. Choose Parameter and Return Types Without Over-Constraining

An API should require **only the capabilities it actually needs**, rather than forcing callers to construct a specific concrete type.

For instance, if a method merely iterates over product SKUs, it does not need to demand **ArrayList<String>**:

~~~java
void printSkus(Iterable<String> skus) {
    for (String sku : skus) {
        System.out.println(sku);
    }
}
~~~

**Iterable<String>** suffices for iteration and lets callers pass any compatible implementation. If the method needs the element count or collection operations, **Collection<String>** or **List<String>** may fit better.

### Generics and Wildcards

When a method only reads elements for processing, wildcards allow accepting subtypes:

~~~java
class Animal {
    String name() {
        return "Animal";
    }
}

class Dog extends Animal {
    @Override
    String name() {
        return "Dog";
    }
}

static void printNames(
        java.util.Collection<? extends Animal> animals) {
    for (Animal animal : animals) {
        System.out.println(animal.name());
    }
}
~~~

This method accepts either **Collection<Animal>** or **Collection<Dog>** because it only reads elements as **Animal**. Where a method writes **Animal** values into a collection, **? super Animal** may be suitable.

This follows the *producer extends, consumer super* (PECS) guideline, though avoid adding wildcards if they obscure signatures without providing practical flexibility.

### Return Types Should State Their Guarantees

If a method returns **List<T>**, callers can assume ordered elements and index access, yet **must not assume the list is modifiable**. API documentation should specify whether the returned collection is modifiable, a snapshot, or a live view, and what happens when underlying data changes.

Do not expose an internal implementation type such as **ArrayList<T>** as a public return type merely because it happens to be used internally. Returning an appropriate abstraction allows changing internal storage with less impact on callers.

## 11. Records, Sealed Types, and Limiting Extensibility

Modern Java offers richer tools for expressing design intent than plain classes alone.

| Construct | Best suited when | Notes |
|---|---|---|
| **class** | Objects with state and behavior requiring controlled initialization and access | Can be `final` or intentionally open for extension |
| **record** | Value-like data with fixed components | Records are `final`; records alone do not guarantee deep immutability |
| **interface** | Behavioral contracts with potentially multiple implementations | Avoid adding abstract methods to already-published APIs |
| **sealed class/interface** | Type domains with a controlled set of direct subtypes | Unsuitable if external users must freely supply implementations |
| **final class** | Not intended to be subclassed | Eliminates inheritance contract surface |

**Sealed types** work well when a system intentionally closes a set of variants, such as transaction states. However, if the goal is allowing third-party developers to write plugins, an open interface is usually better.

These two strategies address different goals:

- **Extensibility via new implementations:** define a minimal interface and allow new classes to implement it.
- **Controlling all valid variants:** use a sealed type when the domain genuinely owns a fixed set of variants.

Do not use **sealed** just because it is newer syntax, and do not build deep inheritance trees to model differences better represented as data or composition.

## 12. Preserving Compatibility as APIs Evolve

An extensible API must also remain stable enough for callers to upgrade library or module versions safely.

Types of compatibility to distinguish:

- **Source compatibility:** whether consumer source code still compiles against the new API.
- **Binary compatibility:** whether previously compiled bytecode links against the new API under Java's binary compatibility rules.
- **Behavioral compatibility:** whether observable behavior and domain contracts continue to meet prior expectations.

A change can preserve signatures while breaking behavior. For example, a method that previously accepted empty strings and suddenly rejects them without reason can break consumer programs.

### Be Careful Adding Methods to Interfaces

Adding an **abstract method** to an interface already implemented by many classes can break compilation of existing implementations. Always evaluate impact before expanding a published interface.

A **default method** can let you add behavior with a default implementation:

~~~java
interface Formatter {
    String format(String text);

    default String formatUppercase(String text) {
        return format(text).toUpperCase(java.util.Locale.ROOT);
    }
}
~~~

Existing **Formatter** implementations do not immediately have to add the new method to recompile. Still, default methods are not universally risk-free: they can collide with methods from other interfaces, affect method resolution, or be inappropriate for some implementations. Verify compatibility in real scenarios.

### Avoid Arbitrary Signature Changes

Changes such as deleting methods, changing return types incompatibly, narrowing visibility, or altering exception contracts can break callers.

Consider a controlled evolution workflow:

1. Keep old contracts during a transition period when needed.
2. Introduce replacement APIs with clear names and semantics.
3. Document migration guidance.
4. Mark APIs slated for retirement with **@Deprecated** when there is a concrete plan, rather than silently changing behavior.
5. Remove or make breaking changes only at appropriate version boundaries and release schedules.

The **@Deprecated** annotation remains Java's standard way to signal discouraged APIs; the annotation itself does not remove a method. Attributes such as **since** and **forRemoval** provide additional context when appropriate.

## 13. API Documentation Is Part of the Contract

Method signatures express only part of the meaning. Callers also need rules that cannot be inferred from types alone.

For example, a money transfer method must specify currency units, input constraints, rounding or overdraft rules, state effects, and error handling.

Javadoc can express the contract right at the declaration:

~~~java
/**
 * Reserves a positive quantity for the given product code.
 *
 * @param sku product code; must not be null or blank
 * @param quantity number of units; must be positive
 * @throws IllegalArgumentException if the arguments are invalid
 */
public void reserve(String sku, int quantity) {
    if (sku == null || sku.isBlank() || quantity <= 0) {
        throw new IllegalArgumentException("Invalid reservation");
    }

    // Business implementation goes here.
}
~~~

A complete contract can also specify:

- Whether **null** is permitted.
- Measurement units, value ranges, and invariants.
- Whether the method has side effects or mutates state.
- Whether returned collections are modifiable and whether ordering is guaranteed.
- Whether concurrent calls from multiple threads are safe.
- Whether the method blocks threads, performs I/O, makes network calls, or throws specific exceptions.
- Relationships across repeated calls, such as caching or state mutation.

Never make promises beyond what the implementation delivers. For example, if an implementation was not designed and tested for concurrent access, do not document the API as thread-safe.

## 14. Testing APIs from the Caller's Perspective

An ergonomic API should be tested the way real callers interact with it, not only by testing private methods individually.

Questions to verify:

- Can callers accomplish common tasks using only public methods?
- Is invalid input rejected at the right boundaries?
- Are return values unambiguous and faithful to the contract?
- Does substituting another implementation of the same interface still work?
- Can inspecting a returned collection accidentally mutate internal state?
- Does a version change break any existing valid calls?

### Testing with Fake Implementations

When a service depends on an interface, a small fake can record calls without needing a real network or database:

~~~java
import java.util.ArrayList;
import java.util.List;

class RecordingGateway implements PaymentGateway {
    private final List<String> calls = new ArrayList<>();

    @Override
    public void charge(String paymentId, long amountInCents) {
        calls.add(paymentId + ":" + amountInCents);
    }

    public List<String> recordedCalls() {
        return List.copyOf(calls);
    }
}
~~~

**RecordingGateway** implements the same **PaymentGateway** contract shown earlier. When testing **CheckoutService**, tests can pass this fake and verify it receives the expected payment ID and amount without external dependencies.

Testing through interfaces also reveals awkward APIs: if tests must reach into numerous private fields or internal methods, the abstraction boundaries likely need improvement.

## 15. Comprehensive Example: Extensible Notification API

The design below demonstrates a small API with validated data, an interface extension point, and a service using composition. Everything sits in one file **NotificationDemo.java** so it compiles and runs standalone.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class NotificationDemo {
    public record Message(String recipient, String body) {
        public Message {
            Objects.requireNonNull(recipient, "recipient");
            Objects.requireNonNull(body, "body");

            if (recipient.isBlank() || body.isBlank()) {
                throw new IllegalArgumentException(
                        "recipient and body must not be blank");
            }
        }
    }

    @FunctionalInterface
    public interface DeliveryChannel {
        void send(Message message);
    }

    public static final class NotificationService {
        private final DeliveryChannel channel;

        public NotificationService(DeliveryChannel channel) {
            this.channel = Objects.requireNonNull(channel, "channel");
        }

        public void notify(Message message) {
            channel.send(Objects.requireNonNull(message, "message"));
        }
    }

    private static final class RecordingChannel
            implements DeliveryChannel {
        private final List<Message> sentMessages = new ArrayList<>();

        @Override
        public void send(Message message) {
            sentMessages.add(message);
        }

        public List<Message> sentMessages() {
            return List.copyOf(sentMessages);
        }
    }

    public static void main(String[] args) {
        RecordingChannel channel = new RecordingChannel();
        NotificationService service = new NotificationService(channel);

        service.notify(new Message("lan@example.com", "Order confirmed"));
        service.notify(new Message("minh@example.com", "Payment received"));

        System.out.println(channel.sentMessages().size());
        System.out.println(channel.sentMessages().get(0).body());

        DeliveryChannel consoleChannel =
                message -> System.out.println(
                        "Send to " + message.recipient());

        new NotificationService(consoleChannel)
                .notify(new Message("an@example.com", "Welcome"));
    }
}
~~~

Output:

~~~text
2
Order confirmed
Send to an@example.com
~~~

Key design choices:

1. **Message** is a clearly structured record; its compact constructor rejects missing or blank content.
2. **DeliveryChannel** has a single **send(Message)** method, sufficient for extending delivery channels via lambdas or named classes.
3. **NotificationService** depends solely on **DeliveryChannel**, remaining unaware whether delivery uses email, SMS, or another mechanism.
4. The **channel** field is **private final**, initialized through the constructor, keeping the dependency stable.
5. **RecordingChannel** is an internal implementation for the demo and testing; it is not part of the public consumer API.
6. **sentMessages()** returns **List.copyOf(...)**, preventing callers from directly modifying the fake's internal list.
7. A new **DeliveryChannel** implementation can be supplied to the service without editing **notify(...)**.

The example only simulates sending notifications; it does not send real emails. **RecordingChannel** also makes no thread-safety guarantees. Such limits should be documented explicitly rather than left for users to guess from names.

## 16. API Design Checklist

Before exposing a class or interface publicly, review:

| Question | Sign of good design |
|---|---|
| What do callers need to do? | The API exposes a focused set of actions tied to real needs |
| Are any members strictly internal? | Implementation details stay `private` or package-private |
| Are method names consistent? | Similar behaviors follow consistent naming conventions |
| Are input values meaningful? | Types, parameter names, and invariant checks are appropriate |
| How are nulls and errors handled? | Unambiguous contracts; documented behavior for expected cases |
| Are internal collections exposed? | Data is returned with explicit immutability/view/snapshot guarantees |
| Can implementations be swapped? | Interfaces and composition are placed at real variation points |
| Should callers subclass this class? | Extension points are intentionally designed and documented |
| Will API changes break existing users? | Source, binary, and behavioral compatibility have been evaluated |
| Can it be tested like a real caller? | Behavior is testable through the public API without relying on internals |

## Conclusion

A small, consistent, and extensible Java 27 API balances three goals. **Small** means exposing only enough capability to get the job done cleanly. **Consistent** means predictable names, types, errors, and behavioral rules. **Extensible** means allowing new implementations or internal changes across deliberate boundaries without forcing consumers to rewrite their code.

Start from use cases, choose the right abstractions, protect invariants, document contracts, and test from the caller's perspective. In modern Java, tools like interfaces, records, sealed types, generics, **List.copyOf()**, and access modifiers support those goals—yet no language feature can replace a design built on clear boundaries and responsibilities.
