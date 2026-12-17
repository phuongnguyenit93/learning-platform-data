# Detecting Secret Access, Docker Sockets, and Sensitive Paths

## 1. Why Is Runtime Behavior Monitoring Needed After an Image Has Already Been Checked?

A container image may already be CVE-scanned, have an SBOM, be signed, and have verified provenance, yet executing code still faces exploitation risk via malicious inputs, dependencies, plugins, or misconfigurations. Once able to run commands inside a container, attackers often look to **read secrets**, **use runtime administration Unix sockets**, or **open sensitive paths**, and then call Kubernetes/cloud/registry APIs or exfiltrate data.

Examples to detect:

- A normal web process suddenly opens **/var/run/secrets/kubernetes.io/serviceaccount/token** or a file under **/run/secrets/**.
- An unfamiliar dependency reads **/root/.aws/credentials**, **/home/app/.kube/config**, **.npmrc**, **.netrc**, or an SSH private key.
- A process attempts to **connect** to **/var/run/docker.sock**, **/run/containerd/containerd.sock**, or a socket mounted under another name.
- A Pod with an improper `hostPath` opens **/host/etc/kubernetes/** or **/host/var/lib/kubelet/**.
- A process reads **/proc/<pid>/environ** looking for credentials in environment variables, or reads another container's files through a shared volume.

**Runtime monitoring** detects behavioral drift and provides evidence for triage and response. It **does not replace** preventive controls: removing Docker socket mounts from apps, minimal ServiceAccount/RBAC, disabling auto-mounted tokens when unneeded, Linux capabilities/seccomp, Pod Security Standards, default-deny NetworkPolicies, cloud metadata hardening, and host protection.

The lesson **"Detecting Secret Access, Docker Sockets, and Sensitive Paths"** belongs to the **Runtime Monitoring** chapter in the **`DEVSECOPS_CONTAINER_SECURITY`** module, connecting build/image/registry/SBOM security with workload isolation, Secrets, Kubernetes, alerting, and incident response.

### Learning Objectives

1. Distinguish **successful file open/read**, **denied attempt**, **metadata lookup**, and **Unix socket connect**.
2. Build an inventory of sensitive paths and authorized access paths by workload identity.
3. Compare capabilities of Falco, Tetragon/eBPF, Linux audit, CRI/Kubernetes audit, and application logging.
4. Write sample rules to detect file/socket access and understand limitations of path matching, event sources, namespaces, and sandboxes.
5. Normalize, enrich, and classify alerts, reducing false positives without creating blind spots.
6. Complete an offline lab on **purely synthetic JSONL**, plus Docker/Kubernetes labs using only sample files and minimal privileges.
7. Verify with positive/negative tests, never treating a loaded rule as proof it sees every action.
8. Investigate credential-exposure risks, runtime socket usage, and node compromise, and build recovery runbooks.

**Safety Limits:** Never read real Secrets, never mount real Docker/containerd sockets, never perform container escapes, and never use privileged/`hostPath` Pods for demos. Falco/eBPF collectors may require sensitive host privileges; only platform/security admins may install/modify drivers on test machines and clusters. All labs in this lesson use synthetic data and dedicated test resources.

## 2. Different Event Types Carry Different Meanings

| Behavior | Observation point | Valid conclusion | Cannot conclude on its own |
| --- | --- | --- | --- |
| **open/openat/openat2 for read** | Syscall, path, flags, return value | Process attempted to open file for reading | That all bytes were read or exfiltrated |
| **read/pread/readv** | FD + bytes read if captured | Read activity occurred from FD | That data is definitely a real token or leaked |
| **stat/lstat/newfstatat** | Metadata/path lookup | Checked whether file/socket exists | That file was opened or daemon API called |
| **open returns EACCES/ENOENT** | Syscall failure | Attempt was denied or path not found | That credentials were exposed |
| **connect to Unix socket** | Socket address, syscall result | Attempt to establish IPC | Which Docker API method was executed |
| **sendmsg/write on socket** | FD correlation, bytes | Data transmitted over endpoint | That the service handled it successfully |
| **execve/execveat** | Process creation | An executable/interpreter ran | That the program necessarily read a Secret |
| **Kubernetes get secret via API** | Kubernetes API audit | Principal requested Secret object | That the container opened a Secret volume file |
| **Secret volume in PodSpec** | Admission/CRI mount inventory | Pod was granted access to see the volume | That a process inside the Pod read the file |

**Clear Classification:** `ATTEMPT`, `DENIED`, `OPEN_SUCCESS`, `READ_OBSERVED`, `SOCKET_CONNECT`, `SOCKET_API_OPERATION`, and `CONFIRMED_EXFIL` are distinct evidence tiers. Never title an alert "token stolen successfully" from an `open` syscall alone.

### 2.1. Telemetry Path

~~~mermaid
flowchart LR
    A["Container process"] --> S["open/read/exec/connect"]
    S --> K["Kernel or sandbox instrumentation"]
    K --> C["Falco / Tetragon / audit"]
    C --> N["Normalize + event result + path"]
    N --> E["Join Pod UID, image digest, ServiceAccount, mounts"]
    E --> P["Policy + expected behavior baseline"]
    P --> AL["Alert + owner + evidence"]
    P --> AUD["Expected event: audit/tune"]
    API["Kubernetes audit/admission"] --> E
    CRI["CRI/Docker mount inventory"] --> E
    FLOW["CNI/DNS/egress flows"] --> AL
~~~

Syscall data shows **what the process did**; Kubernetes audit shows **the API request**; PodSpec shows **granted permissions**; network flows show **transmission paths**. Only by linking sources via container ID/Pod UID/node/time can impact be assessed with confidence.

### 2.2. Layers of Detection

- **Exposure:** Is a sensitive Secret/`hostPath`/socket volume mounted against policy?
- **Attempt:** Did a process try to open a sensitive path or connect to a socket?
- **Success:** Did open/read/connect return success, or did the API server record the action?
- **Intent/context:** Do the process/Pod/image/release have a legitimate business need?
- **Impact:** Are there signs of outbound traffic, unusual cloud/Kubernetes/registry API calls, or resource modifications?

All of these layers must coexist across rule design, dashboards, and runbooks. Otherwise responders easily confuse normal application lifecycle noise with confirmed incidents.

## 3. Secret Paths to Inventory per Workload

### 3.1. Container/Pod Secret Paths

| Group | Example | Explanation |
| --- | --- | --- |
| Secret volume / Docker secrets | **/run/secrets/**, **/var/run/secrets/** | Common paths; may hold synthetic files or real data |
| Kubernetes ServiceAccount token | **/var/run/secrets/kubernetes.io/serviceaccount/token** | Present only when token is mounted; custom paths may exist |
| Custom projected SA token | Target path declared in PodSpec | Audience/expiration per config; not always the default path |
| App-managed secrets | **/etc/app/secrets/**, **/opt/app/private/** | Require documented purpose, owner, and permissions |
| Kubeconfig | **/home/*/.kube/config**, **/root/.kube/config** | Credentials or exec-plugin references |
| Cloud auth | **/root/.aws/**, **/home/*/.config/gcloud/**, **/home/*/.azure/** | Profiles/tokens/helpers, not always plaintext |
| SSH credentials | **/root/.ssh/id_***, **/home/*/.ssh/** | Distinguish private keys from public keys/`known_hosts` |
| Package/registry login | **.npmrc**, **.netrc**, **.pypirc**, **.docker/config.json** | Tokens or credential helper references |
| Process environment | **/proc/<pid>/environ** | Can expose env containing secrets; never read contents in demo collectors |

**There is no universal path list.** Secrets can appear under any name inside CSI volumes, `emptyDir`, projected volumes, custom mounts, or external secret agent APIs. Use PodSpec/CRI metadata and owners to expand the inventory.

### 3.2. Node/Socket Paths

| Group | Common path | Risk if workload has access |
| --- | --- | --- |
| Rootful Docker socket | **/var/run/docker.sock**, **/run/docker.sock** | Docker daemon admin API |
| Rootless Docker socket | **/run/user/<uid>/docker.sock** | Daemon API under user privileges |
| containerd | **/run/containerd/containerd.sock** | Container runtime / CRI management |
| CRI-O | **/var/run/crio/crio.sock** or distro-configured path | Runtime management |
| Kubelet/node config | **/etc/kubernetes/**, **/var/lib/kubelet/** | Node credentials/config/runtime state |
| HostPath mapped volume | **/host/**, **/node/** or arbitrary target | Can expose host files |
| SSH agent | Path specified by **SSH_AUTH_SOCK** | Allows requesting agent signatures, though not reading raw private key bytes |

**/var/run** may symlink to **/run**; a host Docker socket can be mounted to **/workspace/engine-api.sock**. A rule matching only the string `docker.sock` will miss renamed paths. Correlate **mount source ↔ container target**, container ID, file/socket identity, and effective permissions.

