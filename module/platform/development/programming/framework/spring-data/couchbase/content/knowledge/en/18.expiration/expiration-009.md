# Designing Login Sessions, Verification Codes, and Temporary Data

## 1. The Problem: Not All Short-Lived Documents Share the Same Lifecycle

In **Spring Data Couchbase**, TTL (time to live) lets a document stop being valid after a certain time. This suits login sessions, OTP codes, verification tokens, draft shopping carts, reservation holds, and intermediate processing data. However, merely adding `@Document(expiry = 900)` or `UpsertOptions.expiry(Duration.ofMinutes(15))` is not enough for proper lifecycle and security design.

Three scenarios illustrate the differences:

- **Login sessions:** may need extension after valid activity, yet must not exceed a maximum lifetime from issuance; and must support revocation.
- **Verification codes:** have a fixed deadline, limited attempts, and can succeed only once; checking or entering wrong codes must not extend them.
- **Temporary data:** can be removed when no longer needed, yet TTL is not a reliable scheduler for triggering business actions on time; in-flight processing data also must not vanish mid-step unless the workflow is protected.

This lesson belongs to the **Expiration** chapter of the **SPRING_DATA_COUCHBASE** module. The module covers building the Couchbase access layer with document mapping, repositories, `CouchbaseTemplate`, and SQL++; designing buckets/scopes/collections, indexes, TTL, CAS, transactions, and choosing reactive APIs to ensure performance, consistency, and operability.

**Learning Objectives:**

1. Choose the right relative TTL vs. absolute deadline for each data type.
2. Design sessions with idle expiry, absolute lifetime, rotation, logout/revocation, and concurrency control.
3. Design one-time OTPs with non-extending deadlines, attempt limits, and CAS updates.
4. Distinguish TTL used for cleanup from business deadlines that must be verified before accepting an action.
5. Separate keyspaces and `maxTTL` by retention, while unifying Spring Data/SDK/SQL++ write paths.
6. Design appropriate retries, idempotency, reactive pipelines, testing, and observability.

Examples follow a compatible **Java 17, Spring Boot 3.x, Spring Data Couchbase 5.x, and Couchbase Java SDK 3.x** style. Advanced APIs or expire/update semantics may vary across versions, so verify resolved artifacts against your actual Couchbase Server before deployment.

## 2. Start with a Data Policy Table

Before picking annotations or SDK methods, write down the business policy:

| Data Type | Lifetime | Extendable? | Reusable? | Termination Conditions |
| --- | --- | --- | --- | --- |
| Login session | 20-min idle, max 8 hours from creation | Yes, after valid activity | Only unrevoked sessions | Idle timeout, hard deadline, logout, revoke |
| Verification OTP | 5 minutes from issuance | **No** | **No** after successful use | Expiry, successful use, attempts exhausted, revoke |
| Password reset token | E.g., 15 minutes from creation | **No** | **No** | Consumption, revocation, or expiry |
| Draft shopping cart | 30 minutes from latest edit | Yes, after edit operations | Can continue editing | TTL or user checkout/deletion |
| Reservation hold | Announced fixed deadline | Only via approved extension operation | No after confirmation/cancellation | Confirmation, cancellation, expiration |
| Temporary export result | E.g., 1 day from completion | Usually no | Downloadable within window | Expiration or intentional deletion |
| Intermediate job | By processing stage | Via designed checkpoint/lease | Controlled retries allowed | Completion, failure, cleanup |
| Idempotency key | Equal to or longer than committed retry window | Per clear contract | Prevents duplicate side effects | Deduplication window ends |

**TTL does not replace a state machine.** An expired OTP does not automatically roll back verification steps; an expired reservation does not automatically refund money; a vanishing job document does not tell a scheduler the job succeeded.

## 3. Bucket/Scope/Collection Model by Lifecycle

Example e-commerce system:

~~~text
Bucket: commerce
├── Scope: auth
│   ├── Collection: sessions
│   ├── Collection: otp_challenges
│   └── Collection: reset_tokens
├── Scope: checkout
│   ├── Collection: carts
│   ├── Collection: reservations
│   └── Collection: idempotency_keys
└── Scope: processing
    ├── Collection: export_jobs
    └── Collection: temporary_results
~~~

Benefits of grouping:

1. Easier to apply distinct RBAC permissions to sessions, verification codes, and temporary data.
2. Easier to configure and observe appropriate `maxTTL` policies per server capabilities.
3. Easier to build tailored SQL++ indexes per type, avoiding overly broad shared queries/indexes.
4. Easier to alert on document-not-found rates, live document counts, and mutation rates per collection.
5. Reduces risk of temporary-data TTL changes accidentally affecting orders or audits.

**Warning:** bucket/collection `maxTTL` is a Couchbase Server configuration. It may apply a default expiry or cap client-requested lifetimes; inheritance/precedence must be checked for your server version. No Java annotation creates collections or adjusts `maxTTL`.

### 3.1. Name Keys Semantically and Unpredictably When Needed

Examples:

~~~text
session::[opaque-random-token]
otp::[opaque-challenge-id]
cart::[user-id]
reservation::[reservation-id]
job::[job-id]
idempotency::[caller-scope]::[operation-id]
~~~

For sessions, keys or tokens used for authentication **must be unpredictable and high-entropy**; never use `session::user-42` as a bearer token. If a session key leaks into logs or URLs, TTL does not protect against session hijacking while it remains valid.

For OTPs, the key should be a distinct challenge ID to avoid accidentally overwriting a live challenge when a user requests a new code. Separate **challenge identity** from the **OTP value**.

## 4. How Do Relative TTL and Absolute Deadlines Differ?

`Duration` expresses "how much longer to live from when expiry is applied"; `Instant` expresses "when to expire."

~~~java
import java.time.Duration;
import java.time.Instant;

Duration cartIdle = Duration.ofMinutes(30);

Instant issuedAt = Instant.parse("2026-12-01T10:00:00Z");
Instant otpDeadline = issuedAt.plus(Duration.ofMinutes(5));
~~~

If the same mutation uses `expiry(Duration.ofMinutes(5))` at 10:03 instead of 10:00, the new deadline shifts from 10:05 to 10:08. That is a bug for OTPs, yet may be valid for a sliding cart.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant CB as Couchbase KV
    App->>CB: 10:00 create OTP, deadline 10:05
    alt Update with new relative TTL
        App->>CB: 10:03 update, TTL 5 min
        Note over CB: Deadline may become 10:08
    else Preserve or reuse original Instant
        App->>CB: 10:03 update, keep deadline 10:05
        Note over CB: Deadline remains 10:05
    end
~~~

To manage lifecycles safely, store a reliable business deadline and choose the appropriate expiry API for **each write path**.

## 5. TTL Does Not Execute Business Actions on Its Own

