# Reading Events, Conditions, and Audit Logs Based on Cluster Capabilities

When a Kubernetes workload fails to reach its desired state, messages such as `Pending`, `NotReady`, or `ProgressDeadlineExceeded` only tell **where the system currently stands**. To find the cause, you need to correlate three sources of evidence: **Events** describe transitions or occurrences reported by Kubernetes components; **Conditions** record a resource's current evaluated state; and **Audit logs** (if enabled and accessible) show which requests passed through the Kubernetes API server, from which identity, and with what outcome.

This lesson belongs to the **Cluster Observability** section of the Kubernetes orchestration track. The goal is to read signals from Pods, Deployments, and Nodes; correlate them by time and resource; identify each cluster's observability limits; and then propose remediation steps or escalations based on evidence. The illustrative commands are **read/inspection** operations suitable for investigating shared clusters.

## 1. Three data sources answering three different questions

| Signal | Question it answers best | Where to get it | Key limitations |
| --- | --- | --- | --- |
| **Event** | "What just happened to the Pod/Node/Deployment?" | Event API, `kubectl get events`, `kubectl events`, `kubectl describe` | Typically short retention; repeated events may be aggregated, delayed, or omitted |
| **Condition** | "How does the controller currently evaluate the resource, and why?" | `.status.conditions` on Kubernetes objects | Latest state updated by controller/agent, not a full history |
| **Audit log** | "Who or what component called the API, what action was performed, and was it allowed or denied?" | API server audit logs or provider-managed logging platform | Not enabled or readable by default; reflects only API activity per audit policy |

The diagram below shows how the three signals originate at different points:

```mermaid
flowchart LR
    U["User / CI / Controller"] -->|API request| A["Kubernetes API server"]
    A -->|If audit policy and backend exist| L["Audit log"]
    A <--> O["Object: spec + status"]
    C["Scheduler / Controller / Kubelet"] -->|Observe, reconcile| O
    C -->|Record occurrences| E["Event API"]
    E --> K["kubectl events / describe"]
    O --> D["kubectl get -o yaml / jsonpath"]
```

**Reading principle:** start from the failing object and its Conditions, trace into Events to understand what happened, and turn to Audit logs when the question involves **configuration changes, acting identity, or API access permissions**. A single source on its own is often insufficient to prove the root cause.

## 2. Checking cluster observability capabilities before investigating

Not every operator has permission to view all namespaces, Nodes, or control-plane logs. First verify the correct context and namespace:

```bash
kubectl config current-context
kubectl get namespaces
kubectl auth can-i get deployments -n app
kubectl auth can-i get pods -n app
kubectl auth can-i list events -n app
kubectl auth can-i get nodes
kubectl auth can-i list events --all-namespaces
```

In this lesson, `app` is an example namespace, `web` is the Deployment name, and `web-xxxxx-yyyyy` is a Pod name; replace them with your cluster's actual values. Avoid running configuration-modifying commands while gathering evidence, unless incident response procedures permit it.

Distinguish three capability levels:

1. **Namespace resource read access:** inspect Pods, Deployments, ReplicaSets, Conditions, and Events within a namespace; usually enough for common workload errors.
2. **Broader read access:** inspect Events across namespaces and Node Conditions; helps detect resource shortages, Node issues, admission rejections, or wide-impact networking problems.
3. **Audit logs enabled and readable:** correlate the actor and outcome of API requests. For self-managed clusters, administrators configure the audit policy and backend. For managed clusters, logs may reside in the provider's logging service and require separate enabling and IAM/group permissions.

`kubectl auth can-i` checks **Kubernetes RBAC** permissions on API resources. It does **not** verify whether you can read audit logs in CloudWatch, Cloud Logging, Azure Monitor, or a SIEM system. If audit logs are unavailable, note that limitation explicitly and continue investigating with Conditions, Events, resource state, and application logs.

## 3. Reading Events: short-lived stream of Kubernetes component occurrences

### 3.1. Listing and scoping

```bash
# Events in a namespace, sorted by Event object creation timestamp.
kubectl -n app get events --sort-by=.metadata.creationTimestamp

# Prioritize warnings (Warning).
kubectl -n app get events --field-selector type=Warning

# Cluster-wide view if permitted.
kubectl get events -A --sort-by=.metadata.creationTimestamp

# Inspect Events related to a Pod, alongside Pod status.
kubectl -n app describe pod web-xxxxx-yyyyy

# On kubectl versions supporting the "events" subcommand:
kubectl -n app events --for pod/web-xxxxx-yyyyy
kubectl -n app events --for pod/web-xxxxx-yyyyy --watch
```

`kubectl describe pod` is very useful because it places Events right next to container statuses, probes, scheduling, and volumes of the **same Pod**. When reading Events solely via `kubectl get events`, check the involved object column (usually `OBJECT`) to avoid mixing up an old Pod with a similar name.

An Event may contain these fields:

| Field / concept | How to interpret |
| --- | --- |
| `type` | Usually `Normal` or `Warning`; Warning flags items needing attention, not automatic proof of an incident |
| `reason` | Short code such as `FailedScheduling`, `FailedMount`, `BackOff`, `Pulled` |
| `message` / `note` | Description emitted by the reporting component; read verbatim for resource names and reasons |
| `involvedObject` / `regarding` | Related object; field names differ between legacy Event API and `events.k8s.io/v1` |
| `source` / `reportingController` | Reporting component (scheduler, kubelet, controller...) |
| `count` / `series.count` | Aggregation count; one row does not necessarily correspond to a single occurrence |
| `lastTimestamp` / `series.lastObservedTime` | Most recent repetition timestamp if provided; may differ from Event creation time |

Illustrative example output:

```text
TYPE      REASON             OBJECT                      MESSAGE
Warning   FailedScheduling   pod/web-abcde-12345         0/4 nodes are available: 4 Insufficient cpu.
Normal    Scheduled          pod/web-fghij-67890         Successfully assigned app/web-fghij-67890 to worker-2
Warning   Failed             pod/web-fghij-67890         Failed to pull image "registry.example/web:2.0.0" ...
Warning   BackOff            pod/web-fghij-67890         Back-off pulling image "registry.example/web:2.0.0"
```

