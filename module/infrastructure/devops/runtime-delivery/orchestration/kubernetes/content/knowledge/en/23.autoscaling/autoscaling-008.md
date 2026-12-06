# VerticalPodAutoscaler: Installation Requirements and Applying Recommendations

A Deployment runs two replicas of a Java application. Initially, the team declares `cpu: 100m` and `memory: 128Mi` for each container. As load climbs, the heap, direct buffers, and native libraries put containers at risk of `OOMKilled`; in another environment, the app uses very little CPU yet requests `1000m`, making it hard for the scheduler to place Pods and wasting cluster capacity. Should you automatically scale out replicas, or adjust the **resources of each Pod/container**?

The two problems are different. **Horizontal Pod Autoscaler (HPA)** primarily changes **replica counts**. **Vertical Pod Autoscaler (VPA)** analyzes resource utilization and recommends—or in supported modes, applies—**CPU/memory requests** for workload containers. VPA is not a "drop in a YAML file and Kubernetes magically sizes Pods" feature: it requires **installed VPA components**, a metrics/historical usage source, Kubernetes API permissions, admission integration, and a safe Pod update strategy.

In this lesson, the resource object is **VerticalPodAutoscaler** in API group `autoscaling.k8s.io`, rather than `HorizontalPodAutoscaler` in `autoscaling/v2`. A VPA can be configured to **only observe and publish recommendations** before allowing the updater to intervene. That is usually the right starting point when introducing VPA into a Kubernetes environment whose load patterns and downtime sensitivity are not yet fully understood.

This lesson belongs to the **Autoscaling** chapter of the Kubernetes module, connecting Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling. The goal is to master desired-state mechanics, safe workload deployment/updating/monitoring, and evidence-based troubleshooting instead of guessing requests or deleting Pods arbitrarily.

After completing this lesson, you will be able to:

- Distinguish changing **Pod counts** via HPA from changing **container CPU/memory requests** via VPA.
- List installation prerequisites: VPA **CRDs**, recommender, updater, admission controller, metrics source, RBAC, TLS/webhooks, and version compatibility.
- Explain the roles of `spec.targetRef`, `updatePolicy.updateMode`, and `resourcePolicy.containerPolicies`.
- Read `target`, `lowerBound`, `upperBound`, and `uncappedTarget` recommendations and identify the limits of measured data.
- Distinguish `Off`, `Initial`, `Recreate`, `Auto`, and `InPlaceOrRecreate` modes where supported by the implementation/version.
- Explain why a **recommendation does not automatically mean running resources changed**, especially for existing Pods.
- Understand impacts on rolling updates, PodDisruptionBudgets, QoS, LimitRanges, ResourceQuotas, scheduling, Cluster Autoscaler, JVM memory, and HPA.
- Practice VPA in `Off` mode on a Deployment using dummy data, observe recommendations, and optionally try `Initial` when permitted.
- Build a production workflow with monitoring, rollout, rollback, and safety bounds.

## 1. What Needs to Scale: Replica Count or Pod Size?

Before picking an autoscaler, ask **whether the bottleneck lies in throughput, latency, or the CPU/memory of an individual instance**.

| Tool | Primary Adjustment | Suitable When | Does Not Solve on Its Own |
| --- | --- | --- | --- |
| **HPA** | Workload replica count (usually Deployment/StatefulSet) | Request rate rises, service can run multiple replicas, suitable metrics exist | Choosing optimal CPU/memory requests per container |
| **VPA** | Recommends and can update container CPU/memory requests | Workloads are under-/over-requested, usage shifts over time, rightsizing is needed | Linearly boosting throughput if app does not scale with resources; fixing memory leaks |
| **Cluster Autoscaler or equivalent node autoscaler** | Count/class of nodes supplying capacity | Scheduler lacks node capacity for valid Pods | Determining right memory requests for an app |
| **Event-driven tools like KEDA** | Usually scales replicas from events/external metrics | Queue backlogs, streams, or app triggers | Sizing CPU/memory unless paired with another tool |

### 1.1. Three Distinct Limit Scenarios

~~~text
Case A: each Pod is healthy, HTTP requests jump 4x
  → consider HPA to add replicas if app is stateless/scalable horizontally.

Case B: Pods face memory pressure under steady load,
        request=64Mi while observed usage hits 300Mi
  → VPA can recommend a more accurate memory request;
    still inspect memory limits, OOMs, and workload behavior.

Case C: VPA recommends memory request 2Gi
        yet nodes only have 500Mi allocatable left
  → scheduler leaves Pods Pending;
    need node capacity/node autoscaling or adjusted bounds.
~~~

**VPA does not supply physical CPU or RAM.** It helps declare more accurate resource requests so the scheduler and other components make better decisions. If nodes lack capacity or a JVM leaks memory, VPA does not "heal" either issue.

### 1.2. Requests and Limits Are Two Different Things

~~~yaml
resources:
  requests:
    cpu: 100m
    memory: 256Mi
  limits:
    cpu: 500m
    memory: 512Mi
~~~

- `requests.cpu: 100m`: CPU amount used by the scheduler for placement and by resource accounting/QoS; not a mandatory floor that the container must burn.
- `requests.memory: 256Mi`: memory reserved by the scheduler when placing the Pod; the container may consume more if limits and the node allow.
- `limits.cpu: 500m`: CPU execution ceiling enforced via cgroup/runtime, potentially causing throttling.
- `limits.memory: 512Mi`: memory cap; exceeding it can trigger a cgroup OOM kill.

**Recommending a higher memory request does not automatically stop `OOMKilled` if the memory limit stays below actual need**, and VPA cannot invent RAM if nodes lack space. When using auto-apply modes, verify whether VPA alters requests only or limits as well per policy/version.

### 1.3. A Request Is Not a Usage Chart

CPU `100m` means **0.1 CPU core** in request units; `1000m` equals 1 core. Memory `256Mi` means 256 mebibytes in Kubernetes units. Just because an app occasionally bursts to 2 cores does not mean every Pod must request 2 cores; weigh latency, burst duration, fairness, SLOs, and contention.

VPA relies on **time-series usage data** and its recommender algorithm rather than taking an instantaneous `kubectl top` reading and copying it directly into requests.

## 2. Where Does VPA Fit in Kubernetes Architecture?

VPA is typically distributed as an **add-on set of components** for a cluster. On many clusters, it is **not pre-installed** even though the HPA API comes built in. A `VerticalPodAutoscaler` resource is a **Custom Resource** that functions only when its CRDs are installed, VPA controllers are running, and required permissions/admission integrations are configured.

~~~mermaid
flowchart TB
    HIST["Usage samples:<br/>metrics pipeline / history"] --> REC["VPA Recommender"]
    API["Kubernetes API:<br/>Pods/Controllers/VPA objects"] --> REC
    REC -->|"writes status.recommendation"| VPA["VerticalPodAutoscaler CR"]
    VPA --> UP["VPA Updater<br/>evaluates running Pods"]
    UP -->|"Eviction/Pod replacement<br/>if update mode permits"| POD["Current workload Pods"]
    VPA --> ADM["VPA Admission Controller"]
    NEW["New Pod created"] --> ADM
    ADM -->|"adjusts resources at admission<br/>if mode/policy permits"| NEW2["Pod admitted with new requests"]
    NEW2 --> SCH["Scheduler"]
    SCH --> RUN["Node with capacity"]
    POD -.->|"ReplicaSet/StatefulSet creates new Pod"| NEW
~~~

This diagram shows the common **recommender, updater, and admission controller VPA architecture**. *In-place* resizing on supported versions alters the updater's execution path rather than always evicting Pods. Where usage history lives and exact update details depend on version and implementation.

### 2.1. The Three Core Components

| Component | Responsibility | If Missing or Failing |
| --- | --- | --- |
| **Recommender** | Collects/analyzes target Pod/container usage; computes and writes `status.recommendation` on VPA | No or stale/incomplete recommendations; updater lacks reliable fresh data |
| **Updater** | Evaluates running Pods against update policies; in supported modes triggers eviction/recreation or resizing | Existing Pods keep running with old resources |
| **Admission Controller** | Intercepts new Pod admission and mutates resources to recommended values when policy permits | Newly created Pods do not get recommended requests; do not expect automatic mutation |

**Do not confuse the "admission controller" with the scheduler.** Admission mutates resource fields **before the Pod is persisted/handed to the scheduler**; the scheduler then evaluates the updated requests when picking a node. The admission controller does not choose nodes or guarantee capacity.

### 2.2. CRDs and Controllers Are Independent Prerequisites

~~~text
CRDs only:
  kubectl apply VerticalPodAutoscaler → API server may accept the object
  Without recommender → status.recommendation is never populated.
  Without admission/updater → workload requests are never updated automatically.

Recommender/updater Pods without CRDs:
  Cannot create valid VPA resources through the API.

CRDs and components present without metrics/RBAC/TLS:
  VPA objects exist, yet recommendations/mutation/updates stall.
~~~

Much like Ingress or Gateway API, the object declares **intent**, whereas controllers and admission integrations drive actual behavior.

### 2.3. VPA API and Target Workload

Basic VPA structure example:

~~~yaml
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: payments-vpa
  namespace: payments
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: payments-api
  updatePolicy:
    updateMode: "Off"
~~~

This manifest is **illustrative**—never apply it in production without verifying a real target. `spec.targetRef` must point to a workload the recommender can resolve by API version, kind, name, and namespace. Missing targets or unsupported controllers leave VPA with no Pods to analyze.

`updateMode: "Off"` means **observe and generate recommendations without actively applying resource sizing to Pods**. This is the recommended mode for initial VPA trials because VPA triggers neither evictions nor resizes.

## 3. Installation Requirements: More Than One `kubectl apply`

### 3.1. Permission and Infrastructure Prerequisites

Before installing VPA on a cluster, the platform team should verify:

1. Compatible **Kubernetes version** and **VPA release** supported by the implementation/vendor.
2. Installed (or planned) `verticalpodautoscalers.autoscaling.k8s.io` **CRD** and related APIs.
3. Installed and Ready **recommender, updater, and admission controller**, with upgrade/rollback plans.
4. Working **metrics/history source** consumed by the recommender (e.g., metrics-server and/or deployment-specific historical backend).
5. Sufficient **RBAC** for components to read Pods/workloads/metrics, write VPA status, and perform evictions/mutations where allowed.
6. Properly configured **MutatingWebhookConfiguration**, Service, TLS certificates, CA bundle trust, and `failurePolicy`.
7. Alignment with organizational **ResourceQuotas, LimitRanges, Pod Security Admission**, and policies against intended VPA changes.
8. **Node capacity**, scheduler, PodDisruptionBudgets, and other autoscalers capable of absorbing updates without breaking availability.
9. Monitoring, logs, metrics pipelines, audit trails, SLOs, and recovery runbooks in place.
10. Features like **in-place Pod resize** enabled only when *both* Kubernetes and VPA/controllers/runtimes support that exact version combination.

**Never install VPA from random scripts or unvetted Helm charts off the Internet onto shared clusters.** Use version-pinned releases, platform-reviewed charts/manifests, CRD migration plans, and least-privilege RBAC.

### 3.2. Checking Available CRDs and APIs

**Read-only** commands:

~~~bash
kubectl config current-context
kubectl api-resources --api-group=autoscaling.k8s.io
kubectl get crd verticalpodautoscalers.autoscaling.k8s.io
kubectl get verticalpodautoscalers.autoscaling.k8s.io -A
~~~

Interpretation:

- If the server says **no resource type** or CRD `NotFound`, VPA CRDs may not be installed, or API discovery has issues.
- If it returns **Forbidden**, VPA may exist while your principal lacks read permissions; do not assume the CRD is missing.
- CRD existence **does not prove recommender, updater, or admission controller are running**.
- `No resources found` on a successful list means the API exists, with no VPA objects in readable scope yet.

