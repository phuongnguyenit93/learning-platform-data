# Deployment Control Components and Traffic Processing Components

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, learners explore how to turn an artifact, configuration, and target environment into a running application version serving users, while choosing rollout strategies, verifying health, and validating post-release outcomes. To execute this workflow, a deployment platform typically relies on two coordinating groups of components: **control components** that determine the desired state and orchestrate changes, and **traffic-processing components** that receive and forward real requests to application versions.

These two groups are commonly called the control plane and the data plane. Understanding their boundaries and coordination helps teams identify which component makes decisions, which component enforces them, and where to inspect when a deployment reports success yet users still encounter errors.

After this lesson, learners can distinguish the control plane from the data plane; identify the roles of deployment controllers, schedulers, agents, service discovery, load balancers, gateways, and proxies; describe the flow from a deployment request to the new version receiving traffic; and diagnose common failures at the boundary between deployment state and traffic paths.

## 1. Two Planes with Two Distinct Responsibilities

The **control plane** manages system state, policies, and decisions. It accepts deployment requests, stores desired state, schedules resources, orchestrates rollouts, updates routing configurations, and evaluates outcomes via observability signals.

The **data plane** (or traffic-processing plane) sits directly on the traffic path. It receives connections or requests, applies distributed configuration, and forwards traffic to appropriate endpoints. Depending on the platform, the data plane may perform load balancing, TLS termination, host or path routing, rate limiting, authentication, retries, or telemetry recording.

| Perspective | Control Plane | Data Plane |
|---|---|---|
| Core question | What state should the system be in, and how must it change? | Where should the current request or packet go, and how should it be processed? |
| Responsibilities | Receive requests, store desired state, schedule, orchestrate rollouts, generate and distribute config | Receive traffic, select endpoints, forward requests, apply runtime policies |
| Inputs | Manifests, release records, policies, cluster state, health signals | Packets, connections, HTTP requests, received routing configuration |
| Outputs | Desired workloads, routing configs, decisions to proceed or halt rollouts | Responses, forwarded connections, metrics, logs, and traces |
| Operating rhythm | Event-driven, reconciliation cycles, or configuration changes | Continuous on every connection, packet, or request |
| Examples | Deployment controller, scheduler, gateway controller, service mesh control plane | Load balancer, ingress proxy, API gateway runtime, Envoy proxy, node forwarding |

You can think of the control plane as deciding whether a new version qualifies to receive 10% of traffic, while the data plane actually forwards requests to that version.

The two planes are closely linked, yet not interchangeable. The control plane can update policies without touching individual requests. The data plane can continue forwarding traffic using its latest received configuration even if the control plane becomes temporarily unreachable. Behavior during disconnection depends on the product and configured policies.

**Terminology note:** "data plane" in this lesson refers to the platform's traffic-processing path. It does not mean the application's business database. An application may have its own database, while the gateway or service mesh data plane still consists of proxies forwarding requests.

## 2. Components Typically Belonging to the Control Plane

The control plane may consist of multiple separate services or controllers. Not every platform includes all components listed below; exact names and boundaries depend on the architecture.

| Component | Responsibility | Example Tasks |
|---|---|---|
| Deployment API or management UI | Receives deployment requests and checks permissions | Accepts manifests, release requests, or promote commands |
| Desired-state store | Stores the version and configuration the system should reach | Stores replica counts, image digests, policies, or routing revisions |
| Release orchestrator | Coordinates stages of a release | Runs pre-checks, canaries, approval gates, and post-checks |
| Deployment controller | Compares actual state against desired state and issues corrective actions | Creates new ReplicaSets, adjusts instance counts, or pauses rollouts |
| Scheduler or placement engine | Selects nodes, zones, or resource pools to run workloads | Places Pods onto nodes with sufficient CPU and memory |
| Node agent or runtime agent | Receives commands on a node and executes local tasks | Pulls images, starts containers, reports status |
| Service discovery/controller | Tracks servable endpoints and builds endpoint lists | Updates EndpointSlices when Pods become ready or terminate |
| Traffic/gateway controller | Translates routing policies into load balancer or proxy configurations | Updates hosts, paths, backends, TLS, and traffic weights |
| Policy and approval service | Enforces conditions under which releases are allowed | Verifies artifact signatures, change approvals, or environment limits |

Deployment controllers typically operate via a reconciliation loop. They read desired state, observe actual state, compute differences, and perform actions to move the system closer to desired state. Controllers may rerun repeatedly; therefore, operations must be idempotent or track progress to avoid unintended duplicate effects.

