# DaemonSet, Deployment, and Sidecar: Scope of Responsibility

OpenTelemetry Collector can be deployed in several forms on Kubernetes. Three common models are **DaemonSet**, **Deployment gateway**, and **sidecar**. They differ in collection scope, telemetry ingestion location, scaling behavior, isolation level, and operational cost.

No single model fits every signal. DaemonSet fits node-bound telemetry and near-application ingestion; Deployment fits a centralized gateway for processing, routing, and exporting; sidecar fits when each workload requires its own dedicated Collector inside the same Pod. Production systems frequently combine these models.

## 1. Collector Agent and Collector Gateway

Before choosing a Kubernetes workload type, distinguish two deployment roles:

- **Agent:** A Collector running close to telemetry producers, typically receiving data from local applications or the host node.
- **Gateway:** A Collector running as a centralized service, receiving telemetry from multiple agents or applications, processing it, and sending it to backends.

~~~mermaid
flowchart TD
    subgraph N1["Node A"]
      A1["orders Pod"] --> AG1["Collector DaemonSet"]
      A2["payments Pod"] --> AG1
    end
    subgraph N2["Node B"]
      B1["inventory Pod"] --> AG2["Collector DaemonSet"]
    end
    AG1 --> GW["Collector Gateway Deployment"]
    AG2 --> GW
    GW --> B["Observability backends"]
~~~

Agent and gateway are logical roles. Agents are commonly deployed as DaemonSets or sidecars; gateways are commonly deployed as Deployments. Do not equate the agent role exclusively with a single Kubernetes object type.

## 2. DaemonSet: One Collector per Node

A DaemonSet ensures one Pod is scheduled on every node matching its selector, affinity, tolerations, and other constraints. When a node is added, Kubernetes creates a DaemonSet Pod on that node; when a node is removed, the corresponding Pod is reclaimed.

This model fits Collectors that need visibility into node-level resources or logs:

- Reading container logs from the node's filesystem.
- Collecting host metrics such as CPU, memory, filesystem, and network.
- Collecting node-level runtime/container information.
- Receiving OTLP from applications on the same node via an internal endpoint.
- Attaching node and Kubernetes workload metadata to telemetry.

~~~mermaid
flowchart TD
    subgraph NODE["Kubernetes node"]
      APP1["Application Pod A"]
      APP2["Application Pod B"]
      LOGS["Container log files"]
      HOST["Host metrics"]
      OTEL["Collector DaemonSet Pod"]
      APP1 -->|"OTLP"| OTEL
      APP2 -->|"OTLP"| OTEL
      LOGS --> OTEL
      HOST --> OTEL
    end
    OTEL --> GW["Gateway or backend"]
~~~

A DaemonSet reduces the number of endpoints applications need to know if they send telemetry to the local Collector. It also enables collecting logs and host metrics that a sidecar inside an individual application cannot fully observe.

### 2.1. Advantages of DaemonSet

- Collector count scales with node count rather than application Pod count.
- Can access log files and host information according to granted permissions.
- Collects host metrics directly on the node.
- Applications on the same node can share a common agent.
- When a workload is rescheduled to another node, it uses the new node's agent.

### 2.2. Limitations of DaemonSet

- An agent on a node may receive heavy load if that node hosts many Pods.
- The Pod requires permissions and volume mounts to read logs or inspect the host; broad permissions increase blast radius if the Pod is compromised.
- Not all nodes necessarily share identical runtime configurations or log paths.
- If applications send to a node address rather than a stable endpoint, discovery and ports must be managed.
- A DaemonSet does not automatically form an HA gateway; each Pod only processes the load sent to it.

Do not grant `privileged`, `hostPath`, or `hostNetwork` access if features do not require them. If reading container logs is needed, mount only required directories read-only and restrict service account permissions.

## 3. DaemonSet Example for a Collector Agent

The manifest below illustrates a basic DaemonSet workload. Replace ConfigMap and image with your actual Collector configuration, distribution, and version.

~~~yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: otel-agent
  namespace: observability
