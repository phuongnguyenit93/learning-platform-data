# Classifying Authentication, Configuration, Connectivity, Timeout, and Invalid Data Errors

A Java application issues a MongoDB read command and receives an exception. If the message says "cannot connect," the development team might rush to add retries; however, the actual root cause could be a wrong password, an untrusted TLS certificate, a hostname that does not route to a replica, an exhausted connection pool, or BSON data that cannot be decoded. Each case has **a different owner, remediation, and retry safety level**.

This lesson belongs to the **Error Handling** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module, where Java applications access NoSQL document (MongoDB), key–value (Redis), wide-column (Cassandra), and graph (Neo4j) models. The goal is to build a **root-cause classification** approach—rather than merely catching exceptions—so the system can recover appropriately, preserve write correctness, and emit useful operational signals.

After this lesson, learners will be able to:

- Distinguish **authentication**, **authorization**, **configuration**, **connectivity**, **timeout**, and **invalid data** errors, even when multiple categories share a surface-level exception.
- Identify whether an error occurred during configuration loading, driver initialization, transport establishment, authentication, query execution, or result decoding.
- Design an intermediate error layer in Java without leaking driver exceptions or secrets into the domain and API.
- Distinguish **rejected write commands**, **unmet business preconditions**, and **unknown write outcomes**; configure retries according to deadlines and idempotency.
- Build logs/metrics, diagnostic checklists, and integration tests across all four NoSQL systems.

## 1. Error Taxonomy: Grouping by Cause and Action

| Category | Common Symptoms | Nature | Recommended Handling |
| --- | --- | --- | --- |
| **Authentication** (connection auth) | Wrong/expired credentials, incompatible auth mechanism | Driver cannot prove its identity to the database | Check secrets, auth mechanism, credential rotation; **do not retry infinitely** |
| **Authorization** (database permissions) | Account logs in successfully but is denied read/write/DDL | Valid identity lacking permissions for the resource/operation | Check roles, database/keyspace/collection, and least-privilege permissions |
| **Configuration** | Missing URI, wrong port, wrong local DC, unselected database, invalid parameters | Application/infrastructure configured against the wrong contract | Fail fast, validate before serving traffic, fix deployment/config |
| **Connectivity** (connection/routing) | Unresolved DNS, connection refused/reset, node unreachable | Suitable communication channel not established or lost | Check DNS, network policy, TLS, routing, node health, pool |
| **Timeout** | Expired wait for server selection, connection acquisition, execution, or response | A step did not complete within the observable deadline | Identify the **timeout phase**, load, and whether the command may have been applied |
| **Invalid input/data** | Wrong type, missing required field, unknown enum, schema violation, unreadable codec | Request data or stored data violates the contract | Validation, migration/repair, serialization check; do not retry like network errors |
| **Business precondition/conflict** | `matchedCount=0`, LWT `[applied]=false`, version mismatch | Database evaluated the condition and **did not apply the update** | Return business result, re-read if needed; do not report an outage |
| **Unknown write outcome** | Timeout/reset after sending write request, lost commit response | Client does not know whether the command committed | Look up operation ID/source state, idempotent retry, reconcile |

**Note:** A single symptom can span multiple categories. For example, a failed TLS handshake is a **secure connectivity or certificate configuration** issue, not necessarily a wrong password. "No host available" in Cassandra may be caused by discovery, TLS, auth, or an unavailable node. Classification must rely on **the causal chain and operation context**, not a single phrase in an exception message.

### Five Questions to Answer When an Error Occurs

1. **Which operation?** Reading a key, conditional write, partition scan, opening a transaction, or decoding a DTO?
2. **At which phase did it fail?** Startup/config, DNS/connect, authentication, pool wait, server execution, or response decoding?
3. **Did the request reach the server?** If unknown during a write, the outcome may be ambiguous.
4. **Can it be safely retried?** Pure reads are typically easier to retry than `INCR`, payments, or external side effects outside the database.
5. **Who can fix it?** The user fixing input, developers fixing mapping, operations fixing secrets/networking, or the system self-healing via failover?

Proper classification allows telemetry to separate "users sending bad data" from "the database is unavailable," avoiding extra retries that worsen an overloaded cluster.

## 2. Identifying Errors Across Data Access Phases

A Java query typically crosses multiple boundaries:

```mermaid
flowchart TD
    A[Receive request] --> B[Validate input and application permissions]
    B --> C[Load database configuration]
    C --> D[Initialize client and select endpoint]
    D --> E[DNS / TCP / TLS / authentication]
    E --> F[Wait for pool / session / route]
    F --> G[Send command or query]
    G --> H[Server processing / replication / commit]
    H --> I[Receive response]
    I --> J[Decode and map data]
    J --> K[Return business result]
```

