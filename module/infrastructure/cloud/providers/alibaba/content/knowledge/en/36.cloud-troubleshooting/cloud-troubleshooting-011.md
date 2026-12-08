# ACK Pods Pending, CrashLoopBackOff, or Image Pull Failures

> **Chapter:** Troubleshooting  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Context:** Operating Java/Spring Boot applications on Alibaba Cloud Container Service for Kubernetes (ACK), integrating VPC, ECS node pools, ALB, ApsaraDB RDS, OSS, Container Registry (ACR), RAM/KMS, and SLS/ARMS observability. This lesson focuses on diagnosing and fixing three common Pod startup failures without causing unintended production disruption.
>
> **Safety rule:** Prioritize read-only inspection and preserve evidence before editing. Commands that modify Deployments, Nodes, Secrets, registries, or quotas here apply strictly to authorized lab environments or formal change workflows.

## 1. Objectives and Scope

In ACK, a Deployment may specify three desired replicas yet Pods fail to reach **Ready** for very different reasons:

- Pod **Pending**: the scheduler has not assigned a node yet, or the Pod was assigned a node yet waits on sandbox creation, volume mounts, or other resources.
- **CrashLoopBackOff**: the container process started then exited repeatedly; kubelet applies an exponential backoff wait before restarting.
- **ErrImagePull / ImagePullBackOff**: the node cannot download the target image due to wrong repository/tag/digest, credentials, DNS, networking, or registry denials.

These three labels appear in the **STATUS column of `kubectl get pods`**, not necessarily as three **Pod phase** values in the Kubernetes API. For example, `ImagePullBackOff` is typically a container `Waiting` reason inside a Pod whose phase is `Pending`; `CrashLoopBackOff` appears while a container awaits restart.

Expected outcomes:

1. Apply a diagnostic workflow driven by status, Events, and logs.
2. Explain how the scheduler evaluates **resource requests**, labels, taints, affinity, topology, and storage.
3. Diagnose restart loops using exit codes, Last State, previous logs, and probes.
4. Pinpoint ACR image-pull failures, including edition, account, region, and credential-helper differences.
5. Separate infrastructure, image, configuration, and Spring Boot application bugs.
6. Apply minimal fixes rather than deleting Pods/Nodes or loosening permissions blindly.
7. Verify recovery via rollouts, business SLIs, and evidence.
8. Rehearse all three scenarios in a lab cluster and write an incident report.

## 2. Illustrative Application Context

A Java/Spring Boot `checkout-api` service running on an ACK Managed Cluster:

~~~mermaid
flowchart LR
    USER["Client / Mobile"] --> DNS["DNS"]
    DNS --> ALB["Alibaba Cloud ALB"]
    ALB --> SVC["Kubernetes Service"]
    SVC --> DEP["Deployment checkout-api"]
    DEP --> POD1["Pod on ECS node A"]
    DEP --> POD2["Pod on ECS node B"]
    POD1 --> RDS[("RDS orders")]
    POD2 --> RDS
    POD1 --> OSS[("OSS invoices")]
    POD2 --> OSS
    ACR["Container Registry ACR"] -. "Pull image" .-> POD1
    ACR -. "Pull image" .-> POD2
    RAM["RAM / credentials"] -. "Pull / service identity" .-> POD1
    VPC["VPC / Terway / vSwitch"] -. "Pod IP, network" .-> POD2
~~~

When Pods fail to start, faults can sit in many layers:

- **Kubernetes control plane:** scheduler, Admission Webhooks, ResourceQuota, LimitRange, owner ReplicaSet.
- **ACK node layer:** ECS instance, kubelet, container runtime, image cache, taints, allocatable capacity.
- **ACK network:** Terway/Flannel depending on cluster, Pod IPs, ENIs, vSwitches, VPC routes, NAT.
- **Storage:** PVCs, CSI, cloud disks/NAS/OSS volumes.
- **Registry:** ACR Personal/Enterprise, image manifests, digests, credentials.
- **Application:** JAR packaging, JVM memory, Spring profiles, DB credentials, liveness probes, migration scripts.
- **External dependencies:** RDS, OSS, KMS, DNS, ACR endpoints, external APIs.

Never blame "ACK is down" just because a Pod is NotReady. Every layer demands specific evidence.

## 3. Incident Handling Rules Before Running Commands

### 3.1. Scope the Impact

First determine:

- Is one Pod, one Deployment, or the entire cluster failing?
- Did failures begin after an image release, node upgrade, policy change, or autoscaling event?
- Do remaining Ready Pods have enough capacity to serve traffic?
- Are checkout success, 5xx, p95 latency, and queue backlogs affected?
- Is impact isolated to one AZ, node pool, namespace, or across accounts/regions?
- Does the incident touch secrets, data deletion, or unauthorized access?

If ordering is completely down, prioritize restoring service and coordinating the incident; avoid protracted experiments outside change windows.

### 3.2. Preserve Evidence

Record in an authorized place:

- UTC time, cluster context, and namespace.
- Deployment/ReplicaSet/Pod UID, Node, image digest/tag.
- Pod phase, container Waiting/Terminated reason, restart count.
- Events with timestamps, messages, and repetition counts.
- Current and **`--previous`** logs (if the container ever ran).
- Latest GitOps/Helm/Deployment diff.
- Related RAM/ACR/network/storage configs with sensitive details redacted.
- Business SLIs, alert timeline, and rollback decisions.

**Never paste full Kubernetes Secrets, Docker config JSON, AccessKeys, JWTs, customer data, or password-bearing environments** into chats, tickets, or public reports. Logs may contain PII: save only necessary excerpts and redact them.

### 3.3. Verify the Target Cluster Before Any Action

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get namespaces
kubectl get nodes -o wide
~~~

These commands are largely read-only; some accounts lack cluster-wide permissions to list nodes or namespaces. Lack of RBAC access does not mean the cluster is broken.

Before making edits later, confirm context, namespace, resource name, and granted permissions. **Never run `kubectl delete`, force-delete, cordon/drain, or alter cluster-wide permissions as a knee-jerk reaction.**

## 4. Fast Triage: Which Status Prompts Which Question?

~~~mermaid
flowchart TD
    A["Pod not Ready"] --> B["kubectl get pods / describe pod"]
    B --> C{"Container or Pod reason?"}
    C -- "FailedScheduling / Pending" --> P["Nodes, requests, affinity, taints, PVC, quota"]
    C -- "ErrImagePull / ImagePullBackOff" --> I["Image ref, auth, registry, DNS/TLS/network"]
    C -- "CrashLoopBackOff" --> X["--previous logs, exit code, OOM, config, probes"]
    C -- "ContainerCreating" --> V["Volumes, sandbox, CNI, runtime"]
    C -- "Running yet 0/1 Ready" --> H["Readiness probe, service dependencies"]
    P --> Z["Fix root cause + confirm Pod Ready"]
    I --> Z
    X --> Z
    V --> Z
    H --> Z
    Z --> S["Rollout + business smoke test + SLI"]
~~~

| `kubectl` STATUS | Typical Situation | First Check |
|---|---|---|
| `Pending` | Unscheduled or awaiting initialization steps | Events: `FailedScheduling`, PVC, quota |
| `ContainerCreating` | Node building sandbox, mounting volumes, setting up network | `describe` Events, CSI/CNI |
| `Init:Error` / `Init:CrashLoopBackOff` | Init container did not finish | Init container logs |
| `ErrImagePull` | Image pull attempt failed | Events, image reference, and registry |
| `ImagePullBackOff` | Kubelet backing off before retrying pull | Original failure reason in Events |
| `CrashLoopBackOff` | Container keeps starting and exiting | Last State, Exit Code, `--previous` logs |
| `CreateContainerConfigError` | Missing Secret/ConfigMap key or bad mount ref | `describe` Events, spec references |
| `OOMKilled` | Container killed for exceeding memory limit | Last State, limits, and memory metrics |
| `Running 0/1 Ready` | Container running yet readiness failing | Readiness probe, app logs |
| `Completed` | Process exited 0 | Intended Job or Deployment running wrong command? |
| `Evicted` | Pod evicted from node, usually resource pressure | Pod reason, Node Conditions |
| `Terminating` stuck | Graceful shutdown, finalizers, volume unmount | `describe`, owner, Node status |

