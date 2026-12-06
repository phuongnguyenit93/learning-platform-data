# Avoiding Holding Connections While Waiting on Unrelated External Tasks

A database connection is a limited resource. In Java applications, obtaining a `Connection` from a pool and holding it while calling HTTP APIs, waiting on payment services, sending emails, or executing long tasks can bottleneck the entire system even when SQL queries run very fast. The connection still counts as **borrowed** from the pool, and if a transaction is open, the database may continue holding locks, snapshots, and other resources.

The practical rule is to **borrow a connection only for the work that actually needs the database, then return it as early as possible**. External operations should execute outside connection and transaction ownership scope whenever business requirements permit. However, splitting a workflow into multiple DB accesses also creates a window during which data can change; you must combine it with version checks, conditional SQL operations, or reliable coordination mechanisms.

In the **Connections and Resources** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, this lesson connects knowledge of Java persistence boundaries, transactions, concurrency, connection error handling, and performance to answer three questions: *when do we actually need to hold a connection, how do we return it on time, and how do we maintain correctness when external tasks are involved?*

## 1. What Does a Borrowed Connection Cost?

Most Java server applications use a connection pool. Calling `dataSource.getConnection()` usually **borrows** a logical connection from the pool; calling `close()` on that object usually **returns it to the pool** per the provider's mechanism, rather than immediately closing a physical socket. What matters is how long the connection remains in the *borrowed/active* state.

Suppose a pool has 10 connections. If 10 requests simultaneously acquire connections, run a quick `SELECT`, and then hold their connections for several seconds waiting on a shipping API, the 11th request onward may wait for an idle connection even though the DB is doing almost nothing.

```text
Bottleneck-prone approach:
  request ── [borrow connection ─ SQL ─ wait HTTP ─ other processing ─ return connection]
                                        ^^^^^^^^^^^^
                                        holding DB resource without using DB

Well-bounded organization:
  request ── [borrow ─ SQL ─ return] ─ wait HTTP ─ [borrow ─ SQL ─ return]
                              ^                        ^
                       pool can serve            connection held only
                       other requests            when DB is truly needed
```

If the connection has an open transaction, the harm goes beyond pool exhaustion:

- **Locks held longer:** locked rows can block updates from other transactions and increase deadlock risk.
- **Long-lived snapshots:** on MVCC databases, prolonged transactions can interfere with cleaning up old row versions; exact rules depend on the DBMS and isolation level.
- **Session resources held:** cursors, prepared statements, temporary state, and server-side memory may remain attached to the session.
- **Cascading latency:** callers wait to acquire connections; the application can accumulate waiting threads, timeouts, or retries, amplifying load.
- **Obscured root causes:** SQL logs may show statements taking only a few milliseconds, while *connection checkout* lasts many seconds.

Not every held connection has an open transaction. A connection in `autoCommit=true` mode may not hold transaction locks after each statement, yet it still occupies a pool slot until returned. Distinguish **connection borrow duration**, **open transaction duration**, and **SQL execution duration**.

## 2. Signs of a Wrong Boundary

The example below illustrates an **anti-pattern to avoid**. Even though verifying an address via an external API takes a long time, the connection was borrowed upfront and stays alive throughout the network wait:

```java
// Anti-pattern illustration: holding a connection while waiting on HTTP.
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    Order order = loadOrder(connection, orderId);

    // May wait on DNS, TLS, timeouts, retries, or partner service.
    AddressCheck check = addressClient.verify(order.address());

    updateAddressStatus(connection, orderId, check);
    connection.commit();
}
```

The situation is even worse if before the network call the program ran `SELECT ... FOR UPDATE` or an `UPDATE`, because transaction locks may be held during the entire wait. If the external API stops responding, SQL statements from other transactions can be blocked even though the DB system is healthy.

A similar pattern easily missed:

```java
@Transactional
public void placeOrder(Command command) {
    orderRepository.save(command.toOrder());
    paymentClient.charge(command.paymentDetails()); // non-DB I/O
    orderRepository.markPaid(command.orderId());
}
```

