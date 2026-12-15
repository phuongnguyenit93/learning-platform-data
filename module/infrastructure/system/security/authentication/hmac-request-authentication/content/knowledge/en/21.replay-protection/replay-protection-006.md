# Replay database: storing and blocking replayed HMAC requests with atomic nonce recording

> **Chapter:** Replay protection  
> **Lesson:** Replay database  
> **Module context:** `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` — HTTP request authentication via HMAC with shared secrets, signing canonical requests covering method, URI, signed headers, and/or body. This lesson dives into the **replay database**: storing used nonce records, multi-verifier uniqueness, timestamp-based TTL, operations, and proxy/gateway testing. It also clarifies boundaries with key rotation, retries/idempotency, and authorization.

## 1. What is a replay database?

A **replay database** is a stateful component that tells the server **whether an authentication proof/request has already been used**. In a nonce-based HMAC HTTP API, it is typically a **store of spent keys**:

```text
key:       (credentialId, nonce)
value:     claimedAt, expiresAt, optional request metadata
operation: insert-if-absent, atomic
```

When a valid HMAC request arrives:

- If `(credentialId, nonce)` has not yet been claimed within its validity period, the server **atomically records it** and may proceed to authorization.
- If the same key has already been claimed, the server **rejects the replay**, even when the HMAC remains valid.
- If checking/recording fails because the store is unavailable, the server **fails closed** on endpoints requiring replay protection: never bypass the store to process the request.

Illustrative example:

```http
POST /v1/payments?orderId=42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: merchant-a-k2
X-Timestamp: 1767225600
X-Nonce: 87a3d56ea72d40af89f5b68cb3e831d4
X-Signature: v1=<BASE64URL_HMAC_TAG>

{"amount":100000,"currency":"VND"}
```

`<BASE64URL_HMAC_TAG>` is only a placeholder; the timestamp/nonce values are learning fixtures, **not** reusable production requests.

**Core question:** Has the server already seen and accepted nonce `87a3...` for credential `merchant-a-k2`? **Pure HMAC cannot answer this**, because given identical signing inputs and secret, HMAC always produces the exact same tag.

### When is a replay database needed?

It is especially critical for operations where **replaying an old verbatim request** causes impact: payments, transfer creation, account activation, limit edits, or sensitive write APIs. A replay database is not an inherent property of every HMAC protocol; it is an **anti-replay design choice** when the contract uses nonces and the server must block duplicate requests.

If a system uses another anti-replay mechanism (e.g., per-credential stateful sequence numbers), the stateful component may not be called a "nonce database." The invariant stays the same: **an already used request must not be accepted again while it could still appear valid**.

## 2. HMAC, timestamps, nonces, and the replay database do different jobs

| Component | What does it control? | What does it not guarantee? |
| --- | --- | --- |
| `HMAC-SHA256` | Authenticity/integrity of **signed bytes** via shared secret. | Does not remember prior request usage. |
| Signed `X-Timestamp` | Bounds request validity to a **time window**. | Does not prevent replays within that window. |
| Signed `X-Nonce` | Identifies a single use within the contract scope. | Does not block repeats unless the server stores it. |
| **Replay database** | Permits only **one successful atomic claim** per replay key. | Does not verify HMAC, grant permissions, or ensure exactly-once transactions. |
| **Idempotency store** | Prevents re-executing **the same business operation** across valid retries. | Does not replace credential authentication or verbatim replay blocking. |
| **Authorization** | Decides whether the authenticated principal has access to the action/resource. | Does not guarantee a valid signature or fresh nonce. |

An attacker without the secret can **copy** the exact request and still-valid signature. The attacker does not need to guess a fresh nonce. A properly designed replay database still rejects the copy because the nonce was already claimed.

**Two definitions to separate:**

- *Client nonce uniqueness:* generating random nonces large enough that accidental collisions are negligible.
- *Server nonce uniqueness:* a record in the same scope **cannot be successfully inserted twice concurrently** during the time the request can be accepted.

The client may generate a 16-byte (128-bit) nonce with `SecureRandom` and format it as 32 lowercase hex chars. Yet only the replay database's **unique constraint or atomic conditional write** enforces server-side uniqueness.

## 3. Verification flow and the database's position

```mermaid
sequenceDiagram
    participant C as HMAC Client
    participant G as Gateway/Ingress
    participant V as HMAC Verifier
    participant K as Credential Registry
    participant D as Replay Database
    participant A as Authorization
    participant B as Business Handler
    C->>C: Generate timestamp + nonce, sign canonical request
    C->>G: HTTP request + keyId + timestamp + nonce + tag
    G->>V: Request at trust boundary
    V->>V: Reject malformed/duplicate/oversized
    V->>K: Lookup credential by keyId
    K-->>V: ACTIVE principal + secret
    V->>V: Rebuild canonical request + compare HMAC bytes
    V->>V: Check timestamp freshness
    V->>D: INSERT nonce if absent (atomic)
    alt Fresh nonce, claim succeeds
        D-->>V: INSERTED
        V->>A: Principal, action, resource
        A-->>V: Authorized
        V->>B: Execute with verified request
    else Nonce already exists
        D-->>V: DUPLICATE
        V-->>C: Reject replay
    else Indeterminate
        D-->>V: Unavailable/timeout
        V-->>C: Fail closed
    end
```

The position of the **atomic claim** is critical:

1. Check HTTP grammar, size limits, signed headers, and endpoint policy.
2. Look up the trusted credential, verify it is active, and verify allowed algorithm/version.
3. Reconstruct the canonical request from **actual received method/URI/headers/body**, compute HMAC, and compare tags.
4. Check that the signed timestamp is inside the freshness window.
5. **After HMAC + freshness succeed**, claim `(credentialId, nonce)` with **one atomic operation** in the replay database.
6. Proceed to authorization and business logic only when the claim succeeds; **never create business side effects before claiming**.

Timestamp/nonce **syntax** may be checked before HMAC to shed load, yet **nonces must never be recorded** until the signature is proven valid.

### Why not claim before HMAC?

Suppose a legitimate client's request uses nonce `N`. An attacker without the secret learns or guesses `N` and submits a forged tag with that nonce. If the server writes the nonce **before** verifying HMAC, the nonce is "occupied" and the subsequent legitimate request gets rejected. This is **nonce poisoning / logical DoS**.

Hence the replay database should serve requests **that have passed cryptographic authentication**, not act as a sink for every nonce claimed from the Internet.

## 4. Unique key in the replay database: which scope to store?

Choosing scope is a protocol decision, not simply picking a column for a primary key.

An illustrative contract uses:

```text
replayKey = (credentialIdentity, nonce)
```

In an API where each `X-Key-Id` maps uniquely to a single credential, is HMAC-protected, and has no aliases, `credentialIdentity` can be the normalized `keyId`.

| Uniqueness scope | Advantages | Risks/conditions |
| --- | --- | --- |
| `(keyId, nonce)` | Simple to implement with an explicit credential registry. | Same secret or credential having multiple key ID aliases can create unintended namespaces. |
| `(stableCredentialId, nonce)` | Decouples trusted internal ID from caller-sent key ID text. | Registry must assign stable identities bound to secrets/versions. |
| `(principalId, nonce)` | Nonce single-use across the whole principal. | Different devices/clients sharing a principal might collide unexpectedly; requires clear scope. |
| `(tenantId, credentialId, nonce)` | Useful when credential IDs are not globally unique. | Tenant must come from the verified registry, not an untrusted self-declared header. |
| Global `nonce` | Broad uniqueness model. | Often unnecessary; raises write contention/collisions across clients. |

**Recommendation:** use a **stable credential identity** from the registry as the namespace key, plus the canonical nonce. Never treat an arbitrary `X-Tenant-Id` header as a trustworthy namespace separator.

### Do not include body hash or timestamp in the replay key when the contract specifies single-use nonces

Incorrect for "one nonce per credential" semantics:

```text
replayKey = (credentialId, nonce, bodyHash)
replayKey = (credentialId, nonce, timestamp)
```

A caller with the secret could sign a **new body or timestamp while reusing an old nonce**. If hash/timestamp is part of the database key, the system treats it as a distinct record and lets the nonce be reused.

