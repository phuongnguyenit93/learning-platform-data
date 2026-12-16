# Splitting a Side-Effect-Heavy Service Class into a Calculation Core and Coordinator

In object-oriented Java applications, a class like `OrderService`, `CheckoutService`, or `RegistrationService` often starts as a few simple lines. Over time, it takes on responsibilities for reading databases, looking up prices, checking business conditions, calling payment systems, writing audit logs, sending emails, reading the current time, and handling retries. A single method that both **decides what is right** and **performs external actions** becomes hard to test, hard to predict, and prone to partial failures.

Functional programming proposes a practical split: move decision logic computable from **known input data** into a **pure calculation core** (*functional core*); leave a **side-effecting coordinator** (*imperative shell/orchestrator*) to fetch data, invoke the core, perform writes, and manage outcomes. This is **not** advice to abandon object-oriented programming. Classes, interfaces, dependency injection, repositories, and transactions remain very useful in the coordination layer; pure functions, immutable values, and explicit result types make business decision logic easy to reason about.

This lesson belongs to the **Object-Oriented Integration** chapter of the **FUNCTIONAL_PROGRAMMING** module. We will practice a checkout workflow in Java 17, find the boundary between `read` and `decide`, represent decisions with sum types, turn decisions into testable plans, design atomic write ports, and understand why transactions, optimistic locking, outboxes, or idempotency **do not appear automatically** just from writing pure functions.

**Objective:** After this lesson, you can spot side effects mixed inside service classes; separate input snapshots from hidden dependencies; write deterministic decision functions; use a thin coordinating class and object-oriented ports; plan database-free tests for the core; and pinpoint exactly which parts still require runtime effect control.

> **Guiding Principle:** **The pure core decides based on data; the coordinator fetches data and executes decisions.** Purity does not replace transactions, access control, retries, task cancellation, or the reliability of external services.

## 1. Signs a Service Class Is Carrying Too Many Responsibilities

Suppose a checkout method executes all of the following steps:

~~~text
CheckoutService.checkout(request)
    |
    +-- read order and customer from database
    +-- fetch current time
    +-- read pricing rules from configuration
    +-- validate customer and quantity
    +-- compute total amount
    +-- decrement inventory
    +-- save order
    +-- send email
    +-- write audit log
    '-- return HTTP response
~~~

In this diagram, only a few steps are truly **pure decisions**: checking whether a quantity fits a snapshot, computing total from unit price and quantity, picking a rejection code when stock is insufficient, and generating notification content from available data.

The remaining steps may contain **effects**: I/O reads/writes, mutating durable state, reading clocks, network calls, or updating caches.

An anti-pattern sketch:

~~~java
// Sketch: database, mailer, audit, priceConfig...
// are undeclared; not a standalone example.
//
// class CheckoutService {
//     Receipt checkout(Request request) {
//         Customer customer = database.findCustomer(request.customerId());
//         Product product = database.findProduct(request.sku());
//         int fee = priceConfig.currentShippingFee();
//         long total = product.priceCents() * request.quantity() + fee;
//
//         if (!customer.active() || product.available() < request.quantity()) {
//             audit.write("REJECTED:" + request.requestId());
//             return Receipt.rejected();
//         }
//
//         database.decrementStock(request.sku(), request.quantity());
//         database.insertOrder(request, total);
//         mailer.send(customer.email(), "Order placed successfully");
//         audit.write("PAID:" + request.requestId());
//         return Receipt.approved(total);
//     }
// }
~~~

This code has multiple concurrent risks:

- Pricing and acceptance conditions depend on externally loaded data, hard to test with simple inputs.
- No checks for negative quantities, overflowing amounts, or consistency between product and order.
- Reading stock then updating in two steps is not atomic under concurrent requests.
- If decrementing stock succeeds yet inserting the order fails, state can drift out of sync.
- If sending email succeeds yet writing the audit fails, returning an error and retrying may send the email twice.
- `long` multiplication can silently overflow by default.
- A single unit test must configure many mocks just to verify a fee-calculation policy.

Putting everything in **one class** is not automatically wrong; the problem is **one execution path mixing business decisions with too many effects and infrastructure details**.

## 2. Classifying Operations: Pure Decisions vs. Effects

An effective refactoring technique is labeling each line by responsibility:

| Operation | Can be pure given complete inputs? | Notes |
| --- | --- | --- |
| `quantity > 0` | Yes | Value check |
| `unitPrice * quantity` | Yes | Needs numeric domain and overflow rules |
| `customer.active()` on snapshot | Yes | Does not prove account remains active at write time |
| `discount(rule, amount)` | Yes | Rules and numbers must be input data |
| `repository.load(id)` | No | Reads external state, can fail |
| `Instant.now()` | No | Result depends on clock |
| `UUID.randomUUID()` | Not in deterministic sense | Result uses random source |
| `repository.save(order)` | No | Writes durable state |
| `mailer.send(email)` | No | I/O, can partially fail |
| `logger.info(message)` | No if observable | Produces side effect |
| `new Plan(data)` with immutable values | Yes | Only constructs pure data from inputs |

**Classify by behavior, not syntax.** An object method can be completely pure; a static method or `Function<T,R>` lambda can still read a database or mutate global variables.

For business code, a helpful question is: “If I pass **the exact same set of input values** and nothing in the outside world changes, is the result identical with no observable side effects?” If yes, that step is a strong candidate for the pure core.

## 3. Functional Core, Imperative Shell Does Not Oppose OOP

General model:

~~~text
Request (HTTP / message / CLI)
                |
                v
    +-----------------------+
    | Coordinator / Service |
    | (imperative shell)    |
    +-----------------------+
       |                 |
       | read I/O        | write I/O
       v                 ^
    Snapshot         Commit / Outbox
       |                 ^
       v                 |
    +-----------------------+
    | Pure calculation core |
    | (functional core)     |
    | decide(snapshot)      |
    | -> Decision / Plan    |
    +-----------------------+