Couchbase makes expired documents unreadable as valid data. However, do not rely on the expiration mark to guarantee:

- Sending a "session expired" email at the exact second.
- Canceling reservations and returning inventory instantaneously.
- Marking an order `CANCELLED`.
- Calling a webhook or emitting an event right at the deadline.
- Physically erasing every byte from replicas, backups, or downstream systems simultaneously.

Logical expiry, background sweeping, index updates, and compaction run on their own schedules. For tasks that must happen at a specific time, design a **scheduler/event processor** or state transition with deadline checks and idempotency, using TTL as supplemental cleanup.

A common pitfall: a reservation document expires and disappears before an inventory-release job reads it. If all release details lived only inside the TTL-expired document, the job **loses context**. When business consequences must execute, persist durable state/events elsewhere rather than waiting for a document to vanish.

## 6. Typed and Validated TTL Configuration

Keep lifetimes in one application configuration source:

~~~yaml
app:
  expiration:
    session-idle: 20m
    session-absolute: 8h
    otp: 5m
    reset-token: 15m
    cart-idle: 30m
    temporary-result: 1d
~~~

The `app.expiration.*` properties are **application-defined**. Spring Boot does not automatically turn them into Couchbase expiry; the service must bind and pass them to the SDK or a version-supported mapping mechanism.

~~~java
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.expiration")
public record ExpirationProperties(
        Duration sessionIdle,
        Duration sessionAbsolute,
        Duration otp,
        Duration resetToken,
        Duration cartIdle,
        Duration temporaryResult
) {
    public ExpirationProperties {
        positive("sessionIdle", sessionIdle);
        positive("sessionAbsolute", sessionAbsolute);
        positive("otp", otp);
        positive("resetToken", resetToken);
        positive("cartIdle", cartIdle);
        positive("temporaryResult", temporaryResult);

        if (sessionIdle.compareTo(sessionAbsolute) > 0) {
            throw new IllegalArgumentException(
                    "sessionIdle must not exceed sessionAbsolute"
            );
        }
    }

    private static void positive(String name, Duration value) {
        if (value == null || value.isZero() || value.isNegative()) {
            throw new IllegalArgumentException("Invalid TTL: " + name);
        }
    }
}
~~~

Register with `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`. Parsing `20m` into `Duration` prevents `1200` from being interpreted as 1200 milliseconds when binding a `Duration` without a suffix. Meanwhile, `@Document(expiry = 1200)` typically expresses **seconds** on Spring Data Couchbase releases supporting that API.

Never let a production config accidentally enable short integration-test TTLs. When configuration changes, existing documents **do not automatically update their expiry metadata** without a mutation or migration.

## 7. Connecting Spring Data and Obtaining Lifecycle-Safe SDK Collections

Spring Boot configuration:

~~~yaml
spring:
  couchbase:
    connection-string: "couchbases://cb.example.internal"
    username: "app-user"
    password: "supply-through-secret-manager"
  data:
    couchbase:
      bucket-name: commerce
~~~

This is an example configuration; never use placeholder passwords in production. Real deployments require appropriate TLS/trust and secret injection.

Use `CouchbaseClientFactory` managed by Spring Data:

~~~java
import com.couchbase.client.java.Collection;
import org.springframework.data.couchbase.core.CouchbaseClientFactory;

public final class AuthCollections {

    private final Collection sessions;
    private final Collection otpChallenges;

    public AuthCollections(CouchbaseClientFactory factory) {
        this.sessions = factory.getBucket()
                .scope("auth")
                .collection("sessions");
        this.otpChallenges = factory.getBucket()
                .scope("auth")
                .collection("otp_challenges");
    }

    public Collection sessions() { return sessions; }
    public Collection otpChallenges() { return otpChallenges; }
}
~~~

This is a helper class; to inject it as a bean, register it in an appropriate Spring configuration. The bucket/scope/collection must already exist on the server. Do not create/close a `Cluster` per request and do not call `disconnect()` on an individual SDK handle after `get` or `upsert`.

**Mixing SDK and repositories requires mapping discipline.** Direct SDK `Collection` commands do not automatically run `@Document` converters, `@Version`, or entity expiry annotations.

## 8. Designing Sessions: Minimal State

A session can store these fields:

~~~json
{
  "userId": "u-42",
  "issuedAt": "2026-12-01T09:00:00Z",
  "lastActivityAt": "2026-12-01T09:25:00Z",
  "absoluteDeadline": "2026-12-01T17:00:00Z",
  "revoked": false,
  "deviceLabel": "browser"
}
~~~

Metadata expiry should be set to the **effective deadline**, e.g., the earlier of idle deadline and absolute deadline. Do not treat the JSON field `absoluteDeadline` as automatic TTL metadata: the SDK must set the real expiry.

Session identifiers must come from a cryptographically secure random generator, be sufficiently long, and never be logged raw. For browser applications, secure cookie settings (`Secure`, `HttpOnly`, appropriate `SameSite`), rotation/session fixation defense, CSRF protection, and logout handling must be paired with TTL.

**Important:** Spring Security or Spring Session **does not automatically use Couchbase as a session store** simply because `spring-boot-starter-data-couchbase` was added. If a project builds a custom session repository, it must explicitly implement validation, storage, and updates, or use a separately supported/verified integration.

## 9. Session Idle TTL and Absolute Lifetime

Suppose:

~~~text
issuedAt:           09:00
idle timeout:       20 minutes
absolute lifetime:  8 hours
last activity:      16:50
idle deadline:      17:10
absolute deadline:  17:00
effective deadline: 17:00
~~~

A pure Java helper:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public final class SessionExpiryPolicy {

    private SessionExpiryPolicy() { }

    public static Instant nextDeadline(
            Instant issuedAt,
            Duration idleTtl,
            Duration absoluteLifetime,
            Clock clock) {

        Instant now = Instant.now(clock);
        Instant idleDeadline = now.plus(idleTtl);
        Instant hardDeadline = issuedAt.plus(absoluteLifetime);

        return idleDeadline.isBefore(hardDeadline)
                ? idleDeadline
                : hardDeadline;
    }
}
~~~

This function computes the deadline; **it does not write to Couchbase itself**. You must verify the session is still valid and unrevoked when deciding to renew.

### 9.1. Do Not Let Idle Renewal Exceed the Hard Deadline

If a service simply calls:

~~~java
sessions.touch(
        sessionKey,
        Duration.ofMinutes(20)
);
~~~

on every request, the session can stretch past 8 hours. With a hard deadline, choose an appropriate mutation to set **`Instant effectiveDeadline`** or a duration capped by the hard limit, and validate the deadline in business logic.

### 9.2. Do Not Extend on Every GET

Fetching a session to display a username and performing an authenticated action may be two distinct use cases. Never silently use `getAndTouch` across all queries:

~~~java
var session = sessions.getAndTouch(
        sessionKey,
        Duration.ofMinutes(20)
);
~~~

`getAndTouch` sets expiry **during the read, before Java code has a chance to inspect `revoked` or the hard deadline**. Thus it is unsuitable when renewal depends on those checks. Separate reading, validating, and controlled updating; note that two independent operations still have a race unless coordinated with CAS.

## 10. Issuing Sessions: Insert an Unpredictable Key

Illustrative pattern:

~~~java
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.util.Base64;

import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.InsertOptions;

public final class SessionIssuer {

    private final Collection sessions;
    private final ExpirationProperties policy;
    private final Clock clock;
    private final SecureRandom random = new SecureRandom();

    public SessionIssuer(
            Collection sessions,
            ExpirationProperties policy,
            Clock clock) {
        this.sessions = sessions;
        this.policy = policy;
        this.clock = clock;
    }

    public String issue(String userId) {
        byte[] tokenBytes = new byte[32];
        random.nextBytes(tokenBytes);

        String token = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(tokenBytes);

        Instant now = Instant.now(clock);
        Instant absolute = now.plus(policy.sessionAbsolute());
        Instant idle = now.plus(policy.sessionIdle());
        Instant effective = idle.isBefore(absolute) ? idle : absolute;

        JsonObject content = JsonObject.create()
                .put("userId", userId)
                .put("issuedAt", now.toString())
                .put("lastActivityAt", now.toString())
                .put("absoluteDeadline", absolute.toString())
                .put("revoked", false);

        sessions.insert(
                "session::" + token,
                content,
                InsertOptions.insertOptions().expiry(effective)
        );

        return token;
    }
}
~~~

**Scope limits of this example:** the returned token is a bearer credential and must travel only over secure channels/cookies; never log or store plaintext arbitrarily. For systems requiring reduced blast radius if the key store is compromised, use a **hash/HMAC of the token as the document key** instead of the raw token, with separately managed secrets/rotation. You must also handle user authentication before issuance, token-theft risks, logout, and concurrent session limits.

`insert` avoids overwriting an existing document if a collision ever occurred (vanishingly rare with strong randomness). Never blindly switch to `upsert` on collision without verifying semantics.

## 11. Renewing Sessions: Validate Then Write with CAS

Desired flow:

~~~mermaid
flowchart TD
    A["Request carrying session token"] --> B["KV GET by session key"]
    B --> C{"Document exists?"}
    C -- "No" --> D["Reject: nonexistent/expired"]
    C -- "Yes" --> E{"Revoked or past hard deadline?"}
    E -- "Yes" --> F["Reject and do not renew"]
    E -- "No" --> G["Compute min(now+idle, hardDeadline)"]
    G --> H["REPLACE with CAS + expiry(Instant)"]
    H --> I{"Mutation succeeded?"}
    I -- "Yes" --> J["Return valid session per policy"]
    I -- "CAS/not-found/timeout" --> K["Classify error, reconcile, bounded retry"]
~~~

Core snippet:

~~~java
import java.time.Clock;
import java.time.Instant;
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.ReplaceOptions;

GetResult current = sessions.get(sessionKey);
var value = current.contentAsObject();

Instant now = Instant.now(clock);
Instant hardDeadline =
        Instant.parse(value.getString("absoluteDeadline"));

if (Boolean.TRUE.equals(value.getBoolean("revoked"))
        || !now.isBefore(hardDeadline)) {
    throw new IllegalStateException("Session not active");
}

Instant idleDeadline = now.plus(policy.sessionIdle());
Instant next = idleDeadline.isBefore(hardDeadline)
        ? idleDeadline : hardDeadline;

value.put("lastActivityAt", now.toString());

sessions.replace(
        sessionKey,
        value,
        ReplaceOptions.replaceOptions()
                .cas(current.cas())
                .expiry(next)
);
~~~

This illustrative service snippet assumes `sessions`, `sessionKey`, `clock`, and `policy` are provided by the enclosing class. `replace` writes the **entire JSON**; keep all necessary fields. CAS detects concurrent modifications, though it does not automatically make external business actions atomic.

**Race:** the session may expire right between GET and REPLACE, yielding not-found. If a concurrent revoke request occurs, CAS may conflict. Never fix this with an `upsert` that recreates an old session.

### 11.1. Coalescing Renewals

Under high request volume, you do not have to renew a session on every single request. You can renew only when remaining idle time falls below a threshold (e.g., five minutes), while still enforcing hard deadlines, concurrency, and security checks. Overly frequent metadata writes can cause CAS contention and Data service load.

## 12. Logout and Session Revocation

TTL merely waits for time to pass; logout requires **early invalidation**.

Common approaches:

- **Remove session document** by key: subsequent KV reads find nothing once the delete mutation is processed.
- **Mark revoked** with CAS: retain a short-lived record for audit/reconciliation if policy requires, while denying authentication.
- **Revoke all sessions**: requires an index/tracking mechanism for a user's session list or a version/fencing token on the user profile; you cannot rely on waiting for TTL.
- **Session rotation** after login/privilege escalation: issue a new token and invalidate the old token to prevent session fixation.

If caches exist in the service or gateway, logout must handle **invalidation**: deleting the Couchbase document while a cache still returns the old session is an architectural bug. For sensitive actions, verify session state at the decision point rather than trusting a prior cache hit.

### 12.1. Never Use TTL as the Sole Logout Mechanism

If a session has a 20-minute TTL and the user logs out at minute two, it must be invalidated immediately per service contract. `@Document(expiry = 1200)` or `touch` does not change that requirement.

## 13. OTPs Are Challenges with Fixed Deadlines

An OTP design needs at minimum:

- Random `challengeId` identifying a single issuance.
- `subject/userId` and `purpose` to prevent cross-workflow code reuse.
- Hash/HMAC of the code; **never store or log raw OTPs**.
- Fixed `issuedAt` and `expiresAt`.
- `attemptsRemaining` or a counter updated with CAS to prevent lost updates.
- `used` or consumption status.
- Multi-layer rate limiting: user/account, IP/device, challenge, and delivery channel.

Example JSON document:

~~~json
{
  "subject": "u-42",
  "purpose": "LOGIN_STEP_UP",
  "codeMac": "[base64-hmac-value]",
  "issuedAt": "2026-12-01T10:00:00Z",
  "expiresAt": "2026-12-01T10:05:00Z",
  "attemptsRemaining": 5,
  "used": false
}
~~~

**Why HMAC/secret pepper?** A 6-digit OTP has only about one million possibilities; an unsalted/unkeyed fast hash, if leaked, can be brute-forced offline trivially. HMAC with a server-side secret or a dedicated credential protection scheme mitigates this risk. You must still enforce attempt limits and protect the secret; HMAC does not turn an OTP into a high-entropy token.

