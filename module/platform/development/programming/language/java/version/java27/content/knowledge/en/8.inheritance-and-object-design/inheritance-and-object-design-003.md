# Abstract Classes and Interfaces in Contract Design

## 1. What Is an Object-Oriented Contract?

In Java 27, both **interfaces** and **abstract classes** let you declare behavior that multiple concrete classes can provide. They allow code to operate on a general type while leaving the detailed implementation to specific classes. However, the two constructs address different design needs.

A component's **contract** consists of at least two layers of meaning:

- **Type contract:** method names, parameters, return types, access levels, and declared exceptions. The Java compiler can verify most of this structure.
- **Behavioral contract:** valid inputs, expected results, invariants that must hold, error reporting semantics, consistency across repeated calls, and thread-safety requirements. These are design commitments that require documentation and testing; the compiler cannot prove them automatically.

For example, a **charge(Charge request)** method might be declared on an interface. A class calling a bank API, a test fake, and an internal simulator can all implement the same signature. To be genuinely substitutable, they must also obey the same policy regarding valid amounts, return values, and failure handling.

~~~mermaid
flowchart TD
    A[CheckoutService] -->|depends on contract| B[PaymentGateway interface]
    B --> C[BankPaymentGateway]
    B --> D[SandboxPaymentGateway]
    B --> E[TestFakeGateway]
    F[AbstractGatewayBase] -->|implements| B
    C -->|may extend| F
~~~

An **interface** is the right choice when defining a capability implemented by classes that do not share a common ancestor. An **abstract class** is useful when related classes need to share state or a common workflow while leaving certain steps for subclasses to complete.

## 2. Interfaces Define a Type's Capabilities

An interface declares methods that implementing objects commit to providing. A class uses the **implements** keyword to implement an interface, and a class can implement multiple interfaces.

Example of a small payment-processing contract using only standard Java APIs:

~~~java
import java.math.BigDecimal;
import java.util.Objects;

record Charge(String orderId, BigDecimal amount) {
    Charge {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(amount, "amount");

        if (orderId.isBlank()) {
            throw new IllegalArgumentException("orderId must not be blank");
        }
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
    }
}

record Receipt(String reference) {
    Receipt {
        Objects.requireNonNull(reference, "reference");
    }
}

@FunctionalInterface
interface PaymentGateway {
    Receipt charge(Charge request);
}

final class CheckoutService {
    private final PaymentGateway gateway;

    CheckoutService(PaymentGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway, "gateway");
    }

    Receipt checkout(String orderId, BigDecimal amount) {
        return gateway.charge(new Charge(orderId, amount));
    }
}

public class CheckoutDemo {
    public static void main(String[] args) {
        PaymentGateway sandbox =
            request -> new Receipt("demo-" + request.orderId());

        CheckoutService checkout = new CheckoutService(sandbox);
        Receipt result = checkout.checkout(
            "ORDER-42", new BigDecimal("125.00")
        );

        System.out.println(result);
    }
}
~~~

Save the example to **CheckoutDemo.java**, then run with JDK 27:

~~~bash
javac CheckoutDemo.java
java CheckoutDemo
~~~

Expected output:

~~~text
Receipt[reference=demo-ORDER-42]
~~~

**CheckoutService** only knows the **PaymentGateway** type. It does not need to know whether the underlying implementation is a live payment gateway, a sandbox, or a test double. When swapping implementations, `CheckoutService` requires no changes as long as the contract holds.

The **@FunctionalInterface** annotation confirms that `PaymentGateway` has exactly one abstract method to implement, which enables using a lambda in the example. Interfaces with multiple abstract methods are completely valid, though they are not functional interfaces.

## 3. Core Rules of Interfaces

An interface is a reference type; it cannot be instantiated directly with **new PaymentGateway()**. An interface has no instance fields and declares no constructors. Implementing classes can define their own constructors and instance state.

Key rules:

- Ordinary bodyless methods in an interface are implicitly **public abstract**. Concrete implementing classes must declare the corresponding methods as **public**.
- Fields declared in an interface are always implicitly **public static final** and must have an initializer. They represent type-level constants, not instance state.
- Interfaces can declare **default**, **static**, and **private** methods with bodies; these are standard features in modern Java.
- An interface can **extends** multiple other interfaces. A class can **implements** multiple interfaces.
- An interface cannot be marked **final**; **sealed** can be used to restrict the set of permitted implementing types.
- Interfaces can be generic, such as **Repository<T, ID>**, to express contracts across many data types.

