# Resource Hijacking, Cryptojacking, and Denial of Service Scenarios

## 1. Problem to Model

Containers enable rapid packaging and deployment of applications, yet the underlying physical resources remain finite: CPU, memory, process counts, disk space, I/O, network bandwidth, connection slots, and dependent services' processing capacity. When an attacker exploits a workload or compromises cluster control, they can **repurpose organizational compute for their own ends**, or deliberately **exhaust resources so legitimate users can no longer access the service**.

Within the **Threat Modeling** module of **DEVSECOPS_CONTAINER_SECURITY**, three closely related scenario families appear:

- **Resource hijacking / resource abuse:** unauthorized consumption of CPU, RAM, storage, networking, quotas, or cloud budgets. Example: launching unauthorized workloads or turning a compromised container into a compute node for the attacker.
- **Cryptojacking:** a classic subtype of resource hijacking where compute resources are used for cryptocurrency mining or mining infrastructure. Mining workloads compete with legitimate apps for CPU/power, inflate costs, and can mask an attacker's presence.
- **Denial of Service (DoS):** exhausting or saturating resources so legitimate users cannot reach the service. **DDoS** is DoS originating from distributed sources; not all DoS is DDoS, and not every overload incident is an attack.

A cryptojacking incident can **trigger DoS as a side effect** by starving CPU or memory. Conversely, a DoS attacker may seek purely disruption without financial gain. Distinguishing **objective**, **entry point**, **resource consumption mechanism**, and **impact** is crucial when building a threat model.

### Learning Objectives

After completing this lesson, learners will be able to:

1. Identify assets, threat actors, entry points, and trust boundaries related to container resources.
2. Analyze cryptojacking, Kubernetes API abuse, and application/cluster-layer DoS scenarios.
3. Distinguish legitimate traffic spikes, application bugs, noisy neighbors, and attacker-controlled resource consumption.
4. Design preventive, blast-radius-limiting, detective, and response controls across every stage from build to runtime.
5. Safely practice observing CPU/memory limits in a lab environment and evaluate incident evidence.

## 2. Reference System and Trust Boundaries

Consider an ordering service running on Kubernetes. Users access it via a public ingress, the service processes requests across Pods on multiple nodes, connects to a database/cache, and uses a CI pipeline pushing images to a registry. Cluster controllers are authorized to create Pods/Jobs as declared.

~~~mermaid
flowchart LR
    U["Users / Internet sources"] -->|"HTTP(S)"| G["Ingress / API gateway"]
    G --> S["Ordering service<br/>application Pods"]
    S --> D["Database / cache"]
    CI["CI runner / build"] --> R["Image registry"]
    R -->|"Pull image"| N["Node / container runtime"]
    AP["Kubernetes API<br/>RBAC + admission"] --> K["Kubelet"]
    K --> N
    N --> S
    S -->|"Policy-controlled egress"| X["External Internet services"]
~~~

These zones must be treated as holding **different trust levels**:

| Boundary | Key assets / capabilities | What can go wrong? |
|---|---|---|
| Internet → gateway → app | Request capacity, connections, queues | Abnormal traffic/input forces the app into excessive work |
| Source / CI → image → registry | Artifact integrity, build and push rights | Image or workflow is injected with resource-consuming processes |
| Workload → Kubernetes API | Service account tokens, RBAC | Pod identity spawns bursts of unauthorized Jobs/Pods |
| Pod → node/kernel/runtime | CPU, memory, PIDs, disk, network, container runtime | Workload monopolizes host resources or escapes intended bounds |
| Namespace / tenant → shared resources | Cluster quotas, node pools, storage systems | One tenant degrades another tenant |
| Pod → Internet | Outbound channels, DNS, proxies | Connections to C2, mining services, or external targets |
| Metrics / audit → operations | Forensic evidence and detection capability | Intrusion goes unseen or legitimate traffic is mistaken for an attack |

**Assets to protect** include: application availability and latency; node CPU/RAM/I/O/bandwidth; cloud budget; API privileges; registry and image supply chain; data and secrets; logs/audits; and service reputation. Cryptojacking primarily threatens **availability and cost**, yet the compromise vector simultaneously threatens confidentiality and integrity.

## 3. Classifying Scenarios: Similarities and Differences