Correct for this contract:

```text
UNIQUE (credential_id, nonce_hex)
```

Body digest, request fingerprint, key ID, and timestamp still belong in the **HMAC signing input**, yet database uniqueness **does not depend** on body/timestamp outside the chosen scope.

### Should you store a hash of the nonce?

You can use a standardized digest of `credentialIdentity + nonce` as the storage key to reduce data exposure or restrict characters, provided domain separation, unambiguous encoding, and collision modeling are addressed. With **128-bit random, non-secret nonces**, storing validated canonical hex is usually simpler and easier to operate.

**Never use a "hashed" value as HMAC proof**: the replay database stores state only, while the verifier checks HMAC with the registry secret.

## 5. Record model: columns actually needed

A minimal replay record has three pieces of information:

- **Unique key**: `credential_id` + `nonce_hex`.
- **Claim time**: `first_seen_at` for investigation/monitoring.
- **Cleanup eligibility time**: `expires_at` per freshness policy, **not an arbitrary TTL from receipt time**.

An illustrative PostgreSQL model:

```sql
CREATE TABLE hmac_replay_nonce (
    credential_id VARCHAR(128) NOT NULL,
    nonce_hex CHAR(32) NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    expires_at TIMESTAMPTZ NOT NULL,

    CONSTRAINT pk_hmac_replay_nonce
        PRIMARY KEY (credential_id, nonce_hex),

    CONSTRAINT ck_nonce_hex_lowercase
        CHECK (nonce_hex ~ '^[0-9a-f]{32}$')
);

-- Separate cleanup process needed for expired records.
-- This index helps locate expired data, though it adds write overhead.
CREATE INDEX idx_hmac_replay_nonce_expiry
    ON hmac_replay_nonce (expires_at);
```

This is **PostgreSQL DDL**, not cross-RDBMS SQL syntax. For high throughput, account for partitioning, index bloat, vacuuming, WAL, HA, and cleanup; never copy a schema to production without sizing.

### Should a `status` column be added?

Some systems want to distinguish `CLAIMED`, `PROCESSING`, `COMPLETED`, `FAILED`. Clarify the **replay contract** before adding it:

- A **claimed** nonce must **not be claimed a second time** during its validity span, even if downstream business processing fails.
- Allowing a "nonce release" on business failure lets attackers or clients replay **the exact same request**; single-use guarantees break.
- Business execution states, retry outcomes, and transactions belong to the **idempotency store / workflow state**, not the nonce mechanism unless explicitly designed.

For this lesson, records have no `completed` flag; **row presence means the nonce has already been used**.

### Protecting stored data

Nonces **are not secrets**, yet metadata combining `credentialId`, IP, timestamps, paths, and correlation IDs can be sensitive. Never store shared secrets or full raw signatures in the replay database. Manage read/write access, backups, logs, retention, and encryption at rest per organizational policy.

## 6. Atomic recording: never `SELECT` then `INSERT` in two steps

Flawed pattern:

```text
Instance A: SELECT ... WHERE key=K -> none
Instance B: SELECT ... WHERE key=K -> none
Instance A: INSERT key=K -> succeeds
Instance B: INSERT key=K -> succeeds (without a unique constraint)
Instance A: ACCEPT
Instance B: ACCEPT
```

Two identical requests can arrive simultaneously at two verifier instances. If uniqueness relies on `SELECT` followed by `INSERT` without transaction/uniqueness enforcement, both can proceed.

### 6.1. PostgreSQL: `INSERT ... ON CONFLICT DO NOTHING`

```sql
INSERT INTO hmac_replay_nonce (
    credential_id,
    nonce_hex,
    expires_at
)
VALUES (
    :credential_id,
    :nonce_hex,
    :expires_at
)
ON CONFLICT (credential_id, nonce_hex) DO NOTHING;
```

In JDBC, `:credential_id` markers are **parameter-binding pseudocode**, not `PreparedStatement`'s `?` placeholders. Real JDBC queries use `?` placeholders.

Read the result accurately:

- **1 row inserted:** claim succeeded, fresh record.
- **0 rows inserted due to conflict:** nonce already exists, reject replay.
- **SQLException/timeout/unknown transaction outcome:** uncertain whether written → **fail closed**, never return ACCEPT.

**Never swallow `SQLException` and assume "nonce unused."** Likewise, no `SELECT` is needed before inserting; **unique constraint + atomic insert** is the arbiter.

### 6.2. Java 17 JDBC: illustrative repository

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Instant;
import javax.sql.DataSource;

public final class JdbcReplayRepository {
    private final DataSource dataSource;

    public JdbcReplayRepository(DataSource dataSource) {
        this.dataSource = java.util.Objects.requireNonNull(dataSource);
    }

    /**
     * Call ONLY AFTER HMAC + freshness pass.
     * @return true if newly inserted; false if record already exists.
     * @throws SQLException if the database cannot decide.
     */
    public boolean claim(
            String credentialId, String nonceHex, long expiresAtEpoch)
            throws SQLException {
        if (credentialId == null
                || !credentialId.matches("[A-Za-z0-9._-]{1,128}")
                || nonceHex == null
                || !nonceHex.matches("[0-9a-f]{32}")) {
            throw new IllegalArgumentException("Invalid replay key");
        }

        String sql = """
            INSERT INTO hmac_replay_nonce
                (credential_id, nonce_hex, expires_at)
            VALUES (?, ?, ?)
            ON CONFLICT (credential_id, nonce_hex) DO NOTHING
            """;

        try (Connection conn = dataSource.getConnection();
             PreparedStatement stmt = conn.prepareStatement(sql)) {
            stmt.setString(1, credentialId);
            stmt.setString(2, nonceHex);
            stmt.setTimestamp(3,
                    Timestamp.from(Instant.ofEpochSecond(expiresAtEpoch)));
            int rows = stmt.executeUpdate();
            if (rows != 0 && rows != 1) {
                throw new SQLException("Unexpected insert row count: " + rows);
            }
            return rows == 1;
        }
    }
}
```

**Conditions for applying this JDBC code:**

- Requires a PostgreSQL driver, `DataSource`, and configured database; this snippet is **not a standalone JDK-only runnable program**.
- With `autoCommit=true` as in many pools, the insert commits in its own transaction. When using framework-managed transactions, **treat the claim as durable only after commit succeeds**; prevent external business side effects before commit per policy.
- If a transaction wraps both nonce claim and business write, a rollback also removes the claim. If that is not the desired semantics, separate the transactions and handle retries via idempotency. Never equate a local database commit with an external payment call having taken place.
- `expiresAtEpoch` must be computed from the signed timestamp and freshness policy before calling, **never defaulted to `now+300`**.
- Update counts and isolation guarantees depend on the driver/DB; run integration tests against the actual database version used.
- If a timeout occurs after the DB already committed, the application may not know whether the claim persisted. **Never let the request proceed when the outcome is unknown**.

### 6.3. Implementing TTL in a relational database

PostgreSQL **does not auto-delete rows by `expires_at`** merely because an index exists. A controlled cleanup process is required:

```sql
-- Example database-side time-based cleanup logic.
DELETE FROM hmac_replay_nonce
WHERE expires_at < clock_timestamp();
```

Under heavy traffic, **avoid** running unbounded `DELETE`s on large tables during peak hours. Use batching/partitioning/retention workers, monitor dead tuples/WAL, and bound transaction sizes. Expiration cleanup is safe only if expiry truly lies **past the latest time that request could ever be accepted**, accounting for designed clock skew/margins.

Time-based table partitioning allows batch drops, yet **unique constraints across partitions** require careful design. If partitioning by time forces the unique key to become `(credential, nonce, day)`, **one nonce can be claimed in two separate partitions** near day boundaries within the same freshness window. Never weaken uniqueness scope silently while optimizing storage.

## 7. Redis can also serve as a replay database

A "replay database" does not have to be SQL. Redis is commonly used because its atomic claim with TTL is concise:

```text
SET hmac:replay:<credentialId>:<nonceHex> 1 NX EX <ttlSeconds>
```

Angle brackets `<...>` denote placeholders. Meaning:

- `NX`: set only if the key **does not exist yet**.
- `EX <ttlSeconds>`: set expiration inside the **same atomic operation**.
- Success (`OK`) → request claimed; failure because key exists (`nil/null` depending on client) → replay.
- Network error, timeout, or indeterminate result → **fail closed**.

Avoid:

```text
GET key
if absent:
    SET key value
    EXPIRE key 300
