# Limits of Interpreting "Pick Two Out of Three" Mechanically

When discussing NoSQL databases, people often say: **"The CAP theorem states that a distributed system can only pick two out of three: Consistency, Availability, and Partition tolerance."** From there, they quickly tag a product as **CP**, **AP**, or **CA**, and treat that label as the final answer for every architectural decision.

This mnemonic is convenient, yet **it easily leads to bad decisions**. A system can provide both strong consistency and high availability when the network is healthy; it can **block writes** in an isolated region while **continuing to serve stale reads** there; it can require **quorum writes** for one data type while using an **asynchronous search index** for another. And a database labeled "AP" does not automatically resolve conflicts or guarantee that every application request succeeds.

**CAP is a theoretical result about which guarantees can be simultaneously maintained in a distributed system during communication partitions**, not an a-la-carte menu of three independent product features. CAP's practical value lies in forcing architects to specify **which operations must behave how, how the network can fail, and what the application does when it cannot satisfy all demands at once**.

This **Database No SQL → CAP and Tradeoffs** lesson analyzes the limits of the "pick two out of three" slogan in depth, clarifies more accurate definitions of C/A/P, examines per-request read–write paths, quorums and leaders, tradeoffs beyond CAP such as **PACELC**, multi-region data, conflict resolution, transactions, partition testing, and business-layer choices.

> **Note:** CAP is about **achievable guarantees**, not directly predicting p99 latency, infrastructure cost, or the exact features of a specific database release. All numbers, traffic figures, diagrams, and configs in this lesson are **hypothetical examples** for practicing analysis, not benchmarks or rankings of MongoDB, Cassandra, DynamoDB, Redis, HBase, or other vendors.

## 1. What Does the "Pick Two Out of Three" Slogan Miss?

The popular story:

~~~~text
       Consistency
           /\
          /  \
         /    \
Availability--Partition tolerance

System chooses:
  CA or CP or AP.
~~~~

Beginners often extrapolate:

- Picking CP means the system has **no Availability** even when every node is healthy.
- Picking AP means data is **always inconsistent**.
- Picking CA means the architecture can **ignore network partitions**.
- Having "picked two," the system cannot have **any aspect** of the third property.
- Every endpoint of a database shares the exact same CP or AP label.
- A vendor claiming "AP" means every write always succeeds and never times out.
- Knowing CP or AP tells you latency, throughput, durability, and cost.

**None of those conclusions follow directly from CAP.**

A more accurate phrasing of the problem is:

> **When a communication partition prevents parts of a distributed system from exchanging required information, it is impossible to simultaneously guarantee both linearizable consistency and CAP-defined availability for all operations across all non-failing nodes.**

The key words here are **when a partition occurs**, **linearizable**, **CAP-defined availability**, **all operations**, **all non-failing nodes**, and **simultaneously guarantee**.

## 2. What Is Consistency in CAP?

In the classic formulation of the CAP theorem, **C** is understood as **atomic consistency / linearizability** for shared objects or registers.

Each operation appears to take effect **atomically at a single point in time** between when the request is sent and when the response is received, and the history must **respect the real-time order** of non-overlapping operations.

### 2.1. Linearizable Register Example

Suppose a `stock` key starts at 10:

~~~~text
T0  Client A starts WRITE(stock = 9)
T1  WRITE completes and A receives success
T2  Client B starts READ(stock) afterward
T3  B receives result
~~~~

Assuming no other writes and a linearizable read contract, B **must not return 10**: the Write completed before the Read started.

Intuitive notation:

\[
finish(W_1)<start(R_2)
\Rightarrow
R_2\text{ must observe }W_1\text{ or a newer valid state}
\]

Meanwhile, if W1 and R2 **overlap in time**, the history can order the Read before or after the Write in accordance with linearizability rules.

### 2.2. Not the C in ACID

**ACID Consistency** is about preserving **business constraints/invariants** across transactions, according to schema and transaction semantics.

**CAP Consistency** is about an **observable linearizable-object model** under concurrent, distributed access.

For example, a system might provide linearizable reads for certain keys, yet application code still writes `stock=-1` if it performs an unconditional decrement. Conversely, a system using a conditional reservation flow can protect the non-negative invariant even if a remote read model does not provide strong reads.

| Concept | Question |
| --- | --- |
| CAP C / linearizability | Can a read after a completed write return an older value? |
| ACID Consistency | Does the transaction preserve the defined invariants? |
| Atomicity | Are changes in a transaction applied all-or-nothing? |
| Isolation | How may concurrent transactions observe or affect one another? |
| Durability | Which failures does an ACKed write survive? |
| Causal consistency | Can a dependent operation be observed before its cause? |
| Eventual consistency | Do replicas converge once operating conditions allow? |

**A database marketed as "strongly consistent" does not tell you which kind it provides or on which APIs.**

### 2.3. Sequential, Causal, and Eventual Differ from Linearizable

- **Eventual consistency** focuses on convergence once no new updates arrive and required assumptions hold; it does not require every read immediately after a write to see the newest value.
- **Causal consistency** preserves the order of causally related operations, without requiring independent clients to immediately observe each other's completed writes.
- **Sequential consistency** requires operations to be explainable by a sequential order respecting each process's program order, without necessarily preserving real-time order across processes.
- **Linearizability** enforces real-time ordering across non-overlapping operations.
- **Serializable transactions** govern transaction ordering, which is not automatically equivalent to linearizability; strict serializability combines these at the transaction level.

Saying "sacrifice C" in CAP does not mean the system retains **zero consistency guarantees**. It can still uphold causal ordering, monotonic reads, per-key ordering, unique operation IDs, or eventual convergence under a different contract.

## 3. What Is Availability in CAP?

In the standard formal statement, **A** demands that every request sent to a non-failing node **eventually receives a valid response** per the object/contract under consideration. A response merely stating **"unavailable due to partition"** is not equivalent to completing the read/write operation under that availability definition.

This is **not** the same concept as a "99.99% uptime" SLA or an HTTP server returning some status code within 100 ms.

### 3.1. CAP Availability Differs from Uptime/SLO

| Question | CAP Availability | Practical Availability SLO |
| --- | --- | --- |
| Unit | Every request at non-failing nodes in the model | Measured percentage of successful requests per second/minute |
| Time bound | Eventual response, not necessarily a fixed SLA | e.g., 99.95% of requests under 500 ms |
| Infinite partition | Cannot simply wait for the other side to heal and claim satisfied | Partitions usually count as incidents burning error budget |
| 503 response due to missing quorum | Does not fulfill the operation as requested | Usually counted as a failed request |
| HTTP 200 returning stale data | Completes the read, but violates C if linearizability was required | May wrongly count as "success" if SLI checks status code only |
| Isolated region | Must evaluate requests hitting live nodes in that region | SLO also depends on traffic routing and regional scope |

CAP does not directly yield p99, error budgets, or an **availability percentage**. For operational SLAs, measure **request success rate**, **latency**, **staleness**, and **business correctness** separately.

### 3.2. "Eventually Responds" Is Not "Responds Fast"

If a request takes 30 minutes to finish, it may not violate an unbounded liveness statement, yet it fails a 200 ms API SLO.

Conversely, if a system **blocks until the network heals**, then during a partition that could persist **indefinitely**, it cannot guarantee every request eventually completes. That is why waiting for information to preserve C trades off A in the theorem.

### 3.3. Does Returning HTTP 202 Always Preserve A?

