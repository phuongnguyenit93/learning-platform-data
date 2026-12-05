# Controlling Time Sources and Actors

When an order is created, edited, or transitions status, systems typically want to know **who performed the action** and **at what time**. In **Spring Data Cassandra**, the `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, and `@LastModifiedBy` annotations along with the **auditing** mechanism populate these fields when entities pass through the framework's mapping paths.

However, auditing is not trustworthy merely because a class carries all four annotations. A real-world application must also answer: where does the clock come from, what timezone and precision apply, which actor identities are accepted, what do background jobs without HTTP requests record, how do async/reactive flows propagate context, can clients spoof modifiers, and does a direct CQL mutation pass through Spring Data auditing?

This lesson belongs to the **Entity Lifecycle and Auditing** chapter of the **SPRING_DATA_CASSANDRA** module: accessing Apache Cassandra via entity mapping, repositories, `CassandraTemplate`, and CQL while respecting query-driven design, partition keys, consistency, paging, and distributed data behavior.

**Ultimate goal:** establish a consistent *audit contract* across write paths that can be tested, observed, and handled on failure—never confusing entity metadata with an immutable history or with write timestamps used for last-write-wins.

## 1. Questions Auditing Must Answer

Suppose a service handles a command transitioning an order `NEW → PAID`:

~~~text
HTTP request from user U123
    |
    | 1. Authenticate and verify tenant/permissions
    v
Application loads order (version=4)
    |
    | 2. Validate state transition
    v
Application updates order and saves via Spring Data
    |
    | 3. Auditing populates modifier/modification time
    | 4. Optimistic locking/LWT checks version if configured
    v
Cassandra: status=PAID, updated_at, updated_by, version=5
~~~

A sound design must clearly answer:

1. **Time source:** backend, client, external event source, or database? Which clock is trusted?
2. **Actor source:** Spring Security principal, service identity, scheduler, or consumer?
3. **Trust boundary:** who is permitted to set `createdBy`, `updatedBy`, and timestamps?
4. **Entity lifecycle:** when is an entity created vs. edited, and when do raw CQL/batch writes omit auditing callbacks?
5. **Concurrency:** can two writers reading the same version cause lost updates?
6. **Completeness:** do auditing fields reflect only **current values** or provide evidence of every historical change?
7. **Reporting:** if filtering by actor/date is required, does a table exist for that access pattern?
8. **Operations:** how are clock skew, lost identity context, retries, late events, and backfills handled?

Saying "turn on auditing and we're done" addresses only part of the problem.

## 2. The Four Auditing Fields and Their Scope

| Annotation | Suggested CQL Column | Meaning | When Typically Populated |
|---|---|---|---|
| `@CreatedDate` | `created_at timestamp` | Timestamp when entity is created per Spring Data lifecycle | When framework treats entity as **new** |
| `@LastModifiedDate` | `updated_at timestamp` | Timestamp when framework processes a change | During supported updates, and optionally on creation |
| `@CreatedBy` | `created_by text` | Creating actor | When entity is treated as new and an auditor exists |
| `@LastModifiedBy` | `updated_by text` | Actor for current edit | When update is handled by auditing and an auditor exists |

These annotations belong to **Spring Data Commons**, imported from `org.springframework.data.annotation`, not JPA:

~~~java
import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
~~~

These are **ordinary data columns**; they are neither an immutable log nor metadata automatically written by Apache Cassandra based on column names.

### 2.1. A Snapshot Is Not History

~~~text
Save 1: CREATE by user:101 at 09:00
    created_at = 09:00
    created_by = user:101
    updated_at = 09:00 (if configured to set modified on create)
    updated_by = user:101

Save 2: UPDATE by user:202 at 09:15
    updated_at = 09:15
    updated_by = user:202

Save 3: UPDATE by svc:billing at 09:20
    updated_at = 09:20
    updated_by = svc:billing
~~~

After save 3, the row holds `updated_by=svc:billing`. The earlier `user:202` identity **is no longer in that column**. To retain complete history, you need a **dedicated audit events table** or event log with matching guarantees and retention (section 14).

### 2.2. Distinguish Owner, Creator, and Modifier

Do not confuse:

- **Owner:** who owns the resource, which can change over business workflows.
- **CreatedBy:** actor that created the entity in an application lifecycle write.
- **LastModifiedBy:** actor of the most recent recorded metadata update.
- **Authenticated principal:** identity authenticated on the current request.
- **Effective actor:** who bears business responsibility—either a user or a service acting *on behalf of* a user.

These concepts can diverge. When a background job updates an order, `updated_by` should reflect the job/service per contract rather than falsely attributing the edit to the original creator.

## 3. Time Types: CQL Timestamp Is Not Write Timestamp

With Cassandra, at least three time concepts exist:

| Type | How It Is Obtained | Purpose |
|---|---|---|
| **Application audit time** | `DateTimeProvider` / backend `Clock` | Values for `created_at`, `updated_at` |
| **Event time** | Domain-supplied payload column like `occurred_at` | When the business event actually occurred |
| **Write timestamp** | Mutation metadata from driver/coordinator or `USING TIMESTAMP` | Reconciling cell versions via LWW |

~~~sql
SELECT updated_at,
       WRITETIME(updated_at) AS updated_at_write_micros
FROM orders_by_id
WHERE tenant_id = ? AND order_id = ?;
~~~

- `updated_at` is a CQL `timestamp` column with **millisecond** precision.
- `WRITETIME(updated_at)` is **microsecond metadata** of the `updated_at` cell, not an alias for `updated_at`.
- These two timestamps can differ due to clock skew, retries, imports, explicit write timestamps, or audit-time policies.
- Updating `updated_at` does not force Cassandra to use that value as the mutation's write timestamp.

**Critical:** `@LastModifiedDate` is not a solution against lost updates. To prevent two writers from overwriting each other, use `@Version`/LWT or a CAS protocol enforcing business invariants.

### 3.1. Choosing Instant and UTC Representation

Use `java.time.Instant` for absolute points in time:

~~~java
import java.time.Instant;

Instant auditTime = Instant.parse("2026-11-25T09:00:00.123Z");
~~~

Cassandra stores CQL `timestamp` as a point in time at millisecond precision, **not a timezone ID** like `Asia/Ho_Chi_Minh`. User-timezone formatting belongs in the API/UI layer—never store a machine-timezone-dependent `LocalDateTime` pretending it is UTC.

If accepting `Instant` with nanoseconds, publish an explicit policy: truncate to milliseconds, round, or reject sub-millisecond inputs. Never write integration tests expecting `Instant.now()` nanosecond precision to survive a CQL `timestamp` round-trip unchanged.

## 4. Primary-Key Table to Illustrate Auditing

An application exposes an API to read/update **one order by tenant and ID**:

~~~sql
CREATE TABLE orders_by_id (
    tenant_id uuid,
    order_id uuid,
    status text,
    total_amount decimal,
    created_at timestamp,
    created_by text,
    updated_at timestamp,
    updated_by text,
    version bigint,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

| Column | Role |
|---|---|
| `tenant_id` | Partition key component 1, for tenant isolation |
| `order_id` | Partition key component 2, order identifier |
| `status`, `total_amount` | Business data |
| `created_at`, `updated_at` | Application-written timestamps |
| `created_by`, `updated_by` | Normalized actor identifiers |
| `version` | Spring Data optimistic locking, not a clock |

Point-read query:

~~~sql
SELECT tenant_id, order_id, status, total_amount,
       created_at, created_by, updated_at, updated_by, version
FROM orders_by_id
WHERE tenant_id = ? AND order_id = ?;
~~~

Supplying **both partition key components** is required to locate the row. Auditing creates no index and does not enable SQL-like full-table queries such as `SELECT * FROM orders_by_id WHERE updated_by = ?`. If you need "most recent changes by actor U," design a query table or dedicated audit events store (section 14).

### 4.1. Store Actor IDs, Not Arbitrary Sensitive Data

For example `created_by='user:7f39...'`, `updated_by='service:billing-settlement'`. Favor a **stable actor ID** or principal ID; avoid placing emails, access tokens, authorization headers, personal details, or raw JSON principals in `text` columns.

In multi-tenant systems, actor IDs must be interpreted within tenant scope and checked by authorization **before writing**. A string `user:123` does not prove that actor belongs to the target tenant.

## 5. Enabling Auditing and a Controllable Time Source

Spring Data Cassandra requires auditing enabled and an appropriate context. In a Spring Boot app using synchronous repositories/`CassandraTemplate`, reference configuration:

~~~java
package example.audit;

import java.time.Clock;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.auditing.DateTimeProvider;
import org.springframework.data.cassandra.config.EnableCassandraAuditing;

@Configuration
@EnableCassandraAuditing(
        auditorAwareRef = "requestAuditor",
        dateTimeProviderRef = "auditDateTimeProvider")
public class CassandraAuditingConfig {

    @Bean
    Clock auditClock() {
        return Clock.systemUTC();
    }

    @Bean("auditDateTimeProvider")
    DateTimeProvider auditDateTimeProvider(Clock auditClock) {
        return () -> Optional.of(
                Instant.now(auditClock)
                        .truncatedTo(ChronoUnit.MILLIS));
    }
}
~~~

Meaning:

1. `@EnableCassandraAuditing` turns on auditing on **supported Spring Data Cassandra paths**.
2. `DateTimeProvider` supplies timestamps for date/time auditing fields.
3. `Clock` is injected rather than scattering arbitrary `Instant.now()` calls across services and callbacks.
4. `truncatedTo(MILLIS)` makes the precision policy explicit and keeps Cassandra round-trip tests consistent.
5. `auditorAwareRef` names the bean selecting actors; we define it in section 6.

**Do not confuse this:** having a `Clock` bean **does not alter Cassandra's physical clock**, set driver write timestamps, or synchronize clocks across machines. It controls only the **application timestamp values written into audit columns**.

### 5.1. DateTimeProvider vs. a Plain Clock Bean

Merely declaring a `Clock` bean and calling `Instant.now(clock)` in a service does **not** make Spring Data auditing automatically use that `Clock`. Use `dateTimeProviderRef` to wire the time source explicitly into auditing callbacks.

When multiple modules register auditing or multiple `Clock`s exist, name beans explicitly and verify context startup. Never enable two duplicate auditing configurations randomly and guess which bean wins.

### 5.2. Precision When Storing Timestamps

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;

Instant supplied = Instant.parse("2026-11-25T09:00:00.123456789Z");
Instant stored = supplied.truncatedTo(ChronoUnit.MILLIS);

// stored == 2026-11-25T09:00:00.123Z
~~~

**Note:** truncation is an example policy, not a universal rule for every system. If microsecond or nanosecond event-time precision must be preserved, add dedicated columns/structures rather than forcing Cassandra's `timestamp` beyond what the type represents.

## 6. AuditorAware: Where Does Actor Identity Come From?

`AuditorAware<T>` belongs to Spring Data Commons:

~~~java
import org.springframework.data.domain.AuditorAware;
~~~

`T` matches the type of `@CreatedBy` and `@LastModifiedBy` fields. In this example, both are `String`. The provider resolves the **acting principal** from the current context.

### 6.1. Example Retrieving Authenticated Actor from Spring Security

~~~java
package example.audit;

import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.AuditorAware;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

@Configuration
public class AuditorProviderConfig {

    @Bean("requestAuditor")
    AuditorAware<String> requestAuditor() {
        return () -> {
            Authentication authentication =
                    SecurityContextHolder.getContext()
                            .getAuthentication();

            if (authentication == null
                    || !authentication.isAuthenticated()
                    || authentication instanceof AnonymousAuthenticationToken) {
                return Optional.empty();
            }

            // Example: the app configured authentication.getName()
            // to return a stable actor ID, NOT a token or email.
            return Optional.of(
                    "user:" + authentication.getName());
        };
    }
}
~~~

This is a **conditional example**: `authentication.getName()` serves as a **stable actor ID** only if your security setup guarantees that. Some providers return mutable usernames or emails; in those cases, extract the ID from a **verified custom principal or JWT claim** instead of storing `getName()` directly.

**Never take the actor from a request body**:

~~~json
{
  "orderId": "…",
  "status": "PAID",
  "updatedBy": "admin"
}
~~~

Client-supplied `updatedBy` is **untrusted**; any user could claim to be `admin`. Unless the API explicitly supports authenticated delegation ("acting on behalf of"), **ignore or reject** client-supplied actor fields and derive the actor from server-side security context.

### 6.2. Anonymous Requests Should Not Silently Become SYSTEM

When `AuditorAware` returns `Optional.empty()`, auditing has no actor to write. Never silently substitute `"SYSTEM"` for every request lacking a security context—that masks authentication or context-propagation bugs.

Distinguish clearly:

- **Requests requiring authentication:** missing actor ⇒ reject the request or fail authorization before saving.
- **Registered scheduled jobs:** explicit identity such as `service:retention-job`.
- **Message consumers:** `service:order-consumer`, optionally recording an originator when business rules need it.
- **Data migrations:** `service:migration-2026-11` or a traceable operator ID.
- **Permitted anonymous writes:** governed by an explicit policy, never faking a user ID.

If business rules **require** all four audit fields to be non-null, annotations alone **do not replace database constraints or domain validation**. Validate the actor before processing the command and verify persisted data afterward.

## 7. Entity Mapping All Four Auditing Fields

Composite key class with two partition key components:

~~~java
package example.orders;

import java.io.Serializable;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class OrderKey implements Serializable {
    private static final long serialVersionUID = 1L;

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "order_id", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private UUID orderId;

    public OrderKey() {}

    public OrderKey(UUID tenantId, UUID orderId) {
        this.tenantId = tenantId;
        this.orderId = orderId;
    }

    public UUID getTenantId() { return tenantId; }
    public void setTenantId(UUID value) { tenantId = value; }
    public UUID getOrderId() { return orderId; }
    public void setOrderId(UUID value) { orderId = value; }

    @Override
    public boolean equals(Object candidate) {
        if (this == candidate) return true;
        if (!(candidate instanceof OrderKey)) return false;
        OrderKey other = (OrderKey) candidate;
        return Objects.equals(tenantId, other.tenantId)
                && Objects.equals(orderId, other.orderId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, orderId);
    }
}
~~~

Entity:

~~~java
package example.orders;

import java.math.BigDecimal;
import java.time.Instant;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Version;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderState {

    @PrimaryKey
    private OrderKey id;

    @Column("status")
    private String status;

    @Column("total_amount")
    private BigDecimal totalAmount;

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

    @Version
    @Column("version")
    private Long version;

    public OrderState() {}

    public OrderState(OrderKey id, String status,
                      BigDecimal totalAmount) {
        this.id = id;
        this.status = status;
        this.totalAmount = totalAmount;
        // Let the framework/provider populate auditing and version.
    }

    public OrderKey getId() { return id; }
    public void setId(OrderKey value) { id = value; }
    public String getStatus() { return status; }
    public void setStatus(String value) { status = value; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public void setTotalAmount(BigDecimal value) { totalAmount = value; }
    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant value) { createdAt = value; }
    public String getCreatedBy() { return createdBy; }
    public void setCreatedBy(String value) { createdBy = value; }
    public Instant getUpdatedAt() { return updatedAt; }
    public void setUpdatedAt(Instant value) { updatedAt = value; }
    public String getUpdatedBy() { return updatedBy; }
    public void setUpdatedBy(String value) { updatedBy = value; }
    public Long getVersion() { return version; }
    public void setVersion(Long value) { version = value; }
}
~~~

The two `public` classes must live in **two separate Java files**. `@Version` enables optimistic locking on **Spring Data-supported single-entity operations**; it is not mandatory for auditing, yet is highly useful to prevent a stale writer from concurrently overwriting `status` and `updated_by`.

### 7.1. Keep createdBy/createdAt Out of Primary Keys

Audit fields should be **regular columns populated via the lifecycle**. Never put `created_by` or `created_at` into the primary key merely for display convenience—doing so ties row identity to actors/clocks and turns "fixing creator" into changing the key.

If you need to **query lists ordered by `created_at`**, design an access-pattern table keyed by date/customer/tenant with matching clustering keys. Primary keys serve query patterns; they do not double as auditing metadata.

## 8. Repository and the Create–Update Cycle

Repository:

~~~java
package example.orders;

import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderStateRepository
        extends CassandraRepository<OrderState, OrderKey> {
}
~~~

Create:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

OrderState created = repository.save(new OrderState(
        new OrderKey(tenantId, orderId),
        "NEW",
        new BigDecimal("125000.00")));
~~~

With auditing enabled, an actor supplied, and valid mappings, Spring populates `createdAt`/`createdBy` when treating the entity as new. Under common default configs/versions, `updatedAt`/`updatedBy` may also populate on creation, yet **never base a contract on that assumption without checking `modifyOnCreate` and your actual version**.

Read and update:

~~~java
OrderKey key = new OrderKey(tenantId, orderId);
OrderState current = repository.findById(key).orElseThrow();

current.setStatus("PAID");
OrderState saved = repository.save(current);

// createdAt and createdBy conceptually stay preserved.
// updatedAt and updatedBy are updated by auditing
// when the save passes through appropriate callbacks.
~~~

When the entity has `@Version Long version`, Spring Data Cassandra uses **LWT optimistic locking** on supported entity-level paths to reject stale updates. Catch `OptimisticLockingFailureException` at the service boundary and resolve conflicts instead of blind-retrying.

### 8.1. "New Entity" Is a Framework-Determined State

A row "never previously stored in Cassandra" differs from an object Spring Data **currently deems new**. The framework relies on metadata/newness detection, `@Version`, `@Id`, `Persistable`, or version-specific mechanisms.

If the application constructs a new object with a primary key matching an existing row yet a null version, the write may enter the conditional insert path rather than magically becoming "update while preserving `createdBy`."

**Specifically:** never call `setCreatedAt` with a client timestamp and then call `save` expecting callbacks to enforce every invariant. Test create/update behavior under your entity's exact state-detection strategy.

### 8.2. Deleting Does Not Auto-Record deletedBy

~~~java
repository.deleteById(new OrderKey(tenantId, orderId));
~~~

A delete is **not equivalent to an entity update**, so never assume `@LastModifiedBy`/`@LastModifiedDate` produces a durable deletion history. Once a row is deleted/tombstoned, its audit columns are no longer a reliable place to look up "who deleted it."

When deletion tracking is needed, use **versioned/audited soft deletes** or **dedicated audit events**, evaluating retention and consistency alongside the delete (section 14). Distinguish legal requirements to erase sensitive content from maintaining minimal audit records.

## 9. Callback Scope and Which Write Paths Run Auditing

Spring Data's auditing lives in the **entity mapping lifecycle**, tied to entity callbacks—not a trigger inside Apache Cassandra.

| Write Path | Uses Mapping Auditing? | Notes |
|---|---|---|
| `CassandraRepository.save(entity)` | **Yes**, when auditing is properly configured | Standard entity-level path |
| `CassandraTemplate.insert(entity)` | **Yes**, on supported mapping/callback paths | Test exact version behavior and options |
| `CassandraTemplate.update(entity)` | **Yes**, on supported mapping/callback paths | Distinct from query-based updates |
| `CassandraTemplate` with column-targeted `Query/Update` | **Not identical to entity lifecycle by default** | May bypass entity auditing callbacks |
| `CqlTemplate.execute("UPDATE ...")` | **Does not read entity annotations** | Must set audit fields explicitly |
| `CqlSession.execute(PreparedStatement)` | **No** | Driver sees only CQL and bound values |
| Handwritten `@Query` DML | **Do not assume** | Actual CQL determines audit fields |
| Batch DML | **Do not assume** parity with sequential `save`s | Verify lifecycle/optimistic locking separately |
| External `cqlsh` jobs or migrations | **No** | Bypasses Spring Data application callbacks |

**Version check note:** callback names, ordering, and `beforeConvert`/`beforeSave` scopes vary across Spring Data Cassandra releases. Before relying on auditing in a multi-writer system, write **integration tests on your exact dependency version** and inspect persisted CQL values after key write paths.

### 9.1. Raw CQL Must Populate Actor/Time Explicitly

~~~sql
UPDATE orders_by_id
SET status = ?,
    updated_at = ?,
    updated_by = ?
WHERE tenant_id = ? AND order_id = ?;
~~~

When `CqlTemplate` runs this statement, the DAO author must pass `updated_at` from a **trusted backend clock** and `updated_by` from a **trusted actor context**. Spring Data **does not rewrite raw CQL** to add these columns.

A common incident:

~~~text
Service A: repository.save(order)
    → status=PAID, updated_by=user:101

Service B: CqlSession UPDATE status='CANCELLED'
    → updates only status, leaves updated_by unchanged

Reader sees:
    status=CANCELLED, updated_by=user:101
~~~

The result misleads readers: `user:101` was **not** the last actor to change the order. All writers must share a unified protocol or emit dedicated events rather than merely putting annotations in one service.

## 10. Auditing and Optimistic Locking: Two Distinct Responsibilities

Two writers read the same `version=4`:

~~~text
T0: Order status=NEW, version=4

Writer A reads version=4
Writer B reads version=4

A wants status=PAID, actor=user:111
B wants status=CANCELLED, actor=user:222

If both write unconditionally:
    winner depends on LWW/write timestamps,
    audit fields may reflect mixed partial mutations.

If both use @Version LWT:
    one writer succeeds from version=4 → 5,
    the other is rejected for stale version.
~~~

Distinguish clearly:

- **Auditing** decides *which values populate created/updated fields*.
- **Optimistic locking** decides *whether the mutation applies if the version still matches*.
- **Cassandra write timestamps** decide *cell-level reconciliation* in storage.
- **Consistency levels** decide *how many replicas acknowledge* per configuration; they do not turn an `UPDATE` into CAS.

Never infer from a newer `updated_at` that a mutation will win. Never infer from `LOCAL_QUORUM` that two writers cannot suffer lost updates. When invariants matter, use LWT/`@Version` and enforce the protocol across all writers.

### 10.1. Does a Failed LWT Alter Audit Fields?

A conditional mutation that fails to apply **does not update Cassandra**, including `updated_by`/`updated_at` if part of that statement. Still, the in-memory Java object may already have had **auditing fields populated before the write failed**.

Hence, after `OptimisticLockingFailureException`, **never return the modified Java object as though it were saved**. Reload real state from Cassandra and handle according to domain rules.

## 11. Controlling Time Sources Across Multiple Instances

Suppose three app instances write to Cassandra:

~~~text
App A: clock skewed +18 seconds
App B: clock accurate
App C: clock skewed -7 seconds
~~~

If each instance calls `Instant.now()` against its local clock, `updated_at` may not reflect actual request order. Furthermore, if the Java Driver uses a **client-side timestamp generator**, clock skew also affects **write timestamps** and LWW reconciliation outcomes.

Two **distinct yet related** impacts:

1. **Wrong audit time:** "who modified last" reports misleading timestamps.
2. **Wrong write timestamp:** a mutation carrying a future timestamp can overwrite later real-time mutations.

### 11.1. Clock Synchronization and Drift Detection

- Use reliable NTP/clock synchronization across application hosts and cluster nodes.
- Monitor clock drift and alert above SLA thresholds.
- Establish a **trusted clock policy** across services.
- Never pass mobile/browser client timestamps into `DateTimeProvider` for system auditing.
- Never manipulate past/future write timestamps to "patch" audit history without understanding LWW consequences.
- When **business ordering** is required, use versions/sequences/CAS; even accurate clocks do not replace concurrency control.

### 11.2. Can "Database Time" Solve Everything?

Cassandra has no standard SQL triggers to auto-populate four auditing columns on every client mutation. Using `WRITETIME()` as a substitute for `updated_at` also fails: metadata is **per-cell**, microsecond-granularity, can differ across `status`, `updated_at`, and `updated_by`, and is not full history.

If policy demands centralized time, use a controlled **trusted time service / `Clock` abstraction**—but never turn every request into an RPC to a clock server without assessing availability, latency, and precision trade-offs.

### 11.3. Multiple Clock Reads Within One Command

If a service reads the clock for `updatedAt` and an auditing callback reads the clock again on the same entity, they may differ by a few milliseconds. Usually that is harmless if fields have distinct meanings, yet for a **command audit** requiring "all fields share one instant," capture an `AuditContext` containing actor and timestamp at the **command boundary** and reuse it across write paths.

Design this intentionally: a default `DateTimeProvider` reading "now" per callback **does not promise** every mutation across tables gets the exact same `Instant`.

## 12. Actors for Background Jobs, Consumers, Async, and Reactive

In standard synchronous HTTP requests, Spring Security's `SecurityContextHolder` holds the authentication. A background job or callback running on another thread **does not automatically share that context**.

| Write Source | Suggested Actor | Risk |
|---|---|---|
| Authenticated HTTP | `user:<stable-id>` | Spoofed principal if taken from request body |
| Scheduled job | `service:retention-job` | No request security context |
| Kafka/event consumer | `service:order-consumer` | Untrusted `initiatedBy` payload field |
| Data migration | `service:migration-<id>` | Raw CQL scripts bypass callbacks |
| Async task | Controlled actor snapshot passed explicitly | Thread-local context does not propagate automatically |
| Reactive pipeline | Reactive security context | Imperative thread-local is unreliable |
| Authorized admin impersonation | Effective actor / original actor pair | Losing delegator identity if storing only one field |

### 12.1. One Actor ID or Two?

When a support agent acts on a customer's behalf:

~~~text
effectiveActor = user:customer-17
initiatedBy    = user:support-agent-4
reason         = approved-support-action
~~~

If the system stores only a single `updated_by`, define **which actor holds responsibility** per contract. If auditing requires recording both the direct operator and the represented party, store **an audit event carrying both IDs**, the authorization grant, and reason—rather than stuffing complex JSON into a simple `updated_by` column.

### 12.2. Never Assume Security Context Crosses @Async

The following provides **no guarantee**:

~~~java
@Async
public void processLater(OrderCommand command) {
    repository.save(command.toEntity());
}
~~~

If `AuditorAware` reads `SecurityContextHolder` while the task runs on a thread pool, context may be **missing** or stale. Solve this deliberately:

- Pass an authenticated `AuditActor` / command metadata explicitly into the job.
- Use Spring Security's context-propagation mechanisms where genuinely needed.
- Never serialize access tokens across queues merely to carry context.
- Avoid homegrown `ThreadLocal` holders without strict cleanup, risking cross-task identity leaks.
- For authorized jobs, record the **service** as actor and store `initiatedBy` separately if needed.

### 12.3. ReactiveAuditorAware and Reactive Context

In reactive pipelines, identity usually lives in **Reactor Context**. Never rely on an imperative thread-local `AuditorAware` assuming it remains accurate across thread switches.

Depending on your Spring Data Cassandra / Spring Security versions, evaluate **reactive auditing support**, `ReactiveAuditorAware`, and `ReactiveSecurityContextHolder` integration on your stack. Rely on reactive auditing callbacks only when supported and configured cleanly; otherwise, **pass `AuditContext` explicitly** to the write boundary via `ReactiveCassandraTemplate`/driver.

Never call `.block()` on an event-loop thread just to fetch an actor or timestamp. Test actual actors across scheduler switches and retries/resubscriptions; a new Reactor subscription can trigger fresh callbacks and audit timestamps unless captured on the command.

### 12.4. Never Fake an Actor When Context Is Empty

Some apps default to `Optional.of("SYSTEM")` when no principal is found. That is a dangerous auditing bug if requests were supposed to be authenticated.

**Rule:** a "system" actor is valid only when **the execution path itself is explicitly a system operation**, never as a fallback for missing context. Separate authorization errors, context-propagation bugs, and legitimate background jobs cleanly.

## 13. An Explicit Audit Protocol for Direct CQL Paths

When a system updates via `CqlSession` instead of `repository.save(entity)`, **resolve the actor and timestamp in the authenticated service** and pass them into the DAO alongside expected version. Never let DAOs read actors from arbitrary request bodies or hardcode `updated_by='SYSTEM'` to mask configuration issues.

Command design:

~~~java
package example.orders;

import java.time.Instant;
import java.util.UUID;

public record StatusChangeCommand(
        UUID tenantId,
        UUID orderId,
        String nextStatus,
        long expectedVersion,
        String actorId,
        Instant auditTime) {
}
~~~

`actorId` and `auditTime` must come from a **trusted backend**. Never let controllers accept these two fields from clients; a service policy layer derives them from authentication context and `Clock`.

DAO with `IF version = ?`:

~~~java
package example.orders;

import java.time.Instant;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class AuditedStatusDao {
    private final CqlSession session;
    private final PreparedStatement update;

    public AuditedStatusDao(CqlSession session) {
        this.session = session;
        this.update = session.prepare(
                "UPDATE orders_by_id " +
                "SET status = ?, updated_at = ?, " +
                "updated_by = ?, version = ? " +
                "WHERE tenant_id = ? AND order_id = ? " +
                "IF version = ?");
    }

    public boolean tryChange(StatusChangeCommand command) {
        if (command.actorId() == null
                || command.actorId().isBlank()) {
            throw new IllegalArgumentException("Trusted actor required");
        }
        if (command.auditTime() == null) {
            throw new IllegalArgumentException("Audit time required");
        }

        long nextVersion =
                Math.addExact(command.expectedVersion(), 1L);

        Row result = session.execute(update.bind(
                command.nextStatus(),
                command.auditTime(),
                command.actorId(),
                nextVersion,
                command.tenantId(),
                command.orderId(),
                command.expectedVersion()
        )).one();

        if (result == null) {
            throw new IllegalStateException("Missing LWT result");
        }
        return result.getBoolean("[applied]");
    }
}
~~~

This is **explicit CAS** via the Java Driver, not auto-generated `@Version`. It returns `false` only when Cassandra reports the condition failed; on timeouts or transport errors, the outcome is **uncertain** and requires dedicated handling.

### 13.1. Principle of Capturing an Audit Context Once

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.temporal.ChronoUnit;

String trustedActor = actorResolver.requireActor(); // Pseudocode
Instant now = Instant.now(auditClock)
        .truncatedTo(ChronoUnit.MILLIS);

StatusChangeCommand cmd = new StatusChangeCommand(
        tenantId, orderId, "PAID", expectedVersion,
        trustedActor, now);
boolean applied = auditedStatusDao.tryChange(cmd);
~~~

`actorResolver.requireActor()` is an **application-implemented abstraction**, not a built-in Spring Data API. It must return a stable identifier from an authenticated context or fail closed.

**Why capture once?** A logical command should carry a single timestamp and actor even if multiple steps run underneath. On retries, if the contract preserves "original request time," keep the same `auditTime` and command ID instead of turning every retry into a brand-new business edit.

### 13.2. With CqlTemplate

~~~java
import java.time.Instant;
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.CqlOperations;

public void updateStatusWithoutCas(
        CqlOperations cql,
        UUID tenantId, UUID orderId,
        String nextStatus, String actorId, Instant auditTime) {

    cql.execute(
            "UPDATE orders_by_id " +
            "SET status = ?, updated_by = ?, updated_at = ? " +
            "WHERE tenant_id = ? AND order_id = ?",
            nextStatus, actorId, auditTime,
            tenantId, orderId);
}
~~~

This illustrates **supplying auditing columns** via `CqlTemplate`; it has **no optimistic locking**, since there is no `IF version`. Never mix this unconditional path alongside a version-aware repository on concurrency-sensitive data unless an explicit versioning/invariant protocol is enforced.

A successful `CqlOperations.execute(...)` call **does not return an affected-row count** proving the row existed. Cassandra uses upsert semantics; when existence or version conditions are needed, use appropriate LWTs and inspect `[applied]`.

### 13.3. Single-Entity Auditing Does Not Protect Batches

`CassandraBatchOperations` groups mutations; it is **not equivalent to calling `repository.save(entity)` sequentially with `@Version` optimistic locking**. Never assume entity auditing lifecycles and `@Version` semantics behave identically inside batches.

When a batch spans multiple tables/partitions, sharing one `AuditContext` aligns metadata values, yet **provides no cross-partition isolation**. Distinguish **consistency of chosen audit fields** from **atomic cross-row/cross-table commit visibility**.

## 14. When Is a Dedicated Audit History Table Required?

Four columns (`created_at/by` and `updated_at/by`) work well for **current snapshots**. Many problems ask more:

- Who transitioned the order from `NEW` to `PAID`, and why?
- Before deletion, what was `status`?
- Which entities did a background job modify in a given time window?
- How many times was a command retried, and was the final outcome confirmed?
- Which sequence of changes must be reconciled when a read model lags?

These questions require a separate **audit trail / event log**.

### 14.1. Audit Events Schema by Entity and Month

A read model retrieving an order's history within a month:

~~~sql
CREATE TABLE audit_changes_by_entity_month (
    tenant_id uuid,
    entity_type text,
    entity_id uuid,
    month_bucket date,
    changed_at timestamp,
    change_id uuid,
    actor_id text,
    action text,
    previous_version bigint,
    next_version bigint,
    request_id uuid,
    reason text,
    PRIMARY KEY (
        (tenant_id, entity_type, entity_id, month_bucket),
        changed_at, change_id
    )
) WITH CLUSTERING ORDER BY (
    changed_at DESC,
    change_id ASC
);
~~~

| Key/Column Component | Purpose |
|---|---|
| `(tenant_id, entity_type, entity_id, month_bucket)` | Targets one entity's history within a month |
| `changed_at DESC` | Reads newest events first |
| `change_id ASC` | Distinguishes multiple edits in the same millisecond |
| `actor_id` | Stable actor ID of the command |
| `previous_version/next_version` | Application ordering/preconditions |
| `request_id` | Correlates HTTP requests, commands, and traces |
| `reason` | Controlled reason code; avoid arbitrary sensitive text |

Query:

~~~sql
SELECT changed_at, change_id, actor_id, action,
       previous_version, next_version, request_id, reason
FROM audit_changes_by_entity_month
WHERE tenant_id = ?
  AND entity_type = ?
  AND entity_id = ?
  AND month_bucket = ?
LIMIT 50;
~~~

This schema **does not answer "all changes by actor X across the entire tenant."** That query requires a separate table keyed by `(tenant_id, actor_id, day_bucket)` or a dedicated search/audit-log system with proper governance.

### 14.2. Append-Only Is an Application Contract, Not Default Physical Protection

This table typically follows an append-only pattern:

~~~sql
INSERT INTO audit_changes_by_entity_month (
    tenant_id, entity_type, entity_id, month_bucket,
    changed_at, change_id, actor_id, action,
    previous_version, next_version, request_id, reason
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
IF NOT EXISTS;
~~~

`IF NOT EXISTS` prevents overwriting the same primary key, though LWT adds cost. Choose idempotency strategies suited to requirements—**not every audit event necessarily needs LWT**.

"Append-only" here means **the application refrains from arbitrary edits/deletes**. Cassandra still permits `DELETE`/`UPDATE` given credentials, so regulatory or tamper-evident auditing requires **access control, retention, backups, cryptographic integrity, or dedicated immutable log stores**. Never call a normal Cassandra table "immutable" merely because current code only issues `INSERT`s.

### 14.3. Writing State and Audit Events to Two Tables Is Not Atomic by Default

~~~text
Table A: orders_by_id
  UPDATE status=PAID, version=5

Table B: audit_changes_by_entity_month
  INSERT event "OrderPaid", changeId=E123
~~~

The two tables occupy separate physical keys/partitions. If one mutation succeeds and the other times out, state can change without an audit event—or vice versa. `@Version` on `orders_by_id` does not coordinate the audit table.

A multi-partition logged batch offers **batchlog atomicity** yet **no cross-partition isolation**, is not a global-snapshot SQL transaction, and does not automatically enforce `@Version` across multiple entities. Weigh performance, concurrency, and partial-outcome handling carefully.

When a system requires stronger audit trails, evaluate:

1. **One aggregate / source of truth** updated via CAS with version.
2. **Event/outbox records** carrying stable IDs and versions per protocol.
3. **Idempotent** consumers updating audit/read models with checkpoints.
4. **Reconciliation** detecting missing events, late arrivals, or projection lag.
5. Clear definitions of when clients may treat state as "confirmed."

Never claim "enabling `@CreatedBy` gives us a complete audit log."

### 14.4. Event Time and Audit Time Differ Again

A consumer receives a message:

~~~text
business occurredAt : 2026-11-20T09:00Z
message receivedAt  : 2026-11-25T10:00Z
audit record written: 2026-11-25T10:00Z
~~~

If the audit table clusters by `changed_at`, clarify whether it represents **business time**, **command execution time**, or **audit write time**. Store both `occurred_at` and `recorded_at` if the product needs both—never overload one `updatedAt` name for all three and create ambiguous ordering.

## 15. Access Control, Multi-Tenancy, and Actor Privacy

Auditing has value only when identities are **accurate and authorized**, not merely "some non-null string."

### 15.1. Verify Tenant Before Creating Audit Events

~~~text
Token principal = user:U1
Request tenantId = T2

Authorization policy:
    Is U1 permitted to UPDATE orders in T2?

If not:
    return authorization error,
    DO NOT update status,
    DO NOT write audit "U1 updated successfully".
~~~

If you need a **security event** for rejected attempts, emit a distinct event type ("unauthorized attempt") rather than **business change applied**.

### 15.2. Never Treat Actor IDs as Authentication Proof

The string `"user:123"` in Cassandra **does not self-authenticate** identity. Proof comes from your identity/auth system and integrity-protected logs. Audit fields can be forged by any service with raw CQL permissions, migration jobs, or overly privileged clients.

Therefore:

- Block direct public client access to Cassandra.
- Use least-privilege service credentials separating read/write access.
- Restrict who can edit or read audit event tables.
- Keep audit actor IDs **structured** (actor type, stable ID, tenant scope).
- Record request/correlation IDs and outcomes per policy for reconciliation.
- Apply retention policies to audit data; avoid storing unnecessary personal data.

### 15.3. Logging Must Not Accidentally Expose Actors/Tokens

Debug logs printing entire `Authentication` objects, JWTs, or `OrderState` can leak sensitive info beyond operational needs. Log only correlation IDs, permitted actor IDs, and safe metadata; mask/redact PII and secrets across every layer.

With observability traces, enforce dedicated rules for actor-related attributes, sampling, and retention. Never treat `updated_by` as harmless public data across all APIs.

## 16. Migrations, Backfills, and Rows Lacking Audit Fields

In existing systems, many rows may lack `created_at/by` or `updated_at/by`. When deploying new annotations:

- Cassandra permits regular columns to be absent, returning `null` on reads.
- Auditing callbacks **do not auto-backfill legacy rows** just because the service starts.
- Saving an old entity may enter the **update branch**, leaving legacy `createdAt/createdBy` null.
- Never "recover" missing creation times by calling `Instant.now()` and claiming that was the historical creation instant.

### 16.1. Distinguishing Migration Data Sources

| Value Source | Evidence Quality | Handling |
|---|---|---|
| Creation event log exists | Usually sufficient to reconstruct creation time/actor per contract | Backfill and record provenance |
| Legacy `created_timestamp` exists without actor | Has legacy time only | Keep actor null/unknown per policy |
| Current Cassandra row only | True creation time is unknown | Do not fabricate a "real" creation timestamp |
| Cell `WRITETIME(status)` | Current cell metadata; may have been overwritten repeatedly | Never treat as general creation time |
| Imported from external system | May carry import actor/system identity | Separate business origin from import origin |

If a sentinel is needed for missing actors, such as `migration:unknown`, make clear **it classifies missing provenance**, not an actual human operator. Store migration IDs and provenance in a dedicated table to audit backfills.

### 16.2. CQL Backfills Do Not Trigger Auditing Callbacks

~~~sql
UPDATE orders_by_id
SET created_at = ?,
    created_by = ?
WHERE tenant_id = ? AND order_id = ?;
~~~

This is a raw CQL mutation; it **neither invokes `@CreatedDate`** nor validates actors. Separate migration jobs from normal CRUD services, rate-limit as needed, watch tombstones/cell versions, and never use far-future write timestamps to "force" data precedence.

When migrations run concurrently with production writes, use explicit version/CAS protocols so backfills never overwrite valid user values or corrupt audit timestamps.

## 17. Time Sources with Idempotency, Retries, and Uncertain Outcomes

Cassandra is distributed; after a timeout, clients cannot always tell whether a mutation applied.

Example:

~~~text
Command C1 created at 09:00:00.123
  actor = user:101
  commandId = C1

Attempt 1:
  CQL applies, response is lost.

Attempt 2:
  if generating updated_at=09:00:07.250,
  the system may turn a retry into a "new edit".
~~~

Establish an explicit contract:

- **Command audit time:** capture once before dispatch; preserve across retries for the same logical command.
- **Per-attempt processing time:** record in logs/traces separately without altering command audit time.
- **Commit/ACK time:** time the outcome was observed, not necessarily equal to `@LastModifiedDate`.
- **Event time:** business occurrence time, which may arrive late and differs from commit time.
- **Write timestamp metadata:** used by driver/Cassandra for LWW reconciliation, independent of all the above.

### 17.1. Retrying LWT Is Not Retrying a Plain UPDATE

If the first `UPDATE ... IF version=4` succeeded, retrying with `expectedVersion = 4` will return `[applied]=false` because version is now `5`. **Never conclude the entire command failed** from that retry alone—reconcile command ID, aggregate version, and actual state.

Never increment `version` on a stale object and retry to "force success": that can clobber another writer's newer mutation. When business invariants require exact-once effects, use deduplication, command logs, and idempotency protocols rather than treating audit fields as idempotency keys.

### 17.2. Callback Timestamps Are Not Commit Timestamps

`DateTimeProvider` may run **before the request leaves for Cassandra**. If the request waits on network/Paxos or times out, `updated_at` marks when the mutation was prepared per policy, **not the exact database commit instant**.

If requirements demand proof of "when the database committed," build acknowledgment tracking and dedicated audit events rather than inferring it from a field named `updatedAt`.

## 18. Integration Testing: Verifying Real Data in Cassandra

Unit tests for `DateTimeProvider` and `AuditorAware` matter, yet do not prove Spring Data invokes both callbacks during `repository.save()`. Run **integration tests against real Cassandra** with provisioned keyspaces/schemas and auditing enabled.

### 18.1. Testing Create and Update with a Test Principal

Example using `spring-security-test`'s `@WithMockUser`:

~~~java
package example.orders;

import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;

@SpringBootTest
class OrderAuditingIntegrationTest {
    @Autowired OrderStateRepository repository;

    @Test
    @WithMockUser(username = "audit-user-101")
    void createAndUpdateUseAuthenticatedActor() {
        OrderKey key = new OrderKey(
                UUID.randomUUID(), UUID.randomUUID());

        Instant before = Instant.now().minusSeconds(5);
        OrderState created = repository.save(new OrderState(
                key, "NEW", new BigDecimal("100.00")));
        Instant after = Instant.now().plusSeconds(5);

        assertNotNull(created.getCreatedAt());
        assertEquals("user:audit-user-101", created.getCreatedBy());
        assertFalse(created.getCreatedAt().isBefore(before));
        assertFalse(created.getCreatedAt().isAfter(after));
        assertEquals(0L, created.getVersion());

        OrderState loaded = repository.findById(key).orElseThrow();
        Instant originalCreated = loaded.getCreatedAt();
        String originalActor = loaded.getCreatedBy();

        loaded.setStatus("PAID");
        OrderState changed = repository.save(loaded);

        assertEquals("user:audit-user-101", changed.getUpdatedBy());
        assertNotNull(changed.getUpdatedAt());
        assertEquals(originalCreated, changed.getCreatedAt());
        assertEquals(originalActor, changed.getCreatedBy());
        assertEquals(1L, changed.getVersion());

        OrderState persisted = repository.findById(key).orElseThrow();
        assertEquals("PAID", persisted.getStatus());
        assertEquals("user:audit-user-101", persisted.getUpdatedBy());
    }
}
~~~

This is an **illustrative integration test guide** and has not been executed in STEP 4. It assumes:

- Context properly registers `@EnableCassandraAuditing`.
- `requestAuditor` uses `authentication.getName()` as in section 6.
- `spring-security-test` dependency is present and test authentication propagates to the executing thread.
- `OrderState` mapping and `orders_by_id` table exist.
- `@Version Long` is managed by Spring Data on single-entity operations.
- System clocks stay within the `before/after` tolerance; when using `Clock.fixed`, adjust assertions accordingly.

Use fresh UUID fixtures per test to isolate from other tests' state. Never run destructive tests against production.

### 18.2. Unit Testing DateTimeProvider with a Fixed Clock

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.springframework.data.auditing.DateTimeProvider;

class AuditClockUnitTest {

    @Test
    void providerReturnsControlledMillisecondInstant() {
        Instant fixed = Instant.parse(
                "2026-11-25T09:00:00.123456789Z");
        Clock clock = Clock.fixed(fixed, ZoneOffset.UTC);

        DateTimeProvider provider = () -> Optional.of(
                Instant.now(clock).truncatedTo(ChronoUnit.MILLIS));

        assertEquals(
                Instant.parse("2026-11-25T09:00:00.123Z"),
                provider.getNow().orElseThrow());
    }
}
~~~

This test verifies only the **provider function** and precision policy; it **does not** replace integration tests verifying auditing callbacks on Cassandra saves.

### 18.3. Testing Two Distinct Actors

A test can:

1. Create an entity under `user:creator-101`.
2. Load the entity under `user:editor-202`.
3. Update `status` via `repository.save`.
4. Assert `created_by` stays the creator while `updated_by` becomes the editor.
5. Supply real test security-context actors instead of calling `setUpdatedBy` directly on the entity and comparing an object to itself.

When using `@WithMockUser` across two separate methods, pass **properly managed primary key fixtures** without relying on test execution order. An end-to-end scenario can use a helper setting and clearing two `SecurityContext`s cleanly.

### 18.4. Testing Raw CQL Bypassing Auditing

In an isolated test, after creating an order via the repository:

~~~sql
UPDATE orders_by_id
SET status = 'CANCELLED'
WHERE tenant_id = ? AND order_id = ?;
~~~

Read back `status`, `updated_by`, `updated_at`, and `version`.

Expected behavior: raw CQL **updates only the columns it names**, triggers no Spring auditing, and does not advance `version`. Thus the test **exposes the protocol gap** rather than pretending audit fields auto-update.

Never deploy unconditional `UPDATE`s to production if entities rely on `@Version` to guard invariants; this test exists to **prove the lack of protection** and motivate unifying write paths.

### 18.5. Additional Verification Cases

| Test | Outcome to Prove |
|---|---|
| Unauthenticated write when auth is required | Request rejected **before saving**; never assigns fake SYSTEM |
| Background actor `service:retention-job` | Resolved from deliberate job context |
| Async task | Actor neither lost nor leaked from prior tasks |
| Reactive pipeline | Actor resolved from reactive context rather than wrong thread-local |
| Fixed clock / precision | Timestamps follow UTC policy and millisecond truncation |
| Simulated clock skew | App never treats `updated_at` as a CAS sequence |
| Concurrent writers | `@Version` rejects stale updates |
| Raw CQL | Auditing callbacks do not auto-run |
| Delete by ID | Does not auto-generate a `deleted_by` history row |
| Multi-table batch | Not treated as a global atomic snapshot |
| LWT timeout | Handles uncertain outcome without returning false success |
| Legacy entity import | Never fabricates `createdAt`/`createdBy` |
| Event log retry | Stable change ID prevents duplicate history entries |
| Security/logging | Never puts JWTs, emails, or out-of-policy PII in audit fields |

## 19. Operational Observability and Audit Reporting

Useful indicators:

| Group | Signal |
|---|---|
| **Completeness** | Percentage of entities missing `created_at/by` or `updated_at/by` outside policy |
| **Identity** | Unknown audit actors, missing security contexts, share of system jobs |
| **Clock** | NTP drift, future-skewed timestamps, precision violations |
| **Concurrency** | `OptimisticLockingFailureException` rates, LWT contention/timeouts |
| **Persistence** | Raw CQL writes, batch paths, event projection lag |
| **Retention** | Audit event TTL/tombstones, backup retention |
| **Security** | Unauthorized attempts, privileged edits, audit table access |
| **Read** | p95/p99 latency, hot partitions, paging/tombstone scans on audit log tables |

**Never run scheduled full-cluster scans across Cassandra** just to compute missing-audit rates. At scale, use safe sampling, write-path counters/metrics, or dedicated analytics tables/streams. An `ALLOW FILTERING` query over a huge table is not a sustainable reporting solution.

### 19.1. Different SLAs for Current-State Audit vs. Audit Events

Two tiers often apply:

- **Current-state audit:** `updated_by`/`updated_at` travel with the entity to show "last modified."
- **Audit trail:** audit events must be written/reconciled within allowed SLA lag and recover when consumers fail.

If the audit trail serves as legal evidence, durability, integrity, retention, access control, and event completeness requirements are typically **much stricter** than ordinary CRUD auditing. Analyze the threat model before picking a Cassandra table as the final record.

## 20. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Taking `updatedBy` from client JSON | Users can spoof actors | Resolve from authenticated principal |
| Letting `AnonymousAuthenticationToken` pass as a real user | Audits record fake/anonymous actors | Check auth properly and fail closed |
| Losing `SecurityContext` in `@Async` | Empty audits or fake SYSTEM actors | Pass `AuditContext` or propagate deliberately |
| Using imperative `ThreadLocal` in Reactor | Wrong actor when scheduler switches threads | Use reactive context support or explicit context |
| Calling `Instant.now()` ad hoc in every layer | Inconsistent timestamps and hard-to-test code | Inject `Clock` and wire `DateTimeProvider` |
| Writing `LocalDateTime` in server default zone | Time offsets across environments | Use `Instant` and explicit zone policy |
| Comparing nanosecond `Instant` to CQL timestamp | Round-trip tests fail | Truncate consistently to milliseconds |
| Treating `updated_at` as write timestamp | Misunderstands LWW | Separate CQL columns from `WRITETIME` |
| Using `updated_at` instead of version | Lost updates under concurrent writers | Use `@Version`/LWT |
| Assuming `@CreatedDate` stays immutable even under raw CQL | Can be overwritten | Guard write paths and permissions |
| Assuming `@LastModifiedBy` auto-runs on `CqlSession` | Audits miss actors | Bind actor/time explicitly in DAOs |
| Treating `save` as a field-level PATCH in all cases | Null/omitted fields have distinct semantics | Use selective updates and test mapping |
| Assuming batches auto-run auditing/LWT per entity | Skipped checks and partial failures | Verify API semantics and test batch paths |
| Expecting `deleteById` to create a deletion audit event | Missing deletion logs | Emit dedicated events / use soft deletes |
| Thinking enabling auditing backfills legacy rows | Old columns remain null | Run provenance-tracked migrations |
| Using cell `WRITETIME` as entity creation time | Unreliable creation timestamp | Use source-of-truth events or legacy metadata |
| Retrying commands with a fresh timestamp each time | Skewed history / overwrites | Keep command ID and audit time stable |
| Storing emails/JWTs in actor text columns | Leaks PII/secrets | Use stable IDs and data minimization |
| Assuming populated audit fields mean full audit trail | Only shows latest snapshot | Build an event log table and reconciliation |
| Querying whole table by `updated_by` | Missing access table/index | Design tables around query patterns |

## 21. Practice Exercises

A refund-management app uses this table:

~~~sql
CREATE TABLE refund_state_by_id (
    tenant_id uuid,
    refund_id uuid,
    status text,
    amount decimal,
    created_at timestamp,
    created_by text,
    updated_at timestamp,
    updated_by text,
    version bigint,
    PRIMARY KEY ((tenant_id, refund_id))
);
~~~

### Exercise A — Trusted Actor Source

Two requests:

~~~json
{"refundId":"R1","status":"APPROVED","updatedBy":"admin"}
~~~

and:

~~~json
{"refundId":"R1","status":"APPROVED"}
~~~

both arrive under authenticated `user:clerk-101`. Explain which actor must be stored, why the input `updatedBy` must never be trusted, and when a separate rejected-attempt security event should be recorded.

### Exercise B — Testable DateTimeProvider

Create a `Clock.fixed` at `2026-11-25T09:00:00.123456789Z`; implement a `DateTimeProvider` returning millisecond-truncated `Instant`s. Expect `created_at` after saving a new entity on a provisioned test cluster to be `2026-11-25T09:00:00.123Z`.

Explain why changing the UI display `ZoneId` **must never alter the stored `Instant`**.

### Exercise C — Two Writers with the Same Version

Writers A and B both read `version=2`; A sets `status=APPROVED` as `user:manager-A`, while B sets `status=REJECTED` as `user:manager-B`.

1. If both execute unconditional `UPDATE`s, what can happen to `status` and audit fields?
2. With `@Version`/LWT `IF version=2`, which writer can apply?
3. How must the rejected writer respond?
4. Why must you never bump `version` on a stale entity and retry?

### Exercise D — Batches and Multi-Table Auditing

Once a refund is approved, the service writes `refund_state_by_id` and `refunds_by_customer_month`, which has a different partition key.

Propose how to carry actor/time in the command, guard the aggregate with CAS, update the projection idempotently using event ID/version, and reconcile lagging projections. Explain why a logged batch **does not provide cross-table snapshots/isolation** and `@Version` on one entity **does not guard the batch**.

### Exercise E — Time Sources for Late-Arriving Events

A consumer processes a refund event that occurred on Nov 20 yet arrived in the system on Nov 25.

- Where should `occurred_at` come from, and how far can it be trusted?
- Where should `recorded_at`/audit time come from?
- If `updated_at` displays "last updated," what must be documented?
- Why must you never set the Cassandra write timestamp to `event.occurredAt`?
- On command retries, should audit time change? Which contract governs this?

### Exercise F — Audit History and Query-Driven Design

Design `refund_audit_by_entity_month` to read the 50 most recent changes of a refund within a month. Pick the composite partition key, clustering timestamp, and change ID. Extend the design if the UI also needs "all changes by a given actor on a single day" without `ALLOW FILTERING`.

### Self-Check Questions

1. What are the names of the four Spring Data auditing annotations?
2. Does `@EnableCassandraAuditing` automatically pick up an application `Clock` bean without wiring `DateTimeProvider`?
3. Should `AuditorAware<String>` get the actor from the request body or a trusted principal?
4. Why is `updated_by` not a complete log of all historical changes?
5. How should a scheduler job with no HTTP principal record an actor?
6. Why can `@Async`/thread pools lose `SecurityContextHolder`?
7. In Reactor, is an imperative thread-local `AuditorAware` reliable?
8. Is `@LastModifiedDate` automatically Cassandra's write timestamp metadata?
9. Do `repository.save` and raw `CqlSession.execute` share the same auditing callbacks?
10. How do `@Version` and `updated_at` differ in responsibility?
11. Why does an LWT timeout not prove the mutation was not applied?
12. Does enabling auditing automatically backfill `created_by` for legacy rows?
13. Does deleting an entity automatically generate an immutable `deleted_by` record?
14. When a trustworthy audit trail is needed, what mechanisms are required beyond four columns?

**Suggested answers:** (1) `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, `@LastModifiedBy`; (2) not by default; (3) authenticated principal; (4) reflects only the latest state; (5) clearly identified service actor; (6) thread-locals do not propagate automatically; (7) no, use reactive/context-aware mechanisms; (8) no; (9) no; (10) version is CAS, `updated_at` is data; (11) response may be lost after commit; (12) no; (13) no; (14) event logs, idempotency, reconciliation, access controls, retention/integrity, and clear policies.

