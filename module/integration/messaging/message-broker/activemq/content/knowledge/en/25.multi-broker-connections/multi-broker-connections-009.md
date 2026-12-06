# Designing Cross-Region Connections with Latency, Network Loss, and Bandwidth Limits

> **Chapter:** Multi-Broker Connections  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — Apache ActiveMQ Classic and Artemis for asynchronous queue/topic messaging, routing, JMS, Java producers/consumers, acknowledgment, transactions, redelivery, DLQ, security, and reliable broker operations.  
> **Focus:** Designing links **across two network/geographic regions** with high RTT, partial disconnects, and bandwidth caps. Primary examples use **Artemis Core bridge** between two independent brokers, Java 17, and Jakarta JMS; clearly distinguished from **ActiveMQ Classic Network of Brokers**. Timing and capacity figures below are for **labs**, not production defaults.

## 1. Problem: Cross-Region Sending Differs from Single-LAN Sending

A system operates in two regions A and B. Applications in A emit `OrderConfirmed` events; fulfillment services in B must receive them. Region A must stay operational if the WAN drops for 20 minutes. Path A→B has roughly 180 ms round-trip latency (RTT), a 40 Mbit/s cap, and occasional packet loss.

The engineering team must settle four **distinct** guarantees:

1. **When is producer A ACKed?** Once broker A durably records the message, or only after waiting for B?
2. **During 20 minutes without WAN, where do messages sit?** Does the source queue have enough disk/backlog headroom and a plan when full?
3. **When WAN recovers, can messages be resent?** If A missed confirmation from B, it may retransmit a message B already accepted.
4. **Can ordering and exactly-once be promised?** The bridge protects transit at the broker layer, but does not replace application version checks/idempotency.

### 1.1. Recommended Topology for a Unidirectional Flow

~~~text
       REGION A (order intake)                  WAN                       REGION B (fulfillment)

  Java producer --JMS--> Artemis A                                       Artemis B --> Java consumer
                              |                                              ^
                           address                                           |
                         orders.events                                      |
                       MULTICAST                                            |
                    /              \                                        |
           orders.local         wan.region-b.out -- Core bridge/TLS --------+
          (local queue)         (durable queue)                   forward to orders.remote.in
                                                                        (ANYCAST)
                                                                         |
                                                                orders.remote.process

  A ACKs producer once A commits locally.
  Bridge owns forwarding the copy in wan.region-b.out.
  B ACKs consumer once business effect and JMS transaction complete.
~~~

**This is a unidirectional event transfer**, not a unified WAN-spanning broker cluster or synchronous database replication. Each region manages its own broker, storage, security, and failure domain.

### 1.2. Four Requirements to Decide Before Picking a Mechanism

| Requirement | Design Question | Consequence |
|---|---|---|
| Availability of A | When WAN breaks, keep accepting events? | Requires durable queue on A and disk/backpressure policy |
| Cross-region RPO | Maximum acceptable loss of events not yet at B if **all of region A is permanently lost**? | Async bridge does not promise `RPO=0` |
| Post-partition RTO | Once WAN returns, how fast must backlog drain? | Must have **headroom** above new arrival rate |
| Ordering | Order needed per order, tenant, or system-wide? | Determines partition/group key, parallelism, and version guards |

Never start by asking "how many connections should we open?" before clarifying the business contract. More connections cannot fix an under-provisioned link or a hot key requiring sequential handling.

## 2. Choosing the Right Inter-Broker Connection Model

| Option | Appropriate When | Trade-Offs / Checks Needed |
|---|---|---|
| **Artemis Core bridge A→B** | Forwarding a message stream routed to a **specific source queue** to another broker's address; want A to hold backlog during WAN outage | Unidirectional unless configured both ways; Core connection, routing, retries, duplicate detection, and backpressure |
| **Artemis federation** | Linking queues/addresses across brokers via federation policies; transfers only per configured demand/policy | Must understand queue/address federation, policy matching, demand, topology, and version; does not replace RPO design |
| **Artemis cluster** | Multiple brokers with supported cluster routing/topology, usually nearby with suitable latency | High RTT/partitions complicate operations and routing; do not stretch one cluster blindly across geographies |
| **Classic Network of Brokers** | Systems using ActiveMQ Classic with demand forwarding/subscription networks | Differs from Core bridge; needs `networkTTL`, `duplex`, `conduitSubscriptions`, advisory/demand, and loop policies |
| **Forwarder app / outbox relay** | Need custom filtering, transformation, per-tenant policy, reconciliation, or different protocols | Adds operational code/state; must build ACK, retry, dedup, and observability yourself |
| **Synchronous cross-region transaction** | Business genuinely requires remote-region confirmation before commit | RTT and availability dominate latency; far more complex, not a default JMS bridge feature |

**Recommended lab architecture:** two independent Artemis brokers + one explicit Core bridge from a dedicated WAN queue on A. This cleanly demonstrates that producers stay decoupled from WAN on the direct send path while the bridge handles durable forwarding.

**Do not symmetrically configure bridges A→B and B→A on the same address hoping brokers prevent loops automatically.** Message loops, duplicate storms, and amplification can result. For bidirectional flows, use **direction-separated addresses/queues** (`orders.a-to-b`, `orders.b-to-a`), define origin/hop policies, and test anti-echo behavior first.

## 3. Distinguishing ACK Milestones on the A→B Path

A message has no "single system-wide ACK."

~~~mermaid
sequenceDiagram
    participant P as Producer A
    participant A as Artemis A
    participant L as WAN Queue A
    participant B as Artemis B
    participant C as Consumer B

    P->>A: JMS send + commit persistent
    A->>L: Store reference in durable queue
    A-->>P: Local JMS commit OK
    Note over P,B: Cannot yet conclude B received it
    L->>B: Core bridge forwards message
    B-->>L: Broker-level confirmation
    Note over L,B: Timeout here can cause bridge resend
    B->>C: Dispatch from target queue
    C->>C: Business transaction + idempotency
    C-->>B: JMS ACK / commit
~~~

**Milestones to record in telemetry:**

- `A_LOCAL_COMMITTED`: producer received broker A's commit result.
- `B_BROKER_RECEIVED`: broker B accepted the forwarded message, depending on bridge persistence/ack settings.
- `B_BUSINESS_COMMITTED`: consumer B safely executed business side effects.
- `B_JMS_ACKED`: consumer B confirmed delivery.

