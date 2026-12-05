# Choosing Consistency and Serial Consistency for LWT

## Learning Objectives

After this lesson, you will be able to:

- Explain why Apache Cassandra **Lightweight Transactions (LWT)** use **Paxos/compare-and-set (CAS)**, unlike unconditional `INSERT`/`UPDATE`.
- Distinguish **regular consistency** (`ONE`, `LOCAL_ONE`, `QUORUM`, `LOCAL_QUORUM`, `ALL`...) from **serial consistency** (`SERIAL`, `LOCAL_SERIAL`) when executing LWTs.
- Understand that regular CL governs acknowledgment thresholds in the apply/learn phase and visibility for regular reads, whereas serial CL determines the coordination scope of the **Paxos phase**.
- Choose consistency pairs in **single-datacenter (DC)** or **multi-DC** keyspaces without confusing `LOCAL_SERIAL` with linearizability guarantees across all DCs.
- Write and verify `INSERT ... IF NOT EXISTS`, `UPDATE ... IF ...`, and `DELETE ... IF ...`; read the `[applied]` column and handle business conflicts.
- Configure `setConsistencyLevel` and `setSerialConsistencyLevel` on Java Driver 4.x `BoundStatement`, or use configuration/execution profiles at the appropriate layer.
- Understand how Spring Data Cassandra's `@Version` implements optimistic locking using LWT and how to control options for repositories/`CassandraTemplate`.
- Handle timeouts/`UnavailableException`/CAS contention, avoid blind retries on unknown outcomes, and distinguish idempotency from end-to-end correctness.
- Design tests, metrics, runbooks, and criteria for choosing among LWT, query-driven tables, sequential writers, or other ordering mechanisms.

This lesson belongs to the **LWT and Optimistic Locking** chapter of **SPRING_DATA_CASSANDRA** — accessing Apache Cassandra via Spring Data Cassandra, repositories, `CassandraTemplate`, and CQL queries. Even when studying LWT, you still need to understand query-driven table design, partition keys, replication factor, consistency, paging, and performance control in distributed systems: **LWT does not turn Cassandra into a relational transaction manager for every table and every operation**.

> **Core rule:** For conditional writes, **regular CL** and **serial CL** are **two separate decisions**. For example, `LOCAL_QUORUM + LOCAL_SERIAL` is commonly paired for single-DC business logic, but it is not the right formula when enforcing a single rule across multiple DCs with concurrent writers.

## 1. Why Do We Need LWT Instead of Just Raising Consistency?

A registration service wants to guarantee **one account per email**. Suppose two concurrent requests arrive:

~~~text
Request A: create account with email alice@example.test, user_id = A
Request B: create account with email alice@example.test, user_id = B
~~~

If both requests execute:

~~~text
SELECT ... WHERE email = 'alice@example.test'  -> no row found
INSERT ...                                       -> write row
~~~

then there is a **race condition** between SELECT and INSERT. Even if SELECT/INSERT run at `LOCAL_QUORUM`, both requests can still read the "absent" state and then issue competing writes. Raising regular CL does not turn **check-then-write** into an atomic operation.

The solution is a **conditional mutation**:

~~~sql
CREATE TABLE accounts_by_email (
    email text PRIMARY KEY,
    user_id uuid,
    status text,
    version bigint
);

INSERT INTO accounts_by_email (email, user_id, status, version)
VALUES ('alice@example.test',
        11111111-1111-4111-8111-111111111111,
        'ACTIVE', 0)
IF NOT EXISTS;
~~~

When writers contend within the proper key scope, LWT arbitrates the condition; the client must read the `[applied]` result to know whether the condition was applied.

### 1.1. Two Different Checks

| Check | What You Want to Guarantee | Appropriate Mechanism |
| --- | --- | --- |
| "Did enough replicas acknowledge the write?" | Replica acknowledgment level for data | Regular consistency level |
| "Can two concurrent writers both win the condition?" | Ordering/atomicity of conditional operations | Paxos/LWT with serial consistency |
| "Do the account and profile tables stay in sync transactionally?" | Cross-table business invariants | Workflow/outbox/reconciliation design, not automatic via LWT |
| "Will a read in another DC immediately see the write?" | Post-commit/replication visibility scope | Evaluate regular CL, topology, DCs, and read protocol |
| "Did a timed-out request definitely fail to apply?" | Unknown write outcome | Idempotency key, CAS/state verification |

In short: **regular CL does not replace CAS**, and **serial CL does not replace replication/read-visibility policies**.

### 1.2. Flow Model

~~~mermaid
flowchart TD
    A["Client: INSERT ... IF NOT EXISTS"] --> B["Cassandra Coordinator"]
    B --> C["Paxos/serial phase"]
    C --> D{"Condition still true?"}
    D -->|No| E["[applied] = false / existing row"]
    D -->|Yes| F["Commit/learn with regular CL"]
    F --> G["[applied] = true if completed"]
    G --> H["Regular read depends on read CL"]
    E --> I["Application distinguishes conflict/retry"]
~~~

This diagram is conceptual: actual Paxos steps and protocol implementation can vary by Cassandra version. It illustrates **the two consistency level groups**, not a fixed round-trip count.

## 2. Distinguishing Regular Consistency and Serial Consistency

Cassandra allows the application to choose consistency per request. For LWT, there are **two configuration properties**:

| Property | Value Group | Applies To | Question It Answers |
| --- | --- | --- | --- |
| **Regular consistency** | `ONE`, `LOCAL_ONE`, `QUORUM`, `LOCAL_QUORUM`, `ALL`... | Apply/learn phase of conditional writes; regular reads/writes | How many replicas must respond and where? |
| **Serial consistency** | **`SERIAL`** or **`LOCAL_SERIAL`** | Paxos phase of conditional mutations | What is the coordination scope protecting the write condition? |

For `INSERT`, `UPDATE`, and `DELETE` statements with `IF`, the driver supports both properties. For regular unconditional statements, **do not** think setting serial consistency turns them into CAS; a Paxos phase does not appear merely from a flag.

### 2.1. Regular CL by Replication Factor

Suppose a keyspace has a single DC, RF = 3, and all three replicas are healthy:

| Regular CL | Typical Response Threshold | Notes |
| --- | --- | --- |
| `ONE` | 1 replica | Lower response threshold |
| `LOCAL_ONE` | 1 replica in the local DC | Fits workloads accepting local read/write policies |
| `QUORUM` | 2 of 3 total replicas | Replication-wide quorum in this single-DC example |
| `LOCAL_QUORUM` | 2 replicas in the local DC | Quorum within the local DC |
| `ALL` | All 3 replicas | Sensitive to a single unavailable replica |

In a single DC with RF=3, `QUORUM` and `LOCAL_QUORUM` can have the same threshold of two replicas. Across multiple DCs, **the counting scope** differs; do not assume from the names that they are always equivalent.

### 2.2. Serial CL Has Two Primary Options

