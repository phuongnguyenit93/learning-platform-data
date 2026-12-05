# Handling Two Concurrent Update Requests with CAS in Spring Data Couchbase

## 1. Context: Two Users Editing the Same Order

A customer support agent edits the delivery note on an order; almost at the same moment, the customer enables the gift-wrap option. Both requests read the original Order, modify **two different fields**, and write back the **entire document**. If the replace operation has no concurrency condition, one request can accidentally overwrite the value just updated by the other. That is a **lost update**, even though each individual request returned success.

In Couchbase, every document carries a **CAS (Compare-And-Swap)** value in its metadata. A CAS-conditional KV `replace` succeeds only if the document still has the exact CAS the application read. If someone writes to the document between read and replace, the application receives a conflict error and must **re-read, re-evaluate business rules, and recompute the update**. Never resubmit the stale JSON simply with a fresh CAS without accounting for what changed in between.

This exercise belongs to the **Hands-on Exercises** chapter of the **SPRING_DATA_COUCHBASE** module: building a Couchbase access layer using Spring Data document mapping, repositories, `CouchbaseTemplate`, SQL++, the KV SDK, and reactive APIs; practicing collection design, CAS handling, consistency, TTL, transactions, and reliable operations. The focus is **two concurrent update requests on the same document**—first verifying the mechanics, then extending to HTTP endpoints, bounded retries, and regression testing.

> **Scope:** The statements and Java snippets below target an authorized **dedicated lab cluster**. Timings, request counts, and "expected" results describe the designed scenario—**not observed output from a live cluster**. Always verify APIs against your exact Couchbase Server, Java SDK, and Spring Data Couchbase versions.

## 2. Learning Objectives and Deliverables

Upon completion, you must be able to:

1. Explain lost updates using an interleaving diagram of two writers and show why `GET → mutate object → save` can be unsafe.
2. Distinguish **Couchbase CAS metadata**, `@Version` on a Spring Data entity, business `schemaVersion`, and HTTP `ETag`.
3. Run a replace **without CAS** to observe an overwritten change in the lab; re-verify after resetting data.
4. Use `GetResult.cas()` and `ReplaceOptions.cas(...)` so only one of two writers sharing the initial CAS wins.
5. Implement bounded retries that **re-read the current document, reapply the request's exact intent, and replace with the fresh CAS**.
6. Build a two-thread test using a synchronization barrier so both read the same version before writing, rather than relying on flaky `Thread.sleep`.
7. Distinguish updates to **two independent fields** (potentially mergeable) from updates to **the same business state** (typically requiring conflict rejection/re-evaluation).
8. Use Spring Data `@Version`/repositories to detect optimistic locking; verify behavior across new entities, existing entities, custom queries, and reactive publishers.
9. Design returning `409 Conflict`, `412 Precondition Failed`, or requiring a fresh version via HTTP conditional updates per API contract.
10. Preserve TTL, distinguish timeouts/`DocumentNotFoundException`/CAS conflicts, understand durability vs. transactions, and avoid repeating side effects on retries.
11. Measure conflict rate, retry count, p95 latency, and correctness; submit observed metrics or clearly note what was not run.

### 2.1. Deliverables Table

| Artifact | Required Content |
| --- | --- |
| Seed data | Initial JSON, document ID, tenant, keyspace, TTL policy |
| Lost-update log | Two snapshots sharing one version, replace order, final document, and lost field |
| CAS conflict log | Two initial CAS values, one success, one conflict, post-write CAS |
| Retry log | Re-read count, final document containing both fields |
| Spring Data test | `@Version` mapping, one winning save, one optimistic locking conflict |
| API contract | Policy for 409/412, retries, idempotency, tenant authorization |
| Test matrix | Single writer, two writers, same-field, TTL, timeout, missing doc, cross-tenant |
| Report | Data outcomes, conflict/retry counts, timings, and unverified limitations |

**Definition of Done:** Tests demonstrate **no accepted updates are lost**, conflicts are detected and handled per policy, final documents are accurate, retries are bounded, TTL is not altered unintentionally, and all operations touch only the lab collection and tenant.

## 3. Environment Setup and Safety Rules

### 3.1. Requirements

- Couchbase Server supporting CAS KV operations and buckets/scopes/collections.
- Lab bucket `commerce`, scope `sales`, collection `orders`, or an equivalent authorized lab keyspace.
- Java 17+ and Couchbase Java SDK 3.x; exact versions taken from your application BOM.
- When testing Spring Data: compatible Spring Data Couchbase matching SDK/Server, with document mapping and repositories pointed at the exact keyspace.
- Read, insert, replace, and remove permissions **scoped strictly to lab data**; no Primary or Secondary Index is needed for `KV get/replace` by document ID.
- Run concurrency experiments in a dedicated runner/app able to reset documents cleanly between runs.

Never run tests that intentionally trigger lost updates on production data. Never run examples with a service account authorized across all tenants while skipping tenant checks.

### 3.2. Environment Sheet

| Component | Value to Fill In |
| --- | --- |
| Couchbase Server / edition | Unspecified |
| Spring Data Couchbase | Unspecified |
| Couchbase Java SDK | Unspecified |
| Bucket/scope/collection | `commerce.sales.orders` in lab |
| Document ID | `order::CAS-LAB-A::1001` |
| Tenant | `CAS-LAB-A` |
| Expiry/TTL policy | Unspecified |
| Timeout/durability level | Unspecified |
| Iterations and concurrency | Unspecified |

### 3.3. Operational Rules

1. Never run broad deletes like SQL++ `DELETE FROM ... WHERE tenantId=...` on a shared keyspace.
2. Never use `upsert` as a "reset" if IDs could collide with real data. For seeding, use `insert` on verified empty IDs or reset **only the exact lab ID** where authorized.
3. Every before/after comparison must start from the **exact same initial JSON**.
4. Never log real PII or real Order contents; use synthetic data only.
5. Use `CAS` to resolve contention; never remove CAS just to make retries "succeed."
6. If integration tests cannot run due to versions or permissions, record the blocker and missing output; **never fabricate results**.

## 4. Data and Business Contract

### 4.1. Initial Order Document

Document ID `order::CAS-LAB-A::1001` in `commerce.sales.orders`:

```json
{
  "_class": "salesOrder",
  "schemaVersion": 1,
  "tenantId": "CAS-LAB-A",
  "orderNumber": "ORD-CAS-1001",
  "status": "DRAFT",
  "deliveryNote": "Deliver during business hours",
  "giftWrap": false,
  "updatedAt": "2026-11-20T08:00:00Z"
}
```

Two nearly concurrent requests:

| Request | Simulated User | Intended Change | Must Not Do |
| --- | --- | --- | --- |
| A | Support agent | `deliveryNote := "Call before arrival"` | Must not change `giftWrap` |
| B | Customer | `giftWrap := true` | Must not change `deliveryNote` |

This models **two independent fields under the demo contract**. Once both A and B are accepted successfully, the final document must contain:

```json
{
  "deliveryNote": "Call before arrival",
  "giftWrap": true
}
```

All remaining fields (`tenantId`, `orderNumber`, `status`, `schemaVersion`, `_class`) must remain intact. CAS metadata changes after each successful mutation; never copy CAS into the JSON field `schemaVersion`.

### 4.2. Why Choose Two Independent Fields?

This example makes lost updates easy to see: request A only intends to update the note, yet accidentally wipes out B's gift-wrap toggle if A writes back stale JSON. When two requests **edit the same `status`**, the problem differs: you cannot trivially "keep both statuses." Business rules or a caller reload is required instead of auto-merging.

### 4.3. Invariants to Verify

- The document exists and belongs to the authenticated tenant.
- Only `DRAFT` orders allow note/`giftWrap` edits under lab policy.
- Request A modifies only `deliveryNote`; request B modifies only `giftWrap`.
- If another writer changes `status` to `CANCELLED` during retry, invalid changes **must be rejected**.
- Never convert permission or timeout errors into "not found."
- An already-committed request must never re-emit payment or shipping events due to CAS retries.
- A CAS conflict does not imply the client did anything wrong; it signals the data changed between read and write.

## 5. Seeding the Document and Reading Current CAS

### 5.1. Inserting Data into the Lab Collection

You can insert one document using SQL++ `INSERT` in an authorized environment:

```sql
INSERT INTO `commerce`.`sales`.`orders` (KEY, VALUE)
VALUES (
  "order::CAS-LAB-A::1001",
  {
    "_class": "salesOrder",
    "schemaVersion": 1,
    "tenantId": "CAS-LAB-A",
    "orderNumber": "ORD-CAS-1001",
    "status": "DRAFT",
    "deliveryNote": "Deliver during business hours",
    "giftWrap": false,
    "updatedAt": "2026-11-20T08:00:00Z"
  }
);
```

`INSERT` will not overwrite an existing document with the same ID. When re-running the lab, follow a **verified single-lab-ID reset procedure** rather than switching to `UPSERT` and risking overwriting someone else's data.

### 5.2. Reading CAS via Java SDK

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetResult;

// cluster already manages connections and credentials; never create per request.
Collection orders = cluster.bucket("commerce")
    .scope("sales")
    .collection("orders");

GetResult result = orders.get("order::CAS-LAB-A::1001");

System.out.println(result.contentAsObject());
System.out.println(Long.toUnsignedString(result.cas()));
```

The true CAS is **document metadata**, accessed via `GetResult.cas()`. It is represented as a `long` in the Java SDK; when returning it to users or over JSON/HTTP, preserve **all 64 bits** rather than passing it as a JavaScript number with limited precision.

### 5.3. CAS Is Neither a Timestamp Nor a Business Version

CAS changes whenever a document mutates and serves as an opaque matching token. **Never** treat it as a clock, cross-document chronological order, business counter, or strictly incrementing integer. Never use CAS to answer "when was the order updated," classify tenants, or decide authorization.

`schemaVersion: 1` describes only the current **JSON schema shape**. It never replaces CAS and must not be incremented when editing a note.

## 6. Lost Update Without CAS

### 6.1. Two Requests Read the Same Version

Suppose:

```text
                       Initial Document
                 deliveryNote = "Deliver during business hours"
                 giftWrap = false, CAS = C0