spec:
  selector:
    matchLabels:
      app: otel-agent
  template:
    metadata:
      labels:
        app: otel-agent
    spec:
      serviceAccountName: otel-agent
      containers:
        - name: collector
          image: otel/opentelemetry-collector-contrib:<version>
          args:
            - --config=/conf/collector.yaml
          ports:
            - name: otlp-grpc
              containerPort: 4317
              hostPort: 4317
              protocol: TCP
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: "1"
              memory: 512Mi
          volumeMounts:
            - name: config
              mountPath: /conf
              readOnly: true
            - name: container-logs
              mountPath: /var/log
              readOnly: true
      volumes:
        - name: config
          configMap:
            name: otel-agent-config
        - name: container-logs
          hostPath:
            path: /var/log
            type: Directory
~~~

Key considerations:

- The example uses `hostPort` to illustrate a node-level endpoint; actual deployments may choose a Service, `hostNetwork`, or another discovery mechanism.
- If every node must receive OTLP, ensure applications route to the correct running node.
- `hostPort` can conflict if multiple workloads use the same port; having only one DaemonSet Pod per node usually prevents conflicts among replicas of the same DaemonSet, though other agents must be checked.
- Container log paths vary by runtime and node configuration.
- Use a specific image tag or tested digest; avoid the `latest` tag.
- Enable TLS/authentication if endpoints can be reached by untrusted workloads.

## 4. Deployment: Centralized Collector Gateway

A Deployment manages one or more Pod replicas according to desired state. Combined with a Service, it provides a stable endpoint for agents and applications to send telemetry to the gateway.

Gateways typically handle:

- Receiving OTLP from multiple nodes or services.
- Standardizing Resource and attributes.
- Redaction, filtering, and routing.
- Tail sampling when decisions require a complete trace.
- Batching and retrying toward backends.
- Fan-out to multiple exporters.
- Centralized management of backend credentials and connections.

~~~mermaid
flowchart LR
    A["Node agent A"] --> S["Gateway Service"]
    B["Node agent B"] --> S
    C["Application Pod"] --> S
    S --> G1["Gateway replica 1"]
    S --> G2["Gateway replica 2"]
    G1 --> E["Backend exporters"]
    G2 --> E
~~~

A Deployment allows scaling the gateway with traffic. However, increasing replicas does not automatically guarantee correctness for all stateful processing. Processors that aggregate data per trace or hold state must be paired with routing and affinity mechanisms.

### 4.1. Advantages of Gateway

- Centralized exporter configuration and credentials.
- Easy to swap backends without updating individual applications.
- Ability to separate policies by signal or destination.
- Scales independently from applications.
- Reduces the number of applications connecting directly to backends.
- Easier to monitor export health and queues in one dedicated tier.

### 4.2. Limitations of Gateway

- Adds an extra network hop, which can increase latency.
- Can become a bottleneck if CPU, memory, or queues are insufficient.
- Losing connectivity to the gateway can affect many applications simultaneously.
- Requires designing load balancing, autoscaling, rollouts, and disruption budgets.
- Certain stateful processors fail to work properly when requests of the same trace hit different replicas.

## 5. Gateway Deployment and Service Example

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: otel-gateway
  namespace: observability
spec:
  replicas: 3
  selector:
    matchLabels:
      app: otel-gateway
  template:
    metadata:
      labels:
        app: otel-gateway
    spec:
      serviceAccountName: otel-gateway
      containers:
        - name: collector
          image: otel/opentelemetry-collector-contrib:<version>
          args:
            - --config=/conf/gateway.yaml
          ports:
            - name: otlp-grpc
              containerPort: 4317
              protocol: TCP
            - name: otlp-http
              containerPort: 4318
              protocol: TCP
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              cpu: "2"
              memory: 2Gi
          volumeMounts:
            - name: config
              mountPath: /conf
              readOnly: true
      volumes:
        - name: config
          configMap:
            name: otel-gateway-config
---
apiVersion: v1
kind: Service
metadata:
  name: otel-gateway
  namespace: observability
spec:
  selector:
    app: otel-gateway
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: otlp-grpc
    - name: otlp-http
      port: 4318
      targetPort: otlp-http
~~~

The Service provides internal DNS so agents and applications can send OTLP. In production, configure NetworkPolicy so only approved workloads can reach telemetry ingestion ports.

Three replicas in the example is illustrative, not a fixed recommendation. Replica count must be based on throughput, payload size, processors, queues, target latency, and backend capacity.

## 6. Sidecar: One Collector in Each Application Pod

