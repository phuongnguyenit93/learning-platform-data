# Testing Network Interruptions

## 1. Why Proactively Test Network Disconnections?

A Spring Batch system processes order data across one manager, one broker, and eight workers. The manager dispatches a 250-item chunk; a worker writes successfully to the database, yet **the network from worker to broker drops right before sending the reply**. On the dashboard:

- The database already holds the chunk's rows.
- The manager keeps waiting, or times out and marks the step failed.
- The broker may redeliver the request if the consumer never ACKed.
- Another worker may receive the exact same chunk and attempt to write **a second time**.
- Upon job restart, checkpoints and committed business writes may not sit inside a single transaction.

A brief disconnection lasting a few seconds can snowball into **duplicate business effects**, massive backlogs, retry storms, or orphaned `STARTED` rows in `JobRepository`. In Spring Batch scaling, the biggest risk isn't merely a `FAILED` job—it's a **job that appears to succeed while silently dropping or duplicating data**.

This **"Testing Network Interruptions"** lesson belongs to the **Performance testing** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module covers scaling Spring Batch on large workloads via multi-threaded steps, parallel steps, partitioning, and distributed processing, alongside bottleneck measurement, thread safety, retries/restarts, and operability. Consequently, network-interruption testing must evaluate **performance, recovery, and data correctness** simultaneously.

> **Core principle:** never measure resilience with "the worker reconnected" or "the job eventually `COMPLETED`." You must know **which exact connection dropped, before or after which commit point**, then prove **zero lost or duplicated business effects**, compatible checkpoints, and backlog drainage within SLA.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **latency, packet loss, TCP resets, blackholes, asymmetric partitions, timeouts, DNS/TLS failures**, and **process crashes**.
2. Build a **failure-window timeline** spanning request publish, broker ACK, worker DB COMMIT, `StepExecution` update, and manager reply receipt.
3. Use **Toxiproxy**, **Testcontainers**, or **`tc netem` in isolated test environments** to inject reproducible faults.
4. Properly test flows across **remote chunking**, **remote partitioning**, **local partitioning using networked resources**, plus `JobRepository`, DBs, files, and object storage.
5. Design timeouts, retries/backoff, redeliveries, idempotency, checkpoints, worker fencing, and restarts.
6. Design benchmarks tracking RTO, throughput degradation, queue age, recovery time, and reconciliation.
7. Write test scenarios and production runbooks for network interruptions without corrupting data.

## 2. "Network Interruption" Takes Many Forms

| Condition | Typical Behavior | What Must Be Verified |
| --- | --- | --- |
| **Elevated latency** | Requests/replies still arrive, slowly | False timeouts, tail latency, and backlog |
| **Jitter** | Wide latency swings | Wasted retries, unstable timeouts |
| **Light packet loss** | TCP retransmissions, lower throughput | Connection pool and retry budgets |
| **Heavy packet loss** | Stalls, broken connections | Recovery with zero lost messages |
| **TCP reset (RST)** | Connection explicitly closed | Fast reconnect, rollback/ACK semantics |
| **TCP blackhole** | Silent packet drop, sockets may hang | Bounded timeouts, heartbeats, no infinite waits |
| **Asymmetric cut** | Requests arrive while replies/ACKs stall | Ambiguous completions, redeliveries |
| **DNS resolution failure** | Cannot resolve new endpoints | Retries/cached DNS, alternate endpoints |
| **TLS handshake failure** | Cannot establish secure connections | Error classification, never insecure fallback |
| **Route loss to one node** | One worker unreachable, others healthy | Work ownership, failover, and skew |
| **Broker/backend restart** | Both TCP and service state reset | Persistence/consumer recovery, distinct from network-only |
| **Process/node crash** | Loss of runtime, memory, and sockets | Stale `StepExecution`, worker generation/fencing |

**A `sleep(1000)` or `throw new IOException` inside a processor cannot reproduce all of these.** Internal exceptions usually happen before side effects commit; network cuts can happen **after commit yet before the peer sees confirmation**.

### 2.1. TCP Reset vs. Blackhole

- **RST:** the client normally learns the socket is dead on failed I/O; pooling/reconnect logic triggers promptly.
- **Blackhole:** packets vanish without an error frame; the client may block until socket timeouts or heartbeats fire. Depending on OS/JDBC/broker clients, detection can outlast the outage itself.
- **Half-open:** one peer thinks the connection is alive after the other lost state; detection hinges on keepalives, heartbeats, and app-level timeouts.
- **Latency + jitter:** requests succeed yet P95/P99 exceeds configured timeouts, triggering **false failures and retry amplification**.

Never lump everything into a generic "network error" metric; accurate fault classification guides the right recovery path.

## 3. Where Network Links Break in Spring Batch Architectures

```mermaid
flowchart TB
    SRC[("Input DB / shared file / object")]
    M["Spring Batch manager"] --> JR[("JobRepository DB")]
    M -->|"publish request"| B[("Broker / middleware")]
    B -->|"deliver"| W1["Worker A"]
    B -->|"deliver"| W2["Worker B"]
    W1 -->|"read"| SRC
    W2 -->|"read"| SRC
    W1 -->|"write/COMMIT"| OUT[("Business sink DB/API")]
    W2 -->|"write/COMMIT"| OUT
    W1 -->|"reply/ACK"| B
    W2 -->|"reply/ACK"| B
    B -->|"replies"| M
    W1 --> JR
    W2 --> JR
```

Test critical links **individually**, rather than only pulling the plug on an entire pod's network:

| Connection | What Cutting Here Can Cause |
| --- | --- |
| Manager → broker | Request publish status unknown; publisher confirm lost |
| Broker → worker | Worker stops receiving work; backlog grows |
| Worker → broker ACK | Messages redeliver after channel drop |
| Worker → reply broker → manager | Worker committed yet manager never learns outcome |
| Worker → business database | Transaction rolls back or **commit outcome is ambiguous** |
| Manager → `JobRepository` | Cannot persist, checkpoint, or aggregate step state |
| Worker → `JobRepository` | Worker processed data yet metadata update fails |
| Worker → source DB | Reader times out; cursor/snapshot becomes invalid |
| Worker → NFS/object store | Stream breaks mid-file; must reopen exact input version |
| Client → DNS/service discovery | New connections fail while pooled connections keep working |
| Manager ↔ coordinator/HA | Two generations may both believe they own the job |

Map the **network fault domain** along the real packet path, including service meshes/sidecars, load balancers, security groups, proxies, NAT, DNS, and storage endpoints. If tests route through a proxy while the app quietly holds a direct connection elsewhere, a "PASS" proves nothing.

## 4. How Three Scaling Models Differ Under Network Cuts

| Model | Work Unit | Vulnerable Network Links | Never Assume |
| --- | --- | --- | --- |
| **Multi-threaded step** | Chunks/threads inside one `StepExecution` | Reader DB, writer DB, APIs, shared storage | Same JVM avoids network errors |
| **Local partitioning** | Worker `StepExecutions` in one JVM | Networked DB/source/sink | `TaskExecutor` queue acts like a distributed broker |
| **Parallel steps** | Independent `StepExecutions`/flows | Separate or shared sources/sinks | One flow succeeding implies another succeeded |
| **Remote chunking** | Manager reads/sends payloads; workers process/write | Request/reply broker, sink DB | Publisher confirm equals business COMMIT |
| **Remote partitioning** | Worker `StepExecution` reads/writes one partition | Dispatch, `JobRepository`, worker source/sink | Single message delivery guarantees exactly-once effects |
| **Remote step** (Spring Batch 6.x) | Step executed remotely under remote-step contract | Request/reply transport, worker metadata | Identical configuration to remote chunking/partitioning |

In **local partitioning**, you can simulate database network cuts even without a message broker. In **remote chunking**, lost replies after commit take center stage. In **remote partitioning**, worker `StepExecution` state in `JobRepository` and manager aggregation/restarts must be reconciled.

**Version note:** Spring Batch 5.x and 6.x differ in APIs/configuration; Spring Batch 6 introduces **local chunking** and **remote steps**. Always verify your exact dependency version before copying snippets.

## 5. The Most Dangerous Failure Timeline: "Committed, Then Confirmation Lost"

```mermaid
sequenceDiagram
    participant M as Manager
    participant B as Broker
    participant W as Worker
    participant DB as Business DB
    participant JR as JobRepository
    M->>B: Publish chunk C42
    B-->>M: Publisher confirm (broker accepted)
    B->>W: Deliver C42
    W->>DB: BEGIN / UPSERT business rows
    DB-->>W: COMMIT succeeded
    Note over W,B: Inject network fault on ACK/reply path
    W--xB: ACK/reply lost
    M-->>M: Wait or time out
    Note over B,W: Channel drops: unacked message may redeliver
    B->>W: Redeliver C42
    W->>DB: Check idempotency / no-op
    W->>B: ACK/reply per protocol
    M->>JR: Record outcome after reconciliation
```

**Two facts can hold simultaneously:**

- The DB committed successfully.
- The manager never learned of the commit and must retry or recover.

This is an **ambiguous outcome**. It cannot be solved by "just retry again" unless writers are idempotent across side effects.

### 5.1. Failure-Window Matrix

| Injection Point | What May Have Happened | Risk of Naive Retry | Evidence to Capture |
| --- | --- | --- | --- |
| **F1. Pre-publish** | Request never reached broker | Request silently dropped | Durable source/outbox, retry logic |
| **F2. Published, confirm lost** | Broker may have stored request | Republish creates duplicate request | Stable work ID, confirm/reconciliation |
| **F3. Delivered, pre-processing** | Consumer holds unacked message | Redelivery, queue wait | Delivery/ACK state |
| **F4. Pre-DB COMMIT** | Transaction likely rolled back | Retry typically required | DB transaction outcome |
| **F5. Post-DB COMMIT, pre-ACK** | Business write is durable | Duplicate write on redelivery | Business idempotency ledger |
| **F6. Post-ACK, pre-reply** | Broker drops request; manager waits | Missing reply and manager timeout | Reply correlation + DB audit |
| **F7. Post-reply publish, pre-consume** | Reply exists, not yet processed | Duplicate/late reply | Reply queue, persisted correlations |
| **F8. Post-worker complete, pre-aggregate** | Worker metadata may be valid | Manager errors or hangs | `JobRepository` state + handler logs |
| **F9. Post-sink COMMIT, pre-checkpoint** | Rows written while state is stale | Chunk replayed on restart | Unique keys/ledger + repository history |
| **F10. Network heals while old worker runs** | Two generations touch same input | Double writes, lock conflicts | Fencing/leases/ownership |