`-A` (all namespaces) requires cluster-wide RBAC. Without it, check only your assigned namespace:

~~~bash
kubectl -n TEN_NAMESPACE get verticalpodautoscalers.autoscaling.k8s.io
~~~

### 3.3. Inspect Served Versions Before Picking `apiVersion`

~~~bash
kubectl get crd verticalpodautoscalers.autoscaling.k8s.io -o yaml
kubectl explain verticalpodautoscaler.spec --api-version=autoscaling.k8s.io/v1
kubectl explain verticalpodautoscaler.status --api-version=autoscaling.k8s.io/v1
~~~

`autoscaling.k8s.io/v1` is common, yet **exact served versions and schemas depend on the installed CRD**. Before using new update modes or fields, inspect `spec.versions[].served` and `kubectl explain` on the real cluster.

If `kubectl explain` fails due to CRD/discovery or RBAC limits, consult documentation for the installed version and verify with the platform team. **Never guess another apiVersion blindly.**

### 3.4. Checking Running Components

There is no single mandatory namespace across all VPA installations. Depending on the cluster, components may run in `kube-system` or a dedicated platform namespace.

~~~bash
kubectl -n TEN_VPA_SYSTEM_NAMESPACE get deployments
kubectl -n TEN_VPA_SYSTEM_NAMESPACE get pods -o wide
kubectl -n TEN_VPA_SYSTEM_NAMESPACE get services
~~~

Confirm actual names of recommender, updater, and admission controller from platform manifests. Avoid assuming Deployment names like `vpa-recommender` or namespace `kube-system` everywhere.

Some clusters use managed add-ons. If only the recommender runs, **`Off` mode can still emit recommendations**, while automatic update modes will not execute.

### 3.5. Is Metrics-Server Required?

The VPA recommender **needs resource usage telemetry**. In many standard setups, usage pipelines read from Kubernetes resource metrics/metrics-server alongside VPA history storage; some setups use other adapters/history providers. Never claim "just installing metrics-server is enough" or "metrics-server is the only dependency in every architecture."

Helpful check commands:

~~~bash
kubectl top pods -n TEN_NAMESPACE
kubectl top nodes
~~~

If `kubectl top` fails, investigate the resource metrics pipeline. Yet `kubectl top` succeeding **does not prove the recommender has sufficient history** or permissions to update VPA status. Read recommender logs and VPA conditions when recommendations are missing.

### 3.6. Admission Webhooks, TLS, and `failurePolicy`

To mutate newly created Pods, the admission controller relies on an HTTPS **webhook** called by the API server. The platform team must manage:

- Accurate `MutatingWebhookConfiguration` targets and rules.
- Reachable Service endpoints and Ready controller Pods.
- TLS server certificates, matching SANs, CA bundles, and certificate rotation.
- Controller RBAC to read VPA recommendations and related objects.
- Timeouts, `failurePolicy`, and safe fallbacks when webhooks become unreachable.

**`failurePolicy: Fail`** can block Pod creation when the webhook breaks; **`Ignore`** allows Pods to be created without VPA mutation. That trade-off balances **availability vs. mutation guarantees** at cluster level—never tweak it in production just to pass a lab.

## 4. The Recommendation → Admission → Pod Update Cycle

~~~mermaid
sequenceDiagram
    participant U as Usage metrics
    participant R as Recommender
    participant V as VPA object
    participant UP as Updater
    participant D as Deployment/ReplicaSet
    participant A as Admission webhook
    participant S as Scheduler
    U->>R: CPU/memory samples + history
    R->>V: Update status.recommendation
    Note over V: updateMode Off is read-only recommendations
    V-->>UP: VPA spec + recommendations
    UP-->>D: If mode permits: consider Pod replacement/resize
    D->>A: Create new Pod when needed
    A->>A: Apply requests per VPA policy if eligible
    A->>S: Pod admitted to API
    S->>S: Check node allocatable & constraints
~~~

**Do not read "Updater → Deployment" as the updater directly editing the Deployment template.** In common recreate workflows, the updater acts on **existing Pods** (e.g., via eviction), and the workload controller (Deployment/ReplicaSet/StatefulSet) spawns replacement Pods. The admission controller then mutates **new Pods** at creation. The Deployment template may continue showing the original requests, leaving a difference between template and live Pod specs.

### 4.1. VPA Recommendations Do Not Edit Deployment Manifests

Example:

~~~yaml
# Original Deployment template
resources:
  requests:
    cpu: 100m
    memory: 128Mi
~~~

VPA might recommend:

~~~yaml
# Illustrative VPA status excerpt — NOT live cluster output
status:
  recommendation:
    containerRecommendations:
      - containerName: app
        target:
          cpu: 250m
          memory: 384Mi
~~~

After admission mutation, a **new Pod** can carry requests of 250m/384Mi while **`Deployment.spec.template`** still lists 100m/128Mi. This is not necessarily random drift; it may simply be how VPA adjusts Pods.

However, it affects GitOps, audits, and capacity planning, so compare:

~~~bash
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT -o yaml
kubectl -n TEN_NAMESPACE get pod TEN_POD -o yaml
kubectl -n TEN_NAMESPACE get verticalpodautoscaler TEN_VPA -o yaml
~~~

Never edit a GitOps-managed Deployment template to "match live Pods" without checking recommendation ownership and platform policy.

### 4.2. Recommendation Is a Control Loop, Not a One-Time Action

As usage shifts, the recommender updates recommendations. Admission and the updater act according to policies and modes, so **not every target change immediately restarts Pods**. Execution also involves thresholds, confidence windows, eviction budgets, PDBs, and release-specific intervals.

Distinguish clearly:

1. VPA object exists.
2. Recommendation is populated.
3. Admission/updater is authorized to act.
4. Running Pod requests actually changed.
5. Pods schedule cleanly and the app meets SLOs.

Each stage demands **separate evidence**.

## 5. A Complete VPA Manifest Strictly for Collecting Recommendations

This is an instructional template for a Deployment whose container is named `app` in the same namespace.

~~~yaml
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: example-vpa
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: example-app
  updatePolicy:
    updateMode: "Off"
  resourcePolicy:
    containerPolicies:
      - containerName: app
        minAllowed:
          cpu: 25m
          memory: 64Mi
        maxAllowed:
          cpu: 1000m
          memory: 1Gi
        controlledResources:
          - cpu
          - memory
        controlledValues: RequestsOnly
~~~

**Field explanation:**

| Field | Meaning |
| --- | --- |
| `apiVersion: autoscaling.k8s.io/v1` | Standard VPA Custom Resource API; requires served CRD |
| `spec.targetRef` | Workload/scale target to analyze by kind/name/API |
| `updatePolicy.updateMode: "Off"` | Recommend only; VPA does not automatically modify Pods |
| `resourcePolicy.containerPolicies[]` | Sizing policies per named container or wildcard where supported |
| `minAllowed` | Lower bound on applied recommendations per resource |
| `maxAllowed` | Upper bound on applied recommendations per resource |
| `controlledResources` | Resources VPA is permitted to manage, usually CPU/memory |
| `controlledValues: RequestsOnly` | Adjust requests only without actively scaling limits under this policy |

**VPA may reject or ignore newer fields if your CRD/version lacks support.** Inspect `kubectl explain` and cluster schemas; do not blindly apply this example to incompatible or unconfigured clusters.

### 5.1. Why Are `minAllowed`/`maxAllowed` Important?

Suppose the recommender observes climbing memory due to a leak and keeps raising the target. Without guardrails, VPA could demand Pods larger than node capacity or budget limits permit.

~~~text
Abnormal usage: memory climbs continuously
Recommender uncapped target: 4Gi
Policy maxAllowed: memory 1Gi
Policy-capped target: constrained by maxAllowed

This is NOT a promise the app runs fine at 1Gi.
It is a control guardrail; the memory leak itself still must be fixed.
~~~

`minAllowed`/`maxAllowed` act as **resource policy guardrails**, not SLOs or container hard limits. A capped recommendation is a prompt to inspect real workload behavior, node sizes, and application health.

### 5.2. `controlledValues` and the Limits Catch

If VPA uses `RequestsOnly`, raising requests can collide with static existing limits:

~~~text
App template:
  memory request: 128Mi
  memory limit:   256Mi

VPA recommendation:
  memory request: 384Mi

Problem:
  request 384Mi > limit 256Mi produces an invalid resource spec.
~~~

VPA/admission and policies may fail to apply changes or cap recommendations accordingly. **Never configure `RequestsOnly` alongside low static limits and expect VPA to push safely past them.**

Another option is `RequestsAndLimits` where supported by version/implementation and allowed by policy, though altering limits affects CPU throttling, OOM behavior, and resource quotas. Verify exact behavior of your VPA release and set sensible `minAllowed`/`maxAllowed`. Our lab uses `Off` and makes no automatic changes.

### 5.3. Which Containers Receive Recommendations?

VPA typically evaluates recommendations **per container**. For Pods containing `app` and `log-sidecar`, scoping policies to `app` avoids modifying sidecars before sufficient telemetry or canary testing exists.

~~~yaml
# Illustrative spec.resourcePolicy snippet
resourcePolicy:
  containerPolicies:
    - containerName: app
      controlledResources: ["cpu", "memory"]
      minAllowed:
        cpu: 50m
        memory: 128Mi
      maxAllowed:
        cpu: 1000m
        memory: 2Gi
    - containerName: log-sidecar
      mode: "Off"
~~~

`mode: "Off"` inside a **container policy** differs from `updateMode: "Off"` on the **entire VPA**. The former disables recommendations/intervention for that container per schema/implementation, while the latter keeps the whole VPA in recommendation-only mode. Check your API schema carefully to avoid mixing them up.

## 6. Reading VPA Status: `target`, `lowerBound`, `upperBound`, and `uncappedTarget`

Once the recommender collects enough usage history, VPA status may look like:

~~~yaml
# Hypothetical STATUS example for reading practice; DO NOT apply
status:
  recommendation:
    containerRecommendations:
      - containerName: app
        lowerBound:
          cpu: 70m
          memory: 150Mi
        target:
          cpu: 180m
          memory: 300Mi
        upperBound:
          cpu: 350m
          memory: 550Mi
        uncappedTarget:
          cpu: 220m
          memory: 480Mi
~~~

### 6.1. Practical Meaning

| Field | How to Read It | Do Not Misread As |
| --- | --- | --- |
| `containerName` | Container evaluated by recommender | Whole Pod or identical across all sidecars |
| `target` | Recommended target sizing after policies/bounds | Requests **actually running** on every Pod |
| `lowerBound` | Lower reference bound of recommended range | Universal safe floor for every workload |
| `upperBound` | Upper reference bound of recommended range | Container memory limit or 100%-proven cap |
| `uncappedTarget` | Target prior to applying min/max policy caps | Mandatory value to apply or current live request |

These bounds reflect the recommender's statistical model and confidence—**not SLOs**, fixed request latency percentiles like p95, or node memory quotas.

### 6.2. Why `target` Can Differ from `uncappedTarget`

In the example, `uncappedTarget.memory: 480Mi` whereas `target.memory: 300Mi`. Differences stem from policy caps, recommender rules, or data confidence states per implementation; check `resourcePolicy` and recommender logs/metrics to pinpoint why.

**Do not treat any difference between the two as a bug.** If `target` hits `maxAllowed`, that signals your policy capped VPA's growth. Review usage patterns, memory limits, node capacity, OOMs, and SLOs before raising caps.

### 6.3. Recommendations Need Time to Learn

The recommender often needs **multiple usage samples over time** before producing reliable recommendations. A newly started idle Pod may show no recommendation yet, or show baseline/min policy defaults instead of real peak load.