A responds to the producer **before** B finishes processing. If region A is completely destroyed with **unforwarded** messages, region B may never receive them; that is **non-zero RPO** for an async link unless another replication/backup tier protects the source.

If WAN drops right when broker B accepted the message but confirmation failed to reach A, the bridge may forward again. Artemis bridges offer **duplicate detection**, yet consumers still need idempotency because caches are bounded and business retries/DLQ replays can introduce duplicates.

### 3.1. Producer JMS ACK vs. Bridge Acknowledgment

A JMS producer does not automatically learn "B finished processing" just because `send()` or `commit()` on A succeeded. The bridge uses its own confirmation protocol between brokers A and B.

Nor should you assume a message leaving WAN queue A means B completed business work: that is the **forwarding boundary**, whereas B's business handler/ACK is the next boundary.

### 3.2. No Default Distributed Transaction

A JMS transaction on A does not span A, WAN, B, and the consumer's database as a single atomic transaction. Local durability, bridge duplicate detection, and consumer idempotency must be designed **together**, never mislabeled end-to-end exactly-once.

## 4. Artemis Config: Source A Splits One Multicast Address into Two Queues

On **broker A**, applications publish to address `orders.events`. It routes to:

- Queue `orders.local` for region-A local processing (if any).
- Queue `wan.region-b.out` **reserved solely for the Core bridge**. Never attach normal business consumers to this queue, as competing consumers could steal messages before the bridge forwards them.

`broker.xml` snippet **inside the existing `<addresses>` section**:

~~~xml
<address name="orders.events">
    <multicast>
        <queue name="orders.local" durable="true"/>
        <queue name="wan.region-b.out" durable="true"/>
    </multicast>
</address>
~~~

**Why MULTICAST?** Each queue receives its **own reference** to the same event, so local processing never deletes the WAN copy. Configuring two ANYCAST queues on the same address lets the broker pick **one** queue per message, dropping the other branch.

If local processing is unnecessary, you can create just one source queue for the bridge with appropriate routing, while ensuring **no competing consumer** touches the forwarding queue.

### 4.1. Region B's Destination

On **broker B**, create ANYCAST address `orders.remote.in` and processing queue:

~~~xml
<address name="orders.remote.in">
    <anycast>
        <queue name="orders.remote.process" durable="true"/>
    </anycast>
</address>
~~~

A's bridge forwards to **address** `orders.remote.in` on B. B routes messages into queue `orders.remote.process`. **Pre-provision the destination** or verify auto-create policies; if B cannot route, never equate a live TCP connection with completed delivery.

### 4.2. Avoid Accidental Overlapping Rules

Merge these snippets into existing `broker.xml` files; **do not add duplicate `<addresses>` blocks** or delete existing addresses. With wildcard security/`address-settings`, confirm rules match both `orders.events` and `orders.remote.in`.

Distinct queue/address names are intentional:

| Component | Name | Meaning |
|---|---|---|
| A: input address | `orders.events` | Publisher sends via JMS Topic / multicast |
| A: local queue | `orders.local` | Intra-region processing |
| A: bridge source queue | `wan.region-b.out` | Backlog awaiting forwarding; no other app consumers allowed |
| B: forwarding address | `orders.remote.in` | Target for Core bridge delivery |
| B: business queue | `orders.remote.process` | Consumer B processes messages |

## 5. Artemis Core Bridge with Reconnect, Duplicate Detection, and TLS

### 5.1. Connector on Broker A Pointing to Broker B

Example inside `<connectors>` of **broker A**:

~~~xml
<connector name="region-b-core-tls">
    tcp://mq-b.internal.example:61617?sslEnabled=true;trustStorePath=/run/secrets/wan-ca.p12;trustStorePassword=REPLACE_WITH_SECRET;trustStoreType=PKCS12;verifyHost=true
</connector>
~~~

Mandatory requirements:

- `mq-b.internal.example` must resolve from broker A and **match the DNS SAN** of B's certificate.
- Port **61617** is an example TLS acceptor port on B, not a fixed universal default.
- `sslEnabled=true` enables TLS on the Core connector; `verifyHost=true` protects endpoint identity.
- The truststore must hold the appropriate trusted CA; never use `trustAll=true` or disable hostname verification.
- `REPLACE_WITH_SECRET` is a placeholder only. **Never commit real truststore passwords to Git/XML**; use secret management/password masking and proper file protection per deployment/version. Interpolated URIs can leak in debug/diagnostics, so ensure redaction.
- For mTLS, add a client keystore/cert and configure the acceptor to require client authentication. Server-auth TLS + username/password **differs from** mTLS.

### 5.2. Acceptor on Broker B

`<acceptors>` snippet on **broker B**:

~~~xml
<acceptor name="wan-core-tls">
    tcp://0.0.0.0:61617?protocols=CORE;sslEnabled=true;keyStorePath=/run/secrets/broker-b.p12;keyStorePassword=REPLACE_WITH_SECRET;keyStoreType=PKCS12;needClientAuth=false
</acceptor>
~~~

The acceptor must allow the **CORE protocol** because this is an **Artemis Core bridge**, not an ActiveMQ Classic Network Connector. `0.0.0.0` binds interfaces; firewalls/network policies must restrict connections solely to region A's source, never exposing the port publicly.

`needClientAuth=false` means the broker does not require a client TLS certificate. The bridge still requires **broker-level authentication** (user/password) and **`send` permission** on B. If using mTLS, update both sides consistently and map certificate principals per your security backend.

### 5.3. Bridge Configuration on A

Snippet inside `<bridges>` of **broker A** (**does not apply to Classic**):

~~~xml
<bridge name="orders-a-to-b">
    <queue-name>wan.region-b.out</queue-name>
    <forwarding-address>orders.remote.in</forwarding-address>

    <user>wan-bridge</user>
    <password>REPLACE_WITH_SECRET</password>

    <retry-interval>1000</retry-interval>
    <retry-interval-multiplier>2.0</retry-interval-multiplier>
    <max-retry-interval>30000</max-retry-interval>

    <initial-connect-attempts>-1</initial-connect-attempts>
    <reconnect-attempts>-1</reconnect-attempts>

    <use-duplicate-detection>true</use-duplicate-detection>
    <confirmation-window-size>1048576</confirmation-window-size>
    <producer-window-size>1048576</producer-window-size>

    <static-connectors>
        <connector-ref>region-b-core-tls</connector-ref>
    </static-connectors>
