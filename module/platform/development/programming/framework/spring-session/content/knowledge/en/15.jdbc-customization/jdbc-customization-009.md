# Relationship Between Business Rollback and Independent Session Save Transactions

In a Spring Session JDBC application, session data and business data may live in the same database yet not necessarily belong to the same transaction. This is an important distinction when a single request updates orders, payments, or profiles while also modifying `HttpSession` attributes.

Spring Session JDBC manages session writes through the repository's transaction mechanism. In a common configuration, the session save operation runs in a transaction independent of the business transaction, typically with `REQUIRES_NEW` propagation. Therefore, rolling back the business transaction does not automatically roll back session changes committed by the repository. Additionally, in a typical Servlet flow, Spring Session usually saves the session when the response completes—that is, after a `@Transactional` service method has returned and its business transaction has committed or rolled back.

Understanding this boundary prevents hard-to-explain states, such as an order rolling back while the session still contains a message or status flag indicating the operation succeeded.

## Objectives

After this lesson, you can:

- Distinguish a business transaction from a session save transaction.
- Explain why session changes can persist after a business transaction rolls back.
- Understand the impact of `REQUIRES_NEW` and when Spring Session JDBC writes data.
- Design session attributes so they do not become an authoritative source of business data.
- Recognize the risks of saving sessions and updating business data in the same request.
- Test commits, rollbacks, session save failures, and concurrent requests.

## 1. Two Types of Data, Two Purposes

Business transactions protect the consistency of data such as orders, balances, payments, inventory, or customer profiles. Session save transactions protect transient access state needed across requests, such as navigation hints, language, cart ID, or flash messages.

| Aspect | Business Transaction | Session Save Transaction |
|---|---|---|
| Data | Orders, payments, inventory, profiles | `HttpSession` metadata and attributes |
| Purpose | Guarantee business rules and atomicity | Persist session state for subsequent requests |
| Managing component | Business service/repository and transaction manager | Spring Session JDBC and `JdbcIndexedSessionRepository` |
| Rollback scope | Operations within the business transaction | Session save/delete operations within the repository transaction |
| Lifecycle | Follows business retention rules | Typically short-lived, with timeouts and cleanup |

Even though both sets of data may reside in the same database, that does not automatically place them in a shared transaction. The database is merely storage; transaction boundaries are determined by the transaction manager and how the repository is invoked.

For example, consider a payment confirmation request:

1. The service creates a payment record and updates the order inside a business transaction.
2. The service encounters an error and the business transaction rolls back.
3. The request still needs to display an error message to the user.
4. Spring Session saves a flash attribute or UI state during response completion.

In this case, having the session transaction commit while the business transaction rolls back is intentional behavior: the error message still needs to survive for display on the next request. What matters is that the session only stores UI information like "payment failed," not a substitute source of truth for the payment status in the database.

## 2. At Which Boundary Does Spring Session JDBC Save the Session?

In a Servlet application, `SessionRepositoryFilter` wraps the request and response to map the `HttpSession` API to Spring Session's repository. Controllers and services can call `getAttribute`, `setAttribute`, or `invalidate` as usual.

Under request-scoped save modes, session changes are typically batched and written when the request ends or the response commits. Therefore, calling:

~~~java
session.setAttribute("checkoutMessage", "Payment was not successful");
~~~

primarily updates the in-request session object. The SQL statement may execute only after the controller and services have finished. The moment `setAttribute` is called and the moment data commits to the database are two separate points in time.

Overall flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant F as SessionRepositoryFilter
    participant S as Business Service
    participant DB as Database
    participant R as Spring Session JDBC
    C->>F: HTTP request
    F->>R: Load session if present
    R->>DB: Read session
    DB-->>R: Session attributes
    R-->>F: HttpSession
    F->>S: Invoke business service
    S->>DB: Begin business transaction
    S->>DB: Update order
    S-->>F: Success or exception
    Note over S,DB: Business transaction commits or rolls back
    F->>R: Save session changes on response completion
    R->>DB: Session save transaction
    DB-->>R: Commit or error
    R-->>F: Session save result
    F-->>C: HTTP response