## 14. Issuing OTPs with Absolute Expiry

Example creating a challenge document:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.InsertOptions;

Instant issuedAt = Instant.now(clock);
Instant deadline = issuedAt.plus(policy.otp());

// codeMac is generated by the security component using a safely managed secret.
JsonObject challenge = JsonObject.create()
        .put("subject", userId)
        .put("purpose", "LOGIN_STEP_UP")
        .put("codeMac", codeMac)
        .put("issuedAt", issuedAt.toString())
        .put("expiresAt", deadline.toString())
        .put("attemptsRemaining", 5)
        .put("used", false);

otpChallenges.insert(
        "otp::" + challengeId,
        challenge,
        InsertOptions.insertOptions().expiry(deadline)
);
~~~

This snippet assumes `clock`, `policy`, `userId`, `codeMac`, `challengeId`, and `otpChallenges` exist in the service. Generate random codes via a CSPRNG, deliver via the designated channel, and **never reuse the same code/challenge** when issuing a new one.

Advantage of `expiry(Instant)`: if the mutation times out and a retry is allowed, the deadline remains fixed. Using a relative `expiry(Duration.ofMinutes(5))` recalculated on retry could push the deadline out.

### 14.1. Units and Issuance Timing

Some raw numeric expiry APIs have legacy rules distinguishing relative durations from Unix timestamps around a 30-day threshold. In modern Java SDKs, prefer `Duration`/`Instant` overloads and verify the corresponding API rather than passing an ambiguous epoch-millisecond integer.

Never trust the user device's client clock as the source of truth for deadlines. Use synchronized backend clocks and an injectable `Clock` for testing. For sensitive OTPs, account for skew/latency per approved security policy rather than silently extending deadlines.

## 15. Verifying OTPs: Check Deadline and Consume Once

A sound algorithm:

1. Load the document via **KV GET by challenge ID**, not by querying on user.
2. Verify purpose/subject, `used == false`, remaining attempts, and `now < expiresAt`.
3. Compute the MAC of the user-submitted code with the server secret and compare in a timing-leak-resistant way.
4. On mismatch: decrement attempts via **CAS replace + preserve expiry**.
5. On match: mark `used = true` via **CAS replace + preserve expiry** or an equivalent state transition.
6. Acknowledge success only if the consumption mutation succeeds; on CAS conflict or expiration, re-read and evaluate per policy.
7. If success triggers external side effects (payment, password change), combine appropriate idempotency/transactions/outbox; a CAS on the OTP is **not** atomic with external APIs.

~~~mermaid
flowchart TD
    A["Receive challengeId + OTP code"] --> B["GET challenge from KV"]
    B --> C{"Exists and not expired?"}
    C -- "No" --> X["Reject"]
    C -- "Yes" --> D{"Valid subject, purpose, unused, attempts left?"}
    D -- "No" --> X
    D -- "Yes" --> E{"Code MAC matches?"}
    E -- "No" --> F["CAS: decrement attempts, preserve expiry"]
    F --> G["Return invalid code"]
    E -- "Yes" --> H["CAS: used=true, preserve expiry"]
    H --> I{"CAS succeeded?"}
    I -- "Yes" --> J["Accept once / continue idempotent flow"]
    I -- "No" --> K["Reconcile, do not assume success"]
~~~

### 15.1. Why Use CAS?

Two requests can simultaneously read `used=false`. If both immediately return success without a conditional update, the OTP can be used twice.

CAS lets only one request succeed based on **the document version that was read**. However, a CAS mismatch does not by itself prove the other request submitted a valid OTP; the service must re-read, inspect state, and reject or proceed per protocol.

### 15.2. State-Transition Pseudocode

~~~java
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.ReplaceOptions;

// Call after verifying deadline, purpose, and valid code.
GetResult current = otpChallenges.get(otpKey);
var state = current.contentAsObject();

// In practice, re-validate fields on the current version.
if (Boolean.TRUE.equals(state.getBoolean("used"))) {
    throw new IllegalStateException("OTP already consumed");
}

state.put("used", true);
otpChallenges.replace(
        otpKey,
        state,
        ReplaceOptions.replaceOptions()
                .cas(current.cas())
                .preserveExpiry(true)
);
~~~

**This snippet illustrates CAS/preserve mechanics, not a complete OTP implementation.** Real flows must re-check `expiresAt`, `attemptsRemaining`, user/purpose, and MAC against that exact `current` version before replacing; otherwise they risk accepting an altered or expired challenge. Safety relies on **re-validation + CAS + returning success only after replace**, not just the `used` flag alone.

If you want to delete the challenge immediately upon successful use, verify the `remove`/CAS API and its impact on idempotency; keeping a `used=true` record until expiry can make detecting and rejecting replays clearer.

## 16. Wrong Codes Must Not Extend OTPs

Example updating the attempt counter with CAS:

~~~java
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.ReplaceOptions;

GetResult current = otpChallenges.get(otpKey);
var challenge = current.contentAsObject();

Integer left = challenge.getInt("attemptsRemaining");
int remaining = left == null ? 0 : Math.max(0, left - 1);

challenge.put("attemptsRemaining", remaining);

otpChallenges.replace(
        otpKey,
        challenge,
        ReplaceOptions.replaceOptions()
                .cas(current.cas())
                .preserveExpiry(true)
);
~~~

This code illustrates the mutation only: before updating, a real service must check the deadline, used state, user/purpose, rate limits, and handle CAS/not-found cleanly. If TTL reset to 5 minutes on every wrong entry, an attacker could keep the code alive past its deadline by continuously guessing; **preserve expiry** eliminates that extension vector.

**Do not use `getAndTouch(id, Duration.ofMinutes(5))`** to read an OTP. That command both reads and extends, violating "5 minutes from issuance."

## 17. Attempt Limits and Rate Limiting Are Not TTL

A short TTL alone does not stop online brute force. A 6-digit OTP challenge has a finite search space; if unlimited guesses are allowed, risk remains high even with a 5-minute window.

You need at least:

- Per-challenge counter, updated atomically with CAS or an equivalent mechanism.
- Rate limits by account, network address/device, and delivery channel.
- Cooldowns on issuing new codes.
- Temporary lockout policies when thresholds are exceeded, without uncontrolled duplicate code issuance.
- Failure monitoring and attack detection without logging codes or sensitive details.
- Cost controls on SMS/email dispatch requests to prevent abuse.

If rate-limit counters are stored in short-lived Couchbase documents, design their expiry metadata carefully too. Calling `touch` continuously can stretch a rate-limit window beyond a fixed-window model; use CAS/sub-document counters and policy-aligned deadlines.

