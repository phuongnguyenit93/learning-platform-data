# Relative TTL and Absolute Expiration Timestamps

## 1. Both Mean "Expire," Yet They Express Two Different Intents

In **Spring Data Couchbase**, a document can carry metadata specifying its expiration time (expiry). Once the deadline passes, Couchbase treats the document as no longer valid to be read as existing data. However, saying "keep the document for 30 minutes" and saying "keep the document until 17:00 on January 1" do not express the same policy.

- **Relative TTL (Time To Live)**: lives for an additional duration after an expiry-assigning operation executes.
- **Absolute expiration timestamp (absolute expiry)**: becomes invalid at a fixed point on the timeline.

This distinction matters when an application has retries, multiple entity saves, background jobs, promotional schedules, OTP codes, or renewable carts. If an operation repeats a relative TTL, it can **push the deadline farther into the future**; if an operation reuses the same absolute deadline, the final cutoff remains fixed.

This lesson belongs to the **Expiration** chapter of the **SPRING_DATA_COUCHBASE** module. The module focuses on building the data access layer with document mapping, `CouchbaseRepository`, `CouchbaseTemplate`, and SQL++; and covers bucket/scope/collection layout, indexes, TTL, CAS, transactions, and reactive APIs to ensure performance, consistency, and operability.

After this lesson, you will be able to:

1. Explain via a timeline the difference between relative TTL and absolute expiry.
2. Use `java.time.Duration` and `java.time.Instant` with the right semantics in the Couchbase Java SDK.
3. Convert deadlines in a business timezone into unambiguous UTC timestamps.
4. Avoid pitfalls with second units, the 30-day rule in low-level APIs, and Unix timestamps.
5. Decide when to **extend**, **preserve**, or **omit TTL** on updates.
6. Design safe expiry across retries, CAS, transactions, repositories, and reactive flows.
7. Verify effective expiry in the presence of `maxTTL`, clock drift, or race conditions.

The examples follow the **Spring Boot 3.x, Spring Data Couchbase 5.x, Couchbase Java SDK 3.x** style. Interpretation of raw numeric expiry, mapping APIs, and `maxTTL` policies varies by version; verify them against your exact deployed artifacts/server.

## 2. Time Model of a Document

An example keyspace:

~~~text
Bucket: commerce
├── Scope: catalog
│   └── Collection: campaigns
└── Scope: checkout
    ├── Collection: carts
    ├── Collection: otp_codes
    └── Collection: reservations
~~~

A document consists of a key, content, and metadata, which includes expiry:

~~~text
Document key: cart::u-42
Content:
  { "userId": "u-42", "itemCount": 2 }

Metadata:
  CAS: ...
  expiry: a point in time or no expiry
~~~

**Key takeaway:** Couchbase stores and enforces the **effective expiration state of the document**; a relative TTL is simply how a caller **requests generating** an expiration point at the moment the operation executes. Once applied, "add 30 minutes" resolves to a specific deadline.

~~~mermaid
flowchart LR
    A["Mutation request"] --> B{"Expiry type?"}
    B -- "30-minute Duration" --> C["Compute deadline from application time"]
    B -- "Fixed Instant" --> D["Keep absolute timestamp"]
    C --> E["Server determines effective expiry"]
    D --> E
    F["Bucket/collection maxTTL"] --> E
    E --> G["Document expires per metadata"]
~~~

Do not confuse expiry with `kvTimeout`, `queryTimeout`, or transaction timeout: those three limits control **how long to wait for work**, not directly how long a document lives.

## 3. What Is Relative TTL?

Relative TTL takes the form "starting from when expiry is assigned, live for N more time units." Java represents it with `Duration`.

For example, at 10:00 the application creates a cart with a 30-minute TTL.

~~~text
10:00   Write cart::u-42 with 30-minute TTL
10:15   Cart has not expired
10:29   Cart has not expired
10:30   Expected expiry timestamp
10:31   Cart is considered invalid
~~~

If at 10:20 the application **intentionally resets a 30-minute TTL** when the user updates the cart, the deadline shifts to 10:50:

~~~text
10:00 ─────── 10:20 ───────────────────── 10:50
  │             │                           │
  │             └─ Reapply 30-minute TTL ──┘
  └─ Original deadline: 10:30
~~~

Thus, relative TTL typically suits:

- Active temporary shopping carts.
- Caches with a lifetime from write time.
- Sessions with an **idle timeout** when policy permits renewal.
- Intermediate data that only needs to persist for a span after creation/modification.

### 3.1. When Should Relative TTL Be Used?

