# Collecting Processes, Connections, File Changes, and Metadata

## 1. Context: A Suspect Container Can Vanish Before Investigation

When a container is suspected of compromise, a common reflex is to **restart the Pod, delete the container, or redeploy a clean image**. While those actions can restore service quickly, they simultaneously destroy volatile information: the process tree, open sockets, network connections, file descriptors, writable-layer data, unshipped container logs, and state at detection time. Conversely, letting a suspected compromised workload run indefinitely while waiting to gather evidence can allow data to keep leaking. A workflow is needed that **balances containment, evidence preservation, integrity, and availability**.

Example incidents:

- A web application Pod spawns an unknown process after receiving a request; outbound connections spike.
- A supposedly immutable container gains a new file under a temporary write directory, or an executable in the writable layer is replaced.
- A Deployment has its image tag, service account, volume, or command altered outside a release window.
- A process inside a container accesses a runtime administration Unix socket or mounted credential files.
- A short-lived Job exits before on-call inspects the Pod; only container termination metadata, pre-restart logs, and audit events remain.

The lesson **"Collecting Processes, Connections, File Changes, and Metadata"** belongs to the **Incident Response** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. It bridges runtime detection to preservation, analysis, and recovery. Collected evidence must be correlated with image digests and provenance, Pod Security/RBAC, Linux privileges, Secrets, network policies, registries, and runtime monitoring.

### Learning Objectives

After completing this lesson, learners can:

1. Explain the collection priority order **volatile → more persistent** and the impact of investigative operations.
2. Collect in a controlled manner **process/PID/PPID, command, UID/GID, container ID, Pod UID, timestamps, and status**.
3. Distinguish **LISTEN/ESTABLISHED sockets**, DNS/flow logs, network namespaces, Unix sockets, and the limitations of connection snapshots.
4. Inspect changes in the **container writable layer**, writable volumes, ConfigMap/Secret mounts, and image digest baselines without conflating them.
5. Retrieve Docker/Kubernetes metadata using **required fields only**, avoiding leaking secrets into reports.
6. Apply hashes, manifests, UTC time synchronization, chain of custody, and evidence handoff procedures.
7. Practice Docker and Kubernetes labs using only synthetic files/connections, plus an offline evidence integrity verification lab.
8. Construct timelines, distinguish observation from inference, triage, and decide containment/rebuild/credential rotation.
9. Understand forensic limitations with distroless images, gVisor/VM sandboxes, managed Kubernetes, and short-lived Pods.
10. Apply verification checklists and runbooks without causing unintended data loss.

**Safety scope:** Labs use only test hosts/containers and namespaces that the learner is authorized to administer; never collect private keys, tokens, process environments, memory dumps, or real node filesystems. Never use privileged containers, hostPath, or Docker/containerd sockets from inside a Pod. Examples containing commands to create/delete test containers are clearly marked; never run them directly on production. Do not ad-hoc install privileged node agents or alter cluster logging/audit policies.

## 2. Investigation Objectives and Evidence Limitations

### 2.1. Four Collection Categories

| Category | What must be known | Available sources | What cannot be concluded from a single snapshot |
| --- | --- | --- | --- |
| **Processes** | Running processes, parent/child, UID, executable, args, start time, resource usage | Docker top, `/proc` when permitted, host EDR/eBPF, application/runtime logs | That a process never existed if not currently visible |
| **Connections** | Endpoint/protocol/socket, listen/established, netns, flow time, bytes | `ss` or `/proc/net` in test sandbox, CNI flows, firewall/DNS logs, eBPF | That no connections existed prior to the snapshot |
| **File changes** | Which files were added/modified/deleted, hash/mtime/owner, layer vs volume | Docker diff, approved volume snapshot, FIM/audit, image digest baseline | That a file was read/exfiltrated merely because mtime changed |
| **Metadata** | Pod UID, owner, node, container ID, imageID, restart count, RuntimeClass, service account, volume refs, policies | Selected `docker inspect` fields, Kubernetes JSONPath queries, audit/events | That valid configuration means the workload is safe |

**Do not conflate "file changed" with "malware modified the file"** without distinguishing legitimate tasks, overlayfs semantics, image updates, application configs, and mount mechanics.

### 2.2. Three State Tiers Must Be Distinguished

~~~mermaid
flowchart LR
    A["Built/signed image and digest"] --> B["Container runtime instance"]
    B --> C["Processes and writable filesystem"]
    K["Pod/Deployment spec at API"] --> R["kubelet/CRI creates sandbox"]
    R --> B
    V["PVC, emptyDir, projected volumes"] --> C
    MON["Runtime/network/API audit logs"] --> E["Incident evidence"]
    C --> E
    K --> E
    A --> E
~~~

- **Image:** Immutable by digest in the registry, though tags can move. Image signatures/provenance confirm the release chain rather than recording every runtime mutation.
- **Container instance:** Has a unique ID, dedicated writable layer or mounts, lifecycle, and specific PIDs. Redeploys/restarts can spawn a new container with a different ID.
- **Kubernetes Pod:** Has a UID, spec, node, and container statuses; one Deployment name can map to multiple Pod UIDs over time.
- **Volumes:** PersistentVolumeClaims can outlive Pod recreation; `emptyDir` lives for the Pod lifetime; ConfigMap/Secret projected volumes are updated by kubelet via dedicated mechanisms.
- **Host/node:** Centralized evidence systems, CNI, kubelet, CRI, kernel tracing, and log collectors must be handled via separate platform/IR permissions.

### 2.3. Verifiable Investigation Questions

Before collecting, formulate specific hypotheses, e.g.:

1. Does the running image match the approved digest?
2. After which request/rollout did the unknown process start, and what are its parent/child lineage and identity?
3. Are there abnormal TCP/UDP/Unix sockets in the exact network namespace?
4. Which files originated in the writable layer vs. authorized volumes?
5. Under which ServiceAccount, capabilities, seccomp profile, and runtime class is the Pod running?
6. Who/what event modified the Deployment/Secret/ConfigMap/RoleBinding?
7. Which network paths appeared before/after the file-change timestamp?
8. Could credentials mounted/issued to the workload have been exposed?
9. Once the Pod or container is gone, what evidence persists in central logs/audit/storage?
10. What is the confidence level of each observation, and what compensating evidence sources exist?

## 3. Prioritizing Volatile Data Preservation and Containment

### 3.1. Priority Depends on Urgency

| Volatility | Examples | Priority handling |
| --- | --- | --- |
| **Highly volatile** | Process state, open FDs, socket connections, in-flight requests | If it does not increase risk, take a fast snapshot using existing tools |
| **Volatile** | Pre-restart Pod/container status, Docker writable layer, ephemeral volumes | Preserve before delete/recreate if feasible and IR-authorized |
| **Short-lived** | Kubernetes Events, container stdout logs, previous container logs, node journal | Ship immediately to central/authorized storage; check retention |
| **Relatively durable** | Deployment/Pod specs in API, registry image digests, GitOps commits, CI provenance | Record revision/resourceVersion and trace timestamps |
| **More durable if protected** | Immutable object storage, registry signed artifacts, central audit/SIEM, approved volume snapshots | Hash, log chain of custody, and protect access |

This order is **not a rule to wait until everything is collected before isolating**. When active exfiltration or daemon/node control is detected, responders must execute containment per procedure immediately or in parallel with capture. Document what evidence was lost due to the isolation decision; system safety and damage minimization can take priority over forensic completeness.

### 3.2. Operations That Can Alter Evidence

- **`kubectl delete pod` / `rollout restart` / `docker rm`:** Destroys the container instance, process tree, sockets, and non-persistent writable layer.
- **`kubectl exec` / `docker exec`:** Spawns new processes, FDs, logs, and can alter the filesystem; use only in labs or when IR-approved.
- **`kubectl debug` / ephemeral container:** Modifies PodSpec/status and creates a new workload; requires separate admission rights and cannot be considered a zero-impact snapshot.
- **Reading sensitive files:** Can trigger access logs, update `atime` depending on mount options, and leak contents into terminals/tickets.
- **Copying/tarring live volumes:** May be inconsistent with concurrent writes and touch file metadata; quiesce/snapshot per app if consistency is required.
- **Running tools on the node:** May require high privileges, consume resources, and alter process state; use platform/IR-approved tools.
- **Modifying network policies:** Can cut connections currently under observation, yet is a key containment measure; record timestamp and decision owner.

**In production, prioritize existing read-only APIs/agents before considering intrusive tools.** Memory captures, disk imaging, or deep forensic collection belong to specialized advanced IR workflows, not host-privileged lab exercises.

### 3.3. Minimum Decision Record

~~~text
Incident ID: IR-CONTAINER-004-DEMO
Detection time (UTC): 2026-12-01T09:00:00Z
Decision owner: on-call security / platform
Scope: namespace, Pod UID, container ID, node (if known)
Risk: suspicious process + external connection
Action: snapshot metadata/logs and isolate egress
Evidence possible before containment: yes/no + reason
Action time (UTC): actual recorded time, not assumed
Tradeoff: which volatile evidence may be lost
Next checkpoint: image digest / SA RBAC / filesystem changes / audit
~~~

Values are placeholders. Never place tokens, passwords, or raw env in the record. Use a reliable UTC clock; if nodes have clock skew, record the offset/uncertainty rather than asserting exact cross-node event ordering.

## 4. Recording Accurate Identities: Cluster, Pod UID, Container ID, and Image Digest

### 4.1. Never Rely Solely on Pod Name or Image Tag

| Field | Question | Notes |
| --- | --- | --- |
| **cluster/context** | Which system is being inspected? | Do not target production when thinking it is kind |
| **namespace** | Which security boundary owns the workload? | Namespace names can be reused |
| **Pod name and UID** | Which Pod instance? | UID distinguishes recreated Pods sharing a name |
| **ownerReferences** | Which ReplicaSet/Job/DaemonSet owns the Pod? | Controller revision and ownership require correlation |
| **nodeName** | On which node was the Pod scheduled? | Crucial for CRI/CNI/eBPF coverage |
| **container name and containerID** | Which instance of app/init/sidecar? | Restarts create new IDs; name alone is insufficient |
| **image ref and imageID** | Declared tag/digest and pulled content? | Check manifest/index and runtime digest semantics |
| **restartCount/startedAt/lastState** | What is the container's lifecycle? | Current state only; does not replace central log history |
| **runtimeClassName** | Which runtime was requested? | Verify actual CRI handler if critical |
| **serviceAccountName** | Which K8s identity is attached? | Does not prove the token was read |
| **securityContext/volumes** | Which privileges were granted? | Audit hostPath/Secret mounts and mutability |

