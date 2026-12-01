# Sequences, Auto-Increment Columns, and Why COMMIT Order Cannot Be Inferred from Generated IDs

Sequences and auto-increment/identity columns let the database allocate a unique identifier for each record without the application choosing numbers itself. They are very useful for generating primary keys, yet **the order in which IDs are allocated is not the order in which transactions COMMIT**.

One transaction can obtain ID 100 first and pause, while another transaction obtains ID 101 and COMMITs first. Only later does the first transaction COMMIT. When querying sorted by ID, record 101 may have appeared before record 100 even though ID 100 was allocated earlier.

This difference comes from number generators generally operating independently of transaction commits. Sequences guarantee safe number allocation under concurrent session contention; they do not establish a commit queue and do not record business completion order.

## 1. What Are Sequences and Auto-Increment Columns For?

A table typically needs a primary key to identify each row. An application could generate IDs itself, yet if concurrent requests pick the next number, they could collide. Databases provide number generators to coordinate this safely.

Example Order table:

~~~sql
CREATE TABLE Orders
(
    OrderId     bigint PRIMARY KEY,
    CustomerId  int NOT NULL,
    TotalAmount decimal(18, 2) NOT NULL
);
~~~

A sequence can supply values for OrderId:

~~~sql
CREATE SEQUENCE dbo.OrderSequence
    AS bigint
    START WITH 1
    INCREMENT BY 1;
~~~

On insert, the application fetches the next value:

~~~sql
INSERT INTO dbo.Orders (OrderId, CustomerId, TotalAmount)
VALUES (NEXT VALUE FOR dbo.OrderSequence, @customerId, @totalAmount);
~~~

In many DBMSs, auto-increment/identity columns combine the number generator with the column definition. The application simply omits the ID column from INSERT and the database supplies the value.

These mechanisms solve **identifier allocation** and typically have these properties:

- Multiple sessions can request numbers concurrently without application-level coordination.
- Each allocation usually produces a distinct value within the sequence's range.
- Number allocation typically does not roll back with the transaction.
- Gaps can appear.
- Numeric ordering does not represent commit order or business completion order.

ID values should be treated as technical identifiers. A unique primary key identifies a record, but does not by itself tell when the record committed, which request arrived first, or which business operation completed first.

## 2. Distinguishing Allocation Time from COMMIT Time

Consider two transactions concurrently inserting an order:

~~~text
Time increases
    |
    v

Transaction A                    Transaction B
--------------                   --------------
BEGIN
Get sequence: 100
INSERT OrderId = 100
                                 BEGIN
                                 Get sequence: 101
                                 INSERT OrderId = 101
                                 COMMIT
COMMIT

ID allocation order: 100 then 101
COMMIT order: B then A
~~~

T1/A acquires ID 100 first, but has not committed yet. T2/B acquires ID 101 later and commits first. When A commits, the database contains both rows.

A query:

~~~sql
SELECT OrderId, CustomerId, TotalAmount
FROM Orders
ORDER BY OrderId;
~~~

will display the row with ID 100 before the row with ID 101. That is ascending numeric order, not commit order.

This is not a sequence bug. The sequence performed its exact job: dispensing non-duplicate values according to its mechanism. The transaction manager handles commits and data consistency; it does not require committing in ID order.

### 2.1. Why Can Transactions Commit Out of Order?

After obtaining an ID, a transaction may still have to:

- Wait for locks held by another transaction.
- Check or update multiple tables.
- Write entries to multiple indexes.
- Wait on I/O, log flushes, or system resources.
- Execute triggers or constraints.
- Run additional application logic before committing.
- Encounter errors and retry.

Each transaction takes a different amount of time to finish. A sequence does not know which transaction will finish first, nor does it hold transactions in a queue ordered by ID.

### 2.2. Display Order Is Not Automatic Either

SQL guarantees no row return order if a SELECT lacks ORDER BY. Even when IDs generally increase, the database can return results depending on query plans, indexes, parallel execution, or storage layout.

To sort by ID, you must write:

~~~sql
SELECT OrderId, CustomerId
FROM Orders
ORDER BY OrderId;
~~~

