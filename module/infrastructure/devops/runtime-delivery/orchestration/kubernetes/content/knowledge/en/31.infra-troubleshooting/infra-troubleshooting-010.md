# Slow API Server, Failing Webhooks, and Control Plane Overload

When the Kubernetes API Server responds slowly, the impact goes far beyond `kubectl get`. Controllers update status sluggishly, the scheduler receives state late, Horizontal Pod Autoscalers (HPAs) struggle to adjust replicas, rollouts stall, and GitOps or CI/CD pipelines fail. A frequent culprit is an unresponsive or slow **admission webhook**; other causes include **slow etcd**, **API Priority and Fairness (APF) queuing/throttling**, **excessive client request volume**, or **control plane resource exhaustion**.

This lesson belongs to the **Infrastructure Troubleshooting** chapter in the Kubernetes module. The objective is to distinguish latency sources, reduce service impact, and restore orchestration flows under **desired-state** principles. Diagnosing a slow API requires measurable signals, understanding the boundaries between API Server, webhooks, etcd, and controllers, and avoiding emergency shortcuts that weaken safety policies.

## 1. Expected Outcomes

After this lesson, you will be able to:

1. Describe the basic lifecycle of a Kubernetes API request from client through authentication, authorization, admission, storage, and controllers.
2. Distinguish an **unavailable** API Server, a **reachable but slow** API Server, webhook **timeouts/denials**, APF **queuing/rejections**, and **slow etcd reads/writes**.
3. Check `readyz`, webhook configurations, Service/EndpointSlices, certificates, and connectivity from the control plane.
4. Read metrics on request latency, error rates, APF, webhooks, etcd, and control plane resources to pinpoint bottlenecks.
5. Follow an impact-driven diagnostic runbook with verification and rollback plans.
6. Avoid high-risk actions such as deleting webhooks, disabling admission, or granting cluster-wide privileges before confirming root cause.

## 2. What Does an API Request Pass Through?

Running `kubectl apply` sends a request to the Kubernetes API Server. At a high level, the API Server authenticates identity and checks authorization, applies relevant admission policies, processes the resource, and persists state to the backing store (for standard Kubernetes resources, **etcd**). Controllers watch the new state and reconcile **desired state** with **observed state**.

```mermaid
flowchart TD
    C["kubectl / GitOps / CI / controllers"] --> L["Load balancer / API endpoint"]
    L --> A["kube-apiserver<br/>authn + authz"]
    A --> Q["API Priority and Fairness<br/>classification and queuing"]
    Q --> M{"Does request require<br/>admission webhook?"}
    M -->|"Yes"| W["Mutating/Validating webhook<br/>via Service or URL"]
    W --> H["Validate and process object"]
    M -->|"No"| H
    H --> E["etcd / storage layer"]
    E --> R["API response"]
    E -.-> O["Controllers / scheduler via watch"]
    O --> N["Nodes and workloads reconciled"]
    W -.-> P["DNS, Service endpoints, TLS,<br/>network from control plane"]
```

This diagram is simplified for fault isolation and does not represent the exact ordering of every internal handler. For **aggregated APIs** (`APIService`), the API Server may proxy requests to an extension API server; not every GET/LIST invokes a webhook and not every request hits etcd identically. Admission webhooks matter most on **CREATE, UPDATE, DELETE, and CONNECT** operations matching webhook rules; standard GET/LIST calls do not typically trigger admission webhooks.

### Distinguishing three latency patterns

| Symptom | Likely Suspect | First Clue to Check |
|---|---|---|
| Many `kubectl get` or `kubectl list` commands are slow | API Server, APF, etcd, network to API endpoint, or huge object lists | Compare health endpoints, small GET/LIST timings, API Server and client metrics |
| Only `kubectl apply`, resource create/edit, or rollouts report `failed calling webhook` | Admission webhook, Service/EndpointSlice, TLS, timeout, or policy deny | Read exact `webhook name`, `service`, `operation`, `timeout`, `failurePolicy` |
| HTTP `429 Too Many Requests` or rising APF queues | Capacity exhausted in corresponding priority level/flow | Inspect APF rejected/queued metrics, client traffic, fairness, and logs/metrics |
| Widespread `500`, `503`, `context deadline exceeded` errors | API/etcd/network/control plane overload or outage | `readyz`, request rate/latency, etcd, resources, logs, and recent changes |
| `kubectl get --raw /readyz` succeeds yet mutating requests are slow | API is alive while specific processing paths are congested | Latency by `verb`/`resource`, webhooks, APF, etcd |

**Important:** `readyz` reflects API Server readiness checks only—it does not guarantee every API meets its SLO. A single HTTP 200 probe response does not disprove high p99 latency or selective webhook slowdowns.

