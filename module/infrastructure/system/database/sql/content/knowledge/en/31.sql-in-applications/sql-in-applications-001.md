# Division of Responsibilities Between SQL Statements and Application Code

An application may receive a request from a user, validate input, perform calculations, read and write to a database, call a payment service, send an email, and return a result. Together, those steps form a use case, but **that does not mean everything should live in one layer**.

SQL and application code have different strengths:

- **SQL/database** fits relational data: filtering, JOINs, aggregations, sorting, set-based updates, integrity constraints, transactions, and concurrency handling.
- **Application code** fits request/response handling, user authentication, use case orchestration, product-specific domain rules, external service integration, retries, UI, and presentation.
- **Both layers cooperate** to enforce business rules: the application helps validate early and return user-friendly errors; the database protects data invariants that must hold across every write path.

For example, when a user places an order, the application knows who the user is, which tenant the order belongs to, which promotion applies, and what notifications need to be sent. The database ensures the order, line items, inventory quantity, and events to publish are recorded consistently. If the application only reads inventory and then deducts it in a separate statement, two concurrent requests could sell the same last unit.

This lesson belongs to the **SQL in Applications** chapter of the **Database SQL** module. It explains how to choose which work belongs in SQL statements and which belongs in application code, and how to coordinate validation, authorization, transactions, ORM/JDBC, performance, testing, and migrations.

> The Java/JDBC and SQL examples in this lesson are architectural patterns. Pagination syntax, data types, locking, and specific features may differ across PostgreSQL, MySQL/MariaDB, SQL Server, Oracle, and SQLite. Test DDL/DML on a dedicated database before applying them to real data.

## 1. Why Divide Responsibilities?

An application typically has two main execution environments:

```text
User / API / Batch job
          |
          v
Application code
- receive request
- authentication and authorization
- input validation
- orchestrate use case
- call external services
          |
          v
Database driver / connection
          |
          v
Database
- SQL and query plan
- data constraints
- transactions and locking
- queries / updates
- durable storage
```

If everything is moved into the application, relational data may be overfetched, every row may trigger a separate query, and update steps may lose atomicity. If everything is moved into the database, stored procedures can turn into a second application that is hard to test, hard to integrate with HTTP, and hard to deploy across the product lifecycle.

### 1.1. Both Extremes Cause Problems

| Approach | Consequence |
|---|---|
| Load entire table into Java and filter | Wastes network, memory, and time |
| Loop over rows and run separate queries | N+1 queries, excessive round trips |
| Compute the same rule across multiple services | Inconsistent results |
| Validate only in the UI | Other APIs or batch jobs can write invalid data |
| Put the entire workflow in a procedure | Hard to call HTTP, email, queues, and manage retries |
| Use an ORM without inspecting generated SQL | Overfetch, N+1, poor query plans |
| Commit after each related data step | Can leave half-completed state |
| Hold a transaction open while waiting on an external service | Long locks and held connections |

There is no rule that "SQL is always faster than Java" or "all business logic must live in the application." You must evaluate **the type of work, data, consistency, permissions, and operational cost**.

## 2. Which Tasks Should SQL Handle?

SQL is designed to process **relational data sets**. The following tasks are usually a good fit for the database.

### 2.1. Filtering Data Close to Storage

Avoid loading all orders and filtering in Java:

```java
// Unsuitable when the orders table is very large.
List<Order> allOrders = orderRepository.findAll();

List<Order> drafts = allOrders.stream()
    .filter(o -> o.getTenantId() == authorizedTenantId)
    .filter(o -> o.getStatus() == OrderStatus.DRAFT)
    .toList();
```

Let SQL return only the required data set:

```sql
SELECT order_id, status, total_amount
FROM orders
WHERE tenant_id = ?
  AND status = ?
ORDER BY order_id;
```

The database can use indexes, statistics, and the query optimizer. The application receives only the rows it needs.

The tenant ID in the example must come from the server-side authenticated context, never blindly trusting an arbitrary tenant ID sent by the client.

### 2.2. JOINing Relational Data

If a screen needs each order's customer name, use a JOIN:

```sql
SELECT
    o.order_id,
    o.created_at,
    o.total_amount,
    c.customer_name
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
 AND c.tenant_id = o.tenant_id
WHERE o.tenant_id = ?
ORDER BY o.created_at DESC, o.order_id DESC;
```

Avoid loading the order list and then issuing an extra query to fetch the customer for each order. A JOIN lets the engine execute the combination according to its query plan.

### 2.3. Aggregations and Set-Based Calculations

Example revenue report by status:

```sql
SELECT
    status,
    COUNT(*) AS order_count,
    SUM(total_amount) AS total_amount
FROM orders
WHERE tenant_id = ?
  AND created_at >= ?
  AND created_at < ?
GROUP BY status
ORDER BY status;
```

The database is well suited for:

- COUNT, SUM, AVG, MIN, MAX.
- GROUP BY and HAVING.
- JOINs, subqueries, and CTEs.
- Window functions.
- Filtering by dates, statuses, and keys.
- Sorting, pagination, and top-N.
- Conditional bulk updates.

If you load hundreds of thousands of records into Java just to sum amounts, the application is redoing work the database can perform closer to the data.

### 2.4. Atomic Updates

Example inventory deduction:

```sql
UPDATE inventory
SET available_qty = available_qty - ?
WHERE product_id = ?
  AND tenant_id = ?
  AND available_qty >= ?;
```

The application binds the quantity, product ID, and tenant. After executing, check the affected row count:

- 1 row: deduction succeeded.
- 0 rows: product does not exist, is out of scope, or has insufficient inventory; distinguish per business rules if needed.
- More than 1 row: key/schema conditions may not match expectations.

