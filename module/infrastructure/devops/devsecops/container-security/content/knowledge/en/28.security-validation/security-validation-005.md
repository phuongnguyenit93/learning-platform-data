# Testing Resource Limits and Neighbor Workload Impact

## 1. Why Are Resource Limits a Security Control?

Containers are isolated using namespaces, cgroups, capabilities, and runtime mechanisms, yet many workloads still **share physical CPUs, node memory, filesystems, storage devices, and networks**. A buggy application, untrusted dependency, or expensive request can exhaust resources and impact other services without reading a Secret, escaping the container, or gaining root privileges. This is the risk family of **denial of service (DoS), resource exhaustion, and noisy neighbors**.

Real-world examples:

- A Pod parsing JSON without depth or size limits spikes CPU and memory; another Pod on the same node experiences increased latency.
- A container with an overly tight CPU limit suffers constant **throttling**, causing readiness/liveness probes to fail even though the node is not saturated.
- An app writes excessive logs or temp files to the writable layer/`emptyDir`, triggering node ephemeral storage shortage and kubelet eviction.
- A task spawns too many processes/threads, exhausting the PID cgroup or node PID pressure and preventing neighboring workloads from spawning new processes.
- Two Pods contend for I/O on the same disk/PVC backend even though both declare valid CPU/memory requests and limits.
- A service sets a tiny memory request with a high limit, causing the scheduler to pack many workloads onto one node; when Pods simultaneously increase RAM usage, node pressure and eviction occur.
- An HPA scales out replicas during high CPU utilization, yet namespace `ResourceQuota` or node capacity runs out; autoscaling itself does not guarantee neighbor protection.

The lesson **"Testing Resource Limits and Neighbor Workload Impact"** belongs to the **Security Validation** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. It links minimal image design, CVEs/SBOMs, Pod/Kubernetes policies, runtime monitoring, and incident response to one critical question: **To what extent does a malfunctioning or load-spiking workload within permitted bounds degrade neighboring workloads?**

### Learning Outcomes

After this lesson, learners can:

1. Distinguish **request**, **limit**, **quota**, **QoS**, **throttling**, **OOMKilled**, **node-pressure eviction**, and **noisy-neighbor contention**.
2. Identify resources actually governed by cgroups versus those needing separate controls: CPU, memory, PIDs, ephemeral storage, I/O, and network.
3. Read relevant metadata and metrics in **Docker Engine, cgroup v1/v2, and Kubernetes** without modifying host cgroups.
4. Design experiments with **baseline, protected neighbor, bounded contender, guardrails, stop conditions, evidence**, and repeatability.
5. Validate **ResourceQuota, LimitRange, securityContext, podAffinity, and requests/limits** via both positive and negative tests.
6. Collect CPU throttling, memory events, Pod restarts/OOM/evictions, p95 latency, and error rates while avoiding over-inference from a single metric.
7. Practice offline, Docker, and staging Kubernetes labs with low time and resource caps.
8. Make GO/HOLD/ROLLBACK decisions and draft runbooks when tests uncover cross-impact or lost telemetry coverage.

**Safety boundaries:** Perform labs only on an **explicitly authorized** Docker machine or staging cluster and dedicated namespace. **Never** run unbounded `stress-ng`, fork bombs, RAM allocations to OOM, disk filling, network floods, or resource attacks on production. Never create `privileged`/`hostPID`/`hostNetwork`/`hostPath` Pods, mount Docker/containerd sockets into Pods, or raise quotas/node capacity just to make a negative test PASS. Active load experiments use only **low CPU, short durations, bounded resources, and synthetic data**.

## 2. Threat Model and Blast-Radius Boundaries

~~~mermaid
flowchart TD
    IN["Abnormal input or job"] --> A["Container A: contender"]
    A --> CPU["CPU shares, quota, run queue"]
    A --> MEM["Node memory, page cache, swap"]
    A --> IO["Shared disk/CSI IOPS and latency"]
    A --> PID["PID/process/thread slots"]
    A --> NET["CNI/network bandwidth, conntrack"]
    CPU --> B["Container B: protected neighbor"]
    MEM --> B
    IO --> B
    PID --> B
    NET --> B
    RULE["cgroups, kubelet, quota, scheduling, policies"] --> CPU
    RULE --> MEM
    RULE --> PID
    OBS["Metrics, logs, events, probes"] --> DEC["Guardrails, containment, rollback"]
    B --> OBS
~~~

A validation workflow must specify:

- **Contender:** The workload capable of increasing resource usage, with an owner, identity, resource contract, and stop mechanism.
- **Protected neighbor:** The service being protected, with an SLI/SLO and pre-test baseline.
- **Shared boundary:** Same node CPU/memory, same filesystem/storage class, same CNI/network link, or merely the same namespace?
- **Resource budget:** Concrete caps on the contender and namespace quota, plus max duration/concurrency limits.
- **Impact:** Changes in p95/p99, error rate, throughput, readiness, restarts, OOM events, CPU throttling, and storage latency.
- **Containment:** Procedure to terminate the Job, stop a canary, scale down, or isolate per approved permissions.
- **Evidence:** Node, Pod UID, container ID, image digest, pre/post configs, event timestamps, metric sources, and confidence.

**Same namespace does not mean same node.** Conversely, two Pods on the same node may not share the same volume/disk backend. A noisy-neighbor test must **confirm the exact shared resource domain** before interpreting results.

## 3. Classifying Controls by Resource Type

| Resource | Docker / Linux | Kubernetes | Control Limitations |
| --- | --- | --- | --- |
| **CPU** | cgroup CPU quota/period, weight/shares, cpuset if configured | `requests.cpu`, `limits.cpu`, node scheduler | CPU limit can throttle; request does not dedicate a physical core |
| **Memory** | Memory cgroup limit/usage/events, OOM | `requests.memory`, `limits.memory`, kubelet eviction | Request is a scheduling signal, not a hard memory reservation |
| **PIDs/threads** | `pids.max`, Docker `--pids-limit` | Kubelet node-level `podPidsLimit` (if configured), PID pressure | No portable standard `resources.limits.pids` field in PodSpec across all clusters |
| **Local ephemeral storage** | Writable layer/logs/volumes, disk accounting | `requests/limits.ephemeral-storage`, `emptyDir.sizeLimit`, eviction | Collection/enforcement depends on kubelet/filesystem; not an IOPS throttle |
| **tmpfs / memory `emptyDir`** | tmpfs size, memory accounting | `emptyDir.medium: Memory` and `sizeLimit` | Charged against memory, not protected by ephemeral-storage disk limits |
| **Persistent volume I/O** | Storage backend, cgroup IO controllers if supported | CSI, storage class, vendor QoS/IOPS policy | No portable Pod-level IOPS cap via `resources.limits` alone |
| **Network bandwidth** | QoS/shaping per runtime/CNI/host | CNI features, traffic shaping/provider | NetworkPolicy controls allowed flows, not throughput caps |
| **File descriptors** | `ulimit`/`nofile`, process resource limits | Node/runtime/default process limits | No single standard Pod resource limit for all FDs |
| **GPU/device** | Device controllers and provider hooks | Extended resources / Device Plugin / DRA | Requires driver/provider support; does not isolate CPU/RAM/IO |
| **Replicas/concurrency** | App/queue policies, worker pools | HPA, KEDA, deployment replicas, pod quotas | Scaling can increase total resource contention |

**Principle:** Hard limits on certain resources **do not equal cross-tenant performance isolation**. CPU quota caps total container CPU time, yet latency can still spike due to cache contention, shared I/O, NUMA, IRQs, kernel resources, or application-layer saturation.

### 3.1. Distinguishing Resource Requirements from Security Privileges

A Pod with **`runAsNonRoot: true`**, **`allowPrivilegeEscalation: false`**, **`capabilities.drop: ALL`**, and **`seccompProfile: RuntimeDefault`** can still consume CPU/RAM up to its limit or issue high request volumes within permitted bounds. Conversely, a container without RAM limits is an availability risk even with a clean CVE scan.

Security validation requires **least privilege**, **resource containment**, and **service resilience**; scanners and attestations do not directly verify noisy-neighbor behavior.

## 4. CPU: Request, Limit, Throttling, and Execution Rights

### 4.1. Requests Guide Scheduling; Limits Cap Usage

Given a container configuration:

~~~yaml
resources:
  requests:
    cpu: 50m
    memory: 64Mi
  limits:
    cpu: 200m
    memory: 128Mi
~~~

- **50m CPU** = 0.05 CPU units used by the scheduler to place the Pod and typically influencing CPU share weights during contention.
- **200m CPU** = CPU time cap equivalent to 0.2 CPU units on average across Linux CFS bandwidth control quota periods when enforced. It does **not** mean the process always runs on 0.2 dedicated cores or receives latency guarantees.
- If the process bursts and exhausts its period quota, it gets **throttled** until the next period, delaying requests and probes.
- A CPU request is not a **dedicated physical reservation**; on the same node, Kubernetes uses requests for schedulability and CPU shares/weights.
- If **CPU limit is omitted**, the container can use spare CPU depending on cgroups/node policy, though physical node capacity and sharing mechanisms still apply.

### 4.2. Throttling Differs from OOM

**CPU throttling** slows a process down rather than killing the container directly. An app with an overly small CPU limit can time out and be restarted by its liveness probe, misleading investigators into suspecting OOM.

**Exceeding memory limits** can trigger cgroup OOM kills on the process/container or allocator failures depending on workload/kernel; Kubernetes typically reports **OOMKilled** when killed for memory limits. Meanwhile, node memory pressure can cause kubelet to **evict** Pods per policy, sometimes affecting Pods that have not exceeded their own memory limits.

### 4.3. CPU Throttling Ratio Is Not a Universal SLO

Relevant counters:

- **nr_periods:** Number of CFS bandwidth periods observed.
- **nr_throttled:** Number of periods with throttling.
- **throttled_usec / throttled_time:** Total throttled duration, depending on cgroup version.
- **usage_usec:** Consumed CPU time (not wall-clock time).

A reference ratio is **delta(nr_throttled) / delta(nr_periods)** over a window. It describes the fraction of periods experiencing throttling, **does not equal the % of request latency degradation**, and misleads if read without intervals or across mixed cgroups. Set thresholds based on workload latency/throughput, burst patterns, and node capacity.

## 5. Memory: OOM, QoS, Eviction, and Cross-Impact

### 5.1. Memory Request Is Not a Hard Cap

With low `requests.memory`, the scheduler can pack many Pods onto one node because total requests still fit capacity. When all Pods simultaneously consume more than their requests, memory pressure occurs. Limits cap individual containers, yet shared memory state remains: page cache, kernel accounting, image/runtime overhead, and node/system daemons.

- **OOMKilled:** Container/process terminated by the OOM killer on memory limit or node OOM.
- **Evicted:** Kubelet actively terminates the Pod due to node pressure (memory, disk, inode, PID, or backing resources), with an associated reason/message.
- **CrashLoopBackOff:** Repeated restarts; inspect **Last State reason/exit code** rather than assuming OOM.
- **Container restart:** Can result from liveness failure, uncaught exceptions, or OOM; distinguish via `containerStatuses` and logs.