```

This is a **check-then-act race**. Splitting `SET` and `EXPIRE` can leave TTL-less keys on process crash or let two nodes both ACCEPT.

### Redis: fast does not automatically mean durable on failover

An atomic `SET NX EX` **on an authoritative Redis instance** does not by itself guarantee:

- Writes are durably persisted before acknowledging.
- Replicas received the claim prior to failover.
- Two regions with separate Redis clusters cannot concurrently accept the same replay key.
- TTLs do not expire early due to wall-clock/expiry issues.
- Memory eviction never drops still-valid nonces.

Choose architecture according to the threat model: impact of a slipped replay, deployment regions, commit loss on failover, eviction policies, latency, footprint, and cost.

**Do not treat a regionally eventually-consistent Redis cache as a global unique constraint** when requests can hit multiple regions concurrently.

### PostgreSQL or Redis?

| Criterion | PostgreSQL unique row | Redis `SET NX EX` |
| --- | --- | --- |
| Baseline atomicity | Unique constraint + insert. | `SET NX` on one primary. |
| Expiry | Self-managed cleanup/partitioning. | Built-in key TTL. |
| Durable commit | WAL/transactions depending on config. | Depends on persistence, replication, and failover policy. |
| Latency/write throughput | Benchmark indexes/transactions/WAL. | Often suits short-lived keys; benchmark memory and HA. |
| Multi-region | Needs authoritative DB topology/consistency. | Needs authoritative routing or guaranteed consistency protocol. |
| Audit/debug | SQL readily queries records/metadata. | Minimal key-value; auditing usually relies on telemetry. |
| Expired data | Must clean up without breaking uniqueness. | Auto-expires, yet requires drift and eviction safeguards. |
| On store failure | **Fail closed**. | **Fail closed**. |

The choice depends on latency, durability, compliance, throughput, key distribution, operability, and the impact of a missed replay. Neither option exempts you from concurrency and failover testing.

## 8. Computing record retention: avoiding too-short TTLs

**Wrong TTL** is a serious security bug because the database can "forget" a nonce while the request remains **fresh enough** to verify.

Definitions:

- `T`: request timestamp, HMAC-protected, in UTC epoch seconds.
- `N`: server freshness check time.
- `P`: allowed **past/late** window.
- `F`: allowed **future** lead tolerance.

Freshness is valid when:

\[
N - P \le T \le N + F
\]

Hence the range when a request with fixed timestamp `T` can be accepted validly:

\[
T - F \le N \le T + P
\]

Thus the **latest point** a replay can still pass freshness is `T+P`. The database must retain the record **past this point** with an adequate margin:

\[
\mathrm{expiresAt} = T + P + \mathrm{safetyMargin}
\]

When writing to a store taking relative TTL from now:

\[
\mathrm{ttlSeconds} = \mathrm{expiresAt} - N
\]

### Example with a ±300-second window

```text
Signed timestamp T = 1767225600
Past window P      = 300 seconds
Future window F    = 300 seconds

Request can be valid when:
  T - 300 <= N <= T + 300

If received earliest at N = T - 300:
  (T + 300) - (T - 300) = 600 seconds

A 300s TTL from earliest claim expires at N = T:
  yet the request stays valid for 300 more seconds.
```

With a 60-second margin, the record should survive until at least `T+360`. At earliest receipt, the corresponding TTL is **660 seconds**.

### Asymmetric freshness case

```text
P = 180 seconds
F = 30 seconds
T = 1767225600