## 3. Confirm Blast Radius Before Making Changes

Ask three initial questions:

1. **How many users and components are affected?** Just one workstation CLI, or also controllers, HPA, rollouts, operators, and GitOps?
2. **Which operations fail?** GET/LIST/WATCH; POST/PATCH/UPDATE/DELETE; core Kubernetes resources or an extension CRD/API?
3. **When did errors start?** After a cluster upgrade, webhook installation, replica scale-up, new operator deployment, network policy/TLS change, or traffic spike?

Run **lightweight, timeout-bounded** probes from an authorized environment:

```bash
# Confirm context so you do not inspect the wrong cluster.
kubectl config current-context

# API Server readiness/liveness; endpoints may be restricted by RBAC/ACL.
kubectl --request-timeout=8s get --raw='/readyz?verbose'
kubectl --request-timeout=8s get --raw='/livez?verbose'

# A small read, avoiding massive list queries.
kubectl --request-timeout=8s get namespace default

# If permissions allow, inspect API aggregation.
kubectl --request-timeout=8s get apiservice
```

Never default to `kubectl get pods -A`, `kubectl get all -A`, or tight `watch` loops while the API is already overloaded. Cluster-wide list queries can make congestion worse. If `default` does not exist or you lack GET namespace permissions, choose a small resource you are allowed to read; `Forbidden` is not proof that the API is down.

### Reading results layer by layer

- **Connection never reaches API Server:** DNS error, TCP timeout, TLS handshake, certificate mismatch; check `kubeconfig`, proxy, VPN, load balancer, or API endpoint.
- **HTTP 401/403:** authentication or authorization replied; do not declare the API "dead". Check identity and RBAC.
- **HTTP 429:** client throttled or rejected from queue; check APF, request rate, and priority levels.
- **HTTP 500/503/504 or timeout:** check API Server, webhook, etcd, and network traces. A 504 inside a webhook error message can also originate from the API Server's own call to the webhook backend.
- **Only create/edit commands fail:** leans toward admission/policy; a successful GET does not prove webhook backends are healthy.

Record timestamps, endpoints, verb/resource, response codes, error messages, retries, latency, and namespace scope. **Never** paste bearer tokens, cookies, client certificates, complete `kubeconfig` files, or Secret contents into tickets/logs. High CLI verbosity flags can expose sensitive headers; use them only under redaction procedures.

## 4. Admission Webhooks: Where CREATE/UPDATE Can Be Blocked

### 4.1. Mutating and Validating webhooks

An admission webhook is an extension invoked by `kube-apiserver` to inspect requests creating, modifying, or deleting resources. There are two types:

| Component | Function | Example |
|---|---|---|
| **MutatingAdmissionWebhook** | Can modify the submitted object before persistence | Inject sidecars, add labels, normalize defaults |
| **ValidatingAdmissionWebhook** | Accepts or rejects per policy; does not directly modify the object | Validate network config, image policies, security requirements |

Webhook rules scope `operations`, `apiGroups`, `apiVersions`, `resources`, and `scope`. `namespaceSelector`, `objectSelector`, and `matchConditions` (if supported by cluster version/config) further narrow which requests a webhook handles. Thus, **a broken webhook does not necessarily break every request in the cluster**.

Mutating and validating webhooks differ in execution order and latency impact. Multiple mutating webhooks execute sequentially and can accumulate latency; validating webhooks may execute concurrently depending on processing paths. Do not simply sum all webhook timeouts to estimate exact request duration: actual timing also depends on invocation timing, network path, retries, and outer timeouts.

### 4.2. `failurePolicy` and `timeoutSeconds`

```yaml
# Excerpt from an entry in webhooks[] of an admission configuration.
name: policy.example.internal
failurePolicy: Fail
timeoutSeconds: 5
clientConfig:
  service:
    name: policy-webhook
    namespace: policy-system
    path: /validate
    port: 443
  caBundle: <base64-ca-bundle>
```

- `timeoutSeconds` caps how long the API Server waits for the webhook call; valid values typically range from **1 to 30 seconds**, defaulting to **10 seconds** if omitted.
- `failurePolicy: Fail` causes matching requests to fail when the webhook cannot be reached or fails under supported error conditions. This is **fail-closed** behavior; it protects policy enforcement yet can block resource creation/updates broadly.
- `failurePolicy: Ignore` allows requests to proceed when the webhook errors or times out (**fail-open**); it does not ignore an explicit **deny** decision returned by a reachable webhook.
- `caBundle` must match the webhook server's certificate, and hostname verification must match the Service name used in configuration.