The database evaluates the condition and performs the update in a single statement, eliminating the gap between "checked" and "changed."

### 2.5. Integrity Constraints

Rules that must hold for **every writer** should be protected in the schema:

```sql
CREATE TABLE order_items (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12,2) NOT NULL CHECK (unit_price >= 0),

    PRIMARY KEY (order_id, line_no),
    FOREIGN KEY (order_id) REFERENCES orders(order_id),
    FOREIGN KEY (product_id) REFERENCES products(product_id)
);
```

Constraints protect data across web APIs, mobile apps, batch imports, scheduled jobs, admin tools, and migration scripts. If validation exists only in Java, another write path can bypass it.

## 3. Which Tasks Should Application Code Handle?

The application understands **requests, users, and surrounding systems**.

### 3.1. Receiving Requests and Transforming Data

The application is typically responsible for:

- Parsing HTTP, JSON, forms, and messages.
- Checking types, formats, lengths, and request limits.
- Converting DTOs into commands/domain inputs.
- Returning structured errors to clients.
- Maintaining API compatibility across versions.

The database should not need to understand form field names, HTTP status codes, or how a screen displays errors.

### 3.2. Authentication and Authorization Orchestration

The application receives the authenticated identity from a session, token, or gateway and decides whether the user is allowed to run the use case.

```java
AuthenticatedUser user = authentication.currentUser();

long authorizedTenantId = user.tenantId();

orderService.cancelOrder(
    authorizedTenantId,
    user.userId(),
    request.orderId()
);
```

Do not take the tenant from the request and treat it as proof of access permission. The database can add RLS or tenant predicates in queries, but the identity source must have a trustworthy contract.

### 3.3. Coordinating Multiple Systems

A use case may involve:

1. Creating an order.
2. Recording a payment.
3. Sending a message to a broker.
4. Calling a shipping service.
5. Sending an email.
6. Updating delivery status.

The database can guarantee transactions for changes **within that database itself**. It cannot create a single standard ACID transaction spanning email, HTTP APIs, and an independent broker. The application or a workflow engine should orchestrate external steps, retries, timeouts, idempotency, and compensation.

### 3.4. Presentation and User Experience

Formatting currency by locale, translating statuses into UI labels, selecting languages, building response DTOs, toggling UI features, and mapping DB errors to user messages usually belong in the application/presentation layer.

### 3.5. Logic Requiring Libraries or External Environments

The application is better suited for file processing, generating PDFs/images, sending notifications, calling APIs, encryption, specialized algorithms, CAPTCHA, rate limiting, and long-running workflows.

The database still serves as durable storage and performs appropriate data transformations.

## 4. Decision Table: Where Should Work Live?

| Type of work | Usually suitable place | Reason |
|---|---|---|
| Filter by tenant/status | SQL | Reduces data transfer, uses indexes |
| JOIN customer/order | SQL | Relational data lives in the DB |
| Revenue aggregation | SQL | Aggregates and window functions |
| PK, FK, UNIQUE, NOT NULL, CHECK | Database | Protects all write paths |
| Conditional inventory deduction | SQL in a transaction | Atomic update and concurrency |
| Parse HTTP JSON | Application | Belongs to protocol/API |
| Validate request format | Application; DB adds constraints | Early error return and integrity |
| Authenticate user/token | Application/identity provider | Has credentials and session info |
| Tenant row isolation | Application + appropriate DB policy | Requires authorization and data protection |
| Call payment gateway | Application | Network integration and retries |
| Send email | Worker/application | Never hold transactions open to send |
| State transition | Domain/service + SQL | Use case and integrity work together |
| Format dates/currency for UI | Application | Locale and presentation |
| Process millions of rows as a set | SQL/bulk API | Avoids multi-round-trip loops |
| Multi-day processes | Workflow/application | Avoids long-held DB transactions |

This table is a starting point, not an absolute law. A rule can be checked in the application for good UX and enforced in the database so all write paths comply.

## 5. Three Layers of Checks: Input, Business Logic, and Database

```text
Request from client
       |
       v
[1] Input validation
- data types
- format
- size
- required fields
       |
       v
[2] Authorization + business logic
- does the user have permission?
- which tenant?
- is the state allowed?
- is the workflow valid?
       |
       v
[3] Database constraints + transaction
- FK / UNIQUE / CHECK
- atomic update
- locking / isolation
- consistent write
       |
       v
Result mapped back to API
```

### 5.1. UX Validation and Integrity Constraints Serve Different Purposes

For example, quantity must be greater than 0:

- The API DTO validates early to return a clear error message.
- The domain service checks quantity against product policy.
- The database has a CHECK constraint so no write path stores zero or negative values.

This is not pointless duplication if each layer has a clear purpose.

### 5.2. A Unique Constraint Cannot Be Replaced by a Prior SELECT

Naive approach:

```java
if (!repository.existsByEmail(email)) {
    repository.save(user);
}
```

Two requests can simultaneously see that the email does not exist yet and both INSERT. A database unique constraint/index is what arbitrates concurrency. The application can still pre-check for better UX, but it must still handle a unique violation on write.

### 5.3. Do Not Stuff Every Rule Into CHECK

CHECK is suited for local row-level conditions:

```sql
CHECK (quantity > 0)
CHECK (total_amount >= 0)
CHECK (status IN ('DRAFT', 'PAID', 'CANCELLED'))
```

Rules requiring external service calls, inspecting multiple tables, or orchestrating workflows typically need an application service, transaction, FK/unique, trigger, or stored procedure depending on the invariant. Do not force every domain rule into a plain CHECK constraint.

## 6. End-to-End Example: Placing an Order

Use case: a user creates an order containing multiple products.

### 6.1. Application Responsibilities

