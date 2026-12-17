# Choosing All-in-One vs. Separate Collector, Query, and Ingester Models

When deploying Jaeger v2 on Kubernetes, the first decision is whether to combine roles into a single process or separate them into independent workloads. The all-in-one model is easy to stand up, has fewer components, and fits development or testing. Separating collector, query, and ingester lets you scale each processing path independently, isolate failures, and allocate resources according to actual load. In return, it requires more configuration, networking, monitoring, and operational effort across multiple components.

Jaeger v2 is built on the OpenTelemetry Collector architecture: receivers accept OTLP, processors process spans, and exporters send data to storage. The query component reads data from the backend to serve the Jaeger API and UI. In some architectures, Kafka sits between the collector and storage; in that case, an ingester role consumes messages from Kafka and writes them to the backend. The ingester is a conditional architectural branch, not a mandatory component of every deployment.

This article helps you choose a topology suited to your scale and availability requirements, understand the data flow of each model, and deploy them using Kubernetes workloads that can scale and recover independently.

## 1. Distinguishing the Architectural Roles

Before choosing a topology, define the responsibility of each role:

- **Collector:** receives traces via OTLP/gRPC or OTLP/HTTP, runs processors such as batch, memory limiter, or sampling if configured, and then exports spans to storage or Kafka.
- **Query:** provides search APIs, trace lookup by ID, and data serving the Jaeger UI. Query reads from the storage backend.
- **Ingester:** consumes traces from Kafka and writes them to storage. This role is only needed when the architecture uses Kafka as a buffer or message bus between ingestion and storage.
- **Storage:** the backend storing traces and metadata, such as OpenSearch/Elasticsearch or another backend supported by the Jaeger version.
- **UI:** the user interface; typically served alongside the Query API or via an ingress/reverse proxy depending on the deployment.

Jaeger v2 uses configuration based on OpenTelemetry Collector. Component, extension, receiver, and exporter names must exist in the running distribution. Some topologies are deployment role splits: you can use the same image with different process configurations, or use charts/manifests that separate workloads if supported by the release. Do not assume every Jaeger v2 distribution has separate binaries or containers named collector, query, and ingester with the same configuration interface.

## 2. The All-in-One Model

All-in-one combines the required functions into a single process or a single workload: receiving traces, processing, writing to storage, and serving queries. In small environments, a single pod can both receive OTLP and run the Query API, sharing a configured storage backend.

```mermaid
flowchart TB
    A["Application with OpenTelemetry SDK"] -->|OTLP| B["Jaeger v2 all-in-one"]
    B --> C["Receiver / processors"]
    C --> D["Storage exporter"]
    D --> E["Storage backend"]
    E --> F["Query API"]
    F --> G["Jaeger UI"]
```

Advantages:

- Simple installation and configuration, with fewer Deployments and Services.
- Fewer network hops between roles.
- Easy to run on a laptop, in a development namespace, or in a demo environment.
- Easy to verify the OTLP flow from the application to the UI.
- Low initial operational overhead.

Limitations:

- Collector and Query share CPU, RAM, and the pod lifecycle.
- A single failing pod can disrupt both ingestion and querying simultaneously.
- Difficult to scale ingestion independently when trace volume increases while query load does not.
- Rolling updates or restarts can interrupt all functions inside the pod.
- If in-memory storage is used, data can be lost when the pod restarts and is unsuitable for production persistence.
- If connected to external storage, the backend can still be persistent, but the all-in-one process remains a single point of failure for both ingestion and Query.

All-in-one does not strictly imply in-memory storage. External storage can be configured if supported by the distribution. However, a single pod remains a bottleneck and failure domain for the functions combined within it.

## 3. When Is All-in-One a Reasonable Choice?

All-in-one fits when the primary goal is learning, development, demos, or testing a small trace flow. For example, a development team wants to run a Jaeger instance in the `dev` namespace, send OTLP from a test application, and view traces in the UI. A single Deployment reduces environment setup time and avoids operating Kafka or multiple auxiliary services.

Consider all-in-one when:

- Trace traffic is low and resource usage can be bounded.
- High availability (HA) is not required for the UI or ingestion.
- Data is only used for short-term verification.
- Data loss on pod restart is acceptable if temporary storage is used.
- A small team manages the entire environment.
- Independent scaling of collector and query is not yet needed.

Do not use all-in-one as the production default solely for fast deployment. When ingestion grows, heavy Query searches occur, or independent maintenance is needed, the two activities compete for the same CPU, heap, and network. Even with external persistent storage, you still need an HA strategy for the Jaeger process and backend.

## 4. Separate Collector and Query Model, Writing Directly to Storage

In this model, collector and Query run as separate workloads. Collector receives OTLP and writes traces directly to storage; Query reads the same storage to serve the UI. This is the simplest separation for production when a Kafka buffer is unnecessary.

```mermaid
flowchart TB
    A["Application"] -->|OTLP| B["Kubernetes Service: Collector"]
    B --> C["Collector replicas"]
    C --> D["Storage backend"]
    D --> E["Query replicas"]
    E --> F["Ingress / Jaeger UI"]
```

Collector can scale based on spans/second, batch size, and export pressure. Query can scale based on user count, query breadth, backend latency, and UI requests. A stable Service distributes OTLP to collector pods; another Service or ingress routes queries to Query.

Advantages:

- Ingestion and querying have dedicated resources.
- Collector can be upgraded or scaled without restarting Query.
- Query does not compete directly with collector inside the same pod.
- Different HPAs, resource requests/limits, and PDBs can be applied.
- Easier network access restriction: applications only need to send to collector; users only need access to Query/UI.

Trade-offs:

- More Deployments, Services, and configurations.
- Collector replicas write concurrently to a single backend; storage must sustain the aggregate throughput.
- If storage slows down, collector queues and retries can still fill up.
- Query replicas do not automatically scale the backend; search remains bounded by storage.
- You must ensure all collectors and Query instances use compatible schemas, index prefixes, and backends.

## 5. When Do You Need to Add Ingester and Kafka?

Kafka is useful when you need to decouple trace ingestion rate from storage write rate, absorb bursts, or allow consumers to reprocess data within retention. In this model, collector writes messages to Kafka instead of writing directly to storage. Ingester consumes the topic and forwards spans into storage.

```mermaid
flowchart LR
    A["Application"] -->|OTLP| B["Collector replicas"]
    B -->|Kafka exporter| C["Kafka topic"]
    C --> D["Ingester consumer group"]
    D --> E["Storage backend"]
    E --> F["Query replicas"]
    F --> G["Jaeger UI"]
```

Ingester has a clear role when Kafka is on the data path. It helps:

- Decouple ingestion from backend indexing speed.
- Absorb storage outages within Kafka retention and capacity limits.
- Scale consumers according to partitions and write throughput.
- Replay messages during recovery while data remains within retention.
- Isolate backend backpressure from OTLP-receiving collectors for a period of time.

Kafka and ingester introduce additional costs and failure modes:

- Requires operating brokers, replication, partitions, retention, and ACLs.
- Adds network hops and latency before traces are written to storage.
- Consumer lag can grow if storage cannot keep up.
- At-least-once replay can produce duplicates if the sink is not idempotent.
- Kafka retention expiring before storage recovers can cause uningested data loss.
- Requires monitoring producer errors, broker health, consumer lag, and storage exporter failures.

Do not add Kafka merely for "durability." If traffic is modest, direct storage writes are stable, and replay is unnecessary, Kafka can add complexity without commensurate benefit. Decide based on RPO/RTO requirements, burst profiles, expected storage downtime duration, and broker operational capability.

## 6. Comparing the Three Topologies

| Criterion | All-in-one | Collector + Query | Collector + Kafka + Ingester + Query |
|---|---|---|---|
| Components | Fewest | Moderate | Most |
| Write path | Within the same workload | Collector writes directly to storage | Collector writes to Kafka, ingester writes to storage |
| Latency to Query | Usually lower due to fewer hops | Depends on storage and refresh | Adds Kafka and consumer latency |
| Independent ingestion scaling | Not convenient | Yes | Yes |
| Buffer during storage outage | Depends on in-collector queue | Collector queue/retry | Kafka retention and consumer lag |
| Replay | Limited by queue | Limited by queue | Can replay from Kafka |
| Operations | Simple | Moderate | More complex |
| Suitable use cases | Dev/test/demo | Standard production | High volume, bursts, or decoupling required |

