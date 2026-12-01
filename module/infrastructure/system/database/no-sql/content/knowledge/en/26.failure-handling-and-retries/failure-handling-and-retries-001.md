# Distinguishing Request Errors, Connection Errors, Node Failures, and Partial Network Failures

A NoSQL write API can return an error because of an invalid payload, a changed record version, a reset TCP connection, a recently restarted node, or an interrupted network link between replicas. Even though the application may observe all of these as a **timeout**, **exception**, or **HTTP 5xx**, these scenarios have very different root causes, blast radii, and recovery paths.

For example, a purchase-count increment command may already have been executed by the database, while the response was lost. If the client immediately resends the increment without idempotency, the purchase count can increase twice. Conversely, a command rejected because `version` no longer matches requires **reading the new state and re-evaluating business logic**, rather than connecting to another replica and sending the same stale payload. A node that is unreachable from client A also does not prove that the node is dead: it may still be serving client B normally during a **partial network failure**.

In the **Database No SQL → Distributed Failures and Retries** chapter, this lesson establishes how to distinguish four failure classes:

1. **Request-level failure:** the request reaches the processing layer, but cannot or must not be executed given the current data, conditions, limits, or state.
2. **Connection-level failure:** a specific connection channel cannot be established, maintained, or used to exchange messages.
3. **Node-level failure:** a process or machine participating in the cluster stops serving, hangs, becomes overloaded, or loses the ability to fulfill its role.
4. **Partial network failure:** only certain paths, node pairs, zones, geographic regions, or traffic types experience loss, latency, or asymmetry; other parts may continue operating.

The most important point: **the error observed at the client does not by itself identify the root cause, nor does it determine the commit outcome**. Correct handling requires separating the **symptom layer**, **blast radius**, **operation status**, **consistency guarantees**, and **retry safety**.

> The examples for MongoDB, DynamoDB, Cassandra/ScyllaDB, and Redis illustrate the principles. Actual exception codes, retry labels, and retry policies can vary by SDK version, topology configuration, read/write concern, consistency level, and API. Always verify against the documentation of the deployed product before putting decisions into production.

## 1. A NoSQL command traverses multiple layers

Suppose an application wants to set an order's status:

```text
Client
  |
  v
HTTP/API gateway
  |
  v
Application service
  |
  v
Driver / connection pool
  |
  v
DNS / TLS / TCP / Network path
  |
  v
Router / Coordinator / Leader
  |
  +-- Replica 1
  +-- Replica 2
  +-- Replica 3
  |
  v
Storage / Commit / Replication protocol
```

A failure can appear at any point:

- JSON is missing a required field right at the API service.
- Conditional write is rejected because of a stale version.
- Driver cannot acquire a connection from the pool.
- DNS resolution fails.
- TCP connect times out to the target node.
- An active connection is reset mid-request.
- The server receives the command, but the process crashes before returning a result.
- The leader changes during commit.
- A replica fails to return an ACK due to a network partition.
- The coordinator commits, but the response back to the client is lost.

Therefore, the log line:

```text
java.net.SocketTimeoutException: Read timed out
```

only states that **an I/O wait exceeded the configured timeout**; it does not prove that the data was not written, that the node is dead, or which packet was lost.

## 2. Comparison table of the four failure classes

| Class | Failing component | Common symptoms | First question |
| --- | --- | --- | --- |
| **Request-level failure** | An operation and its business/validation/capacity conditions | Validation failed, version conflict, conditional check failed, quota exceeded | Is the request valid, and is it still valid against the new state? |
| **Connection-level failure** | Client↔server channel, socket, pool, TLS, DNS | Connection refused/reset, TLS handshake failure, connect timeout, broken pipe | Did the request reach the server, and could it have committed? |
| **Node-level failure** | A process, machine, or cluster participant | Node down, process crash, OOM, disk full, leader unavailable | Does the node still hold its role/quorum, and what are the data and commit state? |
| **Partial network failure** | A subset of paths between participants | One AZ cannot reach another AZ, one-way packet loss, cross-Region timeout | Which parties can still communicate, who holds authority/quorum, and is there split-brain? |

The four classes **are not causally mutually exclusive**. An overloaded node can cause connection timeouts; a network partition makes the driver mark a node "unreachable"; packet loss causes the server to return a quorum error for a valid request. Classification must distinguish the **observed symptom** from the **verified root cause**.

## 3. Use three axes instead of a single "DB error" label

A useful incident report should classify along at least three axes.

**Axis A – Where the error is observed:**

```text
Application validation
Driver / transport
Database coordinator
Replica / storage
Cluster network / topology
External dependency
```

**Axis B – Write outcome state:**

```text
DEFINITELY_NOT_APPLIED
APPLIED_AND_ACKNOWLEDGED
COMMIT_OUTCOME_UNKNOWN
BUSINESS_CONDITION_REJECTED
```

**Axis C – Blast radius:**

```text
One operation
One connection
One node
One partition / shard
One availability zone
One region pair / cross-region link
Whole cluster / dependency
```

Example:

```yaml
observation:
  symptom: "socket read timeout"
  layer: "driver_transport"
  affectedScope: "one region pair"
  commitOutcome: "UNKNOWN"
  businessOperation: "reserve_inventory"
  operationId: "reserve-101"
  nextStep: "reconcile_by_operation_id"
```

An incident can only be handled safely by automation when these axes are sufficiently clear. If there is not enough information yet, **record `UNKNOWN` and collect more evidence** rather than guessing.

## 4. Request-level failure: the server may be right to reject

A **request-level failure** occurs when a request does not satisfy the contract or conditions for the database to perform the action. For example:

- A required field is missing or has the wrong type.
- `tenantId`/key is invalid, or the user lacks permission.
- The item/document exceeds the supported size limit.
- The query or expression has a syntax error.
- The update fails the `version = expected` condition.
- The order status is already `CANCELLED` and cannot transition to `PAID`.
- Uniqueness, constraint, or business invariant violation.
- Transaction aborted due to a serialization/write conflict.
- Request rejected due to quota, capacity, or overload.

Not every failure in this list shares the same retry policy. **Validation/authorization errors** usually cannot be cured by retrying. **Version conflicts** may require re-reading and recomputing if business rules allow. **Throttling** can often be retried with backoff if the operation is safe and within budget.

### Subclasses within request-level failures

| Subclass | Example | Direct retry with the same payload? |
| --- | --- | --- |
| **Invalid input** | Bad schema, parameters, key | No |
| **Authorization** | Missing permission/tenant mismatch | No; fix permissions or request |
| **Permanent business rejection** | Insufficient stock, order already closed | No |
| **Optimistic conflict** | CAS/version mismatch | Do not retry blindly; re-read and re-evaluate |
| **Transient transaction conflict** | Contention abort flagged as retryable by the engine | Allowed per protocol, bounded and idempotent |
| **Overload/rate limit** | Throttling/429/503 per API | Allowed with backoff/jitter and deadline |
| **Unknown commit result** | Timeout after sending write/commit | Check operationId/commit outcome first |

**The server returning an error** is not necessarily a system failure: sometimes the rejection itself is what guarantees data correctness.

## 5. Example of a request conflict caused by optimistic locking

Initially:

```json
{
  "orderId": "O-101",
  "status": "PENDING",
  "version": 7
}
```

Two writers read the same version 7:

```text
Writer A:
    update where version=7
    set status=PAID, version=8
    -> APPLIED

Writer B:
    update where version=7
    set status=CANCELLED, version=8
    -> CONDITION_NOT_MET
```

B did not lose network connectivity. The connection may be completely healthy. The database processed the request and correctly rejected it because the condition no longer holds.

If B retries by changing `expectedVersion` to 8 while keeping its old intent without evaluating the `PAID` state, it could unlawfully cancel an already paid order. The right approach:

```text
VERSION_CONFLICT
    -> read current state
    -> check if the state transition is still valid
    -> if no: BUSINESS_REJECTED
    -> if yes: recompute update and CAS with the new version
    -> bound attempts + deadline
```

**Retries are not for bypassing business invariant guards.**

## 6. What is a connection failure?

A **connection failure** concerns the data transport channel, not business logic. It can occur at different moments:

1. Before a connection exists.
2. After TCP connect, but before TLS/authentication.
3. While sending bytes.
4. After the server has received the request, but before the response.
5. While waiting for the response from the server.
6. When acquiring a connection from the pool, or when a connection has been idle too long.

Some symptoms:

```text
DNS lookup failed
TCP connection refused
Connect timeout
TLS handshake failed
Connection reset by peer
Broken pipe
EOF / unexpected connection close
Read timeout
Connection pool acquire timeout
```

Do not assume every symptom means "the network is broken." `Connection refused` may mean no listener is on that port; TLS handshake failures may stem from certificates or configuration; a pool timeout may result from the application exhausting its connections rather than packet loss.

## 7. Connect timeout and read timeout are different

### Connect timeout

The client has not finished opening a connection to the endpoint.

```text
Client                Server
  | ---- SYN ---->       ?
  | ... waiting ...
  | CONNECT_TIMEOUT
```

If no connection session existed to send the business command, **this specific command was not sent over this socket**. However, you still need to consider whether the SDK might have already sent the request over another connection/attempt, or whether a callback retry triggered a prior operation.

### Read timeout

The client established a connection and may have sent the request, but did not receive a complete response within the deadline:

```text
Client                   Server
  | ---- UPDATE ---->       |
  |                         | APPLY / COMMIT ?
  | <---- response ? ----   |
  | READ_TIMEOUT            |
```

**A read timeout does not tell you whether the server committed or not.** It can arise from a slow server, a coordinator waiting for quorum, an unresponsive replica, a dropped response packet on the network, or a client deadline that is too short.

### Pool acquire timeout

```text
50 worker threads
Connection pool size = 10
10 connections busy
40 requests waiting on pool

Request X:
    acquiring connection timed out -> POOL_TIMEOUT
```

Request X may **never have touched the database**. This is a local resource/concurrency limit and does not by itself prove a backend node is failing.

## 8. Does a connection reset prove the operation failed?

No.

Consider a timeline:

```text
T0: Client sends POST/UPDATE.
T1: Server reads full payload.
T2: Server commits write.
T3: Connection is reset before returning ACK.
T4: Client sees CONNECTION_RESET.
```

If the client immediately resends a command:

```text
INCREMENT balance by 1
```

