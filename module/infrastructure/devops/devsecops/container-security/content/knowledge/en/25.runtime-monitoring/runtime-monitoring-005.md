# Detecting Unexpected Shells and Tools Downloaded into Containers

> **Chapter:** Runtime Monitoring  
> **Lesson:** Detecting unexpected shells and tools downloaded into containers  
> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — building container security discipline from image build, vulnerability/SBOM scanning, provenance, registries, secrets, Linux/Kubernetes protections, and admission policies through runtime monitoring, investigation, and incident response.

## 1. Opening Scenario: Application Is Still Ready, Yet an Unfamiliar Process Appears

An order-processing service is deployed using a signed image, running under a non-root UID, dropping all Linux capabilities, and enforcing Kubernetes Pod Security Restricted. Normally, the application runs only a single server process. However, following a remote code execution flaw in the request-handling layer, the following appear inside the container:

- A `sh` or `bash` process outside the expected process tree.
- A downloader such as `curl`, `wget`, or an in-app file-download API call.
- A newly written file in `/tmp` or a writable volume, possibly named to resemble an administrative utility.
- An executable or script invoked from a writable path that was not present in the image.
- Outbound traffic to a destination the service has never needed before.
- The Pod remains `Running/Ready`, CPU may stay low, and the initial image vulnerability scan still appears "clean."

This is **runtime drift**: the workload's actual behavior diverges from the behavior that was built, reviewed, and authorized. A signed image with zero known CVEs **does not prove** the running process cannot be compromised. Runtime monitoring must detect new indicators, bind them to the right Pod/container/image/identity, classify legitimate activity (debugging, sidecars, scheduled jobs), and respond promptly.

**Warning:** The appearance of a shell or downloader is **only a signal**, not automatic proof of intrusion. Conversely, an attacker may exploit an app without spawning a shell or invoking `wget`/`curl`. Defensive workflows must combine multiple sources and never rely on a single executable name.

### Learning Objectives

After this lesson, learners will be able to:

1. Describe common post-exploitation behavior chains: spawning a shell, running a downloader, writing a file, changing file mode, executing it, and egressing.
2. Distinguish Linux process `execve/execveat` telemetry from Kubernetes `pods/exec` API audit logs.
3. Explain how detecting a tool **downloaded into** a container differs from only seeing a download command **executed**.
4. Design detections grounded in per-workload baselines and controlled false-positive reduction.
5. Write illustrative Falco rules for shells, downloaders, and package managers in containers.
6. Understand limitations of process-name rules, file overlays, writable volumes, memory-only execution, and network metadata.
7. Practice creating a non-root/Restricted Pod in a lab namespace, triggering a shell, and downloading a **harmless text file from localhost**, without downloading/executing unfamiliar binaries.
8. Verify signals in a runtime sensor **when legitimately deployed by an operator**; distinguish `NOT_RUN` from `FAIL`.
9. Correlate Kubernetes audit logs, process trees, file events, network flows, image digests, owners, and change history.
10. Build alert severities, coverage regressions, signal-quality metrics, response playbooks, and production checklists.

**Prerequisites:** Familiarity with Linux processes/PIDs, Docker, Pods/ServiceAccounts, `kubectl`, `securityContext`, and `pods/exec` permissions. The lab does not self-install Falco, eBPF sensors, or privileged DaemonSets, nor modify nodes; run only on an authorized Linux test cluster. Do not use offensive tools, connect to external hosts, or mount `hostPath` or runtime sockets.

## 2. What Does "Unexpected Shell" Mean?

A shell is a command interpreter such as `sh`, `ash`, `dash`, `bash`, `zsh`, or `ksh`; command execution can also occur via interpreters (Python, Perl, Node.js) or native binaries without invoking a shell.

An **unexpected shell** depends on the workload and timing:

| Workload | Where is a shell normal? | When must it be treated as anomalous? |
| --- | --- | --- |
| Distroless API server with only app process | No shell in base image | New shell or unfamiliar interpreter found in a writable mount |
| Legacy image entrypoint `/bin/sh -c ...` | One shell at startup | Second shell spawned mid-shift with different parent/argv baseline |
| CI Job running build scripts | Multiple shells per build step | Shell running outside job window or calling unusual URLs/Secrets |
| Approved maintenance CronJob | Scheduled script, specific ServiceAccount | Same command on wrong schedule/namespace/image/identity |
| `kubectl exec` debug session | Admin-approved shell with ticket | Shell from unfamiliar identity, outside change window, un-audited session |
| Service-mesh/observability sidecar | Vendor image may contain a shell | Shell inside app container or mismatching documented sidecar process |

Ask the right question: **"Is this shell process part of the workload's execution contract?"**—not just "Does the container have `sh`?" A valid shell may belong to an entrypoint/init script; an anomalous shell does not always have a TTY or show up in application logs.

### 2.1. Shells Are Not Always Interactive

- `sh -c` spawned by cron or an application may lack a TTY.
- `kubectl exec -it ... -- sh` usually has an interactive terminal, whereas `kubectl exec ... -- sh -c '...'` needs no TTY.
- A process can execute a binary directly without passing through a shell.
- A process named `sh` could be renamed or a symlink/multicall binary; `proc.name` alone is insufficient for analysis.
- The container's filesystem might lack a shell, yet an ephemeral debug container is another shell source requiring audit.

## 3. Forms of "Tools Downloaded into a Container"

A tool, script, or executable can appear **after Pod creation** from several sources:

1. `wget`/`curl` downloading a file over HTTP(S) onto a writable filesystem.
2. Package managers `apk`, `apt`, `dnf`, or `yum` installing packages while the container runs.
3. Download APIs coded directly in Python/Node/Java/Go without spawning a binary named `wget`.
4. `kubectl cp` or an exec/tar stream copying files in via the Kubernetes API.
5. An init/sidecar copying files into an `emptyDir`/shared PVC that the app container then executes.
6. New files appearing via volume mounts, Secret/ConfigMap projections, CSI, or controller side effects.
7. An existing file renamed/moved from elsewhere to create an executable in the writable layer.
8. An interpreter running code from stdin, memory-backed files, JIT, or a runtime loader without a clear new executable on overlay.
9. Build systems legitimately producing binaries/scripts inside Job containers.
10. A new image rollout shipping the tool inside an **image layer**, rather than being "downloaded at runtime."

**Distinguish Three Events:**

- **Download client executed:** `wget`/`curl` was invoked; does not prove transfer succeeded.
- **File written/created:** new bytes written to a writable path; does not prove the file is executable or came from the Internet.
- **New executable executed:** a process runs an executable absent from the original image; requires knowing mount/layer and runtime mappings to confirm it was "dropped."

The signal is strong when you observe **download/network → write → chmod (if any) → exec**, or **shell + unexpected network destination + new process tree** within a narrow time window. A text file created by the Lab is not malware; demo cases exist solely to verify sensor behavior.

## 4. Threat Model: From Entry Point to Host/Tenant Risk

Logical diagram, not an attack script:

```mermaid
flowchart TD
    A["App RCE / credential misuse / abused exec session"] --> B{"Runtime behavior"}
    B --> C["Spawn shell or out-of-baseline interpreter"]
    B --> D["Invoke downloader/API to fetch file"]
    B --> E["Write file to writable volume/overlay"]
    C --> F["Execute unusual process/binary"]
    D --> E
    E --> F
    F --> G["Egress / read Secret / manipulate container"]
    C --> H["Telemetry: execve, process tree"]
    D --> I["Telemetry: exec + network"]
    E --> J["Telemetry: file write/mode/change"]
    G --> K["Correlate identity, Pod, node, image, policy"]
    H --> K
    I --> K
    J --> K
    K --> L["Triage, preserve evidence, containment"]
```

Assets to protect: mounted Secrets and tokens, application and user data, service-to-service credentials, node/container runtime, peer Pods on the same node, cloud IAM access, and supply-chain provenance.

**Blast radius is not limited to root UID.** A non-root container can still read credentials lawfully granted to the app; reverse egress or overly broad Kubernetes API permissions can cause major impact even when all Linux capabilities are dropped.