1. Authenticate the user.
2. Read the tenant from the security context.
3. Parse the request, verify the item list is non-empty and quantities are positive.
4. Check purchasing permissions and product policies.
5. Fetch authoritative prices from the database or pricing service.
6. Open a transaction.
7. Write the order and line items, deduct inventory.
8. Write the outbox event in the same transaction.
9. Commit.
10. A worker reads the outbox and calls the broker/payment/shipping.
11. Return the result to the client.

### 6.2. Database Responsibilities

- Enforce FK to products.
- Enforce positive quantity and non-negative amounts.
- Guarantee unique order/line-item keys.
- Conditionally deduct inventory.
- Write order, order_items, and outbox atomically.
- Manage locks/MVCC per transaction.
- Roll back all changes if any step fails.

### 6.3. Diagram

```text
HTTP POST /orders
      |
      v
Controller
  parse + validate request
      |
      v
Application service
  authenticate / authorize
  apply domain policy
      |
      v
Transaction boundary
      |
      +--> INSERT orders
      |
      +--> UPDATE inventory
      |      WHERE available_qty >= quantity
      |
      +--> INSERT order_items
      |
      +--> INSERT outbox_events
      |
      v
COMMIT
      |
      v
Outbox worker
  publish event / call external service
      |
      v
Retry / update delivery state
```

### 6.4. Illustrative Schema

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    sku TEXT NOT NULL,
    unit_price NUMERIC(12,2) NOT NULL CHECK (unit_price >= 0),
    available_qty INTEGER NOT NULL CHECK (available_qty >= 0),
    UNIQUE (tenant_id, sku)
);

CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('DRAFT', 'CONFIRMED', 'CANCELLED')),
    total_amount NUMERIC(14,2) NOT NULL CHECK (total_amount >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    line_no INTEGER NOT NULL,
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12,2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);

CREATE TABLE outbox_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    aggregate_type TEXT NOT NULL,
    aggregate_id BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMPTZ
);
```

This is an illustrative schema. Production requires appropriate tenant/customer constraints, indexes, permissions, retention, and price snapshot rules.

### 6.5. Deducting Inventory with a Conditional Statement

Do not SELECT inventory in Java and then UPDATE separately:

```java
int available = repository.findAvailable(productId);

if (available >= quantity) {
    repository.decrease(productId, quantity);
}
```

Another request can change inventory between the two steps. Instead, use:

```sql
UPDATE products
SET available_qty = available_qty - ?
WHERE product_id = ?
  AND tenant_id = ?
  AND available_qty >= ?;
```

JDBC:

```java
int changed;

try (PreparedStatement ps = connection.prepareStatement("""
        UPDATE products
        SET available_qty = available_qty - ?
        WHERE product_id = ?
          AND tenant_id = ?
          AND available_qty >= ?
        """)) {
    ps.setInt(1, quantity);
    ps.setLong(2, productId);
    ps.setLong(3, authorizedTenantId);
    ps.setInt(4, quantity);

    changed = ps.executeUpdate();
}

if (changed != 1) {
    throw new InsufficientInventoryException(productId);
}
```

The application decides how to respond when deduction fails; the database executes the atomic conditional deduction.

### 6.6. Who Decides the Order Price?

The client should send product ID and quantity, and must not decide the final price. The server retrieves the authoritative price, applies discounts/taxes per domain policy, and stores a **unit price snapshot** in `order_items`. If the product price changes tomorrow, historical orders still preserve the transacted price.

Parameter binding only protects SQL syntax; it does not prove that a client-supplied price is legitimate.

## 7. Where Should the Transaction Boundary Be Placed?

A transaction is usually opened in the **application service/use case**, because the application knows which DB operations must succeed together.

```java
connection.setAutoCommit(false);

try {
    // INSERT order
    // UPDATE inventory
    // INSERT order_items
    // INSERT outbox_events

    connection.commit();
} catch (SQLException | RuntimeException ex) {
    connection.rollback();
    throw ex;
} finally {
    connection.setAutoCommit(true);
}
```

This is a simplified example. Production should use a transaction manager/framework to handle connections, rollbacks, exception translation, and connection state.

### 7.1. Group Changes That Must Succeed Together

For example, creating `order`, `order_items`, deducting inventory, and writing the outbox need to be in the same transaction if business rules require all of them to succeed together. If one step fails, roll back the related changes.

### 7.2. Do Not Hold a Transaction Open During HTTP Calls

A problematic design:

```text
BEGIN;
INSERT order;
Call payment provider over HTTP and wait 20 seconds;
INSERT payment result;
COMMIT;
```

While waiting, the transaction can hold locks and connections. The external service might also process the payment while the response is lost.

A design that is usually easier to operate:

1. Transaction A writes the order in a pending state and an outbox command.
2. Commit.
3. A worker calls the payment provider with an idempotency key.
4. Transaction B records the payment result.
5. Retry or compensate via a state machine when needed.

### 7.3. DB Transactions Do Not Include Email or Brokers

A database rollback cannot unsend an email or unpublish a message. The transactional outbox writes the event to publish inside the same data transaction; a worker publishes it after commit. Consumers need idempotency/deduplication because an outbox typically guarantees at-least-once delivery, not exactly-once on its own.

## 8. Avoiding N+1 Queries and Overfetch

Suppose you need to display 100 orders along with customer names.

Avoid:

```java
List<Order> orders = orderRepository.findRecentOrders(tenantId);

for (Order order : orders) {
    Customer customer =
        customerRepository.findById(order.getCustomerId());
    render(order, customer);
}
```

If each customer lookup runs a query, the total can be 1 + N queries.

Use a JOIN/projection:

```sql
SELECT
    o.order_id,
    o.created_at,
    o.total_amount,
    c.customer_name
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
 AND c.tenant_id = o.tenant_id