Never promise "a target will appear in 30 seconds." Timing depends on the metrics pipeline, recommender sync cycles, history retention, Pod count, container lifecycles, and version settings. In the lab, if recommendations are absent after waiting appropriately, record **PENDING METRICS** and investigate—never generate dangerous stress loads just to force telemetry.

### 6.4. Inspecting with `kubectl`

~~~bash
kubectl -n TEN_NAMESPACE get verticalpodautoscalers.autoscaling.k8s.io
kubectl -n TEN_NAMESPACE describe verticalpodautoscaler TEN_VPA
kubectl -n TEN_NAMESPACE get verticalpodautoscaler TEN_VPA -o yaml
kubectl -n TEN_NAMESPACE get verticalpodautoscaler TEN_VPA \
  -o jsonpath='{.status.recommendation.containerRecommendations}{"\n"}'
~~~

If recommendations are blank, verify `targetRef`, Pod labels/controllers, metrics, recommender health, and observation time. `Forbidden` indicates missing RBAC permissions rather than lack of recommender data.

### 6.5. Why Status Differs from `kubectl top`

`kubectl top pods` shows a near-current snapshot of resource metrics. The VPA recommender weighs longer historical distributions, memory peaks/OOM signals, confidence intervals, and policy caps. Therefore:

~~~text
kubectl top:            app is currently burning 12m CPU while quiet
VPA target.cpu:         200m derived from historical peak workload
Deployment request.cpu: 100m originally declared
Live Pod request.cpu:   100m because VPA updateMode is Off
~~~

All four numbers can be true simultaneously. **Always clarify whether you are reading usage, recommendation, template request, or live Pod request.**

## 7. `updateMode`: Off, Initial, Recreate, Auto, InPlaceOrRecreate

`spec.updatePolicy.updateMode` determines **how aggressively VPA may modify running or new Pods**. Exact supported modes and behavior depend on the **installed VPA CRD and controllers**.

| Mode | Generates Recommendations? | New Pods Can Receive Sizing at Admission? | Can VPA Proactively Intervene on Running Pods? | When to Consider |
| --- | --- | --- | --- | --- |
| **`Off`** | Yes when metrics suffice | **No**, VPA is recommendation-only | **No** | Auditing/sizing, safe rollouts, SLO comparison |
| **`Initial`** | Yes | **Yes**, at Pod creation with valid recommendations | **No** proactive eviction just for sizing | Applying sizing to new Pods while teams control rollouts |
| **`Recreate`** | Yes | Yes | **Yes**, updater may evict Pods for replacement | Controlled Pod replacement is acceptable |
| **`Auto`** | Yes | Yes | Usually behaves like recreate in many releases; version-dependent | Legacy/default behavior in some versions; verify behavior |
| **`InPlaceOrRecreate`** | Yes | Yes | May attempt **in-place resize** where supported, falling back to **recreate** | Only when Kubernetes/VPA/runtime explicitly support and are tested |

**Do not treat this table as a promise every mode works on every cluster.** `Auto` carries release-specific semantics/deprecations; `InPlaceOrRecreate` requires Kubernetes/node/runtime vertical Pod resize support and may not exist in older CRDs. Check your actual API schema and release notes.

### 7.1. `Off`: Observe Actively, Mutate Nothing

~~~yaml
spec:
  updatePolicy:
    updateMode: "Off"
~~~

- Recommender continues populating `status.recommendation`.
- Admission controller skips applying VPA sizing when Pods are created.
- Updater neither evicts nor resizes Pods for this VPA.
- Pods can still restart or be replaced independently due to rollouts, HPA, node failures, liveness probes, or cluster evictions.

**`Off` does not mean "freeze the workload."** It restricts only VPA's mutations.

In production, `Off` builds your **baseline**: gather usage history, check target/min/max against OOMs, latency, scheduling, quotas, and cost, then decide whether to update the Deployment template manually.

### 7.2. `Initial`: Sizing at Pod Creation

~~~yaml
spec:
  updatePolicy:
    updateMode: "Initial"
~~~

In this mode, when a **new Pod is created**, the VPA admission webhook can inject eligible recommended container requests. **Running Pods are never evicted by VPA merely because recommendations changed.**

~~~text
Running Deployment: Pod A, Pod B (old requests)
           |
VPA recommendation changes while app runs
           |
Pods A & B are NOT restarted by Initial mode
           |
Operator triggers controlled rollout restart after review
           |
Pods C & D pass through admission:
  may receive updated requests per recommendation
~~~

The qualifier "may" matters: CRDs, controllers, admission, metrics, `targetRef`, `resourcePolicy`, and valid resource bounds must all align. If no recommendation is ready or admission skips it, new Pods keep template requests.

**`Initial` never triggers a rolling update on its own** and leaves existing Pods untouched until another event replaces them.

### 7.3. `Recreate`: Updater May Evict Pods

~~~yaml
spec:
  updatePolicy:
    updateMode: "Recreate"
~~~

Under `Recreate`, when the updater judges a Pod's live requests deviate significantly from recommendations, it may request **Pod eviction** so the Deployment/ReplicaSet/StatefulSet creates a replacement Pod whose admission webhook applies updated sizing.

~~~mermaid
flowchart TD
    A["Pod running with old requests"] --> B["Recommender updates target/bounds"]
    B --> C["Updater evaluates policy and eviction budget"]
    C --> D{"Is Recreate allowed,<br/>needed, and safe?"}
    D -->|Not yet| E["Keep current Pod, keep watching"]
    D -->|Yes| F["Request eviction via appropriate API"]
    F --> G["Workload controller creates replacement Pod"]
    G --> H["VPA admission may mutate requests"]
    H --> I["Scheduler finds node with capacity"]
    I --> J["Readiness & Service/EndpointSlice update"]
~~~

Do not expect the updater to evict the instant `target` shifts. Releases enforce minimum change thresholds, confidence bands, minimum replica protections, and availability checks.

**Data impact:** Replaced Pods lose writable container layers and `emptyDir` contents. Workloads storing session, cache, or job state solely inside Pods face transient state loss, retries, or disruption under `Recreate`. StatefulSets using PVCs retain volume data per PVC lifecycle, yet still need clean shutdown/detach and leader/quorum coordination.

### 7.4. `Auto`: Do Not Read the Name as "Zero-Downtime Perfection"

Many VPA docs/releases show `updateMode: "Auto"` as a default or legacy mode name, commonly equating to recreate behavior—though exact semantics change across versions.

Avoid surprises by:

- Inspecting the served CRD schema and release notes.
- Setting `updateMode` **explicitly**.
- Observing what the updater actually does in staging.
- Never assuming `Auto` automatically chooses zero-downtime resizing or provisions node capacity.

### 7.5. `InPlaceOrRecreate`: Depends on In-Place Pod Resize Support

In newer VPA/Kubernetes combinations, `InPlaceOrRecreate` lets VPA attempt adjusting resources on **running Pods** via in-place Pod vertical resizing, falling back to recreation if infeasible.

Prerequisites often include:

1. Kubernetes version/feature support for Pod resize.
2. Container runtime/kubelet/cgroup support for the targeted resource type.
3. Compatible VPA controller and CRD supporting the mode.
4. Eligible container/Pod resize policies and resource constraints.
5. Node allocatable capacity and cgroup enforcement for updated values.
6. Application tolerance for dynamic CPU/memory changes without restarts.

**Do not assume "InPlace" guarantees zero evictions or zero disruption.** The mode explicitly retains Recreate fallback, and resize requests can become deferred or infeasible on constrained nodes/Pods. Inspect Pod resize conditions, VPA logs/events, and test on representative workloads.

Syntax illustration **only** (never apply if unsupported by schema):

~~~yaml
spec:
  updatePolicy:
    updateMode: "InPlaceOrRecreate"
~~~

### 7.6. Choosing a Mode by Risk Profile

| Situation | Sensible Step |
| --- | --- |
| Unknown app memory profile | Start with **`Off`**, collect metrics, establish bounds |
| Want new Pods sized accurately while app team controls rollouts | **`Initial`**, test admission, roll out deliberately |
| Stateless workload with spare replicas and suitable PDBs | Consider **`Recreate`** after canary testing |
| Stateful database with strict quorum/leader/data | Prefer **`Off`/`Initial`** over auto-eviction; dedicated runbook if `Recreate` is ever used |
| Cluster verified for full in-place resize support | Evaluate **`InPlaceOrRecreate`** in staging with fallback plans |
| Single replica unable to pause requests | Do not turn on automatic recreation merely because a recommendation exists |

No mode automatically guarantees SLOs, latency targets, resilience, or data durability.

## 8. PodDisruptionBudgets, Readiness, and Downtime During Updates

### 8.1. Evictions May Be Governed by PDBs

Kubernetes **PodDisruptionBudgets (PDBs)** limit how many Pods become unavailable simultaneously during eligible **voluntary disruptions** submitted via the Eviction API. Because the VPA updater normally uses evictions in `Recreate` flows, PDBs help guard minimum availability—though exact mechanics depend on VPA version and controller logic.

~~~yaml
# Example PDB for a 3-replica stateless Deployment
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: web-pdb
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: web
~~~

This is an **illustrative manifest**—never apply without checking replica counts and selectors. With only one replica and `minAvailable: 1`, voluntary evictions are generally blocked while one healthy Pod exists, halting the updater.

**PDBs do not protect against every downtime source:** sudden node loss, Pod OOMs/crashes, direct controller deletes, network partitions, or broken shutdown handlers still disrupt service.

### 8.2. Interaction with Deployment Rollouts

Deployments configure `rollingUpdate.maxSurge` and `maxUnavailable` for rollout updates. The VPA updater uses its own disruption checks—never assume setting `maxUnavailable: 0` on a Deployment blocks all VPA evictions.

Before enabling `Recreate`:

- Ensure sufficient replicas and headroom capacity exist.
- Ensure readiness probes reflect genuine serving readiness.
- Align `terminationGracePeriodSeconds`, preStop/SIGTERM handlers, and connection draining.
- Confirm Service/EndpointSlices drop unready or terminating backends cleanly.
- Review PDB interactions with deployment rollouts and cluster maintenance.
- Account for higher requests leaving replacement Pods Pending.

### 8.3. How Autoscaling Can Trap an App in a Capacity Loop

~~~text
1. App runs Pods A & B with 256Mi memory request.
2. VPA recommends 2Gi after a sudden memory spike.
3. Updater evicts Pod A; replacement A' is created requesting 2Gi.
4. No node has 2Gi allocatable free.
5. A' sits Pending; app now has fewer running replicas than before.
6. Without node autoscaling/capacity, SLOs degrade.
~~~

This underscores why `maxAllowed`, headroom, verified node autoscaling, and PDB/availability planning are vital. "VPA found accurate requests from usage" does not mean nodes can schedule the result.

## 9. VPA and HPA: Avoiding Adverse Feedback Between Control Loops

### 9.1. Why CPU-Utilization HPA Conflicts Easily with VPA CPU Requests

Resource-utilization HPA divides usage by **CPU requests**. Because VPA modifies **CPU requests**, it alters the HPA denominator directly. Running both on the same metric creates feedback oscillation:

~~~text
Actual CPU usage: 200m / Pod
Pre-VPA CPU request: 200m
CPU utilization: ~100%
HPA target: 70%
    → HPA wants to add replicas.

VPA raises CPU request: 400m / Pod
CPU usage remains ~200m
CPU utilization drops to ~50%
    → HPA may try to remove replicas.

Fewer replicas → higher load per Pod
    → VPA recommender sees shifting usage again.
~~~

Numbers merely illustrate the feedback relationship, omitting full HPA tolerance/cooldown rules. **If HPA scales on CPU or memory utilization while VPA adjusts requests on that same resource, avoid uncoordinated simultaneous operation.**

