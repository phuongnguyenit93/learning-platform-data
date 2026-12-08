# API as a Communication Boundary Between Code Parts

> **Chapter:** API Contracts  
> **Module:** CODE_QUALITY_FUNDAMENTALS — Understanding the properties that determine whether source code is reliable, understandable, and easy to change.

When building an application, parts of the code must collaborate: the UI calls business logic, business logic needs pricing calculations, the storage component provides data, and sometimes another service handles payment. If every part directly knows each other's internal structure, a small change can trigger a cascade of unexpected edits.

An **API** (*Application Programming Interface*) is a **published communication boundary** between the provider of a capability and the consumer of that capability. An API defines how it is called, the data crossing the boundary, the results received, and the behaviors the consumer is entitled to rely on. The implementation behind the API can change, as long as the relevant commitments are preserved.

In this lesson, an API is not only REST or HTTP. A `public` method in Java, an `interface` between modules, a library, or an endpoint between services can all form an API. The common property is that **there is a caller and a communication contract**.

After this lesson, you will be able to:

- Identify where APIs lie in a Java system and distinguish public interfaces from implementation details.
- Describe an API contract through **inputs, outputs, exceptions, side effects, and usage constraints**.
- Organize dependencies so that API consumers do not need to know the provider's internal structure.
- Distinguish implementation changes from changes that can break the contract.
- Design tests that verify behavior at the boundary, including error cases.

## 1. An API Is a Boundary, Not Just a URL

Consider the Java call:

```java
long shippingFeeVnd = shippingFeeCalculator.calculateFeeVnd(
        subtotalAfterDiscountVnd,
        DeliveryMode.STANDARD);
```

The caller only needs to know:

1. There is a `calculateFeeVnd(...)` operation to calculate the shipping fee.
2. The inputs consist of the subtotal after discount, in VND, and the delivery mode.
3. The returned result is the fee in VND.
4. Which inputs are valid, when exceptions occur, and whether the calculation has side effects.

The caller **does not need to know** whether the provider computes this using `if`, `switch`, a policy table, or another object. If the calculation method changes while preserving the contract, the caller can continue working without modification.

Common types of boundaries:

| API Form | Provider | Consumer | Communication Form |
| --- | --- | --- | --- |
| **In-class API** | Java object | Another method | Methods, parameters, return types, exceptions |
| **Module/library API** | Java module or library | Another module/library | Published types, classes, and methods |
| **Cross-layer API** | Business or persistence component | Component in another layer | Interfaces, service classes, DTOs, behavioral contracts |
| **Network API** | HTTP/gRPC service or external system | Client from another process | Paths/operations, payload data, error codes, versions |
| **Event API** | Event producer | Event consumer | Event names, schemas, timing and delivery semantics |

These forms differ in technology, yet all require **a boundary with stable semantics**. For instance, a synchronous Java method call does not face network timeouts like HTTP; a network API also needs to describe retryability and indeterminate states when connections fail.

### API and Implementation Details

Example:

```java
public interface CustomerLookup {
    CustomerView findById(String customerId);
}
```

The contract is published through the name, data types, documentation, and behavior of `findById`. Internally, it might use SQL, a cache, or another service. Table schemas, query statements, and caching algorithms are **implementation details** if they are not part of the commitments made to the caller.

That does not mean simply writing an `interface` gives you a good boundary. If `CustomerView` contains ORM entities, or the method forces the caller to understand internal transaction state, the API still leaks implementation details.

## 2. What Does an API Contract Include?

A method signature conveys part of the **shape** of communication. The correctness of API consumers also depends on **semantics** that the signature cannot fully express.

| Contract Part | Question to Answer | Example |
| --- | --- | --- |
| **Purpose** | What is this capability for? | Calculate the shipping fee for the current quote |
| **Inputs** | Types, units, valid ranges, and interpretation? | `subtotalAfterDiscountVnd >= 0`; `mode` non-`null` |
| **Outputs** | What does the value mean, and in what unit? | Non-negative shipping fee, in VND |
| **Missing data cases** | What do `null`, an empty list, or `Optional.empty()` represent? | Is customer not found a valid result or an error? |
| **Exceptions/failures** | Which errors are reported and when? | Negative input is rejected; external dependency unavailable |
| **Side effects** | What data writes, events, or state changes occur? | Queries do not mutate data; placing an order may create records |
| **Ordering, repeatability** | What is the impact of calling twice or concurrently? | Creating a payment requires a duplicate-prevention policy |
| **Usage constraints** | Access permissions, lifetime, versions, call limits? | Only authorized users can view the order |

