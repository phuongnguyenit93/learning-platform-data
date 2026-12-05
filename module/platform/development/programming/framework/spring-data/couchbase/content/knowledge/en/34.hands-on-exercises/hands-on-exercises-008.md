# Storing Login Sessions with TTL and Verifying Expiration Renewal in Spring Data Couchbase

> **Chapter:** Hands-on Exercises  
> **Module:** `SPRING_DATA_COUCHBASE` — building the Couchbase access layer with Spring Data using document mapping, repositories, `CouchbaseTemplate`, and SQL++ queries; practicing buckets/scopes/collections, TTL, CAS, durability, and choosing reactive APIs to balance performance and correctness.

## 1. Context: How Long Should a Login Session Live?

After successful authentication, an application needs a **time-bounded session** so it does not re-verify the password on every request. A common pattern stores the session in Couchbase and lets it expire after a period of inactivity.

Suppose the lab uses:

~~~text
Idle timeout (sliding): 6 seconds
Absolute session lifetime: 20 seconds
Cookie/token: high-entropy random value
Couchbase key: session::<SHA-256 of token>
Keyspace: security_lab.auth.sessions
~~~

These are **very short durations for testing**, not recommended TTLs for real applications. Suppose a session is created at `12:00:00`:

| Timestamp | Action | Expected Result Under 6-Second Sliding TTL |
|---|---|---|
| 12:00:00 | Login, create document | Idle expiry around 12:00:06 |
| 12:00:03 | Valid request and TTL renewal | Idle expiry shifts near 12:00:09 |
| 12:00:07 | Read expiry metadata via SDK `get` without touching (for lab inspection) | Still alive thanks to prior renewal, and this inspection does not extend it |
| 12:00:10 | Inactive since 12:00:03 | Past the 12:00:09 idle deadline, rejected |
| 12:00:20 | Even with continuous activity | Reached absolute lifetime, no further renewals allowed |

Two kinds of limits must not be conflated:

- **Sliding/idle expiration:** a relative deadline recalculated after valid activity.
- **Absolute expiration:** a fixed cap from creation time regardless of continuous user activity.

This guide covers two modes: `@Document(touchOnRead = true)` to understand automatic sliding TTL, and **validating the session first then calling `touch` capped by the absolute deadline** for clearer authorization checks.

## 2. Objectives and Acceptance Criteria

After completing this exercise, you will be able to:

1. Configure a Couchbase bucket/scope/collection dedicated to sessions.
2. Explain that TTL is document metadata, not an automatic JSON `expiresAt` column.
3. Map an entity using `@Document(expiry, expiryUnit, touchOnRead)`, `@Id`, and `@Version`.
4. Save sessions with Spring Data `CouchbaseRepository.save` and read via `findById`.
5. Compare reads **without renewal** against `touchOnRead=true` in Spring Data.
6. Use Java SDK `getOptions().withExpiry(true)` and `GetResult.expiryTime()` to inspect actual expiration metadata.
7. Use `Collection.touch(id, Duration/Instant)` or `getAndTouch` to refresh expiry on the server.
8. Design authorization, idle timeout, and **hard cap** checks before renewal.
9. Distinguish `replace` dropping TTL, `preserveExpiry(true)`, and touch-only mutations.
10. Write real-time integration tests accounting for clock skew/resolution and asynchronous behavior.
11. Handle session not-found/expired/revoked, logout, ambiguous timeouts, multi-node setups, and TTL policies.
12. Explain why session TTL does not replace authentication, CSRF defense, token rotation, backup/DR, or revocation policies.

### 2.1. Lab Contract

| Scenario | Expected Behavior |
|---|---|
| Create session in lab environment | Persists document and returns an opaque token once |
| Read without renewal | TTL continues counting down |
| Valid read and refresh | Expiry metadata advances near `now + idleTimeout` without exceeding hard deadline |
| Access after idle TTL | Cannot authenticate with an expired session |
| Access after absolute deadline | Rejected even if document still exists or concurrent requests arrive |
| Logout | Removes document; old token is no longer valid |
| Read/refresh timeout | Neither assumes valid nor assumes logged out; classifies outcome |
| SQL++ query misses session | Never used as auth proof because indexes can lag |

**Security boundary:** the lab's session-issuing endpoint simulates an *already-authenticated* step; no controller here should be treated as a production login system without real authentication and authorization.

## 3. Understanding Couchbase TTL Before Writing Code

Couchbase stores **expiration metadata** attached to each KV document. Clients can set expiration via insert/upsert/replace options or via bucket/collection defaults.

~~~mermaid
flowchart LR
    Client["HTTP request"]
    App["Spring Boot<br/>Spring Data + Java SDK"]
    KV["Couchbase Data Service"]
    Doc["Session JSON body"]
    Exp["Expiry metadata"]
    Index["Query / GSI<br/>async via DCP"]
    Client --> App --> KV
    KV --> Doc
    KV --> Exp
    KV -.-> Index
~~~

Once a document passes its expiration time, KV operations treat it as expired/not found per server semantics. Physical cleanup/tombstone compaction on disk or GSI updates may lag asynchronously; **never** assume a document expires only when a background cleanup job runs.

### 3.1. TTL Is Not a JSON `expiresAt` Field

~~~json
{
  "userId": "user-42",
  "issuedAt": "2026-11-25T03:00:00Z",
  "absoluteExpiresAt": "2026-11-25T03:00:20Z",
  "status": "ACTIVE"
}
~~~

In the body above, `absoluteExpiresAt` is a **business constraint stored and checked by the application**. The real idle TTL lives in Couchbase metadata and **does not automatically appear** in JSON. Updating `absoluteExpiresAt` in the body **does not update** TTL metadata automatically.

### 3.2. TTL=0, Relative TTL, and Absolute Deadlines

- Without an explicit expiration or bucket/collection TTL setting, documents **do not expire automatically** by default.
- With `Duration.ofSeconds(6)`, the SDK sets a relative expiry measured from the server-side mutation.
- With `Instant`, the SDK sets a concrete expiration instant in UTC.
- With expiry `0`, never assume it means "delete immediately": in some KV options it means **no expiration**, though bucket/collection `maxTTL` can still enforce a default.
- Modern SDKs distinguish `Duration` and `Instant` so you do not manually convert Unix timestamps into seconds.

For sub-minute labs, use short `Duration` values for visibility. In production, always verify SDK/Server versions and **units**—never pass epoch milliseconds to an API expecting seconds.

### 3.3. Bucket/Collection `maxTTL` Can Override Desired Expiry

A bucket or collection with `maxTTL > 0` can both apply a default TTL and **cap** explicit expirations. For example, if a collection sets `maxTTL=4s` while Java code requests `6s`, the server caps expiration at 4s.

| Layer | Example | Effect to Check |
|---|---|---|
| Bucket `maxTTL` | 0 (no default enforced) | Not capped by bucket |
| Collection `maxTTL` | 4 seconds | Caps explicit session TTL at 4 seconds |
| Entity `@Document(expiry=6)` | 6 seconds | Effective only within `maxTTL` bounds |
| SDK `touch(Duration.ofSeconds(6))` | Resets to 6 seconds | Still subject to collection/bucket cap |
| Body `absoluteExpiresAt` | 20 seconds | **Application must check**; Couchbase ignores business fields |

Collection `maxTTL=0` typically inherits a nonzero bucket `maxTTL`—do not assume it means unlimited override. Whenever a collection needs a distinct expiration policy, a DBA should verify your Server version's inheritance semantics.

### 3.4. TTL Is Not Equivalent to Durability

Confirming a mutation with `MAJORITY` or `PERSIST_TO_MAJORITY` governs replication and disk persistence, not idle timeouts. Couchbase expiration processing has its own semantics and is not an exercise in synchronous durable writes per deletion. Never confuse durability levels with session timeout policies.

## 4. Fixed TTL, Sliding TTL, and Absolute Lifetime

~~~mermaid
flowchart TD
    Start["Valid login"]
    Fixed["Fixed TTL:<br/>expireAt = issuedAt + TTL"]
    Sliding["Sliding TTL:<br/>expireAt = last approved activity + idle TTL"]
    Hard["Absolute limit:<br/>hardExpiresAt = issuedAt + max lifetime"]
    Effective["Effective next expiry:<br/>min(now + idle TTL, hardExpiresAt)"]
    Start --> Fixed
    Start --> Sliding --> Effective
    Hard --> Effective
~~~