| Scenario | Primary objective | Potential indicators | Key controls |
|---|---|---|---|
| Cryptojacking after Pod compromise | Hijack CPU/GPU and power for unauthorized compute | Sustained high CPU, unfamiliar processes, anomalous egress | Patch app, non-root, drop privileges, resource limits, egress restrictions, runtime monitoring |
| Unauthorized Pod/Job/CronJob creation | Consume cluster quotas, scale out tasks | Workloads absent from releases, anomalous API audits, Pod/cost spikes | Least-privilege RBAC, admission, ResourceQuota, LimitRange, audits and identity checks |
| Public endpoint DoS | Degrade application availability | Rising QPS/latency/errors, thread/DB/connection pool saturation | Rate limiting, timeouts, caching, queues/backpressure, WAF/CDN where suitable |
| Memory/PID/disk exhaustion in Pod or node | Trigger Pod crashes/evictions, impact node peers | `OOMKilled`, restarts, PID pressure, `DiskPressure`, evictions | Proper limits/requests, capacity alerts, log/storage caps, workload isolation |
| Legitimate noisy neighbor | Not necessarily malicious actor | One normal workload spike elevates latency elsewhere | Capacity planning, requests/limits, quotas, segregated node pools |

**Never infer attack intent from a CPU graph alone.** High CPU can stem from approved batch jobs, legitimate traffic, buggy infinite loops, or unauthorized miners. Cross-check deployment records, process identities, permission changes, network connections, app baselines, and CI history.

## 4. Building a Structured Threat Model

A useful threat model answers **who**, **wants what**, **enters how**, **needs which preconditions**, **crosses which boundaries**, **leaves what evidence**, and **where they can be blocked**.

### 4.1. Threat Actors and Motivations

- **Internet attackers:** exploit app bugs, expensive endpoints, or leaked credentials.
- **Compromisers of workload/CI identities:** reuse tokens to launch tasks or push unauthorized images.
- **Over-privileged internal users/tenants:** spawn excessive workloads beyond legitimate needs.
- **Supply chain actors:** tamper with dependencies, images, build pipelines, or registry artifacts before deployment.
- **Distributed DDoS sources:** flood the system with traffic without necessarily compromising a Pod.

Not all excessive consumption comes from outsiders. Misconfigured permissions, missing quotas, and operational errors can produce attack-like impacts.

### 4.2. Chain of Preconditions, Opportunities, and Impacts

One modeling approach is a conceptual **attack tree**:

~~~mermaid
flowchart TD
    A["Goal: unauthorized resource consumption<br/>or service disruption"]
    A --> B["Path 1: control an application process"]
    A --> C["Path 2: control workload creation rights"]
    A --> D["Path 3: trigger expensive processing externally"]
    B --> B1["Exploited app / malware-injected image"]
    C --> C1["Over-broad RBAC/credentials<br/>or hijacked pipeline"]
    D --> D1["Insufficient rate limits, timeouts,<br/>or backpressure"]
    B1 --> E["CPU / RAM / disk / egress surge"]
    C1 --> E
    D1 --> E
    E --> F["Cost spike, high latency,<br/>OOM, eviction, or outage"]
~~~

Add one extra question to each branch: **where can the chain be broken?** For process control: patching, non-root rights, cgroups, and runtime detection. For workload creation: RBAC, tokens, admission, ResourceQuota. For public traffic: upstream DDoS protection, ingress rate limits, timeouts, and app-level work caps.

### 4.3. Recording a Threat Scenario

Each scenario should contain at least these fields:

| Field | Example |
|---|---|
| Asset | CPU of nodes running ordering service and p95 latency |
| Actor / motivation | External actor seeking unauthorized compute |
| Entry point | Public app endpoint with exploitable bug |
| Preconditions | Workload allows unexpected process execution; open egress |
| Event chain | Compromise Pod → launch unauthorized program → consume CPU and egress |
| Impact | CPU throttling, elevated latency, higher cost, token leakage risk |
| Prevention / bounding | Patch bug, non-root, drop capabilities, CPU/RAM limits, NetworkPolicy, disable token auto-mount |
| Detection | Unexpected process + off-baseline CPU + outbound connections |
| Response | Isolate workload, preserve evidence, revoke credentials, deploy clean image/Pod |
| Owners | App team, platform/SRE, security, incident commander |

Never write merely “risk = high” without assumptions, impact, and accountable owners.

## 5. Scenario A — Cryptojacking After Pod Compromise

### 5.1. Hypothetical Progression

A public web service contains a serious bug allowing an attacker to execute actions outside intended app behavior. The Pod runs under an over-privileged account, allows arbitrary outbound connections, and lacks appropriate CPU limits.

Defensive view of the sequence:

1. Attacker discovers an entry point in the application or a dependency.
2. They gain unauthorized process execution inside the Pod.
3. Pod CPU/GPU capacity is diverted to unauthorized computation; the process may contact external services to fetch tasks and submit results.
4. The container competes for CPU with the app; the node comes under heavy load, slowing or failing legitimate requests.
5. If the app holds Kubernetes tokens or sensitive mounts, the attacker may exploit those too, expanding incident scope.

