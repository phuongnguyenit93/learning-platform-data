# Hands-On Anomaly Detection with Falco

In container/Kubernetes environments, even a scanned and signed image can perform unexpected actions at runtime: spawning a shell in a production Pod, writing to a sensitive configuration area, attempting to connect to an unfamiliar endpoint, or altering the process tree. **Runtime monitoring** answers the question: *what did the workload actually do after deployment*, rather than merely checking *which files it was allowed to carry at build time*.

**Falco** is a runtime behavioral detection project based on runtime events—especially Linux system calls (syscalls) and supported event sources via plugins. Falco matches events against **rules** to generate alerts enriched with process, container, and relevant context. Falco is a **detection** tool, not an automatic blocker of every syscall or a replacement for admission control, RBAC, seccomp, and runtime isolation.

This lesson belongs to the **Runtime Monitoring** chapter of the **`DEVSECOPS_CONTAINER_SECURITY`** module: securing containers end-to-end across image build, registry, signatures/SBOM, secrets, Linux privilege restrictions, Pod/Kubernetes policies, monitoring, and incident response. It develops the mindset for **using Falco to detect anomalies**, presents a testable rule, and guides hands-on practice **without exploiting vulnerabilities, reading real Secrets, or opening unauthorized kernel/host privileges**.

> **Practice Rules:** Run examples only in an authorized lab namespace/cluster. Never install a DaemonSet with host/eBPF privileges on production yourself. Use synthetic markers, observe logs from a **sensor approved by the platform team**, correlate events with intentional actions, and clean up only your lab resources.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the boundary between **pre-deploy scanning**, **Kubernetes admission**, and **runtime detection**.
2. Describe the Falco pipeline: syscall/plugin event → driver/collector → fields → rule engine → output → SIEM/on-call.
3. Distinguish the modern eBPF driver, legacy eBPF, and kernel module; identify dependencies on kernel, host privileges, nodes, and Falco versions.
4. Read and write Falco rules including `rule`, `desc`, `condition`, `output`, `priority`, and `tags`; understand macros/lists/exceptions and filter effectiveness.
5. Create a rule that **captures only shell processes containing a synthetic marker** in a container, with positive/negative tests and correlation evidence.
6. Observe sensor health and node coverage, and recognize missing events, lost enrichment, or dropped events.
7. Distinguish **true positive**, **expected activity**, **false positive**, **false negative**, and **unknown/inconclusive**, and make rule-tuning decisions.
8. Design alerts with context, priority, owners, response runbooks, auditing, and regression tests.

## 1. Where Does Runtime Detection Sit in Defense-in-Depth?

```mermaid
flowchart LR
    A["Code & dependencies"] --> B["Build + scan + SBOM"]
    B --> C["Signed image & registry"]
    C --> D["Kubernetes admission"]
    D --> E["Pod / container running"]
    E --> F["Falco: syscall / plugin events"]
    F --> G["Rule evaluation & alert"]
    G --> H["SIEM, on-call, triage"]
    H --> I["Investigation, containment, recovery"]
    J["Linux isolation + PSA + RBAC + NetworkPolicy"] -. "Prevention" .-> E
```

| Measure | Question it answers | What it cannot replace |
| --- | --- | --- |
| Image scan/SBOM | Which packages, CVEs, or dependencies are in the image? | Does not show which processes actually ran after deploy |
| Image signing/provenance | Does the artifact have a trusted origin/build chain? | Does not stop a legitimate app from being abused at runtime |
| Admission/Pod Security | Did the manifest comply with policy at Pod creation? | Does not see behavior emerging after Pod start |
| Seccomp/LSM, non-root, capabilities | Restricts what actions processes are permitted to take | Does not itself provide full investigation of permitted actions |
| Falco runtime rules | Do actual events match alert-worthy indicators? | Does not block syscalls by default; cannot infer intent without context |
| Network telemetry/cloud audit | How did workloads communicate or call cloud APIs? | Does not inherently see enough node-internal process/file events |

**Example:** A developer accesses a Pod via `kubectl exec` to run a shell. If permitted by RBAC and policy, Kubernetes allows it; Falco observes the `execve` event and a container-shell rule may alert. That **is not automatically an intrusion**: correlate change tickets, user identity, namespace, owner, and timestamp.

### Why Does DevSecOps Need Runtime Monitoring?

- **Post-deployment detection:** behavior not visible in Dockerfiles or manifests.
- **Validating policy assumptions:** misconfigured Pods or drift may execute behaviors the team assumed were rare.
- **Providing an IR timeline:** processes, parent processes, container/Pod, timestamps, and related events.
- **Measuring signal/noise:** overly broad rules fire on every Pod startup; overly narrow rules cause false negatives.
- **Covering gaps:** runtime detection catches anomalies even with a clean SBOM, while prevention remains essential to limit damage.

## 2. How Falco Processes the Event Chain

```mermaid
flowchart TD
    subgraph NODE["Linux node: sensor scope"]
      P["Container & host processes"] --> K["Linux kernel events"]
      K --> D["Driver: modern eBPF / supported alternative"]
      D --> F["Falco engine: filter + rule"]
    end
    PL["Plugin event source (if configured)"] --> F
    META["Container/Kubernetes metadata enrichment"] -. "If available" .-> F
    F --> A{"Rule match?"}
    A -- "Yes" --> O["Alert with fields + priority + tags"]
    A -- "No" --> N["No alert emitted for this rule"]
    O --> OUT["stdout / file / gRPC / supported channel"]
    OUT --> SIEM["Collector / SIEM / alert routing"]
    SIEM --> SOC["Triage + incident runbook"]
```

**Important Distinctions:**

1. **Driver/collector** determines whether kernel events are captured at all.
2. **Falco field extraction/enrichment** determines whether fields like `proc.name`, `container.id`, or Kubernetes namespace are populated.
3. **Rule condition** determines whether an event matches.
4. **Output/forwarder** determines whether events reach operators or are lost downstream.

A valid rule producing zero alerts **does not prove** activity is safe: the driver may not be running, the node may lack a sensor, events may be dropped, metadata may be missing, the rule may not be loaded, or the output pipeline may be broken.

### 2.1 Syscall Source vs. Plugin Source

Falco commonly uses **`source: syscall`** to observe Linux system activity such as process creation, file access, or socket opening. Plugins can support **other sources** such as Kubernetes audit logs depending on installation and configuration. **Rules using syscall fields do not automatically apply to audit plugin events**; event sources and available fields must match.

| Signal | Typical data | Notes |
| --- | --- | --- |
| Process exec | `evt.type=execve`, `proc.name`, `proc.cmdline`, `proc.pname` | Does not identify the API initiator without correlating audit logs |
| File access | `fd.name`, open/write/rename type, process identity | Paths can vary via overlayfs/namespaces; requires understanding file semantics |
| Network syscall | Connect/socket per available fields/rules | Does not replace CNI flow logs, DNS/app-layer logs, or cloud audit |
| Container identity | `container.id`, `container.name`, image info if enriched | IDs change on restart; metadata can lag or be missing |
| K8s workload | Namespace, Pod, workload owner if enrichment available | Does not exist by default on Docker hosts or every node |
| Kubernetes audit (plugin/other tool) | API user, verb, object, response | Different source from syscalls; requires enabling and protecting the audit pipeline |

