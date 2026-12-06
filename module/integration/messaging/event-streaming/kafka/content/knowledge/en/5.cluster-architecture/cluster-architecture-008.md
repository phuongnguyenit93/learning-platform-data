# Request handler, network thread, and request processing

Whenever a Java/Spring application sends a request to Apache Kafka, the broker must receive data over a socket, decode the protocol, pass the request to the appropriate processing thread, perform operations on logs or metadata, and then send a response back to the client. Kafka divides this work into separate network and request-processing layers so it can serve many concurrent connections without letting a business operation occupy socket read/write threads.

Understanding the request path helps you explain latency, identify bottlenecks between network threads and request handlers, configure brokers appropriately, and diagnose timeout or overload errors. This lesson situates this process within modern Kafka cluster architecture using KRaft, while connecting it to producers, consumers, and Spring Kafka.

## 1. Learning objectives

After this lesson, you can:

- Distinguish the duties of Acceptor, network processor, request channel, and request handler.
- Describe the lifecycle of a request from the client socket until the broker returns a response.
- Explain at a high level how brokers process Produce, Fetch, Metadata, consumer group, and Admin API requests.
- Understand why some requests must wait for replication, data, or other conditions before returning a response.
- Distinguish latency caused by networking, queuing, local processing, and waiting on remote components.
- Read metrics related to the request queue, network processors, and request handlers.
- Know how to weigh num.network.threads, num.io.threads, and request limits when tuning brokers.

## 2. Components involved in request processing

The Kafka broker uses an asynchronous processing model. The class names below are representative components in Kafka's implementation; internal details may vary across versions, yet the responsibility boundaries remain useful for understanding the system.

| Component | Duty | Typical work |
|---|---|---|
| Acceptor | Accepts new TCP connections on a listener | Accepts sockets and registers connections with a network processor |
| Network processor | Reads requests and writes responses over sockets | Uses non-blocking I/O, manages multiple connections |
| RequestChannel | Transfers requests and responses between the network layer and processing layer | Request/response queues and information about the processor owning the connection |
| Request handler | Processes API requests on the broker side | Validates requests, invokes ReplicaManager, coordinators, or administrative components |
| API handler | Executes the logic of each Kafka API | Produce, Fetch, Metadata, JoinGroup, Heartbeat, Admin API... |

In Kafka's source code, you may encounter names such as SocketServer, Acceptor, Processor, RequestChannel, KafkaRequestHandler, and KafkaApis. These names are helpful when reading logs, stack traces, or source code of a specific version.

### 2.1. Distinguishing network threads and request handler threads

**Network threads** are responsible for network communication: receiving bytes from sockets, assembling them into request frames, placing requests into the processing queue, receiving responses, and writing bytes back to sockets. Network processors typically use Java NIO selectors to monitor multiple sockets without needing a dedicated thread per connection.

**Request handler threads** pick up requests received by the network layer and execute API logic. For example, a handler validates a Produce request, invokes the replica manager to append records to a partition log, or handles a Fetch from a partition. Some operations may wait on disk, replication, quotas, or data conditions.

The two thread pools have different purposes. If a network thread had to execute all storage logic, one slow request could affect reading data from many other connections. If a request handler had to read and write sockets itself, business logic would be mixed with connection management. Layer separation helps the broker coordinate load better.

### 2.2. Processing flow overview

~~~mermaid
flowchart TB
    C["Kafka client<br/>Producer / Consumer / AdminClient"]
    S["TCP socket<br/>Broker listener"]
    A["Acceptor"]
    N["Network processor<br/>Read and write sockets"]
    Q["RequestChannel<br/>Request queue"]
    H["KafkaRequestHandler<br/>Request handler pool"]
    API["Kafka API logic<br/>KafkaApis"]
    R["ReplicaManager / GroupCoordinator /<br/>TransactionCoordinator / Metadata"]
    QR["Response queue"]
    W["Network processor<br/>Write response"]
    C2["Kafka client receives response"]

    C --> S --> A --> N --> Q --> H --> API --> R
    R --> API --> QR --> W --> C2
