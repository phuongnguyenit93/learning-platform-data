# Tracking Performance and Evaluating Boundaries Through a New Business Change

In the **Order Management Practice** chapter, this lesson uses a new requirement to test two things simultaneously: whether the system meets performance goals after a change, and whether responsibilities still reside within the proper architectural boundaries. For the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module, the goal is learning to organize software using a layered architecture and understanding how presentation, application, domain, and data access layers collaborate in a measurable, testable flow.

The running scenario is adding **order promo codes**. The client submits a promo code when placing an order; the system must determine whether the code applies to the customer and items, calculate the discount, persist the order, and emit an event for other components to process. This change touches the API, use case, business rules, data, and integrations. It can also increase query count, processing latency, and database load.

You cannot evaluate a change merely by seeing the code run successfully. You must measure before and after, observe each step in the flow, identify where rules execute, check transactions and consistency, and decide whether boundaries need adjustment. The goal is evidence-based conclusions rather than removing layers or adding abstractions by gut feeling.

After this lesson, you will be able to:

- Establish a baseline and track performance of a use case before and after a business change.
- Use metrics, traces, and logs to locate where extra latency comes from.
- Split promo code changes across each layer's responsibilities.
- Define transaction boundaries, consistency, and safe event emission.
- Evaluate the impact of queries, caching, locks, and external service calls.
- Roll out changes in phases and use architecture tests to protect boundaries.

## 1. Start from verifiable business requirements

A new requirement must be described in terms of observable behavior, not merely a new request field.

**Requirement:** customers can enter a promo code when placing an order. The code applies only if it is active, matches eligible products/customers, and the order meets minimum spend conditions. The system must calculate the post-discount total, record code usage per policy, persist the order, and emit an `OrderPlaced` event containing the final outcome.

Several rules must be clarified before designing:

- Does the promo code apply to all products or only a subset of products?
- Are there global or per-customer usage limits?
- Is the minimum order value evaluated before or after taxes/shipping?
- Does an expired or invalid code fail the request or get ignored?
- Can a code be reused when the client retries the same request due to a timeout?
- When two concurrent requests claim the last remaining promo redemption, what does the system guarantee?

These questions determine invariants, data to read/write, and concurrency strategies. Leaving them undefined risks optimizing a flow while accidentally breaking business rules.

## 2. Trace the path across layers

In a layered application, the order placement flow can be organized as follows:

~~~mermaid
flowchart TD
    H[HTTP Controller] -->|Request DTO -> Command| A[Application: PlaceOrder]
    A --> C[Domain: Order and PromotionPolicy]
    A --> P[Data access ports]
    P --> R[Repository adapters]
    R --> DB[(Order database)]
    A -->|Save Outbox in same transaction| DB
    DB --> O[Outbox Publisher]
    O --> B[Message Broker]
    B --> N[Notification / Analytics consumers]
~~~

Each layer has a clear role:

| Layer | Responsibility in the promo code change | Should not own |
|---|---|---|
| Presentation | Receive `promotionCode`, validate format, extract authenticated identity, map request to command, and map response | Calculating discounts itself or querying promotion tables. |
| Application | Orchestrate order placement, load required data, define transaction, invoke domain policy, save order and outbox | Raw SQL, HTTP protocol rules, or implementing discount math directly. |
| Domain | Check eligibility conditions, calculate discount amount, and enforce order/promotion invariants | `HttpServletRequest`, JPA repositories, or direct message publishing. |
| Data access | Read promo rules, save order, record usage, and write outbox via adapters | Deciding which HTTP status a request returns or orchestrating the whole use case. |

A business change can touch multiple layers while maintaining sound boundaries. What matters is whether each change stays within the right responsibility, contracts remain clear, and no component has to know internal details of another layer.

## 3. Establish a baseline before adding the feature

Before editing code, choose a representative order placement scenario and record its current state. The baseline must use data, load, and an environment close enough to how the system operates.

Metrics to monitor:

| Category | Metrics | Questions to answer |
|---|---|---|
| Experience | p50, p95, p99 latency | Did typical and tail request latencies shift? |
| Capacity | Throughput, concurrent requests | How many orders per unit time can the system handle? |
| Reliability | Error rate, timeouts, retries | Did the new feature increase failures or retries? |
| Database | Query count, query duration, lock waits, connection pool | Are there extra queries, lock contention, or pool waits? |
| JVM | CPU, allocation, heap, GC pauses, thread contention | Did computation or object allocation grow significantly? |
| Messaging | Outbox backlog, publish delay, consumer lag | Are events emitted and processed on pace? |