With typical transaction managers, the transaction may open and a connection be borrowed before or at the first DB command. After `save`, the transaction remains active while calling the payment gateway. Blindly removing `@Transactional` **does not** solve consistency between the DB and the executed charge either. You must design the business workflow explicitly: keep transactions short, and handle side effects with idempotency, an outbox, or an appropriate state machine.

## 3. Decoupling an External Read from Two DB Access Segments

A straightforward case to split is fetching a **reference quote from a shipping service**. The workflow can:

1. Borrow a connection, read the needed info and the order's **version**, then close DB resources.
2. Call the quoting service **outside** connection borrow time.
3. Borrow a new connection, save the quote **if the order still holds the version/status previously read**; return the connection immediately when done.

```text
DB:   [ SELECT order + version ]                      [ UPDATE ... WHERE version = ? ]
                 |                                                ^
                 v                                                |
Pool:       return connection                                borrow new connection
                 |                                                ^
                 +-----> [ HTTP fetch shipping quote ] -----------+
                                      |
                            Does not occupy DB slot
```

Between step 1 and step 3, the user might edit the address or package weight. Writing the stale quote blindly without checking would store a result no longer matching the current order. **Optimistic concurrency control** via a `version` column detects that scenario.

### Complete Java/JDBC Example

Suppose a PostgreSQL table contains orders in `DRAFT` status, and every update to address/weight or related fields increments `version`:

```sql
CREATE TABLE shipping_orders (
    order_id     BIGINT PRIMARY KEY,
    postal_code  VARCHAR(20) NOT NULL,
    weight_grams INTEGER NOT NULL CHECK (weight_grams > 0),
    status       VARCHAR(20) NOT NULL,
    version      BIGINT NOT NULL DEFAULT 0,
    quote_amount NUMERIC(18, 2)
);
```

In the following example, the quoting endpoint is an external service that **only calculates a price and returns a decimal amount string in the body**, without creating a shipment or charging money. Endpoint names and request/response formats are illustrative; in real applications, follow the provider's API contract, authentication, and response validation rules.

```java
import javax.sql.DataSource;
import java.io.IOException;
import java.math.BigDecimal;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Duration;

public final class ShippingQuoteService {
    public enum SaveOutcome { SAVED, STALE_ORDER }

    private record OrderSnapshot(long orderId, String postalCode,
                                 int weightGrams, long version) {}

    private final DataSource dataSource;
    private final HttpClient httpClient;
    private final URI quoteEndpoint;

    public ShippingQuoteService(DataSource dataSource, HttpClient httpClient,
                                URI quoteEndpoint) {
        this.dataSource = dataSource;
        this.httpClient = httpClient;
        this.quoteEndpoint = quoteEndpoint;
    }

    public SaveOutcome refreshQuote(long orderId)
            throws SQLException, IOException, InterruptedException {
        // First connection exists only during the read call.
        OrderSnapshot snapshot = loadSnapshot(orderId);

        // No JDBC Connection is held while waiting on HTTP.
        BigDecimal quote = fetchQuote(snapshot);

        // Second connection is used only for the conditional update.
        return saveIfUnchanged(snapshot, quote)
                ? SaveOutcome.SAVED : SaveOutcome.STALE_ORDER;
    }

    private OrderSnapshot loadSnapshot(long orderId) throws SQLException {
        String sql = """
            SELECT postal_code, weight_grams, version
            FROM shipping_orders
            WHERE order_id = ? AND status = 'DRAFT'
            """;
        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, orderId);
            try (ResultSet rows = ps.executeQuery()) {
                if (!rows.next()) {
                    throw new IllegalArgumentException(
                            "DRAFT order not found: " + orderId);
                }
                return new OrderSnapshot(
                        orderId,
                        rows.getString("postal_code"),
                        rows.getInt("weight_grams"),
                        rows.getLong("version"));
            }
        }
    }

    private BigDecimal fetchQuote(OrderSnapshot snapshot)
            throws IOException, InterruptedException {
        // Example payload format agreed with hypothetical API.
        String body = snapshot.postalCode() + "\n" + snapshot.weightGrams();
        HttpRequest request = HttpRequest.newBuilder(quoteEndpoint)
                .timeout(Duration.ofSeconds(3))
                .header("Content-Type", "text/plain; charset=utf-8")
                .POST(HttpRequest.BodyPublishers.ofString(
                        body, StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> response = httpClient.send(
                request, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));
        if (response.statusCode() != 200) {
            throw new IOException(
                    "Quote service returned HTTP " + response.statusCode());
        }

        try {
            BigDecimal amount = new BigDecimal(response.body().trim());
            if (amount.signum() < 0) {
                throw new NumberFormatException("Negative amount");
            }
            return amount;
        } catch (NumberFormatException invalidAmount) {
            throw new IOException("Invalid quote response", invalidAmount);
        }
    }

    private boolean saveIfUnchanged(OrderSnapshot snapshot, BigDecimal quote)
            throws SQLException {
        String sql = """
            UPDATE shipping_orders
            SET quote_amount = ?, version = version + 1
            WHERE order_id = ?
              AND status = 'DRAFT'
              AND version = ?
            """;
        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setBigDecimal(1, quote);
            ps.setLong(2, snapshot.orderId());
            ps.setLong(3, snapshot.version());
            return ps.executeUpdate() == 1;
        }
    }
}
```

