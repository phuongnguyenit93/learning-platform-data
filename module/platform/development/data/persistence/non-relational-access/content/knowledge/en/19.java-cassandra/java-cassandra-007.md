# Handling IF Conditional Results and Unapplied Conditions

## 1. Why Is `IF NOT EXISTS` Returning `false` Not Necessarily an Error?

Suppose two concurrent Java processes try to register the same username `alice`. Both send:

~~~sql
INSERT INTO commerce.username_claims (
    tenant_id, username_canonical, owner_id, request_id
) VALUES (?, ?, ?, ?)
IF NOT EXISTS;
~~~

When executed as a valid **lightweight transaction (LWT)**, one request can receive an applied condition result while the other receives **`[applied] = false`**. A `false` result is a **structured business outcome**: the precondition required to mutate data **was not met at the moment Cassandra arbitrated it**. It is completely different from a network failure, a `WriteTimeoutException`, or a Java application mis-decoding data.

A common source of bugs is treating any result other than `true` as "Cassandra is down", "write definitely failed", or "just keep retrying the same command until it succeeds". That leads to futile retry loops, false HTTP 500s, LWT contention, and missed differentiation between **a retry of the same request** and **a genuine competing caller**.

This lesson belongs to the **Java and Cassandra** chapter in the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. The module explores Java applications accessing NoSQL storage models (document, key-value, wide-column, graph) with MongoDB, Redis, Cassandra, and Neo4j, covering drivers, reads/writes, indexing, consistency, transactions, scaling, and error handling. The direct topic of this lesson is **handling CQL `IF` results with the Java Driver and properly handling unapplied conditions**.

After this lesson, you will be able to:

1. Distinguish `INSERT ... IF NOT EXISTS`, `UPDATE ... IF ...`, `IF EXISTS`, and normal writes.
2. Understand `[applied] = true/false` and why **`false` is not synonymous with an exception, a duplicate request, or proof of a final stable record**.
3. Use `ResultSet.wasApplied()` in Cassandra Java Driver 4.x to drive handling branches.
4. Classify **new claim / retry of same request / conflict with another owner / stale version / unknown outcome**.
5. Select regular consistency and serial consistency for LWTs, understanding multi-DC and multi-partition limits.
6. Handle timeouts, retries, races, and post-unapplied-condition reads without violating invariants.
7. Write concurrency and fault-injection integration tests instead of merely mocking a `boolean`.

> **Principle:** `false` from a valid LWT response means **this conditional command was not applied**. If no response arrives due to timeout or connection loss, **never infer `false`**.

## 2. The Big Picture: Where Does the Condition Live?

### 2.1. Client-Side Read-Check-Write Does Not Provide Atomicity

Familiar anti-pattern:

~~~text
Worker A: SELECT username=alice  -> no row
Worker B: SELECT username=alice  -> no row
Worker A: INSERT owner=A         -> succeeds
Worker B: INSERT owner=B         -> succeeds/overwrites via upsert model
~~~

Normal Cassandra `INSERT` has **upsert** semantics by key and write metadata: it does not lock the row to guarantee "only the first process owns the name". Reading beforehand does not stop another writer from arriving between the two steps.

With `IF NOT EXISTS`:

~~~mermaid
sequenceDiagram
    participant A as Java worker A
    participant C as Cassandra (LWT)
    participant B as Java worker B
    A->>C: INSERT key=alice, owner=A IF NOT EXISTS
    B->>C: INSERT key=alice, owner=B IF NOT EXISTS
    Note over C: LWT arbitrates condition on the same key/scope
    C-->>A: [applied] = true (e.g., A wins)
    C-->>B: [applied] = false
    A->>A: New claim created
    B->>B: Read/reconcile owner and request
~~~

Who wins is not determined by which HTTP request arrived slightly earlier. Let Cassandra arbitrate within the **appropriate LWT scope**, and ensure callers handle the losing branch too.

### 2.2. When Are `IF` Conditions Used?

| CQL | Evaluated Condition | Common Business Goal |
|---|---|---|
| `INSERT ... IF NOT EXISTS` | Target record does not exist under the condition key | Claim username, deduplicate a business key |
| `UPDATE ... IF version = ?` | Current value matches expected version | Optimistic concurrency, preventing lost updates |
| `UPDATE ... IF status = ? AND version = ?` | Multiple preconditions hold together | Guarded state transition |
| `UPDATE ... IF EXISTS` | Corresponding record currently exists | Prevent `UPDATE` from creating an unintended new row |
| `DELETE ... IF EXISTS` | Record exists | Distinguish successful deletion from already absent |
| `DELETE ... IF owner_id = ?` | Record controlled by the expected owner | Conditional release instead of deleting someone else's claim |

Not every CQL form or table type supports every `IF`. Counter tables, multi-partition operations, and condition combinations carry specific constraints; design around your Cassandra version and true LWT semantics rather than inferring from standard SQL transactions.

### 2.3. Why Not Use LWT for Every Command?

Normal writes in Cassandra are optimized for distributed throughput. LWT must execute **additional coordination/consensus rounds** to arbitrate conditions. On a very hot key, contenders create contention, raising tail latency and retries.

Reserve `IF` for **invariants needing compare-and-set or claiming on a suitable key**. If you only write independent telemetry by event ID and accept primary-key upsert/idempotency, LWT may be unnecessary overhead. If multi-item inventory must commit together like an ACID transaction, a single-row LWT alone is insufficient.

## 3. Preparing a Data Model to Understand Conditional Results

### 3.1. Illustrative Keyspace and Table

The example uses a test Cassandra cluster with `NetworkTopologyStrategy`; datacenter names must match real topology.

~~~sql
CREATE KEYSPACE IF NOT EXISTS commerce
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 3
}
AND durable_writes = true;

CREATE TABLE IF NOT EXISTS commerce.username_claims (
    tenant_id uuid,
    username_canonical text,
    owner_id uuid,
    request_id uuid,
    created_at timestamp,
    version bigint,
    PRIMARY KEY ((tenant_id, username_canonical))
);
~~~

`(tenant_id, username_canonical)` is the **composite partition key**; every contender for the same name in a tenant must use the exact same username canonicalization and tenant. If two services use `Alice` and `alice` while business rules consider them identical, LWTs on two distinct keys **do not** protect uniqueness. Canonicalization must be a shared contract.

`owner_id` identifies the entity holding the name, `request_id` records the accepted claim creation request, and `version` supports subsequent conditional updates. Do not use email addresses, passwords, or access tokens directly as key components just for convenient lookup; evaluate privacy and logging separately.

### 3.2. A Claim Creation Request

~~~sql
INSERT INTO commerce.username_claims (
    tenant_id,
    username_canonical,
    owner_id,
    request_id,
    created_at,
    version
) VALUES (
    11111111-1111-4111-8111-111111111111,
    'alice',
    22222222-2222-4222-8222-222222222222,
    33333333-3333-4333-8333-333333333333,
    '2026-11-29T09:00:00Z',
    1
) IF NOT EXISTS;
~~~

If no row exists yet, the coordinator runs LWT to create the claim. CQL can return a result such as:

~~~text
 [applied]
-----------
      True
~~~

Sending another request with the same partition key after the row exists receives an unapplied result, such as:

~~~text
 [applied] | owner_id | request_id | version | ...
-----------+----------+------------+---------+----
     False | ...      | ...        | 1       | ...
~~~

**Format warning:** CQL tooling and different `IF` forms may return different current columns on the unapplied branch. The table above is illustrative, not a fixed result schema across all statements/versions. The most reliable way to tell whether the condition applied in the Java Driver is **`ResultSet.wasApplied()`**; if you need to classify owner/version, use inspectable data or a read with suitable consistency.

