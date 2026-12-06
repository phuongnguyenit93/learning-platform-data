# Handling Concurrent Updates Using Versions and Affected Row Counts

Two users can read the same record and then write back two different values. If each UPDATE filters only by id, the second writer can overwrite the first writer's change without realizing it operated on stale data.

This hands-on exercise uses a `version` column and affected row counts to detect that condition in MyBatis. Two tasks will read the same version before being allowed to update; the program verifies that only one task succeeds and the other receives an explicit conflict.

The example uses Java 17, plain MyBatis, and H2. Each operation has its own session, write transactions commit or roll back explicitly, and the test uses latches to coordinate the two tasks instead of relying on arbitrary sleep durations.

## 1. Understanding the Lost-Update Bug

Suppose an administrator sets inventory quantity to an absolute value:

```text
Initial: available = 10, version = 0

A reads: 10, version 0
B reads: 10, version 0

A wants to set available = 7
B wants to set available = 12
```

If using:

```sql
UPDATE inventory
SET available = ?
WHERE tenant_id = ?
  AND product_id = ?
```

both can succeed. The final outcome depends on write order; neither side knows the data it read was no longer current.

With a version check:

```sql
UPDATE inventory
SET available = ?,
    version = version + 1
WHERE tenant_id = ?
  AND product_id = ?
  AND version = ?
```

the first writer advances version from 0 to 1. The other writer still requires version 0, so no row matches.

Both the version check and the version increment reside in the same UPDATE. Do not replace this with a checking SELECT followed by an unversioned UPDATE, because another transaction can interleave between the two statements.

## 2. Interpreting Affected Row Counts Accurately

Under the standard execution mode of this exercise:

| UPDATE result | How to handle |
| --- | --- |
| `1` | Condition matched and statement updated one row; continue unit of work and commit |
| `0` | No row matched the full predicate; reject update per contract |
| Greater than `1` | Anomalous for the exercise's unique key; inspect SQL/schema |
| Exception | Execution/transaction error; classify separately rather than turning every error into version conflict |

`0` does not uniquely prove the sole cause was a stale version. The record might have been deleted, the tenant might not match, or another business predicate might have failed if the SQL adds more conditions.

`1` also does not prove the transaction has committed. A subsequent write step could fail and roll back both the `available` change and the `version` increment.

This exercise uses the `SIMPLE` executor, not JDBC batching. With `ExecutorType.BATCH`, the immediate return value from an update method is not always the actual row count to check `== 1`; flush/batch results must be handled via their own mechanism.

## 3. Project Structure and Dependencies

```text
mybatis-optimistic-update/
├── pom.xml
└── src/main/
    ├── java/com/example/inventory/
    │   ├── InventorySnapshot.java
    │   ├── InventoryMapper.java
    │   ├── OptimisticConflictException.java
    │   ├── InventoryRepository.java
    │   └── Main.java
    └── resources/
        ├── mybatis-config.xml
        ├── schema.sql
        └── mappers/InventoryMapper.xml
```

POM for the example set:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>mybatis-optimistic-update</artifactId>
  <version>1.0-SNAPSHOT</version>
  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
  <dependencies>
    <dependency>
      <groupId>org.mybatis</groupId>
      <artifactId>mybatis</artifactId>
      <version>3.5.19</version>
    </dependency>
    <dependency>
      <groupId>com.h2database</groupId>
      <artifactId>h2</artifactId>
      <version>2.3.232</version>
      <scope>runtime</scope>
    </dependency>
  </dependencies>
  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
      </plugin>
    </plugins>
  </build>
</project>
```

Versions pin the example. Re-verify against the target driver/database when switching environments, especially regarding isolation, lock waits, and concurrency errors.

## 4. Schema and Initial Data

Create `schema.sql`:

```sql
CREATE TABLE inventory (
    tenant_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    available INTEGER NOT NULL CHECK (available >= 0),
    version BIGINT NOT NULL CHECK (version >= 0),
    PRIMARY KEY (tenant_id, product_id)
);

INSERT INTO inventory (tenant_id, product_id, available, version)
VALUES
    (7, 100, 10, 0),
    (9, 100, 99, 0);