Time       Request A                        Request B
----       ---------                        ---------
t1         GET -> original, CAS=C0
t2                                          GET -> original, CAS=C0
t3         Set deliveryNote="Call first"
t4                                          Set giftWrap=true
t5         REPLACE full JSON without CAS
           -> C1, new note, wrap=false
t6                                          REPLACE stale JSON without CAS
                                            -> C2, old note, wrap=true

Result: A reported success, yet deliveryNote was overwritten by B back to the old value.
```

Reverse the write order and B's `giftWrap` gets lost instead. A successful save only proves the write landed—**it does not prove the write used the latest snapshot**.

### 6.2. Java Example Intentionally Triggering a Lost Update

Run this **strictly on the lab document**, capturing both stale snapshots before either replace executes:

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;

public final class UnsafeLostUpdateDemo {
    public static void run(Collection orders, String id) {
        GetResult snapshotA = orders.get(id);
        GetResult snapshotB = orders.get(id);

        JsonObject bodyA = JsonObject.fromJson(
            snapshotA.contentAsObject().toString()
        );
        JsonObject bodyB = JsonObject.fromJson(
            snapshotB.contentAsObject().toString()
        );

        bodyA.put("deliveryNote", "Call before arrival");
        bodyB.put("giftWrap", true);

        // No CAS condition: intentionally demonstrates unsafe code.
        orders.replace(id, bodyA);
        orders.replace(id, bodyB);

        System.out.println(orders.get(id).contentAsObject());
    }
}
```

Both A and B were read **before** either write. The second call writes the stale JSON with the new `giftWrap`, **losing the `deliveryNote` A just updated**. This sequence reproduces a race interleaving deterministically without waiting on thread scheduling; never use two CAS-less `replace` calls in real systems.

### 6.3. Why Not Judge by `updatedAt`?

If both writers set `updatedAt` to the current time, the final record still looks "fresh" while other changes were silently lost. Systems relying on client clocks also suffer clock skew. CAS compares the stored state **of that exact document**, independent of client clocks.

### 6.4. Verification Steps

1. Reset the document to section 4's initial data.
2. Run `UnsafeLostUpdateDemo.run` on the exact lab ID.
3. Read back via KV GET.
4. Record the actual `deliveryNote` and `giftWrap`.
5. Mark **CORRECTNESS FAIL** if both A and B succeeded yet one change disappeared.

Without a live lab connection, record only **model expectations**, never claim observed results.

## 7. Proper CAS: One Writer Wins, the Other Gets a Conflict

### 7.1. Conditional KV Replace

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.MutationResult;
import com.couchbase.client.core.error.CasMismatchException;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public final class CasTwoSnapshotsDemo {
    public static void run(Collection orders, String id) {
        GetResult snapshotA = orders.get(id);
        GetResult snapshotB = orders.get(id);

        JsonObject a = JsonObject.fromJson(
            snapshotA.contentAsObject().toString()
        );
        JsonObject b = JsonObject.fromJson(
            snapshotB.contentAsObject().toString()
        );

        a.put("deliveryNote", "Call before arrival");
        b.put("giftWrap", true);

        MutationResult resultA = orders.replace(
            id, a, replaceOptions().cas(snapshotA.cas())
        );
        System.out.println(
            "A success; new CAS=" + Long.toUnsignedString(resultA.cas())
        );

        try {
            orders.replace(
                id, b, replaceOptions().cas(snapshotB.cas())
            );
            throw new AssertionError(
                "Expected CAS conflict for stale snapshot B"
            );
        } catch (CasMismatchException expected) {
            System.out.println("B conflict: stale CAS");
        }
    }
}
```

**Expected:** A writes first and CAS advances from C0 to C1. B still presents C0 and hits `CasMismatchException`; the resulting document contains the new note while `giftWrap` remains false **until B retries properly**.

This does not finish B's business task; it is the **detection and data-loss prevention step**. B receives a conflict so the client can decide, or the server can rebase the update intent if safe to merge.

### 7.2. Comparing CAS Before and After

| Event | Expected CAS | Outcome |
| --- | --- | --- |
| A reads | C0 | Snapshot A |
| B reads | C0 | Snapshot B |
| A replaces with C0 | C0 matches | Success, produces C1 |
| B replaces with C0 | Current is C1 | Conflict, no overwrite |
| B re-reads | C1 | Sees A's new note |
| B replaces with C1 after merge | C1 matches if no other writer intervened | Success, produces C2 |

Symbols C0/C1/C2 are **not** real CAS values or `+1` increments. They merely represent distinct document versions.

### 7.3. Pitfall: Multiple `get` Calls with Mismatched CAS

Never take the body from one `GetResult` and the CAS from a different `GET` assuming they form a single snapshot. A conditional replace must use the **body derived from the exact snapshot whose CAS is passed**, or an application-level protocol proving token and payload correspond.

### 7.4. Pitfall: Catching a Conflict and Resubmitting the Stale JSON

Wrong:

```java
// Wrong: swaps only the CAS while keeping stale bodyB.
GetResult latest = orders.get(id);
orders.replace(id, b, replaceOptions().cas(latest.cas()));
```

This call succeeds and **overwrites A's new note**, defeating CAS entirely. A proper retry must **rebuild the body from `latest.contentAsObject()`**, applying only B's intended change.

## 8. Bounded Retries, Re-Reading, and Intent-Based Merging

### 8.1. Separating Command/Intent from Snapshot

In this demo, commands carry narrow intent:

```text
SetDeliveryNote(orderId, "Call before arrival")
SetGiftWrap(orderId, true)
```

Never carry "the whole Order JSON at version C0" as an unrestricted overwrite payload. The service loads the current Order and mutates **only the field owned by the command**.

### 8.2. Java: Retrying Against Fresh State

```java
import com.couchbase.client.core.error.CasMismatchException;
import com.couchbase.client.core.error.DocumentNotFoundException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public final class OrderPatchService {
    private final Collection orders;
    private final String trustedTenant;

    public OrderPatchService(Collection orders, String trustedTenant) {
        this.orders = orders;
        this.trustedTenant = trustedTenant;
    }

    public String setGiftWrap(String id, boolean giftWrap) {
        for (int attempt = 1; attempt <= 3; attempt++) {
            final GetResult current;
            try {
                current = orders.get(id);
            } catch (DocumentNotFoundException missing) {
                return "NOT_FOUND";
            }

            JsonObject body = JsonObject.fromJson(
                current.contentAsObject().toString()
            );

            if (!trustedTenant.equals(body.getString("tenantId"))) {
                throw new SecurityException("Tenant mismatch");
            }
            if (!"DRAFT".equals(body.getString("status"))) {
                return "NOT_EDITABLE";
            }

            if (Boolean.valueOf(giftWrap).equals(
                    body.getBoolean("giftWrap"))) {
                return "ALREADY_APPLIED";
            }

            // Update only the field this command is allowed to modify.
            body.put("giftWrap", giftWrap);
            try {
                orders.replace(
                    id, body,
                    replaceOptions()
                        .cas(current.cas())
                        .preserveExpiry(true)
                );
                return "UPDATED";
            } catch (CasMismatchException changedMeanwhile) {
                if (attempt == 3) {
                    return "CONFLICT_RETRY_EXHAUSTED";
                }
                // Next iteration fetches fresh doc, re-validates tenant/status,
                // builds fresh body and fresh CAS. Never reuse stale body.
            }
        }
        throw new IllegalStateException("Unreachable");
    }
}
```

**Example limitations:** The code uses string outcomes for lab readability. Real applications should use enums/result types, structured logging, deadlines, bounded backoff/jitter under heavy load, metrics, and authorization policies. Verify `preserveExpiry(true)` support on your SDK/Server version and behavior when a collection enforces a max TTL. Never assume every `replace` failure is a CAS mismatch.

### 8.3. Why Is `ALREADY_APPLIED` Useful?

During a retry, another request may already have set `giftWrap=true`. If the read reveals the desired state is already present and the assignment is idempotent by policy, skip the replace to avoid bumping CAS, altering TTL, or adding write load.

For `increment` or `appendEvent` commands, you cannot look at a current value and assume idempotency. Non-idempotent commands require dedicated **request IDs / idempotency keys** and explicit business guards.

### 8.4. Final Outcome After a Proper Retry

Once A writes the new note and B retries against the current document, the expected final JSON is:

```json
{
  "tenantId": "CAS-LAB-A",
  "orderNumber": "ORD-CAS-1001",
  "status": "DRAFT",
  "deliveryNote": "Call before arrival",
  "giftWrap": true,
  "schemaVersion": 1
}
```

These are the **relevant fields** to verify; a proper replace also preserves remaining fields such as `_class` and `updatedAt` per policy. If `updatedAt` should be refreshed, update it within the same successful mutation using standardized server/app time—never use it to replace CAS.

## 9. Two Truly Competing Requests via a Synchronization Barrier

To avoid tests depending on lucky thread scheduling, make both workers **GET the same initial CAS** and wait at a barrier before calling `replace`.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant B as Worker B
    participant DB as Couchbase KV
    A->>DB: GET Order
    DB-->>A: body0 + CAS=C0
    B->>DB: GET Order
    DB-->>B: body0 + CAS=C0
    Note over A,B: Barrier: both prepared their updates
    par Concurrent writes
      A->>DB: REPLACE(note, CAS=C0)
      B->>DB: REPLACE(giftWrap, CAS=C0)
    end
    DB-->>A: Success or CasMismatch
    DB-->>B: CasMismatch or Success
    Note over A,B: Exactly one writer can win if no other mutation intervenes
```

### 9.1. Java Concurrency Harness