| Phase | Possible Errors | How to Distinguish |
| --- | --- | --- |
| Validate application | Malformed ID, negative value, insufficient API permissions | Return request error; **no database call needed** |
| Load config | Missing environment variable, empty local datacenter, URI parse failure | Startup or deployment configuration error |
| Resolve/connect | DNS fail, TCP refused, firewall block, wrong TLS CA | Connection/TLS error; server likely never saw the query |
| Authenticate/authorize | Invalid credentials, account lacks permissions | AuthN/AuthZ, may depend on target database |
| Acquire/route | Pool exhausted, no suitable node selected | Resource saturation, topology/routing, distinct timeout |
| Execute/commit | Invalid query, conflict, node overloaded, leader changed | Inspect engine response/error code |
| Receive | Connection reset or timeout after sending command | **Must not assume it definitely did not commit** |
| Decode/map | BSON/CQL/Cypher/JSON has incompatible type or legacy schema | Invalid stored data, codec/converter issue |

For instance, a Cassandra driver-layer `ReadTimeout` does not carry the same meaning as a `java.net.SocketTimeoutException` at another layer; the error category should include the **operation name, deadline, originating layer, and topology info**, rather than logging only "timeout."

Further distinguish **client errors before sending a command** from **errors while a request is in flight**. This is the most critical boundary when deciding whether to retry a command with side effects.

## 3. Authentication and Authorization: Do Not Return 401 in the Wrong Place

**Authentication (AuthN)** is the database verifying which account/client is connecting. **Authorization (AuthZ)** is whether that account is permitted to perform a specific operation.

Common causes:

- Wrong password/token, stale secret after rotation, disabled user.
- Wrong auth database or auth mechanism, incorrect client certificate identity.
- Workload identity missing required role or expired token.
- Login succeeds, but account lacks permissions on the target collection, keyspace, graph database, key prefix, or command.
- Staging/prod environments have stricter auth policies than dev, causing failures only upon deployment.

### Do Not Confuse with API User Authentication

A Java application may authenticate the HTTP user successfully, yet **the application's database credentials** are rejected. This is an **infrastructure** error, typically corresponding to an appropriate 5xx response—**not** returning `401 Unauthorized` to the end user and asking them to log in again.

| Situation | Who Can Fix It | Typical Appropriate API Response |
| --- | --- | --- |
| API caller is not logged in | Client/user | `401` per API standard |
| Caller lacks permission on the resource | Client/user | `403` or `404` per concealment policy |
| Service's MongoDB user has wrong password | DevOps/secret manager | 5xx service error, operational alert |
| Cassandra account lacks SELECT permission | Ops/DBA/IAM | 5xx service error, fix least-privilege grants |
| Neo4j role disallows node updates | Ops/data permissions | 5xx service error; do not escalate to admin user |

When troubleshooting, never print credentials, URIs containing passwords, access tokens, private keys, or sensitive details in logs, traces, HTTP bodies, or tickets. When verification is needed, log the **configuration source and sanitized non-sensitive identity** (secret reference name, profile, sanitized target database), never the secret value.

### When Can You Retry?

Most wrong-credential, auth-mechanism, or missing-permission errors will not resolve through rapid retries. Classify them as **non-retryable until configuration or credentials change**. When secret rotation is used, the driver may need to recreate connections or pools; maintain a safe refresh plan and validate new credentials on staging.

Some errors look like auth failures at first glance but stem from **TLS or connectivity**: expired certificates, hostname mismatch, untrusted CA chain. Although certificate verification is a form of identity verification, the fix differs from "changing the database password."

## 4. Configuration Errors: Validate Before Touching the Network

Configuration should be validated **fail-fast** at startup, before marking readiness and accepting traffic. Never wait until the first post-deployment request to discover a missing environment variable.

| Setting | Risk If Misconfigured | Minimum Validation |
| --- | --- | --- |
| MongoDB URI/database/authSource | Connecting to wrong database, wrong auth database, replica routing failure | Valid URI, required database, TLS policy |
| Redis URI/cluster mode/key prefix | Standalone client hitting Redis Cluster, overwriting another environment's keys | Scheme `redis://`/`rediss://`, topology, namespace |
| Cassandra contact points/local DC/keyspace | Failing to find nodes or picking wrong datacenter, querying wrong keyspace | Host, required DC, keyspace, TLS/auth |
| Neo4j URI/database/routing | Direct/routing mismatch, querying wrong database | Matching URI scheme, database, and TLS |
| Timeout/deadline | Too short causes false timeouts; too long hangs requests | Positive duration, aligned with SLO and retries |
| Pool/queue size | Pool exhaustion, connection storms, or unbounded queues | Reasonable bounds and resource limits |
| Credentials | Wrong secret reference, unmounted secret | Secret provisioning path, workload read access, never log values |

### Typed Java Validation Example

```java
import java.time.Duration;
import java.util.Map;

public record DatabaseSettings(
        String uri,
        String database,
        Duration requestTimeout,
        int maxConnections
) {
    public DatabaseSettings {
        if (uri == null || uri.isBlank()) {
            throw new IllegalArgumentException("APP_DATA_URI is required");
        }
        if (database == null || database.isBlank()) {
            throw new IllegalArgumentException("APP_DATA_DATABASE is required");
        }
        if (requestTimeout == null ||
                requestTimeout.isZero() || requestTimeout.isNegative()) {
            throw new IllegalArgumentException(
                "APP_DATA_REQUEST_TIMEOUT_MS must be positive");
        }
        if (maxConnections < 1 || maxConnections > 1000) {
            throw new IllegalArgumentException(
                "APP_DATA_MAX_CONNECTIONS outside allowed range");
        }
    }

    public static DatabaseSettings fromEnv(Map<String, String> env) {
        try {
            String uri = env.get("APP_DATA_URI");
            String database = env.get("APP_DATA_DATABASE");
            long millis = Long.parseLong(
                env.getOrDefault("APP_DATA_REQUEST_TIMEOUT_MS", "3000"));
            int pool = Integer.parseInt(
                env.getOrDefault("APP_DATA_MAX_CONNECTIONS", "30"));
            return new DatabaseSettings(
                uri, database, Duration.ofMillis(millis), pool);
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(
                "Invalid numeric database configuration", ex);
        }
    }
}
```

