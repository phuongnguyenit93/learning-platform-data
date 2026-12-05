# Touch and Get-and-Touch When Operating via the SDK

## 1. Purpose and Use Cases

In **Spring Data Couchbase**, a document can carry **expiry metadata** specifying when it becomes invalid. Not only content-writing operations change expiry: the Couchbase Java SDK also provides `touch` and `getAndTouch` to **reset the lifetime without modifying JSON**.

This is very useful for data with a *sliding TTL*, such as a shopping cart remaining valid for 30 minutes after a valid interaction. However, for OTP codes, password reset tokens, or reservations with fixed deadlines, a read must not automatically extend the lifetime. Picking `getAndTouch` instead of `get` by mistake can alter business semantics and widen the validity window of sensitive data.

This lesson belongs to the **Expiration** chapter of the **SPRING_DATA_COUCHBASE** module. In this module, the data layer is built with document mapping, repositories, `CouchbaseTemplate`, and SQL++; you also learn bucket/scope/collection design, indexes, TTL, CAS, transactions, and reactive APIs. TOUCH and GET-AND-TOUCH sit right at the boundary between **reading**, **writing metadata**, and **managing consistency**.

After this lesson, you will be able to:

1. Distinguish `get`, `touch`, `getAndTouch`, and `get` followed by `touch`.
2. Call blocking/reactive APIs with `Duration` in the right units and keyspace.
3. Decide when to refresh TTL and when to preserve the old expiry or absolute deadline.
4. Understand the atomicity limits of get-and-touch, especially when content must be inspected before extending.
5. Handle document-not-found, CAS conflicts, and ambiguous mutation timeouts.
6. Reconcile SDK behavior with Spring Data mapping, server `maxTTL`, and performance requirements.
7. Verify expiry metadata and write tests to prevent unintended extensions.

Examples use a compatible Spring Boot 3.x, Spring Data Couchbase 5.x, and Couchbase Java SDK 3.x architecture. Extended options and detailed semantics must be checked against your active SDK/Server version.

## 2. Expiry Is Metadata, Not a JSON Field

An example document:

~~~text
Cluster: commerce
Bucket: commerce
Scope: checkout
Collection: carts
Key: cart::u-42

JSON: { "userId": "u-42", "itemCount": 2 }

Metadata:
  CAS: ...
  expiry: expiration timestamp
~~~

Even if JSON contains an `expiresAt` field, Couchbase **does not automatically turn that field into expiry metadata**. You need an intentional SDK operation or Spring Data mapping to set real expiry.

Couchbase treats an expired document as no longer validly existing for KV reads, even if physical storage has not been completely reclaimed at that exact moment. That is the difference between **logical expiry** and **physical cleanup**.

### 2.1. Duration and Instant

- `Duration.ofMinutes(30)` describes a relative time span.
- `Instant.parse("2026-12-01T00:00:00Z")` describes an absolute point in time.
- `touch(key, Duration)` resets expiry according to the operation's duration.
- `getAndTouch(key, Duration)` reads the document while resetting expiry to that duration.
- `preserveExpiry(true)` on supported mutations expresses the intent to keep the **existing deadline**, unlike TOUCH.

If you want a fixed deadline, do not automatically apply a fresh relative TTL on every access.

## 3. SDK Operation Comparison Table

| API | Returns JSON? | Modifies JSON? | Changes Expiry? | Use Case |
| --- | --- | --- | --- | --- |
| `get(id)` | Yes | No | No by default | Read with no side effects |
| `touch(id, ttl)` | No | No | **Yes** | Extend or shorten metadata deadline |
| `getAndTouch(id, ttl)` | Yes | No | **Yes** | Read and refresh deadline in one operation |
| `get(id)` then `touch(id, ttl)` | Yes | No | Yes on the touch step | Inspect content before deciding to extend |
| `replace(id, content, options)` | Not directly | Yes | Depends on options | Write content and conditional expiry |
| `upsert(id, content, options)` | Not directly | Yes | Depends on options | Create or replace document |
| `getAndLock(id, ...)` | Yes | No | Not meant to extend TTL | Temporary lock; different purpose |

