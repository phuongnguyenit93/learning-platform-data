# Handling Sequence Number Gaps and Business Expectations for Identifiers

In a Java application using JPA/Hibernate, the `orders` table might contain IDs `101, 102, 104, 109`. Users often ask: "Where is order 103?", "Was data lost?", "Why doesn't the system number orders consecutively?". The answer is that **auto-generated primary keys carry no continuity guarantee**. Database sequences, identity columns, Hibernate optimizers, transaction rollbacks, and concurrency handling can all cause an ID sequence to skip values.

To handle this properly, distinguish **technical IDs**, **display business codes**, and **document numbers requiring issuance-sequence management**. Technical IDs focus on guaranteeing uniqueness; avoiding skipped numbers, resetting per year, preserving voided numbers, or reconciliation are separate business rules. This lesson explains why gaps occur and how to design mechanisms matching each expectation in the context of JPA, Hibernate, and relational databases.

## 1. Distinguishing Identifiers from Business Sequence Numbers

Suppose the `purchase_orders` table contains:

| id | created_at | status |
|---:|---|---|
| 1001 | 08:00 | CONFIRMED |
| 1002 | 08:01 | CONFIRMED |
| 1004 | 08:03 | CANCELED |
| 1007 | 08:05 | CONFIRMED |

Missing numbers 1003, 1005, and 1006 do not prove those orders ever existed and got deleted. Those numbers may have been issued by the key generator to transactions that rolled back or went unused.

| Identifier Type | Example | Purpose | Can Numbers Be Skipped? |
|---|---|---|---|
| **Technical primary key** | `purchase_orders.id = 1007` | Identifying data rows, foreign keys, and entities | Yes |
| **Order lookup code** | `ORD-2026-1007` | Displaying in UI and customer support | Depends on rules |
| **Issued document number** | `INV-2026-000158` | Reconciliation, ledgers, and document tracking | May require contiguous management within a scope |
| **Display row number** | Row 1, Row 2 in paginated results | Pagination and UI | Depends on filters/sorting, not an identifier |

Requirements must be stated precisely:

- **Unique:** each object has a distinct value within the constraint scope.
- **Increasing:** newer numbers tend to be larger than older numbers under an allocation mechanism.
- **Gapless/contiguous:** no values are skipped within the defined scope.
- **Commit order:** smaller numbers committed/issued before larger numbers.
- **Durable identifier:** an issued code is never reassigned to another object.

These concepts **are not equivalent**. A sequence issuing 10 and then 11 can see the transaction holding 11 commit before the transaction holding 10. Both remain unique, yet allocation order does not reflect commit order.

## 2. Primary Key Contract in JPA

JPA uses `@Id` to declare entity identity and `@GeneratedValue` to specify value generation strategy.

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String status;

    protected PurchaseOrder() {}

    public PurchaseOrder(String status) {
        this.status = status;
    }

    public Long getId() {
        return id;
    }
}
~~~

With this mapping, `id` lets the JPA provider recognize the entity and the database enforce the primary key. No standard annotation here means "values must stay contiguous after rollback".

Common ID allocation strategies:

| Strategy | ID Source | Why Gaps Can Occur |
|---|---|---|
| `GenerationType.IDENTITY` | Database identity/auto-increment | Failed inserts, rollbacks, underlying allocation or caching |
| `GenerationType.SEQUENCE` | Database sequence | `nextval` does not roll back, sequence cache, ORM preallocation |
| `GenerationType.TABLE` | Provider-managed numbering table | Depends on algorithm/optimizer, allocation, and transactions; no gapless promise |
| `GenerationType.AUTO` | Chosen by JPA provider | Can pick sequence, identity, or equivalent |
| `GenerationType.UUID` | UUID per compatible provider/API | Not an integer sequence to expect gapless numbering on |

`GenerationType.UUID` arrived in Jakarta Persistence 3.1; actual support depends on API/provider versions. UUIDs reduce cross-node ID coordination needs, yet do not satisfy expectations for "integers from 1 to N".

### 2.1. SEQUENCE Example

~~~java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "purchase_order_generator"
    )
    @SequenceGenerator(
        name = "purchase_order_generator",
        sequenceName = "purchase_order_id_seq",
        allocationSize = 1
    )
    private Long id;

    protected PurchaseOrder() {}
}
~~~

