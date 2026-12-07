# Collecting Kubelet Metrics, Workload State, and Events

A running pod is not necessarily ready to serve, a Deployment short on replicas is not necessarily suffering from high CPU, and a Kubernetes event is not a complete application history. To troubleshoot Kubernetes with Datadog, you need to correlate resource data, desired/actual state, and cluster occurrences within the same time window.

This lesson explains those three collection paths, enables the relevant capabilities on an existing Datadog deployment, verifies data, and practices on a test workload. We use a controlled readiness change to show why a container can keep running and emitting metrics while the workload no longer has enough ready replicas.

## 1. Three Data Sources Answer Three Questions

| Source | Primary Question | Example Evidence |
| --- | --- | --- |
| Kubelet/runtime metrics | How are containers/nodes consuming resources? | CPU, memory, filesystem, or network per source capabilities |
| Workload state metrics | What does Kubernetes desire and what is the current state? | Desired/ready/available replicas, pod/container conditions |
| Kubernetes events | What occurrences did Kubernetes components report? | Scheduling, image pull, probe failure, volume attach/mount |

A common model:

```mermaid
flowchart LR
    K[Kubelet on each node] --> N[Node Agent]
    A[Kubernetes API: object state] --> S[Kubernetes State Metrics Core]
    A --> E[Event collector]
    S --> C[Cluster Agent or configured check location]
    E --> C
    N --> D[Datadog]
    C --> D
```

The diagram is a model to separate responsibilities. Where each check runs can vary by version and deployment architecture; confirm against the actual configuration.

If you have only CPU/memory, you can miss a Pending workload with no node to run on. If you have only state, you know replicas are missing without seeing prior resource pressure. If you have only events, you can miss a failure that emitted no event or already aged out of source retention.

## 2. Kubelet Metrics Are Not Full Cluster State

The kubelet manages pods on a node and exposes related metric sources. The Agent needs access to the right kubelet endpoint with permissions and configuration matching the distribution.

