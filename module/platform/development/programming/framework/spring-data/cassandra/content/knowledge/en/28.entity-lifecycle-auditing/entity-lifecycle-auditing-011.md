# Direct CQL Write Paths That Require Auditing Scope Checks in Spring Data Cassandra

## 1. A Successful Data Change with No Modifier Trail

A Spring Boot application uses **Spring Data Cassandra** to store order status. The entity includes `createdAt`, `createdBy`, `updatedAt`, and `updatedBy`. When calling `repository.save(entity)`, developers observe that timestamps and actors are populated automatically.

Later, to optimize a status-transition endpoint, the team switches to a direct CQL statement:

~~~sql
UPDATE app_ks.orders_by_id
SET state = 'PAID'
WHERE order_id = ?;
~~~

Cassandra accepts the mutation, yet `updated_at` and `updated_by` **retain their old values**. Enabling auditing annotations on an entity **does not mean** the database automatically intercepts every CQL statement sent from any source.

That is the subject of **"Direct CQL Write Paths That Require Auditing Scope Checks"** in the **Entity Lifecycle and Auditing** chapter of the **SPRING_DATA_CASSANDRA** module. This lesson connects entity mapping, repositories, `CassandraTemplate`, CQL queries, query-driven table design, partition keys, consistency, paging, and distributed performance tuning.

**Learning objectives:**

