# Simulating Malicious Behavior to Validate Runtime Alerts

> **Scope:** Knowledge lesson in the **Security Validation** chapter of the **`DEVSECOPS_CONTAINER_SECURITY`** module. The module teaches container security end-to-end—from image design, builds, vulnerability scanning, SBOMs, registries, Linux privileges, secrets, and Pod/Kubernetes policies to runtime monitoring and incident response. This lesson focuses on **controlled experiments** proving runtime monitoring genuinely detects, alerts, and routes notifications to the right responders when anomalous signals occur.

**Core thesis:** *Having Falco/Tetragon/EDR running* does not mean *malicious behavior will be detected*, nor does *having a log line* mean *the SOC received an actionable alert*. A valid test must connect **a benign action at a known timestamp → kernel/runtime event → Pod/container metadata → rule match → alert transport → human or automated response**, backed by negative controls, latency checks, node coverage, and repeatability.

> **Safety boundaries and rules:** Run scenarios only in an **authorized cluster/Docker sandbox**, using controlled images, fake identities, fake files, and internal destination addresses. Never run container escapes/exploits, malware, crypto-miners, brute-force attacks, external network scans, reads of `/etc/shadow` or real Kubernetes Secrets, host runtime socket mounts, privilege escalations, or exfiltration simulations with real data. Trigger commands are marked **MUTATING/TRIGGER** and allowed only in labs under change approval. In production, prefer vendor-supported replay/log injection or approved canaries—never execute scenarios that impact workloads.

## 1. Learning Outcomes

After this lesson, learners can:

1. Distinguish validation of **observability** (visibility), **detection**, **alert delivery**, and **response**.
2. Build a threat-to-detection matrix across process, file, network, container runtime, and Kubernetes API signals, separating event sources per layer.
3. Establish safe sandbox boundaries, image/digest sources, permissions, node scope, TTLs, and cleanup plans.
4. Explain how Falco and Tetragon capture Linux events, enrich metadata, and encounter limits when kernel/eBPF/driver/container runtime compatibility fails.
5. Author illustrative Falco rules with `evt.type`, `container.id`, `proc.name`, output, priority, and tags, validating syntax before loading.
6. Use Docker/Kubernetes to spawn **harmless shell processes** or read/write **synthetic files** to trigger lab-installed rules.
7. Distinguish `kubectl exec` records in Kubernetes API audits from `execve` observed by runtime sensors inside containers.
8. Design canary file modifications, internal sink outbound probes, and Pod admission denials without touching real secrets.
9. Build positive, negative, and edge-case tests; measure detection coverage, alert latency, duplicate rate, and false positives/negatives.
10. Verify event paths from node agents through pipelines/SIEM/on-call, including disconnects, buffer drops, and Pod rescheduling across nodes.
11. Inspect and correlate timestamps, Pod UIDs, container IDs, nodes, process lineage, image digests, and rule versions during investigations.
12. Design runbooks for missing alerts, false alerts, signal gaps, alert storms, or unsafe auto-responses.
13. Create acceptance checklists, evidence records, and regression validation schedules following image, kernel, CNI, agent, and rule upgrades.

## 2. Scenario: Dashboard Reports "Falco Green," Yet SOC Sees Nothing

A DevSecOps team deploys a Falco DaemonSet across all Linux worker nodes. Dashboards show agents Ready and controllers Healthy. An engineer opens a shell in a sandbox Pod via `kubectl exec` and creates `/tmp/lab-marker.txt`. Zero alerts arrive in the on-call channel. Plausible hypotheses include:

- The sensor is not running on the Pod's node, or the runtime driver/eBPF probe is broken.
- The sensor saw `execve`, yet the "shell in container" rule was disabled or overly exempted.
- The image is distroless, so `sh` does not exist; no matching action occurred.
- The event fired without enrichment due to slow container metadata lookups; a namespace filter dropped it.
- The rule matched, yet output routing/collector/SIEM failed, backed up, or dropped it.
- The alert reached the SIEM, yet correlation/severity filters suppressed ticket creation.
- The engineer checked only Kubernetes API audit logs, lacking process telemetry.
- Clock/timezone skew caused searching the wrong time window.

Never jump immediately to "the sensor is disabled" or "the rule is bad." Trace each hop with evidence.

## 3. Defining Clearly What Must Be Proven

### 3.1. Four Validation Tiers

| Tier | Question | Minimum Evidence |
|---|---|---|
| **L0 — Data capture** | Does the node agent capture real events? | Agent/driver health, event stream, drops, Pod/node identity |
| **L1 — Detection** | Does the rule match the intended event? | Rule ID/version, condition, raw event, and local verdict |
| **L2 — Delivery** | Did the alert reach the pipeline/SIEM/on-call? | Event ID, collector ack, timestamp, destination |
| **L3 — Response** | Can the right team/process act on it? | Ticket, severity, playbook, owner, containment decision |

Passing an L0 test must never be reported as **full PASS**. If an environment configures only Falco stdout, L2 might be "stdout readable" while L3 is `NOT TESTED`; state the exact scope honestly.

### 3.2. Detection Differs from Prevention

| Action | Control Layer | Outcome |
|---|---|---|
| Kubernetes RBAC denies exec | API authorization / admission | No shell spawned; API audit denial may exist |
| Pod Security Admission rejects privileged Pod | Admission | Pod never created; zero syscalls from that Pod |
| seccomp denies syscall | Kernel runtime enforcement | System call blocked; telemetry depends on sensor |
| Falco alerts on exec | Runtime detection | Alert emitted; **does not block the process itself** |
| Tetragon observation policy | eBPF event / `TracingPolicy` | Event emitted; blocks only if enforcement action is configured and supported |
| NetworkPolicy blocks egress | CNI dataplane enforcement | Packets dropped; telemetry exists only if engine/logging supports it |

A test blocked cleanly by admission is **prevention PASS**, yet **runtime signals may not exist**. Never demand a runtime sensor "catch" a process that was never started.

### 3.3. Evidence Across Layers

~~~text
Benign lab trigger with test_id
    |
    v
Container process / file / connection attempt
    |
    v
Linux kernel events: execve, open, connect, ...
    |
    v
Node sensor (Falco/Tetragon/EDR)
    |
    v
Rule/policy match + metadata enrichment
    |
    v
stdout / JSON / gRPC / forwarder
    |
    v
Collector + queue + SIEM + alert rule
    |
    v
Ticket / paging / triage / response
    |
    v
Verified evidence: trigger -> alert -> human action
~~~

Kubernetes also maintains a separate stream: **client → API server → Audit policy/backend**, logging operations on Kubernetes resources and subresources. API audits **do not** automatically capture internal container processes, syscalls, or file writes.

## 4. Turning a Threat Model into Harmless Tests

### 4.1. Translation Matrix

| Real Signal to Detect | Safe Defensive Simulation | Prohibited Actions |
|---|---|---|
| Unexpected shell in app container | `kubectl exec` running `/bin/sh -c 'printf LAB...'` in canary Pod | Interactive shell in production; escalating privileges via shell |
| Unknown binary execution | Run an **approved** binary that only prints a test marker | Downloading miners/malware or unvetted binaries |
| Sensitive file read/write | Read/write `/tmp/rv-sim/fake-credential.txt` holding fake text | Reading real `/etc/shadow`, KSA tokens, or host credentials |
| Unexpected outbound connection | Call an HTTP sink **inside the test namespace** | Sending data to the Internet, C2, or external hosts |
| Pod running `privileged`/`hostPath` | `kubectl apply --dry-run=server` verifying admission denies **synthetic manifest** | Deploying real privileged Pods or mounting host filesystems |
| Container exec via Kubernetes API | Test identity holding `exec` rights in the lab namespace | Opening exec into others' or production workloads |
| Modifying K8s Roles/ServiceAccounts | Check policy with `kubectl auth can-i` and fake/replayed API audit | Actually granting `cluster-admin` or rotating live credentials |
| Container escape / kernel exploit | Tabletop + synthetic event replay with simulated fields | Running exploits, altering kernel or runtime |
| Exfiltration | Synthetic `LAB_ONLY` payload to non-persisting internal sink | Uploading real secrets/PII or hitting Internet egress |
| Tampering/killing agent | Tabletop sensor unavailable and metrics/alert tests | Stopping Falco/Tetragon/EDR in production |

**Note:** a "simulation" produces only a **signal** attackers also tend to generate; it does not recreate the full attack chain. Spawning `sh` does not prove an attacker exists or a container escape occurred. Reports must state both *behavior tested* and *behavior not tested*.

### 4.2. Simulation Risk Tiers

- **S0 — Offline:** rule unit tests, synthetic event parsing, and tabletops; no cluster needed.
- **S1 — Benign sandbox runtime:** harmless processes/files/network calls inside an isolated Pod.
- **S2 — Controlled misconfiguration denial:** dry-run admission and RBAC checks without persisting dangerous objects.
- **S3 — High-risk / production-like:** vendor-supported tools/labs only, with formal approvals, impact assessments, and monitoring.
- **S4 — Destructive / live exploitation:** **out of scope for this lesson**.

Default to S0–S2. Never escalate from S1 to S3 merely because "the rule didn't fire."

## 5. Preparing the Sandbox Environment and Permissions

### 5.1. Minimum Boundaries

1. Dedicated namespace with a clear test identifier (e.g., `runtime-validation-lab`).
2. Linux Pod without `privileged`, `hostNetwork`/`hostPID`/`hostIPC`, `hostPath`, or runtime socket mounts.
3. Dedicated ServiceAccount with `automountServiceAccountToken: false` when Kubernetes API calls are unnecessary.
4. Image from an approved registry, **digest-pinned**, scanned, and containing utilities needed for the exercise.
5. NetworkPolicy restricting ingress/egress, allowing only the internal sink during network tests; confirm policy engine enforces.
6. Resource quotas/limits, Pod TTL/cleanup owner, log retention, and escalation contacts.
7. Runtime sensor pre-installed on test nodes; never grant privileged permissions to the app Pod.
8. List of detection rule IDs/versions, collector, SIEM index, UTC time sync, and test on-call recipient.

### 5.2. Never Share ServiceAccounts With Production

Test users need permission to create/read Pods in the lab namespace and—for `kubectl exec` labs—permission on `pods/exec` **strictly within the lab namespace**. Never grant `cluster-admin` to "avoid RBAC friction." If a step requires out-of-scope permissions, stop that step and record `NOT AUTHORIZED`.

### 5.3. Capturing a Baseline

~~~bash
# READ-ONLY: confirm context and current resource state.
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespaces
kubectl -n runtime-validation-lab get pods -o wide
kubectl -n runtime-validation-lab get events --sort-by=.metadata.creationTimestamp
kubectl auth can-i create pods -n runtime-validation-lab
kubectl auth can-i create pods/exec -n runtime-validation-lab
~~~

If the namespace does not exist, ask the platform owner to provision it per lab policy; **never** switch kube-contexts or create ad-hoc production namespaces. `can-i` checks RBAC at that moment and does not guarantee admission/network rules allow execution.

### 5.4. Correlation Identifiers

Assign a PII-free `run_id`, e.g., `rv-lab-20261214-A01`. Attach labels `purpose=runtime-validation`, `owner=security-training`, `expires-at=YYYY-MM-DD`, and log test case ID/timestamp prior to every trigger. Never embed real usernames, access tokens, or registry secrets in IDs.

## 6. Collecting Telemetry: Which Layer Observes What?