```java
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import com.couchbase.client.core.error.CasMismatchException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public final class CasRaceHarness {

    public static List<String> runRace(Collection orders, String id)
            throws Exception {
        GetResult snapshotA = orders.get(id);
        GetResult snapshotB = orders.get(id);
        if (snapshotA.cas() != snapshotB.cas()) {
            throw new IllegalStateException(
                "Document changed during setup; reset lab"
            );
        }

        CountDownLatch prepared = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            Callable<String> taskA = () -> attempt(
                orders, id, snapshotA, "deliveryNote",
                "Call before arrival", prepared, start
            );
            Callable<String> taskB = () -> attempt(
                orders, id, snapshotB, "giftWrap",
                true, prepared, start
            );

            Future<String> a = pool.submit(taskA);
            Future<String> b = pool.submit(taskB);
            if (!prepared.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Workers did not reach the barrier"
                );
            }
            start.countDown();

            return List.of(
                a.get(10, TimeUnit.SECONDS),
                b.get(10, TimeUnit.SECONDS)
            );
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }

    private static String attempt(
            Collection orders, String id, GetResult snapshot,
            String field, Object value,
            CountDownLatch prepared, CountDownLatch start
    ) throws InterruptedException {
        JsonObject body = JsonObject.fromJson(
            snapshot.contentAsObject().toString()
        );
        body.put(field, value);
        prepared.countDown();
        if (!start.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Barrier timeout");
        }

        try {
            orders.replace(
                id, body,
                replaceOptions()
                    .cas(snapshot.cas())
                    .preserveExpiry(true)
            );
            return field + ": UPDATED";
        } catch (CasMismatchException expected) {
            return field + ": CONFLICT";
        }
    }
}
```

**Sample invocation** (assuming `orders` and `id` are set up as in section 5):

```java
var results = CasRaceHarness.runRace(
    orders, "order::CAS-LAB-A::1001"
);
System.out.println(results);
System.out.println(
    orders.get("order::CAS-LAB-A::1001").contentAsObject()
);
```

For a single document with no external writers, when both attempts present the same CAS, **expect exactly 1 `UPDATED` and 1 `CONFLICT`**. Neither A nor B is predetermined to win: the winner depends on execution scheduling, yet zero updates are lost.

### 9.2. The Test Does Not Automatically Retry the Conflicting Request

The harness demonstrates CAS detection; it **does not retry** the loser. To get both updates applied, invoke the **intent-based** command for the loser against the fresh document—e.g., `OrderPatchService.setGiftWrap` if B lost, or an equivalent `setDeliveryNote` if A lost. Never retry using the stale snapshot inside the harness.

### 9.3. Why Not Use `Thread.sleep(50)`?

Sleeping alters race likelihood without forcing both workers to observe C0 simultaneously. A test can "randomly pass or fail" without proving CAS works. Barriers/latches with timeouts make tests reproducible.

### 9.4. Measurements to Record

| Run | A Initial CAS | B Initial CAS | Winner | Loser | Post-Write CAS | Field Outcomes |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unchecked |
| 2 | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unchecked |
| 3 | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unchecked |

When printing CAS, use a lossless representation; never hardcode a fixed number in your report as Couchbase's default CAS.

## 10. Same-Field Conflicts: Do Not Always Retry and Merge

### 10.1. Two Requests Changing the Same Status

Example:

```text
Order.status = PENDING, CAS=C0

Request A: status -> APPROVED
Request B: status -> CANCELLED
```

If A wins, B receives a CAS mismatch. **Never automatically** reload `APPROVED` and overwrite it with `CANCELLED` simply because B asked for cancellation. Policy may forbid cancelling an `APPROVED` order, or B may require explicit confirmation.

### 10.2. Classifying Commands by Nature

| Command | Safe to Auto-Retry on Fresh State? | Condition |
| --- | --- | --- |
| `setGiftWrap(true)` | Possibly | Order status still allows edits, permissions valid, assignment idempotent |
| `setDeliveryNote(text)` | Possibly | User still authorized, no conflicting edit on the note itself |
| `status: PENDING→APPROVED` | Not by default | Must verify state machine against current version |
| `status: PENDING→CANCELLED` | Not by default | May conflict with `APPROVED` |
| `incrementInventory(-1)` | Needs dedicated protocol | Must not drop below 0; idempotency and conditional update required |
| `chargePayment` | Never blindly retry side effects | Idempotency key and payment state required |

### 10.3. Same-Field Conflicts Need an Explicit Contract

If A and B both set `deliveryNote` to different strings:

- You can enforce **first-writer-wins** and return a conflict to B.
- You can require the client to `GET` the new version and confirm the override.
- You can intentionally choose "last-writer-wins," provided its semantics and risks are documented openly.
- Never call it an "automatic merge" when one field can hold only a single value.

CAS is a **detection mechanism**, not a business arbitrator deciding which request is right.

## 11. CAS, Source Data, and TOCTOU Bugs

### 11.1. Business Check Followed by Unconditional Write Is a Race Window

If a service writes:

```java
SalesOrder order = repository.findById(id).orElseThrow();
if ("DRAFT".equals(order.getStatus())) {
    // Time can pass right here.
    repository.save(orderWithNewDeliveryNote);
}
```

checking `DRAFT` **does not guarantee** the Order is still `DRAFT` when `save` executes. Pair the check with a conditional write such as `@Version` CAS or the SDK CAS option. If CAS fails, re-read and **re-check status** rather than trusting the old status.

### 11.2. CAS Prevents Concurrent Edits on a Single Document

CAS stops a writer from overwriting a document modified between read and write. It **does not** automatically protect:

- Related Customer or Shipment documents changing in other collections.
- Uniqueness of `orderNumber` across documents.
- Rules like "at most one `APPROVED` order per account" spanning multiple documents.
- External actions like sending emails or charging cards.
- Another writer that bypasses CAS via unconditional `upsert`/`replace`.

When invariants span multiple documents, design transactions or shared guard protocols and verify races across all writers.

### 11.3. CAS Does Not Replace Validation or Authorization

A request can present the right CAS C0 while carrying a spoofed `tenantId`, an oversized `deliveryNote`, or an invalid state transition. The service must verify identity, permissions, and business rules **before writing**, and re-validate them against the fresh document on retries.

## 12. Error Classification: Conflict vs. Not Found vs. Unavailable

| State | Signal | Appropriate Handling |
| --- | --- | --- |
| Operation succeeded | `replace` returns `MutationResult` | Return new data/CAS, write audit log |
| CAS mismatch | `CasMismatchException` or Spring optimistic lock failure | `409`/`412` per API, or bounded re-read/rebase |
| Document missing | `DocumentNotFoundException` | `404`/contract; never create unexpectedly |
| Wrong tenant / unauthorized | Policy/RBAC denial | `403`/`404` per anti-enumeration policy |
| Timeout / network unavailable | Operation outcome unknown | Bounded retry per deadline, inspect state; never auto-label conflict |
| Mutation committed but response lost | Ambiguous result possible | Re-read state + idempotency; never repeat side effects |
| Validation failure | Note too long, state non-editable | `400`/`409` per business API |

**Never catch `Exception` and turn every failure into `CasMismatchException`** or "reload JSON and retry." Doing so hides infrastructure outages and risks corrupting data during cluster incidents.

### 12.1. `replace` Rather Than `upsert`

In this lab, we only edit existing Orders. `replace(id,body,casOptions)` applies strictly to an existing document; `upsert` is not how you implement optimistic locking when preventing accidental creation or unconditional overwrites. If a document was deleted or expired via TTL, an update request must never silently resurrect a new Order.

### 12.2. `DocumentNotFound` During Retry

Suppose B reads Order at C0 and A deletes it before B's replace. B may encounter not-found rather than CAS mismatch depending on state and method. Never automatically re-`insert` a deleted Order if business rules forbid it. Keep **deleted/missing** distinct from **concurrent update**.

### 12.3. Never Guess Expiration from Not Found

A missing document might never have existed, been deleted explicitly, or expired via TTL. Never conclude "expired" solely from a KV lookup. If history matters, maintain audit logs or tombstones per retention rules.

## 13. Idempotency and Side Effects During Retries

### 13.1. Assignment vs. Increment

`setGiftWrap(true)` is generally **state-idempotent**: applying it twice leaves it `true`. `incrementPoints(10)` is not idempotent: applying it twice adds 20. CAS conflict retries **do not** make a side-effecting command idempotent.

### 13.2. External Side Effects Do Not Roll Back with CAS

Wrong pattern:

```text
sendEmail("Order updated")
attempt CAS replace
if CAS mismatch:
    retry:
      sendEmail("Order updated") again
      attempt replace again
```

This can send multiple emails even though the document updated once. Instead:

1. Confirm the mutation committed.
2. Persist an event/outbox record at the right consistency boundary.
3. Have consumers deduplicate by idempotency key.
4. Retry only incomplete steps that can be safely deduplicated.

When document updates and outbox entries must commit atomically, use SDK-supported transactions or a reconcilable workflow; CAS on a single Order **never** commits a message broker transaction.

### 13.3. Request Idempotency Keys

An API can accept a client-generated `Idempotency-Key`. The server stores the command result keyed by tenant and operation. When retrying after timeouts, consult the key to avoid duplicating side effects.

Idempotency keys do not replace CAS: CAS resolves **concurrent modifications**, while idempotency resolves **replays of the same business command**. Both mechanisms complement each other.

## 14. TTL and CAS: Do Not Accidentally Refresh Expiry

### 14.1. TTL Is Separate Metadata

An Order in a lab may be created with an expiry. A CAS update checks only version staleness; it **does not automatically preserve TTL**. A `replace`/`upsert` can clear or reset expiry depending on options and collection/Server settings.

When business rules require keeping the original expiration, pass the SDK option supporting expiry preservation, such as:

```java
orders.replace(
    id,
    updatedJson,
    replaceOptions()
        .cas(current.cas())
        .preserveExpiry(true)
);
```