~~~

The typical sequence is:

1. The coordinator receives a command or request.
2. Adapters read needed data and convert it into **typed snapshots**.
3. The pure core validates data and computes a **decision** or **plan**.
4. The coordinator inspects the outcome and calls write ports or returns the appropriate response.
5. I/O adapters execute transactions, manage errors, retries, and resources.

Architecturally, this pairs naturally with **ports and adapters / hexagonal architecture** or object-oriented application services. You do not need to replace every interface with a Monad library or rewrite the entire project in functional style.

### The Pure Core Is a Data-Dependent Model

It can be described by type:

\[
\operatorname{decide} :
\operatorname{Facts}\rightarrow\operatorname{Decision}.
\]

Where `Facts` are values already read and validated sufficiently to decide; `Decision` can carry a `Plan` or a rejection code.

The infrastructure path takes the form:

~~~text
Request -> readFacts(Request) -> Facts
Facts   -> decide(Facts)     -> Decision
Decision -> commit(Plan)     -> CommitResult
~~~

`readFacts` and `commit` have effects; `decide` needs no I/O.

## 4. Start from Data Contracts, Not from Mocks

A weak refactoring merely splits a large method into smaller methods that still read global state:

~~~java
// More methods, yet hidden dependencies remain:
//
// long calculateTotal(Request request) {
//     long price = remoteCatalog.currentPrice(request.sku());
//     return price * request.quantity();
// }
//
// boolean canReserve(Request request) {
//     return inventoryRepository.getAvailable(request.sku())
//             >= request.quantity();
// }
~~~

Names like `calculateTotal` and `canReserve` sound pure, yet both still perform I/O. Tests remain coupled to infrastructure, and the two calls may read **two different points in time**.

Instead, design **input snapshots** for the calculation:

~~~java
record ProductSnapshot(
        String sku,
        long unitPriceCents,
        int available,
        long version
) {}

record CustomerSnapshot(
        String customerId,
        boolean active
) {}

record PricingSnapshot(long shippingFeeCents) {}
~~~

Now decision logic accepts those values directly without calling `repository` or `priceConfig`:

~~~java
// Conceptual sketch:
Decision decide(
        Request request,
        ProductSnapshot product,
        CustomerSnapshot customer,
        PricingSnapshot pricing
);
~~~

**Do not mistake a snapshot for eternal truth.** `ProductSnapshot` can change right after reading. The pure core decides based on the snapshot; the write step **must re-verify dynamic conditions** such as inventory version, remaining stock, or access permissions at commit time.

## 5. Complete Java 17 Example: Decision Core and Coordinator

Below is a self-contained example you can save as `CheckoutRefactorDemo.java` and compile with Java 17+. This version focuses on **business decisions and adapter boundaries**, without connecting to a real database.

~~~java
import java.util.Objects;

public class CheckoutRefactorDemo {

    record Request(
            String requestId,
            String customerId,
            String sku,
            int quantity
    ) {
        Request {
            Objects.requireNonNull(requestId, "requestId");
            Objects.requireNonNull(customerId, "customerId");
            Objects.requireNonNull(sku, "sku");
            if (requestId.isBlank()
                    || customerId.isBlank()
                    || sku.isBlank()) {
                throw new IllegalArgumentException("Missing identifier");
            }
        }
    }

    record ProductSnapshot(
            String sku,
            long unitPriceCents,
            int available,
            long version
    ) {
        ProductSnapshot {
            Objects.requireNonNull(sku, "sku");
            if (unitPriceCents < 0 || available < 0 || version < 0) {
                throw new IllegalArgumentException(
                        "Invalid product snapshot");
            }
        }
    }

    record CustomerSnapshot(String customerId, boolean active) {
        CustomerSnapshot {
            Objects.requireNonNull(customerId, "customerId");
        }
    }

    record PricingSnapshot(long shippingFeeCents) {
        PricingSnapshot {
            if (shippingFeeCents < 0) {
                throw new IllegalArgumentException("Negative fee");
            }
        }
    }

    record Facts(
            Request request,
            ProductSnapshot product,
            CustomerSnapshot customer,
            PricingSnapshot pricing
    ) {
        Facts {
            Objects.requireNonNull(request);
            Objects.requireNonNull(product);
            Objects.requireNonNull(customer);
            Objects.requireNonNull(pricing);
        }
    }

    enum RejectReason {
        INVALID_QUANTITY,
        CONTEXT_MISMATCH,
        INACTIVE_CUSTOMER,
        OUT_OF_STOCK,
        AMOUNT_OVERFLOW
    }

    sealed interface Decision permits Approved, Rejected {}

    record Rejected(RejectReason reason) implements Decision {}

    record Approved(Plan plan) implements Decision {}

    record Plan(
            String requestId,
            String customerId,
            String sku,
            int quantity,
            long expectedStockVersion,
            long amountCents
    ) {}

    // PURE CORE: does not read clock, database, or network.
    static Decision decide(Facts facts) {
        Objects.requireNonNull(facts);
        Request request = facts.request();
        ProductSnapshot product = facts.product();
        CustomerSnapshot customer = facts.customer();

        if (request.quantity() <= 0) {
            return new Rejected(RejectReason.INVALID_QUANTITY);
        }

        if (!request.sku().equals(product.sku())
                || !request.customerId().equals(customer.customerId())) {
            return new Rejected(RejectReason.CONTEXT_MISMATCH);
        }

        if (!customer.active()) {
            return new Rejected(RejectReason.INACTIVE_CUSTOMER);
        }

        if (request.quantity() > product.available()) {
            return new Rejected(RejectReason.OUT_OF_STOCK);
        }

        final long amount;
        try {
            long subtotal = Math.multiplyExact(
                    product.unitPriceCents(),
                    (long) request.quantity()
            );
            amount = Math.addExact(
                    subtotal, facts.pricing().shippingFeeCents()
            );
        } catch (ArithmeticException ex) {
            return new Rejected(RejectReason.AMOUNT_OVERFLOW);
        }

        return new Approved(new Plan(
                request.requestId(),
                request.customerId(),
                request.sku(),
                request.quantity(),
                product.version(),
                amount
        ));
    }

