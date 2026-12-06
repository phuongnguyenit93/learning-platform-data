# Distinguishing Workload Errors from Underlying Add-on or Infrastructure Service Errors

> **Chapter:** Infrastructure Troubleshooting  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`  
> **Context:** Find root causes when Pods, Deployments, StatefulSets, Services, Ingress/Gateways, or Jobs behave abnormally; distinguish application config/code errors from Kubernetes add-on, control plane, node, storage, network, or external service failures. Practice observing and remediating around desired state, minimal changes, and safe operations.

A newly updated Deployment may hit `CrashLoopBackOff` due to a misconfigured environment variable. Yet the exact same symptom can also occur when the application cannot reach a shared database due to DNS or network errors. An HTTP 503 from Ingress may stem from unready application Pods, a Service lacking valid EndpointSlices, a broken gateway controller, certificate failures, or upstream connection failures. A `Pending` Pod may stem from oversized CPU requests, wrong node affinity, an unbound PVC, quota/admission rejecting Pod creation upfront, or a node pool lacking capacity.

The key takeaway: **a symptom observed on a workload does not prove the fault lies inside that workload**; conversely, an apparently "cluster-wide" incident does not prove the control plane is broken. You must isolate each dependency path using evidence from the Kubernetes API, Events, controller status, authorized logs, telemetry, change history, and controlled control-group tests.

This document does not require cluster-admin and never suggests "testing" by deleting CoreDNS, restarting kubelet, disabling CNI, patching admission webhooks, or changing node taints on shared clusters. The hands-on portion consists of **scenario analysis and read-only commands**, executed solely in authorized environments and namespaces.

## Learning Objectives

After this lesson, you will be able to:

1. Describe the boundaries between **workloads**, **Kubernetes add-ons**, the **control plane**, **nodes**, and **services outside the cluster**.
2. Move from symptoms to hypotheses using **blast radius, timing, dependency layers, and counterevidence**.
3. Distinguish Pods **not created by the API**, Pods **not yet scheduled**, Pods **bound yet not started**, **restarting** containers, Pods **not Ready**, and requests **failing on the data path**.
4. Use `kubectl get/describe/logs/events` inside a namespace to inspect state without mutating resources.
5. Interpret `Pending`, `ImagePullBackOff`, `CreateContainerConfigError`, `CrashLoopBackOff`, `FailedMount`, `FailedScheduling`, and admission errors accurately without mistaking them for final root causes.
6. Diagnose the difference between misconfigured Service selectors/EndpointSlices/probes and failures in **CNI, kube-proxy/eBPF, CoreDNS, or Ingress/Gateway**.
7. Identify signs of failures in **CSI/storage backends**, container registries, image pull secrets, nodes/kubelet/container runtime, `metrics-server`, admission webhooks, or the API server.
8. Distinguish **application resource exhaustion** from node pressure, quotas, autoscalers/node pools, or shared backends.
9. Trace relationships among Deployment rollouts, ConfigMaps/Secrets, ServiceAccounts/RBAC, NetworkPolicies, and post-change incidents.
10. Build an **evidence matrix** and runbook prioritizing low-risk measurements before executing rollbacks or mitigations.
11. Coordinate effectively across application, platform, network, storage, security, and external provider owners when root causes span multiple layers.
12. Solve realistic scenarios without confusing correlation with causation.

## 1. Establish Ownership Boundaries Before Diagnosing

### 1.1. What are workloads and add-ons?

**Workloads** are resources and processes serving application goals:

- Deployments/ReplicaSets/Pods for APIs or frontends.
- StatefulSets for databases/caches, with PVCs where needed.
- Jobs/CronJobs for batch tasks.
- ConfigMaps/Secrets, ServiceAccounts, readiness/liveness/startup probes, resource requests/limits, and Service/Ingress/Gateway routing managed by the application team.
- App libraries, container runtime inside the image, connection pools, and client logic.

**Add-ons or infrastructure services** are shared components supporting multiple workloads:

- **CNI/network dataplane:** provides Pod networking, IPs/routing/policies; may use eBPF.
- **Service dataplane:** `kube-proxy`, or a CNI/proxyless replacement.
- **CoreDNS/NodeLocal DNSCache:** service name resolution.
- **CSI drivers/controllers:** provision, attach, mount, and resize volumes.
- **Ingress/Gateway controllers and load balancers:** route external traffic into the cluster.
- **metrics-server and metrics/custom metrics adapters:** supply portions of metrics for `kubectl top` or HPA.
- **Admission controllers/webhooks/policy engines:** validate/mutate API requests before persistence.
- **Autoscaling, certificate/external-secrets, service mesh, logging/monitoring agents:** architecture-dependent.
- **Core control plane:** API server, scheduler, controller manager, etcd.
- **Node components:** kubelet, CRI/container runtime, host kernel, filesystems, and networking.

An add-on is often itself a **Kubernetes Deployment/DaemonSet/Pod**. Hence "CoreDNS Pod in CrashLoopBackOff" may be an **add-on workload incident for CoreDNS**, yet from an application perspective it is **shared underlying infrastructure**. Classify by **role and blast radius**, not solely by resource Kind.

### 1.2. One incident can have two contributing causes

For example, a checkout API exhibits:

~~~text
Checkout app:
  connection timeout too short
      ↓
Cloud database:
  latency spike lasting 10 minutes
      ↓
App restarts immediately on DB timeout
      ↓
Service loses endpoints
      ↓
Ingress returns 503
~~~

The **trigger** is DB latency; the **amplifier** is app readiness/liveness/restart behavior; the **customer symptom** is 503. Blaming only "app bug" or "cloud outage" misses half the remediation.

### 1.3. Dependency path model

~~~mermaid
flowchart LR
    CLIENT["Client / external dependency"] --> LB["LB / Ingress / Gateway"]
    LB --> SVC["Service / EndpointSlices"]
    SVC --> NET["CNI / service dataplane"]
    NET --> POD["Pod / container process"]
    POD --> DEP["DB / queue / external API"]
    POD --> DNS["DNS / CoreDNS"]
    API["API server / admission"] --> CTRL["Controllers / scheduler"]
    CTRL --> NODE["Node / kubelet / runtime"]
    NODE --> POD
    CSI["CSI / storage backend"] --> POD
~~~

When users report `POST /checkout` failures, verify **whether requests even reach the container**. If not, application code may not be running yet. If they arrive and return 500, a shared backend may still be responsible. If the Pod hasn't been created, investigate admission/scheduling/runtime rather than HTTP handlers.

### 1.4. Use "blast radius" as a hint, not sole proof

| Scope | Possibilities to Check | Counterexamples to Remember |
| --- | --- | --- |
| Single Pod | Container crash, specific node, Pod's PVC mount | Same infra bug might happen to hit only that node |
| One Deployment/release | Image/tag, env, probes, ConfigMap, Secret, SA | Add-on NetworkPolicy or webhook scoped specifically to that app |
| One namespace | Quotas, namespace policies, RBAC, DNS egress | CNI issue may happen to match only this namespace |
| Multiple namespaces on same node | Node NIC/disk/kubelet/CNI, node-local DNS | Same broken image/config deployed onto that node |
| Multiple services in same zone | Zone network/storage/LB/backend | Same config rollout or shared dependency could also explain it |
| Cluster-wide | Control plane, DNS, shared gateway, cloud dependency | A global application config change also hits all workloads |

Conclusions require **timestamps, paths, events, and control-group checks**. Never say "multiple namespaces are failing so CNI must be broken" without inspecting CNI and shared dependencies directly.

### 1.5. Do not confuse "object missing" with "object Pending"

Two completely different scenarios:

~~~text
A. Admission/Quota rejects Pod creation
   → API server never persists the new Pod
   → kubectl get pod <expected-name>: NotFound
   → ReplicaSet/Job events may show FailedCreate

B. Pod is created, yet scheduler has not bound a node
   → object exists, usually STATUS Pending
   → describe Pod: PodScheduled=False, FailedScheduling
~~~

Looking for a nonexistent Pod and concluding "the scheduler isn't running" is wrong in case A. **Check the controller and API error response** to see whether creation was rejected.

## 2. Hypothesis – Evidence – Counterevidence Workflow

### 2.1. Six initial questions

1. **Who is impacted?** Clients, request paths, services, namespaces, nodes, zones, or cluster?
2. **Since when?** Timestamp, timezone, deployment/scale/node/config/policy changes?
3. **First point of failure?** Admission, scheduling, image, mount, process start, readiness, Service, DNS, gateway, or external backend?
4. **What is still healthy?** Control Services/Pods/namespaces/nodes/zones along the same path?
5. **Direct evidence?** API errors, conditions, Events, logs/metrics/traces, EndpointSlices, backend telemetry?
6. **Lowest-risk test?** Read-only inspection, config comparison, synthetic checks in sandbox—no wide cluster mutations?

### 2.2. Distinguishing key terms

| Term | Example | Meaning |
| --- | --- | --- |
| **Symptom** | `Ingress 503` | Failure observed by clients |
| **Hypothesis** | "EndpointSlice has no Ready endpoints due to wrong readiness probe" | Plausible explanation requiring verification |
| **Evidence** | EndpointSlice has no Ready endpoints; Pod listens on a different port than probe | Confirms a link in the causal chain |
| **Counterevidence** | Other Pods in the same Service are Ready; direct in-cluster access works | Narrows scope or refutes hypothesis |
| **Root cause** | Release changed probe port 8080→9090 while app still listens on 8080 | Actual change that introduced the fault |
| **Contributing factor** | `maxUnavailable` too high caused all endpoints to disappear during rollout | Worsened incident impact |

An `Event: BackOff` is evidence of container restarts—**not why the container exited**. Always check `lastState.terminated.reason/exitCode` and application logs first.

### 2.3. Comparing a "failing case" against a healthy control

Example:

~~~text
Pod A (checkout) on node-1: DNS fail
Pod B (payments) on node-1: DNS fail
Pod C (checkout) on node-2: DNS OK
CoreDNS server Pods Ready
~~~

The hypothesis of node-local networking or NodeLocal DNSCache on `node-1` is stronger than "cluster-wide CoreDNS outage". Still, verify policies, Pod DNS configs, and actual query paths.

A **good control** must share the same path characteristics: same hostname, protocol, network policies, comparable node/zone, and close timing. Comparing a Pod bypassing via TCP DNS against one using UDP DNS as equivalent can mislead.

### 2.4. Ask "What changed?" without stopping there

Categories of changes:

~~~text
Workload:
  image digest / charts / manifests / env / probes / replica count

Cluster:
  node upgrade / CNI rollout / CoreDNS config / CSI / gateway

Security:
  NetworkPolicy / PSA / admission webhooks / RBAC / certificates

External:
  DB maintenance / registry throttling / cloud IAM / upstream DNS

Traffic:
  load spike / retries / client rollout / batch jobs
~~~

The most recent change **is not always the root cause**; equally, having no new application commit **does not rule out application failures** caused by expired certificates, runtime config drift, or dependency changes.

## 3. Diagnosing by Pod Lifecycle Stage

### 3.1. Branching diagram before diving into individual add-ons

~~~mermaid
flowchart TD
    A["Workload fails to create / traffic fails"] --> B{"Does Pod object exist?"}
    B -->|No| C["Admission, quota, RBAC, webhook, controller FailedCreate"]
    B -->|Yes| D{"Is Pod bound to a Node?"}
    D -->|No| E["FailedScheduling, requests, affinity, taints, PVC/topology"]
    D -->|Yes| F{"Were sandbox/image/volumes initialized?"}
    F -->|No| G["kubelet, runtime, CNI, registry, secrets, CSI"]
    F -->|Yes| H{"Is container running steadily?"}
    H -->|No| I["ExitCode, logs, config, liveness, app dependencies"]
    H -->|Yes| J{"Is Pod Ready and Service has endpoints?"}
    J -->|No| K["Readiness, selectors, ports, EndpointSlices"]
    J -->|Yes| L{"Do caller requests reach the app?"}
    L -->|No| M["DNS, CNI/service dataplane, NetworkPolicy, gateway"]
    L -->|Yes| N{"Does app reply properly and backend stay healthy?"}
    N -->|No| O["Application error, DB/queue/external dependency"]
    N -->|Yes| P["Check client-side, timing, and other telemetry"]
~~~

**This is a reasoning path, not a 1-to-1 mapping to root cause**: a CSI bug can cause mount failures, yet a PVC can also fail due to spec or RBAC; an app bug can block readiness, yet DNS errors can also make a readiness handler fail.

### 3.2. Baseline read-only commands in a namespace

Before any diagnosis:

~~~bash
kubectl config current-context
kubectl -n NAMESPACE_NAME get deployments,statefulsets,daemonsets,jobs
kubectl -n NAMESPACE_NAME get pods -o wide
kubectl -n NAMESPACE_NAME get services
kubectl -n NAMESPACE_NAME get events --sort-by=.metadata.creationTimestamp
~~~

Replace `NAMESPACE_NAME` with an actual namespace **you are authorized to read**. Certain resource kinds may be restricted by RBAC; inspect only resources you own rather than requesting cluster-admin just to list the whole environment. `Events` have TTLs/aggregation and do not guarantee complete history.

### 3.3. Stage 0 — Kubernetes API create/admission

First ask: **does the Pod object exist yet?**

~~~bash
kubectl -n NAMESPACE_NAME get pods
kubectl -n NAMESPACE_NAME describe deployment DEPLOYMENT_NAME
kubectl -n NAMESPACE_NAME get replicasets
kubectl -n NAMESPACE_NAME describe replicaset REPLICASET_NAME
kubectl -n NAMESPACE_NAME get events --sort-by=.metadata.creationTimestamp
~~~

If the controller shows `FailedCreate`, possible causes include:

- `exceeded quota` from ResourceQuota on CPU/memory/pods/objects.
- RBAC `Forbidden` or ServiceAccount lacking permission to create required resources.
- Validating webhook/policy engine rejecting the Pod due to Pod Security/organizational rules.
- Webhook timeout, certificate/Service endpoint failure; `failurePolicy` governs certain failure modes.
- Invalid API schema or request violating admission/defaulting constraints.
- API server/etcd error, timeout, or overload.

**Not every `Forbidden` is RBAC**; read the exact error message: it may come from admission policies, Pod Security Admission, or quotas. If the Pod does not exist yet, `kubectl describe pod POD_NAME` will not explain why creation failed.

### 3.4. Stage 1 — Scheduler and `Pending` before binding

Observe:

~~~bash
kubectl -n NAMESPACE_NAME describe pod POD_NAME
kubectl -n NAMESPACE_NAME get pod POD_NAME -o wide
kubectl -n NAMESPACE_NAME get pvc
kubectl -n NAMESPACE_NAME get events --sort-by=.metadata.creationTimestamp
~~~

In `describe`, check the `PodScheduled` condition, `Node`, and `Events`. If unbound:

| Message or Sign | Hypothesis | How to Verify |
| --- | --- | --- |
| `Insufficient cpu/memory` | Requests exceed allocatable/available node capacity | Sum requests, Pod spec, node capacity per permissions |
| `didn't match Pod's node affinity/selector` | Placement constraints too narrow or wrong labels | Pod nodeSelector/affinity, platform-confirmed node labels |
| `had untolerated taint` | Pod lacks toleration for protected pool | Taints and Pod tolerations |
| `volume node affinity conflict` | PV topology/zone incompatible with nodes | PVC/PV/StorageClass topology, nodes |
| `unbound immediate PersistentVolumeClaims` | PVC unbound and StorageClass/binding timing | PVC Events, StorageClass, CSI state |
| `Too many pods` | Node pod capacity limit reached | Pod allocatable/topology |
| Preemption not helpful | No eligible node found even considering preemption | Constraints, resource distribution, priority |

**FailedScheduling can combine multiple simultaneous reasons.** "0/n nodes are available" is the scheduler's filtering output—it does not prove the scheduler is broken. Adjusting requests/affinity/taints or adding capacity requires review; never edit node labels blindly.

### 3.5. Stage 2 — Node bound, container not yet running

When a Pod has `spec.nodeName` set yet stays `Pending/ContainerCreating`, focus on kubelet and dependencies:

| Sign | Possibly Workload | Possibly Infrastructure |
| --- | --- | --- |
| `ImagePullBackOff` / `ErrImagePull` | Wrong registry/image/tag/digest; invalid pull secret; imagePolicy | Registry/DNS/network outage, rate limits, node proxy config |
| `FailedMount` / `FailedAttachVolume` | Wrong PVC/volumeMount, missing Secret/ConfigMap, access mode conflict | CSI controller/node plugin, storage service/zone, attach quota |
| `FailedCreatePodSandBox` | Pod security/network spec invalid for runtime | CRI, CNI binary/config, IPAM exhaustion, node filesystem |
| `CreateContainerConfigError` | Missing Secret/ConfigMap key, bad `envFrom`, volume spec | API/add-on issues rarer; rely on Events |
| `CreateContainerError` | Entrypoint/container setup error, permissions | Runtime/`containerd`, seccomp/RuntimeClass misconfiguration |

**Status names alone are insufficient**: a single `ImagePullBackOff` may be an image typo, whereas dozens of images across teams suddenly failing to pull on the same node pool point toward registry/network/node issues. Check registry identity and timing before assigning blame.

### 3.6. Stage 3 — Container starts then restarts

~~~bash
kubectl -n NAMESPACE_NAME get pod POD_NAME -o yaml
kubectl -n NAMESPACE_NAME describe pod POD_NAME
kubectl -n NAMESPACE_NAME logs POD_NAME -c CONTAINER_NAME --tail=100
kubectl -n NAMESPACE_NAME logs POD_NAME -c CONTAINER_NAME --previous --tail=100
~~~

`--previous` reads logs from the terminated container instance **only if kubelet/runtime still retains the prior instance's logs**; availability is not guaranteed after repeated restarts/GC/node loss. Read only authorized logs, and **never copy credentials, tokens, or PII into tickets/chats**.

Distinguish:

- `OOMKilled` + memory usage/limit: possible memory leak, overly tight limit, or sidecar/traffic spike; node pressure can also factor in.
- Non-zero exit code + config stack trace: suspect app/image/env/permissions.
- Exit code 0 with `restartPolicy: Always`: process exited even though the workload expects a long-running service; inspect entrypoint and job logic rather than assuming kernel failure.
- `Liveness probe failed`: wrong probe path/port/thresholds, app deadlock, slow dependency, or node/network pressure.
- `Startup probe failed`: slow app startup, slow image init/migrations, or insufficient threshold.
- Container may self-exit on external DB timeouts even when app code works under normal conditions.

**CrashLoopBackOff** is the **backoff delay between restarts**, not a specific exception type. Inspect `lastState.terminated`, application logs, config diffs, dependency health, and timelines.

### 3.7. Stage 4 — Running yet not Ready

`Running` only means the Pod is running at some level; **it does not guarantee readiness to serve traffic**.

~~~bash
kubectl -n NAMESPACE_NAME get pod POD_NAME
kubectl -n NAMESPACE_NAME describe pod POD_NAME
kubectl -n NAMESPACE_NAME get deployment DEPLOYMENT_NAME
kubectl -n NAMESPACE_NAME get endpointslices \
  -l kubernetes.io/service-name=SERVICE_NAME
~~~

For an HTTP application:

~~~text
Container process running
    ↓ readiness endpoint returns 503
Pod Ready=False
    ↓
Service endpoint may be marked not ready
    ↓
Ingress has no healthy upstream
    ↓
Client sees HTTP 503
~~~

Yet probes can fail due to **wrong path/port** (workload error) or a **shared DB outage** (dependency error); inspect responses, traces, and dependency monitoring. Probes also affect rollouts, HPA, and availability; never remove readiness just to "turn EndpointSlices Ready" while the app is truly unready.

### 3.8. Stage 5 — Pod Ready, traffic fails

Inspect from inside out:

1. Is the process listening on the right port/address inside the container?
2. Does `Service.spec.selector` match the current Pod labels?
3. Do EndpointSlices hold valid endpoints/ports, and are `ready/serving/terminating` conditions interpreted properly?
4. Do Service port/targetPort, protocol, containerPort (metadata), and named port mappings align?
5. Does the caller resolve the Service FQDN with the right namespace/cluster domain?
6. Do NetworkPolicy, CNI routes, and service dataplane (`kube-proxy` or eBPF replacement) permit this traffic?
7. Do Ingress/Gateway routing/TLS/LB/external DNS route to the Service properly?
8. Are backend DBs/queues/external APIs returning errors?

A **Service with Ready EndpointSlices** proves part of discovery/health—**it does not prove the network dataplane passes traffic or the app replies correctly**.

### 3.9. Lookup table of "where errors might originate" by state

| Observation | Priority to Read | Do Not Conclude Early |
| --- | --- | --- |
| No new Pods | Controller Events, quota/admission errors | "Pods are Pending" |
| Pod Pending, no Node | Pod conditions/Events, PVC, node constraints | "Image is broken" |
| Pod has Node, ContainerCreating | kubelet-related Events, CSI/CNI/image pulls | "Scheduler is dead" |
| ImagePullBackOff | image ref/auth, registry + node network | "Registry is definitely down" |
| CrashLoopBackOff | previous logs, exit codes/probes/dependencies | "Definitely an app bug" |
| Running NotReady | readiness condition/probe/port/backend | "CNI is dead" |
| Ready yet Service times out | selector, EndpointSlices, DNS/network policy/dataplane | "Pod is healthy so app is right" |
| Only Ingress 503 | gateway upstream/cert/routing + Service endpoints | "HTTP 503 from app code" |
| PVC Pending | claim/spec/class/capacity/topology/CSI events | "Storage backend is gone" |
| `kubectl top` has no data | metrics-server, API aggregation, permissions | "App lost metrics so app is dead" |

## 4. Distinguishing Service, DNS, CNI, and Dataplane Errors

### 4.1. An internal request traverses multiple layers

For a request from a frontend Pod to `http://orders-api.orders.svc.cluster.local:8080`:

~~~text
App client / resolver
  → Pod DNS settings + CoreDNS/NodeLocal DNSCache
  → Resolved Service ClusterIP
  → Service routing (kube-proxy iptables/IPVS or CNI/eBPF implementation)
  → endpoint IP/port
  → CNI networking / NetworkPolicy
  → orders-api container listening and processing
  → DB/queue/external API (if required)
~~~

**The Service object is a control-plane abstraction**; it does not run a dedicated proxy Pod per Service. How traffic reaches endpoints depends on the active dataplane.

### 4.2. Check Service selector before blaming networking

~~~bash
kubectl -n NAMESPACE_NAME get service SERVICE_NAME -o yaml
kubectl -n NAMESPACE_NAME get pods --show-labels
kubectl -n NAMESPACE_NAME get endpointslices \
  -l kubernetes.io/service-name=SERVICE_NAME -o yaml
~~~

Inspect:

- Does `spec.selector` match current Pod labels?
- Does the Service use a selector, or manually managed EndpointSlices / external service?
- Do port/targetPort/named ports match the container process?
- Do EndpointSlice endpoints have valid `addresses`, `conditions`, and `ports`?
- Did a Deployment rollout change labels/ports while forgetting to update the Service?

Example:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: orders
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

If the Pod template changed to `app: orders-v2` or lacks a named container port `http`, the Service will not route properly. That is **workload/Service configuration**, with no need yet to suspect `kube-proxy`.

### 4.3. Non-empty EndpointSlice yet traffic still fails

Having endpoints does not guarantee:

- Caller DNS returns the right Service IP.
- CNI routes work across nodes.
- NetworkPolicy allows both directions/required paths.
- Service dataplane synced IPVS/iptables/eBPF maps properly.
- Container listens on the right IP/port.
- App handles requests successfully.

Test path pairs with controls:

~~~text
Caller A → Service DNS name: FAIL
Caller A → Service ClusterIP: OK
~~~

Suggests focusing on DNS/search domains or split-horizon DNS rather than CNI. Still confirm both tests use the **exact same port/protocol and endpoint path**.

~~~text
Caller A → Service ClusterIP: FAIL
Caller A → specific Pod IP: OK
~~~

Suggests Service dataplane/EndpointSlice/ClusterIP routing. However, calling a Pod IP directly bypasses some network policies, proxies, or load balancing, so it is **not a fully equivalent test**. Never use Pod IP bypasses as a production workaround.

~~~text
Caller A → Pod IP: FAIL
Caller B in same namespace/node → Pod IP: OK
~~~

Suggests source-specific NetworkPolicy/route/CNI/node issues; still verify app listeners, mTLS, and auth.

### 4.4. CoreDNS Pods Ready can still experience DNS failures

Ready CoreDNS Pods do not guarantee:

- Queries reach the `kube-dns` Service or NodeLocal DNSCache.
- Upstream DNS is healthy for external domains.
- CNI permits UDP/TCP 53 from affected Pods.
- Pod `dnsPolicy` or `dnsConfig` is valid.
- Query rates/latency stay within capacity.
- Stale/negative caching isn't affecting behavior.

If the app logs:

~~~text
lookup orders-api.orders.svc.cluster.local:
no such host
~~~

distinguish `NXDOMAIN` (wrong name/namespace) from `SERVFAIL` (recursive/backend error) or network timeout. Client library messages may obscure exact DNS response codes; rely on resolver telemetry/contextual DNS query output to be certain.

### 4.5. Signals of DNS failure origin

| Observation | Possibility | Additional Evidence |
| --- | --- | --- |
| Only one app uses wrong hostname | Wrong FQDN/search domain | App config/namespace, `dnsPolicy` |
| All Pods on one node fail DNS | NodeLocal DNSCache/node-specific CNI | Compare Pods on other nodes, DNS daemon health |
| Multiple namespaces fail internal queries | CoreDNS/service routing/cluster network | CoreDNS readiness/QPS/errors, Service endpoints |
| Only external domains fail | Upstream resolver/egress/firewall | Internal FQDN succeeds, external queries fail |
| DNS returns IP yet TCP times out | Connectivity/policy/app listener | Same-source TCP path to IP/port |
| DNS fails after NetworkPolicy edit | Missing egress DNS rule / different NodeLocal IP | Policy diff, CNI implementation |

**NetworkPolicy may not protect DNS the way you expect** if traffic passes through `hostNetwork`/NodeLocal cache or CNI-specific paths. Test in a real CNI cluster with platform owner participation.

### 4.6. CNI vs. Service dataplane

**CNI** sets up Pod networking: IP allocation/IPAM, network namespaces/veth/routing/policies depending on plugin. **Service dataplane** routes Service virtual IPs to endpoints. Some clusters use `kube-proxy`, while others use eBPF service replacements.