`current` and `updatedJson` are validated update variables. Verify `preserveExpiry` support on your exact Server/SDK version; never skip checking expiry just because "CAS matched."

### 14.2. Separate TTL Lab

1. Create a **dedicated temporary Order ID** with a short TTL—never touch the main seed Order.
2. Record its expiry using the API/metadata supported by your SDK/Server version.
3. Run a CAS replace with `preserveExpiry`.
4. Verify the expiry stays intact per policy rather than being extended unintentionally.
5. After expiration and a bounded check window, confirm normal reads no longer find the document.
6. When B retries after expiry, confirm it receives **NOT_FOUND** rather than creating a new Order.

Never run TTL tests with unbounded `Thread.sleep`. TTL expirations can delete documents mid-concurrency test; keep TTL tests separate so expiration is never mistaken for a CAS conflict.

## 15. Durability, Scan Consistency, and Transactions: Three Concerns Distinct from CAS

| Mechanism | Question It Answers | What It Does Not Do Alone |
| --- | --- | --- |
| **CAS** | Is the document still the exact version read before replace? | Does not provide durability, FKs, or multi-doc atomicity |
| **Durability level** | To what persistence/replica quorum must the write be confirmed? | Does not stop stale writes without CAS |
| **GSI scan consistency** | Must SQL++ queries wait for indexes to reflect new mutations? | Does not replace KV CAS or lock writers |
| **Transaction** | Can participating mutations commit atomically within supported bounds? | Does not force non-transactional writers to obey invariants |

### 15.1. KV GET/Replace by ID Needs No GSI

Every core step here uses the **KV document ID**, requiring neither primary nor composite indexes for `get`/`replace`. If an app discovers an Order's ID via SQL++ by `orderNumber` before updating via KV, that discovery query needs proper indexes and consistency, yet **CAS from the latest KV GET** remains the token for `replace`.

### 15.2. `NOT_BOUNDED` and `REQUEST_PLUS`

Global Secondary Indexes update asynchronously. SQL++ attribute queries may miss recent mutations under `NOT_BOUNDED`; `REQUEST_PLUS` waits for indexes to catch up before executing. GSI freshness **never fixes** lost updates if writes still use CAS-less `replace`.

### 15.3. CAS vs. Transactions

When two requests edit **only the same Order**, CAS is the primary tool. When business rules require updating an Order and a Customer or Inventory document **atomically**, consider Couchbase transactions or a stateful guarded/idempotent workflow per version and limits. Transactions also require sound conflict and retry design; never assume "just use transactions" covers all business edge cases.

### 15.4. Timeouts with Ambiguous Commit Outcomes

If `replace` times out, the client does not know whether the server committed. Never blindly resend an `increment` or side effect without checking state/idempotency. For `setGiftWrap(true)`, re-read and compare current state before retrying; if another writer just toggled it back to false, business rules must decide whether to force true or report conflict.

## 16. Spring Data Couchbase `@Version` and Optimistic Locking

### 16.1. Entity Mapping

Spring Data Couchbase supports CAS management via `@Version` on entities in compatible releases. An entity for the lab document:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@TypeAlias("salesOrder")
@Scope("sales")
@Collection("orders")
public class SalesOrder {
    @Id
    private String id;

    @Version
    private Long version;

    private Integer schemaVersion;
    private String tenantId;
    private String orderNumber;
    private String status;
    private String deliveryNote;
    private boolean giftWrap;
    private String updatedAt;

    public Long getVersion() { return version; }
    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getStatus() { return status; }
    public String getDeliveryNote() { return deliveryNote; }
    public boolean isGiftWrap() { return giftWrap; }

    public void setDeliveryNote(String deliveryNote) {
        this.deliveryNote = deliveryNote;
    }
    public void setGiftWrap(boolean giftWrap) {
        this.giftWrap = giftWrap;
    }

    // Add constructors/getters/setters or mappings matching
    // your actual Spring Data version configuration.
}
```

`@Id` maps the document key. `@Version` is used for **optimistic locking / CAS**, not the JSON field `schemaVersion`. `schemaVersion` indicates document structure; never use it instead of `version` when resolving concurrent writes.

In Spring Data Couchbase versions where `@Version` maps CAS metadata rather than a regular JSON field, **do not manually insert a `version` field into JSON seeds** if the goal is CAS. Inspect the stored document after repository saves and verify the mapping path in your version.

### 16.2. Repository

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface SalesOrderRepository
        extends CouchbaseRepository<SalesOrder, String> {
}
```

`repository.findById(id)` typically reads the document via KV by ID without needing a primary index. Saving an entity with `@Version` lets Spring Data pass CAS to detect optimistic locking conflicts. Never assume a custom `@Query` update or direct SDK replace outside the repository inherits the same logic automatically—verify every write path separately.

### 16.3. Testing Two Entities Loaded Before Mutation

```java
import org.springframework.dao.OptimisticLockingFailureException;

String id = "order::CAS-LAB-A::1001";

SalesOrder a = repository.findById(id).orElseThrow();
SalesOrder b = repository.findById(id).orElseThrow();

System.out.println("A version=" + a.getVersion());
System.out.println("B version=" + b.getVersion());

a.setDeliveryNote("Call before arrival");
repository.save(a);

b.setGiftWrap(true);
try {
    repository.save(b);
    throw new AssertionError("Expected optimistic locking conflict");
} catch (OptimisticLockingFailureException expected) {
    System.out.println("Stale Spring Data entity rejected");
}
```

**Expected:** Once both entities carry the same initial version and A writes first, `save(b)` throws the corresponding optimistic locking failure. Spring may wrap SDK errors into Spring Data's exception hierarchy; verify the exact exception type in your actual dependencies. This snippet illustrates semantics and does not claim compilation or framework execution.

### 16.4. Creating New Entities

Never copy an arbitrary CAS from another document or fabricate `@Version`. For new entities, let Spring Data detect newness according to its ID/version mapping rules. Creation/insert semantics differ from update/replace semantics; test `save`/`insert` and ID uniqueness against lab data before finalizing your service design.

### 16.5. Spring Data Retries Must Re-Fetch the Entity

Wrong:

```java
try {
    repository.save(staleEntity);
} catch (OptimisticLockingFailureException conflict) {
    repository.save(staleEntity); // Still stale.
}
```

Algorithmically right:

```text
on OptimisticLockingFailureException:
    re-fetch entity from repository
    validate tenant, permission, state transitions
    apply only command's intended field(s)
    save with fresh @Version
    retry bounded, else return conflict
```

If two requests edit the same field or trigger non-idempotent side effects, never auto-merge unless the business contract allows it. If the repository loads large entities with associations, evaluate unnecessary loading/`@N1qlJoin` mapping costs before choosing the update path.

## 17. `CouchbaseTemplate`, Sub-Document Mutations, and CAS Boundaries

An application may update an Order via `CouchbaseTemplate`, a repository, or the Java SDK directly. These write paths can differ in mapping, CAS handling, and new-entity detection:

| Access Path | What to Verify |
| --- | --- |
| Repository `save(entity)` with `@Version` | Does Spring Data pass and refresh CAS properly in your version? |
| `CouchbaseTemplate` / `CouchbaseOperations` | Which KV/Query call does the update method issue, and does it enforce conditional CAS? |
| Java SDK `replace(id,body,cas)` | Which snapshot supplied the CAS passed in? |
| Java SDK sub-document mutate | Is the CAS option set when validating original document version? |
| SQL++ `UPDATE` | Are preconditions/transactions enforced, and are update counts/`RETURNING` checked? |

### 17.1. Sub-Document Mutations Do Not Include Business Conflict Policies Automatically

When modifying only `giftWrap`, the sub-document API shrinks payloads and avoids rebuilding the whole JSON body. Yet never infer from "updating one path" that:

- Cross-field invariants were checked.
- Two requests cannot conflict on state.
- The client supplied a valid CAS precondition.
- Mutations can auto-merge in every situation.

For operations requiring "update only if the entire document has not changed since read," supply the CAS option and verify sub-document API behavior in your SDK version. For atomic/conditional counter updates, design explicit APIs and invariant checks rather than turning everything into full-document replaces unnecessarily.

### 17.2. SQL++ `UPDATE` Requires Custom Preconditions

A SQL++ `UPDATE` can change document fields, yet **never assume** Spring Data `@Version` applies automatically to custom DML statements. When updating via query, enforce explicit preconditions—such as status/version predicates within query scope and checking modified counts or transactions where supported—or switch to KV GET/CAS for single-ID optimistic locking.

Never create a primary index just to update an Order by ID. Once the ID is known and contention is on a single document, KV is the natural path to observe CAS cleanly.

## 18. Reactive: Retry Publishers Must Re-Read State

### 18.1. Reactive Repositories Do Not Eliminate Conflicts

`ReactiveCouchbaseRepository` exposes `Mono`/`Flux` for reactive I/O; it **does not** make saving a stale entity safe merely because the pipeline is asynchronous. With `@Version`, optimistic locking remains essential on the write path.

```java
import java.time.Duration;
import org.springframework.dao.OptimisticLockingFailureException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public Mono<SalesOrder> setGiftWrapReactive(
        ReactiveSalesOrderRepository repository,
        String id,
        String trustedTenant,
        boolean giftWrap) {

    return Mono.defer(() ->
            repository.findById(id)
                .switchIfEmpty(Mono.error(
                    new java.util.NoSuchElementException("Order missing")
                ))
                .flatMap(order -> {
                    if (!trustedTenant.equals(order.getTenantId())) {
                        return Mono.error(new SecurityException(
                            "Tenant mismatch"
                        ));
                    }
                    if (!"DRAFT".equals(order.getStatus())) {
                        return Mono.error(new IllegalStateException(
                            "Order cannot be edited"
                        ));
                    }
                    if (order.isGiftWrap() == giftWrap) {
                        return Mono.just(order);
                    }
                    order.setGiftWrap(giftWrap);
                    return repository.save(order);
                })
        )
        .retryWhen(Retry.backoff(2, Duration.ofMillis(25))
            .filter(error ->
                error instanceof OptimisticLockingFailureException
            ));
}
```

