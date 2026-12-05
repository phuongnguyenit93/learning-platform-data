# Dividing Modules by Changeability and Responsibility

When designing a Spring Modulith application, package layout is often the most visible decision, yet **the reasons components have to change** are one of the most important grounds for defining module boundaries. If every change to a promotion policy forces edits to inventory management code, or every change to a payment table schema forces edits to the ordering module, the application carries dependencies beyond what the business requires.

A good module concentrates components that **share accountability for one capability and tend to change for related reasons**, while offering contracts so the rest of the application does not need to know how it performs its work. This does not mean modules can never change together: a cross-cutting feature can still require several modules to coordinate. The goal is to **place decisions in the right homes**, avoiding cascading changes caused merely by leaked implementations or unclear data ownership.

This lesson belongs to the **Module Design** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. After discovering boundaries from responsibilities and changeability, we will map them to `@ApplicationModule`, `@NamedInterface`, and `allowedDependencies`, and verify them with `ApplicationModules.verify()`. Examples also connect `@ApplicationModuleTest`, event, database, and integration tests with CI quality gates to prevent invalid dependencies or regressions during development.

## 1. Learning Outcomes

After this lesson, you can:

1. Distinguish **co-changing for a single business reason** from **changing simultaneously because a workflow spans multiple modules**.
2. Identify boundaries via decision authority, invariants, owned data, lifecycles, and change frequency.
3. Build a **change-scenario matrix** to evaluate candidate modules before deciding package layout.
4. Recognize when to split, merge, or keep two modules collaborating across a contract.
5. Express boundaries in Spring Modulith using public APIs, named interfaces, and dependency rules.
6. Use architecture, module, data, and event tests to verify that the design continues to hold across changes.

## 2. What Does "Changeability" Mean?

In software design, a **reason to change** is a class of decisions that can originate from business rules, regulations, operations, or technology. Examples of change drivers:

- Marketing modifies campaign discount calculation.
- Warehouse operations change reservation rules, hold expiration, or concurrency handling.
- Order operations add cancellation conditions based on delivery status.
- Customer support updates notification email templates.
- Engineering swaps JPA for another persistence solution.

These drivers have different **decision makers**, **cadences**, and **blast radii**. If a `checkout` module holds all pricing, inventory, email sending, and payment logic merely because they participate in one "place order" use case, each isolated change touches an overly broad body of code.

### 2.1. Distinguishing Three Easily Confused Observations

| Observation | What may be inferred | What cannot yet be concluded |
| --- | --- | --- |
| Two classes always change together for one rule | May share a responsibility or invariant | Not necessarily one module; current APIs might just be too weak |
| Two modules appear together in one pull request | One change can affect multiple capabilities | Does not mean boundaries are wrong; the requirement may genuinely span modules |
| One module changes far more often than another | There is a volatile area worth isolating | Not automatically required to split every frequently edited class into a new module |

**Change coupling** is a useful signal, not the sole criterion. Editing two files in the same commit due to a bulk refactor, library upgrade, or code formatting says nothing about their business ownership. Conversely, two components may rarely change together historically yet still need to guard the same transactional invariant.

### 2.2. Two Design Questions to Answer

When considering splitting a set of classes, ask both:

1. **Do they change together because of one shared decision or rule?** If yes, keeping them close increases internal *cohesion*.
2. **Do external components need to change whenever that rule changes?** If not, boundaries and contracts should hide internal changes to reduce external *coupling*.

This principle parallels the *Single Responsibility Principle* at the architectural level: a module should own one **easily described business responsibility**, rather than an arbitrary list of technical tasks. Still, do not mechanically equate "one reason to change = one class/module"; one capability often encompasses several related rules and use cases.

## 3. Responsibility Matters More Than Class Count

Suppose an e-commerce system has these rules:

| Rule | Who holds decision authority? | Critical data | Operation to protect |
| --- | --- | --- | --- |
| Campaign discount rates | Pricing capability | Price tables, promotion policies | Generate quotes per valid policies |
| Never reserve beyond available stock | Inventory capability | Available stock, reservations | Concurrency-safe reserve/release |
| Delivered orders cannot be canceled like new orders | Ordering capability | Order status and history | Valid order state transitions |
| Duplicate payments must not charge twice | Payment capability | Transactions, capture/refund requests | Idempotent notification handling |
| Email content by customer segment | Notification capability | Notification templates, delivery status | Render and send notifications using right template |

