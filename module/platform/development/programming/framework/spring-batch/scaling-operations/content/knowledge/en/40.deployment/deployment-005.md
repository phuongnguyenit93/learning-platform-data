# Service Discovery for Remote Workers

## 1. Deployment problem: workers change IPs on every scale event

A nightly Spring Batch job manages 32 logical partitions and dispatches work to eight workers on Kubernetes. When traffic spikes, workers scale up to 16; one node fails, and replacement Pods start with new IPs. The manager still holds yesterday's list `10.42.1.10, 10.42.1.11...` and keeps sending requests to dead addresses. The job never completes, even though healthy workers exist in the cluster.

The root cause is not `Partitioner`: it is **worker/service discovery failing when the deployment topology changes**.

**Service discovery** lets one component locate the right endpoint for a **logical service** instead of depending on a specific Pod or host IP. However, when deploying **Spring Batch remote chunking/remote partitioning over a broker**, you must distinguish two cases:

1. **Broker-mediated (common):** the manager publishes requests to the broker; workers actively connect to the broker and consume work. The manager does **not** look up individual worker IPs. Discovery is used mainly to locate **the broker, `JobRepository`, source/sink stores, and supporting endpoints**.
2. **Direct worker RPC (custom architecture):** the manager calls HTTP/gRPC directly on workers. Here the manager needs **Service discovery/LoadBalancer/registry** for workers, plus custom ownership, retry, fencing, and idempotency protocols.

**"Service Discovery for Remote Workers"** belongs to the **Deployment** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module's goal is scaling Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed models while measuring bottlenecks, ensuring thread safety, handling retry/restart, and operating within real resource limits.

> **Principle:** *discovery solves "where to call a service," not "who owns a logical partition, whether it committed, or whether it can be retried."* For broker-based communication, let workers **pull/consume** from a stable intermediary; never maintain a worker IP list on the manager when the protocol doesn't require it.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish **service discovery**, **routing**, **load balancing**, **work scheduling**, **lease/fencing**, and **restartability**.
2. Diagram the discovery topology for remote chunking, remote partitioning, and direct RPC.
3. Design Kubernetes DNS/Service/EndpointSlice configurations matching **outbound worker consumers**.
4. Know when to use `ClusterIP`, `headless Service`, `Spring Cloud DiscoveryClient`, Eureka/Consul, or broker cluster endpoints.
5. Deploy worker Pods with no hardcoded IPs, proper probes, graceful shutdown, and secrets/network policies.
6. Control DNS caching, connection recovery, broker advertised endpoints, readiness, and autoscaling.
7. Test rolling updates, scale-out, node failures, broker outages, and recovery without duplicate or lost business records.
8. Establish metrics/runbooks proving workers are discovered properly, execute the right partitions, and meet SLA.

## 2. Six concepts not to conflate

| Concept | Question it answers | What it does NOT guarantee |
| --- | --- | --- |
| **Service discovery** | Which endpoint represents the logical service? | Whether a worker is idle or the job gets processed |
| **Name resolution** | What IPs/records does a DNS name return? | Whether TCP is alive or the service is healthy |
| **Load balancing** | Which instance receives a connection/request? | Whether a partition executes only once |
| **Work scheduling/dispatch** | Which partition/chunk goes to whom, and when? | Whether the sink committed |
| **Ownership/lease/fencing** | Which worker generation is allowed to write? | Source manifest immutability if unmanaged |
| **Checkpoint/idempotency** | Can resume/replay happen without corrupting results? | Finding a new endpoint when a node is removed |

For example: DNS `batch-worker.svc.cluster.local` resolves to a stable Service IP, yet if **workers haven't subscribed to the queue**, nobody processes chunks. Conversely, with 20 healthy consumers connected to the broker and **no Service for worker Pods**, the job still runs fine as long as the broker endpoint is valid.

### 2.1. Two kinds of identity

```text
Service identity:
  rabbitmq-client.batch-platform.svc.cluster.local

Process/worker identity:
  Pod UID / worker generation / consumer tag / instance ID

Business work identity:
  (jobInstanceId, partitionName, manifestId)
  or (businessBatchId, chunkId/eventId)
```

Service identity stays stable as Pods churn. **Worker identity is unstable** across restarts. **Business work identity must stay stable across retries/restarts** for checkpoints and idempotency to hold. Never use Pod IPs or container IDs as business partition IDs.

### 2.2. Discovery is not a health check

An instance listed in a registry **may have just died**, a DNS record **may still be cached**, and a `Ready` Pod **may be unable to process business work** due to bad broker credentials or an exhausted connection pool. Evaluate three layers:

- **Known:** endpoint currently exists in DNS/registry.
- **Reachable/ready:** client can establish transport and the work-receiving component is active.
- **Productive:** worker actually completes transactions, emits results, and drives unique committed throughput.

A system with 12 `Running` Pods where `consumerCount=0` cannot be considered 12 active remote workers.

## 3. Default architecture: discovery through the broker

### 3.1. Remote chunking

```mermaid
flowchart LR
    M["Manager: ItemReader + chunk provider"]
    DNS["DNS / Service discovery"]
    B[("Broker requests/replies")]
    W1["Worker Pod A: consumer"]
    W2["Worker Pod B: consumer"]
    W3["Worker Pod C: consumer"]
    DB[("Business sink")]
    JR[("JobRepository")]

    M -->|"ChunkRequest"| B
    B -->|"deliver"| W1
    B -->|"deliver"| W2
    B -->|"deliver"| W3
    W1 --> DB
    W2 --> DB
    W3 --> DB
    W1 -->|"reply"| B
    W2 -->|"reply"| B
    W3 -->|"reply"| B
    B -->|"ChunkResponse"| M
    M -.->|"resolve broker"| DNS
    W1 -.->|"resolve broker"| DNS
    W2 -.->|"resolve broker"| DNS
    W3 -.->|"resolve broker"| DNS
    M --> JR
```

In Spring Batch **remote chunking**, the manager owns `ItemReader`, batches items into chunk requests, and dispatches them over middleware; workers consume chunks, process and write data, and send replies. Spring Batch docs describe workers as **message listeners**, not a fleet of HTTP servers the manager must invoke directly.

When using a competing-consumers broker queue:

- A new worker only needs to **connect to the broker and subscribe to the right queue**.
- When an old worker dies or scales in, broker/client connection recovery and redelivery handle transport recovery per protocol.
- The manager never maintains a Pod IP list.
- Load distribution depends on consumer concurrency, prefetch, worker speed, and broker behavior—**not** just Kubernetes Services.
- Durable queues and ACK/reply semantics form a separate contract; discovery does not replace them.

### 3.2. Remote partitioning

```mermaid
flowchart LR
    M["Manager PartitionStep"]
    P["Partitioner: frozen plan"]
    B[("Request queue / reply queue")]
    W1["Worker A: StepExecution"]
    W2["Worker B: StepExecution"]
    JR[("Shared JobRepository")]
    S[("Input source")]
    D[("Business sink")]

    M --> P
    P -->|"StepExecutionRequests"| B
    B --> W1
    B --> W2
    W1 <--> JR
    W2 <--> JR
    W1 --> S
    W2 --> S
    W1 --> D
    W2 --> D
    W1 -->|"Reply if used"| B
    W2 -->|"Reply if used"| B
    B -->|"Replies or manager polls JR"| M
    M <--> JR
```

In **remote partitioning**, the manager creates logical partitions and `StepExecution` records, while workers run the full step (reader/processor/writer). Depending on Spring Batch Integration setup, the manager uses **reply aggregation** or **`JobRepository` polling** to collect outcomes. Workers typically need access to **the same `JobRepository`/`JobExplorer`** as the manager, in addition to the broker and business source/sink.

| Remote chunking | Remote partitioning |
| --- | --- |
| Manager reads items and sends chunk payloads | Manager creates partition contexts; workers read directly |
| Workers receive item data via broker | Workers receive `StepExecution` requests/contexts |
| Manager needs reply correlation for chunk results | Manager tracks worker `StepExecution` via replies or polling |
| Broker may carry sensitive business payloads | Broker/context may also carry sensitive input references |
| Discovery locates broker and sink | Discovery locates broker, shared `JobRepository`, source, and sink |
| Manager doesn't call HTTP on each Pod | Also unnecessary when dispatching via broker |

**Do not confuse remote partitioning with a REST API directly picking Pods.** A custom HTTP-based `PartitionHandler` can do that, but that is a bespoke design—not a default Spring Batch requirement.

### 3.3. Local partitioning and parallel steps