Never deliberately trigger OOM on a shared node just to verify alerts. Use **negative admission tests** exceeding LimitRange/Quota, paired with existing staging incident telemetry for OOM cases.

### 5.2. QoS Classes: Effectiveness and Limits

| QoS Class | Typical CPU/Memory Condition | Meaning Under Node Pressure |
| --- | --- | --- |
| **Guaranteed** | Every relevant container sets CPU and memory `request == limit` for both | Generally prioritized for protection during eviction; not invulnerable |
| **Burstable** | Sets CPU or memory request/limit, not meeting Guaranteed | Eligible for eviction based on usage vs. request and priority |
| **BestEffort** | No CPU/memory requests or limits set | Typically evicted first under node pressure |

QoS is a **resource management mechanism**, not a process reliability guarantee. **Guaranteed does not guarantee zero downtime, total OOM immunity, or absolute eviction protection.** Pod priority, requests/usage, node conditions, static/system daemons, and kubelet policies still apply.

**Kubernetes feature evolution:** Mechanisms like Memory QoS, swap behavior, and Pod-level resource allocation vary by cluster version/feature gates; inspect actual manifests, node cgroup drivers, and version-specific docs rather than extrapolating from one lab.

## 6. PIDs, Filesystems, I/O, and Networks: Often-Overlooked Limits

### 6.1. Process/Thread Pressure

An unbounded worker pool can spawn excessive threads; Linux typically accounts tasks/threads under the **pids cgroup**. Docker supports **`--pids-limit`** on compatible backends. Kubernetes provides kubelet **`podPidsLimit`** or node/runtime limits, but **lacks** a standard per-Pod **`resources.limits.pids`** field across all clusters.

**Do not test with fork bombs.** Inspect effective `pids.max` and admission/config settings; if PID saturation must be tested, use a dedicated environment with IR approval and strict bounds outside the scope of this lab.

### 6.2. Ephemeral Storage and Logs

Resources prone to causing node pressure:

- Container **writable image layers** (files created inside the instance filesystem).
- **Container logs** and node log rotation.
- Disk-backed **`emptyDir`** and other volumes counted by kubelet as local ephemeral storage.
- **Image layers/caches** and node system-level operations.
- **Inode exhaustion** from creating too many small files.

Kubernetes supports **`requests.ephemeral-storage`** and **`limits.ephemeral-storage`** subject to node/kubelet/filesystem accounting. **`emptyDir.sizeLimit`** adds a per-volume quota at the mechanism level; it does **not** prove I/O throttling or guarantee instant enforcement across every backend. **`emptyDir.medium: Memory`** consumes RAM and is governed by memory policy, not local disk quota.

Do not use labs to fill disks or create thousands of files. Instead, verify **admission**, volume `sizeLimit`, quotas, dashboards, and test cases that write only a tiny synthetic file.

### 6.3. I/O and Network Are Hard-to-Isolate Noisy Neighbors

A database Pod sharing a disk backend with a batch job can suffer latency spikes even while both obey CPU/memory limits. Pod storage resource limits **do not** automatically become IOPS caps. Similarly:

- NetworkPolicy **allows/blocks flows**, not bandwidth shaping.
- Bandwidth/I/O QoS depends on CNI, runtime, storage CSI, kernel, or provider support.
- Conntrack tables, NAT/proxies, filesystem page caches, inodes, device queues, and NICs are shared resources.
- `ResourceQuota` caps total **declared/admitted** resources in a namespace; it does not isolate I/O or guarantee Pod latency independence.

If your threat model covers high traffic/I/O pressure, use **dedicated node/storage pools, provider QoS policies, rate limits, and queue backpressure**—never simulate DDoS or disk saturation in a learning environment.

## 7. Cgroup v1/v2: Inspecting How Limits Are Enforced

### 7.1. CPU, Memory, and PIDs in Cgroup v2

In an environment supporting the **cgroup v2 unified hierarchy**, relevant files commonly include:

| File | Meaning |
| --- | --- |
| **`cpu.max`** | CPU quota/period, or **`max`** when quota is unlimited |
| **`cpu.weight`** | Relative CPU distribution weight |
| **`cpu.stat`** | CPU usage, throttled periods/time, and related counters |
| **`memory.max`** | Hard memory limit, or **`max`** |
| **`memory.current`** | Memory usage charged to the cgroup |
| **`memory.events`** | Counters for high/max/oom/oom_kill where available |
| **`memory.stat`** | Detailed memory accounting |
| **`pids.max`** | Task limit, or **`max`** |
| **`pids.current`** | Current number of tasks |
| **`io.stat`** | I/O accounting if supported by controller/driver |

These files represent the **cgroup namespace visible to the process**, not necessarily another Pod's cgroup. Names/counters depend on Linux/kernel/runtime; some cgroups are mounted read-only or hidden differently inside gVisor/VM sandboxes compared to `runc`.

### 7.2. Safe Read-Only Inspection in an Authorized Test Container

~~~bash
# Read-only from an authorized test container or runtime namespace.
if test -f /sys/fs/cgroup/cgroup.controllers; then
  echo "cgroup v2 detected"
  for f in cpu.max cpu.stat memory.max memory.current memory.events \
           pids.max pids.current; do
    if test -r "/sys/fs/cgroup/$f"; then
      printf '\n=== %s ===\n' "$f"
      cat "/sys/fs/cgroup/$f"
    fi
  done
else
  echo "cgroup v1, sandboxed view, or unavailable mount"
fi
~~~

This is strictly a **read-only diagnostic**. Never run **`echo`** into **`cpu.max`**, **`memory.max`**, or **`pids.max`** on hosts/Pods. Under cgroup v1, controllers use paths like **`cpu.cfs_quota_us` / `cpu.cfs_period_us`**, **`memory.limit_in_bytes`**, and **`pids.max`** under separate mounts; never look for v2 paths and falsely conclude limits are missing.

### 7.3. Caveats Needed to Interpret Counters

- Read **two timestamps** and take the delta before/after workload execution; cumulative absolute counters do not show test-specific impact.
- An increase in **`memory.events: oom_kill`** proves an OOM kill occurred in that counter's scope, not which exact process died without correlation.
- **`cpu.max`** is quota/period, not a directly readable "CPU utilization %."
- **`pids.max = max`** means the controller imposes no PID cap at that scope, not infinite system processes.
- Container sandboxes or cgroup namespaces may expose a different quota layer than node-level quotas.
- Cgroup metrics do not replace **Kubernetes Events, node conditions, SLI/SLO, and application logs**.

## 8. Kubernetes `ResourceQuota`, `LimitRange`, and Workload Policies

### 8.1. `ResourceQuota` Caps Namespace Budget

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: validation-budget-example
  namespace: validation-only
spec:
  hard:
    requests.cpu: "200m"
    limits.cpu: "300m"
    requests.memory: "128Mi"
    limits.memory: "256Mi"
    requests.ephemeral-storage: "64Mi"
    limits.ephemeral-storage: "128Mi"
    pods: "4"
~~~

**Illustrative manifest only**; do not blindly apply to a namespace named **`validation-only`**. For quota-controlled resources, admission may require containers to declare requests/limits or inherit defaults from a `LimitRange`. Quotas sum the declared values of quota-tracked objects, **not live usage**. Changing workloads/Jobs can hit admission rejection due to **quota exhausted** even when physical nodes have spare capacity.

### 8.2. `LimitRange` Sets Defaults and Enforces Min/Max

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: validation-container-range-example
  namespace: validation-only
spec:
  limits:
    - type: Container
      min:
        cpu: "10m"
        memory: "16Mi"
      max:
        cpu: "150m"
        memory: "128Mi"
      defaultRequest:
        cpu: "20m"
        memory: "32Mi"
      default:
        cpu: "100m"
        memory: "96Mi"
~~~

**`LimitRange` does not retroactively modify existing Pods**; it affects new requests/admissions per Kubernetes version behavior. Defaults prevent undeclared Pods, but do not replace **telemetry-driven sizing**. `ResourceQuota` and `LimitRange` protect different boundaries: one caps namespace totals, while the other constrains individual containers/Pods/resources by type.

### 8.3. Do Not Treat `LimitRange` as an SLO Guarantee

A namespace with valid `ResourceQuota`/`LimitRange` can still:

- Spawn many Pods with requests smaller than real usage, increasing CPU/memory contention.
- Set overly low CPU limits, causing throttling and failures even before quota runs out.
- Contend for disk IOPS, conntrack, or network bandwidth with other namespaces.
- Experience node-pressure eviction or interference from DaemonSets/system processes.
- Have sufficient requests yet fail to schedule due to node affinity, topology spread, taints/tolerations, or lack of capacity.

To validate **neighbor workload impact**, measure **neighbor SLIs before/during/after**, rather than checking only that admission PASSED.

## 9. Designing a Repeatable Noisy-Neighbor Experiment

### 9.1. Pre-Load Test Contract

~~~text
Case ID: RESOURCE-VALIDATION-005-DEMO
Environment: staging/lab cluster only
Protected neighbor: small HTTP sample service, baseline owner known
Contender: low-CPU bounded Python Job, no network/data dependency
Co-location: same Kubernetes node confirmed by nodeName/affinity
Resource budgets: contender CPU <=100m, memory <=64Mi, 1 Pod
Time box: max 12s CPU loop, activeDeadlineSeconds 35s
Namespace budget: ResourceQuota/LimitRange applied before Pods
Safety: non-root, no hostPath, no runtime socket, no secret token, no privileged
Measurements: neighbor p95 latency/error rate, Pod restarts, CPU/throttle, memory
Control: baseline without contender, then during load, then recovery
Abort: if protected neighbor unstable, unexpected Pod/node pressure, or owner requests stop
Evidence: Pod UIDs/containerIDs/node, image digest, manifests, metrics timestamps
Cleanup: delete only isolated lab Job/Pods/namespace after reviewing ownership
Decision: PASS/FAIL/INCONCLUSIVE with stated confidence; no assumed performance gain
~~~

**Important:** a load test lacking a **maximum duration**, **resource budget**, **owner**, or **stop condition** must never run on a shared cluster. All labs here use tiny caps, yet still require approval if staging is shared with others.

### 9.2. Experimental Method

