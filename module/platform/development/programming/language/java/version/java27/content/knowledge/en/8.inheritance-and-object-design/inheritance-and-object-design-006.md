# Composition, Delegation, and Reducing Dependence on Inheritance

In Java 27, class inheritance (`extends`), interface implementation (`implements`), composition, and delegation are all actively used object-oriented design tools. The question is not picking one mechanism for every scenario, but identifying the **true relationship between objects**, the behavioral contract to preserve, and how changes propagate across components.

**Composition** builds an object by combining collaborating objects. **Delegation** is a technique where an object hands off part of its work to another object. These two techniques often appear together: a class stores a collaborator in a field and invokes its methods when needed.

This topic belongs to *Inheritance and Object Design* in Java 27. The material uses current language rules and APIs—especially `interface`, constructor injection, `final`, `record`, and `sealed`. Examples use only stable Java features without preview flags or deprecated APIs.

## 1. Distinguishing Inheritance, Composition, and Delegation

### 1.1. Class Inheritance: The *is-a* Relationship

When a class uses `extends`, it establishes a subclass relationship with its superclass:

~~~java
class Vehicle {
    void move() {
        System.out.println("Moving");
    }
}

class Bicycle extends Vehicle {
    @Override
    void move() {
        System.out.println("Pedaling");
    }
}
~~~

A `Bicycle` object is a `Vehicle` in Java's type system. The subclass can inherit and override overridable methods of the superclass. This is an **is-a** relationship and enables polymorphism through the superclass type.

However, two classes needing the same snippet of code does not automatically establish an *is-a* relationship. If class `A` only wants to reuse a helper method from class `B`, having `A` extend `B` can expose unintended APIs or impose unsuitable behavioral constraints.

Java allows a class to extend at most one direct superclass while implementing multiple interfaces. Distinguishing class inheritance from interface implementation is essential in design.

### 1.2. Composition: An Object Has or Uses Another Object

Composition uses a field to hold a reference to a collaborating object:

~~~java
interface Formatter {
    String format(String input);
}

final class UppercaseFormatter implements Formatter {
    @Override
    public String format(String input) {
        return input.toUpperCase();
    }
}

final class ReportService {
    private final Formatter formatter;

    ReportService(Formatter formatter) {
        this.formatter = java.util.Objects.requireNonNull(formatter);
    }

    String prepare(String text) {
        return formatter.format(text);
    }
}
~~~

`ReportService` **has a** `Formatter` and uses it; `ReportService` is not a `Formatter`. The business service owns orchestration, while formatting logic belongs to the component passed in.

A composition relationship does not require the owning object to instantiate its collaborator with `new`. The collaborator can be created elsewhere and passed via a constructor, factory, or configuration method. In application design, passing dependencies through the constructor is commonly called **constructor injection**.

### 1.3. Delegation: Forwarding Behavior to a Collaborator

Delegation describes **runtime behavior**:

~~~java
final class SafeFormatter implements Formatter {
    private final Formatter delegate;

    SafeFormatter(Formatter delegate) {
        this.delegate = java.util.Objects.requireNonNull(delegate);
    }

    @Override
    public String format(String input) {
        String safeInput = java.util.Objects.requireNonNullElse(input, "");
        return delegate.format(safeInput);
    }
}
~~~

`SafeFormatter` implements the `Formatter` contract itself while delegating the primary formatting work to `delegate`. It adds null-handling rules before forwarding the call.

`delegate` is merely a conventional variable name, not a Java keyword. Java does not automatically forward all methods of a collaborator: the class must explicitly declare which methods it forwards and may add processing before or after.

### 1.4. Comparing the Mechanisms