Never impose one ACK/commit order across every adapter: JMS transactions, RabbitMQ manual ACKs, Spring Integration gateways, and custom partition handlers behave differently. **Tests must describe your application's actual sequence**, not an idealized diagram.

## 6. Distinguishing Three Kinds of "Confirmation"

In RabbitMQ and similar brokers, at least three confirmation layers exist:

1. **Publisher confirm:** tells the publisher the broker accepted the publish per broker semantics.
2. **Consumer acknowledgement:** tells the broker a delivery reached the application's chosen checkpoint.
3. **Business reply / `StepExecution` result:** tells the manager the worker's result so it can update metadata or advance the workflow.

**Publisher confirm does not mean a worker read the request.** **Consumer ACK does not prove the DB committed**, unless the app enforces that contract explicitly. **Worker replies do not replace DB reconciliation** when networks can drop anywhere.

With RabbitMQ manual ACKs, unacked deliveries normally requeue upon channel/connection loss. Detecting dead connections takes time, and **redelivery is normal behavior**, not a bug to hide. ACKing **before commit** risks losing messages if the crash hits before writing. ACKing **after commit** risks redelivery, requiring an **idempotent** sink.

### 6.1. Never Confuse Reply Timeout with Processing Timeout

A request timing out on the manager after 30 seconds could be:

- Waiting 25 seconds in the broker queue;
- Stuck on slow worker DB queries;
- Already committed by the worker with the reply blocked;
- Sitting in the reply broker unread by the manager;
- Held by a crashed worker.

From a `TimeoutException` alone, **you cannot conclude** the request never ran. Tests must use event markers and audit ledgers to establish ground truth rather than guessing from timeouts.

### 6.2. Kafka and Offsets

In Kafka-based transports, receiving records from `poll()`, committing consumer offsets, and committing the business DB are **separate operations** unless bound by a coordinated protocol. After crashes, uncommitted offsets cause replays; committing offsets too early skips business effects. Kafka transactions provide guarantees **within Kafka**, without automatically wrapping external DBs or APIs atomically.

Never treat `max.poll.records` as a global in-flight write cap. Test pause/resume, rebalances, `max.poll.interval.ms`, retry topics/DLTs, and offset replays on your actual topology.

## 7. Set Hypotheses and PASS Criteria Before Injecting Faults

A sound performance/fault test defines **inputs**, **fault milestone**, **expected outcomes**, and **verifiable evidence**.

Example test contract:

```text
Job: settlementImportJob
Identifying JobParameter: manifestId=settlement-fixture-v1
Input: 100,000 logical records, immutable
Partitions: 20 fixed ranges, stable names
Chunk size: 250
Worker concurrency: 4
Sink: PostgreSQL primary, business key = (manifestId, recordId)
Expected unique output rows: 100,000
Expected business total: known test fixture checksum/sum
Network fault: block worker -> broker reply path for 45 s
Restore time: t_restore
Recovery target: resume useful progress <= 90 s after restore
Job target: finish + reconcile within 10 minutes (illustrative)
Unexpected duplicate business effects: 0
Missing business records: 0
Unexpected status COMPLETED while data mismatch: 0
```

**These thresholds are illustrative.** Adjust SLAs, concurrency, timeouts, sources, data, and DB capacity for your environment and business objectives.

### 7.1. Correctness Matters More Than "Job Succeeded" Count

Minimum assertions:

- All **100,000 distinct business keys** exist in the sink.
- Every key belongs to the **sealed snapshot/manifest**.
- For aggregated data, sums/checksums match the fixture.
- Side effects like balance credits or API calls **never executed twice**.
- All expected partitions confirm completion or the job reports clear failure.
- Across restarts, `JobInstance`/partition mappings stay identical; no unintended input batches appear.
- Zero requests are ACKed/dropped without durable storage backing them.
- Old and new workers never write concurrently violating ownership/fencing policies.

**If you cannot measure what actually committed, the result is `INCONCLUSIVE`**—never PASS just because exceptions vanished.

### 7.2. Performance Evidence to Capture as Well

- Drop in **committed business throughput** during the network outage.
- Failure detection latency and per-layer timeouts.
- Queue depth, oldest message age, and in-flight counts.
- Retry amplification, redeliveries, and backoff behavior.
- Time to first useful commit after network restore (recovery latency).
- Backlog drain time, job makespan, and publish SLA.
- CPU, heap, thread pools, DB connections, and broker disk/quotas during fault and recovery.
- Business-defined RTO and RPO (if any contractual data loss applies).

## 8. Designing an Isolated, Reproducible Test Environment

Never simulate network loss by cutting routes on a production manager, production broker, or shared database. Fault injection must have **verified scope and automatic rollback**.

### 8.1. Minimal Topology

```mermaid
flowchart LR
    T["JUnit / fault controller"] -.-> PX["Toxiproxy control API"]
    M["Batch manager test"] --> PX
    W["Worker test"] --> PX
    PX --> B[("Test broker")]
    PX --> DB[("Test DB")]
    M --> JR[("Test JobRepository")]
    W --> JR
    W --> DB
    B --> W
```

Simplified diagram: to cut **manager→broker** and **worker→broker** independently, route them through **separate proxy endpoints**. Sharing one proxy cuts both directions at once, obscuring which failure window fired.

### 8.2. Isolation Rules

1. Use synthetic fixtures with zero real PII/secrets, plus dedicated databases/schemas and queues.
2. Point every test worker/client to the **proxy endpoint**, with zero direct bypasses to broker/DB.
3. Inject faults strictly inside **test networks/containers**; never alter global host routes carelessly.
4. Enforce harness timeouts so tests never hang forever.
5. Record all image/version tags, JVM, Spring Batch, broker/DB, network topology, and fault parameters.
6. Measure state **before**, **during**, and **after** each fault—never only one final query.
7. Restore network links in `finally`/teardown even when assertions fail.
8. If old workers remain alive, recovery tests must apply quiescence/fencing before re-dispatching work.
9. Clean up only test artifacts; never wipe shared DBs/tables/queues.
10. Test network faults separately from process crashes, broker restarts, and DB restarts to isolate root causes.

### 8.3. Preparing Immutable Sources

A reader restarts safely only when inputs are **pinned**:

```text
manifestId = fixture-20261126-001
snapshotId = immutable-set-001

partition-0000 -> [0, 5000)
partition-0001 -> [5000, 10000)
...
partition-0019 -> [95000, 100000)
```

Never run `SELECT * FROM orders` against live mutating data and claim "replay worked" after the source changed. Use manifests + checksums/generations on files/object storage, and sealed snapshots/staging on DBs. After network restore and restart, **never repartition the same `JobInstance` against fresh data**.

## 9. Toxiproxy: Controlled TCP Fault Injection

**Toxiproxy** is a TCP proxy supporting "toxics" such as latency/jitter, bandwidth, timeout, and reset. It suits integration tests well via its HTTP control API; proxies can sit between workers and test PostgreSQL or brokers.

**Limitations:** Toxiproxy operates on **TCP streams**, so it does not accurately model DNS, multi-zone routing, packet-level scheduling, or TLS certificate failures. For real packet-layer drops, complement it with `tc netem` inside an isolated namespace.

### 9.1. Creating a Proxy via REST API

Suppose Toxiproxy runs in a **test host/namespace** with control API `http://127.0.0.1:8474` and can reach `rabbitmq-test:5672` on the same test network.

```bash
# Run ONLY against a dedicated test Toxiproxy.
# Never expose control API port 8474 publicly or in production.
curl -fsS -X POST 'http://127.0.0.1:8474/proxies' \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "worker_to_broker_test",
    "listen": "0.0.0.0:8666",
    "upstream": "rabbitmq-test:5672"
  }'
```

Test workers on that Docker network connect to `toxiproxy-test:8666` instead of `rabbitmq-test:5672`. If test JVMs run on the host, use the mapped host port exposed by the container runtime. **Never** send AMQP traffic to `8474`—that is the **control API**, not the proxy data port.

Ensure test code logs **the actual proxy hostname/port it uses**; creating a proxy while workers still connect directly to the broker means zero fault injection occurred.

### 9.2. Injecting Directional Latency and Jitter

```bash
# Toxiproxy downstream = server -> client.
curl -fsS -X POST \
  'http://127.0.0.1:8474/proxies/worker_to_broker_test/toxics' \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "reply_latency",
    "type": "latency",
    "stream": "downstream",
    "attributes": {"latency": 500, "jitter": 150}
  }'
```

This adds 500 ms ± jitter on **server → client**. To simulate **bidirectional** delay, add a separate toxic with `stream="upstream"`; do not assume one downstream toxic adds 1 full second of RTT. Watch timeouts, backlogs, and throughput as delay crosses client thresholds.

### 9.3. Creating a Blackhole and Restoring

```bash
# Block downstream traffic: drop bytes without closing the connection
# immediately; use only in a test namespace and always remove the toxic.
curl -fsS -X POST \
  'http://127.0.0.1:8474/proxies/worker_to_broker_test/toxics' \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "blackhole_down",
    "type": "timeout",
    "stream": "downstream",
    "attributes": {"timeout": 0}
  }'

# After observing the fault, ALWAYS restore:
curl -fsS -X DELETE \
  'http://127.0.0.1:8474/proxies/worker_to_broker_test/toxics/blackhole_down'

# Remove latency toxic if still present:
curl -fsS -X DELETE \
  'http://127.0.0.1:8474/proxies/worker_to_broker_test/toxics/reply_latency'
```

