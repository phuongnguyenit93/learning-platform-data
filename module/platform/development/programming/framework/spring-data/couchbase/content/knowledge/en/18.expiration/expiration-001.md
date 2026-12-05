# TTL, Expiration Time, and Non-Expiring Documents

## 1. Why Is It Important to Understand Document Lifetime Accurately?

In **Spring Data Couchbase** (module **SPRING_DATA_COUCHBASE**), a document can represent a product, a temporary shopping cart, a login session, a verification code, or a business record. Not all data should persist forever; however, setting the expiration time incorrectly can cause an application to lose data prematurely or retain sensitive data for too long.

This lesson belongs to the **Expiration** chapter. The focus is on distinguishing three concepts:

1. **TTL (Time To Live):** the duration for which a document remains valid starting from an expiry application timestamp.
2. **Absolute expiration time:** a specific point on the timeline, such as 00:00 UTC the next day.
3. **Non-expiring document:** no expiry is assigned at the document level, though it is still subject to bucket/collection policies and other deletion events.

This module covers building the data layer using document mapping, repositories, `CouchbaseTemplate`, and SQL++; using buckets/scopes/collections, indexes, CAS, transactions, and reactive APIs to ensure performance, consistency, and operability. Expiry is part of those decisions, **not merely a storage cleanup feature**.

After this lesson, you will be able to:

- Correctly explain the relationship between relative TTL and absolute expiration time.
- State when an expiry of 0 means no automatic expiration, and the limits of that conclusion.
- Distinguish expiry policies at the **document**, **collection**, and **bucket** levels.
- Use Couchbase Java SDK APIs to set, read, extend, preserve, or remove lifetimes.
- Understand how Spring Data's `@Document(expiry = ...)` affects an entity.
- Design use cases for sessions, carts, verification codes, and long-lived data.
- Avoid confusing TTL with CAS, connection timeouts, durable writes, transactions, and physical data erasure guarantees.

The examples are based on modern Couchbase Server, Couchbase Java SDK 3.x, and compatible Spring Data Couchbase/Spring Boot 3.x versions. Certain expiration rules—especially the `maxTTL` mechanism, value limits, and data types supported by the mapper—must be verified against the deployed server/SDK version.

## 2. Where Does Expiry Live in a Couchbase System?

An example keyspace:

~~~text
Cluster: commerce-cluster
└── Bucket: commerce
    ├── Scope: catalog
    │   └── Collection: products
    └── Scope: checkout
        ├── Collection: carts
        └── Collection: verification_codes
~~~

Documents have different policies:

| Document | Role | Example Policy |
| --- | --- | --- |
| `product::SKU-001` | Product information | No automatic expiry |
| `cart::u-42` | Temporary shopping cart | 30-minute TTL from the latest business write |
| `code::u-42` | One-time verification code | 5-minute TTL, not renewed on read |
| `campaign::BLACKFRIDAY` | Campaign with a scheduled end time | Expiry at a fixed absolute timestamp |
| `order::A100` | Order | Dedicated retention policy; do not apply login session TTL |

A Couchbase document is identified by **bucket, scope, collection, and document key**; its expiry metadata is a separate attribute from its JSON fields.

~~~mermaid
flowchart TD
    A["Document key + JSON content"] --> B["Document metadata"]
    B --> C["Expiry / expiration time"]
    C --> D{"Deadline reached?"}
    D -- "Not yet" --> E["Document is valid for access"]
    D -- "Reached" --> F["Document is considered expired"]
    F --> G["Cannot be read as a valid document"]
    F --> H["Physically cleaned up by server mechanisms"]
~~~

**Important:** *logical* expiration and the server's *physical* reclamation of storage resources do not necessarily happen at the exact same moment. Do not use TTL as a guarantee that data has been physically overwritten or deleted at a specific millisecond.

## 3. Relative TTL and Absolute Expiration Time

### 3.1. Relative TTL

Relative TTL expresses: "the document remains valid for another **N seconds/minutes/hours from the moment expiry is applied**."

For example, writing a cart at 10:00 with a 30-minute TTL:

~~~text
10:00  Upsert cart::u-42 with 30-minute TTL
10:15  Cart is still valid
10:30  Expiration deadline is reached
10:31  KV get should no longer treat this as an existing cart
~~~

This is the natural approach for sessions, caches, and carts when business policy allows renewal on events.

### 3.2. Absolute Expiration Time

Absolute expiration time expresses: "the document expires **at a specific timestamp**," regardless of when the user calls the API.

For example, a campaign must expire at 00:00 UTC on December 1:

~~~text
Created on 25/11  → expires 01/12 00:00 UTC
Updated on 29/11  → still expires 01/12 00:00 UTC
~~~