Example:

~~~java
interface Identified {
    String id();
}

interface Timestamped {
    java.time.Instant createdAt();
}

interface AuditedEntity extends Identified, Timestamped {
    String changedBy();
}

record AuditEntry(
    String id,
    java.time.Instant createdAt,
    String changedBy
) implements AuditedEntity {
}
~~~

The **AuditEntry** record implements all three contract methods through the accessors automatically generated from its record components. Thus, record types can participate in polymorphic designs through interfaces.

As a design practice, do not place shared mutable data in interface fields. If state or lifecycle-managed resources are needed, keep them in implementing classes, injected components, or dedicated configuration objects.

## 4. Abstract Classes Define a Shared Foundation

An **abstract class** is a class declared with the **abstract** keyword. It can contain instance fields, constructors, concrete methods, and bodyless abstract methods. You cannot instantiate an abstract class directly, though you can instantiate concrete subclasses.

Example exporting data via a uniform workflow:

~~~java
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Objects;

abstract class ReportEncoder {
    private final Charset charset;

    protected ReportEncoder(Charset charset) {
        this.charset = Objects.requireNonNull(charset, "charset");
    }

    public final byte[] encode(List<String> rows) {
        List<String> snapshot =
            List.copyOf(Objects.requireNonNull(rows, "rows"));

        String rendered = Objects.requireNonNull(
            render(snapshot), "render must not return null"
        );

        return rendered.getBytes(charset);
    }

    protected abstract String render(List<String> rows);
}

final class PlainTextEncoder extends ReportEncoder {
    PlainTextEncoder() {
        super(StandardCharsets.UTF_8);
    }

    @Override
    protected String render(List<String> rows) {
        return String.join("\n", rows);
    }
}
~~~

Usage:

~~~java
ReportEncoder encoder = new PlainTextEncoder();
byte[] document = encoder.encode(List.of("Header", "Row 1", "Row 2"));
~~~

In this example:

1. `ReportEncoder`'s constructor accepts and stores **charset**; subclasses share the policy for converting strings to bytes.
2. **encode** has a body and is marked **final** so every subclass executes the same validation and encoding steps.
3. **render** is a **protected abstract** method; each subclass must define how data rows are turned into text.
4. **PlainTextEncoder** inherits the shared logic and supplies only the formatting step.

This is a form of the **Template Method** pattern: the superclass owns the workflow skeleton, and subclasses supply one or more varying steps. It is useful when implementations genuinely share a workflow and invariants. If implementations share neither logic nor state, a plain interface is usually easier to maintain.

## 5. Capabilities and Limitations of Abstract Classes

An abstract class has nearly all the capabilities of an ordinary class:

| Capability | Abstract class |
|---|---|
| Instance fields and static fields | Yes |
| Constructors | Yes, invoked during subclass instantiation |
| Methods with a body | Yes |
| Abstract methods without a body | Yes |
| `private`, `protected`, `public` methods | Yes |
| `final` methods | Yes, if they have a body |
| Implementing interfaces | Yes |
| Extending a superclass | Yes |
| Direct instantiation with `new` | No |
| Being both `abstract` and `final` at the class level | No |

A method declared **abstract** has no body. It cannot simultaneously be **private**, **static**, or **final** because those modifiers conflict with the requirement that subclasses be able to provide its behavior.

An abstract class is not required to contain any abstract methods. Sometimes an author wants to prevent direct instantiation and only expose a shared base for subtypes; in such cases an abstract class is still valid. However, choose an abstract class because the design model genuinely requires inheritance, not merely to create a utility class.

A **concrete** subclass must implement all remaining unimplemented abstract methods; otherwise, the subclass itself must also be declared abstract.

~~~java
abstract class MessageSource {
    public abstract String read();

    public String readOrDefault(String fallback) {
        String result = read();
        return result == null ? fallback : result;
    }
}

abstract class BufferedMessageSource extends MessageSource {
    // Not yet required to implement read() because this class is still abstract.
}