the database may increment twice.

Conversely:

```text
T0: Client opens connection.
T1: Connection is reset before any request bytes are sent.
```

provided it is certain there was no prior attempt, the command was never received by the server on this connection. Both situations share the same **connection reset label**, yet the operation state is different.

**Retry decisions depend on the I/O phase and idempotency**, not on the exception name alone.

## 9. TCP ACK and database COMMIT ACK are not the same

Milestones:

```text
A. TCP handshake complete
B. Bytes written to client socket
C. TCP peer ACK receives bytes
D. Server processes request
E. Storage/transaction protocol commits
F. Server constructs success response
G. Client receives complete response
```

Having a TCP ACK at C **does not prove E happened**. Conversely, if the response is lost between F and G, E may have happened even though the client never sees the business ACK.

With TLS, load balancers, proxies, and connection multiplexing, there are additional buffering layers. A successful connection to a proxy does not prove the proxy forwarded the request to a storage node.

In operational observability, you should separate:

- **Transport established.**
- **Request accepted.**
- **Write applied locally.**
- **Commit/replication acknowledged per contract.**
- **Response delivered to client.**

These are distinct milestones with distinct guarantees.

## 10. Node failure: "unhealthy node" takes many forms

A **node failure** can be:

- Database process crash.
- Machine/VM/container stop.
- Node killed by OOM.
- Disk full or read-only filesystem.
- Long JVM GC pause making the node unresponsive.
- CPU saturation creating long queues.
- Storage I/O stalled.
- Node isolated due to configuration/credential issues.
- Node has lost leadership while clients still think it is the leader.
- A replica is bootstrapping/repairing and not ready yet.
- Coordinator is alive, but cannot reach quorum.

### Crash-stop, crash-recovery, and fail-slow

**Crash-stop:** the node halts execution and does not return in a single-run model.

**Crash-recovery:** the node stops and comes back, having to recover state/logs/ownership.

**Fail-slow:** the node still responds but abnormally slowly, easily causing tail latency and timeouts; this can be even more dangerous than a clean crash because requests keep pouring in.

A health endpoint can return `200 OK` even when disk writes are all timing out. Thus **process liveness** is not synonymous with **the ability to complete transactions per contract**.

## 11. One failed node does not mean the whole cluster must stop

Suppose three replicas store data for a partition:

```text
R1: healthy
R2: healthy
R3: process crashed
```

Some protocols can still complete requests if the remaining replicas form sufficient quorum/authority. Another system might need to wait for failover or lack enough replicas to satisfy a given consistency level.

Questions to ask:

- What is the RF/replica placement?
- Which read/write consistency level is required?
- Does the current leader still hold authority to serve?
- Is the quorum/term/lease valid?
- Does the request touch one or multiple partitions?
- Is the failed node holding a hot key or sole authority?
- Can traffic be routed to another node without silently weakening consistency?

Never assume "try another node" is always valid. Switching to a stale replica can return stale data; sending writes to an old leader can cause split-brain without fencing.

## 12. Partial network failure: a cluster does not simply divide into healthy and dead

In distributed systems, a **partial network failure** means only certain pairs/paths are affected.

Example:

```text
                 Region A
               /          \
          Node A1 ----- Node A2
                \         /
                 X       X  (cross-region failure)
                  \     /
                  Region B
                  Node B1 --- Node B2
```

It is possible that:

- Clients in A can still call A1/A2.
- Clients in B can still call B1/B2.
- A cannot replicate to B.
- A node still looks healthy to a local probe.
- Local read APIs keep serving, while strong cross-region writes are blocked.
- An eventual system continues accepting local writes and needs reconciliation later.

**Partial failure is a defining design property of distributed systems**, not an ultra-rare edge case to handle with `catch Exception` and retry.

## 13. One-way networks and asymmetric failures

Network paths do not necessarily fail symmetrically:

```text
A -> B: messages get through.
B -> A: responses are blocked.
```

Client A sends a write to B, B commits, yet A receives no response. A may mark B unreachable while B continues recording every request.

Or:

```text
Client C1 -> Node X: success.
Client C2 -> Node X: timeout.
Node X -> Node Y: success.
Node X -> Node Z: timeout.
```

A ping or TCP check from a **single vantage point** cannot deduce the entire connectivity graph. You need to probe **from the relevant zones/roles**, while correlating network telemetry and cluster membership.

Failure modes include:

- One-way packet loss.
- MTU/fragmentation causing large payloads to fail while small pings succeed.
- ACL/firewall blocking a port/protocol.
- DNS returning a different endpoint to one subset of clients.
- Load balancer routing traffic asymmetrically or to a subset of backends.
- NAT/connection tracking table exhaustion.
- Degraded inter-zone/inter-region links.
- Network jitter causing false timeouts that resemble node failures.

## 14. A slow network differs from a complete network partition

A network that has not lost connectivity but exhibits **spiking latency** can cause:

```text
Normal replica ACK: 5 ms
During brownout:   800 ms
Client timeout:    200 ms
```

The client observes near-continuous timeouts even though messages still arrive after 800 ms. This is why you must be careful with the phrase **"node dead"**: a timeout is only a **suspicion** signal from a failure detector.

If the system reacts by electing a new leader too quickly without fencing the old leader, it can create split-brain risk. If it reacts too slowly, availability drops. Consensus/leader protocols must balance timeouts with safety constraints, not merely increase retry counts.

## 15. Failure detectors: you cannot always know for sure that a node is dead

In an asynchronous network model, an unresponsive node may be:

1. Crashed.
2. In a GC pause.
3. Paused by the scheduler.
4. Sending/receiving messages slowly.
5. Experiencing a one-way network failure.
6. Throttled or storage-stalled.
7. Having its responses dropped.

No finite timeout can always distinguish these cases perfectly just by waiting for a message.

### Design implications

- Membership statuses like `SUSPECT`, `UNREACHABLE`, and `DOWN` are **observations/protocol states**, not absolute physical proof.
- Removing a node from a load balancer may improve latency, but it is not enough to guarantee that node cannot write.
- Leader fencing/term/epoch must be enforced at the authoritative resource.
- During recovery, an old node's data must be synchronized according to protocol rather than assuming all copies on it are up to date.

**Failure detectors help a system make progress; safety requires additional protocol guarantees.**

## 16. An overall decision flowchart

```mermaid
flowchart TD
    A[Client sees unsuccessful request] --> B{Response from application/DB layer?}
    B -->|Yes| C{What type of response?}
    C -->|Validation / authorization| D[Stop, fix input or permissions]
    C -->|Business / conditional conflict| E[Re-read state, re-evaluate business logic]
    C -->|Throttling / transient| F[Bounded retry, backoff and deadline]
    B -->|No / I/O error| G{Could request have reached server?}
    G -->|Definitely not sent| H[Retry if safe and within budget]
    G -->|Sent or unknown| I[COMMIT_OUTCOME_UNKNOWN]
    I --> J[Look up operationId, readback, or commit protocol]
    J --> K{Committed?}
    K -->|Yes| L[Return already-applied result]
    K -->|No or uncertain| M[Execute recovery per policy]
    E --> N{Intent still valid?}
    N -->|No| O[Business rejection]
    N -->|Yes| F
    H --> F
    F --> P[Pick right endpoint/authority, do not silently downgrade consistency]
    P --> Q[Next attempt]
```

This diagram is a mental model, not a universal algorithm for every SDK. In particular, **an unknown commit outcome must not be routed directly into a write-retry branch** without idempotency or an equivalent protocol.

## 17. Decision table by observed symptom

| Symptom | Possible class | What must be verified | Initial action |
| --- | --- | --- | --- |
| JSON/schema invalid | Request | Contract and payload | Stop, return clear error |
| Conditional check failed | Request | Version, status, uniqueness, business predicate | Re-read, do not retry blindly |
| 429/throttling | Request/overload | Capacity, tenant quota, server hint | Bounded backoff/jitter |
| DNS resolution error | Connection/config | DNS, resolver, endpoint | Limited retry or fix config |
| TCP connection refused | Connection/node/config | Listener, port, firewall, node health | Pick valid endpoint, investigate |
| Connect timeout | Connection/network/node | Reachability, SYN path, routing | Do not assume committed on unsent socket |
| Socket reset after write | Connection/network/node | OperationId, server logs | Outcome unknown |
| Read timeout | Multiple classes | Did server receive/commit? quorum? network? | Outcome unknown for writes |
| Node marked down | Node or partial network | Multi-vantage probes, disk/CPU/process | Failover per protocol |
| Missing replica ACK | Node/network/overload | Quorum/CL and role | Do not ACK commit without meeting condition |
| One AZ times out, other AZ healthy | Partial network/topology | Connectivity graph | Route if consistency contract permits |
| Minority partition returns unavailable | Partial network/quorum | Authority/quorum | Do not force writes to minority |
| Stale read after failover | Consistency/routing | Read mode, leader, replica lag | Use authoritative read path |

The goal is not to guess the exact root cause immediately from an exception, but to **avoid taking dangerous actions while the cause is still unknown**.

## 18. "No response" is a distinct state

A request with no response cannot be treated as **server rejected**. Three possible histories:

```text
H1: Request never reached the server.
H2: Request reached the server, but the server aborted.
H3: Request reached the server, committed, response was lost.
```

The client can observe the exact same symptom:

```text
TIMEOUT
```

Writing code like:

```text
catch TimeoutException:
    executeBusinessOperationAgain()
```

is unsafe under H3.

To handle this properly, you need an **idempotency key** or a transaction status inspection mechanism.

### Three outcome types to model in the API

```text
APPLIED:
    Completed per the API's guarantees.

REJECTED:
    Evidence exists that the operation was not applied.

UNKNOWN:
    Cannot yet prove whether it was applied or rejected.
```

Add `PENDING` if the request was **durably accepted into a workflow, but not yet business-committed**. `PENDING` is not a synonym for `APPLIED`.

## 19. Idempotency is the guardrail when retrying writes

A command:

```text
Reserve inventory for order O-100, quantity=2
```

needs a stable identifier:

```json
{
  "operationId": "reserve-O-100-line-1",
  "sku": "SKU-42",
  "quantity": 2
}
```

When a request times out, the client resends the **same operationId**, without generating a new ID.

An authoritative source must enforce:

```text
If operationId is already committed:
    return the prior outcome;
    do not deduct stock again.

If operationId does not exist yet:
    evaluate stock and business conditions;
    apply the update and save the operationId marker within an atomic scope.
```

If checking `operationId` and decrementing stock are **two non-atomic writes**, two concurrent requests can still both see "not yet processed" and deduct twice.

### Note on marker retention duration

If the idempotency marker TTL expires after 1 hour, yet the client can replay after 2 days, the system risks re-applying the old operation. Dedup state retention must match the **retry, replay, queue, and business uniqueness lifecycle**.

## 20. Is re-reading the record after a timeout enough?

Not always.

Suppose a client sends:

```text
INCREMENT counter by 1
```

After a timeout:

```text
Read counter = 101
```

The counter was previously 100. A value of 101 could be from this request committing, or it could be from **another client** incrementing it. Looking only at the current value does not prove the client's `operationId` was applied.

Similarly, when transferring money from A to B, a balance change could come from other transactions.

More reliable approaches:

- Look up the `operationId` record.
- Look up a ledger/event log with a unique business ID.
- Use a conditional insert/transaction marker.
- Use a retry protocol supported by the SDK/database for that operation.
- Only when the API has a deterministic contract should you infer outcome from a version/last-command token.

**State readback is different from operation outcome readback.**

## 21. Request-level transient conflict vs. connection retry

An optimistic conflict:

```text
CAS expectedVersion=7
-> CONDITION_FAILED
```

means the server processed it and knows for sure **the condition was not met**. The client needs to re-read the new state and recompute its intent.

A connection timeout:

```text
CAS expectedVersion=7
-> SOCKET_TIMEOUT
```

leaves it unknown whether the CAS applied. Even if the client re-reads and sees `version=8`, it needs to know whether that change came from its own operation.

Although both involve retries, the two paths must be separated:

```text
CONFIRMED_CONFLICT:
    re-read -> revalidate -> retry if domain permits.

UNKNOWN_OUTCOME:
    lookup operationId -> recover/return;
    do not blindly retry business effect.
```

Lumping both into a single `catch(Exception e) { retry(); }` is the root of many hard-to-reproduce distributed bugs.

## 22. Connection failure before sending the request: how safe is it?

If the client is certain it has not sent any request bytes and there were no prior attempts, retrying the operation carries lower risk.

Example:

```text
Acquire pool connection failed before dispatch.
```

However, "certain it was not sent" must rely on **SDK contract and instrumentation**, not just a stack trace. A library may:

- Retry internally before surfacing an error.
- Use pipelining or multiplexed connections.
- Send the request first and throw an exception during the response phase.
- Execute multiple calls for a single business operation.
- Use asynchronous callbacks and cancellation.

Therefore, when using a driver with an official retryable-writes mechanism, you must **understand its retry policy and actual attempt count**. Do not wrap multiple retry layers while assuming every attempt is still the first.

## 23. Quorum turns network failures into request errors

Suppose three replicas manage a key, and writes require a quorum condition per protocol.

```text
R1: reachable
R2: reachable
R3: network partition
```

The coordinator can obtain enough acknowledgments from R1/R2 if a quorum of two out of three is valid, so a request can succeed.

If only R1 is reachable:

```text
R1: reachable
R2: unreachable
R3: unreachable
```

the coordinator may return:

```text
UNAVAILABLE / NOT_ENOUGH_REPLICAS
```

This is a **request-level response** caused by **topology/network issues**. The database refuses to commit because it cannot satisfy the consistency level.

A proper strong-consistency system must not silently degrade from a quorum write to a local-only write while still returning `COMMITTED_QUORUM`.

### Do not apply quorum formulas mechanically

Quorum intersection is an important building block in certain designs, but it does not by itself prove linearizability. You must also account for leader/term, membership, concurrent writes, read barriers, replication ACK semantics, and transaction scope.

## 24. Partial network failure and split-brain

A hazard:

```text
Network partition:
    Group A cannot see Group B.

Node A:
    believes it is still the leader.
    continues accepting authoritative writes.

Node B:
    is elected as the new leader.
    also accepts authoritative writes.
```

If both are allowed to confirm conflicting writes, the system can enter **split-brain** and fail to merge into a single committed consistent history.

A correct protocol typically needs:

- Valid leader election/quorum.
- Term/epoch/fencing tokens.
- Storage/replicas rejecting writes from old leaders.
- Read paths honoring commit order.
- Official protocol-driven recovery/rollback.
- Safe client handling of redirects/retries.

**A health check saying "A is alive" does not prove A still holds leadership authority.** Failover and fencing solve a different problem from reopening a TCP connection.

## 25. One side of the network can serve while the other cannot

Suppose a 5-node cluster splits into groups of 3 and 2 across a network partition, and the protocol requires a majority.

```text
Group X: 3 nodes -> can hold majority authority.
Group Y: 2 nodes -> lacks majority.
```

If quorum/role assumptions hold:

- Group X can continue strong operations per protocol.
- Group Y must wait, route to X if a path exists, or return unavailable for operations requiring authority.
- Group Y may still serve **certain stale/cache reads** if the API contract permits.
- When the network recovers, nodes must catch up via log/repair protocols.

This is **partial availability**: part of the functionality or geography keeps serving, while another part degrades.

Never claim "the cluster is completely down" just because clients in Group Y see timeouts, and never claim "everything is healthy" just because Group X has successful traffic.

## 26. Distinguish client partitions from inter-replica partitions

Two network failure modes have different symptoms:

### Client cannot reach the database

```text
Client zone A --X--> DB cluster healthy
Client zone B ------> DB cluster healthy
```

Internally, the database still achieves quorum and serves zone B. This may be an issue between the client/network gateway and the service, rather than database replica divergence.

### Replica cannot reach another replica

```text
Client ------> Coordinator
                    |
                 R1--R2
                    X
                    R3
```

The client connects to the coordinator normally, yet transactions/reads may time out due to insufficient replica acknowledgments or an ongoing leader election.

**The client sees the same "request timed out" error, but the remediation differs**: the first case may need a routing/load-balancer/network fix; the second requires inspecting cluster membership, quorum, and consistency policy.

## 27. Why ping checks are not enough

`ping` or a TCP connect to one address only tests part of the path.

Scenarios:

- ICMP is blocked by a firewall, yet database TCP works.
- ICMP passes, yet the TLS port is blocked.
- Small packets pass, large packets fail due to MTU.
- The health endpoint responds fast, yet the data path disk is stalled.
- Client can reach the load balancer, backend cannot reach the leader.
- Replica A can reach B, yet B cannot reach A.
- Traffic routed through another region increases latency and causes quorum timeouts.

Measurements must combine:

```text
Client -> LB
Client -> database endpoint
Coordinator -> replicas
Replica -> replica
Node -> DNS/identity service
Application -> driver connection pool
```

All tests must run from the **actual source and destination** of the affected traffic, not just from an operator's laptop.

## 28. Timeouts must be layered

A single request has multiple timeouts:

```text
API total deadline
    |
    +-- connection pool acquire timeout
    +-- DNS/connect timeout
    +-- TLS handshake timeout
    +-- per-command/socket read timeout
    +-- server-side execution timeout
    +-- quorum/transaction timeout
    +-- retry backoff
```

If a lower layer has a longer timeout than the overall deadline, the request may be cancelled at the client while still running in the backend and producing an **unknown outcome**.

Example:

```text
HTTP deadline:              800 ms
Driver socket timeout:     2000 ms
Database commit completes:  900 ms
```

HTTP already returned a timeout after 800 ms, yet the database can still commit afterward. A fresh user retry from the frontend can cause a duplicate if there is no `operationId`.

You need to **propagate deadlines**, cap attempts, and define cancellation semantics. Client-side cancellation does not automatically roll back a commit that has already started on the server.

## 29. Multi-layer retries create load amplification

Suppose:

```text
API gateway retries:      3 attempts
Service retries:          3 attempts
Repository retries:       3 attempts
```

When nested attempts execute in full:

\[
3 \times 3 \times 3 = 27
\]

calls to the lower layer for **one** incoming request, before even counting internal driver retries.

When a node slows down due to a partial network issue, 27 attempts multiply connections, queues, CPU, and timeouts, potentially driving the system into a **retry storm**.

Good policy:

- One layer owns business retries.
- Driver retries are understood and counted within total attempts.
- Bound **maxAttempts** and **overall deadline**.
- Use capped exponential backoff and **jitter**.
- Enforce a per-service/per-tenant retry budget.
- Never retry validation/authorization errors.
- Never retry unknown commits with non-idempotent commands.
- Never immediately retry the same hot key in an unbounded loop.

## 30. Exponential backoff with jitter

A baseline formula:

\[
B_n = \min(B_{\max}, B_0 \times 2^n)
\]

where \(n=0\) for the first retry, \(B_0\) is the base delay, and \(B_{\max}\) is the cap.

**Full jitter**:

\[
D_n \sim U(0, B_n)
\]

Illustrative configuration example:

```yaml
retry:
  maxAttempts: 4
  totalDeadlineMs: 1500
  baseDelayMs: 40
  maxDelayMs: 400
  jitter: full
  retryBudget:
    enabled: true
```

If 200 clients all hit 503 simultaneously, waiting exactly 100 ms makes them retry in lockstep. Jitter spreads attempts across time.

### Notes

- Do not use backoff to ignore a permanent business conflict.
- If the response includes server-side hints such as `Retry-After`, factor them into the deadline.
- Stop waiting once the caller cancels.
- If not enough budget remains for a useful attempt, fail early.
- Compute delays safely against integer overflow when attempts are not tightly capped.

## 31. Failover is not the same as retry

**Retry:** replaying an operation per policy, possibly to the same endpoint or a new endpoint.

**Failover:** transferring serving authority, endpoint, replica, region, or leader per protocol when the old component no longer responds.

Example:

```text
Primary node P crashes.
Cluster elects primary Q.
Driver updates topology and routes writes to Q.
```

Here the driver may need to wait/re-establish connections and retry **supported commands**. However, failover does not automatically guarantee whether previous writes did or did not commit.

Specific concerns:

- A write before failover may have committed while its response was lost.
- Writes that did not satisfy the durability policy may be rolled back.
- Transaction commit outcomes may remain unknown.
- The old primary must be fenced.
- The new replica must hold up-to-date state before serving strong reads.
- Must idempotency records be recovered alongside business data?