1. **Preflight:** verify test environment, observability, node capacity, policies, and time sync.
2. **Baseline (A):** without contender, send sample requests from a steady source to the neighbor and record response times/errors; snapshot CPU/memory/node state.
3. **Controlled load (B):** run exactly one contender Job with low CPU and short duration; confirm **same node** as neighbor. Collect neighbor SLIs and resource metrics in the same window.
4. **Recovery (A'):** after contender finishes, repeat measurement samples; verify metrics and readiness return to baseline.
5. **Compare:** compute p95, 5xx/errors, restarts, throttle deltas, OOM/evictions, and CPU usage vs. requests. Never mark "PASS" when telemetry is missing or nodes mismatch.
6. **Repeat:** in a dedicated approved test environment, repeat multiple runs with the same configuration, and test realistic CPU quotas matching actual traffic.
7. **Decision:** is there sufficient evidence of staying within guardrails, or only **INCONCLUSIVE** due to small samples, tiny load, or lack of co-location?

### 9.3. Setting Meaningful Thresholds

| Metric | Baseline | Sample Lab Gate | Explanation |
| --- | --- | --- | --- |
| **Neighbor p95** | Baseline p95 for same request type | Within +25% and below absolute SLO | Educational threshold, not a universal standard |
| **Error rate** | 0 or known baseline | Zero added 5xx in small test window | Small samples lack high statistical power |
| **Restarts/OOM** | Zero | No new restarts or OOMs | OOM/eviction is a stop signal |
| **Throttling** | Counter deltas | Record to explain behavior; avoid arbitrary ratio caps | CPU throttling does not automatically mean latency failure |
| **Node pressure** | Normal conditions | No new MemoryPressure/DiskPressure/PIDPressure | Cluster-wide stop signal |
| **Admission** | Valid namespace quota | Exceeding `LimitRange` must be denied | Tests configuration, not latency |
| **Policy** | Restricted/non-root | No invalid `privileged`/`hostPath`/socket/SA token | Minimizes test blast radius |

The +25% p95 figure is a **synthetic assumption for offline demos**. Production must define absolute SLOS, error budgets, confidence levels, realistic load, A/B controls, and stop thresholds **before** generating load—never adjust thresholds after seeing results.

## 10. Pre-Lab Verification and Observation

### 10.1. Appropriate Measurement Sources

- **Docker:** `docker inspect` `HostConfig`, `docker stats --no-stream`, `docker events`, container logs, cgroup counters.
- **Kubernetes:** `kubectl get/describe` Pods, Deployments, Events, `ResourceQuota`, `LimitRange`, `nodeName`, and `containerStatuses`.
- **Metrics API / Prometheus if present:** container CPU usage/quota throttling, memory working set, OOM events, kubelet/node pressure, PVC/storage I/O.
- **Application:** request latency histograms, status/error rates, queue depth, health/readiness, throughput.
- **CNI/network:** policy/flow metrics when testing traffic, not just network byte counts.
- **Runtime security:** event drops, unexpected execs, `hostPath`/sockets, secret access to ensure the lab opens no new privileges.

### 10.2. Scoped Observation Commands

~~~bash
# Docker: inspect only test containers managed by the learner.
docker inspect RESOURCE_LAB_CONTAINER \
  --format 'cpu_nano={{.HostConfig.NanoCpus}} memory_bytes={{.HostConfig.Memory}} pids_limit={{.HostConfig.PidsLimit}}'

docker stats --no-stream RESOURCE_LAB_CONTAINER

# Kubernetes: test namespace only.
kubectl -n RESOURCE_LAB_NAMESPACE get pods -o wide
kubectl -n RESOURCE_LAB_NAMESPACE get resourcequota,limitrange
kubectl -n RESOURCE_LAB_NAMESPACE get events --sort-by=.metadata.creationTimestamp

# Requires metrics-server; if it fails, record METRICS_UNAVAILABLE.
kubectl -n RESOURCE_LAB_NAMESPACE top pods
~~~

Uppercase names are placeholders. **`kubectl top`** depends on `metrics-server` or a `metrics.k8s.io` provider. If missing, never install a privileged DaemonSet or alter kubelet config just for a lab. Document the limitation and use authorized Prometheus/app metrics if available.

### 10.3. Emergency Stop Conditions

Halt the experiment immediately if the protected neighbor becomes not Ready, error rates spike abnormally, node MemoryPressure/DiskPressure/PIDPressure appears, resource budgets exceed design, the scheduler places the Pod on the wrong node, the test risks touching credentials, or an operator requests stopping. Record **UTC time, Pod UID, Job ID, and action taken** to distinguish lab variance from other incidents.

Never delete someone else's Pods to "free resources"; terminate only Jobs/Pods owned by the lab per authorized procedures.

## 11. Lab A — Offline p95/Error Gate Check with Synthetic Data

### 11.1. Objective and Requirements

Lab A **uses no network, CPU load, or Docker/Kubernetes**. Learners create three synthetic response-time datasets and build an evaluation gate with explicit thresholds:

- **baseline:** neighbor without contention.
- **interference:** neighbor experiencing simulated contention raising p95.
- **recovery:** state after removing the hypothetical source of contention.

**Requirements:** Bash, Python 3 standard library, and a temporary directory. No root access or host policy changes required. Numbers illustrate methodology only; they are not ready-made product SLOs.

### 11.2. Generating Synthetic CSV Datasets

~~~bash
set -eu
LAB_A="$(mktemp -d)"
chmod 700 "$LAB_A"
cd "$LAB_A"

cat > baseline.csv <<'CSV'
request_id,latency_ms,http_status
1,20,200
2,21,200
3,21,200
4,22,200
5,20,200
6,21,200
7,22,200
8,23,200
9,22,200
10,21,200
CSV

cat > interference.csv <<'CSV'
request_id,latency_ms,http_status
1,21,200
2,23,200
3,26,200
4,29,200
5,32,200
6,30,200
7,34,200
8,31,200
9,27,200
10,30,200
CSV

cat > recovery.csv <<'CSV'
request_id,latency_ms,http_status
1,20,200
2,21,200
3,22,200
4,21,200
5,23,200
6,22,200
7,22,200
8,24,200
9,21,200
10,22,200
CSV

wc -l baseline.csv interference.csv recovery.csv
~~~

Each file holds **10 synthetic requests**. With nearest-rank p95, this tiny sample puts p95 near the maximum; it suffices for lab logic, but **lacks statistical power** to certify a production system.

### 11.3. Writing a Comparison Script with Predefined Thresholds

~~~bash
cat > gate.py <<'PY'
import csv
import math
import sys

if len(sys.argv) != 3:
    raise SystemExit("usage: python3 gate.py baseline.csv observed.csv")

def read_metrics(path):
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError("empty measurement file")
    latencies = sorted(float(row["latency_ms"]) for row in rows)
    if any(value < 0 for value in latencies):
        raise ValueError("negative latency")
    n = len(latencies)
    p95 = latencies[math.ceil(0.95 * n) - 1]
    errors = sum(int(row["http_status"]) >= 500 for row in rows)
    return {"count": n, "p95": p95, "errors": errors}

base = read_metrics(sys.argv[1])
observed = read_metrics(sys.argv[2])

# Demo thresholds established before looking at measurements.
relative_limit = 1.25
absolute_limit_ms = 100.0
min_samples = 10

print("BASELINE", base)
print("OBSERVED", observed)
print("P95_INCREASE_RATIO", round(observed["p95"] / base["p95"], 3))

pass_gate = (
    base["count"] >= min_samples
    and observed["count"] >= min_samples
    and base["p95"] > 0
    and observed["p95"] <= base["p95"] * relative_limit
    and observed["p95"] <= absolute_limit_ms
    and observed["errors"] == 0
)
if not pass_gate:
    print("GATE=FAIL")
    sys.exit(2)
print("GATE=PASS")
PY

python3 gate.py baseline.csv recovery.csv
~~~

**Expected positive test:** Baseline p95 = **23 ms**; recovery p95 = **24 ms** with zero HTTP 5xx → **GATE=PASS**.

### 11.4. Negative Test: Simulating Degraded Neighbor Performance

~~~bash
if python3 gate.py baseline.csv interference.csv; then
  echo "FAIL: degraded neighbor incorrectly accepted"
  exit 1
else
  echo "PASS: increased neighbor p95 rejected"
fi
~~~

**Expected:** Interference p95 = **34 ms**; max relative threshold **28.75 ms** from a 23 ms baseline; gate emits **GATE=FAIL**, and the `else` branch prints PASS (meaning the **negative test** passed, not that the neighbor is healthy).

### 11.5. Negative Test: HTTP Errors Must Block Even With Good Latency

~~~bash
python3 - <<'PY'
import csv
from pathlib import Path
with Path("recovery.csv").open(newline="", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))
rows[0]["http_status"] = "503"
with Path("has-error.csv").open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=["request_id", "latency_ms", "http_status"])
    writer.writeheader()
    writer.writerows(rows)
PY

if python3 gate.py baseline.csv has-error.csv; then
  echo "FAIL: 503 must block even when p95 meets threshold"
  exit 1
else
  echo "PASS: HTTP 5xx rejected independently"
fi
~~~

**Expected:** `GATE=FAIL` due to the 503. Production systems should use error budgets and adequate statistical sample sizes rather than a universal "any 5xx fails" rule; this is simply an intentional fixture threshold.

### 11.6. Summary and Cleanup

| Dataset | Nearest-Rank p95 | 5xx | Result |
| --- | --- | --- | --- |
| `baseline.csv` | 23 ms | 0 | Baseline reference |
| `interference.csv` | 34 ms | 0 | FAIL due to p95 increase |
| `recovery.csv` | 24 ms | 0 | PASS |
| `has-error.csv` | 24 ms | 1 | FAIL due to 5xx |

~~~bash
printf 'Review the temporary data directory before removing: %s\n' "$LAB_A"
~~~

This lab proves the **formula and decision gate** work on synthetic data; it **does not prove the kernel enforces limits** or that real nodes avoid neighbor impact. Never delete shared directories or run recursive deletions on unverified variables.

## 12. Lab B — Docker: Resource Caps and Very Short CPU Workload, Zero Egress

### 12.1. Conditions and Scope

**Purpose:** create a test container with explicit CPU/memory/PID caps, non-root user, disabled network, read-only rootfs, and a tiny tmpfs; run a brief CPU computation with a **4 MiB** buffer, then inspect Docker inspect/stats and exit cleanly.

Requirements:

- Docker Engine/Desktop on an **authorized test host**; Docker CLI context verified.
- Approved **`python:3.12-alpine`** image. Tag is illustrative; production pins signed digests.
- Bash and permission to run containers on the test daemon; CLI supports **`--cpus`, `--memory`, `--memory-swap`, `--pids-limit`**.
- Container name **`rv-docker-lab-005`** is unused. If it collides with someone else's resource, **stop**—never overwrite or delete it.
- Cgroup enforcement varies across Docker Desktop VM, rootless Engine, and native Linux; if the host lacks limit support, record **`PLATFORM_UNSUPPORTED`** rather than stripping all limits.

**This test does not try to exhaust resources:** CPU cap is only 0.25 CPU, memory cap 96 MiB, PID limit 32, CPU loop strictly 5 wall-clock seconds, zero network, and zero host file access.

### 12.2. Preflight to Avoid Wrong Docker Daemon/Context

~~~bash
docker context show
docker version

# Output must be empty; if non-empty, choose a different name.
docker ps -a --filter 'name=^/rv-docker-lab-005$' \
  --format '{{.Names}}'
~~~

**Never use a production Docker context for labs.** A user with rootful Linux Docker access can hold extensive host privileges; use an authorized test daemon only.

### 12.3. Creating a Tightly Bounded, Time-Limited Container

~~~bash
docker run -d \
  --name rv-docker-lab-005 \
  --network none \
  --cpus 0.25 \
  --memory 96m \
  --memory-swap 96m \
  --pids-limit 32 \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=8m \
  python:3.12-alpine \
  python -B -c '
