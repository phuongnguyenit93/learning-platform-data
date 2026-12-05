# Architecture Evaluation Exercise with Concrete Requirements and Constraints

In the **Architecture Decisions** chapter of **SPRING_CLOUD_KUBERNETES**, this lesson asks you to choose how to integrate Spring with Kubernetes based on a concrete contract. Learners must decide where DiscoveryClient, Spring Cloud LoadBalancer, ConfigMap/Secret sources, Configuration Watcher, and RBAC are needed, while identifying which features can be omitted.

The deliverable is an architecture decision with evidence and acceptance criteria. A plausible diagram does not prove requirements are met; a deployable configuration also does not prove it can operate within the given constraints.

Numbers, application names, and policies in the prompt are hypothetical data for the exercise. The reference solution is one proposed option, not a benchmark result or validated deployment. Configuration examples are based on Spring Cloud Kubernetes 3.3, Spring Cloud Commons 4.3, and JVM applications; when implementing, use a compatible version set and verify behavior for your exact release.

## 1. Prompt: An Ordering System in One Cluster

The team has two engineers responsible for three applications:

| Application | Namespace | Steady Pod count | Responsibility |
| --- | --- | --- | --- |
| `checkout-api` | `commerce` | 12 | Receives order requests, calls inventory and pricing |
| `inventory-api` | `commerce` | 6 | Looks up inventory |
| `pricing-api` | `pricing` | 4 | Returns prices per current business logic |

The cluster has multiple nodes, DNS domain `cluster.local`, a ClusterIP Service for each application, an existing ingress/gateway, and a CNI enforcing NetworkPolicy. The platform team manages the `platform` namespace, DNS, networking, and the telemetry control plane. Business HTTP flows are permitted across namespaces under approved policy.

The three Service names above are unique across the two application namespaces under consideration. The system has no requirement yet for applications to pick Pods themselves by label, zone, or weight. There is no requirement to split every request evenly across all Pods; long-lived HTTP connections and connection pool behavior must be accounted for in measurements.

### 1.1. Behavioral requirements

| Code | Mandatory requirement |
| --- | --- |
| R1 | At a PoC load of 600 requests/second into checkout, the business chain achieves p95 no higher than 250 ms under agreed backend and test data conditions. Must be measured; the prompt does not pre-specify per-Pod capacity. |
| R2 | Each application has one non-sensitive ConfigMap sharing the Service name. Display/notification config must take effect across all serving Pods within 90 seconds after a valid version is accepted by the API server, when the API, network, and update components are all healthy. Do not replace Pods solely to update this config group. |
| R3 | Two display revisions are permitted to coexist during the 90-second window. Each business operation must use one valid snapshot; cluster-wide simultaneous cutover is not required. |
| R4 | During an API server outage of up to five minutes, already-running Pods continue serving with the latest valid config provided DNS, the data plane, backends, and existing credentials remain healthy. Creating new Pods or reflecting endpoint changes during this outage is not required. |
| R5 | The Secret containing checkout DB credentials is rotated via a controlled process in at most 10 minutes under normal conditions. Rollouts are permitted; the DB system accepts old and new credentials concurrently for 20 minutes. |
| R6 | Pods, revisions, update failures, and recovery status must be observable. After the update component recovers, a procedure exists to reconcile the latest revision; do not assume a missed event is automatically replayed. |

R2 applies only to non-sensitive display configuration. It excludes database URLs, credentials, schema changes, or prices requiring transactional consistency. Each ConfigMap is updated at most twice per minute in the prompt's load model.

R4 is not a promise that all of Kubernetes continues operating normally during a control-plane outage. Its scope is continuing to use existing state under the explicitly stated conditions.

### 1.2. Architectural constraints

| Code | Hard constraint |
| --- | --- |
| G1 | Do not add a new broker, service mesh, or external configuration store. At most two auxiliary component Pods may be used for the update/discovery solution. |
| G2 | Application ServiceAccounts must not read Secrets via the API and must not read Services, Pods, Endpoints, or EndpointSlices. GET/LIST on non-sensitive ConfigMaps within the application's own namespace may be considered. Do not use wildcards, `cluster-admin`, or `all-namespaces`. |
| G3 | If Watcher is present, it uses a dedicated ServiceAccount in `platform`, reading only required resources in `commerce` and `pricing`; it must not read Secrets. |
| G4 | Management endpoints must not be exposed through business ingress. Allowed update flows to the management port must be restricted by verified network policies; business endpoints still serve valid flows. |
| G5 | Total direct API requests from applications and auxiliary components added by the solution must not exceed 8/second average over a 60-second window; burst no higher than 60 requests in one second; no more than 40 concurrent watch streams. Must verify startup, rollout, and reconnect. |
| G6 | Budget allows at most four extra application Pods during an update wave. Terminating Pods still consuming resources and scheduling capacity must be counted. |

G5 does not count requests from kubelet, DNS, or existing platform controllers against application identity budgets; indirect impacts on them must still be noted. Forbidding workload Secret API access does not prevent the platform from delivering Secrets via volumes/env through approved workflows.

