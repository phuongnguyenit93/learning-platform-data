# Object Composition and Inheritance by Contract

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **object composition**, **class inheritance**, and **behavioral subtyping** in Java.
2. Explain why a **"has-a"** relationship usually fits assembling behaviors, whereas an **"is-a"** relationship only makes sense when the subtype satisfies the supertype's full contract.
3. Identify violations of the **Liskov Substitution Principle (LSP)** through preconditions, postconditions, invariants, errors, and side effects.
4. Design replaceable components using **interfaces and constructor injection**, while avoiding superclasses loaded with too many responsibilities.
5. Choose between composition and inheritance based on change needs, testability, coupling level, and system understandability.

In the **CODE_QUALITY_FUNDAMENTALS** module, code quality is evaluated by whether code is **reliable, understandable, and easy to change**. When designing structure and dependencies, a key decision is: *should one object use another object to accomplish its work, or inherit from it?* The answer directly affects edit scope, implementation substitutability, and the risk of unexpected behavior.

**Core message:** Prefer **composition** when assembling independent responsibilities; use **inheritance** when a genuine subtype relationship exists and **behavioral contracts** can be upheld. Do not choose inheritance merely because syntax lets you reuse a few lines of code.

## 1. Three Concepts to Distinguish

### 1.1. Object Composition: One Object Uses Another

**Composition** is building an object's behavior by holding or receiving collaborator objects and delegating part of the work to them.

For example, **CheckoutService** can use **ShippingFeePolicy** to calculate shipping fees:

~~~text
CheckoutService
    ├── ShippingFeePolicy
    ├── OrderRepository
    └── PaymentGateway
~~~

Here, CheckoutService **has** collaborators, rather than **being** a ShippingFeePolicy or PaymentGateway. It is responsible for orchestrating the workflow, while each collaborator owns a specific capability.

Composition is commonly implemented via **fields**, **constructor parameters**, or **method parameters**:

~~~java
final class GreetingService {
    private final MessageFormatter formatter;

    GreetingService(MessageFormatter formatter) {
        this.formatter = java.util.Objects.requireNonNull(formatter);
    }

    String greet(String name) {
        return formatter.format(name);
    }
}

interface MessageFormatter {
    String format(String name);
}
~~~

**GreetingService** uses the **MessageFormatter** interface. When greeting formatting needs to change, how GreetingService organizes its work does not necessarily have to change. Still, creating an interface for every simple string concatenation may not pay off; this example simply illustrates the relationship between two components.

**Common benefits:** explicit dependencies, ability to swap a collaborator without editing the whole class, easy logic isolation during testing. **Costs:** extra indirection and extra contracts to understand if over-split.

### 1.2. Class Inheritance: Subclass Inherits Structure and Behavior

With **extends**, a subclass inherits accessible members from its superclass and can override overridable methods:

~~~java
class Report {
    String title() {
        return "Báo cáo";
    }
}

class SalesReport extends Report {
    @Override
    String title() {
        return "Báo cáo bán hàng";
    }
}
~~~

Java allows a class to directly extend at most **one superclass**, while implementing multiple interfaces. **extends** can share code and provide extension points, yet binds the subclass to the superclass's design decisions—especially when the superclass exposes mutable state or invokes overridable methods.

Syntactically writing **SalesReport extends Report** does not prove the "is-a" relationship holds behaviorally. The subclass must work properly in every context that expects the superclass.

### 1.3. Behavioral Subtyping: Subtypes Can Substitute for Supertypes

**Behavioral subtyping** refers to a relationship of **behavioral contracts**, not merely syntax.

Suppose an API accepts a **FeePolicy** object with the contract: "For any valid order, return a non-negative fee, cause no side effects, and never return null." An implementation that supports only orders from 100,000 VND upward breaks the contract if the shared contract allows 50,000 VND orders.

In Java, subtype relationships can be declared via **extends** or **implements**. Both enable polymorphism, yet neither proves an implementation satisfies the intended semantics.

| Aspect | Composition | Class Inheritance | Behavioral Subtyping |
| --- | --- | --- | --- |
| Primary relationship | **Has / uses** collaborators | **Is a subclass of** another class | **Can be substituted for** supertype |
| Common Java syntax | Field, constructor, method parameter | **extends** | **extends** or **implements** |
| Behavior reuse | Delegates to collaborator object | Inherits permitted methods/state | Polymorphism through shared contract |
| Constraints | Depends on collaborator's interface | Depends on superclass API and internal design | Must uphold behavioral commitments to callers |
| Risks | Too many pass-through classes or wiring | Tight coupling; superclass changes break subclasses | Implementations share signatures yet behave differently from contract |