| Mechanism | Primary relationship | Java syntax | Design consequence |
|---|---|---|---|
| Class inheritance | `A` **is a kind of** `B` | `class A extends B` | `A` becomes a subtype and inherits `B`'s contract and changes |
| Composition | `A` **has / uses** `B` | Field, constructor, collaborator object | `A` decides when and how to use `B` |
| Delegation | `A` **hands off work** to `B` | `A`'s method calls `B`'s method | Behavior is forwarded deliberately |
| Interface implementation | `A` **fulfills contract** `I` | `class A implements I` | Implementations are substitutable via `I` without sharing an application superclass |

Composition and delegation frequently pair with `implements`. A class can be a `Sender` via an interface while using composition to forward sending to another `Sender`.

## 2. Why Overusing Inheritance Increases Coupling

### 2.1. Code Reuse Alone Does Not Make an *is-a* Relationship

Consider an order service that wants to send notifications:

~~~java
class EmailSender {
    void sendEmail(String address, String text) {
        System.out.println("Email to " + address + ": " + text);
    }
}

class OrderService extends EmailSender {
    void completeOrder(String customerEmail) {
        sendEmail(customerEmail, "Order completed");
    }
}
~~~

The code runs, yet `OrderService` is not a kind of `EmailSender` in the domain model. Inheriting also makes `sendEmail` an inherited method on `OrderService`, tying `OrderService`'s API to email-sending details.

If tomorrow the system switches to SMS, an external API, or a message queue, changing the delivery mechanism can force changes to the inheritance hierarchy. Using inheritance solely to reuse a few lines of code creates a semantically wrong subtype relationship.

### 2.2. Coupling to Superclass Implementation Details

When a subclass overrides a method or calls `super.method()`, it can depend on:

- The order in which the superclass calls overridable methods.
- `protected` state and internal assumptions of the superclass.
- Initialization rules of both superclass and subclass.
- Exception contracts and invariants established by the superclass.
- Extension points exposed by the superclass for subclasses.

When the superclass changes its implementation, the subclass may change behavior even without any edits to the subclass code. This is a form of the **fragile base class** risk. It is particularly significant when the superclass comes from another library or is maintained by another team.

Composition limits the interaction surface to the methods the host class explicitly invokes on its collaborator. When the collaborator is typed by a small, stable interface, changes in implementations ripple far less into the host class.

### 2.3. Liskov Substitution Principle (LSP)

A subtype must be usable wherever its supertype is expected while preserving the behavioral contract. This is the Liskov Substitution Principle, abbreviated **LSP**.

For example, a subclass might override a method yet alter input preconditions or return semantics in a way that breaks caller assumptions. The Java compiler checks override validity by types and language rules; it cannot automatically prove all business contracts are preserved.

Composition helps avoid false subtype claims when the actual relationship is simply using a service. Even so, interface implementations must still obey the contract. Switching to composition does not automatically prevent all LSP violations.

## 3. Complete Example: Sending Notifications with Composition and Delegation

The following example separates three roles:

1. `WelcomeService` decides **when** to send a welcome notification.
2. `MessageSender` defines the contract for **sending** a notification.
3. Implementations decide **how to send** or **record the result**.

An `AuditedSender` wrapper illustrates delegation: it wraps a `MessageSender`, forwards the send call, and adds an audit step after sending succeeds.

### 3.1. Standalone Runnable Source Code

Save the following code as `CompositionDemo.java`. The example uses only standard Java—no frameworks or preview features.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.function.Consumer;

public final class CompositionDemo {

    public record Notice(String recipient, String body) {
        public Notice {
            Objects.requireNonNull(recipient, "recipient");
            Objects.requireNonNull(body, "body");
        }
    }

    public interface MessageSender {
        void send(Notice notice);
    }

    public static final class ConsoleSender implements MessageSender {
        @Override
        public void send(Notice notice) {
            System.out.println("To " + notice.recipient()
                    + ": " + notice.body());
        }
    }

    public static final class RecordingSender implements MessageSender {
        private final List<Notice> sent = new ArrayList<>();

        @Override
        public void send(Notice notice) {
            sent.add(Objects.requireNonNull(notice));
        }