WHERE o.tenant_id = ?
ORDER BY o.created_at DESC, o.order_id DESC
FETCH FIRST 100 ROWS ONLY;
```

The `FETCH FIRST` syntax is supported on many modern DBMSs; PostgreSQL/MySQL commonly use `LIMIT`. Choose according to the dialect.

### 8.1. Do Not Load All Columns When Only a Few Are Needed

Instead of:

```sql
SELECT *
FROM customers
WHERE tenant_id = ?;
```

select only the required data:

```sql
SELECT customer_id, customer_name
FROM customers
WHERE tenant_id = ?
ORDER BY customer_name;
```

Benefits include lower data transfer, memory usage, serialization overhead, and reduced risk of accidentally reading sensitive columns. DTOs/projections usually fit screens or reports better than full entity graphs.

### 8.2. ORM Fetch Strategies Must Be Measured

JOIN fetch can duplicate parent rows; eager-loading every relationship can cause overfetch. Choose based on row counts, relationship type, pagination, payload size, query plan, and actual query count. Do not fix N+1 by loading the entire graph in every case.

## 9. ORM vs. Raw SQL: Choose by Task

An ORM is a tool for mapping objects and relations, not a reason to avoid SQL.

| Task | Usually suitable approach |
|---|---|
| Simple CRUD on entities | ORM/repository |
| Moderate business queries | ORM queries, JPQL, Criteria |
| Complex aggregate reports | SQL projections/native queries |
| Bulk update/delete | SQL bulk statement or appropriate ORM API |
| Queries needing tuning for a specific plan | SQL with EXPLAIN |
| Multiple DB operations that must succeed together | Transaction service + SQL/ORM |
| Basic portability needed | ORM and standard SQL where appropriate |
| Using DBMS-specific features | Native SQL isolated behind repository/dialect |

### 9.1. ORMs Still Generate SQL

Even when code calls:

```java
repository.findByTenantIdAndStatus(tenantId, status);
```

the ORM still generates SQL. You must understand the actual query, lazy/eager loading, transactions, locking/versioning, N+1, and indexes.

### 9.2. Bulk DML and the Persistence Context

A direct UPDATE statement may not immediately synchronize entities already loaded in a JPA/Hibernate persistence context. When using bulk DML:

- Flush necessary changes before running it.
- Consider clearing/refreshing afterward.
- Check second-level cache and optimistic versions.
- Ensure a transaction is active.
- Do not let in-memory entities reflect stale state.

## 10. Validation and Business Rules

A quantity field can be checked across multiple layers, each with a different goal.

| Check | Application | Database |
|---|---|---|
| Required in request | Yes, return clear error | NOT NULL for required data |
| Valid email format | Yes | Appropriate constraint can be added |
| Positive quantity | Yes | CHECK |
| Unique email | Can pre-check | UNIQUE is the decisive guarantee |
| Product exists | Can check for UX | FK |
| Product belongs to tenant | Authorization/domain | Composite FK, RLS, or appropriate predicate |
| Valid state transition | Domain service | Conditional UPDATE/appropriate constraint |
| Total matches official price | Domain/service | Store snapshot and appropriate constraints |

### 10.1. Rules That Must Hold for Every Writer

If a data invariant must hold regardless of whether writes come from an API, job, or admin tool, protect it in the database with appropriate constraints or transactions. The application still pre-validates for good UX.

### 10.2. Use-Case-Dependent Rules

A rule like "only a manager may cancel an order after confirmation" depends on identity, role, state, and product workflow. The application service typically orchestrates it; SQL performs a conditional update to prevent races; the database can add policies or triggers when every write path must be guarded.

Avoid duplicating rules in a way where each service interprets them differently. Maintain one clear domain definition and contract between layers.

## 11. Authorization: Application and Database Cooperate

The application knows the user, role, and use case. The database can add policies close to the data.

### 11.1. Tenant Predicate in SQL

```sql
SELECT order_id, status, total_amount
FROM orders
WHERE tenant_id = ?
  AND order_id = ?;
```

The tenant ID must come from the authenticated context. If taken from the request without verification, the query can still read another tenant's data even when fully parameterized.

### 11.2. Row-Level Security

PostgreSQL and some other DBMSs provide RLS/policies to restrict rows by role/context. When using it, verify:

- Tenant context is set from a trusted source.
- Connection pools reset context between requests.
- Owner/BYPASSRLS/security definer behavior is clearly understood.
- Policies apply properly to SELECT/INSERT/UPDATE/DELETE.
- Tests run as the actual application role, not superuser.

RLS adds a data-protection layer; it does not replace authentication and does not fix SQL injection.

### 11.3. Least Privilege

Separate roles by purpose:

- Read-only/report role.
- Application write role.
- Migration role.
- Routine owner role.
- Monitoring role.

Do not use superuser or DBA accounts for normal requests. Grant only the necessary schema/table/column/routine permissions to shrink the blast radius if an application bug occurs.

## 12. Stored Procedures/Functions: When Are They Appropriate?

Stored routines can be appropriate when:

- Multiple applications share a complex data operation.
- Multiple rows need atomic updates close to the data.
- A database API with explicit permissions is desired.
- Set-based processing avoids multiple round trips.
- Routines serve as a stable contract in legacy systems.
- Data-access logic needs encapsulation for multiple clients.

Example conditional state transition:

```sql
UPDATE orders
SET status = 'CANCELLED'
WHERE order_id = p_order_id
  AND tenant_id = p_authorized_tenant
  AND status = 'DRAFT';
