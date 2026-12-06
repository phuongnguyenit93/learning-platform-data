# Transaction Manager JDBC, MANAGED, and Management Boundaries

## 1. Transaction Configuration Is an Ownership Decision

A business flow may require multiple SQL statements to succeed together or fail together. To guarantee this, the application must define who starts the transaction, who decides commit/rollback, and who ends connection usage.

In the **Configuration** chapter of the **MYBATIS** module, the `<transactionManager>` element chooses how MyBatis interacts with transactions. The two important built-in aliases are `JDBC` and `MANAGED`.

MyBatis allows Java applications to write SQL explicitly and map parameters and results consistently. Transaction configuration places those SQL statements inside the right business boundaries; valid SQL and resultMaps can still leave partial data if transaction management authority is split incorrectly.

The core difference is:

- **JDBC:** MyBatis uses JDBC's transaction mechanism and can invoke commit/rollback on the connection according to the session lifecycle.
- **MANAGED:** MyBatis delegates completing the database transaction to an external manager. MyBatis's MANAGED transaction implementation does not invoke JDBC commit/rollback itself.

Choosing `MANAGED` does not create an external manager. Without a mechanism that actually begins and ends the transaction, this configuration name does not guarantee atomicity.

## 2. Distinguishing Three Layers Often Loosely Called Transaction Manager

| Layer | Typical Components | Responsibility |
| --- | --- | --- |
| MyBatis | `TransactionFactory`, `Transaction` | Creates and uses MyBatis's transaction abstraction |
| JDBC | `Connection` | Executes operations such as auto-commit, commit, rollback, isolation |
| Framework or container | Spring transaction manager, JTA/container transaction service | Establishes and coordinates external transaction boundaries |

In MyBatis XML:

```xml
<transactionManager type="JDBC"/>
```

`type="JDBC"` is an alias for `JdbcTransactionFactory`, not a Spring bean named JDBC. Similarly, `MANAGED` is an alias for `ManagedTransactionFactory`, not a shorthand that automatically enables JTA or `@Transactional`.

The corresponding classes are:

| Alias | Factory | Created Transaction Object |
| --- | --- | --- |
| `JDBC` | `org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory` | `JdbcTransaction` |
| `MANAGED` | `org.apache.ibatis.transaction.managed.ManagedTransactionFactory` | `ManagedTransaction` |

The `<transactionManager>` element itself chooses how MyBatis works with transactions; business boundaries must still be expressed in application code or framework/container configuration.

## 3. Comparing JDBC and MANAGED Behavior

| Aspect | JDBC | MANAGED |
| --- | --- | --- |
| Who decides transaction completion in the intended model? | The application via the MyBatis session | An external transaction manager |
| Does MyBatis call JDBC commit/rollback via the transaction object? | Yes, when the corresponding execution conditions are met | No; these operations on `ManagedTransaction` do not perform JDBC commit/rollback |
| Auto-commit request when opening a session | Applied by MyBatis's JDBC mechanism when acquiring the connection appropriately | Not used by `ManagedTransaction` to set auto-commit mode itself |
| Default connection closing behavior | Connection is closed/returned per JDBC and data source mechanism | `ManagedTransaction` still closes the connection by default on completion |
| Notable option | `skipSetAutoCommitOnClose` in supported versions | `closeConnection` |
| Typical context | Plain MyBatis with local transactions | Environments with a container or external manager actually managing transactions |
| Automatically creates distributed transactions? | No | No |

This table describes the responsibility of the transaction implementation, which does not mean every call to `SqlSession.commit()` or `SqlSession.rollback()` does nothing when `MANAGED` is selected. Session-level calls also involve the executor, batching, and cache; this is analyzed separately.

## 4. JDBC: Transactions Controlled Through the MyBatis Session

### 4.1. Basic Configuration