~~~

The diagram depicts the logical path. In practice, some processing completes immediately inside the handler, while some completes via callbacks after asynchronous conditions are satisfied. Responses are still sent back over the exact client connection via the processor managing that connection.

## 3. Lifecycle of a request

A Kafka request has a header and a body per the Kafka protocol. The header contains information such as API key, API version, correlation ID, and client ID. The correlation ID helps the client match a response to its corresponding request when multiple requests are in flight on the same connection.

Processing can be divided into the following steps.

### Step 1: Client opens a connection to the broker

A producer, consumer, or AdminClient initiates a connection to a bootstrap server address. After fetching metadata, the client can connect directly to the broker leader of the partition it needs to access.

The broker accepts connections through the appropriate listener. Listener and advertised listener configurations must ensure the broker address received by the client can resolve DNS and be reached from the client's network. If bootstrapping succeeds but the advertised address is unreachable, errors typically appear at the stage of connecting to the target broker.

### Step 2: Acceptor accepts the socket

The Acceptor listens for new connections and accepts sockets. It registers the connection with a network processor so the processor manages subsequent read/write events.

The Acceptor does not perform Produce or Fetch logic. Its primary duty is bringing new connections into the network processing system.

### Step 3: Network processor reads data

The network processor uses a selector to monitor multiple sockets. When a socket has data, the processor reads bytes, determines the frame size, and collects enough data for a full request. Request size must stay within protocol and broker configuration limits.

At the connection layer, Kafka also performs steps required for TLS or SASL if the listener is configured with security. Authentication is typically tied to the handshake or connection state; API access authorization checks are performed according to the operation type and authenticated principal.

### Step 4: Request is placed into RequestChannel

After decoding the request at the protocol level, the network processor creates a request object along with connection metadata and places it into RequestChannel's request queue.

Information about the originating processor is retained so the response can later return to the right connection. RequestChannel is the exchange boundary between the network layer and the request handler pool.

If the request queue is full, the network layer may block when trying to enqueue more requests. This is a backpressure mechanism: the broker limits accepting additional work when the downstream processing layer cannot keep up.

### Step 5: Request handler dequeues request and invokes API logic

A request handler thread takes a request from the queue, identifies the corresponding API, and dispatches it to the appropriate handler. Before or while executing the operation, the broker may:

- Validate the API version and request structure.
- Check the principal, ACLs, and permissions to perform the operation.
- Check size limits, broker state, and partition metadata.
- Enforce quotas for the client or user.
- Call ReplicaManager, GroupCoordinator, TransactionCoordinator, or the corresponding administrative component.
- Produce an appropriate protocol error if the request is invalid or the broker cannot execute it.

Not every request needs disk access. Metadata requests can be served from the metadata cache. Produce and Fetch typically involve partition logs. Consumer group requests are routed to the corresponding coordinator logic.

### Step 6: Processing can complete immediately or asynchronously

Some APIs return results quickly after checking local state. Some APIs must wait on other conditions.

For example, for a Produce request using acks=all, the broker leader may append records to the log and then wait for replicas in the ISR to meet acknowledgment conditions before returning an ACK. If the producer uses acks=1, the response can be returned after the leader confirms local append per Kafka's semantics. With acks=0, the producer does not wait for a response from the broker.

A Fetch request may have to wait for enough data or until fetch.max.wait.ms expires when the consumer sets fetch.min.bytes. Kafka uses a delayed operation mechanism to handle such waiting cases. A request handler does not necessarily keep a thread busy for the entire wait duration; the response can be completed later via callbacks or an appropriate wakeup mechanism.

### Step 7: Response is returned to the network layer

When the result is ready, the broker builds a response containing the correlation ID and data or an error code. The response is placed into the response queue associated with the network processor managing the original connection.

The network processor retrieves the response, encodes it into a frame per the Kafka protocol, and writes bytes back to the socket. If the socket is not ready to write everything at once, the remainder is kept to be sent when a writable event occurs.

### Step 8: Client receives and handles the response