### 9.2. Practical Coordination Patterns

| Combination | Interaction Level | Design Direction |
| --- | --- | --- |
| CPU-utilization HPA + VPA modifying CPU requests on same workload | **High risk of feedback** | Do not auto-apply both on the same resource without specialized design |
| Memory-utilization HPA + VPA modifying memory requests | **High risk of feedback** | Avoid similarly |
| External/custom-metric HPA (e.g., queue lag, RPS) + VPA sizing CPU/memory | Compatible | Verify metrics/SLOs, cadence, capacity, and PDBs |
| CPU HPA + VPA controlling memory only | Lower direct conflict, still indirect effects | Constrain `controlledResources` and test thoroughly |
| `VPA Off` recommendations + active HPA | Zero VPA Pod mutation | Ideal for auditing before rollouts |

**Never say "HPA and VPA can never coexist."** The hazard arises when **two controllers manipulate coupled variables**, especially utilization-based HPA and VPA sizing the same resource. They can work together cleanly when signals are decoupled and stability is tested in staging.

### 9.3. VPA Cannot Replace HPA Everywhere

HPA spreads load across more instances; VPA stabilizes per-Pod CPU/memory reservations. Horizontally scalable CPU-bound APIs usually benefit from HPA. Singletons or workers unable to split work across replicas benefit from VPA rightsizing. Stateful databases require attention to storage IOPS, quorum, and replication rather than endlessly bumping memory requests.

## 10. VPA, Scheduler, Cluster Autoscaler, and ResourceQuota

### 10.1. Scheduler Evaluates Admitted Pod Requests

The scheduler does not read VPA's `status.target` conceptually; it schedules the actual Pod spec persisted after admission:

~~~text
Deployment template request: CPU 100m, memory 128Mi
VPA admission injects:       CPU 400m, memory 768Mi
Live new Pod spec:           CPU 400m, memory 768Mi
Scheduler:                   searches for a node fitting the new requests
~~~

If no node fits, Pods sit `Pending` with `Insufficient cpu` or `Insufficient memory`; VPA recommendations do not create nodes.

### 10.2. Node Autoscaling Is an Independent Control Loop

With Cluster Autoscaler or another node autoscaler active, Pods Pending from higher VPA requests **can** trigger new nodes—provided:

- Matching scalable node groups/pools exist.
- Quotas, budgets, and max-size bounds permit expansion.
- Taints/tolerations, affinities, architecture, topology, and storage bindings allow scheduling.
- Target machine types have enough memory/CPU for the larger Pods.
- The autoscaler actually watches and manages that infrastructure.

If VPA recommends requests exceeding **any node shape the cluster can provision**, node autoscaling cannot rescue it. Adjust VPA caps, node shapes, or application architecture.

### 10.3. `ResourceQuota` and `LimitRange`

Namespaces may enforce:

~~~yaml
# Example ResourceQuota — DO NOT apply blindly to shared namespaces
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-quota
spec:
  hard:
    requests.cpu: "4"
    requests.memory: 8Gi
    limits.memory: 16Gi
~~~

`LimitRange` rules may also enforce min/max CPU/memory, default requests/limits, or request-to-limit ratios. If an updated recommendation breaks namespace quotas or LimitRange constraints, **Pod creation/mutation may be rejected**—a nasty failure mode if the VPA updater just evicted an old Pod and the replacement cannot be created.

**Never alter namespace ResourceQuotas or LimitRanges just to make a VPA lab pass** in platform-managed environments. Align `minAllowed`/`maxAllowed` with namespace budgets.

### 10.4. QoS Class Can Change

Kubernetes QoS classes (`Guaranteed`, `Burstable`, `BestEffort`) depend on relationships between container CPU/memory requests and limits. Changing requests or limits via VPA can shift a Pod's **QoS class**, altering eviction priority under node pressure and scheduling behavior.

For example, `Guaranteed` requires matching valid requests and limits on all containers for both CPU and memory. Updating requests alone without matching limits downgrades QoS to `Burstable` or creates invalid specs if requests exceed limits.

Never treat VPA as an automatic "cost cutter" while ignoring QoS, OOM risk, Pod priority, and node pressure.

## 11. For Java Apps: Memory Request Is Not the JVM Heap Limit

Java containers consume memory across multiple regions:

~~~text
Container RSS/cgroup memory (conceptual)
  ├── Java heap (Xmx)
  ├── Metaspace, code cache
  ├── DirectByteBuffers / native allocators
  ├── Thread stacks
  ├── JVM / GC / runtime overhead
  ├── Page cache
  └── tmpfs / memory-backed emptyDir if used
~~~

Suppose:

~~~text
Max heap:                512Mi
Native/threads/caches:   180Mi
tmpfs files:             120Mi
------------------------------
Illustrative total:      812Mi

Memory request:          256Mi
Memory limit:            768Mi
~~~

The Pod can still be **OOMKilled** by the 768Mi memory limit even if VPA recommends raising `memory request` toward 768Mi or 900Mi. VPA fixes neither memory leaks nor misaligned `-Xmx` / `-XX:MaxRAMPercentage` JVM flags.

### 11.1. Safer VPA Practices for Java Workloads

1. Collect memory telemetry **long enough** to span peaks, GC cycles, scheduled jobs, and restarts.
2. Inspect OOMKilled events, heap metrics, native memory, direct buffers, thread counts, and tmpfs usage.
3. Derive `minAllowed`/`maxAllowed` from node capacity, LimitRange/Quotas, and SLOs rather than averages alone.
4. With `RequestsOnly`, ensure limits stay above maximum expected requests with sufficient memory headroom.
5. If VPA adjusts memory limits too, verify JVM container awareness and heap/GC flags.
6. Test rollouts covering readiness, SIGTERM/grace periods, PDBs, replica counts, and warm-up duration.
7. Measure p95/p99 latency, GC pauses, throughput, CPU throttling, OOMs, scheduling, and cost.

### 11.2. VPA Does Not Replace Performance Profiling

If VPA recommends high CPU due to a busy loop, unindexed queries, or retry storms, raising requests merely masks symptoms without fixing root causes. Likewise, rising memory recommendations caused by a leak do not prove the app "healthily needs" that memory.

**Recommendations are sizing signals to interpret alongside profiling and business logic**, never blind commands.

## 12. Designing Policies Before Enabling Auto-Apply

A production policy framework should define at least:

| Control Area | Key Question |
| --- | --- |
| **Ownership** | Who owns the VPA object, target Deployment/StatefulSet, and admission controller? |
| **Resource scope** | Does VPA manage CPU only, memory only, or both? Which containers are excluded? |
| **Bounds** | Do min/max fit nodes, quotas, SLOs, and memory limits? |
| **UpdateMode** | Which of Off, Initial, Recreate, or in-place fits the downtime budget? |
| **Readiness/draining** | Do new Pods serve traffic cleanly before old Pods stop? |
| **PDB/replicas** | Are enough spare replicas and eviction budgets configured? |
| **Metrics** | Does the recommender observe representative weekday/peak cycles? |
| **HPA interaction** | Is any CPU/memory-utilization HPA operating on the same resource? |
| **Persistent/ephemeral state** | Will Pod restarts lose sessions, temp files, or outputs? |
| **Node capacity** | Can larger Pods schedule, and do node autoscalers support them? |
| **Quota/LimitRange** | Will other admission controllers reject the proposed resource values? |
| **Rollback** | Can operators revert VPA to Off, restore templates/Pods, and contain blast radius? |

### 12.1. When Should Recommendations Drive Manual Manifest Updates?

Not every team needs VPA mutating live Pods automatically. An alternative workflow:

~~~text
VPA Off → gather representative usage history
        → review target/lower/upper with SLOs and app owner
        → update requests/limits in GitOps Deployment template
        → controlled canary/rollout
        → monitor metrics, roll back if needed
~~~

This keeps resource adjustments under PR change review, preserves manifests as the single source of truth, and avoids unexpected updater disruptions—at the trade-off of slower manual rightsizing cycles.

### 12.2. No Single Recommendation Is "Right" Forever

Suppose a workload peaks only at month-end. Sampling a quiet Tuesday morning misses the peak entirely. Another app might spike memory due to a transient bug rather than steady demand.

Evaluate recommendations against:

- Hourly, daily, weekly, and business calendars.
- Before/after telemetry around recent deployments.
- Request volume, queue backlog, cache warming, and GC patterns.
- Per-Pod usage across varying replica counts.
- Latency/error SLO budgets and rollback readiness.

**Metric history is input for engineering judgment, not a replacement for architectural decisions.**

## 13. Baseline Lab: VPA `Off` Recommendations for a Test Deployment

Lab goals:

1. Create a **two-replica** HTTP Deployment and small ClusterIP Service in namespace `vpa-lab`.
2. Verify Pod readiness, resource requests/limits, and Service reachability from a client Pod.
3. Create a VPA with **`updateMode: "Off"`** targeting that Deployment.
4. Read `status.recommendation` once metrics suffice and distinguish recommendations from **running Pod** requests.
5. Confirm that creating an `Off` VPA **neither restarts Pods nor edits Deployment templates**.

**Do not enable automated sizing in the baseline lab.** Never install CRDs or controllers yourself; run this lab only if the platform team has already provided supported VPA components, a metrics pipeline, and permissions inside the lab namespace.

### 13.1. Preflight: Context, APIs, and Approved Environment

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl api-resources --api-group=autoscaling.k8s.io
kubectl get crd verticalpodautoscalers.autoscaling.k8s.io
kubectl get namespace vpa-lab
~~~

How to handle results:

- Missing CRD: **BLOCKED: VPA CRD/controller not installed**; stop rather than installing onto a shared cluster.
- CRD exists yet namespace commands return `Forbidden`: request proper RBAC without creating `cluster-admin` bindings.
- Namespace `vpa-lab` already exists and is owned by someone else: **do not reuse or delete it**; pick another lab namespace and update all YAML/commands consistently.
- Cluster already has another HPA/VPA/policy targeting that name: resolve conflicts first; the lab requires a fresh Deployment you own.
- VPA recommender is down: complete only the Deployment/Service steps and record `BLOCKED: recommender unavailable`.

Create the namespace only after confirming an isolated practice cluster and authorization:

~~~bash
kubectl create namespace vpa-lab
kubectl auth can-i create deployments.apps -n vpa-lab
kubectl auth can-i create services -n vpa-lab
kubectl auth can-i create pods -n vpa-lab
kubectl auth can-i create pods/exec -n vpa-lab
kubectl auth can-i create verticalpodautoscalers.autoscaling.k8s.io -n vpa-lab
kubectl auth can-i get verticalpodautoscalers.autoscaling.k8s.io -n vpa-lab
kubectl -n vpa-lab get resourcequota,limitrange
~~~

If namespace creation is disallowed, use your assigned dedicated namespace and adjust names consistently. `kubectl get resourcequota,limitrange` may return empty; if Quotas or LimitRanges exist, ensure manifests stay within policy.

### 13.2. Deployment + ClusterIP Service Manifest

