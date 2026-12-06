# Foundational Knowledge of Java, Networking, Storage, and Distributed Systems

## Lesson Objectives

Before running Kafka, learners need to understand how a Java application communicates with a service over a network, how data is written durably, and what changes when a system runs across multiple machines. This is foundational knowledge for reading Kafka configurations, diagnosing connection errors, understanding fault tolerance, and designing reliable producers and consumers.

After this lesson, you will be able to:

- Distinguish between the JDK, JVM, and a running Java application; check Java tools and build tools on your machine.
- Explain IP, DNS, TCP, ports, TLS, and the basic path of a connection from an application to a Kafka broker.
- Distinguish in-memory data from durably stored data; understand the role of logs, sequential writes, and disk synchronization.
- Describe nodes, replication, leader/follower, quorum, partial failures, and the limits of distributed systems.
- Connect the concepts above to brokers, partitions, replicas, producers, consumers, and consumer groups in Kafka.

## 1. Java: The Runtime Platform for Kafka Applications

Kafka brokers are implemented on the JVM, while producer and consumer applications are typically written in Java or another language with a corresponding Kafka client. Therefore, it is necessary to distinguish the broker's runtime environment from the client application's runtime environment.

### 1.1. JDK, JVM, and Bytecode

- **JDK (Java Development Kit)** provides the compiler (`javac`), packaging tools, and development utilities. A machine used to compile source code needs the JDK.
- **JVM (Java Virtual Machine)** executes Java bytecode, manages heap memory, garbage collection, threads, and runtime optimizations.
- **JRE** is the term for the Java runtime environment consisting of the JVM and required libraries. With modern Java distributions, users usually install the JDK to have both runtime and development tools.
- **Bytecode** is intermediate code in `.class` files. The compiler converts `.java` source code into bytecode; the JVM loads and executes that bytecode on the corresponding operating system.

Simple workflow:

```text
Source code (.java)
       |
       | javac
       v
Bytecode (.class)
       |
       | JVM: class loading, verification, execution
       v
Running Java process
```

Key point to remember: a running Java application is an operating system **process**. Inside a process, there can be multiple **threads** performing work concurrently. Kafka clients use threads to send requests, receive responses, process callbacks, or run background tasks. Consequently, JVM configuration errors, insufficient memory, blocked threads, or an application halt can all affect the event stream.

### 1.2. Checking the Java Environment

Open a new terminal and run:

```bash
java -version
javac -version
```

These two commands check the runtime and compiler that the terminal finds via `PATH`. If `java` runs but `javac` does not exist, the machine may only have a runtime or `PATH` may not point to the JDK's `bin` directory.

If the project uses the Maven Wrapper or Gradle Wrapper, check the wrapper from the project directory:

```bash
# Maven Wrapper
./mvnw -version

# Gradle Wrapper
./gradlew --version
```

On Windows PowerShell, use `mvnw.cmd -version` or `gradlew.bat --version` if the repository provides the corresponding wrapper files. The wrapper helps the project select the declared build tool version, reducing differences between personal machines and CI. The JDK version required by the project must still satisfy the project's build configuration.

When a command works in one terminal but fails in another, check `PATH`, `JAVA_HOME`, and the actual JDK version in each environment. Do not rely solely on the version shown in your IDE: the running application process may use a different JDK than the terminal.

### 1.3. Memory and Application Lifecycle

The JVM manages multiple memory areas. For Kafka applications, two commonly encountered concepts are:

- **Heap** holds Java objects. Too small a heap can cause `OutOfMemoryError`; too large a heap can also increase garbage collection time or put memory pressure on the machine.
- **Stack** belongs to each individual thread, storing method call frames and local variables. Too many threads or overly large stacks also consume memory.

In addition to heap and stack, the process uses native memory, direct buffers, libraries, and memory managed by the operating system. Therefore, a process's total RAM can be significantly larger than the `-Xmx` value (maximum heap limit).

Example heap configuration when running a Java application:

```bash
java -Xms512m -Xmx2g -jar event-consumer.jar
```

`-Xms` sets the initial heap and `-Xmx` sets the maximum heap limit. The numbers above are syntax examples only, not recommended configurations for every application. Measure actual usage, message volume, payload size, and container or machine memory limits before tuning.

### 1.4. Threads, Concurrency, and Data Safety

**Concurrency** is the ability of multiple tasks to make progress over a time period; **parallelism** is truly simultaneous execution across multiple CPU cores. An application can be concurrent even with a single CPU core, because the scheduler alternates giving time slices to threads.

