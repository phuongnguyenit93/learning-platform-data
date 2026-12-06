# Role of `XADataSource`, `XAConnection`, and the Transaction Coordinator in JDBC

In a Java application using JDBC, `Connection.commit()` and `Connection.rollback()` protect a transaction on **a single database connection**. Yet an order placement may need to insert order details into database A and deduct inventory in database B. If A commits while B fails, calling `rollback()` on B **cannot undo** A's commit.

For systems where multiple **XA-capable** resources must join a single transaction, JDBC provides `XADataSource`, `XAConnection`, and `XAResource` to connect resources with a **transaction coordinator** (*transaction manager/coordinator*). The coordinator can use the *two-phase commit* (2PC) protocol to seek an **all-commit or all-rollback** outcome across participating resources, along with recovery mechanisms when processes fail.

This lesson belongs to the **Advanced Transactions** chapter in the JDBC module. It focuses on each API's role, how they cooperate in distributed transactions, a Java example using Jakarta Transactions (JTA), failure-case limitations, and criteria for choosing XA in a project.

## 1. From Local Transactions to Distributed Transactions

Consider an order-processing scenario:

- **Orders Database**: insert a new row into `order_reservations`.
- **Inventory Database**: decrement quantity in `inventory`.

These are two independent databases, potentially on two servers or different DBMS products.

If using two ordinary JDBC connections:

```text
Connection A (Orders)           Connection B (Inventory)
         |                                |
   INSERT order                       UPDATE stock
         |                                |
      commit()                        SQL error
         |                                |
   Order already exists               rollback()
         |                                |
         +------> DIVERGENT DATA <--------+
```

A local transaction does not automatically span two connections. Calling `setAutoCommit(false)` on both A and B **does not turn them into a shared transaction**: the two `commit()` calls remain independent, and the process can crash between the two commits.

In a **global transaction** involving multiple XA resources, the coordinator manages the list of participating resources and makes a unified commit/rollback decision. Enrolled resources must have drivers, configuration, and storage engines that support XA.

| Characteristic | Local JDBC transaction | Distributed XA transaction |
|---|---|---|
| Primary coordinator | Application calls `Connection.commit/rollback` | Transaction manager coordinates `XAResource`s |
| Scope | One local transaction on one connection | Multiple XA resources *enlisted* into the same global transaction |
| Completion | One local commit or rollback command | Usually has a prepare phase followed by a decision phase |
| On crash/process failure | DB recovers per local transaction | Requires coordinator transaction log and per-resource recovery |
| Overhead | Usually simpler with less coordination | Extra round trips, locks held longer, recovery and timeout management |

**XA is not synonymous with "multi-database" transactions in every situation.** Only resources that genuinely support the XA protocol and are properly registered with the transaction manager participate. Emails, payment HTTP APIs, or files written directly do not become XA resources just because the application runs inside a global transaction.

## 2. Four Core Components and Their Distinct Responsibilities

### 2.1. `XADataSource`: Factory Creating XA-Capable Connections

`javax.sql.XADataSource` is a driver-provided JDBC interface used to create `XAConnection` instances. It is not the transaction manager itself, does not synchronize commits across multiple databases by itself, and is not the regular `DataSource` type business code should normally access directly.

Characteristic methods:

```java
public interface XADataSource extends javax.sql.CommonDataSource {
    XAConnection getXAConnection() throws java.sql.SQLException;
    XAConnection getXAConnection(String user, String password)
            throws java.sql.SQLException;
}
```

*This is an excerpt of key methods to explain the API, not a verbatim copy of the full interface definition.*

In practice, each database provides its own `XADataSource` implementation class. Configuration typically includes URL, host, database, credentials, timeouts, compatible driver, and XA options. Class names and properties are vendor-specific, so there is no single universal implementation class across all DBMSs.

### 2.2. `XAConnection`: Database Connection Paired with an XA Resource

`javax.sql.XAConnection` represents a physical connection capable of joining XA transactions. From it, infrastructure obtains two functionally distinct objects:

- `getConnection()`: obtains a **logical JDBC `Connection`** for the application to execute SQL via `PreparedStatement`/`ResultSet`.
- `getXAResource()`: obtains an **`XAResource`** so the transaction manager can control the transaction branch via the XA protocol.

```java
import javax.sql.XAConnection;
import javax.sql.XADataSource;
import javax.transaction.xa.XAResource;
import java.sql.Connection;

// xaDataSource has been configured for the specific driver/DBMS.
XAConnection xaConnection = xaDataSource.getXAConnection();

XAResource participant = xaConnection.getXAResource();
Connection jdbcConnection = xaConnection.getConnection();
```

This snippet only illustrates the relationship among the APIs. It **does not start a global transaction**, does not enlist `participant`, does not manage pooling, and has no recovery mechanism; therefore, do not use these lines alone in place of a transaction manager.

Normally, the pool or application server owns the physical `XAConnection`, handles resource creation/closing, and exposes a `DataSource` integrated with the transaction manager to the application. The application uses the logical `Connection` and closes the handle per pool conventions, never directly closing the physical connection managed by the pool.

### 2.3. `XAResource`: Control Endpoint for an XA-Participating Resource

`javax.transaction.xa.XAResource` is the interface exposed by the driver to the coordinator. Notable methods:

| API | Meaning in the XA protocol |
|---|---|
| `start(Xid, flags)` | Starts or associates a transaction branch with the resource |
| `end(Xid, flags)` | Ends the current association of a branch; not yet a commit |
| `prepare(Xid)` | Asks the resource to prepare to commit; returns `XA_OK` or `XA_RDONLY`, or throws an error |
| `commit(Xid, false)` | Commits a branch already prepared in 2PC |
| `commit(Xid, true)` | Commits using one-phase optimization when valid, decided by the coordinator |
| `rollback(Xid)` | Requests rolling back a transaction branch |
| `recover(flags)` | Lists branches currently in a state needing recovery per XA protocol |
| `forget(Xid)` | Forgets a branch with a *heuristic* outcome when protocol/policy permits |
| `isSameRM(other)` | Helps determine if two XAResources point to the same resource manager |

`XAResource` resides in Java's `javax.transaction.xa` namespace. That remains the package name even when using JTA APIs under `jakarta.transaction`.

The `Xid` (*transaction identifier*) parameter identifies a global transaction branch, comprising a format ID, **global transaction ID**, and **branch qualifier**. The transaction manager must generate and manage these IDs to identify branches accurately on each resource manager; do not concatenate business ID strings yourself and treat them as a valid `Xid`.

### 2.4. Transaction Manager: Decision-Making and Recovery Hub

The coordinator is responsible for:

1. **Starting** global transactions and providing execution thread context.
2. **Enlisting** participating XA resources; coordinating branch states via `XAResource`.
3. **Tracking outcomes** of each resource; handling rollback-only flags, errors, timeouts, and resource disconnects.
4. **Orchestrating 2PC**, deciding global commit/rollback.
5. **Persisting decision logs needed for recovery** and resolving unfinished branches after crashes.
6. **Completing/cleaning up** transaction and connection states per runtime environment rules.

In Java systems, the transaction manager is usually part of a Jakarta EE application server or a transaction management library embedded in the application. The **Jakarta Transactions** API (formerly **JTA**) provides application-level declaration or control of transaction boundaries, while JDBC XA provides the interface to communicate with database resources.

Note the distinction: **`UserTransaction` is the API the application calls to begin/end a transaction; it does not replace all internal duties of the transaction manager.**

## 3. Layer Relationships in an Application