final class FixedMessageSource extends BufferedMessageSource {
    @Override
    public String read() {
        return "Hello";
    }
}
~~~

A subclass can inherit directly from only one superclass, because Java uses **single inheritance** for classes. If a class already **extends AbstractRepository**, it cannot simultaneously **extends AbstractCache**, though it can still implement multiple interfaces.

## 6. When to Use an Interface vs. an Abstract Class

| Design need | Interface | Abstract class |
|---|---|---|
| Defining a shared capability for unrelated classes | Appropriate | Usually unnecessary |
| Allowing a class to participate in multiple contracts | Appropriate | A class can have only one direct superclass |
| Sharing instance fields or constructors | No | Appropriate |
| Sharing a workflow with multiple fixed steps | Simple default methods possible | Appropriate when Template Method and state are needed |
| Acting as a boundary between domain and infrastructure | Usually preferred | Useful when implementations share a foundation |
| Protecting invariants with `final` methods | `final` cannot be used on default methods | Yes |
| Creating a closed hierarchy | `sealed interface` can be used | `sealed abstract class` can be used |
| Easy substitution with lambdas | If it is a functional interface | No |
| Type relationship expressed | "Has the capability to perform" | "Is a variant of the same base class" |

For example, **PaymentGateway**, **NotificationSender**, or **ClockProvider** are usually interfaces because implementations may rely on very different technologies. Conversely, encoders sharing state, validation workflows, and initialization steps may warrant an abstract class.

A class can readily **extends** an abstract class while **implements** multiple interfaces:

~~~java
interface ByteTransformer {
    byte[] transform(byte[] data);
}

interface Auditable {
    String auditDescription();
}

abstract class BaseProcessor {
    protected final String name;

    protected BaseProcessor(String name) {
        this.name = java.util.Objects.requireNonNull(name);
    }
}

final class CopyingProcessor extends BaseProcessor
        implements ByteTransformer, Auditable {

    CopyingProcessor() {
        super("copy");
    }

    @Override
    public byte[] transform(byte[] data) {
        java.util.Objects.requireNonNull(data, "data");
        return java.util.Arrays.copyOf(data, data.length);
    }

    @Override
    public String auditDescription() {
        return "Processor: " + name;
    }
}
~~~

This example combines a superclass providing the processor's name with two independent contracts. **CopyingProcessor** copies the byte array to avoid callers accidentally sharing mutable data; **auditDescription** provides a description for auditing.

## 7. Default, Static, and Private Methods in Interfaces

Interfaces do not contain only abstract methods. Java allows placing shared behavior directly in an interface when it does not require interface-owned instance fields.

~~~java
import java.util.Locale;
import java.util.Objects;

interface TextFormatter {
    String format(String input);

    default String formatTrimmed(String input) {
        return format(trimInput(input));
    }

    private static String trimInput(String input) {
        return Objects.requireNonNull(input, "input").strip();
    }

    static TextFormatter upperCase() {
        return value ->
            Objects.requireNonNull(value).toUpperCase(Locale.ROOT);
    }
}
~~~

Usage:

~~~java
TextFormatter formatter = TextFormatter.upperCase();
System.out.println(formatter.formatTrimmed("  hello java  "));
// HELLO JAVA
~~~

Their distinct roles:

- **Abstract method `format`:** required to be provided by implementing classes.
- **Default method `formatTrimmed`:** shared behavior inherited by default; implementing classes may override it.
- **Private static method `trimInput`:** internal helper inside the interface to avoid duplicating logic; not part of the public API.
- **Static method `upperCase`:** factory method belonging to the interface itself; invoked as **TextFormatter.upperCase()**.

You cannot declare a default method to override public methods of **Object**, such as **equals**, **hashCode**, or **toString**. If comparison semantics are needed, concrete classes or records must implement them according to the appropriate contract.

Default methods are tools for shared behavior or controlled API evolution. They do not replace abstract classes when instance state, constructors, or protecting an algorithm with `final` methods is required.

## 8. Polymorphism and Programming to Contracts

**Polymorphism** lets a variable typed as an interface or superclass point to an object of an implementing class and invoke behavior through the shared contract.

~~~java
interface Notifier {
    void send(String destination, String message);
}