Save as `vpa-demo-app.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: vpa-demo-web
  namespace: vpa-lab
  labels:
    app: vpa-demo-web
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: vpa-demo-web
  template:
    metadata:
      labels:
        app: vpa-demo-web
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 20
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: http
          image: busybox:1.36
          command: ["/bin/sh", "-ec"]
          args:
            - |
              mkdir -p /work/www
              printf 'vpa-demo=%s\n' "$HOSTNAME" > /work/www/index.html
              exec httpd -f -p 8080 -h /work/www
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          volumeMounts:
            - name: work
              mountPath: /work
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 500m
              memory: 512Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      volumes:
        - name: work
          emptyDir:
            sizeLimit: 16Mi
---
apiVersion: v1
kind: Service
metadata:
  name: vpa-demo-web
  namespace: vpa-lab
spec:
  type: ClusterIP
  selector:
    app: vpa-demo-web
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
~~~

**Safety notes:**

- Uses a lightweight BusyBox HTTP server writing a tiny `/work` index on `emptyDir`, needing no real data.
- Enforces `readOnlyRootFilesystem`, non-root UID, dropped capabilities, and no mounted ServiceAccount token.
- `fsGroup` grants write access to the mounted volume under standard kubelet volume permissions.
- Explicit **small** CPU/memory requests establish a baseline for VPA; limits stay comfortably above the VPA policy `maxAllowed` used next.
- Readiness probes verify Pod health; `maxUnavailable: 0` and `maxSurge: 1` govern Deployment rollouts and assume room for 1 surge Pod.
- `emptyDir` storage is ephemeral: replacement Pods get clean scratch directories, fitting a dummy web app cleanly.

If registry rules or Pod Security Admission block `busybox:1.36`, swap in an approved internal test image—never switch to privileged containers to bypass security policies.

Apply and inspect:

~~~bash
kubectl -n vpa-lab apply -f vpa-demo-app.yaml
kubectl -n vpa-lab rollout status deployment/vpa-demo-web --timeout=180s
kubectl -n vpa-lab get deployment,pods,services -o wide
kubectl -n vpa-lab get pods -l app=vpa-demo-web \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,IP:.status.podIP
~~~

Expect **two Ready Pods** and a `ClusterIP` Service. If Pods stay unready due to image, probe, or scheduling errors, resolve those fundamentals first rather than leaning on VPA.

### 13.3. Client Pod to Test the Internal Service

Save as `vpa-demo-client.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: vpa-demo-client
  namespace: vpa-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: tools
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

~~~bash
kubectl -n vpa-lab apply -f vpa-demo-client.yaml
kubectl -n vpa-lab wait --for=condition=Ready pod/vpa-demo-client --timeout=120s
kubectl -n vpa-lab exec vpa-demo-client -- nslookup vpa-demo-web
kubectl -n vpa-lab exec vpa-demo-client -- wget -T 3 -qO- http://vpa-demo-web/
~~~

Expect HTTP output containing `vpa-demo=<pod-hostname>`. Responses do not need to alternate evenly across replicas, as Service dataplanes often balance by connection/flow. If DNS or HTTP fails, fix Service selectors, EndpointSlices, probes, or NetworkPolicies before creating VPA.

### 13.4. Record Baseline Requests and Pod UIDs Before Creating VPA

~~~bash
kubectl -n vpa-lab get deployment vpa-demo-web \
  -o jsonpath='{.spec.template.spec.containers[?(@.name=="http")].resources}{"\n"}'
kubectl -n vpa-lab get pods -l app=vpa-demo-web \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid
kubectl -n vpa-lab get pods -l app=vpa-demo-web \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.spec.containers[?(@.name=="http")].resources.requests}{"\n"}{end}'
~~~

Log the **actual requests on each live Pod** and their UIDs. Never infer live Pod requests changed later just by seeing a VPA recommendation.

### 13.5. Create VerticalPodAutoscaler in `Off` Mode

Save as `vpa-demo-off.yaml`:

~~~yaml
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: vpa-demo-web
  namespace: vpa-lab
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: vpa-demo-web
  updatePolicy:
    updateMode: "Off"
  resourcePolicy:
    containerPolicies:
      - containerName: http
        controlledResources:
          - cpu
          - memory
        minAllowed:
          cpu: 10m
          memory: 16Mi
        maxAllowed:
          cpu: 250m
          memory: 256Mi
        controlledValues: RequestsOnly
~~~

**Do not change `updateMode` to `Auto` or `Recreate` during the baseline lab.** `maxAllowed` stays low here to illustrate bounding within the Deployment's original limits; it is **not a universal recommendation for production apps**.

~~~bash
kubectl -n vpa-lab apply -f vpa-demo-off.yaml
kubectl -n vpa-lab get verticalpodautoscaler vpa-demo-web -o yaml
kubectl -n vpa-lab describe verticalpodautoscaler vpa-demo-web
~~~

If you get `no matches for kind "VerticalPodAutoscaler"`, stop: the cluster lacks the served CRD/API version. For schema or admission errors, check `kubectl explain` against the cluster's installed CRD rather than installing another release.

### 13.6. Wait for Metrics and Inspect Recommendations

~~~bash
kubectl -n vpa-lab top pods
kubectl -n vpa-lab get verticalpodautoscaler vpa-demo-web \
  -o jsonpath='{.status.recommendation.containerRecommendations}{"\n"}'
kubectl -n vpa-lab describe verticalpodautoscaler vpa-demo-web
~~~

**No hard wait time is guaranteed here.** The recommender may need several sampling windows; a quiet dummy HTTP app may show minimal recommendations or take longer to build confidence. If recommendations remain empty after reasonable observation:

- Verify `targetRef` matches the Deployment and container `http`.
- Check the metrics pipeline actually feeding the recommender.
- Read `status.conditions` if populated by your implementation.
- Ask platform admins to inspect recommender logs/RBAC rather than accessing restricted system namespaces yourself.
- Log `PENDING_METRICS` instead of fabricating `target` values.

### 13.7. Confirm `Off` Mode Left Live Resources Untouched

After creating VPA, re-read:

~~~bash
kubectl -n vpa-lab get pods -l app=vpa-demo-web \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid
kubectl -n vpa-lab get pods -l app=vpa-demo-web \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.spec.containers[?(@.name=="http")].resources.requests}{"\n"}{end}'
kubectl -n vpa-lab get deployment vpa-demo-web \
  -o jsonpath='{.spec.template.spec.containers[?(@.name=="http")].resources.requests}{"\n"}'
~~~

**Expected:** live Pod requests stay `cpu: 25m` and `memory: 32Mi` unless another actor/controller intervened independently. Pod UIDs should stay unchanged; if a Pod happens to restart due to node pressure, probes, or rollouts, do not blame `VPA Off`.

**Baseline lab PASS criteria:**

1. Deployment/Service/client operate properly with dummy data.
2. VPA exists in `Off` mode with exact `targetRef` and `resourcePolicy`.
3. Recommendations are read **when metrics are available**; if metrics are unavailable, record `PENDING` with evidence rather than claiming a recommendation PASS.
4. No evidence exists of `VPA Off` modifying Pod requests or evicting Pods.

## 14. Optional Track: Applying Recommendations via `Initial` on New Pods

**Proceed only if** the baseline lab is healthy, VPA shows valid recommendations, the admission controller actually works, you hold patch rights for **only your lab namespace's VPA and Deployment**, and a rolling restart is approved. This track neither installs controllers nor edits quotas/global webhooks.

### 14.1. Verify No Competing Autoscalers Exist

~~~bash
kubectl -n vpa-lab get hpa
kubectl -n vpa-lab get verticalpodautoscalers.autoscaling.k8s.io
kubectl -n vpa-lab get poddisruptionbudgets.policy
kubectl -n vpa-lab get resourcequota,limitrange
kubectl auth can-i patch verticalpodautoscalers.autoscaling.k8s.io -n vpa-lab
kubectl auth can-i patch deployments.apps -n vpa-lab
~~~

Confirm only your lab VPA targets the Deployment, no CPU/memory-utilization HPA also targets it, and resulting Pod resources stay **valid**:

~~~text
Deployment original limits:
  cpu: 500m, memory: 512Mi
VPA resourcePolicy.maxAllowed:
  cpu: 250m, memory: 256Mi
ControlledValues: RequestsOnly

Here bounded recommended requests stay safely under original limits.
Namespace LimitRanges/Quotas and scheduling still require checking.
~~~

### 14.2. Switch VPA to `Initial` (Approved Lab Only)

~~~bash
# USE ONLY ON THE VPA YOU CREATED IN THE LAB NAMESPACE
kubectl -n vpa-lab patch verticalpodautoscaler vpa-demo-web \
  --type=merge \
  -p '{"spec":{"updatePolicy":{"updateMode":"Initial"}}}'
kubectl -n vpa-lab get verticalpodautoscaler vpa-demo-web \
  -o jsonpath='{.spec.updatePolicy.updateMode}{"\n"}'
~~~

**After this patch, `Initial` mode does not evict existing Pods.** Without valid recommendations and a working admission controller, new Pods will keep original template requests.

### 14.3. Deliberately Roll Out the Lab Deployment to Spawn New Pods

~~~bash
kubectl -n vpa-lab get pods -l app=vpa-demo-web \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid
kubectl -n vpa-lab rollout restart deployment/vpa-demo-web
kubectl -n vpa-lab rollout status deployment/vpa-demo-web --timeout=180s
kubectl -n vpa-lab get pods -l app=vpa-demo-web \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid
kubectl -n vpa-lab get pods -l app=vpa-demo-web \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.spec.containers[?(@.name=="http")].resources.requests}{"\n"}{end}'
~~~

Interpreting results:

- **New UIDs** prove the rollout created new Pods, not that VPA forced it.
- New Pod requests **may differ** from 25m/32Mi if VPA admission mutated them; if unchanged, inspect `targetRef`, `status.recommendation`, webhook, policy, Events, and controllers.
- The Deployment template can still say **25m/32Mi**—that is normal here. Compare live Pod specs against the template and VPA status.
- If new Pods sit Pending after rollout, inspect node capacity, quotas/LimitRanges, requests, and webhook state without raising node quotas yourself.

### 14.4. Return VPA to `Off` After Observing

~~~bash
kubectl -n vpa-lab patch verticalpodautoscaler vpa-demo-web \
  --type=merge \
  -p '{"spec":{"updatePolicy":{"updateMode":"Off"}}}'
kubectl -n vpa-lab get verticalpodautoscaler vpa-demo-web \
  -o jsonpath='{.spec.updatePolicy.updateMode}{"\n"}'
~~~

**Switching back to `Off` does not shrink requests on Pods already running with the new sizing.** `Off` stops only future automatic VPA changes. Returning Pods to Deployment template requests requires a controlled rollout restart (verifying policies/admission stay clean afterward)—never randomly delete Pods.

### 14.5. When Should You Skip the `Initial` Track?

- Recommendations are missing or lack usage history.
- The admission webhook has errors, unverified TLS, or the cluster lacks support for the mode.
- Namespace policies restrict Pod creation for unclear reasons.
- Only one production replica exists with zero downtime budget.
- Pods store irreplaceable state in `emptyDir` or writable container layers.
- An HPA or another operator manages sizing concurrently without coordination.
- You lack workload rollout permissions, or the cluster is shared production.

**In any of these cases, stopping at `Off` and reporting evidence is a completely valid lab outcome.**

## 15. `Recreate` and `InPlaceOrRecreate`: Learning the Flow Without Causing Evictions

This section is a **design/observation walkthrough**—do not turn on automated updaters in the baseline lab. The point is understanding **when applying VPA recommendations to live Pods is actually safe**.

### 15.1. Checklist for `Recreate`

| Check | Why It Matters |
| --- | --- |
| Enough Ready replicas | Eviction temporarily trims serving capacity |
| Readiness reflects real serving health | Avoids routing to unwarmed Pods |
| Suitable PodDisruptionBudget | Bounds voluntary evictions across eligible flows |
| Proper `terminationGracePeriodSeconds` & SIGTERM | Clean shutdown/drain without dropped requests |
| Sufficient node capacity for new requests | Prevents Pending replacement Pods after eviction |
| Only expendable ephemeral state on Pods | `Recreate` wipes old Pod writable layers and `emptyDir` |
| Dedicated backup/PVC process if stateful | Avoids losing transactions/state |
| Recommendations/limits/LimitRange/Quota align | Stops admission or scheduler rejection |
| No competing HPA on same resource | Avoids oscillation |
| Alerts and rollback ready | Detects SLO drops so VPA returns to `Off` promptly |