| Serial CL | Meaningful Scope | When to Consider |
| --- | --- | --- |
| `SERIAL` | Cluster-wide replication-scoped Paxos/linearizability where supported | Writers operate from multiple DCs and require one global invariant |
| `LOCAL_SERIAL` | Paxos/linearizability within the local DC | Conditional writers are restricted/coordinated within a single DC |

**There is no `SERIAL_ONE` or `SERIAL_ALL`** among standard serial CL options. `SERIAL` and `LOCAL_SERIAL` are specialized values; they are not "slightly stronger" versions of `ONE`/`LOCAL_ONE`.

### 2.3. Regular CL Also Affects Reads After LWT

Under the basic LWT model, the Paxos phase orders conditional writers, while the learn/commit phase under regular CL determines the acknowledgment level and immediate visibility after returning success.

Therefore:

- A conditional mutation succeeding at regular `LOCAL_QUORUM` in an RF=3 DC allows reasoning about quorum reads **in the same scope** under appropriate consistency assumptions.
- A mutation succeeding at regular `LOCAL_ONE` does not automatically create quorum overlap with a subsequent `LOCAL_ONE` read on another replica.
- `LOCAL_SERIAL` does not mean "every client in every DC sees the just-written result immediately."
- Reading with serial consistency follows special serial-read semantics when you genuinely need to observe LWT progress, unlike regular reads at `LOCAL_ONE`/`LOCAL_QUORUM`.

**Do not make a "global read-after-write" promise merely because `SERIAL` appears** in an option. You must define writer/reader scope, DCs, CLs, and the consistency contract.

## 3. Paxos Conceptually: Check Condition First, Apply After

LWT is commonly explained via the Paxos protocol so multiple coordinators/replicas can agree on the outcome of a conditional operation, even when two requests arrive concurrently.

A simplified view:

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant C as Coordinator
    participant R as Paxos replicas

    A->>C: INSERT email=A IF NOT EXISTS
    B->>C: INSERT email=B IF NOT EXISTS
    C->>R: Serial/Paxos phase
    R-->>C: Quorum/ordering
    C->>R: Commit/learn (regular CL)
    C-->>A: [applied]=true or conflict
    C-->>B: [applied]=false or conflict
~~~

Do not read the diagram as implying there is only **one** coordinator or that every Cassandra version sends the exact messages in the exact order drawn; this is a conceptual model highlighting the two consistency policy phases.

### 3.1. What Does LWT Protect?

- An `IF NOT EXISTS` condition on a row with an appropriate primary key.
- An `UPDATE ... IF version = ?` or `IF status = ?` within the key scope supported by CQL/LWT.
- A conditional delete within CQL's allowed scope.
- Competing writers using the same protocol/scope serialized under the corresponding LWT semantics.

LWT **does not automatically provide**:

- Arbitrary multi-table transactions like SQL `BEGIN ... COMMIT`.
- Uniqueness constraints across every representation of the same email if the application does not place email under the same controlled key.
- Distributed locks for systems outside Cassandra.
- Exactly-once semantics across Cassandra, a message broker, and an email service.
- Ordering guarantees for mutations that **do not follow the same CAS rules**.

### 3.2. Why Is LWT More Expensive Than Regular Writes?

Regular Cassandra writes do not require LWT's conditional/Paxos coordination rounds. LWT must check conditions and reach ordering consensus, so it typically:

- Has higher latency and more coordinator/replica messages.
- Is sensitive to slow nodes, packet loss, and quorum instability.
- Creates contention when many writers compete on one partition/key.
- Can significantly degrade p99 under hotspots.
- Requires handling `[applied]=false` as a business outcome rather than simply an error.

Do not route every high-QPS write through LWT just because it feels "safer"; identify which invariants **genuinely require CAS**.

## 4. LWT Implementation Pattern: Accounts by Email

### 4.1. Schema Keyed by the Uniqueness Key to Protect

~~~sql
CREATE KEYSPACE IF NOT EXISTS account_service
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 3
};

CREATE TABLE IF NOT EXISTS account_service.accounts_by_email (
    email text PRIMARY KEY,
    user_id uuid,
    status text,
    version bigint
);
~~~

`dc1` is only an illustrative name; do not copy it verbatim to production if your actual DC name differs. The schema uses `email` as the partition key so all account-creation requests for the same email hit **the same condition scope**.

### 4.2. Create-Only Statement

~~~sql
INSERT INTO account_service.accounts_by_email (
    email, user_id, status, version
)
VALUES (?, ?, 'ACTIVE', 0)
IF NOT EXISTS;
~~~

Without `IF NOT EXISTS`, two `INSERT`s with the same email are upserts that can overwrite `user_id` by write timestamp. With LWT, only one conditional row creation is applied among valid competing requests.

### 4.3. Reading the [applied] Column

A conditional CQL result contains the `[applied]` column. Example in cqlsh:

~~~text
[applied]
-----------
 True

-- Or when the row already exists:
[applied] | email | user_id | status | version
----------+-------+---------+--------+--------
 False     | ...   | ...     | ...    | ...
~~~

The shape of extra columns when `[applied]=false` can vary by statement/version. Do not write code assuming "all current columns are always present" without verifying the contract. When needed, read the row separately by primary key to verify state.

### 4.4. Incorporating requestId into the Workflow

A request that actually created the account but lost its response may be retried, seeing `[applied]=false` on the retry. If you simply return HTTP 409 without checking `user_id`/request ID, the user may think registration failed even though the account was created.

A create-only API should define:

- Same request ID and payload retried → receive the corresponding idempotent result if the row was created by that exact request.
- Same email but different user ID/payload → business conflict.
- Timeout with unknown outcome → re-read by email and compare a trusted request ID/payload, or return a pending-verification status.
- Never send two welcome emails simply because the client retried.
- Enforce email normalization and uniqueness rules (case folding, normalization) **before** using it as the partition key.

Choosing the right regular/serial CL is a necessary infrastructure condition, but not sufficient for API-level exactly-once behavior.

## 5. LWT for Optimistic Locking with Version

Suppose an order status row:

~~~sql
CREATE TABLE account_service.orders_by_id (
    order_id uuid PRIMARY KEY,
    status text,
    version bigint,
    updated_at timestamp
);
~~~

Expected state progression:

~~~text
CREATED (version=1)
  |
  +-- PAID (version=2)
       |
       +-- SHIPPED (version=3)
~~~

A version-updating CAS:

~~~sql
UPDATE account_service.orders_by_id
SET status = 'PAID',
    version = 2,
    updated_at = ?
WHERE order_id = ?
IF version = 1 AND status = 'CREATED';
~~~

In this example, two writers both see version 1: only one request can update under the version/status condition within the corresponding LWT scope. The losing request must read the fresh state and decide what to do rather than "just bumping version and writing unconditionally."

### 5.1. Why Does version Have No Effect Without IF?

~~~sql
-- Do not treat this as optimistic locking:
UPDATE account_service.orders_by_id
SET status = 'PAID', version = 2
WHERE order_id = ?;
~~~

Regular CQL `UPDATE` is an upsert. It does not compare the existing version against the version you write; conflict resolution uses Cassandra write timestamps, not the larger version number.