**Switching nodes must never change the meaning of a business ACK.**

## 32. Node failure can create new hot keys after failover

Before:

```text
R1, R2, R3 distribute traffic.
```

After R2 leaves the cluster, traffic shifts onto R1/R3:

```text
R1: traffic increases
R3: traffic increases
```

If R1/R3 were already near capacity, they become fail-slow, causing further timeouts. A **cascading failure** can form:

```text
Node R2 down
   -> Load shifts to R1/R3
   -> p99 increases
   -> Clients retry
   -> QPS climbs further
   -> Pools/queues fill up
   -> R1/R3 time out
```

Therefore, saying "the cluster still has 2/3 nodes alive" requires measuring **N-1 capacity headroom**, not just node count.

Protective mechanisms:

- Admission control and load shedding.
- Bounded concurrency.
- Policy-driven adaptive timeouts/retry budgets.
- Throttling recovery/rebalance operations.
- Per-tenant/per-key rate limiting.
- Circuit breakers for degrading dependencies.
- Cache/fallback only when the correctness contract allows.

## 33. Partial outage and degraded mode

A NoSQL system can be designed with multiple service tiers:

```text
GET catalog:
    allows cached/stale up to 30 seconds.

GET inventory authoritative:
    must use a strongly consistent source.

POST reservation:
    returns CONFIRMED only when conditional commit succeeds.

POST draft:
    may accept PENDING_LOCAL, syncing later.

POST payment:
    never reports CHARGED while commit is undetermined.
```

When one region cannot reach authority:

- Catalog can still serve cached data with declared data age.
- Drafts can be saved as pending if durably persisted.
- Reservations/payments must wait, reject, or return an incomplete status.

Never silently switch a strong read to an eventual read while keeping the claim "latest data."

**Continued availability does not mean every API continues serving with the same guarantees.**

## 34. HTTP status codes and exceptions do not state root causes on their own

Examples:

```text
HTTP 400:
    likely invalid validation, do not retry.

HTTP 401/403:
    authorization/authentication; do not blindly retry.

HTTP 409/412:
    conflict/precondition fail; inspect state.

HTTP 429:
    quota/throttle; backoff allowed if operation is safe.

HTTP 500:
    multiple possibilities, need specific server error code.

HTTP 502/503/504:
    gateway/dependency issue; write outcome may be unknown.
```

These status codes are **general classification hints**; an API may use its own error envelope and not always follow the table above. For example, a 500 can happen **after commit** due to a response serialization failure.

You must use the error code/label from the SDK/database and the operation status to decide. Do not write:

```java
if (status >= 500) retry();
```

for every POST that writes money or inventory without idempotency.

## 35. MongoDB: request, connection, node, and partial network

The MongoDB driver monitors topology and selects an appropriate server. Different scenarios:

**Request-level:**

```javascript
const result = db.orders.updateOne(
  { tenantId: "T1", orderId: "O-100", version: 7 },
  { $set: { status: "PAID" }, $inc: { version: 1 } }
);

if (result.matchedCount === 0) {
  // A precondition did not match or the document does not exist.
  // Not a connection failure.
}
```

**Connection-level:** the driver cannot connect to the chosen node, socket resets, TLS/DNS fails, or the operation was sent but the response was lost.

**Node-level:** primary crash/stepdown, replica-set election, storage overload. The driver may need to select a new primary or wait for topology updates.

**Partial network:** the client can reach a secondary but not the primary, or one group of replicas cannot communicate with another group.

### Two critical transaction labels

- Some transaction errors carry **TransientTransactionError**, which may require re-running the transaction body per the driver protocol.
- **UnknownTransactionCommitResult** indicates the commit outcome is not clearly determined; you must handle commit retry/lookup per the API, rather than assuming the transaction did not commit.

These labels and semantics depend on the version and transaction API. **Do not emit payments or emails inside a transaction callback that the driver may automatically re-run** unless those side effects have idempotency mechanisms.

### Read/write concern

Read preference, read concern, and write concern are distinct. Finding a live secondary **does not mean** all reads/writes can be routed there while preserving data guarantees and primary-role semantics.

## 36. DynamoDB: conditional failure vs. service throttling

DynamoDB is a managed service; users generally do not manage individual storage nodes. Yet error classification remains essential.

**Conditional request-level:**

```text
UpdateItem
    ConditionExpression: version = :expected
    UpdateExpression: SET version = version + :one, status = :new

Result:
    ConditionalCheckFailed
```

The command was not applied due to the condition. You must re-read state and verify business rules, rather than blindly retrying with the old `expectedVersion`.

**Capacity/throttling:** the service or partition is rate-limited; the SDK can retry using a strategy with exponential backoff/jitter and bounds.

**Connection/network:** DNS, TLS, proxy, or SDK HTTP client timeout before/during/after sending the request.

**Partial network:** clients in one AZ/region cannot reach the service endpoint while clients elsewhere succeed; or multi-region setups carry their own replication/failover semantics.

### Do not infer write state from generic error codes

A `ValidationException` for a bad request is fundamentally different from an HTTP timeout after sending a write. For transactions, **client request token/idempotency behavior** must be used within its documented scope and lifetime. A timeout does not justify generating a new token and issuing the exact same business command without checking state.

### Global tables and cross-region

DynamoDB global tables have specific replication and conflict-resolution modes and semantics. Another Region's endpoint being available does not guarantee it has already seen the latest write from the previous Region. You must verify the global table mode, consistency guarantees, and business requirements before shifting reads/writes.

## 37. Cassandra and ScyllaDB: unavailable vs. timeout

In CQL wide-column systems, distinguish scenarios by consistency level and coordinator.

Example:

```sql
UPDATE inventory_by_sku
SET available = ?, version = ?
WHERE tenant_id = ? AND sku = ?
IF version = ?;
```

**Conditional result `[applied] = false`:** the condition did not match; this is not a socket error.

**Unavailable:** the coordinator determines at evaluation time per protocol that not enough replicas are available to meet the consistency level.

**Read/Write timeout:** the request may have been sent to replicas, yet not enough responses arrived before the deadline. The write outcome **may be unknown** if some replicas already applied the mutation.

**Node down:** a replica or coordinator is dead/not serving; the driver may select another node per its load-balancing policy.

**Partial network:** one coordinator cannot reach the required replica set, while another coordinator has a healthier path.

### Consistency level and LWT

- `ONE`, `QUORUM`, `LOCAL_QUORUM`, and other options have different scopes and guarantees.
- LWT involves consensus round-trips; a timeout can leave the outcome uncertain.
- A CQL batch does not automatically become a serializable transaction across multiple partitions.
- Hints, read repair, and anti-entropy are convergence mechanisms, not substitutes for the current request's commit guarantee.

A retry must never silently downgrade the consistency level just to "force the write through."

## 38. Redis: atomic commands can still lose responses

Redis provides a clear example of an unknown outcome:

```text
Client -> INCR counter
Redis -> increments from 100 to 101
Network -> response lost
Client -> timeout
```

If the client calls `INCR` again without idempotency:

```text
counter = 102
```

Although `INCR` is atomic inside Redis during command execution, **atomicity of one execution does not equal exactly-once execution across retries**.

### Other errors

- **WRONGTYPE:** request/data-type error; do not retry blindly.
- **WATCH/EXEC abort:** optimistic conflict; re-read and recompute.
- **MOVED/ASK:** Redis Cluster redirect/routing topology; do not assume a node crashed.
- **Socket timeout/reset:** connection outcome must be classified.
- **Primary failover:** replica promotion and replication lag can change durability/visibility depending on configuration.
- **Network partition:** client can reach one node, but not the node holding key/slot authority.

### Example idempotent Lua script with operationId

Pseudocode script with a counter key and an operation marker key sharing the same hash slot in Redis Cluster:

```lua
-- KEYS[1] counter, KEYS[2] dedup marker
-- ARGV[1] increment, ARGV[2] marker TTL seconds
if redis.call("EXISTS", KEYS[2]) == 1 then
    return {0, "DUPLICATE"}
end

local delta = tonumber(ARGV[1])
if delta == nil or delta <= 0 then
    return {0, "INVALID"}
end

local newValue = redis.call("INCRBY", KEYS[1], delta)
redis.call("SET", KEYS[2], tostring(newValue), "EX", ARGV[2])
return {1, tostring(newValue)}
```

This example illustrates the check-then-update principle within **a single script**, not a production-ready payment/ledger system. You must consider script key hash slots, marker TTL, crash/persistence/failover, input validation, and durability contracts. If the marker expires before the replay window closes, an old operation can still be applied again.

## 39. Connection pool exhaustion: application issue or node issue?

Suppose a driver pool has a maximum of 50 connections:

```text
Incoming requests: 1000/s
DB query p99:       500 ms
Pool size:           50
```

If queries hold connections too long, the pool wait queue can grow sharply. The application sees `pool acquire timeout`, even while the database may still handle other requests.

To diagnose:

- Pool active/idle/pending connections.
- Query latency and wait time.
- Thread pool saturation.
- Server concurrent operations.
- Connection churn after failover.
- Number of applications/pods creating pools concurrently.
- Leaks or unclosed cursors/sessions.
- API backpressure.

Blindly increasing pool size can overload the database. Remedies may include optimizing queries, closing resources properly, bounding concurrency, or reducing retry amplification.

## 40. DNS, TLS, and certificates: persistent connection errors

Some errors **should not be retried indefinitely**:

```text
Misconfigured hostname.
TLS certificate expired.
Untrusted Root CA.
SNI/hostname verification mismatch.
Invalid credentials.
Permanent firewall policy block.
```

Blind retries on these errors only spike logs and CPU without fixing anything.

Conversely, a temporarily unavailable DNS resolver or an endpoint swap during failover can be transient; handle TTL/caching and service discovery per contract.

**Never disable TLS verification, auth, or tenant validation to "make it reconnect."** That introduces security risk, not a retry policy.

## 41. Connection reset during a leader change

Timeline:

```text
T0: P is primary.
T1: Client sends write W to P.
T2: P partially writes or commits per protocol.
T3: P steps down/crashes.
T4: Client socket closes.
T5: Q is elected as the new primary.
```

The client needs to know:

- Was W **acknowledged** per the write concern/commit contract?
- Does Q contain the committed write?
- Does W have idempotency or a unique business ID?
- Does the driver support retryable writes for this operation?
- Can W be looked up by `operationId`?
- If transaction commit is unknown, which commit recovery protocol applies?