**Composition and subtyping can work together:** a class receives an **interface** in its constructor and delegates to one of several implementations. This is a common way to reduce dependency on concrete details.

## 2. What Is a Behavioral Contract?

A **contract** states what callers can rely on regarding a component. It goes beyond method names and data types.

| Contract Element | Question to Answer | Shipping Fee Policy Example |
| --- | --- | --- |
| **Precondition** | Which inputs are permitted? | Order has non-negative subtotal and positive item count |
| **Postcondition** | For valid inputs, what outcome is guaranteed? | Fee is returned, non-null, non-negative |
| **Invariant** | What always remains true in object state? | Configured threshold and fee amounts are non-negative |
| **Permitted errors** | When may it fail and how is failure reported? | Reject invalid data according to contract |
| **Side effects** | Does it read/write external data, emit events, or mutate state? | Pure fee calculation does not persist orders |
| **Units and semantics** | What does the value represent? | Monetary amount in a specified currency unit |
| **Committed non-functional properties** | Are there timing, ordering, concurrency, or idempotency limits? | If the contract promises thread-safety, every implementation must honor it |

Contracts can be documented via Javadoc, types, input checks, and tests; critical guarantees should have more than one form of evidence. Avoid implicit commitments that API consumers must deduce by reading one existing implementation.

### Liskov Substitution Principle

A subtype can substitute for a supertype if **the correctness properties callers rely upon continue to hold**. In terms of preconditions, postconditions, and invariants, practical rules are:

- **Do not strengthen input requirements:** a subtype must not demand stronger conditions than the supertype contract. If the supertype accepts every non-negative subtotal, a subtype must not reject part of those valid orders just because "only large orders are supported."
- **Do not weaken output guarantees:** if the supertype guarantees a non-negative, non-null fee, a subtype cannot return negative fees or null for valid input.
- **Preserve shared invariants:** do not introduce states that break expectations of supertype callers.
- **Do not add surprising behaviors that break callers:** e.g., writing external data or throwing errors on previously allowed inputs. Allowed exceptions must stem from the published contract.

**LSP does not require all implementations to return identical values.** Two shipping policies may return different fee amounts for the same order. They remain substitutable when both satisfy the shared contract and changing policies is a business-approved decision.

### Violation Example: Tightening Preconditions in a Subclass

~~~java
import java.math.BigDecimal;
import java.util.Objects;

// Superclass contract:
// non-negative subtotal => returns non-negative, non-null fee.
abstract class FeeCalculator {
    abstract BigDecimal fee(BigDecimal subtotal);
}

// BAD DESIGN illustration: fails to satisfy the contract above.
final class MinimumOrderFeeCalculator extends FeeCalculator {
    @Override
    BigDecimal fee(BigDecimal subtotal) {
        Objects.requireNonNull(subtotal, "subtotal");
        if (subtotal.compareTo(new BigDecimal("100000")) < 0) {
            throw new IllegalArgumentException(
                    "Only orders >= 100000 are supported");
        }
        return new BigDecimal("20000");
    }
}
~~~

Suppose the application already validated **subtotal = 50000** as valid input under FeeCalculator's contract. Swapping another implementation for MinimumOrderFeeCalculator causes the application to fail unexpectedly. The flaw lies in the **subtype contract**, not whether **fee(...)** has a valid Java signature.

If the business truly requires "do not accept orders under 100,000," express that rule at the right **business boundary** or define a separate fitting contract. Do not hide it inside a subtype of a contract that promises to accept all non-negative orders.

## 3. Java Example: Assembling Behavior with Composition and Interfaces

We will build a small model for checkout totals:

- **Basket** holds valid subtotal and item count.
- **ShippingFeePolicy** defines the fee calculation contract.
- **FixedShippingFeePolicy** always charges a fixed fee.
- **FreeAboveThresholdPolicy** waives the fee when subtotal meets a threshold.
- **CheckoutCalculator** combines a policy with total calculation.

This is a learning example assuming amounts share one currency unit; taxes, discounts, rounding rules, and external service calls are omitted.

### 3.1. Defining Data and Contracts Before Writing Algorithms

~~~java
import java.math.BigDecimal;
import java.util.Objects;

record Basket(BigDecimal subtotal, int itemCount) {
    Basket {
        Objects.requireNonNull(subtotal, "subtotal");
        if (subtotal.signum() < 0) {
            throw new IllegalArgumentException("subtotal must be >= 0");
        }
        if (itemCount <= 0) {
            throw new IllegalArgumentException("itemCount must be > 0");
        }
    }
}

/**
 * A shipping fee policy:
 * - Accepts a valid, non-null Basket;
 * - Returns a non-null, non-negative BigDecimal;
 * - Does not mutate Basket and causes no side effects.
 */