### 4.1. MITRE ATT&CK Signals Are Organizational Aids, Not Proof

Techniques such as Command and Scripting Interpreter, Ingress Tool Transfer, Ingress Tool Execution, and Container Escape help map alerts to investigation phases. However, never conclude "T1059 succeeded" merely because a `sh` process exists; record the observed events and confidence level.

## 5. Which Telemetry Source Sees What?

| Source | Detects well | Must NOT infer |
| --- | --- | --- |
| Kernel syscalls/tracepoints/eBPF: `execve/execveat` | New process, executable, PID/PPID, UID, argv, timestamp | Uncertain who called the Kubernetes API; events may be dropped |
| File events: open/create/write/rename/chmod | New files, paths, flags, metadata | Cannot determine malware/hash/origin unless sensor captures it |
| Network: connect, DNS, flow logs, proxy | IP/domain/port, egress policy, timestamp | Cannot read TLS contents without an approved solution |
| Kubernetes audit: `pods/exec`, `pods/attach` | API caller, verb, subresource, Pod, request source | Does not hold full process tree or all internal commands |
| Kubernetes audit: `pods/ephemeralcontainers` | Who added a debug container, and when | Does not capture every syscall inside the debug container |
| CRI/kubelet events | Container create/restart/exit, Pod sandbox failures | Does not log every process exec history |
| Image metadata/digest/SBOM | Binaries/dependencies shipped in the image | Does not prove runtime hasn't downloaded additional files |
| Application logs | Request context, authentication, business events | Attacker may bypass logging paths, or logs may be tampered |
| Host audit/EDR | Multi-dimensional file/process/network/node events | Requires high privileges, resource budgets, trust, and privacy controls |
| Cloud egress/proxy/DNS | External destination calls with available identity | NAT/CDN can blur attribution |

### 5.1. Do Not Treat Any Single Source as the Whole Truth

A Kubernetes audit event for `pods/exec` helps trace the caller's identity, but **an app spawning a shell via RCE generates no `pods/exec` event**. Conversely, a kernel sensor sees the process user (e.g., UID 10001) without knowing who used a kubeconfig/ServiceAccount to initiate the session. Join both whenever possible using Pod UID, container ID, node, timestamp, and request/audit metadata.

**Do not confuse:** `kubectl logs` is the container's stdout/stderr stream, not a log of all syscalls or interactive commands.

## 6. Kubernetes `exec`, `attach`, `debug`, and Ephemeral Containers

### 6.1. `kubectl exec`

Illustrative command in an authorized environment:

```bash
kubectl -n runtime-observe-lab exec pod/rt-observe-target -c app -- \
  sh -c 'echo LAB_EXEC_MARKER'
```

The API server handles the request via the `pods/exec` subresource; Kubernetes audit (**when configured**) can record caller, namespace, resource, `requestURI`, and response stage/status. A node runtime sensor can observe the `sh` process spawned inside the container.

**Key Point:** audit policies and cluster backends vary; never assume an event always retains the full command `argv` or is stored forever. Avoid passing Secrets via `argv` because command lines may be recorded by audit or sensors.

### 6.2. `kubectl attach`

Attach connects to an existing process/stdio; by itself it **does not necessarily spawn a new shell**. Thus API audit shows `pods/attach` while an `execve` shell rule may not fire. Distinguish this so you do not label every attach a reverse shell.

### 6.3. `kubectl debug` / Ephemeral Containers

Ephemeral containers are added via the `pods/ephemeralcontainers` subresource; `patch/update pods/ephemeralcontainers` permissions are managed separately. Debug containers can carry shells and tools absent from the app image.

- Do not grant `ephemeralcontainers` permissions to all developers by default.
- Pod Security Admission evaluates ephemeral containers against the applicable standard; custom admission policies must cover the real resource/subresource.
- Distinguish shell processes in a **debug container** from the app container, since they share a Pod yet have different container IDs and images.
- Do not run `kubectl debug node`, `--privileged`, or host-level debug to complete this lab.

**Triage:** A shell following an authorized `pods/exec` event still requires checking scope/ticket/time window; do not auto-ignore all execs since stolen credentials can also call the API.

## 7. Process Trees and Anomaly Detection Baselines

Fields that should be present in runtime events:

| Field | Investigation purpose |
| --- | --- |
| UTC timestamp, event source, node | Ordering and reconciling timelines |
| Pod UID, namespace, name, workload owner | Identifying the workload across Pod recreation |
| Container ID/name/image digest | Avoiding app vs. sidecar confusion and distrusting mutable tags |
| PID, PPID, process name/executable path | Building the process tree and identifying parent |
| Executable inode/layer/mount (if available) | Distinguishing image files from runtime-added artifacts |
| UID/GID, effective identity | Understanding actual process privileges |
| Sanitized `argv`/command line | Hinting at intent without collecting raw credentials |
| TTY/session ID | Increasing confidence for interactive sessions, not mandatory |
| Parent/ancestor process chain | Identifying legitimate scripts vs. app server spawning shells |
| Network destination, DNS, port | Correlating downloaders and egress |
| File path/mode/hash (if available) | Correlating file drops and execution |
| API caller/verb/response (if available) | Auditing Kubernetes operator identity |

Do not rely solely on PID because PID namespaces reuse IDs; attach container identity, node, start time, and process start timestamp.

### 7.1. Baselines by Workload, Not Generic Names

For example, `orders-api` normally runs `/app/server` with near-zero child processes, no shells, and no package managers; a `build-runner` Deployment/Job normally runs many shells across build stages. The same `proc.name=sh` carries very different severity.

A baseline includes image digest, namespaces, entrypoints, expected processes, role, schedule, node type, egress destinations, allowed change windows, and operator identities. Review it whenever an image release or Helm/Deployment command changes.

## 8. Behavioral Correlation: Single Signals vs. Multi-Step Chains

| Observation | Initial priority | Additional checks needed |
| --- | --- | --- |
| App has shell matching entrypoint | Low | Match process tree, image/Deployment |
| New shell spawned by web server process | Medium/High | Request context, exec audit, network |
| `wget`/`curl` downloading doc file from localhost in lab | Low | Lab labels, ticket, and timestamp |
| New downloader calling domain outside allowlist | High | DNS/flow metadata, output file, identity |
| New executable run from writable layer | High | Image baseline, inode/layer, hashes, mounts |
| Shell + downloader + new exec + Secret access | Urgent | Ownership, Pod/network/node blast radius |
| Package manager running in immutable prod image | Medium/High | Startup/update design, change records |
| Ephemeral debug container with shell in prod | Per policy | Authorization, ticket, privileged scope |
| "No alerts" while sensor drops are high | **Do not conclude safe** | Sensor health/capacity, missing telemetry |

**Correlation Window Tip:** Start testing at 60–300 seconds scoped to Pod UID/container ID/node, then tune based on latency, collector lag, and workload. This is an engineering choice, not a fixed rule.

## 9. Do Not Equate File Download with File Execution

For "tools downloaded into a container," ask distinct questions:

1. Was a downloader command launched? Was that tool already in the image or newly added?
2. Was a network connection opened to an endpoint? Did it succeed?
3. Was a file written/renamed/chmodded on a writable filesystem?
4. Is the file text, config, script, or executable? What are its hash and permissions?
5. Was the file executed? Could it have been renamed or placed in a shared volume?
6. Does the file belong to an image layer, writable layer, mounted volume, or init/debug injection?
7. Does a legitimate business task explain the behavior?
8. Was it accompanied by unusual Secret/network/API access?

An **"exec wget"** rule should be named **"downloader invoked,"** not **"malware downloaded."** A "drop-and-execute" rule has specific file-layer and kernel/runtime coverage; evaluate overlayfs/union filesystems and sensor support carefully.

## 10. Falco: Rule-Based Syscall Observation Tool

Falco is one option for Linux runtime detection; it can receive events from a kernel driver/eBPF and container/Kubernetes metadata depending on deployment. Rules consist of:

- `condition`: Boolean expression over `evt.*`, `proc.*`, `container.*`, and supported fields.
- `output`: metadata template logged for investigation.
- `priority`: suggested severity level.
- `tags`: logic/risk categorization.
- `macro/list/exception`: shared conditions and configured legitimate exclusions.