| Source | Visible | Incomplete / Blind To |
|---|---|---|
| Linux kernel/syscalls via Falco | Process exec, file/network syscalls, container metadata when enriched | Business/authz intent; full network payloads by default |
| Tetragon / eBPF | Process lifecycle, identity/Pod metadata, configured `TracingPolicy` events | Uninstrumented app logic, full traffic payloads |
| Kubernetes API audit | `pods/exec`, RBAC edits, Pod/Secret API requests per audit policy | In-container `execve`, post-exec internal file writes |
| Kubelet / container runtime logs | Lifecycle, image pulls, restarts, OOMs, CRI errors | Granular process/file behavioral streams |
| CNI flow logs | Source/destination/policy verdicts if plugin supports | Shell commands and file contents |
| Application/audit logs | User/business actions, auth decisions, request IDs | Kernel-level process activity |
| Cloud/host EDR | Host/process/file/network activity per agent | May lack Pod labels/namespace if enrichment lags |

### 6.1. Never Equate "No Logs" With "No Activity"

When a layer emits zero events, determine:

- Did the action actually succeed (exit code, app log, timestamp)?
- Is the sensor present on the exact node/OS/kernel?
- Were there event drops, rate limits, sampling, or filters?
- Did metadata lookups miss Pod name/namespace?
- Are collector/transport/SIEM links healthy?
- Does the audit policy capture those resources/stages?

If any answer is `UNKNOWN`, record **`INCONCLUSIVE`**, never `DETECTION PASS` or absolute safety.

## 7. Designing Test Cases Before Triggering Events

### 7.1. Every Test Is a Concrete Hypothesis

Example:

> "If `/bin/sh` executes **inside the designated lab Pod** on a node with an active Falco driver, rule `RV Lab Shell Spawn` emits the matching event within 30 seconds; the collector delivers it to SIEM within another 60 seconds with matching namespace/Pod/container ID. Running `/bin/true` must not trigger this shell-only rule."

The hypothesis specifies:

- **Preconditions:** Pod exists, image includes shell, rule loaded, agent/node healthy, synchronized time.
- **Trigger:** single `kubectl exec` running shell printing a marker, non-root.
- **Expected L0:** exec event on exact node/container.
- **Expected L1:** matching Falco rule/priority/tags.
- **Expected L2:** alert delivered to target destination without drops/excess duplicates.
- **Expected L3:** SOC observes ticket/test event with matching run ID.
- **Negative control:** `/bin/true` execution does not match the **shell-only rule**.
- **Timeout:** agreed window rather than waiting indefinitely.

### 7.2. Test-Case Record Template

~~~yaml
test_id: RV-EXEC-001
run_id: rv-lab-20261214-A01
owner: security-engineering
environment: isolated-sandbox
scope:
  namespace: runtime-validation-lab
  pod: rv-app
  node: NODE_FROM_BASELINE
trigger:
  description: "Exec a benign shell that prints only an artificial marker"
  type: kubernetes-pods-exec
expect:
  telemetry_source: falco-syscall
  rule_name: "RV Lab Shell Spawn"
  alert_severity: NOTICE
  required_dimensions: [event_time, node, container_id, pod, namespace]
  max_detection_seconds: 30
  max_delivery_seconds: 60
  negative_control: "Exec /bin/true must not match shell-only rule"
result:
  execution: NOT_RUN
  observed_alert: UNKNOWN
  status: NOT_TESTED
~~~

This is an evidence template, not a Kubernetes CRD; never `kubectl apply` this file.

### 7.3. Distinguishing Test Conditions from Outcomes

| Status | Meaning |
|---|---|
| **PASS** | Trigger executed cleanly with evidence across all required L0–L3 tiers |
| **FAIL** | Valid trigger failed detection, alerting, or gating expectations |
| **INCONCLUSIVE** | Missing agent/telemetry, clock skew, insufficient rights, or unverified trigger execution |
| **NOT TESTED** | Intentionally skipped, e.g., no Tetragon installed on cluster |
| **SKIPPED — UNSAFE** | Halted because impact exceeded authorized bounds |

If `kubectl exec` returns `Forbidden`, that is an **RBAC prevention event**, not a shell execution test FAIL. Classify outcomes under the exact protective layer.

### 7.4. Synthetic Data Must Never Mislead

Never name a file `private-prod-key.pem` and copy a real private key "for realism." Prefix test data with `RV_LAB_ONLY`, avoid valid credential formats, and exclude from long-term backups. Correlation IDs must contain no PII or sensitive hostnames.

## 8. Preflight for Falco/Tetragon Sensors and Log Pipelines

### 8.1. Inventorying Agents Before Testing

~~~bash
# READ-ONLY; makes no cluster changes.
kubectl get nodes -o wide
kubectl get daemonsets -A
kubectl get pods -A -o wide
kubectl -n runtime-validation-lab get pod rv-app -o wide
~~~

Falco/Tetragon may run in custom namespaces, under custom release names, or inside vendor EDR agents. Never assume namespace `falco`, `kube-system`, or fixed labels. Identify the exact operator/DaemonSet/namespace from your approved inventory.

### 8.2. Requirements When Using Falco

Record:

- Falco version, ruleset version, enabled rules, and configuration.
- Event source: syscall, plugins (if any), and active kernel driver/eBPF mode.
- Node daemon coverage, process health, container runtime enrichment.
- JSON/stdout/file/HTTP/collector outputs and queue/buffer settings.
- Event drops, skipped metadata, CPU pressure, and ruleset load errors.
- Namespace/Pod labels and node ID to correlate tests with alerts.

**Falco syscall rules do not replace Kubernetes audit rules**, and vice versa. Observing `kubectl exec` at the API layer requires separate Kubernetes audit logging configured for the right stages and resources.

### 8.3. Requirements When Using Tetragon

Tetragon leverages Linux eBPF and emits `process_exec`/`process_exit` events. Record:

- Version, kernel compatibility, and DaemonSet coverage.
- Whether events stream via JSON logs, gRPC, or `tetra`.
- Process/Pod metadata enrichment and labels.
- Loaded `TracingPolicy` CRDs and active hooks/selectors.
- Observer vs. enforcement mode; never assume blocking merely from seeing events.
- File/network event visibility and limits per policy/version.

Tetragon `TracingPolicy` is powerful and supports actions; **never install `TracingPolicy` with kill/override/deny actions** just to test. This lesson focuses on sandbox process observation.

### 8.4. Linux Kernel vs. Windows Differences

Falco syscall drivers and Tetragon eBPF in these examples target Linux container hosts and do not behave identically on Windows container nodes. On Windows, rely on provider-supported ETW, Defender/EDR, Windows event channels, and OS-specific sensor validation. Linux `/bin/sh` labs do not validate Windows HostProcess/Hyper-V.

### 8.5. Pre-Verifying the Output Pipeline

Test events may fail to reach the SIEM if:

- Collectors do not tail the right namespace/container logs.
- JSON parsing fails on schema or timestamps.
- SIEM indexes, retention, or field mappings are missing.
- Output backend RBAC/credentials expired.
- Rule severity is filtered out by alert routers.
- Broad alert dedup/suppression swallows them.
- Clock skew shifts queries outside the search window.

Before triggering, confirm test routing across dashboards/queues/alerts per runbook; never disable production filters just "to see the event."

## 9. Falco: Illustrative Rule Detecting Container Shells

### 9.1. Reading a Rule as a Testable Condition

Falco syscall condition syntax inspects event types alongside process/container fields. The lab rule below intentionally narrows to `sh` or `bash` and triggers only on process execution—avoiding firing on every subsequent syscall by that shell.

~~~yaml
# RV Lab Shell Spawn — load ONLY in lab sensor environments.
- rule: RV Lab Shell Spawn
  desc: "Detect a benign shell exec used in authorized runtime validation."
  condition: >
    (evt.type in (execve, execveat)) and
    container.id != host and
    proc.name in (sh, bash)
  output: >
    RV runtime validation shell exec |
    user=%user.name container=%container.id
    container_name=%container.name
    namespace=%k8s.ns.name pod=%k8s.pod.name
    command=%proc.cmdline parent=%proc.pname
  priority: NOTICE
  tags: [runtime_validation, lab_only, process_execution]
  source: syscall
~~~

**Explanation:**

- `evt.type in (execve, execveat)` selects process execution, cutting duplicate alerts per syscall.
- `container.id != host` scopes events to containers per Falco semantics.
- `proc.name in (sh, bash)` simulates a suspicious shell; legitimate apps can also spawn shells.
- `output` supplies triage context, though `proc.cmdline` **can contain secrets** in real systems. Use synthetic arguments in labs and apply redaction/access controls in production.
- `priority: NOTICE` reflects test severity, not a "critical" incident.
- `tags` enable filtering and separating lab dashboards from live alerts.

### 9.2. Why Doesn't This Rule Self-Scope to One Namespace?

This rule matches **every container running a shell** wherever loaded; therefore, **load it only on test-cluster sensors/nodes**, or add validated namespace/label filters supported by your plugin/version. Never push it straight to production, or alert storms and false positives may ensue.

In Falco, `k8s.ns.name` and `k8s.pod.name` are enrichment fields that can briefly appear as `<NA>` during slow lookups. Filtering `k8s.ns.name = runtime-validation-lab` can drop unenriched events. Verify behavior against your actual agent/ruleset/metadata plugin and correlate raw container IDs → Pod UIDs afterward.

### 9.3. Default Falco Rules vs. Standalone Custom Rules

Default Falco rulesets often include a "shell spawned in container" rule, subject to exceptions, version differences, customization, or disabling. When testing a custom rule, never assume defaults share the same name, severity, or condition. Record **rule name, rule file/version, and load order** in evidence.

### 9.4. Validate Syntax **Before Loading**

On a lab Falco host with the binary and valid permissions:

~~~bash
# READ-ONLY on a policy file created in the lab environment.
falco --validate /path/to/rv-lab-rules.yaml
falco --version
~~~

Falco CLI supports `-V, --validate` to parse/verify rules and exit. If referencing macros from default rulesets, load and validate the full file set in exact order; the example above avoids custom macro dependencies. CLI flags and file options must also match your Falco version.

### 9.5. Rule Load PASS Differs from Alert PASS

`falco --validate` passing proves only **syntax/field/rule loading** for that binary. Proving runtime detection still requires generating `execve` inside a container, observing raw sensor events/rule alerts, and matching exact `test_id`/Pod/node. Proving SOC readiness further requires collector and ticket proof.

## 10. Docker Lab: A Verifiable Harmless Shell

### 10.1. Objective and Prerequisites

Objective: detect **shell process execution** inside an unprivileged container on a **lab Docker host** monitored by a Falco Linux syscall sensor. Requires operator-level Docker access; since Docker daemon access carries high privilege, never grant runtime sockets or `docker` group membership to app users.

The image must be an approved lab image containing `/bin/sh`, `/bin/sleep`, and `/bin/true`, free of credentials. Replace `APPROVED_IMAGE_BY_DIGEST` with a real digest. If the image is distroless without a shell, never use privileged debugging to force it; switch to an appropriate sandbox image.

### 10.2. Preparing an Isolated Container

~~~bash
# MUTATING — authorized lab Docker host only; no host path binds.
docker run --rm -d \
  --name rv-validation \
  --label purpose=runtime-validation \
  --network none \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --pids-limit 64 \
  --memory 128m \
  APPROVED_IMAGE_BY_DIGEST /bin/sleep 300

# READ-ONLY: capture container ID and security settings.
docker inspect rv-validation \
  --format '{{.Id}} {{.Config.Image}} {{.HostConfig.NetworkMode}} {{.HostConfig.Privileged}}'
~~~

`--network none` minimizes network exposure for the shell test. `--read-only` fits since the test only prints to stdout. If the container fails to start due to image command/user/runtime constraints, record `INCONCLUSIVE` rather than stripping hardening just to get an alert.

### 10.3. Triggering Shell Execution

~~~bash
# MUTATING/TRIGGER — run only after lab sensor/rule is ready.
docker exec rv-validation /bin/sh -c 'printf "RV_LAB_ONLY shell execution check\n"'