You do not need to detail how miners are deployed to evaluate this scenario: what matters is that **an unplanned process executes, consumes resources, and maintains out-of-policy network connections**.

### 5.2. Observable Indicators

No single signal proves cryptojacking. Combine:

- Sustained high CPU usage without matching request volume or scheduled batch jobs.
- Unfamiliar binary names/paths, process trees mismatching the image, new processes spawned after container start.
- Outbound connections to unfamiliar endpoints; potentially mining-pool/Stratum protocols, yet also possibly tunneled over proxies or standard HTTPS.
- Containers holding command lines, executables, cron entries, or filesystem changes absent from the approved release.
- Unexpected spikes in Pods/CronJobs if the attacker holds API permissions.
- Cloud billing or node utilization jumps unexplained by business changes.

A mining binary can easily be renamed; relying solely on process name blocklists or fixed ports will miss many cases.

### 5.3. Attack Chain Choke Points

| Stage | Controls |
|---|---|
| Pre-build | Source review, dependency updates, SAST, and secret scanning |
| Build and release | Minimal base images, image scanning, SBOMs, provenance, signatures, restricted registry rights |
| Pre-admission | Allow only approved images/registries/digests, enforce secure Pod security contexts |
| At startup | Run as non-root, drop capabilities, no privilege escalation, seccomp, read-only filesystem, restricted mounts |
| Runtime operations | CPU/memory/PID limits, scoped NetworkPolicy egress, runtime process monitoring, baseline alerts |
| During incidents | Preserve evidence, isolate Pod/node per severity, revoke tokens, replace workload from trusted image |

**CPU limits only cap CPU via cgroups**; they do not evict the attacker, prevent data theft, or pinpoint the breach vector. Pair limits with identity, network, and response controls.

## 6. Scenario B — Abusing Kubernetes Permissions to Spawn Mass Workloads

### 6.1. Hypothetical Progression

A Pod is bound to a service account permitted to create `pods`, `jobs`, or `cronjobs` in a namespace, even though its business function only needs to read a single ConfigMap. Its token is auto-mounted into the Pod; that privilege becomes an abusable asset.

If an attacker obtains the token and the cluster lacks quotas/policies, they can spawn numerous CPU- or memory-intensive workloads. The scheduler can spread these across multiple nodes, widening damage well beyond a single container.

**Difference from Scenario A:** in Scenario A, the attacker burns resources **inside one compromised container**; here, they abuse **workload creation rights** to load the namespace or cluster.

### 6.2. Assets and Crossed Boundaries

- Boundary from **code inside a Pod** to the **Kubernetes API**.
- Service account permissions over Jobs/Pods, namespaces, and controllers.
- Namespace and node resource budgets; with autoscalers, costs can spike as nodes scale out.
- Manifest trustworthiness and workload legitimacy.

### 6.3. Prevention and Impact Containment

1. **Least-privilege RBAC:** workloads not genuinely calling the API receive zero API rights. Avoid wildcard Roles/ClusterRoles or unneeded create rights.
2. **Disable auto-mounted tokens when unneeded:** set `automountServiceAccountToken: false` on appropriate Pods or ServiceAccounts.
3. **Admission policies:** enforce trusted image sources, container privileges, resource requests/limits, and matching policies.
4. **Namespace ResourceQuotas:** cap total requests/limits, Pod counts, Jobs, or other quota-supported objects as configured.
5. **LimitRanges:** set default requests/limits and enforce min/max bounds per container/Pod in the namespace.
6. **Monitor Kubernetes audits:** alert on spikes in create requests by service accounts, especially Jobs/CronJobs or Pods outside release pipelines.
7. **Cap scaling capacity:** constrain node pools, autoscalers, cloud quotas, and budget alerts.

**ResourceQuota does not block all abuse.** It operates mainly per namespace and per configured resource types; permitted workloads can still consume their granted slice or exploit flaws differently. Without per-object quotas and proper runtime bounds, a simple “max Pods” rule alone will not adequately cap CPU and memory.

## 7. Scenario C — DoS and DDoS Against Containerized Applications

### 7.1. Forms of Saturation

- **CPU saturation:** a single request triggers heavy computation; bursts exhaust compute or thread pools.
- **Memory saturation:** requests allocate massive objects/buffers, spiking garbage collection or hitting memory limits.
- **Connection exhaustion:** too many open or queued connections deplete connection slots, file descriptors, or proxy/backend capacity.
- **Dependency exhaustion:** the app still has CPU headroom, yet DB connection pools, caches, queues, or external services saturate.
- **Network saturation:** inbound traffic overwhelms link capacity, load balancers, or upstreams.
- **Expensive endpoint abuse:** complex queries, massive report generation, heavy processing, or operations lacking size/time caps.