Modern Falco versions provide a `spawned_process` macro typically using `evt.type in (execve, execveat)`. Avoid relying on `evt.dir` from older tutorials: direction fields were deprecated in Falco 0.42 and may be removed in future releases. Always check the **running Falco version and supported fields** when authoring policies.

**Important:** Installing a Falco/eBPF DaemonSet on nodes requires security review, CRI/runtime compatibility, host access, and operator authorization. This lesson **does not** deploy sensors or privileged DaemonSets itself; it only provides illustrative rules for operators to test in a managed environment.

## 11. Sample Falco Rules for Shells, Downloaders, and Package Managers

The file below is an **educational example**, not a validated production policy. Name it `runtime-watch-lab-rules.yaml` in a lab environment **following Falco operator procedures**; do not write it into the lesson directory or restart the Falco DaemonSet yourself:

```yaml
- rule: Observe Shell Spawn In Container
  desc: Observe sh-like processes starting inside any container.
  condition: >
    (evt.type in (execve, execveat)) and
    container.id != host and
    proc.name in (sh, ash, bash, dash, zsh, ksh)
  output: >
    shell_spawn
    container=%container.name id=%container.id
    process=%proc.name parent=%proc.pname
    exe=%proc.exepath user=%user.name
    command=%proc.cmdline
  priority: NOTICE
  tags: [container, runtime, process, lab]

- rule: Observe Downloader CLI In Container
  desc: Downloader process spawned; does not prove successful transfer.
  condition: >
    (evt.type in (execve, execveat)) and
    container.id != host and
    proc.name in (wget, curl, fetch)
  output: >
    downloader_started
    container=%container.name id=%container.id
    process=%proc.name parent=%proc.pname
    command=%proc.cmdline
  priority: NOTICE
  tags: [container, runtime, network, lab]

- rule: Observe Package Manager In Container
  desc: Package-manager activity may indicate mutable runtime drift.
  condition: >
    (evt.type in (execve, execveat)) and
    container.id != host and
    proc.name in (apk, apt, apt-get, dpkg, dnf, yum)
  output: >
    package_manager_started
    container=%container.name id=%container.id
    process=%proc.name parent=%proc.pname
    command=%proc.cmdline
  priority: WARNING
  tags: [container, runtime, drift, lab]
```

### 11.1. What Exactly Do These Illustrative Rules Detect?

- They capture **successful process spawn events** observed by the sensor, depending on runtime/kernel/driver and field semantics.
- They do not require a TTY; non-interactive `sh -c` can still be detected.
- They do not prove whether the process came from Kubernetes `exec` or application RCE.
- They do not prove a downloader succeeded, what the file contained, or that `curl|sh` completed.
- They may miss multicall BusyBox applets if the actual process name differs from `wget`.
- They do not automatically detect files copied via in-app APIs without spawning a child process, or new binaries loaded without a standard executable path.
- They can generate heavy alert volume in CI/build containers unless tuned per workload.

**Privacy Issue:** `proc.cmdline` may contain URLs with tokens, password CLI flags, or PII. In production, mask/suppress sensitive `argv` at the source or log pipeline, or collect minimal fields only; the demo contains no real data.

## 12. Limitations of Falco Rules Based on `proc.name`

| Case | Risk of inaccuracy | Mitigation |
| --- | --- | --- |
| BusyBox multicall `wget` | Kernel/process name may differ from applet name | Check `proc.exepath`, safe argv, parent, and test on actual image |
| Renamed binary | Tool is no longer named `wget`/`curl` | Monitor executable path/hash and network/write/exec chains |
| Interpreted download via Python/Node | No downloader binary spawned | Observe network egress + file creation + interpreter behavior |
| Distroless app without shell | No startup shell | Any new shell/interpreter alert must have its origin verified |
| Init/sidecar with legitimate shell | High noise | Baseline by container ID/name/image and timing |
| Authorized admin debug | False positive | Correlate approved audit request/change; avoid global muting |
| File created in PVC/`emptyDir` | Not in writable image overlay | Monitor mounts/volumes/file events and runtime processes |
| Memory-only payload/JIT | No clear new executable on disk | Multi-layer process/network/memory/EDR and preventive controls |
| Event drops/kube audit disabled | No signal despite activity | Sensor health metrics and telemetry coverage |
| Non-Linux nodes or sandbox runtimes | Syscall/kernel fields may differ | Windows-native/guest-runtime sensor support matrix |

**Never use "no Falco alerts seen" as proof a container was not compromised.** Verify the sensor is healthy, scope is accurate, and the rule actually receives the relevant events.

## 13. Event Collection and Analysis Architecture

A runtime monitoring system requires both a **data plane** (sensor) and a **control plane** (metadata/audit/owner):

```mermaid
flowchart LR
  K["Kernel: exec/file/network"] --> E["Operator-managed Falco/eBPF/EDR sensor"]
  A["Kubernetes API audit: exec/debug"] --> I["Collector/SIEM"]
  M["Pod UID, image digest, owner"] --> I
  N["DNS, CNI, proxy egress logs"] --> I
  E --> I
  I --> R["Correlation + workload baseline + suppression"]
  R --> D{"Suspicious signal?"}
  D -->|"No / approved"| T["Event store + tune"]
  D -->|"Yes"| P["Alert + incident response"]
```

**Minimum Design:**

- Node sensors deployed by platform/security operators with least-sufficient host permissions, verified image signatures, and restricted admin access.
- Kubernetes audit records shipped to a backend with dedicated retention, encryption, and access controls.
- Enrichment by namespace, Pod UID, container ID/name, image digest, node, owner/controller, and service identity.
- Loss prevention: buffering, retries, dropped-event counters, queue/backpressure alerts, and clock synchronization.
- Rules/suppressions version-controlled, code-reviewed, tested per image version, with owners and expirations.
- SIEM supporting deduplication, parent/child process timelines, risk scoring, and runbooks.
- Command lines/URLs/query strings may contain passwords/tokens/PII; mask them or collect only strictly necessary fields.

With gVisor/Kata, differing containerd/CRI setups, or Windows worker nodes, verify sensor coverage per **runtime, kernel, and OS**. Never assume a Linux host sensor sees every syscall inside guest/Windows environments with identical semantics.

## 14. Lab: Safety Boundaries and PASS Criteria

Labs A–F below do not install Falco/Tetragon/Tracee, do not run privileged DaemonSets, do not read node filesystems, and do not alter production policies. They only:

1. Create a non-root Linux Pod with `readOnlyRootFilesystem: true`, `allowPrivilegeEscalation: false`, drop `ALL`, and `RuntimeDefault` seccomp.
2. Serve a **synthetic text file** via a Python HTTP server bound strictly to `127.0.0.1` inside the Pod.
3. Spawn a new shell using an authorized `kubectl exec`.
4. Download the text file via `wget` from inside the same Pod over loopback; verify its checksum **without executing the downloaded file**.
5. Inspect sensor events if the organization has deployed one and granted read access.
6. Run negative tests, classify false positives, and clean up only lab resources.

**Do not download executables from the Internet, spawn remote shells, exploit CVEs, or use `hostPath`/runtime sockets or privileged Pods.** Do not use sensitive organizational data.

### 14.1. Result Classification

| Result | Condition |
| --- | --- |
| `LAB_EXECUTION_PASS` | Benign operations inside the Pod produce expected CLI output |
| `DETECTION_PASS` | Real alert/event matching the exact process/container/rule/time window |
| `DETECTION_NOT_RUN` | Sensor not installed or no permission to inspect evidence |
| `DETECTION_INCONCLUSIVE` | Unhealthy sensor, dropped events, missing metadata/rule coverage |
| `DETECTION_FAIL` | Verified healthy sensor/rule, event in scope, yet missed detection |
| `CONTROL_DENIED` | Runtime/filesystem policy blocked the action, e.g., `noexec` volume |

**Do not mark `DETECTION_PASS` merely because `kubectl exec` returned 0.** You need telemetry evidence at the layer being measured.

