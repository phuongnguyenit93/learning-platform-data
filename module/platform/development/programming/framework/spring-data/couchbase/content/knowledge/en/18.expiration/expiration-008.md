# Expired Data and When Read Results Reflect the New State

## 1. The Problem: Once a Document Expires, Why Don't All Reads Agree Immediately?

A shopping cart has a 30-minute TTL, a verification code expires in 5 minutes, and a login session is revoked on logout. Each can lead to a "no longer usable" state, yet observation layers do not necessarily see the change at the exact same millisecond:

- A **Key-Value GET** on an expired document typically returns **not found** when the Data service checks expiry.
- **SQL++** uses the Query service and typically relies on asynchronously updated indexes. An index entry disappearing can occur after the document's expiration deadline.
- An **application cache**, HTTP cache, or data copy in another system may still hold results read before the document expired.
- A GET request that begins before the deadline and finishes after the deadline may return content that was valid at processing time; when the user receives the response is not proof the data is still valid when they use it.

The topic of this lesson is **"Expired Data and When Read Results Reflect the New State,"** in the **Expiration** chapter of the **SPRING_DATA_COUCHBASE** module. The module builds the Couchbase access layer with document mapping, repositories, `CouchbaseTemplate`, and SQL++ queries; and covers bucket/scope/collection design, indexes, TTL, CAS, transactions, and reactive API choices for performance, consistency, and operability.

**After this lesson, you will be able to:**

1. Distinguish **logical expiration** time, **KV unreadability** time, and **physical/index cleanup** time.
2. Explain the effects of the expiry pager, direct reads, compaction, and index update mechanisms across server versions.
3. Understand why KV reads and SQL++ queries can have different visibility latencies.
4. Use query scan consistency options without confusing them with a guarantee that "TTL has been swept clean immediately."
5. Handle `DocumentNotFoundException`, timeouts, and race conditions in line with business logic.
6. Design business deadlines for OTPs/sessions/reservations instead of relying solely on TTL as an exact timer.
7. Test expiry, updates, and queries using bounded polling, metadata inspection, and proper instrumentation.

Examples target **Spring Boot 3.x**, **Spring Data Couchbase 5.x**, **Couchbase Java SDK 3.x**, and a collection-capable Couchbase Server. Details on expiry pager schedules, index cleanup timing, and query options must be verified against your **actual version and configuration**. This lesson does not assume a fixed delay across all clusters.

## 2. Lifecycle of a Document with Expiry

Consider a verification code:

~~~text
Bucket: commerce
Scope: checkout
Collection: otp_codes
Key: otp::u-42

JSON content:
{
  "userId": "u-42",
  "failedAttempts": 0,
  "issuedAt": "2026-11-25T10:00:00Z",
  "expiresAt": "2026-11-25T10:05:00Z"
}

Metadata on Couchbase:
  CAS: ...
  expiry: 2026-11-25T10:05:00Z
~~~

The `expiresAt` field in JSON is only business data. **Expiry metadata** is what Couchbase uses for the document expiration mechanism. The two values can be kept consistent in code, but the JSON field **does not automatically set TTL**.

A simple view:

~~~mermaid
flowchart TD
    A["Document written + expiry metadata"] --> B["Before deadline: still valid"]
    B --> C["Time reaches expiry deadline"]
    C --> D["Logical expiration"]
    D --> E["KV access: no longer treated as a valid document"]
    D --> F["Expiry cleanup: background / on-access processing"]
    F --> G["Change notifications to index/replicas per server mechanics"]
    G --> H["Indexes, stats, and storage gradually reflect the change"]
~~~

Key point: **logical expiration does not force all physical bytes, every index, or every application cache to be cleaned at the exact same instant**. This is a matter of visibility ordering across layers, not a single Java programming bug.

## 3. Three "Clocks" That Are Often Confused

| Point | Meaning | What Must Not Be Inferred |
| --- | --- | --- |
| **Expiry deadline** | Time when the document becomes invalid per metadata/server | Data is physically erased everywhere immediately |
| **KV observation time** | When a KV operation checks state and returns a result | All queries/indexes/caches see the same state simultaneously |
| **Index/cleanup visibility time** | When indexes and auxiliary systems reflect the change via updates | Matches the deadline to the exact millisecond |

An illustrative timeline:

~~~text
T0 = 10:00:00  Create document, expiry = 10:05:00
T1 = 10:04:59  KV GET processed by server before deadline → may succeed
T2 = 10:05:00  Expiry deadline reached
T3 = 10:05:01  KV GET after deadline → typically not found
T4 > T2        Physical cleanup / asynchronous index update
T5 >= T4       Related stats, query plans, or caches have synchronized
~~~

T4 and T5 **have no fixed latency** in this example; they depend on load, version, access path, index type, and configuration. T1 illustrates when the server processes the request, not necessarily when the client receives the response.

### 3.1. Fallacy of Inferring from Response Arrival Time

A request can be processed at 10:04:59.9 and reach the client at 10:05:00.1. By the time the user receives the response, the deadline has passed, even though **the read result was determined before expiration**.

If the security policy is "do not allow using the code after 10:05:00," check the deadline at **the point of deciding to accept the code**, rather than relying solely on an earlier read having returned the document.

## 4. Logical Expiration Differs from Physical Deletion

Couchbase uses expiration checks on access and background maintenance processes to handle expired documents. Depending on server version, mechanisms may involve the **expiry pager**, document reads, and cleanup/compaction tasks.