The release orchestrator and deployment controller can be two separate components. The orchestrator manages high-level release workflows, such as deciding when to promote from staging to canary or when approval is required. The controller focuses on maintaining a specific resource type or state. In a smaller platform, both responsibilities may live in a single service.

The node agent bridges cluster-level decisions and actions on the host running the workload. The agent pulls images, creates containers, or reports readiness. It is not necessarily part of the traffic data plane: starting an application and forwarding requests to it are distinct responsibilities.

## 3. Components Typically Belonging to the Data Plane

The data plane comprises components on the traffic path or directly processing traffic. They are typically optimized for continuous execution, low latency, and high throughput.

| Component | Traffic-Processing Role | Typical Source of Configuration |
|---|---|---|
| External load balancer | Accepts external connections and distributes them to downstream targets | Cloud controller, management API, or infrastructure config |
| Ingress or gateway proxy | Routes HTTP/TCP by host, path, header, or listener | Gateway/Ingress controller |
| Service proxy or node forwarding | Forwards traffic to a service endpoint on the internal network | Service discovery, controller, or platform networking |
| Service mesh proxy | Forwards inter-service requests and enforces communication policies | Service mesh control plane |
| Application server | Processes business logic after receiving requests | Application runtime configuration |
| DNS resolver and name resolution | Helps clients locate target addresses by service name | DNS control system or DNS provider |

Some products include both a management interface and a traffic-processing daemon. For instance, an API gateway may expose a control API for declaring routes, while the gateway proxy executes request routing. Likewise, a cloud load balancer controller may create or update load balancers, while the provider-operated load balancer directly forwards connections.

Not every request traverses every layer. An internal request may pass directly through a service proxy; an external request may pass through an external load balancer, a gateway, and then the service. Architecture must map the actual path to know where TLS, authentication, rate limiting, retries, and observability are enforced.

## 4. Control Plane Supplies Configuration; Data Plane Enforces It

Coordination typically unfolds in the following sequence:

1. An operator or pipeline submits a deployment request specifying the artifact, configuration, environment, and rollout strategy.
2. The control plane authenticates the request, stores desired state, and creates a release/deployment record.
3. The deployment controller creates or updates workloads; the scheduler selects placement; the node agent pulls the artifact and starts the application.
4. The application starts and executes readiness checks. Only instances meeting criteria are published as ready endpoints.
5. Service discovery and the traffic controller update backend lists or routing policies.
6. Gateways, load balancers, or proxies receive the new configuration and begin forwarding traffic per the chosen strategy.
7. Observability collects health checks, error rates, latency, and business signals.
8. The control plane uses those outcomes to continue the rollout, hold traffic shares, halt, or trigger recovery.

~~~mermaid
flowchart TD
    A["Pipeline or operator"] --> B["Control plane: receives release request"]
    B --> C["Desired state and release record"]
    C --> D["Deployment controller"]
    D --> E["Scheduler and node agent"]
    E --> F["New instances start"]
    F --> G["Readiness check"]
    G -->|Passed| H["Service discovery updates endpoints"]
    G -->|Failed| I["Report error state"]
    H --> J["Traffic controller generates routing config"]
    J --> K["Data plane: gateway, load balancer, proxy"]
    K --> L["Requests reach new version"]
    L --> M["Metrics, logs, traces"]
    M --> N["Control plane evaluates rollout"]
    N -->|Healthy| O["Continue or complete rollout"]
    N -->|Unhealthy| P["Halt, reduce traffic, or recover"]
    I --> N
~~~

A critical point is that **workload readiness** and **traffic routed to the workload** are two different states. A Pod may be Ready yet not yet present in the load balancer's backends. Conversely, a proxy may briefly retain an old endpoint after the old instance has begun shutting down. Deployment workflows must verify both sides.

## 5. Example with Kubernetes

Kubernetes illustrates the separation between control components and execution components fairly clearly. A Deployment describes the desired state of an application; the Deployment controller and ReplicaSet controller create workloads; the scheduler selects nodes; kubelet on each node instructs the container runtime to run containers. Services and networking provide stable access paths to matching Pods.

The condensed example below declares three replicas of a checkout API and a Service selecting Pods by label:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: api
          image: registry.example/checkout-api:2.4.1
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: checkout-api
spec:
  selector:
    app: checkout-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

In this example:

- **Deployment API** accepts the manifest and stores desired state.
- **Deployment controller** creates a new ReplicaSet to reach the requested replica count.
- **Scheduler** selects nodes for unassigned Pods.
- **Kubelet and container runtime** on nodes pull images and run containers.
- **Readiness probe** determines whether a container is eligible to receive traffic.
- **EndpointSlice controller** updates the Service's endpoint list based on Pods and readiness status.
- **Service data path** forwards traffic to an eligible endpoint. Depending on cluster setup, forwarding may be handled by kube-proxy with iptables/IPVS or an alternative eBPF-based networking implementation.
- **Ingress or Gateway controller** may configure a load balancer/proxy to accept external traffic and route it to the Service.

The Kubernetes control plane typically includes the API server, etcd, scheduler, and controller managers. Kubelet is a node agent; it executes assigned workload states and reports status back to the control plane. Kube-proxy is a common service networking implementation, though clusters may use alternative networking solutions. Therefore, do not assume every cluster runs identical processes or identical traffic paths.

In a system using the Gateway API, the Gateway controller watches Gateway and HTTPRoute resources and configures the corresponding data plane. The gateway proxy actually receives requests and applies routes. The controller may report that configuration was accepted, yet you still must verify that the proxy received the config and backends are actually working.

## 6. Traffic Orchestration Across Rollout Strategies

The control plane decides how traffic shifts between versions. The data plane executes that decision on live requests.

| Strategy | What the Control Plane Orchestrates | What the Data Plane Executes | What to Verify |
|---|---|---|---|
| Rolling deployment | Replaces instances in batches, bounding concurrent new/old instances | Distributes requests to published endpoints | Old endpoints are withdrawn on time; new endpoints receive traffic only when Ready |
| Blue-green | Prepares the new environment and decides when to switch targets | Shifts traffic from blue to green or back | Routes, sessions, data, and long-lived connections remain compatible after cutover |
| Canary | Sets a small traffic percentage for the new version and increases on thresholds | Selects backends by weight or routing rules | Actual split approximates desired share; metrics are segmented by version |
| Feature flag | Decides which user cohorts have a feature enabled | Application or gateway evaluates flag rules if implemented at that layer | Flags are not confused with version switching; flag state is traceable |

With canary, the control plane may request 5% of traffic to the new version. The traffic controller distributes this configuration to gateways or proxies. Proxies then select backends per request. After an observation window, the system analyzes error rate, latency, and business metrics; if thresholds pass, the control plane raises the share to 20%, 50%, and 100%. If they fail, it stops increasing traffic and may drop the share back to 0%.

Declared weights do not necessarily match exact observed request ratios in every time window. Long-lived connections, session affinity, low request volume, or load-balancing algorithms can cause actual shares to fluctuate. When evaluating a canary, use sufficient duration and statistically meaningful traffic volume, segmented by backend version.

## 7. Readiness, Health Checks, and Endpoint Status

A deployment controller needs to know whether a workload has started; a traffic controller needs to know which endpoints are allowed to receive requests. These two needs are related but distinct.

- **Startup check** confirms the application has finished initialization. It helps when applications take time to load data or warm caches.
- **Liveness check** detects hung or unrecoverable processes and can trigger a restart.
- **Readiness check** determines whether an instance can accept traffic. Unready instances generally should not be added to serving endpoints.
- **Smoke test** exercises critical functional flows post-deployment, typically at the service level or from a client perspective.
- **Synthetic monitoring** periodically simulates user behavior to catch failures outside internal health check paths.

Readiness does not prove every business operation works. An endpoint may respond successfully on `/ready` while payment operations fail due to a disrupted dependency. Therefore, combine instance-level checks with business-flow checks and live metrics.

When an instance stops serving, the control plane or service discovery must update endpoint status; the data plane must stop sending new requests to that instance. For in-flight requests, long-lived connections, or draining, graceful shutdown policies are needed to avoid cutting off active transactions.

## 8. Configuration Boundaries and Convergence Timing

The control plane may persist desired state before every data-plane component receives the new configuration. Configuration distribution is typically asynchronous. Briefly, different proxies may run different config revisions.

This creates eventual consistency: components converge on the desired configuration if distribution succeeds and no competing changes occur. Systems should track published revisions, the revision received by each proxy, and configuration application status.

For example, the traffic controller updates a route to send 10% of requests to backend v2. One gateway receives the new configuration while another still holds the old revision. Traffic passing through the two gateways may behave differently for a brief period. If the control plane marks a rollout complete the moment it writes the configuration, operations teams might miss the window before the data plane converges.