### 5.2. Why Is Read-Then-Write at LOCAL_QUORUM Insufficient?

Two requests can both read `version=1` at regular `LOCAL_QUORUM`, and then both write `version=2`. Read/write quorums only ensure replica response thresholds; they do not force the subsequent mutation to atomically verify the old condition.

Only when a conditional write `IF version = 1` is arbitrated by Paxos under an appropriately scoped serial CL do you get the corresponding CAS guarantee.

### 5.3. Do Not Assume version+1 Is Correct When Events Arrive Out of Order

If a shipping event carries version 3 while an older payment event carrying version 2 arrives later, do not rely on current write timestamps and assume payment can overwrite just because it arrived later. If the business flow has a sequence-generating source of truth, validate the legal version and state-transition condition. LWT enforces conditions, but the system must still define **business rules**.

## 6. Choosing a CL Pair in a Single Datacenter

Assumptions:

~~~text
Keyspace RF = 3 in dc1
Driver local-datacenter = dc1
Primary writers and readers are all in dc1
Invariant: one email creates at most one account
~~~

A common choice balancing guarantees and availability is:

~~~text
regular consistency = LOCAL_QUORUM
serial consistency  = LOCAL_SERIAL
~~~

### 6.1. What Does the LOCAL_QUORUM + LOCAL_SERIAL Pair Mean?

**LOCAL_SERIAL:** Conditional writes run Paxos within the local DC, protecting conditions within the coordinated scope.

**LOCAL_QUORUM:** The apply/learn phase requires enough replicas in the local DC to respond. With RF=3, quorum is two replicas under standard conditions.

This fits when the application designates **one authoritative DC for competing writers**, or the business scope is genuinely DC-local. If another writer in another DC writes to **the same key** while global uniqueness is required, re-evaluate: you cannot look at the name `LOCAL_SERIAL` and conclude two DCs jointly linearize a global rule.

### 6.2. Infrastructure Prerequisites

- Keyspace RF matches available nodes/racks.
- Driver `local-datacenter` is configured accurately.
- Writers do not accidentally fail over to another DC using local serial while the same invariant must still hold globally.
- At least a quorum of replicas remain healthy in the serving DC.
- Reads following writes under the chosen regular CL make valid assumptions about replicas and no out-of-scope writers mutating state.
- Timeouts and CAS contention are handled with business logic, not infinite retries.

### 6.3. There Is No Single "Strongest" Pair for Every Need

| Example Pair | When It Can Fit | Risks / Things to Verify |
| --- | --- | --- |
| `LOCAL_QUORUM + LOCAL_SERIAL` | Single DC holds primary writers; DC-local guarantees | Do not infer global uniqueness with multi-DC concurrent writes |
| `QUORUM + SERIAL` | Cross-DC coordination when business requires wide Paxos | WAN latency/failures; how regular quorum intersects with reads |
| `LOCAL_QUORUM + SERIAL` | Wide-scope Paxos, but regular write/learn at local DC | Remote DC visibility, multi-region read SLAs, and failure modes |
| `LOCAL_ONE + LOCAL_SERIAL` | Only where read/write contract accepts weaker regular CL | Regular reads right after writes may see stale state |
| `ALL + SERIAL` | Requires very strong regular acknowledgment and capacity allows | One slow/down replica hurts availability; high cost |

This table shows **trade-off patterns**, not production configuration recipes. Pairs that are valid at the API level can still **fail to satisfy** business guarantees if topology, reader placement, and writer routing do not align.

## 7. SERIAL or LOCAL_SERIAL with Multiple Datacenters?

Suppose a keyspace uses NetworkTopologyStrategy:

~~~sql
CREATE KEYSPACE IF NOT EXISTS global_accounts
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3,
    'dc2': 3
};
~~~

Two applications can create the same email:

~~~text
API A in dc1: INSERT email=x IF NOT EXISTS
API B in dc2: INSERT email=x IF NOT EXISTS
~~~

### 7.1. LOCAL_SERIAL: Local Scope

`LOCAL_SERIAL` restricts the serial/Paxos phase to replicas in the local DC. It typically reduces WAN latency dependence and limits the availability blast radius for **local invariants**.

However, if writers from dc1 and dc2 contend on the same key, **do not use LOCAL_SERIAL in both places and promise global uniqueness**. The two regions can evaluate conditions within separate local scopes while cross-DC replication lags. The contract does not provide cluster-wide linearizability across all requests like `SERIAL`.

Using `LOCAL_SERIAL` can make sense if:

- Only one DC accepts conditional writers for a given key set.
- Traffic is routed to the tenant/key's home DC, with safeguards against split-brain or unauthorized failover.
- Other DCs serve read-only replicas or tolerate delayed data.
- Failover that transfers write ownership is carefully coordinated.

### 7.2. SERIAL: Wider Scope

`SERIAL` targets a replication-wide Paxos phase, making it more appropriate when **multiple DCs can accept writers** and a single condition must be agreed upon globally.

Trade-offs:

- Coordination may involve distant nodes and WAN latency.
- During DC/network incidents, availability and timeouts change with topology/quorum.
- P99 latency can be much worse than local-only.
- Regular-CL commit/learn still needs to be chosen to satisfy reader visibility contracts across regions.

Do not assume every multi-DC architecture requires `SERIAL`: if writers are already routed to a home DC, `LOCAL_SERIAL` can work, provided you have **routing and failover guarantees** at the architecture layer.

### 7.3. Distinguishing Paxos Scope from Read-After-Write

Choosing `SERIAL` provides a wider CAS coordination scope. However, if the conditional write is learned at regular `LOCAL_QUORUM` in dc1, a regular `LOCAL_ONE` read in dc2 immediately afterward **is not guaranteed** to see the new value right away.

When consistent cross-region read-after-write is required:

1. Define explicitly where clients read after writing.
2. Verify whether regular write CL and read CL intersect properly.
3. Consider serial reads when Paxos-state semantics are truly needed.
4. Evaluate cross-region traffic, WAN latency, and failure modes.
5. Base SLAs on actual failover/partition test results rather than consistency level names.

Stronger choices trade off availability; the system must make an intentional choice rather than demanding both always-on availability and unconditional global linearizability.

### 7.4. Decision Matrix

| Invariant / Traffic | Serial CL to Consider | Regular CL to Consider | Notes |
| --- | --- | --- | --- |
| Writers only in dc1; users mostly read from dc1 | `LOCAL_SERIAL` | `LOCAL_QUORUM` | Requires pinned routing and failover handling |
| Competing writers in dc1/dc2; global uniqueness | `SERIAL` | Per read-visibility contract | Measure WAN/failures; do not use two independent LOCAL_SERIALs |
| Dashboards can tolerate lag | LWT for key mutations, or no LWT needed | `LOCAL_ONE` reads may be acceptable | Do not let dashboard latency dictate CAS design |
| Order transitions need versioning in a home DC | `LOCAL_SERIAL` when only one DC is authoritative | `LOCAL_QUORUM` | Guard against writer coordination/split-brain issues |
| Most writes carry global critical invariants with no home region | `SERIAL` or alternative coordinator architecture | Balance read CL per SLA | Must benchmark and define outage policy |

