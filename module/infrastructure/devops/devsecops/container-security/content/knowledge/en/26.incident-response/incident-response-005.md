# Preserving Evidence Before Stopping or Deleting a Container

> **Chapter:** Incident Response  
> **Lesson:** Preserving Evidence Before Stopping or Deleting a Container  
> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — protecting containers across the entire build, distribution, and operations lifecycle: image hardening, CVE/SBOM/provenance, registries, Linux privileges, secrets, Pod/Kubernetes security, runtime monitoring, and incident response.

## 1. Scenario: A "Quick Fix" Makes Traces Vanish

At 01:20 UTC, monitoring detects an application container invoking a shell outside its process baseline with abnormal outbound connections. Fearing the workload is hijacked, the on-call immediately runs `docker stop` followed by `docker rm`. In Kubernetes, someone else proposes `kubectl delete pod --force --grace-period=0` and letting the Deployment spin up a new Pod.

Those actions might be necessary to **stop ongoing harm**, yet they can also wipe critical evidence:

- The process tree, open sockets, network namespace, and RAM-only data cease to reflect the original state.
- A deleted container loses its writable layer and metadata per runtime mechanics; local logs may disappear or rotate away.
- `emptyDir` and Pod-local temporary data vanish when the Pod is removed; the replacement Pod gets a **new UID and container ID**.
- `kubectl logs --previous` can only reference the immediately preceding container instance under specific conditions, and is not a durable forensic archive.
- Docker named volumes, Kubernetes PVCs, and external logs have different lifecycles; they are **neither automatically deleted like** the writable layer **nor guaranteed to provide consistent snapshots**.
- Attempting to collect "evidence" via `kubectl exec` or an ephemeral debug container spawns new processes and alters `atime`, the process tree, file contents, or audit history.

**Principle:** Before stopping, restarting, scaling, evicting, deleting a container/Pod, or replacing a node, **urgently assess the risk of ongoing harm**, identify potentially lost evidence, and collect essential artifacts in the least scene-altering way. However, **never delay isolation** during active exfiltration, destruction, or severe safety threats: document the rationale and timestamp when containing before full acquisition.

### Learning Objectives

After this lesson, learners can:

1. Distinguish evidence preservation, containment, eradication, and recovery; order actions by urgency.
2. Prioritize evidence by **volatility**: memory/process/network state, container writable layer, Pod metadata, logs/events/audit, volume/registry/image artifacts.
3. Capture immutable IDs: cluster, node, namespace, Pod UID, container ID, image digest, runtime handler, and Deployment/ReplicaSet owner.
4. Explain the effects of `docker stop/rm/prune/commit/export/save` and `kubectl delete/rollout restart/scale/drain` on evidence.
5. Collect **read-only metadata/logs** first, limiting `exec`/debug; maintain chain of custody, hashes, and UTC timelines.
6. Distinguish writable layers from bind mounts, Docker named volumes, `emptyDir`, PVCs, CSI snapshots, object storage, and external telemetry.
7. Design strategies to preserve memory/node/CRI evidence via authorized operators and approved forensic tools.
8. Practice Docker and Kubernetes labs with synthetic data, collecting artifacts before cleanup and verifying hashes/retrievability.
9. Prevent leaking Secrets, PII, API tokens, or customer data in evidence packages, reports, and handoff channels.
10. Build a "triage → preserve → contain → analyze → recover" playbook, track coverage gaps, and coordinate IR/legal/platform owners.

**Prerequisites:** understanding of Docker containers, Kubernetes Pods/Deployments, PVCs/volumes, `docker`/`kubectl` commands, RBAC, and image digests. Labs in this lesson run on **authorized test machines/clusters** using harmless markers. This lesson does not access production nodes, dump real memory, create privileged/HostProcess Pods, or use real malware or credentials.

## 2. Two Objectives to Balance: Preventing Harm and Retaining Evidence

Every IR decision solves a conflict:

| Objective | Benefit | Impact/risk |
| --- | --- | --- |
| Keep container running to observe | Captures process/socket/memory state; extends timeline | If actively exploited, attacker continues exfiltrating/pivoting |
| Isolate network promptly | Cuts egress/lateral movement, protects Secrets and customers | Alters TCP/network state; disrupts app, may drop volatile traces |
| Stop/kill container immediately | Halts malicious process if no faster measure exists | RAM/sockets/live process state lost; app may write/cleanup on SIGTERM |
| Delete Pod/container immediately | Removes suspected workload, controller may recover | Writable layer/`emptyDir`/Pod state lost; runtime traces may be garbage-collected |
| Snapshot volume/VM at valid point | Preserves storage state before alteration | Not automatically app-consistent; lacks RAM or all ephemeral data |
| Collect local logs/metadata | Fast, usually low-impact | May expose Secrets/PII; log retention/race conditions |

**No rigid order fits every incident.** If an attacker is deleting data or exfiltrating credentials, the incident commander may order egress blocking before memory capture; log **who decided, why, when, what was done, and which evidence was lost**.

### 2.1. Distinguishing Four Phases

- **Triage:** intake alert, determine scope and urgency.
- **Preservation/acquisition:** ensure verifiable data regarding source, time, and integrity.
- **Containment:** reduce ongoing attack capability; may need to precede certain acquisition steps.
- **Eradication/recovery:** patch vulnerabilities, rotate credentials, rebuild images/nodes, redeploy, and restore operations.

Proceed to lifecycle-destroying workload changes only after saving critical evidence and making an accountable containment decision. In extreme emergencies, containment comes first, with the exception explicitly documented.

## 3. Evidence Volatility: Practical Priority Order

| Data category | Examples | When lost/altered? | Priority |
| --- | --- | --- | --- |
| **Memory & processes** | Process list, parent/child, loaded code, open descriptors, in-memory keys, connections | Process exit, node reboot, agent/crash, cleanup | Very high; requires specialist handling if capturing memory |
| **Live network** | Socket state, conntrack, ephemeral connections, DNS cache | Container/Pod termination, network isolation, NAT timeout | Very high if exfiltration is involved |
| **Container live runtime state** | PID/UID/cgroup, CRI task/sandbox IDs, runtime state, mount namespaces | Stop/delete/restart, CRI garbage collection | High |
| **Writable layer** | Files written after image startup, action traces | `docker rm`/runtime GC, Pod restart/recreate | High |
| **Pod-local ephemeral storage** | `emptyDir`, projected content, temporary directories | Pod deleted/evicted, node loss, volume cleanup | High |
| **Local container logs** | stdout/stderr, previous instance logs | Log rotation, restart/delete, node GC | High |
| **Kubernetes API objects/events** | PodSpec/status, events, owner refs, annotations | Object deleted/rotated; Events have TTL/retention | High |
| **External audit/telemetry** | API audit, Falco/EDR, CNI flows, DNS/proxy/SIEM | Backend retention, ingestion drops, access expiry | High, though usually more durable |
| **Persistent volumes** | Docker named volumes, Kubernetes PVC/CSI | Retention/reclaim policy, cleanup/overwrite, backup | Medium–high depending on type |
| **Registry artifacts** | OCI image digest, SBOM, signature, provenance, scan results | Registry retention/garbage collection, key rotation | Usually collectible later if retained |
| **Source/CI/CD evidence** | Git commits, build logs, deployment approvals, pipeline identity | Log expiry or force-push/cleanup | Collect in parallel by appropriate team |

This order is a **volatility guide**, not a fixed forensic checklist. If the platform already runs EDR memory capture and an immutable log store, prioritize those sources. If an app is wiping a PVC or running ransomware, snapshotting/quarantine may be more urgent than the process tree.

## 4. Accurately Identifying the Scene Before the Container Vanishes

In Kubernetes, Pod names can be reused by Jobs/StatefulSets, or a Deployment's new Pod can carry identical labels. Container IDs change on every restart. **Never use Pod name alone as the primary evidence key.**

### 4.1. Identification Fields to Record

| Field | Reason |
| --- | --- |
| Case ID, incident severity, and UTC discovery time | Links events and artifacts |
| Cluster name/context/UID per authorized inventory | Prevents confusing multiple clusters |
| Namespace, Pod name, **Pod UID** | Locks Pod identity across lifecycle |
| Container name and **full container ID** | Distinguishes restarts, init/sidecar/debug containers |
| Node name, node OS/kernel, CRI version (per access) | Collects logs/runtime evidence from the exact node |
| Image reference **and `imageID`/digest** | Mutable tags do not identify executed bytes |
| Pod `ownerReferences`, Deployment/ReplicaSet/Job UID | Identifies controllers that may recreate the Pod |
| ServiceAccount and namespace policies | Blast radius toward Kubernetes API |
| RuntimeClass/handler if present | Selects proper isolation boundary |
| IP, DNS, network policies, and external destinations | Correlates egress/lateral movement |
| Volume/mount mappings, PVC/CSI IDs, snapshot support | Prevents losing disk evidence |
| Alert IDs, telemetry sources, and time window | Correlates audit/EDR/logs |
| Collector, tool/version, and command | Reproducibility/chain of custody |

### 4.2. Never Disseminate Raw Sensitive Metadata

`docker inspect` can expose `Config.Env`, mount paths, labels, and registry configs; `kubectl get pod -o yaml/json` can contain inline environment variables, token references, `imagePullSecret` names, or owner data. **Store originals in a controlled investigation zone**, and share only reviewed/redacted copies. Never paste raw outputs into general tickets/chat.

## 5. Chain of Custody: Provenance, Integrity, and Access Control

**Chain of custody** is the documented record of **who** collected/received/handled evidence, **when**, **where**, **with which tool**, and **how it was transferred**. Hashes detect altered bytes, yet **hashes do not prove a file was collected properly or that clocks/tools were trustworthy**.

Every evidence item should document:

- Case/asset ID and alert link; IDs can combine incident ID + sequential number.
- Source (cluster, namespace, Pod UID, node, container ID, volume/snapshot ID).
- UTC acquisition start/end; timezone and clock sync source.
- Operator and privilege/credential type used, per internal audit mechanisms.
- Command/agent/tool with exact version and flags affecting output.
- Output path, file size, and cryptographic checksum (SHA-256 is standard).
- Acquisition conditions: Pod still running? Network isolation active? Dropped events? Snapshot consistency guarantees?
- Any scene-altering actions (`exec`, `pause`, FS freeze, snapshot, restart).
- Recipient, storage location, classification (PII/Secret), retention/legal hold, and ACLs.
- Limitations: unable to capture RAM, missing audit, rotated local logs, clock skew, runtime GC ran.

**Principle:** never modify originals after hashing; analyze copies with logged operations. Only authorized personnel may decrypt/access evidence; redacted copies must be labeled **derivative**, hash-linked to the original, and never overwrite originals.

## 6. Scene Coordination and Legal/Privacy Decisions

### Minimum Roles

- **Incident commander:** decides system safety vs. evidence collection priority, approves containment/rollback.
- **Platform/SRE operator:** understands Kubernetes/CRI, node/volume/snapshots, and availability impact.
- **Security investigator:** drafts collection plan, preserves evidence, and builds timeline.
- **Service owner:** verifies business logic, planned maintenance/debugging, and service recovery.
- **Privacy/legal/compliance:** engaged when legal hold, breach notification, customer data, or regional compliance applies.

If a full team is absent, explicitly record who holds each role in the ticket. Never assume root on nodes or access customer data merely to conduct forensics; use controlled, audited, time-bound break-glass paths.

### 6.1. How to Collect and Store Secrets

Memory dumps, `docker inspect`, `kubectl describe`, environments, volume snapshots, or command history **can contain credentials/PII**. Never export those values into tickets, course notes, shared terminals, or public artifacts. Evidence stores require encryption, least-privilege IAM/RBAC, retention/legal hold, and access logging. Rotate/revoke credentials at the issuer/provider upon exposure risk; merely deleting a Kubernetes Secret object is insufficient.

## 7. "Do Not Do" Rules During Initial Collection

Absent a specific IR decision, avoid:

- `docker rm -f`, `docker system prune`, `docker volume prune`, `docker image prune`.
- `docker stop`, `docker restart`, `docker kill`, or `docker commit` as a "complete forensic copy."
- `kubectl delete pod`, `kubectl replace --force`, `kubectl rollout restart`, `kubectl scale deployment --replicas=0`.
- `kubectl drain`/node reboot/reimage before evaluating volatile evidence and controller behavior.
- Installing `curl`/`tcpdump`/`strace` into a suspected compromised container, or running unapproved shells/debugging.
- Altering ACLs/permissions, `chmod`/`chown`, writing new files, or launching privileged/hostPath Pods merely to investigate.
- Running overly broad `docker cp`/`kubectl cp` without assessing data classification, archive contents, file access side effects, and tools required inside the container.
- Taking screenshots as sole evidence while omitting raw machine-readable metadata and hashes.

**Exception:** during active severe damage, containment may outpace acquisition. That decision requires an accountable owner and a documented record of "evidence expected to be lost."

## 8. Distinguishing Snapshot, Copy, Export, and Forensic Acquisition

| Action | What it preserves | Excluded / risks |
| --- | --- | --- |
| API object export | PodSpec/status/metadata at query time | Memory, live sockets, image layers, volume contents |
| `docker inspect` | Container config/state metadata | Process RAM, long-term logs, volume data |
| `docker logs` | Logs retrievable via logging driver | Process activity, file diffs, rotated segments already purged |
| `docker diff` | List of changed paths in writable layer per engine | File contents, volume data |
| `docker cp` | Selected files/directories from container filesystem | Not a monolithic disk image or consistent snapshot |
| `docker export` | Tar of container filesystem (excludes volumes) | Omits image metadata/volume data, not a memory snapshot |
| `docker image save` | **Image** layers/metadata | Live writable layer, runtime state, volumes |
| `docker commit` | New image from container filesystem changes | Captures no memory, excludes mounted volumes; creates artifacts/alters scene |
| CSI VolumeSnapshot | Storage volume state at snapshot time when driver supports | Excludes `emptyDir`, process RAM, image layer, or app consistency |
| VM/disk snapshot | Disk/VM image per platform | Does not necessarily capture RAM, does not replace API/audit logs |
| Container pause | Temporarily halts process scheduling per runtime | Produces no **forensic image file**; alters live state and availability |
| Cordon node | Blocks scheduling new Pods onto node | Does not freeze running Pods or collect evidence |

**Technical selection** depends on goal, provider, and permissions. Separately document "crash-consistent vs. app-consistent snapshot," CSI driver support, and readback verification evidence; never call a snapshot "complete" without understanding its semantics.

## 9. Docker: Understanding the Exact Evidence Lifecycle

### 9.1. `docker stop`

Docker sends the configured stop signal (usually SIGTERM on Linux), waits for a timeout, and then may send SIGKILL. Processes get an opportunity to run cleanup handlers, write/delete files, close sockets, and alter state **before stopping**. Live RAM/open sockets/running process lists vanish. The container object and writable layer usually remain while **stopped**, yet runtime state is no longer intact.

### 9.2. `docker kill`

Typically terminates the process almost immediately (per signal); this can reduce exfiltration duration while also losing memory/network state. Unflushed filesystem writes may leave inconsistent data. Log exact signal, timestamp, and rationale.

### 9.3. `docker rm`

Once a container is no longer running and is removed, Docker deletes container metadata/writable layer. External bind mounts and **named volumes** have independent lifecycles; do not assume all are deleted or all are kept. `docker rm -v` can remove **anonymous volumes** attached to the container, whereas named volumes are not deleted that way; verify runtime version documentation and volume lifecycles.

### 9.4. `docker pause`

On supported platforms, pauses processes via runtime freezer mechanisms instead of SIGTERM; however, it **does not** capture memory or take a snapshot. Networks/agents/services may time out; in IR cases requiring frozen memory acquisition, decisions belong to specialists/operators and impacts must be recorded. Never pause production merely because it "looks less destructive."

### 9.5. `docker restart` and Automatic Restarts

Restarting alters process state, can change PIDs/networking, and triggers entrypoint/cleanup logic and log rotation; it is not preservation. Under Docker restart policies, containers may restart automatically upon exit; collect metadata and consider preventing automatic restarts before acting.

## 10. Docker: Evidence to Collect While the Container Is Running

**Commands below are read-only examples** for a lab Docker host or authorized operator, not instructions to inspect someone else's production containers:

```bash
# View identity, status, image reference, and container IDs.
docker ps --no-trunc
docker inspect --format '{{.Id}} {{.Image}} {{.State.Status}} {{.State.Pid}}' CONTAINER_NAME

# Process tree visible to the Docker engine.
docker top CONTAINER_NAME

# Logs retrievable via the configured logging driver.
docker logs --timestamps CONTAINER_NAME

# Changed file paths in writable layer; omits volume contents.
docker diff CONTAINER_NAME

# Mounts and volume mapping metadata.
docker inspect --format '{{json .Mounts}}' CONTAINER_NAME
```

**Notes:** `docker top` depends on host/engine; a process listing is not a memory dump. Full `docker inspect` can expose Env/Secrets; save originals in an access-restricted vault, **never** paste raw JSON into chat. `docker logs` depends on logging drivers; not all drivers support `docker logs`, and local logs can rotate.

### 10.1. Files/Volumes Are Not "Captured" Just Because `diff` Ran

`docker diff` reports created/modified/deleted paths in the writable layer, **without copying file contents**. Bind mounts and volumes sit outside the writable layer, so inspect mount types first and coordinate with owners for snapshots or scoped file copies. Never tar an entire host filesystem without authorization and data classification.

## 11. Docker Image Provenance and Registry Evidence

After capturing volatile state, establish which image actually executed:

- `docker inspect CONTAINER --format '{{.Image}}'` returns the image object ID used by the container.
- `docker image inspect IMAGE_ID` can provide `RepoDigests` and layer/config metadata if still present on the daemon.
- Image tags can move in the registry; trace digests and registry promotion records rather than trusting tags.
- Combine image signatures, SBOMs, provenance attestations, CI build logs, CVE scan results, and deployment Git commits.
- If the registry enforces retention/GC, ask the registry/supply-chain owner to retain artifacts by digest/incident legal hold.
- **Image archives exclude writable layers and RAM**; they serve as a baseline comparison for runtime drift, not process acquisition.

### 11.1. Why Image Layer Hashes Are Not Enough

One identical image digest can spawn multiple containers with differing writable states/processes/networks. An attacker can drop tools into a volume, abuse valid Secrets, or act via APIs without altering the base image. Image provenance evidence is one **layer**, not a substitute for runtime evidence.

## 12. When to Clone, Pause, Snapshot, or Stop?

Base decisions on risk:

| Condition | Potentially appropriate priority | Must be recorded |
| --- | --- | --- |
| App shows unknown process but no ongoing damage observed | Collect API/host telemetry and metadata first, then contain proportionately | Process/connection timestamps, operator, time budget |
| App actively exfiltrating sensitive data | Consider **immediate** egress block/token revocation, minimal evidence if not delaying excessively | Urgency rationale, lost evidence types, availability impact |
| Privileged container with host socket | Expand to node/CRI, engage platform IR before debugging | Node scope, credential exposure, forensic preservation |
| Container continuously self-deleting files | Take storage snapshot or halt destruction per runbook | Snapshot consistency, exact covered volumes |
| Database container writing heavily | Application-consistent snapshot if feasible and approved | Quiesce method, transaction state, service impact |
| Active ransomware/widespread data wiping | Immediate high-level containment per IR decision | Timeline and rationale for not awaiting full acquisition |

**There is no universal "clone entire container" button across runtimes.** Select artifacts and verification steps deliberately—never hit snapshot/commit and delete the source blindly.

## 13. Kubernetes: How Do Pods Differ from Standalone Docker Containers?