Choose the smallest topology that meets requirements. Separating collector and Query is usually the logical step when moving from testing to production. Only add Kafka/ingester when persistent buffering, load decoupling, or replay is needed and the organization can operate the additional brokers.

## 7. Designing Kubernetes Workloads for All-in-One

An all-in-one deployment can run using a Deployment and a Service. A ConfigMap holds non-sensitive Jaeger v2 configuration; a Secret holds storage credentials or certificates. The Service exposes OTLP and Query ports matching the components enabled in the build.

Common Kubernetes resources:

- **Deployment:** manages pods and rollouts.
- **Service:** provides a stable endpoint for OTLP and Query.
- **ConfigMap:** stores pipeline configuration, endpoints, and component names.
- **Secret:** stores passwords, tokens, and TLS keys.
- **Ingress or Gateway API:** provides external access to the UI/API.
- **NetworkPolicy:** restricts which workloads can send OTLP or call Query.
- **PodDisruptionBudget:** can be used when running multiple replicas; a single replica does not provide HA.

A single Deployment is easy to deploy, but must have appropriate resource requests/limits. When both ingest and query are enabled, search load can impact trace ingestion capacity. For demos, a single replica with temporary storage works; for production, do not rely on that demo configuration for data durability.

## 8. Designing Kubernetes Workloads for the Separated Role Model

With collector and Query separated, independent Deployments and Services are typically created:

- `jaeger-collector`: receives OTLP and exports traces.
- `jaeger-query`: serves the API/UI and queries storage.
- `jaeger-ui`: only needs a separate workload if the distribution or UI packaging requires it.
- `jaeger-ingester`: only present when using a Kafka buffer; reads topics and writes to storage.

Resource names are illustrative. Follow your organization's naming conventions and charts, while keeping responsibilities and endpoints clear.

The Collector Service can be an internal ClusterIP for in-cluster applications to send OTLP. For out-of-cluster workloads, use a gateway/ingress or load balancer protected with appropriate TLS and authentication. The Query Service should only be exposed via the necessary ingress; never expose administrative ports or the storage backend to the Internet.

Each role has its own ConfigMap or config profile to enable only the required receivers, pipelines, exporters, and extensions. Avoid using one monolithic configuration file that accidentally enables both receivers and Query in every pod. Configurations must align on storage backend, schema, resource limits, and component versions.

## 9. Role-Based Configuration in Jaeger v2

Jaeger v2 is based on OpenTelemetry Collector configuration. A configuration can declare receivers, processors, exporters, extensions, and service pipelines. When deploying separated roles, specify which components start in each workload according to what the distribution supports.

Example configuration responsibility map:

| Role | Logical components | Primary connections |
|---|---|---|
| Collector | OTLP receiver, processors, storage exporter or Kafka exporter | Application → Collector → Storage/Kafka |
| Ingester | Kafka receiver/consumer, necessary processors, storage exporter | Kafka → Ingester → Storage |
| Query | Query extension/API and storage reader | Storage → Query → UI |
| All-in-one | Necessary collector and query components in the same process | OTLP → Process → Storage → Query |

Do not copy a sample YAML configuration across versions without verifying that the components are packaged in the build. Some Jaeger v2 setups use dedicated storage or Query extensions; component names and schemas may vary by distribution. Verify against the documentation and configuration for the exact release, then check startup logs to confirm the role only enables the intended components.

When sharing a storage backend, collector and Query must reference the same logical backend and index prefix. If ingester writes to one cluster while Query reads from another, data may be written successfully yet never appear in the UI.

## 10. Scaling Collector Independently

Collector typically scales based on ingestion rate, span size, processor CPU, and storage exporter throughput. Kubernetes HPA can rely on CPU/memory or custom metrics such as accepted spans, queue utilization, and export latency if supported by the metrics system.

When scaling collector:

- Use a Service to distribute OTLP across healthy pods.
- Set resource requests/limits so the scheduler and HPA have a valid baseline.
- Configure readiness/liveness probes aligned with startup behavior and the Jaeger build's health endpoint.
- Set a termination grace period so the process has time to flush queues and stop accepting requests.
- Monitor exporter queues, retries, refused spans, and backend bulk rejections.
- Check sampling/processor state if using tail sampling; spans of the same trace may need routing to the same instance or an appropriate centralized tier.

Scaling collector does not automatically increase storage throughput. If collector scales from 3 to 10 replicas while the backend is already saturated, bulk request volume can increase and cause more 429/5xx errors. Scale based on the actual bottleneck; when storage is the bottleneck, increase backend capacity, tune batch/concurrency, or add buffering if the architecture requires it.

## 11. Scaling Query and Protecting Storage

Query workloads behave differently from collector. Users may run broad searches, load large traces, or open multiple pages concurrently. Query replicas distribute API requests and improve query-tier availability, yet every replica still reads from the same storage backend.

Monitor:

- Query request rate and p95/p99 latency.
- Concurrent query count and errors by status.
- Storage search latency, thread pools, and heap.
- Average search time window and number of accessed indices/shards.
- Returned trace size and response payload size.
- Cache hit rate if supported by the version and backend.

Set reasonable timeouts and query limits. A Query replica should not have write permissions to indices if it only needs to read. Use a read-only backend role for Query and a dedicated write role for Collector/Ingester if the storage plugin supports it. Separating permissions reduces blast radius if credentials are compromised.

If Query is slow, do not blindly increase Query pods. When storage search latency is the bottleneck, adding Query replicas increases concurrency and further overloads the backend. Determine whether requests are slow at the API, network, or backend layer.

## 12. Scaling Ingester and the Kafka Consumer Group

In a Kafka-backed model, ingester scales with partition count, consumer lag, message size, and storage speed. A consumer group can assign each partition to only one consumer at a time; increasing pod count beyond partition count does not necessarily increase throughput.

Consider:

- Enough partitions for expected parallelism without excessive overhead.
- Consumer concurrency matched to storage write capacity.
- `max.poll.interval.ms` and batch processing time to avoid unintended rebalances.
- Committing offsets after successful processing per receiver semantics.
- Retry/backoff and handling of partial failures in bulk responses.
- Idempotency or duplicate tolerance during replay.
- Retention long enough for storage recovery windows.

If consumer lag grows continuously, determine whether storage throughput or consumer capacity is the limit. Adding consumers when partitions are insufficient will not increase parallelism. Increasing partitions can affect key distribution and message ordering; plan changes before applying them in production.

## 13. High Availability, Rollouts, and Disruption

A single-replica all-in-one has a single point of failure. If HA is required, you can run multiple replicas, but you must verify how storage, Query, and collector are configured and confirm there is no unshared local state. In the separated-role model, deploy multiple collector and Query replicas placed across different nodes/zones using topology spread or anti-affinity.

Principles:

- Use multiple replicas for stateless workloads requiring HA.
- Use a PodDisruptionBudget to limit simultaneous pod disruptions.
- Use rolling updates with appropriate `maxUnavailable` and `maxSurge`.
- Ensure readiness probes remove unready pods from the Service.
- Provide a termination grace period to flush batches/queues as supported by the component.
- Avoid restarting all collectors or consumers at once.
- Verify config/schema compatibility when upgrading Jaeger and the backend.
- Store configurations in version control; do not put plaintext secrets in manifests.

A PDB does not guarantee an application will not fail; it only limits certain voluntary disruptions initiated by Kubernetes. Node failures or zone outages can still take out multiple pods. Topology spread, spare capacity, and backend HA are needed to meet availability targets.

## 14. Example Topology Decisions by Scenario

**Scenario A — Development environment:** A team runs a few services in a personal namespace and only needs to inspect traces during debugging. All-in-one with temporary storage or a test backend suffices. Kafka and multiple Query replicas are unnecessary. Document clearly that data can be lost on restart.

**Scenario B — Medium-scale production:** Multiple applications send steady OTLP traffic, and an existing OpenSearch/Elasticsearch backend can handle direct writes. Separate collector and Query into two Deployments. Scale collector with ingestion and Query with search. Use a storage backend with its own replication, retention, and snapshots.