A sidecar is an auxiliary container running in the same Pod as the application. Containers in a Pod share a network namespace and can communicate via `localhost`. Applications can send OTLP to the Collector sidecar without knowing node or gateway addresses.

~~~mermaid
flowchart LR
    subgraph POD["Application Pod"]
      APP["Spring Boot container"]
      SIDE["Collector sidecar"]
      APP -->|"localhost:4317"| SIDE
    end
    SIDE --> GW["Collector gateway"]
    GW --> BE["Backend"]
~~~

Sidecars fit when each workload needs distinct configurations or telemetry policies—for example, a service requiring custom filters, Pod-specific enrichment, or local buffering.

### 6.1. Advantages of Sidecar

- Applications send to `localhost`, simplifying endpoint configuration.
- Can be configured independently per workload or workload group.
- Avoids sharing one agent across applications with different trust levels.
- Can process telemetry before sending to the gateway.
- Shares the Pod lifecycle, making it easy to tie to the workload.

### 6.2. Limitations of Sidecar

- Every application Pod adds a Collector process.
- CPU and memory scale linearly with Pod count.
- Operational overhead increases due to more configs, containers, and logs.
- When applications autoscale, sidecar Collector counts scale alongside them.
- Upgrades or config changes require rolling out workloads containing sidecars.
- Sidecars do not solve node-wide host metrics or container log collection by themselves.

Sidecars can make sense for workloads requiring high isolation or with moderate Pod counts. In clusters with thousands of Pods, carefully calculate the overhead of running a Collector inside every Pod.

## 7. Sidecar Example in a Pod

A Kubernetes Pod can declare the application container and Collector container in the same `containers` list:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api
  namespace: applications
  labels:
    app: orders-api
spec:
  containers:
    - name: application
      image: registry.example.com/orders-api:<version>
      env:
        - name: OTEL_EXPORTER_OTLP_ENDPOINT
          value: http://127.0.0.1:4317
        - name: OTEL_EXPORTER_OTLP_PROTOCOL
          value: grpc
      ports:
        - containerPort: 8080

    - name: otel-sidecar
      image: otel/opentelemetry-collector-contrib:<version>
      args:
        - --config=/conf/sidecar.yaml
      ports:
        - name: otlp-grpc
          containerPort: 4317
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
        limits:
          cpu: 500m
          memory: 512Mi
      volumeMounts:
        - name: collector-config
          mountPath: /conf
          readOnly: true

  volumes:
    - name: collector-config
      configMap:
        name: orders-otel-sidecar
~~~

In the example, the application sends OTLP to `localhost` because containers in the same Pod share the network namespace. The Collector sidecar can then export to a gateway Service.

This illustrative Pod omits readiness/liveness probes, `securityContext`, TLS, authentication, and queue storage volumes. Add these settings based on operational requirements and your Collector distribution.

## 8. Comparing Scopes of Responsibility

| Criterion | DaemonSet Agent | Deployment Gateway | Sidecar |
|---|---|---|---|
| Scope | Per node | Centralized service cluster | Per application Pod |
| Primary goal | Host/node telemetry and near-node ingestion | Centralized processing, routing, exporting | Per-workload isolation and processing |
| Collector count | Roughly equal to node count | Configured replica count | Roughly equal to application Pod count |
| Host metrics | Suitable | Not direct without separate receiver/host access | Usually unsuitable |
| Container log files | Suitable with `hostPath` and proper permissions | Usually not direct | Only when explicitly mounted/shared |
| Configuration | Usually shared per node | Centralized per gateway | Can be unique per workload |
| Overhead | Per node | Per gateway replica | Per application Pod |
| Scaling | By node count and node load | Scales independently with ingest load | Scales with application Pod count |
| Workload isolation | Moderate | Lower at the shared gateway tier | Higher between Pods |
| Use cases | Logs, host metrics, node-local agent | Tail sampling, routing, exporting | Workloads with custom policies |

## 9. Combining DaemonSet and Gateway

A common topology uses a DaemonSet to receive telemetry from applications on each node and a gateway for centralized processing.