Illustrative baseline for the `POST /orders` endpoint:

| Metric | Before change | Reference target |
|---|---:|---:|
| Throughput | 100 requests/sec | Maintain at least 100 requests/sec at target load |
| p50 latency | 95 ms | No significant increase |
| p95 latency | 210 ms | Under 280 ms |
| p99 latency | 480 ms | Under 600 ms |
| Average queries/request | 5 | No more than required by the feature |
| Error rate | 0.2% | No increase |

These are hypothetical numbers illustrating how to set a baseline, not universal standards. Real targets must derive from your system's SLOs, expected traffic, and user expectations.

Measure the exact same scenario before and after: equivalent line item counts, customer profiles, promotion data, cache state, and concurrency levels. Watching the runtime of a single request on a developer laptop is insufficient to draw conclusions about production performance.

## 4. Instrument to see where time goes

### Metrics at the endpoint and use case level

Track latency, throughput, and errors on `POST /orders`, broken down by outcomes such as success, invalid promo code, or usage conflict. Use bounded-cardinality metric tags, such as `outcome=success|invalid_promotion|conflict`.

Never use `orderId`, `customerId`, emails, or free-form promo codes as metric labels. Unbounded values create high cardinality, inflating memory and metrics backend costs. When investigating a specific request, rely on trace IDs or structured logs.

### Step-by-step tracing

A trace can break execution down into spans:

~~~mermaid
flowchart LR
    A[HTTP mapping<br/>4 ms] --> B[PlaceOrder use case<br/>12 ms]
    B --> C[Load customer/products<br/>18 ms]
    C --> D[Load promotion<br/>35 ms]
    D --> E[Persist order + outbox<br/>42 ms]
    E --> F[Commit transaction<br/>16 ms]
~~~

Timings in the diagram are illustrative and do not necessarily sum exactly to endpoint latency due to overhead, nested spans, and wait times. Real traces reveal whether extra time goes into promo lookups, calculations, data writes, or commit waits.

In Spring Boot, Micrometer Observation and tracing instrumentation generate metrics/spans for HTTP servers, clients, and instrumented components. You can add custom spans for key steps like `promotion.lookup` or `order.persist`. Name spans after stable operations; avoid embedding order IDs or customer IDs in span names.

### Contextual logs

Logs should include trace/correlation ID, use case name, outcome, and normalized error codes. For example:

~~~text
event=place_order outcome=success traceId=... durationMs=127
promotionApplied=true itemCount=3 transactionOutcome=committed
~~~

This is an illustrative structure, not a mandatory format. Never log tokens, payment details, or full customer records. Do not log the same exception at every layer; log once where it is handled or where full context exists, preserving the cause chain for diagnosis.

## 5. Design input and use case contracts

Presentation receives protocol data, while application receives commands in use case language.

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;
import java.util.List;

public record CreateOrderRequest(
        @NotEmpty List<@Valid OrderLineRequest> lines,
        String promotionCode
) {
    public record OrderLineRequest(
            @NotBlank String productId,
            @Positive int quantity
    ) {}
}
~~~

The controller obtains `customerId` from the authenticated principal instead of trusting an arbitrary identifier field in the body:

~~~java
import jakarta.validation.Valid;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;

@RestController
class OrderController {
    private final PlaceOrder placeOrder;