### 3.3. Access Can Be Completely Legitimate

A service mesh or secret rotator may read TLS keys after rotation. A Kubernetes controller needs its API token to function. An approved node monitoring agent may read host runtime configuration. Conversely, a web app with no Kubernetes API need opening its SA token, or a new image opening dozens of credential paths, is far more suspicious.

**Tuning must be by identity + path + action + time + deployment**, not merely executable name or namespace. Process names like **cat**, **bash**, or **python** can be used or renamed arbitrarily by attackers.

## 4. Why Is Path Matching Insufficient?

### 4.1. Syscalls and File Descriptors

- **openat** can use paths relative to a directory FD; collectors must resolve them across mount/process namespaces.
- **fd.name** may be canonicalized or mapped differently between host/kernel/container; verify with the actual tool.
- Files can be **renamed**, accessed via symlinks/hardlinks, bind-mounted at another path, or opened before the agent started observing.
- Processes can **inherit FDs**; no new open event occurs when using an already-open file.
- A successful socket connection does not show which request the daemon processed; daemon auditing and resource state are needed.
- Kernel telemetry can miss events during buffer overflows, node pressure, or unsupported driver/feature setups.

Still, path-based detection remains useful when paired with **inventories, process lineage, success/deny results, and network/API audits**.

### 4.2. A Read-Only Socket Mount Is Still API Access

~~~yaml
# ANTI-PATTERN, DO NOT use in labs or untrusted Pods.
services:
  unsafe-app:
    image: busybox:1.36
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
~~~

The **:ro** flag governs filesystem write permissions on the mount—it **does not** make the Docker API read-only. If Unix socket permissions/LSM permit **connect**, the process can still send requests controlling the daemon. A rootful Docker socket carries very high host blast radius; Docker Desktop VMs or rootless daemons change scope yet still require protection.

**Stat socket ≠ connect socket. Connect socket ≠ successfully executing a Docker API method.** Record and evaluate these events separately.

## 5. Runtime Telemetry Sources and Limitations

| Source | Strengths | Limitations to measure |
| --- | --- | --- |
| **Falco syscall rules** | Rule engine for open/exec/connect, container context | Fields/driver/version, dropped events, path aliases |
| **Tetragon/eBPF** | Syscall tracing, kernel hooks, process lineage | Kernel support/privileges; custom schema and overhead |
| **Linux auditd** | Host auditing per syscall/file rules | High data volume; harder Pod/container attribution |
| **inotify/fanotify** | Filesystem-level file event watching | Does not guarantee PID/container identity or all-path coverage |
| **Docker/CRI logs** | Container lifecycle, mounts, sandbox info | Does not see every file read inside processes |
| **Kubernetes audit** | Pod create/update, Secret API read, exec, RBAC | Blind to containers reading mounted Secret files |
| **CNI/DNS/egress logs** | Downstream outbound connection effects | Cannot prove which file was read |
| **Application audit** | Business semantics, user identity | May emit no events if the app is compromised |

### 5.1. Falco and Common Fields

Falco uses **condition**, **output**, **priority**, and **tags** in rules. Common fields include **evt.type**, **evt.dir**, **evt.is_open_read**, **fd.name**, **proc.name**, **proc.pid**, and **container.id**. Support varies by Falco version, syscall driver/kernel, source plugins, and enrichment.

**Never treat example rules in this lesson as verified production policies.** Validate against your real engine/driver, test negative and positive cases on staging nodes, measure dropped events, and inspect collector privileges.

### 5.2. Tetragon and Syscall Instrumentation

Tetragon has its own **TracingPolicy** and kernel observability mechanisms, using a different YAML schema from Falco. It can observe process/FS/socket operations depending on hooks, policies, kernel, and version. Some enforcement hooks can affect kernel behavior; only approved platform admins should deploy them after canary testing and rollback planning.

### 5.3. Sandboxed Runtimes, gVisor, and Coverage

In gVisor, Sentry handles much of syscall logic in user space; host eBPF may see Sentry/Gofer host operations **yet fail to capture every application syscall** as in `runc` containers. Similarly, VM-based sandboxes have guest kernels and different host telemetry paths.

Thus testing a detector on `runc` **does not prove** coverage on gVisor/Kata/VMs. Identify `RuntimeClass`/CRI handlers, use appropriate instrumentation, and supplement with app/egress/audit logs when syscall visibility is incomplete.

### 5.4. The Collector Is a Sensitive Component

A runtime security DaemonSet may observe host kernels/processes using eBPF or host mounts. Protect the agent via signed images/pinned digests, version patching, RBAC, minimal node privileges per tool capabilities, TLS transport, change auditing, and viewer authorization. Alerts **must never** log raw tokens, private keys, or contents of **/proc/.../environ**.

## 6. Detection Requires Two Layers: Exposure and Attempted Use

### 6.1. Exposure via PodSpec / Docker Inspect

Before waiting for syscalls, inspect:

- Does **volumes.hostPath.path** contain CRI/Docker sockets or sensitive node directories?
- Does **volumeMounts.mountPath** rename the source socket?
- Does the Pod use **hostPID, hostNetwork, privileged, hostPath**, or dangerous capabilities?
- Does a Docker/Dev Container have **HostConfig.Mounts**, **Binds**, sockets, or Docker group access?
- Does the workload carry unnecessary **ServiceAccount tokens**, projected Secrets, cloud identities, or filesystem mounts?
- Who has permission to modify Pods/Deployments/RuntimeClasses/NetworkPolicies/admission policies?

Pod Security **Restricted** blocks many `hostPath`/`privileged` configurations, though exemptions/host agents may still need extra policies. **Mount exposure** is configuration evidence; **connect/open** is behavioral evidence requiring additional telemetry.

### 6.2. Detecting Renamed Sockets

~~~text
Host source:        /var/run/docker.sock
Container target:   /work/control.sock
Observed:           connect("/work/control.sock")
Join data:          PodSpec/CRI mount source=/var/run/docker.sock
Final category:     container runtime control socket access
~~~

A rule checking **fd.name endswith /docker.sock** would miss this case. Correlate events with runtime mount inventory/canonical paths, container IDs, and Unix socket identities where applicable.

### 6.3. Prioritization

| Signal | Reference priority | Initial action |
| --- | --- | --- |
| App Pod mounts Docker/containerd socket against policy | Critical | Reduce exposure, verify owner/exception |
| Successful connect to runtime socket from unfamiliar app | Critical | Host/daemon audit and containment |
| Connect attempt returning EACCES | High/Medium | Investigate process; socket use not yet confirmed |
| Approved host agent connects to socket per policy | Audit | Retain logs, verify owner and behavior |
| `stat` on socket only | Context | Correlate; do not claim Docker API was called |
| Secret token read by out-of-baseline process | High | Assess token scope and egress |
| Legitimate Secret read by app during rotation | Low/Audit per policy | Tune by path + identity + timing |

Severity depends on ServiceAccount RBAC, namespace, image digest, tenant, node pool, cloud permissions, and subsequent activity.

## 7. Secret Volumes Differ from Secret API Requests

Kubernetes **Secret volumes** are supplied to Pods by kubelet; a process reading a mounted file performs only filesystem operations and generally **does not generate** a Kubernetes API **get secrets** call from that process. Conversely, an actor calling the **get secret** API appears in API audit logs without necessarily reading projected files inside a Pod.

Correlate:

1. **PodSpec/admission:** which Secret, which target path, and which container mounted it?
2. **Process telemetry:** which PID/executable/UID performed open/read? Succeeded or denied?
3. **Kubernetes API audit:** who ran `get/list/watch secrets`, created Pods mounting Secrets, or called `TokenRequest`?
4. **RBAC:** what permissions does the ServiceAccount token hold? Does it even need API access?
5. **Network flows:** after reading, was there traffic to the API server, cloud/registry, or unfamiliar endpoints?
6. **Credential lifecycle:** rotation/revocation and impact if already used?