Local `TaskExecutorPartitionHandler` uses threads within one JVM and **needs no service discovery between manager and workers**. However, the DB, NFS, object storage, and external APIs remain networked services. The same applies to parallel steps. Only remote/distributed workers need inter-process endpoint discovery and health signaling.

## 4. Start with an endpoint table, not a registry

Before picking Consul/Eureka/Kubernetes Services, list where each process must connect:

| Component | Manager needs | Worker needs | Sensible discovery mechanism |
| --- | --- | --- | --- |
| Broker request/reply | Yes | Yes | Kubernetes Service DNS or broker/client endpoints |
| JobRepository DB | Yes | Usually yes in remote partitioning; topology-dependent in chunking | Stable DB hostname/proxy/service, dedicated credentials |
| Source DB/file/object | Manager in chunking; worker in partitioning | By role | Stable source endpoint/version |
| Business sink DB/API | Topology-dependent | Usually yes | Service DNS/API gateway + TLS |
| Metrics/OTel collector | Yes | Yes | Stable telemetry Service |
| Worker HTTP/gRPC API | Only **custom direct RPC** | Runs server if present | Service DNS + load balancer or discovery client |
| Kubernetes API | Not needed for broker-mediated discovery | Not needed when using Service DNS | Only if running an API-based watcher/controller |
| Scheduler/lease store | If multi-manager/ownership | If using leases/fencing | Stable registry/DB + transactions |

**One stable URL for the broker is usually worth more than an application-maintained "worker registry."** On Kubernetes, Service DNS covers most endpoint lookup needs.

### 4.1. Separating control plane and data plane

- **Control plane:** Kubernetes API/EndpointSlices, Service Registry, scheduler, scaling controller, lease/leader election.
- **Data plane:** AMQP/JMS/Kafka/TCP connections, DB transactions, HTTP calls, business replies.
- **Application state:** `JobRepository`, partition manifest, business idempotency ledger.

If the Kubernetes API is briefly unreachable while DNS and existing broker connections stay alive, workers **can still process work**. If DNS resolves fine while the broker refuses connections, discovery **does not guarantee productivity**. If the broker is healthy while `JobRepository` drops, partition workers cannot checkpoint or complete properly.

## 5. Kubernetes Service discovery: DNS, ClusterIP, and headless

### 5.1. ClusterIP Service

A Kubernetes `ClusterIP` `Service` provides a stable in-cluster DNS name, for example:

```text
rabbitmq-client.batch-platform.svc.cluster.local
metrics-collector.observability.svc.cluster.local
business-db-proxy.data.svc.cluster.local
```

These are **illustrative names**, not pre-existing resources. `cluster.local` is the common default cluster domain; real clusters may configure another domain.

```text
Worker Pod            Service DNS                Pod/backend
  AMQP client  ---> rabbitmq-client.batch-platform.svc.cluster.local
       |                 (ClusterIP)  --------> RabbitMQ node/endpoints
```

Clients do not need to track hourly RabbitMQ node IPs. However:

- Resolving the Service DNS name usually returns a **ClusterIP**, not a list of consumer Pods.
- An already-open TCP connection **does not automatically fail over to another backend** when endpoints change. The client must detect failure and reconnect.
- Service load balancing selects endpoints for traffic/connections at the data plane; it does not schedule logical partitions.
- Backend readiness governs endpoint eligibility, yet **never proves business delivery completed**.

### 5.2. Headless Service

With `clusterIP: None`, DNS can return **individual Pod endpoint IPs** instead of a virtual ClusterIP. This helps StatefulSet peer discovery, cluster-aware protocols, or **custom direct routing**.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: batch-worker-headless
  namespace: batch-platform
spec:
  clusterIP: None
  selector:
    app: batch-worker
  ports:
    - name: http
      port: 8080
      targetPort: 8080
```

**Use this example only when workers genuinely expose HTTP port 8080 and a direct-discovery protocol needs Pod addresses.** In **broker-based remote chunking**, creating a headless worker Service will not make Spring Batch auto-distribute chunks to Pods. Each worker must still subscribe to the request queue.

With a headless Service, Pod selection, TTL, health checks, retries, session affinity, and routing policy **are not handled by Kubernetes proxying** as with a ClusterIP Service. If broker nodes in a StatefulSet need stable peer identities, separate the **headless peer-discovery Service** from the **client-facing Service** per broker operations—never point batch clients arbitrarily at internal peer addresses.

### 5.3. EndpointSlices and readiness

Kubernetes uses `EndpointSlice` to track endpoints attached to a Service, with conditions `ready`, `serving`, and `terminating`. Normally Service routing skips non-ready or terminating Pods; exceptions depend on proxy implementation and settings, particularly when every endpoint is terminating.

**Never manually edit controller-managed EndpointSlices** to "force a worker available." For direct HTTP Services, inspecting selectors, Pod readiness, and EndpointSlices helps diagnose missing endpoints. For broker-mediated consumers, **worker Pod readiness does not stop the broker from delivering messages** as long as the listener stays active and its outbound connection remains open.

### 5.4. Never use Pod IPs as long-lived identities

```text
Avoid:
WORKER_A_URL=http://10.244.1.37:8080
WORKER_B_URL=http://10.244.2.91:8080

Prefer for direct RPC:
WORKER_SERVICE_URL=http://batch-worker-api.batch-platform.svc.cluster.local:8080

Prefer for broker-mediated:
BROKER_HOST=rabbitmq-client.batch-platform.svc.cluster.local
```

Pod IPs are **ephemeral runtime attributes**. Replaced Pods receive new UIDs/IPs; hardcoding them in `JobParameters`, `ExecutionContext`, or manager configs breaks restarts and rollouts.

## 6. Sample deployment: workers actively connecting to the broker

Example **Kubernetes Deployment** for a Spring Boot worker using RabbitMQ over AMQP, exposing HTTP Actuator on a separate port for kubelet probes. This is an **illustrative config**; it assumes namespace `batch-platform`, Service `rabbitmq-client` offering AMQPS/TLS on port 5671, a repository DB hostname, and pre-provisioned Secrets.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: batch-worker
  namespace: batch-platform
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: batch-worker
  template:
    metadata:
      labels:
        app: batch-worker
        component: worker
    spec:
      terminationGracePeriodSeconds: 120
      containers:
        - name: worker
          image: registry.example.invalid/spring-batch-worker:1.0.0
          imagePullPolicy: IfNotPresent
          ports:
            - name: management
              containerPort: 8081
          env:
            - name: MANAGEMENT_SERVER_PORT
              value: "8081"
            - name: MANAGEMENT_ENDPOINT_HEALTH_PROBES_ENABLED
              value: "true"
            - name: SPRING_RABBITMQ_HOST
              value: "rabbitmq-client.batch-platform.svc.cluster.local"
            - name: SPRING_RABBITMQ_PORT
              value: "5671"
            - name: SPRING_RABBITMQ_SSL_ENABLED
              value: "true"
            - name: SPRING_RABBITMQ_USERNAME
              valueFrom:
                secretKeyRef:
                  name: worker-broker-auth
                  key: username
            - name: SPRING_RABBITMQ_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: worker-broker-auth
                  key: password
            - name: SPRING_DATASOURCE_URL
              value: "jdbc:postgresql://jobrepo-db.batch-platform.svc.cluster.local:5432/batchmeta"
            - name: SPRING_DATASOURCE_USERNAME
              valueFrom:
                secretKeyRef:
                  name: worker-job-repository-auth
                  key: username
            - name: SPRING_DATASOURCE_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: worker-job-repository-auth
                  key: password
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: management
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: management
            periodSeconds: 5
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: management
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: "500m"
              memory: 768Mi
            limits:
              cpu: "2"
              memory: 2Gi
```

### 6.1. What this sample does NOT do automatically

1. **No worker Service:** because workers are pure AMQP consumers, the manager needs no HTTP call to workers. The management port is for probes, not a business dispatch API.
2. **Does not auto-declare queues:** the app must configure RabbitMQ listeners, message converters, request/reply channels, and compatible Spring Batch Integration wiring.
3. **Does not create Secrets:** `worker-broker-auth` and `worker-job-repository-auth` must be provisioned per security policy. Never commit credentials to manifests.
4. **Does not configure the full trust chain:** AMQPS requires broker TLS with certificates matching the DNS name and JVM truststore/CA configuration. `ssl.enabled=true` alone does not verify chain/hostname validation.
5. **Does not configure the business DataSource:** `SPRING_DATASOURCE_URL` here points to the metadata repository. Readers/writers may require separate source/sink DataSources with distinct pools/budgets.
6. **Does not cap cluster-wide load:** having four Pods does not mean the DB can sustain four times each Pod's concurrency.
7. **Does not auto-drain broker consumers:** `terminationGracePeriodSeconds` only buys time before Pod kill; the app must handle `SIGTERM` and cleanly shut down listeners per protocol.
8. **Does not auto-prevent duplicate data:** consumer redelivery can occur on Pod death, lost replies, or network partitions.