Suppose an isolated node returns:

~~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "status": "QUEUED",
  "operationId": "OP-77"
}
~~~~

This can be a **useful API**, yet you must ask: was the original operation **"write data and confirm commit"** or merely **"enqueue request into a local queue"**?

If the API changed its specification from **committed write** to **durable enqueue**, returning 202 does not prove the linearizable register handled the write. It **changed the operation and contract**—which can be valid design, not a way to outsmart CAP using an HTTP status code.

### 3.4. Non-Failing Nodes Differ from Every Client / Every Network Path

The theorem models message passing inside the distributed system. If a client loses all network connectivity or a user's device runs out of battery, no database architecture can guarantee serving every HTTP request.

Saying "AP means the system is always available in every failure" stretches availability beyond its scope.

## 4. What Does Partition Tolerance Mean?

**P** in CAP examines how a system handles **messages between nodes being arbitrarily lost or delayed**, leaving groups of nodes unable to exchange required information.

A network partition can stem from:
- A broken link between two regions.
- Misconfigured firewalls or routing.
- One side receiving requests while replies fail to return.
- Prolonged packet loss, timeouts, or extreme network congestion.
- Broken connectivity between a leader and some followers.
- One-way links working while the reverse path fails.

Do not equate a partition with **an entire datacenter losing power**. In CAP, both groups of nodes can **remain alive and serve clients**, yet **be unable to talk to each other**.

### 4.1. P Is Not a Toggle Switch

In any system genuinely distributed over a network, **partitions are a failure mode the architecture must handle or accept risk for**, not an independent checkbox you uncheck to get C+A for free.

You can build a single-node system or operate within an environment where you **assume connectivity never fails**. When that assumption holds, both consistency and availability can coexist. That does not prove a multi-region cluster can **guarantee partitions never occur**.

### 4.2. "Partition Tolerance" Does Not Mean Always Serving Every Request

A system prioritizing C can preserve **data safety during partitions** by rejecting operations lacking sufficient information. That is still **tolerating partitions for safety**, even though availability for certain requests drops.

A system prioritizing A can keep answering reads/writes across multiple groups while accepting divergent states and **reconciliation** after recovery.

Both are **responses to partitions**—not one side "having P" and the other "lacking P."

## 5. Thought Experiment Showing Why Both C and A Cannot Always Hold

Consider two replicas A and B storing the same register:

~~~~text
Initially:
  A: x = 0
  B: x = 0

Network partitions:
  Client W <-> A       B <-> Client R
             XXXXXXXXX
         No communication A-B
~~~~

Timeline:

1. Client W sends **write x=1** to A.
2. A **returns success** to W, meaning under the contract the write is complete.
3. After W receives success, Client R starts **read x** at B.
4. B does not know about write x=1, because messages A→B cannot cross the partition.

B must decide:

| Behavior at B | Availability for Read | Linearizability |
| --- | --- | --- |
| Return **x=0** immediately | Produces read result | **Violated**, because write x=1 finished before read |
| Wait for information that may never arrive | No response guarantee during prolonged partition | Can preserve C |
| Return "no quorum" error | Read not served per contract | Can preserve C |
| Reroute read to A if a network path allows | Can serve | Can preserve C, depending on access path |
| Return "x unknown" | Changes read semantics | Not a fulfilled `read x` under the register model |

This is the core intuition of CAP. **B cannot both know the latest value with certainty and immediately return a valid value if all needed information is blocked.**

### 5.1. What If A Does Not ACK the Write?

A can wait for quorum/leader consensus before responding. When conditions aren't met, it refuses to confirm the write—the standard choice on consistency-first write paths.

In that case, request W **is not fulfilled under the write contract**, meaning write availability in the isolated portion is traded off.

### 5.2. What If Independent Writes Are Accepted on Both Sides?

~~~~text
Client W1 -> A: x=1, success
Client W2 -> B: x=2, success
~~~~

If the two sides cannot communicate, conflict resolution is needed once the network heals. A system can:
- Retain multiple versions and require merging.
- Pick a winner by timestamp/version.
- Use CRDTs if operations support safe merging.
- Use a business workflow to resolve discrepancies.

There is no **automatic global linearizable order for both ACKed writes** simply because both sides allowed independent updates during the partition.

### 5.3. Assumptions in the Example Matter

Step 4's conclusion relies on:
- The write on A **completed** before the read on B started.
- The read on B targets the **same object/contract**.
- B has no alternate channel to learn the write's outcome.
- The system must be correct across all valid histories, not just lucky normal runs.

If the write and read overlap, or data routes to an alternate reachable source, the concrete analysis changes.

## 6. On Healthy Networks, There Is No "Must Drop One Letter" Rule

CAP states **limits in histories containing partitions**. When nodes communicate well, a system can deliver:
- Linearizable reads.
- Linearizable writes.
- High availability.
- Replication and failover.

For example, a cluster with an elected leader, quorum writes, and an appropriate read path can handle normal workloads with strong C and A. Even if one link drops while a majority remains connected, parts of the cluster can keep serving.

Therefore, **"CP means unavailable even in normal times"** is a false inference.

### 6.1. Packet Loss Does Not Automatically Halt the Whole Cluster

A partition might split a 5-node cluster into a group of 3 and a group of 2. A majority-based protocol can continue operating in the group of 3 while the group of 2 lacks quorum for quorum-requiring writes.

~~~~text
Group 1: Nodes A, B, C  <--- 3/5: can reach majority
                       X
Group 2: Nodes D, E     <--- 2/5: cannot reach majority
~~~~

In that situation:
- Writes to the group of 3 **can** continue succeeding.
- Writes to the group of 2 may be rejected or wait.
- Reads in the group of 2 may be served under weaker consistency if the API allows, or blocked for strong reads.
- Services unaffected by this partition keep running normally.

**Availability is a property of an operation, path, and node group at a given time**, not an absolute label across all requests.

## 7. Replace "Pick Two" with "During a Partition, Which Operation Prioritizes What?"

A practical matrix:

| Operation | Healthy Network | When a Region Lacks Quorum | Reason |
| --- | --- | --- | --- |
| Browse product listing | Read nearest index | May return stale index with freshness label | Discovery UX tolerates bounded staleness |
| View product details | Read source or fresh projection | Fallback or indicate not yet synced | Balance freshness and UX |
| Increment view count | Write counter/event | Write locally if reconciliation is acceptable | Analytics can be eventual |
| Reserve stock | Conditional reserve at authority | **Do not** confirm without safety conditions | Prevent overselling |
| Create payment | Write idempotent ledger/provider | UNKNOWN/PENDING if outcome unverified | Never double-debit |
| Revoke permissions | Check authoritative policy | Fail closed if policy check unavailable | Stale auth has severe consequences |
| Social feed | Respect causal dependencies | Read cache and wait on dependencies | Causal ordering matters |
| Record telemetry logs | Async ingest | Durable local queue if contract permits | Event intake decouples from processing |

This table does not say every operation on the same database must share the same consistency level. An application can build **multiple storage paths** or **multiple consistency levels** for different goals.

### 7.1. Choose by Invariant, Not by Brand

The design question should be:

> "During a partition, which stale data is the system allowed to return, which writes may it accept, and which actions must stop to avoid breaking business rules?"

Do not merely ask:

> "Which database is more AP?"

A broad category label fails to describe the exact operation paths you need to protect.

## 8. One System Can Mix CP-Like and AP-Like Access Paths