These commands operate by **document key** and do not require a SQL++ secondary index to locate the key. `touch`/`getAndTouch` are not inserts or upserts; if the document has expired or does not exist, they do not recreate it.

**Choose `get` when you only need to read.** An expiry-mutating operation must never be hidden behind a method name that sounds purely read-only.

## 4. Timeline: How Does a TOUCH Change the Deadline?

Suppose a cart is created at 10:00 with a 30-minute TTL:

~~~text
10:00  Cart written; initial deadline 10:30
10:10  User edits cart, service calls TOUCH 30 min
10:20  Normal GET cart
10:30  Initial deadline passes
10:40  New deadline after TOUCH
~~~

~~~mermaid
sequenceDiagram
    participant App as Cart Service
    participant CB as Couchbase KV
    App->>CB: 10:00 UPSERT TTL 30 min
    Note over CB: Initial deadline 10:30
    App->>CB: 10:10 TOUCH TTL 30 min
    CB-->>App: MutationResult
    Note over CB: New deadline ~10:40
    App->>CB: 10:20 GET
    CB-->>App: GetResult
    Note over CB: GET does not auto-extend
~~~

If every GET were replaced with GET-AND-TOUCH, the lifetime would continuously refresh on read frequency. That behavior is only valid when the product truly intends **sliding expiration on every access**.

## 5. Obtaining a Collection Handle from Spring Data Couchbase

In a Spring Boot application, connection configuration might look like:

~~~yaml
spring:
  couchbase:
    connection-string: "${COUCHBASE_CONNECTION_STRING:couchbase://127.0.0.1}"
    username: "${COUCHBASE_USERNAME}"
    password: "${COUCHBASE_PASSWORD}"
  data:
    couchbase:
      bucket-name: "${COUCHBASE_BUCKET:commerce}"
~~~

From a Spring Data–managed bean, you can obtain an SDK handle:

~~~java
import com.couchbase.client.java.Collection;
import org.springframework.data.couchbase.core.CouchbaseClientFactory;
import org.springframework.stereotype.Service;

@Service
public class CartAccessService {

    private final Collection carts;

    public CartAccessService(CouchbaseClientFactory factory) {
        this.carts = factory.getBucket()
                .scope("checkout")
                .collection("carts");
    }

    // get, touch, and getAndTouch methods go here.
}
~~~

Notes:

- Bucket `commerce`, scope `checkout`, and collection `carts` must already exist on the server; obtaining the handle does not create these resources.
- Spring manages the client/factory; do not call `Cluster.connect()` per request.
- Do not `disconnect()` the client after a TOUCH.
- SDK `Collection` operates directly; it **does not automatically apply entity converters or `@Version`** from Spring Data.

## 6. `touch(id, Duration)`: Changing Only Expiry

Example of a service refreshing a cart's deadline after the user actually edits the cart:

~~~java
import java.time.Duration;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.MutationResult;

public final class CartRenewal {

    private final Collection carts;

    public CartRenewal(Collection carts) {
        this.carts = carts;
    }

    public MutationResult renewAfterEdit(String cartId) {
        return carts.touch(
                cartId,
                Duration.ofMinutes(30)
        );
    }
}
~~~

If the key exists, the operation requests setting a new expiry corresponding to the passed duration; the standard SDK result is `MutationResult`.

**TOUCH does not update JSON content.** After `renewAfterEdit` succeeds, `itemCount` and the item list remain their previous values. Therefore, TOUCH cannot replace a cart-update write.

### 6.1. Refreshing TTL via Upsert During Content Writes

When you need to both update content and extend TTL, set expiry directly in the mutation:

~~~java
import java.time.Duration;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.UpsertOptions;