The sample assumes the worker runs a **web server + Spring Boot Actuator** for HTTP probes. If running `spring.main.web-application-type=none`, those HTTP probes cannot work without another endpoint; use `exec`/gRPC probes or adjust configuration. Never deploy a probe targeting a non-existent endpoint and cause endless Pod restarts.

### 6.2. Do you need a Service for workers?

- **Unnecessary** for workers consuming broker queues via outbound connections.
- **Potentially needed** for custom worker HTTP/gRPC APIs or metrics scraping if your monitoring stack requires a Service.
- **Insufficient** if the manager still needs to confirm partition ownership and business completion.
- If creating a Service purely for metrics scraping, enforce network/RBAC rules and **never** accidentally expose management endpoints as a public LoadBalancer.

## 7. Spring Boot readiness/liveness: knowing a Pod is alive is not enough

Spring Boot Actuator exposes `/actuator/health/liveness` and `/actuator/health/readiness` health groups. On Kubernetes, these reflect `ApplicationAvailability` as configured. However, **HTTP service readiness** and **AMQP consumer readiness** are not automatically identical.

### 7.1. Three worker states to separate

```text
Process alive?             -> JVM/HTTP health is responding
Transport connected?       -> RabbitMQ client + listener containers are subscribed
Accept new business work?  -> not draining, has capacity, business dependencies healthy
```

A Kubernetes Pod with `Ready=true` may not yet have subscribed listeners; a Pod with `Ready=false` may **still keep consuming messages** because the broker does not route deliveries via EndpointSlice.

**Therefore:** if the policy is "unready = accept no work," you must **couple the readiness lifecycle to starting/stopping/pausing broker listener containers** or an explicit admission gate. Changing the Kubernetes Pod condition alone does not enforce it.

### 7.2. Liveness should not blindly depend on DB/broker

During a broker outage, failing **liveness on every worker** triggers rolling restart storms and prolongs recovery. Spring Boot explicitly advises against wiring external shared dependencies into liveness in ways that cause cascading failures.

Distinguish clearly:

- **Liveness:** has the process hit an unrecoverable internal state?
- **Readiness:** should this instance receive **traffic via its transport mechanism** right now?
- **Consumer health:** listener connected, active count, unacked/prefetch, processing throughput.
- **Business readiness:** are source/sink/job repository able to process items?
- **Drain state:** instance stopped accepting new work while finishing in-flight tasks.

A probe on a separate management port can still pass while the business listener is broken. Expose custom listener metrics/health to reflect true consumption capability, without turning every transient broker hiccup into a liveness failure.

### 7.3. Startup probe and cold starts

A Java worker must load classes, initialize connection pools, validate schemas, and subscribe to queues. `startupProbe` grants initialization headroom so liveness doesn't kill it prematurely. Still, **kubelet seeing startup complete does not prove the consumer is ready** if the probe only checks HTTP.

Log/meter these milestones:

```text
t_application_started
t_repository_connected
t_broker_connected
t_listener_subscribed
t_first_request_received
t_first_business_commit
```

This measures true **time-to-ready-consume** rather than just Pod Running time.

## 8. Spring AMQP/RabbitMQ: broker discovery vs. worker discovery

### 8.1. Stable connection path

```text
Manager/Worker:
  rabbitmq-client.batch-platform.svc.cluster.local:5671

RabbitMQ operator/cluster:
  node addresses, quorum replicas, inter-node communication
```

A broker cluster may expose a Service for **client traffic** while nodes use a headless Service for **peer discovery**. Never confuse Erlang inter-node distribution or headless peer endpoints with the endpoint meant for Spring Batch AMQP clients.

RabbitMQ clients typically bind **each connection to one broker node**. When a node dies, you need **connection recovery/reconnect to another node** per Spring AMQP/client config and network routing. A stable Service DNS **cannot rescue** a dead TCP connection if the client never reconnects.

### 8.2. Heartbeats and reconnection

RabbitMQ heartbeats detect certain half-open TCP connections faster than default TCP keepalives. Too low a value triggers false positives during GC pauses or network jitter; too high delays redelivery/recovery. Tune against latency SLOs, proxy idle timeouts, and real benchmarks.

On reconnect, verify:

1. Client re-resolves the endpoint per current policy.
2. TLS handshake/hostname/certificates validate cleanly.
3. Authentication/vhost/permissions succeed.
4. Queues, exchanges, and bindings exist or recover cleanly.
5. Consumers actually **resubscribe**—not merely an OPEN connection.
6. UnACKed messages follow broker redelivery semantics.
7. Manager reply consumers/correlation also recover.

### 8.3. Quorum/durability is a separate problem

Resolving the broker Service does not guarantee the broker retains **quorum** or that durable queues are writable. Service discovery never replaces HA design, durability, publisher confirms, consumer ACKs, and retention.

Never label a message `ACKed` as committed to the DB unless the application defines and tests the exact ACK boundary. When replies are lost after commit, an idempotent writer is mandatory.

## 9. Kafka: bootstrap DNS is not enough if advertised listeners are wrong

In Kafka topologies, clients connect to `bootstrap.servers`, fetch **metadata listing broker endpoints**, and then open connections to those advertised broker addresses.

```text
BOOTSTRAP DNS:
  kafka-bootstrap.batch-platform.svc.cluster.local:9093

Metadata broker endpoints (example):
  broker-0.kafka-headless.batch-platform.svc.cluster.local:9093
  broker-1.kafka-headless.batch-platform.svc.cluster.local:9093
  broker-2.kafka-headless.batch-platform.svc.cluster.local:9093
```

These names are **illustrative**, assuming a Kafka deployment properly configured with `advertised.listeners` and TLS. If bootstrap succeeds yet metadata advertises `localhost`, unroutable node IPs, or external-only hostnames, workers **cannot reach the brokers**.

Verify:

- `bootstrap.servers` lists valid seed endpoints, not a worker list.
- Every broker's `advertised.listeners` is reachable from **the worker's namespace/network zone**.
- Ports/`security.protocol`, SASL/TLS trust, and hostname verification align.
- Worker consumer group membership and partition assignments shift during scaling.
- Rebalances can replay records if offset and DB commits are not atomic.
- Kafka offsets preserve order **within one topic-partition**, not business ordering across multiple partitions.

**Never equate "discovery sees N workers" with "N Kafka partitions can process concurrently."** Useful active consumer tasks remain bounded by partition assignment and downstream throughput.

## 10. When is direct worker discovery needed?

Valid reasons exist for a system to **build custom** worker RPC:

- Workers expose an HTTP/gRPC operation the manager must invoke directly.
- Each worker owns a pinned resource/partition and must be located by owner.
- Stateful worker/shard affinity or service-mesh coordination is used.
- A legacy brokerless system already relies on a custom coordinator/dispatcher.
- A control-plane endpoint needs authenticated drain/health/diagnostics commands.

In these cases, service discovery becomes the **primary manager → worker path**. You must handle yourself:

- Picking an instance from a potentially stale list.
- Atomically claiming a logical partition.
- Bounding in-flight work, retries/backoff, and timeouts.
- Resolving ambiguous outcomes when a worker commits before the HTTP response is lost.
- Fencing stale worker generations when Pods are replaced.
- Never relying on random Kubernetes Service routing to maintain per-partition affinity.

### 10.1. ClusterIP for stateless HTTP RPC

```mermaid
flowchart LR
    M["Manager / direct dispatcher"]
    S["batch-worker-api ClusterIP"]
    W1["Worker API Pod A"]
    W2["Worker API Pod B"]
    DB[("Business state")]

    M -->|"POST logical work"| S
    S --> W1
    S --> W2
    W1 --> DB
    W2 --> DB
```

The Service routes traffic to eligible endpoints, **without knowing which worker already claimed a partition**. If an RPC retries onto another Pod, two workers can run the same logical work; enforce DB claims/leases/fencing and idempotency.

### 10.2. DiscoveryClient with Spring Cloud

Spring Cloud Commons offers `DiscoveryClient` with backends like Eureka/Consul; on Kubernetes, Service DNS works **without** deploying a second registry.

Example code that only **looks up candidate URIs** without dispatching:

```java
import java.net.URI;
import java.util.List;

import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.stereotype.Component;

@Component
public final class WorkerEndpointDirectory {

    private final DiscoveryClient discoveryClient;

    public WorkerEndpointDirectory(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    public List<URI> currentCandidates() {
        return discoveryClient.getInstances("batch-worker-api")
                .stream()
                .map(ServiceInstance::getUri)
                .toList();
    }
}
```

