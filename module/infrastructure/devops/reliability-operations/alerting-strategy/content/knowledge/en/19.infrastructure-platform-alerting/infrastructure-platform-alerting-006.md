# Choosing Node, Cluster, and Service Alert Levels in Kubernetes

In **DEVOPS_ALERTING_STRATEGY**, Kubernetes exposes signals across multiple layers: node, control plane/cluster, workload, and the service that users actually call. Choosing the wrong alert level creates two common problems: a minor issue on one node triggers a page even though the service remains healthy, or an incident affecting multiple services fractures into dozens of infrastructure alerts that obscure the blast radius.

Choose the alert level based on the question you need to answer:

- **Node:** What is wrong with a single machine/node, and how much capacity or redundancy does it remove?
- **Cluster:** Are the control plane, networking, storage, or shared cluster capacity threatening multiple workloads?
- **Service:** Are user-facing functions and experience degrading, breaching SLOs, or failing to complete business transactions?

The three levels complement one another. Node and cluster alerts aid root-cause diagnosis, while service-level alerts confirm user impact. Never page independently on every signal across all three layers if they reflect the same underlying failure.

## 1. Distinguishing Alert Scopes in Kubernetes

| Level | Observed Subject | Primary Question | Example Signals |
|---|---|---|---|
| Node | A Kubernetes node and its local resources | Is the node Ready? Are there DiskPressure, MemoryPressure, PIDPressure, or kubelet issues? | Node `NotReady`, filesystem nearly full, kubelet scrape lost |
| Cluster | Control plane and shared resources of a cluster | Can the cluster still safely schedule, allocate, and connect workloads? | API server errors, etcd quorum loss, multiple nodes `NotReady`, capacity exhausted |
| Workload | Deployment, StatefulSet, DaemonSet, pod, or controller | Do ready replicas meet desired state? | Deployment short on replicas, pod crash loop, stalled rollout |
| Service | API, business workflow, or user-facing endpoint | Are user requests succeeding with acceptable latency and completing business workflows? | Error ratio spike, p99 latency above SLO, transaction success drop |

Workload is a helpful intermediate layer for diagnosis. A Deployment missing replicas may be the consequence of insufficient node capacity, image pull errors, or application crashes. Workload alerts should attach `service`/`namespace`/`cluster` labels for routing and correlation with node or cluster signals.

Note: Kubernetes `Service` is a networking object in the API; in this lesson, "service-level alert" refers to the operated service or user journey, not just the `kind: Service` object.

## 2. Choosing the Level by Impact, Not Metric Alone

A node can go `NotReady` without users noticing because workloads are spread across surviving nodes. Conversely, an error in a single pod can cause severe disruption if it is the sole replica for a critical function.

Evaluate four factors together:

1. **Blast radius:** one node, one namespace, one cluster, or multiple services/regions?
2. **Remaining redundancy/capacity:** after losing the component, does the system retain enough replicas, quorum, connections, and headroom?
3. **User impact:** are error rate, latency, transaction success, availability, or SLOs degrading?
4. **Duration and trend:** how long has the issue persisted, and how fast is it spreading or burning error budget?

For instance, a node experiencing `DiskPressure` in a cluster with ample spare capacity may be a technical warning alert. If that node holds multiple replicas of a critical service and losing it leaves the service with only one replica, severity may be higher. If users already see errors or SLO burn rate exceeds thresholds, page on service impact regardless of the node alert's severity.

## 3. When to Alert at the Node Level

Node-level alerts fit localized issues that platform or infrastructure teams can handle directly:

- Node transitions to `NotReady` for a sustained duration.
- `MemoryPressure`, `DiskPressure`, or `PIDPressure` reported by kubelet.
- Filesystem, inode, or ephemeral storage approaching exhaustion.
- Kubelet, container runtime, or node exporter unavailable.
- Sustained CPU, memory, network, or disk saturation.
- Node reboots, kernel issues, or hardware faults that may reduce capacity.

Not every node alert requires paging. Classify by consequence:

| Node Situation | Suggested Response |
|---|---|
| Brief single-node `NotReady`, workloads retain replicas and cluster has capacity | Warning/ticket, monitor and investigate |
| Sustained node `NotReady`, eroding redundancy of a critical service | Page platform team or service owner per policy |
| Multiple nodes `NotReady` together in one cluster | Escalate to cluster-level incident if signs point to a shared cause |
| Node filesystem nearly full without workload impact yet | Warning with cleanup/investigation runbook |
| `DiskPressure` causing evictions or rising service errors | Node alert plus service page if user SLIs are affected |
| `node_exporter` missing data while kubelet and services remain healthy | Telemetry alert; do not conclude the node failed |

