# Auditing limits with bulk DML and out-of-band updates

A ticket-expiration job processes tens of thousands of rows with a single `UPDATE` statement. Ticket statuses changed, yet `last_modified_at` and `last_modified_by` still hold old values. Adding `@LastModifiedDate`, calling the method from a `@Transactional` service, or switching the SQL statement to JPQL does not solve this by itself.

The cause lies in the data-write path. Spring Data JPA auditing is tied to the entity lifecycle via `AuditingEntityListener`. Bulk DML updates sets of rows in the database rather than performing a per-entity update with callbacks for each row. JDBC commands, SQL scripts, or other applications also do not pass through this JPA application's listener. [Spring Data JPA: AuditingEntityListener](https://docs.spring.io/spring-data/data-jpa/docs/3.5.0/api/org/springframework/data/jpa/domain/support/AuditingEntityListener.html)

This lesson focuses on that boundary: which write paths automatic auditing covers, how to keep metadata accurate when bulk DML is needed, and how to design when multiple writers modify the same database. Examples use Spring Data JPA 3.5, Hibernate ORM 6.6, Java 17+, and `jakarta.persistence`. Native SQL snippets and trigger mechanisms must be adapted to your actual DBMS.

## 1. Where does standard auditing operate?

Spring Data provides `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, and `@LastModifiedBy` to record entity creation and modification metadata. You must enable the auditing infrastructure, register the entity listener, and provide `AuditorAware<T>` when tracking actors. [Spring Data JPA 3.5: Auditing](https://docs.spring.io/spring-data/jpa/reference/3.5/auditing.html)

A managed-entity update flow can be pictured as follows:

```text
Service mở giao dịch
        |
        v
Tải entity vào persistence context
        |
        v
Thay đổi trạng thái entity
        |
        v
JPA provider xử lý cập nhật và callback vòng đời
        |
        v
AuditingEntityListener điền metadata
        |
        v
SQL ghi trạng thái và metadata xuống database
```

Callback timing is tied to when the provider synchronizes entities, not necessarily matching the exact moment `save()` is called. A `save()` call is also not a contract that SQL `UPDATE` always runs, such as when there are no changes to write according to the provider's mechanism.

Conversely, bulk JPQL follows a different path:

```text
Service mở giao dịch
        |
        v
Thực thi UPDATE ... WHERE ... theo tập hợp
        |
        v
Database cập nhật các dòng phù hợp
```

There is no step loading each entity and running listeners on each object. Pending entity changes may be flushed before the DML statement, yet that is a different activity from auditing all rows affected by the bulk DML.

The question to ask is not merely "are we using a repository?", but "does this method use the entity write path or a direct write path?" A method sitting inside `JpaRepository` can still execute bulk DML.

## 2. Coverage scope table

| Write path | Per-entity auditing listener | Responsibilities to examine |
| --- | --- | --- |
| Persist entity with auditing configured | Runs in the corresponding lifecycle path | Valid infrastructure, auditor, and time source |
| Modify managed entity then flush | Runs in the corresponding entity update path | Changes actually synchronized and transaction succeeds |
| JPQL bulk `UPDATE` or `DELETE` | Does not run per row for the bulk statement | Explicit audit updates or alternative mechanism |
| `CriteriaUpdate` or `CriteriaDelete` | Also a bulk operation | Do not infer per-entity callbacks from using Criteria |
| Native SQL DML via EntityManager | Does not automatically fire callbacks per SQL row | Audit columns, in-memory context, and version |
| JDBC or data-import tools | Does not go through JPA listeners | Audit-writing contract for that write path |
| Operational scripts, data migrations, other apps | Does not go through this app's listeners | Shared database rules or unified write procedures |

With direct updates, metadata outcomes do not necessarily remain untouched. The SQL statement may explicitly assign audit columns; the database may have triggers; previously dirty entities may have flushed. The precise conclusion is that the auditing listener does not automatically cover rows affected by bulk DML—not that every bulk DML statement guarantees timestamp columns stay frozen.

## 3. Minimal example setup

The example manages tickets with statuses `OPEN` and `EXPIRED`. All public types below belong to package `com.example.ticket`, each placed in its corresponding Java file in the practice application.

### 3.1. Enabling auditing with an explicit time source

```java
package com.example.ticket;