This illustrates a shared configuration contract, **not** a list of properties understood directly by all four drivers. In a real adapter, map settings accurately to the specific driver's timeout/pool options and validate driver-specific fields such as Cassandra's local DC or Neo4j's routing URI. The `1000` cap in the example is an illustrative application guardrail, not a recommendation to run a 1000-connection pool.

**Separate three error types:** missing/malformed config is a startup error; syntactically valid config that cannot route to the server is a connectivity error; reaching the right server with an under-privileged account is an AuthZ error. This distinction clarifies where to fix the issue.

## 5. Connectivity: DNS, TCP, TLS, Topology, and Connection Pool

Successful connectivity requires the **right endpoint and the right network path**, not just a matching hostname/port on paper.

### Ordered Diagnostic Checklist

1. **Execution context:** Is the app running from an IDE, container, CI, or pod? `localhost` inside a container refers to that container itself, not an adjacent database service.
2. **DNS and service discovery:** Does the hostname resolve to the expected IP? Does service discovery return the right nodes/seeds?
3. **Network policy:** Is the port reachable, or blocked by a firewall, private network, proxy, or allowlist?
4. **TLS:** Which CAs does the client trust, does the hostname match the certificate, and do both sides support the protocol?
5. **Authentication/authorization:** Once the handshake reaches the right server, are the credentials and roles accepted?
6. **Topology:** Are replica sets, shards, clusters, local DC, routing tables, and advertised node addresses reachable from the client?
7. **Pool and resources:** Are clients waiting too long to acquire a connection, has the server hit max connections, is a thread/event loop blocked, or are long queries holding connections?

A successful `ping` from the host **does not prove** the application uses the right secret, URI, TLS settings, or can read/write the target database. Verify from the **same network context and driver path** as the application.

### Easily Confused Errors

| Symptom | Possible Cause | What to Verify |
| --- | --- | --- |
| `Connection refused` | Service not running, wrong port, mispointed endpoint | Network path and listen address |
| DNS lookup fail | DNS, service name, cluster namespace, internal network | Resolver inside the container/pod |
| TLS handshake fail | CA, expired certificate, hostname mismatch, TLS mode | Truststore, endpoint name, certificate chain |
| Pool acquisition timeout | Connection leak, slow query, undersized pool, or DB overload | Active/idle/waiting counts, timeouts, query latency |
| MongoDB server selection timeout | Replica set undiscovered, bad TLS/network, no matching node | Driver topology, primary/secondary state, seed URI |
| Redis redirect/topology error | Standalone client hitting Cluster, shard migration, wrong route | `MOVED`/`ASK`, cluster-aware client |
| Cassandra all nodes failed | Contact point, local DC, auth, network, or bootstrap | Root cause **per node** |
| Neo4j routing failure | Direct/routing URI mismatched with topology, wrong database, or no writer | Driver routing table, leader, DNS |

Do not react by **immediately increasing pool size** when timeouts appear: if slow queries hold connections longer, a larger pool can flood the server with more concurrent work and drive P99 latency higher. First measure pool wait time alongside query duration and server health.

### Readiness and Liveness

- **Liveness** should reflect whether the process is still capable of operating; do not restart apps en masse just because the database had a brief disconnect.
- **Readiness** reflects whether an instance can serve expected traffic; account for required dependencies and valid fallback paths.
- **Startup checks** need timeouts, safe failure reasons, and checks against the intended database/role; do not run heavy migrations inside every health probe.

For an app using Redis strictly as a cache with a fallback, Redis unavailability may be a degradation rather than readiness DOWN. For an app that writes solely to Cassandra with no durable alternative queue, an unreachable Cassandra cluster may prevent it from serving requests.

## 6. Timeout: Where Did It Time Out and Is the Write Outcome Known?

The word "timeout" describes **what the client observed**, not directly the underlying cause. Distinguish:

| Timeout | What Is Being Waited On? | Likelihood Server Performed the Write? |
| --- | --- | --- |
| DNS/connect timeout | Establishing a new connection to the endpoint | If the request truly was never sent, this attempt did not execute |
| TLS/authentication timeout | Handshaking or authenticating the connection | The business command was not sent on that connection; earlier commands may exist |
| Server selection / topology timeout | Selecting a suitable node | Usually has not sent the current operation; confirm driver context |
| Pool acquisition timeout | Acquiring a connection from the pool | Usually has not sent the new operation; avoid guessing if upper layers retry |
| Request/read/socket timeout | Sent or sending and waiting for server response | **May have executed or committed** |
| Transaction commit timeout | Did not receive full commit confirmation | Outcome may be unknown; requires lookup/reconciliation |