The two Pods in the example hit **two different failures**: the first Pod could not be placed on a Node by the scheduler due to insufficient CPU for its resource requests; the second Pod was scheduled but failed to pull its image. Never lump every `Pending` Pod together as a scheduler error.

### 3.2. Do not treat Events as a complete historical log

Events are *best-effort* operational telemetry, typically with a relatively short retention period (exact duration depends on API server and platform configuration). Repeated identical errors may be collapsed into a single Event with an incrementing `count`; rate limiting or Pod replacement can also leave gaps in history.

`--sort-by=.metadata.creationTimestamp` sorts by **Event object creation time**, which does not necessarily reflect the latest occurrence. To verify recent repetitions, also inspect `lastTimestamp` or `series.lastObservedTime` depending on the API. Do not infer "no Event means no error": an Event may have expired, not been emitted, been inaccessible, or been attached to a different namespace/object.

Event fields can differ between legacy `v1` and `events.k8s.io/v1`; use `kubectl describe` or inspect YAML/JSON for the exact API rather than hardcoding assumptions about a single field name.

## 4. Reading Conditions: controller state conclusions

A Condition is typically part of `status`, containing `type`, `status` (`True`, `False`, or `Unknown`), `reason`, `message`, and transition time if provided by that resource type. Some standardized Condition types also include `observedGeneration` to indicate which configuration generation the Condition reflects.

`status: "False"` **is not always abnormal**. For example, a Node having `MemoryPressure=False` means there is no memory pressure, whereas a Pod having `Ready=False` means the Pod is not ready to receive traffic under readiness rules.

### 4.1. Deployment: separating rollout progress from availability

```bash
kubectl -n app get deployment web -o yaml
kubectl -n app describe deployment web
kubectl -n app rollout status deployment/web --timeout=90s

# Compare desired configuration generation and generation observed by controller.
kubectl -n app get deployment web -o jsonpath='{.metadata.generation}{" / "}{.status.observedGeneration}{"\n"}'

# Print Deployment Conditions.
kubectl -n app get deployment web -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.message}{"\n"}{end}'
```

Common Deployment Conditions:

| Condition | How to read |
| --- | --- |
| `Available=True` | Deployment meets the minimum availability evaluated by the controller |
| `Available=False` | Has not met that availability level; check Pod Ready, replicas, surge/unavailable |
| `Progressing=True` | Controller records rollout progress or a new ReplicaSet became available; always read `reason` |
| `Progressing=False` with `reason=ProgressDeadlineExceeded` | Rollout failed to reach success criteria within `progressDeadlineSeconds` |
| `ReplicaFailure=True` | Error creating/deleting replicas, often pointing to ReplicaSet, quota, or admission checks |

If `metadata.generation > status.observedGeneration`, the controller may **not have observed the new configuration yet** at sample time; do not treat stale Conditions as the final result of a just-applied change. `observedGeneration` is not present on every Condition of every resource; for Deployments, check `status.observedGeneration` on the object.

When a rollout has not succeeded, also inspect `spec.replicas`, `status.updatedReplicas`, `status.readyReplicas`, `status.availableReplicas`, and the Deployment's ReplicaSets:

```bash
kubectl -n app get deployment web -o wide
kubectl -n app get replicasets
kubectl -n app get pods -o wide
```

A Deployment with `Progressing=True` does not guarantee all Pods are Ready. Always cross-check `Available` and actual replica counts.

### 4.2. Pod: separating scheduling, initialization, and readiness failures

```bash
kubectl -n app get pod web-xxxxx-yyyyy -o yaml
kubectl -n app describe pod web-xxxxx-yyyyy
kubectl -n app get pod web-xxxxx-yyyyy -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\n"}{end}'
```

Common Pod Conditions:

- `PodScheduled=False`, `reason=Unschedulable`: no Node satisfied constraints; read the `FailedScheduling` Event.
- `Initialized=False`: initialization is blocked; check init containers and related Events.
- `ContainersReady=False`: one or more containers are not ready; inspect `containerStatuses`, image pulls, running state, and readiness probes.
- `Ready=False`: Pod is not ready to serve as a Service endpoint under normal readiness rules; may be due to containers, readiness gates, or other conditions.

`phase=Running` does not equal `Ready=True`. Similarly, a `Pending` Pod may be unscheduled, pulling images, creating its sandbox, or mounting volumes. Read `status.conditions` **together with** `status.containerStatuses`, `initContainerStatuses`, and Events.

### 4.3. Node: reading the polarity of each Condition

```bash
kubectl get nodes -o wide
kubectl describe node worker-2
kubectl get node worker-2 -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\n"}{end}'
```

`Ready=True` indicates the Node is considered ready; `Ready=False` or `Unknown` calls for checking connectivity/heartbeats, kubelet, and infrastructure. `MemoryPressure`, `DiskPressure`, and `PIDPressure` indicate the corresponding pressure only when `True`. Do not misread `DiskPressure=False` as an error.

On clusters with restricted Node permissions, investigate from `FailedScheduling` Events and Pod status first, then hand evidence to administrators to inspect the Node.

## 5. Reading Audit logs: tracing API server requests

Kubernetes auditing records requests sent to the API server according to the configured policy and backend. It helps answer:

- Which user, service account, or component called the API?
- Did they execute `create`, `update`, `patch`, `delete`, `get`, etc., on which resource, and in which namespace?
- Did the API server return success or an error such as `403 Forbidden` or `409 Conflict`?
- When did the action happen, and does it correlate with a Deployment config change?

**Audit logs are not application logs, do not directly record activity inside containers, and do not reflect kubelet-level failure causes.** If an image registry is unreachable, Events record that failure while audit logs only show the Pod/Deployment was created or modified via the API.

### 5.1. Conditions for having audit logs

For a **self-managed** control plane, the API server needs an audit policy and an appropriate backend such as a log file or webhook. Common logging levels:

| Audit level | Data that may be recorded | When appropriate |
| --- | --- | --- |
| `None` | Do not record matching events | Intentional exclusion; must weigh loss of trail |
| `Metadata` | Request/response metadata, identity, object, status code; no bodies | Baseline starting point for tracing API activity |
| `Request` | Adds request body where applicable | Investigating detailed changes when policy allows |
| `RequestResponse` | Adds request and response bodies where applicable | Deep diagnostics, but increases volume and risk of capturing sensitive data |

Stages that can appear include `RequestReceived`, `ResponseStarted` (especially for long-running requests), `ResponseComplete`, and `Panic`. Policies may omit certain stages. One request can generate multiple records by stage, linked by `auditID`. Do not count each log line as an independent action.

For a **managed** control plane, audit logs are usually shipped to a provider-operated logging system. Verify **the logging service, log category, enablement status, retention, read permissions, and forwarding latency** for your specific cluster. Never assume EKS/GKE/AKS clusters share identical categories or expose the same data.

### 5.2. Identifying core fields

The JSON record below **illustrates** a Deployment modification request accepted by the API server; it is not an actual cluster log:

```json
{
  "kind": "Event",
  "apiVersion": "audit.k8s.io/v1",
  "level": "Metadata",
  "auditID": "11111111-2222-4333-8444-555555555555",
  "stage": "ResponseComplete",
  "requestURI": "/apis/apps/v1/namespaces/app/deployments/web",
  "verb": "patch",
  "user": {"username": "alice@example.com"},
  "objectRef": {
    "resource": "deployments",
    "namespace": "app",
    "name": "web",
    "apiGroup": "apps",
    "apiVersion": "v1"
  },
  "responseStatus": {"code": 200},
  "requestReceivedTimestamp": "2026-11-29T02:00:00Z",
  "stageTimestamp": "2026-11-29T02:00:00.090Z"
}
```

How to read it: at the UTC timestamp shown, identity `alice@example.com` sent a `patch` request to Deployment `app/web`; stage `ResponseComplete` returned status `200`. **Do not infer which fields were modified from a `Metadata`-level log.** To see the current image or replica count, read the Deployment spec; to know the exact historical change payload, you need an appropriate audit level or another reliable change history (GitOps, CI/CD, version control).

For a file backend on a self-managed control plane, JSON lines can be filtered with `jq` if the operator holds valid access:

```bash
jq -c '
  select(.objectRef.namespace == "app"
         and .objectRef.resource == "deployments"
         and .objectRef.name == "web")
  | {
      at: .stageTimestamp,
      user: .user.username,
      verb: .verb,
      stage: .stage,
      code: .responseStatus.code,
      auditID: .auditID
    }
' /var/log/kubernetes/audit.log
```

The path above is **only an example**: file location depends on API server flags; many managed clusters do not permit control-plane filesystem access. If logs live in a centralized service, translate the equivalent filter criteria to that service's query syntax: time range, `objectRef.namespace`, `objectRef.resource`, `objectRef.name`, `verb`, `responseStatus.code`, and `user.username`.

To investigate permission failures, search for `403` requests by user/service account and resource. To investigate changes triggering a rollout, look for `patch/update` on the Deployment around the time `metadata.generation` incremented. The username in audit logs may be a service account or controller; interpret it according to the actual actor and automation flow.

### 5.3. When audit logs are unavailable

Do not enable auditing or raise logging levels mid-incident without an operational change process: policy changes can require control-plane operations, increase log load, and capture sensitive data. Instead:

1. Explicitly document "audit not enabled", "no access permissions", or "outside retention" in the incident notes to avoid unsupported conclusions.
2. Check spec, Conditions, Events, and deployment history in pipelines/GitOps if authorized.
3. Inspect `managedFields` on the object when useful, e.g.:

   ```bash
   kubectl -n app get deployment web -o yaml --show-managed-fields
   ```

   `managedFields.manager` suggests which tool/controller manages specific fields; it **does not prove which human executed an operation**, and does not replace audit logs.
4. Ask the control-plane or logging operations team to run a query for the specific time window and resource.

## 6. Correlating all three signals to find root cause

Do not correlate by Pod name alone because Deployments continuously create new Pods. Whenever possible, match **namespace + object kind + name + UID**, the Deployment → ReplicaSet → Pod chain, and a consistent time range (prefer UTC in centralized logs). In audit logs, `auditID` links stages of the **same API request**, while UID/object name and timestamps connect to Events and Conditions.

### Scenario A: Pod Pending due to insufficient CPU

1. `kubectl -n app get pods -o wide` shows the Pod is `Pending` with no Node assigned.
2. `kubectl -n app describe pod <pod>` has a `FailedScheduling` Event: "Insufficient cpu".
3. `PodScheduled=False` with `reason=Unschedulable` confirms the Pod did not pass scheduling.
4. If you need to know **who changed CPU requests or affinity beforehand**, query audit logs for `patch/update` on the Deployment/Pod; audit is not needed to confirm the insufficient CPU symptom.

Remediation must be approved per cluster policy: check `requests.cpu`, quotas, node allocatable, taint/toleration, affinity, and node scaling capability. Lower requests only when usage data and application requirements justify it.

### Scenario B: Rollout unavailable because image cannot be pulled

1. Deployment shows `Available=False`; rollout may show `Progressing=False` with `ProgressDeadlineExceeded` if past deadline.
2. New Pod has `PodScheduled=True` but `ContainersReady=False`, `Ready=False`.
3. Pod Events include `Failed` or `BackOff`, with messages detailing registry, auth, or image tag errors.
4. Inspect the declared image with:

   ```bash
   kubectl -n app get deployment web -o jsonpath='{.spec.template.spec.containers[*].image}{"\n"}'
   kubectl -n app describe pod web-xxxxx-yyyyy
   ```

5. If the image was recently changed by CD, `Metadata`-level audit logs can show a successful `patch` by the deploy service account; cross-check the pipeline/GitOps to find the exact commit or image digest.

Do not conclude "the Service is broken" just because endpoints are empty: the Service may be healthy while no Ready Pod exists to receive traffic.

### Scenario C: Deployment command fails with Forbidden