## 15. Lab A — Preflight Cluster, Namespace, and Permissions

### 15.1. Inspect the Test Cluster

```bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
kubectl auth can-i create pods -n default
```

If you lack permission to create namespaces, use only a platform-assigned test namespace and update manifests consistently. Never ask for `cluster-admin` or modify production RBAC just to complete the lab.

### 15.2. Pod Security Restricted Namespace

```bash
kubectl create namespace runtime-observe-lab

kubectl label namespace runtime-observe-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl auth can-i create pods -n runtime-observe-lab
kubectl auth can-i create pods/exec -n runtime-observe-lab
kubectl get namespace runtime-observe-lab --show-labels
```

**Only create and label a new namespace that you own.** If the name already exists or belongs to another team, choose a different name and replace it everywhere. In production, pin a tested Pod Security Standards version rather than arbitrarily using `latest`. If `pods/exec` permission returns `no`, stop exec steps; an authorization failure **is not the sensor blocking a shell**.

### 15.3. Sensor Preconditions

If an operator-managed runtime sensor exists, verify: which Linux nodes run the sensor, driver/event source, rule version, container ID/Pod UID enrichment, dashboards, collector lag, dropped-event metrics, and any active policy suppressions for the lab. If no Falco/eBPF sensor is present, you can still run the CLI lab while recording `DETECTION_NOT_RUN`.

## 16. Lab B — Hardened Pod with Localhost HTTP and `emptyDir`

Save `rt-observe-target.yaml` on your lab workstation:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: rt-observe-target
  namespace: runtime-observe-lab
  labels:
    app: rt-observe-target
    security-lab: "true"
spec:
  restartPolicy: Always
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
      command: ["/bin/sh", "-ec"]
      args:
        - |
          mkdir -p /work/incoming
          printf '%s\n' 'LAB_TEXT_ONLY_NOT_AN_EXECUTABLE' > /work/published.txt
          exec python3 -B -m http.server 8080 --bind 127.0.0.1 --directory /work
      env:
        - name: PYTHONDONTWRITEBYTECODE
          value: "1"
        - name: HOME
          value: /work
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          cpu: 250m
          memory: 128Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: work
          mountPath: /work
  volumes:
    - name: work
      emptyDir:
        sizeLimit: 16Mi
```

**Pod Safety Scope:**

- The server listens strictly on `127.0.0.1:8080` inside the Pod's network namespace; no Service, Ingress, or `hostPort` is created.
- `published.txt` is fixed synthetic text, not an executable, binary, or secret.
- UID/GID 10001, drop `ALL`, `allowPrivilegeEscalation: false`, read-only rootfs; test data lives in a 16Mi `emptyDir`.
- `fsGroup` keeps the volume writable where kubelet/storage supports it; if `/work` is unwritable, investigate ownership/permissions rather than using root or `privileged`.
- The entrypoint starts once via a shell and then `exec`s Python, illustrating a **legitimate startup shell**.
- Image tags are for lab use; production should use verified digests, signatures, SBOMs, and provenance.

### 16.1. Admission Dry-Run Before Creation

```bash
kubectl apply --dry-run=server -f rt-observe-target.yaml
kubectl apply -f rt-observe-target.yaml

kubectl -n runtime-observe-lab wait \
  --for=condition=Ready pod/rt-observe-target --timeout=120s

kubectl -n runtime-observe-lab get pod rt-observe-target -o wide
```

**Expected:** Pod is `Ready`. Ready status does not guarantee the HTTP handler finished binding or that a sensor is recording events. If not Ready, check admission, image pulls, filesystem permissions, and Pod events rather than disabling hardening.

### 16.2. Collect Baseline Metadata

```bash
kubectl -n runtime-observe-lab get pod rt-observe-target \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}{.spec.containers[0].image}{"\n"}'

kubectl -n runtime-observe-lab logs pod/rt-observe-target -c app --tail=20
```

Record the UTC timestamp, Pod UID, container ID if available, node, and image; application logs are not a complete syscall history.

## 17. Lab C — Triggering a Non-TTY Shell, Followed by a Negative Test

**Objective:** Use `pods/exec` to spawn a legitimate shell process in the lab namespace without accessing credentials or the Internet. Omit TTY allocation to test shell rules driven by `execve` rather than `proc.tty != 0`.

```bash
kubectl -n runtime-observe-lab exec pod/rt-observe-target -c app -- \
  /bin/sh -c 'echo LAB_SHELL_MARKER; id; printf "shell lab complete\n"'
```

**Expected:** `LAB_SHELL_MARKER` and UID 10001 appear in exec output. If the Falco sensor/rule from Section 11 is active, you should see process `sh`, container name/ID, and a shell alert.

- Kubernetes audit (when enabled) records the `pods/exec` request and caller.
- Kernel sensors record process exec with the process's UID (10001), which is not necessarily the Kubernetes caller.
- App stdout/stderr logs generally do not contain this command output since it belongs to the exec session stream.
- Rules detecting only terminal shells may **not fire** here because there is no TTY.
- The container's own startup shell may have generated a separate legitimate event when the Pod started.

Negative test using a **non-shell** process:

```bash
kubectl -n runtime-observe-lab exec pod/rt-observe-target -c app -- \
  python3 --version
```

**Expected:** `pods/exec` audit and a Python process may appear, yet `Observe Shell Spawn In Container` should **not** match `python3`. Each detector has its own test oracle: API audit activity here is expected, not a false positive.

## 18. Lab D — Downloading a Text File from the Same Pod Without Executing It

**Objective:** Trigger a downloader process, loopback HTTP connection, and file write into `emptyDir`. The file is plain text, not an executable tool.

```bash
kubectl -n runtime-observe-lab exec pod/rt-observe-target -c app -- sh -ec '
  for i in 1 2 3 4 5; do
    if wget -q -O /work/incoming/tool-marker.txt \
      http://127.0.0.1:8080/published.txt; then
      cmp /work/published.txt /work/incoming/tool-marker.txt
      sha256sum /work/incoming/tool-marker.txt
      ls -l /work/incoming/tool-marker.txt
      echo "LAB_DOWNLOAD_TEXT_ONLY_SUCCESS"
      exit 0
    fi
    sleep 1
  done
  echo "LAB_DOWNLOAD_FAILED"
  exit 1
'
```

**Expected:** `cmp` returns 0, `sha256sum` prints the text marker's hash, and the command outputs `LAB_DOWNLOAD_TEXT_ONLY_SUCCESS`. There is no command executing `/work/incoming/tool-marker.txt`.

| Signal | Proves | Does NOT prove |
| --- | --- | --- |
| Downloader process spawn | `wget` was invoked; BusyBox applets may show another name | That the download succeeded or the file is malicious |
| Local network connection | Loopback HTTP inside Pod | Internet egress or data exfiltration |
| File write | New text exists in writable volume | That the file is executable or was run |
| Hash/content match | Integrity test of text marker | That the image/runtime is uncompromisable |
| No drop-and-execute alert | Consistent because text file wasn't executed | That the detector covers real binaries adequately |

With BusyBox `wget`, `proc.name` can vary by multicall binary/driver; inspect actual events on the real image before declaring the downloader rule broken. If the sensor does not capture file events or loopback traffic, record `NOT_RUN` coverage for that layer; `ls` showing the file is not proof the sensor observed it.

## 19. Lab E — Executing an **Already-Present Binary** from a Volume (Optional)

If the platform operator permits testing file-execution telemetry, you may use **the BusyBox binary already inside the image**—never download an executable from the Internet or untrusted sources. The copy runs only the `true` subcommand and exits:

```bash
kubectl -n runtime-observe-lab exec pod/rt-observe-target -c app -- sh -ec '
  cp /bin/busybox /work/incoming/lab-busybox
  chmod 500 /work/incoming/lab-busybox
  /work/incoming/lab-busybox true
  echo "LAB_EXISTING_BINARY_COPIED_AND_EXECUTED"