To preserve this semantics when rewriting, you must reuse the absolute timestamp or preserve the appropriate expiry metadata, rather than reapplying an equivalent relative TTL from the time of the update.

### 3.3. Comparison

| Criterion | Relative TTL | Absolute Expiry |
| --- | --- | --- |
| Representation in Java SDK | `Duration` | `Instant` |
| Meaning | Live for an additional duration | Expire at a fixed point in time |
| Suitable for | Sessions, caches, temporary carts | Campaigns, tokens with fixed end times |
| On update | May restart the clock if a new expiry is set | Can keep the fixed deadline when the proper expiry is used |
| Common mistake | Unintended renewal when calling `save` again | Timezone mismatch or wrong timestamp format |

**Use `java.time.Duration` and `java.time.Instant` instead of manually encoding raw seconds** whenever the API supports them. Some Couchbase protocols/versions have rules that interpret numeric expiry values around a 30-day threshold; the high-level SDK helps avoid error-prone manual conversions. When sending a raw numeric expiry through another API, you must understand the exact server rules for that version.

## 4. Distinguishing Expiry from Other Time Concepts

| Concept | Subject Being Bounded | Does It Delete the Document? |
| --- | --- | --- |
| Document TTL / expiry | Validity window of the document | Has a mechanism to invalidate the document |
| Connect timeout | Time to establish an SDK connection | No |
| KV timeout | Wait time for a key-based read/write | Does not delete the document itself |
| Query timeout | Wait time for a SQL++ query | No |
| HTTP request deadline | Processing budget for an API call | No |
| Transaction timeout | Execution budget for a transaction under transaction semantics | Not a TTL |
| CAS / `@Version` | Concurrency version of the document | Does not set a lifetime |

For example, a `get()` call failing with `TimeoutException` **does not mean** the document's TTL has expired. Conversely, an expired document may be reported by the SDK as not found under the KV contract, not necessarily throwing a separate "expired" exception.

## 5. Non-Expiring Documents: What Does Expiry = 0 Mean?

At the Couchbase expiration semantics level, **an expiry value of 0 typically indicates that no expiration deadline is set at the document level**. For a bucket/collection without a mandatory maximum TTL policy, such a document does not disappear automatically due to an expiry timer.

However, you must distinguish **no TTL** from **a guarantee of eternal existence**:

- The document can still be deleted by `remove()`, a transaction, business logic, a cleanup job, or an administrator.
- The bucket/collection can be deleted, or data may not be retained due to incidents or other operational policies.
- If the bucket or collection sets a **maximum TTL (maxTTL)**, the server can enforce an expiration even if the caller sends 0 or omits expiry.
- Backup, restore, replication, and retention policies are separate concerns; they cannot be inferred from a value of 0.

**Business example:** products in a catalog should exist until modified or deleted by business workflows. If the collection is configured with a 24-hour maxTTL, merely omitting expiry in the SDK is **not enough** to keep products long-term. You must verify the server policy.

### 5.1. Are Omitting Expiry and Setting Expiry to 0 Always Identical?

You should not assume they always produce identical results across **all** operations:

- **New insert:** if expiry is omitted, the server applies the effective default/`maxTTL` policy.
- **Mutation on a document that currently has a TTL:** some mutations may reset expiry to "no document-level expiry" (still subject to maxTTL), unless **preserve expiry** is enabled.
- **Touch or get-and-touch:** the intent of the API is to change expiry; omitting expiry is not an equivalent option.
- **Different mapping/transaction APIs:** may manage metadata differently; each write path must be verified.

When designing a document that truly needs to live long-term, **define the policy in both the server and the code** rather than relying solely on defaults.

## 6. Bucket-Level and Collection-Level Expiry Policies

Couchbase can provide **maxTTL** at the bucket and/or collection level depending on the version and configuration. This is a server-side policy that can impose an upper bound on the lifetime of data within that scope.

~~~mermaid
flowchart TD
    A["Application writes document"] --> B["Requested expiry in SDK / Spring Data"]
    C["Bucket / Collection maxTTL policy"] --> D["Server determines effective expiry"]
    B --> D
    D --> E["Actual expiry metadata of the document"]
    E --> F["KV / Query observe validity"]
~~~

| Scenario | What to Check |
| --- | --- |
| No `maxTTL`, document expiry = 0 | Typically does not auto-expire |
| `maxTTL` set, client does not specify expiry | Server may apply a lifetime per policy |
| Client requests TTL longer than `maxTTL` | Server limit may shorten the effective TTL |
| Client requests TTL shorter than `maxTTL` | Shorter TTL can be used if policy allows |
| Bucket and collection have different configurations | Precedence/inheritance must be verified for the server version |