Illustrative DDL on PostgreSQL:

~~~sql
CREATE SEQUENCE purchase_order_id_seq
    START WITH 1
    INCREMENT BY 1;

CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY
);
~~~

In this example, `allocationSize = 1` makes it clear each time the provider needs a new value. **It does not mean committed records will bear consecutive IDs 1, 2, 3, ...**

When `allocationSize` is greater than 1, Hibernate can leverage pooled allocation algorithms. Configure the database sequence to match the optimizer used by your Hibernate version; never arbitrarily alter `allocationSize` without checking the database generator.

### 2.2. IDENTITY Example

~~~java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
~~~

On a DBMS with a corresponding identity column:

~~~sql
CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    status VARCHAR(30) NOT NULL
);
~~~

The database can assign the ID right when executing INSERT. Providers sometimes need to send INSERT early to receive the ID value. If the transaction later fails and rolls back, the issued identity number may not be returned.

**IDENTITY does not guarantee "fewer gaps than SEQUENCE".** Both are solutions for identifying data rows, not sequential document issuance engines.

## 3. Sources of ID Gaps

### 3.1. Transaction Rollback

In PostgreSQL, `nextval()` on a sequence is not rolled back when a transaction rolls back. Example:

~~~sql
CREATE SEQUENCE demo_seq START WITH 1;

BEGIN;
SELECT nextval('demo_seq'); -- 1
ROLLBACK;

BEGIN;
SELECT nextval('demo_seq'); -- 2
COMMIT;
~~~

Number 1 was consumed even though no row exists with ID 1. That is how sequences are designed to issue numbers efficiently under concurrency.

In JPA:

~~~java
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();
    PurchaseOrder order = new PurchaseOrder("NEW");
    em.persist(order);

    // A business validation fails.
    throw new IllegalStateException("Invalid order information");
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
}
~~~

If the provider already consumed an ID during processing, rolling back the transaction does not mean the ID will be reused. For IDENTITY, INSERT may have run prior to the error; the database's identity mechanism governs number allocation.

### 3.2. INSERT Constraint Failures

When an INSERT violates `UNIQUE`, `CHECK`, or `FOREIGN KEY`, the database may have already issued an identity or sequence value before detecting the violation. The transaction fails, yet the generated number does not necessarily return to the allocator. Not every generator invocation yields a committed row.

### 3.3. Database Sequence Cache

PostgreSQL allows sequences to cache values:

~~~sql
CREATE SEQUENCE cached_order_seq
    START WITH 1
    INCREMENT BY 1
    CACHE 20;
~~~

A backend session can hold a batch of numbers before exhausting them. If the session ends or the database restarts, remaining reserved values may be skipped. With multiple backend sessions, observing numbers issued across sessions can also appear non-monotonic relative to observed INSERTs.

DBMS sequence cache and Hibernate allocation are two separate layers.

### 3.4. Hibernate `allocationSize` and Optimizers

~~~java
@SequenceGenerator(
    name = "order_seq",
    sequenceName = "purchase_order_id_seq",
    allocationSize = 50
)
~~~

When configured compatibly, one database trip allows the provider to allocate many IDs in memory. This reduces database round trips, yet if the application shuts down before using the whole reserved block, some values will never be written to the table.

~~~text
One allocated block of values:    1 ... 50
Application used:                 1 ... 12
Application stops before finishing
Next startup uses another block
=> Values 13 ... 50 may be missing from data.
~~~

This is a conceptual model, not a universal formula for every optimizer. How Hibernate handles `pooled`, `pooled-lo`, database increments, and restarts depends on version and config.

Lowering `allocationSize` to 1 eliminates unused values from batch preallocation, yet does not prevent rollbacks, failed inserts, DBMS caching, or concurrency gaps. At the same time, it increases database round trips.

### 3.5. Concurrent Transactions

~~~text
Time         Transaction A             Transaction B
---------------------------------------------------------
T1           Receives ID 101
T2                                     Receives ID 102
T3                                     COMMIT
T4           Performs more business work
T5           COMMIT or ROLLBACK
~~~

ID 102 can become visible to users before 101. If A rolls back, only record 102 exists. A smaller number **does not prove** that transaction committed earlier.