~~~mermaid
flowchart TD
    subgraph CLUSTER["Kubernetes cluster"]
      subgraph NA["Node A"]
        P1["orders Pod"]
        P2["payments Pod"]
        D1["Collector DaemonSet"]
        P1 --> D1
        P2 --> D1
      end
      subgraph NB["Node B"]
        P3["inventory Pod"]
        D2["Collector DaemonSet"]
        P3 --> D2
      end
      S["Gateway Service"]
      G1["Gateway Deployment replica A"]
      G2["Gateway Deployment replica B"]
      D1 --> S
      D2 --> S
      S --> G1
      S --> G2
    end
    G1 --> BE["Backends"]
    G2 --> BE
~~~

Suggested division of responsibilities:

- DaemonSet receives OTLP from workloads on the same node, reads container logs, and collects host metrics.
- Gateway enforces shared policies, tail sampling, redaction, routing, and exporting.
- Backends receive telemetry processed per pipeline.

This topology separates near-node collection from centralized processing and exporting. Design node-local endpoints so applications reach the right agent. If applications send to a Service randomly balancing across the entire DaemonSet, requests may land on an agent on a different node; when local collection is needed, use node-local routing mechanisms such as host IP, service discovery, or corresponding platform configurations.

## 10. When to Choose Sidecar Instead of DaemonSet?

Sidecar fits when:

- Each application Pod requires a different telemetry policy.
- Applications require a `localhost` endpoint and should not depend on a node agent.
- Queues and export failures must be isolated per workload.
- Workloads have distinct security or trust boundary requirements.
- Pod count and sidecar resource costs fit within budget.

DaemonSet is a better fit when multiple applications on the same node can share an agent and node-level data collection is needed. If every sidecar uses the exact same config, endpoint, and policy, the isolation benefit may not justify running duplicate Collectors everywhere.

Do not pick sidecar merely because `localhost` is easy to configure. Account for maximum Pod count during autoscaling, minimum Collector memory footprint, and total rollout cost.

## 11. Tail Sampling and Trace Affinity Requirements

Tail sampling needs to observe spans of the same trace before deciding whether to keep or drop the trace. If spans of the same trace are distributed across multiple gateway replicas, each replica may see only part of the trace and make incomplete decisions.

For tail sampling at the gateway:

- Route spans by Trace ID so spans of the same trace reach the same collector instance.
- Use a load-balancing exporter or a routing mechanism compatible with the topology.
- Ensure gateways have sufficient memory and decision windows for trace volume.
- Monitor fragmented traces, dropped spans, and sampling decisions.
- Avoid autoscale events or rollouts that destabilize trace distribution during decision windows.

You cannot assume standard Kubernetes Service load balancing will keep all spans of a trace on the same replica. Services distribute connections or requests at the network level without understanding Trace ID semantics.

If tail sampling is not yet needed, gateways can scale more simply behind a Service with multiple replicas. When adding stateful processing, design affinity before increasing replicas.

## 12. Cluster-Level Receivers and Avoiding Duplicate Collection

Some receivers collect cluster-wide data, such as Kubernetes cluster metrics or event streams. Running such a receiver on every gateway replica or every node without leader election or ownership can cause the same data to be collected multiple times.

Distinguish clearly:

- Node-local receivers should run per node, typically via DaemonSet.
- Cluster-wide receivers should have a single active instance or an appropriate leader election mechanism.
- Receivers ingesting OTLP from workloads can run across multiple replicas if data is distributed properly.
- Scraping receivers need target partitioning to avoid having multiple Collectors scrape the same endpoint unintentionally.

When using a multi-replica Deployment for cluster-wide receivers, verify the receiver's target sharding or leader election mechanism. A high replica count does not create sharding automatically.

## 13. Scaling and Resources

Processing telemetry in Collector consumes CPU, memory, network, and file descriptors. Requests/limits must be based on signal types, throughput, payload sizes, processor counts, and exporter counts.

Factors to measure:

- Spans, metric points, and log records per second.
- Average and p95 payload size.
- Sampling rates and metric cardinality.
- Exporter counts, batch sizes, and compression.
- Queue utilization, retries, and export latency.
- Memory used when tail sampling or holding state.
- CPU used for transforms, parsing, regex, or enrichment.

### 13.1. Requests and Limits

- `requests.cpu` and `requests.memory` help the scheduler place Pods on nodes with sufficient resources.
- `limits.cpu` can cause throttling when Collector needs to handle traffic bursts.
- `limits.memory` is a critical boundary; exceeding it can cause the container to be OOMKilled.
- In-memory queues must fit within the memory budget alongside processor state and runtime overhead.