**PodSpec represents API-accepted intent**, not proof of what processes actually executed. Conversely, a syscall event does not show who modified the Deployment: Kubernetes audit/GitOps is required.

### 4.2. Retaining Release and Baseline Information

- Collect **image digest** (where available) rather than just **nginx:latest** or **app:v1**.
- Look up GitOps commit, CI build ID, SBOM, and signature/provenance verification results.
- Compare current PodSpec against the approved manifest/version, noting admission mutations.
- Check timestamps for rollouts, image pulls, container starts, and API changes.
- Check registry audit if a new image digest appeared or a tag moved.
- Do not assume an unfamiliar process belongs to an attacker if it already exists in the image/release baseline.

## 5. Collecting Process Information Without Excessive System Impact

### 5.1. Which Fields Should a Process Snapshot Include?

A minimum record per process:

~~~text
UTC timestamp
Host/node + container ID + Pod UID
PID in observed namespace, PPID, executable, name
UID/GID, start time, state, CPU/memory context if captured
Command line (redacted; may contain secrets)
Parent/child lineage and related process event IDs
Runtime/collector version and provenance of observation
Known limitations: process already exited? PID namespace visibility? dropped events?
~~~

**Container PIDs and host PIDs can differ.** PIDs can also be reused after a process exits. A single row showing `PID=1234` across timestamps does not prove it is the same process; process start time, container ID, and telemetry source are needed.

### 5.2. Collection Sources by Intrusiveness

| Source | Action | Intrusiveness / limitations |
| --- | --- | --- |
| **Docker top** | View container processes via daemon | Avoids spawning a new shell inside container, still uses daemon API |
| **Docker inspect** | Fetch host PID, state, container ID | Point-in-time snapshot, no process history |
| **Falco/Tetragon/EDR logs** | Exec/process tree history | Reliable only per verified coverage and dropped-event metrics |
| **Kubernetes/CRI metadata** | Fetch container statuses, node, and runtime | Kubernetes API has no native container process-list command |
| **/proc** from inside container | PID, comm, status, fd, net | Requires exec/intrusive access and privileges; distroless may lack tools |
| **kubectl debug/ephemeral container** | Add observation tooling | Mutates Pod and privilege boundaries; requires separate approval |
| **IR-managed node tooling** | View host PID/netns and cgroups | Very high host privilege; never run ad-hoc |

### 5.3. Significance of Command Lines

The **cmdline/args** field is invaluable for detecting unusual shells, script interpreters, or altered entrypoints, yet can contain:

- Passwords or tokens mistakenly passed as flags;
- User/customer identifiers or internal paths;
- Queries/URLs containing bearer tokens;
- Data rewritten by the process into `argv`.