    OrderController(PlaceOrder placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping("/orders")
    OrderResponse create(
            @Valid @RequestBody CreateOrderRequest request,
            @AuthenticationPrincipal AppPrincipal principal,
            @RequestHeader(value = "Idempotency-Key", required = false)
                    String idempotencyKey) {

        var command = OrderCommandMapper.toCommand(
                request, principal.customerId(), idempotencyKey);
        var receipt = placeOrder.execute(command);
        return new OrderResponse(receipt.orderId(), receipt.total());
    }
}
~~~

`AppPrincipal`, the mapper, and the response are application-defined types. The controller does not compute discounts or query repositories. It translates protocol input into a command, invokes the use case contract, and maps the result to a response.

Condensed response example:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

public record OrderResponse(UUID orderId, BigDecimal total) {}
~~~

The command can carry `customerId`, order lines, promo code, and idempotency key. Never place `HttpServletRequest`, `HttpHeaders`, or `ResponseEntity` inside the command. When multiple adapters invoke the use case, they can construct commands from HTTP, CLI, batch jobs, or messages without simulating an HTTP request.

A condensed application contract can be declared as:

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.UUID;

public record CustomerId(UUID value) {}
public record OrderLineInput(String productId, int quantity) {}

public record PlaceOrderCommand(
        CustomerId customerId,
        List<OrderLineInput> lines,
        String promotionCode,
        String idempotencyKey
) {}

public record OrderReceipt(UUID orderId, BigDecimal total) {}

public interface PlaceOrder {
    OrderReceipt execute(PlaceOrderCommand command);
}
~~~

## 6. Put promo rules in the right place

Rules such as "code is active," "order meets minimum spend," or "once per customer" are business decisions. The application layer fetches required data and orchestrates; domain policies evaluate conditions and compute outcomes.

Example of a pure policy:

~~~java
import java.time.Instant;

public final class PromotionPolicy {
    public Discount evaluate(
            Promotion promotion,
            CustomerId customerId,
            Money eligibleSubtotal,
            Instant now) {

        if (!promotion.isActiveAt(now)) {
            throw new PromotionNotActiveException();
        }
        if (!promotion.allows(customerId)) {
            throw new PromotionNotAllowedException();
        }
        if (eligibleSubtotal.isLessThan(promotion.minimumSpend())) {
            throw new PromotionMinimumNotReachedException();
        }

        return promotion.calculateDiscount(eligibleSubtotal);
    }
}
~~~

`Promotion`, `Money`, `CustomerId`, and exceptions are simplified to highlight rule placement. The policy does not open connections, read HTTP requests, or call message brokers. If a policy needs external data, the application layer or an appropriate domain service receives data through contracts and passes it into the policy.

Not every check must live in the domain. Checking whether a promo code matches allowed character format can happen in presentation; deciding whether that code exists, is still active, and applies to the order is an application/business decision. Separating the two prevents controllers from making discount eligibility decisions.

## 7. Transaction boundaries and consistency when placing orders

Suppose orders, promo redemptions, and the outbox all live in the same relational database using the same transaction manager. A transaction boundary on the use case ensures local changes commit or roll back together:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.time.Clock;

@Service
class PlaceOrderService implements PlaceOrder {
    private final CustomerRepository customers;
    private final ProductRepository products;
    private final PromotionRepository promotions;
    private final OrderRepository orders;
    private final OutboxRepository outbox;
    private final PromotionPolicy promotionPolicy;
    private final Clock clock;

    PlaceOrderService(
            CustomerRepository customers,
            ProductRepository products,
            PromotionRepository promotions,
            OrderRepository orders,
            OutboxRepository outbox,
            PromotionPolicy promotionPolicy,
            Clock clock) {
        this.customers = customers;
        this.products = products;
        this.promotions = promotions;
        this.orders = orders;
        this.outbox = outbox;
        this.promotionPolicy = promotionPolicy;
        this.clock = clock;
    }