Consider e-commerce:

~~~~mermaid
flowchart LR
    USER["User"] --> SEARCH["Search API"]
    USER --> CHECKOUT["Checkout API"]
    SEARCH --> IDX[("Eventual search index")]
    CHECKOUT --> INV[("Inventory authority")]
    CHECKOUT --> ORD[("Order/operation ledger")]
    INV --> EVENTS["Outbox / CDC"]
    EVENTS --> IDX
~~~~

During a partition:
- **Search API** can return product listings from a slightly stale index along with a freshness timestamp.
- **Checkout API** can refuse to reserve stock if it cannot reach the authority or lacks quorum.
- **Order status API** can return UNKNOWN/PENDING for an unresolved commit.
- **Analytics** can accept events into a local queue and sync later.

This application cannot be meaningfully described with a single **AP** or **CP** sticker.

### 8.1. A Single Flow Can Have Steps with Different Consistency Needs

Example:

~~~~text
GET /search?q=book
  -> Eventual search index

POST /checkout
  -> Read current price at authority
  -> Conditional reserve stock
  -> Create order with idempotency key
  -> Outbox event
  -> Search index updates later
~~~~

Even if the search query is slightly stale, a conditional guard at checkout preserves **business correctness** despite imperfect search freshness.

### 8.2. Never Disguise Failed Operations as Success

During a partition, the checkout API might record a local "order intent" and return:

~~~~json
{
  "operationId": "OP-101",
  "status": "PENDING_CONFIRMATION"
}
~~~~

That is a **different product/contract** from:

~~~~json
{
  "operationId": "OP-101",
  "status": "CONFIRMED",
  "stockReserved": true
}
~~~~

Without proof that stock was reserved under the invariant, the API **must not** pretend to be confirmed just to inflate HTTP 2xx availability charts.

## 9. CP and AP Are Shorthand Labels, Not Full Product Specifications

Commonly:
- **CP-like:** When lacking required information, prioritize strong consistency; some requests wait or reject.
- **AP-like:** During partitions, allow multiple sides to keep serving some operations under weaker semantics; requires convergence/conflict handling.

These are just **shorthand**. A real database can have:
- Both a linearizable read mode and an eventual read mode.
- Conditional writes on one partition and scans/reads from another replica.
- Leader/quorum for metadata yet asynchronous replication for data.
- Local transactions yet a global eventual read model.
- Strong single-item reads without multi-item snapshots.
- Consistency behavior varying by region, leader, replica, and failover state.
- Writes succeeding on a majority while failing on the minority.

**Never read a product landing page and assume every API sits at one point on the CAP triangle.**

### 9.1. A Database Can Guarantee Strong Consistency per Key, Not Across Keys

If key A and key B are managed independently, individual reads/writes may be linearizable by contract, yet reading A+B together does not automatically become a snapshot transaction.

The same CP label does not tell you:
- Whether multi-key atomicity exists.
- Whether serializable transactions exist.
- Whether snapshot reads exist.
- Whether cross-partition pagination sees a consistent point in time.

### 9.2. What Does "CA Database" Mean?

Saying "CA" can make sense **within a model without network partitions**, or when deployed as a single-node object under a different failure model. Yet in any real distributed system, assuming P never happens is **accepting an operational risk**, not repealing physics.

A cluster may **not be designed to continue functioning cleanly during a partition**, which is not the same as getting C+A+"drop P" for free. When a partition actually hits, that system may hang, error out, or produce invalid histories.

### 9.3. "An AP Database Always Allows Reads/Writes in Every Region"

False if:
- Nodes crashed or lost storage.
- Requests cannot route to any replica.
- Capacity/throttling limits trigger.
- A partition does not hold the key.
- The service allows regional reads but disallows local writes.
- Business conflicts require rejection.
- A specific operation's consistency mode requires a coordinator.

Claims about guarantees hold **only under explicitly stated fault models and APIs**.

## 10. Quorums Are Not a Magic Spell Guaranteeing CAP Correctness

A common way to implement strong writes/reads relies on quorums.

Suppose there are **N=3 replicas**, and the app requires:
- **W=2** replicas acknowledging a write.
- **R=2** replicas participating in a read.

Under a given replica model:

\[
R+W>N
\]

so the read quorum and write quorum **must overlap on at least one replica**, assuming they draw from the same stable set of N replicas.

With N=3, R=W=2:

\[
2+2>3
\]

This intersection property is useful when building consistent protocols.

### 10.1. Quorum Overlap Alone Does Not Make It Linearizable

You must verify:
- Does the replica with the **latest** data return the right version?
- Does the read perform reconciliation, read repair, or version selection?
- Are there leader terms/ballots or proper ordering rules?
- Can membership change concurrently?
- Under what durability condition is a write ACKed?
- Can sloppy quorums / hinted handoff use nodes outside the original replica set?
- How are concurrent reads/writes ordered?
- Can reads hit caches or non-quorum replicas?
- Are two leaders prevented by fencing tokens?

**R+W>N is a set-intersection condition in a simplified model, not a complete proof of linearizability for any database.**

### 10.2. A 2–1 Partition

~~~~text
Nodes A, B: can communicate with each other
Node C: isolated from A, B
~~~~

Under a protocol requiring 2/3:
- A/B can complete writes reaching quorum.
- C alone cannot confirm writes requiring that quorum.
- A/C or B/C cannot communicate.
- Strong read paths at C may block or time out.

"One side kept working" **does not mean the whole cluster achieved CAP availability**, because requests hitting live node C cannot be served per contract.

### 10.3. Is Picking R=1, W=2 "AP"?

In a single-replica read setup, R=1 lets some reads succeed when only one node is reachable, though they **may be stale** depending on the protocol. Meanwhile, W=2 writes at the minority still fail. Those are **two different tradeoffs for two request types**.

Avoid labeling an entire system from a single R/W pair.

### 10.4. Sloppy Quorums Differ from Original-Replica-Set Quorums

In some leaderless designs, writes may be accepted by fallback nodes when primary replicas are unreachable and forwarded later. That boosts write intake, yet read quorums on the primary replica set are not guaranteed to see those writes immediately.

When discussing R+W>N, specify **which node set the quorum is drawn from**. Never apply the inequality mechanically if membership changes or writes land on substitute nodes.

## 11. Leaders and Failover: Where Do You Choose C vs. A?

A single-leader system typically routes writes through the leader. If the leader is isolated:
- A qualified group may elect a new leader per protocol.
- An unqualified group may reject or wait on writes.
- Writes that did not clearly commit may end up in an unknown state.
- During failover, availability drops temporarily.

### 11.1. Split-Brain and Fencing

If two groups both believe they hold leadership and simultaneously ACK conflicting writes without protection rules, the system can produce non-linearizable histories.

A sound protocol needs mechanisms such as:
- Majority/consensus decisions.
- Leader terms/epochs.
- Fencing tokens.
- Log commit indexes.
- Step-down rules when safety conditions fail.
- Reconciliation/rollback procedures for uncommitted operations per contract.

**Adding a load balancer or heartbeat checks alone** does not eliminate split-brain during network partitions.

### 11.2. Leases Also Depend on Timing Models

Some designs use leader leases or read leases to lower latency. Proving safety requires concrete assumptions about clock drift, lease expiration, and fencing. If a lease expires on one side while the old node can still write to storage that does not check epochs, two writers can operate concurrently.