Toxiproxy's `timeout=0` toxic stalls the stream without closing it right away, causing clients to **hang until app-level timeouts or heartbeats fire**. Tests must use watchdogs and guaranteed cleanup. To block both directions, add matching upstream/downstream toxics—but avoid cutting both when isolating a **one-way failure window**.

### 9.4. Connection Resets and Bandwidth Throttling

`reset_peer` and `bandwidth` toxics help test:

- Mid-chunk or mid-transaction TCP RSTs.
- Prolonged low bandwidth and growing backlogs.
- Reconnection pressure when multiple workers lose TCP simultaneously.
- Responses slow enough to time out the manager while workers still commit.

API parameters depend on Toxiproxy version. **Pin the image version** and record toxic settings in the test report. Never stack random extra toxics while diagnosing one specific failure window.

### 9.5. Test Control Verification

A `200 OK` from Toxiproxy proves only that **the fault config was accepted**. Also verify:

- Traffic genuinely flows through the proxy.
- Already-open pooled connections feel the fault as expected (or reconnect).
- Clients emit errors/timeouts promptly instead of silently falling back to direct endpoints.
- After removing the toxic, traffic recovers and metrics return to baseline.
- No test-only proxy settings ever leak into production deployment configs.

## 10. Testcontainers: Isolating Broker, DB, and Proxy per Test Suite

In Java, **Testcontainers** provides a Toxiproxy module. Launch PostgreSQL, RabbitMQ, and Toxiproxy on an **isolated Docker Network**, assign network aliases to targets, and route the test app through the proxy.

### 10.1. Test Harness Pseudocode

```java
// PSEUDOCODE / architectural sketch, not a compilable Java class.
// Container and proxy APIs depend on Testcontainers/Toxiproxy versions.

try (var network = createIsolatedDockerNetwork();
     var postgres = startTestPostgres(network);
     var broker = startTestRabbitMq(network);
     var proxy = startToxiproxy(network)) {

    var workerBrokerProxy = proxy.createProxy(
            "worker_to_broker", "rabbitmq-test", 5672);

    var workerDbProxy = proxy.createProxy(
            "worker_to_db", "postgres-test", 5432);

    var batch = startManagerAndWorkers(
            network,
            workerBrokerProxy.getClientAddress(),
            workerDbProxy.getClientAddress(),
            "fixture-immutable-v1");

    assertBaselineCanCommit(batch);

    try {
        workerBrokerProxy.cutDownstream();
        awaitBoundedTimeoutOrHealthSignal(batch);
    } finally {
        workerBrokerProxy.restore();
    }

    awaitBoundedRecovery(batch);
    assertBusinessReconciliation(batch);
}
```

Across Testcontainers Java versions, `ToxiproxyContainer.getProxy(...)` and helpers like `setConnectionCut(...)` may be **deprecated or changed**. Accordingly, this snippet uses **descriptive interfaces** (`createProxy`, `cutDownstream`, ...) and **must not be treated as copy-paste compilable API**. In real implementations, follow the docs for your **pinned version** or call Toxiproxy's HTTP API directly.

### 10.2. Isolating Each Connection Path

Create separate proxies for distinct links:

```text
manager -> broker-requests-proxy -> broker
worker  -> broker-worker-proxy   -> broker
manager -> metadata-db-proxy     -> JobRepository
worker  -> business-db-proxy     -> business database
worker  -> source-db-proxy       -> source database
```

Even if metadata DB and business DB share one PostgreSQL instance, you can still use **two separate listener/proxy endpoints** to test per-path failover when app pools are configured accordingly.

When frameworks pool connections, inject the proxy fault after connections are open to test **existing connections**, not only new-connection creation. Conversely, if a fault affects only new handshakes, force new connections to observe it accurately.

## 11. `tc netem`: Testing Latency/Loss/Jitter in a Test Network Namespace

On Linux, `tc netem` injects delay, packet loss, reordering, duplication, and rate limits at the network interface layer—useful for packet-level effects that TCP-stream proxies like Toxiproxy don't model.

**Scope warning:** run **only inside an isolated container/network namespace with `CAP_NET_ADMIN`** or a dedicated authorized staging host. **Never** run these commands on `eth0` of a production server, shared Kubernetes node, or corporate/VPN host.

### 11.1. Example in an Isolated Test Container

```bash
# ONLY INSIDE AN AUTHORIZED TEST CONTAINER/NAMESPACE.
# IFACE must be the test-path interface; "eth0" is illustrative only.
IFACE=eth0

# Add 200ms delay ± 50ms jitter and 2% random loss on egress.
sudo tc qdisc add dev "$IFACE" root \
  netem delay 200ms 50ms loss 2%

# Inspect active qdisc and counters.
sudo tc -s qdisc show dev "$IFACE"

# RESTORE: remove test qdisc, normally placed in a harness trap/finally.
sudo tc qdisc del dev "$IFACE" root
```

Before running, verify the interface reaches only the **test network** and holds no critical existing qdisc; `tc qdisc add root` fails if a root qdisc already exists. Never blindly run `replace` or delete qdiscs on shared hosts.

### 11.2. Limitations of netem

- `netem` normally affects **egress** on the selected interface; asymmetric loss requires controlling traffic direction carefully.
- Because TCP retransmits and controls congestion, 2% packet loss **does not equal 2% item loss**.
- Delay/loss/reordering interact with kernel timers, MTU, NIC offloading, qdiscs, and topology.
- Delaying outbound frames on the wrong interface may fail to simulate **server → client responses**.
- Loopback/LAN numbers never fully represent cross-AZ cloud networks.
- Fault injectors themselves can bottleneck; measure a **zero-injection baseline through the proxy/netem** before comparing.

## 12. Pinpointing Injection Timing by Chunk Stage

"Cut the network while the job runs" produces **unreproducible** tests because you don't know where in-flight requests sit. Instead, use **barriers/fault hooks** at defined milestones.

### 12.1. Observable Milestones

```text
EVENT_REQUEST_PUBLISHED
EVENT_BROKER_CONFIRMED
EVENT_WORKER_DELIVERED
EVENT_BEFORE_SINK_COMMIT
EVENT_SINK_COMMITTED
EVENT_BEFORE_ACK_OR_REPLY
EVENT_REPLY_RECEIVED
EVENT_STEP_METADATA_UPDATED
EVENT_JOB_FINALIZED
```

These are **test-harness-defined event names**, not universal out-of-the-box events from Spring Batch/brokers. For hard-to-observe boundaries, combine test-app transaction hooks, DB audit tables, broker proxies, and bounded latches.

### 12.2. Why `Thread.sleep` Makes Tests Flaky

```java
// Unreliable:
Thread.sleep(1000);
network.cut();
```

One second after launch, the worker might not be connected yet, might be reading, might have just committed, or might already have sent its reply. Runs hit different states while all getting labeled "post-commit failure."

**Better approach:** place a latch right after a test transaction **commits successfully**, await it with a clear timeout, and cut **strictly the reply/ACK path** before releasing the worker to confirm. Such hooks belong **strictly in test wiring**, never shipping unbounded thread blocks to production.

### 12.3. Never Fake "ACK After Commit"

If a mocked messenger returns success while the DB never committed, tests pass falsely. Verify real state on the test database and transport metadata/replies. Broker test doubles are fine for unit-testing retry logic, **never as replacements for real transport integration tests**.

## 13. Scenario 1: Manager Loses Connection While Publishing Requests

**Hypothesis:** the manager misses a publisher confirm even though the broker may have received the request. On reconnect, retries must preserve the **logical work ID** without creating duplicate business effects.

**Steps:**

1. Create an immutable manifest and launch a test `JobInstance`.
2. Let the manager publish chunk/partition requests through the proxy.
3. Cut **broker → manager confirms** right after the broker receives a request (using hooks/transport traces if needed).
4. Hold the fault for several seconds; measure publish timeouts and in-flight counts.
5. Restore the link and let the manager retry/reconcile per policy.
6. Measure total delivery attempts and **unique business outputs**.
7. Verify the manager never silently marks work successful without valid confirmation.

**PASS:** zero source work lost; if published twice, the sink deduplicates safely; zero missing events and bounded timeouts/backoff.

**FAIL:** a request is dropped because the manager assumed the broker got it, or duplicate side effects occur because retry minted a new business operation.

### 13.1. Blocking Publish Differs from Broker Crash

If Toxiproxy drops a frame before it reaches the broker, the broker never saw it. If the frame arrived yet **the confirm was lost**, the outcome is ambiguous. Test **both milestones** rather than generalizing from a single "connection refused."

## 14. Scenario 2: Worker Loses Network to the Business Database

**Hypothesis:** cutting the DB connection during or around a chunk transaction neither tricks the job into false success nor creates duplicates.

Test different cut points:

| Timing | Expected State | What Must Be Proven |
| --- | --- | --- |
| Before transaction starts | Nothing written | Worker retries/fails within bounds |
| Mid-batch of statements | Transaction likely rolls back | No disallowed partial commit |
| While `COMMIT` is in flight | **Outcome ambiguous** | Query/ledger reconciliation before re-drive |
| Post-`COMMIT`, pre-response | DB may have committed | Business deduplication on replay |
| Post-`COMMIT` response, pre-checkpoint | Sink succeeded, metadata stale | Idempotent restart |
| DB stalls 30s then recovers | Timeouts may occur | No retry storm; pool recovers |

**Never rely on a JDBC exception alone to prove a transaction rolled back.** If the socket drops while the `COMMIT` response is in flight, the client cannot tell whether the server committed. Verify via an independent **database audit / idempotency table** on the test DB after recovery.

### 14.1. Why Transaction Rollback Does Not Undo Every Side Effect