It is not enough to write:

```text
catch ConnectionReset:
    connect(newPrimary)
    resendEverything()
```

Certain operations can be safe if the driver provides idempotent retry semantics; an entire application workflow with external side effects is not automatically safe.

## 42. Failover states should be explicit in logs

A helpful trace snippet:

```text
requestId: req-123
operationId: transfer-100
attempt: 2
driverError: connection_reset
serverCandidate: node-p
topologyEpochBefore: 17
topologyEpochAfter: 18
selectedServerAfter: node-q
clientRequestDeadlineMs: 1200
elapsedMs: 780
outcome: UNKNOWN
```

However:

- Do not log payloads containing PII or credentials.
- Do not put raw keys or user IDs into high-cardinality metric labels.
- Do not assert that `topologyEpoch=18` proves a business commit.
- Create a separate span per attempt linked to the same parent operation.
- Explicitly log when the client sent the request, received a response, detected failover, and ran reconciliation.

**Good traces pinpoint the failure path without forcing inference from exception names alone.**

## 43. Java: an SDK-independent failure classification model

The Java 17+ snippet below **compiles standalone** and illustrates classifying outcomes by contract. It does not accept a specific SDK exception because exception mapping belongs in the driver adapter.

```java
public final class DistributedFailureClassifier {

    enum Symptom {
        VALIDATION_REJECTED,
        AUTHORIZATION_REJECTED,
        BUSINESS_REJECTED,
        VERSION_CONFLICT,
        THROTTLED,
        POOL_ACQUIRE_TIMEOUT,
        CONNECT_FAILED_BEFORE_SEND,
        SOCKET_RESET_AFTER_SEND,
        READ_TIMEOUT_AFTER_SEND,
        NODE_UNAVAILABLE,
        QUORUM_UNAVAILABLE,
        UNKNOWN_TRANSACTION_COMMIT
    }

    enum Decision {
        STOP_INVALID,
        STOP_BUSINESS,
        REREAD_AND_REVALIDATE,
        BACKOFF_RETRY_IF_IDEMPOTENT,
        RETRY_NEW_CONNECTION_IF_SAFE,
        LOOKUP_OPERATION_ID,
        FAIL_UNAVAILABLE
    }

    static Decision classify(Symptom symptom) {
        return switch (symptom) {
            case VALIDATION_REJECTED, AUTHORIZATION_REJECTED ->
                Decision.STOP_INVALID;

            case BUSINESS_REJECTED ->
                Decision.STOP_BUSINESS;

            case VERSION_CONFLICT ->
                Decision.REREAD_AND_REVALIDATE;

            case THROTTLED ->
                Decision.BACKOFF_RETRY_IF_IDEMPOTENT;

            case POOL_ACQUIRE_TIMEOUT,
                 CONNECT_FAILED_BEFORE_SEND ->
                Decision.RETRY_NEW_CONNECTION_IF_SAFE;

            case SOCKET_RESET_AFTER_SEND,
                 READ_TIMEOUT_AFTER_SEND,
                 UNKNOWN_TRANSACTION_COMMIT ->
                Decision.LOOKUP_OPERATION_ID;

            case NODE_UNAVAILABLE,
                 QUORUM_UNAVAILABLE ->
                Decision.FAIL_UNAVAILABLE;
        };
    }

    public static void main(String[] args) {
        for (Symptom symptom : Symptom.values()) {
            System.out.println(
                symptom + " -> " + classify(symptom)
            );
        }
    }
}
```

### Intentional limitations of the example

- This classification table is **a starting policy**, not a universal mapping.
- `POOL_ACQUIRE_TIMEOUT` may need to **fail fast** rather than retry if the pool is already saturated.
- `NODE_UNAVAILABLE` may be retried via a new authority after a verified failover and within deadline, without silently lowering consistency.
- For an idempotent read, `READ_TIMEOUT_AFTER_SEND` is handled differently from a non-idempotent write.
- For a write where the SDK guarantees the request was never dispatched, retrying may be safer.
- `LOOKUP_OPERATION_ID` requires an authoritative state source, not a GET from a stale cache.
- Real mappings must rely on driver error types, labels, documentation, and operation semantics.

The key takeaway is that **there is never a single RETRY branch for every failure**.

## 44. Java: retry coordinator needs deadlines and backoff

The following Java pseudocode highlights the business-layer decision flow; the interfaces represent contracts to implement rather than an existing library.

```java
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public final class SafeOperationRetry {
    static final int MAX_ATTEMPTS = 4;
    static final long BUDGET_NANOS =
            TimeUnit.MILLISECONDS.toNanos(1500);
    static final long BASE_DELAY_MS = 40;
    static final long MAX_DELAY_MS = 400;

    public Outcome execute(
            Operation operation,
            Gateway gateway) throws InterruptedException {

        final long start = System.nanoTime();

        for (int attempt = 0; attempt < MAX_ATTEMPTS; attempt++) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Cancelled");
            }

            long remainingNanos = BUDGET_NANOS
                    - (System.nanoTime() - start);
            if (remainingNanos <= 0) {
                return Outcome.deadline();
            }

            AttemptResult result = gateway.send(
                    operation.id(),
                    operation.command(),
                    remainingNanos
            );

            if (result.isApplied()) {
                return Outcome.applied(result.receipt());
            }

            if (result.isPermanentRejection()) {
                return Outcome.rejected(result.reason());
            }

            if (result.isUnknownCommitOutcome()) {
                // Must look up by operationId from authority.
                return Outcome.needsReconciliation(operation.id());
            }

            if (result.isVersionConflict()) {
                // Request-level retry must re-read and recompute.
                return Outcome.needsBusinessRevalidation();
            }

            if (!result.isSafeTransientFailure()) {
                return Outcome.failed(result.reason());
            }

            if (!operation.isIdempotentOrDeduplicated()) {
                return Outcome.needsReconciliation(operation.id());
            }

            if (attempt == MAX_ATTEMPTS - 1) {
                break;
            }

            long cap = Math.min(
                MAX_DELAY_MS,
                BASE_DELAY_MS << attempt
            );
            long jitter = ThreadLocalRandom.current()
                    .nextLong(cap + 1);

            long left = BUDGET_NANOS
                    - (System.nanoTime() - start);
            if (left <= 0) {
                return Outcome.deadline();
            }

            long waitMs = Math.min(
                jitter,
                TimeUnit.NANOSECONDS.toMillis(left)
            );

            if (waitMs > 0) {
                Thread.sleep(waitMs);
            }
        }

        return Outcome.retryBudgetExhausted();
    }
}
```

This example **does not implement** `Operation`, `Gateway`, `Outcome`, or `AttemptResult`; it illustrates coordinating decisions. In production, `Gateway.send` must actually honor `remainingNanos`, and you must account for **shared retry budgets**, token buckets, SDK retries, cancellation, and reconciliation paths. Do not treat this snippet as a complete implementation for financial transactions.

### Two special branches to keep separate

- `isVersionConflict()` must route to **re-read, recompute, and validate**; do not replay the old command.
- `isUnknownCommitOutcome()` must route to **operation lookup/recovery**; do not assume failure and retry the business effect.

## 45. Sequence diagram of timeout before and after commit

```mermaid
sequenceDiagram
    participant C as Client
    participant D as Database
    C->>D: WRITE(operationId=op42)
    Note over D: Validate and apply
    D->>D: Commit op42
    Note over C,D: Connection lost after commit
    D--xC: ACK fails to reach client
    Note over C: Client sees timeout
    C->>D: LOOKUP operationId=op42
    D-->>C: APPLIED, original receipt
    Note over C: Do not replay side effect
```

In a real system, the lookup may require an authoritative/transactional read or a ledger query. If the lookup itself times out, the state remains **UNKNOWN**—never flip it to `FAILED`.

## 46. Retry budget during node and partial network failures

Suppose:

```text
10,000 business requests/s
60% fail due to dependency slowdown
Each request retries at most 3 times
```

In a worst-case scenario, load can climb close to:

```text
10,000 original attempts/s
+30,000 retry attempts/s
=40,000 attempts/s
```

Actual load depends on retry success/stop/timeout behavior; this is a **modeled bound** when all three retries fire.

Therefore:

- Cap attempts per operation.
- Cap **total retry traffic** with a token/rate budget.
- Prioritize new requests if needed to protect the system.
- Isolate tenants so one tenant cannot exhaust the budget.
- Use bounded queues; never hold hundreds of thousands of requests indefinitely.
- When quorum is absent, failing fast may beat continuous retrying.
- Circuit breakers can avoid hammering a dependency while it is degraded.
- After failover, use jitter so clients do not all reconnect simultaneously.

**Retries cannot recreate lost quorum.** They only add attempts against a system lacking the conditions to serve.

## 47. Circuit breakers do not replace error classification

A per-dependency circuit breaker can have states:

```text
CLOSED:
    Allow requests through normally.

OPEN:
    Fail fast or use an approved fallback.

HALF_OPEN:
    Allow a few probes to evaluate recovery.
```

However:

- Do not trip the whole database breaker just because one tenant sends invalid validation payloads.
- A number of version conflicts reflect normal OCC contention, not a dependency outage.
- An open breaker does not prove a node is dead or that a prior operation did not commit.
- Stale-read fallbacks are only valid for APIs that permit stale data.
- Too many probes after recovery can trigger a thundering herd.

Breakers protect **capacity and progress**, while idempotency, quorum, and fencing protect **correctness**.

## 48. Checking node health should not rely on a single signal

A checklist:

| Signal | What it observes | How it can mislead |
| --- | --- | --- |
| Process alive | PID/container is running | Storage may be stalled |
| TCP port open | Listener accepts connections | Queries/commits may time out |
| Liveness endpoint | Health handler responds | Does not verify quorum |
| Readiness endpoint | Node can serve a defined request class | Readiness may omit role/consistency |
| Replica lag | Distance behind authority | May be unmeasurable during a partition |
| Disk free/IO stalls | Storage can still write | Heap/CPU may still be saturated |
| Cluster membership | Node is still a protocol member | Not necessarily the leader |
| Leader term/epoch | Protocol authority | Fencing must still be checked on the write path |
| Client error rate | Are requests failing? | One client zone may be failing on its own |
| Cross-node probes | Who can reach whom? | Probe may differ from data path/port |

