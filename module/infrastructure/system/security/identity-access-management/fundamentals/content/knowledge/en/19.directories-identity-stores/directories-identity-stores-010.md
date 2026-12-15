# Read replica

## 1. What role does a read replica play in an identity store?

A read replica is a data copy maintained from a write source or update stream to serve read queries. In IAM, replicas can help offload lookups for profiles, groups, attributes, and identity facts, while bringing read points closer to applications.

For example, an enterprise has a central identity store with multiple applications looking up user information. If all queries hit a single node, read load can impact writing account or membership changes. Some queries can be routed to replicas, yet the system must know how stale data a given query is allowed to use.

Suppose an administrator suspended Lan on the write source. The replica has not yet applied the change and still returns `accountEnabled=true`. If the authentication service uses that result as current state, Lan can continue passing a check the administrator just intended to block. A read optimization has become an access revocation problem.

Therefore, the critical question is: **which consistency guarantee does this read require, and can the selected node satisfy it?** Classifying a SQL statement merely as `SELECT` does not answer that question.

After this lesson, learners should be able to:

- Distinguish replicas from caches, backups, and other fallback points.
- Explain replication lag and the risks of stale identity data.
- Choose read strategies for profile display, security checks, and just-written flows.
- Understand limits of synchronous replication, sticky routing, and replication progress positions.
- Read a Java example routing read sources by consistency contract.
- Design monitoring and verification of permission revocation across read points.

The topologies, time thresholds, and source code in this lesson are hypothetical examples. Properties of PostgreSQL or OpenLDAP are cited with separate sources; do not project them onto every database engine.

## 2. Concepts to distinguish

| Concept | Primary purpose | What must not be assumed |
| --- | --- | --- |
| Authoritative source | Decides which facts are official within a scope | Always the same server for every attribute |
| Primary or writer in single-writer model | Accepts writes per chosen topology | Every read on primary is always fresh if using stale caches or snapshots |
| Read replica | Serves reads from replicated data | Data already reflects every latest write |
| Standby eligible for failover | Can take over service role after outage per procedure | Every replica is permitted or qualified for promotion |
| Cache | Reuses previously read results or objects | Shares the same consistency mechanism as database replication |
| Backup | Restores to a saved state | Is a direct read point or skips freshness checks |
| Dedicated read model | Optimizes data for a query type | Preserves all fields and transaction boundaries of source |

A replica can simultaneously be a standby, yet the two roles have different operational conditions. A node intended for slow reporting or filtered data may be unsuitable to replace the identity store's writer.

The single-primary model in this lesson is a common case for analysis. Directories may also use multiple providers accepting writes. With that topology, one must also understand conflict rules, authority scope, and sync progress across sources; one cannot arbitrarily call one node "the truth" for every change.

## 3. A typical read/write topology

```mermaid
flowchart TD
    M[Identity administration and provisioning] -->|writes| P[Identity store writer]
    P -->|replication stream| R1[Read replica 1]
    P -->|replication stream| R2[Read replica 2]
    A[IdP or application] --> Q[Read-source router per consistency requirement]
    Q -->|reads needing authoritative source| P
    Q -->|reads eligible for replica| R1
    Q -->|reads eligible for replica| R2
    Q --> H[Node, progress, and timeout monitoring]
```

The writer receives changes such as account suspension, membership removal, or attribute updates. Replicas receive and apply those changes through product mechanisms.

Replication pipelines typically have distinct milestones:

```text
write committed at source
    -> change data sent
    -> replica receives
    -> replica durably stores per config
    -> replica applies
    -> new query snapshots see the change
```

Do not conflate "received" with "visible in queries." If a replica received logs yet has not applied them, queries may still return old state. A transaction holding an old snapshot may also not see new writes even after the node applied further data.