A `chunk(250)` wraps a DB transaction, yet workers may also call:

- Payment HTTP APIs;
- Other message brokers;
- Files or shared object storage;
- Secondary databases;
- Email/notification services.

Spring Batch's transaction manager **does not automatically span all external systems**. Rolling back the DB before commit and retrying can re-invoke already-executed HTTP calls; use API idempotency keys, outboxes, sagas, or business compensation.

## 15. Scenario 3: Worker COMMITs Then Loses the Broker Reply

This is one of the **mandatory** tests for remote chunking.

### 15.1. Procedure

1. Worker receives a chunk with a **stable logical chunk ID** or fixed set of record IDs.
2. Wait until the DB confirms business writes **COMMIT**ted.
3. Cut the **reply path**, leaving the DB path intact.
4. Let the worker attempt sending the reply/ACK and verify the manager never received it.
5. Wait through a bounded timeout; observe broker unacked counts and redeliveries.
6. Restore the reply path.
7. If the request redelivers, the worker checks the business ledger and executes a **duplicate no-op**.
8. Mark the job completed per protocol only once the manager holds complete results and data reconciliation passes.

### 15.2. Explicit Assertions to Record

```text
input logical records:             250
worker processing attempts:        >= 1
sink unique records committed:     250
sink unexpected duplicate effects: 0
reply missing/late counter:        >= 1 when fault actually hit
logical chunk result:              handled or safely failed
manager StepExecution:             final state consistent with sink
```

Attempts may exceed one, while **business effects** occur exactly once. Never assert the broker must redeliver in exactly 1 second—redelivery depends on heartbeats, failure detection, ACK modes, and broker settings.

### 15.3. Lost Replies Might Not Trigger Redelivery

If the worker **ACKs the request before sending the reply** per adapter contract, cutting only the reply channel may trigger **zero redelivery**. The manager needs explicit correlation timeouts and recovery—potentially reconciling the DB and performing controlled re-drive. Tests must observe **actual ACK timing** rather than assuming every lost reply redelivers.

### 15.4. JMS Reply Header Mapping

In Spring Batch Integration / Spring Integration setups using JMS reply adapters, headers like `correlationId`, `sequenceNumber`, and `sequenceSize` may require explicit inbound mapping. Spring Batch Integration docs note default allowlist changes in `DefaultJmsHeaderMapper` starting in Spring Integration **7.0.6+**. Missing correlation can hang the manager **even on a healthy network**.

This is a **critical control test**: before injecting network faults, verify reply mapping works cleanly. Otherwise you will mistake header mapping bugs for network resilience failures.

## 16. Scenario 4: Remote Partitioning Loses JobRepository

Unlike remote chunking, remote partitioning dispatches work by **`StepExecution`**, with workers reading sources, writing sinks, and updating `JobRepository` metadata per topology.

### 16.1. Failure Windows

```text
Manager:
    create partition StepExecutions / ExecutionContexts
    dispatch workers

Worker:
    read partition source
    write chunk(s), commit
    update StepExecution state/checkpoint
    mark completion and reply/polling visibility
```

Cutting **worker → `JobRepository`** after sink COMMIT:

- Some business rows are already committed.
- Checkpoints aren't persisted; restarts may replay chunks.
- Workers may fail steps or leave stale metadata.
- The manager may wait or read stale status.

Cutting **manager → `JobRepository`** after workers complete:

- Worker metadata may be accurate while the manager fails to aggregate/finalize.
- `JobExecution` may sit in `STARTED` long after workers exit.
- Restarts must verify ownership before rerunning.

### 16.2. PASS Means More Than "Every Worker Reran"

After restore, verify:

1. Every logical partition keeps an **unchanged ID/range**.
2. Previously `COMPLETED` partitions do not rerun outside policy.
3. Partitions needing restart rerun over the exact immutable input.
4. Sinks are idempotent and business totals reconcile.
5. Stale `STARTED` executions are detected and handled via supported recovery procedures.
6. **Two worker generations** never write the same logical partition concurrently outside isolation/fencing contracts.
7. The manager retrieves accurate aggregate state rather than faking successful replies.

**Never manually edit `BATCH_*` tables** just to clear `STARTED` in a test. Doing so hides real failure modes and risks corrupting repository invariants.

## 17. Scenario 5: Network Drops to Source Database or File Storage

Source disconnects behave differently from sink disconnects.

### 17.1. JDBC Readers

- An active reading cursor/connection can close on network failure.
- `JdbcPagingItemReader` can re-open queries by page/sort key on restart, provided the source is **stable with a unique deterministic sort**.
- `JdbcCursorItemReader` relies on an open connection/cursor; reconnecting mid-transaction does not resume cleanly at the exact row.
- If source data is mutable, re-reading the same range may pull new rows or miss shifted ones.
- When using **read replicas**, failing over to a lagging replica can serve a snapshot missing committed writes; enforce source versioning or replay barriers.

### 17.2. Shared Filesystem / NFS

- Open files may raise `IOException`, timeouts, or stale file handles depending on client/protocol.
- If sources are overwritten during the outage, byte-offset or line-number checkpoints cannot resume safely.
- With immutable files/manifests, workers reopen the **exact version** and revalidate per policy.
- With non-splittable compressed streams, restarts may need to reread from the start or reader-supported checkpoints; benchmark **re-read cost**.

### 17.3. Object Storage

- Object requests can time out, return 5xx, or drop streams mid-range read.
- Use **immutable object keys/versions/generations** or checksummed snapshots.
- Retry HTTP range requests only when reader format and byte-range alignment stay valid.
- Never treat an incomplete multipart upload as a ready input object.
- If the network heals after retention deleted the object version, fail explicitly—never silently read "latest" under the same key with an old checkpoint.

### 17.4. PASS Criteria

Regardless of source type, the **expected input manifest** must remain intact, readers restart cleanly from compatible points, zero records are skipped or duplicated outside policy, and unrecoverable source-version mismatches fail loudly.

## 18. Java: Configuring a Restart-Testable Reader and Worker Step

Example using **Spring Batch 5.x**, Java 17+, and PostgreSQL. This is an illustrative config snippet, not a complete runnable app; imports, beans, manifest repositories, partition handlers, and remote messaging wiring are abbreviated.

### 18.1. Immutable Source Data and Unique Sort Key

```sql
CREATE TABLE immutable_batch_input (
    manifest_id TEXT NOT NULL,
    record_id BIGINT NOT NULL,
    amount NUMERIC(18, 2) NOT NULL,
    source_version BIGINT NOT NULL,
    PRIMARY KEY (manifest_id, record_id)
);
```

Once a manifest is sealed, upstream writers **must never INSERT/UPDATE/DELETE** any record in that old snapshot. If source data changes, launch a separate `JobInstance` or correction flow instead of silently mutating data across restarts.

### 18.2. Step-Scoped Paging Reader per Partition

```java
record BatchInputRow(
        long recordId,
        long sourceVersion,
        BigDecimal amount) {}

@Bean("immutableInputReader")
@StepScope
JdbcPagingItemReader<BatchInputRow> immutableInputReader(
        @Qualifier("sourceDataSource") DataSource sourceDataSource,
        @Value("#{stepExecutionContext['manifestId']}") String manifestId,
        @Value("#{stepExecutionContext['fromId']}") Long fromId,
        @Value("#{stepExecutionContext['toId']}") Long toId) {

    return new JdbcPagingItemReaderBuilder<BatchInputRow>()
            .name("immutableInputReader")
            .dataSource(sourceDataSource)
            .selectClause(
                    "SELECT record_id, source_version, amount")
            .fromClause("FROM immutable_batch_input")
            .whereClause(
                    "WHERE manifest_id = :manifestId " +
                    "AND record_id >= :fromId " +
                    "AND record_id < :toId")
            .parameterValues(Map.of(
                    "manifestId", manifestId,
                    "fromId", fromId,
                    "toId", toId))
            .sortKeys(Map.of("record_id", Order.ASCENDING))
            .rowMapper((rs, rowNum) -> new BatchInputRow(
                    rs.getLong("record_id"),
                    rs.getLong("source_version"),
                    rs.getBigDecimal("amount")))
            .pageSize(250)
            .saveState(true)
            .build();
}
```

**Limitations and key points:**

- `@StepScope` creates a reader per worker `StepExecution`; it does not make the reader thread-safe if you also run **multi-threaded chunks inside that same worker step**.
- `record_id` is unique within `manifest_id`, giving a stable sort key for paging and restarts.
- `@StepScope` does not handle JDBC driver network retries; configure connection pool timeouts and reader/restart policies separately.
- `pageSize=250` is query page size, not worker count.
- If the source isn't immutable or keysets have gaps, a network restart test can fail on **data consistency** rather than socket behavior alone.
- On Spring Batch 6.x, some builder APIs change; verify against your exact version.

### 18.3. Worker Step Must Not Assume "Exactly-Once" Automatically

```java
@Bean("networkTestWorkerStep")
Step networkTestWorkerStep(
        JobRepository jobRepository,
        @Qualifier("businessTransactionManager")
            PlatformTransactionManager businessTransactionManager,
        @Qualifier("immutableInputReader")
            ItemStreamReader<BatchInputRow> reader,
        @Qualifier("idempotentBatchWriter")
            ItemWriter<BatchInputRow> writer) {

    return new StepBuilder("networkTestWorkerStep", jobRepository)
            .<BatchInputRow, BatchInputRow>
                    chunk(250, businessTransactionManager)
            .reader(reader)
            .writer(writer)
            .build();
}
```

In this snippet, `idempotentBatchWriter` is application-implemented. `chunk(250, ...)` sets transaction chunk size, **not** 250 network connections or 250 workers. When reader source DB, writer sink DB, and `JobRepository` live on **three separate `DataSources`**, the sink's local transaction manager does not atomically span all three.

