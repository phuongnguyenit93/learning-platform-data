# Transaction boundaries when running MyBatis standalone

When running MyBatis standalone, the application must decide which statements belong to the same unit of work, when to commit, when to rollback, and when to close the session. MyBatis does not automatically infer a business transaction from the fact that calls reside in the same Java method.

With `JdbcTransactionFactory`, the standard approach is to open a non-auto-commit `SqlSession`, execute the operations that must go together, and then commit after all success conditions are met. If an error occurs, the application rolls back and releases the session.

This lesson uses the scenario of decreasing available stock quantity and creating a stock reservation record. Both changes must either be persisted together or canceled together. The examples use plain MyBatis without Spring's transaction manager.

## 1. A transaction boundary is a business boundary

Suppose the business operation reserves 4 items for a request:

1. Decrease the product's available stock by 4.
2. Insert a reservation record with quantity 4.

If only step 1 is persisted, the stock disappears from available inventory without any reservation information. If only step 2 is persisted, the system has a reservation without deducting the corresponding stock.

The appropriate boundary is:

```text
begin unit of work
  decrease stock if sufficient
  insert reservation record
  verify required results
commit
```

Any required step that fails before completion follows the rollback path.

```mermaid
sequenceDiagram
    participant S as Service
    participant M as SqlSession/Mapper
    participant D as Database
    S->>M: Open non-auto-commit session
    M->>D: Conditional UPDATE inventory
    D-->>M: Affected row count
    M->>D: INSERT reservation
    alt Steps succeed
        S->>M: commit()
        M->>D: COMMIT
    else Condition unmet or error occurs
        S->>M: rollback()
        M->>D: ROLLBACK
    end
    S->>M: close()
```

A database transaction protects changes within that managed scope. It does not automatically roll back side effects already sent to another service or written to a file.

## 2. Plain MyBatis configuration for JDBC transaction management

The factory must use an `Environment` with an appropriate DataSource and transaction factory:

```java
Environment environment = new Environment(
        "application",
        new JdbcTransactionFactory(),
        dataSource);

Configuration configuration = new Configuration(environment);
configuration.addMapper(ReservationMapper.class);

SqlSessionFactory sqlSessionFactory =
        new SqlSessionFactoryBuilder().build(configuration);
```

Related imports:

```java
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;
import org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory;
```

`dataSource` is configured by the application beforehand. The factory typically lives at application scope, whereas a session is opened short-lived per unit of work.

If `ManagedTransactionFactory` or a framework's transaction mechanism is used, commit and rollback authority may belong to an external coordinator. Do not apply the standalone MyBatis JDBC pattern blindly while ignoring the actual transaction factory.

## 3. How are session, connection, and transaction related?

| Component | Scope to understand |
| --- | --- |
| `SqlSessionFactory` | Reusable configuration for creating sessions |
| `SqlSession` | Execution state, mappers, executor, and local cache for the current work |
| Connection | JDBC handle that the transaction uses to communicate with the DB |
| DB Transaction | Scope of changes committed or rolled back on the managed resource |

A session can commit and then execute another statement, leading to a subsequent transaction under JDBC semantics. Therefore, session and transaction are not two concepts that always have a strict one-to-one relationship.

However, using one session per unit of work and then closing it is an easy-to-follow organization. Do not let a session live across multiple requests or share it across multiple threads.

On the DataSource path, MyBatis may acquire a connection only when a statement or transaction operation needs it. Opening a `SqlSession` object does not necessarily correspond to the database having started a physical transaction at that exact Java line.

## 4. Auto-commit determines the ability to group multiple statements

| Opening mode in plain MyBatis JDBC | Interpretation |
| --- | --- |
| `openSession(false)` | Non-auto-commit; the application completes the unit of work |
| `openSession(true)` | Statements complete under the connection's auto-commit mode |
| `openSession()` | Typically non-auto-commit, using configuration defaults |

If two operations must be atomic and auto-commit is enabled, a failure in the later operation cannot roll back the earlier operation that has already committed.

```java
try (SqlSession session = sqlSessionFactory.openSession(true)) {
    // Do not use this approach for two operations that must succeed together.
}
```

Explicitly stating the auto-commit choice at the point of opening the session helps readers see the transaction boundary. Do not use `commit()` as a decorative operation at the end of a method when prior statements were already auto-committed individually.

## 5. Illustrative schema

The following DDL uses PostgreSQL-style identity syntax. Adjust data types or key generation according to the target dialect.

```sql
CREATE TABLE inventory (
    product_id         BIGINT PRIMARY KEY,
    available_quantity INTEGER NOT NULL CHECK (available_quantity >= 0)
);

CREATE TABLE stock_reservation (
    id          BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    product_id  BIGINT NOT NULL REFERENCES inventory(product_id),
    quantity    INTEGER NOT NULL CHECK (quantity > 0),
    request_key VARCHAR(64) NOT NULL UNIQUE
);
```

Database constraints complement application logic. A unique `request_key` helps identify a request that has already been recorded; it does not by itself create the full API idempotency contract.

For example, if a client resends the same request, the application still has to decide whether to return the existing record or report a conflict, and verify whether the request payload is compatible with the persisted record.