        public List<Notice> sentMessages() {
            return List.copyOf(sent);
        }
    }

    public static final class AuditedSender implements MessageSender {
        private final MessageSender delegate;
        private final Consumer<Notice> audit;

        public AuditedSender(MessageSender delegate,
                             Consumer<Notice> audit) {
            this.delegate = Objects.requireNonNull(delegate);
            this.audit = Objects.requireNonNull(audit);
        }

        @Override
        public void send(Notice notice) {
            delegate.send(notice);
            audit.accept(notice);
        }
    }

    public static final class WelcomeService {
        private final MessageSender sender;

        public WelcomeService(MessageSender sender) {
            this.sender = Objects.requireNonNull(sender);
        }

        public void welcome(String recipient) {
            sender.send(new Notice(recipient, "Welcome to Java 27"));
        }
    }

    public static void main(String[] args) {
        var recording = new RecordingSender();

        MessageSender audited = new AuditedSender(
                recording,
                notice -> System.out.println("Audited recipient: "
                        + notice.recipient())
        );

        var service = new WelcomeService(audited);
        service.welcome("developer@example.com");

        System.out.println(recording.sentMessages().size()); // 1

        var consoleService = new WelcomeService(new ConsoleSender());
        consoleService.welcome("team@example.com");
    }
}
~~~

To run:

~~~bash
javac CompositionDemo.java
java CompositionDemo
~~~

The output includes an audit line, the count of recorded messages, and a message printed to the console.

### 3.2. Relationships in the Example

~~~mermaid
flowchart LR
    A[WelcomeService] -->|holds reference| B[MessageSender]
    C[ConsoleSender] -.->|implements| B
    D[RecordingSender] -.->|implements| B
    E[AuditedSender] -.->|implements| B
    E -->|delegates send| B
~~~

`WelcomeService` has no `extends` relationship with any sender. It knows only the `MessageSender` contract. Therefore, the same domain object can work with different implementations, provided each implementation obeys the contract.

`AuditedSender` both **implements** the interface and **composes** another implementation. It can be passed wherever a `MessageSender` is accepted. This combines interface polymorphism with delegation to reuse and layer behavior.

### 3.3. What Happens During the Method Call?

For `service.welcome("developer@example.com")`:

1. `WelcomeService` constructs a valid `Notice`.
2. `WelcomeService` calls `send` on the field typed as `MessageSender`.
3. Runtime dispatch selects `AuditedSender.send`.
4. `AuditedSender` invokes `delegate.send`, which here is `RecordingSender.send`.
5. `RecordingSender` records the notice.
6. `AuditedSender` invokes the audit consumer, then returns control to `WelcomeService`.

If `delegate.send` throws an exception, the audit step afterward does not run in this example. That is a behavioral contract decision: auditing after successful delivery differs from auditing every delivery attempt. In real systems, explicitly define error handling, retries, idempotency, and side-effect ordering.

### 3.4. Swapping Implementations Without Modifying the Service

With the inheritance design in Section 2, changing the sending mechanism could force the business service to change its superclass. With composition, the caller chooses the collaborator:

~~~java
var serviceA = new CompositionDemo.WelcomeService(
        new CompositionDemo.ConsoleSender()
);

var serviceB = new CompositionDemo.WelcomeService(
        new CompositionDemo.RecordingSender()
);
~~~

`WelcomeService` code does not change. Changes are localized to object wiring (the composition root) and the `MessageSender` implementations.

That does not mean change cost disappears: if the `MessageSender` contract changes, implementations and callers may still need updates. The real benefit comes from **keeping contracts small and stable** while preventing business services from depending directly on delivery mechanics.

## 4. Delegation Does Not Mean Automatic Inheritance

### 4.1. Forwarding Must Be Written Explicitly

Java does not automatically forward all methods of a collaborator:

~~~java
interface Clock {
    long nowMillis();
}

final class Timer {
    private final Clock clock;