| Strategy | Pros | Risks / Caveats |
|---|---|---|
| **Fixed** | Easy to reason about; never extends indefinitely | Active users can still be logged out mid-task |
| **Sliding** | Smooth UX during active use | Unconditional refreshes let a session live forever |
| **Sliding + absolute cap** | Balances activity UX with max lifetime | Must persist and enforce hard deadline on refresh |
| **Threshold-based refresh** | Reduces KV write load | Trades idle-expiry precision per policy |
| **Logout / revoke** | Ends session immediately on demand | Must delete/mark session and guard races |

**Not every HTTP request counts as valid user activity.** Static asset fetches, health probes, unauthenticated calls, background polling, and crawlers must not automatically keep a sensitive session alive unless explicitly designed to do so.

## 5. Lab Architecture and Responsibility Boundaries

~~~mermaid
flowchart LR
    Browser["HTTP Client<br/>X-Lab-Session-Token"]
    Api["LabSessionController"]
    Service["SessionService<br/>validate + refresh"]
    Repo["SessionRepository<br/>Spring Data Couchbase"]
    SDK["Couchbase Java SDK Collection<br/>touch + expiry metadata"]
    Data["Data Service<br/>security_lab.auth.sessions"]
    Browser --> Api --> Service
    Service --> Repo --> Data
    Service --> SDK --> Data
~~~

The lab intentionally uses two API paths:

- **Spring Data Repository** saves entities and reads documents by ID **without** auto-refreshing.
- **Java SDK KV** updates expiry metadata via `touch(id, Instant)` and inspects it via `get(... withExpiry(true))`.

Do not mix expectations across the two paths by assuming Spring Data annotations apply to direct SDK calls. Conversely, SDK `touch` does not run service-layer validation automatically.

### 5.1. Why Not Use SQL++ for Session Lookup?

Because sessions are looked up from an opaque token → deterministic KV ID, `findById`/SDK `get` routes directly to the Data Service. SQL++ over GSI incurs index update lag, requires an index, and is unsuitable as the authoritative check for whether a bearer token is valid right now.

## 6. Environment Setup

### 6.1. Requirements

- JDK compatible with Spring Boot, e.g., Java 21.
- Maven/Gradle project generated via Spring Initializr.
- Spring Boot + Spring Web + Spring Data Couchbase + Validation + Spring Boot Test.
- Couchbase Server/Capella with bucket, scope, collection, and KV permissions.
- A **production-isolated lab** using synthetic users and test tokens.
- Reasonably synchronized clocks for hard-deadline tests.
- An HTTP client and Java SDK access to inspect expiration metadata.

### 6.2. Creating the Keyspace

~~~text
Bucket: security_lab
Scope: auth
Collection: sessions

Document ID: session::<64 hex characters SHA-256>
~~~

Create the keyspace using an authorized admin tool. Choose a Couchbase bucket or Ephemeral bucket according to persistence/durability needs, noting that **TTL is supported on appropriate bucket types**; if persistence is required, use a Couchbase bucket—never assume Ephemeral persists sessions to disk.

For this lab, avoid buckets/collections with a `maxTTL` shorter than 6 seconds or defaults conflicting with the experiment. Record current `maxTTL` and replica settings before running.

### 6.3. Maven Dependencies Fragment

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-couchbase</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

This is a **fragment** inside a Spring Initializr-generated project. Let the parent/BOM align compatible versions; avoid mixing mismatched Spring Data and Couchbase SDK major versions manually.

### 6.4. Suggested Source Layout

~~~text
src/main/java/com/example/session/
  SessionLabApplication.java
  SessionDocument.java
  SessionRepository.java
  SessionTokenFactory.java
  SessionService.java
  LabSessionController.java
  LabSessionErrorHandler.java
src/main/resources/application.yml
src/test/java/com/example/session/
  SessionTtlIntegrationTest.java
~~~

All Java code lives in package `com.example.session`. Classes/records shown below follow file-per-type layout; include the displayed imports when creating files in your project.

## 7. Spring Boot and Environment Configuration

~~~yaml
spring:
  couchbase:
    connection-string: "${CB_CONNECTION_STRING}"
    username: "${CB_USERNAME}"
    password: "${CB_PASSWORD}"
  data:
    couchbase:
      bucket-name: security_lab

# Test endpoints are active only when the ttl-lab profile is enabled.
# Never enable this profile in production.
server:
  port: 8080
~~~

Example lab environment:

~~~text
CB_CONNECTION_STRING=couchbase://127.0.0.1
CB_USERNAME=session-lab-runtime
CB_PASSWORD=<secret supplied by environment>
SPRING_PROFILES_ACTIVE=ttl-lab
~~~

With Capella, use `couchbases://...`, TLS, and valid certificate trust. Never commit credentials to Git or disable TLS to "fix" config errors.

Application and UTC clock:

~~~java
package com.example.session;

import java.time.Clock;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class SessionLabApplication {
    public static void main(String[] args) {
        SpringApplication.run(SessionLabApplication.class, args);
    }

    @Bean
    public Clock clock() {
        return Clock.systemUTC();
    }
}
~~~

`Clock` can be swapped with a test fixture to verify business hard-deadline logic; however, **real TTL runs on the server clock**, not a JUnit fake `Clock`. Never expect `Clock.fixed` to make Couchbase expire documents faster.

## 8. Spring Data Entity: Fixed Expiry, `touchOnRead` Disabled

Example Spring Data Couchbase entity with expiry metadata:

~~~java
package com.example.session;

import java.util.concurrent.TimeUnit;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document(
    expiry = 6,
    expiryUnit = TimeUnit.SECONDS,
    touchOnRead = false
)
@Scope("auth")
@Collection("sessions")
public class SessionDocument {
    @Id
    private String id;

    @Version
    private Long version;

    private String userId;
    private String issuedAt;
    private String absoluteExpiresAt;
    private String status;

    public SessionDocument() {}

    public SessionDocument(
            String id, String userId,
            String issuedAt,
            String absoluteExpiresAt,
            String status) {
        this.id = id;
        this.userId = userId;
        this.issuedAt = issuedAt;
        this.absoluteExpiresAt = absoluteExpiresAt;
        this.status = status;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public Long getVersion() { return version; }
    public void setVersion(Long version) {
        this.version = version;
    }

    public String getUserId() { return userId; }
    public void setUserId(String userId) {
        this.userId = userId;
    }

    public String getIssuedAt() { return issuedAt; }
    public void setIssuedAt(String issuedAt) {
        this.issuedAt = issuedAt;
    }

    public String getAbsoluteExpiresAt() {
        return absoluteExpiresAt;
    }
    public void setAbsoluteExpiresAt(String absoluteExpiresAt) {
        this.absoluteExpiresAt = absoluteExpiresAt;
    }

    public String getStatus() { return status; }
    public void setStatus(String status) {
        this.status = status;
    }
}
~~~

### 8.1. Annotation Meanings

- `@Document(expiry=6, expiryUnit=SECONDS)`: Spring Data persists the document with a 6-second TTL on supported mapping mutations.
- `touchOnRead=false`: direct reads via Spring Data **do not automatically reset TTL**, letting the service validate the session before refreshing.
- `@Id`: KV document key.
- `@Version`: CAS token in metadata for optimistic locking against concurrent updates; **not** a TTL or timestamp.
- `@Scope`, `@Collection`: targets `auth.sessions`.
- `absoluteExpiresAt`: application-managed constraint stored in JSON; the server does not enforce it as a hard cap.

**Important:** This `@Document` annotation **does not automatically apply** to direct SDK `collection.insert/replace` calls. Direct SDK calls must specify `expiry(...)` or `preserveExpiry(...)` explicitly.

### 8.2. Why Not Store the Raw Bearer Token in the Document?

If document bodies or logs are leaked, raw tokens could be used to hijack sessions. This exercise generates high-entropy random tokens and uses the **SHA-256 of the token** as the key suffix. Never store the raw token in the body, never put usernames/passwords in keys, and never log session tokens. Hashing a high-entropy random token differs fundamentally from hashing low-entropy passwords; **never use this scheme to store passwords**.

## 9. Repository for KV-Keyed Sessions

~~~java
package com.example.session;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface SessionRepository
        extends CouchbaseRepository<SessionDocument, String> {
}
~~~

Key operations:

~~~text
repository.save(sessionDocument)          -> KV mutation applying entity metadata
repository.findById(sessionDocumentId)    -> KV get by key
repository.deleteById(sessionDocumentId)  -> KV delete by key
~~~

No GSI or primary index is needed to `save`/`findById` a document by ID. `findAll` or querying by `userId` is a separate SQL++/Index Service path and should not be used for token authentication.

### 9.1. Observing Fixed TTL Without Renewal

Suppose a session is saved via repository and `touch` is never called:

~~~text
T0: save -> expiry near T0+6s
T0+2s: repository.findById -> still present, TTL not reset
T0+7s: repository.findById -> expected empty after expiration
~~~

With read-only access, this behaves as a fixed expiry. Next, we add `touch` to create sliding expiry. In tests, allow tolerances for wall-clock jitter and scheduling—never assert exact millisecond TTL equality.

## 10. Secure Token Generation and Deterministic Document IDs

In this lab, the **token** is minted once by the server after the user is authenticated, rather than derived from `userId` or a predictable timestamp.

~~~java
package com.example.session;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.util.Base64;
import java.util.HexFormat;
import java.util.regex.Pattern;

public final class SessionTokenFactory {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final Pattern TOKEN =
        Pattern.compile("[A-Za-z0-9_-]{43}");