The client matches the response to the request by correlation ID. Depending on the response type, the client may complete a future, update metadata, retry, refresh group state, or report an error to the application.

If the client times out or the connection drops before receiving the response, the business outcome may be uncertain. For instance, the broker may have appended the record while the ACK failed to reach the producer. Therefore, retries should be designed together with an idempotent producer, transactions, or application-level deduplication mechanisms.

## 4. Examples of processing common request types

Every Kafka API passes through the same network ingestion architecture, but the business processing differs.

### 4.1. Produce request

Suppose Order Service sends OrderCreated to topic orders.

1. Producer selects the partition based on key or partitioner.
2. Client uses metadata to locate the partition's broker leader.
3. Producer sends a Produce request to the broker leader.
4. Network processor reads the request and places it into RequestChannel.
5. Request handler validates permissions, topic, partition, configurations, and write conditions.
6. ReplicaManager coordinates appending records to the partition log and replicating per configuration.
7. Once ACK conditions are met, the broker generates a response for the producer.

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant N as Network processor
    participant H as Request handler
    participant R as ReplicaManager
    participant F as Follower replica

    P->>N: Produce request
    N->>H: RequestChannel
    H->>R: Validate and append
    R->>F: Replicate record
    F-->>R: Replica fetch / catch up log
    R-->>H: ACK condition satisfied
    H-->>N: Produce response
    N-->>P: ACK or error
~~~

If the broker receives a request for a partition it no longer leads, the client may receive an error such as NOT_LEADER_OR_FOLLOWER and refresh metadata. The client will retry to the new leader per its retry and timeout policies.

With acks=all, the broker must wait for the corresponding ISR conditions. If ISR is below min.insync.replicas, the broker may reject the write to preserve the configured safety level. This can cause producers to receive errors when the cluster is degraded.

### 4.2. Fetch request

Consumers send Fetch requests to read records from assigned partitions.

1. Consumer determines the broker serving the partition based on metadata.
2. Network processor receives the request.
3. Request handler invokes the broker's fetch logic and reads matching data from the log.
4. If data satisfies fetch conditions, the broker returns records and offsets.
5. If there is not yet enough data per fetch.min.bytes, the request can wait until data arrives or the configured wait time expires.
6. Consumer processes records and commits offsets according to application strategy.

A Fetch response does not mean records have been business-processed. Reading records and committing offsets are two separate activities. If the application processes successfully but fails before committing, records can be read again.

### 4.3. Metadata request

Clients need to know current brokers, topics, partitions, and leaders. Metadata requests are typically served from the metadata held by the broker.

When metadata changes, clients can refresh metadata periodically or after errors indicating that leaders/partitions have changed. Metadata requests do not need the controller to process every individual query like a data write; brokers can respond from their updated metadata state.

### 4.4. Consumer group requests

Requests such as JoinGroup, SyncGroup, Heartbeat, and OffsetCommit are handled by the broker holding the group coordinator role for the corresponding consumer group.

The group coordinator manages membership, generation, heartbeats, rebalances, and offset commits. This is a broker role, not the KRaft controller leader. If the coordinator changes, consumers must discover the new coordinator and rejoin the group workflow per the protocol.

### 4.5. Admin API and metadata control

AdminClient sends administrative requests such as creating topics, describing topics, changing configurations, or reassigning partitions. Depending on the API and Kafka version, the broker can handle them locally or forward requests to the authoritative controller.

In KRaft, the controller quorum is responsible for committing metadata changes. The broker-side request handler is the layer accepting APIs from clients; the controller is the component coordinating and persisting metadata state. The two roles are related yet distinct.

## 5. Request handlers and asynchronous waiting mechanisms

A request handler does not always execute all work and return a response within a single synchronous execution block.

Kafka has operations that must wait for conditions occurring after the request is received. For example:

- Produce requests waiting for replica acknowledgments per acks level.
- Fetch requests waiting for sufficient data or wait-time expiration.
- Certain group or transaction operations waiting for coordinator state changes.
- Quota-throttled requests needing to delay responses for the throttle duration.