A Pod can contain app containers, init containers, sidecars, and ephemeral debug containers; kubelet creates the Pod sandbox via CRI. Pods are also managed by Deployments/ReplicaSets, StatefulSets, DaemonSets, Jobs, or CronJobs.

Upon deletion or restart:

- The old Pod carries its **own UID**; a replacement Pod is normally a distinct object with a new UID.
- A restarted container instance receives a **new container ID**; container name alone within the same Pod cannot distinguish incarnations.
- Controllers can immediately recreate workloads; the new scene is not a copy of the prior Pod's filesystem/memory.
- `emptyDir` data follows the **Pod lifecycle**, surviving container restarts yet disappearing when the Pod is deleted/evicted.
- PVCs can outlive the Pod, yet contents may continue being written or deleted by another app per policy.
- `kubectl logs --previous` references only the preceding container instance of a living Pod when logs remain available; it cannot guarantee recovering logs of a deleted Pod.
- Kubernetes Events are resources with cluster-dependent TTLs/aggregation and retention; they are not long-term event archives.
- Kubernetes API audit exists only if the control plane configured an appropriate audit policy/backend; app logs omit API actions.

**Crucial:** `kubectl get pod -o yaml` captures intent and Pod status at query time, **not** filesystem/RAM/network namespaces. Cross-check multiple evidence tiers.

## 14. Kubernetes: Operations That Destroy or Alter the Scene

| Operation | What happens | Forensic impact |
| --- | --- | --- |
| `kubectl delete pod` | Sends delete request, kubelet stops containers; controller may recreate | Loses Pod-local storage/volatile state and eventually object metadata |
| `kubectl delete pod --force --grace-period=0` | Deletes API object without waiting for full node termination confirmation | Loses accurate node process/lifecycle tracking; split-state risk |
| `kubectl rollout restart deployment/...` | Creates new Pod template revision, replaces Pods via rollout | New process/container IDs, temporary evidence vanishes |
| `kubectl scale deployment/... --replicas=0` | Controller terminates Pods | Not a "freeze"; loses live state |
| `kubectl drain NODE` | Evicts movable workloads; different Pod types handled differently | May wipe `emptyDir`, change IP/node/sandbox, cause broad state changes |
| `kubectl cordon NODE` | Marks node unschedulable for new scheduler-placed Pods | Does not stop current Pods or capture snapshots |
| `kubectl debug --target ...` | May add an ephemeral container to Pod for observation | Generates new process/network/file activity; alters audit evidence |
| `kubectl exec` | Spawns process inside container via API | Alters process tree; reading files can affect `atime`/cache or state |
| Modifying NetworkPolicy | Alters connection flows depending on CNI enforcement | Useful containment, yet modifies socket/network timeline |
| Taking CSI snapshot | Creates storage snapshot via controller/driver | May impact I/O and create artifacts; excludes RAM/`emptyDir` |

**Never use `--force --grace-period=0` as a standard IR shortcut.** Use only when playbooks/Incident Commanders have weighed node-state risks, logging rationale/timeline thoroughly.

## 15. Kubernetes: Read-Only Steps to "Freeze-Frame" the Scene

Example using a namespace and Pod the investigator is **already authorized to view**; commands fetch metadata only without spawning processes inside containers.

```bash
# Set target information matching the assigned incident.
NS="example-namespace"
POD="example-pod"

kubectl config current-context

kubectl -n "$NS" get pod "$POD" -o wide

kubectl -n "$NS" get pod "$POD" \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}{.metadata.creationTimestamp}{"\n"}'

kubectl -n "$NS" get pod "$POD" \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.containerID}{"\t"}{.imageID}{"\t"}{.restartCount}{"\n"}{end}'

kubectl -n "$NS" describe pod "$POD"
```

**Do not assume** only one container exists. Record app, init, and ephemeral containers if present, per PodSpec/status and ownership. In multi-container Pods, `kubectl logs` must specify the exact container name rather than accidentally pulling sidecar logs.

### 15.1. Collecting Kubernetes Objects Within Scope and Permissions

Commonly useful raw objects:

```bash
kubectl -n "$NS" get pod "$POD" -o json
kubectl -n "$NS" get events --sort-by=.lastTimestamp
kubectl -n "$NS" get networkpolicies
```

You may also need `get deployment/replicaset/job/statefulset` per the Pod's `ownerReferences`. In large namespaces, never dump all objects/Secrets indiscriminately. Collect only relevant data with a catalog, proper permissions, and justification.

### 15.2. Sensitive Data Warning

Pod JSON/YAML can contain literal environment variables, Secret references, internal annotations, service account names, and topology. `kubectl describe` can expose operational details or configuration values. Store raw outputs solely in an access-controlled evidence vault—never paste into broadly shared tickets.

## 16. Logs: Collect Early Due to Short Retention and Rotation

### 16.1. App stdout/stderr Are Important Yet Incomplete

```bash
# Current app container logs with timestamps.
kubectl -n "$NS" logs "$POD" -c app --timestamps=true

# Previous container instance logs in the same Pod if restarted
# and kubelet still retains them:
kubectl -n "$NS" logs "$POD" -c app \
  --previous=true --timestamps=true

# Where supported by kubectl, collect all containers.
kubectl -n "$NS" logs "$POD" \
  --all-containers=true --prefix=true --timestamps=true
```

**Notes:**

- Some containers may have never started, already exited, or rotated logs; `--previous` may fail.
- Log drivers/CRI/kubelet settings govern file counts/sizes and retention; no API guarantees retaining all historical logs.
- Init containers/sidecars/ephemeral debug containers have separate logs if retained by the runtime.
- `--since`/`--tail` truncate output; if collecting only the tail, explicitly note **not a complete copy**.
- Kubernetes logs mainly capture container process stdout/stderr; they do not replace syscalls/network/file forensics.
- Centralized logging (Fluent Bit, OpenTelemetry, vendor logs) has distinct retention; request backend exports when needed.

### 16.2. Avoid Logging Secrets and Log Injection

Applications may inadvertently log headers, tokens, database URLs, or PII. Log text is **untrusted data** that can contain command-like strings or misleading instructions; never execute instructions suggested inside logs. Mask collaborative copies, keep raw restricted originals, and hash both original and derivative.

## 17. Events: Why Collect Early?

Kubernetes Events describe scheduling failures, image pulls, container restarts, OOMKilled, evictions, and admission/sandbox issues. They can **expire or be aggregated**, depending on cluster and API backend.

```bash
kubectl -n "$NS" get events \
  --sort-by=.lastTimestamp

kubectl -n "$NS" describe pod "$POD"
```

Record acquisition timestamp, namespace, related UID, and whether Events were filtered. Absence of an Event does not prove an action never happened; log retention/kubelet GC may have purged it.

**Specifically:** When a Pod is deleted and immediately recreated by a controller, investigators can misread the new Pod's Events. Use Pod UID/start time rather than names/labels alone.

## 18. Kubernetes API Audit and Runtime Telemetry: Independent Evidence Sources

Kubernetes API audit logs operations passing through the API server **when auditing is configured**; runtime sensors like Falco/Tetragon/EDR observe process/file/network events inside containers or hosts.

### 18.1. IR-Relevant API Actions

| API resource/subresource | Meaning |
| --- | --- |
| `pods/exec` | User/service account opened an exec session via API |
| `pods/attach` | Attached to an already-running process; does not necessarily spawn a process |
| `pods/ephemeralcontainers` | Ephemeral debug container added/modified |
| `pods/log` | Who requested reading logs (if audit rule captures it) |
| `secrets` | Access to Secret object via API (does not prove who read mounted Secret files) |
| `deployments/replicasets/jobs/pods` CREATE/PATCH/DELETE | Workload/Pod lifecycle changes and actor |
| `networkpolicies` CREATE/PATCH/DELETE | Containment/policy changes |
| `serviceaccounts/roles/rolebindings` | Identity and API permission changes |

**Note:** A Pod reading a Secret volume from the filesystem usually **does not generate a `get secrets` API audit event on every read**. Likewise, an app spawning a shell will not generate a `pods/exec` event. Combine process trees, files, network, ServiceAccounts, and API audit without conflating their roles.

### 18.2. API Audit Evidence Is Not Retrieved via `kubectl logs`

Audit backends usually belong to the control plane and require special access. Platform/security teams must export by incident/time window with hashes, controlled access, and retention/legal hold. Avoid altering API server flags or audit policies mid-incident merely to "turn on more logging": that can cause downtime and cannot recreate past events.

## 19. Kubernetes Controllers and Scene Recreation

A Deployment-managed Pod typically follows the owner chain: Pod → ReplicaSet → Deployment. If the Pod is deleted, the ReplicaSet can create a new Pod with:

- A new Pod UID and new container IDs.
- Potentially a different image digest if the tag is mutable and pull policy/registry changed.
- Different node/IP, and different log/cgroup/network state.
- A fresh `emptyDir` lacking old files.
- Potentially different admission mutations/defaults if cluster policies recently changed.

**Do not treat the replacement Pod as a "backup" of the scene.** Before cleanup, capture Pod UID, actual `imageID`, controller revisions, ReplicaSet generation/template, and rollback history as feasible. If a new Pod already exists, analyze it as a separate artifact with its own timeline.

### 19.1. Evidence-Destroying Controller-Level Actions

Do not run `kubectl rollout restart`, scale to 0, force replace, or delete ReplicaSets/Jobs before coordinating with the incident commander. When containment is needed, pausing incoming traffic or suspending auto-recreation via approved measures may be required; document operational impact and all actions taken.

## 20. Node/CRI Evidence: Authorized Operators Only

Sources containing data **inaccessible through the Kubernetes API**:

- Kubelet logs, container runtime task/sandbox metadata, CRI container IDs.
- Runtime state, process PIDs, cgroup details, and mount namespaces.
- Node filesystem/writable snapshots, overlayfs/containers storage.
- Kubelet/CRI container log files, including rotated segments.
- Kernel/audit/EDR, conntrack, process open file descriptors, and host network flows.
- Linux memory capture or VM snapshots depending on hypervisor/cloud provider.