DDoS can originate **outside the cluster**, before traffic ever reaches Ingress and containers. Hence, Pod CPU limits alone cannot shield bandwidth or load balancers from volumetric floods.

### 7.2. Example: Request Worker Exhaustion Attack

Suppose an API lets users trigger a report taking 5 seconds of CPU with no timeout or concurrency cap. An attacker sends requests rapidly. Once active tasks exceed capacity, valid requests begin timing out. Autoscaling helps absorb legitimate spikes within limits, yet under abuse, unbounded scaling turns availability stress into runaway cost.

Controls should work together across layers:

- **At edge:** provider DDoS protection, identity/IP/signal-based rate limiting, WAF where effective, request size caps.
- **At application:** user auth/quotas, timeouts, concurrency limits, pagination, per-request cost caps, caching, queues with backpressure, and cancellation of expired tasks.
- **At platform:** requests/limits, HPA tuned to sound signals, scale/budget caps, isolated node pools when needed.
- **At dependencies:** connection pools, query timeouts, circuit breakers, queue/DB quotas, and upstream load shedding.
- **Monitoring:** QPS, error rates, p95/p99 latency, queue depth, saturation, throttling, and Pod counts.

Rate limiting and bot checks risk false positives for real users. Tune thresholds against production baselines, monitor closely, and maintain exception paths.

## 8. Scenario D — Node Memory, PID, Disk, and I/O Exhaustion

CPU is often the easiest metric to spot, yet a workload can break availability without consuming much CPU.

| Resource | Exhaustion pattern | Kubernetes/Linux symptoms | Key controls |
|---|---|---|---|
| **CPU** | Tight loops or excessive load | CPU throttling, rising latency, node saturation | Proper CPU requests/limits, traffic prioritization, capacity planning |
| **RAM** | Memory leaks, huge payloads, unbounded caches | `OOMKilled`, container restarts, node `MemoryPressure`, evictions depending on conditions | Memory limits/requests, payload caps, profiling, alerts |
| **PIDs/threads** | Spawning excessive processes/threads | Inability to fork new processes, PID exhaustion | Runtime/node PID limits, privilege reductions, root-cause investigation |
| **Ephemeral storage** | Unbounded logs, caches, temp files | `DiskPressure`, evictions, write failures | Ephemeral-storage requests/limits, log rotation, storage quotas, node monitoring |
| **Disk I/O** | Heavy reads/writes, excessive data volume | Elevated I/O and dependency latency | Platform I/O quotas/controls, workload isolation, capacity planning |
| **Network** | Anomalous outbound/inbound traffic | Bandwidth saturation, packet drops, rising egress bills | CNI-enforced NetworkPolicy, firewalls/egress gateways, edge rate limits |

**Distinguishing `OOMKilled` from eviction:** a container can be OOM-killed when its memory exceeds its cgroup limit or during system OOM conditions; kubelet can also **evict Pods** when a node faces memory or disk pressure. These are distinct mechanisms—inspect `kubectl describe pod` and Events to tell them apart.

**Requests and limits are not identical.** The scheduler uses **requests** for Pod placement; **limits** cap runtime consumption via runtime enforcement. Exceeding CPU limits typically causes throttling; exceeding memory limits can trigger OOM kills. Even if total requests fit, if limits and actual load exceed host capacity, the node can still suffer resource pressure.

## 9. Kubernetes Controls: From Pod to Namespace

### 9.1. Pod-Level Defenses

Partial Pod configuration example:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: sample-app
  namespace: secure-apps
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.com/team/app@sha256:REPLACE_WITH_APPROVED_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "100m"
          memory: "128Mi"
          ephemeral-storage: "64Mi"
        limits:
          cpu: "500m"
          memory: "256Mi"
          ephemeral-storage: "256Mi"
~~~

This is an **analytical template**, not an immediately runnable manifest: create the namespace, replace the real digest, and confirm the app supports non-root and a read-only root filesystem. Base requests/limits on measurements; setting limits too low can trigger self-inflicted DoS.

### 9.2. Namespace Quotas and Defaults

`ResourceQuota` caps aggregate requested/limited resources in a namespace; `LimitRange` sets defaults or min/max bounds per container/Pod. Example for a test namespace:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
  namespace: devsecops-resource-lab
spec:
  hard:
    pods: "4"
    requests.cpu: "1"
    requests.memory: "512Mi"
    limits.cpu: "2"
    limits.memory: "1Gi"