### 3.6. Data Deletion, Imports, and Operational Actions

Gaps can also come from deleting records, importing data with pre-existing IDs, updating sequences during migrations, improper resets, or test runs that consumed IDs.

| Gap Source | Does It Mean Data Was Lost? |
|---|---|
| Rollback after ID allocation | No |
| Constraint violation | No |
| Sequence cache / ORM allocation | No |
| App / database restart | No |
| Concurrent transactions | No |
| DELETE of an existing row | A record may have been deleted; check audit logs to confirm |
| Migration or administrative action | Check logs and actual history |

Therefore, you cannot determine the cause solely by looking at the ID sequence.

## 4. Why Is Gapless Not the Default for Database Sequences?

Suppose the requirement is: "Each transaction must wait for the previous transaction to commit or roll back so no numbers are skipped." To guarantee that, the system would need a mechanism that **serializes number allocation tightly with transaction outcome**. Transactions competing on the same sequence would have to queue behind one another.

Primary key generators optimize primarily for:

- Uniqueness.
- Fast number issuance under high request rates.
- Reduced lock contention and round trips.
- Allowing transactions to proceed independently.
- Never needing to refund or reuse issued numbers.

Gapless document numbering engines focus instead on:

- Each issued number corresponding to one committed result within a scope.
- A failed transaction not permanently consuming a number.
- Audit logs and cancellation rules preserving trails.
- Concurrency and retry protection.

These two goals differ. **Never use one ID generator for both merely because both return integers.**

## 5. How Must Business Expectations Be Clarified?

"Numbers must never be lost" is rarely detailed enough. Clarify:

| Question | Details to Answer |
|---|---|
| Which objects receive numbers? | Orders, invoices, receipts, drafts, or log records? |
| When is the number issued? | When starting a draft, confirming, paying, or officially issuing? |
| Continuity scope | System-wide, per year, per branch, or per document type? |
| On rollback | May that number be skipped, or must it return to the counter? |
| On post-commit cancellation | Keep the number marked VOID, or another rule? |
| On HTTP retry | Issue a new document or return the previous result? |
| Ordering requirement | Allocation order, commit order, or display order? |
| Throughput | A few documents per minute or thousands of transactions per second? |
| Multiple databases | One shared transactional DB or distributed DBs? |
| Applicable regulations | Which legal/domain rules govern this document type and jurisdiction? |

Example of annual issuance numbering:

~~~text
INV-2026-000001
INV-2026-000002
INV-2026-000003

INV-2027-000001  // Fresh sequence for new year
~~~

If a sequence must "never skip numbers", clarify whether that applies **to all documents issued in 2026, including canceled ones retained in the ledger**, or only active records. Those two interpretations lead to completely different designs.

A common lifecycle model:

~~~text
DRAFT
  |
  | Validate, approve, and prepare data
  v
ISSUED       <- Issue official serial inside issuance transaction
  |
  +----> VOID / CANCELED  <- Keep serial, store cancellation reason
  |
  +----> CLOSED / PAID
~~~

Do not issue official numbers prematurely for drafts if many drafts are abandoned. Issue only when the workflow reaches official issuance; when canceled post-issuance, usually retain the number alongside an audit record. Specific legal rules on issuing, voiding, or editing documents depend on industry and jurisdiction; JPA design never replaces verifying those rules.

## 6. Separating Technical Primary Keys from Business Codes

An appropriate design:

~~~text
IssuedInvoice
  id         = 893212               <- Technical PRIMARY KEY
  fiscalYear = 2026
  serialNo   = 158                  <- Annual issuance serial
  status     = ISSUED
  displayNo  = INV-2026-000158      <- Formatted for users
~~~

The DB can define:

~~~sql
CREATE TABLE issued_invoices (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    fiscal_year INTEGER NOT NULL,
    serial_no BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    issued_at TIMESTAMP WITH TIME ZONE NOT NULL,
    CONSTRAINT uq_invoice_no UNIQUE (fiscal_year, serial_no),
    CONSTRAINT ck_invoice_serial CHECK (serial_no > 0),
    CONSTRAINT ck_invoice_status
        CHECK (status IN ('ISSUED', 'VOID'))
);
~~~

Advantages:

1. `id` serves the ORM, foreign keys, and stable row updates; gaps are fine.
2. `(fiscal_year, serial_no)` is a business key with its own unique constraint.
3. `status` lets canceled documents preserve their serials in history.
4. Display strings can be formatted from structured columns instead of acting as primary keys.
5. Drafts can exist without serials before official issuance.

If there are multiple document types or branches, include scope columns and adjust the unique constraint accordingly, such as `UNIQUE(document_type, branch_id, fiscal_year, serial_no)`.

**Unique constraints prevent duplicates, yet do not guarantee gapless numbering.** Numbering logic and transaction management are still required.

### 6.1. JPA Entity Example

~~~java
import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(
    name = "issued_invoices",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_invoice_no",
        columnNames = {"fiscal_year", "serial_no"}
    )
)
public class IssuedInvoice {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "fiscal_year", nullable = false, updatable = false)
    private int fiscalYear;

    @Column(name = "serial_no", nullable = false, updatable = false)
    private long serialNo;

    @Column(nullable = false)
    private String status;

    @Column(name = "issued_at", nullable = false)
    private Instant issuedAt;

    protected IssuedInvoice() {}

    public IssuedInvoice(int fiscalYear, long serialNo, Instant issuedAt) {
        this.fiscalYear = fiscalYear;
        this.serialNo = serialNo;
        this.issuedAt = issuedAt;
        this.status = "ISSUED";
    }

    public String displayNo() {
        return String.format("INV-%d-%06d", fiscalYear, serialNo);
    }

    public Long getId() {
        return id;
    }
}
~~~

`displayNo()` merely formats the code; formatting can evolve with UI conventions. If `serialNo` exceeds 6 digits, `String.format` does not truncate higher digits, though business rules should still decide width policies.

Schema constraints in real environments must be created by migrations or appropriate DDL scripts; `@UniqueConstraint` annotations do not update production schemas if auto-DDL is disabled.

## 7. When Gapless Is Not Needed: Use Standard Generators

For ordinary order codes, requirements may simply be:

- No duplicate codes.
- Easy to read and look up.
- Not every number needs to appear.
- Users accept skipped numbers.
- ID order does not claim to be exact commit order.

In that case, using `@GeneratedValue(IDENTITY)`, `SEQUENCE`, or UUID is appropriate. You can format the ID:

~~~java
public static String displayOrderNo(long id) {
    return "ORD-" + String.format("%08d", id);
}
~~~

For example producing `ORD-00001001`, `ORD-00001002`, and `ORD-00001004`. A formatter does not fill gaps. What matters is **setting clear product expectations**: the order code is a lookup identifier, not proof of processed order counts.

If you do not want to expose business volume via sequential IDs, choose random codes or separate UUIDs for public APIs, though that requirement is also distinct from gapless numbering.

## 8. When a Gapless Issuance Sequence Is Required: Counter Row in the Same Transaction

For document sequences requiring no gaps across committed issued records, use a **counter row updated inside the same database transaction** as document creation.

Core idea:

~~~text
BEGIN
  Lock/update counter for the year
  Retrieve next serial
  Write ISSUED document with that serial
COMMIT

If any step fails:
ROLLBACK both the counter and the document
~~~

Unlike `nextval()`, updating an ordinary data row **rolls back atomically**. An active transaction holds a row lock making concurrent transactions in the same scope wait, preventing two from grabbing the same serial.

### 8.1. Counter Table

PostgreSQL example:

~~~sql
CREATE TABLE invoice_counters (
    fiscal_year INTEGER PRIMARY KEY,
    next_number BIGINT NOT NULL,
    CONSTRAINT ck_counter_positive CHECK (next_number > 0)
);

INSERT INTO invoice_counters (fiscal_year, next_number)
VALUES (2026, 1);
~~~

`next_number` is the number to issue next. Different years have distinct counter rows, enabling parallel issuance if business rules separate sequences per year.

### 8.2. Issuing Number and Inserting Atomically

~~~sql
BEGIN;

WITH allocated AS (
    UPDATE invoice_counters
       SET next_number = next_number + 1
     WHERE fiscal_year = 2026
    RETURNING next_number - 1 AS allocated_no
)
INSERT INTO issued_invoices (
    fiscal_year,
    serial_no,
    status,
    issued_at
)
SELECT
    2026,
    allocated_no,
    'ISSUED',
    CURRENT_TIMESTAMP
