# Designing Transaction Boundaries for Order Creation, Amendment, and Cancellation

## 1. Why are transaction boundaries important in the order lifecycle?

Creating, amending, and canceling an order often look like simple CRUD operations. However, an order can involve multiple pieces of data that must remain consistent simultaneously:

- Buyer information and shipping address captured at the time of ordering.
- Product lines, quantities, selling prices, and discounts.
- Subtotal, tax, shipping fee, and currency.
- Inventory or reservation for each SKU.
- Order status and status change history.
- Promotion codes, usage limits, or reward points.
- Payment intent, payment transactions, and refunds.
- Events to send emails, create shipments, or notify other systems.

If each repository method opens its own transaction, a single business operation can be split into multiple independently committed parts. For example, the system writes the order successfully, fails to deduct inventory, and returns an error to the user. The database now contains an order without reserved stock.

Conversely, placing an overly broad transaction around the database, payment gateway calls, email sending, and shipping API waits can hold connections and locks for a long time. When the network is slow, database connections are tied up and other requests are impacted.

Proper design must answer two questions:

1. **Which data changes must succeed or fail together within a single database?**
2. **Which tasks belong outside that transaction and require a separate coordination mechanism?**

This lesson belongs to the **Integrated Practice** chapter in the *Data Persistence Relational Access ORM Hibernate* module. The focus is on designing transaction boundaries for the three use cases—create order, amend order, and cancel order—in a Java/Spring Data JPA/Hibernate application.

### 1.1. Objectives

After this lesson, you can:

1. Define transaction boundaries according to use cases and business invariants.
2. Structure the service/application layer so each business operation has a clear transaction.
3. Distinguish a database transaction from a workflow spanning multiple systems.
4. Design order creation with consistent price, inventory, total, and status checks.
5. Design order amendment with controlled line changes and total recalculation.
6. Design order cancellation with inventory restoration, reservation release, and payment/refund handling.
7. Use Spring `@Transactional`, propagation, isolation, rollback rules, and optimistic locking properly.
8. Prevent duplicate requests, lost updates, and overselling.
9. Use outbox/saga for side effects outside the database.
10. Write integration tests to prove transaction commit/rollback and concurrency behavior.

## 2. Transaction boundaries start from the use case

### 2.1. Transactions should not be placed arbitrarily on individual repository methods

Example of a repository managing its own transaction:

~~~java
public void saveOrder(Order order) {
    transactionTemplate.execute(status -> {
        entityManager.persist(order);
        return null;
    });
}
~~~

If the service then calls another repository to reserve inventory, each repository can commit separately. An order creation use case is no longer an atomic unit.

With Spring Data JPA, repository methods typically already have default transaction behavior appropriate to the method type, but the service layer should define the transaction wrapping the entire use case that needs consistency.

Example:

~~~java
@Service
public class OrderApplicationService {

    private final OrderRepository orderRepository;
    private final InventoryRepository inventoryRepository;

    @Transactional
    public OrderId placeOrder(PlaceOrderCommand command) {
        // Validate and load required data.
        // Reserve stock.
        // Create order and order lines.
        // Persist all changes in the same transaction.
        return null;
    }
}
~~~

Repositories join the existing transaction under default `REQUIRED` propagation. When the service method completes normally, the transaction commits; if an appropriate exception is thrown, the transaction rolls back.

### 2.2. A transaction should protect a business invariant

Example invariants when placing an order:

- The order must have at least one line item.
- Each line has a positive quantity.
- Prices used to compute totals must be confirmed prices at the time of placement.
- Grand total must equal the sum of valid components.
- Cannot reserve more than the sellable quantity.
- If the order is in `CONFIRMED` status, corresponding reservations must exist.
- Order and order lines must be saved together.

If these pieces of data reside in the same database and must change atomically, a service-level transaction is usually the appropriate boundary.

### 2.3. Not everything in a use case belongs in one DB transaction

For example, placing an order may require:
- Writing the order.
- Reserving stock.
- Writing an outbox event.
- Requesting payment gateway authorization.
- Sending an email.
- Creating a shipping label.

The first three operations can reside in one database transaction. The payment gateway, email, and shipping service are external systems; you cannot roll them back by rolling back a JDBC transaction.

A clear transaction boundary typically **commits the state and intent to be executed**, and then workers process external side effects via retry/idempotency mechanisms.

### 2.4. Overview diagram

~~~text
HTTP request
    |
    v
OrderApplicationService
    |
    | @Transactional
    v
+----------------------------------+
| Database transaction             |
|                                  |
|  validate current state          |
|  reserve inventory               |
|  create/update/cancel order      |
|  update totals/status/version    |
|  write audit/outbox records      |
|                                  |
+----------------------------------+
    |
    v
Commit
    |
    v
Outbox worker / workflow coordinator
    |
    +--> payment provider
    +--> shipping service
    +--> email/notification
~~~

A database transaction only guarantees atomicity for writes within that transaction manager/database.

## 3. Minimal domain model for orders

### 3.1. Order and OrderLine

An order may contain:

~~~text
Order
  id
  customerId
  status
  currency
  subtotal
  discountTotal
  taxTotal
  shippingFee
  grandTotal
  shippingAddressSnapshot
  version
  createdAt
  updatedAt
  lines[]
      productId
      sku
      productNameSnapshot
      unitPrice
      quantity
      lineTotal
~~~

Snapshots such as product name, price, and address help historical orders reflect information at the time of ordering. If only the product ID is kept and the current catalog is always joined, old orders could display new names/prices after catalog changes.

### 3.2. Inventory and reservation

Inventory can be managed by a separate aggregate/service:

~~~text
InventoryItem
  sku
  availableQuantity
  reservedQuantity
  version

InventoryReservation
  id
  orderId
  sku
  quantity
  status
  expiresAt
~~~

If order and inventory share the same relational database, they can be updated in the same transaction. If inventory lives in a separate service/database, a single JPA transaction cannot guarantee atomicity across both databases; a reservation workflow/saga is required.

### 3.3. Payment is not identical to Order status

Payment has its own lifecycle:

~~~text
Payment
  id
  orderId
  providerReference
  status
  authorizedAmount
  capturedAmount
  refundedAmount
  idempotencyKey
~~~

A `CANCELLED` order does not automatically mean the payment has been refunded. The order may have been canceled before payment, payment may be authorized, payment may be captured, or a refund may be pending.

Model these statuses separately and represent the coordination process as a workflow.

### 3.4. Invariants to codify as rules

Examples:
- `quantity > 0`.
- `unitPrice >= 0`.
- `grandTotal = subtotal - discountTotal + taxTotal + shippingFee`.
- Do not allow amending an order that is already shipped/delivered.
- Do not allow canceling a completed order unless the business has a dedicated return/refund flow.
- A reservation can only be released once.
- A payment capture/refund must not execute twice due to retries.
- Each order has a version that increments when the aggregate changes.

Invariants should be protected at appropriate layers:
- Domain validation for business rules.
- Database constraints for invariants expressible in the schema.
- Transactions to group atomic writes.
- Concurrency control to prevent two requests from breaking invariants simultaneously.

## 4. Choosing aggregate and transaction scope

### 4.1. Aggregate boundaries are not always transaction boundaries

DDD typically requires an aggregate to protect invariants within the aggregate. In a relational database, a use case may need to update multiple aggregates in the same transaction if business invariants require atomicity and that scope is manageable.

Example of creating an order and reserving inventory in the same database:
- If an order is only considered accepted once stock is reserved, sharing a transaction can be appropriate.
- If inventory is managed by a separate service, use a reservation saga rather than pretending there is a distributed transaction.

Do not cram every related table into one massive aggregate just to have a single transaction. Consider contention, ownership, and lifecycle.