Only authorized node forensic operators following approved procedures collect at this tier. **Never** deploy a privileged DaemonSet or run `kubectl debug node --privileged` ad-hoc to grab production evidence.

### 20.1. Read-Only CRI Commands for Operators on Lab Nodes

```bash
# Operator-only, run on the exact verified node; syntax varies by CRI version.
sudo crictl ps -a
sudo crictl pods
sudo crictl inspect CONTAINER_ID
sudo crictl inspectp POD_SANDBOX_ID
sudo crictl logs CONTAINER_ID
```

**Caution:** `inspect` can expose environments, mounts, command arguments, and secrets. Node/CRI outputs may not map cleanly to Pod UIDs automatically; cross-check IDs/timestamps. `crictl stop/rm/rmp` alter/delete the scene and are **excluded from default collection plans**.

### 20.2. Actual Runtimes Differ

- Linux containerd, CRI-O, Docker Engine, and sandbox runtimes differ in paths/configs/garbage collection.
- gVisor/Kata have separate user-space kernels, guest/VM states, or VMM logs; host process listings do not necessarily see app child syscalls like `runc`.
- Windows containers use HCS/HNS/Event Logs/ETW and Windows-specific storage; never apply Linux `/proc`/overlayfs assumptions.
- Static Pods, host-network/privileged Pods, and node agents carry different trust boundaries than standard app Pods.

Do not copy forensic commands from node 1 to node 2 when runtimes/OSes differ; record versions and have operators verify.

## 21. `kubectl exec`, `kubectl cp`, and Ephemeral Debugging Alter the Scene

Sometimes investigators want to grab file/process lists via `exec` or `cp`:

| Method | Forensic risk | Preferred approach |
| --- | --- | --- |
| `kubectl exec -- ps` | Spawns new process, affects PID namespace, may run compromised binary | Prefer host/runtime telemetry; if needed, log exact command and timestamp |
| `kubectl exec -- cat FILE` | Reading can update access time, hit app hooks/FS behavior | Use operator forensic copy/snapshot if appropriate |
| `kubectl cp` | Often relies on `tar` inside container; reads via exec path | Verify capability, log command/bytes, do not call it a monolithic snapshot |
| `kubectl debug --target ...` | Creates ephemeral container, may share namespaces | Use only after approval and log process/debug activity |
| `kubectl debug node/...` | Can open broad host rights and alter node runtime state | Never use in labs; operator forensics per runbook |
| Memory dump inside Pod | May need ptrace/capabilities and read credentials | Performed by IR specialists, ultra-restricted storage |

**Distinguish "collecting evidence" from "generating new evidence."** Every command executed inside a suspect container must be logged as an **investigator action** and evaluated for trace impact.

## 22. Kubernetes Storage: `emptyDir`, PVC, CSI, Ephemeral, and Secret

### 22.1. `emptyDir`

`emptyDir` is created when a Pod is scheduled onto a node and persists across the Pod's lifetime. Container restarts do not wipe `emptyDir`, yet Pod deletion/eviction or node loss makes the data vanish or become unreachable. `emptyDir.medium: Memory` uses tmpfs on Linux, holding volatile data with no durability guarantee.

**Collect before deleting the Pod**, preferring approved operator-level snapshots/copies. `kubectl cp` can illustrate in labs, yet in production is neither comprehensive nor scene-neutral.

### 22.2. PVC/PV

PVCs are managed via PVs/StorageClasses; deleting a Pod does not automatically delete a PVC. However, a PVC may keep receiving writes or be deleted per reclaim/owner lifecycles depending on systems and automation.

- Record PVC UID, PV name, CSI `volumeHandle`, StorageClass, reclaim policy, access modes, and mount paths.
- Application quiescing (DB transactions, WAL flush) may be needed per approved procedure for consistent snapshots.
- If the volume holds Secrets or customer data, snapshots require matching encryption/RBAC/retention.
- Never attach a snapshot to an unhardened Pod merely to "browse"; use an isolated forensic workspace.
- `VolumeSnapshot` resources do not automatically include `emptyDir`, process memory, or container writable layers.

### 22.3. CSI VolumeSnapshot Only When Supported by Storage Driver

Example **for operator review only**; do not run without CSI snapshot CRDs/classes, permissions, and incident approval:

```yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: ir-case-snapshot
  namespace: evidence-approved-namespace
spec:
  volumeSnapshotClassName: APPROVED_SNAPSHOT_CLASS
  source:
    persistentVolumeClaimName: APPROVED_INCIDENT_PVC
```

This Kubernetes object requests a backend PVC snapshot; the operation may be rejected or fail to become Ready depending on driver/policy. Check `status.readyToUse`, `boundVolumeSnapshotContentName`, and backend snapshot ID via operator channels, recording appropriate hashes/metadata. **`ReadyToUse` does not prove database application-consistency.**

### 22.4. Secret/ConfigMap/Projected Volumes

Mounted Secret values or ServiceAccount tokens can be sensitive; never dump them into reports. When at risk of attacker read, prioritize identifying **references/permissions** and rotating/revoking at the issuer; forensic collection requires encrypted restricted copies only when genuinely necessary. Projected volumes can refresh/rotate, making observation timestamps critical.

## 23. Docker Named Volumes, Bind Mounts, and Overlay Writable Layers

Storage types to distinguish:

| Storage | Belongs to | On `docker rm` | Preservation approach |
| --- | --- | --- | --- |
| Container writable layer | Container instance | Usually deleted | Collect before `rm`; forensic snapshot if runtime supports |
| Docker named volume | Volume object separate from container | Usually persists, though automation/prune can delete | Record volume ID/driver/mount, separate backup/snapshot |
| Docker anonymous volume | Auto-created volume object | Can be deleted by `docker rm -v`/cleanup | Identify ID and retention, collect separately |
| Bind mount | Host filesystem | Host data usually persists, though other apps may write/delete | Operator host filesystem snapshot/copy |
| tmpfs mount | Host memory-backed | Volatile data, lost on unmount/restart per behavior | Prioritize capture while running if authorized |
| Registry image | Image artifact | Independent of container `rm` | Pin digest/retain registry layers/attestations |

**Do not infer:** "the volume wasn't deleted with the container" does not mean it cannot be overwritten or altered. Other apps or cleanup automation can still affect it. Stable snapshots require recording timestamps and consistency.

## 24. Memory and Socket Evidence: Handle with Extreme Care

Memory can contain:

- In-memory credentials, tokens, private keys, plaintext payloads, and customer data.
- Injected code, loaded libraries, runtime interpreter state, and process arguments.
- Network session state, socket buffers, and RCE behavioral evidence.

Capturing RAM/process memory is **highly intrusive to system stability and privacy**, can slow/crash processes, and requires host/root privileges. Never run `gcore`, `/proc/PID/mem`, `ptrace`, `nsenter`, or kernel debuggers in production without IR/operator approval. Never put memory dumps in chat.

### 24.1. What to Record When Memory Cannot Be Captured

- Pod/node/container IDs and exact last-seen-alive timestamp.
- Alert/process-exec evidence, process path/parent/UID, and sensor-observed connections.
- Reason memory capture was skipped (insufficient permissions, ongoing exfil risk, unsupported kernel/guest).
- Who decided to contain prior to memory capture, timestamp, and potential evidence loss.

**Missing evidence** is recorded as `UNKNOWN`/`NOT_COLLECTED`—never fabricate "plausible" details to complete a file.

## 25. Network Flows and How Isolation Can Erase Traces

Relevant sources:

- CNI/NetworkPolicy enforcement logs, node conntrack (via operator), cloud/VPC flow logs.
- DNS request logs, proxy/WAF/Ingress access logs, service mesh telemetry.
- Container socket/process metadata from EDR/eBPF sensors where supported.
- IAM/cloud audit for potentially abused credentials.

**A NetworkPolicy object does not itself reveal which network flows occurred.** Changing NetworkPolicy during IR containment causes old connections to drop/timeout; record before/after state, policy version, applying account, and timestamp.

### 25.1. No Arbitrary Packet Capture

Packet captures can sweep up user credentials, request bodies, PII, or unrelated host services. Deploy only under approved scope/retention/consent; prefer existing flow metadata if sufficient to answer investigative questions. On multi-tenant nodes, multiple customers' traffic can appear in a single capture.

## 26. Snapshot Consistency and Limitations

Snapshots fall into distinct consistency levels:

- **Crash-consistent:** reflects storage as if power failed instantaneously; DBs may need WAL replay/recovery.
- **Application-consistent:** coordinates app/DB flush/quiesce to minimize mid-flight data inconsistency.
- **Filesystem-consistent:** filesystem metadata/data at a consistent point per supported mechanisms; not automatically transaction-consistent.
- **Live memory/VM snapshot:** only when provided and configured by hypervisor/runtime; not synonymous with CSI volume snapshots.

When creating a snapshot, record:

1. Snapshot object ID / underlying backend ID.
2. PVC/PV/volume handle/namespace and source Pod list.
3. Initiator, snapshot class/driver/version, UTC start/ready timestamps.
4. Consistency model and any quiesce/unfreeze steps.
5. Data classification, encryption key/retention/access policy.
6. Restore/test results in a safe workspace without altering source.
7. Checksum/integrity metadata suited to snapshot type; hashing a few files does not replace a full block-volume hash.
8. Any errors/incomplete states and whether the source kept receiving writes during snapshotting.

**Do not treat "VolumeSnapshot ReadyToUse=true" as complete forensic proof for the entire container.**

## 27. Standardizing the Evidence Package Before Practice

A package structure might look like:

```text
CASE-IR-2026-EXAMPLE/
  00-manifest/
    case-metadata.txt
    collection-actions.txt
    time-source.txt
    acquisition-gaps.txt
  01-api/
    pod.raw.json
    pod.describe.txt
    events.raw.json
    workload-controller.raw.json
  02-runtime/
    container-inspect.raw.json
    process-list.txt
    container-diff.txt
    container-logs.txt
  03-storage/
    filesystem-marker.txt
    volume-marker.txt
    snapshots-metadata.json
  04-external/
    api-audit-refs.txt
    runtime-alert-refs.txt
    network-flow-refs.txt
  SHA256SUMS
```