    Timer(Clock clock) {
        this.clock = java.util.Objects.requireNonNull(clock);
    }

    long elapsedSince(long startedAt) {
        return clock.nowMillis() - startedAt;
    }
}
~~~

`Timer` uses `Clock` to measure elapsed time, yet does not automatically expose `nowMillis()` in its public API. If exposing that method is desired, the class author must write an explicit forwarding method.

This is an advantage of composition: the host class chooses which API members to expose. At the same time, it carries the cost of writing forwarding methods where genuinely needed.

### 4.2. Adjusting Behavior Before and After Delegation

A wrapper can add validation, metrics, tracing, caching, retries, or access control. However, each added layer can change side-effect ordering, latency, or exception behavior.

Example of an input-validating wrapper:

~~~java
final class ValidatingSender implements CompositionDemo.MessageSender {
    private final CompositionDemo.MessageSender delegate;

    ValidatingSender(CompositionDemo.MessageSender delegate) {
        this.delegate = java.util.Objects.requireNonNull(delegate);
    }

    @Override
    public void send(CompositionDemo.Notice notice) {
        java.util.Objects.requireNonNull(notice, "notice");

        if (notice.recipient().isBlank()) {
            throw new IllegalArgumentException("Recipient is blank");
        }

        delegate.send(notice);
    }
}
~~~

The wrapper still upholds the `MessageSender` contract while enforcing validation policy before invoking its collaborator. Decide which layer owns validation so checks are neither duplicated nor inconsistent across layers.

### 4.3. Delegation Is Neither Inheritance Nor Overriding

| Characteristic | Method overriding in a subclass | Delegation |
|---|---|---|
| Type relationship | Subclass is a subtype of superclass | Host class need not be a subtype of the delegate |
| Re-invoking behavior | Often calls `super.method()` or inherited methods | Calls `delegate.method()` |
| Choosing the implementation | Fixed by the superclass hierarchy | A different implementation can be passed at construction time |
| Exposed API | May expose inherited members per Java rules | Only methods the host class declares or inherits from its own contracts |
| Primary risk | Coupling to superclass, overriding, and invariants | Unclear contracts, verbose wrappers, delegation cycles, and side effects |

When an object implements an interface and forwards to another implementation of that same interface, the forwarding method is still an ordinary method call, not a `super` call.

## 5. Reducing Coupling with Interfaces and Dependency Injection

### 5.1. Depend on Contracts, Not Concrete Implementations

Store collaborators in fields typed as interfaces:

~~~java
interface TaxPolicy {
    long taxFor(long amountCents);
}

final class InvoiceService {
    private final TaxPolicy taxPolicy;

    InvoiceService(TaxPolicy taxPolicy) {
        this.taxPolicy = java.util.Objects.requireNonNull(taxPolicy);
    }

    long total(long subtotalCents) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        long tax = taxPolicy.taxFor(subtotalCents);
        return Math.addExact(subtotalCents, tax);
    }
}
~~~

`InvoiceService` only needs to know that its collaborator provides `taxFor`. It does not care whether the implementation reads configuration, calls HTTP, or calculates inline.

Different policies can be supplied:

~~~java
TaxPolicy noTax = amount -> 0L;
TaxPolicy flatTax = amount -> 5_000L;

var first = new InvoiceService(noTax);
var second = new InvoiceService(flatTax);

System.out.println(first.total(100_000L));  // 100000
System.out.println(second.total(100_000L)); // 105000
~~~

This resembles the **Strategy pattern**: interchangeable behavior is encapsulated behind a contract and selected when wiring the object graph.

In production code, tax calculation must reflect real regulations and business rules; the two policies above merely illustrate swapping implementations.

### 5.2. Constructor Injection Makes Dependencies Explicit

A constructor declares required collaborators:

~~~java
final class CheckoutService {
    private final PaymentGateway payments;
    private final ReceiptSender receipts;