```mermaid
flowchart TD
    A["Business Code / Service"] -->|"begin, commit, or rollback"| T["JTA UserTransaction / Transaction manager"]
    A -->|"getConnection, PreparedStatement"| D1["XA-configured DataSource: Orders"]
    A -->|"getConnection, PreparedStatement"| D2["XA-configured DataSource: Inventory"]
    D1 --> X1["XADataSource (Orders driver)"]
    D2 --> X2["XADataSource (Inventory driver)"]
    X1 --> C1["XAConnection Orders"]
    X2 --> C2["XAConnection Inventory"]
    C1 -->|"Logical Connection"| DB1[("DB Orders")]
    C2 -->|"Logical Connection"| DB2[("DB Inventory")]
    C1 --> R1["XAResource Orders"]
    C2 --> R2["XAResource Inventory"]
    T -->|"start / end / prepare / commit / rollback"| R1
    T -->|"start / end / prepare / commit / rollback"| R2
```

The diagram shows logical roles, not the exact network command sequence of every driver/pool. In business code, we commonly see `DataSource.getConnection()` and `UserTransaction.begin()/commit()/rollback()`; calls like `XAResource.prepare(...)` and `XAResource.recover(...)` are delegated to the transaction manager.

An important design principle: **never manually call `Connection.commit()` or `rollback()` on a connection participating in a JTA-managed global transaction**. Commit/rollback boundaries belong to the transaction manager; depending on the driver/environment, local commit calls may be prohibited or break the coordination model.

## 4. How Do the Two Phases of 2PC Work?

*Two-phase commit* is the classic protocol for coordinating outcomes across multiple transactional resources.

### Phase 0: Participation and SQL Execution

The application starts a global transaction. Upon obtaining two connections from two XA-configured DataSources, the transaction manager enlists the corresponding XAResources. SQL updates in Orders and Inventory run in branches of the same global transaction.

During orchestration, the transaction manager uses `start(xid, ...)` and `end(xid, ...)` with appropriate status flags (`TMNOFLAGS`, `TMSUCCESS`, etc.). `end` only terminates the branch's current participation; it is **not synonymous** with the branch being committed.

### Phase 1: Prepare — Asking "Are You Ready to Commit?"

The coordinator asks each branch with data modifications to prepare for commit:

```text
Transaction Manager                    Orders             Inventory
         |                                |                    |
         |---------- prepare(Xid A) ----->|                    |
         |<--------- XA_OK ---------------|                    |
         |---------- prepare(Xid B) ------------------------->  |
         |<------------------------- XA_OK ------------------- |
         |                                |                    |
              Both agree: COMMIT decision can be made
```

When returning `XA_OK`, a resource manager confirms it has prepared under the XA contract so it can complete either a commit or rollback decision in the next phase, even if recovery is required. Changes have not yet become committed transactions to other applications under the DB's isolation mechanism. A prepared branch may hold locks/resources and must be resolved by the coordinator.

A resource with no changes to commit may return `XA_RDONLY`, indicating no commit step is needed for that branch. If any resource refuses to prepare, rolls back, or throws an error, the coordinator attempts to roll back the related branches per protocol.

### Phase 2: Global Decision

If all writing branches prepare successfully, the coordinator **writes the necessary decision to a durable log before sending the commit decision** per its recovery mechanism, then calls `commit(xid, false)` on prepared branches. If committing is impossible, the coordinator instructs appropriate branches to roll back.

```text
Both prepared
        |
Coordinator logs COMMIT decision for recovery
        |
        +-- commit(Xid A, false) --> Orders
        |
        +-- commit(Xid B, false) --> Inventory
        |
        +-- Once branches complete: global transaction ends
```

Depending on resource count and optimization capability, a transaction manager may use **one-phase commit** (`commit(xid, true)`) when valid—such as when a global transaction involves only a single eligible resource. "Using XA" does not guarantee every actual transaction executes two full phases.

### What If the Coordinator Crashes Between Phases?

Suppose both databases returned `XA_OK`, and then the coordinator crashes before the Inventory branch receives its decision. A prepared branch can enter an **in-doubt** state: the database retains transaction state awaiting a final decision.

When the coordinator restarts, it must:

- Read its durably stored transaction log.
- Identify branches without a final outcome and query resources through recovery mechanisms, including `XAResource.recover(...)`.
- Replay the appropriate commit/rollback decision; handle unreachable networks, timeouts, and errors via retry/recovery mechanisms.