    // READ PORT: production implementation may perform I/O.
    interface FactsReader {
        Facts load(Request request);
    }

    enum CommitStatus {
        COMMITTED,
        ALREADY_COMMITTED,
        STOCK_CHANGED
    }

    record CommitResult(
            CommitStatus status,
            long persistedAmountCents
    ) {
        CommitResult {
            Objects.requireNonNull(status);
            if (persistedAmountCents < 0) {
                throw new IllegalArgumentException("Negative amount");
            }
        }
    }

    // WRITE PORT: production adapter MUST ensure atomicity
    // of version check, stock decrement, order insert, and outbox.
    interface TransactionPort {
        CommitResult commitAtomically(Plan plan);
    }

    record ServiceResult(
            String requestId,
            String status,
            long amountCents
    ) {}

    static final class CheckoutService {
        private final FactsReader reader;
        private final TransactionPort transaction;

        CheckoutService(
                FactsReader reader,
                TransactionPort transaction
        ) {
            this.reader = Objects.requireNonNull(reader);
            this.transaction = Objects.requireNonNull(transaction);
        }

        ServiceResult execute(Request request) {
            Facts facts = reader.load(request);
            Decision decision = decide(facts);

            if (decision instanceof Rejected rejected) {
                return new ServiceResult(
                        request.requestId(),
                        "REJECTED:" + rejected.reason(),
                        0L
                );
            }

            Plan plan = ((Approved) decision).plan();
            CommitResult persisted =
                    transaction.commitAtomically(plan);

            return switch (persisted.status()) {
                case COMMITTED -> new ServiceResult(
                        plan.requestId(),
                        "COMMITTED",
                        persisted.persistedAmountCents()
                );
                case ALREADY_COMMITTED -> new ServiceResult(
                        plan.requestId(),
                        "ALREADY_COMMITTED",
                        persisted.persistedAmountCents()
                );
                case STOCK_CHANGED -> new ServiceResult(
                        plan.requestId(),
                        "RETRYABLE_CONFLICT",
                        0L
                );
            };
        }
    }

    public static void main(String[] args) {
        FactsReader reader = request -> new Facts(
                request,
                new ProductSnapshot(request.sku(), 12_000L, 4, 7),
                new CustomerSnapshot(request.customerId(), true),
                new PricingSnapshot(3_000L)
        );

        // Illustrative fake: performs no real persistence.
        // Production adapter must implement the transaction contract.
        TransactionPort fakeTransaction = plan ->
                new CommitResult(
                        CommitStatus.COMMITTED,
                        plan.amountCents()
                );

        CheckoutService service =
                new CheckoutService(reader, fakeTransaction);

        ServiceResult result = service.execute(
                new Request("req-101", "C-1", "SKU-1", 2)
        );
        System.out.println(result);
        // status=COMMITTED, amountCents=27000
    }
}
~~~

### Role Breakdown in the Example

| Component | Responsibility | Effectful in production? |
| --- | --- | --- |
| `Request`, `ProductSnapshot`, `Facts` | Hold data and certain invariants | No when only created/read |
| `decide(Facts)` | Check rules and compute amount | No |
| `Decision` = `Approved` or `Rejected` | Represent business choice | No |
| `Plan` | Carry information needed to execute decision | No |
| `FactsReader` | Read data to assemble snapshot | May perform I/O reads |
| `TransactionPort` | Commit state changes and outbox | Yes, requires atomicity |
| `CheckoutService` | Orchestrate steps | Yes, via ports |
| `fakeTransaction` | Stand in for adapter in example | No real storage |

`decide` can be tested simply by constructing `Facts`. It **needs no database or email mocks**. Given the same valid `Facts`, the resulting `Decision` has identical content and alters no external state.

### Intentional Limitations of the Example

- `Request` only checks non-blank identifiers, while `quantity <= 0` is a business rejection returned as `Rejected` by `decide`. In production, quantity can be validated right at the boundary if the API contract fits.
- `ProductSnapshot` and `PricingSnapshot` enforce non-negative values; amounts use `long` in minor units. `Math.multiplyExact` and `Math.addExact` detect numeric overflow.
- `COMMITTED` in `main` is merely a result from a **fake**; the example **does not prove** a production adapter executes transactions properly.
- `ALREADY_COMMITTED` must return the **saved amount of the original request**, not recompute an amount from a new snapshot. Hence `CommitResult` carries `persistedAmountCents`.
- Database errors, timeouts, cancellation, or connection drops are not modeled in the simple `CommitStatus`. Production must handle I/O errors and the “unknown whether commit succeeded” state.

## 6. Why Should the Core Return a `Decision` Instead of Persisting Directly?

Compare two designs:

**Effect-mixing design:**

~~~java
// Sketch:
// void checkout(Request r) {
//     if (inventory.hasEnough(r)) {
//         inventory.reserve(r);
//         orderRepository.save(r);
//     }
// }
~~~

**Decision-execution split:**

~~~text
decide(Facts)
    |
    +-- Rejected(reason)
    |
    '-- Approved(
          Plan(requestId, sku, qty, expectedVersion, amount)
        )
             |
             v
    transaction.commitAtomically(plan)
~~~

The plan is **immutable data**, which can be:

- Verified by unit tests before any I/O is called.
- Logged or reconciled as data after redacting sensitive fields.
- Fed as input to an adapter with a concrete contract.
- Inspected to see precisely what the write step needs: request ID, SKU, quantity, expected version, and amount.

However, a `Plan` is **not an unconditional permission to write**. Before commit, the stock version can change, permissions can be revoked, or current limits can shift. The adapter must verify dynamic conditions that snapshot data cannot guarantee.

### “Command as Data” Does Not Require Writing a General-Purpose Engine