Kafka uses delayed operations/purgatory and callbacks to track these conditions. Once the condition is met or the timer expires, the response is completed and placed on the outbound path to the client.

Remember that request lifetime does not necessarily equal the duration a request handler thread is occupied. If a request waits on replication for some time, do not conclude that all of that time was CPU time of the request handler. Break down the components of request time.

## 6. Where does the KRaft controller fit in this process?

Broker request handlers serve client APIs and invoke the appropriate components. The KRaft controller quorum maintains cluster metadata using the metadata log and Raft.

For normal Produce or Fetch, requests go to the broker serving the partition; the controller does not sit in the path of each record. When metadata changes occur—such as creating topics, changing assignments, or electing new partition leaders—the controller participates in coordinating and committing the corresponding state.

Three layers can be distinguished:

| Layer | Components | Responsibility |
|---|---|---|
| Network layer | Acceptor, network processor | Receives and sends data over sockets |
| Broker request layer | RequestChannel, request handler, API logic | Processes Kafka protocol requests and calls broker logic |
| Cluster control plane | KRaft controller quorum | Manages metadata and coordinates cluster changes |

This layering helps isolate failures. If clients cannot open a TCP connection, check listeners, DNS, firewalls, and the network layer. If connections work but the request queue grows, check request handlers and broker resources. If brokers return leader or metadata errors, check partition states and the controller.

## 7. Thread and queue configuration on the broker

Several broker configurations directly affect the capacity to accept and process requests. Property names and defaults may vary by version or deployment; verify against documentation for your exact Kafka version.

| Configuration | Role | When to consider tuning |
|---|---|---|
| num.network.threads | Number of threads serving network request reception and response sending | When network processors are busy due to many connections, TLS, or network traffic |
| num.io.threads | Number of threads processing requests; work may include disk I/O | When the request handler pool is frequently busy and CPU/disk resources still have headroom |
| queued.max.requests | Limit on queued requests before network threads block | When controlling request backlog and backpressure |
| socket.request.max.bytes | Maximum request size accepted by the broker | When controlling oversized requests and aligning with actual payloads |

Illustrative configuration in server.properties:

~~~properties
num.network.threads=4
num.io.threads=12
queued.max.requests=500
socket.request.max.bytes=104857600
~~~

The values above only illustrate syntax. Do not copy verbatim into production without measuring load, CPU, disk throughput, network, and actual request sizes.

### 7.1. When to increase network threads?

Consider increasing num.network.threads when network processors are consistently busy, connection counts and request rates are high, or TLS/network processing overhead is substantial. Check network processor idle metrics and CPU before increasing.

Adding too many threads can increase context switching and CPU contention. If the actual bottleneck is in request handlers or disk, increasing network threads will not solve the problem.

### 7.2. When to increase request handler threads?

Consider increasing num.io.threads when the request handler pool is consistently busy while CPU, disk I/O, and related resources still have spare capacity. Request handlers may perform CPU work, invoke broker components, and wait on some I/O operations; therefore, inspect which request types are consuming time.

If disks are already saturated, increasing handlers can cause more requests to contend for I/O and worsen latency. Before increasing threads, check storage latency, page cache, CPU, partition distribution, and request mix.

### 7.3. Why shouldn't you only increase the request queue?

A larger queue can absorb a short burst of load, but it does not increase the broker's sustained processing rate. If the incoming request rate exceeds the handler processing rate for an extended period, the queue will keep growing and latency will grow with it.

Queue limits are part of backpressure. Find why handlers cannot keep up: CPU, disk, network, quotas, replication, partition count, batch size, or downstream bottlenecks. Increasing the queue without addressing the root cause only makes requests wait longer before timing out.

## 8. Reading metrics to find bottlenecks

When an application reports Kafka slowness, break down request time into components instead of looking only at total latency.

Request metrics are typically broken down into:

| Metric | General meaning | Signs to investigate |
|---|---|---|
| RequestQueueTimeMs | Time a request sits in the request queue before being processed | Growing queue time may indicate handlers cannot keep up |
| LocalTimeMs | Local broker-side processing time | Increases may relate to CPU, disk, or broker logic |
| RemoteTimeMs | Time waiting on processing or conditions at remote components | Increases may relate to replication or inter-node coordination |
| ResponseQueueTimeMs | Time a response waits for the network layer to send it | Increases may indicate network processor or socket congestion |
| ResponseSendTimeMs | Time to send the response over the network | Increases may relate to bandwidth, sockets, or slow-reading clients |
| TotalTimeMs | Total broker-side request time per the corresponding measurement | Used alongside component metrics to find the largest contributor |

Metric names, measurement scopes, and export formats may vary by version, request type, and monitoring system. Verify JMX or metric exporter outputs against your Kafka version's documentation.

Useful overview metrics to watch:

- RequestQueueSize: number of requests waiting to be processed.
- RequestHandlerAvgIdlePercent: average idle percentage of the request handler pool.
- NetworkProcessorAvgIdlePercent: average idle percentage of network processors.
- Request rate, request size, error rate, and latency by API key.
- Connection counts, network bytes in/out, and request throttling.
- Disk latency, CPU utilization, page cache, and replication lag.

Some interpretations:

- High request queue time, low request handler idle: the handler pool may be overloaded.
- Low network processor idle, high response send time: check network, sockets, TLS, and client read speed.
- High local processing time: check CPU, storage, partition count, request size, and API type.
- Rising remote wait on Produce acks=all: check ISR, follower lag, and replication networking.
- Normal broker request latency yet producer timeouts: check client network, DNS, advertised listeners, timeouts, and whether the client is connecting to the right leader.

Do not draw conclusions from a single metric alone. Correlate by broker, listener, request type, partition, and error timestamps.

## 9. Causes of slow or failed requests

### 9.1. Overloaded request handler pool

Many concurrent requests or certain CPU/disk-heavy request types can keep the handler pool busy. The request queue grows, RequestQueueTimeMs rises, and clients begin timing out.

Investigation steps:

- Inspect request rate and which request types are surging.
- Correlate RequestHandlerAvgIdlePercent, request queue, and CPU.
- Check disk latency and the number of partitions served.
- Determine whether one broker or one partition leader is hot.
- Check whether clients are sending overly small batches or too many individual requests.

### 9.2. Network processor or network congestion

Network threads can become busy when connection counts, request rates, TLS overhead, or large responses surge. The network path between client and broker can also experience packet loss, retransmissions, low bandwidth, or high latency.

Investigation steps:

- Check NetworkProcessorAvgIdlePercent.
- Measure latency and throughput between clients and each broker.
- Check listeners, DNS, firewalls, TLS, and advertised listeners.
- Monitor connection counts and response sizes.
- Check whether clients are reading responses slowly or holding too many unnecessary connections.

### 9.3. Disk I/O or page cache pressure

Both Produce and Fetch can be impacted by storage. Brokers write logs, read segments, and maintain indexes; if disk latency is high or page cache is starved, local request processing can increase.

Investigation steps:

- Monitor disk utilization, IOPS, throughput, and latency.
- Check free space and log segment growth.
- Check whether partitions are unevenly distributed across brokers.
- Evaluate retention, compaction, and concurrent read/write workloads.

### 9.4. Replication increasing ACK time

With acks=all, producers must wait for acknowledgment conditions from the ISR. If followers are slow, the replication network is weak, or follower brokers are overloaded, Produce responses can be slow even though the leader already received the record.

Investigation steps:

- Check ISR and under-replicated partitions.
- Compare leader and follower network and disk metrics.
- Check racks or failure zones with high latency.
- Confirm whether min.insync.replicas and replication factor align with targets.

### 9.5. Quotas or invalid requests

Brokers can enforce per-user/client quotas to protect the cluster. Throttled requests may wait before the client is allowed to proceed. Requests with invalid API versions, nonexistent topics, missing permissions, leaderless partitions, or oversized payloads can also return errors.

Investigation steps:

- Read error codes and response throttle time.
- Check ACLs, principals, and quotas.
- Check topic/partition metadata and API version compatibility.
- Compare record/batch sizes against broker and client limits.