### 4.2. Transaction boundaries by use case

| Use case | Inside database transaction | After commit / workflow |
|---|---|---|
| Create order | Validate state; reserve stock; create order/lines; write outbox | Payment authorization, notification, shipping |
| Amend order | Check version/status; update lines; adjust reservations; recalculate totals; write outbox | Sync catalog/search or notify if needed |
| Cancel order | Check cancel policy; change status; release reservations; write refund request/outbox | Call payment refund, send notification, handle carrier |
| Payment callback | Verify event; update payment/order state; write outbox | Emit subsequent events/notifications |
| Retry workflow | Claim task/outbox; update processing state with lease | Call provider idempotently |

This is a starting point. If business and data ownership differ, split into local transactions and a saga.

### 4.3. Placing transactions at the application service

A use case is typically a public method of an application service:

~~~java
@Transactional
public OrderId placeOrder(PlaceOrderCommand command) {
    // Orchestrate repositories and domain logic.
}
~~~

The service method clearly expresses the transaction scope. Domain entities do not open transactions themselves; repositories do not commit independently mid-workflow; controllers should not hold transactions open while serializing responses or waiting on remote calls.

### 4.4. One use case, one short transaction

A transaction should:
- Start once required inputs are ready.
- Load/lock necessary state.
- Execute business decisions.
- Write related changes.
- Commit as early as possible.

Do not keep a transaction open while:
- Waiting for user OTP confirmation.
- Calling payment/shipping APIs over the network.
- Sending emails.
- Waiting for a message broker response.
- Uploading large files.
- Running a batch of hundreds of thousands of rows.

## 5. Designing the transaction for order creation

Creating an order needs to check prices, inventory, and buyer data within a consistent snapshot per business policy.

### 5.1. Input is a command, not an entity sent by the client

Do not accept a full `Order` entity from an HTTP body and persist it directly. A client could send:
- Fake prices.
- Fake totals.
- Status `PAID`.
- Another person's Customer ID.
- Reservation IDs not belonging to the order.
- Fields the server must control.

Use a command containing only data the user is permitted to request:

~~~java
public record PlaceOrderCommand(
    UUID customerId,
    List<OrderLineRequest> lines,
    String shippingAddressId,
    String idempotencyKey
) {}

public record OrderLineRequest(
    String sku,
    int quantity
) {}
~~~

The server validates the customer, loads pricing/coupon/shipping policies, and calculates totals itself.

### 5.2. Order creation flow in the same database

A reference flow:

1. Check the idempotency key and determine whether the request was already processed.
2. Validate the customer and address.
3. Verify the command has valid lines and positive quantities.
4. Load catalog/pricing data according to policy.
5. Calculate subtotal, discount, tax, shipping fee, and total using decimal/currency rules.
6. Reserve inventory using an atomic update or row lock.
7. Create the order with an appropriate status, e.g., `PENDING_PAYMENT`.
8. Create order lines with price/name/SKU snapshots.
9. Write reservation records.
10. Write an `OrderPlaced`/`PaymentAuthorizationRequested` outbox event.
11. Commit.
12. A workflow worker calls the payment provider and updates the result in a new transaction.

Steps 6–10 should be inside one DB transaction if the tables share a database and business rules require atomicity.

### 5.3. Atomic inventory update

Avoid this unsafe pattern:

~~~java
InventoryItem item = repository.findBySku(sku).orElseThrow();

if (item.getAvailableQuantity() >= quantity) {
    item.setAvailableQuantity(item.getAvailableQuantity() - quantity);
}
~~~

Two transactions can both read `available = 1`, both see enough stock, and both subtract. Without locks/versions/atomic conditions, the system can oversell.

A conditional update can be used:

~~~sql
UPDATE inventory
SET available_quantity = available_quantity - :quantity,
    reserved_quantity = reserved_quantity + :quantity
WHERE sku = :sku
  AND available_quantity >= :quantity;
~~~

Check the affected row count:
- `1`: reservation succeeded.
- `0`: SKU does not exist or insufficient stock; determine the appropriate error.

The statement is an atomic operation in the database. Consider row count, isolation, constraints, and database dialect.

### 5.4. Repository method for atomic reservation

~~~java
public interface InventoryRepository
        extends JpaRepository<InventoryItem, String> {

    @Modifying
    @Query("""
        update InventoryItem i
           set i.availableQuantity = i.availableQuantity - :quantity,
               i.reservedQuantity = i.reservedQuantity + :quantity
         where i.sku = :sku
           and i.availableQuantity >= :quantity
        """)
    int reserve(
        @Param("sku") String sku,
        @Param("quantity") int quantity
    );
}
~~~

Bulk JPQL updates bypass normal managed-entity dirty checking/callbacks and can leave the persistence context stale. If `InventoryItem` was already loaded in the same transaction, deliberately refresh/clear or avoid holding stale managed instances. Do not mix bulk updates with stale entity state and continue flushing arbitrarily.

### 5.5. Creating the order in the service

Abbreviated example:

~~~java
@Service
@RequiredArgsConstructor
public class OrderApplicationService {

    private final CustomerRepository customers;
    private final PricingService pricing;
    private final InventoryRepository inventory;
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    @Transactional
    public OrderId placeOrder(PlaceOrderCommand command) {
        Customer customer = customers.findById(command.customerId())
            .orElseThrow(CustomerNotFoundException::new);

        validateAddress(customer, command.shippingAddressId());

        PricedOrder priced = pricing.price(command, customer);

        for (PricedLine line : priced.lines()) {
            int changed = inventory.reserve(
                line.sku(), line.quantity()
            );

            if (changed != 1) {
                throw new InsufficientStockException(line.sku());
            }
        }

        Order order = Order.pendingPayment(
            customer.getId(),
            priced,
            customer.snapshotAddress(command.shippingAddressId())
        );

        orders.save(order);
        outbox.save(OutboxEvent.orderPlaced(order));

        return order.getId();
    }
}
~~~

This is pseudocode following an application-specific domain model. Prices must be computed by server-side pricing rules; `PricingService` should not call a slow remote service inside the transaction if snapshots can be fetched beforehand or local data used. If prices need confirmation from an external pricing service, design a quote/expiry or separate workflow.

### 5.6. When a SKU appears multiple times

If a command has two lines with the same SKU, reserving per line may still work, though it can cause extra updates/locks. You can:
- Aggregate quantities by SKU before reserving.
- Sort SKU keys consistently to reduce deadlocks when multiple orders reserve multiple products.
- Keep order lines separate if the business distinguishes options/discounts.
- Ensure the total quantity reserved equals the sum of line quantities.

### 5.7. Money calculation and rounding

Do not use `double`/`float` for money. Use `BigDecimal` or a money type with explicit currency and rounding policy.

~~~java
BigDecimal lineTotal = unitPrice
    .multiply(BigDecimal.valueOf(quantity))
    .setScale(2, RoundingMode.HALF_UP);
~~~

However, rounding usually needs explicit rules by currency and tax law:
- Round per line or only on the invoice total?
- Are discounts applied before or after tax?
- Is VAT included in the price or excluded?
- Is shipping taxable?
- Does the currency have 0, 2, or 3 decimal places?

Save snapshots of the applied prices/discounts/tax rates. Do not recalculate old orders using current catalog/prices when users view history.

### 5.8. Idempotency for order creation

A client may retry due to a timeout even though the server already committed. Without idempotency, retries can create two orders and reserve stock twice.

One design:
- The client sends a stable idempotency key for one logical request.
- The database has a unique constraint on `(customer_id, idempotency_key)`.
- Within the transaction, create the request mapping record alongside the order.
- If the key already exists, return the result of the processed request.
- If concurrent requests share the same key, the unique constraint picks a winner; the loser reads the committed result and returns the same response.