**Do not manually commit or roll back in-doubt transactions in the database** without reconciling against the coordinator's log. An uninformed manual action can yield inconsistent outcomes across resources.

2PC strives to ensure protocol atomicity, yet it does not make the whole system "never fail." The coordinator can block when a prepared resource is unavailable; the protocol introduces state-logging overhead and *heuristic* outcomes requiring handling.

## 5. Java Example: Ordering and Reserving Stock with JTA

Suppose the application runs in a **Jakarta EE environment with a transaction manager** and two data sources configured as **XA-aware DataSources**:

- `jdbc/OrdersXa` connects to the Orders database;
- `jdbc/InventoryXa` connects to the Inventory database.

Each DataSource uses its driver's `XADataSource` implementation under the hood and integrates with the transaction manager/pool. JNDI names and provider configuration vary by application server.

Illustrative tables (created in two separate databases):

**Orders Database**

```sql
CREATE TABLE order_reservations (
    order_id BIGINT PRIMARY KEY,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL,
    status VARCHAR(30) NOT NULL
);
```

**Inventory Database**

```sql
CREATE TABLE inventory (
    sku VARCHAR(80) PRIMARY KEY,
    available INTEGER NOT NULL
);
```

Example service using `UserTransaction` from **Jakarta Transactions**. `javax.sql.DataSource` and JDBC APIs remain in Java SE packages, while modern Jakarta EE `UserTransaction` resides in `jakarta.transaction`:

```java
import jakarta.annotation.Resource;
import jakarta.transaction.UserTransaction;

import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public class XaReservationService {
    @Resource
    private UserTransaction transaction;

    @Resource(lookup = "java:comp/env/jdbc/OrdersXa")
    private DataSource ordersDataSource;

    @Resource(lookup = "java:comp/env/jdbc/InventoryXa")
    private DataSource inventoryDataSource;

    public void reserve(long orderId, String sku, int quantity)
            throws Exception {

        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order data");
        }

        transaction.begin();
        boolean commitAttempted = false;

        try {
            // Both DataSources must have proper XA/JTA configuration at runtime.
            try (Connection orders = ordersDataSource.getConnection();
                 Connection stock = inventoryDataSource.getConnection()) {

                insertReservation(orders, orderId, sku, quantity);
                int updated = decrementStock(stock, sku, quantity);

                if (updated != 1) {
                    throw new SQLException("SKU missing or out of stock");
                }
            }

            // Transaction manager coordinates the enlisted XAResources.
            commitAttempted = true;
            transaction.commit();

        } catch (Exception | Error failure) {
            if (!commitAttempted) {
                try {
                    transaction.rollback();
                } catch (Exception rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
            }
            // If commit was attempted and failed, outcome may be unknown;
            // leave reconciliation/recovery to the transaction manager.
            throw failure;
        }
    }

    private static void insertReservation(
            Connection connection, long orderId, String sku, int quantity)
            throws SQLException {

        String sql = "INSERT INTO order_reservations " +
                "(order_id, sku, quantity, status) VALUES (?, ?, ?, ?)";

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, orderId);
            ps.setString(2, sku);
            ps.setInt(3, quantity);
            ps.setString(4, "RESERVED");

            if (ps.executeUpdate() != 1) {
                throw new SQLException("Could not write order");
            }
        }
    }

    private static int decrementStock(
            Connection connection, String sku, int quantity)
            throws SQLException {

        String sql = "UPDATE inventory " +
                "SET available = available - ? " +
                "WHERE sku = ? AND available >= ?";

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setInt(1, quantity);
            ps.setString(2, sku);
            ps.setInt(3, quantity);
            return ps.executeUpdate();
        }
    }
}
```

**Conditions for the example to work properly:** both DataSources must be managed and automatically enlisted into the same JTA transaction, the driver/DB must support XA, and database accounts/permissions must be configured accordingly. Merely declaring two ordinary `DataSource`s and calling `UserTransaction.begin()` is **not enough** to achieve XA coordination.