Helpful practices include:

1. Attaching revisions or versions to routing configurations.
2. Recording when the control plane publishes a configuration and when each proxy confirms application.
3. Completing a rollout step only after required convergence conditions are met.
4. Using atomic updates or controlled traffic shifting when supported by the platform.
5. Setting timeouts and alerts when a proxy fails to receive or apply configuration.
6. Retaining the ability to revert to a prior revision or apply a safe fallback configuration on error.

Not every system guarantees all proxies switch configurations simultaneously. Completion criteria should match the system's consistency model and the service's risk profile.

## 9. Common Failures at the Control Plane and Data Plane Boundary

| Symptom | Possible Cause | Where to Inspect |
|---|---|---|
| Deployment reports success but users still see the old version | Route unchanged, DNS cached, gateway hasn't received config, or traffic still hitting old backends | Release record, route revision, proxy config, DNS, and live backends |
| Pod is Ready but requests return 503 | Service has no endpoints, wrong selector, gateway cannot reach backend, or policy blocks traffic | Pod labels, EndpointSlice, Service, gateway cluster, and network policies |
| New Pod runs but receives no traffic | Readiness not met, endpoint unpublished, or canary weight is 0 | Probes, endpoint status, routing weights |
| Canary set to 5% but metrics show 0% or nearly 100% | Proxy hasn't received config, sticky sessions, low request count, or connection-based balancing | Config revision, per-version request count, session affinity |
| Some requests hit terminated instances | Slow endpoint withdrawal, connection pooling, or incomplete connection drain | Endpoint updates, graceful shutdown, proxy connection state |
| Control plane unreachable yet traffic continues | Data plane continues using latest cached configuration | Control-plane health, config age, proxy status, and failover policy |
| Gateways handle routes differently | Configuration not converged or inconsistent revisions | Config version on each gateway and ACK/NACK status |
| Rollout stalls even though instances are healthy | Controller missing status updates, approval gate pending, or overly strict completion rules | Controller events, pipeline gates, rollout status, and telemetry |

During investigation, pinpoint where in the chain the failure occurred: request not accepted by control plane, workload not running, endpoint unpublished, traffic config undistributed, or data plane forwarded the request but the application failed to handle it. This layered triage prevents modifying the wrong component and widening the outage.

## 10. Observing Both Planes with Separate Signals

To confirm a deployment is truly complete, observe both the control plane and the data plane.

| Signal Group | Control Plane | Data Plane |
|---|---|---|
| State | Desired replicas, available replicas, rollout phase, controller queue | Active backend count, proxy config revision, connection state |
| Errors | Reconciliation errors, scheduling failures, API errors, approval timeouts | HTTP 5xx, upstream resets, connection timeouts, TLS errors |
| Latency | Reconciliation time, scheduler wait time, config distribution time | Request latency, upstream latency, handshake latency |
| Scalability | Pending event count, controller throughput, API saturation | Request rate, connection count, proxy CPU/memory |
| Evidence | Release ID, deployment events, desired-state revision | Request ID, route/backend, response code, proxy revision |

Logs and traces should carry correlation metadata such as release ID, deployment ID, application version, and config revision. When a request fails, teams can trace from the gateway to the backend, application version, and corresponding deployment.

Dashboards should automatically answer questions such as:

- Which version and replica count is the control plane requesting?
- How many instances are actually ready?
- How many endpoints are published for the service?
- Have all proxies received the same routing revision?
- What traffic shares are hitting each version?
- Do the new version's error rate and latency differ from baseline?
- Are any controllers, schedulers, or gateways reporting errors?

Do not rely solely on a single aggregate status like "deployment green." Aggregate status should be derived from verifiable conditions at each layer.

## 11. Security and Reliability Between the Two Planes

The control plane usually holds permissions to change workloads, configurations, and traffic, making it a high-value target. The data plane handles live traffic directly and must be protected against malicious requests, overload, and misconfiguration.

Principles to apply:

- **Control API authorization:** only authorized pipelines or personnel may create releases, adjust replicas, edit routes, or promote versions.
- **Component authentication:** agents and proxies must verify identity when connecting to control services; avoid unrestricted shared credentials.
- **Configuration protection:** configurations must be versioned, validated, and audited for change history. Secrets are referenced from secret management systems rather than written directly into manifests or logs.
- **Distribution channel protection:** use TLS and appropriate authentication when the control plane pushes config to agents or proxies.
- **Policy enforcement:** constrain hosts, backends, ports, access permissions, and traffic scopes that a release can alter.
- **Blast radius containment:** batched rollouts, canaries, or rate limits reduce blast radius if a new config or version is faulty.
- **Safe configuration retention:** define whether the data plane keeps the latest config, rejects new configs, or enters fail-safe mode when disconnected from the control plane.