Requires a matching `DiscoveryClient` implementation on the classpath and registry/k8s discovery setup. This code does **not**:

- Filter for business-ready/healthy instances across every registry.
- Apply timeouts, circuit breakers, auth/TLS, or client retries.
- Elect a partition leader/owner.
- Persist dispatch state.
- Guarantee request idempotency.
- Execute the network call.

When Kubernetes Service DNS suffices, a `RestClient`/HTTP client targeting the **logical service URL** is simpler. Do not force every worker into a discovery registry just because `DiscoveryClient` is available if your messaging topology doesn't need it.

### 10.3. When to use Eureka/Consul?

| Environment | Typically suitable choice | Considerations |
| --- | --- | --- |
| Kubernetes, broker-consuming workers | K8s Service DNS for broker/DB, no worker registry | Fewer operational components |
| Kubernetes, HTTP/gRPC worker service | K8s Service/EndpointSlice, gateway/service mesh if present | Readiness/connection reuse |
| Multiple VMs/on-prem, direct RPC | Existing Consul/Eureka/registry | Health TTL, registration/deregistration |
| Cross-region/multi-cluster | DNS/Gateway/registry with topology-aware routing | Network partitions, latency, DR, and auth |
| Stateful shard workers | Registry + explicit shard ownership/fencing | Discovery never replaces consensus/leases |
| JMS/AMQP broker-mediated | Broker endpoints/durable queues | No Pod listing needed |

Any registry can return **stale instances** due to TTL or propagation lag. Clients must handle `connection refused`, `404 owner moved`, timeouts, and instances vanishing between lookup and call. **Never persist registry responses as a long-lived IP list.**

## 11. Ownership, leases, and fencing: the layer DNS cannot replace

This matters most when **direct RPC** or a remote worker can get network-partitioned after claiming a partition.

### 11.1. Stale worker scenario

```text
t0: Worker A claims partition-001, lease until t=60
t1: A suffers a network partition, still computing in its process
t2: Coordinator misses A, lease expires
t3: Worker B claims partition-001 and begins writing
t4: A's network recovers; A keeps writing assuming it still owns the partition
```

**Discovering "A is no longer Ready" cannot stop A.** Even lease expiration cannot stop A from issuing writes after its lease expires. Enforcing ownership requires a monotonically increasing **fencing token** checked at the **sink/commit boundary**.

### 11.2. Claim/lease pattern (design)

```text
logical_work_key = (jobInstanceId, partitionName, manifestId)

Atomic CLAIM:
  if work is unowned or old lease validly expired:
    increment fencingToken
    set ownerGeneration, leaseUntil, status=CLAIMED
    return new fencingToken to worker

WRITE:
  worker passes fencingToken with logical work key
  sink/side-effect authority rejects stale tokens
  business operation ID stays idempotent

COMPLETE:
  only valid owner token commits logical completion
  reconcile StepExecution + business sink + request result
```

This is **custom dispatcher pseudocode**, not a built-in Spring Batch API. Implementation requires atomicity, clock/time handling, authorization, and failure testing. Fencing at the lease store alone **is insufficient** if the sink never validates the token and still accepts stale writes.

### 11.3. JobRepository and partition identity

In Spring Batch remote partitioning:

- `JobInstance` derives from job name + identifying parameters.
- `StepExecution` and `ExecutionContext` describe the work partition.
- `partitionName → frozen input mapping` must stay stable across restarts.
- Worker generation/Pod IP must never be used as an identifying parameter to "distinguish runs."
- Framework metadata helps restarts, yet never creates an atomic transaction spanning every DB/API/broker.
- Completed partitions are normally skipped on restart under default config; external side effects still need reconciliation.

**Never alter `gridSize`/ranges/names for a restarting `JobInstance`** simply because autoscaling added Pods. Changing worker **capacity** is fine; changing **logical work mapping** is a breaking change.

## 12. Rolling updates: what to do when workers vanish

A Kubernetes Deployment creates and deletes Pods during rollouts or scale-ins. Typical milestones:

```text
1. Decision to terminate Pod
2. EndpointSlice marks terminating; inbound Service traffic shifts away
3. Kubelet runs preStop if defined, then sends SIGTERM
4. Application stops admitting new work per protocol
5. In-flight chunks/StepExecutions finish or halt/roll back safely
6. ACKs/replies/checkpoints/sink state reconcile
7. Pod exits before grace period expires, or receives SIGKILL
```

Exact ordering can shift due to node failures, probes, network partitions, and runtime graceful-shutdown behavior. **Not every Pod is guaranteed to execute `preStop`/`SIGTERM`**, such as during abrupt node death.

### 12.1. Readiness false does not stop broker deliveries

For AMQP consumer workers, Kubernetes **does not** automatically close broker listeners when a Pod turns unready. Application draining must:

1. Mark the instance **draining**, refusing new work per policy.
2. Stop/pause listener containers or throttle intake; confirm the broker stops delivering new requests.
3. Wait for in-flight chunks/partitions to finish within a bounded timeout.
4. Flush required replies/checkpoints; if unfinished, ensure safe retry/redelivery.
5. Close broker/DB connections and exit.
6. If timeout expires, accept the worker may be killed; restart/idempotency protects correctness.

**Never ACK a message prior to business commit just for a "smooth" rollout.** If a worker commits and loses its reply, retry/reconciliation is still mandatory.

### 12.2. Role of terminationGracePeriodSeconds

`terminationGracePeriodSeconds: 120` only sets Kubernetes' shutdown time budget; it **does not automatically tell the JVM/AMQP listener to wait 120 seconds**. Measure:

```text
P99 chunk processing + DB commit
+ reply/ACK/network flush budget
+ JVM close / metrics flush
<= termination grace period (with headroom)
```

If a partition runs for 20 minutes without mid-run checkpoints, 120 seconds cannot let it finish; design safe stop/restart procedures or choose smaller work units.

### 12.3. RollingUpdate and message schema compatibility

During a rollout, worker versions `v1` and `v2` may **consume from the same queue concurrently**. If `v2` emits a new message schema `v1` cannot parse, or writers alter semantics, poison messages, retry storms, and data corruption can follow.

Validate **backward/forward compatibility** for request/reply DTOs, serializers, database migrations, and `JobRepository` schemas. When mixed versions cannot coexist, use versioned queues/workflows, quiescence, or staged rollouts; never rely on `maxUnavailable=0` to solve incompatibility.

## 13. Autoscaling: worker count rises, but who claims the work?

Scaling a consumer Deployment from 4 to 12 Pods:

```text
HPA/KEDA -> Kubernetes creates Pods
          -> JVM startup + broker connect
          -> listener subscribes
          -> broker gains consumers
          -> work distributes per queue/consumer policy
```

The manager **does not need to refresh a worker IP list** in a broker-mediated topology. Still, scale-out only helps when:

- Enough pending work exists and consumer subscriptions are active.
- Broker/DB/APIs retain headroom.
- Per-worker prefetch/chunk concurrency stays within limits.
- Queue topology and worker permissions allow subscriptions.
- Networking/service discovery/connectivity works.
- Worker startup does not lag behind backlog age/SLA.

### 13.1. HPA, KEDA, and queue metrics

HPA can scale on CPU/custom metrics; **KEDA's RabbitMQ scaler** can scale on queue length/message rate depending on version/configuration.

However:

| Signal | What it knows | What it misses |
| --- | --- | --- |
| `queue_depth` | Ready/pending messages per backend | Unacked work or DB commit status |
| `oldest_message_age` | Longest wait time | Partition cost if one message points to a huge file |
| `consumer_count` | Consumers registered at broker | Whether each consumer is actually productive/unstalled |
| `pod_ready_count` | Pods reported Ready by Kubernetes | Active broker subscriptions |
| `completed_items/s` | Successful output | Downstream publish cost or loss |
| `db_pool_pending` | DB connection acquisition pressure | Source lag and skew |
| `retry/redelivery rate` | Transport/processing errors | Does not equal unique throughput |

**Never scale purely on queue length** when the business sink is already saturated. More consumers only drive more DB connections, locks, timeouts, and retries.

### 13.2. Scale-to-zero must be explicitly designed

When zero consumers exist:

- Request queues must be **durable** with appropriate retention.
- Manager reply/timeout contracts must tolerate cold-start delays.
- KEDA/Autoscaler must have access to queue metrics to scale from 0.
- After scale-up, workers must subscribe to the right queue—never confuse Pod Running with ready.
- Message TTLs must not expire before workers spin up.
- External work identities must persist across worker generations.