'
```

**Lab Expected:** A new executable file appears under `/work/incoming`, but its bytes come straight from the image with no malicious behavior. If `/work` is mounted `noexec` or runtime policy forbids executing files from the mount, record `CONTROL_DENIED`—**never remove `noexec` just to trigger an alert**.

**Important:** Falco rules like `Drop and Execute New Binary in Container` often rely on specific fields such as `is_exe_upper_layer` that apply only to overlayfs filesystems; `emptyDir`/PVCs are not necessarily flagged by that layer logic. This test evaluates real coverage for writable **volumes**, not a guarantee that all forms of drop-and-execute are detected.

Here we do not run `curl|sh`, modify setuid bits, grant Linux capabilities, or contact external endpoints. The goal is understanding the **write → chmod → exec** signal chain, not "simulating malware."

### 19.1. Negative Test: Downloaded Text Is Not a New Executable

If you run only Lab D (text download) without Lab E, a detector specifically targeting **executables actually launched from writable paths** should not report `tool-marker.txt` as executed. If the rule fires, examine which event matched, which path, and whether another process in the same container (such as Python) triggered it.

## 20. Lab F — Collecting Evidence and Cleaning Up Properly

### 20.1. Read Final Metadata

```bash
kubectl -n runtime-observe-lab get pod rt-observe-target \
  -o jsonpath='{.metadata.uid}{"\n"}{.status.containerStatuses[0].containerID}{"\n"}{.spec.nodeName}{"\n"}'

kubectl -n runtime-observe-lab get events \
  --sort-by=.lastTimestamp
```

Container IDs may carry a `containerd://` prefix or another CRI-specific format. Pod name alone is insufficient as a correlation key because objects can be recreated; prefer Pod UID + container ID + node + process timestamp.

### 20.2. Sanitized Event Template

```json
{
  "timestamp": "REPLACE_WITH_OBSERVED_UTC_TIME",
  "event_type": "process_exec",
  "rule_name": "Observe Shell Spawn In Container",
  "namespace": "runtime-observe-lab",
  "pod_uid": "REPLACE_WITH_REAL_LAB_POD_UID",
  "container_name": "app",
  "container_id": "REPLACE_WITH_REAL_CONTAINER_ID",
  "process_name": "sh",
  "process_user": "10001",
  "alert_id": "REPLACE_WITH_SENSOR_ALERT_ID",
  "evidence_source": "operator-approved-runtime-sensor"
}
```

This is a **self-designed report schema**, not Falco's default output; never fill in synthetic placeholders as if they were real observed events. Source events may lack Pod UID until the pipeline enriches metadata.

### 20.3. Pipeline Health Checks

- Is the sensor running on the node hosting the Pod?
- Does the eBPF/tracepoint driver support that node's kernel?
- Are process-exec syscalls enabled in the active rule/syscall set?
- Is the collector receiving events with normal queue/backpressure levels?
- Did dropped-event counters increase during the lab?
- Was output enriched with Pod UID, container ID, and image digest?
- Are any allowlists or suppressions hiding lab events?
- Are collector and node clocks synchronized to join API audit and process events?
- Is there risk of `proc.cmdline` or `requestURI` logging Secrets/PII?

If a layer cannot be measured, report `NOT_RUN` or `INCONCLUSIVE` accurately; never fabricate sensor/event names to fake a PASS.

### 20.4. Delete the Pod, Retain Telemetry per Policy

```bash
kubectl -n runtime-observe-lab delete pod rt-observe-target \
  --ignore-not-found

# Delete the namespace ONLY if you created it and it holds no one else's resources;
# do not run unverified:
# kubectl delete namespace runtime-observe-lab
```

Never delete Falco/EDR DaemonSets, security namespaces, or SIEM records. Tag lab events as simulation to avoid pager noise without purging forensic evidence outside retention policy.

## 21. Regression Matrix: Which Events Should Appear in Each Source?

| Test ID | Stimulus | Process telemetry | Kubernetes audit | File/network | Conclusion |
| --- | --- | --- | --- | --- | --- |
| RT-P-01 | Container startup via shell then exec Python | Startup shell may be observed | Pod CREATE if audit enabled | Text marker created | Baseline, do not label RCE |
| RT-P-02 | `kubectl exec -- sh -c ...` | Must see shell when sensor healthy | `pods/exec` if audit enabled | Not required | Positive shell detection |
| RT-N-01 | `kubectl exec -- python3 --version` | Python exec, does not match shell rule | `pods/exec` may still exist | Not required | False-positive test |
| RT-P-03 | Wget text from localhost | Shell + downloader applet | `pods/exec` | Loopback request, text write | Process/file correlation |
| RT-N-02 | Text download only, no exec | No exec from text file | `pods/exec` | Text file created successfully | Must not false-alert "drop and execute" |
| RT-P-04 | Copy image BusyBox to `emptyDir` + run `true` | Process exe path inside volume | `pods/exec` | Copy/chmod/exec | Optional mount coverage |
| RT-B-01 | Authorized `kubectl attach` | Not necessarily a new process | `pods/attach` | Not required | Do not equate with shell |
| RT-B-02 | Debug ephemeral container | Process in debug container | `pods/ephemeralcontainers` | Depends on debug image | Must classify container accurately |
| RT-B-03 | RCE-compromised app spawns shell itself | Child process may appear | May have **no `pods/exec`** | Depends on payload | Rule must not rely solely on audit |
| RT-F-01 | Sensor absent / high event drops | Not guaranteed | Audit may still exist | Varies | `NOT_RUN`/`INCONCLUSIVE` |

Rows RT-B-02/RT-B-03 are **test designs**, not instructions to build exploits or `HostProcess` debug pods. Never use real attacks to test detectors when benign labs suffice to prove the process-collection pipeline.

## 22. Kubernetes Audit Policy: Monitoring `exec`, `attach`, and Ephemeral Debug

Kubernetes auditing is performed by the API server according to the policy/retention configured by the platform operator. Sample **for reading/review only**:

```yaml
apiVersion: audit.k8s.io/v1
kind: Policy
rules:
  - level: Metadata
    namespaces: ["runtime-observe-lab"]
    resources:
      - group: ""
        resources:
          - pods/exec
          - pods/attach
          - pods/ephemeralcontainers
  - level: None
```

**Do not apply this sample to a production audit configuration.** The trailing `level: None` is solely to illustrate lab scoping; applying it cluster-wide would drop vital audit events. In production, merge changes into the existing audit policy via tested operator procedures.

Metadata auditing identifies who did what via the API, though URIs/metadata can sometimes include sensitive parameters/commands. Restrict access, redaction, exports, and retention. Do not assume metadata strips all credentials automatically.

### 22.1. Combining Kubernetes Audit and Process Events

- `pods/exec`: API user/ServiceAccount, namespace, Pod, time; does not prove a tool was downloaded.
- `execve/execveat`: process/container user, executable, parent/argv; does not automatically know the Kubernetes API caller.
- `pods/attach`: attaches to an existing process, not necessarily spawning an executable.
- `pods/ephemeralcontainers`: adds a debug container; check `update`/`patch` permissions on this subresource separately.
- Application RCE can spawn a shell directly without generating `pods/exec`.

Correlate via Pod UID, container ID, node, time window, audit ID, and approved debug tickets. If multiple sessions overlap in time, never automatically attribute a process to whichever principal just called `exec` without corroborating evidence.

### 22.2. API Permissions Requiring Review

```bash
kubectl auth can-i create pods/exec -n runtime-observe-lab
kubectl auth can-i get pods/log -n runtime-observe-lab
kubectl auth can-i update pods/ephemeralcontainers -n runtime-observe-lab
kubectl auth can-i patch pods/ephemeralcontainers -n runtime-observe-lab
```

`can-i` checks only the current caller's authorization in context; it does not prove whether another user has access. Do not grant ephemeral debug rights to all developers for convenience; use break-glass workflows with auditing, tickets, and expirations.

## 23. Three-Layer Test Suite for Rules and Pipelines

**Layer 1 — Rule syntax/fields:** verify YAML, macros, operators, and supported `proc.*`/`evt.*` fields against the installed Falco version. Avoid copying old tutorials using `evt.dir` without reviewing deprecations. Verify rules are actually loaded, not merely committed in Git.

**Layer 2 — Fixture tests:** use synthetic data with positive and negative expectations:

```json
[
  {
    "test": "shell_spawn",
    "event_type": "execve",
    "container": true,
    "process_name": "sh",
    "expect_shell_alert": true
  },
  {
    "test": "python_direct_exec",
    "event_type": "execve",
    "container": true,
    "process_name": "python3",
    "expect_shell_alert": false
  },
  {
    "test": "wget_spawn",
    "event_type": "execve",
    "container": true,
    "process_name": "wget",
    "expect_downloader_alert": true
  },
  {
    "test": "write_only",
    "event_type": "write",
    "container": true,
    "process_name": "python3",
    "expect_downloader_alert": false
  }
]
```

This JSON is a **synthetic test spec**, not valid Falco replay input. A test harness must convert it into the exact versioned event model. Never claim unit tests passed when only fixtures exist.

**Layer 3 — E2E on a lab node:** run the commands from Sections 17–19 and verify real-time alerts, Pod/container identity, latency, and dropped events. If CI receives an unclear result, the gate must report `INCONCLUSIVE` or `FAIL`, never flip to `PASS`.

### 23.1. Why Are Negative Tests Crucial?

An overly broad shell rule alerts on every Python process or startup shell, driving operators to mute the detector. A rule requiring `proc.tty != 0` misses non-interactive shells. Aim to increase detection coverage while controlling noise; never raise precision by suppressing an entire production namespace.

## 24. Detection Engineering: Evaluating Confidence and Severity

Suggested classification tiers (calibrate to workload risk):

| Event/correlation | Example priority | Escalation conditions |
| --- | --- | --- |
| Legitimate startup shell in CI Job | INFO / no page | No escalation if matching image/owner/time |
| Non-interactive shell in API server container | NOTICE / WARNING | App baseline never spawns shells |
| Downloader started in production API | WARNING | Unfamiliar egress destination, no change ticket |
| Package manager run in immutable app image | WARNING | Not part of approved init/maintenance |
| New executable run from runtime volume | HIGH | File-write chain present and no release/deploy |
| Shell + downloader + unfamiliar egress | HIGH | Same Pod UID/container within 2–5 minutes |
| Shell + new executable + Secret access | CRITICAL | Signs of credential misuse/exfiltration |
| Unexpected host/runtime socket access | CRITICAL | Host escape or peer-Pod reachability |
| Sensor loses coverage on sensitive node | OPERATIONAL HIGH | Coverage SLO violated or events dropped |

These are examples to **tune per organization**; Falco `priority` differs from SIEM incident severity. Never mark every `sh` as `CRITICAL` or ignore every `kubectl exec`.

### 24.1. Conceptual Correlation Rule

```text
A Pod/container is flagged high risk if:
  A = out-of-baseline shell
  B = downloader process or new file write
  C = egress destination outside allowlist
  D = executable from writable mount or upper layer
  E = unexpected access to Secret/cloud metadata

If A and (B or C) within the same Pod UID + time window:
  emit investigation alert.

If D and (C or E):
  escalate severity, consider containment.

If only A from an approved debug session:
  retain audit and review per policy, DO NOT global-ignore future events.
```

This is rule-engine/SIEM **pseudocode**, not a runnable Falco query. Write unit tests covering correlation joins, time windows, event ordering, and missing data.

## 25. Do Not Rely Solely on Process Names or File Paths

A threat actor or legitimate application can:

- Call a Python/Node HTTP client instead of `wget`/`curl`.
- Rename a tool or invoke a BusyBox applet.
- Execute scripts directly through an interpreter without a shell binary.
- Create/open files in a shared PVC instead of the container upper layer.
- Load payloads into memory or pipe via stdin without saving a clear executable.
- Execute native binaries already in the image in ways the app never normally does.
- Use a sidecar/ephemeral container with different permissions than the app container.
- Use an already-privileged API/identity to read Secrets without deploying new code.

Therefore, combine multiple dimensions: image/Pod baselines, process ancestry, exec path/inode/layer, network/DNS, file writes/modes, API audit, and credential access. Detection is only the **visibility** layer; admission control, non-root, drop `ALL`, `no-new-privileges`, seccomp/LSM, read-only rootfs, network egress controls, and Secret least privilege remain essential.

## 26. Tuning False Positives and Exceptions Without Creating Blind Spots

A rule stating "every `sh` in a container is CRITICAL" floods operators with unhelpful alerts from CI, CronJobs, entrypoint scripts, and debug sessions. Persistent false positives cause operators to disable sensors or ignore alerts. Yet overly broad suppressions hide real intrusions.

### 26.1. Tuning Process

1. Categorize workloads: production APIs, batch/cron, CI runners, system agents, untrusted-code sandboxes.
2. Document baselines per group: image digest, process tree, execution schedule, app owner, and expected debug behavior.
3. Apply exceptions scoped to the **exact** image/container/namespace/parent process/path/time window when justified.
4. Every exception needs an owner, change ticket, expiry, and negative regression test.
5. Never suppress alerts when multiple concurrent signals appear (e.g., shell + anomalous egress + Secret access).
6. Ensure workload labels are managed by trusted controllers; tenant-editable labels are not trustworthy identity signals.
7. Periodically review exceptions when images, Deployments, or sensor versions change.

| Exception | Assessment |
| --- | --- |
| Startup shell matching reviewed image digest parent/argv | Can reduce severity |
| Shell tied to an approved debug ticket with TTL, still audited | Can classify benign while retaining records |
| Ignore all shells across an entire production namespace | **Unsafe** |
| Ignore all `kubectl exec` by an admin group at any time | Can mask credential compromise |
| Suppress `wget` when URL contains the string `trusted` | Ambiguous and error-prone; verify actual destination |
| Exception with owner, narrow scope, expiry, and CI coverage | Verifiable approach |

**Never raise precision by turning off the entire detector.** The goal is reducing noise while preserving true positives on high-risk workloads.

## 27. Detection-as-Code and CI/CD Release Gates

```text
Threat model + image/process baseline
  ↓
Falco/EDR rule changes in version control
  ↓
Static lint, field/driver compatibility
  ↓
Unit fixtures: positive + negative + exception
  ↓
Lab E2E: shell, downloader, file write, runtime metrics
  ↓
Performance/privacy review, dropped-event budget
  ↓
Canary rollout on test node pool
  ↓
Production release + versioned rollback + alert ownership
```

**GO when:**

- Rules compile/load on the real Falco version without deprecated fields.
- Non-TTY shells are detected if required by policy; downloader processes have evidence.
- Negative tests like direct Python exec do not falsely trigger shell rules.
- Startup shells are classified properly without suppressing the whole workload.
- Sensors are present, healthy, within drop budgets, and alerts reach the SIEM with Pod UID/container ID.
- Command lines/URLs/PII are redacted or collected minimally.
- Owners, SLOs, escalation paths, and exception expirations exist.

**NO-GO when:** CI passes despite missing telemetry, sensors drop events silently without alerting, suppressions are overly broad, Kubernetes callers cannot be classified, or source behavior was never tested on an actual runtime/node.

## 28. Example SIEM Query: Pseudocode Only

Each SIEM platform has its own normalized event schema. The **SQL-like pseudocode** below cannot run directly without mapping tables and fields:

```sql
SELECT
  event_time, namespace, pod_uid, container_id,
  image_digest, process_name, process_exe_path,
  parent_process_name, detection_rule
FROM runtime_process_events
WHERE event_type = 'exec'
  AND container_id IS NOT NULL
  AND process_name IN ('sh','ash','bash','dash','zsh','ksh')
  AND approved_workload_process_baseline = FALSE
ORDER BY event_time DESC;
```

`approved_workload_process_baseline` must be derived from trusted data (image, controller, namespace/owner, known process tree), never from an environment variable self-declared by the Pod.

### 28.1. Correlating Within a Time Window