Promises about **observable behavior** are just as important as data types. For example, changing a method from returning an empty list when nothing is found to throwing an exception can break callers, even though the name and parameters remain unchanged.

### Preconditions and Postconditions

For the fee calculation function:

```text
Preconditions:
    subtotalAfterDiscountVnd >= 0
    mode belongs to supported delivery modes and is not null

On normal return:
    feeVnd >= 0
    feeVnd matches the policy for mode and input amount

On invalid input:
    API reports an error according to the contract

Side effects:
    does not mutate state and does not call external services
```

A complete contract must answer the question **"what can the caller trust after the call?"**. Without knowing the answer, callers often have to read internal code to guess; at that point, the boundary fails to protect independence.

## 3. Java Example: A Shipping Fee Calculation Boundary

Suppose both the quotation system and the order preview system need shipping fees under **the same illustrative policy**:

- The subtotal after discount `subtotalAfterDiscountVnd` is a non-negative integer in VND.
- Standard delivery costs **30,000 VND**, but is free if the subtotal reaches **500,000 VND**.
- Express delivery costs **50,000 VND**, with no standard free-shipping threshold.
- The fee calculation function does not write data or perform I/O.

These are purely hypothetical rules to explain API design; a real product may involve regional conditions, taxes, and other fees.

### 3.1. Publishing Data Types and Contract

For example, place the two declarations below in their respective Java files:

```java
// DeliveryMode.java
public enum DeliveryMode {
    STANDARD,
    EXPRESS
}
```

```java
// ShippingFeeCalculator.java
public interface ShippingFeeCalculator {
    /**
     * Returns the shipping fee in VND according to the current policy.
     *
     * @param subtotalAfterDiscountVnd subtotal after discount, non-negative
     * @param mode delivery mode, must not be null
     * @return non-negative shipping fee, in VND
     * @throws IllegalArgumentException if subtotal is negative or mode is unsupported
     * @throws NullPointerException if mode is null
     *
     * Does not persist state or perform I/O.
     */
    long calculateFeeVnd(
            long subtotalAfterDiscountVnd,
            DeliveryMode mode);
}
```

The two names `subtotalAfterDiscountVnd` and `calculateFeeVnd` clarify the **semantics of the monetary amount**, not just the `long` type. The documentation specifies invalid inputs and side effects. The caller does not need to care how the fee is selected.

### 3.2. Hiding the Algorithm Behind the Contract

```java
// DefaultShippingFeeCalculator.java
import java.util.Objects;

public final class DefaultShippingFeeCalculator
        implements ShippingFeeCalculator {

    private static final long STANDARD_FEE_VND = 30_000L;
    private static final long EXPRESS_FEE_VND = 50_000L;
    private static final long FREE_STANDARD_THRESHOLD_VND = 500_000L;

    @Override
    public long calculateFeeVnd(
            long subtotalAfterDiscountVnd,
            DeliveryMode mode) {

        if (subtotalAfterDiscountVnd < 0L) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        Objects.requireNonNull(mode, "mode");

        switch (mode) {
            case EXPRESS:
                return EXPRESS_FEE_VND;
            case STANDARD:
                return subtotalAfterDiscountVnd >= FREE_STANDARD_THRESHOLD_VND
                        ? 0L
                        : STANDARD_FEE_VND;
            default:
                throw new IllegalArgumentException("Unsupported delivery mode");
        }
    }
}
```

`DefaultShippingFeeCalculator` holds the constants and fee calculation decisions. If the calculation algorithm needs to change later, it can be done inside this class or replaced with another implementation **while keeping the published input, output, and error contract**.

Do not confuse "hiding details" with "concealing important rules." Business conditions must have clear ownership, be tested, and have corresponding documentation. The API simply saves callers from having to re-implement the rules themselves.