Reliable boundaries generally align with **where decisions are protected**, not merely with database tables or technology types. For example, `Order`, `OrderLine`, and cancellation rules belong to `ordering`. Having ordering use a `PriceQuote` record does not mean `ordering` owns **promotion calculation rules**. It only owns **the locked-in order price** at confirmation time.

### 3.1. Invariants Are a Strong Signal for Boundaries

An *invariant* is a business condition that must hold true before and after permitted operations. For inventory, an invariant might be "never confirm reservations exceeding available quantity". If two modules directly update the `stock` table, invariant protection is split; dividing packages alone solves nothing.

A design with clear responsibilities allows:

- `ordering` to **request** reservation via a public contract;
- `inventory` to **decide** whether stock can be reserved;
- `inventory` to own transactions, concurrent updates, and reservations;
- `ordering` to record the outcome inside the order lifecycle it owns.

Separating responsibilities does not automatically guarantee cross-module transactions. If operations must be immediately consistent, choose suitable transaction and infrastructure mechanisms; if they span separate data stores or independent systems, intermediate states, compensation, or sagas may be required.

### 3.2. One Piece of Data Can Have Different Meanings

`price` in `pricing` may mean **current offered price**. `price` in `ordering` may mean **price locked on the order**. Both values share the `BigDecimal` type, yet have distinct lifecycles and reasons to change. When catalog prices change tomorrow, an order confirmed today normally does not change retroactively.

This illustrates semantic distinction: not everything touching the same field name belongs in the same module. A module may retain a snapshot of information from another module if it owns that snapshot's usage and lifecycle.

## 4. Case Study: An E-Commerce Site with Multiple Rates of Change

Suppose an application starts with only `checkout`:

```text
com.example.shop/
├── ShopApplication.java
└── checkout/
    ├── CheckoutController.java
    ├── CheckoutService.java
    ├── PricingCalculator.java
    ├── PromotionRules.java
    ├── StockRepository.java
    ├── OrderRepository.java
    ├── EmailTemplateRenderer.java
    └── PaymentGatewayAdapter.java
```

A single order flows through all of these components. Yet their reasons to change differ:

- Discount campaigns change weekly, affecting mainly pricing policies.
- Anti-overselling algorithms evolve as traffic grows, falling under warehouse expertise.
- Order cancellation rules are adjusted by order operations.
- Email content and delivery channels may change monthly for customer care.
- Payment gateways can swap adapters without altering order-creation decisions.

Grouping everything into `checkout` makes it hard to tell who protects which rule; every team must understand a huge swath of the app before editing. A candidate design splits into `ordering`, `pricing`, `inventory`, `payment`, and `notification`. That remains a **boundary hypothesis**: verify data, invariants, and coordination needs before creating packages.

### 4.1. Change-Scenario Matrix

Build a table before coding. Legend: **S** = primary module changing logic; **C** = may need coordination due to contract or shared flow change; **–** = normally unaffected.

| Scenario | `ordering` | `pricing` | `inventory` | `payment` | `notification` |
| --- | :---: | :---: | :---: | :---: | :---: |
| Add a campaign discount formula | – | **S** | – | – | – |
| Change row-locking strategy during reservation | – | – | **S** | – | – |
| Change order cancellation conditions | **S** | – | C | C | C |
| Update confirmation email template | – | – | – | – | **S** |
| Switch payment processing provider | – | – | – | **S** | – |
| Add a new payment method shown at checkout | C | – | – | **S** | C |
| Change data required when confirming an order | **S** | C | C | C | C |

**The table is a hypothesis**, not measured telemetry or an absolute standard. For example, tax law changes can genuinely impact both `pricing` and `payment` because both must comply. No package layout eliminates every cross-module change.

### 4.2. Using the Matrix to Decide

If modifying a promotion formula edits **only** `pricing` internals while other modules continue calling a stable quote contract, the `pricing` boundary proves valuable. If changing a promotion formula forces `ordering` to read `promotion_rule_id`, `discount_table`, and recompute totals itself, pricing details have leaked.

Similarly, if `notification` changes templates and `ordering` must recompile HTML, two responsibilities are mixed. `ordering` can emit `OrderPlaced` with necessary facts; `notification` decides which template and channel to use.

### 4.3. Desired Dependency Graph

```mermaid
flowchart LR
    O["ordering"] -->|"quote(...)"| P["pricing::quotes"]
    O -->|"reserve(...)"| I["inventory::reservations"]
    N["notification"] -->|"references OrderPlaced"| E["ordering::events"]
    M["payment"] -->|"references OrderPlaced"| E
```