~~~

The diagram depicts a standard Servlet flow with session flushing at request completion. If the application uses `FlushMode.IMMEDIATE`, manages a request-spanning transaction manually, or has custom repository configuration, write timing can differ. Verify actual configuration rather than inferring purely from where `setAttribute` is called.

## 3. Independent Session Save Transactions

Spring Session JDBC uses `TransactionOperations` to manage the transaction of repository save operations. The default configuration in standard Spring Session JDBC releases uses `REQUIRES_NEW` propagation for the session save transaction. This propagation requests a new transaction, suspending any active transaction if governed by the same transaction manager.

Implications:

- A business transaction may be active.
- When the repository begins the session save transaction with `REQUIRES_NEW`, the current business transaction is suspended.
- The session save transaction runs and commits/rolls back independently.
- Afterward, the business transaction resumes if it is still within execution scope.

In a typical Servlet flow, saving the session may occur after the service method's transaction has already ended, so there is no longer a business transaction to suspend. Even so, the independent boundary still matters when the session is saved while another transaction is active or when the application customizes request boundaries.

Propagation illustration:

~~~text
Business transaction (REQUIRED)
  BEGIN
  UPDATE ORDERS ...
  |
  +-- Session repository (REQUIRES_NEW)
        BEGIN
        UPDATE SPRING_SESSION ...
        COMMIT
  |
  ROLLBACK business transaction

Result:
  - Changes to ORDERS are rolled back.
  - Committed changes to SPRING_SESSION remain.
~~~

`REQUIRES_NEW` does not mean the session is guaranteed to save successfully. The session transaction can still roll back due to SQL errors, constraint violations, timeouts, dropped connections, or serializer failures prior to writing. It only decouples the session transaction's outcome from the suspended transaction.

### 3.1. Scope of the Transaction Manager

Propagation can only coordinate with an active transaction if the transaction manager governs the same resource and can recognize that transaction. If an application has multiple `DataSource`s or multiple transaction managers, verify explicitly which manager the session repository uses.

For example, suppose the business transaction uses `JpaTransactionManager` on one datasource while the session repository uses a different datasource/manager. In that case, do not assume the session transaction will suspend or join the business transaction the same way as when both share one compatible manager.

Inspect the `DataSource`, transaction manager, and repository `TransactionOperations` configuration. Never assume two tables share a transaction merely because they reside on the same database server.

## 4. Example: Business Rolls Back While Session Message Still Saves

Suppose checkout can fail because inventory changes. The service runs inside a business transaction:

~~~java
@Service
public class CheckoutService {

    private final OrderRepository orderRepository;
    private final InventoryService inventoryService;

    public CheckoutService(
            OrderRepository orderRepository,
            InventoryService inventoryService) {
        this.orderRepository = orderRepository;
        this.inventoryService = inventoryService;
    }

    @Transactional
    public void confirm(long orderId) {
        Order order = orderRepository.findById(orderId)
                .orElseThrow();

        inventoryService.reserve(order);
        order.markConfirmed();
        orderRepository.save(order);
    }
}
~~~

The controller catches the business exception and puts a UI message in the session:

~~~java
@PostMapping("/checkout/confirm")
public String confirm(
        @RequestParam long orderId,
        HttpServletRequest request,
        RedirectAttributes redirectAttributes) {

    try {
        checkoutService.confirm(orderId);
        redirectAttributes.addFlashAttribute(
                "message", "Order has been confirmed");
    } catch (InsufficientStockException ex) {
        request.getSession().setAttribute(
                "checkoutMessage",
                "Insufficient stock to confirm order");
    }

    return "redirect:/checkout";
}
~~~