    private SessionTokenFactory() {}

    public static String newToken() {
        byte[] raw = new byte[32];  // 256-bit secret
        RANDOM.nextBytes(raw);
        return Base64.getUrlEncoder()
            .withoutPadding().encodeToString(raw);
    }

    public static String keyFor(String rawToken) {
        if (rawToken == null ||
                !TOKEN.matcher(rawToken).matches()) {
            throw new IllegalArgumentException(
                "Invalid session token");
        }

        try {
            byte[] digest = MessageDigest
                .getInstance("SHA-256")
                .digest(rawToken.getBytes(StandardCharsets.UTF_8));
            return "session::" +
                HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException(impossible);
        }
    }
}
~~~

A 256-bit cryptographically secure random token makes brute-force guessing infeasible under normal conditions. Still, **the token is a bearer credential**: anyone holding it can impersonate the user unless endpoints enforce additional protections.

### 10.1. Do Not Mint a New Token on Every Refresh

~~~text
Login succeeds -> issue token T.
Active request -> reuse token T, refresh expiry of key hash(T).
Logout -> remove key hash(T).

Token rotation is a SEPARATE security workflow,
not a mandatory side effect of every touch.
~~~

After login or sensitive privilege changes, products may rotate tokens and manage grace windows. Never generate a new token inside a `refresh` method and forget to send the new cookie; the next request would look up the wrong key.

## 11. Spring Data's Automatic Touch-on-Read Mechanism

If the goal is solely a simple sliding TTL demo, Spring Data Couchbase supports configuring:

~~~java
// ALTERNATIVE version of the entity in section 8;
// do not declare two classes with the same name in one project.
@Document(
    expiry = 6,
    expiryUnit = java.util.concurrent.TimeUnit.SECONDS,
    touchOnRead = true
)
@Scope("auth")
@Collection("sessions")
public class SessionDocument {
    // Fields as in section 8.
}
~~~

In supported Spring Data versions, direct reads like `repository.findById(id)` and `CouchbaseTemplate.findById(...).one(id)` can use get-and-touch, resetting expiry to the annotation's duration.

### 11.1. Pros of Automatic Touch

- Minimal code.
- Fits simple "any read counts as activity" sessions.
- Easy to demonstrate sliding TTL in a lab using `findById`.
- Avoids calling SDK `touch` manually just to refresh idle time.

### 11.2. Security and Business Limitations

- A read **before the service checks authorization** may already refresh the TTL.
- `touchOnRead` does not enforce an `absoluteExpiresAt` field in the document body.
- Not every query/read path triggers touch; the annotation applies to **direct reads**, not SQL++ queries returning sessions.
- Another service using direct SDK `collection.get` will **not** apply Spring annotations.
- If you want "only authorized activity extends the session," use **manual refresh after validation** as shown next.
- If an expiration test calls `repository.findById` to "check" under touch-on-read, the check itself **keeps the session alive longer**.

**Takeaway comparing both modes:** `touchOnRead=true` suits simple demos/explicit opt-in; `touchOnRead=false` + explicit SDK `touch` keeps renewal preconditions and hard lifetimes firmly under service control.

## 12. `SessionService`: Reading, Validating, and Renewing Before the Hard Deadline

This exercise uses `@Document(touchOnRead=false)` from section 8. The repository reads the session via KV, the service checks status and absolute deadline, and Java SDK `touch(id, Instant)` updates TTL metadata. The new expiry is:

~~~text
nextExpiry = min(now + idleTimeout, absoluteExpiresAt)
~~~

Complete service:

~~~java
package com.example.session;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Optional;

import com.couchbase.client.core.error.DocumentNotFoundException;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetResult;
import org.springframework.stereotype.Service;

import static com.couchbase.client.java.kv.GetOptions.getOptions;

@Service
public class SessionService {
    public static final Duration IDLE = Duration.ofSeconds(6);
    public static final Duration HARD = Duration.ofSeconds(20);

    private final SessionRepository repository;
    private final Collection sessions;
    private final Clock clock;

    public SessionService(
            SessionRepository repository,
            Cluster cluster, Clock clock) {
        this.repository = repository;
        this.sessions = cluster.bucket("security_lab")
            .scope("auth").collection("sessions");
        this.clock = clock;
    }

    public record Issued(
        String token, String userId,
        Instant initialExpiresAt, Instant hardExpiresAt
    ) {}

    public record Active(
        String userId, Instant renewedExpiresAt,
        Instant hardExpiresAt
    ) {}

    public Issued issueAfterSuccessfulAuthentication(
            String authenticatedUserId) {
        // Call only after the user is genuinely authenticated.
        // The ttl-lab profile controller simulates this step.
        if (authenticatedUserId == null ||
                authenticatedUserId.isBlank()) {
            throw new IllegalArgumentException("Invalid user");
        }

        String token = SessionTokenFactory.newToken();
        Instant now = clock.instant();
        Instant hardDeadline = now.plus(HARD);
        String id = SessionTokenFactory.keyFor(token);

        var doc = new SessionDocument(
            id, authenticatedUserId, now.toString(),
            hardDeadline.toString(), "ACTIVE"
        );

        // Spring Data @Document(expiry=6,...) applies initial TTL.
        repository.save(doc);

        return new Issued(token, authenticatedUserId,
            now.plus(IDLE), hardDeadline);
    }

    public Active authenticateAndRenew(String rawToken) {
        final String id;
        try {
            id = SessionTokenFactory.keyFor(rawToken);
        } catch (IllegalArgumentException invalid) {
            throw new SessionRejected("Invalid session");
        }

        final SessionDocument doc;
        try {
            doc = repository.findById(id)
                .orElseThrow(() ->
                    new SessionRejected("Session expired"));
        } catch (SessionRejected expected) {
            throw expected;
        } catch (RuntimeException dbFailure) {
            throw new StorageUnavailable(
                "Session lookup failed", dbFailure);
        }

        Instant now = clock.instant();
        final Instant hardDeadline;
        try {
            hardDeadline =
                Instant.parse(doc.getAbsoluteExpiresAt());
        } catch (RuntimeException invalidBody) {
            // Corrupt data -> fail closed.
            throw new SessionRejected("Session invalid");
        }

        if (!"ACTIVE".equals(doc.getStatus()) ||
                !now.isBefore(hardDeadline)) {
            throw new SessionRejected("Session no longer valid");
        }

        // Production also requires checking disabled users, tenant,
        // roles/MFA/revocation against authoritative sources.
        Instant idleDeadline = now.plus(IDLE);
        Instant nextExpiry =
            idleDeadline.isBefore(hardDeadline)
                ? idleDeadline : hardDeadline;

        if (!nextExpiry.isAfter(now)) {
            throw new SessionRejected("Hard deadline reached");
        }

        try {
            // Update only expiry metadata without rewriting JSON.
            sessions.touch(id, nextExpiry);
        } catch (DocumentNotFoundException gone) {
            throw new SessionRejected(
                "Session expired during refresh");
        } catch (RuntimeException touchFailure) {
            throw new StorageUnavailable(
                "Could not confirm TTL refresh", touchFailure);
        }

        return new Active(
            doc.getUserId(), nextExpiry, hardDeadline);
    }

    public void logout(String rawToken) {
        final String id;
        try {
            id = SessionTokenFactory.keyFor(rawToken);
        } catch (IllegalArgumentException invalid) {
            // Idempotent logout: do not reveal whether token existed.
            return;
        }

        try {
            sessions.remove(id);
        } catch (DocumentNotFoundException alreadyGone) {
            // Final state is already session removed.
        } catch (RuntimeException error) {
            throw new StorageUnavailable(
                "Could not confirm logout", error);
        }
    }