interface ShippingFeePolicy {
    BigDecimal fee(Basket basket);
}

final class FixedShippingFeePolicy implements ShippingFeePolicy {
    private final BigDecimal fixedFee;

    FixedShippingFeePolicy(BigDecimal fixedFee) {
        this.fixedFee = Objects.requireNonNull(fixedFee, "fixedFee");
        if (fixedFee.signum() < 0) {
            throw new IllegalArgumentException("fixedFee must be >= 0");
        }
    }

    @Override
    public BigDecimal fee(Basket basket) {
        Objects.requireNonNull(basket, "basket");
        return fixedFee;
    }
}

final class FreeAboveThresholdPolicy implements ShippingFeePolicy {
    private final BigDecimal threshold;
    private final BigDecimal standardFee;

    FreeAboveThresholdPolicy(
            BigDecimal threshold, BigDecimal standardFee) {
        this.threshold = Objects.requireNonNull(threshold, "threshold");
        this.standardFee = Objects.requireNonNull(
                standardFee, "standardFee");
        if (threshold.signum() < 0 || standardFee.signum() < 0) {
            throw new IllegalArgumentException(
                    "threshold and standardFee must be >= 0");
        }
    }

    @Override
    public BigDecimal fee(Basket basket) {
        Objects.requireNonNull(basket, "basket");

        return basket.subtotal().compareTo(threshold) >= 0
                ? BigDecimal.ZERO
                : standardFee;
    }
}

final class CheckoutCalculator {
    private final ShippingFeePolicy shippingFeePolicy;

    CheckoutCalculator(ShippingFeePolicy shippingFeePolicy) {
        this.shippingFeePolicy = Objects.requireNonNull(
                shippingFeePolicy, "shippingFeePolicy");
    }

    BigDecimal total(Basket basket) {
        Objects.requireNonNull(basket, "basket");
        BigDecimal shippingFee = shippingFeePolicy.fee(basket);
        return basket.subtotal().add(shippingFee);
    }
}
~~~

For illustration, these **package-private** types can be placed in a single Java file. In real applications, types are typically organized into appropriate files and packages. **record** requires Java 16 or newer and is stable in Java 17.

### 3.2. Dependency Analysis

~~~mermaid
flowchart TD
    C[CheckoutCalculator] --> I[ShippingFeePolicy]
    F[FixedShippingFeePolicy] -. implements .-> I
    T[FreeAboveThresholdPolicy] -. implements .-> I
    C --> B[Basket]
    F --> B
    T --> B
~~~

Points to note:

1. **CheckoutCalculator knows only the ShippingFeePolicy contract**, without directly depending on the fixed-fee or threshold class names.
2. **Constructor injection** makes explicit which policy is chosen at object creation; no global variable lookup is needed.
3. The two implementations **do not inherit implementation code from each other**. They share a contract and can evolve internal rules independently.
4. **Basket** rejects invalid input states near data creation. Policies still check for non-null basket at method boundaries.
5. Immutable configuration values in this example make reasoning easier when multiple requests use the same object.

Do not conclude that having more than one class always requires an interface. **ShippingFeePolicy** is useful in this context because two policies must be swapped based on known configuration or business conditions.

### 3.3. Swapping Policies Without Changing Orchestration Code

~~~java
import java.math.BigDecimal;

final class ExampleUsage {
    public static void main(String[] args) {
        Basket basket = new Basket(
                new BigDecimal("500000"), 2);

        CheckoutCalculator regularCheckout =
                new CheckoutCalculator(
                        new FixedShippingFeePolicy(
                                new BigDecimal("30000")));

        CheckoutCalculator promotionalCheckout =
                new CheckoutCalculator(
                        new FreeAboveThresholdPolicy(
                                new BigDecimal("500000"),
                                new BigDecimal("30000")));

        System.out.println(regularCheckout.total(basket));     // 530000
        System.out.println(promotionalCheckout.total(basket)); // 500000
    }
}
~~~

We **compose** CheckoutCalculator with different policy objects. In both cases, CheckoutCalculator's algorithm stays identical: get subtotal, ask policy for fee, add to total.

If inheritance were used like **PromotionalCheckoutCalculator extends CheckoutCalculator**, later you might see **PremiumCheckoutCalculator**, **InternationalCheckoutCalculator**, **ExpressCheckoutCalculator**, and their combinations. When variants differ only in fee policy, creating subclasses for every combination risks bloating the hierarchy. Composition directly represents this axis of change.