**Never turn `retry(IOException.class)` into a catch-all:** socket timeouts, unique-key conflicts, invalid payloads, auth errors, and source-version mismatches need distinct retry policies with bounded attempts and durations.

## 19. Practical Sink Idempotency: Handling Retries Safely

Suppose each business operation is identified by `manifestId + recordId`. One safeguard is a ledger updated in **the same transaction as the business write**.

### 19.1. Illustrative PostgreSQL Schema

```sql
CREATE TABLE applied_batch_record (
    manifest_id TEXT NOT NULL,
    record_id BIGINT NOT NULL,
    source_version BIGINT NOT NULL,
    payload_hash TEXT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (manifest_id, record_id)
);

CREATE TABLE business_projection (
    record_id BIGINT PRIMARY KEY,
    latest_source_version BIGINT NOT NULL,
    amount NUMERIC(18, 2) NOT NULL
);
```

Logical transaction writer flow:

```text
BEGIN;
  1. INSERT INTO applied_batch_record(manifest_id, record_id, ...)
     VALUES (...)
     ON CONFLICT (manifest_id, record_id) DO NOTHING
     RETURNING record_id;

  2. If INSERT actually inserted a row:
       - apply the corresponding business effect per source policy,
       - update projection / ledger totals in the SAME transaction.

  3. If nothing was inserted:
       - read the existing row and compare sourceVersion/payloadHash;
       - exact match -> duplicate no-op;
       - differing payload for same key -> CONFLICT, fail/quarantine.

COMMIT;
Only after commit is confirmed/reconciled, ACK the business work
per the transport contract.
```

This is **transaction pseudocode**, not a single atomic SQL statement. With concurrent workers hitting the same key, the primary key guarantees at most one insert wins, while hash/conflict checks and side-effect updates must still run inside the proper transaction.

### 19.2. Never Credit Balances with Unconditional Addition

```sql
-- UNSAFE if the same event can replay:
UPDATE account_balance
SET balance = balance + :amount
WHERE account_id = :accountId;
```

If a worker commits and loses its reply, a retry credits the balance **twice**. Use an event ledger / unique business operation ID in the same transaction, or a payment system with verified idempotency keys.

### 19.3. Distinguish At-Least-Once Delivery from Exactly-Once Effects

Network issues can force an item/chunk through **multiple attempts**; with an idempotent sink, those attempts still yield **one business effect**. Never claim the transport delivers "exactly once" unless the broker and redelivery mechanics genuinely guarantee it.

When business effects hit an **external API**, a DB-only unique ledger alone cannot prevent a double call if the crash strikes between API success and ledger commit. Use API idempotency keys, outboxes/sagas/compensation, or post-crash reconciliation.

## 20. Test Timeouts and Retries per Layer, Not Just Total Attempts

A pipeline can stack multiple layers:

```mermaid
flowchart LR
    M["Manager"] -->|"publish timeout/retry"| B[("Broker")]
    B -->|"delivery/requeue"| W["Worker"]
    W -->|"JDBC pool/socket"| DB[("Business DB")]
    W -->|"HTTP client retry"| API["External API"]
    W -->|"reply timeout"| M
```

If each layer independently retries three times, total business attempts multiply rapidly. Failures can amplify across:

- TCP retransmissions and connection retries;
- JDBC driver/pool connection acquisition timeouts;
- Spring Batch retry/skip policies;
- Spring Integration gateway/channel timeouts;
- Broker redelivery/requeue;
- Manager chunk/partition reply timeouts;
- Scheduler/`JobOperator` full `JobInstance` restarts;
- Autoscalers spawning extra workers against an already-saturated downstream.

**Never add or multiply retry counts blindly without measuring**: not every layer fires sequentially, yet you still need an **end-to-end retry budget** and backpressure to prevent retry storms.

### 20.1. Timeout Matrix to Document

| Layer | Corresponding Timeout | If Left Unconfigured |
| --- | --- | --- |
| DNS/connect | Name lookup / connect timeout | Connection setup hangs or fails slowly |
| TLS handshake | Handshake timeout | Cannot tell TLS stalls from socket hangs |
| Socket/read | Read/write timeout | Blackholes can hang indefinitely |
| Hikari/DB pool | Connection acquisition timeout | Threads pile up waiting |
| SQL statement | Query/statement timeout | Workers hold transactions open too long |
| Broker heartbeat | Dead-peer detection | Unacked deliveries aren't requeued promptly |
| Messaging gateway | Send/reply timeout | Manager hangs or retries prematurely |
| Step/job policy | Step timeout / stop / restart runbook | Stale `STARTED` states and high RTO |
| Test harness | `await` timeout / `finally` restore | Fault stays active and stalls CI |

**Nested timeouts must align sensibly.** For instance, if a valid business transaction can take 90 seconds, setting a 10-second reply timeout without idempotency/reconciliation spawns spurious retries. Conversely, a 30-minute socket timeout prevents detecting blackholes within SLA.

### 20.2. Backoff and Jitter

Right as the network heals, hundreds of workers can reconnect and retry together, hammering brokers and DBs. Apply:

- Bounded exponential backoff + jitter;
- Transient vs. permanent failure classification;
- In-flight request caps and per-DB connection budgets;
- Quotas/TTLs on durable queues;
- Circuit breakers or pausing new dispatches as errors spike;
- Staggered worker startup to prevent a "thundering herd" post-outage.

**The goal is sustained committed throughput after recovery**, not maximum retry requests/second.

## 21. Measuring RTO, Backlog Drain, and Throughput Under Faults

### 21.1. Explicit Time Definitions

```text
t0 = baseline start
t1 = fault injected and confirmed active
t2 = client/manager detects fault
t3 = network restored, connections can re-establish
t4 = first useful business commit after restore
t5 = throughput returns to SLA steady state
t6 = expected backlog drained and output published
```

Report distinct derived metrics:

| Metric | Formula | Meaning |
| --- | --- | --- |
| **Failure detection latency** | `t2 - t1` | How long until the fault is noticed |
| **Reconnect / first progress latency** | `t4 - t3` | How long until useful commits resume post-restore |
| **Sustained recovery time** | `t5 - t3` | Time to restore full service rate |
| **Backlog drain time** | `t6 - t3` (if published at `t6`) | Total time to clear backlog and publish |
| **End-to-end job duration** | `t6 - jobStart` | Business SLA |
| **Throughput degradation** | Baseline vs. fault committed records/s | Degree of slowdown |
| **Retry amplification** | Total attempts / distinct logical work units | Replay overhead |
| **Missing/duplicate effects** | Source vs. sink reconciliation | Correctness |

**RTO can be defined in different ways across organizations:** "from `t1` until service recovers" or "from `t3` until progress resumes." Always state **exact start/end marks** when reporting RTO rather than mixing definitions.

### 21.2. Hypothetical Backlog Calculation Example

A source producer pushes `2,000 records/s` into a durable queue while workers steadily process `3,000 records/s`. A 60-second outage drops completion rate to 0 while the producer keeps enqueueing:

```text
Backlog built during outage ≈ 2,000 × 60 = 120,000 records

After restore:
  committed rate = 3,000 records/s
  arrival rate   = 2,000 records/s
  net drain      = 1,000 records/s

Theoretical drain time ≈ 120,000 / 1,000 = 120 seconds
```

**These illustrative numbers** omit reconnect/warm-up, redeliveries, retries, bursts, storage contention, and payload bytes. If the producer also stalls and cannot enqueue, backlog builds at the **source** rather than the broker. Measure where backlog actually sits rather than watching broker queue depth alone.

### 21.3. Throughput Must Count Business Outcomes

`processed_items_total` can double simply because one chunk retried. Reports must include at least:

- `item_attempts_total`, `chunk_attempts_total`;
- `unique_committed_records_total` or business audit counts;
- `retry_attempts_total`, `redelivery_total`;
- `queue_oldest_message_age_seconds` and in-flight counts;
- `business_reconciliation_mismatch_total`;
- `job_execution_duration_seconds` and `recovery_time_seconds`.

**Never treat manager publish rate as output throughput.** A message can sit durably on the broker while workers haven't committed anything.

## 22. Observability Can Break During Network Interruptions Too

During a network cut, logs, traces, and metric exporters can lose connectivity to collectors. Flatlines on a dashboard **do not automatically mean** workers stopped executing.

### 22.1. Require at Least Three Sources of Truth

| Source | Shows | Limitations |
| --- | --- | --- |
| **`JobRepository`** | `JobExecution`/`StepExecution`, checkpoints, statuses | Metadata may lag/go stale if DB link drops |
| **Business sink/audit** | What actually committed | Doesn't know whether manager received replies |
| **Broker metrics** | Ready/unacked, redeliveries, confirms, queue age | Doesn't prove business side effects |
| **App logs/traces** | Error timeline, correlation, node details | Exports can drop; sampling/missing traces |
| **Source manifest** | Expected work/bounds | Doesn't show how much committed |
| **Control plane / pod health** | Whether worker processes are alive | Alive doesn't mean transactions finished |

**Never directly edit `StepExecution` status** just to force it to match the business DB. Follow supported recovery procedures and reconcile mismatches between metadata and side effects.

### 22.2. Log by Correlation, Never Log Payloads

Structured log events should look like:

```json
{
  "event": "network_fault_observed",
  "job_type": "settlement-import",
  "worker_step_type": "settlementWorker",
  "fault_scenario": "reply_blackhole",
  "fault_run_id": "synthetic-fixture-run-001",
  "transport": "amqp",
  "error_category": "reply_timeout",
  "retry_attempt": 2,
  "duration_ms": 30000,
  "result": "pending_reconciliation"
}
```

Never dump full `ChunkRequest` payloads, financial figures, SQL bind values, tokens, or response bodies while debugging faults. Use opaque trace/correlation IDs and query business audits under proper access controls.

### 22.3. Metric Tags Must Stay Low Cardinality