carts.upsert(
        "cart::u-42",
        JsonObject.create()
                .put("userId", "u-42")
                .put("itemCount", 3),
        UpsertOptions.upsertOptions()
                .expiry(Duration.ofMinutes(30))
);
~~~

This snippet writes content and sets TTL in **one** operation. Calling `touch` immediately afterward without a new requirement usually just adds unnecessary network and metadata mutations.

Note that `upsert` can create a new document if the key does not exist. If your use case must reject updates to an already-expired cart, use `replace` or an appropriate conditional check instead of defaulting to `upsert`.

### 6.2. TOUCH Can Shorten the Deadline

A document with 30 minutes remaining can be changed to have only 2 minutes left:

~~~java
carts.touch(
        "cart::u-42",
        Duration.ofMinutes(2)
);
~~~

Thus TOUCH should be understood as **setting a new expiry**, not a promise to only extend lifetimes. Do not call it in code that lacks authority to shorten or lengthen document lifetimes.

## 7. `getAndTouch(id, Duration)`: Reading and Refreshing in One Operation

When every read is permitted to **unconditionally extend**, the SDK provides get-and-touch:

~~~java
import java.time.Duration;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.json.JsonObject;

public JsonObject loadAndRenew(
        Collection carts, String cartId) {

    GetResult result = carts.getAndTouch(
            cartId,
            Duration.ofMinutes(30)
    );
    return result.contentAsObject();
}
~~~

`getAndTouch` performs two effects atomically at the KV operation level: fetching content and setting a new expiry. It avoids sending a GET followed by a TOUCH when business logic **always needs both**.

Things to remember:

- This API is **not read-only**.
- JSON content is not altered by the operation.
- If the key does not exist, no new document is created.
- It does not lock the document for subsequent processing.
- It is not a transaction spanning Java code that runs after it returns.

### 7.1. Side Effects Happen Before the Application Sees the Content

Suppose a session has JSON:

~~~json
{
  "userId": "u-42",
  "revoked": true,
  "issuedAt": "2026-11-25T09:00:00Z"
}
~~~

If the service calls `getAndTouch` first, the expiry metadata has already been extended **before the service reads the `revoked` field and rejects the session**.

If policy states you may only extend **after verifying the session has not been revoked**, a simple GET-AND-TOUCH is insufficient. Read/inspect first, then execute an appropriately coordinated mutation. Even `GET` + `TOUCH` has a race between inspection and extension, so strict consistency requirements demand appropriate conditional update design rather than claiming two commands are a transaction.

## 8. GET-AND-TOUCH vs. GET Then TOUCH

~~~mermaid
flowchart TD
    A["What does the use case need?"] --> B{"Only read JSON?"}
    B -- "Yes" --> C["Plain GET"]
    B -- "No" --> D{"Only change expiry?"}
    D -- "Yes" --> E["TOUCH"]
    D -- "No" --> F{"Read and always extend?"}
    F -- "Yes" --> G["GET-AND-TOUCH"]
    F -- "No" --> H["GET, check policy, appropriate mutation"]
~~~

| Characteristic | `getAndTouch` | `get` then `touch` |
| --- | --- | --- |
| Number of KV commands | One | Two |
| Round trips | Typically lower | Typically higher |
| Conditional extension after inspecting content | Cannot inspect before changing expiry | Can decide after GET, though race exists |
| Can expire between read and extend? | Not split into two commands | Yes |
| Locks document? | No | No |
| Best suited for | Sliding TTL on every policy-valid access | Renewal policy requiring pre-checks |

Do not call GET-AND-TOUCH merely to save a round trip if business logic **forbids altering expiry**. The cost of a wrong deadline usually far outweighs one KV request.

## 9. Where Extension Is and Isn't Allowed