    // Strictly for lab diagnostics and integration tests.
    public Optional<Instant> expiryForLab(String rawToken) {
        String id = SessionTokenFactory.keyFor(rawToken);
        try {
            GetResult result = sessions.get(
                id, getOptions().withExpiry(true));
            return result.expiryTime();
        } catch (DocumentNotFoundException notFound) {
            return Optional.empty();
        }
    }

    public static class SessionRejected
            extends RuntimeException {
        public SessionRejected(String message) {
            super(message);
        }
    }

    public static class StorageUnavailable
            extends RuntimeException {
        public StorageUnavailable(
                String message, Throwable cause) {
            super(message, cause);
        }
    }
}
~~~

### 12.1. Two Clocks Are Not Identical

`clock.instant()` reads application time, whereas Couchbase computes expiration from server time and metadata. With NTP drift or differing timer granularity, boundary checks may vary slightly around exact milliseconds. Tests should verify **deadline progression** with reasonable tolerances rather than asserting nanosecond equality.

### 12.2. Why Reject Requests When Refresh Fails?

`touch` can time out after the server already applied it. For login sessions, this example chooses **fail closed**: never treat a request as authenticated when validation/renewal could not be confirmed; return an availability error so clients can perform bounded retries. Never generate a new session on timeout.

`StorageUnavailable` represents an **unverified backend state**, distinct from `SessionRejected` where the session genuinely does not exist, is invalid, or has expired.

### 12.3. Race Between Read and Touch

`findById` and `touch` are **two separate KV operations**, not a transaction. If logout deletes the key between them, `touch` throws `DocumentNotFoundException` and the request is rejected. If an admin flips `status=REVOKED` without deleting the key between the two calls, an in-flight request could still touch; strict revocation policies must consult authoritative state or use a dedicated conditional mutation protocol.

### 12.4. `touch` Does Not Write `lastActivityAt` into JSON

Updating expiry metadata does not add a new access timestamp inside the JSON body. If per-request auditing is needed, emit separate telemetry or update the body with CAS while accounting for contention costs. Never infer real TTL from an un-updated JSON field.

## 13. Test Controller: Enabled Strictly Under the `ttl-lab` Profile

The controller below **does not verify passwords** and must never be deployed as a real login endpoint. It simulates an "already-authenticated" state strictly to focus on TTL mechanics. Production applications must call `issueAfterSuccessfulAuthentication` only after real Spring Security/IdP authentication.

~~~java
package com.example.session;

import java.time.Instant;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

@RestController
@Profile("ttl-lab")
@RequestMapping("/lab/sessions")
public class LabSessionController {
    private final SessionService service;

    public LabSessionController(SessionService service) {
        this.service = service;
    }

    public record StartRequest(
        @NotBlank String userId
    ) {}
    public record StartResponse(
        String token,
        String userId,
        Instant expiresAt,
        Instant absoluteExpiresAt
    ) {}
    public record MeResponse(
        String userId,
        Instant expiresAt,
        Instant absoluteExpiresAt
    ) {}

    @PostMapping("/start")
    @ResponseStatus(HttpStatus.CREATED)
    public StartResponse start(
            @Valid @RequestBody StartRequest request) {
        var issued = service
            .issueAfterSuccessfulAuthentication(
                request.userId());
        return new StartResponse(
            issued.token(), issued.userId(),
            issued.initialExpiresAt(),
            issued.hardExpiresAt());
    }

    @GetMapping("/me")
    public MeResponse me(
            @RequestHeader("X-Lab-Session-Token")
            String rawToken) {
        var active = service.authenticateAndRenew(rawToken);
        return new MeResponse(
            active.userId(), active.renewedExpiresAt(),
            active.hardExpiresAt());
    }

    @PostMapping("/logout")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void logout(
            @RequestHeader("X-Lab-Session-Token")
            String rawToken) {
        service.logout(rawToken);
    }
}
~~~

### 13.1. Why Not Use Cookies Directly in the Demo?

The `X-Lab-Session-Token` header lets `curl`/Postman pass tokens explicitly during learning without setting up full Spring Security/CSRF/cookie machinery. **Never infer that arbitrary custom headers should be used in production.**

For real browsers, a standard choice is an opaque token in a cookie:

~~~http
Set-Cookie: SESSION=<opaque-token>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Configure domain/path, CSRF, `SameSite`, absolute expiry, token rotation, session fixation defenses, and complete authentication. Never place tokens in URL query strings, access logs, or arbitrary `localStorage`.

### 13.2. Never Let Callers Claim Arbitrary `userId` Values

The lab lets any `userId` mint a session to practice TTL. Production systems **must never** issue tokens based solely on a `userId` in the request body. User identity must come from an authenticated principal, checking roles, disabled state, tenant, and MFA as required.

## 14. Error Handler: Distinguishing Expired Sessions from Data Service Outages

~~~java
package com.example.session;

import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
@Profile("ttl-lab")
public class LabSessionErrorHandler {
    @ExceptionHandler(SessionService.SessionRejected.class)
    public ResponseEntity<ProblemDetail> rejected(
            SessionService.SessionRejected e) {
        return response(HttpStatus.UNAUTHORIZED,
            "SESSION_INVALID_OR_EXPIRED",
            "Session is invalid or has expired.");
    }

    @ExceptionHandler(SessionService.StorageUnavailable.class)
    public ResponseEntity<ProblemDetail> unavailable(
            SessionService.StorageUnavailable e) {
        return response(HttpStatus.SERVICE_UNAVAILABLE,
            "SESSION_BACKEND_UNAVAILABLE",
            "Unable to verify session; please retry.");
    }

    @ExceptionHandler(IllegalArgumentException.class)
    public ResponseEntity<ProblemDetail> badInput(
            IllegalArgumentException e) {
        return response(HttpStatus.BAD_REQUEST,
            "SESSION_INPUT_INVALID", "Invalid input.");
    }