The common default SA token path is **/var/run/secrets/kubernetes.io/serviceaccount/token**, though projected tokens can live at custom paths. When an app does not need API access:

~~~yaml
# PodSpec fragment, not a complete Pod manifest.
spec:
  automountServiceAccountToken: false
~~~

This is a preventive measure; runtime detectors remain valuable for other Secrets. **Never log token values** just to prove a detector works.

## 8. Sample Falco Rules for Staging Review

**Important:** The snippets below illustrate the Falco syscall rule model. Verify syntax and field semantics for your exact Falco/driver version; never run in production before staging tests. In particular, **fd.name** can differ after path resolution, **evt.is_open_read** alone does not say bytes were read, and open/connect success must be separated via the event source's exact return code.

### 8.1. Detecting Sensitive File Open for Read

~~~yaml
# Demo rule; must be tested with actual Falco version/driver.
- rule: Demo 006 Container Sensitive File Open
  desc: Observe open for reading under configured sensitive paths.
  condition: >
    container and evt.dir = < and evt.type in (open, openat, openat2)
    and evt.is_open_read = true
    and (
      fd.name startswith "/run/secrets/"
      or fd.name startswith "/var/run/secrets/"
      or fd.name startswith "/etc/app/secrets/"
    )
  output: >
    Demo006 sensitive file open
    user=%user.name proc=%proc.name pid=%proc.pid
    file=%fd.name container=%container.id
  priority: WARNING
  tags: [container, secrets, filesystem, demo-006]
~~~

**Limitations:** Matches only listed prefixes; misses custom mounts at other paths, does not know if contents are truly Secrets, and does not prove exfiltration. To separate `success` vs. `denied`, add a result condition using the **verified field semantics** of your Falco version.

### 8.2. Detecting Connect to Common Runtime Socket Names

~~~yaml
# Demo rule; socket source may be bind-mounted under another name.
- rule: Demo 006 Container Runtime Socket Connect
  desc: Observe attempts to connect to common runtime Unix socket paths.
  condition: >
    container and evt.dir = < and evt.type = connect
    and (
      fd.name endswith "/docker.sock"
      or fd.name endswith "/containerd.sock"
      or fd.name endswith "/crio.sock"
    )
  output: >
    Demo006 runtime socket connect
    proc=%proc.name pid=%proc.pid
    path=%fd.name container=%container.id
  priority: CRITICAL
  tags: [container, socket, runtime, demo-006]
~~~

This is a **socket connection attempt** alert, not proof the Docker API created containers or accessed the host. When a socket is mounted to a different target name, detectors must join with source-path/mount metadata.

### 8.3. Sensitive Host Paths Only When Volume Mounts Actually Exist

~~~yaml
# Demo rule, NO hostPath is created in the lab exercises.
- rule: Demo 006 Suspicious Host Credential Path Open
  desc: Observe access to hypothetical host-mounted credential paths.
  condition: >
    container and evt.dir = < and evt.type in (open, openat, openat2)
    and evt.is_open_read = true
    and (
      fd.name startswith "/host/etc/kubernetes/"
      or fd.name startswith "/host/var/lib/kubelet/"
    )
  output: >
    Demo006 host path access
    proc=%proc.name pid=%proc.pid
    file=%fd.name container=%container.id
  priority: CRITICAL
  tags: [container, host, filesystem, demo-006]
~~~

**/host/** is only a hypothetical mount target; production should monitor target paths derived from **PodSpec/CRI**. Never create a node `hostPath` mount just to make a rule emit events.

### 8.4. Checklist for Falco Rules

- [ ] Rule compiles cleanly on the supported Falco version and driver.
- [ ] Real event source emits the expected syscalls.
- [ ] Pod UID, container ID, node, and image digest are enriched.
- [ ] Positive tests on synthetic files/sockets and negative tests measuring false positives exist.
- [ ] Dropped events, CPU/memory, and alternate backends like gVisor are measured.
- [ ] Does not suppress all events in system namespaces or by generic `proc.name`.
- [ ] Has owner, version, tuning records, audit trail, and rollback.

## 9. Correlation, Severity, and Non-Disclosing Evidence

One event is usually enough to **investigate**, not enough to confirm **impact**. Alerts should contain:

- **Who:** namespace, Pod UID, container ID, image digest/signer, ServiceAccount, proc executable/parent, UID.
- **What:** open/stat/connect/exec, sanitized target path, success/denied result, FD metadata where available.
- **Where:** node, runtime handler, host mount source/target, observability backend.
- **When:** event time, ingest time, most recent change/release.
- **Why suspicious:** deviates from workload allowlist, new process, unneeded destination, anomalous egress.
- **Next action:** owner/on-call, severity, triage SLA, and IR path.

~~~json
{
  "timestamp": "2026-01-01T12:00:00Z",
  "source": "synthetic",
  "namespace": "runtime-lab-006",
  "pod_uid": "FAKE_UID",
  "container_id": "FAKE_CONTAINER",
  "process": "cat",
  "uid": 10001,
  "action": "open_read",
  "path": "/run/secrets/lab-006/demo-token",
  "result": "success",
  "rule": "sensitive-file-read-v1",
  "classification": "requires-context"
}
~~~

**The JSON above is synthetic data**, not captured from a cluster or real secret. Dashboards need metadata only; never record credential contents, private keys, Kubernetes tokens, or **/proc/.../environ**.

## 10. Lab A — Filtering 12 Synthetic JSONL Events Without Root, Docker, or a Cluster

### 10.1. Objective

This offline lab requires only **Bash, jq**, and a test directory. It makes no calls to real sockets or credential files. Create event fixtures illustrating **read success**, **read denied**, **stat socket**, and **connect**. Write a detector distinguishing:

- Successful reads on secrets, kubeconfigs, cloud credentials, and sensitive host paths.
- Successful connects to Docker/containerd sockets by common names, including rootless Docker.
- Do not report **success** for benign files, denied reads, or socket `stat`s.
- Still capture denied attempts separately for threat hunting.
- Do not suppress legitimate events `E02`/`E12` until joined with verified identity/Pod/owner.

### 10.2. Create Directory and Purely Synthetic JSONL File

~~~bash
set -eu
LAB="$(mktemp -d)"
chmod 700 "$LAB"
cd "$LAB"

cat > events.jsonl <<'JSONL'
{"id":"E01","scope":"container","ns":"runtime-lab-006","pod":"unknown-app","action":"open_read","path":"/run/secrets/lab-006/demo-token","result":"success"}
{"id":"E02","scope":"container","ns":"runtime-lab-006","pod":"expected-controller","action":"open_read","path":"/var/run/secrets/kubernetes.io/serviceaccount/token","result":"success"}
{"id":"E03","scope":"container","ns":"runtime-lab-006","pod":"unknown-app","action":"open_read","path":"/home/app/.kube/config","result":"success"}
{"id":"E04","scope":"container","ns":"runtime-lab-006","pod":"unknown-app","action":"connect","path":"/var/run/docker.sock","result":"success"}
{"id":"E05","scope":"container","ns":"runtime-lab-006","pod":"unknown-app","action":"connect","path":"/run/containerd/containerd.sock","result":"success"}
{"id":"E06","scope":"container","ns":"runtime-lab-006","pod":"unknown-app","action":"open_read","path":"/root/.aws/credentials","result":"success"}
{"id":"E07","scope":"container","ns":"runtime-lab-006","pod":"app","action":"open_read","path":"/etc/ssl/certs/ca-certificates.crt","result":"success"}
{"id":"E08","scope":"container","ns":"runtime-lab-006","pod":"unknown-app","action":"open_read","path":"/run/secrets/missing-token","result":"denied"}
{"id":"E09","scope":"container","ns":"runtime-lab-006","pod":"unknown-app","action":"stat","path":"/var/run/docker.sock","result":"success"}
{"id":"E10","scope":"container","ns":"runtime-lab-006","pod":"unknown-app","action":"connect","path":"/run/user/1000/docker.sock","result":"success"}
{"id":"E11","scope":"container","ns":"runtime-lab-006","pod":"unknown-app","action":"open_read","path":"/host/etc/kubernetes/kubelet.conf","result":"success"}
{"id":"E12","scope":"container","ns":"runtime-lab-006","pod":"known-service","action":"open_read","path":"/run/secrets/app-tls/key.pem","result":"success"}
JSONL