Accepted from N = T-30 to N = T+180
Full acceptance span = 210 seconds
Record must be kept until at least T+180 (+ margin)
```

**Do not mix up P and F:** past window `P` sets the **latest acceptance time**; future window `F` sets the **earliest acceptance time**.

### Clock monitoring and expiration source

If the database clock diverges from the verifier clock, expiration can happen early relative to a slower verifier. Nodes/regions must be synchronized with a trusted skew bound; base safety margins on measurements and threat models rather than guesswork. If clock jumps/drift exceed assumptions, fail closed or isolate the node until time stabilizes.

**Never use `System.nanoTime()` for Unix timestamps**. `nanoTime` measures internal JVM intervals unrelated to UTC epoch.

## 9. Capacity estimation and retention strategy

Rough estimate of active records:

\[
\text{activeRecords} \approx \text{validSignedRequestsPerSecond} \times \text{averageRetentionSeconds}
\]

For example, a service receiving **5,000 valid HMAC requests/second**, each nonce retained on average **600 seconds**:

```text
5,000 records/second × 600 seconds = 3,000,000 active records
```

This figure **excludes** index overhead, allocators, metadata, replication, backups, or write amplification. At this rate, SQL/Redis choices require realistic benchmarks and clear cleanup/partitioning plans.

### How does database capacity affect security?

- If the store fills up and **evicts live nonces**, replays can slip through.
- If retention is excessive, costs climb and resource exhaustion can reject valid requests.
- If cleanup uses wrong clocks or partition boundaries, records vanish before freshness ends.
- If the API lets unverified requests write nonces, attackers without secrets can fill the store.

Place **claims after HMAC**, enforce rate limits, request size limits, credential quotas, capacity monitoring, and **fail closed** when uniqueness can no longer be guaranteed. Never switch to skipping replay checks to relieve load.

## 10. Java 17+: simulating a replay database and HMAC verifier

The following example is a **standalone runnable Java 17+ program** requiring no PostgreSQL or Redis. It demonstrates the exact **replay database contract** before swapping in a production repository:

- `ReplayStore.claim` returns **true** if a new record is claimed, **false** if already used.
- `LocalAtomicStore` uses `ConcurrentHashMap.compute` for an atomic claim within **one JVM**, with timestamp-based expiry.
- The verifier computes HMAC-SHA256 over method, authority, URI, Content-Type, key ID, timestamp, nonce, and SHA-256 of raw body.
- Signature is `v1=` + **43 unpadded Base64URL chars** (full 32-byte HMAC-SHA256 tag).
- The credential registry checks ACTIVE status; replay claim occurs **after HMAC and freshness**, before authorization.
- Tests reject invalid tags, duplicate nonces, expired timestamps, revoked keys, unavailable store, and unauthorized principals.
- Tests concurrency with two threads claiming the same replay key and nonce reuse after store expiry **with an accompanying policy caveat**.

### 10.1. Example `REPLAY-DB-V1` contract

Fixed endpoint:

```text
POST https://api.example.test/v1/payments?orderId=42
Content-Type: application/json
X-Key-Id: client-a-k1
X-Timestamp: 1767225600
X-Nonce: 87a3d56ea72d40af89f5b68cb3e831d4
```

Accepts only:

- Method `POST`, authority `api.example.test`, path `/v1/payments`, query `orderId=42`.
- `application/json` and raw body bytes up to 64 KiB.
- Bounded ASCII key ID, 10–11 digit epoch-seconds timestamp without leading zeros, nonce of exact **32 lowercase hex chars**.
- Canonical string joined with LF, **no trailing LF**, body SHA-256 in lowercase hex.
- HMAC-SHA256, full tag, unpadded Base64URL.
- Freshness `P=F=300` seconds; record expiry `T + P + 60`.
- Replay key `(keyId, nonce)`, assuming each key ID maps to a distinct credential.
- Duplicate headers are not handled inside the record; **the HTTP adapter must reject duplicates before creating the request model**.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.Predicate;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class ReplayDatabaseDemo {
    private static final HexFormat HEX = HexFormat.of();
    private static final long PAST_SECONDS = 300;
    private static final long FUTURE_SECONDS = 300;
    private static final long EXPIRY_MARGIN = 60;
    private static final String PREFIX = "HMAC-SHA256/REPLAY-DB-V1\n";

    private ReplayDatabaseDemo() {}

    record ReplayKey(String credentialId, String nonceHex) {}

    record Credential(String principal, byte[] secret, boolean active) {
        Credential {
            Objects.requireNonNull(principal);
            Objects.requireNonNull(secret);
            secret = secret.clone();
        }
        @Override public byte[] secret() {
            return secret.clone();
        }
    }

    record Request(String method, String authority, String path,
                   String query, String contentType, String keyId,
                   String timestamp, String nonce, byte[] body,
                   String signature) {
        Request {
            Objects.requireNonNull(method);
            Objects.requireNonNull(authority);
            Objects.requireNonNull(path);
            Objects.requireNonNull(query);
            Objects.requireNonNull(contentType);
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(timestamp);
            Objects.requireNonNull(nonce);
            Objects.requireNonNull(body);
            Objects.requireNonNull(signature);
            body = body.clone();
        }
        @Override public byte[] body() {
            return body.clone();
        }
    }

    enum Decision {
        ACCEPT, MALFORMED, UNAUTHENTICATED, STALE,
        REPLAY, FORBIDDEN, UNAVAILABLE
    }

    interface ReplayStore {
        // true: created new record; false: duplicate.
        // A store error MUST throw: never return true on uncertainty.
        boolean claim(ReplayKey key, long expiresAt, long nowSeconds);
    }

    // Demo only: atomic within ONE JVM, not durable, not multi-node.
    static final class LocalAtomicStore implements ReplayStore {
        private final ConcurrentHashMap<ReplayKey, Long> expiries =
                new ConcurrentHashMap<>();

        @Override
        public boolean claim(
                ReplayKey key, long expiresAt, long nowSeconds) {
            if (expiresAt <= nowSeconds) {
                throw new IllegalStateException("Invalid replay expiry");
            }
            AtomicBoolean acquired = new AtomicBoolean(false);
            expiries.compute(key, (ignored, oldExpiry) -> {
                if (oldExpiry == null || oldExpiry <= nowSeconds) {
                    acquired.set(true);
                    return expiresAt;
                }
                return oldExpiry;
            });
            return acquired.get();
        }
    }

    private static long parseTimestamp(String text) {
        if (!text.matches("[1-9][0-9]{9,10}")) {
            throw new IllegalArgumentException("Noncanonical timestamp");
        }
        return Long.parseLong(text);
    }

    // Strict fixture contract: HTTP adapter must have validated
    // all original field occurrences, authority and content bytes.
    private static void validate(Request r) {
        if (!"POST".equals(r.method())
                || !"api.example.test".equals(r.authority())
                || !"/v1/payments".equals(r.path())
                || !"orderId=42".equals(r.query())
                || !"application/json".equals(r.contentType())
                || !r.keyId().matches("[A-Za-z0-9._-]{1,64}")
                || !r.nonce().matches("[0-9a-f]{32}")
                || r.body().length > 64 * 1024) {
            throw new IllegalArgumentException("Invalid request contract");
        }
        parseTimestamp(r.timestamp());
    }

    private static String canonical(Request r)
            throws GeneralSecurityException {
        validate(r);
        byte[] bodyDigest = MessageDigest.getInstance("SHA-256")
                .digest(r.body());
        return String.join("\n",
                "POST",
                "api.example.test",
                r.path(),
                r.query(),
                "content-type:" + r.contentType(),
                "x-key-id:" + r.keyId(),
                "x-nonce:" + r.nonce(),
                "x-timestamp:" + r.timestamp(),
                "content-type;x-key-id;x-nonce;x-timestamp",
                HEX.formatHex(bodyDigest));
    }

    private static byte[] computeTag(byte[] secret, Request r)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        String signingText = PREFIX + canonical(r);
        return mac.doFinal(
                signingText.getBytes(StandardCharsets.UTF_8));
    }

    private static String encodeTag(byte[] tag) {
        if (tag.length != 32) {
            throw new IllegalArgumentException("Expected full tag");
        }
        return "v1=" + Base64.getUrlEncoder().withoutPadding()
                .encodeToString(tag);
    }

    private static byte[] decodeTag(String text) {
        if (!text.matches("v1=[A-Za-z0-9_-]{43}")) {
            throw new IllegalArgumentException("Signature grammar");
        }
        String b64 = text.substring(3);
        byte[] tag = Base64.getUrlDecoder().decode(b64);
        if (tag.length != 32
                || !b64.equals(Base64.getUrlEncoder()
                        .withoutPadding().encodeToString(tag))) {
            throw new IllegalArgumentException("Noncanonical signature");
        }
        return tag;
    }

    private static Request unsigned(
            String keyId, String nonce, String timestamp, String json) {
        return new Request(
                "POST", "api.example.test", "/v1/payments",
                "orderId=42", "application/json", keyId,
                timestamp, nonce,
                json.getBytes(StandardCharsets.UTF_8), "");
    }

    private static Request signed(Request r, byte[] secret)
            throws GeneralSecurityException {
        String wire = encodeTag(computeTag(secret, r));
        return new Request(
                r.method(), r.authority(), r.path(), r.query(),
                r.contentType(), r.keyId(), r.timestamp(), r.nonce(),
                r.body(), wire);
    }

    private static Request changeBody(Request r, String json) {
        return new Request(
                r.method(), r.authority(), r.path(), r.query(),
                r.contentType(), r.keyId(), r.timestamp(), r.nonce(),
                json.getBytes(StandardCharsets.UTF_8), r.signature());
    }

    private static Request changeNonce(Request r, String nonce) {
        return new Request(
                r.method(), r.authority(), r.path(), r.query(),
                r.contentType(), r.keyId(), r.timestamp(), nonce,
                r.body(), r.signature());
    }

    static Decision verify(
            Request r, Map<String, Credential> registry,
            ReplayStore store, Clock clock,
            Predicate<String> isAuthorized) {
        try {
            validate(r);
            byte[] supplied = decodeTag(r.signature());
            Credential credential = registry.get(r.keyId());
            if (credential == null || !credential.active()) {
                return Decision.UNAUTHENTICATED;
            }

            byte[] expected = computeTag(credential.secret(), r);
            if (!MessageDigest.isEqual(expected, supplied)) {
                return Decision.UNAUTHENTICATED;
            }

            long t = parseTimestamp(r.timestamp());
            long now = clock.instant().getEpochSecond();
            if (t < now - PAST_SECONDS
                    || t > now + FUTURE_SECONDS) {
                return Decision.STALE;
            }

            // Latest acceptance of timestamp T occurs at T + PAST.
            long expiresAt = t + PAST_SECONDS + EXPIRY_MARGIN;

            // Atomic claim only AFTER HMAC and freshness success.
            ReplayKey replayKey = new ReplayKey(r.keyId(), r.nonce());
            if (!store.claim(replayKey, expiresAt, now)) {
                return Decision.REPLAY;
            }

            if (!isAuthorized.test(credential.principal())) {
                return Decision.FORBIDDEN;
            }
            return Decision.ACCEPT;
        } catch (IllegalArgumentException invalid) {
            return Decision.MALFORMED;
        } catch (GeneralSecurityException cryptoFailure) {
            return Decision.UNAVAILABLE;
        } catch (RuntimeException storeFailure) {
            return Decision.UNAVAILABLE; // Fail closed.
        }
    }

    private static void expect(Decision result, Decision wanted) {
        if (result != wanted) {
            throw new AssertionError(
                    "Wanted " + wanted + ", got " + result);
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] keyA = HEX.parseHex(
                "000102030405060708090a0b0c0d0e0f"
              + "101112131415161718191a1b1c1d1e1f");
        byte[] keyB = HEX.parseHex(
                "f0e0d0c0b0a090807060504030201000"
              + "ffeeddccbbaa99887766554433221100");

        Map<String, Credential> registry = Map.of(
                "client-a-k1", new Credential("client-A", keyA, true),
                "client-b-k2", new Credential("client-B", keyB, true));
        long t = 1767225600L;
        Clock fixed = Clock.fixed(
                Instant.ofEpochSecond(t), ZoneOffset.UTC);
        String nonce = "87a3d56ea72d40af89f5b68cb3e831d4";

        Request request = signed(
                unsigned("client-a-k1", nonce, "1767225600",
                        "{\"amount\":100000}"), keyA);

        LocalAtomicStore db = new LocalAtomicStore();
        expect(verify(request, registry, db, fixed, p -> true),
                Decision.ACCEPT);
        expect(verify(request, registry, db, fixed, p -> true),
                Decision.REPLAY);

        // Changed body with old signature must fail before DB claim.
        LocalAtomicStore unclaimed = new LocalAtomicStore();
        expect(verify(changeBody(request, "{\"amount\":900000}"),
                registry, unclaimed, fixed, p -> true),
                Decision.UNAUTHENTICATED);
        expect(verify(request, registry, unclaimed, fixed, p -> true),
                Decision.ACCEPT);

        // Changed nonce with unchanged tag must fail HMAC.
        expect(verify(changeNonce(request,
                        "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"),
                registry, new LocalAtomicStore(), fixed, p -> true),
                Decision.UNAUTHENTICATED);

        // Same credential + same nonce, new timestamp/body/tag:
        // uniqueness key does NOT include body hash or timestamp.
        Request alteredAndResigned = signed(
                unsigned("client-a-k1", nonce, "1767225601",
                        "{\"amount\":900000}"), keyA);
        expect(verify(alteredAndResigned, registry, db, fixed, p -> true),
                Decision.REPLAY);

        // Same nonce text under DIFFERENT credential namespace.
        Request otherCredential = signed(
                unsigned("client-b-k2", nonce, "1767225600", "{}"),
                keyB);
        expect(verify(otherCredential, registry, db, fixed, p -> true),
                Decision.ACCEPT);

        // Expired timestamp: correct HMAC, but not fresh.
        Request stale = signed(
                unsigned("client-a-k1", nonce, "1767225299", "{}"),
                keyA);
        expect(verify(stale, registry, new LocalAtomicStore(),
                fixed, p -> true), Decision.STALE);

        // Revoked credential: reject even though HMAC key was correct.
        Map<String, Credential> revoked = Map.of(
                "client-a-k1",
                new Credential("client-A", keyA, false));
        expect(verify(request, revoked, new LocalAtomicStore(),
                fixed, p -> true), Decision.UNAUTHENTICATED);

        // Authn and replay check pass, authorization can still deny.
        expect(verify(request, registry, new LocalAtomicStore(),
                fixed, p -> false), Decision.FORBIDDEN);

        // Unavailable DB must never mean "nonce is new".
        ReplayStore broken = (key, expiresAt, now) -> {
            throw new IllegalStateException("Test database outage");
        };
        expect(verify(request, registry, broken, fixed, p -> true),
                Decision.UNAVAILABLE);

        // Test atomicity under concurrent attempts in a SINGLE JVM.
        LocalAtomicStore raceDb = new LocalAtomicStore();
        ExecutorService executor = Executors.newFixedThreadPool(2);
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);
        Callable<Decision> task = () -> {
            ready.countDown();
            start.await();
            return verify(request, registry, raceDb, fixed, p -> true);
        };
        try {
            Future<Decision> a = executor.submit(task);
            Future<Decision> b = executor.submit(task);
            if (!ready.await(5, TimeUnit.SECONDS)) {
                throw new AssertionError("Concurrent tasks not ready");
            }
            start.countDown();
            Decision ra = a.get(5, TimeUnit.SECONDS);
            Decision rb = b.get(5, TimeUnit.SECONDS);
            if (!((ra == Decision.ACCEPT && rb == Decision.REPLAY)
                    || (rb == Decision.ACCEPT && ra == Decision.REPLAY))) {
                throw new AssertionError("Atomic replay claim failed");
            }
        } finally {
            start.countDown();
            executor.shutdownNow();
        }

        // Expiration rule T + PAST + margin, NOT now+PAST.
        long expiresAt = t + PAST_SECONDS + EXPIRY_MARGIN;
        long earliestArrival = t - FUTURE_SECONDS;
        if (expiresAt - earliestArrival != 660L) {
            throw new AssertionError("Replay TTL calculation mismatch");
        }

        System.out.println("PASS: replay database / HMAC / TTL tests");
    }
}
```