## 3. Drivers, Kernel, and Deployment Privileges

### 3.1 Modern eBPF and Driver Options

Falco can capture syscall events via the **modern eBPF probe** on supported Linux kernels, or alternative drivers supported by the Falco release such as the kernel module or legacy eBPF. **Never assume** every cluster works out of the box with `modern_ebpf`: check kernel features, BPF permissions, node architecture, Linux distribution, runtime, sandbox configuration, and managed Kubernetes restrictions.

- Modern eBPF avoids building kernel modules per kernel version, yet still requires **kernel observation privileges**, resources, and compatibility.
- Kernel modules add requirements around module loading, kernel headers/build compatibility, and kernel protections (Secure Boot/lockdown).
- In managed/autopilot clusters, DaemonSets with host mounts or BPF privileges may be **disallowed**. Use platform-supported sensors/solutions rather than trying to bypass guardrails.
- Updates to Falco/drivers, rule engines, charts, and kernels require change management, regression testing, and rollback plans.

### 3.2 Why Is the Falco DaemonSet a Sensitive Workload?

To monitor Linux syscalls node-wide, the sensor typically requires kernel and system-metadata access exceeding that of an ordinary application Pod. Helm charts may declare `privileged`, host mounts, or Linux capabilities depending on driver and version. **Those privileges serve instrumentation—they do not make it safe for arbitrary workloads.**

Safeguards:

- Only platform/security admins install it into a dedicated namespace via approved Helm charts/images with pinned versions/digests.
- Inspect the effective rendered manifests after Helm templating, including ServiceAccount/RBAC, `hostPID`, `hostPath`, `securityContext`, requests/limits, tolerations, and `imagePullPolicy`.
- Restrict who can edit rule ConfigMaps or plugin configs; malicious rules or output leaks create risk.
- Monitor DaemonSet coverage by node/OS/arch and Ready status, not just total Pod count.
- Separate the `syscall sensor` from plugins/forwarders when required by architecture, and restrict egress to trusted collectors.
- Never grant Falco's SA `cluster-admin` just for metadata enrichment; use minimal required list/watch permissions.

### 3.3 Runtime Detection Does Not Turn Falco into an Admission Blocker

Falco normally **emits alerts** rather than blocking an `execve` already issued. Automated response systems (such as SOAR workflows or separate response tools) can isolate Pods or alter network policies, but that involves **stronger privileges and a separate workflow**. Never enable auto-delete/auto-quarantine in a lab without an owner, approved policy, guardrails, and rollback mechanisms.

## 4. Structure of Falco Rules

A rule describes an alert condition on the event stream:

```yaml
- rule: Lab Marker Shell In Container
  desc: Detect a deliberately marked shell process in a lab container.
  source: syscall
  condition: >
    evt.type in (execve, execveat) and evt.dir = < and
    container.id != host and
    proc.name = sh and
    proc.cmdline contains "falco-lab-marker"
  output: >
    FALCO_LAB_MARKER shell event=%evt.type
    process=%proc.name command=%proc.cmdline
    container_id=%container.id container_name=%container.name
  priority: NOTICE
  tags: [runtime, container, training, synthetic]
```

**Rule Properties:**

| Field | Role |
| --- | --- |
| `rule` | Unique name to locate and identify the rule in logs/alerts |
| `desc` | Describes objective, expected behavior, and scope |
| `condition` | Filter expression over events; must match real fields and source |
| `output` | Message with `%field` placeholders; avoid extracting secret values |
| `priority` | Severity such as `DEBUG`, `INFORMATIONAL`, `NOTICE`, `WARNING`, `ERROR`, `CRITICAL`, `ALERT`, `EMERGENCY` as supported |
| `tags` | Categorizes use case, team, framework, training, routing workflows |
| `enabled` (config-dependent) | Toggles rule per version/config; should not be used as a permanent bypass |
| `source` (when declared) | Specifies event source, e.g., `syscall`, when multiple sources exist |

Expression breakdown:

- `evt.type in (execve, execveat)`: observes program execution events from the relevant syscalls.
- `evt.dir = <`: selects the **exit event** direction in Falco's syscall event model; verify syntax/driver support per version.
- `container.id != host`: excludes events whose container ID is `host`. Does not guarantee all host processes are excluded if runtime metadata is inaccurate.
- `proc.name = sh`: narrows to the `sh` process name; other shells require separate matching if desired.
- `proc.cmdline contains "falco-lab-marker"`: matches only **a synthetic marker intentionally passed in the command**. This is an ultra-narrow filter for the lab, **not a production rule for detecting all unexpected shells**.
- `output` includes the `FALCO_LAB_MARKER` prefix to make test events easy to locate; in real environments command lines can contain credentials, so **do not log `%proc.cmdline` in production without proper data-masking and retention policies**.

Some Kubernetes fields like `k8s.ns.name` or `k8s.pod.name` only appear when the Falco version, container runtime, and enrichment/plugins permit. The demo rule **does not depend on those fields** in its condition; in real operations, add namespace conditions only after confirming the source and field names are populated.

### 4.1 Using Macros and Lists Across Multiple Rules

```yaml
- list: lab_shell_names
  items: [sh, bash]

- macro: lab_container_exec
  condition: evt.type in (execve, execveat) and evt.dir = < and container.id != host

- rule: Lab Shell Names Example
  desc: Example of list and macro composition; does not perform host writes.
  condition: lab_container_exec and proc.name in (lab_shell_names) and proc.cmdline contains "falco-lab-marker"
  output: "FALCO_LAB_MARKER process=%proc.name container=%container.id"
  priority: NOTICE
  tags: [training]
```

This is an **illustrative variant**—do not load it alongside the first rule unnecessarily, as two matching rules will emit two alerts for one event. Rules must be loaded in the order macros/lists are defined and aligned with the running Falco configuration.

### 4.2 Valid Syntax Does Not Equal Useful Alerts

A production-ready rule needs:

1. A clear detection hypothesis: what behavior violates the workload's policy?
2. A real event source and verified fields in the deployed Falco version.
3. Narrow scoping by container/namespace/image/workload identity when metadata is reliable.
4. A false-positive table (legitimate debug, health probes, init scripts, package managers).
5. Triage steps and a response owner.
6. Metrics for rule hit rate, missing data, event loss, and alert latency.
7. Positive/negative tests without risky mutations, plus regression tests across version/rule upgrades.

## 5. High-Value Runtime Signals in Containers/Kubernetes