When multiple threads read/write shared state, execution order can vary. Without proper synchronization, the program can suffer race conditions, lost updates, or inconsistent reads. With Kafka clients, pay attention to the thread-safety contract of each object: do not assume every producer, consumer, or callback can be called concurrently at will. In particular, `KafkaConsumer` is not designed for multiple threads to call consumer operations arbitrarily; typically one thread owns the consumer and other threads communicate via a queue or an explicit coordination mechanism.

Some Java concepts to recognize:

- `synchronized`, `Lock`, `volatile`, and classes in `java.util.concurrent` support coordination between threads, though each mechanism has different semantics.
- `ExecutorService` manages thread pools and task lifecycles.
- `CompletableFuture` represents an asynchronous result and subsequent processing chains.
- `try-with-resources` ensures resources such as sockets, streams, or clients are closed when no longer in use.

Example of safely closing a resource:

```java
try (var socket = new java.net.Socket("localhost", 9092)) {
    System.out.println("Connected: " + socket.isConnected());
} catch (java.io.IOException e) {
    System.err.println("Cannot connect to broker: " + e.getMessage());
}
```

This snippet only checks whether a TCP connection can be established to `localhost:9092`. It does not validate the Kafka protocol, check TLS/SASL, or prove that the broker can process requests.

### 1.5. Build, Dependencies, and Configuration

Java applications are usually compiled and packaged using Maven or Gradle. Build tools manage dependencies, plugins, profiles, and the artifact creation process. The Kafka client is an application dependency; the broker is a separate service, not a library automatically embedded into the producer process.

Configuration should be separated by environment:

- Connection information such as `bootstrap.servers`.
- Security configuration such as security protocol, SASL mechanism, and truststore path when needed.
- Application parameters such as batch size, timeout, retry, and queue size.
- Secrets such as passwords or tokens retrieved from an appropriate secret store or environment variable, never committed to Git.

Do not hardcode `localhost` in an application that will run across multiple environments. Inside a container, `localhost` points to that container itself; it does not automatically point to the host machine or another Kafka container.

## 2. Networking: The Path from Application to Kafka

Kafka clients communicate with brokers over the network. Even when the application and broker run on the same machine, connections still typically go through TCP sockets and network ports.

### 2.1. IP, DNS, and Port

- **IP address** identifies a network interface within a routing scope. IPv4 typically takes a form like `192.0.2.10`; IPv6 has a longer form using `:`.
- **DNS** maps a hostname, such as `broker-1.example.internal`, to an IP address. DNS enables more stable name-based configuration than hardcoding IPs, though results can vary by environment and cache duration.
- **Port** identifies a service or target socket on a machine. A TCP connection is identified by the IP address and port at both ends, together with the transport protocol.
- **Hostname** is the name resolved by the client via DNS or the operating system's name resolution mechanism. A resolvable name does not guarantee the service port is open.

For example, `broker.example.internal:9092` means the client needs to resolve the hostname and then establish a connection to TCP port `9092`. Port `9092` is a common value in Kafka examples, though the actual port depends on the listener and deployment configuration.

### 2.2. TCP and Connection Lifecycle

TCP provides an ordered bidirectional byte stream and mechanisms to detect/retransmit lost segments. TCP does not understand Kafka concepts like records, topics, or partitions; that is the responsibility of the application protocol running on top of TCP.

Basic connection process:

```text
Java client                         Kafka broker
    |                                    |
    | -------- TCP SYN ----------------> |
    | <------- SYN + ACK --------------- |
    | -------- ACK --------------------> |
    |                                    |
    | ===== TCP connection established = |
    |                                    |
    | ---- Kafka protocol request -----> |
    | <--- Kafka protocol response ----- |
    |                                    |
```

A successful TCP handshake only proves the two endpoints established a TCP connection. Afterwards, the client must also speak the proper Kafka protocol, and may need to complete a TLS handshake, SASL authentication, and obtain broker authorization.

TCP preserves byte order within a single connection. However, that does not mean every message in a topic has a global order. In Kafka, ordering is guaranteed within a single partition; different partitions can be processed in parallel and have no default total order.

### 2.3. DNS, Routing, and Firewalls

When a client cannot connect, checking layer by layer helps isolate the issue faster:

1. Does the broker name resolve to an appropriate IP address?
2. Does the client machine have a route to the network containing the broker?
3. Is a firewall, security group, network policy, or NAT blocking the connection?
4. Is the broker listening on the right interface and port?
5. Does the listener used by the client advertise an address that the client can actually reach?

On Windows PowerShell:

```powershell
Resolve-DnsName broker.example.internal
Test-NetConnection broker.example.internal -Port 9092
```

On Linux/macOS, you can use:

```bash
getent hosts broker.example.internal
nc -vz broker.example.internal 9092
```

Replace the hostname and port with the values in your lab environment. `Test-NetConnection` or `nc` only checks whether a TCP connection can be established to the endpoint; they do not verify authentication, authorization, or the ability to process Kafka requests.

### 2.4. Kafka Listeners and Advertised Addresses

A broker can listen on one address/port and advertise a different address to clients. The listener configuration defines where the broker accepts connections; `advertised.listeners` defines the addresses the broker announces for clients to use for subsequent connections.

This concept is especially important when using Docker, Kubernetes, virtual machines, or environments with NAT:

```text
Host machine                  Docker network
     |                              |
     | localhost:19092              | broker:9092
     +---------- port mapping ------+
                                    |
                              Kafka broker
```

A client running on the host can connect through the port published on the host. A client running on the same Docker network typically uses the service name and internal port. If the broker advertises `localhost:9092` to a client in another container, that client will interpret `localhost` as its own container and the connection will fail.

Identify where the client runs before choosing the bootstrap address. `bootstrap.servers` is the list of starting points for the client to discover the cluster; after connecting, the client can receive metadata and connect directly to the brokers returned by that metadata. Therefore, simply reaching one bootstrap endpoint is not enough if the advertised broker addresses are unreachable from the client.

### 2.5. TLS and Authentication

TCP does not encrypt data and does not verify server identity at the application layer. TLS adds encryption in transit, server certificate verification, and can support mutual authentication using client certificates.

Kafka can use different listeners for plaintext, TLS, or SASL connections. Distinguish:

- **TLS** protects the transport channel and verifies certificates according to trust configuration.
- **SASL** is the authentication framework; the specific mechanism determines how the client proves its identity.
- **Authorization/ACL** determines which operations an authenticated principal is allowed to perform on a cluster, topic, or group.

A successful TCP connection does not prove that TLS, SASL, or ACLs are configured correctly. When encountering security errors, read handshake, authentication, and authorization messages separately; check the hostname in the certificate, truststore, SASL mechanism, and resource permissions.

## 3. Storage: From In-Memory Data to Durable Data

An event streaming system must retain events long enough for consumers to read, reprocess, or recover from failures. Understanding how the operating system and storage devices write data helps explain why Kafka uses sequential logs and why retention, replication, and write acknowledgments matter.

### 3.1. RAM, Page Cache, and Storage Devices

RAM has low latency, but its contents are normally lost when power is lost. SSDs/HDDs store data more durably across restarts, but their access latency and throughput differ from RAM.

When a process writes a file, data can pass through several layers:

```text
Application buffer
       |
       v
Operating system page cache
       |
       v
Filesystem / block layer
       |
       v
SSD or HDD
```

A successful write call usually means the operating system has accepted the data; it does not always mean the data has been flushed to the physical device. The operating system may hold data in the page cache and write it to the device later. Mechanisms such as `fsync` request data synchronization according to the OS and filesystem contract, though final durability also depends on the device, controller cache, and hardware configuration.

Therefore, when discussing durability, clarify the confirmation level under consideration: whether the application has sent the data, the broker has received it, replicas have written it to their logs, or the data has been acknowledged according to the replication configuration and corresponding flush/sync policy.

### 3.2. Files, Blocks, and Logs

Filesystems organize data into files and directories; storage devices typically read and write in blocks. Applications work with files or APIs, while the operating system and filesystem map those operations down to storage blocks.

A **log** is a data structure that records changes sequentially over time. An append-only log typically adds records to the end rather than modifying arbitrary older positions. Sequential writes can reduce seek operations and help utilize storage device throughput.

Database management systems also use the log concept, such as a write-ahead log (WAL): recording change information into the log before or alongside updating the primary data structures. After a crash, the system can read the log to recover state according to its rules.

Kafka stores records for each partition in its own log. Records are appended to the end of the log and assigned monotonically increasing offsets within that partition. The log is divided into segments to manage file sizes, indexes, and deletion of old data according to retention policies. Consumers normally read the log by offset; re-reading older data is a natural part of the event storage model.