Run after saving as `ReplayDatabaseDemo.java` on JDK 17+:

```bash
javac ReplayDatabaseDemo.java
java ReplayDatabaseDemo
```

### What does the illustrative code **not prove**?

1. `LocalAtomicStore` is atomic only within **one process**, not shared across service instances/regions, not durable across restarts, and has no cleanup.
2. The demo replay key relies on `keyId`, assuming the registry maps unique key IDs. Production should use a verified **stable credential identity**.
3. Real HTTP adapters must reject duplicate `X-Nonce`/`X-Signature`, malformed URI/query/headers, unsupported content encodings, and oversized bodies **before** handing the request model to the verifier.
4. `Predicate<String>` only illustrates authorization. Real business logic must check principal, action, resource/tenant, and relevant rules.
5. Requests in the code use a fixed endpoint and raw JSON bytes; this is not a general HTTP canonicalizer and does not test real proxies/gateways.
6. `Clock.fixed` is for testing. Production needs clock sync, monitoring, and skew handling.
7. The code does not provide idempotency transactions, event outboxes, payment side effects, or a secret manager; those need dedicated design and testing.

**Never claim code is production-ready** simply because it compiles. Unit tests must be supplemented by integration tests against the **real DB driver, transaction manager, cluster, and gateway**.

## 11. Concurrent requests: races must be tested

A replay database needs more than sequential unit tests:

```text
verify(request) -> ACCEPT
verify(request) -> REPLAY
```

It must also hold up when two requests arrive simultaneously:

```mermaid
sequenceDiagram
    participant A as Verifier A
    participant B as Verifier B
    participant DB as Authoritative replay DB
    A->>A: HMAC valid + timestamp fresh
    B->>B: HMAC valid + timestamp fresh
    A->>DB: Atomic INSERT key=(credential,N)
    B->>DB: Atomic INSERT same key
    DB-->>A: Inserted (1 row)
    DB-->>B: Conflict (0 rows)
    A-->>A: Continue authorization
    B-->>B: Reject replay
```

**Expected outcome:** Exactly **one new claim succeeds**; every request that fails to claim must **produce no side effects**. If two instances both ACCEPT, investigate:

- Are both pointing at the same replay DB/namespace?
- Is code using `SELECT` then `INSERT` outside a transaction/constraint?
- Are writes going to two asynchronously replicated regions?
- Is the database querying a read replica instead of writing to the authoritative primary?
- Is some route through the gateway bypassing the claim?
- Does the key include bodyHash/timestamp/route creating two distinct replay keys?

### Crash after claim

This can happen:

```text
HMAC verified
    -> replay DB claim COMMITTED
    -> process crashes before business transaction
```

Retrying the **verbatim request** will be flagged as replay. That is proper behavior for "single-use nonces," yet the client may not know whether the transaction finished.

Do not solve this by **deleting the claimed nonce to allow verbatim retries**, as doing so can let replays slip through when business side effects already occurred. Instead, use **retries with a fresh nonce** and a scoped/fingerprinted **Idempotency-Key**, per business architecture.

### What if replay claim and business transaction share the same DB?

A single transaction can wrap both, provided semantics are clearly defined:

- If the whole transaction rolls back, the claim vanishes too → is re-sending the exact same request permitted under the contract?
- If the claim commits before business work, the request may be claimed without creating the transaction.
- If business logic sends external events/network calls outside the DB transaction before commit, rollbacks cannot undo those external side effects.

**Never promise "exactly once" solely from a nonce unique constraint.** For payments or asynchronous workflows, transactional outboxes, idempotency state machines, reconciliation, and safe retry mechanisms may be required.

## 12. Multi-instance, multi-region, HA, and failover

### 12.1. Every instance must observe the same claim decision

If each verifier holds a local `HashSet`:

```text
Instance A: nonce N absent -> ACCEPT
Instance B: nonce N absent -> ACCEPT
```

The same request will be accepted twice. `ConcurrentHashMap.putIfAbsent` solves concurrency **inside one JVM**, not across distributed systems.

### 12.2. Two regions writing independently can also both accept