PostgreSQL describes hot standby as the ability to run read-only queries while in standby or recovery mode. Data arrives from the primary and is replayed after some delay; replayed changes appear to appropriately new snapshots. Hence the same query on primary and standby can return different results. [Source: PostgreSQL — Hot Standby](https://www.postgresql.org/docs/current/hot-standby.html).

## 4. Benefits of replicas and practical limits

### 4.1. Offloading reads

Profile queries, user searches, or reports can consume significant CPU, I/O, and connections. Shifting eligible queries to replicas reduces contention with write flows.

However, adding replicas does not scale every resource linearly. The source still serves replication, replicas still apply writes, and components like networks, connection pools, or directory adapters can become bottlenecks.

A heavy query on a replica can also contend for resources with applying changes. In some standby mechanisms, queries can even be canceled when conflicting with recovery. PostgreSQL explicitly documents conflicts that can lead to query cancellation or session termination on hot standby. [Source: PostgreSQL — Handling Query Conflicts](https://www.postgresql.org/docs/current/hot-standby.html#HOT-STANDBY-CONFLICT).

### 4.2. Bringing read points closer to applications

A replica near a deployment region can cut network latency for a lookup. In exchange, cross-region replication links can raise update lag and add failure states to handle.

Fast response does not mean fresh conclusion. A replica answering in 5 ms while lagging one minute may be unfit for account suspension decisions, despite better HTTP latency.

### 4.3. Increasing operational options

Replicas can assist maintenance or a designed role-transition plan. Yet backups, failover, and read serving do not replace each other automatically. One must know which node is promoted, which data risks missing replication, and how applications update routing.

In PostgreSQL, asynchronous log shipping has a window of losing transactions not yet shipped to standby during catastrophic primary loss. This directly affects standby selection after an incident. [Source: PostgreSQL — Log-Shipping Standby Servers](https://www.postgresql.org/docs/current/warm-standby.html).

## 5. What security significance does replication lag have?

### 5.1. Account revocation example

```text
09:00:00.000  Writer commits Lan's suspension.
09:00:00.100  Replica still returns pre-change state.
09:00:00.200  A request uses replica to check if Lan is active.
09:00:02.000  Replica applies suspension change.
```

If policy accepts stale data at the third timestamp, the request can pass before the change reaches the replica. Two seconds is illustrative, not a fixed lag for any technology.

### 5.2. Granting vs. revoking permissions have different impacts

| Source change | What stale data can cause | Consequence in IAM |
| --- | --- | --- |
| Adding allowing group | Replica does not yet see new group | Wrongly denying someone just granted access |
| Removing allowing group | Replica still sees old membership | Continuing to allow beyond intended time |
| Adding restricting group | Replica does not yet see restriction | Missing a constraint or explicit deny |
| Suspending account | Replica still returns active | Bypassing principal blocking condition |
| Changing credential | Replica holds old fact | May accept old factor or reject new factor depending on design |
| Revoking session or token in store | Replica does not yet see revocation | Old access context continues being accepted |

One should not say stale data only causes under-provisioning and is therefore always safe. With revocations or restricting attributes, the result can be over-provisioning.

### 5.3. A flow named "read" may still need an atomic write

Checking a one-time code, refresh token rotation, reuse detection, or updating counters often requires conditional state transitions. Reading a replica and writing to the writer in a later step can create race conditions or use stale state.

A `readOnly=true` annotation or HTTP GET endpoint does not by itself prove a business flow qualifies for replica reads. One must inspect the invariants to maintain, including whether checking and updating must sit inside one transaction.

## 6. Choosing consistency guarantees per read

### 6.1. Common contracts

| Contract | Desired meaning | Example use in this lesson |
| --- | --- | --- |
| Eventual read | Accepts replica may lag and will converge per system conditions | Displaying a profile label not used for granting permissions |
| Bounded staleness | Guarantees facts are no older than a defined limit | A lookup whose policy permits bounded delay |
| Read-your-writes | Subsequent read sees at least changes just written in related flow | Verification screen after updating membership |
| Monotonic reads | Flow does not regress to a state older than already seen | Switching across replicas while maintaining minimum progress |
| Authoritative read | Uses authoritative source read path per suitable contract | Sensitive principal checks by design |

These are goals that must be realized; naming an enum does not supply the guarantee. Nor is there one universal level fit for every IAM fact.

### 6.2. Do not equate read time with data age

An application receiving a response at 09:05 does not mean the replica caught up with the source to 09:05. Attaching `observedAt=now` to a row fetched from a replica records only the read timestamp, not proof of the latest synchronization.

A limit of "data lagging at most 5 seconds" needs evidence of progress relative to the source or a mechanism the system actually guarantees. Application liveness heartbeats, query duration, or cache TTLs do not supply that evidence.

When the source generates no writes, time since the last replayed transaction can climb even though the replica is caught up. Conversely, a replica steadily chewing through a huge backlog can still answer heartbeats cleanly. Metrics must be interpreted accurately.

### 6.3. Classifying IAM workloads

| Read | Choice in hypothetical design | Reason |
| --- | --- | --- |
| User list for info screen | May use replica per display contract | Brief discrepancies are not used for permission decisions |
| Show new name immediately after update | Writer or replica past write position | Requires read-your-writes |
| Check suspended account for sensitive flow | Path with guarantee meeting revocation requirements | Stale result can over-provision |
| Read membership to grant admin rights | Sufficiently fresh source and complete data per policy | More needed than group existing on one replica |
| Analytics report permitted to lag | Replica or dedicated read model | Need to bound load and protect report data |
| Confirm outcome of just-executed revocation | Read past confirmed commit position and check enforcement points | Source success does not prove everywhere applied it |

Even when reading the writer, applications may still use roles from stale tokens or stale policy caches. The entire decision chain must be checked, not just one query's datasource.

## 7. Read-your-writes and replication progress positions

### 7.1. Tying reads to committed changes

An update flow can return a progress position after a successful write:

```text
Writer commits membership change at position K.
Subsequent read requires data visible at least through K.

If replica satisfies:
    read from replica per proven contract.
If not satisfied within allowed wait budget:
    use authoritative path or report inability to satisfy.
```

Position K must come from a managed source and carry commit-related semantics. A browser-set timestamp or a counter detached from transactions is insufficient as evidence.

A progress position can be a log position, revision, or consistency token provided by the product. Do not directly compare numbers from two different sources, shards, or recovery histories unless the contract allows it.

### 7.2. A minimum position does not mean every later change is visible

If a replica passed position K of a permission grant at 09:00, that does not prove it has seen the revocation at 09:01. Read-your-writes is a guarantee relative to a known change, not an assertion that the replica is always at the system's latest global state.

When using a lower bound to protect sensitive flows, know where that lower bound is updated from and whether it covers the event that must be reflected. Keeping an old position in a session forever does not yield immediate revocation.

### 7.3. Sticky routing has finite scope of effect

After writing, a system can pin a read flow to the writer for a period or until replicas qualify. That helps read back changes made by that same flow.

However, an administrator may revoke Lan's permissions in another flow. Sticky routing for Lan's browser does not automatically know about that event. Simply sleeping a fixed duration and returning to replicas also does not guarantee data arrived during abnormal network or replay delays.

### 7.4. Must verify the exact node and snapshot

An implementation bug:

```text
Check replica R1 is past K.
Return connection to pool.
Execute identity query on replica R2 not yet past K.
```

The result no longer holds the checked guarantee. Adapters must bind the check and read to the same serving point, same data history, and appropriate snapshot rules.

Similarly, a transaction holding a snapshot prior to K may not see changes even if a node-level metric passed K. Waiting for replay must tie into how read snapshots are created per database engine characteristics.

## 8. Synchronous replication does not automatically make every replica strongly consistent

The word synchronous can refer to different wait levels: waiting for receive, waiting for disk flush, or waiting for apply. One must read the exact product and configuration contract.

In PostgreSQL, when synchronous standbys are configured, `synchronous_commit=on` waits for WAL to flush on corresponding synchronous standbys; `remote_apply` waits for commits to be applied so they become visible to queries on those standbys. That is the difference between durability and read visibility. [Source: PostgreSQL — synchronous_commit](https://www.postgresql.org/docs/current/runtime-config-wal.html#GUC-SYNCHRONOUS-COMMIT).

Do not infer from that example that:

- Every replica in the pool is a synchronous standby that confirmed the transaction.
- Already-open old snapshots will update automatically.
- All caches, tokens, or downstream directories also already reflect the change.
- Any configuration containing the word synchronous always meets every application revocation requirement.

Waiting for synchronous replicas also impacts write latency and behavior when involved nodes are unavailable. Choices must align with required guarantees and operational realities rather than flipping one setting and declaring the architecture completely consistent.

## 9. Read replicas in directories and identity projections

### 9.1. A replica may hold only partial data

Not every copy holds the entire tree or every attribute. OpenLDAP syncrepl supports consumers holding partial DIT replicas; scope can be restricted by base, scope, filter, attribute list, and replication account permissions. The documentation also distinguishes provider and consumer instead of assuming a fixed single-writer topology for all cases. [Source: OpenLDAP 2.6 — Replication](https://www.openldap.org/doc/admin26/replication.html).

If a replica has only names and emails, absence of group membership must not be used to conclude the user belongs to no groups. If policies use restricting groups, missing data can even lead to granting wrong permissions.

A replica contract should state:

- Which objects and attributes are replicated?
- Are deletions, renames, and membership changes included?
- How are computed attributes reflected?
- Which data exists only on the provider or another system?
- Do service account read permissions trim results?

### 9.2. Projections can alter consistency boundaries

A system building a read model from events might update accounts first and memberships later. A read joining two tables at the target could observe two different source positions if the pipeline does not provide consistent snapshots.

For example:

```text
account status reflects the new change;
group memberships remain on the old version;
policy mappings come from a different cache.
```

No single `user.updatedAt` automatically proves all three parts are synchronized. Progress tracking of proper scope and contracts for combining facts are required.

### 9.3. Authoritative reads must be understood per fact

An application's identity store may be a copy from a directory; the directory in turn receives HR status from HR. Reading the application's primary database only avoids lag between that primary and its replicas, not the lag from HR to the application.

When setting revocation requirements, identify the event's originating source and intermediate layers. A critical decision should not be labeled "strong" merely because SQL ran on the writer of a downstream copy.

## 10. Java example: routing reads by consistency requirement

### 10.1. Illustrative model

The Java 17+ example uses a hypothetical identity store having a sequentially numbered journal within the same source and same history generation. The `sequence` number in code is not a representation of a PostgreSQL LSN; with real products, use types and comparisons supported by the adapter.

Three modes:

- `AUTHORITATIVE`: uses the authoritative read path per contract.
- `EVENTUAL`: allows reading potentially lagging replicas, for flows that permit it.
- `AT_LEAST_POSITION`: result must cover at least a managed position.

The mode is selected by server-side policy. Do not let clients switch a security check to `EVENTUAL` via a query parameter.

### 10.2. Data types and adapter contract

```java
import java.time.Duration;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;

enum ReadMode {
    AUTHORITATIVE,
    EVENTUAL,
    AT_LEAST_POSITION
}

record IdentityKey(String directoryId, UUID tenantId, String subjectId) {
    IdentityKey {
        Objects.requireNonNull(directoryId);
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(subjectId);
        if (directoryId.isBlank() || subjectId.isBlank()) {
            throw new IllegalArgumentException("Missing identity key");
        }
    }
}

record ReplicationPosition(String sourceId, String generation, long sequence) {
    ReplicationPosition {
        Objects.requireNonNull(sourceId);
        Objects.requireNonNull(generation);
        if (sourceId.isBlank() || generation.isBlank() || sequence < 0) {
            throw new IllegalArgumentException("Invalid replication position");
        }
    }
}

record ReadRequirement(ReadMode mode, Optional<ReplicationPosition> minimum) {
    ReadRequirement {
        Objects.requireNonNull(mode);
        Objects.requireNonNull(minimum);
        if ((mode == ReadMode.AT_LEAST_POSITION) != minimum.isPresent()) {
            throw new IllegalArgumentException("Invalid read requirement");
        }
    }
}

record IdentityView(IdentityKey key, boolean accountEnabled, Set<String> groupIds) {
    IdentityView {
        Objects.requireNonNull(key);
        groupIds = Set.copyOf(groupIds);
    }
}

record IdentityRead(
        IdentityView view,
        ReplicationPosition visibleThrough,
        boolean complete) {
    IdentityRead {
        Objects.requireNonNull(view);
        Objects.requireNonNull(visibleThrough);
    }
}

interface IdentityReadPort {
    // Must return data per current authoritative source contract.
    IdentityRead readAuthoritative(IdentityKey key);

    // Optional.empty when no replica satisfies within budget.
    // Adapter must bind visibleThrough to the exact data/snapshot returned.
    Optional<IdentityRead> readReplica(
            IdentityKey key,
            Optional<ReplicationPosition> minimum,
            Duration waitBudget);
}
```

`visibleThrough` is the adapter's commitment that returned data covers the journal through that position within the snapshot's scope. It is not an arbitrary value pulled from a health endpoint and attached to a query running elsewhere.

`complete` states the snapshot contains facts under `IdentityView`'s contract, not the entire enterprise's identity data. The adapter must distinguish genuinely empty data from data trimmed due to missing permissions or loading errors.

The example illustrates only existing objects. Not-found outcomes in real systems also need consistency semantics: a replica that has not received a new user does not prove the user does not exist at the source.

### 10.3. Do not downgrade consistency requirements when replicas lag

```java
final class ConsistentReadUnavailableException extends RuntimeException {
}

final class IdentityReadRouter {
    private static final Duration REPLICA_WAIT_BUDGET = Duration.ofMillis(50);
    private final IdentityReadPort port;

    IdentityReadRouter(IdentityReadPort port) {
        this.port = Objects.requireNonNull(port);
    }

    IdentityView read(IdentityKey key, ReadRequirement requirement) {
        Objects.requireNonNull(key);
        Objects.requireNonNull(requirement);

        if (requirement.mode() != ReadMode.AUTHORITATIVE) {
            Optional<IdentityRead> replica = port.readReplica(
                    key, requirement.minimum(), REPLICA_WAIT_BUDGET);
            if (replica.isPresent()
                    && satisfies(key, requirement, replica.get())) {
                return replica.get().view();
            }
        }

        IdentityRead authoritative = port.readAuthoritative(key);
        if (!satisfies(key, requirement, authoritative)) {
            throw new ConsistentReadUnavailableException();
        }
        return authoritative.view();
    }

    private boolean satisfies(
            IdentityKey key,
            ReadRequirement requirement,
            IdentityRead result) {
        if (!result.complete() || !key.equals(result.view().key())) {
            return false;
        }

        ReplicationPosition actual = result.visibleThrough();
        if (!key.directoryId().equals(actual.sourceId())) {
            return false;
        }

        return requirement.minimum().map(required ->
                required.sourceId().equals(actual.sourceId())
                && required.generation().equals(actual.generation())
                && actual.sequence() >= required.sequence()
        ).orElse(true);
    }
}
```

The 50 ms limit is an illustrative replica wait time choice, not a guaranteed revocation time. Adapters may return immediately when no replica qualifies. Overall request timeouts and load control must be designed separately.

If reading the authoritative source fails or cannot meet the position, the example does not return stale data to make the flow succeed. The API layer must handle the unavailable state appropriately rather than turning it into a conclusion that the user definitely does not exist or has permissions.

Exceptions from the adapter in the example propagate to the error-handling layer; there is no catch-all branch downgrading failures to eventual reads. Falling back for a specific infrastructure error must preserve the consistency requirement and distinguish it from wrong source, wrong context, or missing facts.

### 10.4. What the data types do not guarantee by themselves

`generation` helps the example reject comparing two different histories. After failover, adapters must know whether old positions remain meaningful and how to remap or reconfirm under the real mechanism. Do not alter generation strings to match just to make comparisons succeed.

`AT_LEAST_POSITION` only proves the requested lower bound. A result at a higher position might still not reflect a revocation that happened afterward. For actions requiring current authoritative state per contract, pick the right path from the start.

`IdentityView` is also not an authorization decision. Consumers still must check principal, action type, tenant, resource, credential or session state, and related policies. Consistently reading one fact does not make every other fact in the decision consistent.

## 11. Monitoring replicas: measuring the right meaning

### 11.1. Alive node differs from sufficiently fresh node

A replica can answer TCP, accept queries, and still lag far behind the source. Health checks for routing must distinguish at least:

- Do connections and queries work?
- Does the node have the right role and data source?
- Is it bootstrapping, recovering, or needing resync?
- How far has it received, and how far has it applied?
- Does it meet the position or limit needed for this read type?
- Are observation metrics themselves still sufficiently fresh?

Do not use a single `/health=UP` endpoint as proof that all security reads may use replicas.

### 11.2. PostgreSQL observation example

A read-only observation query can be:

```sql
SELECT
    pg_is_in_recovery() AS in_recovery,
    pg_last_wal_receive_lsn() AS received_lsn,
    pg_last_wal_replay_lsn() AS replayed_lsn,
    pg_last_xact_replay_timestamp() AS last_replayed_transaction_time;
```

These functions distinguish WAL positions received, replayed, and the timestamp of the last replayed transaction. Some results can be `NULL` depending on node role and state; do not convert `NULL` into zero lag. The last replay timestamp is not when the query just completed. [Source: PostgreSQL — Recovery Information Functions](https://www.postgresql.org/docs/current/functions-admin.html#FUNCTIONS-RECOVERY-CONTROL).

If the primary is idle and produces no new transactions, increasing time since the last replayed transaction does not necessarily mean the replica is falling behind. Source progress and sync status must be combined; do not simply compute `now - lastReplayTime` and call it all forms of replication lag.

The query above also creates no read-your-writes guarantee for a subsequent identity query on a different connection. Progress evidence for monitoring and evidence for read snapshots must be used within their proper scopes.

### 11.3. Metrics tied to IAM requirements

| Metric group | What to observe |
| --- | --- |
| Replication | Receive/apply gap, source, and history being followed |
| Read routing | How often replicas, writer, or unsatisfied reads occur |
| Freshness | How often reads miss positions or exceed policy limits |
| Revocation | Time from source event to enforcement points in scope |
| Load | Query latency, replay throughput, connections, and resources |
| Errors | Queries canceled by recovery, timeouts, disconnected replicas |
| Failover | Lost or changed positions, stale pools, old node still called |

Logs should record request ID, consistency requirement type, chosen node, and compared positions at appropriate detail. Do not log password hashes, tokens, or entire profiles just to investigate lag.

## 12. Fallback, failover, and load pressure

### 12.1. Falling back to the writer must tolerate the load

When multiple replicas fail to qualify, all requests shifting to the writer can overload the writer, impacting account revocations as well. Capacity, concurrency limits, timeouts, and controlled rejection must be planned.

Do not fix overload by lowering the consistency requirement of a security check. If no path satisfies the contract, the system must report inability to perform or apply a mode pre-designed for that exact action type.

Replicas dedicated to reporting may have different routing policies from replicas serving low-latency IAM. A long reporting query should not arbitrarily consume all resources needed to apply revocations.

### 12.2. Failover can cause a confirmed security change to vanish from data

In an asynchronous setup, the writer may have confirmed a revocation before a failure, yet the standby had not received or applied it. If the standby is promoted missing that change, post-failover state can regress to before the revocation.

For IAM, the impact is not just losing a profile update. It can make revoked credentials, sessions, or memberships appear valid again. HA plans must evaluate this data category when setting RPO and service-restoration conditions.

If a durable security journal or independent state source exists for reconciliation, the system needs a procedure to apply it before permitting related actions. Do not assume a higher revision on the new node proves it kept all revocations from the old history.

### 12.3. Role transition is more than swapping a hostname

Applications may hold connections to the old node, DNS may not have updated, and read-pool metadata may remain stale. Role detection, pool re-establishment, and fencing of the old writer are needed per system architecture.

Do not let both sides accept writes outside intended topology and call it higher availability. Split-brain can create conflicting identity histories that a simple sequence check cannot resolve.

### 12.4. A replica is another data copy that must be protected

Replicas may hold credential verifiers, personal data, and privileged groups identical to the source. Read-only does not mean readers are allowed to inspect every table or data file.

Application account permissions, replication permissions, encryption, backup protection, and node admin permissions must be managed by duty. Do not use a broad-privilege replication account as the application's profile lookup account.

For partial replicas, know the scope of replicated data and ensure policies do not demand excluded fields. For full replicas, restricting a service's query privileges still does not remove on-disk data from infrastructure administration scope.

## 13. Common implementation mistakes

| Practice | Possible error | Better design approach |
| --- | --- | --- |
| All SELECTs go to replicas | Suspension or revocation checks use stale data | Select source by business requirement |
| Node UP treated as sufficiently fresh | Replica is alive yet lags far behind | Check progress and eligibility conditions |
| Waiting a fixed time after write | Wait expires while replica still lags | Use positions or read authoritative path |
| Check R1, read R2 | Progress guarantee unbound from result | Bind node and snapshot |
| Assume synchronous means every node replayed | Reading replica outside confirmation set | Understand exact ack levels and routing |
| Stamp read time as sync time | Data age misreported | Track source progress and lineage |
| Treat not-found on replica as non-existent | Newly created user mishandled or duplicated | Handle absence per consistency contract |
| Primary read yet stale group token | Decision still misses revocation | Check entire fact chain |
| Compare revisions across histories post-failover | Wrongly concludes a change was seen | Namespaced positions and valid comparison history |
| Timeout falls back to stale allow | Infrastructure outage creates new access | Preserve security conditions on fallback |

A good routing layer cannot fix every error in the table if the adapter misreports completeness or the application omits consistency requirements. Contracts must be preserved end-to-end from business flow to query and result.

## 14. Verifying read replicas in IAM

| Test case | Observable outcome expected |
| --- | --- |
| Profile display via slightly lagging replica | Affects only functions permitted to lag |
| Suspend account then send new request | Security flow meets established revocation contract |
| Remove allowing group | Does not keep granting permissions past committed window |
| Add restricting group | Does not miss constraint by viewing only allowing groups |
| Read-your-writes with lagging replica | Bounded wait, switches to suitable source, or reports unavailable |
| Two replicas have different progress | Does not lose lower bound during load balancing |
| Transaction holds old snapshot | Does not attach fresh position to old snapshot data |
| Replica missing attributes or memberships | Does not treat partial set as complete data |
| Writer unavailable and replica too stale | No branch appears allowing access via stale data |
| Mass fallback | Writer maintains designed service level or rejects in a controlled way |
| Failover with unreplicated revocation write | Detects risk of lost change and applies recovery workflow |
| Cache retains context after replica catches up | Does not confuse fresh replica with fresh entire decision |

Tests inducing lag or faults must run in controlled test environments with synthetic data. Results must observe both read sources and API behaviors, session or token issuance, and side effects.

For revocation commitments, measure from defined source events to each enforcement point in scope. Do not measure only database update time or when a dashboard flips a label.

Not every verification test requires running a distributed cluster. Unit tests can verify routing and position handling; integration tests must check adapters, transactions, and real replication mechanisms to confirm guarantees unit tests cannot prove.

## 15. Practice exercises

### Scenario 1: Admin page is right, login still succeeds

Administrators see Lan suspended on a writer-reading screen, yet login requests using a replica still return active. Which layers need checking?

**Hint:** check datasource, lag, status caches, token contexts, and login flow revocation requirements. An accurate screen in one place does not prove all verifiers updated.

### Scenario 2: Read-only annotation causes wrong permission

A refresh-token check method is marked read-only so the router shifts it to a replica. Afterward, the method calls the writer to mark the token used. Why can classification by annotation be wrong?

**Hint:** the flow needs guarantees of checking and transitioning state appropriately, not just executing a read query. Stale replicas can miss used or revoked states.

### Scenario 3: Timestamp metric reports huge lag when system is idle

A dashboard subtracts the last replayed transaction time from current time and reports the replica is ten minutes behind. The primary had no writes during those ten minutes. Is there enough evidence to conclude the replica is lagging?

**Hint:** check source progress, applied progress, and timestamp meaning. Time since last transaction does not automatically equal missing data span.

### Scenario 4: Past grant position, revocation not yet seen

A client holds position K from yesterday's role grant. Today the role was revoked, yet the replica is only just past K. Does `replicaPosition >= K` guarantee current permissions?

**Hint:** an old lower bound only proves seeing at least the old position. Requirements or mechanisms matching the new revocation event are needed; do not treat read-your-writes as always latest.

### Scenario 5: Failover reactivates revoked credentials

A revocation was confirmed by the writer yet did not reach the standby before failure. After promotion, the credential reappears enabled. Which guarantees does this issue involve?

**Hint:** write durability, replication mode, RPO, promotion conditions, and security data reconciliation procedures. Fixing only read routing after failover does not recover lost transactions.

### Scenario 6: Replica has name and email but lacks groups

A partial directory replica returns user profiles missing the group attribute. The application concludes the person belongs to no restricting groups. Where is the flaw?

**Hint:** missing fields outside replication scope differ from the source confirming an empty membership set. Data contracts and completeness checks are needed before policy evaluation.

## 16. Questions to answer before using a replica for a read

1. Is this fact for display or for authentication, revocation, or authorization decisions?
2. What is the true authoritative source and what sync layers sit before this identity store?
3. How stale may the read be, and what evidence proves it?
4. Does it need to see a specific write or maintain monotonic progress across multiple reads?
5. Is the progress check bound to the exact node, history, and snapshot returning the result?
6. Does the replica have complete objects, attributes, and memberships for the policy?
7. When unsatisfied, how does fallback preserve guarantees and can the writer handle the load?
8. After failover, are confirmed security changes preserved and verified?

Read replicas are useful when read offloading pairs with a clear consistency contract. In IAM, stale data does not merely slow UI updates; it can prolong revoked permissions. Read-source selection must stem from the action's required guarantees and be verified at the exact enforcement points.
