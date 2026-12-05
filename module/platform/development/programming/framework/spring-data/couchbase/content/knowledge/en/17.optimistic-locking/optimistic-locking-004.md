# The Read–Modify–Write Cycle and Lost Update Risks in Spring Data Couchbase

## 1. Why Can a Simple Update Corrupt Data?

Many applications update Couchbase documents through a familiar sequence:

1. **Read** the current document.
2. **Modify** one or more fields in application memory.
3. **Write** the modified document back to Couchbase.

This workflow is called **read–modify–write (RMW)**. It appears in operations like deducting inventory, changing order status, incrementing reward points, updating course progress, or editing user profiles.

For example, a store has an inventory document:

```json
{
  "tenantId": "acme",
  "sku": "BOOK-JAVA",
  "available": 10,
  "warehouse": "HCM-01"
}
```

Two customers concurrently order **7 copies** when initial stock is **10**. If both requests read `available = 10` and each calculates `10 - 7 = 3`, both may report order success and both write `available = 3`.

```text
Actual inventory: 10
Two orders accepted: 7 + 7 = 14
Final stock in document: 3

=> The system accepted orders exceeding stock by 4 copies.
```

The final value `3` does not reflect the acceptance of both orders. One change was **logically lost**, even though every individual write call returned success.

This is the **lost update** bug. It does not require Couchbase to crash, an unstable network, or duplicate document IDs: it only takes **two workers writing back to the same document based on stale reads**.

In Spring Data Couchbase, the core mechanism for controlling this risk is **CAS (Compare-And-Swap)** and Spring Data's **`@Version`** mapping.

### After This Lesson, You Will Be Able To

- Pinpoint the exact race window between reading, processing, and writing.
- Describe lost-update scenarios, including when two users edit **two different fields**.
- Distinguish an atomic single-document write from making the **entire RMW cycle** atomic.
- Implement CAS-guarded RMW using the Couchbase Java SDK and `CouchbaseRepository` with `@Version`.
- Choose among reporting conflicts, bounded retries, merging changes, and using dedicated atomic operations.
- Recognize the boundaries of CAS regarding multi-document transactions, TTL, SQL++, the Reactive API, and retried requests.

## 2. How Does the Read–Modify–Write Cycle Work?

An expression like:

```java
int next = current - requested;
```

computes on a **value in Java memory**. Between the moment `current` is read and the moment `next` is written, the server continues accepting mutations from other workers.

A simple sequential trace:

```text
T0: Couchbase stores available = 10
T1: Worker A GET -> 10
T2: Worker A computes 10 - 7 = 3
T3: Worker A REPLACE -> 3
T4: Worker A confirms success
```

If there is only one writer, this flow looks fine. Under interleaved execution:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Couchbase
    A->>C: GET stock
    C-->>A: available=10
    B->>C: GET stock
    C-->>B: available=10
    A->>A: 10 - 7 = 3
    B->>B: 10 - 7 = 3
    A->>C: REPLACE available=3 (no CAS)
    C-->>A: Success
    B->>C: REPLACE available=3 (no CAS)
    C-->>B: Success
    Note over A,B: Both requests are accepted, not reflecting the total of 14
```

The issue is that **read → compute → write** consists of multiple separate operations. Each `get` or `replace` may be processed atomically by Couchbase, yet that **does not turn all three steps into a single atomic transaction**.

### 2.1. Distinguishing the Guarantees

| Point in Workflow | What Is Guaranteed | What Is Not Guaranteed |
| --- | --- | --- |
| `get(key)` | Receives a document version and its metadata | That the document will stay unchanged until write |
| Computation in Java | Math is accurate for the inputs the worker holds | That those inputs are still the latest version |
| `replace(key, body)` without CAS | Replaces the document under KV semantics | That it will not overwrite another writer's update |
| `replace(key, body, cas=...)` | Replaces only if the server version matches the read token | Automatic business resolution on conflict |
| Multi-document transaction | Can coordinate supported operations within one transaction | Automatically covering email, payment, or non-Couchbase effects |

**Key takeaway:** "a write command is atomic" and "the entire RMW cycle cannot be interleaved" are **two completely different statements**.

### 2.2. Why Can Lost Updates Happen Even on Different Fields?

The danger is not limited to numeric quantities. Consider a profile:

```json
{
  "displayName": "Lan",
  "phone": "0900000000"
}
```

Worker A changes `displayName` to `Lan Anh`. Worker B changes `phone` to `0911111111`. Both read the old body; if both write **the full body**, the later writer can revert the field updated by the earlier writer.

```text
A writes: displayName="Lan Anh", phone="0900000000"
B writes: displayName="Lan",     phone="0911111111"

Final result after B: A's displayName update is lost.
```

Even though two writers edit **two different fields**, when each carries a stale full-document snapshot, they can still cause a lost update.

## 3. Using CAS to Guard the Window Between Read and Write

**CAS** is a Couchbase-managed version token bound to the document version at read time. When a write operation requires CAS, Couchbase accepts the mutation only if the current server token still matches the token sent by the application.

The proper cycle adds a condition:

```text
READ:   body v0, CAS c0
MODIFY: compute new body from v0
WRITE:  replace(key, new body, CAS=c0)
        |
        +-- c0 still matches: success, receives CAS c1
        |
        +-- CAS changed:      rejected, no overwrite