| Document Type | Typical Policy | Use TOUCH/GET-AND-TOUCH? |
| --- | --- | --- |
| Cart | 30 minutes from latest edit | TOUCH after edit, GET on view-only |
| Idle session | 20 minutes from accepted activity | May extend, but must check `revoked` and hard deadline |
| Creation-based cache | 1 hour from creation | Normal GET, do not refresh |
| Sliding cache | 1 hour from each access | GET-AND-TOUCH may be appropriate |
| OTP | 5 minutes from issuance | Never TOUCH when validating code |
| Password reset token | Fixed deadline | Never renew on read |
| Reservation | Fixed hold deadline | Never extend via read |
| Audit/order | Retention per dedicated policy | Never TOUCH arbitrarily |

Method names should be transparent: `loadAndRenewSession` signals a side effect, while `findSession` normally implies read-only. Never hide renewal inside getters invoked across multiple business layers.

## 10. Sliding TTL Must Coordinate with Absolute Lifetime

A login session may have:

- 20-minute idle timeout.
- 8-hour absolute lifetime from issuance time.

If every request blindly calls `touch(id, Duration.ofMinutes(20))`, a continuously active session can live past 8 hours.

~~~text
issuedAt:          09:00
hardDeadline:      17:00
lastActivity:      16:50
idleDeadline:      17:10
effectiveDeadline: 17:00
~~~

The deadline must be **min(now + idleTTL, issuedAt + absoluteLifetime)**. You can compute it in Java:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public final class SessionExpiryPolicy {

    public static Instant effectiveDeadline(
            Instant issuedAt,
            Duration idleTimeout,
            Duration absoluteLifetime,
            Clock clock) {

        Instant now = Instant.now(clock);
        Instant idleUntil = now.plus(idleTimeout);
        Instant hardUntil = issuedAt.plus(absoluteLifetime);

        return idleUntil.isBefore(hardUntil)
                ? idleUntil
                : hardUntil;
    }
}
~~~

If the effective deadline has already passed, deny the extension. Never reset `issuedAt` on user activity.

### 10.1. When TOUCH Only Accepts Duration

You can compute the remaining duration until the deadline:

~~~java
import java.time.Duration;
import java.time.Instant;

Duration remaining = Duration.between(
        Instant.now(clock),
        effectiveDeadline
);
if (remaining.isZero() || remaining.isNegative()) {
    throw new IllegalStateException("Session expired");
}
~~~

However, TTL protocols/servers have time-resolution limits; converting from `Instant` to `Duration` can incur rounding and latency drift. To avoid exceeding the hard deadline, a conservative approach uses **whole seconds without rounding up**:

~~~java
long wholeSeconds = remaining.getSeconds();
if (wholeSeconds <= 0) {
    throw new IllegalStateException("Too little lifetime remains");
}
Duration conservativeTtl = Duration.ofSeconds(wholeSeconds);
~~~

This does not replace checking the deadline during authentication/authorization. For strict deadline requirements, a mutation supporting `expiry(Instant)` can express intent more cleanly alongside CAS and policy checks. Do not rely purely on `maxTTL` as a hard lifetime measured from `issuedAt`.

## 11. TOUCH Is a Metadata Mutation and Can Affect CAS

CAS (*Compare-And-Swap*) supports optimistic concurrency on documents. TOUCH does not alter JSON, yet it is still an operation that mutates expiry metadata; it must not be treated as equivalent to GET in CAS-dependent flows.

Scenario:

~~~text
T0  Request A GETs cart and receives CAS c1
T1  Request B TOUCHes cart, expiry changes
T2  Request A REPLACEs with CAS c1
~~~

On applicable versions/servers, an expiry mutation can produce a new CAS, causing A's REPLACE to hit a conflict. Treat **TOUCH as a mutation that can affect CAS** and verify against your server version, especially when repositories use Spring Data `@Version`.

### 11.1. When Content and Expiry Must Change in One Mutation

~~~java
import java.time.Duration;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.ReplaceOptions;

GetResult current = carts.get("cart::u-42");
var updated = current.contentAsObject();
updated.put("itemCount", 4);

