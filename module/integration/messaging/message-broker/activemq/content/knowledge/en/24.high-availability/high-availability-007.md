# Classic Failover Transport and Artemis Client Reconnect Configuration

> **Chapter:** High Availability  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — exploring Apache ActiveMQ Classic and Artemis in asynchronous communication with queues, topics, routing, and JMS; practicing Java producers/consumers, acknowledgments, transactions, redelivery, DLQs, security, and reliable broker operations.  
> **Lesson Focus:** How **JMS clients recover connectivity** when a broker or network path fails: **ActiveMQ Classic OpenWire client's** `failover:(...)` versus **Artemis native Core/JMS client's** `reconnectAttempts`/`ha`/`confirmationWindowSize`. Distinguishes *reconnect*, *session reattach*, *HA failover*, *failback*, and **indeterminate transaction outcomes**; provides URI configs, Java examples, and repeatable failure tests.

## 1. First Separate Connection Recovery from Data Recovery

A producer opens a JMS connection to broker A, sends a `CreateShipment` command, and then A stops. Once the client connects to broker B, there are **at least three independent questions**:

1. **Connectivity:** Did the client detect the error and establish a new TCP/JMS connection?
2. **Broker state:** Does broker B hold the **messages, queues, durable subscriptions, and journal** that A had?
3. **Business effect:** Was the command committed/acked or not; is there a risk of sending or processing it twice?

Putting a list of broker URIs in the client **only solves finding an endpoint**; it does not replicate persistent stores between two independent brokers.

```mermaid
flowchart LR
    C["JMS client<br/>producer/consumer"] --> F["Reconnect / failover mechanism<br/>in transport or Core client"]
    F --> A["Broker A<br/>TCP endpoint"]
    F -. "when A fails" .-> B["Broker B<br/>TCP endpoint"]
    A --- H["HA storage / replication<br/>must be designed separately"]
    B --- H
    A -. "Shares state only when<br/>HA policy genuinely guarantees it" .-> B
```

Two contrasting situations:

- **A and B form a genuine HA pair**, such as shared store or fully synchronized replication: switching connections to broker B lets work continue on protected durable data.
- **A and B are two independent standalone brokers**: the client can connect to B, yet `lab.ha.orders` on B has none of A's messages. TCP success **is not** data HA success.

### 1.1. Four Operations Commonly Lumped Together as "Failover"

| Term | What Actually Happens | What Must Not Be Assumed |
|---|---|---|
| **Reconnect to same broker** | Client loses socket and reconnects to **that same server** | Old sessions still exist after a broker restart |
| **Session reattach** | Artemis Core client reattaches to a **still-living server-side session** and reconciles unconfirmed commands | Can reattach after server loses all in-memory sessions |
| **Failover to backup** | Client switches endpoint to a backup permitted by HA policy to become active | Two IPs alone suffice to maintain journal/acks |
| **Failback** | When primary recovers, workload can move back per broker/client policy | Happens automatically or without a second interruption |

**Naming note:** ActiveMQ Classic uses the specific name **Failover Transport** for the transport wrapper around multiple socket endpoints. Artemis uses reconnect/failover mechanisms in its **Core client/`ServerLocator`** and HA topology. Same word "failover", yet **not the same URI grammar or implementation**.

## 2. ActiveMQ Classic: `failover:(...)` Is a Client Transport Layer

### 2.1. Standard Syntax and URI Selection

The Classic JMS client `org.apache.activemq.ActiveMQConnectionFactory` accepts a composite URI:

```text
failover:(tcp://classic-a:61616,tcp://classic-b:61616)?option=value&option2=value
```

Example **deliberate HA primary/standby**:

```text
failover:(tcp://classic-a:61616,tcp://classic-b:61616)?randomize=false&initialReconnectDelay=500&maxReconnectDelay=10000&useExponentialBackOff=true&startupMaxReconnectAttempts=10&maxReconnectAttempts=-1&timeout=5000
```

Meaning:

- Both `tcp://...` entries are **Classic OpenWire endpoints**, not default Artemis Core addresses.
- `randomize=false` makes the client **try declared URIs in order**, commonly primary then standby. `randomize=true` is the default, trying endpoints randomly.
- `initialReconnectDelay=500` (ms) sets the wait before the first reconnect; `useExponentialBackOff=true` increases delays progressively, capped at `maxReconnectDelay=10000` (ms).
- `startupMaxReconnectAttempts=10` bounds retries during the **phase when no connection has ever succeeded yet**.
- `maxReconnectAttempts=-1` means **retry infinitely after disconnect** for Classic 5.6+; consider shutdown/readiness and business-layer time limits.
- `timeout=5000` fails a **blocking send call** after waiting that long; it does **not** mean the transport stops trying to reconnect after 5 seconds.

**Especially easy to get wrong:** Since **ActiveMQ Classic 5.6+**, `maxReconnectAttempts=-1` means infinite, whereas `0` means **no reconnect**. Legacy docs prior to 5.6 used `0` for infinite. Never copy URIs from very old blog posts without checking your version. `startupMaxReconnectAttempts=-1` also denotes unlimited.

### 2.2. Visualizing the Failover Transport Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Connecting: createConnection()
    Connecting --> ConnectedA: connect to A succeeds
    Connecting --> StartupRetry: no endpoint reachable yet
    StartupRetry --> Connecting: retry per startup policy
    StartupRetry --> Failed: startup limit exceeded
    ConnectedA --> Interrupted: socket error / timeout detected
    Interrupted --> Reconnecting: retry delay / endpoint selection
    Reconnecting --> ConnectedB: connect to B succeeds
    Reconnecting --> ConnectedA: reconnect to A
    Reconnecting --> Failed: reconnect limit exceeded
    ConnectedB --> Interrupted: connection lost again
    Failed --> [*]