If workers **poll `JobRepository`** instead of consuming queues, or must maintain leases, scale-to-zero can strand jobs unless a controller wakes workers. Do not apply one rule blindly across all remote models.

## 14. Broker discovery across multiple AZs/regions

### 14.1. Connection endpoint list vs. single Service

Two common patterns:

1. **Client Service DNS**: one logical endpoint; TCP connections load-balance to broker nodes per topology.
2. **List of broker hostnames**: the client library selects/reconnects to another node per config.

Choose based on your broker operator, protocol, and real network topology. A `rabbitmq-client` ClusterIP **does not guarantee** broker quorum/queue availability; conversely, a hostname list may require DNS TTL handling and per-node TLS SANs.

### 14.2. DNS caching

DNS returns addresses at **resolution time**. The JVM, OS, DNS libraries, and client connection pools cache results differently. When a broker IP changes:

- Clients holding open TCP connections do not automatically reconnect just because DNS changed.
- Low DNS TTLs do not clear half-open connections without heartbeats/timeouts.
- Negative DNS caching can prolong resolution failures even after records recover.
- Avoid arbitrarily hardcoding JVM DNS TTLs; verify JDK/security policies and library behavior.
- Test failover **through actual reconnects**, not just seeing new records in `nslookup`.

### 14.3. Cross-namespace and cross-cluster

`Service` DNS is namespace-scoped. Short names like `rabbitmq-client` only resolve when clients share the namespace/search path; always use FQDNs across namespaces. **Kubernetes cluster DNS does not discover services in other clusters by default**; multi-cluster setups require designed gateways, meshes, or global discovery with dedicated auth and timeouts.

Never span a single `JobRepository` across **inconsistent** multi-region database replicas and expect accurate `StepExecution` checkpoints from discovery alone. Shared metadata requires a consistent source of truth per framework requirements.

## 15. Securing service discovery and worker routing

### 15.1. DNS is not authentication

Resolving `rabbitmq-client.batch-platform.svc.cluster.local` to an IP does not prove the endpoint is trustworthy. Broker/clients need:

- TLS/mTLS or equivalent transport authentication.
- Certificates matching hostnames/SANs with valid trust chains.
- Credentials from secret stores/Workload Identity—never hardcoded in `JobParameters`, manifests, or logs.
- Broker permissions per **vhost/queue/exchange/topic** separated by manager/worker roles.
- ACLs/NetworkPolicy egress permitting only required destinations.
- Credential rotation/expiry handling that avoids stranding workers without recovery paths.

### 15.2. RBAC for Kubernetes discovery

If the application only uses **Service DNS**, Pod service accounts do not need `list/watch pods`, `endpointslices`, or `secrets` permissions.

If a custom discovery controller uses the Kubernetes API, grant a minimal namespaced **Role** with only necessary resources/verbs; never grant `cluster-admin` just to look up worker addresses.

### 15.3. NetworkPolicy must follow real data flows

Broker-mediated workers typically need **egress** to the broker, `JobRepository`, source/sink, telemetry collector, and DNS; they do not need inbound business ports opened from every namespace.

| Flow | Example port | Principle |
| --- | --- | --- |
| Worker → RabbitMQ TLS | TCP 5671 | Allow exact backend namespace/Service per CNI |
| Worker → JobRepository | TCP 5432 or proxy port | Least-privilege DB credentials, TLS |
| Worker → Source/Sink API | TCP 443 | Host/network policy allowlist where supported |
| Worker → Cluster DNS | UDP/TCP 53 | Never accidentally block DNS |
| Kubelet → health port | HTTP/TCP 8081 | Permit probe traffic in NetworkPolicy/CNI |
| Collector scrape/traces | Per exporter | Only approved destinations |

Do not copy a `NetworkPolicy` opening only TCP 5671 and wonder why workers fail DNS resolution or checkpoints. On many CNIs, `NetworkPolicy` operates on Pod labels/IPs/CIDRs; choosing Service DNS does not imply core Kubernetes `NetworkPolicy` supports FQDN rules.

### 15.4. Never embed business IDs in Service names

Names like `batch-worker-customer-08765` or `worker-tenant-bankA` leak metadata through DNS/metrics/logs and proliferate Services/EndpointSlices. Name service identities by **role and environment**, keeping business work IDs inside authorized manifests/registries. Enforce multi-tenant isolation via auth and ownership, not obscure Service names.

## 16. Discovery succeeds, yet workers can still duplicate work

Example timeline:

```text
t0  manager creates StepExecution partition-0009
t1  broker delivers request to worker A
t2  A commits database rows
t3  A loses network before ACK/reply
t4  broker redelivers or manager re-drives
t5  worker B receives the same logical work
t6  B hits idempotency ledger, no-op duplicate
t7  manager reconciles and completes
```

Service discovery can work flawlessly throughout. **Duplicates still happen** due to transaction boundaries. Therefore you need:

- Immutable `manifestId`/`snapshotId` and `partitionName` across restarts.
- Stable business event/record IDs.
- Unique constraints/ledgers/idempotent UPSERTs per business contract.
- Bounded retries/backoff without creating a new `JobInstance` per network attempt.
- Source-vs-sink reconciliation, including external API side effects.
- Worker fencing if stale generations could write concurrently.

**Never use Pod IP, Kubernetes Pod UID, or consumer tag as a business idempotency key.** All of those change on retry, defeating deduplication.

## 17. Java: separating discovery metadata from business dispatch

In custom direct worker API apps, `DiscoveryClient` only provides instance lists. A dispatcher might follow this flow:

```text
dispatch(manifestId, partitionName):
    1. Read immutable partition plan.
    2. Atomically claim logical partition with fencing token.
    3. Resolve candidate workers via Service DNS/DiscoveryClient.
    4. Filter with bounded health/capacity policy.
    5. Send authenticated RPC with stable logical work ID + token.
    6. On timeout: status UNKNOWN, do not assume not committed.
    7. Query durable outcome/ledger, then retry when safe.
    8. On worker death: expire lease, fence stale token, reassign.
    9. Reconcile StepExecution + business sink before success.
```

**This is custom application pseudocode**, not a built-in `PartitionHandler`. Without strict HTTP/gRPC requirements, **broker-mediated remote partitioning** avoids building and maintaining custom registries/ownership.

### 17.1. Handlers must preserve stable identity

A `StepExecutionRequest` in remote partitioning carries job/step execution identifiers and the worker step name. Never replace them with IPs or HTTP session IDs; workers need the exact `JobRepository` step metadata.

When a worker receives a redelivered request due to transport retry, it must check the repository/ledger and concurrency policy rather than spawning a new `JobInstance`. Message handling needs an error channel and timeout policy—never swallow exceptions and return fake success.

### 17.2. Discovery caches need TTL and invalidation policies

If caching `DiscoveryClient.getInstances()` yourself:

- Hold **candidates** only for a bounded TTL or use push-based refreshes.
- Evict instances on failure per policy, without permanently blacklisting them after transient network blips.
- Avoid stampedes: multiple managers refreshing the registry simultaneously on failure.
- Avoid stale clients: HTTP keep-alive/connection pools have independent lifecycles.
- Re-validate identity/certificates after reconnect.
- Never wipe `JobRepository` logical partitions because a registry query returned empty.

## 18. Readiness, consumer subscriptions, and verification telemetry

### 18.1. Three distinct counts

```text
Kubernetes ready replicas:          12
RabbitMQ active consumers:          10
Workers completing useful business:  7

=> You cannot report "12 active workers" from Deployment status alone.
```

These three counts diverge due to startup lag, listener errors, broker permissions, slow unacked chunks, partition skew, or sink DB saturation.

### 18.2. Recommended metrics

| Recommended metric | Meaning |
| --- | --- |
| `worker_pods_desired` / `worker_pods_ready` | Deployment desired/readiness counts |
| `broker_connected_clients` | Transport connectivity |
| `worker_listener_subscriptions` | Actively subscribed consumers |
| `consumer_unacked_messages` | In-flight deliveries |
| `queue_depth` / `queue_oldest_age_seconds` | Backlog & SLA |
| `partition_requests_dispatched_total` | Manager logical work dispatched |
| `partition_step_completed_total` | Completed worker `StepExecution`s |
| `chunk_replies_missing_total` | Reply/correlation failures |
| `business_committed_records_per_second` | True business throughput |
| `worker_reconnect_total` | Reconnect frequency |
| `dns_resolution_failures_total` | Discovery/name resolution issues |
| `worker_drain_duration_seconds` | Graceful shutdown duration |
| `stale_worker_fencing_reject_total` | Rejected stale tokens |
| `job_repository_update_errors_total` | Metadata update errors |
| `reconciliation_mismatch_total` | Data discrepancies/corruption |
| `time_to_first_commit_after_scale_out` | Real scaling responsiveness |