In Datadog, the kubelet integration provides metrics such as `kubernetes.cpu.usage.total` in nanocores and `kubernetes.memory.working_set` in bytes. Exact names, units, and availability must be read per version. [Datadog Kubelet integration documentation](https://docs.datadoghq.com/integrations/kubelet/).

Concepts to separate:

| Concept | Meaning |
| --- | --- |
| Host CPU | Machine resources, including multiple workloads and system tasks |
| Container CPU | Container resources per the selected metric |
| CPU request | Resource declaration for Kubernetes scheduling/semantics |
| CPU limit | Configured ceiling, not current usage |
| Pod readiness | Readiness condition, not directly inferred from CPU |

Kubernetes exposes multiple kubelet metrics endpoints with different lifecycles. Do not assume a metric exists in every Kubernetes version or scrape an endpoint with a generic extra check before checking what the Agent already collects. [Kubernetes system components metrics documentation](https://kubernetes.io/docs/concepts/cluster-administration/system-metrics/).

An HTTP endpoint returning success does not prove every metric category you need is inside the response. Verify the check, series names, and live tags before building dashboards around them.

## 3. Workload State Is Kubernetes Object Data

Desired replicas describe intent; ready/available replicas describe state reported by Kubernetes. This is a different layer from measuring resource usage of a running container.

Datadog's Kubernetes State Metrics Core provides state metrics without requiring a separate legacy kube-state-metrics deployment just for this check. Nor does it collect Kubernetes events automatically. [Kubernetes State Metrics Core documentation](https://docs.datadoghq.com/integrations/kubernetes_state_core/).

Example metrics to verify in your environment's catalog:

```text
kubernetes_state.deployment.replicas_desired
kubernetes_state.deployment.replicas_ready
kubernetes_state.deployment.replicas_available
kubernetes_state.container.ready
kubernetes_state.container.restarts
```

Do not sum those metrics together. A replica that is both ready and available is not two replicas. Restart metrics must also be read per container identity/lifecycle, not summed across snapshots over time and called new restarts.

When tracking a Deployment, retain dimensions for cluster, namespace, and deployment. Workload-level state does not naturally carry a host tag because it does not belong to a single node. Filtering every state metric by hostname can make valid data disappear from queries.

Some versions support distributing pod state collection toward node/kubelet to scale out. That does not remove the need to understand which metric represents which object/population and avoid duplicating cluster-level aggregates.

## 4. Kubernetes Events Supplement Investigation

An event typically includes an involved object, reason, message, type, timestamps, and repetition count depending on API/schema. It helps link a state with an action or error Kubernetes recorded.

Investigative directions:

| Occurrence | Follow-Up Question |
| --- | --- |
| FailedScheduling | Which resources, node selectors, taints, or constraints were unmet? |
| FailedMount | Which volume/config/credential failed to mount? |
| BackOff | Why is the container retrying (startup/crash/image/other)? |
| Unhealthy | Which probe failed and why? |
| NodeNotReady | How did node conditions and node management paths change? |

The reason name is only a clue; it does not replace object/message details and timestamps. Kubernetes notes that events have limited retention, best-effort delivery, and no immutable guarantees on triggers/timing. [Kubernetes Event reference](https://kubernetes.io/docs/reference/kubernetes-api/core/event-v1/).

Missing events do not prove there were no failures. Nor should total event row count be used as exact restart count: repeated occurrences may be aggregated, updated in count/series, or processed per Datadog's collection mode.

Events are not application logs, audit logs of every API call, or request traces. Pick the right source if your question calls for one of those data types.

## 5. Preparing Scope and Identifying Management Source

This exercise assumes Datadog Agent and Cluster Agent are already present on the lab cluster. Do not install a second set just to enable an unconfigured feature.

Check:

```bash
kubectl config current-context
kubectl get nodes
kubectl -n datadog get daemonset,deployment,pod -o wide
helm list -A
```

Record clearly:

```text
Cluster/context and Datadog organization/site
Namespace running Datadog
Whether Operator/DatadogAgent or Helm release manages it
Agent and Cluster Agent versions
Set of nodes to monitor
Lab namespace/workload
Test time/timezone
```

If using the Operator, edit the source config in `DatadogAgent`. If using Helm, edit values of the exact release. Do not patch a controller-created DaemonSet and forget the declarative source; changes may be overwritten by reconciliation or upgrades.

Running Datadog Pods are only a starting condition. Inspect the kubelet check, state check, and event collection as three separate parts. You may be collecting one while the other two lack permissions or are disabled.

## 6. Enabling State Metrics and Event Collection with Operator

In the `DatadogAgent` managed by your team, preserve existing credentials, cluster name, site, and current settings. Add/verify the features block:

```yaml
spec:
  features:
    kubeStateMetricsCore:
      enabled: true
    eventCollection:
      collectKubernetesEvents: true
```

This is a fragment to merge into the resource, not a full manifest to overwrite another deployment. Features and schemas must match the installed Operator/CRD version.

Apply the source file after merging configuration:

```bash
kubectl apply --dry-run=server -f datadog-agent.yaml
kubectl apply -f datadog-agent.yaml
```

Inspect `DatadogAgent` status and workloads after reconciliation. Event collection may already be enabled by defaults; explicit declaration states intent but does not replace runtime verification.

Datadog documents using the Cluster Agent for Kubernetes events, along with corresponding Operator fields and Helm values. [Kubernetes configuration docs on event collection](https://docs.datadoghq.com/containers/kubernetes/configuration/#enable-kubernetes-event-collection).

Do not enable logs just to get Kubernetes events. Those two collection paths have separate configs and scopes.

## 7. Enabling State Metrics and Event Collection with Helm

In the exact release's values, verify this section:

```yaml
datadog:
  kubeStateMetricsCore:
    enabled: true
  collectEvents: true

clusterAgent:
  enabled: true
  rbac:
    create: true
```

Keep the deployment's other overrides and pin the chosen chart version. If RBAC is managed by another system, ensure equivalent permissions through that workflow rather than creating competing roles/bindings.

After merging values, run an upgrade targeting the environment's release/namespace/version. Template command:

```bash
helm upgrade <RELEASE_NAME> datadog/datadog \
  --namespace datadog \
  --version <CHART_VERSION> \
  -f datadog-values.yaml
```

Replace placeholders before running. Do not pass a file containing only the snippet above and inadvertently drop essential existing release settings.

When migrating from legacy state collection, check whether a custom `kubernetes_state` check or kube-state-metrics deployment is still used by another tool. Do not delete a shared component simply because Datadog's new path no longer needs it; nor leave two identical collection paths enabled and sum their outputs.

Options and defaults change by chart version. Read `helm show values` for the pinned version and check rendered/live config before concluding a toggle took effect.

## 8. Kubelet Requires Reachability, Authentication, and Authorization

The Node Agent must reach the corresponding node's kubelet source with certificates/trust and credentials supported by the deployment. A reachable API server does not guarantee the kubelet is reachable too.

| Layer | Symptom | Verification Direction |
| --- | --- | --- |
| Address/route | Timeout, unreachable | Selected node address, network policy/firewall |
| TLS | Certificate/trust/name mismatch | Endpoint, CA, and distribution-specific config |
| Authentication | 401 or token/credential message | Token/mount/auth configuration |
| Authorization | 403 or Forbidden | ServiceAccount, permissions on required resource/subresource |
| Endpoint/schema | Missing metric group or parse issue | Kubernetes/Agent version and collection mode |

Use only the kubelet/API permissions needed for the feature per supported config. Do not open anonymous access or an unauthenticated read-only port as a default workaround for a permission error.

If TLS verification mismatches in a particular environment, handle it according to your distribution's guidance and the organization's trust model. Do not copy a verify-disable flag from another cluster example without understanding the root cause.

To verify, pick the Node Agent pod on the node running the lab workload and check status:

```bash
kubectl -n datadog exec <NODE_AGENT_POD> -c agent -- agent status
```

Look for the kubelet check and related errors, not just the Agent heartbeat. For deeper diagnostics, use commands supported by your Agent version and redact tokens/secrets from shared output.

## 9. State Check and Event Collector Can Fail Independently

Inspect the Cluster Agent:

```bash
kubectl -n datadog exec <CLUSTER_AGENT_POD> -- datadog-cluster-agent status
kubectl -n datadog logs <CLUSTER_AGENT_POD> --tail=100
```

If the pod has multiple containers, select the right container. Read the `kubernetes_state_core` check at its configured location and check event collection/leader election status if applicable.

Event collection needs read/watch permissions on events and coordination so multiple replicas do not unintentionally collect duplicates. The Cluster Agent provides dedicated options for event collection and leader election. [Cluster Agent Commands and Options](https://docs.datadoghq.com/containers/cluster_agent/commands/).

Failures to separate:

```text
Deployment replica metrics arrive, yet events do not
→ check event collection/filter/leader/RBAC separately

Events arrive, yet one node's CPU is missing
→ check Node Agent/kubelet/coverage on that node

CPU arrives, yet desired/ready replicas are missing
→ check state collection/API scope/tags/query
```

Do not simply restart all Agents when one collection stream is missing. Identify the responsible component and evidence from that path first.

## 10. Choosing Identity and Dimensions Before Writing Queries

The three sources only correlate when cluster, namespace, workload, pod/container, and time are accurately identified.

| Dimension | Role |
| --- | --- |
| Cluster | Avoid mixing identically named workloads across clusters |
| Namespace | Avoid mixing pod/deployment names across environments |
| Workload owner | Track Deployment/StatefulSet/Job more durably than an ephemeral pod |
| Pod name/UID | Match a specific instance and lifecycle |
| Container name/ID | Separate application container, sidecar, and init container |
| Node/host | Link node resources to pods scheduled on that node at that time |

Recreated or rescheduled pods can change identity/node. Do not use the current node to explain all historical workload metrics.

Tags are not present on every metric. Querying by `pod_name` only works when the source and cardinality retain that dimension. If a tag is missing, check policy before raising cluster-wide cardinality; do not treat an empty query as total collection failure.

For Deployment-level state, prefer grouping by cluster/namespace/deployment. For kubelet container usage, know whether you are viewing per-container, pod total, or another grouping. Do not add pod-level and container-level series together if they cover the same underlying resource usage.

## 11. Reading Units and Aggregations Correctly

An illustrative unit conversion:

```text
250,000,000 nanocores
= 0.25 cores
= 250 millicores
```

If a CPU request is 500m, that equals 0.5 cores. Comparisons must align both quantities to the same unit and scope. Do not divide nanocores directly by cores and call the result utilization.

A metric name ending in `total` is not enough to prove the backend metric is a cumulative counter. Read metric type/metadata before applying rate/derivative. Taking a rate again on a metric already representing CPU usage over time produces a different quantity from your original question.

Memory must also distinguish working set, usage, RSS, and limit. Working set is a source measurement/estimate, not proof that none of those bytes can be reclaimed or that one number suffices to predict OOM. [Kubernetes resource metrics pipeline](https://kubernetes.io/docs/tasks/debug/debug-cluster/resource-metrics-pipeline/).

A low-CPU workload can still be Not Ready due to probes/config/dependencies. A pod whose memory has not hit its limit does not prove there is no node-level memory pressure. Clarify the question before selecting numerator/denominator and aggregation.

## 12. Lab: Workload with Controllable Readiness

Use a dedicated lab namespace containing no production data. Create the manifest `telemetry-demo.yaml`, adjusting the image to a registry/version permitted in your environment:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: observability-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: telemetry-demo
  namespace: observability-lab
  labels:
    app: telemetry-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: telemetry-demo
  template:
    metadata:
      labels:
        app: telemetry-demo
    spec:
      containers:
        - name: demo
          image: busybox:1.36
          command:
            - sh
            - -c
            - touch /tmp/ready; sleep 3600
          readinessProbe:
            exec:
              command:
                - test
                - -f
                - /tmp/ready
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: 25m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 32Mi
```

This is a finite-lived mock workload, not an application server or production configuration. Two replicas create an easy-to-inspect state; `/tmp/ready` allows toggling readiness without intentionally terminating the process.

Apply in the right lab context:

```bash
kubectl apply --dry-run=server -f telemetry-demo.yaml
kubectl apply -f telemetry-demo.yaml
kubectl -n observability-lab rollout status deployment/telemetry-demo
kubectl -n observability-lab get deployment,pods -o wide
```

If admission policies or image pull keep pods from running, resolve lab prerequisites first. That is a different failure mode, not the intended readiness test.

## 13. Recording Baseline Across the Three Sources

In Kubernetes, record:

```bash
kubectl -n observability-lab get deployment telemetry-demo
kubectl -n observability-lab get pods -l app=telemetry-demo -o wide
kubectl -n observability-lab get events --sort-by=.metadata.creationTimestamp
```

Record pod name/UID, node, and timestamps. In Datadog, find fresh data for that namespace/workload. Allow necessary collection/submission cycles and check timestamps.

Example state queries, when matching tags are present in data:

```text
max:kubernetes_state.deployment.replicas_desired{kube_namespace:observability-lab,kube_deployment:telemetry-demo} by {kube_cluster_name,kube_namespace,kube_deployment}

max:kubernetes_state.deployment.replicas_available{kube_namespace:observability-lab,kube_deployment:telemetry-demo} by {kube_cluster_name,kube_namespace,kube_deployment}
```

Use the real cluster tag to avoid mixing similarly named labs. Both queries must share the same dimensions when comparing desired and available. Choose an aggregation appropriate to a workload-level gauge; do not use `max` to hide a duplicate-collector issue left unresolved.

Example memory query per pod, if the source retains `pod_name`:

```text
sum:kubernetes.memory.working_set{kube_namespace:observability-lab} by {pod_name}
```

Verify selected series match the containers/population you intend to sum. An idle lab may show very low CPU; the baseline goal is proving fresh data and accurate identity, not forcing graphs to hit an arbitrary load level.

In Datadog Event Explorer, select real Kubernetes sources/facets and narrow by cluster, namespace, pod, and time. Do not simply search the deployment name string organization-wide and attach an event from another cluster to your test. [Datadog Event Management documentation](https://docs.datadoghq.com/events/).

## 14. Making One Pod Not Ready Without Crashing It

Pick one exact pod of `telemetry-demo` and replace the placeholder before running:

```bash
kubectl -n observability-lab exec <DEMO_POD> -c demo -- rm /tmp/ready
```

The command only removes the test marker file inside the selected container. After failed probes per policy, check:

```bash
kubectl -n observability-lab get pods -l app=telemetry-demo
kubectl -n observability-lab describe pod <DEMO_POD>
kubectl -n observability-lab get deployment telemetry-demo
kubectl -n observability-lab get events --sort-by=.metadata.creationTimestamp
```

What to prove:

| Layer | Expected Meaning |
| --- | --- |
| Process/container | Process can keep running |
| Pod phase | May remain Running |
| Readiness | Pod/container transitions to Not Ready |
| Deployment | Desired remains 2, ready/available affected per timing/policy |
| Kubelet metrics | Can continue collecting resource usage of the running container |
| Events | Related probe failure/Unhealthy may appear if Kubernetes emits and collector captures it |

Readiness failure does not behave like liveness failure: it affects service readiness rather than automatically triggering container restarts as liveness failure does. [Kubernetes probes documentation](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

Inspect phase, readiness, restart count, and events separately. `Running` is a high-level phase; it does not replace Ready conditions or individual container states. [Kubernetes Pod Lifecycle documentation](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/).

Do not conclude low CPU caused readiness failure; in the lab, the known cause is removing the marker file. CPU data simply proves another observation path remains active.

## 15. Recovering and Aligning the Timeline in Datadog

Recreate the marker file on the same surviving pod:

```bash
kubectl -n observability-lab exec <DEMO_POD> -c demo -- touch /tmp/ready
```

If the pod was replaced, verify its new ID and state first; do not apply the old pod's timeline to a new instance.

Wait for readiness/available updates, then reconcile:

```text
t0: baseline two replicas ready
 t1: remove marker on recorded pod ID
 t2: Kubernetes reports readiness change
 t3: state metrics reflect change in Datadog
 t4: recreate marker
 t5: Kubernetes becomes ready again
 t6: fresh state metrics reflect recovery
```

Event timestamps and ingest times may differ. Do not use display row order to prove second-by-second causality when sources are not aligned on the same clock/resolution.

A clear result table:

| Evidence | Before Failure | During Failure | After Recovery |
| --- | --- | --- | --- |
| Pod identity | Record pod/UID | Confirm still same pod | Re-verify |
| Phase/Ready | Record separately | Running yet Not Ready per lab | Ready again |
| Desired/available | Compare Kubernetes and Datadog | Record values at same time | Fresh recovery point |
| Usage metrics | Fresh data present | Check whether continuing or missing | Check freshness |
| Events | Baseline | Record reason/object/time if present | Do not demand a symmetric recovery event every time |

The goal is proving the three sources complement each other. Do not require a fixed-name recovery event; updated state is the direct proof of current availability.

## 16. Events: Bundling, Filtering, Versions, and Gaps

Event collection paths may use bundled or individual/unbundled events, plus filters by kind/reason. An event visible in `kubectl` is not guaranteed to be configured for delivery as a separate event in Datadog.

The Operator provides fields like `unbundleEvents`, `collectedEventTypes`, and collection mode choices depending on supported versions. Consider them when high granularity is needed or clusters churn heavily; do not enable a new field on an older unsupported Cluster Agent. [Operator event collection reference](https://docs.datadoghq.com/containers/datadog_operator/configuration/).

When a lab event is missing:

```text
Did Kubernetes actually emit an event for that object?
Are you viewing the right namespace, pod UID, and timeframe?
Did the event already expire at the source?
Is the collector enabled, holding leadership, and holding needed permissions?
Do filters include this kind/reason?
Did collection bundle multiple occurrences into one record?
Are submission/site and query facets right?
```

Do not crank up verbosity or collect every event just to avoid setting filters. Increasing granularity requires evaluating volume, object count, and operator readability.

A critical monitor on capacity/readiness should rely on sufficiently continuous state plus an appropriate missing-data policy. Events explain why, but are not the sole guaranteed source for availability/SLO.

## 17. Freshness, Cardinality, and API Server Impact

Kubernetes changes quickly, while each collection path runs on its own cadence. A short-lived pod can finish between two metric collections; event collection has its own limits too. Do not infer complete history from a current snapshot.

Choices to document:

| Choice | Impact to Evaluate |
| --- | --- |
| Collection interval | Resolution, sample count, and source load |
| Pod/container tags | Drill-down capability and series count |
| Mapped labels/annotations | Analytical value vs. cardinality/sensitive metadata |
| Collectors/resources | Object coverage and API/cache load |
| Event filters/mode | Granularity, volume, and drop risk from collection mode |
| Multiple collection sources | Duplicates, aggregation, and processing cost |

Do not inject request IDs, user IDs, or fast-changing annotations into every infrastructure metric. Use stable cluster/namespace/workload for operational views, adding granularity only on sources that genuinely need it.

If the state check times out on a large cluster, inspect object counts, API latency, permissions, and collector config before shortening the interval to "collect faster." Collecting more frequently can raise load without fixing processing time.

Always monitor the collector itself. A flat state graph because the collector stopped sending differs from an unchanged workload. Missing data must be represented explicitly, never filled in as healthy.

## 18. Distinguishing Collection, Query, and Workload Errors

| Symptom | First Check |
| --- | --- |
| Agent Running yet no kubelet metrics | Node coverage, kubelet check, endpoint/TLS/auth/network |
| CPU present yet no deployment state | KSM Core, Cluster Agent/API, collectors, and tags |
| Deployment state present yet no events | Event collector, leader/RBAC, filters, and bundling |
| Query by host makes state vanish | Does the metric genuinely carry a host dimension? |
| Ready metrics differ from `kubectl` just now | Same cluster/object/time, collection delay, and aggregation |
| `kubectl top` fails yet Datadog has usage | Check Metrics API/Metrics Server path separately |
| Memory differs between two tools | Units, working set/usage/RSS, timestamp, and population |
| Pod Running yet workload short on ready replicas | Ready/conditions/probes and available semantics |
| Event count higher than row count | Repetition/bundling of records; do not infer incidents from row count |
| Duplicate metrics after migration | Legacy/custom state check vs. current collectors |
| Missing points for terminated pod | Lifecycle, retention, scrape interval, and historical data |

`kubectl top` uses Metrics Server/Metrics API to view resources; it is not a direct test of every Datadog kubelet collection path. The two systems may differ in state and measurement windows. [kubectl top reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_top/).

Follow source → permissions/connectivity → check/collector → submission → tags/query → interpretation. A query with wrong tags should not lead to granting broader permissions to the Agent; a real workload failure should not be masked by changing dashboard colors.

## 19. Completing and Cleaning Up the Lab

Saved results should include cluster/namespace/workload, Agent versions, pod identity, one usage metric, one state metric, and related events if emitted/collected. Include a timeline and known limitations.

After finishing, delete only the lab Deployment:

```bash
kubectl -n observability-lab delete deployment telemetry-demo
```

Delete the namespace only if it was created solely for this exercise and holds no other resources to retain. Do not uninstall a shared Datadog setup just because the test workload finished.

The exercise succeeds when you can explain why usage metrics continue during readiness failure, locate the workload state change, and use events as properly scoped corroborating evidence. You should also be able to explain a case where missing events or empty queries do not imply a healthy system.

A solid investigation note reads: "This Pod remains Running with fresh memory samples, yet became Not Ready after probe failure; the Deployment lacked an available replica in the same window. Events and pod describe corroborate the failing probe." Each clause ties to a source, making the conclusion verifiable by others.