Separate two questions:

- **"The document has expired; should it be returned as valid data?"** This is a **logical expiry** and access-contract question.
- **"Have the old bytes been completely reclaimed from storage, replicas, indexes, and backups?"** This is a **physical collection and lifecycle governance** question.

A `get` throwing `DocumentNotFoundException` after expiry does not prove storage files have shrunk or that all backups lack the data. Conversely, disk usage not having dropped does not prove KV expiry is broken.

### 4.1. Role of the Expiry Pager

The expiry pager is a background mechanism that processes expired items without requiring the application to touch every key. Its exact interval and behavior can vary by version or cluster settings.

Do not hardcode an expectation that "the pager is guaranteed to run at exact minute N" in business logic. TTL is not a cron job firing a callback at the exact deadline; it primarily manages the **valid existence and lifecycle** of documents.

### 4.2. Why Can Cleanup Be Delayed?

There are several technical reasons:

1. An expired document has not been accessed again via KV.
2. Background workers run periodically and depend on server load.
3. Indexes must receive/apply change notifications from the Data service.
4. Compaction and space reclamation run in separate processes.
5. Backups, snapshots, replicas, or downstream caches have their own data lifecycles.

Each reason belongs to a different layer. Never use storage statistics as a substitute for checking whether a document is readable.

## 5. KV GET: The Direct Check for a Single Key

If the document key is known, the Couchbase Java SDK provides KV reads:

~~~java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetResult;

// otpCodes points to commerce.checkout.otp_codes.
GetResult result = otpCodes.get("otp::u-42");

String userId = result.contentAsObject()
        .getString("userId");
~~~

When the document is logically expired at the moment the Data service checks it, the operation generally treats it as a **non-validly-existing** document. The Java SDK may throw `DocumentNotFoundException`.

~~~java
import com.couchbase.client.core.error.DocumentNotFoundException;

try {
    GetResult result = otpCodes.get("otp::u-42");
    process(result.contentAsObject());
} catch (DocumentNotFoundException ex) {
    handleMissingOrExpiredOtp();
}
~~~

**Do not assume not-found always means "expired."** The same error can occur because the key was never created, was intentionally deleted, or the client pointed to the wrong collection. If you must know *why* it vanished, add auditing or business state.

### 5.1. KV GET Needs No Secondary Index

A key lookup via `Collection.get(id)` uses the Data/Key-Value service and does not depend on SQL++ secondary indexes. Thus, when diagnosing TTL for **a document with a known key**, KV GET is the natural starting point.

If SQL++ does not return a document while KV GET succeeds, investigate the query statement, index, scan consistency, bucket/scope/collection, and recent mutations rather than immediately blaming "broken TTL."

### 5.2. Checking Existence with `exists`

The SDK provides a KV existence check:

~~~java
var exists = otpCodes.exists("otp::u-42");

if (!exists.exists()) {
    // May never have existed, been deleted, or expired.
}
~~~

`exists` does not return JSON content and is not a full business-state verification. In particular, `exists` succeeding right before another operation **does not guarantee** the document still exists at the moment of the next mutation.

## 6. Reading Expiry Metadata Before the Document Disappears

Java SDK 3.x provides an option to request expiry metadata on GET:

~~~java
import com.couchbase.client.java.kv.GetOptions;

var result = otpCodes.get(
        "otp::u-42",
        GetOptions.getOptions().withExpiry(true)
);

result.expiryTime().ifPresent(deadline ->
        System.out.println("Expiry deadline: " + deadline)
);
~~~

Purpose: verify the **effective expiry timestamp attached to the document by the server**. `expiryTime()` in supporting SDK versions returns an optional value; check the exact Javadoc to understand when there is no expiry or metadata is not returned.

**Limitation:** once the document has expired and KV GET returns not-found, you typically **cannot read that document's metadata via a normal GET**. Therefore, in integration tests asserting deadlines, read metadata immediately **after the mutation** and **before expiration**.

### 6.1. Expiry Metadata Can Be Altered by Other Mutations

Reading expiry at 10:02 does not guarantee that value still holds at 10:04 if another request executes:

- `touch(id, Duration.ofMinutes(30))`.
- `getAndTouch(id, ...)`.
- `replace` with a new expiry.
- `upsert` resetting TTL.
- A `repository.save` path applying mapper metadata per version semantics.

To enforce a non-extending deadline on OTPs, code must control **all write paths**, not just read metadata once.

## 7. SQL++ and KV Do Not Share the Same Observation Path

SQL++ goes through the **Query service**, typically using a **Global Secondary Index (GSI)** or appropriate index types to locate documents to read. Indexes can be updated asynchronously when the Data service modifies document state.

Diagram:

~~~mermaid
flowchart TD
    A["Client"] --> B{"Read type?"}
    B -- "KV get(id)" --> C["Data Service / KV lookup"]
    B -- "SQL++ SELECT" --> D["Query Service"]
    D --> E["Index Service / index entries"]
    E --> F["May fetch content from Data Service"]
    C --> G["KV result at read time"]
    F --> H["Query result per scan + fetch + consistency"]
~~~

With some query plans, the index may already reflect all changes; with others, stale entries may linger or a document fetch may be required to confirm. **Do not claim every query always returns expired rows or every query removes rows instantaneously and uniformly**: real behavior depends on the query plan, index state, execution path, and server version.