Never attach per-record `recordId`, `partitionId`, `messageId`, or `faultRunId` as Prometheus labels across all records; cardinality explodes. Use bounded tags like `fault_type=blackhole`, `operation=publish`, `step_type=worker`, `status=failure`, keeping per-attempt details in logs, test reports, and `JobRepository`.

## 23. Test Matrix: From Single Link Cuts to Real Network Partitions

| ID | Failure Target | Fault Injected | Primary Verification |
| --- | --- | --- | --- |
| N01 | Manager→broker | Connection refused pre-publish | Zero lost logical requests |
| N02 | Broker→manager confirm | Block confirm post-receive | Ambiguous publish causes zero double effects |
| N03 | Broker→worker | Drop delivery for 60s | Bounded backlog growth, drains post-restore |
| N04 | Worker→broker ACK | Cut post-DB COMMIT | Redelivery/idempotency holds |
| N05 | Worker→manager reply | Reply blackhole | Manager never fakes success; recovers missing reply |
| N06 | Worker→DB pre-COMMIT | TCP reset | Clean rollback and retry |
| N07 | Worker→DB at COMMIT | Connection drop | Ambiguous outcome reconciled |
| N08 | Worker→`JobRepository` | Network drop post-chunk COMMIT | Safe checkpoint replay |
| N09 | Manager→`JobRepository` | Cut during aggregation | Never falsely reports completed |
| N10 | Worker→source DB | Read timeout mid-page | Reopens sealed source/unique sort cleanly |
| N11 | Worker→NFS | Drop mid-file stream | Restarts at exact version/offset |
| N12 | Worker→object store | Early stream EOF / timeout | Range/read retries drop zero records |
| N13 | Single worker | Node isolated | Does not block cluster; ownership holds |
| N14 | Asymmetric network | Requests pass, replies drop | Ambiguous completions, bounded timeouts |
| N15 | 2% packet loss | Netem | Retransmissions lose zero business records |
| N16 | 500±150ms latency | Toxiproxy | P95 and timeout/error budgets respected |
| N17 | Low bandwidth | Toxiproxy bandwidth toxic | Backpressure holds; no unbounded heap/queue |
| N18 | 60s blackhole | Timeout toxic | Bounded fault detection; progress resumes on restore |
| N19 | DNS failure | Break/test resolver in staging | No fallback to wrong/insecure endpoints |
| N20 | TLS handshake failure | Invalid cert / test CA | Fails securely; never disables TLS to "make it pass" |
| N21 | Broker process restart | Real service restart in test | Durable messages, confirms, and recovery hold |
| N22 | DB failover | Promote test DB topology | Writer never fakes COMMIT; connections reroute cleanly |
| N23 | Worker `kill -9` | Crash mid-chunk | Stale metadata detected; idempotent replay |
| N24 | Manager `kill -9` | Crash before reply aggregation | Never creates dual active managers |
| N25 | Outage then traffic burst | Restore with huge backlog | No retry storm; drains within SLA |
| N26 | Repeated flaps | 5s up / 5s down | Zero socket/thread leaks; bounded retries |
| N27 | Scale-in during outage | Terminate a worker | Broker redelivery and fencing/leases hold |
| N28 | Partial network to broker cluster | One broker endpoint unreachable | HA/router failover follows semantics |
| N29 | Metrics exporter cut | Block collector | Job/sink audits still allow clear verdict |
| N30 | Concurrent broker + DB faults | Two staggered faults | Runbook holds; never claims fake atomicity |

**You do not need to run all 30 scenarios on every pull request**; tier into smoke, CI integration, nightly chaos, and pre-release rehearsals. However, **post-COMMIT pre-ACK/reply** failure windows must run regularly on critical data pipelines.

### 23.1. Test IDs and Reproducibility Metadata

Every test run should capture:

```text
testId / build SHA / Spring Batch version
businessBatchId / immutable manifest ID
network topology (client -> proxy -> target)
fault type + direction + intensity
fault start/end timestamps (monotonic where possible)
timeout/retry/prefetch/pool settings
expected item IDs and business totals
actual DB ledger and sink totals
JobInstance / JobExecution / StepExecution history
broker ready/unacked/dead-letter/reply metrics
worker generations and crash/restart events
pass/fail/inconclusive + evidence links
```

Never store secrets, PII, or raw payloads in test artifacts or widely shared alerts. Use synthetic datasets and opaque IDs.

## 24. Java: Integration Test Contract for Network Cuts

In unit tests, you can mock exceptions to test retry classification. Yet **integration tests** must run real brokers/DBs in isolation with precisely timed fault injection.

### 24.1. Event-Marker Test Interfaces

```java
// PSEUDOCODE: custom test-harness interfaces,
// NOT built-in Spring Batch APIs.
interface TestFaultController {
    void cutWorkerReplyPath();
    void restoreWorkerReplyPath();
}

interface TestProbe {
    boolean targetBusinessCommitObserved();
    boolean replyTimeoutObserved();
    boolean jobTerminal();
    long uniqueCommittedRows();
    long unexpectedDuplicateEffects();
    long expectedInputRows();
    boolean allLogicalPartitionsCovered();
    boolean sameManifestOnRestart();
}

@Test
void lostReplyAfterCommit_doesNotDuplicateBusinessEffects() {
    TestProbe probe = startIsolatedFixture(
            "manifest-network-fixture-v1");

    try {
        await().atMost(Duration.ofSeconds(90))
               .until(probe::targetBusinessCommitObserved);

        faultController.cutWorkerReplyPath();

        await().atMost(Duration.ofSeconds(60))
               .until(probe::replyTimeoutObserved);
    } finally {
        faultController.restoreWorkerReplyPath();
    }

    resumeOrRestartBySupportedProcedure();

    await().atMost(Duration.ofMinutes(5))
           .until(probe::jobTerminal);

    assertThat(probe.uniqueCommittedRows())
            .isEqualTo(probe.expectedInputRows());
    assertThat(probe.unexpectedDuplicateEffects()).isZero();
    assertThat(probe.allLogicalPartitionsCovered()).isTrue();
    assertThat(probe.sameManifestOnRestart()).isTrue();
}
```

This is **not copy-paste compilable Java**: `startIsolatedFixture`, `faultController`, `resumeOrRestartBySupportedProcedure`, `await`, and `assertThat` must be wired by your project/test framework. It illustrates the **test contract**, not Spring Batch APIs.

**Race-condition warning:** waiting for "DB COMMIT observed" before cutting the reply **does not guarantee** the reply wasn't already sent in the intervening milliseconds. High-precision tests use a **hook/barrier between commit and ACK/reply** in the worker test fixture or verify via proxy that zero reply frames exited; otherwise label the test **best-effort** rather than claiming an exact failure-window hit.

### 24.2. Layered Assertions

```text
Transport:
  Publish confirm received? Request delivered? ACKed? Replied? Redelivered?

Batch metadata:
  JobInstance? JobExecution? StepExecution names/statuses/attempts?

Business:
  Unique keys? Version/hash? Zero duplicate side effects? Totals?

Performance:
  Detection latency? Reconnect? Drain time? P95? Error budget?

Observability:
  Logs/traces visible post-restore? Alerts? Zero sensitive payloads?
```

A test can PASS on data correctness yet FAIL on SLOs (slow recovery), or PASS throughput yet FAIL correctness (duplicated business records). Evaluate **each dimension independently**.

## 25. JobRepository and Restarting After Network Interruptions

### 25.1. JobInstance vs. JobExecution

In Spring Batch:

- **`JobInstance`** is identified by job name and identifying `JobParameters`.
- **`JobExecution`** is one concrete run/restart attempt of a `JobInstance`.
- **`StepExecution`** stores state for one step/partition execution.
- **`ExecutionContext`** persists checkpoints for restart.

If the network drops and `JobExecution` enters `FAILED`, restart the **exact same `JobInstance`** when appropriate. Incrementing `run.id` on rerun creates a **brand-new `JobInstance`** that reprocesses the whole input—not an equivalent restart test.

### 25.2. Completed Partitions vs. Failed Partitions

In standard partitioned steps, partitions already `COMPLETED` in the prior execution **do not automatically re-execute** on restart, while incomplete/failed partitions rerun and the manager aggregates both old and new results. However, `allowStartIfComplete`, custom splitters/handlers, and business recovery policies can change behavior.

**Never alter `partitionName → input/range` within the same `JobInstance`** to "exploit new workers" post-outage. Checkpoints bind to logical partition identities and state; changing mappings can make readers silently skip records.

### 25.3. Stale STARTED States and Worker Fencing

If a manager or worker is killed or disconnected, the repository may remain `STARTED` with no end timestamp. Never blindly:

- Run `UPDATE BATCH_JOB_EXECUTION SET STATUS='FAILED'` unconditionally;
- Launch a new manager before verifying the old manager quiesced;
- Accept redelivered requests writing the same output path without fencing;
- Declare success simply because the broker queue is empty;
- Wipe `ExecutionContext` and restart for a "clean re-read."

Before recovery: check whether old processes/worker generations remain alive, inspect sink/outbox ledgers, verify source versions, stop/fence old writers, then execute the **supported recovery workflow for your Spring Batch version and topology**.

### 25.4. The Truth About "Exactly-Once" in Framework Docs

Spring Batch uses `JobRepository` to track step executions and support restarts. That prevents **re-running a logical step already marked complete in metadata**. Yet it **does not guarantee end-to-end exactly-once** across external databases, brokers, files, APIs, or side effects sitting outside one transaction boundary.

Network-interruption tests must prove **business-level exactly-once effects** when required, using idempotency, ledgers, and reconciliation—never inferring it from "once" wording at the `StepExecution` level.

## 26. Combining Throughput Testing with Fault Injection

A fault test on an idle job with one client may pass easily, whereas a peak-hour outage triggers a **backlog + reconnect storm**.

Test under at least these profiles:

| Profile | Pre-Fault | During Fault | Post-Restore |
| --- | --- | --- | --- |
| **Idle connection** | Light work, check heartbeats | Cut 30–60s | Client detects and reconnects |
| **Steady load** | Stable throughput | Inject latency/loss or cut | Service rate recovers |
| **Peak/burst** | Queues and workers near capacity | Cut worker→DB/broker | Backpressure holds; zero OOM/retry storms |
| **Long-running partition** | Step reading large file/DB stream | Cut mid-reader | Resumes from accurate checkpoint |
| **Repeated flaps** | Cyclic disconnect/reconnect | 5–10 cycles | Zero leaked connections, tasks, or memory |
| **Failover + load** | Broker/DB replica fails | Route to surviving node | Source consistency and idempotency hold |

### 26.1. Control Milestones in Benchmarks

To avoid misattributing proxy overhead:

1. **Direct baseline (no proxy)** on the exact same fixture.
2. **Through-proxy baseline with zero faults injected**.
3. **Toxiproxy/netem latency/loss injection**.
4. **Hard interruption** over a fixed window.
5. **Restore + backlog drain**.
6. **Repeat** with identical data shape, chunk size, worker count, and DB capacity.
7. **Fault recovery** on the same `JobInstance`.
8. **Reconciliation** at the business sink.

If the zero-fault proxy baseline is already 20% slower, account for that overhead instead of blaming the entire gap on toxics.

### 26.2. Illustrative Benchmark Example

Assume an immutable manifest of 1 million records and four workers:

| Scenario | Job Runtime | Failed/Replayed Attempts | Unique Sink Rows | Preliminary Conclusion |
| --- | ---: | ---: | ---: | --- |
| Direct baseline | 5m00s | 0 | 1,000,000 | Baseline |
| Through proxy, no fault | 5m05s | 0 | 1,000,000 | Minimal proxy overhead |
| 200ms delay | 6m20s | 0 | 1,000,000 | Slower yet accurate |
| 45s blackhole | 7m15s | 12 | 1,000,000 | Evaluate SLA/recovery |
| DB COMMIT reply lost | 7m40s | 3 | 1,000,000 | PASS **only if** duplicate effects = 0 |
| 5 network flaps | 9m10s | 24 | 1,000,000 | May breach SLA |

**All numbers in this table are hypothetical**, not actual Spring Batch/Toxiproxy runs. `unique sink rows = 1,000,000` alone cannot detect external non-DB side effects (emails, payments, double credits), so real tests must audit those effects too.

### 26.3. Distinguishing Degraded vs. Failed

A system can be:

- **Degraded yet correct:** runtime rises 40% while still meeting recovery SLAs with zero lost/duplicated data.
- **Failed fast and cleanly:** job reports `FAILED` without publishing bad output; operators can restart validly.
- **Incorrect success:** job reports `COMPLETED` while missing records—the worst failure mode.
- **Inconclusive:** telemetry cannot tell whether DB committed before losing reply vs. never committed; never mark PASS.

## 27. What Dashboards Need During Fault Tests

| Category | Suggested Metric | Meaning |
| --- | --- | --- |
| Network | `network_fault_active`, `proxy_connection_resets_total` | Proves fault actually engaged |
| Transport | `publish_confirm_latency_seconds`, `consumer_unacked_count` | Ambiguous publishes/ACKs |
| Messaging | `broker_queue_depth`, `oldest_message_age_seconds` | Backlog and work age |
| Manager | `chunk_reply_timeout_total`, `pending_replies` | Unrecorded worker outcomes |
| Worker | `worker_active_tasks`, `task_rejected_total` | Concurrency/queue saturation |
| DB | `db_pool_pending`, `db_commit_p95_seconds` | Downstream and commit latency |
| Batch | `step_failed_total`, `job_restart_total` | Fault and recovery events |
| Business | `unique_committed_records_total` | True useful throughput |
| Business | `reconciliation_mismatch_total` | Missing or duplicate data |
| Recovery | `time_to_first_commit_after_restore_seconds` | Speed of initial recovery |
| Recovery | `backlog_drain_seconds` | Post-outage SLA |
| Reliability | `redelivery_total`, `retry_attempts_total` | Retry amplification |
| Observability | `missing_telemetry_window_seconds` | Dashboard blind spots |

Metric names are **illustrative suggestions**, not framework defaults. Also record fault ID, direction, manifest, worker count, Java/app versions, baseline throughput, and exact SLAs.

### 27.1. Never Measure Everything Against One Host Clock

Manager, workers, broker, and database may have drifting clocks. Subtracting `workerCommitTime - managerDispatchTime` across unsynced clocks yields negative or skewed latencies. Use monotonic timers intra-process, distributed traces with clock discipline, and broker-side queue age with exact semantics—always documenting which boundaries metrics cover.

### 27.2. Metric Exporters Suffer Network Cuts Too

If Prometheus scrapes fail during an outage, "zero throughput metric" does not prove workers stopped committing. Cross-check business sink, `JobRepository`, and broker state, and mark missing observability explicitly instead of interpolating 0 without evidence.

## 28. Runbook When Network Interruptions Hit Outside Tests

### Step 1 — Identify the Fault Domain

Which link failed—manager, broker, worker, sink, source, or `JobRepository`? Single AZ or whole region? DNS, TLS, socket timeout, RST, packet loss, or full service outage? Never automatically call every `IOException` a network outage.

### Step 2 — Relieve Immediate Pressure

If downstream is unresponsive, **pause admission** of new jobs/chunks, cap concurrency, and curb retry storms. Never kill all workers before checking which transactions are mid-commit, which can multiply ambiguous outcomes.

### Step 3 — Verify Durable Work Sources

Is the manifest/snapshot sealed? Are durable broker queues/requests persisted and source retention intact? Will waiting messages expire into DLQs or retention limits?

### Step 4 — Establish Commit Ground Truth

Check business sink ledgers, unique keys, totals, and external API idempotency status. Never decide to replay solely from "reply not seen."

### Step 5 — Verify Ownership and Worker Generation

Are old workers still running or writing? Did a manager failover cause split-brain? If so, quiesce/fence before reassigning logical partitions.

### Step 6 — Restore Network and Ramp Capacity Carefully

Verify DNS, routing, TLS, DB/broker health, and pool reconnects. Reopen admission via quotas instead of dumping the entire backlog at once; monitor CPU, memory, connections, retry rates, and queue age.

### Step 7 — Recover via `JobRepository`

Inspect `JobInstance`, all `JobExecutions`, partition `StepExecutions`, and stale `STARTED` states. Execute stop/recovery/restart via supported Spring Batch APIs and runbooks, keeping identifying `manifestId` and partition mappings intact.

### Step 8 — Reconcile Before Publishing

Do all source IDs, record versions, and business totals match? Did any duplicate side effects happen? If unresolved, hold job/publish status at **`FAILED`/`PENDING_RECONCILIATION`** per workflow—never fake a successful `StepExecution`.

### Step 9 — Record RTO and Postmortem

Log exact outage window, detection latency, reconnect time, backlog drain, lost replies, redeliveries, retries, RTO, and business impact. Update timeout, backoff, and idempotency tests to prevent recurrence.

## 29. Case Study: 8 Workers, Broker Flaps, and Ambiguous DB Commits

A payment-ingestion platform uses remote chunking:

- Manager reads 4 million sealed records.
- `chunk=200`; four workers normally run concurrently, scaling to eight during bursts.
- RabbitMQ transports requests and replies.
- PostgreSQL stores the sink; `JobRepository` sits in a metadata DB with a separate transaction.
- An HTTP API enriches transaction status.
- Reporting publish SLA is 40 minutes.

### 29.1. Observed Situation

In staging, broker connectivity flapped 3 times for 20 seconds each. Workers occasionally committed SQL yet failed to send replies. The manager timed out, and the scheduler minted a brand-new `JobInstance` via `run.id` instead of restarting the failed instance. Several transactions hit the HTTP API twice.

Symptoms:

```text
Broker redelivery ↑
Manager pendingReplies ↑
DB unique rows ≈ expected
External HTTP calls > expected
Worker count ↑, committed throughput fails to scale proportionally
JobRepository holds multiple JobInstances for the same logical snapshot
```

**Having expected unique DB rows was not enough to call the system correct**: external HTTP side effects fired repeatedly.

### 29.2. Redesigning the Fault Test

1. Use **one immutable identifying `manifestId`**, never minting a new `run.id` on retries.
2. Place one proxy between **worker↔broker** and a separate proxy between worker↔sink DB.
3. Run a zero-fault through-proxy baseline to measure proxy overhead.
4. Inject a reply blackhole post-worker `COMMIT` using a deterministic barrier test.
5. Reconcile the DB ledger, external API idempotency keys, and broker reply states.
6. Inspect `JobRepository` worker step states without editing `BATCH_*` directly.
7. Restore the network and quiesce/fence stale workers before restarts if needed.
8. Enforce bounded retries with backoff/jitter and cap broker in-flight counts.
9. Re-test at peak traffic, measuring reconnect storms and drain ETA.
10. Require passing **business uniqueness, completeness, publish SLA, and RTO**.
11. Watch connection pool, thread, and heap leaks across five flap cycles.
12. Promote the commit-before-reply scenario into CI integration/nightly suites.

### 29.3. Metrics to Report

| Property | Illustrative Value |
| --- | --- |
| Snapshot | `settlement-2026-11-26-v1` |
| Expected records | 4,000,000 |
| Actual unique sink records | 4,000,000 |
| Unexpected duplicate external API effects | 0 |
| Number of network flaps | 3 |
| Longest interruption | 20 seconds |
| Max reconnect delay | 28 seconds |
| Backlog drain | 6 minutes post-restore |
| Job publish duration | 37 minutes |
| Wrong `JobInstance` reruns | 0 |
| Verdict | PASS **only if** full test evidence holds |

This table **illustrates expected post-fix outcomes**, not an actual run report. If you cannot verify whether the external API applied a transaction twice, correctness verdict must be **`INCONCLUSIVE`** even if the DB ledger reconciles.