**Combining multiple signals** beats a single `healthy=true` boolean when investigating distributed failures.

## 49. Observing connectivity as a matrix

During a partial network incident, instead of just:

```text
Node R3: DOWN
```

record:

```text
             To R1   To R2   To R3
From R1        -       OK      TIMEOUT
From R2       OK        -      TIMEOUT
From R3     TIMEOUT  TIMEOUT      -
```

Even if R1 and R2 mark R3 down, clients inside R3's zone may still be able to reach R3—or vice versa.

Useful telemetry:

- Request success/failure by source AZ/Region.
- Target endpoint/node/port.
- One-way packet loss/retransmission.
- RTT p50/p99 and timeout ratio.
- DNS answers/TTLs per client group.
- Load balancer backend selection.
- Firewall/ACL/routing updates.
- Cluster membership/quorum/term.

Pulling logs only from a healthy coordinator can completely miss an isolated client zone.

## 50. Debugging by blast radius

A diagnostic workflow:

```mermaid
flowchart TD
    A[Detect spike in timeouts/errors] --> B[Break down by API, operation, tenant]
    B --> C{Same errors across all clients?}
    C -->|No| D[Compare source zone/region/network path]
    C -->|Yes| E[Check per-node health, quorum, and capacity]
    D --> F{One endpoint or many?}
    F -->|One| G[DNS/TLS/LB/socket/pool for that path]
    F -->|Many| H[Zone/region routing, partial partition]
    E --> I{Business/conditional response present?}
    I -->|Yes| J[Check validation, conflict, throttling]
    I -->|No| K[Check nodes, election, quorum, network]
    G --> L[Classify commit outcome per operation]
    H --> L
    J --> L
    K --> L
    L --> M[Apply retry/failover/reconciliation safely]
```

Start with the **error distribution**, rather than assuming "database down."

### First questions in an incident

1. When did errors start appearing?
2. Writes only, or reads as well?
3. One endpoint or multiple?
4. One node/AZ/Region/tenant only?
5. Are there explicit business/condition error responses?
6. Did the client send bytes/the operation to the server?
7. Is the operation applied, rejected, or unknown?
8. Is the cluster running an election, migration, repair, or compaction?
9. Where is write authority (quorum/leader)?
10. Are retries amplifying load?

## 51. Log analysis examples: request error or network error?

Four logs:

```text
A. UpdateItem -> ConditionalCheckFailed
B. MongoDB driver -> SocketReadTimeout after dispatch
C. CQL coordinator -> UnavailableException
D. Redis Cluster -> MOVED 1234 10.0.0.8:6379
```

**A:** explicit unmet-condition response, a request-level conflict; do not retry blindly.

**B:** connection/path issue or slow backend after dispatch; write outcome may be unknown. Check `operationId` and retryable write semantics.

**C:** coordinator reports insufficient replicas for the consistency level; cause may be a down node or network partition, not a malformed query. Do not silently lower CL.

**D:** protocol redirect/topology mapping; requires a cluster-aware client following `MOVED` semantics. Do not assume the Redis process crashed.

### Practice

For each log, record:

```yaml
symptom:
  observedLayer:
  likelyScope:
  commitOutcome:
  safeImmediateAction:
  evidenceNeeded:
```

Never fill in `commitOutcome=NOT_APPLIED` merely because the word `timeout` appears.

## 52. Distinguishing application errors from dependency errors

A frontend request can fail even when the database is completely healthy:

```text
POST /orders
    -> API validation rejects quantity=-1.
```

An application bug can corrupt data before ever calling the database:

```text
Code computes totalMinor from floating point inaccurately.
```

An exhausted service thread pool can cause requests to time out before touching the database.

Conversely, the database can be healthy while:

```text
Payment provider unavailable.
Order command cannot finish.
```

Hence end-to-end tracing is needed to know **which dependency** actually failed and whether any side effects already occurred.

Never apply a single `DATABASE_ERROR` label to every exception from a business service. An error taxonomy should reflect **the error source and its consequence**.

## 53. Partial network failures and multi-region writes

An active-active multi-Region system may allow independent writes:

```text
Region A:
    profile.nickname = "An"
    ACK_LOCAL

Region B:
    profile.nickname = "Anh"
    ACK_LOCAL
```

If the two Regions partition, both writes may be acknowledged **under a local contract**; once connectivity returns, conflict resolution is required.

However, if the business requires **global strict serializability** or "never confirm two reservations for the same seat," you cannot simply let every Region commit independently and rely on LWW.

### Questions required before configuring failover

- Is an ACK in Region A local or globally committed?
- Does conflict resolution use LWW, CRDTs, vector clocks, or application merge?
- Is there a single-writer authority per entity?
- How are idempotency markers replicated?
- Can a client switching Regions see a version go backward?
- During a partition, which Region has authority to confirm stock/payments?
- Which APIs can transition to `PENDING` without breaking their contract?

**Multi-region setups improve resilience, yet also increase partial failure paths and potential state divergence.**

## 54. When can stale reads keep serving?

It may be valid for:

```text
GET product description
GET public article
GET analytics dashboard
```

if the contract permits delayed data and the system surfaces/bounds freshness.

Stale reads should not be the sole basis for:

```text
Reserve last stock unit
Transfer money
Update admin permissions
Confirm unique seat ownership
```

unless a final authoritative/conditional write still enforces the invariant.

A degraded response can look like:

```json
{
  "data": {
    "sku": "SKU-42",
    "displayName": "Example Product"
  },
  "freshness": {
    "mode": "CACHED",
    "ageSeconds": 18
  }
}
```

This outcome differs from promising "latest authoritative stock." Failover must never let an application **hide staleness** when consequential decisions are made.

## 55. Unknown commit outcomes in multi-object transactions

Money transfer example:

```text
T_transfer:
    decrement A by 100
    increment B by 100
    insert operationId T-101
    COMMIT
```

The client loses its connection during `COMMIT`.

Possibilities:

- The transaction completely aborted.
- The transaction completely committed, but the ACK was lost.
- The commit decision is being recovered per protocol.
- The client is reading from a replica that has not yet seen the commit.

Merely reading A's balance and seeing it decreased is not enough to prove the whole transaction finished; you need the authoritative **transaction outcome/operation record**.

Do not create a new transaction with a new `operationId` for the same intent. Any part of the **workflow outside the database**, such as calling a payment provider, still needs its own idempotency.

## 56. Error envelope for application APIs

A clear response structure:

```json
{
  "error": {
    "code": "CONSISTENCY_AUTHORITY_UNAVAILABLE",
    "category": "DEPENDENCY_UNAVAILABLE",
    "retryable": true,
    "operationId": "reserve-O-100",
    "outcome": "NOT_CONFIRMED",
    "retryAfterMs": 500
  }
}
```

However, `retryable=true` means **the client may consider retrying per policy**, not that it must retry immediately. When the outcome is unknown, the response should say so accurately:

```json
{
  "error": {
    "code": "COMMIT_OUTCOME_UNKNOWN",
    "category": "UNCERTAIN_RESULT",
    "retryable": false,
    "operationId": "reserve-O-100",
    "outcome": "UNKNOWN",
    "nextAction": "QUERY_OPERATION_STATUS"
  }
}
```

Do not let `NOT_CONFIRMED` be interpreted as `NOT_APPLIED` if the request may have committed. State names must share consistent definitions across every layer.

### Note on internal details

Do not expose raw hostnames, shard mappings, credentials, secrets, or sensitive network topology in public APIs. You may keep `traceId`/`operationId` for operational support.

## 57. Metrics per failure class

```text
# Request-level
validation_rejections_total
authorization_rejections_total
business_rejections_total
conditional_conflicts_total
transaction_aborts_total
rate_limit_rejections_total

# Connection-level
dns_resolution_failures_total
tcp_connect_failures_total
connect_timeouts_total
socket_resets_total
read_timeouts_total
tls_handshake_failures_total
pool_acquire_timeouts_total

# Node and cluster
node_process_restarts_total
node_unavailable_duration_seconds
leader_elections_total
quorum_unavailable_total
replica_lag_seconds
storage_io_stall_seconds
disk_full_events_total

# Partial network
inter_zone_request_failures_total
cross_region_latency_p99
retransmission_rate
one_way_probe_failures_total
unreachable_peer_pairs
topology_epoch_changes_total

# Operation safety
unknown_commit_outcomes_total
operation_status_reconciled_total
idempotency_duplicate_suppressed_total
duplicate_business_effects_detected_total
stale_strong_reads_detected_total

# Retry and progress
attempts_per_operation
retry_attempts_total
retry_budget_exhausted_total
deadline_exceeded_total
recovery_time_seconds
end_to_end_latency_p95_p99
```

These metric names are illustrative; not every database emits these counters out of the box.

Group by operation/error class, client region, backend node group, and tenant bucket **with bounded cardinality**. Avoid using raw `orderId`, individual IPs, or `operationId` as time-series labels.

## 58. Investigation table by signal and evidence source

| Signal | Evidence to inspect | What cannot be concluded immediately |
| --- | --- | --- |
| Connection refused on one node | Listener, process, port, firewall, LB | Node definitely lost data |
| Read timeout after UPDATE | Driver trace, operationId, storage log | UPDATE definitely did not commit |
| High errors in one AZ | Source-target probes, routes, ACL, DNS | Whole cluster is down |
| Node marked DOWN | Membership, heartbeats, resource metrics | Physical node definitely crashed |
| Quorum unavailable | Replica map, CL, network/quorum | Safe to lower CL without changing contract |
| ConditionalCheckFailed | State/version/business predicate | This is a connection error |
| Retry spike | Layer-by-layer attempts, retry budget | Adding retries will cure the incident |
| Primary changed | Election logs, term, write concern | All prior ACKs were preserved or lost |
| Stale GSI/search | Replication/CDC lag | Source database failed to commit |
| Pool acquire timeout | Pool queue, threads, active connections | Network partition between DB replicas |

**An incident timeline combining logs, metrics, and operation history** generally leads to more reliable conclusions than naming a root cause from the first exception.

## 59. Fault injection: controlled request-level failures

Test cases:

1. Send a payload missing a required field.
2. Send an invalid tenant/authorization token.
3. Attempt a conditional update with a stale version.
4. Trigger a uniqueness conflict.
5. Send an operation violating a business invariant.
6. Trigger quota/throttling in a supported test environment.