## 8. cqlsh: Configuring Consistency in the Right Place

When testing in an authorized environment, cqlsh supports **shell** commands (not CQL sent inside a prepared statement):

~~~text
CONSISTENCY LOCAL_QUORUM;
SERIAL CONSISTENCY LOCAL_SERIAL;
~~~

Then execute:

~~~sql
INSERT INTO account_service.accounts_by_email (
    email, user_id, status, version
)
VALUES ('alice@example.test',
        11111111-1111-4111-8111-111111111111,
        'ACTIVE', 0)
IF NOT EXISTS;
~~~

Verify exact cqlsh command syntax and output against your version. Do not confuse:

- `CONSISTENCY LOCAL_QUORUM`: regular CL for the statement.
- `SERIAL CONSISTENCY LOCAL_SERIAL`: serial CL for the conditional operation.
- `IF NOT EXISTS`: what actually **makes it a conditional mutation**.
- `[applied]`: indicates whether the conditional mutation succeeded.

If you only set `SERIAL CONSISTENCY` and omit `IF NOT EXISTS`, the INSERT becomes a regular write with no CAS. If you only add `IF` without specifying an appropriate serial scope, driver/server defaults may not match your intended topology or latency budget.

## 9. Java Driver 4.x: Setting Both Levels on BoundStatement

**Import note:** In Java Driver 4.x, built-in values such as `LOCAL_QUORUM` and `SERIAL` reside in **`DefaultConsistencyLevel`**. The `ConsistencyLevel` interface is the parameter type; do not mistakenly write `ConsistencyLevel.LOCAL_QUORUM` as an enum if your dependency uses current Driver 4.x.

### 9.1. Prepare Once, Bind Per Request

~~~java
import java.time.Duration;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

public final class AccountRegistrationDao {

    private final CqlSession session;
    private final PreparedStatement createByEmail;

    public AccountRegistrationDao(CqlSession session) {
        this.session = session;
        this.createByEmail = session.prepare(
            "INSERT INTO account_service.accounts_by_email " +
            "(email, user_id, status, version) " +
            "VALUES (?, ?, 'ACTIVE', 0) IF NOT EXISTS"
        );
    }

    public boolean register(String email, UUID userId) {
        BoundStatement statement = createByEmail.bind(email, userId)
            .setConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_QUORUM)
            .setSerialConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_SERIAL)
            .setTimeout(Duration.ofSeconds(5))
            .setIdempotent(false);

        ResultSet result = session.execute(statement);
        return result.wasApplied();
    }
}
~~~

Here:

1. `PreparedStatement` is initialized once and reused.
2. `bind` creates a separate `BoundStatement` per request.
3. Regular CL is set to `LOCAL_QUORUM`.
4. Serial CL is set to `LOCAL_SERIAL`.
5. Timeout is illustrated as 5 seconds; measure p99 and pick according to your real SLA.
6. `setIdempotent(false)` is chosen conservatively because a timeout can leave an ambiguous business state; the application handles retries via request ID.
7. `ResultSet.wasApplied()` reads the conditional statement outcome.

Do not treat `false` as "account does not exist" — it means **the condition was not applied**. To know whether the existing row belongs to the same request or someone else, re-read and reconcile per contract.

### 9.2. Immutable BoundStatement

Driver 4.x uses an immutable statement API: `setXxx` methods return a **new statement**. Never discard the return value:

~~~java
BoundStatement original = createByEmail.bind(email, userId);

// Avoid: calling setter and discarding the return value.
original.setSerialConsistencyLevel(
    DefaultConsistencyLevel.LOCAL_SERIAL);

// Correct: use the returned value.
BoundStatement configured = original
    .setSerialConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_SERIAL);
~~~

Do not share a mutable `BoundStatementBuilder` across threads. One prepared query can be reused across many statements with different options.

### 9.3. Conditional UPDATE and Reading the Outcome

~~~java
PreparedStatement payIfCreated = session.prepare(
    "UPDATE account_service.orders_by_id " +
    "SET status = 'PAID', version = 2, updated_at = ? " +
    "WHERE order_id = ? " +
    "IF version = 1 AND status = 'CREATED'"
);

BoundStatement bound = payIfCreated.bind(updatedAt, orderId)
    .setConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_SERIAL)
    .setTimeout(Duration.ofSeconds(5))
    .setIdempotent(false);

boolean applied = session.execute(bound).wasApplied();

if (!applied) {
    // Inspect current row; distinguish valid contention,
    // already-processed request, or disallowed state.
}
~~~

The `updatedAt` value in the example must be an `Instant`/type codec compatible with CQL `timestamp`. Do not confuse the `updated_at` field with the internal timestamp used by LWW. Conditional mutations and client-supplied write timestamps have specific restrictions; do not try to "force a win" with `USING TIMESTAMP` when using LWT.

### 9.4. Why Not Perform Two Regular Reads and Compare Client-Side?

~~~java
// Wrong with multiple writers:
Order current = readById(orderId);
if ("CREATED".equals(current.status())) {
    unconditionalUpdate(orderId, "PAID");
}
~~~

Even if both requests run at `LOCAL_QUORUM`, there is still a window where another writer can change state. Conditional CQL brings the check and the apply **into the same LWT protocol**.

## 10. Execution Profiles and Java Driver Defaults

When a `BoundStatement` does not directly set consistency, serial consistency, or timeout, the Java Driver pulls defaults from an execution profile. You can define separate policies for local-DC LWTs and cluster-wide LWTs instead of duplicating options across adapters.

### 10.1. HOCON Example

~~~hocon
datastax-java-driver {
  basic.request {
    consistency = LOCAL_QUORUM
    serial-consistency = LOCAL_SERIAL
    timeout = 5 seconds
    default-idempotence = false
  }

  profiles {
    global-cas {
      basic.request.consistency = QUORUM
      basic.request.serial-consistency = SERIAL
      basic.request.timeout = 8 seconds
    }
  }
}
~~~

The values above are **illustrative only**, not fixed SLA recommendations. `default-idempotence=false` is a conservative policy: it prevents the driver from automatically treating every mutation as safe for extra retries/speculative attempts.

~~~java
BoundStatement statement = createByEmail.bind(email, userId)
    .setExecutionProfileName("global-cas")
    .setIdempotent(false);

ResultSet result = session.execute(statement);
~~~

A statement can override a profile with `setSerialConsistencyLevel`, `setConsistencyLevel`, and `setTimeout`. During code review, check the **effective values**, not just the profile name. In particular, if a profile is named `global-cas` but downstream code sets `LOCAL_SERIAL`, the global property no longer matches the design.

### 10.2. Spring Boot and Driver Configuration

Spring Boot provides standard Cassandra properties:

~~~yaml
spring:
  cassandra:
    keyspace-name: account_service
    local-datacenter: dc1
    request:
      consistency: LOCAL_QUORUM
      timeout: 5s
~~~