carts.replace(
        "cart::u-42",
        updated,
        ReplaceOptions.replaceOptions()
                .cas(current.cas())
                .expiry(Duration.ofMinutes(30))
);
~~~

This operation replaces content guarded by CAS and applies the new expiry in the same request. `replace` writes the **entire JSON**, not a partial update. If the document has multiple fields, `updated` must be fully populated or you should choose an appropriate sub-document API.

On a CAS conflict, re-read and evaluate bounded retries; do not refresh TTL merely due to a technical error if no business activity authorized an extension.

## 12. Never Automatically Recreate Expired Documents

If the key does not exist or has logically expired, `touch` and `getAndTouch` do not create a new document. Error handling example:

~~~java
import java.time.Duration;
import com.couchbase.client.core.error.DocumentNotFoundException;
import com.couchbase.client.java.Collection;

public boolean renewIfPresent(
        Collection carts, String cartId) {
    try {
        carts.touch(cartId, Duration.ofMinutes(30));
        return true;
    } catch (DocumentNotFoundException ex) {
        return false;
    }
}
~~~

For a cart, returning `false` can route the user into creating a new cart. For an expired OTP or session, `false` is precisely why you must **not** resurrect the old key with a default `upsert`.

### 12.1. Race Condition Between GET and TOUCH

~~~text
10:29:59.900  GET succeeds
10:30:00.000  Document expires
10:30:00.100  TOUCH returns not-found
~~~

This is not a mysterious bug; the two commands are not atomic. GET-AND-TOUCH avoids the two-command gap when business logic permits extending simultaneously with reading. Conversely, when you must inspect fields before extending, handle concurrency appropriately.

### 12.2. Timeout Does Not Prove TOUCH Was Not Applied

If the client times out, the operation may already have reached the server and updated expiry while the response was lost. Do not retry indefinitely by default, since each retry could establish a new deadline. For sensitive flows, inspect/reconcile expiry metadata where feasible and design explicit idempotency and retry bounds.

## 13. Spring Data Repositories and SDK TOUCH Are Separate Paths

Example entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;

@Document(expiry = 1800) // Static TTL in supported versions, in seconds
public class CartDocument {

    @Id
    private String id;
    private String userId;

    protected CartDocument() { }

    public CartDocument(String id, String userId) {
        this.id = id;
        this.userId = userId;
    }

    public String getId() { return id; }
    public String getUserId() { return userId; }
}
~~~

Repository:

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CartRepository
        extends CouchbaseRepository<CartDocument, String> {
}
~~~

Key distinctions:

- `repository.findById(id)` reads the entity; it **must not be assumed to behave like GET-AND-TOUCH**.
- `repository.save(entity)` goes through the mapper and can apply `@Document` TTL per version/operation semantics.
- `collection.touch(...)` and `getAndTouch(...)` are direct SDK calls; they do not read `@Document(expiry)`.
- `CouchbaseTemplate` may support other mutations/options depending on version; verify expiry effects of the template path.
- SQL++ `SELECT` does not auto-extend TTL like GET-AND-TOUCH; the Query service/indexes are not required for key-based SDK TOUCH.

When multiple services use repositories, templates, and the SDK on the same document, define **who owns refreshing expiry**, and test mutation ordering/CAS so a later `save` does not accidentally reset the deadline.

## 14. Server `maxTTL` Can Cap the Set Expiry

Couchbase Server can enforce a maximum TTL at the bucket and/or collection level, depending on the version.

| Client Operation | Server Policy | Behavior to Verify |
| --- | --- | --- |
| TOUCH 30 minutes | Collection `maxTTL` 10 minutes | May be capped around 10 minutes |
| GET-AND-TOUCH 20 minutes | Bucket `maxTTL` 1 hour | 20-minute TTL can hold |
| TOUCH 2 hours | Collection `maxTTL` 30 minutes | May be capped around 30 minutes |
| TOUCH a previously non-expiring doc | Server `maxTTL` | Inspect effective expiry metadata |
| TOUCH with `Duration.ZERO` | `maxTTL` present | Do not assume document stays forever |