Consider a state-transition request:

```text
T0  Java client sends conditional update version=7 -> 8
T1  Server applies and persists the result
T2  Network drops the response packet
T3  Client receives a timeout
T4  Client retries with the same version=7
T5  Server reports condition not met because current version is 8
```

If the retry's `condition not met` result is translated into "the user's action failed," the API is wrong: the original request may already have succeeded. For Redis `INCR` or Cassandra counters, uncontrolled retries can also produce **duplicate side effects**.

### Practical Retry Matrix

| Operation Type | If Error Occurs Before Sending | If Error Occurs After It May Have Been Sent |
| --- | --- | --- |
| Pure GET/read | Can retry with limits | Usually retryable if corresponding consistency/read routing is acceptable |
| Upsert by stable business key | Can retry | Retry only if semantics are idempotent; verify write concern and side effects |
| Version-based conditional update | Can retry | Look up operation ID or re-read; a conflict on retry does not prove the first attempt failed to commit |
| Redis `INCR` / Cassandra counter | Can retry if definitely unsent | Do not retry blindly; requires dedup or reconciliation |
| Transaction with callback | Per driver/retry policy | Callback may re-run, so do not perform non-idempotent external side effects inside |
| Calling a payment gateway from a use case | Per provider contract | Requires a dedicated idempotency key for the payment operation |

### Deadline, Backoff, and Attempt Limits

Suppose an API has an 800 ms deadline; a database call that times out at 1,500 ms and retries three times will blow past its budget long before finishing. Proper design requires:

- An overall application deadline, allocating timeout budgets across pool, connect, server selection, and query phases.
- Bounded retries, exponential backoff with jitter where appropriate, and **never retrying every exception**.
- Circuit breakers/backpressure to avoid request storms when a cluster is overloaded.
- Keeping `operationId` stable across attempts.
- Returning an **unknown outcome** or in-progress status when reconciliation is incomplete, rather than claiming success or failure without evidence.

You cannot apply a single hardcoded timeout value mechanically across MongoDB, Redis, Cassandra, and Neo4j: each driver has distinct wait phases and retry policies.

## 7. Invalid Data: Know Where the Bad Data Originated

"Invalid data" does not automatically mean HTTP 400. Identify where the data failed validation:

| Error Source | Example | Proper Handling |
| --- | --- | --- |
| **Client input** | Malformed ID, negative quantity, invalid JSON syntax | Validate at the API boundary, return appropriate 4xx |
| **Business rule/state** | `CANCELLED` status cannot be paid | Domain error/conflict, not a codec error |
| **Developer query/schema mistake** | Wrong CQL column name, invalid Cypher syntax, unsupported codec type | Implementation bug, fix query/migration; do not auto-retry |
| **Stored data mismatches model** | Missing required field, unknown enum, changed JSON type | Schema migration/quarantine, corrupted-data metrics |
| **Corrupted serialized payload** | Truncated Redis JSON, wrong charset bytes, double JSON encoding | Inspect serializer/codec, versioning, controlled cache eviction |
| **Database constraint** | Duplicate key, constraint violation | Convert to business conflict only when the constraint matches the domain contract |
| **Outdated data version** | v1 data read by a converter that only understands v2 | Backward reader, versioned migration, canary |

### Example: BSON Data Type Mismatch

Suppose MongoDB stores:

```json
{
  "_id": "O-77",
  "status": "PAID",
  "totalMinor": "150000",
  "schemaVersion": 1
}
```

However, the new model expects `totalMinor` to be an integer. Casting directly:

```java
Number total = (Number) document.get("totalMinor");
```

will throw `ClassCastException` if the field is stored as a `String`. This is a **stored data decoding/mapping error**, not MongoDB losing connectivity.

A mapper can handle this intentionally:

```java
import org.bson.Document;

public final class OrderDataMapper {
    public long readTotalMinor(Document stored) {
        Object raw = stored.get("totalMinor");
        if (raw instanceof Long value) return value;
        if (raw instanceof Integer value) return value.longValue();

        // Allow legacy string data only when schemaVersion is explicitly verified;
        // do not blindly parse every String and mask corruption.
        Object schemaVersion = stored.get("schemaVersion");
        if (Integer.valueOf(1).equals(schemaVersion)
                && raw instanceof String value) {
            try {
                return Long.parseLong(value);
            } catch (NumberFormatException ex) {
                throw new InvalidStoredDataException(
                    "Invalid legacy totalMinor", ex);
            }
        }
        throw new InvalidStoredDataException(
            "Invalid totalMinor storage type");
    }

    public static final class InvalidStoredDataException
            extends RuntimeException {
        public InvalidStoredDataException(String message) {
            super(message);
        }
        public InvalidStoredDataException(String message, Throwable cause) {
            super(message, cause);
        }
    }
}
```

