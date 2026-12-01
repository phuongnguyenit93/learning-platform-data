# Durability: What a COMMIT Confirmation Really Means

Among the four **ACID** properties of a database transaction, **Durability** answers a very specific question: **After the DBMS reports that a transaction has successfully COMMITted, which failures is the outcome preserved against?**

Suppose a transaction has recorded a money transfer, placed an order, or deducted inventory. The application receives a successful COMMIT result and replies to the user that the operation is complete. If the database server suddenly loses power right afterward, the confirmed data must be recoverable according to the system's durability guarantees. If changes were only stored in RAM without a protection mechanism, that confirmation would not be trustworthy.

The core point is that **COMMIT is both the logical boundary of a transaction and a confirmation under the durability contract actually provided by the DBMS and its deployment configuration**. Durability does not mean data can never be lost in any catastrophe; it must be understood within the scope of the failure model and configured guarantees.

## 1. What Does COMMIT Confirm?

A transaction may execute multiple SQL statements before finishing:

~~~sql
-- Illustrative SQL; transaction start syntax varies by DBMS.
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE account_id = 101;

UPDATE accounts
SET balance = balance + 100
WHERE account_id = 202;

COMMIT;
~~~

When COMMIT **succeeds**, the DBMS confirms the transaction boundary: the transaction's valid changes are accepted as a committed outcome. Those changes are no longer undecided work that the application can abort via a ROLLBACK of that already-ended transaction.

There are two perspectives to separate clearly:

- **Logical perspective:** Updates belonging to the transaction are confirmed according to atomicity rules. The committed transaction becomes part of the data history accepted by the DBMS.
- **Recovery perspective:** The DBMS must retain enough durable information to recover the confirmed outcome if a failure within the guaranteed scope occurs immediately after COMMIT.

In common implementations using a **write-ahead log (WAL)** or **redo log**, the DBMS generally does not need to immediately flush every modified data page to table files before replying to COMMIT. The essential condition is that the **required recovery information** has reached the durable storage level required by the commit mode.

### Distinguishing from an SQL Statement That Executed Successfully

An UPDATE statement returning "1 row affected" only indicates that the statement affected one row as reported by the DBMS. If it is inside an uncommitted transaction, the change can still be rolled back.

~~~text
BEGIN
  |
  +-- UPDATE A succeeds    --> change resides within the transaction
  |
  +-- UPDATE B succeeds    --> still not a committed outcome
  |
  +-- COMMIT succeeds      --> outcome confirmed per DBMS guarantees
~~~

When JDBC uses **auto-commit** mode, completing a single statement execution can simultaneously trigger an automatic commit. Therefore, you must not conclude "commit() was not called so no commit occurred" without knowing the connection configuration and driver behavior.

## 2. Why Can COMMIT Be Durable Before Data Pages Are Written to Disk?

DBMSs routinely use buffer memory to accelerate reads and writes. After an UPDATE, the in-memory copy of a data page may have changed, while the corresponding page on the storage device has not yet been written.

If the DBMS had to flush every data page of every table and index to the storage device on every COMMIT, the per-transaction cost would be very high. Write-ahead logging solves this by recording enough information to recover the changes.

A conceptual timeline:

~~~mermaid
sequenceDiagram
    participant App as Application
    participant DB as DBMS
    participant Log as WAL/Redo log
    participant Data as Data pages

    App->>DB: UPDATE in transaction
    DB->>DB: Update state in memory
    DB->>Log: Write change/commit records
    App->>DB: COMMIT
    DB->>Log: Ensure log reaches required durability level
    Log-->>DB: Complete per configuration
    DB-->>App: COMMIT succeeds
    DB-->>Data: Flush data pages later
~~~

This is the conceptual diagram of **synchronous commit mode with log storage**. The detailed sequence can differ across PostgreSQL, MySQL/InnoDB, Oracle, SQL Server, and other systems. In some configurations that trade durability for performance, the DBMS may confirm the transaction before the log is actually synced to durable storage.

### Three Types of State That Are Easily Confused

| Component | What Does It Hold? | What Happens on Power Loss? |
| --- | --- | --- |
| **In-memory data pages** | Copies of data pages currently being updated | Volatile memory loss can lose unprotected contents |
| **Durably stored WAL/redo records** | Information to recover committed changes | Can be replayed by the DBMS during recovery |
| **Data pages written to table files** | Data image stored in physical DB structures | May not yet contain all latest updates; DBMS uses the log to bring state to consistency |