1. The deployer receives `Error from server (Forbidden)` when submitting a change.
2. Deployment `generation` and Conditions do not change; **no new Events** may appear on the workload because the request was rejected before persisting.
3. If auditing is enabled, records with `responseStatus.code=403`, `user.username`, `verb`, and `objectRef` distinguish missing permissions for a user/service account from other operational failures.
4. Check read-only:

   ```bash
   kubectl auth can-i patch deployments -n app
   kubectl auth can-i update deployments -n app
   ```

Modifying RBAC is a sensitive permission change; confirm the exact verb, resource, and namespace actually needed before proposing a grant.

### Quick identification table

| Initial symptom | Condition to inspect | Event to look for | When Audit helps |
| --- | --- | --- | --- |
| Pod `Pending`, no Node assigned | `PodScheduled` | `FailedScheduling` | Need to know who edited resource requests/affinity |
| Pod stuck on volume | `Initialized`, `Ready`, container status | `FailedMount`, `FailedAttachVolume` | Need to trace PVC/Pod creation or edits |
| Pod crash-looping | `ContainersReady`, `Ready`; container status | `BackOff` | Need to trace who changed image/config; also check `kubectl logs --previous` |
| Rollout past deadline | `Available`, `Progressing`, `ReplicaFailure` | Deployment/ReplicaSet/Pod Events | Need to trace deployment API requests |
| Node not ready | Node `Ready`, Pressure Conditions | Related Node/Pod Events | Need to trace cordon/taint API calls if logged |
| API request denied | May be unchanged | May be absent | Inspect `403`, identity, verb, resource |

## 7. Signal-reading workflow during an incident

For an unavailable Deployment, use this evidence-gathering sequence:

```bash
# 1. Confirm cluster and snapshot desired/actual state.
kubectl config current-context
kubectl -n app get deployment web -o wide
kubectl -n app describe deployment web

# 2. Inspect ReplicaSets, Pods, and Node placement.
kubectl -n app get replicasets
kubectl -n app get pods -o wide

# 3. Read detailed status of the failing Pod.
kubectl -n app describe pod web-xxxxx-yyyyy
kubectl -n app get pod web-xxxxx-yyyyy -o yaml

# 4. Scan relevant Events; note creation and repetition times.
kubectl -n app get events --sort-by=.metadata.creationTimestamp
```

Then proceed step by step:

1. **Identify symptom and object:** record namespace, Deployment, ReplicaSet, Pod, UID (if needed), cluster/context, and detection time.
2. **Read Conditions and counters:** what is `False`/`Unknown`, what do `reason`/`message` say, has the controller observed the new generation yet?
3. **Read Events for the exact object:** find Warnings near the failure time, reading full messages and repetition counts; follow up on Node, PVC, and ReplicaSet as needed.
4. **Trace changes via audit if available:** filter by object/namespace/time, check user/service account, verb, and status code; cross-check GitOps/CI/CD.
5. **Verify the hypothesis:** e.g., insufficient CPU requires scheduling evidence; image errors require pull evidence; RBAC errors require Forbidden messages or 403 records.
6. **Propose targeted action and verify afterward:** re-check Conditions, replicas, new Events, app logs, readiness, and traffic. Separate investigative permissions from cluster-modification permissions.

When an incident unfolds rapidly, save key outputs immediately to an authorized incident/ticket system, because Events can expire or be replaced. Strip tokens, Secrets, personal data, and sensitive fields from screenshots/logs before sharing.

## 8. Common pitfalls and safe operational practices

- **Looking only at the `STATUS` column:** `Running` does not guarantee Pod Ready; `Progressing=True` does not guarantee Deployment Available. Read detailed Conditions, replica counts, and causes.
- **Treating Events as absolute truth:** Events can be missing, aggregated, or expired; absence of Events does not rule out failure.
- **Assuming `False` always means broken:** `Node.DiskPressure=False` is normal; interpret Condition semantics per resource type.
- **Reading stale Conditions right after apply:** compare `metadata.generation` with `status.observedGeneration` and allow the controller to reconcile.
- **Confusing audit logs with container logs:** Audit answers *who requested what from the API*; runtime failures require Pod/Node Events, container status, app logs, or kubelet logs (if permitted).
- **Equating audit configuration with accessible data:** backends may be disabled, restricted by policy, past retention, delayed, or unreadable due to permissions.
- **Enabling `RequestResponse` for everything:** risks capturing Secrets or sensitive bodies and increases volume. Use the minimum logging level needed, enforce access control, redact appropriately, and set retention policies.
- **Treating every successful API request as a successful rollout:** HTTP `200` confirms the API server handled the request; controller reconciliation to desired state remains asynchronous and must be verified via Conditions/Events.

In Kubernetes, **desired state** is declared in `spec`; controllers continuously reconcile and reflect outcomes in `status`. Events explain many steps along that journey, while Audit logs add the history of **API server requests** when the cluster records and permits reading them. Reading all three layers properly shifts diagnosis from "Pod broken" to verifiable conclusions such as "scheduler found no Node with enough CPU", "kubelet cannot pull the image", or "pipeline was denied by RBAC", guiding next steps aligned with your operational permissions.
# Reading Events, Conditions, and Audit Logs Based on Cluster Capabilities

## Objectives

In the **Cluster Observability** chapter, safe Kubernetes operations do not stop at checking whether a Pod is `Running`. When a Deployment is unavailable, a Pod is stuck `Pending`, or configuration changes unexpectedly, operators need to coordinate **Events**, **conditions**, and **audit logs** to answer three distinct questions:

- **What just happened to the resource?** Check Kubernetes Events.
- **Does the resource's current state match what is desired?** Check conditions.
- **Who made what request to the Kubernetes API, when, and with what result?** Check audit logs **if the cluster configures recording and permits access**.

After this lesson, you will know how to read, filter, and correlate these three sources; apply them to investigate scheduling, rollout, and resource change issues; recognize retention, permission, and visibility limits across clusters; and align with the Kubernetes module goal of deploying, updating, monitoring, and troubleshooting workloads based on desired state and safe operational principles.

## 1. Three complementary data sources