Idempotency keys should be scoped by customer/tenant and have a retention policy. Do not rely solely on a SELECT check before INSERT, because two concurrent requests can both see the key as nonexistent.

## 6. Designing the transaction for order amendment

Amending an order is usually more complex than a single UPDATE because it must keep order lines, totals, inventory reservations, and workflow status consistent.

### 6.1. Verify the order is still editable

Before updating:
- Does the order belong to the current customer/tenant?
- Does the status permit editing?
- Has payment already been captured?
- Has it been picked/packed/shipped?
- Has any promotion/quote expired?
- Is any reservation about to expire?
- Is the client's version still current?

Do not allow arbitrary edits simply because the entity can be loaded.

### 6.2. Amending order lines requires computing inventory deltas

Suppose the current order has:
- SKU-A quantity 2.
- SKU-B quantity 1.

The user changes it to:
- SKU-A quantity 3.
- SKU-B quantity 1.
- SKU-C quantity 2.

Deltas:
- SKU-A: reserve 1 more.
- SKU-B: unchanged.
- SKU-C: reserve 2 more.

If the user reduces SKU-A from 2 down to 1, release 1 reservation. Do not release everything and re-reserve from scratch unless necessary, as that increases lock contention and can cause the order to lose stock during the update.

### 6.3. Computing deltas from old state and requested state

Example:

~~~java
Map<String, Integer> oldQuantities = aggregateBySku(order.getLines());
Map<String, Integer> newQuantities = command.quantitiesBySku();

Set<String> allSkus = union(oldQuantities.keySet(), newQuantities.keySet());

for (String sku : sorted(allSkus)) {
    int oldQty = oldQuantities.getOrDefault(sku, 0);
    int newQty = newQuantities.getOrDefault(sku, 0);
    int delta = newQty - oldQty;

    if (delta > 0) {
        reserveAdditional(sku, delta);
    } else if (delta < 0) {
        releaseReservation(sku, -delta);
    }
}
~~~

This is conceptual logic. SKU options/warehouses/lots/bundles must be handled separately if the reservation key is not just SKU.

### 6.4. Consistent lock ordering

When amending multiple SKUs, two transactions can lock SKUs in opposite orders and deadlock.

Example:
- T1 locks A then waits for B.
- T2 locks B then waits for A.

One way to reduce risk is sorting inventory keys in a stable order before locking/updating. This does not eliminate all deadlocks, but reduces wait cycles caused by inconsistent access order.

### 6.5. Recalculating totals from authoritative inputs

Do not accept `subtotal`, `taxTotal`, or `grandTotal` from the client. The service recalculates from:
- Current prices or guaranteed quotes.
- New quantities.
- Discount eligibility.
- Tax rules.
- Shipping method/address.
- Currency/rounding policy.

If prices changed since order creation, the business must choose:
- Keep the quoted price if still valid.
- Require the user to accept the new price.
- Reject the edit and require creating a new order.
- Recalculate per contract policy.

### 6.6. Updating the aggregate in one transaction

~~~java
@Transactional
public void amendOrder(
        OrderId orderId,
        AmendOrderCommand command) {

    Order order = orders.findByIdForUpdate(orderId)
        .orElseThrow(OrderNotFoundException::new);

    order.assertEditable();

    Map<String, Integer> oldQty = order.quantitiesBySku();
    Map<String, Integer> newQty = command.quantitiesBySku();

    adjustReservations(oldQty, newQty);

    PricedOrder newPrice = pricing.reprice(command, order);

    order.replaceLines(newPrice.lines());
    order.updateTotals(newPrice.totals());
    order.recordAmendment(command.actorId());

    outbox.save(OutboxEvent.orderAmended(order));
}
~~~

`findByIdForUpdate` can be implemented using `PESSIMISTIC_WRITE`, or optimistic locking can be used depending on business contention. If `adjustReservations` fails, the exception must roll back all order lines/totals/outbox changes in the transaction.

### 6.7. Amending an order whose payment is authorized/captured

If the order already has authorization/capture:
- Increasing the total may require additional payment authorization or void/re-authorize.
- Decreasing the total may require a partial refund.
- Changing the address may require updating the carrier/shipping label.
- Changing items may affect fulfillment that has already started.

Do not call the payment gateway inside a transaction holding locks. Write the adjustment request to workflow/outbox; update state based on the provider result in a separate transaction. If the business does not support amendments after payment, reject explicitly and require cancel/recreate.

## 7. Designing the transaction for order cancellation

### 7.1. Cancellation is a state transition

Do not treat cancel as merely:

~~~java
order.setStatus(OrderStatus.CANCELLED);
~~~

Order cancellation may require:
- Checking whether the current status permits cancellation.
- Ensuring items have not been delivered or subject to another return policy.
- Releasing inventory reservations.
- Releasing coupon/promotion usage if policy allows.
- Recording cancel reason/actor/time.
- Creating a refund request if payment was captured.
- Sending notifications.
- Notifying shipping/fulfillment if instructions were already sent.
- Saving an audit event.

Internal changes in the same database can commit together. Refund/shipping are external side effects outside the DB.

### 7.2. Example state machine

~~~text
PENDING_PAYMENT
   | payment authorized
   v
CONFIRMED
   | accepted by fulfillment
   v
PROCESSING
   | shipped
   v
SHIPPED
   | delivered
   v
DELIVERED

PENDING_PAYMENT / CONFIRMED / PROCESSING
   |
   | cancel allowed by policy
   v
CANCEL_PENDING_EXTERNAL
   |
   +--> reservation released
   +--> refund requested if required
   |
   v
CANCELLED
~~~

Actual state machines may differ. For instance, an order may be marked `CANCELLED` immediately when the cancel request is accepted while refund has its own `REFUND_PENDING` state, or the order remains `CANCEL_PENDING` until the carrier/payment provider confirms. Define status meanings clearly so UI and operations do not misinterpret them.

### 7.3. Cancel transaction in the same database

~~~java
@Transactional
public void requestCancellation(
        OrderId orderId,
        CancelOrderCommand command) {

    Order order = orders.findByIdForUpdate(orderId)
        .orElseThrow(OrderNotFoundException::new);

    order.assertCancellationAllowed();

    releaseAllActiveReservations(order.getId());

    order.markCancellationRequested(
        command.reason(),
        command.actorId()
    );

    if (payments.requiresRefund(order)) {
        outbox.save(OutboxEvent.refundRequested(order));
    }

    outbox.save(OutboxEvent.orderCancellationRequested(order));
}
~~~

Here:
- Reservation release and order state change happen in the same transaction.
- Outbox events are only published after DB commit by a worker.
- The payment provider is not called directly within this transaction.

### 7.4. Releasing reservations must be idempotent

If a cancellation request is retried, inventory must not be added back twice.

One approach:
- Reservations have statuses `ACTIVE`, `RELEASED`, `CONSUMED`, `EXPIRED`.
- Transition `ACTIVE -> RELEASED` only once.
- Add back available quantity only when the transition succeeds.
- Use conditional updates/row locks and appropriate unique/reference constraints.

Example:

~~~sql
UPDATE inventory_reservations
SET status = 'RELEASED',
    released_at = CURRENT_TIMESTAMP
WHERE id = :reservationId
  AND status = 'ACTIVE';
~~~

Only if the affected row count is 1 do you restore stock. Two concurrent cancellation retries for the same reservation will not double-credit stock if the transition and stock update share the same transaction.

### 7.5. Canceling after goods have shipped