### 3.3. An Update Request with Expected Version

~~~sql
UPDATE commerce.username_claims
SET owner_id = ?,
    request_id = ?,
    version = ?
WHERE tenant_id = ?
  AND username_canonical = ?
IF version = ?;
~~~

For instance, the caller sends `expectedVersion=3`, `newVersion=4`. If the row currently has version 3 when LWT arbitrates, `[applied]=true` and the update applies. If another writer already moved it to version 4, `[applied]=false`, and this command does not overwrite it.

Never split this into:

~~~text
SELECT version=3
UPDATE ... version=4   (without IF)
~~~

because between the two operations, someone else can modify the same key. Only `IF version = ?` places the precondition inside the same arbitration primitive as the mutation.

## 4. Three States to Distinguish: Applied, Not Applied, Unknown

### 4.1. Branch 1: `[applied] = true`

When Java Driver receives a valid LWT result with `wasApplied() = true`:

- The precondition was accepted by Cassandra within the operation's scope.
- The mutation of **this IF command** was applied per Cassandra semantics and the operation's consistency level.
- The caller can advance to the next workflow step, while still accounting for effects outside Cassandra and transaction boundaries.

**Do not infer** that a MongoDB profile, Redis cache, Neo4j projection, or external event also committed. An LWT on `username_claims` does not create a cross-store transaction.

### 4.2. Branch 2: `[applied] = false`

When `wasApplied() = false`:

- The precondition **was not met** when the operation was arbitrated.
- The mutation attached to this conditional command **was not applied**.
- This is a valid response to a conditional request, not automatically an infrastructure error.

Still, **`false` does not tell the whole business cause**. For `IF NOT EXISTS`, it could be:

1. A **previous request from the same caller** already created the row, and the response was lost; the retry sees the existing row.
2. **Another caller** claimed the key: a genuine conflict.
3. A legacy record already exists under the current key/schema.
4. Two requests on the same key raced: the loser sees false while the owner might subsequently change state.

For `IF version = 3`, `false` could mean version is already 4, the row no longer exists, or data does not match the expected schema/state. Read/reconcile to decide the right handling path.

### 4.3. Branch 3: Errors/Timeouts and **Unknown** Outcomes

If the request hits `WriteTimeoutException`, loses the connection after sending, hits a driver timeout, or encounters another failure without proving the operation never executed, **the outcome must never be inferred as `false`**.

~~~mermaid
flowchart TD
    A["Java sends CQL IF ..."]
    B{"Received valid LWT response?"}
    C{"wasApplied()?"}
    D["APPLIED\nHandle success branch"]
    E["NOT_APPLIED\nReconcile state / conflict"]
    F["UNKNOWN / FAILURE\nTimeout, lost ACK, inconclusive error"]
    G["Lookup by key + requestId,\nreconcile / retry per policy"]
    A --> B
    B -->|"Yes"| C
    C -->|"true"| D
    C -->|"false"| E
    B -->|"No"| F --> G
~~~

For example, Cassandra accepted the claim yet the response to Java was dropped. If the service reports "username not claimed" or generates a new request ID to try another name, the system can end up inconsistent with reality.

### 4.4. Decision Table

| Received Result | What Can Be Concluded | What **Must Not** Be Concluded Immediately | Typical Action |
|---|---|---|---|
| `wasApplied() == true` | Conditional LWT applied | Entire workflow / other stores also committed | Record success and proceed safely with follow-up steps |
| `wasApplied() == false` | Condition unmet; this IF mutation did not apply | Definitely another contender / just retry | Read owner/version, compare request ID, classify conflict or idempotent replay |
| `WriteTimeoutException` | Insufficient acknowledgments within deadline | "No mutation happened" | Unknown outcome; reconcile then retry if safe |
| `UnavailableException` | Not enough replicas for execution requirements | Safe to convert any outage into `false` | Classify unavailable, inspect topology, do not silently downgrade CL |
| Decoder/type/schema error | Unable to decode/interpret data | LWT rejected by `IF` condition | Fix data contract; do not retry CAS infinitely |
| `NoNodeAvailable`/connection loss | Unable to reach suitable node | Row is definitely absent | Monitor incident and deadline; return proper error |

Exact exception names depend on the Java Driver version. The primary handler must preserve the distinction between **a valid CAS outcome** and **an error with unknown effect**.

## 5. Java Driver 4.x: Reading `ResultSet.wasApplied()` Properly

### 5.1. Preparing a Shared Session

The following examples use **Apache Cassandra Java Driver 4.x**, `com.datastax.oss.driver.api.*` packages, and Java 17. Every application should create one shared `CqlSession` per lifecycle and close it at shutdown, rather than re-initializing per HTTP request.

~~~java
import com.datastax.oss.driver.api.core.CqlSession;

public final class CassandraSessionFactory {
    public static CqlSession open() {
        // Example assumes application config provides contact points,
        // credentials, and TLS matching the deployment.
        return CqlSession.builder()
                .withLocalDatacenter("dc1")
                .build();
    }
}
~~~

The name `dc1` must match real topology; never copy it blindly to production. In multi-DC setups, coordinator/locality selection and CL policies are part of the consistency contract.

### 5.2. Prepared Statement for `INSERT ... IF NOT EXISTS`

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public final class UsernameClaimRepository {
    private final CqlSession session;
    private final PreparedStatement insertIfAbsent;

    public UsernameClaimRepository(CqlSession session) {
        this.session = Objects.requireNonNull(session);
        this.insertIfAbsent = session.prepare(
                "INSERT INTO commerce.username_claims " +
                "(tenant_id, username_canonical, owner_id, " +
                "request_id, created_at, version) " +
                "VALUES (?, ?, ?, ?, ?, ?) IF NOT EXISTS");
    }

    public boolean tryCreate(
            UUID authenticatedTenantId,
            String canonicalUsername,
            UUID ownerId,
            UUID stableRequestId
    ) {
        Objects.requireNonNull(authenticatedTenantId);
        Objects.requireNonNull(canonicalUsername);
        Objects.requireNonNull(ownerId);
        Objects.requireNonNull(stableRequestId);
        if (canonicalUsername.isBlank()
                || canonicalUsername.length() > 80) {
            throw new IllegalArgumentException("invalid username");
        }

        var statement = insertIfAbsent.bind(
                authenticatedTenantId,
                canonicalUsername,
                ownerId,
                stableRequestId,
                Instant.now(),
                1L
        ).setConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_QUORUM)
         .setSerialConsistencyLevel(
                DefaultConsistencyLevel.SERIAL);

        ResultSet result = session.execute(statement);
        // Use only with conditional/LWT CQL statements.
        return result.wasApplied();
    }
}
~~~

**Meaning of this snippet:** `tryCreate(...)` indicates whether **this IF command applied**, not "the username currently belongs to the caller", nor "the whole account creation succeeded". Callers must interpret `false` via business rules and avoid swallowing exceptions.

In this code, `Instant.now()` is generated on method invocation. If retries require comparing immutable bytes/payloads, generate timestamps and request data **once** at the request boundary rather than regenerating on each attempt. Configure the driver not to auto-replay unsafe operations; idempotency policies must be decided from real semantics.

### 5.3. Why Use `wasApplied()` Instead of Guessing from Rows?

Conditional CQL results contain the special `[applied]` info. While inspectable in CQL tools, in the Java Driver API `ResultSet.wasApplied()` is the convenient way to check LWT results.