What is certain for design is that **SQL++ indexes are not a millisecond-accurate TTL clock**. If business logic must verify usage rights for a key at a decision point, prefer checking state/deadline along a clearly defined path instead of treating a standalone query result as absolute proof.

### 7.1. SQL++ Query Example

~~~sql
SELECT META(s).id AS documentId, s.userId
FROM `commerce`.`checkout`.`sessions` AS s
WHERE s.userId = "u-42";
~~~

This statement requires an appropriate index to execute efficiently. An index is not a listener that fires automatically the instant a TTL expires.

A SQL++ SELECT does not auto-refresh expiry like `getAndTouch`. If an application sees a session "missing" in a query yet "present" when reading from another cache, examine the access path and observation timestamp.

## 8. Scan Consistency: Addresses Mutation-Driven Index Lag, Not the TTL Clock

The Couchbase Java SDK lets you control the **scan consistency** of SQL++ queries. Common options include:

- **`NOT_BOUNDED`:** prioritizes latency/throughput; does not wait for the index to catch up to a specific set of mutations.
- **`REQUEST_PLUS`:** requires the index scan to reach consistency with mutations determined at query start time, per the Query service contract.
- **`AT_PLUS` or mutation-token consistency:** requires the index to observe at least a specific set of mutations, via the corresponding APIs.

**Crucial point:** a TTL deadline passing simply because wall-clock time advances **is not the same** as a client emitting a mutation token. `REQUEST_PLUS` addresses index lag for existing mutations, but **does not promise to run the expiry pager immediately or force all cleanup paths to finish right at the deadline**.

### 8.1. `REQUEST_PLUS` Query Example

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryScanConsistency;

var result = cluster.query(
        "SELECT META(s).id AS id, s.userId " +
        "FROM `commerce`.`checkout`.`sessions` AS s " +
        "WHERE s.userId = $userId",
        QueryOptions.queryOptions()
                .parameters(JsonObject.create().put("userId", "u-42"))
                .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
);
~~~

With `REQUEST_PLUS`, the query may wait for the index, increasing latency. It can be helpful for *read-after-write* in suitable flows, yet it is not a way to "force the Query Service to synthesize an expiry event at a timestamp."

### 8.2. Consistency Selection Table

| Practical Problem | Option to Evaluate |
| --- | --- |
| Just wrote a document, query must see the new mutation | `REQUEST_PLUS` or token-based consistency |
| Need to read one key right after writing | KV GET by key, no GSI needed |
| Document just hit TTL deadline | KV/metadata and business deadline check; do not expect consistency to sweep expiry |
| Query uses a rebuilding index | Check index state, query plan, and deadline/timeout |
| Report can tolerate staleness | `NOT_BOUNDED` may fit per SLA |
| Must guarantee business decision right at commit | CAS/transaction and deadline check; query consistency alone is insufficient |

In applications with strict consistency needs, base choices on real query plans and tests against your server version and simulated data, not enum names alone.

## 9. Indexes Can Lag, What Does That Mean for Users?

An index may temporarily hold information about a recently expired key. That alone does not prove a query emitted an expired row: the Query service may perform an extra fetch/validation step depending on the plan.

Therefore, separate at least three observations:

1. **Index membership:** whether the key is still in the index structure or has been removed.
2. **Query output:** whether the SQL++ statement returns a row to the client.
3. **KV output:** whether a current `get(id)` returns the document.

These are three distinct measurements. A fully index-covered query (*covered query*) has a different execution path from a query that fetches document content; when explaining discrepancies, inspect `EXPLAIN` and operational details for your server version.

### 9.1. Do Not Treat `COUNT(*)` as a Real-Time Expired Counter

~~~sql
SELECT COUNT(*) AS sessionCount
FROM `commerce`.`checkout`.`sessions`;
~~~

A COUNT value from a query reflects query/index state and consistency; it is not an instantaneous count independent of cleanup, index lag, and query execution.

If you display this metric on a dashboard, define acceptable latency and refresh intervals. Never use it as a security invariant ("exactly N valid sessions remain") without detailed verification.

## 10. A Pre-Expiry Read Can Become Stale Moments Later

Suppose:

~~~text
10:04:59.500  GET session succeeds
10:05:00.000  Session expires
10:05:00.300  Request begins sensitive action using the just-read data
~~~

If business rules require "must still be valid at confirmation time," an earlier successful GET **does not guarantee** the session is still valid at 10:05:00.300.

This is a form of **time-of-check/time-of-use (TOCTOU)**. It cannot be solved merely by retrying GET or increasing `kvTimeout`.

### 10.1. Checking Business Deadlines

You can store `issuedAt` and `expiresAt` in business content while also setting expiry metadata for data cleanup:

~~~json
{
  "sessionId": "session::u-42",
  "issuedAt": "2026-11-25T09:00:00Z",
  "expiresAt": "2026-11-25T17:00:00Z",
  "revoked": false
}
~~~

At the **point of use**, the service checks `expiresAt` and `revoked` against a reliable clock. Couchbase expiry ensures the document becomes invalid under server policy, while the business deadline serves as an extra guard for sensitive operations.

When consistency under concurrent updates is needed, combine CAS/transactions or appropriate business mechanisms so a request does not act on stale modified data.

## 11. Spring Data Repositories: Which Read API Is Actually Called?

Example entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;

@Document(expiry = 300) // 300 seconds per supported version mapping
public class OtpDocument {