**Metric names are suggestions**, not necessarily exact defaults built into Spring Batch/Micrometer/Kubernetes/RabbitMQ. Use low-cardinality tags (`environment, job_type, worker_role, outcome`); never attach per-item `recordId`, `customerId`, or `Pod UID` as metric labels.

### 18.3. Traces and logs for investigation

A safe structured log entry:

```json
{
  "event": "remote_worker_subscribed",
  "environment": "production",
  "service_role": "batch_worker",
  "logical_request_queue": "batch.partition.requests",
  "broker_service": "rabbitmq-client",
  "worker_generation_ref": "internal-opaque-id",
  "consumer_state": "active",
  "subscription_count": 1
}
```

Never log broker passwords, chunk payloads, full `ExecutionContext`, raw tenant/customer IDs, or SQL bind values. For specific requests, trace/correlation IDs should support authorized audits rather than replacing business operation IDs.

## 19. Debugging checklist: "manager cannot find remote workers"

First confirm whether the manager is **calling workers directly** or publishing to a broker.

### 19.1. If using broker-mediated remote chunking/partitioning

```text
1. Can the manager reach the broker endpoint?
2. Does the broker have the right request queue/exchange/bindings?
3. Are published requests confirmed/persisted per contract?
4. Do worker Pods start and resolve the broker hostname?
5. Do workers have valid TLS/auth/vhost/queue permissions?
6. Does the broker show consumer count > 0?
7. Are workers subscribed to the exact queue with matching converter/version?
8. Are deliveries rising? Are unacked messages stuck too long?
9. Can workers reach JobRepository/source/sink?
10. Are replies/correlations returning to the right manager?
11. What worker StepExecutions/attempts/statuses appear in JobRepository?
12. How many records actually committed to the business sink?
```

**If consumer count = 0**, raising `gridSize` or adding partitions will not help. **If consumer count is healthy yet throughput is 0**, inspect listener errors, DB pools/transactions, input locks, retry storms, or broker unacked saturation.

### 19.2. Read-only Kubernetes commands, used selectively

```bash
# Diagnostic examples only in an authorized namespace.
kubectl -n batch-platform get deployments batch-worker
kubectl -n batch-platform get pods -l app=batch-worker -o wide
kubectl -n batch-platform get svc rabbitmq-client
kubectl -n batch-platform get endpointslices \
  -l kubernetes.io/service-name=rabbitmq-client

# Test DNS from an authorized debug/test Pod (if available).
# Do not assume every worker image ships nslookup or a shell.
nslookup rabbitmq-client.batch-platform.svc.cluster.local

# Inspect rollout and sanitized logs:
kubectl -n batch-platform rollout status deployment/batch-worker
kubectl -n batch-platform logs deployment/batch-worker \
  --all-containers=true --tail=100
```

These are **diagnostic** commands, not proof of broker commits. Never run `kubectl exec` in an unauthorized production namespace; check RBAC and avoid printing env/Secrets when debugging DNS.

### 19.3. If using direct RPC

Check:

1. Does the Service selector match worker Pod labels?
2. Do HTTP/gRPC ports and `targetPort` match?
3. Do EndpointSlices show Ready endpoints or terminating ones?
4. Do Pods actually serve the HTTP/gRPC API and health checks?
5. Are DNS resolution, TLS SANs, network policies, and mTLS mesh properly configured?
6. Is the manager caching IPs/connections too long?
7. Do retries carry stable idempotency keys, and do timeouts treat outcomes as ambiguous?
8. Does ownership/fencing prevent two workers from running the same partition concurrently?
9. Do registry watchers refresh on scale-out/in?
10. Are business results reconciled after lost responses?

## 20. Failure matrix for service discovery

| ID | Scenario | Expected observation | What must be protected |
| --- | --- | --- | --- |
| D01 | Worker Pod dies and gets a new IP | Broker consumer count recovers, work resumes | Redelivery/idempotency |
| D02 | Scale-out 2→8 workers | Subscriptions rise; throughput grows only with headroom | DB quotas/backpressure |
| D03 | Scale-in while chunk commits | Clean drain/ACK or no-op retry | No double side effects |
| D04 | Brief CoreDNS outage | Existing TCP may survive; new connections affected | Bounded reconnect |
| D05 | DNS record changes | Client reconnects and re-resolves | Never hold stale Pod IPs forever |
| D06 | RabbitMQ client Service selector wrong | Connection fails, clear alert | Never fake worker success |
| D07 | Worker subscribes to wrong queue | Pods Ready yet consumerCount=0 on target queue | Readiness/consumer telemetry |
| D08 | Wrong credentials/vhost | Clear auth/permission errors | Never log secrets |
| D09 | TLS hostname/SAN mismatch | Connection fails closed | Never disable certificate checks |
| D10 | One broker node dies | Client recovers to healthy endpoint | Durable requests/replies |
| D11 | Broker loses quorum | Broker endpoint may resolve while writes stall | Alerts/safe pause |
| D12 | JobRepository unreachable | Workers fail to checkpoint cleanly | Safe restart |
| D13 | Reply path blocked after DB commit | Manager times out; sink stays accurate | Reconciliation/idempotency |
| D14 | Old worker revives after lease expiry | Stale token fenced | No concurrent writes |
| D15 | RollingUpdate mixes v1/v2 workers | Messages processed per schema contract | No poison pills/double processing |
| D16 | Kubernetes API unreachable | Broker-mediated workers continue on existing links | No unnecessary registry dependency |
| D17 | Direct RPC Service returns unready Pod | Timeout/5xx with bounded retry | Ownership and zero duplicates |
| D18 | Headless DNS returns multiple IPs | Client refreshes endpoints accurately | Never pick stale Pods |
| D19 | NetworkPolicy blocks DNS egress | Clear resolution failure, no retry storm | Config/test isolation |
| D20 | NetworkPolicy blocks DB but allows broker | Consumers pull work then fail writes | Backpressure/idempotency |
| D21 | KEDA scale-to-zero | Durable queue restores before TTL | Zero lost work |
| D22 | Kafka bootstrap OK, advertised unreachable | Explicit metadata connect failure | Valid broker advertised names |
| D23 | Manager crashes/restarts | Same `JobInstance`/manifest | No duplicated work |
| D24 | Remote partitioning worker crashes | `StepExecution`s/restart preserve mapping | Never mutate repository manually |
| D25 | Multi-cluster DNS failover | Bounded failover and auth | Never read stale metadata |
| D26 | Metrics collector network outage | Business processing keeps running | Never infer "no metrics = no work" |

### 20.1. Why inject faults at both DNS and connection layers?

If you alter DNS and see workers keep processing, it may just be **an old TCP connection staying open**. Tests must cover:

- Opening new connections after DNS changes.
- Killing broker nodes/worker Pods to force reconnects.
- Verifying resolver caching behavior and TLS checks after reconnect.
- Confirming queue subscriptions re-establish.
- Reconciling DB outcomes, not just connection status.

**Never rely on `nslookup` alone to prove Java clients will reconnect properly.**

## 21. Broker-based integration test pattern

A minimal staging test:

```text
Arrange:
  manifest = immutable-fixture-v1
  expected business IDs = 100,000
  workers = 2
  request/reply queues = dedicated test queues
  JobRepository + business sink = dedicated test DB/schema

Act:
  launch one JobInstance
  wait until at least one chunk/partition is in-flight
  scale workers 2 -> 6
  terminate one worker before reply (controlled fault)
  replace worker with new Pod IP
  temporarily block one broker connection
  restore network
  restart same JobInstance only if needed

Assert:
  broker consumer subscriptions recover
  every expected logical partition completed
  unique committed IDs == expected IDs
  unexpected duplicate business effects == 0
  no stale writer can corrupt output
  manager reply correlation/repository status consistent
  queue oldest age returns below SLA
  no credential/payload leak in logs
```

**This is a test contract**, not an executed test. Use controlled event barriers/hooks to ensure faults trigger **after DB commit and before ACK/reply**; timing with `Thread.sleep` is flaky.

### 21.1. Never wipe `JobRepository` to "reset" restart tests

If you delete `BATCH_STEP_EXECUTION` rows or assign a new identifying `run.id` before restarting, you are no longer testing restart of the same `JobInstance`. Retain metadata so the framework knows which partitions are `COMPLETED` and which need retry. Use isolated data fixtures/namespaces per test suite to avoid colliding with real jobs.

### 21.2. Manifest-based coverage

```text
expectedPartitions = set(manifest.partitionNames)
completedPartitions = set(successful worker StepExecutions
                           across same JobInstance, under policy)
coverage = intersection(expectedPartitions, completedPartitions)
```