```

Returning to the 10-copy inventory example:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Couchbase
    A->>C: GET stock
    C-->>A: available=10, CAS=c0
    B->>C: GET stock
    C-->>B: available=10, CAS=c0
    A->>C: REPLACE available=3, CAS=c0
    C-->>A: OK, CAS=c1
    B->>C: REPLACE available=3, CAS=c0
    C-->>B: CAS mismatch
    B->>C: GET stock (if retry is allowed)
    C-->>B: available=3, CAS=c1
    B->>B: Not enough for 7 copies; reject order
```

The outcome follows inventory rules accurately:

- A successfully reserves 7 copies, leaving 3 in stock.
- B detects its snapshot is stale. After re-reading, B **lacks sufficient stock for 7 more** and must return a business error.
- Two orders are never both confirmed against the same 10-copy stock.

CAS **does not rewrite inventory logic by itself**. It only makes clear that "the data you relied on has changed". The application must still re-evaluate `available >= requested` against the **new version**.

### 3.1. The CAS Token Is Opaque

Do not treat CAS as a timestamp, business sequence, or increment-by-1 counter:

```java
long observedCas = getResult.cas();

// Wrong mindset:
long nextCas = observedCas + 1L;
```

Couchbase manages CAS. The application only extracts the token from the read version and sends it back on conditional writes. On a successful mutation, the result returns the new CAS if the API supports it.

Never use **document A's** CAS to guard **document B**, and never assume an old CAS stays valid after a document is deleted, expired, or moved to another collection.

## 4. A Complete Couchbase Java SDK Example for a Single Write Attempt

Assume the inventory document is a JSON object with an integer `available` field.

```java
import com.couchbase.client.core.error.CasMismatchException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.MutationResult;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public final class StockKvWriter {
    private final Collection stockCollection;

    public StockKvWriter(Collection stockCollection) {
        this.stockCollection = stockCollection;
    }

    public long reserveOnce(String stockKey, int requested) {
        if (requested <= 0) {
            throw new IllegalArgumentException(
                "Requested quantity must be greater than 0");
        }

        // Step 1: read the body together with that exact version's CAS.
        GetResult observed = stockCollection.get(stockKey);
        JsonObject body = observed.contentAsObject();

        int available = body.getInt("available");

        // Step 2: check business invariants before modifying.
        if (available < requested) {
            throw new IllegalStateException(
                "Insufficient stock at the read version");
        }

        body.put("available", available - requested);

        // Step 3: perform conditional write using the read CAS.
        MutationResult result = stockCollection.replace(
            stockKey,
            body,
            replaceOptions().cas(observed.cas()));

        return result.cas();
    }
}
```

Properties of this example:

1. Every decision is computed from the body read in step 1.
2. `replace` receives **the exact CAS from that same `get` call**.
3. If another worker modifies the document before step 3, the operation can throw **`CasMismatchException`**.
4. Upon success, the new CAS can serve as the token for the newly written version.
5. This is **a single attempt**; the method does not automatically retry on conflict.

This method does not yet handle authentication/authorization, additional ordering rules, timeouts, expired documents, or request idempotency. Production code must include those layers.

### 4.1. Where to Catch CAS Mismatch?

An application service layer can separate conflicts from domain errors:

```java
import com.couchbase.client.core.error.CasMismatchException;

public void submitReservation(String stockKey, int requested) {
    try {
        stockKvWriter.reserveOnce(stockKey, requested);
    } catch (CasMismatchException conflict) {
        // Policy A: report data changed so caller can retry.
        // Policy B: re-read and recompute if business rules allow.
        throw new IllegalStateException(
            "Inventory changed during processing", conflict);
    }
}
```

This snippet sketches a service with an injected `stockKvWriter` field. **Do not** catch all exceptions and turn them into CAS mismatches; `DocumentNotFoundException`, validation errors, permission errors, and timeouts carry different meanings.

### 4.2. Why `replace` Without CAS Is Not Enough

```java
// No CAS: risk of overwriting from a stale snapshot.
stockCollection.replace(stockKey, staleBody);
```

This call conveys nothing about "whether the snapshot I read is still current". When the mutation is accepted, it can overwrite content just updated by another writer.

If the requirement is "only write to version `c0` that I checked", you must pass CAS via the appropriate option.

## 5. Spring Data Couchbase: Mapping CAS via `@Version`

In Spring Data Couchbase, optimistic locking integrates into the entity mapping layer when you use **`org.springframework.data.annotation.Version`**.

Example inventory aggregate:

```java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class StockDocument {
    @Id
    private String id;

    @Version
    private Long version;

    private String tenantId;
    private String sku;
    private int available;
    private Instant updatedAt;

    protected StockDocument() {
        // For Spring Data mapping.
    }

    public StockDocument(String id,
                         String tenantId,
                         String sku,
                         int available) {
        if (available < 0) {
            throw new IllegalArgumentException(
                "Initial stock cannot be negative");
        }
        this.id = id;
        this.tenantId = tenantId;
        this.sku = sku;
        this.available = available;
        this.updatedAt = Instant.now();
    }

    public String getId() { return id; }
    public Long getVersion() { return version; }
    public int getAvailable() { return available; }

    public void reserve(int requested) {
        if (requested <= 0) {
            throw new IllegalArgumentException(
                "Requested quantity must be positive");
        }
        if (requested > available) {
            throw new IllegalStateException("Insufficient stock");
        }
        available -= requested;
        updatedAt = Instant.now();
    }
}
```

Corresponding repository:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface StockRepository
        extends CouchbaseRepository<StockDocument, String> {
}
```

In this entity:

- `@Id` identifies the document to read/write.
- `@Version` holds the CAS of the document version read by Spring Data.
- `reserve` encapsulates business rules and mutates the in-memory object.
- `repository.save(entity)` goes through optimistic-locking-aware mapping to guard the update with the read entity's CAS.
- On conflict, Spring Data can throw an exception in the **`org.springframework.dao.OptimisticLockingFailureException`** family.

A new entity with `version == null` follows the creation branch in versioned save; an entity read from Couchbase carries the CAS token for updates. Having a pre-assigned ID does not prove the document already exists.

### 5.1. Single-Attempt Read–Modify–Write Service Code

```java
import org.springframework.dao.OptimisticLockingFailureException;

public final class StockService {
    private final StockRepository repository;

    public StockService(StockRepository repository) {
        this.repository = repository;
    }

    public StockDocument reserveOnce(
            String authorizedStockId,
            int requested) {

        StockDocument loaded = repository.findById(
            authorizedStockId).orElseThrow();

        // Check business rules on the newly read snapshot.
        loaded.reserve(requested);

        // If CAS is stale: optimistic locking conflict.
        return repository.save(loaded);
    }
}
```

This assumes `authorizedStockId` has already passed tenant authorization and the collection is configured properly. The method does not retry automatically; the HTTP layer can return `409 Conflict` upon receiving an optimistic locking failure and ask the caller to reload.

To prove the behavior, write **integration tests against real Couchbase**; merely adding annotations and reading code does not guarantee every write path in the application enforces CAS.

### 5.2. Preserve the Version When Modifying Entities

A common anti-pattern:

```java
// Not a saved snapshot: version is still null.
StockDocument detached = new StockDocument(
    "stock::acme::BOOK-JAVA", "acme", "BOOK-JAVA", 3);

// Do not assume this updates an existing document.
repository.save(detached);
```

This entity carries the right ID, yet lacks the CAS of the document the user read. In versioned entity saving, `version == null` can make the framework attempt an **insert**, hitting an ID-already-exists error instead of updating.

The standard pattern is loading the current entity via `findById`, invoking a domain method, and calling `save` — while also checking the client-observed token when protecting a long-open editing UI.

## 6. Two Concurrent `save` Calls: An Integration Test Example

To test lost updates, create **two reads at the same version before any write begins**:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.dao.OptimisticLockingFailureException;

class StockOptimisticLockingIntegrationTest {
    // Real test fixture must inject repository and prepare an isolated collection.
    private StockRepository repository;

    @Test
    void staleSnapshotCannotOverwriteNewerStock() {
        String id = "stock::test::BOOK-JAVA";

        repository.save(
            new StockDocument(id, "test", "BOOK-JAVA", 10));

        StockDocument a = repository.findById(id).orElseThrow();
        StockDocument b = repository.findById(id).orElseThrow();

        assertEquals(a.getVersion(), b.getVersion());

        a.reserve(7);
        repository.save(a);

        b.reserve(7); // B still computes from the stale 10-unit snapshot.

        assertThrows(
            OptimisticLockingFailureException.class,
            () -> repository.save(b));

        StockDocument after = repository.findById(id).orElseThrow();
        assertEquals(3, after.getAvailable());
    }
}
```

This is an **illustrative integration test skeleton**, not immediately runnable standalone: the fixture must configure Spring/Couchbase, inject the repository, isolate IDs across test runs, and clean up properly. The exact exception subtype can vary by Spring Data version and translation, yet the test must prove **snapshot B does not overwrite A's result**.

If you change the test to "A reads and finishes writing, then B reads", B receives the new CAS and the second write succeeds legitimately. Such a test **fails to simulate the conflict** under test.

## 7. One Successful Write Does Not Mean the HTTP Request Executed Only Once

Suppose Request A deducts 7 copies successfully, but the client receives no response due to a timeout:

```text
T0: A reads stock 10
T1: A replace with CAS succeeds -> stock 3
T2: Network drops before client receives HTTP 200/201
T3: Client resends the same request for 7 copies
```

CAS does not know T3 is a **retry of the earlier request**. If the system reads the new stock or targets another stock document, it may execute the business deduction a second time depending on remaining inventory.

This problem requires **request-level idempotency**:

- The client keeps a stable `Idempotency-Key` across retries of the same intent.
- The server records requests under a deterministic business operation ID.
- Only one logical operation is allowed to deduct stock or create the corresponding order.
- After a timeout, the server looks up the prior outcome before attempting the effect again.

**CAS solves single-document version conflicts; idempotency solves repeated execution of an intent.** The two complement each other; neither replaces the other.

### 7.1. The Same CAS Can Fail Even When the Request Previously Succeeded

A request that timed out after a mutation committed might be resent **with the old CAS**. The retry write is rejected because CAS changed, yet that **does not prove the original request failed**. You must re-read the document, check the business operation ID or idempotency record, and decide the response.

Never receive `CasMismatchException` and assume "the order was definitely not created"; that conclusion is unwarranted in a distributed system.

## 8. Safe Retry: Re-read and Recompute the Intent

When a CAS mismatch occurs, there are three main options:

1. **Report the conflict** to the caller — appropriate for UI edits or when human resolution is needed.
2. **Automatically re-read and reapply the change** if the operation can be safely recomputed on the newer state.
3. **Coordinate with another mechanism** if the document is too hot or the business logic spans multiple documents atomically.

The most common mistake is retrying `save(staleEntity)` or `replace(staleBody, staleCas)` directly:

```text
Read CAS c0
Another writer writes -> CAS c1
Save with c0 -> conflict
Save again with c0 -> conflict
Save again with c0 -> conflict ...
```

Both token and content remain on the stale snapshot; the operation keeps failing.

### 8.1. Bounded Retry Example for Stock Reservation

```java
import org.springframework.dao.OptimisticLockingFailureException;

public StockDocument reserveWithBoundedRetry(
        String authorizedStockId,
        int requested) {

    final int maxAttempts = 3;

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        StockDocument latest = repository.findById(
            authorizedStockId).orElseThrow();

        // Must recheck on the latest state for this attempt.
        latest.reserve(requested);

        try {
            return repository.save(latest);
        } catch (OptimisticLockingFailureException conflict) {
            if (attempt == maxAttempts) {
                throw conflict;
            }
            // Production may use bounded backoff/jitter.
        }
    }

    throw new IllegalStateException("Unreachable branch");
}
```

This is an **illustrative method placed inside a service holding a `repository` field**, not a complete order handler. It is safe only for **a single uncommitted logical call** managed by orchestration. If a caller retries the entire HTTP request after a **timeout with unknown commit**, check idempotency first; otherwise you risk deducting twice.

Each retry iteration:

- Loads the fresh entity and CAS.
- Rechecks `requested <= available`.
- Recomputes the body.
- Writes with the held version.
- If conflict persists, caps attempts, then returns an error or falls back to another handling mechanism.

Do not send emails, publish events, charge payments, or issue coupons **inside** the retry loop without separate idempotency. A failing attempt could have already triggered external side effects before the CAS conflict was discovered.

### 8.2. When Must You Not Auto-Retry?

If a request originates from an edit UI the user viewed 30 minutes ago, re-reading and writing onto the latest version can **erase changes someone else just made**.

For example:

```text
09:00: Admin A opens form, title="Java 101"
09:05: Admin B changes title="Java Basics"
09:30: Admin A saves old form with title="Java Advanced"
```

If the server simply reads the latest CAS at 09:30 and writes the old form's content, CAS succeeds yet still breaks the contract "never overwrite a version the user has not seen".

For such APIs, preserve and require the version token the client actually read.

## 9. Protecting the User's Snapshot with `ETag`/`If-Match`

An edit API can use a **strong ETag** representing the document version together with the HTTP `If-Match` precondition:

```http
GET /api/courses/java-101

HTTP/1.1 200 OK
ETag: "opaque-cas-token"
Content-Type: application/json

{"title":"Java 101"}
```

When editing:

```http
PUT /api/courses/java-101
If-Match: "opaque-cas-token"
Content-Type: application/json

{"title":"Java Advanced"}
```

The string `opaque-cas-token` is **illustrative only**. The application must define token encoding/decoding and permission checks; do not assume Spring Data generates this HTTP header automatically.

A sound workflow:

1. Authenticate and verify permission to edit the document.
2. Parse the token the client received on GET.
3. Read the current entity along with its CAS.
4. Compare the current version against **the token the client saw**.
5. If different, reject per contract, typically `412 Precondition Failed`.
6. If matching, apply changes onto the current entity.
7. Save with CAS/`@Version` to guard against writers interleaving **between steps 4 and 7**.

If the API requires `If-Match` and the client omits it, return `428 Precondition Required`. If a domain rule fails, return `409 Conflict`. Distinguish these cases so clients know whether to reload or fix input data.

**Do not treat a CAS token as credentials.** Knowing a document key and CAS never proves a user has read or write permission.

### 9.1. Why Is CAS Still Needed at Write Time After Checking `ETag`?

Because a new race window remains:

```text
T0: Server reads version c0 and checks If-Match c0 -> match
T1: Another worker writes document -> CAS c1
T2: Server saves payload from T0 -> must be rejected
```

The HTTP precondition checks only at step T0. CAS on the write guards the T0–T2 race window.

## 10. Business-Meaningful Merges, Not Arbitrary JSON Merges