**Never flip all webhooks to `Ignore` just to clear errors immediately.** Doing so bypasses admission controls over security, data integrity, or deployment policies. If an emergency exception is genuinely required, document the exact webhook, request scope, impact, approver, expiration, and restoration plan.

### 4.3. Inspecting webhook configurations

```bash
# List webhook configuration names; requires cluster-scoped read access.
kubectl get mutatingwebhookconfigurations
kubectl get validatingwebhookconfigurations

# Select the exact configuration containing the webhook name from the error.
kubectl get validatingwebhookconfiguration <config-name> -o yaml
kubectl describe validatingwebhookconfiguration <config-name>

# If the error comes from a mutating webhook:
kubectl get mutatingwebhookconfiguration <config-name> -o yaml
```

Distinguish the **configuration object name** (`metadata.name`) from the **webhook name** inside `webhooks[].name`: a single configuration can define multiple webhooks, each with its own Service, timeout, `failurePolicy`, and rules.

Check all seven items: webhook name; matched operations/resources; namespace/object selectors; `failurePolicy`; `timeoutSeconds`; `clientConfig.service` or `clientConfig.url`; and TLS trust (`caBundle`). If a webhook does not match the failing request, do not blame it.

### 4.4. Check backend Service, EndpointSlice, and control plane network

If `clientConfig.service` targets `policy-webhook.policy-system.svc`, run:

```bash
kubectl -n policy-system get service policy-webhook -o yaml
kubectl -n policy-system get endpointslice \
  -l kubernetes.io/service-name=policy-webhook

# Deployment name is an example: identify the real controller first.
kubectl -n policy-system get deployment
kubectl -n policy-system get pods -o wide
kubectl -n policy-system get events --sort-by=.lastTimestamp
```

If the Service has no **ready endpoints**, inspect readiness probes, crashes, image pulls, Service port vs. container port, selectors, and rollout state. If endpoints are ready yet the API Server still times out, check whether the **control plane can reach the Service/backend**. This path originates from `kube-apiserver` to the webhook—which differs from a regular Pod `curl`ing the Service.

In managed clusters, the control plane may sit on a provider-managed private network; firewalls, routing, security groups, or connectivity rules between the control plane and worker Nodes/Services can break calls. A test from an application Pod to the webhook **does not prove** the control plane path works. Rely on platform logs, metrics, diagnostic tools, and documentation to verify.

For `x509: certificate signed by unknown authority`, `certificate has expired`, or hostname mismatch errors, check certificate issuance/rotation and `caBundle`. Never disable TLS verification or trust overly broad CAs just to get past errors; fix the certificate/CA at the source.

## 5. Diagnosing a Slow API Server When No Webhook Errors Appear

### 5.1. Distinguish request latency, APF queuing, and storage latency

A request can be slow due to:

1. **Client ↔ endpoint/API Server network:** DNS, load balancer, TLS, packet loss.
2. **APF:** requests queued, throttled, or rejected when a priority level's concurrency is exhausted.
3. **Admission:** webhooks responding slowly, timing out, or matching many rules.
4. **Inside `kube-apiserver`:** CPU throttling, memory pressure, GC, internal locks/queues, or huge objects.
5. **etcd and storage:** WAL `fsync`, backend commits, leader elections, network between etcd peers, or full quota/disk.
6. **Aggregated API:** proxy to an extension API server is slow or unavailable.
7. **Clients/controllers:** an actor continuously running LIST/PATCH or retrying without backoff, piling load onto the API.

No single measurement isolates every branch. Measure **request rate**, **latency by verb/resource**, **error rate**, **APF queuing**, **webhook duration**, **etcd latency**, and **control plane resources** together.

### 5.2. Reading metrics from monitoring

In clusters where Prometheus/monitoring scrapes control plane metrics, common metrics include:

| Metric | Meaning | Interpretation Notes |
|---|---|---|
| `apiserver_request_total` | Counter of requests to API Server, labeled by `verb`, `resource`, `code` | Which client/controller drove the spike? Correlate with audit/logs or client metrics |
| `apiserver_request_duration_seconds_bucket` | Histogram of API request latency | Compute p95/p99 via `histogram_quantile`; spans multiple stages, not solely etcd |
| `apiserver_current_inflight_requests` | Requests currently in flight at API Server | Read alongside traffic, APF, and saturation |
| `apiserver_flowcontrol_rejected_requests_total` | Requests rejected by APF | Breakdown by priority level/flow schema if labels exist |
| `apiserver_flowcontrol_request_wait_duration_seconds_bucket` | Histogram of APF queue wait times | High queue wait indicates congestion at the flow-control layer |
| `apiserver_admission_webhook_admission_duration_seconds_bucket` | Latency of webhook calls | Compare by webhook and operation; verify cluster version exposes this metric |
| `apiserver_admission_webhook_rejection_count` | Admission webhook rejection count by available labels | Separate valid policy denials from webhook call failures |
| `etcd_request_duration_seconds_bucket` | API Server-side etcd interaction latency | Compare by operation and check etcd's own metrics |
| `etcd_disk_wal_fsync_duration_seconds_bucket` | Synchronous etcd WAL `fsync` latency | Sustained high values often point to slow storage I/O |
| `etcd_disk_backend_commit_duration_seconds_bucket` | etcd backend commit latency | Indicates disk/backend bottleneck |

