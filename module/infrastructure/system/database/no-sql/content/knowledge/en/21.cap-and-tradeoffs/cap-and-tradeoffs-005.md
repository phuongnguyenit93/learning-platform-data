# CAP Availability vs. Operational Availability Metrics

## 1. When the Service Is Still Running Yet Users Cannot Complete Their Task

Suppose a ticketing app runs across two infrastructure regions. During a connectivity incident:

- Users can still view event listings from cache.
- One region still returns search results within 100 ms.
- The last-seat reservation feature rejects transactions because quorum cannot be reached.
- Health check APIs return HTTP 200 on running machines.
- Many customers time out during checkout.

So does the system have **availability** or not?

We must separate two questions:

1. **CAP Availability:** When parts of a distributed system lose connectivity, does the algorithm continue answering requested operations at non-failing nodes while preserving strong consistency?
2. **Operational availability:** What percentage of real user requests are handled accurately, fast enough, over a measurement window?

A system may keep answering certain requests under eventual consistency while having a terrible operational SLI due to overload or bugs. Conversely, a system using quorum/consensus for critical transactions can achieve a very high uptime SLO under normal conditions.

This lesson belongs to the **CAP and Tradeoffs** chapter of the **Database No SQL** module. The goal is to properly understand both meanings of availability, evaluate behavior during network partitions, and build operational availability metrics.

After this lesson, you should be able to:

- Distinguish CAP Consistency, Availability, and Partition tolerance.
- Understand why partitions create a tradeoff between responding on all sides and linearizability.
- Avoid stamping permanent CP/AP labels on a database brand.
- Choose policies per operation: catalog reads, seat reservations, payments, permission revocations.
- Design SLIs/SLOs/SLAs, error budgets, burn rates, latency, and freshness.
- Understand failover, RTO/RPO, degradation, and outage causes beyond CAP.
- Build verifiable metrics, dashboards, alerts, and fault tests.

## 2. Which Properties Does the CAP Theorem Address?

### 2.1. C — Consistency

In the CAP statement, Consistency has a strong meaning, typically described by **linearizability**: operations on shared state can be placed in a single total order compatible with real-time ordering between non-overlapping operations.

Example:

~~~text
Client A: PUT K=2 -> success.
Afterward Client B: GET K -> ?
~~~

If GET is promised to be linearizable and no other mutations occurred, B must not return the stale K=1 after A's PUT has completed.

This differs from **eventual consistency**, where lagging replicas may temporarily return K=1, provided they converge under required conditions.

### 2.2. A — Availability

Availability in the CAP model is a **liveness** property: every request received by a non-failing node must eventually receive a valid response according to the operation specification.

You cannot satisfy availability simply by returning an immediate infrastructure error:

~~~http
HTTP/1.1 503 Service Unavailable
~~~

If a system cannot serve a read/write per contract and always returns 503, merely emitting response bytes does not make the operation available.

However, distinguish a **valid business rejection** from a system failure. For example, attempting to reserve a seat already owned by someone else legitimately returns a business conflict. That is not the same as rejecting because the system lost decision authority during a partition.

### 2.3. P — Partition Tolerance

A partition occurs when messages between parts of the system are lost or severely delayed, preventing nodes from exchanging required state.

~~~text
Group A: node 1, node 2  |  Group B: node 3
                       X
                 Disconnected
~~~

Node 3 can keep running and serving local clients. The problem is it cannot be sure about recent mutations on nodes 1 and 2.

A real distributed system cannot eliminate the possibility of partitions by setting "P=false." You must specify behavior **when partitions occur**.

### 2.4. Not "Pick Two Out of Three" at All Times

The shorthand "pick any two" is misleading. More accurately:

> **When the network partitions, you cannot simultaneously guarantee strong consistency and CAP availability across all sides touching the same state.**

When the network operates normally, many systems can both serve requests and maintain linearizability within their designed scope.

CAP also does not claim that consistency-first systems always suffer downtime, nor that availability-first systems automatically achieve high uptime.

## 3. Two-Replica Partition Experiment

Initially:

~~~text
Replica A: K=0
Replica B: K=0
~~~

The link between A and B breaks. Client X talks to A; Client Y talks to B.

~~~mermaid
flowchart LR
    X["Client X"] --> A["Replica A"]
    Y["Client Y"] --> B["Replica B"]
    A -.- P["Network partition"]
    P -.- B
~~~

### 3.1. Writing on Side A

~~~text
t1: X sends PUT K=1 to A.
t2: A cannot reach B.
~~~

If A returns success immediately, B may not yet know K=1.

### 3.2. Reading on Side B

After X receives success, Y starts GET K at B.

If B returns K=0, the system no longer satisfies linearizability for that pair of operations. If B rejects or waits until state can be verified, GET availability at B drops.

### 3.3. Both Sides Write

~~~text
Partition persists.
A: PUT K="red" -> success.
B: PUT K="blue" -> success.
~~~

When the network reconnects, the system needs conflict resolution rules: pick a winner, expose conflicts to the app, or merge using an appropriate data type.

Both sides returning success does not guarantee **both user intents are preserved**.

### 3.4. Key Condition

Neither side "did something wrong" through a simple logic bug. When disconnected, each side cannot know whether the other crashed, is congested, or is processing writes. That uncertainty is the root of the CAP tradeoff.

## 4. CAP Availability Is Not an Uptime Metric

### 4.1. Scope Is a Distributed Algorithm

CAP addresses an algorithm's ability to answer requests under a network fault model. It does not directly measure:

- HTTP 5xx rates.
- Gateway outage duration.
- p99 latency.
- Number of customers completing checkout.
- Percentage of containers in Running state.

Those are operational observations.

### 4.2. "Eventually Responds" Has No Built-In Deadline

The liveness model does not inherently promise a response in 200 ms, 2 seconds, or 30 seconds. Yet in a ticketing system, a 10-second request has already exceeded the UI timeout.

~~~text
CAP availability: Does a valid response eventually arrive?
Operational SLI:  Does a good result arrive within the deadline?
~~~

### 4.3. Non-Failing Nodes Differ from Healthy Service

A node can lose power, fill its disk, exhaust connection pools, or die from OOM. A live process can still mishandle payloads. Those faults hurt operational availability even though they are not the classic CAP partition scenario.

### 4.4. Different Endpoints Have Different Requirements

An application may choose:

~~~text
GET /catalog      -> eventual, bounded stale data allowed.
GET /my-profile   -> requires read-your-writes.
POST /reserve     -> requires atomic decision authority.
POST /payment     -> never allow duplicate confirmations.
GET /analytics    -> accepts delayed update watermarks.
~~~

Never force all operations into one CP or AP label.

### 4.5. Stale Reads Can Be Valid Under the Right Contract

If a search endpoint is defined as eventual, a briefly unupdated result is valid. If a transaction-status endpoint promises linearizability, returning stale data after a completed mutation is a violation.

**Never quietly relax a consistency contract during an outage and then grade those requests as healthy.**

## 5. What Is Operational Availability?

From an operational perspective, a service is available when the features users need are served according to defined **quality criteria**.

Example:

~~~text
Product search: return valid results within 500 ms.
Seat hold:      return accurate result, zero oversell within 2 s.
Revoke token:   token no longer accepted after committed
                revocation point.
~~~

An API returning 200 very quickly with wrong prices, missing bookings, or revoked credentials is still a **bad event** from the business perspective.

### 5.1. Causes That Reduce Operational Availability

- Network partitions or routing failures.
- Primary/leader failovers.
- Replica lag or unreachable quorum.
- Buggy code deployments.
- Slow queries, hot partitions, compaction backlogs.
- DNS, certificate, authentication, or dependency outages.
- Throttling, rate limits, exhausted CPU/memory/disk.
- Retry storms.
- Corrupt data or broken read models blocking user workflows.

Not every cause reduces simply to CAP.

### 5.2. Comparison Table

| Criterion | CAP Availability | Operational Availability |
|---|---|---|
| Question | During a partition, do nodes keep serving operations while upholding strong consistency? | Do users complete their journeys accurately and on time? |
| Model | Liveness and network partitions | SLIs, SLOs, uptime, latency, correctness |
| Time bound | No fixed deadline defined | Requires a deadline, e.g., 2 seconds |
| Measurement source | Protocol and fault analysis | Edge telemetry, synthetic probes, tracing |
| Fault scope | Primarily network splits in the theorem | All operational failure modes |
| HTTP 200 status | Insufficient to draw conclusions | May be good or bad depending on payload and deadline |
| Scope | Operations on distributed state | Endpoints, regions, tenants, user journeys |

## 6. How Quorums Affect Availability During Partitions

### 6.1. Three-Replica Example

Suppose writes involve three replicas and require two acknowledgments:

~~~text
RF=3
Write quorum=2

A <-> B connected.
C is isolated.
~~~

Side A+B has enough replicas to continue quorum-requiring operations under an appropriate protocol, while C alone does not.

Thus, **the system still serves part of the network**, yet does not satisfy availability on every side for that operation.

### 6.2. W+R>N

In a basic quorum model:

\[
W+R>N
\]

where:

- \(N\): number of replicas in the relevant set.
- \(W\): number of write acknowledgments required.
- \(R\): number of replicas participating in a read per protocol.

This condition forces read and write sets to intersect if drawn from the same set of N replicas.

Example:

\[
N=3,\quad W=2,\quad R=2.
\]

The write quorum and read quorum share at least one replica.

### 6.3. Set Intersection Alone Does Not Prove Linearizability

That formula is insufficient across arbitrary systems because:

- Concurrent writers may race.
- Replicas may use independent timestamps or conflict resolution.
- Membership can shift during failover.
- Some quorum styles draw from different actual replica sets.
- Multi-region local quorums differ from global quorums.
- Readers must reconcile returned values per protocol.
- Transactions may require stronger isolation than single-key replica semantics.

Never use `W+R>N` alone to claim a database is always strongly consistent.

### 6.4. Quorums Have a Latency Cost

If two replicas must ACK and one is slow, requests may wait longer than needing a single ACK. In exchange, quorums can offer stronger guarantees depending on the system.

~~~text
Replica A replies in 5 ms.
Replica B replies in 12 ms.
Replica C replies in 200 ms.
~~~

A protocol needing 2 ACKs can finish after A+B, while one waiting on all 3 is dragged down by C. This is an intuitive example, not an exact scheduler model of every database.

### 6.5. Lacking Quorum While the Node Remains Alive

A node on the minority side can still read disk files and accept TCP connections. When forbidden from committing, it may error or wait.

That is proper behavior when protecting consistency—not proof that the node crashed.

## 7. CP and AP Describe Situational Choices

### 7.1. Prioritizing Consistency

When nodes cannot coordinate to decide a single update, the system may:

- Reject sensitive operations.
- Wait for quorum/leader recovery.
- Forward requests to the authorized side.

Those operations lose availability in certain locations or windows.

### 7.2. Prioritizing Availability

One side may continue serving stale reads or accepting local writes to sync later, if the business contract allows.

The system must define:

- How concurrent writes are reconciled.
- Which data may be stale.
- Which events/notifications might fire twice.
- How transactions confirmed on both sides are resolved.

### 7.3. Choices Can Differ by Operation

| Feature | Choice During Partition |
|---|---|
| View catalog | Return labeled stale cache |
| Search | Use local index if freshness policy permits |
| Save offline draft | Store locally and sync later |
| Reserve last seat | Wait/reject if owner cannot be verified |
| Transfer money | Never commit without protecting invariants |
| Revoke access | Never rely on stale cache to keep granting access |

### 7.4. Fail-Open and Fail-Closed

**Fail-open:** Continue using local data or reduced guarantees. Fits certain informational features.

**Fail-closed:** Refuse to execute operations without safety conditions. Fits security checks and sensitive transactions.

Fail-closed reduces immediate availability to protect safety. A valid business rejection because another user holds the seat differs from failing closed because the system cannot verify seat state.

### 7.5. Never Apply Absolute Vendor Labels

MongoDB, DynamoDB, Cassandra/ScyllaDB, Redis, and other NoSQL systems each have distinct replication, consistency levels, transaction/conditional-write support, and topologies.

The same database can offer:

- Eventual reads.
- Stronger reads within supported scopes.
- Conditional single-item writes.
- Multi-item transactions within another scope.

Saying "this database is AP so all operations are always available" is inaccurate.

## 8. Example: Cassandra/ScyllaDB-Family Systems

### 8.1. Consistency Levels

A table with RF=3 can read/write at levels like ONE or QUORUM depending on API and configuration.

~~~text
Write ONE:
  can ACK once one qualifying replica responds per semantics.

Write QUORUM:
  requires a majority within the query's replica scope.
~~~

When some replicas become unreachable, the chosen consistency level governs whether requests can finish.

### 8.2. Warning About Stale Data

A replica missing recent mutations can return stale data on weak read paths. Hinted handoff and anti-entropy repair assist convergence, each with its own scope and retention limits.

### 8.3. LWTs Have Different Tradeoffs

If an app uses `INSERT IF NOT EXISTS` to claim a unique username, the system needs stronger coordination than unconditional writes. Never assume lightweight transactions keep the same partition availability as a plain ONE write.

### 8.4. Performance Faults Also Cause Outages

Huge partitions, tombstone-heavy scans, compaction backlogs, overloaded repairs, or near-full disks can spike latency and cause timeouts even on a healthy network.

This illustrates why CAP does not replace operational metrics.

## 9. Example: MongoDB

### 9.1. Replica Sets and Write Concerns

A MongoDB replica set has a primary and secondaries. When writes specify a majority write concern, operations must reach majority acknowledgment within the supported configuration's contract.

If insufficient members respond, requests can time out or error. Rejecting avoids falsely claiming a write achieved durability/consistency guarantees it did not meet.

### 9.2. Secondary Lag

~~~text
Primary:   profile version 12.
Secondary: profile version 11.
~~~

A read hitting a secondary may see version 11. If a user just updated their profile and must see version 12, configure appropriate read concern, read preference, and session semantics.

### 9.3. Failover and Operational SLIs

When a primary drops, elections can create a brief unwritable window. Measure:

- Time from losing primary until writes resume.
- Timed-out request count.
- In-flight writes with unknown outcomes.
- Whether driver retries are idempotent.
- Whether any ACKed writes face rollback risk under the chosen config.

### 9.4. Never Claim MongoDB Is Always CP in Every Config

Read preferences, write concerns, transactions, replica sets, and sharding yield varying guarantees. Always specify the operation and topology.

## 10. Example: DynamoDB

### 10.1. Read Consistency

DynamoDB offers eventual reads and strongly consistent reads within supported API scopes. Global Secondary Indexes only offer eventually consistent reads.

~~~text
PutItem to base table -> success.
Query GSI right after  -> may not show item yet.
~~~

This does not mean PutItem failed. The GSI is an asynchronously updated access path.

### 10.2. Never Use a GSI to Decide Unique Usernames

If a GSI lags, two concurrent queries may both see the username as free. To ensure only one owner wins, use conditional writes or transactions on a claim item keyed by the business key within DynamoDB's guaranteed scope.

### 10.3. Global Tables

Global Tables modes carry distinct consistency and replication semantics. Under multi-region eventual modes, concurrent writes to the same item in two regions may invoke conflict resolution.

Never assume a local conditional write automatically provides global serializability across all modes.

### 10.4. Operational Availability

A managed database can still suffer failed requests due to application misuse:

- Hot partitions.
- Throttling.
- Request limits.
- Bad IAM/credentials.
- Aggressive client retries.
- Network dependencies or misconfigured SDK timeouts.

Measure the entire user journey, not only the provider's status page.

## 11. Example: Redis and Search Engines

### 11.1. Redis Replicas

With asynchronous replication, a Redis replica may not yet have a new SET committed on the primary. If failover occurs before state is protected at the required level, recent changes can be lost depending on persistence/replication policies.

A single node replying `SET OK` does not turn into cluster-wide consensus.

### 11.2. Redis Cache When the Source Is Unreachable

APIs can serve catalogs from an older cache with an explicit staleness policy. Never use that cache to verify revoked tokens or current balances when invariants forbid stale checks.

### 11.3. Search Indexes

Elasticsearch/OpenSearch rely on refresh semantics. An indexed document may not immediately appear in search queries. That is **freshness/visibility lag**, not necessarily query-endpoint downtime.

### 11.4. Separate Two SLIs

~~~text
Search availability SLI:
  Share of valid queries completing within 500 ms.

Search freshness SLI:
  Share of updates query-visible within 5 seconds
  after source commit.
~~~

Search can be blazing fast while serving stale updates, so neither SLI replaces the other.

## 12. PACELC: Tradeoffs Exist Even Without Partitions

CAP highlights partition scenarios. **PACELC** is a complementary mental model:

~~~text
If Partition:
    Availability versus Consistency.
Else:
    Latency versus Consistency.
~~~

Examples:

- Waiting for multiple replica ACKs can increase latency.
- Reading a local cache is faster, though data may be stale.
- Cross-region reads from an authoritative source usually incur higher network cost.

PACELC is not a vendor leaderboard. A single product offers multiple per-operation options.

### 12.1. Add Another Critical Dimension: Correctness

A system can be ultra-fast and return success almost 100% of the time while double-booking seats. That is not a good solution.

When evaluating tradeoffs, weigh simultaneously:

~~~text
Availability
Latency
Freshness
Durability
Business correctness
Operational cost
~~~

## 13. SLI, SLO, SLA

### 13.1. SLI — Service Level Indicator

An SLI measures service quality. Example:

~~~text
Share of valid checkout requests served
with an accurate outcome within at most 2,000 ms.
~~~

An SLI needs a numerator, denominator, good/bad criteria, data source, and measurement window.

### 13.2. SLO — Service Level Objective

An SLO is the target for an SLI:

~~~text
Over a rolling 30-day window:
  At least 99.9% of eligible checkout requests
  must be processed accurately within 2,000 ms.
~~~

### 13.3. SLA — Service Level Agreement

An SLA is an agreement with customers or partners defining calculation rules, scope, exclusions, and consequences of misses.

An SLA is not just a renamed SLO. Internal SLOs are usually stricter than external SLAs.

### 13.4. Infrastructure KPIs Are Not SLIs by Themselves

Metrics like CPU, RAM, running containers, disk utilization, and leader elections are invaluable for debugging. Yet 20% CPU does not prove customers can pay.

Good SLIs measure **user-facing outcomes**.

## 14. Request-Based Availability SLI

### 14.1. Formula

\[
\text{Availability SLI}
=\frac{\text{good eligible requests}}
{\text{all eligible requests}}\times100\%.
\]

Example:

~~~text
Eligible checkout requests: 2,000,000
Good:                       1,999,000
Bad:                            1,000
~~~

\[
\frac{1,999,000}{2,000,000}\times100\%
=99.95\%.
\]

### 14.2. Good Events Must Be Defined Explicitly

Example:

~~~text
Good checkout request =
  request valid per contract
  AND returns business-correct outcome
  AND latency <= 2,000 ms.
~~~

If the backend returns 200 after 10 seconds while the UI timed out at 2 seconds, do not count that journey as a user success.

### 14.3. Not Every HTTP 4xx Is Bad

A seat already held by another customer legitimately returns 409. Malformed input legitimately returns 422. Neither indicates an outage.

However, a 409 caused by a race where the system confirmed two reservations and later caught the error **must not automatically count as good**. Classify by domain outcome, not status codes alone.

### 14.4. HTTP 200 Can Still Be Bad

Example:

~~~json
{
  "reservationId": null,
  "status": "CONFIRMED"
}
~~~

If the payload claims confirmation without a durable reservation record, that is a correctness failure despite status 200.

### 14.5. Keep the Denominator Transparent

Explicitly document whether you include or exclude:

- Edge timeouts.
- Client aborts.
- Synthetic requests.
- Invalid inputs.
- Rate-limited requests.
- Bot traffic.
- Health checks.
- Deployment or maintenance windows.

Never silently strip failing regions from the denominator just to boost percentages.

## 15. Time-Based Availability and Uptime

### 15.1. Formula

\[
\text{Time Availability}
=\frac{\text{time in good state}}
{\text{total observation time}}\times100\%.
\]

If out of 720 hours the system is healthy for 717 hours:

\[
\frac{717}{720}\times100\%
\approx99.5833\%.
\]

### 15.2. Defining "Up"

A `/health` returning 200 only proves the process is alive. To measure serving paths, synthetic checks should exercise representative journeys: search products, read bookings, or create/delete test records safely without unintended side effects.

### 15.3. Both Methods Can Yield Different Numbers

Suppose the first 23 hours have low traffic and zero errors, while during the final flash-sale hour 30% of checkout requests fail. Coarse time-based probes paint a different picture than request-based SLIs, which weight by affected requests.

Conversely, if the system goes completely down at 3 AM with zero user requests, request-based SLIs record zero bad events, whereas synthetic time-based probes catch the outage.

### 15.4. Low-Traffic Services

An API with 20 requests/day drops to 95% daily availability from a single error. Small samples fluctuate wildly.

Consider longer windows, synthetic probes, and minimum sample thresholds. Never default to 100% when the denominator is 0.