Choose relative TTL when the business rule is truly defined as a **distance from an event**: "30 minutes after the last cart update" or "2 hours after the cache entry was created."

Do not automatically extend after **every** read. "30 minutes after the last edit" differs from "30 minutes after the last view." A normal `get(id)` call is not a `touch`; if a service automatically calls `touch` after reads, you have changed the business policy.

## 4. What Is an Absolute Expiration Timestamp?

Absolute expiry expresses "the document expires **at an exact specified point in time**," regardless of when the application creates or modifies content.

For example, a campaign must end at `2027-01-01T00:00:00Z`:

~~~text
2026-12-20   Create campaign
2026-12-29   Edit description
2026-12-31   Edit campaign name
2027-01-01
00:00 UTC     Deadline unchanged
~~~

The appropriate Java representation is `Instant`. Each update must pass **the same deadline** or preserve the already-set expiry metadata.

Absolute expiry suits:

- OTP codes expiring exactly 5 minutes after issuance, not extended on invalid attempts.
- Reservations expiring at a time already confirmed to the user.
- Campaigns with a pre-announced end date and time.
- Sessions with an **absolute maximum lifetime**.
- Documents with a contractual or calendar-based termination time.

### 4.1. Comparison Table

| Question | Relative TTL | Absolute Expiry |
| --- | --- | --- |
| Clear Java type | `Duration` | `Instant` |
| Input data | 30 minutes | `2027-01-01T00:00:00Z` |
| Reference point | Time when TTL is applied | Predefined deadline |
| On later retry | May push deadline farther | Preserves deadline if reusing same `Instant` |
| On content edit | Must decide whether to refresh TTL | Usually keeps the same deadline |
| Timezone need | Not needed for a pure duration | Needed if deadline comes from a local calendar |
| Risk | Unintended sliding TTL | Wrong clock/timezone, deadline in the past |

**Neither choice is universally better for all document types.** The choice must come from business rules, not which API takes fewer lines of code.

## 5. Using `Duration` in the Couchbase Java SDK

Example creating a cart in `commerce.checkout.carts`:

~~~java
import java.time.Duration;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.UpsertOptions;

// carts is a Collection handle pointing to commerce.checkout.carts.
JsonObject content = JsonObject.create()
        .put("userId", "u-42")
        .put("itemCount", 2);

carts.upsert(
        "cart::u-42",
        content,
        UpsertOptions.upsertOptions()
                .expiry(Duration.ofMinutes(30))
);
~~~

When the operation succeeds, the relative expiry request has been sent to the server. The actual lifetime may be bounded by bucket/collection `maxTTL`. This example does not create Couchbase resources automatically; the keyspace and access permissions must already exist.

### 5.1. Other APIs That Can Set Relative TTL

Example creating a verification code only if the key does not already exist:

~~~java
import java.time.Duration;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.InsertOptions;

verificationCodes.insert(
        "otp::u-42",
        JsonObject.create().put("hash", "hash-placeholder"),
        InsertOptions.insertOptions()
                .expiry(Duration.ofMinutes(5))
);
~~~

`insert` and `upsert` have different semantics: `insert` rejects an existing key, whereas `upsert` can replace content. For one-time codes, choose keys and regeneration strategies according to idempotency and duplicate-issuance prevention requirements; **TTL does not replace rate limiting, used-code checks, or secret protection**.

### 5.2. `Duration.ofDays(1)` Does Not Mean "End of Day"

`Duration.ofDays(1)` is 24 hours. If a user creates an order at 18:00 today, applying a 24-hour TTL expires it at 18:00 tomorrow, **not** 00:00 tomorrow.

For "end of day" or "start of next period," compute using a calendar date and timezone, then convert to `Instant`.

## 6. Using `Instant` for a Fixed Deadline

Example of a campaign expiring at 00:00 UTC on January 1, 2027:

~~~java
import java.time.Instant;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.UpsertOptions;

Instant campaignDeadline =
        Instant.parse("2027-01-01T00:00:00Z");

campaigns.upsert(
        "campaign::NEW_YEAR",
        JsonObject.create().put("name", "New Year"),
        UpsertOptions.upsertOptions()
                .expiry(campaignDeadline)
);
~~~

Advantage: if the application needs to update content on December 29, the stored deadline can be passed back **unchanged**. There is no need to "calculate remaining minutes" and add them on each retry, which easily drifts with wait time.

### 6.1. Computing the Deadline from Issuance Time

Example of an OTP expiring exactly 5 minutes from **issuance**, not from the last rewrite:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

Clock clock = Clock.systemUTC();