**Do not equate reason with phase.** A Pod can be in phase `Pending` while showing STATUS `ImagePullBackOff`; choose the diagnostic branch from **Conditions, Events, and `containerStatuses`**.

## 5. Initial Read-Only Command Set

Example namespace **`checkout`** and Deployment **`checkout-api`**:

~~~bash
kubectl -n checkout get deployment checkout-api
kubectl -n checkout get pods -o wide
kubectl -n checkout get replicasets
kubectl -n checkout get events --sort-by=.metadata.creationTimestamp
~~~

Once the failing Pod is identified:

~~~bash
kubectl -n checkout describe pod <pod-name>
kubectl -n checkout get pod <pod-name> -o yaml
kubectl -n checkout logs <pod-name> -c checkout-api --tail=200 --timestamps
kubectl -n checkout logs <pod-name> -c checkout-api --previous --tail=200 --timestamps
~~~

Replace **`<placeholder>`** with the real Pod name. Logs exist only if the container actually started and the runtime retains them. When an image fails to pull, no app logs exist—read Events instead of retrying `logs`.

### 5.1. Key Fields in `describe`

- **Node:** Has the scheduler assigned the Pod to a node yet?
- **Conditions:** `PodScheduled`, `Initialized`, `ContainersReady`, `Ready`.
- **Containers > State:** Running, Waiting, or Terminated; Waiting reason.
- **Last State:** previous run termination state and exit code.
- **Restart Count:** how many times it restarted.
- **Image/Image ID:** tag/digest reference and resolved image post-pull.
- **Mounts/Volumes:** Secrets, ConfigMaps, PVCs.
- **Requests/Limits:** CPU, memory, ephemeral-storage.
- **Events:** `FailedScheduling`, `FailedMount`, `Pulling`, `Failed`, `BackOff`, `Unhealthy`.

### 5.2. Checking Logs with Multiple Containers

When Pods have sidecars or init containers, specify the exact container name:

~~~bash
kubectl -n checkout get pod <pod-name> \
  -o jsonpath='{.spec.containers[*].name}'

kubectl -n checkout get pod <pod-name> \
  -o jsonpath='{.spec.initContainers[*].name}'
~~~

If an init container fails, `checkout-api` logs remain completely empty; inspect logs of the named init container.

### 5.3. When Events Have Expired

Kubernetes Events expire after a retention window and are not permanent audit logs. If a Pod vanished or Events aged out:

- Query centralized logs/metrics in SLS, ARMS, or your observability stack.
- Check ReplicaSet/Deployment history and GitOps rollout logs.
- Check node diagnostics or ACK event center per granted permissions.
- Configure persistent Event/log shipping for future incidents.

Never guess a cause from "Pod restart count climbed" without original logs or events.

## 6. Pending: Scheduler Has Not Assigned a Node

### 6.1. Read `FailedScheduling` Instead of Bumping Replicas

Example Event:

~~~text
Warning FailedScheduling
0/3 nodes are available:
2 Insufficient cpu, 1 node(s) had untolerated taint.
~~~

Meaning: the scheduler found **zero single nodes** satisfying all Pod constraints. Adding replicas or deleting Pods does not solve this.

Verification steps:

~~~bash
kubectl -n checkout describe pod <pod-name>
kubectl get nodes -o wide
kubectl describe node <node-name>
kubectl -n checkout get deploy checkout-api -o yaml
~~~

Inspect Events, requested CPU/memory, `nodeSelector`, `nodeAffinity`, `podAffinity`/`antiAffinity`, taints/tolerations, topology spread, and Node Conditions.

### 6.2. Requests and Limits Differ

The Kubernetes scheduler evaluates **resource requests**, not live CPU/memory utilization.

Suppose a node has 4 allocatable CPU cores with 3.8 cores already requested. A new Pod requesting 0.5 core cannot schedule there even if actual CPU usage is only 20%.

\[
\mathrm{Available\ request\ headroom} =
\mathrm{NodeAllocatable} - \mathrm{Sum(AllocatedRequests)}
\]

In the example:

\[
4 - 3{,}8 = 0{,}2\text{ cores} < 0{,}5
\]

Never equate 80% idle CPU utilization with 80% available scheduling headroom.

Measured solutions:

- Right-size CPU/memory requests from p95/p99 usage; never slash them blindly.
- Optimize workloads or prune unused resources with approval.
- Scale out the node pool or adjust instance types/quotas.
- Distribute workloads across AZs/nodes.
- Check whether `ResourceQuota` or `LimitRange` rejects the Pod at admission.

**Never set requests to 0 carelessly** just to force scheduling: that overcommits nodes, risks evictions/OOM, and blurs fault isolation.

## 7. Pending: Node Labels, Taints, and Affinity

### 7.1. Mismatched `nodeSelector`

Example Deployment constraint:

~~~yaml
spec:
  template:
    spec:
      nodeSelector:
        workload-tier: high-memory
~~~

If no node carries label **`workload-tier=high-memory`**, the Pod stays Pending with **`didn't match Pod's node affinity/selector`**.

Inspect:

~~~bash
kubectl get nodes --show-labels
kubectl -n checkout get deploy checkout-api -o yaml
~~~

Fix properly: label the intended node pool, or fix the selector if wrong. **Never slap labels onto arbitrary nodes** just to clear Pending if those nodes lack required CPU, storage, CPU architecture, or security isolation.

### 7.2. Taints and Tolerations

Node taint:

~~~text
dedicated=payments:NoSchedule
~~~

Pods without a matching toleration cannot schedule there. Read-only check:

~~~bash
kubectl describe node <node-name>
kubectl -n checkout describe pod <pod-name>
~~~

A toleration only permits scheduling onto a tainted node; **it does not force the Pod onto that node**. Never add tolerations for control-plane or maintenance taints when workloads do not belong there.

### 7.3. Pod Anti-Affinity and Topology Spread

If a workload sets hard anti-affinity barring two replicas on the same node while the cluster has only one eligible node, the second replica stays Pending.

Example topology spread:

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: checkout-api
~~~

If only one AZ is eligible or a second AZ lacks IP quota, hard constraints leave replicas Pending. Review node labels, taints, available zones, and HA goals before relaxing to **`ScheduleAnyway`**.

**Trade-off:** relaxing constraints schedules Pods faster yet can pack all replicas into one failure domain, breaking HA. Balance RTO/SLOs against topology guarantees.

## 8. Pending: Node NotReady, Cordon, and Cluster Autoscaling

### 8.1. Node Conditions

Key Node Conditions:

- **`Ready=False/Unknown`:** kubelet or node unhealthy.
- **`MemoryPressure`:** node low on memory.
- **`DiskPressure`:** disk/container runtime/ephemeral-storage under pressure.
- **`PIDPressure`:** low on process IDs.
- **`NetworkUnavailable`** depending on plugin/cluster.

~~~bash
kubectl get nodes
kubectl describe node <node-name>
kubectl get nodes -L topology.kubernetes.io/zone
~~~

If multiple nodes go `NotReady`, investigate ACK node pools/ECS/networking/runtime rather than mass-deleting Pods.

### 8.2. Unschedulable Nodes

A **cordoned** node shows `spec.unschedulable: true`. The scheduler skips it for new regular Pods even when capacity looks free.

Maintenance/upgrades are legitimate reasons. Only **uncordon** after confirming no maintenance window or underlying fault remains—never undo an active node drain started by the platform team.

### 8.3. Cluster Autoscaler Fails to Add Nodes as Expected

Check:

- Is autoscaling enabled on the node pool, and does the pool satisfy Pod selectors/tolerations?
- Do min/max node counts and ECS/vCPU/ENI quotas allow scaling?
- Does the target AZ have instance-type capacity?
- Does the vSwitch still have free IPs for nodes/Pods?
- Are Pod requests larger than every instance type in the autoscaler pool?
- Do hard affinities or PV zone affinities prevent scaling in other zones?
- Do autoscaler logs/events show explicit reasons?

Never conclude "autoscaler is broken" solely because a Pod is Pending: often the Pod is **unschedulable on any node type** due to selectors, PV topology, or quotas.

## 9. Pending: PVCs, Disks, NAS, OSS Volumes, and CSI

A Pod can stall when persistent storage fails to bind, attach, or mount.

Typical messages:

~~~text
pod has unbound immediate PersistentVolumeClaims
FailedMount
FailedAttachVolume
MountVolume.SetUp failed
volume node affinity conflict
~~~