</bridge>
~~~

Explanation of **every WAN-relevant option**:

| Setting | Effect | Key Point to Remember |
|---|---|---|
| `queue-name` | Bridge consumes from **queue on A** | Queue should be durable with no competing business consumers |
| `forwarding-address` | Target address **on B** | Must route to a real business queue |
| `user/password` | Identity authenticating bridge to broker B | Separate from admin credentials; never commit plaintext secrets |
| `retry-interval` | Initial retry wait when unreachable | Avoid `0` ms which causes reconnect storms |
| `retry-interval-multiplier` | Backs off retry interval on repeated failures | Pair with `max-retry-interval` to cap backoff |
| `max-retry-interval` | Caps retry interval growth | Does not replace alerts when WAN stays down |
| `initial-connect-attempts=-1` | Keeps retrying if B is not ready at bridge boot | Align policy with operations; A still needs disk headroom |
| `reconnect-attempts=-1` | Retries indefinitely after link loss | Does not make B HA or guarantee bandwidth |
| `use-duplicate-detection=true` | Bridge sends duplicate-detection metadata per broker support | Needs remote duplicate cache; app must still be idempotent |
| `confirmation-window-size` | Bounds/coordinates unconfirmed Core protocol bytes | Not a link bps rate limiter |
| `producer-window-size` | Regulates producer flow control while bridge pushes data | Does not turn WAN bandwidth into a fixed QoS cap |
| `static-connectors` | Broker B endpoints the bridge tries connecting to | Avoid unprotected endpoints or wrong topology |

**1 MiB is a lab starting point, not an optimal tuning for a 40 Mbit/s WAN.** Tune via benchmarks based on RTT, message size, broker credits/flow control, and memory. Do not increase windows blindly just for high RTT: larger in-flight byte budgets increase RAM usage, retransmission pressure, and failover lag.

Bridge configs can vary in extra parameters by version. Validate XML/schema and effective settings against your **running Artemis release**, and never paste these tags into Classic configs.

### 5.4. Bridge Permissions on B

On **broker B**, map user `wan-bridge` to role `wan-forwarder` via the active security backend (JAAS/properties/LDAP...). `<security-settings>` snippet:

~~~xml
<security-setting match="orders.remote.in">
    <permission type="send" roles="wan-forwarder"/>
    <permission type="consume" roles="orders-processor"/>
</security-setting>
~~~

The bridge only needs permission to forward to the target address, not broker-wide admin rights. Consumer B using `orders-processor` needs corresponding `consume` permission.

When destinations are statically provisioned, restrict service permissions to create/delete queues/addresses. If wildcard ACLs or management rules exist, verify **effective matching `security-settings`**.

### 5.5. What Happens If B Rejects Bridge Authentication?

If B denies user/permissions, the bridge retries **making zero progress**, A's WAN queue accumulates backlog, and disk pressure climbs. Continuous retries **cannot fix wrong passwords, certificates, RBAC, or protocols**.

Runbooks must check in order:

1. DNS/TCP/firewall.
2. TLS certificate/SAN/truststore.
3. Core protocol on acceptor.
4. User/password authentication.
5. `send` permission and destination routing.
6. Quota/paging/disk pressure on B.

## 6. Bandwidth and Queue Limits: Calculate Before Deploying

For flow A→B:

- \(\lambda\): arrival rate in region A, messages/second.
- \(s\): average message size **on the wire**, bytes/message (not necessarily raw JSON body length).
- \(B\): usable WAN bandwidth, bytes/second, after overhead and competing flows.
- \(\mu\): actual sustained bridge forwarding rate, messages/second.

In a simple model, to keep the WAN queue from growing unboundedly when the link is stable:

\[
\lambda < \mu.
\]

Payload bandwidth needed is approximately:

\[
R_{\text{payload}} = \lambda \times s \times 8 \quad (\text{bit/s}).
\]

**Do not confuse Mbit/s with MiB/s**, and do not measure body size alone: TLS, Core frames, durable storage, replication, duplicate-detection metadata, packet overhead, and concurrent traffic all consume real budget.

### 6.1. Example: 300 messages/s, 8 KiB/message, 40 Mbit/s Link

Assumptions:

- Arrival rate: \(\lambda = 300\) msg/s.
- Average size: \(s = 8\,192\) bytes/message.
- Total payload rate: \(300 \times 8\,192 = 2\,457\,600\) B/s, equal to **19.66 Mbit/s**.
- Link cap: **40 Mbit/s** total. Raw arithmetic gives an ideal physical ceiling of roughly **610 msg/s**, **before any overhead**.
- In benchmarks, assume sustained forwarding measures \(\mu = 450\) msg/s on a healthy link. This is an **illustrative measured assumption**, not derived directly from bridge XML.

Thus 300 msg/s ingress consumes roughly 2/3 of bridge forwarding capacity (450 msg/s), leaving headroom for bursts or draining backlog. Still, links may be shared with other services; \(\mu\) fluctuates with load, packet loss, and I/O on both brokers.

### 6.2. 20-Minute WAN Outage: Minimum Backlog Storage Needed

If the bridge forwards zero messages for **1,200 seconds** while producers continue sending 300 msg/s:

\[
N_{\text{backlog}} = 300 \times 1200 = 360\,000 \text{ messages}.
\]

Minimum raw payload growth:

\[
D_{\text{payload}} = 360\,000 \times 8192
= 2\,949\,120\,000 \text{ B}
\approx 2.75 \text{ GiB}.
\]

**This is not yet sufficient disk reservation.** Add journal record/queue-reference metadata, page files, large messages if any, broker/OS reserved space, watermarks, snapshots/backups, HA replicas, and safety margins. Capacity planning should size for **peak input rate and longer-than-expected outages**, not averages alone.

If A runs out of disk while B is unreachable, "infinite bridge retries" will not preserve availability. Implement deliberate **backpressure/quotas/fail-fast/traffic shedding** aligned with business priorities.

### 6.3. Once WAN Returns, How Long to Drain Backlog?

With \(\lambda = 300\) msg/s continuing to arrive and the bridge forwarding \(\mu = 450\) msg/s, net drain rate is:

\[
\mu - \lambda = 150 \text{ msg/s}.
\]