    private ResponseEntity<ProblemDetail> response(
            HttpStatus status, String code, String detail) {
        ProblemDetail body =
            ProblemDetail.forStatusAndDetail(status, detail);
        body.setProperty("code", code);
        return ResponseEntity.status(status).body(body);
    }
}
~~~

| Status | When? | Handling |
|---|---|---|
| 201 | Session issued in lab | Keep test token safe |
| 200 | Valid session renewed per policy | Continue processing |
| 204 | Logout succeeds or token already gone | Clear token client-side |
| 400 | Invalid simulated session-creation input | Fix request |
| 401 | Bad token / idle expired / past hard deadline | Re-authenticate |
| 503 | Unable to verify/refresh due to cluster error | Bounded retry; do not treat as logout |

Never map every database `RuntimeException` to `401`. A Couchbase timeout or missing read permission is an availability or configuration error, not proof the user logged out.

## 15. HTTP Walkthrough with a 6-Second Session

### 15.1. Create Session

~~~http
POST /lab/sessions/start HTTP/1.1
Host: localhost:8080
Content-Type: application/json

{"userId":"user-lab-42"}
~~~

Under the `ttl-lab` profile, sample response:

~~~json
{
  "token": "<43 random base64url chars>",
  "userId": "user-lab-42",
  "expiresAt": "2026-11-25T03:00:06Z",
  "absoluteExpiresAt": "2026-11-25T03:00:20Z"
}
~~~

`expiresAt` is calculated on the application side for illustration, **not read back from server metadata**. If bucket/collection `maxTTL` is below 6 seconds, actual server expiration will be shorter.

### 15.2. Activity and Refresh

~~~http
GET /lab/sessions/me HTTP/1.1
Host: localhost:8080
X-Lab-Session-Token: <test token>
~~~

Expect `200`, matching `userId`, and `expiresAt` near `now+6s`. After ~3 seconds, call `/me` again to renew; inspect expiry metadata to confirm **post-refresh expiry moved further into the future**.

### 15.3. Inactivity Beyond Idle Timeout

After the last refresh, wait more than 6 seconds plus a buffer without calling `/me`. Then call `/me`: expect `401` because the document expired. Never call `/me` while "waiting for the session to expire," as doing so refreshes it.

### 15.4. Logout

~~~http
POST /lab/sessions/logout HTTP/1.1
Host: localhost:8080
X-Lab-Session-Token: <token>
~~~

Expect `204`. A subsequent `/me` request with the logged-out token returns `401` once removal succeeds. If `remove` times out, the service returns `503` instead of claiming revocation definitely succeeded.

## 16. Inspecting Actual Expiration Metadata with `withExpiry`

Spring Data Repositories primarily return entity bodies; expiry does not appear automatically as a JSON field. The Java SDK supports requesting expiry metadata:

~~~java
import static com.couchbase.client.java.kv.GetOptions.getOptions;

import java.time.Instant;
import java.util.Optional;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetResult;

Collection collection = cluster
    .bucket("security_lab")
    .scope("auth")
    .collection("sessions");

String id = SessionTokenFactory.keyFor(rawSessionToken);
GetResult result = collection.get(
    id, getOptions().withExpiry(true));

Optional<Instant> metadataExpiry = result.expiryTime();
metadataExpiry.ifPresent(expiry ->
    System.out.println("Lab expiry: " + expiry));
~~~

`cluster` and `rawSessionToken` are assumed configured in test code; never log real tokens.

### 16.1. Distinguishing Two `Optional` Cases

- An empty `expiryTime()` does not mean the document expired; it may have no expiry set or `withExpiry(true)` was omitted.
- Once a document expires, `collection.get(id)` throws `DocumentNotFoundException`. Never treat `Optional.empty()` from `expiryTime()` as a logout signal.

### 16.2. Assert Within Ranges, Not Nanosecond Equality

Reasonable assertions check that expiry lies near `now+6s` within scheduling/rounding tolerances. Never assert `expiry.equals(Instant.now().plusSeconds(6))` because two clock reads occur at different instants.

## 17. Java SDK: `touch` and `getAndTouch`

### 17.1. Relative TTL Renewal

~~~java
import java.time.Duration;
import com.couchbase.client.java.kv.MutationResult;

MutationResult mutation =
    collection.touch(id, Duration.ofSeconds(6));
~~~

`touch` updates expiry only on an existing document; it **never resurrects** a deleted or expired session.

### 17.2. Renewing Up to an Absolute Deadline

~~~java
import java.time.Instant;

Instant nextExpiry = Instant.now().plusSeconds(6);
Instant hard = Instant.parse(
    sessionDocument.getAbsoluteExpiresAt());

if (nextExpiry.isAfter(hard)) {
    nextExpiry = hard;
}
collection.touch(id, nextExpiry);
~~~

Assumes `sessionDocument` was already checked for active status and hard deadline. The SDK `Instant` overload avoids converting epoch milliseconds to seconds manually and matches fixed caps cleanly.

### 17.3. Reading and Renewing in One KV Operation

~~~java
import java.time.Duration;
import com.couchbase.client.java.kv.GetResult;

GetResult result =
    collection.getAndTouch(id, Duration.ofSeconds(6));

String userId =
    result.contentAsObject().getString("userId");
~~~

`getAndTouch` works well when every successful read is **permitted** to extend the session. However, if authorization, revocation, or hard-deadline checks must run **before renewal**, `getAndTouch` refreshes before your code inspects the body. The main lab uses an explicit two-step read → validate → touch flow.

### 17.4. Atomic Get-and-Touch Is Not Atomic Authorization

`getAndTouch` combines read and expiry update on the server—it **does not** integrate application-level checks for disabled users, roles, or tenants. Strict revocation still requires dedicated checks.

## 18. `expiryExpression` Reading from Spring Properties

Instead of hardcoding seconds, Spring Data supports:

~~~yaml
app:
  session:
    idle-seconds: 6
~~~

~~~java
// ALTERNATIVE annotation configuration for section 8.
@Document(
    expiryExpression = "${app.session.idle-seconds}",
    expiryUnit = java.util.concurrent.TimeUnit.SECONDS,
    touchOnRead = false
)
@Scope("auth")
@Collection("sessions")
public class SessionDocument {
    // Fields as in section 8.
}
~~~

`expiryExpression` resolves Spring property placeholders—not arbitrary SpEL expressions. Never specify both `expiry` and `expiryExpression` together.

**Changing config does not update all older documents:** TTL metadata on previously stored sessions changes only upon operations that set or reset expiry. Test policy transitions rather than assuming "changing YAML updates all existing sessions immediately."

## 19. `replace`/`upsert` Can Reset TTL If You Are Not Careful

A `replace` omitting expiry or `preserveExpiry` can wipe out the old TTL or apply an unintended default:

~~~java
// ANTI-PATTERN if preserving existing TTL is required:
collection.replace(id, updatedJson);
~~~

To update the body while preserving metadata expiration (Couchbase Server 7.0+ per SDK docs):

~~~java
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

collection.replace(
    id, updatedJson,
    replaceOptions().preserveExpiry(true));
~~~

Combine with CAS when multiple writers exist:

~~~java
var before = collection.get(
    id, getOptions().withExpiry(true));

collection.replace(
    id, updatedJson,
    replaceOptions()
        .cas(before.cas())
        .preserveExpiry(true)
);
~~~

### 19.1. When Refreshing During `replace`

~~~java
collection.replace(
    id, updatedJson,
    replaceOptions()
        .cas(before.cas())
        .expiry(Duration.ofSeconds(6))
);
~~~

This implements **refresh upon write**, distinct from preserving TTL. When enforcing a hard cap, pass a capped `Instant` just as in the service. Never combine `preserveExpiry(true)` and `expiry(...)` on the same operation expecting implicit precedence.

### 19.2. CAS and Spring Data Annotations

`@Version` tracks the document CAS. Because SDK `touch` mutates metadata, CAS can advance relative to an entity read earlier by Spring Data; subsequent updates need the current CAS. Never manually increment version; re-read or standardize on one mutation protocol.

### 19.3. Interaction Between Two Policies

If an entity specifies `@Document(expiry=6)` while the SDK calls `touch(id, Duration.ofSeconds(12))`, a later `repository.save` can overwrite expiry back to 6 seconds from mapping metadata. Assign **a single owner of the TTL policy** so expirations do not unpredictably extend and shrink.

## 20. When Is Sliding TTL Verified?

| Observation | Valid Conclusion | Invalid Conclusion |
|---|---|---|
| `repository.save` succeeds | Entity written with effective metadata | User was genuinely authenticated |
| `repository.findById` with `touchOnRead=false` | KV read without intentional refresh | No other request touched the session |
| `touch(id, Instant)` succeeds | Expiry metadata updated per server rules | Browser cookie/JWT updated automatically |
| `getAndTouch` succeeds | KV read + refresh succeeded | Authorization checked prior to refresh |
| `findById` empty after TTL | Session no longer accessible by key | Physical disk compaction finished |
| `maxTTL` 4s, client asks 6s | Server may cap at 4s | All sessions live the full 6s |
| `logout remove` succeeds | Session document deleted | In-flight requests were aborted |
| `findByQuery` returns no rows | GSI lagging or no match | Session definitely expired |

## 21. Races and Concurrency When Multiple Requests Share a Token

Two browser tabs or API instances can concurrently read `ACTIVE` and compute two different deadlines:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant KV as Couchbase KV
    A->>KV: FIND id
    B->>KV: FIND id
    KV-->>A: ACTIVE
    KV-->>B: ACTIVE
    A->>KV: TOUCH expiry=T+6
    B->>KV: TOUCH expiry=T+5
    Note over KV: Later arrival can shorten TTL
~~~

Unconditional `touch` can **shorten expiry** if a slower request computing an older deadline hits KV last. When you need a "never-decreasing expiry" invariant:

- Use a conditional CAS update checking current expiry with bounded retries.
- Or accept small bounded drift within typical session SLOs.
- Reduce touch frequency by refreshing only past an activity threshold.
- Always enforce the hard cap regardless of concurrency.

### 21.1. Race with Logout/Revocation

If logout removes the document before `touch`, `touch` returns not-found. If logout removes after `touch`, the document is deleted anyway. However, if revocation only updates a JSON field and a concurrent request read the old state beforehand, that request may still authorize/touch within the race window. High-sensitivity sessions need stronger revocation checks rather than assuming TTL resolves races.

## 22. Error Classification in This Exercise

| Scenario | Signal | Handling |
|---|---|---|
| Malformed token | Fails 43-char regex | `401`, no Couchbase call |
| Idle session expired | KV missing/expired | `401`, re-authenticate |
| Past hard deadline | `absoluteExpiresAt` in the past | `401`, do not `touch` |
| Logged out | Key removed | `401` |
| Read Data Service timeout | Body unverified | `503`, do not treat as logout |
| Touch timeout | Metadata mutation outcome unknown | Fail closed, bounded retry |
| Short bucket/collection `maxTTL` | Actual expiry shorter than code expects | Check config and metadata |
| App clock skew | Hard cap drifts from server | Sync NTP, widen test margins |
| Stale SQL++ query | Index lagging | Use KV ID for auth |
| `replace` forgot `preserveExpiry` | TTL reset | Use explicit expiry or `preserveExpiry` |
| Two overlapping touches | Final expiry shifts backward | Evaluate monotonic update protocol |
| User disabled while session `ACTIVE` | Business authorization mismatch | Check authoritative user state |

## 23. Testing Strategy: Must Use Real Server TTL

A pure Java test using `Clock.fixed` tests only service time comparisons; **it does not make Couchbase expire documents faster**. To prove TTL behavior, run integration tests against a real collection.

| Test Group | Needs Couchbase? | What It Verifies |
|---|---|---|
| Token generation & ID hashing | No | 43-char base64url token, deterministic SHA-256 ID |
| `min(idle, hard)` helper | No | Expiry never exceeds absolute cap |
| `@Document(expiry=6)` mapping | Yes | Document created with expiry metadata |
| `findById` with `touchOnRead=false` | Yes | Reading alone does not renew TTL |
| SDK `touch(id, Instant)` | Yes | Expiry metadata advances per policy |
| SDK `getAndTouch` | Yes | Read + refresh in one KV call |
| Logout | Yes | Deletes doc; old token rejected |
| `maxTTL` lower than code | Yes, authorized lab config | Server caps expiry |
| Data node timeout | Lab orchestrator/fault proxy | Separates `401` from `503` |
| Real Spring Security/login | Separate auth environment | Out of scope for fake-token demo |

### 23.1. Pre-Integration-Test Notes

1. Use dedicated `security_lab` bucket, `auth` scope, `sessions` collection with synthetic data.
2. Runtime account has scoped KV permissions.
3. Note bucket/collection `maxTTL` and clock drift.
4. Enable tests only when `RUN_CB_TTL_IT=true`; never run against production.
5. Never query SQL++ to prove a document expired; check KV by ID.
6. Include timing buffers in tests; never assert exact milliseconds.
7. Ensure health probes or test helpers do not call `authenticateAndRenew` while waiting for expiration—they would renew the TTL.
8. Never log tokens in test reports; log redacted ID hashes if needed.

## 24. Integration Test: TTL Expires Without Activity

~~~java
package com.example.session;

import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
@EnabledIfEnvironmentVariable(
    named = "RUN_CB_TTL_IT",
    matches = "true"
)
class SessionTtlIntegrationTest {