**Design example:** do not place 5-minute verification codes and non-TTL products in the same collection with a 5-minute maxTTL. If the server policy forces every document in the collection to expire early, product entities can be lost unexpectedly.

Typically, you should separate collections with very different retention/expiry needs or align on an appropriate maxTTL policy. Choosing a bucket/scope/collection affects not only mapping and indexing, but also data operations.

### 6.1. Where to Check the Actual Configuration?

The `maxTTL` setting is a **server configuration**, not part of `spring.data.couchbase.bucket-name` and not automatically generated from `@Document`. Check it via the admin UI, cluster management tools, or administrator-permitted APIs on the **exact bucket and collection**.

Do not invent a property name like `spring.data.couchbase.max-ttl` and assume Spring Boot will provision a server expiry policy. Connection/mapper properties are not server resource provisioning tools.

## 7. Setting Relative TTL with the Couchbase Java SDK

Couchbase Java SDK 3.x provides operation options such as `UpsertOptions` with `expiry(Duration)`.

~~~java
import java.time.Duration;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.UpsertOptions;

// carts is a Collection handle pointing to commerce.checkout.carts.
JsonObject cart = JsonObject.create()
        .put("userId", "u-42")
        .put("itemCount", 2);

carts.upsert(
        "cart::u-42",
        cart,
        UpsertOptions.upsertOptions()
                .expiry(Duration.ofMinutes(30))
);
~~~

This operation requests a 30-minute TTL for the document according to SDK semantics and server policy. If the collection has a shorter `maxTTL`, you need to observe the actual effective expiry.

Reading by key:

~~~java
var result = carts.get("cart::u-42");
System.out.println(result.contentAsObject().getInt("itemCount"));
~~~

If the TTL has elapsed and the document is no longer valid, `get` will not return content as an existing document; the application must handle `DocumentNotFoundException` according to business logic.

### 7.1. Do `insert` and `upsert` Share the Same TTL API?

Mutation methods such as `insert`, `upsert`, and `replace` have their own option classes. When business logic requires expiry, choose the options class for the **exact operation** instead of assuming the entire SDK shares a single `MutationOptions` object.

Example of creating a one-time code:

~~~java
import java.time.Duration;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.InsertOptions;

// verificationCodes is a Collection handle.
verificationCodes.insert(
        "code::u-42",
        JsonObject.create().put("hash", "stored-hash-value"),
        InsertOptions.insertOptions().expiry(Duration.ofMinutes(5))
);
~~~

This is an example of storing a **hash** for a verification code instead of storing the raw verification code. A 5-minute expiry limits how long the data remains valid, but it does not replace attempt limits, rate limiting, and invalidating/deleting used codes.

## 8. Setting Absolute Expiration Time with `Instant`

Suppose a promotional campaign ends at exactly 00:00 UTC on December 1, 2026. Regardless of when the document is written, the expiry must remain a fixed timestamp.

~~~java
import java.time.Instant;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.UpsertOptions;

Instant campaignEndsAt =
        Instant.parse("2026-12-01T00:00:00Z");

campaigns.upsert(
        "campaign::WINTER",
        JsonObject.create().put("name", "Winter"),
        UpsertOptions.upsertOptions().expiry(campaignEndsAt)
);
~~~

`Instant` represents a point in time in UTC, independent of the user's display timezone. Do not pass a local time string without an offset and assume the server interprets it as UTC.

### 8.1. Converting Business Time to `Instant`

If the business requires ending at 23:59:59 in the Vietnam timezone, first express that timezone using Java's date-time API:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant endExclusive = LocalDate.of(2026, 12, 1)
        .atStartOfDay(businessZone)
        .toInstant();
~~~

Here, `endExclusive` means: **the start of December 1 in Vietnam**, so data is only valid before that moment if business policy uses a half-open interval. Expressing an exclusive end timestamp often avoids off-by-one-second boundary bugs.

### 8.2. Watch Out for Clocks and Precision

Document expiry is typically handled with second-level resolution/representation in the protocol and metadata; do not rely on nanosecond precision from `Instant` for security design. Clock synchronization (NTP), timezones, and the server's time of applying expiry must be part of operational procedures.

If the client creates an `Instant` that is already in the past, the document may expire immediately or very soon. For deadlines that might already have passed, validate business input before writing.

## 9. The 30-Day Rule in Certain Expiry Representations

When working at the **wire protocol level or with APIs that accept raw numeric values**, Couchbase has historically used a magnitude-based rule to interpret expiration, often cited around the **30-day** threshold: short duration values are interpreted as relative seconds, whereas large values may be interpreted as an absolute Unix timestamp.

Because this mechanism can vary across Server versions, APIs, and SDKs:

- Avoid manually converting "45 days" into a number of seconds and passing it to a raw API without checking the semantics.
- With the Java SDK, use `Duration.ofDays(45)` if you want "45 days from write time," or `Instant` if you want an absolute schedule.
- When using SQL++, REST, or a low-level library, verify how that specific API interprets expiry instead of inferring from SDK examples.
- Do not assume every modern Couchbase version still processes values under the exact same legacy rule.

**Practical takeaway:** expressing intent with a typed temporal class is clearer than using an unannotated integer.

## 10. Updating Documents: Resetting, Preserving, and Extending TTL

This is the most common source of bugs. A document is initially written with a 30-minute TTL. After 20 minutes, a service updates a field. What happens to the expiry after the update?

The answer depends on the **mutation operation**, **options**, and **server policy**:

1. **Reset / set a new expiry:** if the mutation applies a new 30-minute TTL, the document can live for another 30 minutes from the update.
2. **Preserve expiry:** the old expiration metadata is retained; the document still expires at the original deadline.
3. **Omit expiry on a replacement operation:** depending on the API, the TTL may be reset to 0 at the document level and then subjected to server `maxTTL`.
4. **Touch:** explicitly changes the expiry without modifying the JSON content.

~~~mermaid
sequenceDiagram
    participant S as Service
    participant C as Couchbase Collection
    S->>C: 10:00 upsert TTL = 30 min
    Note over C: Original deadline 10:30
    S->>C: 10:20 replace, preserveExpiry = true
    Note over C: Keeps deadline 10:30
    S->>C: If a new 30-min TTL is set at 10:20
    Note over C: New deadline may be 10:50
~~~

The right design depends on the business case:

- **Verification codes:** never let an arbitrary metadata update extend a code by another 5 minutes.
- **Active shopping carts:** can be extended by 30 minutes after a meaningful interaction event.
- **Campaigns:** must keep their absolute expiration timestamp, even when content is edited.
- **Non-TTL documents:** must know `maxTTL` and `save`/`replace` behavior to avoid applying an unintended expiration.

### 10.1. Preserving Expiry on `replace`

Some SDK mutation options allow `preserveExpiry(true)`:

~~~java
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.ReplaceOptions;

// products is a configured Collection handle.
products.replace(
        "product::SKU-001",
        JsonObject.create().put("name", "Updated product"),
        ReplaceOptions.replaceOptions().preserveExpiry(true)
);
~~~

This example illustrates `preserveExpiry`: the document must already exist, and the JSON after `replace` becomes the entire new content. In production code, you should not replace a multi-field document with JSON containing only `name` if you want to keep other fields; read and build the full content or use the appropriate sub-document API.

**CAS:** to avoid overwriting another request's changes, a `replace` operation may need the CAS from a prior read. Preserving expiry only keeps expiration metadata; **it does not handle write conflicts**.

### 10.2. Extending a TTL with `touch`

The SDK supports changing the expiration time of an existing document:

~~~java
import java.time.Duration;

carts.touch("cart::u-42", Duration.ofMinutes(30));
~~~

This operation typically does not alter JSON content, but **changes the expiration metadata**. It fits sliding sessions or shopping carts when business rules require renewal upon interaction.

You can also use `getAndTouch` to combine reading and extending:

~~~java
var cartResult = carts.getAndTouch(
        "cart::u-42",
        Duration.ofMinutes(30)
);
~~~

**Do not call `touch` unconditionally on every request.** For sessions, consider load, security, genuine user activity, idle timeout requirements, and absolute maximum lifetime limits.

### 10.3. Sliding TTL and Absolute Maximum Lifetime

A login session may have two rules:

- Idle timeout: expires after 20 minutes of inactivity.
- Absolute lifetime: at most 8 hours from issuance, regardless of activity.

If you only call `touch(..., Duration.ofMinutes(20))` repeatedly, the session can live indefinitely while the user stays active. To enforce both, the application needs to store `issuedAt`/`absoluteDeadline` in business data or an appropriate session management mechanism, and only extend up to the **earlier** of the two deadlines.

~~~text
issuedAt:            09:00
absoluteDeadline:    17:00
lastActivity:        16:50
idleDeadline:        17:10
effectiveExpiry:     17:00
~~~

This is a security/retention decision, not merely an SDK syntax question.

## 11. Reading Expiry Metadata to Verify Reality

You should not merely look at the argument passed during a write and guess what expiry a document has. You need to verify the **effective expiry** after `maxTTL` policy and mutations are applied.

Couchbase Java SDK supports requesting expiry metadata when performing `get`, via the corresponding option in supported versions:

~~~java
import com.couchbase.client.java.kv.GetOptions;

var result = carts.get(
        "cart::u-42",
        GetOptions.getOptions().withExpiry(true)
);

result.expiryTime().ifPresent(expiry ->
        System.out.println("Expiry (UTC): " + expiry)
);
~~~