### 15.2. Impact Walkthrough Example

~~~text
Deployment: 3 replicas, healthy readiness, no node pressure.
VPA: Recreate, target CPU 300m / memory 768Mi.
Pod A: requests CPU 50m / memory 128Mi.

Updater evaluates that Pod A needs rescaling:
  → if policy/availability permit, submits eviction.
  → ReplicaSet spawns replacement Pod A' through admission controller.
  → A' may receive requests 300m/768Mi.
  → scheduler requires a node with enough capacity.
  → new readiness confirms traffic eligibility.

Risks:
  → A' stalls Pending if nodes lack room;
  → app cold-start/GC latency before Ready;
  → emptyDir contents on A vanish;
  → unrelated disruptions could overlap simultaneously.
~~~

No lab step asks you to **apply `updateMode: Recreate` on a real cluster**. Any organization evaluating it should use a dedicated canary workload with telemetry, PDBs, and platform sign-off.

### 15.3. Additional Checks for `InPlaceOrRecreate`

If your VPA release offers in-place resizing:

- Verify `InPlaceOrRecreate` exists in the cluster's served CRD.
- Confirm Kubernetes Pod resize and runtime/kubelet/node support.
- Confirm which resource types resize in place and related Pod/container resize policies.
- Read live Pod resize conditions, actual updated resource fields, and metrics.
- Test Recreate fallback behavior when in-place resize is infeasible.
- Evaluate JVM memory grow/shrink behavior—heap/GC does not necessarily adapt automatically without restarts.
- Maintain rollback paths and never practice on single-copy stateful Pods.

**Having in-place mode available does not guarantee zero-disruption updates everywhere.** A JVM app may still need a restart for heap settings to track new memory limits, and infeasible resizes can stay deferred or trigger Pod recreation.

## 16. Observing VPA Across Four Evidence Sources

When auditing a VPA rollout, collect:

1. **VPA spec/status:** `targetRef`, `updateMode`, `resourcePolicy`, `target`/`lower`/`upper`, `conditions`.
2. **Deployment/StatefulSet template:** baseline requests/limits and rollout strategy.
3. **Live Pod spec/status:** live requests/limits, Pod UID, `restartCount`, readiness, Pending reasons.
4. **Metrics/events/controller logs:** CPU/memory usage, HPA status (if any), eviction events, admission webhook, scheduler, PDB, and CSI (if stateful).

### 16.1. Consistent Read-Only Queries

~~~bash
kubectl -n TEN_NAMESPACE get verticalpodautoscaler TEN_VPA -o yaml
kubectl -n TEN_NAMESPACE describe verticalpodautoscaler TEN_VPA
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT -o yaml
kubectl -n TEN_NAMESPACE get pods -l app=TEN_APP_LABEL -o wide
kubectl -n TEN_NAMESPACE get pods -l app=TEN_APP_LABEL -o yaml
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
kubectl -n TEN_NAMESPACE top pods
~~~

In busy clusters, `-o yaml` outputs huge dumps; filter fields with `jsonpath` and keep Secrets, tokens, or private internal annotations out of shared reports.

### 16.2. Comparing the Right Fields

| Observation | Source | Meaning |
| --- | --- | --- |
| `status.recommendation.containerRecommendations[].target` | VPA | Sizing recommendation |
| `spec.updatePolicy.updateMode` | VPA | VPA auto-apply permission |
| `spec.resourcePolicy.containerPolicies` | VPA | CPU/memory scope, min/max, requests/limits policy |
| `spec.template.spec.containers[].resources` | Deployment | Requests/limits in desired Pod template |
| `spec.containers[].resources` | Pod | Resources **actually declared on the live Pod** |
| `metadata.uid` | Pod | Confirms Pod replacement after recreate/rollout |
| `status.containerStatuses[].restartCount` | Pod | **In-Pod container** restarts, distinct from Pod replacement |
| `kubectl top`/observability | Metrics | Actual consumption, not requests |
| `get hpa -o yaml` | HPA | Replica scaling, metric targets, status |
| `Events`/controller logs | System | Reasons for evictions, Pending states, or admission rejections |

If VPA `target` increases while live Pod requests stay unchanged, first inspect `updateMode`, whether new Pods were created, admission/updater health, and policy bounds before assuming a bug.

## 17. Diagnosing Missing Recommendations or Unapplied Sizing

Saying "VPA isn't working" could point to **missing CRDs**, **recommender lacking usage data**, **updater blocked from evicting**, **webhook not mutating**, **new Pods unschedulable**, or **recommendations unsuitable for the app**.

~~~mermaid
flowchart TD
    A["VPA not having expected effect"] --> B{"CRD/API available?"}
    B -->|No| C["Check Kubernetes/VPA install version & RBAC"]
    B -->|Yes| D{"status.recommendation populated?"}
    D -->|No| E["targetRef, Pod metrics,<br/>recommender & learning time"]
    D -->|Yes| F{"What is updateMode?"}
    F -->|Off| G["Working as expected: recommendations only"]
    F -->|Initial| H{"Did new Pods pass through webhook?"}
    H -->|No| I["Old Pods never mutate;<br/>check rollouts/Pod creation"]
    F -->|Recreate / Auto| J["Updater, PDB, replica budget,<br/>evictions & Pod lifecycle"]
    F -->|InPlaceOrRecreate| K["API/runtime Pod resize<br/>& recreate fallback"]
    H -->|Yes| L{"Did new Pod requests change?"}
    J --> L
    K --> L
    L -->|No| M["Admission, CRD, targetRef,<br/>resourcePolicy, webhook/TLS"]
    L -->|Yes| N{"Are new Pods Ready?"}
    N -->|No| O["Node capacity, Quota, LimitRange,<br/>OOMs, probes & app health"]
    N -->|Yes| P["Measure SLO, CPU, memory, cost;<br/>verify net benefit"]
~~~

### 17.1. Scenario: API Server Rejects `VerticalPodAutoscaler`

~~~text
error: no matches for kind "VerticalPodAutoscaler"
in version "autoscaling.k8s.io/v1"
~~~

Checks:

~~~bash
kubectl api-resources --api-group=autoscaling.k8s.io
kubectl get crd verticalpodautoscalers.autoscaling.k8s.io
kubectl get crd verticalpodautoscalers.autoscaling.k8s.io -o yaml
~~~

If the CRD is absent, ask the platform team to install an approved VPA release. If the CRD exists with different served versions, align your manifest's `apiVersion`. For `Forbidden`, fix RBAC rather than creating CRDs or cluster-wide roles yourself.

### 17.2. Scenario: VPA Exists Yet `status.recommendation` Is Empty

Possible causes:

- `spec.targetRef` has wrong API group/kind/name, or the workload has zero Pods.
- Recommender is not running or lacks RBAC to read Pods/metrics or write status.
- Metrics pipeline lacks samples or suffered an outage.
- Pods just started and lack sufficient history/confidence.
- Pods crash repeatedly before samples accumulate.
- Container name mismatches `resourcePolicy.containerPolicies[].containerName`.
- Conflicting VPA targets or invalid resourcePolicy fields for your version.

Inspect sequentially:

~~~bash
kubectl -n TEN_NAMESPACE get verticalpodautoscaler TEN_VPA -o yaml
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT -o yaml
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE top pods
~~~

When system logs are needed, platform engineers inspect the **recommender** Deployment in its namespace. Never cite `kubectl top` output as proof that sufficient VPA history exists.

### 17.3. Scenario: `Initial` Mode Yet Pod Requests Stay Unchanged

Check:

1. Are you looking at an **old Pod or a newly created Pod**? `Initial` mutates only at creation.
2. Was the VPA admission webhook invoked in the cluster?
3. Does `targetRef` match the Deployment/Pod cleanly?
4. Did the recommender already hold a valid recommendation when the Pod was created?
5. Did `resourcePolicy` exclude that container or resource?
6. Did proposed requests stay inside valid LimitRanges, Quotas, and limits?
7. Did another `MutatingWebhookConfiguration`, ordering rule, or `failurePolicy` interfere?

Switching a VPA from `Off` to `Initial` **after Pods already started** leaves existing Pods at their original requests—that is expected behavior.

### 17.4. Scenario: `Recreate` Mode Yet Pods Are Not Replaced

A mismatch between target and current requests does not force instant eviction. Possible reasons:

- Delta falls below the updater's minimum change threshold.
- A PDB blocks voluntary eviction.
- Too few replicas exist under the updater's minimum replica safeguard.
- Pods are already Pending/terminating, or replacements cannot spin up.
- Updater lacks Eviction API RBAC or logs errors.
- `resourcePolicy` caps the change so the updater sees no action needed.
- Cluster lacks node capacity, causing the updater to hold off or replacements to stall.

**Do not delete Pods manually to "force VPA to work."** Manual deletion hides why the updater held back and risks service outages or data loss.

### 17.5. Scenario: Admission Webhook TLS Errors

Typical error patterns:

~~~text
failed calling webhook ...
x509: certificate signed by unknown authority
no endpoints available for service ...
context deadline exceeded
~~~

Platform troubleshooting checklist:

- Check admission controller Service endpoints, Pod logs, and readiness.
- Check TLS certificate SANs, CA bundle, and certificate rotation.
- Check API server → webhook Service network connectivity.
- Review `MutatingWebhookConfiguration` selectors, timeouts, and `failurePolicy`.
- Never flip `failurePolicy` or disable cluster-wide webhooks just to unblock one lab namespace.

If a fail-closed webhook breaks, workload Pod creation across namespaces can stall—requiring prompt platform incident response and rollback.

### 17.6. Scenario: Replacement Pods Stay Pending or Admission Rejects Creation

~~~bash
kubectl -n TEN_NAMESPACE describe pod TEN_POD
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
kubectl -n TEN_NAMESPACE get resourcequota,limitrange
kubectl -n TEN_NAMESPACE get pod TEN_POD -o yaml
~~~

Inspect:

- Do new requests exceed node allocatable capacity?
- Are node affinity, taints/tolerations, topology spread, or storage topology constraints blocking placement?
- Did `replicas + surge` with larger requests breach namespace ResourceQuotas?
- Did updated requests exceed old limits under `RequestsOnly`?
- Do LimitRanges reject min/max sizes or request-to-limit ratios?
- Can the node autoscaler add capacity, or did it hit quotas/pool caps?

Never declare "the VPA recommendation is wrong" purely from `Pending`; the sizing might accurately match app usage while cluster capacity falls short. Conversely, if recommendations balloon abnormally, tighten VPA bounds and profile the app.

### 17.7. Scenario: New Sizing Applied Yet SLOs Worsen

Higher memory requests can push Pods onto different nodes, lower packing density, or lengthen startup. Changed CPU limits change throttling behavior. Under `Recreate`, in-flight requests may break if termination is abrupt.

Evaluate:

- p95/p99 latency, error rate, retry rate.
- CPU throttling, RSS/cgroup memory, `OOMKilled`, GC pauses.
- Pod readiness, rollout timelines, container restarts.
- Node capacity, autoscaler activity, quota pressure, cost.
- Scheduler Pending events, PDB blocks, available replica counts.

**VPA matching its target is not the same as meeting performance goals.** If SLOs regress, flip VPA back to `Off` per runbook, stop auto-updates, investigate, and roll back Pod templates if warranted.

## 18. Symptom and Remediation Matrix