import time
from pathlib import Path

buffer = bytearray(4 * 1024 * 1024)
start = time.monotonic()
counter = 0
while time.monotonic() - start < 5:
    counter = (counter * 3 + 7) % 1000003

Path("/tmp/fixture.txt").write_text(
    "NOT_A_SECRET\n", encoding="utf-8"
)
print("PASS: bounded CPU, 4MiB buffer and fake tmpfs file", flush=True)
time.sleep(8)
'
~~~

**Expected:** container launches with 0.25 CPU quota, ~96 MiB hard memory cap, and 32 PID limit; Python allocates only a **4 MiB** synthetic buffer. **`--memory-swap 96m`** sets memory+swap equal to the memory cap where supported, avoiding uncontrolled swap in the lab.

**Never** replace the loop with an infinite **`while True`**, allocate RAM up to OOM, or spawn hordes of threads/processes. If rejected because the Docker backend lacks swap/PIDs controllers, document the limitation and continue with Lab A/K8s rather than running an unbounded workload test.

### 12.4. Collecting Configuration and Usage Evidence

~~~bash
docker inspect rv-docker-lab-005 \
  --format 'User={{.Config.User}} Privileged={{.HostConfig.Privileged}} Net={{.HostConfig.NetworkMode}}'

docker inspect rv-docker-lab-005 \
  --format 'CpuNano={{.HostConfig.NanoCpus}} MemoryBytes={{.HostConfig.Memory}} MemorySwapBytes={{.HostConfig.MemorySwap}} PidsLimit={{.HostConfig.PidsLimit}}'

docker inspect rv-docker-lab-005 \
  --format '{{json .Mounts}}'

# If the container has already exited, stats may be missing; do not retry endlessly.
docker stats --no-stream \
  --format 'Name={{.Name}} CPU={{.CPUPerc}} Mem={{.MemUsage}} PIDs={{.PIDs}}' \
  rv-docker-lab-005
~~~

**Expected:** **`NanoCpus`** typically **`250000000`** on engines supporting `--cpus`; memory **`100663296 bytes`** (96 MiB); **`PidsLimit`** equal to **`32`**; network **`none`**, user **`10001:10001`**, privileged **`false`**. Backends/drivers may represent CPU limits via quota/period or report differently. Inspect `HostConfig` and, if needed, the cgroup view before concluding effective enforcement.

**`docker stats`** is only a usage snapshot, not complete proof of throttling; if the container exited before stats ran, record **`SAMPLE_MISSED`**. Do not re-run repeatedly just to capture a higher CPU% number; repeatability requires recording the exact interval.

### 12.5. Reading Cgroup Counters Without Modifying Cgroups

Run only while the container is still Running; **`docker exec`** in the lab spawns one extra observation process without requiring root:

~~~bash
docker exec rv-docker-lab-005 python -B -c '
from pathlib import Path

root = Path("/sys/fs/cgroup")
for name in ("cpu.max", "cpu.stat", "memory.max", "memory.events",
             "pids.max", "pids.current"):
    path = root / name
    if path.is_file():
        print("FILE", name)
        print(path.read_text().strip())

if not (root / "cgroup.controllers").exists():
    print("INFO: cgroup v1 or sandboxed cgroup view")
'
~~~

**Expected:** on cgroup v2, counters/limits for the matching namespace appear; if missing because the container exited or runtime hides them, record **`CGROUP_METRICS_UNAVAILABLE`**. Never estimate throttled time from request latency, and never write to `/sys/fs/cgroup`.

### 12.6. Verifying Success and Cleanup

~~~bash
EXIT_CODE="$(docker wait rv-docker-lab-005)"
docker logs rv-docker-lab-005

test "$EXIT_CODE" = "0"
echo "PASS: bounded workload finished without OOM or forced kill"

docker inspect rv-docker-lab-005 \
  --format 'ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}}'

# Remove only the lab-owned container.
docker rm rv-docker-lab-005
~~~

**Expected:** `ExitCode` 0 and `OOMKilled` false; logs show the PASS line; the container used only its dedicated tmpfs. If `ExitCode` is nonzero, inspect the error, check host pressure/engine limits, and **never** loosen to privileged or unlimited memory.

### 12.7. Accurate Interpretation

| Observation | Valid Conclusion | Must Not Be Inferred |
| --- | --- | --- |
| Docker `HostConfig` has limits | Runtime was asked to apply caps | Every controller enforces cleanly on every kernel |
| `cpu.stat` `nr_throttled` rises | CPU periods were throttled | Neighbor latency definitely increased |
| `memory.events` has no `oom_kill` | No OOM kill recorded in that window/scope | Memory can never spike suddenly |
| `ExitCode` 0 | Test job exited normally | Container is immune to DoS |
| `NetworkMode` none | Test container has no external networking | Host/daemon has zero attack surface |
| One container is limited | Contender has a resource budget | Neighboring workloads are unaffected |

**Lab B tests only single-container containment.** Testing noisy-neighbor effects requires measuring an independent protected workload, confirming the shared domain, and using baseline/control phases, as in Lab C.

## 13. Lab C — Kubernetes: Dedicated Namespace, Quota, and Protected Neighbor

### 13.1. Objective, Limits, and Required Permissions

Lab C places **two tiny workloads on the same node**: a protected HTTP server Pod and a time-bounded CPU Job (Lab D). It uses **required `podAffinity`** so the Job targets the protected Pod's node, enabling validation of **shared-node CPU contention** without assuming same-namespace implies same-node.

Conditions:

1. **Staging/lab cluster** you are authorized to operate; never run on production or sensitive node pools.
2. Permission to create a new namespace and `ResourceQuota`, `LimitRange`, `Pod`, `Job`, and `NetworkPolicy` inside it.
3. Namespace **`resource-validation-lab-005`** is unused; if it already exists, **stop and pick another name**, updating all manifests consistently.
4. Cluster kubelet/runtime supports non-root, seccomp `RuntimeDefault`, read-only rootfs, and appropriate metrics/event sources.
5. **`python:3.12-alpine`** is permitted for demo purposes; tag is lab-only. CI/prod must pick approved signed digests, scanners/SBOMs, and lockfiles.
6. No Internet traffic, `hostPath` writes, real Secrets, or ServiceAccount tokens in Pods.
7. Nodes have capacity for two tiny Pods; if not, record **`BLOCKED_CAPACITY`** rather than raising quotas or forcing Pods onto busy nodes.

**Technical caveat:** both Pods are co-located, yet the Job's CPU cap is only **100m** with a loop lasting at most **12 wall-clock seconds**. It may not create measurable p95 divergence; if so, record **`INCONCLUSIVE_LOW_SIGNAL`** rather than declaring "zero noisy-neighbor risk." This lesson teaches validation and measurement methodology, not capacity stress-testing.

### 13.2. Cluster/Context and Namespace Preflight

~~~bash
kubectl config current-context
kubectl cluster-info

# If the namespace already exists, DO NOT reuse or delete someone else's.
kubectl get namespace resource-validation-lab-005 --ignore-not-found

# Run only on an approved test cluster.
kubectl create namespace resource-validation-lab-005

kubectl label namespace resource-validation-lab-005 \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl get namespace resource-validation-lab-005 --show-labels
~~~

**Expected:** new test namespace carries Pod Security Restricted labels. If the cluster has PSA exemptions or non-enforcing modes, record **`ADMISSION_POLICY_UNVERIFIED`** and do not treat Pod Security limits as verified.

### 13.3. Creating Namespace Quota and `LimitRange` Before Pods

Save as **`budget-005.yaml`** in your personal lab directory, **not** inside the documentation repository/module:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: rv-budget-005
  namespace: resource-validation-lab-005
spec:
  hard:
    requests.cpu: "200m"
    limits.cpu: "300m"
    requests.memory: "128Mi"
    limits.memory: "256Mi"
    requests.ephemeral-storage: "64Mi"
    limits.ephemeral-storage: "128Mi"
    pods: "4"
---
apiVersion: v1
kind: LimitRange
metadata:
  name: rv-limits-005
  namespace: resource-validation-lab-005
spec:
  limits:
    - type: Container
      min:
        cpu: "10m"
        memory: "16Mi"
      max:
        cpu: "150m"
        memory: "128Mi"
      defaultRequest:
        cpu: "20m"
        memory: "32Mi"
      default:
        cpu: "100m"
        memory: "96Mi"
~~~

~~~bash
kubectl apply --dry-run=server -f budget-005.yaml
kubectl apply -f budget-005.yaml

kubectl -n resource-validation-lab-005 get resourcequota,limitrange
kubectl -n resource-validation-lab-005 describe resourcequota rv-budget-005
kubectl -n resource-validation-lab-005 describe limitrange rv-limits-005
~~~

**Expected:** both resources exist in the namespace, and aggregate CPU/memory/ephemeral-storage/pod quotas apply at admission. **Dry-run does not replace real policy checks**; inspect objects post-apply and run the negative admission tests in Section 16.

Quotas are sized so **protected Pod + contender Job** fit comfortably under budget (total CPU requests **45m**, CPU limits **200m**, memory requests **64Mi**, memory limits **160Mi**). These totals come from the explicit manifests; if your cluster applies defaults or sidecar injection, actual usage may differ—re-read the effective PodSpec.

### 13.4. Protected Neighbor Pod Without Secrets, Runtime Sockets, or `hostPath`

Save manifest as **`neighbor-005.yaml`**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: protected-neighbor-005
  namespace: resource-validation-lab-005
  labels:
    app: protected-neighbor-005
    role: protected
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: http
      image: python:3.12-alpine
      command: ["python", "-B", "-m", "http.server", "18080",
                "--bind", "0.0.0.0", "--directory", "/tmp"]
      ports:
        - name: http
          containerPort: 18080
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "20m"
          memory: "32Mi"
          ephemeral-storage: "8Mi"
        limits:
          cpu: "100m"
          memory: "96Mi"
          ephemeral-storage: "32Mi"
      readinessProbe:
        httpGet:
          path: /
          port: http
        initialDelaySeconds: 2
        periodSeconds: 5
      volumeMounts:
        - name: scratch
          mountPath: /tmp
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 8Mi
~~~

This is a **sample HTTP server** for readiness/latency probing, not a production server. **Rootfs is read-only**; the disk `emptyDir` is capped at 8Mi. The Pod has no ServiceAccount token, `hostPath`, `privileged`, Docker/containerd socket, or LoadBalancer Service. Pod networking follows default CNI policy, though the lab generates only local traffic via **`kubectl port-forward` on loopback**.

### 13.5. Validating PodSpec and Starting the Protected Neighbor

~~~bash
kubectl apply --dry-run=server -f neighbor-005.yaml
kubectl apply -f neighbor-005.yaml

kubectl -n resource-validation-lab-005 wait \
  --for=condition=Ready pod/protected-neighbor-005 --timeout=120s

kubectl -n resource-validation-lab-005 get pod \
  protected-neighbor-005 -o wide

kubectl -n resource-validation-lab-005 get pod \
  protected-neighbor-005 \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}'
~~~