### Prometheus Example: Node Not Ready

Using metrics provided by `kube-state-metrics`, you can detect nodes not in the `Ready` state:

```yaml
groups:
- name: kubernetes-node-alerts
  rules:
  - alert: KubernetesNodeNotReady
    expr: kube_node_status_condition{condition="Ready",status="true"} == 0
    for: 5m
    labels:
      alert_scope: node
      severity: warning
      team: platform
    annotations:
      summary: "Node {{ $labels.node }} is not Ready"
      description: "Node has not been Ready for at least 5 minutes in cluster {{ $labels.cluster }}. Check kubelet, runtime, network, and node conditions."
      runbook_url: "https://runbooks.example.invalid/kubernetes/node-not-ready"
```

This is an example; verify your `kube-state-metrics` version and actual labels. Some setups use the label `node`, while some pipelines rename it to `instance` or `exported_node`. Verify that the metric emits a `status="true"` series with value `0` when the condition is false. Add a separate alert for missing target/scrape data; a disappearing series is not the same as `Ready == 0`.

`for: 5m` filters brief Ready flaps, but the duration must reflect detection speed and workload tolerance. For critical nodes or rapid capacity loss, stricter rules may be needed.

## 4. When to Alert at the Cluster Level

Cluster-level alerts fit shared-scope failures or issues likely to degrade multiple workloads:

- Kubernetes API server unavailable or sustained elevated error rate.
- etcd quorum loss, high latency, or database size nearing its limit.
- Scheduler or controller manager down, preventing workload orchestration.
- Multiple nodes `NotReady` or node capacity falling below safe thresholds.
- Widespread cluster network, DNS, or CNI failures.
- Shared storage classes, CSI drivers, or control-plane dependencies unresponsive.
- Total allocatable capacity insufficient for critical workloads or lacking headroom if a node is lost.

Cluster alerts should clearly report which cluster, which shared component is affected, how many workloads/namespaces are at risk, and remaining capacity. Avoid paging on a single isolated control-plane metric without thresholds, sample counts, or evidence of impact.

### Example: Cluster Ready Node Ratio Drops

```yaml
groups:
- name: kubernetes-cluster-alerts
  rules:
  - alert: KubernetesClusterLowReadyNodeRatio
    expr: |
      (
        sum by (cluster) (
          kube_node_status_condition{condition="Ready",status="true"} == 1
        )
        /
        count by (cluster) (
          kube_node_status_condition{condition="Ready",status="true"}
        )
      ) < 0.8
    for: 5m
    labels:
      alert_scope: cluster
      severity: page
      team: platform
    annotations:
      summary: "Cluster {{ $labels.cluster }} Ready node ratio is below 80%"
      description: "Cluster has lost a large fraction of Ready nodes. Verify node count, remaining capacity, affected workloads, and shared cause."
      runbook_url: "https://runbooks.example.invalid/kubernetes/cluster-capacity"
```

The 80% threshold is an example. Calculate it from cluster size, node pools, failure domains, redundancy levels, and real capacity. Losing 1 node in a 5-node cluster yields 80%, which has a very different impact from losing 20 nodes in a 100-node cluster; both still require inspecting workload placement and fault tolerance.

The expression above assumes each node has a series for `Ready=true` with a consistent `cluster` label. If series disappear when nodes vanish or labels differ, the denominator will be wrong; verify with real data and add inventory/missing-scrape alerts.

### Example: API Server Errors

You can track Kubernetes API server 5xx error ratio per cluster:

```promql
sum by (cluster) (rate(apiserver_request_total{code=~"5.."}[5m]))
/
sum by (cluster) (rate(apiserver_request_total[5m]))
```

This signal requires thresholds grounded in baselines and traffic. On low-traffic clusters, ratios can swing wildly; apply a minimum request guard, longer windows, or supporting signals such as API server availability, request latency, and controller errors. Never page when the denominator is 0 or telemetry disappears without a separate no-data branch.

## 5. When to Alert at the Workload Level

Workload-level alerts detect rollout issues and failures to maintain desired state:

- Deployment missing available replicas for a sustained period.
- StatefulSet failing to reach desired ready replicas.
- Pods restarting repeatedly or in `CrashLoopBackOff`.
- Rollouts stalled, failing to progress within the allowed deadline.
- Pods `Pending` due to insufficient resources, affinity, taints/tolerations, or unbound PVCs.
- DaemonSets not running on required nodes.