## 2. Learner Tasks and Deliverables

Propose one primary option and at least one alternative, accompanied by:

1. Diagrams of the business call path, configuration path, Secret path, and authorized principals.
2. A reconciliation table for R1–R6 and G1–G6: which mechanism satisfies each, what remains unknown, and what evidence must be gathered.
3. A list of Spring dependencies/features to keep and to drop, with rationale.
4. Failure analysis: API disruption, Watcher stoppage, rejected refresh, one Pod stuck on an old revision, and incomplete credential rotation.
5. An API load model, retry limits, watch count, and an update plan staying within the Pod budget.
6. A short ADR recording the decision, acceptance criteria, consequences, rejected options, and revisit signals.
7. A PoC plan including success cases, policy-rejected cases, and recovery cases.

Before viewing the solution, tag each piece of information as **given**, **added assumption**, or **needs measurement**. Do not invent a broker, relax RBAC, or drop the no-Pod-replacement requirement just to make a favorite option valid.

## 3. Mechanisms That Must Not Be Equated

### 3.1. Kubernetes Service DNS vs. DiscoveryClient

Standard Services have namespace-scoped DNS names. With the domain given in the prompt, checkout can use:

```text
http://inventory-api.commerce.svc.cluster.local:8080
http://pricing-api.pricing.svc.cluster.local:8080
```

An application sending HTTP to a Service does not itself need Kubernetes API read permissions to resolve DNS or select endpoints in the data plane. Request distribution quality still depends on connections, protocols, and network infrastructure; even per-request splitting is not guaranteed. [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/).

DiscoveryClient supplies an instance set to the application, useful when specific selection logic or metadata is required. It brings corresponding data access, caching, and permissions. Spring Cloud Kubernetes is not a prerequisite for running Spring Boot on Kubernetes. [Spring Cloud Kubernetes Introduction](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/index.html).

### 3.2. LoadBalancer SERVICE mode vs. omitting the Kubernetes SDK

Spring Cloud Kubernetes supports `POD` and `SERVICE` modes. Choosing `SERVICE` does not prove the application makes zero API calls: the implementation may still look up the Service, namespace, and port. If the goal is zero discovery API permissions in the app, inspect real dependencies and requests rather than flipping one property. [LoadBalancer Documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/load-balancer.html).

### 3.3. ConfigMap changed, Environment changed, and business logic changed

These three states must be observed separately. A new mounted file does not automatically push new values into every bean. A successful refresh endpoint call also does not prove consumers are not holding stale copies.