If an application service only has two clear actions, `Approved` holding the required fields works fine without inventing an abstract `Effect` system. Creating explicit command types helps manage responsibilities, yet you should not turn every Java command into a complex interpreter when the payoff is small.

## 7. The Coordinator Should Be Thin, Not Necessarily One Line

A good orchestrator **still contains flow-control logic**:

~~~text
receive request
   |
load snapshots
   |
decide
   |
   +-- Rejected -> map to response
   |
   '-- Approved -> commit
                    |
                    +-- committed -> receipt
                    +-- duplicate -> persisted receipt
                    '-- conflict -> retry/reject per policy
~~~

What to avoid is **recomputing business rules inside the coordinator**. If both `CheckoutService` and `decide` independently check stock using slightly different formulas, responsibilities are not truly separated.

An application service may still handle:

1. Authenticating/authorizing caller permissions at required boundaries.
2. Reading infrastructure-dependent data.
3. Deciding I/O order.
4. Choosing retry and timeout policies.
5. Distinguishing business rejections from infrastructure failures.
6. Opening transactions or calling transactional ports.
7. Mapping `Decision` and `CommitResult` into response/API contracts.
8. Recording telemetry while ensuring sensitive data is not leaked.

These responsibilities are **impure**, yet still need clear names and tests. “Thin shell” means **not mixing core decision algorithms with effect execution details**, not stripping all control flow out of the class.

## 8. Object-Oriented Ports and Dependency Injection

Object-oriented Java can retain `interface` as dependency boundaries:

~~~java
interface CustomerReader {
    CustomerSnapshot findSnapshot(String customerId);
}

interface ProductReader {
    ProductSnapshot findSnapshot(String sku);
}

interface OrderCommitter {
    CommitResult commitAtomically(Plan plan);
}
~~~

The application can inject implementations via constructor:

~~~java
final class ApplicationService {
    private final CustomerReader customers;
    private final ProductReader products;
    private final OrderCommitter committer;

    ApplicationService(
            CustomerReader customers,
            ProductReader products,
            OrderCommitter committer
    ) {
        this.customers = Objects.requireNonNull(customers);
        this.products = Objects.requireNonNull(products);
        this.committer = Objects.requireNonNull(committer);
    }
}
~~~

This is **dependency inversion**: the coordinating business class depends on capability interfaces rather than directly on JDBC, HTTP clients, or mail frameworks.

Yet **DI does not equal purity**. A method calling `customerReader.findSnapshot()` is still performing an infrastructure read even though `customers` was injected. DI supports **testing, swapping adapters, and placing boundaries**, while the purity of `decide` comes from calling zero I/O ports.

### When to Use One Coarse Port vs. Several Fine-Grained Ports?

- A single `FactsReader` can bundle multiple queries into a consistent snapshot and shield the application service from too much infrastructure chatter.
- Smaller ports like `CustomerReader` and `ProductReader` help when data sources have distinct lifecycles and owners.
- Do not create dozens of single-method interfaces just to maximize some “purity” score. Choose boundaries by **rate of change, testing needs, and transaction obligations**.

## 9. Time, Randomness, and Configuration Must Cross the Boundary

Many methods look pure yet read hidden dependencies:

~~~java
static boolean expired(java.time.Instant deadline) {
    return deadline.isBefore(java.time.Instant.now());
}
~~~

For the same `deadline`, the result varies by call time. To make the condition a pure calculation, pass time as a parameter:

~~~java
import java.time.Instant;

static boolean expired(
        Instant deadline,
        Instant evaluatedAt
) {
    return deadline.isBefore(evaluatedAt);
}
~~~

The coordinator reads the time:

~~~java
import java.time.Clock;

final class ExpiryCoordinator {
    private final Clock clock;

    ExpiryCoordinator(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Instant deadline) {
        Instant now = clock.instant();
        return expired(deadline, now);
    }
}
~~~

`expired(deadline, evaluatedAt)` is a pure computation; `clock.instant()` is an environment-dependent read at the boundary.

Apply the same approach to:

- **Randomness:** generate IDs or random numbers at the boundary; pass results into the core. Security keys require appropriate cryptographic random sources.
- **Pricing config:** read configuration or policy versions beforehand; pass rules as data.
- **Exchange rates:** fetch the rate and effective timestamp; the core computes from the snapshot.
- **Locale/time zone:** pass locale, zone, or formatting rules explicitly when outputs depend on them.

The gain is not fewer lines of code, but **turning hidden conditions into controllable test inputs**.

## 10. Data Immutability and the Limits of Java `record`

Java `record` is convenient for expressing snapshots and results:

~~~java
record Price(long amountCents, String currency) {
    Price {
        if (amountCents < 0) {
            throw new IllegalArgumentException("Negative price");
        }
        Objects.requireNonNull(currency);
    }
}
~~~

Every record component is a `final` field, yet records **do not guarantee deep immutability** if they contain mutable lists or objects.

~~~java
import java.util.List;

record CartSnapshot(List<String> skus) {
    CartSnapshot {
        skus = List.copyOf(skus);
    }
}
~~~

`List.copyOf` prevents the snapshot from retaining an external mutable list and blocks modification of the returned list via API. Still, if elements are mutable objects, they can still be mutated via another reference.

For a pure core, **data remaining unmodified during calculation** is essential. If a callback or adapter retains a reference to a `List` being updated, calling `decide` twice may no longer mean the same logical input.

Do not treat `record`, `final`, or `Collections.unmodifiableList` as automatic proof of deep immutability.

## 11. Differences Between Input Errors, Business Rejections, and Infrastructure Failures

An error-prone design uses `null`, `false`, or `Optional.empty()` for all failures.

In practice, we commonly have multiple layers:

| Outcome type | Example | Suggested representation |
| --- | --- | --- |
| Invalid raw input | Blank ID, non-numeric quantity | Validation error at input adapter |
| Business rejection decision | Out of stock, inactive customer | `Rejected(Reason)` or `Result<Plan, DomainError>` |
| I/O/commit failure | DB timeout, lost connection, permission denied | Infrastructure exception/Result per contract |
| Write conflict state | Stock version changed | `STOCK_CHANGED` or conflict error |
| Duplicate already-committed request | Same idempotency key | Return **saved** result if contract specifies |

In the Java example from section 5, `Rejected` is a **valid output of the pure decision**, not a database exception. `STOCK_CHANGED` comes from the commit step, because only then can we know whether the snapshot still matches.

Catching everything via `catch (Exception e) { return false; }` loses root causes, hinders retries, and can falsely report “invalid customer” when the database is down.

### `Result` and `Optional` Serve Different Roles

If a step can return “customer absent” without error, `Optional<CustomerSnapshot>` may suffice. If it can also fail to reach storage, the contract must describe errors as well—such as `Result<Optional<CustomerSnapshot>, StorageError>` or intentionally handled infrastructure exceptions.

**Pure functions do not have to return `Result` everywhere.** When inputs satisfy the contract and the calculation is total on that domain, it can return `long`, `Price`, or `Plan` directly. Use sum types when distinct business outcomes must be distinguished.

## 12. Transactions: “Read Then Check” Does Not Protect Dynamic Data

The decision core relies on `ProductSnapshot(available=4, version=7)`. Right after reading, another transaction may buy two units.

~~~text
T1 reads stock = 4, version = 7
T2 reads stock = 4, version = 7
T1 decides order 3 -> Approved
T2 decides order 3 -> Approved
T1 writes successfully: stock = 1, version = 8
T2 must be blocked by version / stock condition
~~~

If T2 writes `stock = 1` without checking the version, the system can accept **two orders totaling 6 units** when only 4 existed initially.

A proper `TransactionPort` adapter can use **optimistic concurrency control**:

~~~sql
-- Illustrative SQL, depends on DBMS and schema.
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE sku = :sku
  AND version = :expectedVersion
  AND available >= :quantity;
~~~

If the updated row count is `0`, a condition no longer holds. The adapter returns `STOCK_CHANGED` or an appropriate error; the application service **can reload a fresh snapshot and recompute** if policy allows.

**Checking version alone is not enough for every business rule:** access rights, customer status, credit limits, or exchange rates may also change; as required, those conditions must also be checked inside the transaction or designed with defined consistency guarantees.

### Transaction Scope Matters More Than Interface Names

Naming a method `commitAtomically` **does not make it atomic**. The adapter must actually execute a transaction enclosing the operations that must succeed or fail together:

~~~text
BEGIN TRANSACTION
  check idempotency key
  check version / stock conditions
  update inventory
  insert order and finalized amount
  write outbox event in same database
COMMIT
~~~

If steps span separate storage systems, a single database transaction cannot make everything atomic. Then sagas, outboxes, or suitable consistency mechanisms are needed.

## 13. Outbox and Email: Moving External Effects Out of Transactions

Sending email directly mid-database-writes creates partial failure states:

~~~text
BEGIN DB TRANSACTION
  decrement stock
  save order
  send email over network  <-- side effect outside DB
COMMIT
~~~

If the email is sent yet the transaction rolls back, the user receives a false confirmation. If the transaction commits yet the email fails, the order exists without notification.

**Transactional outbox** decouples the effects:

~~~text
Database transaction:
  update stock
  save order
  insert outbox record "OrderConfirmed"
  COMMIT
           |
           v
Independent dispatcher:
  read unsent outbox rows
  send email / message
  record progress / retry
~~~

In this pattern:

- The pure core decides **what event content should be emitted** from available data.
- The transaction adapter stores the **event/outbox record** alongside state updates.
- Another worker sends the notification after the transaction commits.
- Delivery may be retried, so consumers or gateways need **idempotency/deduplication** if business rules prohibit duplicate notifications.

Outbox **does not guarantee exactly-once delivery** across all infrastructure. If a worker sends the email and crashes before marking the outbox done, it may resend. Design for *at-least-once* semantics or duplicate-message handling.

## 14. Idempotency: Do Not Decide Blindly on the Current Call

A request carrying `requestId` is often used as an **idempotency key**: if the client retries the same request due to a timeout, the system must recognize the already-persisted result.

~~~text
Client sends req-101
   |
   v
Server commits order
   |
   X  network response lost
   |
Client resends req-101
   |
   v
Server creates no new order; returns saved receipt
~~~

This is why `CommitResult` in the Java example includes `ALREADY_COMMITTED` and **`persistedAmountCents`**. If two reads see different product prices, never return a newly recomputed amount for the old request.

Typically, the adapter needs:

- A unique constraint on the idempotency key or equivalent mechanism.
- Verification that the key matches the **same request payload**; same key with different payload should report a conflict, not ambiguously reuse old results.
- Saving the commit outcome to return on retries.
- Marking completion only after atomic changes have committed.

A pure function can derive a deterministic event ID from `requestId`, yet only **storage and write protocols** enforce idempotency across requests, processes, and nodes.

## 15. Retries May Require Recomputing the Decision, Not Just Replaying the Write

When the adapter reports that the stock version changed, the coordinator can:

1. Return a conflict immediately and ask the client to retry.
2. Reload a fresh snapshot, rerun `decide`, and attempt commit up to a bounded limit.
3. Hand off to asynchronous processing or a queue if business rules allow.

A safe retry strategy needs a **retry limit**, deadline, appropriate backoff, and clarity on when side effects have occurred.

~~~java
// Pseudocode: retry policy, not a complete method.
//
// for (int attempt = 0; attempt < MAX_ATTEMPTS; attempt++) {
//     Facts current = reader.load(request);
//     Decision decision = decide(current);
//     if (decision instanceof Rejected rejected) {
//         return mapRejection(rejected);
//     }
//     CommitResult outcome = tx.commitAtomically(
//         ((Approved) decision).plan()
//     );
//     if (outcome.status() != STOCK_CHANGED) {
//         return mapCommit(outcome);
//     }
// }
// return conflictResponse();
~~~