Exact metric names/labels and availability vary across Kubernetes versions, Prometheus setups, managed control planes, and monitoring stacks. Some metrics are **alpha/disabled by default** in certain versions. Verify which metrics exist in your target environment rather than building dashboards assuming every cluster emits them all.

The PromQL samples below run **in Prometheus or Grafana connected to the metrics source**, not as `kubectl` commands.

**API Server rejected/error request rate by HTTP code:**

```promql
sum by (code, verb, resource) (
  rate(apiserver_request_total{code=~"429|5.."}[5m])
)
```

**p99 latency by verb and resource:**

```promql
histogram_quantile(
  0.99,
  sum by (le, verb, resource) (
    rate(apiserver_request_duration_seconds_bucket[5m])
  )
)
```

**APF queue wait p99 duration (if exposed):**

```promql
histogram_quantile(
  0.99,
  sum by (le, priority_level) (
    rate(apiserver_flowcontrol_request_wait_duration_seconds_bucket[5m])
  )
)
```

**Admission webhook p99 duration:**

```promql
histogram_quantile(
  0.99,
  sum by (le, name) (
    rate(apiserver_admission_webhook_admission_duration_seconds_bucket[5m])
  )
)
```

**etcd interaction p99 duration:**

```promql
histogram_quantile(
  0.99,
  sum by (le, operation) (
    rate(etcd_request_duration_seconds_bucket[5m])
  )
)
```

Verify available labels before using `priority_level`, `name`, or `operation`. Empty query results may mean metrics aren't scraped, were renamed/relabeled, were dropped, or lack permissions—**never assume empty equals zero**. Histogram durations are in **seconds**. When request counts inside the 5m window are very low, p99 becomes noisy; pair with sample counts and real context.

### 5.3. API Priority and Fairness (APF)

APF classifies and regulates API requests using **FlowSchema** and **PriorityLevelConfiguration**. Flows with different priorities receive configured concurrency shares, queuing, or rejection behavior. Under heavy load, clients may receive **429** with retry guidance; some clients also enforce client-side rate limits.

```bash
kubectl get flowschemas
kubectl get prioritylevelconfigurations

# Inspect details only when directly relevant; do not edit without understanding impact.
kubectl describe flowschema <flow-schema-name>
kubectl describe prioritylevelconfiguration <priority-level-name>
```

Inspect alongside `apiserver_flowcontrol_rejected_requests_total`, wait times, and `apiserver_current_inflight_requests`. Controllers aggressively retrying against a slow API amplify load and prolong outages. Clients should use jittered backoff, honor `Retry-After` when present, avoid tight polling, and use watches/informers properly. **Raising `--kube-api-qps` or `--burst` on every controller does not fix congestion**—it can overload the API further.

Never blindly elevate all traffic to an exempt priority or raise APF concurrency during an incident. Unassessed changes can starve critical system flows or push the API Server deeper into overload. Focus on identifying the storming client and protecting essential control loops.

## 6. Slow etcd: Bottleneck in Persisting Desired State

**etcd** stores Kubernetes objects and their state. When etcd suffers leader/quorum issues, disk latency, slow WAL `fsync`, backend commits, snapshot/defrag stalls, quota exhaustion, or network loss between members, many API operations slow down or fail. Already-running workloads may keep serving some traffic, while API state updates, scheduling, and reconciliation degrade.

Key warning signs:

- `etcd_request_duration_seconds` rises in lockstep with API latency.
- `etcd_disk_wal_fsync_duration_seconds` or `etcd_disk_backend_commit_duration_seconds` is high, especially at p99.
- etcd logs report `leader changed`, `request timed out`, `failed to commit proposal`, `database space exceeded`, or quorum/health issues.
- Write operations (POST/PATCH/UPDATE) suffer broadly rather than only on one webhook-guarded resource.

### Inspecting by deployment model

**Self-managed clusters:** control plane/etcd components typically run on control-plane nodes; authorized operators can inspect dashboards, `kube-apiserver`/etcd logs, and disk, CPU, RAM, and network metrics.