---
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: devsecops-resource-lab
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: "100m"
        memory: "64Mi"
      default:
        cpu: "300m"
        memory: "128Mi"
      max:
        cpu: "500m"
        memory: "256Mi"
~~~

Both `ResourceQuota` and `LimitRange` operate via appropriate admission controllers. To avoid unexpected Pod rejections, operations teams should verify how defaults apply and require workloads to declare resources explicitly.

### 9.3. NetworkPolicy: Restricts Paths, Not Bandwidth

A default-deny egress policy for selected Pods shrinks outbound communication paths:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: devsecops-resource-lab
spec:
  podSelector: {}
  policyTypes:
    - Egress
~~~

Apply after cataloging needed egress and add explicit allow rules for DNS, databases, and approved APIs. **Default deny blocks legitimate traffic too** without matching exceptions. NetworkPolicy takes effect only when the CNI/network plugin supports and enforces it; standard NetworkPolicy **is not a rate limiter** and does not mitigate off-cluster volumetric DDoS.

### 9.4. Additional Layers

- **Pod Security Admission / policy engines:** block privileged containers, `hostPath`, or risky configs per policy; they do not detect mining logic on their own.
- **RBAC and service accounts:** narrow Kubernetes API rights; separate CI, controller, and app identities.
- **Image verification:** enforce approved registries/digests and signatures/provenance at admission; especially effective against supply chain risks.
- **Node isolation:** dedicate node pools to sensitive workloads using taints/tolerations or scheduling rules to curb noisy neighbors.
- **Bounded autoscaling:** set min/max replicas and node pool caps; monitor budgets so unbounded scaling under abuse does not turn DoS into a billing incident.
- **Cloud/egress quotas:** enforce infrastructure-level limits and cost alerts; cluster quotas are not final billing caps.

## 10. Safe Lab — Observing a CPU-Bounded Workload

This lab's goal is **generating a time-bounded CPU load via a legitimate Job** to observe cgroup limits and Kubernetes quotas. The lab **never downloads or runs mining software and never floods services**.

### 10.1. Prerequisites

- Dedicated lab cluster with permissions to create namespaces and Jobs; run only in authorized environments.
- `kubectl` available; `kubectl top` works only when metrics-server or a compatible metrics provider is running.
- Use a fresh namespace `devsecops-resource-lab`, never production or shared namespaces holding important data.
- Cap runtime to 30 seconds and 200 millicores CPU per the illustrative limit.

### 10.2. Create the Manifest

Save the following as `resource-lab.yaml` on your lab workstation:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: devsecops-resource-lab
---
apiVersion: v1
kind: LimitRange
metadata:
  namespace: devsecops-resource-lab
  name: container-defaults
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: "100m"
        memory: "64Mi"
      default:
        cpu: "300m"
        memory: "128Mi"
      max:
        cpu: "500m"
        memory: "256Mi"
---
apiVersion: v1
kind: ResourceQuota
metadata:
  namespace: devsecops-resource-lab
  name: namespace-budget
spec:
  hard:
    pods: "4"
    requests.cpu: "1"
    requests.memory: "512Mi"
    limits.cpu: "2"
    limits.memory: "1Gi"
---
apiVersion: batch/v1
kind: Job
metadata:
  namespace: devsecops-resource-lab
  name: bounded-cpu
spec:
  backoffLimit: 0
  ttlSecondsAfterFinished: 600
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - 'deadline=$(( $(date +%s) + 30 )); while [ $(date +%s) -lt $deadline ]; do :; done; echo lab-finished'
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "50m"
              memory: "16Mi"
            limits:
              cpu: "200m"
              memory: "64Mi"
~~~

`busybox:1.36` is an illustrative reference for lab use; before using images in real release workflows, pick trusted registries, scan for vulnerabilities, and pin digests. This lab runs only a timed shell loop without touching the Internet or performing malicious acts. If your cluster enforces registry/signing policies, substitute an approved image providing `/bin/sh` and `date`.

### 10.3. Apply and Observe

~~~bash
kubectl apply -f resource-lab.yaml
kubectl -n devsecops-resource-lab get jobs,pods
kubectl -n devsecops-resource-lab top pods --containers
kubectl -n devsecops-resource-lab describe job bounded-cpu
kubectl -n devsecops-resource-lab describe quota namespace-budget
kubectl -n devsecops-resource-lab logs job/bounded-cpu
~~~

Run observation commands while the Job is active. `top` may return no metrics if metrics-server is absent or the Job finishes before sampling. Once finished, logs show `lab-finished`. `describe quota` confirms quota enforcement; this is **not** evidence of an attack.