### 9.6. Client times out even though the broker processed the request

A timeout only indicates that the client did not receive a response within the allowed window. It does not prove the request was not executed.

For example, the broker may append a record successfully and then the response is lost due to a dropped connection. A producer retry could resend the same business operation. Use an idempotent producer and design idempotent consumers to handle ambiguous outcomes.

## 10. Interaction with producers and consumers in Java/Spring Kafka

A Spring Kafka application does not directly manage broker request handler threads. The application configures clients, sends records, or fetches records; the broker decides how to ingest and process requests.

Several client settings influence broker load:

- Producer batch.size and linger.ms help batch records together, reducing small requests for suitable workloads.
- Producer compression.type reduces network bytes and log storage at the cost of compression/decompression CPU.
- Producer max.request.size limits client-side request size; the broker also enforces its own limits.
- Producer request.timeout.ms defines how long the client waits for a request response.
- Consumer fetch.min.bytes, fetch.max.wait.ms, and max.partition.fetch.bytes affect how consumers request data.
- Consumer max.poll.records limits the number of records returned per poll at the consumer API layer; it is not a size limit on a single Kafka Fetch request.

Example Spring Boot configuration:

~~~yaml
spring:
  kafka:
    bootstrap-servers:
      - kafka-1.example.internal:9092
      - kafka-2.example.internal:9092
    producer:
      acks: all
      batch-size: 32768
      properties:
        linger.ms: 5
        compression.type: lz4
        enable.idempotence: true
        request.timeout.ms: 30000
    consumer:
      group-id: order-projection
      enable-auto-commit: false
      properties:
        fetch.min.bytes: 1
        fetch.max.wait.ms: 500
~~~

Values are illustrative only. They must be verified against the Kafka client/Spring Kafka version, record sizes, target latency, and real workload. Increasing linger.ms can improve batching at the cost of longer pre-send wait time. Increasing fetch.min.bytes can improve batch efficiency at high traffic while increasing latency during low traffic.

Do not attempt to fix an overloaded broker solely by raising client timeouts. Longer timeouts may reduce observed errors in the short term, yet do not increase processing capacity and can keep requests backed up even longer.

## 11. Metric-driven diagnostic example

Suppose a producer writes events to topic orders and latency suddenly spikes from 20 ms to 800 ms. You collect the following signals:

| Signal | State |
|---|---|
| RequestQueueTimeMs | Spiked sharply on broker 2 |
| RequestHandlerAvgIdlePercent | Near 0 on broker 2 |
| NetworkProcessorAvgIdlePercent | Still high |
| Disk latency | High on broker 2 |
| ISR | Some partitions show follower lag |
| Producer request timeout | Increasing |

A reasonable assessment is that network processors are not the primary bottleneck. Request handlers are busy and disk latency is high on broker 2; follower lag can also lengthen ACK times for partitions with involved leaders or replicas.

Troubleshooting procedure:

1. Identify partition leaders and replicas residing on broker 2.
2. Check disk utilization, I/O latency, free space, and compaction/retention workloads.
3. Check request rate, batch sizes, and partition distribution to identify hot brokers or partitions.
4. Check replication lag and networking between leaders/followers.
5. After fixing the root cause, re-check queue time, handler idle, disk latency, and producer latency.
6. Only consider increasing num.io.threads if evidence shows handler concurrency is the limit and CPU/disk still have sufficient headroom.

If instead NetworkProcessorAvgIdlePercent is low, response send time is high, and request queue time is low, investigation should focus on network processors, sockets, TLS, or client response-reading speed.

## 12. Principles for optimizing the request path