Instant issuedAt = Instant.now(clock);
Instant expiresAt = issuedAt.plus(Duration.ofMinutes(5));
~~~

Store `expiresAt` as business data if needed for reconciliation, and use **that exact `expiresAt`** when setting expiry metadata.

When retrying or updating failed attempt counts, reuse the stored deadline variable/timestamp; **do not call `Instant.now().plus(5m)` again** to compute a new deadline.

### 6.2. Pre-Write Conditions

An `Instant` in the past or too close to now can cause the document to become invalid immediately or live only briefly. When issuing a code or session, the service should verify:

- The deadline has not already passed.
- The duration is valid per product policy.
- Application clocks are reliably synchronized.
- The deadline is not shifted by retries.
- Server `maxTTL` does not shorten the lifetime unexpectedly.

## 7. Local Timezones and UTC Timestamps

For example, a product offered in Vietnam has a promotion ending at the **start of January 1, 2027 in Vietnam time**. You must convert the calendar date using `ZoneId`:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant endExclusive = LocalDate.of(2027, 1, 1)
        .atStartOfDay(zone)
        .toInstant();
~~~

The resulting timestamp is **2026-12-31T17:00:00Z**, different from `2027-01-01T00:00:00Z`.

| Requirement | Corresponding UTC Timestamp |
| --- | --- |
| 00:00 on Jan 1, 2027 in Vietnam (UTC+7) | 17:00 on Dec 31, 2026 UTC |
| 00:00 on Jan 1, 2027 UTC | 07:00 on Jan 1, 2027 in Vietnam |
| Live 24 hours from write time | Depends on write time; not tied to a calendar date |

In regions with DST, "start of tomorrow" especially must not be guessed by adding exactly 24 hours. Using `LocalDate`, `ZoneId`, and `Instant` states the contract clearly.

### 7.1. Storing the Deadline in JSON and Metadata

A document might store:

~~~json
{
  "campaignId": "NEW_YEAR",
  "endsAt": "2026-12-31T17:00:00Z",
  "status": "ACTIVE"
}
~~~

However, the JSON field `endsAt` **does not automatically become** expiration metadata. Code must set `UpsertOptions.expiry(instant)`, use a supported mapping mechanism, or execute the corresponding server operation.

If both a JSON field and expiry metadata are kept, align the source of truth, update strategy, and retry conditions. The JSON field helps with querying/display, while server metadata determines document expiration.

## 8. Why Do Some APIs Mention a 30-Day Threshold?

When using **raw integer expiry values** in certain Couchbase protocols/APIs, the historical rule is commonly described as:

- Short positive values (up to about 30 days in seconds) may be interpreted as **relative** seconds.
- Positive values above the threshold may be interpreted as an **absolute Unix timestamp**.
- A value of 0 typically means **no document-level expiry**, subject to `maxTTL`.

The commonly cited threshold is **30 × 24 × 60 × 60 = 2,592,000 seconds**. This is a **warning about low-level/legacy numeric representations**, not advice to write manual branching logic in a modern Java application.

### 8.1. Mistake When Converting Seconds Manually

~~~java
// Avoid manually passing an ambiguous number of seconds to a raw API.
long fortyFiveDaysInSeconds = Duration.ofDays(45).getSeconds();
~~~

A raw API may interpret the large number as a timestamp near the 1970 epoch instead of "45 days from now." The consequence can be immediate expiration or severe skew.

**How to prevent it:** use semantic overloads such as `expiry(Duration.ofDays(45))` or `expiry(Instant)` supported by your Couchbase Java SDK version. When communicating over REST/SQL++ or another API, confirm the expiry contract and any changes in your **actual server/SDK version**.

### 8.2. Do Not Use Millisecond Timestamps Instead of Seconds

Unix timestamps come in two common resolutions:

- `Instant.getEpochSecond()`: seconds since the Unix epoch.
- `Instant.toEpochMilli()`: milliseconds since the Unix epoch.

They are not interchangeable in the same numeric parameter. If a raw API expects seconds and you pass milliseconds, the timestamp will be wildly off. Prefer `Instant` so you do not have to manage units manually.

## 9. When Does a Document Have No Expiry?

A product document may be designed **not to auto-expire**. At the Couchbase level, an expiry of 0 is typically used to indicate no document-level lifetime.

However, **no TTL** does not mean **immortal**:

1. The document can be deleted via `remove` or business workflows.
2. The bucket, scope, or collection can be deleted.
3. The server may have a maximum TTL policy at the bucket/collection level.
4. Data can be affected by backup/restore and other operational procedures.
5. Expiry does not guarantee physical erasure from all replicas at a given instant.