This example assumes `schemaVersion=1` stored monetary amounts as strings, while newer versions use numbers. In a real system, guard against numeric overflow, maintain consistent currency units and precision, run legacy data migrations, and check for null/missing fields and unknown enums. When a converter encounters invalid data, log the **sanitized ID, field name, schemaVersion, and correlation ID**; do not log the full document, which may contain sensitive data.

### Distinguishing Source Data Errors from Cache Data Errors

If Redis is strictly a rebuildable cache, a corrupted JSON payload can be handled by **invalidating the key** and re-reading from the authoritative source, accompanied by metrics/alerts. Do not mask parse errors by defaulting to `0` or "unpaid order," as that alters business meaning.

If durable source data (a MongoDB document, Cassandra row, or Neo4j properties) is invalid, automatically deleting the record to "fix" it destroys evidence and breaks integrity. Use migration strategies, quarantine/dead-letter handling (if ingested via pipeline), controlled repair, and root data inspection.

## 8. Recognizing Signals in MongoDB, Redis, Cassandra, and Neo4j

Exception names vary across library versions; verify against the actual driver in use. The table below is a **starting point**, not an absolute classification ruleset.

| System | Common Signals/APIs | What to Distinguish |
| --- | --- | --- |
| **MongoDB Java Driver** | `MongoSecurityException`, `MongoSocketException`, `MongoTimeoutException`, `MongoCommandException`, `MongoWriteException` | AuthN, transport, server selection, command/permission, duplicate key, or write concern |
| **Lettuce/Redis** | `RedisConnectionException`, `RedisCommandTimeoutException`, `RedisCommandExecutionException`; server or script errors | Disconnected, command timeout, AUTH/ACL, wrong type/command, cluster topology |
| **Cassandra Java Driver 4.x** | `AllNodesFailedException`, `DriverTimeoutException`, authentication/query/server exceptions; LWT `[applied]` | Per-node causes; driver vs server timeout; condition false is not an exception |
| **Neo4j Java Driver** | `AuthenticationException`, `ServiceUnavailableException`, `SessionExpiredException`, `ClientException`, `TransientException` | Auth, routing/leader/session, Cypher/constraint error, retryable transient error |

Never classify solely via `exception.getMessage().contains("timeout")`: messages can change, get wrapped, be localized, or contain sensitive data. Inspect **subtypes, engine-issued error codes, nested causes, and the invocation phase**.

### 8.1. MongoDB: Server Selection Errors Differ from Write Condition Failures

- `MongoTimeoutException` can cover failure to select a server matching criteria; this alone does not prove the command was sent.
- `MongoSocketException` reflects a communication failure; if it occurs during a write, the outcome may be unknown.
- `MongoSecurityException` typically indicates authentication/credential issues. TLS handshake failures can also surface under socket/connect categories; inspect the cause chain.
- `MongoWriteException` or server command errors can carry codes for duplicate keys, permissions, or validation; map by **constraint and operation**.
- `UpdateResult.getMatchedCount() == 0` from a successful response indicates an **unmet condition**, not an exception.

Example of initializing a MongoDB error classifier at the adapter boundary:

```java
import com.mongodb.MongoException;
import com.mongodb.MongoSecurityException;
import com.mongodb.MongoSocketException;
import com.mongodb.MongoTimeoutException;

enum AccessPhase { STARTUP, READ, WRITE }

enum FailureKind {
    AUTHENTICATION,
    CONNECTION,
    TIMEOUT,
    UNKNOWN_WRITE_OUTCOME,
    OTHER
}

record FailureInfo(FailureKind kind, boolean retryCandidate) {}

final class MongoFailureClassifier {
    static FailureInfo classify(MongoException error, AccessPhase phase) {
        if (error instanceof MongoSecurityException) {
            return new FailureInfo(FailureKind.AUTHENTICATION, false);
        }
        if (error instanceof MongoSocketException) {
            // An in-flight write may already have been applied by the server.
            return phase == AccessPhase.WRITE
                ? new FailureInfo(FailureKind.UNKNOWN_WRITE_OUTCOME, false)
                : new FailureInfo(FailureKind.CONNECTION, true);
        }
        if (error instanceof MongoTimeoutException) {
            // Cannot tell from the broad subtype alone whether the command was sent.
            return phase == AccessPhase.WRITE
                ? new FailureInfo(FailureKind.UNKNOWN_WRITE_OUTCOME, false)
                : new FailureInfo(FailureKind.TIMEOUT, true);
        }
        return new FailureInfo(FailureKind.OTHER, false);
    }
}
```

This is a **conservative pattern** to avoid retrying a write with an ambiguous outcome—not a complete classifier for all MongoDB error codes. When reliable driver logs confirm the request was never sent, the application may reclassify; when driver-level retryable writes are enabled, understand the operation semantics and avoid blindly stacking another retry loop on top. Authorization, schema validation, write concern, and duplicate key errors must be added per real-world cases.

### 8.2. Redis: A Command Failure Is Not Necessarily a Connection Failure

- Connecting to Redis successfully and calling an operation for the wrong data type (e.g., `HGET` on a string key) is a **command/data model error**, not a network outage.
- `NOAUTH`/`NOPERM` reflect authentication/authorization, though depending on the client/version they may be wrapped as command execution errors. Inspect safe server error codes/responses.
- In Redis Cluster, `MOVED`/`ASK` and topology shifts require a cluster/routing-aware client; they do not mean the business key is invalid.
- A timeout after `SET`, `INCR`, or a Lua script can leave an ambiguous outcome; Redis replication/failover also affects durability.