`maxTTL` is a **server-side policy**; it does not originate from `@Document` or Spring Boot connection properties. Check the configuration of the exact bucket/collection used by your handle.

~~~mermaid
flowchart LR
    A["touch / getAndTouch with Duration"] --> B["Couchbase Server"]
    C["Bucket/collection maxTTL"] --> B
    B --> D["Actual expiry metadata"]
~~~

Do not treat `maxTTL` as a hard deadline measured from session creation time. Sliding updates may be handled under different rules; to enforce an 8-hour cap from issuance, **store and validate the business hard deadline**.

## 15. Reactive API: TOUCH and GET-AND-TOUCH

The reactive Couchbase Java SDK provides the corresponding operations:

~~~java
import java.time.Duration;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.MutationResult;
import reactor.core.publisher.Mono;

Mono<MutationResult> renewal =
        carts.reactive().touch(
                "cart::u-42",
                Duration.ofMinutes(30)
        );

Mono<GetResult> readAndRenew =
        carts.reactive().getAndTouch(
                "cart::u-42",
                Duration.ofMinutes(30)
        );
~~~

A `Mono` is a pipeline description; constructing it does not execute the mutation. A subscription is required per Reactor semantics.

**Mistakes to avoid:**

- Retries/resubscriptions can execute TOUCH multiple times and push the deadline farther than intended.
- `Mono.timeout(Duration.ofSeconds(2))` is a **pipeline timeout**, not a document TTL.
- Canceling a subscription does not prove the server never received the mutation.
- Never call `block()` on a WebFlux event-loop thread to "make sure it renewed."
- Do not swallow all errors into `Mono.empty()`, because outages differ from document-not-found.

Example treating an expired cart as absent data:

~~~java
import java.time.Duration;
import com.couchbase.client.core.error.DocumentNotFoundException;
import com.couchbase.client.java.json.JsonObject;
import reactor.core.publisher.Mono;

Mono<JsonObject> cart =
        carts.reactive()
                .getAndTouch(
                        "cart::u-42",
                        Duration.ofMinutes(30)
                )
                .map(result -> result.contentAsObject())
                .onErrorResume(
                        DocumentNotFoundException.class,
                        ignored -> Mono.empty()
                );
~~~

This example is **only appropriate when business rules permit extending every cart that is read**. If this is purely a cart-display endpoint, replace `getAndTouch` with `get` to avoid extending.

## 16. Performance: A Read Can Turn into a Metadata Write

Get-and-touch can save a round trip compared to GET + TOUCH, yet it turns every read into a **metadata mutation**. For sessions read hundreds of times per minute, this adds write load and can increase CAS conflicts.

Illustrative operation counts, not a benchmark:

~~~text
100 session reads per minute:

Plain GET:              ~100 KV reads
GET-AND-TOUCH each:     ~100 calls with expiry mutations
GET + TOUCH each:       ~100 GETs and 100 TOUCHes
~~~

Therefore, prefer policy-driven design:

1. Extend only on genuinely permitted interactions.
2. Never renew on passive requests.
3. Where appropriate, renew only when remaining TTL falls below a threshold, e.g. under 5 minutes.
4. If using GET to check expiry before TOUCH, handle the race; do not treat two commands as atomic.
5. Measure p95/p99 latency, KV errors, touch counts, CAS conflicts, and Data service load.

Do not enable reading expiry metadata on every production request by default if the cost is unnecessary; enable it for verification or specific business needs.

## 17. Reading Expiry Metadata to Verify

The Java SDK can return expiry information when calling `get` with the appropriate option:

~~~java
import com.couchbase.client.java.kv.GetOptions;

var result = carts.get(
        "cart::u-42",
        GetOptions.getOptions().withExpiry(true)
);

result.expiryTime().ifPresent(deadline ->
        System.out.println("Expiry: " + deadline)
);
~~~