**Scenario C — Large bursts or potential storage outages:** Applications send traces with heavy bursts, the backend undergoes occasional maintenance, or data replay is needed. Separate collector, Kafka, ingester, and Query. Configure Kafka replication/retention, consumer lag alerts, and an idempotent sink. Accept the added latency before traces appear in Query.

**Scenario D — Heavy Query load with stable ingestion:** Increase Query replicas or Query resources, cap broad queries, and check backend search capacity. No need to add ingester if the direct write path meets requirements.

## 15. Migrating from All-in-One to the Separated Model

Migration should proceed role by role for easy verification:

1. Inventory the receivers, processors, exporters, storage, and Query enabled in all-in-one.
2. Confirm the current storage backend and its ability to be shared by collector/Query.
3. Create separate ConfigMaps or config profiles for collector and Query.
4. Deploy a standalone Query and verify it can read existing traces from storage.
5. Deploy a standalone collector and route a subset of test workload traffic to the new Service.
6. Check OTLP accepted/refused metrics, exporter queues, storage writes, and trace IDs in Query.
7. Gradually migrate applications to the new collector Service.
8. Monitor duplicates, sampling, latency, and storage load.
9. Decommission all-in-one after confirming no traffic or pending data writes remain.
10. Keep the old configuration available for rollback during the defined transition window.

If adding Kafka, execute it as a separate architectural change. Create topics, ACLs, replication, and retention; run consumers/ingesters; verify lag and replay; only then switch the collector exporter from direct storage to Kafka. Do not change the write path, storage schema, and Query simultaneously without a way to isolate the source of errors.

## 16. Common Issues by Topology

| Symptom | All-in-one | Separate Collector/Query | With Kafka/Ingester |
|---|---|---|---|
| Not receiving OTLP | Check receiver, Service, and pod ports | Check collector Service, endpoints, and readiness | Check collector and Kafka exporter |
| UI cannot find traces | Check exporter and Query use the same storage | Check collector writes to and Query reads from the same backend | Check consumer lag, ingester writes, and Query |
| Pod restart disrupts all functions | Ingest and Query share the same process | Only the restarted pod's role is affected | Check individual roles and brokers |
| Storage overloaded | Collector and Query both suffer resource contention | Queue/retry in collector, Query latency | Lag grows; Kafka absorbs within retention limits |
| Increased query load | Can contend for CPU with ingest | Scale Query, check storage search | Similar to separated model; ingester is independent |
| Duplicates after replay | Check exporter retries | Check retries and partial bulk failures | Check offsets, replay range, and idempotency |

Diagnose along the data flow: confirm applications are sending OTLP; check the receiver; inspect processors and exporters; check Kafka if present; verify storage receives data; and finally query by trace ID. For UI errors, check Query and storage before concluding collector is not sending traces.

## 17. Pre-Production Model Selection Checklist

- Identify whether the environment is development, staging, or production.
- Estimate spans/second, payload sizes, and bursts.
- Define HA, RPO, RTO, and retention requirements.
- Choose all-in-one only when its failure blast radius and scaling limits are acceptable.
- Separate collector and Query when independent scaling, rollouts, and resource isolation are required.
- Add Kafka/ingester only when buffering, decoupling, or replay is needed.
- Verify the components exist in the Jaeger v2 distribution and the config schema matches the release.
- Use a shared storage backend for both write and read paths.
- Design Services, Ingress, TLS, authentication, and NetworkPolicies per role.
- Configure resource requests/limits, HPA, readiness, PDB, and topology spread.
- Monitor collector queues, refused spans, Query latency, storage health, and consumer lag.
- Test restarts, node failures, storage outages, replay, and rollbacks.
- Do not treat replica count or Kafka ACKs as the sole proof that traces are queryable.

All-in-one reduces component count and fits small environments, while separating collector and Query allows ingestion and querying to scale independently. Ingester is only required when Kafka or an equivalent message buffer sits on the write path. In Jaeger v2, clearly define which role receives OTLP, which writes to storage, and which serves queries; then deploy each role with suitable configuration, resources, Services, and recovery policies. Choosing the topology based on traffic, availability needs, and operational maturity ensures Kubernetes meets current demands with a clear path to scale.