## 6. Mapper for two operations in the same transaction

```java
public interface ReservationMapper {
    @Update("""
        UPDATE inventory
        SET available_quantity = available_quantity - #{quantity}
        WHERE product_id = #{productId}
          AND available_quantity >= #{quantity}
        """)
    int decreaseAvailable(
            @Param("productId") Long productId,
            @Param("quantity") int quantity);

    @Insert("""
        INSERT INTO stock_reservation (product_id, quantity, request_key)
        VALUES (#{productId}, #{quantity}, #{requestKey})
        """)
    @Options(useGeneratedKeys = true, keyProperty = "id", keyColumn = "id")
    int insertReservation(NewReservation reservation);
}
```

The annotations belong to `org.apache.ibatis.annotations`. The example uses Java 17 text blocks.

The stock condition is placed directly inside the UPDATE. Do not merely SELECT the stock quantity in Java and then UPDATE based on the old value, because data can change between the two statements.

If the UPDATE matches no rows, either the product does not exist or stock is insufficient. A count of 0 does not by itself distinguish between those two causes.

Command for INSERT:

```java
public class NewReservation {
    private Long id;
    private final Long productId;
    private final int quantity;
    private final String requestKey;

    public NewReservation(Long productId, int quantity, String requestKey) {
        this.productId = productId;
        this.quantity = quantity;
        this.requestKey = requestKey;
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public Long getProductId() {
        return productId;
    }

    public int getQuantity() {
        return quantity;
    }

    public String getRequestKey() {
        return requestKey;
    }
}
```

`id` has a setter to receive the generated key. It can be populated before commit and still retain its value after rollback, so do not use this property alone to conclude that the transaction was persisted successfully.

## 7. Placing the boundary at the business method

```java
import java.util.Objects;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;

public Long reserve(Long productId, int quantity, String requestKey) {
    Objects.requireNonNull(productId, "productId");
    if (quantity <= 0) {
        throw new IllegalArgumentException("quantity must be positive");
    }
    if (requestKey == null || requestKey.isBlank() || requestKey.length() > 64) {
        throw new IllegalArgumentException("Invalid requestKey");
    }

    NewReservation reservation =
            new NewReservation(productId, quantity, requestKey);

    try (SqlSession session = sqlSessionFactory.openSession(
            ExecutorType.SIMPLE, false)) {
        try {
            ReservationMapper mapper = session.getMapper(ReservationMapper.class);

            int decreased = mapper.decreaseAvailable(productId, quantity);
            if (decreased != 1) {
                throw new IllegalStateException(
                        "Product is missing or available quantity is insufficient");
            }

            int inserted = mapper.insertReservation(reservation);
            if (inserted != 1 || reservation.getId() == null) {
                throw new IllegalStateException("Reservation was not inserted");
            }

            session.commit();
            return reservation.getId();
        } catch (RuntimeException | Error failure) {
            try {
                session.rollback();
            } catch (RuntimeException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        }
    }
}
```

Notable choices:

- Validate data that does not require the DB before holding a connection and locks longer than necessary.
- Use the same mapper from the same session for both operations.
- Explicitly choose SIMPLE because the code needs the executed row count immediately; BATCH has a different contract.
- Commit after all success conditions are met.
- Provide a rollback path on error and preserve any rollback error as suppressed instead of losing the original cause.
- Resources are closed even if an error occurs.

If the business operation has checked exceptions from other steps, they must be incorporated into the appropriate rollback strategy. Do not treat `catch (RuntimeException)` as a blanket rule covering every kind of failure in every method.

## 8. Do not open a separate session inside each repository and commit early

A problematic design:

```text
service.reserve
  inventoryRepository.decrease
    open session A
    UPDATE
    commit A
    close A

  reservationRepository.insert
    open session B
    INSERT fails
    rollback B
```

Rolling back B does not undo the commit of A. The two repositories may look very clean when read separately, but they no longer belong to the same unit of work.

In standalone MyBatis, you can coordinate using a single session at the business layer and obtain the necessary mappers from that session. If repository wrappers need to participate, design clearly how they receive or use the same unit-of-work scope, instead of opening and committing on their own regardless of the caller.

Two sessions obtained from the same factory or the same DataSource do not automatically mean the same JDBC transaction. For typical local transactions, the boundary must be maintained on the same managed resource under the appropriate mechanism.

Do not use a static variable holding a session to solve scope sharing. A session is not safe to share across multiple threads or multiple independent business operations.

## 9. Commit, rollback, close, and flush are different operations

| Operation | Meaning to keep clear |
| --- | --- |
| `commit()` | Completes changes under the session's transaction mechanism when needed |
| `rollback()` | Requests canceling uncommitted changes under the managed transaction |
| `close()` | Ends the session and releases resources according to configuration |
| `flushStatements()` | Executes pending batch statements and retrieves batch results |
| `clearCache()` | Clears the local cache; does not complete the transaction |

Closing an uncommitted session in MyBatis JDBC has a mechanism for handling incomplete changes, but `close` should not be used as a business declaration of success or failure. Clear code should explicitly commit or roll back according to contract.