final class ConsoleNotifier implements Notifier {
    @Override
    public void send(String destination, String message) {
        System.out.println(destination + ": " + message);
    }
}

final class NotificationService {
    private final Notifier notifier;

    NotificationService(Notifier notifier) {
        this.notifier = java.util.Objects.requireNonNull(notifier);
    }

    void notifyCustomer(String customerId, String message) {
        notifier.send(customerId, message);
    }
}
~~~

~~~java
Notifier notifier = new ConsoleNotifier();
NotificationService service = new NotificationService(notifier);
service.notifyCustomer("customer-1", "Order confirmed");
~~~

**NotificationService** depends only on `Notifier`, not on `ConsoleNotifier`. With the contract preserved, it can be swapped for an email sender, a message broker, or a test fake.

Practical benefits:

- Reduces coupling between business logic and implementation technology.
- Keeps APIs small, clear, and easy to review.
- Enables swapping technology or implementations without changing callers.
- Makes it easy to test logic with fakes/stubs without connecting to external systems.

However, do not mechanically create an interface for every class. A class with a single internal implementation and no need for substitution or decoupling may not need a separate interface.

## 9. Inheriting Contracts from Multiple Interfaces and Resolving Conflicts

A class can implement multiple interfaces. When two interfaces declare compatible abstract methods, the implementing class can provide a single method satisfying both. However, if two interfaces provide **default methods** with the same signature and no precedence resolves them, the implementing class must explicitly override the method.

~~~java
interface EnglishLabel {
    default String label() {
        return "ready";
    }
}

interface VietnameseLabel {
    default String label() {
        return "sẵn sàng";
    }
}

final class BilingualLabel implements EnglishLabel, VietnameseLabel {
    @Override
    public String label() {
        return EnglishLabel.super.label()
            + " / " + VietnameseLabel.super.label();
    }
}
~~~

The **InterfaceName.super.method()** syntax inside the implementing class invokes the default behavior of the corresponding direct superinterface. This differs from multiple class inheritance: Java permits only one superclass, yet allows multiple superinterfaces.

When a superclass provides an inheritable concrete instance method, the class method generally takes precedence over a default method with the same signature from an interface. When a specialized subinterface overrides a superinterface's default method, the more specific declaration takes precedence as well. Even so, design contracts to avoid collisions between method names that carry different meanings.

## 10. Designing Behavioral Contracts, Not Just Signatures

The compiler checks whether a class implements the right method signatures. It cannot tell whether a method fulfills what the application actually expects.

A quality contract should clearly answer:

1. **Preconditions:** can parameters be null, must amounts be positive, can identifiers be blank?
2. **Postconditions:** can the return value ever be null, does the result reflect updated state?
3. **Errors:** when are exceptions thrown, when is a failure result object returned, when is retrying safe?
4. **Side effects:** does the method persist data, emit events, or call external systems?
5. **Concurrency:** are implementations safe to call from multiple threads?
6. **Resource lifecycle:** must callers close a returned connection, stream, or handle?

Example Javadoc for a hypothetical contract:

~~~java
record ReservationResult(boolean reserved, String detail) {
}

public interface InventoryReservation {
    /**
     * Reserves inventory for a request with a valid product code.
     *
     * @param sku non-null, non-blank product SKU
     * @param quantity quantity greater than 0
     * @return reservation result; never null
     * @throws IllegalArgumentException if inputs are invalid
     */
    ReservationResult reserve(String sku, int quantity);
}
~~~

All implementations of **InventoryReservation** must uphold the published guarantees. For instance, an implementation that unexpectedly returns **null** when out of stock while others return a **ReservationResult** representing failure makes uniform handling difficult for callers.

The *Liskov Substitution Principle* can be understood practically: wherever an **InventoryReservation** is expected, substituting an implementation must not break valid caller assumptions. Implementations must not arbitrarily impose stricter preconditions or deliver weaker results than the published contract promises.

## 11. Abstract Classes and Protecting Invariants

Abstract classes are especially useful when a family of implementations must adhere to a fixed sequence of steps, such as input validation, timing, audit logging, and resource release. The superclass can let subclasses customize a **protected abstract** step while keeping the rest unchangeable with **final**.