## 18. Idempotency and Retries When Issuing/Consuming Codes

Couchbase operations can time out after the server already applied the mutation. With `AmbiguousTimeoutException`, the client is uncertain of server state.

Avoid:

~~~text
Timeout issuing OTP
→ unconditionally create a new challenge and new code
→ sends two codes or pushes deadline farther out
~~~

Instead:

1. Generate a **stable operation/challenge ID** for a single issuance request.
2. Compute `issuedAt` and `expiresAt` **once**.
3. If retries are permitted, reuse the deadline and identity or read/reconcile the outcome first.
4. Coordinate outbound notification dispatch to prevent duplicate sends (outbox/idempotency).
5. Once an OTP is consumed, duplicate verification attempts must be rejected or return an idempotent outcome strictly within design bounds—never granting fresh authorization.

Couchbase KV operation idempotency and **business** idempotency are two different concepts. A repeated `upsert` may write the same content yet reset expiry, while external side effects still run twice.

## 19. Password Reset Tokens and Email Verification Codes

Password reset tokens typically require:

| Attribute | Design |
| --- | --- |
| Identifier | Opaque, high entropy, not derived from user ID |
| Expiry | Fixed `Instant` from issuance |
| Storage in Couchbase | Hash/HMAC of token; avoid storing raw bearer secrets |
| State | One-time consumed, revoked, or active |
| Verification | Deadline + purpose + subject + CAS/state |
| Side effects | Password change and token consumption must be coordinated consistently |
| Logging | Never log tokens/raw secrets |

For high-entropy tokens, hashing properties and threat models differ from low-entropy OTPs, yet the principles of secret protection and replay prevention remain the same.

**Never use TTL as the sole authorization check.** A readable token is not necessarily valid: it may already be used, revoked, for the wrong purpose, or tied to a locked account.

## 20. Temporary Data: Classify by Purpose Before Setting TTL

Not all temporary data can simply be given a "10-minute TTL."

### 20.1. Computation Result Caches

Example product recommendation result document:

~~~json
{
  "queryKey": "recommendation::segment-A",
  "generatedAt": "2026-12-01T10:00:00Z",
  "items": ["SKU-1", "SKU-2"]
}
~~~

You can use `expiry(Duration.ofMinutes(30))` if cache misses after TTL are acceptable and values can be recomputed. No scheduler is needed to "complete" cache expiration.

### 20.2. Temporary Exports/Reports

A CSV export result may live 24 hours after **finishing generation**; if the job document is created at start time and takes 3 hours to run, a TTL measured from start time could cause metadata to disappear before the user downloads it.

Choose a lifecycle:

~~~text
CREATED → RUNNING → SUCCEEDED → DOWNLOADABLE → EXPIRED
                    ↘ FAILED
~~~

You can set a short TTL on the temporary result **at completion time**. However, job metadata must live long enough to manage retries, display failures, monitor progress, and clean up object storage. If an "expired" callback is required, use a dedicated job or event state rather than relying on TTL.

### 20.3. Reservation Holds

A reservation has a deadline, yet if TTL immediately removes the document, the system may lose the data needed to return inventory to stock. Keep durable state or timeout events in a dedicated mechanism; TTL should apply only to temporary records after business consequences have been processed.

### 20.4. Idempotency Keys

For example, a payment API has an operation ID. If the idempotency record expires too early while the client is still allowed to retry, the same operation can be processed again, causing double charges or duplicate orders.

Therefore, idempotency key TTL must at minimum cover the **committed retry and deduplication window**, rather than using a "typical cache TTL" just to save storage.

## 21. Using the SDK to Write Temporary Data with TTL

Example temporary result upon completion:

~~~java
import java.time.Duration;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.UpsertOptions;

// temporaryResults points to the processing scope/collection.
temporaryResults.upsert(
        "result::job-123",
        JsonObject.create()
                .put("jobId", "job-123")
                .put("status", "SUCCEEDED")
                .put("generatedAt", "2026-12-01T10:00:00Z"),
        UpsertOptions.upsertOptions()
                .expiry(Duration.ofDays(1))
);
~~~

TTL is applied **when the mutation completes**, unless server `maxTTL` enforces a shorter cap. Re-upserting the result an hour later with a 1-day `Duration` may refresh the deadline; whether that is right or wrong depends on the retention contract.

Some legacy/raw numeric expiry paths have a 30-day boundary; prefer `Duration`/`Instant` per your SDK version instead of a raw number of seconds with unclear meaning.

## 22. `@Document(expiry)` in Spring Data Couchbase

A temporary-data entity with static TTL:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document(expiry = 3600) // Typically: 3600 seconds.
@Scope("processing")
@Collection("temporary_results")
public class TemporaryResultDocument {

    @Id
    private String id;
    private String jobId;

    protected TemporaryResultDocument() { }

    public TemporaryResultDocument(String id, String jobId) {
        this.id = id;
        this.jobId = jobId;
    }

    public String getId() { return id; }
    public String getJobId() { return jobId; }
}
~~~

Repository:

~~~java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface TemporaryResultRepository
        extends CouchbaseRepository<TemporaryResultDocument, String> {
}
~~~

`@Document(expiry = 3600)` describes a static TTL when routed through a supported mapper; **it does not create collections and does not set `maxTTL`**. Some releases support expiry expressions or dynamic expiry annotations, but syntax, value types, and precedence must be verified in your exact version.

If an entity needs per-instance fixed deadlines or updates that must strictly preserve expiry, do not assume repository `save` satisfies that purely from a static annotation. Verify insert/update behavior via server expiry metadata.

### 22.1. Spring Data and the SDK Are Separate Paths

| Write Path | What Must Be Controlled |
| --- | --- |
| `repository.save(entity)` | Expiry mapping, update behavior, CAS/`@Version` |
| `CouchbaseTemplate` entity operation | Mapper and version-specific operation options |
| SDK `insert`/`upsert` | Explicit `expiry(Duration/Instant)`, JSON schema |
| SDK `replace` | `preserveExpiry` or new expiry, CAS |
| SDK `touch`/`getAndTouch` | Intentional renewal, no JSON modification |
| SQL++ `UPDATE`/`UPSERT` | Server statement semantics; does not auto-read `@Document` |
| Reactive repository/template | Subscription, mapping, and retries |

When refactoring from a repository to the SDK for performance tuning, re-evaluate TTL, JSON serialization, CAS, and converters; do not treat it as a purely syntactic change.

## 23. Preserving Expiry on Update Without Extending

Updating temporary status or recording audit metadata should not necessarily extend the deadline.

SDK `replace` example:

~~~java
import com.couchbase.client.java.kv.GetResult;
import com.couchbase.client.java.kv.ReplaceOptions;

GetResult current = temporaryResults.get(resultKey);
var updated = current.contentAsObject();
updated.put("downloadCount", 1);