    CheckoutService(PaymentGateway payments, ReceiptSender receipts) {
        this.payments = java.util.Objects.requireNonNull(payments);
        this.receipts = java.util.Objects.requireNonNull(receipts);
    }

    void checkout(Order order) {
        payments.charge(order);
        receipts.sendReceipt(order);
    }
}
~~~

The snippet assumes `PaymentGateway`, `ReceiptSender`, and `Order` are already defined in the system. It shows how a class can compose multiple functional collaborators instead of inheriting from a monolithic base class just to access their features.

Constructor injection typically provides these benefits:

- Required dependencies are visible in the constructor signature.
- Swapping implementations does not require subclassing.
- Easy to test using fakes or stubs.
- `final` fields prevent reassigning collaborators after construction.

These benefits do not depend on any DI framework. Frameworks can help wire object graphs, yet composition itself works purely in plain Java.

### 5.3. Small Interfaces Prevent Unnecessary Dependencies

If a service only needs to send messages, it should not depend on administrative operations of the sender:

~~~java
interface MessageSender {
    void send(String recipient, String content);
}

interface MessageAdministration {
    void purgeFailedMessages();
    void pauseDelivery();
}
~~~

One class can implement both interfaces if it genuinely supports both capabilities. A business service accepting only `MessageSender` does not depend on administrative methods.

This relates to the **Interface Segregation Principle (ISP)**: clients should depend only on the capabilities they actually use. Even so, do not proliferate single-method interfaces purely out of dogma; contracts should reflect real change boundaries and responsibilities.

## 6. Composition with Modern Patterns

### 6.1. Strategy: Swapping Algorithms

An interface like `TaxPolicy` or `ShippingPolicy` can represent multiple algorithms. The service holds a reference to the strategy and invokes it. When the algorithm changes, a new implementation is wired in within the same contract.

Strategy fits well when multiple algorithms share one purpose, need independent testing, or are chosen by configuration.

### 6.2. Decorator: Layering Behavior Around a Contract

`AuditedSender` in the earlier example is a decorator: a wrapper class implementing the same interface as its collaborator and delegating the core operation.

Decorators can be chained:

~~~java
CompositionDemo.MessageSender sender =
        new CompositionDemo.AuditedSender(
                new CompositionDemo.ConsoleSender(),
                notice -> System.out.println("Audit recorded")
        );
~~~

In larger systems, decorators can add metrics, timing, validation, retries, or caching. Decorator order matters: for example, auditing outside a retry decorator logs once per overall request, whereas auditing inside logs every attempt.

### 6.3. Adapter: Bridging Incompatible Interfaces

An adapter uses composition to connect two APIs with different contracts. For instance, the application expects `MessageSender`, whereas a third-party library offers `deliver(String, String)`.

~~~java
interface ExternalMessenger {
    void deliver(String destination, String payload);
}

final class ExternalMessageAdapter
        implements CompositionDemo.MessageSender {

    private final ExternalMessenger external;

    ExternalMessageAdapter(ExternalMessenger external) {
        this.external = java.util.Objects.requireNonNull(external);
    }

    @Override
    public void send(CompositionDemo.Notice notice) {
        external.deliver(notice.recipient(), notice.body());
    }
}
~~~

When switching vendors, the adapter can be replaced while `WelcomeService` continues using the original interface.

### 6.4. Composite Pattern vs. General Composition

The **Composite pattern** is easy to confuse with **composition**.

- *Composition* is the general technique of assembling objects to accomplish tasks.
- The *Composite pattern* is a specific design pattern for tree structures where a composite node contains child components sharing the same interface, such as UI widget groups or expression trees.

Not every system using composition is applying the Composite pattern.

## 7. Java 27: How `interface`, `record`, `sealed`, and `final` Relate

### 7.1. Interfaces Enable Polymorphism Without Sharing an Application Superclass

A class can `implements` multiple interfaces while `extends` only one direct superclass. Thus, independent implementations can be used through a shared contract.

