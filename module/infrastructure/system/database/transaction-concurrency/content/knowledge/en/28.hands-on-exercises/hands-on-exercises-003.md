# Fixing Lost Updates with Atomic Updates and Version Checks

A *lost update* occurs when two transactions read the same stale value, compute new values independently in the application, and overwrite each other. Each transaction may complete without reporting an error, yet the final result loses a change made by another transaction.

There are two common fixes, depending on the business operation:

- **Atomic update:** let the database perform the calculation directly on the current value, for example `SET quantity = quantity - 3`. This fits counters, inventory quantities, and updates that can be expressed as a single conditional statement.
- **Optimistic version check:** the application reads the data along with its `version`, then writes only if the version still matches what was read. This fits scenarios where a user or program reads an object, edits or computes on it over a period of time, and then saves.

Both approaches address the same family of problems but serve different purposes. An atomic update protects transformations on the current value; a version check detects whether the data has changed since the application read it and allows conflicts to be handled explicitly.

## 1. Understanding the Lost Update Bug

Suppose inventory has 10 units remaining. Two customers make purchases almost simultaneously:

- Transaction A buys 3 units.
- Transaction B buys 4 units.

The correct remaining count must be (10 - 3 - 4 = 3) units.

An error-prone way to write this is reading the quantity into the application, subtracting in memory, and writing back the absolute value:

```sql
SELECT Quantity
FROM dbo.Inventory
WHERE ProductId = 1;

-- The application reads Quantity = 10 and computes the new quantity in memory.
-- Then it writes back the computed value.
UPDATE dbo.Inventory
SET Quantity = 7
WHERE ProductId = 1;
```

If A and B both read `10`, A computes `7` and B computes `6`. If B writes `6` first and A writes `7` afterward, the final result is `7`. B's change is lost even though B's `UPDATE` statement succeeded.

```text
Initial value: Quantity = 10

Session A                          Session B
-------------------------------------------------------
SELECT -> 10
                                   SELECT -> 10
computes 10 - 3 = 7
                                   computes 10 - 4 = 6
                                   UPDATE Quantity = 6
                                   COMMIT
UPDATE Quantity = 7
COMMIT

Final result: 7
Correct result: 3
```

This is an application-level lost update: both individual `UPDATE` statements are valid, yet each writes a value computed from the same stale state.

## 2. Preparing the Two-Session SQL Server Lab

Open two separate query windows in SQL Server Management Studio (SSMS), both connected to the same SQL Server instance and the same test database. Replace `YourTestDatabase` with your database name. Run the setup once.

```sql
USE YourTestDatabase;
GO

IF OBJECT_ID(N'dbo.LostUpdateInventoryLab', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.LostUpdateInventoryLab
    (
        ProductId INT NOT NULL
            CONSTRAINT PK_LostUpdateInventoryLab PRIMARY KEY,
        Quantity INT NOT NULL,
        VersionNo BIGINT NOT NULL
            CONSTRAINT DF_LostUpdateInventoryLab_Version DEFAULT (0),
        CONSTRAINT CK_LostUpdateInventoryLab_Quantity
            CHECK (Quantity >= 0)
    );
END;
GO

IF NOT EXISTS
(
    SELECT 1
    FROM dbo.LostUpdateInventoryLab
    WHERE ProductId = 1
)
BEGIN
    INSERT INTO dbo.LostUpdateInventoryLab
        (ProductId, Quantity, VersionNo)
    VALUES (1, 10, 0);
END;
GO

IF OBJECT_ID(N'dbo.LostUpdateDocumentLab', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.LostUpdateDocumentLab
    (
        DocumentId INT NOT NULL
            CONSTRAINT PK_LostUpdateDocumentLab PRIMARY KEY,
        Title NVARCHAR(200) NOT NULL,
        VersionNo BIGINT NOT NULL
            CONSTRAINT DF_LostUpdateDocumentLab_Version DEFAULT (0)
    );
END;
GO

IF NOT EXISTS
(
    SELECT 1
    FROM dbo.LostUpdateDocumentLab
    WHERE DocumentId = 1
)
BEGIN
    INSERT INTO dbo.LostUpdateDocumentLab
        (DocumentId, Title, VersionNo)
    VALUES (1, N'Initial draft', 0);
END;
GO

SELECT @@SPID AS SessionId, DB_NAME() AS DatabaseName;
SELECT * FROM dbo.LostUpdateInventoryLab WHERE ProductId = 1;
SELECT * FROM dbo.LostUpdateDocumentLab WHERE DocumentId = 1;
```