If `checkoutService.confirm` throws `InsufficientStockException`, causing the service transaction to roll back, order and inventory changes are undone. The message is set after the exception leaves the service proxy and the controller catches it; Spring Session can save that message when the response completes.

On the next request, the checkout page reads `checkoutMessage` and removes it after displaying:

~~~java
@GetMapping("/checkout")
public String checkout(
        HttpServletRequest request,
        Model model) {

    HttpSession session = request.getSession(false);
    if (session != null) {
        Object message = session.getAttribute("checkoutMessage");
        if (message != null) {
            model.addAttribute("message", message);
            session.removeAttribute("checkoutMessage");
        }
    }

    return "checkout";
}
~~~

The UI message can survive even though the business transaction rolled back. This is a reasonable use case because the session stores display information, not the order confirmation outcome as a primary source of truth.

Note: if a controller or service sets a session attribute before the business transaction rolls back, that attribute can still be saved as well. Do not rely on statement order within the same method to assume a rollback will automatically undo session changes.

## 5. Dangerous Example: Session Claims Business Succeeded

Consider this snippet:

~~~java
@PostMapping("/checkout/confirm")
public String confirm(
        @RequestParam long orderId,
        HttpServletRequest request) {

    HttpSession session = request.getSession();
    session.setAttribute("checkoutStatus", "COMPLETED");

    checkoutService.confirm(orderId);
    return "redirect:/checkout";
}
~~~

If `checkoutService.confirm` throws an exception and the business transaction rolls back, the attribute `checkoutStatus=COMPLETED` can still be written by Spring Session when the request ends. The UI could display an invalid status even though the database has no confirmed order.

A better design:

- Do not set a success status before the service confirms success.
- Fetch order status from the database when rendering the page.
- Use the session only for notifications or transient UI state.
- If a durable processing result must be recorded, store it in a business table updated within the appropriate transaction.

Example:

~~~java
@PostMapping("/checkout/confirm")
public String confirm(
        @RequestParam long orderId,
        HttpServletRequest request) {

    checkoutService.confirm(orderId);

    HttpSession session = request.getSession();
    session.setAttribute("lastConfirmedOrderId", orderId);
    return "redirect:/checkout";
}
~~~

Even in this example, `lastConfirmedOrderId` is merely a UI hint. When the page displays the order, the service must still load the order from the database and verify access permissions. Never use a session attribute as sole proof that a payment succeeded.

## 6. When Must Business and Session Transactions Commit Together?

Some designs may require that session state only changes if the business transaction commits, or that session and business data roll back together. Clarify requirements before altering transaction policies.

### 6.1. Do Not Store Authoritative Business Data in the Session

This is usually the simplest and most durable solution. If state must follow the business transaction, store it in the business database within the same transaction. Keep only reference IDs or reproducible UI state in the session.

Examples:

- Order status: store in the `ORDERS` table.
- Payment status: store in the payment/ledger table.
- Inventory: update inside the business transaction with locking/versioning.
- Temporary error messages: can be stored in flash attributes or the session.

### 6.2. Set Session Attributes Only After Business Logic Succeeds

Setting attributes after the service call returns successfully prevents certain inconsistent states:

~~~java
checkoutService.confirm(orderId);
request.getSession().setAttribute("lastAction", "checkout-confirmed");
~~~

However, this is still not an atomic transaction between business data and the session. The service transaction can commit, and then saving the session can fail. In that scenario, business logic succeeded while the session lacks the UI flag. Thus, session flags must be reproducible and must never determine business correctness.

### 6.3. Changing the Repository's Transaction Policy

If you have special requirements, inspect the configuration API of your exact Spring Session JDBC version to customize `TransactionOperations` or the transaction manager used by the repository. Do not assume a standard Boot property exists to change the session save transaction propagation.

To make the session transaction join the business transaction usually requires `REQUIRED` propagation and the same transaction manager/resource. However, if Spring Session flushes at the end of the request after the service transaction has finished, changing propagation alone does not put the session and service into one shared transaction. You must explicitly change and control transaction/request boundaries while evaluating the filter lifecycle.