Distinguishing examples:

- `FailedCreatePodSandBox` with `failed to setup network for sandbox` points to CNI during Pod startup.
- Pods Running/Ready yet ClusterIP requests time out while Pod IPs are reachable points to Service dataplane/EndpointSlices or policy.
- Pod IP-to-Pod IP works same-node and fails cross-node points to node-to-node routing, encapsulation, MTU, or firewalls.
- Service traffic may fail only for a specific UDP/TCP family or IPv6/dual-stack due to specific settings.

**Do not conclude `kube-proxy` is broken in a cluster that does not even run `kube-proxy`.** Check platform architecture before assigning an owner.

### 4.7. NetworkPolicy is a competing explanation

Example: a new NetworkPolicy turns on default-deny egress in the caller namespace without permitting DNS/DB:

~~~yaml
# Analysis sample; DO NOT apply to an active namespace.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-egress
  namespace: checkout
spec:
  podSelector: {}
  policyTypes: ["Egress"]
~~~

Then:

~~~text
Pod checkout Running, Ready may stay True if probe is local
CoreDNS service healthy
orders-api healthy
Client checkout DNS/TCP times out
~~~

This is **NetworkPolicy configuration in the workload namespace**, not a CNI controller outage. Only if the intended policy is valid yet the CNI fails to enforce it should you investigate the CNI. Do not fix by deleting default-deny entirely; add targeted allow rules after review.

### 4.8. MTU, conntrack, SNAT, and egress creating partial failures

Subtle network infrastructure symptoms:

- Small requests succeed, large responses hang → MTU/path-MTU discovery, fragmentation, proxy/network paths.
- Many short-lived TCP connections → conntrack/NAT port exhaustion, drops.
- Only Internet egress fails while internal pod-to-pod succeeds → NAT gateway/cloud firewall/routes/upstream.
- Only one node pool fails → NICs, network agent DaemonSet, eBPF, firewall rules, or node OS config.
- Only HTTP/2/mTLS traffic fails → sidecar proxy/certs/ALPN/config, not all networking.

Diagnosing these usually requires node/CNI/cloud/network team metrics; **never run packet floods, tweak sysctls, or manually edit iptables/eBPF maps** in production to "test".

### 4.9. Safe commands for namespace owners

~~~bash
kubectl -n NAMESPACE_NAME get networkpolicies
kubectl -n NAMESPACE_NAME get services
kubectl -n NAMESPACE_NAME get endpointslices
kubectl -n NAMESPACE_NAME get pods -o wide
kubectl -n NAMESPACE_NAME get events --sort-by=.metadata.creationTimestamp
~~~

If you need to exec into a container to test DNS/TCP, ensure you **are authorized, use non-mutating commands, and understand app impact**; run experiments using **approved isolated lab Pods**. Do not spin up privileged ephemeral debug containers or port-forward to production databases just to troubleshoot.

## 5. Ingress/Gateway and Layers Outside the Cluster

### 5.1. HTTP 503 can originate from multiple places

~~~text
Client → external DNS/LB → Ingress/Gateway → Service → Pod → backend

503 can come from:
  - Gateway finding no healthy upstream
  - Gateway controller/data plane error
  - Service having no Ready EndpointSlices
  - Request reaching the app and app returning 503 itself
  - App returning 503 when database/external API is unavailable
~~~

Before editing config, identify **who generated the response** via request IDs, ingress/gateway logs, authorized headers/traces, and app logs. An HTTP status code **does not name the root cause**.

### 5.2. Distinguish route config from controller outage

~~~bash
kubectl -n NAMESPACE_NAME get ingress
kubectl -n NAMESPACE_NAME describe ingress INGRESS_NAME
kubectl -n NAMESPACE_NAME get services
kubectl -n NAMESPACE_NAME get endpointslices \
  -l kubernetes.io/service-name=SERVICE_NAME
~~~

If using Gateway API and CRDs are installed:

~~~bash
kubectl -n NAMESPACE_NAME get httproutes
kubectl -n NAMESPACE_NAME describe httproute ROUTE_NAME
~~~

Not every cluster has Gateway API installed. `kubectl get httproutes` reporting "the server doesn't have a resource type" may simply mean **CRDs are absent**, not a Gateway controller outage. When HTTPRoutes exist, check `parentRefs`, backends, and conditions like `Accepted` and `ResolvedRefs` per implementation/version.

### 5.3. One wrong route looks like a broken Ingress

Example:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: checkout
  namespace: checkout
spec:
  rules:
    - host: shop.example.invalid
      http:
        paths:
          - path: /api
            pathType: Prefix
            backend:
              service:
                name: checkout-api
                port:
                  number: 80
~~~

If the Service was renamed or changed port, only this route returns gateway 502/503/404 depending on the controller. If **all hosts/routes** on the same gateway fail while backend Pods are healthy, gateway/add-on/LB failure becomes more likely.

### 5.4. TLS errors and "app down" are separate issues

If clients report:

~~~text
x509: certificate has expired or is not yet valid
~~~

inspect the certificate on the **exact TLS connection**: edge LB, Ingress Gateway, service mesh mTLS, or backend, as well as clocks/client trust stores. Cert errors can stem from unsynced Secret rotation, `external-secrets`/`cert-manager` issues, or app certificate pinning. Never fix by disabling TLS verification in production apps.

### 5.5. External DNS and cloud load balancers

When Internet access fails while internal Service access works:

- Does the public DNS record point to the right LB/hostname?
- Are TLS certificate/SNI/host/path routing accurate?
- What about LB health checks, firewalls/security groups, listeners/proxy protocol?
- Did IP allowlists/WAF/rate limiting change?
- Are Ingress controller Pods/network/external IP provisioning healthy?
- Is a cloud provider quota/zone incident occurring?

Here **internal Service ClusterIP success does not prove the public entry path is healthy**. Conversely, public DNS failure does not mean app containers crashed.

### 5.6. Service mesh is another add-on path to isolate

In a mesh, traffic may pass through sidecar/ambient dataplanes:

~~~text
Client app → proxy/mTLS policy → Service/endpoint → proxy → server app
~~~

Failures can arise from:

- Proxy certificate/trust rotation.
- AuthorizationPolicy/service identity mismatch.
- Missing sidecar injection or version skew.
- Proxy outlier detection/circuit breaking/timeouts.
- Mesh control plane config distribution lag.

An app succeeding via `curl localhost` while failing across the mesh points to proxy/path issues. Never bypass sidecars or disable mTLS just to measure; use the deployed mesh's telemetry and runbooks.

### 5.7. Checking HTTP responses along the path

Against authorized health/status endpoints:

| Where Tested | If It Succeeds | If It Fails |
| --- | --- | --- |
| Inside Pod, to `localhost:port` | Process is listening and local route works | Process/port/handler |
| From caller Pod, to `Pod IP:port` | One Pod-to-Pod path is open | CNI, NetworkPolicy, listener, mTLS |
| From caller, to `Service ClusterIP:port` | Service routing and endpoint path work in test | Service/EndpointSlice/dataplane/policy |
| From caller, via Service FQDN | DNS and Service path work in test | Resolver/DNS/related path |
| External, via host/LB/Gateway | Public entry path works in test | DNS/TLS/LB/Gateway/WAF/upstream |

**This table does not prove 100% availability**: a single request misses intermittent errors, single-node bugs, IPv6 families, sticky sessions, or large-payload failures. Use authorized health checks, safe sampling, and telemetry to confirm error rates rather than generating synthetic load against production.

## 6. Storage/PVC/CSI: Distinguishing Wrong Specs, Topology, and Backend Failures

### 6.1. Volume dependency chain

~~~mermaid
flowchart LR
    CLAIM["PVC request"] --> CLASS["StorageClass / provisioner"]
    CLASS --> CSI["CSI controller"]
    CSI --> PV["PV provision / bind"]
    PV --> NODE["Scheduling + attach topology"]
    NODE --> PLUGIN["CSI node plugin / kubelet mount"]
    PLUGIN --> APP["Container filesystem"]
    APP --> DATA["Storage backend / disk/network"]
~~~

A Pod referencing a PVC does not guarantee storage works: it depends on **provisioning, binding, topology, attach/mount, filesystem permissions, and backend I/O**.

### 6.2. PVC Pending: claim or CSI?

~~~bash
kubectl -n NAMESPACE_NAME get pvc
kubectl -n NAMESPACE_NAME describe pvc PVC_NAME
kubectl -n NAMESPACE_NAME get events --sort-by=.metadata.creationTimestamp
kubectl get storageclasses
~~~

`kubectl get storageclasses` is a cluster-scoped read and may be denied by RBAC. If unauthorized, inspect `storageClassName` in the PVC and ask the platform owner to confirm.

| Sign | Check Workload | Check Infrastructure |
| --- | --- | --- |
| StorageClass name does not exist | `spec.storageClassName` typo/wrong default | StorageClass provisioning policy |
| `WaitForFirstConsumer` | Pod scheduling/affinity constraints | Zone/topology and CSI provisioning |
| `ProvisioningFailed` | Are PVC size/access mode/parameters supported? | CSI controller, cloud API quotas, backend availability |
| PV node affinity conflict | Pod selector/taints topology mismatch | PV zone/CSI driver topology |
| Bound yet Pod `FailedMount` | VolumeMount/Secret refs, permissions, mount path | CSI node plugin, kubelet, attach service |
| Volume mounts OK yet app I/O times out | Filesystem/application connection usage | Storage backend latency/IOPS/network |

**StorageClass `volumeBindingMode: WaitForFirstConsumer`** keeps PVCs unbound until an eligible consumer Pod exists; `Pending` alone in this case does not prove CSI is broken.

### 6.3. Shared evidence outweighs a single PVC

Example:

~~~text
PVC team-A in zone-a: FailedProvisioning
PVC team-B in zone-a: FailedProvisioning
PVC team-C in zone-b: Bound normally
Cloud storage service zone-a: increased API errors
~~~

The CSI/backend/zone-a hypothesis grows stronger, though you must still verify PVC specs and StorageClasses are truly comparable. If only one namespace fails with `Forbidden` on cloud credentials due to service account mapping, it may be **workload permissions or controller config** rather than a general storage outage.

### 6.4. Long-running Pod suddenly hits slow I/O

If the PVC is Bound and mounted yet DB query p99 latency spikes:

- Check read/write latency, queue depth, throttling, and IOPS on the backend.
- Check node disk pressure, log I/O, and network path to storage.
- Check database locks/slow queries and request traffic.
- Cross-check other tenants sharing the storage backend.
- Check concurrent snapshots, backups, or volume migrations.

Increasing `requests.storage` or `memory limit` **does not automatically increase IOPS**. Separate storage latency from SQL locks or app connection pools using appropriate telemetry.

### 6.5. Cleanup and data safety

**Never delete PVCs/PVs to try fixing `FailedMount` or `Pending`**: depending on `reclaimPolicy`, that can destroy the underlying volume and cause irreversible data loss. Never manually alter `volumeAttachment`/CSI CRDs without a runbook, change owner, and recovery plan. When supporting incidents, prioritize reading Events, CSI health metrics, and identifying the backend owner.

## 7. Node/Kubelet/Container Runtime: Infrastructure Errors Localized to a Node

### 7.1. Node Ready is only one signal

`Node.status.conditions` reports conditions such as `Ready`, `MemoryPressure`, `DiskPressure`, `PIDPressure`, `NetworkUnavailable` (cluster-dependent), and node info. A `Ready=True` Node **does not guarantee**:

- The registry can pull every image.
- Disk IOPS or network NICs meet p99 requirements.
- CSI mounts work for every StorageClass.
- CNI data paths to every zone/Pod IP are error-free.
- Kubelet isn't experiencing resource strain not yet reflected in conditions.

Conversely, a Node showing `Ready=Unknown` may mean kubelet stopped sending heartbeats due to network/API connectivity rather than the physical machine shutting down.

### 7.2. Cross-checking Pods by node

Read-only commands require node-scoped permissions granted by platform:

~~~bash
kubectl get nodes
kubectl describe node NODE_NAME
kubectl -n NAMESPACE_NAME get pods -o wide
~~~

If workload owners lack permission to view nodes, provide the affected Pods' **nodeName** and timestamps to platform. Never add `nodes/get` to your own Roles/ClusterRoles.

A diagnostic matrix:

| Pod | Node | Image pull | DNS | Mount | App Ready |
| --- | --- | --- | --- | --- | --- |
| orders-a | worker-1 | OK | FAIL | OK | No |
| payments-b | worker-1 | OK | FAIL | OK | No |
| orders-c | worker-2 | OK | OK | OK | Yes |
| payments-d | worker-2 | OK | OK | OK | Yes |

When two teams on `worker-1` both fail DNS, investigating node-local DNS/CNI/node networking is better supported than debugging two applications independently. **Still verify** that policies and query paths across the Pods are equivalent.

### 7.3. `ContainerCreating` is not necessarily the container runtime

Kubelet is preparing:

- Pod sandbox/netns and CNI IP allocation.
- Image pull and layer unpacking.
- ConfigMap/Secret volume projection and volume attach/mount.
- Container creation per security context/RuntimeClass.

`ContainerCreating` is only a high-level summary; **Events reveal the exact stage**. Do not restart `containerd` when Events say "Secret X not found"; do not change the deployment image when Events say CNI IPAM is exhausted.