1. **Measure before changing thread counts.** Determine whether time is spent in the network, request queue, local processing, or waiting on replication.
2. **Keep requests moderately sized.** Batch records sensibly; avoid sending excessive tiny requests or huge payloads.
3. **Balance partitions and leaders.** One hot broker can raise request latency even when total cluster resources still have headroom.
4. **Ensure storage and network have adequate capacity.** Request handlers cannot compensate for saturated disks or links.
5. **Use quotas intentionally.** Quotas prevent one client from monopolizing resources, though throttling must be monitored and thresholds set appropriately.
6. **Keep request queues bounded.** Queues are buffers and backpressure mechanisms, not extra processing capacity.
7. **Configure clients compatibly.** Batching, compression, timeouts, and fetch settings must match the broker and application SLAs.
8. **Test failure scenarios.** Simulate slow brokers, follower lag, slow-reading clients, network interruptions, and request timeouts to verify retry behavior.

## 13. Hands-on broker observation

When you have access to a Kafka environment, pick one broker and follow these steps:

1. Identify the listener the application connects to and verify the advertised address is reachable from the client environment.
2. Send a controlled, small volume of Produce/Fetch traffic and observe the request rate.
3. Monitor request queue size, RequestQueueTimeMs, RequestHandlerAvgIdlePercent, and NetworkProcessorAvgIdlePercent.
4. Compare LocalTimeMs, RemoteTimeMs, and response timings across request types.
5. Gradually increase load in a test environment and record when the queue begins to grow.
6. Stop a test follower to observe ISR, replication, and Produce latency with acks=all.
7. Restore the follower and verify ISR and latency return to normal.

Do not run broker-failure experiments on a production cluster without an operational plan and proper blast-radius controls. The goal of this exercise is to link metrics with each segment of the request path.

## 14. Common misconceptions

- **Assuming network threads execute all business logic:** network processors manage sockets and move requests/responses; request handlers execute API logic.
- **Assuming each client connection gets its own request handler thread:** Kafka uses network processors to manage many connections and a request handler pool to process queued requests.
- **Assuming increasing network threads always makes the broker faster:** if the bottleneck is handlers, disk, or replication, adding network threads will not resolve it.
- **Assuming a larger request queue means higher throughput:** a larger queue only allows more pending requests; it can raise latency and timeouts.
- **Assuming handler threads must wait synchronously for every response:** some requests are completed asynchronously once replication, data, or other conditions become ready.
- **Assuming a timeout means the record was not written:** the broker may have processed the request while the response failed to reach the client.
- **Assuming the controller processes every Produce request:** brokers serve normal Produce/Fetch requests; the KRaft controller manages metadata and cluster state changes.

## 15. Self-check

**Question 1.** How do network processors and request handlers differ?

**Answer:** Network processors read/write sockets and transfer requests/responses. Request handlers process Kafka API logic such as Produce, Fetch, group, or Admin requests.

**Question 2.** What is RequestChannel used for?

**Answer:** It is the channel exchanging requests and responses between the network layer and the request handler pool, while preserving metadata so responses return to the right processor/connection.

**Question 3.** Why can a growing request queue cause client timeouts?

**Answer:** Requests must wait longer before being picked up by a handler. If queue wait time plus processing time exceeds the client timeout, the client can time out even while the broker is still running.

**Question 4.** When a producer uses acks=all, what can lengthen response time?

**Answer:** The broker leader must wait for replicas in the ISR to satisfy acknowledgment conditions. Follower lag or slow replication networking can delay the response.

**Question 5.** If NetworkProcessorAvgIdlePercent is high but RequestHandlerAvgIdlePercent is near 0, what should you inspect first?

**Answer:** The request handler pool and the resources handlers use, such as CPU, disk I/O, request mix, partition distribution, and replication. Network processors do not appear to be the primary bottleneck.

**Question 6.** Should you increase queued.max.requests to fix overloaded request handlers?

**Answer:** Do not treat it as a root fix. A larger queue can absorb short bursts but does not increase processing speed; you must find why handlers cannot keep up.

**Question 7.** Does a client timeout prove a request was not executed by the broker?

**Answer:** No. The broker may have processed the request while the response was lost or arrived late. Applications need safe retries and idempotency.

---

When investigating Kafka latency, trace requests from the socket, network processor, request queue, and request handler through broker operations and responses. Pinpointing the exact waiting stage helps you choose the right metrics, adjust the right configurations, and avoid tuning threads or timeouts without evidence.