If mixing raw JDBC with MyBatis, changes might not be marked dirty by MyBatis in the same way as its write statements. The `commit(true)` and `rollback(true)` variants exist for appropriate forced cases; use them only when you understand who is coordinating the transaction.

Do not apply this manual commit to a session managed by Spring. This lesson covers standalone MyBatis JDBC.

## 10. Batch does not change the atomicity requirement

With BATCH, a mapper operation may only enqueue the statement. An immediate count cannot be checked like `decreased == 1` in the SIMPLE example.

If using batch for another task:

1. Enqueue statements according to design.
2. Flush at appropriate points to retrieve results or detect errors.
3. Inspect JDBC results, including codes without specific counts.
4. Commit after all required parts succeed.

Flush is not commit. An already sent batch can still be rolled back if it is inside an uncommitted transaction and the resource supports those semantics.

If splitting work into multiple chunks and committing each chunk, the atomicity boundary is also split. That may be the right choice for a large import, but it is no longer a single transaction for the entire file. You need to design resumability, detection of already processed parts, and error handling around the new boundary.

## 11. Isolation and concurrency handling still need dedicated design

Transactions help group changes, but do not automatically eliminate every race condition.

In the inventory example, UPDATE combines the check and subtraction into the same statement. When multiple transactions contend on the same row, some requests may fail to update or encounter concurrency errors depending on the DBMS and isolation level, rather than all succeeding beyond available stock.

Other business operations may require optimistic locking, row locks, or a different isolation level. Choose based on the invariant to protect; do not raise isolation just to be "safer" without understanding locking costs or retry requirements.

MyBatis has overloads to open a session with an isolation level, such as:

```java
sqlSessionFactory.openSession(
        ExecutorType.SIMPLE,
        TransactionIsolationLevel.READ_COMMITTED);
```

The isolation level must be supported by the driver and database. It does not cause calls in another session to automatically join the same transaction.

Keeping transactions short helps reduce lock and connection hold times. Prepare data or perform CPU-heavy processing outside the lock-holding scope when doing so does not invalidate required checks on current data.

## 12. Errors at commit can leave an undetermined outcome for the caller

A statement failing before commit usually has a clear rollback path. However, if the connection drops right at commit time, the caller may not know whether the DB already committed or not.

Calling rollback in the catch block is an attempt to finish and clean up, not proof that the DB has not committed. A transaction that has already committed successfully on the server cannot be rolled back.

Therefore, for operations with retries, a request key or a result reconciliation mechanism is needed. In the example, `request_key` is useful data to check whether a request has already been persisted, though the application must implement that rule completely.

Do not blindly retry every exception on the same object or the same failed transaction. It may be necessary to open a new unit of work, inspect state, and repeat only the appropriate steps. Errors such as insufficient stock, duplicate request, and concurrency conflicts do not necessarily share the same retry policy.

## 13. DB transactions do not cover external side effects

If a transaction both updates the DB and calls a notification service, rolling back the DB does not automatically retract the notification already sent.

Similarly, committing on one DataSource does not automatically commit atomically with another DataSource. A MyBatis local JDBC transaction is not a distributed transaction mechanism merely because the same Java service coordinates two calls.

When requirements involve notifications or external systems, design separately the timing of side effects and duplicate-handling capability. One approach is to persist the event to be published in the same transaction and process it later, depending on the application architecture.

Do not prolong a transaction just to wait for external network calls unless that belongs to an intentional orchestration design.

## 14. Testing transaction boundaries with real data

A test dataset can start with a product having an available stock of 10.

| Case | Expectation |
| --- | --- |
| Reserve 4 succeeds | Stock becomes 6 and one reservation of quantity 4 exists |
| Insufficient stock | Stock unchanged, no new reservation |
| INSERT fails after stock decrease | Stock decrease is rolled back |
| Duplicate request key | No out-of-contract stock decrease is retained |
| Business error before commit | All changes in the unit of work are canceled |
| Two requests contend for stock | Total reservations never exceed the invariant; errors or failed results handled properly |
| Batch if used | Error at flush still preserves the designed commit boundary |
| Commit with connection error | Processing flow does not assume certainty of outcome; has a way to reconcile the request |

To verify commit, read data from a separate observing connection or transaction after the unit of work finishes. Reading immediately with the same uncommitted writing session only proves state inside that transaction.

To verify rollback of the second step, you can trigger an intentional constraint error on INSERT and then verify from outside that inventory was not reduced. Do not just mock the second mapper to throw an error if the goal is to prove a real JDBC transaction works.

Do not assert that reservation IDs must be consecutive after a rollback. Sequences or identity mechanisms may consume values even if the final record is not committed.

## 15. Key takeaways

When MyBatis runs standalone with JDBC transactions, place the boundary at the business unit of work, keep required statements in the same appropriate session, and turn off auto-commit when grouping them.

Commit only after success conditions are met; roll back on failure paths and always release the session. Distinguish flush from commit, do not commit early in sub-repositories, and do not treat a commit error as proof that data was not saved. Those decisions form the transaction contract, while MyBatis is the tool enforcing that contract on the configured resource.