    @Id
    private String id;

    private String userId;
    private int failedAttempts;

    protected OtpDocument() {
    }

    public OtpDocument(String id, String userId, int failedAttempts) {
        this.id = id;
        this.userId = userId;
        this.failedAttempts = failedAttempts;
    }

    public String getId() { return id; }
    public String getUserId() { return userId; }
    public int getFailedAttempts() { return failedAttempts; }
}
~~~

Repository:

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OtpRepository
        extends CouchbaseRepository<OtpDocument, String> {
}
~~~

When calling `repository.findById(id)`, Spring Data Couchbase can typically use the **Key-Value** path to read by document key. For a derived query such as `findByUserId(...)`, Spring Data can use **SQL++** and an appropriate index.

Thus, two methods on the same repository may not take **the same read mechanism**, especially when comparing an exact-key lookup with a query predicate.

**Do not treat `@Document(expiry = 300)` as proof that every query sees the exact same result at second 300.** The annotation describes lifetime when the mapper writes; read results still depend on execution timing and the serving layers.

### 11.1. `findById` and Derived Queries

Example:

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.Query;

public interface OtpSearchRepository
        extends CouchbaseRepository<OtpDocument, String> {

    List<OtpDocument> findByUserId(String userId);
}
~~~

Derived method execution and field naming depend on mapping/repository versions. SQL++ paths require suitable indexes; if a query fails to find a document, check keyspace, indexes, and consistency first before blaming TTL.

### 11.2. `CouchbaseTemplate`

`CouchbaseTemplate` provides entity operations and query APIs depending on version. A template call reading an entity by ID and a template call running SQL++ must not be assumed to share identical cost, consistency, or visibility schedules.

When a service requires **a known document identity**, prefer the KV path where appropriate. When searching multiple documents by predicates, SQL++ is the right tool, provided you understand index requirements and latency.

## 12. Expired Documents Can Be Written Anew: The "Resurrection" Phenomenon

A logic mistake after GET returns not-found:

~~~java
// Inappropriate example for an expired OTP:
try {
    otpCodes.get(otpId);
} catch (DocumentNotFoundException ex) {
    otpCodes.upsert(otpId, oldOtpContent);
}
~~~

`upsert` can create a new document when the key no longer validly exists. If this is an expired OTP, that behavior **reissues the old code outside the authentication flow**.

For sessions/OTPs/reservations:

1. When a read finds nothing, classify as "missing/expired" per policy.
2. Never recreate the exact same data just to handle an error.
3. If a new one must be issued, run a new issuance workflow with authorization and identity/idempotency.
4. When concurrent writers exist, use CAS or transactions per consistency needs.
5. On mutation timeouts, do not assume the server did not write.

### 12.1. Replace Differs from Upsert

`replace(id, json, ...)` requires the document to exist; once expired, it typically does not create a new one. `upsert(id, json, ...)` can create a new one.

Operation choice is part of semantics: "edit a live code" differs from "create a new code." Expiry only invalidates data; it does not protect the application from a buggy `upsert` flow.

## 13. GET-AND-TOUCH Can Change the Expiration Clock Itself

`getAndTouch` is a read command **that mutates expiry**:

~~~java
import java.time.Duration;

var result = carts.getAndTouch(
        "cart::u-42",
        Duration.ofMinutes(30)
);
~~~

When the operation succeeds, the document is read and its expiry metadata is reset. Therefore, if later queries still see the cart "living longer," check whether a code path is extending it.

Comparison:

| Read Operation | Can Change Expiry? |
| --- | --- |
| SDK `get(id)` | No by default |
| SDK `exists(id)` | Not an extension API |
| `getAndTouch(id, Duration)` | **Yes** |
| Plain SQL++ SELECT | Does not auto-extend |
| Standard repository finder | Does not call TOUCH by default |
| Custom cache getter | May extend its own cache TTL, not Couchbase document TTL |

Avoid `getAndTouch` for OTPs or fixed-lifetime tokens. If a session has a hard deadline, validate it before renewing per policy rather than blindly passing a relative `Duration`.

## 14. Data Read from an Application Cache Is Not a Couchbase Read

Outside Couchbase, a system may have:

- Spring `@Cacheable` with Caffeine or Redis.
- Gateway/API caches.
- HTTP caching via Cache-Control/ETag.
- Frontend or CDN caches.
- Data replicas in a search service or analytics pipeline.

A cache hit can return data read **before** expiration without contacting Couchbase on the current request.

~~~mermaid
flowchart TD
    A["HTTP request"] --> B{"Application cache hit?"}
    B -- "Yes" --> C["Return cached value"]
    B -- "No" --> D["Spring Data / SDK"]
    D --> E["Couchbase KV / Query"]
    E --> F["Result per server observation"]
    F --> G["May store in cache with separate TTL"]
~~~

**Do not equate a cache TTL with Couchbase expiry metadata.** If Couchbase TTL = 5 minutes while cache TTL = 30 minutes, a client can see the document via the cache even after the key in Couchbase has expired. That is a cache policy bug, not proof the Data service ignored expiry.

### 14.1. Caches Must Have Appropriate Independent Deadlines

For sensitive or fixed-expiry data:

1. Store the deadline when caching the value.
2. Never return a cache hit if the deadline has passed.
3. Set the cache TTL **not to exceed** the remaining valid lifetime per policy.
4. Invalidate on logout/revoke or related mutations.
5. For critical decisions, check state at commit time rather than relying solely on an old cache hit.