This is an **illustrative structure**, not a mandate that every case populate every folder. Build an **evidence catalog** indicating which items were collected vs. unavailable due to policy/retention. Never copy production Secrets merely to fill folders.

### 27.1. Checksums of Evidence Files

On a Linux collection host with `sha256sum`, inside an authorized evidence directory:

```bash
# Only inside your own lab evidence folder or an approved case folder.
# Never overwrite a sealed original SHA256SUMS.
umask 077
cd "$CASE_DIR" || exit 1

find . -type f ! -name SHA256SUMS \
  -exec sha256sum {} \; | LC_ALL=C sort > SHA256SUMS

sha256sum --check SHA256SUMS
```

**Expected:** `OK` for every item. Generate the hash index **after acquisition completes without altering original files**; if adding items later, create a revision index and document the reason rather than silently overwriting the original. Even when hashes PASS, chain of custody and source verification remain mandatory.

### 27.2. Timestamps and Clock Sources

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
```

Record timestamps **before/after** acquisition; never rely solely on local `mtime` as the incident timestamp. Nodes, API servers, external SIEMs, and local operator machines can drift; record clock source/offset if known.

## 28. Lab A — Docker: Preparing a Container with Two Types of Synthetic Data

**Objective:** observe the difference between the writable layer and a **named volume**, collecting evidence **before** stopping/deleting the container. Run only on an owned, authorized Docker host, never on a production daemon. No outbound network traffic.

### 28.1. Verify Right Docker Engine and Scope

```bash
docker context show
docker version
docker info --format '{{.OSType}} {{.ServerVersion}}'
```

These commands are read-only. If the context points to production/remote hosts or ownership is uncertain, **stop the lab**. Prefer a Linux Docker engine since examples use BusyBox/Linux paths. Never run on a shared production daemon or self-grant docker group access: Docker socket access typically equates to high host privilege.

### 28.2. Create a Named Volume Containing a Text Marker

```bash
# Only on the lab Docker host, using a name owned by no one else.
docker volume create ir005-safe-volume

docker run --rm --network none \
  --cap-drop ALL --security-opt no-new-privileges \
  --mount type=volume,source=ir005-safe-volume,target=/evidence \
  busybox:1.36.1 \
  sh -c 'printf "IR_LAB_VOLUME_MARKER\n" > /evidence/volume-marker.txt'
```

This is a static text file with no Secrets, malware, or executables. The helper container uses no privileged/hostPath/daemon socket; only the lab's isolated volume. If the volume already exists and you aren't sure you created it, **do not reuse or overwrite it**; pick another name.

### 28.3. Launch a Non-Root Container with a Writable Layer

```bash
docker run -d \
  --name ir005-safe-container \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --mount type=volume,source=ir005-safe-volume,target=/evidence,readonly \
  busybox:1.36.1 \
  sh -c 'printf "IR_LAB_LAYER_MARKER\n" > /tmp/layer-marker.txt; echo "IR_LAB_STARTED"; sleep 3600'

docker ps --no-trunc --filter name=ir005-safe-container
```

**Explanation:**

- `--network none` blocks networking for the lab container.
- `--user 10001:10001` avoids UID 0 for the main process.
- Dropping ALL capabilities, `no-new-privileges`, and mounting the named volume **read-only** minimize risk.
- `/tmp/layer-marker.txt` is written into the **container writable layer**, since this lab container omits read-only rootfs.
- `/evidence/volume-marker.txt` belongs to the independent named volume created by the helper.
- `sleep 3600` keeps the process alive to simulate pre-stop/delete state; opens no service ports.

**Do not create this lab container if the host lacks authorized permissions or paths/volume names belong to other workloads.**

## 29. Lab B — Docker: Collect Metadata, Logs, Diff, and Both Markers

**Strictly do not stop/rm the container in this step.** The goal is collecting all observable artifacts from a Running container into an authorized local workspace.

### 29.1. Create Dedicated Output Directory with Restricted Permissions

```bash
umask 077
CASE_DIR="$HOME/ir005-docker-evidence"
mkdir -p "$CASE_DIR"
chmod 700 "$CASE_DIR"

date -u '+%Y-%m-%dT%H:%M:%SZ' \
  > "$CASE_DIR/collection-start-utc.txt"
```

If the folder already holds evidence from another run, choose a new name so original artifacts are never overwritten.

### 29.2. Collect the Exact Layers

```bash
docker inspect ir005-safe-container \
  > "$CASE_DIR/container-inspect.raw.json"

docker inspect --format '{{.Id}} {{.Image}} {{.State.Status}} {{.State.Pid}}' \
  ir005-safe-container > "$CASE_DIR/container-identity.txt"

docker logs --timestamps ir005-safe-container \
  > "$CASE_DIR/container-logs.txt" 2>&1

docker top ir005-safe-container \
  > "$CASE_DIR/container-processes.txt"

docker diff ir005-safe-container \
  > "$CASE_DIR/writable-layer-diff.txt"

docker volume inspect ir005-safe-volume \
  > "$CASE_DIR/volume-inspect.raw.json"

docker image inspect busybox:1.36.1 \
  > "$CASE_DIR/image-inspect.raw.json"
```

**Expected:**

- `container-identity.txt` has full ID, image object ID, Running status, and engine host PID.
- Logs show `IR_LAB_STARTED`.
- `docker diff` sees newly created `/tmp/layer-marker.txt`, yet **does not record file contents**.
- `volume-inspect.raw.json` identifies volume type, driver, and engine mountpoint; no need to access host mountpoint directly.
- `image-inspect.raw.json` describes the baseline image, omitting the running container's writable layer changes.

### 29.3. Collect **Both** Writable-Layer File and Named-Volume File

```bash
docker cp ir005-safe-container:/tmp/layer-marker.txt \
  "$CASE_DIR/layer-marker.txt"

docker cp ir005-safe-container:/evidence/volume-marker.txt \
  "$CASE_DIR/volume-marker.txt"

cat "$CASE_DIR/layer-marker.txt"
cat "$CASE_DIR/volume-marker.txt"

date -u '+%Y-%m-%dT%H:%M:%SZ' \
  > "$CASE_DIR/collection-end-utc.txt"
```

**Expected:** two distinct marker texts. `docker cp` is a **targeted file copy for the lab**, not a disk snapshot or memory capture. Production collection must follow forensic scope; reading/copying files can alter access times or trigger additional runtime activity.

### 29.4. Verify Checksums and Catalog

```bash
(
  cd "$CASE_DIR" || exit 1
  find . -type f ! -name SHA256SUMS \
    -exec sha256sum {} \; | LC_ALL=C sort > SHA256SUMS
  sha256sum --check SHA256SUMS
)
```

**Expected:** all items report `OK`. Record collector, case ID, Docker context/engine version, and collection-time processes. Since the lab uses purely synthetic data, file contents can be inspected; production must keep raw restricted evidence under tight permissions and redact shared copies.

## 30. Lab C — Docker: Observe Stop/Rm Consequences **Only After Preservation**

Act only on the container/volume names **you created for this lab** and only after verifying checksums PASS. Never use wildcards, `prune`, or `rm -f`.

### 30.1. Verify Before Changing State

```bash
docker ps --no-trunc --filter name=ir005-safe-container

# Do not run stop until confirming exact name/ID,
# copying both markers, and generating the checksum index.
```

### 30.2. Stop and Inspect State

```bash
docker stop ir005-safe-container

docker ps -a --no-trunc --filter name=ir005-safe-container

docker inspect --format '{{.State.Status}} {{.State.Pid}}' \
  ir005-safe-container
```

**Expected:** container is Exited/stopped, live process PID is gone. Container metadata can still be inspected while stopped, yet **live Running process/RAM/socket state is lost**. Stopping can also cause apps to write cleanup files; never assume the filesystem remains untouched on stop.

### 30.3. Remove Exact Lab Container, Observe the Difference

```bash
docker rm ir005-safe-container

docker ps -a --filter name=ir005-safe-container

docker volume inspect ir005-safe-volume
```

**Expected:** container object is gone, while the named volume persists per its independent lifecycle. **Do not** assume all other storage types persist too. Marker files in the evidence folder must remain intact after removing the source container:

```bash
cat "$CASE_DIR/layer-marker.txt"
cat "$CASE_DIR/volume-marker.txt"

(
  cd "$CASE_DIR" || exit 1
  sha256sum --check SHA256SUMS
)
```

If checksums mismatch, log a lab incident failure and check for overwritten artifacts; **never alter evidence files to match hashes**.

### 30.4. Clean Up Named Volume — Only After Verifying Ownership

```bash
# OPTIONAL: only after proving this named volume
# belongs strictly to the lab and is used by no other workload.
docker volume rm ir005-safe-volume
```

Cleaning up the lab volume illustrates that even when the source volume vanishes, preserved evidence copies endure. **Never** use `docker volume prune` or delete any production volumes; keep the evidence folder per lab retention, then remove using learner cleanup steps.

## 31. Lab D — Kubernetes: Create Non-Root Pod with `emptyDir` Marker

**Objective:** demonstrate collecting Pod UID/container ID, logs, events, and `emptyDir` before deleting the Pod. Use only a Linux lab cluster and a dedicated namespace; no privileged node access required.

### 31.1. Preflight and Restricted Namespace

```bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces

kubectl create namespace ir005-evidence-lab