### 10.4. Interpreting Results

- **CPU request 50m:** the scheduler weighs this amount during placement; requests are not permanently pinned exclusive cores.
- **CPU limit 200m:** cgroups throttle the container so it cannot freely monopolize node CPU; actual measured behavior and latency depend on runtime/node.
- **Memory limit 64Mi:** stops a container from unbounded memory growth; exceeding it can trigger an OOM kill.
- **Quota of 4 Pods and total CPU/memory:** stops the namespace from exceeding its budget across Pods and aggregate requests.
- **Unmounted service account token, non-root, dropped capabilities, read-only root:** shrinks the privilege surface if the process behaves unexpectedly.

To clean up after confirming this namespace exists solely for the lab:

~~~bash
kubectl delete -f resource-lab.yaml
~~~

The delete command removes the lab namespace and all objects inside it; use only on dedicated lab namespaces, never shared namespaces.

### 10.5. Observation Questions

1. Do CPU requests and CPU limits play the same role? Why can a Job still run slowly even after the Pod is scheduled?
2. If you create more Pods than `ResourceQuota` permits, does the error happen at admission or after the container starts?
3. If an app writes unbounded logs to the filesystem, do CPU limits stop disk exhaustion? What extra controls are needed?
4. If a Pod mounts no Kubernetes token, does an app compromise automatically allow creating new Jobs in the cluster?
5. Why can you not conclude “cryptojacking” solely from `kubectl top`?

## 11. Detection and Investigation: Which Signals Are Trustworthy?

### 11.1. Metrics and Logs by Layer

| Layer | Useful metrics / logs | Meaning |
|---|---|---|
| Edge/Ingress | QPS, HTTP 4xx/5xx, p95/p99 latency, connection counts, bytes | Identifies external pressure and user-facing impact |
| Application | Queue depth, worker utilization, DB pool saturation, request cost | Pinpoints load-driving endpoints or tasks |
| Kubernetes control plane | API audits, Pod/Job creations, Deployment revisions, admission denials | Verifies who requested new workloads and whether policies blocked them |
| Pod/container | CPU usage, throttling, working set, restarts, `OOMKilled`, process trees | Spots overloads and in-container behavioral shifts |
| Node | CPU/memory pressure, `DiskPressure`, PID pressure, network I/O | Assesses blast radius across co-located workloads |
| Network / DNS | Egress destinations, domains, outbound volume, proxy logs | Finds connections outside authorized purpose |
| Cloud/registry/CI | Billing, autoscaling events, registry pulls, image digests, build records | Ties cost spikes to artifacts/deployments |

**Confidence rises with correlation:** rising CPU + flat requests + unfamiliar executable + unapproved egress + no valid deployment is a far stronger signal than CPU alone.

### 11.2. Kubernetes Diagnostic Commands

~~~bash
kubectl get pods -A -o wide
kubectl top nodes
kubectl top pods -A --containers
kubectl -n <namespace> describe pod <pod-name>
kubectl -n <namespace> logs <pod-name> -c <container-name>
kubectl -n <namespace> logs <pod-name> -c <container-name> --previous
kubectl -n <namespace> get events --sort-by=.lastTimestamp
kubectl -n <namespace> get jobs,cronjobs,deployments
~~~

Replace placeholders before running. `--previous` works only when a prior container terminated and logs remain retained. Never assume every environment permits `kubectl exec` or live process capture: follow approved evidence-preservation and access procedures.

Example Prometheus query to examine container CPU trends when matching metrics/labels exist:

~~~promql
sum by (namespace, pod) (
  rate(container_cpu_usage_seconds_total{container!="",pod!=""}[5m])
)
~~~

The result expresses average CPU cores used over the window. Compare against each workload's CPU limit and traffic baseline; metric/label names can differ across clusters.

### 11.3. Sample Alerting Logic

Do not rely solely on absolute CPU thresholds. A quality rule weighs:

1. **Utilization and duration:** e.g., sustained high CPU for 15 minutes, excluding scheduled batch windows.
2. **Business context:** traffic volume, request cost, approved campaigns, scaling plans.
3. **Behavioral evidence:** process starts, unexpected binaries, unusual egress, token/API usage.
4. **Impact scope:** user latency, OOM/restarts, node pressure, unexpected billing.
5. **Predefined action:** triage steps, owner routing, and escalation criteria.

Runtime alerts can use process/syscall observers such as Falco or Tetragon alongside metrics and audit logs. Establish baselines and tune false positives; eBPF or syscall monitoring alone cannot conclusively prove process intent.