Never treat a Redis TTL key or a cached leader flag as proof of linearizable ownership if the underlying storage fails to validate **fencing epochs**.

### 11.3. Commit Timeout Does Not Equal Rollback

A client sends a write to the leader and then loses connectivity:

~~~~text
Write may not have arrived.
Write may be waiting for quorum.
Write may have committed with a lost ACK.
Write may be rejected during a leader change.
~~~~

Clients must distinguish **COMMITTED, REJECTED, and UNKNOWN**. Blindly retrying with a new operationId risks duplicate side effects—especially for increments, debits, and order creation.

CAP does not replace **idempotency and transaction outcome reconciliation**.

## 12. PACELC: Tradeoffs Exist Even Without Partitions

The CAP slogan often gets invoked to explain every performance question. Yet when the network is healthy, distributed systems still balance **latency and consistency**.

The **PACELC** model is commonly stated as:

> **If there is a Partition (P), trade off Availability (A) vs. Consistency (C); Else (E)—when there is no partition—still trade off Latency (L) vs. Consistency (C).**

~~~~text
Partition occurred?
  |-- Yes -> which operations are served, and under which guarantees?
  |
  |-- No  -> how far must we sync/coordinate for fresh reads/writes?
             What is the latency cost?
~~~~

PACELC is a **thinking framework**, not a rigid product scorecard.

### 12.1. Local Replica Read Example

A user in Vietnam wants to read an account managed by a leader in a distant region.

- **Local eventual read:** fast because it hits a nearby replica.
- **Remote/strong read:** may need a trip to the leader/quorum or a consistent read protocol, adding RTT.
- **Session causal read:** can read locally if dependencies have arrived; otherwise waits or reroutes.

Without any partition, latency differences still exist. **CAP alone cannot tell you which option is fast**, because you must examine topology, data types, indexes, caching, RTT, protocols, and load.

### 12.2. Strong Reads Are Not Always Much Slower

If the leader sits close to users, RTT is low, or the read protocol is efficient, the difference can be small. If an eventual read scans a large uncached index while a strong point read hits a warm cache, the eventual read **can actually be slower**.

The right approach is **measuring p99 and cost on real access paths**, rather than using C/A/L letters as quantitative forecasts.

### 12.3. Tradeoffs Are a Spectrum, Not Binary

An API may provide:
- Stale reads bounded within a measured window, when supported mechanisms exist.
- Monotonic reads within a session.
- Read-your-writes.
- Causal reads with tokens.
- Strong single-item reads.
- Transactional snapshot reads.
- Eventual reads for feeds.

In reality, there is a **rich spectrum of contracts**, not just "strong" or "eventual."

## 13. Tradeoffs That CAP Does Not Cover

A NoSQL design must also choose across:

| Tradeoff Axis | Question to Answer |
| --- | --- |
| **Durability** | Which crashes/region outages do ACKed writes survive? |
| **Isolation** | Can concurrent transactions cause lost updates or write skew? |
| **Atomicity** | Are single or multiple items/partitions committed together? |
| **Freshness** | What are max and p99 replication/indexing lags? |
| **Latency** | How many round trips are needed, and across which regions? |
| **Throughput** | Where are hot partitions, leader bottlenecks, and replica I/O limits? |
| **Cost** | Cross-region bandwidth, replica count, indexes, WAL, compaction, storage? |
| **Data residency** | Is data legally allowed to cross regional borders? |
| **Security** | Do newly revoked permissions take effect immediately at every decision point? |
| **Operations** | How hard are recovery, failover, backup/restore, and reconciliation? |
| **Semantics** | Which concurrent conflicts are allowed, and how do they merge? |
| **User experience** | How must the UI communicate pending or stale states? |

CAP does not answer those questions directly.

### 13.1. Durability Differs from Consistency

A system can return reads consistent with current leader state yet still lose an insufficiently replicated/persisted write upon failure if configured that way. Conversely, a highly durable local queue can accept events safely without making them immediately visible across all regions.

**Never infer RPO/RTO from CP/AP.**

### 13.2. Atomicity Differs from Linearizability

Linearizable increments on one key do not guarantee two keys update or roll back together. If decrementing SKU stock and creating an Order span separate databases, you need supported transactions or sagas/compensation.

### 13.3. Technical Availability Differs from Business Completion

A Search API returning HTTP 200 with stale data is technically available, yet clicking "Buy" may fail at checkout. If search uses stale data to confirm purchases, the system can oversell.

Track **business completion rate** alongside HTTP availability.

## 14. Conflicts in Write-Accepting Systems: Where Is the Cost Paid?

Allowing two disconnected regions to accept writes independently avoids blocking users during a partition. Once the network heals, however, the system must reconcile versions lacking a clear causal relationship.

### 14.1. Last-Write-Wins Is Not "Zero Data Loss"

Example:

~~~~text
Initially:
  Customer.shippingAddress = "A"

Region VN:
  a: address = "B"

Region EU:
  b: address = "C"

Two concurrent writes, both ACKed in their own region.
~~~~

If a resolver uses last-write-wins, one write disappears from the **final value**. Replicas converge on B or C according to version/timestamp rules, yet **convergence does not prove the chosen winner matches user intent**.

Clock skew makes timestamp-based rules even less predictable.

### 14.2. Multi-Value Siblings and Business Resolvers

A system can store sibling versions:

~~~~json
{
  "addressCandidates": [
    { "value": "B", "version": "v-vn-12" },
    { "value": "C", "version": "v-eu-9" }
  ],
  "needsResolution": true
}
~~~~

This state **can serve reads while flagging that no single shipping address has been finalized**. UX must prompt the user or apply a business resolution policy.

### 14.3. CRDTs Only Solve Operations with Matching Algebra

Like counters, tag sets, or collaborative structures can be modeled with CRDTs so replicas merge deterministically.

However:
- A PN-counter can go negative.
- Add-wins vs. remove-wins carry different semantics.
- Duplicate updates still require event identity awareness depending on implementation.
- Invariants like **non-negative global ticket inventory** do not automatically hold just because counters converge.

**Convergence does not guarantee invariants remained unbroken during the partition.**

### 14.4. Escrow / Bounded Counters

With 100 units in stock, selling rights can be pre-allocated:

~~~~text
Region VN:   40 rights
Region EU:   35 rights
Region US:   25 rights
---------------------
Total:      100 rights
~~~~

Each region can sell within its granted rights even during temporary disconnects. Doing this safely requires protecting **grant/transfer/reclaim** operations so rights are never issued twice or "duplicated" during failover.

Escrow is a specialized design improving **local availability while upholding an invariant**, not a disproof of CAP: the system **pre-allocated/bounded consumable rights**, so writes lacking rights must still wait or reject.

## 15. Multi-Region Turns "Availability" and "Consistency" into Geographic Questions

Suppose there are three regions: VN, EU, US:

~~~~text
VN <----replication----> EU
 \                        /
  \------ replication ---/
             US
~~~~

A partition might break only VN–EU while VN still talks to US and EU still talks to US. If routing/protocols can relay via US, **you must not assume two totally isolated islands** simply from one failed VN–EU link.

### 15.1. Real Network Topology Matters

Measure:
- Node/region connectivity matrix.
- Forward and return path reachability.
- Packet loss, jitter, and delay.
- App-to-DB links, not only replica-to-replica links.
- Leader and quorum voter placement.
- Post-failover request routing.