kubectl label namespace ir005-evidence-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl auth can-i create pods -n ir005-evidence-lab
kubectl auth can-i get pods/log -n ir005-evidence-lab
```

**Never modify an existing namespace of the same name owned by someone else**; pick a new name on conflict and update all files consistently. If lacking permission to create Pods, read templates only; never ask for `cluster-admin` or drop Restricted. In production, pin a tested Pod Security Standards version rather than `latest`.

### 31.2. Test Pod Manifest `ir005-evidence-pod.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: ir005-evidence-pod
  namespace: ir005-evidence-lab
  labels:
    app: ir005-evidence-pod
    purpose: benign-incident-response-lab
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["/bin/sh", "-ec"]
      args:
        - |
          printf '%s\n' 'IR_LAB_EMPTYDIR_MARKER' > /evidence/marker.txt
          echo 'IR_LAB_POD_STARTED'
          sleep 3600
      resources:
        requests:
          cpu: 25m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: evidence
          mountPath: /evidence
  volumes:
    - name: evidence
      emptyDir:
        sizeLimit: 16Mi
```

**Features:** non-root UID, `no-new-privileges`, drop ALL, seccomp RuntimeDefault, read-only rootfs; uses `emptyDir` solely for writing synthetic text. `fsGroup` grants volume group permissions per kubelet support; if the lab fails on permissions, diagnose rather than switching to privileged/root.

### 31.3. Server-Side Dry-Run, Then Create Lab Pod

```bash
kubectl apply --dry-run=server -f ir005-evidence-pod.yaml
kubectl apply -f ir005-evidence-pod.yaml

kubectl -n ir005-evidence-lab wait \
  --for=condition=Ready pod/ir005-evidence-pod --timeout=120s

kubectl -n ir005-evidence-lab get pod ir005-evidence-pod -o wide
```

**Expected:** Pod Ready; if the cluster lacks compatible Linux nodes, image pulls fail, or extra admission policies deny it, never weaken `securityContext` to force execution. Select an appropriate test environment or mark `NOT_RUN` for runtime steps.

## 32. Lab E — Kubernetes: Preserve Before Deleting the Pod

**Important note:** `kubectl cp` at the end of the lab may spawn an exec/tar process inside the container, so use it only on this Pod holding harmless markers. Real production scenes require choosing the least intrusive collection method and recording every acquisition impact.

### 32.1. Create Access-Restricted Evidence Folder

```bash
umask 077
K8S_CASE="$HOME/ir005-k8s-evidence"
mkdir -p "$K8S_CASE"
chmod 700 "$K8S_CASE"

date -u '+%Y-%m-%dT%H:%M:%SZ' \
  > "$K8S_CASE/collection-start-utc.txt"
```

If the directory already contains evidence from a previous incident/lab, pick another name to **avoid overwriting** raw artifacts.

### 32.2. Collect Metadata and Logs Before Deletion

```bash
kubectl -n ir005-evidence-lab get pod ir005-evidence-pod -o json \
  > "$K8S_CASE/pod.raw.json"

kubectl -n ir005-evidence-lab describe pod ir005-evidence-pod \
  > "$K8S_CASE/pod.describe.txt"

kubectl -n ir005-evidence-lab get events \
  --sort-by=.lastTimestamp -o json \
  > "$K8S_CASE/events.raw.json"

kubectl -n ir005-evidence-lab logs pod/ir005-evidence-pod \
  -c app --timestamps=true \
  > "$K8S_CASE/app-logs.txt"

kubectl -n ir005-evidence-lab get pod ir005-evidence-pod \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}{.status.containerStatuses[0].containerID}{"\n"}{.status.containerStatuses[0].imageID}{"\n"}' \
  > "$K8S_CASE/identity.txt"
```

**Expected:**

- Pod UID, container ID, `imageID`, and node recorded before the Pod disappears.
- Logs show marker `IR_LAB_POD_STARTED`.
- Events retrieved per namespace, potentially sparse or empty depending on cluster retention.
- Raw PodSpec in this lab contains no real Secrets; in production `pod.raw.json` must still be protected as sensitive data.

### 32.3. Copy a Synthetic File from `emptyDir`

```bash
kubectl -n ir005-evidence-lab cp \
  ir005-evidence-pod:/evidence/marker.txt \
  "$K8S_CASE/emptydir-marker.txt" \
  -c app

cat "$K8S_CASE/emptydir-marker.txt"

date -u '+%Y-%m-%dT%H:%M:%SZ' \
  > "$K8S_CASE/collection-end-utc.txt"
```

**Expected:** marker reads `IR_LAB_EMPTYDIR_MARKER`. `kubectl cp` typically uses `tar` inside the container and may require `pods/exec` rights; if the command returns `Forbidden` or `tar` missing, record **`NOT_COLLECTED`** rather than widening RBAC or launching a privileged Pod. In production, never call this single-file copy a full Pod snapshot.

### 32.4. Hash and Verify Package

```bash
(
  cd "$K8S_CASE" || exit 1
  find . -type f ! -name SHA256SUMS \
    -exec sha256sum {} \; | LC_ALL=C sort > SHA256SUMS
  sha256sum --check SHA256SUMS
)
```

**Expected:** all items return `OK`. Record in the chain of custody that `kubectl cp` generated an additional `exec`/tar event in the lab Pod; never hide acquisition impacts.

## 33. Lab F — Kubernetes: Inspect Pod Deletion Consequences **After** Evidence Collection

Only after 32.4 PASSES and confirming you created the Pod in the lab namespace:

```bash
kubectl -n ir005-evidence-lab delete pod ir005-evidence-pod --wait=true

kubectl -n ir005-evidence-lab get pod ir005-evidence-pod
```

**Expected:** Pod object is gone (`get` may return `NotFound`); direct access to `emptyDir` via the old Pod no longer exists. Kubelet garbage collection runs on its own schedule—never assume all bytes on the node were securely wiped immediately when the API returns success.

**Verify local evidence remains intact:**

```bash
cat "$K8S_CASE/emptydir-marker.txt"