If `products` must be retained long-term while the collection enforces a one-day `maxTTL`, omitting the `expiry` attribute in Java is **not enough** to guarantee retention.

### 9.1. "Omitting Expiry" Differs from "Preserve Expiry"

A mutation that omits expiry **must not be assumed to preserve the old deadline**. Some replace/upsert operations may reset expiry metadata or fall back to server `maxTTL`, whereas the **preserve expiry** option explicitly requests keeping the existing deadline.

Distinction table:

| Intent | Expression |
| --- | --- |
| No document-level deadline | Expiry = 0 when server/policy allows |
| Live N more minutes | Relative `Duration` |
| Expire at a fixed time | Absolute `Instant` |
| Keep old deadline on content edit | `preserveExpiry(true)` when supported by API |
| Refresh deadline due to valid activity | `touch` or mutation setting a new expiry |

Do not lump all five intents under "set TTL."

## 10. `maxTTL` Policy Can Alter the Effective Deadline

Couchbase Server can configure a maximum TTL on a bucket or collection depending on version. When writing a document, the effective expiry reflects **request + server policy**.

~~~mermaid
flowchart TD
    A["Application requests expiry"] --> C["Couchbase Server"]
    B["Bucket/Collection maxTTL"] --> C
    C --> D["Effective expiry metadata"]
    D --> E["KV / SQL++ operations observe document"]
~~~

Examples:

| Desired Application Expiry | Server `maxTTL` | What to Verify |
| --- | --- | --- |
| Cart 30 minutes | No shorter limit | ~30 minutes if request applies it properly |
| Cart 30 minutes | Collection `maxTTL` 10 minutes | May expire after 10 minutes |
| Campaign ends month-end | Collection `maxTTL` 1 week | May expire before the event deadline |
| Product no TTL | Bucket enforces `maxTTL` 1 day | Long-term persistence not guaranteed |
| OTP 5 minutes | `maxTTL` 1 hour | 5-minute TTL can still hold |

Exact rules on application, inheritance, or precedence between bucket and collection `maxTTL` must be confirmed against your **actual server version and keyspace configuration**. `@Document` cannot override a server constraint.

### 10.1. Place Documents in Appropriate Collections

It is usually better design to separate collections by expiry policy:

~~~text
commerce.catalog.products        → no short TTL enforced
commerce.checkout.carts          → activity-based TTL allowed
commerce.checkout.otp_codes      → very short TTL
commerce.catalog.campaigns       → absolute deadline
~~~

Do not place long-lived products and OTPs in the same collection with a 5-minute `maxTTL` just because they belong to the same service.

## 11. Updates Can Shift the Deadline

Suppose an OTP is created at 10:00 with a 10:05 deadline. At 10:03 the user enters a wrong code and the application needs to record the attempt count.

~~~mermaid
sequenceDiagram
    participant App as Checkout Service
    participant CB as Couchbase
    App->>CB: 10:00 create OTP, deadline 10:05
    Note over CB: Fixed deadline
    alt Reapply 5-minute relative TTL
      App->>CB: 10:03 update, TTL 5 min
      Note over CB: Deadline may drift to 10:08
    else Preserve expiry or reuse original Instant
      App->>CB: 10:03 update, preserve/deadline 10:05
      Note over CB: Still expires 10:05
    end
~~~

For OTPs, "incrementing the failed-attempt counter" is **not an event allowed to extend the lifetime**. Keeping the deadline is a business safety requirement, not just a performance option.

### 11.1. Preserving Expiry in the SDK on Update

`ReplaceOptions` example:

~~~java
import com.couchbase.client.java.kv.ReplaceOptions;

verificationCodes.replace(
        otpId,
        completeUpdatedJson,
        ReplaceOptions.replaceOptions().preserveExpiry(true)
);
~~~

`preserveExpiry(true)` requests retaining the old expiration if supported by the API/server. `completeUpdatedJson` must contain the full document content because `replace` overwrites the entire document; do not mistake it for a single-field patch.

**CAS is a separate concern:** if two requests concurrently update the OTP failed-attempt count, use CAS or optimistic locking to prevent lost updates. Preserving expiry does not prevent conflicts on its own.

### 11.2. Sliding TTL via `touch`

Suppose a user edited the cart and business rules grant a 30-minute extension:

~~~java
import java.time.Duration;

carts.touch(
        "cart::u-42",
        Duration.ofMinutes(30)
);
~~~