## 16. Converting Uptime into 30-Day Downtime

Assume 30 days = 720 hours = 43,200 minutes:

| Availability | Downtime Fraction | Equivalent Downtime |
|---|---:|---:|
| 99% | 1% | 432 minutes = 7 hours 12 minutes |
| 99.5% | 0.5% | 216 minutes = 3 hours 36 minutes |
| 99.9% | 0.1% | 43.2 minutes |
| 99.95% | 0.05% | 21.6 minutes |
| 99.99% | 0.01% | 4.32 minutes |
| 99.999% | 0.001% | 0.432 minutes = 25.92 seconds |

### 16.1. Formula

\[
\text{Allowed downtime}
=(1-\text{SLO fraction})\times\text{window duration}.
\]

Example:

\[
(1-0.999)\times43,200=43.2\text{ minutes}.
\]

### 16.2. Limits of This Conversion

The table above applies to **time-based availability** over a fixed window. A 99.9% request-based SLO does not convert neatly into 43.2 minutes of downtime when traffic varies sharply across hours.

### 16.3. The Cost of Adding Another Nine

Moving from 99.9% to 99.99% shrinks allowed downtime from 43.2 minutes to 4.32 minutes: 10x stricter on failure ratio.

Costs arise from failover engineering, disaster recovery testing, dependency reduction, deployment safety, runbooks, tail-latency observability, and multi-region infrastructure.

## 17. Error Budgets

### 17.1. The Error Budget

With a 99.9% SLO, the allowed bad-event fraction is:

\[
1-0.999=0.001=0.1\%.
\]

With 2 million eligible requests in the window:

\[
2,000,000\times0.001=2,000
\]

bad requests is the illustrative budget. If 1,000 bad requests have occurred, 1,000 remain in that window and denominator.

### 17.2. Error Budgets Are Not a License to Corrupt Data

Error budgets govern reliability risk and release velocity. They do not permit intentional double charges or access-control breaches just because aggregate SLIs are still green.

Integrity and security invariants must be tracked separately and may be critical even with very few occurrences.

### 17.3. Burn Rate

\[
\text{Burn rate}
=\frac{\text{observed bad fraction}}
{\text{allowed bad fraction}}.
\]

For example, a 99.9% SLO allows 0.1% bad. In one hour, 1% of requests are bad:

\[
\text{Burn rate}=\frac{0.01}{0.001}=10.
\]

The error budget is being consumed at 10x the sustainable average rate during that window.

### 17.4. Ratios vs. Absolute Counts

On an endpoint with 10 requests, 1 failure yields a 10% bad fraction. On 1 million requests, 1% bad impacts 10,000 requests.

To alert wisely, inspect:

- Burn rate.
- Absolute count of failed requests.
- Traffic volume and journey criticality.
- Sustained errors across multiple windows.

### 17.5. Multi-Window Alerts

Short windows catch acute outages fast; long windows filter out brief outlier noise. Tune thresholds and durations to real traffic rather than forcing one formula on every service.

## 18. Latency and Brownouts

### 18.1. High HTTP Success Can Still Mean Unusable Service

~~~text
HTTP 200 rate: 99.99%.
20% of requests: latency > 8 seconds.
Client timeout: 2 seconds.
~~~

From the backend's view, requests eventually succeed. From the user's view, they failed by timing out.

This is a **brownout**: the system has not crashed completely, yet quality is severely degraded.

### 18.2. Latency Percentiles

| Percentile | Meaning |
|---|---|
| p50 | 50% of requests are at or below this latency |
| p95 | 95% of requests are at or below this latency |
| p99 | 99% of requests are at or below this latency |
| max | Slowest request in the sample |

An API averaging 100 ms with an 8-second p99 fails user expectations.

### 18.3. Never Average Node p99s

System-wide p99 is not the arithmetic mean of individual nodes' p99s. Aggregate proper histograms/distributions across identical request definitions and windows.

### 18.4. End-to-End Deadlines

If checkout calls:

~~~text
Gateway -> Auth -> Inventory -> Payment
~~~

end-to-end latency includes network hops, queues, dependencies, and retries. A 30 ms DB query alone does not prove checkout meets a 2-second threshold.

### 18.5. Tail Latency When Waiting for Quorums

A request waiting on multiple replicas can be slowed by one lagging replica, depending on protocol. Hedged reads or speculative retries can trim latency on some read paths while increasing load.

Never duplicate requests unchecked when a system is already overloaded: that triggers retry storms.

## 19. Health Checks and Synthetic Monitoring

### 19.1. Liveness

Liveness asks:

> Is the process still capable of running?

If liveness depends hard on every external service, a brief DB slowdown can cause the entire app fleet to restart continuously.

### 19.2. Readiness

Readiness asks:

> Can this instance accept traffic for its assigned serving paths?

It can inspect connection pools, config, initialization, draining state, and capacity under current load.

### 19.3. Deep Health

Deep health can exercise a real operation, but watch its cost so health checks themselves do not overload the system.

### 19.4. Synthetic Journeys

Instead of only `GET /health`:

1. Sign in with a test account.
2. Search for an available product.
3. Read required details.
4. Create an idempotent test reservation if the environment supports it.
5. Cancel/clean up and record step-by-step timings.

Never use real payment cards or real customer data in synthetic probes.

### 19.5. Multi-Location Checks

Probes in one region miss faults isolated to another region. Deploy probes across multiple locations while separating probe/network glitches from target system failures.

## 20. Success Rates by Business Journey

### 20.1. One API-Wide SLI Can Hide Critical Failures

Suppose daily traffic is:

~~~text
10 million GET catalog requests with near-zero errors.
100,000 POST checkout requests with 10% errors.
~~~

Aggregate HTTP success stays very high because catalog dominates volume, yet revenue and user experience suffer badly.

### 20.2. Split SLIs by Journey

| Journey | Sample Good Event |
|---|---|
| Product search | Valid results under 500 ms |
| View seat map | Valid list under 800 ms, with freshness metadata |
| Reserve seat | Single owner wins, accurate reply under 2 s |
| Payment | Zero double charges; reconcilable result |
| View booking | Reads committed booking per RYW contract |
| Cancel booking | Durable cancellation status, queryable |

### 20.3. Business Rejections Can Be Good Events

If a seat sold before a request arrived, returning a valid conflict is correct behavior. By contrast, a conflict triggered after confirming two users for the same seat is a system failure.

Do not let a raw HTTP status table replace domain-outcome classification.

### 20.4. Measure at the Edge/Client

~~~text
Edge times out at 2 seconds.
Backend commits at second 3.
Client retries.
~~~

Backend metrics log success while users experienced failure. Non-idempotent retries risk double booking or double payment.

Combine edge telemetry, traces, domain outcomes, and idempotency status to measure accurately.

### 20.5. HTTP 202 Is Not Completion

An API may return:

~~~json
{
  "requestId": "REQ-1001",
  "status": "QUEUED"
}
~~~

That only means the job was accepted per contract. Add a companion SLI for **share of jobs reaching a valid terminal outcome within deadline**. Turning every 503 into a 202 while dropping queues does not improve real availability.

## 21. Composite Availability: Multiple Mandatory Dependencies