Do not page for individual pod restarts if the Deployment retains enough replicas and users are unaffected. Group by workload and cluster, and pair with service-level alerts to confirm when functionality truly degrades.

For example, `kube_deployment_status_replicas_available` and `kube_deployment_spec_replicas` can detect missing replicas:

```promql
kube_deployment_status_replicas_available
<
kube_deployment_spec_replicas
```

In production rules, filter by `namespace`/`cluster`/`service`, add an appropriate `for` duration, and handle intentional scale-to-zero deployments. Missing replicas may warrant a warning if the service stays healthy, or a page if a critical workload loses serving capacity.

## 6. When to Alert at the Service Level

Service-level alerts reflect what users experience. This is usually the best level for paging decisions because it ties directly to SLIs, SLOs, and business impact.

Common signals:

- Request success/error ratio by endpoint or operation.
- p95/p99 latency and proportion of requests exceeding latency budgets.
- Availability or synthetic transaction success.
- Business transaction completion rate, successful checkouts, or successful logins.
- Queue age or job completion time when part of service commitments.
- SLO burn rate and consumed error budget share.

Service-level alerts must identify `service`, `environment`, `region`, or meaningful operations. Never rely solely on Ready pod counts as a proxy for user experience: all pods can be Ready while the API returns errors due to a downstream dependency; or some pods can be unready while the load balancer continues serving traffic cleanly.

### Example: User-Facing API Error Rate

```yaml
groups:
- name: checkout-service-alerts
  rules:
  - alert: CheckoutHighErrorRate
    expr: |
      (
        sum by (service, region) (rate(http_requests_total{
          service="checkout",
          environment="production",
          code=~"5.."
        }[5m]))
        /
        sum by (service, region) (rate(http_requests_total{
          service="checkout",
          environment="production"
        }[5m]))
      ) > 0.05
    for: 3m
    labels:
      alert_scope: service
      severity: page
      team: commerce
    annotations:
      summary: "Checkout error rate exceeds 5% in {{ $labels.region }}"
      description: "HTTP 5xx ratio exceeds 5% over a 5-minute window. Inspect SLIs, dependencies, rollouts, and transaction flows per runbook."
      runbook_url: "https://runbooks.example.invalid/checkout/high-error-rate"
```

This example assumes the metric carries `service`, `environment`, `code`, and `region` labels; adapt to your actual instrumentation. Add a minimum request volume guard and a no-data alert to prevent skewed ratios during low traffic or missing metrics. If the API returns 4xx errors due to invalid user input, do not count all 4xx codes as service errors unless your SLO defines them that way.

## 7. Alert Level Selection Matrix

| Observation | Primary Alert Level | Suggested Severity | Rationale |
|---|---|---|---|
| One node has `DiskPressure`, workloads have replicas, service SLIs normal | Node | Warning/ticket | Localized issue without user impact yet |
| Multiple nodes in same zone `NotReady`, remaining capacity dropping fast | Cluster | Page or high | Risks impacting multiple workloads and losing redundancy |
| Deployment missing one replica while service meets SLO | Workload | Warning | Needs redundancy restoration, not necessarily a page |
| Deployment has zero serving replicas and request errors spike | Service + workload | Page | Service impact drives paging; workload aids diagnosis |
| API server latency high while data plane still serves requests | Cluster | Warning/high depending on orchestration impact and duration | Control plane degraded; watch for spread |
| etcd loses quorum or control plane cannot schedule cluster workloads | Cluster | Page | Cluster management and workload recovery severely threatened |
| Checkout SLO burn rate high even though all nodes are Ready | Service | Page | Healthy node infrastructure does not guarantee good user experience |
| `node_exporter` scrape lost while synthetic checks and service SLIs are normal | Node/telemetry | Warning | Lost observability on one node; does not prove node failure |

Final severity depends on scope, redundancy, SLOs, and business criticality. The matrix guides level and routing choices; it does not replace real impact assessment.

## 8. Avoiding Three Pages for the Same Incident

One incident can trigger a cascade of signals:

1. Node goes `NotReady`.
2. Deployment loses replicas.
3. Service error rate spikes.

If all three page independently, the on-call engineer receives three alerts without knowing which is the impact and which is the cause. Assign distinct roles to each level:

- **Service alert:** typically the primary page when users are affected or SLO burn rate breaches thresholds.
- **Cluster alert:** pages on shared failures or spread risk; if part of the same incident as a service alert, group or link under the same incident/service.
- **Node/workload alert:** provides diagnostics, warnings, or dedicated pages when independent action is required and no higher-level signal already explains it.