In this example, `expiryTime()` returns an optional value per the SDK API; if no expiry metadata is returned or the document has no expiry, do not guess a timestamp. You must understand the meaning of `Optional.empty()` for your SDK version and operation conditions.

Note that reading expiry metadata may involve extra overhead or specific API requirements. Avoid enabling this option on every production KV read just to log expiration times.

### 11.1. Testing Across Time Boundaries

When testing TTL, distinguish:

- **T0:** write the document and receive a successful mutation result.
- **T1:** read before the expected expiry time.
- **T2:** observe once the server considers the document expired.
- **T3:** check server reclamation of physical storage (if that is truly an operational objective).

A test that merely "sleeps for 5 seconds and checks disk usage" does not prove TTL is applied correctly; purge and resource accounting run on their own schedule.

## 12. Expiry in Spring Data Couchbase Entity Mapping

If TTL is a **fixed policy for an entity type**, Spring Data Couchbase can express it directly on the `@Document` annotation.

Example of a session document that expires based on static configuration:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document(expiry = 900) // 900 seconds = 15 minutes in supported mapping.
@Scope("checkout")
@Collection("sessions")
public class LoginSessionDocument {

    @Id
    private String id;

    private String userId;

    private String deviceId;

    protected LoginSessionDocument() {
    }

    public LoginSessionDocument(
            String id, String userId, String deviceId) {
        this.id = id;
        this.userId = userId;
        this.deviceId = deviceId;
    }

    public String getId() { return id; }
    public String getUserId() { return userId; }
    public String getDeviceId() { return deviceId; }
}
~~~

The annotations play distinct roles:

- `@Document(expiry = 900)`: declares a static expiry policy in Spring Data mapping, in seconds per the annotation contract in the corresponding version.
- `@Id`: the document key.
- `@Scope` and `@Collection`: selects the scope and collection within the bucket configured for Spring Data.
- The default bucket is determined by `spring.data.couchbase.bucket-name`, not by `@Document(expiry)`.

Repository:

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface LoginSessionRepository
        extends CouchbaseRepository<LoginSessionDocument, String> {
}
~~~

With a proper configuration, `repository.save(session)` uses the entity's mapping metadata to execute the mutation. **Do not infer** that every raw SDK operation or every SQL++ update automatically reads the `@Document` annotation: this annotation belongs to the Spring Data mapping pipeline.

### 12.1. Dynamic Per-Document TTL and `@Expiry`

Some business cases cannot use a single fixed TTL value for every session. Spring Data Couchbase provides a mechanism to declare dynamic expiry using a property annotated with `@Expiry` in supported versions.

Principles:

- Verify the package import, property data type, units, and precedence rules relative to `@Document(expiry = ...)` for the Spring Data version in use.
- Do not mix an integer representing "remaining seconds" with "Unix epoch seconds" if the mapper expects a different representation.
- Define whether `save` means *extend*, *keep the old deadline*, or *set a fixed deadline* according to business policy.
- If the mapper does not provide the exact level of control needed, use the appropriate SDK API or `CouchbaseTemplate`, while keeping mapping responsibilities clear.

**Do not assume every field named `expiresAt` becomes expiry metadata.** A JSON property holding a timestamp is just business data unless code or the mapper actively turns it into the document's expiry.

### 12.2. Documents That Need to Persist Long-Term

Example of `ProductDocument` with no expiry configured:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
public class ProductDocument {

    @Id
    private String id;

    private String sku;

    private String name;

    // Constructors and accessors per actual mapping.
}
~~~

This indicates no static TTL is set on the annotation. It **does not override** a bucket/collection `maxTTL` policy. Check the server if non-expiration is truly required.

## 13. Access via `CouchbaseTemplate` and Repositories: Watch the Write Path

Spring Data provides an entity-level abstraction, while the Couchbase Java SDK still governs expiry behavior against the server. When choosing an API, ask explicitly **who sets the mutation's TTL**.

| API | Where Does the Expiry Policy Come From? |
| --- | --- |
| `repository.save(entity)` | Entity mapping metadata, Spring Data configuration, and server policy |
| `CouchbaseTemplate` entity operations | Mapping, options supported by the API, and server policy |
| SDK `collection.upsert(..., UpsertOptions)` | `expiry(Duration/Instant)` and server maxTTL |
| SDK `collection.replace(..., ReplaceOptions)` | Specified expiry or preserve behavior and maxTTL |
| SDK `touch` / `getAndTouch` | New expiry specified by the touch operation |
| SQL++ `UPDATE` | SQL++/Server expiration syntax and behavior; does not automatically read Java annotations |

An application might use a repository to create a session and then the SDK to update it. If the SDK update does not preserve expiry, the document can live longer or shorter than expected.