### 21.1. Critical Path

Checkout may traverse:

~~~text
Gateway
   |
   v
Authentication
   |
   v
Inventory
   |
   v
Order database
   |
   v
Payment provider
~~~

If every dependency is mandatory and one fails, checkout fails even when all others are healthy.

### 21.2. Multiplying Probabilities Under Independence

Suppose three mandatory **independent** dependencies each have 99.9% availability for a request:

\[
P(\text{all good})=0.999^3\approx0.997003.
\]

That yields roughly **99.7003%**, lower than any single dependency's 99.9%.

This is purely an illustration. Real failures are often **correlated**—sharing a region, DNS, network, or deployment—so never multiply probabilities blindly.

### 21.3. Fallbacks Reduce Coupling

If recommendations fail, checkout need not wait. If search fails, catalog can briefly serve from cache within freshness limits.

However, if inventory fails, never return "purchase succeeded" from stale stock just to pad success rates.

### 21.4. Move Non-Critical Dependencies Off the Synchronous Path

Analytics and confirmation emails can usually run via outbox/event workers after the source transaction commits.

~~~mermaid
flowchart TD
    A["Checkout API"] --> B["Source transaction"]
    B --> C["Commit Order + Outbox"]
    C --> D["Return verifiable outcome"]
    C --> E["Event worker"]
    E --> F["Email"]
    E --> G["Analytics"]
    E --> H["Search projection"]
~~~

If the email provider slows down, checkout need not lose availability. Still, workers require retries, idempotency, and backlog monitoring.

### 21.5. Asynchronous Pipelines Need SLOs Too

Removing a dependency from the synchronous path does not mean ignoring it:

~~~text
99.9% of outbox events processed within 1 minute.
99% of search updates visible within 5 seconds.
99.9% of valid emails processed per policy.
~~~

These are example targets, not default guarantees of any database.

## 22. Replication, Fault Domains, and the Limits of "Adding More Nodes"

### 22.1. Replication

Adding replicas reduces outage risk when a node dies, depending on:

- Are replicas placed in independent fault domains?
- Can clients reach and fail over to healthy replicas?
- How many ACKs must writes wait for?
- Can lagging replicas serve reads?
- Does the system handle membership/failover safely?

Three replicas on the same physical host offer zero protection against host failure. Three replicas in one Availability Zone can all go down in a zonal outage.

### 22.2. Multi-AZ

Spreading across Availability Zones reduces correlated local infrastructure failures. However, it adds network hops and requires designing quorums, routing, and capacity for losing an entire AZ.

### 22.3. Multi-Region

Multiple regions support disaster recovery or low-latency local access, while adding:

- Cross-region replication lag.
- Network bandwidth costs.
- Failover and DNS propagation delays.
- Conflict resolution if active-active.
- RTO/RPO tradeoffs.
- Split-brain risk if two regions claim authoritative write power.

### 22.4. Multi-Region Does Not Mean Every Region Can Always Write

During a partition, if only the region holding a valid leader/quorum can commit, other regions must reject. That is an invariant-preserving tradeoff, not a failed architecture.

### 22.5. Replication Does Not Replace Backups

If an accidental `DELETE` replicates everywhere, replication keeps all replicas consistent with **a bad decision**. Backups/snapshots recover historical state, though restores must reconcile valid deletes that occurred after the snapshot.

## 23. RTO and RPO: Two Distinct Recovery Objectives

### 23.1. RTO — Recovery Time Objective

**RTO** is the target duration to restore service after an outage.

Example:

~~~text
Checkout RTO target: 10 minutes.
~~~

If checkout stops at 09:00 and resumes serving per contract at 09:07, observed disruption in that incident was roughly 7 minutes.

### 23.2. RPO — Recovery Point Objective

**RPO** is the acceptable data loss, expressed as the time gap between the recovered state and the latest protected state.

Example:

~~~text
Target RPO of 5 minutes in a disaster recovery scenario.
~~~

This means the architecture is designed to bound mutation loss to that target—not that you always lose 5 minutes, nor that the target holds without regular testing.

### 23.3. Comparison

| Dimension | RTO | RPO |
|---|---|---|
| Question | How fast do we restore service? | How much data can we afford to lose? |
| Target type | Availability / recovery | Durability and integrity |
| Depends on | Failover, routing, runbooks, capacity | Replication, WAL, backups, commit policy |
| Risk | Prolonged outage | Loss of acknowledged mutations |

### 23.4. Fast Failover That Loses Writes

~~~text
Primary ACKs a payment record.
Standby replica has not received the mutation yet.
Primary fails.
Replica is promoted within 5 seconds.
~~~

The service achieves a **fast RTO**, yet critical payment state is missing. For payments, that risk may be unacceptable.

Never optimize failover speed alone while ignoring **which source of truth gets recovered**.

### 23.5. RTO Is Complete Only When Functions Work Properly

A restarted process does not mean checkout is back. Verify:

- Routing works.
- Reads/writes satisfy chosen consistency.
- No stale leader keeps committing.
- Unknown-outcome requests are reconciled.
- Caches/read models support user journeys.

## 24. Availability and Transaction Integrity

### 24.1. Safety and Liveness

Two requirement groups:

**Safety:** Never issue two confirmed bookings for one seat; never double-charge; never grant unauthorized access.

**Liveness:** Valid requests can complete; the system does not stay wedged permanently once underlying infrastructure recovers.

A design focused solely on liveness replies quickly while violating safety. A design protecting safety with no recovery path stays stuck too long.

### 24.2. Convergence Does Not Undo All External Effects

~~~text
Region A sells Seat S1 to O1.
Region B sells Seat S1 to O2.
Both send confirmation emails.
Later LWW keeps O2 in the database.
~~~

Final storage converges to one state, yet O1 already received confirmation and may have paid. Storage-level conflict resolution does not automatically recall emails or external charges.

### 24.3. Authoritative Reservations

Options include:

- Conditional writes guarding one claim per seat/event key.
- Transactions within supported database scope.
- A leader/quorum deciding ownership.
- Pre-allocated regional inventory quotas with cross-total guards.

Never issue two independent PUTs and assume both cannot succeed.

### 24.4. Unknown Outcomes After Timeouts

~~~text
Client sends POST /reserve.
Server commits successfully.
Response is lost.
Client sees timeout.
~~~

The client does not know if the operation committed. Retries must carry a stable `requestId`/`operationId`, support status lookup, and never create a duplicate reservation.

### 24.5. Error Budgets Do Not Mean "Allow 0.1% Oversell"

A request-success SLO allows a budgeted fraction of failed requests. It **never** permits the same fraction of corrupted payments or double-booked seats.

Integrity invariants need separate metrics, alerts, and remediation—often with a zero-tolerance target.

## 25. Graceful Degradation During Incidents

### 25.1. Read-Only Mode

If writes lose quorum while read caches remain usable, an app can switch to read-only with clear messaging:

~~~json
{
  "serviceMode": "READ_ONLY",
  "asOf": "2026-11-14T09:00:00Z",
  "message": "Ticket booking is under maintenance; browsing remains available."
}
~~~

Never present stale data as live current state if policy forbids it.

### 25.2. Temporary Queuing