The example uses the pool's default auto-commit mode for each independent SQL statement. Each statement is a tiny transaction; `UPDATE ... WHERE version = ?` performs the check and write within the **same atomic SQL statement**. If the version no longer matches, the updated row count is 0 and the service returns `STALE_ORDER`; the application can prompt the user to recalculate the quote. It never silently saves a quote based on an outdated address.

**Critical condition:** every update path modifying fields affecting the quote must increment `version` or use an equivalent change-detection mechanism. If a flow modifies `postal_code` but forgets to increment `version`, optimistic locking in this example will fail to detect it. If quotes have a limited validity period, the system also needs to store an expiration timestamp and re-verify it upon confirming the order.

This separation works well for quoting services **with no side effects**. If the external call actually charges funds, reserves inventory, or sends notifications, decoupling connections alone is not enough to guarantee cross-system consistency.

## 4. For External Tasks with Side Effects: Use Workflows and Outbox

Suppose after confirming an order, the application must emit an `ORDER_CONFIRMED` event to a broker. You should not hold a DB transaction open while waiting for broker acknowledgment; at the same time, you cannot guarantee both "DB commit" and "broker publish" succeed together with a mere `try/catch` block.

Both naive orderings have inconsistency windows:

```text
Publish first -> DB commit fails:
    Consumer already processed an event for an unconfirmed order.

DB commit first -> Publish fails:
    Order is confirmed, yet the event never reached the consumer.
```

**Transactional outbox** solves this by persisting the business change and an event record to be emitted **within the same DB transaction**. A worker later reads the outbox and calls the external system **without holding the business write's DB transaction**.

```text
Order confirmation request
    |
    v
[Short DB transaction]
    UPDATE orders
    INSERT outbox(event_id, payload, status='PENDING')
    COMMIT
    |
    v
Response: order status committed

Outbox worker (separate execution)
    |
    +-- [short transaction: claim event, record lease] -- return connection
    |
    +-- Call broker / external API -- no connection held
    |
    +-- [short transaction: mark sent] -- return connection
```

Example statements executed inside the request's transaction:

```sql
BEGIN;

UPDATE orders
SET status = 'CONFIRMED'
WHERE order_id = 1001 AND status = 'DRAFT';
-- Application layer verifies exactly 1 row was updated.

INSERT INTO outbox (event_id, aggregate_id, event_type, status)
VALUES ('event-1001-confirmed', 1001, 'ORDER_CONFIRMED', 'PENDING');

COMMIT;
```