~~~java
abstract class ValidatingProcessor {
    public final String execute(String input) {
        if (input == null || input.isBlank()) {
            throw new IllegalArgumentException("input is required");
        }

        String output = processValidated(input.strip());
        return java.util.Objects.requireNonNull(
            output, "processor must return a value"
        );
    }

    protected abstract String processValidated(String normalizedInput);
}

final class UppercaseProcessor extends ValidatingProcessor {
    @Override
    protected String processValidated(String normalizedInput) {
        return normalizedInput.toUpperCase(java.util.Locale.ROOT);
    }
}
~~~

With this structure, every **execute** call checks inputs and postconditions; subclasses vary only the processing body. This mechanism still cannot automatically enforce all business contracts: if a subclass introduces unwanted side effects or lacks thread safety, testing and code review are still required.

Do not invoke overridable methods from an abstract class constructor. A subclass method may run before subclass state has been initialized, leading to unpredictable behavior. Initialize invariants in the constructor, then invoke extensible behavior once the object is fully constructed.

## 12. Sealed Interfaces for Contracts with a Closed Set of Variants

An ordinary interface allows arbitrary classes to implement it across different locations. When a domain model has a controlled number of variants and requires exhaustive handling, a **sealed interface** is the modern choice, standardized since Java 17.

~~~java
sealed interface OperationResult permits Completed, Rejected {
}

record Completed(String transactionId) implements OperationResult {
}

record Rejected(String reason) implements OperationResult {
}
~~~

Combine records, sealed interfaces, and pattern matching in `switch` to process results:

~~~java
static String describe(OperationResult result) {
    return switch (result) {
        case Completed(String transactionId) ->
            "Completed: " + transactionId;
        case Rejected(String reason) ->
            "Rejected: " + reason;
    };
}
~~~

This is standard Java 27 syntax without enabling preview features: records, sealed types, record patterns, and pattern matching in `switch` are all finalized. If a new permitted subtype is added, the compiler can require updating the `switch` expression to maintain exhaustiveness.

Direct implementations of a sealed interface must be **final**, **sealed**, or **non-sealed** per the corresponding rules; records are inherently `final`, making them well suited as result variants. Location constraints also depend on whether the code resides in a named module or an unnamed module. Do not seal an interface designed for third parties to freely write plugins or adapters, as doing so prevents them from implementing the contract.

Note: a `switch` without **case null** still throws **NullPointerException** when the selector is null; exhaustiveness over a sealed type does not mean `null` is handled automatically.

## 13. Evolving APIs and Compatibility Across Versions

Once an interface is used across multiple services or libraries, changing the contract can break compilation of implementing code or alter runtime behavior.

Cases requiring careful evaluation:

| Change | Impact to evaluate |
|---|---|
| Adding an abstract method to a public interface | Implementing classes may need updates; calling the new method on old implementations can cause linkage or execution errors |
| Adding a default method | Can assist API evolution, yet still risks name collisions or unsuitable default behavior |
| Changing parameter or return types | Can affect source compatibility and binary compatibility |
| Changing preconditions or error reporting | Can break the behavioral contract even while the signature stays unchanged |
| Changing constructors or protected members of an abstract class | Can force subclasses to update |
| Marking an interface `sealed` | Restricts implementations and can block existing adapters |

Do not treat default methods as an automatic fix for every compatibility change. Provide default behavior only when it makes sense for every valid implementation. When no safe default exists, consider declaring a new interface, adding explicit adapters, or following a versioned migration process.

For public libraries, evaluate source compatibility, binary compatibility, and behavioral compatibility. Unit tests, contract tests, and integration tests serve distinct purposes; compiling cleanly together does not by itself prove API clients still behave correctly.

## 14. Testing Implementations Against a Shared Contract

One benefit of depending on an interface is the ability to test business logic using simple fakes. With **PaymentGateway** from the earlier example, you can pass a mock lambda:

~~~java
PaymentGateway fake = request ->
    new Receipt("test-" + request.orderId());

CheckoutService service = new CheckoutService(fake);
Receipt receipt = service.checkout(
    "ORDER-1", new java.math.BigDecimal("10.00")
);

if (!"test-ORDER-1".equals(receipt.reference())) {
    throw new AssertionError("Unexpected receipt");
}
~~~