| Behavior category | Defensive example to detect | Why worth observing | Warning against hasty conclusions |
| --- | --- | --- | --- |
| Unexpected shell | Shell launched in an app container meant to run only a web server | Could be out-of-process `kubectl exec` or an exploit spawning a process | Might be ticketed debugging |
| Unusual process | Package manager/compiler/netcat running in a minimal image | Workload deviates from baseline or tool appeared post-compromise | Might be approved init/maintenance |
| Write to critical path | Modifying binaries/configs/certificates inside container | Tampering, persistence, or config drift | Paths on overlayfs and writable mounts need classification |
| Credential access | Non-app process reading token/secret paths | Unauthorized credential access | Never log credential values inside the alert |
| Sensitive mount | Container opening Docker/runtime socket or host paths | Potential access to Engine/node privileges | Must know which mounts are approved |
| Network tooling | Unusual process launching a network client | Possible reconnaissance/lateral movement | Syscall/process events do not prove egress succeeded |
| Privilege operations | Process attempting privilege elevation or sensitive kernel ops | Misconfigured privileges or anomalous behavior | Events depend on fields, driver, and syscall coverage |
| Container escape indicators | Interacting with host namespaces, devices, or runtime paths | Potential node-level impact | Never claim escape occurred from a single alert |

In this document, the test example **only spawns a shell process with a synthetic marker**. Never try reading `/var/run/secrets/kubernetes.io/serviceaccount/token` or `/etc/shadow`, mounting `docker.sock`, opening a privileged shell, or sending data out to the Internet to prove detection.

## 6. Preparing the Lab Environment and Safeguards

### 6.1 Clear Division of Responsibilities

| Task | Who performs it | Scope |
| --- | --- | --- |
| Select test cluster and check node compatibility | Platform/SRE | Node/kernel/arch, managed-cluster restrictions |
| Install Falco/driver and approve host permissions | Platform security | Dedicated sensor namespace, pinned and reviewed chart/rules |
| Add synthetic marker rule | Falco maintainer via GitOps | Lab/staging only, with removal expiry |
| Create low-privilege lab Pod | Learner in an assigned namespace | Single namespace owned by the learner |
| View alerts | Learner with read-only access or SOC support | Lab-relevant events/alerts only; avoid dumping all logs |
| Evaluate/remove lab rule | Platform security | Remove synthetic rule, keep production ruleset intact |

**No approved sensor available?** You can still complete the rule reading, tabletop analysis, and authorized lab Pod creation. Record the detection result as **`NOT RUN / NO SENSOR`** or `INCONCLUSIVE`, never detection `PASS`. Do not install eBPF/kernel modules yourself or create `privileged` DaemonSets on shared clusters.

### 6.2 Mandatory Environment Prerequisites

- A lab Kubernetes cluster with Linux worker nodes, `kubectl`, and permission to create/delete your own namespace or a platform-assigned lab namespace.
- Falco running with a valid syscall source and driver on the **node where the Pod will run**.
- Platform team able to load the demo rule into Falco config for an approved window and grant log or SIEM read access for that rule's alerts.
- Kubernetes runtime policy permitting a non-root Pod with `allowPrivilegeEscalation: false`, `seccompProfile: RuntimeDefault`, `capabilities.drop: ["ALL"]`, and a `kubectl exec` into the **lab Pod**.
- No Secrets, service credentials, outbound network calls, or PVCs in the demo manifest.
- Never use a production workload to spawn synthetic processes; do not touch `kube-system`, sensitive workloads, or the Falco DaemonSet unless you are the owner.

### 6.3 Lab Data Model

| Value | Meaning | Risk |
| --- | --- | --- |
| Namespace `falco-runtime-lab` | Boundary for lab objects | Do not use if already owned by someone else |
| Pod `falco-marker-demo` | Low-privilege test workload | Shares no host/PVC/secrets |
| Container `observer` | Runs benign shell commands | Runs UID 10001 with demo image |
| Marker `falco-lab-marker` | Synthetic string in command line | Not a credential, holds no internal info |
| Rule name `Lab Marker Shell In Container` | Identifies the target observation event | Must not be mistaken for full production detection |
| Output prefix `FALCO_LAB_MARKER` | Filters test events | Does not represent real severity |

## 7. Loading and Verifying a Custom Rule Safely

The **lab rule in Section 4** is reviewed by the platform/security team and added to Falco's ruleset via the official mechanism (such as chart `customRules` or a GitOps-managed rules mount). Do not manually edit a rule file inside a production Pod or overwrite the default `falco_rules.yaml`.

### 7.1 Standard Pre-Enablement Procedure

1. **Verify engine/source:** syscall driver is healthy, and rule fields `evt.type`, `evt.dir`, `container.id`, `proc.name`, and `proc.cmdline` exist in the running version.
2. **Check syntax:** use validation commands or dry-run/CI ruleset checks **supported by that exact Falco version**, alongside default rules/macros if referenced.
3. **Review scope:** the rule matches only the synthetic marker; never enable a new rule printing `proc.cmdline` for every process cluster-wide.
4. **Version governance:** attach change ticket, reviewer, rules checksum/commit, config version, and owner responsible for removal.
5. **Verify successful load:** check startup/rule-reload logs for syntax errors, duplicate rule names, enabled/disabled status, and event pipeline status.
6. **Measure health:** DaemonSet/sensor ready on Linux nodes, driver attached, event/drop counters at available telemetry sources.
7. **Run positive/negative tests:** record timestamps, node, Pod UID, and SIEM alert with prefix `FALCO_LAB_MARKER`.
8. **Revoke:** remove/disable **only** the lab rule via GitOps, confirm the sensor stays healthy and production rules remain unchanged.

### 7.2 Notes on Falco/Helm Versions

Falco charts, container images, `customRules` placement, config paths, and CLI validation flags vary by version. Common values structure:

```yaml
# ILLUSTRATIVE STRUCTURE FOR customRules ONLY; platform owner must
# verify Helm chart values/schema for the exact version, do not apply blindly.
customRules:
  lab-synthetic-marker.yaml: |-
    - rule: Lab Marker Shell In Container
      desc: Detect deliberately marked shell process in a lab container.
      source: syscall
      condition: >
        evt.type in (execve, execveat) and evt.dir = < and
        container.id != host and proc.name = sh and
        proc.cmdline contains "falco-lab-marker"
      output: >
        FALCO_LAB_MARKER process=%proc.name
        container=%container.id cmd=%proc.cmdline
      priority: NOTICE
      tags: [training, synthetic]
```

This is a **values snippet** for discussion, not a Falco CRD for `kubectl apply`. Do not modify a Helm release for an exercise if you do not own sensor policy.

### 7.3 Why Not Filter by Namespace from the Start?

The demo rule uses a synthetic marker to minimize reliance on Kubernetes metadata. On some clusters, `k8s.ns.name` may be delayed, empty, or require enrichment. For long-term operations, add namespace/image/Pod conditions **only after verifying fields actually populate**. If a condition relies on missing metadata, the rule may **fail to match** and falsely reassure you that the Pod is safe.