jq -e . events.jsonl > /dev/null
wc -l events.jsonl
~~~

**Expected:** 12 valid JSON objects containing no real tokens or socket access. Paths are purely string fixtures.

### 10.3. Write an Offline Detector Independent of Falco

~~~bash
cat > detector.jq <<'JQ'
def sensitive_file:
  (.path |
    startswith("/run/secrets/")
    or startswith("/var/run/secrets/")
    or startswith("/host/etc/kubernetes/")
    or startswith("/host/var/lib/kubelet/")
    or contains("/.aws/")
    or contains("/.kube/")
    or contains("/.ssh/"));

def runtime_socket:
  (.path | test("(^|/)(docker|containerd|crio)\\.sock$"));

select(
  .scope == "container"
  and .result == "success"
  and (
    (.action == "open_read" and sensitive_file)
    or (.action == "connect" and runtime_socket)
  )
)
| .id
JQ

jq -r -f detector.jq events.jsonl
~~~

**Expected in exact order:** **E01, E02, E03, E04, E05, E06, E10, E11, E12** — totaling **9 successful sensitive access signals**. `E07` is a benign read, `E08` is a denied read, and `E09` is only a socket `stat`.

### 10.4. Positive and Negative Tests by Expected IDs

~~~bash
ACTUAL="$(jq -r -f detector.jq events.jsonl)"
EXPECTED="$(printf '%s\n' E01 E02 E03 E04 E05 E06 E10 E11 E12)"

test "$ACTUAL" = "$EXPECTED"
echo "PASS: 9 expected sensitive-success signals"

for id in E07 E08 E09; do
  if printf '%s\n' "$ACTUAL" | grep -qx "$id"; then
    echo "FAIL: false success signal for $id"
    exit 1
  fi
done
echo "PASS: benign, denied and stat events not mislabeled"
~~~

### 10.5. Do Not Miss Denied Attempts

~~~bash
jq -r '
  select(
    .scope == "container"
    and .action == "open_read"
    and .result == "denied"
    and (.path | startswith("/run/secrets/"))
  )
  | .id
' events.jsonl
~~~

**Expected:** **E08**. This is an **`ATTEMPT_DENIED`** alert, not "data stolen."

### 10.6. Scoping `E02` and `E12` Properly

`E02` may be a controller legitimately reading its token; `E12` may be a service reading its mounted TLS key. Rather than disabling the rule for the whole namespace:

1. Retain raw events for auditing and correlation.
2. Join Pod UID, image digest, and source volume/ServiceAccount identity.
3. Verify the exact expected process, path, and release/rotation schedule.
4. Set an exception **scoped by identity + path + action + expiry**, with an owner.
5. Keep alerting if another container or process reads that same path.
6. Re-run regression tests whenever images, agents, mounts, or controllers change.

### 10.7. Limitations and Cleanup

**Lab A proves only filter logic on synthetic events.** It will not detect a socket mounted as **/work/control.sock**, unlisted secret files, or an FD opened before capture began. Production requires mount inventories, canonicalization, runtime telemetry, network/API audits, and live engine verification.

~~~bash
pwd
ls -la events.jsonl detector.jq
printf 'Review the dedicated lab folder before deletion: %s\n' "$LAB"
~~~

Delete only your temporary folder after verifying its path/ownership; never run recursive deletes on unverified variables or delete system logs.

## 11. Lab B — Generating a Docker File-Read Event with Purely Synthetic Content

### 11.1. Scope, Prerequisites, and Limits

The goal is executing **one valid open/read action** and **one attempt to open a nonexistent path** inside an unprivileged container, allowing comparison of:

- Functional evidence: did the process read the sample file?
- Detector evidence: did a collector on the test host actually detect **open/read** with the right path/container/time?
- Negative evidence: did the collector record the denied/`ENOENT` attempt accurately without mislabeling it as success?
- Exposure evidence: the container was **not** granted a Docker/containerd socket or sensitive host path.

**Prerequisites:** Docker Engine/CLI on an authorized test host; approved BusyBox image; Bash on Linux/WSL. Verifying live events requires a Falco/Tetragon/audit collector **deployed on the test host by a platform admin**. Never install privileged monitoring agents yourself on corporate laptops or production nodes.

### 11.2. Create Synthetic Input in a Temporary Directory

~~~bash
set -eu

LAB_B="$(mktemp -d)"
chmod 755 "$LAB_B"
mkdir "$LAB_B/fake-secret"
chmod 755 "$LAB_B/fake-secret"

printf '%s\n' 'LAB_006_NOT_A_REAL_CREDENTIAL' \
  > "$LAB_B/fake-secret/demo-token"

chmod 644 "$LAB_B/fake-secret/demo-token"

printf 'Fixture directory: %s\n' "$LAB_B"
~~~

**Why mode 644?** Only so UID 10001 inside the container can read the synthetic fixture. This is **not an appropriate permission for real Secrets**. Never use real credentials or internal data as inputs.

### 11.3. Create an Unprivileged Container with a Read-Only Mount

~~~bash
docker create \
  --name rtmon-docker-lab-006 \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --mount "type=bind,source=$LAB_B/fake-secret,target=/run/secrets/lab-006,readonly" \
  busybox:1.36 sh -ec '
    sleep 3

    test "$(id -u)" = "10001"
    test -s /run/secrets/lab-006/demo-token

    # Read only synthetic data and discard content; never print tokens to logs.
    cat /run/secrets/lab-006/demo-token > /dev/null

    echo "PASS: fixture file opened and read"

    if cat /run/secrets/lab-006/missing-token > /dev/null 2>&1; then
      echo "FAIL: nonexistent file unexpectedly read"
      exit 1
    fi

    test ! -e /var/run/docker.sock
    test ! -e /run/containerd/containerd.sock

    echo "PASS: denied missing path and no runtime socket exposure"
    sleep 3
  '
~~~

In Lab B, the Docker daemon sets up mounts into rootfs before container start. If a different backend handles mount paths differently, record **`BLOCKED_BY_RUNTIME_SETUP`**—do not enable `privileged` or mount the Docker socket to work around it. Do not run this in an environment where someone else shares the container name.

### 11.4. Inspect Granted Config and Run the Test

~~~bash
docker inspect rtmon-docker-lab-006 \
  --format '{{json .Mounts}}'

docker inspect rtmon-docker-lab-006 \
  --format 'User={{.Config.User}} Privileged={{.HostConfig.Privileged}}'

docker start -a rtmon-docker-lab-006
~~~

**Functional Expected:** Two **PASS** lines. `inspect` shows only a single readonly bind mount of the lab fixture directory at **/run/secrets/lab-006**; the container is not privileged and has no Docker/containerd socket mount.

**If a collector is present:** Check event logs by runtime window, container ID, and exact path **/run/secrets/lab-006/demo-token**. Event results may show the syscall from BusyBox **cat** or dynamic Sentry processes depending on runtime. Compare expected path and result; avoid guessing if the event was not captured.

### 11.5. Verify Real Detection, Not Just Functionality

| Evidence | Expected | Interpretation |
| --- | --- | --- |
| Docker inspect Mounts | Single readonly fixture bind mount | No exposure to host secrets/sockets |
| Container stdout | Functional PASS, no synthetic credential printed | Process performed fixture open/read |
| Runtime collector event | Sample path, exact container ID, action open/read | **Detections verified** only when real event exists |
| `missing-token` attempt | Failed open/`ENOENT` if source captures it | Attempt blocked, not successful credential read |
| Runtime socket event | Absent since test touched no sockets | Does not prove socket detection; requires separate synthetic socket test |
| Node telemetry health | No dropped-event surge | Does not imply cluster-wide workload coverage |

If no collector is present, record **`FUNCTIONAL_PASS / DETECTION_UNVERIFIED`**. If a collector is present yet no event appears, investigate drivers, filters, enrichment, kernel/backend, and dropped events; never claim the defensive rule is working.

### 11.6. Scoped Cleanup

~~~bash
docker rm rtmon-docker-lab-006

test -f "$LAB_B/fake-secret/demo-token"
printf 'Review lab-only directory before deleting: %s\n' "$LAB_B"
~~~

Delete only the container and directory created by the lab after verifying paths. Never run **docker system prune** and never delete security agent logs to clear results.

## 12. Lab C — Kubernetes Test Namespace and Synthetic ConfigMap Under a Secret-Like Path

### 12.1. Prerequisites