FROM allocated;

COMMIT;
~~~

Mechanics in PostgreSQL:

1. `UPDATE` acquires a row lock on the 2026 counter.
2. `RETURNING` retrieves the newly issued number via `next_number - 1`.
3. `INSERT` creates the document with that number in the **same transaction**.
4. Other transactions wanting to update the 2026 counter must wait.
5. If the transaction rolls back, both `next_number` and the document record revert to their prior state.

**Limitation to handle:** if the counter row does not exist yet, `UPDATE` affects zero rows and `INSERT ... SELECT` inserts nothing. The application must verify row count equals 1, error if 0, and ensure counters are safely seeded by migrations or a concurrency-safe initialization protocol.

This guarantees the desired property **within committed, retained records**, provided every writer goes through this mechanism and nothing illegally deletes or edits serials.

### 8.3. Why Not Use `MAX(serial_no)+1`?

A short yet race-prone alternative:

~~~sql
SELECT COALESCE(MAX(serial_no), 0) + 1
FROM issued_invoices
WHERE fiscal_year = 2026;
~~~

Two concurrent transactions can both read 58:

~~~text
Request A: MAX + 1 -> 58
Request B: MAX + 1 -> 58
Request A: INSERT 58 -> succeeds
Request B: INSERT 58 -> UNIQUE error
~~~

A unique constraint prevents duplicates yet does not turn `MAX+1` into a safe sequential allocation protocol. Making `MAX+1` concurrency-safe requires strict locking/serialization anyway, bringing the same design trade-offs as a counter row.

`COUNT(*) + 1` is even worse: if rows are deleted or filtered by status, the count will not match the next serial.

### 8.4. Why Do Counters Reduce Throughput?

One counter per scope forces issuance transactions within that scope to **wait in line** on the row lock. If transactions hold locks too long, waiting requests pile up.

Keep issuance transactions short:

~~~text
Before transaction:
    Validate inputs and prepare valid data.

Inside transaction:
    Confirm conditions needing consistency.
    Update counter.
    Write document and audit/outbox events.
    Commit.

After commit:
    Send emails or process events outside the DB.
~~~

Checks depending on concurrently mutable data must still run inside the transaction with proper locking/isolation; never push them outside assuming state will not change.

If throughput demands are high, partition scopes **only when business rules allow**, e.g., per document type or branch. Never invent per-node counters if business rules require a single system-wide sequence.

## 9. Integrating with Spring/JPA

In Spring applications, `@Transactional` ensures counter updates and entity persistence execute in one database transaction when datasources and transaction managers are configured properly. Example using a PostgreSQL native query because standard JPA does not define `UPDATE ... RETURNING`:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.time.Clock;
import java.time.Instant;

@Service
public class InvoiceIssuer {
    @PersistenceContext
    private EntityManager em;

    private final Clock clock;

    public InvoiceIssuer(Clock clock) {
        this.clock = clock;
    }

    @Transactional
    public IssuedInvoice issue(int fiscalYear) {
        Number number = (Number) em.createNativeQuery(
                """
                UPDATE invoice_counters
                   SET next_number = next_number + 1
                 WHERE fiscal_year = :year
                RETURNING next_number - 1
                """
            )
            .setParameter("year", fiscalYear)
            .getSingleResult();

        IssuedInvoice invoice = new IssuedInvoice(
            fiscalYear,
            number.longValue(),
            Instant.now(clock)
        );

        em.persist(invoice);
        em.flush();
        return invoice;
    }
}
~~~

This snippet illustrates PostgreSQL with a JPA provider supporting returning results from updating native queries. Other DBMSs/providers may require different statements and retrieval APIs. Production code also needs input validation, uninitialized counter handling, serial bounds checks, issuance authorization, draft state checks, and idempotency.

Usage notes:

- Spring's `@Transactional` manages transactions for calls routed through an appropriate Spring proxy; self-invocation bypasses transaction advice under standard proxy configs.
- Never call `em.getTransaction().begin()` directly inside Spring-managed transactional services.
- `em.flush()` is not commit: it synchronizes SQL, yet changes can still roll back.
- Never send emails or invoke payment gateway APIs inside a transaction expecting a DB rollback to undo external effects.
- When managing multiple persistence units, ensure transactions bind to the exact same datasource as the counter; multiple persistence units do not automatically form a unified distributed transaction.