`touch` updates expiry metadata without rewriting JSON content. Call it only where business logic allows. Calling it every time the user *views* the cart rather than *edits* it changes the policy from "30 minutes after the last edit" to "30 minutes after any interaction."

## 12. Relative TTL with Retries and Ambiguous Mutation Outcomes

A write operation may time out even though the server already executed the mutation. With `AmbiguousTimeoutException`, the application **cannot be sure** whether the write succeeded.

The problem with relative TTL:

~~~text
10:00:00   Send OTP mutation with 5-minute TTL
10:00:01   Client receives no response → ambiguous timeout
10:00:04   Retry with 5-minute TTL
10:05:04   New deadline may be later than intended issuance deadline
~~~

By contrast, if every attempt uses the same `Instant deadline = issuedAt + 5m`, retries do not shift the deadline.

### 12.1. Compute-Deadline-Once Pattern

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.UpsertOptions;

Clock clock = Clock.systemUTC();
Instant issuedAt = Instant.now(clock);
Instant expiresAt = issuedAt.plus(Duration.ofMinutes(5));

// expiresAt is computed ONCE for this issuance flow.
verificationCodes.upsert(
        otpKey,
        JsonObject.create()
                .put("hash", otpHash)
                .put("issuedAt", issuedAt.toString())
                .put("expiresAt", expiresAt.toString()),
        UpsertOptions.upsertOptions().expiry(expiresAt)
);
~~~

If a retry is needed, **reuse `expiresAt` and the business identity** rather than generating a different deadline. This pattern alone does not solve two writers concurrently issuing codes; add insert/upsert semantics, idempotency keys, and CAS/transactions as required by the problem.

### 12.2. Distinguishing Read Retries from Write Retries

Key-based reads can typically be retried on transient errors within a reasonable overall deadline. Writes that cause side effects require checking:

- Is the mutation **business-idempotent**?
- Is the document key fixed or regenerated on every retry?
- Could the previous attempt already have been applied?
- Must the deadline remain fixed or is extension allowed?
- Must state/CAS be re-read before retrying?

Do not stack retries across the SDK, service layer, and HTTP gateway without an overall bound.

## 13. Sessions with Both Idle TTL and Hard Deadline

A login session often requires **two limits**:

- Idle TTL: e.g., 20 minutes from the latest valid interaction.
- Absolute lifetime: at most 8 hours from issuance, regardless of user activity.

Repeatedly calling `touch(Duration.ofMinutes(20))` could keep the session alive indefinitely. The correct policy takes the **earlier deadline**.

~~~text
issuedAt:           09:00
hardDeadline:       17:00
lastActivity:       16:50
idleDeadline:       17:10
effectiveDeadline:  17:00
~~~

A testable Java helper using `Clock`:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

static Instant nextSessionExpiry(
        Instant issuedAt,
        Duration idleTtl,
        Duration absoluteLifetime,
        Clock clock) {

    Instant now = Instant.now(clock);
    Instant idleUntil = now.plus(idleTtl);
    Instant absoluteUntil = issuedAt.plus(absoluteLifetime);

    return idleUntil.isBefore(absoluteUntil)
            ? idleUntil
            : absoluteUntil;
}
~~~

This function only computes the deadline. The service must verify the session has not already expired before extending it, and apply the effective `Instant` with the appropriate operation. **Never reset `issuedAt` on refresh** if that field enforces the hard deadline.

### 13.1. Why Is `Clock` Useful?

Calling `Instant.now()` directly everywhere makes tests depend on the system clock. With `Clock.fixed(...)`, you can prove a session at 16:50 is not extended past 17:00:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock testClock = Clock.fixed(
        Instant.parse("2027-01-01T16:50:00Z"),
        ZoneOffset.UTC
);
~~~

All input timestamps in the test must use the same time basis. This test verifies business calculations; **it does not replace expiry integration tests against Couchbase Server**.

## 14. Spring Data `@Document(expiry)` and Version Boundaries

When expiry is simple and uniform across an entire entity class, Spring Data Couchbase can use a static TTL:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;

@Document(expiry = 900) // Typically: 900 seconds
public class ShortLivedSessionDocument {

    @Id
    private String id;
    private String userId;

    protected ShortLivedSessionDocument() {
    }

    public ShortLivedSessionDocument(String id, String userId) {
        this.id = id;
        this.userId = userId;
    }

    public String getId() { return id; }
    public String getUserId() { return userId; }
}
~~~

In supported releases, `expiry` in the annotation is a static number of **seconds** used by the Spring Data mapper under that version's contract.

However, this annotation **does not directly express a different `Instant` per document**. If the policy is "each OTP expires exactly 5 minutes after issuance, without extending on updates," verify create/update mapping and dynamic expiry capabilities.