Ideal time to drain **360,000 messages**:

\[
T_{\text{drain}} = \frac{360\,000}{150}
= 2400 \text{ seconds} = 40 \text{ minutes}.
\]

This is the **backlog drain RTO**, distinct from broker restart RTO. If the bridge recovers only to 300 msg/s, the backlog **never drains** under continuous 300 msg/s load. And if a hot group on B processes slowly, queue B can grow **even after bridge A finishes draining**.

### 6.4. RTT and Bandwidth-Delay Product (BDP)

With 180 ms RTT and a 40 Mbit/s link:

\[
BDP = \frac{40\,000\,000 \times 0.18}{8}
= 900\,000 \text{ bytes} \approx 879 \text{ KiB}.
\]

This is the amount of data "in flight on the wire" when saturating the pipe under ideal conditions. BDP explains why an overly small confirmation/flow-control window **can** throttle throughput on high-RTT WANs.

**Do not blindly equate BDP with `confirmation-window-size` or `producer-window-size` by mechanical assignment.** Artemis windows carry specific semantics, while TCP windows, broker paging, duplicate detection, and I/O also govern throughput. Tune one variable at a time and **measure confirmed throughput**, in-flight bytes, RAM, CPU, p95/p99, and backlog under WAN packet loss.

## 7. Backpressure: Source Queue Needs Policies When Links Slow Down

On broker A, `wan.region-b.out` acts as a durable buffer for cross-region transit. When B or the bridge slows down, backlog grows. Artemis can PAGE messages per address setting so backlog does not stay entirely in RAM.

Example `<address-settings>` fragment **on A**, matching source address `orders.events`:

~~~xml
<address-setting match="orders.events">
    <address-full-policy>PAGE</address-full-policy>
    <max-size-bytes>67108864</max-size-bytes>
    <page-size-bytes>10485760</page-size-bytes>
</address-setting>
~~~

Interpretation:

- `max-size-bytes=67108864` (64 MiB) is the address memory threshold per broker policy, **not a 64 MiB total disk quota**.
- `page-size-bytes=10485760` (~10 MiB) is the target page file size, not a fixed number of messages per page.
- `PAGE` preserves backlog for later consumption, yet **disk can still fill up** during prolonged WAN outages.
- Values in this example are for observing paging in a lab; size for real workloads, journal/large-message footprints, and HA topology.

Because `orders.local` and `wan.region-b.out` share the multicast address, both queues affect address size/references. Never size WAN capacity solely from `orders.local` message counts.

### 7.1. Alert Thresholds and Recommended Policies

| Metric | What to Watch | Action When Exceeded |
|---|---|---|
| Source WAN queue depth/oldest age | Unforwarded event count, oldest delay | Alert on WAN/bridge stall and estimate drain time |
| Paging bytes/page count | Backlog spilling to disk | Monitor disk, preserve margin, check cleanup |
| Broker disk free + growth rate | Time remaining before disk full | Add capacity or throttle ingress cleanly; never delete journals |
| Bridge connected / confirmations | Actually forwarding vs. merely connected | Check ACLs, routing, and backpressure on B |
| Effective bytes/sec | Real WAN throughput | Compare against \(\lambda \times s\) and link cap |
| Retry/failure rate | Loss, TLS, auth, broker restarts | Classify transient vs. permanent errors |
| B queue depth + consumer lag | Is consumer B keeping up? | Scale consumers within invariants, not just the bridge |
| DLQ/redelivery/duplicates | Is business delivery under control? | Investigate idempotency, poison pills, transactions |

Set up **predictive disk-exhaustion alerts**: compute bytes/sec growth on the volume and headroom alongside current ingress rate to know "minutes remaining." Never treat `reconnectAttempts=-1` as a disk-full mitigation strategy.

### 7.2. Place Rate Limits in the Right Layer

`confirmation-window-size` and `producer-window-size` are not **exact 40 Mbit/s** traffic shapers. When rate limiting is needed:

- Enforce a **token bucket/rate limiter** at the producer/relay in A by msg/s or bytes/s, especially on shared WANs.
- Use network QoS/traffic shaping at egress or VPN gateways managed by networking teams, accounting for TLS/TCP overhead.
- With an existing bridge, measure/monitor throughput and coordinate ingress policies rather than assuming the bridge exposes a global WAN rate limit property.
- Prioritize critical traffic during large backlogs only when business ordering allows splitting queues.

**A hard rate cap below sustained producer speed** causes unbounded backlog growth. Combining rate limiting with stability requires either ingress throttling or business-approved discard/TTL policies.

## 8. Network Faults: Partitions, Asymmetric Failures, and Retries

Test **distinct** failure modes:

| Fault | Observable by Bridge | Business Risk |
|---|---|---|
| Complete WAN cut | Reconnect attempts, queue A grows | RPO/RTO and disk headroom |
| Only A→B blocked | TCP/TLS timeouts, reconnects | Must measure heartbeats/ACKs in both directions |
| B receives data, ACK B→A lost | A may retry message | Duplicates on B |
| RTT rises 100 ms → 600 ms | Slower confirmations, throughput drops | Drain SLO degrades; inspect windows/BDP |
| Packet loss 1–5% | TCP retransmissions, connection churn | Tail latency, backpressure |
| B overloaded / disk full | Slow ACKs, send rejections/flow control | Do not misdiagnose as a WAN outage |
| Auth/TLS certificate expired | Repeated unsuccessful reconnects | Infinite retries never renew an expired cert |
| Broker A restarts | Bridge queue recovery, reconnects | Durable local messages must survive; dedup on B |
| Broker B restarts | In-transit messages in uncertain state | Source retransmits; idempotent consumer |
| DNS/failover to another B | Connects to new endpoint | Split-destination, duplicate/ordering risks |

**Key boundary:** No timeout or reconnect policy can reliably distinguish "remote never received it" from "remote received it but the reply was lost." Designs must therefore be replay-safe.

### 8.1. Do Not Retry Every Error Identically

- Network timeout / broker restart: retry with backoff, monitor backlog.
- Authentication denied, missing `send`, certificate SAN mismatch: **fix configuration**; retrying changes nothing.
- Missing destination / misrouting: provision and verify addresses/queues.
- B disk full or paging overloaded: address capacity/backpressure; never blindly increase concurrency.
- Poison business message on B: isolate via redelivery/DLQ; **never** bounce bridge reconnects to handle app bugs.