### 3.3. Throughput, Latency, and IOPS

Three metrics are commonly cited when evaluating storage:

- **Latency** is the time to complete a single operation. Low latency matters for requests requiring fast responses.
- **Throughput** is the amount of data processed per unit of time, for example MB/s. Sequential writes can often achieve high throughput.
- **IOPS** is the number of I/O operations per second. Many small, random operations can be bottlenecked by IOPS and latency even when total data volume is low.

No single metric fully describes performance. A workload with many small random requests differs from a workload writing large sequential batches. For Kafka, observe message size, batching, partition count, write rate, read rate, page cache, disk latency, and network utilization together.

### 3.4. Retention and Disk Capacity

Kafka does not delete a record by default as soon as a consumer finishes reading it. How long data is retained is controlled by time-based or size-based retention policies, together with cleanup policies such as deleting old segments or compacting by key.

Rough capacity estimation for planning:

```text
Approximate log size
  = data write rate (bytes/second)
  × retention duration (seconds)
  × replication factor
  + headroom for indexes, metadata, and operations
```

For example, if a cluster ingests 2 MB/s, retains data for 24 hours, and has a replication factor of 3, the replicated log portion can require roughly `2 × 86,400 × 3 = 518,400 MB` (approximately 518 GB in decimal), before adding overhead and headroom. This is a simplified estimate; load distribution across brokers, compression, compaction, actual retention, and growth rate all affect the outcome.

Replication increases fault tolerance but also increases storage usage and network traffic. Sufficient capacity must be provisioned so the cluster can continue operating while replicas resynchronize or brokers recover.

## 4. Distributed Systems: Multiple Nodes Forming One System

A distributed system consists of multiple processes or computers communicating over a network to provide a shared service. A Kafka cluster is an example: multiple brokers coordinate to store partitions, serve clients, and replicate data.

### 4.1. Nodes, Networks, and Partial Failures

In a program running on a single machine, errors are usually easy to observe within the same process. In a distributed system, each node can operate independently and communicate over the network. A node can:

- Stop completely due to a crash or power loss.
- Keep running but respond slowly due to CPU, GC, disk, or network overload.
- Become unreachable from some nodes due to routing errors, firewalls, or network partitions.
- Receive a request while the client never receives a response because the response was lost or timed out.

This is a **partial failure**: part of the system fails while another part continues operating. A timeout does not definitively tell whether the server executed the request or not. The server may have written the data while the response was lost; if the client retries, the operation may be executed again.

Therefore, distributed systems need bounded retries, appropriate timeouts, backoff, idempotency, and ways to handle uncertain outcomes. Unbounded or immediate retries can worsen system overload.

### 4.2. Replication, Leader, and Follower

**Replication** creates multiple copies of data across different nodes. If one node fails, another copy can continue serving depending on replica state and system policies.

A common model is:

- **Leader** receives write operations or coordinates write order for a data group.
- **Follower** copies data from the leader and can participate in recovery or election according to the protocol.
- **Replica** is a copy of the data. The replication factor indicates the number of replicas configured for a partition.

In Kafka, each partition has one leader replica and may have follower replicas. Producers normally send records to the leader of the target partition. Followers replicate the log from the leader. If the leader fails, an eligible replica can be elected as the new leader according to Kafka's replica management mechanism.

Replication does not mean data is instantaneously present on every replica. A replica can lag or temporarily lose connectivity. Kafka tracks replica synchronization status; the ISR (in-sync replicas) concept describes the set of replicas keeping up with the leader according to cluster criteria. Settings such as `acks`, `min.insync.replicas`, and leader election policies govern the trade-off between writability, durability, and availability.

Illustration of three replicas for one partition:

```text
Partition P0 (replication factor = 3)

Broker 1                 Broker 2                 Broker 3
Leader                   Follower                 Follower
  log: 0 1 2 3 4           log: 0 1 2 3             log: 0 1 2 3
       |                         ^                        ^
       +-------------------------+------------------------+
                  replica fetch / replication
```

The diagram only illustrates that followers can lag behind the leader. Actual synchronization status is determined by Kafka based on replica progress and cluster configuration.

### 4.3. Quorum and Cluster Decisions

Many distributed systems need a group of nodes to manage metadata or coordinate decisions. A **quorum** is the minimum number of members required to participate for a decision to be accepted under a specific protocol. In a group of `2f + 1` members, a majority quorum is typically `f + 1`; this model can continue reaching quorum when up to `f` members are down, provided other protocol conditions are met.