### 3.3. The API Consumer Does Not Need to Know Underlying Details

```java
// CheckoutTotalsService.java
import java.util.Objects;

public final class CheckoutTotalsService {
    private final ShippingFeeCalculator shippingFeeCalculator;

    public CheckoutTotalsService(ShippingFeeCalculator shippingFeeCalculator) {
        this.shippingFeeCalculator =
                Objects.requireNonNull(shippingFeeCalculator, "shippingFeeCalculator");
    }

    public long calculateTotalVnd(
            long subtotalVnd,
            long discountVnd,
            DeliveryMode mode) {

        if (subtotalVnd < 0L || discountVnd < 0L
                || discountVnd > subtotalVnd) {
            throw new IllegalArgumentException("Invalid subtotal or discount");
        }
        Objects.requireNonNull(mode, "mode");

        long subtotalAfterDiscountVnd = subtotalVnd - discountVnd;
        long shippingFeeVnd = shippingFeeCalculator.calculateFeeVnd(
                subtotalAfterDiscountVnd, mode);

        if (shippingFeeVnd < 0L) {
            throw new IllegalStateException("Shipping fee contract was violated");
        }
        return Math.addExact(subtotalAfterDiscountVnd, shippingFeeVnd);
    }
}
```

In this version, `CheckoutTotalsService` knows the **fee calculation contract** and the data it needs to pass. It does not import fee constants, does not check the free-shipping threshold itself, and does not need to know the policy is implemented with a `switch`.

Each component retains its own responsibility:

| Component | What It Knows and Decides | What It Does Not Need to Know |
| --- | --- | --- |
| `CheckoutTotalsService` | Validate subtotal, compute after-discount amount, add fee to total | How the fee for each delivery mode is chosen |
| `ShippingFeeCalculator` | Fee calculation contract for consumers | How checkout will display the result |
| `DefaultShippingFeeCalculator` | How the current fee policy is executed | Which database table stores order data |

`Math.addExact(...)` is used to detect integer overflow instead of silently returning an incorrect value. This is part of the total-amount contract that callers of the checkout service need to know if they want to handle out-of-range cases.

### 3.4. Looking at Dependency Direction

```mermaid
flowchart LR
    A["CheckoutTotalsService"] --> C["ShippingFeeCalculator: contract"]
    B["DefaultShippingFeeCalculator"] -. "implements" .-> C
    D["BackofficePreviewService"] --> C
```

Two consumers can depend on **a shared contract**. The provider component implements that contract. This reduces the need for both places to know the rules or technical details themselves.

However, adding an `interface` **does not automatically improve structure**. If there is only one small implementation, used in one place, and there is no boundary that needs stabilizing, calling a concrete class with a clear API directly can be simpler. Introduce an interface when it represents a **meaningful boundary and dependency relationship**, rather than just to increase the file count.

## 4. Good Boundaries Control Change Propagation

Suppose the standard fee policy changes the threshold from **500,000** to **600,000 VND**. If checkout calculates the fee itself, the preview screen calculates it too, and reports have their own logic, changing it requires finding and editing every copy. When the policy is centralized behind an appropriate API, consumers continue calling the same method, while the fee logic is updated by the component owning the policy.

However, **not every change leaves callers unaffected**. We must distinguish:

| Change | Implementation-Only? | What Needs Checking |
| --- | --- | --- |
| Switching from `if` to `switch` while keeping the result | Yes | Edge cases, exceptions, and side effects remain identical |
| Optimizing the fee algorithm, preserving semantics | Yes | Results for the same inputs and bounds are preserved |
| Changing the fee threshold per business requirements | Signature unchanged, **semantics changed** | Do consumers need to know the new policy, and how should historical data be kept? |
| Adding `SAME_DAY` to `DeliveryMode` | Can affect multiple parties | How do all implementations, `switch` statements, clients, and tests handle the new value? |
| Changing unit from VND to another minor unit | Usually a contract change | Names, data, communication, and money-handling sites need updating |
| Changing `null` from "not found" to throwing an exception | Behavioral contract change | How are callers currently handling `null` and exceptions? |
| Adding a data-write call to a previously pure function | Side-effect change | Is it still safe for callers to invoke multiple times or retry? |