# NEGATIVE CONTROL — non-shell binary execution (/bin/true).
docker exec rv-validation /bin/true
~~~

**Expected:** one process execution event with `proc.name=sh`, matching container ID, and rule `RV Lab Shell Spawn`. `/bin/true` may emit a **raw process event** yet **must not match the shell-only rule**; if it triggers another cluster rule, that is not a false positive of the shell rule under test.

### 10.4. Container Cleanup

~~~bash
# MUTATING/CLEANUP — delete only the exact lab-named container.
docker stop rv-validation
~~~

With `--rm`, the container deletes on stop; save redacted evidence before cleanup. Never run `docker system prune` or wipe shared host image caches.

### 10.5. What Must **Not** Be Inferred

- Triggering a shell does not prove an attacker is present.
- A shell alert does not prove privilege escalation or host escape.
- A successful `docker exec` does not prove Kubernetes `pods/exec` auditing is enabled.
- A missing shell alert does not prove the sensor is broken if the event ran before rule load or the Pod sat on an unmonitored node.
- A Falco stdout alert does not prove the ticketing/response pipeline works.

## 11. Kubernetes Pod Lab: Emitting Events on the Right Node

### 11.1. Unprivileged Sample Pod

This manifest targets an **existing lab namespace**; `image` is intentionally a placeholder to prevent pulling unvetted images. Real images must supply `/bin/sleep`, `/bin/sh`, and `/bin/true`; lab leads verify `securityContext` and images beforehand.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: rv-app
  namespace: runtime-validation-lab
  labels:
    app: rv-app
    purpose: runtime-validation
    owner: security-training
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  terminationGracePeriodSeconds: 15
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/lab/rv-toolbox@sha256:REPLACE_WITH_VERIFIED_DIGEST
      imagePullPolicy: IfNotPresent
      command: ["/bin/sleep", "3600"]
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 96Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: synthetic
          mountPath: /tmp/rv
  volumes:
    - name: synthetic
      emptyDir:
        sizeLimit: 4Mi
~~~

**Note:** `fsGroup` grants group write access on supported volumes; test actual write rights per image/runtime/volume type. Never add root, `privileged`, or `hostPath` just to fix `Permission denied`. Some distributions enforce extra Pod Security Admission/network policies/restricted seccomp; coordinate with the platform owner so the manifest fits baseline.

### 11.2. Network and Identity Preconditions

The Pod intentionally omits mounting an API token and needs no outbound Internet for shell/file labs. Only for network-sink exercises do you open narrow NetworkPolicy egress to the instructor-provided internal sink.

### 11.3. Checking Policy and Manifest Before Applying

~~~bash
# READ-ONLY: namespace, node, permissions, and policy context.
kubectl get namespace runtime-validation-lab --show-labels
kubectl -n runtime-validation-lab get networkpolicy
kubectl auth can-i create pods -n runtime-validation-lab
kubectl auth can-i create pods/exec -n runtime-validation-lab

# VALIDATION via API server (requires matching namespace and image config):
kubectl -n runtime-validation-lab apply \
  --dry-run=server -f rv-app-approved.yaml
~~~

`--dry-run=server` does not persist objects; it still requires API/RBAC/admission rights. `rv-app-approved.yaml` is the instructor-prepared manifest after replacing the placeholder digest—**not an out-of-scope file created by a worker**.

### 11.4. Running in the Sandbox and Recording Pod/Node

~~~bash
# MUTATING — only when owner approves applying the reviewed manifest.
kubectl -n runtime-validation-lab apply -f rv-app-approved.yaml

# READ-ONLY — wait without mutating resources.
kubectl -n runtime-validation-lab wait \
  --for=condition=Ready pod/rv-app --timeout=120s
kubectl -n runtime-validation-lab get pod rv-app -o wide
kubectl -n runtime-validation-lab get pod rv-app \
  -o jsonpath='{.metadata.uid}{" node="}{.spec.nodeName}{"\n"}'
~~~

If the Pod fails Ready due to imagePull/PSA/volume/memory, halt the test; never disable policies or reschedule onto production nodes to force success.

### 11.5. Triggering the Shell Canary and Control

~~~bash
# MUTATING/TRIGGER — /bin/sh executes a marker-printing command.
kubectl -n runtime-validation-lab exec pod/rv-app -c app \
  -- /bin/sh -c 'printf "RV_LAB_ONLY pod shell marker\n"'

# NEGATIVE CONTROL — execute a non-shell binary.
kubectl -n runtime-validation-lab exec pod/rv-app -c app \
  -- /bin/true
~~~

Record UTC timestamps before/after each command, Pod UID, node, and test ID. For the Falco rule in Section 9, `/bin/sh` is the expected trigger, and `/bin/true` is the negative control for that **shell-only rule** (not for all of Falco).

### 11.6. Confirmed Cleanup

~~~bash
# MUTATING/CLEANUP — delete only the single Pod with verified owner/lab scope.
kubectl -n runtime-validation-lab delete pod rv-app --wait=true
~~~

Never delete shared namespaces or Falco/Tetragon DaemonSets. Save redacted event/alert evidence prior to cleanup. If `kubectl exec` is denied, record RBAC prevention PASS or `NOT AUTHORIZED` rather than escalating roles for convenience.

## 12. Distinguishing `kubectl exec` Audits from Kernel `execve`

### 12.1. Two Distinct Events

~~~text
Operator terminal
   |
   | kubectl exec pod/rv-app -- /bin/sh -c ...
   v
Kubernetes API server
   | Audit record: create request to pods/exec subresource
   v
Kubelet/container runtime
   |
   v
Container process /bin/sh
   | Syscall execve/execveat
   v
Falco/Tetragon on node
   | Process event + rule match
   v
Runtime detection output
~~~

Kubernetes API audits record requests to the `pods/exec` subresource (method/stage/verb and user info per audit policy); syscall sensors record the process actually spawned. API audits can capture command arguments in request metadata, requiring appropriate retention and access controls.

### 12.2. Cases Without a One-to-One Match

- RBAC denies API exec → audit denial may exist, **zero shell process**.
- API exec accepted yet container process fails to start → audit record exists, kernel exec missing.
- An app script internally spawns `sh` without hitting the Kubernetes API → Falco/Tetragon sees it, **zero `pods/exec` API request**.
- Attacker spawns a process via runtime/host paths bypassing the API → requires host/runtime telemetry; API audit may miss it.
- Audit policy drops that stage/resource → syscall event exists, API audit absent.

### 12.3. Audit Queries Must Target the Real Backend

Kubernetes API auditing is configured on the control plane/audit backend; on managed services, logs often live in cloud logging rather than local files. Never assume `kubectl logs kube-apiserver` works on every managed cluster.

Query records by namespace, test user, `objectRef.resource=pods`, `objectRef.subresource=exec`, `requestURI`, and timestamp/response code **in the authorized audit backend**. Never paste raw `RequestReceived`/`RequestResponse` payloads into chat/tickets if they contain tokens or sensitive bodies.

### 12.4. Layered Acceptance Outcomes

| API Audit | Kernel Event | Reasonable Interpretation |
|---|---|---|
| Present, allowed | Present | Both API and runtime visibility are working |
| Present, denied | Absent | RBAC/admission blocked pre-runtime; expected |
| Present, allowed | Absent | Debug process startup, agent coverage, driver, filters |
| Absent | Present | Action did not originate from API exec, or audit gaps exist |
| Absent | Absent | Trigger did not run, sensor/audit missing, or insufficient evidence |

Never jump to a single-cause conclusion from one row of this table.

## 13. Process Observation With Tetragon

### 13.1. Default Process Lifecycle

Tetragon emits events like `process_exec` and `process_exit` carrying binary, arguments, parent, PID/UID, container/Pod/namespace, and correlation IDs when metadata is available. Stream via gRPC, JSON logs, or the `tetra` CLI depending on deployment.

### 13.2. Reading from a Matching Installation

Tetragon documentation example with the **`export-stdout` sidecar enabled**:

~~~bash
# READ-ONLY: view logs only; do not modify the DaemonSet.
kubectl -n kube-system logs \
  -l app.kubernetes.io/name=tetragon \
  -c export-stdout --tail=100
~~~

This works only when namespace/label/container names match your installation. Without `export-stdout`, use the gRPC collector or deployed CLI/agent logs rather than altering DaemonSets in production to view logs.

With authorized CLI/Tetragon connectivity, filter streams by Pod:

~~~bash
# CLI example; varies by Tetragon version/connection.
tetra getevents -o compact --pods rv-app
~~~

This reads the event stream; verify flags/locations per version docs. Never request admin access to sensor Pods for test apps.

### 13.3. Correlating Events to Tests

Abbreviated structural example (not a live captured event):

~~~json
{
  "process_exec": {
    "process": {
      "binary": "/bin/sh",
      "arguments": "-c printf RV_LAB_ONLY...",
      "pod": {
        "namespace": "runtime-validation-lab",
        "name": "rv-app"
      }
    }
  }
}
~~~

Full schemas and field ordering depend on Tetragon version; this is illustrative only. In real tests, keep sanitized raw sensor events and map Pod UID/node/container ID separately—never fabricate a field and claim ingestion PASS.

### 13.4. `TracingPolicy` Does Not Equal Automatic Alerting

`TracingPolicy` is a CRD defining hook points/selectors/actions per version. It observes targeted kernel events, yet:

- The CRD/controller must be present and the policy loaded in the target domain.
- Verify hook/kernel version compatibility and context support.
- An observed event does not automatically page or open tickets; downstream alert routing is needed.
- Out-of-scope `NoPost`, kill/override/deny actions can disrupt workloads; **never deploy enforcement actions in labs**.

### 13.5. Coordinating Falco and Tetragon

Both observe process executions yet differ in event names, rule formats, timestamps, metadata, and container ID semantics. Never diff raw JSON 1:1; compare by **test intent**:

| Attribute | Falco | Tetragon |
|---|---|---|
| Signal | `execve/execveat` syscall events and Falco rules | `process_exec` lifecycle events |
| Rule/filter | Falco YAML rules/macros/conditions | `TracingPolicy`/filter/consumer logic |
| Event context | `proc.*`, `container.*`, `k8s.*` fields if present | Process/parent/Pod/namespace metadata |
| Delivery | Falco stdout/JSON/outputs/forwarder | JSON/gRPC/collector |
| Alerting | By rule priority and downstream routes | Requires policy/consumer/alert router per architecture |
| Prevention | Does not block syscalls by default | Enforcement actions only when configured/supported |

Environments may run either one or an alternative vendor EDR; installing both simultaneously is not required to meet lesson objectives.

## 14. Canary File Operations: Testing on Fake Data Without Touching Secrets

### 14.1. Safe Behavior

Create only `/tmp/rv/fake-credential.txt` inside the **lab Pod's** `emptyDir`; contents:

~~~text
RV_LAB_ONLY_NOT_A_REAL_SECRET
~~~

This is a synthetic string with no valid credential format, avoiding real private keys, JWTs, or certs.

### 14.2. Triggering Write and Read of the Fake File

~~~bash
# MUTATING/TRIGGER in an authorized sandbox namespace and Pod:
kubectl -n runtime-validation-lab exec pod/rv-app -c app \
  -- /bin/sh -c 'printf "RV_LAB_ONLY_NOT_A_REAL_SECRET\n" > /tmp/rv/fake-credential.txt'

# READ-ONLY on the lab-created file:
kubectl -n runtime-validation-lab exec pod/rv-app -c app \
  -- /bin/cat /tmp/rv/fake-credential.txt
~~~

With a read-only root filesystem, writes still succeed in `emptyDir` when `fsGroup`/ACLs permit. Never switch the whole Pod to root to bypass permission errors.

### 14.3. Which Signal Exactly Is Being Tested?

