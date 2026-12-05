# Preserving, Overriding, or Refreshing Expiration on Write

## 1. The Problem: Updating Content Without Unintentionally Changing the Deadline

In **Spring Data Couchbase**, a document has expiration (expiry) metadata independent of its JSON content. When an application updates a field, increments OTP attempt counts, modifies a shopping cart, or updates a session, the write operation can simultaneously **preserve, override, or refresh expiry**. This is a business-correctness decision, not merely an SDK parameter.

For example, an OTP code is issued at 10:00 and expires at 10:05. The user enters a wrong code at 10:03. If the service records the failure counter using a mutation that applies a fresh 5-minute TTL, the code could survive until 10:08—violating the original policy. Conversely, for a shopping cart expiring "30 minutes after the latest edit," refreshing the TTL after a cart edit is the desired behavior.

This lesson belongs to the **Expiration** chapter of the **SPRING_DATA_COUCHBASE** module. The module covers document mapping, repositories, `CouchbaseTemplate`, SQL++, buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs to ensure performance, consistency, and operability.

**Objectives:**

1. Distinguish the three expiry strategies on write: **preserve, override, and refresh**.
2. Use Couchbase Java SDK options such as `ReplaceOptions`, `UpsertOptions`, `preserveExpiry`, and `touch` APIs.
3. Understand the difference between operations through the Spring Data mapper and direct SDK/SQL++ mutations.
4. Keep deadlines fixed across retries while handling CAS conflicts and documents expiring between read and write.
5. Read expiry metadata to verify actual behavior, taking server-side `maxTTL` into account.
6. Design tests, monitoring, and TTL upgrade/migration strategies.

Examples target compatible **Spring Boot 3.x, Spring Data Couchbase 5.x, and Couchbase Java SDK 3.x**. API signatures and expiry-preservation behavior must be verified against your actual SDK/server version.

## 2. Three Policies That Must Be Named Explicitly

For the same OTP document expiring at 10:05, the service rewrites its content at 10:03:

| Policy | Action on Expiration | Deadline After Write | Business Example |
| --- | --- | --- | --- |
| **Preserve** | Keep existing expiry metadata unchanged | Still 10:05 | OTPs, password reset tokens, fixed-deadline reservations |
| **Override** | Set a specific new expiration timestamp | E.g., 10:04 or 10:10 | Shortening or approved extension per business decision |
| **Refresh** | Set a new relative TTL from the operation time | If 5 minutes, around 10:08 | Sliding-TTL carts/sessions |

~~~mermaid
sequenceDiagram
    participant App as Service
    participant CB as Couchbase
    App->>CB: 10:00 create OTP with expiry 10:05
    Note over CB: Initial deadline = 10:05
    alt Preserve
      App->>CB: 10:03 write failedAttempts and preserve expiry
      Note over CB: Deadline = 10:05
    else Override with Instant
      App->>CB: 10:03 write new deadline 10:04
      Note over CB: Deadline = 10:04
    else Refresh with 5-minute Duration
      App->>CB: 10:03 rewrite relative TTL
      Note over CB: Deadline = ~10:08
    end
~~~

Override is the broader concept: setting a new timestamp can shorten or extend the deadline. Refresh is a specific form of override where the new deadline is **recomputed from an event**. The APIs may look similar, but **business permission** to extend differs from permission merely to edit content.

## 3. Distinguishing Expiry Metadata from JSON Content

Example:

~~~json
{
  "userId": "u-42",
  "failedAttempts": 2,
  "issuedAt": "2026-11-25T10:00:00Z",
  "expiresAt": "2026-11-25T10:05:00Z"
}
~~~

This is the JSON content of `otp::u-42` in `commerce.checkout.otp_codes`. The `expiresAt` field serves business logic or display; **it does not automatically become** server expiration metadata. If a system stores both a JSON field and expiry metadata, it must ensure:

- `issuedAt`/`expiresAt` are not inadvertently recomputed on retries or saves.
- Mutations set actual expiry via SDK options or the Spring Data mapper.
- When server `maxTTL` shortens the effective lifetime, the application does not keep advertising a later deadline if doing so would cause harm.
- Logically expired data is not treated as still valid simply because storage has not reclaimed all space yet.

Example keyspace:

~~~text
Cluster commerce-cluster
└── Bucket commerce
    └── Scope checkout
        ├── Collection otp_codes
        ├── Collection carts
        └── Collection reservations
~~~

The bucket, scope, and collection must exist before operating on them. Choosing the wrong keyspace can look like an expiry bug because `get(id)` reports document not found.

## 4. Default Mutation Behavior Is Not a Promise to Preserve

One of the most common mistakes is assuming `replace(id, json)` or `upsert(id, json)` **without passing expiry** means "keep the old expiry." In Couchbase mutations, unless a preserve mechanism is explicitly enabled, expiry may be reset to 0 at the document level or subjected to the server's default/`maxTTL` policy.

| Operation | What to Understand |
| --- | --- |
| New `insert` | No prior deadline to preserve; choose TTL on creation |
| `upsert` without expiry | May create or overwrite content; do not assume preserve by default |
| `replace` without expiry | May reset the old deadline per operation/server semantics |
| `replace` with `preserveExpiry(true)` | Explicitly expresses intent to preserve expiry metadata |
| `replace` with `expiry(Duration/Instant)` | Explicitly expresses intent to set a new expiry |
| `touch` | Changes expiry metadata without changing JSON |
| `getAndTouch` | Reads while changing expiry; not read-only |
| `repository.save(entity)` | Mapping/version may apply the entity's TTL |
| SQL++ `UPDATE` | Does not automatically read Java annotations; verify SQL++ semantics |

Distinguish **no expiry** (typically 0 at the document level) from **preserve expiry** (keeping the existing deadline). They differ even when the document currently has only a few seconds left before expiration.

## 5. Preserving the Deadline with `preserveExpiry(true)`

Couchbase Java SDK 3.x has `ReplaceOptions` supporting `preserveExpiry` in applicable versions:

~~~java
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.ReplaceOptions;

// otpCodes points to commerce.checkout.otp_codes.
// updatedContent must be the ENTIRE document content.
otpCodes.replace(
        "otp::u-42",
        updatedContent,
        ReplaceOptions.replaceOptions().preserveExpiry(true)
);
~~~

Intent: replace content while **keeping the existing deadline metadata** on the document.

**Limitations:**

1. `replace` overwrites the entire content, not a partial update. Use complete JSON or an appropriate sub-document API when editing a single field.
2. `replace` requires the document to already exist; if it expires between read and write, the operation may fail. Do not fall back to `upsert` to resurrect an OTP.
3. Preserve does not handle write contention. Use CAS when multiple requests compete.
4. Avoid configuring both `preserveExpiry(true)` and a new expiry in the same mutation: the two intents conflict, and the SDK may reject the combination.
5. The impact of `maxTTL` and metadata preservation support must be tested on your running server version.

### 5.1. Example: Incrementing OTP Attempt Count Without Extending

~~~java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.ReplaceOptions;

public final class OtpAttemptService {

    private final Collection otpCodes;

    public OtpAttemptService(Collection otpCodes) {
        this.otpCodes = otpCodes;
    }

    public void recordFailedAttempt(String key) {
        GetResult current = otpCodes.get(key);
        JsonObject next = current.contentAsObject();

        Integer old = next.getInt("failedAttempts");
        next.put("failedAttempts", (old == null ? 0 : old) + 1);

        otpCodes.replace(
                key,
                next,
                ReplaceOptions.replaceOptions()
                        .cas(current.cas())
                        .preserveExpiry(true)
        );
    }
}
~~~

