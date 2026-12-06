# Collecting Logs, Events, Manifests, and Change Timestamps to Reproduce Failures

## 1. Goal: Turn a Transient Incident into Verifiable Evidence

In Kubernetes, Pods can be recreated, rescheduled onto different nodes, restarted, or vanish after a rollout. Inspecting only live state can leave zero obvious trace of an incident from minutes earlier. For example, Deployment `checkout` updates its image, new Pods repeatedly restart, and then HPA scales replicas up. By the time an engineer opens a terminal, the failing Pods have already been replaced and `kubectl get pods` displays only healthy Pods.

To troubleshoot workloads safely, collect and correlate **four types of evidence**:

1. **Logs:** What did the application/container process actually do and what errors did it return?
2. **Events:** Which actions, conditions, or failures did Kubernetes record across the object lifecycle?
3. **Manifests and object status:** What does the system *desire* (`spec`), what has it *observed* (`status`), and how are related resources configured?
4. **Change timestamps:** When did symptoms begin, and which image, ConfigMap, Secret, replica, policy, node, or dependency change preceded them?

Combining these four layers yields a testable hypothesis, a controlled reproduction scenario, and proof that a fix genuinely addresses the root cause.

**Learning outcomes:** After this lesson, you can capture evidence promptly, distinguish `current` and `previous` container logs, read Events in context, cross-reference `spec/status` and rollout history, normalize timelines to UTC, document reproduction steps with explicit preconditions, and avoid leaking sensitive data when sharing incident records.

## 2. Four Complementary Sources of Evidence

| Source | Best Answers | Limitations to Remember |
| --- | --- | --- |
| **Container logs** | What error did the app report, and during which request/operation? | May rotate or disappear after Pod deletion; app logs alone do not explain scheduling |
| **Kubernetes Events** | What did the scheduler, kubelet, or controllers record? | Not a complete audit trail; Events can be aggregated, updated, or expire |
| **Manifest + object status** | What is the desired config and the state currently reported by the API Server? | Current live manifest does not automatically prove what was applied at failure time |
| **Change timeline** | Which changes coincided with symptom onset? | Temporal correlation alone does not prove causality |

Example:

| Evidence | Finding |
| --- | --- |
| Previous container logs | `ERROR: required setting PAYMENT_ENDPOINT is empty` |
| Pod Events | `BackOff restarting failed container` |
| Deployment/Pod spec | Container image just changed to `checkout:1.8.4` without the required setting |
| Rollout timeline | New ReplicaSet appeared two minutes before 5xx errors spiked |

From this, you can hypothesize: *the new version requires an undeclared configuration variable*. Validate in staging with the verified image/config before asserting root cause.

### 2.1. Investigation Flow

```mermaid
flowchart TD
  A["Detect error or SLO drop"] --> B["Identify cluster, namespace,<br/>workload, time window"]
  B --> C["Capture current / previous logs"]
  B --> D["Capture Pod / workload Events"]
  B --> E["Capture manifest, spec/status,<br/>ReplicaSet, and dependencies"]
  C --> F["Normalize UTC timestamps + Pod UID"]
  D --> F
  E --> F
  F --> G["Correlate rollout, GitOps,<br/>audit logs, and infra changes"]
  G --> H["Hypothesis and reproduction conditions"]
  H --> I["Controlled reproduction in lab/staging"]
  I --> J["Fix root cause; verify with<br/>logs, events, status, and metrics"]
```

No single source of evidence suffices on its own. For example, `BackOff` merely shows kubelet is retrying container restarts, while the root cause may lie in app logs, images, volumes, probes, or dependencies.

## 3. Scoping the Incident Before Collecting

### 3.1. Confirm the Exact Cluster Context