### 9.1. Why Not Use `@GeneratedValue` for Business Serials?

`@GeneratedValue` handles **entity identifier** generation. It does not offer a generic contract that a regular field like `serialNo` is allocated gaplessly inside an issuance transaction. The layered design above keeps:

- `id` generated by DB/JPA.
- `serialNo` issued by the business service on official issuance.
- Unique constraint protecting against duplicates.
- Transactional counter row protecting continuity within scope.
- Status history preserving audit trails.

This separation of concerns lets developers state clearly what the system guarantees.

## 10. Retries and Idempotency

Suppose an invoice issuance API works like this:

~~~text
Client sends request A.
Server commits invoice #158 successfully.
HTTP response is lost due to network error.
Client resends the same request.
~~~

If every call creates a new document, the retry will issue #159 for the exact same action. There is no gap, yet there are **two unintended business documents**.

The standard solution is an **idempotency key**: each issuance request carries a stable business key; the server stores the key alongside the outcome and returns the saved outcome upon retry.

PostgreSQL example:

~~~sql
ALTER TABLE issued_invoices
ADD COLUMN idempotency_key VARCHAR(100);

CREATE UNIQUE INDEX uq_issued_invoice_request
ON issued_invoices (idempotency_key)
WHERE idempotency_key IS NOT NULL;
~~~

Workflow:

1. Receive a request with a unique idempotency key for one action.
2. Check whether a committed document already exists for that key; if so, return the existing number.
3. If not, perform issuance inside a transaction; the unique constraint protects against concurrent duplicate requests.
4. On a unique conflict, roll back the failed transaction and read the committed result in a new transaction.
5. If an existing key is resent with a different payload, apply conflict rules rather than silently reusing it.

Do not rely solely on `SELECT key not found` in application code: two concurrent requests can both see nothing. **The database unique constraint is the final barrier.**

To dispatch events, emails, or external updates after issuance, consider a transactional outbox: store the event row in the DB within the same transaction, letting a worker process it post-commit with idempotent retries. Local transactions cannot undo already-sent emails.

## 11. Canceled Documents: Keep the Number or Fill the Gap?

An invoice issued as #159 is later canceled. If that row is deleted outright, the table shows only 158 and 160, exposing a gap. If the record is kept with status `VOID`, the issuance ledger still contains 159 and explains its state.

Example:

| Serial | Status | Meaning |
|---:|---|---|
| 158 | ISSUED | Issued and active per workflow |
| 159 | VOID | Issued then canceled, history retained |
| 160 | ISSUED | Next issued document |

In audited systems, deleting or altering document numbers after issuance is usually prohibited. You may also need to record the actor, timestamp, cancellation reason, and rules for replacement/credit documents. Exact legal requirements around issuing, canceling, editing, or backfilling numbers vary by document type and jurisdiction; confirm them before implementing policy.

Distinguish clearly:

- **Document issued a number then marked VOID:** does not mean the number never existed.
- **Issuance transaction rolled back:** transactional counters do not keep that number because no issuance committed.
- **Deleted draft:** consumes no number if the system only issues numbers at official issuance.
- **Missing number from improper admin action:** investigate data sources and audit trails instead of fabricating dummy records to plug gaps.

## 12. Should Skipped IDs Be Reused or Renumbered?

Usually no. An allocated ID may have already appeared in:

- URLs or API paths.
- Caches, logs, audits, and events.
- Foreign keys or partner systems.
- Exported files or reports.
- Client retries after timeouts.

Reusing IDs can cause systems to confuse an old object with a new one. Renumbering primary keys to look "contiguous" risks breaking relationships and history. Technical primary keys should be treated as stable identities, not sequential display counters.

Also never decrement a sequence after rollback:

~~~text
Transaction A fetches 200 and rolls back.
Transaction B has already fetched 201 and is running.
A tries resetting the sequence back to 200.
=> Risk of colliding or conflicting with the value issued to B.
~~~

There is no guarantee that "the last issued number" can be safely reclaimed under concurrency.

### 12.1. Be Careful Reinitializing Sequences After Imports