Record the `SessionId` in each window. The two values must be different. If both tabs share the same connection, you do not have two independent sessions.

## 3. Experiment 1: Reproducing Lost Update with Read-Modify-Write

First, reset the quantity to 10:

```sql
UPDATE dbo.LostUpdateInventoryLab
SET Quantity = 10,
    VersionNo = 0
WHERE ProductId = 1;
```

The goal is for both sessions to read `Quantity = 10` before either writes its result. Use `WAITFOR` to create an observable timing window.

### Session A

Run A first:

```sql
USE YourTestDatabase;
GO
SET NOCOUNT ON;

DECLARE @QuantityRead INT;

SELECT @QuantityRead = Quantity
FROM dbo.LostUpdateInventoryLab
WHERE ProductId = 1;

SELECT N'Session A read' AS StepName,
       @QuantityRead AS QuantityRead;

-- Wait so Session B also reads the old value and writes first.
WAITFOR DELAY '00:00:15';

UPDATE dbo.LostUpdateInventoryLab
SET Quantity = @QuantityRead - 3
WHERE ProductId = 1;

SELECT N'Session A wrote' AS StepName,
       ProductId, Quantity, VersionNo
FROM dbo.LostUpdateInventoryLab
WHERE ProductId = 1;
```

### Session B

Immediately after A starts waiting, run B:

```sql
USE YourTestDatabase;
GO
SET NOCOUNT ON;

DECLARE @QuantityRead INT;

SELECT @QuantityRead = Quantity
FROM dbo.LostUpdateInventoryLab
WHERE ProductId = 1;

SELECT N'Session B read' AS StepName,
       @QuantityRead AS QuantityRead;

-- B writes earlier than A.
WAITFOR DELAY '00:00:05';

UPDATE dbo.LostUpdateInventoryLab
SET Quantity = @QuantityRead - 4
WHERE ProductId = 1;

SELECT N'Session B wrote' AS StepName,
       ProductId, Quantity, VersionNo
FROM dbo.LostUpdateInventoryLab
WHERE ProductId = 1;
```

Expected scenario:

1. A reads 10 and waits 15 seconds.
2. B reads 10, waits 5 seconds, and writes 6.
3. A resumes and writes 7 based on the stale value 10.
4. The final result is 7, even though two sales totaling 7 items occurred so the correct result must be 3.

Verify:

```sql
SELECT ProductId, Quantity, VersionNo
FROM dbo.LostUpdateInventoryLab
WHERE ProductId = 1;
```

`VersionNo` remains 0 because neither faulty statement increments the version. This lab uses autocommit per SQL statement; the gap between reading and writing in the application sits outside an enclosing transaction. Even so, the bug still occurs because the stale value is held in an application variable and written back later.

If execution order did not match expectations, reset `Quantity = 10` and re-run A followed by B during A's wait window.

## 4. Fixing Counters and Inventory with Atomic Updates

When incrementing or decrementing a numeric value, there is no need to read the value into the application and write back an absolute result. Let the database compute from the current value inside the same statement:

```sql
UPDATE dbo.LostUpdateInventoryLab
SET Quantity = Quantity - 3
WHERE ProductId = 1;
```

If two sessions concurrently execute `Quantity = Quantity - n`, the database coordinates updates on the row. Each statement applies the subtraction to the latest value when it executes, so the two changes do not overwrite results computed from the same stale read.

For sales operations, you must ensure the quantity does not drop below zero. Place the condition inside the same `UPDATE`:

```sql
UPDATE dbo.LostUpdateInventoryLab
SET Quantity = Quantity - @RequestedQuantity
WHERE ProductId = @ProductId
  AND Quantity >= @RequestedQuantity;
```

The application checks the affected row count:

- `1` row: inventory deducted successfully.
- `0` rows: product does not exist or insufficient quantity; if you need to distinguish these two cases, run an additional query with appropriate logic.

The check condition and the subtraction live in the same statement, leaving no gap between checking inventory and writing the new quantity.

### Experiment 2: Two Sessions Performing Atomic Updates

Reset the data:

```sql
UPDATE dbo.LostUpdateInventoryLab
SET Quantity = 10,
    VersionNo = 0
WHERE ProductId = 1;
```

Run Session A:

```sql
UPDATE dbo.LostUpdateInventoryLab
SET Quantity = Quantity - 3
WHERE ProductId = 1
  AND Quantity >= 3;

SELECT @@ROWCOUNT AS RowsUpdated;
```

Run Session B almost concurrently:

```sql
UPDATE dbo.LostUpdateInventoryLab
SET Quantity = Quantity - 4
WHERE ProductId = 1
  AND Quantity >= 4;

SELECT @@ROWCOUNT AS RowsUpdated;
```

If both statements succeed, verify the result:

```sql
SELECT ProductId, Quantity
FROM dbo.LostUpdateInventoryLab
WHERE ProductId = 1;
```

The result must be `3`, regardless of whether A or B is executed first by the database. If the total requested quantity exceeds available stock, one statement updates 0 rows; no negative quantity occurs.

### Why Does an Atomic Update Solve the Bug?

In the statement:

```sql
UPDATE dbo.LostUpdateInventoryLab
SET Quantity = Quantity - 3
WHERE ProductId = 1;
```

`Quantity` on the right-hand side is evaluated by the database during the update operation on the current row. When two transactions contend for the same row, the engine coordinates write access. The second transaction applies its subtraction to the value visible when it is allowed to update, rather than writing an absolute number calculated from a stale application read.

Atomic updates are suitable for:

- Incrementing/decrementing counters.
- Conditionally deducting inventory quantities.
- Adding points or balance via a simple transformation.
- Transitioning status based on current status.
- Recording view counts, download counts, or retry attempts.

They do not automatically solve every business workflow that reads multiple rows to make complex decisions. If rules depend on multiple records or multiple tables, you need transactions and corresponding invariant protection mechanisms.

## 5. Fixing Object Edits with Optimistic Version Checks

Atomic arithmetic does not fit when an application reads an object with multiple fields, lets a user edit it, and submits the entire new state. In that case, writing an absolute value could overwrite someone else's recent changes.

The solution is storing a `VersionNo` column. On read, the application receives both the data and the version. On write, the application requires the version to still equal the value that was read.

```sql
SELECT DocumentId, Title, VersionNo
FROM dbo.LostUpdateDocumentLab
WHERE DocumentId = 1;
```

Suppose two users both read `VersionNo = 0` and title `Initial draft`. User A edits it to `Draft from A`; B edits it to `Draft from B`.

When A saves:

```sql
UPDATE dbo.LostUpdateDocumentLab
SET Title = N'Draft from A',
    VersionNo = VersionNo + 1
WHERE DocumentId = 1
  AND VersionNo = 0;
```

If the statement updates one row, A succeeds and the version becomes 1. When B saves with the old version:

```sql
UPDATE dbo.LostUpdateDocumentLab
SET Title = N'Draft from B',
    VersionNo = VersionNo + 1
WHERE DocumentId = 1
  AND VersionNo = 0;
```

The condition `VersionNo = 0` no longer holds, so B updates 0 rows. B detects the conflict instead of silently overwriting A.

## 6. Experiment 3: Two Sessions Editing the Same Version

Reset the data:

```sql
UPDATE dbo.LostUpdateDocumentLab
SET Title = N'Initial draft',
    VersionNo = 0
WHERE DocumentId = 1;
```

### Session A — Read Version, Then Update

Run A first:

```sql
USE YourTestDatabase;
GO
SET NOCOUNT ON;

DECLARE @VersionRead BIGINT;

SELECT @VersionRead = VersionNo
FROM dbo.LostUpdateDocumentLab
WHERE DocumentId = 1;

SELECT N'Session A read version' AS StepName,
       @VersionRead AS VersionRead;

WAITFOR DELAY '00:00:15';

UPDATE dbo.LostUpdateDocumentLab
SET Title = N'Draft from A',
    VersionNo = VersionNo + 1
WHERE DocumentId = 1
  AND VersionNo = @VersionRead;

SELECT @@ROWCOUNT AS RowsUpdatedByA;
```

### Session B — Update Earlier with the Read Version

Run B while A is waiting:

```sql
USE YourTestDatabase;
GO
SET NOCOUNT ON;

DECLARE @VersionRead BIGINT;

SELECT @VersionRead = VersionNo
FROM dbo.LostUpdateDocumentLab
WHERE DocumentId = 1;

SELECT N'Session B read version' AS StepName,
       @VersionRead AS VersionRead;

WAITFOR DELAY '00:00:05';

UPDATE dbo.LostUpdateDocumentLab
SET Title = N'Draft from B',
    VersionNo = VersionNo + 1
WHERE DocumentId = 1
  AND VersionNo = @VersionRead;

SELECT @@ROWCOUNT AS RowsUpdatedByB;
```

Expected results:

1. A reads version 0 and waits.
2. B reads version 0, waits 5 seconds, and updates successfully; version becomes 1.
3. A resumes after 15 seconds. `VersionNo = 0` is no longer true, so `RowsUpdatedByA = 0`.
4. The final record retains B's title and version 1.

Verify:

```sql
SELECT DocumentId, Title, VersionNo
FROM dbo.LostUpdateDocumentLab
WHERE DocumentId = 1;
```

This is the desired behavior: the application knows the data changed and can ask the user to reload, merge, or confirm an overwrite per business rules.

## 7. Comparing Atomic Updates and Version Checks

| Criterion | Atomic update | Optimistic version check |
|---|---|---|
| Mechanism | Database applies transformation to current value | Writes only if version still equals the read version |
| Best suited for | Counters, inventory, simple add/subtract operations | Object edits or data computed outside the database |
| Conflict detection | Usually no conflict error needed if transformations can apply serially | Yes: affected rows = 0 or ORM throws optimistic lock exception |
| Handling failure | Check business condition, e.g., insufficient stock | Re-read, merge, or report conflict |
| Written value | Expression based on current column | New values paired with old version condition |
| Example | `SET quantity = quantity - @n` | `WHERE id = @id AND version = @expected` |

Both techniques can be combined. For example, atomically update inventory while also incrementing the version so clients holding stale reads know the data changed:

```sql
UPDATE dbo.LostUpdateInventoryLab
SET Quantity = Quantity - @RequestedQuantity,
    VersionNo = VersionNo + 1
WHERE ProductId = @ProductId
  AND Quantity >= @RequestedQuantity;
```

If the client needs to detect precisely whether data changed since its own read, add the version predicate:

```sql
UPDATE dbo.LostUpdateInventoryLab
SET Quantity = Quantity - @RequestedQuantity,
    VersionNo = VersionNo + 1
WHERE ProductId = @ProductId
  AND Quantity >= @RequestedQuantity
  AND VersionNo = @ExpectedVersion;
```

Then the statement succeeds only if both the inventory condition and version condition match.

## 8. Java JDBC: Checking the Updated Row Count

With JDBC, `executeUpdate()` returns the number of affected rows. This signal tells the application whether the atomic update or version check succeeded.

```java
String sql = """
    UPDATE inventory
    SET quantity = quantity - ?,
        version_no = version_no + 1
    WHERE product_id = ?
      AND quantity >= ?
    """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setInt(1, requestedQuantity);
    statement.setLong(2, productId);
    statement.setInt(3, requestedQuantity);

    int updatedRows = statement.executeUpdate();

    if (updatedRows == 1) {
        // Inventory deducted successfully.
    } else if (updatedRows == 0) {
        // Insufficient stock or product does not exist.
    } else {
        throw new IllegalStateException("Unexpected row count: " + updatedRows);
    }
}
```