This is a **module/API-level source-code reference graph**. At runtime, `OrderPlaced` is emitted by `ordering` and delivered to consumers, whereas listener code in `notification` and `payment` depends on the **public event type** defined by `ordering`. Avoid having `ordering` import internal implementation classes of `notification` or `payment`, as that can introduce unnecessary dependency cycles.

## 5. Split or Merge? A Practical Decision Table

Not every feature changing on a different day deserves its own module. Splitting modules increases the number of contracts, integration tests, and communication-error handling. Conversely, merging too many responsibilities causes small changes to ripple widely.

| Question | Signals favoring **split** | Signals favoring **merge / keep together** |
| --- | --- | --- |
| Do rules share one owner? | Distinct decision makers, independent change drivers | One shared rule set and one accountable owner |
| Does data share one lifecycle? | Stored and updated independently | One aggregate/invariant must be protected together |
| Do policy edits require consumer edits? | Consumers stay stable behind a small contract | Splitting only creates pointless pass-through wrappers |
| What is the communication between them? | Clear business commands, queries, or events | Constant sharing of internal objects, step-by-step coupling |
| Must transactions be atomic? | Clear consistency contracts/mechanisms possible | Most actions must preserve one shared invariant in a single unit |
| How independent is testing? | Clear isolated business tests and integration tests | Both parts always require each other's full internal state |
| Long-term cost of change? | Substantially reduces cascading dependencies | Adds multiple APIs without simplifying business logic |

### 5.1. Example Favoring Merge

Suppose a team creates two modules `order_status` and `order_cancellation`, yet every cancellation must inspect and update the same `Order` state, and `order_status` must know all cancellation rules. Both modules keep importing each other with no single owner of the state machine. This signals reviewing whether to **merge them into `ordering`**, keeping two internal services rather than two peer application modules.

### 5.2. Example Favoring Split

Suppose `ordering` holds discount formulas, campaign tables, and voucher rules, while the pricing policy team changes independently and another app also needs price quotes. A `pricing` module with a `PricingQuotes.quote(...)` contract prevents `ordering` from changing for every promotion algorithm. `pricing` owns pricing rules, while `ordering` owns the final locked-in price on the order.

### 5.3. Example Favoring Waiting for Stronger Evidence

A small system has three simple promotion rules, all maintained by the same ordering team. Splitting out `pricing` early may yield little clear benefit. For now, organize `ordering.internal.pricing` to keep the logic clean internally; once a distinct lifecycle, owner, or consumer emerges, split it into an independent module based on evidence.

**Class count and file length are not decisive criteria.** A module with 100 classes serving one capability can make more sense than five tiny modules merely forwarding calls to each other.

## 6. Using Real Evidence to Test Boundary Hypotheses

Code change history and conversations with domain experts complement design diagrams.

### 6.1. Reading Co-Change History Properly

For recent change requests, note:

1. **Reason for change:** price campaign, return policy, concurrency bug, library upgrade, or formatting?
2. **Modified classes:** which module are they in, which behavior do they serve?
3. **Why did they change together:** genuinely one shared rule, or an API leaking entities and implementation details?
4. **With a good contract:** would that change have touched only one module?

You can measure how often changes touch two class groups together to spot unusual coupling. Before drawing conclusions, **filter out mechanical commits** like reformatting, project-wide renames, framework bumps, or generated code edits. High co-change is a **starting point for investigation**, not proof that two groups belong in the same module.

### 6.2. Talking to Rule Owners

Git history does not capture every business driver. Ask policy owners:

- Who approves changes to discount tiers or refund conditions?
- Which team is accountable when an invariant breaks?
- Which changes must ship together due to a true business commitment?
- Are there rules sharing the same name with different meanings in two contexts?

A useful output is a reviewable **responsibility map**. Packages are created after the team agrees on ownership, rather than using package names to implicitly decide ownership.

## 7. Mapping to Spring Modulith Packages

Under standard module detection, **direct** sub-packages under the package containing `@SpringBootApplication` become application modules. Once capabilities are delineated, structure the source code as follows:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── ordering/                           # application module
│   ├── package-info.java
│   ├── OrderingOperations.java         # default API in root package
│   ├── PlaceOrder.java
│   ├── events/
│   │   ├── package-info.java          # @NamedInterface("events")
│   │   └── OrderPlaced.java
│   └── internal/
│       ├── PlaceOrderService.java
│       ├── Order.java
│       └── OrderRepository.java
├── pricing/
│   ├── package-info.java
│   ├── quotes/
│   │   ├── package-info.java          # @NamedInterface("quotes")
│   │   ├── PricingQuotes.java
│   │   ├── QuoteRequest.java
│   │   └── PriceQuote.java
│   └── internal/
│       ├── PromotionPolicy.java
│       ├── QuoteService.java
│       └── PriceRepository.java
├── inventory/
│   ├── package-info.java
│   ├── reservations/
│   │   ├── package-info.java          # @NamedInterface("reservations")
│   │   ├── InventoryReservations.java
│   │   ├── ReserveStock.java
│   │   └── ReservationReceipt.java
│   └── internal/
│       ├── StockReservationService.java
│       └── StockRepository.java
├── payment/
│   ├── package-info.java
│   └── internal/
│       └── OrderPlacedListener.java
└── notification/
    ├── package-info.java
    └── internal/
        ├── OrderPlacedListener.java
        └── EmailTemplateRenderer.java