`ReactiveSalesOrderRepository` is the app's reactive interface extending `ReactiveCouchbaseRepository<SalesOrder,String>`. `Mono.defer` ensures every resubscription after a CAS conflict re-runs **both `findById` and business validation** rather than replaying `save` with the stale entity.

### 18.2. Example Limitations

- Retry counts are **bounded**, not mandatory production defaults.
- Backoff/jitter, deadlines, and exact exception types depend on configuration and versions.
- If `save` may have committed with an ambiguous response, perform re-read/idempotency rather than treating timeouts as optimistic locking.
- `retryWhen` handles only errors matching the filter; once exhausted, it emits the error so the service must map it cleanly to an API outcome.
- If two requests modify the same field, never retry blindly against business intent.
- Never call manual `subscribe()` inside a controller and return success before the terminal signal.

### 18.3. When Using the Reactive SDK Directly

Just like synchronous code, the reactive SDK provides GET/replace with CAS, with types, exception mapping, and operators per SDK version. The pattern stays **read fresh → validate → build patch → conditional write → handle conflict**. `flatMap` concurrency does not replace CAS; higher concurrency increases conflict rates.

## 19. REST API: `ETag`, `If-Match`, and Clear Conflict Responses

### 19.1. Why Are HTTP Preconditions Needed?

In a web application:

1. Clients `GET` the Order, displaying `deliveryNote` and `giftWrap`.
2. Client A edits the note; client B already had the form open earlier.
3. If B's `PATCH` carries no version token, the backend cannot tell whether B saw A's newer version.

HTTP provides `ETag` and `If-Match` to express "update only if the resource version still matches what I read." An `ETag` can wrap a server-derived opaque token built from CAS **when the API contract allows**, or a separate server-managed version token; never expose raw CAS as a meaningful numeric counter.

### 19.2. HTTP Exchange Example

```http
GET /lab/orders/order::CAS-LAB-A::1001 HTTP/1.1
Authorization: Bearer <lab-token>

HTTP/1.1 200 OK
ETag: "cas-<opaque-64bit-value>"
Content-Type: application/json

{"deliveryNote":"Deliver during business hours","giftWrap":false}
```

Clients A and B read the same `ETag`, then:

```http
PATCH /lab/orders/order::CAS-LAB-A::1001/delivery-note HTTP/1.1
Authorization: Bearer <lab-token>
If-Match: "cas-<opaque-64bit-value>"
Content-Type: application/json

{"deliveryNote":"Call before arrival"}
```

```http
PATCH /lab/orders/order::CAS-LAB-A::1001/gift-wrap HTTP/1.1
Authorization: Bearer <lab-token>
If-Match: "cas-<opaque-64bit-value>"
Content-Type: application/json

{"giftWrap":true}
```

If A writes first, A may receive `204 No Content` with the new `ETag`; B presents the old `ETag` and receives **`412 Precondition Failed`** per conditional-request semantics. B must `GET` the fresh version and resubmit after confirmation. Values inside `<...>` are descriptive placeholders, not real tokens or responses.

### 19.3. Distinguishing `409`, `412`, and `428`

| Scenario | Typical HTTP Status | Notes |
| --- | --- | --- |
| Missing `If-Match` when API requires preconditions | `428 Precondition Required` | Never update blindly |
| `If-Match` mismatches current version | `412 Precondition Failed` | Standard HTTP conditional update failure |
| Business state conflict beyond ETag alone | `409 Conflict` | May require user resolution |
| Resource does not exist | `404 Not Found` | Avoid leaking existence across tenants per policy |
| Caller unauthorized | `403` or `404` per policy | CAS does not grant authorization |
| Payload validation failure | `400`/`422` per contract | Never misclassify as CAS mismatch |
| Backend timeout/unavailable | Appropriate service error | Never disguise as 409/412 |

Status codes reflect API contract conventions; systems must stay consistent across UI messaging, retries, and privacy. Never return the newer Order JSON/PII inside a conflict response unless the caller is authenticated and authorized.

### 19.4. Why Never Accept CAS as a JSON Number?

CAS is a 64-bit value. Many JavaScript clients lose precision on integers above `2^53 - 1` when parsed as JSON numbers. Always use an **opaque `ETag`/string** or server-managed token; when parsing unsigned values in Java, use bit-preserving methods like `Long.parseUnsignedLong` after validating the token format.

Never rely on CAS for API security: a client who knows a CAS **gains zero authorization**. The backend must always validate authentication, tenant, and business state.

### 19.5. Controller/Service Must Enforce CAS at the Right Point

Server processing template:

```text
PATCH /orders/{id} with If-Match
  authenticate -> derive tenant from trusted principal
  KV GET current document and CAS
  authorize document/field
  compare supplied ETag with ETag(current CAS)
  validate payload and state on current body
  update only allowed fields
  KV replace with current CAS
     success -> 204/200 + new ETag
     CAS conflict -> 412
     missing -> 404
     backend error -> appropriate 5xx/timeout policy
```

**Important:** Comparing `ETag` before `replace` **is insufficient** unless `replace` itself enforces CAS; another writer can modify the document between the check and the write. Therefore, enforce **both the HTTP precondition and the conditional KV write**.

## 20. Minimal REST Service Example Using CAS

The service below intentionally separates tenant retrieval from HTTP authentication; `trustedTenant` must be extracted by the controller from the authenticated principal—**never** from a client-controlled JSON body or query parameter.

```java
import com.couchbase.client.core.error.CasMismatchException;
import com.couchbase.client.core.error.DocumentNotFoundException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.MutationResult;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public final class ConditionalOrderService {
    private final Collection orders;

    public ConditionalOrderService(Collection orders) {
        this.orders = orders;
    }

    public record ReadOrder(
        String deliveryNote, boolean giftWrap, String etag
    ) {}

    public record WriteResult(String code, String newEtag) {}

    private static String etag(long cas) {
        return "\"cas-" + Long.toUnsignedString(cas) + "\"";
    }

    public ReadOrder read(String id, String trustedTenant) {
        GetResult current = orders.get(id);
        JsonObject body = current.contentAsObject();
        requireTenant(body, trustedTenant);
        return new ReadOrder(
            body.getString("deliveryNote"),
            Boolean.TRUE.equals(body.getBoolean("giftWrap")),
            etag(current.cas())
        );
    }

    public WriteResult setGiftWrap(
            String id, String trustedTenant,
            String ifMatch, boolean desiredValue) {
        if (ifMatch == null || ifMatch.isBlank()) {
            return new WriteResult("PRECONDITION_REQUIRED", null);
        }

        final GetResult current;
        try {
            current = orders.get(id);
        } catch (DocumentNotFoundException missing) {
            return new WriteResult("NOT_FOUND", null);
        }

        JsonObject body = JsonObject.fromJson(
            current.contentAsObject().toString()
        );
        requireTenant(body, trustedTenant);

        if (!etag(current.cas()).equals(ifMatch)) {
            return new WriteResult("PRECONDITION_FAILED", null);
        }
        if (!"DRAFT".equals(body.getString("status"))) {
            return new WriteResult("NOT_EDITABLE", null);
        }

        body.put("giftWrap", desiredValue);
        try {
            MutationResult result = orders.replace(
                id, body,
                replaceOptions()
                    .cas(current.cas())
                    .preserveExpiry(true)
            );
            return new WriteResult("UPDATED", etag(result.cas()));
        } catch (CasMismatchException conflict) {
            return new WriteResult("PRECONDITION_FAILED", null);
        } catch (DocumentNotFoundException missing) {
            return new WriteResult("NOT_FOUND", null);
        }
    }

    private static void requireTenant(
            JsonObject body, String trustedTenant) {
        if (!trustedTenant.equals(body.getString("tenantId"))) {
            throw new SecurityException("Tenant mismatch");
        }
    }
}
```

The controller maps `WriteResult.code` to `428`, `412`, `409`, `404`, or `204`, authenticates/authorizes callers, and attaches `ETag` headers. This code is a **service skeleton** without complete controller, configuration, or observability wiring.

In this example, request B with a stale `ETag` is not rebased automatically by the server; it receives `412` so the client explicitly `GET`s and `PATCH`es again. This is the right choice when APIs want users to acknowledge concurrent changes.

### 20.1. Hardening Needed Before Production

- Validate `deliveryNote` length/content, request data types, and rate limits.
- Enforce field-level edit permissions per role.
- Never leak cross-tenant resources when callers guess document IDs.
- Apply CSRF protection for session-cookie auth and proper token handling per architecture.
- Handle multi-value `If-Match`, weak tags, or `*` per HTTP policy if accepted; this skeleton handles only a **single strong ETag**.
- Prevent ETag token reuse across distinct resources or representations; scope tokens and caching policies clearly.
- Emit success audits after commit, never sending emails before `replace`.
- Handle other SDK exceptions for timeouts and ambiguous durability failures.

## 21. CAS Inside Multi-Step Business Requests

### 21.1. Reading and Validating External Links Outside Order

Suppose a request must:

1. Read the Order.
2. Read the Customer to check account status.
3. Write the Order with CAS.

If the Customer is locked or deleted **after** step 2, CAS on the Order still succeeds. Without a conflict on the Order itself, CAS **does not detect** Customer mutations.

When invariants span both Order and Customer, use transactions or guards covering all participating writers, or design an eventually consistent workflow with explicit state/compensation policies. Never substitute "one extra `GET Customer`" and call it atomic.

### 21.2. CAS Is Not a Unique Index

Two requests can create two Orders with distinct document IDs yet the same `orderNumber`; each document has its own CAS, so both writes succeed. If `(tenantId, orderNumber)` must be unique, use a deterministic ID/claim record or suitable transaction/protocol—never expect CAS to guard uniqueness across arbitrary predicates.

### 21.3. Combining CAS with Outbox