These properties do not automatically configure serial CL consistently across every Boot version. When a specific serial CL is required, configure it directly via driver HOCON, an execution profile, or options supported by your Spring Data Cassandra version.

Do not create a second session solely to change serial CL: reuse the Spring-managed `CqlSession` to avoid extra connection pools, metadata footprint, and lifecycle complexity.

### 10.3. Inspecting Effective Defaults

~~~java
import com.datastax.oss.driver.api.core.config.DefaultDriverOption;
import com.datastax.oss.driver.api.core.config.DriverConfig;
import com.datastax.oss.driver.api.core.config.DriverExecutionProfile;

DriverConfig cfg = session.getContext().getConfig();
DriverExecutionProfile defaults = cfg.getDefaultProfile();

String regular = defaults.getString(
    DefaultDriverOption.REQUEST_CONSISTENCY);
String serial = defaults.getString(
    DefaultDriverOption.REQUEST_SERIAL_CONSISTENCY);
~~~

This reads the **default profile**, not explicit per-request overrides on a running statement. If using a named profile, inspect that profile separately; if a statement overrides it, the statement value takes precedence. Never log secrets or certificates when recording runtime configuration.

## 11. Spring Data Cassandra: @Version and Optimistic Locking

Spring Data Cassandra supports `@Version` to provide optimistic locking via **LWT**. Unlike JPA, this is not a transaction managed by a persistence context and row locks; the framework generates conditional CQL matching your mapping/version.

### 11.1. Example Entity

~~~java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.annotation.Version;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderById {

    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("status")
    private String status;

    @Column("updated_at")
    private Instant updatedAt;

    @Version
    @Column("version")
    private Long version;

    public OrderById() {
    }

    // Constructor, getters, setters...
}
~~~

CQL:

~~~sql
CREATE TABLE account_service.orders_by_id (
    order_id uuid PRIMARY KEY,
    status text,
    updated_at timestamp,
    version bigint
);
~~~

With `@Version` configured properly per API:

- Inserting a new entity uses an existence check, typically `INSERT ... IF NOT EXISTS`.
- Conditional updates compare the old version with the stored row version; the version increments per framework rules.
- Deletes may include the version in the condition according to the method/version contract.
- When the condition fails, Spring Data signals an optimistic locking conflict (typically via `OptimisticLockingFailureException` or a corresponding exception).
- Verify initial version values and new-entity detection against your exact dependency version.

### 11.2. Why Can repository.save Conflict?

~~~java
OrderById order = repository.findById(orderId).orElseThrow();
order.setStatus("PAID");
order.setUpdatedAt(Instant.now());

repository.save(order);
~~~

If the entity has `@Version`, the save path can use LWT to prevent two updates based on the same old version from both succeeding. If the entity lacks `@Version` and the operation is unconditional, merely calling `findById` before `save` **does not create** CAS.

A contention scenario:

~~~text
A reads version=4 -> wants PAID.
B reads version=4 -> wants CANCELLED.

A CAS IF version=4 -> wins, stores new version.
B CAS IF version=4 -> loses; must re-read and decide.
~~~

The service must distinguish valid conflicts from network errors. Do not send emails, record charges, or perform external updates as if request B had won.

### 11.3. QueryOptions for Regular/Serial CL

Spring Data Cassandra provides `QueryOptions` and builders supporting per-request options (availability depends on version):

~~~java
import java.time.Duration;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import org.springframework.data.cassandra.core.cql.QueryOptions;

QueryOptions opts = QueryOptions.builder()
    .consistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .serialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL)
    .timeout(Duration.ofSeconds(5))
    .build();
~~~

`QueryOptions` **do not add `IF` automatically**. They only apply to APIs that accept options. For entity inserts/updates, there are additional options such as `InsertOptions`/`UpdateOptions` and corresponding conditional modes. For instance, `withIfExists()` only checks **row existence**, not a version condition when the business requires revision-based CAS.

When using `@Version`, make sure Spring Data options and defaults are not bypassed by other direct CQL write paths. When you need per-mutation serial CL selection and `[applied]` inspection, a direct Java Driver adapter is often clearer—still sharing Spring's `CqlSession`.

### 11.4. Separating Mapping from Business Logic

Some operations require a specific condition like `IF version = ? AND status = 'CREATED'`, which differs from pure version-based optimistic locking. `@Version` is a great tool for version-based CAS, while **state-transition rules** must be designed explicitly. Do not assume a matching version automatically means every transition is valid.

## 12. Serial Reads and Regular Reads

A regular read query uses a regular CL such as `LOCAL_ONE` or `LOCAL_QUORUM`. Cassandra also supports serial reads under Paxos semantics when you need to observe state involving in-progress LWTs.

Key differences to remember:

- **Conditional write:** `setSerialConsistencyLevel(DefaultConsistencyLevel.SERIAL)` controls Paxos; `setConsistencyLevel(LOCAL_QUORUM)` controls the regular phase.
- **Serial read:** the SELECT statement's own consistency is `SERIAL` or `LOCAL_SERIAL`, not merely attaching a serial option to a regular SELECT.
- Serial reads may have to resolve uncommitted/unlearned state from an in-flight LWT; they carry overhead and scope limits, so do not use them for every analytics/summary page.

Example:

~~~java
PreparedStatement read = session.prepare(
    "SELECT status, version FROM account_service.orders_by_id " +
    "WHERE order_id = ?"
);

BoundStatement serialRead = read.bind(orderId)
    .setConsistencyLevel(DefaultConsistencyLevel.SERIAL)
    .setTimeout(Duration.ofSeconds(5));

Row row = session.execute(serialRead).one();
~~~

This query uses the **full partition key**. Do not use serial reads to "legitimize" full-cluster scans. Unless consistent Paxos state is required, regular reads by partition key remain far more cost-effective.

## 13. LWT Timeouts: applied Might Be True or False

An LWT must coordinate replicas. If the coordinator/driver times out midway through the protocol, the client may **not know the final outcome for sure**.

~~~mermaid
sequenceDiagram
    participant API
    participant D as Driver
    participant C as Coordinator
    participant R as Replicas
    API->>D: INSERT IF NOT EXISTS
    D->>C: Conditional mutation
    C->>R: Paxos/learn
    R-->>C: Replicas participated
    C--xD: Response lost or delayed
    D-->>API: Timeout
    Note over API,R: Cannot conclude whether applied
~~~

| Output | Meaning | What the Application Should Do |
| --- | --- | --- |
| `[applied]=true` | Condition succeeded in the returned result | Proceed with success workflow |
| `[applied]=false` | Condition was not met | Distinguish conflicts from retries of the same task |
| Timeout/network failure | Outcome unknown | Reconcile row, request ID, revision; bounded retry |

A connection error does not mean "the row was not created." Never write a POST account-creation workflow like "on timeout, generate a different user ID and resend" because it can create duplicate side effects.

### 13.1. Designing an Idempotency Key

An API can receive:

~~~text
POST /accounts
Idempotency-Key: signup-request-123
Payload: email=alice@example.test, userId=A
~~~

On timeout and client retry:

1. If the same request ID + payload was already processed → return the contracted response.
2. If the current row belongs to another user/request → report conflict.
3. If the state is still unclear → reconcile/re-read by primary key without emitting side effects.
4. Never send emails/charges/events twice just because of a retry.

`INSERT IF NOT EXISTS` prevents duplicate row creation under the row condition, but does not by itself guarantee "exactly-once" across the database, message broker, email, and read-model tables.

### 13.2. Retrying by Error Type

- `[applied]=false` is usually a valid conflict, not an infrastructure error to retry immediately.
- Timeouts must be classified: driver deadline, server/Paxos timeout, replica unavailable, or network failure.
- If the request is still valid, use **bounded** retries with exponential backoff + jitter.
- Enforce an overall deadline at the API/job level.
- Control speculative execution; do not mark every CAS as idempotent and let the driver fire multiple attempts blindly.
- Log request IDs and outcomes per security policy; avoid logging excessive payloads/PII.

## 14. Contention, Hot Keys, and LWT Cost

A single key contended by many writers is an especially expensive case:

~~~text
100 requests read version=1
    -> many CAS requests with version=1
    -> most lose
    -> re-read new version
    -> retry and amplify contention
~~~

LWT does not make a hot partition scale linearly. When `CAS applied=false` rises continuously, determine whether it is real business concurrency or retry-induced load.

### 14.1. Metrics to Measure

| Category | Metrics |
| --- | --- |
| API | p50/p95/p99 latency, timeouts, error budget |
| LWT | Applied true/false, conditional conflicts, CAS timeouts |
| Driver | Retries, speculative attempts, in-flight requests, request failures |
| Cluster | CPU, I/O, GC/heap, compaction, read/write latency |
| Topology | Replica health, RF, local DC, WAN latency |
| Data | Hot-key QPS, partition size, tombstones, write amplification |

Benchmarking a single `IF NOT EXISTS` request is not enough. You must test **the same key** with multiple concurrent writers while measuring normal traffic to ensure LWT does not slow down the whole system.

### 14.2. Reducing Contention by Design

When business logic allows, you can:

- Route updates for the same aggregate ID through a partitioned single writer/queue.
- Cap concurrent CAS operations on the same key.
- Return a conflict and ask the user to reload rather than retrying blindly.
- Use idempotency keys to avoid two logically identical requests contending unnecessarily.
- Narrow the row/field scope updated concurrently by multiple actors.
- Separate list/analytics read models from conditional write paths.

Never swap `SERIAL` for `LOCAL_SERIAL` purely to lower latency if the business still requires cross-region global uniqueness.

## 15. Do Not Mix CAS Writers with Unconditional Writers

If one code path executes:

~~~sql
UPDATE account_service.orders_by_id
SET status = 'PAID', version = 2
WHERE order_id = ?
IF status = 'CREATED' AND version = 1;
~~~

while another path writes:

~~~sql
UPDATE account_service.orders_by_id
SET status = 'CANCELLED', version = 99
WHERE order_id = ?;
~~~

then the second writer does not participate in the CAS condition. One writer using `SERIAL` **does not force** other writers to honor the same business invariant.

Control:

1. Write ownership for each field/table and each adapter's permissions.
2. Every competing write path uses compatible conditions/protocols.
3. Backfills, migrations, and replays have dedicated procedures.
4. Never confuse version-based writes with Cassandra's write timestamps.
5. When read models live in other tables, projectors/outboxes/reconciliation own their synchronization.

### 15.1. LWT Is Not a Multi-Table ACID Transaction

~~~text
accounts_by_email -> uniqueness key
accounts_by_id    -> main profile
events_by_account -> audit/read model
~~~

A CAS on `accounts_by_email` does not automatically guarantee writing the profile, publishing an event, or sending an email as a cross-system transaction. Cassandra logged batches and LWT have different contracts; do not assume a logged batch creates serializable transactions across arbitrary tables.

## 16. Choosing LWT vs. Alternatives

| Problem | Is LWT Suitable? | Notes |
| --- | --- | --- |
| Unique email on the same primary key | Yes | `IF NOT EXISTS` and request ID |
| Versioned state transition | Yes | `UPDATE ... IF version = ?` |
| Time-ordered product feed | Usually no | Partition/clustering-key table, cursor |
| Continuously incrementing view counter | Not by default | Counter / event aggregation + dedup |
| Appending a new audit event per order | Often no LWT needed | Stable event ID, appropriate partition/bucket |
| Transaction across Cassandra + email | One LWT is not enough | Outbox/workflow/idempotency |
| Global uniqueness across multiple DCs | May need `SERIAL` or home DC | Benchmark WAN/failover |
| Digital wallet written thousands of times/sec | May need invariant, but hot | Writer sequencing, contention tests |

A reliable design starts with **the invariant to protect and the primary key scope**, and only then selects serial/regular CLs and operational strategies.

## 17. Case Study: Account Registration from Two Regions

A product has APIs in `dc1` and `dc2`. Both APIs may receive the same email nearly simultaneously. Requirements:

- An email is bound to at most one valid account.
- Retries never create two user IDs or send two onboarding emails.
- Dashboards may lag, but **the uniqueness source** must be accurate.
- P99 latency bounds and deterministic behavior when a DC/network fails.
- The system can observe CAS conflicts and know when operational intervention is needed.

### 17.1. Three Architectural Options

**Option A — Home DC for all conditional writers:** Route all write requests for the same invariant to an authoritative DC. `LOCAL_SERIAL + LOCAL_QUORUM` can fit when only that DC holds decision authority. In exchange, you must control routing and failover so two DCs never both act as authoritative writers.

**Option B — Writers in multiple DCs using cluster-wide serial:** Use `SERIAL` when Paxos coordination must span the replication scope, combined with a verified regular CL/read strategy. This can increase WAN latency and face availability limits during network/DC outages.

**Option C — Business orchestration layer:** A service/queue creates or allocates ownership for an email before writing Cassandra read models. This can clarify retry/event/outbox handling in some architectures, at the cost of an extra component to operate and recover on failure.

No single option wins in every scenario. Base the decision on **the invariant**, actual topology, WAN cost, resilience, and SLAs.

### 17.2. Post-Load-Test Comparison Table

| Scenario | Expectation |
| --- | --- |
| Two writers with same email in one DC | Conditional create lets only one request win |
| Two writers with same email from two DCs | If global uniqueness is required, policy must coordinate across full scope |
| Retry with same request ID | Return contracted result; emit no new side effects |
| Retry with same email but different user ID | Distinguish business conflict; do not treat as same request |
| One replica down, RF3 and local quorum | Two healthy replicas can satisfy if network/roles allow |
| Paxos quorum unreachable | Controlled error/timeout; do not assert applied=false with certainty |
| Home-writer failover to another DC | Prevent split-brain on the same key when using LOCAL_SERIAL |
| Read in remote DC right after local commit | May lag; must follow read visibility contract |
| Read model updated slowly by projector | Does not compromise uniqueness source, but UI must account for lag |
| High volume of requests for one email | Track CAS conflicts/hot-key latency; bound retries |