Use grouping and inhibition to reduce duplicate notifications. For example, once a cluster network partition is confirmed, `NodeUnreachable` alerts in the same cluster can be inhibited if they are genuinely symptoms of that shared cause. Do not write broad inhibition rules that suppress every node alert whenever any cluster component errors; another node could fail independently.

Example inhibition scoped to the same cluster:

```yaml
inhibit_rules:
- source_matchers:
  - alertname="KubernetesClusterNetworkPartition"
  target_matchers:
  - alertname="KubernetesNodeUnreachable"
  equal: [cluster, environment]
```

This rule only makes sense when the source alert is a confirmed root cause and the target is truly a symptom of the same partition. Target alerts are still evaluated and visible; inhibition suppresses only notifications. Test what happens when the source resolves to confirm still-firing node alerts notify again per policy.

## 9. Designing Labels and Grouping by Level

Maintain a consistent label schema to support routing, grouping, and dashboards:

| Label | Purpose | Examples |
|---|---|---|
| `alert_scope` | Distinguishes node/cluster/workload/service levels | `node`, `cluster`, `workload`, `service` |
| `cluster` | Identifies the cluster | `prod-a` |
| `node` | Identifies the node for node-level alerts | `worker-17` |
| `namespace` | Workload scope | `commerce` |
| `service` | Owning business service | `checkout` |
| `team` | Responsible team | `platform`, `commerce` |
| `severity` | Response tier | `warning`, `page`, `ticket` |
| `environment` | Environment | `production` |

Grouping should reflect remediation scope:

- Node: `alertname`, `cluster`, `node`.
- Cluster: `alertname`, `cluster`.
- Workload: `alertname`, `cluster`, `namespace`, `workload`.
- Service: `alertname`, `service`, `region`, `environment`.

Do not group by pod UID, container ID, or request ID unless per-instance notifications are strictly needed. High-churn values fragment groups and multiply notifications. Put per-instance details in annotations or dashboards.

## 10. Routing by Owner and Alert Level

Node and cluster alerts usually go to Platform/SRE teams; service alerts go to product service owners. Workload alerts may go to platform or service owners depending on failure type and operational responsibility.

Conceptual routing example:

```yaml
route:
  receiver: central-fallback
  group_by: [alert_scope, alertname, cluster, service]
  routes:
  - matchers:
    - alert_scope="node"
    receiver: platform-oncall
  - matchers:
    - alert_scope="cluster"
    receiver: platform-oncall
  - matchers:
    - alert_scope="workload"
    - team="commerce"
    receiver: commerce-oncall
  - matchers:
    - alert_scope="service"
    receiver: service-owner-oncall
```

This is an illustrative structure; real routes also need `severity`, `environment`, grouping intervals, fallbacks, and `continue` rules. Do not route all service alerts to one shared receiver if services have different owners. If `team` or owner is missing, the fallback receiver must be staffed with an assignment workflow.

## 11. Maintaining Nodes Without Silencing Cluster and Service Alerts

When performing maintenance on a node, you may silence expected alerts only for that node, while keeping active:

- Cluster capacity, Ready node counts, and control-plane alerts.
- Workload missing-replica alerts exceeding allowed bounds.
- Service SLI/SLO and synthetic transaction alerts.
- Alerts for nodes or dependencies outside the maintenance scope.
- Missing-telemetry alerts for unmaintained components.

Silences must use narrow matchers across `cluster`, `node`, `alertname`, and `environment`, with an owner, comment, and auto-expiration time. Never silence all `alert_scope=cluster` or `alert_scope=service` alerts just because one node is being upgraded. Silences do not alter Prometheus rule evaluation or SLO calculations.

## 12. Runbook Content and Actions per Level

Each alert level needs its own runbook or dedicated section:

| Level | Required Context | Initial Actions |
|---|---|---|
| Node | Node, cluster, conditions, resource pressure, running pods | Check kubelet/runtime, disk/memory/PID, node events, and scheduled workloads |
| Cluster | Cluster, control-plane components, Ready node count, capacity, affected zones | Check API server/etcd/scheduler, network/CNI, storage, and node pools |
| Workload | Namespace, controller, desired/available replicas, pod events, rollout | Check deployment history, scheduling, images, probes, quotas, and dependencies |
| Service | User SLIs, SLO burn rate, endpoint/region, request volume, and dependencies | Verify user impact, rollouts, traces, dependencies, and mitigations |