In the lab, correlate alerts with **container ID/Pod/node/time**, not just the marker string. Another container intentionally using the same marker would also trigger the rule; that does not prove it came from the lab Pod.

## 8. Lab A — Inventorying the Falco Sensor and Event Source (Read-Only)

**Objective:** Determine where Falco is running, who owns it, which nodes are covered, and which logs contain test events. Do not read Secrets/ConfigMaps containing tokens, modify DaemonSets, or load kernel modules.

### 8.1 Confirm Cluster and Permissions

```bash
set -euo pipefail

kubectl config current-context

# Namespace name below is an EXAMPLE; replace with the namespace
# provided by the platform owner if the sensor is installed elsewhere.
SENSOR_NS="runtime-security"

kubectl auth can-i get daemonsets.apps -n "$SENSOR_NS"
kubectl auth can-i list pods -n "$SENSOR_NS"
kubectl auth can-i get pods/log -n "$SENSOR_NS"
```

These are RBAC queries. `yes` does not prove a Falco DaemonSet exists; `no` means the current identity lacks **read** permission, not that the cluster lacks a sensor. If `kubectl` reports lost connectivity/API unavailability, record `INCONCLUSIVE` and stop further steps.

### 8.2 Locate Running Sensors and Node Coverage

Once appropriate permissions are confirmed:

```bash
kubectl get nodes -o wide
kubectl -n "$SENSOR_NS" get daemonsets
kubectl -n "$SENSOR_NS" get pods -o wide
```

A DaemonSet showing `DESIRED=4 CURRENT=4 READY=4` indicates the controller has four Ready Pods within its scheduling scope; **it does not prove every Linux node is observed**. Check further:

- DaemonSet `nodeSelector`, tolerations, affinity, and OS/arch constraints.
- Linux worker nodes in protected node pools; Windows nodes require separate sensor mechanisms if applicable.
- Whether a Falco Pod actually runs on the **lab Pod's node**.
- Driver/startup logs for `BPF`, `kernel`, `container runtime`, or permission errors.
- Event drops and output delivery metrics; Ready alone does not prove end-to-end detection.

If your environment denies `get nodes`, ask the platform team for a **coverage report**; do not guess.

### 8.3 Record Evidence Table

| Attribute | Appropriate evidence | Conclusion |
| --- | --- | --- |
| Context | `kubectl config current-context` | Is this the authorized cluster? |
| Falco owner/namespace | GitOps or platform inventory | Who can modify rules/DaemonSet? |
| Sensor health | DaemonSet status + Pod status | Ready on which nodes? |
| Driver loaded | Sensor startup/health/metrics | Is the syscall source active? |
| Output pipeline | Log or SIEM test prefix | Can events be received from the right node? |
| Rule version | Ruleset commit/engine version from owner | Has the lab rule been loaded? |

**Precondition PASS** applies only when there is **an active sensor on the right node, the demo rule is loaded, and alert read access is granted**. If any of those three is missing, record **NOT READY/INCONCLUSIVE**, and never compensate by enabling `privileged` on an application Pod.

## 9. Lab B — Positive/Negative Testing with a Marker Shell

This lab creates a Pod with no host privileges, no Secret/PVC mounts, and no outbound network access. Two `kubectl exec` invocations run normal shell commands: **the first without the marker**, the second **with the synthetic marker**. The rule should fire only on the marked invocation. All steps apply only when the learner has authorization and the platform owner has installed Falco.

### 9.1 Create a Guarded Lab Namespace

```bash
set -euo pipefail

kubectl config current-context
LAB_NS="falco-runtime-lab"

if kubectl get namespace "$LAB_NS" >/dev/null 2>&1; then
  printf '%s\n' "STOP: namespace $LAB_NS already exists; verify owner" >&2
  exit 1
fi

kubectl create namespace "$LAB_NS"
kubectl label namespace "$LAB_NS" \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  --overwrite
```

**Do not run** on a shared cluster without permission to create your own namespace. If a pre-existing namespace was assigned by an admin for your lab, record its owner and **do not** delete a shared namespace during cleanup.

### 9.2 Simple, Non-Root Pod Without Sensitive Data

Create `falco-marker-demo.yaml` in **your own practice directory**, without writing extra files into the lesson directory:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: falco-marker-demo
  labels:
    app: falco-marker-demo
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: observer
      image: busybox:1.36.1
      command: ["/bin/sh", "-c", "sleep 1800"]
      resources:
        requests:
          cpu: "20m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

The manifest intentionally excludes `hostPID`, `hostPath`, `privileged`, Docker socket, token projection, or network ports. `busybox` uses a tag for lab convenience; production must pin a verified digest, scan, and follow admission image policies.

### 9.3 Verify Admission and Scheduling

```bash
# Server-side dry-run to confirm admission accepts the request.
kubectl create -n "$LAB_NS" \
  --dry-run=server -f falco-marker-demo.yaml -o name

# Only when dry-run PASSES and the namespace is authorized:
kubectl create -n "$LAB_NS" -f falco-marker-demo.yaml
kubectl wait -n "$LAB_NS" \
  --for=condition=Ready pod/falco-marker-demo --timeout=120s
kubectl get pod falco-marker-demo -n "$LAB_NS" -o wide
```

If rejected by image policy, RBAC, PSA, quota, or lack of node capacity, **do not relax policies** to force the lab to run. Document the reason and request platform assistance. `Ready` proves only that the Pod can run, **not** that Falco captured events.

### 9.4 Locate the Sensor on the Pod's Node

```bash
LAB_NODE="$(kubectl get pod falco-marker-demo -n "$LAB_NS" \
  -o jsonpath='{.spec.nodeName}')"
printf 'Lab node: %s\n' "$LAB_NODE"

# Set to the sensor namespace confirmed by the platform team.
SENSOR_NS="${SENSOR_NS:-runtime-security}"
kubectl -n "$SENSOR_NS" get pods -o wide
```

Select the **Falco sensor Pod running on that exact `LAB_NODE`** from the list above via verified owner/labels/DaemonSet. Never check logs of a random Falco Pod on a different node and conclude the rule failed to match. With centralized SIEM, filter by node, container ID, and corresponding time window.

Set `FALCO_POD` **to the observed sensor Pod name** (do not use the placeholder literally):

```bash
FALCO_POD="REPLACE_WITH_FALCO_POD_ON_LAB_NODE"
```

If no Falco Pod runs on that node or you lack permission to read logs, record **COVERAGE GAP/INCONCLUSIVE** and stop the assertion step. Verify the **container name** inside the Falco Pod before passing `-c falco` if it has multiple containers.

### 9.5 Negative Test — Normal Shell Without Marker

```bash
kubectl exec -n "$LAB_NS" pod/falco-marker-demo \
  -c observer -- sh -c 'printf "%s\n" normal-lab-check'
```

**Expected:** **`Lab Marker Shell In Container` does not emit a new alert**, because the command line lacks `falco-lab-marker`. Other production rules such as `Terminal shell in container` may still alert—**that is not a failure of the marker rule**. Mark a baseline timestamp/SIEM query before running the positive test, comparing only event counts for **the exact rule/prefix** within the negative window.