The example assumes the `outbox` table has a unique key on `event_id` and this transaction emits the event only if the `UPDATE` actually transitioned the status. When processing the outbox, workers need a safe claiming mechanism across multiple workers (such as conditional status updates with bounded leases in a short transaction), return the connection, send the event, and then open a new transaction to record the outcome. To handle workers crashing mid-flight, recover expired leases and retry under controlled policies.

An outbox typically provides **at-least-once delivery**: if the broker received the message but the worker crashed before marking `SENT`, the event may be sent again. Consumers must support **idempotency/deduplication** by `event_id`. Do not advertise an outbox simply as "exactly once" across all systems.

An external call needing an immediate result, such as charging via a payment gateway, requires a clear state machine (e.g., `PENDING_PAYMENT → PAID/FAILED`), idempotency keys, reconciliation steps, and possibly compensation. When a network error occurs right after calling payment, you cannot infer the partner did not process the charge.

## 5. Managing JDBC Resources with the Smallest Scope

At minimum, each DB access snippet should fully manage `Connection`, `PreparedStatement`, and `ResultSet`:

```java
public CustomerDto findCustomer(DataSource dataSource, long id)
        throws SQLException {
    String sql = "SELECT customer_id, display_name FROM customers " +
                 "WHERE customer_id = ?";
    try (Connection c = dataSource.getConnection();
         PreparedStatement ps = c.prepareStatement(sql)) {
        ps.setLong(1, id);
        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                return null;
            }
            return new CustomerDto(
                    rs.getLong("customer_id"),
                    rs.getString("display_name"));
        }
    }
}
```

This example assumes `CustomerDto` is a defined immutable record/class. The code returns a **value decoupled from JDBC**, never returning a `ResultSet` or a stream tied to an open connection. Upon exiting `try-with-resources`, resources close even if an exception occurs.

Points easily missed:

- **Do not pass `Connection` to long-lived flows:** never store a connection in an HTTP session, cache, singleton, or `CompletableFuture` waiting for another task to use it later. Standard JDBC connections should not be shared arbitrarily across threads.
- **Avoid lazy loading outside transactions:** ORMs may need a connection when accessing unloaded attributes. Return DTOs/projections with all required fields before leaving the persistence boundary, or design queries appropriately.
- **Long transactions need explicit `rollback`:** if `setAutoCommit(false)` was called, errors must trigger rollback according to transaction ownership before returning the connection. Do not rely on the pool to fix a failed transaction for the application.
- **Do not confuse `close()` with commit:** with pools, `close()` usually returns the connection; it is not a transaction confirmation operation. Commit only when all business invariants in the transaction are satisfied.
- **Separate timeouts:** pool acquisition timeout, JDBC statement/query timeout, lock timeout, and HTTP connect/request timeout serve different purposes. External API timeouts must not keep idle connections held.

## 6. Spring: @Transactional Scope Must Wrap Only the DB Portion

A common mistake is putting `@Transactional` on a method orchestrating an entire workflow, placing external API wait time inside the transaction scope:

```java
// Example to reconsider:
@Transactional
public void handle(long orderId) {
    OrderSnapshot snapshot = repository.load(orderId);
    ExternalResult result = externalClient.fetch(snapshot);
    repository.update(orderId, result);
}
```

In Spring, when the physical connection is acquired can depend on the transaction manager, ORM, and configuration. Yet even when connections are acquired lazily, after the first DB statement the transaction can occupy resources while waiting on `externalClient.fetch`. `readOnly=true` does not automatically guarantee returning the connection mid-method either.

A cleaner structure is a **non-transactional orchestrator** calling two service/repository boundaries that manage separate transactions:

```java
@Service
public class QuoteOrchestrator {
    private final QuotePersistence persistence;
    private final ExternalQuoteClient client;

    public QuoteOrchestrator(QuotePersistence persistence,
                             ExternalQuoteClient client) {
        this.persistence = persistence;
        this.client = client;
    }

    public SaveResult refresh(long orderId) {
        QuoteSnapshot snapshot = persistence.loadForQuote(orderId);
        QuoteAmount amount = client.fetch(snapshot); // no DB transaction
        return persistence.saveIfVersionMatches(snapshot, amount);
    }
}

@Service
public class QuotePersistence {
    @Transactional(readOnly = true)
    public QuoteSnapshot loadForQuote(long orderId) { /* DB query */ }

    @Transactional
    public SaveResult saveIfVersionMatches(
            QuoteSnapshot snapshot, QuoteAmount amount) {
        /* Conditional UPDATE by version */
    }
}
```

This is a **structural illustration**, with `SaveResult`, `QuoteSnapshot`, `QuoteAmount`, and `ExternalQuoteClient` defined by the application. Ensure `@Transactional` methods are invoked through the bean/proxy or active transaction management mechanism. One method directly calling another `@Transactional` method on **the same object** may bypass interception under common Spring AOP configurations. If the orchestrator is already participating in an outer transaction opened by its caller, splitting into two methods as above still does not keep the HTTP segment outside the transaction; control boundaries from the top down.

In systems needing explicit programmatic scope control, `TransactionTemplate` can wrap exact blocks of DB work. For asynchronous processing, clearly track transaction context and thread ownership; never assume a thread's transaction automatically propagates across all callbacks.

## 7. What If Data Changes While Waiting on an External Task?

Returning the connection before an HTTP call reduces contention, yet creates a **time gap** between read and write. Design must clearly specify which conditions must be re-verified.

| Scenario | Risk | Protection |
| --- | --- | --- |
| Read address then fetch quote; user edits address | Quote corresponds to stale data | `version` column or conditional checks on key fields in `UPDATE`; return `STALE` and recalculate |
| Read stock then call recommendation service; someone else buys it all | Decision based on stale stock | Deduct stock via conditional SQL inside order-confirmation transaction, check updated row count |
| Mark order `PAID` then send email | Email fails after DB committed | Outbox and controlled retries; idempotent consumer |
| Call payment gateway then new DB connection write fails | Money charged yet DB does not reflect it | Idempotency key, pending status, and reconciliation/compensation workflow |
| Receive timeout from external API | Unclear if partner processed request | Query status by request ID if API supports it; avoid blind retries of non-idempotent ops |
| Post-HTTP DB statement times out | Unclear if command committed | Check transaction/business key on DB before repeating operations with business impact |

For invariants that must be protected **across multiple DB rows**, a short transaction with locks or appropriate isolation at decision-commit time may be needed. Reducing connection hold time does not replace atomicity; it forces us to place **verification and commit checkpoints** accurately.

## 8. Observing the Pool and Measuring Real Issues

Do not look solely for slow SQL. When requests wait long, measure duration across every phase:

```text
HTTP request arrives
   |
   +-- Wait to borrow connection (pool acquire / pending)
   +-- SQL execution time
   +-- Connection hold time after SQL
   +-- External service call time
   +-- Commit / rollback time
   +-- HTTP response
```

Useful metrics (metric names vary by pool/framework):

| Metric | Explanation |
| --- | --- |
| `active / idle / total` connections | Is the pool frequently running out of available connections? |
| `pending` threads/requests waiting for connection | Is an application-layer queue forming while the pool is busy? |
| `connection acquire time` | How long does it take to borrow a connection? |
| `connection usage time` | How long is a connection held from borrow to return? |
| Transaction duration / idle-in-transaction | Are transactions open without executing SQL while waiting on other I/O? |
| Lock waits, deadlocks, query latency | Is there genuine DB resource contention or just pool waiting? |
| External HTTP p95/p99, timeouts, retries | Does partner wait time overlap with connection hold duration? |

Diagnostic clue: a chart shows `connection usage time` spiking to several seconds alongside shipping API latency, while most SQL queries take only a few milliseconds. That signals inspecting `Connection`/`@Transactional` scopes in code. **Immediately enlarging the pool** may merely move the bottleneck to the DB and overload more connections.