```mermaid
flowchart LR
    C["Same signed request, nonce N"] --> A["Region A verifier"]
    C --> B["Region B verifier"]
    A --> D1["Region A local nonce cache"]
    B --> D2["Region B local nonce cache"]
    D1 -. "eventual replication" .-> D2
```

If replication has not arrived yet, both regions can claim successfully. For strong replay protection, you need **one authoritative decision** with appropriate consistency, or request partitioning so each replay key has a single verifiable decision point.

Possible models:

- **Single authoritative store** with routing, circuit breakers, and fail-closed behavior when unreachable.
- **Per-credential partition ownership** with safe handover/fencing so two leaders never operate concurrently.
- **Consensus/strongly consistent database** meeting requirements, trading off latency and complexity.

No option is automatically guaranteed merely because "multi-region" or "HA" appears in a service's name.

### 12.3. Failover and lost writes

A primary may report claim success and then fail before replicas receive the record. After failover, the new database **no longer knows the nonce was claimed**; old requests can be accepted again.

Operational tests must determine the database's durability/acknowledgment semantics and when ACCEPT is returned. If the threat model's guarantees are not met, change the architecture or **fail closed while replay state is untrusted**.

### 12.4. Timeouts after writes

The DB may commit a record while the response times out. Verifiers **must never treat this as "record absent" and let the request proceed**.

- If claim outcome is unknown → **do not execute business logic**.
- If the client retries verbatim, it may receive REPLAY because the DB did write; that is an acceptable outcome of at-most-once claims.
- The client can send a fresh request with a new nonce and the old idempotency key and inspect business state.

Distinguish the replay database **having claimed** from the business transaction **having succeeded**.

## 13. Boundary between the replay database and the idempotency database

This is the most important distinction for POST APIs.

| Replay database | Idempotency database |
| --- | --- |
| Key is usually `(credentialId, nonce)`. | Key is usually `(principal/tenant, operation, Idempotency-Key)`. |
| Prevents **replaying the same signed attempt**. | Prevents **re-executing the same business intent** across multiple valid attempts. |
| Written after HMAC/freshness, before side effects. | Typically coordinated with transactions/business state. |
| Records survive only for freshness retention. | Retention reflects business needs and retry SLAs. |
| Duplicate → reject replay. | Duplicate matching fingerprint → may return prior result. |
| Unaware of `amount` or `orderId`. | Often verifies request fingerprint/action/resource. |
| Does not guarantee exactly-once payment. | Supports idempotent business logic, still needing transactions/outbox as appropriate. |

### Example timeout after creating a payment

```text
Attempt 1:
  Idempotency-Key: pay-order-42
  X-Nonce: N1
  X-Timestamp: T1
  HMAC: HMAC(K, canonical request including N1)
  Business result: payment created (response lost)

Attempt 2:
  Idempotency-Key: pay-order-42
  X-Nonce: N2
  X-Timestamp: T2
  HMAC: HMAC(K, canonical request including N2)
  Business result: return existing payment, do not create another
```

Fresh nonce `N2` should **not** be rejected by the replay database. The idempotency store recognizes the same operation and returns the earlier result. `Idempotency-Key` and relevant business fields must be signed or equivalently bound per contract.

If the same idempotency key is sent with a different body/payment recipient, the application must **reject the conflict**, never reusing a mismatched result.

**Never set replay key = Idempotency-Key.** An idempotency key is meant to be reused across legitimate retries; a nonce by contract must be single-use.

## 14. Key rotation and namespaces in the replay database

Example credential transition:

```text
merchant-a-k1 -> secret K1, being revoked
merchant-a-k2 -> secret K2, ACTIVE
```

With replay scoped by `keyId`:

- The same nonce text `N` under k1 and k2 produces two distinct database keys.
- Requests carrying k2 must **be signed with K2**, with key ID k2 in signed headers.
- Requests carrying revoked k1 must be rejected **before claiming**, even if computing HMAC with K1 matches.
- Rotating keys need not alter nonce grammar, expiry formulas, or signature encoding if the signing contract stays unchanged.
- Account for valid in-flight requests during the **overlap window**: credential policy dictates until when k1 remains accepted.

### Avoiding alias bugs

If k1 and k2 are actually **two aliases for the same credential/secret** and the same logical request verifies under both, two `(keyId,nonce)` namespaces could inadvertently allow "cross-alias replay." A conservative design uses `stableCredentialIdentity` from the registry post-authentication to build the replay key.

Never let the client specify `credentialIdentity` outside the signature, or try every secret until an HMAC matches. **Database key identity must come from the verified credential**, not untrusted bodies/headers.

### Key revocation does not mean deleting replay records immediately

If a key is revoked, all its requests are rejected per credential policy. However, **early deletion of replay records** tied to that key requires caution regarding credential reinstatement, config rollbacks, or key alias changes. Avoid deleting live anti-replay state merely to "tidy up" upon credential state changes unless a designed migration/retention process exists.

Java's `Mac.reset()` **does not swap secrets**; rotation uses `Mac.init(newKey)` or a new `Mac` instance.

## 15. Proxy/gateway: choose **one** authoritative claim point

An HMAC request can flow through:

```mermaid
flowchart LR
    C["Client"] --> G["Gateway"]
    G --> V["Verifier"]
    V --> D["Replay database"]
    V --> A["Authorization"]
    A --> B["Business service"]
```

### Model A: Gateway verifies HMAC and claims the nonce

The gateway is the **authoritative verifier**:

1. Validate exact raw HTTP path/query/signed headers/body before rewrites.
2. Look up credential, verify HMAC, freshness, and claim the nonce in the shared replay DB.
3. Attach principal over an authenticated internal channel (e.g., mTLS/trusted service boundary).
4. The backend **does not re-claim the same nonce as a fresh Internet request**; it trusts the verified internal assertion appropriately and runs authorization.

Block direct backend access and **strip/overwrite** client-sent principal headers such as `X-Authenticated-Client`.

### Model B: Service verifies HMAC and claims the nonce

The gateway must preserve signing inputs or forward protected original request data across the trust boundary. The service verifies and claims the nonce itself. It never trusts caller-controlled `X-Original-URI` or `X-Forwarded-*` unless sanitized/authenticated by the gateway.

**Architectural bug:** Both gateway and service **claim the same nonce** in the same replay database without delegation semantics. The gateway claims successfully, the service sees a duplicate, and every valid request fails. Define **one authoritative claim point** or a distinct internal verification protocol—never "fix" it by removing the replay database.

### Transformations to verify

| Gateway scenario | Risk | Expected outcome |
| --- | --- | --- |
| Gateway strips `X-Nonce` | Signing input loses data. | Reject/fail closed. |
| Gateway modifies nonce or timestamp | Client HMAC mismatches. | Reject, never silently alter signed metadata. |
| Duplicate nonce headers with differing case | Can trigger first/last parser differentials. | Reject duplicates at ingress. |
| Gateway rewrites URI/query after client signing | Canonical request diverges. | Verify at proper point or use protected mapping. |
| Proxy parses/re-serializes JSON | Raw body digest changes. | HMAC mismatch unless explicitly contracted otherwise. |
| Proxy converts HTTP/1.1 to HTTP/2 | Header framing/casing changes. | Canonicalize HTTP semantics properly, never sign raw framing. |
| Two separate regions receive replays | Both may claim. | Authoritative consistent store/routing, test failover. |
| Gateway verifies then service re-claims | Falsely rejects valid requests. | Pick one claim boundary. |
| Backend accepts `X-Authenticated-Client` from Internet | Identity spoofing. | Strip/overwrite, authenticate internal network. |

## 16. HTTP responses, logging, and resource limits

### Internal error classification

| Scenario | Decision | Applicable public response |
| --- | --- | --- |
| Missing/malformed nonce grammar, duplicate headers | Malformed request | 400 or 4xx error per contract. |
| Nonexistent/revoked secret/key, bad tag | Authentication failure | 401 or scheme-appropriate auth error. |
| Timestamp too old or too far in future | Freshness failure | Appropriate auth error, may be grouped externally. |
| Atomic insert reports duplicate | Replay rejected | Auth/replay error per policy; no side effects. |
| Database timeout/unavailable | Verification unavailable | 503 or appropriate service error, **fail closed**. |
| Principal lacks permission | Authorization denied | Usually 403. |
| Duplicate idempotency key, differing fingerprint | Business conflict | Possibly 409. |