Once goods have shipped, releasing a reservation is usually wrong because inventory has already left the warehouse. The business flow may need:
- Canceling delivery if the carrier still permits it.
- Creating a return authorization.
- Restocking after goods return and pass inspection.
- Refunding per policy.
- Tracking return/refund status separately.

Do not immediately increment stock on receiving a cancel request while the goods are with the carrier or customer.

### 7.6. Canceling while payment is in progress

If payment authorization is pending, cancellation and the provider callback can arrive concurrently. You need to:
- Correlate provider events via payment intent/reference.
- Define valid transitions from the current state.
- Idempotently void authorization if needed.
- Never mark refund complete merely because a request was sent.
- Handle late callbacks using state machine/version checks.

Order status and payment status should be two state machines with well-defined relationships.

## 8. Spring @Transactional: applying it properly

### 8.1. Place annotations at the service boundary

~~~java
@Service
public class OrderApplicationService {

    @Transactional
    public OrderId placeOrder(PlaceOrderCommand command) {
        // Use case.
    }

    @Transactional
    public void amendOrder(AmendOrderCommand command) {
        // Use case.
    }

    @Transactional
    public void cancelOrder(CancelOrderCommand command) {
        // Use case.
    }
}
~~~

Spring transactions are typically managed via proxies. When a method is invoked through the proxy, an interceptor starts/joins the transaction and then commits or rolls back based on the outcome.

### 8.2. Self-invocation does not go through the proxy

Example:

~~~java
@Service
public class OrderService {

    public void process() {
        placeOrder(); // internal call on the same object
    }

    @Transactional
    public void placeOrder() {
        // ...
    }
}
~~~

In default proxy-based transaction management, an internal call `this.placeOrder()` bypasses the proxy, so the annotation on the called method may not be applied as expected.

Solutions:
- Call the transactional method on another Spring bean.
- Place the transaction on the externally invoked entry-point method.
- Use `TransactionTemplate` when programmatic boundaries are needed.
- Do not rely on self-invocation to create nested transactions.

### 8.3. Visibility and proxy types

Proxy limitations can depend on proxy mode (JDK interface proxy vs class-based proxy), Spring version, and method visibility. Place transactions on public application service methods by clear convention and verify configuration. Do not assume annotations on private/internal methods will always be intercepted.

### 8.4. REQUIRED propagation

By default, `@Transactional` usually uses `Propagation.REQUIRED`:
- If no transaction exists, start a new one.
- If a transaction already exists, join the existing transaction.

This is usually the right choice for repository/service calls belonging to the same use case.

~~~java
@Transactional
public void placeOrder(...) {
    inventoryService.reserve(...); // REQUIRED joins the transaction
    orderRepository.save(...);
}
~~~

If `reserve` throws a runtime exception, the shared transaction can roll back.

### 8.5. REQUIRES_NEW needs a clear reason

`Propagation.REQUIRES_NEW` suspends the current transaction and opens an independent transaction. It can be useful for audit/telemetry that the business requires to commit separately, but poses risks if used for core business data.

Example of what to avoid:
- Order insert in outer transaction.
- Inventory reservation runs with `REQUIRES_NEW` and commits.
- Order insert later fails.
- Stock remains reserved for a nonexistent order.

This is a partial commit. When order and reservation in the same database require atomicity, let them join the same `REQUIRED` transaction.

### 8.6. NESTED does not mean distributed transaction

`NESTED` usually relies on savepoints if the transaction manager/resource supports them. It can roll back part of the work to a savepoint within the current transaction, while the outer transaction still retains the ability to roll back everything.

Do not use `NESTED` to coordinate a payment provider, message broker, or another database. Savepoints only control a transaction resource that supports them.

### 8.7. Read-only transactions

Query service:

~~~java
@Transactional(readOnly = true)
public OrderView getOrder(OrderId id) {
    // Load and map read model.
}
~~~

`readOnly=true` is a hint to the transaction manager/provider/connection; enforcement depends on the platform. Do not use it as authorization or an absolute guarantee that writes are impossible. Reading an order in a read-only transaction expresses intent and can optimize flush behavior.

### 8.8. Transaction timeout

A timeout can be set for a transaction:

~~~java
@Transactional(timeout = 5)
public void amendOrder(...) {
    // Short database work.
}
~~~

Timeout semantics depend on the transaction manager/provider/driver. It does not automatically abort an external HTTP call or every running SQL statement immediately. Configure query timeouts/lock timeouts/network timeouts separately if needed.

## 9. Rollback rules and exception handling

### 9.1. Runtime exceptions by default

Spring transactions by default typically roll back when a method throws a `RuntimeException` or `Error`. Checked exceptions do not necessarily trigger a rollback by default.

Example:

~~~java
@Transactional
public void placeOrder(...) throws PricingException {
    // PricingException is a checked exception.
}
~~~

If `PricingException` must roll back the transaction:

~~~java
@Transactional(rollbackFor = PricingException.class)
public void placeOrder(...) throws PricingException {
    // ...
}
~~~

`noRollbackFor` can be used for special exceptions, but only when the business genuinely wants to commit changes made before that exception.

### 9.2. Do not swallow exceptions and return a normal error result

Dangerous example:

~~~java
@Transactional
public Result placeOrder(...) {
    try {
        inventory.reserve(...);
    } catch (InsufficientStockException ex) {
        return Result.failed("Out of stock");
    }

    orders.save(...);
    return Result.success();
}
~~~

If an exception is caught without marking rollback-only, the transaction can commit changes already executed beforehand. If the business wants the entire operation to fail, let the exception escape the transactional method or explicitly mark rollback-only.

Another option is returning failure before any writes, or returning a domain result without performing any mutations when validation fails.

### 9.3. Checked exceptions and wrapping

You can translate errors into runtime domain exceptions:

~~~java
catch (PricingException ex) {
    throw new OrderPricingFailedException(ex);
}
~~~

Or declare `rollbackFor`. Keep exception types meaningful to the application layer and log the root cause appropriately.

### 9.4. Transactions already marked rollback-only

An inner component can mark a transaction rollback-only. If an outer method catches the exception and continues, Spring can throw `UnexpectedRollbackException` at commit.

Do not assume catching an exception means the transaction can still commit. Once an operation marks the transaction rollback-only, the current transaction cannot return to normal commit state.

### 9.5. Database constraint violations often occur at flush/commit

Hibernate can defer SQL until flush. A successful `save()` does not mean the database accepted the row. Constraint violations can surface when:
- Calling `flush()`.
- A query triggers auto-flush.
- The transaction commits.

If you need to catch a constraint error at a specific boundary, flush intentionally, keeping in mind that after a persistence exception the transaction may already be rollback-only. Do not continue using a failed persistence context as if nothing happened.

## 10. Concurrency control: optimistic and pessimistic locking

### 10.1. Optimistic locking with @Version

Order entity:

~~~java
@Entity
public class Order {

    @Id
    private UUID id;

    @Version
    private long version;

    // ...
}
~~~

On update, Hibernate includes the version in a predicate equivalent to:

~~~sql
UPDATE orders
SET status = ?, version = version + 1
WHERE id = ?
  AND version = ?;
~~~

If the row count is 0, another transaction changed the version or the row is no longer eligible; Hibernate throws an optimistic locking exception per provider integration.

Appropriate when:
- Conflicts are rare.
- You want to avoid holding locks while a user edits a form.
- Clients can reload/retry on version conflict.

### 10.2. Version in HTTP commands

Clients can send the version they read:

~~~java
public record AmendOrderCommand(
    UUID orderId,
    long expectedVersion,
    List<OrderLineRequest> lines
) {}
~~~

The service checks version/state before mutating. `@Version` on the entity remains the final guard when two transactions load the same version concurrently. Version can be exposed via ETag/If-Match so the HTTP API supports optimistic concurrency.

