# Bucket or Collection Default Expiration and Its Effect on Documents

## 1. Why Is Setting TTL in the Application Not Enough?

A Spring Data Couchbase service saves a shopping cart document with a 30-minute lifetime. The Java code using `Duration.ofMinutes(30)` is correct, yet the document disappears after 10 minutes. Another service uses `@Document` without setting a TTL and expects product data to persist long-term, yet after switching collections, products expire after one day.

Both scenarios can stem from **Couchbase Server-side expiration policies**, specifically **maximum TTL** (`maxTTL`) on a bucket or collection. This policy can set a default lifetime for operations that do not request their own expiry and cap the lifetime that clients are allowed to request.

This is the lesson **"Bucket or Collection Default Expiration and Its Effect on Documents,"** in the **Expiration** chapter of the **SPRING_DATA_COUCHBASE** module. The module covers building the Couchbase data access layer via document mapping, repositories, `CouchbaseTemplate`, and SQL++; designing buckets/scopes/collections, indexes, TTL, CAS, transactions, and choosing reactive APIs to meet performance, consistency, and operational requirements.

After this lesson, you will be able to:

1. Explain the difference between expiry metadata on a document and `maxTTL` policy on the server.
2. Analyze the impact of bucket or collection settings on writes with a TTL, without a TTL, or with a TTL exceeding the limit.
3. Identify what to check when a collection has its own policy or inherits from a bucket.
4. Understand why `@Document(expiry = ...)`, `repository.save`, and SDK options cannot bypass server policies.
5. Test actual expiry via Couchbase Java SDK `withExpiry(true)`, distinguishing KV from SQL++/indexes.
6. Design collection separation by retention, change policies safely, and diagnose unexpected expiration issues.

Examples target compatible Spring Boot 3.x, Spring Data Couchbase 5.x, and Couchbase Java SDK 3.x. **Inheritance details, specific `maxTTL` rules, and collection-level configuration capabilities depend on the Couchbase Server version/edition**. In production, always check the documentation and configuration of your running server before relying on a specific rule.

## 2. Three Layers Participating in Lifetime Decisions

Consider a shopping cart document:

~~~text
Cluster: commerce-cluster
Bucket: commerce
Scope: checkout
Collection: carts

Document key: cart::u-42

JSON:
  { "userId": "u-42", "itemCount": 2 }

Metadata:
  CAS: ...
  expiry: expiration timestamp
~~~

Three places can influence expiry:

1. **Application:** `@Document(expiry)` annotation or an SDK operation with `expiry(Duration)`/`expiry(Instant)`.
2. **Bucket:** `maxTTL` configuration or corresponding expiration policy on the server.
3. **Collection:** may have its own expiry configuration and bucket policy inheritance/override rules depending on the server version.

~~~mermaid
flowchart TD
    A["Spring Data entity / Repository"] --> D["Mutation request"]
    B["Couchbase Java SDK options"] --> D
    D --> E["Couchbase Server"]
    F["Bucket maxTTL policy"] --> E
    G["Collection maxTTL / inheritance"] --> E
    E --> H["Effective expiry metadata on document"]
    H --> I["KV get / Query / lifecycle"]
~~~

**Not every component holds final authority.** The annotation represents Java's intent. Actual expiry metadata is applied by the server based on the request and the effective keyspace policy.

### 2.1. Distinguishing Terms

| Term | Meaning |
| --- | --- |
| **Document TTL** | Duration or expiration deadline assigned to a specific document |
| **Expiry metadata** | Expiration timestamp attached to the document by the server |
| **Maximum TTL (`maxTTL`)** | Keyspace-level policy that may apply a default lifetime and cap effective TTL length |
| **Relative TTL** | E.g., 30 minutes from the time expiry is applied |
| **Absolute expiry** | E.g., expires at 00:00 UTC on Dec 1 |
| **No document-level expiry** | Typically expiry 0, though server policy must still be checked |
| **Retention** | Business or legal requirement on data retention duration, usually broader than TTL |

The term "default TTL" is sometimes used to describe the default effect of `maxTTL`. **Do not treat "default" and "maximum" as two independent properties merely because the names differ**. Locate the exact configuration exposed by your running server version.

## 3. `maxTTL` Operates as a Server-Side Policy

You can picture it as follows:

- When a **new** document is written without the application specifying an expiry, the server may assign a lifetime based on the effective `maxTTL`.
- When the application requests a TTL **shorter** than the limit, the shorter expiry can be accepted.
- When the application requests a TTL **longer** than the limit, the server may enforce a shorter lifetime per policy.
- When the application requests an expiry of **0**, do not infer the document will live forever if the keyspace has a `maxTTL`.
- For **existing documents** and preserve/replace/touch operations, effective behavior must consider mutation semantics and server version.

The table below is a **diagnostic model**, not a replacement for reading each release's contract:

| Client Request | Server Policy | Expected Outcome to Verify |
| --- | --- | --- |
| Create cart, no TTL passed | Collection has `maxTTL = 30 min` | Server may attach ~30-minute deadline |
| Create cart, 10-min TTL | `maxTTL = 30 min` | 10-minute TTL typically holds |
| Create cart, 60-min TTL | `maxTTL = 30 min` | Deadline may be capped around 30 minutes |
| Create product, no TTL | `maxTTL = 1 day` | Product may auto-expire after ~1 day |
| Create product, no TTL | No forced expiry policy | Product typically does not auto-expire |
| Update with `preserveExpiry` | Collection has `maxTTL` | Verify how old deadline is preserved |
| TOUCH 2 hours | `maxTTL = 30 min` | Deadline may be capped |
| Update with `expiry(Instant)` far in future | Keyspace has short `maxTTL` | Absolute timestamp might not hold until requested time |

Do not rely on the table to assert that **all operations** always follow the exact same `min(requestTTL, maxTTL)` rule. Preservation, absolute expiry, collection overrides, and different server versions may require separate verification.

### 3.1. `maxTTL = 0` Is Not an Entity Attribute

At the bucket policy level, `0` typically indicates no default maximum TTL limit is enforced. However, if a collection has its own setting or the server has inheritance rules, **looking at 0 on a bucket or collection in isolation is insufficient** to determine the effective policy.

Conversely, when the bucket/collection enforces no TTL, a document can still be assigned its own expiry via the SDK. `maxTTL = 0` does not disable all application TTLs.

## 4. Bucket and Collection Policies: Determine Effective Scope

A bucket contains multiple scopes and collections:

~~~text
Bucket: commerce
├── Scope: catalog
│   ├── Collection: products
│   └── Collection: campaigns
└── Scope: checkout
    ├── Collection: carts
    ├── Collection: sessions
    └── Collection: otp_codes
~~~

If a bucket has a short time limit, documents meant for long-term storage can be affected—unless the server version and collection configuration allow a different effective policy.

**Questions to answer before deployment:**

1. Does bucket `commerce` have a `maxTTL`?
2. Does collection `products` have its own value, an inherited value, or a "no forced expiry" state?
3. For a collection that **omits** a policy, does the server treat it as **inherited** or **no limit**?
4. If both bucket and collection have values, which policy takes effect?
5. Do document creation and update operations apply the same policy?
6. Does changing the policy affect existing documents or only subsequent mutations?

Do not try to answer these questions by looking at a Spring Boot file; this is **server and namespace configuration**.

### 4.1. Collection Separation Design Example

| Collection | Data | Retention Need | Suggested Policy |
| --- | --- | --- | --- |
| `commerce.catalog.products` | Products | Long-term, intentional deletion | Do not enforce a short TTL |
| `commerce.catalog.campaigns` | Promotional campaigns | Dedicated end time per campaign | Allow appropriate absolute expiry |
| `commerce.checkout.carts` | Shopping carts | Activity-based relative TTL | `maxTTL` suited as upper cap for carts |
| `commerce.checkout.sessions` | Login sessions | Idle TTL and hard deadline | Policy compatible with both limits |
| `commerce.checkout.otp_codes` | Verification codes | Minutes from issuance | Short limit, no renewal on read |

These are **design suggestions**; they do not assert every collection on every cluster allows independent policy settings. In particular, avoid placing **products and OTPs** in the same collection with a 5-minute `maxTTL` when products must live long-term.

## 5. How to Administer and Inspect `maxTTL`

Server policies should be managed centrally through Couchbase Server tooling with appropriate operations permissions. Depending on version/edition, TTL can be viewed or set via:

- Bucket administration UI.
- Scope/collection management UI.
- Server-supported CLI/REST Management APIs.
- Your organization's Infrastructure as Code (IaC).

**There is no generic Spring Boot property that turns `spring.data.couchbase.bucket-name` into a bucket creation or `maxTTL` configuration command.**

### 5.1. Pre-Change Inventory Checklist

~~~text
Environment:   staging / production
Cluster:       actual cluster name
Server version: [x.y.z]
Bucket:        commerce
Scope:         checkout
Collection:    carts

Bucket maxTTL:          actual value read from server
Collection maxTTL:      actual value or inheritance status
Effective policy:       conclusion per server version contract
Expected document TTL:  30 minutes
Observed document TTL:  measured from expiry metadata
~~~

Record this information in runbooks and infrastructure config; do not copy values across multiple application files and expect them to stay synchronized.

### 5.2. Configuration Changes Carry Data Risk

Increasing or decreasing `maxTTL` on an active keyspace can heavily affect subsequent writes. For critical storage requirements:

1. Review the list of entities in the keyspace and their retention policies.
2. Inspect current state before making changes.
3. Test the change in staging running the same server version as production.
4. Verify insert, replace, preserve expiry, touch, and queries.
5. Prepare a rollback plan and monitor document-not-found rates.
6. Assess impact on **existing documents**; do not assume all metadata was rewritten.