When importing historical data with existing IDs, the sequence may lag behind the table. Yet reading `MAX(id)` and altering the sequence carelessly while writers remain active can cause duplicate IDs or lose reserved values.

Execute adjustments via controlled migrations, accounting for sequence caches/optimizers and coordinating across all active writer instances. The purpose is **preventing future duplicate IDs**, not making number sequences look pretty.

## 13. Sorting by ID Is Not Exact Chronological Order

Developers sometimes write:

~~~sql
SELECT * FROM purchase_orders ORDER BY id DESC;
~~~

This only sorts by ID. It does not guarantee commit, payment, or issuance order when concurrent transactions or block ID allocations occur.

If the UI wants to display by creation time:

~~~sql
SELECT *
FROM purchase_orders
ORDER BY created_at DESC, id DESC;
~~~

Here `id` serves merely as a deterministic tie-breaker when timestamps match. To reflect exact completion timing for a business milestone, store an explicit event field (e.g., `paid_at`, `issued_at`) and define when it is recorded. Application timestamps taken prior to commit are also not automatically identical to database commit timestamps.

In multi-node systems, system clocks can skew; thus, if strict commit order matters significantly, design a dedicated recording/ordering mechanism with proper coordination.

## 14. Multi-Node and Multi-Database Systems

An in-memory Java counter cannot meet system-wide uniqueness requirements:

~~~java
AtomicLong next = new AtomicLong(1);
~~~

Two instances can both start at 1; restarts lose state; incrementing an in-memory counter does not roll back with database transactions.

When multiple nodes share **the same database**, a transactional counter row can protect a shared issuance sequence. Yet when two regions use **two independent databases**, they share neither transactions nor row locks:

~~~text
Service A -> Database A
Service B -> Database B

Both issuing into the INV-2026-... sequence
~~~

Choose a coordination mechanism:

- Centralized issuance service with consistent storage.
- Separate sequences per scope genuinely allowed by business rules.
- Serialized issuance queues per scope backed by durable storage, transactions, and idempotency.
- Distributed transaction or reconciliation architectures suited to system requirements.

Global gapless numbering is a **serialization** requirement that is difficult to combine with independent local processing, ultra-high throughput, and uninterrupted availability during network partitions. Weigh real trade-offs carefully.

## 15. Common Misconceptions

### "INCREMENT BY 1 prevents gaps"

False. `INCREMENT BY 1` defines the sequence step, not that every value yields a committed row. Rollbacks or caches still leave gaps in the ID list.

### "Setting allocationSize = 1 solves everything"

No. It only eliminates or reduces one kind of provider preallocation. Failed inserts, rollbacks, restarts, and concurrency remain; lowering allocation can also hurt performance.

### "A gap definitely means an order was deleted"

No. Gaps can arise even when no row ever committed with that number. Rely on audits, logs, statuses, and migrations to investigate.

### "Primary keys must follow commit order"

JPA makes no such promise. Sequences can issue numbers prior to commit; a transaction with a larger ID can commit first.

### "GenerationType.TABLE is automatically gapless"

Do not assume so. `TABLE` is an ID generation strategy managed by the JPA provider, often with its own optimizations and range allocations; rollback semantics and allocators are not a business document issuance contract.

### "Using MAX(id)+1 prevents missing numbers"

Wrong under concurrency. Two transactions seeing the same MAX can pick the same ID. Unique constraints only reject duplicates; they do not make MAX+1 a complete allocation protocol.

### "UNIQUE(serial_no) alone guarantees no skipped numbers"

False. Unique only prevents duplicates. Serials 1, 2, 4, 7 still satisfy UNIQUE.

### "To stay gapless, reclaim rolled-back numbers from the sequence"

Dangerous. Other transactions may already hold newer numbers. Directly tampering with the generator risks duplicate keys and broken relationships.

### "An auto-incrementing code reveals exact revenue or transaction counts"

No. Sequences skip numbers, transactions roll back, and rows may be imported or deleted; never derive successful transaction counts from subtracting two IDs.

## 16. Decision-Making Process

When designing identifiers in a JPA application, follow these steps:

1. **Identify the code category.** Entity ID, user lookup code, or official issued document number?
2. **Define uniqueness scope.** System-wide, tenant, branch, document type, or fiscal year?
3. **Agree on continuity.** Is gapless truly required, or just uniqueness and easy lookup?
4. **Specify issuance timing.** At draft creation, confirmation, or official issuance commit?
5. **Define failure behavior.** Rollbacks, retries, timeouts, crashes, and post-commit cancellations?
6. **Select the mechanism.** `@GeneratedValue` for PKs; transactional counters and state machines when business gapless rules apply.
7. **Enforce database constraints.** PK, scoped UNIQUE, and mandatory check constraints.
8. **Design audit and idempotency.** Retain VOID numbers; retries of the same request must not issue two serials.
9. **Evaluate throughput.** Single counter rows serialize writes; split scopes only when business rules permit.
10. **Define migrations/operations.** Seed counters at period boundaries, monitor serials, govern data-fix privileges, and handle discrepancies.

### Strategy Selection Table

| Need | Suitable Option | Notes |
|---|---|---|
| Ordinary CRUD entities | `IDENTITY` or `SEQUENCE` | Gaps are acceptable |
| Write-optimized sequence usage | `SEQUENCE`, appropriate optimizer | Align generator and DB configs |
| Unique, readable order lookup codes | ID/UUID or formatted separate code | No gapless promise |
| Committed document sequence must be contiguous per year | Transactional counter row + unique + audit | Accepts lock serialization |
| Issuance requests may retry | Idempotency key and durably saved result | Returns previous number on retry |
| Multiple DBs sharing one sequence | Centralized issuance or valid scope splitting | No automatic cross-DB row locks |
| Canceled codes still needing audit | Retain record with VOID status | Never reuse serials |

## 17. Practical Exercises

### Exercise 1 — Sequence Rollback

A PostgreSQL sequence starts at 1. Transaction A fetches 1 and rolls back; Transaction B fetches 2 and commits. State whether 1 is returned and whether seeing only row ID 2 proves row ID 1 was once deleted.

**Hint:** `nextval()` does not roll back; missing ID 1 does not prove a DELETE occurred.

### Exercise 2 — Two Concurrent Transactions

Transaction A receives ID 10 and runs slowly; B receives ID 11 and commits first. If the UI sorts by ascending ID, can you deduce business completion order?

**Hint:** No. ID order and commit order are two distinct concepts.

### Exercise 3 — Annual Invoice Numbers

A business wants `INV-2026-000001` and `INV-2026-000002`, resetting to 1 in 2027. Design the internal PK, unique business key, annual counter, issuance timing, and status of canceled documents.

**Hint:** Separate `id` from `(fiscal_year, serial_no)`; allocate serials only inside the issuance transaction; use VOID status to retain history.

### Exercise 4 — MAX + 1

Two concurrent requests both read the highest serial as 57. Both attempt to insert 58. Describe the race condition and why a unique constraint alone does not turn MAX+1 into a complete allocation algorithm.

### Exercise 5 — Lost HTTP Response

The server committed invoice 75, yet the client lost the response and retries. Design how the server returns 75 instead of creating 76 for the same request.

**Hint:** Idempotency key stored in the DB with a unique constraint, durably persisted issuance result, and readback logic on retry.

## 18. Takeaways

- **JPA entity IDs must be unique, not necessarily contiguous.**
- `IDENTITY` and `SEQUENCE` can skip numbers due to rollbacks, failed inserts, caches, allocations, restarts, and concurrency.
- `allocationSize = 1` and `INCREMENT BY 1` do not guarantee gapless sequences.
- **Never infer commit order or successful order counts from ID values.**
- Business codes require dedicated rules: scope, issuance timing, cancellation status, retries, and uniqueness.
- For committed issuance sequences requiring continuity, use a **counter row updated in the same transaction** as the document, accepting lock contention and throughput trade-offs.
- **UNIQUE prevents duplicates; transactions bind counters to documents; idempotency prevents duplicate actions; audit/VOID explains history.**
- Never manually decrement sequences, reuse, or renumber primary keys to fill gaps.
- For invoices/documents governed by legal regulations, verify exact numbering and cancellation rules before deploying to production.

Clearly separating **technical primary keys** from **business numbers** lets applications leverage ORM ID generation effectively while meeting deliberate governance requirements. Gaps in IDs are normal; continuity should only be promised when the issuance workflow has dedicated transactions, constraints, and business lifecycles behind it.