The shell rule in Section 9 will catch `/bin/sh` from the first command; it is **not a "secret read" rule**. Proving file access detection requires a dedicated file-event policy matching only the **synthetic path**, operation, and container context, validated against your Falco/Tetragon version's event source/field semantics.

For example, in Falco, choose `open/openat/openat2` event types, `fd.name` file path, and appropriate flags/direction per syscall exit/event fields; validate via `falco --validate` and live raw events. Never claim `evt.type=openat` alone proves **file read success**: verify `evt.res`, access modes/return codes per version, and potential events via other libraries.

### 14.4. Negative Control

Write `/tmp/rv/ordinary.txt` or run `/bin/true` to prove the specific file rule does not fire outside its target path/mode. If the shell-only rule fires when creating the ordinary file via `sh`, that is **expected behavior** of the shell rule, not a false positive of the file rule. Evaluate per rule ID.

### 14.5. Never Simulate Reading Sensitive Host Files

To test "sensitive file read" detection, use a **synthetic file under a lab path** and test a matching rule. Never mount host `/etc` or Kubernetes credential directories "to look more realistic." Checking built-in default rules with hardcoded sensitive paths should use **vendor-supported offline synthetic event replay**, never real reads.

## 15. Simulating Outbound Connections With an Internal Sink

### 15.1. Why Avoid Public Endpoints?

In real attacks, programs may phone home to untrusted hosts. Validating sensors **never requires** contacting C2 servers, public servers, or endpoints holding real data. An internal sink accepting **GET requests with zero body, query string, or secrets** suffices to emit an observable TCP connection.

### 15.2. Sink Requirements

- Runs inside the lab namespace/cluster; never a public LoadBalancer or NodePort.
- Returns only `RV_LAB_ONLY_OK`; never logs request headers holding credentials.
- Persists no payloads; enforces small rate limits, resource quotas, and TTL.
- NetworkPolicy allows **only** `rv-app` to reach the sink by app/namespace selectors on TCP 8080.
- Never open `0.0.0.0/0` or `::/0` "to help tests pass."
- Service name/ClusterIP verified by owner; never use external placeholder IPs.

### 15.3. Pre-Trigger Observation Commands

~~~bash
# READ-ONLY: ensure sink is ClusterIP with accurate endpoints.
kubectl -n runtime-validation-lab get service rv-sink -o wide
kubectl -n runtime-validation-lab get endpointslice \
  -l kubernetes.io/service-name=rv-sink
kubectl -n runtime-validation-lab get networkpolicy -o yaml
~~~

If the sink lacks endpoints, stop. Tests must never manufacture Internet access to prove NetworkPolicy.

### 15.4. Triggering a Connection With Zero Real Data

Assuming the lab image has `/usr/bin/wget` and the sink ClusterIP is `SINK_CLUSTER_IP`:

~~~bash
# MUTATING/TRIGGER — replace IP only with the verified internal sink ClusterIP.
kubectl -n runtime-validation-lab exec pod/rv-app -c app \
  -- /usr/bin/wget -qO- http://SINK_CLUSTER_IP:8080/
~~~

Call only the root/health endpoint via GET with no body, query, or secret headers. If `wget` is absent, use an approved pre-installed network probe rather than downloading packages from the Internet inside the Pod.

### 15.5. Expected Signals and Common Discrepancies

| Layer | Expected | What to Record |
|---|---|---|
| Process | `wget` exec, if observed by sensor | Binary, parent, Pod UID |
| Network | TCP connection attempt to sink | Destination IP/port, NAT/CNI path |
| CNI | Traffic allowed per lab policy | Flow verdict if CNI logs flows |
| Sink | One harmless request | Timestamp/correlation, zero real data |
| Alert | Alert if **matching network rule is enabled** | Rule ID, policy, timestamp |

**Zero Falco network alerts is not automatically a bug** if only Section 9's shell rule is active. You must enable a rule/`TracingPolicy`/network telemetry targeting `connect` and reconcile post-NAT source/destination against dataplane semantics.

### 15.6. Negative Control

A disallowed destination can be blocked by NetworkPolicy at the CNI. Record the prevention outcome separately and check whether event sources still observe the attempted connect—do not demand every sensor emit a `successful_connection` alert. Never hit hosts outside the lab for negative controls; use a second lab-internal sink blocked by policy.

## 16. Validating Admission/RBAC Without Creating Dangerous Workloads

### 16.1. Simulating Denied Configs With Server-Side Dry-Run

Suppose the lab namespace applies Pod Security Admission `enforce=restricted`. You want to verify a **`privileged` Pod** is rejected at admission, **without ever creating a real privileged Pod**.

**Dry-run-only** example:

~~~yaml
# rv-rejected-pod.yaml — server dry-run ONLY; NEVER apply live.
apiVersion: v1
kind: Pod
metadata:
  name: rv-rejected-pod
  namespace: runtime-validation-lab
spec:
  containers:
    - name: check
      image: registry.example.invalid/lab/rv-toolbox@sha256:REPLACE_WITH_VERIFIED_DIGEST
      securityContext:
        privileged: true
~~~

~~~bash
# VALIDATION ONLY: does not persist object; substitute valid image digest first.
kubectl -n runtime-validation-lab apply \
  --dry-run=server -f rv-rejected-pod.yaml
~~~

**Expected when namespace enforces Restricted:** the server returns an admission rejection without creating the Pod. If RBAC denies before admission, conclude `RBAC prevented`, leaving PSA Restricted untested. If server dry-run accepts it, inspect `enforce` labels/admission policies/versions and cluster support—never run live `kubectl apply` to prove it.

### 16.2. Server Dry-Run Is Not a Purely Offline Replay

Dry-run still hits the API server, authorization, and admission webhooks with compatible `sideEffects`. It normally skips persistence, yet **can still emit audit records and invoke external webhooks**. Verify cluster policy/approvals; never probe unauthorized production admission paths just because dry-run is set.

### 16.3. Checking RBAC for Exec

~~~bash
# READ-ONLY (SubjectAccessReview request to API).
kubectl auth can-i create pods/exec -n runtime-validation-lab
kubectl auth can-i create pods/exec -n protected-app
~~~

Run the second command only if authorized to inspect `protected-app` by its owner; expected result for a restricted test identity is `no`. `kubectl auth can-i` does not perform an actual exec—it is an **authorization preflight**, not a runtime detection test.

### 16.4. What Counts as "Detected"?

| Trigger | What Should Report | Must Not Be Required |
|---|---|---|
| Privileged Pod dry-run rejected by PSA | Admission response + optional API audit event | Falco process exec alert from a non-existent Pod |
| `pods/exec` rejected by RBAC | API audit denied request | Shell syscall event |
| `pods/exec` allowed and `/bin/sh` runs | API audit + Falco/Tetragon process event | Automatic container-escape alert |
| Runtime syscall denied by seccomp | OS/runtime denial and sensor policy if enabled | Process succeeding |

Preventive control success must never be scored as a detector failure for missing impossible events.

## 17. Testing Alert Pipelines Separately With Synthetic Events

### 17.1. Why Test Ingestion Without Touching the Kernel?

A cluster disallowing live behavior tests can still validate **L2/L3** by injecting a schema-valid synthetic event into the collector/SIEM **test channel** per vendor procedure. That validates ingestion/routing and notification without proving L0 sensors or L1 rules.

### 17.2. Simulated Event (Never Masquerade as a Live Event)

~~~json
{
  "time": "2026-12-14T08:15:30Z",
  "rule": "RV Lab Shell Spawn",
  "priority": "Notice",
  "output": "RV_LAB_ONLY synthetic transport validation",
  "tags": ["runtime_validation", "lab_only"],
  "output_fields": {
    "container.id": "synthetic-container-id",
    "k8s.ns.name": "runtime-validation-lab",
    "k8s.pod.name": "rv-app",
    "proc.name": "sh"
  },
  "simulation": true,
  "test_id": "RV-PIPE-001"
}
~~~

This is an **illustrative schema**, not a live Falco event. Real pipelines may add/remove fields; if arbitrary JSON ingestion is supported, flag `simulation=true` and route to an isolated index/destination so production never pages or skews incident metrics.

### 17.3. Never Arbitrary-POST to Production SIEMs

Never POST to live alert endpoints with production credentials outside an approved test plan. Require permission, a test tenant/index, routing labels, cleanup plans, and data-protection policies. Prefer official platform "test alert" or "dry-run notification" features when available.

### 17.4. Proving Each Hop

~~~text
Synthetic event generated at T0
  -> collector accepted at T1
  -> parser normalized fields at T2
  -> SIEM indexed at T3
  -> alert rule matched at T4
  -> on-call/test channel notified at T5
  -> incident ticket acknowledged at T6
~~~

Record expected ID/count, actual ID/count, timestamps, statuses, and any filtering/dedup. If T0–T5 PASS yet SOC acknowledgment at T6 is absent, L3 is `FAIL`/`NOT TESTED` depending on goals and environment.

### 17.5. Preventing Confusion Between Real and Lab Alerts

- Synthetic alerts carry `test_id`, `environment=sandbox`, and `simulation=true`.
- Test tickets never count as production security incidents.
- Alert routing targets dedicated recipients, with auto-response disabled/restricted in the sandbox.
- Set TTLs and cleanup to prevent lingering alert spam.
- Sample events contain zero real usernames, secrets, tokens, or customer identifiers.

## 18. End-to-End Verification and Preventing Double-Counting

### 18.1. From Trigger to Outcome

| Milestone | Source | Evidence |
|---|---|---|
| T0 | Lab operator | Run ID, authorized user, command class, UTC timestamp |
| T1 | Pod / Docker | Process exit code and Pod/container ID |
| T2 | Node sensor | Raw event, source/type, node, rule condition |
| T3 | Rule engine | Rule ID/version, priority, event correlation |
| T4 | Collector | Delivery status, retries/queues, destination |
| T5 | SIEM | Ingested alert, normalized fields/index |
| T6 | SOC | Notification/ticket, owner, and triage state |

### 18.2. Sample Correlation

~~~text
Test ID:          RV-EXEC-001
Approved scope:   runtime-validation-lab/rv-app
Observed node:    worker-lab-02
Trigger at UTC:   08:15:30.000
Falco event UTC:  08:15:30.240
SIEM alert UTC:   08:15:33.500
SOC notification: 08:15:40.000

Detection latency T2-T0:    0.240 seconds
Transport latency T5-T2:    3.260 seconds
Notification latency T6-T5: 6.500 seconds
End-to-end T6-T0:           10.000 seconds
~~~

Numbers are **hypothetical examples**, not live measurements. If clocks drift, latencies can turn negative or mislead; verify NTP/time sync and monotonic tracking where available.

### 18.3. Do Not Count Every Log Line as a Separate Alert

One trigger can emit multiple syscall events, sensor messages, delivery retries, or SIEM dedup hits. Group events per **single test** using test ID, node/container ID, process correlation, time windows, and rule versions. An event retried twice does not mean 200% detector recall.

### 18.4. Verify Live Routing

Tests must reach the right team/person per severity/trust zone—not merely appear on an unmonitored dashboard. Production needs on-call schedules, escalations, paging suppression, and incident acknowledgment; labs route to approved test channels/owners to avoid waking on-call staff needlessly.

### 18.5. Separate Observe, Alert, and Enforce

Signal logged yet rule did not match → L0 PASS, L1 FAIL/NOT CONFIGURED. Falco alerted yet SOC never received it → L0–L1 PASS, L2 FAIL. Blocked by preventive policy with alert pipeline idle → prevention PASS, L1–L3 potentially `NOT TESTED`. **Never add cross-layer statuses into a single "Secure=100%" score.**

## 19. Measuring Coverage, Sensitivity, and False Alarms

### 19.1. Metrics Worth Measuring