Choosing fail-open versus fail-closed depends on functionality. For a security policy, continuing to permit traffic when verification is unavailable can be dangerous. For a connectivity-critical service, dropping all traffic when the control plane disconnects may cause unnecessary outages. Decisions must match the service's risk and requirements.

## 12. Example: Canary Release for a Checkout API

A team prepares to release version `2.4.1` of the checkout API. Version `2.4.0` currently serves 100% of production traffic.

**Preparation phase:** The pipeline checks the artifact digest, production config, schema compatibility, and deployment permissions. The control plane creates a release record with deployment ID, version, and intended routing policy.

**Workload creation phase:** The deployment controller requests new `2.4.1` instances. The scheduler places them on nodes; node agents pull the image and launch containers. Readiness checks confirm new instances can accept requests. Service discovery publishes corresponding endpoints.

**Canary phase:** The traffic controller sends a new routing revision to gateways/proxies: 95% of requests to `2.4.0` and 5% to `2.4.1`. The data plane executes request distribution. Dashboards segment metrics by backend version and record the active config revision.

**Evaluation phase:** After an observation window, the control plane checks error rate, p95 latency, checkout success rate, and downstream errors. If thresholds pass, it raises the canary share to 20%, 50%, and 100%. Each step verifies that proxies received the config and live traffic matches expectations.

**Recovery phase if errors occur:** If payment failure rates spike, the control plane halts the rollout and instructs routes to shift traffic back to `2.4.0`. The data plane applies the new routing revision; the system verifies new requests no longer hit `2.4.1`, open connections drain properly, and metrics return to acceptable levels. The team then traces the deployment ID, route revision, and logs to identify the root cause.

In this example, successful Pod creation confirms only part of the work. The release is only considered complete when workloads are ready, endpoints are updated, proxies hold the right configuration, live traffic distributes as intended, and post-release metrics meet requirements.

## 13. Design and Verification Principles

An operable deployment architecture keeps a clear boundary between decision-making and execution:

1. Store desired state and release records with clear identifiers.
2. Design controllers around the reconciliation model; handle retries and idempotent operations safely.
3. Separate starting workloads from admitting endpoints into traffic.
4. Use readiness and service discovery to publish servable endpoints.
5. Distribute versioned routing policies and track application status in the data plane.
6. Increase traffic only after workloads, endpoints, and proxies satisfy required conditions.
7. Observe controller status, endpoints, proxies, and business outcomes separately.
8. Prepare procedures to halt rollouts, withdraw endpoints, drain connections, and shift traffic back to a stable version.
9. Enforce authorization and secure control APIs, agents, proxies, and config distribution channels.
10. Test scenarios involving control plane loss, slow proxy config propagation, and unhealthy backends.

### Pre-Completion Deployment Checklist

- [ ] Release request specifies artifact, configuration, environment, and rollout strategy.
- [ ] Control plane has accepted and stored desired state.
- [ ] Controller and scheduler have completed workload creation steps.
- [ ] New instances meet readiness per service criteria.
- [ ] Service discovery has published accurate endpoints.
- [ ] Gateways, load balancers, or proxies have received the desired routing revision.
- [ ] Live traffic reaches the right backends in the intended rollout proportions.
- [ ] Error rate, latency, and business metrics meet thresholds.
- [ ] Rollout can be halted and traffic reverted if anomalies appear.
- [ ] Release ID, deployment events, and config revisions are stored for traceability.

## 14. Conclusion

The control plane manages desired state and orchestrates changes; the data plane enforces configuration on the traffic path. Deployment controllers create workloads, schedulers choose placement, node agents run applications, service discovery publishes endpoints, and traffic controllers update policies for gateways or proxies. Traffic-processing components then receive requests and forward them to backends according to applied configuration.

A deployment process is reliable only when both planes coordinate properly. Applications must run and be ready; endpoints must be published; traffic configurations must converge; live requests must reach the intended versions; and systems must observe outcomes to decide whether to advance the rollout or recover. By tracking each step with its release ID and revision, teams can pinpoint failures accurately and govern releases more safely.