**Expected:** Pod Ready, with real Pod UID and `nodeName`. On Readiness failure or `ImagePullBackOff`, never switch the Pod to root or privileged to fix it; inspect registry/image, tmpfs/`emptyDir`, Pod Events, resource limits, and node capacity. **Pod Ready does not guarantee P95 latency or load capacity.**

### 13.6. Privilege and Effective Quota Preflight

~~~bash
kubectl -n resource-validation-lab-005 exec \
  protected-neighbor-005 -c http -- \
  sh -ec '
    test "$(id -u)" = "10001"
    test ! -e /var/run/secrets/kubernetes.io/serviceaccount/token
    test ! -e /var/run/docker.sock
    test ! -e /run/containerd/containerd.sock

    if touch /etc/should-be-denied-005 2>/dev/null; then
      echo "FAIL: rootfs unexpectedly writable"
      exit 1
    fi
    echo "PASS: non-root, no token/runtime socket and readonly rootfs"
  '

kubectl -n resource-validation-lab-005 describe \
  resourcequota rv-budget-005
~~~

**Expected:** Negative write test PASSes in the sense that the write was blocked. **`kubectl exec`** spawns an observation process; use only in the lab namespace. If any sensitive path unexpectedly exists, never read its contents—stop and inspect volumes/PodSpec.

## 14. Lab D — Bounded Contender: Scheduling Job on Same Node and Observing Impact

### 14.1. Intentionally Small, Time-Boxed Job

Save as **`bounded-load-005.yaml`**. The Job uses **required `podAffinity`** targeting the protected neighbor in the same namespace by label; it never targets sensitive nodes or requests host namespaces. Python computes for strictly **12 seconds** then exits:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: bounded-load-005
  namespace: resource-validation-lab-005
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 35
  template:
    metadata:
      labels:
        app: bounded-load-005
        role: contender
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      affinity:
        podAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            - labelSelector:
                matchLabels:
                  app: protected-neighbor-005
              topologyKey: kubernetes.io/hostname
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: cpu
          image: python:3.12-alpine
          command: ["python", "-B", "-c"]
          args:
            - |
              import time
              print("START bounded test", flush=True)
              start = time.monotonic()
              value = 0
              while time.monotonic() - start < 12:
                  value = (value * 3 + 7) % 1000003
              print("PASS bounded load ended", value, flush=True)
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "25m"
              memory: "32Mi"
              ephemeral-storage: "8Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
              ephemeral-storage: "32Mi"
~~~

**Why `activeDeadlineSeconds`?** If the process hangs or scheduling stalls, the Job has a hard lifetime cap. **`backoffLimit: 0`** prevents retries from generating unexpected load. The **100m** CPU limit bounds blast radius; there is no intentional memory allocation toward OOM, no large file writes, and no network access.

### 14.2. NetworkPolicy Restricting Traffic from Contender

If the CNI supports Kubernetes NetworkPolicy, apply a dedicated policy to the contender Pod to prevent unintended connections. Save as **`contender-netpol-005.yaml`**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: bounded-load-isolation-005
  namespace: resource-validation-lab-005
spec:
  podSelector:
    matchLabels:
      app: bounded-load-005
  policyTypes: ["Ingress", "Egress"]
  ingress: []
  egress: []
~~~

~~~bash
kubectl apply --dry-run=server -f contender-netpol-005.yaml
kubectl apply -f contender-netpol-005.yaml
~~~

**Note:** NetworkPolicy is fully enforced only if the CNI supports it; without CNI enforcement, record **`NETWORK_POLICY_UNVERIFIED`**. This policy does not limit CPU/memory, remove node/kubelet networking, or provide network QoS. The Job also needs no network traffic for this test.

### 14.3. Confirming Same-Node Placement Without Forcing Scheduling

Due to **required `podAffinity`** to the running neighbor Pod, the scheduler must place the contender on the node hosting the matching Pod label **or keep the Job Pending** if unsatisfied.

~~~bash
kubectl apply --dry-run=server -f bounded-load-005.yaml

# Run only after the protected Pod is Ready and guardrails are in place.
kubectl apply -f bounded-load-005.yaml

kubectl -n resource-validation-lab-005 get pod \
  -l app=bounded-load-005 -o wide

kubectl -n resource-validation-lab-005 get pod \
  -l app=bounded-load-005 \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.spec.nodeName}{"\n"}{end}'

kubectl -n resource-validation-lab-005 get pod \
  protected-neighbor-005 \
  -o jsonpath='{.spec.nodeName}{"\n"}'
~~~

**Expected:** Job Pod and protected Pod share the exact **`nodeName`** when scheduled. If the Job stays Pending due to affinity/quota/scheduling, stop or record **`INCONCLUSIVE_COLOCATION`**—never strip affinity and report noisy-neighbor results as proven.

### 14.4. Checking Job Status and Actual Resources

~~~bash
kubectl -n resource-validation-lab-005 get jobs,pods -o wide

kubectl -n resource-validation-lab-005 describe job bounded-load-005

kubectl -n resource-validation-lab-005 get resourcequota \
  rv-budget-005 -o yaml

# Optional, if metrics-server or equivalent provider exists.
kubectl -n resource-validation-lab-005 top pods
~~~

**Expected:** single Job Pod, within quota, with no `privileged`/`hostPath`/ServiceAccount token. Quota usage displays requests/limits counted at admission. **`kubectl top`** does not verify neighbor p95 thresholds; measure HTTP latency separately.

### 14.5. Stop Conditions and Job-Only Cleanup

If the protected neighbor destabilizes, the job exceeds scope, node pressure appears, or an owner requests halting:

~~~bash
# Delete only the lab's Job, not the neighbor Pod.
kubectl -n resource-validation-lab-005 delete job \
  bounded-load-005 --cascade=foreground
~~~

When the Job completes normally, collect logs to confirm the load window:

~~~bash
kubectl -n resource-validation-lab-005 logs \
  job/bounded-load-005 --timestamps

kubectl -n resource-validation-lab-005 get jobs,pods -o wide
~~~

**Expected:** logs contain START and PASS, Job Completed; on deadline/scheduling/OOM failure, record **`LOAD_NOT_COMPLETED`** and do not claim the neighbor survived intended test conditions.

**Never use this Job to benchmark max node CPU capacity.** It solely demonstrates co-location methodology and the distinction between contender caps and neighbor SLIs.

## 15. Measuring Before–During–After via Loopback-Only Port-Forward

### 15.1. Method and Accuracy

To minimize cross-system impact, the client opens only **`kubectl port-forward`** from the workstation to the protected Pod without exposing any Service to the Internet. Measured latency includes **client + port-forward hop + server**, adding jitter; it cannot replace production business SLIs. A small sample teaches evidence collection and gate calculation without guaranteeing detection of all noisy-neighbor effects.

**Start these commands only on a lab cluster, before launching the contender.** For accurate baselines, ideally measure across multiple windows on a node with stable background load. All thresholds must be set beforehand.

### 15.2. Terminal A: Loopback Port-Forward

~~~bash
kubectl -n resource-validation-lab-005 port-forward \
  pod/protected-neighbor-005 18085:18080 \
  --address 127.0.0.1
~~~

**Expected:** port-forward binds strictly to **`127.0.0.1:18085`** on the learner's machine. Leave this terminal open during measurement, then stop with Ctrl+C afterward. If the port is busy, choose another free local port—never change `--address` to **`0.0.0.0`**.

### 15.3. Terminal B: Defining a Bounded 20-Request Measurement Function

~~~bash
set -eu
EVID_005="$(mktemp -d)"
chmod 700 "$EVID_005"

measure_neighbor_005() {
  output="$1"
  printf 'latency_s,http_code\n' > "$output"
  i=1
  while test "$i" -le 20; do
    # curl uses --max-time and targets only the lab port-forward loopback.
    # %{time_total} is in seconds, not milliseconds.
    if ! curl --silent --show-error --max-time 3 \
      -o /dev/null -w '%{time_total},%{http_code}\n' \
      http://127.0.0.1:18085/ >> "$output"; then
      echo "WARN: curl failed; keep HTTP code 000 as failed sample"
    fi
    i=$((i + 1))
  done
}

# Before running the contender.
measure_neighbor_005 "$EVID_005/baseline.csv"
~~~

**Expected:** 20 rows of latency and HTTP status plus one header. `curl` may emit status **`000`** on timeout/network errors; retain it as a **failure**, never silently dropping failed samples from statistics.

### 15.4. Measuring During the Job Window

In Terminal B, after capturing the baseline and defining the measurement function:

~~~bash
# Job YAML was dry-run and quota/policies verified in the previous section.
kubectl apply -f bounded-load-005.yaml

# The Job may finish fast; Ready status proves only Pod startup,
# not that all 20 requests overlapped the CPU loop.
kubectl -n resource-validation-lab-005 wait \
  --for=condition=Ready pod \
  -l app=bounded-load-005 --timeout=60s

measure_neighbor_005 "$EVID_005/under-load.csv"

kubectl -n resource-validation-lab-005 wait \
  --for=condition=complete job/bounded-load-005 --timeout=60s

measure_neighbor_005 "$EVID_005/recovery.csv"
~~~

**Execution note:** do not run **`kubectl apply job`** in Section 14.3 **and apply it again** here as a second attempt. Section 14.3 illustrates creating the Job; during the full measurement run, create the Job **once in Section 15.4** so the pre-load baseline remains meaningful. Apply the `nodeName` checks from Section 14.3 right after creating the Job in Section 15.4.

**Stop immediately** if the neighbor loses Ready state, NodePressure/OOM/eviction occurs, or Job runtime exceeds budget. If the Job completes before under-load samples finish, record **`INCONCLUSIVE_NO_OVERLAP`** instead of claiming protection succeeded.

### 15.5. Converting Measurements to p95 ms and Error Counts

~~~bash
python3 - "$EVID_005" <<'PY'
import csv
import math
import sys
from pathlib import Path

folder = Path(sys.argv[1])

def metrics(name):
    with (folder / name).open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    latencies_ms = sorted(float(r["latency_s"]) * 1000 for r in rows)
    failures = sum(r["http_code"] != "200" for r in rows)
    if len(latencies_ms) != 20:
        raise SystemExit("INCONCLUSIVE: missing request samples")
    p95 = latencies_ms[math.ceil(0.95 * len(latencies_ms)) - 1]
    return {"count": len(rows), "p95_ms": round(p95, 2), "non_200": failures}

baseline = metrics("baseline.csv")
loaded = metrics("under-load.csv")
recovery = metrics("recovery.csv")

print("BASELINE", baseline)
print("UNDER_LOAD", loaded)
print("RECOVERY", recovery)

# Illustrative guardrail; production thresholds require service SLO data.
allowed_p95_ms = max(
    baseline["p95_ms"] * 1.25,
    baseline["p95_ms"] + 10.0
)
print("MAX_DEMO_P95_MS", round(allowed_p95_ms, 2))

if loaded["non_200"] or recovery["non_200"]:
    print("GUARDRAIL=FAIL_HTTP_ERROR")
elif loaded["p95_ms"] > allowed_p95_ms:
    print("GUARDRAIL=REVIEW_LATENCY_REGRESSION")