An operation may be placed in a durable queue and return 202 if users accept deferred completion:

~~~text
PENDING
  -> PROCESSING
  -> CONFIRMED or FAILED
~~~

The queue requires:

- Durability.
- Deadlines.
- Idempotency.
- Retries with backoff.
- Status queries.
- Reconciliation.

Never turn a 503 into a 202 just to make SLIs look prettier when the system cannot reliably hold or process requests.

### 25.3. Stale Cache with a Max Age

Example policy:

~~~text
Catalog cache:
  may serve if age <= 10 minutes;
  return age/asOf in response.

Inventory checkout:
  never use stale cache as final authority.
~~~

The 10-minute figure is an example; choose per business need.

### 25.4. Fail-Closed When Appropriate

For permission revocation, if a cache holds an unexpired token while the source revoked it, continuing access just because the source is unreachable can breach security. A consistency-aware revocation gate protects against this.

### 25.5. Degradation Must Be Measured

A system may define modes:

~~~text
FULL_SERVICE
READ_ONLY
SEARCH_DEGRADED
CHECKOUT_UNAVAILABLE
~~~

Journey SLOs must still count disabled operations as unavailable rather than dropping them from the denominator.

## 26. Overload Control to Protect Availability

### 26.1. Load Shedding

When traffic exceeds capacity, dropping low-priority requests early prevents cascading timeouts:

~~~text
Prioritize:
  Checkout, authorization, order status.

Shed:
  Recommendations, heavy reports, prefetching.
~~~

Load shedding protects critical-journey SLOs, though shed requests must still be reflected accurately in their own feature SLIs.

### 26.2. Bounded Queues

Unbounded queues exhaust RAM when the database slows down. Give queues explicit capacities, deadlines, and overflow policies.

### 26.3. Circuit Breakers

~~~text
CLOSED: allow requests to dependency.
OPEN: fail fast to protect resources.
HALF_OPEN: probe recovery carefully.
~~~

Circuit breakers prevent cascade failures, yet **they do not manufacture valid transaction results** while a dependency is down.

### 26.4. Bounded Retries

Sample policy:

~~~text
maxAttempts = 3
backoff = exponential + jitter
overallDeadline = 2 seconds
~~~

These numbers are illustrative. Unbounded retries cause retry storms, amplifying load right when the system needs relief.

### 26.5. Bulkheads

If analytics queries consume the entire connection pool, checkout loses database access. Isolating pools and concurrency limits by feature caps the blast radius.

### 26.6. Idempotency Protects Retries

On write paths, clients retry after ambiguous timeouts. Operations like charging cards, incrementing counters, or sending emails must never execute twice without matching deduplication / `operationId` guards.

## 27. SLIs by Region, Tenant, and Request Type

### 27.1. Global Averages Hide Local Outages

Suppose:

~~~text
Region A: 99.99% good requests.
Region B: 92% good requests.
~~~

If Region B carries only 1% of traffic, the global percentage stays high even while Region B users suffer a severe outage.

### 27.2. Necessary Breakdowns

Slice metrics by:

- Region and Availability Zone.
- Endpoint and method.
- Read/write path type.
- Tenant/tier.
- Client platform.
- Dependency or operation type.
- Synchronous vs. asynchronous paths.

Never put high-cardinality identifiers like `userId`, email, or secrets into metric labels.

### 27.3. Weighted Availability

A dashboard might aggregate:

\[
\text{Weighted Score}=\sum_i w_i\times\text{SLI}_i
\]

with \(\sum_i w_i=1\).

Even a weighted average can mask a failing critical journey. Always display core SLIs individually.

### 27.4. User-Centric Impact

One user retrying 100 times generates 100 failed requests, whereas a login outage stops users from sending requests at all. Supplement request SLIs with:

- Incomplete sessions.
- Affected users or organizations.
- Pending transactions count.
- Retry volume per user.

These do not replace request SLIs, but they clarify real user impact.

## 28. Metrics, Logs, and Distributed Tracing

### 28.1. Sample Metrics

~~~text
service_requests_total{endpoint,result,region}
service_request_duration_seconds_bucket{endpoint,region,le}
db_operations_total{operation,consistency_level,outcome}
db_operation_duration_seconds_bucket{operation,le}
replication_lag_seconds{region,replica}
replication_backlog_items{region}
leader_election_duration_seconds
checkout_unknown_outcomes_total
~~~

These are **illustrative metric names**, not mandatory library standards.

### 28.2. Request-Based SLI in PromQL

Assuming the app classifies eligible requests into `result=good` or `result=bad` per domain contract:

~~~promql
sum(rate(service_requests_total{
  endpoint="checkout",result="good"
}[30m]))
/
sum(rate(service_requests_total{
  endpoint="checkout",result=~"good|bad"
}[30m]))
~~~

This returns a ratio from 0 to 1 over a 30-minute window. Multiply by 100 for percentages.

When the denominator is 0, never silently default to 100% without an explicit no-data policy.

### 28.3. Bad-Event Fraction

~~~promql
sum(rate(service_requests_total{
  endpoint="checkout",result="bad"
}[1h]))
/
sum(rate(service_requests_total{
  endpoint="checkout",result=~"good|bad"
}[1h]))
~~~

For a 99.9% SLO, divide the bad fraction by 0.001 to obtain burn rate.

These formulas are accurate only if telemetry captures edge timeouts, uses the right denominator, and classifies `result` labels faithfully.

### 28.4. Distributed Tracing

A checkout trace:

~~~text
Edge total: 2,100 ms.
  Auth: 40 ms.
  Inventory: 1,700 ms.
    Quorum wait: 1,550 ms.
  Payment: 200 ms.
  Other: 160 ms.
~~~

Traces pinpoint bottlenecks. Keep in mind sampling may omit some requests, and never put tokens, payment cards, or PII in span attributes.

### 28.5. Internal Metrics Differ from User SLIs

Zero replica lag does not prove checkout works if a feature flag broke it. Conversely, a 10-second lag may be harmless for analytics yet dangerous for permission revocations.

SLIs answer "are users impacted?", while internal metrics help answer "why?"

## 29. Symptom-Based vs. Cause-Based Alerts

### 29.1. Impact-First Alerts

Examples:

~~~text
Checkout good-event rate below target.
High burn rate across both short and long windows.
Spike in edge timeouts.
~~~

These reflect direct user-facing symptoms.

### 29.2. Diagnostic Alerts

~~~text
Quorum unreachable.
Replica lag climbing.
Prolonged leader election.
Connection pool exhausted.
Disk nearly full.
Compaction backlog growing.
High outbox consumer lag.
~~~

These warn of impending outages, but need runbooks and tuned thresholds to avoid alert fatigue.

### 29.3. Multi-Window Error-Budget Alerts

Combine a fast burn rate over a few minutes with a longer confirmation window so pages fire only on sustained, significant impact.

Avoid paging on-call from a single low-traffic one-minute spike.

### 29.4. An SLO Breach Does Not Prove CAP Caused It

When checkout SLO drops, causes include:

- Code bugs.
- Lost quorum.
- DNS failures.
- Capacity limits.
- Network partitions.
- Payment provider outages.
- Queue backlogs.