When updating an Order must emit an event, persist the event/outbox at the right consistency boundary and publish after commit, with idempotent consumers. CAS on a single Order does not roll back emails or message brokers. Retries after ambiguous timeouts must re-read and check idempotency keys before emitting side effects.

## 22. When to Surface Conflicts to Users vs. Auto-Retry

| Scenario | Recommended Policy to Test | Rationale |
| --- | --- | --- |
| A note, B giftWrap (independent) | Server-side re-read/rebase if role/state permit | Both intents can coexist cleanly |
| A note, B different note | Return `409`/`412` or ask confirmation | One field cannot hold two values |
| A approve, B cancel | State machine decides; usually no auto-retry | Business order matters |
| A edits same Order 10×/sec | Bounded backoff/jitter retries, or return conflict | Prevent retry storms |
| Network drops after write | Re-read + idempotency | Commit may already have landed |
| A updates note, B deletes Order | Never resurrect deleted Order | Deletion/TTL is a lifecycle event |
| CAS conflict after tenant/role change | Abort update if no longer authorized | Re-check authorization on fresh state |

**There is no universal "retry 3 times on every CAS conflict" rule valid for all commands.** Retry budgets, backoff, and mergeable states must be defined per API contract.

## 23. Station-by-Station Practice: From Lost Update to Zero Data Loss

### Station A — Seed, Lock Invariants, and Record CAS C0

1. Fill out the environment table in section 3 and verify the lab collection.
2. Insert the JSON from section 4 via `INSERT` on a non-existent ID.
3. Use SDK `orders.get(id)` to inspect body and CAS C0.
4. Confirm `status = DRAFT`, `giftWrap = false`, `deliveryNote = "Deliver during business hours"`.
5. Record the ID, SDK/Server versions, and CAS **as a string** without rounding.
6. Define which fields you will modify and the policy when `status` changes.

**Gate:** Accurate data, non-production keyspace, CAS read from SDK metadata rather than `schemaVersion`.

### Station B — Intentionally Reproduce a Lost Update

1. Reset one lab ID to the initial JSON.
2. Run `UnsafeLostUpdateDemo.run`.
3. Inspect final `deliveryNote` and `giftWrap`.
4. Record initial snapshots A/B and write order.
5. Explain why a request can "succeed" yet lose its change.

**Expected from code order:** After A replaces then B replaces from stale snapshots, `giftWrap=true` while `deliveryNote` reverts to the old value. This is an **intentional demonstration bug**; never use this pattern outside the lab.

### Station C — Same Two Snapshots with CAS

1. Reset the document.
2. Run `CasTwoSnapshotsDemo.run`.
3. Record initial CAS for A and B; confirm both equal C0.
4. Record A's successful mutation and new CAS.
5. Verify B hits `CasMismatchException` without overwriting A's note.
6. Run KV GET after conflict and inspect the body.

**Gate:** One replace succeeds, one conflicts; zero committed changes lost. `giftWrap` is not yet true because B has not retried.

### Station D — Retry from the Fresh Document

1. Keep the post-Station-C document: new note, `giftWrap=false`.
2. Call `OrderPatchService.setGiftWrap(id, true)`.
3. Confirm the service reads the version containing A's note and validates tenant/status.
4. Confirm it replaces with the fresh CAS updating only `giftWrap`.
5. Re-read the full document.
6. Verify both the new note and `giftWrap=true` are present.

**Gate:** Both independent intents are preserved; stale JSON was never reused on retry.

### Station E — Two Truly Concurrent Workers

1. Reset the document.
2. Run `CasRaceHarness.runRace` with two threads.
3. Repeat several runs, resetting before **each** run.
4. Do not assume A or B always wins.
5. Record `UPDATED`/`CONFLICT` counts.
6. Read CAS/body afterward; verify only the winner's change landed and the loser's was not applied automatically.
7. Then invoke the loser's re-read/rebase command to complete the remaining intent.

**Gate:** Absent a third writer, every run produces exactly one `UPDATED` and one `CONFLICT`; after retry, both updates are present. If any run behaves differently, inspect infrastructure logs, resets, or barrier behavior before blaming CAS.

### Station F — Spring Data `@Version`

1. Set up the entity/repository from section 16 or match your real project.
2. Load two entity instances A and B for the same Order.
3. Verify both hold the same optimistic locking version.
4. Save A; attempt to save B.
5. Observe the exact exception thrown by your Spring Data version.
6. Re-fetch B and apply only its intended field without overwriting A's note.
7. Verify final JSON via raw SDK after all saves.

**Gate:** Spring repository never hides lost updates; `@Version` is never confused with `schemaVersion`.

### Station G — HTTP `If-Match`

1. Build GET/conditional PATCH endpoints in the lab app, extracting tenant from the authenticated principal.
2. Two clients GET the same resource and receive ETag E0.
3. A PATCHes the note with `If-Match: E0`.
4. B PATCHes gift wrap with `If-Match: E0`.
5. Observe one client succeeding and the other receiving `412`.
6. B re-fetches E1, sees the new note, and confirms PATCHing gift wrap with `If-Match: E1`.
7. Inspect final document, ETag E2, and confirm responses leak no unauthorized data.

**Gate:** The server checks both `ETag` **and** performs a conditional CAS replace. Checking only the header before a CAS-less replace fails under concurrent arrivals between check and write.

### Station H — Testing Business State Conflicts

1. Reset the document with `status = PENDING` per the extended scenario.
2. A requests `APPROVED`; B requests `CANCELLED`.
3. Have both workers read the same version and attempt CAS writes.
4. Confirm the loser does not auto-retry to force an invalid state transition.
5. If policy allows transitioning from the winner's state to the loser's state, document the rule; otherwise return `409`/`412`.

**Gate:** Never silently turn a sensitive state workflow into "last write wins" without explicit approval.

### Station I — Edge Cases and TTL

Test sequentially on **separate lab IDs** to avoid cross-talk:

- GET a nonexistent ID.
- Delete an ID after one writer read it and before its replace.
- Change the `tenantId` field or use a different tenant context to test authorization.
- Create a temporary Order with expiry and replace with `preserveExpiry`.
- Simulate an ambiguous timeout/exception; verify the service does not misclassify it as a CAS conflict.
- Induce high contention; confirm bounded retries and clean termination.

**Gate:** `NOT_FOUND`, `CONFLICT`, `FORBIDDEN`, `UNAVAILABLE`, and `NOT_EDITABLE` remain distinct classes rather than collapsing into one outcome.

### Station J — Reporting and Cleanup

1. Fill in the section 27 results table and section 31 self-check.
2. Capture sanitized logs/traces tagged with your test run ID.
3. Reconcile successful mutation counts against CAS changes and final fields.
4. Document the auto-retry vs. conflict decision per command.
5. Clean up **strictly lab IDs** where authorized and unused by other tests/jobs; log before/after state.

## 24. Minimum and Extended Test Matrix

| Case | Setup | What Must Be Observed |
| --- | --- | --- |
| Normal single writer | GET C0, replace with CAS C0 | Success; valid body, CAS updated |
| Two writers sharing C0 | Two snapshots before write | One success, one conflict |
| Two writers without CAS | Two stale JSONs then replace | One update can be lost |
| Proper retry | Re-read after conflict | Winner change preserved; valid loser change applied |
| Broken retry | Reuse stale JSON with new CAS | Update can be lost; test must catch it |
| Same-field conflict | Two different `deliveryNote` values | No meaningless auto-merge |
| Business state conflict | `APPROVED` vs `CANCELLED` | State machine governs outcome |
| Intent already satisfied | `giftWrap=true` before retry | NOOP/idempotent per contract |
| External writer changes CAS | Another SDK/repository writer | Stale save blocked when CAS is used |
| Deleted document | Deleted between GET and replace | Never silently re-inserted |
| Expired TTL | Expires before replace | `NOT_FOUND`/contract, no resurrection |
| Preserved TTL | Replace with preserve expiry | Lifetime not extended beyond policy |
| Status leaves DRAFT | Another writer changes status | Retry re-validates and rejects |
| Wrong tenant | Context A, document tenant B | Blocked without leaking data |
| Backend timeout | Simulated infra failure | Not misclassified as stale-CAS by default |
| Lost response after commit | Ambiguous mutation | Re-read/idempotency; no duplicated side effects |
| Sustained retry contention | Multiple writers on hot doc | Bounded attempts, no retry storm |
| Stale Spring Data entity | Equal `@Version` tokens | Optimistic locking failure |
| Reactive two-writer | Two pipelines load same version | Conflict or policy-driven retry |
| Missing `If-Match` | PATCH without precondition | `428` or matching policy |
| Stale API `ETag` | PATCH after another mutation | `412` |
| Side effects | Email/outbox during retry | Same business event never emitted twice |

### 24.1. Unit Tests and Integration Tests Have Distinct Roles

Unit tests mocking repositories prove **the service re-fetches after conflict** and caps retries. They do not prove the server enforces CAS atomically. Run integration tests against the Couchbase lab to verify:

- Two replaces sharing an initial CAS.
- Actual exception classes from the Java SDK and Spring Data.
- Post-mutation CAS, expiry preservation, and delete behavior.
- Transactions, durability, and timeouts where applicable.
- Stored JSON in the exact target collection.

### 24.2. Never Assert "A Must Win"

In concurrency tests, who wins depends on scheduling. Proper assertions:

```text
updated_count == 1
conflict_count == 1
final_doc == state_of_winner_before_retry
after_correct_retry:
  deliveryNote == "Call before arrival"
  giftWrap == true
```

Never assert `writer A always wins` or `new CAS == old CAS + 1`.

### 24.3. Correctness Also Checks Untouched Fields

After both updates, confirm `_class`, `tenantId`, `orderNumber`, `status`, `schemaVersion`, and extension fields remain intact. A service reconstructing JSON from only a few fields can avoid CAS conflicts yet still drop untouched fields.

## 25. Proper Logging, Tracing, and Metrics