On a CAS mismatch error, another writer modified the document; the service must re-read and evaluate bounded retries. If the document expired or does not exist, return an expired-code status. If the mutation fails with an ambiguous timeout, you **cannot be sure** the counter wasn't incremented; reconcile state.

This code focuses on expiry metadata/CAS and is not yet a complete OTP system. Production systems also require max-attempt enforcement, marking codes as used, rate limiting, hashing, and dedicated security controls.

## 6. Overriding the Deadline with `Instant`

When setting a new fixed deadline, use `Instant` representing a UTC timestamp rather than recomputing a duration on each write.

~~~java
import java.time.Instant;
import com.couchbase.client.java.kv.ReplaceOptions;

Instant newDeadline =
        Instant.parse("2026-12-01T16:00:00Z");

reservations.replace(
        "reservation::R-100",
        completeUpdatedJson,
        ReplaceOptions.replaceOptions().expiry(newDeadline)
);
~~~

If the reservation previously expired at 17:00, this operation shortens the deadline to 16:00. If an approved extension grants until 19:00, the service can set the 19:00 `Instant`. Both are **overrides**, though their permissions and audit rules can be very different.

### 6.1. Do Not Use Duration to Express a Fixed Deadline

If the deadline must always be 16:00, computing `Duration.between(Instant.now(), deadline)` on every retry can suffer from latency, rounding, and raw numeric conversion issues in lower-level APIs. Pass the exact same `Instant` directly when supported by the API.

If the deadline is already in the past, business validation should reject the operation or recognize expiration before mutating, rather than expecting a past expiry to orchestrate all logic.

### 6.2. Timestamps in a Business Timezone

Example ending at the start of December 1, 2026 in Vietnam time:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

Instant endExclusive = LocalDate.of(2026, 12, 1)
        .atStartOfDay(ZoneId.of("Asia/Ho_Chi_Minh"))
        .toInstant();
~~~

This timestamp is `2026-11-30T17:00:00Z`, distinct from the start of December 1 in UTC. When storing and sending expiry, prefer `Instant`; when displaying, convert to the user's timezone.

## 7. Refreshing TTL When a Mutation Is Permitted to Extend

Suppose a shopping cart must expire **30 minutes after the latest cart edit**. An operation updating the item count can set a new relative TTL.

~~~java
import java.time.Duration;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.UpsertOptions;

JsonObject content = JsonObject.create()
        .put("userId", "u-42")
        .put("itemCount", 3);

carts.upsert(
        "cart::u-42",
        content,
        UpsertOptions.upsertOptions()
                .expiry(Duration.ofMinutes(30))
);
~~~

If the write succeeds at 10:20, the new deadline is typically around 10:50 when not capped by `maxTTL`. This is **refresh** behavior, **different** from preserve.

**Be careful with `upsert`:** if the cart already expired, `upsert` can recreate the key. If business rules only allow "editing an existing active cart," use `replace` or an appropriate conditional check to avoid accidentally resurrecting expired data.

### 7.1. Refresh Combined with CAS

~~~java
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.ReplaceOptions;
import java.time.Duration;

GetResult read = carts.get("cart::u-42");
var updated = read.contentAsObject();
updated.put("itemCount", 3);

carts.replace(
        "cart::u-42",
        updated,
        ReplaceOptions.replaceOptions()
                .cas(read.cas())
                .expiry(Duration.ofMinutes(30))
);
~~~

This operation writes content based on the read version while resetting TTL. CAS prevents lost updates when another writer interferes; **CAS does not decide whether extending is valid**. On a CAS conflict, the application must re-read and handle per business rules.

## 8. Refreshing Expiry Without Rewriting JSON: `touch`

When the sole goal is changing the deadline, use `touch`:

~~~java
import java.time.Duration;

carts.touch(
        "cart::u-42",
        Duration.ofMinutes(30)
);
~~~

Combined read-and-extend operation:

~~~java
var result = carts.getAndTouch(
        "cart::u-42",
        Duration.ofMinutes(30)
);
~~~