1. Distinguish **auditing executed by Spring Data in the mapping/callback pipeline** from **CQL mutations executed directly on Cassandra**.
2. Inventory write paths such as repositories, templates, `@Query`, `CqlSession`, async/reactive flows, batches, LWTs, and external jobs.
3. Identify when `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, and `@LastModifiedBy` apply, without assuming every write path runs them.
4. Design and bind **explicit audit columns** on direct CQL write paths without overwriting `created_at` at the wrong time.
5. Integrate auditing with **conditional writes/LWT**, `[applied]`, optimistic concurrency, retries, and idempotency.
6. Recognize the limits of current-state audit metadata versus an **immutable event log** or compliance-grade audit trail.
7. Write integration tests proving audit fields work **for each actual write path**.

## 2. Application Auditing vs. an Independent Audit Trail

The word **auditing** can refer to very different requirements:

| Need | Typical Data Stored | What It Supports |
| --- | --- | --- |
| **Entity metadata** | `created_at`, `created_by`, `updated_at`, `updated_by` | Knowing current record state and most recent write details |
| **Optimistic concurrency** | `version` | Detecting updates against stale versions |
| **Business change history** | `command_id`, event type, actor, before/after or delta | Tracing multiple changes over time |
| **Compliance / forensic audit trail** | Immutable trace, identity source, timestamp, correlation, integrity | Investigation, reconciliation, or proving an action occurred |
| **Technical logs** | Request ID, query latency, exceptions | Debugging, performance profiling, and monitoring |

**A single `updated_by` column stores only the most recent modifier; it is not a complete history.** If B updates after A, A's value disappears from the current row. Using `@LastModifiedBy` neither writes to a separate event table nor captures before-values.

**First principle:** state clearly whether your application needs **current-state metadata** or a **traceable event stream** before selecting a mechanism.

### 2.1. Why Does Auditing Have a Boundary?

Spring Data is an **application-side layer**: it handles entities, lifecycle callbacks, and mapping before dispatching CQL. The Cassandra server sees only the incoming **statement and bound values**. It has no knowledge of:

- Which Java entity carried `@CreatedDate`.
- Which user authenticated the HTTP request.
- Who Spring's `AuditorAware` returned.
- Your application's `BeforeSaveCallback` logic.
- Whether an `UPDATE` came from a repository, a script, or another service.

Consequently, Spring-side auditing applies only to **paths flowing through the corresponding Spring Data mechanism**. It is **not a universal database trigger** and does not automatically cover direct CQL statements.

## 3. Query-Driven Table to Illustrate Auditing Metadata

Suppose a screen fetches an order by `order_id`. Illustrative table:

~~~sql
-- Keyspace app_ks must exist with appropriate replication.
CREATE TABLE app_ks.orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    state text,
    version bigint,
    created_at timestamp,
    created_by text,
    updated_at timestamp,
    updated_by text,
    last_command_id uuid
);
~~~

| Column | Role | Recommended Rule |
| --- | --- | --- |
| `order_id` | Primary key and partition key | Stable order identifier |
| `customer_id` | Regular column | Business reference |
| `state` | Regular column | `CREATED`, `PAID`, `CANCELLED` |
| `version` | Regular column | Conditionally incremented if using optimistic concurrency |
| `created_at` | Audit metadata | Set on valid creation; never overwritten on update |
| `created_by` | Audit metadata | Creating principal resolved from trusted context |
| `updated_at` | Audit metadata | Timestamp of accepted business change |
| `updated_by` | Audit metadata | Principal executing the accepted change |
| `last_command_id` | Correlation/idempotency aid | Does not replace a full command history |

**Query-driven table design** still governs reads: the main read path is `WHERE order_id = ?`. Auditing does not create a secondary index on `updated_by` or make `WHERE state = ?` valid or efficient. To filter by modifier or date, evaluate dedicated query tables or indexes.

### 3.1. Business Timestamp Columns vs. Cassandra Write Timestamps

`created_at`/`updated_at` are values **written into CQL by the application**. They differ from Cassandra's **write timestamps** used for cell reconciliation:

~~~sql
SELECT order_id, state, updated_at, updated_by,
       WRITETIME(state)
FROM app_ks.orders_by_id
WHERE order_id = ?;
~~~

`WRITETIME(state)` helps inspect the write timestamp of a supported regular column, yet **reveals neither the modifier nor prior versions**. A CQL `UPDATE` touching only `state` updates `WRITETIME(state)` while leaving `updated_at`/`updated_by` unchanged.

**Never use `WRITETIME(...)` as a business auditing system.** It is technical metadata for a cell version, not an event ID, command ID, or verified identity.

## 4. At Which Stage Is Spring Data Auditing Typically Applied?

Spring Data Commons provides annotations such as:

- `@CreatedDate`: creation timestamp.
- `@LastModifiedDate`: most recent modification timestamp.
- `@CreatedBy`: creating principal.
- `@LastModifiedBy`: most recent modifying principal.

These annotations take effect when **auditing is enabled and writes pass through a supported pipeline**. The following sections use Spring Data Cassandra as context; always verify against your project's exact **Spring Data, Spring Boot, and driver versions**.

### 4.1. Illustrative Entity

~~~java
import java.time.Instant;
import java.util.UUID;
import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderRow {
    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("state")
    private String state;

    @Column("version")
    private Long version;

    @CreatedDate
    @Column("created_at")
    private Instant createdAt;

    @CreatedBy
    @Column("created_by")
    private String createdBy;

    @LastModifiedDate
    @Column("updated_at")
    private Instant updatedAt;

    @LastModifiedBy
    @Column("updated_by")
    private String updatedBy;

    protected OrderRow() {}

    public UUID getOrderId() { return orderId; }
    public String getState() { return state; }
    public Long getVersion() { return version; }
    public Instant getCreatedAt() { return createdAt; }
    public String getCreatedBy() { return createdBy; }
    public Instant getUpdatedAt() { return updatedAt; }
    public String getUpdatedBy() { return updatedBy; }
}
~~~

This example displays only relevant fields; a production entity needs suitable constructors, setters, or immutable mappings. If mapping entities into a non-default keyspace, ensure your repository/template targets the keyspace where the table resides.

### 4.2. Enabling Auditing and Supplying the Actor

For Spring Data Cassandra releases supporting these configuration annotations, auditing can be enabled as follows:

~~~java
import java.util.Optional;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.cassandra.config.EnableCassandraAuditing;

@Configuration(proxyBeanMethods = false)
@EnableCassandraAuditing
public class CassandraAuditConfiguration {
    @Bean
    AuditorAware<String> currentAuditor() {
        return () -> {
            // Minimal example: replace with a trusted principal source.
            return Optional.of("system-job");
        };
    }
}
~~~

**Note:** this illustrates the mechanism; `"system-job"` is not an appropriate default for all requests. In authenticated apps, resolve the principal from a **trusted security context**, never accepting self-reported `updatedBy` values from clients.

Different framework versions may require different `AuditorAware`, callback, and date-time provider setups; reactive auditing requires an **appropriate asynchronous auditor provider**. Verify dependencies, supported APIs, and real integration tests.

### 4.3. Entity Lifecycle Does Not Equal CQL Lifecycle

A Spring Data-supported entity pipeline passes through **conversion/mapping, entity callbacks, and CQL generation**. Which callbacks fire at which step depends on the operation and version.

**Do not reason backward**: just because `@CreatedDate` works on `repository.save`, every `UPDATE` targeting `orders_by_id` does not run that callback. A raw driver CQL statement has no `OrderRow` object for Spring to intercept before sending.

## 5. Auditing Is Accurate Only When "New Entities" Are Detected Properly

A Cassandra-specific nuance is that plain `INSERT` can **upsert**. Meanwhile, entity auditing must decide when to set **created** vs. **last modified** fields.

Consider two statements:

~~~sql
INSERT INTO app_ks.orders_by_id
    (order_id, state)
VALUES (?, 'CREATED');

-- Subsequent calls can still issue INSERT with the same key.
INSERT INTO app_ks.orders_by_id
    (order_id, state)
VALUES (?, 'PAID');
~~~

When a Spring Data path relies on **entity is-new** semantics to branch between created and modified metadata, understand how newness is detected: pre-assigned IDs, `@Version`, `Persistable`, or mapping configuration all affect detection. Never assume Cassandra verifies row non-existence merely because an entity carries `@CreatedDate`.

**Entity newness in a mapping pipeline** and **row non-existence at a primary key in Cassandra** are two different concepts.

To enforce **create-only**, `INSERT ... IF NOT EXISTS` or an equivalent verified server-side condition is required. Then creation audit fields must be bound **inside that conditional insert**, treating creation as successful only when `[applied] = true`.

### 5.1. Never Overwrite created_at on Edits

Standard business rules:

- On creation: set `created_at` and `created_by`; optionally set `updated_at` and `updated_by` per policy.
- On edit: update only `updated_at` and `updated_by`; **never alter `created_at`/`created_by`**.
- When CAS does not apply: **do not** record a successful edit in entity metadata.

If CQL code rewrites `created_at` on every `UPDATE`, original creation timestamps are lost even if auditing is configured flawlessly elsewhere.

## 6. Write-Path Scope Audit Matrix

Build this review table before declaring "auditing is enabled across the system":

| Write Path | Passes Through Entity Auditing Pipeline? | How to Verify / Action Needed |
| --- | --- | --- |
| `CassandraRepository.save(entity)` | **Yes**, when auditing and callbacks are configured | Test created/modified and real actors |
| Reactive repository `save(entity)` | **Yes**, per reactive auditing support | Test auditor source and reactive context |
| `CassandraTemplate.insert(entity)` / `update(entity)` | Depends on operation and version/callbacks | Check API docs and integration tests |
| Template update via query criteria and update definition | **Do not assume entity callbacks run** | Inspect generated CQL; set audit fields explicitly if needed |
| Repository `@Query` with `INSERT/UPDATE/DELETE` | **Do not assume entity auditing runs** | Test modifying/query path and actual CQL |
| `CqlTemplate` / `CqlOperations` executing CQL | **No reason to auto-run entity auditing** | Bind audit columns in CQL or call policy gateway |
| Java driver `CqlSession.execute(...)` | **Bypasses Spring Data mapping/callbacks** | Bind audit fields explicitly |
| `CqlSession.executeAsync(...)` | **Bypasses Spring Data mapping/callbacks** | Bind audit fields inside async flow |
| `BatchStatement` / CQL `BEGIN BATCH` | **Does not auto-apply auditing per mutation** | Each mutation needs explicit audit fields/logic |
| LWT `IF NOT EXISTS` / `IF version = ?` | **Server checks condition, unaware of auditors** | Bind audit fields; treat only `applied=true` as committed |
| CQL in `cqlsh`, migrations, ETL, scripts | **Bypasses Spring Data** | Dedicated operational/auditing procedures |
| Another application sharing the keyspace | **Bypasses this app's callbacks** | Shared schema/gateway contract or reliable audit events |

**Important:** this table does not claim every template overload across every version has or lacks a given callback. **Direct CQL paths** should never be expected to trigger entity annotations; **entity mapping paths** should always be verified.

## 7. Repository.save and CassandraTemplate: Checking Execution Paths

Repositories are convenient for CRUD:

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderRepository
        extends CassandraRepository<OrderRow, UUID> {
}
~~~

Call:

~~~java
OrderRow saved = repository.save(order);
~~~

can route the entity through the mapping/auditing pipeline when properly configured. To know **for sure**:

1. Create a new entity in an integration test.
2. Save via `save`.
3. Read back via CQL/driver to verify `created_at`, `created_by`, `updated_at`, and `updated_by` actually persisted.
4. Edit the same entity, call `save` again, read back, and verify created fields stayed intact while modified fields updated per contract.
5. Capture the **actual CQL and statement options** if tests need to verify which columns were mutated.

### 7.1. Template Paths Require Separate Verification

One codebase may contain both:

~~~java
// Entity-oriented API - pipeline depends on Spring Data version.
cassandraTemplate.insert(order);

// Update API via query/Update object: no reason to assume parity
// with full entity-save callbacks.
cassandraTemplate.update(query, update, OrderRow.class);
~~~

This illustrates **conceptual API shapes**; exact query/update types and overloads must be checked against your version. The point is that **different write paths must be tested differently**.

When `template.update(query, update, ...)` receives only column names and values **without a full entity**, never assume it knows the principal, creation metadata, or runs the same callbacks as `save(entity)`.

**Checklist per template operation:** does it accept an entity, which callbacks fire, how is the auditor resolved, do audit fields appear in the final CQL, and does the write use TTL or `IF`?

## 8. @Query and @Modifying: A Direct Statement Easily Overlooked

Suppose a team adds a repository method:

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.repository.Modifying;
import org.springframework.data.cassandra.repository.Query;

public interface OrderWriteRepository
        extends CassandraRepository<OrderRow, UUID> {

    @Modifying
    @Query("UPDATE app_ks.orders_by_id " +
           "SET state = ?0 WHERE order_id = ?1")
    void changeState(String nextState, UUID orderId);
}
~~~

**The problem:** the CQL mentions only `state`. `@LastModifiedDate` on `OrderRow` **does not automatically inject `updated_at = ?`** into an explicit CQL query. Modifying query methods must be treated as **a separate write path to verify**.

A properly designed update:

~~~sql
UPDATE app_ks.orders_by_id
SET state = ?, updated_at = ?, updated_by = ?,
    last_command_id = ?
WHERE order_id = ?;
~~~

When declaring queries in repositories, check binding syntax and `@Modifying` return types for your **exact Spring Data Cassandra version**. Specifically:

- Returning `void` does not guarantee the database updated **an existing row**; Cassandra uses upsert semantics.
- Returning `boolean` must not automatically be assumed to mean `[applied]` without verifying the method/framework contract.
- A `@Query` method called from a service with auditing enabled still **never auto-generates extra audit columns** in literal CQL.
- To inspect CAS conditions, use a path exposing LWT results explicitly, such as `ResultSet.wasApplied()`.

## 9. CqlTemplate and CqlSession: Auditing Must Be Part of the Mutation

When using `CqlTemplate`, `CqlOperations`, or Java driver `CqlSession`, developers write CQL and bind parameters manually. Example missing auditing:

~~~sql
UPDATE app_ks.orders_by_id
SET state = 'PAID'
WHERE order_id = ?;
~~~

To store matching metadata:

~~~sql
UPDATE app_ks.orders_by_id
SET state = 'PAID',
    updated_at = ?,
    updated_by = ?,
    last_command_id = ?
WHERE order_id = ?;
~~~

This is still an **unconditional UPDATE**: it can upsert if the row does not exist and does not guard state transitions. If business rules require "pay only an order still in CREATED at version 7," combine with `IF` rather than merely adding audit fields.

### 9.1. Who Generates updated_by?

An audit actor must come from a **trusted source**:

- Authenticated principal from Spring Security.
- Service account identity for background jobs.
- Verified identity from a signed message/command envelope.
- A technical identifier traceable in logs and traces.

Avoid:

~~~java
String actor = request.getParameter("updatedBy"); // Untrusted.
~~~

because clients can impersonate others. Systems must distinguish the **originating user** from the **executing service**, e.g., `actor_user_id`, `executed_by_service`, or a correlation ID. Never place an unverified username into audit fields simply because it arrived in JSON.

### 9.2. Audit Fields Belong in the Same Mutation

When state changes and updated fields live in the **same CQL UPDATE**, Cassandra applies them together for that statement/partition. This avoids an artificial gap between two separate commands:

~~~text
Bad design:
  1. UPDATE state = 'PAID'
  2. UPDATE updated_at = ..., updated_by = ...
  If the process crashes in between: new state, stale audit.

Better:
  UPDATE state = 'PAID',
         updated_at = ?,
         updated_by = ?,
         last_command_id = ?
  WHERE order_id = ?;
~~~

Combining them in one mutation **does not turn an unconditional write into CAS**, nor create an immutable audit history. It simply keeps fields belonging to the same write decision from splitting into two separate requests in our code.

## 10. Java Driver 4.x: Explicit Audited Write Gateway

A gateway using a Spring-managed `CqlSession`, preparing statements once and binding per request:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public final class OrderAuditCqlGateway {
    private final CqlSession session;
    private final PreparedStatement createIfAbsent;
    private final PreparedStatement payIfUnchanged;

    public OrderAuditCqlGateway(CqlSession session) {
        this.session = Objects.requireNonNull(session);
        this.createIfAbsent = session.prepare(
            "INSERT INTO app_ks.orders_by_id " +
            "(order_id, state, version, " +
            " created_at, created_by, updated_at, updated_by, " +
            " last_command_id) " +
            "VALUES (?, 'CREATED', 1, ?, ?, ?, ?, ?) " +
            "IF NOT EXISTS"
        );
        this.payIfUnchanged = session.prepare(
            "UPDATE app_ks.orders_by_id " +
            "SET state = 'PAID', version = ?, " +
            " updated_at = ?, updated_by = ?, last_command_id = ? " +
            "WHERE order_id = ? IF version = ? AND state = 'CREATED'"
        );
    }

    public boolean create(
            UUID orderId, String actor, UUID commandId,
            Instant now) {
        ResultSet result = session.execute(
            createIfAbsent.bind(
                orderId, now, actor, now, actor, commandId)
        );
        return result.wasApplied();
    }

    public boolean pay(
            UUID orderId, long expectedVersion,
            String actor, UUID commandId, Instant now) {
        if (expectedVersion == Long.MAX_VALUE) {
            throw new IllegalArgumentException("Version overflow");
        }
        ResultSet result = session.execute(
            payIfUnchanged.bind(
                expectedVersion + 1, now, actor, commandId,
                orderId, expectedVersion)
        );
        return result.wasApplied();
    }
}
~~~

This Java driver **4.x** example is registered as a Spring bean by the application. CQL is prepared once and **values are bound** per request, never concatenated from user input.

**Invariants expressed directly in CQL:**

- Creation: `IF NOT EXISTS`, setting both created and updated metadata together.
- Payment: `IF version = ? AND state = 'CREATED'`, updating `state`, `version`, `updated_at`, `updated_by`, and `last_command_id` inside the **same conditional mutation**.
- Neither `created_at` nor `created_by` is altered during payment.
- `ResultSet.wasApplied()` returns the **conditional outcome**, not merely confirmation that a query was dispatched.

**Important:** this example does not extract the actor from a security context itself—the service must supply an authenticated actor. `Instant now` should come from a controlled application clock/time source (`Clock`-injectable for testing), never arbitrary client timestamps when trustworthy auditing is required.

### 10.1. Never Close CqlSession After Each Write

`CqlSession` is normally a shared bean used by repositories, templates, and gateways. Closing it after each write breaks concurrent requests, adds connection overhead, and disrupts the application lifecycle.

Let Spring/`ApplicationContext` manage session lifecycle. **Never** call `CqlSession.builder().build()` per audit update just to populate a few columns.

## 11. LWT: Never Update Audit Fields When the Condition Fails

Consider two writers competing on the same row:

~~~text
Order X: state=CREATED, version=7, updated_by=creator
Writer A: transition to PAID if version=7, actor=alice
Writer B: transition to CANCELLED if version=7, actor=bob
~~~

When both use LWT/CAS properly without out-of-band writes, one writer applies and the other receives `[applied] = false`.

~~~mermaid
sequenceDiagram
    participant A as Alice
    participant DB as Cassandra LWT
    participant B as Bob
    A->>DB: UPDATE state=PAID, updated_by=alice IF version=7
    B->>DB: UPDATE state=CANCELLED, updated_by=bob IF version=7
    DB-->>A: One operation may get [applied] = true
    DB-->>B: The other may get [applied] = false
~~~

If B's request fails the condition, **never write `updated_by = bob`** onto the row in a follow-up write to "record the attempt." Doing so misrepresents the failed contender as the successful modifier.

To audit **rejected attempts**, record a **distinct event type** such as `PaymentRejected` or `TransitionConflict`, separate from successful state changes. Storing failed attempts in the entity's last-modified metadata is semantically wrong.

### 11.1. Three Outcomes to Keep Distinct

| LWT Result | Meaning | Auditing Handling |
| --- | --- | --- |
| `[applied] = true` | Condition held; mutation applied | Updated metadata was committed inside the mutation |
| `[applied] = false` | Condition failed | This mutation's metadata **did not apply** |
| Timeout / Unavailable / Error | No valid CAS response; state may be uncertain | **Never** assume clear audit success or failure |

A client-side callback running **before sending** the mutation does not prove the server accepted the conditional write. When auditing **applied outcomes**, rely on the response and reconciliation, not just a "before-save" callback.

## 12. Audit Fields and Optimistic Locking Must Stay Consistent

Storing a `version` column expresses "the stored row still matches the version I read":

~~~sql
UPDATE app_ks.orders_by_id
SET state = ?,
    version = ?,
    updated_at = ?,
    updated_by = ?,
    last_command_id = ?
WHERE order_id = ?
IF version = ?;
~~~

**Key rules:**

1. Read the current `version` and retain `expectedVersion`.
2. On update, increment `version` and write audit metadata in the **same conditional mutation**.
3. If `false`, reload and either report conflict or recompute/retry from fresh state.
4. Never fall back to an unconditional `repository.save(entity)` just to "force it through," which breaks the version guard.
5. Every relevant writer—including batch jobs and internal endpoints—must follow the same policy.

A Java field named `version` does not force direct CQL paths to participate in CAS. When using Spring Data Cassandra's `@Version` support, check exactly **which paths** enforce it and never mix them carelessly with manual version-incrementing gateways.

### 12.1. Auditing Does Not Replace CAS

Two writers can attach different `updated_at` timestamps while still overwriting `state` unconditionally. Audit timestamps merely describe a point in time; they **do not check current row state**.

`updated_by` and `updated_at` are metadata; `IF state/version` is a **consensus condition**. Never substitute one for the other.

## 13. Batches: Multiple Mutations Do Not Auto-Trigger Entity Callbacks

Example CQL batch updating two rows within one partition under a matching schema:

~~~sql
CREATE TABLE app_ks.order_steps_by_order (
    order_id uuid,
    step_no int,
    state text,
    updated_at timestamp,
    updated_by text,
    PRIMARY KEY ((order_id), step_no)
);
~~~

~~~sql
BEGIN UNLOGGED BATCH
    UPDATE app_ks.order_steps_by_order
    SET state = 'DONE', updated_at = ?, updated_by = ?
    WHERE order_id = ? AND step_no = 1;

    UPDATE app_ks.order_steps_by_order
    SET state = 'READY', updated_at = ?, updated_by = ?
    WHERE order_id = ? AND step_no = 2;
APPLY BATCH;
~~~

Since both rows share one partition in the same table, this is a simple single-partition batch for study. **No Java entity automatically passes through callbacks simply because a CQL batch appears in a Spring application.**

**Batch review questions:**

- Does every mutation changing data include its audit columns if required?
- Are actor/time bindings derived from **one trusted command**?
- Is `created_at` protected from accidental overwrites?
- Are there `DELETE`/TTL or counter updates that cannot follow the same audit pattern?
- Is the batch `LOGGED`, `UNLOGGED`, or `COUNTER`, across how many partitions, and under what CQL constraints?
- If the batch times out, the outcome is uncertain; auditing cannot conclude everything succeeded just from catching an exception.

**Never confuse `LOGGED BATCH` with a multi-table SQL transaction offering isolation.** Batchlog atomicity guarantees carry specific boundaries and trade-offs, and do not linearize audit histories across unrelated tables, partitions, and external systems.

## 14. Reactive and Async: Changing APIs Does Not Change the Auditing Boundary

An application might use:

- `ReactiveCassandraRepository`.
- Reactive templates per Spring Data version.
- Java driver `CqlSession.executeAsync(...)`.
- Reactor `Mono`/`Flux` wrapping `CompletionStage`.

**If the statement is direct CQL, entity annotations do not execute automatically** simply because it sits inside `Mono.defer(...)`.

### 14.1. Async LWT with Audit Fields

Extending the gateway from section 10, a reactive method using the Java driver looks like:

~~~java
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import java.time.Instant;
import java.util.UUID;
import reactor.core.publisher.Mono;

public Mono<Boolean> payAsync(
        UUID orderId, long expectedVersion,
        String actor, UUID commandId, Instant now) {
    return Mono.defer(() -> {
        if (expectedVersion == Long.MAX_VALUE) {
            return Mono.error(
                new IllegalArgumentException("Version overflow")
            );
        }
        BoundStatement bound = payIfUnchanged.bind(
            expectedVersion + 1, now, actor, commandId,
            orderId, expectedVersion
        );
        return Mono.fromCompletionStage(
                () -> session.executeAsync(bound))
            .map(AsyncResultSet::wasApplied);
    });
}
~~~

This method assumes it lives **inside the class holding `session` and `payIfUnchanged`** from earlier, with appropriate Reactor and driver imports. For pure `CompletionStage` APIs, the logic is identical without wrapping in `Mono`.

With `Mono.defer(...)`, the query is built and sent **per subscription**. A retry or resubscription can re-dispatch the mutation. Actor, command ID, business timestamp, and expected version must stay **stable across retries** or be reconciled rather than regenerating like a brand-new command.

### 14.2. Reactive Request Principals Do Not Necessarily Live in ThreadLocal

In WebFlux/Reactor, execution can hop threads. Do not rely on an arbitrary `ThreadLocal` to extract principals in every callback. Reactive auditing usually integrates with **Reactor Context / reactive security context** or passes the authenticated actor explicitly via a command object.

One design pattern:

~~~text
HTTP authenticated request
    -> extract actor from matching security context
    -> build command {orderId, actorId, commandId, expectedVersion}
    -> reactive gateway binds state + audit fields
    -> receive applied / false / error
~~~

**Never** issue a CQL statement first and fetch the actor in a downstream operator. Auditing stored inside the same mutation needs the actor when binding the statement.

### 14.3. Cancellation Does Not Equal Rollback

A client disconnecting can cancel the subscription, yet Cassandra may already have received or applied the CQL. A request cancelled after `state` and `updated_by` were written **will not revert to old values**.

If business logic must finish durably even when HTTP clients disconnect, use **durable command/job states** instead of calling `subscribe()` manually and hoping it completes.

## 15. DELETE, TTL, UNSET, and Their Impact on Auditing

### 15.1. DELETE Can Erase Current Metadata Too

~~~sql
DELETE FROM app_ks.orders_by_id
WHERE order_id = ?;
~~~

Once the row is deleted, `created_at` and `updated_by` on **that row** cease to exist as live readable data. Therefore, if you must **track who deleted it**, updating metadata **on the same row before deleting** still does not preserve an audit trail afterward.

Options aligned with goals:

- **Soft delete**: update `deleted_at`, `deleted_by`, and `state=DELETED` with explicit query and retention rules.
- **Append an audit event** `OrderDeleted` to a reliable history store.
- **Reconciled deletion workflows** when personal data must be erased while retaining minimal legally permitted audit metadata.

Never assume soft deletes solve all privacy or compliance rules automatically; retention and erasure rights must be designed deliberately.

### 15.2. TTL Expiration Is Not "Someone Deleted It"

Cassandra TTLs can expire cells without any HTTP request occurring at expiration time. Spring auditing callbacks **do not fire when TTLs expire**.

A row written with a TTL may later vanish while `updated_by` only ever held the last editor before expiration—or the audit columns themselves may expire depending on applied TTLs.

If the business needs to know **when a resource is scheduled to expire**, store `expires_at` explicitly; if it needs an **"expired" event**, build a dedicated expiry detector/processor instead of expecting Cassandra TTLs to emit application events.

### 15.3. UNSET Preserves Audit Fields; NULL Can Delete Them

With a prepared statement:

~~~sql
UPDATE app_ks.orders_by_id
SET state = ?, updated_at = ?, updated_by = ?
WHERE order_id = ?;
~~~

Calling `BoundStatement.unset(...)` on `updated_at`/`updated_by` leaves **those cells untouched** at CQL positions supporting UNSET. That works when intentionally preserving metadata, yet is **wrong** if `state` actually changed and the contract requires updating modified audit fields.

Binding `NULL` for `updated_by` creates a **tombstone**, erasing the modifier identity. Never pass ambiguous Java `null`s expecting "preserve" without checking exact mapping and binding semantics.

**Conclusion:** in PATCH paths, identify which fields changed and whether that change constitutes an auditable modification. Avoid rewriting modified metadata on **no-op** requests, yet never allow a real business mutation to skip updating modified metadata per policy.

## 16. Audit Timestamps Are Not Cassandra's Logical Clock

Another source of confusion is treating `updated_at` as the version deciding which mutation wins:

~~~text
Writer A: updated_at = 10:00:00
Writer B: updated_at = 09:59:59 due to clock skew
~~~

If both writers update `state` unconditionally, Cassandra reconciles by **mutation/cell write timestamp**, not necessarily business `updated_at`. You cannot inspect an audit column alone and infer commit order.

**For state machines requiring conflict protection**, use `IF version = ?`, `IF state = ?`, or equivalent coordination. Audit metadata provides traceability, not optimistic locking.

### 16.1. Choosing a Controllable Time Source

In Java applications:

~~~java
import java.time.Clock;
import java.time.Instant;

public final class AuditClock {
    private final Clock clock;

    public AuditClock(Clock clock) {
        this.clock = clock;
    }

    public Instant now() {
        return Instant.now(clock);
    }
}
~~~

`Clock` can be injected as UTC in production or a fixed/mock clock in tests. CQL `timestamp` columns typically use millisecond precision; for exact round-trip assertions, normalize `Instant` precision and handle display timezones explicitly.

**Avoid overconfidence:** even a well-synchronized application clock never proves causal ordering between two distributed writers; sequences and versions serve that role for distinct requirements.

## 17. Append-Only Audit Trails Differ from Last-Modified Metadata

When the business must answer "who changed what on every attempt, including rejected commands?", a single snapshot row is insufficient.

Example per-order timeline table:

~~~sql
CREATE TABLE app_ks.order_audit_by_order (
    order_id uuid,
    audit_no bigint,
    audit_id uuid,
    command_id uuid,
    actor_id text,
    action text,
    outcome text,
    occurred_at timestamp,
    details text,
    PRIMARY KEY ((order_id), audit_no)
) WITH CLUSTERING ORDER BY (audit_no ASC);
~~~

Query:

~~~sql
SELECT audit_no, audit_id, actor_id, action, outcome, occurred_at
FROM app_ks.order_audit_by_order
WHERE order_id = ? AND audit_no >= ?
LIMIT 100;
~~~

**Advantages of an event/audit table:**

- Preserves multiple changes rather than only the most recent one.
- Distinguishes `ACCEPTED`, `REJECTED`, `ERROR`, and `PENDING` per business rules.
- Supports paged audit timelines per order.

**Limitations you must design for yourself:**

- `audit_no` does not safely auto-increment via concurrent `SELECT MAX + 1`.
- Cassandra `INSERT` has **upsert semantics**, not automatic immutability; to prevent overwriting keys, consider `IF NOT EXISTS` or safe append schemes.
- Non-key `audit_id`/`command_id` columns are **not globally unique across the table** unless enforced by key design.
- Event payloads need schema versioning, size limits, encryption/redaction of sensitive data, and retention rules.
- Strict compliance auditing may require separate **tamper-evident/append-only** storage outside a Cassandra table where multiple writers hold `UPDATE`/`DELETE` privileges.

## 18. Two Writes to Two Tables Are Not an Atomic Transaction

A service might run:

~~~text
1. LWT update orders_by_id:
   state=PAID, updated_by=alice, version=8 -> [applied]=true

2. INSERT order_audit_by_order:
   action=OrderPaid, actor=alice -> timeout/error
~~~

The primary state may become **PAID** while the audit timeline **misses the event**. Reversing the order risks logging "paid" when the CAS state change fails.

~~~mermaid
flowchart TD
    A[CAS state + audit metadata in same statement] --> B{Applied?}
    B -->|false| C[Conflict; metadata not updated]
    B -->|true| D[Need to emit audit event in another table]
    D --> E{Event append completed?}
    E -->|Yes| F[Workflow complete]
    E -->|Error or uncertain| G[Retry/reconciliation with durable state tracking]
~~~

**Do not confuse:**

- Metadata updated **inside the primary row's conditional mutation** shares that CAS outcome.
- Writing a **separate event table** is a distinct step requiring durable handoff design.
- A reactive `then(...)` between two steps only **orders execution**; it never rolls back step 1 if step 2 fails.
- Cassandra `LOGGED BATCH` provides batch-level mutation replay rather than arbitrary multi-partition SQL isolation; conditional batches also carry partition and CQL version restrictions.

### 18.1. Choosing a Source of Truth and Reconciliation

Options include:

1. **Snapshot as source of truth:** commit state and audit metadata on the primary row; use a **durable handoff** or reconciliation worker to backfill missing events.
2. **Event log as source of truth:** commit valid events via safe append/versioning; snapshot tables become rebuildable projections.
3. **Workflow/saga:** persist per-step state, bounded retries, idempotency, and compensation where appropriate.
4. **Dedicated audit sink** for legal compliance: clearly define commit semantics, access locks, retention, and tamper protection.

Never claim "our system has complete auditing" if **a failure between two steps can silently drop an event** with no detection or recovery.

## 19. How Do Timeouts, Retries, and Idempotency Affect Auditing?

Suppose a client issues a conditional insert with `command_id = C` and actor `alice`. Cassandra applies the mutation, yet the client loses the response. Retrying the same `command_id` on the same key returns `[applied] = false` because the row already exists.

**`false` on a retry does not prove the initial command failed.** If the app emits a `CreateRejected` audit event purely from seeing `false` without checking `command_id`, history records a false rejection.

### 19.1. Three Outcome Classes to Separate

| Scenario | Did Data Change? | Audit Handling |
| --- | --- | --- |
| LWT returns `true` | Applied per LWT semantics | Record accepted/committed |
| LWT returns `false` | This mutation did not apply | Conflict; check command ID before classifying retries |
| Timeout after send | **Uncertain** from client perspective | Assert neither success nor rejection; reconcile |
| Schema/auth error before valid execution | No intended data mutation occurred | Log technical error; do not fake business events |
| Projector/notification fails after primary commit | Primary commit still stands | Retry secondary step using stable command/event ID |

### 19.2. A Single last_command_id Column Remembers Only One Command

`last_command_id` helps reconcile the latest applied command, yet the next command overwrites it. To **deduplicate thousands of commands**, build a dedicated **ledger/event log** with keys, retention, and durable write protocols.

On replays or retries, **never assign a new `audit_id` to an already-accepted change** if that creates duplicate business events. Design ID/sequence policies up front.

## 20. Never Use Callbacks for Uncontrolled Side Effects

Entity callbacks can tempt developers to:

~~~text
BeforeSave(entity):
  -> publish Kafka event
  -> call external API
  -> write another audit table
  -> send email
~~~

However, an application-side callback can run **before Cassandra confirms the mutation**. If `IF` rejects the write, or it times out/errors, callback side effects have already escaped. Furthermore, callbacks can re-run whenever `save` retries.

**Design guideline:** auditing callbacks should focus on **populating/normalizing metadata and local checks**, rather than firing hard-to-rollback side effects like emails or messages without an outbox/idempotency protocol.

If dedicated listeners/callbacks remain, document explicitly:

- Does it run **before or after** the CQL statement?
- Does it know whether the mutation actually `[applied]`?
- Does it run for raw `@Query`/`CqlSession` paths?
- Can it execute multiple times on errors/timeouts/retries?
- Do side effects carry stable IDs for deduplication?

No hook name like `AfterSave` proves "global transaction committed" when neither the framework nor the database offers that guarantee.

## 21. Auditing a Multi-Writer Codebase

Do not search only for `@CreatedDate`; inventory **every way data can be mutated**:

1. Sync and reactive repository `save`/`saveAll`/`delete`.
2. `CassandraTemplate` insert/update/delete, entity updates, and query-based updates.
3. `@Query` containing `INSERT`, `UPDATE`, `DELETE`, `BATCH`, or modifying annotations.
4. `CqlTemplate`, `CqlOperations`, and raw CQL strings.
5. `CqlSession.execute(...)`, `executeAsync(...)`, prepared/bound statements.
6. CQL batches, LWTs, TTLs, counter updates, and specialized mutations.
7. Job schedulers, migrations, imports/exports, ETL, admin scripts, `cqlsh`.
8. Other services holding write privileges on the same tables/keyspaces.

**Scope note:** this is a review methodology. STEP 4 only authors documentation and does not search or read actual repository code.

### 21.1. Review Matrix per Write Path

| Question | Example Answer to Record |
| --- | --- |
| Who invokes this write path? | HTTP user, service account, job |
| What is the trusted actor source? | Spring Security principal, verified command envelope |
| What CQL/operation executes? | `UPDATE orders_by_id SET state = ? ...` |
| Does it pass through entity callbacks? | Verified via integration test |
| On create, are created fields set? | `created_at`, `created_by` included in insert |
| On update, are created fields preserved? | UPDATE omits `created_*` |
| On update, are modified fields set? | `updated_at`, `updated_by` in same statement |
| On CAS false, are audit fields updated? | No; conflicts handled separately |
| On DELETE/TTL, where does audit live? | Soft delete/event trail per retention |
| On timeout/retry, how is it reconciled? | Command ID, idempotency ledger |
| For multi-table writes, is handoff durable? | Outbox/event source/reconciliation |
| What is the test evidence? | Integration test name, actual CQL, observed values |

Reviews must examine **exact query shapes and framework versions**, never marking "OK" just because an annotation exists somewhere.

## 22. Integration Testing: Entity Save vs. Direct CQL Outcomes

### 22.1. Setting Up Fixtures

Create the table in a Cassandra test cluster with keyspace `app_ks` and appropriate replication. Use `CqlSession` to read results back alongside an auditing-enabled repository where supported by your version.

Test two branches:

1. Use `repository.save(newEntity)`; confirm Spring auditing populates expected fields per config.
2. Execute direct CQL `UPDATE ... SET state = ?`; verify **no magic auto-populates** `updated_at`/`updated_by`.
3. Execute direct CQL **with audit fields included**; verify those values persist.

**Goal:** prove pipeline boundaries with real outcomes instead of guessing from method names.

### 22.2. Direct CQL Integration Test Example

Assuming `CqlSession session` exists in the test fixture with a seeded row:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;

@Test
void rawCqlMustWriteAuditColumnsExplicitly() {
    UUID id = UUID.randomUUID();
    Instant created = Instant.parse("2026-11-25T08:00:00Z");
    Instant changed = Instant.parse("2026-11-25T09:00:00Z");

    PreparedStatement insert = session.prepare(
        "INSERT INTO app_ks.orders_by_id " +
        "(order_id, state, version, created_at, created_by, " +
        " updated_at, updated_by) " +
        "VALUES (?, 'CREATED', 1, ?, 'creator', ?, 'creator')"
    );
    session.execute(insert.bind(id, created, created));

    PreparedStatement raw = session.prepare(
        "UPDATE app_ks.orders_by_id " +
        "SET state = 'PAID' WHERE order_id = ?"
    );
    session.execute(raw.bind(id));

    PreparedStatement read = session.prepare(
        "SELECT state, created_at, created_by, " +
        "updated_at, updated_by FROM app_ks.orders_by_id " +
        "WHERE order_id = ?"
    );

    Row afterRaw = session.execute(read.bind(id)).one();
    assertNotNull(afterRaw);
    assertEquals("PAID", afterRaw.getString("state"));
    assertEquals(created, afterRaw.getInstant("updated_at"));
    assertEquals("creator", afterRaw.getString("updated_by"));

    PreparedStatement explicit = session.prepare(
        "UPDATE app_ks.orders_by_id " +
        "SET state = 'CANCELLED', " +
        "updated_at = ?, updated_by = ? WHERE order_id = ?"
    );
    session.execute(explicit.bind(changed, "operator", id));

    Row afterExplicit = session.execute(read.bind(id)).one();
    assertNotNull(afterExplicit);
    assertEquals(changed, afterExplicit.getInstant("updated_at"));
    assertEquals("operator", afterExplicit.getString("updated_by"));
    assertEquals(created, afterExplicit.getInstant("created_at"));
    assertEquals("creator", afterExplicit.getString("created_by"));
}
~~~

This test uses Java driver 4.x and JUnit 5 with fixture-managed session/schema. Timestamps use millisecond precision matching CQL `timestamp`; run with proper consistency, clean up data, and never run against production.

### 22.3. Essential Tests Not to Skip

| Scenario | Expectation |
| --- | --- |
| Initial entity save with auditing enabled | Created fields populated per contract |
| Subsequent entity save | Created fields preserved; modified fields follow policy |
| Raw CQL UPDATE changing only state | Spring does not auto-inject audit fields |
| Raw CQL UPDATE with audit binds | Audit fields update inside the same mutation |
| Custom `@Query/@Modifying` | Verify real CQL and audit values; never assume from annotations |
| Query-based template update | Verify callbacks or add explicit audit binds |
| Reactive save | Auditor resolved properly from reactive context |
| Java driver `executeAsync` | Actor/command ID bound before dispatch |
| LWT true | State/version and modified fields update atomically |
| LWT false | Losing request's actor never becomes last modifier |
| LWT timeout | No fake audit success; enters reconciliation |
| Retry of same command | No duplicate business events from resubscription |
| Row DELETE | Recognize current metadata vanishes; use events/soft delete if needed |
| TTL expiration | Do not expect Spring callbacks to emit expiry events |
| Two-mutation batch | Each mutation carries needed metadata within batch limits |
| Direct admin job writes | Explicit service actor and dedicated audit workflow |

### 22.4. Unit Tests Do Not Prove Real Auditing Coverage

Mocking a repository proves only that the service called `save`, not that auditing callbacks are wired into the mapping pipeline. Mocking `CqlSession` proves parameter passing, not that Cassandra accepts the CQL and LWT result handling.

Therefore, write **integration tests on real Cassandra with your exact driver and framework versions**, asserting persisted data and concurrency edge cases.

## 23. Testing Actors and Clocks Deterministically

### 23.1. Fixed Clock

When generating audit metadata in the application:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock testClock = Clock.fixed(
    Instant.parse("2026-11-25T09:00:00Z"),
    ZoneOffset.UTC
);
Instant auditTime = Instant.now(testClock);
~~~

This prevents flaky tests caused by calling `Instant.now()` at two different moments. For timestamps generated by Spring's auditing provider, wire **that exact provider** in test config; injecting a separate `Clock` unused by the provider accomplishes nothing.

### 23.2. Distinct Actors per Path

Tests should cover at least:

- HTTP user `alice` creates, `bob` modifies.
- Background job `reconciliation-service` updates per service permissions.
- Reactive request with context `charlie`, even across thread hops.
- Spoofed request body `updatedBy=admin` under real principal `alice` — audit records the verified identity per policy.
- Missing authentication: API rejects or uses a clearly defined technical actor, never writing vague strings like `unknown` on critical operations.

Audit actors are part of your **trust and authorization contract**, not arbitrary Java strings.

## 24. Operational and Security Impact

### 24.1. Do Not Enable Auditing in Ways That Cause Unbounded Data Growth

One `updated_by` column is cheap, whereas **full event auditing** significantly increases write volume, partition size, replication traffic, and retention footprint. Design around use cases:

- Current metadata can live on the primary entity.
- Audit timelines need query-driven partition keys by object/day/bucket to avoid unbounded partitions.
- Event payloads should store only fields needed for investigation, never passwords, tokens, or unnecessary PII.
- Use paging and projections when reading history; never load entire histories into a `List`.
- Enforce retention, encryption, read/write permissions, deletion controls, and monitoring.

### 24.2. Never Use Auditing to Mask Consistency Issues

An application-set `updated_at` **provides no read-after-write guarantee** across replicas or datacenters. Choose read/write consistency levels suited to your topology, understand `LOCAL_QUORUM` across DCs, and handle timeouts.

An accurate `updated_by` also does not stop two writers from overwriting each other. When state transitions or versions must be guarded, use **LWT/CAS** or an equivalent arbitration mechanism.

### 24.3. Observability for Audit Coverage

| Metric / Control | Purpose |
| --- | --- |
| Mutation count by repository / template / raw CQL | Track share of paths with vs. without callbacks |
| Rate of records missing created/modified metadata | Catch coverage gaps |
| Rate of requests failing actor resolution | Catch security/context propagation bugs |
| LWT `[applied] = false` and timeout rates | Separate conflicts from uncertain condition failures |
| Pending audit / outbox / reconciliation backlog | Detect delayed or dropped secondary events |
| Retried / duplicate command IDs | Spot duplicate audit emissions |
| Partition / tombstone / TTL metrics | Spot storage and audit-query bottlenecks |
| Cross-DC failover events | Assess metadata availability during failover |

Never count "how many callbacks ran" and equate it to "how many Cassandra mutations committed": pre-write callbacks can run on failed requests, while raw mutations can commit without invoking callbacks.

## 25. Common Misconceptions

| Misconception | Consequence | Fix |
| --- | --- | --- |
| "Enabling `@EnableCassandraAuditing` audits all CQL." | Raw CQL lacks modified fields | Audit every write path and bind metadata explicitly |
| "`@LastModifiedDate` is a database trigger." | Relies on a nonexistent feature | Recognize auditing runs in the Spring Data pipeline |
| "`@Query UPDATE` auto-injects `updated_by`." | Modifier is never saved | Bind audit fields in CQL or use verified callback paths |
| "`CqlTemplate` is Spring so it runs all entity callbacks." | Missing metadata | Test actual CQL and callbacks |
| "Audited `save` means the row truly didn't exist." | Upserts can corrupt created fields | Separate framework is-new from Cassandra `IF NOT EXISTS` |
| "`updated_at` is the write timestamp resolving state." | Misunderstands conflicts | Separate CQL timestamps from `WRITETIME` |
| "Auditing replaces optimistic locking." | Lost updates still occur | Use `IF state/version` when needed |
| "Even on CAS false, record the caller's `updated_by`." | Misattributes last modifier | Never update last-modified for unapplied mutations |
| "Timeout definitely means uncommitted." | Conflicting audit/retry state | Reconcile via command ID / source of truth |
| "Updating state then writing audit next is atomic." | Missing audit if step 2 fails | Put metadata in same statement; durable workflow for events |
| "`LOGGED BATCH` creates SQL transactions across tables." | False isolation claims | Respect Cassandra batchlog scope and CQL limits |
| "Reactive cancel rolls back Cassandra." | Stale/inconsistent state post-disconnect | Design idempotency and recovery |
| "`@CreatedBy` can come from JSON `updatedBy`." | Identity spoofing | Use trusted principals/service identities |
| "TTL triggers audit callbacks on expiry." | Lost expiry events | Build dedicated expiry handling if required |
| "Deleting an entity preserves audit on that row." | History disappears | Use event trails, soft deletes, and retention |
| "`@Version` on one path protects all raw CQL." | Out-of-band writers break concurrency | Enforce unified policy across all write paths |

## 26. Comprehensive Lab: Auditing Every Write Path

**Context:** An order system has APIs to create, pay, and cancel orders plus a scheduled reconciliation job adjusting states. Most CRUD uses `CassandraRepository`, while certain optimized endpoints use `@Query`, `CqlTemplate`, and `CqlSession`.

**Business requirements:**

- Order creation records accurate `created_at`/`created_by`.
- Every **successful modification** records accurate `updated_at`/`updated_by`.
- A duplicate create on the same ID must not overwrite creation metadata.
- Failed payments due to stale version/state must not record the losing contender as last modifier.
- Jobs/service accounts carry explicit identities rather than impersonating users.
- If full action history is required, maintain a durable audit event source.

**Steps:**

1. Create `orders_by_id` and configure Cassandra entity auditing matching your version.
2. Create `OrderRow` with the four created/modified annotations and a trusted auditor provider.
3. Save via `repository.save(entity)` and query back via CQL to verify audit fields.
4. Execute a `@Query UPDATE` modifying only `state`; observe that raw CQL **does not auto-populate audit fields**.
5. Fix the `@Query` or switch to a CQL gateway binding `updated_at`/`updated_by`.
6. Execute via `CqlTemplate`/`CqlSession` and verify the same criteria.
7. Add `INSERT IF NOT EXISTS` with created/updated metadata; check `[applied]` and preserve initial metadata on duplicate creations.
8. Add `UPDATE ... IF version = ?` with modified metadata in the same statement; race two writers and prove the loser never becomes last modifier.
9. Simulate a timeout after sending LWT; reconcile via command ID rather than logging definite acceptance or rejection.
10. Implement a reactive gateway using `executeAsync(...)`, passing the actor from security/reactive context per policy.
11. Run a two-mutation batch; verify per-mutation metadata and atomicity boundaries.
12. Delete/TTL-expire a test row; explain why Spring callbacks do not automatically emit an "expired" event.
13. Add `order_audit_by_order` when timelines are needed; choose a source of truth and reconciliation worker when two tables cannot write atomically.
14. Write a review matrix covering every application write path, including schedulers, admin scripts, and external services with write access.
15. Collect metrics for missing metadata, actor resolution failures, CAS conflicts, reconciliation backlogs, latency, and event costs.

**Passing criteria:** learners accurately distinguish **entity-pipeline auditing** from **direct-CQL auditing**, never leave critical mutations without actors/timestamps, never attach misleading metadata to failed CAS writes, and never claim multi-table audit events are atomic without supporting guarantees.

## 27. Self-Check Questions

1. Are `@CreatedDate` and `@LastModifiedBy` processed in Spring or on the Cassandra server?
2. Why does `CqlSession.execute(...)` not automatically trigger `OrderRow` auditing callbacks?
3. When can `repository.save(entity)` pass through the auditing pipeline?
4. Why must you distinguish how the framework detects new entities from row existence in Cassandra?
5. Why can a `@Query UPDATE` setting only `state` miss `updated_at`?
6. Why must `CassandraTemplate.update(entity)` and query-based updates be tested separately?
7. When should `updated_by` be bound inside the same CQL `UPDATE` as `state`?
8. Why should `updatedBy` never be taken straight from an unverified HTTP body?
9. In reactive WebFlux, why can an arbitrary `ThreadLocal` fail for auditors?
10. Does `WRITETIME(state)` contain the modifier's identity or a history of state values?
11. Why must `created_at` never be overwritten when updating an order?
12. Which "created" boundary does `IF NOT EXISTS` enforce that repository upserts do not guarantee alone?
13. If an LWT returns `[applied] = false`, should you write the caller's `updated_by` anyway?
14. Does a timeout after a conditional write prove the mutation did not apply?
15. What does `last_command_id` help with, and why is it not a full idempotency ledger?
16. What does putting `updated_at` in the same mutation as `state` solve—and what does it **not** solve?
17. Do CQL batches automatically pass each mutation through Spring Data entity callbacks?
18. Why is a multi-partition logged batch not considered an isolated SQL transaction?
19. When deleting a row, why can audit metadata stored inside that row disappear?
20. Does Cassandra TTL expiration automatically invoke entity lifecycle callbacks?
21. Why does setting an audit column to UNSET differ from binding NULL?
22. How can a pre-save callback publishing a Kafka event distort audit history?
23. How does current-state audit metadata differ from event sourcing or append-only audit trails?
24. When updating state in table A succeeds yet writing the audit event to table B fails, what recovery mechanisms are needed?
25. Why must background job audit actors be distinguished from direct end users?
26. Which integration tests prove write-path coverage better than mocking repositories?
27. When multiple services write to the same keyspace, why is enabling auditing in only one service insufficient?

**Key takeaway:** **Spring Data Cassandra auditing applies to operations flowing through matching entity mapping/callbacks; it is not a Cassandra trigger running on every CQL statement.** When writing via `@Query`, `CqlTemplate`, `CqlSession`, async/reactive flows, or batches, **audit columns must be verified and written explicitly per contract**. With LWTs, mutation metadata applies only if the condition holds; `false` and timeouts require distinct handling. When an immutable history is needed instead of just the latest modifier, design dedicated event/audit trails, idempotency, and multi-table recovery workflows. Every choice must still respect **partition keys, consistency, paging, TTL/tombstones, and distributed data performance**.