When two writers edit different properties, you may want to keep both changes. However, merging is not simply "combining two JSON objects".

### 10.1. Example Where Merging Can Work

A course record has independent `displayTitle` and `summary` fields. If A edits the title and B edits the description, the application can:

1. Read the newer version containing A's update.
2. Verify B only intends to change `summary`.
3. Apply only B's `summary` change.
4. Save using the current CAS.
5. If another writer intervenes, apply the conflict policy again.

The prerequisite is that **business rules confirm the two changes are independent**. If `summary` must match the new title, the system cannot assume merging is safe automatically.

### 10.2. Example Where Blind Merging Fails

Consider an order:

```json
{
  "status": "PENDING",
  "paidAmount": 0,
  "refundableAmount": 0
}
```

One writer transitions `status` to `CANCELLED`; another transitions it to `PAID` and updates monetary fields. Merging individual fields from two snapshots could produce an invalid state like `CANCELLED` with `paidAmount > 0` and no refund workflow.

You must validate **state transitions**, invariants, and cross-field relationships — not just CAS.

### 10.3. Distinguishing Patch Updates from Full-Body Replaces

A REST `PATCH` can express **intent to edit a single field**, whereas REST `PUT` typically sends a broader snapshot. Yet receiving a `PATCH` **does not guarantee** the persistence layer merges safely: an implementation might still read the whole document and replace from a stale snapshot.

If using Couchbase **sub-document operations**, certain opcodes mutate specific JSON paths without rewriting the full body. Analyze each opcode's semantics and CAS options carefully; never assume "editing one path" automatically preserves business rules spanning multiple paths.

## 11. Avoiding Hot Documents: CAS Is Not the Only Tool

A document updated continuously by hundreds of workers can suffer heavy CAS contention:

```text
Many writers concurrently GET document c0
One writer REPLACE succeeds -> c1
Most remaining writers REPLACE with c0 -> conflict
All simultaneously GET c1 -> contend again
```

This triggers a **retry storm**, driving up latency, request rate, and cluster load.

Alternative design options:

| Workload | Option to Consider | What to Verify |
| --- | --- | --- |
| A simple counter | KV atomic counter | Does it fit the data model and numeric bounds? |
| Increment/decrement a numeric field | Atomic sub-document counter with right API | Are calculations and invariants preserved? |
| Updating independent JSON paths | Sub-document mutations | Are there cross-path dependencies or races? |
| Thousands of events hitting one aggregate | Queue or serialize by key | Latency, ordering, recovery |
| Appendable history | Event log / append-only records | Aggregate querying and idempotency |
| One key holding too much unrelated state | Split into right-sized aggregates/documents | Consistency across split parts |
| Multiple documents updating together | Couchbase transactions | Transaction limits and contention |

You cannot pick "atomic counter" on performance alone if the business requires checking `available >= requested`. Deducting inventory must prevent **negative values and duplicate deductions**, which may require pairing atomic mutations with guards or transactions.

### 11.1. What Does the Conflict Rate Tell You?

Occasional conflicts show optimistic locking is doing its job. A high conflict rate, however, may indicate:

- One document carries too many responsibilities.
- The read–modify–write window is too wide because of external API calls.
- Workers read too early and hold snapshots too long.
- Retries without backoff amplify contention.
- Background jobs unconditionally upsert documents, churning versions.
- UI flows submit stale snapshots while the service tries to blind-merge.

Before bumping retry counts into the hundreds, diagnose the **root cause of contention** and business characteristics.

## 12. SQL++ Is Not Automatically Protected by an Entity's `@Version`

Spring Data Couchbase supports **SQL++** queries and indexes to find documents by predicates alongside key-based KV access.

Suppose you need to find low-stock items:

```sql
CREATE INDEX ix_stock_tenant_available
ON `commerce`.`inventory`.`stock`(
    tenantId, available
);
```

```sql
SELECT META(s).id AS documentId, s.sku, s.available
FROM `commerce`.`inventory`.`stock` AS s
WHERE s.tenantId = $tenantId
  AND s.available < $threshold;
```

Values `$tenantId` and `$threshold` must be **bound via the query API**. For performance, inspect `EXPLAIN`, choose appropriate indexes, and configure scan consistency according to read-your-own-writes requirements.

However, a query used to **find candidates** is not a document lock. If the application subsequently loads a document via repository, modifies it, and saves it, a race can still happen between the read and write.

Moreover, an application-written **SQL++ `UPDATE`** statement **does not automatically inherit a Java entity's `@Version` condition**. It can mutate the document and render a CAS previously read by a repository stale. Concurrency must be designed per write path rather than assuming an annotation on one class guards every access path.

### 12.1. Why Does `SELECT` Then `UPDATE` Also Race?

```text
T0: SELECT available FROM ... WHERE id=K -> 10
T1: Another writer updates available -> 3
T2: UPDATE ... SET available=3 WHERE id=K (unguarded)
```

SQL++ has its own update syntax and semantics; running a query followed by an update does not automatically become an optimistic transaction. When you already know a **single document ID**, the KV path with CAS is usually simpler for single-document RMW.