Never change production `maxTTL` just to test TTL on a single document.

## 6. Spring Boot Example: Connection Properties Are Not Server Policy

A Spring Data Couchbase application typically uses the starter:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-couchbase</artifactId>
</dependency>
~~~

Example `application.yml`:

~~~yaml
spring:
  couchbase:
    connection-string: "couchbases://cb.example.internal"
    username: "application-user"
    password: "inject-from-secret-in-real-deployments"
  data:
    couchbase:
      bucket-name: commerce
~~~

This configuration illustrates **connecting and selecting the default bucket**. It **does not describe server `maxTTL`**. In real deployments, replace placeholder credentials with secret injection, configure cluster TLS/trust, and grant least-privilege RBAC.

If the application defines its own properties:

~~~yaml
app:
  expiration:
    cart: 30m
    otp: 5m
~~~

then `app.expiration.*` only takes effect when application code reads and passes them into mutations. There is no default mechanism that automatically pushes `cart = 30m` to server `maxTTL`.

## 7. `@Document(expiry)` in Spring Data Entities

Example of a session living 15 minutes via static mapping:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document(expiry = 900)  // 900 seconds in supported releases.
@Scope("checkout")
@Collection("sessions")
public class SessionDocument {

    @Id
    private String id;

    private String userId;

    protected SessionDocument() {
    }