Some Spring Data Couchbase versions have features around **expiry expressions** or the `@Expiry` annotation. Property names, SpEL syntax, return types, and precedence over static `expiry` must be confirmed in the Javadoc/artifact of the version in use. Do not assume those features exist in every Spring Data Couchbase release.

### 14.1. API Selection Table

| Need | Typically Suitable API | Things to Watch |
| --- | --- | --- |
| Every session shares a 15-min TTL | `@Document(expiry = 900)` | Check whether mapper updates extend it |
| TTL per config/instance | Spring Data dynamic expiry if supported by version | Verify type/units and precedence |
| Create cart with relative TTL | SDK `UpsertOptions.expiry(Duration)` | Does not auto-apply entity mapping |
| Campaign fixed deadline | SDK `UpsertOptions.expiry(Instant)` | Check timezone and past deadlines |
| Keep deadline on edit | SDK `preserveExpiry(true)` if operation supports it | Does not replace CAS |
| Extend after activity | SDK `touch(Duration)` or equivalent API | Can create sliding TTL |
| Long-lived document | Omit document-level expiry | Still check server `maxTTL` |

`CouchbaseRepository`/`CouchbaseTemplate` can use entity mapping; SDK operations on `Collection` do not read annotations automatically. If the system combines multiple write paths, establish a unified expiry policy at the business layer.

## 15. When Refactoring Code from Repository to SDK

Suppose code previously used:

~~~java
sessionRepository.save(session);
~~~

After refactoring, a developer uses:

~~~java
sessions.upsert(
        session.getId(),
        JsonObject.create().put("userId", session.getUserId())
);
~~~

If the entity had `@Document(expiry = 900)`, **the raw SDK operation knows nothing about that annotation**. Actual lifetimes can change after refactoring, especially if the SDK upsert omits expiry on an existing document.

When changing access paths, re-evaluate:

1. JSON encoding and mapping metadata.
2. `@Version`/CAS to prevent lost updates.
3. Whether relative or absolute expiry is used.
4. Preserve/reset semantics on upsert/replace.
5. Keyspace `maxTTL`.
6. Whether reactive or transaction operations follow the new path.

Do not treat refactoring from a repository to the SDK as merely a performance tweak; it can alter **data lifecycle semantics**.

## 16. Reading Expiry Metadata: Verify Instead of Guessing

After a mutation, the Java SDK can request expiry metadata on read:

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

`withExpiry(true)` requests metadata per supported SDK APIs; `expiryTime()` returns an optional value in SDK 3.x releases providing this API. If no value is present, read the specific version's API contract and document state rather than guessing a deadline.

**Useful checks:**

- For relative TTL: compare expiry metadata against `writeTime + Duration`, with tolerance.
- For absolute expiry: compare against the **chosen `Instant`**.
- On preserve update: verify before/after deadlines match (within API precision).
- On touch: verify the timestamp shifted per policy.
- When server has `maxTTL`: verify how the cap is enforced.

Do not enable reading expiry metadata on every production request just for logging; use it in tests, diagnostics, or when business logic genuinely requires it.

## 17. Testing with Mock Clocks and Real Couchbase

Separate **time-logic unit tests** from **server-metadata integration tests**.

### 17.1. Unit Tests Without a Server

Example confirming a fixed OTP deadline:

~~~java
import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class ExpiryPolicyTest {

    @Test
    void absoluteDeadlineDoesNotMoveWithRetry() {
        Instant issuedAt = Instant.parse("2027-01-01T10:00:00Z");
        Instant expiresAt = issuedAt.plus(Duration.ofMinutes(5));

        Instant retryAt = Instant.parse("2027-01-01T10:01:00Z");

        assertThat(expiresAt)
                .isEqualTo(Instant.parse("2027-01-01T10:05:00Z"));

        // retryAt must not be used to issue a new deadline.
        assertThat(retryAt.plus(Duration.ofMinutes(5)))
                .isNotEqualTo(expiresAt);
    }
}
~~~

This test only verifies calculations and policy. It does not prove the SDK/server executed expiration.

### 17.2. Integration Tests with a Dedicated Collection

A scenario:

1. Generate a unique key, e.g. `expiry-it::UUID`.
2. Upsert with `Duration.ofSeconds(5)`.
3. Read `expiryTime()` to confirm it is near `now + 5s`.
4. Attempt a replace with `preserveExpiry(true)` and verify the old deadline remains intact.
5. For another key, upsert with a fixed `Instant` sufficiently far in the future.
6. Read metadata after the mutation and compare with `Instant` within appropriate tolerance.
7. After the deadline plus a buffer, perform bounded polling until KV no longer finds the document.
8. Ensure leftover test data is cleaned up if the test fails.