### 3.4. Testing the Shared Contract and Specific Rules

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.math.BigDecimal;
import java.util.List;
import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {

    @Test
    void everyPolicyHonorsTheCommonContract() {
        Basket basket = new Basket(new BigDecimal("100000"), 2);

        List<ShippingFeePolicy> policies = List.of(
                new FixedShippingFeePolicy(new BigDecimal("30000")),
                new FreeAboveThresholdPolicy(
                        new BigDecimal("500000"),
                        new BigDecimal("30000")));

        for (ShippingFeePolicy policy : policies) {
            BigDecimal fee = policy.fee(basket);
            assertNotNull(fee);
            assertTrue(fee.signum() >= 0);
        }
    }

    @Test
    void thresholdIsInclusive() {
        ShippingFeePolicy policy = new FreeAboveThresholdPolicy(
                new BigDecimal("500000"),
                new BigDecimal("30000"));

        Basket atThreshold =
                new Basket(new BigDecimal("500000"), 1);
        Basket belowThreshold =
                new Basket(new BigDecimal("499999"), 1);

        assertEquals(BigDecimal.ZERO, policy.fee(atThreshold));
        assertEquals(
                new BigDecimal("30000"),
                policy.fee(belowThreshold));
    }

    @Test
    void checkoutUsesAnyConformingPolicy() {
        Basket basket = new Basket(new BigDecimal("500000"), 2);

        CheckoutCalculator regular = new CheckoutCalculator(
                new FixedShippingFeePolicy(new BigDecimal("30000")));
        CheckoutCalculator promotional = new CheckoutCalculator(
                new FreeAboveThresholdPolicy(
                        new BigDecimal("500000"),
                        new BigDecimal("30000")));

        assertEquals(
                new BigDecimal("530000"), regular.total(basket));
        assertEquals(
                new BigDecimal("500000"), promotional.total(basket));
    }
}
~~~

This uses **JUnit Jupiter (JUnit 5)**. The shared contract test guards the property "result is non-null and non-negative"; dedicated tests verify specific policy rules. In a real system, the contract might also cover amount limits, currency units, concurrency, and error conditions needing corresponding tests.

Using **BigDecimal** avoids binary representation inaccuracies common with **double** in monetary math, yet **does not automatically define a rounding policy**. If multiple currencies or units coexist, represent them explicitly in the model and contract.

## 4. Why Composition Usually Makes Structure Easier to Change

### 4.1. Isolating Reasons to Change

Suppose the free-shipping policy shifts from 500,000 to 700,000 VND. With the design above, the team only adjusts where **FreeAboveThresholdPolicy** is instantiated or configured, plus its related tests. **CheckoutCalculator** does not need to know what thresholds the free-shipping policy has.

If later a policy based on region and weight appears, a fitting **ShippingFeePolicy** implementation can be added without modifying total-calculation flow, as long as the shared contract expresses enough.

### 4.2. Controlling Dependencies at the Right Boundary

Composition encourages a component to depend on the **capability it needs** rather than a whole concrete implementation class.

For example, CheckoutCalculator needs **fee(Basket)**, not how a policy loads configuration or reaches external systems. Keeping the API small limits what each side must know. However, if a policy genuinely needs I/O, adjust the contract or separate layers appropriately: do not secretly turn a calculation promised to be pure into an uncontrolled network call.

### 4.3. Easy Collaborator Substitution in Tests

When a class works through an interface, tests can pass a simple deterministic implementation. For instance, CheckoutCalculator was tested using FixedShippingFeePolicy without a database or server.

Still, do not assume every interface must be created solely for mocking. If an immutable object with pure calculation is already easy to test, adding an interface and separate fake may not offer enough benefit.

### 4.4. Combining Behaviors Along Independent Axes of Change

Imagine axes: **shipping fee**, **tax**, **discount**, and **invoice format**. Creating a subclass per combination can grow class count rapidly with the number of choices. Composition allows combining independent strategies.

Yet overly free composition can permit invalid combinations. For example, certain taxes apply only to one country. In that case, a **configuration validation step** or coordinator protecting business invariants is needed, rather than arbitrarily plugging any policy together.

## 5. When Is Class Inheritance Reasonable?

Not all inheritance is bad. Inheritance adds value when:

- A genuine subtype relationship exists that can be explained via contracts and usage examples.
- The superclass provides **stable invariants or a skeleton algorithm** every subclass must preserve.
- Allowed variation (**extension points**) is small, clear, and documented.
- Subclasses do not have to inspect superclass type, disable many methods, or invoke unrelated methods.
- Tests verify subclasses continue fulfilling the shared contract.
- The cost of coupling to the superclass is lower than the reuse or modeling value gained.

A common pattern is **Template Method**: the superclass fixes the sequence of work and lets subclasses implement specific steps.