Modern Kafka can run its metadata quorum using **KRaft**, which uses controllers to manage cluster metadata without ZooKeeper. Distinguish the controller quorum from topic data replicas: these are two different roles and two different kinds of state, even though both relate to cluster fault tolerance.

Do not assume that simply having three brokers means every operation always tolerates one failure. Continued write capability also depends on the partition's replication factor, the number of in-sync replicas, `min.insync.replicas`, `acks`, the state of the controller quorum, and where the failure occurs. Inspect the configurations together with the cluster state before drawing conclusions.

### 4.4. Consistency, Availability, and Partition Tolerance

In distributed systems, **consistency** generally refers to nodes observing data state according to a defined consistency rule; **availability** refers to requests receiving responses; **partition tolerance** is the system's ability to continue processing under network splits.

The CAP theorem is often used to remind us that when a network partition occurs, a distributed system must choose between preserving strong consistency and continuing to answer every request. CAP does not mean a system statically picks only two of the three properties at all times; the trade-off appears during a partition and also depends on the consistency definition, data scope, and protocol design.

In practice, ask specifically:

- Can clients read newly written data immediately from everywhere?
- When a replica loses connectivity, does the system reject writes or accept writes with weaker guarantees?
- During failover, which acknowledged data could be lost under the current configuration?
- Can the application tolerate delayed data or reprocessing?

Kafka allows tuning several options related to durability and availability. For example, producer `acks=all` instructs the broker to wait for acknowledgment from replicas currently in the ISR according to Kafka's rules; `min.insync.replicas` sets the minimum number of in-sync replicas required to accept a write. If the ISR count falls below the threshold, writes can be rejected rather than continuing with lower protection. Suitable values depend on business requirements and topology.

### 4.5. Ordering, Retries, and Idempotency

In distributed systems, multiple requests can run concurrently, travel over different network paths, or be retried. Therefore, the order in which producers send requests does not automatically become a global order observed by every consumer.

Kafka guarantees record ordering within a single partition. If events need to be processed in order for an entity, such as an order, choose a stable message key like `orderId` so events for the same order are routed to the same partition. This still requires accounting for partition count changes, partitioner selection, and parallel processing logic inside consumers.

**Idempotency** means that performing an operation repeatedly does not change the final result beyond the first execution according to business semantics. For example, instead of adding money for every message received, a consumer can record processed `eventId` values and ignore duplicate events. Kafka producer idempotence helps prevent duplicates caused by producer retries within the scope of guarantees Kafka supports; it does not automatically make side effects in external databases or APIs idempotent.

Practical guidelines:

- Set timeouts based on expected latency and system limits.
- Retry transient errors with exponential backoff and jitter; do not retry configuration or authentication errors as if they will resolve on their own.
- Use an idempotency key or deduplication table when handling side effects that may be repeated.
- Log correlation IDs/event IDs to trace an event across producer, broker, and consumer.
- Design consumers to tolerate reprocessing after crashes; only commit offsets once processing state meets business requirements.

### 4.6. Timeouts, Clocks, and System Observability

Clocks on different machines can drift. Timestamps in events are useful for analysis, but you should not assume timestamps from two different machines establish the exact ordering between two events. System clocks should be synchronized, for example via NTP, though clock skew must still be accounted for.

When investigating incidents, combine timestamps with Kafka offsets, event IDs, application logs, broker metrics, and monotonic clocks within the same process when measuring durations. Offsets indicate a record's position within a partition and are usually more reliable than timestamps alone for determining record order in that partition.

## 5. Connecting Foundational Concepts to Kafka Architecture

The concepts above map to Kafka components as follows:

| Component/Concept | Role | Related Foundational Knowledge |
|---|---|---|
| Java producer/consumer | Application sending and reading events | JVM, dependencies, threads, timeouts, exceptions, resource lifecycle |
| Broker | Process serving clients and managing partition data | Process, network sockets, CPU, heap, disk, page cache |
| Listener | Broker endpoint accepting connections | IP, DNS, port, TCP, TLS, SASL |
| Topic | Logical name of an event stream | Schema, retention, data classification |
| Partition | Ordered log unit and unit of load distribution | Append-only log, offset, parallelism, ordering |
| Replica | Copy of a partition on another broker | Replication, failure, durability, network bandwidth |
| Leader/follower | Replica roles in read/write and replication | Coordination, failover, consistency |
| Consumer group | Group of consumers sharing partition reads | Concurrency, assignment, rebalancing, offset commit |
| KRaft controller quorum | Manages cluster metadata | Quorum, consensus, failure tolerance |