Test mutation example:

~~~java
import java.time.Duration;
import java.util.UUID;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.UpsertOptions;

String id = "expiry-it::" + UUID.randomUUID();

testCollection.upsert(
        id,
        JsonObject.create().put("kind", "relative-test"),
        UpsertOptions.upsertOptions()
                .expiry(Duration.ofSeconds(5))
);
~~~

**Do not assert to the exact millisecond.** TTL has its own resolution and processing mechanics; test scheduling and client/server clocks also introduce skew. Prefer tolerance ranges and bounded polling to reduce flaky tests.

### 17.3. Deliberately Testing `maxTTL`

To prove `maxTTL` behavior, you must know the exact test bucket/collection configuration. You cannot conclude it from a single Java entity. Never modify production keyspace `maxTTL` settings just to run tests.

## 18. SQL++, Indexes, and Expired Documents

Spring Data Couchbase supports derived queries and `CouchbaseTemplate` executing SQL++. When a document has logically expired, the application should not treat it as valid simply because backend storage has not finished reclaiming physical data.

However, a query returning no document **is not sole proof that TTL has expired**. It could fail due to Query service issues, indexes, or scan consistency.

Example campaign query:

~~~sql
SELECT c.name
FROM `commerce`.`catalog`.`campaigns` AS c
WHERE META(c).id = "campaign::NEW_YEAR";
~~~

If business logic needs to check the existence/expiry of **a known key**, KV `get(id)` is a more direct check than SQL++ and requires no secondary index.

### 18.1. Deadline Fields Can Support Searching

If you store `expiresAt` as a JSON field, you can use SQL++ to query campaigns nearing expiration once an appropriate index exists. However, the JSON field only supports business queries; **it does not replace expiry metadata** unless code writes both accurately.

## 19. CAS, Transactions, and Reactive Near Deadlines

### 19.1. CAS and `@Version`

Two clients may update the same cart or OTP concurrently. CAS (Compare-And-Swap) or Spring Data `@Version` helps prevent lost updates through supported APIs. Expiry and CAS have distinct roles:

- **CAS** determines whether another writer modified the document since it was read.
- **Expiry** determines how long the document remains valid.
- **Timeout** indicates a request did not finish within its budget, not that the document expired.

A document can expire between read and replace, leading to not-found. Do not turn that into an unconditional creation mutation if business rules require rejecting an expired session or reservation.

### 19.2. Transactions and Deadlines

Document lifetime **is not** a transaction timeout. Do not use TTL as a mechanism to automatically commit or roll back a transaction at an exact timestamp.

If business logic requires holding inventory until a deadline before confirming an order, validate state and deadline during mutations or transactions, combining CAS/fencing as needed. TTL assists with cleanup; it does not replace business-logic validity checks.

### 19.3. Reactive Also Supports Relative and Absolute Expiry

The reactive SDK uses the same operation options:

~~~java
import java.time.Instant;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.UpsertOptions;
import reactor.core.publisher.Mono;

Instant fixedDeadline = issuedAt.plusSeconds(300);

Mono<?> write = verificationCodes.reactive().upsert(
        otpKey,
        JsonObject.create().put("hash", otpHash),
        UpsertOptions.upsertOptions().expiry(fixedDeadline)
);
~~~

Creating a `Mono` does not mean the write has executed; a subscription is required. `Mono.timeout(...)` bounds pipeline execution time; it does **not** set document TTL. Retries/resubscriptions can repeat the mutation, so computing an `Instant` outside the pipeline is helpful when the deadline must remain fixed.

Cancellation also does not guarantee a mutation already sent to the server is rolled back. For ambiguous outcomes, use idempotency and reconciliation.

## 20. Common Mistakes