```

The composite key and tenant predicate are enforced in every query. In a real application, tenant must originate from an authorized context, never merely a client-supplied value trusted blindly.

`version` is a non-null number. Every write path modifying data covered by the version contract must increment version accordingly; another script or job altering `available` while leaving `version` unchanged can break stale-snapshot detection.

## 5. Immutable Snapshot Model

Create `InventorySnapshot.java`:

```java
package com.example.inventory;

public record InventorySnapshot(
    Long tenantId,
    Long productId,
    Integer available,
    Long version
) {
    public InventorySnapshot {
        if (tenantId == null || tenantId <= 0) {
            throw new IllegalArgumentException("Invalid tenant id");
        }
        if (productId == null || productId <= 0) {
            throw new IllegalArgumentException("Invalid product id");
        }
        if (available == null || available < 0) {
            throw new IllegalArgumentException("Invalid available quantity");
        }
        if (version == null || version < 0) {
            throw new IllegalArgumentException("Invalid version");
        }
    }
}
```

The snapshot holds the version the caller read. Do not silently replace the snapshot's version with a fresh read right before writing, as doing so defeats checking whether the data changed since the user read it.

## 6. Mapper and Conditional Update SQL

Create `InventoryMapper.java`:

```java
package com.example.inventory;

import org.apache.ibatis.annotations.Param;

public interface InventoryMapper {
    InventorySnapshot findById(
        @Param("tenantId") long tenantId,
        @Param("productId") long productId
    );

    int updateIfVersionMatches(
        @Param("tenantId") long tenantId,
        @Param("productId") long productId,
        @Param("expectedVersion") long expectedVersion,
        @Param("newAvailable") int newAvailable
    );
}
```

Create `mappers/InventoryMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.inventory.InventoryMapper">
  <resultMap id="snapshotMap"
             type="com.example.inventory.InventorySnapshot"
             autoMapping="false">
    <constructor>
      <idArg column="tenant_id" javaType="java.lang.Long"/>
      <idArg column="product_id" javaType="java.lang.Long"/>
      <arg column="available" javaType="java.lang.Integer"/>
      <arg column="version" javaType="java.lang.Long"/>
    </constructor>
  </resultMap>

  <select id="findById" resultMap="snapshotMap">
    SELECT tenant_id, product_id, available, version
    FROM inventory
    WHERE tenant_id = #{tenantId}
      AND product_id = #{productId}
  </select>

  <update id="updateIfVersionMatches">
    UPDATE inventory
    SET available = #{newAvailable},
        version = version + 1
    WHERE tenant_id = #{tenantId}
      AND product_id = #{productId}
      AND version = #{expectedVersion}
  </update>
</mapper>
```

In this exercise, every accepted update increments version even if `newAvailable` equals the current value. Because version genuinely changes, the statement does not depend on how an engine interprets a no-op assignment when deciding whether the write took effect.

If business logic wants to skip no-op updates, design a separate rule and re-verify the meaning of affected row counts.

Optimistic locking does not mean the database takes no locks. UPDATE still acquires locks per the engine's mechanics and can wait on another transaction; the version condition detects stale snapshots when the statement is evaluated.

## 7. Handling Conflicts at the Transaction Boundary

Create `OptimisticConflictException.java`:

```java
package com.example.inventory;

public final class OptimisticConflictException extends RuntimeException {
    public OptimisticConflictException(
            long tenantId,
            long productId,
            long expectedVersion) {
        super(
            "Inventory is missing or version changed: tenant=" + tenantId
            + ", product=" + productId
            + ", expectedVersion=" + expectedVersion
        );
    }
}
```

The exception name reflects rejection by the snapshot condition; the message avoids claiming a single proven root cause.

Create `InventoryRepository.java`:

```java
package com.example.inventory;

import java.util.Objects;
import java.util.Optional;

import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.TransactionIsolationLevel;

public final class InventoryRepository {
    private final SqlSessionFactory factory;

    public InventoryRepository(SqlSessionFactory factory) {
        this.factory = Objects.requireNonNull(factory);
    }