```

`internal` directories can be further organized into `application`, `domain`, `persistence`, and `adapter` depending on complexity. Those directories are **technical packages inside a module**, not reasons to create application modules named `repository`, `service`, or `controller`.

### 7.1. Which APIs Should Be Exposed?

| Module | Expose | Keep internal |
| --- | --- | --- |
| `pricing` | `pricing::quotes`: quote request and result | Promotion formulas, price tables, caches, rounding algorithms |
| `inventory` | `inventory::reservations`: reservation command and receipt | Locks, transactions, stock tables, repositories |
| `ordering` | Order-creation API in root package, `ordering::events` | State machine, entities, persistence, use-case orchestration |
| `payment` | Contracts needed for payment (if sync consumers exist) | Payment gateway, capture status, idempotency |
| `notification` | May need no sync API; listens to events | Templates, email providers, delivery retries |

A module **is not required to have a facade or synchronous API** if it only reacts to public events from other modules. What matters is avoiding accidental leaks of internals.

## 8. Declaring Stable Contracts at Boundaries

### 8.1. Quoting from the `pricing` Module

In `pricing/quotes/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("quotes")
package com.example.shop.pricing.quotes;
```

Contract definition:

```java
// pricing/quotes/QuoteRequest.java
package com.example.shop.pricing.quotes;

public record QuoteRequest(String sku, int quantity) {
    public QuoteRequest {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid quote request");
        }
    }
}
```

```java
// pricing/quotes/PriceQuote.java
package com.example.shop.pricing.quotes;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Currency;

public record PriceQuote(
    BigDecimal total,
    Currency currency,
    Instant validUntil
) {}
```

```java
// pricing/quotes/PricingQuotes.java
package com.example.shop.pricing.quotes;

public interface PricingQuotes {
    PriceQuote quote(QuoteRequest request);
}
```

This is an illustrative API. In a real project, clearly define **currency units**, **rounding rules**, **discount eligibility**, quote expiration, and handling when prices change before order confirmation. If quotes depend on customer tier or tax region, `QuoteRequest` must carry the needed context without exposing internal persistence models.

Thanks to a stable contract, `pricing.internal.PromotionPolicy` can swap algorithms without `ordering` importing promotion policies or campaign tables directly.

### 8.2. Reserving Stock Through the `inventory` Module

In `inventory/reservations/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("reservations")
package com.example.shop.inventory.reservations;
```

```java
// inventory/reservations/ReserveStock.java
package com.example.shop.inventory.reservations;

public record ReserveStock(String sku, int quantity) {
    public ReserveStock {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid stock reservation request");
        }
    }
}
```

```java
// inventory/reservations/ReservationReceipt.java
package com.example.shop.inventory.reservations;

import java.util.UUID;

public record ReservationReceipt(UUID reservationId) {}
```

```java
// inventory/reservations/InventoryReservations.java
package com.example.shop.inventory.reservations;

public interface InventoryReservations {
    ReservationReceipt reserve(ReserveStock command);
}
```

`inventory.internal.StockReservationService` implements the interface and is accountable for preventing over-reservation. Outsiders do not need to know whether it uses JPA, conditional SQL updates, or locks; that is the region that changes for `inventory`'s operational needs.

A production contract must define "insufficient stock" errors, repeated-call behavior, hold duration, release cases, and the meaning of `reservationId`. Never assume returning a `UUID` makes an operation idempotent automatically.

### 8.3. Specifying Exact Dependency Directions

In `ordering/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "pricing::quotes",
        "inventory::reservations"
    }
)
package com.example.shop.ordering;
```

With these two published named interfaces, `ordering` only has reason to reference the quoting and reservation contracts in this example. It must not import `pricing.internal.PromotionPolicy` or `inventory.internal.StockRepository`.

For `payment` and `notification` to receive `OrderPlaced`, expose the package:

```java
// ordering/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.ordering.events;
```

```java
// ordering/events/OrderPlaced.java
package com.example.shop.ordering.events;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
```

And in `notification/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "ordering::events"
)
package com.example.shop.notification;
```

`payment` can declare a similar dependency if it only needs events, or include another published interface if synchronous payment use cases exist. Inspect **all actual dependencies** before locking the list; an overly narrow `allowedDependencies` that misses a real need will trigger architecture test failures that require analysis.

### 8.4. `ordering` Orchestrates Without Owning Every Policy

The following sketch shows `ordering` calling contracts while owning the order-creation decision:

```java
package com.example.shop.ordering.internal;