`withExpiry(true)` asks the SDK/server to return expiry metadata. `expiryTime()` yields an optional result in supporting SDKs; read your release contract to interpret missing metadata.

**Touch verification procedure:**

1. Write a document with a 15-second TTL in a test collection with a known `maxTTL`.
2. Read initial expiry metadata and CAS.
3. After 2 seconds, call `touch(id, Duration.ofSeconds(15))`.
4. Read metadata afterward and compare: the new deadline should shift as intended if policy allows.
5. Verify JSON content remained unchanged.
6. For CAS, compare before/after tokens to understand actual semantics in that environment.

**Get-and-touch verification procedure:**

1. Write a document with a short TTL and distinct JSON.
2. Read expiry metadata beforehand.
3. Call `getAndTouch(id, Duration.ofSeconds(20))`.
4. Verify the returned JSON.
5. Re-read expiry and confirm the new deadline.
6. Call plain `get(id)` and verify no further extension occurred.
7. Test nonexistent/expired keys.

Do not assert to the exact millisecond; use tolerances and deadline-bounded polling to avoid flaky tests.

## 18. Creating Test Data and Checking Hard Deadlines

Example inserting an isolated test key:

~~~java
import java.time.Duration;
import java.util.UUID;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.UpsertOptions;

String id = "touch-it::" + UUID.randomUUID();

testCollection.upsert(
        id,
        JsonObject.create().put("purpose", "expiry-test"),
        UpsertOptions.upsertOptions()
                .expiry(Duration.ofSeconds(15))
);
~~~

Place tests in an isolated collection, clean up leftover keys on failure, and verify `maxTTL` policy beforehand. Running tests in a production collection with different TTL or RBAC settings can skew results.

Unit testing deadline math without Couchbase:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.assertThat;

class SessionExpiryPolicyTest {

    @Test
    void hardDeadlineCapsIdleRenewal() {
        Instant issuedAt = Instant.parse("2026-12-01T09:00:00Z");
        Clock clock = Clock.fixed(
                Instant.parse("2026-12-01T16:50:00Z"),
                ZoneOffset.UTC
        );

        Instant deadline = SessionExpiryPolicy.effectiveDeadline(
                issuedAt,
                Duration.ofMinutes(20),
                Duration.ofHours(8),
                clock
        );

        assertThat(deadline).isEqualTo(
                Instant.parse("2026-12-01T17:00:00Z")
        );
    }
}
~~~

Unit tests prove the policy calculation, while integration tests prove expiry metadata was applied by Couchbase Server. Both are needed.

## 19. Troubleshooting Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Cart gets extended on view-only | Getter uses `getAndTouch` | Switch read-only paths to `get` |
| Session lives past hard deadline | 20-minute TOUCH ignores issuance time | Compute effective deadline and enforce access checks |
| OTP lives longer than expected | OTP verification path calls TOUCH | Remove extension, keep fixed deadline |
| TOUCH reports not found | Document expired or wrong keyspace | Check bucket/scope/collection and handle per business logic |
| GET succeeds yet TOUCH returns not found | Race between the two commands | Handle not-found; use `getAndTouch` if policy permits |
| Repository save hits CAS conflict | TOUCH may alter CAS | Verify mutation/version behavior, re-read and handle conflict |
| Requested 30m TTL yet effective is 10m | Lower server `maxTTL` | Inspect bucket/collection configuration |
| Content remains old after TOUCH | TOUCH does not modify JSON | Use `replace` or sub-document updates |
| Content loses fields after replace | Replace JSON incomplete | Merge fully or use sub-document operations |
| Reactive TOUCH never runs | Publisher not subscribed | Check subscription and error handling |
| Retry shifts deadline farther | TOUCH called again after timeout | Use fixed deadline or bounded retry |
| Timed out, unclear if deadline changed | Response lost after server applied mutation | Reconcile metadata |
| SQL++ does not see document | Query/index/consistency or expired doc | Check KV by ID first |
| Document expired yet disk hasn't dropped | Logical expiry does not synchronously reclaim storage | Monitor appropriate server metrics |