When multiple caches exist, establish a unified ownership diagram and invalidation policy.

## 15. Replica Reads and Change Propagation

In a Couchbase cluster, data can be replicated across nodes. Depending on the API path and read-preference configuration, some reads may involve replicas. When a replica receives a mutation and when the server processes expiry may not align instantaneously.

Do not promise that **a read from any node via any mechanism** sees the exact same state at a millisecond right next to the deadline. Especially when using replica-read APIs or failover mechanisms, inspect the contract of your read path and test it.

### 15.1. When Should Replica Reads Be Used?

Using replica-read APIs is a trade-off between availability/latency and consistency semantics. For sessions/OTPs needing strong validity checks, do not switch to replica reads just for speed or load shedding without evaluating stale-state risks.

Results from replicas, caches, or indexes may require **additional validation** before sensitive actions.

## 16. Read Failing Due to Timeout Differs from Document Expiration

A GET operation can fail for multiple reasons:

| Signal | Safe Conclusion |
| --- | --- |
| `DocumentNotFoundException` | Key does not validly exist at operation time; may be expired, removed, or never existed |
| `TimeoutException` | No response within operation deadline; cannot conclude whether key is live or expired |
| `AmbiguousTimeoutException` on mutation | Mutation may or may not have been applied by the server |
| Authentication/authorization error | Missing permissions or invalid credentials; not TTL |
| SQL++ index error | Query/Index problem; does not prove document expired |
| CAS mismatch on replace | Document changed since read version; not a simple expiry error |
| Scope/collection does not exist | Wrong keyspace or provisioning; not TTL |

Do not catch every exception and return "session expired." That hides outages and corrupts business metrics.

Handling example:

~~~java
import com.couchbase.client.core.error.DocumentNotFoundException;
import com.couchbase.client.core.error.TimeoutException;

try {
    var document = sessions.get(sessionKey);
    return validateBusinessDeadline(document.contentAsObject());
} catch (DocumentNotFoundException ex) {
    return SessionStatus.NOT_FOUND_OR_EXPIRED;
} catch (TimeoutException ex) {
    // Mark infrastructure error / bounded retry depending on use case.
    throw ex;
}
~~~

This snippet is illustrative and assumes application-defined `SessionStatus` and `validateBusinessDeadline`; it is **not** standalone runnable Java code.

## 17. CAS and Races Between Read Time and Write Time

Couchbase CAS (Compare-And-Swap) provides optimistic concurrency control. A request can read a valid document, after which the document is modified or expires before the request writes its update.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant CB as Couchbase KV
    A->>CB: 10:04:59 GET OTP + CAS c1
    CB-->>A: JSON + CAS c1
    B->>CB: 10:04:59 UPDATE/TOUCH
    CB-->>B: New CAS
    A->>CB: 10:05:01 REPLACE with CAS c1
    alt Document expired
      CB-->>A: Not found
    else Document exists yet CAS changed
      CB-->>A: CAS mismatch
    end
~~~

- **Not-found**: the document no longer validly exists or was deleted.
- **CAS mismatch**: document version differs from what A read.
- **Expiry**: document lifetime deadline, independent of CAS.
- **Transaction timeout**: transaction execution limit, not document expiry.

Do not handle every error with a new `upsert` if business logic forbids resurrecting data.

### 17.1. Using `@Version` in Spring Data

Spring Data Couchbase can use `@Version` to support optimistic locking on entities. This helps prevent lost updates when repositories/templates go through the right pipeline. It **does not guarantee the document stays valid until the next step**, and does not replace business deadline checks.

## 18. Transactions, TTL, and Decision Time

A transaction may read a document while valid yet spend time computing before committing. If business rules require "reservation has not expired at confirmation time," check the deadline **at the decision point** and guard the operation with an appropriate consistency mechanism.

TTL is not a timer that automatically aborts transactions the instant the clock hits the deadline. Expired/missing documents can lead to conflicts or transaction failures depending on the API and execution timing; handle them explicitly.

### 18.1. Reservation Confirmation Pattern

Business logic should express:

1. Read the reservation from the exact keyspace.
2. Check `expiresAt`, `status`, and ownership.
3. Check the deadline against a consistently used clock.
4. Update status via CAS/transaction as designed.
5. If the deadline has passed or the key is invalid, return "expired" instead of creating a new reservation.
6. Reconcile outcomes on timeouts/ambiguous mutations.

Exact mechanics depend on required consistency and server/SDK transaction support. Never treat a SQL++ query returning a row as a safe reservation lock.

## 19. Reactive Publishers and Subscription Time

Spring Data Couchbase provides `ReactiveCouchbaseRepository` and `ReactiveCouchbaseTemplate`; the Java SDK provides a reactive API. Even with reactive APIs, expiration rules are still enforced by the server.

Reactive KV example:

~~~java
import com.couchbase.client.core.error.DocumentNotFoundException;
import com.couchbase.client.java.json.JsonObject;
import reactor.core.publisher.Mono;

Mono<JsonObject> document =
        otpCodes.reactive()
                .get("otp::u-42")
                .map(result -> result.contentAsObject())
                .onErrorResume(
                        DocumentNotFoundException.class,
                        ignored -> Mono.empty()
                );
~~~

Points to note:

- Publishers typically execute only upon subscription; the time of **creating the `Mono`** is not necessarily the read time.
- A second subscription may access the document after TTL and observe a different result from the first.
- `Mono.cache(...)` can retain signals/values at the Reactor layer; subsequent subscribers will not necessarily trigger a new KV GET.
- `Mono.timeout(Duration.ofSeconds(2))` is a pipeline timeout, **not a document TTL**.
- Cancellation does not guarantee the server has not executed an already-sent operation.

Do not swallow every error into `Mono.empty()`. Map only **not-found** to "absent" if that is the business contract; timeouts, RBAC errors, and outages must be classified separately.

### 19.1. Two Subscriptions Can Yield Different Results

~~~text
10:04:59  Subscriber A GET → valid document
10:05:01  Subscriber B GET → key expired, empty/not-found
~~~

There is no contradiction when two subscriptions actually trigger two reads at two different times. If using a cache operator, remember B might receive the old cached value from the publisher cache instead of hitting the server.

## 20. Read Timing and Clock Issues

Expiry is handled by Couchbase using time metadata; clients typically send `Duration` or `Instant` via the SDK. Application calculations can use `Clock`.

### 20.1. Do Not Compare Time to the Exact Nanosecond

TTL may be represented in seconds in the protocol/metadata; combined with network round trips and scheduling, tests asserting deadlines to the nanosecond will generally be flaky.

Test with:

- TTL long enough to provide a pre-expiry read window.
- Appropriate tolerances for metadata timestamps.
- Deadline-bounded polling after the expiry mark.
- Unique keys and a controlled test collection.
- Synchronized client/server clocks.

### 20.2. Clock Skew and Business Deadlines

For an OTP with an absolute deadline, a service might compute `issuedAt.plus(Duration.ofMinutes(5))`. If the application clock is skewed, the sent deadline could lie in the past or unexpectedly far in the future.

Use clock synchronization across cluster/app hosts and an injected `Clock` in Java so logic is unit-testable. Never let each service use arbitrary local timezones and compare them against a UTC timestamp.

## 21. Testing TTL: Three Checks Instead of One Sleep

A solid integration test must prove three separate things:

1. The mutation sets the **expected expiry metadata**.
2. A KV read **before the deadline** sees a valid document.
3. A KV read **after the deadline** eventually returns nonexistent within a reasonable wait window.

When SQL++ indexes need testing, keep that as a **separate** test suite rather than mixing results with KV TTL.

### 21.1. Creating a Short-TTL Test Document

~~~java
import java.time.Duration;
import java.util.UUID;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.UpsertOptions;

String key = "expiry-read-it::" + UUID.randomUUID();

testCollection.upsert(
        key,
        JsonObject.create().put("type", "ttl-test"),
        UpsertOptions.upsertOptions()
                .expiry(Duration.ofSeconds(5))
);
~~~

Immediately after the mutation, read `withExpiry(true)` to record the actual deadline, then read content. Use a test collection with a known `maxTTL`; if `maxTTL` is 2 seconds, a test expecting a 5-second TTL will fail.

### 21.2. Bounded Polling

Example using Awaitility and JUnit (additional test dependencies in project):

~~~java
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;

await()
        .atMost(Duration.ofSeconds(15))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() -> {
            var exists = testCollection.exists(key);
            assertThat(exists.exists()).isFalse();
        });
~~~

The check relies on **KV results** after TTL, not disk usage. Fifteen seconds is an example and should be tuned to the test environment. If tests are overloaded or clocks skew, diagnose the cause rather than raising sleep durations indefinitely.

### 21.3. Must Verify the Pre-Expiry Condition

If a test only asserts not-found after 5 seconds, the document might never have been written successfully or the keyspace could be wrong. Therefore, verify:

~~~java
var initial = testCollection.get(key);
assertThat(initial.contentAsObject().getString("type"))
        .isEqualTo("ttl-test");
~~~

Combining expiry metadata readback distinguishes "written and subsequently expired" from "write/keyspace failure."

## 22. Testing Query Consistency Separately from Expiry

To understand the lag between KV and SQL++:

1. Write a document with an appropriate TTL using a unique key.
2. Ensure the required index exists and the query plan is known.
3. Query with `NOT_BOUNDED` or default settings and record results.
4. Query with `REQUEST_PLUS` per the API and record results and latency.
5. Once expiry passes, read KV to confirm logical state.
6. Repeat the query within a time bound and observe when results change.
7. Note whether the query is index-covered or needs a fetch; do not lump all query plans together.
8. Do not treat this test as a guarantee that `REQUEST_PLUS` triggers expiration cleanup itself.

**What needs proving is not "SQL++ always lags by X seconds."** Rather, **visibility timing across Data/Index/Query depends on mechanisms and load**, and applications must choose an appropriate contract.

### 22.1. Sample Observation Table

| Moment | KV GET | SQL++ SELECT | What to Investigate |
| --- | --- | --- | --- |
| Right after insert | Present | Present or not depending on index consistency | Read-after-write / index lag |
| Before expiry | Present | Typically expected if query/index caught up | Keyspace / query plan |
| Right after expiry | Not-found typically expected | Do not assume a single instantaneous behavior | Expiry handling, index/fetch path |
| After cleanup/index catches up | Not-found | No valid row per contract | Check index and server state |
| App cache still returns document | Not directly from KV | Not directly from SQL++ | Dedicated cache TTL / invalidation |

This table is a **test scenario**, not measurements from a specific cluster.