If you need conditional writes via queries or transactions, verify the exact API, metadata predicates, and outcomes against your Couchbase version.

## 13. Single-Document CAS Does Not Span Multiple Documents

An order typically involves at least two entities:

```text
order::acme::o-101
stock::acme::BOOK-JAVA
```

Business flow:

1. Check stock.
2. Deduct stock.
3. Create order.
4. Emit confirmation event.

CAS on `stock` alone protects updating `stock` **at one version**, but does not ensure the order is created simultaneously:

```text
Replace stock succeeds (available 10 -> 3)
Insert order fails due to timeout or validation
=> Stock decreased, while Order existence is uncertain
```

Consider:

- **Couchbase distributed ACID transactions** when operations and collections fall within supported boundaries and must commit together.
- **Stateful workflows + compensation** when transactions do not fit or external systems are involved.
- **Outbox and downstream idempotency** for events, payments, or emails.
- **Stable business operation IDs** so retries never deduct stock twice.

Even when both documents have `@Version`, two separate `save` calls **do not become a transaction**. When using transactions, ensure operations actually participate in the transaction context; never assume an arbitrary JPA `@Transactional` covers the Couchbase SDK.

### 13.1. CAS and Write Skew Are Different Problems

Lost updates happen when a writer **overwrites an older version of the same document**. Another anomaly is **write skew**, where two transactions read a shared condition across multiple documents and then each updates a different document. Each document's CAS can match while a **cross-document invariant** is still broken.

Suppose two on-call staff A and B must ensure **at least one person is always on duty**:

```text
A.onDuty = true
B.onDuty = true
```

Both requests read both A and B, and each sets only themselves to `false`. Using A's CAS for request 1 and B's CAS for request 2 allows both mutations to succeed, leaving nobody on duty. Protecting this invariant requires an appropriate transaction or coordination model, not independent per-document CAS alone.

## 14. Reactive: What Do Retries and Subscriptions Do to RMW?

With Spring Data Couchbase, you can use `ReactiveCouchbaseRepository` or the Couchbase Java SDK Reactive API to run RMW asynchronously.

Single-attempt repository example:

```java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Mono;

public interface ReactiveStockRepository
        extends ReactiveCouchbaseRepository<StockDocument, String> {
}

public final class ReactiveStockService {
    private final ReactiveStockRepository repository;

    public ReactiveStockService(ReactiveStockRepository repository) {
        this.repository = repository;
    }

    public Mono<StockDocument> reserveOnce(String id, int requested) {
        return repository.findById(id)
            .switchIfEmpty(Mono.error(
                new IllegalStateException("Stock document not found")))
            .flatMap(stock -> {
                stock.reserve(requested);
                return repository.save(stock);
            });
    }
}
```

Such a pipeline does not automatically retry on optimistic conflicts. When adding `retryWhen(...)`, check **which segment the operator resubscribes**:

- Retrying only `save(staleEntity)` can reuse the stale CAS token.
- Retrying **the entire read → check → write** sequence lets the request read a fresh CAS and re-decide, provided the command is safe to reapply.
- A new subscription can re-run side effects. Do not generate a fresh UUID for the same logical request or send payments/emails inside a retry path lacking idempotency.
- Do not mix blocking `repository.findById` calls onto a reactive pipeline's event loop without proper justification and scheduler strategy.

**Reactive improves the I/O model; it does not eliminate race conditions.** Invariants and CAS must still be designed just as carefully as in blocking code.

### 14.1. What Does a Timeout in a Pipeline Mean?

A publisher terminating with a timeout does not prove the mutation was not applied by Couchbase. Many timeout failures leave the commit outcome **ambiguous** to the caller. Do not treat every timeout as a CAS mismatch, and do not create a new document under a different UUID on retry.

Use stable identities, idempotency records, and durable state reconciliation before re-executing business effects.

## 15. TTL, Delete/Recreate, and Document Versions

A document with a TTL can expire after read and before write:

```text
T0: GET K -> body, CAS=c0
T1: K expires via TTL
T2: REPLACE K with CAS c0 -> document may no longer exist
```

This can report **not found**, not necessarily a CAS mismatch. The application must decide:

- Does "expired" end the entity's lifecycle or merely a cache entry?
- Is an update-only API allowed to recreate the document?
- If the document was deleted and another worker created a new document under the **same key**, is it the same business entity?
- Can delayed events still arrive for a recreated document?

Never reset `@Version` to `null` and call `save` to "dodge a conflict". That can turn an update into a creation and violate entity lifecycle rules.

### 15.1. CAS Does Not Preserve TTL for You

Depending on the write path and options, a mutation may reset or alter expiry. If you need to keep the original expiration time, check the **preserve expiry** option supported by your SDK and test it against your version.

CAS answers "is the version still valid to edit?"; TTL answers "until when is the document valid?". They are independent decisions.

### 15.2. CAS Is Not Durability Either

CAS does not guarantee a mutation has replicated to all nodes or met a specific persistence threshold. If the business requires strong protection of inventory/order writes under node failure, configure **durability** per SDK documentation and cluster capacity.