temporaryResults.replace(
        resultKey,
        updated,
        ReplaceOptions.replaceOptions()
                .cas(current.cas())
                .preserveExpiry(true)
);
~~~

`preserveExpiry(true)` requests retaining existing expiry metadata on supported mutations. CAS prevents overwriting concurrent content updates; they solve two distinct problems. `replace` writes the entire updated JSON object, not a partial update.

If the document expires between GET and REPLACE, the mutation may return not-found; do not use `upsert` to resurrect expired data unless that is an authorized independent creation flow.

## 24. Server `maxTTL` Is a Policy You Cannot Override

Suppose:

~~~text
commerce.auth.sessions          maxTTL 15 minutes
commerce.auth.otp_challenges    maxTTL 5 minutes
commerce.checkout.carts         maxTTL 10 minutes
commerce.processing.results     maxTTL 1 day
~~~

If sessions need a 20-minute idle TTL and server policy caps at 15 minutes, documents may expire **earlier than application policy**. If carts expect 30 minutes yet `maxTTL` is 10 minutes, carts may vanish earlier than expected.

| Need | App TTL | Server `maxTTL` | Issue |
| --- | --- | --- | --- |
| 20m idle session | 20m | 15m | Session may expire early |
| 5m fixed OTP | 5m | 5m | Generally compatible if mutation is right |
| 30m post-edit cart | 30m | 10m | Conflicting policies |
| 15m reset token | 15m | 24h | Short TTL valid, hard deadline still needed |
| 1d temporary export | 1d | 2h | File/job metadata may vanish early |

This table illustrates diagnostic direction; application rules, bucket/collection inheritance, and `preserveExpiry` behavior must be checked against your actual server version.

**Never treat `maxTTL` as a session hard lifetime measured from `issuedAt`.** A reapplied relative TTL can shift the deadline; sessions must store a separate **`absoluteDeadline`**.

## 25. Temporary Data and SQL++ Indexes

Common queries:

- Find a user's export jobs by status.
- List reservations nearing expiration for scheduler processing.
- Find active sessions in an admin workflow.
- Analyze locked OTP counts (usually aggregated into telemetry rather than querying raw secrets).

SQL++ suits predicate queries when paired with appropriate indexes and scan consistency. Example:

~~~sql
SELECT META(j).id AS documentId, j.status, j.generatedAt
FROM `commerce`.`processing`.`export_jobs` AS j
WHERE j.status = "SUCCEEDED";
~~~

A document missing from SQL++ can result from the query plan/index, keyspace, or expiry. For a challenge/session with a known key, KV GET is a more direct check.

**Do not treat a SQL++ index as a scheduler that "finds every record at the exact millisecond of expiration."** Indexes are maintained asynchronously; to process reservation timeouts, use an idempotent scheduler and check deadline/status before mutating state.

## 26. Read Time vs. Business Deadline

Example:

~~~text
10:04:59.900  GET OTP succeeds
10:05:00.000  OTP reaches deadline
10:05:00.200  Service is about to accept OTP
~~~

If policy requires "not expired at the moment of acceptance," an earlier successful GET **is not enough**. Check the deadline in the same decision flow and handle concurrency. This is a *time-of-check/time-of-use* situation.

A single Couchbase operation cannot automatically form an atomic snapshot spanning arbitrary Java processing or external APIs. When validating before high-value side effects, use CAS/transactions/idempotency and define the decision point explicitly.

**Note:** `DocumentNotFoundException` only states the key no longer validly exists at operation time; it does not confirm expiration as opposed to deletion, never existing, or targeting the wrong collection. Timeouts also do not mean expired.

## 27. Reactive API: Subscriptions and Retries

The reactive SDK uses expiry similarly to the blocking SDK:

~~~java
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.InsertOptions;
import java.time.Instant;
import reactor.core.publisher.Mono;

Instant fixedDeadline = issuedAt.plusSeconds(300);

Mono<?> write = otpChallenges.reactive().insert(
        challengeKey,
        JsonObject.create()
                .put("subject", userId)
                .put("purpose", "LOGIN_STEP_UP"),
        InsertOptions.insertOptions().expiry(fixedDeadline)
);
~~~

This example demonstrates a **fixed deadline** and does not include all fields required for a production OTP.

- Creating a `Mono` does not run the mutation; a subscription is required.
- `retryWhen` or resubscribing can repeat the mutation; `insert` on an existing key may report key-exists, requiring reconciliation rather than generating a new key.
- Computing `Instant` outside the publisher prevents extending the deadline on retry.
- `Mono.timeout(Duration.ofSeconds(2))` is a pipeline timeout, not document TTL.
- Cancellation does not guarantee a mutation already sent to the server is rolled back.
- Never swallow all errors into `Mono.empty()`: outages, auth errors, and not-found differ.

For OTP verification, every reactive branch must preserve the exact same validation checks, CAS, and idempotency as the blocking path.

## 28. Application Caches Must Not Outlive Usage Rights

A service may cache session/OTP results in Caffeine/Redis or Reactor `Mono.cache(...)`. Cache TTL is a **different clock** from Couchbase expiry metadata.

For example, a Couchbase session expires after 20 minutes while the application cache keeps it for 1 hour. A cache hit can keep returning data that already expired on the server if the application fails to check the deadline.

Solutions:

1. Never cache raw OTPs/secrets.
2. For sessions, cap cache TTL at or below the effective deadline, and still invalidate on revoke/logout.
3. At high-security checkpoints, verify fresh state rather than trusting an old cached value.
4. Do not treat SQL++ `REQUEST_PLUS` as cache invalidation.
5. Design consistency when multiple services validate the same session.

Also never use `getAndTouch` merely to "refresh cache reads," since that extends expiry and can alter CAS.

## 29. Transactions, CAS, and External Side Effects

An OTP is used to approve a high-value operation:

~~~text
GET OTP → verify → CAS used=true → call payment
~~~

CAS ensures only one attempt updates the OTP state, yet **it does not create a distributed transaction with an external payment system outside Couchbase**. If the payment call fails after the OTP is consumed, you need retry/reconciliation/idempotency rules so you neither double-charge nor reuse the code.

Architectural options:

- Durable state machine for the approved operation.
- Outbox or job with an idempotency key.
- Couchbase transactions when related documents fall within supported scope and system limits.
- Reconciling external side-effect outcomes after ambiguous timeouts.

**Transaction timeout differs from TTL.** An expiring document does not automatically commit/roll back a payment; a committed transaction does not ensure the OTP was within its deadline if code failed to check the deadline at decision time.

## 30. Optimizing Performance Without Breaking Policy

Auth operations are often latency-sensitive, yet correctness must not be sacrificed:

| Operation | Typically Suitable Path | Notes |
| --- | --- | --- |
| Lookup session by token | SDK KV GET or repository by ID | Avoid unnecessary SQL++ queries |
| Renew session | Replace with CAS + effective deadline expiry | Never renew revoked/expired sessions |
| Verify OTP by challenge ID | KV GET + CAS mutation | Single use, attempt limit, fixed deadline |
| List export jobs by status | Indexed SQL++ | Accept index semantics, not as a TTL clock |
| Read-only cart | KV GET | Do not `getAndTouch` if renewal is unauthorized |
| Cart after edit | Replace/upsert with explicit expiry | Use CAS under contention |
| Cleanup needing no workflow | TTL | Avoid pointless delete jobs if policy only needs expiry |
| Deadline with side effects | Scheduler/job + state transition | TTL only assists cleanup |

Under high throughput, renewing a session on every request increases metadata mutations, CAS contention, and cost. You can **coalesce renewals** when remaining idle TTL drops below a threshold, provided hard deadlines and security policies remain intact.

## 31. Reading Expiry Metadata to Verify

Java SDK 3.x provides an API to request expiry metadata:

~~~java
import com.couchbase.client.java.kv.GetOptions;

var result = sessions.get(
        sessionKey,
        GetOptions.getOptions().withExpiry(true)
);

result.expiryTime().ifPresent(deadline ->
        System.out.println("Effective expiry: " + deadline)
);
~~~

`withExpiry(true)` requests expiry information in supported versions; `expiryTime()` typically returns an optional value. Do not assume an empty value always carries the exact same meaning across all versions. Once expired, a normal GET may no longer return the document for metadata inspection; therefore tests must capture expiry **immediately after insert/update**.

Compare:

1. `issuedAt` and the business deadline.
2. Expiry metadata observed from the server.
3. Server `maxTTL` effective on that collection.
4. Time the mutation was applied and rounding/resolution.
5. Any `touch`, `replace`, or `save` mutations that could alter expiry.

Never assert down to the nanosecond; use a reasonable tolerance.

## 32. Unit Testing: Session Policy

Use `Clock.fixed` so results never depend on real wall-clock test timing:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.assertThat;

class SessionExpiryPolicyTest {