import com.example.shop.inventory.reservations.InventoryReservations;
import com.example.shop.inventory.reservations.ReserveStock;
import com.example.shop.pricing.quotes.PricingQuotes;
import com.example.shop.pricing.quotes.QuoteRequest;
import org.springframework.stereotype.Service;

@Service
class PlaceOrderService {

    private final PricingQuotes pricing;
    private final InventoryReservations inventory;

    PlaceOrderService(PricingQuotes pricing, InventoryReservations inventory) {
        this.pricing = pricing;
        this.inventory = inventory;
    }

    void place(String sku, int quantity) {
        var quote = pricing.quote(new QuoteRequest(sku, quantity));
        var receipt = inventory.reserve(new ReserveStock(sku, quantity));

        // ordering saves the order with the locked-in price and reservationId.
        // Confirm only when the use case's transactional conditions are met.
        // Saving the order / publishing OrderPlaced is implemented inside ordering.
    }
}
```

This is a **dependency-direction sketch**, not a runnable use case: order persistence, quote-expiration checks, transactions, and error handling still need implementation. In multi-datasource or distributed environments, reserving stock and saving orders may require intermediate states or compensation; do not assume two synchronous calls automatically provide atomicity. The unused variables in the short snippet highlight **the types returned**; production code must use `quote` and `receipt` to persist state per contract.

## 9. Evaluating Boundaries with Change Scenarios

After splitting packages, a practical check is to **simulate changes** instead of staring only at the folder tree.

### Scenario A — New Weekday-Based Promotion

The business team wants promotions active on weekends. If only `pricing.internal.PromotionPolicy` and pricing tests change while `PricingQuotes.quote(...)` still returns a valid `PriceQuote`, the `pricing` boundary is isolating change effectively. If `ordering` is forced to understand `weekday_rule_id` and compute discounts itself, move that decision back to the owning module.

### Scenario B — Higher Reservation Concurrency Load

To prevent stock contention, the team switches updates to conditional SQL or different versioning/locking. If `InventoryReservations.reserve(...)` keeps its semantics and `ordering` imports no internal repositories or transaction helpers, the edit stays inside `inventory` and its data integration tests. If `ordering` performs `findStock → subtract → save` itself, the boundary is already broken.

### Scenario C — Updating Confirmation Email Template

The team swaps templates and email providers. If `notification` consumes a stable business event and chooses the template, `ordering` knows nothing about the change. If `ordering` builds HTML and invokes the email SDK directly, review module responsibilities.

### Scenario D — Changing Order Cancellation Rules

This change belongs to `ordering`, yet may **genuinely require coordination** with `inventory` to release stock and `payment` to refund. A change spanning multiple modules does not automatically prove the design is flawed. Distinguish **changing cancellation policy** from **changing stock-release or refund algorithms**: each part keeps its own owner, communicating through commands/events and clear state flows.

### Scenario E — A Real Contract Change

If business rules require signed quotes, strict validity windows, and validation at order confirmation, both `PriceQuote` and `ordering` may have to change together. This is **an intentional cross-module contract change**, requiring versioning/consumer tests and a rollout plan. Modularity aims to make change costs **visible and manageable**, not to promise zero coordinated changes.

## 10. Architectural Verification with `ApplicationModules`

Spring Modulith provides the application module model and boundary verification:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void modulesRespectDeclaredBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

With closed (`CLOSED`) modules and the declarations above, `verify()` checks typical architectural violations such as:

- Cyclic dependencies between application modules.
- References into unpublished internals of another module.
- Dependencies outside `allowedDependencies` when a source module declares explicit restrictions.

For example:

```java
// Invalid: ordering knows pricing's implementation detail.
import com.example.shop.pricing.internal.PromotionPolicy;