## 22. Pre-Deployment Checklist

- [ ] Clearly defined **creator/modifier**, actor sources, and stable ID format.
- [ ] Never accept `createdBy`/`updatedBy` from unverified payloads.
- [ ] Enforce authorization and tenant scope before issuing mutations.
- [ ] Configure `@EnableCassandraAuditing` and `auditorAwareRef` pointing to the right bean.
- [ ] Configure `dateTimeProviderRef` with a trusted `Clock` and precision policy.
- [ ] Use `Instant`; avoid uncontrolled default timezones.
- [ ] Synchronize/monitor clock drift across app nodes and cluster.
- [ ] Distinguish audit time, event time, processing time, and Cassandra write timestamps.
- [ ] Keep auditing fields as **regular columns**, never carelessly inside primary keys.
- [ ] Entity mapping matches schema, and newness/version semantics are tested.
- [ ] Recognize `@Version`/LWT catches lost updates while audit fields do not replace CAS.
- [ ] Handle `OptimisticLockingFailureException` and uncertain timeout outcomes.
- [ ] All raw CQL, `@Query` DML, batches, and migrations follow the shared audit protocol.
- [ ] Never assume auditing callbacks run automatically on `CqlSession`.
- [ ] Background jobs use valid service actors; never fall back to `SYSTEM` on auth errors.
- [ ] Async/reactive flows propagate context safely and are tested against cross-task actor leaks.
- [ ] Legacy rows' `created_at/by` follow documented provenance or null/unknown rules.
- [ ] Four auditing columns are never treated as an immutable audit history.
- [ ] When full history is required, use stable event/change IDs and query-driven tables.
- [ ] Analyzed consistency, projection lag, partial cross-table writes, and reconciliation.
- [ ] Policies in place for retention, audit-data access, and PII/secret handling.
- [ ] Integration tests verify create/update, two distinct actors, raw CQL bypass, and concurrent writers.
- [ ] Do not infer from technical Markdown completion that example code has passed QA/CI/production.