| Source | Typical data | Question it answers best | Key limitations |
| --- | --- | --- | --- |
| **Kubernetes Event** | `FailedScheduling`, `FailedMount`, `Pulled`, `BackOff`; timestamp, type, reason, message, involved object | "What just occurred during scheduling/operations?" | Events usually have short lifetimes and may be aggregated or omitted; **not a complete audit trail**. |
| **Condition** in `status` | `Ready=False`, `PodScheduled=False`, `Available=False`, `DiskPressure=True` with `reason` and `message` | "What state is the object currently in, and why?" | Primarily a **current state snapshot**, not a full history of state transitions. |
| **API audit log** | Caller, groups, source IP, API action, object, timestamp, response code | "Who called the API to read/create/modify/delete resources?" | Exists only if the control plane has auditing and a matching policy enabled; access location varies by cluster type. |

```mermaid
flowchart TB
    I["Incident: Deployment unavailable"] --> E["Event<br/>FailedScheduling / FailedMount / BackOff"]
    I --> C["Condition<br/>Ready / PodScheduled / Available"]
    I --> A["Audit log (if available)<br/>Who patched/updated/deleted via API?"]
    E --> T["Correlate Pod, namespace,<br/>timestamp, UID"]
    C --> T
    A --> T
    T --> D["Isolate root cause<br/>and decide next step"]
```

The three sources have different semantics:

- Events are **Kubernetes API objects**, usually emitted by the scheduler, kubelet, or controllers.
- Conditions are **fields inside a resource**, commonly under `.status.conditions[]`, updated by controllers or relevant agents.
- Audit logs are records of **requests to the API server**, governed by audit policy and storage backend settings. They are not the same Events viewed uniformly via `kubectl get events`.

An incident may produce Events and conditions without a corresponding audit record; conversely, a successful API request may produce an audit record without generating a notable Event.

## 2. Confirming the right cluster, namespace, and read permissions

Before investigating, check your context to avoid analyzing the wrong cluster:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get namespaces
kubectl get pods -n shop
```

In the following examples, `shop` is an illustrative namespace; replace it with your actual namespace. `checkout-api` and `checkout-api-abc123` are also examples, not objects guaranteed to exist in your cluster.

Check the permissions of your current kubectl identity:

```bash
kubectl auth can-i list events -n shop
kubectl auth can-i get pods -n shop
kubectl auth can-i get deployments -n shop
kubectl auth can-i get nodes
```

`yes` or `no` reflects whether the **current identity** can perform the queried action. Audit log access is usually controlled outside `kubectl auth can-i`, such as via cluster management platform permissions or log collection systems.

If you receive `Forbidden`, identify the specific permissions required and request least-privilege access from an administrator. Never assume you can access the control plane or audit logs.

## 3. Reading Kubernetes Events

### 3.1. Viewing Events by namespace and scope

Common commands:

```bash
# Events in one namespace, sorted by Event object creation time
kubectl get events -n shop --sort-by=.metadata.creationTimestamp

# Warning Events only
kubectl get events -n shop \
  --field-selector type=Warning \
  --sort-by=.metadata.creationTimestamp

# Cluster-wide Events if list permission exists across namespaces
kubectl get events -A --sort-by=.metadata.creationTimestamp

# Detailed view of an object and its listed related Events
kubectl describe pod checkout-api-abc123 -n shop
```

To filter Events related to a Pod using **core/v1 Event** fields, you can run:

```bash
kubectl get events -n shop \
  --field-selector involvedObject.kind=Pod,involvedObject.name=checkout-api-abc123 \
  --sort-by=.metadata.creationTimestamp
```

Kubernetes also has the `events.k8s.io/v1` API, which uses fields like `regarding` and `eventTime` instead of some legacy fields. Consequently, field paths in filters or YAML/JSON output may differ depending on the queried API. If a field selector is unsupported on a cluster, `kubectl describe pod` is an accessible starting point for viewing an object's Events.

`kubectl` versions supporting `kubectl events` also offer an Event-focused syntax:

```bash
# Use when your kubectl version supports kubectl events
kubectl events -n shop --types=Warning
kubectl events -n shop --for pod/checkout-api-abc123
kubectl events -n shop --types=Warning --watch
```

Check `kubectl events --help` if your client does not recognize a flag. With `kubectl get events -w`, you can also watch newly observed Event updates while the connection stays open. Both watch methods depend on `watch` permissions and do not recover expired history.

### 3.2. Understanding Event fields

Illustrative table output:

```text
LAST SEEN   TYPE      REASON             OBJECT                         MESSAGE
18s         Warning   FailedScheduling   pod/checkout-api-abc123       0/3 nodes are available: ...
10s         Normal    Scheduled          pod/checkout-api-abc123       Successfully assigned ...
5s          Warning   FailedMount        pod/checkout-api-abc123       MountVolume.SetUp failed ...
```

Read across:

1. **Object/Regarding**: which resource the event attaches to; verify the specific namespace and Pod.
2. **Type**: usually `Normal` or `Warning`. `Warning` helps prioritize investigation, though not every `Normal` event is unimportant.
3. **Reason**: short code provided by the emitting component, e.g. `FailedScheduling`.
4. **Message/Note**: detailed explanation, such as no node matching `nodeSelector`, volume mount failure, or image pull failure.
5. **Time and count**: similar Events may be aggregated, incrementing a counter and updating the last-observed time.

Exact fields vary by API version; for instance, core/v1 may provide `firstTimestamp`, `lastTimestamp`, `count`, and `involvedObject`, whereas `events.k8s.io/v1` uses `eventTime`, `series`, and `regarding`. You can inspect the actual schema:

```bash
kubectl get events -n shop -o yaml
kubectl get events -n shop -o json
```

**Watch out for timestamps:** `--sort-by=.metadata.creationTimestamp` sorts by **Event object creation time**, which may not reflect the latest occurrence of an aggregated Event. Use "last seen" or actual observation timestamps when building an accurate timeline.

### 3.3. What Events are good for and what they miss

Familiar signals:

| Event reason | Initial investigation direction |
| --- | --- |
| `FailedScheduling` | CPU/RAM resources, taint/toleration, node affinity, node selector, quotas, or scheduling constraints |
| `FailedMount` | PVC, Secret/ConfigMap, CSI driver, mount permissions, or node |
| `ErrImagePull` / `ImagePullBackOff` | Image name, registry, pull credentials, network reachability to registry |
| `BackOff` | Container restarting repeatedly; inspect `kubectl logs --previous` and container status |
| `Unhealthy` | Liveness/readiness/startup probe failing; inspect probe config and application |
| `Killing` | Kubelet stopping container; check reason and context before concluding |

Do not treat Events as long-term forensic data. Kubernetes can configure short Event retention—such as roughly one hour in typical API server defaults; exact values depend on the cluster. Once Events expire, are cleaned up, or are not emitted, `kubectl get events` may not show what happened earlier.

## 4. Reading Pod, Deployment, and Node conditions

### 4.1. Conditions are part of resource status

A condition typically includes:

| Field | Meaning |
| --- | --- |
| `type` | Condition category, e.g. `Ready`, `Available`, `PodScheduled` |
| `status` | `True`, `False`, or `Unknown` |
| `reason` | Short machine-readable reason set by the status-updating component |
| `message` | Additional explanatory or diagnostic message |
| `lastTransitionTime` | Most recent time the condition value changed, if the resource API provides it |

Conditions are not a historical event log. A condition can remain `False` for many minutes while `lastTransitionTime` stays unchanged even as the controller keeps evaluating. Some resources also include `observedGeneration` to indicate which spec version the status was computed from.

### 4.2. Pod conditions

Inspect overall status:

```bash
kubectl get pod checkout-api-abc123 -n shop -o wide
kubectl describe pod checkout-api-abc123 -n shop
```

List each condition, status, reason, and message clearly:

```bash
kubectl get pod checkout-api-abc123 -n shop \
  -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.message}{"\n"}{end}'