### 10.3. Pessimistic locking

Spring Data JPA can declare a lock:

~~~java
public interface OrderRepository
        extends JpaRepository<Order, UUID> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select o from Order o where o.id = :id")
    Optional<Order> findByIdForUpdate(UUID id);
}
~~~

Row locking serializes competing mutations on the same order, such as amend and cancel. The lock is held until transaction completion per database/provider semantics.

Use when:
- Conflicts are frequent.
- Mutations require sequential read-modify-write.
- Business logic must decide based on the latest state.
- The critical section is short.

Do not hold pessimistic locks while calling remote services or waiting on users.

### 10.4. Lock inventory in a consistent order

If an order needs multiple SKUs, lock/update inventory rows in a fixed SKU/warehouse order. This reduces deadlocks caused by differing lock orders.

You must still handle deadlocks/serialization failures that may arise from other transactions or execution plans. Retry the transaction with a bound and only when the use case is idempotent.

### 10.5. Isolation levels

Isolation governs how transactions see each other's writes:

- `READ_COMMITTED`: each statement typically sees data committed prior to that statement, depending on the DB.
- `REPEATABLE_READ`: transaction retains snapshot/read stability per database semantics.
- `SERIALIZABLE`: database attempts to execute as if transactions ran serially; may abort a transaction when detecting a serialization conflict.

Do not assume the same isolation name has identical semantics across every database. For example, PostgreSQL and MySQL InnoDB differ in snapshots, locking reads, and phantom handling.

Do not raise every order transaction to SERIALIZABLE just to avoid overselling. Conditional inventory updates, unique constraints, versioning, or row locks are usually more targeted. Choose isolation by invariant and measure contention.

## 11. Idempotency and duplicate requests

### 11.1. Why can a request run multiple times?

- Client timeout after server commit but before receiving the response.
- API gateway retries.
- Mobile app resends due to network drop.
- User double-click.
- Message broker redelivery.
- Worker crashes after calling provider but before recording the result.

HTTP POST is not automatically exactly-once. An ACID transaction does not prevent the same business command from being submitted again in another transaction.

### 11.2. Idempotency key for create

A database unique constraint is the final layer of protection:

~~~sql
CREATE UNIQUE INDEX ux_order_customer_idempotency
ON orders (customer_id, idempotency_key);
~~~

When a request with the same key arrives again:
- If the order is already committed, return the existing order.
- If the first request is still processing, the second request can hit the unique conflict and read the result.
- If the first request rolled back, the second request can become the request that creates it successfully.

Store a payload hash or request fingerprint so the same key with a different body is rejected, preventing key reuse for a different intent.

### 11.3. Idempotency for cancel

Order cancellation may be invoked multiple times:
- If the order is already canceled under the same policy, return the existing result.
- Do not release reservations a second time.
- Do not create a new refund request on each retry.
- Use a unique business key for refund requests, e.g., order/payment/refund operation ID.

### 11.4. Idempotency for consumers

Outbox/message consumers should store `event_id` or an inbox record with a unique constraint. When receiving an event again:
- If already processed, do not repeat side effects.
- If not yet processed, update business state and the inbox marker in the same local transaction.
- If provider calls can be retried, use a provider idempotency key/correlation ID.

Do not rely on broker delivery modes to claim business-level exactly-once execution.

## 12. Outbox pattern: committing state and events together

### 12.1. The dual-write problem

If code does:

~~~java
@Transactional
public void placeOrder(...) {
    orderRepository.save(order);
    messageBroker.publish(new OrderPlaced(order.getId()));
}
~~~

There are two failure windows:
1. DB commit succeeds, message publish fails → order exists but workers never know.
2. Publish succeeds, DB commit fails → workers receive an event for a nonexistent order.

This is the dual-write problem across two systems.

### 12.2. Writing the outbox in the same transaction

Outbox table:

~~~text
outbox_event
  event_id
  aggregate_type
  aggregate_id
  event_type
  payload
  occurred_at
  published_at
  attempts
  status
~~~

Inside the order creation transaction:

~~~java
orders.save(order);
outbox.save(OutboxEvent.orderPlaced(order));
~~~

Both the order and the outbox record commit or roll back together because they share the same database transaction.

### 12.3. Worker publishing after commit

Worker:
1. Claims a batch of unpublished events.
2. Publishes to broker/provider.
3. Marks published after publishing succeeds.
4. Retries on error.
5. Uses a mechanism to prevent multiple workers from claiming the same event, e.g., leases/row locking or `SKIP LOCKED` depending on the DB.

If publishing succeeds but the worker crashes before marking published, the event may be republished. Consumers must be idempotent.

### 12.4. Do not hold a DB transaction open during slow publishing

You can claim events in a short transaction and commit a lease, publish outside the transaction, and then update the result in a new transaction. This reduces lock duration and connection usage.

Lease expiry/visibility timeout is required so events get reprocessed if a worker dies after claiming them.

## 13. Payment, shipping, and sagas

### 13.1. Why not call the payment gateway inside @Transactional?

Example:

~~~java
@Transactional
public void placeOrder(...) {
    inventory.reserve(...);
    orders.save(order);
    paymentGateway.authorize(...); // network call
}
~~~

If the provider takes 8 seconds:
- The DB transaction holds a connection and locks for 8 seconds.
- The pool can exhaust as load increases.
- The provider may time out while the authorization outcome remains unknown.
- A DB rollback cannot undo a payment authorization that succeeded.
- Retrying the request can authorize twice if the provider does not receive an idempotency key.

Move payment to a post-commit workflow. The database transaction records `PENDING_PAYMENT` and an outbox event; a worker calls the provider with an idempotency key. Callbacks/results update state in a separate transaction.

### 13.2. Sagas for multi-system workflows

A saga is a sequence of local transactions, each committing in the system that owns the data. When a later step fails, the workflow runs appropriate compensating actions rather than rolling back across all systems.

Example:
1. Create order in `PENDING_PAYMENT`, reserve stock, write outbox.
2. Payment service authorizes.
3. If authorization succeeds, update payment and order to `CONFIRMED`.
4. Fulfillment service receives processing command.
5. If authorization fails, cancellation workflow releases reservations.
6. If fulfillment fails after capture, workflow can request a refund.

Diagram:

~~~text
Create order + reserve stock
          |
          v
Request payment authorization
       /       \
   success      failure
     |             |
     v             v
Confirm order   Cancel order
     |             |
     v             v
Start fulfillment  Release reservation
~~~

### 13.3. Compensation is not rollback

For example, payment capture already succeeded. You cannot roll back the provider's ledger with a JDBC rollback. You can issue a new refund transaction. A refund is a separate business operation that can fail, remain pending, or require retries.

Compensation requires:
- Correlation with the original operation.
- Its own idempotency key.
- A state machine.
- Retry/backoff.
- Manual intervention when it cannot complete automatically.
- An audit trail.

### 13.4. Choosing orchestration vs choreography

- **Orchestration:** a workflow coordinator tracks state and invokes subsequent steps. Easy to see the full order process, though the coordinator must be durable and not hold business state only in memory.
- **Choreography:** services emit/receive events and react autonomously. Avoids a central coordinator, though flows can become hard to observe and prone to event cycles.

For complex order/payment/inventory flows, orchestration often makes operations and support easier. Whichever you choose, each service still maintains its own local transaction boundary and idempotent handlers.

## 14. Transactional events and after-commit behavior

### 14.1. Spring @TransactionalEventListener

Spring can register listeners by transaction phase:

~~~java
@Component
public class OrderNotificationListener {

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void onOrderPlaced(OrderPlacedEvent event) {
        // Trigger notification after commit.
    }
}
~~~