```

A **transport resumed** event only confirms the connection path recovered. JMS Sessions/transactions and application side effects must be checked **separately**; un-ACKed messages may be redelivered.

### 2.3. Failover Transport Parameters You Must Know

| Option | Modern Classic Default | When to Adjust | Risk |
|---|---|---|---|
| `randomize` | `true` | `false` when prioritizing first URI | Does not create HA data replication |
| `initialReconnectDelay` | `10` ms | Reduce bursty reconnects | Too short creates reconnect storms |
| `useExponentialBackOff` | `true` | Space out subsequent retries | Recovery time can lengthen |
| `reconnectDelayExponent` | `2.0` | Adjust backoff slope | Too large slows recovery |
| `maxReconnectDelay` | `30000` ms | Cap interval between retries | Too large increases RTO |
| `startupMaxReconnectAttempts` | `-1` | Fail-fast if app has never connected | Capping can fail startup while broker is still booting |
| `maxReconnectAttempts` | `-1` since 5.6+ | Stop infinite retries after N attempts | Once exhausted, app must create a new Connection itself |
| `timeout` | `-1` (no send timeout) | Prevent sender blocking forever on broker loss | **Does not stop reconnect**; send outcome may be unknown |
| `backup` | `false` | Pre-open **one standby transport connection** to switch faster | Consumes sockets/resources; does not back up messages |
| `trackMessages` | `false` | Cache in-flight commands/messages per provider behavior | Uses RAM; does not create exactly-once |
| `maxCacheSize` | `131072` bytes | Cap cache when tracking enabled | Not a queue or journal limit |
| `updateURIsSupported` | `true` | Broker can push updated endpoint list | Evaluate trust/ACLs and routing to advertised hosts |
| `updateURIsURL` | None | Read updated URI list from managed source | Read permissions, consistency, and security of URL/file |
| `warnAfterReconnectAttempts` | `10` | Tune warning threshold for prolonged reconnects | Warning log does not mean failover completed |

Defaults are from **Classic Failover Transport Reference**. Always check your actual client/version, especially when wrapped by Spring JMS `ConnectionFactory` or other libraries.

### 2.4. `timeout` Bounds a Single Call's Wait, Not the Entire Outage

When a broker is unavailable, a synchronous `MessageProducer.send()` can **block waiting for reconnection**. With:

```text
failover:(tcp://classic-a:61616)?timeout=3000&maxReconnectAttempts=-1
```

The client can:

1. Lose connectivity.
2. Continue the infinite reconnect loop.
3. Have the current `send()` **fail with an error** after ~3 seconds of waiting.
4. Keep the transport **still attempting to reconnect** afterward; the connection can become usable again when the broker returns.

**Never** interpret the timeout error as "the broker definitely did not receive the message". If the drop happened right around send/commit, the response may have been lost. For critical work, use an idempotency key and committed state rather than blindly creating a new business command.

```text
t0       send(M1) ─────────────────────────► broker A?
t1       socket lost / no response
t1+3s    send() throws timeout
t1+5s    transport reconnect succeeds

From the timeout you CANNOT conclude:
  that M1 never reached the broker,
  that M1 was persisted,
  or that a consumer processed M1.
```

### 2.5. `backup=true` Differs from an HA Backup Broker

Configuring:

```text
failover:(tcp://classic-a:61616,tcp://classic-b:61616)?backup=true
```

tells the Classic client to maintain **an extra standby transport connection** so if A fails it switches quickly to another URI. It does **not**:

- Copy A's KahaDB/JDBC journal to B.
- Replicate messages or transaction state.
- Guarantee B is a synced replica of A.
- Protect against split-brain if broker HA policy is misconfigured.

Enable only when socket resources and broker characteristics justify it, then measure RTO benefit against cost. If B is a **passive broker** whose connector is not open yet, a standby socket cannot be established until B activates.

### 2.6. Brokers Can Advertise New Endpoints

Failover Transport has `updateURIsSupported=true` by default, and Classic brokers can enable topology announcements via attributes on `<transportConnector>` in `conf/activemq.xml`:

```xml
<transportConnector
    name="openwire"
    uri="tcp://0.0.0.0:61616"
    updateClusterClients="true"
    rebalanceClusterClients="false"/>
```

This is only a **fragment** inside the existing `<transportConnectors>`. Never add a duplicate connector on the same port; enable only if topology and trust boundaries permit. Advertised URIs must be **client-reachable addresses** (valid DNS/NAT/firewall), not container-internal hostnames.

**`rebalanceClusterClients`** actively redistributes clients when topology changes, distinct from failover on server failure. This lesson uses those attributes solely to explain endpoint updates, without equating a multi-broker network with an HA pair.

### 2.7. In-Flight Transactions: Transport Replay Is Not Exactly-Once

Classic Failover Transport tracks transactions and can replay associated commands after reconnect. However, when **consumer acknowledgments exist inside a transaction**, redelivery order may not be preserved sufficiently to commit. Per Classic docs, those cases can throw `javax.jms.TransactionRolledBackException`, which the app must handle/retry safely.

Specifically, if **`Session.commit()` is in flight when the network drops**:

```text
Client                          Broker A
  |--- commit(TX-9) --------------->|
  |                                | (may have already committed)
  X socket lost                    |
  |<--- no reply received ----------X
  |
  +-- Failover Transport reconnects → Broker B
  |
  +-- app DOES NOT KNOW for sure if TX-9 finalized
```

Never write `catch (JMSException e) { resendWithNewBusinessId(); }`. Distinguish **provider-reported rolled-back transactions** from **uncertain commit outcomes**, using a durable business key and state reconciliation.

## 3. Classic: A Correct Failover URI Does Not Build an HA Cluster

### 3.1. Two Standalone Brokers Can Cause "Lost Messages After Failover"

```text
Classic A: KahaDB-A / orders queue holds M1
Classic B: KahaDB-B / orders queue is empty

Client:
  failover:(tcp://A:61616,tcp://B:61616)?randomize=false

A dies → client connects to B successfully
B still DOES NOT have M1 from A
```

For HA where data survives a switchover, you need a corresponding **broker-side HA architecture**:

- ActiveMQ Classic offers primary/standby architectures based on **shared-store/master-slave** or specific HA mechanisms per version/deployment.
- With shared KahaDB, brokers must see the **exact same persistent data directory** and a reliable **exclusive lock** mechanism. Normally only the lock-holding broker opens its client connector.
- **Network of Brokers** handles inter-broker message routing/distribution—it **does not mean** a shared journal, nor replace a durable HA pair.
- Durability also depends on `DeliveryMode.PERSISTENT`, transaction commits, store sync, and storage backup/restore.

An architectural KahaDB fragment, **not a complete HA configuration**:

```xml
<persistenceAdapter>
  <kahaDB directory="/shared/activemq-data/kahadb"/>
</persistenceAdapter>
```

If multiple brokers point to the same path on a shared filesystem, true exclusive locking and **fencing/split-brain** management must exist. Never mount different local directories with the same string path and treat it as a shared store. Never let two brokers write to an unprotected KahaDB simultaneously.

### 3.2. When Should You Use a Single URL in the Lab?

To test **reconnecting after restarting the same broker**, there is no need to fake two nodes:

```text
failover:(tcp://127.0.0.1:61616)?initialReconnectDelay=500&maxReconnectDelay=5000&maxReconnectAttempts=-1&timeout=3000
```

Stop the broker, keep its persistent volume intact, and restart that same broker. This test proves the client can **recover its connection**, and persistent messages recover **if the store is valid**. It does **not** prove A→B failover or backup takeover timing.

## 4. Artemis Native Client: Do Not Use Classic's `failover:(...)` URI

### 4.1. Three Distinct Behaviors of the Artemis Core Client

The Artemis native JMS client uses the **Core protocol**. Artemis 2.57.0 documentation distinguishes:

1. **Reconnect to same server:** on brief network drops while the server/session stays alive, the client can reconnect.
2. **Session reattach:** if the **client has a command confirmation buffer** and the server-side session still exists, commands around the disconnect can be reconciled.
3. **Session recreation after broker restart/HA switch:** the old server-side session is gone, so the client recreates sessions/consumers on the active node; **in-flight state is not guaranteed to match pre-failure state**.

A native Artemis URL for **reconnecting to the same server**:

```text
tcp://127.0.0.1:61616?reconnectAttempts=-1&initialConnectAttempts=10&retryInterval=1000&retryIntervalMultiplier=2.0&maxRetryInterval=10000&confirmationWindowSize=1048576
```

These options belong on the **Artemis `ConnectionFactory`** URL. Never pass this URL to Classic `javax.jms`'s `ActiveMQConnectionFactory` expecting identical behavior.

### 4.2. Native Artemis Parameters

| Parameter | Artemis 2.57.0 Doc Default | Practical Meaning |
|---|---|---|
| `reconnectAttempts` | `0` | **Reconnect** retry count after failure. `-1` is infinite; **0 disables automatic reconnect by default** |
| `initialConnectAttempts` | `0` | Initial connection attempts before topology is learned; `0` tries once initially |
| `retryInterval` | `2000` ms | Base delay between attempts |
| `retryIntervalMultiplier` | `1.0` | Delay backoff multiplier |
| `maxRetryInterval` | `2000` ms | Caps delay growth |
| `ha` | `false` | Enables failing over to **backup nodes** advertised in HA topology |
| `failoverAttempts` | `0` | Limit on trying **other active nodes** after current reconnect fails; `-1` infinite |
| `confirmationWindowSize` | `-1` bytes | **-1 disables command buffer and reattach**; >0 enables reattach attempts if server session remains |
| `connectionTTL` | Usually `60000` ms for Netty/TCP | How long server keeps connection/session alive with no traffic |
| `clientFailureCheckPeriod` | Usually `30000` ms for Netty/TCP | Ping/check period to detect dead connections |

**Do not carry Classic defaults over to Artemis.** For example, Classic 5.19 defaults `maxReconnectAttempts=-1` (infinite retries), whereas Artemis defaults `reconnectAttempts=0` (**no automatic reconnect** unless configured).

### 4.3. Why Does `initialConnectAttempts` Need Its Own Policy?

Before a native client connects the first time, it **has not yet received HA topology** from the broker. If the app boots right as the primary died, it cannot rely on backup info it has never learned.

- `initialConnectAttempts=0`: default, tries initial connection once and errors out on failure.
- `initialConnectAttempts=10`: waits for broker startup within a bounded budget.
- `initialConnectAttempts=-1`: retries initial connect forever; can hang startup indefinitely on wrong hosts, credentials, or networks.
- Once connected, `reconnectAttempts`/`ha`/`failoverAttempts` govern subsequent recovery.

**Never use infinite initial retries to hide bad broker config, bad DNS, or missing permissions.** Combine with readiness probes, logs, and explicit deadline alerts.

### 4.4. `confirmationWindowSize` Is a Reattach Buffer, Not Durable Message Storage

Artemis Core client has a command confirmation mechanism:

```text
Client                           Artemis server
  |--- command C1 -------------------->|
  |--- command C2 -------------------->|
  |<-- server confirms up to C1 -------|
  |--- command C3 -------------------->|
  X network drop                     [server-side session alive?]
  |
  +-- client reconnects to same server
      while session is still alive
      |
      +-- server states last command received
      +-- client uses local confirmation buffer
          to replay what is needed
      → reattach can succeed
```

`confirmationWindowSize=1048576` keeps **up to ~1 MiB of command-confirmation buffer** in client memory. It is not queue message capacity, not journal durability, and **not** a producer payload limit.

- `confirmationWindowSize=-1`: **disables session reattach** per docs, forcing reconnect/recreation.
- Positive value: allows reattach **if the server session still exists** and has not closed due to `connectionTTL` or restart.
- If the broker process dies/restarts or fails over to backup, the old server session is gone: **full reattach cannot be promised**; the native client can recreate sessions/consumers.
- Changing window size carries RAM and confirmation traffic costs; never raise it arbitrarily chasing "exactly-once".

### 4.5. `connectionTTL` and Failure Check Are Two Sides of Failure Detection

For a native Netty client:

```text
tcp://artemis-a:61616?clientFailureCheckPeriod=15000&connectionTTL=60000&reconnectAttempts=-1
```

When a connection is idle, the client sends periodic pings; the server uses `connectionTTL` to clean up server-side sessions/connections if nothing arrives past the limit. The client also uses these signals to detect dead connections and trigger reconnect.

**Never set `connectionTTL=5000` with `clientFailureCheckPeriod=30000`** expecting stable session reattach: the server may tear down state sooner than the ping/check cadence. Overly aggressive tuning easily triggers false positives on JVM GC pauses, network jitter, or host saturation.

Metrics to capture include **detection time** + **endpoint selection and reconnect time** + **recovery time**; shrinking `retryInterval` alone does not shorten every component of RTO.

## 5. Artemis HA Pair: `ha=true` Must Pair with Real Broker Topology

### 5.1. URI for a Primary/Backup Pair

With true Artemis HA (shared store or replication where the backup can genuinely activate), a native client can be configured as:

```text
tcp://artemis-primary:61616?ha=true&reconnectAttempts=-1&initialConnectAttempts=10&retryInterval=1000&retryIntervalMultiplier=2.0&maxRetryInterval=10000
```

Once connected initially, the client receives **topology updates** containing the backup's connector. When the primary fails, the client can try the learned backup. For this to work:

1. Primary/backup brokers must have **`ha-policy` properly configured and synchronized**.
2. Broker cluster/topology must advertise a connector **actually reachable by the client**.
3. `ha=true` and `reconnectAttempts` must be large/nonzero enough for backup activation duration.
4. Firewalls/TLS/credentials on the backup node must accept the client.
5. Client must handle transaction/session recreation and side effects safely.

**`ha=true` does not create an automatic backup** if only one standalone broker exists; it does not replace replication/shared-store policies.

### 5.2. Multiple Connectors and Advertised Names

Artemis allows clients to declare initial connectors. Example following HA doc syntax:

```text
(tcp://artemis-primary:61616?name=node-0,tcp://artemis-backup:61617?name=node-1)?ha=true&reconnectAttempts=-1&retryInterval=1000&initialConnectAttempts=10
```

Here `name=node-0` and `name=node-1` must match the **connector names** advertised by the broker HA topology/cluster connection. They are **not queue names or broker users**.

Example fragment **on primary** in `etc/broker.xml`:

```xml
<connectors>
  <connector name="node-0">tcp://artemis-primary:61616</connector>
</connectors>

<!-- Existing cluster-connection must use connector-ref node-0;
     backup must advertise node-1 accurately in topology. -->
```

Corresponding fragment **on backup**:

```xml
<connectors>
  <connector name="node-1">tcp://artemis-backup:61617</connector>
</connectors>
```

This is **not a complete HA broker configuration**; `<ha-policy>`, cluster connections, replication/shared-store, security, and ports must be provisioned per topology. If the broker already has `<connectors>`, **merge connectors into that element** rather than adding two competing `<connectors>` blocks.

Especially in Kubernetes/Docker: a broker may advertise an internal hostname like `artemis-0.default.svc` that external clients cannot resolve. Initial connection via a LoadBalancer succeeds, yet **failover fails after receiving topology**. Advertise/override proper client-reachable connector addresses, not just open port 61616.

### 5.3. Artemis Reconnect vs. Connecting to an Arbitrary Active Broker

Distinguish:

- `reconnectAttempts`: retrying within the same **primary/backup pair**.
- `ha=true`: using the backup known from topology for failover.
- `failoverAttempts`: trying **other active servers** when pair recovery fails per config; fits **clusters with multiple active servers**, yet does **not** ensure the primary's queue data was copied to an arbitrary node.

If A, B, C are active nodes yet only B backs up A, a client randomly switching to C still may not see persistent messages on A. **Do not confuse cluster load balancing with HA recovery of a specific journal.**

### 5.4. Shared Store vs. Replication — State Boundaries Clearly

| Broker HA Policy | How Data Is Kept | Conditions for Backup Takeover |
|---|---|---|
| **Shared store** | Primary and backup view one exclusively locked data directory | Shared filesystem/lock/fencing works; backup has read rights on journal |
| **Replication** | Primary syncs durable data to backup over network | Backup fully synced; replication/quorum/split-brain policy fits version |
| **Primary-only/standalone** | No HA backup | Client `ha=true` **cannot fix it** |
| **Multiple standalone active brokers** | Each node has separate journal/queues | TCP failover does not preserve backlog |

**This lesson focuses on client configuration**: never cobble together an entire `ha-policy` cluster from a few snippets and assume it is production-ready. Storage, quorum, fencing, and failback must be tested independently of transport reconnection.

## 6. Comparing Classic and Artemis Configurations for the Same Goal

### 6.1. Non-Interchangeable URI Pair

**Classic OpenWire client:**

```text
failover:(tcp://classic-a:61616,tcp://classic-b:61616)?randomize=false&initialReconnectDelay=500&maxReconnectDelay=10000&maxReconnectAttempts=-1&timeout=3000
```

**Artemis native client:**

```text
(tcp://artemis-a:61616?name=node-0,tcp://artemis-b:61617?name=node-1)?ha=true&reconnectAttempts=-1&initialConnectAttempts=10&retryInterval=500&maxRetryInterval=10000
```

Differences go beyond option names:

| Property | Classic Failover Transport Client | Artemis Native Core/JMS Client |
|---|---|---|
| Implementation layer | Classic OpenWire composite transport | Core `ServerLocator`/session recovery |
| URI wrapper | **`failover:(...)`** | Native URL **`(...) ?ha=true...`** or `tcp://...?...` |
| First endpoint selection | `randomize`, URI order | Initial connector(s), HA topology/discovery |
| Initial retries | `startupMaxReconnectAttempts` | `initialConnectAttempts` |
| Post-disconnect retries | `maxReconnectAttempts` | `reconnectAttempts` |
| Delay/backoff | `initialReconnectDelay`, `reconnectDelayExponent`, `maxReconnectDelay` | `retryInterval`, `retryIntervalMultiplier`, `maxRetryInterval` |
| Bounded blocked send | Failover Transport `timeout` option | JMS/Core call timeouts and distinct exception semantics |
| Standby socket | Transport `backup` option | HA backup node advertised via topology |
| Session reattach via confirmation buffer | Not the same Artemis buffer mechanism | `confirmationWindowSize` if session survives |
| Reading HA topology | Broker `updateURIs` and URI list | Client topology updates/discovery + `ha=true` |
| In-flight transactions | Limited replay/tracking; may roll back/in-doubt | Reattach or recreate; rollback-only/unblocked on failover |
| Data sync capability | **Separate broker HA**, not provided by URI | **Separate broker HA policy**, not created by `ha=true` |

### 6.2. Connecting Classic OpenWire Client to Artemis: Which Config Applies?

If an app **still uses** Classic's `org.apache.activemq.ActiveMQConnectionFactory` while the backend broker is an **Artemis OpenWire acceptor**, reconnection **remains Classic Failover Transport**:

```java
org.apache.activemq.ActiveMQConnectionFactory factory =
    new org.apache.activemq.ActiveMQConnectionFactory(
        "failover:(tcp://artemis-a:61616,tcp://artemis-b:61617)"
        + "?randomize=false&maxReconnectAttempts=-1");
```

Never assume that because the server is Artemis, the app can put **Artemis native Core client** options like `confirmationWindowSize`/`ha=true` into a Classic Failover URI. Those are **two distinct client protocol stacks**.

With Artemis native:

```java
org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory factory =
    new org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory(
        "tcp://artemis-a:61616?ha=true&reconnectAttempts=-1");
```

**Do not mix Classic 5.x `javax.jms` with Artemis 2.x `jakarta.jms` in a single source file.** The labs below intentionally use **two separate Maven projects**.

## 7. Lab A — Classic OpenWire Client via `failover:(...)`

### 7.1. Purpose and Prerequisites

Minimal test proving:

- Producer uses **one `Connection`** configured with Failover Transport.
- When the broker restarts with the same persistent store, the client reconnects and resumes if within retry limits.
- If `send/commit` throws an exception, the app logs **`IN_DOUBT`** without creating a new business command.
- Consumer reads/acks committed messages to verify store recovery.

Requires Java 17, Maven 3.9+, an ActiveMQ Classic OpenWire endpoint at `tcp://127.0.0.1:61616`, queue `lab.ha.probe`, and send/consume permissions. An Artemis broker with OpenWire enabled can be used, yet this test exercises **Classic client reconnect**, not Artemis native reconnection.

**Start with a single broker having a persistent volume.** To test real two-node HA, swap the URL and build a real broker HA pair first. Do not run two standalone brokers and treat it as a data failover test.

### 7.2. Maven `pom.xml` for Classic

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>demo.messaging</groupId>
  <artifactId>classic-failover-probe</artifactId>
  <version>1.0-SNAPSHOT</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.apache.activemq</groupId>
      <artifactId>activemq-client</artifactId>
      <version>5.19.12</version>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.14.1</version>
      </plugin>
      <plugin>
        <groupId>org.codehaus.mojo</groupId>
        <artifactId>exec-maven-plugin</artifactId>
        <version>3.5.1</version>
      </plugin>
    </plugins>
  </build>
</project>
```

### 7.3. Java `ClassicFailoverProbe.java`

Place under `src/main/java/demo/ClassicFailoverProbe.java`:

```java
package demo;

import org.apache.activemq.ActiveMQConnectionFactory;

import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;

import java.time.Instant;

public final class ClassicFailoverProbe {
    private static final String QUEUE = "lab.ha.probe";
    private static final String DEFAULT_URL =
        "failover:(tcp://127.0.0.1:61616)"
        + "?initialReconnectDelay=500"
        + "&maxReconnectDelay=5000"
        + "&startupMaxReconnectAttempts=10"
        + "&maxReconnectAttempts=-1"
        + "&timeout=3000";

    public static void main(String[] args) throws Exception {
        if (args.length != 3 || (!"publish".equals(args[0])
                && !"drain".equals(args[0]))) {
            usage();
            return;
        }

        String mode = args[0];
        String runId = args[1];
        if (!runId.matches("[A-Za-z0-9_-]{1,40}")) {
            throw new IllegalArgumentException("Invalid runId");
        }
        int count = Integer.parseInt(args[2]);
        if (count < 1 || count > 500) {
            throw new IllegalArgumentException("count must be 1..500");
        }

        String url =
            System.getenv().getOrDefault("BROKER_URL", DEFAULT_URL);
        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");

        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory(url);

        Connection connection =
            user == null || user.isBlank()
                ? factory.createConnection()
                : factory.createConnection(user, password);

        try {
            connection.setExceptionListener(error -> {
                // Async callback; NEVER commit/retry here.
                System.err.println("CONNECTION_EVENT at=" + Instant.now()
                    + " reason=" + error.getMessage());
            });
            connection.start();

            if ("publish".equals(mode)) {
                publish(connection, runId, count);
            } else {
                drain(connection, runId, count);
            }
        } finally {
            connection.close();
        }
    }

    private static void publish(Connection connection,
                                String runId, int count)
            throws Exception {
        Session session = connection.createSession(
            true, Session.SESSION_TRANSACTED);
        try {
            Queue queue = session.createQueue(QUEUE);
            MessageProducer producer = session.createProducer(queue);
            try {
                producer.setDeliveryMode(DeliveryMode.PERSISTENT);

                for (int i = 1; i <= count; i++) {
                    String businessId = runId + "-" + i;
                    TextMessage message =
                        session.createTextMessage("work:" + businessId);
                    message.setStringProperty("businessId", businessId);
                    message.setStringProperty("testRunId", runId);

                    String stage = "SEND_CALL";
                    try {
                        producer.send(message);
                        stage = "COMMIT_CALL";
                        session.commit();

                        System.out.println("COMMITTED_SEND id=" + businessId
                            + " messageId=" + message.getJMSMessageID()
                            + " time=" + Instant.now());
                    } catch (JMSException failure) {
                        System.err.println("IN_DOUBT id=" + businessId
                            + " stage=" + stage
                            + " detail=" + failure.getMessage());
                        // If failover hit mid-commit, do NOT claim
                        // broker did or did not commit.
                        rollbackBestEffort(session, failure);
                        return; // Stop; do not retry blindly.
                    }
                    Thread.sleep(1000L);
                }
            } finally {
                producer.close();
            }
        } finally {
            session.close();
        }
    }

    private static void drain(Connection connection,
                              String runId, int count)
            throws JMSException {
        Session session = connection.createSession(
            true, Session.SESSION_TRANSACTED);
        int committed = 0;
        try {
            Queue queue = session.createQueue(QUEUE);
            String selector = "testRunId = '" + runId + "'";
            MessageConsumer consumer =
                session.createConsumer(queue, selector);
            try {
                for (int i = 0; i < count; i++) {
                    Message msg = consumer.receive(2000L);
                    if (msg == null) {
                        session.rollback();
                        break;
                    }

                    String id = msg.getStringProperty("businessId");
                    try {
                        session.commit();
                        committed++;
                        System.out.println("COMMITTED_RECEIVE id=" + id
                            + " redelivered=" + msg.getJMSRedelivered());
                    } catch (JMSException failure) {
                        System.err.println("RECEIVE_COMMIT_IN_DOUBT id=" + id);
                        rollbackBestEffort(session, failure);
                        break;
                    }
                }
            } finally {
                consumer.close();
            }
        } finally {
            session.close();
        }
        System.out.println("DRAIN_COMMITTED=" + committed);
    }

    private static void rollbackBestEffort(
            Session session, JMSException original) {
        try {
            session.rollback();
        } catch (JMSException rollbackFailure) {
            original.addSuppressed(rollbackFailure);
        }
    }

    private static void usage() {
        System.out.println("publish <runId> <count:1..500>");
        System.out.println("drain <runId> <count:1..500>");
    }
}
```

**Key takeaways from the code:**

- `factory` uses **Classic Failover Transport** because `BROKER_URL` begins with `failover:(...)`.
- One `Connection` and transacted `Session` are used throughout the run; each `session.commit()` closes a local JMS transaction.
- Messages are sent **PERSISTENT**, default TTL 0. Recovery is only tested when the broker genuinely enables persistence and preserves the data volume.
- `ExceptionListener` only **logs connection signals**. It does not tell you "transaction X committed"; never perform JMS send/commit inside the callback.
- With `timeout`, `send()` may throw an error while Failover Transport continues reconnecting. The code stops at `IN_DOUBT` to avoid automatically generating duplicates.
- `businessId` is the stable logical key derived from `runId`+`i`, used for message lookup and downstream idempotency. `JMSMessageID` is only a transport ID.
- `drain` uses a JMS selector scoped to one `runId`. It **acks/commits** received messages; do not run `drain` before inspecting pending state if you want to observe the backlog.
- To check remaining message counts without consuming, use management/JMX/`QueueBrowser`; `drain` output is not a passive check because it **consumes** messages.

### 7.4. Run and Inject Controlled Failure

Bash:

```bash
export BROKER_URL='failover:(tcp://127.0.0.1:61616)?initialReconnectDelay=500&maxReconnectDelay=5000&startupMaxReconnectAttempts=10&maxReconnectAttempts=-1&timeout=3000'
export BROKER_USER='labuser'
export BROKER_PASSWORD='lab-only-password'

mvn -q compile exec:java \
  '-Dexec.mainClass=demo.ClassicFailoverProbe' \
  '-Dexec.args=publish caseClassic 40'
```

PowerShell:

```powershell
$env:BROKER_URL = 'failover:(tcp://127.0.0.1:61616)?initialReconnectDelay=500&maxReconnectDelay=5000&startupMaxReconnectAttempts=10&maxReconnectAttempts=-1&timeout=3000'
$env:BROKER_USER = 'labuser'
$env:BROKER_PASSWORD = 'lab-only-password'

mvn -q compile exec:java '-Dexec.mainClass=demo.ClassicFailoverProbe' '-Dexec.args=publish caseClassic 40'
```

After several `COMMITTED_SEND` lines:

1. **Stop the lab broker** while the program is still sending.
2. Keep the KahaDB/JDBC store/durable volume intact. **Do not wipe the journal** during the test.
3. Restart the **same broker** after a few seconds.
4. Observe `CONNECTION_EVENT`, subsequent `COMMITTED_SEND` lines after recovery, or `IN_DOUBT` when a call fails. With `timeout=3000`, a waiting send call may fail before the broker returns; that **does not mean** the transport stopped reconnecting.
5. Use JMX/console to reconcile `businessId`s, or run `drain` after recording the outcomes.

```bash
mvn -q compile exec:java \
  '-Dexec.mainClass=demo.ClassicFailoverProbe' \
  '-Dexec.args=drain caseClassic 40'
```

**Criteria:** proves reconnect/recovery mechanics work; do not claim failover to a **backup** when running only one broker. If the producer stops at `IN_DOUBT`, inspect state/broker logs before deciding on idempotent replay; **never issue a new `runId` for the same real business command**.

## 8. Lab B — Artemis Native Jakarta JMS Reconnect and HA

### 8.1. Separate Project, Separate Namespace

The Artemis lab uses **`jakarta.jms`** via `artemis-jakarta-client`, **not** Classic `activemq-client` in this `pom.xml`.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>demo.messaging</groupId>
  <artifactId>artemis-reconnect-probe</artifactId>
  <version>1.0-SNAPSHOT</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.apache.artemis</groupId>
      <artifactId>artemis-jakarta-client</artifactId>
      <version>2.57.0</version>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.14.1</version>
      </plugin>
      <plugin>
        <groupId>org.codehaus.mojo</groupId>
        <artifactId>exec-maven-plugin</artifactId>
        <version>3.5.1</version>
      </plugin>
    </plugins>
  </build>
</project>
```

With Artemis **2.57.0**, the officially recommended Maven coordinates are **`org.apache.artemis:artemis-jakarta-client`**. The older `org.apache.activemq:artemis-jakarta-client` coordinates exist on Maven Central as a **relocation POM**, so use the new groupId for clarity. The Java package name of `ConnectionFactory` remains `org.apache.activemq.artemis.jms.client`.

To test **reconnecting to the same server**, use one native Artemis broker at `127.0.0.1:61616` with anycast queue `lab.ha.probe`; the broker may auto-create it per policy or you can pre-provision it in `etc/broker.xml`:

```xml
<!-- Fragment inside existing Artemis <addresses> -->
<address name="lab.ha.probe">
  <anycast>
    <queue name="lab.ha.probe"/>
  </anycast>
</address>
```

Never copy a full new broker config from just that fragment. To test failover to a backup, you need **two Artemis nodes forming a real HA pair** per `ha-policy`/cluster topology and client-reachable endpoints.

### 8.2. Java `ArtemisReconnectProbe.java`

Place under `src/main/java/demo/ArtemisReconnectProbe.java`:

```java
package demo;

import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSProducer;
import jakarta.jms.JMSRuntimeException;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.time.Instant;

public final class ArtemisReconnectProbe {
    private static final String QUEUE = "lab.ha.probe";
    private static final String DEFAULT_URL =
        "tcp://127.0.0.1:61616"
        + "?reconnectAttempts=-1"
        + "&initialConnectAttempts=10"
        + "&retryInterval=1000"
        + "&retryIntervalMultiplier=2.0"
        + "&maxRetryInterval=10000"
        + "&confirmationWindowSize=1048576";

    public static void main(String[] args) throws Exception {
        if (args.length != 3 || (!"publish".equals(args[0])
                && !"drain".equals(args[0]))) {
            usage();
            return;
        }

        String mode = args[0];
        String runId = args[1];
        if (!runId.matches("[A-Za-z0-9_-]{1,40}")) {
            throw new IllegalArgumentException("Invalid runId");
        }
        int count = Integer.parseInt(args[2]);
        if (count < 1 || count > 500) {
            throw new IllegalArgumentException("count must be 1..500");
        }

        String url =
            System.getenv().getOrDefault("BROKER_URL", DEFAULT_URL);
        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");

        try (ActiveMQConnectionFactory factory =
                     new ActiveMQConnectionFactory(url)) {
            if (user != null && !user.isBlank()) {
                if (password == null) {
                    throw new IllegalArgumentException(
                        "BROKER_PASSWORD required with BROKER_USER");
                }
                factory.setUser(user);
                factory.setPassword(password);
            }

            try (JMSContext context =
                     factory.createContext(JMSContext.SESSION_TRANSACTED)) {
                context.setExceptionListener(error -> {
                    // Artemis also fires callback on reconnect
                    // or successful session reattach.
                    System.err.println("CONNECTION_EVENT time="
                        + Instant.now()
                        + " code=" + error.getErrorCode()
                        + " message=" + error.getMessage());
                });

                Queue destination = context.createQueue(QUEUE);

                if ("publish".equals(mode)) {
                    publish(context, destination, runId, count);
                } else {
                    drain(context, destination, runId, count);
                }
            }
        }
    }

    private static void publish(JMSContext context, Queue destination,
                                String runId, int count)
            throws Exception {
        JMSProducer producer = context.createProducer()
            .setDeliveryMode(DeliveryMode.PERSISTENT)
            .setTimeToLive(0L);

        for (int i = 1; i <= count; i++) {
            String businessId = runId + "-" + i;
            TextMessage message =
                context.createTextMessage("work:" + businessId);
            message.setStringProperty("businessId", businessId);
            message.setStringProperty("testRunId", runId);

            String stage = "SEND_CALL";
            try {
                producer.send(destination, message);
                stage = "COMMIT_CALL";
                context.commit();

                System.out.println("COMMITTED_SEND id=" + businessId
                    + " messageId=" + message.getJMSMessageID()
                    + " time=" + Instant.now());
            } catch (JMSRuntimeException failure) {
                System.err.println("IN_DOUBT id=" + businessId
                    + " stage=" + stage
                    + " detail=" + failure.getMessage());
                try {
                    context.rollback();
                } catch (JMSRuntimeException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                return; // Stop to reconcile broker/business state.
            }

            Thread.sleep(1000L);
        }
    }

    private static void drain(JMSContext context, Queue destination,
                              String runId, int count) {
        String selector = "testRunId = '" + runId + "'";
        try (JMSConsumer consumer =
                 context.createConsumer(destination, selector)) {
            int committed = 0;

            for (int i = 0; i < count; i++) {
                Message message = consumer.receive(2000L);
                if (message == null) {
                    context.rollback();
                    break;
                }

                String businessId;
                try {
                    businessId = message.getStringProperty("businessId");
                } catch (jakarta.jms.JMSException error) {
                    context.rollback();
                    throw new JMSRuntimeException(error.getMessage());
                }

                try {
                    context.commit();
                    committed++;
                    System.out.println("COMMITTED_RECEIVE id=" + businessId);
                } catch (JMSRuntimeException failure) {
                    System.err.println("RECEIVE_COMMIT_IN_DOUBT id="
                        + businessId);
                    try {
                        context.rollback();
                    } catch (JMSRuntimeException rollbackFailure) {
                        failure.addSuppressed(rollbackFailure);
                    }
                    break;
                }
            }
            System.out.println("DRAIN_COMMITTED=" + committed);
        }
    }

    private static void usage() {
        System.out.println("publish <runId> <count:1..500>");
        System.out.println("drain <runId> <count:1..500>");
    }
}
```

**Two very clear differences from Classic:**

1. Jakarta JMS's `JMSContext` combines connection and session; `JMSRuntimeException` is unchecked. `JMSContext.SESSION_TRANSACTED` still requires `context.commit()` to finalize sends/receives.
2. URI options like `reconnectAttempts`, `ha`, and `confirmationWindowSize` are interpreted by the **Artemis native client**; `ExceptionListener` may fire even when the client subsequently **reconnects successfully**.

**Note:** In the `JMSException` catch when reading a property inside `drain`, the code converts it into an unchecked `JMSRuntimeException` after rollback. In real applications, preserve the cause, structured error codes, and metrics; the lab prioritizes clarifying the ack/recovery flow. `drain` is an actual consuming operation, not a browser.

### 8.3. Testing Reconnect Against the Same Artemis Broker

Bash:

```bash
export BROKER_URL='tcp://127.0.0.1:61616?reconnectAttempts=-1&initialConnectAttempts=10&retryInterval=1000&retryIntervalMultiplier=2.0&maxRetryInterval=10000&confirmationWindowSize=1048576'
export BROKER_USER='labuser'
export BROKER_PASSWORD='lab-only-password'

mvn -q compile exec:java \
  '-Dexec.mainClass=demo.ArtemisReconnectProbe' \
  '-Dexec.args=publish caseArtemis 40'
```

PowerShell:

```powershell
$env:BROKER_URL = 'tcp://127.0.0.1:61616?reconnectAttempts=-1&initialConnectAttempts=10&retryInterval=1000&retryIntervalMultiplier=2.0&maxRetryInterval=10000&confirmationWindowSize=1048576'
$env:BROKER_USER = 'labuser'
$env:BROKER_PASSWORD = 'lab-only-password'

mvn -q compile exec:java '-Dexec.mainClass=demo.ArtemisReconnectProbe' '-Dexec.args=publish caseArtemis 40'
```

While the app is sending, fail the broker or disconnect the network **in the isolated lab**, then restore it. Record these signals:

- Does `CONNECTION_EVENT` appear, and what is the error code?
- Does `publish` resume after reconnect, or stop at `IN_DOUBT`?
- If the broker **did not restart**, did the server session survive to reattach? Did enabling `confirmationWindowSize` help?
- If the broker **restarted**, were sessions recreated or did the app need a new context? Did transaction rollback or `in-doubt` occur?
- Do persistent messages committed **before the incident** remain after recovery on the same data volume?

After recording results, you can run `drain caseArtemis 40` to reconcile which messages actually exist. **Never use `drain`'s count as proof that every producer attempt committed**, because the producer may have stopped at an indeterminate transaction.

### 8.4. Switching to a Real HA Pair

Only when **primary and backup brokers truly have an HA topology**, set:

```text
tcp://artemis-primary:61616?ha=true&reconnectAttempts=-1&initialConnectAttempts=10&retryInterval=1000&confirmationWindowSize=1048576
```

Or a multi-named-connector URL as in section 5.2. When the primary stops, measure backup activation and recovered client connections. **An independent broker on port 61617 does not become a backup** just because the URL lists both.

## 9. Fault Injection: Matrix to Run Before Declaring HA Ready

| Incident | Classic Failover Transport | Artemis Native Core Client | Required Evidence |
|---|---|---|---|
| Broker not yet up on app startup | `startupMaxReconnectAttempts` | `initialConnectAttempts` | Startup retry/fail-fast matches policy |
| Brief network drop, broker still alive | Transport reconnect | Reconnect; may **reattach** if session survives and buffer enabled | Reconnects, observe session state |
| Broker restarts **with same store** | Reconnects then rebuilds JMS runtime state per provider | Reconnects, **recreates** session since old server session is gone | Committed PERSISTENT messages remain; unacked redeliver |
| HA primary crashes, backup activates | Client connects to backup URI if reachable | `ha=true` and learned topology allow connecting to backup | Backup activated, persistent data protected |
| Two standalone independent brokers | May connect to B, **lacks A's data** | May connect to other node, **lacks A's data** | Must report **data HA failed** |
| Producer send blocked | `timeout` can unblock individual send | Call timeout/unblock semantics apply | Error class + state; no blind retry |
| Transaction mid-commit | May throw `TransactionRolledBackException` or in-doubt | May mark rollback-only/unblock, and in-doubt when commit in flight | No duplicate side effects |
| Consumer received, un-acked | Redelivery after failure per broker policy | Reattach/recreate; if ack not durable, may redeliver | Inbox/idempotency |
| Broker-advertised backup endpoint unresolvable from client | Reconnect URL/cluster update fails | Topology failover fails | Check DNS/firewall/NAT/SSL |
| Both endpoints down | Retries up to configured limit | `reconnectAttempts`/`failoverAttempts` up to limit | Alerts, readiness turns unhealthy, does not freeze forever |

### 9.1. Three Separate Tests

**Test A — Reconnect only:** Single broker; stop/restart or cut network, preserving store. Results only evaluate reconnect and session recovery.

**Test B — HA data failover:** Two brokers with proper replication/shared store; primary dies, backup activates. Results evaluate **client path to peer node** and **backed-up data**.

**Test C — Commit boundary:** Cut network right when `commit()`/`send()` is awaiting response. Results evaluate **duplicate safety and in-doubt handling**, not just socket uptime.

You cannot substitute Test A for Test B, or substitute Test C by killing the broker between two send calls spaced one second apart. The three failure types have different outcomes and safeguards.

### 9.2. Measuring RTO and RPO with Concrete Definitions

- **Detection time:** from when socket/server actually fails until the client detects it.
- **Reconnect delay:** includes retry interval/backoff and DNS/TLS/auth.
- **Backup activation:** backup must acquire ownership/recover journal before accepting.
- **Application recovery:** recreate session/consumer, restore listener workflow, resolve in-doubt state.
- **RTO:** from failure until **business logic** successfully processes messages again, not just TCP socket restoration.
- **RPO:** which durably committed data cannot be recovered after the outage, accounting for real persistence/replication/storage failures.

If a dashboard only reports `connected=true`, you cannot determine RTO or RPO.

## 10. Transaction Reliability: Never Resend as a Brand-New Message

### 10.1. Timeline of a Commit with a Lost Response

```text
Producer                       Broker primary
  |                                  |
  |--- send(M, eventId=E101) ------->|
  |--- commit(TX1) ----------------->|
  |                                  | maybe committed
  X----------- network loss ----------X
  |
  |--- reconnect/failover ------------> backup/primary
  |
  |--- application catches exception?
        |
        +-- Uncertain whether old commit succeeded
        +-- Avoid resending with a new business key
        +-- Reconcile state / idempotent replay
```

Two distinct outcomes must be separated:

1. **Provider confirms the transaction rolled back**, e.g., Artemis signals transaction rollback-only after session recreation, or Classic throws `TransactionRolledBackException` when tracking redelivery. You can retry the **same logical operation**, while still considering external side effects.
2. **Client is unsure whether the broker received the commit**, because the commit packet or response was lost. Never declare a rollback solely from an IO error, timeout, or reconnect event. A reconciliation path is mandatory.

### 10.2. Idempotency Key Must Live Outside the Transport

Example of two identifier sources:

```text
eventId      = "shipment-order-1001"  (stable business logical key)
JMSMessageID = "ID:..."               (assigned by broker per JMS message)
```

Producers preserve `eventId` across retries for the same business action. Consumers need:

- A unique constraint/inbox on `(consumerName, eventId)`.
- Idempotent business state transitions and guards against double execution.
- Proper DB commit prior to JMS ack/commit; redelivery may happen, yet **side effects do not repeat**.
- When calling external APIs, pass an idempotency key downstream if supported.

**A local JMS transaction does not encompass a database or payment gateway.** Reattach/reconnect can heal the transport, yet cannot determine whether side effects already ran in an external system.

### 10.3. Artemis Broker Duplicate Detection Is a Supporting Layer

Artemis supports duplicate detection via the `_AMQ_DUPL_ID` property (String in JMS). If a producer republishes the same logical event, setting a **stable duplicate ID** lets Artemis discard duplicate publishes within its duplicate cache scope and broker policy.

Jakarta JMS Java example:

```java
TextMessage message = context.createTextMessage("work");
message.setStringProperty("eventId", "shipment-order-1001");
message.setStringProperty(
    "_AMQ_DUPL_ID", "shipment-order-1001");
context.createProducer().send(queue, message);
```

**Do not treat the duplicate cache as a replacement for an inbox:** the cache has bounded scope/retention/config, the broker does not control DB side effects, and event replays can occur after cache eviction. Never put vendor-specific properties on a Classic producer expecting a Classic broker to behave like native Artemis.

## 11. Operations: Handling "Connected" Yet Idle Applications

### 11.1. Readiness and Liveness Are Two Different Thresholds

An app with `reconnectAttempts=-1` may **stay alive** even if the broker disappears for tens of minutes. Keeping the process alive waiting for the broker may be intentional, yet orchestration must know the app is **not ready for traffic / has stopped processing messages**.

Suggestions:

- **Liveness:** JVM/event loop/workers remain alive without deadlocking.
- **Readiness:** app can **send/receive and commit a transaction** within SLO, or broker metrics/client state sufficiently confirm health.
- **Alert:** disconnect duration > threshold, rising retry attempts, stopped listener, oldest message age exceeding SLO.
- **Shutdown:** bounded drain timeout, preventing deployments from hanging indefinitely on a blocked `send()`.

Do not set a probe so tight that orchestration **continuously restarts** a process actively trying to reconnect; nor always return readiness OK just because a JMS `ConnectionFactory` bean exists.

### 11.2. Metrics to Separate

| Metric | Source | Meaning |
|---|---|---|
| `connection_interruption_total` | Transport/`ExceptionListener` | Number of disconnects |
| `reconnect_attempt_total` / logs | Client | Retry count; whether backoff behaves properly |
| `time_to_recover_ms` | App/monitoring | From failure until next message commits |
| `commit_in_doubt_total` | Handler | Each time commit outcome cannot be confirmed |
| `transaction_rollback_total` | JMS handler | Provider-confirmed or app-initiated rollbacks |
| `redelivered_total` | Consumer/`JMSRedelivered` | At-least-once redeliveries |
| `duplicate_prevented_total` | Inbox/business layer | Duplicate side effects blocked |
| `broker_backup_activation_total` | Broker management | How often backup promoted to active |
| `journal_sync/replication_lag` | Broker/storage | Whether backup holds enough protected data |
| `queue_oldest_age` | Broker/app | Backlog and post-recovery SLA |
| `TLS/auth_failure_total` | Client/broker | Bad cert/credentials—not a network flap |

**Avoid metric labels = `eventId`/`JMSMessageID`** due to high cardinality. Put message IDs into structured logs/traces with retention and sensitive-data protections.

### 11.3. Four Commonly Misdiagnosed Failures

**Error 1 — Client connected yet queue has no backlog.**  
The new broker might be a standalone instance lacking the old journal. Check `ha-policy`, store/replication, and destination topology first rather than only tweaking the URL.

**Error 2 — Artemis `ha=true` tries only primary and stops.**  
The client may not have learned topology before failure, `initialConnectAttempts=0`, the backup failed to activate, or the backup connector is unreachable. Verify these conditions instead of setting `failoverAttempts=-1` assuming a backup will magically appear.

**Error 3 — Classic producer hangs when broker dies.**  
`timeout=-1` lets `send` wait indefinitely while transport reconnects. Configure a bounded `timeout` and propagate errors to the app; do not confuse it with `maxReconnectAttempts`.

**Error 4 — Artemis reconnects, yet uncommitted work must re-run.**  
After broker restart/failover, sessions are recreated rather than reattached, rolling back in-flight transactions. Use retry/idempotent handlers and verify commit outcomes.

## 12. Security and Networking Along the Failover Path

The secondary/backup path is usually tested far less than the primary path; consequently, security failures frequently surface only **during real incidents**:

1. **TLS trust:** backup certificates must be trusted by clients, with hostnames/SANs matching the DNS clients connect to; never disable verification to "fix" failover.
2. **Credentials/ACLs:** both primary and backup need identical users/roles to send, consume, create subscriptions, or access queues per topology.
3. **Reachability:** endpoints advertised via topology/`updateClusterClients` must be client-resolvable, not a broker container's `127.0.0.1`.
4. **Firewall/NAT:** open proper ports and bidirectional routing for TLS/clients, separate from internal cluster replication ports.
5. **Secret rotation:** apps hold long-lived connections; upon reconnecting post-rotation, old credentials may fail. Monitor auth failures separately from network errors.
6. **Fencing/split-brain:** broker HA must prevent two nodes from activating on one shared store; client reconnect cannot repair data if both accept independent writes due to bad policy.

Example **without embedding credentials in URIs/logs**:

```text
BROKER_URL=failover:(ssl://classic-a:61617,ssl://classic-b:61617)?randomize=false&timeout=3000
BROKER_USER=(retrieved from secret store)
BROKER_PASSWORD=(retrieved from secret store)
```

This **illustrates Classic SSL endpoint syntax**, not a full keystore/truststore/hostname-verification config. For Artemis native, TLS is configured via Netty parameters such as `sslEnabled`, `trustStorePath`, `trustStorePassword`, or version equivalents; **never copy** Classic's `ssl://` syntax into Artemis expecting compatibility.

## 13. Configuration Decisions: Competing Goals

### 13.1. Fast Recovery Without a Reconnect Storm

- Very short delays, infinite retries, and thousands of clients can hit a newly activated backup with a **connection storm**, especially when TLS handshakes/authorization are CPU-heavy.
- Exponential backoff dampens storms yet raises RTO once the broker comes up.
- If jitter is desired, check **actual provider/client support**; if the library has no explicit jitter option, use orchestration or rollout staggering rather than inventing URI properties.
- With thousands of JMS connections, use proper connection/session pooling and concurrency caps rather than spawning unbounded new connections inside exception callbacks.

### 13.2. Fast Startup While the Broker Is Still Booting

- Classic `startupMaxReconnectAttempts=0` is not "retry forever" in modern versions; it can fail startup.
- Artemis `initialConnectAttempts=0` by default does not wait long on the first connection.
- For apps needing to wait for the broker, pick a bounded startup retry budget and clear readiness; do not leave the service silently alive indefinitely.

### 13.3. Immediate Failback to Primary Upon Return

- Classic can use `randomize=false` to **prioritize initial attempt order**, yet **does not automatically pull clients stably connected to the secondary back to the primary when primary restarts**. Classic offers `priorityBackup`/`priorityURIs` for preference/failback behavior—test thoroughly.
- Artemis failback depends on **broker HA policies** such as `allow-failback` and backup/primary coordination. Setting `ha=true` client-side does not guarantee failback will always happen.
- Failback is itself a **disruptive event**; never optimize for "fastest return to primary" while ignoring commit boundaries and consumer SLOs.

### 13.4. Long Reconnects Without Blocking HTTP Request Threads

An HTTP thread calling `JmsTemplate.send()` while Classic Failover Transport waits indefinitely for a broker can push requests past SLA. You need:

- Explicit `send`/request deadlines;
- Outbox/async publishing if business requires persisting commands while the broker is down;
- Throttling/backpressure instead of blocking thousands of threads waiting on the broker;
- `sent-but-unconfirmed` classification and idempotent retries.

Client reconnect is an **infrastructure mechanism**, not a replacement for an outbox workflow.

## 14. Scenario Exercises with Answers

### Exercise 1 — "Two URLs Means HA"

Classic client uses `failover:(tcp://A:61616,tcp://B:61616)`; A and B are two standalone brokers with separate KahaDB stores. A dies, client connects to B, `QueueSize=0`.

**Answer:** Expected behavior. Failover Transport switches endpoints, yet does not copy messages from A to B. To recover backlogs, you need broker HA policy/shared store/replication or guaranteed data transfer.

### Exercise 2 — Classic `maxReconnectAttempts=0`

An app uses Classic 5.19.12 with `maxReconnectAttempts=0` to "retry forever" based on an old blog post.

**Answer:** Wrong for 5.6+. `-1` is infinite; `0` disables reconnect. Also check `startupMaxReconnectAttempts` for initial connection.

### Exercise 3 — Does `timeout=3000` Close the Connection?

A Classic producer is sending; the broker goes down for 5 seconds and `send()` throws after 3 seconds. Did the transport stop all reconnects?

**Answer:** No. `timeout` limits how long the send call blocks; it does not terminate the reconnect loop. Classify send/commit outcome before retrying.

### Exercise 4 — Artemis Native Default Reconnect

A native Artemis app omits `reconnectAttempts`. The broker loses network briefly and comes back; the app fails to recover as expected.

**Answer:** Artemis 2.57.0 docs specify default `reconnectAttempts=0`. Configure >0 or `-1` per budget, and distinguish initial connect from post-failure reconnect.

### Exercise 5 — Reattach After Restart

Artemis client sets `confirmationWindowSize=1048576`. The broker process is killed and restarted; the client reports reconnected. Is old session reattachment guaranteed?

**Answer:** No. The old server-side session is gone after restart; the client can recreate sessions/consumers. The command buffer only helps reattach while the same server session remains alive within TTL limits.

### Exercise 6 — HA Topology Behind NAT

Artemis client connects via `artemis.example.com:61616`, yet the backup connector advertised by the broker is `10.8.0.12:61617`, reachable only inside the cluster. Failover fails.

**Answer:** The client received topology containing an unreachable endpoint. Configure client-facing/NAT/DNS connectors and matching connector names rather than raising `retryInterval` forever.

### Exercise 7 — Lost Commit Reply

Producer calls JMS commit, broker processes it, response is lost. Client catches exception and resends the same business command with a new `eventId`.

**Answer:** Duplicate risk. Keep the business ID/idempotency key unchanged, reconcile state, and use transactional outbox/inbox or duplicate detection. Never treat every exception as "commit definitely did not happen".

### Exercise 8 — Classic `backup=true`

Enabling `backup=true` on Classic Failover Transport without a replicated store. Does data durability increase?

**Answer:** No. It holds a **standby transport/socket** to switch endpoints faster, without syncing journals. Test broker-side HA separately.

### Exercise 9 — Artemis `ha=true` with One Broker

Only one Artemis broker runs, with `ha=true` and `reconnectAttempts=-1`. When that broker's volume is wiped and replaced with a fresh node, do old queues come back?

**Answer:** No. Clients cannot restore a lost journal; `ha=true` does not create a backup. You need storage/replication/backup policies, explicit RPO, and durable message tests.

### Exercise 10 — Single-Message Failover Test

A test sends one message, kills the broker after `COMMITTED_SEND`, and verifies the message survives restart; operations concludes "exactly-once is guaranteed under HA".

**Answer:** Insufficient. This test only verifies one persistence/recovery case. You still need tests for in-flight commits, unacked consumer messages, duplicate business effects, HA backup activation, and failback.

## 15. Acceptance Checklist

- [ ] I distinguish **socket reconnect**, **session reattach**, **session recreation**, and **backup failover**.
- [ ] I know Classic URI `failover:(...)` is client transport only and `maxReconnectAttempts=-1` is infinite retry since Classic 5.6+.
- [ ] I understand `randomize=false` orders URI attempts, `backup=true` is only a hot transport connection, and `timeout` does not stop reconnects.
- [ ] I configure startup and post-connect retry limits separately on Classic.
- [ ] I do not put Artemis native `ha=true`/`reconnectAttempts` into Classic OpenWire client URIs.
- [ ] I know Artemis defaults to `reconnectAttempts=0`, `initialConnectAttempts=0`, and `confirmationWindowSize=-1` disables reattach.
- [ ] I understand Artemis `confirmationWindowSize` only aids command reconciliation while the server session **survives**.
- [ ] I know `ha=true` requires HA broker topology, a reachable backup connector, and an activated backup.
- [ ] I verify journals/shared stores/replication before claiming **RPO** or post-failover durability.
- [ ] I do not treat an `ExceptionListener` callback or restored socket as proof a JMS transaction committed.
- [ ] I keep the same `businessId` across retries, maintain inbox/idempotency, and handle `IN_DOUBT`.
- [ ] I run separate tests for same-node reconnect, HA primary→backup, and commit boundaries.
- [ ] I monitor detection/reconnect/recovery timings, rollbacks/in-doubt, redeliveries, backlog age, and security errors.
- [ ] I never fault-inject production brokers; all crash experiments are confined to isolated lab/staging environments.

## 16. Technical Decision Summary

**ActiveMQ Classic** puts reconnection in the OpenWire client's **Failover Transport**: `failover:(...)` list, URI ordering/`randomize`, backoff, startup/reconnect limits, `timeout` for blocked sends, and `backup` for standby transport. This URI does not replicate journals between brokers.

**ActiveMQ Artemis native** puts reconnection in the **Core client**: `reconnectAttempts`, `initialConnectAttempts`, `retryInterval`/multiplier, `ha=true` with backup topology, `failoverAttempts` for other active nodes, and `confirmationWindowSize` for attempting to **reattach** surviving sessions. `ha=true` neither creates a backup broker nor guarantees failback.

In both cases, **a live connection again is not the same as a successful JMS/SQL delivery**. Verify broker HA data state, manage in-doubt transactions, and use idempotency business keys to recover without duplicating side effects.

## 17. Official References

1. [ActiveMQ Classic — Failover Transport Reference](https://activemq.apache.org/components/classic/documentation/failover-transport-reference) — URIs, version defaults, timeouts, `backup`, transaction tracking, `updateURIs`, and `priorityBackup`.
2. [ActiveMQ Classic — Shared File System Master Slave](https://activemq.apache.org/components/classic/documentation/shared-file-system-master-slave) — Classic shared-store HA and failover transport examples.
3. [ActiveMQ Classic — Classic Connection URIs](https://activemq.apache.org/components/classic/documentation/activemq-classic-connection-uris) — distinguishing transport vs. protocol URIs.
4. [Apache ActiveMQ Artemis 2.57 — Core Client Failover](https://artemis.apache.org/components/artemis/documentation/latest/client-failover.html) — reconnect vs. reattach, `confirmationWindowSize`, initial/reconnect/failover attempts.
5. [Apache ActiveMQ Artemis 2.57 — High Availability and Failover](https://artemis.apache.org/components/artemis/documentation/latest/ha.html) — primary/backup, shared store/replication, topology, and transaction rollback/in-doubt.
6. [Apache ActiveMQ Artemis — Detecting Dead Connections](https://artemis.apache.org/components/artemis/documentation/latest/connection-ttl.html) — `connectionTTL`/`clientFailureCheckPeriod` and pings.
7. [Apache ActiveMQ Artemis — Duplicate Message Detection](https://artemis.apache.org/components/artemis/documentation/latest/duplicate-detection.html) — `_AMQ_DUPL_ID` and the duplicate cache.
8. [Jakarta Messaging 3.1 — JMSContext API](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/jmscontext) — transacted context, commit/rollback, `ExceptionListener`.
9. [Apache Artemis 2.57 — The Client Classpath](https://artemis.apache.org/components/artemis/documentation/latest/client-classpath) — `org.apache.artemis` Maven coordinates for Jakarta Messaging client.