### Example: Stable Skeleton Algorithm

Suppose an application renders reports in various formats. Every report must have a valid title, while the body is built individually.

~~~java
import java.util.Objects;

abstract class ReportRenderer {

    public final String render(String title) {
        Objects.requireNonNull(title, "title");
        if (title.isBlank()) {
            throw new IllegalArgumentException("title must not be blank");
        }

        String body = Objects.requireNonNull(
                renderBody(), "renderBody must not return null");

        return title + System.lineSeparator() + body;
    }

    protected abstract String renderBody();
}

final class SalesSummaryRenderer extends ReportRenderer {
    @Override
    protected String renderBody() {
        return "Doanh thu: 100";
    }
}
~~~

The **render(...)** method is **final**, so subclasses cannot bypass title validation or reorder steps in the skeleton algorithm. Subclasses only implement **renderBody()** and must honor the non-null guarantee. This is an inheritance case that can be reasonable if reports genuinely share this lifecycle.

However, this pattern still establishes an **extension contract**. If subclass authors need access to internal superclass state or must override many methods to build a variant, the design shows strain. In that case, consider **composition** with a body-generator component and a report-shell component.

**Note:** Never treat class inheritance as the only way to reuse an algorithm. Another object can accept a callback or strategy and run the exact same sequence. Choose whichever is easier to explain and meets confirmed extension needs.

## 6. Inheritance Patterns Prone to Contract Violations

### 6.1. Inheriting Just to Reuse a Few Lines of Code

For instance, an **InvoiceService** class extends **EmailSender** solely to reuse email-sending methods. Semantically, InvoiceService **uses** email sending rather than **being** an EmailSender.

A sensible direction is usually accepting **EmailSender** as a collaborator. When switching from email to a queue or another notification service, you do not have to change InvoiceService's class hierarchy.

### 6.2. Subclass Rejects a Valid Superclass Method

A superclass exposes **delete()** under its contract, yet subclass **ReadOnlyRepository** overrides it to always throw **UnsupportedOperationException**. If callers of the supertype rely on deletion, substituting the subclass breaks expectations.

A better approach can be separating **ReadRepository** and **WriteRepository** interfaces, or providing contracts distinguishing read/write capabilities. This applies designing **interfaces around real capabilities**.

Not every **UnsupportedOperationException** in Java automatically violates LSP; some standard APIs explicitly declare operations **optional**. Inspect the formal contract, not merely the exception name. Trouble arises when a subtype strips away a capability the supertype **committed to provide**.

### 6.3. Changing Result Semantics or Units

Suppose superclass method **totalAmount()** returns amounts in VND. A subclass returns thousands of VND without changing the contract. The signature and **BigDecimal** type still compile, yet callers miscalculate.

Contracts must specify **semantics and units**, not stop at data types. Similarly, returning **null** instead of a promised value, or altering collection ordering when ordering is part of the contract, can also cause bugs.

### 6.4. Introducing Unannounced Side Effects

A superclass has a **calculate()** method promised to compute only, yet a subclass writes to the database on every call. Callers swapping implementations unknowingly may trigger duplicate writes or unexpected I/O errors.

If side effects are needed for a new variant, revisit the contract and boundaries. Do not hide major behavioral shifts behind overrides.

### 6.5. Inheriting Mutable State and Depending on Internal Details

If a superclass exposes mutable **protected** fields, subclasses can modify them in hard-to-control sequences. A minor change inside the superclass breaks subclass assumptions even though the code still compiles.

A superclass offering too many hooks forces maintainers to understand interactions among overridden methods, constructor ordering, and callbacks. When that occurs, consider **reducing overridability**, clarifying extension APIs, or switching to composition.

## 7. Distinguishing Interfaces from Abstract Base Classes

In Java, both **interface** and **abstract class** can participate in polymorphism, yet their responsibility scopes differ.

| Criterion | Interface | Abstract Class |
| --- | --- | --- |
| Primary expression | A **capability or contract** satisfied by diverse object types | A **family of classes sharing structure or algorithm** |
| Inheritance/implementation | A class can implement multiple interfaces | A class can directly extend only one superclass |
| Instance state | No ordinary instance fields; fields declared in interfaces are **public static final** constants | Can hold instance state and constructors |
| Methods | Abstract, **default**, **static**, and **private** methods depending on Java version | Abstract methods and concrete methods |
| Coupling | Often imposes less coupling to implementation details | Can create deeper binding to superclass internals |
| Trade-offs | Overly large contracts remain hard to substitute; default methods also carry semantics to uphold | Editing superclass can affect many subclasses; hooks and state easily cause subtle interactions |