This guarantees result ordering by OrderId. It still does not turn OrderId into a commit timestamp.

## 3. Sequences Do Not Roll Back with Transactions

A key characteristic of sequences is that allocated values are generally not returned when a transaction rolls back.

Example:

~~~sql
BEGIN TRANSACTION;

INSERT INTO Orders (OrderId, CustomerId, TotalAmount)
VALUES (NEXT VALUE FOR dbo.OrderSequence, 10, 500000);

ROLLBACK TRANSACTION;
~~~

Suppose the sequence dispensed 102. The transaction rolls back so the Order row is not saved, yet 102 remains consumed. The next allocation may receive 103.

~~~text
Sequence:
100 -> used
101 -> used
102 -> allocated to rolled-back transaction
103 -> next allocation

Actually existing rows may only hold IDs 100, 101, 103.
~~~

Gaps do not mean data was lost or a transaction commit failed abnormally. They are normal behavior for non-transactional number generators.

### 3.1. Other Causes of Gaps

Besides rollbacks, sequences/identity columns can produce gaps due to:

- An INSERT failing after the ID value was allocated.
- An INSERT rejected by a constraint or trigger.
- An upsert hitting a conflict after consuming a sequence value.
- The application fetching NEXTVAL and never using the value.
- The database or session pre-allocating a cached batch of numbers and then shutting down.
- An administrator resetting the sequence or altering its configuration.
- Delete operations removing rows whose IDs remain consumed.

Therefore, do not count IDs to infer how many transactions succeeded, how many orders were created, or how many transactions committed.

### 3.2. Why Should You Not Require Gapless IDs?

A sequence is designed to dispense numbers quickly across many concurrent transactions. If every number had to be held until the transaction commits, transactions would have to coordinate through a serialized counter. That can degrade concurrency and create a bottleneck.

In many systems, gaps do not affect correctness because an ID is just an identifier key. If business rules require gapless document numbers, design a dedicated business numbering mechanism with transactions and explicit void/cancellation rules. Do not force technical sequences to fulfill that requirement.

## 4. Caching Makes Allocation Order Even Further from a Wall Clock

To reduce synchronization overhead, many DBMSs allow caching a batch of sequence values. A session or instance can pre-allocate a range of numbers for gradual use.

Illustrative example:

~~~text
Session A cached: 1, 2, 3, 4, 5
Session B cached: 6, 7, 8, 9, 10

B uses 6 first.
A later uses 2.

Order values are emitted:
6, 2, ...

Numeric values:
2 < 6
~~~

When caching is enabled, numbers are still allocated according to the sequence's uniqueness rules, yet the moment a session consumes a value from its cached range does not necessarily follow global ascending order.

If the database shuts down abnormally, cached but unused values can be discarded. That leaves a gap upon restart.

Not every DBMS or configuration caches identically. Yet even with caching disabled, you still cannot infer COMMIT order from IDs: a transaction can obtain a number earlier and commit later.

## 5. Behavior Across Common DBMSs

Names differ, yet the common principle is that allocated identity/sequence values are not proof of commit order.

| DBMS | Common mechanism | Key takeaway |
|---|---|---|
| PostgreSQL | SEQUENCE, SERIAL, GENERATED AS IDENTITY | `nextval` does not roll back; caching can create gaps and allocation is decoupled from COMMIT |
| SQL Server | IDENTITY or SEQUENCE | Identity/sequence values can be consumed on rolled-back transactions or failed inserts; sequences support caching |
| MySQL InnoDB | AUTO_INCREMENT | Allocated values can leave gaps on rollbacks, failed inserts, or concurrent inserts; does not represent commit order |
| Oracle Database | SEQUENCE and identity columns | `NEXTVAL` is independent of transactions; caching and rollbacks create gaps; `ORDER` does not guarantee COMMIT order |

### 5.1. PostgreSQL

PostgreSQL can create an explicit sequence:

~~~sql
CREATE SEQUENCE order_id_seq
    START WITH 1
    INCREMENT BY 1
    CACHE 20;
~~~

Fetch the next value:

~~~sql
SELECT nextval('order_id_seq');
~~~

Or declare an identity column:

~~~sql
CREATE TABLE orders
(
    order_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id bigint NOT NULL
);
~~~