## 12. Response Procedure for Suspected Cryptojacking or DoS

### 12.1. Triage and Confirm

Record timestamps, namespace, node, Pod UID, container ID, image digest, workload owner, deployment revision, and anomalous indicators. Check for approved batch jobs or traffic events. Inspect CPU, request rate, process tree, egress, and Kubernetes audit together.

**Never declare mining solely because a Pod hits 100% CPU.** Separate valid tasks, buggy code, and unauthorized behavior using corroborating evidence.

### 12.2. Contain Blast Radius

- For compromised workloads, consider egress-blocking network policies or isolating the Pod/node via platform tooling after assessing service impact.
- For suspected API abuse, restrict or revoke affected credentials/service accounts, tighten RBAC, and enforce quotas/admission.
- For public DoS, coordinate with network/edge teams to enable rate limiting, DDoS mitigation, timeouts, and backend protection.
- For impacted nodes, protect healthy co-located workloads and consider migrating clean workloads onto trusted nodes.

`kubectl cordon` merely marks a node unschedulable for new Pods; **it does not isolate networking, stop running processes, or replace proper node containment**.

### 12.3. Preserve Evidence

Before deleting Pods or rebooting nodes (when circumstances permit), collect logs, events, resource stats, container/image metadata, process/network telemetry, Kubernetes audits, and CI/registry logs. Log the timeline and who performed actions. If forensic images/snapshots are needed, use approved procedures and tools to avoid altering evidence.

### 12.4. Eradicate Root Cause and Recover

1. Identify the entry vector: app vulnerability, credentials, image, registry, or Kubernetes privileges.
2. Patch vulnerabilities, rotate/revoke potentially exposed credentials, and remediate affected image digests.
3. Rebuild images from trusted source and builders; scan, generate SBOMs, sign/provenance, and release by digest.
4. Redeploy Pods under tighter policies; never rely on “killing the miner” inside a compromised container to declare it clean.
5. Confirm no stray unauthorized Pods/Jobs/CronJobs, odd egress, or leftover RBAC edits remain.
6. Monitor latency, error rates, resources, billing, and alerts post-recovery.
7. Update the threat model, shrink blast radius, and run a post-incident review.

During severe ongoing outages, balance rapid mitigation with capturing minimum viable evidence. Deciding to kill/delete a Pod depends on urgency, RTO, and organizational forensic capabilities.

## 13. Risk Assessment and Control Prioritization

Illustrative qualitative discussion for an Internet-facing service on shared nodes. **Ratings below illustrate explicit assumptions, not universal scores for every cluster.**

| Scenario | Assumptions | Likelihood | Impact | Suggested priority |
|---|---|---|---|---|
| Cryptojacking in Pod | Public app has unpatched flaw; broad egress, missing runtime telemetry | Medium | High (cost, latency, lingering breach) | High |
| Job creation abuse | Service account holds broad create rights; no `ResourceQuota` | High | High (multiple nodes/tenants) | Very high |
| Public API DDoS | Expensive endpoint; edge lacks rate limiting / upstream protection | High | High (service outage) | Very high |
| Disk exhaustion from logs | Uncapped logging, no ephemeral-storage monitoring | Medium | Medium–High | High |
| CPU spike from valid batch | Batch is scheduled and quota-bounded | High probability, yet not an attack | Design-dependent | Capacity governance and alerting |

When prioritizing, also weigh: entry point reachability, workload sensitivity, service account rights, Internet exposure, monitoring coverage, recovery speed, and real autoscaling cost exposure. Application-layer throttling can matter more than Pod resource limits if the bottleneck is a database or edge proxy.

## 14. Scenario Analysis Exercises

### Exercise 1 — CPU Spikes Without Request Increase

A Pod sustains 900m CPU while QPS remains flat and latency rises. After a recent deployment, a non-baseline process and new outbound traffic appear.

**Task:** identify at least three hypotheses, three evidence pieces to collect, and three controls to mitigate impact.

**Hint:** hypotheses include a misconfigured valid batch job, a buggy infinite loop, or cryptojacking. Inspect image digest and CI, process tree, egress, API audits, and metrics. Mitigate via resource limits, egress policies, admission/image verification, and runtime monitoring.

### Exercise 2 — 120 Unexpected Jobs in a Namespace

The system expects two Jobs per day, yet 120 new Jobs appear within 10 minutes under the same service account. The namespace has no quota.

**Task:** list crossed trust boundaries, how to verify which identity created the Jobs, and minimum controls to add.

**Hint:** inspect Kubernetes audits, service account tokens, RBAC, manifest sources, and Pod owner references. Restrict create rights, disable unneeded token mounts, apply admission, add `ResourceQuota`/`LimitRange`, and alert on API burst rates.