Investigate root cause via traces and metrics instead of blaming CAP reflexively.

## 30. Case Study: Two-Region Ticketing Service

### 30.1. Architecture

~~~mermaid
flowchart TD
    U["Users"] --> A["API Gateway"]
    A --> C["Catalog/Search local replicas"]
    A --> O["Seat ownership service"]
    O --> D["Authoritative reservation store"]
    D --> E["Outbox"]
    E --> S["Search, cache, analytics"]
    A --> P["Payment workflow"]
    P --> D
~~~

Catalog tolerates eventual consistency, while reservations require a strong decision point so two confirmed bookings never share one seat.

### 30.2. Illustrative Targets

~~~text
Catalog SLO:
  99.95% good queries within 500 ms / rolling 30 days.

Reservation SLO:
  99.9% eligible requests receive accurate outcome
  within 2 seconds / rolling 30 days.

Safety invariant:
  No two confirmed bookings for the same event+seat.

Freshness SLO:
  99% of catalog updates visible within 10 seconds.
~~~

These are hypothetical lesson examples, not universal recommendations.

### 30.3. Partition Isolates One Region from Decision Authority

The application can:

1. Continue serving catalog from cache within max-age bounds.
2. Display seat status as informational only when live status is unavailable.
3. Block or reroute seat-reservation transactions toward the decision authority.
4. Never issue reservations from local stale state.
5. Where appropriate, enqueue durably and return PENDING rather than CONFIRMED.

### 30.4. CAP and Operational Outcomes

During the incident:

- Catalog stays available by relaxing consistency.
- Reservations become unavailable on the side lacking quorum.
- Checkout SLI drops if users on that side cannot complete bookings.
- Zero double bookings are allowed merely to inflate request success rates.

### 30.5. When the Network Recovers

You must:

- Verify leader/quorum and confirm zero split-brain.
- Reconcile unknown-outcome requests.
- Check outbox and projection lag.
- Refresh stale caches and search indexes.
- Audit the safety invariant, not just total booking counts.
- Compute SLI impact, error budget consumption, and RTO/RPO.

## 31. Runbook When Availability Drops

### 31.1. Assess Impact

Check:

~~~text
Which endpoints are failing?
Which regions are affected?
How many eligible requests are impacted?
Are errors timeouts, stale data, or wrong outcomes?
Were any critical invariants broken?
~~~

### 31.2. Isolate Root Cause

Distinguish:

- Application bug / bad deploy.
- Lost quorum / leader election.
- Network partition.
- Database overload.
- External dependency outage.
- Hot partition / noisy tenant.

### 31.3. Protect Data Before Optimizing Uptime

Never downgrade consistency on checkout or authorization just to lower HTTP 503 counts without assessing concurrent-write or stale-decision consequences.

### 31.4. Mitigate Impact

Depending on the failure:

- Route traffic to healthy regions.
- Enable read-only or degraded modes.
- Shed non-critical load.
- Dampen retry storms.
- Roll back bad config changes.
- Restore replicas/capacity per runbook.

### 31.5. Post-Recovery Reconciliation

- Verify mutations ACKed prior to failover.
- Resolve unknown-outcome payments and bookings.
- Repair and restore affected replicas.
- Ensure caches/search no longer show stale bad state.
- Confirm end-to-end SLIs return to target.

### 31.6. Postmortem

Document timeline, blast radius, error-budget impact, root causes, why safeguards fell short, and action items with owners and deadlines.

CAP helps explain distributed failures, not excuse neglecting operational rigor.

## 32. Fault Injection: Testing Under Partitions

### 32.1. Isolate One Replica

In a test environment:

~~~text
Replicas A, B, C.
RF=3.

C is isolated from A/B.
~~~

Send GET/PUT/DELETE from multiple points and record:

- Good/bad response rates.
- p95/p99 latency.
- Read versions observed.
- Consistency level.
- Replication/repair lag.
- Outcomes after C rejoins.

### 32.2. Majority Partition

With a 5-node majority protocol:

~~~text
Side A: 3 nodes.
Side B: 2 nodes.
~~~

Verify which operations commit on each side, what minority clients receive, and whether single-authority safety holds.

### 32.3. Concurrent Multi-Region Writes

~~~text
Region A: reserve S1 for O1.
Region B: reserve S1 for O2.
~~~

Evaluate:

1. Did both return local success?
2. If so, can the business tolerate the fallout?
3. After replication, how does state converge?
4. Is there a way to prevent double booking or compensate properly?

### 32.4. Brownout Instead of Total Outage

Inject controlled network latency and throttled disk I/O to measure:

- Tail latency.
- Retry counts.
- Connection pool exhaustion.
- Good-event rate within deadline.
- Backpressure behavior.

Many real production outages look like **too slow to be usable**, rather than 100% packet loss.

### 32.5. Failover with In-Flight Writes

Simulate dropping a mutation response right before failover. Check whether retries duplicate side effects and whether status can be queried by `requestId`.

### 32.6. Experiment Safety

Never inject data-corrupting partitions in production without approval, rollback plans, and blast-radius limits. Fault injection requires kill switches, owners, and full telemetry.

## 33. Common Misconceptions

| Misconception | Reality |
|---|---|
| CAP means picking any two properties at all times | The C/A tradeoff specifically surfaces during partitions |
| Choosing AP guarantees high uptime | CAP availability differs from operational SLIs |
| Choosing CP means always unavailable | On healthy networks it can achieve very high SLOs |
| Returning 503 satisfies CAP availability | Infrastructure errors do not fulfill operations per contract |
| Returning HTTP 200 means everything is healthy | Payloads, latency, or consistency may be wrong |
| Every 4xx is a bad event | Valid business rejections can be good |
| Eventual means all replicas match within 1 second | The model carries no default time bound |
| Every NoSQL store is strictly CP or AP | Depends on operation, topology, and consistency level |
| W+R>N automatically guarantees linearizability | Depends on protocol, concurrent writes, and replica sets |
| Adding replicas always increases availability | Fault domains, coordination, and failover matter too |
| Multi-region active-active cannot conflict | Concurrent writes can collide on the same key |
| Stale cache can always serve requests | Unsafe for many security and transactional operations |
| 99.9% uptime always equals 43.2 minutes of errors | That conversion is strictly time-based over 30 days |
| HTTP 200 from /health means checkout works | Health checks do not replace synthetic journeys |
| Error budgets permit double charges | Correctness invariants cannot be traded for success percentages |
| Total p99 equals the average of node p99s | Distributions must be aggregated properly |
| Returning 202 means the request finished | 202 may mean only accepted/queued |
| Timeout always means write failed | It may have committed with a lost response |
| Fast failover means RPO=0 | RTO and RPO are separate targets |
| Infinite retries improve availability | They can trigger retry storms |
| Consumer lag=0 means search is fresh | Refresh/visibility delays can still exist |
| High system-wide SLI means every region is healthy | Low-traffic regions may be experiencing outages |
| Green SLIs prove zero safety violations | Severe transactional bugs can still slip through |
| Zero requests in denominator means 100% availability | Insufficient evidence; needs an explicit no-data policy |

## 34. Practice Exercises

### Exercise 1. Two Meanings of Availability