~~~java
interface Exportable {
    String export();
}

interface Validatable {
    boolean valid();
}

final class Document implements Exportable, Validatable {
    private final String text;

    Document(String text) {
        this.text = java.util.Objects.requireNonNull(text);
    }

    @Override
    public String export() {
        return text;
    }

    @Override
    public boolean valid() {
        return !text.isBlank();
    }
}
~~~

This is still subtyping at the interface level. The maxim "favor composition over inheritance" primarily warns against misusing `extends` to reuse superclass implementation; it does **not** mean avoiding `implements`.

### 7.2. Records Model Data, Not Every Service

`record` suits data carriers with clearly declared components:

~~~java
record Address(String city, String street) {
    Address {
        java.util.Objects.requireNonNull(city);
        java.util.Objects.requireNonNull(street);
    }
}

record Customer(String id, Address address) {
    Customer {
        java.util.Objects.requireNonNull(id);
        java.util.Objects.requireNonNull(address);
    }
}
~~~

`Customer` **has an** `Address`—an example of data-level composition. A record is implicitly `final` and cannot extend another application class, yet it can still implement interfaces.

Records guarantee immutability only for **references to their components**, not deep immutability of nested objects. If a component holds a mutable list, the designer must decide whether defensive copying with `List.copyOf` is needed.

~~~java
record Batch(List<String> ids) {
    Batch {
        ids = List.copyOf(ids);
    }
}
~~~

`List.copyOf` creates a list whose structure cannot be mutated through the `List` API, though if elements themselves are mutable objects, those element objects can still change.

### 7.3. Sealed Hierarchies When Variants Are Known

Java SE 27 supports `sealed` classes and interfaces. They restrict which direct subtypes are permitted, fitting domains with a finite set of variants:

~~~java
sealed interface PaymentOutcome permits Paid, Declined {
}

record Paid(String transactionId) implements PaymentOutcome {
}

record Declined(String reason) implements PaymentOutcome {
}
~~~

`Paid` and `Declined` are the two valid implementations of `PaymentOutcome`; because records are implicitly `final`, they satisfy the sealed hierarchy's exhaustiveness requirement.

`sealed` is a mechanism for **controlling inheritance and subtyping**, not a way to replace every relationship with composition. It is especially helpful when variants are part of the domain model and the set of subtypes must be clearly distinguished and controlled.

### 7.4. `final` Restricts Class Extension

A `final` class cannot be subclassed. Marking services or implementations not intended as extension points as `final` prevents consumers from subclassing based on internal methods and state.

~~~java
final class OrderCoordinator {
    private final CompositionDemo.MessageSender sender;

    OrderCoordinator(CompositionDemo.MessageSender sender) {
        this.sender = java.util.Objects.requireNonNull(sender);
    }
}
~~~

`final` on a class prevents inheritance. `final` on a field prevents reassigning the field after initialization, though it does not guarantee that the referenced object is immutable or thread-safe.

## 8. When Is Inheritance Still Appropriate?

There is no rigid rule that every design must replace `extends` with composition. Class inheritance remains useful when:

1. The subclass is genuinely a specialization of the superclass and preserves its behavioral contract.
2. The superclass is explicitly designed for subclassing, with documented extension points and invariants.
3. A hierarchy is needed where all subtypes can be used safely through the supertype.
4. A framework or API defines an inheritance contract that interface implementation or composition cannot equivalently express.

For example, an abstract base class can define a fixed workflow and let subclasses customize one step:

~~~java
abstract class DocumentRenderer {
    public final String render(String content) {
        String checked = java.util.Objects.requireNonNull(content);
        return renderBody(checked);
    }

    protected abstract String renderBody(String content);
}

final class PlainTextRenderer extends DocumentRenderer {
    @Override
    protected String renderBody(String content) {
        return content;
    }
}
~~~