**Having an interface does not automatically mean good design.** An interface with twenty unrelated methods can force implementations to support capabilities they lack. Group by **roles and contracts callers genuinely need**, while avoiding fragmenting into hundreds of single-method interfaces without cause.

Conversely, **abstract class** does not automatically mean bad design. It can express a stable shared algorithm or share invariants that are hard to keep consistent if every subclass reimplements them. What matters is whether subclasses remain substitutable by contract.

### Interfaces Still Need Clear Contracts

An interface can be written very concisely:

~~~java
interface PriceProvider {
    java.math.BigDecimal priceFor(String productId);
}
~~~

Yet callers also need to know: is a blank **productId** valid, how are missing products handled, can the return value be negative, does it include tax, does it do I/O, and may it be cached? Without definitions, each implementation interprets differently; depending through an interface does not prevent behavioral incompatibility bugs.

## 8. Composition and Inheritance Are Not Mutually Exclusive

A design can combine:

- **Interfaces** to express component contracts.
- **Composition** to assemble components as needed.
- **Select base classes** in narrow areas when a shared algorithm is genuinely stable.
- **sealed interface or sealed class** (Java 17) to restrict subtypes within a closed business domain.

For example, business states or events with a finite set of variants can be modeled with a **sealed interface**. That differs from ShippingFeePolicy's goal: the number of fee strategies may grow over time, whereas event types can be tightly bounded for exhaustive handling.

~~~java
sealed interface PaymentOutcome
        permits PaymentAccepted, PaymentDeclined {
}

record PaymentAccepted(String transactionId)
        implements PaymentOutcome {
}

record PaymentDeclined(String reason)
        implements PaymentOutcome {
}
~~~

**PaymentOutcome** expresses two distinct outcome kinds, avoiding ambiguous boolean flags. Consumers still need to validate each outcome's data and ensure exhaustive variant handling. Being **sealed** restricts the permitted subtype set, yet does not automatically guarantee all implementations satisfy business contracts.

Another example is **Decorator**: an object implements the same interface as the wrapped object while **holding** that object and adding valid behavior. For example, a metrics-recording repository decorator can delegate to the underlying repository while preserving query contracts. This combines **subtyping** and **composition**, rather than treating them as an either/or choice.

## 9. Spotting Hard-to-Change Dependency Structures

Signals to investigate:

| Signal | Risk | Direction to Inspect |
| --- | --- | --- |
| Subclass overrides many methods just to throw or do nothing | Subclass does not genuinely fulfill superclass contract | Split capabilities into smaller contracts; revisit subtype relation |
| Editing superclass breaks subclasses in unrelated areas | Excessive coupling to shared internals | Narrow extension API, guard invariants, consider composition |
| Creating one subclass per configuration combination | Class count grows multiplicatively with combinations | Separate axes of variation into policies and use composition |
| A class inherits merely to call a utility method | Misused "is-a" relationship | Turn utility into a collaborator or suitable function |
| Interface has many unrelated methods | Implementations must fake unsupported capabilities | Split interfaces along caller needs |
| Consumer code frequently uses **instanceof** to branch on subtype | Polymorphism does not capture behavior or domain needs clearer type model | Revisit contract, use polymorphic behavior, or controlled sum types |
| Constructor takes a dozen collaborators | Class may shoulder too many responsibilities | Analyze reasons to change and business boundaries |
| Tests must boot database/network to check a pure calculation | Logic coupled to I/O details | Isolate pure calculation and inject dependencies across clear boundaries |

Not every **instanceof**, multi-parameter constructor, or inheritance hierarchy is wrong. Inspect **why it exists** and the consequences when requirements change. A refactor that cuts class count yet pushes logic into untestable dynamic configuration is hardly an improvement.

## 10. Choosing per Scenario

### Scenario A: Supporting an Additional Payment Provider

A system already has two payment gateways, each with its own API, both needing payment initiation and status inquiry.

A fitting direction is defining **PaymentGateway** with a clear contract, then using **composition** so PaymentService accepts a gateway. However, clarify error handling, timeouts, idempotency, uncertainty on lost responses, and transaction states. Two gateways can share identical signatures yet fail to substitute if one creates a new transaction on retry while the other guarantees idempotency.

### Scenario B: Shared Algorithm with Few Customizable Steps

Report formats share a stable shell workflow and differ in body generation. An **abstract class with a final template method** can clarify invariants and customization points. If later multiple formats, data sources, and filters must combine freely, composition can avoid deep inheritance trees.

### Scenario C: Reusing a String Utility Function Once

Two classes both want to normalize postal codes without belonging to a shared object kind. Inheriting a utility base class to call a string method is an invalid "is-a" relationship. Use a pure function or dedicated object with a clear contract instead.