Refresh scope recreates targets according to scope lifecycle; eligible `@ConfigurationProperties` can be rebound. Do not apply one mechanism blindly to every pool/client type. [Spring Cloud Context Documentation](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/application-context-services.html#_refresh_scope).

### 3.4. RBAC, NetworkPolicy, and HTTP authentication

RBAC governs Kubernetes API requests. NetworkPolicy governs network flows supported by the CNI. HTTP authentication/authorization applies at the application layer. Never use one layer as proof for another.

In G4, a separate management port helps distinguish update network flows from business flows. If the contract also requires HTTP identity verification, verify that mechanism on both Watcher and the application rather than assuming header configs are supported out of the box. [NetworkPolicy Documentation](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

## 4. Four Options to Evaluate

### A — Service DNS, startup config, rollout on change

Applications call Services via DNS, read ConfigMaps/Secrets via files or env, and use no Kubernetes SDK. Pipelines replace Pods after config edits.

Pros: minimal components, zero API permissions for apps, clear resource lifecycles. Yet this baseline option **fails R2** because it requires replacing Pods to update display config. Simplicity cannot offset violating a mandatory requirement.

### B — DNS for business traffic, ConfigMap API and HTTP Watcher for refresh

Applications use only ConfigMap integration, read sources in their own namespace, and have refreshable beans. A dedicated Watcher detects changes and sends refreshes to each instance; business calls stay on DNS. Secrets are delivered via env/files and rotated via rollout.

This is a conditional candidate: it must prove RBAC stays within G2, management paths are valid, replicas actually update within 90 seconds, and API/Pod budgets are not exceeded.

### C — Each application uses discovery API and Pod-based load balancing

Applications use DiscoveryClient, Spring Cloud LoadBalancer in `POD` mode, read ConfigMaps/Secrets via API, and watch changes themselves.

As described, C violates G2 due to workload discovery and Secret API permissions. It also adds Pod-selection mechanics not requested by the prompt. C could be redesigned if policies/requirements change, yet cannot be marked compliant with the original prompt.

### D — DNS, mounted ConfigMap files, and HTTP Watcher

Applications do not read ConfigMaps via the API; they import mounted files and use Spring refresh mechanisms. A separate Watcher notifies when sources change. Secrets stay on the rollout lifecycle.

D reduces permissions and SDK usage inside apps, yet introduces an asynchronous chain needing verification: API events can arrive before kubelet updates files. An early refresh could read stale data. A fixed wait delay does not guarantee R2 on every node. [ConfigMap Documentation](https://kubernetes.io/docs/concepts/configuration/configmap/).

### 4.1. Pre-scoring screening table

| Option | R2 without Pod replacement | G2 app permissions | G1 auxiliary components | What must be proved |
| --- | --- | --- | --- | --- |
| A | Fails | Achievable | Achievable | Valid only if R2 is formally changed |
| B | Has mechanism, unmeasured | Achievable with scoped config integration | One Watcher is one option | Refresh, API budget, failures, and recovery |
| C as described | Insufficient evidence | Fails | Depends on design | Must fix design/policy first |
| D | Has mechanism, unmeasured | Potentially zero workload API permissions | One Watcher is one option | File latency, refresh timing, revision reconciliation |

"Achievable" does not mean achieved. B and D move to accepted only after a suitable PoC; without evidence, keep their status as proposed.

## 5. Preliminary Calculations Instead of Guessing by Feature Name

### 5.1. Configuration update budget

Total steady Pods:

```text
N = 12 + 6 + 4 = 22
```

Suppose measurements show one refresh generates on average `q=2` API requests per application Pod in option B. With each application's ConfigMap changing twice per minute:

```text
R_refresh_mean = (12×2 + 6×2 + 4×2) × 2 / 60
               ≈ 1.47 requests/second
```

This covers only source re-reads under the assumption. You must add startup, Watcher discovery, reconnects, retries, and all other requests from principals in G5.

If all three ConfigMaps change close together and every Pod refreshes once, the application tier alone can emit roughly `22×2=44` requests in one wave. The number 44 does not prove burst stays under 60 in every second: retries, background requests, and pagination may occur. Measure and add jitter/coalescing/concurrency limits if approaching the budget.

Do not treat `q=2` as a Spring default. Request counts depend on client, sources, caches, profiles, and releases; measure from PoC logs/audits/telemetry.

### 5.2. Watch count from design structure

If a design assumes each of the 22 Pods opens watches for four resources across two independent scopes:

```text
W = 22 × 4 × 2 = 176
```

Under that assumption, it exceeds the prompt's limit of 40. This is not a starter's default watch count; measure actual streams and avoid counting periodic heartbeats as watch streams.

Centralizing watching in Watcher can reduce direct clients. However, include auxiliary Pods, per-namespace/resource streams, and real HA mechanics. Two Watchers do not automatically guarantee an event is processed only once.

### 5.3. Secret rollout budget

Checkout DB credentials may rotate via rollout. If each wave replaces two Pods, there are six waves for 12 replicas. Assuming measurements show each wave needs up to 45 seconds for new Pods to become Ready and 20 seconds to terminate old Pods:

```text
T_planned ≈ 6 × (45 + 20) = 390 seconds
```

This is a planning estimate, not a guarantee of finishing under 10 minutes. Add credential issuance steps, scheduling, validation, pipeline overhead, and error handling. The 20-minute dual-credential window must cover the entire transition plus closing necessary old connections.

`maxSurge` is not automatically a hard ceiling on total Pods still holding resources while Pods are terminating. Verify G6 at peak concurrency, rather than merely reading `replicas + maxSurge` on paper. [Deployment and Rolling Update Documentation](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

Never sum averages or sum p95s of individual components to assert end-to-end p95 meets R1. Load, latency correlation, connection pooling, and retries must be verified through end-to-end measurement.

## 6. Reference Solution: Propose B with Acceptance Criteria

The initial choice is **B**, because the prompt requires refresh without Pod replacement yet does not require workloads to select backends by metadata. Keep DNS for business traffic, use only config integration inside apps, and run a dedicated Watcher for notifications.

```mermaid
flowchart LR
    subgraph C[Namespace commerce]
        CO[checkout-api x12] --> IS[Service inventory-api]
        IS --> IN[inventory-api x6]
        CCM[ConfigMap checkout-api] -. read config .-> CO
        ICM[ConfigMap inventory-api] -. read config .-> IN
        SEC[Secret distributed by platform] -. env or file .-> CO
    end
    subgraph P[Namespace pricing]
        PS[Service pricing-api] --> PR[pricing-api x4]
        PCM[ConfigMap pricing-api] -. read config .-> PR
    end
    CO --> PS
    subgraph M[Namespace platform]
        W[Configuration Watcher]
    end
    CCM -. events .-> W
    ICM -. events .-> W
    PCM -. events .-> W
    W -. refresh each instance via management port .-> CO
    W -. refresh each instance via management port .-> IN
    W -. refresh each instance via management port .-> PR
```

One Watcher keeps the solution within G1 while creating a dependency point on the **update path**. Per R2/R4, when the update component fails, existing Pods retain the latest valid configuration, with alerts and post-recovery reconciliation. If the business demands always keeping the 90-second deadline even while Watcher is down, that is a different requirement needing HA and supporting evidence.

B is not marked accepted from this diagram alone. If the PoC fails permissions or timing/load targets, revisit the design, with D being an alternative worth testing.