    @Test
    void idleRenewalNeverExceedsAbsoluteDeadline() {
        Clock clock = Clock.fixed(
                Instant.parse("2026-12-01T16:50:00Z"),
                ZoneOffset.UTC
        );

        Instant deadline = SessionExpiryPolicy.nextDeadline(
                Instant.parse("2026-12-01T09:00:00Z"),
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

Additional cases:

- `issuedAt` in the future: reject or handle clock skew per policy.
- `now` past hard deadline: do not extend.
- Zero/negative idle TTL: validation fails.
- TTL must not exceed server config if full user-flow time is required.
- Session `revoked=true`: must not renew.

This test proves the math only; integration tests are required to prove Couchbase metadata.

## 33. Integration Testing: Sessions and OTPs

Run against a **dedicated test** bucket/scope/collection with least privilege and known `maxTTL`. Never alter production `maxTTL` to test.

| Scenario | What to Assert |
| --- | --- |
| Create session | Expiry metadata matches `min(idle, absolute)` |
| Renew valid session | New deadline does not exceed hard limit |
| Renew revoked session | Rejected, TTL not refreshed |
| Logout/remove session | Post-mutation KV lookup is no longer valid |
| Create OTP | Expiry metadata matches fixed deadline within tolerance |
| Enter wrong OTP | Attempts decrease, expiry is not extended |
| Concurrent OTP consumption | Only one CAS state transition succeeds |
| OTP expires between GET/REPLACE | Does not auto-upsert to recreate |
| Retry issuing OTP | Same operation identity and fixed deadline |
| Server `maxTTL` lower than policy | Test catches conflict prior to deployment |
| Cache/session invalidation | After logout, old cache can no longer authenticate |

### 33.1. Creating a Short-TTL Test Document

~~~java
import java.time.Duration;
import java.util.UUID;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.UpsertOptions;

String key = "ttl-it::" + UUID.randomUUID();

testCollection.upsert(
        key,
        JsonObject.create().put("kind", "test"),
        UpsertOptions.upsertOptions()
                .expiry(Duration.ofSeconds(5))
);
~~~

Immediately after writing, GET content and expiry metadata. After the deadline, perform bounded polling instead of sleeping exactly 5,000 milliseconds and asserting once.

### 33.2. Polling to Verify Expiration

With Awaitility (project test dependency):

~~~java
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;
import java.time.Duration;

await()
        .atMost(Duration.ofSeconds(15))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() -> {
            assertThat(testCollection.exists(key).exists()).isFalse();
        });
~~~

This is a test outline: it requires a Couchbase connection fixture, setup/cleanup, and environment tolerances. Prove the document was created **before** waiting for expiration; otherwise a test could "pass" simply because the key never existed.

## 34. Testing Concurrency and Ambiguous Write Outcomes

Tests that are easily overlooked:

1. Two requests verifying the exact same valid OTP from the same CAS → both must not be accepted as successful.
2. Concurrent wrong-attempt increment and valid verification → updates are not lost and the deadline is not reset.
3. Session revocation occurring between GET and renew REPLACE → CAS/not-found is handled without resurrecting the session.
4. TTL hitting its deadline between GET and mutation → returns expired/not-found rather than upserting.
5. Timeout creating an OTP → client reconciles rather than unconditionally issuing a new code.
6. Reactive retries/resubscriptions → do not create a new deadline.
7. Repository update followed by SDK update → expiry is not altered against policy.
8. Stale cache after revocation → system does not accept sensitive actions from cache alone.

In concurrency tests, do not rely on `Thread.sleep` to stumble into races. Use barriers, executors, or test harnesses coordinating requests and inspect CAS/state results; observe expiry metadata separately.

## 35. Operations: Layer-Appropriate Logs and Metrics

| Signal | Purpose |
| --- | --- |
| Session not-found/expired rate | Detect abnormal expiration policies |
| Revoke/logout count | Measure behavior and verify invalidation |
| Rate limit / OTP attempts | Detect brute force and delivery issues |
| CAS conflicts | Observe concurrent updates on sessions/OTPs |
| KV timeouts / ambiguous mutations | Distinguish outages from expirations |
| TOUCH / GET-AND-TOUCH volume | Prevent overly frequent renewals |
| Sampled expiry metadata in test/staging | Verify `maxTTL` and mapping |
| Query/index latency | Monitor SQL++ temporary data listings |
| Overdue RUNNING export jobs | Detect workflows needing recovery, not just cleanup |
| Idempotency duplicates prevented | Confirm retries do not repeat side effects |

Never log raw session tokens, OTPs, reset tokens, HMAC secrets, passwords, or full auth documents. Log anonymized correlation IDs, collection names, operation types, and error states compliant with security policies.

## 36. Common Mistakes

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| Session lasts past 8 hours | Renewing idle TTL without hard deadline | Compute `min(idleDeadline, hardDeadline)` |
| Revoked session still accepted | Stale cache or `getAndTouch` before validation | Check `revoked` and invalidate cache |
| OTP lives past 5 minutes | Update/retry reapplies relative TTL | Fixed `Instant` or preserve expiry |
| OTP accepted twice | Check-then-use without CAS | CAS state transition; succeed only after mutation |
| Wrong attempts fail to decrement counter reliably | Concurrent updates lost | CAS with bounded retries |
| OTP brute-forced | Missing attempt/rate limits | Rate limiting and challenge lifecycle |
| OTP leaked in logs | Unprotected logging/raw storage | HMAC/pepper, never log secrets |
| Cart disappears early | Server `maxTTL` shorter than app TTL | Check collection policy |
| Export job vanishes mid-run | TTL started too early | Separate job state and result TTL |
| Idempotency lost before retry window ends | TTL too short | Set retention per contract |
| Reservation expired yet inventory unreleased | Treating TTL as a scheduler | Dedicated job/event transitions |
| SDK path corrupts entity expiry | SDK does not read `@Document` | Pass expiry/preserve explicitly |
| SQL++ misses doc yet KV has it | Index/consistency/keyspace | Check KV by key and query plan |
| Timeout reported as expired | Misclassified exception | Separate not-found, timeout, and CAS |
| Reactive write never runs | Publisher unsubscribed | Check signals/subscriptions |
| Expired yet disk hasn't dropped | Logical expiry differs from physical purge | Check layer-appropriate server metrics |

## 37. Comprehensive Scenario Exercise

A checkout system has:

~~~text
commerce.auth.sessions
commerce.auth.otp_challenges
commerce.checkout.carts
commerce.checkout.reservations
commerce.processing.export_jobs
commerce.processing.temporary_results
~~~

Requirements:

- Session: 20-minute idle; max 8 hours; supports logout and revoke-all.
- Login step-up OTP: 5 minutes from issuance; max five attempts; succeeds once only.
- Cart: 30 minutes from latest edit, never renewed on view-only.
- Reservation: holds inventory until a 10-minute deadline; must release hold on timeout.
- Export result: downloadable for 24 hours after job succeeds.
- Idempotency key: must cover at least the gateway/client permitted retry window.
- Collection `sessions` currently has a 10-minute `maxTTL`; collection `exports` has a 2-hour `maxTTL`.
- Application uses repositories, direct SDK, and reactive endpoints.

**Practice Questions:**

1. Why do the session and export `maxTTL` settings conflict with requirements?
2. Write the formula for a session deadline issued at 09:00 with last activity at 16:50.
3. Why shouldn't `getAndTouch` be used to read an OTP or a potentially revoked session?
4. Design an OTP issuance command with `expiry(Instant)` and a stable challenge ID.
5. When incrementing failed attempts, should you preserve expiry or refresh TTL? Why?
6. How do two concurrent requests using the same OTP need CAS/state transitions?
7. Why can an OTP stored as a plain unsalted hash still be brute-forced offline?
8. Why shouldn't a RUNNING export job and DOWNLOADABLE result share the same TTL starting at job creation?
9. Why must idempotency key TTL be based on the retry window?
10. If a reservation document expires before the scheduler runs, where does the scheduler get data to release inventory?
11. How do you handle `AmbiguousTimeoutException` when issuing a code to avoid creating two challenges?
12. Write an integration test matrix comparing repository, SDK, and reactive expiry behavior.

**Guided Solutions:** sessions need idle + absolute deadlines plus revocation; OTPs need fixed deadlines, attempt caps, protected MACs, and CAS one-time consumption; temporary data must be classified by workflow stage; TTL is cleanup while side effects belong to an idempotent state machine/scheduler. Server `maxTTL` and the real write path govern expiry metadata.

## 38. Pre-Production Checklist

- [ ] Classified sessions, OTPs, tokens, carts, reservations, jobs, and idempotency keys by real retention.
- [ ] Session IDs/tokens have high entropy and are transmitted/stored securely.
- [ ] Sessions enforce idle TTL, absolute deadline, and logout/revoke mechanisms.
- [ ] Revoked or past-deadline sessions are never renewed.
- [ ] `getAndTouch` is not used blindly across all auth operations.
- [ ] OTPs have unique challenge IDs, subject/purpose, fixed deadlines, and one-time state.
- [ ] Raw OTPs are never stored or logged; MAC/hashing and secrets match the threat model.
- [ ] Rate limiting, attempt caps, and duplicate-issuance prevention are designed explicitly.
- [ ] OTP updates preserve expiry and use CAS where needed.
- [ ] Retries never extend deadlines or repeat external side effects.
- [ ] Idempotency and ambiguous-timeout handling are implemented.
- [ ] TTL is not relied upon as an immediate reservation-cancellation scheduler.
- [ ] Export job state and temporary results have separate TTL policies where needed.
- [ ] Idempotency retention spans the full retry window.
- [ ] Bucket/collection `maxTTL` aligns with business requirements.
- [ ] Entity mapping, repositories, templates, SDK, and SQL++ follow one unified policy.
- [ ] CAS/`@Version` controls concurrency without being mistaken for TTL.
- [ ] Session caches do not bypass revocation or hard deadlines.
- [ ] Reactive publishers are subscribed and retried with proper semantics.
- [ ] Unit tests use `Clock.fixed` and integration tests inspect expiry metadata.
- [ ] Tested expiration between GET/REPLACE and concurrent one-time consumption.
- [ ] Monitoring distinguishes not-found, timeout, CAS mismatch, and query lag.
- [ ] TTL is not treated as an immediate physical erasure guarantee from backups/replicas.

## 39. Summary

Designing sessions, verification codes, and temporary data with Couchbase requires **distinct lifecycle policies**. Sessions need sliding idle TTLs bounded by hard deadlines and revocation; OTPs need fixed deadlines, secret protection, attempt caps, and conditionally updated one-time consumption state; temporary data needs TTLs tied to the right **workflow stage**, never replacing schedulers or idempotency.

Spring Data Couchbase provides document mapping, repositories, and `CouchbaseTemplate`; the Couchbase Java SDK lets you specify `Duration`, `Instant`, `preserveExpiry`, and CAS. These write paths do not automatically share uniform semantics unless the application standardizes policy, and all remain subject to server `maxTTL`.

By keeping deadline ownership clear, checking state at the decision point, reading expiry metadata after mutations, and testing concurrency and retries, systems can use TTL for efficient cleanup while protecting the correctness and security of sessions, verification codes, and temporary data.