In an application server using **container-managed transactions (CMT)**, the standard approach is letting the container open/close transactions via annotations like `@Transactional` or the environment's transaction mechanism rather than calling `UserTransaction` manually. Do not arbitrarily mix container-managed and manually managed transactions. The example above demonstrates **bean/application-managed transactions** authorized to use `UserTransaction`; exact support depends on the container.

### Why Are Neither `XAConnection` Nor `XAResource` in the Service?

In the standard model, the pool and transaction manager handle obtaining `XAConnection`, accessing `XAResource`, and coordinating branches. Business code only needs to:

1. Start the global transaction boundary.
2. Acquire a JDBC `Connection` from each **managed XA DataSource** and run parameterized SQL.
3. Throw an error if a business step fails so the transaction manager rolls back.
4. Call global commit once all conditions are satisfied.

The code never calls `orders.commit()`, `stock.rollback()`, or `setAutoCommit(false)` on individual connections because their transactions are orchestrated by JTA.

### Handling Commit Errors

When `transaction.commit()` fails due to network loss or infrastructure issues, it can leave an **unknown state from the application's perspective**. Do not immediately resend the same order request without verifying status.

In the example, the `commitAttempted` flag avoids assuming you can call rollback as before a failed commit. The transaction manager may already have finished or be recovering branches. Real systems need a unique business identifier like `orderId`, reconciliation, and retry/idempotency policies, plus monitoring coordinator logs and states.

## 6. When Does the Coordinator Call `XAResource`?

Applications rarely invoke these methods directly. The table below explains the logical flow beneath a global transaction:

| Phase | Transaction manager | Resource / driver |
|---|---|---|
| Begin | Creates transaction context and global ID | No SQL changes required yet |
| Enlist | Attaches resource to transaction; may call `start(xid, TMNOFLAGS)` or other flags | Driver associates branch with JDBC operations |
| Execute | Tracks branches and timeouts | `PreparedStatement` executes SQL on DB |
| Delist | May call `end(xid, TMSUCCESS)` or suitable flag | Branch finishes current work association, not yet committed |
| Prepare | Calls `prepare(xid)` for branches needing preparation | Returns `XA_OK`, `XA_RDONLY`, or error |
| Finish | Calls `commit(xid, false)` or `rollback(xid)` | DB applies outcome per protocol |
| Recovery | Reads log, calls `recover(...)`, resolves hanging branches | DB supplies list of branches needing resolution |

Not every path has a strict one-to-one `start` and `end` call. Using `TMJOIN`, `TMRESUME`, `TMSUSPEND`, one-phase optimizations, and support limits is coordinated between the transaction manager and driver. Business code must not guess or hardcode a default flag sequence for every situation.

A homegrown 2PC implementation with just a few `prepare`/`commit` calls typically **lacks durable logging, recovery, resource manager identification, and heuristic error handling**. That is why production environments should use a full-featured transaction manager.

## 7. Special Errors and States in XA

### 7.1. Failure Before Prepare

If an SQL statement fails, or stock is insufficient and the service requests rollback before the prepare phase, the coordinator can normally instruct each uncommitted resource to undo its transaction. This resembles normal rollback, except it spans multiple jointly managed branches.

### 7.2. Failure During Prepare

If a resource cannot prepare, the coordinator decides to abort/roll back related branches per protocol. Resources that already prepared may need a rollback decision sent to release them.

### 7.3. Lost Connection After Commit Decision

The coordinator may have logged a **commit** decision yet failed to deliver the decision to one resource. The branch can remain in a **prepared/in-doubt** state. Recovery must rely on the logged decision and coordinate releasing that branch. Data on some branches may become visible as committed before other branches finish, even though the global decision becomes consistent once recovery completes.

### 7.4. Heuristic Outcome

In exceptional cases, a resource manager or operator may unilaterally resolve a branch differently from the global decision. The system can encounter **heuristic commit, rollback, mixed, or hazard** outcomes. `XAException` defines error codes for the corresponding XA categories; the transaction manager and Jakarta Transactions provide mechanisms to report these states.