    @Override
    @Transactional
    public OrderReceipt execute(PlaceOrderCommand command) {
        var customer = customers.getById(command.customerId());
        var lines = products.loadOrderLines(command.lines());
        var order = Order.create(customer.id(), lines);

        if (command.promotionCode() != null) {
            var promotion = promotions.getByCode(command.promotionCode());
            var discount = promotionPolicy.evaluate(
                    promotion, customer.id(), order.eligibleSubtotal(),
                    clock.instant());
            order.apply(discount);
            promotions.reserveUse(promotion.id(), customer.id());
        }

        orders.save(order);
        outbox.append(OrderPlaced.from(order));
        return new OrderReceipt(order.id(), order.total());
    }
}
~~~

This is an illustrative example; add inventory checks, idempotency, usage caps, and concurrency handling per system policy. `reserveUse` must be atomic in the adapter—such as a conditional update checking `remaining_uses > 0` and inspecting affected row counts, or using corresponding constraints/locks. Repositories must share the same transaction manager and transaction resource for changes to commit/roll back atomically. If `PromotionRepository` or `OutboxRepository` uses a separate database, local `@Transactional` will not guarantee atomicity across both stores.

For per-customer limits, insert a usage record protected by a unique constraint on `(promotion_id, customer_id)`. For active window/status conditions, the reservation operation should verify those conditions directly in the atomic update or via appropriate locking/version checks; reading state beforehand and assuming it stays unchanged is unsafe under concurrent updates.

Within a single database, if saving the order succeeds but recording promo redemption fails, transaction rollback reverts both changes. When all operations succeed, order, redemption, and outbox record commit together. Database constraints, locks, or optimistic locking are necessary so two concurrent requests cannot exceed usage caps. Merely reading the current count and incrementing it across two parallel requests does not enforce limits.

In Spring, `@Transactional` rolls back by default when a method exits with a `RuntimeException` or `Error`; checked exceptions do not roll back automatically without `rollbackFor` or equivalent configuration. Exceptions meant to trigger rollback must propagate past the transaction boundary or mark the transaction rollback-only. Standard proxy setups also mean internal calls from one method to another on the same instance bypass the transaction proxy; placing boundaries on public methods called from other beans avoids this trap.

### Avoid keeping transactions open across network calls

Never call an external promotion service while holding a database transaction open. Network waits can drag on, holding connections and locks open and increasing contention. If you need a quote from an external service, fetch the quote before starting the transaction, then pass a versioned/time-limited quote into the use case. Inside the transaction, validate the quote is still valid and persist a snapshot of accepted terms/prices.

If the system must reserve promo redemptions in an external service and update the order in the database, that is a distributed workflow. A regular JDBC transaction cannot roll back side effects already executed in an external service. Design a workflow/Saga with compensating actions, timeouts, idempotency, and clear intermediate states.

## 8. Consistent event emission via transactional outbox

After an order commits, consumers may need to send emails, update analytics, or create notifications. Publishing messages directly before commit risks emitting events for rolled-back orders. Publishing after commit via an in-memory callback leaves a window where events are lost if the process crashes right after commit.

Transactional outbox closes this gap by writing an event record in the same transaction as the order:

~~~mermaid
sequenceDiagram
    participant UseCase as PlaceOrder
    participant DB as Database
    participant Publisher as Outbox Publisher
    participant Broker as Message Broker
    participant Consumer
    UseCase->>DB: INSERT order
    UseCase->>DB: INSERT promotion usage
    UseCase->>DB: INSERT outbox event
    DB-->>UseCase: COMMIT all three changes
    Publisher->>DB: Read unpublished outbox
    Publisher->>Broker: Publish OrderPlaced
    Broker-->>Publisher: Acknowledge
    Publisher->>DB: Mark as published
    Broker->>Consumer: Deliver event
~~~

Outbox guarantees order data and emit intent are persisted together in one local transaction. The publisher can run asynchronously and retry when the broker is temporarily unavailable.

Outbox typically provides at-least-once delivery semantics, not automatic end-to-end exactly-once guarantees. If the publisher dispatches a message and stops before marking the record published, it may resend it. Consumers must be idempotent—for instance, storing processed event IDs under a unique constraint or applying versioned state updates so duplicate events do not trigger duplicate side effects.

Never mark an outbox record published before the broker acknowledges receipt. Also establish retry policies, dead-letter/error flagging, cleanup of old records, and monitoring for the age of unpublished records. Outbox protects emit intent across the local transaction; it does not automatically guarantee global ordering across all events or processing order across all consumers.

## 9. Measure the change impact after implementation

After adding promo codes, re-run the exact baseline scenario plus targeted new scenarios:

- Ordering without a promo code.
- Ordering with a valid promo code.
- Expired or ineligible promo codes.
- Multiple order lines and items across different promo eligibility scopes.
- Two concurrent requests claiming the final promo redemption.
- Slow database or temporarily unavailable publisher/broker.

Illustrative comparison table:

| Metric | Before | After | Interpretation |
|---|---:|---:|---|
| p95 `POST /orders` | 210 ms | 248 ms | +38 ms; compare against SLO and expected budget. |
| p99 `POST /orders` | 480 ms | 530 ms | Tail latency rose; inspect requests with slow promo lookups. |
| Average queries | 5 | 7 | Two extra queries likely from lookup and recording redemption. |
| Error rate | 0.2% | 0.22% | Categorize new errors rather than viewing only the aggregate rate. |
| Outbox publish delay p95 | N/A | 1.2 sec | Track separately since post-commit publish is asynchronous. |

Numbers are illustrative. If p95 increased while staying within SLO, error rates did not rise, and business accuracy holds, the change may be acceptable. If p99 spiked due to lock contention when many requests share one popular promo code, inspect the usage-counter update strategy rather than bypassing the application layer.

### Span-level analysis

If traces show added time in `promotion.lookup`, check indexes on code/status/dates, appropriate caching, or batched fetches. If time concentrates in `promotion.recordUse`, inspect constraints, lock waits, and counter update mechanics. If time concentrates in commit, check whether the transaction performs too much work or holds locks too long.

If latency comes primarily from external service calls, consider timeouts, bulkheads, explicit caching policies, or asynchronous workflows. Do not fix latency by skipping promo checks or returning unverified outcomes if the contract requires synchronous decisions.

## 10. Evaluate boundaries by where code changed

A well-structured change may legitimately touch multiple layers. Evaluate whether each change matches its layer's responsibility and contracts.

| Changed component | Reasonable when… | Warning sign to review |
|---|---|---|
| Request DTO/controller | Accepting `promotionCode`, validating format, and mapping to command | Controller calculates discounts or queries promotion tables. |
| Application use case | Orchestrating reads, policy calls, transactions, and outbox writes | Service writes raw SQL, handles HTTP statuses, or embeds full discount rules. |
| Domain policy/model | Enforcing promo eligibility, discount math, and invariants | Domain calls repositories, reads request context, or sends messages. |
| Repository adapter | Querying promotions, recording usage, and saving orders | Repository decides entire use case flow or sends emails. |
| Outbox publisher | Forwarding committed events to broker, retrying, and updating status | Use case sends messages directly inside transactions without durability. |

Do not judge architecture by changed file count. A business change spanning layers is normal. The real question is whether changing a promo rule forces controllers to know SQL, or changing an HTTP DTO forces the domain model to change.

### Signs of blurred boundaries

- Controller accesses `PromotionRepository` and decides code validity itself.
- Domain policy accepts `HttpServletRequest` to read customer ID.
- Repository queries data, sends messages, and decides HTTP status codes.
- Different adapters (HTTP, batch, scheduler) calculate discounts differently.
- A single transaction wraps slow network calls without a distributed recovery strategy.
- Consumers receive JPA entities or must know table names to read promo data.

When you spot these signs, trace a concrete scenario and check tests before shifting responsibilities. Do not introduce extra interfaces or domain services if an existing class already holds an appropriate contract and responsibility.

## 11. Handle concurrency, idempotency, and consistency

### Two requests claiming the last promo redemption

Suppose code `SAVE10` has one use remaining. Two requests both read `remaining_uses = 1`, both see it as eligible, and both proceed to place orders. Without database protection or proper locking, the limit can be exceeded.

One option is a conditional update:

~~~sql
UPDATE promotion
SET remaining_uses = remaining_uses - 1
WHERE id = :promotion_id
  AND remaining_uses > 0;
~~~

The application checks the affected row count. If 0, no redemptions remain. This update and saving the order must share the same transaction on the same database when the requirement is all-or-nothing. Placeholder syntax and affected-row retrieval depend on the data access technology.

Another option is optimistic locking with a version column, or short-lived pessimistic locks. Choose based on load, contention rate, and retry tolerance. Never hold locks while calling external services.

### Idempotency on client retries

A client can time out after the server committed an order yet before receiving the response. When resending the same request, the server must recognize it as the same placement intent. Store the idempotency key scoped by customer/operation alongside the result, protected by a unique constraint on the key scope. On duplicate requests, return the saved result instead of deducting another promo use or creating a second order.

Idempotency keys must have clear scope and retention lifetimes. Avoid global keys untied to actor or operation type if collisions across users are possible.

### Cache consistency and promo data

Caching can speed up reading promo configurations, yet cache should never serve as the sole authority deciding the last remaining redemption. Status, validity windows, or remaining counts can change between reading cache and writing the order. For strict invariants, transactions and database constraints must make the final decision. Cache suits slow-changing configuration data, while reservation/redemption must verify atomically at the data owner.

If the system accepts eventual consistency for reporting or analytics, consumers can update read models after receiving events. Never use an eventually consistent read model to decide an invariant that must hold synchronously during order placement.

## 12. Test behavior, boundaries, and performance

An effective test suite spans multiple layers:

| Test type | What to confirm | Example |
|---|---|---|
| Domain unit tests | Promo rules and invariants | Expired code rejected; discount never exceeds eligible subtotal. |
| Application unit tests | Use case orchestration and results | Valid command creates order, records usage, and appends outbox entry. |
| Repository integration tests | SQL, constraints, and concurrent updates | Two transactions racing for the final use cannot both succeed. |
| Transaction tests | Local changes commit/roll back together | Failure writing outbox rolls back order and promo usage. |
| Outbox/consumer tests | Redelivered events cause no duplicate side effects | Event IDs are processed idempotently. |
| Controller tests | DTOs, validation, and response mapping | Promo code passes into command; business errors map to proper responses. |
| Architecture tests | Correct dependency direction | Controllers do not depend on persistence adapters; domain does not depend on Spring Web. |
| Load/performance tests | Meets SLOs under representative load | Compare p95/p99, throughput, query counts, and pool usage before/after. |

Transaction tests must verify database state after failures rather than asserting only that an exception was thrown. Concurrency tests must create real contention against a database or compatible engine; mocked repositories cannot verify locks or constraints.

Load tests should mix requests with and without promo codes, popular high-contention codes, and low-usage codes. Test runs must be long enough to observe connection pools, GC, caches, and outbox backlogs; short bursts can miss cumulative bottlenecks.

## 13. Phased rollout

When a feature needs new columns or a promo usage table, use versioned migrations and a compatibility plan:

1. **Expand:** add new tables/columns/indexes in a way the current application version still works with.
2. **Deploy compatible code:** roll out code able to read/write new structures while keeping the feature disabled for general users.
3. **Backfill/configure:** load promo data, verify constraints, and check query plans.
4. **Enable gradually:** turn on feature flags for a small cohort, monitoring latency, errors, redemption counts, and outbox lag.
5. **Contract:** remove legacy structures or compatibility code only after no consumers depend on them.

Feature flags need owners, safe defaults, and fast kill switches. If a feature creates side effects such as deducting promo uses, toggling a flag off does not undo committed orders; establish clear business procedures for already-created data.

Canary or cohort-based rollouts let you compare enabled/disabled groups under similar conditions. Watch SLOs, error budgets, database load, and backlogs. If thresholds breach, halt rollout or disable the feature per prepared policy. Do not blindly roll back schemas once new data exists; forward fixes or backward-compatible schemas may be needed while running versions settle.

## 14. Practice workflow from requirement to conclusion

~~~mermaid
flowchart TD
    A[Finalize promo rules] --> B[Pick scenario and baseline]
    B --> C[Map layer responsibilities]
    C --> D[Design command, policy, repositories, and transaction]
    D --> E[Implement + unit/integration tests]
    E --> F[Measure traces, metrics, and load tests]
    F --> G{SLOs and invariants met?}
    G -->|Yes| H[Canary and monitor]
    G -->|No| I[Locate bottleneck / adjust boundaries]
    I --> E
    H --> J[Evaluate results and record decisions]
~~~

In each iteration, record:

- Finalized business rules and remaining open assumptions.
- Baseline, load test setup, code version, and configuration.
- Dependency/sequence diagrams for the updated order flow.
- Per-layer changes and rationale for responsibility placement.
- Transaction boundaries, consistency model, and recovery plan.
- Test, trace, metric results, and rollout decisions.

## 15. Pre-release self-review

1. Are promo codes validated and calculated in the right layer?
2. Does the controller handle only protocol concerns and command conversion?
3. Does the use case have a clear transaction boundary, and do repositories actually join the assumed transaction?
4. Are promo usage caps protected against concurrent requests?
5. Could client retries create duplicate orders or deduct uses twice?
6. Are events written in the same transaction via outbox, and are consumers idempotent?
7. Do any network calls hold transactions or database locks open for long?
8. Do metrics have bounded cardinality, traces have useful spans, and logs avoid leaking sensitive data?
9. Are p95/p99, throughput, error rates, query counts, and outbox lag within thresholds?
10. Are feature flags, canaries, rollback/forward-fix plans, and operational owners clear?

## Conclusion

A new business change is a real-world test of both performance and architectural boundaries. For order promo codes, presentation accepts input, application orchestrates transactions, domain policies enforce discount rules, and data adapters manage usage queries and writes. Measure baselines, follow traces, verify concurrency and consistency, record events via outbox when atomic commit with orders is needed, and re-measure under representative load. When performance falls short, optimize the actual bottleneck and review responsibilities before altering cross-layer paths. Phased rollouts backed by metrics, tests, and stop conditions ensure new features meet demand while keeping the system understandable, modifiable, and safe to operate.