```

Common Pod conditions include:

- `PodScheduled`: whether the scheduler has placed the Pod onto a node.
- `Initialized`: whether required init containers have completed initialization conditions (semantics may depend on sidecar-style init containers).
- `ContainersReady`: whether application containers are ready.
- `Ready`: whether the Pod is ready to receive traffic under readiness checks and additional configured gates.

**`phase=Running` does not equal `Ready=True`.** Containers can be running while readiness probes fail, so Services should not route traffic to the Pod yet.

Illustrative simplified output:

```text
PodScheduled     False   Unschedulable   0/3 nodes are available: ...
Initialized      True
Ready            False   ContainersNotReady   containers with unready status: [app]
```

In practice, some conditions may not appear yet or may differ from the example depending on orchestration progress and resource API.

### 4.3. Deployment conditions and rollout progress

```bash
kubectl get deployment checkout-api -n shop
kubectl describe deployment checkout-api -n shop

kubectl get deployment checkout-api -n shop \
  -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.message}{"\n"}{end}'

kubectl rollout status deployment/checkout-api -n shop --timeout=90s
```

Common Deployment conditions:

| Condition | Reading tip |
| --- | --- |
| `Available` | `True` when Deployment achieves minimum availability per strategy and current replicas |
| `Progressing` | Reflects rollout progress; always check `reason` and actual replica counts |
| `ReplicaFailure` | Controller failed creating/deleting replicas, possibly due to quota or permissions |

It is essential to compare **desired** and **observed**: `.spec.replicas`, `.status.replicas`, `.status.readyReplicas`, `.status.availableReplicas`, and `.status.updatedReplicas`.

```bash
kubectl get deployment checkout-api -n shop \
  -o jsonpath='{.spec.replicas}{" desired, "}{.status.readyReplicas}{" ready, "}{.status.availableReplicas}{" available\n"}'

kubectl get deployment checkout-api -n shop \
  -o jsonpath='{.metadata.generation}{" spec generation / "}{.status.observedGeneration}{" observed generation\n"}'
```

If `observedGeneration` is smaller than `metadata.generation`, the controller may not have finished processing the new spec; do not jump to treating the displayed conditions as the final outcome of a newly submitted change.

### 4.4. Node conditions

During scheduling failures or node instability, Node conditions add context:

```bash
kubectl get nodes
kubectl describe node <node-name>

kubectl get node <node-name> \
  -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.message}{"\n"}{end}'
```

Common conditions: `Ready`, `MemoryPressure`, `DiskPressure`, and `PIDPressure`. `Ready=False/Unknown` may indicate the node is unhealthy or unreachable; `DiskPressure=True` indicates the node is under disk pressure. Read `reason`, `message`, Events, and node metrics together to understand the cause.

Reading Nodes is a cluster-scoped permission and may be restricted by RBAC.

### 4.5. Waiting for conditions instead of polling manually

When you need to verify readiness of a specific Pod:

```bash
kubectl wait -n shop --for=condition=Ready \
  pod/checkout-api-abc123 --timeout=90s
```

Or wait on a Deployment condition:

```bash
kubectl wait -n shop --for=condition=Available \
  deployment/checkout-api --timeout=90s