    public SessionDocument(String id, String userId) {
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

public interface SessionRepository
        extends CouchbaseRepository<SessionDocument, String> {
}
~~~

When `repository.save(session)` uses the Spring Data mapper and version-supported annotation expiry, the write can apply a 900-second TTL. **If server `maxTTL` is lower**, the document can expire earlier than expected. Furthermore, each save/update may alter expiry per mapper semantics—verify before and after with the SDK.

### 7.1. Annotations Do Not Modify Bucket Policy

`@Document(expiry = 900)` applies to the **entity** through mapping; it does not create collections, set bucket `maxTTL`, or guarantee retention past server policy. If `@Scope`/`@Collection` points to a different keyspace, the document becomes subject to **the new keyspace's effective policy**.

### 7.2. Data Without a Static TTL

A product entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class ProductDocument {

    @Id
    private String id;

    private String sku;

    private String name;

    protected ProductDocument() {
    }

    public ProductDocument(String id, String sku, String name) {
        this.id = id;
        this.sku = sku;
        this.name = name;
    }

    public String getId() { return id; }
    public String getSku() { return sku; }
    public String getName() { return name; }
}
~~~

Omitting expiry on the annotation signals an intent **not to assign a static TTL at the mapper level**. It does not prevent server-side `maxTTL`, nor does it mean the document can never be deleted.

## 8. SDK `insert`: New Documents Are Not Governed Solely by Java Expiry

Couchbase Java SDK 3.x can set a relative TTL when creating a document:

~~~java
import java.time.Duration;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.InsertOptions;

otpCodes.insert(
        "otp::u-42",
        JsonObject.create().put("hash", "hash-placeholder"),
        InsertOptions.insertOptions()
                .expiry(Duration.ofMinutes(5))
);
~~~

The request asks for "5-minute TTL from insert." However, if the `otp_codes` collection is capped at 2 minutes maximum, **the effective expiry may be 2 minutes**. A successful insert does not mean the business deadline is guaranteed for the full 5 minutes.

### 8.1. Insert Without Explicit Expiry

~~~java
import com.couchbase.client.java.json.JsonObject;

products.insert(
        "product::SKU-001",
        JsonObject.create()
                .put("sku", "SKU-001")
                .put("name", "Keyboard")
);
~~~

If the `products` keyspace enforces a 24-hour `maxTTL`, the server may apply an expiry even though the operation specified no TTL. That is why you must verify keyspace policies when a document type is intended for long-term storage.

**Do not try to work around it by passing `expiry(Duration.ZERO)` and assuming the document becomes immortal**: zero behavior must be evaluated alongside `maxTTL` and the SDK/server version.

## 9. SDK `upsert`: Updates Can Change Expiry

Example saving a shopping cart:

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

When upserting again at 10:20 with a 30-minute relative TTL, the deadline may be recalculated from the later mutation. Yet if the collection has a 10-minute `maxTTL`, the effective deadline may be shorter. If business policy says "30 minutes from cart edit," a 10-minute server limit causes a contradiction.

**Distinction:** `upsert` can create a new document if the key is absent. For sessions/OTPs that must not be resurrected after expiring, use conditional operations and a dedicated creation policy.

### 9.1. Upsert Without Passing Expiry

~~~java
carts.upsert(
        "cart::u-42",
        JsonObject.create().put("itemCount", 4)
);
~~~

You cannot conclude this write definitely **preserves the old deadline**. In some mutations, omitting expiry can reset to defaults or trigger server policy intervention. Do not mix upserts with and without options inside the same service without tests.

If you need to keep the deadline while modifying content, use a supported preserve-expiry API rather than relying on incidental defaults.

## 10. Replace with `preserveExpiry(true)`

An OTP document is created at 10:00 with a 10:05 deadline. At 10:03, the application needs to increment the failure counter without extending the code's life.

~~~java
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.ReplaceOptions;

GetResult current = otpCodes.get("otp::u-42");
var updated = current.contentAsObject();

Integer attempts = updated.getInt("failedAttempts");
updated.put(
        "failedAttempts",
        (attempts == null ? 0 : attempts) + 1
);

otpCodes.replace(
        "otp::u-42",
        updated,
        ReplaceOptions.replaceOptions()
                .cas(current.cas())
                .preserveExpiry(true)
);
~~~

`preserveExpiry(true)` expresses intent to keep the old deadline, while `cas(...)` checks the version to prevent lost updates. These two **solve two separate problems**.

**Verify on servers with `maxTTL`:** preservation can follow specific rules and does not necessarily behave identically to creating with a requested TTL. If server policy changes while a document is alive, do not assume the old timestamp will be extended or truncated identically across all APIs/versions.

### 10.1. Why Not Use Touch Instead?

`touch(id, Duration.ofMinutes(5))` at 10:03 actively sets a new relative deadline around 10:08 if policy allows. It does **not** keep the 10:05 deadline. For OTPs, that is a business bug.

### 10.2. CAS Does Not Keep a Document Alive Longer

CAS detects concurrent writers. If the document expires between `get` and `replace`, the operation can report not found. Never fall back to `upsert` to recreate the same OTP after it has expired.

## 11. Touch and Get-and-Touch Under `maxTTL`

The Couchbase SDK supports refreshing expiry without changing content:

~~~java
import java.time.Duration;

carts.touch(
        "cart::u-42",
        Duration.ofMinutes(30)
);
~~~

Or reading combined with extending:

~~~java
var result = carts.getAndTouch(
        "cart::u-42",
        Duration.ofMinutes(30)
);
~~~

A TOUCH call is an **expiry metadata mutation**. It can recalculate the new expiration timestamp from the current time, subject to server policy. If collection `maxTTL` is shorter than the requested TTL, the effective lifetime can be shorter than 30 minutes.

`getAndTouch` **is not a plain GET**. If a view-only cart endpoint calls get-and-touch, it can extend the cart accidentally. For sessions with a hard deadline, unconditionally refreshing TTL can violate security limits.

### 11.1. `maxTTL` Is Not a Hard Deadline from Document Issuance

If a session must have an 8-hour absolute lifetime from `issuedAt`, do not assume an 8-hour `maxTTL` is equivalent. Under models applying expiry per mutation, the server deadline can be pushed forward; store and validate a **fixed business deadline** independently of sliding TTL.

## 12. Absolute Expiry Is Also Subject to Server Policy

A campaign must expire at 00:00 UTC on December 1, 2026:

~~~java
import java.time.Instant;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.UpsertOptions;

Instant fixedDeadline =
        Instant.parse("2026-12-01T00:00:00Z");

campaigns.upsert(
        "campaign::WINTER",
        JsonObject.create().put("name", "Winter"),
        UpsertOptions.upsertOptions()
                .expiry(fixedDeadline)
);
~~~

Using `Instant` keeps the same deadline across retries or intentional updates. Yet if the `campaigns` collection only permits a one-day `maxTTL` and the deadline is a week away, **server policy can cause the document to expire before the event**.

Thus, setting a fixed `Instant` is necessary to prevent retry drift, but **it does not override `maxTTL`**.

### 12.1. Local Timezones

A campaign ending at 00:00 on Dec 1 in Vietnam differs from 00:00 UTC:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

Instant endExclusive = LocalDate.of(2026, 12, 1)
        .atStartOfDay(ZoneId.of("Asia/Ho_Chi_Minh"))
        .toInstant();
~~~

The result is `2026-11-30T17:00:00Z`. When expiry follows a local calendar, convert with `ZoneId` before passing to the SDK. Server TTL does not understand your application's promotional calendar automatically.

## 13. The 30-Day Rule When Using Raw Integer Expiry

Some low-level/legacy Couchbase APIs interpret expiration as an **integer number of seconds** with a commonly cited 30-day boundary:

- Small durations are treated as relative TTL.
- Large numeric values may be treated as an absolute Unix timestamp.
- Zero has special semantics and remains subject to `maxTTL`.

If you manually convert `45 days` to seconds and pass it to a raw API with the wrong contract, the server may interpret it as a timestamp in the past.

**Safer approach:** in Couchbase Java SDK 3.x, use the distinct `Duration` and `Instant` overloads on supported operations instead of passing an ambiguous integer.

The 30-day warning concerns **expiry request semantics**, distinct from the server's `maxTTL` limit. Both can affect the outcome together, yet they are not the same rule.

## 14. Spring Data Repositories, `CouchbaseTemplate`, and SDK Do Not Auto-Sync Policy

A service might:

1. Create a document with `CouchbaseRepository.save(entity)`.
2. Quickly patch a field with SDK `Collection.replace(...)`.
3. Query with `CouchbaseTemplate` or SQL++.

These three access paths do not automatically guarantee identical expiry semantics.

| Access Path | Expiry Source to Verify |
| --- | --- |
| Repository save | `@Document(expiry)` / dynamic expiry mapping, update behavior, server `maxTTL` |
| `CouchbaseTemplate` entity operation | Mapping, explicit options, server `maxTTL` |
| SDK `insert`/`upsert` | Operation expiry options, server `maxTTL` |
| SDK `replace` | Specified expiry or preserve expiry, CAS, server `maxTTL` |
| SDK `touch`/`getAndTouch` | New TTL from operation, server `maxTTL` |
| SQL++ UPDATE/UPSERT | Statement/version semantics; does not auto-read Java annotations |
| SDK GET | Sets no new expiry by default |

**Scenario:** a repository creates a session with a 15-minute TTL, then an SDK upsert without expiry modifies JSON and alters the deadline. Even though the annotation exists, the SDK path **does not read annotations automatically**. Standardize policy in the service and write regression tests when refactoring.

### 14.1. Mapper Does Not Provision Buckets or Collections

`@Scope` and `@Collection` point to an existing keyspace. They do not change the collection's `maxTTL`.

If an entity moves from `checkout.sessions` to `checkout.records`, the expiry annotation stays the same yet **actual retention can change** because the new collection has a different server policy.

## 15. SQL++ Indexes and Expired Data

A SQL++ query may use an index on JSON fields:

~~~sql
SELECT p.sku, p.name
FROM `commerce`.`catalog`.`products` AS p
WHERE p.sku = "SKU-001";
~~~

A document not being returned via the Query service can result from:

- The document has logically expired.
- The query targets the wrong bucket/scope/collection.
- The Query service or secondary index has an issue.
- Scan consistency means results do not yet reflect a very recent mutation.

**Do not treat an empty SQL++ result as sole proof that TTL expired**. For a known document key, check via KV GET first, then diagnose indexes/queries separately.

Indexes do not set TTL. Likewise, a JSON field named `expiresAt` can be indexed to query items near their deadline, yet **it does not automatically become expiry metadata**.

## 16. CAS and `@Version`: No Substitute for Server Limits

CAS is a version token for detecting modifications by another writer. Spring Data `@Version` supports optimistic locking on applicable mapper paths.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant CB as Couchbase
    A->>CB: GET cart => CAS c1
    B->>CB: GET cart => CAS c1
    B->>CB: REPLACE CAS c1 + expiry 30m
    CB-->>B: Success; CAS c2
    A->>CB: REPLACE CAS c1 + preserve expiry
    CB-->>A: CAS mismatch
~~~

- CAS controls **concurrent updates**.
- Expiry controls **document lifetime**.
- `maxTTL` is a **server constraint** on expiration per policy.
- Timeout is an **operation wait limit**, not TTL.

When a document expires between GET and REPLACE, handle document-not-found; never fall back to UPSERT to resurrect an expired session/OTP.

## 17. Transactions and Timeouts Are Separate Mechanisms

A transaction has its own execution timeout, commit/rollback mechanics, and data visibility rules. `maxTTL` or document expiry is not a transaction scheduler.

For example, an ordering system holding a reservation until a deadline:

1. The reservation document has an appropriate expiry.
2. Business logic checks `expiresAt`/status when processing confirmation.
3. CAS/transactions protect consistency under contention.
4. Server `maxTTL` must permit the expected reservation duration.
5. Transaction deadlines and KV/Query timeouts are configured independently.

Never treat "the document will auto-expire" as proof of a safe distributed lock with fencing. High-value workflows must verify state before confirming, rather than relying solely on whether a key is still readable.

## 18. Reactive APIs Are Still Subject to the Same Server Policy

The reactive Couchbase Java SDK passes the same operation options:

~~~java
import java.time.Duration;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.UpsertOptions;
import reactor.core.publisher.Mono;

Mono<?> operation = carts.reactive().upsert(
        "cart::u-42",
        JsonObject.create().put("itemCount", 2),
        UpsertOptions.upsertOptions()
                .expiry(Duration.ofMinutes(30))
);
~~~

Keep in mind:

- Creating a `Mono` does not mean the mutation ran; a subscription is required.
- Server `maxTTL` does not change simply because the application uses reactive instead of blocking APIs.
- Retries/resubscriptions can apply a new relative TTL, causing deadline drift.
- `Mono.timeout(Duration.ofSeconds(2))` is a pipeline timeout, **not a document TTL**.
- Cancellation does not guarantee an already-sent mutation is rolled back.

For OTPs with fixed deadlines, compute `Instant` once per business flow and reuse it on valid retries; do not issue a new TTL per retry.

## 19. Observing Actual Expiry Metadata

This is the most important way to prove which policy the server applied.

With Java SDK 3.x supporting expiry on GET:

~~~java
import com.couchbase.client.java.kv.GetOptions;

var result = carts.get(
        "cart::u-42",
        GetOptions.getOptions().withExpiry(true)
);

result.expiryTime().ifPresent(expiry ->
        System.out.println("Effective expiry: " + expiry)
);
~~~

`withExpiry(true)` requests metadata; `expiryTime()` returns an optional value per the active SDK API. When absent, consult that version's Javadoc/semantics instead of guessing a deadline.

### 19.1. Verifying with Two Timestamps

Suppose:

~~~text
Before mutation:    10:00:00 UTC
Client expiry:      Duration 30m
Server maxTTL:      10m
Metadata after:     ~10:10 UTC
~~~

This result shows the effective TTL differs from the request. However, to conclude it is **due to `maxTTL`**, inspect server policy on the **exact collection**, because discrepancies can also stem from APIs, keyspaces, or update mutations.

### 19.2. Warnings on Time and Resolution

Do not compare expiry against a client timestamp to the exact millisecond. Account for:

- Round-trip time and server mutation processing moment.
- Expiry metadata/API resolution.
- Clock synchronization between client and server.
- Other operations that might change expiry between measurements.

Integration tests should use tolerance windows and isolated keys. Never use "disk usage hasn't dropped" as proof that `maxTTL` isn't working; logical expiry and physical reclamation are not one single event.

## 20. Unit Testing Business Expiration Policies

Part of TTL logic can be tested **without Couchbase Server**. For example, computing the fixed deadline for a session with idle TTL and absolute lifetime:

~~~java
import java.time.Duration;
import java.time.Instant;

public final class SessionDeadlinePolicy {

    public static Instant effectiveDeadline(
            Instant issuedAt,
            Instant now,
            Duration idle,
            Duration absoluteLifetime) {

        Instant idleUntil = now.plus(idle);
        Instant hardUntil = issuedAt.plus(absoluteLifetime);

        return idleUntil.isBefore(hardUntil)
                ? idleUntil
                : hardUntil;
    }
}
~~~

Unit test:

~~~java
import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class SessionDeadlinePolicyTest {

    @Test
    void doesNotExtendPastHardDeadline() {
        Instant issuedAt = Instant.parse("2026-12-01T09:00:00Z");
        Instant now = Instant.parse("2026-12-01T16:50:00Z");

        Instant deadline = SessionDeadlinePolicy.effectiveDeadline(
                issuedAt,
                now,
                Duration.ofMinutes(20),
                Duration.ofHours(8)
        );

        assertThat(deadline)
                .isEqualTo(Instant.parse("2026-12-01T17:00:00Z"));
    }
}
~~~

This test proves **business math**, not server `maxTTL`. A session with a correct hard deadline in code can still expire early due to `maxTTL`. Thus integration tests reading metadata are necessary.

## 21. Integration Tests: Matrix of Requests and Server Policies

Before testing, use a cluster/collection **dedicated to testing** with a known `maxTTL`. Never modify production buckets.

Test suite matrix:

| Test | Document/Mutation | Server Policy | Required Assertion |
| --- | --- | --- | --- |
| A | INSERT without explicit expiry | No mandatory limit | Document has no default expiry if server contract states so |
| B | INSERT without explicit expiry | `maxTTL` 10s | Expiry near 10s from write time |
| C | INSERT TTL 5s | `maxTTL` 10s | Expiry around 5s |
| D | INSERT TTL 30s | `maxTTL` 10s | Expiry does not exceed policy |
| E | UPSERT again with TTL 30s | `maxTTL` 10s | Verify deadline after new mutation |
| F | REPLACE preserve expiry | `maxTTL` 10s | Verify keep/change per server contract |
| G | TOUCH TTL 30s | `maxTTL` 10s | Verify deadline after touch |
| H | `@Document(expiry = 30)` via repository | `maxTTL` 10s | Server metadata reflects effective cap |
| I | No-TTL entity in another collection | No forced TTL | Document remains valid after test duration |
| J | Future `expiry(Instant)` | `maxTTL` 10s | Verify server constraint |

### 21.1. Writing Data via SDK

~~~java
import java.time.Duration;
import java.util.UUID;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.UpsertOptions;

String key = "max-ttl-it::" + UUID.randomUUID();

testCollection.upsert(
        key,
        JsonObject.create().put("kind", "ttl-test"),
        UpsertOptions.upsertOptions()
                .expiry(Duration.ofSeconds(30))
);
~~~

Then read metadata with `GetOptions.getOptions().withExpiry(true)` and compare against an acceptable time window. A good test uses unique keys, cleans up on failure, and never touches real user data.

### 21.2. Verifying After Document Expiration

Poll KV GET with a bounded deadline until the document is no longer valid, rather than calling `Thread.sleep(10000)` and asserting at an exact millisecond. Assert on logical deadlines, not disk usage.

### 21.3. Testing Policy Changes

If the goal is to verify the impact of **changing `maxTTL`**, create documents first, update the policy in the test environment, and observe again:

- Do pre-existing documents keep their old expiry metadata?
- How do post-change mutations apply the new policy?
- How does `preserveExpiry` interact?
- Are Query/indexes consistent with KV?
- Are there races with active writer workers?

This test may require cluster admin privileges; do not run it automatically against an uncontrolled shared environment.

## 22. Does Changing `maxTTL` Automatically Shorten Old Documents?

Do not assume changing an admin setting **immediately recalculates expiry metadata for every existing document**. A previously written document's expiry is stored state; whether the server applies the new policy to old documents or only to subsequent mutations depends on server version/operation.

To reliably transition retention from 30 days to 7 days, establish a data plan:

1. Identify which collections receive the new policy.
2. Decide whether existing documents keep old deadlines or must be shortened.
3. Choose a migration/batch job or server-supported administrative mechanism.
4. Avoid bulk updates that corrupt JSON content/CAS.
5. Track progress, retries/idempotency, and stopping criteria.
6. Monitor document-not-found rates and expiry metrics post-rollout.

**Never equate "changing `maxTTL`" with a completed mass-delete command.**

### 22.1. Changing Under Active Traffic

If thousands of service instances are writing to a keyspace, some mutations may apply the old policy and others the new one during rollout. Plan a testing and monitoring phase instead of expecting every document to snap to the same deadline simultaneously.

## 23. TTL and Physical Data Deletion Requirements

An expired document is treated as invalid for normal access, yet it is not necessarily physically erased from every replica, backup, snapshot, or log at that exact moment.

If an organization requires "deleting personal data after 30 days":

- Clarify the policy's definition of "delete."
- Evaluate expiry, server purge, replicas, and backup retention.
- Distinguish expired cache entries from business records requiring long-term storage.
- Check related data in downstream systems.
- Design proper auditing/monitoring without logging additional sensitive payloads.

**`maxTTL` is a data-lifecycle management tool, not complete proof of physical deletion or legal compliance.**

## 24. Performance and Operations When Setting `maxTTL`

Default lifetimes can reduce unnecessary long-lived documents, yet misconfiguration can also cause:

- Increased cache misses or document-not-found rates.
- Repeated cart/session recreation adding write load.
- Business data vanishing before being processed.
- Spikes in retry requests due to missing keys.
- UI/backend state divergence when a document expires early.
- Hard-to-diagnose issues when repositories and SDK send different expiries.

Monitor:

| Signal | Goal |
| --- | --- |
| Document-not-found by collection | Detect abnormal data expiration |
| KV read/write latency p95/p99 | Track Data service impact |
| Mutation timeout / ambiguous timeout | Avoid confusing timeouts with expiry |
| Query latency, index health | Separate query errors from TTL |
| TOUCH / GET-AND-TOUCH frequency | Prevent unintended extensions |
| Document counts and relevant expiry/purge metrics | Monitor lifecycle and resources |
| CAS conflicts | Detect concurrent updates |
| Expiry metadata vs. expected policy | Verify server and code constraints |

Never log passwords, access tokens, raw OTPs, or JSON containing sensitive data when diagnosing TTL.

## 25. Common Troubleshooting Matrix

| Symptom | Source to Check | Resolution |
| --- | --- | --- |
| Product expires despite no TTL on `@Document` | Collection/bucket `maxTTL` | Inspect effective policy, separate collections if needed |
| Cart TTL 30m yet vanishes after 10m | Shorter server `maxTTL` | Adjust policy under change control |
| OTP 5m expires after 2m | 2m `maxTTL` policy | Align security and functional requirements |
| `expiry = 0` yet document still vanishes | Non-zero `maxTTL` or other deletion | Check server policy and audits |
| TTL changes after switching collections | New collection has different effective `maxTTL` | Inspect mapping/keyspace |
| Repository works, SDK behaves wrong | SDK does not read `@Document` | Set explicit expiry options |
| UPSERT drops old TTL | Missing preserve or default reset | Test behavior and use preserve appropriately |
| TOUCH produces unexpected TTL | `maxTTL` or relative renewal | Inspect metadata after touch |
| Document expired yet disk hasn't dropped | Physical reclamation runs on separate cycle | Use metrics and KV checks |
| SQL++ does not see document | Query/index/keyspace/expiry | Check KV by key first |
| Changed `maxTTL` yet old data remains | No migration or different policy-application behavior | Verify version and design migration |
| Retry after timeout extends deadline | Reapplying relative TTL | Use a fixed deadline when needed |
| CAS mismatch | Another writer updated it | Re-read, bounded retry |
| Reactive save has no effect | Publisher not subscribed or error signal | Inspect subscription |

### 25.1. Decision Tree

~~~mermaid
flowchart TD
    A["Document expires unexpectedly"] --> B{"Correct bucket/scope/collection?"}
    B -- "No" --> C["Fix keyspace / mapping"]
    B -- "Yes" --> D["Read effective maxTTL policy"]
    D --> E{"Does actual mutation specify expiry?"}
    E -- "Yes" --> F["Check Duration / Instant / preserve"]
    E -- "No" --> G["Check default and update semantics"]
    F --> H["Read expiry metadata"]
    G --> H
    H --> I{"Does KV by key still exist?"}
    I -- "No" --> J["Check deadline / delete / race"]
    I -- "Yes" --> K["If SQL++ differs, check Query/index"]
~~~

## 26. Practice Scenario: Designing Policies for a Store

You are building `commerce-service` with:

~~~text
Bucket: commerce
Scope catalog:
  Collection products
  Collection campaigns
Scope checkout:
  Collection carts
  Collection otp_codes
  Collection orders
~~~

Business requirements:

- Products must persist until intentionally deleted.
- Carts live 30 minutes from the latest edit.
- OTPs live exactly 5 minutes from issuance and are not extended on reads.
- Campaigns expire at an announced date and time.
- Orders must be retained per a dedicated retention policy, without session TTL.
- Currently the bucket has a 24-hour `maxTTL`, while the `carts` collection has a different `maxTTL`.
- Some operations use `CouchbaseRepository`, others use SDK or reactive APIs.

**Questions:**

1. Why can a 24-hour bucket `maxTTL` be a problem for products/orders?
2. What must you check to know whether `products` and `orders` actually inherit the bucket policy?
3. If the cart SDK requests a 30m TTL yet expiry metadata shows ~10m, what should you check first?
4. Does `@Document(expiry = 300)` automatically create a 5-minute server `maxTTL`?
5. When updating an OTP's attempt count, why shouldn't you use a 5-minute TOUCH?
6. Why does GET returning not-found not prove physical erasure of the data?
7. Why can switching from a repository to the SDK change expiry even when the entity annotation stays unchanged?
8. Does changing `maxTTL` from 24 hours to 12 hours guarantee every old document immediately changes its deadline?
9. What problem can CAS protect against, and what can it not solve regarding `maxTTL`?
10. Design at least 4 integration tests to prove the policy on a new collection.

**Solution Outline:**

- Separate collections according to retention needs.
- Inspect bucket/collection policies and inheritance rules for the actual server version.
- Compare requested TTL against observed expiry metadata.
- Keep fixed deadlines for OTPs/campaigns without extending on retries.
- Test create/update/preserve/touch across the exact API paths used.
- Plan migrations and monitor old documents when changing `maxTTL`.

## 27. Production Checklist

- [ ] Inventoried expiration policies for all relevant buckets/collections.
- [ ] Confirmed server version and `maxTTL` inheritance/precedence rules.
- [ ] Distinguished server `maxTTL` from `@Document`/SDK option TTLs.
- [ ] Confirmed long-lived documents do not sit in keyspaces with short limits.
- [ ] Documented retention policy for every entity.
- [ ] Verified create and update across repository, template, and SDK paths.
- [ ] Did not treat `expiry = 0` as a guarantee of eternal existence.
- [ ] Established sound policies for `preserveExpiry` and TOUCH.
- [ ] Protected fixed deadlines from extension via retries/refreshes.
- [ ] Tested both `Duration` and `Instant` with proper units.
- [ ] Verified actual expiry metadata after mutations.
- [ ] Checked new keyspace policies whenever moving collections.
- [ ] Tested `maxTTL` in an isolated environment rather than modifying production.
- [ ] Planned migrations and reviewed old documents when changing `maxTTL`.
- [ ] Kept KV/Query timeouts, CAS, and transaction deadlines distinct from document TTL.
- [ ] Monitored document-not-found rates and appropriate server metrics.
- [ ] Did not treat TTL as proof of physical erasure from all replicas/backups.

## 28. Summary

**Bucket or collection default expiration is not a value decided by Spring Boot.** In Couchbase, server-side `maxTTL` policies can assign expiry to documents that do not specify their own TTL and cap lifetimes requested by the SDK/Spring Data. Furthermore, bucket/collection policy precedence, preserve behavior, and configuration changes must be verified against the **actual server version**.

`@Document(expiry = ...)` declares TTL in entity metadata; SDK `expiry(Duration/Instant)` passes a request from the mutation; `touch` modifies expiry; `preserveExpiry` asks to retain the old deadline. None of these mechanisms replace checking the keyspace policy and reading the **final expiry metadata** on the server.

Designing buckets/scopes/collections around clear retention policies, testing both create and update accurately, and managing `maxTTL` changes under control will keep your Spring Data Couchbase layer running smoothly alongside repositories, `CouchbaseTemplate`, SQL++, CAS, transactions, and reactive APIs without unexpected data expiration.