`getAndTouch` is not a harmless drop-in replacement for `get`. It **mutates expiry metadata**, so it should not be used on reads of OTPs or reservations with hard deadlines.

| Need | Typically Suitable Operation |
| --- | --- |
| Read only, no extension | `get` |
| Extension event with no JSON changes | `touch` |
| Read and extend per business rules | `getAndTouch` |
| Edit JSON and conditionally refresh TTL | `replace` with new expiry, plus CAS when needed |
| Edit JSON while keeping existing deadline | `replace` with `preserveExpiry` |

When updating content and expiry needs atomicity against the same document version, prefer one unified mutation over `replace` followed by `touch` as two uncoordinated steps.

## 9. A Document Can Expire Between Read and Write

Example timeline:

~~~text
10:04:58  GET otp::u-42, receives content + CAS
10:05:00  Document reaches expiration deadline
10:05:01  REPLACE preserveExpiry=true
~~~

In this scenario, `replace` can return document-not-found. Not because `preserveExpiry` is wrong, but because the document **no longer validly exists** to be replaced.

The application should:

1. Recognize document-not-found/expired according to business semantics.
2. Never fall back to `upsert` to recreate an expired OTP/reservation.
3. On CAS conflicts, retry only while the document remains valid and the retry is meaningful.
4. If the business requires issuing a new one, run a fresh issuance flow with its own identity, authorization, and idempotency.

TTL is not a transaction lock. For contended operations, combine CAS/transactions and explicit business deadline checks.

## 10. Server `maxTTL` Governs the Effective Limit

Couchbase can configure a maximum TTL on a bucket or collection depending on the server version. When the requested expiry and `maxTTL` conflict, the server determines the final metadata deadline.

| Application Request | Server Configuration | What to Understand |
| --- | --- | --- |
| Cart refresh 30 min | Collection `maxTTL` 10 min | Effective deadline may be 10 minutes |
| Reservation override to month-end | `maxTTL` 7 days | May be capped before desired deadline |
| Product no expiry | Bucket `maxTTL` 24 hours | May still expire |
| OTP preserve 2 min remaining | `maxTTL` 5 min | Check server metadata; do not assume it gets extended |
| Replace without expiry | Collection has `maxTTL` | Verify specific default/reset behavior |

~~~mermaid
flowchart TD
    A["Client intent: preserve / override / refresh"] --> B["SDK / Mapper mutation"]
    C["Bucket or collection maxTTL"] --> D["Couchbase Server"]
    B --> D
    D --> E["Effective expiry metadata"]
    E --> F["KV / SQL++ observe document"]
~~~

Do not invent `spring.data.couchbase.maxTTL` in YAML and expect Spring Boot to configure the server. This is a cluster-side policy that must be verified on the exact bucket/collection.

## 11. `@Document(expiry)` and `repository.save(...)`

A Spring Data Couchbase entity can declare a static TTL:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;

@Document(expiry = 900) // Typically 900 seconds in supported versions
public class LoginSessionDocument {

    @Id
    private String id;
    private String userId;

    protected LoginSessionDocument() {
    }