**Design recommendation:** choose one primary write path per entity type or standardize the expiry policy at the service/repository abstraction. When mixing APIs is necessary, write integration tests proving that expiration behaves as intended.

### 13.1. SQL++ and Document Expiry

A query searches data via the Query service and indexes; it is not a way to define default entity TTL. Expired documents should not be treated as valid for business logic simply because backend storage has not yet purged all physical traces.

Example product query:

~~~sql
SELECT p.sku, p.name
FROM `commerce`.`catalog`.`products` AS p
WHERE p.sku = "SKU-001";
~~~

A query on a collection needs a secondary index matching the predicate/plan. A KV `get(id)` does not need a similar secondary index. When testing expiry, start with KV by ID to isolate TTL bugs from Query service or index bugs.

### 13.2. Indexes Do Not Set Document Expiration Times

Creating an index on `sku`, `userId`, or other fields does not determine TTL. Expiry is document metadata/lifecycle. If you need to find records **about to expire** using SQL++, you can store an appropriate business field `expiresAt` to query against, but that **does not automatically replace expiry metadata**. You must keep both sources of truth synchronized if you use both.

## 14. Consistency, CAS, and Transactions When Documents Near Expiration

Expiry interacts with write contention in several ways.

### 14.1. TTL and CAS Are Two Independent Conditions

CAS (*Compare-And-Swap*) checks the document version during an update. TTL controls how long the document remains alive. Both can be used together:

1. Request A reads the cart and receives a CAS value.
2. Request B updates the cart and changes the CAS value.
3. Request A attempts a replace with the stale CAS and may be rejected.
4. Meanwhile, the cart may also expire, causing the next operation to hit document-not-found.

A CAS mismatch error is **different** from document expired. The system must decide whether to re-read, create a new cart, return a conflict, or abort based on business semantics.

Spring Data `@Version` provides optimistic locking for supported mapping operations; it does not set TTL and does not prevent a document from expiring.

### 14.2. Ambiguous Mutations and Expiration

If an `upsert` setting a TTL fails with `AmbiguousTimeoutException`, the client cannot know whether the mutation succeeded. Do not immediately retry with a fresh 30-minute TTL if the business requires a fixed deadline: retrying can **unintentionally extend the lifetime**.

With an absolute deadline, reusing the same `Instant` on retry preserves the intended deadline. For sessions/carts, define clearly when renewing TTL is allowed; do not let a retry policy decide the lifetime.

### 14.3. TTL Is Not a Transaction Scheduler

A running transaction should not rely on a document expiring at the exact moment of commit as a work-coordination mechanism. Expiration time, transaction timeout, and commit/rollback policies are distinct contracts.

If business logic requires "confirm order only before the inventory-hold deadline," check the deadline in business logic and use transactions/CAS or an appropriate reservation mechanism; do not rely solely on TTL as an absolute synchronization lock across concurrent requests.

## 15. TTL and Reactive Applications

Spring Data Couchbase includes `ReactiveCouchbaseRepository` and `ReactiveCouchbaseTemplate`; the Java SDK provides a reactive API. They still operate on the same Couchbase Server expiry metadata.

Reactive SDK example creating a cart with a 30-minute TTL:

~~~java
import java.time.Duration;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.UpsertOptions;
import com.couchbase.client.java.kv.MutationResult;
import reactor.core.publisher.Mono;

Mono<MutationResult> mutation = carts.reactive().upsert(
        "cart::u-42",
        JsonObject.create().put("itemCount", 2),
        UpsertOptions.upsertOptions()
                .expiry(Duration.ofMinutes(30))
);
~~~

Notes:

- Simply creating a `Mono` does not mean the mutation has executed; a subscriber is required per Reactor rules.
- A new subscription or retry may issue a new mutation and thus **reset the relative TTL** if the code re-creates the request.
- Canceling a subscription does not prove the server has not written or extended the document.
- `Mono.timeout(...)` bounds the reactive pipeline, **not** the document TTL.
- In reactive WebFlux, avoid calling `block()` on an event-loop thread to wait for a document to expire.

The reactive API does not change 0-expiry semantics, `maxTTL`, or absolute deadlines; it only changes how the application represents and orchestrates operations.

## 16. Business Design: Which Expiry Should You Choose?

| Data Type | Policy Pattern | Pitfall to Avoid |
| --- | --- | --- |
| OTP code / reset token | Short TTL, non-sliding on read | Extending the code on every verification attempt |
| User session | Idle TTL and possibly absolute lifetime | Unlimited sliding beyond security limits |
| Shopping cart | TTL based on meaningful activity | Retries or background saves accidentally refreshing the deadline |
| Temporary lock / lease | Short TTL combined with ownership token and fencing if needed | Trusting TTL as an infallibly safe distributed lock |
| Cache document | TTL per cache policy | Confusing cache miss with loss of the source of truth |
| Campaign | Absolute end timestamp | Content updates altering the deadline |
| Product | No TTL, intentional deletion | Placing in a collection with a short maxTTL |
| Order / audit | Retention per specific regulation | Using a short TTL without backup/archival |