The superclass owns the entire workflow and exposes the `renderBody` hook; the subclass fulfills that contract. This is the Template Method pattern. If the real need is simply selecting a formatting algorithm, a `Formatter` collaborator as in Section 1 can also fit and is often more flexible.

When choosing inheritance, clearly document which methods may be overridden, which invariants must hold, and the contract for subclasses. If there is no domain reason for a subtype relationship, consider composition.

## 9. Limitations and Risks of Composition

Composition does not automatically make a design good. It also carries costs and common pitfalls.

### 9.1. Too Many Wrapper Layers

If every concern is wrapped in another layer, debugging requires stepping through many forwarding calls. This makes logs, stack traces, and error behavior harder to follow.

Create abstractions when there is a real change boundary, testing requirement, or policy that needs separation. A class blindly forwarding dozens of methods without a clear contract can signal over-engineering.

### 9.2. Depending on Concrete Implementations Still Causes Coupling

~~~java
final class TightCoupling {
    private final CompositionDemo.ConsoleSender sender =
            new CompositionDemo.ConsoleSender();
}
~~~

This is still composition, yet the class hardcodes both the implementation and how its dependency is created. Swapping the sender requires editing this class.

Compare with receiving the dependency via constructor:

~~~java
final class LooserCoupling {
    private final CompositionDemo.MessageSender sender;

    LooserCoupling(CompositionDemo.MessageSender sender) {
        this.sender = java.util.Objects.requireNonNull(sender);
    }
}
~~~

Thus, coupling depends on **contract choice, substitutability, and responsibility boundaries**, not merely using a field instead of `extends`.

### 9.3. Sharing References to Mutable Objects

When multiple objects hold references to a mutable collaborator, state changes from one place affect others. Define who owns the object, who may mutate it, and whether synchronization is needed under concurrent access.

Constructor injection and `final` fields do not automatically ensure thread safety. If a collaborator holds mutable state like `RecordingSender` in the example, appropriate synchronization is needed when shared across threads.

### 9.4. Correctness of Forwarding

When a wrapper implements the same contract as its delegate, it must honor caller expectations including validation, exceptions, operation ordering, and properties such as idempotency.

For instance, a decorator retrying a payment operation with side effects can accidentally cause duplicate charges if the collaborator is not idempotent. Good design requires understanding domain semantics and operational contracts, not just adding another decorator class.

### 9.5. API and Compatibility Impact

Replacing a public superclass with composition can change assignability, inherited methods, and how existing callers use the API. This can be a source- or binary-breaking change.

When refactoring a published API, evaluate API consumers, exposed methods or type contracts, and migration paths. Do not mechanically swap `extends` for a field if the superclass is part of a public contract.

## 10. How to Refactor from Inheritance to Composition

A step-by-step migration process:

1. **Identify why inheritance was used:** is the subclass genuinely a subtype of the superclass, or is it just reusing a few methods?
2. **List used behaviors:** note which superclass methods are called, overridden, `protected` state accessed, and ordering assumptions.
3. **Extract a small contract:** create an interface describing only the capabilities clients need, avoiding copying the entire superclass API.
4. **Move implementation to a collaborator:** place reusable logic in a separate class and invoke it via the interface.
5. **Inject the dependency via constructor:** let the composition root select the appropriate implementation.
6. **Preserve existing behavior:** verify whether outputs, exceptions, side effects, concurrency, and public APIs changed.
7. **Remove the superclass dependency:** drop `extends` only once all callers and contracts have migrated safely.

Example refactoring from semantically misplaced inheritance:

~~~java
// Initial design: OrderService is treated as an EmailSender.
class EmailSender {
    void send(String text) {
        System.out.println(text);
    }
}

class OrderService extends EmailSender {
    void complete() {
        send("Order completed");
    }
}
~~~

To composition:

~~~java
interface Sender {
    void send(String text);
}

final class ConsoleSender implements Sender {
    @Override
    public void send(String text) {
        System.out.println(text);
    }
}