With optimistic locking, **a decision made on an old snapshot is no longer valid by default** once the version changes, so reload if continuing.

Conversely, if a write step has an **uncertain commit state** due to a lost connection after sending, blind retries can duplicate effects. First use an idempotency key or query persisted state.

### Do Not Senselessly Retry Business Rejections

`Rejected(INVALID_QUANTITY)` is a fixed input error; retrying immediately with the same input helps nothing. `Rejected(OUT_OF_STOCK)` is a decision on a snapshot that might change later when stock increases, yet the system still needs an **explicit policy** rather than an infinite loop waiting for inventory.

## 16. Testing the Pure Core Without Mock Frameworks

`decide(Facts)` takes only values, so it is directly testable:

~~~java
// Place inside CheckoutRefactorDemo,
// or adjust visibility for tests.

Request request = new Request("req-1", "C-1", "SKU-1", 2);

Facts facts = new Facts(
        request,
        new ProductSnapshot("SKU-1", 10_000L, 5, 7),
        new CustomerSnapshot("C-1", true),
        new PricingSnapshot(2_000L)
);

Decision first = decide(facts);
Decision second = decide(facts);

assert first.equals(second);
assert first instanceof Approved;

Plan plan = ((Approved) first).plan();
assert plan.amountCents() == 22_000L;
assert plan.quantity() == 2;
assert plan.expectedStockVersion() == 7L;
~~~

Both decisions are equal by **record content**. Equality does not require matching object references.

Key test cases:

| Input snapshot | Expected Decision |
| --- | --- |
| Quantity `2`, stock `5`, price `10000`, fee `2000` | `Approved`, total `22000` |
| Quantity `0` or negative | `Rejected(INVALID_QUANTITY)` |
| Request SKU differs from snapshot | `Rejected(CONTEXT_MISMATCH)` |
| Inactive customer | `Rejected(INACTIVE_CUSTOMER)` |
| Quantity exceeds stock | `Rejected(OUT_OF_STOCK)` |
| Multiplication or addition overflows `long` | `Rejected(AMOUNT_OVERFLOW)` |

With JUnit, use corresponding assertions rather than Java's `assert` keyword, which requires the `-ea` flag at runtime.

### Property-Based Testing

Properties verifiable over automatically generated inputs:

- If `Approved(plan)`, `plan.quantity > 0` and does not exceed snapshot `available`.
- If `Approved`, total amount is non-negative given non-negative price/fee snapshots and no overflow.
- The core does not mutate input records or nested values.
- Two calls with equal `Facts` values yield equivalent results.
- Changing `requestId` alone does not alter the **pricing calculation** when prices and quantities match.

A pure core enables testing many scenarios without setting up a database, SMTP server, or network.

## 17. Testing the Orchestrator with Fake Ports

When testing the coordinating layer, the question is no longer only whether the formula is right, but **when ports are called and with what data**.

A fake can count commit invocations:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger commits = new AtomicInteger();

FactsReader reader = request -> new Facts(
        request,
        new ProductSnapshot(request.sku(), 100L, 0, 3),
        new CustomerSnapshot(request.customerId(), true),
        new PricingSnapshot(0L)
);

TransactionPort fake = plan -> {
    commits.incrementAndGet();
    return new CommitResult(
            CommitStatus.COMMITTED,
            plan.amountCents()
    );
};

CheckoutService service = new CheckoutService(reader, fake);

ServiceResult result = service.execute(
        new Request("req-2", "C-1", "SKU-1", 2)
);

assert result.status().startsWith("REJECTED:");
assert commits.get() == 0;
~~~

This tests the path where **rejection must not call the write step**. The fake runs strictly in memory and does not replace integration tests of real transactions.

Scenarios to add:

- On `Approved`, invoke commit **once per execute call** (unless retry policy intentionally triggers).
- Pass accurate `requestId`, `expectedStockVersion`, `quantity`, and `amountCents` into the port.
- On `STOCK_CHANGED`, return conflict or retry per policy.
- On `ALREADY_COMMITTED`, return the **saved receipt**, not an amount from a new `Plan`.
- When `FactsReader` fails, never invoke the transaction port.
- When commit throws an exception, responses or error flows must reflect infrastructure policy rather than turning into `Rejected(OUT_OF_STOCK)`.

**Mocks/fakes do not prove atomicity.** Real database tests are needed to verify unique keys, rollbacks, optimistic versions, connection drops, and outboxes.

## 18. Testing Concurrency and Partial Failures

Dangerous bugs often surface only when multiple requests execute concurrently or an I/O step fails.

Important integration scenarios:

~~~text
Scenario A: two checkouts share snapshot stock.version = 7
  -> only transactions meeting write conditions can commit
  -> never allow negative stock from races

Scenario B: commit succeeds yet HTTP response is lost
  -> retry with same requestId must return saved result
  -> do not decrement stock a second time

Scenario C: order insert succeeds yet outbox insert fails
  -> if in same transaction, both changes must roll back

Scenario D: worker sends email then crashes before marking outbox
  -> idempotency/deduplication prevents or handles duplicate delivery

Scenario E: callback reports infrastructure error
  -> do not misclassify as a business rejection
~~~

Do not rely on `Thread.sleep` to “create a race” and declare the system safe. Concurrency tests require coordinating start points, barriers, real test resources, and verifying final state.

A pure core dramatically shrinks the complexity of testing **rules**; however, concurrency and transaction tests cannot be skipped when the application mutates persistent state.

## 19. Migrating Incrementally from a Legacy Service

You do not need to refactor the entire class in one go. A safer process:

1. **Map the current flow.** Note read/write order, side-effect sources, exceptions, retries, and hidden state dependencies.
2. **Add characterization tests.** Capture important legacy behavior, including errors and edge cases, before moving logic.
3. **Extract the smallest pure functions.** Start with pricing, bounds checks, content formatting, and reason-code selection.
4. **Create snapshot data types.** Turn prices, permissions, time, stock, and policies into explicit inputs.
5. **Consolidate decisions into a function/domain service.** Return a `Decision` instead of writing directly.
6. **Introduce needed infrastructure ports.** Move queries and writes into concrete adapters, keeping constructor injection for the orchestrator.
7. **Define transaction boundaries.** Do not split `save` and `reserve` into independent ports if business rules require them to be atomic.
8. **Move email/notifications post-commit.** Add outbox and idempotency if reliability is needed.
9. **Compare before/after behavior.** Run tests across identical inputs and verify only intended differences occur.
10. **Monitor performance and errors.** Splitting reads can add latency; optimize snapshot readers or transactions from measured metrics.

Example small step before building the full model:

~~~java
// Pure function extracted from a legacy service.
static long subtotalCents(long unitPriceCents, int quantity) {
    if (unitPriceCents < 0 || quantity <= 0) {
        throw new IllegalArgumentException("Input out of range");
    }
    return Math.multiplyExact(unitPriceCents, (long) quantity);
}
~~~

This small extraction already enables testing the formula without a database. Add `Facts`, `Decision`, and an explicit `Plan` only as business complexity warrants.

## 20. Avoiding Over-Abstraction

The functional core / imperative shell model brings clear benefits, yet also carries costs:

| Trade-off | Benefit | Risk if applied mechanically |
| --- | --- | --- |
| Many snapshot/record types | Exposes hidden dependencies, easy tests | Too many DTOs just shuffling fields across layers |
| Sealed `Decision` | Clarifies rejection cases | Overly complex when there is only one trivial outcome |
| Ports/interfaces | Keeps infrastructure out of core | Pointless interfaces, harder navigation |
| Plan before commit | Easy to reason, audit, test | Plan goes stale if conditions are not rechecked on write |
| Transaction/outbox | Reduces partial failures and bad sends | Extra tables, workers, retries, ops overhead |
| Immutability | Reduces mutation and races in core | Unnecessary copying of huge data consumes resources |
| No I/O in core | Deterministic logic | Orchestrator may need to coordinate multiple reads |
| Errors as data | Clearer contracts | Overly generic `Result` abstractions can hurt readability |

**A tiny pure method** does not need wrapping in ten interfaces. Conversely, a real-money payment workflow requires **transactions, retry control, and operational tracing**, even if the class has few lines.

Choose complexity based on business risk, rule volatility, and testing difficulty.

## 21. Observability and Logging Boundaries

Logging is often overlooked when listing side effects:

~~~java
static Decision decide(Facts facts) {
    logger.info("Calculating order"); // I/O / observability dependency.
    // ...
}
~~~

If the goal is a pure core, this ties it to a logger. Alternatives:

- The coordinator logs **on receiving a request**, **on receiving a Decision**, **on commit**, and **on failure**.
- The core returns a `Decision` carrying reason codes, diagnostic fields, or a list of domain events **as data**, if genuinely needed.
- Adapters control log formatting, sinks, correlation IDs, sampling, and redacting sensitive data.

**Do not stuff all personal data into `Plan` just for logging convenience.** When designing events and audits, respect data minimization and access rules.

Key distinction:

~~~text
Pure domain event:
  OrderApproved(requestId, amount)   <-- data

Effect:
  eventBus.publish(event)            <-- I/O

Functional core can decide which events should exist;
imperative shell handles delivering/saving/publishing them.
~~~

An event constructed as data does not mean it has been sent. If design requires publishing events only after commit, use a storage/dispatch mechanism respecting that order.

## 22. Asynchronous Tasks and Cancellation

When a service moves to `CompletableFuture` or reactive pipelines, the same split still applies:

~~~text
Async I/O fetch snapshots
          |
          v
     Facts (values)
          |
          v
     decide(Facts)     <-- pure
          |
          v
Async transactional commit / event dispatch
~~~

`CompletableFuture` can coordinate independent reads. Still:

- Calling `supplyAsync` or an I/O API typically starts work eagerly rather than building a lazy description.
- If two reads must see a consistent transaction/snapshot, **do not blindly parallelize them** and assume consistency.
- `thenApply` and `thenCompose` do not turn I/O callbacks into pure functions.
- Canceling a future does not guarantee already-launched network calls or DB writes roll back.
- When a commit outcome is uncertain due to timeout, query idempotency/durable state instead of blindly retrying.

Do not let domain logic manage thread pools while checking business rules. Use pure functions to process values delivered by the async pipeline.

## 23. Signs the Boundaries Are Right

A well-refactored result typically exhibits:

- **The calculation core needs no database, HTTP client, or real clock** to run tests.
- Data influencing decisions passes through parameters or an explicit snapshot.
- `Decision` clearly expresses approval/rejection rather than hiding behind `null` or generic exceptions.
- The orchestrator controls **when to read and when to write**, without duplicating business formulas.
- Critical writes have an **implemented transaction boundary**, not just a promising method name.
- Input validation errors, business rejections, conflicts, and infrastructure failures are distinct.
- For notifications, outbox/consistency and retry policies are documented.
- Core tests are fast and simple; infrastructure tests focus on concurrency, resource lifetimes, and partial failures.
- Snapshot objects are protected from unintended mutation.
- No extra abstractions are added if they only make code harder to read.