### 7.4. `FailedCreatePodSandBox` and node networking

Example Event:

~~~text
FailedCreatePodSandBox
  failed to setup network for sandbox
  plugin type=... failed ...
~~~

Possibilities:

- CNI binary/config/plugin error or missing permissions/compatibility.
- IPAM pool exhausted; subnet/node Pod CIDR out of IPs.
- Abnormal node network interface/MTU/routes.
- Runtime/kubelet unable to invoke CNI.
- Incompatible Pod sandbox/RuntimeClass config.

Never infer "cluster-wide CNI failure" from one node. Check the **failure rate of newly created Pods** per node/zone and CNI DaemonSet health; older running Pods may not have triggered sandbox creation yet.

### 7.5. Disk pressure and image garbage collection

A full node filesystem can cause:

- Evicted Pods.
- Kubelet/container runtime unable to write logs or writable layers.
- Slow or failing image pulls/unpacks.
- Stalled log agent queues and CSI mount operations.

Yet `DiskPressure=True` does not name which Pod consumed the disk. Inspect node filesystem telemetry, local ephemeral usage, log churn, and volume layout. Never manually delete `/var/lib/containerd`, kubelet directories, or container logs without a runbook: doing so can corrupt runtime state and destroy evidence.

### 7.6. OOMKilled vs. node memory pressure

| Sign | Possible Cause | What to Inspect |
| --- | --- | --- |
| Container `OOMKilled` | Memory limit too low, leak, spikes | Last state, memory usage/working set, app heap |
| Multiple Pods `Evicted` on memory pressure | Node overcommit, system daemons, kubelet eviction | Node conditions, allocatable/requests, eviction Events |
| App latency spikes without OOM | CPU throttling, GC, DB latency, I/O | App CPU/GC/traces, dependencies |
| Container startup fails on one node | Runtime/kernel/security profile | Platform node runtime logs, RuntimeClass, seccomp |

Failures can **interact**: an unreasonable Pod memory limit is a workload configuration bug, whereas node memory pressure caused by a logging DaemonSet leaking RAM is shared infrastructure. Both require the right owner.

### 7.7. Many healthy Pods on a node do not rule out a node bug

A node can fail selectively on:

- Network path to a storage zone.
- An IPv6 stack.
- A GPU driver device plugin.
- DNS forwarding for one upstream.
- One mountpoint/volume.
- An image architecture mismatch (e.g., ARM vs. AMD64).

Therefore, when comparing Pods on the same node, verify **same-type dependency paths**, not just Ready status.

## 8. Admission Webhooks, Quotas, RBAC, Control Plane, and Autoscalers

### 8.1. The API server can be healthy while an admission webhook fails

For example, Kubernetes API `get pods` works, yet `create Pod` fails with:

~~~text
failed calling webhook "validation.example.invalid":
  context deadline exceeded
~~~

Here:

- The API server still receives and answers read requests.
- A validating/mutating webhook matching Pod creation is timing out.
- Deployments/Jobs needing new Pods hit `FailedCreate`.
- Existing Running Pods may keep serving traffic.

This is an **admission-path failure on workload creation**, not a full API server outage or dead app containers.

### 8.2. Policy denial vs. unreachable webhook

| Type | Example | Likelihood |
| --- | --- | --- |
| Explicit validation denial with clear reason | `violates PodSecurity restricted` | Pod spec violates policy; fix spec or seek scoped exception |
| Explicit webhook rejection | `denied by policy X` | Policy engine is enforcing; scope/rule may be too strict |
| Webhook timeout/TLS error | `failed calling webhook` | Webhook Service/cert/network/HA, admission config |
| API `Forbidden` | `User ... cannot create ...` | RBAC, ServiceAccount, or impersonation |
| Quota denial | `exceeded quota` | Namespace ResourceQuota hard limit reached |
| HTTP 429 / API throttling | `Too Many Requests` | API load/APF/client rate limiting, not necessarily RBAC |

A validating webhook's `failurePolicy` determines whether unreachable webhooks pass or reject requests. Never flip `failurePolicy: Ignore` just to make a release pass; doing so bypasses security controls.

### 8.3. Missing Pods making an app "lose endpoints"

Example:

~~~text
Deployment spec.replicas=6
Current Ready Pods=2
ReplicaSet new Pod attempts denied by policy
No new Pods persisted
Service EndpointSlice has 2 Ready endpoints
HPA desired=6 yet capacity does not grow
~~~

Root cause may be a **new image/Pod spec violating policy** or an unavailable admission engine. Read the messages; raising `maxReplicas` or scaling node pools will not overcome Pod creation denials.

### 8.4. RBAC when an application controller creates child resources

An Operator custom resource creating Deployments/Secrets/PVCs may fail because its ServiceAccount lacks permissions. The Operator Pod stays `Ready=True`, while reconciliation logs show:

~~~text
forbidden: serviceaccount X cannot create persistentvolumeclaims
~~~

This is **workload/controller authorization/configuration**, not proof that CSI is broken. Inspect role/verb/resource/namespace for the object creator carefully. Never bind `cluster-admin` for quick troubleshooting; grant exact permissions via review.

### 8.5. `unknown` HPA, broken `metrics-server`, and app traffic

HPA uses different metrics APIs by metric type: resource metrics usually come from `metrics-server`, while custom/external metrics use dedicated adapters. If `kubectl top pods` fails:

- `metrics-server`, API aggregation, or permissions may have an issue.
- Resource-metric HPAs may fail to compute desired replicas, depending on config/other metrics.
- **The application may still serve requests normally** if Pods/Services/backends are healthy.
- Do not conclude `metrics-server` is broken just because CPU HPA isn't scaling: `metrics-server` may be fine while Pods lack CPU requests, metrics are missing for some Pods, or scale policies/limits constrain scaling.

~~~bash
kubectl -n NAMESPACE_NAME get hpa
kubectl -n NAMESPACE_NAME describe hpa HPA_NAME
kubectl -n NAMESPACE_NAME get deployment DEPLOYMENT_NAME
kubectl -n NAMESPACE_NAME get pods -o wide
kubectl -n NAMESPACE_NAME top pods
~~~

`kubectl top` depends on environment and RBAC. Never substitute a `top` command for real service SLO monitoring.

### 8.6. Node autoscalers do not cure every Pending Pod

If Pods stay Pending:

- Insufficient capacity/matching instance type and autoscaler can grow the pool → check autoscaler events/budgets/quotas.
- Overly narrow Pod affinity, missing toleration, or PV topology conflict → adding the wrong node types **will not solve it**.
- Admission/quota rejection → no Pod exists for the autoscaler to treat as Pending.
- Post-bind registry/CSI startup failures → adding nodes may multiply failures.
- Cluster autoscaler max node limits / cloud quotas → Pending persists despite valid scheduling constraints.

**Never set nodepool max limits to infinite**; apply capacity planning, cost guardrails, and inspect exact `FailedScheduling` reasons.

### 8.7. Control plane outages have selective impact

When API server/etcd/scheduler/controllers experience an outage:

- Existing Pods can continue running and serving traffic over the dataplane if dependencies stay healthy.
- `kubectl` and controllers cannot update desired state; rollouts/scaling/scheduling stall.
- Node leases/heartbeats may drop, triggering condition changes after timeouts.
- Add-ons relying on API watches may lag in updating endpoints/policies.

Being unable to run `kubectl get pods` **does not mean every container stopped**. Maintain service-level blackbox probes, gateway/backend telemetry, and independent metrics to separate API control plane issues from data plane health.

### 8.8. API Priority and Fairness (APF), audits, and noisy controllers

A custom controller polling `LIST` across all Pods continuously can overload the API server; `429` rates climb and GitOps/other controllers reconcile slowly. Platform can use **API Priority and Fairness** and client backoff to limit blast radius, yet:

- APF does not grant CPU/DB quota to application workloads.
- Editing `FlowSchema`/`PriorityLevelConfiguration` has cluster-wide impact.
- Not every `429` comes from APF; it can come from upstream gateways or client throttling.
- Classify requests by actor/user-agent, verb/resource, and latency/queues.

Workload owners can **fix polling, add retry/backoff, and use informers/caches** without touching the control plane. Platform owners adjust API fairness/etcd/capacity through formal change control.

## 9. Registry, Secrets, Cloud IAM, and Backends: "Underlying Infrastructure" Extends Beyond Kubernetes

### 9.1. Image pull errors span four layers

~~~text
Pod image reference
   → ServiceAccount/imagePullSecrets
   → Node DNS/egress/proxy
   → Container registry auth/rate/capacity
   → Local CRI pull / layer unpack
~~~

| Evidence | Possibilities to Evaluate |
| --- | --- |
| `manifest unknown` / image/tag not found | Wrong tag/digest, image never pushed, wrong repo path |
| `401 Unauthorized` / `pull access denied` | Registry credentials/auth, mismatched `imagePullSecret` |
| `429 Too Many Requests` | Registry rate limits, shared pull account / pull storm |
| DNS timeout to registry | Node resolver/egress/proxy, external DNS |
| `i/o timeout` in one nodepool | Node networking/NAT/firewalls/path to registry |
| `no space left on device` | Node filesystem/container runtime disk pressure |
| `exec format error` after pull/start | Image architecture/entrypoint mismatch, not necessarily registry |

Compare the same image digest across **different nodes** and other images on the **same node**, while avoiding launching hundreds of Pods just to test the registry. Never put personal credentials into production `imagePullSecrets` or print secrets in logs/tickets.

### 9.2. Missing Secret/ConfigMap does not mean the API server is broken

Example `CreateContainerConfigError`:

~~~text
Error: couldn't find key DB_HOST in Secret checkout-db-config
~~~

Possible causes:

- Secret exists yet lacks the key, or has wrong name/namespace.
- ConfigMap/Secret was deleted or replaced during rollout.
- External Secrets controller failed to reconcile or the cloud secret backend is unavailable.
- ServiceAccount/cloud IAM lacks permission to read/generate secrets in the connector.
- Wrong app env/volume mount config.

Verify **names, existence, conditions/events, and owner references** without printing plaintext values:

~~~bash
kubectl -n NAMESPACE_NAME get configmaps
kubectl -n NAMESPACE_NAME get secrets
kubectl -n NAMESPACE_NAME describe pod POD_NAME
kubectl -n NAMESPACE_NAME get events --sort-by=.metadata.creationTimestamp
~~~

`kubectl get secrets` requires permission and still exposes potentially sensitive **metadata/names**; use only when authorized. **Never run `kubectl get secret -o yaml` or base64-decode secrets** casually while debugging, as that leaks credentials. Have the owner verify keys/values through secure channels.

### 9.3. Cloud IAM and Workload Identity

App runs inside a Pod while calling cloud object storage or databases:

~~~text
Pod ServiceAccount → workload identity federation → cloud role
                                 ↓
                    S3/GCS/Azure Storage API
~~~

HTTP 403 from a cloud API can result from:

- Wrong IAM role trust/binding.
- Wrong ServiceAccount annotation/audience/token projection.
- Blocking cloud resource policy/bucket ACL.
- Expired credentials or broken rotation.
- Cloud service quota/throttling (some providers use 429/503).

**Kubernetes RBAC granting `get pods` does not grant permission to read cloud object storage.** The two authorization layers are independent; never try to fix a cloud 403 by creating a `cluster-admin` `ClusterRoleBinding`.

### 9.4. DB/queue/backend failures surfacing in probes

A readiness endpoint directly queries the DB and returns 503 when the DB slows down:

~~~text
DB latency rises during maintenance
  ↓
All Pods turn readiness=false
  ↓
Service has no remaining healthy endpoints
  ↓
Gateway returns 503
~~~

In this situation:

- DB latency is the shared external dependency.
- Readiness design decides whether the app pulls itself out of traffic.
- Liveness, if also tied to the DB, can restart every Pod and amplify the outage.
- Autoscaling the frontend creates zero extra DB capacity.