~~~java
ResultSet result = session.execute(statement);
if (result.wasApplied()) {
    // Condition met; mutation was applied.
} else {
    // Condition unmet; this mutation was not applied.
}
~~~

Do not confuse:

- `result.one() == null`: not the criterion for whether an LWT applied.
- `result.iterator().hasNext()`: the presence of a result row does not state `[applied]`.
- `result.wasApplied() == false`: **does not** mean "the system returned an error".
- `execute(...)` throwing an exception: there is no valid `ResultSet` from which to read `wasApplied()`.

For statements **without `IF`**, do not build business logic on `wasApplied()`. Use the API/semantics suited to that operation type to evaluate outcomes.

### 5.4. Never Let Clients Arbitrarily Control Serial Consistency

`setConsistencyLevel(LOCAL_QUORUM)` sets regular consistency; `setSerialConsistencyLevel(SERIAL)` selects the LWT serial phase. In multi-DC systems, `SERIAL` and `LOCAL_SERIAL` have different scopes; select them per **uniqueness/consistency requirements**, never from a client query parameter.

A service should not let callers choose `SERIAL` or `LOCAL_SERIAL` if doing so alters the arbitration boundary of the same business key.

## 6. Classifying IF Outcomes by Business Semantics

### 6.1. Four States Beyond Boolean

In a username registration API, returning only `boolean` is insufficient. You must distinguish:

| Business Outcome | Interpretation | Possible HTTP/API Mapping |
|---|---|---|
| `CREATED` | LWT created a new claim for the request | `201 Created` or matching response |
| `REPLAY_SAME_REQUEST` | Existing claim belongs to the same authenticated request; return matching outcome | Original response or idempotent result |
| `CONFLICT_DIFFERENT_OWNER` | Key already claimed by another party | `409 Conflict` |
| `UNRESOLVED` | Insufficient evidence to classify after condition was unapplied | `409`/`503` per contract; never return `201` |
| `UNKNOWN_AFTER_TIMEOUT` | Unclear whether CAS committed | `503`/`202` or pending state + reconciliation |

These are **application-defined outcome names**, not official Cassandra enums or mandatory HTTP codes. Choose endpoint mappings based on idempotency contracts, SLAs, and security.

### 6.2. A `false` Can Still Be a Successful Business Retry

Example:

~~~text
Request ID: R-19
Tenant: TENANT-A
Username canonical: alice
Owner: U-19

Attempt 1:
  INSERT IF NOT EXISTS -> [applied]=true
  HTTP response dropped.

Attempt 2 (same request R-19):
  INSERT IF NOT EXISTS -> [applied]=false
  Read current claim: owner=U-19, request=R-19.

This can be a replay of the successful creation.
Do not report "username already taken by someone else".
~~~

To conclude it is a safe replay, ensure request IDs are **stably generated**, identity/permissions match, payload fingerprint has not changed, and the initial outcome was sufficiently recorded. Matching an arbitrary client-chosen request ID without checking tenant/owner/fingerprint can be abused.

### 6.3. A `false` Can Also Be a Genuine Conflict

~~~text
Request A:
  tenant=TENANT-A, key=alice, owner=U-19, requestId=R-19
  [applied]=true

Request B:
  tenant=TENANT-A, key=alice, owner=U-20, requestId=R-20
  [applied]=false

Current claim belongs to U-19, not U-20.
=> CONFLICT, do not retry infinitely.
~~~

If the business key is a username, **different owner** is usually a conflict. If the business key is a leased slot, rules may permit waiting/releasing/reclaiming once the lease expires. Model that explicitly via owner/version/expiry conditions rather than inspecting `false` alone.

### 6.4. Why Reading After `false` Is Not Guaranteed to Be a Fixed Snapshot

After `IF` returns `false`, the application can `SELECT` the same key to classify:

~~~text
t1: Worker B gets [applied]=false because owner=A.
t2: Worker A updates/deletes the claim.
t3: Worker B SELECTs and sees owner=C or no row.
~~~

The `SELECT` reflects an observation **after** the LWT, not necessarily an exact snapshot of the instant `IF` failed. If ownership can mutate concurrently, do not use the subsequent read to prove a historical invariant the system did not record.

To reduce ambiguity:

- Keep claims **immutable** during key tenure and modify only via versioned/fenced workflows.
- Record verified request IDs and fingerprints for idempotency checks.
- Inspect columns returned in the LWT response where available and verified by driver/schema, while still remembering they are **point-in-time observations**.
- If current state mismatches or is in flux, return `UNRESOLVED` and run a bounded re-read/reconciliation flow.

Never spin an unbounded `SELECT` loop inside an HTTP request just trying to turn `false` into `true`.

## 7. Java: Returning Typed Outcomes Instead of Just `boolean`

### 7.1. Defining Business Results

A username registration service can expose internal statuses:

~~~java
import java.util.UUID;

public enum ClaimKind {
    CREATED,
    REPLAY_SAME_REQUEST,
    CONFLICT_DIFFERENT_OWNER,
    UNRESOLVED
}

public record ClaimDecision(
        ClaimKind kind,
        UUID observedOwnerId
) {}
~~~

`observedOwnerId` can be `null` when no reliable state was observed. Never expose another tenant's owner ID in HTTP responses blindly: that data may be sensitive. These names are **application outcomes**, not Cassandra enums.

### 7.2. Repository Classifying After `wasApplied=false`

The code below assumes usernames are normalized, request IDs remain invariant across retries, and claims cannot arbitrarily transfer owners. Production systems may add a full-request fingerprint.

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public final class ClaimService {
    private final CqlSession session;
    private final PreparedStatement insert;
    private final PreparedStatement lookup;

    public ClaimService(CqlSession session) {
        this.session = Objects.requireNonNull(session);
        this.insert = session.prepare(
                "INSERT INTO commerce.username_claims " +
                "(tenant_id, username_canonical, owner_id, " +
                "request_id, created_at, version) " +
                "VALUES (?, ?, ?, ?, ?, ?) IF NOT EXISTS");
        this.lookup = session.prepare(
                "SELECT owner_id, request_id, version " +
                "FROM commerce.username_claims " +
                "WHERE tenant_id = ? AND username_canonical = ?");
    }

    public ClaimDecision claim(
            UUID authenticatedTenantId,
            String canonicalUsername,
            UUID requestedOwnerId,
            UUID stableRequestId,
            Instant originalCreatedAt
    ) {
        Objects.requireNonNull(authenticatedTenantId);
        Objects.requireNonNull(canonicalUsername);
        Objects.requireNonNull(requestedOwnerId);
        Objects.requireNonNull(stableRequestId);
        Objects.requireNonNull(originalCreatedAt);
        if (canonicalUsername.isBlank()
                || canonicalUsername.length() > 80) {
            throw new IllegalArgumentException("invalid username");
        }

        var statement = insert.bind(
                authenticatedTenantId,
                canonicalUsername,
                requestedOwnerId,
                stableRequestId,
                originalCreatedAt,
                1L)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .setSerialConsistencyLevel(DefaultConsistencyLevel.SERIAL);

        ResultSet result = session.execute(statement);
        if (result.wasApplied()) {
            return new ClaimDecision(ClaimKind.CREATED, requestedOwnerId);
        }

        // [applied]=false is a valid outcome that needs reconciliation.
        var query = lookup.bind(
                authenticatedTenantId, canonicalUsername)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);
        Row current = session.execute(query).one();
        if (current == null) {
            // Row may have changed or been deleted after the IF.
            return new ClaimDecision(ClaimKind.UNRESOLVED, null);
        }

        UUID owner = current.getUuid("owner_id");
        UUID request = current.getUuid("request_id");
        if (requestedOwnerId.equals(owner)
                && stableRequestId.equals(request)) {
            return new ClaimDecision(
                    ClaimKind.REPLAY_SAME_REQUEST, owner);
        }
        return new ClaimDecision(
                ClaimKind.CONFLICT_DIFFERENT_OWNER, owner);
    }
}
~~~