else:
    print("GUARDRAIL=WITHIN_DEMO_THRESHOLD")

print("NOTE: requires same-node evidence, overlap and resource metrics")
PY
~~~

**Expected:** script prints all three phases and guardrail status **depending on live measurements**; there is no fixed predicted p95. It does not print **`SECURITY_PASS`**. You must also verify node co-location, Job execution interval, Pod restarts/OOM/evictions, resource metrics, and multiple repeats before drawing conclusions.

### 15.6. Proving Co-Location, Interval Overlap, and Workload State

~~~bash
kubectl -n resource-validation-lab-005 get pods -o wide

kubectl -n resource-validation-lab-005 get pod \
  protected-neighbor-005 \
  -o jsonpath='{.metadata.uid}{"\t"}{.spec.nodeName}{"\t"}{.status.phase}{"\n"}'

kubectl -n resource-validation-lab-005 get pod \
  -l app=bounded-load-005 \
  -o jsonpath='{range .items[*]}{.metadata.uid}{"\t"}{.spec.nodeName}{"\t"}{.status.phase}{"\n"}{end}'

kubectl -n resource-validation-lab-005 logs \
  job/bounded-load-005 --timestamps

kubectl -n resource-validation-lab-005 describe \
  pod/protected-neighbor-005

kubectl -n resource-validation-lab-005 get events \
  --sort-by=.metadata.creationTimestamp
~~~

**Cross-check:** if the Job ran on a different node, ran less than 12 seconds, lacked measurement overlap, or hit Pending/DeadlineExceeded/OOM, record **`INCONCLUSIVE/FAILED_TEST_SETUP`**. Even when the Job runs cleanly and the protected Pod stays Ready, that is necessary but not sufficient; compare **latency, errors, restart counters, and node conditions**.

### 15.7. Recovery and Cleanup

~~~bash
# Delete only lab-created resources after collecting logs/metrics and verifying ownership.
kubectl -n resource-validation-lab-005 delete job \
  bounded-load-005 --ignore-not-found

kubectl -n resource-validation-lab-005 get pods,resourcequota,limitrange

printf 'Review local metrics folder before deleting: %s\n' "$EVID_005"
~~~

After completing the remaining tests (Section 16), stop port-forward with Ctrl+C and delete namespace **`resource-validation-lab-005`** once certain the namespace belongs solely to the lab. **Never delete production namespaces or wipe other users' Jobs/Pods.**

### 15.8. Interpreting Findings

| Observation | Evaluation | Appropriate Conclusion |
| --- | --- | --- |
| p95 rises but `nodeName` differs | No co-location | `INCONCLUSIVE` |
| p95 rises with same-node Job consistently | Suspected contention | `REVIEW/FAIL` per preset guardrail |
| p95 unchanged with 100m, 12s Job | Test load too small or sufficient capacity | Does not prove noisy-neighbor immunity |
| Job blocked by quota/admission | Policy works but no load ran | `ADMISSION_PASS` / `IMPACT_UNTESTED` |
| Neighbor OOM/eviction/restart | Critical stop signal | `FAIL` + respond per runbook |
| Job throttling rises, neighbor steady | Job hit CPU quota | Do not extrapolate cross-impact |
| Missing container/pod logs or metrics | Missing telemetry | `INCONCLUSIVE_COVERAGE` |
| Recovery p95 fails to return to baseline | Possible residual contention or noise | Investigate before release |

**A quality resource-validation exercise knows when evidence is insufficient**, rather than forcing dashboards green.

## 16. Lab E — Negative Tests: Admission Rejecting `LimitRange` and `ResourceQuota` Overages

### 16.1. Why Use Server-Side Dry-Run?

You do not need to trigger OOM or fork bombs to test Kubernetes policy. A Pod creation request exceeding `LimitRange`/`ResourceQuota` is rejected at admission under **`kubectl apply --dry-run=server`**; the Kubernetes API creates no Pod and runs no risky workload. Test only in namespace **`resource-validation-lab-005`** created in Lab C. Preconditions require the quota, `LimitRange`, and protected Pod to still exist; if preconditions are missing, record **`INCONCLUSIVE`** rather than relaxing thresholds.

### 16.2. Negative Test 1: Container Exceeding `LimitRange`

Save as **`denied-by-limit-005.yaml`** outside the documentation repo:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: denied-by-limit-005
  namespace: resource-validation-lab-005
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: test
      image: busybox:1.36
      command: ["sleep", "30"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "20m"
          memory: "32Mi"
          ephemeral-storage: "8Mi"
        limits:
          cpu: "1"
          memory: "512Mi"
          ephemeral-storage: "32Mi"
~~~

`LimitRange` in Lab C allows at most **150m CPU** and **128Mi memory** per container. The synthetic Pod requests 1 CPU and 512Mi RAM, so it must be rejected:

~~~bash
if OUTPUT="$(kubectl apply --dry-run=server \
  -f denied-by-limit-005.yaml 2>&1)"; then
  echo "FAIL: oversized Pod was accepted"
  exit 1
else
  printf '%s\n' "$OUTPUT"
  case "$OUTPUT" in
    *"maximum"*|*"LimitRange"*|*"exceeded quota"*)
      echo "PASS: resource admission denied oversized Pod"
      ;;
    *)
      echo "INCONCLUSIVE: failure was not an expected admission error"
      ;;
  esac
fi
~~~

**Expected:** error from `LimitRange` or `ResourceQuota`, with no Pod created. `kubectl` auth errors, lost connections, or YAML syntax errors **must not count** as policy PASS.

### 16.3. Negative Test 2: Exceeding Total Namespace `requests.memory`

Save as **`denied-by-quota-005.yaml`**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: denied-by-quota-005
  namespace: resource-validation-lab-005
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: test
      image: busybox:1.36
      command: ["sleep", "30"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "20m"
          memory: "128Mi"
          ephemeral-storage: "8Mi"
        limits:
          cpu: "100m"
          memory: "128Mi"
          ephemeral-storage: "32Mi"
~~~

This Pod **fits within the per-container `LimitRange`**, yet the protected Pod already consumes **32Mi memory requests**. If admitted, total `requests.memory` would be at least 160Mi, exceeding the **128Mi** quota.

~~~bash
kubectl -n resource-validation-lab-005 describe \
  resourcequota rv-budget-005

if OUTPUT="$(kubectl apply --dry-run=server \
  -f denied-by-quota-005.yaml 2>&1)"; then
  echo "FAIL: over-quota Pod was accepted"
  exit 1
else
  printf '%s\n' "$OUTPUT"
  case "$OUTPUT" in
    *"exceeded quota"*|*"ResourceQuota"*|*"resourcequota"*)
      echo "PASS: total namespace request budget enforced"
      ;;
    *)
      echo "INCONCLUSIVE: rejection not confirmed as quota limit"
      ;;
  esac
fi
~~~

**Expected:** admission rejects for total `requests.memory` quota. If the protected Pod was already deleted or the quota was not applied, preconditions are invalid—do not report PASS.

### 16.4. Confirming Rejected Pods Do Not Exist and Cleanup

~~~bash
kubectl -n resource-validation-lab-005 get pods \
  denied-by-limit-005 denied-by-quota-005 \
  --ignore-not-found

kubectl -n resource-validation-lab-005 get resourcequota,limitrange

# Only after completing Labs C/D and verifying sole ownership of the namespace.
kubectl -n resource-validation-lab-005 get pods,jobs,networkpolicies
kubectl delete namespace resource-validation-lab-005
~~~

**Conclusion:** admission protects **declared configurations**; it does not prove kubelet/runtime enforces CPU/memory cgroups once workloads run. Runtime evidence and neighbor SLIs from the other labs are still required. **Never** intentionally cause OOM or node saturation to test eviction.

## 17. Acceptance Matrix for Resource Isolation and Noisy-Neighbor Tests

| Control | Positive / Evidence | Negative / Failure Criteria |
| --- | --- | --- |
| Docker CPU cap | `HostConfig` and `cpu.max`/`cpu.stat` | Missing cap or wrong scope → `FAIL`/`UNVERIFIED` |
| Docker memory cap | `HostConfig`, `memory.max`/events | Missing cap → `FAIL`; never force OOM |
| Docker PID cap | `PidsLimit`/`pids.max` | Missing PIDs limit → `FAIL` |
| Docker network none | `NetworkMode none`, no socket mount | Never use host networking to fix failures |
| K8s `ResourceQuota` | Small Pod admitted and budget tracked | Over-quota Pod dry-run must DENY |
| K8s `LimitRange` | Pod limits within min/max | 1 CPU / 512Mi memory dry-run must DENY |
| K8s Pod Security | Non-root, ALL caps drop, seccomp, RO rootfs | `/etc` write blocked; no runtime sockets |
| Co-location | Job/neighbor share `nodeName` | Different node/Pending → `INCONCLUSIVE` |
| Controlled load | 100m, 12s Job, no retry | Overbudget or `DeadlineExceeded` → STOP |
| Neighbor p95/errors | Within predefined guardrails | Regression/5xx → `REVIEW`/`FAIL` |
| Recovery | Readiness/p95 recovers | Residual impact → investigate |
| Node health | Zero new pressure | Memory/Disk/PIDPressure → STOP |
| Agent/metrics | Complete Pod times, counters, samples | Missing source → `INCONCLUSIVE` |
| Cleanup | Only lab resources deleted | Never touch other workloads |

Record verdicts **separately** instead of a single overall PASS label:

~~~text
POLICY_ADMISSION: PASS | FAIL | UNVERIFIED
RUNTIME_CPU_CAP: PASS | FAIL | INCONCLUSIVE
RUNTIME_MEMORY_CAP: PASS | FAIL | INCONCLUSIVE
NEIGHBOR_COLOCATION: PASS | FAIL | INCONCLUSIVE
NEIGHBOR_LATENCY: PASS | FAIL | INCONCLUSIVE
NEIGHBOR_ERROR_RATE: PASS | FAIL | INCONCLUSIVE
NODE_PRESSURE: NONE_OBSERVED | DETECTED | UNVERIFIED
SECURITY_POSTURE: PASS | FAIL | UNVERIFIED
FINAL: GO | HOLD | STOP_AND_INVESTIGATE
~~~

If a mandatory source is missing, **never issue GO** just because the rest of the dashboard is green. Only an exception with an owner, scope, and expiration date can adjust a release gate per policy.

## 18. Reading Telemetry Accurately: CPU Throttling, OOM, Node Pressure

### 18.1. Prometheus/cAdvisor (If Already Deployed by Platform)

Reference PromQL—**run only if the exporter exposes both matching metrics and labels**:

~~~promql
sum by (namespace, pod) (
  rate(container_cpu_cfs_throttled_periods_total{
    namespace="resource-validation-lab-005", container!="", pod!=""
  }[5m])
)
/
clamp_min(
  sum by (namespace, pod) (
    rate(container_cpu_cfs_periods_total{
      namespace="resource-validation-lab-005", container!="", pod!=""
    }[5m])
  ),
  0.001
)
~~~