### Exercise 3 — DoS Against a Report Endpoint

A report endpoint keeps one worker busy for several seconds. An attacker sends many syntactically valid requests. HPA scales up replicas, yet the database still saturates.

**Task:** explain why scaling Pods is insufficient and design at least four control points.

**Hint:** the bottleneck sits in compute and the shared database; add auth quotas, concurrency limits, async jobs, caching, timeouts, edge rate limiting, and database protection.

### Exercise 4 — Distinguishing OOM from Eviction

One container terminates with `OOMKilled`, while another Pod is evicted when the node reports `DiskPressure`. Should both be solved simply by raising CPU limits?

**Hint:** no. The first requires investigating memory working set, memory limits, and memory allocation logic; the second requires investigating ephemeral storage, logs, disk/inode capacity, and node pressure.

### Exercise 5 — Picking the First Control

An image is signed, runs non-root, and has CPU limits, yet the Pod holds permission to create Jobs in the namespace. Operations considers the workload secure.

**Hint:** review service account/RBAC, workload creation rights, quotas, and audits. Signatures and non-root mitigate different risks; they do not constrain API permissions.

## 15. Misconceptions to Avoid

| Misconception | Reality |
|---|---|
| “High CPU means cryptojacking.” | High CPU is a performance signal; verify processes, origins, and network connections. |
| “Setting CPU limits stops cryptojacking.” | Limits cap compute consumption; attackers can still maintain persistence, abuse other rights, or steal data. |
| “`ResourceQuota` fully controls cloud bills.” | Namespace quotas do not replace autoscaling caps, cloud budgets, or off-cluster service limits. |
| “`NetworkPolicy` stops DDoS.” | NetworkPolicy governs Pod traffic per CNI capabilities; large DDoS requires upstream/edge protection. |
| “If Pods are `Running`, the service isn't DoS'd.” | `Running` does not guarantee `Ready` or meeting SLOs; DB/queues/Ingress may be saturated. |
| “Container OOM and Pod eviction are the same error.” | `OOMKilled` and evictions have distinct triggers, observation sources, and remediations. |
| “Image signatures prevent all resource abuse.” | Signatures verify artifacts per trust policy; runtime, permission, and traffic abuse need separate controls. |
| “Cordoning a node fully isolates it.” | Cordoning only prevents scheduling new Pods; the node and existing workloads keep running. |

## 16. Pre-Deployment Threat Modeling Checklist

For every containerized workload, the DevSecOps team should answer:

- [ ] Does the workload expose public endpoints or process untrusted inputs?
- [ ] Which operations can consume abnormal CPU/RAM/I/O/network? Are timeouts, max payload caps, and backpressure enforced?
- [ ] Do CPU, memory, ephemeral storage requests/limits and PID policies match baselines, SLOs, and real load tests?
- [ ] Does the namespace enforce `LimitRange`, `ResourceQuota`, and capacity governance?
- [ ] Does the Pod run non-root, drop capabilities, block privilege escalation, restrict filesystem/mounts, and apply seccomp?
- [ ] Does the service account hold strictly needed rights? Can token mounting be disabled?
- [ ] Does the image come from an approved build/registry with digest pinning, scanning, SBOM, provenance, and signing policy?
- [ ] Is egress controlled to match app needs? Do we know which external Internet targets Pods contact?
- [ ] Does the edge enforce rate limiting/DDoS protection; do backends enforce timeouts, quotas, and circuit breakers?
- [ ] Are Pod/Job/CronJob creations audited, with alerts on anomalous processes/egress and per-workload CPU baselines?
- [ ] Do autoscalers have caps, billing alerts, and response procedures for sudden cost spikes?
- [ ] During incidents, can operations trace **Pod UID → container ID → image digest → CI run → commit**?
- [ ] Are runbooks ready to triage, isolate, preserve evidence, revoke credentials, and redeploy clean workloads?

## 17. Summary

Resource hijacking, cryptojacking, and DoS are distinct scenarios that often converge on the same outcome: **lost service availability, degraded performance, inflated costs, and expanded compromise scope**. A solid threat model specifies **entry points, abused privileges, targeted resources, crossed trust boundaries, and observable evidence**.

Layer your defenses: protect source/images/registries at build time; scope Kubernetes API rights and enforce admission; isolate processes via Linux privileges and cgroups; control egress and Internet traffic; monitor runtime, resources, audits, and billing; and prepare incident response procedures. The goal is not merely preventing incidents, but also **bounding blast radius, detecting early, and recovering from trusted artifacts**.
