# Auditing Limitations When Bypassing the Entity Save Pipeline

## 1. Goal and scope

In the **Auditing** chapter of the **Spring Data Commons** module, this lesson explains why an operation can update data successfully while the modifier and modification timestamp fields remain unchanged.

After this lesson, you should be able to:

- Distinguish auditing metadata from the mechanism that actually populates it.
- Identify write paths that do not traverse the entity lifecycle.
- Decide between saving an entity and issuing a direct update with explicit metadata.
- Evaluate the behavior of JPA, JDBC, R2DBC, and MongoDB individually.
- Verify persisted data rather than only observing in-memory objects or affected row counts.

The running scenario is closing a support ticket. The system stores status, creator, creation time, last modifier, and last modification time. When optimizing the close operation into a direct update statement, the developer must uphold the published metadata contract.

## 2. Metadata does not automatically track every database change

Spring Data Commons provides shared abstractions:

| Component | Role |
|---|---|
| `@CreatedBy`, `@CreatedDate` | Describes creation metadata |
| `@LastModifiedBy`, `@LastModifiedDate` | Describes most recent modification metadata |
| `AuditorAware<T>` | Provides identity for synchronous auditing |
| `ReactiveAuditorAware<T>` | Provides identity for reactive auditing |
| `DateTimeProvider` | Provides timestamps for auditing infrastructure |

These components must be wired into the store's auditing infrastructure. Adding annotations to a class alone is not enough. See [Spring Data Commons: Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html).

An audited write path can be pictured like this:

```text
Operation modifies entity
    -> store-supported lifecycle/callback
    -> populates audit metadata on entity
    -> persists entity state
    -> completes operation or transaction
```

Another write path looks like this:

```text
Update statement + parameters
    -> database updates directly
    -> no per-entity metadata population step
```

Along the second path, the database knows only the values passed in the write command, plus any database-level mechanisms if configured. It does not inspect Java annotations to look up the current user.

**Guiding principle:** identify the execution path of a write operation before concluding whether auditing annotations take effect.

## 3. Classify the write path before choosing a solution

| Write path | What to verify |
|---|---|
| Saving an entity through a store repository | Auditing is enabled, mapping is valid, and the save path integrates auditing |
| Managed JPA entity mutated inside a transaction | Auditing listener is configured; provider triggers update lifecycle on flush |
| JPQL bulk update or native SQL update | Whether the statement explicitly writes metadata; whether held entity state remains valid |
| Modifying query in Spring Data JDBC | Audit columns must appear in the SQL statement if they should change |
| Direct SQL via `JdbcTemplate` or `DatabaseClient` | Which component handles actor, timestamp, and concurrency control |
| Conditional update in MongoDB | Do not infer save-path auditing simply because the API still belongs to Spring Data |
| Scripts, migrations, or other apps writing to the same database | Whether the metadata contract is implemented on that write path |

This table is for analysis; it does not replace the API contract of the specific store and version in use.

Method names alone are also insufficient to tell. A custom repository fragment might load an entity and save it, or simply execute SQL. Residing in the same repository does not mean every method traverses the same callback chain.

Similarly, `saveAll` taking multiple entities and a conditional bulk update are two different mechanisms. Batch size does not decide whether auditing runs; the underlying execution mechanism does.

## 4. JPA example: entity mutation vs. direct update

### 4.1. Illustrative model