### 9.6 Positive Test — Shell Command with Synthetic Marker

```bash
kubectl exec -n "$LAB_NS" pod/falco-marker-demo \
  -c observer -- sh -c 'printf "%s\n" falco-lab-marker'
```

**Expected:** Within acceptable event/SIEM ingestion latency, a `FALCO_LAB_MARKER` alert appears with `proc.name=sh`, `cmdline` containing the marker, matching container ID for the lab Pod, and matching node/time. Because this is an authorized `kubectl exec` in the lab, the alert is **correct for the rule** while the action itself is **synthetic/authorized** and not a security incident.

### 9.7 Search Sensor Logs by Node (When Authorized)

```bash
# Only after FALCO_POD is verified from step 9.4;
# replace -c falco if the sensor container uses another name.
kubectl -n "$SENSOR_NS" logs "$FALCO_POD" \
  -c falco --since=5m --timestamps \
  | grep 'FALCO_LAB_MARKER'
```

If Falco sends alerts **exclusively via a sidecar/forwarder/SIEM**, they may not appear on stdout. Query the collector by prefix, time, node, and container ID; **do not** modify the Falco DaemonSet/output config for an exercise. If no alert appears, check in order: event source, rule load, driver health, Pod/node coverage, labels/metadata, event loss, output sink, and ingestion wait time.

### 9.8 Evidence Table and PASS Criteria

| Test | Expected | PASS when | INCONCLUSIVE when |
| --- | --- | --- | --- |
| Pod admission | ALLOW per policy | Server-side dry-run accepted | Rejected by RBAC/image policy/PSA |
| Sensor coverage | Falco on Pod's node | Healthy sensor and loaded rule | Node lacks sensor or missing permissions |
| Negative (normal marker) | No **new lab-rule alert** | Exact time window/event prefix compared | Cannot query logs or unsynchronized clocks |
| Positive (synthetic marker) | `FALCO_LAB_MARKER` alert | Matches process, container, time/node | Alert exists but cannot be proven from lab Pod |
| Infrastructure impact | No host/Pod privilege increase | No privileged/hostPath/secret, no network test | Forced to relax policy to run |

**Warning:** Never mark detection PASS simply because `kubectl exec` exited 0. Exit 0 proves the command ran, **not** that the sensor saw the event. Likewise, an old log prefix does not prove an event came from the new test; match timestamp and container ID.

### 9.9 Clean Up Only Resources You Own

```bash
# Verify context/namespace and list resources before deletion.
kubectl config current-context
kubectl get pod falco-marker-demo -n "$LAB_NS" -o wide

# Delete only the lab Pod created by the learner.
kubectl delete pod falco-marker-demo -n "$LAB_NS" --ignore-not-found

# Only if the namespace was created specifically in step 9.1 and holds no one else's resources:
kubectl delete namespace falco-runtime-lab
```

Never delete a shared platform-provided namespace, never run `kubectl delete pod --all -A`, and **never** delete the Falco/sensor DaemonSet to "clean up the lab." The platform owner should remove **only the marker rule** from the ruleset after the session, confirming the sensor remains healthy and production rules are intact.

## 10. Lab C — Tabletop: From an Alert to an Evidence-Backed Conclusion

This lab uses **synthetic alerts**, without spawning suspicious processes or accessing credentials. Suppose on the same day, the system receives two records:

```text
# Event A — SYNTHETIC data, not collected from a cluster.
time=2026-12-14T03:15:00Z
rule="Lab Marker Shell In Container"
priority=NOTICE
message="FALCO_LAB_MARKER shell event=execve process=sh command=sh -c 'printf falco-lab-marker'"
container.id="lab-container-id-example"
node="linux-worker-02"
k8s.namespace="falco-runtime-lab"
k8s.pod="falco-marker-demo"

# Event B — SYNTHETIC data, no real credentials.
time=2026-12-14T04:30:00Z
rule="Unexpected Shell In Production Container"
priority=WARNING
process="sh"
container.id="unknown-container-id"
node="linux-worker-03"
k8s.namespace="payments"
k8s.pod="payment-api-replica"
change.ticket="not-known"
```

### 10.1 Analyzing Event A

1. The learner has a ticket and `kubectl exec` log for the lab matching the time and Pod.
2. The event's prefix, process, container ID, and node match the test.
3. Decision: **detector test PASS; benign/authorized activity**. Do not open a security incident or quarantine the lab Pod as an attack.
4. Evidence stored: rule ID, revision, sensor status, context, Pod UID, node, UTC time, negative/positive results; no tokens stored.

### 10.2 Analyzing Event B

This is a signal worth investigating, **insufficient to declare compromise**:

1. Verify whether the event is real or simulated; confirm log source and reliability.
2. Check Pod owner, image digest, process tree, deployment change window, and `kubectl exec` identity from Kubernetes audit logs.
3. Inspect subsequent activity: descendant processes, mounts, file writes, outbound flows, cloud credential usage.
4. If abuse indicators appear, the incident commander decides containment per runbook; preserve evidence before cleanup.
5. If tied to a valid debug ticket, classify as **expected but noisy** or needing rule scoping; do not silently delete logs/rules.

### 10.3 Analyst Decision Table

| Question | Evidence to find | If missing |
| --- | --- | --- |
| Which node/Pod does the alert belong to? | Container ID → Pod UID → node → controller owner | `UNKNOWN`, do not guess from short name |
| Did the process execute? | Falco event, timestamp, executable/argv | Check sensor drops/field coverage |
| Who ran `kubectl exec`? | K8s API audit with user, verb, Pod, response code | Do not attribute perpetrator from Linux `user.name` |
| Is the workload allowed to run shells? | Service runbook, approved debug ticket, release notes | Escalate to owner; do not auto-mark benign |
| Signs of credential access? | Access signals in **metadata**, KMS/cloud audit, mounts review | Never read raw Secrets to "verify" |
| Lateral movement or unusual egress? | CNI flow logs, proxy/DNS logs, cloud audit | Assess coverage gaps |
| Should we isolate immediately? | Impact, data classification, ongoing harm, IR policy | Decision by incident commander |

**Lab C Output:** a triage ticket with verdict `EXPECTED_TEST / BENIGN_WITH_TICKET / SUSPICIOUS_NEEDS_INVESTIGATION / CONFIRMED_INCIDENT / INCONCLUSIVE` and links to evidence. Decisions must rest on facts; never declare Event B compromised from a single shell alone.

## 11. Correlating Falco with Kubernetes Audit and Application Logs

Falco observes **process/runtime behavior** on the node; Kubernetes API audit (when enabled) records **who called the API**, including actions like `create pods/exec`. Join these two sources using keys such as:

- UTC timestamps with known clock skew;
- cluster ID and node name;
- namespace, Pod name, **Pod UID**, and container ID;
- API user/impersonation identity and verb/subresource from audit;
- image digest, owner references, and GitOps revision;
- process name/command (with sensitive data filtered).