The listener is only processed at the corresponding phase when a transaction is active. If behavior is needed without an active transaction, review `fallbackExecution` and decide explicitly.

### 14.2. AFTER_COMMIT does not replace outbox

If the process dies after DB commit but before the listener sends an email/publishes an event, the event can be lost. `@TransactionalEventListener(AFTER_COMMIT)` is useful for local in-process behavior, but does not guarantee durable delivery across process crashes.

If an event must be delivered durably, write an outbox record within the transaction and process it via a worker.

### 14.3. AFTER_ROLLBACK and AFTER_COMPLETION

Other phases can serve cleanup/telemetry:
- `AFTER_ROLLBACK`: react after rollback.
- `AFTER_COMPLETION`: runs after the transaction finishes regardless of commit or rollback.

Do not perform irreversible business side effects in a callback solely because it runs in a particular phase. Handling exceptions in `after-commit` also cannot roll back an already committed transaction.

## 15. Audit trails and status history

### 15.1. Audit records should share the transaction with business mutations

When amending/canceling an order, if auditing is a requirement, write the audit row in the same transaction:

~~~java
order.cancel(actorId, reason);
auditRepository.save(
    OrderAuditEntry.cancelled(order.getId(), actorId, reason)
);
~~~

If the order update commits while the audit write fails, the system loses required history. Sharing a transaction ensures both succeed or fail together.

### 15.2. Record appropriate actor, reason, and before/after state

An audit event may include:
- Order ID.
- Actor/user/service identity.
- Operation.
- Reason.
- Timestamp.
- Previous/new status.
- Version.
- Correlation/request ID.
- Fields necessary to reconstruct the decision.

Do not store unnecessary sensitive data in payloads/logs. Define retention, access control, and redaction policies.

### 15.3. Audit tables differ from application logs

Diagnostic logs can be rotated, sampled, or lack transactional guarantees. Business audit records need a schema/retention/access policy and must be committed with business state when integrity is required.

## 16. Common mistakes when setting transaction boundaries

### 16.1. Transactions that are too small

Each repository save commits separately:
- Order is saved.
- Reservation fails.
- Order still exists in an invalid state.

Solution: wrap the use case and local writes requiring atomicity in one transaction.

### 16.2. Transactions that are too large

One method wraps:
- Querying the catalog.
- Waiting for payment.
- Uploading documents.
- Sending email.
- Calling shipping API.
- Updating the database.

Solution: keep the transaction short, write workflow/outbox state, and process external work outside the transaction.

### 16.3. REQUIRES_NEW for part of core business logic

Reservation commits separately, then the order transaction rolls back. Solution: let core database mutations join the same transaction, or move to a saga if data ownership differs across databases.

### 16.4. Catching an exception and continuing to commit

An inventory step fails, but the service catches it and still saves the order. Solution: do not continue when invariants no longer hold; throw/roll back or return a validation result prior to any writes.

### 16.5. Relying on save() to assume DB writes completed

Hibernate can defer SQL until flush/commit. Constraint violations can surface late. Solution: understand flush timing, flush intentionally when needed, and do not reuse a persistence context after a persistence exception as normal state.

### 16.6. Using readOnly=true for methods with writes

Read-only is a hint and behavior depends on the platform. If a use case needs to modify orders/reservations, use a clear read-write transaction; do not rely on the provider happening to flush anyway.

### 16.7. Letting the controller open the transaction

The controller may serialize responses or perform slow steps after calling the service. Solution: the application service owns the transaction and returns a DTO/ID after the transaction completes.

### 16.8. Calling a @Transactional method via self-invocation

Internal calls can bypass the proxy. Solution: place the boundary at the entry method via a Spring bean or use `TransactionTemplate`.

### 16.9. Not handling concurrent amend and cancel

Two requests both load a CONFIRMED order; one amends lines and one cancels. Without locks/versions, both could commit conflicting states or one could overwrite the other.

Solution: conditional state transitions, optimistic versioning, or pessimistic locking; test two competing requests.

### 16.10. Releasing inventory multiple times

Cancellation retries credit available stock a second time. Solution: conditional reservation state transition, crediting stock only when `ACTIVE -> RELEASED` succeeds in the same transaction.

## 17. Example service design across the three use cases

### 17.1. Application service

~~~java
@Service
@RequiredArgsConstructor
public class OrderApplicationService {

    private final OrderRepository orders;
    private final InventoryService inventory;
    private final PricingService pricing;
    private final OutboxRepository outbox;
    private final OrderAuditRepository audit;

    @Transactional
    public OrderId create(PlaceOrderCommand command) {
        // Validate command, idempotency, customer and address.
        // Price items.
        // Reserve stock.
        // Persist order + lines.
        // Persist audit/outbox.
        return null;
    }

    @Transactional
    public void amend(AmendOrderCommand command) {
        // Load order with lock/version.
        // Verify editable state.
        // Compute inventory deltas.
        // Reprice and replace lines/totals.
        // Persist audit/outbox.
    }

    @Transactional
    public void cancel(CancelOrderCommand command) {
        // Load order with lock/version.
        // Verify cancellation policy.
        // Release active reservations once.
        // Transition order and write audit/outbox.
    }
}
~~~

These methods are entry points for application use cases. Helper methods in the same class do not start new transactions; they execute within the transaction opened by the proxy for the public method.

### 17.2. Domain methods encapsulate state transitions

Instead of the service setting status directly in many places:

~~~java
public void confirm() {
    if (status != OrderStatus.PENDING_PAYMENT) {
        throw new InvalidOrderTransitionException(status);
    }
    status = OrderStatus.CONFIRMED;
}

public void requestCancellation(
        String reason,
        UUID actorId) {

    if (!status.canBeCancelled()) {
        throw new OrderCannotBeCancelledException(status);
    }

    status = OrderStatus.CANCEL_PENDING;
    this.cancellationReason = reason;
    this.cancelledBy = actorId;
}
~~~

Domain methods protect the state machine. Transactions ensure related state changes are stored atomically; they do not replace domain validation.

### 17.3. Repository lock method

~~~java
public interface OrderRepository
        extends JpaRepository<Order, UUID> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select o from Order o where o.id = :id")
    Optional<Order> findForUpdate(@Param("id") UUID id);
}
~~~

If using optimistic locking instead of pessimistic locking, load the entity normally and rely on `@Version`; map conflicts to an appropriate response, e.g., HTTP 409.

### 17.4. Do not return managed entities outside the transaction

After the service commits, return:
- Order ID.
- A DTO snapshot.
- A separate read-model query.

Do not return managed entities so controllers can keep accessing lazy collections after the transaction ends. Doing so can cause `LazyInitializationException` or accidentally issue extra queries outside the transaction boundary.

## 18. Testing transaction boundaries

### 18.1. Test rollback when inventory is insufficient

Scenario:
1. Inventory has 1 unit.
2. Command requests 2 units.
3. Order creation fails.
4. Assert no order exists.
5. Assert inventory is unchanged.
6. Assert no outbox event exists.

Tests should run against a real database when verifying atomic updates/locking/dialects. If testing only domain validation, unit tests may suffice.

### 18.2. Test full commit

When creation succeeds, assert in a new transaction/context:
- Order exists.
- Lines are correct.
- Totals are correct.
- Reservations are correct.
- Outbox record exists.
- Audit record exists.

Do not assert only object state before flush, because entities may still exist only in the persistence context.

### 18.3. Test rollback after a step has mutated state

Force a failure after reservation succeeds but before the order completes. When the transaction rolls back:
- Reservation must return to its initial state.
- Available/reserved quantities must be accurate.
- Order/lines do not exist.
- Outbox/audit records do not exist.