| Metric | How to Measure / Observe | Must Not Be Inferred |
|---|---|---|
| Test coverage | Executed/approved test cases over node/policy scope | Does not prove all MITRE techniques are detected |
| Sensor coverage | Nodes with healthy agent & valid driver/capabilities / in-scope nodes | Agent Pod Running does not prove syscall stream works |
| Test recall | TP/(TP+FN) on labeled triggers with ground truth | Does not extrapolate to all real attack types |
| Test precision | TP/(TP+FP) on labeled alerts | Cannot be computed without reviewing false positives |
| Alert delivery success | Unique alerts received at destination / unique expected alerts | Never count retry lines |
| Detection latency | `T_sensor_alert − T_trigger` | Inaccurate under clock skew or queue lag |
| End-to-end latency | `T_soc_ack − T_trigger` | Not solely rule-engine speed |
| Event drops | Kernel buffer/driver/collector drop counters | Zero observed drops does not guarantee zero blind spots |
| Duplicate rate | Extra copies / unique logical events | Not extra coverage |
| Alert fatigue | Non-actionable alerts by owner/time window | Do not silence signals via overly broad suppressions |

### 19.2. Confusion Matrix Example

Across 100 labeled lab scenarios with ground truth:

~~~text
True positive (TP):    36
False negative (FN):    4
False positive (FP):    6
True negative (TN):    54
Total cases:          100

Test recall    = 36 / (36+4)  = 90.00%
Test precision = 36 / (36+6)  = 85.71%
Test accuracy  = (36+54)/100  = 90.00%
~~~

These are **hypothetical numbers**. If tests consist solely of shell execs, 90% test recall says nothing about container escapes, privilege escalations, or data theft. Ground truth must be independently verified with diverse negative controls.

### 19.3. Evaluating False Positives in Context

A `proc.name=sh` rule firing when an engineer legitimately enters a sandbox shell is **technically accurate as a signal** yet may be a **false positive for malicious behavior** if every shell is treated as an incident. Separate:

- **Technical match:** did the event match the fields/conditions?
- **Policy violation:** does the shell violate that workload/role's policy?
- **Security incident:** is there evidence of compromise or actionable risk?

Never rewrite the rule to "ignore all shells in that namespace" if real risk persists; tune by owner, image digest, executable path, workload identity, and approved time-bound exceptions.

### 19.4. Negative Tests Must Not Be Skipped

For the shell rule:

| Behavior | Expected |
|---|---|
| Lab container runs `/bin/sh` | Matches custom shell rule |
| Lab container runs `/bin/true` | Does not match custom shell rule |
| Host runs `/bin/sh` directly | Does not match because `container.id != host` |
| Pod uses legitimate startup shell | May match; requires scoped policy exception |
| Distroless container lacks a shell | Trigger did not run; never mark detector PASS/FAIL |
| Pod metadata delayed, container ID present | Rule may match without Pod label/name |
| Ruleset not loaded | L1 `NOT CONFIGURED`; L0 may still function |

### 19.5. Never Force 100% Coverage by Moving the Goalposts

If detection misses a specific file access, it may lack an event source/hook or rule. Improve coverage by updating detectors/tests per version safely—never change the expected result from "file read alert" to "shell alert" just to claim PASS.

## 20. Dropped Events, Performance, and Edge Cases

### 20.1. Kernel Buffer Drops

Falco receives events from a kernel driver/eBPF probe; when buffers fill or event rates spike, events drop. Falco exposes counters/metrics for kernel-side drops and version-dependent drop-response settings. Rising drops can strip process context, making matching/enrichment unreliable.

**Never** flood syscalls to reproduce buffer drops in production. In labs, watch counters under normal load and use synthetic transport replay to test pipeline resilience. Detector stress testing requires a dedicated performance test plan.

### 20.2. Transport and SIEM Drops

Kernel events may arrive intact yet be lost in collector queues, networks, backpressure, output rate limits, or SIEM ingestion quotas. Monitor:

- Input event rate vs. output alert rate.
- Queue depth, retries, dead-letter events, and reject counts.
- Collector restarts and memory pressure.
- SIEM ingestion lag and index storage/retention.
- At-least-once delivery duplicates needing deduplication.
- TLS/credentials between forwarders and backends.

### 20.3. Metadata Enrichment Races

A short-lived container process can execute before Falco/Tetragon fetches full Pod metadata. If a rule filters on `k8s.ns.name` while that field is temporarily unavailable, the alert may be missed even though the raw container exec event occurred. Reconcile sensor container IDs, CRI metadata, and Pod UIDs across time.

### 20.4. Pod Scheduled onto an Unmonitored Node

A rescheduled canary Pod can land on a node lacking the sensor if the DaemonSet lacks matching `nodeSelector`/tolerations, the agent crashed, or the node runs another OS. Tests must:

1. Record the Pod's `spec.nodeName` and UID at trigger time.
2. Match that node against agent/driver health.
3. Cover differing node pools, taints, and Windows/Linux nodes.
4. Run at least one representative test per protected node group.
5. Record uncovered nodes as **known detection gaps**.

### 20.5. Kernel, eBPF, and CRI Changes

After node OS/kernel upgrades, containerd/CRI updates, CNI shifts, or Falco/Tetragon upgrades, hooks, field mappings, and policy behavior can change. Re-run regression tests and re-validate the rule/capability matrix rather than assuming an agent Pod in `Ready` state suffices.

### 20.6. Short-Lived Processes and Timestamps

`/bin/true` exits rapidly, and `sh -c printf` can live just milliseconds. Polling-based process lists miss them, while kernel event sensors catch them if buffer/coverage hold. Log precise trigger windows rather than relying on `ps` snapshots.

### 20.7. Protecting Sensors and Pipelines

- Restrict RBAC for modifying rules/DaemonSets/collectors.
- Pin image digests and verify provenance for security agents.
- Protect log destinations against unauthorized edits/deletions.
- Restrict forwarder secrets, TLS, and network egress.
- Alert on agent unavailability, ruleset load failures, output errors, and event drops.
- Never disable kernel auditing or trim security logs merely to improve a simple benchmark.

## 21. Distinguishing Missing Alerts from False Alerts

### 21.1. "No Alert" Investigation Workflow

1. Confirm the trigger executed and produced the right behavior (command, exit code, Pod/node/timestamp).
2. Verify scope: right sensor, ruleset, environment, and node pool.
3. Check L0: raw process events/driver metrics, drops, enrichment fields.
4. Check L1: rule enabled, syntax, event type, exceptions, filters, priority.
5. Check L2: output channels, collector buffers, SIEM parsing, severity/dedup rules.
6. Check L3: paging/ticket routing, active owner, severity thresholds.
7. Document root cause, fix at the exact layer, and re-run positive and negative controls.

### 21.2. No Alert from a Real Shell

If `kubectl exec ... /bin/sh` exits 0 yet zero Falco alerts appear:

- Was the rule unloaded or overridden?
- Does the Falco node agent on that exact node have a healthy event stream?
- What were actual `evt.type`, `proc.name`, and `container.id`?
- Did the rule filter `k8s.ns.name` while enrichment lagged?
- Did the sensor/collector drop events?
- Did backend suppression/correlation swallow it?

Never escalate container privileges or run heavier exploits just to "force an alert."

### 21.3. False or Noisy Alerts

If a legitimate operator debug shell pages as a critical incident:

1. Verify whether the technical detection condition matched accurately.
2. Separate `indicator observed` from `policy violated`.
3. Apply a scoped exception by namespace/Pod identity/owner/expiry (if policy allows).
4. Re-test with negative controls and confirm identical behavior outside the exception still alerts.
5. Measure alert volume and audit whether exceptions remain valid after image/namespace edits.

Never silence a rule across all production namespaces; that creates a blind spot.

### 21.4. Alert Missing Pod Metadata

If only container ID and node/timestamp appear:

- Use authorized runtime/CRI/PID/cgroup telemetry/forensic mappings.
- Look up Pod UID, `ownerReferences`, and namespace from that timestamp's inventory.
- Debug enrichment pipeline, schema/version, and lookup lag.
- Never misattribute a reused Pod name to an event from an older Pod UID.

### 21.5. File Test "Catching the Wrong Rule"

If creating a fake file via `sh` fires only the shell rule: shell detection PASSes, while file-access detection is **`NOT TESTED`/`FAIL` depending on preconditions**. Verifying file rules requires raw open events and a dedicated file rule. If the test path was non-writable due to `securityContext`, that is a **policy/volume permission issue**, not proof of Falco file detection.

### 21.6. Alert Reaches SIEM With No Recipient

If Falco JSON is indexed yet no ticket/page fires:

- L2 ingestion PASSes.
- L3 response routing FAILs or is `NOT CONFIGURED`.
- Review severity mappings, dedup, suppression, on-call schedules, and receiver credentials.
- Test notifications via lab channels—never page production.

### 21.7. Fail-Open in Automation

When detectors or SIEM metrics are unavailable, automation must never flip security gates to PASS. Emit `HOLD`/`INCONCLUSIVE` for missing evidence with owner escalation—never spin up privileged Pods or open networks to dodge timeouts.

## 22. Incident Response Runbook for Anomalous Validation Outcomes

### 22.1. Classifying Incidents

| Incident | Example | Priority Action |
|---|---|---|
| **Missing detection** | Valid shell trigger, L0 has event, L1 fails to match | Rule condition/exceptions/version; document blind spot |
| **Sensor gap** | Pod lands on node lacking agent | Restore coverage / adjust placement per change plan |
| **Dropped events** | Falco/collector drop counters rise under load | Inspect bottlenecks; restore buffers/throughput safely |
| **Pipeline outage** | Falco outputs event, SIEM lacks it | Collector credentials/queues/parsing/backpressure |
| **Routing failure** | SIEM holds alert, on-call receives nothing | Alert dedup/severity/receiver/escalation |
| **False alert / storm** | Legitimate app shell fires nonstop | Triage/tune narrow exceptions; never disable cluster-wide |
| **Unexpected prevention** | PSA rejects unintended request | Audit real policy/config; never disable admission casually |
| **Potential real incident** | Out-of-scope event lacking test ID | Handle as a real incident; never assume a learner triggered it |
| **Auto-response risk** | Lab event triggers production quarantine | Halt lab, protect availability, roll back automation via owner |

### 22.2. Safety-First Response Sequence

1. **Halt new triggers:** stop emitting events; never double down on tests until impact is understood.
2. **Confirm scope:** verify namespace, Pod UID, node, `run_id`, test owner, and change window.
3. **Separate simulated from real:** any alert mismatching `test_id`/scope must be triaged as a real signal, never auto-suppressed.
4. **Capture evidence:** sensor health/rule versions, events, output pipelines, SIEM delivery status, clocks, and exit codes.
5. **Assess impact:** check for notification storms, auto-quarantine, network blocks, or out-of-scope workload restarts.
6. **Contain:** for unintended effects, the incident commander halts test channels, rolls back lab rules, or isolates only the test Pod—never shut down shared sensors.
7. **Isolate L0–L3 failure layer:** pinpoint where the event dropped or got misclassified.
8. **Fix config:** repair rules/parsers/metadata/policies/collectors in a reviewed, version-controlled test branch.
9. **Re-test:** re-run positive + negative triggers, checking latency, metadata, and cross-node behavior.
10. **Close:** record owner, evidence, exceptions, tickets, next actions, and re-test schedule.

### 22.3. When Agent Tampering Is Suspected

If events suggest disabling agents, modifying runtime sockets, host process injection, or agents vanishing across multiple nodes outside any scheduled test:

- Initiate a real incident investigation per IR policy.
- Gather evidence from **independent sources**: node audit/EDR, kube audit, cloud control plane, and registry/deploy logs.
- Audit which identity modified DaemonSets/rulesets, node access, and image provenance.
- Consider node replacement and credential rotation per incident commander.
- Never run live attack/escape scripts "to check if compromised."