Good practice separates **liveness (process isn't deadlocked)**, **readiness (should it receive traffic)**, and **startup**. There is no single formula: whether readiness should depend on the DB depends on whether the app supports degraded mode; liveness generally should not turn transient external outages into restart storms.

### 9.5. Proving backend errors with meaningful telemetry

| Workload Symptom | Shared Backend Evidence | Distinction |
| --- | --- | --- |
| App HTTP 500/503 with SQL timeouts | DB connection waits/latency/locks rise across multiple clients | Backend bottleneck or pool design |
| Rising consumer lag | Broker disk/network/quota errors | Dependent queue service |
| Upload returns 403 | Cloud IAM/bucket policy | Authorization/config, not default CNI |
| Upload returns 429/503 | Cloud service rate/availability | Throttling/capacity, retry budget |
| Mass `ImagePullBackOff` | Registry auth/throttling/network | Image delivery infrastructure |
| Webhook TLS x509 error | Certificate/CA/service chain | Admission add-on or trust config |

**Never query live business data or write test objects to production backends** just to prove they are failing. Use approved health endpoints, backend metrics, and authorized logs/traces.

### 9.6. An application change can break shared infrastructure

Not every add-on incident is solely "platform's fault". For instance, an app release adds tight `LIST` API polling, backing up API server/APF queues; or adds a high-cardinality `request_id` metric label, OOM-killing Prometheus. The load generator may be a workload, while the **victims** are shared infrastructure and multiple teams.

Separate:

1. **Trigger** (workload change/traffic).
2. **Saturated component** (API/observability/DB/network).
3. **Short-term load shedding**.
4. **Long-term boundaries/quotas** to shrink blast radius.

That is why RCA requires multiple owners collaborating rather than arguing "app vs. infra" based merely on where errors surface.

## 10. Observability and Evidence: Which Data Is Enough to Assign Ownership?

### 10.1. Golden signals across two layers

For workloads:

- **Latency:** end-to-end p50/p95/p99, per-dependency latency.
- **Traffic:** request rate, queue depth, throughput.
- **Errors:** contextual HTTP 5xx/4xx, exception counts, retry failures.
- **Saturation:** CPU throttling, memory, worker threads, DB pool wait.

For platform:

- **API:** request latency/429, scheduler queues, admission webhook errors.
- **Nodes:** conditions, kubelet/runtime health, NIC/disk pressure.
- **Networking:** CoreDNS QPS/servfail, CNI drops/flows, Service dataplane health, gateway upstream errors.
- **Storage:** CSI provision/attach/mount latency, PVC/backend IOPS/queues.
- **Add-ons:** controller reconciliation success/lag, Deployment/DaemonSet Available/Desired, certificate expiry.

**No single dashboard fits every cluster.** Metric sources and exporter names vary across CNI/CSI/Gateway/Prometheus distributions; verify available data before citing specific metric names.

### 10.2. Kubernetes Events are helpful yet limited

Events answer questions like:

~~~text
FailedScheduling: node affinity conflict
FailedMount: attach/mount failed
BackOff: restarting failed container
FailedCreate: admission denied
~~~

However:

- They have short TTLs and aggregate repeated occurrences.
- Event timestamps do not always provide millisecond ordering to prove causality.
- They can be missing when the API server/add-on is down.
- They do not carry full app stack traces or cloud backend errors.

**Never treat "no Events" as proof of no incident.** Combine status, controllers, logs/traces/metrics.

### 10.3. Application logs are evidence, yet require context

Log line:

~~~text
database connection refused
~~~

could mean:

- DB process is down.
- Wrong host/port in ConfigMap.
- NetworkPolicy egress deny.
- Proxy/sidecar mTLS failure.
- Connection pool exhausted.
- Node NAT/conntrack issue.
- DB credentials/permissions (usually a distinct auth error, though client wrappers can mask it).

Correlate status codes, errno, hostnames, network paths, timestamps, and DB-side logs/metrics. Do not declare "DB is down" from one application log line.

### 10.4. Tracing helps identify the slow hop

Example trace:

~~~text
client (total 2.1s)
  gateway (12ms)
    checkout-api (2.0s)
      authorize-card (18ms)
      inventory-db (1.9s)
~~~

The DB query/connection wait hypothesis is stronger than gateway routing. Yet traces can be sampled and drop spans; **never rely on a single trace as proof of system-wide error rates**. Pair with SLO metrics/error rates and backend latency distributions.

### 10.5. RCA timeline

| Time (sample UTC) | Event | Source | Confidence |
| --- | --- | --- | --- |
| 07:00 | Checkout v2 release started | GitOps/deploy history | High if GitOps reconciled |
| 07:02 | Readiness failures started | Pod Events/probe metrics | High for symptom |
| 07:03 | EndpointSlice Ready dropped | Kubernetes API observation | High for observation time |
| 07:04 | Gateway 503 spiked | Ingress telemetry | High for downstream |
| 07:06 | DB connection errors rose | App logs | Medium for root cause |
| 07:08 | DB backend metrics normal | Backend monitoring | Valuable counterevidence, coverage-dependent |

This sequence suggests a release config/probe error, yet you still compare old/new Pods, Service routes, and DB connection strings. **Coinciding timestamps alone do not prove causal links**; node/app clocks can drift too, so verify NTP/time zones.

### 10.6. Standard evidence matrix when escalating tickets

A useful incident ticket:

~~~text
Impact:
  checkout p99 > SLO for 12 minutes
  40% requests returning 503 via gateway A

Scope:
  namespace=checkout
  affected pods=new ReplicaSet only
  old pods Healthy
  nodes/zones=mixed

Evidence:
  Deployment rollout started 07:00 UTC
  New Pod readiness: HTTP 404 on /ready
  Old Pod readiness: HTTP 200 on /health/ready
  Service selector matches both revisions
  Gateway 503 correlates with Ready endpoints drop

Hypothesis:
  Helm chart changed readinessProbe.path while app route stayed unchanged

Next safe step:
  roll back reviewed template/path in Git and canary
Owner:
  app team + release operator
~~~

This structure creates far less friction than "Kubernetes is broken". Never include raw Secrets, cookies, access tokens, or PII request payloads in tickets.

### 10.7. Read permissions and evidence sources differ by role

- Application owners typically view namespace Pods/Deployments/Services/PVCs/Events.
- Platform SREs view node health and CNI/CSI/CoreDNS/Ingress add-ons.
- Security teams view API audit/admission policies and sensitive logs.
- Cloud/DB owners view provider quotas, LBs, disks, and database performance.

When lacking access, **explicitly document the data gap** and ask the owner for the specific evidence. Never escalate privileges or open cross-tenant dashboards just to troubleshoot faster.

## 11. 10-Step Runbook: From Symptom to Verifiable Action

### 11.1. Step 1 — Confirm environment and blast radius

~~~bash
kubectl config current-context
kubectl -n NAMESPACE_NAME get deployments
kubectl -n NAMESPACE_NAME get pods -o wide
~~~

Record:

~~~text
Incident ID/time (UTC):
Cluster/context/environment:
Namespace/service/workload:
User impact, SLO/error budget:
Start time, affected region/zone:
Known healthy comparison:
Known recent changes:
Current owner/on-call:
~~~

Never treat a familiar context name as proof enough; environments often carry similar names. **Strictly never apply/patch/delete before verifying cluster/context/namespace and approval**.

### 11.2. Step 2 — Distinguish "resource not created" from "resource unhealthy"

~~~bash
kubectl -n NAMESPACE_NAME get deployment DEPLOYMENT_NAME -o wide
kubectl -n NAMESPACE_NAME describe deployment DEPLOYMENT_NAME
kubectl -n NAMESPACE_NAME get replicasets
kubectl -n NAMESPACE_NAME get pods -o wide
kubectl -n NAMESPACE_NAME get events --sort-by=.metadata.creationTimestamp
~~~

If **no new Pod exists**, inspect ReplicaSet/Job controller `FailedCreate`. If **the Pod exists**, inspect conditions, `Node`, and container states to pick the right branch. Do not ask for logs of a Pod that does not exist.

### 11.3. Step 3 — Classify Pod phase/state via Events

~~~text
No Pod       → admission/quota/RBAC/controller
Pending      → PodScheduled, node constraints, PVC binding
Creating     → kubelet, CRI, CNI, image pull, CSI mount
CrashLoop    → last termination, previous logs, probes, dependencies
Running      → readiness, service discovery, network, app responses
Succeeded    → Expected Job completion? controller/cron schedule?
Failed       → Pod/container exit, eviction, node loss, job semantics
~~~

`STATUS` in `kubectl get pods` is a summary display column, not equivalent to `Pod.status.phase`; for example, `CrashLoopBackOff` is a container waiting reason, not a Pod phase. Read `describe`/YAML to avoid misinterpretation.

### 11.4. Step 4 — Check rollout and good vs. bad revisions

~~~bash
kubectl -n NAMESPACE_NAME rollout status deployment/DEPLOYMENT_NAME
kubectl -n NAMESPACE_NAME rollout history deployment/DEPLOYMENT_NAME
kubectl -n NAMESPACE_NAME get replicasets -o wide
kubectl -n NAMESPACE_NAME get pods --show-labels
~~~

`rollout status` is read-only yet can **block for a long time** without a timeout; use `kubectl rollout status deployment/DEPLOYMENT_NAME --timeout=10s` in quick checks where needed. `rollout history` may lack change-cause annotations if charts/GitOps omit them; compare actual Pod templates/image digests, probes, env refs, SAs, and resource requests.

If only new-revision Pods fail, investigate rollout config/code/dependency compatibility first. If old-revision Pods also fail at the same time, shared infrastructure/backend is more likely. **Do not assume every failure after a deploy was caused by the deploy.**

### 11.5. Step 5 — Service/EndpointSlice/Readiness

~~~bash
kubectl -n NAMESPACE_NAME get service SERVICE_NAME -o yaml
kubectl -n NAMESPACE_NAME get endpointslices \
  -l kubernetes.io/service-name=SERVICE_NAME -o yaml
kubectl -n NAMESPACE_NAME get pods -o wide
kubectl -n NAMESPACE_NAME describe pod POD_NAME
~~~

If the Service has no Ready endpoints:

- Do Pod labels match the Service selector?
- Is Pod `Ready=False` due to probe path/port or dependency?
- Is Pod creation still blocked by quota/admission?
- Is the EndpointSlice controller/add-on syncing?
- Does the Service use a selector, manual EndpointSlice, or `ExternalName`?

If endpoints are Ready yet callers time out: move to DNS/network/dataplane/gateway instead of editing the Service selector.

### 11.6. Step 6 — DNS and networking with controls

Read-only users can inspect:

~~~bash
kubectl -n NAMESPACE_NAME get networkpolicies
kubectl -n NAMESPACE_NAME get pods -o wide
kubectl -n NAMESPACE_NAME get services,endpointslices
~~~

If live DNS/HTTP/TCP tests are needed, use an **approved probe/test workload** already present in the sandbox rather than running privileged `kubectl debug node`. Compare results:

| Comparison | Suggested Meaning |
| --- | --- |
| Same host, same route, old vs. new Pod | App/config change |
| Same image/service, node A vs. B | Node/CNI/zone difference |
| Internal FQDN vs. external FQDN | CoreDNS internal vs. upstream/egress |
| Service IP vs. Pod IP | Service dataplane/selector vs. Pod direct path |
| In-cluster vs. public LB | Gateway/LB/external DNS |
| Namespace A vs. B, same destination | NetworkPolicy/identity/scope |

Tests differing in port, protocol, source identity, or TLS/SNI must not be treated as identical.

### 11.7. Step 7 — Volume and storage dependencies

~~~bash
kubectl -n NAMESPACE_NAME get pvc
kubectl -n NAMESPACE_NAME describe pvc PVC_NAME
kubectl -n NAMESPACE_NAME describe pod POD_NAME
kubectl -n NAMESPACE_NAME get events --sort-by=.metadata.creationTimestamp
~~~

Distinguish unbound PVC, attach/mount, filesystem permissions, CSI/backend capacity, and **post-mount I/O**. Never delete PVCs/PVs, force-detach, or swap StorageClasses to test without a data recovery plan.

### 11.8. Step 8 — Node/add-ons/underlying services

When evidence points to node/CNI/CSI/CoreDNS/metrics-server/gateway:

1. Escalate evidence to the authorized platform owner.
2. Check add-on Deployment/DaemonSet Available counts and Events.
3. Inspect health, recent changes, versions, and zone/pool distribution.
4. Check API/control plane, network, storage, and registry/cloud telemetry if needed.
5. Compare against equivalent components **without node/add-on changes**.
6. Check for isolated external provider or cloud IAM incidents.

Users with only a namespace Role **should not attempt to list cluster-wide Secrets, audit logs, node CNI settings, or Admission webhooks**. Not knowing the add-on namespace is also no excuse to scan every namespace broadly.

### 11.9. Step 9 — Select the minimal remediation

| Evidence-Backed Root Cause | Mitigation to Consider | Constraints |
| --- | --- | --- |
| Wrong probe path in release | Fix Pod template / roll back revision | GitOps + app owner approval, test readiness |
| Quota too small for rollout surge | Adjust surge/capacity/quota | Platform capacity, SLOs, never strip quotas blindly |
| Missing Secret key | Restore key/config from valid source | Credential security, never print Secrets |
| NetworkPolicy missing DNS allow | Add narrow allow rule | Security review, CNI tests |
| CoreDNS/node-local outage | Platform restores add-on/routes | Cluster-level change + rollback plan |
| CSI backend unavailable | Storage owner recovers/migrates per plan | Never delete volumes; data integrity/backups |
| DB pool exhausted | App caps concurrency/pool, DB capacity | Do not scale frontend blindly |
| Registry throttling | Rollout waves/approved cache/mirror | Supply-chain/image digest controls |
| Webhook timeout | Platform HA/cert/network fix | Never blindly fail-open security |
| Node network/firewall issue | Platform node remediation | Never manually edit iptables/CNI configs |

**Never use "restart everything" as standard troubleshooting**: restarts destroy evidence, trigger thundering herds/image pulls, and take down healthy Pods.

### 11.10. Step 10 — Verify recovery in both directions

Do not stop at `Pod Running`:

- Workload desired/ready/available replicas converge.
- New API creation/scheduling and Pod replacements succeed.
- Service endpoints are accurate and requests succeed over the **real client path**.
- Gateway HTTP errors/latency/SLOs recover, not just health checks.
- Backend DB/storage/network/registry remain healthy.
- Add-on metrics/Events show no errors; errors are not hidden by restart loops.
- Other namespaces suffer no regressions.
- Config is reconciled via GitOps with no manual drift/patches remaining.
- Rollback conditions, postmortem, and ownership are clearly documented.

**A mitigation only counts when both the cause and user impact drop**, not simply when a command returns exit code 0.

## 12. Offline Analysis Lab: Finding Real Faults Across Five Evidence Bundles

### 12.1. Safe scope

This lab uses **simulated figures below**. No live cluster, resource creation, or production backend calls are required. If given a dedicated sandbox, use **read-only** inspection commands from earlier sections. Never intentionally cause DNS outages, CrashLoopBackOffs, detach PVCs, scale CoreDNS to 0, block CNIs, or alter webhooks.

For each case, provide:

1. **Symptom**.
2. **Evidence**.
3. **Strongest hypothesis**.
4. **One counterevidence check to look for**.
5. **Lowest-risk next step**.
6. **Owner/escalation branch**.

### 12.2. Evidence Bundle A — Pod creation rejected

~~~text
Deployment orders-api spec.replicas=5
Ready Pods=2
ReplicaSet events:
  FailedCreate: exceeded quota: orders-budget
  requested: pods=1, used: pods=20, limited: pods=20
kubectl get pods shows only 20 active Pods
Node resources still available
~~~

**Suggested conclusion:** the blocker is **ResourceQuota admission**, not scheduler node shortage or CNI. Inspect HPA/rollout `maxSurge`, terminal Pods, and hard quotas; propose capacity/budget updates if approved. **Never delete quotas** to test. Counterevidence: if Events show `FailedScheduling` on existing Pods, a separate scheduler constraint also exists.

### 12.3. Evidence Bundle B — DNS fails on only one node

~~~text
Same FQDN: payments.payments.svc.cluster.local
Pods on worker-17:
  A lookup timeout
  B lookup timeout
Pods on worker-23:
  C lookup success
  D lookup success
CoreDNS deployment Ready 3/3
Recent NodeLocal DNSCache DaemonSet rollout on worker-17
~~~

**Suggested conclusion:** strong basis to prioritize **node-local DNS/CNI/node path or add-on rollout** on `worker-17`. Ready CoreDNS does not guarantee the DNS path to `worker-17`. Counterevidence: if A/B carry distinct egress NetworkPolicies absent from C/D, evaluate policies too. Have platform inspect cache DaemonSet/network metrics instead of editing CoreDNS globally.

### 12.4. Evidence Bundle C — Wrong probe after release

~~~text
Image checkout:v2 on 3 new Pods
All containers Running
Readiness probe GET :8080/ready returns 404
Old checkout:v1 uses GET :8080/health/ready → 200
EndpointSlice Ready count drops from 3 to 1
Gateway 503 rises right during rolling update
~~~

**Suggested conclusion:** the new Pod template changed **probe path** while the app lacks that endpoint. This is a rollout/workload config error, with no evidence blaming CNI/Gateway. Counterevidence: if both old and new readiness probes fail together, suspect a shared dependency. Fix the probe or roll back to an approved revision, then test response/Ready/traffic.

### 12.5. Evidence Bundle D — CSI fails provisioning in one zone

~~~text
PVC team-a/db-data:
  Pending, ProvisioningFailed, StorageClass=fast
PVC team-b/cache-data:
  Pending, ProvisioningFailed, StorageClass=fast
Both in zone-b topology
PVC team-c/tmp-data:
  Bound, StorageClass=standard, zone-a
CSI controller logs: cloud create-volume API 503 for zone-b
~~~

**Suggested conclusion:** strong basis to suspect **cloud volume service/CSI provisioning in `zone-b`**; do not claim all StorageClasses/zones are broken. Counterevidence: if another `fast` PVC in `zone-b` provisions immediately, inspect specific PVC specs/policies. Storage owner investigates the CSI/cloud error; never delete PVCs holding data.

### 12.6. Evidence Bundle E — App failing on database, not Service

~~~text
orders-api Pod Ready True, endpoints match
In-cluster HTTP to orders-api succeeds for /health
POST /orders returns 503 from app with request_id
Trace: database.acquire_connection waits 2.5s
DB backend reports max_connections reached
Other DB consumers have latency too
~~~

**Suggested conclusion:** **DB capacity/connection pool** is saturated, potentially amplified by app retries/connection counts. The 503 comes from the app itself rather than the gateway lacking upstreams. Counterevidence: if the DB backend is healthy and errors stem from a wrong DB host only in the new revision, prioritize workload config. Verify DB budget and curb concurrency/retry storms with the owner.

### 12.7. Lab analysis grading rubric

| Case | Suspected Layer | Why Not Another Branch? | Remaining Missing Evidence |
| --- | --- | --- | --- |
| A | Quota/admission | New Pods never persisted; nodes have capacity | Quota usage, rollout surge |
| B | NodeLocal DNS/node-specific CNI | Same FQDN succeeds on another node | Policies, cache health, DNS path |
| C | App probe/template | Only new revision gets readiness 404 | Git diff, app endpoint routes |
| D | CSI/cloud storage zone | Two tenants in same class/zone fail | CSI/cloud status, topology |
| E | DB backend/pool | App reachable, trace shows DB wait | DB metrics, app pool config |

Without live data, state **"the hypothesis best supported by the given facts"** rather than "100% certain".

## 13. Cross-Layer Case Study: Simultaneous App Rollout and CNI Upgrade

### 13.1. Context and symptoms

A multi-tenant cluster runs three services:

~~~text
namespace checkout:
  checkout-api Deployment, 5 replicas
namespace inventory:
  inventory-api Deployment, 3 replicas
namespace billing:
  billing-api Deployment, 3 replicas

Shared platform:
  CNI with eBPF service dataplane
  CoreDNS + NodeLocal DNSCache
  Ingress/Gateway Controller
  Cloud SQL shared for checkout/inventory
~~~

At 09:00 the checkout team rolls out a new chart. At 09:02 platform starts a canary CNI DaemonSet upgrade on one nodepool. At 09:05 customers report checkout 503s and inventory intermittent timeouts.

Superficially, **two changes sit side by side** and look like "the app just deployed while Kubernetes upgraded". You cannot infer causality from ordering alone.

### 13.2. Simulated timeline

| Time | Observation | What Cannot Yet Be Concluded |
| --- | --- | --- |
| 09:00 | Checkout Deployment v2 starts | Release might introduce app bug |
| 09:02 | CNI upgrades `worker-pool-canary` | Network might break on canary nodes |
| 09:04 | New Checkout v2 Pods on `worker-canary-1` Ready=False | Probe or network? |
| 09:05 | Inventory Pods on same node start DNS timeouts | Suspect node-local issue |
| 09:06 | Old Checkout Pods on `worker-general-2` Ready=True | Useful healthy control |
| 09:07 | Gateway 503 only when traffic hits removed endpoints | Downstream consequence |
| 09:08 | New checkout v2 app logs report DB timeouts | Could be network or app config |
| 09:10 | DNS requests from inventory on `worker-canary-1` time out; `worker-general-2` OK | Suspect node-scoped infrastructure |
| 09:12 | New checkout v2 on `worker-general-2` still fails with readiness path 404 | Independent app bug exists |

Outcome: **two concurrent failures**: the CNI/NodeLocal DNS path broke on the canary nodepool, and checkout v2's probe path is wrong. Fixing only one will not fully restore SLOs.

### 13.3. Why one piece of "evidence" isn't enough

Looking only at new checkout Pods:

~~~text
Checkout new Pod NotReady
  → might blame app rollout alone
~~~

Looking only at inventory DNS:

~~~text
Inventory DNS timeout
  → might blame cluster-wide CNI
~~~

However:

- Inventory made no app changes and fails only on the canary nodepool → evidence of a node-local issue.
- Checkout v2 outside the canary nodepool still hits readiness 404 → evidence of a template issue.
- The CNI upgrade cannot explain HTTP 404 on the app's readiness handler.
- A wrong probe path cannot explain inventory's DNS timeouts on the same node.

**An accurate RCA can have multiple root causes and contributing factors.** Avoid picking "one culprit" when facts point to two separate failure chains.

### 13.4. Non-disruptive verification workflow

**Application team:**

~~~bash
kubectl -n checkout get pods -o wide
kubectl -n checkout describe deployment checkout-api
kubectl -n checkout get replicasets -o wide
kubectl -n checkout describe pod NEW_POD_NAME
kubectl -n checkout rollout history deployment/checkout-api
kubectl -n checkout get endpointslices \
  -l kubernetes.io/service-name=checkout-api
~~~

Diff the probe path between v1/v2, readiness failure rate, and Node assignments without spinning up extra load-inducing Pods.

**Platform team:** inspect node labels, add-on telemetry, and CNI canary rollout status; check NodeLocal DNSCache/Pod sandboxes/network flows per permissions, comparing canary vs. non-canary. Never ask the app team to run `iptables -F` or restart kubelet on nodes to test.

### 13.5. Recovery along two approved tracks

**App track:** roll back/fix v2 chart readiness path via GitOps, verify readiness and endpoints via canary. **Platform track:** pause the CNI canary rollout, investigate/roll back the affected nodepool version per CNI runbook, and verify networking/DNS once converged.

Never permanently disable probes just to get EndpointSlices; never drop global NetworkPolicies or tweak `kube-proxy` when the cluster uses an eBPF replacement. Both teams preserve evidence and maintain clear execution timelines.

### 13.6. Incident closure criteria

1. Checkout v2 or approved revision has full Ready/Available Pods.
2. Inventory DNS success/latency across all nodepools returns to baseline.
3. Gateway requests meet checkout/inventory SLOs with zero 503s from "no healthy upstream".
4. New Pod creation/sandboxes on canary nodes succeed.
5. Application GitOps rollback and platform CNI desired version have zero drift.
6. Monitoring and alerts distinguish app readiness 404 from DNS timeouts.
7. Zero impact on billing and uninvolved namespaces.

### 13.7. Postmortem: sustainable improvements

| Issue | Improvement |
| --- | --- |
| App rollout and CNI canary overlapped | Change calendar, blast-radius controls, dependency notices |
| Chart had wrong probe path | Readiness endpoint tests in CI and chart-render checks |
| CNI canary affected multi-namespace Pods | Smaller nodepool/zone canaries, synthetic network checks |
| Missing correlated node DNS dashboard | Per-node NodeLocal DNS/CNI telemetry |
| Gateway 503 hid upstream cause | Structured gateway logs/trace IDs and endpoint dashboards |
| Teams pointed fingers | Evidence templates and ownership/escalation runbooks |

This **hypothetical case study** does not describe a specific CNI or chart bug. Focus on the technique of isolating evidence and blast radius rather than memorizing a single tool/vendor.

## 14. Common Misconceptions When Separating Workload vs. Infrastructure Errors

**"`CrashLoopBackOff` means a code bug."** Not necessarily. Containers are restarting; app config, external dependencies, liveness probes, or node/runtime issues can all contribute.

**"`Pending` means the scheduler is dead."** False. Could be requests, affinity, taints, PVCs, or node capacity; on admission denial, the Pod does not even exist.

**"`ImagePullBackOff` means the registry is down."** False. Image typos, Secrets/auth, or node disk/networking can also cause it.

**"`FailedMount` is a CSI bug."** Not necessarily. PVCs, Secrets/ConfigMaps, `volumeMounts`, permissions, and backend/topology all need checking.

**"A Bound PVC means good storage performance."** False. Bound does not guarantee IOPS or latency.

**"`ContainerCreating` means app code is hung."** False. The app process may not have started yet; kubelet, CNI, image pull, and CSI may still be running.

**"Pod `Running` means the Service must route."** False. The Pod may be NotReady, selector/ports wrong, or DNS/CNI/policy broken.

**"Pod Ready means the application answers all requests successfully."** False. Readiness is only a designed signal; other backend paths can still fail.

**"Service having an EndpointSlice means traffic definitely flows."** False. Data paths/network/auth/`targetPort` can still be broken.

**"Service having no endpoints means CNI is down."** False. Selectors, readiness, or Pod creation failures can explain it.

**"Ready CoreDNS Pods mean there are no DNS errors."** False. NodeLocal DNSCache, network policies, upstream DNS, and query load can fail.

**"DNS returning the right IP means HTTP will succeed."** False. TCP/TLS/app/backend can still fail.

**"ClusterIP fails while Pod IP succeeds means `kube-proxy` is dead."** Not certain. EndpointSlices, Service ports, policies, and CNI/eBPF replacements must be evaluated.

**"Every Kubernetes cluster runs `kube-proxy`."** False. Some use eBPF/service dataplane replacements.

**"NetworkPolicy can only break things if CNI Pods are down."** False. A new policy can block traffic immediately while the CNI is completely healthy.

**"Turning off default-deny to test is safe."** No. It can open cross-tenant connectivity; use reviews and narrow rules.

**"If only one node fails, it must be the application."** False. Node-local DNS, runtime, disk, NICs, or CSI plugins can impact a subset of Pods.

**"Node Ready means there cannot be runtime/network/disk latency errors."** False. Conditions do not measure every dependency.

**"Node NotReady means the physical server is powered off."** Not certain. Heartbeats/API paths/kubelet bugs can produce the same status.

**"`OOMKilled` always means the node is out of RAM."** No. Container memory limits or app leaks can trigger OOM independently of node pressure.

**"PDBs prevent all evictions and node failures."** False. PDBs mainly limit voluntary disruptions.

**"HTTP 503 always comes from Ingress."** False. Gateways lacking upstreams or apps/backends themselves returning 503 both occur.

**"Public DNS failing means app containers crashed."** False. External DNS/LB/WAF/TLS can fail while internals stay healthy.

**"TLS x509 errors can be bypassed with insecure mode in production."** Never. Fix trust chains/cert rotation rather than weakening security checks.

**"`kubectl top` failing proves the app lost CPU."** False. `metrics-server`, API aggregation, or permissions can fail independently.

**"HPA desired high yet Available low means node shortage."** False. Quota/admission denials, image pulls, mounts, readiness, or backends can block scaling.

**"Raising `maxReplicas` solves DB timeouts."** Doubtful. It can multiply connection storms against the DB.

**"Admission webhook timeout means the app process crashed."** False. The Pod creation request was blocked before the app ever started.

**"Every `Forbidden` error is RBAC."** False. Admission policies and quotas can also return rejections.

**"A policy exception in another engine overrides PSA denials too."** False. Admission controls can independently reject requests.

**"No Events means no errors."** False. Events have short TTLs and can drop/aggregate; rely on logs/metrics/traces.

**"One `connection refused` log proves the DB is down."** Not certain. Host/port/policy/proxy could be wrong.

**"One slow trace proves the whole service p99 is slow."** False. You need metric distributions and sampling context.

**"Incident started after a release so the release must have caused it."** Not certain. It could coincide with a node/cloud incident; validate with counterevidence.

**"Multiple namespaces failing means the cluster control plane is down."** False. They may share a DB, gateway, registry, external DNS, or nodepool.

**"API server unreachable means all Pods stopped."** False. Existing data planes can keep running.

**"Restarting CoreDNS/CNI/CSI to see if it clears is standard debugging."** No. It can spread incidents, destroy evidence, and trigger outages; changes require review.

**"Deleting a PVC to retry mounting is always safe."** False. It can destroy data depending on `reclaimPolicy`.

**"Editing `StorageClass` directly fixes a Bound PVC."** Unlikely and risky; you need a migration plan.

**"Cloud 403 means Kubernetes ServiceAccount cannot create Pods."** False. Cloud IAM and Kubernetes RBAC are separate layers.

**"Granting `cluster-admin` speeds up every diagnosis."** Inappropriate. Least privilege, documenting data gaps, and escalating to owners are safer.

**"Editing a live GitOps-managed resource completes a rollback."** No. GitOps can reconcile it back; update the source of truth.

**"Matching timestamps alone prove causality."** False. You need dependency evidence, baselines, and valid tests/counterevidence.

## 15. Layer-Identification Exercises and Guided Answers

### Exercise 1 — Pod never created

Deployment `desired=4`, only 2 Pods exist. ReplicaSet Events report `exceeded quota: pods`. Is this a scheduler or admission error?

**Guided answer:** Admission/quota blocked new Pod creation before persistence. Check ResourceQuota used/hard, Pod counts, and HPA/rollout surge; do not hunt for nonexistent Pending Pods.

### Exercise 2 — `Pending` with no node

Pod exists, `PodScheduled=False`, `0/5 nodes match required node affinity`. What is likely wrong?

**Guided answer:** Required node affinity/labels/node pools mismatch; do not blame CNI/registry. Check Pod constraints and node labels with platform.

### Exercise 3 — Missing toleration

Pod needs a dedicated `gpu` node yet lacks toleration for taint `dedicated=gpu:NoSchedule`. Will raising CPU quota help?

**Guided answer:** It will not resolve the scheduling filter. Approved placement/taint/toleration updates and capacity are required.

### Exercise 4 — PVC before first consumer

PVC is `Pending`, StorageClass uses `WaitForFirstConsumer`, and no eligible Pod exists yet. Can you conclude the CSI backend is down?

**Guided answer:** No. Binding may wait for consumer scheduling. Inspect PVC Events/Pod topology and StorageClass config.

### Exercise 5 — Pod has Node, network sandbox fails

Pod is bound to a node; Events report `FailedCreatePodSandBox: plugin failed to assign IP`. Is this an HTTP handler bug?

**Guided answer:** No. The app has not started yet; check CNI/IPAM/node pools, node resources, and compare new Pods across nodes.

### Exercise 6 — `ImagePullBackOff` on one image

Image `registry.example.invalid/app:missing` reports `manifest unknown`, while other images pull cleanly on the same node. Likely cause?

**Guided answer:** Wrong image path/tag/digest or unpushed image; check CI release/registry artifacts before blaming a network outage.

### Exercise 7 — `ImagePullBackOff` across namespaces

Multiple images from the same registry hit 429 across a cluster during scale-out. Investigation direction?

**Guided answer:** Registry rate limit/shared pull account or network/proxy, rollout concurrency/image caching; app CPU limits do not throttle pull rates.

### Exercise 8 — Missing Secret key

Pod shows `CreateContainerConfigError`, Events report `couldn't find key API_URL in Secret app-config`. Should you restart CoreDNS?

**Guided answer:** No. Have the owner verify Secret existence and keys in the config source; never dump credential values, and check `external-secrets` reconciliation if used.

### Exercise 9 — `CrashLoopBackOff` with exit 1

App Pod restarts; previous logs show `invalid database URL`. Priority suspect?

**Guided answer:** Workload config/env/Secret parsing; inspect rollout diff and backend URL format; no evidence yet that the database service failed.

### Exercise 10 — `CrashLoopBackOff` on liveness

Liveness probe times out whenever an external API slows down; the app process still responds locally yet restarts every 30 seconds. Where does the issue sit?

**Guided answer:** External dependency is the trigger, and liveness design amplifies it. Fix probe semantics/thresholds and resiliency rather than merely adding replicas.

### Exercise 11 — `OOMKilled`

A container is `OOMKilled` with `limits.memory=256Mi`, and the node has no `MemoryPressure`. Should you conclude the node is out of RAM?

**Guided answer:** No. The container hit its cgroup limit, likely from app heap growth/leaks/low limit. Inspect usage, `lastState`, requests/limits, and app behavior.

### Exercise 12 — `Running` NotReady

Container `Running`, readiness HTTP GET `/ready` returns 404. First step?

**Guided answer:** Verify probe path/port, app routes, and release diff; do not assume `kube-proxy` broke.

### Exercise 13 — Empty EndpointSlice

Service selector `app=payment`, new Pods carry `app=payments-v2`, all `Ready=True`. Why isn't the Service routing?

**Guided answer:** Selector does not match Pod labels, leaving no eligible endpoints; fix labels/selector via reviewed release rather than touching CNI.

### Exercise 14 — Pod IP OK, ClusterIP fails

From one caller, direct Pod IP requests succeed while Service ClusterIP fails. Is that enough to prove `kube-proxy` is dead?

**Guided answer:** No. Check EndpointSlices, Service port/targetPort, policies, and the actual service dataplane (`kube-proxy` or eBPF). Direct Pod paths are not completely equivalent.

### Exercise 15 — Wrong FQDN

An app in namespace `checkout` calls `orders-api` while the Service sits in namespace `orders`. What will the short DNS query do?

**Guided answer:** It typically resolves against the caller namespace's search domain rather than searching all namespaces. Use `orders-api.orders.svc.cluster.local` (depending on cluster domain) or the proper FQDN.

### Exercise 16 — Per-node DNS

Pods on node A fail internal DNS, node B succeeds, CoreDNS Pods are Ready. Assessment?

**Guided answer:** Suspect NodeLocal DNSCache/CNI/node networking/policy on node A over cluster-wide CoreDNS; compare using identical queries and identities.

### Exercise 17 — Only external DNS fails

Internal Services resolve, external domains time out. Investigation direction?

**Guided answer:** Upstream DNS/egress/NAT/firewalls/proxies, CoreDNS forwarding, or NodeLocal cache—not merely redeploying the app.

### Exercise 18 — NetworkPolicy after rollout

After default-deny egress, the app loses DNS while CoreDNS stays healthy. Should you delete default-deny permanently?

**Guided answer:** No. Analyze allow rules for the real DNS path/CNI, add a narrow security-reviewed allow rule, and verify in a sandbox.

### Exercise 19 — Small requests OK, large ones hang

A 1 KiB API response succeeds while a 1 MiB payload hangs across a node-to-node path; app and DB logs show no errors. Name one hypothesis group.

**Guided answer:** MTU/path-MTU/fragmentation, proxy limits, or network dataplane; gather network telemetry and test by size/protocol rather than assuming CNI outright.

### Exercise 20 — HTTP 503 error

Gateway returns 503, app logs show no matching requests, and EndpointSlice has zero Ready endpoints. Who checks what?

**Guided answer:** App owner checks Pods/readiness/selectors/controller `FailedCreate`; gateway owner verifies "no healthy upstream". Do not assume the app handler returned 503.

### Exercise 21 — Public DNS failure

In-cluster Service ClusterIP is healthy, yet Internet users report `DNS_PROBE_FINISHED_NXDOMAIN` for the public host. Preliminary conclusion?

**Guided answer:** Public DNS record/delegation/propagation or host config is wrong; does not prove Pods/app are down. Check public DNS/LB with platform/DNS owners.

### Exercise 22 — Wrong Ingress route

Ingress backend points to `checkout-api` port 8080, while Service exposes port 80/`targetPort` 8080. Where is the fault?

**Guided answer:** Ingress references nonexistent **Service port** 8080; backend port must be Service port 80 (assuming valid config). This is routing config, not necessarily a CNI outage.

### Exercise 23 — Missing Gateway API CRDs

`kubectl get httproutes` reports unknown resource type. Is that proof the Gateway controller is broken?

**Guided answer:** No. The cluster may use Ingress only or lack Gateway API CRDs; verify actual architecture first.

### Exercise 24 — mTLS certificate

Pod-to-Pod TCP connects, yet service mesh requests fail with TLS unknown CA. Should you disable mTLS to debug?

**Guided answer:** No. Inspect certificate rotation, trust bundles, identity/sidecar versions, and mesh controller health using authorized access while preserving security policies.

### Exercise 25 — Single PVC `FailedMount`

Pod mount fails; PVC is Bound, Events say `permission denied` after the image changed UID. CSI controller is healthy. Direction?

**Guided answer:** Inspect `securityContext` `runAsUser`/`fsGroup`, filesystem ownership/access modes, and volume mount permissions; insufficient evidence of a CSI backend outage.

### Exercise 26 — Zonal CSI outage

Multiple tenants sharing a StorageClass/zone report `ProvisioningFailed` with cloud API 503; other zones work normally. What to do?

**Guided answer:** Storage/platform owner checks CSI/cloud regional status/quotas and topology; never delete PVCs/PVs or blindly move production DB zones.

### Exercise 27 — `kubectl top` failure

`kubectl top pods` fails on the Metrics API while app HTTP SLOs remain healthy. Must you scale the app down?

**Guided answer:** No. Check `metrics-server`/API aggregation/permissions and HPA resource metrics if needed; the app data path can be completely healthy.

### Exercise 28 — HPA not scaling

HPA CPU utilization is `unknown`, Pods lack CPU requests, and `metrics-server` is healthy. Priority fault?

**Guided answer:** Workload resource specs / CPU metric availability; CPU-based HPA normally requires valid requests, so do not blame `metrics-server`.

### Exercise 29 — Webhook timeout

`kubectl get pods` still works, yet ReplicaSet cannot create Pods due to `failed calling webhook` timeout. Is the whole API server down?

**Guided answer:** No. A validating/mutating webhook Service/cert/network/availability likely broke on the admission create path; platform owner investigates. Never flip `failurePolicy` to `Ignore` blindly.

### Exercise 30 — Explicit policy denial

Admission returns `violates PodSecurity restricted: privileged`. How to handle?

**Guided answer:** Fix Pod `securityContext`/image per policy or obtain a reviewed, scoped exception. This is a valid denial if the policy is intentional, not a scheduler/CNI bug.

### Exercise 31 — Operator RBAC

Operator Pod is Ready yet reconcile logs report `cannot create deployments in namespace team-a`. Do you need to restart CSI?

**Guided answer:** No. Inspect Role/RoleBinding/ServiceAccount/namespace under least privilege and approval; a healthy operator process can still lack permission to create child objects.

### Exercise 32 — Control plane vs. data plane

While the API server is temporarily unreachable, the external gateway keeps serving traffic to existing Pods. Is that contradictory?

**Guided answer:** No. Existing dataplanes can keep running while API writes/scheduler/controllers/HPA/reconciliation pause. Monitor blackbox SLOs separately from `kubectl` availability.

### Exercise 33 — Node NotReady

Node shows `Ready=Unknown` after losing API connectivity while the cloud VM remains powered on. Can you state the physical node is dead?

**Guided answer:** No. Heartbeat/API path/kubelet issues also trigger `Unknown`; platform inspects node status/leases/cloud telemetry.

### Exercise 34 — Node-local disk pressure

Two teams on the same node get evicted when the log agent writes heavily and fills the disk. Is this purely two separate app bugs?

**Guided answer:** No. Node disk pressure / observability pipeline is a shared infrastructure bottleneck; inspect logs, ephemeral usage, kubelet eviction policy, and logging quotas/rates at the source.

### Exercise 35 — Backend 403

App reading a cloud bucket receives 403 while its Kubernetes Pod/SA is Ready and RBAC permits `get ConfigMaps`. Will a `cluster-admin` `ClusterRoleBinding` definitely fix cloud 403?

**Guided answer:** No. Cloud IAM trust/bucket policies/credentials are separate; Kubernetes RBAC differs from cloud authorization. Fix the right identity through security/cloud owners.

### Exercise 36 — Database connection storm

HPA scales an app from 3 to 12 Pods, each with a DB pool of 30, against DB `max_connections` 250; HTTP 503s spike. Name one likely issue.

**Guided answer:** App theoretical cap `12×30=360>250` connections can exhaust pools/backend; inspect concurrency/pool/HPA budgets and DB telemetry rather than concluding solely from config math.

### Exercise 37 — No Events

A Pod has no old Events remaining after 10 days. Can you conclude a previous `FailedMount` never happened?

**Guided answer:** No. Kubernetes Events have TTLs and aggregation; rely on archived events/logs/monitoring/audits.

### Exercise 38 — Two simultaneous incidents

A CNI upgrade causes DNS timeouts on a canary nodepool while an app release simultaneously changes its readiness path from `/ready` to the wrong `/health`. Should you pick a single culprit?

**Guided answer:** No. There are two independent evidence chains; fix the CNI/node path and app probe config separately, verifying all SLOs.

### Exercise 39 — Restarts destroy evidence

Unknown why Pods restart; someone suggests deleting all Pods and restarting CoreDNS before reading logs. Risks?

**Guided answer:** Destroys `--previous` logs/Events, triggers image pull/restart storms, and spreads outages. Collect read-only status/logs/metrics first, then mitigate with owners.

### Exercise 40 — Comprehensive scenario

After a rollout, `payment-api` drops from 4 Ready to 1. New Pods sit in `ContainerCreating`, some hit `FailedMount` from CSI, others hit `ImagePullBackOff` 429 from registry; Service endpoints drop to 1. Meanwhile the gateway returns 503 and HPA `desired=8`. Analyze.

**Guided answer:** Do not blame all 503s on the gateway or app handler; there are at least **two pre-startup failure modes** (CSI mount and registry throttling) shrinking Ready endpoints, while high HPA desired adds no capacity. Record Pod counts by reason/node/zone, PVCs/StorageClasses, image digests, registry quotas, and change timeline; storage/platform/registry owners investigate in parallel while app owner checks Deployment readiness/rollout surge. Never delete PVCs or raise HPA infinitely; restore each dependency with approval, then verify new Pods Ready and Gateway SLOs.

## 16. On-Call Checklist: Verifying Workload vs. Infrastructure Branch

### 16.1. Before accessing the cluster

- [ ] Verified exact cluster/context/environment/namespace.
- [ ] Recorded incident ID, UTC timestamp, and user/SLO impact.
- [ ] Confirmed current permissions; never demand `cluster-admin` for everything.
- [ ] Identified resource owners and on-call contacts for platform/network/storage/DB/security.
- [ ] Chose **read first, mutate later** per safety rules.
- [ ] No unapproved delete/restart/patch commands against nodes/CSI/CNI/admission.
- [ ] No Secret values, access tokens, PII, or kubeconfigs pasted into chat/tickets.

### 16.2. Identify Pod failure stage

- [ ] Does the Pod object **exist**, or did the controller hit `FailedCreate`?
- [ ] What do `PodScheduled` condition and `nodeName` show?
- [ ] Do Events report `FailedScheduling`/quota/admission/taints/PVC topology?
- [ ] Has the Pod completed sandbox/network/image pull/volume mount?
- [ ] Is `ImagePullBackOff` an image typo, auth, registry, network, or node disk issue?
- [ ] Does `FailedMount` come from PVC spec, Secrets, access mode, CSI, or backend?
- [ ] What does container `lastState.terminated.reason/exitCode` report?
- [ ] Are authorized `--previous` logs captured before GC/restarts?
- [ ] Do readiness/liveness/startup probes target the right endpoint/thresholds?
- [ ] Is Pod `Running` and `Ready` being confused with "healthy requests"?
- [ ] Are there differences between old and new ReplicaSets in a rollout?

### 16.3. Check Service and networking

- [ ] Does Service selector match Pod labels/version?
- [ ] Do EndpointSlices hold the right addresses, ports, and ready/serving conditions?
- [ ] Are Service port and `targetPort`/named port accurate?
- [ ] Does the caller use the right namespace/FQDN/cluster domain?
- [ ] Are there new egress/ingress NetworkPolicies or CNI-specific policies?
- [ ] Were CoreDNS/NodeLocal DNSCache health, upstream DNS, and node distribution compared?
- [ ] Do you know whether the cluster uses `kube-proxy` or an eBPF service dataplane replacement?
- [ ] Do same-source paths to Pod IP, ClusterIP, and DNS name behave differently?
- [ ] Is there a difference between same-node vs. cross-node, or same-zone vs. cross-zone?
- [ ] Are MTU/conntrack/NAT/NIC drop metrics checked if failures correlate with load/size?
- [ ] No packet floods or production policy bypasses used for testing.

### 16.4. Check gateway and external dependencies

- [ ] Distinguished gateway-generated responses from app/backend responses.
- [ ] Verified actual Ingress class/Gateway API/controller/routes in use.
- [ ] Verified host/path/TLS SNI/backend refs/Service ports.
- [ ] Checked for external DNS/LB/WAF/firewall/health check changes.
- [ ] Checked whether mesh sidecar/ambient mTLS/certs/policies are present.
- [ ] Checked database/queue/cache/external API latency, errors, and quotas.
- [ ] Separated Cloud IAM/Workload Identity from Kubernetes RBAC.
- [ ] Never disabled TLS verification, mesh auth, or egress controls just to "make requests pass".
- [ ] Never used real credentials or wrote real data to backends for testing.

### 16.5. Check nodes and add-ons

- [ ] Are failing Pods clustered on a specific node/nodepool/zone?
- [ ] Do Node Ready/pressure/allocatable and kubelet/runtime evidence align?
- [ ] Do CNI DaemonSet/IPAM/Pod sandbox errors affect newly created Pods?
- [ ] Is CoreDNS/NodeLocal DNSCache experiencing a node-specific outage?
- [ ] Have CSI provision/attach/mount issues been separated from PVC specs and backend IOPS?
- [ ] Are registry pull failures grouped by image/node/credential?
- [ ] Have admission webhook timeout/TLS failures been separated from explicit policy denials?
- [ ] Has `metrics-server`/HPA data availability been separated from app serving health?
- [ ] Have control plane/API request errors been separated from existing dataplane traffic?
- [ ] Is there evidence of APF/controller request storms before altering priorities?
- [ ] All cluster-scoped investigations performed by authorized owners.

### 16.6. Distinguish and verify root cause

- [ ] Documented at least one **alternative hypothesis** to the initial guess?
- [ ] Confirmed blast radius across namespaces/nodes/zones/dependencies?
- [ ] Established a healthy control matching time/path for comparison?
- [ ] Built a timeline across app/infra/security/external changes?
- [ ] Avoided elevating a single log/Event into absolute causal proof?
- [ ] Pinpointed first point of failure: API, scheduler, kubelet, readiness, gateway, or backend?
- [ ] Checked for **two concurrent failures** and separated branches?
- [ ] Logged missing evidence and escalated to the right owner rather than escalating privileges?
- [ ] Separated root causes, contributing factors, and customer impact?

### 16.7. Before executing mitigation/rollback

- [ ] Confirmed action impacts the smallest necessary scope.
- [ ] Obtained approver/change ticket/incident commander sign-off per process.
- [ ] Saved necessary logs, status, Events, and metrics prior to restarts.
- [ ] Defined rollback target and abort criteria if impact worsens.
- [ ] Avoided deleting PVCs/PVs/Secrets or cluster-level resources when data risk exists.
- [ ] Avoided switching webhook `failurePolicy` to `Ignore` just to bypass security.
- [ ] Avoided disabling NetworkPolicies/mTLS/TLS verification cluster-wide.
- [ ] Avoided raising ResourceQuotas/HPA/nodes infinitely while backends remain saturated.
- [ ] Assigned someone to watch SLOs and other tenants during mitigation.
- [ ] Updated GitOps source-of-truth rather than leaving manual live patches to drift.

### 16.8. After recovery

- [ ] New Pods create/schedule/start/Ready normally.
- [ ] Deployment/StatefulSet/DaemonSet/Job desired state converged cleanly.
- [ ] Service EndpointSlices are accurate and live requests over real caller paths succeed.
- [ ] Gateway/TLS/external DNS/network/backend SLOs recovered.
- [ ] No abnormal admission/quota/scheduling/CSI/CNI errors remain.
- [ ] HPA/`metrics-server` and required platform add-ons recovered per scope.
- [ ] Alerts are not masked by disabling probes or logging.
- [ ] Checked for side effects on other tenants/nodes/zones.
- [ ] Rollback/change reconciled cleanly in GitOps.
- [ ] Timeline, root causes, counterevidence, owners, and preventive actions documented.

## 17. Summary: Diagnose Along Dependency Paths, Not Error Labels

### 17.1. Quick decision table

| First Symptom | Layer to Gather Evidence | Common Mistake |
| --- | --- | --- |
| Controller fails to create Pods | Admission/RBAC/ResourceQuota/webhooks | Hunting scheduler bugs when no Pod exists |
| Pod exists, not bound to Node | Requests/affinity/taints/PVC topology/capacity | Repeatedly deleting Pods instead of reading `FailedScheduling` |
| Pod bound to Node, hasn't started | Image pull, CNI sandbox, CSI mount, runtime | Blaming application HTTP code |
| Container restarts | Exit code, previous logs, OOM, probes, dependencies | Calling `CrashLoopBackOff` a root cause |
| Container Running/NotReady | Readiness path/port, dependencies, mesh | Treating `Running` as ready |
| Pod Ready, Service has no endpoints | Selector/EndpointSlices/ports/conditions | Immediately claiming a CNI outage |
| DNS lookup fails | FQDN, CoreDNS, NodeLocal, egress policy | Assuming Ready CoreDNS means healthy DNS |
| ClusterIP fails, Pod IP OK | Service dataplane, EndpointSlices, policy | Claiming `kube-proxy` died on an eBPF cluster |
| Only public endpoint fails | External DNS/LB/Ingress/Gateway/TLS | Restarting all app Pods |
| PVC Pending/FailedMount | Claim, StorageClass, CSI/backend, topology | Deleting PV/PVC to "retry" |
| HPA `unknown` | Metrics API/adapters, requests/permissions | Assuming the app is down |
| Multiple teams hit slow dependency | DB/registry/network/storage/observability | Blaming every app independently |
| API server reads healthy, create times out | Admission webhooks/quotas/API writes | Concluding the entire control plane is down |

### 17.2. Four-step operational formula

~~~text
1. Identify IMPACT
   - users/SLOs, namespace/service, when, where

2. Find FIRST FAILURE POINT
   - admission → scheduler → runtime → probes → Service
   → DNS/CNI/Gateway → backend

3. Gather EVIDENCE AND COUNTEREVIDENCE
   - Events, conditions, logs/traces/metrics, healthy controls
   - timeline of code/config/add-on/cloud changes

4. NARROW FIX AND VERIFY
   - right owner, approval, GitOps, rollback
   - both Pod lifecycle and request SLOs, harming no other tenants
~~~

### 17.3. Desired-state and actual-observation loop

~~~mermaid
flowchart TD
    GIT["Git/Deployment desired state"] --> API["API admission/authorization"]
    API --> SCHED["Controller + scheduling"]
    SCHED --> NODE["Kubelet/CRI/CNI/CSI"]
    NODE --> POD["Containers + probes"]
    POD --> SVC["Service/EndpointSlices + networking"]
    SVC --> GATE["Gateway/LB + external backend"]
    GATE --> SLO["Client errors/latency/SLO"]
    SLO --> EVID["Events/logs/metrics/traces"]
    EVID --> HYP["Hypothesis + counterevidence"]
    HYP --> FIX["Scoped remediation + verify"]
    FIX --> GIT
~~~

**Desired state** describes what Kubernetes tries to achieve; **actual state** shows how far controllers, nodes, and workloads have converged; **observability** tells whether real users receive expected service quality. A rollout showing `Available=True` while the DB or Ingress fails is not yet a complete recovery.

### 17.4. Conclusion

Distinguishing workload failures from underlying add-on or infrastructure failures requires understanding **how Kubernetes layers collaborate**, rather than memorizing a "status → cause" table. ResourceQuotas and admission can stop Pods before creation; schedulers and node constraints govern Pod placement; kubelet/CRI/CNI/CSI handle sandboxes, images, and volumes; processes/probes decide container startup/readiness; Service/EndpointSlices, DNS, network dataplanes, and gateways decide whether requests reach the app; and databases, registries, cloud IAM, storage, or service meshes can fail requests even when Pods are Ready.

Symptoms such as `Pending`, `CrashLoopBackOff`, `ImagePullBackOff`, `FailedMount`, or HTTP 503 must be explained through **evidence at the first failure point** paired with an appropriate healthy control. App errors and CNI/CSI/DB errors can happen simultaneously; an infrastructure glitch can be amplified by a workload change. **Blast radius and change timestamps are clues only—never standalone proof of causation.**

In Kubernetes operations, always read before mutating, preserve evidence, run low-risk checks, safeguard RBAC/Secrets/NetworkPolicies/PVCs, route issues to the owner at the right layer, and verify recovery via both **Pod desired-state convergence and live request-path SLOs**. That is how to troubleshoot accurately, swiftly, and verifiably without making shared infrastructure less safe.