A neat two-hemisphere A/B diagram helps explain CAP, whereas production outages frequently involve **partial reachability**, not clean bisections.

### 15.2. Local Read, Global Write

A strategy might:
- Allow **local eventual reads** from nearby replicas.
- Send **strong writes** to the leader/quorum.
- Use **session tokens** to protect read-your-writes.
- Update full-text indexes asynchronously.

During a partition, local reads can keep working while global writes block. That is a **per-operation contract choice**.

### 15.3. Global Strong Constraints Have a Cost

To guarantee two regions never sell the same last unit, you need a sound decision mechanism:
- An authoritative primary/leader or quorum.
- Sufficiently strong transactions/conditional writes.
- Pre-allocated inventory rights.
- Halting confirmations in regions unable to uphold the invariant.

There is no "AP flag" that lets **two disconnected sides confirm selling the same last item** while upholding a single-sale global history.

## 16. Examples Showing NoSQL Products Do Not Carry One Single Label

### 16.1. MongoDB

MongoDB has replication, elections, write/read concerns, transactions, and distinct read modes. Reads can target primary or secondaries by choice; secondaries can lag. A transaction with appropriate concerns carries a different contract than **a secondary read**.

Thus saying "MongoDB is CP" and assuming every read is linearizable or every multi-region transaction has identical semantics is inadequate. Inspect **the command, collection, read preference, read concern, write concern, topology, and failover state**.

### 16.2. Cassandra

Cassandra offers tunable read/write consistency levels and replica/repair mechanisms. An application can pick faster levels that risk stale reads, or stricter levels requiring more replicas that may time out during partitions.

However:
- A consistency level alone does not make the whole system serializable.
- R+W>N is quorum-overlap intuition, insufficient for arbitrary concurrent histories.
- LWT/CAS has different semantics from standard writes.
- Counters and multi-partition workflows need separate analysis.

Never evaluate all Cassandra workloads with a single AP label.

### 16.3. DynamoDB

DynamoDB supports **strongly consistent reads** on eligible base-table read paths within service scope, while **Global Secondary Indexes** update asynchronously and only support eventual reads under that contract. Transactions and global replication carry their own semantics.

One app can:
- Use conditional UpdateItem on the base table to protect invariants.
- Use an eventual GSI to find candidates.
- Re-verify against the authoritative base table during checkout.

Overall behavior depends on **the access path**, not one label across the whole service.

### 16.4. Redis

Redis typically executes individual commands atomically on an instance, while replication, failover, and persistence carry separate guarantees. **Atomic INCR** does not prove a leader-ACKed write survives every failover under arbitrary configs, nor does it provide multi-node transactions.

An application using Redis for eventual caching and another database for ledgers offers two very different contracts.

### 16.5. Search / Read Models

OpenSearch/Elasticsearch or an asynchronous index can lag behind source commits due to update pipelines and refresh intervals. That is **read-model freshness**, not proof that source database writes abandoned linearizability.

**For every product:** replace marketing labels with a table of **API → consistency mode → scope → failure behavior → durability → cost**.

## 17. Distinguishing Partitions from Other Common Failures

High latency can stem from many causes:

| Symptom | Necessarily a CAP Partition? | What to Check |
| --- | --- | --- |
| SSD/compaction spikes write p99 | No | Disk I/O, queues, write stalls |
| Leader election | May accompany network faults or crashes | Term, quorum, failover |
| Network delay jumps from 10 ms to 2 s | Can become indistinguishable from failure within deadlines | RTT, timeout policies, paths |
| Search index lags 5 seconds | Not necessarily | Broker lag, refresh, indexer |
| Single node crashes | Crash differs from two live nodes unable to talk | Quorum and replica placement |
| Two-way packet loss between regions | Can create a partition | Connectivity matrix |
| DNS returns wrong endpoint | Can cause routing failures | Resolver, proxy, client config |
| Rate limiting / throttling | No | Provisioned capacity, hot keys |
| Application bug returns wrong data | No | Logic, cache invalidation, isolation |
| Clock skew | Not necessarily | Leases, LWW, timestamp ordering |

**Do not use CAP as a catch-all explanation for every NoSQL incident.** It models one specific boundary, not a replacement for profiling and observability.

### 17.1. Network Timeout Does Not Prove Uncommitted

When a client sends COMMIT and times out, the server may have committed and lost the ACK. Clients should treat the outcome as **UNKNOWN** and retry/reconcile with the **same operationId** per contract.

CAP analysis does not solve **idempotency** or commit-outcome lookup for you.

### 17.2. One Blocked Request Does Not Prove the Entire Database Is "CP"

A write lacking quorum may block while an eventual read succeeds, or another shard keeps operating. Look at **the request type** and **the involved node set**.

## 18. Build a Decision Table Instead of a Marketing Triangle

Before choosing storage, build a table at the **business action** level:

| Action | Stale Reads Allowed? | Write ACK Allowed in Isolated Region? | Invariant | Behavior When Conditions Missing |
| --- | --- | --- | --- | --- |
| Feed timeline | Yes, within allowed bound | May accept local events | Preserve dependencies if causal promised | Render stale with label |
| Read product listing | Yes | N/A | Discovery only | Return cache or degrade |
| Order last 1 SKU | Not for final decision | **No**, unless valid escrow rights held | No oversell | PENDING/REJECTED or wait |
| Debit wallet | No | Never confirm without authority | No double debit | UNKNOWN then reconcile |
| Record metric | Possibly | Can durably enqueue locally | No loss beyond allowed RPO | Queue/ack per contract |
| Change admin role | No wrong policy allowed | May store intent without global effect | Authorization safety | Block sensitive decisions |
| Comment after Post | Delayed, never causally inverted | Can buffer until dependency visible | Causal ordering | Wait/buffer/fallback |

Add columns for:
- **Source of truth**.
- **Atomicity/isolation scope**.
- **Failure model**.
- **Write/read concern**.
- **Timeout and retry semantics**.
- **Freshness/p99 SLOs**.
- **Replica/region coverage**.
- **Reconciliation owner**.
- **RPO/RTO**.
- **User-acceptable degradation paths**.

None of this information fits inside a CA/CP/AP label.

## 19. SLO Analysis: "Available" Yet Business-Broken?

A dashboard shows:

~~~~text
HTTP success:                 99.98%
Search response p99:          90 ms
Checkout response p99:       120 ms
Wrong confirmed orders:        12
Duplicate charge incidents:     2
~~~~

Looking solely at HTTP success rate makes the service appear healthy. Yet **wrong confirmed orders** are severe failures even when the API responds fast.

Distributed systems must track at least three dimensions:

1. **Operational availability:** share of requests fulfilled per contract.
2. **Freshness/consistency:** whether served requests observed valid state.
3. **Business safety:** whether invariants remained intact.

### 19.1. Error Budgets Must Distinguish Failure Types

An API can emit:
- 503 due to missing quorum: lowers availability while preserving safety.
- 200 with stale data: fine for search, wrong for inventory validation gates.
- 202 PENDING: valid if the API only promises intent intake.
- 200 CONFIRMED when stock wasn't reserved: severe contract violation.

**Never turn 503 into 200 just to make SLO charts look pretty without changing and publishing the semantics.**

### 19.2. SLIs to Measure Separately