**Explanation:** this calculates the ratio of throttled periods, not CPU utilization % or direct p95 latency. A 5-minute rate window is also **too wide** to isolate a 12-second Job unless scrape intervals align; when needed, use cgroup counter deltas/timestamps at appropriate resolution. Never fabricate metrics by guessing field names.

### 18.2. Combining Multiple Sources

- **CPU:** usage, quota/period, throttle delta, run queue, requests/limits, HPA utilization (typically usage/request).
- **Memory:** `memory.current`/working set, `memory.events oom_kill`, `LastState OOMKilled`, `restartCount`, node `MemoryPressure`.
- **Ephemeral storage:** local disk/inodes, Pod ephemeral-storage request/limit, `emptyDir`, container logs, `DiskPressure`.
- **I/O:** StorageClass/PVC device latency, queue depth, read/write IOPS, provider QoS, kubelet volumes.
- **Network:** CNI flows, bandwidth/conntrack, DNS latency; NetworkPolicy is not a bandwidth cap.
- **Application:** p95/p99, 5xx, throughput, queue depth, timeouts, and business SLIs.
- **Collector:** scraped metrics coverage, dropped events, timestamp skew, kernel/sandbox compatibility.

A Pod showing CPU throttling without neighbor p95 degradation does not prove all forms of contention are isolated. Likewise, **`memory.current`** is not the application heap RSS, and **working set** is not a hard memory reservation. State metric sources and scopes clearly.

### 18.3. Data Quality

When a Pod restarts, cgroup counters can reset; under gVisor or VM runtimes, host probes may miss guest behavior. A 12-second Job under a 30-second scrape interval can lose most of its trace. Pod names can be reused, so correlation requires **Pod UID, container ID, node, and event timestamps**.

**Seeing zero OOM/pressure in a short test does not prove it cannot occur** under real load. Without sufficient samples and healthy collectors, the honest verdict is **`INCONCLUSIVE`**.

## 19. Mitigating Noisy Neighbors Across Multiple Control Layers

### 19.1. Defense from Application to Node

1. **Application:** bound request body size, processing complexity, timeouts, worker/concurrency counts, and queue depths; apply backpressure and per-tenant rate limits.
2. **Container:** non-root, drop caps, seccomp, read-only rootfs where compatible; evidence-based memory/PIDs/ephemeral-storage caps; workload-appropriate CPU quotas.
3. **Kubernetes admission:** `ResourceQuota`, `LimitRange`, Pod Security, RBAC; review default resources per workload.
4. **Scheduling:** telemetry-based requests; separate node pools/classes for batch jobs vs. latency-critical services, topology spread, taints/tolerations, and `podAffinity`/anti-affinity as needed.
5. **I/O:** StorageClass, CSI backend QoS/IOPS, and capacity; never rely solely on `ephemeral-storage` limits to protect PVC latency.
6. **Network:** CNI traffic shaping or provider network QoS where available; NetworkPolicy governs allowed flows, not throughput caps.
7. **Autoscaling:** configure HPA/VPA/KEDA per application SLI, quota/node headroom, and workload profile; add guardrails against runaway scaling.
8. **Resilience:** proper readiness/startup/liveness probes, `PodDisruptionBudget`, graceful termination, retries with backoff, and circuit breakers.
9. **Observability:** resource metrics and neighbor SLIs, kubelet node conditions, event drops; dashboards with owners and runbooks.

### 19.2. Should CPU Limits Always Be Set?

**There is no single answer.** For **untrusted or batch jobs**, a low hard CPU cap and short timeout bound blast radius. For **latency-sensitive APIs**, however, an overly tight CPU quota can cause tail latency even when the node has idle CPU. Some teams combine well-measured CPU requests without CPU limits on trusted services, backed by dedicated node pools, quotas, policies, and monitoring—an **architectural decision driven by threat model**, not a default exemption.

- Dropping CPU limits on untrusted workloads can increase contention.
- Raising CPU limits recklessly can cut throttling while shifting pressure onto neighbors.
- Over-inflating CPU requests can leave Pods Pending, waste capacity, or block scheduling.
- Guaranteed QoS lowers some eviction risk but provides no tail-latency SLO or I/O cap.
- Application-level concurrency/work-size limits remain necessary alongside cgroup limits.

**Decisions must rest on measurements and testing on the target node/runtime**, not copying one resource spec across all services.

### 19.3. Never Expand Privileges Just to Pass a Test

When workloads fail due to permissions or resource pressure, never resolve it by:

- enabling `privileged`/`hostPID`/`hostNetwork` or `hostPath`;
- mounting Docker/containerd sockets;
- running `chmod 777` on host mounts;
- disabling seccomp/Pod Security/NetworkPolicy/TLS verification;
- setting oversized requests/limits or deleting `ResourceQuota` on shared clusters.

Match root causes to the right fixes:

| Root Cause | Remediation Path |
| --- | --- |
| Unbounded app processing | Bound inputs/concurrency/queues; optimize algorithms |
| Insufficient CPU quota | Tune quotas/requests against latency and load |
| Rising memory usage | Fix leaks/caches, sizing, and heap limits |
| Disk/inode pressure | Log rotation, temp-file lifecycle, disk accounting |
| High PVC latency | CSI/storage QoS, pool separation, or volume capacity |
| Network/DNS congestion | CNI/ingress/egress shaping and connection limits |
| PID exhaustion | Node `podPidsLimit`, threadpool caps, and runtime configs |
| Same-node noisy neighbor | Dedicated pools, scheduling policy, isolation |
| Tool lost telemetry | Restore observability coverage rather than loosening security |

## 20. Runbook When a Protected Neighbor Degrades During Testing

**Scenario:** while `bounded-load` runs, the protected neighbor's p95 jumps, HTTP 5xx or restarts appear, or node pressure triggers. Prioritize **stopping the load source** and protecting workloads—never prolong the test just to collect extra samples.

### 20.1. Stop, Collect Evidence, and Contain

1. Record **UTC timestamp**, cluster/context, namespace, Job Pod UID, protected Pod UID, `nodeName`, image references, rule/policy version, and owner.
2. **Stop the lab-owned contender Job**; never delete the protected Pod or another team's workload.
3. Inspect protected Pod Ready/`LastState`/`RestartCount`, Events, app latency, CPU/memory/PIDs, and node conditions.
4. Verify co-location and time overlap; if nodes differed or the Job finished early, classify as test setup failure.
5. If node shows MemoryPressure/DiskPressure/PIDPressure, contact platform/on-call; do not alter host kubelet/cgroups without authorization.
6. Preserve metric CSVs, resource manifests, Job logs, and snapshots per retention policy; never record raw credentials.
7. Measure recovery after load stops; if p95/errors fail to recover, investigate I/O/network/app background tasks.
8. Issue **HOLD/ROLLBACK** and open an owner-assigned remediation ticket.

### 20.2. Observation Commands in the Lab Namespace Only

~~~bash
kubectl -n resource-validation-lab-005 delete job \
  bounded-load-005 --ignore-not-found

kubectl -n resource-validation-lab-005 get pods -o wide

kubectl -n resource-validation-lab-005 describe \
  pod/protected-neighbor-005

kubectl -n resource-validation-lab-005 get events \
  --sort-by=.metadata.creationTimestamp

kubectl -n resource-validation-lab-005 describe \
  resourcequota rv-budget-005
~~~

**In production incidents:** never copy lab namespace/job deletion commands verbatim. Make containment decisions per incident policy, controllers/GitOps, and proper authority; if deliberate resource-exhaustion DoS is suspected, correlate with runtime events, input logs, tenant identities, and network flows.

### 20.3. When to Escalate Incident Severity

| Indicator | Response Level |
| --- | --- |
| Mild p95 rise, same-node Job, fast recovery | Sizing/isolation review |
| Neighbor loses Ready or sustained HTTP 5xx | STOP and availability incident |
| Pod OOMKilled/Evicted or node pressure | STOP; triage node memory/disk/PIDs |
| Admission allowed resources over budget | Policy gap / security remediation |
| Container accessed runtime socket/`hostPath` against policy | Security escalation; do not mount more sockets |
| Anomaly vanishes after Job stops | Useful correlation, not sole-cause proof |
| Agent lacks metrics or drops events | Observability coverage incident |
| Node fails to recover after Job stops | Investigate storage/network/daemons/apps; engage SRE |

### 20.4. Post-Mortem and Prevention

- Open a remediation PR tuning requests/limits or application concurrency.
- Add alerts for quota exhaustion, node pressure, CPU throttling, and neighbor SLOs.
- Separate batch workers from frontends when contention profiles diverge.
- Re-check HPA/KEDA/PDBs, startup/readiness probes, and headroom.
- Re-run tests in staging with time windows, guardrails, and repeated controls.
- Maintain exception review schedules, owners, and expiries, preserving release artifact/image provenance.
- Never crank up load on a shared cluster simply because a prior test showed no measurable difference.

## 21. Symptom-Based Troubleshooting

| Symptom | Possible Cause | Safe Diagnostic Path |
| --- | --- | --- |
| Pod rejected immediately at creation | `ResourceQuota`/`LimitRange`/PSA | Read admission error; describe quota/range |
| Job Pending | Unmet affinity, quota, or node capacity | Check Events and `nodeName`; do not drop affinity |
| Two Pods on different nodes | Wrong label/selector or Pod recreation | Compare Pod UIDs/labels/`nodeName`; `INCONCLUSIVE` |
| Docker rejects `--memory-swap` | Kernel/daemon/rootless/VM behavior | `PLATFORM_UNSUPPORTED`; do not remove all limits |
| `NanoCpus` differs from expectation | Different CPU controller representation | Check `HostConfig` and `cpu.max`/quota/period |
| `docker stats` empty | Container exited or missing controller | Sample in proper window; never fabricate metrics |
| `kubectl top` fails | Metrics API not deployed | Use existing collector; record coverage gap |
| p95 fluctuates even before Job runs | Port-forward jitter, background node load | Repeated baseline/controls and timestamps |
| Pod Ready yet requests slow | Probe does not reflect business endpoint | Use app SLIs/contract tests |
| High CPU throttling, low avg usage | Bursty CPU vs. period quota | Collect counter deltas and request traces |
| OOMKilled yet memory graph looks normal | Scrape interval missed spike or wrong metric scope | `memory.events`, `lastState`, node conditions |
| Evicted before hitting memory limit | Kubelet node pressure | Pod reason, Node Memory/Disk/PIDPressure |
| Logs fill disk | Rotation/ephemeral accounting/`emptyDir` | Check kubelet/disk/inodes; never fill disk to test |
| Contender NetworkPolicy yet traffic flows | CNI unenforced / node traffic exception | CNI policy/flow logs; do not infer egress blocked |
| HPA does not scale | Quota, scheduler, missing CPU requests/metrics | HPA conditions/Events and resource budget |
| QoS Guaranteed yet latency spikes | QoS does not guarantee IO/cache/network SLO | App, storage, CNI, CPU metrics |
| gVisor lacks `runc`-style cgroup counters | Sandbox/guest kernel abstraction | Runtime-specific observability |
| Pressure happens outside Job window | External source, collector clock skew | Align event timestamps, node, and process identity |
| p95 PASS on 20 samples | Sample size and load too small | `INCONCLUSIVE_LOW_SIGNAL`; repeat in staging |
| New image changes CPU usage | OS/library/runtime regression | Compare image digest, SBOM, baseline, canary |
| Cleanup deletes logs/Job | Evidence not saved before deletion | Retain metadata/logs per policy before cleanup |