### Scenario D: Modeling a Closed Set of Events

A system has **CREATED**, **PAID**, and **CANCELLED** events with distinct payloads. A **sealed interface** or explicit state model can represent the variant set. Here the goal is making business cases visible in the type system, not reusing code across subclasses at all costs.

### Scenario E: One Class with Many Product "Types" via Boolean Flags

For instance, a class holds **express**, **international**, and **fragile** flags with sprawling conditional branches. Before creating subclasses for every combination, decide whether they are **independent configuration dimensions** or **mutually exclusive categories**. If independently composable, policy composition usually fits; if mutually exclusive with distinct contracts, a type model or enum can be clearer.

## 11. Refactoring Hard-to-Maintain Inheritance to Composition

Do not mass-rewrite hierarchies just for the slogan "favor composition over inheritance." In a live system, proceed in order:

1. **Identify behavior to preserve:** list cases callers rely on, committed exceptions, data, and side effects.
2. **Map the class graph and usage:** who calls superclass methods, which subclasses override what, and where shared mutable state lives.
3. **Find the real axes of change:** do subclasses differ in pricing policy, data source, notification channel, or processing lifecycle?
4. **Create small, meaningful collaborator contracts:** e.g., **ShippingFeePolicy** responsible solely for computing fees on a valid Basket.
5. **Extract variant implementations from subclasses:** move variant logic into tested policies. Keep old behavior protected throughout the transition.
6. **Pass policies into the orchestrator:** use constructors or composition-root wiring, avoiding hidden instantiation inside methods.
7. **Migrate callers incrementally and verify compatibility:** watch public APIs, stored data, serialization, and sites referencing the old superclass type.
8. **Remove unused superclasses/overrides:** only after callers have migrated and appropriate tests pass.

For high-impact changes, keep temporary adapters supporting old APIs. Never abruptly delete public types while external clients still depend on them. Measure refactoring success by **preserved behavior**, **edit scope when adding variants**, and **reduced reading/testing friction**, rather than counting deleted classes.

## 12. How to Verify Substitutability Contracts

A **contract test** can be reused across implementations as long as it tests **shared commitments**. For fee policies, checks can include:

- For any valid Basket, the method returns a non-null, non-negative value.
- Calling with the same Basket repeatedly returns consistent results if the contract promises pure, immutable calculation.
- A policy does not mutate Basket or external systems, if promised.
- Invalid inputs are rejected according to published rules.
- Concrete policies have their own tests for thresholds, rates, and boundary cases.

Never write a contract test forcing **every policy to return the same amount**; that confuses substitutability with identical outputs.

Nor should green tests be treated as complete proof of LSP. An implementation can return correct test values while still violating contracts on timing, side effects, shared state, or uncovered inputs. Code review and integration tests remain essential, especially for I/O dependencies.

### Consider Errors and Operations Too

If an interface wraps a network service, its contract may also need:
- Timeouts or how a caller supplies a **deadline**.
- Timeout semantics: whether the remote operation might already have executed.
- Retryable error classes and duplicate-side-effect protection.
- Cancellation and resource cleanup.
- Safety under concurrent calls.

These are parts of a **behavioral contract** that can break substitutability even when Java signatures match. Not every interface needs these clauses; add them only when usage context genuinely demands them.

## 13. Trade-offs to Weigh

| Criterion | When Composition Often Wins | When Inheritance May Fit | What to Check |
| --- | --- | --- | --- |
| **Modifiability** | Multiple independent behavior axes swap freely | A class family shares a stable skeleton algorithm | Edit scope when adding a variant |
| **Understandability** | Collaborator responsibilities are clearly named | Clear taxonomic relationship without heavy overriding | How many classes must a reader open to trace flow? |
| **Reuse** | Reuses capability via delegation | Reuses shared implementation and invariants | Is genuinely shared knowledge being reused? |
| **Testing** | Collaborators swap easily with controlled implementations | Contract tests run uniformly across subclasses | Do tests verify contracts and boundary cases? |
| **Coupling** | Consumers depend only on collaborator API | Subclasses may depend on superclass internals | Do superclass edits break many places? |
| **Component count** | Can increase policy classes and wiring config | Can multiply subclasses across combinations | Does class count match real responsibilities? |
| **Contract safety** | Different policies can still break interface contract | Subclasses can also break superclass contract | Are documentation and substitutability tests present? |

**Neither strategy is universally superior in all contexts.** Composition reduces inheritance coupling, yet creating too many tiny pass-through classes makes code hard to trace. Inheritance eliminates some implementation duplication, yet an unstable superclass or unclear extension points easily break subclasses. Decisions must rest on **contracts, reasons to change, and real risks**.