The commands below illustrate a Deployment `checkout` in namespace `shop-prod`. Substitute real system names and verify permissions before running:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get namespace shop-prod
kubectl -n shop-prod get deployment checkout -o wide
kubectl -n shop-prod get pods -l app=checkout -o wide
```

Record at least: **cluster/context, namespace, workload, Pod name, Pod UID, node, image/version, and time window**. Multiple clusters often share identical namespaces and Deployment names; omitting the cluster risks misattributing evidence.

Pod names can change after rollouts, whereas **`metadata.uid`** uniquely identifies a specific Pod incarnation. ReplicaSets and Deployments have their own UIDs too. Never rely solely on Pod name to link older archived Events or logs to a current Pod after recreation.

### 3.2. Record Timestamps and Impact

Record start/recovery timestamps in UTC (ISO 8601 or RFC 3339) and symptom classification:

- Is it `CrashLoopBackOff`, `ImagePullBackOff`, `Pending`, or `Running` yet `NotReady`?
- Is the Deployment rolling out, missing available replicas, or being scaled by HPA?
- Are users seeing 5xx errors, timeouts, elevated latency, queue backlogs, or batch Job failures?
- Does the failure affect every Pod or only a specific image version, node, availability zone, or app release?

Set a collection window spanning **before detection, during the outage, and post-remediation**. For instance, if an alert fired at `10:15 UTC`, inspect back to `10:00 UTC` to catch earlier changes. Never assume "when I opened the dashboard" equals when the failure began.

## 4. Collecting Logs: Right Pod, Container, and Lifecycle

### 4.1. Current Logs

`kubectl logs` streams container logs via the Kubernetes API/kubelet. For a single-container Pod:

```bash
kubectl -n shop-prod logs pod/checkout-7db6cc9d8b-abc12 \
  --timestamps --since=30m --tail=300
```

For multi-container Pods, specify the container to avoid accidentally reading a sidecar:

```bash
kubectl -n shop-prod get pod checkout-7db6cc9d8b-abc12 \
  -o jsonpath='{.spec.containers[*].name}'

kubectl -n shop-prod logs pod/checkout-7db6cc9d8b-abc12 \
  -c checkout --timestamps --since=30m --tail=300
```

Useful flags:

| Flag | Effect | Notes |
| --- | --- | --- |
| `-c <container>` | Selects container | Essential when both app containers and sidecars exist |
| `--timestamps` | Prints timestamp per log line | Helps correlate logs with Events/rollouts; check timezone |
| `--since=30m` | Filters recent logs by relative duration | Window shifts with command execution time |
| `--since-time=...` | Filters from a fixed RFC 3339 timestamp | Ideal when multiple responders investigate the same window |
| `--tail=300` | Caps line count | Can omit earlier errors; adjust per situation |
| `-f` | Follows new log output | Observes from connection time onward; not a historical snapshot |
| `--previous` | Logs from the *prior container instance* | Available only if runtime/kubelet still retains the prior instance's logs |

Example using a UTC cutoff:

```bash
kubectl -n shop-prod logs pod/checkout-7db6cc9d8b-abc12 \
  -c checkout --timestamps --since-time=2026-11-29T10:00:00Z
```

Timestamps here are illustrative; pick cutoffs matching your actual incident.

### 4.2. Logs Before Container Restart

For `CrashLoopBackOff`, the crucial lines typically reside in **logs from the container before it exited**:

```bash
kubectl -n shop-prod logs pod/checkout-7db6cc9d8b-abc12 \
  -c checkout --previous --timestamps --tail=500

kubectl -n shop-prod describe pod checkout-7db6cc9d8b-abc12
```

In `describe pod`, inspect `Last State`, `Reason`, `Exit Code`, `Started`, `Finished`, and `Restart Count`. For example, `Reason: OOMKilled` points differently than `Exit Code: 1` from an app self-exit. Interpret exit codes and logs in the context of that exact container.

**Limitation:** `--previous` generally retrieves only logs of the *immediately preceding container instance*, not an unbounded archive of every restart. If the Pod is deleted, the node is replaced, logs rotate, or the runtime cleans them up, old logs disappear from kubelet. Therefore:

- Collect logs **immediately upon detection**, before a rollout/scale deletes old Pods if possible.
- Use centralized logging with appropriate retention to search across Pod generations.
- Record Pod UID, container name, and image/container ID to distinguish instances.
- Never equate "no logs found" with "the app did not run" or "no error occurred".

### 4.3. Collecting Logs Across Multiple Pods Without Mixing Sources

For a Deployment with multiple Pods:

```bash
kubectl -n shop-prod get pods -l app=checkout -o wide

kubectl -n shop-prod logs deployment/checkout \
  -c checkout --all-pods=true --prefix=true \
  --timestamps --since=15m