**Exact scope of this example:**

- The method returns `CREATED` **only** if the IF command returns `applied=true`; if `execute` throws an exception, it never pretends `false`.
- After `applied=false`, it reads the current row at `LOCAL_QUORUM` and compares both IDs. This is an observation **after** the CAS, not a fixed snapshot of the instant the condition failed.
- Matching `owner_id` and `request_id` is replay proof **only when** the request ID is tenant-verified and never reused for different payloads. Production should store/check a request fingerprint.
- `CONFLICT_DIFFERENT_OWNER` is a shorthand name; this code also routes same-owner-different-request-ID cases into it. If business rules distinguish them, add `CONFLICT_DIFFERENT_REQUEST`.
- If rows can continuously transfer owners, use version/fencing or return `UNRESOLVED` when observations are inconclusive.
- Do not infer that `SERIAL` for the CAS phase plus `LOCAL_QUORUM` for regular writes/reads guarantees instantaneous read-your-writes across **every** DC and topology.

### 7.3. What If the Follow-Up `SELECT` Fails?

If the classification read hits `ReadTimeoutException`, never return `CONFLICT` or `NOT_FOUND`. Return an indeterminate/pending status, retry the read within the deadline budget, or reconcile by key and request ID. For requests with financial or authorization impact, never convert a read error into a false business decision.

## 8. `UPDATE ... IF version = ?`: Optimistic Concurrency

### 8.1. Single-Entity State Model

~~~sql
CREATE TABLE commerce.order_state_by_id (
    tenant_id uuid,
    order_id uuid,
    status text,
    version bigint,
    last_request_id uuid,
    updated_at timestamp,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

This is a simple row illustrating **aggregate state**. Do not use this table in place of an accounting/payment ledger without dedicated guarantees.

~~~sql
UPDATE commerce.order_state_by_id
SET status = ?,
    version = ?,
    last_request_id = ?,
    updated_at = ?
WHERE tenant_id = ? AND order_id = ?
IF status = ? AND version = ?;
~~~

With `expectedStatus=PENDING`, `expectedVersion=7`, and `newVersion=8`, the command applies only if both conditions match at arbitration time. Two workers both trying to advance version 7 will not both succeed on that key within the chosen LWT scope.

### 8.2. Java: Explicitly Returning `CHANGED` or `PRECONDITION_FAILED`

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public final class OrderStateCasRepository {
    public enum ChangeResult {
        CHANGED,
        PRECONDITION_FAILED
    }

    private final CqlSession session;
    private final PreparedStatement transition;

    public OrderStateCasRepository(CqlSession session) {
        this.session = Objects.requireNonNull(session);
        this.transition = session.prepare(
                "UPDATE commerce.order_state_by_id " +
                "SET status = ?, version = ?, " +
                "last_request_id = ?, updated_at = ? " +
                "WHERE tenant_id = ? AND order_id = ? " +
                "IF status = ? AND version = ?");
    }

    public ChangeResult change(
            UUID authenticatedTenantId,
            UUID orderId,
            String expectedStatus,
            long expectedVersion,
            String newStatus,
            UUID stableRequestId,
            Instant occurredAt
    ) {
        Objects.requireNonNull(authenticatedTenantId);
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(stableRequestId);
        Objects.requireNonNull(occurredAt);
        if (expectedVersion < 1
                || !Objects.equals(expectedStatus, "PENDING")
                || !Objects.equals(newStatus, "PAID")) {
            throw new IllegalArgumentException(
                    "invalid expected state/transition");
        }
        long nextVersion = Math.addExact(expectedVersion, 1L);

        var stmt = transition.bind(
                newStatus, nextVersion, stableRequestId, occurredAt,
                authenticatedTenantId, orderId,
                expectedStatus, expectedVersion)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .setSerialConsistencyLevel(DefaultConsistencyLevel.SERIAL);

        boolean applied = session.execute(stmt).wasApplied();
        return applied
                ? ChangeResult.CHANGED
                : ChangeResult.PRECONDITION_FAILED;
    }
}
~~~

- `expectedVersion` is the version the caller believes it is modifying; `Math.addExact` prevents overflow when incrementing.
- `status` in `IF` guards the state transition; `version` prevents overwrites when revisions advance.
- `PRECONDITION_FAILED` reflects the **combined condition**, which could mean a different version, a different status, **or a missing row**.
- The method does not catch timeouts, so it never disguises a timeout as a failed precondition.
- Callers must still verify tenant/owner authorization, payment confirmation, and valid payloads before hitting persistence.

### 8.3. Three Different Reasons Yielding the Same `false`

~~~text
A) Row has status=PAID, version=8;
   expected PENDING/version=7 -> false.

B) Row has status=CANCELLED, version=7;
   expected PENDING/version=7 -> false.

C) Row does not exist;
   expected PENDING/version=7 -> false.
~~~

You cannot assume `false` is always `409 Version Conflict`. If the API must distinguish `NOT_FOUND`, `VERSION_CONFLICT`, and `ILLEGAL_STATE`, perform a controlled read, compare both state and version, and account for races between CAS and the read.

**Business version is not a cluster-wide timestamp.** Version 8 of order A and version 8 of order B carry no concurrency or ordering relationship; never use row versions to paginate all orders over time.

## 9. `IF EXISTS` and Delete Operations

### 9.1. `UPDATE ... IF EXISTS`

~~~sql
UPDATE commerce.order_state_by_id
SET status = 'CANCELLED'
WHERE tenant_id = ?
  AND order_id = ?
IF EXISTS;
~~~

A normal `UPDATE` can write into a key with no prior row. `IF EXISTS` prevents creating state from a non-existent record. However, it **does not check authorization**, **does not block lost updates**, and **does not enforce state transitions**: two workers can both see the row exists and update sequentially.

For invariants needing versioning, use `IF status = ? AND version = ?` instead of just `IF EXISTS`.

### 9.2. `DELETE ... IF EXISTS` Differs from `DELETE ... IF owner_id = ?`

~~~sql
DELETE FROM commerce.username_claims
WHERE tenant_id = ?
  AND username_canonical = ?
IF EXISTS;
~~~

The first delete may return `true`, and a repeated request may return `false`. If the contract is **ensure the claim no longer exists**, the second call can be treated as idempotent success toward the target state rather than an HTTP error.

However, to let only the owner release a claim:

~~~sql
DELETE FROM commerce.username_claims
WHERE tenant_id = ?
  AND username_canonical = ?
IF owner_id = ?;
~~~

The owner value must come from the authentication/authorization context. If a claim can be re-issued while a slow client runs delete, add a version or fencing token to the condition so an old owner cannot delete new ownership.

### 9.3. TTLs, Tombstones, and Very Late Replays

Deletions/TTLs in Cassandra involve tombstones and repair rules. Data currently absent from `SELECT` does not prove it never existed.

~~~text
Request R-19: IF NOT EXISTS -> true
Ledger key expires via TTL after N days
Request R-19 replayed after N+1 days
IF NOT EXISTS -> true again
~~~

If a replay can trigger financial or permission side effects, retention must exceed the protected duplicate window, or another long-lived invariant must guard it. An LWT checks only **current state** within the key's scope; it does not remember past requests once a row expires via TTL.