Key takeaway: **keeping the signature does not mean keeping the contract**. An API can be syntactically compatible while changing semantics. Stability must be evaluated based on what consumers actually rely on.

### Avoiding APIs That "Leak" Internals

A design prone to creating tight coupling:

```java
// Example not to publish to all consumers:
public HibernateEntity findCustomerEntityById(long id);
```

If consumers rely on ORM proxies, sessions, or table structures, changing the storage approach can break many places. Depending on the system, a result object containing only the needed data may be more suitable:

```java
public CustomerView findCustomerById(long customerId);
```

`CustomerView` should expose the required fields and invariants, along with contracts on mutability, "not found" state, and query errors. This is a conceptual example; choosing a DTO does not mean copying every field from the internal entity.

## 5. Failure Contracts Are Also Part of an API

An API can return the right result on the success path while making the system unreliable due to ambiguous error reporting. Example:

```java
List<OrderView> listOrders(String customerId);
```

At minimum, distinguish:

- Query succeeded and **there are no orders**: can return an empty list.
- Query failed because the data source is unavailable: report an error, do not silently return `List.of()`.
- `customerId` is invalid: handle according to the published preconditions.

If the service swallows a connection error and returns an empty list, the caller will mistake "cannot retrieve orders" for "has no orders." That is a **violation of the output contract**, even when the method still returns the right `List<OrderView>` type.

### APIs With Side Effects Need Stronger Contracts

For APIs like `reserveInventory(orderId)`, `chargePayment(request)`, or `publishEvent(...)`, clarify:

1. When is the operation considered successful?
2. On failure, is state partially mutated?
3. Is it safe to resend the same request? Is an idempotency key required?
4. On timeout or connection loss, does the caller know the outcome for sure, or must it query/reconcile?
5. How does the caller determine which errors are retryable and which must stop?

Not receiving a payment response **does not prove money was not charged**. If an API only returns `true/false` without being able to represent an indeterminate state, the caller may misbehave and create duplicate transactions. The contract of a remote operation must match real delivery capabilities and confirmation mechanisms.

Consistency in exception types, error codes, or result statuses helps callers choose safe reactions. However, **error rules must reflect reality**, not merely make responses look neat or easy to handle with a default branch.

## 6. From Java APIs to HTTP APIs: Boundaries Still Need Semantics

When two pieces of code live in different processes, the API boundary typically includes protocol, payload data, security, timeouts, and error reporting.

Suppose the quotation capability is exposed over HTTP:

```http
POST /v1/shipping/quote HTTP/1.1
Content-Type: application/json

{
  "subtotalAfterDiscountVnd": 500000,
  "deliveryMode": "STANDARD"
}
```