Avoid customizing repository transactions solely to achieve atomicity unless proven by integration tests. Combining business and session transactions can increase connection/lock hold times, impact responses, and make logouts or session updates dependent on business transaction outcomes.

## 7. Differences Between REQUIRED and REQUIRES_NEW

Two commonly discussed propagations:

| Propagation | When a Current Transaction Exists | Result If Outer Transaction Rolls Back |
|---|---|---|
| `REQUIRED` | Joins the current transaction | Participating work also rolls back |
| `REQUIRES_NEW` | Suspends the current transaction and starts a new transaction | Committed new transaction retains its result |

Conceptual example with `TransactionTemplate`:

~~~java
TransactionTemplate required = new TransactionTemplate(transactionManager);
required.setPropagationBehavior(
        TransactionDefinition.PROPAGATION_REQUIRED);

TransactionTemplate requiresNew = new TransactionTemplate(transactionManager);
requiresNew.setPropagationBehavior(
        TransactionDefinition.PROPAGATION_REQUIRES_NEW);
~~~

This illustrates Spring transaction semantics, not a configuration snippet meant to replace `JdbcIndexedSessionRepository`'s transaction operations. The repository may accept `TransactionOperations` via constructor or a version-specific configuration mechanism; use your version's API and avoid creating a second repository if Boot already manages the repository.

`REQUIRES_NEW` requires a genuinely new transaction. When the outer transaction holds a connection, the new transaction may need another connection. If the connection pool is too small, multiple concurrent requests holding outer transactions and calling `REQUIRES_NEW` can wait on connections, causing bottlenecks or timeouts. Measure pool capacity and real workload.

## 8. Session Save Failure After Business Commit

Because the session may be saved after the service transaction finishes, the following scenario can occur:

1. The business transaction commits the order successfully.
2. The controller returns and the response begins finalizing.
3. Spring Session writes the session to JDBC.
4. The session database encounters a connection or constraint error.
5. The response may fail during response commit or completion.

In that case, the order may already be saved successfully while the session was not updated. The application should not try to roll back an already committed order just because the session write failed; that transaction has finished and is no longer within rollback scope.

The design must ensure:

- Business data can be re-read from an authoritative source.
- Session attributes are purely auxiliary and reproducible.
- Session errors are logged/metered without exposing session IDs or sensitive contents.
- Clients can reload business state after receiving an error or retry requests using an idempotency key.
- APIs do not report that the business transaction failed if it actually committed; distinguish errors in the business phase from errors in the session save phase.

## 9. Rollback Does Not Automatically Undo Side Effects Outside the Transaction

Rollback only undoes operations participating in the rolling-back transaction. It does not automatically:

- Delete session attributes committed by the repository in an independent transaction.
- Unsend an email or unpublish a message already sent to a broker.
- Cancel another HTTP request that was already dispatched.
- Stop an already running background job.
- Undo changes committed inside a `REQUIRES_NEW` transaction.

This principle extends beyond Spring Session. When designing services, classify side effects by transaction boundary and use outbox patterns, after-commit events, or compensating mechanisms for external systems where needed.

For sessions, treat attribute persistence as an independent side effect. Never place attributes that determine transaction correctness inside the session.

## 10. Testing the Relationship Between the Two Transactions

Test against the same database type as production or an equivalent integration environment. A mock `HttpSession` cannot prove that session save transactions commit independently.

### 10.1. Testing Business Rollback While Session Persists

Test design:

1. Send a request that creates a session and writes an initial attribute.
2. Invoke a `@Transactional` service that updates a business table and intentionally throws a runtime exception.
3. Have the controller catch the exception and set a session message after the service transaction rolls back.
4. Let the request finish so Spring Session flushes data.
5. Send a follow-up request with the session cookie.
6. Verify the business record rolled back while the session message can still be read.