`nextval` dispenses a value immediately when called. That value is not returned if the transaction rolls back. Depending on the `CACHE` setting, a session can pre-hold a batch of numbers. Therefore, sequences should not be used as a commit clock.

To get the ID of the newly inserted row, use `RETURNING`:

~~~sql
INSERT INTO orders (customer_id)
VALUES (42)
RETURNING order_id;
~~~

`RETURNING` returns the ID generated for that exact inserted row; it does not indicate whether another transaction committed earlier or later.

### 5.2. SQL Server

SQL Server supports `IDENTITY`:

~~~sql
CREATE TABLE dbo.Orders
(
    OrderId bigint IDENTITY(1, 1) PRIMARY KEY,
    CustomerId int NOT NULL
);
~~~

Or an independent sequence:

~~~sql
CREATE SEQUENCE dbo.OrderSequence
    AS bigint
    START WITH 1
    INCREMENT BY 1
    CACHE 50;
~~~

Retrieve the ID generated in an INSERT using `OUTPUT`:

~~~sql
INSERT INTO dbo.Orders (CustomerId)
OUTPUT INSERTED.OrderId
VALUES (@customerId);
~~~

`SCOPE_IDENTITY()` can also return the latest identity in the same scope, whereas `OUTPUT` is helpful when retrieving IDs for multiple inserted rows.

`IDENTITY` and `SEQUENCE` do not guarantee gapless consecutive numbers or transactions committing in ID order. SQL Server has sequence caching options; server shutdown or restart can skip cached values.

### 5.3. MySQL InnoDB

MySQL commonly uses `AUTO_INCREMENT`:

~~~sql
CREATE TABLE orders
(
    order_id bigint NOT NULL AUTO_INCREMENT,
    customer_id bigint NOT NULL,
    PRIMARY KEY (order_id)
) ENGINE = InnoDB;
~~~

After inserting, retrieve the newly assigned ID on the same connection using `LAST_INSERT_ID()`:

~~~sql
INSERT INTO orders (customer_id)
VALUES (42);

SELECT LAST_INSERT_ID();
~~~

`LAST_INSERT_ID()` is per-connection state, useful for getting the ID from the current insert. Never use `SELECT MAX(order_id)` to find the newly created ID, because another transaction may have inserted a larger ID.

InnoDB has `AUTO_INCREMENT` lock modes affecting how concurrent inserts coordinate and allocate IDs across single-row, multi-row, or bulk inserts. Regardless of mode, `AUTO_INCREMENT` values do not indicate commit order. Rollbacks and failed inserts can also leave gaps.

### 5.4. Oracle Database

Oracle uses explicit sequences:

~~~sql
CREATE SEQUENCE order_seq
    START WITH 1
    INCREMENT BY 1
    CACHE 50;
~~~

Fetch a value:

~~~sql
SELECT order_seq.NEXTVAL
FROM dual;
~~~

A sequence can be used inside INSERT:

~~~sql
INSERT INTO orders (order_id, customer_id)
VALUES (order_seq.NEXTVAL, 42);
~~~

Or retrieve the inserted ID via `RETURNING INTO` in PL/SQL:

~~~sql
DECLARE
    v_order_id orders.order_id%TYPE;
BEGIN
    INSERT INTO orders (order_id, customer_id)
    VALUES (order_seq.NEXTVAL, 42)
    RETURNING order_id INTO v_order_id;
END;
~~~

Oracle provides an `ORDER` option for sequences in supported environments, requiring values to be issued in `NEXTVAL` request order. That is allocation order, not transaction COMMIT order. A transaction receiving a number earlier can still commit after a transaction receiving the next number.

## 6. Concrete Example: Smaller ID, Later Commit

Suppose a sequence starts at 500. Two sessions run concurrently.

Session A:

~~~sql
BEGIN TRANSACTION;

INSERT INTO dbo.Orders (OrderId, CustomerId, TotalAmount)
VALUES (NEXT VALUE FOR dbo.OrderSequence, 10, 1000000);

-- Keep transaction open, not yet COMMITted.
~~~

Session B:

~~~sql
BEGIN TRANSACTION;