### 25.1. Attaching Correlation IDs per Request

Requests A and B carry separate trace IDs while referencing the same `documentId`, logged in internal audits using hashed/redacted IDs per policy. Classify operations:

```text
HTTP PATCH /orders/{id}
  -> authorization
  -> KV GET
  -> validation
  -> KV REPLACE (cas=true)
  -> success | conflict | missing | unavailable
  -> response serialization
```

Never log full ETag tokens, raw CAS values, customer names/emails, full JSON bodies, or auth tokens in public logs. Log correlation IDs and controlled request-version fingerprints when needed for investigation.

### 25.2. Recommended Metrics

| Suggested Metric | Meaning |
| --- | --- |
| `orders.patch.attempts` | Total Order edit requests |
| `orders.patch.success` | Committed commands |
| `orders.patch.cas_conflict` | Failed CAS preconditions |
| `orders.patch.retry_attempts` | Extra attempts after conflict |
| `orders.patch.retry_exhausted` | Requests exhausting retry budget |
| `orders.patch.not_found` | ID has no valid document |
| `orders.patch.not_editable` | Business state forbids edits |
| `orders.patch.forbidden` | Policy/RBAC denial |
| `orders.patch.unavailable` | Timeouts / cluster unavailability |
| `orders.patch.latency` | End-to-end command p50/p95/p99 |
| `orders.patch.kv_latency` | GET/REPLACE latency per operation |
| `orders.patch.side_effect_duplicate` | Deduplicated event occurrences |

Metric tags should use `operation`, `outcome`, `apiRoute`, and `tenantGroup` (if permitted)—never tag by individual document ID, which explodes cardinality and creates security risks.

### 25.3. Lower Conflict Rate Is Not Always Better

If conflicts drop to zero because code removed CAS, **silent lost updates may be climbing**. The right priority is protecting correctness first, then reducing needless contention via command design, batching, lower write amplification, or better aggregate partitioning.

Never push conflict rates to zero by allowing infinite retries or letting stale updates win.

## 26. Benchmarking CAS Under Concurrent Load

### 26.1. Controlled Experiment

Measure two workloads:

1. **Low contention:** 1 request per Order, or each request updating a distinct ID.
2. **High contention:** 2–16 concurrent writers targeting one lab ID, all using conditional CAS and contract retry logic.

Hold JSON size, duration, timeouts, iteration counts, and durability settings constant. Changing multiple variables at once makes comparisons meaningless.

### 26.2. Benchmark Table

| Metric | 1 Writer | 2 Writers Same ID | 8 Writers Same ID | Notes |
| --- | --- | --- | --- | --- |
| Operations attempted | Unmeasured | Unmeasured | Unmeasured | |
| Successful mutations | Unmeasured | Unmeasured | Unmeasured | |
| CAS conflicts | Unmeasured | Unmeasured | Unmeasured | |
| Retry attempts | Unmeasured | Unmeasured | Unmeasured | |
| Retries exhausted | Unmeasured | Unmeasured | Unmeasured | |
| p50 request latency | Unmeasured | Unmeasured | Unmeasured | |
| p95/p99 request latency | Unmeasured | Unmeasured | Unmeasured | |
| KV GET/replace counts | Unmeasured | Unmeasured | Unmeasured | |
| Final document correct? | Unchecked | Unchecked | Unchecked | |
| Unexpectedly overwritten fields | Unchecked | Unchecked | Unchecked | |

Bound concurrency and iteration counts to lab capacity. Never stress-test real documents. Without enough samples for p99, explicitly state **insufficient statistical sample**.

### 26.3. What Increases Under Higher Contention?

- CAS conflict and retry rates.
- Re-read KV GET counts after conflicts.
- p95/p99 latency from queuing, retries, and backoff.
- CPU/GC from JSON rebuilding and serialization.
- Duplicate side effects if idempotency is weak.

SQL++ `EXPLAIN` reveals nothing about CAS conflicts because this exercise uses KV by ID. Inspect KV spans, application metrics, and SDK traces—never blame the Index Service when no SQL++ query is involved.

### 26.4. Optimizing Data Models When One Document Gets Too "Hot"

If many actors continuously update **independent** parts of one Order, whole-document CAS creates legitimate contention. Before raising retry counts:

- Evaluate sub-document APIs with matching invariant checks.
- Consider splitting data with independent lifecycles if doing so preserves required aggregate consistency.
- Use a workflow/state machine instead of letting every request overwrite the same object.
- Consider actor/single-writer serialization for workflows needing strict ordering.

Never split a document solely to reduce CAS conflicts if doing so breaks mandatory aggregate atomicity.

## 27. Practice Results Sheet to Complete

### 27.1. Before/After Table

| Step | Initial CAS | A Outcome | B Outcome | Final deliveryNote | Final giftWrap | Pass? |
| --- | --- | --- | --- | --- | --- | --- |
| Seed | Unmeasured | — | — | Deliver during business hours | false | Unchecked |
| Replace without CAS | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Expected FAIL |
| Replace same C0 with CAS | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unchecked |
| B/A retry after conflict | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unchecked |
| Spring Data `@Version` | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unchecked |
| API `If-Match` | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unmeasured | Unchecked |

Never fabricate CAS values or latencies. In runs where B wins, expected intermediate field states differ from when A wins; match against actual results and the contract.

### 27.2. Sample Result Narrative

> In run X, two writers read the same CAS C0. One replace succeeded and produced a new CAS; the other replace was rejected due to stale CAS. When the runner re-read and applied **only the requested field** under business policy, the final JSON contained both the new note and `giftWrap=true`. No tenant or schema fields were altered. Timing and attempt counts are recorded in the test table.

This is a **reporting template**, not an observed run. If infrastructure exceptions occurred or seeds were not reset, report those conditions rather than tweaking data to match expectations.

### 27.3. Signs a Lab Submission Fails

- Two writers sharing a CAS both report success unaware of the other mutation.
- One request reports success yet its field vanishes when policy forbids overwriting.
- Retry swaps only CAS while reusing stale JSON.
- `@Version` is bypassed on a `@Query` or SDK update path.
- Service swallows conflicts and returns a fake `200 OK`.
- Retries `upsert` to recreate a deleted or unauthorized Order.
- Timeouts are classified as certain CAS conflicts.
- TTL is silently reset or external events fire repeatedly.

## 28. Operations and Rollout in Real Applications

### 28.1. Separate Policies per Command Type

Never flip a global `enableCasRetryForAllWrites` flag across every service. Define explicitly:

1. Which commands may auto-merge.
2. Which commands always return conflict to callers.
3. Retry budgets and time limits per route.
4. Which business states must be re-validated.
5. Which side effects are idempotent or outbox-backed.
6. Durability levels and TTL preservation policies.
7. Metrics and alerts for rising retry exhaustion.

### 28.2. Canary Before Enabling Across All Traffic

```mermaid
flowchart TD
    A["Baseline conflict/lost-update signals"] --> B["Add @Version / conditional KV write"]
    B --> C["Integration concurrency tests"]
    C --> D{"Correctness PASS?"}
    D -->|"No"| E["Fix code and retry policy"]
    E --> C
    D -->|"Yes"| F["Canary on a subset of requests/tenants"]
    F --> G{"409/412, latency, UX acceptable?"}
    G -->|"No"| H["Roll back feature/handler; keep CAS"]
    G -->|"Yes"| I["Gradual rollout"]
    I --> J["Monitor conflict rate, exhaustion, side effects"]
```

When adding CAS to code that previously overwrote silently, **409/412 counts may rise** as the system starts surfacing pre-existing contention. That is not a CAS bug; refine UX and business retry policies without dropping version checks.

### 28.3. Safe Rollback

If a canary triggers incidents due to exception mapping or retry storms:

- Disable **auto-retry** and surface conflicts cleanly to protect data integrity.
- Never roll back by default to **unconditional replaces** if doing so risks silent data loss.
- Preserve audit logs and idempotency keys to avoid re-firing side effects on restart.
- Watch mixed-version deployments: an older app instance without CAS can still break invariants.
- If schema or `@Version` mapping changed, verify older binaries still read and save safely before rolling back.

### 28.4. Auditing All Write Paths

| Write Path | Risk of Bypassing CAS | Mitigation |
| --- | --- | --- |
| Spring Data repository `save` | Entity lacks `@Version` or uses stale mapping | Integration test on shared document |
| Java SDK `upsert/replace` | CAS not passed | Shared service / conditional replace |
| `CouchbaseTemplate` | Method semantics differ from expectations | Code review + live tests |
| SQL++ `UPDATE` | Update lacks proper preconditions | Explicit predicates/transactions or KV CAS |
| Import/batch jobs | Overwrites with stale full JSON | Re-read/CAS and audit results |
| Event consumers | Late or duplicate events | Idempotency / version state checks |
| Admin tools | Direct edits bypassing service | RBAC/runbooks and audit trails |

Even a single write path ignoring CAS can undermine optimistic locking across every other path. Inventory and restrict write permissions rather than fixing only one endpoint.