Read-only checks:

~~~bash
kubectl -n checkout get pvc
kubectl -n checkout describe pvc <pvc-name>
kubectl get pv
kubectl -n checkout describe pod <pod-name>
kubectl -n kube-system get pods
~~~

Inspect:

- Is the PVC **`Bound`** or `Pending`?
- Does the StorageClass exist and support provisioning in the needed zone?
- Which AZ holds the cloud disk, and was the Pod scheduled in a different AZ?
- Are cloud disk, ENI, and CSI permissions/quotas available?
- Are NAS endpoints, mount targets, security groups, and networks valid?
- For OSS CSI/OSSFS, are credentials, bucket paths, and plugin versions compatible?

**Never delete PVCs/PVs to "retry" workloads holding real data.** Reclaim policies can wipe data permanently. For cloud disk AZ mismatches, fix Pod placement or migrate volumes safely with backups.

ACK maintains dedicated guidance on disks, NAS, OSS volumes, and CSI: [ACK storage troubleshooting](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/storage-troubleshooting-1).

## 10. Pending: Network Sandboxes and Terway/vSwitch IPs

In ACK clusters using **Terway**, Pod networking allocates ENIs/IPs from cluster vSwitches. When IPs or ENI quotas run out, a scheduled Pod stalls in **`ContainerCreating`** with **`FailedCreatePodSandBox`** or IP allocation errors.

Symptoms:

- **`vSwitch have insufficient IP`**.
- Unable to allocate Pod IP.
- Unresponsive CNI plugin.
- Node pool/ECS ENI quota exhausted.
- Sandbox creation fails during network attachment.

Investigate:

~~~bash
kubectl -n checkout describe pod <pod-name>
kubectl get nodes -o wide
kubectl -n kube-system get pods
kubectl -n kube-system get daemonsets
~~~

Cross-check node/Pod IPs and vSwitch CIDRs in ACK/ECS/VPC consoles. If CNI daemonsets fail, follow that plugin's runbook—never uninstall CNI casually in production.

Fixes may include expanding Pod IP capacity by **adding suitable Pod vSwitches**, choosing node pools/AZs with free IPs, tuning Terway settings per docs, or raising quotas with approval.

Note: **you cannot simply edit the CIDR of an existing vSwitch arbitrarily**; options depend on VPC layout and ACK capabilities. [ACK component troubleshooting docs](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/support/component-troubleshooting).

## 11. Pending: Quotas, Admission, and Workload Controllers

When a Deployment wants 5 Pods yet fails to create Pod objects at all, the blocker is at **admission**, not the scheduler:

- Namespace `ResourceQuota` out of Pod count, CPU requests, memory limits, or PVC count.
- `LimitRange` injecting oversized defaults or rejecting the spec.
- Admission webhook timing out or denying.
- PodSecurity admission/policies rejecting privileged settings.
- Insufficient ServiceAccount permissions or missing ServiceAccount at creation.
- ReplicaSet shows `FailedCreate` events while no Pod object exists.

Inspect:

~~~bash
kubectl -n checkout describe deployment checkout-api
kubectl -n checkout get replicasets
kubectl -n checkout describe rs <replicaset-name>
kubectl -n checkout get resourcequota
kubectl -n checkout get limitrange
kubectl -n checkout get events --sort-by=.metadata.creationTimestamp
~~~

**Distinction:** Pod object exists with `PodScheduled=False` → primarily scheduling. No Pod object and ReplicaSet reports `Forbidden`/`FailedCreate` → admission/quota/RBAC. Never delete Pods trying to bypass admission policies.

## 12. CrashLoopBackOff: Understanding the Restart Loop

**CrashLoopBackOff** occurs when kubelet starts a container and it exits repeatedly; backoff intervals lengthen to avoid tight crash loops.

~~~mermaid
flowchart TD
    A["Container start"] --> B{"Process running?"}
    B -- "Yes" --> P{"Liveness/startup probe?"}
    P -- "PASS" --> OK["Running / check Readiness"]
    P -- "Repeated FAIL" --> K["Kubelet kills/restarts"]
    B -- "No, process exited" --> K
    K --> W["BackOff wait before restart"]
    W --> A
~~~

You cannot deduce root cause from the label `CrashLoopBackOff` alone. The cause may sit in application logs, exit codes, OOM events, probe failures, configs, or storage.

### 12.1. Essential Commands

~~~bash
kubectl -n checkout describe pod <pod-name>
kubectl -n checkout logs <pod-name> -c checkout-api --previous --tail=200 --timestamps
kubectl -n checkout logs <pod-name> -c checkout-api --tail=200 --timestamps
kubectl -n checkout get pod <pod-name> -o yaml
~~~

**`--previous`** fetches logs from the prior terminated container instance if retained by runtime. For `CrashLoopBackOff`, this is usually the key log; current logs may be empty while waiting to restart.

### 12.2. Last State and Exit Codes

| Exit / Reason | Initial Reading | Check Further |
|---|---|---|
| ExitCode `0`, `Completed` | Process exited cleanly yet Deployment expects long-running process | Wrong entrypoint/command, or should this be a Job? |
| ExitCode `1` | Application or launcher error | Stack trace, config, JAR, DB |
| ExitCode `126` | Command cannot execute per shell conventions | Permissions, executable bits, runtime |
| ExitCode `127` | Command not found per shell conventions | `ENTRYPOINT`/PATH/image contents |
| ExitCode `137` | `SIGKILL`, potentially OOM or killed by runtime/node | **`Reason OOMKilled`**, events, memory metrics |
| ExitCode `143` | `SIGTERM`; sometimes normal during rollouts/drains | Graceful shutdown, probes, last event |
| Reason `OOMKilled` | Container exceeded memory limit or hit cgroup OOM | JVM heap, native memory, limits |
| Reason `Error` | Process exited with non-zero status | Logs, exit code, command, dependencies |

**`ExitCode 137` alone does not prove OOM.** Confirm `Reason`, events, and cgroup/node diagnostics; a process can receive `SIGKILL` for other reasons. Likewise, `ExitCode 143` does not automatically mean the app crashed.

## 13. CrashLoopBackOff in Java/Spring Boot Applications

### 13.1. Missing or Unrunnable JAR

Symptoms:

~~~text
Error: Unable to access jarfile /app/app.jar
no main manifest attribute
UnsupportedClassVersionError
exec /entrypoint.sh: no such file or directory
Permission denied
~~~

Check:

- Did Dockerfile **`COPY`** the executable fat JAR rather than the plain/original JAR?
- Did Maven/Gradle package the right artifact?
- Compiled with Java 21 while runtime image is Java 17?
- Does `ENTRYPOINT` path exist with execute bits, LF line endings, and a valid interpreter?
- Does image architecture (`linux/amd64` vs `arm64`) match the node?
- Can a non-root user read the JAR/certs/configs?
- Do Deployment `CMD`/`args` accidentally override `ENTRYPOINT`?

Never bump memory limits to fix a missing JAR.

### 13.2. Missing Configuration or Secrets

Spring Boot examples:

~~~text
Could not resolve placeholder 'DB_JDBC_URL'
Failed to configure a DataSource
Access denied for user
BeanCreationException
Cannot load keystore
Invalid ConfigMap property
~~~

Resolution path:

1. Identify env/config sources referenced by the Deployment.
2. Verify Secret/ConfigMap **names** and namespace (without printing values).
3. Verify keys exist and mount/read permissions work.
4. Check active Spring profile, JDBC URL, RDS DNS, Security Groups, and DB roles.
5. Check KMS/Secrets Manager integration and credential refreshes.
6. Test from an authorized debug Pod if necessary under security policy.

If a required Secret is missing, kubelet often reports **`CreateContainerConfigError`** before starting the app rather than `CrashLoopBackOff`.

### 13.3. Failed Schema Migrations

Flyway/Liquibase or startup hooks can fail when:

- Multiple Pods execute migrations concurrently.
- DB account lacks needed DDL privileges.
- Schema version is incompatible with the image.
- Migration lock held too long.
- DB transaction/index operation times out.
- RDS connectivity drops mid-migration.

Read logs, migration table state, and release history. **Never wipe Flyway schema history or manually hack production tables just to silence CrashLoop.** Follow approved migration procedures and schema/data rollback checks.