INSERT INTO dbo.Orders (OrderId, CustomerId, TotalAmount)
VALUES (NEXT VALUE FOR dbo.OrderSequence, 20, 2000000);

COMMIT TRANSACTION;
~~~

Then Session A finally COMMITs:

~~~sql
COMMIT TRANSACTION;
~~~

The resulting state can be:

| OrderId | Transaction | ID allocation order | COMMIT order |
|---:|---|---:|---:|
| 500 | A | 1 | 2 |
| 501 | B | 2 | 1 |

Querying `ORDER BY OrderId` displays 500 then 501. Yet B committed before A.

If an application filters by `OrderId` greater than `lastSeenId` to poll new records assuming ID always reflects commit order, it can miss records.

Example:

1. Consumer reads up to OrderId 499.
2. A obtains 500 but has not committed yet.
3. B obtains 501 and commits.
4. Consumer queries rows with OrderId greater than 499, sees 501, and saves checkpoint 501.
5. A commits record 500.
6. Consumer queries rows with OrderId greater than 501 and never sees 500.

Record 500 committed after the checkpoint yet carries an ID smaller than the checkpoint, so the consumer skips it.

This is a real-world bug when using auto-increment IDs as watermarks for data synchronization or incremental pagination while long-running transactions exist.

## 7. Do Not Use IDs as a Sync Watermark If Commits Can Reorder

Some processes read new data using the highest processed ID as a checkpoint:

~~~sql
SELECT *
FROM Orders
WHERE OrderId > @lastProcessedId
ORDER BY OrderId;
~~~

This is safe only if the system has an additional guarantee on ordering and visibility timing. A sequence alone provides no such guarantee.

More suitable options depending on requirements:

**Change Data Capture or transaction log position.** When tracking committed changes is required, use CDC, logical decoding, or a DBMS transaction log reading mechanism. Log positions/LSNs are designed to determine change order in the log and serve as checkpoints. Use the exact API and semantics of the specific CDC technology.

**Outbox with consumer checkpoint.** Write events inside the business transaction into an Outbox table. A publisher emits events after commit; consumers store processed EventIds and process idempotently. If ordering within an aggregate is needed, add a per-aggregate version and ensure the publisher/consumer preserves that ordering.

**Business timestamp columns.** If sorting by order creation time is needed, store `CreatedAt` with a clear definition of when it is captured: on request receipt, when processing starts, or when the statement writes the row. A timestamp recorded before COMMIT is not necessarily the commit timestamp either. Multiple transactions can carry timestamps ordered differently from commit order.

**Stable-key cursor combined with overlap scanning.** Without a change log, you can scan overlapping time windows, using processed status and idempotency to catch late-arriving records. Checkpoints and deduplication must be designed explicitly.

No auto-increment ID column replaces a mechanism that records commit order when the system genuinely needs that guarantee.

## 8. If Business Ordering Is Needed, Model It Explicitly

There are several distinct kinds of "order." Before choosing a solution, clarify what the business actually wants to know.

| Requirement | Suitable data/mechanism |
|---|---|
| Uniquely identify a record | Primary key via identity, sequence, UUID, or another ID |
| Sort by when user submitted request | Well-defined request timestamp with timezone and clock source rules |
| Order by change version of a single order | In-transaction incrementing version when updating the aggregate |
| Document numbering within a business scope | Dedicated counter updated with serialization and void/cancellation rules |
| Track order of committed changes | CDC, transaction log position, or outbox/event stream with clear semantics |
| Sort displayed results | `ORDER BY` appropriate business column plus a unique tie-breaker |

### 8.1. Using Per-Aggregate Version

If you need to know which change to an order happened before another, add `Version` to the Order row or aggregate table.

SQL Server example:

~~~sql
BEGIN TRANSACTION;

UPDATE dbo.Orders
SET Status = @newStatus,
    Version = Version + 1
OUTPUT INSERTED.OrderId, INSERTED.Version
WHERE OrderId = @orderId
  AND Version = @expectedVersion;

IF @@ROWCOUNT = 0
BEGIN
    ROLLBACK TRANSACTION;
    THROW 50020, 'Order version conflict.', 1;
END;