Notifications must explicitly state the alert level, service/cluster/node, severity, metric and window, owner, dashboard, and runbook. Never force on-call engineers to infer the level solely from the alert name.

## 13. Testing Multi-Level Alerts

Before enabling production paging, test:

- [ ] Node `NotReady` fires after the exact `for` window; other nodes are not mistakenly merged.
- [ ] Single node loss triggers only a warning when capacity and services remain safe per policy.
- [ ] Multiple failing nodes in one cluster produce the appropriate cluster-level alert or incident.
- [ ] API server/etcd/control-plane alerts handle no-data and scrape failures separately.
- [ ] Workload missing replicas are distinguished from intentional scale-downs.
- [ ] Service alerts use accurate SLIs and denominators, not pod readiness alone.
- [ ] Service SLO still pages when node metrics look normal while user experience degrades.
- [ ] Grouping/inhibition reduces duplicate notifications without hiding independent faults.
- [ ] Routing sends node/cluster alerts to platform and service alerts to the right owners.
- [ ] Maintenance silences match only the approved node and expire automatically.
- [ ] Alerts include clear dashboards, runbooks, owners, and severities.
- [ ] Telemetry loss tested so `no data` is never interpreted as healthy.

Use staging test data or rule unit tests to verify conditions and labels. Then run notification drills to test receivers, verifying acknowledgement and escalation. Never induce failures or overload production clusters outside approved change or chaos plans.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Paging immediately on every node `NotReady` | Excess pages even while workloads remain healthy with redundancy | Use `for` and tie severity to capacity and service impact |
| Alerting only on nodes, with no service SLIs | Misses app or dependency failures while nodes stay Ready | Add service-level SLO/SLI alerts |
| Alerting only on services, lacking node/cluster diagnostics | Hard to locate root causes and capacity risks | Keep infrastructure alerts at appropriate levels |
| Treating Pod Ready as a healthy service | Misses logic errors, dependency failures, and latency spikes | Measure user-facing requests and transactions |
| Grouping every alert in a cluster into one bucket | Mixes unrelated root causes and owners | Group by scope, service, severity, and incident |
| Inhibiting all node alerts whenever a cluster alert fires | Hides independent node failures | Inhibit only on verified causal relationships |
| Silencing an entire cluster during single-node maintenance | Misses spreading outages | Silence specific node/alertname; keep cluster and service checks active |
| Treating `no data` as healthy | Blind to telemetry pipeline failures | Alert separately on missing targets/metrics |

## 15. Tracking Multi-Level Alert Quality

After rollout, review:

- **Page rate by scope:** node, cluster, workload, and service page counts; which level is noisy?
- **Duplicate/correlated notification rate:** how many notifications in the same incident can be safely grouped or inhibited?
- **Time to detect user impact:** elapsed time from user impact start to service alert firing.
- **Time to identify infrastructure cause:** elapsed time from service alert to identifying the involved node/cluster/workload.
- **Unowned/misrouted alerts:** alerts lacking an owner or landing on the wrong team.
- **Capacity headroom:** surviving nodes/replicas/capacity when a node or zone fails.
- **No-data incidents:** how often evaluation failed due to missing telemetry.
- **False-positive and missed-impact reviews:** unactionable alerts or user incidents missed at the proper level.

If node pages are frequent while services remain healthy, revisit node thresholds and severities. If service impact consistently appears before node/cluster diagnostics, improve infrastructure or dependency signals. If cluster alerts are too broad, split by failure domain such as zone, node pool, or control-plane component.

## 16. Quick Decision Workflow

When designing a new alert, follow this order:

1. Start with the question: which user or system needs protection?
2. If the signal describes a single machine, create a node alert and evaluate remaining capacity/redundancy.
3. If the signal describes a shared failure domain or multiple nodes/workloads, create a cluster alert.
4. If the signal describes controllers/pods/rollouts, create a workload alert for diagnostics.
5. If user requests or business flows degrade, create a service alert tied to SLIs/SLOs.
6. Choose severity and routing by impact, owner, and actionability.
7. Group or inhibit duplicate symptoms only where causality is clear.
8. Test no-data, maintenance, recovery, and notification delivery.

Good Kubernetes alerting uses node and cluster alerts to surface infrastructure risks, workload alerts to explain deployment state, and service alerts to confirm user impact. When each level has a clear purpose, severity, owner, and runbook, on-call teams get timely signals without drowning in multiple pages for the same incident.