| Symptom | First Layer to Inspect | Evidence |
| --- | --- | --- |
| `kubectl get vpa` says resource type not found | VPA CRD / served versions | `api-resources`, `get crd` |
| `Forbidden` reading/creating VPA | Namespace/cluster RBAC | `kubectl auth can-i`, audit logs |
| VPA exists without recommendations | Recommender / metrics / `targetRef` | VPA status, workload Pods, metrics logs |
| Recommendations appear for only one container | `containerPolicies`, Pod container names | VPA status, Deployment spec |
| `uncappedTarget` higher than `target` | Policy bounds or recommendation caps | `minAllowed`/`maxAllowed`, recommender |
| `kubectl top` shows tiny numbers while VPA target is high | Instant snapshot vs. historical peaks | History windows, usage series |
| `Off` mode yet Pod requests stay fixed | **Working as expected** | `spec.updateMode: Off` |
| `Initial` mode yet old Pods stay unchanged | **Working as expected** | Pod UID / `creationTimestamp` |
| `Initial` mode yet new Pods stay unmutated | Webhook / target / policy / metrics | Pod spec vs. VPA recommendation, admission logs |
| `Recreate` mode does not evict | PDB, updater, thresholds, `minReplicas`, RBAC | Updater logs/events, PDB status |
| Pods replaced repeatedly | VPA update cadence, unstable workload | Eviction events, request history, crashes |
| VPA webhook throws `x509` errors | Certs / CA bundle / config | Webhook errors, TLS rotation |
| Pods Pending after larger recommendations | Scheduler, quotas, node capacity | `describe pod`, `Insufficient cpu/memory` |
| Admission rejects resource values | LimitRange, ResourceQuota, req > limit | Pod creation events / rejection messages |
| HPA replicas oscillate after VPA bumps CPU request | HPA utilization denominator feedback | HPA status/metrics + VPA requests |
| JVM still OOMKilled after resizing | Memory limit, native memory, tmpfs, leaks | Container `lastState`, heap/native telemetry |
| Heavy CPU throttling despite higher request | Low CPU limit or true CPU saturation | CPU throttled metrics, limits |
| Node autoscaler stops adding nodes | Quotas / pool caps / topology / affinity | Autoscaler logs, Pod scheduling Events |
| Stateful app loses local temp files under `Recreate` | Pod replacement / `emptyDir` | Pod UID, volume spec, recovery logs |
| In-place mode fails to apply | Version / runtime / feature gate support | CRD schema, resize conditions, controller logs |
| Reasonable VPA target yet app downtime | Evictions / readiness / draining / cold start | Request logs, Pod UID / conditions |
| GitOps Deployment template differs from Pod spec | Admission mutation | Compare Deployment template vs. live Pod requests |
| Stale VPA status after metrics outage | Recommender / metrics pipeline health | Status timestamps, controller/metrics logs |

## 19. Production VPA Adoption Workflow

A lower-risk rollout splits into **independent gated phases**, rather than jumping straight from "no VPA" to "auto-evicting production Pods."

### 19.1. Phase 0 — Inventory and Workload Selection

1. List Deployments/StatefulSets with visibly under- or over-sized CPU/memory requests.
2. Map existing HPAs, node autoscalers, KEDA, operators, and controllers.
3. Classify stateful vs. stateless workloads, replica counts, PDBs, and ephemeral state.
4. Document readiness, startup, termination behavior, and eviction tolerance.
5. Gather long-term usage, latency, OOMs, CPU throttling, node capacity, and cost baselines.

### 19.2. Phase 1 — Platform-Managed VPA Installation

1. Pin compatible versions and review manifests/Helm charts/CRDs/RBAC.
2. Verify metrics history / recommender integration.
3. Configure admission webhook TLS/CA rotation and `failurePolicy`.
4. Verify controller readiness, logging, and observability.
5. Test upgrades and rollbacks in staging first.

Never ask app teams to deploy cluster-scoped controllers when they only need namespace-level sizing.

### 19.3. Phase 2 — Start in `Off` and Review Recommendations

- Deploy `Off`-mode VPAs targeting chosen workloads.
- Scope containers and bounds against LimitRanges, Quotas, and node shapes.
- Observe across full load cycles including peaks and batch jobs.
- Compare recommendations against live Pod requests, limits, and SLOs.
- Log instances where `uncappedTarget` hits policy caps.

If load patterns are erratic or metrics are incomplete, **stay in `Off`**—never flip on `Auto` hoping VPA "learns faster."

### 19.4. Phase 3 — Trial `Initial` or Manual Canary Updates

App teams pick either:

- **`Initial` mode:** new Pods receive sizing at admission while app/platform teams manage rollouts.
- **Manual updates:** adjust requests/limits in GitOps templates using reviewed recommendations.

Pilot 1–2 low-risk workloads first. Measure scheduling, HPA behavior, JVM memory, cost, and rollback speed. If new Pods stall unready, flip VPA back to `Off` and revert manifests cleanly.

### 19.5. Phase 4 — Consider `Recreate`/In-Place Only When SLOs and Capacity Allow

Minimum prerequisites:

- Controller version supports the chosen mode reliably.
- Replica counts, readiness, and PDBs tolerate disruptions.
- No irreplaceable local Pod state exists.
- Requests/limits/bounds fit Quotas and LimitRanges cleanly.
- Node capacity accommodates resized Pods safely.
- Alerts monitor eviction rates, Pending Pods, OOMs, latency, and availability.
- Clear rollback procedures, ownership, and maintenance windows exist.

**Never make `Recreate` the cluster-wide default for every Pod.** Stateful workloads, singletons, long-running jobs, and slow-starting apps require dedicated evaluation.

### 19.6. Phase 5 — Ongoing Operations

Periodically audit:

- Actual usage vs. declared requests/limits.
- VPA `target`, bounds, and `uncappedTarget`.
- Pod replacement/resize frequency.
- HPA replicas/metrics and node autoscaler activity.
- PDB compliance and SLO error budgets.
- Cost efficiency, cold starts, OOM/GC health, and user-facing SLOs.

Aim for **explainable, measurable, and reversible control**, not blindly driving CPU/memory requests as low as possible.

## 20. Common Misconceptions About VPA

**"VPA is built into Kubernetes out of the box just like HPA."** Do not assume so; check that CRDs and VPA controllers are installed.

**"Creating a VPA CustomResource guarantees recommendations."** False. Recommender and metrics sources must be running and fed properly.

**"Having metrics-server proves VPA works."** False. Recommender RBAC/history, webhooks, updaters, and accurate `targetRef` also matter.

**"Both VPA and HPA just scale Pod counts."** False. VPA sizes container requests; HPA adjusts replica counts.

**"VPA `target.cpu` equals current CPU usage."** False. It is a historical/statistical recommendation shaped by policy.

**"`target.memory` means containers already request that amount."** False. Inspect live Pod specs separately.

**"`Off` mode stops the recommender from running."** False. `Off` still generates recommendations without mutating Pods automatically.

**"`Off` mode prevents all Pod restarts."** False. It only disables VPA's own interventions.

**"`Initial` mode resizes running Pods immediately when targets change."** False. It applies only when Pods are **newly created** via eligible admission.

**"`Recreate` edits one field in place without replacing Pods."** False. The updater can evict/replace Pods to apply updated requests.

**"`Auto` is always the smoothest zero-downtime resize method."** False. Behavior varies by release and often implies recreate semantics.

**"`InPlaceOrRecreate` guarantees zero evictions."** False. It includes Recreate fallback and requires runtime/version support.

**"Higher memory recommendations eliminate all OOM kills."** False. Memory limits, JVM native/heap allocations, leaks, and node pressure still apply.

**"CPU request equals CPU limit."** False. Requests and limits govern separate scheduling vs. runtime enforcement semantics.

**"`RequestsOnly` always works even when targets exceed limits."** False. Invalid specs can block mutations or Pod creation.

**"`minAllowed`/`maxAllowed` guarantee application SLOs."** False. They are VPA policy guardrails, not performance guarantees.

**"Every target update triggers immediate Pod eviction."** False. Updaters apply thresholds and availability checks per version/policy.

**"Turning on `Recreate` preserves `emptyDir` contents."** False. Pod replacement initializes fresh `emptyDir` storage.

**"PodDisruptionBudgets guarantee zero downtime under all conditions."** False. They regulate eligible voluntary disruptions only, never replacing HA or readiness.

**"Deployment `maxUnavailable=0` blocks all VPA evictions."** Do not assume so; updater eviction logic and PDBs operate distinctly.

**"VPA creates extra RAM when nodes run out."** False. Node autoscaling or node capacity is required.

**"Combining VPA with CPU-utilization HPA is always stable."** False. Changing CPU requests shifts HPA's denominator directly.

**"VPA and HPA can never be combined in any way."** Too extreme. They can work together using external/custom metrics or separate resources once designed and tested.

**"Pods going Pending after VPA proves the recommender is wrong."** Not necessarily; check quotas, affinity, and node capacity first.

**"The admission controller modifies the Deployment template."** Usually it mutates new Pods at admission while templates retain original requests.

**"Adding VPA cures memory leaks."** False. VPA merely recommends higher numbers while the leak itself remains unfixed.

**"Checking `kubectl top` alone suffices to choose VPA bounds."** False. Include history, SLOs, peaks, node shapes, and app profiles.

**"`VPA Off` needs no working metrics path."** If you want meaningful recommendations, the recommender/metrics pipeline still needs data.

**"Switching VPA back to `Off` immediately reverts live Pod resources."** False. Existing resized Pods retain their specs until replaced cleanly.

**"Seeing a VPA recommendation makes `Recreate` safe for single-replica StatefulSets."** False. Evaluate downtime, PVCs, quorum, termination, and storage carefully.

## 21. Self-Assessment Exercises

1. What does HPA modify, and what does VPA recommend or adjust? Give one fitting example for each.
2. Running `kubectl get verticalpodautoscaler` on a Kubernetes cluster returns "resource type not found." What CRD and VPA installation possibilities explain this?
3. The VPA CRD exists, yet `status.recommendation` stays empty. Name at least five components or details to inspect.
4. How do the responsibilities of recommender, updater, and admission controller differ?
5. Why can an admission controller update CPU/memory requests on new Pods while the Deployment template keeps old values?
6. What should `spec.targetRef` target if VPA needs to evaluate Deployment `orders-api`?
7. Under VPA `Off`, can `status.recommendation` be read? Does VPA evict Pods automatically to apply sizing?
8. Under VPA `Initial`, when a new recommendation arrives, do already-running Pods update requests immediately?
9. Under `Recreate`, how does the VPA updater modify Pods, and why do readiness probes and PDBs matter?
10. Can you assume `InPlaceOrRecreate` works on every Kubernetes cluster? Why or why not?
11. Why should `Auto` never be interpreted as "VPA always picks zero-downtime resizing automatically"?
12. How do `target`, `lowerBound`, `upperBound`, and `uncappedTarget` differ inside VPA status?
13. VPA targets CPU 300m / memory 600Mi, yet live Pod requests remain 100m / 128Mi. Give at least three valid explanations.
14. Does `maxAllowed.memory: 1Gi` guarantee Pods never OOM? What else must be checked?
15. What risk arises when `RequestsOnly` recommends a 512Mi memory request while the template has a 256Mi memory limit?
16. VPA manages CPU/memory via `controlledResources`. How do you exclude a sidecar container from VPA sizing?
17. How can a CPU-utilization HPA oscillate when VPA modifies CPU requests on the same workload?
18. What HPA/VPA pairing strategy avoids direct denominator conflict?
19. If VPA bumps a Pod's memory request from 256Mi to 4Gi while eligible nodes have only 1Gi free, what happens?
20. Does a node autoscaler always fix Pods Pending due to VPA request increases? Give two exceptions.
21. How can `ResourceQuota` and `LimitRange` block VPA admission from applying updated resource values?
22. Does a PodDisruptionBudget guarantee zero downtime during `Recreate`? Why or why not?
23. A Pod keeps caches/sessions in an `emptyDir` volume. Why can VPA updater evictions cause undesirable side effects?
24. For JVM apps, why does bumping memory requests not stop OOMs when heap, direct buffers, native memory, and tmpfs share RAM?
25. `kubectl top` shows 10m CPU while VPA targets 200m. Why shouldn't you conclude these values contradict?
26. When enabling `VPA Off` on a lab Deployment, what before/after evidence confirms VPA performed no mutations?
27. When testing `Initial`, why record Pod UIDs beforehand and trigger a rollout restart on **only the lab Deployment**?
28. If the VPA webhook returns `x509: certificate signed by unknown authority`, at which layer and by whom should it be fixed?
29. A `Recreate` VPA does not evict Pods despite mismatched requests. Why shouldn't you manually delete Pods to "force it"?
30. Outline at least eight steps in a production rollout from `VPA Off` through approved automatic updates.