**Durability does not require all data pages to be written at the exact moment COMMIT returns.** What is required is that data and recovery information satisfy the DBMS's storage contract.

### Why Must the Log Be Written *First*?

If a data page is written to disk while the corresponding recovery information is not yet safe, a crash midway can leave data inconsistent or make it difficult to determine a transaction's state. The write-ahead principle requires the necessary log records to be written in the proper order before the corresponding data pages are durably written.

Upon restart after a crash, the system can use the log to **redo** changes that were committed but not yet fully reflected in the data files, while handling uncommitted changes according to the DBMS's recovery algorithm. Different DBMSs have different undo/redo and recovery architectures; not all use the exact same algorithm.

## 3. What Happens If a Crash Occurs at Each Point in Time?

Consider a transaction creating an order with code \`ORD-2401\`:

~~~text
T0  BEGIN
T1  INSERT order into transaction state
T2  DBMS writes/prepares log records
T3  DBMS reaches durable COMMIT boundary per configuration
T4  DBMS sends COMMIT success response
T5  Application receives response
T6  Data pages may be flushed to table files afterward
~~~

These milestones are a conceptual diagram, not a fixed execution schedule for every DBMS.

| Crash Point | State from Application's Perspective | Conclusion That Can Be Drawn |
| --- | --- | --- |
| **Before durable COMMIT** | Application has not received success confirmation | Transaction may not be recovered as a committed transaction; actual state must be checked |
| **After DBMS durably committed, before application receives response** | Application sees a timeout or lost connection | **Outcome is unknown on the application side**: the transaction may have committed even though the client saw an error |
| **After application receives COMMIT success** | Application knows the DBMS confirmed | Within the durability guarantee and actual configuration, committed results must survive covered crashes |
| **After COMMIT, before table pages are flushed** | COMMIT succeeded | Unflushed table pages alone do not lose the outcome if required logs remain durable and recovery succeeds |

### The Most Dangerous Case: COMMIT Succeeded, Yet the Response Was Lost

Suppose:

1. Client sends COMMIT.
2. DBMS records the transaction as successful.
3. Network drops before the response packet reaches the client.
4. JDBC driver throws \`SQLException\` or reports a timeout.

The client **cannot infer that the transaction rolled back** merely from an error on calling commit(). If the client resends the entire "transfer another 100" request without a mechanism to recognize the previous operation, the user may be charged twice.

This is why two questions must be separated:

- **Did the DBMS commit?** Actual state in the storage system.
- **Did the application receive confirmation?** Client's knowledge state.

These two events are not always simultaneous or equally observable.

## 4. COMMIT Does Not Mean "Every Replica Already Has the Data"

In a multi-node database deployment, a primary may confirm COMMIT while replicas receive changes asynchronously.

~~~mermaid
flowchart LR
    App["Application"] --> P["Primary"]
    P -->|COMMIT succeeds| App
    P -.->|Asynchronous replication| R["Replica"]
    R --> Read["Read query on replica"]
~~~

If a replica is lagging, a query on the replica immediately after COMMIT may not yet see the newly created order. That **does not necessarily mean the transaction was not committed on the primary**.

However, asynchronous replication introduces another risk: if the primary dies permanently before the replica receives the latest transactions and the old replica is promoted to the new primary, **data already confirmed by the primary can be lost**. The durability contract of the entire cluster therefore depends on replication, failover, and commit configuration policies.

| Mechanism | How Far Does COMMIT Typically Wait? | Questions to Determine |
| --- | --- | --- |
| **Single machine, synchronous durable log** | Recovery information reaches configured durable storage level | Are storage devices, fsync, caches, and recovery properly guaranteed? |
| **Asynchronous replica** | Primary commits without necessarily waiting for replica receipt | Lag, failover node selection, and risk of losing latest commits |
| **Synchronous replica** | Waits for one or more acknowledgments from replica(s) per configuration | Did the replica only "receive," "write," or "durably flush"? |
| **Quorum/consensus-based commit** | Waits for majority or quorum condition per protocol | Failure model, quorum condition, and behavior under network partition |

The label "synchronous replication" alone is not enough to conclude every replica is durable. You must know the **specific ACK condition**, such as received log over the network, written to buffer memory, flushed to durable storage, or applied for queries.

Similarly, **a successful COMMIT does not guarantee every subsequent read will see the data**, if the application reads from a lagging replica or the system uses a different read consistency model.

## 5. Storage Configuration Determines How Trustworthy Confirmation Is

A DBMS interacts with memory buffers, the operating system, the filesystem, and storage hardware. These layers do not share the exact same definition of "written":

~~~text
Application calls COMMIT
        |
DBMS creates WAL / redo records
        |
DBMS buffers and OS buffers
        |
Write sync (fsync/fdatasync or equivalent)
        |
Storage device / controller
        |
ACK per system policy
~~~

**Writing data into the OS page cache** does not necessarily mean durable writes to the physical device. Likewise, a device with an unprotected write cache without power-loss protection may fail to behave as the application expects if the storage stack reports completion prematurely or ignores flush commands.

DBMSs and platforms offer multiple options to trade off performance against durability. Examples of configuration decision groups to pay attention to:

- **PostgreSQL:** WAL sync policy and \`synchronous_commit\` affect when the client receives confirmation; in reduced-sync modes, a transaction reported as successful can be lost in a specific crash scenario.
- **MySQL/InnoDB:** Redo log flush policies such as \`innodb_flush_log_at_trx_commit\` affect the durable persistence boundary. The binlog also has its own sync settings, important when evaluating replication and recovery.
- **Other DBMSs:** All have corresponding mechanisms and settings, though names, behaviors, and recovery models differ.

Do not compare systems based solely on parameter names. Cross-check the documentation for your exact version, actual operating mode, hardware, and recovery tests. In particular, **asynchronous COMMIT** modes can reduce wait latency but change exactly what a success confirmation guarantees.

### Why Is Group Commit Useful?

Many small transactions may each need a log sync, an operation with significant cost. **Group commit** allows the DBMS to batch log records from multiple transactions to perform one or a few shared log syncs:

~~~text
T1 --\
T2 ---+--> Batch WAL write/flush --> ACK eligible transactions
T3 --/
~~~

Durability can still be preserved if the DBMS only confirms transactions that have met the configured commit condition. Group commit is a throughput optimization; it does not automatically imply relaxing the durability contract.

## 6. Business Example: Confirming an Order

Suppose an e-commerce system needs to both deduct inventory and create an order. With all data residing in one transactional DB, both operations can be grouped into a single transaction:

~~~sql
-- Illustrative SQL for DBMSs supporting this boundary syntax.
BEGIN;

UPDATE inventory
SET quantity = quantity - 1
WHERE sku = 'BOOK-01'
  AND quantity >= 1;

-- The application must verify the UPDATE row count: must be exactly 1.
INSERT INTO orders (order_id, sku, status)
VALUES ('ORD-2401', 'BOOK-01', 'CONFIRMED');

COMMIT;
~~~

A unique constraint on \`orders.order_id\` and an updated-row-count check are required. If stock is depleted or order creation fails, the application must roll back so the two changes are not separated. Once COMMIT succeeds, the DBMS confirms **the entire set of changes belonging to the transaction** according to the system's mechanism.

### When Should the Application Reply to the User?

In operations requiring durably saved outcomes, the application typically replies "order recorded" **only after receiving a successful COMMIT confirmation**. Returning HTTP 200 immediately after INSERT but before COMMIT risks telling the user the operation succeeded while the transaction ultimately rolls back.

Even so, a failed HTTP response **does not prove** the DB transaction failed: the application might crash after committing but before sending the HTTP response. Thus, the API should provide a way to look up outcomes using a stable operation ID.

### JDBC Illustration of COMMIT Scope

~~~java
// Illustrative example; dataSource and orderId are already provided.
// Assume the orders table has a UNIQUE/PRIMARY KEY on order_id.
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    boolean commitAttempted = false;

    try (PreparedStatement insert = connection.prepareStatement(
            "INSERT INTO orders (order_id, status) VALUES (?, ?)")) {
        insert.setString(1, orderId);
        insert.setString(2, "CONFIRMED");

        if (insert.executeUpdate() != 1) {
            throw new SQLException("Failed to create order");
        }

        commitAttempted = true;
        connection.commit(); // Only upon normal return does the client have confirmation.
    } catch (SQLException error) {
        if (!commitAttempted) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                error.addSuppressed(rollbackError);
            }
        }
        // If commit() was called and threw an error, the state may be undetermined.
        throw error;
    }
}
~~~

This example focuses solely on the commit boundary of an INSERT operation. In a real application, you must fully implement business checks, connection/pool state management, and error handling. Specifically:

- \`executeUpdate() == 1\` **does not prove data is durable** while the transaction is uncommitted.
- \`commit()\` returning normally is the event the client can use as **success confirmation under the JDBC/DBMS contract**.
- If \`commit()\` throws an error or the connection drops during commit, the code above **does not treat rollback as proof that the transaction did not commit**. You must reconcile business state in the DB before deciding to retry.
- Automatically returning a connection to the pool does not replace proper transaction boundary design or recovery strategies for ambiguous commit outcomes.

## 7. When You Don't Know Whether COMMIT Succeeded: Idempotency

A common distributed-system scenario:

~~~text
Client                 Application                 Database
  |                         |                         |
  |---- POST create order ->|                         |
  |                         |---- INSERT + COMMIT --->|
  |                         |<--- COMMIT succeeds ----|
  |                         X Application crashes     |
  |<---- timeout -----------|                         |
  |                         |                         |
  |---- POST retry -------->|                         |
~~~

If the second POST creates a new order again, the first transaction may have already been durable, causing the system to create duplicate orders. The solution is designing for **idempotency**: the same business request carries an immutable identifier, such as \`operation_id\`, \`payment_id\`, or \`order_id\`.

A typical strategy:

1. Client sends \`order_id = ORD-2401\` for the same order-creation intent.
2. DB has a **UNIQUE(order_id)** constraint or a transactionally protected idempotency table.
3. If the client times out, the retry keeps the same ID instead of generating a new one.
4. The application queries state from a source with appropriate consistency—typically the primary or a properly configured read—and if the record already exists and matches the request, returns the previous result.
5. If there is no evidence of the outcome yet, the application proceeds with a controlled retry workflow, relying on the unique constraint itself to prevent duplicate writes.

You should not rely solely on a SELECT returning "record not found" on a potentially lagging replica to conclude the previous COMMIT definitely failed. When a request's state is uncertain, **data constraints and a stable operation ID** are far more reliable than guessing outcomes from a timeout.

In financial systems, retry decisions must also reconcile ledgers, payment statuses, and external provider protocols. **Idempotency** handles receiving duplicate requests, but must be implemented end-to-end across the business path to avoid producing side effects twice.

## 8. Does a DB COMMIT Guarantee Email, Kafka, or HTTP API Calls Completed?

**No.** A typical relational database transaction covers only the resources participating in that transaction. For example:

~~~text
BEGIN DB transaction
   INSERT order
COMMIT DB succeeds
   Send confirmation email
   Publish event to message broker
~~~

If the application crashes right after the DB COMMIT but before publishing the event, the order exists while the email or event may never appear. Conversely, if the event is published before COMMIT, a consumer may observe the event while the DB transaction ultimately rolls back.

This is not a flaw in DB ACID; the two systems have **different transaction boundaries**. To link data writes and event publishing, a common pattern is the **transactional outbox**:

~~~text
Single DB transaction:
    +-- INSERT orders
    +-- INSERT outbox_events
    +-- COMMIT
                 |
          Worker reads outbox
                 |
          Publish event
                 |
          Mark as processed
~~~

When the DB commit succeeds, both the order and the outbox record are saved in the same transaction. The event-publishing process can retry after a crash. However, event publishing can still be duplicated if the worker crashes after sending but before marking it processed; consumers should implement appropriate deduplication.

Distributed transactions using coordination protocols like two-phase commit can provide different guarantees when all components genuinely participate, but you should never assume a regular \`connection.commit()\` automatically spans external systems outside the DB.

## 9. How Does Durability Differ from Atomicity, Consistency, and Isolation?

All four properties complement one another, yet address different concerns:

| ACID Property | Core Question | Example Related to COMMIT |
| --- | --- | --- |
| **Atomicity** | Is the transaction accepted as a whole or aborted as a whole? | Deducting inventory and creating the order must be one unit |
| **Consistency** | How are data constraints and invariants maintained? | Cannot create an order violating foreign keys or enforced constraints |
| **Isolation** | How do concurrently running transactions see and affect each other? | Two transactions contending on the same row may wait on locks or conflict |
| **Durability** | After COMMIT is confirmed, is the outcome guaranteed to survive crashes? | A crash after COMMIT does not lose the order within storage guarantees |

Some common misconceptions:

- **"A successful COMMIT cannot be rolled back."** You cannot use ROLLBACK to undo *the already-completed transaction itself*. However, a new transaction can create a **compensating entry** or update data per business rules, and data can still be validly deleted later.
- **"Durability means data is never lost."** Disasters destroying entire hardware facilities, severe hardware faults, administrative errors, or failover incidents outside the contract can still cause data loss. Backups, recovery testing, and replication remain essential.
- **"Once COMMITted, every query immediately sees the data."** Visibility also depends on isolation, active snapshots, read routing, and replica lag.
- **"The fastest COMMIT is always best."** Asynchronous write policies can increase throughput while lowering crash protection; you must choose according to acceptable data loss requirements.
- **"Driver throwing an error on commit() means the DB definitely rolled back."** The response may have been lost after the DB committed. You must verify via business data and idempotency keys.

## 10. Operations: How Much Durability Confirmation Is Enough?

Different applications have different requirements. A system handling account balances or orders needs certainty about what a confirmation means. A data warehouse might accept re-ingesting a few records after a crash in exchange for higher throughput. The difference lies in the **Recovery Point Objective (RPO)**, recoverability, and user-experience commitments.

When designing a system, explicitly define:

1. **Failures to withstand:** DB process crash, OS restart, single-machine power loss, primary node failure, entire-region outage, or storage hardware failure.
2. **Condition for COMMIT ACK:** memory buffer only, local WAL/redo sync on the primary, or waiting for replica/quorum.
3. **Failover strategy:** which replica is eligible for promotion to primary; can recently confirmed commits be lost?
4. **Read-after-write path:** are users allowed to read from a lagging replica right after creating data?
5. **Recovery and backups:** are backups, point-in-time recovery, restore drills, and protection against deletion/corruption in place?
6. **Retries on ambiguous responses:** are \`operation_id\`, unique constraints, business transaction states, and duplicate-execution safeguards implemented?

Evaluating durability requires examining the **entire storage and recovery path**, not just whether the application calls \`commit()\`. Reading DB logs, auditing flush/replication settings, and practicing restores from backups are operational activities distinct from running SQL statements successfully.

### Short Scenarios for Self-Check

**Scenario A:** UPDATE succeeds, but the application calls ROLLBACK before COMMIT. Is durability guaranteed for that UPDATE?

**No.** That UPDATE was never confirmed as the transaction's final outcome. Upon a successful rollback, the DBMS discards uncommitted changes per transactional mechanics.

**Scenario B:** COMMIT succeeds, data pages are not yet flushed, and the DB process crashes. Is data necessarily lost?

**No.** If the required WAL/redo logs are durable and recovery functions properly, the DBMS can recover the committed changes from the log.

**Scenario C:** COMMIT succeeds on the primary, yet an immediate read on a replica does not see the record. Did COMMIT fail?

**You cannot conclude that.** The replica may not have received or applied the change yet. You must check state on an appropriate read source and review replication/failover policies.

**Scenario D:** The application receives a timeout when calling commit(). Should it always retry the whole transaction with a new order ID?

**No.** The timeout may have occurred after the DBMS already committed. You must use a stable business identifier, verify state, and prevent duplicate writes.

**Scenario E:** DB COMMIT succeeds, but the application server crashes before sending the Kafka event. What is guaranteed?

**Only the outcome within the DB transaction scope**, per the DBMS durability contract. Kafka event publishing requires its own reliability design, such as an outbox with retries and deduplication.

## 11. Conclusion: What COMMIT Confirmation Means

The statement "the transaction has COMMITted successfully" means more than SQL statements running without errors. It is the **boundary where the DBMS confirms it has accepted the transaction**, while committing to retain and recover the outcome according to the configured durability policy.

In a database with properly configured durable logging, committed data can be recovered even if data pages have not yet been fully flushed to table files. Still, **when the client receives the ACK**, **hardware-level durability guarantees**, **replication/failover mechanics**, and **whether the application knows the commit outcome for sure** are four separate concerns to distinguish. Only by understanding all of these boundaries can an application accurately state how safely a business operation has been persisted.