Some business requirements mandate **deleting data after N days** to satisfy retention policies. TTL can be one enforcement layer, but if the goal is guaranteed physical deletion for legal compliance, you also need to evaluate purge, backups, replicas, snapshots, logs, and data governance processes. **Do not claim TTL alone satisfies all data deletion requirements.**

## 17. Verifying TTL Through Testing and Observability

A good TTL test must be strict without expecting instant physical cleanup.

### 17.1. Minimal Test Scenario

Create a dedicated test document in a collection with a known `maxTTL`, using a short TTL such as 3 seconds:

~~~java
import java.time.Duration;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.UpsertOptions;

String id = "ttl-test::unique-id";

testCollection.upsert(
        id,
        JsonObject.create().put("purpose", "expiry-test"),
        UpsertOptions.upsertOptions()
                .expiry(Duration.ofSeconds(3))
);
~~~

Checks:

1. Read immediately after writing: the document exists.
2. Read expiry metadata if the SDK supports it and you need to know the deadline.
3. After passing the deadline with a reasonable buffer, **poll with a timeout bound** until `get` reports not found.
4. Do not simply run `Thread.sleep(3000)` and assert that the server must reclaim disk at that exact moment.
5. Delete any leftover test data if the scenario fails and the document still exists.

If the test must run reliably in CI, use bounded deadlines/polling, unique keys, and isolated test data. Avoid using real documents or uncontrolled long sleeps.

### 17.2. Testing the Difference Between Resetting and Preserving TTL

Scenario:

~~~text
T0:  Upsert with 10-second TTL
T+3: Replace with preserveExpiry=true
T+7: Read; still exists
T+12: Read; expired (with buffer)
~~~

Then contrast this with a `replace` that explicitly sets a new 10-second TTL at T+3, expecting the logical deadline to shift. Write assertions according to your actual SDK/server version's behavior rather than assuming every update path preserves expiry.

### 17.3. Testing Non-Expiring Documents

Create a document with **no expiry** in a collection confirmed not to enforce a `maxTTL`. Read it after a period longer than the TTL of other test documents and verify it still exists. Do not run this test inside a collection with a `maxTTL` and conclude the SDK cannot create long-lived documents.

### 17.4. Observability in Production

You should track expired document counts via appropriate monitoring/server metrics, document-not-found rates by keyspace, mutation errors, KV latency, and business alerts related to sessions/carts. Never log OTP codes, tokens, sensitive data, or secrets while debugging.

## 18. Common Mistakes and How to Handle Them

| Symptom | Cause to Investigate | Appropriate Action |
| --- | --- | --- |
| Document disappears sooner than configured TTL | Bucket/collection `maxTTL` is shorter | Check server policy and expiry metadata |
| Document lives longer than expected | Save/update resets or extends TTL | Check mutation options and `@Document`/`@Expiry` mapping |
| Document is unreadable, yet disk usage has not dropped | Logical expiry differs from physical cleanup | Check purge/compaction mechanisms and server metrics |
| `get` reports not found immediately after write | TTL too short, deadline in the past, or wrong keyspace | Check `Instant`, clocks, and bucket/scope/collection |
| Expiry is 0, yet the document still expires | Server `maxTTL` policy | Check bucket/collection and configuration precedence |
| `touch` extends session forever | Missing absolute lifetime | Cap with a business deadline |
| SQL++ query does not find the document | Document expired or query/index issue | Check KV by ID first, then Query/index |
| Retry after timeout changes TTL | Repeating a relative TTL | Use an absolute deadline or appropriate idempotent policy |
| Document overwritten when updating expiry | Missing CAS/optimistic locking | Combine with CAS/`@Version` under contention |
| TTL test is occasionally flaky | Testing right at the boundary without buffer | Poll with a deadline, synchronize clocks, and use unique keys |
| App uses both SDK and repository for the same entity | Write paths have different expiry semantics | Standardize policy and write integration tests |

### 18.1. A Diagnostic Flow

~~~mermaid
flowchart TD
    A["Document disappears or persists unexpectedly"] --> B{"Correct bucket/scope/collection?"}
    B -- "No" --> C["Fix mapping or SDK handle"]
    B -- "Yes" --> D{"What is server maxTTL?"}
    D --> E{"What did the latest mutation do?"}
    E --> F["Set Duration / Instant"]
    E --> G["Preserve expiry"]
    E --> H["Reset / touch / save"]
    F --> I["Read expiry metadata + check clocks"]
    G --> I
    H --> I
    I --> J{"Is KV by key still valid?"}
    J -- "No" --> K["Check if deadline already passed"]
    J -- "Yes" --> L["If SQL++ differs, check Query/index"]