This is direct evidence for the boundary.

### 18.4. Test concurrent amend and cancel

Use two threads/transactions:
- T1 starts amending and loads order version V.
- T2 starts canceling the same order.
- Synchronize the competing timing.
- Commit one operation.
- The remaining operation must be serialized or fail the version/state check.
- Final state must be valid, with no incorrect inventory deltas.

Each thread needs its own transaction and persistence context; never share an `EntityManager`.

### 18.5. Test idempotency

Send the same create command/key twice, including concurrently:
- Only one order exists.
- Stock is reserved only once.
- Both callers receive the same order identity or a consistent result.
- Only one logical event/payment authorization request exists.

Repeat cancel:
- Reservations are released only once.
- Refund requests are not duplicated.
- Status does not regress.

### 18.6. Test the outbox crash window

Simulate:
- Order/outbox commit succeeds.
- Worker publish succeeds.
- Worker crashes before marking published.
- Worker retries and republishes.
- Consumer idempotency ensures only one business effect.

This test proves the system tolerates at-least-once delivery.

### 18.7. Be careful with @Transactional on test methods

Spring test transactions usually roll back after each test method. This is convenient for fixtures, but can hide:
- Commit-time constraints.
- After-commit listeners.
- Worker thread visibility.
- Independent transaction behavior.

Concurrency/outbox tests usually need explicit transaction boundaries and may not annotate the test method with `@Transactional`. Commit fixtures before worker/other connections read them.

## 19. Transaction boundaries when services use separate databases

If the Order Service, Inventory Service, and Payment Service own separate databases:
- Order Service's JPA transaction only commits Order DB data.
- Inventory reservation is Inventory Service's local transaction.
- Payment authorization is Payment Service/provider's local operation.
- No single `@Transactional` rolls everything back atomically.

Use a saga:
1. Order creates `PENDING` and emits `ReserveInventory`.
2. Inventory creates a reservation or returns `InsufficientStock`.
3. If reservation succeeds, Order workflow requests payment authorization.
4. If payment fails, workflow requests releasing reservations and canceling the order.
5. If payment succeeds, the order is confirmed.
6. Each message carries an event ID/idempotency key; each participant writes inbox/outbox in its local transaction.

You need a state machine for the saga, timeouts, retries, compensation, and manual repair. Do not use XA/distributed transactions by default; only consider them when all resources and the operational environment support them and the trade-offs fit.

## 20. Troubleshooting transactions in order workflows

| Symptom | Possible cause | Investigation direction |
|---|---|---|
| Order exists but inventory was not reserved | Repository transactions committed separately or reservation in another service failed | Identify transaction manager/database ownership; check atomic boundary |
| Stock deducted but order does not exist | Reservation used `REQUIRES_NEW` or a different database | Check propagation; use same transaction or saga compensation |
| Two orders oversell the same SKU | Read-check-write not atomic | Conditional UPDATE, lock/version, DB constraint |
| Two orders share an idempotency key | Only SELECT before INSERT, missing unique constraint | Unique key + handle conflict/read existing result |
| Amend overwrites another change | Lost update, missing `@Version`/lock | Optimistic/pessimistic locking and HTTP version |
| Cancel and amend both succeed invalidly | State transitions not serialized | Conditional state update, lock/version, invariant tests |
| Reservation credited back twice | Cancel/retry not idempotent | Conditional reservation state transition inside transaction |
| Transaction does not roll back on checked exception | Default rollback rules | `rollbackFor` or wrap into runtime domain exception |
| Exception caught yet data still commits | Method returns normally and transaction not rollback-only | Rethrow/mark rollback-only; do not swallow business failures |
| `UnexpectedRollbackException` | Inner operation marked rollback-only, outer caught and continued | Find rollback-only marker and propagation path |
| `@Transactional` has no effect | Self-invocation or method not invoked via proxy | Check bean boundary/proxy mode |
| `LazyInitializationException` in controller | Entity returned outside transaction and lazy relation accessed later | Map DTO inside service/read transaction |
| Constraint violation appears at commit | SQL deferred to flush/commit | Flush intentionally, handle rollback-only transaction |
| Connection pool exhausted during slow payment | Network call inside DB transaction | Outbox/worker, short transactions |
| Payment succeeded yet order stays pending | Provider response/callback lost or update failed | Reconcile provider, idempotent callback, durable workflow |
| Order canceled yet refund pending | External refund is async | Model payment/refund state separately, retry, and operations dashboard |
| Event lost after DB commit | Direct message publish before/after commit not durable | Transactional outbox |
| Event published twice | Worker crashed after publish before marking published | Consumer inbox/idempotency |
| Deadlock when amending multiple SKUs | Different lock order | Sort keys, keep transactions short, bounded retry |
| Rollback test misses after-commit checks | Test transaction rolled back | Test real commit and separate worker/connection |
| Bulk JPQL update leaves entity stale | Bulk update bypasses persistence context synchronization | Clear/refresh or avoid holding managed entities |
| Canceling shipped order increases stock | Wrong lifecycle reservation release | Separate return/inspection/restock workflow |
| Total diverges from lines | Total accepted from client or inconsistent rounding | Server-side pricing snapshot and currency policy |

## 21. Practice exercises

### Exercise 1 — Choose transaction boundary

Creating an order requires inserting the order, order lines, and reserving stock in the same database.

**Question:** Where should the transaction be placed?

**Answer:** On the application service method for the create use case; repository calls join the same transaction.

### Exercise 2 — Payment gateway

Payment authorization takes 10 seconds and sits inside a `@Transactional` method.

**Question:** What are the risks?

**Answer:** Holds DB connections/locks for the duration of the network call; DB rollback cannot undo the payment provider either. Use an outbox/post-commit workflow.

### Exercise 3 — Stock race

Two requests both read `available quantity = 1` and each needs 1.

**Question:** Is read-check-write sufficient?

**Answer:** No. Use conditional UPDATE/locks/versioning and verify the affected row count.

### Exercise 4 — Reservation failure

Stock reservation succeeds for one SKU, but the second SKU is out of stock.

**Question:** Expected outcome if in the same DB transaction?

**Answer:** All reservation/order/outbox writes roll back; never leave a partial order.

### Exercise 5 — REQUIRES_NEW

Inventory reservation commits independently, then the order insert fails.

**Question:** What is the problem?

**Answer:** Stock remains reserved for a nonexistent order. Core writes in the same DB should participate in the `REQUIRED` transaction.

### Exercise 6 — Duplicate POST

The client times out and resends the create request.

**Question:** Does an ACID transaction prevent creating a second order?

**Answer:** No. An idempotency key and a unique constraint in the database are needed.

### Exercise 7 — Amend quantity

Order has SKU-A quantity 2; user changes it to 5.

**Question:** How much should inventory change?

**Answer:** Reserve an additional delta of 3 while updating lines/totals in the transaction.

### Exercise 8 — Reduce quantity

Order has SKU-A quantity 5; user changes it to 2.

**Question:** Should you release all 5 and re-reserve 2?

**Answer:** Usually unnecessary; release the delta of 3 to reduce contention and the risk of losing stock.

### Exercise 9 — Amend price

Client sends `grandTotal=1`.

**Question:** Should this value be used?

**Answer:** No. The server recalculates from authoritative pricing/tax/discount rules and stores snapshots.

### Exercise 10 — Shipped order

User calls cancel.

**Question:** Should stock be released immediately?

**Answer:** No. The goods have left the warehouse; a carrier cancellation or return/inspection/restock workflow is required.

### Exercise 11 — Cancel retry

Two cancel requests for the same reservation run concurrently.

**Question:** How do you avoid crediting stock twice?