## 14. Practice Scenario: Notification System

An application has these requirements:

- Send notifications via email or SMS.
- Validate non-empty content before sending.
- Channels have separate quotas and retry policies.
- Push notifications may be added later.
- The team currently proposes having **EmailNotificationService** and **SmsNotificationService** both extend **AbstractNotificationService**, whose superclass checks content, accesses the database, and automatically retries all errors.

Analyze:

1. What are the **shared contract elements** of "sending a notification"? Does success mean "handed off to provider" or "received by user"?
2. Which steps belong to **shared orchestration**, and which depend on the **delivery channel**?
3. Why can letting the superclass retry every error cause bugs, especially when resending creates side effects?
4. Which parts should work via interfaces, and which can use composition?
5. When might a **Template Method** base class still be reasonable?
6. Which tests are needed to confirm both channels honor the shared contract?

### Resolution Direction

A **NotificationService** can orchestrate input validation and business policy, receiving a **NotificationSender** matching the channel. Implementations **EmailSender** and **SmsSender** handle provider integration; timeout, quota, and retry settings are tuned per channel while respecting shared requirements on status, deduplication, and observability.

If a shared sending flow is truly stable and channels only implement one small send step, a base class with a **final** method can still make sense. Yet forcing every channel to share an unsuitable retry mechanism introduces risk. For example, after a timeout the provider may already have delivered the message; uncontrolled retries can cause duplicate notifications.

Contract tests can verify invalid data is rejected, delivery states carry consistent semantics, errors are clearly represented, and no secrets leak into logs. Integration tests verify payload translation, timeouts, and responses from each provider.

## 15. Self-Practice Exercises

### Exercise 1 — Identifying Relationships

For each relationship below, choose **composition**, **inheritance**, or **interface + composition**, and explain why:

1. **OrderService** uses **OrderRepository**.
2. **PdfReport** is a kind of **Report** needing custom file export behavior.
3. **PaymentService** needs to swap payment providers by configuration.
4. **EmailService** wants to reuse an email-address normalization function.
5. **CacheRepository** wraps another repository to check cache first.

*Hint:* (1) typically composition; (3) and (5) typically interface plus composition; (4) is not an "is-a" relationship. For (2), choose inheritance only if Report has a stable shared contract that PdfReport fulfills; otherwise use a report renderer.

### Exercise 2 — Spotting Contract Violations

An interface contract states: "**findById(id)** returns **Optional.empty()** if not found; never returns null; every valid ID is looked up." A new implementation returns **null** when not found and rejects every ID starting with **X** even though those are valid IDs.

Identify:
- Which postcondition is violated?
- Which precondition is violated?
- Why can callers working properly with the supertype fail?
- Which tests should guard the shared contract?

*Hint:* Returning null weakens output guarantees; rejecting valid IDs strengthens preconditions. Tests should cover an existing ID, a missing ID, and an ID starting with X per the contract.

### Exercise 3 — Choosing an Extensible Design

An application has 3 customer tiers, 4 shipping fee types, and 2 notification methods. Someone proposes creating subclasses of **OrderProcessor** for every combination.

Calculate the theoretical number of combinations if axes are independent with no extra constraints. Then describe how composition can separate the varying axes. Where would you place validation if business rules forbid certain combinations?

*Hint:* There can be **3 × 4 × 2 = 24** combinations. Composition lets policies collaborate by role instead of creating a subclass per combination. If some combinations are invalid, enforce configuration validation and explicit business rules in a dedicated place.

### Exercise 4 — Reviewing a Base Class

You encounter **AbstractPaymentProcessor** with 25 **protected** methods, 15 mutable fields, and 12 subclasses. Reordering one method call in the superclass breaks three subclasses.

Write concrete review feedback regarding:
- Invariants and extension points to clarify.
- How to check whether subclasses depend on internal details.
- What parts can be extracted into collaborator objects.
- How to migrate incrementally without breaking payment behavior.

*Hint:* Start with contracts and tests before touching the inheritance tree. Identify dependencies stemming from mutable state and callback ordering; migrate in small steps, preserving compatibility at public boundaries.

## Key Takeaways

**Composition** assembles behavior through collaborator objects, allowing responsibilities to vary independently with explicit dependencies. **Inheritance** fits when a genuine subtype relationship exists and the superclass provides a stable shared contract or skeleton algorithm. Whether using **extends** or **implements**, an implementation can substitute for a supertype only when it **upholds the behavioral contract** for inputs, outputs, invariants, errors, and side effects. Choosing a sound structure means reducing unnecessary coupling, making behavior predictable to readers, and allowing one part of the system to change without breaking the rest.