## 24. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| “Putting code in a `static` method makes it pure.” | Static methods can still read DBs, clocks, or mutate global state. |
| “Injecting a repository makes service methods pure.” | DI only changes how dependencies arrive; calling a repository still performs I/O. |
| “The pure core can fetch the latest price itself.” | Reading external prices breaks purity; pass a price snapshot. |
| “Records guarantee deep immutability.” | Record fields are final, yet nested mutable elements can still change. |
| “`Approved` means inventory is guaranteed reserved.” | It is only a snapshot-based decision; commit can still hit conflicts. |
| “Naming a method `commitAtomically` creates a transaction.” | The adapter must execute a real transaction. |
| “A `Plan` is unconditional permission to write.” | Dynamic conditions and permissions can change after calculation. |
| “Outbox guarantees exactly-once email in all cases.” | Workers can still send duplicates; idempotency/deduplication is needed. |
| “Retries only ever need to replay the write step.” | When snapshots change, recompute; when commit status is uncertain, check by key. |
| “`Optional.empty()` covers all I/O errors.” | Absence carries no failure reason. |
| “A core returning `Result` cannot encounter runtime errors.” | Unmodeled runtime, resource, and arithmetic errors can still occur. |
| “A coordinator must not contain a single `if` statement.” | It still needs branching for outcomes, retries, errors, and transaction boundaries. |
| “Unit-testing the core is enough for the whole system.” | Concurrency, rollbacks, outboxes, and I/O require integration tests. |
| “Adding more layers always improves design.” | Abstractions must earn their cost through clarity, testability, and maintainability. |

## 25. Practice Exercises

**Exercise 1 — Classify effects.** Given a checkout method calling `repository.load`, `Clock.instant`, computing `price * quantity`, saving the order, and sending an email. Classify pure vs. impure steps and indicate which belong in the core.

**Exercise 2 — Extract a pure function.** Write `subtotalCents(long price, int quantity)` validating inputs and detecting numeric overflow. Test with `price=10000`, `quantity=3`, `quantity=0`, and a very large price.

**Exercise 3 — Snapshots.** Design `Facts` containing quantity, price, stock, customer status, and evaluation timestamp. Why does passing `Instant now` make expiration checks purer than calling `Instant.now()` directly?

**Exercise 4 — Decisions.** Create a sum type `Decision = Approved(Plan) | Rejected(Reason)`. List at least four distinct rejection reasons needed in checkout.

**Exercise 5 — Non-mutation of inputs.** Given two equal input records, demonstrate `decide` returns two `Decision`s equal by content. Why is `==` inappropriate for comparing two separately constructed records?

**Exercise 6 — Port design.** Distinguish `FactsReader` and `TransactionPort` in the example. Why does injecting ports not make `CheckoutService.execute` pure?

**Exercise 7 — Optimistic locking.** Two requests both read `available=4, version=7` and try to order `3` items. Write the `UPDATE` condition needed so both orders cannot be accepted when only four items exist.

**Exercise 8 — Partial failures.** A service decrements stock, sends email, and finally saves the order. List inconsistent states possible when individual steps fail. Redesign with transactions and an outbox.

**Exercise 9 — Idempotency.** A client sends `requestId=req-101`, the server commits, yet the response is lost. The client retries. Why must the saved receipt be returned instead of recalculating from current prices?

**Exercise 10 — Conflicts.** When the adapter returns `STOCK_CHANGED`, should you immediately retry the old `Plan` or reload a snapshot and make a new decision? When should retries stop?

**Exercise 11 — Testing.** Create a fake `TransactionPort` incrementing a counter. Verify that when `decide` returns `Rejected`, commit calls equal `0`. Why does a fake test not prove atomicity?

**Exercise 12 — Records and immutability.** A `record OrderSnapshot(List<Line> lines)` keeps the caller-supplied `List` reference directly. What risks arise if the caller modifies the `List` after snapshot creation? Propose a defensive copy and explain shallow-copy limits.

**Exercise 13 — Time and pricing policies.** A discount method depends on timezone and expiration time. Design a signature accepting `Instant evaluatedAt` and `ZoneId` or an explicit policy snapshot instead of reading hidden clocks and configs.

**Exercise 14 — Async.** A workflow reads stock and customer status via two async tasks, then calls `decide`. When can both reads run in parallel, and when is a consistent snapshot/transaction required?

**Exercise 15 — Avoid overengineering.** A small app has only `doublePrice(price)` with no I/O and few rules. Does it need `PricePolicyPort`, `DecisionInterpreter`, and `EffectRunner` interfaces? State your decision criteria.

**Reference hints:** Ex. 1: DB reads, clock, writes, and email are effects; pricing and snapshot checks can be pure. Ex. 2: `Math.multiplyExact` and domain guards. Ex. 3: clock is read outside the core, `decide` receives a value. Ex. 4: `INVALID_QUANTITY`, `INACTIVE_CUSTOMER`, `OUT_OF_STOCK`, `AMOUNT_OVERFLOW`, or `CONTEXT_MISMATCH`. Ex. 5: records use field-content `equals`; `==` compares references. Ex. 6: ports are injected, yet calling I/O still produces effects. Ex. 7: `WHERE version=:expected AND available>=:quantity` inside transaction. Ex. 8: same transaction saves stock+order+outbox, worker sends email post-commit. Ex. 9: key identifies a persisted write outcome, not a request for a fresh quote. Ex. 10: reload and re-decide, bound retries. Ex. 11: fakes verify orchestration flow; DB transactions need integration tests. Ex. 12: `List.copyOf` and protect mutable elements if needed. Ex. 13: explicit policy/time/zone inputs. Ex. 14: parallel when sources are independent and cross-source snapshot consistency is unnecessary; otherwise use a consistent read mechanism. Ex. 15: keep simple pure computations simple; add abstractions when real infrastructure responsibilities or change risks justify them.

---

**Key Takeaway:** Splitting a side-effect-heavy service class is not merely breaking one large method into smaller methods. You must **make input data explicit**, let a **pure calculation core** return a testable `Decision` or `Plan`, and let an **object-oriented coordinator** execute reads, writes, retries, and error handling at the right boundaries. Java `record`, `sealed interface`, ports/interfaces, constructor injection, and pure functions pair very well. Still, **a valid decision on a snapshot is not a successful commit**: transactions, optimistic locking, idempotency, outboxes, resources, and asynchronous errors still require infrastructure solutions with clear contracts.