Do not apply ordinary LWT patterns to counter tables without checking CQL limits; counter updates have distinct semantics and retry behavior.

## 10. Timeouts, Retries, and Unknown Outcomes

### 10.1. An LWT Can Commit While the Client Misses the ACK

~~~mermaid
sequenceDiagram
    participant A as Java service
    participant C as Cassandra coordinator
    participant P as LWT participants
    A->>C: INSERT key=alice IF NOT EXISTS
    C->>P: Condition arbitration protocol
    P-->>C: CAS applied
    C--xA: Response dropped on network
    A->>A: No ResultSet -> UNKNOWN
    A->>C: Read by key/requestId to reconcile
    C-->>A: Current state
~~~

If the request reached the server, a timeout does not mean "no replica wrote data". An `IF` retry on the same key often receives `false` after the first attempt already succeeded — the second outcome does not negate the first.

### 10.2. Service-Layer Error Classification

| Error / Class | Principle |
|---|---|
| `WriteTimeoutException` | Insufficient acknowledgments within deadline; outcome may be unknown |
| `WriteFailureException` | Some replicas reported errors; do not assume all mutations rolled back |
| `DriverTimeoutException` | Driver timed out; check whether request could have been sent and reconcile |
| `UnavailableException` | Insufficient replicas for CL; report unavailable and check topology |
| `AllNodesFailedException` | Driver could not succeed across eligible nodes; inspect connection causes |
| `ReadTimeoutException` | Reconciliation read failed; does not mean row is absent |
| CQL validation/type error | Bad statement/schema/value; never retry infinitely |

Exact exception names and behavior vary by Driver version. Never write `catch (RuntimeException) { return false; }` or `catch (...) { return CONFLICT; }`, as both erase the distinction between valid `false` and unknown outcomes.

### 10.3. Workflow After an Unknown Outcome

~~~text
execute IF:
  if wasApplied=true received:
      APPLIED -> handle success branch
  if wasApplied=false received:
      READ by key + requestId + owner/fingerprint
      if matches original request -> REPLAY_SAME_REQUEST
      if proven belongs to another request/owner -> CONFLICT
      if insufficient evidence -> UNRESOLVED
  if timeout/unknown error:
      do not mint a new requestId
      do not assert mutation did not happen
      read ledger and state at authoritative source
      bounded retry only if contract allows
      if still unclear -> UNKNOWN/PENDING/temporary error
~~~

**Finding no row immediately** does not prove an in-flight request will not apply shortly afterward, especially under races, failovers, or weak consistency. For strict invariants, rely on a strong protocol and idempotency ledger rather than a single lookup before concluding.

### 10.4. Retrying IF Safely in State May Still Yield a Different Response

~~~text
Attempt 1: applied=true, response dropped.
Attempt 2: applied=false because Attempt 1's row now exists.
~~~

With the same primary key and stable payload, resending `INSERT ... IF NOT EXISTS` may avoid creating an extra row, **yet the boolean response flips**. API-level idempotency must return the business outcome of the first execution, not raw booleans of the last attempt.

For `UPDATE IF version=7`, a retry after initial success sees `false` because version is now 8. Read `last_request_id` and state to separate replay from another winner. Never automatically bump `expectedVersion` to 8 to "retry until it succeeds": doing so overwrites someone else's changes.

### 10.5. Driver Retry Policy and Speculative Execution

Never set `setIdempotent(true)` on every statement just to increase retries or speculative executions. For counters, attempt-varying TTLs, writes with external side effects, or changing payloads/request IDs, replaying can corrupt business state.

Even when `IF NOT EXISTS` uses a fixed payload so state invariants stay intact, callers still face `true` on the first run and `false` on replays. Enforce **overall deadlines**, exponential backoff with jitter, and sensible retry caps; LWT on hot keys escalates contention rapidly under unbounded retries.

## 11. Choosing Regular Consistency and Serial Consistency for LWT

### 11.1. Two Consistency Levels in One Conditional Operation

Cassandra LWT involves two consistency choices:

1. **Regular consistency level:** for the read/write portion of the mutation, e.g., `LOCAL_QUORUM` or `QUORUM` per deployment.
2. **Serial consistency level:** for the condition arbitration protocol, typically `SERIAL` or `LOCAL_SERIAL` within supported scope.

Java Driver exposes both choices explicitly:

~~~java
var statement = prepared.bind(tenantId, businessKey, ownerId)
        .setConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_QUORUM)
        .setSerialConsistencyLevel(
                DefaultConsistencyLevel.SERIAL);
~~~

The snippet only illustrates configuration on an existing `BoundStatement`; bind variable counts must match actual CQL. **Never** interpret `SERIAL` as replacing `LOCAL_QUORUM` or automatically turning normal writes into LWTs. Conditional arbitration requires a matching conditional CQL statement.

### 11.2. `SERIAL` vs. `LOCAL_SERIAL` in Multi-DC

With a two-DC cluster:

~~~text
DC1: RF=3     DC2: RF=3
Client A in DC1 wants to claim username "alice".
Client B in DC2 also wants to claim username "alice".
~~~

If both rely only on independent **local** DC serial scopes, do not claim instantaneous global uniqueness. For globally unique business keys, choose a shared arbitration mechanism (e.g., appropriate serial consistency, owner-DC routing, or a dedicated global authoritative source) and test it under contention.

`LOCAL_SERIAL` helps when contracts are scoped to the local DC and WAN latency matters, carrying clear trade-offs. Conversely, broader-scope `SERIAL` adds latency and sensitivity to network/DC outages. Evaluate alongside RF, topology, and quorums rather than flipping an enum blindly.

### 11.3. Why Use `LOCAL_QUORUM` for `SELECT` After `false`?

In the `ClaimService` example, a `LOCAL_QUORUM` read avoids some stale reads compared to `LOCAL_ONE` when writes use matching local acknowledgment levels. Still:

- A read after CAS is not an atomic snapshot of the CAS.
- Concurrent writes/deletes can change the current value.
- If the prior request arbitrated across DCs while local replicas lag, CL/routing choices still need verification.
- To read the serial state of an in-progress LWT, Cassandra versions may offer serial reads; simply reading more replicas is not universally equivalent across protocols.

Pick CL by **contract**, never using a single local read to prove no other owner exists across the whole cluster.

### 11.4. LWT Does Not Equal a General SQL Transaction

An LWT on key `(tenant, username)` protects that claim within Cassandra's supported scope. It **does not** create an automatic transaction covering:

~~~text
1. INSERT username_claims IF NOT EXISTS
2. INSERT users_by_id
3. UPDATE email_lookup
4. SET Redis cache
5. Send verification email
~~~

If step 1 succeeds and the process dies before step 2, the claim exists while the profile does not. No single `wasApplied() = true` confirms all five steps. You need stateful workflows, idempotency, and outbox/compensation/reconciliation to complete or safely roll back.

## 12. Key Design, Fingerprints, and Idempotency Ledgers

### 12.1. LWT Protects Only the Chosen Key

Example:

~~~sql
PRIMARY KEY ((tenant_id, username_canonical))
~~~

Only two contenders using the **same tenant and same canonicalized username** contend on one key. If the application wants globally unique emails across all tenants while the primary key includes `tenant_id`, `IF NOT EXISTS` does not enforce cross-tenant uniqueness.

Do not expect secondary indexes or a `SELECT` on a non-primary-key field to enforce uniqueness. Cassandra is query/key-driven; claiming a unique business key requires **one dedicated record representing that key** and arbitrating through it.