In a multi-step transaction, check the result before deciding to commit or roll back the entire business operation. Do not ignore `updatedRows == 0` and proceed to create an order as if the stock had been reserved.

Version check example:

```java
String sql = """
    UPDATE customer_profile
    SET display_name = ?,
        address = ?,
        version_no = version_no + 1
    WHERE id = ?
      AND version_no = ?
    """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, newDisplayName);
    statement.setString(2, newAddress);
    statement.setLong(3, profileId);
    statement.setLong(4, expectedVersion);

    int updatedRows = statement.executeUpdate();
    if (updatedRows == 0) {
        throw new OptimisticConflictException(profileId);
    }
}
```

`OptimisticConflictException` here is an illustrative business exception. The application should map the conflict to an appropriate response, such as HTTP `409 Conflict` for an edit API.

## 9. JPA/Hibernate: Using @Version

With JPA, you can annotate a field with `@Version`. Hibernate uses the version in the `UPDATE` predicate and increments it when writing the entity.

```java
@Entity
@Table(name = "customer_profile")
public class CustomerProfile {
    @Id
    private Long id;

    @Version
    private Long version;

    @Column(nullable = false)
    private String displayName;

    private String address;
}
```

When two transactions both read entity version 4:

1. Transaction A updates the entity and writes with the condition that version is still 4; the database increments version to 5.
2. Transaction B attempts to write the entity still holding version 4; the `UPDATE` statement updates zero rows.
3. Hibernate detects the mismatched row count and throws `OptimisticLockException` or the corresponding Spring exception at flush/commit time.

The exception does not always appear right on the `repository.save()` line. JPA can defer SQL execution until flush or commit. Therefore, handle conflicts at the transaction/service boundary and do not treat `save()` returning normally as proof that the transaction committed successfully.

Service example:

```java
@Service
public class ProfileService {
    private final CustomerProfileRepository repository;

    @Transactional
    public void updateProfile(
            Long id,
            long expectedVersion,
            String displayName,
            String address) {

        CustomerProfile profile = repository.findById(id)
            .orElseThrow(() -> new EntityNotFoundException("Profile not found"));

        if (!profile.getVersion().equals(expectedVersion)) {
            throw new OptimisticConflictException(id);
        }

        profile.setDisplayName(displayName);
        profile.setAddress(address);
        // @Version remains the final check at flush/update time.
    }
}
```

Comparing versions in memory provides early feedback, but does not replace `@Version`: another transaction can still update between the comparison and when the current transaction flushes. The ORM's optimistic locking mechanism performs the atomic check in the database.

## 10. Why Not Just Raise the Isolation Level?

The isolation level governs concurrent data visibility and how the engine coordinates locks/versions. It does not automatically turn a sequence of reading into the application, computing, and writing back an absolute value into an atomic update.

In SQL Server, `READ COMMITTED` allows shared read locks to be released when the statement finishes (when RCSI is off); thus an application can read a value, compute in memory, and write back later in another statement, causing a lost update.

Other levels behave differently:

- `REPEATABLE READ` holds shared locks on read rows until the end of the transaction. Two transactions that both read and then try to upgrade to write locks can wait on each other or deadlock when converting from shared locks to exclusive locks.
- `SERIALIZABLE` adds range/predicate protection but does not eliminate all design issues; concurrent lock upgrades can still cause deadlocks.
- `SNAPSHOT` detects update conflicts on the same row in certain situations via update conflict errors; it does not replace clearly defining conflict handling at the business layer.

Atomic updates and version predicates directly express the operation's intent in the write statement, making results easier to verify. Choosing an isolation level remains important for invariants spanning multiple rows or multiple statements.

## 11. Choosing the Fix by Business Operation

### Use Atomic Updates When the Transformation Can Be Expressed Directly

Examples:

```sql
-- Increment view count.
UPDATE article
SET view_count = view_count + 1
WHERE article_id = @ArticleId;

-- Deduct inventory if sufficient.
UPDATE inventory
SET quantity = quantity - @Quantity
WHERE product_id = @ProductId
  AND quantity >= @Quantity;

-- Transition status only if current status is still READY.
UPDATE job_queue
SET status = 'RUNNING'
WHERE job_id = @JobId
  AND status = 'READY';
```

Each statement performs the condition check and mutation in a single statement. Check the row count to see whether the operation was applied.

### Use Version Checks When Stale Edits Must Be Detected

Examples:

- A user opens a profile, edits it, and saves several minutes later.
- Two employees simultaneously edit the content of one document.
- A process reads configuration, processes it, and updates after a computation step.
- An API receives `If-Match`/ETag and accepts the update only if the representation has not changed.

When versions do not match, do not overwrite automatically. Re-read the fresh data, compare changes, merge, or return a conflict for the user to decide.

### Use Pessimistic Locking When Upfront Coordination Is Required

If conflicts are frequent and the business logic must read the latest state and perform multiple short steps in the same transaction, you can use a locking read such as SQL Server `UPDLOCK` or `SELECT ... FOR UPDATE` on engines that support it. Keep transactions short and establish a clear lock acquisition order.

SQL Server example:

```sql
BEGIN TRANSACTION;

SELECT Quantity
FROM dbo.LostUpdateInventoryLab WITH (UPDLOCK, ROWLOCK)
WHERE ProductId = 1;

-- Application checks and calculates within the transaction.

UPDATE dbo.LostUpdateInventoryLab
SET Quantity = Quantity - 2
WHERE ProductId = 1
  AND Quantity >= 2;

COMMIT TRANSACTION;
```

`UPDLOCK` acquires an update lock on read and holds it until the end of the transaction, avoiding the case where two transactions both acquire shared locks and try to upgrade to exclusive locks. However, it introduces explicit lock waiting and still requires timeout/deadlock handling. For a simple subtraction, an atomic conditional update is usually simpler.

## 12. Handling Version Mismatches

When `UPDATE ... WHERE version = @expectedVersion` updates 0 rows, several situations are possible:

- The row was deleted.
- The row exists, but its version increased because another transaction updated it.
- Another additional predicate condition no longer holds.

If the API needs to distinguish these cases, re-read the row in a new transaction or use an appropriate query output. Do not treat every `0 rows` result solely as an optimistic conflict if the statement also includes other business conditions.

Common handling strategies:

1. **Return conflict:** appropriate for user-driven edits, such as HTTP 409.
2. **Reload and merge:** display the new values and let the user choose how to resolve.
3. **Recalculate:** appropriate for automated jobs if the entire decision can be recomputed from fresh data.
4. **Skip or mark stale:** appropriate for background tasks when fresh data makes the old work unnecessary.

Do not retry the same payload with the same old version, because the condition will continue to fail. To retry, you must read the new version and re-evaluate business rules.

## 13. Safe Retries and Limits

An atomic update failing due to `Quantity >= @RequestedQuantity` is usually a business outcome such as insufficient stock; it should not be retried continuously. A version mismatch is a data conflict; you can re-read and recalculate if business rules allow. A deadlock or serialization failure is a transient concurrency error where the entire transaction can be retried if the operation is safe to repeat.

A retry policy should:

- Distinguish business failures from transient concurrency errors.
- Limit total retry attempts and set a deadline.
- Use backoff with jitter when multiple requests contend simultaneously.
- Re-run the entire business unit of work that depends on read data, not merely repeat the final `UPDATE` with stale values.
- Protect external side effects with an idempotency key or outbox.
- Log retry counts and conflict causes to identify hotspots.

Do not infinitely auto-retry user-edited updates; doing so could silently overwrite another person's changes.

## 14. Common Implementation Mistakes