## 29. Common Troubleshooting Matrix

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| Lost updates even though all requests return 200 | Unconditional `replace`/`upsert` | `GET` + CAS `replace` or versioned repository |
| `CasMismatchException` even with a single user | Background job/writer editing same doc | Trace all writers; never strip CAS |
| Retry succeeds yet note reverts | Reused stale JSON with new CAS | Re-read body and rebase intended field only |
| Infinite retries, p99 spikes | Hot doc or unbounded retry loop | Add backoff/jitter, max attempts, 409/412 |
| `@Version` ignored in custom SQL++ | DML bypasses repository save/version logic | Add explicit conditional update logic |
| `schemaVersion=1` used as CAS | Confused schema version with metadata | Separate `schemaVersion` from `@Version` |
| Two requests set different notes | Same-field conflict | Apply business decision / 409 / 412 |
| B cannot retry after A approves | State machine changed | Re-validate current status |
| HTTP `If-Match` matches yet lost update occurs | Checked header, replaced without CAS | Perform conditional KV replace after check |
| API edits succeed without `If-Match` | Handler missing precondition check | Return `428` or enforce required token |
| CAS passed through JS loses precision | JSON number exceeds safe integer | Use opaque `ETag`/string |
| `GET` succeeds then `replace` throws `NOT_FOUND` | Document deleted or expired between steps | Never auto-`upsert` back |
| CAS retry treats timeouts as mismatches | Overbroad exception catch | Classify ambiguous timeouts and re-read |
| TTL extends after update | Replace did not preserve expiry | Check `preserveExpiry`/version/policy |
| Cross-tenant Customer data read | Checked CAS without checking authorization | Validate tenant/role against current body |
| JSON state right yet email sent twice | Side effect inside retry loop | Move to post-commit outbox/idempotency |
| Reactive publisher saves stale entity again | Retried only `save` without re-fetching | Wrap in `Mono.defer` to re-run full flow |
| Flaky race test | Relies on sleep/scheduling | Synchronize pre-write with a barrier |
| Race harness yields two conflicts | Third writer or CAS changed before setup | Isolate/reset lab, trace mutations |
| Repository save conflicts differently from SDK | Paths follow different policies | Standardize service and integration tests |
| KV write fast yet API slow | Serialization, network, retries, or backoff | Measure each span and end-to-end latency |
| CAS conflicts on unrelated fields | Document-wide CAS scope | Review aggregate boundaries or sub-doc policy |

## 30. Acceptance Checklist and 100-Point Rubric

### 30.1. Checklist

- [ ] Uses only authorized lab keyspace, tenant, and IDs.
- [ ] Includes seed JSON and real baseline CAS from `GetResult.cas()`.
- [ ] Reproduced lost update without CAS and identified the lost field.
- [ ] Tested two replaces sharing CAS C0: one succeeds, one conflicts.
- [ ] Retries never reuse stale JSON; always re-read and re-validate business state.
- [ ] Final document contains both `deliveryNote` and `giftWrap` as required.
- [ ] Untouched fields remain preserved after updates.
- [ ] Two-worker concurrency test uses a barrier rather than sleep.
- [ ] Spring Data `@Version` verified with two stale entities.
- [ ] `ETag`/`If-Match` API implemented or 409/412/428 mapping fully documented.
- [ ] `NOT_FOUND`/`FORBIDDEN`/`UNAVAILABLE` handled distinctly from CAS conflicts.
- [ ] TTL/expiry preservation tested; no incorrect `upsert` resurrection.
- [ ] Side effects execute idempotently without duplicating on retries.
- [ ] Same-field and state-machine conflicts tested.
- [ ] Metrics/traces, retry caps, and stop/rollback plans documented.
- [ ] Real metrics recorded or unexecuted parts clearly disclosed.

### 30.2. Suggested Rubric

| Category | Max Points | Standard |
| --- | ---: | --- |
| Understanding lost updates and interleaving | 15 | Explains two snapshots with C0 and overwrite |
| Proper SDK CAS usage | 20 | `GET.cas()` + conditional replace + conflict handling |
| Safe retry/rebase | 20 | Fresh GET, re-validation, intended-field-only, bounded |
| Deterministic concurrency test | 15 | Barrier, no fixed winner assumption, proper assertions |
| Spring Data / Reactive / HTTP contract | 10 | Distinguishes `@Version`, `ETag`, 409/412 |
| Failures / TTL / idempotency | 10 | Never swallows timeouts, never duplicates side effects |
| Logs, metrics, report, cleanup | 10 | Clear evidence and zero production impact |
| **Total** | **100** | |

Instructors may adapt the rubric when environments lack SDK or HTTP test access, but must separate **executed real results** from **theoretical analysis**. Never award points assuming CAS worked without evidence.

## 31. Self-Check Questions

1. Why can two requests modifying two different fields still cause a lost update with whole-document replace?
2. Where does CAS live: a JSON field, `@Version`, SDK metadata, or `ETag`?
3. Why is `schemaVersion` not CAS?
4. Can a replace with CAS C0 still succeed after another writer modifies the document?
5. With two writers using CAS C0 and no intervening mutations, can both replaces succeed?
6. Why is `CasMismatchException` the expected outcome in the conflict test?
7. Is catching a CAS conflict and resubmitting the stale body with the new CAS safe?
8. What is the difference between retrying a **command** vs. retrying a **serialized entity**?
9. When can `setGiftWrap(true)` return `ALREADY_APPLIED`?
10. Why is `incrementInventory(-1)` not inherently idempotent?
11. If two requests change the note to two different strings, what policies make sense?
12. If an Order moves from `DRAFT` to `CANCELLED` during a retry, what must the service do?
13. Why does a test using only `Thread.sleep` fail to prove two requests read the same C0?
14. Why should a concurrency test never assert A always wins?
15. How does `@Version Long version` in Spring Data relate to CAS?
16. When calling `@Query` `UPDATE`, can you assume `@Version` is checked automatically?
17. Why must `CouchbaseTemplate` and import jobs be audited separately?
18. Under what condition should a stale HTTP `If-Match` return `412`?
19. When should `409` be returned instead of `412`?
20. Why must the server enforce CAS **on `replace`** even after checking `If-Match`?
21. Should 64-bit CAS be sent to JavaScript clients as a JSON number?
22. Why does possessing a valid CAS token not prove a caller is authorized to edit an Order?
23. Does a timeout after `replace` prove the replace failed?
24. When a document's TTL expires between `GET` and `replace`, should the app `upsert` it back?
25. What does `preserveExpiry(true)` solve, and does CAS handle it automatically?
26. How do durability level and CAS protect two different properties?
27. If updating two independent documents requires atomicity, is single-document CAS enough?
28. Why is reactive `retryWhen` broken if it only resubscribes `repository.save(staleEntity)`?
29. Why is a conflict rate of 0 insufficient to conclude an app has no lost updates?
30. How should an email-sending command outside the database use idempotency/outbox to avoid duplicates on retry?
31. How do you verify a race test passes when the winner varies across runs?
32. Which metrics should you monitor when multiple writers hammer a hot document?

## 32. Extension Exercises

### A. Two Requests Editing the Same Path with Business Priority

Create two `deliveryNote` update requests: one from an admin staff member and one from a customer. Implement a priority policy based on **role, timestamp, and Order status**. CAS provides only the precondition; demonstrate that authorization and override rules do not depend on thread speed.

### B. Non-Negative Inventory Counter

Model `stockAvailable` in an Inventory document. Two concurrent requests place orders, each decrementing 1 when stock is 1. Implement `GET → validate stock > 0 → CAS replace decrement`; the loser must re-read and observe 0, **never decrementing to -1**. Add an idempotency key if payment or fulfillment emits side effects.

### C. Reactive Stress Test

Send 2, 4, 8, and 16 concurrent requests to the same ID through Reactor, measuring CAS conflicts, p95 latency, and retry exhaustion. Bound `flatMap` concurrency and never use fire-and-forget `subscribe()`. Compare against requests updating 16 distinct IDs.

### D. Versioning in APIs

Build a `GET` endpoint returning an opaque `ETag` and `PATCH` requiring `If-Match`; test `204`, `412`, `428`, missing doc, and tenant mismatch. Explain when clients must re-fetch vs. when the server may rebase independent commands while preserving authorization.

### E. Mixed-Writer Migration

Simulate one Spring Data worker using `@Version` alongside an import job calling unconditional SDK `replace`. Verify that a single CAS-less write path can silently drop data, then design how to fence older writers, restrict permissions, and enforce CAS across all paths.

## 33. References and Version Notes

Verify against official documentation for your deployed Couchbase Server, Java SDK, and Spring Data Couchbase stack:

- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `GET`/`replace`, CAS, exceptions, expiry options.
- [Couchbase Java SDK — Sub-Document Operations](https://docs.couchbase.com/java-sdk/current/howtos/subdocument-operations.html): mutate-in and JSON path updates.
- [Couchbase Java SDK — Distributed Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): transaction boundaries and retry semantics.
- [Spring Data Couchbase — Reference](https://docs.spring.io/spring-data/couchbase/reference/): `@Version`, mapping, repositories, template, and optimistic locking.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): `save`, query methods, and API semantics.
- [Couchbase Server — SQL++](https://docs.couchbase.com/server/current/n1ql/n1ql-intro.html): SQL++ and query-path limits relative to KV.

Details such as exact Spring Data exception names, `ReplaceOptions.preserveExpiry(true)`, SDK CAS types, Reactor retry mapping, sub-document CAS options, and HTTP controller adapters depend on version. Snippets are **lab templates requiring compilation and integration testing**, not verified execution logs. This guide does not require creating SQL++ indexes to perform KV CAS, never treats CAS as a counter or timestamp, and never skips business validation just because CAS matched.

## 34. Conclusion

**CAS is a document-level optimistic concurrency mechanism:** the application writes conditionally on the stored version still matching the version read earlier. When two requests edit the same Order concurrently, CAS stops a writer holding a stale snapshot from silently erasing committed updates. On conflict, the proper response is **re-reading fresh state, re-validating authorization and invariants, reapplying only the intended update, and retrying the conditional write within a bounded budget**—or returning `409`/`412` for user resolution.

In **Spring Data Couchbase**, `@Version` integrates optimistic locking into entities and repositories without changing the underlying rules. Reactive `retryWhen` must re-run the entire read–validate–write flow; HTTP `If-Match` must be backed by true write-time CAS; and TTL, durability, GSI consistency, transactions, and idempotency each address separate concerns. A reliable system enforces the protocol across **every write path**, tests races deterministically, classifies infrastructure failures cleanly, and prevents duplicated side effects.

This exercise succeeds not by making "both requests return 200" at any cost, but by producing **evidence that accepted updates are never lost, invalid state transitions are blocked, conflicts are surfaced clearly, and recovery remains safe under retries or infrastructure errors**.