If a worker Pod dies, full coverage must still hold after restart. Counting acknowledged messages or Ready Pods never substitutes for expected-vs-completed partition coverage and **business sink reconciliation**.

## 22. Benchmarking discovery and recovery under heavy load

A pretty idle dashboard proves nothing about recovery under burst load.

| Metric | Accurate definition |
| --- | --- |
| **Discovery latency** | Time from new endpoint appearance until clients know/route to it |
| **Time-to-consume** | Time from Pod start until broker listener can process work |
| **Time-to-first-commit** | Time from scale-out to first business commit |
| **Reconnect latency** | Time from transport failure to healthy connection/subscription |
| **Recovery RTO** | Time from defined fault/restore point to target service state |
| **Backlog drain time** | Time until queued/snapshot work finishes and reconciles |
| **Committed throughput** | Unique business records/s, not published messages |
| **Retry amplification** | Attempt count / unique work count |
| **Completion skew** | Max/median partition duration across comparable cohorts |
| **Stale-owner rejection** | Write attempts rejected for stale worker tokens |

### 22.1. Illustrative benchmark

Assuming 20 million records, an immutable 80-partition manifest, and a healthy broker:

| Workers | Time-to-consume after scale | Job runtime | Notes |
| ---: | ---: | ---: | --- |
| 2 | 12 s | 140 min | Insufficient capacity |
| 4 | 14 s | 76 min | Headroom remains |
| 8 | 18 s | 43 min | Efficient |
| 16 | 31 s | 36 min | DB near saturation |
| 32 | 48 s | 40 min | Connection contention |
| 8 after broker reconnect | 21 s | 48 min | Includes retry/backlog recovery |

**All figures are hypothetical to illustrate trends**, not official Spring Batch benchmarks. Runtime worsening from 16→32 workers can stem from DB locks/pool, network, `JobRepository`, or broker overhead; never blame service discovery if connections are healthy.

### 22.2. Why P95 connect latency differs from Job SLA

A worker can connect to the broker in 30 ms yet wait 10 minutes for a partition due to fair queue scheduling, DB quotas, hot keys, or delayed manager publishing. Track **dispatch-to-worker-start, worker-duration, reply-latency, and makespan** to locate the true bottleneck.

## 23. Case study: Kubernetes scale-out and "worker lost"

A logistics company processes 60 million events via remote partitioning across 64 logical partitions, with a Kubernetes manager and workers using RabbitMQ and a shared PostgreSQL `JobRepository`.

### 23.1. Initial design

- Manager stored a Pod IP list in a ConfigMap and picked workers round-robin.
- K8s Deployment replaced worker Pods during rolling updates; the stale list was never refreshed.
- Workers logged `READY` as soon as the HTTP server opened, before the RabbitMQ listener subscribed.
- Partition names embedded `tenantId` and changed when workers scaled.
- On request timeouts, the manager spawned a new `JobInstance` instead of restarting the same instance.
- An old worker regained connectivity and kept writing after its partition was reassigned.
- Output was checked by total row count without verifying duplicate external side effects.

### 23.2. Improved design

1. Remove direct Pod IPs from the manager unless RPC is genuinely required.
2. Have the manager publish `StepExecutionRequest`s to the **broker request queue**; workers subscribe actively.
3. Configure stable broker Service DNS with client recovery/heartbeats.
4. Deploy worker Pods with tested startup/readiness/liveness probes; **monitor consumer readiness separately**.
5. Keep input manifests immutable; keep partition names and bounds stable across restarts.
6. Share one `JobRepository` for remote partitioning with proper DB permissions and transaction policies.
7. Use unique business keys/idempotent writers and worker fencing where topology requires.
8. Ensure rolling deploys drain listeners and maintain v1/v2 message schema compatibility.
9. Autoscale on queue age/lag alongside DB headroom, never Pod count alone.
10. Reconcile expected logical partitions and business outputs after every restart.
11. Log safely with trace/step IDs, avoiding credentials or raw payloads.
12. Run fault tests: Pod IP churn, broker reconnects, lost replies, and stale worker generations.

### 23.3. What actually counts as improvement?

- Manager no longer depends on worker Pod IPs.
- New workers auto-subscribe to queues and produce **committed throughput** after scaling.
- Broker deliveries/replies/`JobRepository` stay consistent across Pod replacements.
- Zero missing or unexpected duplicate business effects.
- Logical partition mappings never change just to add capacity.
- RTO and backlog drain meet SLA across rolling updates, node failures, and outages.
- Workers stop scaling once DB/`JobRepository` saturates.

## 24. Deployment and troubleshooting runbook

### Step 1 — Confirm transport model

Is the system **broker-mediated** or **direct HTTP/gRPC**? If broker-mediated, don't hunt for a Worker Service first; inspect broker endpoints, request/reply queues, and consumer subscriptions.

### Step 2 — Inspect namespace/DNS

Resolve broker names from the **worker's network context**, checking ports, selectors, endpoints, and TLS SANs. Confirm the app no longer hardcodes Pod IPs or stale environment configs.

### Step 3 — Verify credentials and listeners

Are broker auth/vhost/permissions, consumer counts, queue bindings, and message converters right? Ready worker Pods with `consumerCount=0` is an immediate red flag.

### Step 4 — Check DB/source/sink

Remote partitioning workers need proper `JobRepository`/`JobExplorer` access. Are source/sink endpoints reachable, within capacity, and able to commit checkpoints?

### Step 5 — Verify graceful shutdown

During rollouts, do listeners pause intake and cleanly finish or halt in-flight work? Is `terminationGracePeriodSeconds` sufficient? How often does broker redelivery fire?

### Step 6 — Verify ownership

Are logical partition IDs/manifests immutable? Can a stale worker write concurrently with a new worker? Do fencing/ledgers reject invalid state?

### Step 7 — Recover the right JobInstance

Use supported procedures for failed/stale `JobExecution`/`StepExecution` states; never ad-hoc edit `BATCH_*` tables or increment `run.id` to simulate a restart.

### Step 8 — Reconcile results

Expected manifest IDs, completed logical partitions, unique sink records/totals, external side effects, and publish markers must all match. Empty queues or Ready Pods are **not enough** to declare success.

### Step 9 — Measure and update SLOs

Record reconnect latency, time-to-consume, backlog drain, reply timeouts, failed attempts, desired/ready/active workers, and DB saturation. Tune pools, timeouts, and alerts from benchmarks.

## 25. Common misconceptions

| Claim | Reality |
| --- | --- |
| "Remote workers always need an HTTP Service." | Broker consumers can work with outbound connections only. |
| "The manager needs every worker's IP to partition." | Not in broker-mediated Spring Batch Integration. |
| "`DiscoveryClient` distributes partitions properly on its own." | It only lists endpoints; scheduling and ownership are separate. |
| "Pod Ready means subscribed to the broker." | HTTP readiness and consumer health differ. |
| "An unready Pod stops consuming RabbitMQ." | Kubernetes readiness does not automatically stop outbound listeners. |
| "ClusterIP Services preserve TCP when a backend dies." | Clients must detect errors and reconnect. |
| "Headless Services auto-load-balance HTTP calls." | Clients pick Pod endpoints directly; there is no Service proxy LB. |
| "EndpointSlice tells you a worker committed." | EndpointSlice tracks endpoint conditions, not DB transactions. |
| "The Kubernetes API is mandatory for service discovery." | Service DNS usually suffices; apps rarely need to list/watch Pods. |
| "Eureka/Consul is mandatory for every Kubernetes worker." | Not when DNS and broker-mediated routing are already in place. |
| "A valid broker hostname means queues are available." | Quorum, durability, and permissions are separate concerns. |
| "Kafka bootstrap OK guarantees brokers are routable." | `advertised.listeners` must also be reachable. |
| "The lowest heartbeat is always best." | Too low causes false positives and reconnect storms. |
| "Scale-out means adding Pods always raises throughput." | Requires active subscriptions, independent work, and downstream headroom. |
| "Service discovery guarantees exactly-once." | Retries, redeliveries, and external commits can still duplicate. |
| "Lease timeouts automatically block stale workers from writing." | Requires fencing enforced at the sink/authority. |
| "Pod IPs make good partition names for debugging." | IPs change, breaking stable logical identity. |
| "Increasing `gridSize` spawns more workers." | `gridSize` hints partitioning, not autoscaling. |
| "On restart you can re-split ranges because IPs changed." | Checkpoints bind to partition identity/inputs; preserve the manifest. |
| "Failing liveness on broker outages is good." | Triggers restart storms and cascading failures. |
| "A healthy management port proves business listeners work." | The app might not be consuming at all. |
| "`maxUnavailable=0` guarantees zero lost messages." | Rollout availability differs from delivery/commit durability. |
| "Scale-to-zero never affects reply timeouts." | Cold-start delays can exceed SLAs/TTLs. |
| "Low DNS TTL forces clients onto new IPs immediately." | Existing TCP sockets, pools, and caches still linger. |
| "An empty queue means the job is done." | Unacked items, lost replies, or unfinished partitions may remain. |
| "Adding a worker Service eliminates the need for retries." | Network, DB, and Pod failures still happen. |