Do not copy requests/limits from examples into production without benchmarking. For gateways, load test at peak levels and observe queues/memory when a backend slows down.

### 13.2. Autoscaling

Gateways can scale via Horizontal Pod Autoscaler if suitable metrics are available. CPU alone may not reflect backlogs or export failures; consider queue utilization, accepted/refused telemetry, and exporter send latency when custom metrics are available.

DaemonSets generally grow with node count; they do not scale to arbitrary replica counts on the same node. If one node experiences excessive load, analyze workload placement, agent configuration, or offload part of the processing to the gateway.

Sidecars scale with application workload replicas. When an application scales from 10 to 100 Pods, Collector counts scale identically.

## 14. High Availability and Rollout

A gateway Deployment should have multiple replicas if backends and workloads must keep sending telemetry when one Pod fails. However, HA also depends on Services, node distribution, PodDisruptionBudgets, readiness, and backend ingestion capacity.

Key considerations:

- Use topology spread constraints or pod anti-affinity to distribute replicas.
- Configure readiness/liveness probes aligned with Collector's health endpoint.
- Use a PodDisruptionBudget to cap simultaneous replica disruptions.
- Configure rolling updates to maintain capacity during rollouts.
- Monitor queues and exporters during Pod termination.
- Provide a sufficient termination grace period for shutdown and flushing according to exporter capabilities.
- Plan for data remaining in in-memory queues when Pods terminate abruptly.

DaemonSets roll out per node; `maxUnavailable` and the update strategy affect how many nodes temporarily lack an agent. For nodes running critical workloads, select appropriate rollout and disruption strategies.

Sidecars update alongside application Pods. This means every application deployment can also modify the Collector; manage sidecar versions and configurations via controlled templates or admission mechanisms.

## 15. Networking and Security

Collector typically receives telemetry from many workloads and may forward it to backends outside the cluster. Clearly define who may send, who may access health/debug endpoints, and which networks data traverses.

Measures:

- Expose OTLP receivers only within required scopes.
- Use TLS or mTLS when crossing trust boundaries.
- Use authentication extensions or corresponding auth mechanisms if endpoints are shared.
- Apply NetworkPolicies for both ingress and egress.
- Use service accounts with least-privilege RBAC.
- Mount certificates/secrets read-only and rotate them according to procedures.
- Do not make debug or pprof endpoints public.
- Restrict `hostPath`, `hostNetwork`, `privileged`, and capabilities.
- Redact sensitive data before exporting to backends.

Sidecars can use `localhost` between the application and Collector, but the path from sidecar to gateway still needs protection across network boundaries. `localhost` does not protect data once it leaves the Pod.

## 16. Kubernetes Metadata and RBAC

Collector may need to attach metadata such as namespace, Pod name, node name, and workload labels to Resource or attributes. The Kubernetes attributes processor typically requires permission to read metadata from the API server and needs to identify Pods using connection information or suitable identifying attributes.

When configuring:

- Use dedicated service accounts for agents/gateways.
- Grant only `get`/`list`/`watch` permissions for actually needed resources.
- Define how Pod metadata is associated with incoming telemetry.
- Avoid injecting all labels/annotations into telemetry if they might contain secrets or create high cardinality.
- Verify metadata remains accurate when traversing proxies, gateways, or NAT.
- With DaemonSets, leverage node identity to narrow lookup scope if supported by the processor.

Do not grant `cluster-admin` to Collector just to make the Kubernetes attributes processor work. Start from minimum permissions per component documentation and verify via audit/RBAC tests.

## 17. ConfigMap, Secret, and Configuration Management

Collector configurations are usually mounted from ConfigMaps. Credentials and private keys should be managed with Secrets or an approved secret provider.

A safe deployment workflow:

1. Store configurations in version control.
2. Validate YAML and components against the exact Collector distribution.
3. Test pipelines with sample data.
4. Create versioned ConfigMaps/Secrets.
5. Roll out DaemonSet, Deployment, or application Pods according to strategy.
6. Verify startup logs, health, and exporters.
7. Monitor dropped data, queues, memory, and backend ingestion.
8. Roll back config/image if telemetry breaks.

Some Collectors support config reloading, but do not assume all changes apply dynamically. Verify reload mechanisms for the deployed version; if restarts are required, perform a controlled rollout.