import java.time.Clock;
import java.time.Instant;
import java.util.Optional;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.auditing.DateTimeProvider;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.jpa.repository.config.EnableJpaAuditing;

@Configuration
@EnableJpaAuditing(
    auditorAwareRef = "ticketAuditor",
    dateTimeProviderRef = "ticketAuditTime"
)
public class TicketAuditConfiguration {

    @Bean
    Clock ticketClock() {
        return Clock.systemUTC();
    }

    @Bean
    DateTimeProvider ticketAuditTime(Clock ticketClock) {
        return () -> Optional.of(Instant.now(ticketClock));
    }

    @Bean
    AuditorAware<String> ticketAuditor() {
        // Danh tính cố định chỉ dành cho ví dụ thực hành.
        return () -> Optional.of("training:ticket-service");
    }
}
```

The example intentionally uses a fixed identity to separate bulk DML concerns from authentication integration. In a real application, the user or system task identity must come from a trustworthy source. Never accept a client-supplied `modifiedBy` field directly and treat it as a verified identity.

Ensure auditing components and dependencies are configured per the documentation for the version in use; Spring Data JPA states requirements related to `spring-aspects`. Here the listener is registered on the entity via `@EntityListeners`, so there is no need to register it a second time by another method for the same example. [Spring Data JPA: auditing configuration](https://docs.spring.io/spring-data/jpa/reference/3.5/auditing.html)

### 3.2. Entity with metadata and version

```java
package com.example.ticket;

public enum TicketStatus {
    OPEN,
    EXPIRED
}
```

```java
package com.example.ticket;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EntityListeners;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.time.Instant;
import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.jpa.domain.support.AuditingEntityListener;

@Entity
@Table(name = "support_ticket")
@EntityListeners(AuditingEntityListener.class)
public class Ticket {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private TicketStatus status;

    @Column(name = "expires_at", nullable = false)
    private Instant expiresAt;

    @CreatedDate
    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt;

    @CreatedBy
    @Column(name = "created_by", nullable = false, updatable = false)
    private String createdBy;

    @LastModifiedDate
    @Column(name = "last_modified_at", nullable = false)
    private Instant lastModifiedAt;

    @LastModifiedBy
    @Column(name = "last_modified_by", nullable = false)
    private String lastModifiedBy;

    @Version
    private long version;

    protected Ticket() {
    }

    public Ticket(Instant expiresAt) {
        this.status = TicketStatus.OPEN;
        this.expiresAt = expiresAt;
    }

    public void expire() {
        if (status != TicketStatus.OPEN) {
            throw new IllegalStateException("Chỉ vé OPEN mới được hết hạn");
        }
        status = TicketStatus.EXPIRED;
    }

    public Long getId() { return id; }
    public TicketStatus getStatus() { return status; }
    public Instant getExpiresAt() { return expiresAt; }
    public Instant getCreatedAt() { return createdAt; }
    public String getCreatedBy() { return createdBy; }
    public Instant getLastModifiedAt() { return lastModifiedAt; }
    public String getLastModifiedBy() { return lastModifiedBy; }
    public long getVersion() { return version; }
}
```

The example keeps the default auditing behavior on creation: modification metadata is also populated upon creation per default settings. If an application changes that policy, null constraints and test expectations must be adjusted accordingly. What later sections compare is metadata before and after a real update, without assuming creation-time values start null.

`updatable = false` on creation columns restricts JPA from emitting ordinary updates to those columns. It is not a database privilege: external SQL must still obey the policy of preserving creation metadata.

## 4. Comparing bulk without audit vs bulk with explicit audit

### 4.1. Repository demonstrating two different contracts

```java
package com.example.ticket;