    @Autowired SessionService service;
    @Autowired SessionRepository repository;

    @Test
    void sessionExpiresAfterIdleWithoutRenewal()
            throws InterruptedException {
        var issued = service
            .issueAfterSuccessfulAuthentication("lab-user-001");

        String key = SessionTokenFactory.keyFor(issued.token());

        try {
            assertTrue(repository.findById(key).isPresent());
            assertTrue(
                service.expiryForLab(issued.token()).isPresent());

            // @Document(expiry=6), no touch.
            // 8 seconds includes buffer for lab delays.
            Thread.sleep(8_000);

            assertTrue(repository.findById(key).isEmpty());
            assertThrows(
                SessionService.SessionRejected.class,
                () -> service.authenticateAndRenew(
                    issued.token())
            );
        } finally {
            service.logout(issued.token());
        }
    }
}
~~~

Expected result: the document receives a TTL on insert, and after exceeding the idle timeout, KV no longer returns it by key. `repository.findById` does not reset TTL because `touchOnRead=false`.

### 24.1. Never Sleep Barely Past 6 Seconds

`Thread.sleep(6_001)` followed by an assertion lands right on the boundary under latency, scheduling, and clock granularity jitter. In real-time CI tests, use a generous buffer or bounded polling until expiration. **Never change production timeouts just to hide a flaky test.**

### 24.2. Cleanup After Expiration

`logout` in `finally` is idempotent once the document has expired, avoiding leftover test sessions if an assertion fails early. Always run on an isolated test bucket so cleanup cannot touch others' data.

## 25. Integration Test: Refresh Extends Session Past Original Deadline

Compare **expiry metadata before and after**; checking `issuedAt` in the body is insufficient.

~~~java
package com.example.session;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.time.Instant;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
@EnabledIfEnvironmentVariable(
    named = "RUN_CB_TTL_IT", matches = "true"
)
class SessionRefreshIntegrationTest {

    @Autowired SessionService service;
    @Autowired SessionRepository repository;

    @Test
    void activityRenewsExpiryBeyondOriginalDeadline()
            throws InterruptedException {
        var issued = service
            .issueAfterSuccessfulAuthentication("lab-user-002");
        String id = SessionTokenFactory.keyFor(issued.token());

        try {
            Instant original =
                service.expiryForLab(issued.token())
                    .orElseThrow();

            Thread.sleep(2_500);

            // Service: findById + validate + touch(Instant).
            var active = service.authenticateAndRenew(
                issued.token());
            assertEquals("lab-user-002", active.userId());

            Instant renewed =
                service.expiryForLab(issued.token())
                    .orElseThrow();

            assertTrue(renewed.isAfter(original));
            assertFalse(
                renewed.isAfter(active.hardExpiresAt()));

            // Wait past the OLD deadline, but still before
            // the NEW deadline. DO NOT call /me while waiting.
            sleepUntil(original.plusMillis(600));
            assertTrue(repository.findById(id).isPresent());

            // Wait past the NEW deadline without touching.
            sleepUntil(renewed.plusSeconds(2));
            assertTrue(repository.findById(id).isEmpty());
        } finally {
            service.logout(issued.token());
        }
    }