A hypothetical successful response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "shippingFeeVnd": 0,
  "currency": "VND"
}
```

If input is invalid, `400 Bad Request` can be returned with a consistent business error code. If a required dependency is temporarily unavailable, `503 Service Unavailable` can be returned depending on the service's contract. Do not return `200 OK` with a fee of 0 just because the system could not calculate the fee.

This is an **HTTP contract example**, not a concrete requirement of any real application. Access permissions, payload limits, request deadlines, sensitive data, retryability, and protocol versioning also need to be specified. Even if JSON has the same fields as Java parameters, crossing the network introduces new risks such as timeouts, mismatched client versions, and serialization errors.

### API Boundary and Trust Boundary Are Related but Different

A Java `interface` helps decouple dependency structure; it **does not automatically protect** against external data. At the HTTP boundary, the system must authenticate and authorize, validate input data, apply appropriate limits, and not trust self-declared client fields when they can be forged.

For example, a request carrying `customerId` does not prove by itself that the sender has permission to view that customer's orders. Access permissions must be verified at the responsible boundary, based on trusted identity information and system rules.

## 7. API Design: Expose Enough, Avoid Unnecessary Constraints

A useful API needs to give **enough information to consumers**, without committing to details consumers do not need.

| Design Decision | API Is Easier to Use When... | Signs to Revisit |
| --- | --- | --- |
| **Names** | Reflect intent and units: `calculateFeeVnd` | Vague `process()`, `handle()`, `getData()` |
| **Parameters** | Represent the value domain accurately, clear constraints | Many ambiguous `boolean` flags, same-typed parameters easy to swap |
| **Return type** | Distinguishes meaningful outcomes | `null`, `false`, `0` used for both valid results and errors |
| **Side effects** | Explicitly state what state is mutated | Function name suggests read-only yet writes data |
| **Exceptions** | Clear rules and preserve necessary root causes | Catching all errors and returning a default result |
| **Mutability** | Expose only what callers truly need to rely on | Leaking ORM entities, transactions, or internal structures |
| **API size** | Provides operations aligned with component responsibility | "God interface" with dozens of unrelated methods |

### Do Not Create an "Interface for Everything"

For example, a one-line internal method called from only one place can be simpler as a method on a concrete class. Adding interfaces, factories, and multiple wrapper layers without creating a meaningful contract boundary only increases the number of places readers must inspect.

Similarly, an overly generic API:

```java
Object execute(String operation, Object[] args);
```

makes it hard for callers to know the allowed data types, errors, and results. It forfeits many benefits of Java's type system. A specialized API with meaningful names and types is usually easier to read, test, and change.

### Boundaries by Responsibility

Do not put every cart, customer, payment, and inventory operation into one interface just because they are all used by `CheckoutService`. Those operations have different owners, failure contracts, and rates of change. Clear boundaries help maintainers know which component has the authority to decide rules.

## 8. Testing the Contract on Both Provider and Consumer Sides

An API with a clear interface still needs **evidence** that the real implementation and call sites honor the contract.

### 8.1. Testing the Fee Calculation Implementation

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class DefaultShippingFeeCalculatorTest {
    private final ShippingFeeCalculator calculator =
            new DefaultShippingFeeCalculator();

    @Test
    void standardFeeAppliesJustBelowThreshold() {
        assertEquals(30_000L, calculator.calculateFeeVnd(
                499_999L, DeliveryMode.STANDARD));
    }

    @Test
    void standardShippingIsFreeAtThreshold() {
        assertEquals(0L, calculator.calculateFeeVnd(
                500_000L, DeliveryMode.STANDARD));
    }

    @Test
    void expressShippingHasItsOwnFee() {
        assertEquals(50_000L, calculator.calculateFeeVnd(
                600_000L, DeliveryMode.EXPRESS));
    }

    @Test
    void negativeAmountIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> calculator.calculateFeeVnd(
                        -1L, DeliveryMode.STANDARD));
    }
}
```

Expected values come from the **stated business rules**, not read back from the implementation class's own constants. If a test pulls `STANDARD_FEE_VND` from the code under test as its expected value, the same bug can exist on both sides without the test detecting it.

### 8.2. Testing the API Consumer