    public LoginSessionDocument(String id, String userId) {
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

public interface LoginSessionRepository
        extends CouchbaseRepository<LoginSessionDocument, String> {
}
~~~

When calling `repository.save(entity)`, the mapper can apply expiry from the annotation metadata. However, **do not assume re-saving preserves the old deadline or always refreshes it**. Verify create/update behavior in your exact release using actual metadata.

~~~text
10:00  repository.save(session)  => expected deadline 10:15
10:10  repository.save(edited session)
       => keeps 10:15, extends to 10:25, or another policy?
~~~

The answer depends on the Spring Data mapper, SDK operation, and server `maxTTL`. That is why **an annotation describing TTL does not replace testing the behavior of the write path**.

### 11.1. Dynamic Per-Entity TTL

Some Spring Data Couchbase versions support expiry expressions or `@Expiry`. Configuration syntax, data types, precedence, and update behavior must be checked in the Javadoc of the resolved release. Do not assert that all versions share the same methods or automatically preserve expiry.

If the mapper cannot satisfy a policy such as an OTP needing a fixed deadline, choose the appropriate `CouchbaseTemplate`/SDK API and make expiry ownership explicit in the service layer.

## 12. Mixing Repositories, Templates, and the SDK

Systems sometimes create a session via a repository and update it directly via the SDK. The SDK path **does not automatically know `@Document` annotations**:

~~~java
// Create via Spring Data mapping.
sessionRepository.save(session);

// Direct update via SDK: must choose expiry explicitly.
sessions.replace(
        id,
        completeUpdatedJson,
        ReplaceOptions.replaceOptions()
                .preserveExpiry(true)
);
~~~

If the SDK writes a `JsonObject`, it also does not automatically apply Spring Data converters or `@Version`. Align JSON schema, CAS, and expiration across paths.

### 12.1. `CouchbaseTemplate`

`CouchbaseTemplate` exposes entity APIs and operation options by version; each insert/upsert/replace path may apply entity expiry metadata differently. When switching from a repository to a template for performance or specialized operations:

- Inspect which underlying mutation is actually invoked.
- Verify whether entity expiry metadata is applied.
- Determine reset/preserve/override semantics on updates.
- Consider CAS/`@Version` if the document faces concurrent writes.
- Write integration tests before and after refactoring.

### 12.2. SQL++ Does Not Automatically Read Java Annotations

Example:

~~~sql
UPDATE `commerce`.`checkout`.`carts` AS c
SET c.itemCount = 3
WHERE META(c).id = "cart::u-42";
~~~

A SQL++ statement knows nothing about `@Document(expiry = 900)` on a Java entity. SQL++ expiration semantics must be verified against the server version and statement syntax; do not assume it matches `Collection.replace`. After updating, read expiry metadata if business logic requires exact preservation.

SQL++ indexes support finding documents by predicates; indexes do not govern TTL. For a known key, KV `get` is a simpler existence check than the Query service.

## 13. Retries and `AmbiguousTimeoutException`

When a mutation times out and the client cannot know whether the server applied it, retrying can **reset a relative TTL**:

~~~text
10:00:00  Send OTP with 5-minute TTL
10:00:01  Client timeout, uncertain outcome
10:00:04  Retry with fresh 5-minute TTL
10:05:04  Deadline may have shifted by 4 seconds
~~~

To prevent unintended deadline drift, compute an absolute timestamp **once** and reuse it:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.UpsertOptions;

Clock clock = Clock.systemUTC();

Instant issuedAt = Instant.now(clock);
Instant deadline = issuedAt.plus(Duration.ofMinutes(5));

JsonObject otp = JsonObject.create()
        .put("hash", otpHash)
        .put("issuedAt", issuedAt.toString())
        .put("expiresAt", deadline.toString());

otpCodes.upsert(
        otpKey,
        otp,
        UpsertOptions.upsertOptions().expiry(deadline)
);
~~~

This example only illustrates a **fixed deadline**; it does not recommend unconditionally upserting or retrying OTPs. Production systems need stable keys, idempotency, duplicate-issuance prevention, ambiguous-write reconciliation, and used-code state checks.

**Rule:** a technical retry is not a new business event authorized to extend a document's lifetime. For carts, refreshing from the last valid edit may be acceptable; for OTPs, the deadline must remain tied to issuance time.

## 14. Sessions: Idle TTL and Absolute Lifetime

A session may use a 20-minute idle TTL and an 8-hour hard deadline from issuance. Calling `touch(Duration.ofMinutes(20))` on every activity could keep the session alive beyond 8 hours.

~~~text
issuedAt:          09:00
absoluteDeadline:  17:00
lastActivity:      16:50
idleDeadline:      17:10
effectiveDeadline: 17:00
~~~

Deadline calculation helper:

~~~java
import java.time.Duration;
import java.time.Instant;

static Instant effectiveExpiry(
        Instant issuedAt,
        Instant now,
        Duration idleTtl,
        Duration absoluteLifetime) {

    Instant idleUntil = now.plus(idleTtl);
    Instant hardUntil = issuedAt.plus(absoluteLifetime);

    return idleUntil.isBefore(hardUntil)
            ? idleUntil
            : hardUntil;
}
~~~

If the computed time has already passed, the service must deny the extension. If still valid and session content needs updating, `replace` with CAS and `expiry(effectiveInstant)` may fit better than `touch(Duration)`. Never reset `issuedAt` on activity.

## 15. CAS, `@Version`, and Expiration Are Independent Conditions

CAS prevents lost updates without setting expiry; expiry governs document lifetime without preventing lost updates.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant CB as Couchbase
    A->>CB: GET cart => CAS c1
    B->>CB: GET cart => CAS c1
    B->>CB: REPLACE CAS c1 + refresh TTL
    CB-->>B: Success, CAS c2
    A->>CB: REPLACE CAS c1 + preserve expiry
    CB-->>A: CAS mismatch
~~~

On a CAS conflict, a conditional retry must re-read content; if the document expired mid-flight, report not-found/expired rather than unconditionally recreating it. Spring Data `@Version` provides optimistic locking where supported by the mapping API, but does not replace preserve/refresh policy.

Couchbase transactions have their own timeouts and commit/rollback rules. TTL is not a transaction scheduler or a fenced distributed lock. If business rules require "confirm only while reservation is still valid," check the deadline in business logic alongside CAS/transactions as needed.

## 16. Reactive Flows and Resubscription

The reactive Couchbase Java SDK uses the same expiry options:

~~~java
import java.time.Duration;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.UpsertOptions;
import reactor.core.publisher.Mono;

Mono<?> write = carts.reactive().upsert(
        "cart::u-42",
        JsonObject.create().put("itemCount", 3),
        UpsertOptions.upsertOptions()
                .expiry(Duration.ofMinutes(30))
);
~~~

Points to keep in mind:

- Creating a `Mono` does not execute the mutation; a subscription is required.
- Retries/resubscriptions can repeat the write and refresh relative TTL.
- `Mono.timeout(...)` is a pipeline timeout, not a document TTL.
- Cancellation does not guarantee a mutation already sent to the server is rolled back.
- Reactive repositories still require evaluating mapper expiry and the real write path.

For fixed deadlines, compute the `Instant` once before building the retryable request, and enforce idempotency and retry budgets. Never blindly retry mutations on timeout.

## 17. Reading Expiry Metadata to Verify

The Java SDK can return expiry metadata when requested via `GetOptions` in supported versions:

~~~java
import com.couchbase.client.java.kv.GetOptions;

var result = otpCodes.get(
        "otp::u-42",
        GetOptions.getOptions().withExpiry(true)
);

result.expiryTime().ifPresent(deadline ->
        System.out.println("Expiry: " + deadline)
);
~~~

This checks the **timestamp applied by the server**, not just the value in source code. `expiryTime()` returns an optional type per the SDK API; consult your version's Javadoc for no-expiry behavior and API constraints.

| Before Write | Operation | Check After Write |
| --- | --- | --- |
| Deadline 10:05 | Replace preserve | Still near 10:05 |
| Deadline 10:05 | Replace `expiry(Instant 10:04)` | Deadline near 10:04 |
| Deadline 10:05 | Refresh at 10:03 with `Duration 5m` | Deadline near 10:08 |
| No TTL | Replace preserve | Does not gain an arbitrary TTL outside server policy |
| TTL 30m | Collection `maxTTL` 10m | Check effective cap |

Do not log expiry metadata on every production request unless genuinely needed; use it for tests, diagnostics, or explicit business needs.

## 18. Integration Testing the Three Policies

A TTL test suite should run in a test collection with a known `maxTTL`, using dedicated keys per scenario.

### 18.1. Preserve

1. Create a document with roughly a 20-second TTL.
2. Read expiry metadata and CAS.
3. Replace JSON with `preserveExpiry(true)` and CAS if needed.
4. Re-read metadata.
5. Verify the deadline is essentially unchanged within SDK/server resolution and JSON was updated.

### 18.2. Override

1. Create a document with an `Instant` sufficiently far in the future.
2. Replace with `expiry(newInstant)` set to an earlier future timestamp.
3. Read metadata and compare with the new timestamp within tolerance.
4. Verify no other concurrent update interfered.

### 18.3. Refresh

1. Create a cart with a 15-second TTL.
2. Wait briefly, then call `touch(Duration.ofSeconds(15))`.
3. Read expiry metadata; the new deadline should have shifted as intended.
4. Poll with a timeout bound if verifying when the document becomes unreadable.

### 18.4. Race Tests to Include

- Document expires between `get` and `replace`: must not recreate the old code.
- Two writers modify the same CAS: one operation hits a conflict.
- Ambiguous mutation timeout: does not create a new deadline when business requires a fixed one.
- Collection with `maxTTL` lower than client TTL: behavior must be verified.

**Do not assert to the exact millisecond.** Expiry resolution, clocks, and scheduling have variance; use tolerance windows and bounded polling.

## 19. Testing Calculations with a Fixed Clock

Before hitting a real server, test hard-deadline calculations with `Clock.fixed`:

~~~java
import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.assertThat;

class SessionDeadlineTest {

    @Test
    void refreshDoesNotExceedHardDeadline() {
        Instant issuedAt = Instant.parse("2026-12-01T09:00:00Z");
        Instant now = Instant.parse("2026-12-01T16:50:00Z");

        Instant expiry = effectiveExpiry(
                issuedAt,
                now,
                Duration.ofMinutes(20),
                Duration.ofHours(8)
        );

        assertThat(expiry)
                .isEqualTo(Instant.parse("2026-12-01T17:00:00Z"));
    }
}
~~~

Pure unit tests only prove deadline math, not that mutations wrote server metadata. Use both unit tests and integration tests.

## 20. Changing TTL Configuration Does Not Update Existing Documents

Suppose the cart TTL in YAML changes from `30m` to `15m`. Already-stored documents hold their own expiry metadata; changing properties, updating `@Document(expiry)` constants, or restarting services **does not automatically rewrite existing documents**.

If migration is required:

1. Define which documents keep old deadlines and which need updating.
2. Choose a rate-limited touch/replace/batch strategy.
3. Verify keyspace, `maxTTL`, timing, and permissions.
4. Use CAS/idempotency to avoid overwriting concurrent updates.
5. Monitor progress and errors with an appropriate resume/rollback plan.
6. Never accidentally apply short TTLs to orders/audits due to shared configuration.

## 21. Diagnostic Table

| Symptom | Common Cause | Handling |
| --- | --- | --- |
| OTP extended after wrong entry | Save/upsert/replace resets or applies new TTL | Preserve expiry or reuse fixed `Instant` |
| OTP vanishes before counter update | Document expired between read and write | Handle not-found per business logic |
| Cart expires before 30 minutes | Shorter `maxTTL` | Check server policy |
| Cart keeps extending on views | Using `touch`/`getAndTouch` instead of `get` | Separate reads from renewals |
| Replace removes old deadline | Omitted expiry and omitted preserve | Use explicit option |
| Override lacks expected effect | Mapper overwrite or server `maxTTL` | Read expiry metadata |
| SDK and repository behave differently | SDK does not read annotations | Standardize policy per write path |
| CAS mismatch | Another writer modified it | Re-read, bounded retry |
| SQL++ update gives unexpected expiry | Different API semantics | Check server version and metadata |
| Reactive retry extends deadline | Re-subscribing relative-TTL mutation | Fixed deadline or controlled retry |
| Expiry test is unstable | Clock/resolution right at boundary | Tolerance and polling |
| Data expired yet disk hasn't dropped | Logical expiry differs from physical purge | Watch appropriate server metrics |

## 22. Scenario Exercise

A `checkout-service` manages:

~~~text
commerce.checkout.otp_codes
commerce.checkout.carts
commerce.checkout.reservations
~~~

Requirements:

- OTP expires 5 minutes after issuance, not extended when the user enters a wrong code.
- Cart expires 30 minutes after the latest edit, not extended on view-only reads.
- Reservation expires at exactly `2026-12-01T16:00:00Z`. Staff may shorten the deadline to 15:00 when authorized.
- Collection `carts` is configured with a 10-minute `maxTTL`.
- CAS conflicts, ambiguous mutation timeouts, and retries may occur.

**Practice Questions:**

1. Does incrementing the OTP counter require preserve, override, or refresh? Why?
2. When editing a cart, where do `replace` with CAS and `expiry(Duration)` fit?
3. When viewing a cart, should `getAndTouch` be used?
4. Why might the effective cart TTL be only 10 minutes?
5. When changing a reservation from 16:00 to 15:00, use `Duration` or `Instant`?
6. Why can retrying an OTP with a new relative TTL violate the deadline?
7. Does preserving expiry prevent lost updates by itself?
8. If an OTP expires between read and write, is falling back to `upsert` allowed?
9. When switching from a repository to the SDK, is `@Document(expiry)` still applied automatically?
10. Design an integration test comparing expiry metadata before and after each policy.

**Guided Answers:** OTP needs deadline preservation; carts refresh on valid edit events but remain subject to `maxTTL`; reservations override with an absolute `Instant`; CAS solves write contention rather than setting deadlines; retries must be idempotent; and neither the SDK nor SQL++ applies entity mapping automatically.

## 23. Pre-Production Checklist

- [ ] Every mutation explicitly states preserve, override, or refresh intent.
- [ ] Omitting expiry options is not assumed to mean preserve.
- [ ] OTP/token TTL is never reset by metadata writes or retries.
- [ ] Carts/sessions refresh only on permitted events.
- [ ] Sliding sessions enforce a hard deadline when required.
- [ ] `replace` sends complete content and uses CAS when needed.
- [ ] Conflicting preserve and new-expiry options are never combined.
- [ ] SDK version operation options are verified.
- [ ] Repo/template/SDK/SQL++ follow the same expiry policy.
- [ ] Server `maxTTL` is verified on the exact bucket/collection.
- [ ] Tests inspect metadata before and after updates.
- [ ] Expiration between GET and REPLACE is handled cleanly.
- [ ] Ambiguous mutation retries are idempotent and do not invent new deadlines.
- [ ] Reactive resubscriptions do not extend lifetimes against business rules.
- [ ] TTL migrations plan for pre-existing documents.
- [ ] TTL is not treated as an immediate physical erasure guarantee across all replicas.

## 24. Summary

**Preserving, overriding, and refreshing expiry** are three distinct decisions when writing documents. `preserveExpiry(true)` retains old deadline metadata when supported by the mutation; `expiry(Instant)` sets a new fixed timestamp; and `expiry(Duration)` and `touch(Duration)` refresh a relative duration on events.

In Spring Data Couchbase, `@Document(expiry)`, repositories, `CouchbaseTemplate`, the SDK, and SQL++ may follow different write mechanisms. Therefore, define clearly **which write path owns the expiry policy**, control CAS/retries, and factor in server `maxTTL`.

The safest approach is to design the policy at the business layer and then **read expiry metadata back from the server** to prove preserve/override/refresh actions behave as intended. Doing so lets the system combine TTL with indexes, CAS, transactions, and reactive APIs without corrupting data lifecycles.