This is a tiny test with no network dependency. For real implementations, add contract tests to verify policies for nulls, errors, retries, idempotency (if promised), timeouts, and resource handling.

You can build a shared contract test suite for multiple implementations:

- Every implementation rejects contract-violating inputs in the documented way.
- Every implementation returns values satisfying postconditions.
- Every implementation preserves business invariants.
- When the contract promises thread safety, test concurrent calls as well.
- If the contract allows swapping implementations, caller-observable boundary behavior remains consistent.

Behavioral testing is especially important with abstract classes because subclasses can add state, alter algorithms, or introduce side effects that method signatures alone cannot express.

## 15. Common Design Mistakes

| Issue | Cause | Resolution |
|---|---|---|
| Class implements interface with weaker access error | Interface method is `public`, implementing class left it package-private or `protected` | Declare the implementing method **public** |
| Cannot instantiate an abstract class | Abstract classes cannot be instantiated directly | Create a concrete subclass and instantiate it |
| Concrete class fails to implement all methods | Unimplemented abstract methods remain | Override all of them or mark the subclass `abstract` |
| Class tries to extend two classes | Java allows only one direct superclass | Use composition or add interfaces for capabilities |
| Two default methods conflict | Multiple interfaces declare default methods with the same signature | Override in the class and choose explicit behavior |
| Code tightly coupled to an implementation | Service instantiates infrastructure adapters directly inside | Inject the contract via constructor at substitution boundaries |
| Abstract base class grows bloated | Unrelated responsibilities piled into the superclass | Split into small interfaces and use composition |
| Default method has unexpected side effects | Default behavior does not fit all implementations | Remove unsafe defaults or replace with explicit contracts |
| Subclass breaks superclass invariants | Hooks expose too much mutable state | Narrow extension points, use `private`/`final`, and add contract tests |
| Checking signatures while ignoring behavior | Missing documentation, preconditions, and postconditions | Write Javadoc, contract tests, and error cases |

## 16. Practice Exercises

**Exercise 1 — Designing a Small Interface.** Create **NotificationSender** with a **send(Notification)** method and two implementing classes: one printing to the console, one storing notifications in an in-memory collection. Write **NotificationService** depending solely on `NotificationSender` and swap the two implementations without editing business code.

**Exercise 2 — Controlled Use of an Abstract Class.** Build an abstract class **FileReportWriter** with a constructor taking a `Charset`, a `final` **write(...)** method performing validation, and a `protected abstract` **render(...)** method generating content. Write two subclasses formatting text differently. Verify that both implementations respect shared preconditions and error reporting.

**Exercise 3 — Closed Contract.** Create a sealed interface **ValidationResult** with records **Valid** and **Invalid**. Write an exhaustive `switch` expression handling both result forms. Then add a third variant and observe the compiler requiring updates to the switch branches upon recompilation.

## 17. Checklist Before Publishing a Java Contract

- [ ] The contract describes a single cohesive capability or related set of behaviors.
- [ ] An interface is chosen when only declaring capabilities; an abstract class is chosen when shared state or a shared template workflow genuinely exists.
- [ ] Public methods have clear names, parameters, return types, and exceptions.
- [ ] Preconditions, postconditions, null policies, and error handling are documented.
- [ ] All implementations are substitutable according to published behavior.
- [ ] Default methods are used only when default behavior is valid for every implementation.
- [ ] Abstract classes do not invoke overridable methods from constructors.
- [ ] Only hierarchies intended to restrict implementations are marked `sealed`.
- [ ] Contract tests verify key guarantees for each implementation.
- [ ] API changes are evaluated for source, binary, and behavioral compatibility.
- [ ] Business classes depend on appropriate contracts, while implementation selection lives at configuration/composition roots.

Good design uses **interfaces** to describe what a component promises to do and **abstract classes** to reuse shared state and workflows when components share a foundation. Whichever construct you choose, the greatest value lies in clear behavioral contracts, substitutable implementations, and tests that prove the contract holds.

## References

- [Java Language Specification 27, Chapter 8 — Classes](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html): abstract classes, method overriding, constructors, and class inheritance.
- [Java Language Specification 27, Chapter 9 — Interfaces](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-9.html): interface declarations, default/static/private methods, functional interfaces, and sealed interfaces.