```bash
# These commands apply only if control plane components appear
# as mirror/static Pods in kube-system.
kubectl -n kube-system get pods -l component=kube-apiserver
kubectl -n kube-system get pods -l component=etcd
```

**Managed Kubernetes:** providers often hide API Server/etcd Pods and raw logs. Use platform-provided control plane metrics, audit/platform logs, service health dashboards, and support channels rather than concluding "there is no etcd" because `kubectl get pod` returns nothing.

Never run `etcdctl` casually with unverified certificates, delete etcd data, or run defrag/compact/restore during an incident without an approved safe procedure. Backups, snapshots, member/quorum changes, and etcd recovery carry major outage risk and must be executed by authorized administrators following dedicated runbooks.

## 7. Control Plane Overload: Look Beyond CPU

The control plane generally comprises API Server, scheduler, controller manager, and etcd; exact deployment depends on the cluster. When the API Server or storage slows down, the scheduler and controllers receive watches/events late, reconciliation queues back up, and rollouts/HPAs lag. Yet you must distinguish:

- **API Server bottleneck:** request latency/errors, high inflight/queue counts, CPU throttling, memory pressure.
- **etcd bottleneck:** storage latencies, disk `fsync`/backend commit delays, leader/quorum instability.
- **Webhook bottleneck:** selective slowdown on mutating/validating ops; webhook backend lacks replicas, crashes, hits GC, or runs out of connections.
- **Controller/scheduler bottleneck:** reconciliation or scheduling queues grow even while API Server serves GETs cleanly; check controller and scheduler logs/metrics.
- **Client-side congestion:** GitOps, operators, or custom apps continuously calling LIST/PATCH, spiking request rates and APF/API pressure.

### Common high-load scenarios

| Load Source | Symptoms | How to Investigate |
|---|---|---|
| Operator runs `list` repeatedly instead of watching, or retries too fast | High GET/LIST rate, growing APF queues | Audit/client metrics, reconcile frequency, backoff |
| Deployment/Job spawns thousands of Pods rapidly | Surge in POST/UPDATE/DELETE, Event churn, controller backlog | Scale timestamps, Job concurrency, autoscalers, quotas |
| Webhook fails to scale with request volume | Admission latency spikes during rollouts | Webhook HPA, endpoint readiness, CPU/memory, latency/request count |
| CRDs holding huge objects or massive resource/label counts | Large LISTs, costly serialization, slow etcd/storage | Object sizes, pagination, resource design, watch usage |
| Failing `APIService` to aggregated server | Only one discovery/API group slows down or `APIService Available=False` | `kubectl get apiservice`, extension server Service/EndpointSlice/logs |
| Slow etcd disk/network | State reads/writes slow down across multiple resource groups | etcd metrics, storage latency, leader/quorum |

Adding API Server replicas can distribute request load where the architecture supports it, yet **it will not fix** a bottlenecked etcd or an unreachable webhook. Scaling webhook replicas helps only when backend capacity is the bottleneck and endpoints/network/TLS are healthy. Pair every change with before-and-after measurements.

## 8. Layer-by-Layer Webhook Failure Troubleshooting Workflow

Suppose `kubectl apply -f deployment.yaml` fails:

```text
Error from server (InternalError): error when creating "deployment.yaml":
Internal error occurred: failed calling webhook "validate.policy.example":
failed to call webhook: Post "https://policy-webhook.policy-system.svc:443/validate":
context deadline exceeded
```

Read every important piece of the message. Here the **resource creation request** reached the API Server, yet calling webhook `validate.policy.example` timed out. This differs from a webhook actively returning `deny` and differs from a user lacking RBAC permissions.

### Step 1 — Check scope

Identify which requests are affected, their namespaces, and operations; check whether other cluster webhooks share `validate.policy.example`. Both mutating and validating webhooks may match one request; when the error names a specific webhook, start at that configuration.

### Step 2 — Trace to the backend

```bash
kubectl get validatingwebhookconfigurations
kubectl get validatingwebhookconfiguration <config-name> -o yaml
kubectl -n policy-system get svc policy-webhook -o yaml
kubectl -n policy-system get endpointslice \
  -l kubernetes.io/service-name=policy-webhook
kubectl -n policy-system get pods -o wide
```

Verify Service `port` and `targetPort`; Pod labels, selector, readiness, and endpoint count; did a rollout or Node failure wipe out all backends? If ready endpoints exist, gather evidence on the **path from API Server to Service**, including network policies, firewalls between control plane and worker nodes, DNS, TLS, and webhook request-handling capacity.

### Step 3 — Read webhook logs and metrics

```bash
# Example name only; replace with the webhook's actual Deployment.
kubectl -n policy-system logs deployment/policy-webhook --tail=100
kubectl -n policy-system describe deployment policy-webhook
```