### Suggested Answers

- **Q1:** HPA adjusts replica counts; VPA recommends/adjusts container CPU/memory requests. HPA fits horizontal stateless scaling; VPA fits container rightsizing.
- **Q2:** Missing CRD / unserved API version, or API discovery/RBAC issues; inspect `api-resources`/CRDs and platform VPA installation.
- **Q3:** `targetRef`, Pod existence, container names, metrics/recommender sources, recommender health/RBAC, learning history duration, and VPA CRD schema/conditions.
- **Q4:** Recommender analyzes usage and writes recommendations; updater evaluates Pod replacement/resizing when allowed; admission controller mutates new Pods per policy.
- **Q5:** Admission mutation modifies new Pod objects directly rather than rewriting `Deployment.spec.template`.
- **Q6:** `apiVersion: apps/v1`, `kind: Deployment`, `name: orders-api`, in the same namespace as the VPA.
- **Q7:** Yes if metrics suffice; `Off` performs neither automatic evictions/resizes nor automatic admission updates.
- **Q8:** No; `Initial` applies only when new Pods pass through eligible admission.
- **Q9:** It submits Eviction API requests so the controller spawns replacement Pods and admission injects sizing; healthy replicas, graceful shutdown, and suitable PDBs protect availability.
- **Q10:** No; requires compatible VPA version/CRD, Kubernetes Pod resize support, kubelet/runtime support, and fallback handling.
- **Q11:** `Auto` carries legacy/release-specific semantics and promises neither zero downtime nor optimal strategies.
- **Q12:** `target` is the policy-bounded recommendation; `lower`/`upper` show reference confidence bounds; `uncappedTarget` shows the pre-cap target.
- **Q13:** `Off`/`Initial` waiting for new Pods, updater holding back on PDB/thresholds, admission not mutating, metrics incomplete, or pre-existing Pods.
- **Q14:** No; memory limits, leaks/native memory, node pressure, and SLOs still need inspection.
- **Q15:** Request > limit creates invalid specs, causing policy caps, skipped mutations, or rejected Pod creation.
- **Q16:** Specify `containerPolicies` explicitly for the app container and set `mode: "Off"` for the sidecar per schema/implementation.
- **Q17:** Raising CPU requests shrinks usage/request percentage at steady load, prompting HPA to scale down, raising per-Pod load and restarting oscillation.
- **Q18:** Scale HPA on external/custom metrics decoupled from request denominators, or let VPA manage only resources HPA ignores—testing stability carefully.
- **Q19:** Replacement Pods can sit Pending with `Insufficient memory`, shrinking available replicas if old Pods were evicted first.
- **Q20:** No; node pools may lack large enough shapes, or quotas/max nodes/topology/taints block scaling, or no node autoscaler exists.
- **Q21:** Updated requests/limits breach namespace hard quotas or LimitRange min/max/ratio rules, triggering admission rejection.
- **Q22:** No; PDBs bound only certain voluntary evictions and neither replace readiness nor prevent node failures/app crashes.
- **Q23:** Pod replacement clears `emptyDir` and writable layers, losing sessions, uncommitted work, or warm caches.
- **Q24:** Requests govern scheduling/accounting only; cgroup OOM kills depend on memory limits and combined heap/native/tmpfs usage.
- **Q25:** `top` captures an instant snapshot while VPA aggregates history/peaks/policies; declared requests are a third distinct figure.
- **Q26:** Record VPA mode/status, Deployment template, live Pod requests, Pod UIDs, readiness/events, and metrics.
- **Q27:** UIDs confirm fresh Pod creation since `Initial` skips existing Pods, while limiting rollouts to the lab avoids production disruption.
- **Q28:** Platform/controller owners fix admission webhook TLS/CA bundles/certificate rotation—never bypass TLS cluster-wide.
- **Q29:** Hides real updater blockers (PDBs, thresholds, RBAC, capacity) and jeopardizes availability or local Pod state.
- **Q30:** Inventory workloads; verify CRDs/controllers/metrics/RBAC/TLS; gather history; start in `Off`; review bounds/limits/SLOs; pilot `Initial` or manual PR updates; check HPA/PDB/capacity/quotas; monitor rollouts; consider `Recreate`/in-place only when verified; maintain rollback and audit trails.

## 22. Pre-Apply Verification Checklist

| Item | Verification or Decision |
| --- | --- |
| Right cluster & namespace | `kubectl config current-context`, namespace ownership |
| VPA CRD & API installed | `kubectl api-resources --api-group=autoscaling.k8s.io` |
| Compatible versions | VPA release/CRD/Kubernetes/runtime/CSI alignment |
| Recommender healthy | Recommendations receive valid metrics/history and samples |
| Updater healthy (if needed) | Logs/Events/eviction permissions checked |
| Admission controller healthy (if needed) | Webhook Service/TLS/CA/`failurePolicy` verified |
| Accurate `targetRef` | Exact API version/kind/name/namespace of workload |
| No conflicting VPA targets | Single sizing owner per workload |
| Explicit `updateMode` | Supported Off/Initial/Recreate/Auto/InPlaceOrRecreate selected |
| Accurate `containerPolicies` | Container names/wildcards/mode and `controlledResources` |
| Bounds fit SLOs & nodes | `minAllowed`/`maxAllowed` neither too narrow nor too wide |
| Compatible requests & limits | No request > limit; CPU throttling & OOM considered |
| Quotas/LimitRanges satisfied | New requests stay within namespace budgets |
| HPA interactions controlled | No utilization-denominator feedback on shared resources |
| Node capacity available | Scheduler, allocatable, node pools, quotas, topology |
| Readiness & termination ready | Startup, SIGTERM, connection draining, graceful shutdown |
| PDBs & replica budgets aligned | Prevents unintended capacity drops |
| Expendable ephemeral data | `emptyDir`/writable layers hold no irreplaceable outputs |
| Stateful recovery tested | PVCs, replication/quorum/fencing, backups/restores |
| Java memory profile understood | Heap, metaspace, direct buffers, thread stacks, tmpfs |
| Telemetry & SLOs tracked | Latency, errors, OOMs, throttling, Pending, cost |
| Clear change ownership | Platform vs. app team boundaries, PR reviews, audit trail |
| Rollback ready | Revert VPA to `Off`, GitOps template rollback, clean rollouts |
| Tested in staging | Never use production auto-eviction as your first test |

## 23. Safe Lab Cleanup

**Clean up only objects you created inside `vpa-lab`.** First inspect:

~~~bash
kubectl config current-context
kubectl -n vpa-lab get verticalpodautoscalers.autoscaling.k8s.io
kubectl -n vpa-lab get deployments,pods,services
kubectl -n vpa-lab get pvc
kubectl -n vpa-lab get secrets,configmaps
~~~

If using a **shared** lab namespace, never delete the namespace. Delete only your named VPA and lab resources:

~~~bash
kubectl -n vpa-lab delete verticalpodautoscaler vpa-demo-web --ignore-not-found
kubectl -n vpa-lab delete deployment vpa-demo-web --ignore-not-found
kubectl -n vpa-lab delete pod vpa-demo-client --ignore-not-found
kubectl -n vpa-lab delete service vpa-demo-web --ignore-not-found
~~~

If VPA CRDs **do not exist**, deleting the `VerticalPodAutoscaler` type may fail even with `--ignore-not-found`; simply skip that line without creating CRDs just to delete one.

Only if you created `vpa-lab` yourself, verified no other workloads/data exist inside, and have deletion permission:

~~~bash
kubectl delete namespace vpa-lab
~~~

**Never delete shared namespaces.** Namespace deletion wipes resources omitted by `kubectl get all`, including PVCs, Secrets, and CustomResources. This lab never asks you to edit or delete CRDs, ClusterRoles, ClusterRoleBindings, MutatingWebhookConfigurations, `metrics-server`, VPA controller Deployments, or platform namespaces—those are **cluster-wide infrastructure** owned by the platform team.

### 23.1. Lab Report Template

~~~text
CONTEXT:                    <approved practice cluster>
NAMESPACE:                  vpa-lab
VPA_CRD_SERVED:             yes / no / unknown
RECOMMENDER_AVAILABLE:      yes / no / unknown
ADMISSION_AVAILABLE:        yes / no / unknown
TARGET_DEPLOYMENT:          vpa-demo-web
VPA_MODE_BASELINE:          Off
DEPLOYMENT_TEMPLATE_REQUEST: cpu 25m, memory 32Mi
LIVE_POD_REQUEST_BEFORE:    <observed value>
RECOMMENDATION:             <observed target / pending metrics>
LIVE_POD_REQUEST_AFTER_OFF: <observed value>
POD_UIDS_BEFORE/AFTER:      <observed UIDs if collected>
INITIAL_OPTIONAL:           pass / skipped / blocked + reason
EXTERNAL_EFFECTS:           none expected from VPA Off
CLEANUP:                    completed / owner follow-up
RESULT:                     pass / pending metrics / blocked / failed
~~~

Never fabricate recommendations or Pod UIDs. If metrics never arrived, log `PENDING_METRICS` rather than claiming VPA computed a target. For STEP 4, this is a **hands-on exercise guide**—without executing commands against a live cluster, do not claim a specific VPA installation is confirmed healthy.

## 24. Key Takeaways and Operating Rules

**VerticalPodAutoscaler (VPA) is an add-on Kubernetes autoscaling system** pairing **`autoscaling.k8s.io` CRDs with recommender, updater, and admission controller components** to analyze CPU/memory usage and recommend or apply container request sizing per policy. Clusters require matching CRDs/versions, metrics/history pipelines, RBAC, webhook TLS, and controllers; **creating a VPA object alone does not change Pod requests**.

**`Off` is observation-only**, `Initial` sizes Pods **at creation**, `Recreate` can evict existing Pods to apply updates, and `Auto`/`InPlaceOrRecreate` behave according to VPA/Kubernetes/runtime versions. `target`, `lowerBound`, `upperBound`, and `uncappedTarget` are **recommendations**, not live consumption or running requests. `controlledResources`, `controlledValues`, and `minAllowed`/`maxAllowed` must stay compatible with limits, LimitRanges, ResourceQuotas, node capacity, and SLOs. VPA neither replaces HPA/Cluster Autoscaler nor pairs safely with CPU/memory-utilization HPA on the same resource without careful decoupling.

**Applying recommendations can trigger Pod replacement, Pending states, or outages**, particularly for singletons, stateful apps, and Pods relying on `emptyDir`. Safe adoption follows **observe in `Off` → validate metrics and bounds → apply manually or via `Initial` in staging → measure SLOs/capacity → consider `Recreate`/in-place only when workload, controller, and recovery plans are ready**. Always distinguish VPA recommendations, Deployment templates, live Pod specs, and actual usage; pair changes with PDBs, readiness probes, graceful shutdowns, backups, and rollback plans. **VPA is a data-driven sizing assistant—not a cure for memory leaks, missing nodes, or zero-downtime guarantees.**