```

`kubectl wait` exits when the condition is met or times out; it does not explain why a failure occurred. If it times out, return to `describe`, conditions, and Events for analysis.

## 5. Reading Kubernetes API audit logs when supported by the cluster

### 5.1. What activity do audit logs capture?

Kubernetes API server auditing records requests sent to the API server according to an **audit policy**. Records can help determine:

- Caller: `user.username`, `user.groups`; identity may be a human user, ServiceAccount, or system component.
- Action: `verb` such as `get`, `list`, `create`, `update`, `patch`, `delete`.
- Object: `objectRef.resource`, `objectRef.namespace`, `objectRef.name`; or `requestURI` when a full objectRef is absent.
- Timing and outcome: `requestReceivedTimestamp`, `stageTimestamp`, `responseStatus.code`, `stage`.
- Source access: `sourceIPs`, `userAgent`; availability depends on request context.

**Illustrative synthetic example** of a `Metadata`-level audit record:

```json
{
  "kind": "Event",
  "apiVersion": "audit.k8s.io/v1",
  "level": "Metadata",
  "auditID": "6e317514-4f6a-44fb-8ce4-2dfd0187dc25",
  "stage": "ResponseComplete",
  "requestURI": "/apis/apps/v1/namespaces/shop/deployments/checkout-api",
  "verb": "patch",
  "user": {
    "username": "operator@example.com",
    "groups": ["developers"]
  },
  "sourceIPs": ["192.0.2.10"],
  "objectRef": {
    "resource": "deployments",
    "namespace": "shop",
    "name": "checkout-api",
    "apiGroup": "apps",
    "apiVersion": "v1"
  },
  "responseStatus": {
    "metadata": {},
    "code": 200
  },
  "requestReceivedTimestamp": "2026-11-29T02:10:15Z",
  "stageTimestamp": "2026-11-29T02:10:15Z"
}
```

The record above shows a Deployment `patch` request handled by the API server with status `200`. It **does not prove** that new Pods became ready: that requires checking the rollout, Deployment conditions, Pod conditions, and Events after the modification time.

### 5.2. Dependence on policy, backend, and cluster type

Audit logs may **not exist** if auditing is not enabled, the policy excludes the matching request, or records have passed retention. Kubernetes supports main audit policy levels:

| Audit level | Information that may be recorded |
| --- | --- |
| `None` | Do not log audit records for matching requests |
| `Metadata` | Request and response metadata without request/response bodies |
| `Request` | Metadata plus request body, excluding response body |
| `RequestResponse` | Metadata plus request and response bodies (where applicable) |

Auditing includes stages such as `RequestReceived`, `ResponseStarted`, `ResponseComplete`, and `Panic`. Policies may omit some stages; one request can emit multiple records by stage if configured. Never count audit lines as unique operations without correlating `auditID` and `stage`.

Where to look depends on the operational model:

| Cluster model | Where to find audit logs |
| --- | --- |
| **Self-managed** | Check kube-apiserver `--audit-policy-file` and audit backend file (e.g. `--audit-log-path`) or webhook; locate destination per admin permissions |
| **Managed Kubernetes** | Check provider documentation and console; control-plane audit usually must be enabled/selected and routed to the corresponding log service |
| **Clusters integrated with logging/SIEM** | Search the ingested store by tenant/cluster, timeframe, and granted access permissions |

**There is no standard `kubectl get audit-logs` command across clusters.** `kubectl get events` displays Kubernetes Events, not audit logs. Running `kubectl logs` on application Pods is also not a default way to fetch control-plane audit logs, especially on managed clusters.

When lacking permission to view control-plane settings, ask your administrator: whether API auditing is enabled, which resources/verbs the policy logs, where the backend stores them, how long they are retained, and who has access.

### 5.3. Querying audit logs for a specific question

Example question: **"Who modified Deployment `checkout-api` between 09:00 and 09:15?"**

From an authorized audit logging system:

1. Select the exact **cluster** and time window, aligning timezones.
2. Filter `objectRef.namespace=shop`, `objectRef.resource=deployments`, `objectRef.name=checkout-api`. If `objectRef` is missing, also inspect `requestURI`.
3. Look for `verb=patch` or `update`; consider `create`/`delete` if investigating resource replacement.
4. Read `user.username`, `sourceIPs`, `userAgent`, `responseStatus.code`; prefer stage `ResponseComplete` for the final result.
5. Use `auditID` to group stages of the same request; correlate timestamps with `.metadata.generation`, rollouts, new Pods, and Events.

If you have an authorized exported **JSON Lines** audit file and `jq` locally, you can filter by standard fields:

```bash
jq 'select(.objectRef.namespace == "shop"
  and .objectRef.resource == "deployments"
  and .objectRef.name == "checkout-api"
  and (.verb == "patch" or .verb == "update"))
  | {stageTimestamp, auditID, stage, verb, user: .user.username,
     code: .responseStatus.code}' audit.jsonl
```

This example applies only to an existing JSON Lines file; it is not a direct audit query command for every cluster. Some cloud services wrap audit records in custom schemas, requiring mapping to equivalent fields.

### 5.4. Limitations and risks when reading audit logs

- **Policy determines coverage.** Not finding a record does not prove no one called the API.
- **Response code reflects API-layer outcome.** `403` usually indicates authorization denial; `200` or `201` shows the API accepted the request, though the workload may still fail to reach desired state.
- **Audit content can be sensitive.** `Request` or `RequestResponse` levels risk recording resource payloads, including sensitive data depending on policy. Enforce access controls, redaction, and retention accordingly.
- **Auditing does not cover non-API changes.** Node issues, internal processes, or app logs require their respective observability sources.
- **Retention is finite.** Multi-day investigations or compliance auditing require export and retention configured to match those requirements.

## 6. Combined troubleshooting workflows

### Scenario A — Pod stuck `Pending` too long

1. `kubectl get pod` and `kubectl describe pod` to check whether a node has been assigned.
2. Read `PodScheduled` and `reason`; if `False/Unschedulable`, record the message.
3. Check `FailedScheduling` in Events for specific reasons like insufficient resources, taints, or node selectors.
4. Inspect Node conditions, labels, taints, and resources (within permitted scope).
5. Adjust workload config or cluster capacity via change procedures; then watch new conditions/Events.

Audit logs are rarely the first step here. Only if you suspect someone recently edited `nodeSelector` or `tolerations` should you check audit logs if available.

### Scenario B — Deployment rolls out, but Pods are not ready

```bash
kubectl get deployment checkout-api -n shop
kubectl describe deployment checkout-api -n shop
kubectl get pods -n shop -l app=checkout-api -o wide
kubectl get events -n shop --field-selector type=Warning \
  --sort-by=.metadata.creationTimestamp