Expectations:

- Validation/auth/business errors are classified accurately.
- No unnecessary retries occur.
- A cluster-wide database circuit breaker does not trip due to validation errors.
- Version conflicts trigger re-read/revalidation if policy allows.
- Throttling uses bounded retries with backoff.
- The API distinguishes `BUSINESS_REJECTED` from `DEPENDENCY_UNAVAILABLE`.

**Tests must not inspect HTTP status alone.** Verify the number of calls reaching the database and confirm no incorrect side effects occur.

## 60. Fault injection: connection before/after sending request

Two critical tests:

### Test A – Unable to connect before dispatch

```text
Client cannot open a connection.
No prior attempts occurred.
```

Expectation: the driver/service handles the connect failure within budget; no write occurs in the backend under the test's assumptions.

### Test B – Response lost after server commit

```text
Client sends operationId=op-101.
Server commits.
Proxy drops response.
Client sees timeout.
```

Expectations:

- Operation outcome is marked `UNKNOWN` at the client.
- Looking up `op-101` returns the committed result.
- The command is not applied a second time.
- External side effects are not duplicated.
- Unknown outcome and reconciliation metrics increment properly.

Use a controlled proxy/fault harness in staging; never drop production packets without authorization and a rollback plan.

## 61. Fault injection: node crash and fail-slow

Scenarios:

| Scenario | Testing goal |
| --- | --- |
| Node crashes before receiving request | Driver selects another endpoint or fails cleanly |
| Crash after receiving, before ACK | Unknown outcome/idempotency |
| Leader crashes mid-commit | Protocol-driven recovery, no double-apply |
| Node GC pause/storage stalls | Distinguish fail-slow from crashed |
| Disk full | Never ACK writes against the durability contract |
| Node returns with stale log | Catch-up/rebuild before serving strong reads |
| One replica overloaded | Tail latency, bounded retries |
| Repeated failovers | No stale leader commits |
| Concurrent writes during election | OCC/transaction correctness |
| Concurrent recovery + rebalance | Capacity headroom and SLA |

Record **operation histories**, not just final state. For example, returning a stale read to a client violates the contract even if the cluster converges to the right state later.

## 62. Fault injection: partial network failures

Test matrix ideas:

1. Client in AZ A cannot reach database in AZ B.
2. One replica cannot reach two other replicas.
3. Block **one-way** traffic R1→R2 or R2→R1.
4. Inject high latency only on the inter-zone link.
5. Inject 5–20% packet loss on one connection group in a test environment.
6. DNS returns a stale endpoint to one client group.
7. LB keeps connections pinned to an old primary.
8. One Region observes stale topology.
9. Only large payloads fail due to an MTU/path issue.
10. Restore network connectivity after both sides accepted writes per contract.

**Expectations** depend on the consistency model:

- Strong operations do not commit against authority/quorum.
- Eventual operations have conflict resolution and eventual convergence per contract.
- Clients never silently downgrade consistency.
- No two-authority split-brain occurs.
- Retry budgets protect capacity.
- `UNKNOWN` operations have a reconciliation mechanism.
- Recovery and repair do not resurrect deleted data.

## 63. Comprehensive test matrix

| ID | Injected fault | Valid outcome | What to verify |
| --- | --- | --- | --- |
| T1 | Schema invalid | Rejected | 0 write retries |
| T2 | Version conflict | Re-read or business reject | No lost updates |
| T3 | Throttling | Bounded backoff | No retry storm |
| T4 | Connect refused | Fail/reconnect safely | Do not unconditionally treat node as dead |
| T5 | Pool timeout | Backpressure/fail fast | Do not grow pool unboundedly |
| T6 | Socket reset before dispatch | Safe retry if certain | No duplicates |
| T7 | Response lost after commit | UNKNOWN then lookup | Exactly one business effect |
| T8 | Node crash | Failover/recovery | No stale authority |
| T9 | Fail-slow node | Timeout/circuit policy | p99, queues, and error budget |
| T10 | Minority partition | Unavailable for strong ops | No commit without quorum |
| T11 | Asymmetric partition | Correct connectivity classification | No split-brain |
| T12 | Cross-region lag | Stale per contract | No strong read from stale replica |
| T13 | 3-layer retry | Total attempts bounded | No amplification beyond budget |
| T14 | Transaction commit timeout | Lookup/commit retry protocol | No double transaction |
| T15 | Redis INCR timeout | Idempotency marker | No double increment |
| T16 | LWT not-applied | Business conflict | No blind retry |
| T17 | Restore stale replica | Catch-up/rebuild | No deleted-data resurrection |
| T18 | Client cancellation | Stop attempts | Do not assume server didn't commit |
| T19 | DNS/cert config error | Stop/investigate | No infinite retries |
| T20 | Load-balancer partial outage | Scoped route/failover | Do not declare whole cluster down |

A passing test only proves behavior **within the tested data, topology, and fault scope**. Never claim a guarantee over all possible executions just because no anomaly surfaced in a single run.

## 64. Two-client experiment to detect stale reads after commit

Suppose a system promises linearizable reads/writes on key `X`:

```text
Initial X = 0.

Client A:
    WRITE X=1
    Receives COMMITTED.

Strictly after A receives COMMITTED:
Client B:
    READ X from another endpoint.
```

If B returns `X=0` under the same **strong-consistency API contract**, that history is not linearizable in real-time order.

To conclude this:

- B started **after** A received the commit response.
- A/B share the same consistency domain.
- B did not intentionally hit a stale follower/cache API.
- No other valid write reset X to 0 in between.
- Invocation/response histories were recorded reliably.

This is a **safety** test, distinct from testing whether a node is still reachable.

## 65. Recovery does not mean all replicas are identical yet

After the network heals:

```text
R1/R2: version 8
R3: version 7
```

Depending on the engine, R3 may need:

- Oplog/replication log replay.
- Hinted handoff.
- Read repair/anti-entropy.
- Snapshot/full resync.
- Replica rebuild.
- Application-layer projection/CDC replay.

Merely seeing R3 listed as `UP` does not prove it already holds version 8. Reads from R3 under an eventual contract may still observe 7 until catch-up finishes.

Monitor replication lag/repair coverage and **do not shift strong reads/writes to a replica that does not yet satisfy authority conditions**.

## 66. When should you fail closed?

Some operations should reject rather than return an uncertain result:

- Confirming the sale of a unique seat.
- Deducting the last unit of inventory.
- Transferring money and processing payments.
- Granting admin permissions or checking recently revoked permissions.
- Deleting data under strict policies.
- Updating a multi-object invariant.

**Fail closed** can look like:

```text
503 AUTHORITY_UNAVAILABLE
```

or:

```text
202 PENDING, not yet committed
```

if a durable command-acceptance workflow exists. Either is better than returning **CONFIRMED** without commit proof.

For public content reads or dashboards with a freshness SLA, you may fall back to stale data with its declared age. The key is keeping the API contract explicit.

## 67. Incidents rarely have a single obvious "final cause"

Example causal chain:

```text
One AZ hits packet loss.
    ->
Replica RTT spikes.
    ->
Coordinator read/write timeouts.
    ->
Driver retries 3 times.
    ->
Pool connections stay occupied longer.
    ->
API gateway returns 504.
    ->
Frontend resends request.
    ->
Queues and CPU climb.
```

Different teams may see:

```text
Network team: packet loss.
DB team: quorum timeout.
Application team: pool starvation.
Frontend team: HTTP 504.
```

Each describes a true slice of the problem. Diagnosis must reconstruct a **causal timeline** and identify the starting point alongside feedback loops.

Merely raising the gateway timeout may make the UI wait longer without fixing packet loss; merely increasing the connection pool may feed more load into the backend and accelerate degradation.

## 68. Designing user-facing error messages that do not mislead

An application should distinguish:

```text
"Invalid information provided."
    -> validation

"The order has changed; please review it again."
    -> optimistic conflict

"Insufficient stock remaining."
    -> business rejection

"Unable to confirm the order right now."
    -> authority unavailable

"Your request is being verified; please do not resubmit payment yet."
    -> unknown outcome / pending reconciliation
```

Never display:

```text
"Payment failed; please pay again immediately."
```

when the server may have charged already and lost the response. The safe approach is to query by `operationId` before asking the user to submit a new transaction.

**Product messaging is part of correctness**, because user instructions can directly trigger duplicate business operations.

## 69. Exercise 1: classify four logs

Given:

```text
Log A:
    UPDATE inventory IF version=5
    Result: applied=false

Log B:
    TCP connection refused when opening new socket

Log C:
    Database process OOMKilled, no longer serving port

Log D:
    Client AZ1 reaches Node N1,
    Client AZ2 times out reaching N1,
    N1 still communicates normally with N2
```

Classification:

- A: request-level failure / conditional conflict.
- B: connection failure; not enough to prove node crash.
- C: node failure (process failure); causes connection failures at clients.
- D: partial network failure or access-path issue from AZ2; the node may be healthy.

**Follow-up question:** for B, if there was an earlier write attempt over another socket, can you assume the operation did not commit? **No.**

## 70. Exercise 2: timeout after commit

Scenario:

```text
1. Client sends INCR counter.
2. Server increments 100 -> 101.
3. Response is dropped.
4. Client times out.
5. Client resends INCR.
6. Server increments 101 -> 102.
```

Tasks:

1. Identify the observed failure: connection/response path.
2. Identify the business failure: duplicate effect.
3. Why did atomic increment not prevent double-apply?
4. Propose an `operationId`/dedup marker within the same atomic scope.
5. What is the risk if the marker TTL expires before retry?

**Hint:** an atomic command only protects a single invocation; idempotency protects **business intent across multiple invocations**.

## 71. Exercise 3: quorum split 2–1

Suppose three replicas use a protocol requiring a majority for strong writes:

```text
R1 <-> R2
R3 cannot connect to R1/R2.
```

Tasks:

- Which side can retain authority to continue strong writes per protocol?
- What response will a client reaching only R3 receive?
- Can R3 acknowledge a local write and claim it was quorum-committed?
- When the network heals, what must R3 do?
- How do you detect that clients near R3 are partitioned while clients near R1 are healthy?

**Hint:** the R1/R2 group can hold majority authority; R3 must never fake quorum acknowledgment. Clients may fail or reroute if a valid path exists; recovery follows log/repair protocols.