### 12.2. Distinguishing Business Key from Request Key

| Key | Role | Example |
|---|---|---|
| **Business key** | Which entity may have only one owner? | `(tenantId, usernameCanonical)` |
| **Request ID** | Identifies a retryable request | `R-19` |
| **Fingerprint** | Ensures the same request ID is not reused with a new payload | Hash of tenant, operation, owner, username, critical parameters |
| **Version/fencing** | Detects state changed since last read | `version=8` |
| **Workflow state** | Tracks requests that claimed a key and are finishing downstream steps | `CLAIMED / PROFILE_CREATED / COMPLETED` |

Using `request_id` as the **sole partition key** of an idempotency table without claiming the username lets two distinct request IDs both claim the same username. Conversely, claiming by username protects uniqueness without automatically replaying the response of a multi-step HTTP request.

### 12.3. Request Ledger Pattern with Fingerprint

A request ledger table might look like:

~~~sql
CREATE TABLE commerce.operation_requests (
    tenant_id uuid,
    request_id uuid,
    operation text,
    fingerprint text,
    state text,
    result_ref uuid,
    updated_at timestamp,
    version bigint,
    PRIMARY KEY ((tenant_id, request_id))
);
~~~

A request can be claimed with `INSERT ... IF NOT EXISTS`, then advanced via `UPDATE ... IF version = ?`. Yet if the real operation modifies **another partition** (such as a username claim or order state), the two records **do not commit atomically together**.

To build reliable workflows, bridge the gap:

~~~text
Claim request ledger succeeds
  ↓ worker crashes
Business effect has not run

Or:

Business effect commits
  ↓ worker crashes
Ledger not yet transitioned to COMPLETED
~~~

You need a recoverable state machine, steps safe to replay, an owner/fencing token, and a reconciliation job. Co-locating ledger and effect inside a single supported atomic scope works when the data model allows; never assume Cassandra handles multi-partition transactions like SQL.

### 12.4. Fingerprints Must Have a Stable Contract

Do not hash raw JSON request bytes without accounting for field ordering, floats, timezones, Unicode normalization, or server-generated values. For example, two JSON objects:

~~~json
{"username":"alice","ownerId":"U-19"}
~~~

~~~json
{"ownerId":"U-19","username":"alice"}
~~~

represent the same business request despite differing bytes. When fingerprints detect "same request ID with altered payload", define canonical encoding or hash over **normalized business fields**. Never log access tokens, passwords, or sensitive data while comparing fingerprints.

If client-supplied request IDs are trusted too broadly, a caller could probe someone else's ID to infer outcomes. Always scope by tenant, authenticated principal, and operation per contract.

## 13. Handling `false` in UI/APIs and Other Datastores

### 13.1. Mapping Outcomes to Reasonable HTTP Responses

| Outcome | Typical HTTP Status | Recommended Response Content |
|---|---|---|
| New claim succeeded | `201 Created` | Business identifier, version, request ID |
| Retry of already-completed request | Equivalent prior response, or `200/201` per contract | Previous result; no duplicate resource created |
| Key belongs to another request | `409 Conflict` | Business error code; do not leak sensitive owner details |
| Stale expected version | `409 Conflict` or `412 Precondition Failed` | Publishable current version and reload hint |
| Row no longer exists | `404 Not Found` if caller is authorized to know | Do not conflate with backend unavailable |
| Timeout/unknown outcome | `503`, `202 Pending`, or workflow status per contract | Correlation/request ID for retry/status check |

There is no single mandatory HTTP status for `wasApplied=false`. `IF NOT EXISTS` used for idempotency can return business success after classifying a replay; `UPDATE IF version` usually signals a precondition conflict. **API semantics** dictate the response.

### 13.2. Redis Cache Is Not the Arbiter of `IF`

If Cassandra's `username_claims` is the authoritative source, Redis can cache "username is taken". Yet a Redis cache miss or stale hit **is not enough** to decide a name is claimable; Cassandra LWT or an equivalent authoritative mechanism must arbitrate.

~~~mermaid
flowchart LR
    API["Java registration API"]
    C["Cassandra username_claims\nLWT IF NOT EXISTS"]
    R["Redis availability hint/cache"]
    M["MongoDB user profile"]
    N["Neo4j social graph"]
    API -->|"Authoritative claim"| C
    API -.->|"Best-effort hint"| R
    C -.->|"Reconcile workflow"| M
    M -.->|"Event/outbox"| N
~~~

If Cassandra already claimed the key while Redis still reports "available", Cassandra decides. If Cassandra times out, Redis cannot prove the CAS failed to commit.

### 13.3. Never Trigger External Side Effects Before Determining Outcome

Wrong:

~~~text
Send email "Username claimed!"
Then INSERT IF NOT EXISTS
Receive false -> wrong email sent, potential information leak.
~~~

Sound workflow direction:

~~~text
Arbitrate conditional claim
  -> If valid APPLIED/REPLAY, record pending-processing state
  -> Idempotent worker executes side effects
  -> Reconcile on timeout/partial failure
~~~

To ensure emails/events are neither lost nor duplicated unintentionally, use an outbox/ledger and consumer idempotency rather than checking `wasApplied=true` and firing messages with "fire-and-forget".

## 14. Performance, Contention, and Operational Limits

### 14.1. LWT Arbitration Carries a Cost

Compared to normal writes, LWT requires extra coordination among replicas. A hot key with thousands of contenders per second produces many `false` outcomes, contention, timeouts, or queued requests. Never design a single LWT-backed `global_counter`/`global_lock` for all orders if ownership can be partitioned by business key.

When capacity planning, measure separately:

- p50/p95/p99 of `IF NOT EXISTS` and `UPDATE IF` operations.
- Rates of `applied=true` and `applied=false` by **business cause**.
- LWT contention, timeouts, failed coordination, and retries.
- Hot keys/partitions, partition sizes, and disk/compaction pressure.
- Replica/DC health and the regular/serial CL in use.
- Duration of post-`false` classification `SELECT`s and rate of `UNRESOLVED` outcomes.
- Workflows stuck in `CLAIMED` and requests unresolved after timeouts.

Never place raw usernames, emails, request IDs, or sensitive data into high-cardinality metric labels. Stick to operation type, outcome kind, region/DC, and normalized error codes.

### 14.2. High `false` Rate Is Not Always an Outage

On a popular username registration endpoint, a high `false` rate may simply reflect many users requesting already-taken names. That differs sharply from `false` spiking due to consumers sending duplicate requests or a bug causing contention.

To diagnose clearly, separate:

~~~text
cas_not_applied_total{kind="expected_business_conflict"}
cas_not_applied_total{kind="replay"}
cas_not_applied_total{kind="version_conflict"}
cas_not_applied_total{kind="unresolved"}
cas_unknown_total{reason="write_timeout"}
~~~

Metric names are illustrative. Keep cardinality bounded and avoid logging full owner details on `false`.

### 14.3. Backoff and Fairness

Two workers competing for a lease can retry rapidly, heating up the cluster and starving the winner. Practices:

1. Cap maximum attempts per request.
2. Apply randomized backoff/jitter when conflicts are **retryable** per contract.
3. Stop immediately on definite business conflicts (username already owned by someone else).
4. Keep request ID and fingerprint constant across retries.
5. Enforce end-to-end deadlines and cancellation; avoid abandoning an in-flight LWT only to spawn a fresh request immediately.

**Never retry `IF NOT EXISTS` until `true`** when keys live permanently. An unapplied condition is a normal state to handle, not a default transient exception.