    public Optional<InventorySnapshot> find(long tenantId, long productId) {
        try (SqlSession session =
                factory.openSession(TransactionIsolationLevel.READ_COMMITTED)) {
            InventorySnapshot result = session
                .getMapper(InventoryMapper.class)
                .findById(tenantId, productId);
            return Optional.ofNullable(result);
        }
    }

    public InventorySnapshot change(
            InventorySnapshot expected,
            int newAvailable) {
        Objects.requireNonNull(expected, "expected snapshot is required");
        if (newAvailable < 0) {
            throw new IllegalArgumentException("Quantity must not be negative");
        }

        long nextVersion = Math.addExact(expected.version(), 1L);
        InventorySnapshot next = new InventorySnapshot(
            expected.tenantId(),
            expected.productId(),
            newAvailable,
            nextVersion
        );

        try (SqlSession session =
                factory.openSession(TransactionIsolationLevel.READ_COMMITTED)) {
            try {
                int affected = session.getMapper(InventoryMapper.class)
                    .updateIfVersionMatches(
                        expected.tenantId(),
                        expected.productId(),
                        expected.version(),
                        newAvailable
                    );

                if (affected == 0) {
                    throw new OptimisticConflictException(
                        expected.tenantId(),
                        expected.productId(),
                        expected.version()
                    );
                }
                if (affected != 1) {
                    throw new IllegalStateException(
                        "Expected exactly one updated inventory row"
                    );
                }

                session.commit();
                return next;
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
}
```

Key points:

- Share the factory and repository; each operation gets its own session.
- The snapshot is a standalone object after the read session closes; do not hold a transaction open while the user decides what to edit.
- The new version is returned as a successful result only after commit succeeds without error.
- Any runtime failure enters the rollback branch rather than being turned into success.
- Affected-rows conflicts are separated from JDBC errors, timeouts, or commit errors.

`Math.addExact` prevents silent negative overflow of the Java version increment. A BIGINT column also has a bound; treat version overflow as an error rather than wrapping version back to 0.

## 8. MyBatis Configuration

Create `mybatis-config.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
  <settings>
    <setting name="defaultExecutorType" value="SIMPLE"/>
  </settings>
  <environments default="local">
    <environment id="local">
      <transactionManager type="JDBC"/>
      <dataSource type="POOLED">
        <property name="driver" value="org.h2.Driver"/>
        <property name="url"
                  value="jdbc:h2:mem:optimistic_inventory;DB_CLOSE_DELAY=-1"/>
        <property name="username" value="sa"/>
        <property name="password" value=""/>
      </dataSource>
    </environment>
  </environments>
  <mappers>
    <mapper resource="mappers/InventoryMapper.xml"/>
  </mappers>
</configuration>
```

The repository opens `READ_COMMITTED` sessions for the experiment. On other databases or isolation levels, contention may also surface as serialization failures or deadlocks per engine mechanics. Classify those errors separately when switching environments.

This exercise uses neither second-level cache nor plugins that inject optimistic locking; the SQL predicate and row count are observed directly.

## 9. Coordinating Two Tasks Reading the Same Version

Create `Main.java`:

```java
package com.example.inventory;

import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.sql.Connection;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import javax.sql.DataSource;

import org.apache.ibatis.datasource.pooled.PooledDataSource;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.jdbc.ScriptRunner;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public final class Main {
    private record Attempt(
        String name,
        long observedVersion,
        int proposedAvailable,
        boolean updated
    ) {
    }

    private Main() {
    }

    public static void main(String[] args) throws Exception {
        Resources.setCharset(StandardCharsets.UTF_8);
        SqlSessionFactory factory;
        try (Reader reader =
                Resources.getResourceAsReader("mybatis-config.xml")) {
            factory = new SqlSessionFactoryBuilder().build(reader);
        }

        DataSource source = factory.getConfiguration()
            .getEnvironment()
            .getDataSource();
        try {
            initializeSchema(source);
            InventoryRepository repository = new InventoryRepository(factory);
            verifyConcurrentUpdates(repository);
            verifyMissingRow(repository);
            System.out.println("Optimistic update: OK");
        } finally {
            if (source instanceof PooledDataSource pooled) {
                pooled.forceCloseAll();
            }
        }
    }

    private static void initializeSchema(DataSource source) throws Exception {
        try (Connection connection = source.getConnection();
             Reader reader = Resources.getResourceAsReader("schema.sql")) {
            ScriptRunner runner = new ScriptRunner(connection);
            runner.setAutoCommit(true);
            runner.setStopOnError(true);
            runner.setLogWriter(null);
            runner.runScript(reader);
        }
    }

    private static void verifyConcurrentUpdates(
            InventoryRepository repository) throws Exception {
        CountDownLatch bothRead = new CountDownLatch(2);
        CountDownLatch allowWrites = new CountDownLatch(1);
        ExecutorService workers = Executors.newFixedThreadPool(2);

        try {
            Future<Attempt> taskA = workers.submit(() ->
                attempt(repository, "A", 7, bothRead, allowWrites)
            );
            Future<Attempt> taskB = workers.submit(() ->
                attempt(repository, "B", 12, bothRead, allowWrites)
            );

            check(
                bothRead.await(5, TimeUnit.SECONDS),
                "Workers did not finish their reads"
            );
            allowWrites.countDown();

            Attempt a = taskA.get(10, TimeUnit.SECONDS);
            Attempt b = taskB.get(10, TimeUnit.SECONDS);
            check(a.observedVersion() == 0L, "A did not read version zero");
            check(b.observedVersion() == 0L, "B did not read version zero");

            int successes = (a.updated() ? 1 : 0) + (b.updated() ? 1 : 0);
            check(successes == 1, "Expected one success and one conflict");

            Attempt winner = a.updated() ? a : b;
            InventorySnapshot current = repository.find(7L, 100L).orElseThrow();
            check(current.version().equals(1L), "Version must advance once");
            check(
                current.available().equals(winner.proposedAvailable()),
                "The final value does not match the accepted writer"
            );

            InventorySnapshot otherTenant =
                repository.find(9L, 100L).orElseThrow();
            check(otherTenant.available().equals(99), "Other tenant was changed");
            check(otherTenant.version().equals(0L), "Other tenant version changed");

            System.out.println("Accepted writer: " + winner.name());
        } finally {
            workers.shutdownNow();
            check(
                workers.awaitTermination(5, TimeUnit.SECONDS),
                "Workers did not stop"
            );
        }
    }

    private static Attempt attempt(
            InventoryRepository repository,
            String name,
            int proposedAvailable,
            CountDownLatch bothRead,
            CountDownLatch allowWrites) throws Exception {
        InventorySnapshot snapshot = repository.find(7L, 100L).orElseThrow();
        bothRead.countDown();
        check(
            allowWrites.await(5, TimeUnit.SECONDS),
            "Write gate did not open"
        );

        try {
            repository.change(snapshot, proposedAvailable);
            return new Attempt(name, snapshot.version(), proposedAvailable, true);
        } catch (OptimisticConflictException expected) {
            return new Attempt(name, snapshot.version(), proposedAvailable, false);
        }
    }

    private static void verifyMissingRow(InventoryRepository repository) {
        InventorySnapshot missing = new InventorySnapshot(7L, 9999L, 0, 0L);
        try {
            repository.change(missing, 5);
            throw new IllegalStateException("A missing row was reported updated");
        } catch (OptimisticConflictException expected) {
            check(repository.find(7L, 9999L).isEmpty(), "Missing row was created");
        }
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new IllegalStateException(message);
        }
    }
}
```

Run from the POM directory, for example PowerShell:

```powershell
mvn compile org.codehaus.mojo:exec-maven-plugin:3.3.0:java "-Dexec.mainClass=com.example.inventory.Main"
```

Output looks like:

```text
Accepted writer: A
Optimistic update: OK
```

The winning writer could also be B. The verification does not depend on whether A or B runs faster; it only requires exactly one writer to be accepted and the final data to match that writer.

### What Do the Latches Guarantee?

Both tasks finish reading and close their read sessions before `allowWrites` opens. Because neither task has updated yet, both hold the same version 0.

Then they write using two independent sessions/transactions. The database determines execution order; the first writer to succeed advances the version so the stale-snapshot writer cannot overwrite it.

This simulates two overlapping edit attempts without holding a read transaction open while waiting on users. Never share one `SqlSession` between two workers.

## 10. Bugs This Test Must Catch

| Broken change | Expected verification outcome |
| --- | --- |
| Remove version condition from WHERE | Both writers can succeed; `successes` check fails |
| Keep WHERE version but do not increment version | Second writer can still match; `successes`/version check fails |
| Remove tenant from WHERE | Can update multiple rows or alter another tenant's data |
| Omit commit in repository | Final data or version fails to reflect the accepted write |
| Swallow affected rows by always returning success | Loser is not distinguished; `successes` check fails |
| Turn every exception into conflict | Can mask JDBC/schema errors; test must let unexpected errors surface |

Both `Future.get` and latches have timeouts so a coordination bug does not hang the program indefinitely. These timeouts serve the test harness and do not replace database timeouts in real applications.

## 11. On Conflict, What Must the Caller Do?

For setting an absolute value from an edit screen:

1. Report that the data changed or no longer meets the update condition.
2. Re-read the current state per the caller's permissions.
3. Let the user reconcile or recompute the business action.
4. Resubmit the request with the new version once intent is confirmed.

Do not simply fetch the new version and blindly resubmit the same old value just "to make the update succeed". That can turn a detected conflict into an overwrite that destroys someone else's change.

An extra read query after 0 affected rows can help diagnose whether the record disappeared or the version changed, though data can still change between the two statements. Do not treat that follow-up read as atomic proof of every cause.

In an API, version can be returned alongside data or mapped into a conditional mechanism like ETag/If-Match per design. Regardless of how it is expressed at the transport layer, the final check must still be enforced in the database write statement.

## 12. Distinguishing Inventory Adjustments from Stock Deduction

This exercise models an administrator setting an absolute quantity from a snapshot. An order workflow deducting `quantity` may fit a different atomic statement:

```sql
UPDATE inventory
SET available = available - ?,
    version = version + 1
WHERE tenant_id = ?
  AND product_id = ?
  AND available >= ?
```

This statement enforces sufficient stock and performs the deduction directly in the database. Here, 0 affected rows can also mean insufficient stock, not only a stale version.

Whether an expected-version predicate is also included depends on the business contract. Do not apply a single generic conflict handler to every UPDATE merely because they touch the same inventory table.

Crucially, every write path must participate in the chosen version discipline. If a stock-deduction operation fails to increment version while an absolute-set operation relies on version, a stale snapshot can fail to notice that change.

## 13. Multi-Step Transactions, Retries, and Observability

If an audit log or related data must also be written after the UPDATE succeeds, place them in the same session/transaction when atomicity is required. Test that a failure in the later step rolls back both `available` and `version`.

With Spring integration, use the transaction manager for the right datasource and inspect affected rows inside the business method; do not call manual commit via `SqlSessionTemplate`.

Separate failure classes:

- Predicate conflict: 0 affected rows per contract.
- Deadlock/serialization failure: database concurrency error, which may warrant replaying the whole transaction per policy.
- Timeout/connection loss: outcome is indeterminate and requires status reconciliation, never assumed uncommitted.
- Validation/constraint violation: data or business-rule error, never fixed by blind retries.

Retries require bounded attempts, backoff, and appropriate idempotency. For absolute-value updates from a snapshot, user intent typically needs resolution rather than retrying until an overwrite succeeds.

Track attempt counts, accepted updates, 0-affected-rows counts, SQL errors, and lock waits by business operation. A high conflict rate may indicate hot rows or poorly scoped operations; it does not by itself prove database malfunction.

## 14. Completion Criteria

The exercise meets requirements when:

- SQL checks and increments version within a single UPDATE.
- Only one writer using the initial version is accepted in the test.
- Final value and version are re-read in a fresh session and match the committed write.
- Other tenants' records remain untouched.
- Zero affected rows and execution errors are handled distinctly.
- Worker sessions/transactions are independent and closed properly.
- Conflict-handling policy never silently turns into overwriting newer data.

The version column provides a compare-and-increment mechanism; affected row counts tell the application whether that condition was accepted. Complete correctness also depends on the commit boundary, every participating write path, and how callers handle stale snapshots.