```mermaid
flowchart LR
    A["Kubernetes audit: caller + pods/exec"] --> C["Correlation by Pod UID + time"]
    B["Falco syscall: execve + process + container"] --> C
    D["GitOps: deployer + image digest"] --> C
    E["Runtime network + cloud audit"] --> C
    C --> F["Incident evidence with confidence"]
```

**Identity Distinction Examples:**

- Falco `user.name`/`user.uid` is typically the **process's Linux identity**, not the username of the API caller.
- Kubernetes audit `user.username` is the **API caller** per authentication/impersonation mechanisms. Account for proxies/controllers acting on behalf of users.
- If a Pod runs `runAsUser: 10001` and Falco reports UID 10001, that is **insufficient** to conclude a developer with UID 10001 ran the command.

If Kubernetes audit is disabled or omits subresource details, document the **attribution limitation**. Never fabricate a "plausible-looking" identity from a container name or Git repository owner.

### 11.1 Time Bucketing and Correlation

A single `kubectl exec` can produce multiple syscall events; an app action can spawn multiple child processes. Therefore:

- Use a time window wide enough to account for collector latency, without widening so far that unrelated events merge.
- Prefer Pod UID/container ID over Pod name alone (recreated Pods can reuse names).
- Retain event counts and dedup keys if using a SIEM.
- Never assume `1 alert = 1 user action` or `1 command = 1 syscall event`.
- Separate **event_time** from **ingestion_time** to measure lag and investigate offline collectors.

## 12. False Positives, False Negatives, and Tuning

### 12.1 From Alert to Decision

| Concept | Example | How to handle |
| --- | --- | --- |
| **True signal, benign action** | Authorized admin runs shell to debug | Link ticket; optionally narrow scope or adjust severity/routing |
| **Actionable true positive** | Shell in production app with no ticket and malicious indicators | Investigate/respond per runbook |
| **Policy false positive** | Rule flags an approved init shell as anomalous | Tune conditions accurately while keeping needed coverage |
| **False negative** | Risky process misses because rule checks only `sh` while it ran `bash` | Update detection hypothesis/tests after review |
| **Telemetry gap** | Node lacks sensor or metadata is empty | Fix coverage/driver/enrichment rather than blindly "tuning rules" |
| **Unknown** | Logs missing/delayed or unverifiable | Mark `INCONCLUSIVE` and escalate to owner |

The notion of **true/false positive** depends on how ground truth is defined. A rule may be technically accurate when catching `sh`, while incident triage classifies the activity as **benign**. Avoid equating "rule matched" with "attack occurred."

### 12.2 Tuning Principles

1. Start from the **application model**: does a normal web service ever launch a shell or compiler?
2. Scope by image digest, namespace/Pod/container, and process tree once enrichment fields are proven reliable.
3. Use **Falco macros/lists/exceptions** to describe permitted behavior instead of hardcoding hundreds of Pod names into expressions.
4. Every exception has an owner, rationale, expiry/review date, and regression test example.
5. Ensure negative tests still do not match and positive tests still match after every edit.
6. Handle `proc.cmdline` and `fd.name` carefully: they can carry tokens, sensitive filenames, or PII; limit logging and read access.
7. Measure alert volume, node coverage, event drops, field missing rates, and latency before/after tuning.
8. If a rule is too expensive, reduce high-cost computations and prefilter by event types; measure Falco CPU overhead.

### 12.3 Dangerous Ways to "Reduce Noise"

- Disabling **all** process execution rules because one app legitimately uses a shell.
- Excluding an entire production namespace without security review.
- Adding wildcard images/registries or role names to allowlists with no TTL.
- Enabling a rule on only one node and claiming cluster-wide coverage.
- Downgrading every `WARNING/CRITICAL` to `INFORMATIONAL` and disabling SIEM routing.
- Stripping critical output fields without keeping an alternate investigation path.

Tuning must preserve detection intent; if operations routinely require shells, the issue may lie in **operational/debugging practices**, not just Falco configuration.

## 13. Designing Actionable Alerts Without Leaking Data

A useful alert should contain:

| Component | Why needed | Privacy warning |
| --- | --- | --- |
| UTC timestamp & ingest time | Correlation and latency tracking | Avoid local times without timezone |
| Rule name/ID, version, priority | Look up detection hypothesis and handling | Priority does not replace investigation impact/severity |
| Cluster/node/namespace/Pod UID | Pinpoint exact origin | Do not use Pod name as sole key |
| Container ID + image digest | Verify runtime artifact | Pinned digest, not just mutable tag |
| Process & parent info | Understand process tree | `proc.cmdline` may contain secrets |
| User UID/ServiceAccount metadata | Separate Linux vs. K8s identities | Never infer API user from Linux UID |
| Relevant event fields | Why the rule matched | Never dump `/proc/<pid>/environ`, tokens, or raw payloads |
| Owner/team & runbook | Who must respond | Avoid auto-posting logs to public channels |
| Correlation ID + detector health | Debug telemetry gaps/dedup | Protect SIEM/access logs |

### 13.1 Falco Priority vs. Incident Severity

`priority: NOTICE` on the lab rule only reflects the level assigned inside the ruleset. During triage, incident severity also depends on asset criticality, credential access, network exposure, live findings, and owner context. A `sh` process in a test Pod may be normal; the same signal in a KMS-handling container accompanied by anomalous credential access paths may require urgent response.

### 13.2 Routing and Reliability

- Falco events can be shipped via stdout/log collectors or an organization-approved forwarder/integration (such as Falcosidekick in supported architectures).
- Ensure TLS/auth, network policies, retention, redaction, and restricted SIEM read permissions.
- When an output sink is unavailable, use metrics and buffering/retry mechanisms if supported; never assume every alert is durably saved forever.
- Protect rules/configs from unauthorized modification; log source changes and approvers.
- Define **detection SLOs** covering node coverage, drops, event→alert latency, alert delivery, and response time.

## 14. Incident Response Runbook for a Falco Runtime Alert

Scenario: Falco alerts on an unexpected shell in a payment-processing Pod while an unfamiliar network process is also detected within the same timeframe.

### 14.1 Decision Sequence

1. **Verify signal:** Which rule, which `syscall` source, which node sensor, and are driver/drops normal?
2. **Identify workload:** cluster, namespace, Pod UID, container ID, image digest, owner, ServiceAccount, node.
3. **Check legitimate activity:** were there GitOps deployment/rollout changes or an approved debug/exec ticket?
4. **Correlate evidence:** Kubernetes audit `pods/exec`, runtime process tree, network flows, DNS, cloud IAM/KMS, and registry audit.
5. **Assess risk:** Is there anomalous process/credential access/egress? Is sensitive data at risk of exposure?
6. **Controlled containment:** incident commander decides whether to restrict egress, revoke identity, isolate Pod/node, or pause rollout based on severity; preserve evidence.
7. **Remediate:** patch bug/vulnerability, replace image from trusted digest, revoke/rotate exposed Secrets/credentials, review RBAC/PSA/NetworkPolicy.
8. **Recover and monitor:** verify signed image/provenance, redeploy, run regression tests, verify Falco rules and signal health.
9. **Postmortem:** detection gaps, false positives/negatives, timeline, data exposure, owner, remediation deadlines.