### 8.2. Injecting WAN Faults in an Isolated Environment

If your lab provides a **dedicated network namespace/container for the bridge path** with network admin rights, Linux traffic control can inject delay/loss. **Reference only—never run on shared hosts or production interfaces**:

~~~bash
# Only inside a dedicated lab container or owned network namespace.
# eth0 must be an isolated test NIC, never a shared network.
tc qdisc replace dev eth0 root netem delay 90ms 15ms loss 1%

# Restore when experiment completes:
tc qdisc del dev eth0 root
~~~

This adds **one-way** delay on the target egress interface; to simulate ~180 ms RTT, account for topology/egress directions and measure real RTT. `netem loss 1%` can trigger heavy TCP retransmissions; do not equate it linearly to 1% message loss. Never run on production brokers, shared NICs, or unisolated Kubernetes nodes.

To simulate **total disconnect**, use reversible lab firewall/network isolation rules per a verified runbook; never apply risky rules to live hosts.

## 9. Duplicate Detection: Reduces Bridge Duplicates, Not Business Exactly-Once

Artemis bridges support `use-duplicate-detection=true`. It adds metadata so the target broker identifies duplicate forwards via its duplicate-ID cache.

Key facts:

- Duplicate detection depends on config, **target broker** behavior, and cache scope/lifecycle.
- The duplicate-ID cache is **bounded**; if old IDs are evicted or messages replay from another path, duplicates can still pass through.
- Broker-level dedup **does not** replace consumer idempotency when a DB commits before JMS ACK.
- Bridge duplicate detection does not turn **two separate application sends sharing an `eventId`** into global exactly-once across queues/brokers.

A global Artemis setting related to the duplicate-ID cache (verify against your broker version) can look like:

~~~xml
<!-- Inside B's broker.xml, at the valid location in core config. -->
<duplicate-id-cache-size>50000</duplicate-id-cache-size>
<persist-id-cache>true</persist-id-cache>
~~~

Increasing cache size reduces resend duplicates over a wider window, at the cost of memory/store, and **never replaces business unique constraints**. Size the cache from throughput and replay windows rather than assuming "50000 suffices" for every region.

### 9.1. Idempotency Boundary at Consumer B

Business table example:

~~~sql
CREATE TABLE processed_events (
    event_id VARCHAR(100) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Inside the SAME transaction as consumer business work:
INSERT INTO processed_events(event_id)
VALUES (?)
ON CONFLICT (event_id) DO NOTHING;
-- Execute side effects ONLY if INSERT actually created a row.
-- Commit DB before committing JMS ACK.
~~~

This SQL sample uses **PostgreSQL**. On insert conflict, the consumer knows the event was already handled (within the designed DB scope), skips repeating side effects, and ACKs the delivery to clear the queue.

**Note:** Use the exact same database transaction for the inbox/`processed_events` row **and** business mutations. Never commit the processed marker in a separate prior transaction, or a crash leaves side effects unexecuted while skipping future retries.

If updates on one order must remain ordered, add `aggregate_version`/optimistic locking. `JMSXGroupID` helps coordinate within **queue B**, but cannot enforce global ordering across bidirectional links or multiple bridges.

## 10. Java/Jakarta JMS: Publish on A, Consume on B with Stable `eventId`

This Java lab demonstrates that producer local commit and consumer B commit are **two separate milestones**. It does not create the Core bridge itself; `broker.xml` from sections 4–5 handles forwarding.

### 10.1. Maven

Project layout:

~~~text
cross-region-bridge-lab/
├── pom.xml
└── src/main/java/lab/CrossRegionJms.java
~~~

`pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>lab</groupId>
    <artifactId>cross-region-bridge-lab</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>artemis-jakarta-client</artifactId>
            <version>2.40.0</version>
        </dependency>
        <dependency>
            <groupId>jakarta.jms</groupId>
            <artifactId>jakarta.jms-api</artifactId>
            <version>3.1.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

### 10.2. Java Producer/Consumer

Create `src/main/java/lab/CrossRegionJms.java`:

~~~java
package lab;

import java.util.UUID;

import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class CrossRegionJms {
    private static final String SOURCE_TOPIC = "orders.events";
    private static final String DESTINATION_FQQN =
            "orders.remote.in::orders.remote.process";

    private CrossRegionJms() {}

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            throw new IllegalArgumentException(
                    "Usage: send <eventId> <orderId> | consume");
        }

        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = required("BROKER_USER");
        String pass = required("BROKER_PASSWORD");
        ConnectionFactory factory = new ActiveMQConnectionFactory(url);

        switch (args[0]) {
            case "send" -> {
                if (args.length != 3) {
                    throw new IllegalArgumentException(
                            "send <stable-eventId> <orderId>");
                }
                send(factory, user, pass, args[1], args[2]);
            }
            case "consume" -> {
                if (args.length != 1) {
                    throw new IllegalArgumentException("consume");
                }
                consume(factory, user, pass);
            }
            default -> throw new IllegalArgumentException(
                    "Unknown mode: " + args[0]);
        }
    }

    private static void send(
            ConnectionFactory factory, String user, String pass,
            String eventId, String orderId) {

        try (JMSContext context = factory.createContext(
                user, pass, JMSContext.SESSION_TRANSACTED)) {
            TextMessage event = context.createTextMessage(
                    "OrderConfirmed orderId=" + orderId);
            event.setStringProperty("eventId", eventId);
            event.setStringProperty("originRegion", "region-a");
            event.setStringProperty("orderId", orderId);
            event.setStringProperty("JMSXGroupID", orderId);

            context.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .send(context.createTopic(SOURCE_TOPIC), event);

            context.commit();
            System.out.println("A_LOCAL_COMMITTED"
                    + " eventId=" + eventId
                    + " orderId=" + orderId);
        }
    }

    private static void consume(
            ConnectionFactory factory, String user, String pass)
            throws Exception {

        try (JMSContext context = factory.createContext(
                user, pass, JMSContext.SESSION_TRANSACTED)) {

            // Artemis FQQN: consume exact queue B under address B.
            JMSConsumer consumer = context.createConsumer(
                    context.createQueue(DESTINATION_FQQN));

            System.out.println("B_CONSUMER_READY");
            while (true) {
                Message raw = consumer.receive(5000);
                if (raw == null) {
                    System.out.println("B_IDLE");
                    continue;
                }

                try {
                    TextMessage event = (TextMessage) raw;
                    String eventId =
                            event.getStringProperty("eventId");
                    String orderId =
                            event.getStringProperty("orderId");
                    int deliveryCount = raw.propertyExists(
                            "JMSXDeliveryCount")
                            ? raw.getIntProperty("JMSXDeliveryCount") : 0;

                    System.out.println("B_RECEIVED"
                            + " eventId=" + eventId
                            + " orderId=" + orderId
                            + " deliveryCount=" + deliveryCount);

                    // Lab: simulate side effect; NO real DB here.
                    // Production:
                    // 1) Begin DB transaction.
                    // 2) INSERT eventId into processed_events (unique).
                    // 3) Run business update ONLY if INSERT succeeded.
                    // 4) Commit DB transaction.
                    // 5) Only then commit JMS ACK.
                    context.commit();
                    System.out.println("B_JMS_ACKED"
                            + " eventId=" + eventId);
                } catch (Exception failure) {
                    context.rollback();
                    throw failure;
                }
            }
        }
    }

    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing environment variable " + name);
        }
        return value;
    }
}
~~~

**Exact program limitations:**

- `A_LOCAL_COMMITTED` reflects the transaction **on A** only. Do not conclude the message reached B.
- The producer uses a **JMS Topic** on MULTICAST address `orders.events` to enqueue references into both queues on A.
- The consumer uses Artemis FQQN `orders.remote.in::orders.remote.process` to read B's specific queue. FQQN is Artemis syntax; never assume it works with Classic JMS clients.
- `eventId` is supplied by the caller: **it must remain stable across retries**. Never generate a new UUID for the same business action on send-timeout retry; generate UUID **once when creating the durable event**.
- `JMSXGroupID` helps coordinate messages for the same order in queue B when supported by provider/grouping config, yet bridges and multiple producers do not guarantee global ordering.
- The example has **no database**: `B_JMS_ACKED` does not prove a business side effect. For real idempotency, implement DB transaction + unique `eventId` per section 9.
- When a consumer rolls back or drops connections, messages can redeliver. Do not rely on `JMSXDeliveryCount` as sole proof of prior processing.

### 10.3. Phased Execution Commands

Assume brokers A/B are running, the Core bridge connects, and users hold proper permissions. In PowerShell:

~~~powershell
mvn -q -DskipTests package

# Terminal A: connect to local broker A.
$env:BROKER_URL = "tcp://127.0.0.1:61616"
$env:BROKER_USER = "orders-publisher"
$env:BROKER_PASSWORD = "LAB_ONLY_PUBLISHER_PASSWORD"
mvn -q exec:java "-Dexec.mainClass=lab.CrossRegionJms" "-Dexec.args=send evt-1001 order-42"

# Terminal B: local broker B via lab's dedicated mapped port/host.
$env:BROKER_URL = "tcp://127.0.0.1:61626"
$env:BROKER_USER = "orders-processor"
$env:BROKER_PASSWORD = "LAB_ONLY_PROCESSOR_PASSWORD"
mvn -q exec:java "-Dexec.mainClass=lab.CrossRegionJms" "-Dexec.args=consume"
~~~

Port **61626** is just an example port mapping for broker B in the lab; map accordingly. Never put real credentials in docs/Git. In production with TLS, application URLs must use TLS/truststores per deployment policy; never copy local plain TCP into production.

**Expected observations:**

~~~text
Terminal A:
  A_LOCAL_COMMITTED eventId=evt-1001 orderId=order-42

Terminal B, if WAN/bridge/B can receive:
  B_RECEIVED eventId=evt-1001 orderId=order-42 deliveryCount=1
  B_JMS_ACKED eventId=evt-1001
~~~

Do not require both logs to appear close together under WAN latency or partitions. Measure **end-to-end latency** from producer event `createdAt` to B's business commit using synchronized clocks and proper trace correlation.

## 11. Ordering, Multiple Forwarding Paths, and Failover Design

### 11.1. Two Brokers Do Not Automatically Yield System-Wide Order

A single A→B bridge on one queue can preserve forward order under normal conditions, yet **total order must never be promised** when:

- Multiple independent producers send messages for one aggregate.
- A second bridge/DR path also forwards to B.
- DLQ replay/backfill injects messages outside the live path.
- B processes multiple queues/groups concurrently.
- WAN reconnects and messages redeliver.

For per-order sequencing, carry an `aggregateVersion` from an authoritative source and validate versions at the consumer. `JMSXGroupID` provides queue **affinity**, not a tool to reorder out-of-sequence messages.

### 11.2. Active-Active Across Two Regions Is a Different Problem

If both A and B accept writes for the **same** account/order, a bidirectional bridge does not resolve conflicts:

~~~text
A accepts order-42 version=7
B accepts order-42 version=7 concurrently
A -> B and B -> A
=> Conflict, duplicates, or loops without coordination
~~~

Choose one verified policy:

- **Single-writer per aggregate/region ownership**, with fencing on handoff.
- **Explicit conflict resolution** via versions/vector clocks/commutative operations if domain allows.
- **Eventual consistency** with business reconciliation and auditing.
- Appropriate database/consensus mechanisms when linearizable writes are required; never claim a JMS bridge provides consensus.

Never call two independent brokers joined by bidirectional bridges an HA cluster. Losing one region does not automatically shift write authority to the other with zero RPO.

### 11.3. HA on B Does Not Mean Region-Wide Failover

`static-connectors` can point to multiple endpoints of cluster B per valid topology, yet a bridge can only forward into a **destination with matching state/identity and HA**. Never arbitrarily list two **independent** brokers sharing a queue name as though they were one logical queue; data can split, reorder, or go unconsumed from one side.

Verify whether B uses active/backup replication, cluster routing, shared store, or standalone storage. Test restarts and failovers with persistent messages before asserting recovery.

## 12. Classic Network of Brokers: Similar Goal, Different Semantics

ActiveMQ Classic uses **Network of Brokers** with network connectors to forward messages per **remote demand/subscriptions** and policies. It is **not 1:1 equivalent** to an Artemis Core bridge consuming a fixed queue.

Sample XML for a **Classic lab**, inside `<networkConnectors>` of `activemq.xml`:

~~~xml
<networkConnector
    name="classic-a-to-b"
    uri="static:(tcp://classic-b:61616)"
    duplex="false"
    networkTTL="1"
    conduitSubscriptions="true"/>
~~~

**Plaintext example for an isolated lab only**; production requires SSL transport/certs/credentials per **Classic client/connector** rules—never copy Artemis Netty `sslEnabled` parameters into Classic.

| Aspect | Artemis Core Bridge | Classic Network of Brokers |
|---|---|---|
| Sending source | Specific queue consumed by the bridge | Network connector typically driven by remote **demand** |
| Target | `forwarding-address` on remote broker | Destinations per network demand/subscriptions/policies |
| Internal protocol | Artemis Core | Classic OpenWire in typical topologies |
| Duplicates/loops | Bridge duplicate detection, unidirectional design | Requires `networkTTL`, `conduitSubscriptions`, duplex/loop policies |
| Backlog | Bridge's source queue holds messages awaiting forward | Depends on demand forwarding, persistence, and broker policies |
| Configuration | `broker.xml` + `<bridges>` | `activemq.xml` + `<networkConnectors>` |

**Critical trap:** A Classic network connector **does not automatically copy every message to every broker**. It watches demand and forwards per policy; if mandatory replication/audit feeds are needed, verify demand, durable subscriptions, static includes, and link directions for your exact Classic version.

In Classic, `networkTTL`, `duplex`, and `conduitSubscriptions` govern network behavior; never use Artemis bridge XML to fix Classic routing bugs.

## 13. Mandatory SLOs and Fault-Testing Matrix

### 13.1. SLOs to Lock Down

| SLO | Formula / Meaning | Example Decision |
|---|---|---|
| A publish latency | Producer send/commit time on broker A | Independent of WAN RTT on the async path |
| Forwarding lag | Time until A's event is accepted by B | p95/p99 under normal WAN conditions |
| Consumer business lag B | Event `createdAt` → B business commit | Includes B backlog and downstream |
| WAN queue oldest age | Longest waiting unforwarded message on A | Early alert before SLA breach |
| Backlog drain RTO | Backlog / (effective forward rate − new arrival rate) | Requires excess forwarding headroom |
| Cross-region RPO | Events committed on A not yet at B if A is lost permanently | Async RPO > 0 without another protection layer |
| Duplicate tolerance | Side effect never runs twice on resend/redelivery | Unique `eventId` + transaction guard |
| Disk headroom | Free bytes / growth rate during partition | Survives target outage + safety margin |

### 13.2. Fault-Injection Matrix

| Test | How to Execute in Lab | PASS When |
|---|---|---|
| High WAN RTT | Inject delay in test namespace | Throughput/lag measured, correctness preserved |
| Low bandwidth | Shape lab bridge link | Backlog grows per model; no surprise disk exhaustion |
| 20-min WAN cut | Isolate A→B path | Producer A still commits locally within capacity; WAN queue A retains messages |
| WAN recovers | Restore route, observe drain | WAN queue drains; remote receives all IDs with zero duplicate side effects |
| Lost bridge ACK | Inject loss/asymmetric fault | Bridge retries; duplicate detection/app idempotency protect |
| B restart | Stop/restart B in lab | B recovers persisted data; A reconnects and resumes |
| A restart | Stop/restart A with WAN backlog | Durable queue and bridge resume forwarding after recovery |
| Bad B certificate | Invalid cert SAN/CA in lab | TLS rejects; **never** falls back to plaintext/`trustAll` |
| Bridge user lacks `send` | Revoke role on B in lab | Authz denied; A queue grows with alert |
| B queue/process slow | Pause consumer B | Queue B grows; bridge destination pressure observed |
| B disk near full | Simulate quota/disk cap in lab | Flow-control triggers and alerts; messages never deleted to "fix" |
| Active-active duplicate | Deliberately replay same `eventId` | DB unique constraint blocks double side effect |

**Across every test**, record `eventId`, region, UTC timestamps, message counts, bytes, bridge connection status, queue depth/delivering, paging, free disk, DLQ, and application commits. Never check only "TCP connected."

### 13.3. Operating During Large Backlogs

When WAN recovers after a partition, avoid dumping the entire backlog onto B unrestrictedly and overwhelming downstream databases or APIs. Options:

- Throttle producers at A if SLA allows.
- Tune consumer B concurrency to match **downstream capacity**, not unboundedly.
- Temporarily expand bandwidth/headroom to drain if permitted without starving other services.
- Separate priorities into **distinct queues/topics** only when business ordering permits.
- Monitor message age and retries/DLQ; distinguish poison pills from network delivery failures.

If backlog contains business-expired messages, apply an approved expiry/reconciliation policy. **Never purge the WAN queue or delete page/journal files** to catch up faster unless event loss has been explicitly approved.

## 14. Diagnostic Runbook: Producer A Succeeds, Yet B Sees No Messages

Walk step by step without changing the wrong layer:

1. **A local commit:** verify producer A uses `orders.events`, MULTICAST routing, and persistent delivery; is there an entry in `wan.region-b.out`?
2. **WAN queue A:** check queue depth/oldest age/delivering count; did a competing consumer accidentally drain the source queue?
3. **Core bridge:** is the bridge deployed and connected? Check `queue-name`, `forwarding-address`, retry/reconnect, broker logs, and whether confirmations increase.
4. **WAN transport:** check DNS, firewalls, ports, TLS handshake, SAN/truststore, packet loss, RTT, and bandwidth shaping.
5. **Remote auth:** does B accept the bridge user, and is `send` role active on `orders.remote.in`?
6. **B routing:** do ANYCAST address `orders.remote.in` and queue `orders.remote.process` exist; are messages entering?
7. **B consumer:** is it consuming the exact FQQN? Check queue count, delivering, DLQ, scheduled messages, and idempotency/version guards.
8. **Storage pressure:** check A/B paging, journal, free disk, and flow control; shorter bridge retries cannot fix B disk full.
9. **Correlate `eventId`:** trace the event across source, WAN queue, destination, app logs, and DB `processed_events`; never guess from current queue depth alone.
10. **Classify RPO/RTO:** if A died permanently, where are unreplicated events? When WAN returns, is drain headroom adequate?

**Isolate by symptom:** If `wan.region-b.out` has no messages, inspect producer/routing on A; if WAN queue has backlog while B gets nothing, inspect bridge/WAN/B auth; if queue B has messages yet app hasn't processed them, inspect consumer/downstream/DLQ. Each failure calls for completely different actions.

## 15. Design Mistakes to Avoid

### 15.1. "Two Brokers Means RPO 0"

Two independent brokers joined by an **asynchronous** bridge do not guarantee every event committed on A reached B if A is permanently lost. Achieving `RPO 0` requires a synchronous/consensus mechanism with explicit latency/availability trade-offs; never label a bridge exactly-once.

### 15.2. "Infinite Reconnect Means Infinite WAN Outage Tolerance"

False. Backlog and disk on A are finite. `reconnect-attempts=-1` only keeps the client retrying; you still need capacity alerts, backpressure, and actions when storage approaches full.

### 15.3. "1 MiB Bridge Window Caps the Link at 1 MiB/s"

False. The window is a flow-control/in-flight confirmation budget, not a bandwidth limiter. Measure bytes/sec and enforce QoS/rate limiting at the proper layer.

### 15.4. "Duplicate Detection = Business Exactly-Once"

False. Caches are scoped and bounded, and crashes between DB commit and JMS ACK still trigger redelivery. Use unique `eventId` and consumer transactions.

### 15.5. "With `JMSXGroupID`, Both Regions A/B Process in One Global Order"

No. Grouping scopes to queue/consumer ownership; multiple producers, bridges, and replays can change business order. Use `aggregateVersion` and authoritative source sequencing.

### 15.6. "Bidirectional Bridges on One Address Sync Everything Automatically"

Can cause echo loops, duplicates, and active-active conflicts. Require clear data direction, origin/hop guards, or ownership—never arbitrary symmetric configs.

### 15.7. "Testing Only by Killing a Broker"

Insufficient. Test high RTT, packet loss, asymmetric ACK loss, B backpressure, TLS/ACL failures, queue recovery, and **near-full disks** in isolated environments.

## 16. Self-Check Questions

**1. Producer A commits successfully, then WAN breaks so B never gets the event. Did A fail?**  
Not necessarily. With an async bridge, A committed **locally**; the event still awaits forwarding from the WAN queue. Review the RPO contract and source backlog/durability.

**2. B persisted a message, yet A missed confirmation. What fault occurred?**  
The bridge may re-forward. Broker B's duplicate detection suppresses duplicates within its cache window; consumers must still be idempotent.

**3. Why might a 40 Mbit/s link still fail to transfer 610 8-KiB messages per second?**  
610 is the **ideal payload ceiling**; Core/TLS/TCP overhead, packet loss, persistence, flow control, and competing traffic lower effective throughput.

**4. WAN drops for 20 minutes at 300 msg/s, 8 KiB/message. What minimum payload storage does A need?**  
360,000 messages, roughly **2.75 GiB payload**; in practice reserve extra for journal/page metadata, HA, disk watermarks, and peak bursts.

**5. WAN recovers; bridge forwards 450 msg/s while producer continues at 300 msg/s. How long to drain 360,000 messages?**  
Roughly **40 minutes** under steady rates, excluding variance and downstream queue effects.

**6. When choose Artemis federation over a Core bridge?**  
When you need policy/demand-based queue/address federation supported by your version/topology; Core bridges suit forwarding from **a fixed source queue**. Both require failure/duplicate testing.

**7. Can the exact same bridge config be used with ActiveMQ Classic?**  
No. Classic uses Network of Brokers/`networkConnector` (typically OpenWire) with demand/`networkTTL`/conduit policies; Artemis Core bridge uses `queue-name`/`forwarding-address` and Core connectors.

**8. B sees the message in its queue while the business handler has not committed yet. Is the bridge done?**  
The bridge may have completed **forwarding**. Business commit/ACK is an independent milestone requiring consumer monitoring and idempotency.

## 17. Cross-Region Deployment Checklist

- [ ] Defined SLA/SLO: source availability, cross-region RPO, drain RTO, processing lag, duplicate tolerance.
- [ ] Region-isolated topology, **unidirectional A→B** with dedicated source queue or loop-free bidirectional design.
- [ ] Publisher routes via MULTICAST to create local and WAN copies; no competing consumers on the WAN queue.
- [ ] Bridge uses right `queue-name`, `forwarding-address`, CORE connector/acceptor, and a user with `send` on B.
- [ ] TLS at both ends uses valid CA/SAN/hostname; no secrets committed to Git; network policy restricts WAN ports.
- [ ] Reconnect/backoff avoids storms; auth/TLS errors separated from network outages.
- [ ] Broker duplicate detection enabled alongside **unique `eventId` + idempotent DB** at consumers.
- [ ] `aggregateVersion` enforced if ordering is required; group IDs not treated as global locks.
- [ ] Calculated \(\lambda \times s\), bandwidth budget, RTT/BDP, outage backlog, and drain time with headroom.
- [ ] Disk margins and alerts for paging/journal/backlog age during WAN outages; not relying on infinite retries.
- [ ] Proper ingress/egress QoS limits; confirmation windows not mistaken for bandwidth caps.
- [ ] Tested full partitions, asymmetric loss, delay, throttling, B disk pressure, and broker restarts.
- [ ] Tested destination routing and security deny cases.
- [ ] Metrics on **both A and B**, correlated by `eventId`, UTC logs, DLQ/redelivery, and business commits.
- [ ] Distinguished Artemis Core bridge, Artemis federation, clusters, and Classic Network of Brokers.
- [ ] Never purge/delete queues or remove journal/page files to resolve WAN incidents.

## 18. Conclusion

**Reliable cross-region connections start with clear responsibility boundaries:** broker A commits locally, the WAN queue retains events during outages, the bridge forwards asynchronously to broker B, and consumer B completes business work independently. High RTT lets confirmation/flow-control round-trips cap throughput; packet loss and lost ACKs produce uncertain send outcomes; bandwidth limits require pre-sizing backlog disk and drain times.

**Artemis Core bridges** fit fixed-source-queue forwarding with retries, duplicate detection, and TLS; **Classic Network of Brokers** uses different demand-forwarding mechanics. Neither provides automatic end-to-end exactly-once, global ordering, or cross-region RPO 0. Sound designs combine **durable queues, bandwidth headroom, backpressure, TLS/ACLs, idempotent consumers, versioning, dual-region observability, and fault injection** so links remain safe even across imperfect networks.