// Valid at boundary: ordering uses the published contract.
import com.example.shop.pricing.quotes.PricingQuotes;
```

To reproduce the failure in an architecture test, create a **real reference** to `PromotionPolicy` in a field, constructor, or method rather than only an unused import. Java may compile a `public` internal class, yet Spring Modulith treats it as crossing a closed module boundary. To fix it, move the needed behavior into the public contract or revisit ownership; never expose the entire `internal` package merely to turn tests green.

### 10.1. Limitations of `verify()`

`ApplicationModules.verify()` **cannot answer on its own** whether two modules should be merged or split based on reasons to change. An acyclic dependency graph can still contain an unowned `common` module or a `checkout` module hoarding too many policies.

Determining **decision owners**, **data**, **invariants**, **contract semantics**, and **independent changeability** still requires business analysis and review. `verify()` also does not prove prices are calculated accurately, concurrent orders never over-reserve, events are delivered exactly once, or cross-system transactions are atomic.

### 10.2. From Design Rules to Quality Gates

An architecture test is valuable because it turns the decision "`ordering` must not know `pricing.internal`" into something re-runnable on every change. Meanwhile, the decision "`pricing` owns promotion policies" still needs documentation and human review. Both layers of control complement each other.

## 11. Testing Independent Changes via `@ApplicationModuleTest`

Sensible boundaries make it possible to test each capability within an appropriate context scope.

### 11.1. Testing the Pricing Module

Example contract test from `pricing`'s perspective:

```java
// src/test/java/com/example/shop/pricing/PricingModuleTests.java
package com.example.shop.pricing;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.pricing.quotes.PriceQuote;
import com.example.shop.pricing.quotes.PricingQuotes;
import com.example.shop.pricing.quotes.QuoteRequest;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class PricingModuleTests {

    @Autowired PricingQuotes quotes;

    @Test
    void quoteIsPositiveForASaleableItem() {
        // Fixture must have SKU-42 along with defined pricing policy.
        PriceQuote result = quotes.quote(new QuoteRequest("SKU-42", 2));
        assertThat(result.total()).isPositive();
        assertThat(result.currency()).isNotNull();
    }
}
```

This test is only a **skeleton with assertions**; it requires a `PricingQuotes` implementation, fixture/datasource setup, and real pricing rules to run. High-value tests assert **specific expected totals** per campaign, expired quotes, currencies, and rounding. When promotion algorithms change, these tests catch unintended behavior changes without booting the entire ordering workflow.

### 11.2. Testing the Ordering Module with Appropriate Dependencies

To test `ordering` integration with `pricing` and `inventory`, you can use:

```java
package com.example.shop.ordering;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderingModuleTests {

    @Test
    void placesOrderUsingPublishedContracts() {
        // Set up fixtures, call OrderingOperations, and assert order status.
    }
}
```

`DIRECT_DEPENDENCIES` starts the module under test along with its direct dependency modules. To isolate `ordering`, use `STANDALONE` with test doubles for `PricingQuotes`/`InventoryReservations`; when multiple dependency tiers are needed, consider `ALL_DEPENDENCIES`. The empty test body in this example **does not verify behavior yet**: supply fixtures and real assertions.

Bootstrap mode choice should not dictate production boundaries. If a module cannot be tested without booting nearly the whole application, that signals reviewing the number or kind of dependencies, though it can also reflect test infrastructure setup.

## 12. Data, Event, and Integration Testing by Responsibility

When modules change for different reasons, tests should likewise focus where rules are protected.

| Module or link | Core tests | Example regression to catch |
| --- | --- | --- |
| `pricing` | Price formulas, campaign rules, currencies, rounding | New rule miscalculates total |
| `inventory` | Transactions and concurrent updates | Stock `1`, two `reserve(1)` calls both succeed |
| `ordering` | State transitions, locked-in prices, use-case failure handling | Order marked `PLACED` before preconditions are met |
| `payment` | Idempotency, capture/refund state | Replayed event charges twice |
| `notification` | Payloads, templates, send errors, retries | Wrong template or unwanted duplicate messages |
| Cross-module links | Contract/integration tests across APIs and events | `PriceQuote` change causes caller to misread validity |

### 12.1. Database and Invariants

For `inventory`, test two concurrent reservation commands, rollback when saving the reservation fails, and request idempotency if promised by the contract. Splitting packages or adding `@Transactional` alone does not prevent race conditions. Run tests against database/transaction mechanics realistic enough to mirror production and verify invariants.

### 12.2. Events and Data Lifecycle

`ordering` can emit `OrderPlaced` for `payment` and `notification` to react. The publishing module must define **when an order is truly placed**; receiving modules remain responsible for duplicate handling, errors, and recovery. If using Spring Modulith's asynchronous event handling, understand post-commit semantics, the publication registry, and retry/replay policy per actual configuration.

**A named interface only publishes the event type**; it does not guarantee *exactly-once* processing. Event tests must verify payloads, transaction state, and outcomes when handlers are invoked repeatedly.

### 12.3. A Single Change Can Traverse Multiple Modules

Suppose you implement refunds upon order cancellation: `ordering` decides cancellation status; `inventory` decides releasing reservations; `payment` decides refunding. An orchestration workflow with intermediate states and public events may be needed. Integration tests must simulate failures at every step to prove no order is reported "completed" while critical obligations remain unfulfilled.

Testing cross-module workflows does not contradict splitting modules by responsibility. It demonstrates that **the whole use case's commitment** is built on independent contracts and must be verified at the integration level.

## 13. CI Quality Gates and Measuring Boundary Effectiveness

A useful pipeline combines structural verification with relevant behavioral tests:

```text
Pull request
  │
  ├── Compile and JUnit
  │     └── ApplicationModules.verify()
  │          └── Blocks invalid dependencies, cycles, and internal imports
  │
  ├── @ApplicationModuleTest
  │     └── Verifies behavior against module contracts
  │
  ├── Database / transaction / concurrency tests
  │     └── Protects invariants of data-owning modules
  │
  ├── Event / integration / contract tests
  │     └── Verifies cross-module communication and failures
  │
  └── All mandatory gates pass → eligible to merge