| Symptom | Cause to Investigate | Approach |
| --- | --- | --- |
| OTP extended after failed attempt | Update reapplies relative TTL | Use fixed `Instant` or preserve expiry |
| Campaign ends 7 hours off | Confusing UTC with Vietnam time | Use `ZoneId` and convert to `Instant` |
| 45-day document disappears early | Raw numeric expiry parsed as epoch | Use high-level `Duration`/`Instant` API |
| Document with no TTL still expires | Server `maxTTL` | Check bucket/collection policy |
| Update loses old deadline | Mutation did not preserve | Use preserve or appropriate absolute timestamp |
| Document lives longer than expected | Retry/touch/save extended it | Inspect timeline and operation path |
| Metadata differs from annotation value | Mapper/version or `maxTTL` | Read actual expiry, review pipeline |
| Only SDK path has wrong TTL | SDK does not read `@Document` | Pass explicit expiry options |
| SQL++ misses it while KV still has it | Index/query consistency or keyspace | Diagnose SQL++ separately |
| Transaction fails near deadline | Transaction deadline differs from document TTL | Handle transaction contract separately |
| Expiry test is flaky | Checking right at millisecond boundary | Use `Clock` and polling with tolerance |
| Retries write multiple records | Missing idempotency/CAS | Choose stable keys and reconcile |

## 21. Scenario Exercise

An ordering application has:

~~~text
commerce.checkout.carts
commerce.checkout.otp_codes
commerce.checkout.reservations
commerce.catalog.campaigns
~~~

Requirements:

1. Cart expires 30 minutes after the latest valid cart edit.
2. OTP expires 5 minutes after issuance and is not extended on wrong attempts.
3. Reservation is valid only until **17:00 on Jan 1, 2027 Vietnam time**.
4. Campaign expires **00:00 UTC on Jan 1, 2027**.
5. Collection `carts` has a 10-minute `maxTTL`; other collections have suitable policies.
6. The system retries on mutation timeouts and occasionally switches from repositories to the SDK.

**Questions:**

- Which data fits `Duration`? Which must use `Instant`?
- What is the UTC timestamp for the reservation? Does it match the campaign timestamp?
- Why might a cart not live for 30 minutes even when code passes `Duration.ofMinutes(30)`?
- If retrying an OTP after 60 seconds, what goes wrong if a new relative TTL is used?
- When updating OTP attempt counts, choose `preserveExpiry(true)` or reset TTL? Why?
- If `@Document(expiry = 300)` was applied via a repository but writes move to the SDK, what must be revisited?
- Which SDK verification method isolates TTL issues from SQL++ index issues?
- Does CAS solve the bug of an accidentally extended deadline? If not, what does it solve?

**Guided Answers:** carts use relative TTL, though a 10-minute `maxTTL` can cap effective lifetime; OTP uses a fixed deadline; reservation 17:00 on Jan 1, 2027 Vietnam time corresponds to **2027-01-01T10:00:00Z**; campaign is **2027-01-01T00:00:00Z**, a 10-hour difference. CAS protects concurrent updates rather than preserving deadlines. To verify, read expiry metadata on the right collection and test updates/retries.

## 22. Pre-Deployment Checklist

- [ ] Every entity is clearly classified under relative TTL, absolute deadline, or no TTL.
- [ ] Relative TTL is extended only by permitted business events.
- [ ] Absolute expiry is computed once per business action and reused on retries.
- [ ] Time values have explicit units; no raw epoch guesses are passed.
- [ ] Local deadlines are converted to `Instant` with the proper `ZoneId`.
- [ ] `Duration.ofDays(1)` is not used in place of "end of calendar day" unless policy specifies 24 hours.
- [ ] Bucket/collection `maxTTL` is verified in target environments.
- [ ] `@Document(expiry)` unit/version semantics are understood and not bypassed by direct SDK writes.
- [ ] Update paths clearly specify reset, preserve, or touch.
- [ ] Mutation retries account for `AmbiguousTimeoutException` and idempotency.
- [ ] Sliding sessions enforce a hard deadline when required by business rules.
- [ ] CAS/`@Version` handles concurrent updates without substituting for TTL.
- [ ] Transaction deadlines and KV/Query timeouts are kept separate from document expiry.
- [ ] Unit tests use `Clock.fixed` and integration tests inspect `expiryTime()`.
- [ ] Logical expiry is not treated as immediate physical erasure across all replicas/backups.

## 23. Summary

**Relative TTL** uses `Duration` to express how much longer a document lives from an expiry-setting operation; **absolute expiry** uses `Instant` to express when a document expires on the timeline. Even for the same retention requirement, choosing the wrong temporal type can accidentally extend a document's lifetime, especially across updates or retries.

The Couchbase Java SDK lets you express both intents with the corresponding expiry options; Spring Data Couchbase provides static TTL mapping such as `@Document(expiry = ...)` and version-dependent advanced mechanisms. Actual lifetimes remain subject to server `maxTTL` policies and mutation behavior.

By choosing policies based on business rules, using explicit timestamps, checking metadata, and properly combining CAS, transactions, SQL++ indexes, and reactive APIs, a system can manage data lifecycles consistently without confusing document expiration with request timeouts.