A typical event sending and receiving flow:

```mermaid
flowchart LR
    A[Java application] -->|Kafka protocol over TCP| B[Broker listener]
    B --> C[Partition leader log]
    C -->|replication| D[Follower replicas]
    C -->|fetch by offset| E[Consumer group]
    E --> F[Application processing]
    F -->|commit offset| E
```

The producer creates a record, selects a topic, and optionally provides a key. The partitioner determines the target partition. The client sends the request to the leader broker of that partition. The broker appends the record to the log and responds according to the acknowledgment configuration. Followers replicate the data. Consumers in a group fetch records by offset, process them, and commit offsets according to the application's strategy.

An offset is the record's position within a partition, not a cluster-wide sequence number. Two partitions can both have offset `10`, representing two independent positions. A consumer group divides partitions among consumers; normally a partition is assigned to at most one consumer within the same group at a time, while different groups can read independently.

## 6. Lab Environment Preparation Checklist

Before starting the Kafka hands-on labs, check the following items and record the results:

| Item | How to Check | Expected Result |
|---|---|---|
| Java runtime | `java -version` | Displays a Java version matching project requirements |
| Java compiler | `javac -version` | Compiler available if building source code is needed |
| Build tool | `./mvnw -version` or `./gradlew --version` | Wrapper runs and picks up the right JDK |
| DNS | `Resolve-DnsName <broker-host>` or `getent hosts <broker-host>` | Broker hostname resolves |
| TCP endpoint | `Test-NetConnection <broker-host> -Port <port>` or `nc -vz <broker-host> <port>` | TCP connection can be established |
| Kafka listener | Use appropriate Kafka CLI/client for the lab | Client receives metadata and communicates with the broker |
| Storage | Check volume/data directory free space per environment | Sufficient space for logs, replicas, and growth |
| Time | Check clock synchronization of host/VM/container host | Clocks do not drift abnormally |

Do not put passwords, tokens, private keys, or truststore contents into shared documents. When a lab uses TLS/SASL, test the connection only after receiving configurations and credentials from a securely managed source.

### Isolating Errors by Layer

When an application fails to send events, work from the lowest layer upward:

1. **Runtime:** Does the application start, is it using the right JDK, and are there any heap/thread errors?
2. **Name resolution:** Does the hostname in the configuration resolve properly from the client's actual runtime environment?
3. **Transport:** Can the client open a TCP connection to the listener?
4. **Security:** Do the TLS handshake, SASL authentication, and ACL authorization succeed?
5. **Kafka metadata:** Does the client receive metadata and reach the partition leader?
6. **Producer semantics:** Are the key, serializer, timeout, retry, `acks`, and idempotence set as required?
7. **Consumer semantics:** Are the group, partition assignment, offset commit, retry, and error message handling working properly?

Categorizing errors by layer prevents randomly changing multiple settings at once. For example, a DNS error is not fixed by increasing producer retries; an ACL error is not fixed by opening more ports.

## 7. Self-Check Questions

1. Why might `java -version` succeed while `javac -version` fails indicate an incomplete development environment?
2. What does a successful TCP connection to a Kafka port prove, and what does it not prove?
3. Why should a client running inside a container not use `localhost` by default to reach a broker in another container?
4. What role does the page cache play in the path of data from an application down to a storage device?
5. Why is an append-only log well suited to Kafka's record storage model?
6. If a leader broker has written a record but the response is lost, what situation might the producer encounter when retrying?
7. Does a replication factor of 3 automatically guarantee the cluster can always keep accepting writes when one broker fails? Why or why not?
8. Why does Kafka guarantee ordering within a partition but not global ordering across partitions?
9. If a consumer executes a database side effect and crashes before committing its offset, what can happen?
10. When troubleshooting connection failures, why is it important to distinguish DNS, TCP, TLS, SASL, and ACL?

## Conclusion

Java provides the execution environment for brokers and clients; networking carries requests between processes; the storage system persists logs so consumers can read and recover; distributed mechanisms coordinate multiple brokers to distribute data and tolerate faults. Understanding the boundaries of each layer enables you to prepare lab environments intentionally, read Kafka configurations more accurately, and diagnose incidents based on evidence.