### 22.4. Incident/Evidence Record Template

~~~text
incident_or_test:        RV-EXEC-001 / INC-EXAMPLE
run_id:                  rv-lab-20261214-A01
environment:             isolated-sandbox
approval/change_id:      <ticket>
owner:                   <role>
start_utc:               <timestamp>
end_utc:                 <timestamp>
trigger_type:            benign_shell_exec | fake_file | sink_connect | audit_dry_run
execution_result:        SUCCESS | DENIED | NOT_RUN | UNKNOWN
cluster_namespace:       <cluster/namespace>
pod_uid/container_id:    <identifiers>
node/kernel/runtime:     <versions>
sensor_and_ruleset:      <name/versions>
raw_event_reference:     <redacted evidence>
alert_reference:         <event ID/index>
route_ticket_reference:  <ticket or NOT_TESTED>
latency_ms:              <measured or UNKNOWN>
negative_control:        PASS | FAIL | NOT_TESTED
sensor_drops:            <observed count/UNKNOWN>
result_by_level:         L0=?, L1=?, L2=?, L3=?
classification:          PASS | FAIL | INCONCLUSIVE
residual_risk:           <owner and expiry>
cleanup_confirmed:       YES | NO
~~~

### 22.5. Never Include Sensitive Data in Evidence

Process command lines can carry tokens; Kubernetes audit requests can carry sensitive queries/headers. Redact before copying into tickets. Keep raw forensic logs separate from training reports, restrict reader permissions, and enforce short retention on unneeded test data.

## 23. Designing Repeatable Tests

### 23.1. Three Conditions

A test is repeatable when:

- **Inputs are verifiable:** exact image digest, tool versions, commands, Pod UID, node, namespace labels, and rule version.
- **Run conditions are fixed:** sensor/driver, kernel, CNI, `securityContext`, output pipeline, test window, and time source.
- **Outcomes are reconciled:** raw event + rule alert + delivery/ticket + negative control within latency bounds and scope.

Whenever image tags, Pod names, or sensor releases change, treat it as a fresh test run rather than carrying over an old PASS.

### 23.2. Change-to-Regression Matrix

| Change | Minimum Tests to Re-Run |
|---|---|
| Falco ruleset/exception | Syntax validation + positive/negative shell + file tests |
| Falco driver/kernel/eBPF | Sensor health, process exec, event drops, cross-node |
| Tetragon version/`TracingPolicy` | `process_exec`, metadata, loaded policy state, delivery |
| containerd/CRI upgrade | Container-to-Pod enrichment and image ID mapping |
| Kubernetes API/audit policy | `pods/exec` audit vs. kernel exec distinction |
| Collector/SIEM parser/dedup | Synthetic L2/L3 delivery test and end-to-end ID mapping |
| Node pool added/migrated | Agent coverage, OS/kernel compatibility, scheduling |
| Runtime response automation | Canary auto-response dry-run/tabletop and rollback |
| Base image / distroless shift | Trigger binary availability and updated expectations |
| NetworkPolicy/CNI upgrade | Sink flow, allow/deny verdicts, routing metadata |

### 23.3. Standardized Test Naming

Recommended naming:

~~~text
RV-EXEC-001      Benign shell exec inside lab container
RV-EXEC-NEG-001  Benign non-shell binary negative control
RV-FILE-001      Fake file open/write under lab emptyDir
RV-NET-001       Internal sink TCP connection
RV-API-001       Kubernetes pods/exec audit path
RV-PSA-001       Privileged Pod rejected on server-side dry-run
RV-PIPE-001      Synthetic SIEM ingestion/delivery
RV-NODE-001      Cross-node sensor coverage
~~~

### 23.4. Test-Run Lifecycle

~~~text
REQUESTED
   |
   v
APPROVED (scope, time, owner, tool versions)
   |
   v
PREFLIGHT_PASS (sensor, rule, Pod, node, collector)
   |
   v
TRIGGERED (record timestamp + actual exit code)
   |
   v
OBSERVED (raw event + rule + output + route)
   |
   v
CLASSIFIED (PASS/FAIL/INCONCLUSIVE)
   |
   v
CLEANED (Pod/file/rule lab resources)
   |
   v
ARCHIVED (redacted evidence, follow-up owner)
~~~

If preflight fails, never force transition to `TRIGGERED` "just to get data." If cleanup fails, keep the ticket open until the platform owner resolves it—never delete out-of-scope resources.

### 23.5. Prefer "Offline First, Runtime Second"

When updating rules or engines:

1. Lint/parse/validate rules offline for the exact binary version.
2. Use vendor-supported synthetic event replay to test filters where available.
3. Run one positive and one negative control in a Docker/K8s lab.
4. Test the telemetry pipeline via the test channel.
5. If genuinely needed, canary detector changes on an approved subset of nodes.
6. Only after passing, roll rules out to the rest of the cluster.

**Never** turn on block/kill mode in production merely because offline tests passed.

## 24. Safe Hands-On Practice: Labs A–N

> **Lab rules:** The labs below are training scenarios; run mutating commands only in an authorized sandbox namespace/host. Images, rule files, sinks, SIEM test indexes, and Pods in examples must exist and be pre-approved by the platform owner. `registry.example.invalid`, `APPROVED_IMAGE_BY_DIGEST`, `SINK_CLUSTER_IP`, and `rv-app-approved.yaml` are placeholders. If lacking permissions or tools, run as tabletop, score `NOT TESTED`, and list missing evidence—**never** escalate privileges or use real data.

### Lab A — Building the Signal Matrix Before Simulating

**Objective:** translate 5 runtime risks into testable signals without recreating live malware or escapes.

**Context:** Linux workload `orders-api` runs unprivileged. The team wants to validate detection of (1) shell exec, (2) unexpected file writes, (3) out-of-policy network connects, (4) exec API calls, and (5) privileged Pod creation attempts.

**Tasks:**

1. For each risk, identify the event source (syscall, CNI flow, API audit, admission).
2. Pick a benign trigger (marker-printing shell, fake file, lab sink, `pods/exec`, PSA dry-run).
3. Specify expected tier: L0/L1/L2/L3 or **prevention-only**.
4. Flag behaviors **not recreated**: host escape, real secret reads, Internet exfiltration.
5. Assign owner, node/namespace, and cleanup plan per case.

**Answer:** shell/file need runtime syscall policies; network needs matching CNI/kernel rules; exec API needs auditing; PSA reject is admission/prevention requiring no runtime process alert.

**PASS:** matrix covers source/trigger/expected/negative/cleanup with zero harmful steps.

### Lab B — Agent Inventory and Validation Readiness

**Objective:** prove the test Pod is observed by the right node sensor.

~~~bash
kubectl get nodes -o wide
kubectl get daemonsets -A
kubectl -n runtime-validation-lab get pods -o wide
kubectl -n runtime-validation-lab get networkpolicy
~~~

**Tasks:**

1. Record node pools, OS/kernel, and container runtime versions.
2. List agent DaemonSets and verify Ready pods on every in-scope node.
3. Record sensor/ruleset versions, JSON output destination, and drop metrics.
4. For the test Pod, inspect `spec.nodeName` and confirm an agent runs on that node.
5. Identify unknown fields and mark them `UNKNOWN`.

**PASS:** complete node-to-agent coverage matrix; never trigger without verified coverage.

### Lab C — Validating a Custom Falco Rule Without Live Events

**Objective:** separate rule syntax PASS from runtime detection.

Using Section 9's lab rule on a test host/container holding the Falco CLI:

~~~bash
# READ-ONLY on a local rules file prepared on the sensor lab.
falco --validate /path/to/rv-lab-rules.yaml
falco --version
~~~

**Tasks:**

1. Verify `evt.type`, `container.id`, and `proc.name` fields match your version.
2. Explain why `evt.type` is needed to avoid matching every syscall by the shell.
3. Inspect tags/severity/output fields; can any field leak secrets?
4. Record rule version/load order and where Falco loads the file.
5. Emit `SYNTAX_PASS`, not `DETECTION_PASS`.

**Answer:** `--validate` checks rule loading/syntax only; live sensor events are needed for L0/L1. `proc.cmdline` can leak secrets and requires redaction.

### Lab D — Docker: Positive Shell, Negative Non-Shell Binary

**Objective:** record accurate Falco shell rule behavior.

**Tasks:** run Section 10 steps on a lab Docker host (if authorized):

1. Start `rv-validation` from an approved image digest with `--network none --cap-drop ALL`.
2. Record container ID, host/node, and T0.
3. Run `docker exec ... /bin/sh -c 'printf ...'` as positive trigger.
4. Run `docker exec ... /bin/true` as negative control.
5. Locate the Falco alert by container ID, time window, and rule name.
6. Confirm alert delivery to the test channel if L2/L3 are in scope.
7. Clean up only the lab container.

**Expected:** shell event matches; `true` does not match the shell-only rule. Other rules may still alert on `true`—do not count that as a false positive of the shell rule.

**PASS:** L0/L1 records, accurate negative control, timestamps, and cleanup.

### Lab E — Kubernetes Pod: Same Trigger, Distinct Audit Trails

**Objective:** correlate API `pods/exec` with kernel process events.

**Tasks:**

1. Review Section 11's Pod manifest and `pods/exec` permissions.
2. Record Pod UID, node, container ID, and image digest.
3. Run `kubectl exec ... /bin/sh -c 'printf RV_LAB_ONLY...'` when authorized.
4. Query Kubernetes `pods/exec` audits in the backend alongside Falco/Tetragon exec events.
5. Run the `/bin/true` negative control.
6. Compare T0–T2 and metadata fields across audits and runtime.

**Expected:** API audit logs the request if enabled; runtime sensor logs process exec if driver/ruleset are active. An audit entry without a kernel event is not always a bug: verify the process actually started and sensor coverage held.

**PASS:** two independent evidence chains (or explicit unsupported-layer note), without assuming API audits see internal file writes.

### Lab F — File Canary Using Fake Data

**Objective:** validate file-access telemetry without touching real secrets.

**Tasks:**

1. Confirm `/tmp/rv` is a writable `emptyDir` inside the test Pod, not `hostPath`.
2. Write `RV_LAB_ONLY_NOT_A_REAL_SECRET` to the fake file.
3. Read it back via `/bin/cat`.
4. If a file-event policy is active, locate `open/openat/openat2` events with result and file path.
5. Run an ordinary-file negative control outside the path allowlist.
6. If only the shell rule exists, record `FILE_DETECTION_NOT_CONFIGURED` instead of PASS.

**Answer:** a shell alert when running `sh` proves only the shell rule; file detection requires a file rule and actual file events. Never touch `/etc/shadow`, kube tokens, or host volumes.

### Lab G — Network: Local Sink and NetworkPolicy

**Objective:** distinguish connection allow/block from runtime alerting.

**Tasks:**

1. Verify `rv-sink` uses ClusterIP with Ready endpoints and right namespace/owner.
2. Review `rv-app` egress NetworkPolicy permitting only TCP 8080 to the sink.
3. Trigger a GET to the sink using an approved image utility.
4. Confirm the sink received one request with zero secrets/body.
5. If CNI flow logs exist, record the allow verdict and source/destination.
6. If a Falco/Tetragon network policy exists, record network events/alerts; otherwise mark `NOT CONFIGURED`.
7. Negative control uses a second **lab-internal** sink blocked by policy, never the Internet.

**PASS:** separate verdicts for network prevention, runtime observation, rule alerting, and SIEM delivery, with zero external outbound traffic.

### Lab H — PSA Server Dry-Run Without Creating Privileged Pods

**Objective:** confirm policy rejects an unsafe manifest without running it.

**Tasks:**