```

Depending on `kubectl` version, `--all-pods` may not be supported or `logs deployment` may pick only one Pod. When behaviors differ, list Pods explicitly and collect each Pod's logs individually. Always preserve **Pod/container prefixes** or save separate files so old-release errors are never misattributed to new Pods.

Never blindly run `kubectl logs --all-containers=true` on Pods running specialized sidecars and share raw output verbatim: proxy, agent, or security sidecar logs can contain sensitive network info and metadata.

### 4.4. Structuring Logs to Aid Reproduction

Prefer structured logs with correlation fields:

```json
{
  "timestamp": "2026-11-29T10:14:03.218Z",
  "level": "ERROR",
  "service": "checkout",
  "event": "startup_configuration_error",
  "error_code": "MISSING_PAYMENT_ENDPOINT",
  "service_version": "1.8.4",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Logs need not embed Pod UID themselves if the log collector attaches Pod/namespace metadata. When merging across sources, verify collector-attached metadata accurately reflects the Pod at emission time.

**Never log** tokens, secrets, passwords, Authorization/Cookie headers, full request bodies, personal data, or sensitive environment variables merely to aid reproduction. Use error codes, input categories, and synthetic test data in lower environments instead.

## 5. Collecting Events: What Did Kubernetes Observe?

### 5.1. Reading Events by Namespace and Object

`kubectl describe` normally appends relevant Events at the bottom of its output. You can also query Events directly:

```bash
kubectl -n shop-prod get events \
  --sort-by=.metadata.creationTimestamp

kubectl -n shop-prod describe deployment checkout
kubectl -n shop-prod describe pod checkout-7db6cc9d8b-abc12
```

Events typically record: `Normal/Warning` type, reason, message/note, reporting component, involved object, occurrence count, and timestamps. Example:

```text
Warning  FailedScheduling  ...  0/3 nodes are available: Insufficient cpu
Warning  Failed            ...  Failed to pull image
Warning  Unhealthy         ...  Readiness probe failed
Warning  BackOff           ...  Back-off restarting failed container
Normal   Pulled            ...  Container image already present on machine
```

These reasons steer the investigation:

- `FailedScheduling` → requests, taints/tolerations, node affinity, quota, node capacity.
- `Failed` on image pull → image reference, registry access, `imagePullSecrets`, network.
- `Unhealthy` → readiness/liveness/startup probes, port/path, boot time, dependencies.
- `BackOff` → process exit, OOM, or startup error; check container logs and termination state.
- `FailedMount` → PVC, CSI, ConfigMap, Secret, or volume mount.

Remember these strings are illustrative: exact Event wording is determined by Kubernetes components and versions.

### 5.2. Events Are Short-Lived Signals, Not a Full History

Kubernetes Events can be deduplicated/aggregated on repeats, updating the count and latest observed time. Timestamp fields vary by API schema and CLI tool, such as `metadata.creationTimestamp`, `eventTime`, `series.lastObservedTime`, or legacy `lastTimestamp`. `AGE` in `kubectl get events` is relative to query time, not an absolute UTC timestamp for a timeline.

Events also have a **retention TTL** configured on the API Server; many clusters keep them briefly, and Events vanish upon expiration. Do not:

- Assume "no `Warning` Events" means Kubernetes never hit an error.
- Rely solely on Event line ordering to prove causality.
- Treat `count: 12` as 12 independent failures with 12 exact timestamps.

For long-range timelines, rely on centralized Event collectors, Kubernetes audit logs, CD/GitOps change history, and external telemetry. Events tell you **what was observed**, not who mutated objects or made API calls.

## 6. Collecting Manifests and Object Status

### 6.1. Separating Desired State from Observed State

In Kubernetes:

- **`spec`** is the current desired configuration or intent, such as image, replicas, probes, resource requests/limits, volumes, and placement rules.
- **`status`** is the state observed and reported by components/controllers, such as Pod phase, container states, available replicas, or conditions.
- **`metadata`** identifies the object, namespace, UID, labels, annotations, owner references, and generation.

Two objects can share nearly identical names yet differ in UID, spec, or revision. Therefore, during incidents capture all relevant layers:

```bash
kubectl -n shop-prod get deployment checkout -o yaml
kubectl -n shop-prod get replicasets -l app=checkout -o wide
kubectl -n shop-prod get pods -l app=checkout -o wide
kubectl -n shop-prod get pod checkout-7db6cc9d8b-abc12 -o yaml
kubectl -n shop-prod get hpa -o wide
```

Depending on symptoms, gather additional objects:

| Symptom | Additional Objects to Cross-Reference |
| --- | --- |
| Pod `Pending` | Nodes, requests/limits, PriorityClass, quota, affinity/taints, PVCs |
| Pod `Running` yet Not Ready | Readiness/startup/liveness probes, container ports, dependencies |
| Service returns 503 despite Pod Running | Service selector, Pod labels/ready condition, EndpointSlice, ingress/gateway |
| Volume mount fails | PVC, PV, StorageClass, CSI driver, and Events |
| Errors only after rollout | Deployment, old/new ReplicaSets, image digest, ConfigMap/Secret references |
| Replicas scale up yet capacity stays short | HPA, node allocatable, quota, autoscaler/scheduler Events |
| RBAC errors | ServiceAccount, Role/ClusterRole, bindings, audit/forbidden logs |

Example read-only check of Service and EndpointSlice:

```bash
kubectl -n shop-prod get service checkout -o yaml
kubectl -n shop-prod get endpointslices \
  -l kubernetes.io/service-name=checkout -o wide
```

A Service's `spec.selector` might mismatch Pod labels; EndpointSlice shows endpoint readiness accurately. If a Pod is not Ready, the Service omitting that Pod from ready endpoints is normal Kubernetes behavior, not an isolated Service bug.

### 6.2. Checking Status and Generation

`metadata.generation` increments when desired fields of an object change per resource semantics. On supporting controllers, `status.observedGeneration` shows the latest generation processed by the controller. If observed lags behind generation, the controller may still be reconciling the new spec—useful for separating convergence lag from config bugs.

Example JSONPath check:

```bash
kubectl -n shop-prod get deployment checkout \
  -o jsonpath='{.metadata.generation}{"\n"}{.status.observedGeneration}{"\n"}'
```

Do not treat `generation` as a timestamp or an exact diff log of changes. It is a spec version counter (per resource semantics), not a database storing per-revision diffs.

### 6.3. How Does the Live Manifest Differ from Git/CD?

Compare at least three layers when available:

1. **Desired manifest from GitOps/CD:** the configuration intended for a specific release.
2. **Live manifest from the API Server:** spec and status stored at query time.
3. **Generated Pod/ReplicaSet objects:** the actual template/image/env/probes bound to the failing Pod's lifecycle.

Differences can arise from admission webhooks, defaulting, Helm/Kustomize rendering, controllers/operators, HPA, manual edits, or a rollout differing from the expected release. **Current Git `HEAD`** is not necessarily the commit deployed when the incident occurred.

To view Deployment rollout history:

```bash
kubectl -n shop-prod rollout history deployment/checkout

# Run only if revision 7 still exists in retained history.
kubectl -n shop-prod rollout history deployment/checkout --revision=7

kubectl -n shop-prod describe deployment checkout
```

`rollout history` and retained ReplicaSets are not complete archives of every past manifest: `revisionHistoryLimit`, garbage collection, and controllers prune old entries. Consult CD/GitOps pipelines and audit logs to trace exact commits, image digests, ConfigMap/Secret versions, and the actor/automation behind changes.

### 6.4. Avoid Exposing Sensitive Config When Saving Evidence

`kubectl get ... -o yaml` can contain:

- Inline environment variables holding sensitive values.
- Annotations or command arguments with internal endpoints, credentials, or paths.
- References to Secrets/ConfigMaps, resource names, and infrastructure layout.

**Never collect or share raw Secret YAML** just to prove which Secret a Pod references. Secret `data` uses Base64 encoding, not encryption at rest for viewers. For Secrets, recording **the referenced resource/key names and existence/permission check results** usually suffices without values.

Store snapshots in access-controlled locations; sanitize files before attaching to tickets, pasting into chat, or feeding analysis tools. Redacting on display does not scrub unredacted copies stored elsewhere.

## 7. Change Timestamps: Finding "What Changed Before the Error?"

### 7.1. Timestamp Sources

| Milestone to Record | Typical Source | Reliability & Limitations |
| --- | --- | --- |
| Requests start failing / latency rises | Metrics, traces, access logs, alerts | Scrape/evaluation lag; trace sampling can miss cases |
| Image or spec deployed | CD/GitOps deployment records, Kubernetes audit logs, rollout metadata | Requires external history or sufficient retention |
| Pod/ReplicaSet created | `metadata.creationTimestamp` | Marks object creation, does not prove root cause |
| Container started/terminated | `status.containerStatuses[*].state` or `lastState` | Retains only current/most recent state |
| Scheduler/kubelet hit errors | Events | Aggregated, short TTL, may lag actual event |
| ConfigMap/Secret changed | Audit logs, GitOps/CD, or secret manager | Live Kubernetes objects do not keep value history |
| Rollback or recovery | CD logs, status transitions, SLI metrics | Distinguish action timestamp from actual service recovery |

Example reading Pod creation time and container timestamps:

```bash
kubectl -n shop-prod get pod checkout-7db6cc9d8b-abc12 \
  -o jsonpath='{.metadata.uid}{"\n"}{.metadata.creationTimestamp}{"\n"}'

kubectl -n shop-prod get pod checkout-7db6cc9d8b-abc12 \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.restartCount}{"\t"}{.state}{"\t"}{.lastState}{"\n"}{end}'
```

In Pod YAML/JSON, `containerStatuses` reports `startedAt`, `finishedAt`, or `terminated.reason` when in those states. Not every Pod populates all of these fields.

### 7.2. Normalize to UTC and Sequence Events

Use **absolute timestamps with timezone**, ideally ISO 8601 UTC:

```text
2026-11-29T10:12:00Z  CD starts applying image checkout:1.8.4
2026-11-29T10:12:16Z  New ReplicaSet creates Pod (Pod UID: ...)
2026-11-29T10:12:32Z  Container checkout exits 1 (pre-restart logs)
2026-11-29T10:12:36Z  Kubelet records BackOff Event
2026-11-29T10:13:00Z  5xx metric ratio crosses alert threshold
2026-11-29T10:14:10Z  Engineer begins investigation
```

This is an **illustrative timeline**, not a real incident. Include only timestamps backed by evidence. In real reports, add `source` and `confidence` columns when a timestamp is inferred from scrape intervals, logs, or user reports.

Watch out for:

- App log timestamps depend on process/node clocks; ensure clock synchronization.
- `kubectl get events` displays relative ages by default. Read JSON/YAML or centralized Event stores for absolute timestamps.
- Metrics have scrape intervals and alerts have evaluation/`for` windows; alert firing often trails incident onset.
- Rollouts span multiple stages: manifest applied, controller creates ReplicaSet, Pod scheduled, image pulled, readiness passed, endpoints updated. Do not collapse all of these into a single "deploy" timestamp.

### 7.3. Separating Coincidence from Causality

If errors jump right after a rollout, that is a top hypothesis, not yet proof. Simultaneously, a database failover, node drain, ingress route update, secret rotation, or traffic spike may have occurred.

Cross-check:

- Do failing Pods/ReplicaSets share the same version, node, zone, namespace, or config?
- Do older-version Pods continue succeeding?
- Did errors start appearing in logs **before or after** the actual rollout timestamp?
- Is a shared dependency failing for other services too?
- If rolling back in staging clears the error, does reapplying the suspect config/version reproduce it?

Desired-state systems can temporarily hide symptoms by recreating Pods. That does not prove the root cause vanished; if the underlying flaw persists, new Pods can fail again.

## 8. Collecting an Evidence Bundle in Priority Order

For an active workload incident, **capture volatile data first**: pre-restart logs, Pod UID/state, and Events. Follow with specs and change history.

### 8.1. Quick Read-Only Commands

```bash
# Verify right cluster and namespace.
kubectl config current-context
kubectl -n shop-prod get deployment checkout -o wide
kubectl -n shop-prod get pods -l app=checkout -o wide

# Capture object states and events.
kubectl -n shop-prod describe deployment checkout
kubectl -n shop-prod get events \
  --sort-by=.metadata.creationTimestamp

# Inspect one failing Pod (replace with actual Pod name).
kubectl -n shop-prod describe pod checkout-7db6cc9d8b-abc12
kubectl -n shop-prod logs pod/checkout-7db6cc9d8b-abc12 \
  -c checkout --timestamps --tail=500
kubectl -n shop-prod logs pod/checkout-7db6cc9d8b-abc12 \
  -c checkout --previous --timestamps --tail=500

# Capture manifests and rollout history.
kubectl -n shop-prod get deployment checkout -o yaml
kubectl -n shop-prod get pod checkout-7db6cc9d8b-abc12 -o yaml
kubectl -n shop-prod get replicasets -l app=checkout -o wide
kubectl -n shop-prod rollout history deployment/checkout
```

`logs --previous` may error if no restart occurred yet or the runtime dropped old logs; record **unavailable** along with the reason rather than turning empty results into proof of "no errors".

### 8.2. Capturing to a Restricted-Access Evidence Directory

Example run from a Bash terminal on an authorized investigator workstation. The commands only read cluster data and write **local files**; they can still capture sensitive fields, so use a protected directory and never commit to Git.

```bash
set -euo pipefail
umask 077
CASE_DIR="incident-checkout-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$CASE_DIR"

date -u +%Y-%m-%dT%H:%M:%SZ > "$CASE_DIR/captured-at-utc.txt"
kubectl config current-context > "$CASE_DIR/context.txt"

kubectl -n shop-prod get deployment checkout -o yaml \
  > "$CASE_DIR/deployment-live.yaml"
kubectl -n shop-prod get replicasets -l app=checkout -o yaml \
  > "$CASE_DIR/replicasets-live.yaml"
kubectl -n shop-prod get pods -l app=checkout -o yaml \
  > "$CASE_DIR/pods-live.yaml"
kubectl -n shop-prod get events -o yaml \
  > "$CASE_DIR/events-live.yaml"
kubectl -n shop-prod rollout history deployment/checkout \
  > "$CASE_DIR/rollout-history.txt"

# Substitute the actual Pod name in your investigation.
POD_NAME="checkout-7db6cc9d8b-abc12"
kubectl -n shop-prod describe pod "$POD_NAME" \
  > "$CASE_DIR/pod-describe.txt"
kubectl -n shop-prod logs pod/"$POD_NAME" -c checkout \
  --timestamps --since=1h > "$CASE_DIR/container-current.log"

# If container has not restarted, this command may fail;
# preserve the files captured above.
kubectl -n shop-prod logs pod/"$POD_NAME" -c checkout \
  --previous --timestamps --since=1h \
  > "$CASE_DIR/container-previous.log" \
  || echo "Previous container log unavailable" \
  > "$CASE_DIR/container-previous-unavailable.txt"
```

**Operational note:** `kubectl get pods -o yaml` or `get deployment -o yaml` may contain sensitive env vars or annotations. Access to these files must be restricted and contents sanitized before sharing. For verbose logs, apply time windows and line limits so bundles stay manageable, and document filters so reviewers understand coverage.

The snippet uses `umask 077` to restrict permissions on newly created files on supporting systems; platform access controls, disk encryption, and folder permissions must still be checked. Never upload snapshots to public repositories or attach raw secrets to tickets.

## 9. From Evidence to a Minimal Reproduction Scenario

A strong reproduction scenario defines **preconditions, failure-inducing step, observed behavior, expected behavior, and verification criteria**. Avoid vague instructions like "redeploy and see if it breaks", which lack control.

### 9.1. Example Case: New Release Missing a Config Variable

Suppose `checkout` version `1.8.4` reads `PAYMENT_ENDPOINT` at startup. A Deployment is updated to the new image while omitting this variable.

**Illustrative evidence:**

| Source | Signal |
| --- | --- |
| Pod/Deployment | New ReplicaSet runs `checkout:1.8.4`; Pods restart continuously |
| Current/previous logs | `MISSING_PAYMENT_ENDPOINT` and process exits 1 |
| Event | `BackOff` as kubelet restarts container |
| Manifest | Pod template lacks `PAYMENT_ENDPOINT` in env/envFrom |
| Timeline | Errors started after CD rolled out new revision; old-version Pods had no errors |

**Hypothesis:** build `1.8.4` requires `PAYMENT_ENDPOINT`, which the deployed manifest fails to supply.

**Minimal manifest for lab/staging (illustrative):**

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-lab
  namespace: troubleshooting-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: checkout-lab
  template:
    metadata:
      labels:
        app: checkout-lab
    spec:
      containers:
        - name: checkout
          image: registry.example.test/checkout@sha256:<immutable-digest>
          # Intentionally omit PAYMENT_ENDPOINT to reproduce startup failure.
          # Real image must be the 1.8.4 build that checks this variable.
```

`<immutable-digest>` is a placeholder, not a valid digest; replace it with the actual build digest in your lab. Never apply this skeleton to production. If the image lacks the `PAYMENT_ENDPOINT` check, it may not fail: reproduction requires **the exact matching build and config**.

**Lab workflow:**

1. Create a namespace and deploy the test image in an **authorized lab/staging cluster**; never deliberately break production workloads to test a hypothesis.
2. Observe the Pod entering `CrashLoopBackOff` or exiting repeatedly, capturing `logs --previous`, Events, and status.
3. Supply `PAYMENT_ENDPOINT` with a safe dummy/test value suited to staging, roll out an updated Pod template, and verify startup succeeds.
4. Run minimal functional tests to prove both "Pod runs" and "requests succeed".
5. Compare before/after: error code gone from logs, restarts flat, desired/available replicas converged, service latency/errors within target thresholds.

**Evidence-backed conclusion:** confirmed once *missing config → failure reproduces → config added → failure disappears* holds in a controlled environment; still check whether any co-occurring factors changed.

### 9.2. Reusable Reproduction Ticket Template

```text
Title: checkout v1.8.4 restarts due to missing PAYMENT_ENDPOINT

Cluster / namespace: <cluster-id> / shop-prod
Workload: Deployment/checkout
Pod UID: <uid-of-failing-pod>
Impact: elevated startup error rate and reduced available replicas
Start time: <UTC timestamp> (+/- monitoring lag)

Symptoms:
  - Last State: Terminated, Exit Code: 1
  - Logs: MISSING_PAYMENT_ENDPOINT (no secrets)
  - Event: BackOff restarting failed container

Related changes:
  - CD release ID / Git commit: <id>
  - Image digest: <digest>
  - Pod template revision: <revision>

Reproduction preconditions:
  - Isolated staging environment
  - Identical image digest
  - PAYMENT_ENDPOINT omitted
  - Matching staging dependency/config versions

Reproduction steps:
  1. Deploy test build with missing variable.
  2. Observe logs, exit code, and Events.
  3. Add staging config and roll out again.

Expected: process starts, readiness passes, test requests succeed.
Actual before fix: process exits 1, Pod restarts.
Result after fix: <log, status, SLI, and timestamp evidence>

Evidence location: <access-controlled internal path>
Unverified items: <if any>
```

Keep Secret values, user payloads, and credentials out of tickets. Access-control the evidence storage path rather than turning the ticket into a copy of sensitive data.

## 10. Investigation Guidance by Common Status

| Symptom | Priority Evidence | Avoid Jumping To |
| --- | --- | --- |
| `Pending` | `describe pod`, `FailedScheduling`, requests/quota/affinity/taints/PVC | "App is broken" when container never ran |
| `ImagePullBackOff` | Image pull Events, image ref/digest, `imagePullSecrets` ref, registry/network | "Code bug" when image never launched |
| `CrashLoopBackOff` | `logs --previous`, exit code, Last State, BackOff Events | "`BackOff` is the root cause"; it is the retry mechanism |
| `OOMKilled` | Last State, memory limit, memory usage history, node pressure | Low current memory usage disproving a prior memory spike |
| `Running` yet `NotReady` | Probe path/port, boot duration, app logs, dependencies | "`Running` means the Service is already sending traffic" |
| Service 503 / empty endpoints | Service selector, Pod labels/ready condition, EndpointSlice | Restarting the Service will fix a mismatched selector |
| Stalled rollout | Deployment conditions, new ReplicaSet, desired/available, Pod Events | One healthy Pod means the whole rollout succeeded |
| Job/CronJob failure | Job/Pod owner, `restartPolicy`, logs, Events, schedule/concurrency | Deployment rollout history applies to every workload type |
| Single-node failures only | Pod node assignment, kubelet/volume/network symptoms, node conditions | Fault must always be the application image |

In practice, one root issue ripples outward: e.g., slow PVC mounts keep Pods unready, leaving the Deployment short on replicas and driving up Service errors. Trace the full chain of signals instead of patching symptoms one by one.

## 11. When an Error Cannot Be Reproduced Immediately

Some bugs only surface under high load, node replacement, specific payloads, or overlapping changes. If one test run in the lab stays green:

- **Verify equivalence:** image digest, container arguments, feature flags, ConfigMap/Secret *versions* (without copying production secret values), CPU/memory requests/limits, probes, and dependencies.
- **Compare topology:** replica counts, HPA, node pools, zones, CNI/network policies, CSI/storage, Service/Ingress routing.
- **Examine timing factors:** cache TTLs, token expiry, CronJob schedules, boot duration, startup/readiness gates, concurrent autoscaling shifts.
- **Examine load and contention:** request rates, queue depth, retries, connection pools, resource throttling, OOMs, and race conditions.
- **Target rare events:** once live logs vanish, pivot to historical metrics, retained traces, audit logs, centralized logs, and CD records.
- **Document gaps:** missing previous logs, expired Events, or unrecorded image digests; never fill gaps with guesses.

To reproduce networking or scheduling faults, use realistic staging models or authorized fault-injection tests; never disconnect production nodes, delete live Pods, or yank PVCs to induce failures. When production impacts users, restore service first per approved runbooks while collecting non-disruptive evidence.

## 12. Preserving Evidence and Team Handoffs

An evidence bundle is useful when others know **where it came from, when it was captured, which commands produced it, and what is missing**.

Document in the case record:

- Cluster/context, namespace, workload kind/name, Pod name/UID, node, and container name.
- Capture timestamp in UTC and time filters used on logs/metrics/traces.
- Commands/tool versions used (e.g., `kubectl version --client`), plus operator info per organizational process.
- Live manifests, image digests, revisions, commit/release IDs if available; clearly separate desired from observed configuration.
- Links to authorized logs, Events, metrics, traces, and change logs.
- Evidence completeness: complete, truncated by `--tail`, `--previous` unavailable, Events expired, or telemetry sampled.
- Tested hypotheses, reproduction conditions, before/after outcomes, and open uncertainties.

If your organization requires file integrity verification, generate checksums over the **access-controlled evidence bundle** and store them alongside collection metadata. Checksums detect modifications after computation, though they do not prove initial completeness, source authenticity, or integrity prior to capture.

Retain evidence under data retention and access-control policies; minimize copying user data. When sharing redacted artifacts, mark redacted fields explicitly so recipients do not mistake "omitted" for "never existed".

## 13. Pre-Root-Cause Practical Checklist

| Question | Required Outcome |
| --- | --- |
| Verified right cluster and namespace? | Context/namespace explicitly recorded |
| Identified exact Pod and Pod incarnation? | Pod UID, container, image/digest, node |
| Collected current and previous logs on restarts? | Timestamped logs; if missing, gap documented |
| Read Events on Pod and Deployment? | Reason, message, timestamps, involved object, and retention limits |
| Distinguished spec, status, and desired/available replicas? | Live manifests + controller conditions |
| Cross-referenced change history from CD/GitOps/audit? | Release/commit, revision, timestamps |
| Normalized timeline to UTC? | Separated measurement, deploy, and alert times |
| Formulated a testable hypothesis? | Expected signals if hypothesis holds vs. fails |
| Reproduced in a suitable lab/staging environment? | Matching key image/config; clear steps and outcome |
| Verified fix across multiple signals? | Logs, Events, Pod/Deployment status, app metrics |
| Protected sensitive data? | No Secrets, credentials, or customer data leaked in tickets |

## 14. Summary

Kubernetes workload troubleshooting goes beyond spotting a single error line. **Logs** describe process behavior; **Events** show what Kubernetes observed; **manifests + status** explain desired vs. actual state; and **change timelines** tie symptoms to rollouts, config edits, and infrastructure conditions. Capturing volatile data early, anchoring everything to exact Pod UIDs and UTC timestamps, and building hypotheses verified through controlled reproduction lead to clear root causes and safer cluster operations.