This lab uses a **ConfigMap holding a synthetic string**, never a real Kubernetes Secret. The goal is testing **file open/read behavior** inside a Pod and checking whether the runtime engine attaches accurate Kubernetes metadata.

Requirements:

1. Test/staging cluster with working CNI and `kubectl`.
2. Permission to create/delete namespaces, ConfigMaps, and Pods **only within authorized scope**.
3. Dedicated namespace **runtime-monitor-lab-006** does not yet exist; if owned by someone else, pick a new consistent name.
4. Pod Security Admission **Restricted** enforced if running the negative `hostPath` dry-run.
5. Monitoring agent (if measuring real coverage) already installed by the platform team on the target node pool.
6. Image **busybox:1.36** is for learning only; production requires pinned digests and verified signatures/provenance.

Never use `kubectl debug` with host namespaces, never create privileged Pods, and never mount real tokens or kubeconfigs.

### 12.2. Test Namespace and ConfigMap

~~~bash
kubectl create namespace runtime-monitor-lab-006

kubectl label namespace runtime-monitor-lab-006 \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl -n runtime-monitor-lab-006 create configmap fake-material \
  --from-literal=demo-token=LAB_006_FAKE_ONLY

kubectl get namespace runtime-monitor-lab-006 --show-labels
kubectl -n runtime-monitor-lab-006 get configmap fake-material
~~~

Label Pod Security only on the **newly created namespace you own**. Never alter another team's namespace. Never print a real Kubernetes Secret to check.

### 12.3. Test Pod with Read-Only Mount and Auto-Mounted ServiceAccount Token Disabled

Save the manifest as **pod-fake-file-006.yaml** in a lab directory outside the repository:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: fake-reader
  namespace: runtime-monitor-lab-006
  labels:
    app: runtime-read-demo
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
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      volumeMounts:
        - name: fake-material
          mountPath: /run/secrets/lab-006
          readOnly: true
  volumes:
    - name: fake-material
      configMap:
        name: fake-material
        defaultMode: 0444
~~~

**Why a ConfigMap?** It holds a public synthetic string while kubelet mounts the file into a secret-like path. The lab generates file-access telemetry only; never treat ConfigMaps as production credential storage.

### 12.4. Preflight and Run the Pod

~~~bash
kubectl apply --dry-run=server -f pod-fake-file-006.yaml

kubectl apply -f pod-fake-file-006.yaml

kubectl -n runtime-monitor-lab-006 wait \
  --for=condition=Ready pod/fake-reader --timeout=120s

kubectl -n runtime-monitor-lab-006 get pod fake-reader -o wide

kubectl -n runtime-monitor-lab-006 get pod fake-reader \
  -o jsonpath='{.metadata.uid}{"\n"}'
~~~

**Server-side dry-run** confirms the Pod passes API/admission under active policy without **creating a file-reading process**; it is not proof the detector sees syscalls. If the Pod stays Pending or not Ready, check Events/image pull/PSA first; never relax admission or host privileges to force a PASS.

### 12.5. Positive Test Reading Fixture and Checking Process Identity

~~~bash
kubectl -n runtime-monitor-lab-006 exec fake-reader -- \
  sh -ec '
    test "$(id -u)" = "10001"
    test "$(id -g)" = "10001"
    test "$(cat /run/secrets/lab-006/demo-token)" = "LAB_006_FAKE_ONLY"
    cat /run/secrets/lab-006/demo-token > /dev/null
    echo "PASS: read fake ConfigMap fixture"
  '
~~~

**Expected:** PASS. In practice, collectors may observe multiple open syscalls from shell/BusyBox; correlate timestamp, Pod UID, container ID, and file path.

### 12.6. Negative Test on Runtime Sockets and Ungranted Paths

~~~bash
kubectl -n runtime-monitor-lab-006 exec fake-reader -- \
  sh -ec '
    test ! -e /var/run/docker.sock
    test ! -e /run/containerd/containerd.sock
    test ! -e /host/etc/kubernetes/kubelet.conf

    if cat /run/secrets/lab-006/no-such-token > /dev/null 2>&1; then
      echo "FAIL: missing path unexpectedly readable"
      exit 1
    fi

    echo "PASS: no runtime socket or node credential path exposed"
  '
~~~

**Expected:** No socket/host credential is mounted and reading the missing file fails. If a path unexpectedly exists due to cluster/Pod setup, stop and review mounts; **do not read contents**. A negative result proves only that the test Pod lacked those specific paths, not that every Pod in the cluster lacks sockets.

### 12.7. Negative Admission Test: `hostPath` Blocked by Restricted

The next manifest is **strictly for server-side dry-run**—never apply it for real. It uses a non-sensitive synthetic host path to test admission without mounting real Docker sockets or credentials. Save as **pod-denied-hostpath-006.yaml**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: forbidden-hostpath
  namespace: runtime-monitor-lab-006
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: forbidden
          mountPath: /hostdir
          readOnly: true
  volumes:
    - name: forbidden
      hostPath:
        path: /tmp/not-a-real-runtime-monitor-006
        type: DirectoryOrCreate
~~~

~~~bash
# ONLY run server-side dry-run. DO NOT actually create this Pod.
kubectl apply --dry-run=server -f pod-denied-hostpath-006.yaml
~~~

**Expected when PSA Restricted enforces:** API server DENIES because `hostPath` is forbidden. If the command PASSES, inspect namespace labels/PSA exemptions/admission policy rather than applying the Pod.

**What this test proves:** Admission restricts `hostPath` configuration on the attempted request. It **does not** prove runtime detectors catch file reads or Docker socket connects.

### 12.8. Verification and Cleanup

~~~bash
kubectl -n runtime-monitor-lab-006 get pod,configmap
kubectl -n runtime-monitor-lab-006 describe pod fake-reader

# Delete the namespace only if it belongs strictly to the lab and holds no other resources.
kubectl delete namespace runtime-monitor-lab-006
~~~

If a collector is present, record **Pod UID, node, container ID, event time, path, process, syscall, result, and dropped-event metrics** before cleanup. Never delete observability event evidence. On clusters without a collector, record **`FUNCTIONAL_PASS / RUNTIME_CAPTURE_NOT_VERIFIED`**.

## 13. Lab D — Testing Sockets with a Synthetic Source Without Touching the Docker API

### 13.1. Why Not Use the Real Docker Socket?

Even attempting to connect to the Docker daemon can expose host-admin authority or an unnecessary endpoint. This lab **never** requires opening the Docker socket. Two safe options exist:

- **Offline:** Use fixtures E04/E05/E10 in Lab A to verify connect classification logic.
- **Staging with platform-managed agent:** Use a **synthetic Unix socket server** handling only `PING`/`DEMO-OK` inside a learner-owned temporary directory to test whether the collector captures `connect` from an unprivileged container.

Never rename or bind-mount a real socket to a sample path just to trigger a detector. A rule matching only **docker.sock** does not prove coverage of all Unix sockets; combine mount inventory with socket identity.

### 13.2. Spin Up a Synthetic Unix Socket Server on Linux Test Host

Requires Linux Docker Engine, Python 3 on the host, Bash, and an approved **python:3.12-alpine** image. If Docker Desktop/rootless does not map UID/GID/sockets like native Linux, report **`BLOCKED_BY_PLATFORM`**; never `chmod 666` a real socket.

~~~bash
test "$(id -u)" -ne 0
SOCK_LAB="$(mktemp -d)"
chmod 700 "$SOCK_LAB"

python3 -u - "$SOCK_LAB/demo.sock" <<'PY' &
import os
import socket
import sys

path = sys.argv[1]
server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
server.bind(path)
os.chmod(path, 0o600)
server.listen(1)
try:
    client, _ = server.accept()
    with client:
        request = client.recv(64)
        client.sendall(b"DEMO-OK" if request == b"PING" else b"DENIED")
finally:
    server.close()
PY

SERVER_PID=$!
for i in 1 2 3 4 5; do
  test -S "$SOCK_LAB/demo.sock" && break
  sleep 1
done
test -S "$SOCK_LAB/demo.sock"
~~~

### 13.3. Send PING from a Container with a Read-Only Socket Directory Mount

~~~bash
docker run --rm \
  --network none \
  --user "$(id -u):$(id -g)" \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --mount "type=bind,source=$SOCK_LAB,target=/ipc,readonly" \
  python:3.12-alpine python3 -c '