**Answer:** Conditional transition `ACTIVE -> RELEASED`; only the transaction winning the transition adds back available quantity.

### Exercise 12 — Optimistic lock

Two users both load order version 7 and edit it.

**Question:** Who commits?

**Answer:** One transaction updates the version first; the other receives an optimistic lock conflict and must reload/reconcile.

### Exercise 13 — Pessimistic lock

Amend and cancel frequently compete on the same order.

**Question:** What can be used?

**Answer:** `PESSIMISTIC_WRITE` in a short transaction, after evaluating lock contention and timeouts.

### Exercise 14 — Checked exception

Pricing service throws a checked `PricingException` after a write.

**Question:** Does Spring roll back by default?

**Answer:** Not necessarily. Use `rollbackFor` or wrap into a runtime exception if business rules require rollback.

### Exercise 15 — Catching exception

Service catches `InsufficientStockException` and returns a failure object.

**Question:** Is the transaction guaranteed to roll back?

**Answer:** No. If the exception is swallowed and the transaction is not rollback-only, prior writes may commit.

### Exercise 16 — Self-invocation

A method in a bean calls another `@Transactional` method on the same bean.

**Question:** Is the transaction proxy guaranteed to activate?

**Answer:** Not in default proxy-based mode; internal calls bypass the proxy.

### Exercise 17 — Flush

`repository.save(order)` throws no error.

**Question:** Is the unique constraint guaranteed to have been checked?

**Answer:** No. SQL may execute at flush/commit; constraint violations can appear late.

### Exercise 18 — Outbox

Order commits successfully, but broker publish fails.

**Question:** How do you avoid losing the event?

**Answer:** Write an outbox row in the same order transaction; a worker retries publishing after commit.

### Exercise 19 — Duplicate event

Worker publishes an event and crashes before marking it published.

**Question:** Can the event reach the consumer twice?

**Answer:** Yes. Consumers need an inbox/event ID or idempotent business operations.

### Exercise 20 — Refund

Payment capture already succeeded, and the order is canceled afterward.

**Question:** Does JDBC rollback refund the money?

**Answer:** No. A dedicated refund operation, idempotency, status tracking, and reconciliation are needed.

### Exercise 21 — Multi-database

Inventory lives in a different database from orders.

**Question:** Does one local `@Transactional` make both atomic?

**Answer:** No. Use a saga/reservation protocol, or distributed transactions if infrastructure and business requirements truly warrant them.

### Exercise 22 — Test transaction

A test method has `@Transactional` and rolls back at the end of the test.

**Question:** Does it prove a worker thread sees committed fixtures?

**Answer:** No. Fixtures may not be committed; explicit transaction boundaries/commits and a separate connection are needed.

### Exercise 23 — Bulk JPQL

Service bulk-updates inventory and then reads a previously loaded managed entity.

**Question:** Can it read stale state?

**Answer:** Yes. Bulk updates do not automatically synchronize the persistence context; refresh/clear or redesign access.

### Exercise 24 — Overly long transaction

A transaction holds a pessimistic lock while uploading a file.

**Question:** How to fix?

**Answer:** Upload/validate the file outside the transaction; the transaction only writes needed state/references once the file is ready.

## 22. Order transaction design checklist

Before implementing a use case, determine:

1. At which application service method does the use case start and end?
2. Which business invariants must be protected?
3. Which tables/aggregates live in the same database?
4. Which writes must commit/roll back together?
5. Are there external APIs/messages/emails that must run after commit?
6. Is there outbox/inbox or saga state to persist?
7. Does the request have an idempotency key?
8. Are concurrent create/amend/cancel handled with conditional updates, versions, or locks?
9. Are inventory deltas computed properly from old/new state?
10. Can a reservation be released/consumed/expired at most once?
11. Do order/payment/fulfillment statuses have separate state machines?
12. Which decimal/currency/rounding policy does money calculation use?
13. Do rollback rules cover checked exceptions?
14. Are there dangerous self-invocations or `REQUIRES_NEW` usages?
15. Does the transaction hold connections during network/file/user waits?
16. At which boundary are flush/commit failures handled?
17. Are audit/outbox rows in the same transaction as business mutations?
18. Does optimistic/pessimistic locking have a timeout/retry policy?
19. Do tests prove rollback/commit/concurrency/idempotency?
20. When external workflows fail, what is the compensation/manual recovery process?

## 23. Summary

### 23.1. Boundaries for the three use cases

| Use case | Primary database transaction | Out-of-transaction workflow |
|---|---|---|
| Create order | Validate, reserve stock, create order/lines, calculate totals, audit/outbox | Payment authorization, notification, fulfillment |
| Amend order | Lock/version check, adjust reservation deltas, replace lines/totals, audit/outbox | Payment adjustment, shipping update, downstream sync |
| Cancel order | State transition, release active reservations once, audit/refund request outbox | Refund, carrier cancellation, email, return/restock |

### 23.2. Five principles

1. **Set transactions by use case and invariants.** Writes in the same database that must succeed or fail together belong in one local transaction.
2. **Keep transactions short.** Never hold JDBC connections/locks while waiting on payment, shipping, email, or users.
3. **Protect concurrency at the database.** Use conditional updates, constraints, `@Version`, or pessimistic locks per use case.
4. **Make side effects retryable.** Outbox/inbox, idempotency keys, and state machines handle duplicate deliveries and process crashes.
5. **Separate order, inventory, and payment states.** Canceling an order does not imply a refund is complete or goods are back in stock.

### 23.3. Decision diagram

~~~text
Does a use case need to change data?
              |
              v
Are all writes in the same database?
       /                    \
     Yes                     No
     |                        |
     v                        v
Are invariants atomic?   Local transactions
     |                   + saga/workflow
     v
Place @Transactional on
application service
     |
     v
Does it call external systems?
     /              \
    No              Yes
    |                |
    v                v
Commit DB       Write outbox/state
                inside transaction
                     |
                     v
                Worker calls external
                     |
                     v
             Retry/idempotency/
             compensation/reconcile
~~~

The most helpful design question is:

> "If the process stops right after any step, what data has committed, which external systems have received side effects, and will the next retry produce duplicate results or an invalid state?"

Once you can answer this question for create, amend, and cancel, your transaction boundaries align with real business behavior and failure modes.

## Official Documentation

- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html) — `@Transactional`, proxies, and transaction attributes.
- [Spring Framework — Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html) — `REQUIRED`, `REQUIRES_NEW`, and `NESTED`.
- [Spring Framework — Transaction Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html) — `@TransactionalEventListener` and transaction phases.
- [Spring Data JPA Reference](https://docs.spring.io/spring-data/jpa/reference/) — repository transactions, locking, and query methods.
- [Hibernate ORM User Guide](https://docs.hibernate.org/orm/current/userguide/html_single/Hibernate_User_Guide.html) — persistence context, flush, optimistic/pessimistic locking.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — entity lifecycle, transactions, locking, and persistence context contracts.
- [PostgreSQL Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html) — isolation semantics.
- [PostgreSQL Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html) — row/table locks and deadlocks.
- [PostgreSQL UPDATE](https://www.postgresql.org/docs/current/sql-update.html) — conditional updates and affected rows.
- [AWS Prescriptive Guidance — Saga Pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/saga.html) — local transactions and compensating actions.
- [Transactional Outbox Pattern](https://microservices.io/patterns/data/transactional-outbox.html) — solving dual-write between database and message broker.

> Snippets are design examples and must be adapted to your project's aggregates, database, transaction manager, and Spring/Hibernate versions. An ACID transaction only covers resources managed by the transaction manager; it does not roll back payment providers, brokers, or other service databases. Test concurrency and locking behavior on the actual database engine before relying on specific semantics.