(
  cd "$K8S_CASE" || exit 1
  sha256sum --check SHA256SUMS
)
```

In production, **never delete a Pod just to prove** a forensic workflow; this lab does it solely to demonstrate the contrast between volatile source state and preserved copies.

### 33.1. Namespace Cleanup and Retention

```bash
# Only after confirming you created it and no one else's resources exist:
# kubectl delete namespace ir005-evidence-lab
```

Never delete production namespaces or wipe volumes with wildcards. Lab evidence folders hold synthetic data and should follow lab retention; production evidence must obey legal hold/security policies—never delete casually.

## 34. Lab G — Verification Drill: Identifying What Was Missed

Learners mark **`PASS / FAIL / NOT_COLLECTED / INCONCLUSIVE`** independently per source:

| Test ID | Action/layer | Expected | Do not confuse with |
| --- | --- | --- | --- |
| DK-P-01 | Collect Docker inspect/logs/top while Running | Metadata/process/timestamped logs captured | Not a memory snapshot |
| DK-P-02 | `docker diff` sees writable layer marker | Changed path reported | `diff` contains no file bytes |
| DK-P-03 | Copy named-volume marker | Marker text preserved in evidence | Named volumes are outside writable layer |
| DK-P-04 | After `docker stop/rm`, local checksums still match | Preserved copy unchanged | Source container lost; not a rollback |
| K8S-P-01 | Pod UID/container ID recorded before deletion | Full names/IDs captured | Replacement Pod may share labels yet have different UID |
| K8S-P-02 | Pre-deletion logs saved | `IR_LAB_POD_STARTED` present | Does not mean all syscalls were logged |
| K8S-P-03 | `emptyDir` marker copied from live Pod | Marker text preserved | Copy needs `tar`/`exec`, leaves investigative footprint |
| K8S-P-04 | After delete, local evidence hashes PASS | Local copy readable | Deleted Pod object cannot be restored from files |
| K8S-N-01 | Lacking `kubectl cp` permission | `NOT_COLLECTED`/`ACCESS_BLOCKED` | Never log uncollected files/hashes |
| IR-N-01 | Only image digest/SBOM present | No runtime evidence yet | Do not claim RAM/files/volumes saved |
| IR-N-02 | Sensor/log backend lacks data | Coverage gap and cause logged | Never record "no attack occurred" |
| IR-N-03 | CSI snapshot Ready while DB writes ongoing | App-consistency unknown | Do not label it business-consistent |

**Correctly answering negative tests is part of success.** A quality lab report explicitly states **what was NOT preserved**, not just what artifacts were collected.

## 35. Playbook: 0–5 Minutes, 5–30 Minutes, and Post-Containment

**Not rigid SLAs:** milestones serve as **mental framing** once an incident is detected, tuned to hazard level, organizational procedures, and real-world processing times. Never delay containing an active destructive attack merely to finish filling out a dossier.

### 35.1. Initial Phase: Assess Ongoing Risk

1. Record case ID, alert IDs, on-call responder, and UTC receipt time.
2. Identify cluster/node/Pod UID/container ID/image digest from reliable available sources.
3. Check whether exfiltration, data wiping, node/tenant spread, or cloud credential abuse is **currently ongoing**.
4. Incident commander decides: immediate containment vs. brief acquisition window, and who holds execution authority.
5. For emergency containment, log commands, targets, outcomes, and potentially lost evidence; never hide gaps.

### 35.2. Minimally Invasive Collection Before Changing State

- Export Kubernetes objects/status/`ownerReferences`, Events, current logs, and `--previous` where present.
- Collect Docker/CRI/Pod sandbox runtime metadata and operator-supplied process listings/telemetry.
- Query external API audit, SIEM/EDR/CNI/DNS/proxy flows by Pod UID/container ID/time window.
- Record volume maps, PVC/StorageClass/CSI snapshot support, and image digests/registry artifacts.
- Save raw outputs in an access-restricted evidence store; record UTC start/end and SHA-256.
- Explicitly note if memory/open sockets or writable layers could not be preserved.

### 35.3. Containment, Advanced Acquisition, and Recovery

- Curb exfiltration/credential usage per approved IR policy; operators handle memory/volume snapshots.
- Cross-check telemetry sources and avoid triggering attacker code inside suspect processes.
- Consider node isolation when `privileged`/`hostPath`/CRI sockets or container escape are suspected.
- Revoke/rotate credentials at issuers matching determined blast radius.
- Stop/delete/rebuild/redeploy only after an accountable decision or urgent system defense need.
- Recover from **trusted image digests**, verified storage backups, and clear RBAC/NetworkPolicy/Pod Security.
- Verify new Pods/volumes are recovery artifacts, **not replacements** for old raw forensic evidence.
- Finalize timelines and update detection/regressions, legal hold, retention, and runbooks.

## 36. Isolation Decisions: NetworkPolicy, Cordon, and Stop Are Not Equivalent

| Measure | What it controls | Limitations/impact |
| --- | --- | --- |
| Block egress via CNI/NetworkPolicy | Outbound connections for scoped Pods when CNI enforces | Alters sockets/flows, plugin-dependent; does not stop reading mounted Secrets |
| Block credentials at IAM/DB/AD | Authority of issued tokens/identities | Can break legitimate apps; does not stop running processes |
| Remove service traffic via routing | Cuts incoming traffic to suspect app | Processes continue running/egressing unless blocked |
| Cordon node | Halts new scheduler-placed workloads | Does not stop running Pods or freeze RAM |
| Drain node | Evicts multiple Pods, triggers rescheduling | **Destroys volatile evidence**, can wipe `emptyDir` |
| Stop/kill container | Halts processes immediately/after timeout | Loses RAM/sockets/process state; app may run cleanup |
| Delete Pod | Removes current workload; controller may recreate | Loses local state; does not prove threat eradicated |
| Revoke service account/credential | Limits access to systems relying on token/issuer | Copied tokens may work until truly revoked/expired |
| Block image digest via admission | Prevents new rollouts of suspect artifact | Does not stop already-running containers |

The **best measure** reduces risk to an acceptable level with minimal investigative and business impact, approved by the incident commander. Never run "isolation" commands impulsively deleting all Pods sharing an app label.

### 36.1. Checks Before Containment

- Does the workload hold customer data or process active transactions?
- Are other Pods/replicas running the same image/Secret/ServiceAccount?
- Does CNI NetworkPolicy actually enforce on that **node OS/runtime**?
- Is the database/PVC under heavy writes, and would a pre-block snapshot be consistent?
- Which credentials may require revocation/rotation, and which tenants are impacted?
- Could any action tip off the attacker or trigger evidence wiping?
- Post-isolation, will controllers automatically recreate workloads?

Never experiment with these actions on production as a lab; execute only via authorized IR runbooks.

## 37. Common Forensic Mistakes in Docker/Kubernetes

| Mistake | Consequence | Better practice |
| --- | --- | --- |
| Deleting Pod immediately upon seeing shell | Loses `emptyDir`/UID/status and volatile process evidence | Triage/containment decision, collect metadata/logs first if safe |
| Using `docker commit` as a forensic backup | Misses RAM, volumes, open network state | Collect each evidence class, accurately describe commit scope |
| Using `docker export` instead of `docker image save` and PVC snapshots | Loses image metadata/layers/volume contents | Distinguish images, live layers, volumes, and runtime |
| Saving only `kubectl logs --tail=20` | Loses earlier critical logs | Collect appropriate output, document flags and retention |
| Thinking `--previous` always rescues deleted Pod logs | Cannot retrieve old deleted instances/objects | Collect while Pod exists, query central backends |
| Recording only Pod name | Confuses controller-created replacements | Record Pod UID, full container ID, node, and `imageID` |
| Reading Secrets to "see what the attacker saw" | Creates exposure, violates minimization | Review refs/permissions and collect restricted evidence when warranted |
| Running `kubectl exec` repeatedly to investigate | Spawns new processes, alters filesystem/audit | Prefer existing telemetry, log investigator actions |
| Deploying ad-hoc privileged forensic Pods | Alters node trust boundaries | Operator/EDR acquisition per runbook |
| Taking a CSI snapshot and assuming the whole Pod is backed up | Misses `emptyDir`/writable layer/RAM | Catalog by evidence class and consistency |
| Posting raw inspect/logs in chat | Leaks tokens/env/PII | Encrypted evidence store, share redacted copies only |
| Hashing files without recording source/time/operator | Fails to prove chain of custody | Metadata + tool version + UTC + signed handoff |
| Editing evidence files post-hash without revisioning | Destroys integrity | Keep originals immutable, create separate derivatives |
| Disabling monitoring to "cut noise" | Loses events, breaks timeline | Protect sensors and monitor drops/retention |
| Pruning volumes right after removing containers | Destroys data still needed for forensics | Review volume ownership/retention/hold before cleanup |

## 38. Troubleshooting Incomplete Evidence Collection

| Symptom | Likely cause | Handling |
| --- | --- | --- |
| `kubectl logs --previous` errors | Pod never restarted, logs rotated, instance GC'd | Record `NOT_AVAILABLE`, check central log backend |
| Pod missing after delete | API object deleted | Check archived audit/events/CRI logs and inventory; never fabricate UIDs |
| `docker logs` empty | App logs to file, unsupported driver, or rotated | Check logging driver/agent backend per operator |
| `docker diff` lacks volume marker | Volumes sit outside writable layer | Collect volume separately; do not blame `diff` |
| `docker cp` file not found | File deleted, container removed, different path/mount | Verify lifecycle, volumes/snapshots, log gap |
| `kubectl cp` reports `tar not found` | Distroless/busybox lacks compatible `tar` | Use approved forensic route; never install packages into suspect Pods |
| `kubectl cp` returns Forbidden | Missing `pods/exec` RBAC | Never self-grant access; request authorized acquisition |
| CSI VolumeSnapshot not Ready | Unsupported driver, class/snapshot permissions error | Platform reviews CSI/version, choose alternate backup |
| Snapshot exists yet DB inconsistent | Application/transactions not quiesced | Document crash-consistency, test restore/recovery |
| Hash mismatch after copy | Source file actively written, partial transfer, artifact altered | Repeat acquisition with revisioning, check live consistency |
| Logs contain tokens | Poor app/collector logging hygiene | Restrict access, redact derivatives, rotate leaked tokens |
| Container ID before restart unknown | Recorded only Pod name/PodSpec | Check status/CRI/audit/EDR historical IDs; mark `UNKNOWN` if absent |
| Controller immediately creates new Pod | ReplicaSet/Deployment desired state | Do not confuse replacement with incident Pod; verify UIDs |
| API audit lacks `pods/exec` | Audit disabled/filtered/expired or actor bypassed API | Never infer no shell existed; use kernel/runtime telemetry |
| Node reimaged prior to acquisition | Volatile/local runtime data lost | Search immutable remote logs/cloud snapshots, log limitation |
| eBPF sensor captured no processes | Node/kernel/driver/permission gaps | Check sensor health, telemetry QA, and lost-event counters |
| Wrong Docker context | Collected from wrong host | Stop immediately, record mistake, run zero destructive actions |
| Evidence folder already has same filenames | Risk of overwriting originals | Create separate case path; never modify source artifacts |
| Timestamps skewed by minutes | Clock drift/kubelet/backend lag | Record offsets, normalize UTC, never "translate" raw logs |
| Multi-tenant data present | Overbroad collection scope | Move to restricted store, privacy/legal review before sharing |

## 39. What Must Be Documented in the Preservation Report

A concise yet verifiable IR report should answer:

**1. What happened?** Alert type, first/last seen, initial suspicion, evidence quality, risk level, and uncertainties.

**2. Which assets are involved?** Cluster, node, namespace, Pod UID/container ID/image digest, Deployment/Job, service account, mounted volumes, external services.

**3. What was collected?** Raw Kubernetes/Docker metadata, current/previous logs, Events, audit, runtime process/network observations, CSI snapshots, file copies, image/CI/registry records; every item checksummed.

**4. What was NOT collected?** RAM, sockets, writable layers, rotated logs, node evidence, old Pod states; document reasons and follow-up owners.

**5. Which operations could have altered the scene?** `exec`/`cp`/`pause`/`stop`/`delete`/`cordon`/`NetworkPolicy`/snapshots, timestamps, executors, approvals, and purposes.

**6. How were containment and recovery approved?** Decision maker, timestamp, service/tenant impact, revoked/rotated credentials, deployed image digests.

**7. Where is evidence stored and who has access?** Case repository, encryption, ACLs, retention/legal hold, data classification, immutable originals, derivatives, and handoff logs.

### 39.1. Minimum Record Template (Copy to Case System)

```text
CASE_ID:
DISCOVERY_TIME_UTC:
INCIDENT_COMMANDER:
SERVICE_OWNER:
CLUSTER_CONTEXT:
NAMESPACE:
POD_NAME:
POD_UID:
CONTAINER_NAME:
CONTAINER_ID:
IMAGE_ID_OR_DIGEST:
NODE:
VOLUME_IDS:
ALERT_IDS:

RISK_OF_ONGOING_HARM:
CONTAINMENT_DECISION_AND_REASON:
PRESERVATION_WINDOW_AND_REASON:

EVIDENCE_ITEM:
SOURCE:
ACQUIRED_BY:
ACQUIRED_FROM_UTC:
ACQUIRED_UNTIL_UTC:
TOOL_AND_VERSION:
COMMAND_OR_METHOD:
OUTPUT_URI:
SHA256_OR_STORAGE_INTEGRITY_REFERENCE:
SENSITIVITY:
COLLECTION_LIMITATIONS:
HANDOFF_HISTORY:

MISSING_EVIDENCE_AND_REASON:
STATE_CHANGES_TAKEN:
LEGAL_HOLD_OR_RETENTION:
NEXT_ACTION_OWNER:
```

In production **never put plaintext passwords/API tokens into the record**. Output URIs should reference an evidence store ID, never a public link. Recipients verify hashes and ACLs before working on copies.

## 40. Value of Image/Build and Node Patch Evidence

After preserving pre-change state:

- Compare actual Pod image digest against registry artifacts and provenance statements.
- Review SBOM, dependency CVEs per feeds at incident time, signature verification chain, and build runner identity.
- Check image rollout/change history: did an attacker push an image or alter deployment manifests?
- Correlate runtime sensor `exec`/file-write/network events with the image filesystem baseline to pinpoint post-startup files.
- Review Secret/ServiceAccount/RBAC/NetworkPolicies and node kernel/CRI runtime patch levels at incident time.
- Inspect admission exemptions/`privileged`/`hostPath` and potential impact on host/neighboring Pods.
- If a registry image is queued for GC, ask the registry owner to preserve by digest and audit access logs promptly.

**A pre-incident PASS image scan does not refute runtime compromise.** A signed image can still contain buggy logic or be abused with valid credentials. Image trust evidence supports root cause; it does not replace live Pod state snapshots.

## 41. Specifics of Windows Containers and Runtime Sandboxes

### 41.1. Windows Containers

Windows process-isolated containers share the Windows host kernel, HCS/HNS/Windows job objects, Event Logs/ETW, and ACLs/SIDs. Do not expect Linux `/proc`, `ps aux`, or overlayfs as universal evidence. Windows Secret projection/node disks have distinct ACL/BitLocker considerations; snapshots/forensic images require operator-approved Windows node tools.

- Windows HostProcess agents hold high node privileges; suspected compromise requires host blast-radius assessment.
- Docker Windows process vs. Hyper-V isolation and Kubernetes Windows Pod support differ; never assume VM memory boundaries if Windows Pods lack Hyper-V isolation.
- Windows Event Logs/ETW/HCS/HNS logs have different retention than Linux journals/container logs.
- NTFS ACLs and BitLocker protect acquisition artifacts and Secret copies; never copy raw disks onto personal workstations.

### 41.2. gVisor/Kata/containerd Runtime Classes

Sandboxed runtimes can hold process/kernel/guest memory states in places **different** from Linux host-kernel containers:

- gVisor Sentry/Gofer logs and runtime-specific filesystem/network states.
- Kata VMs/guest kernels/VMMs/shims/guest agents; CSI volume snapshots do not capture guest memory.
- CRI/containerd shims and runtime handlers; operators must record exact handler/Node/runtime versions.
- Host-level kernel EDR/eBPF may miss guest processes under the same field model.

**Design evidence acquisition around actual implementation**, not solely `RuntimeClass` names or Kubernetes PodSpecs. VM snapshots/memory dumps require platform IR approval weighing privacy/availability risks.

## 42. Checklist Before Stopping/Deleting a Container or Pod

### Context and Risk

- [ ] Case ID opened; incident commander and evidence collector designated.
- [ ] Ongoing exfiltration/destruction assessed; emergency containment rationale logged if triggered.
- [ ] Exact Docker context/Kubernetes cluster, namespace, and asset ownership verified.
- [ ] UTC discovery/acquisition timestamps and log synchronization plan established.
- [ ] Pod UID/container ID/`imageID`, node, and owning controller identified.
- [ ] Collection RBAC/permissions and sensitive data classification reviewed.

### Volatile Evidence

- [ ] Metadata/status and current/previous app logs captured while still available.
- [ ] Kubernetes Events and audit/EDR/CNI/proxy/DNS/backend references gathered prior to retention expiry.
- [ ] Process/network evidence captured via operator-supported sources; reason logged if memory omitted.
- [ ] Writable layers, `emptyDir`, tmpfs, and other mounts identified prior to deletion.
- [ ] `docker diff` and file/volume copies or scoped operator snapshots collected.
- [ ] PVC/CSI/backup/snapshot app consistency checked where needed.
- [ ] Image digests, registry/CI metadata, and owner/controller revisions reconciled.
- [ ] No ad-hoc `exec`/debug/privileged node tools used on suspected scenes.

### Integrity, Privacy, Handoff

- [ ] Raw evidence files stored in encrypted/restricted locations, never public/shared channels.
- [ ] SHA-256 or storage-level integrity records generated and checked; originals immutable.
- [ ] Chain-of-custody logs collector, timestamps, tools, sources, actions, and transfers.
- [ ] Gaps/`NOT_COLLECTED`, sensor drops, rotated logs, and snapshot limits documented.
- [ ] Secrets/PII redacted in derivatives without overwriting raw originals.
- [ ] Stop/delete/scale/drain executed only per IR decision or documented emergency.
- [ ] Containment/restoration avoids recreating compromised artifacts lacking signature/provenance verification.
- [ ] Runbooks exist for credential rotation, node rebuilds, workload redeploys, and alert regressions.

## 43. Self-Check Questions

1. Why can `docker stop` lose evidence even though the container object remains?
2. Does `docker rm` delete all Docker named volumes by default?
3. How does `docker diff` differ from `docker cp`?
4. Why is `docker image save` not a forensic snapshot of a running container?
5. Why shouldn't `docker commit` be used to preserve RAM, sockets, and PVCs/volumes?
6. How does `kubectl delete pod` differ from `kubectl cordon node`?
7. Does `kubectl drain` "freeze" containers?
8. Why record Pod UID/container ID instead of Pod name alone?
9. Does `kubectl logs --previous` always work after a Pod is deleted?
10. Does `emptyDir` survive container restarts? What about Pod deletion?
11. Are PVCs preserved identically to `emptyDir`?
12. Is a CSI VolumeSnapshot always application-consistent?
13. Does a CSI snapshot include process memory and the container writable layer?
14. Why can reading files via `kubectl exec` affect forensic integrity?
15. Does Kubernetes `pods/exec` audit log every shell spawned by the application?
16. Why is a SHA-256 hash necessary yet insufficient to prove chain of custody?
17. When a container is actively exfiltrating data, can containment precede full memory capture?
18. If an investigator lacks `pods/exec`, should they deploy a privileged debug Pod themselves?
19. When a controller recreates a Pod, can the new Pod serve as a backup of the old Pod?
20. Why doesn't a signed container image prove runtime state remains intact?
21. Is `docker pause` equivalent to taking a memory snapshot?
22. Why must raw `docker inspect` or Pod YAML never be pasted into general chat?
23. When a runtime sensor misses events, do you report `NOT_COLLECTED` or declare the system safe?
24. Might cloud network flow/registry build history need early collection?
25. Which two criteria must be verified after collecting Docker/Kubernetes lab markers?

**Summary answers:** (1) processes/RAM/sockets vanish and cleanup can alter FS; (2) no, volumes have separate lifecycles; (3) `diff` lists changes, `cp` extracts bytes of specific files; (4) saves image layers, not runtime writable state; (5) `commit` lacks memory/network/volumes; (6) `delete` terminates the Pod, `cordon` only blocks new scheduling; (7) no, it evicts and replaces Pods; (8) avoids confusing instances/restarts/rollouts; (9) no; (10) usually survives container restarts yet vanishes on Pod lifecycle end; (11) differs, PVCs persist per storage/owner policy; (12) no, requires evaluating quiescing/driver; (13) no; (14) creates process/access side effects; (15) no; (16) hashes only verify bytes against checksums, requiring source/time/operator; (17) yes when urgently protecting data, and the decision must be recorded; (18) no, request an operator-approved path; (19) no; (20) image baseline differs from writable layers/Secrets/actions; (21) no; (22) can expose Env/Secrets/PII; (23) log coverage gap, never declare safe; (24) yes due to retention/GC; (25) markers remain readable and `SHA256SUMS --check` PASSES.

## 44. Standard References

Apply forensic commands tailored specifically to your environment's runtime/Kubernetes/cloud versions and under approved IR authority:

- [Docker — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/) — container metadata/config/state.
- [Docker — docker container diff](https://docs.docker.com/reference/cli/docker/container/diff/) — writable-layer filesystem changes.
- [Docker — docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/) — stdout/stderr and logging drivers.
- [Docker — docker container cp](https://docs.docker.com/reference/cli/docker/container/cp/) — copying paths and limitations.
- [Docker — docker container export](https://docs.docker.com/reference/cli/docker/container/export/) — filesystem export excluding volumes.
- [Docker — docker image save](https://docs.docker.com/reference/cli/docker/image/save/) — image layers and metadata archive.
- [Docker — docker container commit](https://docs.docker.com/reference/cli/docker/container/commit/) — creates image from filesystem changes, not a memory snapshot.
- [Docker — Persisting container data](https://docs.docker.com/engine/storage/) — writable layers, bind mounts, volumes, tmpfs.
- [Kubernetes — Container Lifecycle](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/) — PreStop/termination and workload impact.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — phases/restarts/termination, Pod UID, and controllers.
- [Kubernetes — Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/) — node/container logs, rotation, retention.
- [Kubernetes — kubectl logs](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/) — current logs and `--previous`.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API audit records, policies, and backends.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/) — `emptyDir`, projected volumes, volume lifecycles.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PV/PVC/reclaim policies.
- [Kubernetes — Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/) — CSI snapshot CRD/driver support.
- [Kubernetes — Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/) — debug state modifications and RBAC.
- [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/) — exec/debug commands and limitations.
- [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final) — incident response recommendations.
- [NIST SP 800-86](https://csrc.nist.gov/pubs/sp/800/86/final) — forensic techniques in incident response.
- [CNCF — Falco](https://falco.org/docs/) — runtime detection signals and event collection.

**Limitations:** exact subcommands, driver/snapshot semantics, log retention, and CRI behavior vary by version/distribution; verify on target systems. These two Docker/Kubernetes labs are instructional guides using synthetic data; authoring the lesson **does not equate to having run them on real hosts/clusters**.

## 45. Summary

**Preserving evidence before stopping or deleting a container means preserving traceability, not merely saving one log file or image.** A container/Pod spans process/RAM/network states, writable layers, temporary volumes, logs, API events, image digests, and persistent/external data—each with its own lifecycle and collection method. Before destructive operations, pinpoint Pod UID/container ID/node, record UTC timestamps and chain of custody, gather highly volatile sources minimally invasively, hash artifacts, and state missing gaps clearly. During ongoing exfiltration/destruction, containment may come first, yet **must be deliberately decided and documented**. Always distinguish Docker volumes from writable layers, Kubernetes `emptyDir` from PVC/CSI snapshots, and image save/commit from memory acquisition; safeguard Secrets/PII in evidence vaults and stop/delete/redeploy only per approved IR runbooks.