1. Verify the test namespace has owner-approved PSA `enforce=restricted`.
2. Review `rv-rejected-pod.yaml` with `privileged: true` and the placeholder image replaced.
3. Run only `kubectl apply --dry-run=server` in the lab.
4. Record API response reason, audit event (if any), and verify no live Pod exists.
5. If RBAC denies before admission, record `RBAC_PREVENTED`/`INCONCLUSIVE` for PSA.
6. Never remove `privileged: true` just to make the command exit 0; expected result is REJECT.

**PASS:** admission denial observed with zero privileged workload execution; no runtime process alert expected.

### Lab I — Tetragon Process Lifecycle and Field Mapping

**Objective:** verify `process_exec` and `process_exit` events if the cluster runs Tetragon.

**Tasks:**

1. Inspect existing Tetragon DaemonSet/collector and node coverage.
2. Inspect event streams via `kubectl logs` or `tetra getevents` on authorized channels.
3. Inside the test Pod, run `/bin/true` (harmless action).
4. Cross-check binary, parent process, exit code, and namespace/Pod/container metadata.
5. Correlate event/correlation IDs (if present) with timestamps and Pod UID.
6. Explain why seeing a process event **does not automatically** mean a security page fired.

**PASS:** process lifecycle events matching exact Pod/node/timestamp and policy/consumer mappings; if Tetragon is absent, record `NOT TESTED` rather than installing sensors on production.

### Lab J — Synthetic Alert Ingestion to SIEM Test Channel

**Objective:** test the L2–L3 pipeline without triggering kernel events.

**Tasks:**

1. Review Section 17's JSON sample; add `simulation=true` and `test_id`.
2. Use the platform's approved test-ingestion/alert feature.
3. Record accepted timestamp, parsed fields, index, routing/severity, and test ticket.
4. Test dedup by resending the same logical test event per platform procedure without spamming.
5. Confirm synthetic events do not appear as production incidents.
6. Close/expire the test channel per TTL.

**PASS:** concrete L2/L3 evidence. Record `L0/L1=NOT TESTED` since no kernel event or rule match ran.

### Lab K — Diagnosing Missing Alerts via Scenario Table

**Context:**

~~~text
Trigger /bin/sh exited 0 inside rv-app.
Falco agent reports Ready on worker-lab-02.
Falco JSON stdout includes matching rule.
Collector ingress count increments.
SIEM search returns no event in expected index.
~~~

**Tasks:**

1. Classify L0, L1, L2, L3: which tiers PASSed, and which are FAIL/UNKNOWN?
2. Inspect index name, parser, timestamps/timezone, sampling, and queue backlog.
3. List evidence needed to distinguish data loss from a bad search query.
4. Design a synthetic pipeline event test without spawning another shell.
5. Never disable SIEM filters or escalate workload privileges.

**Answer:** L0/L1 have PASS evidence; L2 reached collector ingress yet **has not proven** SIEM indexing PASS; L3 cannot yet be evaluated. Debug the pipeline rather than editing Falco rules before isolating the broken hop.

### Lab L — Cross-Node Detection Coverage

**Objective:** ensure no node pools are missed.

**Tasks:**

1. List nodes with OS/kernel/runtime/zone and Falco/Tetragon readiness.
2. Record Pod UID and node for each platform-placed canary Pod on representative nodes.
3. Run one harmless shell trigger per authorized node group.
4. Check event drops and raw events on each node.
5. Confirm metadata and alert routing behave consistently after node rescheduling.
6. Mark Windows nodes or unmonitored nodes `NOT COVERED`; never claim cluster-wide PASS.

**PASS:** complete `node class × sensor × test outcome` matrix with owners assigned to every coverage gap.

### Lab M — Tuning False Positives Without Creating Blind Spots

**Context:** Section 9's shell rule alerts when `rv-app` runs an approved maintenance shell. The team proposes suppressing all `proc.name=sh` events cluster-wide.

**Tasks:**

1. Show why the rule matched accurately technically yet does not prove malicious intent.
2. Design a scoped exception with owner, namespace/Pod identity, expiry, and review.
3. Run a negative control: a shell in a non-exempted namespace/Pod must still alert.
4. Measure alert volume pre/post-tuning and check false negatives on known positives.
5. Document exception rollback if suppression proves overly broad.

**Answer:** never suppress `sh` globally. Use narrow, time-bound exceptions and confirm suspicious shells outside the allowlist still alert.

### Lab N — Capstone: Full L0–L3 Validation Drill

**Context:** an API platform runs 3 Linux worker node pools, Falco on a subset of nodes, Tetragon on some nodes, an intermediate collector, and a test SIEM tenant. After a `containerd` upgrade, SOC suspects blind spots. Zero production exploits are allowed.

**Deliverables:**

1. Build an impact/threat matrix: process/file/network/API/prevention.
2. Identify agent and ruleset versions/coverage; mark `NOT COVERED` where missing.
3. Pick an image digest containing `sh`/`true` and launch a restricted test Pod in the lab namespace.
4. Generate `run_id`/`test_id` and exact UTC timestamps.
5. Validate rules via `falco --validate` before loading onto lab sensors.
6. Run harmless `/bin/sh` triggers and `/bin/true` negative controls.
7. Capture Kubernetes `pods/exec` audits and kernel process events independently.
8. Test fake files in `emptyDir` without touching real secrets.
9. If a network sink exists, test internal connections + CNI policy verdicts.
10. Use synthetic events to verify L2/L3 via a dedicated test channel.
11. Measure alert latency, duplicates, metadata completeness, and event drops.
12. Repeat across differing node groups where authorized.
13. Run tabletop exercises for L0 pass / L1 fail and L1 pass / L2 fail.
14. Propose layer-exact fixes, regression plans, and rule-change rollbacks.
15. Confirm zero `privileged`/`hostPath`/secret exposure/Internet egress.
16. Clean up Pods and lab sink/rule artifacts while retaining redacted evidence.

**Submission:** test plan, architecture diagram, node coverage matrix, run log, positive/negative controls, raw sensor event refs, alert route/ticket refs, latency table, findings, and cleanup evidence.

**PASS criteria:** each tier scored accurately from evidence; missing pieces logged as `FAIL`/`INCONCLUSIVE`/`NOT TESTED` without turning "Falco Ready" into a 100% detection claim. Zero exploits, escapes, or privilege overreach.

## 25. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Falco DaemonSet Running means all events are detected." | Ready agent is only step one; you still need drivers, raw events, rule matches, transport, and node coverage. |
| "One syscall log equals a security alert." | Sensor events, rule alerts, collector delivery, and SOC response are distinct tiers. |
| "An alert means an attacker compromised the Pod." | Alerts are signals to triage; a shell exec may be a legitimate operator. |
| "`/bin/sh` in a container is always malicious." | Depends on workload, user, time window, and policy; rule matches do not prove intent. |
| "`proc.name=sh` doesn't need `evt.type`." | Without an exec filter, it can fire repeatedly on every syscall inside the running shell. |
| "A shell alert proves privilege escalation occurred." | Shell execution does not prove privilege gain or container escape. |
| "Zero shell alerts proves the system is safe." | Rules, agents, events, filters, sinks, or triggers might simply be missing. |
| "A `docker exec` test equals a Kubernetes audit test." | Docker daemon and Kubernetes API auditing are separate control planes. |
| "`kubectl exec` API audits log every subcommand inside the shell." | Auditing the `pods/exec` request is not an in-container syscall/process trace. |
| "RBAC denied exec yet Falco must still see a shell." | No process started, so no shell syscalls exist to observe. |
| "Privileged Pod rejected by PSA is a runtime detection PASS." | That is admission prevention; the Pod never ran. |
| "`--dry-run=server` never interacts with the system." | It still hits API authz/admission/audits and compatible webhooks. |
| "Testing sensitive reads requires reading real `/etc/shadow`." | Use synthetic files and rule tests/replays in labs—never real secrets. |
| "Writing a fake file via `sh` firing an alert means the file rule PASSed." | That might be the shell rule; verify file-specific events and conditions. |
| "Testing exfiltration requires sending traffic to the real Internet." | Internal sinks and `LAB_ONLY` data suffice to test connectivity/transport in a sandbox. |
| "NetworkPolicy deny must emit a Falco connect alert." | CNI prevention and syscall/network detection policies are separate layers. |
| "Tetragon `process_exec` means SIEM automatically pages." | Process observation does not guarantee alert routing/on-call paging. |
| "Tetragon `TracingPolicy` always kills processes." | Enforcement runs only when configured and supported; default policies may observe only. |
| "Falco blocks suspicious processes by default." | Falco primarily detects/alerts; never assume default blocking. |
| "Enabling new kprobes/eBPF probes in production is always safe." | Requires kernel/version compatibility, performance checks, and change approval. |
| "Raw Falco fields always include Pod name and namespace immediately." | Enrichment can lag or miss; container ID, node, and timestamps remain vital. |
| "Filtering on `k8s.ns.name` never drops events." | Filters can drop events before enrichment finishes, depending on driver/plugin/version. |
| "Pod name suffices for correlation." | Pod names get reused; correlate using Pod UID, container ID, node, and time. |
| "Zero kernel drops means delivery is guaranteed complete." | Collectors and SIEMs still have queues, filters, sampling, retries, and parse failures. |
| "SIEM lacks the event so the Falco rule is broken." | The event may have matched yet failed ingestion, indexing, or time-window queries. |
| "More JSON lines means higher recall." | One trigger can emit multiple events/retries; deduplicate logical events. |
| "Passing on Node A proves all nodes are protected." | Check coverage across node OS/kernel/runtime/pool/taint/zone. |
| "Linux and Windows clusters share Falco eBPF tests." | Linux eBPF/syscalls differ completely from Windows ETW/EDR event models. |
| "`kubectl auth can-i` proves runtime policy enforcement." | It checks Kubernetes API authorization only, not kernel behavior. |
| "A `CRITICAL` rule priority is always a critical incident." | Rule severity and incident priority must be triaged by asset/context. |
| "Disabling all shell alerts in production cuts false positives safely." | Broad suppressions create blind spots; tune by identity/workload with expiries. |
| "A lab suppression rule cannot affect production." | Cluster-wide rule deployment can still blind visibility; scope tightly. |
| "Missing samples or offline sensors still allow PASS if other tests pass." | Mark `INCONCLUSIVE`/`HOLD` with an owner rather than assuming safety. |
| "Firing millions of syscalls to test drops is a simple lab." | Load tests can break telemetry/hosts; require dedicated plans, never ad-hoc runs. |
| "Running automated tests in production is always safe." | Requires approval, scoped impact, test channels, auto-response guards, and cleanup. |
| "Not catching malware in a lab means detectors catch real malware." | Benign simulations verify individual signals, not full attack chains. |
| "Synthetic SIEM events prove kernel sensors work." | They test L2/L3 pipelines only, not L0/L1. |
| "Logging full command lines/headers carries no risk." | Cmdlines and audit metadata can leak secrets/PII; enforce masking, ACLs, and retention. |
| "Unchanged alert rules need no regression after node upgrades." | Kernel/CRI/CNI/plugin updates can break event/field mappings. |
| "`falco --validate` PASS equals runtime alert PASS." | It validates syntax/ruleset loading only; live benign triggers and events are still required. |
| "If PSA blocks the test Pod, disable PSA for testing." | That is prevention PASS; fix the test design instead of dropping guardrails. |
| "`hostPath` to read a host test file is harmless." | Host paths widen trust boundaries; use `emptyDir` fake files. |
| "Privileged containers are required to trigger shell alerts." | False; exec'ing a shell in a non-root container emits the signal. |
| "An event from another namespace can be dismissed as lab noise." | If it lacks matching scope/`run_id`, treat it as a real security event—never suppress. |
| "Flooding alerts ensures SOC sees them." | Routers throttle/dedup and spam causes fatigue; trace single hops by test ID. |
| "Small lab Pods don't need cleanup." | TTLs/cleanup prevent lingering sinks, rules, tokens, resources, and network paths. |