```

The application calls the routine, checks the result, and orchestrates notifications.

### 12.1. When Not to Put the Entire Workflow in a Procedure?

It is unsuitable if the routine must call multiple HTTP APIs, send emails, generate files, wait for users, orchestrate long workflows, or use specialized libraries unavailable inside the DB.

### 12.2. Stored Procedures Are Not Automatically Safe

Routines still require parameterization for dynamic values, identifier allowlisting, least privilege, validation, authorization, transactions, and testing. Putting SQL inside a procedure does not prevent injection if it concatenates input into dynamic SQL internally.

## 13. SQL Injection Is a Bug at the Application/Database Boundary

Wrong:

```java
String sql =
    "SELECT * FROM users WHERE email = '" + email + "'";
```

Untrusted input is concatenated into SQL text. Fix:

```java
String sql = "SELECT user_id FROM users WHERE email = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, email);
}
```

The application keeps the query structure fixed and binds values; the database parses/executes a fixed syntax.

### 13.1. Identifiers Cannot Be Bound Like Values

Do not write:

```sql
SELECT * FROM orders ORDER BY ?;
```

expecting the parameter to become a column name. Use an allowlist:

```java
String sortColumn = switch (request.sort()) {
    case "created" -> "created_at";
    case "amount" -> "total_amount";
    case "id" -> "order_id";
    default -> throw new IllegalArgumentException("Unsupported sort");
};
```

Only interpolate fixed fragments chosen by code; tenant, status, limit, and other values must still be bound.

### 13.2. Parameterization Is Not Authorization

A fully bound query can still read the wrong tenant if permission checks are wrong. Injection prevention and access control are two separate responsibilities.

## 14. Error Handling: Mapping DB Errors to Business Outcomes

| DB Error | Common application handling |
|---|---|
| Unique violation | Conflict "code already exists" |
| FK violation | Relationship missing or target deleted |
| CHECK violation | Validation error or write-path bug |
| Deadlock | Rollback, bounded retry if idempotent |
| Serialization failure | Retry transaction per policy |
| Timeout | Transient failure, inspect query/locks |
| Connection failure | Bounded retry/circuit breaker |
| Syntax error | Usually a query/migration bug |

Never return raw SQL, schemas, passwords, or connection details to the client. Log correlation IDs and error codes while redacting sensitive data.

### 14.1. Affected Rows Matter

An UPDATE without exceptions can still affect 0 rows. The application must distinguish not found, unauthorized, state already changed, or concurrent competing requests. Never assume "no SQL error = use case succeeded."

## 15. Performance: Measure Before Moving Logic Between Layers

### 15.1. Round Trips Can Cost More Than Small Computations

500 separate queries can spend more time in network/driver/lock overhead than one set-based query. Combining queries or batching can reduce overhead.

### 15.2. Heavy CPU Work May Belong in the Application

Image processing, cryptography, ML, or algorithms needing specialized libraries usually belong in a service/worker. Fetch only the needed data and write results in an appropriate transaction.

### 15.3. SQL Fits Bulk Updates

```sql
UPDATE invoices
SET overdue = TRUE
WHERE due_at < CURRENT_TIMESTAMP
  AND paid_at IS NULL
  AND overdue = FALSE;
```

A set-based UPDATE usually makes more sense than loading each invoice into Java and updating individually. For very large tables, consider indexes, batching, partitioning, lock duration, and logging.

### 15.4. Inspect Execution Plans

- PostgreSQL: EXPLAIN and EXPLAIN ANALYZE.
- MySQL: EXPLAIN/EXPLAIN ANALYZE depending on version.
- SQL Server: actual execution plan and STATISTICS IO/TIME.
- Oracle: execution plan and runtime statistics.
- SQLite: EXPLAIN QUERY PLAN.

Evaluate query plans, row counts, IO, lock waits, data transferred, and latency. Do not optimize merely by counting Java lines or SQL statements.

## 16. Batch Processing: Set-Based SQL or Application Loops?

If you need to flag eligible customers in bulk:

```sql
UPDATE customers
SET segment = 'LOYAL'
WHERE tenant_id = ?
  AND lifetime_value >= ?;
```

this is usually better than calling a separate UPDATE per ID when the rule can be expressed as a set.

Application-side batching still fits when each row requires an external API call, follows different workflows, needs chunked processing, or uses an algorithm unsuitable for SQL. You can use JDBC batching, bulk loading, or staging tables followed by set-based SQL for the data processing portion.

## 17. Schema Migrations and Source of Truth

The database schema is a contract between application versions. Migrations must be managed like code:

- Creating/altering tables, columns, indexes, and constraints.
- Backfilling data.
- Compatibility for old/new apps during deployment.
- Rollback/forward strategy.
- Checking locks and index build times.
- Separating migration privileges from the request role.

Do not run arbitrary ALTER TABLE statements inside every request.

### 17.1. Expand-and-Contract

1. Expand: add new columns/objects compatible with the old app.
2. Deploy the new app capable of reading/writing the new structure.
3. Backfill in batches.
4. Switch reads to the new column.
5. Contract: drop the old column only when the old app is no longer running.

### 17.2. Defaults Need a Single Source of Truth

If DB defaults generate values, the application must understand that behavior. If Java, ORM annotations, DB defaults, and batch scripts define different values, data can become inconsistent. Define the authoritative source clearly and test all write paths.

## 18. Application Layer Structure

A common layout:

```text
Controller / API adapter
        |
        v
Application service / use case
        |
        +--> Domain model / policy
        |
        +--> Repository / DAO
                  |
                  v
             JDBC / ORM
                  |
                  v
               Database