## 23. Summary

**Controlling time sources and actors** is a contract spanning multiple layers:

1. **Spring Data auditing** populates `created_at/by` and `updated_at/by` along **supported entity lifecycle paths**.
2. **`DateTimeProvider` and `Clock`** define time sources, UTC usage, and precision; **`AuditorAware`** supplies trusted actors from authenticated contexts.
3. **Raw CQL, batches, migrations, async, and reactive paths** must each be verified separately; there is no guarantee "annotations run on every write path."
4. **`@Version`/LWT** protects concurrency when needed, yet neither replaces auditing nor automatically protects multiple tables together.
5. A complete **audit trail** requires event logs, stable IDs, retention policies, reconciliation, and proper access control—not merely adding four annotations to an entity.

In Spring Data Cassandra, reliable auditing begins with **trusted data sources and proper authorization**, continues with a **unified write protocol**, and concludes with **integration tests against real Cassandra**.

## References

- [Spring Data Cassandra — Auditing](https://docs.spring.io/spring-data/cassandra/reference/auditing.html).
- [Spring Data Commons — Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html).
- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/cassandra/object-mapping.html).
- [Spring Data Cassandra — Entity Callbacks](https://docs.spring.io/spring-data/cassandra/reference/cassandra/entity-callbacks.html).
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html).
- [Spring Data Cassandra — Repository Core Concepts](https://docs.spring.io/spring-data/cassandra/reference/repositories/core-concepts.html).
- [Spring Security — SecurityContextHolder](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html).
- [Spring Security — Reactive Security](https://docs.spring.io/spring-security/reference/reactive/authentication/index.html).
- [Apache Cassandra — CQL Data Manipulation, IF, and BATCH](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/dml.html).
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/index.html).
- [Apache Cassandra Java Driver 4 — Query Timestamps](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/query_timestamps/).