### 13.4. Application Runs a One-Off Task and Exits

An image running a one-shot Java batch exits 0 repeatedly under a Deployment (`restartPolicy: Always`). For **one-off or scheduled tasks**, use Kubernetes **`Job`/`CronJob`** instead of a Deployment.

If it is supposed to be an API server, ensure the web server process stays running in the foreground on the expected port.

## 14. CrashLoopBackOff from `OOMKilled` and Memory Tuning

### 14.1. Container Limits and JVM Accounting

Java applications consume:

- Java heap.
- Metaspace, code cache, and JIT.
- Thread stacks.
- Direct buffers / native allocations.
- TLS/network libraries and agents.
- mmap, sidecars, or filesystem page caches per cgroup accounting.

Setting **`-Xmx`** equal to the entire container memory limit easily triggers OOM once native memory is added.

Example Pod spec:

~~~yaml
resources:
  requests:
    cpu: "250m"
    memory: "512Mi"
  limits:
    cpu: "1"
    memory: "1Gi"
~~~

And sample JVM flags:

~~~text
-XX:MaxRAMPercentage=65.0
-XX:+ExitOnOutOfMemoryError
~~~

Percentages are **examples**—benchmark with your actual JVM version and traffic to preserve native headroom. Never raise limits so high that nodes suffer `MemoryPressure` without reviewing node capacity.

### 14.2. Diagnosis

~~~bash
kubectl -n checkout describe pod <pod-name>
kubectl -n checkout top pod <pod-name> --containers
kubectl top nodes
~~~

**`kubectl top`** requires Metrics Server or an equivalent metrics API, and containers must live long enough to be sampled. For processes dying within seconds, use historical metrics, kubelet/container events, or authorized profiling.

### 14.3. Remediation Plan

- Check for memory leaks or huge startup allocations.
- Tune caches, thread counts, batch sizes, and memory profiles.
- Set appropriate heap limits/percentages.
- Right-size requests/limits from metrics.
- Keep resource requests high enough for the scheduler to place Pods on nodes with adequate RAM.
- Load test and watch node headroom.
- For node-wide OOMs, fix **node pressure**, not just one Pod.

## 15. CrashLoopBackOff from Misconfigured Liveness/Startup Probes

### 15.1. When Liveness Kills Slow Startups

Suppose Spring Boot takes 90 seconds to boot, while a liveness probe begins at 10 seconds with short thresholds and fails repeatedly. Kubelet kills and restarts the container before startup ever finishes.

Events:

~~~text
Warning Unhealthy Liveness probe failed
Normal Killing Container failed liveness probe, will be restarted
Warning BackOff Back-off restarting failed container
~~~

Never disable probes permanently. Instead:

- Use **`startupProbe`** to cover slow initialization.
- Use **`readinessProbe`** to gate traffic readiness.
- Use **`livenessProbe`** strictly to restart wedged processes.
- Base `timeoutSeconds`, `periodSeconds`, and `failureThreshold` on real measurements.
- Verify endpoint, port, and bind address (`0.0.0.0` for Pod-network probe access).
- Confirm Actuator readiness/liveness endpoints are enabled.

### 15.2. Suggested Lab Probe Configuration

~~~yaml
containers:
  - name: checkout-api
    image: registry.example.com/learning/checkout-api:lab
    ports:
      - containerPort: 8080
    startupProbe:
      httpGet:
        path: /actuator/health/liveness
        port: 8080
      periodSeconds: 5
      failureThreshold: 30
    readinessProbe:
      httpGet:
        path: /actuator/health/readiness
        port: 8080
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 3
    livenessProbe:
      httpGet:
        path: /actuator/health/liveness
        port: 8080
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3
~~~

**Explanation:** `startupProbe` gives the app up to ~150 seconds (`30 × 5s`) to boot before liveness/readiness take over. These numbers are not SLAs or universal recommendations; measure actual startup distributions, especially for large Java classpaths.

Never make liveness depend directly on RDS/OSS. If DB slows down, restarting every Pod triggers a **restart storm** worsening the outage. Readiness may reflect critical dependencies, provided probes stay lightweight and avoid fake fail-open responses.

## 16. Running Yet Not Ready: Do Not Confuse with `CrashLoopBackOff`

A Pod showing `Running` yet **`READY 0/1`**:

- Process is alive.
- Liveness may pass.
- Readiness probe is failing or container isn't ready yet.

This is not `CrashLoopBackOff`. Inspect:

~~~bash
kubectl -n checkout describe pod <pod-name>
kubectl -n checkout get endpointslices
kubectl -n checkout get service checkout-api
kubectl -n checkout logs <pod-name> -c checkout-api --tail=100
~~~

If readiness targets the wrong port/path or the app binds localhost, the Pod stays `0/1 Ready` even though logs say `Started checkout-api`. Verify Spring `server.port`, actuator endpoints, readiness config, TLS, and health logic.

Watch out: **`containerPort` metadata does not open ports or change Spring Boot's `server.port`**.

## 17. Image Pull Failures: `ErrImagePull` and `ImagePullBackOff`

### 17.1. Classify Accurately from Events

Sample messages:

~~~text
Failed to pull image "...": not found
Failed to pull image "...": manifest unknown
pull access denied
unauthorized: authentication required
denied: requested access to the resource is denied
dial tcp: lookup ... no such host
i/o timeout
x509: certificate signed by unknown authority
toomanyrequests: rate limit exceeded
no matching manifest for linux/arm64
~~~

**`ErrImagePull`** is the initial pull failure; **`ImagePullBackOff`** is kubelet waiting before the next attempt. Never delete Pods in a loop to force faster retries—that repeats errors and risks registry rate limits.

### 17.2. Verify the Image Reference

~~~bash
kubectl -n checkout get deployment checkout-api \
  -o jsonpath='{.spec.template.spec.containers[*].image}'

kubectl -n checkout describe pod <pod-name>
~~~

Cross-check:

- Registry domain matches edition and instance.
- Namespace/repository spelling.
- Tag pushed or digest exists.
- Exact **`@sha256`** manifest/index digest.
- Image CPU architecture matches ECS nodes.
- Registry permissions and retention rules didn't purge the deployed image.

Format examples:

~~~text
<actual-registry-domain>/learning/checkout-api:1.4.2-gabcdef123456
<actual-registry-domain>/learning/checkout-api@sha256:<real-digest>
~~~

These placeholders **are not live URLs**; copy exact domains from your ACR console.

## 18. ACR: Personal/Enterprise, Domains, and Access Paths

### 18.1. Never Guess Registry Domains

| ACR Edition | Example Domain Pattern | Verify |
|---|---|---|
| Enterprise Edition | `my-registry.cn-hangzhou.cr.aliyuncs.com` | Instance domain and endpoint access |
| Newer Personal Edition | `crpi-xxxx.cn-hangzhou.personal.cr.aliyuncs.com` | Exact domain shown in console |
| Legacy Personal Edition | `registry.cn-hangzhou.aliyuncs.com` | Exact instance domain |
| Custom domain | Per organization config | DNS, TLS, and routes |

Examples use China (Hangzhou) for illustration. Always pull real registry domains, regions, and access endpoints from **ACR Instance/Repository Access Credentials**.

A Pod using the wrong domain gets **`no such host`** or connects to an unrelated registry, returning **`404`/`denied`**.

### 18.2. Public Endpoints vs VPC Endpoints

Within the same region/VPC, ACR supports private/VPC endpoints per edition; runners or nodes in separate networks must check public Internet, cross-region, or cross-account rules against live configs.

Before modifying:

- Can ECS nodes resolve the registry DNS?
- Do Security Groups, NACLs, VPC routes, and NAT permit the path?
- Does the registry instance enforce network ACLs/allowlists?
- Do Private DNS records or proxies hijack routing?
- Does an egress firewall block 443/TLS?
- If cross-region, are private/cross-region channels supported and authorized?
- Is a hardcoded registry IP used instead of a domain?

**Never switch repositories to public/anonymous or open `0.0.0.0/0`** to "make testing easy." Fix routing and scoped permissions.

## 19. ACR Authentication: `imagePullSecret` and Credential Helpers

### 19.1. Using Kubernetes `imagePullSecrets`

Private repositories require valid pull credentials. Pod specs may reference:

~~~yaml
spec:
  imagePullSecrets:
    - name: acr-pull
  containers:
    - name: checkout-api
      image: my-registry.cn-hangzhou.cr.aliyuncs.com/learning/checkout-api:1.4.2
~~~

Inspect **metadata only**:

~~~bash
kubectl -n checkout get secret acr-pull
kubectl -n checkout get serviceaccount default -o yaml
kubectl -n checkout describe pod <pod-name>
~~~

Notes:

- The Secret must live in the **exact same namespace as the Pod**.
- **`kubernetes.io/dockerconfigjson`** is standard for private registries.
- Registry domain inside the auth config must match the pull domain.
- Credentials must be unexpired with pull rights to the repository.
- Check which `ServiceAccount` the Pod uses and whether `imagePullSecrets` are bound there.
- Push-capable tokens should not be granted to runtime Pods.

**Never run `kubectl get secret -o yaml` to paste secrets into team chats**: Base64 in Secrets is encoding, not encryption. Follow control-plane RBAC and secret management standards.

### 19.2. Credential-Free Pull Add-On on ACK

Alibaba Cloud provides **`aliyun-acr-credential-helper`** for supported ACR setups. It retrieves **temporary credentials**, manages Kubernetes Secrets, and binds them to ServiceAccounts so operators avoid static registry passwords.

**Critical limits per 2026 documentation:**

- Supports **ACR Enterprise Edition** under documented conditions.
- For **Personal Edition**, credential-free pulling supports only **instances created on or before September 8, 2024**; newer Personal instances require alternative auth per current docs.
- Cross-account/cross-region pulls need dedicated RAM role, network, and add-on configuration.
- Add-on name, managed/self-managed mode, and ACK version must match docs.

Therefore, **never recommend installing the credential helper as a universal fix for every Personal Edition**. Verify ACR edition, instance creation date, ACK version, and add-on settings first.