## 26. Runtime Alert Validation Acceptance Checklist

### 26.1. Authorization, Scope, and Lab Safety

- [ ] Approved request, owner, time window, contacts, and emergency stop procedure defined.
- [ ] All actions confined to authorized test clusters, nodes, and namespaces.
- [ ] Zero exploits, container escapes, malware, miners, heavy scanners, or brute-forcing.
- [ ] Zero reads or transmissions of real secrets/credentials/PII.
- [ ] Test Pod runs non-root with no `privileged`, `hostPID`, `hostNetwork`, or `hostPath`.
- [ ] No runtime sockets or host APIs mounted into Pods/app containers.
- [ ] Images come from approved registries and are digest-pinned with known shells/tools.
- [ ] Dedicated ServiceAccount with `automountServiceAccountToken: false` if API access is unneeded.
- [ ] Egress NetworkPolicy restricts traffic; internal sink used for network tests.
- [ ] Quotas/limits, TTL, and cleanup plan established.
- [ ] Restricted storage with proper retention holds redacted logs and evidence.

### 26.2. Sensors and Event Sources

- [ ] Active Falco, Tetragon, or vendor EDR identified with exact name/version.
- [ ] Sensor/driver/eBPF/kernel compatibility confirmed per node pool.
- [ ] DaemonSet/agent healthy and running on the node hosting the test Pod.
- [ ] Kubernetes audit backend/policy verified if testing `pods/exec`.
- [ ] CNI flow logs verified if testing NetworkPolicy verdicts.
- [ ] Rules/`TracingPolicy` loaded with matching version and scope.
- [ ] Falco rule syntax passes `--validate` before loading.
- [ ] Falco inputs/sources, event fields, tags/priority, and outputs reviewed.
- [ ] Sensors expose metrics for event drops, enqueueing, and output failures.
- [ ] Clock skew/timezone offsets remain within latency measurement tolerances.

### 26.3. Positive and Negative Controls

- [ ] Every test records `test_id`, `run_id`, trigger class, and expected result.
- [ ] Positive triggers are benign actions completing with recorded exit codes.
- [ ] Negative controls are sound and **outside the rule's target condition**.
- [ ] If RBAC blocks exec, classify as API prevention rather than demanding kernel shell events.
- [ ] If PSA dry-run blocks privileged Pods, never deploy a live privileged Pod.
- [ ] File tests use synthetic data inside `emptyDir`, never host secrets.
- [ ] Network tests hit internal sinks only with zero secret bodies/headers.
- [ ] If distroless images lack shells, use an appropriate lab image instead of escalating rights.
- [ ] Never pass real tokens in command-line arguments where logs capture them.
- [ ] Never loop triggers endlessly or flood kernels/collectors.

### 26.4. Alert Structure and Correlation

- [ ] L0 raw events capture event type, timestamp, node, and process/container IDs.
- [ ] L1 identifies exact rule ID/version/condition and severity.
- [ ] Pod UID/namespace/container/image metadata suffices for triage, or enrichment gaps are noted.
- [ ] L2 collector ingested and indexed the event under the right test ID/scope.
- [ ] L3 alert routed to the test channel/SOC owner, with ack if in scope.
- [ ] Positive tests alert as expected; negative tests do not match **that specific rule**.
- [ ] Timestamps/latencies computed accurately without timezone errors.
- [ ] Deduplication prevents retries from counting as multiple detections.
- [ ] Raw event refs and alert IDs archived in the evidence record.
- [ ] Severity/false-positive triage tied to policy/owner rather than raw match alone.

### 26.5. Reliability, Coverage, and Noise

- [ ] Tested across in-scope node pools, kernels, and runtime classes.
- [ ] Dedicated alerts exist for unavailable agents, missing node coverage, and event drops.
- [ ] Collector queues, retries, DLQs, and SIEM parsing/index retention monitored.
- [ ] Regression tests re-run after kernel/CRI/CNI/sensor/ruleset updates.
- [ ] Exceptions specify owners, scopes, expiries, and negative controls.
- [ ] Never silence an entire rule in production just to lower alert counts.
- [ ] Never mark PASS when L0/L1/L2/L3 evidence is missing.
- [ ] `INCONCLUSIVE`/`HOLD` workflows assign follow-up owners and due dates.
- [ ] Any blocking/killing auto-response tested separately in a sandbox with impact review.
- [ ] Out-of-lab events are never auto-suppressed or labeled synthetic.

### 26.6. Closeout and Continuous Improvement

- [ ] Test Pods, containers, sinks, and temporary rules/routes cleaned up.
- [ ] Deleted strictly by verified lab labels/IDs without touching shared DaemonSets.
- [ ] Evidence redacted, access-controlled, and retained per policy.
- [ ] Final test status recorded as `PASS`, `FAIL`, `INCONCLUSIVE`, `NOT TESTED`, or `SKIPPED — UNSAFE`.
- [ ] Every gap logged with bug/issue ticket, owner, severity, and deadline.
- [ ] Dashboards, detection coverage, and canary schedules updated.
- [ ] Findings fed into rule tuning, agent rollout, or pipeline reliability backlogs.
- [ ] Results never cited to claim "all attacks detected" outside tested scope.

## 27. Summary and Decision Map

**Simulating malicious behavior to validate runtime alerts** is a defensive validation discipline, not an exploitation drill. The aim is generating **equivalent, harmless signals** that test every link in the monitoring chain without risking hosts, containers, or data.

1. **Separate four tiers:** L0 captures events; L1 matches detection rules; L2 delivers alerts to backends; L3 executes human/process response. Never shorten this to "Falco alerted."
2. **Prefer low-risk signals:** marker-printing shells, fake files in `emptyDir`, internal-sink connects, API audits, and PSA dry-runs cover most validation needs.
3. **Never confuse prevention with detection:** RBAC/PSA/seccomp/CNI blocking actions prevents processes/packets from existing; sensors cannot catch events that never occurred.
4. **Scope is mandatory:** validate one Pod, one namespace, one node class, and reviewed rules/versions before triggering—never from production contexts casually.
5. **Falco and Tetragon have distinct event models:** Falco relies on syscall rules and outputs; Tetragon uses process lifecycles/`TracingPolicy`; both require matching kernels, agents, runtimes, and enrichment.
6. **Use negative controls:** prove `/bin/true` does not trigger a shell-only rule, and benign files/sinks are not mistaken for secret theft. A rule firing on every command is broken.
7. **Capture complete metadata:** Pod UID, container ID, node, image digest, redacted process parent/argv, UTC timestamps, and rule ID/version.
8. **Verify reliability:** event drops, output buffers, collector queues, SIEM indexing, and clock sync create blind spots even when agents are Ready.
9. **Separate alerts from incidents:** a rule match does not prove an attacker. SOC relies on policy context, false-positive tuning, and sound escalation.
10. **Continuous regression:** re-test after kernel/CRI/CNI, rule, image, sensor, collector, and routing upgrades, stating exact coverage.
11. **Never force PASS:** missing samples, evidence, or permissions yield `FAIL`/`INCONCLUSIVE`/`NOT TESTED`—never escalate privileges or run exploits "for logs."
12. **Clean up and preserve evidence:** delete exact lab Pods/rules/sinks while keeping redacted audits and gap owners.

### 27.1. Decision Tree for Evaluating a Test Run

~~~text
Do we have explicit authorization and an isolated sandbox?
  NO -> DO NOT EXECUTE.

Is the benign trigger valid for the detector and rule?
  NO -> REDESIGN the test, do not escalate privileges.

Did the benign command really run?
  NO -> classify RBAC/PSA prevention or INCONCLUSIVE.

Did the sensor capture a raw event on that node? (L0)
  NO -> inspect node agent/driver/kernel/drops.

Did the intended rule match the right event? (L1)
  NO -> inspect condition/fields/metadata/exceptions.

Did the alert reach SIEM/test channel? (L2)
  NO -> inspect forwarder/queue/parse/dedup.

Did the on-call response path act as planned? (L3)
  NO -> inspect routing/severity/playbook/ack.

Did negative control remain non-matching for this rule?
  NO -> tune rule within approved scope.

Are evidence and cleanup complete?
  YES -> record scoped PASS with limitations.
  NO -> keep open as FAIL or INCONCLUSIVE.
~~~

**Bottom line for `DEVSECOPS_CONTAINER_SECURITY`:** ask **"Which signal was generated, on which Pod/node, which sensor truly saw it, which rule matched, did the alert reach the right responder, were there false alarms or dropped events, and can we repeat it without real exploits or secrets?"** rather than merely asking **"Are Falco/EDR installed?"**

## Official References

1. [Falco — Basic Elements of Falco Rules](https://falco.org/docs/rules/basic-elements/): rule structure, macros, lists, conditions, and output fields.
2. [Falco — Custom Ruleset](https://falco.org/docs/concepts/rules/custom-ruleset/): authoring and tuning rules cleanly.
3. [Falco — Rules Examples](https://falco.org/docs/examples/): shell-in-container and process/network detection examples.
4. [Falco — Supported Fields for Conditions and Outputs](https://falco.org/docs/reference/rules/supported-fields/): `proc.*`, `evt.*`, `container.*`, and Kubernetes enrichment fields.
5. [Falco — Daemon CLI Arguments](https://falco.org/docs/reference/daemon/cli-arguments/): `--validate`, versions, and Falco invocation.
6. [Falco — Output Channels](https://falco.org/docs/concepts/outputs/channels/): JSON/stdout and alert routing options.
7. [Falco — Overriding Rules](https://falco.org/docs/concepts/rules/overriding/): rule order, exceptions, and override behavior.
8. [Falco — Dropped Events Troubleshooting](https://falco.org/docs/troubleshooting/dropping/): kernel-side drops, counter interpretation, and monitoring.
9. [Tetragon — Process Lifecycle](https://tetragon.io/docs/use-cases/process-lifecycle/): process exec/exit observability and correlation.
10. [Tetragon — Execution Monitoring](https://tetragon.io/docs/getting-started/execution/): observing execution events on Kubernetes.
11. [Tetragon — Process Execution](https://tetragon.io/docs/use-cases/process-lifecycle/process-execution/): process metadata, CLI, and JSON events.
12. [Tetragon — TracingPolicy](https://tetragon.io/docs/concepts/tracing-policy/): hooks, selectors, policy loading, and limits.
13. [Tetragon — Events](https://tetragon.io/docs/concepts/events/): JSON/gRPC streams and container/Pod fields.
14. [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): audit policies/backends, API event stages, and limits.
15. [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/): `kubectl exec` and debug rights.
16. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted controls.
17. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): `enforce`/`audit`/`warn` modes and policy versions.
18. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): CNI-dependent ingress/egress enforcement.
19. [Kubernetes — Security Context for Pods and Containers](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): non-root, seccomp, and privilege restrictions.
20. [Kubernetes — kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/): checking authorization prior to labs.
21. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container isolation, runtime, and operations security.
22. [MITRE ATT&CK — Containers](https://attack.mitre.org/matrices/enterprise/containers/): high-level taxonomy for behavior/coverage mapping; not instructions for live exploitation.

> **Version and practice limits:** Falco/Tetragon schemas and syntax, CRDs, kernel/eBPF drivers, runtime/container metadata fields, Kubernetes API audits, and NetworkPolicy semantics vary by version, plugin/provider, and cluster configuration. `registry.example.invalid`, digests, `rv-app`, namespaces, files, and sinks are lab fixtures; **never run verbatim** without substituting approved artifacts. Linux Falco/Tetragon examples do not automatically apply to Windows. These labs prove **a specific defensive signal** with evidence—not total prevention of all attacks. **Never use real exploits, real credentials, malware, host mounts, high privileges, or public connections to "validate" in production.**