**HTTP 401** is tied to standard HTTP authentication and `WWW-Authenticate`. APIs using custom `X-Signature` headers must define an explicit response/challenge policy; never assume any custom header automatically acts as a standard `Authorization` scheme.

Externally, return messages that do not reveal key existence, nonce/credential status, or HMAC byte mismatches. Internally, keep accurate reason codes:

```text
malformed_nonce
invalid_signature
credential_inactive
stale_timestamp
replay_nonce
replay_store_unavailable
forbidden_resource
idempotency_conflict
```

### Operational metrics

Track:

- `replay_claim_inserted_total`, `replay_claim_duplicate_total`.
- `replay_claim_unavailable_total` and latency percentiles.
- Live record counts, cleaned/expired row counts, TTL distribution.
- Clock skew across verifiers, DB, and regions.
- Valid HMAC request counts per credential class and traffic spikes.
- Failover/partition errors and post-retry replay rates.
- Business side-effect counts, idempotency conflicts, and transaction retries.

**Never log secrets, raw full HMAC tags, or sensitive bodies.** Consider masking keyId/nonce and avoid logging enough detail to reconstruct still-unexpired requests; retain correlation IDs and non-sensitive metadata per access/retention policies.

### Rate limits and DoS resilience

The nonce store usually takes a **write on every valid HMAC request**. Invalid HMACs **must not write**. Bound URI/header/body sizes, parsing cost, per-key/principal request rates, and total capacity so a credential holder cannot trigger a write storm. When replay uniqueness cannot be guaranteed, **never evict active records and let requests pass** just to keep the system "up."

## 17. Replay database test matrix

The test suite should include unit tests, **database integration tests with the real driver**, multi-verifier concurrency tests, and chaos/failover tests in permitted environments.

| # | Scenario | Expected outcome |
| --- | --- | --- |
| 1 | Valid HMAC, fresh timestamp, unused nonce. | Insert succeeds; request proceeds to authorization. |
| 2 | Verbatim request replayed while timestamp is valid. | Conflict/duplicate; reject replay. |
| 3 | Same credential+nonce, different body, validly re-signed. | Reject because replay key excludes body hash. |
| 4 | Same credential+nonce, new timestamp and new HMAC. | Reject because replay key excludes timestamp. |
| 5 | Same credential, fresh nonce, valid tag. | Claim succeeds if other rules pass. |
| 6 | Same nonce text, two independent credentials with valid secrets. | Under `(credential,nonce)` scope, each credential claims once. |
| 7 | Two key ID aliases for the same credential. | Test stable namespace without replay bypass. |
| 8 | Invalid HMAC tag with unused nonce. | Reject HMAC, **do not insert record**. |
| 9 | After invalid tag, valid request with the same unclaimed nonce. | May claim successfully. |
| 10 | Expired timestamp with valid HMAC. | Reject freshness, do not record nonce. |
| 11 | Far-future timestamp with valid HMAC. | Reject freshness, do not record nonce. |
| 12 | Signed nonce altered while keeping old tag. | HMAC mismatch. |
| 13 | Missing/invalid hex/wrong length/whitespace nonce. | Reject malformed. |
| 14 | Two `X-Nonce` headers differing in field-name case. | Reject duplicate at HTTP adapter. |
| 15 | Two threads claim the same nonce on an atomic store. | Exactly one inserted, one duplicate. |
| 16 | Two JVMs claim the same nonce on the same DB primary. | One insert succeeds, one unique conflict. |
| 17 | Two service instances using separate local `HashSet`s. | Test exposes flawed design: both may accept. |
| 18 | DB uses `SELECT` then `INSERT` without uniqueness. | Concurrency test exposes race. |
| 19 | PostgreSQL `ON CONFLICT DO NOTHING` under concurrent load. | Exactly one committed insert per key absent infra failures. |
| 20 | JDBC `SQLException` or transaction timeout. | Fail closed, never return ACCEPT. |
| 21 | DB commits claim then response times out. | Never assume nonce unclaimed; fail closed. |
| 22 | DB process crashes after claim before business write. | Retry with fresh nonce/idempotency; never casually reopen old nonce. |
| 23 | Unique constraint missing after migration. | Deployment/integration test fails before production. |
| 24 | Nonce record cleaned up inside freshness window. | Test exposes replay gap; fix TTL/cleanup. |
| 25 | Nonce claimed at `T-F`, replayed near `T+P`. | Record still exists; reject replay. |
| 26 | Symmetric ±300s window, 300s TTL from earliest claim. | Test must detect too-short TTL. |
| 27 | Asymmetric window `P=180,F=30`. | Expiry uses `T+P+margin`, not `T+F`. |
| 28 | Server clock differs from DB clock beyond margin. | Reject/isolate node or fail closed per time policy. |
| 29 | Redis `SET NX EX` on same key from two clients. | One success, one key-exists. |
| 30 | Redis uses `GET` then `SET`. | Race test proves non-atomicity. |
| 31 | Redis `SET` succeeds yet separate `EXPIRE` fails. | Test catches TTL-less key; use one atomic command. |
| 32 | Redis eviction drops unexpired record. | Must not let replay pass; capacity/fail-closed policy. |
| 33 | Redis failover loses acknowledged write. | Chaos test assesses durability/replay risk. |
| 34 | PostgreSQL replica lag while app reads replica to check nonce. | Never use read-replica checks in place of authoritative unique inserts. |
| 35 | Two-region eventual replication claims same key. | Test exposes double-accept; needs single authority/consistency. |
| 36 | Region partitioned from authoritative store. | Fail closed, never fall back to local cache. |
| 37 | HTTP gateway verifies/claims, service re-claims same nonce. | Architecture test catches misconfigured double-claim boundary. |
| 38 | Gateway removes/rewrites nonce, timestamp, or signed headers. | Signature mismatch/contract rejection. |
| 39 | Proxy alters query/path/body after signing. | Reject or verify at the proper trust boundary. |
| 40 | Key ID altered while keeping old tag. | Authn failure, never switch replay namespace to bypass. |
| 41 | Revoked key even with valid tag under old key. | Reject credential, do not proceed to claim. |
| 42 | Valid HMAC yet principal lacks resource permission. | Authorization denies, zero side effects. |
| 43 | Retry POST with fresh nonce, same idempotency key/body. | Business logic does not execute twice. |
| 44 | Retry POST with same idempotency key yet different body. | Business idempotency conflict. |
| 45 | Two fresh attempts with distinct nonces for same payment intent. | Replay DB allows; idempotency store handles deduplication. |
| 46 | Streamed body truncated/oversized before HMAC. | Reject, write neither nonce nor side effects. |
| 47 | Spike in invalid-signature requests. | Does not bloat nonce store due to bad ordering; rate limits hold. |
| 48 | Storage nearly full or cleanup lagging. | Monitoring/capacity alerts; never delete unexpired records. |
| 49 | Transactional outbox fails after replay claim. | Never claim exactly-once; valid retry/idempotency recovery. |
| 50 | HTTP/1.1 ↔ HTTP/2 across proxy preserving signed metadata. | Valid requests pass right verifier; replays blocked cluster-wide. |

### Assertions beyond HTTP status codes

Merely asserting `401` or `409` is not enough. Assert:

- One new claim record is **committed exactly once**.
- Duplicate requests produce no extra payments, events, or messages.
- Invalid tags and expired timestamps write **zero** nonces.
- When two instances receive the same key, **exactly one** node proceeds.
- When DB is unavailable, no code path falls back to ACCEPT.
- Record expiration exceeds the latest time the timestamp remains valid.
- Request principal/tenant comes from verified credentials, not caller-attached headers.
- Valid retries with fresh nonces produce no duplicate effects thanks to idempotency.

## 18. Replay database implementation checklist

### Before coding