| SLI | Sample Definition |
| --- | --- |
| Strong-operation success ratio | Share of operations requiring linearizable semantics completed validly within deadline |
| Weak-read freshness | p99 time from source commit to index query-visibility |
| RYW violation count | Session reads returning views older than previously ACKed state |
| Conditional-invariant violations | Instances of negative stock or two holders for one slot |
| Unknown-commit age | Age of operations unresolved after commit timeout |
| Minority partition rejection | Writes failing quorum in minority zones |
| Conflict resolution lag | Time to reconcile two concurrent versions |
| Recovery convergence time | Time for replicas to converge after network healing |
| Cross-region p99 | Latency broken down by region and consistency mode |
| Data-loss RPO | Data exposure window under published failover scenarios |

Never replace all of those with a single **"DB available 99.9%"** SLI.

## 20. Designing Java APIs Around Consistency Contracts

The service layer should express **business intent**, rather than calling one generic DB method with a boolean `useStrongConsistency` flag.

Java 21 example modeling read paths:

~~~~java
public enum ReadMode {
    EVENTUAL_FOR_DISCOVERY,
    CAUSAL_FOR_SESSION,
    AUTHORITATIVE_FOR_DECISION
}

public record ReadRequirement(
        ReadMode mode,
        String requiredSessionToken
) {}

public record ProductView(
        String productId,
        long priceMinor,
        boolean availableHint,
        long sourceVersion
) {}
~~~~

These types belong to the application model, not a universal NoSQL API. They force controller authors to **declare what the read is used for**.

### 20.1. Search and Checkout Need Distinct Read Paths

Application-layer design:

~~~~java
public final class ProductService {
    private final SearchIndex search;
    private final ProductAuthority authority;

    public ProductService(
            SearchIndex search,
            ProductAuthority authority
    ) {
        this.search = search;
        this.authority = authority;
    }

    // Discovery path: data may lag per contract.
    public ProductView searchPreview(String productId) {
        return search.findPreview(productId);
    }

    // Decision path: must read/verify authoritative source.
    public ProductView checkoutPrice(String productId) {
        return authority.readForDecision(productId);
    }
}
~~~~

This is **skeleton code**: interfaces are omitted and it is not meant to compile standalone. The key is that **readForDecision** must genuinely enforce the right read contract; a method named "strong" pointing at a stale cache provides zero strong consistency.

### 20.2. Protecting Inventory Invariants on Writes

A primitive:

~~~~java
public interface InventoryAuthority {
    ReservationOutcome reserveIfAvailable(
            String sku,
            long quantity,
            String operationId
    );
}

public sealed interface ReservationOutcome {
    record Confirmed(String reservationId)
            implements ReservationOutcome {}

    record Rejected(String reason)
            implements ReservationOutcome {}

    record Unknown(String operationId)
            implements ReservationOutcome {}
}
~~~~

The system must ensure:
- Quantity is validated.
- Condition **available >= quantity** and decrement execute inside a supported atomic/transaction scope.
- Retries with the same `operationId` never create two reservations.
- Commit timeouts map to UNKNOWN and reconciliation.
- Requests failing safety preconditions are never converted to CONFIRMED just to stay available during partitions.

### 20.3. Controlled Degradation Strategy

~~~~text
readProductForListing():
    try indexed read
    if index available:
        return ProductPreview(stalenessHint)
    else:
        return cachedPreview if within UX policy
        or unavailable

reserveStock():
    try authoritative conditional transaction
    if committed:
        return CONFIRMED
    if definite business conflict:
        return REJECTED
    if timeout/unknown:
        return UNKNOWN with operationId
    if missing quorum:
        do not fake confirmation
~~~~

This structure gives the app **flexible availability on discovery paths** while keeping **safety on transactional paths**. That is a product decision, not "picking CP" for the whole service.

## 21. Failure Models Must Include Crashes, Partitions, and Recovery

Real deployments never face a clean textbook partition alone. Combine:

- Full link loss A↔B.
- Asymmetric loss A→B or B→A.
- Leader crash mid-commit.
- Replica restarting from an old snapshot.
- Client disconnecting after sending a write before receiving ACK.
- Partition healing followed by log replay.
- Duplicate or out-of-order messages.
- Slow or full disks.
- Quorum membership changes during failover.
- Search index / CDC lag after source recovery.

Failures interact. For example, once a partition heals, **replication replay** can spike CPU/I/O, pushing p99 up even though the network is healthy again.

### 21.1. Safety and Liveness

**Safety:** Nothing bad ever happens—e.g., two bookings holding the same slot.

**Liveness:** A requested operation eventually completes under appropriate conditions.

During partitions:
- Preserving safety may require **waiting on or rejecting** certain operations.
- Maintaining responsiveness may require **relaxing some guarantees** and resolving conflicts later.

Never judge liveness solely by 30-second success rates, and never judge safety solely by whether a final counter looks right. You need **operation histories and invariants**.

## 22. Testing CAP via Fault Injection

Never declare "this cluster is AP" just because killing one node leaves the API returning 200. Tests must create **partitions between live nodes**, control request routing, and track which operations were ACKed.

### 22.1. Preparation Steps

1. Document topology (nodes, replicas, regions, leader, quorum).
2. State the read/write contract for every endpoint.
3. Seed data with known initial values and versions.
4. Record `operationId`, invoke time, response time, and outcome for every request.
5. Distinguish **completed, rejected, timed-out, and unknown** requests.
6. Track logs/terms/epochs, replica offsets, and network connectivity.
7. Run in an safely isolated environment; **never sever production links recklessly**.

### 22.2. Failure Matrix

| Scenario | Operations | What to Verify |
| --- | --- | --- |
| Healthy cluster | Normal strong reads/writes | C+A coexist when unpartitioned |
| 2–1 partition with N=3 | Write to both majority and minority | Only qualified commit paths ACK per contract |
| Partition between two active regions | Concurrent writes to same key | Conflict or blocking matches semantics |
| Strong read on minority | Read after majority write ACK | Must not return stale value labeled strong |
| Eventual read on minority | Same read | If stale returned, API semantics explicitly allow it |
| Client switches region | Read-your-writes after changing replica | No backward reads if session guarantees promised |
| Lost commit ACK | Drop response after DB commit | Retrying same operationId creates no duplicate |
| Sloppy quorum / handoff | Fallback node accepts write | Reads/recovery honor actual contract |
| Heal partition | Reconcile versions | Converges per rules; no unauthorized dropped updates |
| Concurrent delete/update | One side deletes, other updates | Tombstone/conflict rules hold |
| Leader switch | Two nodes think they are leader | Fencing/terms block split-brain writes |
| Strong inventory | Both regions reserve last item | Zero double confirmations |
| Search lag | Source writes, index lags | Checkout never relies on stale index |
| Slow link vs. dead link | RTT jumps sharply | Timeouts/failover do not corrupt data |
| Quorum membership change | Add/remove voters during partition | Never form two disjoint quorums |
| Recovery under load | Heavy replay/repair traffic | Bounded p99, backlog, and headroom |

### 22.3. Minimal Linearizability Test

Suppose register x:

~~~~text
Initial x=0.

1. Induce partition A|B.
2. Send WRITE x=1 to A.
3. If WRITE returns SUCCESS:
     after ACK time, send READ x to B.
4. If READ returns SUCCESS:
     inspect value and history.
5. If READ times out / rejects:
     record availability tradeoff.
6. If WRITE fails:
     do not treat it as committed when asserting reads.
~~~~

For thorough testing, use a **history recorder and linearizability checker** over invoke/return intervals rather than checking a single read/write pair. Handle timed-out operations carefully as UNKNOWN rather than blindly marking them failed.