## 30. Common Misconceptions

| Claim | Reality |
| --- | --- |
| "`throw new IOException` equals a network cut." | Fails to reproduce TCP blackholes, lost ACKs, and ambiguous commits. |
| "Cutting one pod covers all network failures." | Each edge has distinct semantics; map fault domains explicitly. |
| "Broker publisher confirm proves the DB wrote." | Confirm only proves the broker accepted the publish per contract. |
| "Consumer ACK means manager received the reply." | Delivery ACK differs from business replies and repository metadata. |
| "Lost reply guarantees broker redelivery." | Depends on when the request was ACKed and consumer adapter semantics. |
| "DB socket timeout means `COMMIT` rolled back." | Commit outcome can be ambiguous. |
| "Manual ACK prevents duplicates." | Channel drops still trigger redeliveries. |
| "Retrying immediately recovers fastest." | Can cause retry storms and saturate sinks. |
| "Once network heals, the job automatically resumes everything." | Stale executions, timeouts, ownership, and restart policies still require handling. |
| "The same `JobInstance` can switch ranges on restart." | Checkpoints and partition identities can break. |
| "`COMPLETED` job means zero duplicate business effects." | Requires ledgers, unique keys, and side-effect reconciliation. |
| "Same source filename means identical data." | Inputs must be immutable and version-pinned. |
| "Toxiproxy automatically affects all service traffic." | Only connections routed through the proxy experience faults. |
| "Downstream Toxiproxy latency equals two-way RTT." | Downstream is one direction; upstream uses its own stream. |
| "`tc loss 2%` means losing 2% of business records." | TCP retransmissions and app retries alter observed ratios. |
| "`tc qdisc del` is safe on any interface." | Can strip another system's scheduling; use test namespaces only. |
| "`Thread.sleep` reliably hits post-commit timing." | Racy; use deterministic barriers or fault hooks. |
| "Testcontainers pseudocode compiles unchanged on any version." | Container/proxy APIs evolve; pin versions. |
| "Separate DB and `JobRepository` share one transaction." | A local transaction manager does not span both automatically. |
| "Cutting production links first is fine for testing." | Inject faults strictly in isolated environments before approved rollout. |
| "Silent metrics mean silent workers." | Telemetry exporters can lose connectivity too. |
| "Queue depth = 0 proves the job is done." | Unacked, in-flight, or lost-reply work may remain. |
| "More workers always cut recovery time." | DB/broker can saturate during reconnect storms. |
| "Testing only the success path covers network faults." | Failure windows change commit/ACK/retry semantics. |

## 31. Self-Check Questions

**Q1.** The broker confirmed a chunk, yet the manager never got a worker reply. Can those business records be marked committed?

*Hint:* No. Publisher confirm proves only that the broker accepted the publish; verify worker/sink results and correlation.

**Q2.** A worker commits to the DB then loses TCP before ACKing. The broker redelivers the message. What prevents double-crediting money?

*Hint:* Stable business operation IDs, ledger/unique constraints/idempotent writers in the right transaction, and external side-effect reconciliation.

**Q3.** Toxiproxy is running, yet workers still point directly to `rabbitmq:5672`. Is the blackhole test valid?

*Hint:* No; workers bypassed the proxy, so the fault never touched target traffic.

**Q4.** Why does a TCP blackhole differ from an RST when measuring RTO?

*Hint:* Blackholes wait on heartbeats or socket timeouts while RSTs close connections immediately, changing detection latency.

**Q5.** 120,000 records sit in backlog; post-restore arrival is 2,000/s and committed throughput is 3,000/s. What is the theoretical drain time?

*Hint:* `120,000 / (3,000 − 2,000) = 120 seconds`, assuming steady throughput and zero retry overhead.

**Q6.** A `JobInstance` has 20 partitions; 17 complete and the manager crashes. Does restarting with a fresh `run.id` still restart the same `JobInstance`?

*Hint:* No. Keep identifying parameters constant so the framework reuses the logical `JobInstance` per policy.

**Q7.** Why can waiting for DB `COMMIT` then `sleep(10)` before cutting replies miss the failure window?

*Hint:* The worker may already have sent the reply within those 10 ms; use a pre-ACK/reply barrier or proxy verification.

**Q8.** Does a `STARTED` status in `JobRepository` after `kill -9` prove the worker is still running?

*Hint:* No. Metadata may be stale; verify live processes/generations, sink state, and fencing before recovery.

**Q9.** When testing HTTP side effects, is reconciling row counts in PostgreSQL alone sufficient?

*Hint:* No. External APIs may be called twice outside DB transactions; check idempotency keys/audits or independent reconciliation.

**Q10.** When connectivity to the metrics collector drops, the committed throughput dashboard reads 0. Does that prove the sink processed nothing?

*Hint:* No. Cross-check `JobRepository`, broker metrics, and business DB audits once telemetry recovers.

## 32. Pre-Execution Network Interruption Test Checklist

- [ ] Using an isolated staging/container namespace or approved environment—never cutting production networks accidentally.
- [ ] Explicitly identifies remote chunking, remote partitioning, local partitioning, or parallel steps.
- [ ] Real traffic diagram mapped for manager, workers, broker, source, sink, and `JobRepository`.
- [ ] Every fault specifies **network edge, direction, and timing**.
- [ ] Confirmed all clients route through proxies with zero bypass routes.
- [ ] Network fault tests separated from process crashes and broker/DB service restarts.
- [ ] Toxiproxy/netem versions, toxics, images, ports, and control APIs tightly scoped.
- [ ] `finally`/teardown network restoration and watchdog test timeouts configured.
- [ ] Synthetic test data, immutable manifests, and expected IDs/amounts/checksums locked.
- [ ] Identifying `JobParameters`, partition names, and ranges remain stable across restarts.
- [ ] Timeout, heartbeat, connect, read, reply, and retry settings verified per layer.
- [ ] Bounded retries, exponential backoff/jitter, quarantine, and broker retention configured.
- [ ] Business work never ACKed/deleted before durable persistence per contract.
- [ ] Broker confirm, consumer ACK, worker reply, sink COMMIT, and repository status distinguished.
- [ ] Both pre-COMMIT rollback and post-COMMIT ambiguous outcome scenarios included.
- [ ] Deterministic fault hook/barrier used for **commit-before-ACK/reply**, not `sleep` alone.
- [ ] Writer enforces a business idempotency ledger or equivalent mechanism, catching payload conflicts.
- [ ] External API/email/file effects have duplicate controls independent of the DB.
- [ ] Worker generations enforce ownership/fencing on manager failover or redelivery.
- [ ] Runbook handles stale `STARTED` states via supported operations—never ad-hoc `BATCH_*` edits.
- [ ] All logical partitions and expected manifests reconciled, not just `StepExecution` row counts.
- [ ] Source DB/file/object versions tested under mid-read network cuts.
- [ ] For remote chunking, missing/late replies, header correlation mapping, and DLQs tested.
- [ ] For remote partitioning, manager↔`JobRepository` and worker↔`JobRepository` tested separately.
- [ ] For Kafka/RabbitMQ, redelivery/ACK, reconnects, prefetch, and retention tested.
- [ ] Steady load, peak/burst, long-running partition, and repeated flap profiles covered.
- [ ] Detection latency, recovery time, backlog drain, P95, and committed throughput measured.
- [ ] Queue age, unacked counts, connections, DB pool, retries, and job status monitored.
- [ ] Verified metrics/logs never leak raw business payloads or secrets.
- [ ] Missing telemetry never interpreted as zero throughput.
- [ ] PASS/FAIL/INCONCLUSIVE verdicts split independently by **business correctness** and **SLOs**.
- [ ] Report archived with build version, topology, fault parameters, and evidence links.
- [ ] Zero-fault baseline rerun before/after to catch proxy overhead or leaked test artifacts.
- [ ] Every final result reconciled for exact unique keys/totals and zero duplicate side effects.

## References

- [Spring Batch — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): local/remote partitioning, remote chunking, `PartitionHandler`, and restarts.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): Spring Batch 5.x configuration, worker `StepExecution`, and concurrency.
- [Spring Batch Integration — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html): manager/worker chunk requests, replies, remote partitioning, and JMS correlation.
- [Spring Batch — Domain Language of Batch](https://docs.spring.io/spring-batch/reference/domain.html): `JobInstance`, `JobExecution`, `StepExecution`, and checkpoints.
- [Spring Batch — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): `ItemStream`, `ExecutionContext`, and restarts.
- [Spring Batch — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): metadata persistence, transactions, and DBs.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher confirms, ACKs, redelivery, and data safety.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): in-flight unacked deliveries and concurrency.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): network partitions, connection recovery, and broker durability.
- [Apache Kafka — Consumer Configuration](https://kafka.apache.org/documentation/#consumerconfigs): poll/rebalance/offset settings.
- [Testcontainers for Java — Toxiproxy Module](https://java.testcontainers.org/modules/toxiproxy/): proxy containers, network isolation, and fault tests.
- [Toxiproxy — Project README](https://github.com/Shopify/toxiproxy): REST API, `latency`, `timeout`, `reset_peer`, and `bandwidth` toxics.
- [Linux netem(8)](https://man7.org/linux/man-pages/man8/netem.8.html): packet delay, loss, reordering, and limitations.
- [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): transaction-safe uniqueness/dedup ledgers.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): commit behavior and isolation.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): termination, restarts, and worker lifecycles.

**Key takeaway:** **Testing network interruptions** is not pulling a cable once to see if Spring Batch keeps running. It is a disciplined suite verifying **every request–ACK–reply–COMMIT–checkpoint window** inside a realistic topology within an isolated environment. Combine **restorable fault injectors, immutable snapshots, bounded retries, idempotent sinks, worker fencing, `JobRepository` audits, backlog/RTO metrics, and business reconciliation**. Only when zero data is lost or duplicated, recovery is controlled, and SLAs pass can you conclude a Spring Batch system is network-resilient.