import java.time.Instant;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface TicketRepository extends JpaRepository<Ticket, Long> {

    @Modifying(flushAutomatically = true, clearAutomatically = true)
    @Query("""
            update Ticket t
            set t.status = :newStatus
            where t.status = :oldStatus
              and t.expiresAt < :cutoff
            """)
    int changeStatusWithoutAudit(
        @Param("oldStatus") TicketStatus oldStatus,
        @Param("newStatus") TicketStatus newStatus,
        @Param("cutoff") Instant cutoff);

    @Modifying(flushAutomatically = true, clearAutomatically = true)
    @Query("""
            update Ticket t
            set t.status = :newStatus,
                t.lastModifiedAt = :changedAt,
                t.lastModifiedBy = :actor,
                t.version = t.version + 1
            where t.status = :oldStatus
              and t.expiresAt < :cutoff
            """)
    int changeStatusWithAudit(
        @Param("oldStatus") TicketStatus oldStatus,
        @Param("newStatus") TicketStatus newStatus,
        @Param("cutoff") Instant cutoff,
        @Param("changedAt") Instant changedAt,
        @Param("actor") String actor);
}
```

The first method intentionally omits audit assignment to reproduce the limitation; it is not a pattern for a system requiring accurate metadata on every update. The second method assigns audit fields directly in the same statement changing status. It does not "re-enable the listener"; it executes a different write contract expressed explicitly in JPQL.

The two creation columns do not appear in the `SET` clause because expiration does not create new tickets. All rows affected in one call receive the same `changedAt` and `actor`. This expresses "the same processing batch," not a claim that every row was physically written by the database at the exact same instant.

`@Modifying` lets Spring Data execute the query as a data-modifying operation. It does not provide a transaction or add audit columns to the query by itself. The example places the write boundary in the service below.

### 4.2. Service providing trustworthy time and identity

```java
package com.example.ticket;

import java.time.Clock;
import java.time.Instant;
import org.springframework.data.domain.AuditorAware;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@Transactional
public class TicketCommandService {

    private final TicketRepository repository;
    private final Clock clock;
    private final AuditorAware<String> auditorAware;

    public TicketCommandService(TicketRepository repository,
                                Clock clock,
                                AuditorAware<String> auditorAware) {
        this.repository = repository;
        this.clock = clock;
        this.auditorAware = auditorAware;
    }

    public void expireOne(long id) {
        Ticket ticket = repository.findById(id).orElseThrow();
        ticket.expire();
    }

    public int demonstrateMissingAudit(Instant cutoff) {
        return repository.changeStatusWithoutAudit(
            TicketStatus.OPEN, TicketStatus.EXPIRED, cutoff);
    }

    public int expireMany(Instant cutoff) {
        String actor = auditorAware.getCurrentAuditor()
            .filter(value -> !value.isBlank())
            .orElseThrow(() -> new IllegalStateException(
                "Thiếu danh tính của tác vụ hết hạn"));

        Instant changedAt = clock.instant();

        return repository.changeStatusWithAudit(
            TicketStatus.OPEN,
            TicketStatus.EXPIRED,
            cutoff,
            changedAt,
            actor);
    }
}
```

`expireOne()` uses the managed-entity path so the auditing listener gets a chance to run when updates synchronize. `demonstrateMissingAudit()` is an experimental path showing metadata is not filled automatically. `expireMany()` is a bulk path with an explicit audit policy. Methods are invoked through the Spring proxy from outside and use a write-capable transaction.

Sharing `Clock` with `DateTimeProvider` ensures write paths use one consistent application time source. In tests it can be swapped for a controllable clock. Identity is fetched from the same trustworthy mechanism as the entity-update path, rather than taking an arbitrary name from a request.

In systems with multiple `AuditorAware` or `Clock` beans, select the right bean with an appropriate qualifier. Background tasks must also have concrete system identities; lacking an HTTP user is no reason to record the last human user's name or leave mandatory metadata blank.

The returned row count helps observe the task, yet does not by itself confirm all business requirements. `0` can mean no tickets matched or tickets were already processed earlier. Re-running with `status = OPEN` will not re-update already expired tickets, thus avoiding refreshing their audit timestamps simply because the job ran again.

## 5. flushAutomatically and clearAutomatically solve different things

According to the Spring Data JPA API, `flushAutomatically` requests flushing the persistence context before the query; `clearAutomatically` requests clearing after execution. Both default to `false`. They do not add callbacks for individual rows of the query. [Spring Data JPA: Modifying](https://docs.spring.io/spring-data/jpa/reference/3.5/api/java/org/springframework/data/jpa/repository/Modifying.html)

### 5.1. Flush can make auditing appear without auditing the bulk rows

Suppose before calling bulk, the service modified a managed entity. Flushing can synchronize that entity and run auditing for it. Afterward, bulk updates ten thousand other rows. Seeing one call to `AuditorAware` or one entity with a new timestamp does not prove those ten thousand rows were also handled by the listener.

Separate two events:

```text
Flush các thay đổi entity đang chờ
    -> Có callback trên đường cập nhật entity tương ứng