Never write `catch (RedisCommandTimeoutException) { redis.incr(key); }` for billing logic without idempotency protection. If Redis is strictly a cache, you can degrade/fallback to the authoritative source, provided stale-data policies and telemetry are in place.

### 8.3. Cassandra: Inspect Per-Node Errors and Consistency Levels

- `AllNodesFailedException` usually contains per-node causes; some nodes may have timed out while others failed auth/TLS or were unreachable. Do not lump everything into "database offline" before checking root causes.
- Driver-side timeouts differ from server-side read/write timeouts or `Unavailable` errors; consistency level and replica placement shape how the cluster responds.
- `InvalidQueryException` or type/schema errors are typically CQL/migration bugs—do not retry them like network glitches.
- LWT `[applied]=false` is a conditional result; if a timeout occurs and no LWT response arrives, **never assume `applied=false`**.
- Counter updates are not idempotent; retries or replays can double-increment.

Verify contact points, `localDatacenter`, keyspace, authentication, TLS, and regular/serial consistency levels used by the **exact statement**. A query may succeed at `LOCAL_ONE` yet time out at `LOCAL_QUORUM` when a replica has issues; capture the configuration in logs and tests.

### 8.4. Neo4j: Cypher No-Match Differs from a Transaction Error

- `MATCH ... WHERE` finding no nodes validly returns **zero records**; this is not a network failure.
- `ClientException` may indicate a query/constraint error or invalid request to the database, depending on the error code.
- `TransientException` may signal a server condition eligible for retry; evaluate the transaction function and side effects.
- `SessionExpiredException`/`ServiceUnavailableException` point to topology/connection/session issues; if commit state is unclear, verify.
- Authentication/authorization errors must be separated from a nonexistent graph database or bad routing.

Neo4j Java Driver provides transaction functions like `executeRead`/`executeWrite` with configurable retry behavior for transient errors. Do not send emails or invoke non-idempotent payment calls **inside a callback that may be re-executed**.

## 9. Error Boundaries in Java: Business Outcomes vs. Infrastructure Errors

A repository should **return a business outcome when the database confirms a condition was not met** and **raise a technical signal when the query could not be executed**. Never overload `Optional.empty()` for both "no row found" and "connection lost."

Example result types:

```java
public sealed interface WriteOutcome
        permits WriteOutcome.Applied,
                WriteOutcome.ConditionNotMet,
                WriteOutcome.Unknown {
    record Applied(long newVersion) implements WriteOutcome {}
    record ConditionNotMet() implements WriteOutcome {}
    record Unknown(String operationId) implements WriteOutcome {}
}

public interface OrderRepository {
    WriteOutcome markPaidIfVersion(
        String tenantId,
        String orderId,
        long expectedVersion,
        String operationId
    );
}
```

The contract can complement this with dedicated infrastructure exceptions or a failure result variant for config/auth issues, as long as it remains consistent:

- `Applied`: the database **confirmed** the operation under the chosen write semantics.
- `ConditionNotMet`: a response confirmed the condition did not match; re-reading may be needed for the exact reason.
- `Unknown`: after sending a write, evidence of commit/rollback is insufficient; caller uses `operationId` to reconcile.
- Authentication, configuration, unrecoverable connectivity, or corrupted-data errors must preserve their **error category** and safe diagnostic details for handling and observability.

### Preventing Misguided Exception-to-Business-Error Conversion

**Wrong:**

```java
try {
    repository.markPaidIfVersion(tenantId, orderId, version, operationId);
} catch (Exception ignored) {
    throw new BusinessConflictException("Order cannot be paid");
}
```

This branch hides every failure: even a database network outage becomes "invalid order state," and the request might actually have committed while the client is told otherwise.

**Proper responsibility flow:**

```text
Application:
  authorize + validate input
  -> call repository
     -> Applied: handle success per contract
     -> ConditionNotMet: read/evaluate state if needed, return conflict/not found
     -> Unknown: look up operationId or return indeterminate status
     -> Technical failure: use category to decide retry/fail fast/alert

Adapter:
  valid driver response -> domain-aware result
  driver exception -> classify by phase/cause/code
  invalid stored data -> raise dedicated integrity/migration error
```

A read-only query timeout may allow bounded retries; a write timeout must **not** be replayed automatically unless the application guarantees idempotency. In many stacks, the driver already performs default retries and may manage transaction semantics, so the application layer must understand driver behavior before adding another retry layer.

## 10. HTTP, Logs, and Metrics Must Reflect the True Fault

Suggested mappings for Java services:

| Verified Root Cause | Suggested HTTP Status | Notes |
| --- | --- | --- |
| User input has invalid structure/type | `400 Bad Request` | Do not push unvalidated data to the DB |
| Caller authentication missing | `401 Unauthorized` | Distinct from invalid database credentials |
| Caller lacks permission on resource | `403 Forbidden` or `404 Not Found` | Per security concealment policy |
| Resource not found via valid read path | `404 Not Found` | Not equivalent to a timed-out query |
| Business state disallows operation | `409 Conflict` | Condition genuinely not met |
| `If-Match`/ETag mismatch | `412 Precondition Failed` | Only when precondition failure is confirmed |
| Driver temporarily disconnected, service unavailable | `503 Service Unavailable` | May include `Retry-After` if justified |
| Deployment error, DB auth failure, incompatible schema | `500` or `503` depending on availability semantics | Internal alert; never blame the user |
| Write outcome unknown | Contract-defined response with lookup key | Do not guess success or conflict |

`202 Accepted` is appropriate only if the server **has accepted work with trackable or durably persisted state**. A timed-out connection does not prove the work was received; without an idempotency/status endpoint, be transparent that the outcome is unknown.

### Useful Logs Without Leaking Secrets

A technical event can record:

```json
{
  "event": "data_access_failure",
  "operation": "markPaidIfVersion",
  "engine": "mongodb",
  "category": "unknown_write_outcome",
  "phase": "write_response",
  "correlationId": "req-8b0",
  "retryAttempt": 1,
  "elapsedMs": 806,
  "outcomeKnown": false
}
```

In real logs, you can add the **config/profile name, sanitized exception class and server error code**, node/DC, and transaction/operation ID when needed. Never log full connection URLs, secrets, payloads containing PII, or sensitive fields. Trace IDs and operation IDs belong in investigative logs rather than unbounded-cardinality metric labels.

Suggested metrics:

- `data_access_failures_total{engine,category,operation}` with a controlled label set.
- `data_access_duration_seconds`, `data_access_pool_wait_seconds`, and P95/P99 distributions.
- `data_access_timeouts_total{phase}`, `data_access_retry_total{reason}`.
- `unknown_write_outcomes_total`, `idempotency_reconciliations_total`.
- `stored_data_decode_failures_total{schema_version}`, without personal IDs as labels.

Do not lump `ConditionNotMet` counts into infrastructure errors: optimistic lock contention can be normal business traffic, whereas persistent timeouts require operational intervention.

## 11. Symptom-Based Incident Runbooks

### When All Requests Fail Authentication

1. Check recent deployments/secret rotations and secret-reference-to-workload mappings.
2. Verify account existence, auth source/mechanism, and least-privilege grants on the actual database.
3. Distinguish a wrong password from TLS CA/certificate or hostname mismatch issues.
4. Check how the connection pool recreates connections when credentials rotate; never expose secrets in logs.
5. After fixing, run **one scoped read/write check** using the service's real permissions and watch error rates.

### When Request Timeouts Spike Suddenly

1. Break down timeouts by connect, server selection, pool wait, query/response, and commit phases.
2. Compare P95/P99 and waiting connections against database load/CPU/IO.
3. Check elections, replica lag, cluster routing, network drops, and node limits.
4. Verify retry counts across driver, adapter, and API gateway; prevent retry storms.
5. For timed-out writes, track operation IDs and re-read/reconcile outcomes before replaying.

### When Only a Subset of Records Fails to Read

1. Identify which `schemaVersion` and which codec/serializer/converter the records use.
2. Check missing fields, wrong types, nulls, unknown enums, datetime precision, and currency/overflow issues.
3. Compare against application versions that wrote the data; check rollouts and migrations.
4. For caches, perform controlled invalidation and refetch from source; for durable data, do not auto-delete.
5. Record the failure rate and plan a read-compatible migration, quarantine, or repair.

### When the Application Fails to Become Ready After Deploy

1. Check for missing or invalid configuration before concluding the server is down.
2. Verify endpoints from the pod/container network context; avoid misusing `localhost`.
3. Test authentication, permissions, and TLS using the application's actual driver and identity.
4. Determine which dependencies are truly required and whether fallback paths exist.
5. Distinguish slow startup from liveness failure; avoid infinite restart loops.

Runbooks should map to **stable error category codes**; document clear owners and safe actions rather than leaving a giant stack trace.

## 12. Testing Errors: Unit, Integration, and Failure Injection

A reliable test suite must produce the **exact failure type** and verify how the system responds, not merely assert "an exception was thrown."

| Scenario | How to Reproduce in Test Environment | Expected Outcome |
| --- | --- | --- |
| Config missing URI | Omit required variable | Fail fast before serving traffic; message hides secrets |
| Wrong credentials | Test account with wrong password | AuthN error; no infinite retries |
| Under-privileged account | Read-only account attempting write | Dedicated AuthZ error; not turned into business conflict |
| Wrong DNS/port | Nonexistent endpoint or closed port | Connectivity error; bounded retries if appropriate |
| Untrusted TLS CA | Test certificate outside truststore | Diagnosable TLS error; never auto-enable `trustAll` |
| Pool exhausted | Hold connections with bounded test requests | Pool wait/timeout; do not blindly increase pool size |
| Drop response after server processes write | Test proxy drops response | Unknown outcome; idempotency/reconciliation |
| Legacy data | Write old-schema document/value | Versioned converter handles cleanly; no wrong defaults |
| Corrupted payload | Store malformed JSON in Redis | Controlled cache invalidation or explicit decode error |
| CAS mismatch | Two writers using same version | Return conflict/condition failure; do not report DB outage |
| Cassandra LWT false | Use stale `IF version` | `[applied]=false` treated as valid outcome |
| Neo4j MATCH returns no record | Query with valid but absent ID | Empty result, not a network error |
| Retry Redis `INCR` after timeout | Drop response, resend same operation | No double-counting if business requires exactness |
| Redis/Neo4j/Mongo/Cassandra failover | Cluster test with appropriate replicas/leaders | Verify visibility, availability, and outcome per config |