final class OrderService {
    private final Sender sender;

    OrderService(Sender sender) {
        this.sender = java.util.Objects.requireNonNull(sender);
    }

    void complete() {
        sender.send("Order completed");
    }
}
~~~

In the new version, `OrderService` has a `Sender` dependency and delegates notification delivery to it. No false subtype relationship is claimed. Callers can choose another sender without editing `complete()`.

## 11. Checking Design Quality

Before finalizing a design, ask:

| Question | Positive sign |
|---|---|
| Is `A` genuinely a `B`? | If `extends` is used, everywhere expecting `B` can safely use `A` per contract |
| Does the class have too many duties? | Business logic, data access, and notifications have clear boundaries |
| Can implementations be swapped? | Callers depend on an interface or suitable contract |
| Can it be tested independently? | Easy to pass fakes/stubs into the constructor |
| Is state shared unintentionally? | Ownership and mutation rules of collaborators are explicit |
| Do wrappers preserve the contract? | Exceptions, retries, side-effect ordering, and results are well-defined |
| Are there too many abstractions? | Every interface/class has a clear purpose and change boundary |
| Is the public API stable? | Refactoring does not unintentionally break subtype relationships relied on by callers |

A practical indicator of healthy composition is that swapping a dependency from `A` to `B` requires zero source changes in the consuming class while all contract tests continue to pass.

## 12. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| Composition only means creating fields with `new` | Collaborators can also be supplied externally via constructors |
| Delegation is a Java keyword or automatic mechanism | It is the technique of calling another object and usually requires explicit forwarding |
| Composition means never using interfaces | A class can implement interfaces while composing other implementations |
| Using composition always reduces coupling | Coupling also depends on contract design, dependency creation, and exposed APIs |
| Every `extends` is bad design | Inheritance fits when subtypes truly uphold the contract and the superclass is designed for extension |
| `final` classes and `final` fields make an entire object immutable | `final` applies to class inheritance and field reassignment; mutable collaborators can still change state |
| Records have deep immutability | Records only fix component references; referenced objects inside may still be mutable |
| `sealed` replaces composition | `sealed` restricts subtyping; composition remains the way to combine responsibilities |
| Decorators only add code without altering semantics | Wrapper ordering, exceptions, and side effects can change observable behavior |
| Replacing `extends` with a field is always API-compatible | Callers relying on subtyping or inherited members may break |

## 13. Self-Check Questions

1. Why is `OrderService extends EmailSender` a questionable subtype relationship?
2. How does composition differ from delegation? Can a class use both?
3. Why should `MessageSender` be an interface in the `WelcomeService` example?
4. When `AuditedSender` calls `delegate.send`, is that a `super.send` call?
5. What happens if `delegate.send` throws an exception before the audit step runs?
6. Does declaring a field `final` make its collaborator thread-safe?
7. When does a sealed interface make more sense than an open interface?
8. Why can a record with a `List` component still contain mutable elements?
9. What must be checked before refactoring a public subclass used in a project to composition?
10. Is a design with 12 decorator layers necessarily better than a simple class? Why or why not?

## 14. Official References

- [Java Language Specification, Java SE 27 — Chapter 8: Classes](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html): classes, inheritance, `final`, `sealed`, overriding, and records.
- [JLS §8.1.4 — Superclasses and Subclasses](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.1.4): superclass/subclass relationships.
- [JLS §8.4.8 — Inheritance, Overriding, and Hiding](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.4.8): inheritance and overriding semantics.
- [JLS §8.10 — Record Classes](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.10): records as data classes and implicitly `final`.
- [Java Language Specification, Java SE 27 — Chapter 9: Interfaces](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-9.html): interface supertyping and implementation.
- [Java SE 27 API — Objects](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Objects.html): validating input references with `requireNonNull`.
- [Java SE 27 API — List](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html): `List.copyOf` and characteristics of unmodifiable lists.