COMMIT TRANSACTION;
~~~

Two transactions updating the same Order contend on the same row. The second transaction waits or fails because the version no longer matches. Version represents the serialized update order on that aggregate.

This is a per-Order order, not a system-wide order. Two different orders can still increment versions independently and commit in any order.

### 8.2. Using Transactional Counters When Sequential Business Numbers Are Needed

If business rules require sequential document numbers within a group, store a counter in a table and update it in the same transaction creating the document.

Example:

~~~sql
BEGIN TRANSACTION;

UPDATE dbo.DocumentCounter
SET NextNumber = NextNumber + 1
OUTPUT DELETED.NextNumber
WHERE CounterName = 'INVOICE';

-- Use the retrieved number to INSERT the document
-- within this very transaction.

COMMIT TRANSACTION;
~~~

Updating the counter row is coordinated by database locks. The next transaction wishing to increment the same counter must wait for the previous one to finish. If the transaction rolls back, the counter change rolls back too, so uncommitted numbers can be reused.

The trade-off is that every transaction sharing the same `CounterName` passes through one row and gets serialized. A system-wide counter can become a bottleneck. If numbering per branch or document type is allowed, partition counters by business scope.

Explicitly define how issued-then-cancelled documents are handled: many systems preserve the number and switch status to VOID rather than deleting the document. Transactional counters avoid gaps from rollbacks, yet do not guarantee gaplessness if the application deletes rows, discards numbers post-commit, or performs out-of-band operations.

## 9. Do Not Use MAX(ID) to Generate IDs or Identify a Newly Inserted Row

A common mistake:

~~~sql
INSERT INTO Orders (CustomerId, TotalAmount)
VALUES (@customerId, @amount);

SELECT MAX(OrderId)
FROM Orders;
~~~

`MAX(OrderId)` returns the largest ID visible to the query within its scope, not necessarily the ID of the row just inserted. Another transaction could have inserted and committed a larger ID between the two statements.

Example:

~~~text
Session A                          Session B
---------                          ---------
INSERT OrderId = 600
                                   INSERT OrderId = 601
                                   COMMIT
SELECT MAX(OrderId)
Result: 601
~~~

A just created row 600 yet mistakenly receives 601. This is a race condition.

Use the ID-returning mechanism built into the INSERT statement itself:

| DBMS | How to retrieve newly inserted ID |
|---|---|
| PostgreSQL | `INSERT ... RETURNING id` |
| SQL Server | `OUTPUT INSERTED.Id` or `SCOPE_IDENTITY()` in the right scope |
| MySQL | `LAST_INSERT_ID()` on the same connection |
| Oracle | `RETURNING ... INTO` or fetch sequence value in the same operation |

Do not use `MAX(ID)`, guess the next number as `MAX + 1`, or fetch the ID from a different connection.

## 10. Do UUIDs, ULIDs, or Time-Based IDs Solve This?

Some systems use UUIDs or ULIDs instead of auto-increment integers:

- Random UUIDs reduce dependence on a single shared sequence.
- Time-ordered UUID versions or ULIDs sort roughly by ID creation time.
- Distributed IDs can be generated across multiple services without querying the database for each value.

However, time-ordered IDs are still typically generated **before the transaction commits**. Two requests can generate IDs in time order and finish in a different order. Clocks across machines can drift; an ID may be generated before a request retries or cancels.

Therefore:

- UUIDs/ULIDs can help distribute ID generation.
- Some ID formats support approximate sorting by generation time.
- None of them automatically guarantee commit order.
- If commit order is required, use logs/CDC or a business-defined serialization mechanism.

## 11. Record Creation Time Is Not Necessarily Commit Time Either

A `CreatedAt` column is often assigned when the application or database starts executing the INSERT statement. If the transaction stays open for long, `CreatedAt` can be significantly earlier than commit time.

Example:

~~~text
T1: CreatedAt = 10:00:00
T1: INSERT
T1: waits on lock for 5 seconds
T1: COMMIT at 10:00:05

T2: CreatedAt = 10:00:02
T2: INSERT
T2: COMMIT at 10:00:03
~~~

Sorting by `CreatedAt` places T1 before T2, yet T2 committed before T1.