- **Reading, computing in the application, and writing an absolute value:** easily overwrites another transaction's update.
- **Having a version column but omitting it from WHERE:** a version column protects nothing if the statement does not check it.
- **Failing to increment version on every write path:** a batch job or manual SQL script that skips incrementing version breaks optimistic locking.
- **Checking version in memory while UPDATE lacks a version predicate:** still leaves a race window between check and write.
- **Ignoring the updated row count:** a losing worker or request continues the workflow as if the update succeeded.
- **Retrying with the old version:** subsequent attempts keep failing—or write incorrectly if the condition is dropped.
- **Confusing conflict with insufficient stock:** distinguish causes based on predicates and business outcomes.
- **Using an atomic update for a complex multi-row rule:** a single-row statement does not automatically protect invariants spanning multiple rows.
- **Using a high isolation level without deadlock handling:** lock acquisitions/conversions can still deadlock and require proper retry logic.

## 15. End-to-End Lab Workflow

Follow these steps in order and record the result of each step:

1. Run setup and verify `Quantity = 10`, `VersionNo = 0`.
2. Open two independent sessions; verify their `@@SPID` values differ.
3. Run the read-modify-write exercise: A buys 3, B buys 4. Record the values both sessions read and the final result. Observe the lost update.
4. Reset quantity to 10.
5. Run atomic conditional updates in both sessions. Verify the final result is 3 if both meet the condition.
6. Reset the document to version 0.
7. Run the version check exercise: A and B both read version 0; B updates first; A updates second. Verify only one session updates one row.
8. Re-read the document and explain why the losing session must reload or report a conflict.
9. Try requesting a quantity exceeding available inventory to verify the atomic update returns 0 rows rather than producing a negative quantity.
10. Clean up data back to the initial state if needed.

### Results Table to Record

| Exercise | Session A | Session B | Expected result |
|---|---|---|---|
| Read-modify-write | Reads 10, writes 7 | Reads 10, writes 6 before A | One update is overwritten; wrong final result is 7 |
| Atomic update | Subtracts 3 | Subtracts 4 | Both apply; 3 remains |
| Version check | Reads version 0, updates second | Reads version 0, updates first | B updates 1 row; A updates 0 rows and detects conflict |

## 16. Cleanup

Restore the lab data to its initial state:

```sql
UPDATE dbo.LostUpdateInventoryLab
SET Quantity = 10,
    VersionNo = 0
WHERE ProductId = 1;

UPDATE dbo.LostUpdateDocumentLab
SET Title = N'Initial draft',
    VersionNo = 0
WHERE DocumentId = 1;
```

If you do not need to keep the lab tables in your test database:

```sql
DROP TABLE IF EXISTS dbo.LostUpdateDocumentLab;
DROP TABLE IF EXISTS dbo.LostUpdateInventoryLab;
```

Run `DROP TABLE` only when you are certain these tables were created specifically for this lab.

## 17. Key Takeaways

- Lost updates occur when multiple transactions read the same stale value and write back absolute values computed independently in the application.
- For counters or simple additions/subtractions, use atomic updates like `SET quantity = quantity - @n`.
- Combine business conditions in the same statement, such as `quantity >= @n`, and check the affected row count.
- For object edits based on previously read data, use a version predicate `WHERE id = @id AND version = @expected`.
- Increment the version in the same `UPDATE`; all write paths must follow the version convention.
- `@Version` in JPA/Hibernate provides optimistic locking, though conflicts may surface only at flush/commit.
- A version mismatch must lead to re-reading, merging, or reporting a conflict; do not resend the stale payload with the old version.
- Higher isolation levels can change locking and conflict detection behavior, but do not replace writing update statements that accurately express intent.
- Use pessimistic locks when upfront coordination is needed and transactions can be kept short; deadlock/timeout handling is still required.
- For multi-row invariants, use transactions, constraints, or appropriate locking mechanisms; a single-row atomic update is not enough for all rules.

To fix lost updates, choose the write strategy that fits the nature of the data. If you only need to modify a numeric value, let the database perform an atomic calculation on the current value and check conditions in the same statement. If the application needs to save edits based on previously read data, include the version in the `UPDATE` statement to detect whether someone else modified the record. Both approaches turn concurrent conflicts into inspectable, handleable outcomes rather than silently losing updates.