1. Lock down the signing contract: nonce/timestamp/key ID **HMAC-signed** alongside protected method/URI/headers/body.
2. Lock down nonce grammar (e.g., 128-bit random, 32 lowercase hex) and SDK generation rules.
3. Lock down **stable credential namespaces** and alias/rotation behavior.
4. Lock down freshness `P/F`, UTC epoch seconds, clock skew budget, and timestamp check point.
5. Lock down expiry `T+P+margin` and retention/cleanup strategy.
6. Lock down consistency, durability, and routing across multiple verifiers/regions.
7. Lock down **one authoritative claim point** at gateway or service.
8. Lock down DB unavailability handling, timeout/ambiguous outcomes, and fail-closed rules.

### Before production

1. Run cross-language golden HMAC vectors and canonical request tests.
2. Verify unique constraints or atomic `NX` enforcement **on the real DB**.
3. Run concurrent race tests across multiple instances and multiple regions.
4. Test cleanup/TTL at both ends of the freshness window, including clock drift.
5. Test database failovers, network partitions, and lost acknowledgments.
6. Test requests passing through proxies/gateways preserving signed inputs.
7. Test business authorization and idempotency under real retries.
8. Verify metrics, alerts, quotas, security logs, and DB permissions.
9. Ensure zero business side effects before replay claim/authorization completes.
10. Re-review periodically when adding key aliases, changing signing versions, or expanding regions.

## 19. Practice exercises

### Exercise A — Writing a JDBC replay repository

From the PostgreSQL schema, implement `claim(credentialId, nonce, expiry)` using `PreparedStatement` and `INSERT ... ON CONFLICT DO NOTHING`.

**Pass criteria:** 1 inserted = fresh, 0 rows = replay, `SQLException` = fail closed; concurrent JDBC sessions using the same credential/nonce yield only one committed insert.

### Exercise B — Calculating TTL for an asymmetric window

Given:

```text
T = 1767225600
P = 180 seconds
F = 30 seconds
margin = 30 seconds
```

The request can arrive earliest at `N=T-30` and latest at `N=T+180`. Minimum record expiry:

```text
expiresAt = T + P + margin = 1767225810
TTL if claimed earliest at N = T-30:
  (T+180+30) - (T-30) = 240 seconds
```

Never use `now+P` as a universal formula for all timestamps.

### Exercise C — Multi-region testing

Deploy two verifiers in two regions capable of receiving the same signed request within 1 ms. Run comparative tests for:

- Two local caches using eventual replication only.
- One authoritative store with atomic constraints and proper consistency.
- Store connectivity loss from one region.
- Failover immediately after an acknowledged claim.

**Pass criteria:** under every permitted serving condition, two requests with the same replay key can never both be ACCEPTED; when guarantees cannot hold, fail closed.

### Exercise D — Separating replay and idempotency

Simulate a committed payment POST whose response was lost.

- Retry with **same nonce** → replay database rejects.
- Retry with **fresh nonce and fresh signature**, preserving signed old `Idempotency-Key` → replay database allows claim, idempotency store returns prior result.
- Retry with same idempotency key yet different body amount → idempotency conflict.
- Client A validly signs targeting resource B → authorization denies.

**Pass criteria:** separate assertions for HMAC, freshness, replay, authorization, and business idempotency.

## 20. Self-check questions

**Question 1.** Are valid HMAC-SHA256 and a valid timestamp enough to stop verbatim request replays?

*Answer:* No. HMAC verifies integrity of signed bytes and timestamps bound time. Within that window, an old request still has a valid tag. A replay database is needed to record spent nonces.

**Question 2.** Why is `(credentialId, nonce)` usually better than storing nonces globally?

*Answer:* Each credential gets its own namespace, avoiding contention and collisions across independent clients. However, credential identity must come from the verified registry; aliases of the same credential need explicit policy.

**Question 3.** Should body hash be added to the replay key to distinguish two different requests?

*Answer:* No, if the contract specifies one nonce per use per credential. Adding body hash allows reusing the same nonce with a different body and fresh tag.

**Question 4.** Why must you never use `SELECT` then `INSERT` without a unique constraint?

*Answer:* Two concurrent requests can both read "absent" and both insert. You need an **atomic insert-if-absent** and uniqueness constraint at the authoritative store.

**Question 5.** What does PostgreSQL `ON CONFLICT DO NOTHING` returning zero rows mean?

*Answer:* With a properly defined unique key, insert added no row because the record already exists. The verifier must reject the replay rather than letting the request pass just because no exception was thrown.

**Question 6.** Why are separate Redis `GET`/`SET`/`EXPIRE` commands dangerous?

*Answer:* There is a race between check and write; if the process crashes between `SET` and `EXPIRE`, the record may lack a TTL. Use atomic `SET ... NX EX` with expiration.

**Question 7.** With a ±300-second freshness window, is a fixed 300-second TTL from claim time always enough?

*Answer:* No. A timestamp can be valid from `T-300` to `T+300`. A nonce claimed early must survive nearly 600 seconds, plus a safety margin.

**Question 8.** If the replay database times out after sending the insert command, should the nonce be treated as unused?

*Answer:* No. The insert may have committed while the acknowledgment was lost. Indeterminate outcomes must fail closed; retry with a fresh nonce and idempotency if needed.

**Question 9.** Does `ConcurrentHashMap.compute` in one JVM stop replays across two pods?

*Answer:* No. It is atomic only within a single process. Pods must use an authoritative shared store with suitable consistency.

**Question 10.** What goes wrong if both gateway and service claim the nonce from the same signed request?

*Answer:* The second claim is flagged as a replay, potentially breaking all valid requests. Design a single authoritative claim boundary or trusted delegation.

**Question 11.** If a key is revoked, does the replay database still need to check nonces?

*Answer:* Never skip credential policy: revoked keys must be rejected prior to claiming. Old keys' nonce data still needs retention/migration rules rather than arbitrary deletion upon rotation.

**Question 12.** Does a replay database guarantee exactly-once payments?

*Answer:* No. It only enforces claiming each nonce once per window. Crashes, legitimate fresh-nonce retries, and external side effects still require dedicated idempotency, transactions/outbox, and reconciliation.

**Question 13.** Do valid HMAC and a successful replay-database claim prove a client is authorized for tenant B?

*Answer:* No. Authorization must evaluate principal, action, and resource separately; a single-use nonce grants no permissions.

**Question 14.** Why should you never record nonces from requests with invalid signatures?

*Answer:* An attacker without the secret could fill the store or occupy legitimate requests' nonces. Claim only after HMAC and freshness pass.

---

## References

- [RFC 2104 — HMAC: Keyed-Hashing for Message Authentication](https://www.rfc-editor.org/rfc/rfc2104): keyed MAC mechanism without built-in replay memory.
- [RFC 4231 — HMAC-SHA-224/256/384/512 Test Vectors](https://www.rfc-editor.org/rfc/rfc4231): known-answer vectors for HMAC-SHA256.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP methods, field semantics, and request interpretation.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): path/query and percent-encoding in canonical requests.
- [RFC 4648 — Base16, Base32, and Base64 Data Encodings](https://www.rfc-editor.org/rfc/rfc4648): hex and Base64URL for nonces/signatures.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): standard signature base/covered components, **distinct** from custom `REPLAY-DB-V1`.
- [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): atomic insert on unique conflicts.
- [PostgreSQL — Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html): unique/primary key constraints.
- [Redis — SET command](https://redis.io/docs/latest/commands/set/): `NX` and TTL in one operation.
- [Oracle Java SE 17 — `javax.crypto.Mac`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): computing HMAC-SHA256.
- [Oracle Java SE 17 — `MessageDigest`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): body hashing, raw tag comparison.
- [Oracle Java SE 17 — `ConcurrentHashMap`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): atomic `compute` within **one JVM**.
- [Oracle Java SE 17 — `Clock`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Clock.html): freshness clock and fixed-time tests.

**Remember:** A **replay database is not merely a cache remembering nonces**. It is an **atomic, consistent, properly bounded** decision source ensuring each nonce within a credential's scope is successfully claimed at most once while the request stays valid. Sign nonces/timestamps inside the canonical HTTP request via HMAC, **verify HMAC and freshness before writing**, use unique constraints or atomic `SET NX`, retain records until at least `T+P+margin`, and **fail closed** when database outcomes are unknown. Across instances/gateways/regions, designate one authoritative claim point; key rotation, idempotency, and **authorization** remain distinct control layers.