## 26. Self-check questions

**Q1.** Spring Batch remote chunking uses RabbitMQ competing consumers. Does the manager need each worker Pod's IP address?

*Hint:* No. The manager publishes to the broker and workers consume from the queue; discovery is needed for the broker and dependency endpoints.

**Q2.** A worker Pod reports `Ready=true`, yet the broker queue shows `consumerCount=0`. Should you scale more partitions right away?

*Hint:* No. Inspect listener subscriptions, auth, bindings, transport, and message converters first.

**Q3.** A K8s Service returns a stable ClusterIP. Why must workers still reconnect when a RabbitMQ node dies?

*Hint:* Existing TCP connections do not migrate backends automatically; heartbeats/connection recovery must rebuild a valid connection.

**Q4.** When does a worker truly need its own `ClusterIP` or headless Service?

*Hint:* When there is a real inbound API, peer discovery, or metrics scraping requirement—not merely for outbound broker consumption.

**Q5.** An old worker hits a network partition, its lease expires, and a new worker reclaims the partition. Why is a fencing token needed?

*Hint:* The old worker can revive and keep writing; the sink must reject stale tokens because a lease registry alone cannot stop it.

**Q6.** Kafka `bootstrap.servers` resolves cleanly, yet consumers fail to reach other brokers. What should you inspect?

*Hint:* Each broker's `advertised.listeners`, DNS/ports/network policies, and TLS/SASL settings.

**Q7.** Scaling workers 4→16 Pods leaves queue depth unchanged while pending DB connections surge. Is discovery definitely broken?

*Hint:* No. The DB may be saturated; measure unique committed throughput, consumer counts, and downstream latency.

**Q8.** After a rollout, a worker is killed after DB `COMMIT` but before `ACK`. The broker redelivers the request. What protects correctness?

*Hint:* Stable business IDs, idempotency ledgers/writers, reconciliation, and proper restart/fencing policies.

**Q9.** In remote partitioning, is switching `partition-0003` from file A to file B during a restart valid?

*Hint:* No. The same `JobInstance`/partition mapping must preserve immutable inputs; scaling worker capacity is separate from re-splitting data.

**Q10.** `kubectl get endpointslices` shows Ready Pods. Is that enough to declare business output safely published?

*Hint:* No. You need `StepExecution`/`JobRepository` confirmation, business sink reconciliation, and publish markers.

## 27. Production checklist

- [ ] Distinguished broker-mediated vs. direct worker RPC before choosing discovery.
- [ ] Diagrammed manager, worker, broker, `JobRepository`, source, sink, and reply channels.
- [ ] Broker/client endpoints use stable service hostnames; no hardcoded Pod IPs.
- [ ] No worker HTTP Service created solely for queue-based remote chunking/partitioning.
- [ ] If using direct RPC, truly needed Service/`DiscoveryClient`, timeouts, and ownership policies exist.
- [ ] Verified namespaces/FQDNs/cluster domains and DNS caching behavior.
- [ ] Chose `ClusterIP` vs. headless Service accurately for broker/client/peer requirements.
- [ ] Verified Service selectors, EndpointSlices, ports, and Pod readiness.
- [ ] Did not equate HTTP readiness with active consumer subscriptions; separate listener telemetry exists.
- [ ] Verified worker broker subscriptions across startup, reconnects, rollouts, and scaling.
- [ ] Coupled readiness lifecycle to pausing/stopping listeners where intake must halt.
- [ ] Liveness does not blindly fail on external broker/DB outages.
- [ ] Graceful termination enforces draining, timeouts, ACK/reply handling, and checkpoint policies.
- [ ] Recovery strategy exists for node crashes/`kill -9` when graceful cleanup cannot run.
- [ ] RollingUpdate version compatibility verified across message DTOs, DB schemas, and `JobRepository`.
- [ ] Tested RabbitMQ heartbeats, connection recovery, and topology recovery.
- [ ] Verified Kafka bootstrap and all advertised broker endpoints are reachable if using Kafka.
- [ ] Properly managed TLS/hostnames/certificates/credentials/vhosts without logging secrets.
- [ ] Complete `NetworkPolicy` coverage for DNS, broker, `JobRepository`, source/sink, and telemetry.
- [ ] Kubernetes ServiceAccount lacks unnecessary permissions to list/watch Pods or Secrets.
- [ ] Autoscaling evaluates backlog/lag **alongside downstream headroom**, not Pod count alone.
- [ ] If scale-to-zero is enabled, durable work queues and compatible cold-start/TTL/reply SLAs exist.
- [ ] Source snapshots, partition names, and mappings remain stable across restarts.
- [ ] Business idempotency keys are independent of worker IPs, Pod UIDs, and attempt numbers.
- [ ] Custom direct dispatchers enforce atomic claims, durable outcomes, and fencing.
- [ ] Manager HA never spawns two `JobInstance`s over the same snapshot outside policy.
- [ ] Tested lost replies after commit, worker replacement, stale generations, and duplicate deliveries.
- [ ] Tested DNS failures/record changes, broker node outages, and fresh reconnects.
- [ ] Metrics track desired/ready Pods, consumer counts, unacked counts, queue age, and committed throughput.
- [ ] Dashboards separate "discovered" from "productive" workers.
- [ ] Runbooks exist for stale `STARTED` states and supported restarts; no ad-hoc `BATCH_*` edits.
- [ ] Business manifest coverage and unique sink records/totals are reconciled before publishing.
- [ ] Benchmarked scale-out on the same snapshot with regression and failure-rate checks.

## References

- [Spring Batch — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): remote chunking, partitioning, `PartitionHandler`, and worker responsibilities.
- [Spring Batch Integration — Externalizing Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html): manager/worker channels, request/reply, remote partitioning reply aggregation, and `JobRepository` polling.
- [Spring Batch 6.0 — Scaling and Remote Step](https://docs.spring.io/spring-batch/reference/6.0/scalability.html): scaling patterns and remote step execution.
- [Spring Batch — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): checkpoints/`ExecutionContext` and restarts.
- [Spring Batch — Domain Language of Batch](https://docs.spring.io/spring-batch/reference/domain.html): `JobInstance`, `JobExecution`, `StepExecution`.
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/): ClusterIP, headless, DNS, and Service discovery.
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/): FQDN, A/AAAA/SRV records, and Pod DNS.
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/): `ready`, `serving`, and `terminating` conditions.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): readiness, Pod termination, and grace periods.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): rolling updates, `maxSurge`, and `maxUnavailable`.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): ingress/egress controls.
- [Spring Boot — Actuator Endpoints/Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): readiness/liveness, `ApplicationAvailability`, and external dependency caveats.
- [Spring Cloud Commons — DiscoveryClient](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/common-abstractions.html): `DiscoveryClient`, `ServiceInstance`, and registration.
- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking): DNS/TCP client connectivity.
- [RabbitMQ — Heartbeats](https://www.rabbitmq.com/docs/heartbeats): heartbeat negotiation and dead TCP detection.
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering): endpoints/failover and cluster connection considerations.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): transport ACKs/confirms and data safety.
- [Apache Kafka — Broker Configuration](https://kafka.apache.org/documentation/#brokerconfigs): `advertised.listeners` and client connectivity.
- [Apache Kafka — Consumer Configuration](https://kafka.apache.org/documentation/#consumerconfigs): consumer group assignment/rebalancing.
- [KEDA — RabbitMQ Queue Scaler](https://keda.sh/docs/latest/scalers/rabbitmq-queue/): queue-based worker autoscaling and version-specific modes.

**Key takeaway:** **Service discovery for remote workers does not mean forcing the manager to track every worker's IP.** In **broker-mediated Spring Batch remote chunking/remote partitioning**, workers actively consume from middleware while the manager only needs stable service endpoints. Kubernetes DNS/Services, broker discovery, readiness, and reconnects handle **location/connectivity**; **`JobRepository`, immutable manifests, leases/fencing where needed, idempotent writers, and business reconciliation** handle **ownership, retry/restart, and data correctness**. A deployment is only truly ready when new workers actively subscribe, complete business work, and recover safely across scaling, rollouts, and outages.