### 17.3. Controlling Timeouts and Post-Processing

The account creation API should return responses in three categories:

- **Created**: `[applied]=true`, workflow confirms success.
- **Already exists/conflict**: `[applied]=false`, after reconciling identity/request ID.
- **Unknown/pending verification**: timeout or network issue leaves outcome undetermined.

Never emit an "AccountCreated" event merely because a CQL request was dispatched; emit it only after proof the mutation succeeded, and use an outbox/deduplication to prevent duplicate side effects.

## 18. Hands-On: Testing Contention and Multi-Region Failures

### 18.1. Two-Writer Same-Key Test

With JUnit 5 and a healthy **test** cluster, send multiple registration requests with the same email but different user IDs. When there are no timeouts, exactly one conditional mutation is applied.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.junit.jupiter.api.Test;

class AccountLwtIntegrationTest {

    private AccountRegistrationDao dao;

    @Test
    void oneWinnerForSameEmail() {
        String email = "race-" + UUID.randomUUID()
            + "@example.test";

        ExecutorService pool = Executors.newFixedThreadPool(8);

        try {
            List<CompletableFuture<Boolean>> tasks =
                java.util.stream.IntStream.range(0, 8)
                    .mapToObj(i -> CompletableFuture.supplyAsync(
                        () -> dao.register(email, UUID.randomUUID()),
                        pool
                    ))
                    .toList();

            long appliedCount = tasks.stream()
                .map(CompletableFuture::join)
                .filter(Boolean::booleanValue)
                .count();

            assertEquals(1L, appliedCount);
        } finally {
            pool.shutdown();
        }
    }
}
~~~

**This is an integration test skeleton.** Before running, wire/inject `dao` connected to test Cassandra with the matching schema and ensure the test fixture does not already contain that email. If timeouts occur, do not treat exceptions as failed attempts just to assert one winner; reconcile actual state and unknown outcomes.

### 18.2. Testing Each CL Pair

Test in an authorized environment:

~~~text
Case A: regular=LOCAL_QUORUM, serial=LOCAL_SERIAL
Case B: regular=QUORUM,       serial=SERIAL
Case C: regular=LOCAL_ONE,    serial=LOCAL_SERIAL
~~~

Compare:

1. `[applied]=true` and `false` rates under high contention.
2. p50/p95/p99 and timeouts when a replica is slow/down.
3. Regular reads `LOCAL_ONE` vs `LOCAL_QUORUM` right after CAS.
4. Impact of retries/bounded backoff on request rate.
5. Resource usage on replicas and coordinator.
6. Version state under concurrent updates to the same row.
7. Stability of the response contract during network failures.

Do not benchmark by generating a fresh key per request and declaring LWT "has no contention": that is a completely different workload.

### 18.3. Multi-DC Testing

A real two-DC test should cover:

- Writer A in dc1 and writer B in dc2 for the same email.
- `LOCAL_SERIAL` in both regions to observe scope **limits**, not as proof of cluster-wide uniqueness.
- `SERIAL` when the invariant requires global conditional ordering.
- Cross-DC network latency and partitions, and coordinator/node failures.
- Regular learn phase timing out after part of Paxos already progressed.
- Serial/regular reads from both DCs after a successful write.
- Shifting writer ownership during failover and verifying split-brain prevention.
- Retrying with the same request ID when the write outcome is unknown.
- CAS conflict counts and tail latency in the scenarios above.
- A test unconditional write path to demonstrate why writer bypasses must be blocked.

A single-node test **cannot prove** `SERIAL`/`LOCAL_SERIAL` semantics in a multi-DC topology.

## 19. Operations Runbook When LWT Misbehaves

### 19.1. When [applied]=false Spikes

1. Check whether clients are retrying the same request ID or users are genuinely contending on the same key.
2. Verify code normalizes emails / primary key identifiers consistently.
3. For versioned CAS, check whether writers are reading stale versions for extended periods.
4. Identify hot keys and partition request distribution.
5. Distinguish legitimate business conflicts (HTTP 409) from state-flow bugs.
6. Cap retries; do not increase concurrency when contention is already high.
7. Record metrics and business impact while avoiding excessive PII logging.

### 19.2. When LWTs Time Out or Are Unavailable

- Inspect the **effective** regular CL and serial CL on the statement/profile.
- Check keyspace RF, driver local DC, and node/rack availability.
- Check WAN latency if `SERIAL` coordinates across multiple DCs.
- Classify driver request timeouts, server/Paxos timeouts, unavailable errors, and network errors.
- Check whether the request already applied using row/version/request ID per workflow.
- Inspect driver retries/speculative attempts and in-flight counts.
- Never silently switch `SERIAL` to `LOCAL_SERIAL` when a global invariant is required.
- Never blindly raise timeouts to mask hot keys or unmet quorums.

### 19.3. When Regular Reads See Stale Data

Check:

1. Do read CL and write/learn CL match the contract?
2. Are reads and writes hitting the same DC or different DCs?
3. Did the LWT return `[applied]=true` or have an unknown outcome?
4. Is there a non-CAS writer or an unusual custom timestamp?
5. Is this truly **the same table** or a read-model table updated asynchronously by a projector?
6. Is a serial read needed for that specific business check?
7. Does replication/projection lag exceed acceptable bounds?

Do not bump the writer's serial CL and assume every dashboard across all DCs now sees a global snapshot.

### 19.4. When p99 Spikes

~~~text
1. Check HTTP p99 and per-key request volume.
2. Check applied=false, CAS timeouts, and retries.
3. Check replica and local DC health/RF.
4. If multi-DC SERIAL: inspect WAN latency and network jitter.
5. Check driver pool, in-flight requests, and speculative attempts.
6. Check Cassandra CPU/GC/disk I/O/compaction.
7. Shed non-essential load and throttle contention.
8. Change CL policies only after understanding correctness impact.
~~~

## 20. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "`LOCAL_QUORUM` automatically turns read-then-write into CAS." | Only conditional mutations via LWT enforce atomic conditions. |
| "`SERIAL` and `QUORUM` are the same property." | One is serial/Paxos CL; the other is regular CL. |
| "`LOCAL_SERIAL` guarantees worldwide uniqueness." | Its scope is local; multi-DC writers need wider coordination or home routing. |
| "Setting serial CL alone is enough without `IF`." | Without `IF`, there is no conditional mutation. |
| "A successful LWT means every DC already sees it." | Read visibility depends on regular CL, placement, and replication. |
| "`LOCAL_ONE` after CAS will always read the new version." | Reading from an un-updated replica can return stale values. |
| "`applied=false` is always an infrastructure error." | A failed condition is a normal outcome under contention. |
| "A timeout means the CAS definitely did not succeed." | The mutation may have already been applied. |
| "Spring Data `@Version` just increments a long." | Optimistic locking uses LWT/conditional CQL. |
| "Every `repository.save` uses CAS." | Requires `@Version`/conditional APIs and proper mapping. |
| "A higher version automatically wins in a regular `UPDATE`." | Cassandra resolves conflicts by write timestamps, not version comparison. |
| "LWT is equivalent to cross-table transactions." | Multi-table/multi-system invariants require dedicated workflows. |
| "`SERIAL` on all `SELECT`s is both fast and safe." | Serial reads add overhead; use only when needed. |
| "Writing at strong consistency eliminates all CAS conflicts." | Business conflicts still occur and must be handled. |
| "No need to test network partitions." | `SERIAL`/`LOCAL_SERIAL` depend on topology and coordination scope. |
| "Raising timeouts fixes hot keys." | You need writer coordination and reduced contention. |
| "LWT gives exactly-once across email and brokers." | You still need idempotency and outbox/reconciliation. |
| "You can freely mix CAS with unconditional upserts." | Writers bypassing conditions can break invariants. |