Check the webhook's request count, latency, HTTP errors (if instrumented), CPU throttling, memory/OOM, readiness/liveness probes, and TLS/serialization logs. Sometimes the backend is healthy while `timeoutSeconds` is too short for a heavy operation; evaluate admission performance rather than simply raising timeouts and making requests hang longer.

### Step 4 — Choose the smallest fix

- Empty endpoints: fix Pod failures, readiness, Service selector, or webhook rollout.
- Wrong certificate/CA: fix certificate and trust chain via the webhook's rotation workflow.
- Control plane → backend network blocked: restore appropriate routing/firewall rules and check platform restrictions.
- Overloaded backend: reduce per-admission work, optimize caching, scale webhook under control.
- Overly broad matching rules: narrow selectors/rules so the webhook handles only intended resources, **after verifying no policy gaps are introduced**.

If emergency recovery is needed while a `Fail` webhook blocks broad deployments, prioritize restoring the backend. Any temporary `failurePolicy` edit or admission bypass must be approved per security runbook, tightly scoped/time-bounded, and re-verified. **Never delete an entire `MutatingWebhookConfiguration` or `ValidatingWebhookConfiguration` just to bypass errors.**

### Step 5 — Verify results

Retry the request under control, confirm the webhook stops timing out, `kubectl apply` succeeds, Deployments/Jobs reach desired state, no mandatory policies were bypassed, and API errors/latency drop in metrics. Test both allowed requests and requests that should be denied when modifying policy webhooks.

## 9. Runbook for API / Control Plane Overload

This is a practical sequence for production-impacting incidents. All reads and measurements must respect RBAC; mutating steps follow operational change control.

### Phase A — Scope and stabilize the system

1. Record incident timestamp, HTTP errors, request latency, and workload/Service impact. Check Available replicas, ingress/API app error rates, and user impact.
2. Assess blast radius: single workstation or entire cluster; mutating ops only or GET/LIST/WATCH; single namespace/CRD or core resources.
3. Use a few small reads with `--request-timeout` and compare `readyz` against live requests; avoid automated polling loops.
4. Inspect dashboards for `apiserver_request_total`, p99 latency, inflight/APF, webhook admission latency, and etcd metrics over the same timeline.

### Phase B — Choose the branch

```mermaid
flowchart TD
    A["API requests slow or failing"] --> B{"Only CREATE/UPDATE/PATCH<br/>or DELETE affected?"}
    B -->|"Yes, webhook error"| W["Check webhook rules, Service,<br/>EndpointSlice, TLS, network, backend"]
    B -->|"No, many request types"| C{"429 or APF queued/rejected rising?"}
    C -->|"Yes"| F["Isolate request source, rate limits,<br/>FlowSchema/priority levels"]
    C -->|"No"| D{"etcd latency or health abnormal?"}
    D -->|"Yes"| E["Investigate disk, network,<br/>quorum, quota per etcd runbook"]
    D -->|"No"| G["Check API Server CPU/memory,<br/>LB/network, aggregated APIs,<br/>controllers, and client retries"]
    W --> H["Fix root cause + verify"]
    F --> H
    E --> H
    G --> H
```

If webhook failures and APF congestion **coexist**, either one can cause or trigger the other. Never force all symptoms into a single branch when metrics show multiple bottlenecks.

### Phase C — Shed load and recover

Controlled actions by root cause:

- Throttle polling/retries from misbehaving controllers/CI jobs; apply backoff and concurrency caps.
- Pause rollouts/Jobs spawning huge numbers of Pods if they are the load source and business operations permit; assess impact on stateful data systems first.
- Restore webhook backends to clear admission timeouts or TLS errors; optimize admission logic and capacity where genuinely needed.
- Remediate storage/etcd per dedicated administrative runbook, ensuring backups/quorum and safe recovery paths.
- Inspect tools/autoscalers scaling workloads or Nodes and generating extra requests; assess changes so they do not trigger oscillation.

Never edit webhooks, APF, control plane requests, and etcd simultaneously without evidence. Each change should have a measurable goal, a marked timestamp on dashboards, and clear rollback criteria.

### Phase D — Confirm full recovery

API availability is restored when:

- GET/LIST and critical create/update operations complete within SLOs or established baselines.
- HTTP 429/5xx rates drop, and APF queue/rejections and webhook timeouts return to baseline.
- etcd latency, CPU/memory, and health checks show no abnormal signs.
- Scheduler/controllers catch up to desired state; Pods/Deployments/Services genuinely function—not just `readyz = OK`.
- Mandatory admission policies remain active, and any emergency exceptions have been reverted/documented.

## 10. Real-World Scenarios