The JPA examples below assume the application has datasource, repository, and auditing configured properly, including `@EnableJpaAuditing`, a `String`-typed auditor source, and the corresponding listener. See [Spring Data JPA: Auditing](https://docs.spring.io/spring-data/jpa/reference/auditing.html).

The entity uses Jakarta Persistence; this model is specific to JPA:

~~~java
import java.time.Instant;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EntityListeners;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.jpa.domain.support.AuditingEntityListener;

@Entity
@Table(name = "ticket")
@EntityListeners(AuditingEntityListener.class)
public class Ticket {

    @Id
    @GeneratedValue
    private Long id;

    private String status;

    @Version
    private long version;

    @CreatedBy
    @Column(name = "created_by", updatable = false)
    private String createdBy;

    @CreatedDate
    @Column(name = "created_at", updatable = false)
    private Instant createdAt;

    @LastModifiedBy
    @Column(name = "modified_by")
    private String modifiedBy;

    @LastModifiedDate
    @Column(name = "modified_at")
    private Instant modifiedAt;

    protected Ticket() {
    }

    public Ticket(String status) {
        this.status = status;
    }

    public void close() {
        this.status = "CLOSED";
    }
}
~~~

`updatable = false` controls JPA update mapping for that column. It does not stop a SQL script with write privileges from altering that column. If database-level enforcement is needed, design it in the database as well.

### 4.2. Entity mutation path

In a service injected with `TicketRepository repository`:

~~~java
import org.springframework.transaction.annotation.Transactional;

@Transactional
public void closeThroughEntity(Long id) {
    Ticket ticket = repository.findById(id)
            .orElseThrow(() ->
                    new IllegalArgumentException("Ticket not found"));

    ticket.close();
}
~~~

If the entity is managed inside this JPA transaction, changes can be synchronized via dirty checking. An explicit `save` call is not strictly required to trigger a JPA update.

When an actual change is persisted, configured auditing participates through the JPA lifecycle. What matters is whether the lifecycle runs, rather than searching the service for the keyword `save`.

Do not treat a service call that leaves state unchanged as proof that a SQL update or a new audit timestamp will occur. A policy to "record every request to close a ticket" differs from "record the most recent modifier of ticket state."

### 4.3. Direct update path

~~~java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface TicketRepository
        extends JpaRepository<Ticket, Long> {

    @Modifying
    @Query("""
        update Ticket t
           set t.status = :status
         where t.id = :id
        """)
    int changeStatusDirect(
            @Param("id") Long id,
            @Param("status") String status);
}
~~~

This method must be invoked inside an appropriate write transaction. It sends a JPQL update directly without loading each ticket and calling `close()`.

Suppose the data before the operation is:

| Property | Value |
|---|---|
| `status` | `OPEN` |
| `modifiedBy` | `user-a` |
| `modifiedAt` | `t0` |

User `user-b` calls `changeStatusDirect(id, "CLOSED")`. Without an additional database mechanism, the query only requests changing `status`. There is no reason to expect the two audit columns to automatically switch to `user-b` and `t1`.

Returning `1` only tells you the query affected one row. It does not prove audit metadata was updated properly.

## 5. When choosing direct updates, make the metadata contract explicit

You can keep direct updates if you intentionally include the columns that need updating in the query.

Add the following method to the JPA repository above:

~~~java
@Modifying(
        flushAutomatically = true,
        clearAutomatically = true)
@Query("""
    update Ticket t
       set t.status = :status,
           t.modifiedBy = :actorId,
           t.modifiedAt = :modifiedAt,
           t.version = t.version + 1
     where t.id = :id
       and t.version = :expectedVersion
    """)
int changeStatusWithAudit(
        @Param("id") Long id,
        @Param("status") String status,
        @Param("actorId") String actorId,
        @Param("modifiedAt") java.time.Instant modifiedAt,
        @Param("expectedVersion") long expectedVersion);
~~~

In a service injected with the repository, `java.time.Clock clock`, and the application's `currentActor` component:

~~~java
@Transactional
public void closeDirect(
        Long id,
        long expectedVersion) {

    String actorId = currentActor.requireActorId();
    java.time.Instant modifiedAt = clock.instant();

    int changed = repository.changeStatusWithAudit(
            id,
            "CLOSED",
            actorId,
            modifiedAt,
            expectedVersion);

    if (changed != 1) {
        throw new org.springframework.dao.OptimisticLockingFailureException(
                "Ticket missing or version changed");
    }
}
~~~

`currentActor.requireActorId()` is an illustrative contract: return a valid identifier from the application's authentication source or fail. It is not a built-in Spring Data API. `Clock` must likewise be supplied by the application.

Decisions made in this example:

- Write only modifier and modification time; preserve creation metadata intact.
- Include actor and timestamp in the same statement that updates status.
- Check the expected version and increment version right inside the statement.
- If exactly one ticket is not updated, abort the operation under the chosen error policy.

A count of `0` may happen either because the ID does not exist or because the version changed. The example groups both cases into one exception; if business logic must distinguish them, design an explicit check flow.

This is **explicit metadata writing**. The query does not suddenly cause the auditing listener to be invoked. This approach must be maintained whenever audit fields are added or identity/time rules change.

If an application mixes automatic auditing with direct queries, standardize the actor source and time convention. Having one path use the application clock and another use database time can produce timestamps that are hard to compare.

## 6. JPA also involves the persistence context and versions

### 6.1. In-memory entities may become stale

After a bulk update, an entity loaded earlier may still hold stale state inside the persistence context. Reading again through the same context can skew verification results.

`flushAutomatically` requests a flush before running the modifying query; `clearAutomatically` requests clearing afterward. Clearing affects the persistence context, not just the updated ticket. Detached objects are no longer tracked by dirty checking as before.

Therefore, these two options must align with transaction boundaries. Do not continue mutating an old reference assuming changes will automatically persist.

See [Spring Data JPA: Modifying Queries](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html#jpa.modifying-queries).

### 6.2. Auditing and optimistic locking are separate responsibilities

Having `modifiedAt` does not mean lost updates are prevented. With JPA bulk updates, do not rely on `@Version` to inject a version predicate automatically as per-entity updates do; the example above checks and increments version explicitly.

The specification also states that bulk updates do not automatically synchronize the persistence context with results. See [Jakarta Persistence 3.2, Bulk Update and Delete Operations](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2#bulk-update-and-delete-operations).

Consider two requests reading version `7`. If both write without checking version, the second request can overwrite the first. Both audit fields may still be neatly populated, yet business correctness is lost.

This is why three outcomes must be verified separately: business data, audit metadata, and concurrency policy.

## 7. JDBC and R2DBC: direct SQL needs its own contract

Spring Data JDBC explicitly notes that modifying queries execute directly against the database without invoking events or callbacks; auditing fields do not update automatically unless the query writes them. See [Spring Data JDBC: Modifying Query](https://docs.spring.io/spring-data/relational/reference/jdbc/query-methods.html#jdbc.query-methods.at-query.modifying).

Purpose-built SQL upholding the ticket-closing contract might look like:

~~~sql
UPDATE ticket
   SET status = :status,
       modified_by = :actorId,
       modified_at = :modifiedAt,
       version = version + 1
 WHERE id = :id
   AND version = :expectedVersion
~~~

This is a named-parameter SQL template. Choose binding APIs, temporal types, and schema matching your actual driver and database. Never concatenate user input strings into SQL.

In R2DBC, auditing integrates via an entity callback prior to conversion. See [Spring Data R2DBC: EntityCallbacks](https://docs.spring.io/spring-data/relational/reference/r2dbc/entity-callbacks.html).

When using `DatabaseClient` to send SQL directly, no entity passes through that callback. A `ReactiveAuditorAware` bean still needs a caller to invoke it; the bean does not intercept arbitrary SQL statements to inject an actor.

Reactive designs must also clarify when identity is resolved: subscriber-scoped data should be resolved within the operation's exact publisher and context. Avoid capturing identity once when constructing a shared publisher and reusing it across multiple callers.

`@Query` and `@Modifying` annotations belong to their respective modules. Do not copy JPA imports into JDBC/R2DBC repositories assuming identical semantics.

## 8. MongoDB: distinguish saving documents from conditional updates

Spring Data MongoDB integrates auditing via `AuditingEntityCallback` or its reactive counterpart right before entity conversion. See [Spring Data MongoDB: Store specific EntityCallbacks](https://docs.spring.io/spring-data/mongodb/reference/mongodb/lifecycle-events.html#mongodb.entity-callbacks).

An update command using criteria and update operators is not equivalent to loading each document, running auditing, and calling save.

The example below updates the `tickets` collection directly. Assume the actual stored field names are `status`, `modifiedBy`, and `modifiedAt`, and `ticketId` has the BSON type matching stored `_id`:

~~~java
import java.util.Date;

import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

Query query = Query.query(
        Criteria.where("_id").is(ticketId));

Update update = new Update()
        .set("status", "CLOSED")
        .set("modifiedBy", actorId)
        .set("modifiedAt", Date.from(clock.instant()));

var result = mongoTemplate.updateFirst(
        query,
        update,
        "tickets");
~~~

Here metadata appears because the code added it to `Update`, not because `updateFirst` automatically reads `@LastModifiedBy`.

The example uses collection and stored field names directly; do not assume the JPA entity mapping from earlier applies to MongoDB. If `@Field` or naming strategies exist, determine the exact field names for the API in use.

Verify the update result and the policy when no document matches. This example does not yet enforce a version condition; if overwrite protection is needed, add a mechanism suited to the chosen store and API.

For upserts, also distinguish metadata written only on creation from metadata written on every modification. A `setOnInsert` rule for creation data can help, provided both absent and existing document cases are fully designed. Do not apply `set` blindly to every field and accidentally overwrite the creator of an existing document.

## 9. External writers and the source of truth for metadata

Suppose the primary application has thorough auditing, yet data is also modified by an import job running SQL. Metadata will still lag behind if that job updates only status.

Responsibilities can be assigned like this:

| Writer | Required responsibility |
|---|---|
| Business API via entity lifecycle | Configure and use the store's auditing |
| Direct update query | Write metadata alongside the business update |
| Background job | Use an identified system actor and agreed time convention |
| Data-fix script | Record reason, operator actor, and metadata per data-change procedure |
| Integrating system | Follow the same contract or route through a centralized write service |

When multiple writers live outside the Java application, database rules such as triggers may be considered. In that case, define how application identity is passed and which component is the source of truth for each field.

Database connection accounts typically represent the application or connection pool; they do not represent individual business users. Passing the actor via session attributes must be designed to match the database and connection lifecycle.

A column default value is likewise not an update-on-every-modification mechanism. Distinguish insert defaults, expressions inside update statements, and triggers.

If both the application and the database write `modifiedAt`, establish one clear rule. Otherwise, the value on the returned object may differ from the final value after database processing.

## 10. Transactions, deletion, and change history

### 10.1. Metadata on an object does not prove commit

A callback may have populated `modifiedAt` in memory before the write command or transaction failed. Therefore:

~~~text
Object having audit fields
    is insufficient to conclude
database persisted and transaction committed
~~~

When confirmation of success is needed, inspect the write outcome in the proper transaction scope. In a rollback test, read back from a separate transaction after the failed transaction has ended.

Nor should the timestamp captured by auditing be called the exact commit time. It generally represents when infrastructure or application code generated metadata for the operation.

### 10.2. Hard deletes leave no record carrying metadata

If a ticket is physically deleted, `createdBy` and `modifiedBy` on that ticket no longer exist in the table or collection. They do not automatically become a record of who deleted it.

If soft delete is needed, treat setting the deletion flag as a write path needing its own metadata contract. If using a direct query to set the flag, still decide how modifier and timestamp are recorded.

### 10.3. Last modified is not a complete history

Two close/reopen cycles overwrite the same `modifiedBy` and `modifiedAt` pair in succession. Intermediate states cannot be recovered from the final pair alone.

If history is required, design dedicated storage, such as a business event table, a suitable revision solution, or database change-capture. Define both how actors are stored and which before/after data is needed.

When updating the ticket and inserting a history row in the same relational database, both can share an appropriate transaction. When sending history to an external system, also solve handoff and retries; a network call after an update is not automatically atomic with the database.

## 11. Reading back data to verify each write path

Use a ticket created by `user-a` at `t0`, then edited by `user-b` at `t1`. Create isolated fixtures per test case so an earlier outcome never masks a bug in a later case.

| Case | Outcome to verify |
|---|---|
| Entity mutation via configured lifecycle | New status and modification metadata match auditing contract |
| Query changing only status | Status changes; metadata does not update automatically without extra mechanism |
| Query with explicit metadata | Status, actor, and timestamp written accurately; creation metadata preserved |
| Stale expected version | Newer data is not overwritten per concurrency policy |
| Missing actor when actor is required | Operation rejected per application contract |
| Job with system actor | Record clearly identifies the job, without borrowing an arbitrary request identity |
| Transaction rollback | Stored data contains none of the rolled-back changes |
| Upsert | Properly distinguishes creation metadata from modification metadata |

A helpful verification sequence:

1. Create the fixture, save it, and finish setup.
2. Invoke the exact API under test with controllable actor and time.
3. Complete the transaction or publisher according to the API's mechanism.
4. Read back through a fresh access boundary, avoiding stale objects and caches.
5. Compare business, audit, and version fields as required.

With JPA, flush/clear or use a separate test transaction depending on the goal. Flushing does not mean committing; do not use the two terms interchangeably.

When comparing timestamps, account for the precision the database actually stores. A JVM `Instant` may carry finer fractional digits than a SQL column or BSON Date.

Counting provider invocations helps diagnostics, yet the decisive proof remains the metadata actually persisted by the write path under test.

## 12. Fixes that cause misunderstandings

| Practice | Problem |
|---|---|
| Adding more annotations to the same field | Does not create callbacks for a write path that bypasses the entity |
| Adding `@Transactional` expecting auditing to run | A transaction does not turn direct SQL into an entity lifecycle |
| Calling `saveAndFlush` on an unrelated entity | Does not apply auditing to other rows touched by a bulk update |
| Re-saving an old object after bulk update to "backfill audit" | Risks overwriting data with stale state or issuing extra writes |
| Recording only timestamp while accidentally omitting actor | The "who modified" contract remains unsatisfied |
| Letting the client submit `modifiedBy` | Audit identity may no longer reflect the system-authenticated user |
| Populating metadata inside a response DTO | Does not prove persisted storage contains matching metadata |
| Calling auditing handler on a temporary object | Metadata is only computed on that object; values still must reach the actual write |

Choosing a solution should start from requirements:

- If per-entity logic and lifecycle are needed, prefer the store's entity-write path.
- If direct updates are required due to scale or operation nature, build metadata and concurrency conditions right into that write path's design.
- If multiple independent writers exist, choose a mechanism enforcing a unified contract at the appropriate layer.

Do not assume an optimization with fewer statements automatically preserves all semantics of loading and saving an entity. When changing write paths, metadata, validation, business callbacks, and concurrency controls all need review against actual requirements.

## 13. Hands-on exercise

Build the ticket-closing flow for a chosen store:

1. Explicitly define creator, creation time, modifier, and modification time.
2. Implement an entity-lifecycle write path and verify auditing configuration.
3. Create a direct update path changing only status to observe the limitation.
4. Fix the direct path to write metadata alongside the business update.
5. Add a concurrency policy if tickets can be edited concurrently by multiple actors.
6. Read back data in every case, verifying creation metadata remains untouched.
7. Describe how an external job or script will adhere to the same contract.
8. Explain separately how to satisfy history requirements if the business needs every individual change.

The exercise succeeds when you can point to **which write path invokes auditing**, **which component supplies metadata for paths bypassing the lifecycle**, and **which persisted data proves that contract**.