Do not store tokens or certificate private keys in ConfigMaps. Avoid printing full configurations containing secrets into diagnostic logs.

## 18. Choosing a Topology by Need

| Need | Suggested Model | Reason |
|---|---|---|
| Collecting host CPU/memory/filesystem | DaemonSet | Each node has a local agent |
| Reading container logs on nodes | DaemonSet | Can mount the node's log directory |
| Centralized gateway to multiple backends | Deployment | Centralized scaling and exporter management |
| Trace-based tail sampling | Gateway Deployment with trace affinity | Spans of the same trace must hit the same decision point |
| Distinct policy per application Pod | Sidecar | Isolates configuration and queues per Pod |
| Few workloads needing a `localhost` endpoint | Sidecar | Simple endpoint configuration |
| Cluster-wide events/metrics | Singleton or leader-elected Deployment | Prevents duplicate collection across replicas |
| Many nodes and many services | DaemonSet + gateway | Separates node collection from central processing |

These are initial guidelines. A cluster may combine all three models per signal rather than picking a single model for all traces, metrics, and logs.

## 19. Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Application cannot send OTLP to agent | Wrong node endpoint, port, or receiver bind | Check endpoint, Service/`hostPort`, and receiver logs |
| Sidecar receives no telemetry | App points to wrong `localhost` port or protocol | Check env vars, receiver port, and protocol |
| Container logs missing | Wrong `hostPath` or runtime log path | Check read-only mounts and file paths on the node |
| Host metrics missing | Missing receiver, permissions, or host mounts | Check config, node access, and RBAC |
| Gateway CPU/memory high | Heavy fan-in, expensive transforms, large batches/queues | Measure throughput, processor cost, and queues |
| Trace tail sampling missing spans | Spans of the same trace land on different replicas | Check Trace ID-based routing |
| Kubernetes attributes missing | Wrong RBAC or Pod association | Check service account, Role/ClusterRole, and connection metadata |
| Duplicate logs | DaemonSet `filelog` and app OTLP both send the same event | Map out all ingestion paths |
| Gateway rollout drops telemetry | Replica disruption or unflushed queues | Check PDB, rollout strategy, and shutdown grace period |
| Cluster events duplicated | Multiple replicas running cluster-wide receiver | Check leader election or target sharding |

## 20. Deployment Checklist

- [ ] Determined whether Collector acts as agent, gateway, or sidecar.
- [ ] DaemonSet used only for node-local data or suitable workloads.
- [ ] Gateway Deployment has a stable Service and adequate capacity.
- [ ] Sidecars evaluated against Pod count and resource cost.
- [ ] Selected appropriate receivers for traces, metrics, and logs.
- [ ] Verified local-agent and gateway routing.
- [ ] Tail sampling has trace affinity.
- [ ] Cluster-wide receivers use proper singleton/leader election/sharding.
- [ ] Requests/limits based on benchmarks and memory budgets.
- [ ] Readiness/liveness, rollouts, and PodDisruptionBudget configured.
- [ ] RBAC and service accounts follow least privilege.
- [ ] TLS/mTLS, authentication, and NetworkPolicy properly configured.
- [ ] Secrets excluded from ConfigMaps and source control.
- [ ] ConfigMaps/images versioned with rollback readiness.
- [ ] Dashboards set up for queues, export failures, dropped telemetry, CPU, and memory.
- [ ] Checked for duplicate ingestion across OTLP, stdout, and `filelog` receivers.

## 21. Conclusion

DaemonSet, Deployment, and sidecar address three distinct deployment scopes. A DaemonSet places one Collector per node to ingest telemetry near workloads and collect node-level data. A Deployment creates a centralized gateway for independently scalable processing, routing, and exporting. A sidecar places a Collector in the same Pod as the application to provide a `localhost` endpoint and workload-specific policies.

Choose a model based on signals, trust boundaries, data scope, and scaling needs. For large systems, a DaemonSet combined with a gateway is usually a good starting point; sidecars are reserved for workloads needing isolation or custom configuration. In operations, ensure trace affinity for tail sampling, avoid duplicate cluster-wide receivers, grant least-privilege permissions, and size resources from real load. These choices help Collector ingest telemetry reliably without introducing bottlenecks or security risks to Java/Spring Boot applications.