### 22.4. Never Rely Solely on Wall Clocks as Proof

When clients on different hosts suffer clock skew, log timestamps may misrepresent true ordering. Do:
- Sync clocks where possible.
- Use test orchestration so the Read is dispatched **only after** Write ACK arrives.
- Maintain per-client ordering.
- Log invoke/return with unique operationIds.
- Reconcile state post-recovery.

A test where Write and Read overlap can return a stale value **without violating linearizability**.

## 23. Benchmarking Latency, Availability, and Freshness Tradeoffs

A hypothetical setup:

~~~~yaml
experiment: cap-not-pick-two
topology:
  regions: [VN, EU, US]
  replicas: 3
  leaderElection: enabled
workload:
  offeredWritesPerSecond: 5000
  offeredReadsPerSecond: 20000
  operations:
    - eventual_product_search
    - authoritative_price_read
    - conditional_inventory_reserve
    - idempotent_order_create
    - telemetry_append
faults:
  - healthy
  - region_partition
  - asymmetric_packet_loss
  - slow_inter_region_link
  - leader_failover
  - lost_write_ack
  - replay_after_heal
measure:
  - per_endpoint_success_and_rejection_rate
  - p50_p95_p99_per_consistency_mode
  - stale_read_version_and_age
  - linearizability_history
  - business_invariant_violations
  - unknown_commit_age
  - replica_lag_and_recovery_time
  - conflict_resolution_latency
  - queue_backlog_and_disk_IO
~~~~

This is an **illustrative specification**, not an executable command. Depending on the product, leader election, quorum, and consistency settings vary or are provider-managed.

### 23.1. Hypothetical Results

| State | Strong Reserve Success | Eventual Search Success | Strong Read p99 | Search p99 | What to Watch |
| --- | ---: | ---: | ---: | ---: | --- |
| Healthy | 99.99% | 99.99% | 75 ms | 45 ms | No partition |
| Partition, majority side | 99.7% | 99.9% | 110 ms | 70 ms | Failover/retries |
| Partition, minority side | 0% in isolated zone | 99.0% | Timeout/503 | 55 ms | Search may be stale |
| Post-heal | 99.8% | 99.9% | 140 ms | 95 ms | Replay/repair backlog |

**All figures are hypothetical.** Reading the table requires knowing how traffic routes and how "success" is defined:
- 0% strong reserves in the minority can represent **intentional invariant protection**, not a correctness bug.
- 99% search success can still serve stale data; check the **freshness SLI**.
- Strong read p99 computed only over successful requests ignores timeouts; always report **error rate alongside latency**.
- Post-heal, the system may still need conflict resolution and repair.

### 23.2. Split SLIs by Endpoint

Sample metrics:

\[
Availability_{\text{strong}} =
\frac{\text{Strong operations completed validly per contract}}
{\text{Total strong operations requested}}
\]

\[
Freshness_{5s} =
\frac{\text{Source changes query-visible within 5 seconds}}
{\text{Total valid changes in evaluation set}}
\]

\[
InvariantViolationRate =
\frac{\text{Actions violating invariant}}
{\text{Total relevant actions}}
\]

Define denominators rigorously: timed-out requests, retries, duplicate operationIds, and not-yet-visible changes must not be **silently excluded** simply because they are hard to measure.

## 24. Runbook When Cluster Partitions Yield Divergent API Behaviors

### Step 1 — Confirm a Real Partition

- Check connectivity between **surviving nodes**.
- Identify blocked direction, latency, and packet loss.
- Inspect current leader/quorum/term.
- Separate client routing failures from replica partitions.
- Check disk, CPU, GC, and network saturation before blaming CAP for every timeout.

### Step 2 — Identify Affected Operations

- Strong reads/writes or eventual search?
- Which paths enforce non-negative / uniqueness invariants?
- Did any client receive an ACK and then read stale data?
- Are operations sitting in UNKNOWN after commit timeouts?
- Which regions still have quorum/authority?

### Step 3 — Protect Critical Business Logic

- Never confirm checkout without reserving stock per contract.
- Never re-debit when payment outcome is UNKNOWN.
- For sensitive permissions, fail closed or query an authoritative source.
- Permit stale reads only on **explicitly disclosed** endpoints.
- Return PENDING/UNKNOWN if only a local intent exists without authoritative commit.
- Preserve `operationId` and audit trails for reconciliation.

### Step 4 — Recover Without Creating New Conflicts

- Confirm which node holds leadership; enforce fencing/terms per protocol.
- Never force two leaders to accept writes simultaneously.
- Never recklessly purge tombstones, hinted handoffs, or repair metadata.
- Allow replication to catch up and resolve concurrent writes per rules.
- Reconcile inventory, ledgers, and orders.
- Guard against **retry storms** from clients/gateways once connectivity returns.

### Step 5 — Evaluate True Outcomes

- Were there any linearizability or invariant violations?
- Did any reads exceed disclosed staleness bounds?
- How many operations remain UNKNOWN?
- What were time-to-recovery and conflict resolution lag?
- How were availability, p99, and freshness SLOs impacted?
- Do routing, quorum placement, retry/idempotency, or degradation modes need updates?

**Never dismiss an issue as "normal CP behavior" without auditing endpoints that advertised different contracts.**

## 25. Misleading Claims and How to Fix Them

| Overly Simplistic Claim | More Useful Phrasing |
| --- | --- |
| "CAP forces picking two of three." | When a partition deprives nodes of needed information, you cannot simultaneously guarantee linearizability and CAP availability for all operations. |
| "CP means unavailable." | Operations lacking quorum may block, while other operations or regions keep serving. |
| "AP means always available." | Certain operations can proceed under weaker contracts during partitions; crashes, capacity, and routing still cause errors. |
| "CA means no partitions." | CA holds only under a no-partition assumption or restricted fault model; networks don't guarantee that forever. |
| "CAP Consistency is ACID C." | CAP C relates to linearizability, distinct from ACID business invariants. |
| "AP has no consistency." | Can still provide eventual, causal, per-key ordering, and monotonic sessions. |
| "CP has no eventual reads." | One system can offer multiple read modes per access path. |
| "Quorum means linearizable." | Requires a complete protocol: membership, versions, leaders/ballots, concurrency, read paths. |
| "R+W>N suffices everywhere." | Only set intersection in one model; sloppy quorums, dynamic membership, and protocol details matter. |
| "Timeout proves write failed." | Commit may have succeeded with lost ACK; track UNKNOWN and reconcile by operationId. |
| "Two replicas returning different values means the DB is broken." | Valid under disclosed eventual contracts, invalid for strong reads. |
| "CAP predicts performance." | CAP does not quantify p99; measure RTT, contention, caches, and PACELC tradeoffs. |
| "Picking AP avoids coordination costs for free." | You pay in conflict resolution, anti-entropy, reconciliation, and invariant design. |
| "Strong consistency solves overselling." | Still requires conditional guards/transactions and proper invariant scope. |
| "Search cache is up so the system is safe." | Checkout and security still require authoritative sources. |
| "Availability just means HTTP 200." | Responses must match contract; a business-wrong 200 is not success. |
| "Every DB endpoint is CP or AP." | Specify per operation, per read mode, per partition, and per failure state. |
| "No partition means zero tradeoffs." | Latency, durability, isolation, cost, and freshness remain active choices. |
| "Causal consistency suffices for immediate global access revocation." | Causal does not guarantee real-time visibility across independent clients; policies may require stronger guarantees. |
| "CRDTs enforce all invariants without coordination." | CRDTs converge suitable algebras; hard quotas/stock need extra design. |