With a heuristic mixed outcome, one cannot promise "XA always keeps both databases identical in all situations." You must investigate, reconcile data, and potentially run compensating business operations. `XAResource.forget(xid)` is not a data-repair tool; it clears heuristic state according to protocol and administrative procedures.

### 7.5. Timeouts and Deadlocks

Global transaction timeout is not identical to JDBC query timeout or TCP timeout. An SQL statement may be waiting on a lock while the transaction manager has already decided to roll back due to timeout. Configure and test transaction timeouts, lock timeouts, statement timeouts, pool timeouts, and recovery expectations together.

XA does not replace transaction isolation levels, does not solve every race condition, and does not make an inventory update accurate if the SQL or business predicate is flawed.

## 8. Infrastructure and Operational Conditions to Verify

| Area | Questions to answer |
|---|---|
| **Driver** | Does the driver implement `XADataSource` for the version in use? Are there XA limits on certain queries/DDL/batches? |
| **Database** | Does the database/storage engine support prepared/global transactions? Are there parameters, permissions, quotas, or limits on holding transactions awaiting decision? |
| **Transaction manager** | Does it have durable recovery logs, coordinator identification config, and the ability to reconnect to resources after restart? |
| **Connection pool** | Does the pool genuinely support XA and enlist transactions properly? Does it reset/manage connections after errors? |
| **Resource identifiers** | Are data sources configured with stable resource names for recovery across deploys/restarts? |
| **Timeouts** | Are global timeout, JDBC timeout, DB lock timeout, and recovery intervals configured compatibly? |
| **Monitoring** | Are prepared/in-doubt branches, recovery errors, heuristic outcomes, and lock-holding connections monitored? |
| **Testing** | Have coordinator/DB crashes, network drops, and restarts during prepare/commit been tested? |

Each DBMS configures differently. For example, PostgreSQL requires reviewing **prepared transactions** support and settings such as `max_prepared_transactions` when using prepared transactions under that mechanism; other systems have their own XA mechanisms and privileges. Never assume a JDBC driver automatically grants all infrastructure capabilities merely by using `XADataSource`.

In pooled environments, each database may be declared as a separate *XA data source* so the transaction manager knows how to initialize resources and store recovery metadata. Changing resource identifier names while in-doubt transactions exist can hinder recovery if the manager can no longer map old branches.

## 9. Costs and Architectural Limits of XA

XA is valuable when strong consistency is required across a small set of XA-capable resources, yet it is not the default solution for every multi-system business operation.

**Significant costs:**

- **Extra round trips and logging:** prepare and decision phases require communication across multiple resources.
- **Held locks and resources:** prepared branches can hold locks until a decision arrives, impacting throughput and latency.
- **Outage blocking risk:** if the coordinator or a resource is unavailable, branches may remain in states awaiting recovery.
- **Operational complexity:** requires aligning driver versions, DB privileges, pool settings, recovery, monitoring, and rare failure handling.
- **Does not protect non-XA side effects:** sending email, calling REST APIs, many caches, or file operations do not automatically join 2PC.

Therefore, choose a strategy based on system requirements and capabilities:

| Situation | Usually appropriate approach |
|---|---|
| Multiple SQL statements on **one** database/connection | Local JDBC transaction with `setAutoCommit(false)`, `commit`/`rollback` |
| Two XA-capable databases needing joint commit/rollback, with transaction manager and recovery operations | Global XA/JTA transaction |
| One database and one non-XA HTTP API/email | Transactional outbox, asynchronous processing, or compensation workflow |
| Chain of independent services where eventual consistency is acceptable | Saga with clear compensating steps |
| Simply needing to run queries faster | Batching, indexes, SQL/pool tuning; XA does not improve performance |

For example, for "record order and send confirmation email," using a **transactional outbox** in the same DB as the order is usually far better than trying to force SMTP into an XA transaction: the local transaction writes both the order and an outbox row, and after commit a worker sends the email with retry/idempotency handling. Conversely, if two relational databases support XA and the organization accepts coordination overhead for joint commits, XA is a well-founded choice.

## 10. Common Misconceptions