```

If the project uses Maven and tests are properly discovered by the test runner, the corresponding stage can run `./mvnw -B test`; with Gradle, use the project's configured test command. Treat this as a quality gate only if the architecture test actually executes and a violation fails the pipeline.

### 13.1. What to Monitor After Splitting Modules?

Beyond green tests, observe pull requests across several development cycles:

- Can an internal pricing policy be updated without editing `ordering`?
- Does changing `inventory`'s database mechanics force external modules to change?
- Do cross-module business flows use clear contracts without forming cycles?
- Are new dependencies on internal entities/repositories creeping in?
- Can testing each module isolate bugs in its own policies?

These are **qualitative** observations that can be supplemented with co-change metrics or modules-touched counts per request type. Do not optimize for "every pull request touches only one module" at all costs; when contracts or business commitments genuinely change, multiple modules changing together is normal.

## 14. Common Anti-Patterns

| Anti-pattern | Why it makes change difficult | How to address |
| --- | --- | --- |
| **Modules as technical folders**: `controller`, `service`, `repository` | One business request cuts across multiple technical modules | Divide top level by capability; keep technical layers inside |
| **Oversized module**: `checkout` holds all pricing, stock, payment policies | Independent changes are welded into one place | Split by decision authority and real contracts |
| **Over-fragmented modules**: one module per DTO/entity | Many pointless contracts and constant chatter | Merge components sharing the same invariants and lifecycle |
| **Shared business logic**: dumping rules into `common` | Unclear ownership and maintenance accountability | Put rules in owning modules; expose minimal APIs |
| **Persistence leaks**: external modules mutate each other's repositories | Schema changes ripple; invariants lose protection | Expose DTOs and business behaviors; keep repositories internal |
| **Setting `OPEN` to pass tests** | Hides violations instead of fixing dependency sources | Keep `CLOSED` and named interfaces; use planned `OPEN` only for migrations |
| **Everything is an event** | Flows needing immediate results become hard to reason about | Use synchronous calls when decisions depend on immediate results |
| **Looking only at co-change** | Mechanical refactors get mistaken for business coupling | Cross-check change drivers, invariants, and owners |
| **Running only `verify()`** | Green architecture can still miscalculate prices or oversell | Add module, database, event, and integration tests |

## 15. Practice Exercise: Choosing Boundaries by Reasons to Change

An event-ticketing system currently has a single `booking` package with these components:

```text
booking/
├── BookingService.java
├── SeatAvailabilityCalculator.java
├── SeatRepository.java
├── TicketPricingRules.java
├── EarlyBirdDiscount.java
├── BookingRepository.java
├── EmailTicketSender.java
├── RefundProcessor.java
└── PaymentGatewayAdapter.java
```

Product change drivers:

1. Marketing updates early-bird ticket prices and promo-code conditions several times per month.
2. Seat operations must prevent selling the same seat to two buyers under peak traffic.
3. Cancellation rules depend on ticket status and time remaining before the event.
4. Email providers may change without altering booking acceptance logic.
5. Payment providers may change, and refund requests are retried on network failures.

**Tasks:** Propose an application module structure, assign invariant owners, draw two key dependency directions, identify two named interfaces to publish, and list the minimum quality gate suite.

### 15.1. One Possible Solution

You could split into `booking`, `seating`, `pricing`, `payment`, and `notification`. These are **candidates**, not the sole valid answer. `seating` owns seat state and no-double-booking rules; `pricing` owns quote calculation; `booking` owns ticket/booking lifecycle; `payment` owns transactions and payment idempotency; `notification` owns templates and delivery channels.

One hierarchy:

```text
com.example.tickets/
├── TicketsApplication.java
├── booking/
│   ├── package-info.java
│   ├── events/
│   │   ├── package-info.java
│   │   └── BookingConfirmed.java
│   └── internal/
│       ├── BookingService.java
│       └── BookingRepository.java
├── seating/
│   ├── reservations/
│   │   ├── package-info.java
│   │   └── SeatReservations.java
│   └── internal/
│       └── SeatRepository.java
├── pricing/
│   ├── quotes/
│   │   ├── package-info.java
│   │   └── TicketQuotes.java
│   └── internal/
│       └── EarlyBirdDiscount.java
├── payment/
│   └── internal/PaymentGatewayAdapter.java
└── notification/
    └── internal/EmailTicketSender.java