~~~

This sequence separates **expiry policy issues** from **mapping/keyspace issues** and **SQL++ query issues**.

## 19. Scenario Exercise: Cart, OTP, and Products

An e-commerce application has:

~~~text
Bucket: commerce
Scope: catalog
  Collection: products
Scope: checkout
  Collection: carts
  Collection: verification_codes
~~~

Requirements:

- OTP codes expire 5 minutes after issuance, and must not be extended when the user enters a wrong code.
- Shopping carts expire 30 minutes after the latest cart modification activity.
- Products persist until explicitly deleted by business logic.
- A campaign ends at exactly 00:00 UTC on December 1, 2026.
- The operations team accidentally set a 10-minute `maxTTL` on the `products` collection.

**Questions:**

1. Use `Duration` or `Instant` for each case? Explain.
2. If updating a note inside the OTP after 3 minutes, is resetting the 5-minute TTL allowed?
3. When the user opens the cart without editing it, do you extend the TTL? What policy drives that decision?
4. Why can't you guarantee products persist long-term merely by omitting `@Document(expiry)`?
5. If the campaign is updated on November 29, how do you keep the scheduled deadline intact?
6. How should CAS/`@Version` be combined when two devices update the cart concurrently?
7. Why must a mutation that fails with an ambiguous timeout not automatically retry with a new relative TTL?
8. Design a test that separates KV expiry from SQL++ index latency.

**Guided Answers:**

- OTP: `Duration.ofMinutes(5)` only at issuance; subsequent updates must preserve the old deadline or use a stored absolute expiry.
- Cart: `Duration.ofMinutes(30)` on defined renewal events; if there is an absolute lifetime, take the earlier of the two limits.
- Product: omit TTL on the mapper **and** remove/adjust the inappropriate `maxTTL` on the server.
- Campaign: `Instant.parse("2026-12-01T00:00:00Z")` and preserve that timestamp on updates.
- CAS: prevents overwriting updates when multiple devices edit the same document; TTL must still be handled independently.
- Retry: must preserve deadline intent/idempotency and verify the mutation outcome when uncertain.
- Test: write a dedicated key, read via KV before and after the deadline with a buffer, then check SQL++ separately if needed.

## 20. Design and Operations Checklist

- [ ] Every entity type has a TTL or "no TTL" policy defined in business terms.
- [ ] Relative `Duration` and absolute `Instant` are clearly distinguished; no arbitrary numeric epochs are used.
- [ ] Bucket and collection `maxTTL` settings are verified in the target environment.
- [ ] Behavior of `save`, `upsert`, `replace`, `touch`, and `preserveExpiry` is known for the version in use.
- [ ] Update mutations do not accidentally refresh TTL on OTPs or campaigns.
- [ ] Sliding-TTL sessions enforce an absolute lifetime when required by policy.
- [ ] Effective expiry metadata is verified rather than trusting passed arguments alone.
- [ ] Long-lived documents do not reside in collections with a short enforced `maxTTL`.
- [ ] CAS/`@Version` is evaluated separately from expiry under concurrent updates.
- [ ] Mutation retries handle ambiguous timeouts and idempotency.
- [ ] TTL tests use dedicated keys, buffer time, and deadline-bounded polling.
- [ ] TTL is not relied upon as the sole guarantee for physical erasure, backup retention, or data compliance.
- [ ] KV, SQL++/indexes, and reactive APIs are verified separately when combined in business workflows.

## 21. Summary

**Relative TTL** describes a remaining lifetime duration; **absolute expiry** describes a fixed point in time; **expiry = 0** typically means no document-level deadline is set, though it remains subject to `maxTTL` policies and other deletion operations. Logical expiration also does not mean data is immediately removed physically from all storage locations.

In Spring Data Couchbase, you can configure a static TTL via `@Document(expiry = ...)` and use appropriate mapping/SDK mechanisms for dynamic expiry. The Couchbase Java SDK expresses intent clearly with `Duration` and `Instant`, while allowing updates via `touch` or keeping the original deadline with `preserveExpiry` on supported mutations.

Most importantly, **define the business semantics of document updates up front**: extend, preserve, or reset the deadline. When combined properly with buckets/scopes/collections, repositories/`CouchbaseTemplate`, SQL++ indexes, CAS, transactions, and reactive APIs, TTL becomes a reliable lifecycle management tool rather than a source of hard-to-diagnose expiration bugs.