### Scenario A — GET works smoothly while apply fails

**Symptom:** `kubectl get pods -n demo` responds quickly; `kubectl apply` creating a Deployment reports `failed calling webhook`, `context deadline exceeded`.

**Hypothesis:** a mutating or validating webhook is timing out for that resource/operation. Inspect the exact webhook named in the error; verify its configuration, Service/EndpointSlice, backend logs, TLS, and control plane → Service network path.

**What not to do:** conclude etcd is overloaded just because `kubectl apply` returned HTTP 500; delete the webhook configuration or flip `failurePolicy: Ignore` blindly.

**Verification:** create/update requests succeed; webhook latency/timeouts return to baseline; deny policies still reject invalid manifests.

### Scenario B — All controllers report 429

**Symptom:** GitOps, operators, and autoscalers report `Too Many Requests`, `apiserver_flowcontrol_rejected_requests_total` rises, while `readyz` sometimes still returns OK.

**Hypothesis:** APF is congested due to concurrency limits and heavy callers. Inspect `FlowSchema`/`PriorityLevelConfiguration`, identify the spiking client via audit/client metrics, and check for scaling bursts, Jobs, or retry storms.

**Remediation:** reduce request bursts and fix watch/retry/backoff behavior in the offending client. Consider tuning APF and API Server capacity only after understanding physical resources and stream priorities.

**Verification:** 429s drop, queue waits fall, controllers catch up on reconciliation, and rollouts proceed normally.

### Scenario C — Only one API group fails discovery

**Symptom:** core API queries work cleanly; tools touching an extension API report `ServiceUnavailable` or hang during discovery.

**Hypothesis:** an aggregated extension API server is unhealthy. Run `kubectl get apiservice`, inspect `Available`, its backend Service/EndpointSlice, and extension API server logs; do not lump this with admission webhooks, as it is a different mechanism.

**Verification:** `APIService` returns to Available, queries against that API group succeed, and no other permissions or policies were broken.

### Scenario D — Latency rises across all request types after storage trouble

**Symptom:** API GET/POST/PATCH all slow down together; `etcd_request_duration_seconds`, WAL `fsync`, and backend commits rise; some components report lost leadership or timeouts.

**Hypothesis:** etcd/storage I/O or peer networking is the bottleneck. Gather control plane logs/metrics via authorized channels, check disk capacity and latency, and member/quorum status; on managed clusters, work within provider tools/support.

**Remediation:** execute approved etcd runbooks. Never manually delete DB data, alter quorum, restore snapshots, or relax write durability without a safe plan.

**Verification:** etcd health/latency recovers, API requests return to baseline, and controllers catch up with state.

## 11. Common Diagnostic Traps

| Misconception | Why Is It Wrong? | What to Do Instead |
|---|---|---|
| `readyz` returns 200 so the API is completely fine | Readiness probes do not measure request latency or webhook paths | Measure live GET and mutating requests, p99/errors by verb/resource |
| `kubectl get` is fast so webhooks must be healthy | GET/LIST typically do not trigger admission webhooks | Inspect CREATE/UPDATE failures and webhook matching rules |
| HTTP 403 means API Server is down | 403 can be an accurate authorization denial | Inspect RBAC/identity and response body |
| Every HTTP 500 is caused by etcd | Admission webhooks/aggregation/network can produce 5xx | Read exact error messages and per-path metrics |
| 429 means missing RBAC | 429 usually comes from rate limiting/APF | Inspect APF, retry/backoff, and rising request sources |
| Webhook Pod is Running so it works fine | Pod may not be Ready, Service may lack endpoints, or control plane cannot reach it | Check EndpointSlice, ports, TLS, logs, network path |
| Raising webhook timeout always fixes it | Larger timeouts can prolong hangs and hide bottlenecks | Optimize the backend and control latency first |
| `failurePolicy: Ignore` is a harmless fix | It can allow requests to bypass mandatory admission controls | Restore backend; exceptions require approval and expiration |
| Empty metric means value is 0 | Scrape/permissions/version may not emit that series | Verify targets and available metrics |
| Adding more API Servers definitely cures slowness | Bottleneck may sit in etcd, webhooks, or LB/network | Pinpoint bottleneck from metrics before scaling |

## 12. Long-Term Observability and Impact-Based Alerting

An orchestration dashboard should answer both **control plane health** and **service impact**:

| Group | Signals to Track | How Used |
|---|---|---|
| API Availability | `readyz`, HTTP errors, client/control plane timeouts | Alert on real loss of orchestration capability |
| API Latency | p50/p95/p99 by verb/resource, separate GET/LIST and writes | Detect regressions before errors cascade |
| APF | queued/rejected requests, wait duration, inflight | Detect overload and request starvation |
| Admission | webhook duration, timeouts/rejections, backend endpoint readiness | Separate policy denials from broken webhooks |
| etcd | request duration, WAL `fsync`, backend commit, leader/quorum, disk space | Spot state-persistence risks |
| Workloads | Deployment desired/available replicas, Job backlog, HPA/controller errors | Connect control plane incidents to serving capacity |
| Service | HTTP 5xx, p99 latency, traffic, application SLOs/SLAs | Prioritize mitigation by user impact |

Design alerts with appropriate sustain windows so transient spikes do not cause alert storms. For instance, sustained high API error rates paired with stalled rollouts are far more serious than a single workstation CLI timeout. Alerts for missing scrape targets are equally critical: missing metrics must never be mistaken for a healthy control plane.

When defining SLOs, separate **critical** orchestration controller requests from statistical reads or batch jobs. A legitimate policy denial from a webhook is not always an API availability failure; classify according to system goals and actual labels/logs.

## 13. Self-Check Questions

**1.** Why can `kubectl get deployment` run fast while `kubectl apply` on the same Deployment fails with `context deadline exceeded`?  
**Answer:** GET normally does not invoke admission webhooks. CREATE/UPDATE can match an unresponsive or slow webhook; trace the webhook, Service/EndpointSlice, TLS, backend, and control plane network path.

**2.** `kubectl --request-timeout=8s get --raw='/readyz?verbose'` returns HTTP 200. Does that prove API Server p99 meets SLOs?  
**Answer:** No. Readiness signals endpoint availability; it does not measure p99 across all processing paths. Inspect request latency histograms and run real tests.

**3.** A webhook is configured with `failurePolicy: Fail`, `timeoutSeconds: 5`, and its backend has no ready endpoints. What happens to matching requests?  
**Answer:** the API Server may fail to reach the webhook and reject matching requests on error/timeout. Restoring the backend or Service is the priority; never flip `Fail` to `Ignore` automatically.

**4.** Requests from an operator return 429 and the APF rejected counter spikes after the operator starts polling every 1 second across thousands of objects. What first solution should you evaluate?  
**Answer:** reduce operator load using watches/informers, caching, backoff, and sensible concurrency; re-measure queue/rejections afterward. Do not simply raise QPS/burst for all clients.

**5.** Why does `kubectl -n kube-system get pods -l component=etcd` returning no Pods fail to prove a cluster has no etcd?  
**Answer:** managed control planes may hide internal Pods, and self-managed clusters also vary in deployment models and labels. Rely on permissions, architecture knowledge, and actual observability channels.

**6.** If the webhook backend is reachable from an application Pod yet `kube-apiserver` still times out calling it, what branch remains to check?  
**Answer:** the network path from the **control plane** to the Service/backend, firewalls/routing, TLS trust, ports, and webhook processing capacity. Pod → Service paths differ from API Server → Service paths.

**7.** Dashboards show `apiserver_request_duration_seconds_bucket` rising, with no webhook metrics visible; should you rule out webhooks?  
**Answer:** not yet. Metrics might not be exposed or scraped. Verify metric availability, error messages, webhook config, and backend before ruling them out.

## 14. Operational Takeaways

- **Slow API is a cross-layer symptom:** clients/network, APF, admission webhooks, `kube-apiserver`, etcd, and aggregated APIs can all contribute.
- **Selective failures are strong clues:** `GET/LIST` vs. `CREATE/UPDATE`, one API group vs. whole cluster, one namespace vs. many namespaces.
- **Webhooks require checking both config and path:** matching rules, `failurePolicy`, `timeoutSeconds`, Service/EndpointSlice, TLS, and control plane connectivity.
- **Read metrics together:** request rates, latency, errors, APF waits/rejections, webhook durations, and etcd/storage latency.
- **Manage risk during remediation:** protect admission policies, RBAC, and etcd durability; make targeted, verified changes with rollback plans.
- **Verify recovery down to workloads and services:** healthy API `readyz` is not enough; controllers must reconcile, Deployments must reach Available replicas, and Services must serve users.

### References

- [Kubernetes — Admission Webhook Good Practices](https://kubernetes.io/docs/concepts/cluster-administration/admission-webhooks-good-practices/)
- [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/)
- [Kubernetes — API Priority and Fairness](https://kubernetes.io/docs/concepts/cluster-administration/flow-control/)
- [Kubernetes — API Server Health Endpoints](https://kubernetes.io/docs/reference/using-api/health-checks/)
- [Kubernetes — API Aggregation Layer](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/apiserver-aggregation/)
- [etcd — Monitoring](https://etcd.io/docs/v3.5/metrics/)