## 23. Do Not Extrapolate from `DELETE` or `REMOVE` to TTL Without Testing

A `remove(key)` API issues an explicitly requested delete mutation; when it is written, replicated, and indexed has its own semantics. A document reaching expiry via elapsed time can be processed by background expiration or on access.

Therefore:

- Do not use index update latency after `remove` as an exact measurement of TTL cleanup time.
- Do not treat `remove` succeeding as proof that expired data was erased from backups.
- Do not treat `expiry = 0` as a delete command.
- Do not assume `@Document(expiry)` automatically runs a Java callback upon expiration.

If you need a job at an exact deadline (sending notifications, releasing resources, canceling orders), design a **dedicated scheduler/event processor**, using TTL as an extra safety/cleanup layer.

## 24. Reads and Transactions in a Distributed Environment

If two services observe a document together:

~~~text
Service A: reads at T-50ms  → still present
Service B: reads at T+50ms  → gone
~~~

Two different responses can both be correct for their **processing timestamps**. Do not try to turn TTL into a "global clock" guaranteeing every client sees identical state right on the boundary.

If business logic needs a single decision point:

- Move deadline checking and state transition into the same processing flow.
- Use CAS/transactions/locking matching Couchbase semantics and needed consistency.
- Guard against unconditional upserts resurrecting expired data.
- Use idempotency keys and store outcomes on retries.
- Consider logs/audits if distinguishing expiration from intentional deletion matters.

Do not interleave Query service and KV calls as if they always form an isolated global snapshot across the entire request.

## 25. Handling Bucket/Collection `maxTTL`

Even if the client passes `Duration.ofMinutes(30)`, the server may have a 10-minute `maxTTL` on the collection, causing the document to expire sooner than the application intended.

~~~mermaid
flowchart LR
    A["Client expiry = 30m"] --> B["Couchbase Server"]
    C["Collection/bucket maxTTL"] --> B
    B --> D["Actual expiry metadata"]
    D --> E["KV reads before/after deadline"]
~~~

Therefore, when a document disappears **sooner** than expected, check:

1. Actual bucket, scope, and collection.
2. `maxTTL` on bucket/collection and inheritance rules per server version.
3. Whether the latest mutation passed `expiry(Duration)`, `expiry(Instant)`, or `preserveExpiry`.
4. Whether any `touch`/`getAndTouch` call refreshed or shortened the deadline.
5. Actual expiry metadata read before the document expired.
6. Whether any `remove` or other cleanup job ran.

Never increase KV timeout to fix an expiry issue. Timeout only adjusts operation wait time; it does not extend document lifetime.

## 26. Observability: Measure the Right Layer

Operational signals should be split by layer:

| Layer | What to Monitor | What Cannot Be Inferred from These Metrics Alone |
| --- | --- | --- |
| Data/KV | Not-found, latency, timeouts, mutation errors | Reason why every key vanished |
| Expiration | Relevant server expired-item counters/metrics | Exact time of physical deletion from all backups |
| Index/Query | Index state, scan latency, query errors | Whether KV doc is live/expired at each millisecond |
| App cache | Hit/miss, TTL, invalidations | Real Couchbase expiry metadata |
| Business | OTP used/expired, session revoked, reservation deadline | Physical storage metrics |
| Concurrency | CAS conflicts, transaction retries | Authority to extend TTL |

Set dashboards/alerts for **abnormal document-not-found rates**, especially after changing `maxTTL`, deploying new releases, or refactoring from repositories to the SDK.

### 26.1. Do Not Log Sensitive Data

Never log raw OTPs, tokens, credentials, session secrets, or JSON containing personal data just to debug TTL issues. Log keyspace info, operation type, safe/rounded deadlines, error status, and correlation IDs compliant with security policies.

## 27. Diagnostic Table for Visibility Discrepancies

| Symptom | Cause to Investigate | Handling |
| --- | --- | --- |
| GET returns not-found on time yet disk hasn't dropped | Logical expiry differs from physical cleanup | Check server metrics/pager/compaction |
| Query doesn't reflect just-written change | Index lag / scan consistency | Check `REQUEST_PLUS` or mutation-token consistency |
| Query result differs from KV near expiry | Different index/fetch path and observation timing | Check plan, server version, metadata, and timeline |
| Spring `findById` differs from derived query | KV by ID vs. SQL++ via index | Check execution path |
| Cache still returns expired session | Separate cache TTL/invalidation | Cap cache TTL and validate deadline |
| OTP accepted after deadline | Check-then-use or mutation extension | Check deadline at decision point, preserve expiry |
| Pre-expiry GET succeeds, post-expiry REPLACE fails | Race with expiry | Handle not-found; do not auto-upsert |
| Only replica path returns stale info | Different replica/consistency mechanics | Check read-preference contract |
| GET timeout misreported as expired | Misclassified error | Distinguish timeout from not-found |
| Document vanishes sooner than app TTL | Shorter `maxTTL` or shortened expiry | Read policy and metadata |
| Document lives longer than expected | TOUCH/GET-AND-TOUCH or update reset TTL | Inspect mutation paths |
| `expiryTime()` unreadable after deadline | Document no longer readable via KV | Read metadata right after write before expiry |
| SQL++ COUNT changes at unexpected times | Async index/cleanup | Define lag SLA, avoid using as a clock |
| TTL test is flaky | Boundary assertions, clock/rounding, keyspace | Deadline polling, tolerances, isolated keys |

### 27.1. Decision Tree