Distinguish **pool exhaustion** from **connection leaks**:

- *Held long but eventually returned:* every request still calls `close()`, yet borrow scope is too wide. Narrow the work inside `try` or the transaction.
- *True leak:* an error path fails to close the connection or holds a reference forever. Fix resource lifecycles, use `try-with-resources`, and enable selective leak detection to pinpoint the path.

A long-borrowed connection can also result from genuinely slow SQL, waiting locks, or intentional streaming result-set reads. Do not automatically blame HTTP waits for every long checkout; confirm via traces and logs.

## 9. Practice: Finding and Fixing Resource Hold Scope

### Exercise 1: Identify the Mistake

```java
try (Connection connection = dataSource.getConnection()) {
    Customer customer = loadCustomer(connection, customerId);
    Thread.sleep(1500); // simulates waiting on non-DB work
    sendMarketingMessage(customer);
}
```

**Question:** When is the connection returned? If many requests do this, what happens to the pool?

**Answer:** The connection is only returned upon exiting the `try` block, after both the wait and sending the message. Other requests can starve for connections. Close DB resources right after `loadCustomer`, then execute the external task. If holding a transaction, finish or rollback before leaving the DB segment.

### Exercise 2: Detecting Stale Data

Thread A reads `postal_code='700000', version=3` and returns the connection. A calls the quoting API. Meanwhile, thread B updates `postal_code='720000'` and increments `version=4`. A returns with a quote for `700000`.

**Question:** Is `UPDATE shipping_orders SET quote_amount = ? WHERE order_id = ?` safe? How should the condition be fixed?

**Answer:** No, because the quote is stale. Use `WHERE order_id=? AND status='DRAFT' AND version=3`; when 0 rows update, prompt recalculation on the new version. The version-increment rule must be applied consistently.

### Exercise 3: Handling Notifications After Commit

An application updates an order to `CONFIRMED` in the DB, then calls the broker; the broker times out. The next retry might send twice.

**Question:** How do we avoid holding a connection while calling the broker while still ensuring eventual delivery?

**Answer:** Write an outbox event within the **same DB transaction** as the order update; a worker claims the event in a short transaction, returns the connection, sends it, and records status afterward. Handle retry/lease recovery and deduplication by `event_id` because delivery can repeat.

### Exercise 4: Reading Metrics

A pool has 8 connections. 8 requests hold connections while waiting ~2 seconds on HTTP; each request's SQL takes under 10 milliseconds. New requests report connection borrow timeouts.

**Question:** Which code should be checked first? Will enlarging the pool fix the root cause?

**Answer:** Inspect `try (Connection...)` blocks, `@Transactional` scopes, and HTTP calls/callbacks happening between borrow and return. Narrow ownership scope and re-measure; enlarging the pool alone does not fix holding connections while idle.

### Checklist Before Completing a Java Persistence Flow

- Does every `getConnection()` have a clear ending scope and always return to the pool via `close()`/`try-with-resources`?
- Are connections or transactions held while waiting on HTTP, brokers, file I/O, retries, sleep, users, or long CPU tasks?
- Has all data needed after closing the connection been mapped to standalone DTOs independent of `ResultSet`/lazy sessions?
- If read and write are split, are `version`, status conditions, or business invariants re-checked at commit time?
- If external tasks have side effects, are idempotency, outbox, or appropriate reconciliation workflows in place?
- Have pool, SQL, lock, and external API timeouts been separated and measured individually? Are pool active/pending/usage times monitored?

**Conclusion:** A DB connection should be borrowed only for the **time actually needed for data operations**, then returned promptly to serve other requests. For unrelated external tasks, splitting into short DB boundaries reduces pool exhaustion, lock hold times, and cascading latency. When splitting transactions, simultaneously protect correctness with version checks, conditional operations, and proper side-effect coordination mechanisms.