    private static void sleepUntil(Instant target)
            throws InterruptedException {
        long delay = Math.max(
            0L, Duration.between(
                Instant.now(), target).toMillis()
        );
        Thread.sleep(delay);
    }
}
~~~

**This timing test needs a stable environment.** Under heavy load or large clock skew, `original.plusMillis(600)` could pass the renewed deadline; in that case skip/retry appropriately on a suitable environment or use wider guard intervals—**never** conclude the implementation is wrong from one timing-jitter failure. On a dedicated lab, you can raise practice TTLs to 10–15 seconds for wider safety margins.

### 25.1. Avoid Self-Invalidating Tests

If the entity has `touchOnRead=true`, `repository.findById(id)` at the end of the test refreshes the session while checking it. This lab intentionally uses `touchOnRead=false`; for automatic mode, inspect with SDK `get(... withExpiry(true))` **which does not touch**, or perform the final read only after expiration is certain.

### 25.2. Test Reads Do Not Use GSI

`findById(id)` queries by KV key without the Query Service. Switching to `findByUserId` introduces index lag that can skew assertions. Always use the token-hashed document ID for TTL assertions.

## 26. Testing Hard Deadlines Without Waiting a Full 20 Seconds

In the lab, you can create a session and **update business field `absoluteExpiresAt`** via a valid replace to simulate a near hard cap, then verify the service rejects it even while the document remains alive in KV under TTL.

~~~java
// Example inside a @SpringBootTest having
// @Autowired SessionService service;
// @Autowired SessionRepository repository;

var issued = service.issueAfterSuccessfulAuthentication(
    "lab-user-hard");

String id = SessionTokenFactory.keyFor(issued.token());

var document = repository.findById(id).orElseThrow();
document.setAbsoluteExpiresAt(
    java.time.Instant.now()
        .plusSeconds(2).toString());

// Entity has @Version -> updates via CAS; may reset
// TTL to 6 seconds per @Document metadata.
repository.save(document);

Thread.sleep(2_500);

assertThrows(
    SessionService.SessionRejected.class,
    () -> service.authenticateAndRenew(issued.token())
);

// Separate cleanup after assertions.
service.logout(issued.token());
~~~

This test simulates being past the hard cap; it **does not prove** the server enforces `absoluteExpiresAt`. The service itself compares the timestamp and rejects the request. A raw `get(id)` may still see the body within the TTL window, yet access is no longer valid.

### 26.1. Hard Deadlines Must Never Slide on Refresh

`absoluteExpiresAt` is fixed at `issuedAt + HARD`. Only the idle deadline slides; never shift the hard deadline forward from `lastRequestAt`. If every touch pushed the hard deadline forward, you would lose absolute lifetime bounds.

## 27. Testing `touchOnRead=true` Separately

To verify Spring Data's automatic refresh:

1. Use an **alternative entity** annotated with `@Document(expiry=6, touchOnRead=true)`.
2. Create a session and inspect expiry metadata via SDK `getOptions().withExpiry(true)`.
3. Wait ~2–3 seconds.
4. Call `repository.findById(id)`.
5. Inspect expiry metadata again and confirm it moved further into the future.
6. Wait past the old deadline yet before the new deadline and verify the document still exists.
7. Never call `repository.findById` repeatedly while waiting for idle expiration, as each read renews it.

**Keep only one `SessionDocument` class in a given project.** Never declare two identically named classes in the same package or assume annotations change dynamically at runtime.

### 27.1. Why Not Use Automatic Mode with Hard Caps?

`touchOnRead=true` does not read `absoluteExpiresAt` and compare `now` before touching. Thus a direct read can extend expiry metadata even when the service subsequently rejects the session. When a hard cap is mandatory, use an explicit policy or equivalent guard.

## 28. Hands-On Check of Collection `maxTTL`

This configuration experiment is **performed strictly by a DBA/SRE in the lab**:

~~~text
Case A:
  Bucket maxTTL: 0
  Collection maxTTL: 0 or unset
  Entity expiry: 6 seconds
  Expected: metadata around 6 seconds

Case B:
  Collection maxTTL: 4 seconds
  Entity expiry: 6 seconds
  Expected: server caps expiry at 4 seconds

Case C:
  SDK touch requests 10 seconds on collection with maxTTL 4
  Expected: effective expiry remains capped by policy
~~~

Never change `maxTTL` in production for demonstrations. On current Server releases, collection `maxTTL=0` typically inherits a nonzero bucket `maxTTL`; disabling inheritance follows specific config semantics. Record **bucket, collection, actual Server version, and post-write metadata** in your test report.

### 28.1. Test Both Create and Update

Couchbase applies default/`maxTTL` rules on both creation and mutation. A `replace` without `preserveExpiry` may reapply the default TTL. Testing only initial insert while skipping updates can miss sessions silently becoming longer-lived or non-expiring.

### 28.2. Never Use Arbitrary Negative TTLs

Special bucket/collection TTL values are not ordinary second counts; consult deployment docs. At the document level, pass valid `Duration`/`Instant` values and avoid negative/zero expiries when sessions must expire.

## 29. Logout and Session Revocation: Separate Tests

| Action | Condition | Expected |
|---|---|---|
| Logout valid token | Session in KV | `204`, key removed |
| Logout twice | Key absent on second call | Can remain `204` |
| `GET /me` after logout | Old token | `401` |
| Logout on Data Service timeout | Removal unconfirmed | `503`, never claim revoked |
| User disabled while session remains | Must check user authority | Reject per product policy |
| Password/MFA change | May require revoking all sessions | User-keyed registry/index or versioned token |

### 29.1. Per-User Session Revocation

This exercise keys documents by token rather than maintaining a `userId` index for "log out all devices." To revoke every session for a user, consider:

- Maintaining a user-keyed session registry/index with appropriate consistency.
- Binding a `sessionVersion`/`tokenGeneration` to user authority and verifying per request.
- Revoking known tokens without relying on lagging SQL++ indexes to prove complete revocation.
- Defining behavior when revocation races with refresh.

This is an **authorization problem**—changing expiry from 6 seconds to 5 seconds does not solve it.

## 30. Session and Cookie Security Beyond the Demo

A production stateful session model also needs:

1. **Real authentication:** secure password hashing, MFA/IdP, rate limiting, and lockouts.
2. **Token security:** high-entropy random secrets; never embed usernames/emails in tokens.
3. **Transport:** HTTPS, `Secure` cookies, `HttpOnly`, `SameSite`, plus CSRF defense per threat model.
4. **Session fixation:** issue/rotate tokens on login and privilege escalation.
5. **Authorization:** reliably check roles, tenants, and user status per request.
6. **Logout/revocation:** delete or invalidate old tokens while handling concurrent requests.
7. **Absolute limits:** continuously active sessions cannot live forever.
8. **Cookie lifetime:** avoid cookies outliving session authority without callers handling `401`.
9. **Telemetry:** never log raw tokens; observe controlled hashed identifiers.
10. **Data protection:** minimal PII in session bodies, keyspace RBAC, encryption, and backup policies.
11. **Deployment safeguards:** `/lab/sessions/start` must never ship in production artifacts or must be completely disabled outside test profiles; accidentally enabling a profile remains a CI/deployment risk to control.
12. **User-visible UX:** idle warnings, reauthentication prompts, and session-expired notices—never silently mint fresh tokens from expired ones.

### 30.1. Distinguishing JWTs from Stateful Opaque Sessions

- **Opaque session:** the token is purely a reference; the server reads Couchbase state on authenticated requests, so TTL and removal take effect directly.
- **Self-contained JWT:** a signed JWT carries an `exp` claim validated statelessly. Deleting a Couchbase session document **does not automatically invalidate issued JWTs** unless resource servers also consult revocation/session state.

This lesson uses opaque tokens so Couchbase expiration participates directly in access decisions.

## 31. Observability and Production Operations

| Metric / Log | Purpose |
|---|---|
| Session issued count | Creation rate, login-spam indicator |
| Session validation success/rejected | Acceptance rate and abnormal `401` spikes |
| Idle timeout count | Is UX/policy overly aggressive? |
| Hard-cap rejection count | Sessions hitting max lifetime |
| KV touch latency p95/p99 | Refresh overhead on the request path |
| `DocumentNotFound` after touch | Expiry/logout races |
| Storage unavailable `503` | Distinguish cluster errors from user logouts |
| Sampled actual expiry metadata | Is TTL capped by `maxTTL` or reset by code? |
| Retry/cancellation rate | Are requests leaving unconfirmed state? |
| Per-user/session request rate | Detect abuse or token theft |
| Clock skew / NTP status | Explain boundary failures |
| Replica / Data Service health | Availability for session reads |

Metric names are application-defined; **do not** claim Couchbase Server exports them by default. Emit only aggregate metrics or redacted session IDs—never push bearer tokens into telemetry.

### 31.1. Right Post-Incident Outcome Goes Beyond HTTP 200

After node failovers, inspect session KV read/touch paths, replica health, SDK timeout classification, and revocation state. On read timeouts, never mark users logged out en masse; on write timeouts, never grant access without verification.

## 32. Case Study A — `findById` "Accidentally" Keeps Sessions Alive Forever

**Context:** Entity enables `touchOnRead=true`, and a health/debug endpoint calls `repository.findById` every 3 seconds to "check if the session is still there."

**Outcome:** Every read extends the 6-second TTL. Sessions never idle-expire even with zero user activity.

**Fix:** Never use refresh-on-read for inspection endpoints. Use raw SDK `get(... withExpiry(true))` in authorized lab tooling; in production, refresh only on valid user activity. When hard caps apply, enforce them before touching or implement an explicit policy.

## 33. Case Study B — Profile Update Wipes Out Session TTL

**Context:** Sessions start with a TTL, yet a background job runs `replace(id, newJson)` without preserving expiry.

**Outcome:** Depending on bucket/collection policy, expiry resets to zero or an unintended default, making sessions live far too long or expire prematurely.

**Fix:** On supporting Servers, pass `replaceOptions().preserveExpiry(true)` when keeping the old deadline. When intending to refresh, pass `expiry(Instant)` capped by the hard deadline and verify metadata. Never mix code paths with conflicting TTL policies.

## 34. Case Study C — App Requests 30 Minutes Yet Sessions Die After 5 Minutes

**Context:** Java code calls `touch(Duration.ofMinutes(30))`, while the collection's `maxTTL` is 300 seconds.

**Outcome:** Couchbase caps expiration per collection policy, ending sessions earlier than the client expects.

**Fix:** Inspect bucket/collection `maxTTL`, align it with business idle policy, and verify server metadata via `getOptions().withExpiry(true)`. Do not raise HTTP timeouts or add retries—those are unrelated.

## 35. Case Study D — Logout Racing Against a Renewal Request

**Context:** Tab A calls logout while Tab B concurrently sends `/me` with the same token. Tab B read `ACTIVE` right before A removed the document.

**Outcome:** If remove lands before `touch`, `touch` returns not-found; if `touch` completes before remove, logout still deletes the key. Yet a request authorized **before** logout may continue executing briefly—there is no automatic cancellation of all in-flight requests.

**Fix:** Define revocation semantics, consult authoritative user state or transactions/request-level checks for sensitive operations, and never infer from `touch` succeeding that logout failed.

## 36. Acceptance Test Matrix

| ID | Scenario | Key Assertion |
|---|---|---|
| T01 | New token | Random 256-bit, unpadded base64url |
| T02 | Token hash | Same token → same document ID; different tokens → different IDs |
| T03 | Create session | Repository save succeeds; KV key exists |
| T04 | Initial expiry metadata | Expiry near `now+6s` when uncapped |
| T05 | Read without touch | TTL continues decreasing |
| T06 | Read with `touchOnRead=true` | Expiry advances after direct read |
| T07 | Explicit renewal | Expiry advances after validation + SDK `touch` |
| T08 | Inactivity | KV missing / `401` after idle TTL |
| T09 | Hard deadline | Rejected despite continuous activity |
| T10 | Logout | Old token rejected |
| T11 | Second logout | Idempotent behavior per API contract |
| T12 | Expiry metadata | `getOptions().withExpiry(true)` returns timestamp |
| T13 | Missing metadata | Never treat `Optional.empty()` as expired document |
| T14 | Low bucket/collection `maxTTL` | Server caps expiry |
| T15 | Replace without preserve | Confirms risk of resetting expiry |
| T16 | Replace with `preserveExpiry` | Retains old expiry where supported |
| T17 | Concurrent touch | Evaluates backward-TTL race |
| T18 | Read timeout | `503`, never coerced to `401` |
| T19 | Touch timeout | Fail closed, not treated as logout |
| T20 | Session revoked/disabled | Rejected per authoritative policy |
| T21 | SQL++ index lag | Uses KV rather than GSI for auth |
| T22 | Browser cookie security | `Secure`/`HttpOnly`/`SameSite`/CSRF per threat model |
| T23 | Lab controller off outside profile | Fake tokens cannot be issued in production |
| T24 | Reactive cancellation | Never assume `touch`/server rolled back automatically |

## 37. Extension Exercises

### Exercise A — Fixed vs. Sliding

Rewrite the lab with `touchOnRead=false` and **no** SDK `touch`. Explain why a user active at second 3 still loses their session at second 6.

### Exercise B — Expiry Metadata

Create a session, call `getOptions().withExpiry(true)`, and log the expiry. Why does `SessionDocument` not have a default TTL metadata field?

### Exercise C — Hard Cap

With a 10-minute idle timeout and an 8-hour absolute lifetime, is a user active continuously for 9 hours still valid? Compute `min(now+idle, issuedAt+8h)` and show where it is enforced.

### Exercise D — `touch` and Cookies

Does calling `collection.touch(id, Duration.ofMinutes(10))` update `Set-Cookie` in the browser automatically? When must a new cookie be issued?

### Exercise E — Reads That Refresh

Enable `@Document(touchOnRead=true)` and create a debug endpoint reading sessions every 30 seconds. What risk arises if the idle timeout is 1 minute?

### Exercise F — `maxTTL`

The entity sets 30 minutes while collection `maxTTL` is 5 minutes. What is the effective expiry, and which API reads metadata to confirm?

### Exercise G — Replace Mutation

Update `status` in the body using SDK `replace`. Without `preserveExpiry`, what can happen? Write the code with CAS and `preserveExpiry(true)`.

### Exercise H — Logout Race

A logs out while B concurrently refreshes the token. Can `touch` alone recreate the key after `remove`? Does it cancel all in-flight requests?

### Exercise I — App Clock vs. Server Clock

An app instance has `+20s` NTP drift relative to the server. How is the hard deadline affected? Describe ways to bound the risk.

### Exercise J — Security

Why must `POST /lab/sessions/start` never deploy to production even with `@Profile`? Which authentication, authorization, and deployment controls are needed?

### Exercise K — TTL and Queries

SQL++ misses a newly created session while KV get finds it. Should you reject the token based on a `NOT_BOUNDED` SQL++ query? Why?

### Exercise L — Reactive

Replace `Collection.touch` with reactive `collection.reactive().touch(id, expiry)` returning `Mono`. How do you ensure `block()` is never called on the event loop and handle timeouts/cancellation?

### Exercise M — Refresh Threshold

Design a policy refreshing only when remaining TTL drops below 50% of the idle window. Measure write-reduction benefits and explain races and absolute caps.

### Exercise N — Durability and Failover

A bucket with zero replicas still creates and expires sessions. Why does that not guarantee sessions survive permanent loss of the sole Data node? When are replicas and durability required?

## 38. Production-Oriented Acceptance Checklist

- [ ] Dedicated bucket/scope/collection and least-privilege RBAC exist for session data.
- [ ] Lab code runs only in authorized profiles/environments; no fake login in production.
- [ ] High-entropy random tokens; no PII, passwords, or secrets in document keys.
- [ ] Session tokens stay out of URLs and access logs; clear cookie/TLS policies exist.
- [ ] Session JSON stores user ID, `issuedAt`, and `absoluteExpiresAt` for hard-cap checks.
- [ ] Entity properly maps `@Id`, `@Scope`, `@Collection`, and expiry.
- [ ] `touchOnRead` state and which direct reads refresh are explicitly understood.
- [ ] TTL metadata verified via `getOptions().withExpiry(true)`.
- [ ] Idle refreshes happen only after proper validation and authorization.
- [ ] No renewals occur past the hard deadline.
- [ ] Requests never pass when touch or auth state cannot be verified.
- [ ] `401` expired is cleanly separated from `503` backend unavailable.
- [ ] Logout revokes tokens and is tested repeatedly.
- [ ] Races between read/touch, touch/touch, and touch/logout are understood.
- [ ] Policies cover disabled users, role changes, session fixation, and token rotation.
- [ ] SQL++/GSI is never used to validate session tokens by ID.
- [ ] Bucket/collection `maxTTL` and capped expirations are verified.
- [ ] Body updates never accidentally clear or reset TTL; `preserveExpiry` used where appropriate.
- [ ] CAS protects concurrent content updates.
- [ ] Integration tests include timing buffers, run strictly in the lab, and clean up.
- [ ] Metrics track p95/p99 KV read/touch, 401/503 rates, expiry drift, and anomalies.
- [ ] TTL is never mistaken for backup, durability, or JWT revocation.
- [ ] NTP/clock drift is monitored alongside hard caps.
- [ ] Clear SLO/idle policies accept or handle monotonic-TTL races.
- [ ] Rollback procedures exist for expiry policy changes.

## 39. Summary

**Couchbase TTL is expiration metadata on a KV document**, not merely a JSON `expiresAt` field. Spring Data Couchbase supports `@Document(expiry, expiryUnit, touchOnRead)` to set TTL and optionally refresh on direct reads. The Java SDK provides `getOptions().withExpiry(true)` to inspect server expiration alongside `touch`/`getAndTouch` to extend it.

In this exercise, the **Repository stores and reads the session**, while **SDK `touch`** runs **after validating `ACTIVE` status and the absolute deadline**, setting the next expiry to `min(now+idleTimeout, hardExpiresAt)`. This clearly separates reads, authorized activity, and renewal policies. `@Document(touchOnRead=true)` is concise for demos, yet can renew sessions on direct reads before service authorization runs and does not enforce absolute lifetimes automatically.

A production session implementation also requires strong tokens, real login, authorization, revocation, CSRF/cookie policies, and attention to `maxTTL`, `preserveExpiry`, CAS, clock skew, concurrency, and observability. **A successful `touch` does not mean a user stays authorized forever; a timeout does not mean the session expired.**

## Official References

1. [Couchbase Server — Expiration](https://docs.couchbase.com/server/current/learn/data/expiration.html): TTL mechanics, bucket/collection `maxTTL`, limits, and expiration behavior.
2. [Couchbase Server — Manage Expiration](https://docs.couchbase.com/server/current/manage/manage-expiration.html): configuring expiration and managing time-to-live.
3. [Spring Data Couchbase — @Document API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/mapping/Document.html): `expiry`, `expiryUnit`, `expiryExpression`, `touchOnRead`.
4. [Spring Data Couchbase — @Expiry API](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/mapping/Expiry.html): expiry values and property placeholder configuration.
5. [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `expiry(Duration/Instant)`, `getAndTouch`, `withExpiry`, and `preserveExpiry`.
6. [Couchbase Java SDK — Collection API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/Collection.html): `touch`, `getAndTouch`, and `get`.
7. [Couchbase Java SDK — GetOptions API](https://docs.couchbase.com/sdk-api/couchbase-java-client/com/couchbase/client/java/kv/GetOptions.html): `withExpiry(true)` and reading expiry metadata.
8. [Spring Data Couchbase — Repository](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): ID-based CRUD via Repository.
9. [Spring Boot — NoSQL Couchbase Support](https://docs.spring.io/spring-boot/reference/data/nosql.html): `spring.couchbase` and bucket configuration.
10. [Couchbase Java SDK — Error Handling](https://docs.couchbase.com/java-sdk/current/howtos/error-handling.html): timeout/retry classification essential for session refresh.

**STEP 4 scope limit:** This article provides instructional code and scenarios for learners to implement on a lab cluster. Neither building the Java project, running integration tests, nor injecting real node faults was performed during authoring. Lock down compatible Spring Boot/Spring Data/SDK/Server versions and complete specialized STEP 6 Content QA before adopting code in production.