**Never immediately delete a Pod or node upon seeing an alert** before assessing impact and forensic needs; conversely, never leave a workload suspected of active data exfiltration running indefinitely just to keep logs. Follow the organization's playbook and incident commander.

### 14.2 Do Not Equate Response with Detection

Falco alerts when an event matches a rule—it **does not** guarantee a syscall was blocked or a payload was prevented from leaving. If your organization uses an automated tool to quarantine Pods after a Falco alert, ensure you have:

- an explicit list of rules authorized for automated action and confidence thresholds;
- a minimal-privilege ServiceAccount, never blanket `cluster-admin`;
- dry-run mechanisms, approvals, and rate/namespace limits;
- safeguards against deleting critical Pods, honoring `PodDisruptionBudget`/SLOs;
- audit trails and rollback;
- evaluation of the risk that an attacker triggers spoofed alerts to cause a DoS via auto-response.

Lab markers **must never** be wired to automated Pod deletion outside the lab scope.

## 15. Detector Coverage and Reliability

Having Falco installed does not mean **every workload is monitored**. Measure three layers: **physical coverage** (which Linux nodes run the sensor/driver), **logical coverage** (whether rules, fields, exceptions, and enrichment are accurate), and **output coverage** (whether alerts reach collectors/on-call on time).

| SLI/SLO | How to measure | When degraded |
| --- | --- | --- |
| Node coverage | Required Linux nodes vs. nodes with healthy sensors | Review DaemonSet selectors, taints, OS/arch, managed nodes |
| Syscall drops | Driver/Falco counters per version | Investigate CPU, event volume, backpressure |
| Rule load success | Load/reload logs, ruleset hash, and enabled state | Never claim coverage if rules failed to load |
| Field enrichment | Share of events containing needed container/Pod identity | Inspect runtime metadata and plugins |
| Detection test rate | Marker test PASS on selected nodes | Trace source → rule → output path |
| Event-to-alert delay | UTC event time vs. alert/ingestion time | Check output, forwarding, buffering |
| Alert-to-analyst delay | Alert arriving at SIEM vs. on-call notification | Inspect routing/queues/dedup |
| Exception expiry | Time until rule exception revocation | Control exception debt |

Never claim a 100% SLO without measuring it. On managed nodes or sandboxed workloads, driver/kernel/namespace isolation can alter syscall visibility; document **evidence-backed coverage gaps** and add valid telemetry.

### 15.1 Troubleshooting Workflow When No Alert Appears

```mermaid
flowchart TD
    A["Authorized marker command executed"] --> B{"Did the process actually run in the Pod?"}
    B -- "No" --> C["Check RBAC/Pod Ready/exec"]
    B -- "Yes" --> D{"Is Falco on the exact node?"}
    D -- "No" --> E["Coverage gap"]
    D -- "Yes" --> F{"Are driver and rule healthy?"}
    F -- "No" --> G["Fix syscall source/rules/drop events"]
    F -- "Yes" --> H{"Do fields and conditions match?"}
    H -- "No" --> I["Inspect evt.dir, proc.name, cmdline, container.id"]
    H -- "Yes" --> J{"Did output reach the sink?"}
    J -- "No" --> K["Check collector/latency"]
    J -- "Yes" --> L["Correlate time + container ID + node"]
```

Falco does not dump every raw syscall event as a log by default; when no rule matches, nothing may appear. Use driver/health metrics, rule validation, and controlled tests to separate **no behavior occurred** from **behavior was not observed**.

## 16. Operating Falco Rules via GitOps/CI

Recommended workflow: **rule PR** → review detection hypothesis, privacy, and blast radius → syntax/field validation → positive/negative tests in staging → monitored rollout → observe noise/drops/latency → document rollback/tuning.

Every rule needs an owner, source (`syscall` or plugin), engine/driver/version requirements, rule ID, tags, severity, test cases, runbook, exception TTL, and evidence from a test environment.

### 16.1 Protecting Ruleset Modification Rights

1. Only platform/security owners may modify DaemonSet/Helm values/rules ConfigMaps and output pipelines.
2. GitOps PRs require review/commit history; never hot-edit rules to silence alerts.
3. Alert if rules are disabled, wildcard exceptions added, collector endpoints changed, or sensors lose coverage.
4. Never let developers freely edit namespace labels to bypass detection conditions.
5. After every Falco/kernel/container-runtime update, re-run positive/negative tests and measure performance.
6. Never attach auto-response to lab rules; production rules require dry-run, least privilege, and rollback.

### 16.2 Falco Complements, Never Replaces, Prevention

Continue enforcing signed images/provenance, vulnerability scans/SBOMs, Pod Security Admission, least-privilege Linux settings, seccomp/LSM, Kubernetes RBAC, restricted `pods/exec`, NetworkPolicy/egress controls, and credential protection. **Falco does not block syscalls by default**: if the detection pipeline fails, preventive layers must still limit damage.

## 17. Practical Troubleshooting

| Symptom | Possible cause | Safe way to check |
| --- | --- | --- |
| Falco Pod not Ready | Kernel, eBPF permissions, chart config, resource quota | Platform inspects DaemonSet events/driver logs; do not relax app permissions |
| Driver fails to attach | Kernel feature/lockdown, BPF permissions, managed-node policy | Health, driver compatibility, provider support |
| Rule YAML parse failure | Field/operator, undefined macro, version mismatch | Validate ruleset against the actual Falco version |
| Fails to catch marker | Command didn't trigger matching `execve`, rule unloaded, wrong node | Check process, driver, fields, and container ID |
| Missing Pod metadata | Enrichment delayed/unsupported | Correlate container ID to Pod UID via authorized sources |
| `kubectl exec` Forbidden | Missing `pods/exec` or blocked by admission | `INCONCLUSIVE`; do not request broad rights to force the test |
| No alert in Falco stdout, present in SIEM | Alerts sent through another forwarder | Check the exact output sink and time window |
| Old alerts mixed with new test | Query window too wide, not filtering event time | Filter by time/Pod UID/container ID |
| Multiple alerts for one command | Multiple syscalls/rules, forwarder retries | Dedup by ID/time/rule; do not delete raw data arbitrarily |
| Too many alerts | Broad rule or legitimate app uses shell | Scope by owner/workload with exception reviews |
| `proc.cmdline` is `<NA>` or truncated | Insufficient event capture/fields or redaction | Check field/driver; never fabricate argv |
| A node lacks Falco | Taint, selector, OS/arch, or unsupported driver | Coverage inventory, platform owner |
| High alert latency | Collector/forwarder backpressure | Compare event vs. ingestion timestamps and drop metrics |