## 15. Testing `IF` Under Real Contention, Not Just Mocking Booleans

### 15.1. Generate Isolated Test Datasets per Key

Each test should use a distinct tenant UUID and business key so prior tests never trigger false negatives. Integration environments need enough replicas/RF for the chosen regular and serial CLs; a single-node RF1 Cassandra verifies syntax yet **cannot prove multi-replica/quorum behavior**.

Key scenarios:

| Scenario | Setup | Verification Needed |
|---|---|---|
| Insert new key | One `INSERT IF NOT EXISTS` | `wasApplied=true`, read back owner/request ID |
| Insert existing key | Send `INSERT IF NOT EXISTS` with different owner | `wasApplied=false`, owner not overwritten |
| Retry same request | Resend same key, request ID, and payload | Second LWT may return false; API returns replay per ledger |
| Same request ID, different payload | Same ID, changed owner/fingerprint | Classified as reuse/conflict, not replay |
| Two concurrent contenders | Two threads claim same business key | At most one winner within LWT key/scope |
| Distinct keys | Two threads claim different usernames | Neither fails due to the other's condition |
| CAS matching version | Row version 7, expected 7 | `applied=true`, state and version advance accurately |
| CAS stale version | Row version 8, expected 7 | `applied=false`, version 8 untouched |
| CAS wrong status | Row CANCELLED/version 7, expect PENDING/7 | `applied=false`, illegal transition blocked |
| CAS missing row | No row, expect version 7 | `applied=false`, no unintended upsert |
| Repeated `DELETE IF EXISTS` | Delete twice | May return true then false; target state remains absent |
| `DELETE IF owner` mismatch | Current owner differs from input | `applied=false`, claim preserved |
| Write commits yet ACK drops | Fault injection on response | Outcome unknown; no new request ID generated |
| Post-`false` `SELECT` slow/fails | Fault injection read timeout | Does not report false as "definitely another owner" |
| Key deleted between CAS and read | Third actor deletes/changes row | `UNRESOLVED` classification handled properly |
| TTL expires before late retry | Replay past retention window | Ledger limits acknowledged; no promise of infinite dedupe |
| Two DCs | Contenders in DC1 and DC2 | Verify actual serial scope / global uniqueness |
| Stale Redis cache | Redis reports available while Cassandra already claimed | Cassandra remains arbiter |

### 15.2. JUnit 5 Example: Two Contenders on the Same Key

The test below illustrates an **integration test**, not a mocked driver. It assumes the session connects to a Cassandra test cluster, `commerce.username_claims` exists, and JUnit 5 is configured.

~~~java
import org.junit.jupiter.api.Test;

import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

public class UsernameClaimConcurrencyIT {
    // Assumes repository shares an initialized test CqlSession,
    // with tryCreate(tenant, username, owner, request).
    private final UsernameClaimRepository repository =
            CassandraTestFixtures.claimRepository();

    @Test
    void exactlyOneClaimIsAppliedForSameKey() throws Exception {
        UUID tenant = UUID.randomUUID();
        String username = "test-" + UUID.randomUUID();
        UUID ownerA = UUID.randomUUID();
        UUID ownerB = UUID.randomUUID();
        UUID requestA = UUID.randomUUID();
        UUID requestB = UUID.randomUUID();

        var pool = Executors.newFixedThreadPool(2);
        var start = new CountDownLatch(1);

        try {
            Future<Boolean> first = pool.submit(() -> {
                start.await();
                return repository.tryCreate(
                        tenant, username, ownerA, requestA);
            });
            Future<Boolean> second = pool.submit(() -> {
                start.await();
                return repository.tryCreate(
                        tenant, username, ownerB, requestB);
            });

            start.countDown();
            boolean a = first.get(15, TimeUnit.SECONDS);
            boolean b = second.get(15, TimeUnit.SECONDS);

            assertEquals(1, (a ? 1 : 0) + (b ? 1 : 0));
            assertTrue(a || b);
            // Follow up with SELECT by key to verify winner's owner.
        } finally {
            pool.shutdownNow();
        }
    }
}
~~~

`CassandraTestFixtures` is a **hypothetical test helper**, not a Java Driver class. This example uses `tryCreate` from Section 5 and illustrates concurrency testing: each contender uses its own request ID on the same partition key. If the driver throws a timeout, the test should record the error rather than converting exceptions into `false` to fake a `1/0` outcome.

Do not treat a single two-thread test run as proof of correctness under all network faults. Repeat tests cleanly, test multi-node clusters, replica loss, coordinator restarts, topology changes, and near-commit timeouts.

### 15.3. Test Business Outcomes, Not Just `wasApplied`

For `ClaimService`:

~~~text
Test A: row does not exist
  -> CREATED.

Test B: row exists with identical owner and request ID
  -> REPLAY_SAME_REQUEST.

Test C: row exists with different owner or fingerprint
  -> CONFLICT_DIFFERENT_OWNER / other CONFLICT per design.

Test D: CAS false, subsequent SELECT returns null
  -> UNRESOLVED, never CREATED.

Test E: CQL timeout
  -> Exception/UNKNOWN, never PRECONDITION_FAILED.
~~~

Mocking only `ResultSet.wasApplied()` without real Cassandra rows proves nothing about LWT replica coordination or post-CAS reads. Mocks remain useful for HTTP mapping and branch logic, while **integration tests verify distributed semantics**.

### 15.4. Post-Commit Fault Injection

A challenging yet essential scenario:

~~~text
1. Client sends INSERT IF NOT EXISTS.
2. Cassandra genuinely applies the claim.
3. Drop the response on the network so client times out.
4. Client reads/reconciles same key and request ID.
5. Retry same request; this time CAS may return false.
6. API must still return an outcome equivalent to the initial claim.
~~~

To test this properly, the harness needs a way to inject faults **between commit and response**, not just throw before sending queries. That is why "server always offline" tests miss unknown-outcome bugs.

### 15.5. Testing Version/Schema and Topology Edge Cases

Cases to test:

- `username_canonical` with Unicode, whitespace, casing, and long strings; identical business usernames must normalize to one exact key.
- UUIDs sent as proper CQL types, not converted to Strings when schema is `uuid`.
- CQL `bigint` `version` and Java `long`; validate zero, negative, huge, or overflow values.
- Legacy rows missing `request_id` or `version`: the service must not guess they are valid replays.
- LWT under slow replicas/repairs; `LOCAL_SERIAL` vs. `SERIAL` across different DC placements.
- Conditional deletes and TTL tombstones past retention windows.

Run all fault injection, RF changes, and heavy repairs on an **isolated test cluster**, never practicing on production.

## 16. Common Pitfalls Implementing `IF` in Java