| Misconception | What to remember |
|---|---|
| Having two `Connection`s and calling `setAutoCommit(false)` on both creates a distributed transaction | They remain two independent transactions without a coordinator/XA |
| `XADataSource` coordinates 2PC itself | It only creates `XAConnection`s; the coordinator manages `XAResource`s |
| Business code must call `getXAResource()` and `prepare()` | Normally the pool/transaction manager does that |
| `XAConnection` and `Connection` are the exact same thing | `XAConnection` provides the XA resource and creates a logical JDBC `Connection` |
| Calling `end(xid, TMSUCCESS)` means the branch committed | `end` only ends association; commit decision happens later |
| Using XA means every operation in the service rolls back | Only properly enlisted, XA-capable resources fall within the transaction scope |
| You can call `Connection.commit()` inside a JTA transaction to "lock in early" | Let the transaction manager decide the global transaction |
| 2PC guarantees no branch will ever be in-doubt | Failures can leave prepared branches awaiting recovery |
| A `commit()` error means the database definitely rolled back | Outcome may be unknown; let the manager recover and reconcile |
| XA completely replaces isolation, retries, and idempotency | Those remain separate concerns requiring design and testing |

## 11. Practice Exercises and Verification

You can practice in a test environment configured with **two XA data sources** and a transaction manager, without writing a manual coordinator.

### Exercise 1: Identify Roles

In the Orders/Inventory architecture, identify who creates XA connections, who issues SQL statements, who calls `prepare`, who stores recovery logs, and who decides rollback when stock is insufficient. Expected answer: drivers implement `XADataSource`/`XAConnection`/`XAResource`; the application issues SQL; the transaction manager enlists/coordinates and maintains recovery.

### Exercise 2: Pre-Commit Success and Failure

1. Seed sufficient stock and call `reserve`; after commit, Orders contains the order and Inventory decreases by the exact quantity.
2. Use a non-existent SKU or quantity exceeding stock; query both DBs after the transaction ends to verify no order was kept and stock was not reduced.
3. Trigger an `INSERT` duplicate-key error; verify no inventory update from the failed request committed.

### Exercise 3: Transaction Recovery

In a test environment dedicated to process disruption, simulate killing a resource or the coordinator during the prepare/commit phase per the transaction manager's instructions. Record the coordinator logs, in-doubt transaction states in the databases, and outcomes after recovery. **Do not arbitrarily resolve prepared transactions by hand** without checking logs.

### Exercise 4: Identifying XA Boundaries

Add an HTTP email call to the order service. Explain why JTA rollback across two databases cannot recall the sent email, then propose a transactional outbox or compensating step design.

### Exercise 5: Reading Logs and Reconciling

When observing a commit error due to lost connection, clearly distinguish three outcome classes:

- **Definitely rolled back** per confirmation from the transaction manager.
- **Definitely committed** after recovery completes.
- **Unknown outcome** or heuristic mismatch, requiring log inspection, resource state checks, and business audit trails.

Never automatically retry a side-effectful order operation until duplicate handling has been designed.

## Key Takeaways

- **`XADataSource`:** JDBC mechanism for drivers to create connections capable of joining XA transactions.
- **`XAConnection`:** supplies a logical JDBC `Connection` and the resource's `XAResource`.
- **`XAResource`:** protocol interface for the transaction manager to manage branches via `Xid`, prepare, commit, rollback, and recover.
- **Transaction manager/JTA:** creates global transaction boundaries, enlists resources, orchestrates 2PC, and recovers on failure.
- **2PC:** the prepare phase checks readiness to complete; the commit/rollback decision phase relies on durable logs and recovery; timeouts, in-doubt states, and heuristic outcomes still exist.
- **Architectural choice:** use local JDBC transactions for one resource; choose XA only when consistency requirements, driver/DB support, and operational capability align.

Understanding the responsibilities of these three APIs and the coordinator helps JDBC developers avoid committing out of scope, pinpoint where failures must be handled, and design multi-database transactions with realistic guarantees the system can uphold.