The test must check both data sources: the business table and the session repository. Do not assert only the first request's response body.

### 10.2. Testing Business Commit When Session Write Fails

In a controlled test environment:

1. Let the service commit business changes.
2. Cause the session write operation to fail, for example using a repository test double or database fault injection.
3. Verify the business data remains committed.
4. Verify the session error is observed and handled per policy.
5. Verify a subsequent request can reload business state from the database.

Do not induce failures by breaking the production schema. Use a dedicated test database or a test double at the right boundary.

### 10.3. Testing Transaction Propagation

If the repository is configured with custom transaction operations, verify:

- The session transaction uses the right transaction manager.
- `REQUIRES_NEW` actually suspends the outer transaction when using the same manager.
- Rolling back the outer transaction does not roll back an already committed session transaction.
- If using `REQUIRED`, session writes join the outer transaction while that transaction is active.
- The case where flushing happens after the service transaction is accurately simulated in tests.
- The connection pool has enough capacity for nested transactions under expected load.

## 11. Production Observability

Monitor the two transaction groups separately:

| Metric Group | Suggested Observations |
|---|---|
| Business | Transaction commit/rollback counts, service processing duration, domain errors |
| Session JDBC | Session insert/update/delete counts, SQL latency, connection errors, serialization errors |
| Resources | Connection pool active/idle counts, connection wait time, lock waits |
| HTTP | Response errors after business commit, slow request completions |

Logs should include a correlation ID linking the request, business transaction, and session save operation. Do not log raw session IDs, cookies, tokens, or full session attributes.

When investigating a failed request, determine:

1. Did the business transaction commit or roll back?
2. Did the session repository begin writing?
3. Did the session save transaction commit or roll back?
4. Did the response fail before or after the business transaction completed?
5. What is the final state in the business database and session repository?

Separating these two outcomes prevents the false conclusion that "the request errored" means "the business operation rolled back."

## 12. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Service rolls back, yet session still has new attribute | Session was written in an independent transaction or at request end | Store only UI information; never keep authoritative business state in the session |
| Order committed, yet response reports an error | Session write failed after the business transaction ended | Distinguish business errors from session errors; support state reloading and idempotency |
| Session does not roll back with service transaction | Repository uses `REQUIRES_NEW` or flushes after the service transaction | Understand transaction boundaries; customize propagation only with explicit atomicity requirements |
| `REQUIRES_NEW` exhausts connection pool | Outer transaction holds a connection while the new transaction needs another | Evaluate pool size, transaction duration, and concurrent load |
| UI status shows success, yet database rolled back | Session attribute was set before business commit | Set notifications after service succeeds and read authoritative status from the database |
| Two tables in the same database roll back inconsistently | Two repositories use different transaction managers or transaction boundaries | Check the actual transaction managers, datasources, and propagation |

## 13. Design Checklist

- [ ] Separate business data from UI data stored in the session.
- [ ] Understand when Spring Session JDBC flushes the session in the request lifecycle.
- [ ] Identify the repository's transaction manager and transaction operations.
- [ ] Do not assume business rollbacks automatically roll back sessions.
- [ ] Do not use the session as the source of truth for orders, payments, inventory, or permissions.
- [ ] Set notification attributes only after knowing the business outcome.
- [ ] Handle the case where business logic commits while session write fails.
- [ ] Evaluate connection pool sizing when using `REQUIRES_NEW`.
- [ ] Change propagation only when consistency requirements and tests prove the need.
- [ ] Test both the business database state and the session repository state.

Session save transactions and business transactions have distinct purposes, timing, and rollback scopes. With Spring Session JDBC, session save operations are usually managed independently—commonly with `REQUIRES_NEW`—and in Servlet applications may also occur at response completion after the service transaction. Consequently, a session can retain a notification or UI state even when business logic rolls back; conversely, business logic may have committed even if a session write fails. Store business truth in the business database, reserve sessions for transient state, and test the outcomes of both transactions separately.