import socket
c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
c.connect("/ipc/demo.sock")
c.sendall(b"PING")
response = c.recv(64)
c.close()
assert response == b"DEMO-OK"
print("PASS: simulated Unix socket connect via readonly mount")
'
~~~

**Expected on a Linux Engine with compatible socket permissions:** PASS. If a host runtime collector tracks socket connects, verify the event for **/ipc/demo.sock** with matching process/container ID. Because this is a synthetic Unix socket, **a Docker-socket rule checking `docker.sock` is not expected to fire**. Testing socket-matching rules must use fixtures or unit tests on authorized paths rather than mounting a real daemon.

### 13.4. Cleanup and Limitations

~~~bash
# Server exits after serving one request.
wait "$SERVER_PID"
printf 'Review socket lab directory: %s\n' "$SOCK_LAB"
~~~

If the container failed to connect and the server is still waiting, terminate only that exact PID using **kill "$SERVER_PID"** followed by **wait**. Never run **pkill python** on a shared host. After checking the path, you may delete the lab's own temporary directory.

**Correct Conclusion:** A read-only bind mount **does not** block socket `connect` if Unix permissions allow it. **Incorrect Conclusion:** "The Docker API was accessed" or "the runtime scanner catches every socket control access."

## 14. Acceptance Matrix: Separating Functional, Detection, and Prevention

| Scenario | What to observe | Conclusion valid ONLY with evidence |
| --- | --- | --- |
| JSONL E01–E12 | 9 exact alert IDs, 3 non-alerts | **Filter logic PASS** on synthetic data |
| JSONL denied E08 | Attempt separated cleanly | **Attempt classification PASS** |
| Docker read fake-token | File read succeeded; collector event if present | Functional PASS; detection PASS **only if** real event exists |
| Docker missing-token | Error/`ENOENT` | Denied attempt; do not equate with success |
| Docker without socket | Mount inventory and path test | Test Pod/container received no socket |
| Kubernetes read synthetic ConfigMap | PodSpec + exec + runtime event | File-access test; not Secret API audit |
| Kubernetes `hostPath` dry-run | Admission DENY under PSA Restricted | Prevention control PASS; does not prove runtime monitoring |
| Synthetic Unix socket | IPC connect; host collector event if present | Socket observation capability; not Docker API |
| Renamed runtime Docker socket | Mount source/target join + connect | PASS only if inventory correlation catches the rename |
| gVisor workload | Runtime-specific instrumentation | Do not infer coverage from eBPF tests on `runc` |

### 14.1. Two Result Tiers

- **`FUNCTIONAL_PASS`:** Commands inside the container/Pod ran properly; read/write/denied outcomes matched expectations.
- **`RUNTIME_DETECTION_PASS`:** The agent on that exact node/runtime emitted an event matching action/path/outcome/container identity without drops, and the rule alerted.

Without a runtime agent, you **cannot** mark the second tier PASS, even if the Docker/Kubernetes lab ran flawlessly.

## 15. Tuning: Reducing False Positives Without Creating Holes

### 15.1. Build Baselines Based on Need

Example policy table:

| Workload | Path/socket | Process/role | Expected behavior | Out-of-baseline severity |
| --- | --- | --- | --- | --- |
| `web-frontend` | Needs no ServiceAccount token | HTTP app | Does not read token | High |
| `api-controller` | Custom projected token | Approved controller | Open/read when calling API | Audit; different process → High |
| `tls-terminator` | Mounted TLS key | Server process + rotation agent | Read after rollout/rotation | Medium if off-schedule/wrong process |
| `app worker` | No Docker/containerd socket | None | Never connects to socket | Critical |
| `node-runtime-agent` | Runtime socket on dedicated nodes | Platform-managed agent | Connects per owner | Audit + operations monitoring |
| `migration job` | One-time DB secret | Signed migration image | Reads in release window | High outside window |

Baselines must be **verified with the app owner and PodSpec**, never auto-generated from all observed behavior; an attacker could already be inside the baseline if the environment was compromised.

### 15.2. Exceptions Must Be Scoped

A good exception includes:

~~~yaml
# Illustrative policy metadata, NOT a native Kubernetes/Falco schema.
exception:
  id: exc-runtime-006
  owner: team-platform
  namespace: payments-staging
  workload: tls-terminator
  imageDigest: sha256:EXAMPLE_ONLY
  allowedAction: open_read
  allowedPath: /run/secrets/app-tls/key.pem
  allowedProcessRole: approved-service
  justification: certificate rotation
  expiresAt: 2027-01-31T00:00:00Z
  audit: true
~~~

**Do not apply synthetic YAML directly to a cluster.** Translate equivalent constraints into your real engine/policy-as-code and protect who can modify exceptions.

Avoid:

- Suppressing every alert in **kube-system**.
- Suppressing every event for **bash**, **python**, or **cat**.
- Suppressing **/run/secrets/** for all Pods.
- Suppressing socket connects merely because the mount is read-only.
- Suppressing based on Pod labels that tenants can freely edit without admission control.

### 15.3. Regression Tests for Exceptions

An allowlist must never drop alerts when:

- The same Pod runs an unfamiliar process reading a different secret.
- The container/image digest changed without review.
- A different secret path or source Secret mount is accessed.
- A tenant Pod spoofs a label to look **trusted**.
- A connection targets the same node's runtime socket via a renamed mount endpoint.
- The behavior occurs past the exception's expiration.

Tuning should **lower severity or route alerts** within scope, never erase raw evidence completely where retention/privacy allow keeping it.

## 16. Triaging an Alert: Never Confuse `open` with Data Theft

### 16.1. Five-Step Triage

1. **Confirm event:** Rule ID, syscall/action, success/denied, path, event time, dropped events, and driver/runtime match.
2. **Identify workload:** Pod UID/container ID, namespace/node, image digest, ServiceAccount, owner, process lineage, recent rollout.
3. **Determine exposure:** Volume source/target, whether Secret/`hostPath`/Unix socket actually exists, file permissions, node/runtime backend.
4. **Assess impact:** Kubernetes/cloud/registry API audit, Docker/CRI operations, and CNI/DNS egress after the event. Never read real Secret contents to verify.
5. **Classify and respond:** Benign expected, policy violation without success, suspicious successful access, suspected compromise, or confirmed impact with independent evidence.

### 16.2. Decision Matrix

| Signal | Initial triage | Action |
| --- | --- | --- |
| Legitimate Secret open by expected process/Pod/path | Expected/Audit | Keep statistics, verify policy owner |
| Legitimate Secret open by unfamiliar process/image | Suspected compromise | High-priority triage, consider revoking credential |
| Denied open on sensitive path | Suspicious attempt | Check process chain, image, input/egress |
| Successful Docker socket connect from app Pod | Critical suspect | Isolate/audit Docker daemon + host scope |
| PodSpec mounts `hostPath`/CRI socket against policy | Critical exposure | Revoke privileges per change/IR |
| API server `get/list secrets` from unfamiliar SA | API-side incident | Review RBAC, token usage, Secret access |
| Events lost due to collector drops | Coverage degradation | Alert monitoring infra; do not declare clean |
| Event from gVisor lacking app syscalls | Observability gap | Use runtime-specific telemetry/alternate sources |

### 16.3. Data to Preserve for Investigation

Record **Pod UID**, deployment/revision, node, container ID, image digest, signing/provenance verdict, process executable/UID/parent, redacted path, mount source, event outcome, socket/FD metadata, relevant network/API events, agent version, and policy version.

Never store raw private keys, API tokens, AWS credentials, or process environment contents inside ordinary tickets. Store evidence with proper access controls, encryption, and retention.

## 17. Incident Runbook: Docker Socket or containerd Socket Accessed

**Scenario:** The collector detects a process inside a web app successfully connecting to **/var/run/docker.sock**. The PodSpec was believed to have no socket mount; a recent change added a `volumeMount` for a sidecar. Several new containers on the node have creation timestamps close to the event.

### 17.1. Scoping and Containment

1. Verify **container ID/Pod UID/node**, syscall result, source/target socket, and mount inventory. Exclude events from approved host agents.
2. If intrusion is suspected, isolate the Pod/workload per IR policy, restrict egress, and pause rollouts/new builds from suspect artifacts.
3. Verify whether the socket path is real and the process holds connect permissions; never run dangerous Docker API commands to verify.
4. Escalate to platform/security because a Docker/containerd socket can grant privileges **beyond the Pod** and affect the node.
5. Preserve runtime/daemon/Kubernetes audit logs, process trees, CNI flows, and runtime version details.
6. Audit Docker/CRI operations: new containers, host mounts, execs, images, volumes, and node credential access—do not look at the connect event alone.
7. Identify whether the node hosts peer-tenant Pods or sensitive control-plane agents; assess host-level blast radius.