## 21. Self-Check Questions

**Question 1.** Why does `SELECT` at `LOCAL_QUORUM` followed by a regular `INSERT` still have a race?

*Hint:* Two requests can both read the non-existent state before either writes.

**Question 2.** Which two phases of LWT do regular CL and serial CL govern?

*Answer:* Regular governs apply/learn and visibility; serial governs Paxos/conditional ordering.

**Question 3.** With RF=3 in a single DC, how many replicas does `LOCAL_QUORUM` require?

*Answer:* Two replicas under healthy topology assumptions.

**Question 4.** When can `LOCAL_SERIAL` be sufficient?

*Hint:* Writers for the same invariant are restricted to one authoritative DC and failover is controlled.

**Question 5.** Why do two `LOCAL_SERIAL`s in dc1/dc2 not provide a cluster-wide linearizability guarantee?

*Hint:* Local Paxos phases do not coordinate across the full replication scope.

**Question 6.** Does `[applied]=false` mean timeout?

*Answer:* No, it means the condition was not met.

**Question 7.** Does a timeout after `INSERT IF NOT EXISTS` prove the row was not created?

*Answer:* No; verify by primary key/request ID.

**Question 8.** Does `setSerialConsistencyLevel` on an `INSERT` without `IF` create a CAS?

*Answer:* No.

**Question 9.** What mechanism does Spring Data `@Version` use?

*Answer:* Optimistic locking via LWT/conditional statements.

**Question 10.** After a conditional write in dc1 at regular `LOCAL_QUORUM`, is a `LOCAL_ONE` read in dc2 guaranteed to see it immediately?

*Answer:* No.

**Question 11.** Why can a regular `UPDATE` writer break a version invariant?

*Hint:* It does not participate in the CAS condition.

**Question 12.** Which workload must you benchmark to understand CAS contention?

*Hint:* Many concurrent requests hitting the same primary key, not only distinct keys.

**Question 13.** In Java Driver 4.x, what are the enum constant names?

*Answer:* `DefaultConsistencyLevel.LOCAL_SERIAL` and `DefaultConsistencyLevel.LOCAL_QUORUM`.

**Question 14.** Why can `SERIAL` increase latency in multi-DC setups?

*Hint:* It must coordinate quorums/replicas across a wider scope, potentially spanning WAN links.

## 22. Production Deployment Checklist

- **Invariant:** Define uniqueness/transition rules and the exact key scope to protect.
- **Schema:** Proper primary key so competing writers hit the same partition/row.
- **Conditional CQL:** Use `IF NOT EXISTS` or `IF version/status = ...`; never rely on read-then-write.
- **Regular CL:** Choose based on RF, topology, and read-after-write contracts.
- **Serial CL:** `LOCAL_SERIAL` for authoritative local scope; `SERIAL` for replication-wide conditional coordination when needed.
- **Multi-DC:** Routing/failover strategy in place; prevent split-brain writers if using local protection only.
- **Driver:** Use `DefaultConsistencyLevel`, distinguish both setters, and check profile overrides.
- **Spring Data:** Proper `@Version` mapping; pass `QueryOptions` where supported by the API.
- **Responses:** Interpret `[applied]=true/false` and timeouts differently.
- **Retries:** Idempotency keys, bounded backoff, no duplicate side effects.
- **Read semantics:** Regular reads are not automatically serial reads; verify DC/CL.
- **Contention:** Measure hot-key QPS, CAS conflicts, and p95/p99.
- **Quorum failures:** Test node downs, network partitions, WAN latency, and failover.
- **Writer safety:** Prevent unconditional upserts from bypassing LWT on invariant-protected fields.
- **Read models:** Synchronize denormalized tables, event brokers, and emails via explicit workflows.
- **Observability:** CAS applied rate, timeouts, retries, pools, replicas, RF/DC, and minimal logs.
- **CQL correctness:** Never confuse write timestamps with business versions or LWT.
- **Rollback:** Feature flags, traffic/contention throttling; never lower consistency blindly.
- **Do not run STEP_6 at this stage:** In-depth content QA will be performed in a later stage of the workflow.

## References

- [Apache Cassandra — Lightweight Transactions/Guarantees](https://cassandra.apache.org/doc/latest/cassandra/architecture/guarantees.html): Paxos, linearizability, and LWT limits.
- [Apache Cassandra — cqlsh Consistency](https://cassandra.apache.org/doc/stable/cassandra/managing/tools/cqlsh.html): `CONSISTENCY` and `SERIAL CONSISTENCY`.
- [Apache Cassandra — CQL Reference](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/index.html): conditional INSERT/UPDATE/DELETE.
- [Java Driver 4.x — Statement API](https://docs.datastax.com/en/latest-java-driver-api/com/datastax/oss/driver/api/core/cql/Statement.html): setting regular/serial consistency and immutable statements.
- [Java Driver 4.x — Reference Configuration](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/configuration/reference/): `basic.request.consistency` / `serial-consistency`.
- [Spring Data Cassandra — Optimistic Locking](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html): `@Version` and LWT.
- [Spring Data Cassandra — QueryOptions Builder](https://docs.spring.io/spring-data/cassandra/reference/api/java/org/springframework/data/cassandra/core/cql/QueryOptions.QueryOptionsBuilder.html): regular CL and serial CL via Spring Data.

## Conclusion

**LWT uses two consistency levels for two distinct responsibilities.** **Serial consistency** (`SERIAL` / `LOCAL_SERIAL`) governs the Paxos scope for evaluating conditions; **regular consistency** (`LOCAL_QUORUM`, `QUORUM`, `LOCAL_ONE`...) governs acknowledgment in the apply/learn phase and visibility for regular reads. Setting serial CL does not create CAS if the CQL lacks `IF`, and raising regular CL does not eliminate read-then-write races.

In **SPRING_DATA_CASSANDRA**, choose CL pairs based on **business invariants, replication factor, and writer/reader placement**. With a single home DC, `LOCAL_SERIAL + LOCAL_QUORUM` can be considered; with multiple DCs writing the same key under global linearizability, consider `SERIAL` alongside an appropriate read/failover strategy. Spring Data `@Version`, Java Driver `BoundStatement`, and conditional CQL are implementation tools, not automatic multi-table transactions or exactly-once guarantees. Testing contention, timeouts, network partitions, idempotency, and observability is what makes consistency choices dependable in distributed Cassandra.