Example plain MyBatis configuration using in-memory H2:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
  <environments default="local">
    <environment id="local">
      <transactionManager type="JDBC"/>
      <dataSource type="UNPOOLED">
        <property name="driver" value="org.h2.Driver"/>
        <property name="url"
                  value="jdbc:h2:mem:transaction_demo;DB_CLOSE_DELAY=-1"/>
        <property name="username" value="sa"/>
        <property name="password" value=""/>
      </dataSource>
    </environment>
  </environments>

  <mappers>
    <mapper resource="mapper/ReservationMapper.xml"/>
  </mappers>
</configuration>
```

Required dependencies are MyBatis and the H2 JDBC driver at project-selected versions. Empty credentials and an unpooled data source in this example are solely for local learning.

In this configuration, `Environment` pairs the data source with the JDBC transaction factory. When a session needs data access, the transaction mechanism acquires a connection and applies appropriate options, including auto-commit mode and isolation level if requested.

### 4.2. Disabling Auto-Commit to Group Multiple Statements

```java
try (SqlSession session = factory.openSession(false)) {
    try {
        // Mapper calls for the same unit of work.
        session.commit();
    } catch (RuntimeException failure) {
        session.rollback();
        throw failure;
    }
}
```

`false` disables auto-commit in this JDBC session-opening call. Changes are committed when work succeeds and `commit` is called along the proper flow.

`factory.openSession()` by default also opens a session with auto-commit disabled in standard MyBatis factory usage. Writing `false` explicitly helps make the example's intent clear to readers.

Conversely, opening `openSession(true)` prevents grouping multiple write statements into an atomic transaction under the model above. A statement already auto-committed cannot be undone by a subsequent rollback of the unit of work.

### 4.3. Commit Does Not Happen Just Because a Session Closes

`close()` ends session usage and cleans up resources per the chosen mechanism. Do not rely on `close()` in place of an explicit commit decision for a write operation.

In standard JDBC usage, MyBatis handles discarding uncommitted changes according to session state on close, yet business code should still express commit and rollback branches explicitly. Avoid depending on an implicit cleanup path to express business logic.

At the same time, do not perform arbitrary direct operations on `Connection` assuming MyBatis tracks all of them like Mapper calls. Splitting management authority across layers easily corrupts change tracking and transaction completion.

## 5. JDBC Example: Deducting Inventory and Creating a Reservation

### 5.1. Invariant to Preserve

A reservation request must perform two actions:

1. Decrement available inventory of the product if sufficient stock remains.
2. Insert the reservation record.

If inserting the reservation fails, inventory must not remain permanently decremented. Both SQL statements must reside within one transaction.

Illustrative schema, created beforehand in the test database:

```sql
CREATE TABLE inventory (
    sku VARCHAR(50) PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE reservation (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(50) NOT NULL REFERENCES inventory(sku),
    units INTEGER NOT NULL CHECK (units > 0)
);

INSERT INTO inventory (sku, available)
VALUES ('KEYBOARD', 10);
```

### 5.2. Mapper

```java
package com.example.persistence;

import org.apache.ibatis.annotations.Param;

public interface ReservationMapper {
    int decreaseStock(
        @Param("sku") String sku,
        @Param("units") int units
    );

    int insertReservation(
        @Param("reservationId") long reservationId,
        @Param("sku") String sku,
        @Param("units") int units
    );

    Integer findAvailable(@Param("sku") String sku);
}
```

Resource `mapper/ReservationMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.persistence.ReservationMapper">
  <update id="decreaseStock">
    UPDATE inventory
    SET available = available - #{units}
    WHERE sku = #{sku}
      AND available &gt;= #{units}
  </update>

  <insert id="insertReservation">
    INSERT INTO reservation (id, sku, units)
    VALUES (#{reservationId}, #{sku}, #{units})
  </insert>

  <select id="findAvailable" resultType="java.lang.Integer">
    SELECT available
    FROM inventory
    WHERE sku = #{sku}
  </select>
</mapper>
```

The stock condition is checked right inside the update statement. The application must inspect the affected row count to know whether stock was reserved.

### 5.3. Service Owning the Transaction Boundary

```java
package com.example.service;

import java.util.Objects;
import com.example.persistence.ReservationMapper;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class ReservationService {
    private final SqlSessionFactory factory;

    public ReservationService(SqlSessionFactory factory) {
        this.factory = Objects.requireNonNull(factory);
    }

    public void reserve(long reservationId, String sku, int units) {
        Objects.requireNonNull(sku, "sku");
        if (sku.trim().isEmpty() || units <= 0) {
            throw new IllegalArgumentException("Invalid SKU or unit count");
        }

        try (SqlSession session = factory.openSession(ExecutorType.SIMPLE, false)) {
            try {
                ReservationMapper mapper =
                    session.getMapper(ReservationMapper.class);

                if (mapper.decreaseStock(sku, units) != 1) {
                    throw new IllegalStateException("Insufficient stock or SKU does not exist");
                }

                if (mapper.insertReservation(reservationId, sku, units) != 1) {
                    throw new IllegalStateException("Failed to create reservation");
                }

                session.commit();
            } catch (RuntimeException failure) {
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

The example selects `ExecutorType.SIMPLE` so row counts returned from each write can be checked directly. If switching to batch, evaluate results after batch execution instead of keeping assumptions about immediate row counts.

If the first reservation of two units succeeds, available stock drops from `10` to `8`. If another call reuses an existing reservation ID, the insert can fail after the stock decrement has executed. Rollback must restore available stock to its level prior to the failed call.

Connection errors right at commit time can leave the application uncertain of the final outcome in the database. For retryable business operations, define rules for reservation IDs and idempotency; do not blindly retry the whole task ignoring the possibility that the prior attempt already committed.

## 6. MANAGED: Delegating Transaction Completion Externally

### 6.1. Configuration Expressing Integration Intent

Example environment using a container-supplied DataSource via JNDI:

```xml
<environments default="container">
  <environment id="container">
    <transactionManager type="MANAGED">
      <property name="closeConnection" value="false"/>
    </transactionManager>

    <dataSource type="JNDI">
      <property name="data_source" value="java:comp/env/jdbc/AppDS"/>
    </dataSource>
  </environment>
</environments>
```

This is an excerpt to place inside a complete configuration, not a standalone XML file. The JNDI name and connection policy must match the actual container.

This configuration is suitable only when an external party actually:

- Establishes a transaction wrapping the unit of work.
- Provides a connection or connection proxy participating in that transaction.
- Decides commit/rollback when the unit of work ends.
- Manages resource termination per its designed policy.

Simply changing `type="JDBC"` to `type="MANAGED"` on an ordinary data source does not create those capabilities.

### 6.2. What Does ManagedTransaction Not Do?

In MyBatis's built-in MANAGED implementation, commit/rollback operations on the transaction object do not call JDBC commit/rollback.

Nor does it use the session-open auto-commit argument to set auto-commit mode on the connection like the JDBC mechanism. Therefore:

```java
factory.openSession(false);
```

is not sufficient proof that a MANAGED configuration has a multi-statement transaction with auto-commit disabled.

If the data source returns a normal auto-commit connection and there is no external transaction manager, the inventory decrement may already be committed before the reservation insert fails. Calling rollback via MANAGED will not undo that change.

### 6.3. The Boundary Lies in the External Manager

The intended flow is:

```mermaid
sequenceDiagram
    participant O as External transaction manager
    participant A as Unit of work
    participant M as MyBatis with MANAGED
    participant D as DataSource or managed connection
    O->>A: Begin transaction scope
    A->>M: Execute Mappers
    M->>D: Acquire connection participating in current scope
    M->>D: Execute SQL
    A-->>O: Finish with success or error
    O->>D: Commit or roll back transaction via integration mechanism
```

The exact cleanup sequence of session and connection handles depends on the integration layer. What matters is that one clear mechanism owns the decision to finalize the data transaction.

This lesson does not fabricate container `begin/commit` calls using nonexistent MyBatis methods. APIs establishing external transactions must come from the integration environment in use.

## 7. What Does closeConnection Control?

`closeConnection` on `ManagedTransactionFactory` controls whether `ManagedTransaction.close()` closes the connection.

| Value | Expected ManagedTransaction Behavior on Close | Thing to Confirm |
| --- | --- | --- |
| `true` | Calls close on the held connection | Container/data source permits the application to close the handle that way |
| `false` | Does not call close on that connection | External party truly owns closing and releasing resources |

The default value is `true`. The name MANAGED does not mean MyBatis automatically leaves all connection handles for the container to close later.

Do not set `false` just to silence a connection-closing error without knowing who will clean up resources. Without an alternate owner, connections can stay held and gradually exhaust the pool.

Conversely, many managed environments return connection proxies and require the application to close handles after use; calling close there does not necessarily close the physical connection immediately or break the global transaction. Choose the value based on the data source/container contract, not mechanically from the option name.

`closeConnection` does not toggle commit, set isolation, or replace timeout configuration.

## 8. Why Can SqlSession.commit with MANAGED Not Be Called Completely No-Op?

Distinguish two call layers:

1. `SqlSession.commit()` passes through the executor and MyBatis components.
2. The `Transaction` object handles transaction finalization at the connection layer.

With MANAGED, `ManagedTransaction`'s commit does not call JDBC commit. However, calling commit at the session level can still flush batch updates and affect MyBatis cache state.

Similarly, session-level rollback can clear state or discard unsent batch commands, even though physical rollback in `ManagedTransaction` does not call JDBC rollback.

Practical implications:

- Do not use `session.commit()` to replace the container's commit decision.
- Do not use `session.rollback()` as proof that SQL already sent to the database was rolled back under MANAGED.
- Do not manually insert commit/rollback calls in helper layers inside an externally managed flow.
- Let the integration layer coordinate flushing, caching, and session lifecycle aligned with the external transaction.

If a second-level cache is present, an accurate integration mechanism is even more critical so cache lifecycle is not mistaken for when the database transaction actually finalized. Do not enable extra caching to mask or work around transaction boundary bugs.

## 9. Closing Connections, Auto-Commit, and Pooling Are Distinct Concepts

### 9.1. close Often Means Returning a Handle to the Pool

When using a pooled data source, calling `Connection.close()` usually returns the logical connection to the pool. It does not necessarily close the socket or physical connection to the server immediately.

Thus, MyBatis closing the connection can be a necessary resource-release step. Do not omit close trying to "reuse the connection"; the pool is already responsible for reusing resources per its contract.

### 9.2. JDBC May Restore Auto-Commit on Close

In the `JdbcTransaction` flow, MyBatis normally restores the connection to auto-commit upon completion if needed, before closing/returning the connection. This is connection-state cleanup, not a substitute for business commit decisions.

In MyBatis versions that support it, the following option skips that reset step:

```xml
<transactionManager type="JDBC">
  <property name="skipSetAutoCommitOnClose" value="true"/>
</transactionManager>
```

Use only when you understand your driver and pool behavior. Do not enable out of habit to "go faster" without determining which component is responsible for resetting connection state before reuse.

### 9.3. Passing an Existing Connection Does Not Automatically Change Ownership Policy

`SqlSessionFactory` provides ways to open a session from a caller-supplied `Connection`. That does not prove MyBatis will skip commit, rollback, and close on that connection.

Behavior still depends on the transaction factory and integration mechanism used. Do not grab a connection from an external transaction and open a JDBC session on it just to "share," unless resource-termination ownership is clearly established.

## 10. MyBatis–Spring Uses Its Own Integration Mechanism

A common mistake is seeing `@Transactional` and switching XML to `MANAGED`. MyBatis–Spring provides `SpringManagedTransactionFactory`, which differs from the `ManagedTransactionFactory` built into MyBatis core.

In standard Spring configuration, `SqlSessionFactoryBean` builds the factory using the Spring-supplied data source and integration transaction factory. Effective environment configuration is determined there; do not infer that `<transactionManager>` in XML has the final say as it does when using plain `SqlSessionFactoryBuilder`.

Components have distinct roles:

| Component | Role in Standard Spring Integration |
| --- | --- |
| `SqlSessionFactoryBean` | Builds the factory with Spring-supplied components |
| `SpringManagedTransactionFactory` | Connects MyBatis transaction lifecycle with Spring's mechanism |
| `SqlSessionTemplate` | Coordinates session usage according to Spring integration |
| Spring transaction manager | Manages transactions matching the configured data source/mechanism |
| `@Transactional` | Declares transaction boundaries and attributes at the application layer |

With a local JDBC data source, projects typically use a Spring JDBC transaction manager such as `DataSourceTransactionManager`. For global transactions coordinated by JTA, the integration mechanism and transaction manager must fit JTA. MyBatis core's `MANAGED` does not replace those choices.

A service using a Spring-managed Mapper may look like:

```java
@Service
public class SpringReservationService {
    private final ReservationMapper mapper;

    public SpringReservationService(ReservationMapper mapper) {
        this.mapper = mapper;
    }

    @Transactional
    public void reserve(long reservationId, String sku, int units) {
        if (units <= 0) {
            throw new IllegalArgumentException("Unit count must be positive");
        }
        if (mapper.decreaseStock(sku, units) != 1) {
            throw new IllegalStateException("Insufficient stock");
        }
        if (mapper.insertReservation(reservationId, sku, units) != 1) {
            throw new IllegalStateException("Failed to create reservation");
        }
    }
}
```

This is an illustrative body assuming Mapper, data source, transaction manager, and appropriate executor are configured. Do not call `session.commit`, `rollback`, or `close` on `SqlSessionTemplate` in this service.

Calls must pass through the established Spring transaction mechanism. Account for self-invocation, methods not covered by proxies, and rollback rules per exception type. An annotation appearing in source code does not prove transactions are active.

## 11. Configurations That Feel Transactional but Are Actually Wrong

| Scenario | Why Wrong or Insufficient? | How to Re-establish Boundaries |
| --- | --- | --- |
| Choosing MANAGED with a plain data source and no external manager | MyBatis does not invoke JDBC commit/rollback in place of the missing manager | Use plain JDBC or configure complete external integration |
| Using JDBC with auto-commit enabled for a two-step business flow | The first statement may commit before the second fails | Disable auto-commit and use one shared transaction |
| Each repository opens and commits its own session | Operations do not belong to the same transaction | Coordinate the session in the service or use a transaction framework |
| A helper commits on a caller-passed session | Prematurely commits outer work's changes too | Unit-of-work owner decides commit |
| Setting `closeConnection=false` with nobody closing the connection | Missing resource-release owner | Verify lifecycle contract and actual close location |
| Opening a second factory/session inside a Spring service | Can detach from the session and transaction used by Spring Mappers | Use the intended integration config and factory |
| Seeing `@Transactional` and assuming all databases roll back together | Multiple data sources require an appropriate coordination mechanism | Identify managers, data sources, and participating resources |
| Calling rollback after a network error at commit and assuming nothing saved | Commit outcome may be undetermined from client view | Reconcile business state and design proper retries |

The database must also support transactions for the table types and operations used. Do not assume rollback conclusions apply to all DDL or every storage engine without checking DBMS rules.

## 12. Verifying Transactions via Post-Completion Data

Do not merely check that `commit()` or `rollback()` was called. What must be proven is the observable data state after the transaction ends.

For the reservation example, organize these cases:

1. **Success:** both stock decrement and reservation insert are visible after work completes.
2. **Insufficient stock:** no new reservation exists and stock is unchanged.
3. **Insert failure after update:** reuse an existing reservation ID to trigger a constraint failure, then confirm stock was not reduced by the failed call.
4. **Two concurrent requests:** use separate sessions/connections to verify conditional updates prevent overselling.
5. **Failure path:** after repeated failures, the pool still yields connections to new tasks.

Read verification data from a new session or an appropriately isolated transaction scope. Never use an object sitting in local cache as proof changes committed to the database.

With MANAGED, tests must run through the real manager/container: start the outer scope, execute Mappers, trigger an error, let the manager end the transaction, and re-read data in a fresh scope. Spinning up a MANAGED factory in a plain test without a manager does not test the integration guarantee.

You can inspect the effective transaction factory class:

```java
String transactionFactoryType = factory.getConfiguration()
    .getEnvironment()
    .getTransactionFactory()
    .getClass()
    .getName();

System.out.println(transactionFactoryType);
```

This helps detect misconfiguration. It does not prove an external transaction has started or a connection was enlisted in a global transaction.

## 13. Process for Choosing a Mechanism in a Project

### Step 1: Identify Who Owns the Unit of Work

If a plain Java app opens sessions itself and wants to decide commit/rollback for one JDBC database, `JDBC` is usually the direct choice.

If a container manages transactions, check the container's API/mechanism and data source contract before choosing MANAGED or the corresponding integration layer.

If using Spring, follow the project's established MyBatis–Spring mechanism and verify the effective transaction manager.

### Step 2: Identify Who Owns the Connection

Document where connections come from, what close means on the handle, and who is responsible for final release. Choose `closeConnection=false` only when actual ownership requires it.

### Step 3: Identify the Atomic Scope

Related Mappers must participate in the intended transaction scope. Multiple statements inside the same Java method are not enough if each statement runs in its own separately opened session.

### Step 4: Test the Failure Path

Trigger a failure after the first write operation and verify data afterward. That evidence outweighs merely seeing logs that the factory initialized.

### Step 5: Separate Systems Outside JDBC Transactions

Emails, HTTP calls, and external notifications are not automatically rolled back by JDBC. If data and events must stay consistent, design an appropriate mechanism such as an outbox instead of assuming MANAGED handles all side effects.

## 14. Reinforcement Exercises

### Exercise 1: Evaluating MANAGED Without a Container

A console program chooses MANAGED, uses an auto-commit JDBC connection, and has no external manager. After an UPDATE succeeds, an INSERT fails. Does calling `session.rollback()` guarantee undoing the UPDATE?

**Hint:** no. ManagedTransaction does not call JDBC rollback; moreover, the UPDATE may already have auto-committed.

### Exercise 2: Distinguishing closeConnection from Commit

Does setting `closeConnection=false` cause MANAGED to start keeping multiple SQL statements in one transaction?

**Hint:** no. The option only affects ManagedTransaction's close call; transaction boundaries and connection mode still must be managed by the responsible party.

### Exercise 3: Finding Rollback Evidence

In the reservation example, describe a scenario where the stock decrement runs but the reservation insert fails, along with how to verify data afterward.

**Hint:** prepare an existing reservation ID, call again with that ID, let the transaction finish on the error branch, then use a new session to read stock and reservation count. Stock must equal its value before the failed call.

### Exercise 4: Distinguishing the Two MANAGED Classes

Is MyBatis core's `ManagedTransactionFactory` the same as `SpringManagedTransactionFactory`? Should you switch XML to MANAGED to fix any `@Transactional` bug?

**Hint:** these are different classes. Inspect MyBatis–Spring configuration, factory, data source, transaction manager, and proxy invocation path first.

### Exercise 5: Understanding Session-Level Commit

With MANAGED and the batch executor, `SqlSession.commit()` does not call JDBC commit. Can you conclude this call has no effect at all?

**Hint:** no. The session/executor layer still performs work such as flushing batches and managing caches. Let the integration layer coordinate lifecycle properly rather than calling manually by guesswork.

## 15. Key Takeaways

`JDBC` and `MANAGED` express two divisions of responsibility. JDBC fits when plain MyBatis drives local transactions via sessions; MANAGED delegates database transaction completion to an external manager that genuinely exists outside.

Managing commit/rollback and managing close are related but distinct decisions. Always identify the transaction owner, the connection owner, and the scope of Mappers participating together in the work.

In applications using Spring or a container, use the right integration layer and verify the effective configuration. Final conclusions must rest on data observed after both success and failure paths, not just the transaction manager name in XML.