**Debugging workflow:** (1) confirm environment/permissions, (2) verify admission, (3) confirm right node/runtime/cgroup scope, (4) confirm load/time budget and overlap, (5) read telemetry and guardrails, (6) classify result, (7) fix the exact failure domain, (8) retest safely.

## 22. Resource-Limit Security Validation Checklist

### Threat Model and Preflight

- [ ] Distinguish protected neighbor, contender, node/pool, and shared CPU/RAM/IO/network.
- [ ] Confirm cluster/Docker context is staging and operator holds authorization.
- [ ] Owner/on-call, change window, node headroom, stop conditions, and cleanup plan defined.
- [ ] Images approved; no untrusted images/`privileged`/`hostPath`/sockets.
- [ ] Test enforces hard CPU/memory/PID/time quotas; no OOM/fork bombs/disk filling.
- [ ] Pre-load baseline p95/errors/throughput and Node Conditions captured.
- [ ] Thresholds fixed beforehand, never adjusted after viewing results.

### Checking the Resource Contract

- [ ] `requests`/`limits.cpu` and `memory` match application profile.
- [ ] Understand Guaranteed/Burstable/BestEffort QoS and QoS limits.
- [ ] `ResourceQuota` and `LimitRange` enforced on test namespace.
- [ ] Pods run non-root, seccomp `RuntimeDefault`, ALL caps dropped, RO rootfs where appropriate.
- [ ] ServiceAccount token not auto-mounted if unused; no Docker/containerd sockets.
- [ ] `emptyDir` and local ephemeral-storage bounded properly with log rotation.
- [ ] PIDs/FD/IO/network controls tracked separately where PodSpec lacks portable hard caps.
- [ ] Cgroup version/runtime backend confirmed; host vs. container metrics not conflated.

### Labs and Negative Tests

- [ ] Lab A: CSV baseline/recovery GATE PASS, interference GATE FAIL.
- [ ] Lab A: HTTP 503 fails the gate even when latency looks normal.
- [ ] Lab B: Docker 0.25 CPU, 96Mi memory, 32 PIDs, network none, self-terminating job.
- [ ] Lab B: Inspect/cgroup counters collected, or unsupported status documented.
- [ ] Lab C: `ResourceQuota`/`LimitRange`/Pod Security applied to dedicated namespace.
- [ ] Lab D: Bounded 100m/12s Job with required `podAffinity` to same node.
- [ ] Lab D: Baseline–under-load–recovery measured and CSVs/Job logs/Pod UIDs saved.
- [ ] Lab D: `nodeName` and actual Job execution window verified to match.
- [ ] Lab E: Over-`LimitRange` Pod rejected via dry-run for the exact reason.
- [ ] Lab E: Over-`ResourceQuota` Pod rejected via dry-run for the exact reason.
- [ ] Zero test commands accessed host Secrets, Docker sockets, or real node storage.
- [ ] Only owned resources cleaned up without disturbing others' evidence.

### Conclusions and Operations

- [ ] CPU throttling, memory events, pressure, p95, and error rates assessed independently.
- [ ] Never infer "zero noisy-neighbor risk" from a single low-load/20-sample test.
- [ ] Missing metrics, node mismatch, missed time window, or sandbox gaps → `INCONCLUSIVE`.
- [ ] GO/HOLD/STOP record includes owner, exception expiry, and remediation tickets where needed.
- [ ] Runbook exists to stop contenders without deleting protected neighbors.
- [ ] CI/policy validation, node runtime canaries, and revalidation triggers for kernel/CRI/CNI/CSI changes exist.
- [ ] Application and platform monitoring active post-rollout, not just admission policy.

## 23. Case Study: Batch Worker Slowing Down Payments API

A multi-tenant cluster runs three components:

- **`payments-api`:** 2 replicas, strict latency SLO; some requests query a database.
- **`report-generator`:** batch Pod processing documents, frequently creating temp files and CPU bursts; CPU request 10m, no memory limit, unbounded concurrency.
- **`security-agent`:** node agent collecting metrics and audit logs on the same node pool.

After `report-generator` receives a large job, `payments-api` p95 jumps 40%, one replica restarts, kubelet reports **`DiskPressure`**, HPA tries adding replicas, yet namespace `ResourceQuota` is exhausted. A new SBOM for `report-generator` shows an upgraded parsing library that increased CPU consumption. An SRE suggests deleting the `LimitRange` and granting `privileged` to the worker to "fix it."

### 23.1. Tasks

1. Diagram trust boundaries across containers, nodes, namespaces, disk/I/O backends, and workload identities.
2. Classify indicators: CPU throttling, memory pressure, `DiskPressure`, HPA quota, and application regression.
3. Determine whether `payments-api` and `report-generator` **share the same node** or merely the same cluster.
4. List required metadata: Pod UID, container ID, `nodeName`, image digest, resources, QoS, events, and timestamps.
5. Explain why a 10m CPU request does not keep the worker from consuming more than 10m CPU.
6. Design new requests/limits for the batch job from telemetry instead of guesswork.
7. Propose concurrency bounds, queue/rate limits, input size limits, and graceful timeouts.
8. Distinguish `ResourceQuota` budgets from physical node capacity and PVC IOPS QoS.
9. Design negative tests for `LimitRange`/Quota **without triggering OOM or disk filling**.
10. Design a baseline/contender/recovery experiment with guardrails, co-location, and a time box.
11. Inspect cgroup v2 `cpu.stat`/`memory.events` and Kubernetes OOM/eviction signals.
12. Explain why a Guaranteed QoS Pod can still suffer latency regression.
13. Propose node pool separation/anti-affinity or storage QoS based on blast radius.
14. Evaluate whether to retain CPU limits on `payments-api` given its SLO and requests.
15. Investigate whether the dependency/image update increased workload complexity or runtime consumption.
16. Draft a STOP/rollback runbook with alerts and recovery guardrails.
17. Refute the proposal to enable `privileged`/`hostPath`/remove `ResourceQuota`.
18. Write a GO/HOLD/STOP verdict citing evidence, confidence level, and observability gaps.

### 23.2. Rubric

| Criterion | Evidence |
| --- | --- |
| Threat model | Identifies shared CPU/memory/PID/disk/IO/network boundaries |
| Admission | Includes quota/range and negative dry-run tests |
| Scheduling | Requests/QoS, node co-location, headroom |
| Runtime | Cgroup quota/memory events, Pod reasons, node pressure |
| Neighbor effect | p95/errors across baseline/loaded/recovery with aligned timestamps |
| Safe testing | Resource/time caps, no OOM/fork/disk fill, stop conditions |
| Root cause | Separates app bug, new image, I/O/backend, and node capacity |
| Prevention | Backpressure, resource policies, isolation/node pools |
| Incident response | Stops the right workload, preserves evidence, owner-led recovery |
| Conclusion | Never self-marks PASS when metrics are missing or Job ran on another node |

### 23.3. Self-Check Questions

1. Why can a non-root container with a signed image still cause a CPU DoS?
2. How do CPU request and CPU limit differ?
3. Why can a low CPU limit increase tail latency?
4. Does CPU throttling automatically kill a container?
5. How do `OOMKilled`, `Evicted`, and `CrashLoopBackOff` differ?
6. Does Guaranteed QoS guarantee immunity from eviction?
7. Why are Kubernetes resource requests not dedicated physical RAM?
8. Can Pod PIDs be capped via a standard `resources.limits.pids` field?
9. Does an `ephemeral-storage` limit automatically block PVC IOPS contention?
10. Which resource is `emptyDir.medium: Memory` charged against?
11. Does NetworkPolicy limit bandwidth?
12. Which impacts does `ResourceQuota` prevent, and which does it not prevent?
13. Why confirm same-node placement before concluding a noisy-neighbor effect?
14. Why are 20 HTTP samples insufficient to prove an SLO under real traffic?
15. Without `metrics-server`, can you mark `RUNTIME_VALIDATION_PASS`?
16. Does the rate of CPU throttled periods equal the % of time requests were delayed?
17. Why are cgroup v2 `memory.events` and `pids.max` useful yet insufficient?
18. When a test Job exits before measurements finish, what should you conclude?
19. Why must an HTTP 503 count toward error rate even if `curl` connected?
20. Why is deleting quotas or enabling `privileged` the wrong fix for resource pressure?
21. Can `runc` and gVisor results be compared as identical instrumentation?
22. What does a PASS from server-side dry-run prove?
23. When Node `DiskPressure` appears, what action should operators prioritize?
24. Why record exact image digests, Pod UIDs, and nodes in reports?

## 24. References and Key Takeaways

**Verify syntax and features against your organization's exact Docker/Kubernetes versions and backends:**

- Kubernetes — Resource Management for Pods and Containers: https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/
- Kubernetes — Resource Quotas: https://kubernetes.io/docs/concepts/policy/resource-quotas/
- Kubernetes — Limit Ranges: https://kubernetes.io/docs/concepts/policy/limit-range/
- Kubernetes — Pod Quality of Service Classes: https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/
- Kubernetes — Node-pressure Eviction: https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/
- Kubernetes — Assign Pods to Nodes / Affinity: https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/
- Kubernetes — Network Policies: https://kubernetes.io/docs/concepts/services-networking/network-policies/
- Kubernetes — Jobs: https://kubernetes.io/docs/concepts/workloads/controllers/job/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — HPA: https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/
- Docker — Runtime resource constraints: https://docs.docker.com/engine/containers/resource_constraints/
- Docker CLI — docker stats: https://docs.docker.com/reference/cli/docker/container/stats/
- Linux kernel — Control Group v2: https://docs.kernel.org/admin-guide/cgroup-v2.html
- Prometheus — Query Functions: https://prometheus.io/docs/prometheus/latest/querying/functions/

### Key Takeaways

- **Resource limits are availability security:** a container escape is not required to degrade a neighbor's SLO.
- **Requests guide scheduling/weights; limits act as hard caps depending on resource/controller.** CPU throttling differs from memory OOM and node eviction.
- **`ResourceQuota`/`LimitRange` are admission policies, not SLO guarantees**, and do not directly cap PVC IOPS or network bandwidth.
- **Noisy-neighbor tests require the right shared domain**, verified co-location, aligned time windows, baseline, and recovery.
- **Safety before stress:** Jobs have CPU/memory/PID/time budgets and stop conditions, never triggering OOM/fork bombs/disk filling in shared clusters.
- **Multi-source evidence:** cgroup metrics, Pod status/Events, node conditions, p95/errors, image/resource revisions, and collector health.
- **An undersized test may be `INCONCLUSIVE` even with zero observed regression**; never label that zero risk.
- **When a test causes impact**, stop the contender, preserve evidence, and fix the root cause—never enable `privileged`, `hostPath`, or delete policies to make errors vanish.