[ACK `aliyun-acr-credential-helper` docs](https://www.alibabacloud.com/help/en/ack/product-overview/aliyun-acr-credential-helper) and [Same-account credential-free pulling](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/non-secret-pulling-container-image).

### 19.3. Separating Authentication from Authorization Errors

- **401 Unauthorized:** missing, wrong, or rejected credentials.
- **403 Forbidden/denied:** credentials may be valid yet lack repository permission, or registry/network policy denied access.
- **404 Manifest unknown:** image/tag/digest missing, or hidden by permission boundaries on private repos.
- **TLS handshake/x509:** broken TLS trust or CA/certificate mismatch.
- **DNS timeout:** node cannot reach registry—not necessarily a credential bug.

HTTP codes are initial clues; private registries sometimes normalize error messages to avoid leaking private repo existence.

## 20. Checking Network and DNS for Image Pulls

### 20.1. Where Must You Test From?

Images are pulled by the container runtime on the **ECS node** (or runtime backend), not from inside the crashed `checkout-api` Pod. Running DNS/`curl` inside another app Pod is **indirect only** and does not prove the node can pull.

On ACK managed clusters:

- Identify the node where the Pod is scheduled.
- Check VPC/vSwitch/AZ and egress paths.
- Read pull errors from Pod Events and kubelet/container runtime diagnostics.
- Use audited, authorized procedures if node access is needed.
- For ECI/serverless workloads, networking and image pull identities differ—follow ECI docs rather than applying ECS node steps mechanically.

### 20.2. Failure Branches

| Event | Verify | Avoid Doing |
|---|---|---|
| `lookup registry: no such host` | Domain, DNS resolver, VPC DNS | Blindly swapping credentials |
| `i/o timeout` | Routes, NAT, registry ACL, SG, proxies | Opening Internet access cluster-wide |
| `x509 unknown authority` | Trust chain, proxy inspection, TLS certs | Disabling TLS verification |
| `connection refused` | Endpoint/port/proxy/route | Mass-deleting Pods |
| `no matching manifest` | CPU architecture and multi-arch index | Widening ACR permissions |
| `rate limit exceeded` | Docker Hub/registry rate quotas | Infinite retries |
| `failed to unpack/ENOSPC` | Node disk/`imageFS` full | Tweaking RAM credentials |
| `permission denied` | ACR repository policy and principal | Granting `AdministratorAccess` |

### 20.3. When Node Image Cache/Disk Fills Up

Some pull errors occur during **image unpacking** or layer writes rather than HTTP downloads:

- `DiskPressure`.
- Low space on `ImageFS`.
- Container runtime filesystem errors.
- Exhausted inodes or ephemeral storage.

Inspect Node Conditions and runtime diagnostics. **Never wipe all container images on production nodes**, which triggers a pull storm, disrupts running workloads, and worsens outages.

## 21. Image Tags/Digests, Architecture, and Pull Policies

### 21.1. `ImagePullPolicy`

| Value | General Behavior | Risk |
|---|---|---|
| `Always` | Kubelet contacts registry per runtime semantics on start | Increases registry dependency on restarts |
| `IfNotPresent` | Pulls only if image is missing locally | Mutable tags may retain stale cached images |
| `Never` | Never pulls from registry | Pod fails if image absent locally |

Kubernetes assigns default `imagePullPolicy` from the tag/digest when an object is **created**, and does not always update it automatically if you later edit the tag. **Declare it explicitly** to avoid surprises.

**Pinning images by digest** locks exact artifact contents and protects against overwritten mutable tags. Still, if retention deletes the digest or permissions break, new Pods fail to pull.

### 21.2. Multi-Platform Images

An image built on an ARM64 laptop will not run on AMD64 ACK nodes; conversely, an `amd64`-only manifest will not run on `arm64`.

Check from an authorized build machine using Docker Buildx:

~~~bash
docker buildx imagetools inspect <full-image-reference>
~~~

This runs on a local/CI tool host, not via `kubectl`. Multi-arch images involve an OCI index digest plus per-platform digests; never grab an arbitrary platform digest instead of the index without checking.

### 21.3. Tag Exists Yet Pod Pull Fails

Check:

1. Exact tag in the right ACR **instance**, region, namespace/repo.
2. Node permission to read the private repository.
3. Network reachability to the registry endpoint.
4. Manifest matches node CPU architecture.
5. Image wasn't purged by lifecycle/retention rules.
6. Image signing/admission policy (if enabled) didn't block post-pull.
7. Container runtime has enough disk to unpack.

## 22. CrashLoop and ImagePull After Rolling Updates

A Deployment post-release may show healthy old Pods alongside failing `ImagePullBackOff` or `CrashLoopBackOff` new Pods. First compare the **old ReplicaSet vs new ReplicaSet**.

~~~bash
kubectl -n checkout get replicasets -o wide
kubectl -n checkout describe deployment checkout-api
kubectl -n checkout rollout status deployment/checkout-api
kubectl -n checkout rollout history deployment/checkout-api
~~~

Questions:

- Does the new image carry the exact tested digest?
- Do new resource requests/limits exceed capacity?
- Did new Helm values alter DB URLs, secrets, probes, or commands?
- Did an incompatible schema migration affect old Pods?
- Do **`maxUnavailable`/`maxSurge`** starve serving capacity during rollout?
- Are hard topology spread constraints blocking new Pods?
- Are enough old Pods still healthy to hold SLOs?

### 22.1. Never Roll Back Blindly

In an authorized environment, one command is:

~~~bash
# MUTATING ACTION - only after explicit approval
kubectl -n checkout rollout undo deployment/checkout-api
~~~

However, under **GitOps/Helm**, manual `kubectl` changes get reverted by controllers. Prefer reverting the Git commit/Helm release per process. Rolling back an image does not roll back RDS schemas or committed data—check compatibility first.

## 23. Symptom → Cause → Verification Table

| Symptom / Event | Common Cause | First Verification | Controlled Fix |
|---|---|---|---|
| `0/x Insufficient cpu` | Requests exceed allocatable | `describe` Pod/Node | Right-size or scale node pool |
| `0/x Insufficient memory` | No node has enough requested RAM | Allocated resources | Right-size / add memory/nodes |
| `Untolerated taint` | Pod lacks matching toleration | Node taints, Pod spec | Fix workload scheduling rules |
| `Node affinity mismatch` | Wrong selector or missing node labels | `get nodes --show-labels` | Fix labels/affinity with approval |
| `Pod anti-affinity conflict` | Unsatisfiable hard anti-affinity | Pod spec, eligible nodes | Add nodes or review policy |
| `Node NotReady` | Kubelet/ECS/network down | Node Conditions | Follow node runbook |
| `PVC unbound` | StorageClass/quota/topology | `describe` PVC | Fix storage provisioning; never wipe data |
| `FailedMount` | CSI, permissions, mount target | Pod Events, CSI | Fix volume/network/roles |
| `FailedCreatePodSandBox` | CNI/Pod IP/vSwitch | Events, Terway diagnostics | Add IPs/quotas or fix plugin |
| `CreateContainerConfigError` | Missing Secret/ConfigMap | Events, referenced names | Restore exact configuration |
| `CrashLoop` exit 1 | App/JAR/config/DB failure | `--previous` logs | Fix root cause |
| `CrashLoop OOMKilled` | Memory limit/pressure | Last State/metrics | Heap/headroom/resource tuning |
| `Liveness probe failed` | Probe starts too early or wrong path | Events, probe config | Add startup probe, tune thresholds |
| `Running` NotReady | Readiness/API dependency fails | `describe`, app health | Fix readiness/dependencies |
| `ErrImagePull: not found` | Wrong repo/tag/digest | ACR Image Versions | Push/reference valid artifact |
| `ErrImagePull: denied` | Auth/permission issue | `imagePullSecrets`/helper/RAM | Scoped pull access |
| Pull DNS timeout | Node cannot reach registry | VPC/DNS/routes | Fix network path |
| Pull `x509` | CA/cert/proxy mismatch | TLS diagnostics | Fix trust chain |
| `No matching manifest` | CPU architecture mismatch | Buildx platform inspect | Build image for matching platform |
| Unpack image `ENOSPC` | Node disk/`imageFS` full | Node `DiskPressure` | Reclaim/expand disk capacity |
| `Pod Evicted` | Node resource pressure | `describe` reason | Capacity/resource controls |

Treat Event text as an **initial hypothesis**, not a final verdict. For instance, a 403 can originate from registry IAM, IP allowlists, or proxy policies—confirm with data.

## 24. Layered Standard Operating Procedure (SOP)

### Phase 1 — Observe

1. Confirm cluster context, namespace, and user impact.
2. Identify owner Deployment/ReplicaSet/StatefulSet/Job.
3. Record Pod status, node name, image, UID, and timestamps.
4. Read Pod Events, Conditions, and resource requests/limits.
5. If container ever started, capture current/previous logs.
6. Diff recent GitOps/Helm, secret, and node pool changes.

### Phase 2 — Classify

~~~mermaid
flowchart LR
    A["Events + Pod state"] --> P{"Failure group"}
    P --> S["Scheduler / capacity"]
    P --> C["CNI / CSI / volume"]
    P --> I["Registry / image pull"]
    P --> R["Runtime / CrashLoop"]
    S --> T["Root-cause test"]
    C --> T
    I --> T
    R --> T
~~~

Tag confidence: `CONFIRMED`, `LIKELY`, `UNKNOWN`. Without evidence, never mark "Confirmed: out of RAM" merely because a Pod is Pending.

### Phase 3 — Minimal Change

Only after confirming the cause:

- Update Pod spec or node pool via reviewed GitOps/IaC.
- Fix image tag/digest and least-privilege credentials.
- Fix Secret references or permissions without printing contents.
- Tune probes/Java memory based on measurements.
- Fix storage/networking per runbook and quotas.
- If triggered by a new release, evaluate conditional rollback.

**Never use node reboots or deleting namespaces** as routine troubleshooting steps.

### Phase 4 — Verify

~~~bash
kubectl -n checkout rollout status deployment/checkout-api
kubectl -n checkout get pods -o wide
kubectl -n checkout get deployment checkout-api
kubectl -n checkout get events --sort-by=.metadata.creationTimestamp
~~~

Then confirm:

- All desired Pods are Ready and restart counts stopped climbing.
- New Pods run the expected image digest and architecture.
- ALB/Service reports Ready backends.
- E2E checkout test succeeds with a test idempotency key.
- RDS/OSS/queue connections work.
- HTTP 5xx, latency, and business SLIs recovered.
- No sibling errors across other AZs/namespaces from the same release.
- No new security gaps or unexpected cost spikes introduced.

## 25. Observing in ACK Console, SLS, and ARMS

### 25.1. ACK Console

In ACK Console:

1. Select exact **cluster/region**.
2. Go to Workloads → Pods, choose namespace and Pod.
3. Check status, containers, Events, and Logs.
4. For Pending, inspect Nodes/Node pools and scheduling.
5. For CrashLoop, check **last container logs** where supported.
6. For ImagePullBackOff, read the verbatim Event error.
7. For CSI/CNI, inspect `kube-system` component diagnostics per permissions.

Alibaba Cloud offers **Pod troubleshooting SOPs** and **Pod diagnostics** for certain cluster editions/versions. Automated summaries speed up triage, yet always verify before mutating production.

### 25.2. SLS and Centralized Logs

SLS/log stores retain logs past container recreation, critical for investigating vanished Pods. Configure:

- Workload, namespace, Pod UID, node, and image version metadata.
- Request correlation IDs / trace IDs.
- Appropriate retention and team-scoped access controls.
- Zero secrets, tokens, credit cards, or unneeded PII in logs.
- Alerts on spikes in restarts, `FailedScheduling`, and `ImagePull` errors.

### 25.3. ARMS / Prometheus / Event Center

Key metrics to watch:

| Metric | Reason |
|---|---|
| `kube_pod_status_phase` | Pending Pod ratio per namespace |
| `kube_pod_container_status_waiting_reason` | ImagePullBackOff / CrashLoop reasons |
| `kube_pod_container_status_restarts_total` | Restart rate |
| `kube_node_status_condition` | Node Ready / pressures |
| `kube_pod_container_resource_requests` | Scheduling demand |
| `container_memory_working_set_bytes` | Memory trends |
| `kube_deployment_status_replicas_available` | Remaining serving capacity |
| `kube_pod_status_unschedulable` | Unschedulable Pods |
| Image pull duration/errors | Registry reliability |
| Synthetic checkout success | Real user impact |

Exact metric names depend on exporter versions and labels; never assume every cluster exposes all of them. **`No data`** from a broken metrics pipeline must never be treated as **Healthy**.

## 26. Java/Spring Boot Readiness and Image Checklist

### 26.1. Pre-Release Image Checklist

- [ ] Java runtime matches compiled bytecode.
- [ ] Executable JAR at expected path/entrypoint.
- [ ] Image built by CI from an approved Git commit.
- [ ] Unique image tag or digest pinning, with retention for rollbacks.
- [ ] CPU architecture matches node pools.
- [ ] Non-root runtime user where feasible.
- [ ] No secrets baked into Dockerfile `ARG`/`ENV`/layers.
- [ ] Logs go to container stdout/stderr rather than disappearing into local files.
- [ ] Startup, readiness, and liveness probes tested.
- [ ] Resource requests/limits benchmarked.
- [ ] Network policies and DB/OSS permissions checked.
- [ ] ACR pull identity/region/VPC access tested from ACK.

### 26.2. Spring Boot Health Probes

Apps with Spring Boot Actuator and probes enabled support:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info
server:
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

Enabling endpoints is only step one: verify health groups, status mappings, network ports, and security rules. Never expose sensitive Actuator endpoints publicly.

### 26.3. Preventing Restart Storms When RDS Fails

If liveness depends on RDS and RDS experiences a 20-second failover:

1. Every Pod's liveness fails.
2. Kubelet restarts all Pods.
3. Every restarting Pod opens fresh Hikari pools simultaneously.
4. Recovering RDS gets hit by a connection storm, extending the outage.

Better design: liveness tracks process health; readiness gates traffic on essential dependencies; bounded retries, pools, and backoff protect the DB.

## 27. Notes on Live Edits and GitOps

When Argo CD, Flux, or Helm manages a Deployment:

- Live `kubectl` edits get reconciled back to Git state.
- Diff live objects, rendered manifests, and Git commits.
- Keep image/tag, resources, secret refs, probes, and topology rules in the source of truth.
- Approve PRs and use gradual/canary rollouts where appropriate.
- Monitor rollout and business metrics post-fix.

**Never hand-edit live ConfigMaps/Secrets** without knowing ownership and rotation mechanics; controllers may overwrite them or crash Pods simultaneously.

### 27.1. Do Not Delete Failing Pods to "Reset" Them

In a Deployment, deleting a Pod makes the ReplicaSet recreate a Pod with the **exact same broken spec**:

- Pending from affinity stays Pending.
- ImagePullBackOff from bad secrets still fails to pull.
- CrashLoop from bad JAR still crashes.

Deleting Pods also wipes `--previous` logs/events needed for triage. Recreate only after fixing the root cause or following a runbook test.

## 28. Hands-On Lab A — Pod Pending from `nodeSelector`

**Environment:** dedicated lab namespace in a test ACK cluster. Never use production. Account needs Deployment creation rights in the lab; verify quotas first.

### 28.1. Manifest Intentionally Inducing Pending

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: lab-pending
  namespace: troubleshooting-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: lab-pending
  template:
    metadata:
      labels:
        app: lab-pending
    spec:
      nodeSelector:
        course.example/role: node-that-does-not-exist
      containers:
        - name: web
          image: nginx:stable
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
~~~

Ensure no node accidentally carries this label. Once applied, the Pod enters Pending with a `FailedScheduling` selector mismatch.

**Read-only commands after approved creation:**

~~~bash
kubectl -n troubleshooting-lab get pods -o wide
kubectl -n troubleshooting-lab describe pod <lab-pod-name>
kubectl get nodes --show-labels
~~~

### 28.2. Fix

Update the lab Deployment so `nodeSelector` matches an authorized node pool, or remove `nodeSelector` if the lab allows. **Never attach fake labels to production nodes.** Verify the Pod schedules, reaches Running/Ready, and respects node isolation.

### 28.3. Report

Capture pre-fix events, node labels, manifest diff, time from Pending → Ready, and rationale for the chosen fix.

## 29. Hands-On Lab B — CrashLoopBackOff from Process Exit

### 29.1. Lab Manifest

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: lab-crash
  namespace: troubleshooting-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: lab-crash
  template:
    metadata:
      labels:
        app: lab-crash
    spec:
      containers:
        - name: crash-demo
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - "echo 'simulated startup failure'; exit 1"
          resources:
            requests:
              cpu: "20m"
              memory: "32Mi"
            limits:
              memory: "64Mi"
~~~

With a valid image/command and reachable registry, the container exits with code 1 and enters `CrashLoopBackOff`. If `ImagePullBackOff` occurs first due to registry access, that is a **different branch**—do not mark the CrashLoop lab done yet.

### 29.2. Diagnosis

~~~bash
kubectl -n troubleshooting-lab get pods
kubectl -n troubleshooting-lab describe pod <lab-crash-pod>
kubectl -n troubleshooting-lab logs <lab-crash-pod> \
  -c crash-demo --previous --tail=50
~~~

Record Last State Terminated, Exit Code, Restart Count, and the `simulated startup failure` log line.

### 29.3. Fix and Verify

Update the lab Deployment command to a long-running server/process, such as a sample HTTP server with health checks. Verify rollout reaches Ready. Never delete Pods just to "wipe" logs.

**Extension:** swap in a Spring Boot app missing its DB Secret in lab to contrast exit code 1 against `CreateContainerConfigError` and pinpoint error sources.

## 30. Hands-On Lab C — ImagePullBackOff from Bad Tag

### 30.1. Lab Manifest

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: lab-imagepull
  namespace: troubleshooting-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: lab-imagepull
  template:
    metadata:
      labels:
        app: lab-imagepull
    spec:
      containers:
        - name: web
          image: my-registry.example.invalid/learning/checkout-api:tag-that-does-not-exist
          resources:
            requests:
              cpu: "50m"
              memory: "64Mi"
~~~

`example.invalid` is reserved for documentation and intentionally nonexistent, so the actual error will be DNS failure rather than strictly `manifest unknown`. To isolate a missing tag specifically, use an **authorized lab ACR repository** with an unpublished tag—never a production repo.

### 30.2. Diagnosis

~~~bash
kubectl -n troubleshooting-lab get pods
kubectl -n troubleshooting-lab describe pod <lab-imagepull-pod>
kubectl -n troubleshooting-lab get deploy lab-imagepull \
  -o jsonpath='{.spec.template.spec.containers[*].image}'
~~~

Capture the original `Failed to pull image` Event and classify DNS/auth/authorization/tag.

### 30.3. Fix

Switch to a verified image reference from the lab ACR or org-approved public registry. For private repos, configure least-privilege pull permissions and check helper/Secret per edition. Confirm Pod Ready and actual image digest.

**Never make a repository public just to pass the lab.**

## 31. Hands-On Lab D — Resource Requests and OOM

### 31.1. Scheduler vs Runtime

Separate two scenarios:

**Scenario 1: Insufficient memory.** Pod requests 8 GiB while every cluster node has < 8 GiB allocatable; the scheduler cannot place the Pod.

**Scenario 2: `OOMKilled`.** Pod requests 512 MiB with limit 1 GiB; app exceeds 1 GiB per cgroup and gets terminated, entering `CrashLoopBackOff`.

These fail at **different lifecycle stages**: one pre-schedule, one post-start.

### 31.2. Analysis

- Compute allocatable minus allocated requests.
- Read Node Conditions and Pod resource specs.
- Confirm Last State and `OOMKilled` reason where applicable.
- Compare memory history against JVM heap/native allocations.
- Recommend right-sizing or app optimizations rather than raising limits infinitely.

For Java, tune `MaxRAMPercentage` so **`heap + native memory < container limit`** under simulated load. Record findings and ECS node cost implications.

## 32. Incident Runbook Template

~~~yaml
incident:
  id: ACK-INCIDENT-LAB-001
  cluster: ack-lab
  namespace: checkout
  workload: checkout-api
  symptom: ImagePullBackOff
  firstObservedUtc: "2026-11-29T08:00:00Z"
  businessImpact:
    checkoutSuccessRate: unknown
    availableReplicas: 1
    desiredReplicas: 2
  observations:
    eventReason: Failed
    eventMessage: "image pull denied - illustrative"
    previousContainerLogsAvailable: false
  hypotheses:
    - wrongRegistryCredentials
    - missingRepositoryPullPermission
    - registryEndpointMismatch
  rootCause: NOT_YET_CONFIRMED
  containment: "Keep healthy old replicas; do not delete working pods"
  repair:
    owner: platform
    proposed: "Review scoped ACR pull credentials and image reference"
    approved: false
  validation:
    newPodsReady: false
    businessSmokeTest: NOT_RUN
    restartRateStable: UNKNOWN
  outcome: INVESTIGATING
  notes: "Synthetic template only; redact any private values"
~~~

In real incidents, update conditions, timestamps, and evidence step by step. Never set **`rootCause: CONFIRMED`** based solely on one generic Event.

### 32.1. Postmortem Template

1. **Impact:** affected user journeys and duration.
2. **Detection:** how alerts/probes spotted it.
3. **Timeline:** Pod/Node events, releases, edits.
4. **Evidence:** status/reasons, previous logs, config diffs.
5. **Root cause:** proven mechanism, no guesses.
6. **Contributing factors:** missing alerts, overly broad permissions, tight capacity, etc.
7. **Mitigation:** actions taken and why they were safe.
8. **Validation:** Ready Pods, business tests, SLIs.
9. **Prevention:** CI gates, quotas, probes, registry credential policies.
10. **Owners and due dates** per action item.

## 33. Guardrails and Actions to Avoid

| Panic Action | Why It Is Dangerous | Better Alternative |
|---|---|---|
| Deleting all failing Pods | Destroys logs and recreates identical failures | Read Events/logs, fix spec |
| Rebooting all ECS nodes | Disrupts healthy workloads | Diagnose specific nodes by AZ/role |
| Opening Security Groups to `0.0.0.0/0` | Expands attack surface | Fix exact route/port/principal |
| Making ACR repositories public | Exposes private artifacts | Least-privilege pull credentials |
| Pasting `dockerconfigjson` into tickets | Base64 is trivially decoded | Share redacted metadata only |
| Granting `AdministratorAccess` for pulls | Excessive privileges | Read-only repository pull permissions |
| Disabling TLS verification for registry | Drops transport security | Fix CA/trust/endpoint |
| Slashing requests near zero | Triggers node overcommit and evictions | Right-size from metrics |
| Raising memory limits endlessly | Risks node `MemoryPressure` and high cost | JVM profiling, right-sizing |
| Deleting PVCs on mount failures | Risks permanent data loss | Diagnose CSI/PV/StorageClass |
| Force-deleting Pods/Nodes | Risks data corruption or split-brain | Follow owner/runbook |
| Permanently disabling liveness | Hides wedged processes | Fix startup/probe thresholds |
| Rolling back image ignoring DB | Breaks schema compatibility | App/data compatibility review |
| Pruning images across all nodes | Causes pull storms and cache misses | Fix storage pressure locally |
| Skipping business SLI checks after Ready | Users can still fail | Synthetic E2E, ALB metrics |

## 34. Pre-Production Preventive Controls

### 34.1. Builds and Registries

- CI tests Java/JAR and targets exact CPU architectures.
- Image scanning, SBOM, and immutable tags/digests per policy.
- Preflight ACR pull test from equivalent cluster/namespace.
- Credential helpers or pull Secrets managed per edition with rotation.
- Image retention keeps rollback versions available.
- Never rely on **`latest`** in production.
- Monitor registry DNS/network/TLS with an escalation runbook.

### 34.2. Scheduling and Capacity

- Resource requests/limits backed by benchmarks.
- Multi-AZ node pools, topology spread, and headroom.
- Audit taints/labels whenever changing node pools.
- Monitor ECS quotas, vSwitch IPs/ENIs, and autoscalers.
- Match PVCs/StorageClasses to zones and restore policies.
- Validate `ResourceQuota`/`LimitRange` against real Helm charts.
- Phased rollouts with `maxSurge`/`maxUnavailable` fitting capacity.

### 34.3. Application and Observability

- Load-test Spring Boot startup, liveness, and readiness.
- DB connection retries/timeouts and idempotency.
- Validate Secrets/ConfigMaps pre-rollout.
- Centralize logs so dead container output survives.
- Alert on `FailedScheduling`, `CrashLoopBackOff`, `ImagePullBackOff`, `OOMKilled`.
- Synthetic checkout/API checks and per-AZ business SLIs.
- Documented GitOps and DB migration rollback runbooks.

## 35. Short On-Call Decision Table

| Observation | Next Step |
|---|---|
| `PodScheduled=False`, `FailedScheduling` | Check requests, affinity/taints, quotas/node capacity |
| Pod Pending yet assigned a Node, `FailedMount` | Check PVC/CSI/mounts/network |
| Pod scheduled, sandbox failed | Check Terway/CNI/vSwitch IPs/ENIs |
| No Pod object, ReplicaSet `FailedCreate` | Check `ResourceQuota`/admission |
| Container never ran, pull failed | Check Events + ACR ref/auth/network |
| Container ran, `CrashLoopBackOff` | Check `--previous` logs + Last State |
| ExitCode 137 + `OOMKilled` | Check cgroup/node memory and JVM sizing |
| Liveness failed, slow startup | Check `startupProbe` and thresholds |
| Container Running, `0/1 Ready` | Check readiness, port, dependencies |
| Pod Ready yet checkout fails | Check ALB/Service, RDS, auth, and business SLIs |
| Only new ReplicaSet fails post-deploy | Diff image/config/probes/resources and check rollback |

## 36. Self-Check Questions

1. How does Pod phase `Pending` differ from container reason `ImagePullBackOff`?
2. Why does Pod `Pending` not always mean out of CPU?
3. Does the scheduler evaluate live CPU usage or resource requests?
4. If a Pod's CPU request exceeds every node's allocatable CPU, should you set request to 0?
5. How do `nodeSelector` mismatch and untolerated taint differ?
6. When can hard pod anti-affinity leave a Pod Pending?
7. Does a `PodDisruptionBudget` get a Pending Pod scheduled?
8. Why can an unbound PVC leave a Pod Pending?
9. At what stage does `FailedCreatePodSandBox` differ from `FailedScheduling`?
10. On Terway, what symptom occurs when vSwitch IPs run out?
11. Why check ReplicaSet Events when no Pod object exists?
12. When should you run `kubectl logs --previous`?
13. Does ExitCode 137 always mean `OOMKilled`?
14. In Spring Boot, which errors point to a wrong executable JAR/path?
15. Does a missing Secret produce `CreateContainerConfigError` or `CrashLoopBackOff`?
16. Why can a liveness probe hitting RDS directly trigger a restart storm?
17. How do `startupProbe`, `readinessProbe`, and `livenessProbe` differ?
18. Is `Running 0/1 Ready` the same as `CrashLoopBackOff`?
19. How do `ErrImagePull` and `ImagePullBackOff` differ?
20. Why must you confirm ACR edition, instance, and domain before fixing credentials?
21. Do newly created ACR Personal Edition instances use the same credential-free helper mechanism as older ones?
22. Is a Base64-encoded Kubernetes Secret safe to share publicly?
23. Should `x509` pull errors be fixed by disabling TLS verification?
24. Why doesn't a DNS test inside another Pod prove nodes can pull images?
25. How do `ImagePullPolicy` `IfNotPresent` vs `Always` interact with mutable tags?
26. Why can new Pods fail to pull post-rollout while old Pods keep running?
27. Under GitOps, what happens to manual `kubectl set image` edits?
28. Why doesn't deleting Pods repeatedly fix a bad image tag?
29. After fixing a CrashLoop, why still verify business SLIs once Pods are Ready?
30. Which fields must be redacted in incident reports?

## 37. Conclusion

For Java/Spring Boot apps on Alibaba Cloud ACK, the three symptoms **`Pending`**, **`CrashLoopBackOff`**, and **`ImagePullBackOff`** demand **three distinct analytical branches**:

- **`Pending`:** start with scheduling, resource requests, node readiness, affinity/taints, PVCs, and network sandboxes.
- **`CrashLoopBackOff`:** start with container Last State, exit codes, `--previous` logs, JVM/configs/DB, and probes.
- **`ImagePullBackOff`:** start with Events, image references, ACR edition/permissions, registry DNS/TLS/networking, and CPU architecture.

Reliable operations never mean blindly restarting things; they follow **observe → classify → prove root cause → minimal change → verify rollout and user experience**. If one layer is fixed while SLIs stay degraded, the incident is not yet resolved.

## References

1. [Alibaba Cloud ACK — Pod troubleshooting SOP](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/support/pod-troubleshooting): `FailedScheduling`, image pulls, runtime, and networking.
2. [Alibaba Cloud ACK — Pod troubleshooting (user guide)](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/pod-troubleshooting-1): Events and root-cause branching.
3. [Alibaba Cloud ACK — Pod diagnostics](https://www.alibabacloud.com/help/en/ack/serverless-kubernetes/user-guide/pod-diagnostics-1): automated diagnostics and limits.
4. [Alibaba Cloud ACK — Node troubleshooting](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/support/node-troubleshooting): NotReady, pressures, and resource allocation.
5. [Alibaba Cloud ACK — Storage troubleshooting](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/storage-troubleshooting-1): PVCs/CSI, disk/NAS/OSS volumes.
6. [Alibaba Cloud ACK — Component troubleshooting](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/support/component-troubleshooting): scheduling/CNI/Terway vSwitch IPs.
7. [Alibaba Cloud ACK — aliyun-acr-credential-helper](https://www.alibabacloud.com/help/en/ack/product-overview/aliyun-acr-credential-helper): ACR support by edition and creation date.
8. [Alibaba Cloud ACK — Pull ACR Enterprise images with credential-free add-on](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/non-secret-pulling-container-image): managed credential flow.
9. [Alibaba Cloud ACR — Cross-account credential helper](https://www.alibabacloud.com/help/en/acr/user-guide/use-secret-free-components-to-pull-images-across-accounts): cross-account networking and permissions.
10. [Alibaba Cloud ACK — Schedule by node pool labels](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/schedule-an-application-pod-to-a-specific-node-pool): labels/affinity.
11. [Kubernetes — Debug Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-pods/): Pods/Events/phases.
12. [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/): logs, exec, debugging.
13. [Kubernetes — Pod lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): phases, container states, and restarts.
14. [Kubernetes — Assign Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/): `nodeSelector`, affinity, taints.
15. [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests/limits.
16. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): `imagePullPolicy`, `imagePullSecrets`, and manifests.
17. [Kubernetes — Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): probe semantics.
18. [Spring Boot — Kubernetes probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes): readiness and liveness.