## 26. Case Study Exercise: Three-Region E-Commerce

An e-commerce platform has:
- **VN, EU, US**; each region runs client APIs.
- **10 million products**.
- **20,000 searches/sec** and **5,000 checkouts/sec** at peak.
- Search index updates asynchronously from the Product Store.
- Inventory uses a per-SKU authority/conditional transaction or an appropriate rights-allocation strategy.
- Payment service uses an external provider with merchant `operationId`.
- Orders stream to reporting via outbox/CDC.
- Portions of user data must remain within regional boundaries per policy.
- Search target: p99 under 200 ms, allowing bounded data lag per its own SLO.
- Inventory: **never confirm selling beyond actual stock**, even during partitions.
- Payment: **never double-debit the same intent**.
- During cross-region outages, APIs must report status honestly.

### Part A — Classify C/A/P Under Formal Definitions

Explain:
1. What does CAP C mean for a stock register?
2. What does CAP A mean for requests hitting non-failing nodes?
3. Why is network partitioning not an option you can drop by configuring "CA"?
4. Why is a 99.99% availability SLO not the same definition as CAP A?

### Part B — Two Replicas Unable to Communicate

Initially x=0. Region A ACKs `write x=1`. After the ACK, Region B receives no information and a client starts a strong read of x at B.

List B's options: **return 0, wait, return error, reroute elsewhere, return UNKNOWN**. For each option, determine whether it fulfills the read under the same contract and how it trades off consistency vs. availability.

### Part C — Quorums and a 3-Node Partition

Assume N=3, W=2, R=2 in a stable quorum model. A/B are together and C is isolated.

1. Which group can satisfy a write quorum?
2. Can C unilaterally ACK a strong write?
3. If C returns a stale read, can that request be called a strong read?
4. Why does R+W>N fail to prove linearizability if sloppy quorums or faulty leader failover occur?
5. If the app runs eventual reads at C while checkout requires strong writes, how should the two contracts be specified?

### Part D — Checkout and Search

Search in EU shows **1** item left. A customer in VN already reserved the last item at the inventory authority, while the EU index hasn't updated yet.

1. Can EU search return "in stock" under an eventual contract?
2. What must EU checkout do before returning CONFIRMED?
3. May it return HTTP 200 CONFIRMED if it only enqueues the request locally?
4. Design UI messaging for PENDING / OUT_OF_STOCK / UNKNOWN.
5. How do you separate the **stale stock display** metric from **oversell invariant violation**?

### Part E — Partition and Retries

The payment provider processed the capture, yet checkout lost the ACK.

1. May the client generate a new `paymentOperationId` to retry?
2. How should merchant references / idempotency keys be used?
3. While the outcome is unknown, what status should the UI display?
4. Does CAP directly solve lost ACKs or exactly-once execution?

### Part F — AP Conflicts

A user updates their shipping address in VN and EU while both regions are isolated. Both writes are ACKed.

Compare:
- Last-write-wins.
- Multi-value siblings.
- Business-policy merge.

Where can user intent be lost? Which audits, merges, or versions are needed? Why does eventual convergence not mean both edits were preserved intact?

### Part G — PACELC and Latency

No partition exists. Strong price reads from VN must contact a distant regional leader; eventual listings read a local replica. Build a table comparing **RTT, p99, freshness, business risk, and cost** for both paths. Why can you not conclude strong reads are 10x slower than eventual reads solely from the consistency label?

### Part H — Fault Injection and Dashboards

Design at least eight scenarios:
1. Healthy.
2. 2–1 partition.
3. Read from minority after majority ACK.
4. Conflicting dual-active writes.
5. High network delay without full disconnection.
6. Lost ACK after commit.
7. Leader failover / split-brain attempt.
8. Heal partition and conflict reconciliation.
9. Search lag during checkout.
10. Replica restart from stale snapshot.

For each test, specify:
- Which operations are sent?
- Which ACKs are received?
- Which contract is required?
- Which outcomes are valid?
- How are latency, errors, freshness, unknown operations, conflicts, and invariants measured?

### Part I — Write an Architect's Response

A colleague concludes:

> "We choose AP because we want high uptime, so we'll use cached data to confirm payments. A CP system definitely can't work for multi-region users."

Critique this using CAP definitions and propose **an architecture separating eventual search, authoritative checkout, idempotent payments, and async outbox**. Spell out behavior when a region loses quorum rather than simply calling the system "hybrid."

### Solution Hints

A sound solution can:
- Serve **eventual search** with a freshness SLO and last-updated timestamps where helpful.
- Maintain a **conditional/transactional inventory authority** or safely allocated escrow rights.
- Use **`operationId`** to handle retries and UNKNOWN commits.
- Sync indexes/reporting via **outbox/CDC**.
- When quorum is missing, return **PENDING / temporarily unavailable** for checkout instead of faking CONFIRMED.
- Post-partition, run **reconciliation** and verify stock/ledger invariants.
- Measure **availability, p99, stale reads, and business safety** per endpoint.

No single **CP** or **AP** label fully captures this architecture.

## 27. Pre-Decision Question Checklist

Before picking a NoSQL system "because of CAP," be ready to answer:

1. **What specifically is C?** Linearizable reads/writes, causal, snapshot, or transaction consistency?
2. **How is A measured?** Formal CAP availability or a 99.95% under 500 ms SLO?
3. **Which partition is modeled?** Two replicas, three regions, asymmetric links, client-to-DB, or leader-to-follower?
4. **Which nodes stay alive and receive requests?**
5. **Which operations may still be served without quorum?**
6. **Are stale reads explicitly disclosed in the API?**
7. **At what milestone is a write ACKed?** Memory, WAL, quorum, consensus commit, or outbox enqueue?
8. **Do strong reads actually hit the primary/quorum path?**
9. **How are concurrent writes and deletes handled?**
10. **Are inventory/permission/payment invariants guarded explicitly?**
11. **Do post-timeout retries have idempotency and reconciliation?**
12. **When the partition heals, how do replicas converge?**
13. **On healthy networks, how do p99 and cost differ between strong and eventual paths?**
14. **Do read models/caches/search have freshness SLOs and fallbacks?**
15. **Have real network partitions been tested across live nodes?**
16. **Are sufficient operation histories recorded to verify linearizability?**
17. **Are timeouts included when reporting SLOs and p99?**
18. **Have failover, RPO/RTO, snapshots, and repair been verified?**
19. **When a contract cannot be met, what does the API tell users?**
20. **Which paths fail open, and which must fail closed?**

**Conclusion:** **"Pick two out of three" is a rough mnemonic, not a database classification rule or architectural decision framework.** CAP sets a boundary when network partitions prevent nodes from exchanging information: a system cannot simultaneously guarantee **linearizable consistency** and **CAP-defined availability** for every request in that model. Yet on healthy networks, those guarantees can coexist; under faults, systems can **prioritize differently per region, endpoint, read/write mode, and business invariant**. Quorums, leaders, replication, causal context, PACELC, durability, idempotency, and conflict resolution each require dedicated analysis. Replace "does this database pick CP or AP?" with a testable question: **"In a concrete failure history, what may this operation return, what must it wait for, what must it never corrupt, and how do we prove it through measurement?"**