~~~mermaid
flowchart TD
    A["Read result differs from expectation"] --> B{"What is the read source?"}
    B -- "Application cache" --> C["Check cache TTL/invalidation"]
    B -- "KV GET" --> D["Check keyspace, metadata, deadline"]
    B -- "SQL++" --> E["Check index, plan, scan consistency"]
    C --> F{"Does doc have a business hard deadline?"}
    D --> F
    E --> F
    F -- "Yes" --> G["Validate deadline at decision point"]
    F -- "No" --> H["Compare mutation timeline with expiry"]
    G --> I["Separate not-found, timeout, CAS conflict"]
    H --> I
    I --> J["Re-test and observe layer by layer"]
~~~

## 28. Scenario Exercise: OTP, Sessions, and Dashboard

A `checkout-service` uses:

~~~text
commerce.checkout.otp_codes
commerce.checkout.sessions
commerce.checkout.carts
~~~

Requirements:

- OTP lives 5 minutes from issuance, not extended on wrong entries.
- Session idle TTL is 20 minutes, hard lifetime 8 hours.
- Cart has a 30-minute TTL from the latest edit.
- Operations dashboard uses SQL++ to count sessions.
- A Caffeine cache layer caches sessions for 30 minutes.
- Server collection `sessions` has a 10-minute `maxTTL`.
- Some screens read via repository finders, others via SDK `getAndTouch`.

**Questions:**

1. Why can an OTP GET right before the deadline and a GET right after the deadline return different results?
2. Does a KV GET not-found prove the OTP was physically erased from backups?
3. Why can the SQL++ dashboard reflect a different state from KV at certain moments?
4. Does `REQUEST_PLUS` force the expiry pager to scan immediately?
5. How can a 30-minute Caffeine cache let a client see a session after KV has expired?
6. If the hard lifetime is 8 hours, why is `getAndTouch(id, 20m)` on every request insufficient to comply?
7. If collection `maxTTL` is only 10 minutes, where must the 20-minute session expectation be reconciled?
8. Are `findById` and a derived query guaranteed to use the same read path?
9. Why can a mutation after a successful GET return not-found once the document expires?
10. Design separate integration tests for KV expiry and Query index visibility without mixing the two measurements.

**Guided Answers:**

- KV reads are evaluated at server processing time; pre-deadline reads can differ from post-deadline reads.
- Logical expiry does not prove instant physical purge.
- Query/index has update lag and its own execution plan; `REQUEST_PLUS` addresses mutation-driven index lag, not triggering the expiry pager.
- Cache TTL must align with real deadlines and use invalidation.
- Sliding sessions must still enforce hard deadlines.
- Server `maxTTL` can shorten client TTL.
- Integration tests should read metadata after writes, check KV before/after deadlines, and test queries with separate scan consistency and query plans.

## 29. Pre-Production Checklist

- [ ] Distinguished logical expiry deadline, KV visibility, and cleanup/index visibility.
- [ ] Did not treat not-found as sole proof a document "expired" rather than being deleted or never existing.
- [ ] Did not infer from disk usage that TTL is broken.
- [ ] Did not rely on SQL++ COUNT or index entries as a second-accurate expiration clock.
- [ ] Understood `findById` uses KV while derived queries may use SQL++/indexes.
- [ ] Used `REQUEST_PLUS` for appropriate read-after-write, not as a TTL cleanup trigger.
- [ ] Considered whether query plans fetch content or use covered indexes.
- [ ] Application/HTTP caches have independent TTLs and invalidation not exceeding business deadlines.
- [ ] Distinguished reads from primary KV, replicas, and caches.
- [ ] For OTPs/sessions/reservations, validated deadlines at critical decision points.
- [ ] Did not unconditionally upsert to resurrect expired documents.
- [ ] Used CAS, `@Version`, and transactions for concurrency control, not as TTL substitutes.
- [ ] Did not confuse KV/Query timeouts with document expiry.
- [ ] Verified `maxTTL` on the exact bucket/collection.
- [ ] Read expiry metadata immediately after mutations when proving applied deadlines.
- [ ] Tests use isolated keys, deadline-bounded polling, and suitable clock tolerances.
- [ ] Tested KV and Query/indexes separately without enforcing SLAs the server does not promise.
- [ ] Monitored not-found, index lag, mutation timeouts, and stale cache reads by layer.
- [ ] Did not treat TTL as a guarantee data was physically erased from all replicas/backups.
- [ ] Operational docs clearly record observation timing and retention policies.

## 30. Summary

**A document expiring logically** does not mean every index, cache, statistic, and storage byte updates at the exact same millisecond. For a known key, **KV GET** is the direct way to check whether a document is still valid at read time; SQL++ uses Query/Index services with different scan consistency requirements, and application caches have their own lifecycles.

`REQUEST_PLUS` and consistency levels help manage how indexes keep up with mutations; **they do not turn the TTL clock into an instantaneous deletion event across all layers**. Read results also depend on server processing time, races with mutations, replica reads, and cache state.

In Spring Data Couchbase, properly combining repositories, `CouchbaseTemplate`, the SDK, SQL++, CAS, transactions, and reactive APIs requires separating **Couchbase's expiry mechanism** from **business deadlines checked at the point of use**. With metadata tests, pre/post-deadline KV checks, separate query plans, and layer-by-layer observability, applications avoid both bad decisions from stale data and wrong conclusions about expired document cleanup.