Thực thi bulk UPDATE
    -> Không có callback cho từng dòng bị bulk tác động
```

In a reproduction test, start with a context having no pending entity mutations waiting to flush. That keeps the experiment from mixing effects of the two write paths.

### 5.2. Clear avoids re-reading stale state from the context

Jakarta Persistence specifies that the persistence context is not automatically synchronized with bulk update or delete results. Therefore, the database may have changed state while an already-loaded `Ticket` still holds `OPEN` in memory. [Jakarta Persistence 3.1: Bulk Update and Delete](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1#bulk-update-and-delete-operations)

After clear, old entities become detached. Fields on that Java object do not automatically swap to new data. You must reload or use a fresh context to observe the database:

```java
Ticket oldReference = entityManager.find(Ticket.class, id);
// Repository chạy bulk với clearAutomatically = true.
repository.changeStatusWithAudit(
    TicketStatus.OPEN, TicketStatus.EXPIRED,
    cutoff, changedAt, actor);

boolean stillManaged = entityManager.contains(oldReference); // false
Ticket reloaded = entityManager.find(Ticket.class, id);
```

The snippet assumes `id` belongs to the set of tickets matching the bulk condition. `oldReference` remains the old object; `reloaded` is used to observe the new state. `clearAutomatically` clears the entire associated persistence context, not just tickets touched by the query.

If you clear while unflushed changes still exist, those changes can be lost from synchronization. Both flags are enabled in the example to demonstrate the order flush-first, clear-after, yet you must still weigh the impact on all work inside the transaction. A separate bulk boundary, without mixing other entities being edited, is usually easier to understand and test.

Clear also does not synchronize application caches, already-returned DTOs, sessions of other requests, or data held by other systems. If those copies matter, design an explicit update or invalidation policy.

## 6. Auditing and optimistic locking must be designed together

Bulk DML does not automatically perform optimistic locking checks like managed-entity updates do. Jakarta Persistence requires the application to handle versions deliberately when maintaining equivalent behavior for bulk operations. [Jakarta Persistence: bulk operations](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html#bulk-update-and-delete-operations)

The audited bulk example increments `version` so a stale entity held elsewhere cannot overwrite normally while still matching the old version. However, incrementing version does not mean the bulk query checked an expected version per row before modifying.

Distinguish:

| Design | Guarantee expressed |
| --- | --- |
| `set version = version + 1` | Increments the revision of updated rows |
| `where id = :id and version = :expectedVersion` | Modifies only rows still at the revision the caller expects |
| Both condition check and version increment | One way to build an explicit conditional update |

For a batch expiration job, status and time conditions may be the right contract. For a command editing a single ticket based on user-read data, consider expected version and handling the case where updated row count equals `0`.

If a script outside JPA alters data without incrementing version per the shared convention, an old entity in the application may fail to notice the revision changed. Accurate audit metadata does not fix lost updates; proper versions do not synthesize audit identities. These are two complementary responsibilities.

## 7. Updates outside JPA require a shared write contract

### 7.1. Native SQL via JPA is still direct SQL

An `UPDATE` written as a native query does not become an entity update merely because it runs through EntityManager or a repository. Columns needing updates must appear in the SQL or be handled by a database mechanism.

A statement with equivalent intent to the audited bulk update might look like:

```sql
UPDATE support_ticket
SET status = 'EXPIRED',
    last_modified_at = :changedAt,
    last_modified_by = :actor,
    version = version + 1