```

Read `Available`/`Progressing` on the Deployment, comparing `readyReplicas` and `observedGeneration`. Pick the exact new Pod to inspect `Ready`, `ContainersReady`, and Events. If containers crash, read application logs, including `kubectl logs -p` when a previous instance exists. Only if you suspect an unscheduled change triggered the rollout should you pivot to audit logs for Deployment `patch`/`update`.

### Scenario C — Resource deleted unexpectedly

Events and conditions are usually **insufficient** to reconstruct history after an object disappears. Check controller status and replacement resources, then query audit logs by `delete`, `objectRef`, and `auditID` if policy and retention permit. Cross-check GitOps, CI/CD, or change management records if used by your organization.

### Signal selection table during investigations

| Question | Priority source | Supplementary source |
| --- | --- | --- |
| "Why hasn't the Pod been scheduled yet?" | `PodScheduled` and `FailedScheduling` Event | Node conditions, Node labels/taints |
| "Why is the Pod Running but not receiving traffic?" | `Ready`, `ContainersReady`, readiness probe | `Unhealthy` Event, app logs, Service/EndpointSlice |
| "Why hasn't the rollout finished?" | Deployment conditions and replica counts | Pod conditions, Events, container logs |
| "Who patched the Deployment?" | API audit logs **if enabled and retained** | CD/GitOps history, post-change object state |
| "Who sent the Forbidden API request?" | Audit `user`, `verb`, `responseStatus` if available | `kubectl auth can-i` for the tested identity |

## 7. Practice: reproducing `FailedScheduling` and reading conditions/Events

This lab creates a Pod that cannot be scheduled because `nodeSelector` matches no node. It avoids intentionally crashing containers or altering Nodes. Run only on a learning cluster where you have permission to create namespaces/Pods.

### 7.1. Set up the environment

```bash
kubectl create namespace observability-lab
```

Save the following manifest as `pending-demo.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: pending-demo
  namespace: observability-lab
  labels:
    app: observability-demo
spec:
  nodeSelector:
    training.example.invalid/schedule: "never-matched"
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
```

Apply it:

```bash
kubectl apply -f pending-demo.yaml
kubectl get pod pending-demo -n observability-lab -o wide
```

This input assumes no Node carries label `training.example.invalid/schedule=never-matched`; if a Node happens to have that label, choose another unused key/value pair. With no match, the Pod stays `Pending` and is not assigned a node by the scheduler.

### 7.2. Correlate Events and conditions

```bash
# Read Pod details and Events section
kubectl describe pod pending-demo -n observability-lab

# Read Events in creation order
kubectl get events -n observability-lab \
  --sort-by=.metadata.creationTimestamp

# Read Pod conditions
kubectl get pod pending-demo -n observability-lab \
  -o jsonpath='{range .status.conditions[*]}{.type}{" = "}{.status}{"; "}{.reason}{"; "}{.message}{"\n"}{end}'
```

Expected observations once the scheduler processes the Pod:

- Condition `PodScheduled=False` with `reason=Unschedulable`.
- Event `Warning/FailedScheduling` stating no Node matches selector/affinity (exact wording and node counts vary by cluster).
- `kubectl get pod` shows `Pending`, though that status alone does not convey the full cause.

Conditions may update before or after Events appear; if data is not visible yet, re-check after the scheduler runs its cycle and verify `get/list` permissions.

### 7.3. Demonstrating conditional audit trail

Add an annotation to the Pod; this modifies metadata via the API but is **not intended to make the Pod schedulable**:

```bash
kubectl annotate pod pending-demo -n observability-lab \
  exercise=reviewed --overwrite
```

If the cluster has audit logging, a policy capturing Pod `patch` requests, and you have access to the audit backend, filter by namespace `observability-lab`, name `pending-demo`, `verb=patch`, and execution time. From there, verify the acting identity and response status code.

If no suitable audit log exists, **do not treat the lab as failed**: that reflects the cluster's observability limits or configuration, which should be documented clearly. A successful annotation update also does not necessarily generate a Kubernetes Event.

### 7.4. Clean up lab resources

```bash
kubectl delete pod pending-demo -n observability-lab
kubectl delete namespace observability-lab
```

Delete the namespace only when you created it specifically for this lab and no other resources need to be kept.

## 8. Common misinterpretation pitfalls

| Symptom | What to verify |
| --- | --- |
| No Events visible | Correct cluster/namespace? Did Events expire or did the controller not emit one? Do you have `list` permission? |
| `FailedScheduling` Event expired but Pod stays `Pending` | Events may have been aggregated/expired; check `PodScheduled` and current scheduler state. |
| `Ready=True` on one Pod yet Deployment lacks replicas | Check remaining Pods, `readyReplicas`, `availableReplicas`, `observedGeneration`, and Deployment conditions. |
| Deployment `Progressing=True` yet rollout unfinished | `Progressing` does not guarantee completion; check `reason`, replicas, and `kubectl rollout status`. |
| No audit record for a known action | Check audit policy, backend, cluster, time range, retention, stage, and access permissions. |
| Multiple audit lines for one action | A single API request can generate multiple stages; correlate using `auditID`. |
| Three sources show differing timestamps | Check UTC/timezone, creation time vs. last-observed time, and collection lag. |
| `Forbidden` when reading events or nodes | Identify required `get/list/watch` permissions and request least-privilege access. |

To protect production environments, start with read commands (`get`, `describe`); any `annotate`, `apply`, or `delete` lab actions must be run only in permitted environments. When sharing investigation results, redact tokens, internal IPs, sensitive identities, and request/response fields containing confidential data.

## 9. Quick reference

| Goal | Command or place to look |
| --- | --- |
| List Events | `kubectl get events -n <ns> --sort-by=.metadata.creationTimestamp` |
| Warning Events only | `kubectl get events -n <ns> --field-selector type=Warning` |
| Pod-related Events | `kubectl describe pod <pod> -n <ns>` |
| Pod Conditions | `kubectl get pod <pod> -n <ns> -o jsonpath='{.status.conditions}'` |
| Deployment Conditions | `kubectl describe deployment <name> -n <ns>` |
| Node Conditions | `kubectl describe node <node>` |
| Who called the API to edit/delete resources? | Query the **API audit log backend if enabled, logged, and accessible on the cluster** |
| Wait for Pod readiness | `kubectl wait --for=condition=Ready pod/<pod> -n <ns> --timeout=90s` |

During an investigation, keep the same **cluster, namespace, resource name/UID, and time range** aligned across all sources. Events explain emerging symptoms, conditions state what controllers currently report, and audit logs trace API actions according to the cluster's actual capabilities.

### Kubernetes references

- [Kubernetes Events (`kubectl events`)](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_events/)
- [`kubectl describe`](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_describe/)
- [Pod Conditions](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-conditions)
- [Nodes and Conditions](https://kubernetes.io/docs/concepts/architecture/nodes/#condition)
- [Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/)