## 20. Scenario Exercise: Carts, Sessions, and OTPs

A checkout system has:

~~~text
commerce.checkout.carts
commerce.checkout.sessions
commerce.checkout.otp_codes
~~~

Policies:

- Cart: 30-minute TTL from the latest valid **cart edit**, never renewed on view-only.
- Session: 20-minute idle TTL, 8-hour hard lifetime, includes a `revoked` field that must be checked.
- OTP: expires exactly 5 minutes from issuance, never renewed when verifying codes.
- Server `maxTTL` on `carts` is currently 10 minutes.
- The application uses repositories, blocking SDK, and reactive SDK.

**Questions:**

1. Should the view-only cart endpoint use `get` or `getAndTouch`? Why?
2. When updating JSON and TTL simultaneously, what advantage does `replace` with CAS and new expiry have over `replace` followed by `touch`?
3. When reading a session with `revoked`, what state might `getAndTouch` extend before the status is known?
4. If only 10 minutes remain until the hard deadline, should you TOUCH for 20 minutes?
5. Why might the server let carts live only 10 minutes even when the SDK requests 30 minutes?
6. Can TOUCH affect CAS and repository `@Version`?
7. If GET succeeds but TOUCH gets not-found, how should it be handled?
8. For OTPs, why does `getAndTouch` break security expiration?
9. Why does a newly created `Mono` not prove the TTL was extended?
10. Design a test reading expiry metadata before and after GET, TOUCH, and GET-AND-TOUCH.

**Solution Outline:** pure reads use GET; renewals occur only on authorized events; sessions must check `revoked` and the hard deadline; expired documents must not be resurrected by default; `maxTTL` can cap lifetimes, CAS must be managed, and expiry metadata must be verified on the server.

## 21. Pre-Production Checklist

- [ ] Every `touch`/`getAndTouch` call corresponds to a business event authorized to alter expiry.
- [ ] Read-only getters never silently extend lifetimes.
- [ ] OTPs, tokens, and fixed deadlines are never renewed on access.
- [ ] Sliding TTL never exceeds absolute lifetime.
- [ ] `getAndTouch` is not used when content must be inspected **before** extending.
- [ ] When content and expiry updates face contention, consider a single mutation with CAS.
- [ ] Document-not-found and GET/TOUCH races are handled.
- [ ] CAS impact of metadata mutations has been verified.
- [ ] Spring Data repositories, templates, and SDK share a unified expiry policy.
- [ ] Server `maxTTL` is known for the exact keyspace.
- [ ] TTLs have explicit units and valid bounds checking.
- [ ] Unnecessary metadata writes are avoided on every read.
- [ ] Reactive operations are subscribed; retries do not extend deadlines against policy.
- [ ] Ambiguous timeouts are not assumed to mean expiry was definitely unchanged.
- [ ] Integration tests read `expiryTime()` before and after operations.
- [ ] Unit tests use `Clock.fixed` for hard deadlines.
- [ ] TTL is not treated as an immediate physical erasure guarantee across all backups/replicas.

## 22. Summary

`touch(id, Duration)` resets expiry metadata for an existing document **without reading or modifying JSON**. `getAndTouch(id, Duration)` both retrieves content and updates expiry in **one Key-Value operation**. They are useful for sliding TTLs, yet they are **not passive GET commands** and are not equivalent to preserving expiry.

When using Spring Data Couchbase, distinguish direct SDK calls from repositories/`CouchbaseTemplate`, manage CAS, `maxTTL`, and concurrency, and protect fixed deadlines against retries or unauthorized renewals.

By explicitly defining **when an access is permitted to refresh a lifetime**, enforcing hard deadlines, and inspecting expiry metadata in tests, an application can use TOUCH and GET-AND-TOUCH effectively without corrupting document lifecycles.