### 17.1 Consistent Result Classification

| Case | Conclusion |
| --- | --- |
| Negative without marker has no lab alert; positive marker alerts on right container/time | **PASS detection test within lab scope** |
| Positive marker ran, healthy sensor, no alert past SLO | **FAIL detection test** |
| Pod failed to run or exec denied by RBAC | **INCONCLUSIVE for detection** |
| No sensor on the Pod's node | **FAIL coverage, INCONCLUSIVE detection test** |
| SIEM has marker alert but cannot prove it came from the new Pod/time | **INCONCLUSIVE attribution** |
| Another default rule reports shell during negative test | Not a FAIL for the marker rule; assess noise separately |
| Alert matches event but arrives past SLO | Detection may PASS, **latency SLO FAIL** |

## 18. Falco Runtime Monitoring Verification Checklist

### Platform and Driver

- [ ] Falco is platform-approved and deployed via verified chart/image/ruleset; never self-install host-privileged sensors on production.
- [ ] Syscall driver has health evidence matching kernel/arch and Falco version; host permissions reviewed.
- [ ] Coverage inventory lists node pools, Linux node counts, DaemonSet Ready status, selectors/taints, and exceptions.
- [ ] Sensor ServiceAccount/RBAC, `securityContext`, `hostPath`, network egress, and log delivery have owners.
- [ ] Metrics/alerts exist for driver failures, dropped events, reload failures, missing sensors, and output outages.

### Detection Rules

- [ ] Rule states detection hypothesis, source, fields, priority, tags, owner, and runbook.
- [ ] Field availability verified; does not depend on un-enriched Kubernetes metadata.
- [ ] Has positive/negative regression tests; rule is neither too noisy nor too narrow causing false negatives.
- [ ] Exceptions/allowlists have scope, ticket, TTL, and approver; never disable the entire ruleset.
- [ ] Does not leak Secrets, tokens, private keys, or PII via `proc.cmdline`/environment/debug outputs.
- [ ] Collector/SIEM has auth/TLS/retention/redaction and supports correlation by container/Pod/time.
- [ ] Ruleset and sensor changes are audited/GitOps-reviewed with rollback.

### Lab and End-to-End Verification

- [ ] Kubernetes context points to the **lab cluster**, namespace owned by the learner, production untouched.
- [ ] Falco sensor is **on the exact node** running the demo Pod; syscall source/rule is loaded.
- [ ] Pod has `runAsNonRoot`, seccomp, cap-drop, `allowPrivilegeEscalation: false`, token automount off; no `hostPath`/`privileged`.
- [ ] Negative `normal-lab-check` emits no **new marker-rule alert**.
- [ ] Positive `falco-lab-marker` produces an alert matching rule, container ID, node, event timestamp, and test window.
- [ ] Old logs or unmatched attribution are never counted as PASS.
- [ ] Evidence collected for drop metrics, delivery path, and missing metadata; knows when to record `INCONCLUSIVE`.
- [ ] Did not read real Secrets, mount Docker/CRI sockets, or run network scans/attacks in the lab.
- [ ] Cleaned up **only** Pods/namespaces you created; platform owner removes only the training rule afterward.

### Investigation and Response

- [ ] Alert triage reconciles Kubernetes audit, GitOps owner, cloud/network logs, and change tickets.
- [ ] Distinguishes Linux `user.name` from Kubernetes API caller identity.
- [ ] Workflow classifies benign debug, suspicious, incident, and unknown; alerts alone do not prove compromise.
- [ ] Incident runbook covers containment, forensic collection, credential rotation, image rebuild, SLO, and rollback.
- [ ] If response automation exists, its permissions are minimal and have passed dry-run/approval.

## 19. Self-Check Questions

1. What information does Falco provide that image scanning and signature verification do not?
2. How do the roles of driver, Falco rule engine, metadata enrichment, and output collector differ?
3. How does Falco's `syscall` event source differ from a Kubernetes audit event source?
4. Why might the Falco DaemonSet require kernel/host privileges, and who should manage them?
5. In the marker rule, what roles do `evt.type in (execve, execveat)` and `evt.dir = <` play?
6. Does `container.id != host` by itself prove an event belongs to the lab namespace?
7. Why is filtering `proc.cmdline contains "falco-lab-marker"` suitable for a lab but unable to replace a production rule?
8. How do you distinguish a ticketed `kubectl exec` from process execution via an exploit?
9. Why does Linux `user.name` not identify the Kubernetes API caller?
10. If a Pod runs without a Falco sensor on its node, how should "no alerts" be classified?
11. A rule loads successfully yet the SIEM receives no events—which layers should you inspect?
12. Why can command-line output expose credentials, and how do you reduce the risk?
13. Is a single shell alert enough to conclude container escape or data exfiltration?
14. Why must the negative test evaluate **only the marker rule** rather than all Falco alerts?
15. When an event arrives past SLO yet has accurate attribution, how do detection PASS and latency SLO differ?
16. If multiple alerts fire after one `kubectl exec`, what should you do to avoid duplicate triage?
17. Why should you avoid automatically deleting a production Pod whenever Falco detects a shell?
18. What must be re-verified after a Falco ruleset upgrade or Linux kernel update?

## Official References

- [Falco — Documentation](https://falco.org/docs/): Falco architecture, runtime security, and components.
- [Falco — Rules](https://falco.org/docs/concepts/rules/): conditions, outputs, fields, macros, lists, rule priorities, and tags.
- [Falco — Event sources](https://falco.org/docs/concepts/event-sources/): syscall and plugin sources.
- [Falco — Installation](https://falco.org/docs/getting-started/installation/): installation per environment, kernel, and driver compatibility.
- [Falco — Kernel event source](https://falco.org/docs/concepts/event-sources/kernel/): how kernel events are collected and driver options.
- [Falco Security — Helm charts](https://github.com/falcosecurity/charts): Helm chart, `customRules`, and version-specific values.
- [Falco — Rules repository](https://github.com/falcosecurity/rules): community rules for review; do not copy into production without validation.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): API auditing to help trace who called `pods/exec`.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted hardening levels.
- [Kubernetes — RBAC authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): `pods/exec`, `pods/log`, and API access controls.

**Version Note:** Falco, Helm charts, drivers, field names, Kubernetes enrichment, and output options can change across releases. Before production use, consult documentation for the **exact running Falco/cluster version**, sensor permissions, node/kernel support, and actual deployment status. Labs in this lesson are described using synthetic data; there is no requirement to deploy host-privileged sensors or simulate attacks on production clusters.

**Remember:** Falco detects **runtime behavior**; it does not block that behavior by default. A reliable alert must traverse the full chain **syscall/plugin event → driver → rule/fields → right node/container → collector/SIEM → triage**. Having zero alerts does not prove safety when coverage is lacking. Test with synthetic markers using both negative and positive cases, protect sensor privileges, maintain prevention through RBAC/Pod Security/seccomp/NetworkPolicy, and respond based on evidence.