| Anti-Pattern | Why Is It Wrong? | Fix |
|---|---|---|
| `SELECT` first then normal `INSERT` | TOCTOU/race; Cassandra upsert can overwrite | `INSERT ... IF NOT EXISTS` on the right business key |
| `if (!wasApplied) throw RuntimeException` | `false` is a valid result, not an infra failure | Map to conflict, replay, or stale precondition |
| `catch (Exception) { return false; }` | Turns timeout/unknown into a definite result | Classify exceptions and outcomes separately |
| Always treating `applied=false` as own duplicate | May belong to another owner/request | Reconcile owner, request ID, and fingerprint |
| Always treating `applied=false` as taken by another | May be replay of an already-committed request | Return idempotent result if same request is proven |
| Treating `wasApplied=true` as all stores committed | LWT does not commit Redis/MongoDB/Neo4j | Workflow/outbox/reconciliation |
| On stale CAS version, auto-increment `expectedVersion` | May overwrite another worker's changes | Reload state and resolve business conflict |
| Using `IF EXISTS` to guard state transitions | Checks existence only, not status/version | `IF status=? AND version=?` |
| Using `DELETE IF EXISTS` to verify ownership | Any owner could be deleted without check | `IF owner_id=?` plus authorization |
| Keying only by request ID while expecting unique usernames | Different request IDs do not contend | LWT on username business key |
| Using `LOCAL_SERIAL` while promising global uniqueness | Two DCs may arbitrate independently | Pick appropriate serial scope / global authority |
| Silently downgrading CL on unavailable | Changes read/write guarantees without telling caller | Degraded mode policy per business contract |
| Retrying LWT infinitely on `false` | `false` can be a stable final state | Stop or route workflow to conflict/replay |
| Setting ledger TTL too short | Late replays apply again | Match retention to duplicate window and invariants |
| Treating post-`false` `SELECT` as CAS snapshot | Races with other writers | Versioning/fencing and `UNRESOLVED` handling |
| Putting claim and profile in two partitions as "1 transaction" | No automatic multi-partition atomic commit | State machine, compensation, idempotency |

## 17. Practice Exercises with Guided Answers

### Exercise 1 — Reading `IF NOT EXISTS` Results

Requests A and B both claim `(tenant=1, username=alice)`. A gets `[applied]=true`, B gets `[applied]=false`. Can we conclude B hit a Cassandra error?

**Answer:** No. B received a valid LWT response indicating the condition was unmet, so B's mutation did not apply. B must classify whether this is a request retry or a conflict by owner/request ID rather than returning 500.

### Exercise 2 — Retrying Same Request After Lost ACK

Request R-19 timed out while the server actually claimed the username for owner U-19. Retry R-19 receives `false`. Should the API return `409 Username taken` immediately?

**Answer:** No. Read and compare `request_id=R-19`, owner, fingerprint, and state. If it matches the already-successful request, return the prior/idempotent outcome; only classify as conflict if it differs.

### Exercise 3 — `IF version = 7` Returns `false`

An order currently has `status=CANCELLED`, `version=7`; caller requests `PENDING→PAID` with expected version 7. Why did it return `false` even though version is still 7?

**Answer:** Because the full condition also checks status; `CANCELLED != PENDING`. `false` alone cannot tell which sub-clause failed without inspecting current state.

### Exercise 4 — Should You Retry with the New Version?

Worker A reads version 3. Worker B updates to 4. A calls `UPDATE ... IF version=3` and gets `false`. A changes `expectedVersion` to 4 and automatically resends the same mutation.

**Answer:** Never do this automatically. Worker B may have changed business state; A must reload, re-check business invariants, and make a fresh decision. Bumping the number just to win CAS defeats optimistic concurrency.

### Exercise 5 — Does `IF EXISTS` Check Ownership?

A reservation-cancel API uses `DELETE ... IF EXISTS` and gets `true`. Can we conclude the caller is the valid owner?

**Answer:** No. `IF EXISTS` checks only row presence. Owner authorization must be verified, and adding `IF owner_id=?` plus version/fencing prevents deleting a re-issued claim.

### Exercise 6 — Does LWT Atomically Create a Profile?

A service runs `INSERT username_claims IF NOT EXISTS` (`true`), then `INSERT users_by_id`, but crashes before the second step. Does the database automatically roll back the claim?

**Answer:** No. LWT protects conditional mutations within supported scope, not multi-partition transactions. You need recovery workflows or conditional compensation plus idempotency.

### Exercise 7 — Two Datacenters with `LOCAL_SERIAL`

Both DCs serve username registrations and the same key can be claimed in either DC. Can we rely solely on `LOCAL_SERIAL` and promise cluster-wide unique usernames?

**Answer:** No. Evaluate serial consensus scope and adopt global authority/`SERIAL` or routing, plus test cross-DC contention on real topology.

### Exercise 8 — Ledger Expires via TTL

Inventory reserve requests are deduplicated using a row with a 24-hour TTL. After 36 hours, an old request replays. Can `IF NOT EXISTS` return `true` again?

**Answer:** Yes, if the row/existence check expired. If duplicates beyond 24 hours are dangerous, increase retention or guard with an invariant in another source. TTL must follow the idempotency contract, not just save disk.

### Exercise 9 — `false` Yet Lookup Finds No Row

`INSERT IF NOT EXISTS` returns `false`; immediately afterward, `SELECT` by primary key returns no row. Can we conclude the prior `IF` returned a wrong result?

**Answer:** No. Another actor may have deleted/moved the claim, or there may be read/consistency effects. The gap between CAS and `SELECT` is not a transactional snapshot. Return `UNRESOLVED` or reconcile per protocol; never overwrite blindly.

### Exercise 10 — Mocking `false` Results

A unit test mocks `wasApplied=false` and asserts the controller returns 409. Is that enough to prove two concurrent requests cannot both claim the same key?

**Answer:** No. Unit tests verify branch mapping only. You need integration tests on the same business key against real Cassandra with sufficient replicas/topology, plus fault-injection/timeout tests for concurrency and unknown outcomes.

## 18. Java/Cassandra LWT Review Checklist

1. **Purpose:** what invariant is `IF` protecting? Is LWT truly required, or is idempotent upsert enough?
2. **Key:** do all contenders for the same business entity use the exact same partition/primary key?
3. **Canonicalization:** do tenant, username, UUID, money, time, version, and request fingerprint follow a uniform contract?
4. **Condition:** does `IF NOT EXISTS`, `IF EXISTS`, or `IF status/version` express the full precondition?
5. **Classification:** is `wasApplied=true` understood as success *of this mutation*, not of the entire workflow?
6. **`false`:** does handling separate replays, owner conflicts, stale versions, missing rows, and inconclusive cases?
7. **Exceptions:** do timeouts/connection losses preserve `UNKNOWN` instead of forcing `false`?
8. **Reconciliation:** after `false`/unknown, is there a keyed read at proper CL verifying request ID and races?
9. **Idempotency:** do request ID and payload fingerprint stay fixed across retries with sufficient retention and no regenerated IDs?
10. **Consistency:** are regular CL and serial CL matched to topology/DC and invariant scope? Are `LOCAL_SERIAL` limits clear?
11. **Cross-store:** are Redis caches, MongoDB documents, Neo4j graphs, events/outboxes, and external effects kept outside LWT transaction assumptions?
12. **Concurrency:** does CAS versioning stop lost updates, do releases check owner/fencing tokens, and is `expectedVersion` never blindly bumped after `false`?
13. **Performance:** are attempts capped with backoff/jitter, timeouts, LWT contention metrics, and hot-key monitoring?
14. **Tests:** are `[applied]` true/false, dual contenders, post-commit timeouts, deleted rows after `false`, multi-DC, and TTL/late replays tested?
15. **Authorization:** do tenant/owner come from auth context rather than trusting a well-formed UUID as permission to mutate a row?

**Conclusion:** With the Cassandra Java Driver, `ResultSet.wasApplied()` is the branching point for **validly returned LWT outcomes**. `true` means the condition applied to the mutation; `false` means that conditional mutation **did not apply**, which could be a real conflict, a replay of the same request, or an unmet precondition. Timeouts and dropped connections, meanwhile, are **unknown outcomes** that must never default to `false`. Sound design combines business keys, request IDs/fingerprints, expected versions, regular/serial consistency, post-error reconciliation, and real concurrency tests so `IF` protects invariants instead of becoming a misunderstood boolean.