WHERE status = 'OPEN'
  AND expires_at < :cutoff;
```

The names `:changedAt`, `:actor`, `:cutoff` illustrate parameters bound by the data-access tool, not verbatim syntax to paste into every SQL console. Check how `Instant` is bound, column temporal types, and database precision.

If the SQL omits metadata and the database has no supplementary mechanism, JPA listeners do not run in its place. The fact that EntityManager may flush before a native query also does not fire callbacks for each row the SQL affects.

### 7.2. Same transaction does not mean same callbacks

A service may use `JdbcTemplate` sharing the datasource and transaction properly integrated with JPA. Transaction atomicity can be coordinated, yet JDBC still does not turn individual updated rows into entity lifecycle events.

Verify two requirements separately:

- Do JPA and JDBC changes participate together in the intended transaction?
- Does each write path fulfill the audit policy properly?

Proving shared rollback works does not prove metadata is populated. Conversely, two SQL statements that both set audits correctly yet run in two independent transactions still fail the all-or-nothing requirement.

### 7.3. Scripts and other apps do not know your Spring context

A maintenance script, ingestion process, or another application may access the same table. They do not have the current application's `AuditorAware` and `DateTimeProvider`. If the table requires consistent auditing, the write contract must state clearly:

| Component | Question that must be agreed upon |
| --- | --- |
| Identity | Which user ID, service ID, or job ID is used; which source is trusted? |
| Time | Application or database decides; what timezone and precision? |
| Creation metadata | Which columns must remain untouched when modifying old records? |
| Modification metadata | Which columns must a business change update? |
| Version | How must direct write paths increment or check revisions? |
| Boundary | Are audit updates and business changes in the same transaction? |
| Data scope | Where are tenant, status, and authorization conditions enforced? |

For historical data migrations, "original event timestamp" and "data re-import timestamp" can be two different concepts. Never blindly assign `now()` to all metadata and treat it as original history. Separate fields for ingestion time or data source info may be needed.

## 8. Choosing mechanisms by required coverage scope

### 8.1. Entity updates when per-object behavior is needed

If volume is suitable and each entity needs rule checks, callbacks, or cascades, loading and modifying entities can be a clear option. Existing auditing continues working along the corresponding lifecycle path.

For large datasets, process in reasonable chunks and manage persistence context size. Do not load the entire table into a single list just to preserve callbacks. Switching from bulk to an entity loop changes cost, SQL count, and transaction hold duration; evaluate under realistic load.

### 8.2. Explicit audit assignment in all app-controlled bulk paths

This fits when the application controls write paths and needs set-based update speed. Timestamp and actor are bound alongside business conditions; metadata and state change together in one statement.

The weakness is that query authors can forget a column or skip version conventions. Mitigate risk by centralizing operations in clear-purpose services/repositories and writing contract tests for each critical bulk path. Never expose a generic "run arbitrary SQL" method assuming every caller remembers all audit rules.

### 8.3. Database mechanisms when multiple write sources exist

Controlled database triggers or routines can enforce rules where write paths converge. However, triggers are a separate design, not a feature auto-generated from Spring Data annotations.

Decide who owns the audit columns. If both the app listener and a trigger set `last_modified_at`, last-writer-wins rules must be defined. If the database generates the value, the in-memory entity may not yet know it; configure refresh or generated-value retrieval per the appropriate provider.

Databases typically know the connection account, yet many application users may share one pool account. To record a business user ID, you need a trustworthy context-passing method with a clear lifecycle. If using session state, prevent the previous request's identity from lingering on a reused connection. Concrete designs depend on the database, driver, and pool.

A column default on `INSERT` does not automatically become an update rule on every `UPDATE`. Distinguish defaults, triggers, generated columns, and DBMS-specific capabilities.

### 8.4. Do not leave metadata ownership ambiguous

| Option | Suitable scope | What must be verified |
| --- | --- | --- |
| Auditing listener | Application's entity persist/update paths | Callbacks, auditor, and time source |
| Explicitly audited bulk | App-controlled bulk queries | SET clause, conditions, version, and transaction |
| Database trigger/routine | Multiple write sources needing shared rules | Trigger scope, actor context, and reading back values |
| Separate history or events | Need to retain multiple changes, reasons, before/after | Atomicity, identity, completeness across write paths |

Mechanisms can be combined, yet responsibilities must be documented. A column decided by the database should not simultaneously be treated as the exact time of another application clock without reconciliation rules.

## 9. Bulk deletes and limits of metadata on current rows

A `DELETE FROM Ticket ...` query is a bulk delete. `deleteAllInBatch` also does not carry the same callback and cascade semantics as deleting individual entities. The Spring Data JPA API warns about not emitting JPA lifecycle events and potential context desynchronization. [Spring Data JPA: JpaRepository](https://docs.spring.io/spring-data/jpa/docs/3.5.x/api/org/springframework/data/jpa/repository/JpaRepository.html)

Derived deletes execute differently. For example, `deleteByStatus(...)` may query entities and delete each object so the provider invokes `@PreRemove`; it is not behaviorally equivalent to a hand-written bulk query. With many rows, this has memory and performance consequences. [Spring Data JPA: Derived Delete Queries](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/query-methods.html#jpa.modifying-queries.derived-delete)

Even with delete callbacks, the four auditing fields on an entity do not create a deletion history by themselves. A deleted row no longer has anywhere to store `last_modified_by`. `AuditingEntityListener` tracks creation and updates, not a system recording all deletion events.

If you need to know who deleted which ticket and why, add a dedicated storage mechanism: business events, a history table, or a database mechanism built for that purpose. A log saying "deleted 5,000 rows" helps operations yet does not supply the list of individual rows and pre-deletion state.

Soft deletes via bulk update must also set audit columns and handle versions per convention. Renaming the operation from `DELETE` to `UPDATE deleted = true` does not make listeners cover the bulk statement automatically.

## 10. Basic auditing is not a complete change history

`last_modified_at` and `last_modified_by` hold metadata only for the current state. When a ticket is edited three times, those two columns do not retain all three edits, do not store before/after values, and do not know the business reason for each edit.

Similarly, an in-memory callback event does not prove the transaction committed. If the transaction rolls back, an external notification sent earlier must never be treated as proof that data changed. When durable events must accompany data changes, design corresponding atomicity, such as writing an event record in the same transaction with a proper forwarding flow.

For bulk operations, specify history granularity: one event for the whole job, or one event per ticket. The two requirements carry different costs and data models. If selecting rows to log history with one query and updating with another, account for concurrency so both sets truly match; repeating the same WHERE clause twice does not guarantee that by itself.

## 11. Practicing tests at the right boundaries

The following cases use a test database and are designed to distinguish write paths. If the goal is testing native SQL, triggers, or routines, use a DBMS representative of deployment rather than relying solely on an embedded database.

### 11.1. Controlling time and identity

Prepare fixtures at time `T0` with auditor `user:creator`. After fixtures are saved, advance the test clock to `T1` and switch auditor to `job:ticket-expirer`. Never use `Thread.sleep()` expecting timestamps to differ; use a controllable time bean or explicitly bound values.

For audited bulk queries, compare timestamps after accounting for database column precision. Do not assume every database preserves full nanosecond precision of `Instant`.

### 11.2. Minimum test matrix

| Test case | Expected change | Expected metadata |
| --- | --- | --- |
| Persist new ticket | OPEN row exists | Creation metadata matches fixture auditor and clock |
| Call `expireOne()` | Status EXPIRED | Modification metadata from listener; creation metadata unchanged |
| Bulk without audit assignment | Matching rows change status | Without triggers or pending mutations, modification metadata is not repopulated |
| Audited bulk | Only matching rows change | Timestamp, actor, and version match explicit query |
| Ticket outside cutoff | Status unchanged | Metadata and version unchanged |
| Re-run job after ticket is EXPIRED | Does not re-update that ticket | No new modification recorded due to OPEN condition |
| JDBC without audit assignment | Changes per SQL | Not filled in by JPA listener |
| Write path with trigger | Changes per database policy | Post-commit values match trigger contract |
| Transaction rolls back | Business changes not kept | Corresponding transactional metadata not kept |

Do not lump all cases into one fixture and keep reusing stale entities. Each case should have clear data and context so you know which mechanism produced the outcome.

### 11.3. Re-reading with a fresh context

After the operation, flush if needed for the test's objective, finish the appropriate transaction boundary, and re-read using a fresh persistence context. A `findById()` in the same context can return the old object. `clearAutomatically = true` helps on some repository paths, yet does not replace read-verification design across the entire test suite.

When verifying post-commit data, do not rely solely on always-rolling-back test transactions. You can call the service from a test without a pre-opened transaction, then read in a new transaction and explicitly clean up fixtures. `@DataJpaTest` normally wraps tests in a transaction, so understand clearly whether it is testing flush or commit.

### 11.4. Verifying coverage limits, not just listener call counts

A mock verifying `AuditorAware` was called is insufficient to prove metadata across all bulk rows is correct. Flushing another entity could also trigger that call.

Primary assertions should read business, audit, and version columns from affected rows and unaffected control rows. SQL logs or listener checks can explain outcomes, yet persisted data verified after the boundary is the direct functional evidence.

For mechanisms protecting multiple write sources, add cases executing through the actual JDBC path or supported account/tool. Testing only the repository does not prove maintenance scripts obey the contract.

## 12. Quick diagnosis and self-check questions

| Symptom | First check |
| --- | --- |
| Status changed yet audit is stale | Using bulk/native/JDBC without SET on audit columns? |
| Clear enabled yet audit still unchanged | Clear only handles context; did query set metadata or does DB have a mechanism? |
| Listener runs sometimes, not other times | Pending dirty entities flushed before bulk? Different write paths? |
| Database right yet API returns stale audit | Object held from before bulk or trigger-generated values never reloaded? |
| Script overwrites user changes | Version conventions and update conditions maintained outside JPA? |
| Audit records previous request's user | Actor context lingering on reused thread or connection? |
| After deletion nobody knows who deleted | Only current-row metadata present, or separate deletion-history mechanism? |

Answer these questions before choosing an implementation:

1. Why do `expireOne()` and bulk JPQL behave differently for auditing even though both use the repository?
2. Under what condition can `flushAutomatically` trigger a callback without auditing every bulk row?
3. After clear, why does a Java variable referencing the old entity still hold stale state?
4. Why is setting `lastModifiedAt` accurately insufficient to prevent overwrites from an entity with an old version?
5. How does incrementing version in bulk differ from checking an expected version?
6. What conventions beyond column structure must another app writing to the same table know?
7. If the database owns audit timestamps, how does a managed entity receive that value?
8. Why does a shared database account not identify business users automatically?
9. Can the four current auditing fields answer who made the second edit or who deleted a row?
10. What must a test read and compare to prove an audited bulk contract is enforced?

The boundary to remember is write-path scope. Auditing listeners serve the configured entity lifecycle; bulk DML and out-of-band updates require an explicit contract. Clearly assign ownership of time, identity, versions, and history, then verify each write path against actually persisted data.