Never equate "valid CAS" with "strong transactions and durability".

## 16. Designing APIs to Handle Conflicts Meaningfully

An API may encounter these situations:

| Situation | Possible Response / Action | Notes |
| --- | --- | --- |
| Valid request, CAS matches | Save and return updated result | May return new ETag |
| Snapshot seen by user is no longer current | `412 Precondition Failed` if using `If-Match` | Do not silently overwrite with stale form |
| Optimistic locking conflict between two service steps | `409 Conflict` or controlled retry | Depends on business rules |
| Out of stock on recomputation | Business conflict/validation response | Do not classify as CAS error |
| Document deleted / TTL expired | `404 Not Found` or contract rule | Do not upsert when update-only |
| Client omitted required `If-Match` | `428 Precondition Required` | Instruct client to reload |
| New key already exists on insert | Duplicate/conflict | Do not hide behind upsert |
| Timeout with unknown commit | Reconcile state / idempotency | Never assume uncommitted |
| Missing tenant permission | `401`/`403` per auth scheme | Never leak another tenant's data |

These status codes are **contract patterns**, not rigid laws for every API. More important than the status number is distinguishing **version conflicts**, **business invariants**, and **ambiguous write outcomes**.

### 16.1. Why Is "Last-Write-Wins" Sometimes Acceptable?

Not all data needs CAS-protected RMW. A low-impact UI preference field or cache value might intentionally choose **last-write-wins**.

Make that choice intentionally:

- Can data be overwritten without severe consequences?
- Can it be rebuilt from another source?
- Does the caller genuinely intend "the latest incoming payload overwrites everything"?
- Is there any risk of losing another user's edits or corrupting money/stock/points?

Never stumble into last-write-wins accidentally simply by using `upsert` or `save` without `@Version`.

## 17. Testing RMW Under Contention

Normal sequential tests cannot catch lost updates. You must **deliberately take two snapshots of the same version** and verify the outcome.

### 17.1. Control Test Simulating the Bug Without CAS

Run in an isolated test environment:

1. Create a stock document with `available = 10`.
2. Read two snapshots A and B, both seeing `10`.
3. From A, compute and write `available = 3` via `replace` without CAS.
4. From B, still using the stale snapshot, compute and write `available = 3` without CAS.
5. Demonstrate both operations succeed even though the business accepted two orders totaling 14.

The point is not to encourage omitting CAS in production, but to build a **control test** exposing the root bug.

### 17.2. Test Proving CAS Blocks Stale Writes

1. Reset the document to `10` and capture CAS `c0`.
2. Read A and B **before writing** so both capture `c0`.
3. Have A write with `cas=c0`, succeed, and get `c1`.
4. Have B write with `cas=c0` and assert it is rejected.
5. Re-read the document and expect `available = 3`.
6. Have B reload `c1`, evaluate `available=3 < requested=7`, and reject per business rules.

Use either the direct SDK API or a Spring Data entity with `@Version`, checking the exception matching the tested API.

### 17.3. Recommended Test Matrix

| Case | Expectation |
| --- | --- |
| Single writer, no contention | RMW succeeds, invariants hold |
| Two writers with same CAS, A saves first | B does not overwrite A |
| B retries after conflict with fresh snapshot | Revalidates and rejects when stock is insufficient |
| B retries repeatedly with stale CAS | Rejected; test catches broken retry loop |
| Two writers edit two independent fields | Neither change is lost to full-body overwrite |
| Two writers edit the same field | No arbitrary merge; conflict policy enforced |
| Client sends stale ETag | Returns precondition error, no overwrite |
| Client omits required ETag | Returns missing-precondition error |
| Document deleted between read and write | Handled as not-found, no blind upsert |
| Document expires via TTL between read and write | Lifecycle/expiry handled cleanly |
| Timeout after write actually succeeded | Recovery uses idempotency/stable identity |
| Two requests with different keys for same order | Business constraint/idempotency blocks duplicate creation |
| SDK `upsert` writer interleaves | Existing repository hits CAS conflict; write path audited |
| Unguarded SQL++ `UPDATE` | Does not apply `@Version` automatically; needs own policy |
| Two documents in one workflow | Transaction/compensation verified |
| Reactive pipeline retry | Does not reuse stale entity or duplicate side effects |
| Hot document, high contention | Conflict/retry metrics and alert thresholds verified |

### 17.4. Verify Correctness, Not Just Exceptions

A passing test should not assert only `OptimisticLockingFailureException`. Verify **the final state in Couchbase**: stock is non-negative, a newer name was not reverted, progress never decreases, and duplicate orders were not created.

If multiple services share the collection, run integration or contract tests for **every critical write path**; a repository with `@Version` cannot automatically fix an SDK writer performing unconditional upserts.

## 18. Observability and Operations

When deploying optimistic locking, monitor:

- Rates of `OptimisticLockingFailureException` and `CasMismatchException` by operation and document type.
- Retry counts, wait durations, and rate of requests hitting retry limits.
- P50/P95/P99 latency of the read–modify–write cycle.
- Business rejection counts after revalidation (e.g., "insufficient stock").
- Timeout / ambiguous mutation rate and reconciliation frequency.
- Writer concentration on hot document keys.
- Errors caused by TTL/not-found, wrong collection, or authorization failures.
- Replayed request counts and idempotency hit rates.
- Impact of SQL++ queries and batch jobs on repository CAS conflicts.

**Do not log CAS as a counter measuring "how many mutations happened".** You may log correlation IDs, operations, error types, and sanitized document keys per security policy, but never log sensitive tenant data or unnecessary raw payloads.

Metrics should distinguish **expected** conflicts (normal occasional races) from **abnormal** conflicts (hot keys or retry storms). When conflicts spike, adjusting the data model or coordination strategy beats cranking retries up to hundreds of attempts.

## 19. Exercise: Managing Seat-Limited Class Registration

A school offers class `java-101` with `remainingSeats = 1`. Two students register concurrently. Document:

```text
ID: course-capacity::acme::java-101
Body: remainingSeats = 1
```

The current application executes:

```text
GET capacity
if remainingSeats > 0:
    remainingSeats = remainingSeats - 1
    SAVE capacity
    CREATE enrollment
    SEND confirmation email
```

**Tasks:**

1. Trace the timeline when both requests read `remainingSeats = 1` and run without CAS.
2. Explain how CAS changes the second request's behavior.
3. Design a safe retry: after a conflict, what must be re-read and rechecked?
4. Why is CAS on `capacity` **not enough** to ensure `enrollment` is created atomically alongside deducting the seat?
5. If a client retries the request after a timeout, what prevents deducting a seat or sending an email twice?
6. If the class receives very high request volume, what model should you consider instead of a single hot document?
7. If `course-capacity` expires via TTL during processing, should code reset `version` and recreate it automatically?

**Solution hints:** both requests reading `1` can both write `0` and both confirm, causing overbooking. With CAS, one writer succeeds while the other hits a conflict. Upon re-reading `remainingSeats = 0`, the second request must be rejected or waitlisted — it cannot invent seats. Creating the enrollment and deducting capacity belong in an appropriate transaction or consistent workflow with compensation. Use a deterministic registration ID / idempotency key so retries neither create two enrollments nor send two emails; email sending needs its own idempotency/outbox mechanism. Never reset `version` on TTL expiration unless business rules explicitly allow regenerating capacity from scratch.

## 20. Checklist for Safe RMW

1. Have you listed all documents/fields that can be modified by multiple concurrent writers?
2. Do you recognize that `get → compute → save` is **not** automatically atomic as a whole?
3. In the SDK, did you capture CAS from the **same read as the body** and pass it via `replaceOptions().cas(...)`?
4. In Spring Data, does the entity use `@Version` from the right package and go through supported mapping?
5. Are any writers using `upsert`, unguarded `replace`, SQL++ `UPDATE`, or unconditional batch writes?
6. Are business invariants checked on the newly read snapshot and **rechecked after conflicts**?
7. Are retries bounded with sensible backoff, never looping on a stale entity/CAS?
8. Are CAS mismatch, duplicate key, not-found, TTL, validation, and timeouts distinguished?
9. Do HTTP requests retried after lost responses carry a stable idempotency key / operation ID?
10. Are external side effects kept out of non-idempotent retry loops?
11. When users edit older forms, does the API enforce the viewed version token and `If-Match`?
12. Do you avoid silently fetching the latest CAS to overwrite stale form submissions against UI contracts?
13. Do you distinguish business-level merge commands from full-body replaces?
14. Have you considered atomic counters/sub-documents or splitting hot keys under high contention?
15. When workflows span multiple documents, do you use transactions or compensation?
16. Are consistent bucket/scope/collection targets and tenant permissions enforced across readers and writers?
17. Do you distinguish CAS from TTL, durability, and idempotency?
18. Do reactive pipelines retry at the right scope without generating new UUIDs or repeating side effects?
19. Do integration tests read two snapshots before writing and assert final state?
20. Are conflict rates, retry counts, hot keys, and processing latencies measured?

## References

- [Spring Data Couchbase Reference](https://docs.spring.io/spring-data/couchbase/reference/): entity mapping, repositories, templates, optimistic locking, reactive operations.
- [Couchbase Java SDK — Key-Value Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `get`, `replace`, CAS, sub-document operations, and error handling.
- [Couchbase Java SDK — Distributed ACID Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): transactions when updates must span multiple documents in one workflow.
- [Couchbase SQL++ Reference](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/index.html): queries, mutations, and collection indexes.

## Conclusion

**Read–modify–write is a multi-step cycle that does not become a single atomic update merely because individual Couchbase operations are atomic.** Two workers can read the same version, compute from stale data, and overwrite each other, losing updates or breaking business invariants. In Spring Data Couchbase, pass the read version's CAS or use `@Version` along supported mapping paths to catch stale writes. On conflict, **re-read and recompute business intent**, or return an error to the client rather than writing blindly. When request retries, multiple documents, TTL, hot keys, or external side effects are involved, add idempotency, proper transactions/workflows, specialized atomic operations, concurrency tests, and operational observability.