### Configuration Boundary Test Sample

```java
import java.util.Map;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

final class DatabaseSettingsTest {
    @Test
    void rejectsMissingUri() {
        Map<String, String> env = Map.of(
            "APP_DATA_DATABASE", "orders",
            "APP_DATA_REQUEST_TIMEOUT_MS", "3000",
            "APP_DATA_MAX_CONNECTIONS", "30"
        );
        IllegalArgumentException error = assertThrows(
            IllegalArgumentException.class,
            () -> DatabaseSettings.fromEnv(env)
        );
        assertTrue(error.getMessage().contains("APP_DATA_URI"));
    }

    @Test
    void rejectsInvalidTimeout() {
        Map<String, String> env = Map.of(
            "APP_DATA_URI", "mongodb://localhost:27017",
            "APP_DATA_DATABASE", "orders",
            "APP_DATA_REQUEST_TIMEOUT_MS", "invalid"
        );
        assertThrows(IllegalArgumentException.class,
            () -> DatabaseSettings.fromEnv(env));
    }
}
```

This is a **configuration unit test**; it does not prove driver errors are mapped properly. For connectivity and timeout errors, run integration tests against real MongoDB/Redis/Cassandra/Neo4j instances or Testcontainers where feasible; failover cases require realistic topologies and cannot be fully reproduced with a standalone mock client.

### Verifying Outcomes Against an Oracle

For write timeouts, record `operationId`, source state before/after, send and response timestamps, driver errors, and retry attempts. Classify test outcomes as:

- **PASS:** the system classifies accurately, preserves invariants, and produces sufficient evidence.
- **FAIL:** a clear violation occurs, such as `INCR` retries causing double increments contrary to the contract.
- **INCONCLUSIVE:** insufficient evidence to prove whether the server committed; add logging, operation IDs, or fault injection.

Never turn a timeout test where commit wasn't observed into an assertion that "the server did not write." Conversely, do not require every timeout test to finish successfully right away; the system must handle and communicate ambiguous states properly.

## 13. Case Study: Order API Backed by Two NoSQL Stores

A Java application uses MongoDB for orders and Redis for summary caching, while also considering Cassandra for event history and Neo4j for customer–product relationships. A `POST /orders/O-17/pay` API carries `expectedVersion=7` and `operationId=pay-88`.

During a rollout, several incidents occur:

1. An instance fails to start because `APP_MONGO_URI` is missing.
2. An instance connects to MongoDB but write operations are rejected due to insufficient account permissions.
3. After rotating the Redis secret, a batch of requests fails authentication.
4. Several MongoDB requests time out after sending the status update.
5. Redis cache contains version 1 JSON with `totalMinor` as a string, while the new app only reads numbers.
6. Two clients attempt payment with `expectedVersion=7`; only one conditional write matches.
7. A Cassandra consumer persists events after retry, and duplicate counts appear in a dashboard.
8. A Neo4j client reads the graph from a cluster using misconfigured routing URI and database name.

**Tasks:**

- Classify each incident in a table by `category`, `phase`, `retrySafety`, `owner`, `API behavior`, and `metric/log`.
- Explain why MongoDB `matchedCount=0` differs from a timeout, and when you cannot conclude an operation did not commit.
- Propose configuration guardrails and a verifiable secret/TLS plan for CI/staging.
- Outline a Redis legacy JSON mapper that avoids defaulting invalid amounts to 0.
- Design idempotency around `operationId` so duplicate requests do not trigger a second payment.
- Propose at least six integration tests covering auth, connectivity, timeout, invalid stored data, conditional conflict, and failover.

**Solution hints:** Incident (1) is configuration; (2) is database authorization; (3) is authentication or credential refresh; (4) must classify timeouts as **unknown write outcome** without contrary proof; (5) is data compatibility/serializer; (6) is a conditional business conflict for the losing writer; (7) is retry/idempotency and derived-data handling, not simply "Cassandra failed"; (8) is typically configuration/routing/connectivity depending on the actual response. The application relies on the source of truth, operation IDs, and re-reads to reconcile; the adapter reports errors by phase/cause without turning timeouts into 409. Redis cache can be invalidated and re-read from MongoDB when payloads are corrupted, while the API must never guess payment status or default monetary amounts.

**Key takeaway:** To handle NoSQL errors properly, first determine **who rejected the request, at which phase, for what reason, and whether the command may have taken effect**. Authentication, authorization, configuration, connectivity, timeout, invalid data, and business conflicts are distinct categories. Context-aware classification, bounded retries, idempotency, and observability form the foundation for running Java applications safely when distributed stores experience faults.