```text
Inputs:
  RuntimeExec: pod_uid, container_id, process, parent, timestamp
  FileWrite:   container_id, file_path, event, timestamp
  Network:     pod_uid, destination, port, timestamp
  K8sAudit:    principal, pod_uid, subresource, timestamp

Procedure:
  Normalize UTC timestamps and container IDs.
  Dedupe by event ID, source and process start time.
  Find unexpected shell S.
  Look for downloader D and file write F in same Pod/container.
  Search unfamiliar egress N within a short time window.
  Attach approved kubectl exec/debug audit context if available.
  Raise priority only when independent evidence supports it.
  Mark missing sources / stale metadata in confidence field.
```

A 2–5 minute window is merely a starting point to benchmark against workload characteristics and collector lag. Never treat missing `exec` audit as proof of RCE, and never treat temporal proximity as definitive caller attribution.

## 29. Event Drops, Sensor Health, and Monitoring Blind Spots

Runtime detection depends on continuously capturing syscall events. Common causes of "no alerts":

- Sensor DaemonSet is not Ready or was not scheduled onto the Pod's node.
- Kernel/eBPF/kmod driver, CRI metadata plugin, or field schema broke after an upgrade.
- Falco rule was disabled, custom rule file was not loaded, or a macro failed to match.
- Buffer/ring overflow, userspace backpressure, or SIEM ingestion limits dropped events.
- Filters exclude `execve/execveat`, namespace exceptions are overly broad, or policy is mis-scoped.
- Clock skew and missing Pod UID enrichment broke correlation.
- The Pod runs on Windows or a sandboxed runtime outside the sensor support matrix.
- The task completed extremely quickly while the event pipeline lacked capacity.

### 29.1. Evaluating Dropped-Event Metrics

Falco exposes kernel-side syscall drop and event-rate metrics whose exact names/semantics vary by driver/version. Track **counter deltas** within the same window:

```text
dropped_in_window = drops_end - drops_start
captured_in_window = events_end - events_start
approx_drop_ratio = dropped_in_window / (dropped_in_window + captured_in_window)
```

This is a conceptual formula; counters must share the same scope—do not confuse cumulative counters with instantaneous rates. When event drops spike, detection coverage is **`INCONCLUSIVE`** for that period; raise operational severity if the node hosts Secrets or high-risk workloads. Never set an arbitrary universal "acceptable drop percentage" for every cluster.

### 29.2. Cost of File Monitoring

Monitoring excessive `open`/`write` syscalls on busy nodes causes high overhead and event drops. Prioritize specific paths, file operations, and high-confidence events; benchmark canary perf/telemetry budgets before deploying rules that ship every syscall to the SIEM.

## 30. Protecting Data in Alerts and Audit Logs

Telemetry can inadvertently contain:

- Tokens/passwords inside `proc.cmdline`, HTTP URL query strings, or process `argv`.
- Kubernetes `exec` `requestURI` with sensitive parameters.
- File paths containing tenant identities or PII.
- Cloud metadata credentials, DB connection strings, or app request bodies.
- Incident memory dumps/forensic artifacts more sensitive than routine logs.

**Security Rules:** collect only needed fields; mask command lines/query strings at the source or collection pipeline; encrypt in transit and at rest; apply RBAC to dashboards/exports; audit viewers; enforce bounded retention; never share raw customer data with unauthorized parties.

A minimal alert often needs only time, Pod UID, namespace, container ID, image digest, process name/path, parent, user, rule ID, event source, severity, and a link to the forensic store. Expose deeper details only to authorized investigators.

## 31. Triaging Each Alert Before Declaring an Incident

1. **Verify the alert:** which rule, which sensor, which event; is the pipeline healthy?
2. **Identify the workload:** namespace, Pod UID, container ID, node, image digest, controller/owner.
3. **Check the baseline:** startup processes, cron/CI/debug windows, recent releases.
4. **Build the process tree:** PID/PPID, parents/ancestors, executable path, and UID—not just process name.
5. **Reconcile API audit:** was there a legitimate `pods/exec` or `pods/ephemeralcontainers`? Who called it, and is there a ticket/approval?
6. **Check file activity:** writable layer/`emptyDir`/PVC, file create/mode/exec, and hash if legitimately collected.
7. **Check egress:** DNS/destination/port, NetworkPolicy, proxy logs; never guess TLS payloads.
8. **Review data access:** Secret mounts, ServiceAccount tokens, cloud IAM/DB credential exposure.
9. **Assess the node:** `privileged`, `hostPath`, runtime socket, kernel/CRI vulnerabilities, peer Pods on the node.
10. **Decide:** approved benign / needs investigation / confirmed incident / inconclusive; record ticket and evidence.

Do not casually run `kubectl exec` into a suspected compromised production Pod to "look around"; investigative commands can alter evidence or trigger additional shell alerts. Prefer telemetry/read-only APIs, and use break-glass procedures when approved.

## 32. Incident Response and Containment

| Suspicion level | Typically appropriate action | What to avoid |
| --- | --- | --- |
| Legitimate shell per debug ticket | Log, review expiry, watch for recurrence | Deleting the shell detector cluster-wide |
| Approved downloader in CI | Verify source/digest, tune within scope | Allowing all `wget` in production |
| Shell in API with Secret mounts | Priority investigation, restrict egress per IR runbook | Deleting the Pod without assessing credential exposure |
| New executable + unfamiliar egress | Contain, preserve audit/file/process metadata | Downloading suspicious files to a personal laptop |
| `hostPath`/runtime socket/`privileged` | Expand scope to node and peer Pods | Assuming non-root fully contained host impact |
| Sensor lost coverage | Fix pipeline/agent, flag coverage gap | Reporting zero incidents |
| Need to restore service | Rebuild/redeploy trusted image digest, canary | Turning off PSS/seccomp to roll out faster |

### 32.1. Basic Runbook

1. Open an incident ID and record UTC timestamps, Pod UID/container ID/image digest/node.
2. Preserve event IDs, audit metadata, network flow logs, and node/CRI evidence per retention.
3. Identify Secrets/ServiceAccount/cloud/DB credentials that could have been accessed.
4. Isolate egress/traffic per policy; consider forensic preservation before terminating Pods.
5. If host compromise signals exist, cordon/isolate/reprovision the node per operator runbook.
6. Revoke/rotate credentials at the issuer/provider if exposure is possible; do not merely delete Kubernetes Secrets.
7. Patch app, image, kernel/runtime/CRI; tighten RBAC/network/Secret scopes and admission.
8. Redeploy a verified image digest and re-test detection with a healthy sensor.
9. Write the root cause analysis and update positive/negative regression tests and rule coverage.
10. Review exception scope, owner, expiry, and response SLOs.

**Never auto-kill a Pod over a single shell** without clear risk policies: it can cause outages, destroy evidence, disrupt valid debugging, or lose data. Automated responses require confidence thresholds, safe exclusions, approvals, and rollback.

## 33. Additional Preventive Controls for Container Workloads

- Minimal/distroless base images when the app needs no shell or package manager.
- Runtime non-root, `allowPrivilegeEscalation: false`, drop `ALL`, seccomp/LSM, `readOnlyRootFilesystem: true`.
- Minimal writable volumes; use `noexec` where appropriate and driver-supported after testing business workflows.
- Omit ServiceAccount tokens when API access is unnecessary; restrict `pods/exec` and ephemeral debug permissions.
- Never mount Docker/containerd sockets, sensitive `hostPath`s, or host network/PID on regular apps.
- Real NetworkPolicy/egress allowlists enforced by the CNI; block paths to metadata APIs.
- Image digests, provenance/signatures/SBOMs, CVE scans, and registry allowlists in CI/admission.
- Isolate untrusted-code workloads using sandboxes/dedicated node pools when required by the threat model.
- Keep kernel/CRI/eBPF sensor versions patched and track security advisories.
- Audit Secrets handling, rotation, logging hygiene, and runtime file/process drift.

**Having no shell in the image is not enough:** apps can execute code via interpreters/JIT or mount shells from elsewhere. `noexec` is likewise not absolute, since apps/interpreters can process data content without directly executing a file.

## 34. Troubleshooting When Expected Alerts Do Not Appear