```

### 18.1. Controller

The controller parses requests, performs basic input validation, and calls the use case. It should not combine long SQL, transactions, retries, DB error mapping, and external API integrations all in one place.

### 18.2. Repository/DAO

The repository encapsulates data-access details and exposes a domain-oriented API:

```java
Optional<OrderSummary> findSummary(
    long authorizedTenantId,
    long orderId
);

int markAsPaid(
    long authorizedTenantId,
    long orderId,
    Instant paidAt
);
```

Inside, it may use an ORM or raw SQL. The controller does not need to know table names or dialects.

### 18.3. Application Service

```java
@Transactional
public OrderResult confirmOrder(
        AuthenticatedUser user,
        ConfirmOrderCommand command) {

    Order order = orderRepository
        .findForUpdate(user.tenantId(), command.orderId())
        .orElseThrow(OrderNotFoundException::new);

    orderPolicy.assertCanConfirm(user, order);

    inventoryRepository.reserve(
        user.tenantId(),
        order.items()
    );

    order.confirm(clock.instant());

    outboxRepository.add(
        OrderConfirmedEvent.from(order)
    );

    return OrderResult.from(order);
}
```

This is pseudocode. Repositories must share the same transaction context; calling external services should happen after commit via outbox/workers.

## 19. Portability Across DBMSs

Standard SQL reduces differences, yet each DBMS has its own dialect, types, transactions, and features.

| Difference | Example |
|---|---|
| Pagination | LIMIT/OFFSET, OFFSET/FETCH, TOP |
| Auto-generated IDs | IDENTITY, SERIAL, sequence |
| JSON | jsonb, native JSON, NVARCHAR + ISJSON, CLOB + IS JSON |
| Upsert | ON CONFLICT, ON DUPLICATE KEY, MERGE |
| Returning | RETURNING, OUTPUT, generated keys |
| Locking | FOR UPDATE and variants |
| Boolean | BOOLEAN or numeric/bit conventions |
| DDL transactions | DDL rollback capabilities differ |

You can use an ORM for basic CRUD; native SQL should be isolated in repositories/dialect adapters and tested against the real production DBMS. Do not test only on H2 if production runs PostgreSQL/MySQL.

Portability does not require avoiding all DBMS-specific SQL. You just need to know what is dialect-dependent and test it.

## 20. When to Put More Logic in the Database?

The database is a natural fit when:

- Multiple applications write to the same schema.
- An invariant must hold for every writer.
- A large set-based operation is required.
- Multiple rows need atomic updates.
- Stored procedures serve as a stable contract across multiple clients.
- Access must be restricted via routines/views/RLS.
- Data should not leave the DB due to policy or size.

For example, a bank might use a stored procedure to transfer funds between two accounts in one transaction, checking balances and writing ledger entries. The application still handles user authentication, MFA, product limits, notifications, and workflow.

## 21. When to Put More Logic in the Application?

The application is a good fit when:

- Rules depend on the request, identity, or UX.
- Multiple services must be coordinated.
- Workflows are long-running and need retries/compensation.
- Specialized language libraries are required.
- Logic evolves with the product and needs independent deployment.
- Domain logic needs unit testing without booting a DB.

Still, the application should use SQL for set-based data manipulation, and the database still needs constraints to protect data.

## 22. Do Not Turn the Database Into a Service Bus

Avoid designing triggers/procedures that directly send HTTP requests, emails, or wait on multi-hour workflows. External side effects are hard to roll back with a DB transaction. For notifications and brokers, outbox + worker is usually easier to operate.

Conversely, do not turn the application into a client issuing tiny individual SELECTs. SQL should handle querying and set-based data operations.

## 23. Testing by Layer

### 23.1. Unit Tests

Test domain/application logic without needing a DB:

- State transition rules.
- Discount/tax policies.
- Validation.
- Authorization policies.
- Retry/idempotency decisions.
- Error mapping to API responses.

Mock repositories do not prove that real SQL is correct.

### 23.2. Integration Tests

Use a production-compatible DBMS to verify:

- SQL syntax and type mapping.
- Constraints.
- Transaction rollbacks.
- Locking/concurrency.
- RLS/permissions.
- Stored procedures/triggers.
- Query counts and N+1.

### 23.3. Concurrency Tests

Scenarios to test:

- Two requests buying the last unit of inventory simultaneously.
- Two requests creating the same email.
- Two requests transitioning state simultaneously.
- Two requests updating a document with the same version.
- Retrying after a timeout when it is unknown whether the previous request committed.

Mock repositories cannot adequately simulate locking and isolation; real DBs and concurrent transactions are needed.

## 24. Revenue Report Example

Requirement: daily revenue for a given month.

Avoid loading every invoice into Java to sum them when data is large:

```java
List<Invoice> invoices =
    invoiceRepository.findByTenantAndMonth(tenantId, month);

Map<LocalDate, BigDecimal> totals = new HashMap<>();

for (Invoice invoice : invoices) {
    totals.merge(
        invoice.getIssuedAt().toLocalDate(),
        invoice.getTotalAmount(),
        BigDecimal::add
    );
}
```

SQL can aggregate:

```sql
SELECT
    CAST(issued_at AS DATE) AS invoice_day,
    SUM(total_amount) AS revenue
FROM invoices
WHERE tenant_id = ?
  AND issued_at >= ?
  AND issued_at < ?
  AND status = 'ISSUED'