## 72. Exercise 4: node crash or broken connection?

Observations:

```text
Service A -> DB Node X: timeout
Service B -> DB Node X: success
DB Node X -> Node Y: success
Node X process CPU=95%
Client A pool pending=1000
```

Analysis:

1. Is there evidence that Node X crashed?
2. Could 95% CPU contribute to fail-slow behavior?
3. Could pool saturation at A cause timeouts before dispatch on its own?
4. Which RTT, connection, and queue metrics should be measured?
5. Should retry attempts at A be increased right away?

**Hint:** there is no evidence of a node crash; separate A's pool/path from X's saturation, and avoid a retry storm.

## 73. Exercise 5: one network partition, multiple business policies

An application has:

```text
Catalog:
    stale <= 30s allowed.

Draft note:
    local pending acceptance allowed.

Last-item inventory:
    confirm only on atomic conditional commit with authority.

Payment:
    never charge twice for an operationId.
```

When Region B cannot reach authority in Region A:

- Catalog may serve from cache if still within its freshness contract.
- Draft may write `PENDING_LOCAL` if durably persisted as promised.
- Inventory must not return `CONFIRMED` based on cache.
- Payment must query `operationId` status after a timeout rather than creating a new transaction.

This exercise underscores that **a single partial failure can require different policies per operation**.

## 74. Acceptance criteria for failure classification and retries

| ID | Criterion | Verification method |
| --- | --- | --- |
| AC-01 | Validation errors generate zero DB retries | Invalid request test |
| AC-02 | Business conflicts are not treated as network failures | OCC version mismatch |
| AC-03 | Conditional retries recompute on fresh state | Concurrent update test |
| AC-04 | Pre-dispatch connection failures are distinguished | Proxy/driver test |
| AC-05 | Post-commit timeouts do not double-apply | Response-drop test |
| AC-06 | Critical business writes carry `operationId` where needed | Retry/idempotency audit |
| AC-07 | Node failures trigger protocol-compliant failover | Kill/restart test |
| AC-08 | No stale leader authoritative writes | Epoch/fencing test |
| AC-09 | Partial network failures are identified by source/target | AZ asymmetric fault test |
| AC-10 | Strong reads/writes never silently downgrade | Quorum partition test |
| AC-11 | Retry attempts stay within budget and deadline | Retry storm simulation |
| AC-12 | Circuit breakers never open due to validation errors | Business-error load test |
| AC-13 | Pool saturation is detected distinctly | Pool acquire timeout test |
| AC-14 | Stale replicas never serve strong reads against contract | Failover/read-after-write test |
| AC-15 | Unknown outcomes have reconciliation and audit | Lost-response recovery test |
| AC-16 | Degraded mode uses explicit response states | API contract test |
| AC-17 | Users are never guided into double payment when UNKNOWN | UX integration test |
| AC-18 | Post-recovery replicas/read models converge per policy | Catch-up/repair test |
| AC-19 | Metrics/traces distinguish node vs. client AZ | Cross-zone observability test |
| AC-20 | Failure scenarios are tested on representative topology | Fault-injection report |

Targets for latency, error rates, and throughput must be set according to the specific workload, SLOs, SDK characteristics, and durability/consistency contract.

## 75. Incident runbook when NoSQL timeouts spike

### Phase 1 – Protect correctness

1. Identify which operations are receiving `APPLIED`, `REJECTED`, and `UNKNOWN`.
2. Prevent frontends/clients from re-issuing critical transactions with new `operationId`s.
3. Preserve idempotency/ledger records and logs under valid retention.
4. Never silently weaken read/write consistency on strong endpoints.
5. If authority is lost, switch to pending/unavailable rather than returning false confirmations.

### Phase 2 – Isolate the failure

6. Group errors by operation and source client region/AZ.
7. Separate request-level errors from transport exceptions.
8. Correlate connection pool, DNS/TLS, and socket metrics.
9. Inspect node processes, CPU, disk, GC, leader/term/quorum.
10. Check pairwise node and source-target network connectivity.
11. Look for signs of asymmetric network partitions.

### Phase 3 – Shed load and recover

12. Bound retries, enable backoff/jitter, and enforce retry budgets per policy.
13. Protect foreground requests with bounded queues and admission control.
14. Use official failover/routing; never switch manually to a stale authority.
15. Recover nodes/network paths following safe runbooks.
16. Monitor replication lag and catch-up before reintroducing strong traffic.

### Phase 4 – Reconcile

17. Look up `operationId`s with unknown commit outcomes.
18. Verify ledger/stock/order invariants.
19. Check deleted keys/tombstones and read model lag.
20. Confirm zero duplicate side effects.
21. Re-evaluate p95/p99, pools/queues, and retry amplification.
22. Document an incident timeline separating symptoms from root causes.

## 76. Common misconceptions

**"Timeout means the write didn't happen."** False. The server may have committed and then lost the response.

**"Connection reset means the node died."** False. Proxies, networks, idle connections, failovers, and many other causes can reset a socket.

**"Unpingable node means the whole cluster is dead."** False. The client or network path may be isolated while the rest remains healthy.

**"ConditionalCheckFailed is a transient error, so retry three times."** It can be a business/version conflict; re-read and re-evaluate rather than sending blindly.

**"Any 5xx error is safe to retry."** Some writes already committed before an error occurred returning the response; idempotency is required.

**"If the driver timed out, the application definitely never sent the request."** Depends on phase and SDK; it may have been dispatched or internally retried by the driver.

**"Use TCP ACK to prove a DB commit."** A TCP ACK is not a business/transaction commit acknowledgment.

**"If a node is alive, it still holds leadership."** Leadership/term/epoch can change during a partition; fencing is required.

**"If a replica is readable, it can confirm payments/stock."** That read path may be stale or outside the authority contract.

**"With quorum, any multi-key transaction is automatically serializable."** Quorum does not automatically provide atomicity/isolation across multiple objects.

**"Partial network failure is the same as full network down."** Some paths remain healthy; inspect the connectivity graph and partial availability.

**"Adding retries increases availability."** It can trigger retry storms, pool exhaustion, and cascading failures.

**"Circuit breakers fix data corruption."** Breakers shed load on dependencies; they do not replace OCC/idempotency/commit recovery.

**"Re-reading a balance/counter tells you whether your request applied."** Concurrent writers exist, so you must use the operation outcome or ledger.

**"Cancelling a request in the app rolls it back on the server."** Client cancellation does not automatically undo a commit.

**"Every error should show a 'try again' message."** For an UNKNOWN payment, check status first.

**"All NoSQL engines share the same exception/retry policies."** No. Drivers, topologies, consistency levels, and APIs have different semantics.

## 77. Design checklist for distributed-failure-resilient NoSQL clients

```text
[ ] Distinguish validation, business, conflict, and throttling errors.
[ ] Distinguish connect timeout, pool timeout, read timeout, and reset.
[ ] Maintain clear APPLIED/REJECTED/UNKNOWN/PENDING states.
[ ] Use stable operationId for writes at risk of duplication.
[ ] Store dedup markers within the same atomic authority when needed.
[ ] Never infer commit outcomes from a timeout alone.
[ ] Always re-read and recompute intent on OCC conflicts.
[ ] Never silently downgrade consistency when quorum is lost.
[ ] Know whether the SDK/driver performs internal retries.
[ ] Enforce maxAttempts, deadline, and backoff+jitter.
[ ] Enforce service/tenant-level retry budgets.
[ ] Never retry auth/schema errors or permanent business rejections.
[ ] Apply circuit breakers/load shedding for fail-slow dependencies.
[ ] Use topology-aware routing and protocol-compliant leader failover.
[ ] Enforce fencing/epochs against stale leader writes.
[ ] Collect metrics by source AZ/Region and target node.
[ ] Support cross-node connectivity diagnostics for partial networks.
[ ] Support operationId readback/lookup after unknown outcomes.
[ ] Use retry-safe transactions/outbox for external side effects.
[ ] Run fault-injection tests for node crashes, lost responses, and partitions.
[ ] Maintain recovery plans for stale replicas, tombstones, and read models.
[ ] Ensure Error UI never encourages duplicate payments/orders.
```

## 78. Decision summary by failure class

| Failure class | Better verification signals | Common safe actions | What not to do |
| --- | --- | --- | --- |
| **Request failure** | Explicit condition/validation code response, current state | Fix input; for OCC, re-read/revalidate; for throttle, backoff | Retry everything in one blanket loop |
| **Connection failure** | Socket/DNS/TLS/pool events and request phase | Reconnect, classify outcome, preserve `operationId` | Assume the server never received the request |
| **Node failure** | Process/storage/election/quorum metrics, multiple vantage points | Failover per protocol, recover/catch-up, bounded retry | Write to stale owners or equate an open port with leadership |
| **Partial network failure** | Reachability varying by AZ/Region/pair/port, packet loss | Route validly, fail closed on strong ops, explicit degraded-mode contracts | Assume a node is globally down; write on both sides without fencing |

No **fixed retry count** solves all four classes. Accurate classification determines when to stop, when to reconnect, when to use a new replica/leader, and when to investigate an **unknown commit outcome**.

## Conclusion

In distributed NoSQL systems, **request errors, connection errors, node failures, and partial network failures** are distinct concepts that can nevertheless produce the same client-side symptom. Request errors typically tie to payloads, business conditions, concurrency, or capacity; connection errors occur on a transport channel; node failures affect a cluster process, machine, or role; and partial network failures cause **different participants to observe different reachability states**. Consequently, **a timeout neither proves a node is dead nor proves a write failed to commit**.

A reliable handling workflow **identifies the failure scope and operation state**, then selects an action matching the semantics: validation must stop; OCC conflicts must re-read and recompute; throttling may use bounded backoff+jitter; connection loss after dispatch must treat the commit outcome as unknown without proof; node failures require failover per quorum/leader protocols; and network partitions require protecting authority, preventing split-brain, and explicitly declaring degraded modes.

Finally, **idempotency, `operationId`, deadlines, retry budgets, topology-aware routing, fencing, and multi-vantage observability** allow a system to recover without multiplying business side effects. A well-engineered distributed error handler does not merely "retry until it succeeds"—it knows **which operations succeeded, which were rejected, and which cannot yet be concluded**, confirming only what it has evidence to guarantee.