Perform **intentional redaction** before saving to dashboards/tickets. Never export raw **/proc/*/environ**, shell history, or memory dumps as routine inspection steps.

### 5.4. Correlating Process Trees with Other Events

A process event must be correlated with:

1. **Image digest**: does the executable belong to a valid release?
2. **Process parent**: app server, shell from exec, cron-like job, or sidecar?
3. **Command/event time**: right after a request, rollout, user exec, or credential read?
4. **UID/GID/capabilities**: is least privilege in effect?
5. **Open files/sockets**: did it touch secrets, configs, or control sockets?
6. **Network egress**: did the process open out-of-baseline connections?
7. **Kubernetes audit**: was `kubectl exec` or an ephemeral container intentionally invoked by an admin?

**Absence of a running process right now does not prove it never existed.** Short-lived processes can exit before a snapshot; consult exec history and central event logs if configured.

## 6. Collecting Network Connections and Unix Sockets

### 6.1. Distinguishing LISTEN, ESTABLISHED, and Flow History

~~~mermaid
flowchart TD
    S["Socket/network telemetry"] --> L["LISTEN: waiting endpoint"]
    S --> E["ESTABLISHED: current TCP"]
    S --> U["UDP socket / datagrams"]
    S --> X["Unix domain socket IPC"]
    L --> C["Join netns + PID + Pod/container"]
    E --> C
    U --> C
    X --> C
    C --> F["CNI/firewall/DNS/flow/API audit timeline"]
~~~

**LISTEN** shows a process or service listening at an endpoint, not that external clients connected. **ESTABLISHED** in a snapshot shows TCP connections at that instant, not all historical connections. **UDP** lacks TCP-like connection state; datagram send/receive telemetry may require separate sources. **Unix sockets** may be Docker/containerd/SSH agent sockets or internal app sockets; significance depends on the backing service.

### 6.2. Addressing by Namespace

- Containers have isolated network namespaces; **127.0.0.1 inside a container** is not necessarily the host.
- Containers in the same Kubernetes Pod typically share the Pod network namespace, yet do not automatically share the process namespace.
- HostNetwork Pods, CNI dataplanes, overlays/encapsulation, Service NAT, and proxies can make host-observed addresses differ from what the process sees.
- Docker bridge, rootless network backends, Desktop VMs, or remote daemons have distinct behaviors.
- NetworkPolicies and service meshes can alter packet paths; obtain flow logs matching actual topology.

**Do not rely solely on running `ss` on the host and guessing which Pod owns a socket.** Map via netns, cgroup, container ID/Pod UID, and CNI/CRI metadata.

### 6.3. Available Connection Sources

| Source | Information | Limitations |
| --- | --- | --- |
| **`ss -tunap/-xap`** in exact namespace and privilege | TCP/UDP/Unix sockets, ports, processes if kernel permits | Snapshot only, process mapping may be incomplete, commands can be sensitive |
| **`/proc/net/tcp`, `/proc/net/udp`** | Raw socket table of network namespace | Hex addresses/states, not definitively tied to processes |
| **Falco/Tetragon/EDR** | connect/accept/send/recv events | Kernel/runtime coverage, dropped events |
| **CNI/Hubble/flow telemetry** | Pod-to-Pod/egress, policy verdicts | Does not directly prove process read a file |
| **DNS logs** | Domains queried/resolved | Not proof of successful communication |
| **Service mesh/access logs** | HTTP/gRPC destinations/statuses, mTLS identities | Covers only proxy-routed traffic |
| **Firewall/conntrack** | Point-in-time flows/translations | Can expire quickly, does not always identify process |
| **Docker inspect NetworkSettings** | IPs/network attachments, ports | No historical TCP connections |

For investigating **Docker sockets**: a Unix socket file mounted read-only **can still be connected to** if permissions allow. A connect event only proves a connection (or attempt) to the API endpoint; daemon audit logs are needed to know what actions were requested/executed.

### 6.4. Do Not Generate New Connections to Pretend They Are Snapshots

Running **curl** creates new traffic and alters the system. In production, rely on existing flow logs and IR-approved snapshots; if active network testing is unavoidable, label it explicitly as **test traffic** and never mix it into the suspect behavior timeline.

In labs, intentionally create **loopback connections between test processes** to distinguish LISTEN from requests without Internet egress or port scanning.

## 7. Collecting File Changes: Writable Layer, Mounts, and Image Baseline

### 7.1. What Does `docker diff` Show?

Docker provides **`docker diff CONTAINER`** to list changes in a container's writable filesystem layer relative to the image baseline per engine capability. Common flags:

| Flag | Meaning | Example |
| --- | --- | --- |
| **A** | Added | New file created in writable layer |
| **C** | Changed | File/metadata modified |
| **D** | Deleted | File in image masked/hidden via whiteout in writable layer |

Illustrative example output:

~~~text
A /tmp/ir-demo-004.txt
C /var/cache/app
D /etc/example-old.conf
~~~

**Warning:** This is illustrative output only. **`docker diff` is not a tool for comparing mounted volumes or PVCs**. Data on bind mounts, named volumes, or external filesystems is usually **not** reflected as writable image-layer changes. It is not an immutable forensic snapshot. An `A` file may be created legitimately by the app, not automatically malware.

### 7.2. Do Not Confuse Filesystem Layers

~~~mermaid
flowchart TD
    IMG["OCI image layers / digest baseline"] --> ROOT["Container merged rootfs"]
    UPPER["Container writable layer"] --> ROOT
    BIND["Bind mount from host"] --> ROOT
    VOL["Named volume / PVC / emptyDir"] --> ROOT
    PRJ["ConfigMap/Secret projected volume"] --> ROOT
    ROOT --> EVID["Observed file changes require source identification"]
~~~

- **Image:** Use verified digests and release manifests to establish expected content. Image pulls/tags do not record runtime writes.
- **Writable layer:** Per-container-instance data, lost when the instance is removed (depending on runtime lifecycle).
- **Bind/named volumes:** Have separate lifecycles and owners; can survive container recreation.
- **PVC:** Storage backing belongs to CSI/StorageClass; snapshotting requires permissions and may not be app crash-consistent.
- **emptyDir:** Tied to the **Pod** lifecycle; differs from PVCs and vanishes when the Pod is deleted.
- **ConfigMap/Secret projected volumes:** Kubelet's atomic symlink/update mechanism alters inodes/mtimes; do not assume those updates are malicious.

### 7.3. File Metadata to Collect

| Field | Purpose |
| --- | --- |
| **Canonical path and mount source** | Distinguish image layer, volume, or hostPath |
| **Type/mode/UID/GID/ACL** | Who can read/write, whether permissions changed |
| **Size, mtime, ctime, inode** | Modification signs and file identity in that FS |
| **atime** | May aid read inference depending on mount options, yet easily misleading |
| **Content hash (SHA-256)** | Verify byte integrity of snapshot |
| **Image digest and volume snapshot ID** | Comparison baseline |
| **Timestamp + tool/collector + scope** | Trace how evidence was collected |
| **Symlink/overlayfs/CSI semantics** | Avoid misinterpreting inodes/paths/times |

**`ctime` in Unix does not reliably mean "creation time."** It mainly records inode/status metadata changes depending on filesystem. **`mtime`** does not prove who modified a file; **`atime`** can be disabled/`relatime` or altered by the investigation itself. A hash represents the bytes of a captured copy, not who created those bytes.

### 7.4. When Files Have Already Been Deleted

When a file is deleted, clues may still exist in:

- `docker diff` marked **D** if within engine-tracked writable layers;
- Central file integrity/audit logs;
- Open FDs pointing to unlinked inodes if a process still holds them and monitoring can access them;
- Volume snapshots/backups;
- Image baselines or Git artifacts.

**Do not perform raw data carving or read node disks directly** in labs/clusters. Forensic disk acquisition requires dedicated IR authority/procedures, can halt workloads, and impacts other tenants.

### 7.5. Hashing Does Not Guarantee a Clean Source

SHA-256 of a collected file proves the ability to **re-verify the exact bytes captured**; it does not prove the original file wasn't altered prior to capture. Combine with signed baselines, registry attestations, audit logs, chain of custody, and immutable storage. Never log a hash and call it a "digital signature" or "provenance."

## 8. Collecting Docker Metadata with Minimal Fields

### 8.1. Which Docker System Is Being Used?

The Docker CLI can target a local daemon, remote daemon, or Docker Desktop VM. Before collecting:

~~~bash
# On an authorized TEST Docker host or approved IR workflow.
docker context show
docker version
~~~

**Do not run destructive commands using a context received from an unknown config.** Rootful Docker daemon/socket access often equates to broad host admin rights; responders must be authorized, and outputs can disclose sensitive paths, volumes, and environments.

### 8.2. Field-Level Snapshots

~~~bash
# CONTAINER is a name or ID owned by the learner/IR.
docker inspect CONTAINER \
  --format 'id={{.Id}} name={{.Name}} image_ref={{.Config.Image}} image_id={{.Image}}'

docker inspect CONTAINER \
  --format 'started={{.State.StartedAt}} running={{.State.Running}} host_pid={{.State.Pid}}'

docker inspect CONTAINER \
  --format 'user={{.Config.User}} privileged={{.HostConfig.Privileged}} netmode={{.HostConfig.NetworkMode}}'

docker inspect CONTAINER \
  --format '{{json .Mounts}}'

docker inspect CONTAINER \
  --format '{{json .NetworkSettings.Networks}}'

docker top CONTAINER
docker diff CONTAINER
docker logs --timestamps --tail 100 CONTAINER
~~~

These commands are **observational examples**; substitute **CONTAINER** with an authorized resource. **Full `docker inspect` JSON** can contain plaintext env/labels/paths/secret refs; hence the example intentionally selects fields. Even **`docker top`** or logs can expose tokens in `argv`/output; never push raw outputs into unprotected tickets.

### 8.3. Image Metadata to Cross-Check

- **`Config.Image`** in a container can be a user-declared tag/reference.
- **`Image`** in container inspect is typically the engine's image ID, not always identical to the **OCI manifest digest from the registry**.
- **`RepoDigests`** from image metadata (if present) help trace registry references, requiring awareness of multi-platform indexes/manifests.
- **`ImageID`** in Kubernetes `containerStatuses` can also be formatted per runtime implementation.
- **Signatures and provenance** must be verified against the **exact subject digest** deployed; never assume signing a tag is enough.

In incident reports, store **`image_ref`**, **runtime image ID**, **verified registry manifest/index digest**, and each field's source separately. Never collapse them into one generic **`image_digest`** variable if algorithms/objects differ.

## 9. Collecting Kubernetes Metadata Safely via Field-Level Selectors

### 9.1. Why Not Dump Everything?

A **`kubectl get pod -o yaml/json`** file can expose:

- Literal environment variables, command args, or annotations containing app-declared sensitive data;
- Volume mount paths, Secret references, imagePullSecrets;
- Internal IPs, cloud identifiers, or internal resource names;
- Debug/incident annotations that shouldn't be shared widely.

**Having permission to read PodSpec does not mean exporting all of it into public logs.** Here, prefer **JSONPath/custom-columns** extracting low-sensitivity metadata. When full objects must be preserved as evidence, store them in an encrypted, RBAC-protected IR vault and redact before sharing.

### 9.2. Read-Only API Commands

~~~bash
# Check context/cluster before collecting; use no resource-modifying commands.
kubectl config current-context
kubectl cluster-info

# Substitute namespace/pod with an authorized workload.
kubectl -n YOUR_NAMESPACE get pod YOUR_POD \
  -o jsonpath='{.metadata.name}{"\n"}{.metadata.uid}{"\n"}{.metadata.resourceVersion}{"\n"}'

kubectl -n YOUR_NAMESPACE get pod YOUR_POD \
  -o jsonpath='{.spec.nodeName}{"\n"}{.spec.serviceAccountName}{"\n"}{.spec.runtimeClassName}{"\n"}'

kubectl -n YOUR_NAMESPACE get pod YOUR_POD \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.containerID}{"\t"}{.imageID}{"\t"}{.restartCount}{"\n"}{end}'

kubectl -n YOUR_NAMESPACE get pod YOUR_POD \
  -o jsonpath='{range .status.initContainerStatuses[*]}{.name}{"\t"}{.containerID}{"\t"}{.imageID}{"\t"}{.restartCount}{"\n"}{end}'
~~~

JSONPath expressions return empty when fields are omitted; e.g., **`runtimeClassName`** may be absent when using the default runtime. Never infer the runtime is **`runc`** solely from an empty field; verify node/CRI configuration if relevant to conclusions.

### 9.3. Status, Events, and Logs

~~~bash
kubectl -n YOUR_NAMESPACE get pod YOUR_POD -o wide

kubectl -n YOUR_NAMESPACE get events \
  --field-selector involvedObject.name=YOUR_POD \
  --sort-by=.lastTimestamp

kubectl -n YOUR_NAMESPACE logs pod/YOUR_POD \
  -c YOUR_CONTAINER --timestamps --tail=100

# Only if the container restarted and previous logs still exist:
kubectl -n YOUR_NAMESPACE logs pod/YOUR_POD \
  -c YOUR_CONTAINER --previous --timestamps --tail=100
~~~

**Kubernetes Events have short TTLs/retention and are not an immutable audit source.** **`kubectl logs --previous`** only retrieves logs from the previous terminated container if kubelet/runtime still holds them; it does not guarantee retrieving history across all restarts. Container stdout/stderr may also suffer log rotation or collector disconnections.

**Do not dump full production logs into chat.** Logs can hold credentials, PII, authorization headers, or customer payloads. Collect per IR workflow, filter time/volume, and safeguard output.

### 9.4. Sources for Timeline Reconstruction

1. Pod creation/updates, `ownerReferences`, `resourceVersion`, and deployment history.
2. Kubernetes API audit (if enabled): actor, verb, resource, result, and timestamp.
3. Admission policy decisions, Sigstore/image verification, Pod Security events.
4. Container runtime/CRI/kubelet lifecycle logs.
5. CNI flows/DNS, cloud provider audit, and ingress gateway/access logs.
6. GitOps/CI changes, registry push/tag/signature/provenance records.
7. Volume snapshots/backups and file integrity events.

A **`resourceVersion`** is not a global timestamp/sequence for comparing across arbitrary resources; combine **event timestamps and audit records**, noting sources, timezones, and uncertainties.

## 10. Chain of Custody Procedure for Digital Evidence

### 10.1. Controlled Collection

Each collection action should record:

~~~text
Case: IR-CONTAINER-004
Collector/owner: role approved by response team
Time collected: UTC ISO 8601 with source clock
System: cluster/context, namespace, Pod UID, node, container ID
Evidence type: process | sockets | filesystem | metadata | logs
Method/tool/version: exact read-only command or approved collector
Source scope: fields/files, start/end timestamps
Permissions: approved read access, no privileged debug by default
Output: protected evidence object path or ID
Hash: SHA-256 of collected bytes, verified after transfer
Redaction: note whether content is raw/protected or sanitized derivative
Impact on source: none known | exec created process | containment performed
Custody: person/service and timestamp for each transfer
Gaps: missing logs, dropped events, node clock skew, Pod already terminated
~~~

If maintaining both **raw restricted** and **redacted analytic copies**, hash them independently and document the source → derivative relationship. Never substitute the redacted copy's hash for the raw original's hash.

### 10.2. SHA-256 and Integrity Evidence

Example on an evidence directory **containing lab data only**:

~~~bash
# Run in a pre-verified EVIDENCE_TEST directory.
sha256sum processes.txt network.txt changes.txt metadata.txt \
  > evidence.sha256

sha256sum -c evidence.sha256
~~~

**Expected:** All lines return **OK** if files remain unchanged. However, an attacker able to alter both files and the checksum manifest can recompute matching hashes; store the manifest in an IR vault with **write protection/immutable retention**, verified timestamps, and auditing. Hashes do not prove who created the file or that the source was truthful before collection.

### 10.3. Time Synchronization and Uncertainty

- Kubernetes API server, nodes, daemons, CNI, CI, and registry logs may exhibit clock skew.
- Full UTC timestamps, timezone offsets, and explicit millisecond/nanosecond precision prevent confusion.
- When timestamps lack timezone or precision, mark **UNKNOWN OFFSET** rather than guessing.
- **Ingest time** differs from **event time**; collectors may deliver events late.
- **Responder `kubectl exec` events** must also appear in the timeline so they are not confused with attacker processes.

**An accurate timeline is more than sorting a timestamp column.** It must include sources, context, confidence, and error bounds.

## 11. Distinguishing Read-Only Collection from Intrusive Operations

| Action | Nature | Recommendation |
| --- | --- | --- |
| Get Pod/container metadata by field | Read-only API | First priority |
| Read central audit/CNI/Falco/EDR logs | Read-only per permissions | First priority, limit secrets |
| Docker top/inspect/diff | Observation via daemon API | Use when authorized and container is alive |
| `kubectl logs`/`--previous` | Read container stdout/stderr | Use early, check retention/redaction |
| `docker exec`/`kubectl exec` for `ps`/`ss`/hash | Spawns new process and may alter state | **Lab or IR-approved only**, mark impact |
| `kubectl debug`/ephemeral container | Alters PodSpec and adds container | Restricted, not zero-impact |
| CSI snapshot/PVC clone | Preserves volume longer-term | Platform/storage admin, check consistency |
| Node root shell, disk image, memory capture | Broad privileges, highly sensitive data | Dedicated IR path, no labs on shared clusters |
| Delete/recreate container/Pod | Destroys volatile evidence | Only after decision record/necessary containment |

**Investigation may require intervention**, yet responder actions must be separated from suspect behavior. Never mark a node/Pod "clean" merely because a **`ps`** command saw no process after it exited or restarted.

## 12. Lab A — Docker: Reproducing Processes, Loopback, Writable Layer, and Metadata

### 12.1. Objective and Prerequisites

This Docker lab uses **a dedicated container**, listens for HTTP **on loopback only**, creates **a synthetic file under `/tmp`**, and collects various evidence items. It performs no network scanning, uses no Docker socket inside the container, accesses no credentials, mounts no home directory, and generates no Internet traffic.

**Prerequisites:**

- **Test** Docker Engine host or Docker Desktop where you are authorized to run Docker CLI, Bash shell, and **`sha256sum`**.
- Image **`python:3.12-alpine`** approved by the team; this is an illustrative tag, whereas production requires pinning digests + verifying signatures.
- Container name **`ir-docker-lab-004`** does not exist yet; if someone else's resource exists, **do not delete/overwrite**, choose another name and update commands consistently.
- Sufficient resources for a lightweight Python HTTP server.
- Never run the lab on a Docker host serving production workloads.

**Important note:** The lab container **omits `--read-only`** so a writable image layer can be observed via `docker diff`. This is a test setup isolated via `network none`, non-root UID, dropped capabilities, and resource limits; **not a recommendation for production applications**. Production should use a read-only root filesystem with appropriate writable volumes and dedicated volume-capture tools.

### 12.2. Preflight Context and Lab Evidence Directory

~~~bash
set -eu

docker context show
docker version

LAB_D="$(mktemp -d)"
chmod 700 "$LAB_D"

printf 'Evidence folder (lab only): %s\n' "$LAB_D"

# Check name uniqueness before creation; if existing, do not overwrite.
docker ps -a --filter 'name=^/ir-docker-lab-004$' \
  --format '{{.Names}}'
~~~

**Expected:** Container name output is blank before creation. If non-blank, stop and choose a new name. **`LAB_D`** holds **synthetic evidence** only—never use as a production evidence directory.

### 12.3. Start Server Listening on Loopback Only, Exposing No Host Ports

~~~bash
docker run -d \
  --name ir-docker-lab-004 \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --pids-limit 64 \
  --memory 192m \
  --cpus 0.50 \
  python:3.12-alpine \
  python -B -m http.server 18080 \
    --bind 127.0.0.1 \
    --directory /tmp
~~~

**Expected:** The container runs a Python server bound solely to **`127.0.0.1:18080` inside the container namespace**, publishing no host ports and allowing no external egress thanks to **`--network none`**. The host itself gains no port 18080 HTTP service from this example.

If the Docker backend lacks support for resource limits or loopback under `network none`, stop and record **`BLOCKED_BY_RUNTIME`**. Never switch to **`--network host`**, **`--privileged`**, or mount an admin socket just to force a PASS.

### 12.4. Collect Process and Metadata from the Docker Daemon

~~~bash
docker inspect ir-docker-lab-004 \
  --format 'id={{.Id}} ref={{.Config.Image}} image_id={{.Image}} started={{.State.StartedAt}}' \
  > "$LAB_D/identity.txt"

docker inspect ir-docker-lab-004 \
  --format 'user={{.Config.User}} privileged={{.HostConfig.Privileged}} netmode={{.HostConfig.NetworkMode}} host_pid={{.State.Pid}}' \
  > "$LAB_D/runtime.txt"

docker top ir-docker-lab-004 > "$LAB_D/processes.txt"

docker inspect ir-docker-lab-004 \
  --format '{{json .NetworkSettings.Networks}}' \
  > "$LAB_D/network-attachments.json"

cat "$LAB_D/identity.txt"
cat "$LAB_D/runtime.txt"
~~~

**Expected:** user **`10001:10001`**, privileged **`false`**, netmode **`none`**, container ID/image ID, and the Python process. **`docker top`** reads processes via the Docker daemon without spawning a shell inside the container. Command lines can contain secrets in real environments; this lab uses none. Never auto-forward full production **`docker top`** outputs to public tickets.

### 12.5. Trigger an Intentional Loopback Connection

~~~bash
# Lab only: docker exec spawns an extra process and must be logged in the timeline.
docker exec ir-docker-lab-004 python -B -c '
from urllib.request import urlopen
with urlopen("http://127.0.0.1:18080/", timeout=3) as response:
    assert response.status == 200
print("PASS: loopback HTTP request 200")
'
~~~

**Expected:** **`PASS: loopback HTTP request 200`**, and the HTTP server logs a GET to stdout/stderr. If the server isn't up yet, check **`docker logs`** and retry in the test environment; do not treat startup timing as a security alert.

**Investigation trace:** This traffic was intentionally generated by the responder. Label it **`test-generated`** in the timeline, never classifying it as attacker outbound connections.

### 12.6. Snapshot Network Namespace via `/proc/net/tcp`

~~~bash
docker exec ir-docker-lab-004 python -B -c '
from pathlib import Path
rows = Path("/proc/net/tcp").read_text().splitlines()[1:]
listeners = [
    row for row in rows
    if len(row.split()) > 3
    and ":46A0" in row.split()[1]
    and row.split()[3] == "0A"
]
for row in listeners:
    print(row)
assert listeners, "Expected listener port 18080 not found"
print("PASS: local TCP LISTEN observed")
' > "$LAB_D/network.txt"

cat "$LAB_D/network.txt"
~~~

**Explanation:** **`46A0`** is port **`18080`** in hexadecimal; **`0A`** is the TCP **`LISTEN`** state in Linux **`/proc/net/tcp`**. The command checks inside the container's netns without touching host networking. If the runtime masks/alters `/proc` or the server exited, investigate the environment and record **`NOT_OBSERVED`**, never concluding "no socket existed."

**LISTEN does not mean an external client connected.** The prior client connection was short-lived so it may no longer appear in the snapshot; logs/flow events build that history.

### 12.7. Create a Synthetic File Change and Check `docker diff`

~~~bash
docker exec ir-docker-lab-004 python -B -c '
from pathlib import Path
p = Path("/tmp/ir-demo-004.txt")
p.write_text("SYNTHETIC_CHANGE_ONLY\n", encoding="utf-8")
assert p.read_text(encoding="utf-8") == "SYNTHETIC_CHANGE_ONLY\n"
print("PASS: fake file created in writable layer")
'

docker diff ir-docker-lab-004 > "$LAB_D/changes.txt"

cat "$LAB_D/changes.txt"

grep -F '/tmp/ir-demo-004.txt' "$LAB_D/changes.txt"
~~~

**Expected:** `docker diff` output lists the new file, typically **`A /tmp/ir-demo-004.txt`**. This marks an intentional responder change, **not malware**. The lab rootfs allows writes, unlike a production read-only rootfs.

**Boundary:** When files sit on a Docker bind mount/named volume or Kubernetes PVC, **`docker diff` may not show those changes**; use storage-appropriate snapshots/hashes/volume monitoring. An **`A`** entry in `docker diff` does not prove which process created the file without process/file auditing.

### 12.8. Collect Logs, Final Snapshot, and Hash

~~~bash
docker logs --timestamps --tail 50 ir-docker-lab-004 \
  > "$LAB_D/logs.txt" 2>&1

(
  cd "$LAB_D"
  sha256sum identity.txt runtime.txt processes.txt \
    network-attachments.json network.txt changes.txt logs.txt \
    > evidence.sha256

  sha256sum -c evidence.sha256
)
~~~

**Expected:** Every entry in manifest **`evidence.sha256`** returns OK. Hashes verify that **collected copies** remained unaltered since manifest generation; they do not prove the source was previously clean. HTTP request logs carry Docker-recorded timestamps, while process and file snapshots capture distinct instants; do not assume they occurred at the exact same moment.

### 12.9. Negative Checks on Protection Config

~~~bash
# Disallow external networking in the lab.
test "$(docker inspect ir-docker-lab-004 \
  --format '{{.HostConfig.NetworkMode}}')" = "none"

# Test container is unprivileged.
test "$(docker inspect ir-docker-lab-004 \
  --format '{{.HostConfig.Privileged}}')" = "false"

# Process UID/GID is a non-root identity.
test "$(docker inspect ir-docker-lab-004 \
  --format '{{.Config.User}}')" = "10001:10001"

echo "PASS: isolated demo config"
~~~

**Expected:** PASS. No Docker/CRI sockets, kubeconfigs, or cloud tokens were intentionally mounted. This is **configuration validation**, not proof that a runtime/kernel is immune to exploitation.

### 12.10. Clean Up Exact Container and Retain Synthetic Evidence as Needed

~~~bash
# Only when container was created by the lab and contains no one else's data.
docker stop ir-docker-lab-004
docker rm ir-docker-lab-004

# Never run prune across the whole Docker host.
printf 'Review lab evidence before optional cleanup: %s\n' "$LAB_D"
~~~

Retain **`LAB_D`** if practicing subsequent timeline/hash labs. Never delete a real workload right after collecting evidence without containment/ownership decisions; stop/rm here applies solely to the created test container.

### 12.11. Docker Verification Table

| Evidence | Expected | Conclusion scope |
| --- | --- | --- |
| identity/runtime | ID/start time/non-root/network none | Runtime config of test container |
| `docker top` | Python server process | Process alive at snapshot time |
| `network.txt` | Local TCP LISTEN 18080 | Listener active at snapshot time |
| `logs.txt` | HTTP GET from loopback test | Lab-generated request occurred |
| `changes.txt` | File `A` under `/tmp` | Writable layer changed |
| `evidence.sha256` | All OK | Lab evidence files unaltered since hashing |
| No Docker/CRI socket mount | Paths absent in test config | Only that the lab container lacked those mounts |
| stop/rm | Lab resources cleaned | Subsequent volatile evidence gone |

## 13. Lab B — Kubernetes: Metadata, Process, Loopback, and Volume Change

### 13.1. Prerequisites and Permissions

This lab uses a **new test namespace**, requires no host/root access, mounts no Docker socket, and places no kubeconfig inside the Pod. Learners hold permission to create namespaces/ConfigMaps/Pods and run **`kubectl exec`/`logs`** within their managed lab. In production, **`kubectl exec` spawns processes and can alter evidence**, so never treat this lab command as a non-intrusive collection technique.

**Assumptions:**

- Test/staging cluster with functioning Kubernetes API, scheduler, CNI/CRI, and image pull.
- Image **`python:3.12-alpine`** permitted by platform; production must pin verified digests.
- Namespace **`ir-collection-lab-004`** does not belong to anyone else; if taken, stop/pick another name consistently.
- Pod Security Admission **Restricted** can be enforced on the dedicated namespace.
- If using a sandboxed runtime like gVisor, check `/proc` and filesystem compatibility; do not assume host eBPF sees every app syscall.

### 13.2. Create Dedicated Namespace and Synthetic ConfigMap

~~~bash
# Only on an authorized test cluster where namespace does not yet exist.
kubectl config current-context

kubectl create namespace ir-collection-lab-004

kubectl label namespace ir-collection-lab-004 \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl -n ir-collection-lab-004 create configmap ir-baseline-004 \
  --from-literal=baseline.txt=REFERENCE-DEMO-ONLY

kubectl get namespace ir-collection-lab-004 --show-labels
~~~

The ConfigMap holds synthetic data, zero tokens/passwords. The new namespace is exclusively for this lab; never alter policies on production or other teams' namespaces.

### 13.3. Hardened PodSpec: Non-Root, No Token, and Read-Only Root Filesystem

Save as **`pod-ir-collection-004.yaml`** in the learner's private directory:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: ir-pod-004
  namespace: ir-collection-lab-004
  labels:
    app: forensic-demo
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: python:3.12-alpine
      command:
        - python
        - -B
        - -m
        - http.server
        - "18080"
        - --bind
        - 127.0.0.1
        - --directory
        - /work
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          cpu: 250m
          memory: 192Mi
      volumeMounts:
        - name: work
          mountPath: /work
        - name: reference
          mountPath: /reference
          readOnly: true
  volumes:
    - name: work
      emptyDir:
        sizeLimit: 16Mi
    - name: reference
      configMap:
        name: ir-baseline-004
        defaultMode: 0444
~~~

**Significance:**

- Read-only rootfs; **`emptyDir /work`** provides scoped temporary writes; **`fsGroup`** assists volume permissions per kubelet/driver support.
- **`/reference`** is a read-only ConfigMap, not a Kubernetes Secret.
- Server listens solely on loopback **`127.0.0.1:18080` of the Pod network namespace**, creating no Service or Ingress.
- Automatic ServiceAccount token disabled; the app needs no API server access.
- **`python -B`** avoids writing bytecode caches to the read-only rootfs in this demo.
- If the Pod fails to run due to permissions/CSI/runtime policies, troubleshoot compatibility rather than enabling `privileged` or `hostPath`.

### 13.4. Validation Before and After Creating the Pod

~~~bash
kubectl apply --dry-run=server -f pod-ir-collection-004.yaml

kubectl apply -f pod-ir-collection-004.yaml

kubectl -n ir-collection-lab-004 wait \
  --for=condition=Ready pod/ir-pod-004 --timeout=120s

kubectl -n ir-collection-lab-004 get pod ir-pod-004 -o wide
~~~

**Expected:** Server dry-run succeeds and Pod becomes Ready on compatible platforms. **Server dry-run creates no processes or sockets**, checking only API/admission. Pod Ready proves basic container lifecycle/health, not forensic data capture.

### 13.5. Collect Metadata via API Before `exec`

~~~bash
kubectl -n ir-collection-lab-004 get pod ir-pod-004 \
  -o jsonpath='{.metadata.uid}{"\n"}{.metadata.resourceVersion}{"\n"}'

kubectl -n ir-collection-lab-004 get pod ir-pod-004 \
  -o jsonpath='{.spec.nodeName}{"\n"}{.spec.serviceAccountName}{"\n"}'

kubectl -n ir-collection-lab-004 get pod ir-pod-004 \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.containerID}{"\t"}{.imageID}{"\t"}{.restartCount}{"\n"}{end}'

kubectl -n ir-collection-lab-004 get events \
  --field-selector involvedObject.name=ir-pod-004 \
  --sort-by=.metadata.creationTimestamp
~~~

Record **Pod UID, node, container ID, and imageID** before spawning additional observation processes via `exec`, as those identifiers correlate logs/traces/events. If fields are blank because the Pod isn't Running yet, mark unknown and re-collect later—never fabricate data.

### 13.6. Lab-Only: Capture Process Information from `/proc`

~~~bash
# Lab only; exec spawns an extra observation process inside the Pod.
kubectl -n ir-collection-lab-004 exec ir-pod-004 -c app -- \
  sh -ec '
    echo "PID 1 executable:"
    cat /proc/1/comm
    echo "PID 1 status (safe selected metadata):"
    grep -E "^(Name|State|Pid|PPid|Uid|Gid):" /proc/1/status
  '
~~~

**Expected:** PID 1 is the Python server, with UID/GID matching configured values. Some runtimes differ in PID namespace/visibility and tools may be absent; record limitations rather than adding privileged tools.

Never read **`/proc/1/environ`**, **`/proc/*/mem`**, or secret-bearing command lines in real systems. Those commands risk data leaks and require dedicated IR procedures.

### 13.7. Lab-Only: Test Loopback Connection

~~~bash
kubectl -n ir-collection-lab-004 exec ir-pod-004 -c app -- \
  python -B -c '
from urllib.request import urlopen
with urlopen("http://127.0.0.1:18080/", timeout=3) as response:
    assert response.status == 200
print("PASS: test Pod loopback request 200")
'
~~~

**Expected:** 200, server logs one HTTP GET. This is **learner-generated test traffic**, not external egress.

Capture a socket snapshot if `/proc` is supported by the runtime:

~~~bash
kubectl -n ir-collection-lab-004 exec ir-pod-004 -c app -- \
  python -B -c '
from pathlib import Path
rows = Path("/proc/net/tcp").read_text().splitlines()[1:]
matches = [
    row for row in rows
    if len(row.split()) > 3
    and ":46A0" in row.split()[1]
    and row.split()[3] == "0A"
]
for row in matches:
    print(row)
assert matches, "Expected loopback TCP LISTEN not observed"
print("PASS: Pod netns listener")
'
~~~

**Expected:** LISTEN on port 18080. If the Pod runs on an alternate sandbox runtime where `/proc` behaves differently from native, mark **`RUNTIME_OBSERVABILITY_GAP`** and use approved runtime/CNI telemetry.

### 13.8. Lab-Only: File Change on `emptyDir` and Hash Comparison

~~~bash
kubectl -n ir-collection-lab-004 exec ir-pod-004 -c app -- \
  sh -ec '
    echo "Baseline ConfigMap SHA-256:"
    sha256sum /reference/baseline.txt

    printf "%s\n" "FAKE_RUNTIME_FILE_CHANGE" > /work/change-004.txt

    echo "Runtime volume file SHA-256:"
    sha256sum /work/change-004.txt

    echo "Runtime volume file metadata:"
    ls -l /work/change-004.txt
    echo "PASS: synthetic change in emptyDir"
  '
~~~

**Expected:** File **`/work/change-004.txt`**, synthetic file hash, and file metadata. The Pod rootfs remains read-only; the file resides in **`emptyDir`**, not the container's writable image layer. If **`emptyDir`** is unwritable due to permissions/runtime settings, inspect `fsGroup`/volume behavior; do not run as root or switch the Pod to privileged.

**There is no standard Kubernetes API equivalent to `docker diff` comparing all files inside a Pod.** Kubernetes metadata does not automatically list `emptyDir`/PVC contents/changes. Runtime or storage filesystem inventories/snapshots/audits are required per permissions and consistency.

### 13.9. Negative Tests: No Host/Socket Access or Unauthorized Configs

~~~bash
kubectl -n ir-collection-lab-004 exec ir-pod-004 -c app -- \
  sh -ec '
    test ! -e /var/run/docker.sock
    test ! -e /run/containerd/containerd.sock
    test ! -e /host/etc/kubernetes/kubelet.conf

    if touch /reference/unauthorized-004 2>/dev/null; then
      echo "FAIL: readonly ConfigMap unexpectedly writable"
      exit 1
    fi

    echo "PASS: no runtime sockets/host paths; reference volume readonly"
  '
~~~

**Expected:** PASS in the sample Pod. This is a negative test of **mount/permission grants**, not proof that no Pod in the cluster mounts a socket. If a path unexpectedly exists, **do not read that file**; stop and inspect PodSpec/CRI inventory.

### 13.10. Collect Logs and Events After Testing

~~~bash
kubectl -n ir-collection-lab-004 logs pod/ir-pod-004 \
  -c app --timestamps --tail=50

kubectl -n ir-collection-lab-004 get events \
  --field-selector involvedObject.name=ir-pod-004 \
  --sort-by=.metadata.creationTimestamp
~~~

**Expected:** HTTP server logs show one lab-generated loopback request. Process/connection snapshots occurred at distinct instants, so the timeline must explicitly record **`exec`**, request, and file write timestamps.

### 13.11. Authorized Namespace Cleanup

~~~bash
# Before deleting, confirm the namespace contains no one else's workloads.
kubectl -n ir-collection-lab-004 get pod,configmap

# Only when the namespace belongs solely to the lab and state retention is unneeded.
kubectl delete namespace ir-collection-lab-004
~~~

Deleting the namespace removes the Pod and **`emptyDir`**, meaning **ephemeral evidence is lost**. This is purely test cleanup after recording results. In real incidents, require a decision record and preservation/containment strategy prior to Pod deletion.

### 13.12. Kubernetes Acceptance Table

| Check | Expected | Conclusion scope |
| --- | --- | --- |
| PSA Restricted + PodSpec | Non-root, no token, no hostPath | Prevention controls valid for test Pod |
| Pod UID/node/containerID/imageID | Verified metadata present | Correlation identity |
| PID 1 status | Python UID/GID 10001 | Process snapshot at exec time |
| Loopback request | HTTP 200 and log entry | Intentionally generated test behavior |
| `/proc/net/tcp` | LISTEN 18080 if backend supports | Socket snapshot, not flow history |
| `/reference` baseline | Hash and read-only | ConfigMap projection serving synthetic baseline |
| `/work/change-004.txt` | Hash and file present | `emptyDir` has runtime change |
| Runtime sockets absent | Three sample paths absent | Does not prove absence of all other socket paths |
| Namespace cleanup | Lab resources deleted | Volatile state intentionally discarded |

## 14. Lab C — Hashing, Chain of Custody, and Tamper Testing on Synthetic Data

### 14.1. Build Offline Evidence Set

This lab needs neither Docker nor Kubernetes; only Bash and **`sha256sum`** on Linux/WSL. All data is synthetic to practice distinguishing **capture time**, source, event, artifact, and integrity.

~~~bash
set -eu

CASE_DIR="$(mktemp -d)"
TEST_DIR="$(mktemp -d)"
chmod 700 "$CASE_DIR" "$TEST_DIR"

cat > "$CASE_DIR/processes.txt" <<'TXT'
time_utc=2026-12-01T09:00:01Z source=synthetic pid=11 ppid=1 exe=python uid=10001
time_utc=2026-12-01T09:01:04Z source=synthetic pid=22 ppid=11 exe=worker uid=10001
TXT

cat > "$CASE_DIR/connections.txt" <<'TXT'
time_utc=2026-12-01T09:01:05Z source=synthetic netns=demo tcp=127.0.0.1:18080 state=LISTEN
TXT

cat > "$CASE_DIR/file-changes.txt" <<'TXT'
time_utc=2026-12-01T09:01:06Z source=synthetic action=A path=/tmp/fake-change-004.txt
TXT

cat > "$CASE_DIR/metadata.txt" <<'TXT'
case=IR-CONTAINER-004-SYNTHETIC
pod_uid=SIMULATED_POD_UID
container_id=SIMULATED_CONTAINER_ID
image_id=SIMULATED_IMAGE_ID
collector=student_lab
clock=UTC
TXT

(
  cd "$CASE_DIR"
  sha256sum processes.txt connections.txt file-changes.txt metadata.txt \
    > evidence.sha256
  sha256sum -c evidence.sha256
)
~~~

**Expected:** All four files verify **OK**. This set proves no real incident; it builds standard practice for preserving **captured copy** integrity and provenance.

### 14.2. Negative Test: Modify a Copy, Leave Original Evidence Untouched

~~~bash
cp "$CASE_DIR/processes.txt" "$TEST_DIR/"
cp "$CASE_DIR/connections.txt" "$TEST_DIR/"
cp "$CASE_DIR/file-changes.txt" "$TEST_DIR/"
cp "$CASE_DIR/metadata.txt" "$TEST_DIR/"
cp "$CASE_DIR/evidence.sha256" "$TEST_DIR/"

printf '%s\n' "SYNTHETIC_TAMPER" >> "$TEST_DIR/processes.txt"

(
  cd "$TEST_DIR"
  if sha256sum -c evidence.sha256 > /dev/null 2>&1; then
    echo "FAIL: modified evidence copy unexpectedly passed integrity check"
    exit 1
  else
    echo "PASS: modified copy rejected; original evidence untouched"
  fi
)

(
  cd "$CASE_DIR"
  sha256sum -c evidence.sha256
)
~~~

**Expected:** Modified copy **FAILS** integrity, original remains **OK**. Altering a single byte breaks the SHA-256 match against the old manifest. **Do not update the copy's manifest to force PASS**; in practice manifests live in write/retention-protected vaults.

### 14.3. Evidence and Analytical Derivatives

When analyzing real incidents:

- Store **raw evidence** under restricted permissions and retention without altering originals.
- Use a **working copy** for labeling, timeline assembly, and redacting sensitive data.
- Hash raw and derivative copies **separately**, recording input hashes and transformation tool/version.
- Any event triggered by a responder must be tagged **`investigator_action`**, never mixed with attack events.
- When outputs contain sensitive logs, protect the vault and access rights; never publish raw files into learning environments.

### 14.4. Cleanup

~~~bash
printf 'Original synthetic case directory: %s\n' "$CASE_DIR"
printf 'Modified-copy directory: %s\n' "$TEST_DIR"
~~~

After verifying paths and ownership, learners may delete **only these two temporary lab directories**. Never run recursive deletes on paths derived from unverified input or shared evidence stores.

## 15. Lab D — Building a Timeline from Synthetic Data and Recording Confidence

### 15.1. Example Data

~~~text
09:00:00Z  API audit: Pod UID P1 created from approved Deployment revision R1
09:00:01Z  CRI: container ID C1 starts; image ID I1; node N1
09:01:03Z  Process event: PID 22 spawned by PID 11 (collector observation)
09:01:04Z  Network event: connection attempt from process family to endpoint E
09:01:05Z  File event: /tmp/fake-change-004.txt created in writable layer
09:01:06Z  Container log: error/retry recorded by application
09:02:00Z  Security on-call collects metadata and starts containment
09:02:10Z  Pod restarted; container ID changes from C1 to C2
~~~

All data is a **fictional timeline** and proves no real incident.

### 15.2. Questions to Answer

1. **`P1`** is a Pod UID; if a new Pod shares the name yet has UID `P2`, is it the same instance?
2. Does **`C1 → C2`** affect viewing the process tree and writable layer?
3. Does a network connection attempt prove the endpoint received data?
4. Does a file-create event prove a malicious payload or data exfil?
5. Could PID 22 be a responder process or a legitimate script?
6. Might there be clock skew among API audit/CRI/agent and application?
7. Could events prior to **`09:02:00Z`** have vanished after the restart?
8. Containment was the right call, yet which evidence is no longer recoverable?
9. Which sources must be cross-checked to determine the actor who modified the Deployment/image?
10. If an event timestamp lacks a timezone, how should confidence be recorded?

### 15.3. Quality Timeline Template

| Event time UTC | Source | Identity | Observation | Confidence | Gap / next check |
| --- | --- | --- | --- | --- | --- |
| 09:00:00 | API audit | Pod P1, owner R1 | Pod created | High if audit reliable | Match change ticket |
| 09:00:01 | CRI | Container C1, node N1 | Container start | High | Verify image ref/digest |
| 09:01:03 | Runtime events | PID 22 parent PID 11 | New process | Medium–High per drop metrics | Compare expected process tree |
| 09:01:04 | CNI/EDR | Connection E | Attempt/flow observed | Medium per topology | Check destination and success |
| 09:01:05 | FIM/docker diff | Writable layer path | File added | Medium | Determine writer and hash |
| 09:02:00 | IR action | On-call | Containment started | High | Record actions and scope |
| 09:02:10 | Kubelet/CRI | C1 → C2 | Instance changed | High | Preserve prior logs if available |

**Confidence** describes trust based on source quality; never invent exact percentages without a methodology. Evidence collected post-incident could have been altered/lost prior to responder arrival.

## 16. When the Container Died, Pod Was Deleted, or Node Is Unavailable

### 16.1. Do Not Search for What No Longer Exists

Once a Pod is deleted, running **`kubectl exec`** or **`kubectl logs --previous`** against the old name typically cannot recover process/socket state of the lost container. If a controller created a replacement Pod with the same name, the new instance has a **different Pod UID**; events from the previous Pod must join by old UID and timestamp, not name alone.

Prioritize sources stored outside the workload lifecycle:

- **Central logging** of app/stdout and runtime/CRI/kubelet logs keyed by old container ID.
- **Kubernetes API audit** for create/update/delete, exec, admission, ServiceAccount, RoleBinding, and requesting actor.
- **CNI flow logs/EDR/Falco/Tetragon** already shipped off-node with Pod UID/container ID/timestamps.
- **Registry/GitOps/CI provenance** to verify which image and release ran.
- **PV/PVC backups and VolumeSnapshots** already created per policy, if any.
- **Docker image registry and saved container metadata snapshots**; a removed local container has no guaranteed writable layer left.
- **Cloud provider audit** for node/cluster IAM, storage, load balancers, and egress.
- **On-call tickets/chat/monitoring changes**, marked as testimony/context rather than raw system evidence.

**Never pretend to have full forensic coverage if agents were disabled or retention expired.** Precisely document missing sources, gap timeframes, and impact on conclusions.

### 16.2. Container Restart vs. Pod Recreation

| Situation | Likely retained | Likely lost |
| --- | --- | --- |
| Container process restarts inside same Pod | Pod UID, PodSpec, some `--previous` logs, `emptyDir` | Pre-restart PID/socket state, old instance writable layer |
| Pod deleted and controller spawns new Pod | Deployment/ReplicaSet/Job, central logs/audit | Old Pod UID absent from API, old `emptyDir`, live processes |
| Docker container stopped but not removed | Inspect, `docker diff`, logs per engine | Live socket/process state |
| Docker container removed (`rm`) | Registry image/baseline, central logs | Container inspect/diff/local logs and writable layer unless saved |
| Node replaced/reprovisioned | API resources, central logs, backed-up volumes | Local node journals, runtime caches, local forensic traces |
| PVC reattached to another Pod | PVC data per storage | Process/socket state; snapshot consistency not automatic |

Some container runtimes retain terminated artifacts briefly, yet temporary caches must never be relied upon as a retention policy. For **Jobs/CronJobs**, TTLs, garbage collection, and log pipelines must be designed **prior to incidents**.

### 16.3. Do Not Forget Init Containers, Sidecars, and Ephemeral Containers

- **`initContainers`** have their own statuses, imageIDs, logs, and exit reasons.
- **`sidecars`** may share Pod network/volumes while holding distinct processes/permissions; multi-container workloads require complete capture.
- **`ephemeralContainers`** may have been added for debugging; these represent **investigative events or admin activity**, not default app processes.
- **`kubectl exec`** into one specific container does not show processes of sibling containers unless the process namespace is shared.
- Systems support a **Pod sandbox** and dedicated CNI, so observed sockets/networks must map to Pod UID and actual network namespace.

## 17. Response Procedures Across Four Detection Types

### 17.1. Case A — Unknown Process in Application Container

**Signal:** Runtime detector reports **`execve`** of an out-of-baseline executable following an HTTP request. The process exited before the responder ran `kubectl`.

**Priority collection:**

1. Source event, UTC timestamp, agent version, dropped-event metrics, process lineage.
2. Pod UID/container ID/node, imageID/digest, ServiceAccount, and PodSpec security context.
3. Container stdout/central logs, permitted ingress request metadata, application traces.
4. CNI flow events from the same Pod and network identity within the suspect timeframe.
5. File integrity events, writable-layer change logs/snapshots if available.
6. API audit checking for overlapping `exec`/debug/rollout by responders or developers.

**Analysis:** Not seeing the process in a subsequent snapshot **does not** negate the earlier detection. Compare the process against app releases, support scripts, cron/jobs, and investigative actions. If unauthorized code execution is evidenced, contain, patch the entrypoint, and rotate secrets potentially read by the process.

### 17.2. Case B — Out-of-Policy Network Connection

**Signal:** CNI flow logs show a Pod initiating connections to an external endpoint off the allowlist.

**Priority collection:**

- Pod UID, namespace, node, container image digest/owner.
- Flow start/end, source/destination IP/port, protocol, bytes, verdict, and DNAT/SNAT metadata if available.
- DNS queries/resolutions in the window; do not conclude domain equals final endpoint from DNS alone.
- Service mesh/ingress/application logs to trace request path and app identity.
- Process/socket/FD events if supported by collectors.
- NetworkPolicy, egress gateway/cloud security groups, and runtime policies active when the event occurred.

**Assessment:** A DNS lookup **does not prove** a connection; a TCP connection **does not prove** secret exfiltration. Seek payload-independent evidence such as request/auth logs, byte counts, endpoint reputation, correlation with credential reads, and endpoint/server audits. If exfiltration is ongoing, containment must not wait for payload proof.

### 17.3. Case C — Unusual File Modification or Appearance

**Signal:** FIM or `docker diff` notes a new file under **`/tmp`** or a binary under application paths.

**Priority collection:**

1. Identify source as writable layer, bind/named volume, PVC, or projected volume.
2. Metadata: path, type, owner, mode, size, timestamps, inode, and file hash of preserved copy.
3. Baseline from matching verified image digest/manifest and image config.
4. Process/file access events tied to write/rename/delete actions.
5. Pod rollouts, app cache/migration/temp-file behavior, init containers, and volume mount changes.
6. Approved volume snapshot if persistent and warranted; never read customer data arbitrarily.

**Assessment:** It could be a benign temporary file rather than an attack. New out-of-baseline source code/scripts or executables carry higher IR priority, yet still require corroboration. `docker diff` is **insufficient** for PVCs/hostPaths.

### 17.4. Case D — Unplanned Pod Metadata Change

**Signal:** A Deployment suddenly adds `hostPath`, a broader ServiceAccount, or a different image tag.

**Priority collection:**

- API audit: **actor, verb, userAgent, resource, responseStatus, timestamp**.
- Deployment/ReplicaSet/Pod revisions, `ownerReferences`, Pod UIDs, and current `resourceVersion`.
- GitOps commits/changelogs, CI release identity, image digest/signature/provenance.
- Admission decisions/PSA violations, RBAC changes, and rolebindings.
- Container runtime mounts, HostConfig/CRI metadata to confirm effective configuration.
- Network/host activity following the spec modification time.

**Assessment:** A valid API PodSpec update can come from GitOps/controllers, manual hotfixes, or mutating webhooks; verify actor and change authorization. Conversely, API audit will not necessarily show runtime exploits occurring outside the Kubernetes API.

## 18. Runbook for Suspected Container or Node Compromise

### 18.1. Detection and Initial Decision

**Scenario:** A Pod exhibits an unattributed process, unusual egress, and a new file in its writable layer, while a mounted volume may contain application credentials.

1. Confirm conditions across multiple sources; record **incident ID, UTC timestamps, detection rule/owner**.
2. Identify **cluster/context, namespace, Pod UID, container ID, node** to avoid confusing with recreated workloads of the same name.
3. Check indicators of **active exfiltration, lateral movement, runtime socket/hostPath access** to decide immediate containment.
4. Where it does not delay containment, quickly capture metadata/API logs/flow events and process snapshots from existing collectors.
5. Log **who, what tool, command, and timestamp** for all response actions so responder-generated evidence is never misattributed.

### 18.2. Scoping by Risk Level

| Risk assessment | Actions typically considered | Impact on evidence |
| --- | --- | --- |
| App container suspected, no node indicators | Restrict egress, pause deploy/jobs, isolate workload per policy | May drop/alter live sockets |
| Secrets potentially read | Revoke/rotate per secret owner, narrow RBAC/IAM scope | Tokens may stay valid per issuer mechanics |
| Runtime socket/hostPath accessed | Assess Docker/CRI/node scope, protect node credentials, escalate IR | May require node isolation |
| Suspected node root compromise | Coordinate platform/SRE to cordon/drain/isolate or reprovision safely | Drain/restart destroys processes/volatiles; needs decision record |
| Confirmed legitimate file change only | Audit, continue monitoring, update baseline | Avoids containment-induced unnecessary outage |
| Collector lost coverage | Alert degraded coverage, add audit sources | Missing events never prove a clean host |

**Never automatically run** a Pod/node deletion playbook on every alert: contain per risk and availability, with owner/approval. Yet when active harm is underway, never delay blocking merely to finish checking off a process-snapshot checklist.

### 18.3. When Runtime Socket Access or Node Compromise Is Suspected

- Inspect **Docker/containerd/CRI socket exposure** in PodSpec, Dev Container configs, host mounts, and image/runtime identities.
- Audit available daemon/CRI logs, container creations/execs/mounts, and node/system logs.
- Scope co-located Pods on the same node, kubelet credentials, cloud IAM, and storage mounts.
- Never attach a Docker socket to a new Pod for investigation; use platform-approved node/daemon tooling.
- If the node shows signs of root compromise, **do not treat deleting one container as restoring node trust**.
- Consider reprovisioning the node from a verified image and rotating potentially exposed credentials per IR policy.

### 18.4. Post-Containment Recovery

1. Identify root cause: app vulnerability, dependency, image drift, RBAC/hostPath policy, credential leak, or runtime exploit.
2. Rebuild from protected source/approved image digest; verify signatures/provenance/SBOM and scan per release gate.
3. Patch app/container runtime/host kernel and narrow ServiceAccount/IAM/NetworkPolicy/volume mounts.
4. Reprovision nodes if the trust boundary is suspected breached.
5. Restore volumes from backups/snapshots checked for consistency and trustworthiness where needed.
6. Run positive/negative tests in staging to verify the fix and detection coverage.
7. Confirm logs/audit/flow/credential usage show no continuing anomalies.
8. Post-incident review: was evidence lost via restart? clock skew? missing tools? fail-open policies?

**Never declare "resolved" merely from Pod Ready or a newly rolled-out image.** Require proof that privileges were narrowed and source compromise was eradicated.

## 19. Edge Cases and Technical Limitations

### 19.1. Distroless or Scratch Images

Distroless images may **lack `sh`, `ps`, `ss`, `cat`, `tar`**. Never modify a suspect image to install tools and call that neutral observation. Prioritize:

- Docker/CRI metadata and process snapshots from host-approved collectors;
- Kubernetes API logs/Pod statuses and external runtime/flow telemetry;
- Pre-installed agents, application logs, and OpenTelemetry;
- Ephemeral debug containers only if IR-approved, documenting Pod modifications and permissions.

Never treat **`kubectl exec` returning `command not found`** as proof of absence of suspicious processes.

### 19.2. gVisor, VM Sandboxes, and Alternative Runtimes

In gVisor, Sentry mediates many Linux syscalls in user space; host syscall tracers may not see individual app actions like `runc`. Kata/VMs similarly split host kernel from guest kernel. Therefore:

- Verify RuntimeClass, node CRI handler, and actual sandbox backend.
- Measure coverage on the exact runtime rather than relying on a `runc` test.
- Use sandbox, application, CNI, and audit logging/tracing appropriately.
- Never use raw host PID/host `/proc` views to assert complete guest process graphs.
- Where visibility is lacking, record **`COLLECTION_GAP`**, assess impact, and update the threat model.

### 19.3. Rootless Docker and Docker Desktop

- Rootless daemons/sockets use different paths and permissions than rootful Docker; verify Docker context.
- Docker Desktop runs the engine inside a VM/backend, with file sharing bridging to macOS/Windows.
- Host PIDs and filesystem paths may reflect the VM rather than the developer's GUI OS.
- With remote Docker contexts, bind mount **`source=...`** refers to the daemon host, not automatically the laptop.
- Avoid collecting evidence from the wrong daemon/VM/context, and never read user home directories to "check" env vars.

### 19.4. Managed Kubernetes and Restricted Node Access

In managed Kubernetes, investigators may have only the Kubernetes API, cloud provider audit logs, and CNI observability. Lacking node root access is a valid operational boundary; avoid bypassing it via privileged DaemonSets or hostPath debug Pods. Escalate to provider/platform IR with evidence IDs and time windows rather than attempting unauthorized host filesystem access.

### 19.5. Storage Consistency and Forensic Snapshots

- **CSI VolumeSnapshot** does not guarantee application-consistency for databases by default.
- In-flight data/caches/transactions may be changing during a snapshot.
- Snapshots can hold PII/Secrets; encryption, retention, and RBAC must be enforced.
- Coordinate with storage/app owners if quiescing, freezing, or restore rehearsals are needed.
- A snapshot/backup hash proves integrity of the captured artifact, not absence of concurrent app writes.
- A PVC sharing the same name after restore may have a different UID/content; record identity/timestamps clearly.

## 20. Troubleshooting Evidence Collection

| Symptom | Possible cause | Safe handling |
| --- | --- | --- |
| Docker container name not found | Container removed or wrong Docker context | Verify context; check central logs/registry/audit |
| `docker top` empty | Container stopped or different PID namespace | Check state, collector history; do not claim zero processes |
| `docker diff` misses new files | File in bind/named volume or container recreated | Check Mounts, volume snapshots/FIM, container ID |
| Docker inspect image ID differs from registry digest | Different content hash/index/manifest object | Record both fields, verify exact subject |
| TCP session absent in `ss` | Connection ended before snapshot, wrong netns | CNI/flow/audit, record capture time and scope |
| `/proc/net/tcp` lacks expected port | Server not listening, different runtime/namespace, or process exited | Check logs, correct port/backend, never fabricate results |
| `ps`/`ss` commands missing | Distroless/scratch image | Use runtime/CRI/agent; do not ad-hoc install tools in production Pods |
| `kubectl logs --previous` fails | No previous container or log GC'd | Central logging and CRI/kubelet logs |
| `kubectl get events` sparse | Events TTL/retention/aggregation | API audit/central logs; never treat Events as full history |
| `ResourceVersion` changes between `get`s | API object updated or non-atomic reads | Timestamp each read, use audit history |
| File `mtime` differs from expected | Timezone, clock skew, copy/`atime`/overlayfs | Distinguish time fields, verify node clocks |
| SHA-256 verification FAIL | File altered post-hash, transfer error, or wrong manifest | Keep original, create incident record, never edit original file |
| Metadata lacks `containerID` | Pod Pending or lacking runtime status yet | Check phase/Events; mark unknown, do not guess |
| Debug/exec adds extra process in logs | Responder spawned process | Log investigator action in timeline |
| VolumeSnapshot exists yet app restore fails | Snapshot not app-consistent | Work with storage/app owner and recovery plan |
| Runtime agent sees no syscalls on gVisor | Syscalls mediated inside Sentry | Supplement with runtime-specific telemetry |
| Full inspect/logs expose credentials | App placed secrets into env/args/logs | Protect raw copy, redact derivative, trigger secret handling |
| Host/node access denied | RBAC/provider boundary | Escalate to platform IR, never bypass policy |

### 20.1. Collection Troubleshooting Sequence

1. Confirm **correct cluster/Docker context and permissions**.
2. Confirm **Pod UID/container ID** did not change mid-collection.
3. Choose appropriate read-only API/agent sources and record UTC/time window.
4. For missing data, classify why: **never occurred, not captured, retention expired, unauthorized, deleted, or wrong runtime**.
5. Check tool/agent versions, clock skew, and event drops.
6. Compare mount inventory against filesystem paths to understand `docker diff`/snapshot scope.
7. Retain raw originals and document redactions/derivations clearly.
8. Run intrusive tools only when IR-authorized; record responder-generated processes/connections.
9. Transfer evidence to a protected vault, verify hashes, and log custody.
10. Document **collection gaps** in the incident report rather than painting them PASS.

## 21. Field Collection Checklist

### Identification and Preservation

- [ ] Incident ID, owner, detection source, UTC timestamp, and priority clear.
- [ ] Docker context/Kubernetes context, namespace/Pod UID/container ID/node verified.
- [ ] Active exfiltration risk and containment decision recorded before delete/kill/restart.
- [ ] Volatile data captured rapidly when safe; rationale documented if containment destroyed data.
- [ ] No self-granted `privileged`/`hostPath`/host socket used for investigation.
- [ ] Responder actions and their process/volume/network impact logged.

### Processes

- [ ] Process snapshot or runtime exec history collected if available.
- [ ] PID/PPID, UID/GID, executable, image/container identity, and timestamps captured.
- [ ] Host/container/guest PIDs and potential PID reuse distinguished.
- [ ] Command lines potentially containing credentials/PII redacted.
- [ ] Never conclude a process never existed solely from its absence in `ps`.

### Connections

- [ ] Listen/established/UDP/Unix snapshots captured in the right netns.
- [ ] CNI/firewall/DNS/mesh flow logs collected for the time window.
- [ ] Source/destination, protocol, node/Pod UID, and NAT context recorded.
- [ ] DNS lookups, connection attempts, successes, and data transfers distinguished.
- [ ] Responder-generated test traffic never used as proof of attacker egress.

### Filesystem

- [ ] Image layers, container writable layer, bind/named volumes, PVCs, `emptyDir`, and projected volumes distinguished.
- [ ] `docker diff` collected only where meaningful for the runtime/container instance.
- [ ] File metadata/hashes and scoped/owner-approved volume snapshots gathered when permitted.
- [ ] `A`/`C`/`D` flags not treated as proof of malware, nor `atime` as absolute proof of read.
- [ ] Production secrets not hashed/read outside IR-approved workflows.
- [ ] Potential non-app-consistency of snapshots documented.

### Metadata and Audit

- [ ] Pod UID/`resourceVersion`/`ownerReferences`, node, SA, and `runtimeClass` captured.
- [ ] `containerID`/`imageID`/`restartCount`/`startedAt`/`lastState`, init containers/sidecars captured.
- [ ] Image ref reconciled with registry manifest digest, signature/provenance, and CI/GitOps.
- [ ] Kubernetes audit/Events/`logs --previous` collected if still available.
- [ ] Relevant registry, cloud, runtime, API, and CNI logs collected.
- [ ] Raw Env/Secret data never dumped into unprotected tickets.

### Integrity, Analysis, and Handoff

- [ ] Data records source/time/tool/version/collector and acquisition provenance.
- [ ] Every raw file has SHA-256; verified after transfer into protected IR vault.
- [ ] Redacted derivatives carry separate hashes and links to raw originals.
- [ ] Clock skew, event drops, missing sources, Pod recreation, and confidence recorded.
- [ ] Timeline distinguishes observation, hypothesis, responder action, and confirmed impact.
- [ ] Owner/case ID, custody log, access control, and retention policy in place.
- [ ] Never mark `STATUS=COMPLETE` on an uncollected evidence branch.

## 22. Scenario Exercise: Anomalous Pod and Volatile Data

**Scenario:** A payment Deployment runs Pod **`payment-api-7abc`** on node **`node-a`**. An eBPF alert records a **`python`** process spawned by the web worker and an out-of-policy outbound socket connection. Registry logs show an image tag updated recently; the app still shows the old tag in the Deployment. Within 10 minutes, the Pod restarts twice; an app log mentions creating a file under **`/tmp/export.csv`**. The Pod mounts a PVC for uploaded data and a projected ServiceAccount token. One responder proposes deleting the Pod immediately; another wants to copy all of **`/var/lib/kubelet`** from the node via a privileged debug Pod.

### 22.1. Tasks

1. Build an **assets/trust boundaries** table: container process, Pod, node, ServiceAccount, registry, PVC, and cloud IAM.
2. Select priority volatile evidence and explain why it can be lost on restart.
3. Identify all required identifiers: cluster, namespace, Pod UID, pre/post-restart container IDs, `imageID`, node.
4. Distinguish **image tag** from OCI digest and verify signature/provenance on the right subject.
5. Design how to collect process lineage from agents and live process state while running.
6. Design how to collect TCP/Unix/CNI flows, distinguishing attempts, LISTEN, ESTABLISHED, and egress success.
7. Explain why **`docker diff`** is insufficient to evaluate PVC changes.
8. Propose metadata/hash/snapshot handling for **`/tmp/export.csv`** if still present, and how to determine whether it sits in the writable layer or a volume.
9. Explain limitations of **`kubectl logs --previous`** and Events TTL across Pod restarts.
10. Construct a timeline combining runtime events, registry audit, GitOps, Kubernetes audit, and responder actions.
11. Propose a containment decision for ongoing exfil; record forensic trade-offs.
12. Critique the proposal to spawn a privileged Pod to read node filesystems without IR authorization.
13. Identify which credentials may need revocation and how to scope ServiceAccount/cloud IAM.
14. Write a chain-of-custody manifest for four evidence files and one redacted derivative.
15. Design positive/negative tests for Labs A–C to train on-call without using production secrets.
16. List collection gaps if the Pod was deleted, the node reprovisioned, or a distroless image lacks `ps`/`ss`.

### 22.2. Acceptance Rubric

| Criterion | Required evidence |
| --- | --- |
| Incident scope | Exact cluster, Pod UID, container ID, node, owner, and image digest |
| Volatile evidence | Process/socket snapshots with timestamps; restart loss documented |
| Network | Socket, DNS/CNI flow correlation, and NAT/netns context |
| Filesystem | Separates writable layer and volumes; clear hash/snapshot limits |
| Metadata | Safely selected Kubernetes/Docker fields, zero Secret dumps |
| Integrity | SHA-256, post-transfer verification, custody, and protected storage |
| Containment | Risk-based decision, timestamps/impact recorded, avoids self-inflicted evidence loss |
| Incident analysis | Timeline separates observation/inference/responder actions |
| Prevention | Connects IR back to PSA/RBAC/NetworkPolicy/image provenance |
| Validation | Positive/negative labs using synthetic data, `BLOCKED` noted when sources missing |

### 22.3. Self-Check Questions

1. Why can restarting/deleting a Pod destroy investigative information?
2. How do container name, Pod name, Pod UID, and container ID differ in role?
3. Does the Kubernetes API provide a command to directly read all processes inside a container?
4. Why is **`docker top`** usually less intrusive than **`docker exec ps`**?
5. Must a PID inside a container always equal the host PID?
6. Why should command lines be redacted before placing into tickets?
7. Does a LISTEN socket prove external connections occurred?
8. Why is a TCP connection snapshot not network history?
9. Why must network namespaces and CNI NAT be accounted for?
10. Which filesystem layer do `docker diff` `A`/`C`/`D` flags describe?
11. Must bind mount/PVC changes appear in `docker diff`?
12. What are the meanings and limitations of `mtime`, `ctime`, and `atime`?
13. Is Docker's Image ID always the signed manifest digest?
14. How does a Secret projected volume differ from a writable image layer?
15. Can **`kubectl logs --previous`** retrieve history across every restart?
16. Can Kubernetes Events replace full API auditing?
17. What can and cannot a SHA-256 hash of an evidence file prove?
18. Why must UTC/clock skew/collection time be documented?
19. How does an ephemeral debug container impact evidence?
20. If a node is suspected compromised, is deleting one Pod enough to restore node trust?
21. Why distinguish responder test traffic from attacker egress?
22. With gVisor, why doesn't host eBPF always see all app syscall logic?
23. When a managed system denies node root access, what should be done?
24. Why must reports explicitly note uncollected evidence instead of guessing?

## 23. Reference Documentation and Takeaways

**Official sources to verify against your exact running versions of Docker, Kubernetes, container runtime, and logging stack:**

- Docker CLI — `docker inspect`: https://docs.docker.com/reference/cli/docker/inspect/
- Docker CLI — `docker container top`: https://docs.docker.com/reference/cli/docker/container/top/
- Docker CLI — `docker container diff`: https://docs.docker.com/reference/cli/docker/container/diff/
- Docker CLI — `docker container logs`: https://docs.docker.com/reference/cli/docker/container/logs/
- Docker Engine — Storage drivers and volumes: https://docs.docker.com/engine/storage/
- Kubernetes — Debug running Pods: https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/
- Kubernetes — Ephemeral Containers: https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/
- Kubernetes — Logging Architecture: https://kubernetes.io/docs/concepts/cluster-administration/logging/
- Kubernetes — Cluster Audit: https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/
- Kubernetes — Pod lifecycle: https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/
- Kubernetes — Volumes: https://kubernetes.io/docs/concepts/storage/volumes/
- Kubernetes — VolumeSnapshots: https://kubernetes.io/docs/concepts/storage/volume-snapshots/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Falco — Runtime Security Rules: https://falco.org/docs/concepts/rules/
- Tetragon — eBPF observability: https://tetragon.io/docs/
- gVisor — Architecture: https://gvisor.dev/docs/

### Key Takeaways

- **Prioritize volatile evidence**, yet never delay containment when harm is ongoing; always record decisions and trade-offs.
- **Collect exact identities:** cluster/context, Pod UID, container ID, node, and image ID/digest; Pod name/tag alone are insufficient.
- **Process snapshots differ from process history**, and socket snapshots differ from network flow history; absent events do not guarantee absence of activity.
- **`docker diff` reflects only engine-reported changes in the container writable layer**, not a complete list of PVC/named/bind volume changes.
- **Metadata and logs can contain secrets**; use field-level collection/redaction, never dumping raw credentials into tickets.
- **`exec`/debug alters the object under investigation**; use in a controlled manner and log in the timeline.
- **Hashes + custody + protected storage** safeguard evidence copies post-collection, without proving the source system was uncompromised.
- **A single Pod can hold multiple containers and lifecycles**, requiring tracking across `containerIDs`/`restartCount`/`--previous` logs and time windows.
- **Strong conclusions state sources, confidence, and collection gaps**, tying processes/networks/filesystems/metadata to CI, registries, API audits, and runtime monitoring.