A system reports:

~~~text
/health: 200 in 100% of minutes.
/search: 99.99% good requests.
/checkout: 12% of requests time out.
~~~

Tasks:

1. Explain why you cannot claim checkout is 100% available.
2. Distinguish CAP availability from operational availability.
3. Design a good-event SLI for checkout.
4. Propose a synthetic journey better than `/health`.

### Exercise 2. Two-Replica Partition

A and B hold K=0. The network splits. X sends `PUT K=1` to A and gets success. Afterward Y starts `GET K` at B.

1. If GET promises linearizability, may B return 0?
2. If B waits/rejects, which CAP property is traded off?
3. If B returns 0, which property is relaxed?
4. If both A and B accept different PUTs, what must happen upon reconnection?

### Exercise 3. Quorum

A system has N=5, write majority=3. A partition splits nodes into groups of 3 and 2.

1. Which group can achieve majority?
2. Why must the 2 live nodes still reject writes?
3. Do W=3 and R=3 overlap in a shared N=5 model?
4. Why does overlap not automatically prove serializable transactions in all implementations?

### Exercise 4. Calculating Downtime

Over a 30-day window:

1. Compute equivalent downtime for 99.9%.
2. Compute it for 99.99%.
3. Compare strictness.
4. Explain why a request-based SLO does not map to a fixed number of outage minutes when traffic surges during flash sales.

**Hint:** 43.2 minutes vs. 4.32 minutes.

### Exercise 5. Request SLI

Over a rolling 30 days:

~~~text
Eligible requests: 4,000,000
Good:              3,996,500
Bad:                   3,500
SLO: 99.9%
~~~

1. Compute the availability SLI.
2. Compute total allowed bad requests under the SLO.
3. Compute remaining error budget.
4. If all 3,500 errors happened during a 10-minute flash sale, why can impact be severe even before breaching the monthly SLO?

### Exercise 6. Burn Rate

A 99.95% SLO allows 0.05% bad events. Over one hour, 1% of requests are bad.

1. Compute the burn rate.
2. Why are absolute failed request counts also needed?
3. Why combine short and long windows?
4. How should alerting behave on very low-traffic endpoints?

**Hint:** \(1\%/0.05\%=20\).

### Exercise 7. HTTP Status vs. Business Outcome

`POST /reserve-seat` returns:

~~~text
200, reservation created accurately.
409, seat already owned by another customer.
422, missing seatId.
503, unable to verify quorum.
200, status CONFIRMED with no durable record.
~~~

Classify good vs. bad under a contract-based SLI and explain why HTTP status codes alone are insufficient.

### Exercise 8. Brownout

A service reports:

~~~text
HTTP success: 99.99%.
p50: 70 ms.
p95: 500 ms.
p99: 9 seconds.
Client timeout: 2 seconds.
~~~

1. Why does HTTP success rate misrepresent reality?
2. Propose a good-event deadline.
3. Which extra metrics help pinpoint the bottleneck?
4. Why is raising the client timeout to 20 seconds rarely a good fix?

### Exercise 9. RTO/RPO

Primary region fails at 09:00. Service resumes at 09:07 in the backup region, missing some mutations ACKed between 08:59 and 09:00.

1. What is the approximate observed RTO?
2. Can you claim RPO=0?
3. Why is this risky for payments?
4. Propose a way to strengthen the durability contract.

### Exercise 10. Composite Availability

Three mandatory independent dependencies each have 99.9% availability.

1. Compute the probability all three are available simultaneously.
2. Why do correlated failures make the independence assumption unrealistic?
3. Remove one non-critical dependency from the synchronous critical path.
4. Is falling back to cache suitable for payments? Why or why not?

### Exercise 11. CAP Policy Analysis

An app includes:

- Product search.
- Last-seat reservation.
- Offline draft saving.
- Permission revocation.
- Payment capture.
- Revenue dashboard.

For each feature:

1. Is stale data acceptable?
2. During a partition, should it proceed, wait, or reject?
3. Which invariant must never break?
4. What should SLIs/SLOs measure?

### Exercise 12. Regional Breakdown

Global API SLI is 99.98%, while Region B sits at 92% good requests.

1. How do you slice metrics by region/endpoint/tenant?
2. Why can Region B be hidden in the global average?
3. Where should synthetic checks run from?
4. Should you alert on global SLI or per-region critical journeys?

### Exercise 13. Multi-Region Concurrent Writes

~~~text
VN: reserve seat S1 for O1.
SG: reserve seat S1 for O2.
~~~

Both regions use eventual replication and reported success.

1. How could both report success?
2. Does last-write-wins fix the fallout for the two customers?
3. Propose a home-region or ownership protocol.
4. When the home region is unreachable, how does preserving consistency affect availability?

### Exercise 14. Fault Injection

In an RF=3 cluster, isolate replica C while sending PUTs and DELETEs to A/B.

Design tests measuring:

- Read/write outcomes per consistency level.
- Stale reads.
- Tail latency.
- Repair backlog.
- Tombstones and data resurrection risk.
- Recovery once C returns.
- Good-event rate on affected endpoints.

### Exercise 15. Incident Runbook

During a deployment, checkout SLI drops to 95%, DB logs quorum timeouts, yet catalog still serves cached reads cleanly.

Write a runbook covering:

1. Verifying user impact.
2. Isolating deploy/network/DB causes.
3. Protecting checkout invariants.
4. Mitigating retry storms and background load.
5. Controlled rerouting/rollback/failover.
6. Reconciling unknown-outcome transactions.
7. Computing error-budget impact and updating the postmortem.

## 35. Summary

**CAP availability** and **operational availability** share the word *availability*, yet answer different questions.

In **CAP**, during a network partition a system cannot simultaneously guarantee **linearizability** and **valid responses at every non-failing side** for operations touching the same data. You must decide when to continue with relaxed consistency and when to wait or reject to protect correctness.

In **operations**, availability must measure **whether users complete their tasks accurately on time**, with explicit good/bad rules, denominators, windows, and telemetry sources.

Key principles:

1. **Do not interpret CAP as always picking two of three properties.** The C/A tradeoff emerges during network partitions.
2. **Never attach permanent CP/AP labels to a NoSQL product.** Evaluate operations, consistency levels, and topology.
3. **Never use stale data to finalize sensitive invariants** like seats, money, uniqueness, or access control without protective guards.
4. **SLIs must reflect real user experience**, including correctness and deadlines, not just HTTP status codes.
5. **SLOs, SLAs, error budgets, and burn rates serve distinct roles**; downtime percentages do not always match failed-request percentages.
6. **RTO differs from RPO:** fast service recovery does not guarantee zero lost mutations.
7. **Design controlled retries, circuit breakers, load shedding, degradation, and failover**—never trade correctness for prettier dashboards.
8. **Measure by journey, region, and tenant**, because global averages hide severe localized outages.
9. **Test failures before they happen**, observing availability, correctness, and post-repair convergence together.

The design question is not merely **"Is the system available?"**, but:

> **"Under this failure mode, which operations can still proceed per contract, which consistency guarantees must hold, what share of user requests complete within deadline, and how do we measure, recover, and reconcile the results?"**