Additionally, DBMS time functions have distinct semantics:

- PostgreSQL `now()`/`transaction_timestamp()` returns transaction start time; `statement_timestamp()` returns statement start time; `clock_timestamp()` reads the live wall clock at call time.
- SQL Server `SYSUTCDATETIME()` returns UTC time when the function is evaluated in the statement.
- Other DBMSs have their own time functions and precisions.

Regardless of which clock is used, a timestamp written before COMMIT does not automatically become commit time. If business rules need request receipt time, record creation time, or completion time, name and record that exact event. If actual commit order is needed, use a DBMS-supported log/CDC mechanism.

## 12. Common Misconceptions

| Assumption | Why it is wrong | Proper approach |
|---|---|---|
| Larger ID means the transaction committed later | A transaction can acquire a number earlier and commit later | Use commit log/CDC when commit order is needed |
| No gaps means every transaction succeeded | Sequences can be allocated and rolled back; conversely, rows can be deleted | Track business status or committed events |
| `MAX(ID)` is the ID of the row just inserted | Another transaction can insert a new row between statements | Use `RETURNING`, `OUTPUT`, or `LAST_INSERT_ID` |
| `ORDER BY ID` shows business creation order | ID only reflects the allocation mechanism, not necessarily request time | Use `CreatedAt`/BusinessSequence with clear semantics |
| Disabling cache makes IDs follow COMMIT order | Caching is not the only cause of inverted commit order | Serialize commits on a business key if genuinely needed |
| A sequence is a gapless invoice counter | Rollbacks and failed inserts create gaps; caching can skip numbers | Use a transactional counter and void/cancellation rules |
| UUID/ULID solves commit ordering | IDs can be generated pre-commit and clocks can drift | Use CDC/logs or business versions/sequences |

## 13. Choosing a Mechanism by Purpose

Before using a sequence, answer: what does this value actually need to guarantee?

**If you only need a unique primary key:** use identity, auto-increment, or a sequence. Accept gaps and do not infer commit order from IDs.

**If you need to display recent records:** use `ORDER BY` on a well-defined timestamp or business status column, with ID as a tie-breaker when timestamps match.

**If you need data synchronization without missing late commits:** use CDC, transaction log positions, or an outbox/checkpoint protocol capable of handling late events. Do not store only the highest seen ID.

**If you need versioning per order/account:** increment a version in-transaction on that aggregate and verify version on update.

**If you need gapless document numbers within a scope:** use a transactional counter with serialized locking and rules retaining cancelled numbers. Evaluate throughput since counters can become contention hot spots.

**If you need a global order of all transactions:** that is a strong serialization requirement carrying coordination overhead. Clarify whether the required order is database commit order, log event order, or business request order. Choose the matching data source and protocol rather than a technical ID.

## 14. Principles to Remember

- Sequences, `IDENTITY`, and `AUTO_INCREMENT` dispense identifier values; they do not queue transactions in COMMIT order.
- Transaction A can receive a smaller ID earlier while Transaction B receives a larger ID later yet commits first.
- Sequence values normally do not roll back; rollbacks, failed inserts, caching, and other actions create gaps.
- Sequence caching can make the order a session uses values differ from global numeric order.
- `ORDER BY ID` only sorts by ID value; it reveals nothing about commit order.
- Never use `MAX(ID)` to get a newly inserted row's ID; use `RETURNING`, `OUTPUT`, `LAST_INSERT_ID`, or `RETURNING INTO` as appropriate for the DBMS.
- Never use auto-increment IDs as a CDC watermark if transactions can commit out of ID order.
- Timestamps recorded at transaction or statement start are not necessarily commit timestamps.
- Use per-aggregate versions, transactional counters, outbox, or CDC when business ordering or committed change order is required.
- UUIDs/ULIDs can support distributed ID generation or approximate creation-time sorting, yet still do not guarantee COMMIT order.

Sequences let concurrent transactions obtain IDs safely without the application locking a counter itself. That very independence makes number allocation fast and parallel, yet it also means numbers cannot substitute for commit-time information. Use IDs to identify records, and use a mechanism with explicit semantics whenever business logic requires ordering.