### 17.2. Recovery

- Remove unauthorized volume/socket mounts via PodSpec/GitOps and prevent recurrence with Pod Security/admission.
- If daemon/host compromise is suspected, isolate, collect evidence, and **reprovision the node from a trusted image** per playbook rather than merely deleting the Pod.
- Rotate/revoke node credentials, cloud IAM, registry/CI credentials, and ServiceAccount tokens at risk per IR assessment.
- Rebuild workloads from image digests with valid signatures/provenance, never reusing artifacts built on a suspect host.
- Re-verify mount exposure, RBAC, admission, network egress, and runtime detectors. Run negative tests in staging before rollout.
- Postmortem root cause: who added the mount, why admission allowed it, which events lacked alerts, and which exceptions were overly broad.

**Do not** assume **docker.sock:ro** lowers risk to an ignorable level. Conversely, do not assume every connect event means the daemon was compromised; verify API/host behavior evidence.

## 18. Incident Runbook: Suspected Exposure of Token, Private Key, or Cloud Credential

**Scenario:** Following an anomalous request, a new process inside a Pod opens a projected ServiceAccount token and another mounted credential file. CNI logs show outbound traffic to an IP outside the allowlist. Kubernetes audit records additional API calls from that ServiceAccount.

### 18.1. Investigation

1. Record timestamps, image digest, process tree, path, open result, and egress/API correlation.
2. Determine whether the Secret/file **was actually mounted for the process** or was a nonexistent path; never read the secret file contents yourself.
3. Audit the ServiceAccount's RBAC, cloud workload identity/IAM scope, and namespace permissions.
4. Determine whether the process could read bytes or only attempted open; if open succeeded, treat the credential as **potentially exposed**.
5. Check Kubernetes API audit: `get/list/watch secrets`, `create pods`, `tokenrequests`, `rolebindings`, `deployments`, and sensitive resources.
6. Check cloud/registry/Git activity, DNS/egress patterns, and anomalous destination endpoints.
7. Preserve evidence per access controls; never print raw credentials into alerts or logs.

### 18.2. Containment and Revocation

- Pause the suspect workload/Job and isolate network access per IR policy while retaining audits/events.
- Revoke/rotate cloud API keys, database credentials, registry tokens, SSH keys, and K8s credentials where risk applies.
- For **ServiceAccount projected tokens**, immediate revocation depends on token semantics, audience, expiration, and server support; never assume deleting the Pod instantly invalidates every live token. Follow cluster runbooks for handling principals and RBAC.
- Narrow ServiceAccount RBAC, disable token automount where unneeded, and audit admission/Secret mount scopes.
- Check cloud metadata exposure, host-level storage, and peer Pods on the node if host/socket access existed.
- Rebuild/roll out a verified image, audit dependencies/CI workflows, and expand telemetry rules if gaps appeared.

### 18.3. Recovery Verification

1. Old identities/credentials no longer work within the revocation scope.
2. No Pods remain with policy-violating volumes/sockets.
3. Positive application tests PASS using new least-privilege credentials.
4. Negative runtime tests catch unauthorized/unprivileged attempts as expected without using real Secrets.
5. CNI/registry/cloud/Kubernetes audits show no continuing anomalous activity.
6. Runbooks and allowlists are updated with owners, expirations, and policy versions.

**Deleting the Pod is not enough** if credentials were copied or a host/daemon was compromised.

## 19. Common Visibility Gaps and How to Avoid Them

### 19.1. Alternate Paths

| Gap | Consequence | Compensating control |
| --- | --- | --- |
| Secret at custom path not in rule | File read generates no alert | PodSpec/CRI volume inventory, path policy |
| Renamed Docker socket mount | `endswith docker.sock` misses | Join source/target/inode with container events |
| File opened before agent started | No new open event | Health/coverage readiness, process lineage, file audit |
| FD inherited across processes | No new connect/open for child process | FD/socket correlation and process trees |
| Symlink/mount namespace canonicalization | Path differs from expectation | Resolve via namespace/runtime metadata |
| gVisor Sentry syscall mediation | Host eBPF misses app syscall logic | gVisor-specific telemetry/app auditing |
| VM-based runtime guest events | Host trace lacks guest detail | Guest/runtime-aware monitoring |
| Rootless Docker at different path | Rule checks only `/var/run/docker.sock` | Rootless socket inventory and ownership |
| Kernel driver unsupported for event | Complete blind spot | Driver compatibility tests, agent readiness |
| Dropped events under node pressure | Detection rate degrades | Drop metrics, backpressure, capacity planning |
| Compromised privileged collector | Forged logs, exposed metadata and host access | Agent hardening, signing, RBAC/audit |
| Secrets fetched via API/env/metadata | No file read under selected path | API/network/app telemetry and workload identity policies |

### 19.2. Do Not Use Host eBPF as the Sole Source of Truth

For `runc` containers, syscall eBPF can cover many process file/IPC activities. For gVisor/VMs, userspace/guest kernel mediation alters observation paths. Likewise, an app reading secrets from environment variables or a secret manager over the network may never open any file under your monitored prefixes.

The core lesson is **assessing coverage against your threat model and actual runtime**; never infer "no events seen = no activity" without verifying sensor capability.

## 20. Operating the Detection Pipeline: Event Quality Matters as Much as Rule Count

### 20.1. Metrics to Monitor

| Metric | What to watch |
| --- | --- |
| **Collector availability** | Node coverage / DaemonSet readiness per node pool |
| **Dropped event rate** | Buffer overflows, kernel probe drops, queue saturation |
| **Detection latency** | Event time → alert time / triage |
| **Enrichment coverage** | Share of events with container ID, Pod UID, image digest |
| **False-positive rate** | Expected alerts per app owner and incident outcome |
| **Missed expected test events** | Positive tests failing to alert, pipeline gaps |
| **Rule exception count/age** | Overly broad suppressions or missing expirations |
| **Critical socket exposures** | Policy-violating PodSpec/CRI mounts |
| **Credential read spikes** | Anomalies against workload baselines |
| **Time-to-contain / rotate** | IR effectiveness and token-revocation capability |

Set SLOs based on risk profile; never invent universal benchmark numbers. When a collector fails, emit **`MONITORING_COVERAGE_DEGRADED`**; if workloads require runtime monitoring, deployment/failover policies must be pre-approved to avoid accidental fail-open gaps.

### 20.2. Privacy and Retention

- Filter/mask filenames containing personal info, real usernames, or project secrets.
- Never log file contents, raw environments, token bytes, AWS keys, or Docker API credentials.
- Enforce role-based telemetry access for security/platform roles and audit viewer access.
- Encrypt logs in transit and at rest, with retention and legal-hold workflows for IR.
- Bound alert enrichment sizes and omit command lines containing passwords/tokens.
- Gate rule/exception edits behind code review, CI validation, and commit signing if supported.

### 20.3. Canary Rollout

1. Inventory workloads, node pools, runtime backends, and expected Secret mounts.
2. Deploy collectors in staging with appropriate owners/admins.
3. Run lab fixtures and synthetic syscall actions on the **exact target node/runtime**.
4. Start alerting in **audit-only** mode where appropriate; classify noise and dropped events.
5. Review allowlists by identity + path + action, verifying negative tests are not suppressed.
6. Gradually enable enforcement/response where supported, with rollback and bounded blast radius.
7. Re-verify after every CNI/runtime/kernel/collector/ServiceAccount/CSI driver change.
8. Drill token-exposure and socket-access incidents without touching real credentials.

## 21. Case Study Exercise: From File Open to Incident Trace

**Context:** A multi-tenant Kubernetes cluster runs payment app **payments-api**, controller **orders-operator**, and a node monitoring DaemonSet. Falco logs path-open events. Security observes:

1. **payments-api** suddenly opens **/var/run/secrets/kubernetes.io/serviceaccount/token** after a new image deploy, despite never needing the Kubernetes API before.
2. A **build-runner** Pod mounts **/var/run/docker.sock:/engine/control.sock:ro** and a process connects to **/engine/control.sock**.
3. **orders-operator** reads its projected token periodically on every API reconcile.
4. A **stat /var/run/docker.sock** event from another Pod is tagged Critical severity despite no `connect`.
5. CNI logs show outbound traffic from `payments-api` to an off-allowlist endpoint.
6. Some gVisor workers run without the host syscall tracer recording file-read events equivalent to `runc` Pods.

### Practical Tasks

1. Classify each event: exposure, attempted, successful read/open, successful connect, or expected.
2. Diagram trust boundaries across app processes, Secret volumes, ServiceAccounts, host Docker socket, daemon, and Kubernetes API.
3. Explain why **:ro** on a Docker socket does not make the API read-only.
4. Draft a detection policy covering renamed socket mounts by joining PodSpec/CRI mount inventories.
5. List needed evidence sources: Falco/Tetragon, Kubernetes audit, Docker daemon logs, CNI flows, image digests.
6. Design an allowlist strictly for `orders-operator` scoped by image digest, expected token path, process, and owner.
7. Write a positive/negative test plan based on Labs A–D avoiding real Docker sockets or real tokens.
8. Design a revocation workflow for ServiceAccount/token/cloud identities if `payments-api` may have read its token.
9. Explain why **stat socket** does not prove Docker API access.
10. Explain how to supplement monitoring for gVisor/VM workloads and measure dropped events.
11. Propose monitoring Pod Security Restricted to prevent `hostPath`/socket exposure.
12. Draft a concise incident report with decision/evidence, remediation, and exception expiry.

### Acceptance Rubric

| Criterion | Evidence |
| --- | --- |
| Event accuracy | Does not conflate file open, read, stat, and socket connect |
| Coverage | Accurate syscall/backend/container metadata, including custom mounts |
| Secret protection | RBAC/ServiceAccount/Secret volumes evaluated |
| Docker socket | Recognizes API capability, remapped sockets, and host blast radius |
| Positive tests | Synthetic fixtures and fake-file reads yield expected detector outcomes |
| Negative tests | Denied/read/stat events are not misclassified as successful access |
| Tuning | Narrowly scoped exceptions with owner/expiry/regression tests |
| IR | Containment, evidence, credential rotation, node/daemon review |
| Operations | Event drops, collector coverage, privacy, and rollout |

### Self-Check Questions

1. What does a successful `openat` prove, and what does it not yet prove?
2. When a process only `stat`s a socket, can you claim it controlled the Docker daemon?
3. Why does a read-only bind mount not make a Unix socket API read-only?
4. At what other path might a container reach a rootless Docker socket?
5. Why can matching `docker.sock` miss a socket mounted under another name?
6. Does a Pod reading a Secret volume generate a Kubernetes `get secret` API call from that Pod?
7. When a ServiceAccount token is projected at a custom path, is a default-path rule sufficient?
8. Why should you never log raw Secret values or `/proc/.../environ`?
9. If an eBPF agent sees no open events on gVisor, can you conclude the app did not read files?
10. Why must dropped events and enrichment coverage be monitored?
11. What risks come from tuning false positives solely by process name?
12. If no collector is installed, can functional PASS on Labs A/B be marked `RUNTIME_DETECTION_PASS`?
13. How do you distinguish Kubernetes API access from filesystem reads?
14. When a runtime socket connect succeeds, which host/daemon logs should you inspect?
15. If a token may have been copied, is deleting the Pod enough to revoke it?
16. Why do we need both admission blocking `hostPath` and runtime monitoring detecting usage?
17. What additional behavior should be checked before escalating an alert to confirmed compromise?
18. Why must two different node pools/runtimes have coverage verified separately?
19. If a runtime rule misses a file under a custom path, which inventory must improve?
20. Why is an alert containing process UID, Pod UID, image digest, outcome, and event time more useful than path text alone?

## 22. Runtime Monitoring Adoption Checklist

### Preparation

- [ ] Threat model covers Secrets/API tokens, cloud/registry credentials, Docker/CRI sockets, and host paths.
- [ ] Inventories exist for Pod volumes, mount sources/targets, ServiceAccounts, and expected process identities.
- [ ] CNI/runtime/node pool/gVisor/VM backends inventoried before selecting event sources.
- [ ] Falco/Tetragon/audit agents are platform-managed, version-pinned, image-signed, and least-privileged.
- [ ] Kubernetes audit, Docker/CRI logs, and CNI/DNS flows available for correlation.

### Rules and Detection

- [ ] Distinguishes open/read success, denied attempt, stat, and Unix socket connect.
- [ ] Uses path normalization, symlink/mount mapping, and container IDs where possible.
- [ ] Covers rootless Docker, containerd/CRI-O, and renamed socket mounts.
- [ ] ServiceAccount projected tokens/custom mounts do not rely solely on a single default path.
- [ ] Alerts never record raw tokens, private keys, or file contents.
- [ ] No overly broad allowlists by process name or namespace.
- [ ] Exceptions have owner, image/workload identity, action, path, expiry, and reviews.
- [ ] Metrics for event drops, agent availability, enrichment, and latency are monitored.

### Testing

- [ ] Lab A JSONL: 9 expected IDs and 3 non-alerts accurate.
- [ ] Lab A: denied attempt `E08` labeled separately.
- [ ] Lab B: Docker mounts only fixture, non-root process, no real socket.
- [ ] Lab C: Kubernetes synthetic ConfigMap, SA token automount false, PSA Restricted.
- [ ] Lab D: synthetic Unix socket server, never calling Docker daemon.
- [ ] Evidence exists of host/runtime collector recording exact syscalls when claiming `DETECTION_PASS`.
- [ ] Tests run on the actual node pools/runtimes used in production.
- [ ] If agents or events are missing, mark `DETECTION_UNVERIFIED`/`BLOCKED`, never paint PASS.

### Operations and Response

- [ ] Owners/on-call and context-aware severities defined, not path-only.
- [ ] Runbooks exist for Docker sockets, token theft, node compromise, and credential rotation.
- [ ] RBAC/admission/NetworkPolicy/host hardening prevent exposure upfront.
- [ ] Alerts carry Pod UID, container ID, image digest, event result, and timestamps.
- [ ] Tests updated after kernel/CRI/gVisor/agent/CSI/Secret-injection changes.
- [ ] Incident evidence protected and retained per retention policy.
- [ ] Never promote detection to host enforcement without canary, rollback, and change approval.

## 23. Reference Materials and Key Takeaways

**Official Technical Sources for Version-Specific Syntax Verification:**

- Falco documentation — Rules: https://falco.org/docs/concepts/rules/
- Falco documentation — Supported Fields: https://falco.org/docs/reference/rules/supported-fields/
- Falco documentation — Event sources: https://falco.org/docs/concepts/event-sources/
- Tetragon documentation: https://tetragon.io/docs/
- Linux audit project: https://github.com/linux-audit/audit-userspace
- Kubernetes — Audit: https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/
- Kubernetes — Secrets: https://kubernetes.io/docs/concepts/configuration/secret/
- Kubernetes — Service Accounts: https://kubernetes.io/docs/concepts/security/service-accounts/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — Volumes and hostPath: https://kubernetes.io/docs/concepts/storage/volumes/
- Docker — Protect daemon socket: https://docs.docker.com/engine/security/protect-access/
- Docker — Bind mounts: https://docs.docker.com/engine/storage/bind-mounts/
- gVisor — Architecture and observability limitations: https://gvisor.dev/docs/

### Summary to Remember

- **Open/read, stat, and socket connect represent different levels of evidence.** Never call every path access credential exfiltration.
- **Docker/containerd sockets grant administrative API power**, and read-only mounts do not prevent connecting/controlling them.
- **Reading a Kubernetes Secret volume is not a Kubernetes `get secret` API event.** Combine syscalls, PodSpec, RBAC, API audit, and network flows.
- **Path detection must understand mount namespaces, source-target mappings, symlinks, and renamed sockets**, not just filename strings.
- **Falco/Tetragon/eBPF coverage depends on kernel, driver, and runtime**; gVisor/VMs use different syscall paths than native containers.
- **Offline fixtures prove filter logic, container tests prove behavior**, and only live events on the exact target node/runtime prove detection coverage.
- **Tuning requires scope + expiry while keeping raw evidence where appropriate; never allowlist entire namespaces or every shell process.**
- **Prevent exposure upfront, detect upon use, verify impact via API/daemon/egress audits, and respond with evidence.**