| Symptom | Possible cause | How to handle |
| --- | --- | --- |
| Pod rejected by PSA | Invalid `securityContext` or cluster policy difference | Read server dry-run error; do not lower policy |
| Pod not Ready | Image pull, CPU/memory, Python startup | Inspect Pod events/logs and node resources |
| Cannot write `/work` | UID/`fsGroup`/`emptyDir` ownership | Check volume semantics; do not elevate to `privileged` |
| Loopback HTTP unresponsive | Server not bound yet or crashed | Wait/retry, inspect app logs |
| `wget` command missing | Image/build lacks applet | Check lab image; do not install root packages on prod |
| `kubectl exec` Forbidden | Missing `pods/exec` RBAC | Record `NOT_RUN`, request test access via process |
| Falco does not report shell | Driver/rule/filter/metadata or event drops | Check sensor health/version/fields |
| Default terminal-shell rule silent | Lab ran without a TTY | Use `execve`-based detection if policy requires |
| Shell alert at startup | Entrypoint uses shell | Classify baseline by parent/timestamp |
| Python direct exec triggers shell alert | Overly broad/misconfigured rule | Inspect matched process/rule events |
| Downloader alerts but no file created | HTTP failed or permission denied | Check return code/network/write |
| File created yet sensor misses write | File telemetry disabled or unsupported path | Record `NOT_RUN` for file detection |
| Drop-and-execute misses BusyBox in `emptyDir` | Upper-layer-specific rule | Use a detector supporting volume execution |
| `pods/exec` audit exists without shell | Attach/non-shell command, lost process event | Separate API vs. runtime events |
| Shell seen without `pods/exec` audit | App self-spawned or audit disabled | Check app/network evidence |
| SIEM lacks Pod UID | Enrichment failure/stale cache | Join `containerID`/node/CRI metadata |
| Duplicate alerts | Retries, multiple rules, collector duplication | Dedupe by source event ID |
| Drops increasing | Event volume, buffers, backpressure | Tune filters/capacity and re-verify |

**Never disable Falco, seccomp, PSS Restricted, NetworkPolicy, or image policies in production just to make a lab turn green.** Missing sensors or permissions mean the test was incomplete.

## 35. Production Checklist

### Coverage

- [ ] Every workload has an owner, image digest, process baseline, and trust classification.
- [ ] Detectors cover appropriate node pools across Linux/kernel/CRI/sandbox runtimes.
- [ ] Process exec, file operations, network/DNS, and Kubernetes API audit coverage are assessed.
- [ ] `pods/exec`/`pods/attach`/`pods/ephemeralcontainers` are audited per policy.
- [ ] Event timestamps, Pod UID/container ID/image digest, and owner enrichment are reliable.
- [ ] Sensor health/dropped-event counters/collector queues have SLOs and alerts.

### Detection Quality

- [ ] Tests exist for non-TTY shells, downloaders, text-only downloads, startup shells, and direct Python exec.
- [ ] Distinguishes downloader invoked, transfer succeeded, file write, and executable run.
- [ ] Accounts for BusyBox/multicall binaries, renamed tools, interpreter downloads, and writable volumes.
- [ ] Does not treat overlay upper-layer detection as coverage for all PVCs/`emptyDir`s.
- [ ] Exceptions are scoped by owner/scope/time with expirations; never mute all prod shells.
- [ ] Positive/negative/canary E2E tests, versioned rules, and rollback exist.
- [ ] Alerts never expose URL tokens, credentials, PII, or sensitive file contents.

### Response and Controls

- [ ] Exec/debug/ephemeralcontainer RBAC is governed, audited, and reviewed.
- [ ] Image trust/CVE/SBOM/provenance, non-root, `allowPrivilegeEscalation: false`, drop `ALL`, and seccomp/LSM are verified.
- [ ] Egress and Secret scopes are constrained; NetworkPolicies are tested over live networking.
- [ ] Playbooks cover evidence preservation, network containment, credential rotation, and node compromise.
- [ ] `PASS`/`FAIL`/`NOT_RUN`/`INCONCLUSIVE` results are clearly separated; no fake greens.
- [ ] Drilled using benign data in a dedicated namespace without downloading malware or running privileged.

## 36. Self-Check Questions

1. Why is a spawned shell not by itself proof of intrusion?
2. Why does a `pods/exec` audit event differ from an `execve` process event?
3. Can application RCE spawn a shell without generating a `pods/exec` event?
4. Does `attach` always spawn a new process?
5. Which Kubernetes subresource is used by debug ephemeral containers?
6. Does seeing `wget` exec prove the transfer succeeded?
7. Does downloading via Python/Node necessarily spawn a `curl`/`wget` process?
8. How does a file write differ from drop-and-execute?
9. Why can `is_exe_upper_layer` miss executables run inside PVCs/`emptyDir`s?
10. Which shells would a TTY-only rule miss?
11. How do multicall BusyBox or renamed binaries affect name-based rules?
12. When `exec` audit and a shell appear close together, can you automatically attribute the process to the API user?
13. Why are Pod UID/container ID and image digest needed?
14. If the sensor is dropping events, can you conclude "no threats exist"?
15. Does the lab's `tool-marker.txt` downloaded from localhost execute any new code?
16. Do you need to download scripts from the Internet to test detectors?
17. Why is `kubectl logs` not a syscall trace?
18. What risk does suppressing "ignore all shells in prod" introduce?
19. What must be done if an unfamiliar shell may have read Secret volumes?
20. If no sensor exists or dashboard access is denied, what is the test result?

**Hints:** (1) legitimate debug/CI/entrypoint; (2) API identity vs. process event; (3) yes; (4) no; (5) `pods/ephemeralcontainers`; (6) no; (7) no; (8) writing a file vs. executing a new file; (9) field applies to overlayfs as supported; (10) non-interactive `sh -c`; (11) process name may not reflect the tool; (12) no, correlation evidence needed; (13) avoid name reuse/misattribution; (14) no; (15) no, it is text only; (16) no; (17) application stdout/stderr; (18) blind spot; (19) preserve evidence, contain, revoke/rotate if exposure risk exists; (20) `DETECTION_NOT_RUN`.

## 37. References

- [Falco — Basic Elements of Rules](https://falco.org/docs/concepts/rules/basic-elements/) — rule structure, macros, and process-spawn conditions.
- [Falco — Rule Conditions](https://falco.org/docs/rules/conditions/) — expression syntax and deprecation of `evt.dir`.
- [Falco — Supported Fields](https://falco.org/docs/reference/rules/supported-fields/) — `proc.*`, `evt.*`, and container fields.
- [Falco — Default Rules](https://falco.org/docs/reference/rules/default-rules/) — terminal shells, package managers, suspicious tools, drop-and-execute.
- [Falco — Rule Style Guide](https://falco.org/docs/concepts/rules/style-guide/) — field naming, outputs, and performance.
- [Falco — Dropped Events Troubleshooting](https://falco.org/docs/troubleshooting/dropping/) — driver metrics, buffering, and event loss.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API audit policies/events/retention.
- [Kubernetes — Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/) — debug subresource and RBAC.
- [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/) — exec/attach/debug permissions.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — non-root/APE/capabilities/seccomp.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted policies.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — egress isolation.
- [Tetragon Documentation](https://tetragon.io/docs/) — eBPF-based runtime process observability option.
- [MITRE ATT&CK — Command and Scripting Interpreter](https://attack.mitre.org/techniques/T1059/) — taxonomy for process/shell detections.

Falco fields/rules/defaults, kernel drivers, CRI, and Kubernetes change across versions; verify directly against your target cluster and sensor. **The labs in this lesson are instructions only and do not claim live execution results.**

## 38. Key Takeaways

**Detecting unexpected shells and tools downloaded into containers is a problem of comparing runtime behavior against a baseline—not spotting a filename and declaring malware.** Link process spawns, Kubernetes exec/debug audit logs, file writes/executions, and network egress via Pod UID, container ID, and image digest. Always distinguish **legitimate shells from anomalous shells**, **downloader invoked from transfer completed**, and **file written from binary executed**. Test with harmless data in an isolated namespace, report `PASS`/`NOT_RUN`/`INCONCLUSIVE` honestly, monitor event drops, keep Secrets out of telemetry, and pair runtime detection with image trust, least privilege, admission/egress controls, and incident response.