A correct fee calculator still cannot save a caller that mistakenly passes the **subtotal before discount**. We need to test the call at the boundary:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class CheckoutTotalsServiceTest {
    @Test
    void passesSubtotalAfterDiscountToShippingPolicy() {
        ShippingFeeCalculator feeCalculator = (subtotalVnd, mode) -> {
            assertEquals(500_000L, subtotalVnd);
            assertEquals(DeliveryMode.STANDARD, mode);
            return 30_000L;
        };
        CheckoutTotalsService checkout = new CheckoutTotalsService(feeCalculator);

        assertEquals(530_000L, checkout.calculateTotalVnd(
                600_000L, 100_000L, DeliveryMode.STANDARD));
    }

    @Test
    void rejectsInvalidDiscountBeforeCallingPolicy() {
        ShippingFeeCalculator mustNotBeCalled = (subtotalVnd, mode) -> {
            throw new AssertionError("Policy must not be called");
        };
        CheckoutTotalsService checkout =
                new CheckoutTotalsService(mustNotBeCalled);

        assertThrows(IllegalArgumentException.class,
                () -> checkout.calculateTotalVnd(
                        100_000L, 100_001L, DeliveryMode.STANDARD));
    }
}
```

In the first test, `30_000L` is a value deliberately returned by the **test double** to verify how the caller adds the fee. It is not the result the real policy would return at 500,000 VND; the real policy test in the previous section asserts the fee must be 0. The two tests verify **two different contracts**: one checks that the policy is implemented correctly, and the other checks that the caller passes and uses values from the API correctly.

When integrating the whole system, it is still necessary to test the real path to ensure the caller wires the default implementation properly and does not mix up policy versions.

### 8.3. Contract Tests Between Services

For HTTP APIs, contract tests can verify the same set of scenarios across the provider and relevant clients: request/response structure, status codes, errors, optional fields, and version compatibility rules.

For example, the provider publishes `shippingFeeVnd` as a non-negative integer, but a new client sends the string `"500000"` instead of the number `500000` in an input parameter. Without a conversion convention, the two sides are no longer following the same schema even though each side can pass its own unit tests.

Contract tests complement unit tests, but do not replace integration tests for infrastructure-dependent behavior, access permissions, or cross-service side effects.

## 9. API Compatibility and Versioning as Systems Evolve

An API can be used by multiple application versions, multiple modules, and clients that are not deployed simultaneously. When making changes, distinguish:

- **Source compatibility:** does consumer code still compile if rebuilt?
- **Binary compatibility:** can already-compiled code continue linking with the new library version?
- **Data/protocol compatibility:** are old messages and schemas still accepted?
- **Behavioral compatibility:** do old valid inputs still carry the committed meaning and results?

In Java, renaming or removing a `public` method, or changing parameter types or return types, can break call sites. Even a seemingly minor additive change to an `interface` can force existing implementing classes to update; using a `default method` can reduce some impact but does not by itself guarantee sound design or behavior.

In HTTP APIs, adding an optional field may be less risky than renaming a required field, but you must still check whether clients reject unknown fields, depend on data ordering, or rely on signature verification. Do not assume every "additive" change is safe.

### Old Policies and Historical Data

Suppose the free-shipping threshold changes by date. The fee calculation API **for new quotes** can use the current policy, while finalized invoices must preserve the **actual fee charged**. If historical reporting calls the new policy API to recalculate old fees, the results can be wrong even though the API is faithfully executing "calculate according to the current policy."

The contract should clearly separate timing and intent:

```text
calculateFeeForNewQuote(...)  -> uses the current policy
loadChargedShippingFee(...)   -> reads the fee recorded in the transaction
```

The names here only illustrate intent. In a real system, effective dates, policy versions, and transaction data must be specified concretely.

## 10. A Process for Designing Easy-to-Use Internal APIs

You can use a short checklist process before exposing a method to another module:

1. **Identify consumers:** who calls it, what are they trying to accomplish, and what data do they truly need to know?
2. **State the responsibility:** write one sentence expressing the capability the API owns; avoid bundling unrelated business logic.
3. **Describe the contract:** valid inputs, units, postconditions, empty results, exceptions, side effects, and repeatability requirements.
4. **Choose data types:** use names and types that convey meaning; avoid making callers guess what currency a `long` represents or what case a `boolean` indicates.
5. **Hide implementation details:** do not expose storage structures, sessions, or objects meaningful only within an internal layer if callers do not need them.
6. **Determine dependency direction:** place the contract where appropriate so consumers do not depend on implementation details.
7. **Test both sides:** the provider upholds the rules; the consumer passes data and handles results/errors properly.
8. **Plan for change:** know who manages versions, how new capabilities are added, and how to keep old data or clients working when needed.

In a small project, many of these steps may just be a few lines of Javadoc and a test suite. For network APIs or APIs used across multiple teams, they need to be recorded as traceable contracts and verified across parties.

## 11. Common Misconceptions

### "An API Is Only an HTTP Endpoint"

A Java interface, shared service class, or library with public methods also has a provider, consumers, and a contract. HTTP only adds network- and protocol-specific concerns.

### "Having an Interface Automatically Reduces Coupling"

If an interface exposes persistence entities, framework types, or too many unrelated operations, callers still know too much about the implementation side. Separating behind an interface name is not enough; **the contract's contents and dependency direction** determine boundary quality.

### "Keeping the Signature Preserves Compatibility"

Changing return values, exceptions, currency units, side-effect ordering, or `null` handling can break callers even when the signature is unchanged. Behavioral compatibility must be evaluated.

### "The More Generic the API, the More Reusable It Is"

An API with only `execute(Object)` or many control flags may look syntactically reusable, but it strips callers of type information and clear contracts. Good reuse starts from **a genuinely shared concept**.

### "Every API Needs Many Interface and Adapter Layers"

Class count does not measure design quality. A `public` method with a clear name and contract in a small class can be plenty good enough. Add indirection layers only when they address a concrete need for change, testing, or separation of responsibility.

### "Returning Default Values Saves Clients From Error Handling"

If the default value is also a valid result, it can mask failures. For example, returning `0` when the fee cannot be calculated makes checkout think the customer gets free shipping. An explicit error contract helps clients make safer decisions.

### "Testing the Shared API Is Enough; No Need to Test the Caller"

Callers can pass the wrong arguments, misinterpret units, or ignore errors. Both **providing the right behavior** and **using the behavior rightly** must be verified at boundaries with significant risk.

## 12. Checklist When Reviewing APIs Between Code Parts

| Question | Signs to Investigate |
| --- | --- |
| Can you state what capability the API provides in one sentence? | Vague names, multiple responsibilities |
| Do callers know the exact meaning and units of inputs? | Ambiguous `long`, `String`, `boolean` parameters |
| Do results distinguish success, missing data, and failure? | `null` or `0` carrying multiple meanings |
| Are exceptions and post-failure guarantees clear? | Callers must guess whether to retry/rollback |
| What side effects does the API have, and is retrying safe? | Hidden data writes or external service calls |
| Do published data types depend on internal ORM/frameworks? | Callers forced to know storage mechanics |
| Is the dependency direction appropriate? | Shared interface importing UI components upstream |
| Are there changes preserving syntactic compatibility but altering behavior? | Thresholds, units, `null` semantics, or exception types changed |
| Are there tests for both provider and consumer? | Testing only one class while skipping integration |
| Who owns the contract and manages versions? | Multiple places modifying policies or schemas independently |

## 13. Practice Exercise

A sales application has the following snippet in order creation:

```java
void checkout(Order order) {
    long shippingFee = shippingRepository.lookupFee(
            order.getZoneId(), order.getSubtotalVnd());
    if (shippingFee < 0) {
        shippingFee = 0;
    }
    order.setShippingFeeVnd(shippingFee);
    orderRepository.save(order);
}
```

Suppose `shippingRepository.lookupFee(...)` returns a non-negative fee on a successful lookup, but a legacy implementation uses `-1` to represent failure to connect to the pricing system. The code above is **turning failure into free shipping**. Furthermore, the name `getSubtotalVnd()` does not specify whether the subtotal is before or after discount.

Perform the following:

1. Identify the **two API boundaries** in the example: order creation with the fee calculation component, and order creation with the order persistence component. What must each boundary guarantee?
2. Design a signature for a `ShippingFeeCalculator` or `ShippingQuoteGateway` whose parameter names clearly express **subtotal after discount** and delivery mode.
3. Specify how to distinguish **an actual fee of 0**, **unsupported region**, **transient error**, and **indeterminate state** if a network call is involved.
4. Rewrite the checkout flow so it **does not save the order with a fee of 0 when a valid result has not been obtained**. State what state might have changed if saving the order fails.
5. Write three tests: a valid fee of 0, a valid fee greater than 0, and a pricing system failure. For the error branch, verify that save **is not called** if that is the contract you choose.
6. Suppose a few months later the fee calculation policy changes; distinguish which changes belong to implementation, which belong to the contract, and what data must be preserved so old invoices are not recalculated.

**Extension question:** If the fee service is extracted into an HTTP service, add the request/response contract, appropriate error codes, timeouts, and retry rules. Explain why the client must still validate received data and why "no fee" cannot be inferred from a connection error.

A good solution lets callers know **what to provide, what they can trust, and how to handle failures**, while allowing the fee component to change its implementation without leaking details into checkout.

## Key Takeaways

An API is a **communication boundary and behavioral contract** between code parts, not just a URL or method signature. A quality API helps callers understand inputs, outputs, exceptions, and side effects without depending on the underlying implementation. Design boundaries by responsibility, keep dependency directions clear, publish accurate semantics, and test both provider and consumer. When boundaries are stable and honest, parts of the system can be modified and verified with less ripple effect.