GROUP BY CAST(issued_at AS DATE)
ORDER BY invoice_day;
```

The application binds tenant/dates and formats the output. If revenue depends on point-in-time taxes, exchange rates, or fees, versioned domain rules and historical component snapshots are needed.

## 25. Logging and Observability

The application typically knows the request ID, authenticated user/tenant, use case, and business outcome. The database/driver knows the statement, duration, affected rows, lock waits, query plan, and SQLSTATE. These can be correlated via trace/correlation IDs.

Do not log bind values indiscriminately: they may contain PII, tokens, or payment data. Configure redaction, log access controls, retention, and never log passwords or access tokens.

Query logs do not necessarily know "who approved a refund and why." The application needs audit events with actor, reason, and request ID; the database can store audit records in the same transaction when consistency is required.

## 26. Common Mistakes

| Mistake | Consequence | Right approach |
|---|---|---|
| Load full table into app to filter | Overfetch, wastes memory/network | Filter in SQL |
| Loop over rows and issue queries | N+1 | JOIN, batch, or set-based SQL |
| Validate only in the UI | Other APIs/jobs write bad data | Validate on server and DB constraints |
| Only SELECT before INSERT | Race condition | UNIQUE constraint/index |
| Compute one rule in multiple places | Inconsistency | Single source of truth and contract |
| Put all workflows in procedures | Hard to integrate and operate | DB handles data; app orchestrates |
| Pull all aggregates into Java | High round-trip cost | SQL aggregates |
| Use ORM without inspecting SQL | N+1, poor queries | Logs/EXPLAIN and integration tests |
| Scatter native SQL everywhere | Hard to switch dialects | Repository/dialect adapter |
| Hold transactions during HTTP calls | Long locks and connections | Outbox/worker |
| Trust price/tenant from client | Wrong business logic, data leak | Fetch from authoritative source |
| Over-privileged app account | Large blast radius | Least privilege |
| Ignore affected rows | Treat 0 rows as success | Check DML results |
| Swallow constraint violations | API and data diverge | Rollback and map errors |
| Treat PreparedStatement as authorization | Still reads unauthorized rows | Tenant/ownership checks |
| Triggers calling external services | Side effects hard to roll back | Outbox + worker |
| Skip concurrency testing | Production race conditions | Concurrent integration tests |
| Test only on H2 | Dialect/transaction differences | Test on real DBMS |
| Alter schema inside requests | Uncontrolled migrations | Migration pipeline |

## 27. Decision Process for Where to Place Logic

When adding a new piece of logic, walk through these questions:

1. **Does it process relational data sets?** For filtering, JOINs, aggregates, bulk DML, sorting, or pagination, start with SQL.
2. **Is it a data invariant for every writer?** If yes, use appropriate DB constraints/indexes/FKs/transactions or policies.
3. **Does it depend on identity, requests, or external services?** If yes, place orchestration/authorization in the application service.
4. **Must multiple DB operations succeed together?** Place the transaction boundary at the use case and group them in one transaction.
5. **Does it call external services or wait a long time?** Do not keep DB transactions open; use outbox, queues, workflows, and idempotency as needed.
6. **Is there dynamic SQL structure?** Bind values, allowlist identifiers/keywords; never accept raw SQL from clients.
7. **Is there performance evidence?** Inspect query plans, query counts, rows transferred, lock waits, and latency.
8. **Can it be tested and deployed independently?** Separate domain unit tests, SQL integration tests, and schema migrations.

## 28. Practice Exercises with Answers

### Exercise 1. Where to Filter Data?

**Scenario:** the `orders` table has 5 million rows; the screen only needs 20 DRAFT orders for the current tenant.

**Answer:** filter and paginate in SQL with WHERE tenant/status, ORDER BY, and LIMIT/FETCH. Bind parameters; the application receives only 20 rows.

### Exercise 2. Quantity Validation

**Requirement:** quantity must not be zero or negative.

**Answer:** the application validates to return clear errors; the database sets `CHECK(quantity > 0)` so every write path complies.

### Exercise 3. Preventing Concurrent Duplicate Emails

**Scenario:** two requests both call `existsByEmail` and then INSERT.

**Answer:** UNIQUE constraint/index. The application can still pre-check, but it must handle unique violations on write.

### Exercise 4. Summing Revenue

**Scenario:** totals by tenant and month are needed from millions of invoices.

**Answer:** SQL uses SUM, GROUP BY, and date ranges; the application binds tenant/dates and formats the output.

### Exercise 5. Sending Confirmation Emails

**Question:** should a DB transaction stay open while sending an email?

**Answer:** usually no. Write the order and outbox event in the transaction, commit, and have a worker send the email with retries/idempotency.

### Exercise 6. Deducting Inventory

**Question:** SELECT inventory in Java then UPDATE separately, or conditional UPDATE?

**Answer:** atomic UPDATE with `WHERE available_qty >= quantity`; check affected rows inside the transaction.

### Exercise 7. N+1 Query

**Scenario:** 100 orders, each issuing one query to fetch the customer.

**Answer:** JOIN/projection or appropriate batch fetch; check query counts, do not eager-load every relationship.

### Exercise 8. Order Cancellation Rule

**Question:** only DRAFT orders can be cancelled—where should this live?

**Answer:** the domain/service defines the use case; the SQL UPDATE includes the status predicate to prevent races; constraints/triggers if every write path needs protection.

### Exercise 9. Tenant ID from Request

**Scenario:** SQL binds tenant ID, but takes it from client JSON.

**Answer:** insufficient. Read the tenant from the server-side authenticated context and apply appropriate authorization/RLS.

### Exercise 10. Slow ORM Query

**Question:** should the ORM be removed immediately?

**Answer:** inspect the generated SQL, N+1, fetch strategy, indexes, and query plan first. Use projections/native SQL for specific queries if needed.

### Exercise 11. Stored Procedure Calling Payment API

**Question:** should a procedure call an HTTP payment provider?

**Answer:** usually no. The application/worker orchestrates external APIs; DB routines can perform atomic data operations.

### Exercise 12. Constraint Violated

**Scenario:** the DB returns an FK error, yet the API still returns success.

**Answer:** roll back the transaction and map the error properly. Never swallow exceptions and treat the write as successful.

### Exercise 13. Dynamic ORDER BY

**Scenario:** the client sends a sort column name.

**Answer:** binding cannot substitute identifiers. Use an allowlist mapping to fixed column names; bind the remaining values.

### Exercise 14. Multi-Tenant Report

**Scenario:** a GROUP BY tenant query returns metrics for all tenants to a single tenant viewer.

**Answer:** restrict tenants via authorization or limit to a privileged reporting role. Valid SQL does not automatically guarantee correct permissions.

### Exercise 15. Bulk Update with ORM

**Scenario:** JPQL bulk UPDATE runs while entities remain in the persistence context.

**Answer:** bulk DML may not sync in-memory entities. Flush beforehand if needed, clear/refresh afterward, and check versions/caches.

### Exercise 16. Schema Changes During Deployment

**Scenario:** the new app requires a new column while the old app is still running.

**Answer:** expand-and-contract: add compatible structures, deploy, backfill, switch reads/writes, and only then drop old structures.

### Exercise 17. Calculating Shipping Fees

**Scenario:** fees depend on address, delivery zone, and a partner API.

**Answer:** the application service orchestrates policies/APIs; SQL stores the fee snapshot and required audit data.

### Exercise 18. Marking Millions of Expired Records

**Question:** load into Java and update row by row, or set-based UPDATE?

**Answer:** usually a predicate-based SQL UPDATE; chunk by batches/partitions if lock/log control is needed.

### Exercise 19. Checking User Permissions

**Scenario:** the controller checks the `operator` role, but the repository looks up only by `order_id`.

**Answer:** a functional role does not prove the user owns the order. Object-level authorization and tenant/owner predicates are needed.

### Exercise 20. Testing Only with Mocks

**Question:** do mock repositories prove FK/locking/SQL behavior is correct?

**Answer:** no. Integration tests against a production-compatible DBMS are required.

### Exercise 21. When to Use a Stored Procedure?

**Scenario:** multiple applications need to transfer money between two accounts in one transaction.

**Answer:** a procedure can be an appropriate data API if permissions, inputs, transactions, and auditing are clear. The application still handles authentication and workflow orchestration.

### Exercise 22. Deep OFFSET

**Scenario:** page 100,000 is slow.

**Answer:** inspect the query plan/indexes and consider keyset pagination with a stable sort key. No need to move all pagination into Java.

### Exercise 23. Client-Supplied Product Price

**Scenario:** the client sends `product_id`, `quantity`, and `unit_price`; SQL binds all three.

**Answer:** binding prevents injection but does not validate price accuracy. The server must retrieve the authoritative price and store a snapshot.

### Exercise 24. Writing Audit Alongside Status

**Scenario:** an audit record must exist alongside an order status change.

**Answer:** write the audit row in the same transaction as the UPDATE; the application supplies the authenticated actor/reason.

### Exercise 25. Multi-Hour Task

**Scenario:** importing 10 million rows where each row requires an external API check.

**Answer:** a worker orchestrates chunks, retries, and state; staging/bulk SQL handles the appropriate load/validation parts. Do not hold one transaction open for hours if checkpointing is possible.

### Exercise 26. Cart Total

**Question:** should it be calculated in Java or SQL?

**Answer:** SQL fits aggregating lines stored in the DB; domain services fit complex pricing/discounts. Define the source of truth, snapshots, and transactions.

## 29. Official Reference Documentation

Syntax and transaction behavior vary by DBMS and version. The following resources are good starting points:

- **Java JDBC — Prepared Statements:** https://docs.oracle.com/javase/tutorial/jdbc/basics/prepared.html
- **Java JDBC — Transactions:** https://docs.oracle.com/javase/tutorial/jdbc/basics/transactions.html
- **Spring — Declarative Transaction Management:** https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html
- **Spring JDBC — JdbcTemplate:** https://docs.spring.io/spring-framework/reference/data-access/jdbc/core.html
- **PostgreSQL — Transactions:** https://www.postgresql.org/docs/current/tutorial-transactions.html
- **PostgreSQL — Constraints:** https://www.postgresql.org/docs/current/ddl-constraints.html
- **PostgreSQL — EXPLAIN:** https://www.postgresql.org/docs/current/sql-explain.html
- **MySQL — InnoDB Transaction Model:** https://dev.mysql.com/doc/refman/8.4/en/innodb-transaction-model.html
- **SQL Server — Transactions:** https://learn.microsoft.com/en-us/sql/t-sql/language-elements/transactions-transact-sql
- **Oracle — Managing Transactions:** https://docs.oracle.com/en/database/oracle/oracle-database/19/lnpls/transaction-processing-and-control.html
- **SQLite — Transactions:** https://www.sqlite.org/lang_transaction.html
- **OWASP — SQL Injection Prevention:** https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html

## Conclusion

**SQL and application code should cooperate according to their strengths and consistency boundaries.**

- Place filtering, JOINs, aggregates, bulk DML, constraints, and atomic updates in the database where relational data and integrity must be protected.
- Place authentication, use-case authorization, workflow orchestration, external communication, request handling, and presentation in the application.
- Use transactions in application services to group DB changes that must succeed together; the database enforces atomicity, locking, and constraints.
- Use parameterized SQL, allowlists for dynamic structure, and least privilege; ORMs and stored procedures do not guarantee safety by themselves.
- Measure query plans, round trips, data transferred, locks, and latency before moving logic between layers.

Practical principle: **the application decides which use case the user wants to execute and orchestrates the overall process; the database ensures data is read, combined, and modified correctly according to integrity rules inside transactions.** When each layer has clear responsibilities, systems are easier to test, easier to operate, and less prone to data errors.