```

`booking` calls `seating::reservations` synchronously when holding a seat before confirmation; `booking` calls `pricing::quotes` to get price quotes. `payment` and `notification` can consume `booking::events` to run their steps once a booking reaches the right state. When a refund request arises, `booking` decides cancellation eligibility, while `payment` owns executing the refund and preventing duplicate processing.

Example in `booking/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "seating::reservations",
        "pricing::quotes"
    }
)
package com.example.tickets.booking;
```

Packages `seating.reservations` and `pricing.quotes` need corresponding `@NamedInterface` annotations. If `payment`/`notification` depend on booking's public events, those modules declare `allowedDependencies = "booking::events"` along with any other explicit dependencies if needed.

**Minimum tests:** `ApplicationModules.of(TicketsApplication.class).verify()` blocks imports of `seating.internal.SeatRepository`; `@ApplicationModuleTest` verifies quoting and booking; concurrent database tests prove a single seat cannot be reserved twice; event and duplicate-payment tests protect idempotency; CI runs all mandatory gates.

### 15.2. Challenge Questions

- If both ticket prices and promo codes are managed by the same team and usually change together, must `ticket_pricing` and `promotions` be split into two modules immediately? **Not necessarily**; check whether they truly have independent lifecycles and contracts.
- If every ticket cancellation must synchronously update seat status, should `booking` and `seating` be merged? **Not automatically**; examine who owns the seat invariant, transaction consistency, and seat-release contract.
- If `seating` migrates from JPA to conditional SQL, how much should `booking` change? **Ideally zero** if the API and seat-hold guarantees remain unchanged.
- If a new requirement arrives—"refund within seven days"—which module changes? **Policy-dependent**: `booking` may decide cancellation eligibility while `payment` decides refund execution; a real change may require integration tests spanning both.

## 16. Checklist Before Locking Boundaries

- [ ] Each module has a capability and responsibility describable in business language.
- [ ] Every key invariant has one clear owner, especially for data writes and concurrency.
- [ ] A matrix of realistic change scenarios exists explaining why specific modules must edit.
- [ ] Co-change from shared rules is distinguished from co-change caused by leaky APIs or mechanical edits.
- [ ] Split/merge costs have been weighed across contracts, transactions, and data lifecycles.
- [ ] Top-level application module packages follow capabilities, with technical layers inside.
- [ ] Public contracts include only types/facts and behaviors needed by consumers.
- [ ] `@NamedInterface` and `allowedDependencies` reflect approved dependency directions.
- [ ] No cross-module imports target entities, repositories, or `internal` services.
- [ ] The module graph is acyclic and every edge has a concrete business rationale.
- [ ] `ApplicationModules.verify()` runs in CI to detect boundary violations.
- [ ] `@ApplicationModuleTest` covers use cases, database/invariant tests cover data owners, and event/integration tests cover communication contracts.
- [ ] After several development cycles, the team reviews change impact and refines boundaries based on evidence.

**Remember:** Good module boundaries are defined not by folder count or class count, but by **responsibilities and the reasons code must change**. Group rules sharing an owner and lifecycle; separate capabilities with independent decisions; coordinate them through public contracts. Spring Modulith helps **verify chosen dependency boundaries**, while behavioral, data, and event tests prove internal module changes do not break commitments to the rest of the application.
